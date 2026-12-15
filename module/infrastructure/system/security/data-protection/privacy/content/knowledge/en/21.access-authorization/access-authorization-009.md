# Revoking access on role changes

> **Chapter:** Access and Authorization  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the personal data lifecycle: purpose definition, collection minimization, transparency, exercising data subject rights, sharing governance, retention, deletion, and impact assessment. This lesson focuses on **revoking or adjusting access to personal data when users, employees, partners, or services change roles, tasks, scopes, and organizational relationships**.

## Learning Objectives

After this lesson, learners can:

1. Explain why **role changes must trigger access re-evaluation**, not merely updating a job title in HR.
2. Distinguish **authentication, authorization, assigned permissions, effective permissions, access sessions, exported data access**, and data-handling duties when access ends.
3. Design **Joiner–Mover–Leaver (JML)** workflows for onboarding, team transfers, title changes, handoffs, departures, contract endings, temporary rights, and tenant moves.
4. Track permissions from **groups, roles, direct grants, attribute rules, inheritance, delegation, API tokens, service accounts, share links, and external recipients**.
5. Select **event-driven revocation, session limits, resource-side checks, IdP/SCIM sync, cache invalidation, and reconciliation** suited to real architectures.
6. Design **positive, negative, concurrent, asynchronous, and recovery tests**, especially for APIs, data warehouses, object storage, and multi-tenant personal data.
7. Record **evidence, owners, KRI/KCI, residual risks, and bounded exceptions**, protecting audit logs themselves from becoming new sensitive data stores.
8. Apply concepts in an **online learning platform case study** and build an acceptance-ready revocation checklist.

## 1. Opening scenario: transferred departments yet still reading all profiles

An online learning platform employs Minh, who previously worked in **learner support**. To handle grade-correction requests, Minh's account received:

- A role in the support tool to open tickets and view account status.
- Membership in an IAM group granting read access to learning tables.
- BI dashboard access containing learner-level data.
- A CSV export file link from an earlier case.
- Access to a partner request-handling tool.
- An SSO session on their laptop and an API token for an internal script.

Today Minh transfers to the **content team**, whose new work needs only course-level aggregates. HR updates the job label from Support to Content Editor. The main console also hides the support menu.

However, the old IAM group remains; old tokens still work; the CSV link hasn't expired; BI uses a separate permission system. Minh can still read detailed profiles even though that job purpose has ended.

**Privacy problem:** a person can authenticate cleanly yet **no longer hold a valid business reason to access personal data**. Revocation must target **effective access across all paths**, not merely relabeling job titles or hiding UI menus.

Answering "When is a role change complete?" should not rely on an HR ticket reading **CLOSED**, but on evidence that legacy permissions were removed or narrowed across in-scope systems, including sessions, derived copies, and partner coordination.

## 2. How does privacy revocation differ from disabling accounts?

**Revoking access on role change** removes, narrows, replaces, or resets permissions **no longer needed or permitted** based on current tasks, relationships, processing purposes, data subjects, and organizational scope.

Role changes do not always mean locking the account:

- Moving from support to content keeps SSO, email, and general tools active while **removing detailed learner profile access**.
- An instructor leaving Class A while continuing to teach Class B must **lose Class A access** and keep exact Class B rights.
- A contractor ending a contract must terminate access, tokens, and integrations tied to that engagement.
- A learner becoming a teaching assistant may hold **two separately vetted permission sets**, never automatically viewing every classmate's data.
- Staff on long leave or shifting work status may need temporary limits on sensitive access per internal policy.

### 2.1. Concepts that must not be conflated

| Concept | Meaning | Consequence on role change |
| --- | --- | --- |
| **Identity** | Human or technical principal recognized by systems | May stay unchanged even as roles shift |
| **Authentication** | Proof of current login/identity | Successful login does not prove job authority |
| **Authorization** | Decision whether an action on a resource is allowed now | Must reflect new role, purpose, object, and state |
| **Role** | Task group or permission bundle in org model | Reconcile nominal role against granted rights |
| **Entitlement/grant** | Direct or indirect assigned permission | Check whether old grants stay live |
| **Session/token** | Session artifact or API calling capability | May persist after group removal if not re-checked |
| **Effective access** | What the principal can actually read/edit/export | Final outcome must be verified at resources |
| **Data copy/export** | Copied, downloaded, or shared data | Revoking source access doesn't erase copies |
| **Access review** | Task-justified permission check | Must examine effective access, not just role lists |

### 2.2. Personal data principle: right person is not enough

Every access decision must consider:

1. **Actor:** who is requesting?
2. **Action:** read, edit, download, share, or approve?
3. **Resource:** which profile, file, record, report, or system?
4. **Context:** tenant, class, case, time, device, and valid status?
5. **Purpose:** does an approved business purpose match?
6. **Relationship:** is the actor still in the group, assigned the case/class, or under an active contract?

When any condition changes, **access may need immediate recalculation**, even if identity and password stay the same.

## 3. Why do permissions linger after a role changes?

Permissions reside across multiple layers that a single HR update or "remove role" click misses.

### 3.1. Sources of lingering permissions

| Source | Example leftover access | What to check |
| --- | --- | --- |
| **Directory/IdP groups** | Support-PII group remains | Actual membership and downstream sync |
| **App-local roles** | Account inside CRM/support console keeps local role | Permissions inside each app/SaaS |
| **Direct grants** | Personal database `GRANT` | Independent of removed IAM groups |
| **Role inheritance** | Content-Lead accidentally inherits Support-Admin | Inheritance chains and conflicts |
| **ABAC/ReBAC relationships** | `teacher_of_class_A` or `assigned_to_case` | Did relationships update on task shift? |
| **Service account/API key** | Personal script uses employee-held key | Owner, secret, scope, rotation plan |
| **Session/access token** | JWT holds old claims or un-expired SaaS session | How resources detect changed permissions |
| **Delegation/shared mailbox** | Delegate access, calendars, support inboxes | Still able to read user contents? |
| **Object/file links** | Signed URLs, shared folders, CSV exports | Storage ACLs and distributed copies |
| **Analytics/BI** | Stale row-level policies or dataset rights | Derived data, dashboards, downloads |
| **Vendor/third-party** | Partner accounts, SFTP, ticketing, processor consoles | Coordinate teardown and confirmation proof |
| **Backup/offline artifacts** | Local sync, backups, mobile caches | Revocable scope and residual handling |

### 3.2. Privilege accumulation

Sometimes each department transfer simply **adds new rights** without stripping old ones. Over years, a user accumulates Support, Sales, Content, and Operations access despite holding one job.

This stems from:

- Failing to separate **current-role rights** from historically granted rights.
- HR updating one system while downstream apps miss events.
- Admins adding direct grants for quick fixes and forgetting to revoke.
- Temporary permissions lacking end dates.
- Case/class/tenant relationships sitting in disconnected caches or configs.
- Contract endings going unreported to vendor-tool operators.

**Current access must be justified by current tasks**, not career history.

## 4. Joiner–Mover–Leaver (JML) model and variants

### 4.1. Three event groups

| Event | Meaning | Privacy focus |
| --- | --- | --- |
| **Joiner** | New relationship/task begins | Grant only task-needed rights; avoid broad templates |
| **Mover** | Changes team, title, scope, or task | **Revoke old access**, evaluate new access, prevent accumulation |
| **Leaver** | Relationship or task authority ends | Terminate access paths, hand off ownership, address retained data |

JML applies beyond full-time staff. Governed subjects include interns, contractors, consultants, vendor agents, instructors, TAs, school accounts, support members, and service owners.

### 4.2. Changes HR does not always capture

- Instructor switches assigned classes mid-term.
- Project admin leaves a workstream while staying employed.
- Support agent closes a sensitive case.
- Intern extends contract with a **changed permitted scope**.
- User switches from School Tenant A to Tenant B.
- Staff temporarily covers an incident shift and finishes.
- Representative loses authority or delegated scope shifts.
- API service changes purpose or owner while keeping old credentials.

This requires **authoritative event sources per relationship type**, not just HR roster exports.

### 4.3. Role transfers and departures differ

**Mover:** strips obsolete old permissions, adds new ones only when eligible; typically preserves corporate identity, email, and baseline tools.

**Leaver:** terminates access across accounts/tools tied to the ended relationship; addresses accounts, sessions, secrets, resource ownership, and proper handoffs.

**Revoking access does not mean deleting all data.** Tickets, learner records, and audit logs have separate lifecycles. When staff depart, transfer **business ownership and valid access** to successors without erasing required evidence or copying data into personal inboxes.

### 4.4. Special cases: extended leave, return, and short appointments

If an organization suspends sensitive rights during long leaves, shift changes, or relationship updates, policy must specify exact rules. **Restoring access** must re-verify current status and tasks rather than blindly re-enabling old groups.

Temporary permissions need **scope, approver, termination conditions, and automated revocation where appropriate**.

## 5. Effective access map — from Identity to data

### 5.1. Multi-system flow

