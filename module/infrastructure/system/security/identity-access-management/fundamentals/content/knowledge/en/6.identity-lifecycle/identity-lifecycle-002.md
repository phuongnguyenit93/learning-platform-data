# Identity enrollment: enrolling identities into the IAM system

## 1. What problem does enrollment solve?

**Identity enrollment** is the process of bringing a subject into the management scope of an identity system, establishing a profile and the necessary bindings so the subject can use services according to policy. A subject may be a human user or a workload, though the two types require distinct enrollment methods and appropriate evidence.

For human users, enrollment may include receiving a request, resolving identity, verifying when necessary, creating or linking accounts, registering authentication methods, and preparing initial permissions. The process is only completed when the mandatory conditions for that case are satisfied.

For example, a new employee already has a record in the HR system, but their start date has not yet arrived. IAM can prepare the account in a pending state, while login and application permissions take effect only when activation conditions are met. Creating a row in a user table does not mean enrollment is complete or that the account is permitted to access resources.

Within an IAM platform, enrollment sits at the beginning of the lifecycle management chain:

```text
Request source or work relationship
  → enroll and establish bindings
  → activate based on conditions
  → update attributes, factors, and permissions
  → suspend or terminate relationship
  → revoke and process data per policy
```

A well-designed workflow provides clear answers to four questions: which person or workload is being enrolled, based on which source, bound to which account and credentials, and what they are permitted to do once usage begins.

## 2. Distinguish enrollment from related processes

| Concept | Primary purpose | Example |
|---|---|---|
| Registration | Receive registration information or participation request | User enters email and submits a form |
| Identity proofing | Establish trust level regarding the claimed identity | Verify evidence and confirm the participant when policy requires |
| Enrollment | Satisfy enrollment conditions and establish identity bindings | Bind profile, account, authentication method, and readiness state |
| Account provisioning | Create or update an account in a target system | Create an account in the project management application |
| Authenticator binding | Bind an authentication method to the right account | Register a security key or accepted method |
| Activation | Allow an account or access relationship to take effect | Enable login once the employee starts work and conditions are met |
| Authentication | Prove control of a valid authentication method during access | Log in with a passkey |
| Authorization | Determine allowed actions and resources | View only projects belonging to assigned teams |

Terminology may vary across products. Therefore, designs should precisely describe the conditions and effects of each step rather than relying only on feature names.

Not every enrollment requires real-world identity proofing with documents. A community service might accept accounts using display names and verify only a contact channel. A privileged account issuance workflow may require a trusted organizational source, appropriate proofing, and strong authentication. The outcome must reflect the exact policy applied, rather than assigning the same assurance level to both.

Conversely, successful proofing alone is insufficient to complete enrollment if it is not bound to the right account or if the required access method has not been established. A properly verified identity linked to the wrong account still creates serious risk.

## 3. Data objects to distinguish

Enrollment often involves multiple objects and should not be collapsed into a single record with a `verified=true` field.

| Object | Role | Things to watch |
|---|---|---|
| Subject or identity profile | Represents the subject within system scope | Has a stable internal identifier; do not use name or email as the sole identification basis |
| Relationship with organization or service | Records reason and scope of participation | One person can hold multiple relationships with different durations and roles |
| Enrollment request | Tracks a single enrollment attempt | Has its own state, initiation source, conditions, and expiration |
| Account | Object used to access a system | May exist in a pending state before login is permitted |
| External identity link | Binds to a subject at another IdP or domain | Must verify the correct issuer and subject identifier per protocol |
| Authentication method | Evidence used during login | Has its own registration source, state, and revocation lifecycle |
| Permission or entitlement | Scope of granted actions | Has appropriate basis, owner, conditions, and duration |
| Proofing result | Records what was verified per policy | Must be bound to the right subject, request, source, and timestamp |

An internal identifier should be stable, never arbitrarily reused for another subject, and free of unnecessary personal information. However, knowing an identifier is not proof of permission to access; the server must still check authorization for every operation.

Emails can change, be reassigned, or serve as aliases. Full names can collide. Phone numbers can also change ownership. These attributes are useful in appropriate workflows but should not be the sole reason to automatically merge two profiles.

