# Resource ownership

## Learning objectives

After this lesson, you can:

- Explain resource ownership and distinguish an owner from a creator, administrator, operator, custodian, and data subject.
- Inventory resources linked to business owner, technical owner, steward, environment, classification, and lifecycle.
- Identify relationships between principals, resources, tenants, projects, accounts, and policies.
- Design owner permissions following least privilege, separation of duties, and time-bound delegation.
- Control ownership for cloud resources, databases, storage, API objects, repositories, packages, domains, certificates, and service identities.
- Detect orphan resources, shared ownership, stale owners, and unowned resources.
- Manage creation, transfer, owner changes, permission revocation, and controlled decommissioning.
- Prevent authorization flaws such as Broken Object Level Authorization (BOLA/IDOR) when applications verify resource ownership.
- Protect ownership metadata, audit trails, and access review processes.
- Test resource ownership within an approved scope using dedicated principals and fixtures.

## 1. What is resource ownership?

**Resource ownership** is the managed relationship between a resource, an accountable entity, and the set of permissions allowed on that resource. A resource can be data, a cloud resource, an API object, a repository, a package, a domain, a certificate, a secret, a service account, or an infrastructure component.

In technical systems, an owner is typically a user, team, service identity, or organizational unit designated to take responsibility for the purpose, access permissions, operations, protection, and lifecycle of the resource.

Ownership is not merely a metadata field. It must be linked to enforced policies to answer:
- Who holds business and technical accountability?
- Who can read, modify, share, transfer, or delete the resource?
- Who approves others' access permissions?
- Who handles related alerts and incidents?
- Which project, tenant, account, or environment does the resource belong to?
- When an owner leaves the organization, who assumes responsibility?

### 1.1. Ownership does not equate to admin privileges

An owner may be permitted to manage certain properties of a resource without holding full control over the underlying platform or account containing it. An administrator may manage the platform without being the business owner of the data. An operator may operate a service without being permitted to read data contents.

Separate responsibilities and actual permissions:
- **Business owner:** decides purpose, criticality, and permitted user groups.
- **Technical owner:** responsible for design, operations, and troubleshooting technical failures.
- **Data owner or data steward:** manages classification, quality, retention, and data sharing.
- **Platform administrator:** manages the platform and policies within assigned scope.
- **Operator:** executes operational tasks according to runbooks.
- **Resource creator:** the principal that created the resource; the creator is not inherently the long-term owner.
- **Resource custodian:** stores or safeguards the resource at the owner's direction.

### 1.2. Example

A bucket containing payment reports may have:
- Business owner: Finance team.
- Technical owner: Data Platform team.
- Data steward: person responsible for classification and retention.
- Runtime identity: workload reading data under restricted permissions.
- Cloud administrator: administers the account without using those privileges to read business data routinely.

This role separation clarifies accountability and limits overly broad permissions.

## 2. Why does resource ownership belong to the access-control attack surface?

A resource without a clear owner often has no one reviewing permissions, handling alerts, or deciding when to revoke access. A resource with an incorrect owner or manipulated metadata can also lead to erroneous access permissions.

Common risks:
- Resources created by employees who have left the organization.
- Owners that are individual accounts or inactive service accounts.
- Teams holding management permissions without data accountability.
- Users modifying an owner field to hijack object management privileges.
- APIs checking that a user is logged in without checking permissions on the specific resource.
- Resources moved between projects or tenants while legacy ACLs remain.
- Shared resources granted broad permissions across multiple teams.
- Resources lacking owner tags/labels and thus skipped during access reviews.
- Permissions inherited from folders, projects, or cloud accounts exceeding needs.
- Offboarding processes revoking the user while forgetting created tokens, keys, repositories, and resources.

Ownership is an input to authorization, governance, and incident response. If ownership is wrong, controls built upon it can also fail.

## 3. Resource types to inventory

Resource ownership should cover both data assets and technical assets.

| Resource group | Examples | Ownership to identify |
|---|---|---|
| Application/API | Service, endpoint, API object | Business owner, service owner |
| Cloud compute | VM, function, container, cluster | Workload owner, platform owner |
| Data store | Database, bucket, table, cache | Data owner, custodian |
| Network | VPC/VNet, subnet, firewall, load balancer | Network owner, service consumer |
| Identity | User, group, role, service account | Identity owner, approver |
| Secret/key | API key, certificate, signing key | Secret owner, rotation owner |
| Source code | Repository, branch, package | Code owner, maintainer |
| Domain/DNS | Domain, zone, record | Domain owner, DNS operator |
| Messaging | Queue, topic, event stream | Producer/consumer owner |
| Artifact | Image, package, build output | Publisher, consuming service |
| SaaS | Workspace, integration, application | Business sponsor, technical admin |
| Backup | Snapshot, archive, recovery copy | Data owner, recovery owner |

The inventory must include active resources, temporary resources, shared resources, and data copies. Inventorying only cloud VMs or primary repositories misses permissions and data residing elsewhere.

## 4. Ownership model and roles

A sound ownership model defines roles, responsibilities, and approval authority for each resource type.

### 4.1. Business owner

The business owner is accountable for business purpose, criticality, user groups, and sharing decisions. They typically approve who may use the data or service, without necessarily operating infrastructure directly.

### 4.2. Technical owner

