# Identity Source of Truth

## 1. The Problem: When Multiple Systems Claim an Identity Is Active

Suppose a company has an HR system (HRIS), an Identity Provider (IdP), a Customer Relationship Management (CRM) app, a Git platform, and cloud services. An employee named **Lan** resigned:

- HRIS recorded the contract ending at the end of yesterday.
- The IdP still shows the account as `active` because a sync job failed.
- The CRM stores a stale copy of the attribute `department = Sales` from three months ago.
- The cloud app has an admin role granted manually that is not recorded in the IAM tool.

If you ask **“Is Lan still a valid employee?”**, HRIS may have the authority to answer. If you ask **“Is Lan's CRM account currently active?”**, you must inspect the CRM. If you ask **“Which permissions is Lan allowed to have?”**, you must evaluate policies and approvals. These three questions are related, yet they cannot be delegated to the same data field or the same system.

An **identity source of truth (authoritative source)** is a data source recognized by the organization as **having authority to determine one or a group of identity events or attributes**. In identity lifecycle management, this source initiates and confirms key transitions such as **Joiner, Mover, and Leaver**.

The objective of this lesson—in the **IAM Lifecycle Overview** chapter and the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module—is to understand how to obtain trustworthy identity data from appropriate sources, translate it into accounts and permissions in the IdP and applications, and reconcile outcomes to prevent **residual access**. Components such as SSO, SCIM, RBAC/ABAC, service account management, and auditing are all part of this process.

## 2. Concepts to Distinguish

| Concept | Role | Example |
| --- | --- | --- |
| **Source of truth / authoritative source** | Source granted authority over specific data or events | HRIS decides the employment end date |
| **System of record (SoR)** | System storing official business records; often the origin for a data domain | Contract and department records in HRIS |
| **Identity registry** | Store maintaining stable identity IDs, source links, and governance status | Record `identityId=person-1042` in IAM |
| **IdP / directory** | Manages accounts, login attributes, and issues authentication info | Microsoft Entra ID, Okta, or internal directory account |
| **Provisioning target** | System receiving create, update, and lock commands for accounts/permissions | CRM receiving SCIM requests from IAM |
| **Policy authority** | Where access rules and approvals are governed | IGA, RBAC/ABAC policy store, and data owners |
| **Actual-state source** | Where actual account/permission state is observed | Current group membership and account list in CRM |
| **Audit trail** | Evidence of source, decision, action, and outcome | JML event logs, approval tickets, revocation confirmations |

A **system of record** is often chosen as the source of truth for certain attributes. However, one should not infer that a single application is the **sole source for everything**: HRIS may be authoritative for termination dates without knowing web session state in the CRM. The IdP may supply reliable authentication data without becoming the source deciding HR contracts.

### Source of Truth Is Not the Same as the Fastest Place to Read Data

An application may cache department values for fast authorization decisions. A cache is a **copy** that can go stale. When values disagree, authority belongs to **the authoritative source for that field**, after which copies must be corrected and policies re-enforced.

### Authority Per Attribute, Not Necessarily One Source for the Whole Identity

For instance, start date and contract type belong to HRIS; MFA enrollment status belongs to the IdP; application permissions belong to app owners or IGA policy; service account ownership belongs to the service catalog. This model is called **attribute-level authority** when the organization explicitly assigns accountability per attribute group.

## 3. Why Choosing the Wrong Source of Truth Creates IAM Risk

### 3.1. Account Active Even After Relationship Terminated

If IAM reads the `active` flag in the IdP to conclude an employee is still working, it may ignore a Leaver notice from HRIS. An active IdP account is sometimes a **symptom of a deprovisioning failure**, not business proof that the employment relationship remains valid.

### 3.2. Granting Permissions Based on Stale Attributes

The CRM still holds `department=Support` from last month, while HRIS already shows `department=Finance`. If the CRM uses the stale attribute for ABAC evaluation, the user can continue viewing support data or be wrongly denied in their new role.

### 3.3. Duplicate Identities Caused by Email Changes

Names, emails, and usernames can change or be reused. If an application uses email as the sole unique key to match records, an email change can create a new account while the old account becomes an **orphan account** missed during Leaver events.

### 3.4. Manually Granted Permissions Without Justification

IAM believes the user only has read access, but an application admin added an `admin` role. Actual permission state in the application drifts from the target entitlement set. Without reconciliation, this drift can persist indefinitely.

### 3.5. Ownerless Workload Identities

