# Management path: managing and reducing attack paths through the management plane

A **management path** is the chain of components, identities, permissions, and connections that allows human or automated administrators to observe, configure, deploy, operate, and recover resources. This path can pass through an identity provider, administrative devices, VPN or ZTNA, bastions, privileged access management (PAM), administrative portals, control APIs, orchestration systems, CI/CD, Infrastructure as Code (IaC), secret managers, and cloud control planes.

In attack path analysis, a management path must be viewed as a path capable of turning initial access into broader control. A compromised helpdesk account might access a portal; the portal might grant temporary privileges; those privileges might permit changing cluster configurations; the cluster might read secrets or deploy workloads; workloads might access production data. Each step has its own conditions and trust boundaries. If an organization only inventories admin accounts or reviews firewalls, it may miss the dependency chain that turns a seemingly limited permission into infrastructure control.

This lesson focuses on how to inventory, model, verify, monitor, and reduce attack paths through the management plane across applications, APIs, cloud, identity, networks, and supply chains.

## 1. Management paths in the attack path model

The management plane is the collection of interfaces, APIs, services, and permissions used to control resources. It differs from the data plane that handles business traffic or transactions, even though both planes may share infrastructure and identities. A flaw in the management plane typically carries broad blast radius because it allows modifying configurations, granting permissions, deploying software, creating credentials, or controlling multiple workloads.

A management path can be represented as a chain:

~~~text
Initial foothold
  -> trusted access channel
  -> management identity
  -> privileged session or delegated role
  -> management interface/API
  -> control-plane action
  -> managed resource
  -> expanded access or business impact
~~~

This is an analytical model, not a fixed route. A system may have multiple starting points and multiple branches. An attack path can start from:

- A compromised employee or contractor account.
- An inadequately protected administrative device.
- A VPN, ZTNA, bastion, or remote support gateway.
- A service account, automation identity, or CI/CD runner.
- A cloud console, control-plane API, or orchestration endpoint.
- Administration tools for databases, networks, endpoints, or security platforms.
- A break-glass process or recovery account.
- Secrets, tokens, or certificates exposed in a pipeline.

The inventory goal is to identify which paths can lead to impactful administrative actions, which conditions allow stepping from one stage to the next, and which controls prevent or detect that chain.

### 1.1. Distinguishing management paths from data paths

Data paths primarily describe data moving from sources to consumers and processing steps along the way. Management paths describe who or what can control the systems that create, move, store, protect, or process data.

For example:

| Aspect | Data path | Management path |
|---|---|---|
| Primary objects | Requests, events, files, records | Identities, sessions, roles, configs, commands |
| Components | APIs, queues, databases, ETL | IdP, PAM, bastions, admin APIs, control planes |
| Actions | Read, write, transform, publish | Grant, configure, deploy, rotate, disable |
| Risk | Disclosure, tampering, loss | Privilege escalation, control-plane takeover |
| Evidence | Data lineage, access logs, event traces | Session audits, role changes, command/action logs |
| Controls | Data authorization, encryption, validation | MFA, JIT, approvals, device trust, least privilege |

Both path types can intersect. A management path can grant read access to a data path, alter data routing, or disable logging protecting the data path. Therefore, link inventories of both planes when analyzing impact.

### 1.2. Management paths are not only for humans

Automation often holds higher privileges than ordinary employees. Deployment runners, configuration controllers, backup jobs, cloud functions, or service accounts can create resources, read secrets, update policies, and call management APIs.

Every automation identity needs an owner, purpose, scope, lifetime, execution source, authentication method, target permissions, and revocation mechanism. Do not assume an automated task is safe simply because there is no interactive human login.

## 2. Components of a management path

Layer-by-layer inventorying helps uncover connection points and transitive privileges. A typical path can include the following layers:

| Layer | Common components | Security questions |
|---|---|---|
| Identity source | IdP, directory, federation, MFA | Who authenticates and issues claims? |
| Admin endpoint | Admin laptop, VDI, PAW | Which devices are permitted to open sessions? |
| Access broker | VPN, ZTNA, bastion, proxy | Who can connect to where? |
| Privilege broker | PAM, JIT, approval workflow | Who grants privileges, and for how long? |
| Management interface | Console, admin portal, CLI, API | Which actions can be performed? |
| Control plane | Cloud API, Kubernetes API, hypervisor | Which resources do control rights span? |
| Automation | CI/CD, IaC, orchestrator, runbook | Which code and jobs can alter the environment? |
| Secret service | Vault, KMS, certificate authority | Which identities can obtain or use credentials? |
| Evidence and monitoring | Audit, SIEM, session recording | Can actions be detected and traced? |
| Recovery | Break-glass, backup admin, recovery console | Under which privileges is recovery performed, and who monitors it? |

### 2.1. Identity providers and federation

The IdP can issue tokens, session cookies, group memberships, and claims trusted by management services. If an identity source has permission to modify groups or federation mappings, it can affect many downstream systems.

Inventory:

- Primary identity sources and synchronization sources.
- Federation trusts, SAML/OIDC applications, and signing keys.
- Groups, role mappings, claim transformations, and provisioning.
- MFA policies, authentication strength, and session lifetimes.
- Helpdesk permissions to reset MFA, change factors, or recover accounts.
- Joiner/mover/leaver and deprovisioning processes.
- Local accounts, emergency accounts, and non-IdP-linked accounts.

An automatically synced group can grant admin privileges in the cloud or platform. Track group, mapping, and provisioning changes just like management path changes.

### 2.2. Administrative devices and access channels

Administrative devices frequently store sessions, tokens, certificates, SSH keys, and high-privilege tools. A compromised device can allow an attacker to use already authenticated sessions without stealing passwords.

Identify:

- Managed devices, compliance state, and owners.
- Dedicated PAWs/VDIs for privileged tasks.
- EDR, disk encryption, patch levels, and local admin policies.
- Clipboard, drive mapping, browser extensions, and local forwarding.
- SSH agents, browser profiles, cached tokens, and certificate stores.
- Remote access channels, split tunneling, and network segmentation.
- Contractor, remote support, and external devices.

Production administration privileges should require devices meeting defined posture requirements. Do not let an unmanaged device hold tokens capable of controlling an entire tenant or cluster.

### 2.3. Bastions, VPNs, and ZTNA

A bastion or access broker provides a connectivity checkpoint to management endpoints. However, traversing a bastion does not automatically mean a user is authorized for every backend resource.

Check:

- Authentication and device posture before issuing sessions.
- Mapping from identity to target host, port, protocol, and environment.
- Session duration, idle timeouts, and re-authentication.
- SSH/RDP session recording or command auditing where appropriate.
- Port forwarding, tunneling, clipboard, and file transfers.
- Local admin privileges on the bastion itself.
- How the bastion is updated, administered, and monitored.
- Possibility of direct access bypassing the broker.
- Rules from user, vendor, and workload networks.

Every connection requires explicit scope. Being allowed onto a bastion does not mean having permission to access every subnet or every server.

### 2.4. PAM and privileged sessions

PAM can check out credentials, open sessions, record approvals, and revoke privileges. Assess PAM administration privileges as well, because anyone controlling policies or the vault can alter how all privileges are granted.

Check:

- Credential vault and checkout permissions.
- JIT/JEA (Just-in-Time/Just-Enough Administration).
- Approvals, tickets, justifications, and dual control.
- Privilege duration, auto-expiry, and session termination.
- Post-session password/key rotation.
- Break-glass accounts and post-use audits.
- Permissions to edit policies, onboard targets, and disable recording.
- Service accounts used to connect to targets.
- How PAM logs audits and ships logs independently.

Never allow a single person to self-grant privileges, self-approve, use those privileges, and delete evidence of that same session.

## 3. Identifying trust boundaries and dependencies

Management paths frequently cross multiple administrative domains. For example, the IdP is managed by the identity team, PAM is operated by security, cloud accounts are managed by platform engineering, and production workloads are owned by application teams. An attack path can cross these domains even when each team only sees its own piece.

Map trust boundaries by:

- Organization, business unit, and tenant.
- Cloud account, subscription, project, and region.
- Production, staging, development, and sandbox.
- Network zones and management subnets.
- Identity domains and federation boundaries.
- Control plane and workload/data plane.
- Internal administrators and external vendors.
- Human identities and workload identities.

For each boundary, record:

- Trusted identities and verification methods.
- Accepted claims/groups/roles.
- Actions permitted across the boundary.
- Policy enforcement points.
- Network paths and protocols.
- Audit sources and owners.
- How to revoke trust or block the path during an incident.

~~~mermaid
flowchart LR
    U[Admin or vendor identity] --> I[Identity provider and MFA]
    I --> D[Managed admin device]
    D --> A[VPN, ZTNA or bastion]
    A --> P[PAM and JIT approval]
    P --> M[Management portal or API]
    M --> C[Cloud or platform control plane]
    C --> R[Managed resources]
    P --> S[Session audit]
    M --> L[Management audit]
    C --> L
    L --> X[Independent monitoring]
~~~

The diagram above is a reference pattern. In practice, there may be direct paths from automation runners to the control plane, vendor support paths, or recovery paths that do not follow standard admin session steps. Model according to actual flows.

## 4. Inventorying management interfaces and control planes

Every interface capable of changing system state belongs in the inventory, including interfaces without a UI.

Interface types:

- Web consoles and admin portals.
- REST, GraphQL, gRPC, or cloud management APIs.
- CLI, SSH, RDP, WinRM, and remote shells.
- Kubernetes API server, operators, and admission controllers.
- Hypervisor, storage, network, and firewall controllers.
- Database administration endpoints.
- Endpoint management, EDR, backup, and monitoring consoles.
- DNS, certificate authority, KMS, and secret management APIs.
- CI/CD control planes, artifact registries, and deployment controllers.
- IaC state backends, configuration repositories, and policy engines.
- Support portals, vendor remote access, and emergency consoles.

The inventory should capture:

| Attribute | Information to record |
|---|---|
| Interface | Name, type, URL/endpoint, protocol |
| Owner | Accountable team and escalation contact |
| Environment | Account, project, cluster, region, tier |
| Exposure | Internet, private network, broker-only, local |
| Identity | Human, service, federated, certificate |
| Authentication | MFA, mTLS, workload identity, session |
| Authorization | Roles, scopes, resource boundaries, policies |
| Actions | Read, create, update, delete, grant, deploy |
| Dependencies | IdP, PAM, DNS, KMS, CI/CD, secrets |
| Logging | Authentication, action, API audit, session |
| Recovery | Backup admin, break-glass, fallback route |

Do not inventory URLs alone. A CLI can call management APIs directly; an SDK or automation job can perform console-equivalent actions. Inventory both API operations and the identities able to invoke them.

### 4.1. Public exposure and private exposure

Public management endpoints face Internet scanning, credential attacks, and vulnerability exploitation. Private endpoints can still be reached via VPNs, peering, compromised workloads, misconfigured routes, or other accounts sharing the same network.

Do not use the label "internal" as a safety conclusion. Document allowed source networks, routes, identities, policies, and control-plane actions accepted by the endpoint.

### 4.2. Shadow management interfaces

Legacy interfaces may remain after migrating to a new portal: local admin pages, legacy APIs, debug endpoints, node ports, management ports, or support-only endpoints. Verify via inventories, configs, network flows, DNS, certificates, code references, and audits. Interfaces without an owner or purpose should enter a decommission process.

## 5. Modeling identities and privileged permissions

Attack paths often stem from accumulated privileges or the ability to switch identities. Build a principal-action-resource matrix including indirect permissions.

Principal categories:

- Employees, administrators, and contractors.
- Groups synced from directories.
- Service accounts and workload identities.
- CI/CD runners and deployment bots.
- Cloud functions, operators, and controllers.
- Vendor support identities.
- Break-glass and recovery identities.
- Local accounts or legacy credentials.

For each principal, record:

- Owner, purpose, and sponsor.
- Authentication method and credential type.
- Direct and inherited roles/groups/claims.
- Permissions to assume, impersonate, or delegate.
- Resource scope and environment.
- Permissions to read/write secrets or provision other identities.
- Lifetimes, rotation, revocation, and inactivity.
- Where credentials are stored or used.
- Audit events and review workflows.

### 5.1. Effective permissions

Directly assigned roles do not reflect total permissions. Effective permissions can come from groups, nested groups, inherited roles, wildcard policies, resource policies, organization policies, service account impersonation, or trust relationships.

Evaluate permissions by merging actual policy sources. Inspect deny rules, conditions, tags, resource scopes, and policy precedence. Do not conclude "read-only" if a principal can edit roles, create credentials, or deploy workloads with higher privileges.

### 5.2. Transitive privileges

A principal might not be an admin yet hold permission to:

- Add members to a privileged group.
- Grant roles or edit policy bindings.
- Create service accounts or keys.
- Impersonate a workload identity.
- Modify a pipeline running with elevated privileges.
- Alter images or artifacts trusted by production.
- Modify DNS, routes, proxies, or certificates.
- Disable auditing, EDR, or policy enforcement.

