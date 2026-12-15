# What Is a Leaver in IAM Identity Lifecycle Management?

In **Identity and Access Management (IAM)**, a **Leaver** is the stage in which a person or identity is no longer eligible to continue using previously granted access rights because their employment relationship, contract, assignment, or organizational affiliation has ended. Leaver is the **L** in the **Joiner–Mover–Leaver (JML)** model: Joiner prepares and provisions access for someone joining; Mover adjusts access when roles change; Leaver terminates access when the basis for granting that access is no longer valid.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, Leaver is studied as a **coordinated workflow across HR data, identity verification, IdP, SSO, SCIM, RBAC/ABAC, application owners, service identities, and auditing**. The goal is to limit *residual access*: accounts, login sessions, tokens, groups, privileges, or technical keys that can still be used after the time they should have been revoked.

Leaver **is not just deleting an account**. There are cases where login must be blocked immediately while work data, transaction evidence, and logs continue to be retained under policy. Conversely, deleting a user record from the central directory does not guarantee that target applications or old tokens have lost the ability to access resources.

After this lesson, you can identify a valid Leaver event, distinguish between termination types, describe the revocation workflow from HR source to target applications, explain why multiple access paths must be reconciled, and propose criteria to prove that offboarding is complete.

## 1. When Is an Identity Considered a Leaver?

A Leaver typically originates from an **authoritative business event** that changes eligibility to use resources. The source may be an HRIS (*Human Resources Information System*) for employees, a contractor management system for contingent workers, or a partner management workflow with an accountable owner. What they share is the need to know **which identity is affected, what the basis for termination is, and when the decision takes effect**.

| Case | Signal that may trigger Leaver | Scope of review |
| --- | --- | --- |
| Scheduled employee departure | Approved contract/employment end date | Accounts, groups, applications, VPN, devices, privileges, and work resources |
| Emergency termination | Valid directive requiring immediate access block | Prioritize rapid access blocking, then complete cleanup and audit steps |
| Contractor expiration | Contract expiration date or sponsor confirmation | Access and accounts originating from the contract; review related credentials |
| Partner collaboration end | Revocation of partner status or project participation rights | Partner portal access, APIs, shared data, and delegated permissions |
| Temporary identity expiration | Access request or affiliation expired per policy | Temporary access; may require additional evaluation before disabling the entire identity |

**Distinguishing Mover from Leaver:** someone who transfers departments while remaining employed typically falls under Mover. They need old permissions removed and new permissions granted, while the organizational identity may remain active. Someone leaving the organization typically falls under Leaver, requiring termination of access based on that relationship. For someone holding **multiple concurrently valid relationships** (for example, both an employee and a member of a partner organization), terminating one relationship must be evaluated per policy; do not blindly delete all independent permissions that still have a valid basis.

**Temporary leave does not automatically mean Leaver.** Parental leave, extended leave of absence, temporary suspension, or contract status changes may have dedicated policies. If a system simply sees `status != ACTIVE` and automatically deletes the account, it can wrongly disrupt active users. HR status semantics and clear state-transition conditions must be defined.

## 2. Security and Business Objectives of Leaver

A sound Leaver workflow must achieve both sets of outcomes:

**Security and control:**

- Block new logins or operations by an identity that is no longer eligible as of the effective timestamp.
- Revoke permissions granted via groups, roles, direct entitlements, privileges, and delegation mechanisms.
- Handle sessions, refresh tokens, API keys, certificates, and access paths that do not depend on SSO login where applicable.
- Detect residual permissions or accounts at target applications through independent verification.
- Maintain sufficient evidence to prove who initiated the decision, who executed it, and which resources remain under exceptions.

**Business continuity and governance:**

- Hand over assets, devices, work items, approval workflows, and resource ownership.
- Retain necessary data or logs in accordance with retention, legal, and organizational accountability policies.
- Ensure automated services are not disrupted by mistakenly deleting machine accounts that are still required.
- Manage exceptions with assigned owners, deadlines, and escalation mechanisms.

For example, an employee owns a project folder and operates a scheduled service. When they leave, the organization may need to transfer data ownership and operational workflows to an approved successor. **Retaining work data is not a reason to keep the departing person's login access active.**

