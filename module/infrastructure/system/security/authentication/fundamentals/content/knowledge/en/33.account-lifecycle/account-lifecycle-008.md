# Access recertification

## 1. What is access recertification?

**Access recertification** (periodic or event-driven access review) is the process in which accountable reviewers confirm that an account's current access permissions remain necessary, properly scoped, and aligned with job duties or intended use. The process reviews accounts, groups, roles, entitlements, and permissions across applications, data, and systems that an identity is permitted to use.

For example, an employee transfers from accounting to operations. They still need access to HR systems, but payment approval rights and bank data access may no longer be appropriate. During an access review, the manager and application owner confirm which permissions to retain, reduce, or revoke.

Access recertification helps uncover privilege accumulation over time, ownerless accounts, temporary admin privileges never revoked, and permissions that remain outdated after role changes or departures.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, access recertification belongs to identity lifecycle and authorization controls. A successful login only proves the user controls a credential; whether they still need or are permitted to keep specific access rights must be evaluated separately.

## 2. Distinguishing access recertification from authentication and provisioning

These activities are related but answer different questions:

| Activity | Primary question | Example |
| --- | --- | --- |
| **Authentication** | Who is using the account and do they control a valid credential? | Employee signs in with a passkey. |
| **Authorization** | Is this subject permitted to perform this operation on this resource? | API checks scope, role, tenant, and ownership. |
| **Provisioning** | How are accounts/permissions granted, modified, or revoked? | Creating an app account when a new employee starts. |
| **Access recertification** | Are existing permissions still accurate and necessary? | Manager confirms employee still needs the accounting role. |
| **Identity proofing** | What evidence establishes a person's identity? | Checking identity documents and authoritative data sources. |

Access recertification is neither a re-login nor automatic permission provisioning. It is an evidence-backed governance activity: reviewers inspect specific permissions, context, and business needs, then decide to keep, modify, or revoke.

A recertification approval also never replaces runtime authorization. APIs must still enforce permission checks on every access; an approved review report must never become an excuse to skip policy enforcement at services.

## 3. Why must access permissions be reviewed?

Permissions are usually granted when users start work or need to finish a task. Over time, access accumulates because:

- Users change teams, roles, managers, or locations.
- Projects end while temporary permissions linger.
- Users join multiple groups whose nested roles inherit diverse permissions.
- Privileged accounts are granted during emergencies and not revoked on schedule.
- Applications or systems restructure permissions without updating user records.
- Contractor, partner, or departed employee accounts remain active.
- Service accounts, API keys, or workload identities lose clear owners.
- Sensitive data access persists after the business purpose has ended.

Periodic reviews catch drift missed by regular provisioning flows. They also create evidence for internal governance, audits, and demonstrating that permissions follow business need.

## 4. Scope of an access review

A review campaign must define clearly which subjects and objects are included. Do not review user accounts alone; many permissions are granted through groups, roles, service principals, or inheritance.

| Object | What to review |
| --- | --- |
| Human user | Employee, contractor, collaborator, and partner accounts. |
| Privileged account | Administrative accounts, break-glass accounts, and elevated rights. |
| Group membership | Direct groups, nested groups, and inherited permissions. |
| Application role | Roles within applications, tenants, and environments. |
| Entitlement | Specific rights such as reading, editing, exporting, approving, or deleting data. |
| Service account | Service accounts, API clients, and workload identities. |
| Certificate/API key | Machine credentials carrying resource access. |
| External identity | Partner, vendor, and federated users. |
| Data access | Permissions on databases, buckets, dashboards, files, and sensitive datasets. |

Reviews must examine both direct rights and permissions inherited via groups, role mappings, or policies. Showing only group names without explaining inherited entitlements makes meaningful reviewer decisions difficult.

Scope requires clear boundaries: systems, tenants, environments, account types, permission types, and data snapshot timeframe. Do not lump production and development permissions into one review item when risk levels and owners differ.

## 5. Who is responsible for reviewing?

