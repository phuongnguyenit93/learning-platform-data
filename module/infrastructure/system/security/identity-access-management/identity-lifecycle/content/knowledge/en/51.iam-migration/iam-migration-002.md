# Directory Migration in Identity Lifecycle Management (IAM)

> **Chapter:** IAM migration  
> **Lesson:** Directory migration  
> **Scope:** Identity lifecycle management under Joiner–Mover–Leaver (JML), connecting identity sources, directories, IdPs, SSO, SCIM, RBAC/ABAC, service accounts, and auditing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain what role a directory plays in an IAM architecture and distinguish **directory migration** from changing an identity source or changing an IdP.
2. Identify commonly overlooked dependencies: LDAP binds, nested groups, SIDs/ACLs, Kerberos, GPOs, service accounts, legacy applications, and devices.
3. Design an identity mapping table between the old and new directories without relying solely on email or username.
4. Choose a migration strategy and organize coexistence, synchronization, and controlled write handover.
5. Prove that after cutover, users still sign in properly, receive the right permissions, and are revoked on time when employment status changes.
6. Build a verifiable plan for pilot, cutover, reconciliation, recovery, and acceptance.

**Central scenario:** An enterprise needs to migrate from an old directory to a new directory. Users may keep the same email addresses, but account objects, object IDs, groups, credentials, and permissions across connected systems can change. How do you ensure each new account truly belongs to the right person without losing access control?

## 2. What is a directory and what does directory migration change?

A directory is a service that stores, looks up, and manages objects such as users, groups, computers, and service accounts, along with their attributes, memberships, and sometimes authentication credentials. LDAP is a common protocol used to access directories; Active Directory (AD), LDAP implementations, and cloud directories differ in architecture, capabilities, and limits.

| Component | Typical responsibility | Question during migration |
|---|---|---|
| **Identity source** | Confirms authoritative data such as active employment, contracts, start/end dates | Who has authority to state whether this person still belongs to the organization? |
| **Directory** | Holds accounts, groups, attributes, object relationships; may participate in authentication | Which object in the new directory corresponds to the old object? |
| **Identity Provider (IdP)** | Authenticates, enforces MFA, issues SAML/OIDC tokens, manages sessions | Do applications recognize the same principal after cutover? |
| **IAM/IGA** | Orchestrates JML, computes entitlements, handles approvals, provisioning/revocation, and reviews | Do provisioning and revocation rules still execute properly? |
| **Applications and resources** | Enforce local permissions via roles, groups, ACLs, tokens, or local accounts | Are actual permissions still accurate when groups/IDs change? |

Directory migration can mean replacing an LDAP server, upgrading/moving an AD forest, consolidating domains, switching cloud directory tenants, or moving from hybrid to cloud. Each case varies in impact. Moving servers within the same directory may preserve many object identifiers; **creating a new directory or tenant typically generates new object identifiers**, even if UPNs or emails are retained.

~~~mermaid
flowchart LR
    HR["HRIS / contractor source"] --> IAM["IAM/IGA: JML and access policies"]
    IAM --> O["Old directory"]
    IAM --> N["New directory"]
    O -. "Reconcile mappings and state" .-> N
    N --> IDP["IdP / MFA / SSO"]
    IDP --> APP["SAML/OIDC applications"]
    N --> LDAP["LDAP / Kerberos applications"]
    IAM --> SCIM["SCIM / API provisioning"]
    SCIM --> APP
    N --> AUDIT["Logs and reconciliation"]
    APP --> AUDIT
    LDAP --> AUDIT
~~~

The IdP login path, the LDAP/Kerberos access path, and the SCIM/API provisioning path must be evaluated **separately**. Successful SSO sign-in does not prove a local account was linked properly or old permissions were revoked.

## 3. Scope and invariants to preserve

A project may swap only the directory backend, or also change domains/forests, tenants, SSO issuers, and devices. Clearly bound which resources are in scope: internal users, contractors, groups, workstations, servers, applications, privileged accounts, service accounts, keys/secrets, LDAP servers, and network infrastructure.

Before implementation, agree on these **invariants**:

