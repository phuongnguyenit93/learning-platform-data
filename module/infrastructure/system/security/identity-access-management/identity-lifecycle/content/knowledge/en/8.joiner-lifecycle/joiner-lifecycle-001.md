# What Is a Joiner in the IAM Identity Lifecycle?

## 1. The Joiner Concept

**Joiner** is the phase in which a new individual or subject **begins a valid relationship with an organization or is first permitted to access a system scope**. In the **Joiner–Mover–Leaver (JML)** identity lifecycle model, Joiner focuses on verifying the newcomer, establishing a digital identity, creating or linking accounts, and granting **initial access appropriate to job needs**.

For employees, Joiner is typically triggered by a hiring event or contract start. For contractors, consultants, interns, or partners, the event source may come from a **contract management system** or an internal *sponsor*. Joiner is not synonymous with merely a single "create user" operation on a system.

Fundamental Joiner questions include:

- **Who** is about to join and which source confirms that relationship?
- **Has the identity been verified to an appropriate level?**
- **When** does the relationship or access take effect?
- **Which accounts** need to be created or linked?
- **What is that person allowed to do**, in which applications and data, and under which policy?
- **Who approves** additional access and **how is it verified** that permissions have been granted correctly?
- **What happens** if the start date changes, the contract is cancelled, or provisioning fails?

The goal is to enable newcomers to work at the right time while maintaining **least privilege** and ensuring access grants remain traceable.

### 1.1. Joiner in the JML Picture

| Phase | Common Business Signals | Access Objectives |
|---|---|---|
| **Joiner** — onboarding | Hiring, contract start, approved project participation | Verify identity; create accounts; grant required access |
| **Mover** — change | Transferring department, role, project, or changing contract scope | Recalculate access; grant new access; revoke old access |
| **Leaver** — offboarding | Resignation, contract expiration, end of collaboration | Disable access, revoke sessions/tokens and residual access |

JML is an **event-processing** model. A person can be a first-time Joiner, become a Mover multiple times, leave, and later be rehired. Therefore, the system needs a stable identifier and clear rules for **rehire**, without assuming that every onboarding event is always a completely new person.

### 1.2. Identity, Account, and Entitlement Are Three Distinct Layers

- **Identity:** the record representing the person or subject in the IAM management system.
- **Account:** the technical entity used to access an IdP or application; one identity may correspond to multiple accounts.
- **Entitlement:** specific access capabilities such as reading documents, viewing reports, creating requests, or administering resources.

For example, an employee has one **worker ID** in the HRIS, one IAM identity, one account in the **Identity Provider (IdP)**, and several application accounts. Creating the IdP account does not mean all permissions in target applications already exist; conversely, it cannot be assumed that a person is allowed to use every resource simply because they logged in successfully.

## 2. Which Events Trigger Joiner?

In organizations with HR systems, the process may start from an **approved contract**, **pre-onboarding**, or **work start date** event, depending on policy.

| Scenario | Typical Authoritative Source | Points to Verify |
|---|---|---|
| New employee | HRIS/HCM or confirmed recruiting workflow | Worker ID, contract type, effective date, manager |
| Employee transferring from another legal entity | HRIS of the respective entities and identity transition rules | Is it the same person? How are old accounts/permissions handled? |
| Intern | HRIS or internship program system | Term, supervisor, scope of work |
| Contractor | Contract/VMS system and designated sponsor | Partner company, contract, expiration date, and owner |
| Project partner | Partner management system or approved invitation | Resource scope, tenant boundary, collaboration duration |
| Rehired employee | HRIS and historical record reconciliation process | Match the right person and do not auto-restore old permissions |

An **authoritative source** is a source designated by the organization as having authority to publish that type of data or event. HRIS may be the authoritative source for the work start date, but it is not necessarily the authoritative source for **system administration privileges**; administrative privileges usually require separate approval from the system owner and the security team.

An event indicating "HR record created" does not necessarily mean "allowed to log in immediately." It is necessary to distinguish **recording time**, **effective start date**, and **access provisioning time**.

## 3. Important States in Joiner

A Joiner can pass through several states before the user actually begins working.