~~~~mermaid
flowchart TD
    H[HR / authoritative relationship source] --> E[Role-change event / case]
    E --> W[Identity governance / workflow]
    W --> IDP[Identity Provider / Directory]
    W --> AP[App-local grants / SaaS]
    W --> DB[(Database / BI / warehouse)]
    W --> ST[(Object storage / shared files)]
    W --> V[Vendor / delegated access]
    IDP --> SSO[SSO sessions / claims]
    SSO --> API[Resource APIs / authz policy]
    AP --> API
    DB --> R[Reconciliation / effective-access tests]
    ST --> R
    V --> R
    API --> R
    R --> A[Evidence, risk status, incident escalation]
    A --> W
~~~~

Arrows represent **reference control flows**. Not every organization has every system shown, and an HR update alone never guarantees downstream apps/vendors processed the change.

### 5.2. Entitlement inventory

Reliable revocation requires an entitlement catalog tracking at least:

| Field | Meaning |
| --- | --- |
| **Principal/identity ref** | Human or technical identity with trusted mapping |
| **Identity type** | Employee, vendor, service account, learner, instructor, delegated account |
| **System/resource** | App, API, bucket, database, report, vendor console |
| **Grant source** | Group, role, direct grant, inheritance, relationship, token, delegation |
| **Entitlement/action** | Read, write, export, approve, impersonate, administer |
| **Scope** | Tenant, class, case, project, dataset, purpose |
| **Business justification** | Which active task requires the access |
| **Owner/approver** | Who may grant, maintain, or revoke |
| **Effective period** | Start and end conditions where applicable |
| **Provisioning mechanism** | IdP, SCIM, API, manual, or other mechanism |
| **Evidence/method** | Effective access reconciliation and test results |
| **Privacy classification** | Personal data category and impact if excess access lingers |

A table noting only "Minh is in Content group" misses **direct SQL grants** or personal file shares.

### 5.3. Assigned access vs effective access

A principal might:

- Be removed from Group A in IdP.
- Retain a local role in System B.
- Keep using a session holding old claims.
- Hold a previously generated file download link.
- Read tables via a service credential.

**Desired access** must be compared against **effective access**. Reconciliation does not stop when a group-update API returns 200.

### 5.4. Data copied outside source systems

Revoking access cannot **erase knowledge from a viewer's memory** or wipe every downloaded CSV. Address this via:

1. Restricting download and export rights upfront.
2. Governing files by purpose, ACLs, retention, and approved devices/channels.
3. Inspecting controlled copies during handoffs.
4. Defining return, deletion, lawful retention, or usage-restriction workflows at role end.
5. Never claiming **"all data vanished"** solely because a token was disabled.

## 6. RBAC, ABAC, ReBAC, and purpose-based policies

### 6.1. RBAC: role-based access

**Role-Based Access Control** grants rights to role groups, e.g.:

- Support-L1 views lesson sync status.
- Support-L2 opens case-scoped diagnostics.
- Content Editor views aggregate metrics.
- Teacher views classes within assigned scope.

RBAC works when roles are tightly defined and controlled. However, **Support-L2** is overbroad if every agent can read **every learner's** data.

### 6.2. ABAC and ReBAC: adding context

**Attribute-Based Access Control** evaluates tenant, department, case state, data category, time, or purpose.

**Relationship-Based Access Control** evaluates relationships: teacher assigned to class, agent assigned to ticket, active representative in that case.

Sample decision:

> Allow agent to read sync status only when **support role fits**, **ticket is actively assigned**, **learner belongs to served tenant**, **task matches approved purpose**, and **access is not revoked**.

When the agent transfers to content, role and assignment conditions shift; resources must **re-verify** at access time.

### 6.3. Purpose-scoped authorization

Permission to read course statistics does not permit using the same data for marketing segmentation. Privacy authorization weighs **business purpose**, data categories, and recipients.

| New role | Potentially fitting purpose | Access not to retain from old role |
| --- | --- | --- |
| Support → Content Editor | View aggregates to update content | Personal tickets, raw logs, support files, identifying exports |
| Class A Teacher → Class B Teacher | Manage Class B learning | Class A profiles and grades out of permitted scope |
| Analyst → Marketing | Analyze vetted campaigns | Training datasets or personal scores for old purpose |
| Vendor agent → Contract end | No remaining support task | SaaS consoles, shared folders, API tokens, VPN, support links |
| Temp admin → Regular role | Assigned routine tasks | Elevated rights, impersonation, break-glass grants |

### 6.4. Segregation of Duties (SoD)

Sometimes two permissions create a conflict if held simultaneously:

- Approving one's own access and provisioning it.
- Exporting sensitive data and self-approving external sharing.
- Editing grades and approving final results in the same workflow.

On movers, check whether the **union of old and new rights** creates an SoD conflict. Never blindly add the new role's entitlements onto the account.

## 7. Event-driven revocation workflow for role changes

### 7.1. Minimum required inputs

A valid role-change event must carry:

- Exact identity/principal, not merely display name.
- Old role/relationship, new role, authoritative source.
- Affected organization, tenant, class, case, or project scope.
- Effective timestamp per internal policy; immediate-block cases.
- Handoff tasks, temporary permissions, and exceptions to review.
- Approver/owner and change reference for reconciliation.

Never process a free-text email saying "remove Minh's access" by editing every matching name. Misidentification causes **wrongful revocation** or leaves the intended identity's access active.

### 7.2. Logical sequence

~~~~mermaid
flowchart TD
    A[Authoritative source emits change] --> B[Verify principal, scope, effective time]
    B --> C[Enumerate grants and effective access]
    C --> D[Check against new task and SoD]
    D --> E[Mark / disable old access per policy]
    E --> F[Sync IdP, SaaS, DB, BI, storage, vendors]
    F --> G[Invalidate or scope sessions/tokens/caches]
    G --> H[Test old access denied and new access works]
    H --> I{Any unconfirmed systems?}
    I -->|Yes| J[Escalate, restrict risk, retry/reconcile]
    J --> F
    I -->|No| K[Approve outcome and record evidence]
    K --> L[Monitor drift, temp grants, and review schedule]
~~~~

### 7.3. Not always "grant new first, revoke old later"

Some operations need continuity during handoffs; for sensitive access, **holding old and new roles concurrently poses high risk**. Ordering depends on:

1. Impact if old permissions linger.
2. Impact if new permissions aren't ready yet.
3. Whether data/tasks can hand off through another authorized person/team.
4. Vetted legal, security, and business conditions.
5. How tightly temporary overlap can be bounded and monitored.

A "zero downtime" request never authorizes keeping sensitive permissions indefinitely.

### 7.4. Handling concurrent changes

Someone might move Team A → B, then B → C before the first revocation finishes. Design:

- An authoritative **current desired-state source**.
- Event IDs/versions, idempotent processing, and per-principal ordering where needed.
- Prevent old events from **re-granting revoked permissions**.
- Re-check mechanisms before applying grants.
- Periodic or error-triggered access reconciliation.
- Logs distinguishing completed vs pending actions.

### 7.5. Stop criteria when sync fails

If vendor revocation fails due to an API error, never mark "JML completed". States should be:

- **REVOKE_REQUESTED:** request dispatched.
- **ACKNOWLEDGED:** system received request.
- **EFFECTIVE_REVOKED:** evidence proves access is gone per verification method.
- **PENDING/FAILED:** unconfirmed; needs owner and risk-containment steps.

In emergencies or high-risk cases, apply interim blocks at gateways, revoke credentials, or restrict resources under proper authority instead of leaving access open while waiting on a vendor.

## 8. Identity Provider, SSO, and SaaS synchronization

### 8.1. IdP is only part of the picture

Platforms often use an **Identity Provider (IdP)** for accounts, groups, and SSO. Yet SaaS App B may:

- Maintain local roles.
- Allow direct in-app permission assignments.
- Keep separate post-SSO sessions.
- Hold independent exports or API tokens.
- Lack instant revocation over the current automation link.

Removing a user from an IdP group **does not prove** they are blocked across every SaaS or downstream store.

### 8.2. SCIM and provisioning

**SCIM** is a standard protocol for managing identity lifecycles across systems, yet app support varies.

Verify:

- Which accounts and groups/roles truly sync?
- Does removing membership strip **all derived rights** in the app?
- Do app-local rights or direct grants bypass SCIM?
- On deprovisioning, are sessions/app tokens revoked?
- Are failed jobs detected, retried, and escalated?
- Does the app support disabled states and role updates, or only profile sync?
- Final check: test access or query effective permissions.

Never promise "SCIM guarantees instant revocation" without verifying connectors, apps, error flows, and session handling.

### 8.3. SSO and logout

Logging out of an IdP or blocking new logins may **leave existing app sessions alive**. Some systems support back-channel logout or centralized session control; others check only upon session expiry or resource access.

What matters is **whether actions execute after the role change**, not merely "whether they can log in again".

### 8.4. Revocation timelines

No single technical or legal deadline fits all cases globally. Policies must define **time thresholds by risk and applicable obligations**, immediate revocation for urgent blocks, and limits/compensating controls for unsupported systems.

Never invent one fixed number and claim it satisfies every role, tenant, vendor, or data category.

## 9. Tokens, sessions, and stale permission caches