These permissions can form transition steps in an attack graph. Evaluate the actions a principal can trigger, not just role names.

### 5.3. Delegation, impersonation, and trust policies

Federation, role assumption, and service account impersonation create edges between identities. Clearly document who can assume whom, audience/subject conditions, source accounts, external IDs, token lifetimes, and scopes. Avoid broad trust policies, wildcard principals, or conditions omitting environment constraints.

Periodically review trust relationships that lack owners or were created for finished migrations. Every relationship must have a purpose, expiry, or review date.

## 6. Privilege escalation in management paths

Privilege escalation can occur through multiple mechanisms:

- Adding oneself to a high-privilege group or role.
- Modifying policies or trust relationships.
- Creating new credentials for a privileged principal.
- Impersonating a broad-privilege service account.
- Modifying a deployment so a workload runs under a stronger identity.
- Editing a CI/CD workflow or runner to run code in a privileged context.
- Abusing secret, KMS, or certificate administration rights.
- Altering admission policies, operators, or cluster roles.
- Compromising a backup/recovery path authorized to restore the entire environment.

Distinguish:

- **Direct privilege:** permissions assigned directly.
- **Inherited privilege:** permissions inherited through groups or hierarchy.
- **Delegated privilege:** permissions granted or transferred to another principal.
- **Execution privilege:** ability to run code in a workload holding a privileged identity.
- **Policy control privilege:** ability to modify rules governing permissions.
- **Evidence control privilege:** ability to disable or delete audits of actions.

A principal might not read data directly yet hold permission to edit policies to grant itself read access. This is an attack path that must be included in the model.

### 6.1. Toxic combinations

Certain individual permissions look low-risk yet combine into dangerous paths. Examples:

- Can edit pipeline + pipeline can deploy to production.
- Can edit group + group maps to cloud admin.
- Can create service account + can assign broad role to account.
- Can read secret + can reach management endpoint.
- Can edit logging policy + can alter the audit destination itself.
- Can edit DNS/certificates + can control a management endpoint.

Build a list of toxic combinations tailored to platforms and business impact. Do not rely solely on role names; verify each permission and actionable chain.

## 7. Remote access, vendor, and support paths

Vendors and support teams often require remote access for maintenance, incident handling, or deploying updates. These paths can outlive their intended duration and reach multiple environments.

Inventory:

- Vendors, internal sponsors, and support contracts.
- Individual named identities, never shared accounts.
- MFA, device posture, and access brokers.
- Target systems, ports, environments, and time windows.
- Approvals, tickets, justifications, and session recording.
- File transfer, clipboard, command, and tunneling permissions.
- Shared credentials or related service accounts.
- Session termination, privilege revocation, and offboarding verification.
- Emergency support workflows and post-use audits.

Controls:

- Grant access tied to tickets, targets, and specific time windows.
- Require strong MFA and approved devices.
- Never allow vendors direct Internet access to management endpoints.
- Use brokers that record sessions and commands appropriately.
- Block lateral access outside approved targets.
- Revoke access upon contract expiration or personnel changes.
- Periodically review access with internal owners.
- Monitor logins outside expected hours, locations, or devices.

Vendor support paths require an accountable internal owner. Never let vendors self-approve access or self-define their access scope.

## 8. Cloud management paths

Cloud control planes typically offer APIs for identity, network, compute, storage, databases, keys, logging, and policies. An identity with broad permissions at the organization or subscription level can impact many workloads simultaneously.

Inventory along the hierarchy:

- Organization/tenant and root account.
- Folders, management groups, subscriptions, accounts, or projects.
- IAM principals, groups, roles, policies, and trust relationships.
- Networks, routes, firewalls, private endpoints, and DNS.
- Compute, Kubernetes, serverless, and managed services.
- Storage, databases, backups, and data lakes.
- KMS, secret managers, and certificate services.
- Logging, monitoring, security services, and audit configurations.
- IaC state, deployment pipelines, and cloud automation.

Key questions:

- Who can create or modify IAM policies?
- Who can create access keys, tokens, or service accounts?
- Who can assume roles or impersonate principals?
- Who can alter network routes or public exposure?
- Who can modify KMS policies or grant key usage?
- Who can alter audits, log sinks, or retention?
- Who can create workloads running with privileged identities?
- Who can edit organization policies or guardrails?
- Who can restore backups or create data copies?
- Are there management paths bypassing identity brokers?

### 8.1. Root and organization-level access

Root or organization administrators can alter multiple control planes at once. Separate root accounts from daily operations; protect MFA and recovery methods; restrict how many people know the procedure; monitor every use; and perform independent reviews after each break-glass event.

Never store root credentials in scripts, CI/CD variables, or shared password vaults lacking dual-custody controls. Root recovery contacts and emails are also part of the management path.

### 8.2. Cross-account and cross-project trust

A role in account A can assume a role in account B; a central project deployment pipeline can modify workloads across multiple projects. Map the cross-account trust graph, checking external principals, conditions, audiences, source identities, and permission boundaries. Identify paths from lower-protection environments into production.

### 8.3. Control-plane APIs and data-plane side effects

A control-plane operation can expose the data plane: making a bucket public, modifying a firewall, altering a database parameter, creating a snapshot, or granting secret read permissions. Evaluate every management action by its downstream effect on data and services.

## 9. Kubernetes, container, and orchestration management paths

The Kubernetes API server and controllers form the cluster's management plane. Permissions to create workloads or edit configurations can enable using service accounts, mounting volumes, altering network policies, or impacting nodes.

Inventory:

- Cluster API endpoints and network exposure.
- Authentication providers, client certificates, and service account tokens.
- ClusterRoles, RoleBindings, ClusterRoleBindings, and impersonation.
- Admission controllers, webhooks, and policy engines.
- Nodes, kubelet, container runtime, and management ports.
- Operators, controllers, DaemonSets, and privileged workloads.
- Secrets, ConfigMaps, volumes, CSI drivers, and storage classes.
- GitOps controllers, Helm releases, and deployment identities.
- Audit policies, control-plane logs, and cluster events.

Evaluate permissions by verb, resource, namespace, and scope. Verbs like create pod, create rolebinding, patch deployment, exec into pod, read secret, or impersonate user can create different transition edges.

### 9.1. Workload identities and service accounts

Pods can receive service account tokens and use them to call APIs or cloud services. Inspect token projection, audience, expiration, automount policies, role bindings, and ability to fetch credentials from other workloads. Each workload should receive only the identity required for its function.

