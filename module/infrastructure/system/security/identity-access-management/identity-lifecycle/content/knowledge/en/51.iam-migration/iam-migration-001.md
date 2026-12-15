# Identity Source Migration in Identity Lifecycle Management (IAM)

> **Chapter:** IAM migration  
> **Topic:** Identity source migration  
> **Scope:** Identity lifecycle management in Identity and Access Management (IAM), from identity verification, account creation, and access provisioning to access adjustment and revocation under the Joiner–Mover–Leaver (JML) model.

## 1. What will you learn after this lesson?

After this lesson, you will be able to:

1. Distinguish between an **identity source**, an **identity provider** (IdP), a **directory**, an IAM/IGA system, and identity-consuming applications.
2. Identify the authoritative source for each attribute, establish a stable identity key, and build a linkage map between old and new identities.
3. Design a migration process that does not create duplicate accounts, break sign-in flows, or leave unintended access behind.
4. Preserve Joiner–Mover–Leaver behaviors, RBAC/ABAC, SSO, SCIM, access reviews, audit logs, and non-human accounts throughout the transition period.
5. Plan testing, pilot, cutover, reconciliation, rollback, and evidence-based acceptance.

**Central question:** When a company changes its HR system or moves its identity source from Active Directory to a new platform, how can a person still be recognized as *the exact same person*, with the right accounts and permissions, even when their email, employee ID, department, or job position changes?

## 2. What is an identity source and why migrate it?

### 2.1. Easily confused components

A real-world IAM system typically has multiple places that store information about users:

| Component | Typical responsibility | Illustrative example |
|---|---|---|
| **Identity source** | The system that originates or confirms authoritative identity data within a given scope | HRIS, contractor management system, partner directory |
| **Directory** | Stores and looks up accounts/groups, and may serve authentication | Active Directory, LDAP, cloud directory |
| **IdP** | Authenticates users and issues sessions or tokens to applications | IdP supporting OIDC/SAML and MFA |
| **IAM/IGA** | Applies provisioning rules, approvals, reviews, revocation, and auditing | Identity lifecycle management engine |
| **Target application** | Receives accounts and roles and enforces local permissions | CRM, ERP, Git, internal systems |
| **Provisioning connector** | Synchronizes accounts/permissions from the IAM engine to target systems | SCIM 2.0, APIs, agents, custom connectors |

**Identity source** is not synonymous with where users enter their password. For example, the HRIS is authoritative for start date and department; the IdP manages sign-in and MFA; and the CRM application manages certain domain-specific permissions. Migrating an HRIS replaces the input data source; migrating an IdP replaces the authentication layer; the two may occur in the same project, but they carry different risks and testing steps.

An organization may have multiple valid sources: an HRIS for employees, a vendor management system for contractors, and a partner system for B2B users. Therefore, you must define the **authoritative source per attribute and identity type**, rather than assuming a single system owns all data.

### 2.2. When do you migrate an identity source?

Common scenarios include:

- Replacing an HRIS or consolidating HR data after a merger or divestiture.
- Moving from on-premises AD/LDAP to a cloud directory or IdP.
- Consolidating multiple tenants/directories and changing how employee, contractor, and partner accounts are created.
- Standardizing provisioning flows from manual tasks to SCIM/APIs.
- Transferring ownership of a group of attributes from an old system to a new system.

The business goal is to ensure the right identities and the right access throughout the entire lifecycle. The security goal is to reduce **orphan accounts** (accounts without a valid owner), **stale access** (permissions that no longer have a valid justification), provisioning access to the wrong principal, and audit gaps.

### 2.3. Typical flow diagram

~~~mermaid
flowchart LR
    H["HRIS: employees"] --> I["IAM/IGA lifecycle engine"]
    V["Contractor and partner sources"] --> I
    I --> D["Directory / IdP"]
    D --> S["SSO: OIDC or SAML"]
    S --> A["Business applications"]
    I --> P["SCIM / API provisioning"]
    P --> A
    I --> R["RBAC / ABAC / approvals"]
    R --> P
    I --> L["Audit, reconciliation, and alerts"]
    A --> L
~~~

The **SSO** path handles how a user signs in; the **provisioning** path handles account existence and permissions inside the application. Allowing sign-in through a new IdP does not prove that the application has removed old permissions or linked the account to the right person.

## 3. Invariants to preserve throughout the migration

Before selecting tools, the implementation team must agree on the conditions that must always hold true:

| Invariant | Practical meaning | How to verify |
|---|---|---|
| **One subject, one canonical identity** | An employee whose source changes still links back to the same internal person ID | No duplicate active record pairs for the same subject outside approved exceptions |
| **Identifier does not change with email** | Changing email/name/department does not create a new person | Test cases for email and username changes |
| **Access has a valid justification** | Every entitlement has an owner, a granting source, and an appropriate duration/policy | Compare expected permissions against actual permissions |
| **Leavers are blocked on time** | Departing personnel cannot continue using sessions, tokens, or app accounts | Test disabling of related accounts, sessions, and API tokens |
| **Role transfers handle both grants and revocations** | Movers do not retain old position permissions indefinitely | Compare permissions before and after the effective time |
| **No loss of audit trail** | Every change records the cause, approver, and outcome | Trace the correlation ID end-to-end across the flow |
| **Controlled pause and recovery are possible** | Mass errors do not turn into mass disabling or mass provisioning | Test pause mode, dry-run, and rollback during the pilot |

These invariants are the acceptance criteria. Metrics such as "100% of HRIS rows copied" or "100% of users can sign in" only reflect part of the problem.

## 4. Assessing the current state and determining the authoritative system

### 4.1. Building an inventory

For each source or application, record: system name, operational owner, business owner, identity types, data fields, create/update/delete mechanisms, sync schedule, API/connector, locking rules, managed groups/permissions, deactivation SLA, audit mechanism, and sign-in dependencies. User accounts, service accounts, privileged accounts, and emergency accounts must be distinguished.

A minimal inventory row looks like:

| System | Subject scope | Authoritative for | Sync mechanism | Primary risk |
|---|---|---|---|---|
| HRIS-A (old) | Employees | Employment status, org unit, manager | Daily batch | Delayed leaver events |
| HRIS-B (new) | Employees | Same fields after cutover | Event/API | New IDs do not match old IDs |
| IdP | Sign-in accounts | MFA, authentication state, federated identity | API/SSO | Creating new users and breaking SSO links |
| CRM | Provisioned users | Approved CRM roles | SCIM + custom API | Residual local permissions |
| PAM / Vault | Privileged identities | Credentials, admin sessions, secrets | API/dedicated workflow | Failure to revoke elevated privileges |

### 4.2. Attribute-level ownership matrix

Not every field must be decided by the same source:

| Attribute | Intended authoritative source | Notes |
|---|---|---|
| Internal canonical person key | Identity registry / IAM | Immutable, never reused |
| Employment status, effective date | HRIS | Handle future dates and retroactive corrections |
| Department, cost center, manager | HRIS or corresponding governed source | Requires rules for department codes and reporting lines |
| Username / email address | Governed directory/email process | Email can change and be reused |
| MFA, authentication methods | IdP | Do not source MFA state from the HRIS |
| Default groups/roles | IAM/IGA policy | Derived from attributes and approvals |
| CRM-specific roles | Application owner or IAM under a clear contract | Avoid two sources writing the same role |

If the HRIS and the application simultaneously write manager/role attributes without precedence rules, **last-write-wins** behavior can silently reverse access decisions. Define a single authoritative writer per attribute in each phase, along with exception handling and ownership handover timing.

## 5. Linking old and new identities: the hardest part

### 5.1. Canonical identity keys and other IDs

During a migration, many values look like identifiers but do not share the same properties:

- **Canonical person ID:** a stable internal key for a subject, independent of email or source system; it should be generated or maintained by the identity registry.
- **Source ID:** the record key in HRIS-A/HRIS-B; it is only considered stable if the vendor guarantees non-reuse.
- **Directory object ID:** the account object key in the directory, which can change if the account is recreated.
- **SCIM id:** the resource identifier assigned by the service provider within that service's scope; it is not automatically identical to the HRIS ID.
- **SCIM externalId:** a client-side value used to link records from the identity management system; the specific convention must be consistent and supported by the target system.
- **OIDC sub:** the subject identifier scoped to the issuer; pair **issuer + sub** when used as a federated subject recognition key.
- **Email/UPN:** a contact/sign-in attribute that can change, switch domains, or be reassigned; do not use it as the sole automatic matching key.

For example: the person with canonical ID **person-00421** is known as **E01877** in HRIS-A and **W93211** in HRIS-B; the IdP holds a separate subject; and the CRM has its own SCIM id. All links must resolve to **person-00421**, without creating two employees merely because the two source codes differ.

An illustrative linkage map:

~~~yaml
canonicalPersonId: person-00421
type: employee
sourceLinks:
  - system: hris-a
    sourceId: E01877
  - system: hris-b
    sourceId: W93211
accounts:
  - system: idp
    accountId: idp-object-7281
  - system: crm
    scimId: crm-user-913