### 9.1. Crucial distinctions

| Mechanism | Role-change risk | Control direction |
| --- | --- | --- |
| **Server-side session cookie** | Session caches old permissions in server state | Revoke session / re-evaluate when role version changes |
| **Self-contained JWT access token** | Unexpired token carries old roles until expiry if only signature checked | Risk-appropriate TTL, version/revocation check at resource when needed |
| **Refresh token** | Can mint new access tokens after rights change | Revoke / re-evaluate rights on refresh |
| **API key/PAT** | Loosely tied to HR roles; often long-lived | Inventory, scope, rotate/revoke, owner, usage checks |
| **Mobile/offline cache** | UI displays cached data after source access changes | Limit offline sync/storage, purge per design, disclose revocation limits |
| **Authorization cache** | PDP/PEP reuses stale allow decisions | Cache invalidation, versioning, or risk-bounded checks |
| **Signed download URL** | Link holder can download until expiry | Scope binding, TTL, revocation or gateway check |

### 9.2. JWTs lack built-in instant revocation

If resources check only JWT signature, audience, and expiry, old claims keep working until expiry. Faster event-driven revocation may require:

- Shorter access token lifetimes by risk.
- Session/version checks against an authoritative rights store.
- Revocation lists or token introspection if architecture supports.
- Resource-side permission checks before sensitive actions.
- Policy/role version bumps and cache invalidation.

**Every choice has trade-offs:** online checks demand availability and fail-safe design; ultra-short tokens add ops/UX overhead; revocation lists need lifecycles. Pick the right mix and test real behavior.

### 9.3. Enforce permissions at APIs, not just screens

If the support menu disappears post-change while `GET /students/{id}/grades` still serves the old session, **access was not revoked**.

Check:

1. Resource/API authorization.
2. DB/BI access if reachable via alternate paths.
3. Object/download endpoints and caches/CDNs.
4. Exports, background jobs, or issued files.
5. Consumers trusting claims/roles from stale JWTs.

### 9.4. Mobile and offline work

Apps may cache data for offline use; after account revocation or role shift, an offline device can still display stored copies.

Plans must distinguish:

- **Blocking new requests** to servers.
- **Syncing/wiping caches** when devices reconnect.
- **Restricting upfront** what data caches offline.
- **Inherent limits** when staff/users photographed or copied data externally.

Never claim revoking a server token instantaneously vanishes all previously downloaded data.

## 10. Revoking access at data and resource layers

### 10.1. Application layers miss alternate routes

An employee stripped of support-console access might still reach:

- Query tools into databases or data warehouses.
- BI dashboards with separate row-level security configs.
- Object storage, document management, shared folders.
- Log/APM tools or SFTP.
- Ticketing/SaaS and vendor consoles.
- CSV/XLSX exports or docs in emails/chats.
- Previously credentialed automations or integrations.

Audit **effective data access paths**, not just the main app's screen list.

### 10.2. Databases, warehouses, and BI

Access points to verify:

| Point | Example residual access | Verification |
| --- | --- | --- |
| Database | Direct `GRANT SELECT` on profile tables | Query effective grants, test read in controlled scope |
| Warehouse | Legacy `dataset-reader` role | Reconcile identity mappings and dataset grants |
| BI | Row-level personal report despite hidden console | Test row-level/object-level security |
| Notebooks/workspaces | Shared notebook holding cached data | Check workspace, dataset, and export rights |
| Scheduled reports | Recurring emails still sent to old role | Check recipient lists and schedules |
| Data exports | Previously generated file links | Check link/ACL validity and copy lifecycles |

Especially check **row/column-level access**: a role transfer may need to downgrade from **identifying records** to **aggregate metrics** rather than just removing a dashboard.

### 10.3. Object storage and shared links

Removing primary group membership does not revoke:

- Direct user-level ACLs.
- Shared folders/drives inherited via another group.
- Bearer links open to anyone with the URL while valid.
- CDN-cached previews or thumbnails.
- Copies downloaded to laptops or emailed.

Design **recipient- and resource-bound permissions**, limit distribution early, revoke ACLs, and check links on relationship shifts.

### 10.4. Permissions on user-uploaded files

Certificates, transcripts, IDs, or photos can hold sensitive data. Changing the assigned handler does not mean files lose owners or transfer automatically to everyone in a new team.

A valid handoff workflow should:

- Identify an eligible new task assignee.
- Grant access to the exact handed-off files/cases.
- Revoke access for the departing person.
- Never copy files to personal folders "for a quick handoff".
- Align audit/retention/DSAR of data with purpose, not employee account lifetimes.

## 11. Temporary access, delegation, support, and break-glass

### 11.1. Temporary access must auto-end or be verified ended

Emergency support may receive case-scoped data access for a limited window. Define:

- Requester and approver.
- Purpose, subject, tenant, data category, and action.
- Validity window or closure conditions.
- Revocation rules on ticket close, shift end, or task completion.
- Audits and post-event review.

Never assume **ticket closed = access expired** if APIs and authz systems do not enforce that link.

### 11.2. Delegated permissions

An instructor may let a TA grade one class, or an admin delegate profile-handling rights. Delegation requires:

1. Grantor holds authority and eligible delegation scope.
2. Recipient, purpose, class/case/resource explicitly named.
3. Never delegate beyond the grantor's original rights absent another basis.
4. Revocable when grantor loses their role or relationship ends.
5. Audits distinguish **actual actor** from represented person.

Never treat delegation as a permanent role.

### 11.3. Break-glass

Emergency privileges may be needed for incident recovery yet must **never become routine shortcuts**. Policies should require:

- Specific incident eligibility and purpose.
- Authorized grantors or controlled emergency mechanisms.
- Bounded permissions and expiry/termination conditions.
- Audits of actor, scope, actions, timestamps.
- Independent post-use review as appropriate.
- Revocation and post-incident access testing.

**Break-glass is no excuse to waive privacy rights or mandatory legal rules.**

### 11.4. Moving from Support to Analytics

A support agent who could impersonate learners and read detailed tickets moves to Analytics. Never let them retain impersonation **"just in case we need to inspect data"**.

Design new access using **appropriately aggregated or pseudonymized datasets**, paired with re-identification controls and purpose checks; never carry over obsolete personal support rights.

## 12. Service accounts, API tokens, and non-human identities

### 12.1. Why traditional JML falls short

An employee may create an API key for automation; when they transfer departments, the script keeps running under:

- Their personal account.
- A service account where they were the sole owner.
- Tokens stored in CI/CD or notebooks.
- Secrets inside vendor tools or schedulers.

Removing only the employee's console role leaves **technical tasks still accessing data**.

### 12.2. Non-human governance rules

- Every service account has an **organizational owner and purpose**; avoid tying solely to one individual who moved on.
- Scope rights by task, tenant/dataset, and environment; avoid system-wide keys unless necessary.
- Store credentials in proper secret managers, never in tickets or spreadsheets.
- Maintain lifecycles, rotation/revocation, and dependency tracking on owner changes.
- Role/owner changes trigger **related automation reviews**.
- Test that credential revocation does not break critical services; prepare handoffs or re-issuance under valid permissions.
- Never keep a broad legacy key "just as backup".

### 12.3. Do not equate staff departure with data ownership loss

A platform job may need to keep processing progress for learners even after its author leaves. Transfer **job and data ownership** to an accountable person/team, rotate credentials, and narrow permissions—never wipe user data or blindly kill jobs without impact checks.

## 13. Vendors, B2B customers, and multi-tenant relationships

### 13.1. External recipients

Support contractors or data processors may use:

- Internal SaaS accounts.
- Vendor-managed consoles.
- API/SFTP/VPN channels.
- Shared folders or group inboxes.
- Enterprise-customer-granted access.

When contracts or contacts change, clarify **who revokes on each side**, verification methods, and actions when direct teardown isn't possible.

### 13.2. Distinguish revoke requests from actual execution

| Status | Meaning |
| --- | --- |
| **Requested** | Revocation sent to vendor |
| **Acknowledged** | Recipient confirmed receipt |
| **Completed claimed** | Recipient claims execution |
| **Verified in agreed scope** | Agreed proof/method shows access no longer works |
| **Exception / failed** | Incomplete, unproven, or discrepancy needing action |

Never claim "all permissions revoked" merely after emailing a vendor. Apply interim blocks at **source access points** if the recipient lags sync.

### 13.3. Tenant boundaries

On multi-school platforms, users may switch organizations or gain new tenant assignments. Require:

- Removing old tenant relationships/access when tasks end.
- Adding new tenants only under corresponding org authorization.
- Checking permissions across APIs, search, BI, exports, object storage, and caches.
- Preventing Tenant A learner/instructor info from appearing in Tenant B via matching emails or guessable IDs.
- Handling cases where users **validly span multiple tenants** rather than forcing a single tenant everywhere.

### 13.4. Customer-side admins

A school admin may manage classes or users within their school, yet holds no automatic right to **view private privacy requests, sensitive support tickets, or other schools' accounts**. Evaluate every capability by relationship and purpose, never the label "admin".

## 14. Handing off work without duplicating data

