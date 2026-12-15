# Tenant migration

## 1. Tenant migration is a change in governance and access

**Tenant migration** is the process of moving a tenant, or a portion of its identities and resources, to a new operational or administrative context. In IAM, completion is not measured solely by the count of copied accounts or files. The system must also guarantee that the right people log in, the right permissions apply, the right organization controls the resources, and legacy access paths are handled per plan.

Common scenarios include corporate mergers, spinning off a department into a new company, switching identity providers, or moving a SaaS customer onto a dedicated infrastructure cluster.

For example, Minh An spins off its Logistics division into a new company. Certain employees, projects, and integrated apps must move from tenant `minh-an` to `logistics`. These individuals do not automatically keep Minh An-wide administrative rights in Logistics; those staying in Minh An also do not automatically keep access to migrated data.

The desired result is an approved, explainable, and verifiable new access state. "Preserve all old permissions verbatim" is not the default objective when organizational boundaries have shifted.

## 2. Identify the migration type before designing

"Tenant" can refer to an application workspace, an identity directory, or a deployment boundary. Clarify which component is being moved:

| Scenario | What changes | Primary IAM implication |
|---|---|---|
| Move SaaS tenant to a new database or cluster | Storage location and routing | Logical tenant may stay identical; preserve permissions and isolation across both environments |
| Switch IdP for the same application tenant | Authentication source, issuer, SSO configuration | Link new identities to internal principals via a verified workflow |
| Move users and data A → B | Memberships, resource ownership, role assignments | Requires principal mapping and re-establishing permissions in tenant B |
| Merge multiple tenants | Multiple governance spaces become one | Resolve duplicate accounts, differing role semantics, and additive permissions |
| Split one tenant | Subset of identities and resources move to another org | Separate data, permissions, groups, and integrations per approved scope |

Infrastructure moves may preserve `logicalTenantId` while changing serving location. Moves between two business tenants may require new IDs and a data ownership transfer process. Never mass-replace `tenant_id` in the database before clarifying what each field represents.

Cross-tenant collaboration during transition also differs from completed migration. Letting A's users access B via guest accounts or federation maintains continuity, yet does not prove data, admin control, and dependencies have moved to B.

Microsoft 365 planning guidance likewise calls for defining identity mappings, domains, workload dependencies, and coexistence duration. That is one platform's example; the migration inventory depends on the system in use. [Microsoft Learn: Plan a tenant-to-tenant migration](https://learn.microsoft.com/en-us/microsoft-365/migration/microsoft-365-tenant-to-tenant-migrations?view=o365-worldwide).

## 3. Safety invariants to preserve

Before choosing tools, establish invariants that must never be violated throughout the process:

1. Every permission at the target traces back to an approved plan; unmapped objects never receive permissions automatically.
2. Tenants outside migration scope experience no changes to data, memberships, or access policies.
3. In a single-writer model, two environments never simultaneously accept writes for the same data scope after cutover.
4. Suspended accounts, revoked grants, or expired assignments are never resurrected as active permissions via stale snapshots.
5. Audit evidence preserves links among source identities, target identities, and performed changes.
6. Every coexistence access path has explicit scope and a hard end date.

Availability and access control are two distinct dimensions. Mass login failures are an operational incident; successful logins with excessive privileges are a security incident. Acceptance criteria must verify both.

## 4. Inventory the full IAM surface

A useful inventory covers far more than the users table:

| Object group | What to inventory | Risk if missed |
|---|---|---|
| Human identities | Principals, issuer/subject, memberships, guests, account statuses | Mislinking people or resurrecting locked accounts |
| Permissions | Role definitions, assignments, groups, ACLs, ABAC, share grants, temporary privileges | Losing required access or unintended privilege escalation |
| Authentication | SSO, federation, domains, MFA, recovery, session policies | Login failures or weaker authentication paths appearing |
| Apps and workloads | Clients, service principals, managed identities, scopes, consent, credentials | Broken integrations or legacy apps retaining access |
| Resources | Tenant owner, owner principals, projects, files, secrets, encryption keys | Wrong-tenant data ownership or inability to decrypt |
| Secondary access paths | API keys, pre-signed URLs, webhooks, jobs, caches, sessions | Primary table revoked while backdoors remain open |
| Operations | Recovery admins, logging, provisioning, scheduled jobs | Loss of admin control or legacy connectors overwriting new state |