lifecycleStatus: active
~~~

This is an **illustrative data model**, not a standard schema to apply verbatim to every IdP.

### 5.2. Safe matching principles

Perform matching in a controlled sequence:

1. **Trusted linkage:** maintain a verified mapping table between the old source ID, new source ID, and canonical ID.
2. **Evidence-based reconciliation:** when a mapping is missing, cross-check multiple independent attributes and data from the responsible department; avoid relying solely on name or email.
3. **Ambiguity classification:** two records that might belong to the same person, or one record matching multiple people, must be routed to a manual verification queue.
4. **Audited mapping commitment:** record the approver, timestamp, verification source, mapping version, and merge/link reason.
5. **Enforce uniqueness constraints:** the `(system, sourceId)` pair key must point to only one canonical ID at a time; block automatic merging across tenants/org units without verification.

Do not automatically merge accounts simply because they share an email address. An email can be reused; a contractor can become an employee; and two merged companies can have colliding usernames.

### 5.3. Distinguishing *link* from *merge*

**Link** adds a relationship between a canonical identity and a verified source record or target account. **Merge** combines two profiles that the system previously treated as two distinct subjects; this operation can affect approval history and permissions and requires a dedicated workflow with traceability. During a pilot, prefer linking when evidence exists; ambiguous merge cases must be isolated for resolution.

**Do not delete the old identity immediately after linking.** Retain the mapping and reference keys long enough for auditing, reconciliation, and rollback according to the data retention policy.

## 6. Preserving Joiner–Mover–Leaver when changing sources

A successful migration must transfer **business logic**, not just data.

| Stage | Input event | Expected IAM action | Key tests |
|---|---|---|---|
| **Joiner** | Valid contract, start date, org unit, manager | Verify source; create/link identity; create account; grant least-privilege roles, require MFA | No premature provisioning violating policy; no duplicate accounts |
| **Mover** | Change of department, position, manager, contract type | Recalculate RBAC/ABAC; grant new access after approval; revoke old access and tokens/sessions as needed | No accumulation of old roles; enforce exact effective time |
| **Leaver** | Contract termination, resignation, contractor expiration | Block sign-in; revoke app access, tokens, keys/sessions; handle resource ownership | Direct grants and exceptions are all reviewed |
| **Rejoiner** | Former member returning after a break | Re-verify identity; decide on restore/link per policy | No unintended restoration of old permissions |
| **Leave of absence** | Temporary leave or valid suspension | Apply temporary status, duration, and restoration policy | Do not treat as a permanent leaver by default |

### 6.1. Joiner: create exactly one record

For hired employees who have not yet reached their start date, the new source may emit events several days in advance. The IAM engine must separate **profile exists** from **permitted to operate**: accounts may be pre-staged, but enabling sign-in and granting sensitive permissions must follow the effective time. Users who already exist in the IdP/applications must be linked rather than created as a second record.

### 6.2. Mover: new grants paired with old revocations

For example, an employee transfers from Accounting to Procurement:

- General ledger view permissions are retained only if an approved business justification still exists.
- The Procurement role is granted according to new criteria and Separation of Duties (SoD) controls.
- Static groups, direct application grants, elevated PAM privileges, and active sessions must all be evaluated, not just default directory groups.
- Define a clear policy for a transition handover period, with a time limit, approver, and automatic expiration. Never leave handover exceptions permanent.

### 6.3. Leaver: disabling sign-in is not enough

A person disabled in the IdP may still retain: open sessions, refresh tokens, API keys, SSH keys, permissions in non-SSO applications, local accounts, or third-party credentials. The leaver process must know how to revoke these access paths or convert them into tracked control tickets with an owner and due date.

**Never treat a person's disappearance from an HRIS export as the sole proof of a leaver event.** An empty file caused by a connection failure can trigger mass deprovisioning. Bulk deactivation requires a trustworthy input status, anomaly volume controls, and verification from an authoritative source.

### 6.4. Non-human accounts and exceptions

Service accounts, workload identities, bots, integration accounts, and emergency accounts typically do not originate from the HRIS. Manage them in a dedicated registry with an accountable owner, permission scope, expiration/review cycle, credential rotation procedure, and an owner handover plan when an employee leaves the company. Do not use an individual's leaver event to automatically delete a service account without assessing dependencies; at the same time, never leave a service account ownerless.

## 7. Migration strategies and how to choose