## 3. Concepts to Distinguish During Offboarding

| Concept | Meaning | Why it is insufficient on its own |
| --- | --- | --- |
| **Disabling identity at IdP** | Prevents or restricts new authentication through the identity provider | Applications may still hold local sessions, local accounts, or previously issued tokens |
| **Removing RBAC groups/roles** | Removes permissions inherited through roles | Direct grants, exceptions, authorization caches, or API keys may still remain |
| **ABAC conditions** | Denies access when attributes such as `employmentStatus` are no longer valid | Effective only if the policy enforcement point actually evaluates current attributes |
| **SCIM deprovisioning** | Sends disable, update, or delete commands for users/groups to supporting target systems | Support levels and timing vary; does not inherently terminate active sessions |
| **Session/token revocation** | Invalidates the continued use of issued sessions or credentials | Not every token or application supports immediate revocation |
| **Account deletion** | Removes an account object in a specific system | May break audit/data links; still misses independent accounts or keys |
| **Device retrieval** | Reclaims, locks, or sanitizes data on physical assets | A person may still access resources from another device if account access has not been blocked |
| **Reconciliation** | Compares actual access state against the expected permission set | Detects drift, but requires remediation workflows to close the risk |

Leaver is **a set of controlled changes**, typically executed across multiple systems without a shared transaction. Therefore, "command sent successfully" and "no longer able to access" are two states that must be measured separately.

## 4. Timestamps That Govern Access Decisions

A Leaver record should distinguish the following timestamps:

| Timestamp | Interpretation |
| --- | --- |
| `occurredAt` | When the decision/event is recorded at the authoritative source |
| `receivedAt` | When IAM receives the valid event or request |
| `effectiveAt` | When the basis for granting access ends from a business perspective |
| `requestedAt` | When IAM requests each target system to perform the change |
| `enforcedAt` | When the target actually applies the block or revocation |
| `verifiedAt` | When verification confirms that the actual state meets requirements |

**Scheduled departure:** if `effectiveAt` is 17:00 on Friday, the organization can prepare the entitlement inventory and revocation tasks in advance. However, blocking login must follow the approved timing and policy to avoid locking out the user too early before they complete handover.

**Emergency termination:** a valid directive may require immediate execution without waiting for a scheduled batch run. If an event arrives at 15:10 with an effective time of 15:00, IAM must process it immediately, record the window of access past the expected cutoff, and investigate why the notice arrived late.

Timestamps must include timezone information; when only an end date (without a time) is received, the organization must clearly specify the corresponding effective timestamp by location and contract type. Do not default to 00:00 UTC when HR processes operate in local time.

## 5. Leaver Workflow from HR Decision to Verified State

```mermaid
flowchart TD
    A[HR / authoritative source emits Leaver event] --> B[Verify source, identity, status, and timestamp]
    B --> C{Sufficient basis to execute?}
    C -- No --> D[Escalate for urgent verification by risk level]
    C -- Yes --> E[Inventory permissions and access paths]
    E --> F[Block central login at effectiveAt]
    F --> G[Revoke groups, permissions, sessions, and revocable tokens]
    G --> H[SCIM / API / connectors and local application handling]
    H --> I[Reconcile actual access at each target]
    I --> J{Revocation policy satisfied?}
    J -- No --> K[Alert, retry, and handle exceptions]
    K --> I
    J -- Yes --> L[Close case with evidence and handover]
```

This diagram shows the conceptual flow. In emergency situations, **rapid access blocking** is typically triggered immediately after sufficient identity and directive verification, while detailed inventorying or handover continues in parallel. High-risk controls should not wait for every low-impact HR attribute to be populated.

### Step 1 — Verify the Right Person and Event

Match `sourceSystem`, stable HR identifier (`sourcePersonId`), internal `identityId`, contract status, change version, authoritative actor/source, and `effectiveAt`. Matching solely by full name or email can cause **wrongful account lockouts** if names collide or email addresses are reused.

If an event lacks a unique identifier, escalate urgently per policy rather than guessing the subject. For emergency directives, approved interim protective measures may be triggered after the required level of verification; every decision must leave an audit trail.