A strong campaign separates who owns the permission, who understands business need, and who enforces decisions.

| Role | Responsibility |
| --- | --- |
| **Line manager** | Confirms permissions fit the employee's current duties. |
| **Application owner** | Explains role/entitlement semantics and the impact of keeping or revoking. |
| **Data owner** | Confirms sensitive data access matches an approved purpose. |
| **Resource owner** | Confirms the need to access a specific resource or system. |
| **Security/IAM team** | Designs policy, scope, workflows, escalations, and review quality oversight. |
| **Auditor/compliance** | Inspects evidence and process integrity within authorized scope. |
| **User/credential owner** | Provides context on business purpose; never self-approves conflicted rights. |

Reviewers must understand the permissions they are approving. An "Approve all" button across hundreds of entitlements lacking descriptions, owners, or risk ratings encourages rubber-stamping.

Never allow users to self-approve their own privileged access. For permissions creating separation-of-duties conflicts or sensitive data access, require dual approval from both the manager and the data/application owner.

## 6. When should access recertification run?

Combine periodic cycles with events that change access needs:

- **Periodic review:** monthly, quarterly, semi-annually, or annually based on risk.
- **Joiner/mover/leaver:** when starting, changing roles, or leaving the organization.
- **Project end:** when projects, contracts, or temporary access windows conclude.
- **Privileged access review:** more frequent for admin and break-glass access.
- **Sensitive data review:** when permissions cover reading/exporting personal, financial, or proprietary data.
- **Incident-driven review:** following incidents, suspected takeovers, or detected privilege abuse.
- **Application change:** when roles, entitlements, or system architecture change significantly.
- **Ownership change:** when managers, data owners, or application owners change.

Frequency must reflect risk, rate of permission churn, and governance needs. No single schedule fits every system. Privileged accounts and high-impact data access require shorter review intervals than low-sensitivity ordinary rights.

## 7. Preparing data before launching a campaign

Review quality relies on accurate, understandable entitlement data. Before assigning tasks to reviewers, IAM or application owners should:

1. Sync principal lists and account statuses from authoritative identity sources.
2. Collect direct permissions, group memberships, nested groups, roles, and inherited entitlements.
3. Identify owners for every application, resource, and permission.
4. Attach metadata such as environment, tenant, sensitivity level, grant date, expiration date, and granting source.
5. Flag ownerless accounts, unclear groups, and unused permissions.
6. Reconcile identity governance data against actual state in target systems.
7. Deduplicate records or flag conflicts for pre-review resolution.

Never ask managers to certify incomplete data. If the system cannot explain what a role grants or who owns an app, route the record to owners to resolve rather than presenting an ambiguous checkbox.

## 8. Decisions within a review

Every entitlement should receive an explicit decision and justification:

| Decision | Meaning |
| --- | --- |
| **Approve/Retain** | Keep permission because it remains necessary and appropriate. |
| **Revoke/Remove** | Revoke permission because it is no longer needed, mis-scoped, or risky. |
| **Modify/Reduce** | Downgrade role or replace with a narrower entitlement. |
| **Time-bound exception** | Retain temporarily with an explicit owner, reason, and expiration date. |
| **Escalate** | Route to application/data/security owner when the reviewer lacks context or finds a conflict. |
| **Unable to determine** | Insufficient evidence to decide; requires additional info before deadline. |

Never treat reviewer non-response as an approval. Policy may call for revoking or suspending certain rights past deadline, paired with notifications, escalations, appropriate grace periods, and exception paths to avoid unplanned outages.

Retaining permissions also requires adequate justification, especially for privileged access. "Always had it" or "might need it someday" is not strong justification for standing access.

## 9. Evaluating permissions via least privilege and separation of duties

Reviewers should assess every permission under **least privilege**: retain only the minimum access needed for current duties, within the required scope and timeframe.

Helpful questions:

- Does the user perform tasks requiring this permission?
- Does a narrower entitlement meet the same need?
- Is access scoped to the right tenant, environment, and data?
- Is the permission time-bound or sitting indefinitely?
- Is a safer access pattern available, such as just-in-time privileged access?
- Can the user both create and self-approve their own transactions?