| Strategy | Mechanism | Best suited when | Risks / mitigations |
|---|---|---|---|
| **Big-bang cutover** | Switch all identities in a single window | Small scale, few dependencies, rollback tested | Large blast radius if mapping is wrong; requires pause/recovery plan |
| **Phased migration** | Migrate one org unit/tenant/application group at a time | Large systems, multiple business units | Must prevent duplicate permissions and define clear ownership per group |
| **Shadow mode** | New source runs read/compare without writing official permissions | Wanting to detect discrepancies before cutover | Shadow mode must never accidentally write to applications |
| **Bounded coexistence** | Old and new sources coexist for a short period | Dependencies cannot switch simultaneously | Single writer per field/object; clear precedence order |
| **Federation bridge** | Keep authentication via the old IdP temporarily while changing source/IdP | Many legacy applications | Must manage trust, sessions, claims, and bridge end date |

**Strategy selection guidance:** For an organization with dozens of applications and heterogeneous source data, shadow mode followed by phased migration usually lowers risk compared to switching everything at once. Big-bang remains viable if you have an accurate inventory, approved identity linkages, a fallback procedure, and realistic rehearsals.

An invariant to enforce across every strategy is: **at any point in time, it must be clear which system is allowed to write each attribute or access decision.** Dual-read aids reconciliation; uncoordinated dual-write easily causes loops, version contention, and re-provisioning after revocation.

## 8. Phased migration process

### Phase 0 — Define scope, risks, and acceptance standards

Identify user groups, target applications, tenants, SSO flows, privileged groups, critical systems, data retention requirements, cutover windows, go/no-go decision roles, and stop authority. Finalize the RACI across HR, IT/IAM, security, application owners, and operations. Establish acceptance criteria before making changes.

Example criteria for a pilot: 100% of users in the pilot have verified mappings; no new privileged accounts lack approval; no unresolved duplicate accounts exist; mandatory JML and rollback scenarios pass. Specific thresholds must follow the organization's risk posture—do not treat example numbers as a universal standard.

### Phase 1 — Normalize data and prepare mappings

- Export a point-in-time snapshot with record counts, checksums, and provenance; restrict access to sensitive data.
- Cleanse department values, managers, worker types, statuses, timezones, effective dates, and potentially colliding identifiers.
- Build the crosswalk table **old source ID → canonical ID → new source ID**, storing matching status and evidence.
- Flag ambiguous records, departed personnel, orphan accounts, service accounts, and exception entitlements.
- Ensure mappings are versioned, enforce uniqueness constraints, and cannot be overwritten automatically when events replay.

### Phase 2 — Prepare connectors and policies

Set up SCIM/APIs, separate test/prod environments, store secrets in a vault, enforce least-privilege connector permissions, and configure rate limits, backoff retries, dead-letter queues, monitoring, and rollback. Port role/grant/revoke rules into the new governance mechanism, checking SoD and approval workflows. If changing IdPs, verify issuer, audience, signing, claim mapping, MFA, provisioning, and SSO-backed application accounts.

### Phase 3 — Shadow + dry-run + reconciliation

Run the new source in **read-only / impact-simulation mode**: for each identity, compute the expected identity/groups/permissions and compare against the current state without executing real changes. Classify discrepancies: data normalization, policy differences, direct grants, target system quirks, or mapping errors. Resolve ambiguous cases before the pilot.

### Phase 4 — Pilot and rehearsal

Select a pilot group that includes new hires, role movers, leavers, contractors, privileged accounts, and applications with different provisioning mechanisms. Test not only the happy path, but also API failures, duplicate/out-of-order events, HRIS outages, rollback, and persistent sessions. Record detection latency, revocation latency, reconciliation results, and manual interventions.

### Phase 5 — Controlled cutover

1. Freeze the mapping and exception list at the cutover point; save snapshots and restore points.
2. Pause or freeze conflicting writes per the runbook; confirm which source owns each field.
3. Sync the final delta from the old source; verify version ordering and record counts.
4. Switch the authoritative writer to the new source by announced cohort/attribute.
5. Enable provisioning in bounded batches; monitor for anomalies and block mass updates.
6. Run reconciliation and live sign-in/JML test cases; decide whether to proceed, pause, or roll back.
7. Record the approver, timestamp, ticket, and evidence for every go/no-go decision.

### Phase 6 — Hypercare and retiring legacy dependencies

During the intensive monitoring period, review login failures, duplicate accounts, SCIM health, leaver latency, residual permissions, dropped events, and error queues. Only decommission the old source, old connectors, federation bridge, and old credentials when evidence confirms all applications have migrated, audit data is preserved, and rollback no longer depends on them. Deleting historical records must comply with retention policies and applicable legal requirements.

