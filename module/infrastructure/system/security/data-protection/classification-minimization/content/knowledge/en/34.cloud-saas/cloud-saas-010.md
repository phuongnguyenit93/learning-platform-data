# Cloud Access Review

In the **Cloud and SaaS** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, a **Cloud access review** is the periodic and event-driven activity of determining **who or which workload can actually read, modify, copy, export, share, delete, or grant permissions over Cloud/SaaS data and resources**, and reconciling those effective rights against roles, approved purposes, data classifications, and active approvals.

A delivery system may span object storage, a warehouse, managed databases, backup vaults, and customer-support SaaS. When an employee switches teams, removing them from the Support group can still leave behind **direct grants, inherited permissions, OAuth tokens, external guest access, signed URLs, service credentials, or backup read rights**. Reviews inspecting only group names or last-login timestamps reach false conclusions. This lesson focuses on **effective access** and actual remediation verification, while honestly surfacing unobserved paths.

Scope aligns with the module: designing **data classification and minimization policies from inventory and sensitivity labeling to usage purposes and sharing scopes**; applying masking, collection limits, retention, deletion, and lifecycle protection across logs, copies, and test data. Role names, policy strings, and durations in this lesson are illustrative—they **do not override** actual organizational authorities, retention schedules, or applicable legal rules.

> **Principle:** A review only carries weight when it captures **resource/data scope, principal, effective permissions, approved purpose, accountable owner, decision, remediation, post-change verification, and verification limits**. An "Approved" checkbox or UI screenshot never proves access was truly revoked.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish access reviews, access requests, provisioning, certification, IAM audits, security monitoring, and data deletion.
2. Inventory **users, groups, contractors, guests, admins, service accounts, workload identities, API tokens, OAuth apps, partner identities, and break-glass accounts**.
3. Distinguish **assigned, inherited, effective, potential, and actual-used privileges**, recognizing where telemetry is incomplete.
4. Review **control-plane, data-plane, resource policies, SaaS shares, delegated scopes, encryption/key access, and backup access**.
5. Design review campaigns scoped by classification, purpose, accountable owners, risk, and timeframes.
6. Detect **overprivileged access, public links, orphan users, standing admins, long-lived tokens, external shares, and escalation paths**.
7. Evaluate permissions at dataset, tenant, record, field, masking, and export granularity rather than relying on role names alone.
8. Separate access revocation from handling previously downloaded files or recipient-controlled copies.
9. Design attestations, exceptions, revoke/reduce actions, post-change verification, audits, and drift monitoring.
10. Practice using **Mermaid, JSON, YAML, SQL, Java/Spring Boot, and pseudocode**.
11. Test effective access, separation of duties, JIT elevation, service principals, and offboarding.
12. Track coverage, owner reviews, SLAs, exposure, and real outcomes without leaking sensitive metadata.

## 2. What Is an Access Review—and What Is It Not?

A cloud access review reconciles **existing access** against **authorized access still needed for current purposes**. Four core questions apply:

- **Who** can perform which action on which resource/dataset, under what context?
- **Why** was that entitlement granted, and is it still required?
- **Does it align** with data labels, tenants, time windows, contracts, and separation of duties?
- **How were excess or improper grants remediated and verified?**

### 2.1. Distinct from Access Requests

Access requests ask for new entitlements; reviews examine existing entitlements, including access via parent groups, resource policies, third-party apps, or tokens.

### 2.2. Distinct from Last-Used Audits

Last-used logs help prioritize reviews yet never prove whether access remains needed, safe, or revoked. Logs can have gaps, while vital backup-recovery roles may legitimately sit unused for months.

### 2.3. Distinct from Disabling SSO Accounts

Disabling an IdP login does not guarantee every SaaS-local account, active session, API key, or OAuth refresh token stops immediately. Verify live entry paths per provider semantics.

### 2.4. Distinct from Data Deletion

Revoking permissions blocks future access within controlled boundaries; it does not wipe already-downloaded files or partner copies. Copy inventories, deletion workflows, and recipient follow-ups remain separate processes.

## 3. Why Reviews Tie Directly to the Data Lifecycle

Proper access means more than holding `Reader`. A support agent may need masked phone access per assigned case without exporting raw contacts; a BI analyst may inspect aggregates without reading support notes.

| Event | Risk | Review Question |
|---|---|---|
| Cloud account/project created | Broad defaults | Are there standing admins or public resources? |
| Onboarding | Over-provisioning | Are roles bound to specific duties and datasets? |
| Role/team transfer | Stale rights remain | Were prior roles and direct shares removed? |
| Offboarding | Tokens/sessions survive | Were IdP, SaaS, keys, and grants handled? |
| New dataset | Unclear label/purpose | Who may read raw, fields, or export? |
| Upgraded to Restricted | Old ACLs too wide | Must access be narrowed immediately? |
| New SaaS/OAuth integration | New recipient | What scopes does the app hold and for what purpose? |
| Partner contract ends | Guest/cross-account trust stays | Were access revoked and copies addressed? |
| New backup/replica | Data duplication | Who holds restore or decrypt rights? |
| Incident or anomaly | Live exposure | Is containment run before deeper reviews? |
| Retention/hold changes | Risky delete/restore powers | Are SoD and approvals enforced? |
| Periodic review | Long-lived standing grants | Who attests and with what evidence? |

### 3.1. Access Reviews Are Continuous

Quarterly campaigns cannot replace event-driven triggers such as leavers, new public links, new credentials, or classification upgrades.

### 3.2. Business Ownership

Platform admins understand IAM and provider quirks, yet **data owners** determine whether someone genuinely needs raw phone access or record exports. Reviews require both.

## 4. Cloud and SaaS Surfaces Requiring Coverage

| Surface | Permissions to Inspect |
|---|---|
| Cloud org/account/project | Org/admin roles, delegated policies, federation |
| IAM/IdP | Users, groups, nested groups, role trusts, SSO/SCIM |
| Compute/serverless | Workload identities, deploy/impersonation, secrets |
| Object storage | Bucket/object ACLs, public access, signed URLs, versions |
| Managed databases | DB users/roles, SQL grants, RLS, field views |
| Warehouse/BI | Dataset/table/report grants, extracts/exports |
| KMS/secrets | Key decrypt/read grants, secret access, key policies |
| Backup vaults/snapshots | Restore, download, export, and retention changes |
| Logs/observability | Raw trace/log queries, downloads, alert exports |
| SaaS CRM/support | Object/record access, agent roles, reports |
| SaaS collaboration | Document/folder shares, guests, public links |
| OAuth/integrations | Delegated scopes, app rights, user/admin consent |
| CI/CD | Runner/deployment service principals and secrets |
| Third-party/vendor | Cross-account trusts, guest accounts, API keys |
| AI/RAG | Uploaded corpora, embeddings, prompt logs, model projects |
| Devices/endpoints | Sync folders, downloads, managed endpoint copies |

### 4.1. One Resource Can Have Multiple Access Paths

A single file can combine inherited group read, a direct guest share, and an anonymous link. Removing one entitlement rarely closes every effective path.

### 4.2. Cloud IAM Alone Does Not Tell the Whole Truth

Applications enforce domain roles and records in the data plane: an operator holding storage-level IAM might still be blocked by app RLS, whereas a CSV exported to cloud drive exposes data completely outside DB ACLs.

### 4.3. Unmanaged Copies

Local files on unmanaged devices or external email forwards may be unobservable. Report `Unknown`/`Outside Control` rather than asserting every copy was reclaimed.

## 5. Control Plane, Data Plane, and Escalation Paths

### 5.1. Control Plane

Changing IAM policies, role assignments, key policies, storage ACLs, minting API keys, deploying workloads, adjusting retention, restoring snapshots, or enabling public sharing.

### 5.2. Data Plane

Reading/querying records, searching, exporting datasets, downloading attachments, decrypting, modifying, or deleting records.

### 5.3. Indirect Privileges

An actor lacking direct `READ` who can **edit policies, impersonate service accounts, deploy code under privileged roles, mint tokens, or restore/export backups** can still obtain effective read access. Reviewing `READ` alone misses privilege escalation.

### 5.4. "Read-Only" Roles Still Cause Exposure

A role named `ReadOnly` may read raw audit logs, sensitive query metadata, or download dashboards. Inspect **actual actions, resources, and data labels**, never trust role names.

### 5.5. KMS Complements—Never Replaces—IAM

Object read permission and KMS decryption can operate as separate gates. Review key grants/policies in context; storage encryption never implies everyone holding `Decrypt` is approved to read all data.

## 6. Assigned, Inherited, Effective, Potential, and Actual Use

| Concept | Meaning | Example |
|---|---|---|
| Assigned | Directly attached permission | Alice holds role `Editor` |
| Inherited | Derived via group/folder/org | Support group inherits project access |
| Effective | Net permission post-evaluation/conditions | Can read Dataset X right now |
| Potential | Reachable via trust/grant/deploy chains | Can assume a privileged role |
| Actual use | Observed actions in logs | Exported a report |
| Approved need | Scope authorized by owner | View masked case contacts |
| Residual access | Remaining paths/copies post-revocation | API tokens, downloaded files |

### 6.1. Evaluators Vary by Provider

Identity policies, resource policies, explicit denies, org SCPs, session policies, permission boundaries, trusts, conditions, and SaaS app-local grants interact differently. **Never compute effective access by summing role lists across platforms**—use product-appropriate simulators/APIs and live checks.

### 6.2. Context Shifts Effective Access

MFA, IP/device posture, time windows, sessions, principal tags, and delegation context alter outcomes. Conditional grants still require review for risk and condition-loosening hazards.

### 6.3. Last-Used Does Not Prove Unneeded

A role unused for 90 days could be an essential DR break-glass path; a heavily used grant could violate approved purpose. Pair usage telemetry with owner approvals and recovery requirements.

### 6.4. Evidence Must State Observation Coverage

If CloudTrail or SaaS audit APIs omit data-plane reads, zero events never prove a permission went unused.

## 7. RBAC, ABAC, ReBAC, and Separation of Duties

### 7.1. RBAC

Maps roles to duties and permissions. Easy group management, yet prone to role explosion, wildcards, multi-assignment, and privilege creep.

### 7.2. ABAC

Evaluates attributes such as tenant, classification, purpose, project, environment, device, region, and case assignment. Requires trustworthy attribute sources, clear rules, and fail-closed defaults when labels are Unknown.

### 7.3. ReBAC

Authorizes via relationships: agent assigned to support case, project member, active contracted partner. Relationships need owners, expiration, and cleanup upon role changes or offboarding.

### 7.4. Authentication Is Not Authorization

SSO/MFA authenticates actors and sessions—it never grants access to arbitrary files. Field, record, and tenant checks belong in the data plane.

### 7.5. Separation of Duties

Requesters must not approve their own access; operators applying grants should be distinct from independent verifiers for sensitive assets; anyone controlling legal holds must not hold unchecked rights to purge case evidence.

