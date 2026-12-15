# Joiner flow

## 1. What is a joiner flow?

**Joiner flow** is the process of creating a digital identity, account, and initial access permissions for a person or entity newly joining an organization or service. In an enterprise environment, a joiner is typically a new employee, contractor, intern, or authorized partner. In a digital platform, a joiner may be a new customer completing registration. The process must identify the right subject, create a stable account, issue credentials securely, and enable only the necessary permissions once conditions have been approved.

Joiner is the first stage of the **account lifecycle**. It typically connects to mover workflows (role/unit/permission changes) and leaver workflows (termination of relationship, permission revocation). A properly created account without a trustworthy data source, without an owner, or with overly broad permissions remains a security risk.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, the joiner flow connects identity proofing, login identifiers, credentials, MFA/passkeys, SSO, sessions, authorization, and account recovery. The goal is to ensure the account is bound to the right principal, credentials are established over a trusted channel, and initial permissions accurately reflect the work relationship or intended use.

After this lesson, learners will be able to:

- Describe the steps from join request to an active account.
- Identify authoritative data sources and how subjects are correlated.
- Distinguish between identity record, account, login identifier, credential, and entitlement.
- Design approvals, role assignments, and least privilege.
- Choose automated provisioning, SCIM, just-in-time, or manual provisioning based on context.
- Bootstrap passwords, passkeys, and MFA securely for newcomers.
- Handle start dates, duplicate identities, retries, and provisioning failures.
- Record audits, protect data, and prepare for mover/leaver events.

## 2. Where does joiner sit in the account lifecycle?

The account lifecycle manages a principal from creation, active use, and modification through to disabling or deletion according to policy.

| Stage | Typical event | Expected outcome |
| --- | --- | --- |
| **Joiner** | New employee/member is approved | Identity record, account, credentials, and initial permissions |
| **Mover** | Change in department, role, project, or contract | Adjust entitlements, groups, and access scope |
| **Leaver** | Resignation, contract end, or leaving the service | Disable account, revoke sessions/tokens and permissions |
| **Rehire / Rejoin** | Former member returns | Restore or create a new relationship per policy, check identity correlation |
| **Suspension** | Leave of absence, investigation, or security risk | Temporarily lock or restrict access, preserve audit |
| **Recovery** | Lost credential or need to regain control | Verify account owner and re-issue credentials securely |

Joiner should not be treated as a single `INSERT` operation into a user table. It is a stateful multi-step workflow depending on source data, approvals, provisioning, credential enrollment, and the start time of the relationship.

### 2.1. Human identity and non-human identity

Joiner flows are typically described for humans, but organizations also create service accounts, workload identities, bots, or devices. These entities do not share the same proofing or credential bootstrap mechanisms as employees.

- **Human identity:** bound to a person; can use HR, sponsor, manager, identity proofing, and MFA.
- **Contractor/partner identity:** has a sponsor, external organization, contract, and expiration; permissions should be scoped by project.
- **Workload identity:** bound to a service or workload; uses certificates, workload federation, or managed secrets.
- **Device identity:** bound to a managed device; requires enrollment and posture checks.

Do not create a service account by borrowing an employee's email and treating it as a machine identity. Each principal type requires its own owner, lifecycle, credential, and policy.

## 3. Data sources and triggering events

A joiner flow requires a trustworthy triggering event. In an enterprise, the source is typically an HR Information System (HRIS), contractor management system, partner management system, or an approved recruiting workflow. For customers, the source may be a registration flow and verification evidence matching the service's risk level.

A triggering record may contain:

- Record ID or relationship ID issued by the source.
- Relationship type: employee, contractor, intern, partner, or customer.
- Full name and required attributes.
- Organizational unit, manager/sponsor, and job position.
- Start date, expected end date, and relationship status.
- Job family or job code used to determine initial permissions.
- Associated environment, tenant, or organization.
- Request ID and approval trail.

Not every field needs to be copied into the identity store. Select attributes needed for identification, authorization, contact, and operations; keep the authoritative source for frequently changing data where the architecture allows.

### 3.1. Authoritative source per attribute

A source may be authoritative for the employment relationship but not for every detail about the person.