**Separation of duties (SoD)** prevents one subject from holding combined permissions that create conflicts—for instance, creating vendors and approving payments to them. Reviews must surface toxic combinations, not just evaluate each role in isolation.

When an SoD exception is necessary, require business justification, tight scope, compensating controls, an independent approver, and an expiration date. Never allow exceptions to become permanent unreviewed rights.

## 10. Reviewing privileged access and non-human accounts

### 10.1. Privileged access

Administrative access can alter configurations, create accounts, read secrets, or disable security controls. Reviews must examine:

- Who is the owner and why is admin access required?
- Is a dedicated admin account used, separated from daily-use accounts?
- Can the rights be granted just-in-time with automatic expiry?
- Are MFA/phishing-resistant authentication and full audits enforced?
- Are break-glass accounts audited after every use?
- Are any privileges unused or lacking an owner?

### 10.2. Service accounts and workload identities

Service accounts do not have line managers like human employees. Reviewers must be service owners, application owners, or teams accountable for the workload. Verify:

- Which workload uses this identity?
- Who are the technical and business owners?
- Are permissions scoped to the exact APIs, resources, tenants, and environments?
- Are credentials rotated, time-bounded, and stored in a secret manager?
- Are there stale, unused, or unattributed keys/certificates?
- Does the workload still exist and still require the access?

Never automatically delete a service account simply because it shows no recent activity without understanding dependencies. However, ownerless or overly broad accounts must enter a time-bounded verification and risk-reduction workflow.

## 11. Risk-based access review

Not all entitlements carry equal risk. A risk engine can prioritize review items requiring closer attention:

- Administrative rights or ability to change policies.
- Permission to read, export, or share sensitive data.
- Accounts inactive for extended periods.
- Temporary permissions past expiration.
- Recently granted or anomalously modified permissions.
- Accounts lacking a clear manager or owner.
- Permission combinations violating SoD.
- Machine credentials with broad scope, no rotation, or unclear ownership.
- External or vendor accounts with production access.

Sample risk matrix:

| Risk level | Examples | Review approach |
| --- | --- | --- |
| **High** | Production admin, sensitive data export, break-glass | Frequent reviews, domain owners, potentially dual approval. |
| **Medium** | Business roles modifying data or approving workflows | Periodic confirmation by manager and application owner. |
| **Low** | Read access to low-sensitivity internal documents | Broader periodic cycle or event-driven review. |

Risk scores are prioritization signals only. Never automatically conclude a person is risky solely from location, device, or IP. Revocation decisions must rest on entitlements, job duties, authoritative data, and explainable policy.

## 12. Workflow of an access review campaign

~~~mermaid
flowchart TD
    A["Define scope and schedule"] --> B["Collect identities, roles, and entitlements"]
    B --> C["Clean data, assign owners, and score risk"]
    C --> D["Generate review items and assign reviewers"]
    D --> E["Reviewer inspects access and context"]
    E --> F{"Decision"}
    F -->|Retain| G["Approve + justification"]
    F -->|Revoke/reduce| H["Revoke or modify request"]
    F -->|Missing info| I["Escalate to owner"]
    I --> E
    G --> J["Record evidence"]
    H --> K["Provisioning executes"]
    K --> J
    J --> L["Reconcile actual state"]
    L --> M["Close campaign and report"]
~~~

A campaign typically proceeds through:

1. **Define:** specify systems, permission types, tenants, reviewers, and deadlines.
2. **Collect:** snapshot entitlements and metadata from trusted sources.
3. **Assign:** assign reviewers who understand the need and hold authority.
4. **Review:** surface permission, description, grant reason, last used, and risk.
5. **Decide:** record approve, revoke, modify, exception, or escalate.
6. **Enforce:** dispatch decisions to provisioning workflows and target systems.
7. **Reconcile:** read back actual state to confirm permissions changed.
8. **Close:** summarize outcomes, open exceptions, and audit evidence.