The technical owner is responsible for design, configuration, availability, patching, backups, monitoring, and fault handling. The technical owner must understand dependencies and access paths to the resource.

### 4.3. Data owner and data steward

The data owner determines usage purposes and data access rights under organizational policy. The data steward maintains metadata, classification, quality, lineage, retention, and sharing rules.

### 4.4. Platform owner

The platform owner manages shared platforms such as cloud accounts, clusters, database services, identity platforms, or artifact registries. They are responsible for guardrails and the control plane.

### 4.5. Custodian and operator

The custodian safeguards data or assets. The operator performs backups, restores, deployments, patching, or operations within assigned permissions. Never grant content-read privileges automatically simply for operating storage.

### 4.6. Security owner

The security owner advises on policies, reviews risks, tracks exceptions, and verifies controls. This role does not replace the accountability of business or technical owners.

### 4.7. One person may hold multiple roles

In small teams, one person may be both business owner and technical owner. Nonetheless, sensitive decisions—such as self-approving admin rights, modifying audits, or deleting evidence—still require appropriate separation of duties.

## 5. Ownership metadata and inventory

Ownership metadata describes who is accountable for a resource. Metadata must be consistent, have an authoritative source, and stay updated across the lifecycle.

### 5.1. Recommended metadata fields

| Field | Purpose |
|---|---|
| Resource ID | Stable identifier |
| Resource type | Resource category |
| Resource name | Display name |
| Business owner | Team or role with business accountability |
| Technical owner | Team or role with technical accountability |
| Data steward | Person managing data metadata |
| Tenant/project | Organizational scope |
| Environment | Development, test, staging, or production |
| Classification | Sensitivity level |
| Criticality | Importance level |
| Lifecycle state | Active, temporary, deprecated, or retired |
| Created by | Principal that created the resource |
| Created at | Creation timestamp |
| Access policy | Policy/ACL/RBAC reference |
| Dependencies | Related resources |
| Review date | Most recent access review date |
| Expiry/retention | Expiration or retention policy |
| Evidence | Ticket, approval, or IaC reference |

### 5.2. Metadata must not contain secrets

The inventory may record secret references, key identifiers, or vault paths, but never secret values. Do not place private keys, tokens, or passwords into tags, labels, annotations, or tickets.

### 5.3. Authoritative metadata source

Define the source of truth for owners: service catalog, CMDB, resource registry, IaC repository, or ownership database. If multiple sources can write the same field, define precedence and a reconciliation process.

### 5.4. Metadata must be validated

Owner fields must point to valid teams or identities. Reject arbitrary personal emails, non-existent teams, or decommissioned service accounts. For production resources, require an owner and a backup owner.

### 5.5. Ownership freshness

Owners can change during reorganizations, service handoffs, or project completions. Schedule periodic confirmations and update metadata upon organizational changes.

## 6. Principals, resources, and ownership relationships

Authorization generally decides whether a principal can perform an action on a resource in a specific context.

A decision can be represented by these components:
- Subject/principal: user, group, service account, or workload identity.
- Action: read, write, update, share, approve, transfer, or delete.
- Resource: accessed object or asset.
- Relationship: owner, member, editor, viewer, custodian, or delegate.
- Context: tenant, project, environment, device, risk, and time.
- Policy: rules allowing or denying the action.

### 6.1. Ownership relationships

Do not merely store an owner ID on a resource; define what the relationship means and how policies evaluate it. For example, an owner may manage collaborators yet still be prohibited from self-granting read access to sensitive data if policy requires data owner approval.

### 6.2. Stable identity

Use immutable IDs or stable principal identifiers rather than mutable display names or emails. When a user changes their name or email, relationships must never inadvertently point to someone else.

### 6.3. Deleted identities

If a principal is deleted or disabled, resources must not automatically become public or lose governance. Ownership must transfer to an approved team/role.

### 6.4. Group ownership

Teams/groups are usually better suited than individual users for long-lived resources. However, group memberships must be reviewed and the group itself must have an owner.

## 7. Ownership and access-control models

Ownership can be implemented via several models. No single model automatically solves every case.

### 7.1. ACL (Access Control List)

ACLs list principals and permissions per resource. ACLs are flexible but can grow complex, accumulate stale entries, or create duplicate permissions.

### 7.2. RBAC (Role-Based Access Control)

RBAC assigns roles to users/groups, and roles carry permissions—such as `resource-owner`, `editor`, `viewer`, or `auditor`. Role scope must be bounded by project, tenant, or resource.

### 7.3. ABAC (Attribute-Based Access Control)

ABAC makes decisions based on attributes of the subject, resource, and context. For example, permitting only the team owning a project to access resources with a matching classification in allowed environments.

### 7.4. ReBAC (Relationship-Based Access Control)

ReBAC relies on relationships between principals and resources, such as owner, member, parent, delegate, or collaborator. This model is effective for folder hierarchies, organizations, projects, and shared documents.

### 7.5. Hybrid models

A system may use RBAC for baseline roles, ReBAC for ownership relationships, and ABAC for contextual conditions. Define allow/deny precedence clearly and avoid conflicting policies.

## 8. Owner permissions and least privilege

An owner needs sufficient permissions to fulfill responsibilities but should not hold unrestricted rights over the system hosting the resource.

A reference permission matrix:

| Action | Owner | Editor | Viewer | Custodian |
|---|---:|---:|---:|---:|
| View metadata | Yes | Yes | Yes | Yes |
| Read content | Per policy | Per grant | Per grant | When needed |
| Modify content | Per policy | Yes | No | No |
| Manage collaborators | Restricted | Not by default | No | No |
| Transfer ownership | With approval | No | No | No |
| Delete resource | With approval | Not by default | No | Per runbook |
| Modify audit policy | Not by default | No | No | No |
| Administer platform | Not by default | No | No | No |

This matrix is illustrative. Actual permissions depend on classification, resource type, and organizational policy.

### 8.1. Owners do not automatically read all data

A technical owner can manage a resource's lifecycle without reading personal data or business secrets. Separate metadata administration from data access.

### 8.2. Collaborator management permissions

If an owner is allowed to invite others, restrict grantable roles, allowed domains, and grant durations. For sensitive data, require separate approval.

### 8.3. Delete and transfer permissions

Deletion and transfer can cause data loss or alter accountability. Require confirmation, approval, retention checks, and auditing.

## 9. Delegation and temporary ownership

Delegation allows a principal to act on an owner's behalf for specific actions within a bounded time or scope.

### 9.1. Delegation scope

Specify resource, action, tenant, duration, and conditions. Avoid delegating full admin rights when only a single task needs execution.

### 9.2. Delegation does not transfer accountability indefinitely

The owner remains responsible for selecting the delegate and reviewing grants per policy. Delegates must understand permission boundaries and how the assignment terminates.

### 9.3. Temporary ownership

Temporary ownership can be used when an owner is on leave or transitioning projects. It must have start/end times, an approver, auditing, and automatic revocation.

### 9.4. Break-glass

Emergency access requires justification, MFA, approval or post-review, short duration, and independent auditing. Never turn break-glass into a routine operational path.

### 9.5. Delegation chains

Restrict whether a delegate can further grant permissions to others. Without controls, permissions can spread across multiple hops and become difficult to revoke.

## 10. Ownership lifecycle

Ownership must be managed from creation through resource retirement.

~~~mermaid
flowchart TD
    A[Request resource] --> B[Assign accountable owner]
    B --> C[Provision with metadata and policy]
    C --> D[Operate and review access]
    D --> E{Ownership change?}
    E -- No --> D
    E -- Yes --> F[Approve transfer]
    F --> G[Reconcile access and dependencies]
    G --> D
    D --> H[Retire resource]
    H --> I[Archive or delete under retention policy]
    I --> J[Revoke identities and close inventory]
~~~

### 10.1. Create

Resource requests require purpose, owner, classification, environment, data source, and retention. Provisioning succeeds only when mandatory metadata and policies are attached.

### 10.2. Assign

Designate a business owner and technical owner. Critical resources need a backup owner or designated fallback team.

### 10.3. Operate

Monitor access, dependencies, cost, patching, backups, and alerts. Owners must know how to receive notifications and respond to incidents.

### 10.4. Review

Review permissions, owners, collaborators, service identities, and exceptions on schedule or upon events.

### 10.5. Transfer

Ownership transfers require approval, recipient confirmation, and reconciliation of permissions, secrets, automation, billing, and dependencies.

### 10.6. Retire

Decommissioning must account for retention, legal hold, backups, downstream consumers, and leftover permissions. Revoke identities and update the inventory.

## 11. Orphan resources and stale ownership

An **orphan resource** is a resource without an accountable owner or no longer linked to an active project/service. **Stale ownership** occurs when owner metadata is no longer accurate.

Examples:
- A bucket created by a contractor who left the organization.
- A DNS record pointing to a decommissioned service.
- A service account belonging to a retired project.
- A snapshot lacking an owner or retention policy.
- A repository with no active maintainers.
- A cloud resource tagged with a non-existent personal email as owner.

### 11.1. Detection signals

- Owner identity is no longer active.
- Team/group has been deleted or renamed.
- Resource has no activity yet still retains active permissions.
- Missing ticket or service catalog entry.
- Resource not managed by IaC.
- Missing or invalid owner tags/labels.
- Certificates, keys, or tokens without a rotation owner.
- Ongoing costs or network traffic after decommissioning.

### 11.2. Do not auto-delete immediately

An orphan resource might still serve a critical system or constitute evidence. Before deleting:
1. Verify resource ID, dependencies, and data classification.
2. Trace the owner via service catalog, audits, and deployment metadata.
3. Contact the responsible team per procedure.
4. Check backups, retention, and legal holds.
5. Transfer ownership or decommission with approval.
6. Save evidence and update the inventory.

### 11.3. Quarantine

When no owner can be identified and the resource poses risk, permissions or network access can be restricted under incident/change management procedures. Do not alter production-serving resources based solely on missing tags.

## 12. Ownership in cloud accounts and projects

Cloud resources may belong to accounts, subscriptions, projects, folders, or organizations. Ownership should reflect both platform governance and workload accountability.

### 12.1. Account ownership

Each cloud account/subscription needs a business sponsor, platform owner, security contact, and billing owner. Avoid unowned accounts or accounts tied solely to personal credentials.

### 12.2. Resource tags and labels

Tags/labels can store owner team, service, environment, cost center, data classification, and expiry. Tags assist inventory and automation, but they are not authorization evidence if users can freely modify them.

