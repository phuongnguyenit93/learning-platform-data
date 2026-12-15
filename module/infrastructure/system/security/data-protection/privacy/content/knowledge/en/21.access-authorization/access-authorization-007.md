# Service accounts and data permissions

> **Chapter:** Access and Authorization  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy throughout the personal data lifecycle, from purpose definition and collection minimization to transparency notices and data subject rights; applying Privacy by Design, sharing governance, retention, data deletion, and privacy impact assessment.  
> **Audience:** Backend/Platform Engineers, IAM/Cloud Security, Data Engineers, SRE, AppSec, DevOps, Privacy/Legal, Data Owners, and QA.  
> **Outcome:** A testable permission model for service accounts: **which account or workload → allowed to perform which operation → on which data → for which tenant/subject/purpose → under which conditions and duration → with what evidence**.

> **Scope:** This lesson describes technical and governance practices. Determinations of processing bases/conditions, subject rights exceptions, retention periods, and specific obligations must be verified by authorized roles under applicable law. Credentials and identifiers in examples are synthetic; sample configurations or pseudocode must not be pushed straight to production without completing controls.

## 1. Why can service accounts be a privacy risk point?

An online learning platform has a `learning-recommender` service account to generate lesson recommendations. The dev team grants it `SELECT` across the entire learner database to avoid permission errors at launch. Later, a new analytics job reuses that account to read learning history, emails, support notes, and export results to an external service.

No password was leaked. Transport encryption is active. The job runs under an authenticated identity. Still, the organization faces risks of **processing data beyond scope, exceeding purpose, accessing unrelated individuals' data, or sharing data with unassessed recipients**.

The core reason: **authenticating a service identity does not mean the service has permission to do anything with any data**.

### Questions to answer before granting permissions

1. Which application/workload owns the account, who is accountable, and in which environment?
2. Which specific operations does it need: `READ`, `WRITE`, `DELETE`, `EXPORT`, `DECRYPT`, `ADMIN`?
3. Which datasets, tables, rows, fields, and subject groups are genuinely needed?
4. Are there tenant, user, order, or processing-purpose boundaries?
5. Are permissions needed only for one job/deployment phase or continuously?
6. When consent is withdrawn, rights are exercised, purposes change, or data expires, how do permissions and processing logic adapt?
7. Can **disallowed** permissions be verified via negative tests and audits?

### Learning Outcomes

After this lesson, you can:

- Distinguish service accounts, workload identities, API keys, tokens, and human identities.
- Design data permission matrices following least privilege, purpose limitation, and tenant isolation.
- Enforce multi-layer controls across IAM, APIs, databases, queues, storage, KMS, and vendors.
- Manage provisioning, rotation, expiration, and revocation of service identities.
- Prevent confused deputy, token replay, identity sharing, and purpose overreach.
- Author illustrative policies, provisioning workflows, monitoring, test scenarios, and incident responses.

## 2. Terminology: identifying the exact entity granted access

| Concept | Role | Example | Note |
| --- | --- | --- | --- |
| **Human identity** | Represents a logged-in human | `engineer@company.example` | Permissions tied to job, MFA, and HR lifecycle |
| **Service account** | Technical identity for apps, tasks, or automation | `svc-course-progress` | Must never become an ownerless shared account |
| **Workload identity** | Identity issued/verified for running workloads | Kubernetes workload, cloud task, VM | Can use short-lived tokens, eliminating static passwords |
| **Service principal** | Identity/application object in an IAM system | App registration or service principal | Naming varies by platform |
| **Managed identity** | Platform-managed workload identity | Cloud managed identity | Reduces long-lived secrets yet still requires permission limits |
| **API key** | Secret used to authenticate or identify an app | Key calling SMS/AI vendor | Does not inherently define data scope; can be reused/leaked |
| **Access token** | Scoped, time-bound authorization proof | OAuth token with audience/scopes | Must check issuer, audience, expiry, and other bindings |
| **Credential** | Artifact proving identity | Private key, certificate, token, secret | Carries authority; never put in logs/code/repos |
| **Role/policy binding** | Defines permissions of an identity | Service reads one dataset | Must check resource, action, and conditions |
| **Data owner** | Business owner accountable for data and usage scope | Owner of learning progress data | Not automatically the IAM operator |

**Distinguishing accounts and credentials:** One service account can hold multiple sessions, certificates, or access tokens. Deleting one token does not automatically invalidate all active sessions; deleting a service account does not delete data copies it already created.

### Service identities do not represent end users

A backend uses a service account to read data for a learner's request. It must distinguish:

- **Workload identity:** which service calls the API or database?
- **Subject/actor identity:** which verified user initiated the request?
- **Delegated scope:** within what boundary may the service act on that person's behalf?
- **Purpose and processing conditions:** is the activity permitted for that specific data?

Checking only `service-is-trusted=true` turns an app into a **confused deputy**—a privileged service tricked by another party into accessing data beyond authority.

## 3. Authentication, authorization, and purpose control

These three layers connect yet answer distinct questions.

| Layer | Question | Passing example | Failing example |
| --- | --- | --- | --- |
| **Authentication** | Which workload is calling? | Valid token identifies `svc-recommendation` | Leaked API key or untrusted issuer |
| **Authorization** | Can the workload perform this action on this resource? | Reads only `progress_summary` for matching tenant | `SELECT *` across all learner data |
| **Purpose/processing policy** | Does this activity's data use fall within approved scope and conditions? | Generates recommendations under verified purpose and conditions | Uses read access to train ads out of purpose |

**A processing request executes only when all applicable conditions hold.** This can be modeled as:

\[
\text{Allow} =
\text{TrustedIdentity} \land
\text{ResourceAuthorization} \land
\text{ApprovedProcessingConditions} \land
\text{ValidContext}
\]

This is a **mental model**, not a complete legal expression. For activities like fulfilling data subject rights, distinct conditions and policies may differ from marketing; never use one global consent gate to block mandatory obligations.

### Two common design flaws

**Flaw 1 — Strong authentication, broad authorization:** A service uses managed identity and short-lived tokens, yet its role still reads the entire PII warehouse.

**Flaw 2 — Data authorization ignoring purpose:** A service is permitted to read learning progress for recommendations, then reuses the same path for advertising. IAM may still return `ALLOW` while processing scope went unassessed.

## 4. How do service accounts differ from human accounts?

### 4.1. Human accounts

Employees transfer teams, leave, and change tasks; permissions tie to org structure and roles. Requires SSO/MFA, onboarding/offboarding, approvals, separation of duties, and periodic reviews.

### 4.2. Workload identities

A service account can run 24/7, spawn thousands of instances automatically, and exercise a very specific permission set. Treating it like a "virtual employee" with a shared password and non-expiring permissions breaks governance.

### 4.3. Identity models to prefer by context

| Model | When fitting | Risks to manage |
| --- | --- | --- |
| Managed/workload identity | Workloads on platforms with trusted attestation | Service–namespace–environment binding, overbroad roles |
| Short-lived federated credential | CI/CD, cross-platform workloads, external workloads via verified trust | Wrong audience/issuer/subject claims, token replay |
| Certificate-based identity/mTLS | Service-to-service with cert lifecycle management | Rotation, trust domains, mis-issued certs |
| Short-lived OAuth access token | API communication with clear scopes | Coarse scopes, audience, expiry, refresh tokens |
| Long-lived API key/secret | Legacy/vendor cases lacking better options | Leaks, sharing, missing expiry, hard to attribute caller |
| Shared human account for automation | **Should never be default** | Unclear owner, blurs human vs task, weak audit |

No single technique fits every system. Prefer **identities bound to exact workloads, short-lived credentials, zero hardcoded secrets, and narrow permissions** whenever feasible.

## 5. Trust boundary map: where do service accounts travel?

A service account can touch multiple layers:

~~~mermaid
flowchart LR
    U["Learner / staff"] --> FE["Web / Mobile"]
    FE --> API["Learning API"]
    API --> P["Policy check:<br/>tenant + purpose"]
    P --> DB[("Progress DB")]
    P --> Q["Event queue"]
    Q --> W["Recommendation worker"]
    W --> FS[("Feature store")]
    W --> V["Vendor API"]
    API --> L["Audit / logs"]
    W --> L
    I["IAM / workload identity"] -.-> API
    I -.-> W
~~~

### Points requiring controls

1. **Client–API:** verify human actor and profile permissions.
2. **API–IAM:** verify running workload and service permissions.
3. **API–database:** queries touch only needed tables/fields/rows, never relying blindly on DB admin rights.
4. **API–queue:** events carry needed purpose/tenant/scope for consumers; minimal payloads.
5. **Worker–feature store:** never blend features across all purposes to build profiles.
6. **Worker–vendor:** restrict recipient, fields, credentials, destination, and processing conditions.
7. **Logs/audits:** never turn logs into profile copies, while retaining metadata needed for investigations.

**Critical boundary:** API identity does not prove the user has permission, and worker identity does not prove a queued message stays eligible after a subject's choice changes.

## 6. Scoping permissions across six dimensions

`read` or `write` is too vague without knowing which data and why.