Never close a campaign merely because reviewers clicked buttons. Revocation decisions must be enforced and reconciled in target systems.

## 13. Enforcing decisions and synchronizing state

Decisions in a review tool rarely alter permissions directly across every application. They flow through provisioning workflows or connectors.

For example, a reviewer revokes a group membership:

1. Record decision and request ID.
2. Verify actor authority to request the change in the tenant.
3. Dispatch command to identity governance/provisioning service.
4. Provisioning service updates the group or entitlement at the authoritative source.
5. Connectors sync changes to target apps via SCIM or dedicated APIs.
6. System reads back actual state and records the outcome.
7. If a connector fails, hold status `pending`, retry within bounds, and escalate; never report revoked before confirmation.

~~~mermaid
sequenceDiagram
    participant R as Reviewer
    participant I as Identity governance
    participant P as Provisioning service
    participant A as Application
    participant E as Evidence store
    R->>I: Revoke entitlement
    I->>I: Verify reviewer authority and policy
    I->>E: Save decision + request ID
    I->>P: Send revoke request
    P->>A: Update role/group
    A-->>P: Execution outcome
    P-->>I: Provisioning status
    I->>A: Reconcile actual entitlement
    A-->>I: Current state
    I->>E: Record outcome and completion time
~~~

Distributed systems require idempotency, retries, dead-letter handling, and periodic reconciliation. Repeated revoke commands must not trigger unintended side effects. If a target app lacks API revocation, use a manual workflow with an owner, deadline, and completion proof.

## 14. Managing exceptions and overdue decisions

Some access must stay temporarily to prevent operational disruption, such as operational access during handover. Exceptions require:

- Specific business justification.
- Exact entitlement and scope.
- Appropriate independent approver.
- Compensating controls such as heightened monitoring or just-in-time-only access.
- Start date and expiration date.
- Accountable person to renew or revoke.
- Re-review prior to expiration if continuation is needed.

Never permit exceptions without expiration dates or infinite auto-renewals. When reviewers fail to respond, policy must define escalations, reminders, and risk-based default actions. Privileged or sensitive data access may suspend after a grace period; critical operational access requires impact assessment and replacement planning prior to revocation.

## 15. Audit evidence and quality metrics

A review must preserve enough evidence to answer:

- Which permissions were reviewed?
- Who were the reviewers and what authority did they hold?
- What data did reviewers see at decision time?
- What was the decision, reason, and timestamp?
- Were there exceptions, additional approvals, or SoD conflicts?
- Were revocation decisions enforced in target systems?
- Does actual post-execution state match?

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Review completion rate | Percentage of review items decided on time. |
| Revocation completion time | Time from decision to actual permission revocation. |
| Overdue privileged access | Number of privileged rights unreviewed or past due. |
| Orphaned entitlement count | Number of permissions lacking an owner or clear purpose. |
| Exception age | Age of open exceptions. |
| Reconciliation mismatch | Cases where review tool state differs from target systems. |
| Repeated approval rate | Rate of repeat approvals lacking new justification; signal to audit review quality. |

Audits require integrity, access control, and retention policies. Never store secrets, passwords, private keys, tokens, or unnecessary personal data inside review evidence.

## 16. Sample review data and processing logic

A review item can be modeled as:

~~~json
{
  "campaignId": "q4-prod-access-review",
  "principalId": "user-42",
  "tenantId": "tenant-a",
  "resource": "payments-production",
  "entitlement": "payment-approver",
  "grantedVia": "group-finance-leads",
  "risk": "high",
  "reviewerId": "manager-7",
  "decision": "revoke",
  "reason": "role-changed",
  "decidedAt": "2026-11-22T10:00:00Z",
  "executionStatus": "pending"
}
~~~

This is illustrative data, not a mandatory schema. Distinguish `decision` from `executionStatus`: a reviewer may have decided to revoke while the connector has not finished executing.

Decision processing pseudocode:

~~~ts
async function applyAccessReviewDecision(item, actor) {
  await policy.assertCanReview(actor, item);
  await policy.assertReviewerIsNotSubject(actor, item);

  const decision = await reviewStore.recordOnce({
    itemId: item.id,
    actorId: actor.id,
    decision: item.decision,
    reason: item.reason
  });

  if (decision.action === "revoke" || decision.action === "modify") {
    await provisioning.enqueue({
      requestId: decision.requestId,
      principalId: item.principalId,
      tenantId: item.tenantId,
      entitlementId: item.entitlementId,
      action: decision.action
    });
  }

  return decision;
}
~~~

This is conceptual pseudocode. Production code must verify reviewer authority, SoD conflicts, tenant, entitlement version, idempotency, additional approvals, and provisioning status. After enqueuing, workers must execute, retry within bounds, and reconcile with target apps.

## 17. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating successful login as valid permissions | Stale rights persist despite changed duties. | Review entitlements per lifecycle and current need. |
| Reviewing group names without inherited rights | Reviewers fail to grasp actual impact. | Display effective roles/entitlements and granting sources. |
| Assigning reviewers unfamiliar with the app | Uninformed approve/revoke choices. | Assign knowledgeable managers, application owners, or data owners. |
| Allowing reviewers to self-approve their own access | Conflict of interest and unchecked privileges. | Separation of duties and independent approvals. |
| Defaulting non-responses to approve | Excessive rights persist unchecked. | Deadlines, escalations, and risk-based default actions. |
| Revoking in tool without checking target apps | Actual permissions remain intact. | Provisioning tracking and reconciliation. |
| Immediately deleting ownerless service accounts | Risks breaking critical workloads. | Identify owners/dependencies and remediate safely with deadlines. |
| Exceptions without expirations | Temporary rights become permanent. | Enforce owner, reason, and expiration date. |
| Reviewing humans only while skipping API keys/workloads | Machine identities keep broad unmonitored access. | Include non-human identities in review scope. |
| Using last-used timestamp as sole evidence | Needed but rarely used access gets mistakenly cut. | Combine usage, job role, owner, and business purpose. |
| Closing campaigns before revocations execute | Reports misrepresent real access state. | Close only after reconciliation or explicit pending exceptions. |
| Failing to store snapshots and decision reasons | Cannot reconstruct audit evidence. | Store reviewer, context, decision, reason, and execution evidence. |

## 18. Access recertification implementation checklist

Before running a review campaign, verify:

1. Does the scope cover human users, privileged accounts, groups, roles, entitlements, and relevant non-human identities?
2. Is source data accurate, fresh, and reconcilable with target systems?
3. Does every entitlement carry a description, owner, granting source, tenant, environment, and risk rating?
4. Do reviewers have sufficient knowledge and authority for the access under review?
5. Are self-approvals blocked and SoD conflicts checked?
6. Are review frequencies driven by risk and lifecycle triggers?
7. Do approve/revoke/modify/exception/escalate decisions have clear semantics and reasons?
8. Are privileged rights, sensitive data access, external accounts, and service accounts prioritized?
9. Do exceptions have owners, compensating controls, and expiration dates?
10. Are revocation decisions sent to provisioning workflows with idempotency and audits?
11. Is actual state reconciled at target applications before closing the campaign?
12. Do overdue items follow risk-based escalations and default actions?
13. Does evidence capture snapshot, reviewer, context, decision, reason, and execution outcome?
14. Are revocation completion times, ownerless permissions, overdue exceptions, and mismatches tracked?
15. Have nested groups, inherited permissions, tenant isolation, connector failures, retries, and race conditions been tested?

**Conclusion:** Access recertification confirms that access rights remain necessary and properly scoped throughout the account lifecycle. An effective process requires complete entitlement data, informed reviewers, justified decisions, time-bound exceptions, and provisioning reconciled against target systems. Review both privileged accounts and service/workload identities; successful authentication never implies old permissions remain valid.