### 12.3. IAM boundaries

Separate account, project, resource group, and workload management permissions. A workload owner does not need global organization or billing administration privileges.

### 12.4. Cross-account resources

When sharing resources across accounts, define provider owner, consumer owner, permissions, data flow, and duration. Review trust policies and resource policies on both sides.

### 12.5. Resource hierarchies

Permissions can inherit from organizations, folders, projects, or resource groups. Evaluate effective permissions instead of inspecting only direct resource ACLs.

## 13. Ownership in databases and data stores

Data stores typically hold sensitive data and span multiple permission layers: platform, database, schema, table, row, and object.

### 13.1. Data owners and database administrators

Data owners determine purpose and authorized consumer groups. Database administrators operate the engine, backups, and performance. DBAs do not inherently have a business need to read all data.

### 13.2. Schema and table ownership

Assign owners for schemas, tables, views, and stored procedures. Review `ALTER`, `DROP`, `GRANT`, and ownership transfer permissions. Avoid objects owned by inactive individual users.

### 13.3. Row-level ownership

In multi-tenant systems, rows may belong to a tenant or account. The server must verify relationships from the authenticated principal; never trust a client-sent `owner_id`.

### 13.4. Backups and replicas

Snapshots, exports, replicas, and warehouse copies also require owners, classifications, retention, and access policies. An owner on the source resource does not automatically protect every copy.

### 13.5. Data lineage

Document data sources, consumers, transformations, and destinations. When ownership or classification changes, identify downstream copies requiring updates.

## 14. Ownership in object storage and file resources

Object storage and file shares may support ACLs, bucket policies, folder permissions, signed URLs, or share links.

Check:
- Bucket/container owner and data owner.
- Object-level ACLs if supported by the platform.
- Public access and anonymous read settings.
- Cross-account policies.
- Presigned URLs and expiry.
- Shared folders and inherited permissions.
- Versioning, retention, and legal hold.
- Backup/replication targets.
- File uploads and temporary objects.
- Object tags and classification.

### 14.1. Owner metadata does not grant permission by itself

A client-written `owner_id` metadata field must never be used directly to allow reads/writes. The server must verify resource relationships from a trusted source.

### 14.2. Share links

Share links can grant access outside membership. Record owner, scope, expiry, recipient, and auditing. Restrict public links for sensitive data.

### 14.3. Temporary uploads

Temporary files need an upload session owner, TTL, and cleanup. Verify that objects cannot be moved into public or shared buckets through default policies.

## 15. Ownership in APIs and applications

APIs commonly operate on client-sent resource IDs. This is where ownership checks must be enforced on every request.

### 15.1. BOLA/IDOR

Broken Object Level Authorization occurs when an application authenticates the user without verifying the user's permission on the specific object. An attacker can swap IDs in URLs/bodies to access someone else's objects.

### 15.2. Server-side ownership checks

Each read/update/delete/share operation must:
- Authenticate the principal.
- Load the resource from a trusted data store.
- Determine tenant/project/owner relationships from server-side records.
- Evaluate the action against policy.
- Deny by default when the relationship is missing or unclear.
- Record audits for sensitive actions.

### 15.3. Do not trust `owner_id` from the client

Clients can send `owner_id`, `tenant_id`, `project_id`, or `role`. These values are merely inputs; the server must validate them against the verified identity and authorization context.

### 15.4. Create operations

When creating a resource, the server should assign owner/tenant from the authenticated principal or verified workflow. Do not allow clients to create objects under another tenant merely by passing an owner ID.

### 15.5. Transfer operations

Ownership transfer is a dedicated action requiring policy, approval, and auditing. Disallow directly updating the owner field via standard update endpoints.

### 15.6. Nested resources

If a resource resides within a project/folder/organization, check permissions on both the parent relationship and the child. Prevent valid IDs whose parent does not belong to the caller's tenant.

## 16. Ownership in repositories, packages, and artifacts

Source repositories, packages, and artifacts need owners to manage vulnerabilities, secrets, releases, and deprecation.

### 16.1. Repository owners

Assign a team owner, backup maintainer, `CODEOWNERS`, and escalation contact. Repository admin permissions must be restricted and reviewed.

### 16.2. Package namespaces

Packages may be published by bots or service accounts. Identify namespace owners, publisher identities, consumers, and transfer/deprecation procedures.

### 16.3. Artifact provenance

Record source commit, builder identity, artifact digest, and release owner. Do not rely solely on file names or mutable tags to determine provenance.

### 16.4. Repository transfers

When transferring repositories between organizations, inspect collaborators, deploy keys, webhooks, app installations, packages, secrets, CI environments, and release permissions.

### 16.5. Orphan packages

Unmaintained packages may still be used by consumers. Assign a new owner, notify consumers, and plan for patching or deprecation.

## 17. Ownership of service identities and automation

Service accounts, API tokens, workload identities, and bots often outlive the individuals who created them.

Identify:
- Business purpose.
- Technical owner and backup owner.
- Runtime consumers.
- Resource scope.
- Credential source and rotation owner.
- Expiry or review date.
- Permissions and trust relationships.
- Monitoring and incident contacts.
- Decommissioning dependencies.

### 17.1. Never use personal users as sole owners

Automation needs team owners and dedicated service identities. When an employee leaves the organization, pipelines must neither break nor retain uncontrolled personal credentials.