| Illustrative Business State | Meaning | Corresponding IAM Action |
|---|---|---|
| `REQUESTED` | An onboarding request exists but is not yet fully confirmed | Check conditions; do not grant business access yet |
| `APPROVED` | Employment/collaboration relationship is approved | Create provisioning plan, wait for valid effective time |
| `PREPROVISIONED` | Accounts are prepared in advance | IdP profile may be created while keeping an access-blocking policy |
| `PENDING_PROOFING` | Identity not yet sufficiently verified | Wait for verification or handle exception |
| `PENDING_ENTITLEMENT_APPROVAL` | Additional permissions not yet approved | Grant only policy-allowed baseline permissions |
| `ACTIVATION_READY` | Eligible but not yet time to activate | Schedule according to effective milestone and policy |
| `ACTIVE` | Identity and required permissions are ready | Allow access according to RBAC/ABAC |
| `PROVISIONING_FAILED` | One or more target systems failed to process | Retry, alert, and do not claim completion |
| `CANCELLED` | Onboarding event was cancelled | Lock/cancel preparations, revoke any created permissions |

This is an **illustrative set of states**, not a mandatory schema for every product. Many systems separate the states of the HR profile, the IdP account, and individual entitlements. For instance, if a Joiner event is `APPROVED` but the target application has not yet created the account, **access is not ready**.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: HR / sponsor confirms
    REQUESTED --> CANCELLED: Onboarding cancelled
    APPROVED --> PREPROVISIONED: Prepare identity / account
    APPROVED --> CANCELLED: Contract cancelled
    PREPROVISIONED --> PENDING_PROOFING: Insufficient verification
    PENDING_PROOFING --> ACTIVATION_READY: Verification and approvals passed
    PREPROVISIONED --> ACTIVATION_READY: Conditions satisfied
    ACTIVATION_READY --> ACTIVE: Effective date reached, grant access and reconcile
    ACTIVATION_READY --> CANCELLED: Cancelled before start date
    ACTIVE --> PROVISIONING_FAILED: A target not yet provisioned
    PROVISIONING_FAILED --> ACTIVE: Reconciliation succeeded
    CANCELLED --> [*]