### 9.2. Admission and controllers

Admission webhooks or operators can mutate workloads before they run. Anyone authorized to modify webhooks, controller images, or policies can influence every resource passing through. Protect webhook endpoints, certificates, image provenance, configurations, and deployment permissions.

### 9.3. GitOps and deployment reconciliation

GitOps controllers continuously reconcile desired state from repositories into clusters. Repository write access, branch protection, signing, approvals, and controller identities all belong to the management path. A merged commit can introduce new permissions or workloads without anyone touching the cluster directly.

## 10. CI/CD, IaC, and software delivery management paths

Build/deploy pipelines typically hold access to source, artifact registries, signing keys, secrets, cloud APIs, and production environments. This is a conversion path from code/config write rights to modifying running systems.

Inventory:

- Source repositories and write/admin permissions.
- Branch protections, required reviews, and CODEOWNERS.
- Workflow definitions, reusable workflows, and runners.
- Build agents, container images, and package caches.
- Artifact registries, signing services, and provenance.
- Environment approvals, deployment credentials, and secrets.
- IaC repositories, state backends, and plan/apply identities.
- GitOps controllers and production deployment targets.
- Self-hosted runners, network egress, and local caches.
- Release workflows, rollbacks, and emergency deployments.

Controls:

- Separate pipeline edit permissions from production approvals.
- Use ephemeral runners and wipe workspaces after jobs.
- Avoid long-lived cloud keys when workload federation suffices.
- Scope runner permissions by repository, environment, and time.
- Protect secrets by environment; withhold production secrets from untrusted pull requests.
- Pin actions, dependencies, and images by version/digest.
- Require provenance and verify artifacts before deployment.
- Separate build, signing, and deployment identities.
- Protect IaC state and plan artifacts as sensitive data.
- Audit changes to pipelines, environment protections, and deployment policies.

### 10.1. Pull requests and pipelines from forks

Pipelines running externally controlled code must not receive secrets or tokens with production privileges. Separate unprivileged test workflows from release workflows; restrict token permissions; require review on workflow changes; and block untrusted jobs from writing to caches/artifacts consumed by trusted releases without verification.

### 10.2. IaC state and plans

State can contain resource attributes, secrets, or sensitive metadata. Plans can reveal configurations and permission changes. Restrict state read/write access, enforce encryption, locking, versioning, and auditing. Only approved identities should apply; inspect drift and plans prior to production changes.

## 11. Secret, certificate, and key management paths

Secret managers, KMS, and certificate authorities often bridge identities and system access. If a management path can create credentials, read secrets, or alter key policies, an attacker can expand privileges without directly exploiting workloads.

Inventory:

- Secret stores, namespaces, mounts, and access policies.
- KMS keys, key policies, grants, and rotation schedules.
- Certificate authorities, enrollment profiles, and issuance permissions.
- SSH CAs, client certificates, and workload certificates.
- Secret injection into CI/CD, pods, VMs, and functions.
- Credential caches, local files, environments, and backups.
- Recovery keys, escrow, and emergency procedures.
- Audit events for read, decrypt, grant, rotate, and revoke.

Controls:

- Separate key management permissions from key usage permissions where appropriate.
- Restrict secrets by workload identity, path, and purpose.
- Use short-lived credentials with automatic rotation.
- Block deployment jobs from reading secrets outside their assigned environment.
- Protect CA signing keys and enrollment policies.
- Monitor anomalous certificate issuance or new key grants.
- Revoke credentials if principals, runners, or workloads are compromised.
- Test rotation/revocation procedures and confirm consumers update cleanly.

An identity might not read a secret directly yet hold permission to modify a workload so the secret is mounted where it controls. Include deployment permissions and secret permissions in the same attack graph.

## 12. Network management paths

Network controllers, firewall managers, DNS platforms, load balancers, service meshes, and SDN controllers can alter connectivity between components. Network administration rights can open paths to management endpoints or spoof service locations.

Inventory:

- Firewalls/security groups and network ACLs.
- Route tables, peering, transit gateways, and VPNs.
- DNS zones, resolvers, delegations, and record management.
- Load balancers, reverse proxies, and ingress controllers.
- Service meshes, sidecar policies, and certificate distribution.
- Network controllers, SDN, and cloud network APIs.
- Remote access gateways and management subnets.
- Flow logs, DNS logs, and configuration audits.

Assess:

- Who can create routes or open ports?
- Who can change DNS for management hostnames?
- Who can swap certificates or trust anchors?
- Who can add peering or vendor connections?
- Who can disable egress controls or network policies?
- Could a configuration change expose a management endpoint?
- Are there bypass paths via IPv6, alternate interfaces, or legacy routes?

Network policy changes require an owner, scope, reason, review, and rollback. Check both declared configs and effective routes/firewalls post-deployment.

## 13. Break-glass and recovery management paths

Break-glass is an emergency access path when primary identity, PAM, or management broker systems fail. It is essential for resilience yet can become a bypass path if credentials are always active, privileges are overly broad, or post-use audits are missing.

Minimum design:

- Define authorized scenarios for use.
- Designate custodians and independent approvers.
- Protect credentials with split privilege or dual custody.
- Use MFA or hardware-backed authentication where possible.
- Record timestamp, user, reason, scope, and actions.
- Alert immediately whenever break-glass is used.
- Enforce time limits and revoke/rotate credentials after the session.
- Conduct independent post-use reviews and preserve evidence.
- Test recovery periodically in a controlled environment.

Recovery paths also include backup consoles, hypervisors, backup software, identity recovery, DNS failover, and cloud support channels. If recovery identities can alter audits or restore data, include them in the attack path model.

## 14. Configuration and policy management of the management plane

Management paths depend on the configuration of IdPs, access brokers, PAM, portals, APIs, cloud policies, and monitoring. One policy change can widen many paths simultaneously.

Changes requiring governance:

- Authentication/MFA/session policies.
- Group/role mappings and federation trusts.
- Network allowlists, routes, and proxies.
- Admin API scopes and rate limits.
- PAM approvals, durations, and target mappings.
- Service account permissions and impersonation.
- CI/CD environment protections and runner policies.
- Cloud organization policies, SCPs, or guardrails.
- Kubernetes RBAC, admission, and service accounts.
- Audit destinations, retention, and alert suppression.

Each change should record:

1. Owner and business purpose.
2. Affected resources/environments.
3. Permissions before and after the change.
4. New attack paths potentially opened.
5. Approval commensurate with impact.
6. Post-deployment testing and evidence.
7. Rollback and expiry if it is an exception.
8. Audit independent of the modified system.

