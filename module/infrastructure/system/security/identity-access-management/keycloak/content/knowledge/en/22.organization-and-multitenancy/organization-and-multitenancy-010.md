# Migrating or Deleting an Organization and Its Related Data

An organization in Keycloak is usually linked to a product tenant, but it does not contain all tenant data. Members, groups, IdPs, and identity configurations may reside in Keycloak; courses, documents, billing, jobs, caches, and audits reside across many other systems.

Therefore, migrating or deleting an organization is a multi-system lifecycle process. A successful delete command in Keycloak does not prove all data has been handled. Conversely, deleting business data before understanding identity lifecycles can destroy accounts still needed by other organizations.

This lesson references Organizations in Keycloak 26.8.2 and uses tenant Acme as an example. Verify against your version before deploying; content applies across platforms and does not depend on Java or Spring.

## 1. Identify the Exact Operation Required

The following requests have different scopes:

| Request | Nature |
|---|---|
| Rename organization display name | Metadata edit; may require no identity or data migration |
| Suspend customer | Block usage per policy while retaining recovery capability |
| Migrate to another organization in the same realm | Transfer organizational relationships, configurations, and mappings |
| Migrate to another realm or deployment | Can change issuer, user IDs, clients, sessions, and trust sources |
| Merge two tenants | Beyond identities, involves conflicts in data, permissions, and business ownership |
| End-of-life organization deletion | Handle identities, data, and integrations within defined scope |

Do not use organization deletion as a way to temporarily suspend a subscription when the real goal requires keeping accounts and configurations. Also do not use full-realm export/import to handle a single tenant without analyzing the impact on remaining tenants.

Per the referenced version's documentation, organization alias has its own constraints and is not an arbitrarily mutable field after creation. If the request is merely a rebrand, distinguish display name from the alias and ID used in integrations.

## 2. Understand Keycloak Deletion Impact Before Planning

In Keycloak 26.8.2, deleting an organization removes data tied to the organization in that model, including managed members. Unmanaged users and IdPs remain in the realm; the IdP is unlinked from the deleted organization while other organization links can continue functioning. See [Deleting an organization](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_managing_an_organization).

The most important aspect is member lifecycle:

- **Managed:** the account is bound to the organization; removing membership or deleting the organization can delete the realm user under this model.
- **Unmanaged:** the account can exist independently; removing the organization relationship does not imply deleting the user.

Do not assume a user "belongs only to Acme" merely because you are viewing them from Acme's Members screen. Check all memberships, external links, and related business references.

### 2.1. Changing Membership Type Is Not a Display Change

Keycloak 26.8.2 provides an API to change membership type. Switching from managed to unmanaged helps the account exist more independently of the organization relationship, though a user originally created via an IdP may lack local credentials to log in. [Managed/unmanaged members documentation](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_managed_unmanaged_members_) describes this impact.

If a migration workflow needs to change membership type, clearly define how login and permissions work afterward, and verify beforehand. Do not apply it in bulk as a "flag fix" without security consequences.

### 2.2. External IdPs and Business Data Are Separate Scopes

Deleting an organization does not automatically delete accounts in the enterprise IdP system. Nor does it automatically delete course records, files, or invoices in the application database.

If those systems must also be handled, dedicated actions and owners are required. Do not infer authority over external IdPs or other data stores solely from permission to delete an organization in Keycloak.

## 3. Build an Inventory and Dependency Map

Before migrating or deleting, compile a precisely scoped inventory:

| Group | Data to Inventory |
|---|---|
| Organization | Realm, organization ID, alias, name, status, attributes |
| Domains and routing | Domains, routed IdPs, auto-redirect, and dependencies |
| Members | User IDs, managed/unmanaged types, memberships in other organizations |
| Groups and permissions | Group hierarchy, role mappings, administrative permissions, and application entitlements |
| IdPs | Realm providers, shared links, auto-membership, related mappers |
| Onboarding | Active invitations, auto-join flows, sync sources |
| Tokens and sessions | Clients using organization scopes, lifetimes, caches, and revocation mechanisms |
| Product data | Tenant records, content, documents, files, search indexes, reports |
| Asynchronous | Jobs, queues, webhooks, schedules, and pending events |
| Recovery | Backups, replicas, mappings, and data retained per defined policy |