```

When designing an implementation, failures should be modeled as **per-task or per-application states**, because a person may be able to log in to the IdP successfully while still lacking an account in the reporting system. An overall `ACTIVE` label should only be used with a clearly defined meaning.

## 4. Who Is Responsible in the Joiner Process?

Joiner typically crosses multiple departments and systems. It is necessary to define who serves as the confirmation source, who approves, and who enforces permissions.

| Role / Component | Responsibility |
|---|---|
| **HR / contract management** | Confirms relationship, worker ID, effective date, worker type, status |
| **Manager or sponsor** | Confirms business need and participation scope, requests additional access |
| **Identity proofing** | Verifies that the person requesting activation matches the subject in the authoritative record |
| **IAM / IGA** | Correlates identity, orchestrates workflows, policies, approvals, reviews, and audits |
| **IdP / directory** | Creates technical identity, credentials, MFA, and login policies |
| **System / data owner** | Approves sensitive entitlements, checks separation of duties |
| **SCIM / provisioning connector** | Creates and updates accounts/groups in applications supporting integration |
| **Target application** | Enforces actual permissions, maintains groups, roles, tokens, or app sessions |
| **Security and audit** | Reviews anomalies, approval evidence, SLAs, and granted permissions |

**SSO (Single Sign-On)** lets users use a centralized authentication session to log in to multiple applications. **SCIM (System for Cross-domain Identity Management)** is a protocol commonly used to synchronize users and groups. The two mechanisms serve different parts of Joiner: **SSO handles the login path; SCIM handles part of account creation/updates**. In-application permissions still need to be verified against actual capabilities and configuration.

## 5. Required Input Data

The level of data required must match policy; one should not copy the entire HR file into IAM.

| Logical Field | Example | Purpose |
|---|---|---|
| `worker_id` | `W-2108` | Stable worker key for reconciliation |
| `employment_id` | `E-8870` | Distinguishes contracts or employment relationships |
| `worker_type` | `EMPLOYEE` | Selects employee/contractor policy |
| `employment_status` | `APPROVED` | Determines whether relationship is approved |
| `start_at` | `2026-12-01T09:00:00+07:00` | Effective start timestamp |
| `end_at` | `2027-03-01T00:00:00+07:00` or `null` | Expiration date if applicable |
| `department_id` | `DATA` | Input for role or group mapping |
| `job_code` | `DATA-ANALYST` | Determines baseline access by position |
| `manager_id` | `W-1030` | Identifies manager/approver |
| `source_system` | `HRIS-PRIMARY` | Traces source of truth |
| `event_id`, `record_version` | `join-001`, `42` | Prevents duplicate processing and stale events |

The values above are **examples**, not a mandatory structure. The organization needs a *data contract* describing fields, sources, data types, access permissions, update rules, and missing/conflicting data cases.

### 5.1. Why Not Use Email as the Primary Key?

Email, username, and full name can change or collide. Joiner identification must rely on a **stable key issued by an authoritative source**, with a process to match the right person in rehire or legal-entity transfer scenarios. Two identities should not be automatically merged simply because their email addresses match.

### 5.2. Which Timestamps Must Be Distinguished?

- **`occurred_at`:** when the event was recorded at the source.
- **`received_at`:** when IAM received the event.
- **`effective_at`:** when the onboarding relationship officially takes effect.
- **`activated_at`:** when login or permissions are activated.
- **`verified_at`:** when the actual state at the target is verified.

These timestamps can differ. An HRIS record entered weeks before the start date does not mean business access is granted on the entry date.

## 6. End-to-End Joiner Workflow

### Step 1 — Receive an Authoritative Joiner Event

IAM receives the event via webhook, API, scheduled sync, or batch. The system must authenticate the source, validate the structure, employment relationship, and effective timestamp, while avoiding duplicate event processing.

Example of a logical message for Joiner:

```json
{
  "event_id": "hr-join-001",
  "event_type": "WORKER_JOIN_APPROVED",
  "source_system": "HRIS-PRIMARY",
  "record_version": 42,
  "occurred_at": "2026-11-23T02:00:00Z",
  "effective_at": "2026-12-01T09:00:00+07:00",
  "subject": {
    "worker_id": "W-2108",
    "employment_id": "E-8870",
    "worker_type": "EMPLOYEE",
    "department_id": "DATA",
    "job_code": "DATA-ANALYST",
    "manager_id": "W-1030"
  }
}
```

The message is an **illustrative sample**; actual data must be standardized according to the organization's data contract. If HR modifies or cancels the event, IAM must recognize the updated version and handle any downstream effects already created in target systems.

### Step 2 — Identify the Identity and Handle Duplicates

IAM checks whether `worker_id` and the employment relationship already exist:

- **No existing identity:** create a new identity record and link it to the HR source.
- **Valid existing identity:** evaluate rehire, concurrent contracts, or legal-entity transfer; do not create duplicate users.
- **Data conflict:** pause and require authoritative resolution.
- **Insufficient information:** hold in a pending state to avoid creating an account for an unconfirmed identity.

### Step 3 — Verify the Right Person Will Use the Account

**Identity proofing** ensures the person authorized to activate is the subject tied to the business record. Depending on risk level, this may require checking verified documents/sources, in-person or remote verification, or another approved trust workflow.

Key point to remember: **a valid HRIS record does not prove the person acting online is actually the person in the record**. Conversely, successful identity verification does not mean that person already has an effective employment relationship.

### Step 4 — Create or Prepare the IdP Account

IAM can pre-create the IdP account in an inactive state and prepare the username, organizational attributes, and authentication method. The user sets up **MFA, passkey, or authenticator** per policy.

Distribution of activation details must use a **controlled channel**, avoiding sending default passwords or long-lived secrets over insecure channels. Self-service flows must bind to a verified identity and prevent abuse.

### Step 5 — Calculate Required Access

From the role and business data, IAM/IGA determines baseline access and additional permissions:

- **RBAC:** assigns permissions by role, such as `data_analyst_viewer`.
- **ABAC:** evaluates attributes such as project, unit, time, and resource sensitivity.
- **Resource owner:** approves separately requested permissions, such as exporting sensitive data.
- **Separation of Duties (SoD):** verifies the user does not simultaneously hold conflicting permissions.
- **Time-bound access:** grants temporary access and automatically revokes it when no longer needed, if policy allows.

A person in the Finance department does **not automatically** receive payment approval rights; job title is an input, while sensitive permissions must go through appropriate policies and approvals.

### Step 6 — Provision Accounts and Entitlements to Applications

IAM synchronizes accounts and groups via **SCIM/API** when supported by the application, or through a controlled administrative process if the application lacks a connector. It must be clear which permissions are managed centrally and which remain local to the application.

Some applications use **Just-in-Time (JIT) provisioning**: when a user logs in via SSO for the first time, the application creates a local profile. JIT is only appropriate when the application has policies verifying the user is approved; **successful IdP authentication should not automatically grant all permissions**.

### Step 7 — Activate Based on Time and Conditions

Only when **the HR/contract source is valid, proofing meets requirements, necessary approvals are in place, and the effective timestamp has arrived** does the system activate the corresponding permissions.

Accounts may be created ahead of time (*pre-provisioning*) while keeping login or business permissions restricted until the start date. A contract cancellation event before the onboarding date must cause the system to revoke all preparations already made.

### Step 8 — Reconcile Results and Hand Off

The workflow must verify the final state at the IdP and each target application: does the account exist, is it properly activated, do groups/permissions match policy, and are there any unresolved provisioning errors?

A **"request sent"** or **"HTTP 200"** result is not always proof that permissions are in effect. Systems may process asynchronously, cache state, or only support partial sync operations. Results must be verified according to the target's characteristics.

```mermaid
sequenceDiagram
    autonumber
    participant HR as HRIS / Sponsor
    participant IAM as IAM / IGA
    participant Proof as Identity Proofing
    participant IdP as IdP
    participant App as Target Application
    HR->>IAM: Joiner approved (ID, role, effective_at)
    IAM->>IAM: Check source, duplicate ID, and policy
    IAM->>Proof: Request verification of right subject
    Proof-->>IAM: Evidenced proofing result
    IAM->>IdP: Create / prepare account
    IAM->>IAM: Compute roles and entitlement approvals
    IAM->>App: SCIM/API create account and assign permissions
    App-->>IAM: Provisioning result
    IAM->>IdP: Activate per policy and effective date
    IAM->>App: Read back account / permission state
    App-->>IAM: Actual state or error
    IAM-->>HR: Joiner status and exceptions to handle