~~~mermaid
flowchart TD
    A["Inventory and determine authority"] --> B["Normalize data + mapping"]
    B --> C["Shadow and reconciliation"]
    C --> D{"Mapping and JML meet requirements?"}
    D -- "No" --> B
    D -- "Yes" --> E["Pilot and rehearsal"]
    E --> F{"Go / No-go"}
    F -- "No-go" --> C
    F -- "Go" --> G["Cutover by cohort"]
    G --> H["Reconcile and monitor"]
    H --> I{"Critical discrepancy?"}
    I -- "Yes" --> J["Controlled pause / rollback"]
    J --> C
    I -- "No" --> K["Hypercare, approved decommission"]
~~~

## 9. Technical synchronization: consistency matters more than speed

### 9.1. Events, snapshots, and update ordering

The new system may emit multiple events for the same person without guaranteeing in-order delivery. Design an **idempotent** consumer with version handling: receiving the same event again must not create new accounts/permissions; an older event must not restore attributes or permissions already superseded by a newer state.

Example normalized message (illustrative):

~~~json
{
  "eventId": "evt-2026-000918",
  "source": "hris-b",
  "sourcePersonId": "W93211",
  "canonicalPersonId": "person-00421",
  "sourceVersion": 42,
  "eventType": "employment.updated",
  "effectiveAt": "2026-12-01T00:00:00Z",
  "data": {
    "status": "active",
    "department": "procurement",
    "managerCanonicalId": "person-00215"
  }
}
~~~

Recommended processing flow:

~~~text
Receive event
  -> Authenticate sender source and validate schema
  -> Check eventId / sourceVersion / effective time
  -> Look up verified mapping
  -> If ambiguous: quarantine + alert, do not auto-provision access
  -> Normalize identity and apply JML policies
  -> Compute desired state per application
  -> Invoke connector via idempotent operations
  -> Record audit trail and actual state
  -> Reconcile, retry with backoff, or open a ticket on failure
~~~

**Idempotent** does not mean every target API supports an idempotency key; when unsupported, the connector must check actual state and use a stable linkage key before creating an account. Retries must distinguish transient errors, conflicts, not-found responses, and policy errors.

### 9.2. SCIM: account provisioning differs from SSO

SCIM 2.0 provides a resource model and protocol for user/group management commonly used in provisioning. When creating a user in a SCIM-enabled application, IAM may send a payload such as:

~~~json
{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "person-00421",
  "userName": "minh.nguyen@example.test",
  "name": {
    "givenName": "Minh",
    "familyName": "Nguyen"
  },
  "active": true
}
~~~

On a leaver event, the target system may receive a status update request:

~~~http
PATCH /scim/v2/Users/crm-user-913
Content-Type: application/scim+json
Authorization: Bearer <token>
~~~

~~~json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "Replace",
      "path": "active",
      "value": false
    }
  ]
}
~~~

**Note:** the payloads above are illustrative examples following SCIM 2.0 structure; URLs, required fields, responses, and session/token revocation behavior vary by vendor. Do not use sample token values in real systems. Disabling a SCIM user does not automatically invalidate all sessions or API keys in the application; verify the contract and corresponding revocation mechanism.

When migrating SCIM, verify the uniqueness/semantics of **externalId**, group mappings, and connector compatibility. Do not assume two applications interpret every SCIM field identically.

### 9.3. SSO and linkage keys when changing IdP

With OIDC, an application typically links an account by subject within the issuer's context. If the IdP changes, the **sub** claim may change; with SAML, the NameID and SP identification method may also change. If an application relies solely on email to auto-link accounts, there is a risk of account takeover or duplicate account creation.

Before login cutover, determine for each application:

- Current SSO linkage key, issuer/audience, and required claims.
- Capability to **pre-link** old accounts with new subjects based on verified mappings.
- MFA policy, phishing-resistant authentication, device enrollment, and account recovery.
- How group/role claims, signing certificates, federation metadata, and session expiration are transitioned.
- Mechanisms to invalidate or revoke old sessions after trust changes.

Do not confuse rotating secrets/certificates with changing identities: rotating a signing certificate can preserve the subject; changing the issuer/sub may require an actual account-linking migration.

### 9.4. RBAC, ABAC, and direct grants

RBAC binds permissions to roles; ABAC uses attributes such as department, location, employmentType, and resource sensitivity to make access decisions. During migration:

1. Normalize attribute values; for example, org unit code **FIN-01** in the old source maps to **finance** in the new source.
2. Compare role/attribute policies before and after cutover on the same sample identity set.
3. Review **direct grants**, exceptions, delegated admins, nested groups, local app policies, and privileged access.
4. Ensure old role permissions are revoked when new roles take effect; if overlap is required, define a duration and approver.
5. Enforce SoD for dangerous combinations (e.g., someone who creates a vendor also approving payments).