| Dimension | Question | Example boundary |
| --- | --- | --- |
| **Principal** | Which service/workload? | `svc-progress-api` |
| **Action** | Which exact operation? | `READ_PROGRESS`, without `EXPORT_ALL` |
| **Resource** | Which table, API, object, dataset, fields? | `progress_summary`, without `support_notes` |
| **Scope** | Which tenant, subject, project, region, timeframe? | Tenant from trusted actor context |
| **Purpose** | For which activity/purpose? | `P-LEARN-CONTINUE` |
| **Conditions** | Which policies, rights, and states must remain valid? | Subject authorization, vendor allowlist, consent if applicable |

Some systems also require **recipient, data sensitivity, device, auth strength, environment, policy version, or quotas**.

### Per-service permission matrix

| Service account | Operation | Permitted data | Scope | Disallowed |
| --- | --- | --- | --- | --- |
| `svc-progress-api` | Read/write progress | Active learner's progress | Exact user + tenant | Reading support notes, full-DB export |
| `svc-recommender` | Read approved features | Selected interests + progress features | Verified recommendation purpose | Collecting emails, unapproved ad purposes |
| `svc-notification` | Send notifications | Contact + needed template ref | Notification purpose and fitting recipient | Syncing full academic history |
| `svc-retention` | Policy-driven deletion | Approved due datasets | Verified retention/exception conditions | Randomly deleting any data |
| `svc-dsar-export` | Extract case data | Subset in approved case scope | Authorized subject + request ID | Exporting out-of-scope third-party data |
| `svc-audit-collector` | Write audit metadata | Minimal security/privacy events | Append-only per policy | Reading business payloads |
| `svc-analytics-loader` | Load stats events | Approved event/aggregate fields | Specific dataset/purpose | Feeding raw PII to out-of-scope models |

**All values in this table are illustrative.** Real permissions must be designed around flows, data, conditions, and approvers; no sample role list replaces business/legal evaluation.

## 7. Least privilege principles for data permissions

**Least privilege** means granting only permissions required to perform the function, at the narrowest feasible level and for appropriate durations. Enforce across layers; broad rights at a lower layer undermine upper-layer checks if alternate paths exist.

### 7.1. Narrow by action

Read-only services get no `UPDATE` or `DELETE`. Email workers need no `DROP TABLE`. Debug-viewing accounts do not receive bulk export rights.

### 7.2. Narrow by resource

Only needed tables/views/object prefixes. When only a subset is needed, expose a minimal-schema view/API instead of `SELECT *` on raw tables.

### 7.3. Narrow by scope

Bind tenant, subject, organization, project, data classification, and recipient. A shared service serving multiple tenants must not read across tenants simply because they share one database.

### 7.4. Narrow by time

Migration/DR/investigation jobs need no permanent permissions. Use time-bound identities, JIT, or approved temporary grants with auto-revocation and audits.

### 7.5. Narrow by purpose

Reading progress to display to a learner differs from reading progress for ads or AI training. Distinct conditions and rights require distinct policies/gates.

### 7.6. Narrow by environment

Staging credentials never read production; test runners hold no production deploy roles; vendor sandboxes never use production tokens.

**Testing rule:** A claim that a "service has only needed permissions" must carry evidence of **what is allowed and what is denied**—both positive and negative tests.

## 8. RBAC, ABAC, ReBAC, and data policies

### 8.1. RBAC — Role-Based Access Control

Assigns permissions via roles like `progress_reader`. Useful for stable permission sets; risk is roles silently growing overbroad without owners.

### 8.2. ABAC — Attribute-Based Access Control

Decides using trusted attributes: workload identity, tenant, dataset sensitivity, purpose, time window, environment, approval version. Fits contexts where many conditions vary dynamically.

### 8.3. ReBAC — Relationship-Based Access Control

Access depends on relationships: support agent assigned to ticket and profile, instructor teaching learner's class, worker managing tenant jobs. Relationships must be verified from authoritative sources.

### 8.4. Never pick one model and drop the other layers

| Need | Models to combine |
| --- | --- |
| Service reads one dataset | RBAC on resource |
| Service reads exact tenant's data | ABAC with tenant claim and resource tenant |
| Support handles one ticket | ReBAC for assignment |
| Job runs in approved time window | ABAC + time-bound grant |
| Export to vendor for right purpose | Processing-condition policy + recipient/field allowlist |
| DSAR deletion with exceptions | Approval workflow + per-dataset decisions |

**Watch out:** Client-declared `tenant_id` or `purpose_id` claims are untrustworthy attributes. Systems must verify source, integrity, expiry, and actual relationships between actor, data, and activity.

## 9. Permissions in databases, warehouses, and object storage

### 9.1. Database layer

Principle: services read via scoped roles/views, use parameterized queries, and lock down schemas/DDL outside need. Multi-tenant data can use **row-level security (RLS)**, views, stored procedures, or separate DBs/schemas depending on architecture.

RLS policies must account for bypass rights, owner roles, connection pools, session context, maintenance jobs, and admin accounts. If tenant context can be set from unverified inputs, RLS can be effectively neutralized.

### 9.2. Field/column layer

An API needing email to send notifications has no reason to automatically read date of birth, location, or support notes. Column-level access or minimal views reduce blast radius if the app has bugs.

### 9.3. Object storage layer

Restrict prefixes/buckets, actions, environments, and encryption conditions; never grant `ListAllBuckets` or full-object reads when a service only writes TTL-bounded exports to one prefix.

### 9.4. Data warehouse layer

Access to raw PII differs from viewing aggregate tables; control combinations of datasets, subject groups, purposes, rows/columns, and export outputs. Never call every analyst an admin because "the data is internal".

### 9.5. KMS / cryptographic key layer

Ciphertext read access and decryption rights must be evaluated separately. Services do not need `Decrypt` on every key; scope key permissions by dataset/workload where fitting. Encryption does not replace processing conditions or authorization.

### 9.6. Database admin is not the app's default

Migration accounts and user-serving runtime accounts have different jobs. Never give runtime services schema ownership when they only need restricted CRUD; keep migration paths separately reviewed, time-bound, and audited.

## 10. Tenant isolation and preventing wrong-person access

In multi-tenant SaaS, service accounts often hold technical access across partitions. If code checks only `record_id`, a Tenant A caller can reach a Tenant B record sharing or guessing the ID.

### Three invariants to protect

1. **Actor–tenant:** users or jobs must bind to tenants via authenticated sources.
2. **Resource–tenant:** which tenant owns a record/object must be verified server-side.
3. **Operation–subject:** valid tenant membership is insufficient if the actor lacks permission for that specific subject's data.

### Unsafe example

~~~text
GET /api/progress?studentId=1007&tenantId=B
Authorization: <token of user in tenant A>
~~~

If the backend trusts `tenantId=B` and the service account holds global DB access, Tenant B's data leaks.

### Proper control flow

~~~mermaid
flowchart TD
    A["User or workload request"] --> B["Verify identity/token"]
    B --> C["Resolve trusted tenant<br/>and subject context"]
    C --> D["Authorization by resource<br/>and real relationship"]
    D --> E["Check operation/purpose<br/>and relevant conditions"]
    E --> F{"All checks pass?"}
    F -->|"No / unverified"| X["No data read/exported<br/>minimal audit"]
    F -->|"Yes"| G["Query/execute within scope<br/>with bindings and version"]
~~~

### Positive and negative tests

- User A reads own data: allowed if conditions pass.
- User A swaps ID to user B in same tenant without permission: denied.
- User A changes query tenant to tenant B: denied.
- Worker missing verified purpose/tenant context: never falls back to a default tenant.
- Staging service token calls production endpoint: rejected.
- Direct query bypassing API using restricted service credential: cannot read outside granted resources.

**Never leak extra info in errors:** Unauthorized responses should avoid confirming another person's record exists where disallowed. Never write full target data into error logs.

## 11. Purpose limitation and personal data in service-to-service calls

A `GetLearnerProfile` API returning all fields looks convenient for consumers. Yet if every service shares that API and token, purpose limitation breaks down.

### 11.1. Task-scoped APIs

Replace one catch-all endpoint with clear-schema operations:

| Operation | Illustrative purpose | Minimal data |
| --- | --- | --- |
| `ReadCourseProgress` | Show progress to learner | Course reference, status, completion milestones |
| `SendLessonReminder` | Send reviewed schedule reminders | Contact and notice/template ID |
| `BuildRecommendationFeatures` | Generate recommendations when eligible | Selected interests, progress summary |
| `ExportDSARData` | Fulfill approved rights request | Data subset in case scope |
| `ApplyRetentionRule` | Process due records | Dataset ref, subject/scope ref, rule version |

### 11.2. Bind permissions to purpose without trusting self-declared purposes

If a service wants access for `P-RECOMMEND`, verify the workload is assigned that purpose, the dataset/operation is in approved scope, and current conditions hold. A `purpose_id` field in an HTTP body cannot grant permission.

### 11.3. Never use "read" permissions to justify secondary use

An event created for P-LEARN is not automatically eligible to train a new model. Security/Engineering enforce the gate; Product/Privacy determine need, basis, and conditions. If unclear, **block risky new flows and escalate for review**, rather than renaming them "service improvement".

## 12. Service account lifecycle design: creation to revocation

Technical accounts lacking owners or clear creation reasons easily become permanent privileges. Provisioning policies must address both **account lifecycle** and **data processing lifecycle**.

### 12.1. Provisioning workflow