```

## 7. Initial Access Policy: Sufficient, Timely, Scoped

A good Joiner design computes **desired access** before granting actual permissions.

| Access Type | Example | Recommended Policy |
|---|---|---|
| **Baseline access** | Employee portal, onboarding docs | May be auto-granted based on valid relationship and policy |
| **Role-based access** | View department reports | Assigned by role and ABAC conditions |
| **Project-based access** | Access project P1 document repo | Requires valid project/sponsor and appropriate duration |
| **Sensitive access** | View personal data, approve transactions | Requires owner approval and SoD check |
| **Privileged access** | Tenant or system administration | Special workflow; prefer time-bound / JIT access |
| **Technical system access** | Tokens for pipelines or service accounts | Has an owner and separate machine identity issuance |

The pseudocode below illustrates **separating grant conditions from effective validation**, not the syntax of a specific IAM product:

```text
joiner = authoritative_source.get_approved_joiner(worker_id)

if joiner is None or joiner.is_cancelled:
    reject_activation()

identity = resolve_or_create_identity(joiner.stable_person_id)

if not identity.proofing_meets_required_policy:
    hold_activation()

desired_access = policy.baseline(joiner.worker_type)
desired_access += policy.roles(joiner.job_code, joiner.department_id)
desired_access += approved_entitlements(identity, at=joiner.effective_at)

if violates_separation_of_duties(desired_access):
    hold_conflicting_grants()

preprovision_accounts(identity, desired_access)

if now >= joiner.effective_at and identity.is_eligible:
    activate_approved_access(identity, desired_access)