## 8. Differences Across Cloud and SaaS Platforms

Always rely on documentation and APIs matching the **exact live provider and version**; below are layers to inspect rather than an evaluator substitute.

### 8.1. AWS-Style

Inspect IAM identity policies, resource policies, role trust/assume-role chains, org SCPs/RCPs, permission boundaries, session policies, explicit denies, S3 object/bucket versions, and KMS key policies. One `Allow` statement never proves access in every context.

### 8.2. Azure / Entra-Style

Inspect management-plane role assignments, data-plane RBAC/ACLs, Entra groups/service principals, PIM elevation, Conditional Access, app consents, storage/SQL data roles, and inherited management-group/subscription scopes.

### 8.3. Google Cloud-Style

Inspect org/folder/project IAM policies, allow/deny/IAM Conditions, service accounts/agents, workload federation/impersonation, per-resource ACLs, storage/BigQuery IAM, and org constraints.

### 8.4. SaaS App-Local

SSO governs login only. SaaS tools maintain local admins, OAuth grants, document shares, guests, public links, and record-level ACLs. Inspect application-native layers directly.

### 8.5. Always Report Coverage Limits

If reviewers cannot inspect old file versions, nested groups, or app-local roles, record `UNKNOWN_COVERAGE` and escalate. Never treat an inventory API returning 403/missing data as clean proof.

## 9. Identity Inventory: Humans and Workloads

| Principal | Review Questions |
|---|---|
| Employee | Still in same role, department, project, and active cases? |
| Contractor | Valid sponsor, contract end date, guest status? |
| Privileged admin | Is standing access needed, or can JIT replace it? |
| Break-glass | Tightly guarded, alerted, and periodically recovery-tested? |
| Shared account | Attributed or replaceable with individual/workload auth? |
| Service account | Clear workload owner, purpose, and auth method? |
| Managed/workload identity | Trust binding, runtime, and bounded resource scope? |
| OAuth application | Admin/user consent, scopes, refresh tokens? |
| API credential | Issuer, audience, expiry/rotation, and revocation path? |
| CI/CD runner | Can it deploy under or assume privileged production roles/secrets? |
| External guest | Sponsor, last approved purpose, active links/shares? |
| Third-party federated principal | Trust/contract boundary and expiry? |
| SaaS bot user | Which export rights and automations genuinely need it? |
| Dormant/orphan | Owner confirmed or live sessions/tokens remaining? |

### 9.1. Joiner–Mover–Leaver

Movers must lose prior job roles—never only add new groups. Leavers need checks spanning direct shares, SaaS-local logins, long-lived tokens, OAuth grants, and managed service credentials.

### 9.2. Service Accounts Lack HR Feeds

Enforce owners, purposes, review expiries, credential rotation, and usage checks. Never delete vital backup/DR accounts solely for low usage—yet never keep unowned accounts forever "because it's system stuff."

### 9.3. Break-Glass Follows Dedicated Policy

Guard strictly with alerts and regular drills; avoid wiping all emergency recovery paths and risking outages. Review independent approvals and actual invocations.

## 10. Data Inventory, Classification, and Access Obligations

Bind every resource review to **actual underlying data**, not merely the cloud account owner.

### 10.1. Required Inventory Attributes

- `ResourceRef` and location (org/account/tenant/project).
- `Dataset/assetRef`, owner, steward.
- Classification, version, C/I/A/compartment.
- Field/record scope and data labels.
- Approved purpose and permissible recipients.
- IAM and data-plane access policy refs.
- Retention, hold, and deletion rules.
- Backup, replica, export copy, and vendor location refs.
- Risk tier and next review trigger/cadence.

### 10.2. Mixed-Sensitivity Buckets

A bucket tagged `Internal` may hold `Restricted` objects. When permissions attach at bucket level, enforce protection matched to the highest-sensitivity objects or segregate prefixes—never default to the loosest tag.

### 10.3. Unknown Labels

Never downgrade an unlabeled dataset because a quick DLP scan spotted zero phone numbers. Route to data owners, enforce conservative defaults, and update the data map.

### 10.4. C / I / A Balance

Confidentiality governs reading; Integrity governs writes/deletes/policy edits; Availability governs disabling services, purging backups, or destroying keys. Sensitive reviews balance all three.

## 11. Granular Actions Instead of a Single "Admin" Role

| Action | Data-Protection Implication |
|---|---|
| `LIST/METADATA` | May expose schemas, object names, dataset existence |
| `READ/QUERY` | Views raw, masked, or aggregated contents |
| `SEARCH` | Finds records and enables inference |
| `EXPORT/DOWNLOAD` | Spawns new persistent copies |
| `SHARE/INVITE` | Opens access to new recipients |
| `CREATE_TOKEN/KEY` | Issues independent credentials with own lifecycles |
| `IMPERSONATE/ASSUME_ROLE` | Acquires rights via trust chains |
| `ALTER_POLICY` | Reshapes authorization boundaries |
| `DECRYPT` | Unlocks plaintext given object read |
| `RESTORE/SNAPSHOT` | Re-exposes historical data or clones copies |
| `WRITE` | Mutates data integrity |
| `DELETE/PURGE` | Destroys data, backups, or held objects |
| `CHANGE_RETENTION` | Alters preservation commitments |
| `OWNER/ADMIN` | Implies indirect control paths requiring review |

### 11.1. Masked Viewing Is Not Raw Exporting

A support agent viewing masked phones per case must not gain table queries or raw CSV exports. Separate action permissions, field projections, and audit logs.

### 11.2. Backup Restores Are Data Access Rights

Restoring a snapshot into a test workspace or downloadable dump unlocks historical plaintext. Review trusts, restore destinations, read ACLs, and reapplication of deletion tombstones.

## 12. Principal -> Entitlement -> Resource -> Data Graph

~~~mermaid
flowchart TD
    A["People, groups, guests, workloads"] --> B["Direct grants, roles, nested groups, OAuth"]
    B --> C["Policy/context evaluator"]
    C --> D["Cloud/SaaS resources"]
    D --> E["Datasets, fields, versions, copies"]
    F["HR/contract + purpose approvals"] --> G["Expected access"]
    H["Classification, retention, holds"] --> G
    E --> G
    C --> I["Effective-access diff"]
    G --> I
    I --> J{"Review decision"}
    J -->|Keep justified| K["Attestation + validity/expiry"]
    J -->|Revoke/reduce| L["Authorized remediation"]
    J -->|Unknown| M["Escalate, containment, coverage gap"]
    L --> N["Post-change rescan and negative test"]
    K --> O["Evidence and next review"]
    N --> O
    M --> O
~~~

### 12.1. Multiple Paths to One Resource

A principal may gain access via Group A plus a direct file share. Reviews must inspect all major paths; pulling someone out of one group may leave direct links active.

### 12.2. Context and Confidence

Membership graphs need versions and timestamps. Missing resource policies or nested groups yields partial effective evaluations—always surface coverage limits.

### 12.3. Entitlement Graphs Do Not Prove Data Erasure

Post-revocation, copies linger in Downloads, BI extracts, emails, and partner stores; the graph guides target discovery while deletion workflows handle copy disposal.

## 13. End-to-End Cloud Access Review Workflow

Campaigns run on schedules or risk triggers, taking **resource scope, identity snapshots, approved baselines, data classifications, and review owners**.

~~~mermaid
flowchart TD
    A["Define scope, risk, review window"] --> B["Inventory identities/resources and copies"]
    B --> C["Collect grants, shares, sessions and OAuth"]
    C --> D["Resolve effective/potential access"]
    D --> E["Attach owner, purpose and data labels"]
    E --> F["Create review items with evidence"]
    F --> G{"Reviewer decision"}
    G -->|Approve with scope| H["Attestation and next review"]
    G -->|Reduce/revoke| I["Authorized change request"]
    G -->|Unknown/hold| J["Owner escalation and containment"]
    I --> K["Apply via provider/SaaS API"]
    K --> L["Re-enumerate paths and verify denial"]
    H --> M["Close with factual findings"]
    L --> M
    J --> M
    M --> N["Continuous monitoring and triggers"]
~~~

### 13.1. Campaign Scope

Define orgs/tenants/accounts, resource/data tiers, timeframes, principal types, and actions. A review covering "all humans" while omitting machine accounts and OAuth apps is incomplete.

### 13.2. Snapshot Consistency

Users change roles mid-campaign. Record `snapshotAt`, entitlement versions, `observedAt`, and API coverage; before revoking, compare against current live state so newly approved valid grants aren't broken.

### 13.3. Reviews Do Not End at Clicking "Approve Revoke"

Queues, API errors, and owner delays separate `REVOKE` decisions from actual provider updates. Report resolved only after re-evaluating effective paths—never mistake ticket `Closed` for revoked access.

### 13.4. Assign Owners to Unknowns

When ownership or effective rights stay unclear, never auto-approve for convenience. Assign an owner, deadline, containment where warranted, and document campaign limits.

## 14. RACI and Accountable Authorities

| Role | Responsibility | Cannot Unilaterally Self-Grant |
|---|---|---|
| Data owner | Approves purpose and raw/field/export need | Bypass holds or tenant boundaries |
| Resource/cloud owner | Infrastructure, uptime, technical scope | Business permission over all datasets |
| Line manager | Confirms current org role | Declassify data sensitivity |
| IAM operator | Enumerates and executes authorized changes | Self-approve own privileges |
| SaaS app owner | Local roles, shares, OAuth apps | Exceed approved data profiles |
| Workload owner | Service identities and auth flows | Dump raw datasets for ad-hoc debugging |
| Security/privacy | High-risk reviews, labels, threat models | Override every business owner decision |
| Legal/compliance (when applicable) | Retention, holds, and contract bounds | Bypass IAM controls |
| Internal audit | Evaluates controls and evidence | Apply grants and self-certify |
| Partner sponsor | Guest and contract scope | Grant open access to all partner staff |

### 14.1. Separate Certification from Execution

No single person should request standing admin, approve it, provision it, and attest it. High-risk actions demand independent approvers and provider-verified evidence.

### 14.2. Attestation Is Not Just Clicking "Keep"

Retaining access must record resource/action/field scope, purpose, owner, justification, `effectiveUntil`, approver, conditions, and `evidenceRef`. Absent an expiry date, require an approved review trigger/cadence.

### 14.3. Handling Reviewer Disagreements

When a manager says "needs access" while a data owner says "no raw reads," follow policy authority using masked views, time-boxed grants, or escalation—never pick the widest option by default.

## 15. Nested Groups, Inherited Access, and Direct Grants

Reviews must unwind full membership and sharing chains.

### 15.1. Example

- User U belongs to `Support East`.
- `Support East` nests inside `Operations Global`.
- `Operations Global` holds `Reader` on a storage container.
- File F carries a direct share to User U.
- User U also authorized an OAuth app able to read files.
- User U holds an eligible break-glass role.