Never allow a policy change to disable controls or audits without an independent approval path.

## 15. Building an attack graph for management paths

An attack graph captures nodes and edges showing conditions to transition from one state to another. Nodes can represent principals, devices, sessions, services, roles, interfaces, resources, or business assets. Edges can represent authenticate, connect, assume, delegate, modify, deploy, read-secret, or disable-control.

A simple model:

~~~mermaid
flowchart TD
    A[Compromised employee account] --> B[IdP session]
    B --> C[Remote access broker]
    C --> D[Privileged access request]
    D --> E[Approved admin session]
    E --> F[Cloud management API]
    F --> G[Change workload identity]
    G --> H[Deploy workload]
    H --> I[Access protected resource]
    F --> J[Audit policy change]
    J --> K[Reduced visibility]
~~~

The diagram depicts hypothesized relationships for illustration. In real assessments, every edge needs evidence: policies, logs, routes, configurations, role bindings, or approved test results.

### 15.1. Node attributes

Each node should include:

- Stable ID and node type.
- Owner/team and environment.
- Criticality and data classification.
- Trust level and exposure.
- Identity or resource identifier.
- Current and reachable permissions.
- Controls protecting the node.
- Evidence source and verification timestamp.

### 15.2. Edge attributes

Each edge should include:

- Action or relationship.
- Executing principal.
- Preconditions.
- Permitting permission/policy.
- Network path or protocol.
- MFA, approval, or device conditions.
- Session/credential lifetime.
- Expected audit events.
- Verification evidence and confidence.

### 15.3. Conditions and branches

Do not connect two nodes merely because they are organizationally related. An edge requires concrete execution conditions. For instance, permission to edit a deployment only leads to secret access if the workload can mount that secret, the workload's identity has appropriate permissions, and the attacker can control deployed content.

Document missing conditions, proven conditions, and unverified conditions. Never present a hypothesized chain as a confirmed attack path.

## 16. Analyzing exploitability and impact

Evaluate an attack path across the full chain, not isolated weaknesses. A path may require multiple conditions yet still be dangerous if steps are automated, hard to detect, or lead to high-value assets.

Analytical factors:

- **Reachability:** from where can the starting point be reached?
- **Identity assurance:** which identity must the attacker compromise and how well is it protected?
- **Privilege transition:** can higher privileges be attained?
- **Scope expansion:** how many accounts, clusters, or tenants can one permission affect?
- **Persistence:** do privileges/sessions/credentials survive after a session ends?
- **Control bypass:** can MFA, approvals, PAM, or network boundaries be bypassed?
- **Detection:** are actions audited and alerted in time?
- **Business impact:** which data, services, and operations are affected?
- **Recovery:** can isolation and recovery occur without relying on the compromised path?

Do not mechanically add node risk scores. A path with a low-likelihood entry ending at organization admin or signing keys may warrant high priority due to impact. Conversely, a multi-step path blocked by independent approvals and short-lived credentials may have lower execution likelihood.

### 16.1. Blast radius

Blast radius is the maximum scope of resources or operations affected if a node is controlled. For management paths, evaluate:

- Number of accounts/projects/clusters under authority.
- Number of tenants and types of reachable data.
- Number of workloads that can be deployed or restarted.
- Number of secrets/keys readable or usable.
- Ability to alter network and identity policies.
- Ability to disable audits, backups, or security controls.
- Degree of dependency of other services on the control plane.

### 16.2. Single points of control

Certain nodes hold broad authority: IdP admin, organization root, PAM administrator, CI/CD deployment identity, KMS administrator, or cluster admin. Flag these nodes and check for separation of duties, independent auditing, recovery paths, and dedicated alerts.

## 17. Discovering management paths via data sources

No single data source fully describes management paths. Combine inventory, policy, network, and event telemetry.

Common data sources:

- Identity directories, IdP applications, and sign-in logs.
- IAM policies, group memberships, and role bindings.
- PAM sessions, checkouts, and approval records.
- VPN/ZTNA/bastion connection logs.
- EDR device inventories and posture.
- Cloud audit logs and organization policies.
- Kubernetes audits, RBAC, and workload inventories.
- CI/CD runs, artifact provenance, and deployment history.
- Secret manager, KMS, and certificate audits.
- Firewall, DNS, route, and network flow logs.
- CMDB, asset inventories, and service ownership.
- Change management, tickets, and incident records.

Normalize events by actor, target, action, source device, session, approval, environment, outcome, and timestamp. Use correlation IDs or session IDs to link events across systems. Synchronize clocks and record ingestion time to avoid misinterpreting action sequences.

### 17.1. Finding direct and indirect paths

Direct paths include logging into an admin portal or calling a management API. Indirect paths include modifying groups, changing workflows, creating service accounts, altering DNS, changing secret references, or deploying high-privilege workloads.

Search for both "who can modify who has privileges" and "who can modify a component executing with someone else's privileges." These two edge types are often missed when analyzing only logins and role assignments.

### 17.2. Handling missing data

If session logs are absent or effective permissions are unknown, mark the edge unverified. Do not conclude "impossible" simply because no events were found. Record missing data sources, owners to confirm, and how to gather evidence in the next assessment.

## 18. Preventive controls

Effective controls should reduce privileged nodes, reduce privilege-transferring edges, and constrain the scope of each edge.

### 18.1. Identity and authentication

- Require risk-appropriate MFA for admin actions.
- Prefer phishing-resistant authentication for privileged identities.
- Separate admin identities from daily-use accounts.
- Enforce device posture and session risk checks.
- Limit session lifetimes and refresh tokens.
- Revoke sessions upon offboarding or signs of compromise.
- Protect recovery channels and helpdesk resets.
- Monitor changes to MFA, federation, and group mappings.

### 18.2. Least privilege and JIT

- Separate roles by duty, environment, and resource.
- Grant Just-in-Time access with automatic expiration.
- Apply Just-Enough Administration to limit actions.
- Restrict wildcard resources and wildcard actions.
- Require independent approval for high-blast-radius privileges.
- Review nested groups, inherited roles, and trust policies.
- Remove ownerless accounts and roles.
- Revoke privileges after task completion.

### 18.3. Network and devices

- Permit management endpoints only through managed access brokers.
- Separate management networks from user/workload networks.
- Restrict egress from bastions and runners.
- Require compliant devices for privileged sessions.
- Block unnecessary direct paths and legacy management ports.
- Monitor changes to routes, DNS, firewalls, and proxies.
- Use ephemeral admin workstations or clean sessions where appropriate.