| Invariant | Verification |
|---|---|
| Each real subject has only one verified canonical identity | Every old/new account pair points to a canonical person ID with evidence |
| Never merge people solely by matching email, full name, or UPN | Ambiguous cases are quarantined for manual approval |
| New accounts receive only permissions with valid business justification | Compare desired entitlements with actual permissions in applications |
| Leavers do not regain access from delayed sync or rollback | Test disabling, session/token revocation, and independent accounts |
| Movers receive new permissions and lose old role permissions | Test grants, revocations, exceptions, and direct grants |
| Changes have history and traceability | Store mapping version, event source, actor, approver, timestamp, outcome |
| Two controllers never accidentally compete for write authority | Maintain an ownership matrix per attribute and phase |
| Batch or connector failures never cause mass deactivation | Enforce guardrails, pause, dry-run, and verification before bulk actions |

If any invariant fails, "migrating the full count of accounts" is insufficient for acceptance.

## 4. Assessing the current state before designing

### 4.1. Building an inventory with owners

Every directory, identity source, IdP, and application needs a technical owner, business owner, usage status, account types, authentication methods, provisioning methods, recovery SLA, audit requirements, and a plan for when the old directory is retired.

Common dependency groups:

- **User identities:** employees, contractors, guests, external identities, departed users requiring historical retention.
- **Groups:** security groups, distribution groups, dynamic groups, nested groups, roles synced to applications, and admin groups.
- **Applications:** LDAP simple bind, LDAP search, LDAPS, Kerberos/NTLM, SAML, OIDC, SCIM, proprietary APIs, local accounts.
- **Infrastructure:** DNS/domain discovery, domain controllers, replication, trusts, certificates, proxies/firewalls, system time, and cross-region availability.
- **Devices/resources:** domain-joined machines, GPOs, profiles, home folders, file shares, ACLs, printers, Wi-Fi/VPN, servers, job schedulers.
- **Non-human identities:** service accounts, apps with dedicated credentials, bots, workload identities, break-glass accounts, and PAM accounts.

Example application inventory:

| Application | Identifies user by | Grants access based on | Responsible owner |
|---|---|---|---|
| Internal portal | SAML NameID / OIDC subject | Application roles | SSO team + app owner |
| Legacy reporting service | LDAP DN / bind | Group DN or group name | Directory team + app team |
| File share | SID / ACL | Security groups | OS team + data owner |
| CRM | Local account ID, IdP link | SCIM groups and direct roles | IAM team + CRM owner |
| Integration job | Service principal / credential | API or system permissions | Service account owner |

**Practical inventory exercise:** locate every component with hard-coded references to the old directory's domain name, base DN, group DN, SID, UPN suffix, LDAP URL, or certificates. These references can cause cutover failures even when all user records are present.

### 4.2. Capturing a baseline and measuring current state

Take a controlled snapshot of objects and attributes needed for mapping; active user/group counts; JML states; memberships (including nested groups); privileged permissions; login failure counts; orphan account counts; and provision/deprovision latency. Do not include passwords, secrets, raw tokens, or unnecessary sensitive HR data in reports.

Distinguish between:

- **Desired source state:** who still has an active contract, which org unit they belong to, and what access they need.
- **Directory state:** accounts, attributes, groups, and lock status.
- **Target system state:** accounts, roles, ACLs, sessions/tokens, and application locks.

These three states may already differ before migration; record pre-existing drift so every discrepancy is not blamed on the new project.

## 5. Identity mapping: keeping the right person when object IDs change

### 5.1. Keys that look similar but are not interchangeable

| Identifier | Scope and meaning | Notes |
|---|---|---|
| **Canonical person ID** | Stable subject key in the identity registry/IAM | Should be directory-independent and never reused |
| **Object GUID / object ID** | Object key within a specific directory or tenant | Can change when recreating objects elsewhere |
| **SID** (AD) | Security identifier used in Windows access control | ACLs depend on SIDs; a new SID does not automatically inherit old permissions |
| **DN** (LDAP) | Object path in the directory tree | Changes when moving OUs/structures; usually unsuitable as a durable key |
| **UPN / username** | Sign-in name | Suffix can change; can collide after mergers or be reused |
| **Email** | Contact attribute | Insufficient evidence to automatically merge identities |
| **OIDC `issuer + sub`** | Pair identifying a subject per issuer in federation | Changing IdP/issuer can make an app treat the user as someone else |
| **SCIM `id` / `externalId`** | Service provider ID / client-managed linkage ID | Different scopes; must follow the integration contract |