Tenant or organization scope must also be clear. One person participating in two organizations does not mean the organizations may share profiles or permissions with one another. Linking rules must respect data boundaries and access relationships.

## 4. Initiation sources and enrollment models

### 4.1. Self-registration

The user proactively submits a request. The system must protect forms, limit abuse, validate allowed fields, and perform appropriate verification before enabling corresponding functionality.

Users may edit their display name or personal preferences per policy. They must not be allowed to self-assert fields such as `isAdmin`, `employmentStatus`, or `proofingPassed` to cause the server to grant permissions or skip checks.

### 4.2. Invitation-based enrollment

An authorized party invites a subject to join a specific scope. The invitation must be bound to the organization, purpose, permissions the inviter is allowed to propose, and acceptance expiration.

Knowing or receiving an invitation does not by itself prove full real-world identity. If an invitation is sent to the wrong recipient or forwarded, the workflow must still include controls to avoid binding it to the wrong account.

### 4.3. Initiation from organizational sources

An HR source, partner management system, or other authoritative source generates a join event. IAM must authenticate the source and understand which attributes that source is permitted to assert.

For example, the HR source may determine employee ID, start date, and employment relationship status. A self-service application must not overwrite a terminated status based on a form just submitted by a user.

### 4.4. Enrollment on first federated login

An application may create an internal account after a first login from a trusted IdP. Often called just-in-time provisioning, this still requires clear conditions: which issuers are accepted, which subjects are eligible to join, which attributes are sufficiently trustworthy, and the maximum permissions created automatically.

A valid authentication response does not by itself prove the user is permitted to join every tenant or receive administrative privileges. Enrollment and entitlement assignment must still check organizational policy.

### 4.5. Workload enrollment

A workload is registered from a deployment workflow, a platform, or an accountable owner. Evidence may relate to the runtime environment, platform identity, or a trusted credential issuance mechanism.

Do not reuse an interactive human email-and-MFA flow to create a long-lived shared service account. Workloads require their own source, permission scope, authentication mechanism, and lifecycle.

## 5. Defining states and completion conditions

Enrollment state and account state are two separate axes. An illustrative design could use:

| Enrollment state | Meaning |
|---|---|
| `CREATED` | Request has been received but conditions are not yet complete |
| `IN_PROGRESS` | Verifying channel, proofing, or registering factors |
| `REVIEW_REQUIRED` | Authorized person needed to review discrepancies or exceptions |
| `READY` | Conditions met to execute completion step per policy |
| `COMPLETED` | Required bindings and effects of enrollment have been confirmed |
| `CANCELLED` | Request was cancelled; must not continue using stale results |
| `EXPIRED` | Request exceeded time limit and must be reprocessed per workflow |

The target account may be in a pending, active, suspended, or disabled state. Enrollment completing today does not necessarily allow login today if the work relationship starts next week.

```mermaid
flowchart TD
    A[CREATED] --> B[IN_PROGRESS]
    B --> C{Mandatory conditions met?}
    C -- No --> B
    C -- Needs review --> D[REVIEW_REQUIRED]
    D -- Validly resolved --> B
    C -- Yes --> E[READY]
    E --> F[Finalize bindings and check target systems]
    F --> G[COMPLETED]
    B -- Cancel --> H[CANCELLED]
    B -- Timeout --> I[EXPIRED]
    G --> J[Activate when access conditions take effect]
```

The names above are illustrative, not a mandatory set of states. What matters is that every state transition has server-enforced guard conditions, an authorized person or service executing it, and a corresponding audit trail.

Useful invariants include:

- Do not activate access while mandatory conditions remain unmet.
- Do not bind the proofing result of one request to a different subject.
- Do not bind authentication factors outside the defined account and registration session scope.
- Do not grant permissions exceeding what the initiating person or source is allowed to propose.
- Do not allow a stale enrollment event to revive a terminated relationship.

## 6. User enrollment workflow

### Step 1: Receive and authenticate the request source

The server determines whether the request comes from self-registration, an invitation, an HR source, or an IdP. For machine-to-machine sources, check authentication mechanisms, permission scope, and the data the source is allowed to send.