1. **Register workload:** identify service, environment, repo/deployment, primary owner, and backup owner.
2. **Describe need:** operations, datasets, tenants, purposes, recipients, frequency, and duration.
3. **Classify data:** subject groups, sensitivity, and impact if leaked/misused.
4. **Verify conditions:** Privacy/Legal and Data Owners assess processing scope per authority.
5. **Design permission policy:** IAM roles, API scopes, field/row filters, network, and keys.
6. **Review/approve:** separate requester from approver for high risk; record justification and owners.
7. **Managed provisioning:** prefer short-lived identities; avoid manual secret copying.
8. **Test:** verify permitted operations and operations that must fail.
9. **Record in inventory:** owner, policy version, environment, expiry, and review triggers.
10. **Operate/revoke:** monitor behavior, rotate/expire credentials, and handle workload-created data.

### 12.2. Account states

| State | Meaning | Controls |
| --- | --- | --- |
| REQUESTED | Access creation proposed | No usable credentials yet |
| UNDER_REVIEW | Data Owner, Security, Privacy reviewing scope | Cannot self-promote to approved |
| PROVISIONED | Identity created with exact scope | Not yet guaranteed eligible to process all data |
| ACTIVE | Approved workload and activity running | Monitoring, expiry/reviews |
| SUSPENDED | Temporarily blocked due to risk, incident, or missing conditions | Stop issuing new tokens; handle live tokens per design |
| ROTATING | Replacing keys/tokens/certs per procedure | Prevent old secrets from lingering beyond window |
| DECOMMISSIONING | Retiring workload and related rights | Halt jobs, revoke, and coordinate data |
| REVOKED | Permissions/identity revoked within scope | Check live tokens/sessions and bypass paths |

### 12.3. Ownership must mean real accountability

Owners verify the workload is still active, purpose still needed, permissions still accurate, incidents handled, and account revoked on retirement. An unmonitored shared mailbox does not prove governance.

### 12.4. When staff or teams change

Developer transfers or contractor exits must not leave "orphaned" service accounts. Technical accounts must bind to **system-owning units**, owner-handoff procedures, and reviews when apps or business roles shift.

## 13. Short-lived credentials and workload identity federation

### 13.1. Why avoid embedding long-lived secrets?

An API key stored in config files or environment variables can leak into CI logs, container images, backups, crash reports, shell history, or repositories. Without expiration, it can be abused outside trusted environments.

**Prefer where supported:** workloads attested via live runtime identity; IAM issues tokens bounded by audience, scope, and time. Short lifetimes reduce exposure windows after leaks, yet **do not replace authorization controls**.

### 13.2. Key claims to validate

| Claim/constraint | Role |
| --- | --- |
| Issuer | Token originates from trusted issuer |
| Audience | Token valid only for intended API/resource |
| Subject/workload identity | Exact workload/repo/namespace or service |
| Scope/permission | Only granted operations |
| Expiration/not-before | Token valid within permitted time window |
| Environment binding | Dev tokens rejected in prod |
| Tenant/resource restriction | Permissions never exceed approved tenant/dataset |
| Proof of possession if applicable | Reduces token replay by other parties |

### 13.3. Federation risks

- Trusting issuer without checking audience.
- Granting every repo branch production deploy rights.
- Assigning a wildcard namespace to all workloads in a cluster.
- Skipping `sub`/repository/environment checks leading to impersonation.
- Logging short-lived tokens while granting them broad scope during their lifetime.
- Sharing one identity between test jobs and production PII jobs.

### 13.4. Certificate and mTLS lifecycles

mTLS helps mutually authenticate services, yet certificates do not describe **data permissions**. Require PKI/trust domains, rotation, expiry, service identification policies, and separate authorization. A service with a valid cert must still be denied when requesting out-of-scope data.

## 14. Managing secrets when systems lack managed identity

Not all legacy systems or vendors support federation. When forced to use API keys, passwords, or key pairs:

- Store in a protected secret manager; never hardcode in source, container images, docs, or shared config files.
- Track owner, scope, review date, and rotation/revocation lifecycle.
- Issue per **application, environment, and activity**, avoiding cross-team sharing.
- Restrict secret read permissions, audit secret access, and scan logs/repos for leaks.
- Never send secrets via plain email/chat; protect provisioning channels.
- Where possible, bind IP/network or extra recipient checks, without treating IP allowlists as authentication.
- Maintain leak-revocation playbooks and verify whether old tokens/sessions stay active.
- Control secret manager backups and who can restore them.

### Scenario: one email-sending key shared across five systems

When leaked, the organization cannot tell which workload used it, struggles to contain the blast radius, and cannot revoke one system without breaking all five. A better design uses **per-service/tenant/scope credentials** (where vendor supports) and per-application auditing. If the vendor lacks support, log the limitation in the vendor risk register and apply compensating controls.

## 15. Runtime authorization and TOCTOU risks

**TOCTOU (time-of-check to time-of-use)** happens when a system checks access at one moment, then executes later after conditions have changed.

### 15.1. Consent example

09:00 — Learner consents to personalized recommendations in a hypothetical scenario. Job is enqueued.

10:00 — Learner withdraws consent.

23:00 — Worker runs the stale job using the 09:00 `GRANTED` snapshot and exports data to a vendor.

**Flaw:** Service account permissions stayed intact, yet **processing conditions** no longer held. A valid IAM token does not solve this.

### 15.2. Handling principles

1. Maintain a source of truth for policies and relevant states with trusted versioning.
2. Consumers check current conditions right before critical side effects.
3. Newer state must never be arbitrarily overwritten by older events.
4. Retries/replays must re-evaluate permissions, purpose, tenant, and recipient.
5. If unverifiable, never fail open on activities lacking confirmed conditions.
6. Do not queue up unpermitted backlogs to "catch up later" once dependencies recover.
7. For tasks with separate obligations like subject rights execution, use matching policies/operations instead of global marketing consent flags.

### 15.3. Account for real-world consistency

Versioning, transactions, policy engines, locks, idempotency, and re-checks can combine per system. A single `if (isAllowed)` at the top of a function does not prevent races before writing data or calling vendors.

## 16. Jobs, queues, and batches: permissions do not travel forever

Workloads pulling queue events may not know who created the event, the original purpose, or whether the subject changed choices. **Never grant workers unrestricted access just because they run internally.**

### 16.1. Metadata to design

| Illustrative field | Purpose | Warning |
| --- | --- | --- |
| event_id | Idempotency and tracing | Does not prove authority |
| tenant_ref | Tenant binding | Never trust client-declared values |
| subject_ref | Subject scope | May still be protected personal data |
| purpose_id | Identifies processing purpose | Must match approved policy |
| operation_id | Distinguishes read, export, delete | Never silently swap operations |
| policy_version | Compare against current decision | Old versions may be invalid |
| created_at/expiry | Message lifetime | Timestamps do not replace legal conditions |
| recipient_ref | Approved destination | Cannot pick arbitrary new endpoints |
| schema_version | Constrains fields and consumers | Prevents new fields leaking out |

### 16.2. Three queue handling principles

**Producers emit only permitted content:** Never clone entire profiles hoping consumers will filter later. Payloads should hold only genuinely needed fields or protected references.

**Consumers hold independent accountability:** Verify producer, tenant, purpose, current processing permissions, and relevant state before reading/exporting further.

**Dead-letter queues also store data:** Require access control, retention, replay checks, logging, and deletion/restriction per case. Never turn DLQs into permanent PII vaults "for debugging".

### 16.3. Idempotency is not enough

Idempotency prevents duplicate execution of an instruction, yet does not prove the instruction stays authorized. An old message with an unused idempotency key can still violate a newer purpose; **verify scope before side effects**.

### 16.4. Transactional outbox is also not enough

Outbox improves reliability between DB writes and event publishing, yet **does not ensure events are eligible for vendors**, handle withdrawals, or clean downstream copies. Policy enforcement and reconciliation remain necessary.

## 17. CI/CD, Dev/Test, and production service accounts

A CI runner reads source code, executes untrusted dependencies, and builds artifacts. If dev runners hold production data read rights or keys, anyone able to edit tests can trigger out-of-purpose production actions.

### Separation principles

| Need | Approach |
| --- | --- |
| Pull request/test | Identity with zero prod access; synthetic data |
| Build artifacts | Minimal registry/artifact permissions; no database credentials |
| Deploy staging | Separate sandbox identities/secrets and tenants |
| Deploy production | Dedicated permissions, risk-gated branches/reviews/approvals |
| Production migrations | Temporary identity with specialized rights, backup/rollback/tests |
| DR drills | Evaluated scope/environment; never use prod dumps as fixtures |
| Vendor sandbox | Separate test keys/recipients; zero real side effects |

### Negative tests to include

- Feature-branch runner tries reading prod secrets: denied.
- Staging service token calls prod API: rejected.
- Deploy identity lacks read access to production PII tables beyond need.
- Tests cannot trigger production SMS/email via config fallbacks.
- Build script tries dumping env vars: zero production secrets present.
- Expired/revoked migration account cannot act past window.

### Watch logs and artifacts

Credentials or personal records can leak into terminals, artifacts, container layers, snapshots, and caches. Enforce secret scanning, lifecycles, and reader scope. Removing a file in a new commit does not erase already-distributed copies.

## 18. Services sharing one credential: why avoid it?

### Scenario

Three microservices `web-api`, `analytics-worker`, and `email-export` share `svc-platform-admin`, holding read/write across all datasets.