The inventory must distinguish Acme-only data from shared resources. An IdP may serve multiple organizations; a user may hold permissions in Globex; a realm role or client is not an Acme-only resource.

A query returning only the first page is insufficient as an inventory. When using APIs, handle pagination and reconcile totals; if data is still changing, establish a snapshot point or a mechanism to capture subsequent changes.

## 4. Use Stable Business Tenant IDs and Explicit Mappings

Do not use the organization display name as a core data key. When moving organizations or realms, keep the product's tenant ID stable if tenant semantics have not changed, and update identity mappings.

Example migration map:

```text
Business tenant: tenant-acme-001
Source:
    issuer: https://identity.example.org/realms/learning-b2b
    organization_id: org-source-41
Target:
    issuer: https://identity.example.org/realms/acme-dedicated
    organization_id: org-target-82 (if target model uses organizations)
```

Other identifiers may also need mapping:

```text
source (issuer, subject) -> target (issuer, subject)
source organization ID -> target organization ID
source group ID -> target group ID
source role/client reference -> target reference
source resource mapping -> target mapping
```

Do not assume recreating with the same name preserves IDs. Do not merge users solely because emails match: emails can change, be recycled, or lack sufficient evidence for account linking.

For same-realm migrations, user IDs can be preserved if the workflow reuses the exact existing user. For cross-realm migrations, the issuer/subject pair must be treated as a new identity space until mapped and verified accurately.

## 5. Migration Exports Are Not Automatically Full Backups

Separate two goals:

- **Migration package:** data and configuration needed to create the desired target.
- **Recovery capability:** plan to restore when an operation goes wrong or a system fails.

An Admin REST API response or partial export may omit credentials, keys, sessions, or shared data needed for recovery. Do not take a masked secret value and treat it as a usable credential to recreate an integration.