### 17.2. Service identity ownership

The owner is responsible for approving scope and rotation. Not every owner needs to view secret values; secret read permissions should be separated.

### 17.3. Tokens and keys

Bind keys to specific workloads and resources. Track last-used timestamps, expiry, scope, and owner. Revoke tokens with no remaining consumers or unknown owners.

### 17.4. Automation transfers

When transferring services, update identities, secrets, webhooks, schedules, runners, and alert destinations. Verify consumers have switched to the new identity before revoking the old identity.

## 18. Ownership of domains, DNS, and certificates

Domains, DNS zones, records, and certificates directly affect routing, trust, and service impersonation risks.

### 18.1. Domain ownership

Record legal/organizational owner, registrar account owner, renewal contact, and technical DNS owner. Use organizational accounts and MFA; never register critical domains under personal emails.

### 18.2. DNS ownership

Every critical zone and record needs an owner, purpose, target service, and expiry. Remove stale records under change control to reduce dangling DNS and subdomain takeover risks.

### 18.3. Certificate ownership

Bind certificates to service owner, issuer, SANs, expiry, renewal automation, and private key custodian. Private keys require dedicated access permissions and auditing.

### 18.4. Transfers and decommissioning

When transferring domains or services, inspect DNS, certificates, CAA, validation records, renewal jobs, secrets, and dependencies. Never let domains expire while consumers or identity links still depend on them.

## 19. Ownership in message brokers and integrations

Queues, topics, event streams, webhooks, and integrations can carry sensitive data or trigger downstream actions.

Identify:
- Producer owner and consumer owner.
- Data classification and schema owner.
- Topic/queue permissions.
- Retention and replay policies.
- Dead-letter queue owner.
- Encryption and key owner.
- Webhook endpoint owner.
- Retry, delivery, and incident contacts.
- Decommissioning dependencies.

### 19.1. Producers and consumers

Producers are accountable for event contents and schemas; consumers are accountable for processing and access control. Platform owners manage the broker without replacing data owners.

### 19.2. Shared topics

Shared topics need contracts, owners, tenant boundaries, ACLs, and quotas. Do not allow new consumers to automatically receive all events simply because they can connect to the broker.

### 19.3. Webhook ownership

Webhooks need owners for both sender and receiver, endpoint verification, signing secrets, expiry, and rotation procedures. Unowned endpoints must be reviewed and revoked.

## 20. Shared resources and joint ownership

Shared resources serve multiple teams, services, or tenants. Ownership must designate one accountable owner alongside consumers.

### 20.1. Single accountable owner

A resource may have many stakeholders, yet one role/team must hold final accountability. Avoid "everybody owns it" situations where nobody acts.

### 20.2. Consumer agreements

Document consumers, use cases, data scopes, quotas, permissions, and SLAs. Consumers receive only the permissions needed for the integration.

### 20.3. Change coordination

Schema, policy, endpoint, or retention changes require consumer notification. Provide compatibility windows and an owner to coordinate breaking changes.

### 20.4. Shared administrators

Shared platform administration must be separated from reading tenant data. Use just-in-time access and auditing for support tasks.

### 20.5. Cost and quota owners

Identify who is accountable for cost, quotas, and capacity. Resources lacking a cost owner can persist indefinitely, wasting resources or expanding the attack surface.

## 21. Multi-tenant ownership and tenant isolation

In multi-tenant systems, resources belong to tenants, organizations, workspaces, or customer accounts. Tenant ownership must be determined from verified identities and server-side relationships.

### 21.1. Tenant context

Derive the tenant from authenticated sessions, verified token claims, or server-side mappings. Do not trust tenant IDs from queries/bodies without verification.

### 21.2. Data isolation

Every query must enforce tenant boundaries. Use database row-level security, separate schemas/databases, partitions, or service-level authorization depending on architecture.

### 21.3. Cross-tenant sharing

Sharing across tenants is a distinct action requiring approval, scope, recipient, expiry, and auditing. Do not allow one tenant's owner to add principals from another tenant if policy forbids it.

### 21.4. Tenant migration

When moving resources to a new tenant, reconcile ACLs, encryption keys, backups, audits, billing, and downstream integrations. Verify the resource is no longer accessible via the old tenant outside retention policies.

### 21.5. Tenant deletion

Tenant deletion must address child resources, shared resources, backups, legal holds, tokens, webhooks, and domains—not just the main tenant record.

## 22. Ownership transfer and change of control

Transfers are critical changes because they shift management rights, data, billing, and incident accountability.

### 22.1. Pre-transfer checks

- Identify resource ID and resource type.
- Verify current owner and authority to request.
- Verify receiving owner/team.
- Check classification and policies.
- Identify dependencies and consumers.
- Check retention/legal holds.
- List related ACLs, roles, secrets, and automation.
- Obtain approvals proportional to sensitivity.

### 22.2. Executing the transfer

Use an audited workflow. Update owner metadata, policies, billing, alerts, and the service catalog in the designed sequence. Avoid intermediate states where a resource has no owner or unnecessarily retains two admin owners.

### 22.3. Reconciling access

After transfer:
- Revoke old permissions no longer needed.
- Grant permissions to the receiving team under least privilege.
- Update service accounts and deployments.
- Verify data access and network paths.
- Check backup and recovery owners.
- Verify audit logs record actor and timestamp.