Identify the authoritative source for each data type. For example, HR may govern employment status, the IdP authentication, and the SaaS app project roles. Copying a local table while ignoring an active provisioning source can cause the next sync to delete or recreate accounts wrongly.

Capture a versioned or timestamped baseline so you know which state informed planning. For changes occurring after baseline, establish delta-capture mechanisms or an appropriate change-freeze window.

## 5. Mapping identities via verified identifiers

Never use email as the sole key to conclude two accounts across two tenants belong to the same person. Emails can change, be recycled, or collide in formatting across sources. Display names are even weaker as account-linking proof.

A mapping record might contain:

```yaml
mappingId: map-person-93
source:
  identityTenant: minh-an-directory
  issuer: https://id.minh-an.example
  subject: source-user-93
  applicationPrincipalId: principal-93
target:
  identityTenant: logistics-directory
  issuer: https://id.logistics.example
  subject: target-user-208
  applicationPrincipalId: principal-208
verification:
  method: approved-directory-reconciliation
  evidenceRef: identity-review-27
  approvedBy: identity-owner-6
state: VERIFIED
```

This is an illustrative migration schema. `approved-directory-reconciliation` is meaningful only when the workflow specifies who verifies, which sources are consulted, and what evidence is retained.

An internal principal may be preserved when switching only the IdP for the same person within the same application tenant. Moving across organizational boundaries may require creating new principals or memberships. Decide between the two based on the identity model, not a desire to avoid rewriting IDs.

Unmapped cases, one-to-many mappings, or many-to-one collisions must all be triaged. Many-to-one can be valid during account consolidation, yet requires explicit approval because it aggregates permissions of multiple identities onto one person.

Mappings are also needed for groups, workload identities, resource owners, and guest accounts. Never migrate only users and leave ACLs pointing to object IDs nonexistent at the target.

## 6. Migrating permissions by semantics instead of role names

A role named `Administrator` at the source and a role of the same name at the target may hold two different permission sets. Migration must compare permissions, scopes, conditions, statuses, and delegation authority rather than matching names alone.

A permission transformation should follow the form:

```text
source assignment
  -> verified principal mapping
  -> approved role/permission mapping
  -> approved target resource scope
  -> target assignment in staged state
```

For example, `Project Editor` on one source project translates only to editing rights on the matching target project. Never grant `Tenant Administrator` as a workaround just because a project ID hasn't been mapped yet.

| Source state | Expected target handling |
|---|---|
| Active assignment with verified principal and scope | Create assignment per approved mapping |
| Expired assignment | Do not reactivate as current privilege |
| Suspended account | Maintain restricted status per plan; do not auto-unlock |
| Privileged roles or delegation authority | Review and approve separately |
| Unmapped role or resource | Route to exception queue; never auto-grant broader access |
| Group-derived permissions | Map assignments, group memberships, and group semantics alike |

Generate an effective-permission diff report: required permissions missing, unexpected new permissions, and intentionally removed permissions. Equal assignment counts across two tenants do not imply equivalent access.