Keycloak explicitly notes limitations when using import/export as a backup/restore mechanism. See [Importing and exporting realms](https://www.keycloak.org/server/importExport).

Recovery plans must cover the database, runtime configuration, secrets management, keys, and relevant deployment dependencies. Backups must be protected, scoped, and tested for restoration in a manner fitting the system.

### 5.1. Do Not Blindly Restore the Entire System to Fix One Tenant

If the Keycloak database holds multiple tenants, restoring the whole database to yesterday can wipe valid changes for other tenants. That is not an Acme-only rollback.

A recovery path may require spinning up an isolated clone, reconciling data, and applying a supported recovery workflow to the live system. Exact steps depend on version and architecture; never modify internal tables directly as an unofficial migration API.

## 6. Migration: Prepare the Target Before Switching the Authoritative Source

Conceptual workflow:

```mermaid
flowchart LR
    I[Inventory and mapping] --> T[Create target configuration]
    T --> C[Controlled replication]
    C --> D[Sync deltas / lock write window]
    D --> V[Reconcile identities, permissions, and data]
    V --> S[Switch authoritative source]
    S --> M[Monitor and handle discrepancies]
    M --> R[Retire old source when criteria met]
```

This is a workflow the application must orchestrate, not a built-in multi-system migration transaction triggered by a single Keycloak command.

### 6.1. Creating Target Configuration

The target needs only the components genuinely required: organization or realm, clients, mappers, flows, roles/groups, and appropriate IdPs. Do not copy every shared source object just because it appears in an export.

If brokering to an external IdP whose callback changes due to realm/hostname changes, update the external client registration per plan. Credentials and trust configurations must be supplied via a valid process, not taken from secret-masked JSON.

If the target continues using Organizations, check group, mapper, and admin permission capabilities against the exact target version. A group with the same path is not automatically the same group ID or permission scope.

### 6.2. Domains Cannot Be Duplicated Arbitrarily

Within one realm, organization domains have uniqueness constraints across organizations in Keycloak's model. Therefore, do not assume the exact same domain can be assigned to both source and target during a parallel phase.

Design the timing for switching domain/routing and the onboarding experience during transition. If using a temporary login path, it must still be bound and verified to the right organization, without relaxing membership checks to bypass domain conflicts.

### 6.3. Replicating Memberships and Permissions by Mapping

For each user, decide whether to reuse an existing account or create a target identity. Reconcile membership types, groups, permissions, and authentication sources.

Adding a user to the target organization does not resolve deletion consequences at the source if the account remains managed by the source organization. Handle lifecycle relationships before source cleanup, and verify the user can still log in and retains valid permissions in other organizations.

Do not automatically take the union of permissions when merging two organizations. Someone with read access in source A and edit access in source B should not necessarily receive edit access over all merged data.

## 7. Cutover Requires One Clear Authoritative Source

During preparation, source and target may coexist. However, you must know which system is authoritative for memberships, permissions, and tenant mappings at every moment.

A cutover sequence can include:

1. Halt or control paths modifying memberships, roles, invitations, and data within the cutover window.
2. Record a final watermark and sync unreplicated changes.
3. Reconcile mappings along with mandatory safety criteria.
4. Switch applications/gateways/APIs to the target configuration under a trackable configuration version.
5. Verify login, permissions, and data effects through real access paths.
6. Re-enable normal writes only when cutover conditions pass.

Do not let two processes write permissions against two authoritative sources concurrently without conflict rules. Dual-write can lose or re-grant recently revoked permissions if updates arrive out of order.

### 7.1. Old and New Tokens During the Cutover Window

Old tokens may still carry the source issuer or organization ID. If the API temporarily accepts both source and target, bind both to the exact tenant and allowed permission set during that phase.

Do not widen the allowlist to "accept any token from the cluster" to avoid migration errors. Also do not validate only signatures while skipping membership or audience.

After the window closes, remove old trust entries and invalidate caches per plan. Deleting an organization does not guarantee all access tokens or cached decisions immediately lose validity at APIs performing local validation.

### 7.2. Rollback After the Target Receives New Writes

Before the target receives new writes, rollback may primarily mean pointing configuration back to the source if data and permissions remain consistent. Once the target receives new operations, flipping pointers back to the source can lose those operations.

The plan must define rollback thresholds, how new changes are reconciled, and when to fix forward on the target instead of rolling back. Do not label a backup "rollback ready" without handling data created after the backup point.

## 8. Deletion: Block New Creation Before Cleaning Up Data

A product-designed lifecycle state machine might be:

```text
ACTIVE
    -> CLOSING
    -> ACCESS_BLOCKED
    -> DATA_HANDLING_IN_PROGRESS
    -> IDENTITY_CLEANUP_DONE
    -> VERIFIED_CLOSED
```

These names are orchestrator examples, not built-in Keycloak organization states.

### 8.1. Block Usage Within the Exact Scope

Block the tenant at the business/gateway/API layer per contract before cleanup. Stop paths that could create new memberships, invitations, jobs, or content for the tenant.

Depending on account lifecycle, disabling an organization in Keycloak can affect managed and unmanaged members differently. Do not treat it as the sole mechanism to precisely block Acme data without affecting other relationships.

If a user still uses Globex, avoid disabling the entire user just to end Acme unless that is genuinely the required scope.

### 8.2. Prevent Automatic Data Recreation

A sync job, active invitation, or stale message can continue adding resources after deletion has run. Coordinate with producers and consumers.

Use a tenant-closed record or versioned tombstone so processes recognize the entity must not be recreated. Enforce this rule where data is written, not merely in the admin UI.

If an organization name is reused for a new customer, do not allow stale messages to apply to the new ID due to matching names. IDs, generations, or lifecycle mappings must distinguish the two entities.

## 9. Clean Up Data by System Owner

A work breakdown table helps keep scope clear:

| System | Example Actions to Define | Completion Evidence |
|---|---|---|
| Application | Block tenant, handle tenant-specific permissions and data | Tenant status and access verification |
| Business database | Delete, archive, or transfer data per policy | Reconciliation by tenant and foreign-key relationships |
| File storage | Handle objects, versions, shared links | Post-cleanup inventory |
| Search/caches | Purge tenant-specific indexes/caches and prevent stale reload | Query results and consumer state |
| Queues/jobs | Cancel, drain, or transfer related jobs | No out-of-scope jobs retained |
| Keycloak | Memberships, invitations, groups, and organization per plan | Re-read via permitted UI/API |
| External integrations | Stop webhooks, clients, or syncs requiring termination | Confirmation from responsible systems |
| Audits/backups | Handle per defined retention policy | Scope record and corresponding retention window |

Do not delete shared data solely because there is one reference to Acme. For example, a user holding a Globex membership or an IdP linked to other organizations is not an Acme-only disposable resource.

For data retained per product/organizational policy, specify what is kept, why, access permissions, and retention period. Do not report "completely deleted" when copies remain for recovery or auditing.

If the requirement is terminating access, the blocking layer can finish early while background data processing continues. However, final status must clearly distinguish "access blocked" from "in-scope data handling complete".

## 10. Deleting an Organization via API Is Only One Targeted Step

The Admin REST API provides an organization delete operation, represented conceptually as:

```http
DELETE /admin/realms/{realm}/organizations/{organization-id}
Authorization: Bearer <ADMIN_ACCESS_TOKEN>
```

Placeholder names in this lesson only illustrate intent; verify exact paths and permissions for your version in the [Keycloak Admin REST API](https://www.keycloak.org/docs-api/26.8.1/rest-api/#_organizations).

Before a process executes deletion, it must know the exact inventoried realm and source ID, never fuzzy-search by name and delete the first result. Caller permissions must match the operation and organization scope.

An HTTP success response only confirms the endpoint operation per contract. Re-read state, inspect related managed/unmanaged users, and reconcile impact against the expected list.

Do not run multiple concurrent cleanup processes for the same organization without coordination. Retrying after a timeout must handle the "already deleted but response lost" state rather than trying to recreate or touching a new object by mistake.

This lesson does not require running delete commands against a live system; the goal is designing the workflow and completion criteria.

## 11. Manifests and Checkpoints Make the Workflow Auditable

Across multiple systems, maintain a run record tracking status per step. Conceptual data example:

```json
{
  "operation_id": "tenant-close-acme-2026-11-30",
  "business_tenant_id": "tenant-acme-001",
  "source_realm": "learning-b2b",
  "source_organization_id": "org-source-41",
  "plan_version": "v3",
  "phase": "data-handling",
  "identity_cleanup": "pending",
  "application_data": "in-progress",
  "shared_identity_review": "completed"
}
```

This schema is designed by the orchestration product, not a default Keycloak resource. Manifests must not contain bearer tokens, client secrets, or private keys.

Each step must record inputs, outcomes, timestamps, object counts, and errors requiring attention. If the process halts mid-way, operators must know which steps can resume, which need reconciliation, and which must not be re-run verbatim.

For a delete step that already succeeded, a retry should converge on the desired state without out-of-scope impact. For creation operations during migration, repeatability must rely on mappings and business keys, rather than assuming every POST is idempotent.

Retain enough trace/audit data to explain who acted and which resources were affected. Do not use audits as a dump for full unnecessary user data.

## 12. Reconcile Before Declaring Completion

### 12.1. For Migration

Verify:

- Expected users can log in through the exact target identity source.
- Memberships, groups, and permissions match requirements, including denial cases.
- Multi-organization users retain accurate permissions in other organizations.
- Issuer, audience, organization context, and API mappings are correct on every access path.
- Data, jobs, files, and integrations do not continue referencing unplanned sources.
- Domain routing and onboarding work properly after cutover.
- Old source configurations are restricted or retired at the planned milestone.

Counting the same number of users is insufficient: a mapping bug can produce the right count while pairing the wrong people or granting the wrong permissions.

### 12.2. For Deletion

Reconcile:

- New requests cannot access the closed tenant using old tokens or old context beyond allowed bounds.
- The organization is gone from the expected location, while shared users/shared IdPs remain in the right state.
- Data systems have completed their in-scope work.
- Old invitations, jobs, or syncs do not resurrect the tenant.
- Retained records have scope, access permissions, and retention windows matching policy.
- Errors or incomplete parts are reported explicitly, never masked by a generic success status.

Testing restoration in an appropriate environment is stronger evidence than merely seeing an export file exists. For a workflow never run before, rehearse on representative data and topology before using it for live changes.

## 13. Principles to Maintain

Migration must preserve exact identities, relationships, and permissions while switching authoritative sources. Deletion must block new creation, explicitly handle managed/unmanaged lifecycles, and clean up data by system owner.

An operation is complete when the defined scope is reconciled across both Keycloak and related systems. "Organization deleted" and "tenant safely reached end of lifecycle per plan" must be clearly distinguished in both design and operational reporting.