| Issue | Consequence |
| --- | --- |
| Indistinguishable callers | Audits cannot tell which service acted |
| Highest privilege shared by all | One bug in a worker exposes the whole system |
| Cannot revoke individually | Disabling a key breaks multiple services at once |
| Shared across environments | Tests can reach real data |
| Merged purposes | New jobs easily exceed purpose using existing rights |
| Hard to tier risk | Incident response cannot scope affected data |

### Improved design

Create distinct identities `svc-web-api-prod`, `svc-analytics-prod`, `svc-email-prod` scoped by operation, resource, tenant, recipient, and conditions. Document owners and approval paths. Restrict workloads to their exact identities via trusted federation/namespaces/bindings.

### Legacy exceptions

If immediate splitting is impossible, prioritize reducing the shared account's permissions, isolating network paths, monitoring endpoints/resources, enforcing service-level authorization, and setting a time-bound migration plan. **Never consider a risk resolved merely by renaming the shared account.**

## 19. Privileged service accounts, break-glass, and separation of duties

Certain tasks require sensitive privileges: schema migrations, backup restores, investigations, large-scope deletions, key management. Never mix them into standing runtime permissions.

### 19.1. Managing privileged access

- Specify exact operations, datasets, and durations needed.
- Separate requester and approver commensurate with risk.
- Use JIT/time-bound grants or short-lived access conditions.
- Plan rollbacks or partial-failure handling.
- Log audit metadata, person/workload, reason, outcome, and case link.
- Auto-revoke upon completion; review remaining effective rights.

### 19.2. Break-glass is not a default shortcut

Emergency mechanisms must be designed **before incidents**, with auth, limits, alerts, owners, and post-use reviews. Never use shared root passwords or backup keys to satisfy daily "quick debug" requests.

### 19.3. Separating duties in DSARs

Someone permitted to create erasure requests should not arbitrarily use a service account to wipe any profile. Workflows need **subject verification, scope/rights/exception review, data-scoped execution, verification, and response** with clear separation.

## 20. Service accounts in DSAR flows

When someone requests access, correction, or deletion, service accounts may coordinate across multiple stores. These are high-impact rights needing **case-bound scope instead of unconditional omnipotence**.

### 20.1. Different functions need different identities/permissions

| Service/operation | Reasonable permissions | Risks to prevent |
| --- | --- | --- |
| DSAR intake | Create case, log timestamps and needed metadata | Dropping requests or over-collecting IDs |
| Identity verification | Assess verification factors via fitting channel | Requester impersonation, leaking others' data |
| Case policy review | Read approved rights/exceptions/retention | Auto-approving out-of-condition requests |
| DSAR export worker | Read exact approved dataset and subject | Including third parties or wrong tenants |
| Correction worker | Modify approved portions | Overwriting others' records |
| Deletion worker | Delete/restrict by dataset and retention | Deleting wrong items, missing downstream |
| Vendor orchestrator | Send instructions to approved recipients | Sending overbroad payloads or wrong vendor |
| Verification worker | Reconcile post-action evidence | Marking COMPLETED on mere ACK |

### 20.2. Case identity does not replace subject rights

A case has a `subject_ref` yet can involve others' data, such as orders involving a buyer and a recipient. Check permissions per request type, data item, field, and recipient. Never return full records merely because the requester holds an ID.

### 20.3. Distinguishing processing statuses

| Status | Proves | Must not infer |
| --- | --- | --- |
| RECEIVED | Request recorded | Authority verified |
| APPROVED_FOR_ACTION | Scope approved | All systems erased/returned |
| EXECUTED | Operation ran at checked target | Copies/vendors finished |
| PARTIAL/UNVERIFIED | Unverified or failed targets remain | Safe to close entire case |
| VERIFIED | Reconciled outputs within scope | Zero unobserved copies exist anywhere |

### 20.4. When dependencies fail

An identity verification outage does not permit auto-exporting data. Still, DSAR intake needs safe capture or fallback channels where fitting so requests are never lost. Workflows must track real statutory deadlines and escalate to owners if delay risks arise.

## 21. Data permissions across retention, deletion, and backup restores

### 21.1. Retention services need narrower rights than admins

A retention worker typically needs to:

- Read approved rules and rule versions.
- Identify due records, scopes, and valid exceptions.
- Execute deletion/restriction on exact datasets and tenants.
- Log minimal results, retry, and report errors.

It **does not get blanket rights to delete all production data** or ignore legal holds. Technical rights must coordinate with retention decisions verified by Product/Data Owners and Privacy/Legal.

### 21.2. Primary DB deletion is not enough

A `DELETE` statement may leave search indexes, caches, data warehouses, event replays, feature stores, exports, logs, vendors, and backups untouched. Service accounts handling each store need dedicated tasks, scopes, and evidence.

### 21.3. Backup restores can resurrect old permissions

Restoring old IAM/policy or DB snapshots can revive erased/restricted data or reactivate revoked service accounts. DR runbooks should include:

1. Assessing snapshots and permitted operational scope.
2. Restoring within appropriate boundaries and rights.
3. Reapplying necessary rights, consent/withdrawal, and retention/deletion decisions.
4. Checking service principals, secrets, keys, and revoked grants.
5. Testing that stale jobs do not trigger out-of-scope processing.
6. Opening services only after verifying required invariants.

### 21.4. Backup accounts hold sensitive permissions

Backup services often need broad read access; therefore restrict write targets, encryption, operation types, restore capabilities, authorized operators, expiry, and audits. Never use backup accounts to serve business APIs or debugging.

## 22. Vendor access and third-party service accounts

### 22.1. Vendors must not receive organization-wide credentials

When vendors call APIs, issue dedicated identities/credentials scoped by **vendor, environment, tenant, and operation** as platform capabilities allow—never share main backend keys or internal admin accounts.

### 22.2. Four mandatory controls to evaluate

| Control | Why |
| --- | --- |
| Authentication and recipient binding | Prevents other vendors/tenants reusing credentials |
| Scope by data, action, and purpose | Blocks exporting or editing data beyond contract |
| Rotation/revocation and expiry | Halts access on incidents or contract termination |
| Audit/reconciliation | Tracks sent requests, executions, and actual recipients |

### 22.3. If vendors use subprocessors

Evaluate data flows, roles, purposes, access, storage locations, rights support, and retention under applicable rules. Never automatically transfer credentials to unassessed subprocessors. Data further shared by vendors must be governed and verified down the accountability chain.

### 22.4. When contracts end

Revoke tokens, cut routes/webhooks, stop export jobs, delete secrets in secret managers per procedure, and check copies plus appropriate data return/deletion instructions. **Revoking a service account does not prove the vendor deleted previously received data.**

## 23. Logging, monitoring, and auditing for non-human identities

Service accounts run automatically and can generate millions of requests; logging full bodies wastes resources and creates new PII risks.

### 23.1. What metadata to log?

| Suggested field | Usefulness | Limitations |
| --- | --- | --- |
| occurred_at | Timeline | Timestamps can still help link individuals |
| workload_ref | Calling workload | Never log credentials |
| environment/tenant_ref | Zone and scope isolation | Authorize audit access by tenant |
| operation_id | Distinguish read, export, delete | Never log payloads |
| dataset_ref/purpose_id | Understand data activity | Label alone never proves legal basis |
| policy_version | Trace decision | Keep policy source and history |
| decision/reason_code | Allow, deny, review | Never leak sensitive data in reasons |
| recipient_ref | Track recipients | Never embed tokenized URLs |
| correlation_ref | Link request–job–vendor | Identifier itself may be linkable data |
| side_effect_status | Execution progress | Never treat ACK as VERIFIED |

### 23.2. Minimal audit example

~~~json
{
  "event": "DATA_ACCESS_DECISION",
  "occurred_at": "2026-11-30T09:00:00+07:00",
  "workload_ref": "svc-course-progress-prod",
  "environment": "production",
  "tenant_ref": "tenant-demo-A",
  "dataset_ref": "DS-LEARN-PROGRESS",
  "operation": "READ_PROGRESS",
  "purpose_id": "P-LEARN",
  "policy_version": "v9",
  "decision": "ALLOW",
  "reason_code": "AUTHORIZED_SCOPE",
  "correlation_ref": "trace-demo-102",
  "recipient_ref": "internal-progress-api",
  "side_effect_status": "EXECUTED"
}
~~~

This is a synthetic record. `*_ref` values, timestamps, and traces can link to individuals; protect with appropriate purpose, read access, safeguards, and retention. Never write `Authorization` headers, access tokens, raw requests/responses, emails, or detailed learning progress to general audit logs.

### 23.3. Key monitoring signals

- Service account accessing a previously unused dataset.
- Staging identity used in production.
- Token originating from unexpected workload/region.
- Role/grant expanded post-deploy without approval.
- Abnormal spikes in `EXPORT` or `DECRYPT`.
- Blocked cross-tenant or out-of-purpose access attempts.
- Long-dormant service account holding high privileges.
- Data transmitted to a recipient/endpoint absent from the data map.
- Credentials leaked in repositories, CI logs, or crash dumps.
- Partial erasure/DSAR executions or stale data replays.

### 23.4. Missing logs do not mean zero processing

During investigations, check whether audits cover **databases, APIs, queues, client-side SDKs, KMS, vendors, and export paths**. A `DENY` event at the API does not prove a browser SDK didn't transmit data to a third party.