Simply syncing groups from the IdP to applications will not fully uncover permissions granted directly inside the application or PAM.

## 10. Access reconciliation and drift prevention

### 10.1. Desired state and actual state

**Desired state** is the identities, accounts, and permissions that ought to exist according to the authoritative source, IAM policies, and approved exceptions. **Actual state** is the real state retrieved from the IdP, directory, and each application. Reconciliation compares the two sides, identifies root causes, and applies controlled remediation.

| Discrepancy | Possible cause | Recommended action |
|---|---|---|
| Present in source, missing target account | Provisioning failure or not yet effective | Retry/ticket per SLA; do not blindly create duplicates |
| No longer expected, but app still grants access | Direct grant, connector bug, faulty rule | Revoke per policy, prioritizing sensitive permissions |
| App has an account unmapped to any person | Orphan or misclassified service account | Quarantine/investigate owner before deleting |
| Two app accounts point to one person | Duplicate created during migration | Lock further provisioning; perform approved link/merge |
| One app account points to two subjects | Critical mapping conflict | Halt automation for the subject; investigate and remediate |
| Role flaps back and forth | Two competing writers or out-of-order events | Pause connector; fix ownership/versioning |
| Abnormal spike in leavers | Incomplete batch, source error, or real mass event | Guardrail blocks mass disable; verify with HR |

### 10.2. Guardrails for bulk changes

Configure alerts and dedicated approval gates when: the number of deactivations exceeds normal operational bounds, a department suddenly loses all staff, too many users fail to map, source record counts drop sharply, or direct grants spike abnormally. **Source unavailable/incomplete** states must be handled differently from **source-confirmed user terminations**.

Illustrative guardrail example: if a sync run marks 25% of active employees as leavers, the system places the batch in pending-verification state rather than executing immediately. Actual thresholds must be based on your baseline and approved migration plan.

### 10.3. Measuring quality

Useful metrics include:

- **Mapping coverage:** identities with verified mappings / total identities in scope.
- **Duplicate rate:** subjects with unintended multiple accounts / total subjects.
- **Orphan account rate:** accounts lacking a valid subject/owner / total accounts, separating out service accounts.
- **Provisioning success rate:** create/update/revoke operations reaching expected state / total valid operations.
- **Leaver revocation latency:** time from the leaver effective timestamp until all in-scope access paths are revoked; report percentiles and SLA breaches.
- **Entitlement drift:** count or percentage of actual permissions differing from approved permissions.
- **Reconciliation lag:** delay between a source change and target discrepancy detection/remediation.
- **SSO failure rate:** login failures after cutover, broken down by application, cohort, and root cause.

Never use login success rate alone to evaluate an identity source migration: a user who can sign in may still hold the wrong permissions.

## 11. Security, privacy, and auditing

### 11.1. Reducing privileges during migration

- Connectors must hold only minimum API scopes; separate credentials for read-only shadow runs and production writers.
- Store secrets, signing keys, and API tokens in a secret manager/vault; rotate credentials after cutover per the runbook.
- Keep break-glass accounts controlled, separately monitored, attested, and periodically tested; never let a federation failure lock out all administrative access.
- Conduct access reviews for privileged roles, service account owners, exceptions, and direct grants before and after transition.
- Do not grant broad temporary migration privileges without an expiration date; every exception needs an owner and expiry.

### 11.2. Audit trail sufficient for investigation

Every decision to create/link/disable a user or grant/revoke a role must be traceable:

| Audit field | Meaning |
|---|---|
| correlationId / eventId | Links source event, IAM processing, and application impact |
| canonicalPersonId and sourceLink | Pinpoints the exact subject and source record |
| before / after / desired state | Clearly shows what state changed |
| ruleVersion / policyId | Explains why the permission was granted or revoked |
| actor / approver | System or person making the decision and the approver |
| timestamp, outcome, targetSystem | Effective time and outcome per target |
| exception / ticket / retry | Why it failed and how it was remediated |

Do not log passwords, raw access tokens, or unnecessary sensitive HR data. Encrypt data in transit and at rest, restrict access to mappings/audit logs, and limit retention in accordance with organizational policies and applicable laws.

### 11.3. Incident response behavior

Maintain dedicated runbooks for bad mappings, mass deprovisioning, mis-provisioning, and SSO failures. When a critical discrepancy is detected, prioritize **stopping the faulty writer, isolating the events, and verifying user/permission state**. Rollback must never blindly restore prior privileged states if the user has since left the company or had access revoked for security reasons.