### 14.1. What should be handed off

When support staff change roles, work still continues:

- List of open tickets/cases and new owner.
- Processing status, pending tasks, and business deadlines.
- Necessary runbooks or technical notes.
- Permissions granted to the **new recipient** within approved scope.
- Grants, sessions, links, and delegations revoked from the departing person.

**Never** email bulk CSVs of learner profiles to the successor's personal inbox "as a handoff backup".

### 14.2. Resource lifecycles and human access are separate

A ticket persists per purpose and retention; the departing agent's read access can end immediately. Handle each step explicitly:

1. Reassign owner/group.
2. Verify new owner holds needed access.
3. Revoke departing person's permissions, sessions, and shared files.
4. Check for dangerous gaps or unpermitted overlapping access.
5. Record evidence and reconcile system states.

### 14.3. Preserving audit trails

Revoking an employee's permissions does not mean wiping history of who accessed records previously. Audits may remain under vetted purposes, conditions, and retention schedules; they still hold employee/user personal data and require **bounded access, purpose, and duration**.

## 15. Risks of mis-revocation or failed revocation

| Event | Privacy impact | Other impact | Measures to consider |
| --- | --- | --- | --- |
| Old support rights left intact | Staff continue reading unneeded profiles | Data misuse, complaints, org risk | Revoke from source of truth, effective access tests |
| Wrongfully revoking active assignee | Disrupts rights support / data fixes | Service outage | Owner-driven handoffs, avoid display-name matching |
| Role changes while old JWT works | API reads data with stale claims | Weak session control, bypass | Token/session revocation or policy checks |
| App role removed, BI access kept | Account still reads datasets | Misleading reports | Multi-system inventory, reconciliation |
| Access revoked while export link lives | Copies keep leaking | Data propagation | Limit exports upfront, revoke links/ACLs, retention |
| Vendor fails to confirm revocation | Blind-spot lingering access | Vendor dependency | Escalation, ingress blocks, verification |
| New role granted before old removed | Privilege creep and SoD conflicts | Excess privilege beyond task | Handoff caps, specific approvals |
| Old event replays | Stripped permissions re-granted | Hard to audit | Version/state checks, idempotency, reconciliation |
| DSAR handler loses access mid-case | Rights requests stall | Missed statutory deadlines | Reassignment workflows and pending monitoring |

### 15.1. Framing risk statements from the data subject's view

A strong risk statement reads:

> "Because warehouse dataset read access was not revoked after an employee transferred teams, they can still query identifying learner data unrelated to their new role, risking unexpected use or disclosure and reducing individuals' control over their information."

Do not stop at:

> "IT process violation — high severity."

Legal, financial, and reputational impacts can supplement, yet **consequences to individuals** anchor privacy risk.

### 15.2. Residual risk is never zero

Even after revoking controllable access paths, limits remain:

- Previously downloaded copies cannot be fully recalled.
- Offline systems may lag updates.
- Vendors claim revocation without complete verification methods.
- Uninventoried copies may exist.

Decision records must state **verified scope, open items, owners, and tracking controls**—never claiming all risk is eliminated.

## 16. Designing provable revocation mechanisms

### 16.1. Desired state vs observed state

Access governance should distinguish:

- **Desired access:** permitted rights based on current relationships, tasks, purposes, and approvals.
- **Provisioned grants:** grant records applied across systems.
- **Effective access:** actions an actor can **actually** execute at resources.
- **Observed evidence:** test outcomes, permission queries, negative tests, or system/vendor confirmations.

Example:

| Layer | State post role change | Assessment |
| --- | --- | --- |
| HR / task | Content Editor | New job relationship active |
| IdP | Support group removed | Partial revocation complete |
| Support SaaS | Local role remains Agent-L2 | Incomplete |
| JWT API | Old token carries Support claim | Must test behavior at resource |
| BI | User still reads personal reports | Active privacy risk |
| Warehouse | Direct grant removed | Verify effective access |
| Shared folder | Old file link still opens | Check recipients, permissions, lifecycle |

**Never mark overall "DONE" while a major access source stays unverified.**

### 16.2. Criteria for satisfactory revocation

A revocation run may require evidence of:

1. **Valid event source** and exact principal.
2. **Permissions to revoke** computed from legacy relationship scope.
3. Revoke calls dispatched to each needed system.
4. Systems report outcomes, including errors and non-automated grants.
5. Sessions, tokens, caches, and resource rights handled per **approved method**.
6. Negative tests confirm legacy actions fail within **critical scope**.
7. Retained new-role permissions still work without overreach.
8. Related exports, delegated access, vendors, and service credentials inventoried or governed.
9. Unverifiable items carry **owners, risk levels, containment measures, and re-check dates**.

Some checks can be **automated**; others need data admins, SaaS owners, or partners confirming. Never substitute one user-delete command and assume every channel is sealed.

### 16.3. Idempotency and defending against late events

Suppose role changes travel via queue:

1. Event E-20 moves user from Support to Content.
2. Event E-21 moves them from Content to Instructor in another flow.
3. Worker receives E-21 first, then E-20 via retry.

If the worker **blindly applies roles from the stale event**, the user loses valid rights or regains revoked access.

Good design:

- Stable event IDs and versions/sequences.
- Idempotent duplicate handling.
- Reconcile against authoritative **latest desired state**.
- Never treat stale events as absolute grant commands when state moved forward.
- Re-check effective grants and alert on drift.
- Track per-connector status rather than a single global flag.

### 16.4. Fallbacks when a connector fails

If a SaaS connector times out:

| Situation | Handling to evaluate |
| --- | --- |
| **SaaS times out; revoke status unknown** | Hold UNKNOWN/PENDING, re-query rights or verify manually |
| **SaaS lacks remote session revocation** | Apply interim IdP/gateway blocks and vetted session TTLs |
| **SaaS holds direct local roles outside SCIM** | System owner revokes local role and reconciles |
| **Repeated revoke failures** | Escalate, increase monitoring, consider blocking risky path |
| **Vendor claims complete yet access still works** | Open finding/incident review by impact; never close on word alone |

For high-risk access, never just file a ticket for next week and leave access live when interim controls can block risk immediately.

## 17. Resource-side authorization: deny-by-default and permission versioning

### 17.1. Continuous verification at access points

An effective approach lets APIs/resources decide based on **live state**, not merely permission lists baked into login tokens.

Common components:

- **PEP — Policy Enforcement Point:** blocks or allows operations at APIs, gateways, or storage layers.
- **PDP — Policy Decision Point:** computes authorization from policies and context.
- **PIP — Policy Information Point:** supplies relationship, tenant, role, purpose, and version state.
- **PAP — Policy Administration Point:** manages/approves policies.

Real architectures may merge or split components; acronyms alone do not ensure controls work.

### 17.2. Access-check pseudocode

~~~~python
def may_read_learner_grade(actor, case_ref, learner_ref, lesson_ref, token):
    # Educational pseudocode, NOT production code.
    if not trusted_authenticator.valid(token):
        return False

    actor_state = identity_directory.current_state(actor.reference)
    if actor_state.disabled or actor_state.suspended_for_sensitive_access:
        return False

    case = trusted_case_store.load(case_ref)
    learner = trusted_learner_store.load(learner_ref)

    if not case.active or not case.assigned_to(actor.reference):
        return False

    if case.subject_ref != learner.reference:
        return False

    if case.tenant_ref != learner.tenant_ref:
        return False

    if not actor_state.has_current_permission("support.grade.read"):
        return False

    if not case.purpose_allowed("diagnose_grade_sync"):
        return False

    if not authorization_state.is_current(token, actor_state.version):
        return False

    return lesson_ref in case.authorized_lesson_scope
~~~~

APIs must also handle timeouts, policy-source availability, concurrency, inter-service auth, and **fail-safe** logic. Never let an auth-source outage default to allowing sensitive data.

### 17.3. Policy version is no silver bullet

Comparing token `role_version` against live state is a **viable mechanism** to catch stale sessions. Yet it works only if:

- Every relevant access path checks versions.
- Version caches update/expire tightly.
- DB/BI/storage outside APIs are also governed.
- Policy-check failures fall back safely by risk.
- Every material change actually bumps the version or state.

If one service ignores versions, users keep accessing data through that service.

### 17.4. Intentional fail closed

When requester access cannot be determined, reading/exporting sensitive data **should not default to allowed**. However, explicitly design operational impact, resilience, and authorized fallback paths when policy services fail.

Never promise **every API can reject unconditionally** without weighing essential services; incident handling needs architectural and business review, especially when user rights/benefits are impacted.

## 18. Sample policy configs and role-transition events

### 18.1. YAML: illustrative access transition policy