A service account was created during project deployment, and later the app was retired. Without a service catalog or owner source, IAM receives no service-retirement event and the credentials keep existing.

**Lesson:** managing sources of truth is a prerequisite for security, consistency, onboarding speed, and auditability—not merely a data-sync problem.

## 4. Identifying Authoritative Sources by Identity Type

Enterprises usually manage multiple identity types:

| Identity Type | Common Authoritative Source | Key Events | Additional Responsibilities |
| --- | --- | --- | --- |
| **Employees** | HRIS and approved HR workflows | Hiring, start, position transfer, departure | Manager and department, effective timestamp |
| **Interns** | HRIS or program management system | Start, extension, internship end | Duration, supervisor, appropriate scope |
| **Contractors** | Contract system, vendor management, internal sponsor | Signing, renewal, project change, expiration | Sponsor/owner, expiration date, and scope |
| **External partners** | Partner management system or partner verification workflow | Invitation, approval, change, termination | Business relationship owner, sharing conditions |
| **Customers** | Customer account system and product identity workflows | Registration, verification, changes, account closure | Data consent, self-service, privacy policies |
| **Service accounts / workloads** | Service catalog, deployment platform, IaC, or service registry | Deployment, scope change, owner change, decommissioning | App owner, environment, credentials, expiry |
| **Emergency privileged accounts** | Approved security procedure, PAM system | Creation/activation, usage, post-use audit, revocation | Reasonable independence during IdP outage and audited |

Do not assume every identity type originates in HRIS. For contractors, an **active contract** and **accountable sponsor** may be the basis; for workloads, deployment state and ownership may come from technical systems.

### What If the Source Data Lacks a Suitable Record?

If an identity lacks a trustworthy source, the organization needs an **exception verification workflow** before granting access. For example, an external user lacking a contractor record yet may have an onboarding request created, while sensitive privileges wait for relationship and sponsor confirmation. One should never manually set `active=true` in the IdP to bypass controls.

## 5. Building an Attribute-Level Authority Matrix

An **authority matrix** specifies which person or system is permitted to modify each data group, and which systems only read or receive copies.

| Attribute / Decision | Suggested Authoritative Source | Consumers | Conflict Rule |
| --- | --- | --- | --- |
| `personId`, contract status | HRIS | IAM, IdP, applications | Prioritize verified source; check stable key |
| `employmentStatus` and end date | HRIS | IAM, IdP, SCIM targets | Valid Leaver event can trigger urgent revocation |
| `department`, `jobRole`, `manager` | HRIS or authorized org workflow | IAM, policy engine, directory | Do not let stale app copies overwrite back automatically |
| Contractor `contractEndAt` | Contract/vendor management | IAM and relevant apps | Do not extend access upon expiry without valid renewal |
| `mfaEnrollment`, authenticator status | IdP / authentication system | Applications and policy engine | HRIS does not decide valid auth devices |
| Out-of-baseline `roleAssignment` | IGA/approval workflow or resource owner | Applications, PDP/PEP | Record approval, owner, expiry; check SoD |
| `targetAccountId`, is account active? | Target application | IAM/reconciliation | Observe actual state at target; desired state comes from policy |
| `serviceOwner`, `environment` | Service catalog and service owner | IAM, cloud, workload IAM | Require owner before retaining sensitive access |
| Are tokens/sessions still valid? | IdP/token issuer and resource server per architecture | Resource-protecting systems | Evaluate per actual token/session mechanism |
| `dataClassification`, resource owner | Data catalog / data owner | PDP / applications | Do not trust client-asserted labels |

This matrix is an example, **not a mandatory org chart**. In some places project permissions come from a project management tool; in others HRIS does not track technical teams accurately. The core requirement is to **clearly designate the source, accountable party, conflict resolution rules, and change evidence**.

### Write Authority vs. Read Authority

An application can **read** the `department` attribute from the IdP via SSO to perform ABAC. This does not grant the application authority to **write `department` back into HRIS**. Avoid unruled bidirectional flows that easily cause update loops.

## 6. Data Model: Stable Identity ID and Account Linkages

One person may be represented across many systems:

```mermaid
flowchart TD
    H["HRIS<br/>sourcePersonId = HR-00482"] --> I["Identity registry<br/>identityId = person-1042"]
    I --> D["IdP account<br/>idp-user-482"]
    I --> C["CRM account<br/>crm-user-114"]
    I --> G["Git account<br/>git-user-731"]
    I --> CL["Cloud principal<br/>cloud-principal-52"]
    H -->|"JML + authoritative attributes"| P["IAM / policies"]
    I --> P
    P -->|"Sync and revoke"| D
    P --> C
    P --> G
    P --> CL
```