| Attribute / decision | Potential authoritative source | Limitations |
| --- | --- | --- |
| Employee relationship, start date, employment status | HRIS or designated HR system | Does not by itself prove the person activating the account is that employee |
| Contractor relationship and duration | Contract/vendor system or sponsor workflow | Requires verifying the sponsor and contract scope |
| Job role, organizational unit | HR/job architecture or org management system | A job role does not automatically equate to technical permissions |
| Partner account | Partner registry and internal owner | Requires tenant, contract, and approved permissions |
| Legal identity | Proofing source compliant with law/purpose | Not every joiner requires collecting legal identity documents |
| Work email | Provisioned directory/mail system | Having a mailbox does not prove all permissions or identity |

Do not infer that a user has been identity-proofed simply because the HRIS contains a record. The HRIS confirms the relationship according to the HR system; the activation process still needs to bind the person performing it to the right invitation or account.

### 3.2. Determining effective time

An account may be prepared before the start date, but it should not access internal systems prior to the authorized time. Separate states such as pending, scheduled, active, and suspended.

If the start date is postponed, canceled, or changed, the workflow must update provisioning and credential activation. Do not let an old invitation automatically open access after the relationship has been canceled.

## 4. Identity correlation and preventing duplicate accounts

Before creating a new principal, the system needs to determine whether the person already has an identity record. Duplicate accounts can lead to fragmented permissions, duplicate data, hard-to-trace audits, or a single person holding multiple accounts with different protection levels.

Use a stable source identifier within an explicit namespace, such as an HR person ID within a tenant/organization. The internal subject ID issued by the identity platform will serve as the stable reference key across downstream systems.

Principles:

- Use `source system + source identifier` to correlate records, not just name or email.
- Keep the internal subject ID stable when email, username, or unit changes.
- Check old account status, rehire status, and relationship history.
- Do not automatically merge accounts solely because they share an email or phone number.
- When collisions or conflicting data occur, route to a controlled review.
- Record the match/merge decision and the approver.

### 4.1. Example of duplicate identity

An employee previously worked at the company with email `a@example.test`, left the company, and returned two years later. The HR system creates a new employment record, while the person ID remains stable. The joiner flow must identify this as the same identity principal per policy, update the employment relationship, and review old permissions/credentials.

If the email has already been reassigned to someone else, email cannot be used to merge accounts. If the person ID was changed by the source system, a verified mapping process is required instead of fuzzy matching by name and date of birth.

### 4.2. Do not let the client choose the principal

In an invitation or activation link, the token should reference a server-side enrollment transaction with an expiration and bound to the intended principal. Do not trust a subject ID, employee ID, or tenant ID sent by the browser in a form and create an account from those values.

## 5. Approvals and determining initial permissions

An account can be created automatically, but entitlements must come from an approved policy. A job title such as "Finance Analyst" should not automatically grant all permissions in financial systems without role mapping and scope checks.

The process must define:

1. Who requests account creation?
2. Who confirms the relationship and sponsor?
3. Who approves privileged permissions?
4. Which roles are assigned based on job code or job family?
5. Which permissions require separate approval?
6. When do permissions take effect?
7. Who is the owner responsible for review?

### 5.1. Role bundles and least privilege

Function-based role bundles can be used to grant a reviewed set of permissions. For example:

- Employee baseline: directory, email, and basic applications.
- Support agent: ticketing system and customer data within assigned scope.
- Finance analyst: financial reports required for the unit.
- Contractor project access: project workspace and repository for the contract duration.

Role bundles must be versioned and reviewed. Do not assign administrative roles or sensitive data access solely based on job title.

### 5.2. Combining RBAC with ABAC

RBAC helps manage permissions by role; ABAC adds conditions based on attributes such as tenant, department, location, contract status, device posture, or time window.

For example, a support employee may only access records belonging to their assigned customer group, during working hours, and while the employment relationship remains active. Holding a support role is not sufficient to bypass object-level or purpose checks.

### 5.3. Separation of duties

For privileged permissions, the requester, approver, and executor may need to be separated. For example, granting production administrator permissions or access to payroll data may require approval from both the owner and security. Do not allow a newcomer to self-approve their own permissions via an onboarding form.

## 6. Provisioning: creating accounts in target systems

Once the principal and permissions are approved, the identity platform can provision accounts to directories, email, SaaS, VPN, source control, HR tools, or internal applications.

Common models:

| Model | How it works | Pros / limitations |
| --- | --- | --- |
| **Central provisioning** | Identity platform creates and manages accounts in target systems | Centralized control; requires API/connector integration |
| **SCIM provisioning** | Uses the SCIM protocol to create/update/disable users and groups | Standardized identity exchange; still requires mapping and lifecycle logic |
| **Just-in-time (JIT)** | Application creates the account when the user first signs in via federation | Reduces pre-creation steps; prone to wrong permissions if mapping is loose |
| **Manual provisioning** | Admin creates the account via ticket/workflow | Fits legacy systems; slow and error-prone without audit |
| **Hybrid** | Creates central identity first, with some apps via JIT or manual | Flexible; requires a single source of truth for state and clear owners |

Provisioning is not authentication. SCIM creates or updates user resources; SSO verifies the user and issues login results. A provisioned account does not mean the user has signed in or set up credentials.

### 6.1. SCIM and lifecycle

SCIM (System for Cross-domain Identity Management) is commonly used to synchronize users and groups between an identity platform and target applications. Operations may include create, update, deactivate, and group membership management.

When implementing:
- Use a stable `externalId` per source and clear mapping to the internal subject.
- Protect SCIM endpoints with dedicated credentials, TLS, and least privilege.
- Validate schema, tenant, and uniqueness.
- Handle `PATCH`/`PUT` and `active` semantics according to the implementation.
- Do not treat email as the unique key if the system allows email changes.
- Record audits for create, update, group change, and deactivate.
- Run a reconciliation job to detect account drift.

A SCIM token or bearer credential can grant very broad provisioning permissions. Protect them like privileged credentials, rotate them, and revoke them if a connector is compromised.

### 6.2. Just-in-time provisioning

With JIT, an account is created when a user first signs in via an IdP. The RP can read claims to create a local profile. Issuer, audience, signature, subject, tenant, and mapping must be verified before creation.

Do not automatically grant sensitive roles based on claims from an untrusted IdP or unmanaged group values. JIT should use an issuer/client allowlist, approved attribute mappings, and minimal default roles. If approval is needed, the account can remain in a pending state until the owner confirms.

## 7. Credential bootstrap for newcomers

After the identity record is created, the user needs a secure way to set up their first credential. This is a sensitive step because an attacker could intercept the invitation or activation channel.

Key principles:

- Do not send default passwords or shared passwords over email/chat.
- Do not use date of birth, employee ID, or guessable information as an initial password.
- Use a random invitation/activation token with sufficient entropy, short lifetime, and single use.
- Bind the token to the enrollment transaction, principal, and purpose.
- Do not expose the token in analytics, referrers, or logs.
- Once the token is used, expired, or revoked, disallow reuse.
- Send a notification when the first credential is registered.
- If the user cannot complete it, use a recovery workflow with separate verification.

~~~mermaid
sequenceDiagram
    participant HR as HR Source
    participant ID as Identity Platform
    participant U as Newcomer
    participant OP as Identity Provider
    HR->>ID: Approved joiner event
    ID->>ID: Create principal and enrollment transaction
    ID-->>U: Invitation via verified channel
    U->>ID: Open invitation
    ID->>ID: Check token, expiry, and binding
    ID->>OP: Start credential enrollment
    OP->>U: Guide passkey/MFA registration
    U->>OP: Complete enrollment
    OP->>ID: Credential enrollment result
    ID->>ID: Activate per start date and policy
~~~

### 7.1. Invitation tokens

An invitation token is a temporary credential, not a public identifier. It should:
- Be generated using a CSPRNG.
- Store a hash/HMAC of the token on the server where appropriate.
- Be displayed/sent only once over a verified channel.
- Be bound to the principal and transaction.
- Have a short expiry aligned with onboarding time.
- Be consumed atomically upon successful activation.
- Allow revocation when an invitation is sent to the wrong recipient or suspected leaked.

Do not allow an invitation token to arbitrarily change the principal ID or email recipient after creation. If the recipient needs to change, cancel the old transaction and create a new one after verification.

### 7.2. Passkey and MFA enrollment

If the organization uses passkeys, enrollment must be bound to the correct relying party/origin and the account being bootstrapped. The user must confirm the action on the authenticator; the server verifies challenge, origin, RP ID hash, signature, and user verification per policy.

If MFA is mandatory, do not treat registering a single method as completing MFA. Verify enrollment status and policy compliance, and provide a secure fallback option. Recovery codes, if used, must be displayed once, stored in protected form, and explained for safe keeping.

### 7.3. Do not rely on email as the sole factor in all cases

Email invitations may fit some low-risk onboarding, but for privileged access or sensitive data, the recipient must be verified via an independent source or sponsor workflow. If a new email mailbox is created simultaneously during onboarding, sending the activation link to that very mailbox is not independent proof of identity.