Permission migration also depends on the product. For example, Microsoft notes that transferring an Azure subscription to another directory does not automatically transfer Azure RBAC role assignments and custom roles; principals must be mapped and configurations recreated. That is not a universal rule across platforms, yet it shows changing tenant association does not automatically migrate full IAM state. [Microsoft Learn: Transfer an Azure subscription](https://learn.microsoft.com/en-us/azure/role-based-access-control/transfer-subscription).

## 7. Preparing authentication and workloads at the target

**SSO and federation.** Verify issuer, audience, client ID, redirect URIs, signing certificates, metadata, claim mappings, and tenant selection behavior. If temporarily trusting two issuers, restrict eligible principals and duration; never turn a migration window into indefinite trust of the entire source organization.

**MFA and recovery.** Never assume passwords, MFA methods, device-bound credentials, or recovery codes can be copied between two systems. Portability depends on protocols and providers. Re-enrollment or a supported transition mechanism may be needed. Never export MFA secrets into plain migration files merely to preserve login convenience.

**Sessions and tokens.** Tokens issued at the source do not automatically become valid at the target. Never rewrite claims, re-sign arbitrarily, or skip issuer/audience validation to "keep sessions alive." If maintaining an app session across an IdP switch, design explicit linking and permission re-evaluation; sensitive operations may still require re-authentication.

**Workloads.** Create or link the right application identities at the target, grant required permissions and consent, and update credentials or workload federation via supported mechanisms. Preserve the boundary between app-only and delegated user access. Never convert app permissions into user permissions to bypass integration setup.

**Provisioning.** Coordinate source and target connectors so two systems do not fight over creating, editing, or suspending the same accounts. Define when the source of truth flips, how in-flight events are handled, and how old connectors are prevented from overwriting new state.

**Encryption keys.** Confirm target workloads have permission to use keys needed to read data. Access to copied storage does not guarantee decryption works. Never delete source keys while data, backups, or recovery plans still depend on them.

## 8. Structuring migration as gated states

A general flow may look like:

```mermaid
flowchart LR
    A[Inventory & baseline] --> B[Mapping & approval]
    B --> C[Prepare target in restricted state]
    C --> D[Copy & reconcile]
    D --> E[Freeze changes & final sync]
    E --> F[Controlled cutover]
    F --> G[Verify access & operations]
    G --> H[Monitor & retire source per plan]
```

### 8.1. Preparation and dry runs

Prepare the target environment without opening broad production access. Configure controlled recovery admin accounts and test them before cutover. Recovery identities should avoid sharing the SSO failure domain being migrated if the operational model permits.

Dry-run across a representative slice: regular users, administrators, guests, workloads, inherited resource permissions, and suspended accounts. A pilot using only fresh accounts misses edge cases of long-lived tenants.

### 8.2. Copy and reconciliation

Create objects per mapping, record per-item outcomes, and verify integrity. For data changing during copy, use incremental syncs or a write-freeze window. Never assume every tool supports incremental migration.

Runbooks should be idempotent: re-running the same item must not create duplicate principals or assignments. Yet "already exists" counts as success only when the existing object matches the plan; if it differs from baseline or reflects out-of-band edits, report a conflict instead of blindly overwriting.

### 8.3. Cutover

Cutover shifts serving location or operational authority. Coordinate routing, provisioning sources, tokens/sessions, write authority, caches, and background jobs. Updating DNS or a login URL alone does not cover all these components.

In a single-writer model, stop new writes at the source, drain in-flight requests, finalize the last delta, and reconcile before opening writes at the target. Multi-component systems may require brief downtime; never assume a configuration change executes as an atomic transaction across every component.

### 8.4. Stabilization and source retirement

Monitor logins, permission denials, background jobs, and privileged actions. Retire legacy access per defined criteria while preserving records needed for reconciliation and recovery. Purging objects, data copies, and keys must follow retention timelines and real dependencies rather than a default wipe-whole-tenant command.

## 9. Preventing split-brain writes

When moving a logical tenant between clusters, the legacy cluster may keep receiving requests due to cached routing, open connections, or stale messages. Fencing is needed so a retired serving component cannot keep writing.

An illustrative coordination record:

```yaml
logicalTenantId: customer-93
migrationId: migration-2027-14
authorityGeneration: 8
activeDeployment: cluster-new
sourceDeployment: cluster-old
sourceMode: RETIRED
targetMode: ACTIVE
```

APIs or workers must verify generation and serving mode via a mechanism with appropriate consistency. Writing `authorityGeneration` to a config file provides zero fencing if old instances cache configuration indefinitely or skip checking it.

For A → B data moves, checks must also preserve source and target business tenant mappings. Generation checks do not replace tenant authorization and never permit one user to read both tenants' data.

In-flight requests, long transactions, and jobs accepted prior to cutover need explicit strategies: drain, cancel, re-verify, or retry at the new location. If write authority cannot be safely revoked, keep the target closed to writes until the transition boundary is established.

Never enable dual-write as a quick fix. Writing in two places requires conflict resolution, ordering, idempotency, permission-sync, and recovery designs; without them, two copies can both believe they are authoritative.

## 10. Stale tokens, caches, and frequently forgotten paths

**Old access tokens and sessions.** Halting new issuance does not invalidate existing tokens. Know remaining lifetimes, revocation capabilities, and whether backends check membership, grants, or migration state online. Migration plans must place a firm time limit on accepting legacy paths.

**Permission and data caches.** Invalidate or re-version caches impacted by tenant, principal mappings, and role mappings. Caches keyed by old IDs can serve wrong permissions or data after ID mapping. Include tenant context and appropriate versions in cache keys.

**Queues.** Messages must retain verifiable tenant, principal/actor (if any), business scope, and routing info. Never bulk-rewrite tenant IDs in messages whose semantics aren't understood. Jobs requiring execution-time permissions must re-verify access at the new execution site.

**Webhooks and integrations.** Check callback URLs, tenant bindings, event-read rights, signatures, and verification secrets. Events emitted from the source during transition must not be blindly treated as trusted events of the target tenant.

**API keys and share URLs.** Keys or pre-signed URLs may remain usable after membership shifts. Inventory issuing locations, scopes, lifetimes, revocation mechanisms, and re-issuance needs. Never assume switching SSO handled all machine-to-machine or file download paths.

**Audits and historical references.** Historical records should keep original info and traceable mappings. Never overwrite the actor in old logs with the target principal and erase the evidence of who acted when the event occurred.

## 11. Rollback must account for data and permission state

"Pointing back to source" is a valid rollback only while the source can still serve accurate data, identities, and current policies.

| Failure timing | Handling to consider |
|---|---|
| Target not yet open; source remains authoritative | Halt plan, resolve conflicts, and re-prepare |
| Source closed writes; target accepted no writes yet | May restore source after verifying state and permissions |
| Target already accepted business mutations | Reconcile or reverse-sync before reverting; consider fix-forward at target |
| Sensitive IAM changes occurred after cutover | Must preserve suspensions, revocations, or credential rotations upon recovery |
| Platform executed an irreversible action | Requires alternative recovery plan and approval gate prior to that step |

For instance, an account revoked at the target after cutover must never be reopened simply by restoring yesterday's source snapshot. Likewise, never restore compromised credentials or expired grants simply because they exist in a backup.

Plans should specify stop criteria, decision makers, acceptable downtime, acceptable data loss, and the point of no return requiring fix-forward instead of simple rollback. Recovery objectives must align with real tooling and data capabilities.

Rollback paths must also be tested where feasible. An unread config backup, incomplete mapping, or inaccessible encryption key is not proof of successful recovery.

## 12. Verifying success and closing the migration

Build verification suites across personas and scenarios, not just one admin test login:

| Scenario | What to prove |
|---|---|
| Validly mapped user | Logs in and holds only approved permissions at target |
| Two users sharing emails or duplicate accounts | Never merged without verification |
| User suspended before or during migration | Never reactivated outside plan |
| Same-named role with differing permissions | Mapping applies right semantics and scope |
| Unmapped principal | Receives no fallback broad permissions |
| Unrelated tenant users or workloads | Cannot read or modify migrating data |
| Source tokens, old sessions, or old API keys | Handled per defined transition and cutoff policy |
| Requests or jobs arriving at legacy cluster post-cutover | Never produce unauthorized writes |
| Machine-to-machine integrations at target | Hold right audience, identity, tenant binding, and required permissions |
| Revoke permission at target then attempt source restore | Never resurrects revoked permissions |

Object-count reconciliation, data checksums, and referential checks verify copying. Effective-permission reconciliation, positive access tests, and negative access tests verify IAM works properly. Both evidence sets are required.

A migration closes when moved scope passes acceptance, exceptions have explicit decisions, target operations stabilize, and legacy access paths are narrowed or retired per plan. Migration tooling, temporary accounts, transitional trusts, and privileged credentials must also be revoked once no longer needed.

Safe tenant migration preserves an explainable chain from source identity to target principal, from old permissions to approved permissions, and from source resources to new ownership. That unbroken chain lets organizations transition while upholding tenant isolation, auditability, and least privilege.