Each request has a unique ID for tracking and duplicate handling. Do not trust sensitive fields simply because they appear in JSON; attribute assignment authority must be checked per source.

### Step 2: Locate or create an appropriate profile

The system determines whether this is a new subject, a new relationship for a known subject, or a recovery request. Ambiguous cases must be reviewed before merging data.

Do not resolve every similar-looking record by auto-merging. Wrongful merging can give one person another's permissions; uncontrolled duplicate creation can leave permissions or accounts outside the expected lifecycle.

### Step 3: Verify channels and proof identity per policy

Email or phone number verification only proves what that challenge actually supports, typically control over the channel at the time of testing. If real-world identity or organizational relationship is required, there must be a corresponding source and method.

When policy requires proofing, the result must be bound to the right request, right subject, and remain timely. If proofing is not required, the system should clearly record that per policy rather than pretending the proofing step passed.

### Step 4: Create or link the account in an appropriate state

An account may be pre-staged to support registering an authentication method, but only operations allowed by the pending state may be performed. The API must enforce this restriction; hiding features in the UI is insufficient.

If linking an existing account, verify control and linking intent through a protected flow. Do not bind accounts merely from an email match or an inadequately authenticated request.

### Step 5: Register authentication factors

The user sets up a method accepted by policy. The registration flow must protect the binding among the request, session, account, and created credential.

Registering a strong factor onto an improperly enrolled account does not fix the wrong initial identity. Subsequent authentication strength is only helpful when the enrollment chain and initial binding are trustworthy.

### Step 6: Determine permissions and activation conditions

Initial permissions are computed from trusted sources and approvals, following least privilege. Special privileges or separation-of-duties conflicts must go through separate checks.

An account may only have permission to complete a profile, or not yet be allowed to use business applications until its start date. Target resources need to know which conditions are currently effective.

### Step 7: Verify results, complete, and notify

The server re-evaluates conditions immediately before completion. While the user is registering, the invitation may have been cancelled, the work relationship may have changed, or proofing results may no longer be acceptable.

After completion, record the result and notify via an appropriate channel. If only partial provisioning succeeded, the state must reflect the incomplete portion and permitted access rather than reporting full success.

## 7. Protecting invitations and the initial trust establishment phase

The phase before a user has a complete authentication method often relies on a temporary mechanism such as an invitation link or registration code. This mechanism is sensitive because it can determine who binds the first factor to the account.

Controls to consider:

- Codes with appropriate unpredictability, expiration, and clear usage scope.
- Server stores code verification data in a way that limits value if the store is exposed, such as using a hash appropriate for the code type.
- Codes are bound to the right request and organizational scope; they must not become a ticket to join any tenant.
- Attempt limits, resend limits, and abuse monitoring without creating an easy way to lock out legitimate users.
- Do not place codes in logs, analytics tools, or out-of-band shared channels.
- When reissuing or cancelling invitations, handle old codes consistently per policy.

An email system may automatically open links for inspection. Therefore, loading a page with a read request should not automatically complete enrollment or cause sensitive effects. An appropriate confirmation step is needed, with session protection and cross-site request forgery protection where applicable.

Invitations also require intent binding. Users should know which organization they are joining and with which account before accepting. An already logged-in account on a shared computer must not silently accept an invitation meant for someone else.

For public-facing features, response content and timing should be considered to limit unnecessary disclosure that an email already has an account. This does not replace authorization checks or anti-automation controls; it is part of secure intake design.

## 8. Registering and binding authentication methods

### 8.1. Registration session binding

The server must know which account the factor is being added to, which enrollment request authorizes it, and what initial evidence was verified. Do not allow the client to arbitrarily send an `account_id` and bind credentials to that account.

Registration challenges must have expiration, scope, and replay protection appropriate to the method. Results should only be accepted within the exact session and context required by the protocol or method.

For passkeys or security keys, use a registration flow that properly verifies bindings related to relying party, origin, and challenge. Do not merely accept an arbitrary public key and conclude the user has completed a policy-compliant authentication method.

If passwords are used, password verification data must be handled and stored using a password hashing mechanism with appropriately managed parameters. Passwords must not be logged or sent to support staff for confirmation.

### 8.2. MFA and recovery options