## 8. SSO and account activation

An organization may use SSO so newcomers sign in through a central IdP. The joiner flow must ensure:

- The account at the IdP is created and activated at the right time.
- The client/RP is registered and only accepts trusted issuers.
- Identifiers link via `issuer + subject`, not email alone.
- Required claims are explicitly and minimally mapped.
- Roles/entitlements at the RP are granted per approved policy.
- A pending account is not JIT-activated merely because the user holds a valid token.
- When the relationship is canceled or changed, the RP receives lifecycle events or runs reconciliation.

A successful sign-in proves a credential/session was accepted by the IdP; it does not prove the user is authorized for every application. The RP still needs authorization by tenant, resource, role, and relationship status.

## 9. Time-based permissions and relationship types

The joiner flow needs to manage start dates and relationship durations. For example, a contractor may have an account provisioned before the project start date but activated only when the contract takes effect.

Example states:

| Status | Meaning | Permissions |
| --- | --- | --- |
| **Requested** | Request to create an account exists | No permissions yet |
| **Pending approval** | Waiting for manager/owner approval | None or limited onboarding permissions only |
| **Provisioning** | Creating accounts in target systems | Do not grant sensitive permissions until required steps complete |
| **Scheduled** | Prepared, but effective date not yet reached | No access to internal resources yet |
| **Active** | Relationship and activation conditions are valid | Permissions per role/policy |
| **Suspended** | Paused due to risk or relationship change | Permissions restricted or revoked |
| **Failed / Rejected** | Process failed or rejected | Not activated; clean up per policy |

Do not use a single `active` flag for all of the HR relationship, identity principal, per-app accounts, and credentials. Systems may have distinct states; a clear state model and synchronization rules are required.

## 10. Provisioning failure, retry, and idempotency

The joiner flow may create accounts across multiple systems. A connector failing after creating email but before creating VPN can leave an inconsistent state.

The design needs:
- Each joiner request has a correlation ID and idempotency key.
- Each step tracks its own status and outcome.
- Retries do not create duplicate accounts.
- Use `externalId`/source ID to look up already-created accounts.
- Retries use backoff and limits; permanent errors route to manual review.
- Run reconciliation to compare identity platform state with target systems.
- Support compensation/rollback when a workflow is canceled.
- Do not delete an active account simply because of a duplicate retry or out-of-order event.

Pseudocode example:

~~~text
function processJoiner(event):
    verifySourceAndApproval(event)
    request = loadOrCreateJoinerRequest(event.idempotencyKey)

    principal = correlateOrCreatePrincipal(
        sourceSystem = event.source,
        sourceId = event.personId
    )

    ensureIdentityRecord(principal, event.attributes)
    ensureApprovedEntitlements(principal, event.approvals)

    for target in requiredProvisioningTargets:
        result = provisionIdempotently(
            target = target,
            externalId = principal.subjectId,
            desiredState = event.desiredState
        )
        recordStepResult(request, target, result)

    if allRequiredStepsSucceeded(request) and activationConditionsMet(event):
        activateAccount(principal)
    else:
        keepPendingAndRaiseOperationalTask(request)
~~~

This is conceptual pseudocode. In practice, it must handle event ordering, transaction boundaries, concurrent events, API quotas, partial failures, and connector permissions.

### 10.1. Event ordering

A joiner event may arrive after a hire-cancellation event due to queue delays or source retries. Do not process strictly by arrival order. Compare `version`/`updatedAt` or sequence from a trusted source, and check current relationship state before activating.

If an older event says `active` while a newer event says `cancelled`, the older event must not resurrect the account. Clocks and versions must be handled according to the source contract; do not rely on client timestamps if the source is untrusted.

### 10.2. Compensation and cleanup

If part of provisioning succeeded and the workflow is then canceled, it may be necessary to:
- Disable created accounts.
- Remove newly granted group memberships.
- Revoke credentials or invitations.
- Invalidate tokens/sessions if the account ever became active.
- Retain audit and minimal records for investigation.
- Create a ticket if automated cleanup fails.

Do not delete history or audits for a "clean rollback." Compensation must preserve traceability.

## 11. Privacy and onboarding data protection

Joiner flows often handle HR or personal data. Data copied between HR, the identity platform, and target applications should be minimized.