Removing U from `Operations Global` while leaving the direct share and OAuth grant intact still leaves F exposed to U.

### 15.2. Access Chains Are Graphs, Not Strict Trees

Nested groups and cross-tenant assignments create multi-path graphs. Guard against cycles, depth limits, guest states, group-sync lag, and per-resource inheritance.

### 15.3. Dynamic Groups

Attribute-driven groups mutate automatically. Review membership predicates, attribute integrity, last evaluation timestamps, and escalation risks if attributes change.

### 15.4. Role Definition Drift

A role approved yesterday gains new permissions today when admins edit its definition, silently elevating all assignees. Trigger reviews on role definition edits, not only membership shifts.

### 15.5. Machine Identities Inside Groups

Service principals placed in directory groups follow distinct trust paths from employees. Never assume HR termination workflows clean up machine accounts.

## 16. File/Folder Sharing, Signed URLs, and Public Access

Storage and SaaS tools grant access at document, folder, or link level.

### 16.1. Sharing Modes

- Direct user email/identity share.
- Guest or external tenant invite.
- Group or inherited folder ACLs.
- Anyone-with-link / anonymous access.
- Domain-wide sharing.
- Public object/bucket policies.
- Signed URLs or bearer links with expiry.
- Public embeds, publishes, or report subscriptions.
- Owner-authorized SaaS app connectors.
- Local syncs and downloads.

### 16.2. Prioritize Anonymous and Public Exposures

A Confidential object sitting behind a public link demands immediate containment under incident/policy rules—never wait for the next quarterly review.

### 16.3. Signed URLs Are Not Per-User RBAC

Anyone holding a valid signed URL exercises its embedded permissions until expiry. Revocation/expiry differs from deletion and cannot recall saved downloads.

### 16.4. Inherited Folder Permissions

Dropping a Restricted file into a public folder exposes it via inheritance; inspect effective readers per provider. Renaming folders or hiding UI views never alters ACLs.

### 16.5. Versions and Caches

Unsharing the current file does not erase previous versions, previews, search indexes, or synced copies. Tie exposure findings directly to copy-disposal workflows where needed.

## 17. SaaS OAuth Grants and Third-Party Integrations

OAuth apps operate via delegated user scopes or app-wide service permissions. Initial consent rarely proves ongoing alignment with current purpose.

### 17.1. Details to Record

- `App/clientRef`, verified publisher, and internal owner.
- Delegated vs. application scopes.
- Audience APIs and tenant scope.
- User/admin consent, `grantedAt`, and expiry if any.
- Refresh token, secret, and certificate lifecycles.
- Read, export, write, and delete capabilities.
- Observed API access logs within visibility.
- Vendors, subprocessors, and regions for outbound transfers.
- Last review date, business justification, and contract.
- Revoke, rotate, and disable procedures.

### 17.2. Broad Scopes Create Risk

An app reading all docs, mailboxes, or CRM records far exceeds what a ticket-status sync needs. Review permissions at actual data granularity instead of rubber-stamping "needs sync."

### 17.3. Consent Revocation Does Not Wipe Copied Data

Revoking tokens stops future API calls; if the third party already ingested raw records, follow up with scoped vendor deletion/retention requests and evidence.

### 17.4. Read Scope Names Carefully

`Files.Read` behaves differently across vendors—consult provider docs/APIs rather than guessing a scope reads only low-risk items.

### 17.5. Shadow IT

Users install plugins and automations outside formal reviews. Audit marketplace policies, user-consent rules, OAuth inventories, and anomaly alerts.

## 18. SCIM, SSO, and Joiner–Mover–Leaver

**SSO** and **SCIM** manage core identities cleanly yet omit many application-local entitlements.

### 18.1. Joiner

Provision accounts matching exact job roles/least privilege, verifying tenant scope and contractor end dates—never hand out `Global Admin` to reduce onboarding friction.

### 18.2. Mover

On team transfers, **strip legacy roles**, direct shares, local app roles, assigned cases, and privileged sessions—adding new groups alone causes privilege accumulation.

### 18.3. Leaver

Disable IdP login, confirm SaaS deprovisioning, revoke active tokens/sessions per provider rules, clear app-local grants, rotate shared secrets, reassign doc/workflow ownership, and review prior exports.

### 18.4. SCIM Propagation Delays

Deprovision calls can queue or silently fail. Track job states, retries, target readbacks, and overdue alerts—never equate "SCIM request accepted" with verified revocation.

### 18.5. SaaS-Local Fallback Logins

Apps frequently maintain local passwords or break-glass admins bypassing SSO. Inventory those accounts, MFA posture, and governance so disabling IdP doesn't leave side doors open.

## 19. Privileged Identity Management, JIT, and Emergency Access

Goal: minimize **standing privileges** capable of broad data exposure.

### 19.1. Just-in-Time Elevation

Require bounded activation windows, business justifications, approvals/MFA, and full session audits. Automatic expiry helps yet still requires checking surviving sessions, tokens, and created artifacts.

### 19.2. High-Risk Roles Requiring Strict Review

- IAM policy admins and role-assignment admins.
- KMS key policy and secret managers.
- Database superusers and warehouse owners.
- Backup, restore, and export admins.
- Organization owners and root-equivalent principals.
- SaaS global admins and audit-log config admins.
- CI/CD admins able to deploy under high-privilege runtime roles.

### 19.3. Break-Glass

Guard tightly with alerts, small rosters, and periodic recovery drills—never eliminate every emergency route and jeopardize availability; govern under dedicated policy.

### 19.4. Privilege Escalation via Deployments

Someone barred from direct DB reads who can edit CI pipelines and deploy code under a DB-reading service role can exfiltrate data. Audit effective/potential escalation paths, code approvals, workload trusts, and egress rules.

### 19.5. Never Keep Standing Admin Out of Convenience

Whenever JIT is viable, scope elevation by resource, window, and ticket. Where standing roles remain vital for recovery, document owners, compensating controls, and review cadences.

## 20. Service Accounts, Workload Identities, and Federation

Machine identities frequently hold wide data access and outlive employees.

### 20.1. Safer Patterns

- One dedicated workload identity per app/service purpose—avoid shared keys.
- Short-lived federated workload identities where supported.
- Bound audience, subject, tenant, environment, and resource scope.
- Zero static keys in repos, CI artifacts, logs, or notebooks.
- Explicit rotation, revocation, and accountable owners.
- Inventory workloads actively using each role/SA, not just principal names.
- Strict separation across dev, test, and prod, including backup/warehouse roles.

### 20.2. Service Account Permissions

An ETL needing `SELECT` on approved partition columns never needs bucket-wide storage admin. Enforce least privilege plus data-plane field/row scopes and verify jobs avoid `SELECT *`.

### 20.3. CI/CD Role Assumption

Untrusted pull-request pipelines must never assume production data roles. Constrain trust policies by branch, repository, environment, approvals, and artifact protections—never assume "build runners are machines, so they're safe."

### 20.4. Keyless Still Requires Reviews

Federated workload identities eliminate static keys yet still depend on role assignments, trust policies, and token issuance. Audit who can impersonate whom and effective target rights.

### 20.5. Dormant Service Identities

An idle bot holding export privileges requires owner review—neither auto-delete without checking undocumented recovery uses nor leave untouched indefinitely for having no `last-used` timestamp.

## 21. Secrets, Tokens, Sessions, and Revocation Semantics

Effective access persists inside **issued credentials**, not only current IAM bindings.

### 21.1. Credentials to Distinguish

| Credential | Review Focus |
|---|---|
| Static API key | Owner, environment, scope, rotation, storage |
| OAuth refresh token | App scopes, consent, revocation mechanics |
| Access token/session | Expiry, audience, caches, invalidation behavior |
| Service account key | User-managed keys, allowed uses, rotation |
| SSH/private key | Target hosts, bastions, and audit logs |
| Signed URL | Resource, verb, TTL, bearer sharing risk |
| Database password | Account/role scope, rotation, logging |
| KMS grant | Key usage, decrypt semantics, exceptions |

### 21.2. Policy Revocation May Not Kill Open Sessions

Depending on the provider, minted JWTs or live sessions survive until expiry or introspection checks. Plan session revocation and token invalidation per threat model—never promise instant cutoffs untested.

### 21.3. Rotation and Access Reviews Complement Each Other

Rotating a secret stops leaked keys without fixing an overprivileged role; trimming a role leaves stale static keys exposed elsewhere. Review both together.

### 21.4. Never Store Raw Tokens as Review Evidence

Log `credentialRef`, issuer/type, issued/expiry/rotation metadata, scope, and status—never paste raw keys or tokens into tickets.

## 22. Field-Level, Row-Level, and Purpose-Aware Access

Table- and bucket-level cloud roles are often too coarse for sensitive data.

### 22.1. Field Scope

An orders table holds status, route, phone, address, and `credentialRef`. Support needs masked phone; analytics needs status/latency; finance needs reconciliation columns. Separate views, row/column policies, and export profiles by purpose.

### 22.2. Row Scope

An agent assigned a case should read only orders in that case—not the entire tenant. Even when IAM permits calling the API, domain authorization must verify case assignment and ownership.

### 22.3. Purpose Checks

Access authorized for delivery support does not permit advertising or AI training reuse. Enforce purpose, recipient, and workflow checks at runtime as well as during campaigns.

### 22.4. Masking Does Not Replace Access Reviews

If the UI masks phone numbers while an export API or BI table returns raw columns, reviews must catch data-plane bypasses. Probe every read and export path, not just screenshots.

### 22.5. Approved Datasets vs. Derivative Copies

BI extracts, materialized tables, and cached marts retain raw fields even after primary DB ACLs tighten. Audit permissions across every downstream copy following lineage.

## 23. Backups, Snapshots, Logs, and Test Clones

Someone barred from production DBs may still reach data via backups, logs, exports, or non-prod clones.

### 23.1. Backup and Restore Privileges

Inspect vault reads, snapshot restores, archive exports, cross-account/region copies, key decryption, and retention/hold edits. Restoring into dev/test creates plaintext copies under looser ACLs.

### 23.2. Log and Telemetry Access

HTTP request bodies, SQL bind params, stack traces, and support notes leak into logs. Dashboard viewers should not gain raw customer views—minimize at the source and tighten log backend ACLs.

### 23.3. Test Environments

Non-prod replicas or prod dumps require formal approvals, sanitization, TTLs, owners, tight groups, and verified cleanup. Never assume non-prod means non-sensitive if real data sits inside.

### 23.4. Backup Retention Is Not Read Permission

A recovery backup may stay preserved after users leave or delete accounts. Block unauthorized restores/rehydration and apply deletion tombstones on recovery—without blindly deleting backups under valid holds.

### 23.5. Incident Evidence

When preserving raw evidence for authorized cases, strictly scope access and retention. Audit archives never become control-free dumps.