Policy must describe which methods or combinations are accepted, rather than merely requiring "two steps." Asking twice for the same type of secret does not create two independent factors.

Recovery options must also be designed right during enrollment. If the primary method is strong but the recovery flow requires only easily known information, effective protection can be weakened.

Recovery codes, if used, must be generated, displayed, stored, and invalidated in a manner fitting their secret nature. Staff do not need to keep a copy of the user's codes in the enrollment record. Adding a new recovery channel also requires appropriate checks.

### 8.3. Initial registration authority differs from adding factors later

During enrollment, the system has a specific basis for allowing registration of the first factor. Once an account is active, adding, replacing, or removing factors are sensitive operations requiring appropriate authentication and policy.

Enrollment codes should not remain usable indefinitely to add new factors later. If a user abandons the flow, temporary mechanisms must expire or be revoked, and newly created but unfinalized credentials must be managed.

## 9. Identity linking via SSO and federation

### 9.1. Choose the right linking key

In OIDC integrations, the verified issuer and subject pair is typically the linking basis within the integration relationship scope. It is necessary to understand how the IdP issues subjects, including that identifiers may differ by client or client group.

Do not use email as the sole linking key merely because the IdP returns an email. The same email string may be reassigned, appear from a source with a different trust level, or carry different meanings across systems.

For other federation mechanisms, also choose an identifier with appropriate stability and scope. Do not automatically treat a transient identifier as a long-term key for a user profile.

### 9.2. First login is not approval for all permissions

The application must verify the response per protocol and trust configuration, then check whether the subject is eligible to enroll in the organization or service. Received attributes may only be used within the scope the source is permitted to assert.

For example, an IdP trusted for login does not necessarily have authority to automatically assign application administrator roles. Group or role mappings must have clear policies and limits.

### 9.3. Linking to an existing account

When a user wants to add an external identity to an existing account, control of the current account must be verified at an appropriate authentication level and the external identity must be checked via a valid flow. Session, challenge, and linking intent must be bound to avoid attaching the wrong identity.

If a conflict occurs—such as the external identity already being linked to another account—deny or route for review per workflow. Do not silently move the binding just to make login succeed.

## 10. Multi-system provisioning and handling partial success

Enrollment often must coordinate the IdP, identity store, and multiple applications. A create-account command sent via API or provisioning protocol like SCIM does not by itself prove the target account is ready and all permissions are right.

Distinguish desired state from observed state:

```text
Desired:
  application A account exists in proper state
  baseline group assigned
  privileged permissions not granted

Observed:
  account A created successfully
  group assignment operation awaiting retry
  no privileged permissions present
```

Policy must specify which target systems are mandatory before completion or activation. Failure in an optional integration does not necessarily block all activity; failure in a mandatory condition must not be masked under a generic success state.

Essential properties include:

- **Idempotent handling:** resending the same request does not create multiple accounts or grant permissions repeatedly.
- **Appropriate unique constraints:** prevent the same identity link from being improperly bound to multiple accounts within the defined scope.
- **Ordering and version tracking:** stale events do not overwrite newer source state.
- **Bounded retries and alerting:** distinguish transient errors from errors requiring human intervention.
- **Reconciliation:** periodically compare desired IAM state against target systems.
- **Deliberate compensation handling:** clean up or disable temporary accounts without accidentally deleting an identity already used elsewhere.

An implementation pattern can write the state change and the event to be emitted in the same local transaction, then dispatch events to a queue from that record. This helps avoid losing events, though it does not turn all remote applications into an atomic transaction. Confirmation, idempotent handling, and reconciliation are still needed at each integration.

If a request is cancelled after temporary accounts have been created, determine which accounts served only that request and which are still used by other relationships. Do not delete the entire subject merely to clean up a single failed enrollment.

## 11. Enrollment completion pseudocode

The pseudocode below illustrates protective conditions, not a complete implementation or a mandatory flow for all subject types:

```text
complete_enrollment(request_ref):
    request = load_current_request(request_ref)
    policy = resolve_applicable_policy(request)

    require request.is_open_and_not_expired
    require request.source_is_authorized
    require request.subject_resolution_is_acceptable
    require policy.contact_requirements_satisfied(request)
    require policy.proofing_requirements_satisfied(request)
    require policy.authenticator_requirements_satisfied(request)
    require policy.approvals_satisfied(request)
    require policy.required_provisioning_confirmed(request)
    require request.target_account_is_correct_and_eligible

    latest_relationship = load_current_authoritative_relationship(request)
    require policy.relationship_allows_completion(latest_relationship)

    atomically:
        require request.version_has_not_changed
        bind_approved_identity_links(request)
        finalize_approved_authenticator_bindings(request)
        mark_enrollment_completed(request)
        record_audit_and_pending_events(request)

    evaluate_activation_when_effective(request)
```

`proofing_requirements_satisfied` may accept a "not required by policy" outcome if appropriate for the enrollment type. It must not trust a user-submitted proofing exemption flag. Similarly, workload authentication requirements must be checked using a mechanism appropriate for workloads, without requiring interactive human factors.

Conditions must be protected against concurrent changes using appropriate mechanisms, such as versioning or locks for the relevant data. External source data also needs versioning, update events, and revocation handling; a point-in-time check does not guarantee the source will not change immediately afterward.

Activation must check current conditions. A late-arriving `enrollment_completed` event must not reopen a suspended account or a terminated relationship.

## 12. End-to-end example: employee starting next week

A company receives an HR event for Linh, who starts work next Monday. Linh needs a corporate account and baseline access to the employee portal. Production operational privileges must go through a separate privilege management workflow.

### Preparation phase

The HR source sends the employee ID, work relationship, and start date through an authorized integration. IAM creates an enrollment request and an account in a pending state. The manager does not email a shared password for Linh to log in early.

Linh receives a time-limited invitation through the designated channel. The link opens a page explaining onboarding; simply loading the page does not turn the invitation into an activated account.

### Completing conditions

Linh verifies the required channel, performs proofing per policy, and registers an accepted authentication method. All results bind to the same request and target account.

The system detects a former contractor account with a similar name. It does not auto-merge solely on name or email; the linking process and old relationship are reviewed using appropriate evidence.

### Preparing target systems

The employee portal account is created. An optional training application is down, so provisioning for it is held for retry later. Policy allows enrollment completion while that optional application is pending, yet maintains the start-date condition before opening work access.

If instead a mandatory condition at the IdP is incomplete, the system must not report the entire flow as ready merely because the employee portal has an account.

### Activation

On the start date, the activation service re-checks status from the HR source. If Linh remains eligible, the account is opened and receives baseline permissions per policy.

If the contract was cancelled earlier, an old enrollment event or retry task must not activate the account. Having registered a security key does not make a cancelled work relationship valid.

### After joining

Linh requests production permissions through a separate flow with appropriate approval and authentication conditions. When changing teams or leaving the company, permissions and accounts change according to the corresponding lifecycle; enrollment is a starting point, not a perpetual access pass.

## 13. Enrollment for workloads

For workloads, an accountable owner, permitted runtime environment, purpose, and minimum permissions must be established before issuing credentials.

An illustrative flow:

1. A deployment source or authorized person proposes registering a service.
2. The system verifies the source, project, environment, and owner.
3. Create a workload identity within a clear scope, avoiding sharing the same account across unrelated services.
4. Bind the identity to platform evidence or the chosen authentication mechanism.
5. Grant permissions by resource, action, and environment; limit duration where appropriate.
6. Record renewal, modification, revocation mechanisms, and service decommissioning conditions.

A workload-asserted `environment=production` field is insufficient to prove the environment. Similarly, an operator having logged in with MFA does not prove that a process requesting a token is a valid workload.

Workload credentials must be managed through an appropriate mechanism supporting rotation and revocation. Do not place long-lived secrets in source code or treat a single successful enrollment as a reason to keep indefinite shared secrets.

When an owner changes jobs, accountability must be transferred or the workload re-evaluated. When a service is decommissioned, related permissions and credentials must be revoked; do not merely delete the workload name from the admin UI.

## 14. Data, logging, and handling abandoned requests

### 14.1. Record sufficient basis, limit sensitive data

A decision record should identify the request, internal subject, source, policy, satisfied conditions, and state. Example using dummy data:

```json
{
  "enrollment_ref": "enrollment-example-002",
  "subject_ref": "subject-example-L",
  "relationship_ref": "relationship-example-1",
  "source": "HR_CONNECTOR",
  "policy_version": "enrollment-policy-example-v1",
  "state": "COMPLETED",
  "account_state": "STAGED",
  "checks": {
    "contact": "SATISFIED",
    "proofing": "SATISFIED",
    "authenticator_binding": "SATISFIED",
    "required_provisioning": "SATISFIED"
  },
  "activation_condition": "EMPLOYMENT_EFFECTIVE"
}
```

In a real implementation, add timestamps, transaction references, and appropriate detailed results. The states in the example do not assert the account already has login permission; the activation condition must still take effect.

Do not log passwords, invitation codes, OTPs, recovery codes, access tokens, or refresh tokens. Sensitive identity evidence needs a dedicated storage area and appropriate access controls; do not copy it wholesale to every provisioned application.

Do not collect identity documents simply because a form can include a file upload box. Data must serve an actual need and assurance level. Retention periods should be defined for both successful and abandoned records.

### 14.2. Expiration and cancellation have concrete effects

When a request expires or is cancelled, temporary mechanisms must be invalidated and incomplete bindings handled. If a pending account was created, determine whether it still has a reason to exist or needs to be disabled or cleaned up per policy.

Cancelling an enrollment does not necessarily delete an identity that has other valid relationships. Conversely, merely changing a status label while leaving invitation codes or temporary accounts usable does not complete cancellation.

Users are informed how to proceed appropriately when needing to open a new request. An incomplete registration path should not remain takeover-capable indefinitely.

## 15. Common mistakes and self-check

| Design mistake | Consequence | Mitigation |
| --- | --- | --- |
| Opening login immediately on account creation | Access before conditions are met | Separate preparation, completion, and activation states |
| Using email as sole basis to merge profiles | Wrongful identity or permission binding | Use identifiers and linking flows aligned with source and scope |
| Trusting roles or states submitted by forms | Self-escalation or bypassing checks | Enforce attribute assignment authority on the server |
| Registering factors without session and account binding | Attaching credentials to wrong subject | Verify challenges and bindings per registration flow |
| Assuming strong MFA compensates for wrong enrollment | Stronger protection on a wrongly bound account | Protect both identity source and initial binding |
| Reporting success while mandatory provisioning fails | IAM state and target systems out of sync | Track per-target results, handle retries, and reconcile |
| Stale events revive terminated accounts | Access opened after relationship ended | Check version and current conditions before activation |
| Not cleaning up abandoned requests | Uncontrolled codes, factors, or temporary accounts remain | Define expiration, cancellation, and scoped binding cleanup |

**Scenario 1: A user has verified their email. Can real-world identity be recorded as proofed?**

No. The result is meaningful only within the scope of the channel check performed. If business needs require real-world identity or organizational relationship, corresponding evidence and sources are required.

**Scenario 2: A user logs in from an IdP with an email matching an old account. Can it be linked automatically?**

It should not rely solely on an email match. Check the issuer, subject identifier within the integration scope, and control over the existing account via an appropriate linking workflow.

**Scenario 3: An account creation connector is retried because the previous call timed out. Should a new account be created?**

Not automatically. The prior operation may have succeeded while the response was lost. Idempotent handling, request identifiers, and reconciliation are needed to determine true state before creating another.

**Scenario 4: Enrollment completed, but HR cancelled the start date. Should it activate on the old schedule?**

No. Activation must rely on current relationships and conditions. An old enrollment result must not overwrite a newer termination or cancellation state.

**Scenario 5: A user has completed all enrollment steps. Can they automatically receive administrative permissions?**

No. Enrollment establishes standing and participation methods per policy. Administrative permissions must be granted through corresponding authorization and privilege management workflows, with appropriate scope and duration.

When evaluating an enrollment design, trace the entire chain from the initiation source to an actually usable account: authoritative source, properly distinguished subject, policy-compliant evidence, properly bound factors, approved permissions, and reconciled state. Only when those links are clear does the identity lifecycle have a trustworthy starting point.