In AD specifically, `objectGUID` and `objectSid` are not synonymous. An application that looks up users by email may work, while a file share still denies access because its ACL only lists the old SID. `SIDHistory` can sometimes aid compatibility in certain AD scenarios under proper trust conditions; it is a conditional option regarding security and compatibility, **not a default solution**, nor applicable to all cloud directories.

### 5.2. Evidence-backed mapping table

Suppose an employee has canonical identity `person-01234`, old account `OLDDOMAIN\\lan.n`, and new account `NEWDOMAIN\\lan.nguyen`. Maintain an explicit mapping:

~~~yaml
canonicalPersonId: person-01234
personType: employee
status: active
links:
  - directory: old-ad
    objectId: "old-object-guid-1234"   # illustrative, not a real GUID
    securityId: "old-sid-1234"          # illustrative, not a real SID
    username: "lan.n"
  - directory: new-ad
    objectId: "new-object-guid-5678"   # illustrative
    securityId: "new-sid-5678"          # illustrative
    username: "lan.nguyen"
mapping:
  evidence: "HR-confirmed-person-link"
  approvedBy: "identity-steward"
  version: 4
~~~

The sample above only illustrates the **linking table concept**; it is not a vendor schema and contains no real IDs. You may store system names, identity types, validity periods, evidence sources, and mapping versions. Do not use illustrative values as valid IDs for API calls.

Safe matching workflow:

1. Prioritize linking via canonical person ID and a verified old ID → new ID translation table from an authoritative source.
2. If mapping is missing, cross-check multiple reliable pieces of evidence, such as HR records and identifier owners; never auto-link by email alone.
3. If one account matches multiple people, or multiple accounts could belong to one person, route to **quarantine** for verification.
4. Enforce uniqueness constraints: a `(directory, objectId)` pair links to only one canonical identity at a time.
5. Record the approver, reason, before/after trail, and rules for handling rehires, contractors converting to employees, and name changes.

**Distinguishing link from merge:** linking connects verified objects belonging to the same person; merging combines two profiles previously treated as two separate subjects. Merging requires stricter controls because it can mistakenly combine access history and permissions.

## 6. Directory-specific technical dependencies

### 6.1. LDAP schema, DN, and filters

The new directory may differ in how it stores `uid`, `sAMAccountName`, `userPrincipalName`, `memberOf`, `manager`, account status, and group membership evaluation rules. `memberOf` does not always fully reflect nested groups or the logic of every directory type. Applications may search for users under a fixed `baseDN` or filter by a legacy object class.

Technical checklist for each LDAP client:

- Server address/port, DNS, endpoint discovery mechanism, and failover capability.
- Base DN, bind DN, search scope, filters, attribute mappings, paging, and query limits.
- LDAPS/StartTLS, certificate chain, hostname validation, TLS policy, and bind account permissions.
- Resolution rules for nested groups, dynamic groups, and application case sensitivity.
- Membership caching policy, TTL, and behavior when the directory is unavailable.

Never disable TLS verification or use a broadly privileged bind account just to "get the application working again."

### 6.2. AD: domains, forests, SIDs, ACLs, and devices

In an Active Directory environment, migration can also affect:

- **Trusts and authentication:** domain/forest trust relationships, Kerberos paths, DNS, and time synchronization.
- **SIDs/ACLs:** NTFS, SMB shares, object permissions, local groups on servers, and permissions of tasks running under old accounts.
- **Group Policy (GPO):** OU mappings, security filtering, logon scripts, and device security configurations.
- **Service Principal Names (SPN):** SPN ownership and service Kerberos tickets; duplicate or missing SPNs can break authentication.
- **Domain-joined devices:** machine accounts, domain trust, user profiles, and off-network sign-in capability.
- **Service identities:** Windows services, scheduled tasks, application pools, delegation, and credential configuration.