## 24. External Vendors, Cross-Account Access, and Offboarding

External access spans entities and data copies outside direct internal management.

### 24.1. Before Granting External Access

- Verify legal entity, tenant/workload, and internal sponsor.
- Bind to contract or approved processing purpose.
- Scope exact fields, environments, and regions.
- Lock down authentication, federation, and trust conditions.
- Clarify whether export, download, or resharing is permitted.
- Set expiry, review cadence, and last approved use.
- Verify logging, evidence, and revocation steps.
- Confirm recipient retention, hold, and deletion duties.
- Address subrecipients/subprocessors where applicable.

### 24.2. Cross-Account Trust

External accounts can assume roles unexpectedly if trust policies stay wide, conditions weaken, or principal scopes drift. Review **both trust policies and target permissions**, not just internal user rosters.

### 24.3. Partner Offboarding

Revoking one IAM role is never enough. Audit guest accounts, SaaS shares, API tokens, federation, vendor apps, backup exports, and prior copies—issuing scoped deletion/attestation requests for external copies while stating limits.

### 24.4. Vendor Deletion Statements Differ from Physical Proof

Contractual deletion confirmations rarely offer physical proof across every subprocessor and employee device—record exact assurance tiers honestly.

## 25. AI, RAG, and SaaS Integrations Accessing Data

AI integrations often accumulate sweeping permissions "so the assistant can search documents."

### 25.1. RAG Retrieval

A vector-index service principal must not retrieve arbitrary documents. Tag indexed chunks with `sourceDocumentRef`, ACL/tenant/compartment, version, and active deletion state, enforcing checks before stuffing chunks into prompts.

### 25.2. Connector Scopes

SaaS AI tools holding full Drive or mailbox OAuth scopes ingest far beyond chatbot needs. Inspect scopes, consents, vendor recipients, regions, chat logs, and retention.

### 25.3. Training and Evaluation Datasets

Analytics read rights never authorize sending datasets to external model training. Separate purpose, approved projections, vendor copy inventories, and sign-offs.

### 25.4. Prompt Logs and Telemetry

Admins barred from reading HR files might read prompt traces echoing extracted file contents. Lock down AI log/observability ACLs and minimize inputs pre-capture.

### 25.5. Source Deletion Leaves AI Derivatives Behind

Embeddings, uploaded files, eval sets, and vendor logs follow independent lifecycles. Access reviews catch exposure, while deletion verification must probe actual AI provider outcomes.

## 26. Prioritizing Reviews by Risk and Data Classification

Not all entitlements carry equal risk. Prioritize by **blast radius, reachable data sensitivity, and escalation/copy potential** rather than role title alone.

### 26.1. Key Risk Signals

| Signal | Why It Matters |
|---|---|
| `Restricted`/`Confidential` label | High confidentiality impact if exposed |
| Public/anonymous/external grants | Unbounded recipients and weak control |
| Privileged or policy-writing roles | Can mint additional access |
| Export/download/restore rights | Spawns persistent copies beyond primary DB |
| Long-lived service credentials | Extended exposure and weak attribution |
| Dormant or orphan principals | Lacks active purpose or owner |
| Cross-tenant/cross-account trusts | Crosses isolation boundaries |
| Missing MFA/device checks | Raises account-takeover exposure |
| Anomalous last-used activity | Demands investigation before judging |
| Unknown label/owner/coverage | Blind spot blocking risk evaluation |
| Retention/hold edit permissions | Threatens evidence or compliance |
| Broad AI/provider scopes | Pushes data outside boundaries |

### 26.2. Avoid Arbitrary Point-Summing Alone

Scoring helps triage, yet a public `Restricted` dataset demands immediate action even if its sum looks modest. Pair scoring with policy **hard gates**.

### 26.3. Confidence Is an Independent Axis

Low API visibility never implies low risk. Always report connector completeness and coverage health alongside findings.

### 26.4. Risk-Driven Review Cadence

Standing admins and external sensitive shares need tighter periodic and event-driven reviews than low-risk aggregate metrics—set frequency via risk schedules rather than uniform timers.

## 27. Entitlement Decision States and State Machine

Never collapse reviews into a bare `approved` boolean.

~~~mermaid
stateDiagram-v2
    [*] --> Discovered
    Discovered --> Scoped: identity and data mapped
    Scoped --> EvidencePending: effective access incomplete
    Scoped --> ReviewerPending: evidence sufficient
    EvidencePending --> ReviewerPending: evidence recovered
    EvidencePending --> Escalated: timeout or high risk
    ReviewerPending --> Approved: justified + time bounded
    ReviewerPending --> RevokePlanned: excess or expired
    ReviewerPending --> ExceptionRequested: time-limited need
    ReviewerPending --> Escalated: conflicting owners
    RevokePlanned --> ChangeExecuting: authorized operator
    ChangeExecuting --> VerificationPending: provider action result
    VerificationPending --> RevokedVerified: all managed paths denied
    VerificationPending --> RemediationFailed: still effective or unknown
    RemediationFailed --> ChangeExecuting: retry/reconcile
    ExceptionRequested --> Approved: independent approval
    ExceptionRequested --> RevokePlanned: denied
    Approved --> Scoped: role, data or policy change
    RevokedVerified --> Scoped: new grant discovered
~~~

### 27.1. Approvals Require Informed Authority

Reviewers must inspect role/resource/action, data label, purpose, owner, expiry, and downstream impact. Never click "Approve All" on high-risk items lacking evidence.

### 27.2. Pending Change Is Not Revoked

Dispatched API calls still queue or fail, sessions linger, and alternate shares survive. Transition to `RevokedVerified` strictly after re-evaluating scope with sufficient proof.

### 27.3. Exceptions Have Lifecycles

Incident or temporary exceptions demand an owner, rationale, independent approval, expiry, compensating controls, and scheduled re-review—never hardening into permanent standing rights.

### 27.4. Missing Telemetry Is Not Denied Access

When connectors fail to expand nested groups or app-local roles, record `Unknown`/`Partial` instead of `Verified Denied`.

## 28. Exceptions, Legal Holds, and Retention Constraints

Revoking entitlements can intersect operational continuity or preservation obligations.

### 28.1. Temporary Exceptions

If an on-call engineer must inspect Restricted logs during an outage, grant scoped project/field access strictly for a JIT window with approval and audit—not whole-warehouse access.

### 28.2. Legal Holds Do Not Grant Query Rights

A held backup must stay preserved, yet staff managing holds need no automatic rights to read raw data. Govern **hold scopes**, read access, and delete/retention edits independently.

### 28.3. Blocking Reads Leaves Integrity/Delete Exposure

Stripping `READ` might leave `DELETE` or admin powers over backups untouched. Audit Integrity and Availability permissions separately.

### 28.4. Time-Bound Exception Reviews

When incidents close or contracts end, revoke exceptions and verify—never auto-renew simply due to recent use.

## 29. Illustrative YAML Policy-as-Code

This is an **illustrative design schema**, not directly deployable to AWS, Azure, Google Cloud, or SaaS tools. Map policies onto real IAM evaluators, provider APIs, and approved access matrices.

~~~yaml
policy_id: CLOUD-SaaS-ACCESS-REVIEW-EXAMPLE
version: 3
status: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
lesson: Cloud access review

governance:
  accountable_roles:
    data_owner: dataset_need_to_know
    resource_owner: infrastructure_scope
    iam_operator: implement_authorized_changes
    security_reviewer: high_risk_exception
    external_sponsor: guest_and_partner_scope
  separation_of_duties:
    prohibit_self_approval_for_privileged_grants: true
    independent_verifier_for_high_risk_revoke: true
  missing_owner: ESCALATE_AND_RESTRICT_BY_APPROVED_POLICY

inventory:
  principal_types:
    - human_user
    - external_guest
    - privileged_admin
    - break_glass
    - workload_identity
    - service_account
    - oauth_application
    - long_lived_credential
    - partner_federation
  resource_types:
    - cloud_account_project
    - storage_object_and_versions
    - database_and_warehouse
    - saas_document_record_report
    - backup_snapshot_archive
    - observability_and_logs
    - secret_and_kms_key
    - ci_cd_runtime
    - ai_rag_provider_corpus
  require_classification_and_purpose: true
  unknown_label: OWNER_REVIEW_REQUIRED

effective_access:
  enumerate_direct_and_inherited: true
  evaluate_resource_policies: true
  inspect_role_trust_and_impersonation: true
  inspect_external_links_and_oauth_grants: true
  distinguish_control_and_data_plane: true
  include_contextual_conditions: true
  evaluate_access_to_managed_copies: true
  partial_observation: UNKNOWN_NOT_DENIED
  simulate_with_provider_when_supported: true

risk:
  high_priority_findings:
    - restricted_data_public_share
    - privileged_role_without_valid_owner
    - cross_tenant_data_access
    - external_oauth_scope_too_broad
    - unmanaged_long_lived_credential
    - unapproved_export_or_backup_restore
  actual_usage_without_causation: never_auto_approve

review:
  scope: approved_campaign_scope
  reviewer_source: trusted_business_owner_registry
  require_purpose_and_data_need: true
  require_field_and_record_scope_when_applicable: true
  review_all_grant_paths: true
  record_decision_and_expiration: true
  permit_exception_only_with_approval: true

remediation:
  action_types:
    - remove_direct_grant
    - remove_group_membership
    - narrow_resource_scope
    - revoke_external_share
    - revoke_oauth_consent_or_token
    - rotate_compromised_credential
    - disable_or_deprovision_account
    - require_jit_for_privilege
    - restrict_sensitive_data_plane
  current_state_recheck: true
  preserve_approved_recovery_paths: true
  destructive_actions_require_separate_review: true
  provider_acceptance_is_not_verified_completion: true
  verify_all_known_effective_paths_after_change: true
  unresolved_copy_access: report_limitation

data_protection:
  raw_contact_exports: separately_authorized
  masked_view_read_does_not_imply_raw_export: true
  prevent_unreviewed_saas_oauth_egress: true
  retention_and_hold_policy_are_independent: true
  data_already_downloaded_requires_copy_workflow: true
  no_raw_credentials_in_review_evidence: true

evidence:
  fields:
    - campaign_ref
    - principal_ref
    - entitlement_ref
    - resource_ref
    - action_scope
    - policy_version
    - reviewer_decision
    - actual_change_result
    - verified_at
    - controlled_evidence_ref
    - remaining_unknowns
  storage_access: approved_reviewers_only
  retention_ref: APPROVED_ACCESS_REVIEW_EVIDENCE_SCHEDULE
  no_raw_business_payload: true

change_triggers:
  - joiner_mover_leaver
  - new_high_risk_dataset_or_label
  - new_public_link_or_external_guest
  - new_oauth_consent_or_service_key
  - role_trust_or_resource_policy_change
  - new_backup_or_export_copy
  - incident_or_anomalous_download
  - contract_or_purpose_expiry
  - retention_or_hold_change