**Identity ID** should be stable and linkable to a trusted source identifier. **Account IDs** issued by each system may differ. Consider a mapping table:

| Identity ID | Source Key | System | Tenant | Account ID |
| --- | --- | --- | --- | --- |
| `person-1042` | `hris:HR-00482` | IdP | `company` | `idp-user-482` |
| `person-1042` | `hris:HR-00482` | CRM | `company-prod` | `crm-user-114` |
| `person-1042` | `hris:HR-00482` | Git | `engineering` | `git-user-731` |

Notes:

1. **Email and name are not immutable keys.** Emails can change and be reused.
2. **ID scope must be clear.** `accountId=123` is only unique within a single system/tenant; multi-org sources require full namespacing.
3. **Do not auto-link accounts by unverified email.** Wrong mappings can hand one person's permissions to another.
4. **Separate lifecycle status from account status.** HRIS may confirm a person left while an app still reports `active` until sync is repaired.
5. **Preserve source/provenance metadata.** Know where the record came from, when it was updated, and who or which version confirmed it.

### Example Identity Record in IAM

```json
{
  "identityId": "person-1042",
  "identityType": "workforce",
  "authoritativeKey": {
    "sourceSystem": "hris",
    "sourceTenant": "company",
    "sourceSubjectId": "HR-00482"
  },
  "lifecycleStatus": "active",
  "attributes": {
    "department": "Finance",
    "managerIdentityId": "person-0017"
  },
  "sourceVersion": 25,
  "effectiveAt": "2026-11-23T08:00:00+07:00"
}
```

This is an illustrative model. In practice, source metadata and individual attributes may be separated into distinct tables to track provenance; not every system provides `sourceVersion`.

## 7. Event Flow from Source of Truth to IAM

In JML, IAM must ingest verified events to produce the **desired** identity state and entitlement set.

```mermaid
flowchart TD
    S["Authoritative source<br/>HRIS / contract / service catalog"]
    S --> E["Change event with ID and effective date"]
    E --> V{"Trusted source?<br/>Valid mapping?<br/>New version?"}
    V -->|"No"| Q["Reject or route to data handling"]
    V -->|"Yes"| I["Update identity registry"]
    I --> P["Compute target permissions<br/>RBAC/ABAC + approvals"]
    P --> T["SCIM / API / connector to IdP and apps"]
    T --> R["Read actual state and reconcile"]
    R -->|"Drift"| X["Retry, alert, exception handling"]
    X --> T
    R --> A["Audit: source → decision → outcome"]
```

An event must minimally specify:

- **Source and subject:** `sourceSystem`, `sourceSubjectId`, `identityId`, or trusted mapping data.
- **Change type:** Joiner, Mover, Leaver, or specific attribute change.
- **Timestamps:** `effectiveAt`, recorded time, and processing time in a consistent time zone.
- **Ordering/version:** revision number or mechanism to query the latest state so old events cannot overwrite newer ones.
- **Event identifier:** `eventId` to support deduplication and auditing.
- **Approval context:** if the change includes exception or privileged permissions.

Example Mover event:

```json
{
  "eventId": "hr-event-2051",
  "sourceSystem": "hris",
  "sourceSubjectId": "HR-00482",
  "eventType": "employee.department.changed",
  "sourceVersion": 26,
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "changes": {
    "department": {"from": "Support", "to": "Finance"},
    "jobRole": {"from": "SupportAgent", "to": "FinancialAnalyst"}
  },
  "correlationId": "iam-jml-892"
}
```

**An incoming event does not grant permissions by itself.** IAM must still check policies, approvals, SoD conflicts, and application state.

## 8. How Does the Source of Truth Drive Joiner?

**Joiner** begins when an authoritative source confirms a person or workload is eligible to enter the system.

### Typical Steps

1. HRIS or contract system verifies the relationship, source ID, manager/sponsor, start date, and end date if any.
2. IAM looks up the identity by stable identifier, checking for duplicates or rehires.
3. IAM creates the identity in a pending state (if before the effective date) and links accounts to the right tenant.
4. **RBAC** policies compute baseline permissions per job duties; **ABAC** may constrain by department, region, or status.
5. Out-of-baseline permissions require approval; privileged access may require JIT/PAM and time bounds.
6. Provision accounts via IdP, SCIM, or appropriate connectors; prepare SSO/MFA per policy.
7. On the effective date, verify accounts are active and required permissions are actually granted in target systems.