- Synchronize only attributes needed for authentication, authorization, and operations.
- Do not send the entire HR profile to every application.
- Separate contact attributes from identifiers and authorization attributes.
- Encrypt sensitive data in transit and at rest.
- Restrict who can view invitations, identity documents, or personal data.
- Do not log passwords, activation tokens, MFA secrets, recovery codes, or session cookies.
- Set retention for enrollment requests, evidence, and audits.
- Delete or minimize data in target systems when an account is canceled per policy.
- Provide privacy notices and channels to request data correction.

Do not use date of birth, home address, or family information as authorization attributes without an explicit purpose. A role should normally be based on work relationships and verified approvals, not unrelated personal attributes.

## 12. Security controls and threat model

| Threat | How it occurs | Controls |
| --- | --- | --- |
| **Fake joiner event** | Attacker spoofs an account creation request | Source authentication, signatures/API credentials, approval, and audit |
| **Invitation theft** | Activation link is leaked or forwarded | High-entropy token, TTL, one-time use, binding, and notification |
| **Wrong-person activation** | Someone else uses the employee's invitation | Sponsor/identity correlation, independent channel, and risk-based proofing |
| **Duplicate principal** | Multiple accounts for the same person | Source ID, internal subject, and collision review |
| **Overprovisioning** | Job title automatically grants overly broad permissions | Role bundles, least privilege, approval, and access review |
| **JIT privilege escalation** | Untrusted claims grant admin roles | Issuer/claim allowlist, mapping, and backend authorization |
| **SCIM credential theft** | Provisioning token is leaked | Secret manager, least-privilege scope, rotation, and revocation |
| **Start-date bypass** | Account becomes active before effective date | State machine and server-side activation gate |
| **Event replay/out of order** | Old event recreates account or permissions | Idempotency, source version, and state validation |
| **Partial provisioning** | Some apps have accounts, others fail | Workflow state, reconciliation, and compensation |
| **Insider abuse** | Approver grants permissions to self or acquaintance | Separation of duties, audit, and dual approval |
| **Recovery takeover** | Weak onboarding channel becomes a weak recovery path | Re-proofing, MFA, notification, and recovery policy |
| **Data overcollection** | Over-synchronizing HR data | Data minimization, field mapping, and retention |
| **Stale account** | Contract canceled but account stays active | Leaver event, expiry, and reconciliation |

## 13. Example: joiner flow for a new employee

A company hires a new employee into the customer support team. The start date is December 1. The manager approved the Support Agent role, but the employee may only access customer data after completing onboarding and MFA.

The flow can work as follows:

1. HRIS sends a verified joiner event with person ID, job code, manager, and start date.
2. The identity platform verifies source, event version, and hiring status.
3. The system looks up an existing principal under the HR namespace; if none exists, it creates a new subject ID.
4. The manager confirms groups and role bundles; sensitive permissions require separate approval.
5. The identity platform provisions directory, email, and basic apps via SCIM/connectors.
6. The account remains in `scheduled` state until the start date; no customer data access yet.
7. An invitation token is sent to a verified onboarding channel.
8. The employee activates, registers a passkey, and sets up a backup MFA method per policy.
9. The IdP creates a session after authentication; applications only accept registered issuer/subject pairs.
10. The backend checks role, training/approval if applicable, relationship status, and purpose before opening customer data.
11. Audit records who approved, which accounts were created, credential enrollment events, and activation time.
12. When role or employment status changes, mover/leaver workflows update permissions and sessions.

~~~mermaid
flowchart TD
    A[HRIS: Approved joiner] --> B[Validate source, event, and start date]
    B --> C[Correlate identity / check duplicates]
    C --> D[Create or update principal]
    D --> E[Manager/owner approves entitlements]
    E --> F[Provision directory and applications]
    F --> G{Required steps succeeded?}
    G -- No --> H[Pending, retry, or manual review]
    G -- Yes --> I[Scheduled until effective date]
    I --> J[Invitation and credential enrollment]
    J --> K[Passkey/MFA per policy]
    K --> L[Activate account and session]
    L --> M[Authorization by role, resource, and purpose]
    M --> N[Audit and lifecycle monitoring]
~~~

In this example, the account exists before the start date, but access to sensitive data is granted only when effective date, credentials, and approvals all pass. A successful login does not bypass business authorization checks.

## 14. Operational metrics and access review

Tracking the joiner flow helps detect orphaned accounts, slow provisioning, and misassigned permissions.