~~~~yaml
role_transition_policy:
  id: PRIV-ACCESS-DEMO-009
  version: draft-v1
  status: DRAFT_NOT_APPROVED
  scope:
    principal_types:
      - employee
      - contractor
      - delegated_support_user
    systems:
      - identity_provider
      - support_console
      - grade_api
      - analytics_warehouse
      - business_intelligence
      - document_storage
      - vendor_support_portal
  authoritative_sources:
    employment_relationship: approved_hr_source
    support_case_assignment: trusted_ticket_source
    classroom_assignment: approved_class_registry
  transition:
    trigger:
      - role_changed
      - team_changed
      - case_assignment_closed
      - contract_ended
      - temporary_grant_expired
    direct_grant_review: required
    inherited_role_review: required
    session_and_token_review: required
    delegated_access_review: required
    vendor_access_review: required_when_applicable
  privacy_controls:
    deny_access_without_current_purpose: true
    tenant_scope_check: required
    subject_or_case_scope_check: when_applicable
    export_and_download_review: required
    stored_copies_review: risk_based
  evidence:
    effective_access_check: required_for_high_risk_scope
    negative_tests: pending
    connector_reconciliation: pending
  exceptions:
    require_approved_scope_and_expiry: true
    cannot_waive_mandatory_legal_requirements: true
  approval:
    access_owner: pending
    privacy_owner: pending
    system_owners: pending
  release_decision: REVIEW_REQUIRED
~~~~

This is merely an **inactive template**. Pending sources, systems, and statuses must be replaced with vetted facts; never treat templates as proof real systems revoke thoroughly.

### 18.2. YAML: a role-change event

~~~~yaml
role_change_event:
  event_id: change-demo-2026-009
  source: authorized_people_operations
  principal_ref: staff-demo-042
  principal_type: employee
  previous:
    team: learner_support
    role: support_l2
    scopes:
      - tenant_demo_a
      - assigned_support_cases
  current:
    team: learning_content
    role: content_editor
    scopes:
      - aggregate_course_reports
  transition_version: 18
  effective_at: approved_effective_time_required
  approvals:
    business_owner: pending
    sensitive_access_owner: pending
  expected_revocations:
    - support_case_read
    - support_impersonation
    - direct_warehouse_reader
    - support_vendor_portal
    - signed_export_access
  expected_new_entitlements:
    - content_edit_for_assigned_courses
    - aggregated_analytics_view
  verification:
    idp_group: pending
    app_local_role: pending
    active_sessions: pending
    warehouse_direct_grant: pending
    bi_row_level_access: pending
    object_links: pending
    vendor_access: pending
  workflow_state: NOT_YET_VERIFIED
~~~~

`transition_version` tracks **change ordering**; it is not a legal version or approval stamp. Event emitters must be authenticated authoritative sources, never letting arbitrary clients emit grant/revoke events.

### 18.3. Minimal JSON audit

~~~~json
{
  "event": "access_revocation_verified",
  "principal_ref": "staff-demo-042",
  "transition_ref": "change-demo-2026-009",
  "system_ref": "support-console-demo",
  "entitlement_ref": "support.case.read",
  "scope_ref": "tenant-demo-a",
  "verification_method": "negative_api_access_test",
  "verification_result": "denied_as_expected",
  "verified_at": "2026-11-30T09:00:00+07:00"
}
~~~~

This is a summary record. **Principal ref, transition ref, and scope ref can link to employees/individuals**, so audit records still need access control, purpose, and retention limits.

## 19. Revocation orchestrator pseudocode

### 19.1. From desired state to action

~~~~python
def reconcile_role_transition(change_event):
    # Illustrative pseudocode; DO NOT use verbatim in production.
    assert_authorized_change_source(change_event)

    principal = trusted_directory.resolve(change_event.principal_ref)
    desired = role_governance.compute_current_desired_access(
        principal_ref=principal.reference,
        authoritative_version=change_event.transition_version
    )

    # Stale events must not recreate grants exceeding current state.
    if change_event.transition_version < desired.latest_version:
        return {"state": "STALE_EVENT_RECONCILE_ONLY"}

    observed = access_inventory.get_all_known_grants(principal.reference)
    changes = access_policy.diff(desired, observed)

    result = {"revocations": [], "provisions": [], "exceptions": []}

    for unwanted_grant in changes.unwanted_grants:
        state = entitlement_connector.revoke_idempotently(
            principal=principal,
            grant=unwanted_grant,
            change_ref=change_event.event_id
        )
        result["revocations"].append(state)

    # New access only after authority and conflict checks.
    for needed_grant in changes.required_grants:
        if not policy_approvals.authorized(needed_grant, change_event):
            result["exceptions"].append(
                {"grant": needed_grant.ref, "state": "PENDING_APPROVAL"}
            )
            continue
        if separation_of_duties.conflicts(needed_grant, principal):
            result["exceptions"].append(
                {"grant": needed_grant.ref, "state": "SOD_REVIEW_REQUIRED"}
            )
            continue
        result["provisions"].append(
            entitlement_connector.provision_idempotently(
                principal=principal, grant=needed_grant
            )
        )

    session_manager.apply_revocation_policy(principal, changes)
    observed_after = access_inventory.refresh_and_verify(principal.reference)

    if not access_policy.expected_scope_verified(desired, observed_after):
        risk_workflow.open_pending_verification(change_event, observed_after)
        return {"state": "PENDING_EFFECTIVE_ACCESS_VERIFICATION"}

    return {
        "state": "VERIFIED_IN_APPROVED_SCOPE",
        "evidence_ref": audit_minimized_record(change_event, observed_after)
    }
~~~~

### 19.2. What the pseudocode intentionally leaves unsolved

Production architectures must also address:

- Duplicate messages, out-of-order delivery, concurrency, and multi-system transactions.
- Inability to instantly revoke certain tokens/sessions.
- Access policies when a connector goes offline.
- Handing off job/ticket owners prior to revocation.
- Multi-region distribution, tenants, and legacy services.
- Uninventoried systems, local grants, and SaaS lacking APIs.
- Safe state tracking and recovery when grant/revoke partially fails.
- Constraining orchestrator privileges so it **does not become an unchecked super-grantor**.

A "VERIFIED" output here states only **verified within scope**, not legal compliance or absence of copied data.

## 20. Test matrix: role changes, sessions, APIs, data, and vendors

Testing must prove: **legacy permissions are denied where required, new permissions work within scope, and zero bypasses appear**.

### 20.1. Test data and synthetic identities

- **Staff A:** Support-L2 before change, Content Editor after change.
- **Staff B:** Support-L2 continuing task, unaffected by mistake.
- **Teacher T:** taught Class X before, transfers to Class Y.
- **Learner L1:** School 1 tenant, with mock ticket and transcript.
- **Learner L2:** same tenant, outside A's ticket.
- **Learner L3:** School 2 tenant, used for cross-tenant probing.
- **Vendor Agent V:** temporary access in support SaaS.
- **Service Account S:** analytics script previously owned by A.
- **JWT old/new:** illustrative tokens carrying pre/post-change claims.
- **Queue Worker:** capable of delivering stale, duplicate, or out-of-order events.
- **Object F1:** mock profile file with share link and preview.
- **BI report R:** learner-level report with separate ACL/row-level policy.

Fixtures must be cleanly prepared **pre-test**; never use real learner records or credentials without approved basis and scope.

### 20.2. Test scenarios

| ID | Scenario | Testable expectation |
| --- | --- | --- |
| REV-01 | A moves Support → Content | Support grants gone; content grants properly scoped |
| REV-02 | A keeps SSO session post-change | Cannot read support records via old session/token |
| REV-03 | A calls API directly despite hidden menu | Server API rejects legacy permission |
| REV-04 | A holds old JWT claiming Support | Resource policy blocks obsolete actions |
| REV-05 | A uses old refresh token | Cannot mint new token with lost Support rights |
| REV-06 | A holds direct database GRANT | Old grant revoked and `SELECT` fails |
| REV-07 | A retains local role in ticketing SaaS | Local role stripped; effective access verified |
| REV-08 | A opens identifying BI dashboard | Access blocked where task ended |
| REV-09 | A opens new-role aggregate report | Only approved data and features remain usable |
| REV-10 | A uses old CSV signed URL | Link/ACL handled per capability and approved policy |
| REV-11 | A accesses preview of handed-off file | File and derivatives blocked out of permission |
| REV-12 | A downloaded file to managed laptop | Copy limits/handling plan executed per defined scope |
| REV-13 | T switches Class X → Y | Cannot read Class X submissions/scores out of new scope |
| REV-14 | T reads Class Y data post-grant | Valid access works; not broken by overly broad revoke |
| REV-15 | A swaps `subject_ref` to L2 | Out-of-case resource denied |
| REV-16 | A tries reading L3 in another tenant | Tenant isolation holds across API/BI/search/files |
| REV-17 | B remains Support-L2 | Active permissions not wrongfully stripped |
| REV-18 | New rights granted before old stripped | SoD checks and limits overlap per policy |
| REV-19 | A held temp rights on closed case | Temp grant revoked on relationship end |
| REV-20 | A retained impersonation permission | Denied absent separate authority |
| REV-21 | Incident break-glass ended | Rights expired, audited, and post-reviewed |
| REV-22 | IdP group removed while app-local role stays | Drift detected and completion withheld |
| REV-23 | SCIM connector times out | State stays pending/unknown, retries/escalates, risk mitigated |
| REV-24 | Vendor reports completed while access still works | Finding opened; never falsely closed |
| REV-25 | New agent inherits A's ticket | Gains exact case access; A loses access |
| REV-26 | A logs in on offline mobile app | Distinguishes blocking server calls vs local cache |
| REV-27 | Service account script owned by A | Owner transferred, key rotated/revoked on transition |
| REV-28 | A created PAT independent of SSO | PAT inventoried, scoped, and revoked |
| REV-29 | Revoke event E-20 delivered twice | Idempotent; zero corrupted state |
| REV-30 | Event E-20 arrives after E-21 | Never revives old rights or overwrites newer state |
| REV-31 | Reconciliation finds ownerless grant | Finding opened and routed for review |
| REV-32 | A changes roles and later switches back | Never auto-restores all past rights; approved per new task |
| REV-33 | Account disabled while job runs via another key | Detects live service/credential path |
| REV-34 | Role membership changed before PDP cache invalidates | Access bounded by vetted mechanism/window |
| REV-35 | Revocation succeeds while audit logs full user profile | Test catches excess-PII evidence flaw |
| REV-36 | A still receives scheduled email reports | Recipient list and job updated |
| REV-37 | API access revoked while export endpoint still serves | Test catches export-path bypass |
| REV-38 | Vendor user contract ends | SaaS consoles, shared links, tokens, delegations checked |
| REV-39 | Role changes mid-running bulk export | Blocks new commands; handles/bounds running job |
| REV-40 | DSAR agent loses access | Case reassigned; workflow duties and viewer limits preserved |
| REV-41 | School A admin validly holds admin in Tenant B | Strips only ended relationship; preserves approved B relation |
| REV-42 | Ex-staff knows file ID after losing access | Returns no file, sensitive metadata, or resource existence |