**Example:** An employee accepted an offer letter but has not reached their start date. HRIS is the source confirming the effective date; IAM may stage a pending account in advance, but should not open sensitive data access ahead of time.

### Why Should the IdP Not Independently Decide a Valid Joiner?

An IdP account can be created by an admin or IT staff. The mere existence of an account **is not proof** that an employment/contract relationship was verified. IAM needs a valid authoritative source basis before computing baseline access.

## 9. How Does the Source of Truth Drive Mover?

**Mover** is a change in role, department, project, manager, contract type, or scope. The user usually keeps the same identity and login account, while the target entitlement set must change.

Suppose HRIS moved **Lan** from Support to Finance:

| Component | Old State | Desired State |
| --- | --- | --- |
| Department | Support | Finance |
| CRM role | `SupportAgent` | Revoke if support duties ended |
| Finance role | None | `FinanceViewer` per policy/approval |
| IdP account | Active | Remains active while relationship is effective |
| MFA level | Per old policy | May require stricter policy for sensitive financial actions |

IAM can compute the diff:

```text
Actual permissions:
  {crm.ticket.read, crm.ticket.update, docs.read}

Target permissions:
  {finance.report.read, docs.read}

Permissions to revoke:
  {crm.ticket.read, crm.ticket.update}

Permissions to grant:
  {finance.report.read}
```

The target entitlement set depends on more than `department`: critical financial permissions may require resource-owner approval, tenant restrictions, separation of duties, or time limits.

### Risk When HRIS Updates but Tokens Still Hold Stale Attributes

If an application uses a `department=Support` claim stored in an old token/session for ABAC decisions, an accurate HRIS update may not block access immediately. Depending on risk, the system needs appropriate session/token lifetimes, attribute refresh mechanisms, online status checks, or session invalidation.

**The source of truth determines the right state; actual enforcement also depends on data freshness at the policy evaluation point.**

## 10. How Does the Source of Truth Drive Leaver?

**Leaver** begins with an event ending a relationship or usage purpose. For employees, HRIS may be the source. For contractors, contract expiration or a sponsor's decision may be the basis. For workloads, a decommission signal from the service catalog/deployment system is needed.

After a valid Leaver event, the target entitlement set is normally **zero remaining access paths**, even if accounts/records are retained for archiving.

| Target | Source Status | Desired IAM Status | Target Verification |
| --- | --- | --- | --- |
| HR relationship | Terminated | Identity has no usage rights | HRIS event recorded |
| IdP | Possibly Active | Login blocked / disabled | Inspect IdP and session policy |
| CRM | Possibly Active | Account inactive and permissions revoked | Read back CRM account/permissions |
| Git/PAT | Tokens may remain | Related tokens/credentials revoked | Token inventory and confirmation |
| Cloud roles | Admin group may remain | No privileged access remaining | Reconcile cloud IAM |
| Ownership | Resources managed by departing user | Transferred to valid owner | Confirm repository/workflow/service accounts |

**Never use a status flag from a single target system as the sole condition deciding Leaver is complete.** A target can reflect drift, and that drift itself needs remediation.

### Emergency Cases

In high-risk incidents, an authorized contact outside normal HR flows may issue an emergency lockout command. Design must define authority, approval controls, and logging for that action. One should not wait for a routine HRIS sync cycle if policy permits immediate lockout.

## 11. IdP, SSO, and SCIM: Copies and Enforcement Mechanisms

A common confusion is treating **the IdP as the “source of truth” for everything merely because users log in via the IdP**.

In reality:

- The **IdP** is a trusted source for many **authentication** facts, accounts, and certain attributes/permissions managed there.
- **SSO** uses SAML or OpenID Connect so applications trust the IdP's login results.
- **SCIM** supports managing **account lifecycles and groups/attributes** via API. SCIM is not a login protocol.
- **RBAC/ABAC** determines permissions based on roles, attributes, resources, and context. Final decisions must be enforced by applications/APIs.
- **IGA** governs requests, approvals, recertification, and permission exceptions.
- **PAM** controls administrative rights and privileged access paths.

A typical flow:

```mermaid
sequenceDiagram
    participant H as HRIS
    participant M as IAM / IGA
    participant I as IdP
    participant C as CRM App
    participant U as User
    H->>M: Joiner / Mover / Leaver event
    M->>M: Validate source and compute target permissions
    M->>I: Create / update / disable account
    M->>C: Provision / deprovision via SCIM/API
    C-->>M: Operation result
    M->>C: Read back state
    C-->>M: Actual account / roles
    U->>I: Authenticate when eligible
    I-->>C: Valid SSO assertion/token
    C->>C: Check permissions on action/resource
```

In an application, SCIM's `active=false` field may be the way to disable an account. However, how existing sessions, local roles, and tokens are enforced depends on each vendor's capabilities. **A successful SCIM command does not automatically prove old sessions/tokens are invalidated.**

## 12. Desired State and Actual State

Two distinct data layers should be maintained:

1. **Desired state:** the identity, account, and permission states allowed per authoritative sources, policies, approvals, and effective dates.
2. **Actual state:** the actual account, group/permission, session, or credential states inside applications/IdP.

Example:

| Source / Component | Value | Role in Decision |
| --- | --- | --- |
| HRIS | `employmentStatus=terminated` | Authoritative source: relationship ended |
| IAM policy | No access when terminated | Desired state |
| IdP | `accountStatus=disabled` | IdP actual state: compliant |
| CRM | `accountStatus=active` | CRM actual state: drifted |
| Git | Personal token not yet revoked | Git actual state: needs remediation |

**Reconciliation** is the process of comparing desired and actual states, identifying drift, and triggering fixes or creating owned exceptions.

### Not All Systems Share Instant Consistency

Syncing via APIs, queues, or SCIM involves latency. Never assume one HRIS transaction atomically updates every application. Organizations need:

- risk-based revocation time targets;
- bounded retries, error tracking, and overdue alerts;
- confirmation at target systems, not just command-dispatch results;
- workflow states distinguishing `PENDING`, `PARTIAL_FAILURE`, `VERIFIED`, or equivalents;
- compensating controls if a target is failing while access risk is high.

## 13. Data Conflicts: Which Source Should You Trust When Two Disagree?

Suppose HRIS says `department=Finance` while the IdP says `department=Support`. If the authority matrix assigns `department` to HRIS, then **HRIS decides the desired value**; the IdP must be updated. Still, ensure the HRIS event is valid and effective rather than blindly overwriting.

A conflict-resolution process:

1. **Pinpoint the exact conflicting field.** Avoid flagging the whole identity wrong when only one attribute drifted.
2. **Consult the authority matrix.** Which source owns that field?
3. **Verify provenance.** Which system, tenant, subject ID, version, and timestamp produced the value?
4. **Evaluate effective time.** A future Mover should not alter permissions today unless permitted.
5. **Apply risk policy.** For sensitive access, unverified sources or unclear attributes should result in denial/holding grants or manual review.
6. **Fix copies and verify.** Send commands to target systems, read back results, and log audit records.
7. **Investigate root cause.** Broken API, circular sync, manual edit, or wrong mapping?

### When Two Sources Are Authoritative for Different Aspects

For instance, HRIS manages departments while a project owner manages the list of personnel granted project access. Someone has `department=Finance` yet holds approved read access to a project document repository. **Do not let one source mechanically veto all other attributes**; evaluate combined policies, scope, and expiration of each permission.

### When an Authoritative Source Is Unavailable

Organizations must define behavior when HRIS, IdP, or source APIs are temporarily down:

- Recently verified data may be kept for low-risk operations within an allowed window.
- Do not use stale data to automatically expand privileges without fresh justification.
- Already-received revocation events must be preserved, retried, and alerted.
- Special cases require confirmation by an authorized owner and auditing.

No single default behavior fits every application; priorities depend on the impact of false denial versus false allowance.

## 14. Event Ordering, Duplicates, Replay, and Idempotency

Even a trusted source of truth can send duplicate events or experience delayed delivery. Mishandling events can reopen permissions after Leaver.

### Old Events Arriving After Newer Events

Example:

1. 08:00: HRIS emits `Mover v14`: transfer to Finance.
2. 09:00: HRIS emits `Leaver v15`: immediate termination.
3. 09:01: IAM receives and processes `Leaver v15`, locking accounts.
4. 09:05: `Mover v14` arrives late.

If IAM treats `Mover v14` as a new request, it might re-grant finance access to a departed employee. **Versioning or querying the latest authoritative state** must prevent this.

### Duplicate Events

The same `eventId` may arrive twice. Handlers must be **idempotent**: processing a second time does not create duplicate accounts or grant extra unintended permissions. Idempotency is also needed in target app calls, as a receiver may time out after already applying the change.