~~~

### 29.1. Policy Files Are Not Live Controls

Setting `revoke_external_share=true` in YAML never disables a link—build connectors executing scoped updates, target readbacks, and timeout/error handling.

### 29.2. Never Fabricate Retention Rules

Point evidence, backup, and source retention refs to approved schedules rather than inventing arbitrary day counts from examples.

### 29.3. Never Break Recovery with Blind Auto-Revocation

Unused backup roles often safeguard DR. Balance Availability during risk reviews rather than deleting final emergency paths without verified replacements.

## 30. JSON: Standardized Access Review Record

Example modeling a group-inherited entitlement and scoped revocation using opaque placeholder IDs:

~~~json
{
  "campaignRef": "CLOUD-REVIEW-DEMO-2048",
  "reviewItemRef": "ITEM-OPAQUE-991",
  "principal": {
    "principalRef": "PRINCIPAL-OPAQUE-12",
    "principalType": "HUMAN_USER",
    "identityStatus": "ACTIVE",
    "sponsorRef": "MANAGER-OPAQUE"
  },
  "access": {
    "resourceRef": "BUCKET-CONTACT-EXPORTS",
    "datasetRef": "APPROVED-CONTACT-EXPORT-DATASET",
    "actionRefs": ["READ_OBJECT", "EXPORT_OBJECT"],
    "grantPaths": ["NESTED_GROUP-OPAQUE", "DIRECT_SHARE-OPAQUE"],
    "effectiveContextRef": "EVALUATED-CONTEXT-V3",
    "verifiedAt": "2026-11-30T08:00:00Z",
    "coverageState": "PARTIAL_DIRECT_AND_GROUP_PATHS"
  },
  "governance": {
    "classification": "CONFIDENTIAL",
    "purposeRef": "ACTIVE_SUPPORT_CASES_ONLY",
    "fieldProfileRef": "MASKED_CONTACT_VIEW",
    "ownerRef": "DATA-OWNER-OPAQUE",
    "policyVersion": "ACCESS-POLICY-V4"
  },
  "review": {
    "decision": "REVOKE_RAW_EXPORT",
    "reviewerRef": "INDEPENDENT-REVIEWER-OPAQUE",
    "decisionRef": "DECISION-OPAQUE-202",
    "justificationCategory": "NOT_REQUIRED_FOR_CURRENT_ROLE",
    "validUntil": null
  },
  "remediation": {
    "changeRef": "CHANGE-OPAQUE-301",
    "state": "PENDING_VERIFICATION",
    "actualProviderStatus": "PARTIAL",
    "remainingPaths": ["DIRECT_SHARE-OPAQUE"],
    "evidenceRef": "CONTROLLED-EVIDENCE-OPAQUE"
  }
}
~~~

### 30.1. Omit Tokens and Raw Filenames

Store safe references, labels, and decisions. Whenever raw object keys embed phone numbers, substitute controlled mappings instead of exposing them in reviewer reports.

### 30.2. PARTIAL Is Not DENIED

Removing group access while direct shares survive stays partial—never mark `RevokedVerified` until re-checking all known paths and logging `Unknown` for coverage gaps.

### 30.3. Trustworthy Reviewer Identities

Ignore any `reviewerRef` supplied in client JSON; derive reviewer identity and decision timestamps strictly from the authenticated approval engine.

## 31. SQL: Illustrative Schema for Inventory and Entitlements

PostgreSQL-style DDL modeling core structures; production requires indexes, composite tenant keys, RLS, constraints, transactions, audit retention, and resource-level checks.

~~~sql
CREATE TABLE review_principals (
    principal_ref        TEXT PRIMARY KEY,
    tenant_ref           TEXT NOT NULL,
    principal_type       TEXT NOT NULL,
    sponsor_ref          TEXT,
    owner_ref            TEXT,
    lifecycle_state      TEXT NOT NULL,
    last_verified_at     TIMESTAMPTZ NOT NULL
);

CREATE TABLE review_resources (
    resource_ref         TEXT PRIMARY KEY,
    tenant_ref           TEXT NOT NULL,
    dataset_ref          TEXT,
    resource_type        TEXT NOT NULL,
    classification_ref   TEXT NOT NULL,
    owner_ref            TEXT NOT NULL,
    approved_purpose_ref TEXT NOT NULL,
    access_policy_ref    TEXT NOT NULL,
    retention_rule_ref   TEXT,
    review_risk_tier     TEXT NOT NULL
);

CREATE TABLE principal_group_membership (
    tenant_ref           TEXT NOT NULL,
    member_ref           TEXT NOT NULL,
    group_ref            TEXT NOT NULL,
    observed_at          TIMESTAMPTZ NOT NULL,
    coverage_ref         TEXT NOT NULL,
    PRIMARY KEY (tenant_ref, member_ref, group_ref)
);

CREATE TABLE review_grants (
    grant_ref            TEXT PRIMARY KEY,
    tenant_ref           TEXT NOT NULL,
    grantee_ref          TEXT NOT NULL,
    resource_ref         TEXT NOT NULL,
    permission_ref       TEXT NOT NULL,
    grant_source         TEXT NOT NULL,
    grant_state          TEXT NOT NULL,
    observed_at          TIMESTAMPTZ NOT NULL,
    evidence_ref         TEXT
);

CREATE TABLE review_decisions (
    decision_ref         TEXT PRIMARY KEY,
    campaign_ref         TEXT NOT NULL,
    tenant_ref           TEXT NOT NULL,
    grant_ref            TEXT NOT NULL,
    reviewer_ref         TEXT NOT NULL,
    decision_type        TEXT NOT NULL,
    justification_ref    TEXT,
    decided_at           TIMESTAMPTZ NOT NULL,
    valid_until          TIMESTAMPTZ
);

CREATE TABLE review_remediations (
    remediation_ref      TEXT PRIMARY KEY,
    decision_ref         TEXT NOT NULL,
    tenant_ref           TEXT NOT NULL,
    requested_action     TEXT NOT NULL,
    provider_operation_ref TEXT,
    actual_state         TEXT NOT NULL,
    verified_at          TIMESTAMPTZ,
    evidence_ref         TEXT
);
~~~

### 31.1. A Grant Inventory Is Not a Complete Evaluator

Conditions, sessions, explicit denies, trusts, and permission boundaries require dedicated evaluation logic—never declare effective cloud permissions from `review_grants` rows alone.

### 31.2. Cross-Tenant Consistency

Detect and block `grant_ref` in Tenant A pointing to `resource_ref` in Tenant B outside approved cross-account trusts using tenant-scoped FKs, constraints, RLS, and authorization.

### 31.3. Keep Raw Identities and PII Out

Store opaque refs instead of emails/phones, keeping identity maps in protected IdPs/vaults; because `principalRef` stays linkable, still enforce retention and access controls.

## 32. SQL: Tracing Nested Group Entitlement Paths

PostgreSQL recursive CTE finding direct and indirect group grants for a principal. **This traverses membership graphs only—it does not compute full effective IAM.**

~~~sql
WITH RECURSIVE membership_paths AS (
    SELECT
        m.tenant_ref,
        m.member_ref,
        m.group_ref,
        ARRAY[m.member_ref, m.group_ref]::TEXT[] AS path,
        1 AS depth
    FROM principal_group_membership m
    WHERE m.tenant_ref = :verified_tenant_ref
      AND m.member_ref = :approved_principal_ref

    UNION ALL

    SELECT
        m.tenant_ref,
        mp.member_ref,
        m.group_ref,
        mp.path || m.group_ref,
        mp.depth + 1
    FROM membership_paths mp
    JOIN principal_group_membership m
      ON m.tenant_ref = mp.tenant_ref
     AND m.member_ref = mp.group_ref
    WHERE mp.depth < :approved_max_depth
      AND NOT m.group_ref = ANY(mp.path)
)
SELECT DISTINCT
    mp.group_ref,
    g.resource_ref,
    g.permission_ref,
    g.grant_ref
FROM membership_paths mp
JOIN review_grants g
  ON g.tenant_ref = mp.tenant_ref
 AND g.grantee_ref = mp.group_ref
WHERE g.grant_state = 'OBSERVED_ACTIVE';
~~~

### 32.1. Direct Grants Still Need Unioning

Union/reconcile direct principal grants, share links, OAuth grants, role trusts, and resource policies separately; `permission_ref` alone omits denies and conditions.

### 32.2. Report Incomplete Graphs Explicitly

Missing API pages, lagging dynamic groups, or unreadable foreign groups require reporting partial coverage—empty query results never prove zero memberships.

### 32.3. Cycles and Depth Budgets

Cycle guards halt infinite recursion while `maxDepth` bounds traversal—if queries hit `maxDepth`, report `Unknown/DepthLimit` rather than clean.

### 32.4. Queries Do Not Bypass Authorization

Only authorized services/reviewers within the verified tenant may execute queries—never let callers swap `verified_tenant_ref` freely, since principal/role metadata is itself sensitive.

## 33. SQL: Comparing Expected Entitlements vs. Observed Grants

Assumes `expected_entitlements` holds policy-resolved baselines rather than unapproved hand-typed overrides.

~~~sql
SELECT
    g.grant_ref,
    g.grantee_ref,
    g.resource_ref,
    g.permission_ref,
    r.classification_ref,
    r.owner_ref,
    CASE
      WHEN x.approval_ref IS NULL THEN 'UNAPPROVED_GRANT_CANDIDATE'
      WHEN x.valid_until IS NOT NULL
           AND x.valid_until <= :trusted_now THEN 'EXPIRED_APPROVAL'
      ELSE 'NEEDS_EFFECTIVE_POLICY_EVALUATION'
    END AS initial_finding
FROM review_grants g
JOIN review_resources r
  ON r.resource_ref = g.resource_ref
 AND r.tenant_ref = g.tenant_ref
LEFT JOIN expected_entitlements x
  ON x.tenant_ref = g.tenant_ref
 AND x.grantee_ref = g.grantee_ref
 AND x.resource_ref = g.resource_ref
 AND x.permission_ref = g.permission_ref
WHERE g.tenant_ref = :verified_tenant_ref
  AND g.grant_state = 'OBSERVED_ACTIVE';
~~~

### 33.1. Discrepancies Are Review Candidates, Not Auto-Revocations

An observed grant might reflect valid delegated trust elsewhere or an unsynced baseline. Validate with owners, effective evaluators, and live policies prior to destructive revokes.

### 33.2. Missing Expected Grants Are Not Always Errors

An approved role not yet provisioned may reflect delays or a canceled project—verify current business need before provisioning stale expectations.

### 33.3. Track Freshness and Coverage

Anchor queries in source timestamps and completeness metadata—never treat month-old grant snapshots as live state without re-checking.

### 33.4. Include Purpose and Field Scope in Baselines

`approvalRef` must capture purpose, field, row, tenant, and action scope—a generic `Reader` row never justifies reading raw contacts everywhere.