When migrating forests/domains, test ACL impact using a list of real resources. Never assume copying group names preserves access. Migrating or retaining `SIDHistory`, where supported, requires security review, trust rules, SID filtering, and a plan to remove excess privileges.

### 6.3. Cloud directories, hybrid setups, and tenants

In cloud/hybrid environments, old and new directories may coexist with **different object IDs**, alongside changes to sync sources, verified domains, devices, access policies, sign-in methods, and application links. Some SaaS resources also bind users by their own local IDs.

Do not assume keeping the same UPN automatically preserves MFA registrations, sessions, device registrations, admin roles, or application profiles. Test every capability according to the vendor's design and actual tenant state. If both on-premises and cloud directories exist, document which is the writer for each attribute and which only syncs/receives replicas.

### 6.4. Passwords, sessions, and authentication

Not all migration methods can transfer password hashes or credentials; capability depends on the source, target, and supported workflows. Prepare valid plans for resets/re-enrollment when required, MFA, emergency accounts, and Day-1 sign-in experience. If the SSO issuer/subject changes, perform verified account linking before cutover to avoid creating new application accounts.

Test sessions, refresh tokens, offline apps, VPNs, and non-SSO resources. **Disabling a user in the directory** may not terminate sessions, tokens, or direct grants in every application.

## 7. Choosing a migration strategy

| Strategy | Approach | Best fit | Control points |
|---|---|---|---|
| **Parallel / coexistence** | Old and new directories coexist during the transition window | High dependencies, need comparative observation | Authoritative source, directional sync, prevent write loops |
| **Phased / by cohort** | Migrate by department, application, or location | Medium/large scale | Group boundaries, trusts, shared resources across cohorts |
| **Application-first** | Update apps to support the new directory before moving users | Many legacy LDAP clients | User mapping and per-app fallback mechanisms |
| **Big-bang** | Switch everything at a single point in time | Small systems, low dependencies, rehearsed rollback | Large blast radius if matching or SSO fails |
| **Rebuild with link** | Create new objects, preserve mappings, migrate permissions under control | Completely new tenant/forest | Changing identifiers, ACL/SSO/account linking |

For large systems, typically follow **inventory → mapping → shadow read/dry-run → pilot → cohort rollout → reconciliation → decommission old system**. Shadow mode is for comparing states and decisions before production mutations occur; do not create two parallel grant/revoke pipelines on your own.

## 8. Designing safe ownership and coexistence

In every phase, designate one authoritative source per attribute and one responsible writer per target object.

| Data / task | Before cutover | During coexistence | After cutover |
|---|---|---|---|
| Employment status, JML | HRIS / contractor source | Still from the official source | Unchanged if the project only replaces the directory |
| Canonical person ID | Identity registry | Kept stable; verify mappings | Kept stable |
| Directory accounts/attributes | Old writer | Writer by cohort/attribute with coordination locks | New writer |
| Groups/entitlements | IAM/IGA or designated owner | Compare, translate via mapping, block conflicting writes | IAM/IGA or designated owner |
| SSO/MFA authentication | Current IdP | Routing/trust per tested design | Target architecture IdP |
| Audit and reconciliation | Collected from old system | Collected from both sides, linked via correlation ID | Collected from target with old history retained |

A common failure pattern is provisioner A updating the new directory while reverse sync B writes back old attributes, creating a loop. Define sync direction, writable attributes, event ordering, idempotency keys, and pause switches for every flow.

For JML events, enforce **logical ordering by version/effective time**, deduplicate identical event IDs, and check current state before replaying. An old mover event must never overwrite a newer leaver event. Replication delays must be factored into SLAs and testing.

### Example of safe event processing (pseudocode)

~~~text
process(event):
    validateSourceAndSignature(event)
    if alreadyProcessed(event.id): return "NO_OP"
    person = resolveVerifiedCanonicalPerson(event)
    if person is ambiguous: quarantine(event); return "REVIEW"
    if event.version < currentAcceptedVersion(person): return "STALE"
    desired = evaluatePolicies(person, event, approvedExceptions)
    if isUnexpectedBulkChange(desired): pauseForApproval(event); return "HOLD"
    applyIdempotentlyToAuthorizedTargets(desired)
    reconcileActualAgainstDesired(person)
    audit(event.id, person.id, desired, results)