### Pseudocode for Sourced and Versioned Processing

```text
processIdentityEvent(event):
    verifyTrustedSource(event.source, event.signature)
    identity = resolveStableIdentity(event.sourceSubjectId)

    if isStaleOrDuplicate(event, identity.lastProcessedVersion):
        audit("ignored-stale-or-duplicate", event)
        return

    desired = calculateDesiredIdentityAndAccess(
        authoritativeAttributes = fetchOrValidateSourceState(event),
        lifecycleRules = activeJmlRules,
        authorizationPolicy = approvedPolicy,
        approvals = validApprovals
    )

    commitDesiredStateWithVersionCheck(identity, event.version, desired)

    for target in mappedTargetSystems(identity):
        actual = readActualAccountAndRights(identity, target)
        changes = diff(actual, desired.forTarget(target))
        result = applyChangesIdempotently(target, changes)
        recordAuditAndVerification(event, target, result)

        if result.failedOrUnverified:
            queueRetryAndEscalate(target, event)

    reconcileAllTargetSystems(identity)
```

This is **illustrative pseudocode**, not production-ready code. Real systems must handle concurrency, durable commits/queues, event source authentication, scheduled changes, and emergency actions.

## 15. Identity Sources for Service Accounts and Workloads

For workloads, **“who confirms this service still exists and needs access?”** is just as important as HRIS is for employees.

For example, service `billing-worker` has:

| Information | Authoritative Source |
| --- | --- |
| Service name/purpose | Service catalog or architecture record |
| Accountable team | Service ownership registry |
| `production`/`staging` environment | Deployment/IaC and platform policy |
| Deployment status | Pipeline/deployment controller |
| Queue-read, storage-write permissions | IAM policies and resource owners |
| Cloud/workload identity and credentials | Cloud platform or workload management system |
| Retirement timestamp | Approved decommission workflow |

A service account can be created manually in the cloud, yet that **does not prove** a valid workload owns it. If the app was retired or no owner can be found, the system must evaluate and revoke/restrict permissions based on risk.

### JML for Workloads

- **Joiner:** verify service, owner, environment, purpose; grant machine identity and minimal permissions.
- **Mover:** service changes team, environment, or function; update owner and recompute permissions, credentials, and trust.
- **Leaver:** deployment stops or service is retired; revoke associated service principals, tokens/keys, roles, and trust relationships.

Prefer **workload identity federation** and short-lived credentials over long-lived static secrets when supported by the platform. Do not share one credential across multiple apps if it prevents identifying which workload performed an access.

## 16. Impact of Attribute Sources on RBAC and ABAC

### RBAC: Roles Driven by Organizational Sources

RBAC can assign the `SupportAgent` role when HRIS confirms `jobRole=Support`. Upon a Mover event to Finance, the support role must be evaluated and revoked.

However, a job title from HRIS is not automatically sufficient to grant all permissions: `FinanceApprover` may require approval from the finance system owner and separation of duties (SoD) checks. Hence **authoritative attributes + policy + valid approvals** must be combined.

### ABAC: Attributes Must Be Trusted and Fresh

An example rule:

```text
PERMIT customer.read IF
    subject.employmentStatus == "active"
    AND subject.department == "Support"
    AND subject.tenantId == resource.tenantId
    AND subject.region == resource.region
    AND session.authenticationAssurance >= requiredAssurance
ELSE DENY
```

If `department` is wrong or stale, the ABAC decision can be wrong. Policy design must specify the attribute provider, cache TTL, refresh method, and fallback behavior when the source is unavailable.

**Do not trust client-supplied attributes** like `department=Finance` in request bodies/queries to grant access. The Policy Enforcement Point (PEP) and Policy Decision Point (PDP) must rely on trusted sources.

### Relationship to SSO Claims

OIDC ID tokens and SAML assertions may carry certain user attributes. Those claims are **representations at issuance time**, not live HRIS state by default, and do not automatically authorize API access. For sensitive privileges, applications/resource servers must verify appropriate constraints and manage claim/token freshness.

## 17. Ownership, Governance, and Privacy

A source of truth needs an **operational owner**, not just a technical endpoint.

| Responsibility | Typically Accountable Party |
| --- | --- |
| Verify and update employment relationships | HR and authorized managers |
| Manage contractor/partner agreements | Procurement/vendor management, sponsors |
| Identity mapping and JML rules | IAM/IGA |
| Role/policy access grants | Application owners, data owners, Security/IAM |
| IdP/SSO/MFA administration | IAM or identity platform team |
| Account, token, and session enforcement in apps | Application owners, operations teams |
| Workload ownership | Service owners, Platform/DevOps |
| Auditing and log protection | Security, audit/compliance per assigned duties |