## 24. Confused deputy, impersonation, and token misuse

### 24.1. Confused deputy

A service permitted to read all orders accepts a `customerId` parameter from a client. The user should only see their own orders yet swaps the parameter to someone else's. The service account uses its broad access to fetch and return the data.

**Weakness:** The workload authenticated properly yet failed to verify the **originating actor's authority and resource relationship**. Never let services skip authorization simply because they sit on the internal network.

### 24.2. Service impersonation

An attacker spins up a workload sharing a trusted service's name, or steals a token. If IAM bindings rely solely on forgeable `service_name` strings, permissions can be mis-granted.

**Must verify:** issuer, subject, audience, environment, identity binding, token expiry, and resource policies. Display names are not identity proof.

### 24.3. Token replay

An access token leaks into logs or caches; another party replays it before expiry. Mitigate via short lifetimes, exact audiences, scope limits, network/device or proof-of-possession checks where appropriate, log protection, and revocation. Never use short token lifetimes to skip alerting on credential leaks.

### 24.4. Deputy chain across services

~~~mermaid
flowchart LR
    U["Human actor"] --> A["API gateway"]
    A --> B["Service A<br/>identity A"]
    B --> C["Service B<br/>identity B"]
    C --> DB[("Dataset")]
    A -.-> X["Authenticated actor context"]
    X -.-> B
    X -.-> C
~~~

Service B needs to know **which actor/scope authorized the request**, rather than blindly trusting Service A on an allowlist. Depending on architecture, pass delegated tokens, signed authorization contexts, or query a policy server; never blindly forward raw user tokens or let Service A mint arbitrary claims.

### 24.5. When is no human actor needed?

Retention jobs, aggregate metrics, or backups can be **system-initiated operations**. They still need an owner, purpose/conditions, and dedicated technical scope—never becoming "invisible omnipotent users". Never spoof a fake `userId` just to pass authorization middleware.

## 25. Policy-as-code illustration: service account and data access contract

The template below is not tied to a specific IAM tool. It expresses **control intent** and testable conditions, granting no legal rights on its own.

~~~yaml
principal_id: "svc-learning-recommender-prod"
principal_type: "workload_identity"
environment: "production"
service_owner: "Learning Product Platform"
security_owner: "Platform Security"
workload_binding:
  namespace: "learning-prod"
  service_name: "recommendation-worker"
  trusted_issuer_ref: "approved-prod-identity-provider"
  allowed_audiences:
    - "internal-feature-store"
purpose:
  purpose_id: "P-RECOMMEND"
  privacy_review_ref: "pending_real_review"
  condition_policy_ref: "consent_if_applicable"
permissions:
  - operation: "READ_APPROVED_FEATURES"
    dataset_ref: "DS-COURSE-FEATURES"
    allowed_fields:
      - "progress_summary"
      - "selected_interests"
    subject_scope: "authorized_subject"
    tenant_scope: "verified_tenant"
    recipients:
      - "internal-recommendation-service"
    permitted_effects:
      - "compute_recommendation"
    prohibited_effects:
      - "bulk_export"
      - "marketing_profile_without_review"
credential_controls:
  prefer_short_lived_credentials: true
  require_audience_and_subject_validation: true
  prohibit_shared_admin_token: true
  separate_from_staging: true
authorization:
  server_side_enforcement: true
  deny_by_default: true
  require_current_processing_conditions: true
  recheck_before_external_side_effect: true
  versioned_policy: true
data_protection:
  minimize_payload: true
  no_raw_pii_in_logs: true
  approved_storage_only: true
  encryption_and_key_controls: "per_approved_architecture"
lifecycle:
  review_on_owner_change: true
  review_on_new_purpose_or_field: true
  revoke_when_workload_retired: true
  expired_grant_behavior: "DENY"
tests:
  - "wrong_tenant_denied"
  - "unknown_purpose_denied"
  - "unexpected_field_denied"
  - "staging_token_rejected_in_production"
  - "consent_withdrawal_blocks_related_job"
  - "vendor_export_not_allowed"
approval:
  data_owner: "PENDING"
  security: "PENDING"
  privacy_legal: "PENDING"
  deployment_gate: "NOT_APPROVED_FOR_PERSONAL_DATA"
~~~

### How to read the template

- **Principal and workload binding:** Who actually runs under this identity?
- **Permissions:** Which operations, datasets/fields, and tenants/subjects?
- **Purpose:** Which processing activity runs; have rights/conditions been verified?
- **Credential controls:** Can credentials be reused in other environments?
- **Tests:** Is there evidence blocking out-of-scope paths?
- **Approval:** `PENDING` means zero permission to process real personal data within the proposed scope yet.

Even a thorough policy file **does nothing unless wired to enforcement points**. Product/Data Owners/Privacy define and approve relevant conditions; Security/Engineering implement and prove them.

## 26. TypeScript pseudocode: blocking processing by identity, data, and purpose

This pattern illustrates an abstract gate where an authenticated workload is not granted data reads by default. It **does not** replace a threat-modeled, tested implementation.

~~~typescript
type Principal = {
  workloadId: string;
  environment: string;
  verified: boolean;
};

type DataIntent = {
  operation: "READ" | "WRITE" | "EXPORT" | "DELETE";
  tenantRef: string;
  subjectRef: string;
  datasetId: string;
  fields: string[];
  purposeId: string;
  recipientId: string;
  caseRef?: string;
};

type Decision =
  | { kind: "ALLOW"; policyVersion: number }
  | { kind: "DENY"; reason: string }
  | { kind: "REVIEW"; reason: string };

async function decide(
  principal: Principal,
  intent: DataIntent
): Promise<Decision> {
  if (!principal.verified) {
    return { kind: "DENY", reason: "UNVERIFIED_WORKLOAD" };
  }

  const grant = await getCurrentGrantForWorkload(
    principal.workloadId,
    principal.environment
  );
  if (!grant) {
    return { kind: "DENY", reason: "NO_ACTIVE_GRANT" };
  }
  if (!grant.allowsOperationResourceAndFields(intent)) {
    return { kind: "DENY", reason: "OUTSIDE_RESOURCE_SCOPE" };
  }
  if (!await trustedTenantAndSubjectCheck(principal, intent)) {
    return { kind: "DENY", reason: "TENANT_OR_SUBJECT_MISMATCH" };
  }

  const policy = await getApprovedProcessingPolicy(intent.purposeId);
  if (!policy) {
    return { kind: "REVIEW", reason: "POLICY_UNKNOWN" };
  }
  if (!policy.permits(intent)) {
    return { kind: "DENY", reason: "PURPOSE_OR_RECIPIENT_MISMATCH" };
  }
  const conditions = await checkCurrentProcessingConditions(
    policy, intent
  );
  if (conditions !== "SATISFIED") {
    return {
      kind: conditions === "UNAVAILABLE" ? "REVIEW" : "DENY",
      reason: "PROCESSING_CONDITIONS_NOT_SATISFIED"
    };
  }

  return { kind: "ALLOW", policyVersion: policy.version };
}

async function perform(
  principal: Principal,
  intent: DataIntent
) {
  let decision: Decision;
  try {
    decision = await decide(principal, intent);
  } catch {
    decision = { kind: "REVIEW", reason: "DEPENDENCY_FAILURE" };
  }
  auditDecisionMetadataOnly(principal, intent, decision);
  if (decision.kind !== "ALLOW") {
    return { status: "NOT_EXECUTED" };
  }

  // Real systems must handle race/TOCTOU at side-effect execution.
  // Recheck or transaction/version binding is required.
  return executeScopedWithVersionCheck(
    principal, intent, decision.policyVersion
  );
}
~~~

### Points to review before production

| Control | Issue if omitted |
| --- | --- |
| Token signature/issuer/audience | Others can impersonate workload |
| Server-side tenant/subject binding | Reading or deleting wrong person |
| Resource/field allowlists | Over-reading or over-transmitting data |
| Purpose/condition check | Out-of-purpose processing despite technical rights |
| Policy and choice versions | Stale jobs override newer states |
| Transaction/recheck near side effect | Permissions change between check and use |
| Recipient authorization | Exporting to wrong vendor |
| Idempotency/replay control | Duplicate jobs or old events trigger side effects |
| Safe error handling | Errors leak data or fail open |
| Tests/audits | No proof controls actually work |

**Example limits:** Lacks schema validation, cryptographic verification, trust bootstrapping, rate limiting, row/column implementation, real transactions, representative checks, retention/exception logic, and legal specifics. Never copy-paste as a complete authorization system.

## 27. Incident response when a service account is compromised or misused

### 27.1. Signals

- Service identity calls APIs from unusual locations/networks.
- A small workload suddenly exports numerous datasets or bulk objects.
- Tokens/API keys appear in repositories or logs.
- `Decrypt` calls occur on keys unrelated to normal activity.
- Service account accesses sensitive data without corresponding tasks.
- Old credentials continue working after workload retirement.
- Vendor tokens called from unapproved endpoints or tenants.

### 27.2. Response process