### 22.4. Failed transfers

Maintain a rollback procedure or owned pending state. Never leave partial transfers with inconsistent metadata and permissions.

## 23. Decommissioning and leftover permissions

When a resource is no longer used, the ownership lifecycle must close safely.

### 23.1. Pre-decommission review

Verify:
- Consumers and dependencies.
- Data retention and legal holds.
- Backups, replicas, and archives.
- DNS, certificates, and endpoints.
- Service accounts, tokens, keys, and webhooks.
- Billing and licenses.
- Monitoring and alerts.
- Resource owner and approver.

### 23.2. Revoke access

Revoke obsolete ACLs, roles, share links, API keys, deploy keys, service identities, and cross-account trusts. Inspect inherited permissions or parent-level policies.

### 23.3. Data disposition

Archive, delete, or anonymize according to policy. Verify copies and backups follow retention rules; do not destroy evidence needed for active incidents or legal holds.

### 23.4. Close inventory

Mark as retired/decommissioned, recording date, approver, evidence, and dependency closure. Do not reuse resource names or identifiers in ways that cause confusion with old resources.

## 24. Ownership metadata integrity

Owner metadata can be modified via APIs, IaC, consoles, or automation. If authorization trusts unprotected metadata, attackers can hijack ownership.

### 24.1. Only server-side or control plane may update

Never allow clients to set owner fields in ordinary requests. Upon resource creation, the server assigns the owner from the authenticated principal or provisioning workflow.

### 24.2. Protect owner fields

Apply separate policies for updating owners, transfers, and reassignments. Require approvals, re-authentication, or dual control for sensitive resources.

### 24.3. Immutable auditing

Record old owner, new owner, actor, reason, approval, timestamp, and source. Audits must be protected against tampering by the party executing the transfer.

### 24.4. Metadata drift

Reconcile owner tags/labels against the service catalog and identity directory. Alert on non-existent owners or out-of-workflow changes.

### 24.5. Conflicting sources

If a tag says team A while the CMDB says team B, do not guess whichever looks plausible. Flag the conflict, trace the source of truth, and require authoritative owner confirmation.

## 25. Access reviews and recertification

Access reviews verify that principals still require permissions and owners remain accountable.

### 25.1. Scheduled reviews

Frequency depends on classification, criticality, regulations, and threat models. Production resources, sensitive data, admin roles, and shared platforms require more frequent reviews.

### 25.2. Event-driven reviews

Review when:
- Employees leave the organization or switch teams.
- Contractors end engagements.
- Resources change owners/projects/tenants.
- Service accounts rotate or decommission.
- Resources change between public and private.
- Incidents or access anomalies occur.
- Classification or data purpose changes.

### 25.3. Review contents

Owners confirm business need, principals, roles, scopes, expirations, last-used status, delegations, and inherited permissions. Do not merely send a list and rubber-stamp retaining everything.

### 25.4. Remediation

Revoke excess permissions, replace stale owners, update metadata, handle orphan resources, and record evidence. For critical production permissions, verify post-remediation state.

### 25.5. Reviewer independence

Permission requesters should not self-approve their own permissions when policy mandates independent approval. Separate reviewers and resource owners according to risk level.

## 26. Monitoring and auditing ownership

Ownership events are critical signals of privilege escalation or shifting accountability.

### 26.1. Events to record

- Resource create/delete/transfer.
- Owner or backup owner changes.
- Team/group membership changes.
- ACL, role, and policy updates.
- Delegate grants/revocations.
- Resource sharing/public exposure.
- Cross-account or cross-tenant grants.
- Secret/key/certificate ownership changes.
- Service identity create/disable/rotate.
- Resource tag/label changes.
- Access review decisions.
- Decommissioning and restores.

### 26.2. Anomaly indicators

- Users assigning themselves as owners.
- Owners switched to personal emails or unfamiliar identities.
- Production resources losing owners.
- Owner changes without approval.
- ACLs becoming broader after transfers.
- Resources shared cross-tenant outside policy.
- Orphan resources with network/public exposure.
- Unowned service accounts still active.
- Audit logging disabled or retention reduced.
- Mass resource creation by unusual principals.

### 26.3. Safe logging

Record resource ID, old/new owner identifiers, actor, action, approval reference, and timestamp. Never log secret values or unnecessary data contents.

### 26.4. Correlation

Correlate events with tickets, deployments, identity events, and cloud audits. Use stable resource IDs to trace across systems.

## 27. Risk prioritization for resource ownership

Not every resource lacking metadata carries equal risk. Prioritize based on impact and abuse potential.

A qualitative scoring approach:

| Factor | High risk when |
|---|---|
| Data sensitivity | Contains personal, financial, or secret data |
| Privilege | Owner has admin or transfer privileges |
| Exposure | Public or cross-tenant |
| Criticality | Serves production or recovery |
| Orphan state | No active owner |
| Dependency | Many services or consumers depend on it |
| Credential | Holds long-lived keys/tokens |
| Audit | Ownership/access changes not logged |
| Lifecycle | No expiry or decommissioning |
| Inheritance | Broad, opaque inherited permissions |

Prioritize production resources with sensitive data, admin privileges, public exposure, or inactive owners. Record rationale and evidence to avoid arbitrary remediation.