~~~

This pseudocode illustrates the control flow; real systems must handle transactions/queues, concurrency, and partial failures according to their specific architecture.

## 9. End-to-end implementation process to acceptance

### Phase 1 — Discover & design

1. Scope the project; inventory accounts, groups, apps, devices, ACLs, service accounts, and owners.
2. Capture a baseline; collect identity, group, role, and application binding mappings.
3. Standardize schemas, naming, UPN suffixes, OU/group structures, and administrative delegation.
4. Assess authentication compatibility, APIs, LDAPS, trusts, certificates, and recovery.
5. Define single writers, no-go criteria, acceptable risk levels, and approving owners.

### Phase 2 — Build & map

1. Prepare the new directory, configuring HA, logging, auditing, monitoring, and least-privilege connector permissions.
2. Create/link accounts using verified mappings; quarantine ambiguous records.
3. Migrate groups under control, verifying nested memberships and privileged groups.
4. Reconfigure applications, LDAP bindings, SSO/SCIM, service identities, and trust paths per plan.
5. Test JML attributes and expected entitlements in dry-run mode before enabling active writers.

### Phase 3 — Pilot

Select a representative cohort: regular employees, users in many groups, movers, leavers, contractors, monitored admins, remote users, legacy LDAP apps, file shares, and at least one critical service account. Measure sign-ins, grant/revoke latency, and permission drift; fix pilot defects before expanding.

### Phase 4 — Cutover

1. Confirm go/no-go based on mapping coverage, unresolved errors, backup/restore readiness, communications plan, and on-call staffing.
2. Pause or redirect writers along approved boundaries; record version/snapshot checkpoints and event backlogs.
3. Shift login/bind and provisioning traffic by cohort; verify DNS, TLS, SSO, LDAP, groups, apps, and service accounts.
4. Replay JML deltas from the checkpoint with deduplication, ordering, and reconciliation; never drop newly occurring leavers.
5. Verify active permissions in target systems, especially ACLs, direct grants, PAM, and residual sessions.

### Phase 5 — Stabilize & retire

Monitor drift, sign-in failures, provisioning errors, authentication latency, and incidents by cohort. Only decommission the old directory/connectors/trusts once you confirm no valid dependencies remain, retention plans cover audit/mapping data, and unneeded admin permissions/secrets are revoked. Never delete source data immediately just because cutover succeeded.

## 10. Preserving Joiner–Mover–Leaver

Directory migration is part of the identity lifecycle, so **every provisioning action must reflect current HR state**.

| Event | Behavior to preserve | Post-cutover checks |
|---|---|---|
| **Joiner** | Verify identity; create/link one account; activate and grant roles at the valid time | No duplicate users, no premature grants, MFA enforced |
| **Mover** | Update attributes, groups, and RBAC/ABAC; revoke old roles, check SoD | No policy-violating retention of old groups/direct grants/PAM |
| **Leaver** | Disable sign-in paths; revoke tokens, app accounts, direct grants, related keys | No sign-in via old or new directory, no permissions outside SLA |
| **Rejoiner** | Re-verify, decide link vs. recreate per policy | No automatic restoration of prior groups/privileges |
| **Expired contractor** | Driven by the authoritative contractor source and contract end date | Not missed due to absence from the employee HRIS |

**Special risk:** importing groups from the old directory can accidentally re-grant permissions that current policy has already revoked. Entitlements must be computed from the current desired state, then compared against old groups/ACLs to migrate only what remains permitted. Temporary exceptions require an owner, justification, expiration date, and approver.

For **service accounts** absent from the HRIS, maintain a registry with owner, purpose, least privilege, credential usage locations, rotation schedule, and a handover plan when an individual owner leaves the organization. Never auto-delete a service account on a leaver event without assessing dependencies; nor let it become an orphan account.

## 11. Provisioning, SSO, SCIM, and non-SSO access paths

### 11.1. RBAC/ABAC and groups

RBAC grants permissions by role; ABAC uses governed attributes such as org unit, contract type, location, or resource sensitivity. When migrating directories:

- Normalize attributes before policies evaluate; for instance, org unit code `FN` in the old directory and `FINANCE` in the new one must have an approved equivalence rule.
- Map old groups → new groups based on **permission semantics**, not simple string names.
- Check nested groups, group owners, dynamic memberships, delegated admins, direct grants, and SoD policies.
- Test actual access: group membership does not mean a file share or application grants the right access if ACLs or app mappings still reference old IDs.

### 11.2. SSO and federation

OIDC applications should recognize principals by stable `iss + sub` values within the issuer's scope; for SAML, verify NameID, issuer, certificates, attributes, and how the app links users. A backend directory migration may keep the issuer unchanged if the IdP retains its configuration, but **never assume** subjects remain immutable. If changing tenants/issuers, perform verified account pre-linking and test login, logout, MFA, and session revocation.

### 11.3. SCIM and provisioning

SCIM or APIs typically create/update/deactivate users and groups in applications. Clearly verify service-provider-issued `id`, client-managed `externalId`, vendor-specific matching keys, and soft-delete policies. API retries must be idempotent; replaying an event must not create extra accounts or grant duplicate permissions.

Check for applications with **direct entitlements** not managed via SCIM. Removing a group in the directory/SCIM may not remove direct roles or API tokens in the application; reconciliation must read actual state from the application.

## 12. Reconciliation, monitoring, and guardrails

### 12.1. Logical reconciliation

Compare **desired state** (per authoritative source + policies + exceptions) with **actual state** (new directory + IdP + applications + ACLs/PAM). Do not treat the old directory as the source of truth for permissions after cutover.

| Discrepancy | Possible cause | Action |
|---|---|---|
| New user cannot link to canonical ID | New ID, missing mapping, ambiguous data | Quarantine, verify with evidence, do not auto-merge |
| User cannot sign in despite having account | TLS/bind, federation subject, MFA, policy, device | Categorize errors, test each authentication path |
| Missing file share access | ACL still holds old SID, wrong group mapping | Verify actual ACL, remediate with resource owner |
| Old permissions still exist | Direct grant, nested group, connector failed to revoke | Revoke per policy, verify at target |
| Multiple accounts created for one person | Faulty matching/SCIM retry, two writers | Pause, fix linking and idempotency rules |
| Role oscillates back and forth | Bidirectional sync without ownership | Stop competing writer, fix authority/versioning |
| Many users disabled simultaneously | Incomplete source data, bad filter, empty batch | Hold bulk action, verify with source and owner |

### 12.2. Metrics to monitor

- **Mapping coverage:** in-scope identities with verified mappings / total in-scope identities.
- **Duplicate and orphan rate:** percentage of duplicate accounts or accounts without a valid subject/owner.
- **Provisioning success/latency:** success rate and latency for create/update/disable in target systems.
- **Leaver revocation latency:** time from effective timestamp until all in-scope access paths are revoked.
- **SSO/LDAP/Kerberos authentication failure rate:** errors by application, location, cohort, and auth type.
- **Entitlement drift:** divergence between expected and actual permissions (including groups, direct grants, ACLs).
- **Service dependency errors:** job, service login, certificate, or LDAP bind failures post-cutover.
- **Replication/reconciliation lag:** delay until changes are visible and reconciled.

Alert thresholds must be grounded in actual baselines and acceptable risk, never using illustrative numbers as default SLAs. For example, a batch missing 30% of active user records should be blocked for verification rather than treating everyone as a leaver.

### 12.3. Auditing and data protection

Log event ID/correlation ID, canonical person ID, before/after object mappings, policy version, source, actor/approver, timestamp, target, outcome, retries, and exceptions. Protect mapping tables as sensitive data: enforce least privilege, encryption, retention, access controls, and avoid logging credentials/raw tokens.

## 13. Testing and acceptance criteria