1. **Triage:** Verify alert source, account type, scope, permission tier, and potentially affected data.
2. **Containment:** Restrict/revoke credentials or grants per risk plan; avoid granting uncontrolled temporary access.
3. **Collect minimal evidence:** Timeline, identity, resources, actions, recipients, policy version, outcomes, and blind spots.
4. **Assess blast radius:** IAM roles, shared service accounts, copied secrets, active sessions, downstream vendors.
5. **Inspect personal data impact:** Subject groups, data categories, accessibility vs confirmed disclosure, verified facts.
6. **Coordinate Privacy/Legal:** Evaluate impacts, statutory reporting/notification obligations, and applicable deadlines.
7. **Remediate root cause:** Fix permissions, identity bindings, code, secret handling, egress, and monitoring.
8. **Controlled recovery:** Issue properly scoped new credentials, inspect stale jobs/messages, and add regression tests.
9. **Close and monitor:** Document resolved items, unknowns, owners, and review dates.

### 27.3. Never arbitrarily delete investigation evidence

Revoking keys or deleting secrets may need speed, yet investigation logs and evidence must be retained via authorized procedures, minimally scoped and access-controlled. Never paste entire personal profiles into chat channels "to prove data was read".

### 27.4. Rotation does not undo prior impact

Rotating keys does not pull back already-exported data. Assess requests prior to rotation, recipients, downstream copies, and whether external parties hold the data. Coordinate with vendors and incident/rights workflows where needed.

## 28. Case study A — Analytics service account exceeds purpose

### Context

An EdTech platform uses `svc-learning-analytics` to compute course completion rates. It holds a token reading `users`, `course_progress`, `support_tickets`, and `payments` because developers initially wanted to "avoid permission errors". Later, an analyst uses the same service account to export data to an external AI tool to predict dropout risk.

### 28.1. Risks

| Weakness | Potential consequence |
| --- | --- |
| Schema-wide `SELECT` | Pulls unneeded data for analytics |
| Shared identity | Cannot distinguish which pipeline created export |
| Missing purpose gate | Predictive/AI activity runs without review |
| Missing recipient allowlist | Data leaves to unassessed external service |
| Audits log only `svc-learning-analytics` | Hard to identify real actor and job |
| Support ticket data included | Sensitive/third-party data enters model |

### 28.2. Improved design

1. Data Owner confirms truly needed analytics output: completion rates by course and time.
2. Privacy/Legal assess proposed prediction/AI training separately if pursued.
3. Engineering creates minimal-field views/aggregates for `svc-course-metrics`.
4. Identity `svc-model-experiment` (if pursued) cannot touch real data before review and matching conditions.
5. Egress allowlists and vendor credentials are controlled per operation.
6. Logs capture workload/job refs, purpose, dataset, and recipient without raw PII.
7. Audit/remediate prior exports per appropriate procedures.

### 28.3. Tests

- `svc-course-metrics` cannot `SELECT` ticket or payment tables.
- Changing `purpose_id` cannot unlock other data.
- No analytics token can call the AI vendor export.
- Aggregate data blocks small-group queries if re-identification risks remain unaddressed.
- Audits identify which job attempted forbidden reads without storing learner profiles.

### Lesson

**Business processing rights must be narrower than database connectivity.** A technical service can run with a valid token yet the wrong purpose.

## 29. Case study B — Multi-tenant SaaS confused deputy bug

### Context

A reporting export API serves Schools A and B. `svc-report-export` can read the entire database. The frontend passes `tenantId` and `studentId` in requests. The backend trusts client `tenantId`, checking only that the caller logged in.

A Tenant A user sends a request with `tenantId=B` and a guessable `studentId`. The API uses its service account to pull B's record and package the report.

### Analysis

| Layer | Present | Missing |
| --- | --- | --- |
| Authentication | User logged in and service holds valid token | Does not prove user–Tenant B relationship |
| Authorization | Service has `SELECT` | No subject/tenant binding |
| Data scope | `studentId` provided | Does not bind resource to authorized person |
| Export | File generation exists | Does not restrict data or recipient scope |
| Logging | Logs request success | May miss cross-tenant mix-up |

### Remediation plan

1. Resolve actor's tenant from authoritative context, never taking arbitrary tenants from requests.
2. Check actor–student relationship or instructor role within the authorized tenant.
3. Database/API enforce tenant/row/field policies instead of relying on an omnipotent service account.
4. Export account lacks excess schema/admin rights.
5. Export files have TTL, protected download paths, and only approved data.
6. Negative tests cover wrong tenant, matching ID across tenants, direct APIs, and forged roles.
7. Investigate any generated exports if live leaks occurred.

### Key test

Create `student-demo-1007` in both Tenants A and B. User A can export A's data, yet every request targeting B must **never read/return B's data**. Use synthetic data to avoid risk during testing.

## 30. Case study C — CI token abused to read production

### Context

A shared CI runner handles both builds and deploys. For convenience, a token reading the production database is attached to every job. A pull request from a test branch contains a script printing environment variables and querying the `customers` table.

### Hazard

Anyone able to modify test scripts indirectly gains production permissions. Tokens can leak through artifacts, caches, or logs; personal data can be read even inside a private repository.

### Controls

| Area | Safeguard |
| --- | --- |
| PR runner | Zero production credentials; runs under separate identity |
| Deployment | Only approved branches/approvals receive scoped deploy identity |
| Database | Runtime/deploy use distinct rights; no CI `SELECT *` on PII |
| Build logs/artifacts | Zero secrets; scanning and retention |
| Tokens | Audience, TTL, workload identity binding, revocation |
| Monitoring | Alert on data requests from CI or unexpected locations |
| Incident | Revoke, inspect scope and potentially accessed data |

### Expected outcome

A PR cannot read production secrets even if code explicitly tries to dump them; an approved deploy job cannot automatically read customer profiles; access evidence and rights are managed per workload.

## 31. Case study D — DSAR deletion worker scope failure

### Context

A deletion request system uses `svc-deletion` with delete rights across all tenants. When a case requests erasing one individual's marketing profile, the worker reads a tenant-less `subject_id` and issues deletions across all sources containing that ID. Two different tenants share the same internal ID.

### What can go wrong

- Wrongfully deleting records belonging to someone who never asked.
- Deleting financial/legal records subject to valid retention obligations.
- Deleting datasets outside the marketing purpose.
- Treating vendor ACK as VERIFIED.
- Worker retries amplify scope errors.

### Improvements

1. Cases require verified identity/representative and approved scope.
2. Use subject references bound to tenants and authoritative data lineage.
3. Worker rights cover exact datasets/operations, never database root.
4. Bind request ID, policy version, exceptions, and idempotency.
5. Add dry-run/preview metadata and guardrails for irreversible actions where fitting.
6. Distinguish data deletion, processing restriction, and valid retention per record.
7. Track per-downstream and vendor outcomes; never auto-close cases.
8. Test wrong-subject, wrong-tenant, duplicate, partial failure, and restores.

### Lesson

**Deletion permissions can be just as consequential as read permissions.** Service accounts executing subject rights must be scoped precisely by case, never granted sweeping rights merely because the workflow's goal is protecting rights.

## 32. Test matrix for service accounts and data permissions

A solid test suite proves not only that a service works when authorized, but also that **it cannot process out-of-scope data during errors, spoofing, or misconfigurations**.

| Code | Test scenario | Expected result |
| --- | --- | --- |
| SA-01 | Valid workload identity and permitted operation | Operates only on approved dataset/fields/tenant |
| SA-02 | Missing or forged token | Denied without leaking data |
| SA-03 | Expired token | Denied; never auto-renewed with unapproved secrets |
| SA-04 | Token from different issuer | Denied |
| SA-05 | Token with wrong audience | Denied despite valid signature |
| SA-06 | Staging token calls prod API | Denied |
| SA-07 | Service alters environment claim without authority | Cannot bypass binding |
| SA-08 | Service lacks permission for a dataset | Cannot read it, even via alternate API |
| SA-09 | Read-only service attempts UPDATE/DELETE | Denied |
| SA-10 | Service reads columns outside allowlist | Never returned or logged |
| SA-11 | Service authorized for one tenant tries another | Denied |
| SA-12 | User A uses service API to read B's profile | Denied by actor–subject authorization |
| SA-13 | Caller injects different `purpose_id` | Grants no new permissions |
| SA-14 | Unapproved purpose | BLOCK/REVIEW; no side effect executed |
| SA-15 | Consent UNKNOWN for consent-required activity | Activity not processed |
| SA-16 | Consent WITHDRAWN post-enqueue | Consumer re-checks and halts out-of-scope execution |
| SA-17 | Late stale GRANTED event arrives | Never reverses newer state |
| SA-18 | Queue replays expired-TTL message | Causes no policy-violating side effect |
| SA-19 | Worker encounters policy service timeout | Never fails open on unverified data |
| SA-20 | API calls unapproved recipient/vendor | No data exported |
| SA-21 | Forged vendor webhook | Updates no state and executes no commands |
| SA-22 | Service account calls different KMS key | Decrypt denied |
| SA-23 | Pull request CI runner reads prod secret | Zero access |
| SA-24 | Key revoked while session active | Revocation/mitigation path verified per design |
| SA-25 | Role grant expanded without approval | Drift detected and blocked per workflow |
| SA-26 | Migration job uses runtime identity | Lacks DDL/admin outside scope |
| SA-27 | Retention worker tries deleting legal-hold record | Does not delete against verified hold |
| SA-28 | DSAR worker uses tenant-less subject ID | Never acts on wrong person |
| SA-29 | Vendor returns ACK for deletion | Not marked VERIFIED |
| SA-30 | Primary delete finishes while search index errors | Logged PARTIAL and retried within scope |
| SA-31 | Restored snapshot holds old roles/tokens | Does not revive revoked permissions out of condition |
| SA-32 | Decommissioned service retains credentials | Discovered/reviewed/disabled per lifecycle |
| SA-33 | Error handler prints request/token | Secrets/PII absent from logs |
| SA-34 | Compromised service tries assuming another service's identity | Identity binding and scoped rights block escalation |
| SA-35 | Identical resource IDs across two tenants | Never reads/deletes wrong tenant's data |
| SA-36 | Offboarded vendor credential revoked | Zero ongoing API/export actions |