**This matrix is illustrative**, not mandatory everywhere. Tailor to your architecture, prioritizing sensitive data, broad rights, and multi-tenant/external-recipient systems.

### 20.3. Evidence cannot be just HTTP 200

For a revoke API:

1. Pre-change, fixtures must hold a **real grant** and pass positive access tests.
2. Execute a valid role change.
3. Verify updates at authoritative permission stores and connectors.
4. Probe **legacy API/BI/storage paths** using sessions, tokens, and relevant tools.
5. Test newly allowed permissions and an unaffected peer user.
6. Record version, systems, environment, synthetic data, methods, and limitations.

A revoke call returning success does not prove **effective access** ended. Conversely, a test failing because the sandbox lacked fixture data does not prove revocation worked either.

## 21. BDD/Gherkin: scenarios for legacy and new permissions

### 21.1. Support to Content transfer

~~~~gherkin
Feature: Revoking access when staff transfer tasks

  Scenario: Support profile read access ends after role change
    Given employee A is Support-L2 in tenant T1
    And A is permitted to read the status of a test ticket
    And A holds an active session created before the change
    When the authoritative source records A moving to Content Editor
    And revocation steps execute and verify across in-scope systems
    Then A cannot read ticket details using the old session
    And A cannot read tickets via direct API calls
    And A views only content reports permitted for the new role
    And the change record documents verified outcomes and unverified gaps
~~~~

### 21.2. Instructor class transfer

~~~~gherkin
Feature: Classroom-relationship access

  Scenario: Instructor transfers classes
    Given instructor T teaches class X and can view class X grades
    And the system has class Y in the same tenant
    When the authoritative class registry moves T to class Y
    Then T cannot read class X grades beyond any separately justified rights
    And T reads needed class Y data once approved
    And APIs, reports, and class files are tested under the same scope
~~~~

### 21.3. Unconfirmed connector

~~~~gherkin
Feature: Cross-system permission reconciliation

  Scenario: Recipient revocation times out
    Given vendor account V can read mock support records
    And the contract relationship ended per approved source
    When the workflow sends a revocation request and the vendor times out
    Then the workflow does not mark VERIFIED
    And a pending or failed status remains assigned to an owner
    And risk-containment measures are evaluated under proper authority
    And status updates only upon accepted reconciliation results
~~~~

### 21.4. Stale event does not re-grant access

~~~~gherkin
Feature: Defending against late role events

  Scenario: Old event does not recreate stripped permissions
    Given principal A completed transition to a new role at version 21
    And the old role granted read access to personal learner datasets
    When the worker receives retried event version 20
    Then the orchestrator does not re-grant data permissions from version 20
    And the current desired state source is honored
    And reconciliation catches any effective discrepancy
~~~~

BDD describes only **expected behavior**. Build real test harnesses, fixtures, permissions, connectors, and rollout criteria; never treat Gherkin text itself as proof data is protected.

## 22. Case study: staff transfer on an online learning platform

### 22.1. Context

An LMS consists of:

1. IdP/SSO managing employees.
2. Support console handling learner tickets.
3. APIs managing classes, grades, and certificates.
4. Event broker, caches, and warehouse.
5. BI dashboards for support, content, and marketing.
6. Object storage holding learner uploads.
7. Support vendor sending emails and running partial customer care.

Employee A, Support-L2 in School 1 tenant, transfers to the content team. Previously A held:

- `Support-L2` group in IdP.
- `Support-Agent` role in SaaS.
- Direct `SELECT` grant on diagnostics tables.
- Impersonation rights for specific troubleshooting.
- Detailed learner-level BI datasets.
- Links to old CSV exports and shared folders.
- An API key for a scheduled ticket-status script.

A's new role needs only **aggregated** lesson completion figures and content editing for assigned courses.

### 22.2. Initial review findings

| Check point | State post HR update | Issue |
| --- | --- | --- |
| IdP group | Support-L2 removed | Good at one layer, insufficient |
| Support SaaS | Local agent role remains | Incomplete revocation |
| API | Old JWT still reads learner grades | Lacks live permission state checks |
| Warehouse | Direct grant persists | Out-of-task source access |
| BI | Dashboard hidden yet export endpoint downloads | UI doesn't reflect resource permissions |
| Shared folder | Old CSV link still opens | Residual copies and share links |
| Script API key | Still runs on schedule | Ungoverned non-human access |

Assessment cannot declare "revocation complete" even though HR and IdP show green.

### 22.3. Key risks

**R-01 — Continued personal profile reads:** lingering local roles and tokens let A read learner info unrelated to the new job.

**R-02 — Derived data access:** BI/exports continue exposing identifying records when only aggregates are needed.

**R-03 — Uncontrolled copies:** open CSV links and shared folders increase redistribution or over-retention risks.

**R-04 — Ownerless service credentials:** scripts continue querying support data without a defined task.

**R-05 — Misleading status:** HR shows completed while effective access elsewhere stays unverified.

### 22.4. Owner-assigned remediation plan

| Action | Suggested owner | Measure | Acceptance criteria |
| --- | --- | --- | --- |
| **A-01** | IAM + Support SaaS owner | Remove groups, local roles, audit direct grants | Effective access tests on console/API |
| **A-02** | API + Security | Check live roles/assignments, session/token revocation | Old-token and direct API negative tests |
| **A-03** | Data/BI owner | Revoke old dataset reader, grant fitting aggregate reports | Row/column scope and export tests |
| **A-04** | Storage owner | Review links, folders, object ACLs, and exports | Download and preview tests from moved actor |
| **A-05** | Platform owner | Reassign script, rotate/revoke key, narrow rights | Script has new owner; old key blocked |
| **A-06** | Support operations | Hand off open tickets to eligible staff | Zero disruption to learner rights cases |
| **A-07** | Governance/Privacy | Log residual risks, evidence, cross-tenant checks, notice/rights links | Scoped decision record noting open items |

### 22.5. Another scenario: instructor transfers schools

Instructor T previously taught in School 1 tenant and now transfers to School 2. If the system identifies users by email and grants rights via a global "Teacher" group, T may still see School 1 work/grades.

The design needs **current tenant/class relationships** from authoritative sources plus checks in APIs, search, BI, and object storage. Cases where T validly accesses **two schools simultaneously for a period** must be evaluated with evidence; never blindly strip a valid relation or retain old ones forever.

### 22.6. Release posture

In the hypothetical scenario, while old JWTs still read grades and BI/exports expose profiles:

- **Never declare the mover workflow complete**.
- **Restrict risky access paths** under proper authority, fix leftover permissions, and investigate past exports where warranted.
- Never expand support/BI tools to new tenants atop unverified revocation mechanics.
- Once tests pass and residual risks are evaluated, approve appropriate operational scope.

Restricting operations must weigh service impact and learner obligations. Do not shut down the **entire LMS** over a support-tool bug, yet never let risky flows run unchecked merely to hit project dates.

### 22.7. Ongoing hygiene to maintain

After remediation finishes, the program should maintain:

- Effective access reconciliation after every major mover/leaver.
- Alerts for ownerless groups or direct grants lacking task links.
- Periodic tests of sessions/tokens, row-level access, and vendor rights.
- Tracking temporary and delegated permissions.
- Re-evaluation when HR, IdP, connectors, policy engines, or tenant structures change.
- Ensuring open tickets and rights requests never slip when agents change roles.

## 23. KRI, KCI, and KPI metrics for access revocation

### 23.1. Distinguishing metrics