### 18.4. Management APIs

- Strong authentication and action/resource-level authorization.
- Scope tokens by API, environment, and time.
- Never use long-lived shared API keys.
- Verify audience, issuer, subject, and token binding where supported.
- Rate-limit and alert on sensitive actions.
- Audit changes to roles, policies, secrets, networks, and logging.
- Disable legacy APIs or unused operations.
- Never protect admin APIs solely by network location.

### 18.5. Automation and CI/CD

- Separate build, test, signing, and deployment identities.
- Use short-lived, isolated runners without shared workspaces.
- Protect branches, workflows, artifacts, and environment approvals.
- Pin dependencies/actions/images and verify provenance.
- Restrict secrets and cloud permissions per job.
- Require reviews for pipeline and IaC changes.
- Never run untrusted code with production credentials.
- Audit deployments and policy changes.

## 19. Detective and responsive controls

Management paths can be abused without generating unusual data-plane traffic. Detection must monitor administrative actions, identity relationships, and control-plane changes.

Signals to observe:

- Admin logins from unusual devices, locations, or times.
- MFA resets, factor enrollments, or recovery method changes.
- New or escalated group/role/policy bindings.
- Anomalous role assumptions/impersonation.
- Newly created service accounts/keys/tokens.
- Out-of-process PAM approvals or abnormally long sessions.
- Bastion sessions to previously unaccessed targets.
- Runners or pipelines calling out-of-scope APIs.
- Deployed images or artifacts lacking provenance.
- Changes to network routes, DNS, firewalls, or public exposure.
- Unusual KMS grants, secret accesses, or certificate issuances.
- Disabled audit logging, EDR, or monitoring.
- Break-glass usage outside an approved incident.

### 19.1. Sequence-based detection

A single event may be legitimate. Correlate events by session, actor, device, and target to detect sequences such as:

1. MFA reset or authentication factor addition.
2. Login from a new device.
3. JIT privilege request or role assumption.
4. Policy or service account modification.
5. Deployment or secret access.
6. Audit destination or security control change.

Build correlation rules around sequences, timing, and identity relationships. Avoid alerting solely on role names; examine actor, target, environment, and actual action.

### 19.2. Protecting independent audits

Ship critical audits to an account or system that management operators cannot alter or delete. Separate logging administration from management action execution. Monitor log gaps, ingestion delays, disabled sources, and retention changes.

### 19.3. Responding when a management path is compromised

Runbooks should define how to:

- Revoke sessions, tokens, keys, and certificates.
- Pause suspected JIT grants, runners, or automation.
- Block specific access channels or management endpoints.
- Restore roles/policies from known-good states.
- Inspect deployments, workload identities, secrets, and network changes.
- Preserve audits, session recordings, and forensic evidence.
- Hunt for persistence in groups, keys, federation, runners, and controllers.
- Confirm the data plane and business services are free from unauthorized control.
- Restore access safely via an independent recovery path.

Do not just reset the first account's password. If an attacker created other service accounts, trust relationships, runners, or credentials, the management path may still remain open.

## 20. Change management and lifecycle of management paths

Management paths change when adding cloud accounts, vendors, clusters, admin portals, automation jobs, or recovery methods. A minor change in group mappings or runner permissions can open a new path without altering network topology.

Reference lifecycle:

1. **Registration:** record interface, principal, owner, resources, and purpose.
2. **Classification:** determine criticality, blast radius, and data impact.
3. **Modeling:** document nodes, edges, trust boundaries, and transition conditions.
4. **Assessment:** identify privilege escalation, bypasses, and toxic combinations.
5. **Approval:** require owner and independent reviewer proportionate to impact.
6. **Implementation:** apply policies, JIT, network/device controls, and audits.
7. **Verification:** check effective permissions and test allowed/disallowed paths.
8. **Monitoring:** watch identities, sessions, APIs, and configuration drift.
9. **Review:** periodically reassess privileges, vendors, automation, and recovery.
10. **Decommissioning:** revoke identities, credentials, routes, endpoints, and trust relationships.

Every change must record actor, reviewer, ticket, target, before/after permissions, version, timestamp, and test results. For emergency changes, document justification and conduct post-change review immediately after service stabilization.

## 21. Prioritizing remediation by attack path

Not every node holds equal priority. Prioritization should reflect ability to open paths, ultimate impact, and controllability.

A practical assessment table:

| Factor | Question | High-priority signal |
|---|---|---|
| Entry exposure | How accessible is the starting point? | Internet-facing, vendor, or common identity |
| Identity assurance | Can the principal be compromised or spoofed? | Weak MFA, shared account, long-lived token |
| Transition power | Can it grant privileges or change policies? | Role grant, impersonation, pipeline write |
| Reach | How many resources are affected? | Organization, multi-account, cluster-wide |
| Impact | What consequence does the final action cause? | Secrets, signing keys, production data, security controls |
| Detection gap | Is the action chain detected? | Missing audits, logs under same admin authority |
| Recovery | Can isolation/recovery occur independently? | Recovery depends on same identity/control plane |

High-impact remediations typically include:

- Disabling or restricting unnecessary management interfaces.
- Removing broad trust relationships and redundant impersonation rights.
- Migrating long-lived credentials to workload identities/JIT.
- Separating author, approver, deployer, and audit privileges.
- Separating the management plane from user and workload networks.
- Enforcing device posture and phishing-resistant MFA.
- Scoping service accounts and CI/CD runners by resource.
- Protecting organization/root, PAM, KMS, and recovery identities.
- Moving audits to an independent location.
- Eliminating bypass paths and legacy endpoints.

### 21.1. Blocking high-value edges

Sometimes not every node can be changed immediately. Prioritize edges that transfer privileges or widen blast radius: group-to-role mappings, assume-role trusts, pipeline-to-production deployments, workload-to-secret accesses, or admin-to-audit configurations. A control on one key edge can sever multiple paths at once.

### 21.2. Measuring remediation effectiveness

After making changes, update the attack graph and verify:

- Was the edge eliminated, or simply shifted to another endpoint?
- Are there alternative paths via CLI/API or automation?
- Have effective permissions changed across all accounts/clusters?
- Have old tokens/sessions been revoked?
- Are audits and alerts still functioning?
- Does break-glass still work in legitimate emergencies?
- Were new dependencies or single points of failure introduced?

Do not mark a path closed merely because a policy file changed. Verify runtime behavior and appropriate evidence.