reconcile_effective_access(identity, target_systems)
```

Group-based permissions can be inherited indirectly or combined with directly assigned permissions. Therefore, **calculating effective access** must examine actual permission sources, not just the list of groups IAM intends to assign.

## 8. Joiner and the Relationship Between IdP, SSO, and SCIM

These three components often work together, but their functions do not overlap.

| Component | What Does It Do in Joiner? | What Does It Not Solve? |
|---|---|---|
| **IdP** | Issues login identity, MFA, session policies, and account status | Does not verify contracts or approve every permission on its own |
| **SSO / Federation** | Lets newcomers log in to apps using an IdP session or assertion/token | Does not guarantee every app has a local account or role |
| **SCIM / API Provisioning** | Creates, updates, disables accounts/groups in supported applications | Does not replace authentication or business approvals |
| **RBAC/ABAC** | Determines groups, roles, or access conditions | Does not guarantee initial identity proofing was accurate |
| **IGA / Access Governance** | Requests, approves, reviews access, checks SoD, and audits | Needs connectors or workflows to enforce on target systems |

**Federated identity** allows an application to trust another organization's IdP, which is useful for partners. However, a partner authenticating an account properly **does not guarantee** that account is permitted to access the receiving enterprise's resources. A sponsor, approval, duration, and resource-level policies are still required.

## 9. Special Joiner Cases

### 9.1. Pre-Hire and Early-Created Accounts

To be ready on day one, an organization may prepare an email address, computer, and accounts before the employee starts. Preparation state must be separated from **state permitted to log in and use resources**. If HR cancels the hire or pushes back the start date, IAM must revise the plan or disable created permissions.

### 9.2. Rehire: Someone Returning to Work

When an employee returns, IAM must verify **it is the exact same person**, evaluate identity/account reuse policy, and check the status of old credentials. Do not implicitly restore groups, API keys, or privileged roles from the ended contract. The new permission set must be computed from the **current role and fresh approvals**.

### 9.3. Multiple Concurrent Relationships or Positions

One person might simultaneously be an employee of unit A and participate in project B, or hold multiple valid contracts. **Person**, **employment/engagement**, and **assignment** should be separated to bind permissions to the right scope. Ending one assignment does not necessarily terminate the entire identity, but must affect permissions grounded solely in that assignment.

### 9.4. Contractors and Partners

For contractors, the authoritative source may be a VMS, contract, or sponsor. The system should have an **expiration date**, internal responsible owner, project scope, renewal workflow, and revocation process. Avoid creating permanent contractor accounts simply because the partner side still maintains an IdP.

### 9.5. Users Unable to Complete Proofing or MFA

If identification evidence conflicts, remote verification cannot be completed, or the user faces device difficulties, the workflow should support a **controlled alternative verification channel** and an exception approver. Do not bypass checks just to hit activation KPIs.

### 9.6. Service Accounts Without an HR Joiner Event

**Service accounts, workload identities, bots, and CI/CD runners** also need a technical "onboarding" process: registering owner, purpose, environment, permissions, and credentials. However, they are not new employees and typically derive events from a **service catalog, CMDB, workload platform, or application registration workflow**. Do not use personal ID documents or HR status to simulate identity proofing for machines.

## 10. Consistency, Idempotency, and Error Handling

In real-world systems, Joiner steps do not necessarily complete immediately. APIs can time out, webhooks can arrive multiple times, HR status can change retroactively, or new permissions can be rejected by policy.

### 10.1. Duplicate and Out-of-Order Events

Suppose HRIS sends Joiner event version `42` twice, followed by a start-date modification event version `43`. IAM must:

- Use an **event ID** or equivalent transaction key to prevent duplicate processing.
- Use an authoritative **version/snapshot** to avoid overwriting newer data with stale data.
- Verify the proper person–contract relationship before creating or linking accounts.
- Design **idempotent** provisioning actions so retries do not create duplicate users or grants.
- Have a mechanism to handle hire cancellations or effective-date changes after pre-provisioning.

Do not infer fresher data solely from message arrival time: a delayed event can describe an older state.

### 10.2. Provisioning Failures and Access Not Ready

For example, the IdP created the account, but the connector to the project management app returned an error. The Joiner may be in a state where they **can log in but cannot do their full job**. The workflow must log which task failed, retry with reasonable backoff, alert the owning team, and require manual handling once retries are exhausted.

If sensitive permissions lack approval, **do not temporarily grant them just to get past a workflow error**. Other baseline permissions can proceed if policy allows; the completion status must accurately reflect the verified scope.

### 10.3. Verifying Actual Granted Permissions

A successful group creation request does not guarantee **all effective permissions** match intent. There may be overly broad application default roles, inherited groups, or directly assigned permissions. Reconciliation should cross-check at least:

1. **Business source:** the relationship and effective date remain valid.
2. **Policy:** which set of entitlements is permitted.
3. **Target state:** accounts, groups, roles, direct permissions, and exceptions that actually exist.
4. **Evidence:** the operation was verified, timestamp, and executing actor/agent.

## 11. Complete Example: New Data Analyst Employee

Suppose **An** is hired into the Data Analytics team, starting work on **01/12/2026**. HRIS provides worker ID `W-2108` and manager `W-1030`. An needs access to the internal portal, collaboration tools, and aggregated data with sensitive fields masked; permission to view detailed customer data must be approved separately.

**23/11 — Receive Joiner record:** HRIS emits an approved event with a 01/12 start date. IAM creates an identity record, determines An has no prior identity in the system, and records a pending state.

**24–28/11 — Preparation:** the proofing workflow verifies An is the right person hired. The IdP prepares the account, enrolls MFA, and initiates a secure activation flow. Business permissions are turned on only according to policy and start time.

**01/12 — Activation:** IAM verifies HR status is still valid, the effective time has arrived, and approvals are complete. The account is permitted to log in; SCIM/API creates or updates application accounts, granting baseline permissions and the `data_analyst_viewer` role. The system reconciles to ensure An can only view aggregated data.

**Post-activation — Additional access:** if An needs access to a sensitive dataset for project P1, the manager creates a request and the data owner approves a scoped entitlement. IAM checks SoD and expiration date before granting; this decision is separate from An's Joiner completion.

| Time | Action | Expected Evidence |
|---|---|---|
| When HR approves | Receive record `W-2108`, effective date | Event ID, source/version, contract status |
| Before start date | Proofing, create pending account | Proofing result, identity ID, IdP status |
| When effective | Activate and grant baseline access | Applied rules, grant records, target system results |
| Post-provisioning | Verify actual permission list | Desired/actual reconciliation, errors, and exceptions |
| When more is needed | Approve project P1 access | Request, approver, purpose, expiry, and audit |

**Important variation:** if HR reports a hire cancellation before 01/12, IAM must block activation, close prepared accounts, revoke issued tokens/permissions if any, and log the cancellation trail. Pre-provisioning must never become orphan accounts.

## 12. Common Mistakes and Consequences

| Mistake | Consequence | Control |
|---|---|---|
| Auto-creating users upon receiving a recruiting email | Easy impersonation, duplicate accounts, or lack of contract basis | Use only authoritative events/sources |
| Using name or email as the identity key | Wrong person matched, hard to handle name changes and rehires | Stable ID, identity linking workflow |
| Granting access the day HR enters the record | People who haven't started can access systems | Separate recording time from effective time |
| Skipping proofing | Someone else could activate a real employee's account | Risk-appropriate identity verification, controlled activation channel |
| Treating IdP account creation alone as Joiner complete | Apps aren't provisioned, user cannot work | Reconcile applications and actual permissions |
| Equating SSO with provisioning | Federated login works but local account or role is missing | Distinguish SSO from SCIM/API |
| Assigning roles by job title without checks | Over-provisioning or SoD conflicts | RBAC/ABAC, approval for sensitive permissions |
| Non-idempotent retries | Duplicate accounts, grants, or tasks | Event ID, version, transaction lock, reconcile |
| Not handling hire cancellations | Prepared accounts remain active | CANCELLED workflow and revocation |
| Auto-restoring all old permissions on rehire | Residual access from previous job returns | Recompute new permissions, review credentials and accounts |
| Not tying contractors to a sponsor/expiration | Ownerless accounts stay active too long | Enforce owner and access expiration |
| Not logging approvals and execution | Hard to explain where permissions came from | Audit linking source event, approver, and execution |

## 13. Auditing, Reconciliation, and Operational Metrics

A Joiner process can run quickly yet still be **insecure** if permissions are uncontrolled and lack traceability.

### 13.1. Information to Record

| Category | Example Fields | Question Answered |
|---|---|---|
| Identity | `identity_id`, `worker_id`, `source_system` | Who owns the account and which source confirmed them? |
| Relationship | `employment_id`, `worker_type`, `effective_at` | Why and from when are they allowed to participate? |
| Proofing | `proofing_result`, `verified_at`, `method_ref` | Was verifying the right person completed? |
| Account creation | `account_id`, `target_system`, `account_state` | Which systems created an account? |
| Permissions | `entitlement`, `policy_version`, `valid_until` | Which permissions were granted under which rule? |
| Approval | `requested_by`, `approved_by`, `business_reason` | Who is accountable for additional permissions? |
| Execution | `operation_id`, `execution_result`, `observed_state` | Did the target actually execute the change? |
| Reconciliation | `reconciled_at`, `exception_id` | Were discrepancies checked and resolved? |

Audit logs should record necessary metadata, and **must not automatically copy identity proofing documents, passwords, tokens, or sensitive HR data**.

### 13.2. Useful Metrics

- **Time to provision:** from when a valid relationship takes effect to when required accounts/permissions are verified ready.
- **First-day readiness:** percentage of newcomers able to access required tools on day one.
- **Joiner exception rate:** percentage of requests missing info, having duplicate identities, connector errors, or missing approvals.
- **Overprovisioning rate:** percentage or count of permissions granted beyond desired policy.
- **Orphan account rate:** accounts that cannot be reconciled against a valid identity/relationship.
- **Reconciliation success:** percentage of target systems verified to match desired state.
- **Cancellation cleanup:** time and completeness of cleanup when an onboarding event is cancelled.

No single SLA applies to every organization. Timeframes and priorities should depend on risk, account type, data sensitivity, and business commitments.

## 14. How Does Joiner Connect to Mover and Leaver?

Good Joiner design makes subsequent steps easy to control. From the initial permission grant, IAM should know:

- **Where the permission came from:** baseline role, attribute, project, approval, or exception.
- **Which relationship it is tied to:** contract, department, position, assignment, or sponsor.
- **Who owns it:** manager, data owner, and responsible team.
- **When it expires:** upon project transfer, contract end, approval expiration, or revocation.
- **Which target systems must be updated:** IdP, SaaS apps, local systems, and related credentials.

When a user becomes a **Mover**, IAM can compute the delta between existing and new permissions and **revoke old permissions**, preventing privilege accumulation. When they become a **Leaver**, IAM can retrieve all accounts, groups, sessions, tokens, or direct permissions to disable and reconcile them.

If Joiner creates accounts manually without linking them to an identity ID and business source, later Mover/Leaver steps will struggle to find all accounts and will easily leave behind **residual access**.

## 15. Joiner Test Scenarios to Have

| Scenario | Expected Outcome |
|---|---|
| HRIS confirms newcomer with complete info | Correctly create/link identity; grant only policy-compliant access |
| Before start date | Pre-provisioning allowed, but block unauthorized permissions |
| HR record missing ID or conflicting | Block/route to exception handling; do not guess identity |
| Email matches another account | Do not auto-link to the old account |
| Proofing incomplete | Do not activate permissions requiring that proofing level |
| Sensitive permission unapproved | Do not auto-grant; log pending request |
| Role assignment causes SoD conflict | Block conflicting permission or route to authorized approval |
| Duplicate Joiner webhook delivered | Do not create extra identities/accounts or duplicate grants |
| HR updates start date | Activation schedule updated; do not apply stale event |
| HR cancels hire after pending account created | Lock/revoke all prepared permissions; leave no orphan accounts |
| SCIM/API to one app fails | Record error state, retry/alert, do not mark verified |
| Former employee rehired | Verify match to right person; old permissions do not auto-restore |
| Contractor contract expires | Leaver workflow runs or access expiry auto-revokes |
| Actual permissions differ from policy | Reconciliation detects, logs exception, and remediates |

## 16. Principles to Remember

**Joiner is the process of taking a newcomer from a valid business relationship to a controlled digital identity and initial access.** Doing it well requires combining:

1. **Clear source of truth:** authoritative HRIS/HCM, contract, or sponsor, with stable IDs and accurate effective dates.
2. **Verify the right person:** identity proofing and safe identity linking before activation.
3. **Conditional account provisioning:** IdP, MFA, and secure activation methods; pre-provisioning does not mean permissions are already active.
4. **Least-privilege authorization:** RBAC/ABAC, approval for sensitive access, SoD checks, and expiration dates when needed.
5. **Distinguish login from synchronization:** SSO/federation serves login; SCIM/API supports provisioning; target apps enforce permissions.
6. **Fault tolerance and recoverability:** idempotency, handling stale events, start-date changes, hire cancellations, and target system errors.
7. **Reconciliation and evidence retention:** actual state, permission source, approver, and verification results must be traceable.
8. **Prepare for Mover–Leaver:** every account and permission granted during Joiner needs an owner, business basis, and revocation mechanism.

A newcomer may complete Joiner operationally when they can use their work tools; from an IAM governance perspective, what matters more is **the right identity, the right permissions, at the right time, with evidence to modify or revoke access throughout the lifecycle**.