| ID | Scenario | Pass criteria |
|---|---|---|
| T01 | User changes UPN/email during migration | Same canonical identity preserved; no second account created |
| T02 | Two people share a name or reused email | No automatic link/merge; routed to verification queue |
| T03 | Joiner has a future start date | Created/enabled at the exact time, granted right roles |
| T04 | Mover transfers to another department | Old roles revoked and new roles granted; SoD checked |
| T05 | Leaver occurs during cutover | All in-scope sign-in paths blocked and revoked within SLA |
| T06 | Source/LDAP export batch is incomplete | No mass disable; alert raised and held |
| T07 | Duplicate or out-of-order events | No duplicate accounts, no restoration of revoked access |
| T08 | LDAP app uses old base DN/group DN | Queries succeed under new config with correct permissions |
| T09 | File share uses old SID/ACL | Authorized users have access; unauthorized users blocked |
| T10 | Kerberos service, SPN, or scheduled task | Job/service runs with target identity and permissions |
| T11 | SSO/SCIM app has existing account | Pre-linked, no duplicate user, right role and MFA |
| T12 | Service account whose owner becomes a leaver | Replacement owner assigned, credentials managed, no unplanned outage |
| T13 | New directory/connector unavailable | Safe failure response, no erroneous bulk grant/revoke |
| T14 | Rollback after new mover/leaver events | Old events not replayed to grant wrong permissions |

Acceptance requires direct evidence: application access results, LDAP/SSO results, role/ACL reconciliation reports, JML execution logs, pilot metrics, approved exception records, and rollback test results. Never rely solely on the count of copied accounts.

## 14. Cutover, go/no-go, and rollback

### 14.1. Pre-go-live checklist

- [ ] Complete inventory with owners for directories, groups, applications, service accounts, ACLs, and in-scope devices.
- [ ] Evidence-backed mapping table; ambiguous cases resolved or quarantined.
- [ ] Authority/single-writer matrix and bulk-change limits established.
- [ ] Tested JML, SSO/MFA, LDAP/Kerberos, SCIM, groups, ACLs, VPN, and critical apps.
- [ ] Baselines, monitoring metrics, alerts, on-call rotation, and incident procedures in place.
- [ ] Rehearsed sync pause, rollback, and JML delta replay.
- [ ] Secure, independent emergency admin account plan ready if federation fails.
- [ ] Security and business owners signed off on go/no-go criteria.

### 14.2. When to stop?

Conditions that can trigger a pause or rollback per predefined thresholds: wrong-person mapping, erroneous privileged grants, widespread sign-in outage, leaver retaining access, core application unable to authenticate, sudden drift spike, or incomplete source data. Stop the specific faulty connector/writer and preserve logs as investigation evidence.

### 14.3. Rollback is not just "switching DNS back"

If new JML events occurred during the cutover window, rollback must apply **current HR state**:

1. Pause writers and isolate faulty changes; retain snapshots, backlogs, and audit logs.
2. Identify joiner/mover/leaver events since the cutover checkpoint.
3. Re-select the authoritative source/writer, resolving conflicts by version and effective time.
4. Perform controlled replay; create no duplicate accounts and restore no validly revoked access.
5. Test authentication, groups, ACLs, service accounts, and application permissions after recovery.
6. Re-enable sync only after understanding the root cause and securing owner approval.

Not every operation can be fully reversed: deleting objects, changing passwords, rotating secrets, moving tenant resources, or altering application login identities may require dedicated recovery procedures. Therefore, maintain the old system under controlled conditions during the transition window and avoid premature destructive actions.

## 15. Case study: migrating legacy AD to a new directory

Suppose an organization has 800 employees, 60 contractors, 30 applications, multiple file shares, and a legacy reporting system using LDAP. The project team chooses to migrate in three cohorts by business unit.

**Discovery:** 14 applications use SSO, 10 read LDAP/groups, and 6 have local credentials or permissions. Several file shares use ACLs referencing old SIDs; three scheduled tasks run under service accounts from the old domain. These dependencies must be addressed beyond simply creating new users.

**Mapping:** the identity registry retains canonical person IDs; new object IDs are attached to the same person after verification against HR sources and the mapping table. Profiles with matching names but missing evidence are quarantined. Security groups are migrated per current access policy rather than blindly copying all legacy memberships.

**Pilot:** the pilot group tests new hires, recent department movers, expiring contractors, VPN users, and file share users. The pilot uncovers one LDAP app searching the old OU and one file share whose ACL was not updated. The team fixes the app configuration, updates permissions with the owner, and re-reconciles.