### Step 2 — Determine the Scope of Access to Revoke

Scope typically includes: IdP/directory accounts, groups, roles and entitlements, SaaS applications, VPN, email and collaboration tools, servers, developer tools, source code repositories, cloud infrastructure, privileged sessions, local accounts, and manually assigned permissions. Service accounts, API keys, scheduled jobs, or integrations owned by the departing person must also be reviewed.

The expected permission set must derive from **policy and business status**, not merely from the IdP group list. Permissions granted outside the central workflow must be discovered via target application reconciliation and application owner review processes.

### Step 3 — Block Login and Revoke Access

Depending on the infrastructure, IAM may execute the following tasks:

1. Disable or restrict the account at the IdP/directory, blocking new SSO logins.
2. Revoke sessions, refresh tokens, key usage rights, or authentication methods supported by the platform.
3. Remove the user from groups and related roles, including administrative privileges and currently active JIT access.
4. Send SCIM/API commands to compatible applications to deactivate accounts or update entitlements.
5. Handle local accounts, API keys, or login mechanisms that bypass the IdP; coordinate with system owners when needed.
6. Record processing status individually for each item; failed targets must have retries, alerts, and assigned handlers.

**Not every operation is reversible or synchronous.** When a connector fails, the system must not declare the entire Leaver complete. For critical permissions, evaluate compensating controls or emergency blocking directly at the target application.

### Step 4 — Verify Actual Access State

Each target should have an expected state and **observed evidence**. For example, the API reports `active=false`, groups have been removed, new login attempts are blocked, or the system confirms sessions were revoked. Verification must fit each system's capabilities and should not require performing a real login using the departing user's credentials.

**Note on tokens:** self-contained access tokens, such as JWTs, may still be accepted by an application until expiration if there is no online revocation check, denylist, shortened lifetime, or enforcement-point change. Disabling the IdP usually prevents new token issuance, but does not inherently invalidate all previously issued tokens. This is why **actual access paths**, not just the IdP account status, must be observed.

### Step 5 — Handover, Retention, and Case Closure

Reclaiming laptops, badges, security keys, and work assets can proceed in parallel with access blocking. Organizational data, mailboxes, transaction records, or logs can be retained under policy and transferred to authorized recipients; **there is no need to keep the departing user's account in a login-enabled state to preserve data**.

A case should be closed only once in-scope controls have been verified or remaining discrepancies are recorded, assigned, and governed under policy. "All requests sent" is not evidence that "all access was revoked."

## 6. Participating Systems and Roles

| Party / System | Primary deliverables | Outputs to confirm |
| --- | --- | --- |
| **HR / contractor management** | Publish valid event and effective timestamp | Identity, status, timestamp, and decision source |
| **IAM / Identity Governance** | Verify, compute expected access, orchestrate, track SLAs, and reconcile | Leaver record and status of each task |
| **IdP / SSO** | Block new authentication; revoke sessions/credentials where supported | User can no longer authenticate via central paths |
| **SCIM / provisioning connectors** | Update accounts and groups/entitlements at targets | Responses and verified target state |
| **Application owners** | Handle local permissions, APIs, sessions, data handover, and exceptions | Revocation evidence or reason not yet resolved |
| **ITAM / MDM / endpoint** | Reclaim devices, protect data and assets | Device status, handover, and remediation actions |
| **Security Operations / PAM** | Handle privileged access, incidents, and emergency terminations | Record of blocking controls and residual risk level |
| **Direct manager / process owner** | Hand over work and digital asset ownership | Valid successor and related approvals |

In small organizations, one team may perform multiple roles; what matters is clear accountability and evidence, with no "gaps" between HR, IAM, and application teams.

## 7. Scheduled Leaver vs. Emergency Leaver Scenarios

| Criterion | Scheduled Leaver | Emergency Leaver |
| --- | --- | --- |
| **Source** | Planned contract end or scheduled departure decision | Valid security/HR directive requiring immediate action |
| **Preparation window** | Can schedule revocation, inventory entitlements, and arrange handover | Often requires immediate blocking first, with inventorying and cleanup following |
| **First priority** | Ensure access ends accurately at the approved timestamp | Immediately reduce high-risk access capability per SLA |
| **Execution** | Durable tasks scheduled for `effectiveAt`, supporting rescheduling | Priority path, not wholly dependent on periodic batch processing |
| **Evidence** | Planned timestamp, actual state, reconciliation, and handover | Receipt time, access block time, targets still open, and emergency handling |