### Effective observability

| Control point | Evidence to look for |
| --- | --- |
| IAM/identity provider | Grants, issuance, issuer/audience/subject, expiry |
| API gateway | Verified caller and scope, allow/deny decisions |
| Database | Resources/rows/columns accessed during tests |
| Queue/worker | Event versions, retries, side effects executed or blocked |
| KMS/secrets | Keys granted/read/decrypted by exact identity |
| Vendor | Recipient, payload/operation, ACK, and outcome |
| Audit/logging | Decision/outcome metadata without raw PII |
| DR/restore | Grants and deleted/restricted data not wrongfully revived |

Never conclude "no access occurred" just because one app log recorded no event. Assess audit coverage and all places where side effects can happen. Tests should use **synthetic data, mock tenants, and test identities** whenever possible without putting real users at risk.

## 33. Governing drift, orphaned rights, and periodic reviews

Permissions right initially can become overbroad as features, owners, and data flows evolve.

### 33.1. Review triggers

- Service adds APIs, data fields, datasets, tenants, or purposes.
- Workload migrates to a new environment or integrates a vendor.
- Organization adds a subprocessor or storage/access region.
- Owners change, or services split/merge.
- Policies, processing conditions, or subject rights change.
- Feature starts AI training, profiling, or new analytics.
- Incidents, token leaks, privilege escalations, or anomalous exports occur.
- Service retires, vendor contract ends, or databases change.

### 33.2. Orphaned permissions

A service account with no owner and no recorded activity still holding `SELECT` or `DECRYPT` is a hazard. Maintain discovery and validation before revocation to avoid breaking critical services, yet **never leave permissions indefinitely simply because tracing owners is hard**.

### 33.3. Three review questions to separate

1. **Is it truly still used?** Check deployments, jobs, logs, and owners.
2. **Does use match approved activities?** Compare data map, purpose, datasets, recipients, and actual access.
3. **Can permissions be tightened?** Split roles, remove DDL/admin, restrict rows/fields, time, regions, or identities.

### 33.4. Review expiration policy

Do not force one fixed cadence onto every account without organizational basis. Tier by risk and event triggers; accounts holding mass-PII export or decrypt rights need deeper scrutiny than accounts reading non-sensitive metadata.

## 34. RACI: who is accountable for service accounts?

**R = Responsible; A = Accountable; C = Consulted; I = Informed.** Illustrative table; split distinct decisions so each has one clear A matching organizational structure.

| Activity | Product/Data Owner | Privacy/Legal | Security/IAM | Engineering/Data | SRE/Platform | QA/Ops |
| --- | --- | --- | --- | --- | --- | --- |
| Purpose and needed data | A/R | C | C | C | I | I |
| Statutory basis/condition review | C | A/R | C | C | I | I |
| Define data permission matrix | A on need | C | C/Reviewer | R | C | I |
| Design IAM/identity standards | C | C | A/R | R integration | R infra | I |
| Create workload identity and role binding | I | I | C/Reviewer | R service side | A/R provisioning | I |
| Implement API/row/field/tenant authz | C | C | C/Reviewer | A/R | C | R testing |
| Design purpose/choice policy gates | A on need | C/A on conditions | C | R | C | R testing |
| Control keys/secrets and CI/CD | I | I | A on security reqs | R using secrets | R platform enforcement | C |
| Govern DSAR cases/exceptions | C | A on scope decision | C | R implementation | R infra | R operations |
| Detect/triage credential incidents | I | C | A/R technical | R support | R support | C |
| Decide notification obligations | C | A/R | C supply evidence | I | I | I |
| Revoke retired service | A confirm no longer needed | C if rights impacted | C/Reviewer | R fix dependencies | A/R revoke | R verify |

### Avoiding role confusion

- **Data Owner/Product** defines features, datasets, and business access needs.
- **Privacy/Legal** assesses bases, purposes, transparency, rights, and exceptions.
- **Security/IAM** sets least-privilege standards, identity rules, and evaluates controls.
- **Engineering/Data** implements authorization and checks where data is actually processed.
- **SRE/Platform** operates credentials, policy bindings, networks, secrets, and monitoring.
- **QA/Ops** tests and tracks results/unverified gaps.

Small organizations may combine executors, yet must keep clear **who proposes, who approves, and who verifies**, especially for export, admin, or decrypt permissions.

## 35. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sharing one admin account across microservices | One flaw exposes the whole system | Separate identities per workload/purpose/env |
| Granting `SELECT *` to avoid errors | Reads excess data, widens blast radius | Views, column/row policies, resource scopes |
| Assuming MFA/managed identity achieves privacy | Neglects purpose and data minimization | Processing policies + business authorization |
| Trusting client-sent `tenantId` | IDOR/BOLA and cross-tenant leaks | Server-side trusted tenant/subject context |
| Blocking only in frontend | Workers/APIs still act improperly | Enforce at read/export/write/delete points |
| Accepting arbitrary client `purpose_id` | Secondary use out of condition | Approved purpose policies, bound per service |
| Tokens lacking audience or proper expiry | Tokens replayed against other APIs | Issuer/audience/TTL/scopes and binding |
| Using prod secrets in dev CI | Test code reads real data | Separate identities/secrets; zero prod rights in PRs |
| Hardcoding keys in images/repos | Hard to revoke, leaks widely | Secret managers/federation and scanners |
| Rotating secrets only after confirmed leak | Long exposure window | Risk-based rotation/revocation lifecycles |
| Worker relies on stale consent cache | Out-of-scope processing post-withdrawal | Recheck at side effects and monotonic versions |
| Allowing unconditional DLQ replay | Resurrects erased/restricted profiles | Check purpose/tenant/TTL/version on replay |
| Running app as database root | Holds DDL and full read/delete | Separate runtime/migration/backup identities |
| Auditing APIs while skipping direct DB paths | Missing access evidence | Audit coverage across real data paths |
| Logging tokens/request bodies on errors | Secret and PII leaks in logs | Structured metadata, redaction, canary tests |
| Vendor uses backend's credentials | Lacks accountability split and revocation | Vendor-specific limited scopes |
| Rotating key and assuming zero exposure | Exported data stays at recipients | Assess blast radius and downstream |
| Deleting by `subject_id` without tenant | Deletes wrong person | Scoped case authorization and tenant binding |
| RLS relying on forgeable session context | Row restriction bypassed | Trusted session binding, pool and admin tests |
| Backup restore revives old permissions | Revoked accounts become active again | Restore guards for IAM/policies/secrets |
| Role reviews rely solely on owner sign-off | Unchecked against actual access | Audits, negative tests, and data maps |
| Retired service retains permissions | Orphaned privilege accumulation | Discovery, owners, decommissioning, revocation |

## 36. Practical exercises

### Exercise A — Designing permissions for a study reminder service

A learning platform wants to send reminders for enrolled schedules. The worker needs an appropriate contact and schedule ID—not exam scores, date of birth, or support notes. The email vendor separates sandbox and production.

**Requirements:**

1. Define service account, owner, workload binding, credentials, and environment.
2. List permitted actions, fields, datasets, subjects/tenants, and recipients.
3. Distinguish service notices from marketing; note conditions needing Privacy/Legal verification.
4. Write negative tests for excess field export, wrong tenant, and staging tokens.
5. Design minimal logging and credential/vendor offboarding.

*Hint:* A service permitted to send reminders does not need `SELECT *` on learner profiles.

### Exercise B — Analytics worker uses an overbroad role

`svc-analytics` can read the entire CRM and data warehouse, including health data and support tickets. Its real job only needs course completion headcounts.

**Requirements:** Propose aggregate views, a new role, field/tenant policies, analyst read rights, and a plan to tighten permissions without breaking reports. Note risks if Data wants to feed additional datasets into a model.

*Hint:* Reduce data granularity and separate purposes; least-privilege roles limit damage when queries or apps err.

### Exercise C — Multi-tenant API authorization

User A belongs to Tenant A; an API service can read all records. The user modifies `tenantId` and `recordId` to point to Tenant B.

**Requirements:** Diagram the authentication/delegated context flow, identify authoritative tenant sources, design row/field policies, and write six negative tests. Explain why a valid service token is insufficient.

*Hint:* Test identical record IDs across two tenants using synthetic data; verify actor–resource relationships server-side.

### Exercise D — Handling consent after job enqueue

An advertising job enters the queue at 09:00 under GRANTED version 8; the learner withdraws consent at 10:00 (WITHDRAWN version 9); the worker runs at 23:00.

**Requirements:** Design source of truth, version logic, consumer re-checks, idempotency, policy-service timeout behavior, and audit outcomes. Explain why service account permissions do not decide event dispatch alone.