## 28. Controlled testing procedure for resource ownership

### Step 1: Confirm scope

Record application, tenant/project, resource type, resource ID, test principals, permitted actions, and environment. Do not test other customers' or teams' resources outside scope.

### Step 2: Gather read-only inventory

Retrieve owner metadata, resource hierarchy, ACLs, roles, group memberships, lifecycle, and dependencies. Do not export data contents or secrets unnecessarily.

### Step 3: Verify identity

Use dedicated test principals. Confirm stable ID, tenant context, group memberships, and active status.

### Step 4: Test positive authorization

The owner principal performs permitted actions per policy. Record action, resource, role, and evidence.

### Step 5: Test negative authorization

Principals in another tenant or without a relationship must not read/modify the resource. Use A/B fixtures in a test environment; never test by accessing real users' data.

### Step 6: Test owner field integrity

Verify clients cannot modify `owner_id` through standard updates. Transfers must use a dedicated workflow with approval and auditing.

### Step 7: Test delegation

Verify delegates receive only granted actions/scopes/durations and cannot extend delegation beyond policy.

### Step 8: Test lifecycle

Use resource fixtures to test transfer, inactive owner, and decommissioning flows. Never delete production resources for testing.

### Step 9: Test inherited permissions

Evaluate permissions from organizations, folders, projects, buckets, or groups. Verify effective permissions and deny behaviors.

### Step 10: Test auditing

Generate approved test events to verify old/new owners, actor, reason, and approval references are recorded.

### Step 11: Record evidence

Record synthetic resource IDs, test principals, policy version, outcomes, and timestamps. Mask sensitive data.

## 29. Read-only verification command examples

The following commands illustrate checking metadata or permissions in an approved environment. Replace resource names and syntax with valid lab values; never read production secrets or alter production permissions.

Inspect Kubernetes resource metadata by namespace:

~~~bash
kubectl get deployment APP_NAME -n NAMESPACE -o wide
~~~

Inspect labels and annotations to check owner metadata:

~~~bash
kubectl get deployment APP_NAME -n NAMESPACE -o jsonpath='{.metadata.labels}'
~~~

Check whether the current principal can read Pod resources in the namespace:

~~~bash
kubectl auth can-i get pods -n NAMESPACE
~~~

Check update permissions on a resource in the namespace:

~~~bash
kubectl auth can-i update deployments -n NAMESPACE
~~~

`can-i` checks permissions of the current credential; it does not prove all application-layer policies are correct.

Check Git status of the inventory repository:

~~~bash
git status --short --branch
~~~

With cloud providers, use read-only API/CLI modes to retrieve resource IDs, tags/labels, accounts, policies, and owner metadata. Avoid grant/revoke, transfer, delete, or resource mutation commands during inventory.

## 30. Practical example: transferring ownership of reporting data

An Analytics team manages a bucket containing operational reports. The old team dissolves and the resource must transfer to Data Platform. The bucket holds confidential data, lifecycle rules, backups, service accounts, and multiple consumers.

Procedure:

1. **Inventory:** identify bucket ID, region, classification, current owner, consumers, ACLs, policies, and backups.
2. **Current owner:** verify the departing team and authorized approver.
3. **Receiving owner:** confirm Data Platform assumes operational accountability and a backup owner.
4. **Data approval:** business data owner confirms purpose and authorized reader groups.
5. **Access map:** list users, service accounts, cross-account grants, signed URLs, and inherited policies.
6. **Transfer plan:** identify metadata, IAM, alerts, billing, encryption keys, and runbooks requiring updates.
7. **Approval:** log ticket and approval for transfer.
8. **Transfer:** update ownership metadata and policies via workflow.
9. **Reconcile:** revoke obsolete permissions; grant least privilege to verified consumers.
10. **Verify:** test that authorized principals can read; out-of-scope fixture principals are denied.
11. **Continuity:** verify backups, lifecycle, monitoring, and incident contacts.
12. **Close:** update service catalog, access review date, and evidence.

The desired outcome is clearly transferred accountability, uninterrupted valid consumers, and revoked legacy privileges.

## 31. Sample inventory for resource ownership

Illustrative metadata example containing no secrets:

~~~yaml
resource_id: REPORTING-BUCKET-001
resource_type: object_storage_bucket
name: operations-reports
environment: production
tenant_or_project: analytics-platform
classification: confidential
criticality: high
ownership:
  business_owner: finance-operations
  technical_owner: data-platform
  data_steward: analytics-governance
  backup_owner: platform-oncall
  custodian: cloud-storage-team
created_by: provisioning-service
lifecycle:
  state: active
  created_at: "2027-05-01"
  review_due: "2027-08-01"
  retention_policy: approved-records-policy
access:
  model: rbac_and_resource_policy
  public_access: denied
  cross_account: approved_consumers_only
  owner_transfer: approval_required
identities:
  workload_identity: reporting-exporter
  secret_reference: vault://production/reporting/exporter
dependencies:
  - reporting-api
  - analytics-warehouse
controls:
  encryption: required
  audit: enabled
  backup: enabled
  access_review: scheduled
monitoring:
  owner_change: alerted
  public_policy_change: alerted
  orphan_detection: enabled
evidence:
  service_catalog: SC-REPORTING-001
  approval_ticket: CHG-EXAMPLE-001