When a field is manually edited, it must be clear **who is allowed to edit it**, whether approval exists, and whether source sync will overwrite it. Edit access on an application copy does not confer authority to alter the original source data.

### Data Minimization and Protection

- Sync only attributes needed for authentication, authorization, and operations.
- Do not pack entire HR records into tokens, logs, or unrelated applications.
- Protect data from authoritative sources in transit and at rest.
- Apply access controls to provisioning APIs, audit logs, and identity data.
- Define retention periods, correction workflows, and privacy request handling per policy.
- Avoid writing passwords, access tokens, secrets, or unnecessary sensitive data into audit logs.

Identity data underpins security decisions, so unauthorized modification of an attribute can directly cause unauthorized access.

## 18. Auditing: Proving Where Data Came From and How Permissions Changed

An IAM event is well auditable when you can trace **source → value/version → decision → target task → verification outcome**.

Illustrative log example:

```json
{
  "eventType": "identity.lifecycle.changed",
  "eventId": "hr-event-2051",
  "source": "hris",
  "sourceSubjectId": "HR-00482",
  "sourceVersion": 26,
  "identityId": "person-1042",
  "change": {
    "department": {"from": "Support", "to": "Finance"}
  },
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "targetSystem": "crm",
  "targetAccountId": "crm-user-114",
  "operation": "revoke",
  "entitlement": "support.ticket.update",
  "policyVersion": "policy-2026-12",
  "result": "success",
  "verifiedAt": "2026-12-01T02:00:31Z",
  "correlationId": "iam-jml-892"
}
```

Real logs may split source events and per-system outcomes into multiple records joined by correlation ID. The example content is not a standard schema.

A trustworthy audit must answer:

1. Who or which system had authority to emit the change?
2. Which identity was mapped from the source key?
3. Which attribute changed, and when did it take effect?
4. Which policy and approval drove the permission change?
5. Which application/account executed it?
6. When was the actual outcome verified?
7. If an error occurred, who handled it and is the exception closed?

## 19. Measuring Source of Truth and Sync Quality

Evaluating an IAM program goes beyond counting accounts. These metrics reveal source reliability and access control effectiveness:

| Metric | Practical Meaning |
| --- | --- |
| **Identity linkage coverage** | How many accounts link to a valid identity and authoritative source |
| **Orphan account count** | How many accounts lack a verifiable identity/owner |
| **Source-data conflict rate** | Rate of attribute conflicts between primary sources and copies |
| **Attribute freshness** | Latency from source change until the attribute is used in apps/policies |
| **JML event processing latency** | Time from effective/recorded timestamp until IAM processes the event |
| **Leaver revocation latency** | Time from valid Leaver event until each target confirms access blocked |
| **Reconciliation closure rate** | Percentage of drifts remediated and verified complete |
| **Stale event rejection** | Ability to detect and reject stale/duplicate events; investigate spikes |
| **Workload ownership coverage** | Percentage of service accounts with identified owner, purpose, and deployment state |
| **Unauthorized attribute-change alerts** | Edits made without authority or valid approval |

SLO/SLA thresholds must align with each system's risk and capability. For example, attributes governing admin rights may require stricter freshness than profile display attributes.

### Misleading Metrics to Watch Out For

`100% HRIS records synchronized` does not mean all permissions were successfully revoked. HRIS-to-IdP sync may succeed while the CRM still holds an active account. You must measure **execution results across all relevant target systems**, especially for sensitive access.

## 20. Common Misconceptions

| Misconception | What Is Wrong? | Correct Understanding |
| --- | --- | --- |
| “There is one source of truth for all IAM data” | A single system rarely has authority over all attributes and target states | Build an authority matrix by identity type and attribute |
| “The IdP is the HRIS” | The IdP manages authentication/accounts, not necessarily employment contracts | HRIS confirms relationships; IdP enforces login per policy |
| “Email is an immutable ID” | Emails change or are reused | Use stable IDs and source/tenant mappings |
| “HRIS saying terminated means access is revoked” | Apps, tokens, and sessions may remain valid | Deprovision, revoke, read back, and reconcile |
| “An app saying active means the employee is still valid” | The app may not have synced the Leaver event yet | Authoritative sources define relationships; apps reflect actual state |
| “Having SCIM means the entire lifecycle is fully automated” | Not all apps support groups/sessions/tokens equally | Verify supported scope and actual outcomes |
| “Having SSO means no target account management needed” | Local accounts and roles can still exist | Manage provisioning and deprovisioning separately |
| “Updated source data guarantees ABAC is always right” | Tokens or attribute caches may be stale | Control freshness and enforce policies at the API |
| “Service accounts don't need a source of truth” | Residual keys or ownerless workloads | Use service catalogs/owners and decommission events |
| “Retrying old events is always safe” | Old Mover events can re-grant permissions after Leaver | Versioning, idempotency, and desired-state checks |