| Type | Question | Example |
| --- | --- | --- |
| **KRI — Key Risk Indicator** | Signals of existing or rising access risk? | Count of role-changed principals still reading old resources |
| **KCI — Key Control Indicator** | Are revocation/reconciliation controls working? | % of critical systems passing effective-access verification |
| **KPI — Key Performance Indicator** | How efficiently does the workflow run? | Median lag from effective change to verified completion |

Low turnaround KPIs alone never prove quality. For instance, **100% of JML tickets closed within minutes** without BI or vendor checks often signals premature closure.

### 23.2. Suggested scorecard

| Metric | Calculation/source | Owner | Limitation |
| --- | --- | --- | --- |
| **Orphaned entitlements** | Grants lacking valid justification/owner in inventory | IAM + Data owners | Depends on inventory system completeness |
| **Effective access after mover** | Sampled cases still accessing legacy resources | Security/QA | Samples may miss rare paths |
| **Unverified revocations** | Pending/unknown revoke actions exceeding internal threshold | Workflow owner | Timeouts don't confirm whether access remains |
| **Stale sessions/tokens** | Old sessions/tokens still executing disallowed actions | Identity + API owners | Cannot track already-downloaded files |
| **Dormant high-risk grants** | Sensitive rights lacking identified active need | System owner | Low usage alone doesn't prove zero need |
| **System reconciliation coverage** | Critical systems actually reconciled / total in-scope systems | IAM/Governance | Needs accurate denominator and freshness |
| **Negative test coverage** | Key paths with old-role-denied tests / total in-scope paths | QA/Security | Passing in sandbox doesn't guarantee prod parity |
| **Temporary grant expiry checks** | Temp rights verified expired / total due temp rights | Access governance | Must cover direct grants and off-IdP delegations |
| **Vendor confirmation lag** | Vendor revokes pending past agreed SLA | Vendor owner | Mere "ack" doesn't prove effective revocation |
| **Repeated grant drift** | Recurring old rights reappearing after closing findings | Governance | May reflect stale events or flawed provisioning rules |
| **Role-change workflow lead time** | Elapsed time from effective event to verified completion | IAM Operations | Measures speed, not control soundness |
| **Overbroad exports** | Export files retaining improper ACLs post-change | Data/Storage owner | Covers only files within managed boundaries |

### 23.3. Denominators, interpretation, and thresholds

An organization might report "99% permissions revoked", yet that ratio misleads if:

- It counts 100 IdP groups while ignoring 40 local/BI/vendor grants.
- Samples contain mostly low-risk rights, skipping sensitive profile reads.
- It counts successful revoke API calls instead of verified loss of access.
- It omits pending errors or unverifiable connectors.
- Policies evolved while metrics still measure against an older version.

Every metric needs a **definition, source, sampling method, denominator, cadence, action threshold, responder, and closure evidence**. Technical thresholds and timelines must be vetted per risk and applicable obligations—there is no universal default.

## 24. Audits, evidence, and privacy of the revocation process itself

### 24.1. A useful revocation record

| Component | Minimum record |
| --- | --- |
| **Change source** | Principal, change type, authoritative source, timestamp |
| **Scope** | Systems, roles/grants, tenants, resources, purposes |
| **Approval** | Approving role and business conditions |
| **Execution** | Per-system revoke/provision tasks, statuses, errors |
| **Verification** | Method, version, timestamp, scoped outcome |
| **Residual risk** | Unverified access, exported data, pending vendors |
| **Decision** | GO/NO-GO/REVIEW REQUIRED within scope where needed |
| **Follow-up** | Owner, internal due date, triggers, re-test evidence |

### 24.2. Audits also hold personal data

Logs reveal which employee switched teams, which learner accounts they touched, and when. These can be personal data of **both staff and learners**.

Best practices:

- Use reference IDs instead of profile copies whenever sufficient.
- Restrict audit read access to investigative/governance tasks.
- Minimize log contents; never store tokens, payloads, or full profiles.
- Apply fitting retention criteria per purpose.
- Avoid broadcasting raw audits in broad emails/chats.
- Address transparency and employee-monitoring rules under applicable law.

### 24.3. Never mistake "no audit events" for "no access"

Empty audits may stem from:

- Data paths bypassing log emitters.
- Broken logging, sampling, or too-short retention for audit windows.
- Users hitting BI/storage outside the main pipeline.
- Service accounts masking the originating human actor.
- Unsynchronized clocks and correlation IDs.

Therefore, assessments require **live access testing** alongside inventories and logs within controlled scope, never relying solely on "no anomalous events seen".

## 25. Exceptions, handoffs, and risk decisions

### 25.1. When might a bounded exception be needed?

An organization may need a short handoff overlap between two teams. Where allowed, exception governance should require:

- Unfinished valid purpose and task.
- Explicit data, tenant, resource, and operation scope.
- Approver holding authority **for that exact access class**.
- End time/condition and person executing revocation.
- Compensating controls, auditing, and out-of-scope access checks.
- Assessment of residual risk to individuals.
- Confirmation lower-privilege options were evaluated.

Saying "leave old permissions just in case" is **never sufficient** for an exception.

### 25.2. When must exceptions never legitimize access?

- Access violates mandatory conditions/purposes.
- Unfixed cross-tenant read paths exist.
- Sensitive impersonation/export rights sit on accounts lacking tasks or authority.
- Permission owner and scope cannot be identified.
- Required legal assessments/consultations or mandatory safeguards remain incomplete.

Accepting residual risk is a **bounded governance decision**, not a license to waive legal obligations.

### 25.3. Decision table

| Condition | Decision direction |
| --- | --- |
| Old access denied, new scoped right; mandatory conditions verified | Can conclude complete **within tested scope** |
| Low-risk system unsynced yet approved compensating control exists | Mark conditional state, owner, and re-verification point |
| Personal data API still accepts stale out-of-purpose tokens | Block/narrow risky path and fix before declaring complete |
| Vendor has not confirmed teardown | Pending/unknown; reconcile and escalate per risk |
| Unclear which systems hold legacy permissions | REVIEW REQUIRED; update inventory and discovery |
| Misuse or data leak already observed | Route to incident/privacy review; do not merely re-run revoke |

Do not necessarily halt the entire product when a flaw sits in one subsystem, yet **never claim access is revoked** where out-of-scope access persists.

## 26. Responsibility allocation and collaboration model

### 26.1. Who does what?

| Role | Typical responsibility |
| --- | --- |
| **Authoritative relationship source** | Emits events for right person, scope, and timing per process |
| **Line manager/business owner** | Defines new tasks, handoffs, and remaining permission needs |
| **IAM/Identity governance** | Designs workflows, groups, provisioning, reconciliation |
| **App/SaaS owner** | Manages local roles, sessions, tokens, and real access tests |
| **Data/BI owner** | Manages datasets, row/column access, exports, and retention |
| **Security engineering** | Access policies, negative tests, bypass detection, incident response |
| **Privacy/Legal** | Assesses purposes, rights, individual impacts, obligations, exceptions |
| **Vendor/Procurement owner** | Coordinates recipients, contracts, and access-end verification |
| **Support/Operations** | Hands off cases, runs workflows, tracks pending items |
| **Assurance/Reviewer** | Samples evidence, scopes, lingering permissions, findings |
| **Authorized approver** | Decides exceptions, restrictions, or continued scoped operations |

### 26.2. Illustrative RACI

| Activity | Business | IAM | System/Data owner | Privacy/Security | Approver |
| --- | --- | --- | --- | --- | --- |
| Confirm relationship and new task | Lead | Receive event | Coordinate | As needed | Per authority |
| Compute needed vs stripped permissions | Confirm purpose | Technical lead | Verify entitlements | Risk review | Oversight |
| Revoke groups/sessions | Notify effective time | Lead | Coordinate | Verify by risk | Receive outcome |
| Revoke DB/BI/local/vendor | Supply scope | Coordinate | System lead | Verify | Receive outcome |
| Test effective access | Confirm use cases | Supply status | Supply test env | QA lead by scope | Receive evidence |
| Handle exceptions/risks | Propose need | Analyze feasibility | Confirm controls | Assess conditions | Decide |
| Periodic reporting and improvements | Receive impact | Workflow lead | Update systems | Control review | Allocate resources |

This is a sample split, not a mandatory org chart. What matters is **never leaving an access path open because each team assumes another team handled it**.

## 27. Practical exercise

A university uses a multi-tenant LMS. Employee N previously handled grade support in School A tenant, then transfers to the content analytics team assigned aggregate reports for School B tenant.

Facts:

1. HR updates team and emits an event to the IdP.
2. `Support-L2` role is removed in IdP yet the support app keeps a local grant.
3. Old JWT still works on `/grades` API; the support UI hid the menu.
4. N holds a direct `SELECT` grant in the warehouse and BI rights on identifying tables.
5. An old script's API key pulling learner progress runs in a scheduler.
6. N had previously received a CSV with learner lists and an object storage link.
7. The new team needs only course **aggregates**, not detailed personal data.
8. One vendor receives a revoke request and times out.
9. The role-change ticket is marked CLOSED as soon as IdP returns success.
10. TA T also switched classes, yet still sees old-class submissions via the search index.
11. A queue message may replay pre-transfer group permissions.
12. Another staffer B still handles support and must not lose valid permissions.