**Example A — planned departure:** an employee's contract ends at 17:00 on November 30. On November 28, IAM prepares the entitlement inventory, assigns application owners, and plans handover. At 17:00, the central account is disabled per policy; permissions in target systems are revoked and verified. If the departure decision is modified before the effective time, the scheduled workflow must be updated in a controlled manner to avoid wrongful lockouts.

**Example B — emergency termination:** at 14:12, an authorized team submits a request to block a privileged account immediately. IAM verifies identity and authority, locks relevant login paths, revokes revocable sessions, coordinates with system owners to block production permissions, and tracks all remaining at-risk targets. Device retrieval or data transfer can continue after priority blocking actions.

These examples illustrate sequencing, not mandatory SLAs for every organization. Execution deadlines must be defined according to resource sensitivity and each system's technical capabilities.

## 8. Issues That Commonly Cause Residual Access

### 8.1. IdP Is Locked, but Applications Still Allow Access

A user locked in the IdP may still hold a SaaS application session cookie or a valid token. If the application checks permissions only at initial login, an open session can continue accessing resources until it expires or is invalidated separately.

Remediation approaches include session management design, revocation support where available, access-time authorization checks, risk-appropriate token lifetimes, and target application state reconciliation after deprovisioning commands.

### 8.2. Direct Grants Outside RBAC

IdP groups are removed, yet the user still has `project.admin` manually granted by a project owner inside the application. Comparing only central groups misses this entitlement. An inventory of accounts and entitlements plus **actual-vs-expected access reconciliation** is required, including local accounts, nested groups, and active exceptions.

### 8.3. Lost or Out-of-Order Events

An older Mover event arriving after a newer Leaver event can accidentally recreate groups and permissions if the pipeline does not check versions. JML flows must handle **idempotency**, duplicate events, late-arriving messages, and authoritative current-state rules. A completed Leaver decision must never be arbitrarily reversed by a stale record.

### 8.4. Machine Identities, API Keys, and Service Accounts

An employee leaves the organization while remaining the sole owner of a service account, CI/CD secret, deployment key, or partner integration. Permissions of these identities may not appear in the user's IdP profile. Ownership inventorying is required, followed by transfer, rotation, or revocation of credentials based on risk level.

**Do not arbitrarily delete a service account still serving a live service**, as doing so can cause production outages. At the same time, it cannot be left unaddressed indefinitely: it must get a new owner, a rotation plan, and verification that the account retains no unnecessary permissions.

### 8.5. Partner, Contractor, and Multi-Affiliation Accounts

An HR system containing only regular employees may be unaware of contractor accounts or access granted through a partner organization. A Leaver on one contract must trigger handling of related permissions. Cases with multiple still-valid affiliations require policies that distinguish them to avoid deleting valid independent permissions while still removing access from the ended relationship.

## 9. Tracking Status and Preventing Errors During Leaver Execution

A tracking design should avoid relying solely on a `completed=true` flag. It must observe **the exact identity**, **each target**, and **each permission type**. Example operational state:

```yaml
eventId: hr-leaver-1042
sourcePersonId: EMP-004218
identityId: iam-user-67a1
eventType: LEAVER
effectiveAt: "2026-11-30T10:00:00Z"
processingStatus: IN_PROGRESS
targets:
  - system: idp
    desiredState: DISABLED
    actualState: DISABLED
    verified: true
  - system: crm
    desiredState: DEPROVISIONED
    actualState: PENDING_RECONCILIATION
    verified: false
```

This data illustrates a state model only, not a standard schema for any specific IAM product. `processingStatus: IN_PROGRESS` is appropriate because CRM has not yet been verified even though the IdP is blocked.

For each task, the system should track request ID, dispatch time, connector result, retry count, actual state, error details, and assigned handler. Changes should be **idempotent**: resending a disable command must neither re-enable the account nor create a new one. If a target is temporarily offline, persist the task for retry, alert, and set a deadline; never silently ignore it.