## 22. Illustrative scenarios

The following scenarios show how to analyze management paths. They are learning models, not instructions for exploiting a specific system.

### 22.1. Helpdesk to cloud administrator

**Starting point:** a helpdesk account authorized to reset MFA or update user attributes.

**Condition chain to evaluate:**

1. Can helpdesk alter authentication factors of privileged identities?
2. Are requester identity verification and independent approval required?
3. Do reset events generate alerts and separate audits?
4. Can the reset identity log into the admin portal?
5. Does the admin portal require device trust and phishing-resistant MFA?
6. Are cloud roles granted via JIT with narrow scope?

**Potential impact:** if steps are uncontrolled, an account support operation can become the initial step toward cloud administrative privileges.

**Controls:** separate helpdesk from privileged account recovery, require dual approval, send out-of-band notifications, restrict reset rights, and monitor reset-to-admin-login sequences.

### 22.2. Repository write to production deployment

**Starting point:** a contributor with permission to modify workflows or scripts in a repository.

**Condition chain to evaluate:**

1. Which runners can pull requests alter workflows to execute on?
2. Do runners receive production secrets or tokens?
3. Can artifacts or caches trusted by the release pipeline be modified?
4. Are required reviews enforced for workflows, IaC, and deployment manifests?
5. Which resources can the deployment identity update?
6. Are provenance/signatures verified prior to deploy?

**Potential impact:** source or pipeline write access can convert into the ability to modify production workloads.

**Controls:** separate untrusted CI from release CI, protect workflows, use ephemeral runners, restrict tokens, and separate deployment approvals.

### 22.3. Kubernetes deployment to secret access

**Starting point:** a principal authorized to update deployments in a namespace.

**Condition chain to evaluate:**

1. Can the deployment change image, command, volumes, or service account?
2. Does the attached service account have permission to read secrets or call cloud APIs?
3. Can Pods access nodes, the metadata service, or other namespaces?
4. Do admission policies block privileged containers and host mounts?
5. Do audits capture actor, diff, and rollout?

**Potential impact:** workload modification rights can turn into exercising the workload's identity and accessing resources permitted to that identity.

**Controls:** separate deploy rights from service account modification rights, restrict secret mounts, enforce admission policies, use narrowly scoped workload identities, and monitor deployment changes.

### 22.4. PAM administrator to audit suppression

**Starting point:** an operator authorized to administer PAM and recording settings.

**Condition chain to evaluate:**

1. Can the operator disable recording or change target policies?
2. Is independent approval required for PAM policy changes?
3. Are PAM audits shipped to another system?
4. Can an administrator delete or alter audits after exercising privileges?
5. Is there an alert when session recording stops or a log source disappears?

**Potential impact:** a privileged operator can degrade visibility and investigation of their own actions.

**Controls:** separate PAM administration from session usage, immutable/independent audits, dual control, and alerts when recording or log forwarding changes.

### 22.5. Vendor remote access to production

**Starting point:** a vendor account granted remote support access.

**Condition chain to evaluate:**

1. Does the account belong to a specific named individual with a sponsor?
2. Are MFA and device posture enforced?
3. Does the access broker restrict targets and timeframes?
4. Can tunnels be opened to other subnets?
5. Can credentials on the host be used to reach subsequent systems?
6. Is access revoked after the ticket and upon vendor offboarding?

**Potential impact:** a legitimate support session can open lateral movement paths if scope, tunneling, and local credentials are uncontrolled.

**Controls:** individual identities, JIT, target allowlists, session recording, blocking lateral routes, credential rotation, and sponsor reviews.

## 23. Scoped testing of management paths

Testing must be approved and define principals, targets, environments, time windows, and permitted actions. The objective is to verify controls prevent or record privilege transitions without making destructive changes.

Steps:

1. Reconcile inventories against interfaces, identities, roles, trusts, and network paths.
2. Verify effective permissions using test principals.
3. Check MFA, device posture, and session lifetimes.
4. Test the access broker against out-of-allowlist targets using test accounts.
5. Verify JIT approvals, expirations, and revocations.
6. Verify inability to self-grant and self-approve privileged rights.
7. Test group mappings, role assumptions, and impersonation within scope.
8. Verify service accounts hold only required permissions.
9. Verify runners do not receive production secrets from untrusted workflows.
10. Verify deployment approvals and artifact provenance.
11. Test cloud policies and Kubernetes RBAC with test principals.
12. Verify network changes require approval and generate audits.
13. Verify break-glass alerts, recording, expirations, and post-use reviews.
14. Verify audits are shipped to an independent system.
15. Simulate session/token revocation and confirm access is blocked.
16. Update the attack graph based on actual results.

Do not use real production accounts to test out-of-scope privileges. Use test identities, non-production resources, and approved change windows. When verifying a dangerous permission, prefer policy evaluation or simulation before executing resource-altering actions.

### 23.1. Evidence to preserve

Evidence should include:

- Inventory records and owner confirmations.
- Redacted role/policy snapshots with secrets removed.
- Network routes and access broker configurations.
- JIT requests, approvals, and expiration events.
- Session IDs and audit references.
- Pipeline runs, artifact digests, and deployment records.
- API action logs and control-plane audits.
- Allowed/denied test principal results.
- Attack graphs before and after remediation.
- Exceptions, limitations, and next review dates.

Never put tokens, passwords, private keys, or raw session secrets into test reports.

## 24. Attack path patterns and warning signs

| Pattern | Configuration or behavioral indicator | Priority controls |
|---|---|---|
| Identity recovery abuse | Helpdesk resets privileged MFA | Dual approval, out-of-band alerts |
| Group-to-admin escalation | Group membership maps to broad roles | Change approvals, membership audits |
| Token/role impersonation | Wildcard or broad-scope trust policies | Strict conditions, short-lived tokens |
| Bastion pivot | Tunneling/forwarding beyond targets | Target allowlists, session policies |
| Pipeline-to-production | Contributors edit workflows holding secrets | Workflow protection, isolated runners |
| Workload identity abuse | Broad deploy rights or secret mounts | RBAC, admission, workload identities |
| Control-plane takeover | Principal modifies IAM/network/logging | Separation of duties, independent audits |
| Vendor lateral movement | Remote sessions have broad routing | JIT, segmented access, recording |
| Secret control path | Can edit workloads or key policies | Separate deploy/use/key-admin rights |
| Audit suppression | Can disable recording or change sinks | Immutable audits, independent alerts |
| Recovery path abuse | Break-glass lacks expiry or post-review | Dual custody, alerts, rotation |
| Legacy management access | Ownerless legacy endpoints | Decommissioning, discovery, monitoring |