## 34. Java / Spring Boot: Data Contracts for Review Services

Educational domain models, not a full library or production service. Obtain `VerifiedReviewer` strictly from trusted auth layers.

~~~java
import java.time.Instant;
import java.util.List;

public record VerifiedReviewer(
    String principalRef,
    String tenantRef,
    String reviewerRoleRef
) {}

public record AccessReviewItem(
    String itemRef,
    String campaignRef,
    String principalRef,
    String entitlementRef,
    String resourceRef,
    String actionRef,
    String dataClassificationRef,
    String purposeRef,
    String evidenceRef,
    String coverageState
) {}

public enum AccessReviewDecisionType {
    KEEP_SCOPED,
    REDUCE,
    REVOKE,
    EXCEPTION_REQUESTED,
    NEEDS_OWNER_REVIEW
}

public record AccessReviewDecision(
    String itemRef,
    AccessReviewDecisionType type,
    String justificationRef,
    Instant validUntil
) {}

public enum RemediationState {
    REQUESTED,
    PROVIDER_ACCEPTED,
    VERIFICATION_PENDING,
    REVOKED_VERIFIED,
    PARTIAL,
    BLOCKED_BY_POLICY,
    FAILED,
    UNKNOWN_COVERAGE
}

public record RemediationOutcome(
    String itemRef,
    RemediationState state,
    List<String> outstandingPathRefs,
    String evidenceRef,
    Instant evaluatedAt
) {}
~~~

### 34.1. Exclude Raw Tokens, SQL, and Phones

Keep all ref attributes opaque/sanitized behind ACLs, resolving `dataClassificationRef` and `purposeRef` from trusted catalogs rather than client-chosen labels.

### 34.2. Separate Decisions from Provider Outcomes

`REVOKE` captures approved intent while provider execution might end `PARTIAL` due to surviving direct shares or API errors—keep them distinct.

### 34.3. Explicitly Specify `validUntil` Contracts

Never assume `null` means permanent; validate against approved review cadences and ensure sensitive exceptions remain strictly time-boxed.

## 35. Java / Spring Boot: Safe Review Decision Orchestrator

Illustrative **domain orchestration**, requiring real IAM/SaaS adapters, outboxes/retries, and provider-specific semantics for production.