~~~

Values are illustrative only. Production inventories require stable IDs, existing teams/roles, and verified policies and references. Never store tokens, passwords, or private keys.

## 32. Common mistakes

**Treating the creator as permanent owner:** the resource creator may leave the organization or hold no operational responsibility.

**Assigning only personal emails:** long-term ownership should belong to teams/roles with lifecycles and backup owners.

**Equating owner with admin:** owners do not need whole-account administration rights or access to read all data.

**Having owner metadata without policy:** owner tags do not enforce authorization by themselves.

**Trusting `owner_id` from the client:** attackers can alter the field to hijack ownership or access someone else's objects.

**Checking authentication while skipping object authorization:** logged-in users may still lack permission on specific resources.

**Ignoring inherited permissions:** direct ACLs may look narrow while parent policies grant broad access.

**Sharing resources without a consumer inventory:** nobody knows who is affected when policies change.

**Transfers changing only tags:** IAM, secrets, backups, alerts, and automation may still belong to the old owner.

**No backup owner:** when an owner takes leave or exits, the resource becomes ungoverned.

**Deleting orphan resources immediately:** can disrupt production or destroy evidence.

**Forgetting copies and backups:** downstream data persists after the source resource changes owners or is deleted.

**Delegations without expiry:** temporary access can become permanent privilege.

**Not auditing owner changes:** hinders investigation when a resource transfers to an unfamiliar principal.

**Not reviewing service identities:** bots and tokens continue running after their creator leaves the organization.

## 33. Resource ownership review checklist

- [ ] All critical resources have stable Resource IDs and clear owners.
- [ ] Business owner, technical owner, and data steward are distinguished.
- [ ] A backup owner or fallback team is designated.
- [ ] Owners are valid teams/roles, not merely personal emails.
- [ ] Metadata has a source of truth, validation, and review date.
- [ ] Resources are tagged with tenant, project, environment, and classification.
- [ ] Creators do not automatically retain permanent ownership.
- [ ] Owner permissions are constrained by least privilege.
- [ ] Admins, operators, custodians, and data readers hold separated permissions.
- [ ] Delegations have scope, approver, expiry, and auditing.
- [ ] Owner fields cannot be modified by clients via ordinary endpoints.
- [ ] APIs verify object-level authorization for read/write/delete/share.
- [ ] Tenant context is derived from verified identities.
- [ ] Inherited permissions and cross-account access are checked.
- [ ] Cloud resources, data stores, repositories, artifacts, and identities all have owners.
- [ ] Backups, replicas, snapshots, and exports have distinct ownership.
- [ ] Shared resources have an accountable owner and consumer inventory.
- [ ] Ownership transfers have approval and access reconciliation.
- [ ] Orphan resources are detected and handled under procedure.
- [ ] Decommissioning revokes ACLs, tokens, keys, webhooks, and dependencies.
- [ ] Domains, DNS, and certificates have owners and renewal contacts.
- [ ] Service accounts and automation have owners, purposes, and rotation plans.
- [ ] Access reviews confirm business need and effective permissions.
- [ ] Audits record old/new owner, actor, reason, and approval reference.
- [ ] Alerts exist for self-assignment, owner removal, and public exposure.
- [ ] Incident response covers ownership takeover and stale ownership.
- [ ] Inventory and evidence are updated after each transfer/decommission.

## 34. Conclusion

Resource ownership is the foundation for knowing who is accountable and who is authorized to manage a resource. Attack surfaces emerge when owners are unclear, metadata is untrusted, inherited permissions are overly broad, resources are abandoned, or applications trust client-supplied owner identifiers.

Secure design requires a single accountable owner, clear technical and data roles, authoritative metadata, least-privilege policies, and lifecycle governance from provisioning to decommissioning. Owners are not automatically administrators or data readers. APIs must verify object and tenant permissions from server-side data. Transfers, delegations, and deletions require approval, auditing, and permission reconciliation. Access reviews alongside orphan detection keep ownership accurate as organizations, services, and dependencies evolve.

## Key terms to remember

- **Resource ownership:** the relationship of accountability and management rights over a resource.
- **Business owner:** person or group accountable for business purpose.
- **Technical owner:** person or group accountable for technical design and operations.
- **Data owner:** role deciding data usage purpose and access rights.
- **Data steward:** role maintaining metadata, quality, lineage, and retention.
- **Custodian:** party safeguarding or storing a resource under direction.
- **Resource creator:** the principal that created a resource.
- **Orphan resource:** a resource lacking a clear accountable owner.
- **Stale ownership:** outdated or inaccurate owner metadata.
- **Ownership transfer:** process of shifting accountability and management rights.
- **Delegation:** scoped empowerment of another principal.
- **ACL:** Access Control List, a list of principals and permissions on a resource.
- **RBAC:** Role-Based Access Control, access control based on roles.
- **ABAC:** Attribute-Based Access Control, access control based on attributes.
- **ReBAC:** Relationship-Based Access Control, access control based on relationships.
- **BOLA/IDOR:** flaw of missing access control checks at the object level.
- **Tenant isolation:** isolating data and resources across tenants.
- **Effective permission:** actual resulting permissions after combining ACLs, roles, and inheritance.
- **Access recertification:** process of revalidating access permissions.
- **Least privilege:** granting only the minimum necessary permissions.