| Category | Metric | Meaning |
| --- | --- | --- |
| **Timeliness** | Time from approval to account ready | Is onboarding on time? |
| **Provisioning** | Success rate per target app | Which connectors or mappings fail frequently? |
| **Credential** | Activation and MFA/passkey enrollment rate | Are newcomers setting up account protection? |
| **Quality** | Duplicates/collisions and attribute mismatches | Is identity correlation accurate? |
| **Access** | Default entitlements, privileged rights, and exceptions | Are permissions overly broad? |
| **Lifecycle** | Accounts active before start date or persisting after cancellation | Are state transitions correct? |
| **Security** | Invitation replays, activation failures, SCIM token abuse | Are there signs of abuse? |
| **Operations** | Retries, manual tickets, partial provisioning, and reconciliation drift | Is the process stable? |

Periodically confirm that managers/owners remain accountable for provisioned accounts and permissions. Access reviews do not replace automated mover/leaver events; they are a complementary control to catch bad source data or missed integrations.

## 15. Joiner flow review checklist

| Question | Sign of good design |
| --- | --- |
| Does the joiner event come from a trusted source? | Source authentication, schema, and approval are verified |
| Is there a stable source ID? | Explicit namespace and mapping to internal subject |
| Are duplicates/rejoins handled? | No matching by email/name alone; collisions go to review |
| Are attributes minimized? | Only necessary fields are synchronized |
| Are start date and statuses tracked? | Pending/scheduled/active are distinguished |
| Is role mapping approved? | Job code does not automatically grant broad permissions |
| Is least privilege enforced? | Baseline roles and privileged permissions are separated |
| Is provisioning idempotent? | Retries do not create duplicate accounts/groups |
| Are SCIM connectors protected? | TLS, dedicated secrets, minimal scope, and rotation |
| Is JIT controlled? | Issuer, subject, audience, tenant, and claim mapping verified |
| Are invitations secure? | Random token, TTL, one-time use, and binding |
| Is credential enrollment trustworthy? | Passkey/MFA enrollment bound to the right principal |
| Does the account activate only at the right time? | Server-side activation gate |
| Are partial failures handled? | Retries, reconciliation, and compensation |
| Can old events resurrect accounts? | Version/order and current state checked |
| Is separation of duties enforced? | Requesters cannot self-approve privileged permissions |
| Are audit and privacy controls present? | No secrets logged; clear retention and access control |
| Are negative cases tested? | Fake events, duplicates, expired invites, replays, and SCIM failures |

### Self-check scenarios

**Scenario 1:** HRIS has a record for a new employee. Can administrator permissions be granted automatically based on job title?

**Answer:** No. HRIS confirms the relationship and job attributes; privileged permissions require role mapping, least privilege, and separate approval.

**Scenario 2:** An invitation link is opened twice. Should two accounts be created?

**Answer:** No. The enrollment transaction must be single-use and provisioning must be idempotent; the repeat attempt only receives the appropriate status or is safely rejected.

**Scenario 3:** A newcomer's email has been verified. Can that serve as the sole evidence for all privileged account types?

**Answer:** No. High-privilege access requires checking the relationship source and may require proofing/independent channels and appropriate step-up.

**Scenario 4:** An old joiner event arrives after a newer hire-cancellation event. Should the system activate the account based on the newly received event?

**Answer:** No. Check the source version and current state; old events must not resurrect a canceled account.

**Scenario 5:** SCIM created the user in application A but failed in application B. Should the entire onboarding be marked complete?

**Answer:** No. Record per-step status, retry, or escalate to manual review; activate only the required permissions when mandatory conditions are met.

**Scenario 6:** Someone leaves the company and later returns. Should a new principal be created simply because their email changed?

**Answer:** Not by default. Use identity correlation from an authoritative source and rehire policy; the internal subject ID remains stable if the organization determines it is still the same principal.

## 16. Takeaways

**The joiner flow is the process of creating and activating a digital identity along with initial access permissions for a new subject.** A trustworthy process begins with an authenticated source event, stable identity correlation, entitlement approval, controlled provisioning, and secure credential bootstrap. An account should become active only when the relationship, effective date, credentials, and mandatory conditions are all satisfied.

Separate identity records, accounts, identifiers, credentials, and entitlements; apply least privilege; protect invitations, SCIM, and JIT; handle retries/idempotency, event ordering, and partial failures; record audits and minimize data. Joiner is the starting point of the account lifecycle, so every initial decision must support role changes, permission revocation, and relationship termination in a traceable way.