~~~java
import java.time.Instant;
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public final class CloudAccessReviewService {
    private final ReviewAuthorizer authorizer;
    private final AccessReviewRepository repository;
    private final AccessPolicyResolver policy;
    private final GrantRemediationGateway remediation;
    private final EffectiveAccessVerifier verifier;
    private final SafeReviewAudit audit;

    public CloudAccessReviewService(
        ReviewAuthorizer authorizer,
        AccessReviewRepository repository,
        AccessPolicyResolver policy,
        GrantRemediationGateway remediation,
        EffectiveAccessVerifier verifier,
        SafeReviewAudit audit
    ) {
        this.authorizer = authorizer;
        this.repository = repository;
        this.policy = policy;
        this.remediation = remediation;
        this.verifier = verifier;
        this.audit = audit;
    }

    public RemediationOutcome decide(
        VerifiedReviewer reviewer,
        AccessReviewDecision decision
    ) {
        AccessReviewItem item = repository.findItemWithinTenant(
            reviewer.tenantRef(), decision.itemRef()
        );
        if (item == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        authorizer.requireIndependentReviewAuthority(
            reviewer, item, decision
        );

        // Revalidate data label, source grants, owner and purpose.
        policy.requireCurrentDecisionAllowed(
            reviewer, item, decision
        );

        repository.recordDecisionIdempotently(
            reviewer, item, decision
        );

        if (decision.type() == AccessReviewDecisionType.KEEP_SCOPED) {
            return new RemediationOutcome(
                item.itemRef(),
                RemediationState.VERIFICATION_PENDING,
                List.of(),
                item.evidenceRef(),
                Instant.now()
            );
        }

        if (decision.type() == AccessReviewDecisionType.NEEDS_OWNER_REVIEW
            || decision.type()
                == AccessReviewDecisionType.EXCEPTION_REQUESTED) {
            return new RemediationOutcome(
                item.itemRef(),
                RemediationState.UNKNOWN_COVERAGE,
                List.of(),
                item.evidenceRef(),
                Instant.now()
            );
        }

        // Gateway must handle approved REVOKE/REDUCE scope,
        // not arbitrary resource deletion.
        remediation.applyApprovedScopeChange(item, decision);

        // A provider response alone does not prove effective denial.
        RemediationOutcome result =
            verifier.recheckAllKnownAccessPaths(item, decision);

        repository.recordActualOutcome(item, result);
        audit.recordMetadataOnly(
            item.itemRef(), decision.type().name(), result.state().name()
        );
        return result;
    }
}

interface ReviewAuthorizer {
    void requireIndependentReviewAuthority(
        VerifiedReviewer reviewer,
        AccessReviewItem item,
        AccessReviewDecision decision
    );
}

interface AccessReviewRepository {
    AccessReviewItem findItemWithinTenant(String tenant, String itemRef);
    void recordDecisionIdempotently(
        VerifiedReviewer reviewer,
        AccessReviewItem item,
        AccessReviewDecision decision
    );
    void recordActualOutcome(
        AccessReviewItem item, RemediationOutcome result
    );
}

interface AccessPolicyResolver {
    void requireCurrentDecisionAllowed(
        VerifiedReviewer reviewer,
        AccessReviewItem item,
        AccessReviewDecision decision
    );
}

interface GrantRemediationGateway {
    void applyApprovedScopeChange(
        AccessReviewItem item, AccessReviewDecision decision
    );
}

interface EffectiveAccessVerifier {
    RemediationOutcome recheckAllKnownAccessPaths(
        AccessReviewItem item, AccessReviewDecision decision
    );
}

interface SafeReviewAudit {
    void recordMetadataOnly(
        String itemRef, String decisionType, String actualState
    );
}
~~~

### 35.1. Intentional Limitations of This Example

- Omits transactional outboxes/sagas for external provider APIs.
- `KEEP_SCOPED` returns `VERIFICATION_PENDING` pending live simulation and expiry checks.
- `EXCEPTION_REQUESTED` does not self-approve.
- Gateway stubs omit multi-provider grants, active sessions, and residual OAuth scopes.
- A verifier inspecting only one path cannot prove global effective denial.
- Omits optimistic locking when entitlements mutate mid-review.

### 35.2. Never Delete Business Data Inside `decide()`

This is an access workflow: `REVOKE`/`REDUCE` never translates into object deletion or backup wiping, which demand separate deletion/hold checks.

### 35.3. Never Log Whole Decision Payloads

Since `resourceRef` values can embed paths or tokens, scrub and access-control metadata-only audit events carefully.

## 36. Pseudocode: Effective-Access Review and Remediation

~~~text
function reviewCloudAccess(campaign, reviewerIdentity):
    reviewer = identity.verify(reviewerIdentity)
    scope = campaignRegistry.getApprovedScope(campaign)

    if not auth.canReview(reviewer, scope):
        return DENY

    snapshots = inventory.collect({
        identities: scope.principalTypes,
        resources: scope.resourceTypes,
        dataLabels: catalog.currentLabels(),
        providerContext: scope.providerContexts,
        includeDirectAndInherited: true,
        includeOAuthAndExternalShares: true
    })

    if snapshots.hasCoverageGaps():
        findings.recordUnknowns(snapshots.coverage)
        escalateOwners(snapshots.unresolvedConnectors)

    items = policyEngine.buildReviewItems({
        approvedPurpose: businessRegistry.currentPurpose(),
        expectedEntitlements: ownerRegistry.currentApprovedNeeds(),
        actualGrants: snapshots.grants,
        effectiveRights: providerEvaluator.evaluate(snapshots),
        potentialEscalation: privilegeGraph.expand(snapshots),
        dataLabels: catalog.currentLabels(),
        retentionAndHold: governance.currentRules()
    })

    for item in items:
        decision = workflow.obtainAuthorizedDecision(item, reviewer)

        if decision == "KEEP":
            workflow.recordTimeBoundAttestation(item)
            continue

        if decision == "REVOKE" or decision == "REDUCE":
            current = providerEvaluator.refresh(item)

            if current.changedOrUnverified():
                workflow.requireReevaluation(item)
                continue

            change = remediation.planExactGrantPaths(item, decision)
            if not policyEngine.authorizesChange(change):
                workflow.escalate(item)
                continue

            outcome = providerGateway.executeIdempotently(change)
            verification = providerEvaluator.recheckAllKnownPaths(
                item, outcome
            )
            workflow.recordActualOutcome(item, verification)
            continue

        workflow.recordPendingOrException(item, decision)

    report = evidence.aggregateWithScopeAndLimitations(campaign)
    return report
~~~

### 36.1. Guard Against Stale Reads and TOCTOU

Revalidate grant versions and active business roles immediately prior to revoking or trimming so fresh valid grants aren't accidentally removed based on stale campaign snapshots.

### 36.2. Never Infer Clean Coverage from Blind Connectors

If connectors cannot read app-local admins or nested groups, surface `unknown` limits rather than reporting "zero remaining paths."

### 36.3. Never Bypass Reviewer Authority Automatically

While policy engines may execute pre-approved rule-based provisioning/revocation, high-risk exceptions, cross-tenant grants, and self-approvals require independent human authority under SoD.

## 37. Access Evidence: "Change Accepted" Differs from Effective Denial

Separate **requested permission edits** from **verified denial across tested scopes**.

| Evidence Tier | Meaning | Not Yet Proven |
|---|---|---|
| `DECLARED` | Role matrix defines intended rights | Actual runtime entitlements |
| `GRANT_OBSERVED` | Provider lists a grant | Whether conditions/paths were evaluated |
| `SIMULATED` | Evaluator predicts allow/deny in context | All live runtime contexts match |
| `CHANGE_ACCEPTED` | API accepted remove/revoke call | Other sessions/grants ended |
| `PATHS_RECHECKED` | Re-scanned known grant paths | Zero shadow integrations |
| `NEGATIVE_TEST_VERIFIED` | Action denied in tested context | Zero alternate credentials/paths exist |
| `SESSION_REVOKE_CONFIRMED` | Provider confirms session revocation | Downloaded files vanished |
| `RECIPIENT_REPORTED` | Partner confirmed handling | Physical erasure of all subcopies |
| `UNKNOWN/PARTIAL` | Missing API/rights/coverage | Zero unauthorized access |

### 37.1. Scope Negative Tests Precisely

HTTP 403 for User U reading Object O from IP A never proves U lacks access via an alternate key, app token, or share link. Log principal, action, resource, conditions, timestamp, and remaining unknowns.

### 37.2. HTTP 404 Carries Ambiguity

APIs often return 404 to hide unauthorized objects. Access-denial probes are not **deletion verification**—never assume a viewer 404 proves the object was wiped.

### 37.3. Active Tokens Outlive Role Removal

Access tokens and sessions often stay live until expiry depending on the vendor. Verify token lifetimes, revocation APIs, and caches rather than assuming instant cutoffs.

### 37.4. Minimal Evidence Records

Store `operationRef`, `principalRef`, `entitlementRef`, action, `resourceRef`, `policyVersion`, actual provider state, `verifiedAt`, `evidenceRef`, and limitations—never raw API keys or customer records.

## 38. Concurrency, Idempotency, Retries, and Regrants

### 38.1. TOCTOU

Campaign-start snapshots go stale before remediation runs. Re-read live grants, owners, retention/holds, and versions with optimistic concurrency before mutating permissions.

### 38.2. Timeouts and Idempotent Retries

Timed-out remove-role calls might succeed silently. Use idempotency keys and check live state before retrying rather than widening deletion scopes blindly.

### 38.3. SCIM and Provider Propagation Lag

Group syncs, sessions, and app-local roles converge asynchronously. Mark `Pending`, track SLAs, and verify convergence rather than closing on `Accepted`.

### 38.4. IaC and Automation Regrants

Manual console revocations get overwritten on the next Terraform or directory sync run. Fix the **desired source of truth** and monitor config drift.

### 38.5. Concurrent Sharing

While revoking one direct share, users can mint new links. Re-enumerate known paths post-remediation, trigger alerts, and enforce sharing defaults at the source.

### 38.6. Never Roll Back Mistakes by Over-Granting

If a bad revocation causes an outage, recover via scoped JIT emergency processes, change tickets, and audits—never by handing out permanent global admin.

## 39. Continuous Access Reviews and Change Triggers

Periodic campaigns never catch mid-quarter risk spikes occurring the moment a grant is issued.

| Trigger | What to Inspect |
|---|---|
| New privileged assignment | Role scope, approval, JIT/expiry |
| Public file/link created | Classification, exposure, containment |
| New OAuth integration | Scopes, consent, recipient |
| New API/service credential | Owner, audience, lifetime |
| Employee mover/leaver | Prior grants, sessions, direct shares |
| SaaS-local account created | SSO bypass and local roles |
| Data label upgraded | Access, field, and export policies |
| New backup/export copy | Historical exposure and recipient rights |
| Role definition or trust edited | Indirect privilege escalation |
| New AI/RAG integration | Corpus, retrieval ACLs, vendor scope |
| External contract expired | Guests, federation, offboarding |
| Retention/hold updated | Delete and override rights |
| Anomalous downloads/exfiltration | Incident response and evidence |
| Connector outage | Track `unknown` coverage |

### 39.1. Prevention vs. Detection

Alerts spot public grants **after creation**. High-risk assets also need preventive provisioning guardrails, least-privilege defaults, and approval gates.

### 39.2. Measure Inventory Freshness

Week-old inventories prove nothing today. Record `scanAt`, `lastHealthyAt`, `policyVersion`, incomplete sources, and `nextReviewAt`.

## 40. Metrics and Outcome Reporting

| KPI | Measures |
|---|---|
| `% resources with owner and data label` | Data inventory completeness |
| `% human identities reviewed` | Human coverage |
| `% service identities with owner/purpose` | Machine governance |
| `% privileged rights attested` | High-risk certification |
| `% entitlement paths fully observed` | Evidence coverage |
| `Count of public/external Restricted shares` | Active exposure |
| `Count of orphan/dormant principal grants` | JML hygiene |
| `Count of overdue API keys/tokens` | Credential exposure |
| `Count of overdue review decisions` | Review backlog |
| `Count of REVOKE decisions awaiting verification` | Remediation gap |
| `Count of direct grants surviving group removal` | Effective-access residual |
| `Count of expired exceptions still active` | Privilege creep |
| `Count of grants re-created by IaC` | Configuration drift |
| `Count of unknown SaaS connectors` | Visibility blind spots |
| `Count of cross-tenant test failures` | Isolation health |
| `Time from finding to verified outcome` | End-to-end remediation speed |
| `Audit completeness and negative test coverage` | Verification reliability |
| `Count of evidence items holding raw PII/tokens` | Evidence minimization |

### 40.1. Never Mistake Decision Completion for Compliance

100% decisions completed while 25% of revocations remain unexecuted leaves real risk live. Separate `DecisionCompletion`, `VerifiedRemediation`, and `UnknownCoverage`.

### 40.2. Never Drop Unknowns from Denominators

If a SaaS app hides file shares or returns HTTP 403, surface uncovered counts explicitly—"no bugs in visible grants" differs from "zero bugs."

### 40.3. Protect Review Dashboards Too

Resource names, service accounts, partners, and key metadata reveal topology—use risk buckets and role-scoped drilldowns rather than publishing raw identifiers widely.

## 41. Incident Runbook: Public Restricted Storage Object

### 41.1. Scenario

A scanner spots an anonymous-read grant on a contact export object. The bucket owner assumed an expired signed URL made it safe, unaware that an open bucket/resource policy still exposed it publicly.

### 41.2. Procedure

1. Identify exact object, version, `resourceRef`, and detection connector.
2. Check effective public readability under exact provider semantics.
3. Review asset owner, classification, purpose, and scope using minimal metadata.
4. Contain exposure rapidly under incident authority.
5. Preserve metadata evidence without pasting raw CSVs into tickets.
6. Inspect alternate grants, prior object versions, CDN caches, and signed links.
7. Audit access logs alongside coverage limits—never infer "zero downloads" from empty logs.
8. Verify retention/holds before deleting underlying objects.
9. Revoke/tighten policies and confirm live provider state.
10. Execute negative probes across exact principal/action/context tuples where authorized.
11. If downloads or partner copies occurred, trigger copy/deletion workflows.
12. Fix IaC/sharing defaults, sweep sibling buckets, and document limitations.

### 41.3. Honest Closure Statement

State: "Public access path blocked across verified resources and tested contexts." Never assert "no one downloaded it" or "erased from every device" without supporting evidence.

## 42. Case Study: Access Review on a Delivery Platform

### 42.1. Hypothetical Architecture

Order API (Spring Boot), PostgreSQL, object storage for labels/exports, data warehouse, Support SaaS/CRM, cloud drive, backup vault, observability backend, logistics partner, and RAG support bot.

| Asset | Illustrative Label | Need-to-Know |
|---|---|---|
| Order status | `Internal`/`Confidential` per context | Operations |
| Recipient phone/address | `Confidential` | Delivery / assigned support cases |
| Payment credentials | `Restricted` | Approved payment flows |
| Support notes | `Unknown` until classified | Case-specific support |
| BI delivery aggregates | Output-specific | Analyst dashboards |
| Backup snapshots | Inherits source sensitivity | Recovery only |
| RAG chunks/index | Source label + ACL | Approved retrieval |

### 42.2. Findings

- Former support agent moved to BI retained a direct raw-contact export grant.
- Support Viewer role sees masked UI while the export endpoint serves raw values.
- External OAuth app holds full Drive read scope.
- CI runner can restore production backups and read production secrets.
- Departed partner guest retains an active share link.
- RAG service principal retrieves chunks across tenants.
- Log dashboard Viewers read HTTP request bodies with contact PII.
- SaaS bot retains a local API key despite its employee sponsor leaving.

### 42.3. Decisions and Verification

| Finding | Decision | Verification |
|---|---|---|
| Agent direct export | Revoke | Raw export denied; alternate paths rechecked |
| Support role | Reduce | Masked view succeeds; raw API denied |
| Broad OAuth consent | Revoke/narrow | Scopes/tokens rechecked; vendor copy follow-up |
| CI role | Narrow | Assume-role and backup negative probes |
| Partner guest | Revoke | Shares, tokens, and external copies logged |
| RAG cross-tenant | Block/fix | Retrieval ACL negative tests |
| Raw telemetry | Sanitize/restrict | Synthetic canary and access probes |
| SaaS bot credential | Deactivate/rotate | App-local and API readback tests |

### 42.4. What Must Not Be Concluded

Revoking an OAuth connector never recalls files already synced by the vendor; access reviews never prove users deleted previously saved CSVs.

### 42.5. Sample Report

"Managed Cloud/SaaS grants in scope reviewed; revocations verified across tested paths per attached evidence; one vendor deletion confirmation stays pending, and one connector lacked visibility into app-local roles." Far sounder than claiming "all data is secure."

## 43. Testing Strategy

### 43.1. Unit Tests

- Role/action mappings and permission hierarchies.
- Nested group traversal, cycle guards, and depth budgets.
- Classification, purpose, field, and tenant checks.
- Decision precedence and fail-closed unknown labels.
- Exception expiries and SoD self-approval blocks.
- Effective vs. declared distinction.
- Review state transitions and idempotency.

### 43.2. Integration Tests

- SCIM provisioning/offboarding and group syncs.
- Provider role and resource policy enumeration.
- Session/token revocation and readbacks.
- OAuth consents and app-local SaaS roles.
- Storage public links and object versions.
- Combined KMS decrypt + object read paths.
- CI role trusts and impersonation.
- Audits vs. IaC source-of-truth drift.
- API timeouts, pagination, 403s, and partial scans.

### 43.3. End-to-End Tests

Provision synthetic identities and **synthetic sensitive datasets** in authorized test environments; grant access via groups, direct shares, and OAuth; run `campaign -> owner decision -> approved revoke -> provider readback -> negative/positive probes`. Keep real production phones and secrets out of CI artifacts.

### 43.4. Positive Tests

Reviews must never break legitimate recovery roles or authorized non-sensitive workflows. A blanket "deny all" stops exposure only by breaking the business—not sound least privilege.

## 44. Cloud Access Review Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Direct user grant | Reviewed against need-to-know |
| Nested group grant | Inherited path surfaced |
| Group membership cycle | No infinite loop; depth/coverage reported |
| Role definition widened | Triggers recertification |
| Dynamic membership shifts | Current scope re-evaluated |
| User leaves group; direct share stays | Not marked revoked |
| Offboarded user keeps refresh token | Revoked per provider mechanics |
| SaaS-local login exists | Inventory does not rely on SSO alone |
| Orphan service principal | Routed to owner review |
| Rarely used break-glass | Reviewed under recovery policy |
| Expired JIT elevation | Probed against live sessions/permissions |
| Actor deploys under privileged role | Escalation finding flagged |
| Public Restricted object | Immediate containment incident |
| Signed link holds remaining TTL | Bearer exposure flagged |
| Current object hidden; old version survives | Version-aware review flags it |
| KMS grant without object read | Never asserts guaranteed read access |
| Object READ without KMS decrypt | Context evaluated accurately |
| Support VIEW exports raw CSV | Field-level violation caught |
| Masked UI serves raw API | Test fails |
| DB RLS fails tenant check | Isolation test fails |
| Unreviewed backup restore role | Flagged as historical data exposure |
| AI bot RAG reads cross-tenant | Retrieval denied |
| Overbroad OAuth app | Scope/recipient review triggered |
| Expired SaaS partner guest | Offboarded + copy follow-up triggered |
| Untrusted PR CI runner assumes prod | Trust boundary fails |
| User self-approves admin grant | Blocked by SoD |
| Active hold + actor holds PURGE | Policy conflict surfaced |
| SCIM returns 200; account still active | Marked Pending/Partial |
| Grant removed; old session still reads | Remains unverified |
| Revoked role restored by IaC | Drift detected |
| Inventory connector gets 403 | Marked `Unknown coverage` |
| Truncated provider pagination | Flagged as incomplete inventory |
| Empty last-used timestamp | Never auto-revoked without owner review |
| Tenant A reviewer opens Tenant B items | Denied |
| Data owner Unknown | Escalated to assign owner |
| Link revoked post-download | Triggers separate copy workflow |
| Partner reports deleted | Never accepted as universal proof |
| Viewer API returns 404 | Never treated as physical erasure |
| Review evidence logs raw token | Privacy test fails |
| Expired exception still live | Flagged as overdue remediation |
| 100% decisions made; revokes pending | Campaign marked non-compliant |
| Negative probe covers single context only | Reports explicit scope bounds |
| Shared KMS key deleted to block reads | Availability test flags error |
| New cloud region or provider added | Change trigger launches review |

### 44.1. Balance Negative and Allow Tests

Verify unauthorized actors get denied while legitimate actors keep authorized data profiles—protecting both Confidentiality and Availability.

### 44.2. Verify Live State

HTTP 200 from a revoke endpoint does not confirm denial; removing a group may leave direct shares, tokens, sessions, or workload paths open. Probe actual paths.

### 44.3. Test Strictly with Synthetic Data

Use synthetic contacts and harmless dummy tokens—never test cross-tenant access using live secrets or real customers.

## 45. Incident Runbook: Over-Scoped OAuth Integration

A SaaS sync only needs ticket status yet holds full Drive and mailbox read scopes.

1. Verify `client/appRef`, scopes, consent record, publisher, and approved purpose.
2. Identify data classifications and actual reachable resources.
3. Inspect logs alongside coverage bounds to see what data moved.
4. Contain, revoke, or narrow consent under authorized process.
5. Revoke tokens and associated app-local credentials.
6. Review third-party recipients, retention, and copy duties.
7. Send scoped deletion requests if data left externally.
8. Recheck OAuth scopes, alternate grants, and denial probes.
9. Fix user-consent defaults, marketplace gates, and review workflows.
10. Document unknowns candidly—never claim zero access from sparse logs.

## 46. Periodic and Event-Driven Review Runbook

### 46.1. Preparation

Define in-scope accounts and SaaS apps, risk tiers, trusted data owners, employee/partner rosters, machine identities, policy versions, and connector limits.

### 46.2. Collection

Enumerate direct/inherited grants, role trusts, SaaS-local roles, OAuth scopes, file links, API key metadata, control/data planes, and copies, logging `observedAt` and API coverage.

### 46.3. Decisions

Data owners validate need-to-know, managers/sponsors validate roles/contracts, Security/Privacy review exceptions and external shares—enforcing SoD for privileged users.

### 46.4. Remediation

Execute scoped reductions/revocations via providers with idempotent retries, checking sessions, tokens, and all known paths while routing copied files to disposal workflows.

### 46.5. Post-Review Closure

Report decisions vs. verified outcomes, pending/unknown items, regrants/drift, and remediation latency, scheduling next triggers rather than closing cleanly merely because a calendar deadline passed.

## 47. Anti-Patterns

| Anti-Pattern | Flaw | Fix |
|---|---|---|
| Reviewing IdP users only | Misses OAuth, services, guests | Full principal inventory |
| Listing only direct roles | Misses nested groups and shares | Effective path resolution |
| Assuming `Reader` is always safe | Raw logs and exports stay readable | Classify by actions and data |
| Self-approval | Breaks SoD | Require independent approvers |
| Clicking Keep without purpose/expiry | Drives privilege creep | Require justification and re-reviews |
| Relying on UI masking | APIs and BI bypass UI | Run data-plane negative tests |
| Disabling SSO assumes instant logout | Active tokens and local accounts live | Enforce provider session revocation |
| Skipping backup access reviews | Exposes raw historical snapshots | Audit restore and decrypt scopes |
| Zero last-used = safe to delete | Breaks DR recovery roles | Owner and risk reviews |
| Recent last-used = valid grant | Usage may still violate purpose | Require data-owner sign-off |
| Broad default OAuth scopes | Opens unwanted recipients | Least scopes and app governance |
| Revoke Accepted = Done | Alternate paths persist | Re-verify effective paths |
| One negative probe proves everything | Omits alternate contexts | State exact probe scope |
| Scanner 403 = zero grants | Creates blind spots | Report `Unknown coverage` |
| Link expired = data erased | Copies survive | Run copy deletion workflows |
| Deleting shared KMS key to revoke | Destroys valid retained data | Review keys and access cleanly |
| Quarterly reviews without triggers | Public links linger for months | Add event-driven alerts |
| IaC overwrites manual revokes | Remediation reverts silently | Fix IaC desired state + drift alerts |
| Never testing break-glass | Outage recovery fails | Run controlled recovery drills |
| Pasting raw tokens into evidence | Spawns credential leaks | Use opaque refs |
| Raw contacts inside review dashboards | Unneeded exposure | Minimize dashboard metadata |
| Ignoring partner downloads | False closure claims | Inventory recipients and copies |
| AI connector reads whole Drive | Massive over-sharing | Enforce scoped app and RAG ACLs |
| Permanent exceptions | Standing excess rights | Time-box with independent reviews |
| 100% Approved = Compliant | Unfinished revokes linger | Track `VerifiedRemediation` separately |

## 48. Scenario Drills

### A. Mover Retains Raw Access

An agent moves to analytics yet still downloads raw CSVs via a direct share. **Hint:** inspect groups, direct shares, links, and tokens, trimming to current purpose.

### B. Long-Idle Backup Role

A DR service principal shows zero recent usage. **Hint:** confirm owner and recovery need and tighten scope rather than deleting recovery paths blindly.

### C. OAuth Sync Holds Full-Mailbox Scope

A workflow needs only ticket status. **Hint:** assess recipient, narrow scopes, app governance, and previously synced copies.

### D. Reader Without KMS Access

An actor holds blob `Reader` without `Decrypt`. **Hint:** rely on the provider's effective evaluator and state assumptions clearly rather than guessing.

### E. Expired Signed URL

The PDF remains in user Downloads and the bucket. **Hint:** link revocation differs from data disposal—route to copy lifecycles.

### F. SCIM Returns 200

The departed user signs in via a SaaS-local password. **Hint:** remediation stays `Partial`; audit local accounts and sessions directly.

### G. Masked UI vs. Raw Export API

**Hint:** separate `EXPORT` privileges, enforce field projections, tighten API auth, and add negative tests.

### H. Deploying Code Under a Privileged Role

**Hint:** flags a potential escalation path even lacking direct `READ`—audit deploy/trust boundaries.

### I. Admin Self-Approval

**Hint:** enforce SoD and independent reviewers.

### J. IaC Regrants Revoked Role

**Hint:** update provisioning source of truth and enable drift alerts.

### K. Unprivileged Inventory Connector

**Hint:** report `UNKNOWN_COVERAGE`, never clean.

### L. Offboarding a Partner Guest

**Hint:** revoke guest identities, federation, tokens, and shares, following up on prior copies under contract.

### M. Public Restricted Object

**Hint:** contain under incident rules, save safe evidence, check versions/shares/logs without guessing zero downloads.

### N. Cross-Tenant RAG Leak

**Hint:** enforce ACLs pre-retrieval alongside source labels and bot scopes.

### O. Hold vs. `PURGE` Permission

**Hint:** check active holds, require independent approval, and separate read, delete, and hold edits.

### P. Campaign Complete While Remediation Lags

**Hint:** separate decision completion metrics from verified remediation and open risks.

## 49. Cloud Access Review Checklist

### 49.1. Inventory

- [ ] Includes human, guest, admin, machine, OAuth, CI/CD, partner, and break-glass principals.
- [ ] Maps cloud/SaaS resources, data assets, labels/C-I-A, owners, and approved purposes.
- [ ] Covers object versions, backups, warehouses, logs, non-prod, AI, and external copies.
- [ ] Enumerates direct, inherited, role-trust, resource-policy, and SaaS-local paths.
- [ ] Flags `Unknown`/`Incomplete` wherever connectors or labels lack clarity.

### 49.2. Review

- [ ] Distinguishes assigned, effective, potential, and actual-used privileges.
- [ ] Audits `READ`, `EXPORT`, `SHARE`, `DECRYPT`, `RESTORE`, `DELETE`, and `ALTER_POLICY`.
- [ ] Scopes reviews by field, row, tenant, and purpose instead of bare role names.
- [ ] Binds clear authority across data owners, managers/sponsors, and reviewers.
- [ ] Enforces SoD, time-bounded approvals/exceptions, and review dates.
- [ ] Blocks auto-approvals when evidence is missing.

### 49.3. Remediation

- [ ] Revalidates live grants and owners before applying changes.
- [ ] Closes every known grant path in scope—not just a single group.
- [ ] Handles sessions, OAuth grants, and tokens per provider semantics.
- [ ] Re-evaluates effective rights and runs negative/positive tests.
- [ ] Monitors retries, partial API failures, drift, and IaC regrants.
- [ ] Protects valid recovery/break-glass paths and avoids deleting business data instead of revoking access.
- [ ] Routes downloaded files and partner copies into lifecycle/deletion workflows.

### 49.4. Evidence and Operations

- [ ] Evidence logs stay metadata-only without raw tokens, phones, or payloads.
- [ ] Review reports enforce RBAC/ABAC and independent retention.
- [ ] `Unknown`, `Pending`, `Held`, and `Exceptions` carry owners and deadlines.
- [ ] Tracks verified remediation independently of decision completion.
- [ ] Runs event triggers on public sharing, privileged grants, offboarding, vendor, and label shifts.
- [ ] Executes synthetic E2E tests without production credentials.
- [ ] Reports verified scope and residual limitations candidly.

---

**Key takeaway:** A **Cloud access review** evaluates **direct, inherited, delegated, trust-chained, OAuth, SaaS-share, and workload permissions** governing data reads, copies, exports, restores, and policy edits. Anchor reviews in **classification, purpose, tenant/field/record scope, and accountable owners**, enforced through **separation of duties, time-boxed approvals, exact-path remediation, and post-change effective-access verification**. Revoking rights **never erases** downloaded files or external third-party copies. Report strictly within evidenced boundaries, keeping **`Unknown`/`Partial`/`Pending`** transparent while keeping raw payloads out of review evidence.