## 10. Measuring Leaver Process Quality

| Metric | Interpretation | Why measure it |
| --- | --- | --- |
| Event ingestion latency | `receivedAt - occurredAt` | Detect failures or delays from HR sources |
| Access block latency | `enforcedAt - effectiveAt` per target | Quantify the residual-access window past the revocation cutoff |
| Verification latency | `verifiedAt - effectiveAt` | Measure when end-to-end evidence actually exists |
| Within-SLA revocation rate | Cases verified on time / total applicable cases | Track operational capability by risk tier |
| Residual entitlements | Permissions/accounts still active in violation of policy | Prioritize remediation on high-risk targets |
| Overdue exceptions | Items incomplete past the defined deadline | Control forgotten or stalled cases |
| Unowned accounts | Machine/application identities lacking an accountable owner | Detect risks tied to personnel changes |

Do not rely solely on **averages**: one privileged account retaining access for a full day can be far more severe than hundreds of standard accounts blocked within seconds. Track SLA breaches, p95/p99 latency, resource sensitivity, and unverified revocation steps.

### What Should Auditing Record?

Record the event source and version, authoritative person or process, identity ID, effective timestamp, applied policies, before/after permissions, actions at each system, verification evidence, and exception owners. Logs must be protected by access controls and retention policies; **never copy passwords, access tokens, refresh tokens, or API secrets into logs**.

## 11. Synthesis Scenario and Self-Check Questions

Suppose a customer support employee's contract is terminated at **17:00 on Friday**. This person has an IdP account, CRM via SSO, VPN, directly granted project admin permissions, and ownership of an automated job running with an API key.

| Time | Action / outcome | Assessment |
| --- | --- | --- |
| 16:30 | HR confirms the decision and 17:00 cutoff | Valid source and effective time available to prepare Leaver |
| 17:00 | IdP rejects new logins | One access layer blocked; does not yet prove all access is gone |
| 17:01 | SCIM sends CRM account deactivation request | Technical task issued; actual state and sessions still need verification |
| 17:04 | VPN and direct project permissions confirmed revoked | Two access paths addressed |
| 17:10 | CRM still allows use of an old login session | **Leaver incomplete:** session/cache and residual risk must be handled |
| 17:15 | Automated job still uses the old API key | Need to assign a new owner and perform appropriate key rotation/revocation |

**Question 1:** If the IdP disabled the account at 17:00, can "Leaver complete" be reported immediately?

**Answer:** No. Applications, sessions/tokens, local accounts, direct permissions, and other access paths within the defined scope must be checked.

**Question 2:** Does a permission granted directly inside an application not managed via SCIM automatically disappear when IdP groups are removed?

**Answer:** You cannot assume so. The application owner or a dedicated integration mechanism must handle and verify that permission.

**Question 3:** A departing employee's mailbox must be retained for handover. Does their account need to remain login-enabled?

**Answer:** No. Data retention and granting access to an approved successor are separate workflows from the departing person's login access.

**Question 4:** Should an older Mover event arriving after a newer Leaver event be allowed to re-enable permissions?

**Answer:** No. The system must rely on authoritative versions/states, prevent applying stale or duplicate events, and protect the active revocation decision.

**Question 5:** Why must service accounts be reviewed when someone leaves?

**Answer:** That person may be the owner or hold secrets for automated integrations. Responsibility must be transferred, permissions checked, and credentials rotated or technical identities revoked according to actual need.

## Conclusion

**Leaver is the stage that terminates access rights based on relationships, roles, or statuses that are no longer valid**, not merely deleting a username. The workflow must start from a trusted event, identify the exact identity and effective timestamp, coordinate IdP/SSO, SCIM, RBAC/ABAC, and application owners to block access and revoke appropriate permissions/sessions/credentials, and then reconcile the results. For assets, data, and service accounts, handover and retention can proceed in parallel under policy. Only when every access path is verified or remaining exceptions are governed can an organization conclude that Leaver is complete and minimize residual access across the entire Joiner–Mover–Leaver lifecycle.