## 21. Case Study Exercises

### Scenario A: Departed Employee Still Active in IdP

HRIS marks `terminated` as of 18:00. The IdP suffered a sync failure and still allows login at 19:00.

**Question:** Which system is authoritative for the employment relationship? What checks confirm Leaver is complete?

**Solution guide:** HRIS is the designated business source. The IdP represents actual state needing correction. IAM blocks access per valid workflow, handles target apps and tokens/sessions, and records revocation verification timestamps.

### Scenario B: New Email Creates Two Accounts

An employee changes email from `lan.old@example.org` to `lan.new@example.org`. The CRM auto-creates a new account on SSO login while the old account still holds permissions.

**Question:** Where did the mapping error originate? How is it fixed?

**Solution guide:** Never use email as the sole unique key. Identify the employee via stable source ID, locate the right target account, merge/manage duplicate accounts per system capability, revoke invalid access paths, and reconcile.

### Scenario C: Two Sources Both Permit Access

HRIS confirms the employee is in Finance, while a project tool shows the employee in a Support group for a 10-day handover.

**Question:** Is one of the two sources wrong?

**Solution guide:** Not necessarily. HRIS is authoritative for department; the project tool/approval may be authoritative for temporary handover access. Policy must combine conditions, limit scope/duration, and verify revocation after 10 days.

### Scenario D: Late Mover Arrives After Leaver

IAM processes Leaver version 18 before Mover version 17.

**Question:** Why shouldn't Mover version 17 be processed as a new event?

**Solution guide:** An older event could reactivate permissions. Reject by version or verify the latest state at the authoritative source, log an audit entry, and preserve the terminated desired state.

### Scenario E: Ownerless Service Account

A service principal has production data read access, while the service catalog marks the project as retired. The cloud account remains active.

**Question:** Which source determines whether the purpose is still valid? What action is required?

**Solution guide:** The service catalog and service owner must confirm whether the workload is still used. IAM reconciles cloud permissions and revokes roles/credentials if retired, or updates ownership and least privilege if the service is still validly running.

## 22. Identity Source of Truth Design Checklist

Before integrating a source or application with IAM, verify:

1. Is the **identity type** employee, partner, customer, or workload?
2. **Which source has authority** over existence, status, effective dates, and owner?
3. Is there an **attribute-level authority matrix** to prevent circular overwrites or unauthorized self-edits?
4. Are there **stable IDs and namespaces** for source/tenant to map accounts accurately?
5. Are **provenance, event ID, revision, and timestamp** captured to handle duplicates, delays, and out-of-order events?
6. On Joiner, who verifies the identity and decides baseline/exception access?
7. On Mover, does IAM **recompute target access and revoke old permissions**?
8. On Leaver, does the system block the IdP, app accounts, related sessions/tokens/credentials, and **verify** the outcome?
9. What exact scope do SSO/SCIM and connectors support, and which parts require supplemental handling?
10. Do RBAC/ABAC rules use **trustworthy and sufficiently fresh attributes**?
11. Are **desired state vs. actual state**, retries, and error alerts tracked?
12. Do workloads/service accounts have a clear **source, owner, and decommission event**?
13. Can audits trace **source event → policy/approval → target action → actual outcome**?
14. Are only necessary attributes shared and protected under data policy?

### Key Takeaways

**An identity source of truth is the authority recognized to determine identity events and attributes within a defined scope.** HRIS, contract systems, service catalogs, IdP, target applications, and IGA can each own **different types of truth**. Under Joiner–Mover–Leaver, IAM must pull data from the right sources, link identities to accounts via stable IDs, compute permissions under RBAC/ABAC, execute via IdP/SCIM/connectors, and **reconcile actual state**. Only when granted or revoked access is confirmed in target systems does an IAM program have evidence of reduced residual access.