## 12. Proper rollback and recovery

Rolling back an identity source means reverting **data origination authority and sync state**, not merely switching an API URL back:

1. **Trigger conditions:** predefine thresholds such as wrong-person linkage, widespread SSO outage, accidental privileged grant, or error queue overflow.
2. **Pause writer and preserve evidence:** stop the faulty flow; retain event logs, snapshots, mapping versions, and audit trails.
3. **Reconcile post-cutover deltas:** identify joiners/movers/leavers that occurred during the migration window; do not discard real changes.
4. **Select recovery point:** identify the authoritative system and rule version to restore; ensure validly revoked permissions are not re-granted.
5. **Controlled replay:** use eventId/version to avoid duplication; execute by cohort and verify actual state.
6. **Test SSO, JML, and permissions:** especially leavers, non-SSO applications, and privileged accounts.
7. **Decision to resume:** update the incident record, root cause, and preventive actions before attempting cutover again.

Some changes cannot be automatically reversed completely, such as deleting a user at a vendor, revoking credentials, or transferring data ownership. Therefore, test real backup/restore capabilities and avoid destructive operations in early waves.

## 13. Real-world scenario: replacing HRIS-A with HRIS-B

Suppose a company has 1,000 employees, uses HRIS-A to emit HR events, one IdP for SSO sign-in, and five applications receiving accounts via SCIM or custom APIs. The company replaces HRIS-A with HRIS-B, where the new employee IDs are completely different.

### Step 1: Identity matching

Through evidence-backed mapping and HR review:

- 989 people are unambiguously linked to existing canonical person IDs.
- 8 cases require manual verification due to duplicate names or changed emails.
- 3 cases lacking sufficient evidence are quarantined rather than auto-creating new accounts.

After resolving exceptions, the IAM engine switches only the authoritative source for HR attributes while preserving canonical IDs and existing account links.

### Step 2: Running three JML cases

**Joiner:** Employee Lan has a start date next month. HRIS-B emits the event before the effective date. IAM links the profile and stages the account per policy, but enables permissions only at the effective time.

**Mover:** Employee Minh transfers from Finance to Procurement. IAM recalculates roles, requests approval for the Procurement role, revokes obsolete ledger permissions, updates groups/SCIM, and verifies no direct grants remain in critical applications.

**Leaver:** Contractor An reaches contract expiration. The IAM engine receives the event from the authoritative contractor source (without expecting HRIS-B to contain all contractors), disables SSO, revokes app accounts/API keys tied to An, and transfers ownership of a bot managed by An to a designated successor.

### Step 3: Reconciliation and acceptance

The first wave discovers that one application does not revoke a direct role when a SCIM group is removed. The application team adds a local permission revocation API and re-runs reconciliation. Only when sign-in, Joiner, Mover, Leaver, mapping, and actual permission cases all meet criteria does the team expand to the next cohort.

**Lesson learned:** Copying all 1,000 profiles from HRIS-A to HRIS-B does not mean the migration is finished; the hard part is maintaining **identity continuity** and **access correctness** across target systems.

## 14. Test suite and acceptance checklist

### 14.1. Mandatory test cases

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | User changes email, keeps person ID | Links existing account; does not create a new one |
| T02 | Two users share similar names or reused email | Does not auto-merge; routed to verification |
| T03 | Joiner has a future effective date | Access opens at the exact time per policy |
| T04 | Mover changes department and manager | Grants new role, revokes old role, checks SoD |
| T05 | Leaver in valid HR source | Blocks SSO, revokes related accounts/permissions/tokens within SLA |
| T06 | Empty source batch due to network error | No mass disable; alerts on missing data |
| T07 | Duplicate or out-of-order events | Idempotent result; does not resurrect old permissions |
| T08 | Target SCIM/API returns transient error | Retry/backoff, audit, and post-recovery reconciliation |
| T09 | User holds direct grant/PAM privilege | Reconciliation detects residual permissions |
| T10 | IdP change alters issuer/sub | Accurate pre-link; no account mix-up or loss of MFA policy |
| T11 | Service account whose owner becomes a leaver | Owner/secret handover handled; no orphan created |
| T12 | Rollback after recent JML changes | No duplicate accounts and no restoration of validly revoked access |

### 14.2. Pre-go-live checklist