*Hint:* Never replay stale snapshots when current processing conditions cease; avoid blocking independent validly based functions.

### Exercise E — Production credential appears in CI logs

A production access token for `svc-payment` appears in PR runner logs. It is unknown whether the token was used; its scope reads certain order details.

**Requirements:** Write a containment plan, rotation/revocation steps, session/log/downstream checks, assessment of potentially affected data, Security/Privacy/Legal coordination, and recurrence prevention.

*Hint:* Never claim zero exposure merely due to incomplete access logs. Never paste real tokens into incident reports.

### Exercise F — DSAR worker deletes wrong profile

Two tenants share the same internal `subject_id`. The worker receives an ad-profile deletion case in Tenant A without binding tenant, while its role allows `DELETE` on any dataset.

**Requirements:** Design case-scoped bounds, operation and dataset limits, valid-retention exceptions, verification steps, and vendor/index error handling. Write tests for wrong tenant, duplicates, stale policy, and restores.

*Hint:* Deletion is a high-stakes right needing precision; never close cases on a single vendor ACK.

### Exercise G — Vendor contract ended while service token remains live

A BI vendor is no longer used. Their API token can still read export data, webhooks remain active, and copies remain in their warehouse.

**Requirements:** Build a checklist to revoke identities, keys, routes, rights, and handle data return/deletion and evidence; separate Security/IAM duties from Vendor Management/Privacy duties.

*Hint:* Revoking tokens does not erase data already exported to the vendor; run lifecycle-based offboarding.

### Self-assessment rubric

Score each criterion **0 = absent; 1 = describable; 2 = conditions, owners, and verifiable evidence present**.

| Criterion | Evidence for level 2 |
| --- | --- |
| Workload identity | Verifies caller, issuer/audience/environment, and lifecycle |
| Data permissions | Minimal action/resource/field/tenant/subject |
| Purpose and conditions | Does not equate IAM with processing rights; proper role reviews |
| Operational safety | CI/secrets/queues/vendors/backups leave no bypass paths |
| Tests and evidence | Negative tests at side-effect points and minimal audits |
| Rights and incidents | DSAR, retention, revocation/investigations have owners and real outcomes |

Suggested self-study target: **10/12 points**; not a compliance certification or complete security audit.

## 37. Pre-grant checklist for service accounts

### Identity and approval

- [ ] Service/workload has primary owner, backup owner, environment, and clear purpose.
- [ ] Data inventory, datasets, subject groups, and access scopes documented.
- [ ] Data Owner confirms need; Privacy/Legal review processing conditions when needed.
- [ ] IAM/roles/policies reviewed by authorized approvers.
- [ ] Avoid using shared admin/human identities instead of workload identities whenever possible.
- [ ] Credentials carry appropriate scope, audience, TTL, and trust bindings.
- [ ] Prod and dev/test use separate identities/secrets.

### Permissions and data plane

- [ ] Actions include only genuinely needed READ/WRITE/EXPORT/DELETE/DECRYPT.
- [ ] Resources, schemas, object prefixes, and fields are constrained.
- [ ] Tenants, subjects, relationships, and recipients verified from trusted sources.
- [ ] Never trust client-declared `purpose_id`, `tenantId`, `userId`, or roles.
- [ ] Authorization enforced at API/database/queue/storage layers as appropriate.
- [ ] Services hold no unneeded admin/DDL privileges.
- [ ] Processing conditions evaluated independently from technical permissions.
- [ ] Policies exist for consent/purpose changes, stale messages, and policy-service outages.

### Lifecycle and protection

- [ ] Tokens/secrets absent from source, logs, images, artifacts, or chats.
- [ ] Rotation, expiry, revocation, and leak playbooks exist.
- [ ] No orphaned permissions after retirement, owner transfer, or vendor switch.
- [ ] Queues, DLQs, logs, warehouses, feature stores, and backups included in data maps.
- [ ] DSAR, retention, and deletion use case/dataset scopes and per-system tracking.
- [ ] Restores do not wrongfully revive revoked grants/credentials.
- [ ] Plans cover both credentials and residual data when vendors offboard.

### Testing and operations

- [ ] Positive tests for allowed functions and negative tests for wrong tenant/field/operation.
- [ ] Tested wrong-issuer/audience, expired, and cross-environment tokens.
- [ ] Tested IAM/policy dependency failures and scoped deny/review behavior.
- [ ] Audits log identity, operation, resource, reason, outcome without raw PII.
- [ ] Alerts detect grant drift, abnormal exports/decrypts, and credential leaks.
- [ ] Owners and review dates assigned for residual risks.
- [ ] Changes in fields, purposes, vendors, workloads, or policies trigger re-evaluation.

### Mandatory traceability chain

An independent reviewer should be able to pick any `svc-*` and trace:

**Workload/owner → trusted identity → grant → action/resource/field → tenant/subject → purpose/condition → enforcement point → logs/tests → downstream data → revocation/expiry → accountable owner**.

If any link is missing, status must be **unverified or requiring remediation**, never marked PASS just because the account name contains `secure`.

## 38. Self-check questions

1. Why does an authenticated service account not automatically get permission to read all data?
2. How do workload identities, service accounts, API keys, and access tokens differ?
3. What are the six dimensions of a complete data grant?
4. When is RBAC enough, and when are ABAC/ReBAC or purpose policies needed?
5. How does an API service with global DB read access risk becoming a confused deputy?
6. Why doesn't a client-sent `tenantId` prove authorization?
7. Under what conditions can row-level security be bypassed?
8. Does managed identity replace the least privilege principle?
9. Why do token issuer, audience, subject, and TTL matter?
10. Why should runtime roles and migration roles be separated?
11. How does granting `DECRYPT` across all keys increase risk?
12. When must a job queue re-check processing conditions?
13. Can a stale GRANTED snapshot be reused after withdrawal?
14. What do idempotency and transactional outbox solve, and what do they leave unsolved?
15. Why shouldn't CI pull requests hold production secret read access?
16. How do shared service accounts make data leak investigations harder?
17. What distinguishes DSAR intake worker permissions from deletion worker permissions?
18. When a vendor API returns 202, what conclusion is appropriate?
19. Why can restoring a backup revive both stale data and revoked grants?
20. When a secret leaks, why isn't rotation alone enough to conclude zero impact?
21. Which data must audit logs avoid writing, and why can metadata still link to people?
22. Which events must trigger a service account review?
23. Why doesn't a service account sitting unused for three months prove safety?
24. How are Product/Data Owner, Privacy/Legal, Security/IAM, and Engineering roles divided?

**Answer guide:** Service account permissions govern a workload's actions on specific operations/resources, not replacing business authorization or processing conditions. Identities must be verified, permissions narrowed by data and tenant, policies aligned to purpose, and re-checks run before side effects when conditions can shift. Short-lived credentials and rotation reduce exposure yet never compensate for excess admin privileges. DSAR/delete/retention require scopes bound to valid decisions and downstream verification. Minimal audit metadata supports investigations, yet never confirms claims beyond what was actually observed.

## 39. References and further reading

1. **NIST SP 800-53 — Security and Privacy Controls for Information Systems and Organizations:** reference Access Control, Identification and Authentication, Audit and Accountability, and system governance families: [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).
2. **NIST SP 800-63 — Digital Identity Guidelines:** source for authentication and identity management principles, applying relevant portions to workload/user identities: [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/).
3. **OAuth 2.0 and related RFCs:** concepts of access tokens, scopes, audiences, authorization, and token risks; rely on standard/vetted implementations instead of rolling custom token protocols: [OAuth 2.0 RFC 6749](https://www.rfc-editor.org/rfc/rfc6749) and [Bearer Token RFC 6750](https://www.rfc-editor.org/rfc/rfc6750).
4. **OWASP Cheat Sheet Series:** guidance on access control, authentication, secrets management, logging, API security, and error handling: [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/).
5. **NIST Privacy Framework:** privacy risk governance across processing lifecycles, useful for designing purpose and accountability: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
6. **Regulation (EU) 2016/679 (GDPR):** reference Article 5 on processing principles, Article 25 on data protection by design and default, Article 32 on security of processing, plus provisions on rights, processors, and transfers where relevant: [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
7. **Vietnam's Personal Data Protection Law and effective implementing regulations:** whenever service accounts process real people's data, verify current rules by activity, role, purpose, rights, and processing scope; consult official portals at [Government Legal Portal](https://vanban.chinhphu.vn/) and [Official Gazette](https://congbao.chinhphu.vn/).

**How to apply:** Technical standards guide building IAM/API/database policies, yet do not decide purposes, rights, or processing bases on their own. Verify document versions, system configurations, and applicable laws at deployment time; examples here are educational and require review before production use.

## 40. Takeaways and next steps

**A service account is a workload's identity, not a blanket license to read, write, export, or delete everything in the system.** Safe data permissions bind to the right principal, action, resource, tenant/subject, purpose, conditions, and timeframe; enforced where operations truly execute, with minimal logs and revocation capability.

On your next project, pick **one service account currently reading personal data**, map its six-dimensional matrix, trace boundaries from workload to DB/queue/vendor, strip at least **three excess permissions**, write **five negative tests**, and simulate **one revoked token plus one job running after processing conditions change**. When you prove the service cannot exceed scope even during failures, misused credentials, or replayed jobs, you turn *Privacy by Design* into **verifiable data access controls for service accounts**.