### Tasks

1. Write at least **five risk statements** structured as cause → event → affected group → consequence.
2. Distinguish **authentication, authorization, role membership, effective access, session tokens, and downloaded copies** in this case.
3. Build an **entitlement inventory** for N spanning IdP, app-local, DB, BI, API keys, object links, and vendors; mark revocation targets.
4. Design desired state for N's new role, specifying **permitted aggregate access** and detailed access to strip.
5. Propose an event-driven revocation workflow handling **SCIM/connector timeouts, late events, direct grants, and stale sessions**.
6. Explain why deleting the IdP group or hiding the support menu alone fails.
7. Design **six negative tests** covering old JWTs, direct APIs, BI/exports, old-class search index, cross-tenant, and local grants.
8. Design **two positive tests** for N's new rights and B's ongoing rights.
9. For the old API key, decide **revoke, transfer owner, rotate** and how to avoid business disruption.
10. For the downloaded CSV, state **practical limits of revocation** and risk-reduction controls pre/post-change.
11. Propose **three KRIs and three KCIs** with denominators, sources, and escalation triggers.
12. Write a **REVIEW REQUIRED/NO-GO** or bounded-operation decision based on evidence, avoiding claiming "all revoked" while vendor stays pending.

<details>
<summary>Reference hints</summary>

- Risks: lingering SaaS local role, stale API JWT, detailed DB/BI grants, ownerless API key, old CSV link, vendor timeout, old-class search, and queue re-granting.
- Authorization must run at APIs/resources against live data; valid auth or removed IdP groups never prove real access stopped.
- Desired state: zero support tickets/impersonation/grade details/PII exports; aggregate reports strictly within vetted School B scope.
- Negative tests use synthetic accounts/profiles holding pre-change rights; post-change probe every legacy path and verify denial. Positive tests cover new role and B to prevent over-revocation.
- Self-contained claim tokens stay valid if only signature-checked; implement fitting revocation/role versioning/sessions; SCIM misses local grants.
- Vendor timeout stays unverified with an owner and containment controls; never close parent ticket.
- Exported CSVs cannot be erased from recipient memory. Restrict exports, scope, and retention upfront; on transfer, manage copies inside controlled systems and follow handoff/disposal workflows.
- Queue events must be idempotent and check source of truth so stale grants never resurrect.
- KRIs: live legacy effective access; orphaned grants; unverified vendor revocations. KCIs: reconciliation coverage, negative tests, temp grants verified expired.
- Evidence supports conclusions only within tested scope; no universal method proves every copied file vanished everywhere.

</details>

## 28. Checklist for revoking access on role changes

### A. Event sources and scope

- [ ] Changes originate from **authoritative sources**, specifying exact principal, role/relationship, tenant, case, and effective time.
- [ ] Identified relevant employees, instructors, TAs, vendors, service accounts, or representatives.
- [ ] Inventory tracks **assigned and effective access**, not just IdP groups.
- [ ] Identified **current purposes, needed data, systems, and recipients**.
- [ ] Kept vs stripped rights decided by task, never accumulated historically.
- [ ] Checked SoD conflicts when old and new roles overlap.

### B. Layered revocation

- [ ] IdP groups, app-local roles, direct grants, and inherited rights inventoried.
- [ ] APIs/sessions/JWTs/refresh tokens/API keys/PATs tested for usability post-change.
- [ ] Database, warehouse, BI, scheduled reports, and exports reviewed.
- [ ] Object storage, shared folders, signed URLs, previews, and in-scope files reviewed.
- [ ] Delegated access, support impersonation, and break-glass removed outside authority.
- [ ] Service accounts carry owners and purposes; legacy credentials handled on relationship shifts.
- [ ] Vendor/SaaS and partner accounts revoked or tracked as pending.
- [ ] Tenant/class/case access verified at both sources and resources.

### C. Consistency and failures

- [ ] Workflows follow current desired state, never applying stale events to re-grant access.
- [ ] Handles duplicates, retries, out-of-order events, and connector timeouts.
- [ ] Never treats successful revoke calls or ack emails as proof of effective revocation.
- [ ] Unverifiable systems marked **pending/unknown** with owners and interim controls.
- [ ] Never marks overall CLOSED while major personal-data access paths stay open.
- [ ] New rights granted within approved scope without creating conflicts or retaining excess old access.

### D. Verification

- [ ] Tests prove **old access worked before and fails after the change** using reliable fixtures.
- [ ] Negative tests cover APIs, BI, storage, exports, and direct paths where relevant.
- [ ] Tested old sessions/tokens, caches, stale events, offline access, and restores appropriately.
- [ ] Positive tests verify new permissions and ensure peers were not wrongfully revoked.
- [ ] Evidence logs **environment, build/policy version, resource, action, scope, time, and limitations**.
- [ ] Testing avoids real data or creating excess PII copies without lawful basis.

### E. Privacy governance and lifecycle

- [ ] Residual risks framed as **impacts on individuals**, not solely org cost.
- [ ] Copies, exports, links, and offline data handled per controllability and rules.
- [ ] Tickets/records/audits **handed off by owner**, never deleted or copied carelessly.
- [ ] Rights workflows and incident handling not dropped when staff switch roles.
- [ ] Access audits carry dedicated purpose, read access, and retention.
- [ ] KRIs/KCIs define denominators, sources, action thresholds, and owners.
- [ ] Exceptions require scope, authority, expiry conditions, and never waive mandatory rules.
- [ ] Changes to role models, connectors, SDKs, vendors, multi-tenant models, or access policies trigger re-evaluation.

## 29. Key terms to remember

| Term | Short meaning |
| --- | --- |
| **Access revocation** | Removing or narrowing obsolete access across in-scope systems |
| **Role change / Mover** | Task/relationship shift requiring review of old and new rights |
| **Joiner–Mover–Leaver (JML)** | Lifecycle framework managing access across a principal's relationship |
| **Identity/Principal** | Human, contractor, or technical identity recognized by systems |
| **Authentication** | Verifying who/what is accessing |
| **Authorization** | Deciding permitted actions on resources in context |
| **Entitlement / Grant** | Access granted via role, group, direct permission, or relationship |
| **Effective access** | Actual access achievable after combining all grant sources |
| **Least privilege** | Minimum permissions needed to finish a task |
| **Need-to-know** | Only those with valid task need learn the information |
| **Purpose limitation** | Constraining data use to valid purposes and conditions |
| **RBAC** | Role-based access control model |
| **ABAC** | Attribute- and context-based access control model |
| **ReBAC** | Relationship-based access control between actor and resource |
| **SoD** | Segregation of Duties — separating conflicting permissions |
| **IdP/SSO** | Central identity/login source; doesn't guarantee all local rights revoke |
| **SCIM** | Protocol exchanging user/group lifecycle updates across systems |
| **JWT** | Claim-bearing token; signature-only checks retain old claims until expiry |
| **PDP/PEP** | Policy decision point / resource-side enforcement point |
| **Direct grant** | Permission assigned directly outside role/group membership |
| **Delegation** | Scoped, conditional delegated permission |
| **Break-glass** | Bounded, monitored emergency access |
| **PAT/API key** | API credential needing lifecycle independent of employee accounts |
| **Reconciliation** | Comparing desired state, applied grants, and effective access |
| **Idempotency** | Handling repeated operations without unintended side effects |
| **Stale event** | Late old event that can overwrite or re-grant wrong access |
| **Data copy/export** | Data copy potentially existing outside original access controls |
| **KRI/KCI/KPI** | Risk / control effectiveness / operational performance indicators |
| **Residual risk** | Remaining risk after genuinely effective safeguards |
| **Privacy by Design** | Embedding access, purpose, and lifecycle limits from the start |

**Takeaway:** **access revocation is not relabeling job titles or hiding menus**, but ensuring **no longer permitted paths to personal data are genuinely blocked**, while valid new-purpose permissions continue working. This demands **effective-access maps, trusted state sources, session/token/connector handling, resource-level tests, evidence, and tracking unverified gaps**.

### Reference guidance

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — privacy risk governance principles and organizational accountability.
- [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/) — digital identity and authentication assurance; verify applicable version/scope during implementation.
- [NIST SP 800-53 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — control families for access control, identity, and privacy.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — object, action, context checks and privilege minimization.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — session management, binding, and termination.
- [OWASP API Security](https://owasp.org/www-project-api-security/) — API risks including broken object-level authorization.
- [RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644) — cross-system account/group lifecycle protocol reference.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — example processing principles and data protection measures where applicable.

> **Application note:** this is educational material on privacy-aware access architecture and governance—**not a binding access policy, live system audit, or legal advice**. Roles, revocation timing, exceptions, handling copied data, individual rights, retention, and recipient obligations must be vetted per law, contracts, data types, tasks, and real architecture. Never cite removing one group, a SCIM response, or a sandbox PASS as proof all permissions and all data copies were completely revoked.