**Cutover:** cohorts transition on schedule; write authority shifts incrementally while monitoring SSO/LDAP, groups, service accounts, and provisioning queues. A leaver occurring during the cutover window is processed from the latest HR event and disabled across all still-active access paths. Revocation evidence is saved to the audit log.

**Acceptance:** the organization closes each cohort only after both sign-in and actual permissions satisfy policy, no ambiguous mappings are auto-provisioning access, open issues have owners and SLAs, and old trusts/connectors/credentials are removed after stabilization.

**Key takeaway:** A successful migration preserves **identity continuity**, **access correctness**, and **lifecycle correctness**. Counting all 860 profiles in the new directory proves none of those three.

## 16. Common mistakes and how to avoid them

1. **Using email or UPN as the sole matching key.** Use canonical IDs, evidence-backed mappings, and quarantine mechanisms.
2. **Migrating only users and ignoring groups/ACLs.** Inventory and test actual access on file shares, applications, and PAM.
3. **Keeping two writers without clear authority.** Assign writers by attribute/cohort, verify event ordering, and prevent sync loops.
4. **Equating working SSO with all permissions being correct.** Reconcile LDAP/Kerberos, SCIM, direct grants, and sessions/tokens.
5. **Treating missing source records as leavers.** Block bulk changes on missing or anomalous inputs; verify with the authoritative source.
6. **Forgetting service accounts, SPNs, GPOs, or devices.** Include them in inventory/pilot with dedicated owners.
7. **Testing only the happy path.** Test replays, partial failures, invalid mappings, network outages, mass disables, and rollbacks.
8. **Deleting the old directory too early.** Retire only after dependencies are closed, required audit/mapping records are preserved, and recovery plans are in place.

## 17. Self-check questions

1. Why are two accounts having the same email before and after migration insufficient proof they belong to the same person?
2. Why might a new AD account in the right security group still fail to open an existing file share?
3. What must be tested for an LDAP application using a fixed group DN before switching directories?
4. When a mover changes roles right at cutover, how do you avoid restoring old permissions?
5. How do the differences among object ID, SID, LDAP DN, OIDC `iss + sub`, and SCIM `externalId` affect account linking?
6. Why should you not automatically disable all users missing from a sync batch?
7. How must a service account from an old domain be managed to prevent service disruption?
8. Does rolling back to the old directory after an employee departs require re-applying the leaver event? Why?

**Hints:** Connect back to subject invariants, scoped ID mappings, actual permissions, source authority, idempotency, and event ordering. Answer across both the authentication path **and** the grant/revoke path.

## 18. Glossary and reference materials

| Term | Meaning |
|---|---|
| **Directory / LDAP** | Object directory service / directory access protocol |
| **DN / OU** | Distinguished Name / Organizational Unit |
| **AD forest / domain** | Organizational and administrative boundaries of Active Directory |
| **SID / ACL** | Security Identifier / Access Control List |
| **Kerberos / SPN** | Ticket-based authentication mechanism / Service Principal Name |
| **IdP / SSO / MFA** | Identity Provider / Single Sign-On / Multi-Factor Authentication |
| **SCIM** | Standard protocol for managing users/groups across systems |
| **JML** | Joiner–Mover–Leaver: joining, changing roles, and leaving an organization |
| **RBAC / ABAC / SoD** | Role-Based / Attribute-Based Access Control / Separation of Duties |
| **Coexistence / cutover / rollback** | Parallel operation / official switchover / controlled recovery |
| **Reconciliation** | Comparing expected state with actual state |
| **Idempotency** | Re-running an operation without causing unintended repeated effects |

Foundational references for implementation design:

- **RFC 4510–4519:** LDAP specification family and related directory concepts.
- **RFC 7643 and RFC 7644:** SCIM core schema and protocol.
- **OpenID Connect Core 1.0:** issuer/subject and federated authentication behavior.
- **Official documentation of your directory/IdP/applications:** object identity, trusts, LDAPS, Kerberos, MFA, federation, SCIM, account linking, SIDs/ACLs, backup, and rollback; exact behavior depends on product and version.

**Final evaluation standard:** After replacing the directory, the same person must continue to be recognized accurately, sign in securely, hold only valid permissions, and be fully revoked upon role changes or departure — with sufficient evidence for auditing and recovery when needed.