## 25. Management path inventory example

The YAML example below illustrates a hypothetical production cloud management path. Values merely demonstrate inventory structure.

~~~yaml
management_path:
  id: mp-cloud-prod-001
  name: production-cloud-admin
  owner_team: platform-security
  environment: production
  criticality: critical

  entry:
    type: human_identity
    identity_provider: corporate-idp
    authentication:
      mfa: phishing-resistant
      session_max_minutes: 60
    device:
      required: managed-admin-workstation
      posture_check: required

  access_channel:
    type: ztna
    target_allowlist:
      - cloud-admin-portal
      - approved-management-api
    direct_access: denied
    session_recording: required

  privilege:
    broker: pam
    just_in_time: true
    approval_count: 2
    max_grant_minutes: 30
    auto_revoke: true

  management_interface:
    type: cloud-control-plane
    allowed_actions:
      - inspect-resource
      - update-approved-configuration
    prohibited_actions:
      - disable-independent-audit
      - modify-root-recovery

  identity_scope:
    account_scope: production-account
    role: scoped-platform-operator
    impersonation: denied
    long_lived_keys: prohibited

  evidence:
    identity_events: required
    session_events: required
    control_plane_audit: independent-sink
    alert_on_privilege_change: true

  recovery:
    break_glass: separate-process
    dual_custody: true
    post_use_review: required
~~~

An inventory does not enforce policies by itself. Reconcile against actual IdP, ZTNA, PAM, cloud IAM, and audits. If a component does not yet support a declared attribute, document the gap and compensating controls.

## 26. Attack graph data example

A graph can be stored as nodes/edges to query, compare across reviews, or generate reports. The following JSON example uses synthetic nodes.

~~~json
{
  "graph_id": "management-path-example",
  "nodes": [
    {
      "id": "n1",
      "type": "identity",
      "name": "employee-account",
      "trust": "authenticated-user"
    },
    {
      "id": "n2",
      "type": "access-broker",
      "name": "ztna-gateway"
    },
    {
      "id": "n3",
      "type": "privilege-broker",
      "name": "pam-jit"
    },
    {
      "id": "n4",
      "type": "management-api",
      "name": "cloud-control-plane"
    },
    {
      "id": "n5",
      "type": "resource",
      "name": "production-workload"
    }
  ],
  "edges": [
    {
      "from": "n1",
      "to": "n2",
      "action": "connect",
      "condition": "device-compliant-and-mfa"
    },
    {
      "from": "n2",
      "to": "n3",
      "action": "request-privilege",
      "condition": "approved-ticket"
    },
    {
      "from": "n3",
      "to": "n4",
      "action": "open-scoped-session",
      "condition": "jit-grant-active"
    },
    {
      "from": "n4",
      "to": "n5",
      "action": "update-approved-resource",
      "condition": "resource-scope-matches"
    }
  ]
}
~~~

In real graphs, attach evidence references, confidence, owners, validity periods, and policy versions to each edge. Never store secrets or unnecessary personal identifiers in the graph.

## 27. Metrics for tracking management paths

Metrics should surface exposure growth and control quality, not just count admin accounts.

| Metric | Meaning |
|---|---|
| Privileged identities with owners | Percentage of privileged identities with accountable owners |
| JIT grants without expiration | Temporary privileges lacking revocation deadlines |
| Direct management endpoints | Endpoints reachable outside brokers |
| Unreviewed cross-account trusts | Trust relationships that may open cross-account paths |
| Service accounts with long-lived keys | Workload identities still relying on long-lived credentials |
| Pipelines with production permissions | Number of workflows/runners able to alter production |
| Break-glass usage | Frequency and legitimacy of emergency access |
| Audited management actions | Audit coverage of sensitive actions |
| Audit source gaps | Log sources lost or stopped shipping |
| Unresolved critical attack paths | Verified paths leading to critical assets |
| Remediation recurrence | Management path flaws reappearing after closure |

Define owners, measurement sources, cadences, thresholds, and actions for every metric. Do not use a single aggregate percentage to mask one path capable of controlling the entire environment.

## 28. Management path inventory and governance checklist

- [ ] Inventoried IdP, federation, group mappings, and recovery channels.
- [ ] Identified administrative devices and device posture requirements.
- [ ] Inventoried VPN, ZTNA, bastions, proxies, and remote support.
- [ ] Inventoried PAM, JIT/JEA, approvals, and session recording.
- [ ] Inventoried all portals, CLIs, APIs, and management endpoints.
- [ ] Identified control planes for cloud, Kubernetes, network, storage, and databases.
- [ ] Listed human, vendor, service, and automation identities.
- [ ] Analyzed effective permissions, inheritance, delegation, and impersonation.
- [ ] Identified permissions able to grant privileges, create credentials, or edit policies.
- [ ] Inventoried CI/CD, IaC, runners, artifact registries, and GitOps.
- [ ] Assessed secret managers, KMS, CAs, and certificate issuance paths.
- [ ] Checked direct paths, legacy endpoints, and network bypasses.
- [ ] Modeled trust boundaries, nodes, edges, and transition conditions.
- [ ] Recorded evidence and confidence for each critical edge.
- [ ] Identified toxic combinations and blast radius.
- [ ] Protected root, organization admin, and break-glass access.
- [ ] Separated author, approver, deployer, operator, and audit privileges.
- [ ] Configured alerts for role changes, impersonation, secret access, and audit suppression.
- [ ] Shipped critical audits to an independent system.
- [ ] Tested JIT expiration, session revocation, and access denial using test identities.
- [ ] Prepared runbooks to isolate compromised management paths.
- [ ] Verified remediation against effective permissions and runtime state.
- [ ] Established owners, review dates, and decommissioning procedures for each interface.
- [ ] Tracked open critical attack paths and remediation times.

## Conclusion

A management path is a chain of identities, devices, access brokers, privileged rights, management interfaces, control planes, and automation capable of controlling resources. A weakness in helpdesk, federation, bastions, PAM, CI/CD, workload identities, or recovery processes can become a stepping stone to broad administrative authority. Inventory both direct interfaces and indirect paths; model nodes, edges, trust boundaries, and execution conditions; assess effective permissions alongside toxic combinations; constrain privileges with strong MFA, device trust, JIT, and least privilege; separate edit, approval, deployment, and audit duties; and monitor administrative action sequences. After every remediation, verify that the path is severed in runtime configurations and that no alternative paths remain via APIs, CLIs, or automation.