- [ ] Complete inventory of source systems, IdP, directories, apps, connectors, owners, privileged groups, and non-human accounts.
- [ ] Attribute-level authority matrix and designated conflict resolution decision-makers.
- [ ] Canonical IDs and old/new source ID map verified; ambiguous cases resolved or quarantined.
- [ ] Tests covering JML, rejoiners, email changes, direct grants, sessions/tokens, and IdP federation.
- [ ] Plans for SCIM/API idempotency, retries, rate limits, error queues, and reconciliation.
- [ ] Guardrails for empty sources, abnormal data drops, and mass grants/revocations.
- [ ] Cutover plan, go/no-go responsibilities, snapshot points, and rollback rehearsal.
- [ ] Audit trail, baseline metrics, alerts, and incident intake mechanisms.
- [ ] Acceptance criteria verifying roles, permissions, and accounts on target applications.
- [ ] Plan to retire old connectors/credentials/trusts and preserve records per retention policy.

## 15. Common mistakes

**Using email as the primary key:** breaks identity continuity when emails change or are reused. The solution is canonical IDs and evidence-backed mappings.

**Syncing users while forgetting entitlements:** the app has the right user, but direct roles are wrong. The solution is desired/actual state reconciliation, including app-local permissions and PAM.

**Letting old and new sources both write:** attributes and roles continuously flip states. The solution is a clear single writer per attribute and point in time.

**Equating account deactivation with access revocation:** SSO is blocked, but tokens or non-integrated accounts still work. The solution is testing multiple access paths and revocation SLAs.

**Auto-deactivating on missing records:** a lost data batch is misinterpreted as employee terminations. The solution is distinguishing "source unavailable" from "confirmed leaver" and enforcing mass-change guardrails.

**Migrating everyone at once before resolving matching:** linkage errors spread widely and rollback becomes difficult. The solution is shadow mode, pilot, phased migration, and quarantine.

**Forgetting machines and service accounts:** an owner leaving causes ownerless service accounts or broken integrations. The solution is a non-human identity inventory with separate owner and secret lifecycle management.

**Testing only the happy path:** misses duplicate events, race conditions, offline APIs, or SSO issuer mismatches. The solution is testing realistic failure modes before cutover.

## 16. Self-check questions

1. If the new HRIS uses different employee IDs and emails have changed, what evidence do you need to link two records?
2. Why can a user who signs in successfully via SSO still represent an incomplete migration?
3. In the event of an abnormally empty HRIS export, how should the system respond to avoid mass deactivation?
4. When an employee changes departments, why is updating the new group insufficient?
5. How do the differences between SCIM **id**, SCIM **externalId**, and the OIDC **issuer + sub** pair affect account linking?
6. If a rollback occurs after a valid leaver event, how do you avoid restoring the departed person's access?
7. How must service accounts be managed differently from employee accounts?

**Answer hints:** Focus on mapping evidence and canonical IDs; separating authentication from provisioning; validating source reliability; reviewing old and direct permissions; keeping keys within their proper scope; replaying current state by version and policy; and independently governing owner/secret/service lifecycles.

## 17. Glossary and foundational references

| Term | Meaning |
|---|---|
| **IAM** | Identity and Access Management |
| **IGA** | Identity Governance and Administration (identities, roles, approvals, and access reviews) |
| **IdP** | Identity Provider supporting authentication/federation |
| **JML** | Joiner–Mover–Leaver: onboarding, role changes, and offboarding |
| **HRIS** | Human Resources Information System |
| **SSO** | Single Sign-On across multiple applications |
| **SCIM** | Standard API for user/group management across systems |
| **RBAC / ABAC** | Role-Based / Attribute-Based Access Control |
| **SoD** | Separation of Duties: separating conflicting responsibilities |
| **Reconciliation** | Comparing expected state against actual state |
| **Shadow mode** | Running in parallel for comparison without impacting production |
| **Cutover** | The point at which operational authority switches to the new source |
| **Orphan account** | An account without a valid subject or owner |
| **Idempotency** | Reprocessing the same event causes no unintended repeated side effects |

Standard references for real-world implementation:

- **RFC 7643** — System for Cross-domain Identity Management: Core Schema.
- **RFC 7644** — System for Cross-domain Identity Management: Protocol.
- **OpenID Connect Core 1.0** — subject identification rules and federated authentication.
- **NIST SP 800-63** — digital identity and authentication guidelines, applied per organizational version/policy.
- Official documentation of the IdP, HRIS, and each application regarding account linking, groups, token/session revocation, lifecycle events, and SCIM behavior; do not assume all vendors behave the same way.

A decisive test of migration quality is: **before and after replacing the source, is the exact same person consistently recognized, able to sign in securely, holding only necessary permissions, and fully revoked when their lifecycle changes?**
