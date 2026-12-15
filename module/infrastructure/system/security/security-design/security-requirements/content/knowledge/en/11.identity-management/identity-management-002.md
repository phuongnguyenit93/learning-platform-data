# Provisioning account

## 1. What is account provisioning?

**Account provisioning** is the process of creating and configuring an account in a target system based on a valid request, a trusted identity source, and a defined entitlement policy.

The result is not just adding a row to the `account` table. A usable account also needs to be bound to the right subject, the right organization, have an appropriate state, a secure activation method, and receive only authorized permissions.

For example, when an employee joins an enterprise, a learning platform may need to:

1. Receive information from an HR source configured with authority.
2. Identify the correct identity and tenant the person is joining.
3. Verify policy or approve the account provisioning request.
4. Create or link the account using a stable subject identifier.
5. Create membership relationships and grant the approved baseline permission set.
6. Allow the user to activate via an appropriate authentication flow.
7. Record evidence and reconcile actual state in target systems.

If a link in this chain is skipped, the system may create accounts for ineligible people, merge accounts of two different people, grant excessive permissions, or report completion while part of the configuration has not yet been applied.

In security requirements design, provisioning must be described with concrete conditions: who may request, which source is authoritative, which data is trusted, which permissions are granted, when activation occurs, and what evidence proves proper completion.

## 2. Distinguishing account, identity, and access

| Concept | Role | What must not be inferred |
|---|---|---|
| Identity record | Describes a subject per authoritative source | Having a record does not prove the acting user is that subject |
| Application account | Identity managed and referenced by the application | Creating an account does not automatically permit all functions |
| Tenant membership | Binds an account to an organization or admin domain | Member of one tenant is not automatically a member of another |
| Permission or role | Defines allowed actions within a specific scope | Job title or email address is not automatically an admin privilege |
| Authentication method | Evidence enabling the subject to use the identity | Provisioning a method does not replace business permission approval |
| Activation invitation | Supports completing an onboarding step | Successfully sending an email does not prove the recipient authenticated |
| Provisioning workflow | Orchestrates creation and configuration across one or more targets | Successfully sending a command does not guarantee target state is right |

One person may have multiple accounts for different purposes, such as a standard account and an administrative account. Conversely, one application account may have relationships with multiple tenants. The specification must choose a clear model so it does not unintentionally duplicate accounts or merge permission scopes.

Provisioning is typically the initialization phase of the identity management lifecycle. Role changes, suspension, and access revocation are related steps, and "provisioned once" must never be treated as an indefinite entitlement.

## 3. Starting from authoritative sources and threat model

### 3.1. Which source decides which attributes?

A system may receive data from HR, an identity directory, partner systems, administrators, or self-registration requests. Not every source has authority to decide every attribute.

| Attribute or decision | Source that may be delegated authority | Required control |
|---|---|---|
| Employee ID and onboarding status | Designated HR source | Verify source, revision/version, and organization scope |
| Federated login identity | Configured trusted authentication source | Verify subject ID and issuer namespace |
| Joined tenant | Organization contract or authorized admin | Do not let users self-declare a tenant and gain membership |
| Baseline role | Role-granting policy by target group | Specific permission set and policy version |
| Sensitive permissions | Designated approver or approval workflow | Control approver, scope, and expiration |
| Display name, UI preferences | User or profile source per policy | Do not use self-editable attributes to infer permissions |

Conflict resolution across sources must be defined. For example, a profile source stating "instructor" must not override course-assignment decisions from the training management system if the profile source lacks authority to grant that permission.

### 3.2. Typical risks

| Risk | Scenario | Requirement to specify |
|---|---|---|
| Unauthorized provisioning | Calling account creation API via self-declared request | Authenticate caller and verify provisioning privilege |
| Wrong subject binding | Matching by email and merging two people's permissions | Use stable linking keys and conflict-handling workflow |
| Privilege escalation | Requester sets admin role themselves | Grant permissions only from policy or authoritative approval |
| Cross-tenant breach | Organization A's connector creates members in B | Restrict connector identity and target scope |
| Duplicate creation | Replaying event or timeout after target already created | Idempotency and querying actual state |
| Premature activation | Account usable before sufficient checks or approvals | Pending state and explicit activation conditions |
| Re-granting stale permissions | Joiner event arrives after a cancellation or revocation event | Ordering, versioning, and current desired state |
| Bootstrap data exposure | Sending shared passwords or logging invitation tokens | Secure authentication method setup mechanism |
| False completion | Receiving only accepted acknowledgment from target then reporting success | Verify actual account, membership, and permissions |

Do not aim merely for "fast automatic creation." Automated provisioning must preserve the same trust boundaries and control evidence as an approved manual process.

## 4. Identifiers, linking, and conflict handling

### 4.1. Using stable keys with explicit namespaces

A source key can be described as:

```text
source_identity_key = (source_instance_id, source_subject_id)
```

`source_instance_id` identifies the specific configured trusted source. `source_subject_id` is the subject ID within that source per the verified lifecycle contract. If the source only guarantees uniqueness within an organization or directory, that namespace must also be part of the key.

The system must map the source key to the internal account ID and to the account ID at each target. Do not automatically lowercase or alter an opaque identifier unless the source specifies that transformation.

```text
Source identity key
    → Internal subject ID
    → Per-tenant membership relationship
    → Account ID at each target system
```

Usernames and contact addresses may change, while permission relationships must continue referencing the right subject. If an old email is reassigned to someone else, the new person must not inherit the prior person's account, lessons, data, or permissions merely because the email string matches.

### 4.2. Do not auto-merge accounts by email

Two sources may supply the same email pointing to two different subjects. One source may not have verified the address, addresses may be shared, or attributes may have changed.

Therefore, when a duplicate email or username is detected, the system must follow specified conflict rules: pause pending resolution, require proof of control over the accounts, or route to an authorized linking workflow.

Do not automatically merge data or transfer permissions just to finish provisioning. Linking, splitting, or merging identities has its own security impact and requires audit evidence.

### 4.3. Re-onboarding and suspended accounts

A person returning to the organization may retain the same source identity or receive a new one per policy. Define whether the old account is restored or a new account is created, which data is reconnected, and which permissions must be re-approved.

Do not reactivate all old roles by default. Revoked relationships or expired time-bound permissions must not be restored solely because the account transitions back to active.

Minimal traces kept to avoid ID reuse or misprocessing stale events must have an appropriate purpose and retention period. That does not mean retaining full personal profiles indefinitely.

## 5. Specifying workflows and states

### 5.1. Separating request state from account state

A request may be approved while the target account has not been created yet; an account may exist while still disabled. Do not compress everything into a single `created=true` flag.

| Managed object | Illustrative states | Meaning |
|---|---|---|
| Provisioning request | Received, validated, pending approval, approved, in progress, completed, failed, cancelled | Orchestration progress and outcome |
| Account | Pending activation, active, suspended | Ability to use identity in the application |
| Tenant membership | Invited, active, revoked | Right to belong to a specific organization |
| Permission assignment | Pending, effective, expired, revoked | Ability to perform actions per scope |
| Target state | Desired and observed | Comparing required configuration against actual configuration |

State names are design examples. What matters is that each state has transition conditions, who or what component may transition it, and observable outcomes.

### 5.2. Reference flow

```mermaid
flowchart TD
    A[Receive request from verified source] --> B[Validate data, scope, and version]
    B --> C{Identity and policy valid?}
    C -- No --> X[Reject or hold for conflict handling]
    C -- Yes --> D[Approve per policy]
    D --> E{Sufficient valid approvals?}
    E -- No --> W[Hold or cancel request]
    E -- Yes --> F[Create or link account in safe state]
    F --> G[Configure approved memberships and permissions]
    G --> H{Targets confirm mandatory conditions?}
    H -- No --> R[Log error, retry, or controlled compensation]
    H -- Yes --> I[Enable appropriate activation flow]
    I --> J{Subject completes auth and activation conditions?}
    J -- No --> P[Keep pending state]
    J -- Yes --> K[Account and membership permitted to operate]
    K --> L[Reconcile and store evidence]
```

The workflow may not require per-account human approval if an automated policy has been approved for a specific permission set. In that case, store the policy version and the conditions that generated the permissions, rather than treating automation as skipping authorization.

If a target system does not support a pending state or lacks a way to prevent usage before conditions are met, design a corresponding control or reassess integration viability. Do not assume a safe phase exists just because the orchestrator has not marked completion.

## 6. Choosing provisioning methods and entitlement controls

### 6.1. Common provisioning methods

| Method | Suitable for | Non-negotiable controls |
|---|---|---|
| Manual admin creation | Small volumes or exception handling | Admin privilege, subject verification, tenant scope, and logs |
| Batch import | Wave onboarding from a list | Source verification, row-level validation, duplicate handling, and result reporting |
| API or events | Automated inter-system integration | Service identity, action scope, versioning, deduplication, and error handling |
| Directory synchronization | Managing account sets per source state | Mapping rules, attribute ownership, reconciliation, and conflict handling |
| Just-in-time, JIT | Creating account when subject logs in first time | Trusted auth source, join eligibility, and authorized permission set |

A provisioning protocol such as SCIM can support exchanging account state between systems. The protocol does not automatically decide who can be an administrator or which attribute source is authoritative; those decisions still require policies and integration contracts.

JIT also does not mean "anyone who authenticates at any source gets an account in the tenant." Restrict sources, identity domains, join conditions, and resulting permissions. Login outcomes must be verified before using attributes to create or link accounts.

### 6.2. Grant permissions by policy, not self-declared data

A request containing `requested_role=ADMIN` only describes what the sender wants, not an authorization decision. The system must evaluate whether the sender has authority to propose or grant that role in which scope.

Specify separately:

- Minimum permissions granted automatically per an approved policy.
- Permissions requiring additional approval, authorized approvers, and validity duration.
- Permission combinations that cannot coexist per business rules.
- Tenant, course, resource, or target-system scope of each permission.
- Behavior when a group or attribute used for permission mapping is missing.

Failing to find a valid mapping rule must result in not granting that permission or holding for handling per contract. Do not fall back to a broad default role to avoid provisioning errors.

If a sensitive permission requires an independent approver, the requester must not self-approve via another API or operational path. Manual, API, and batch paths must enforce the same constraints.

### 6.3. Approvals must bind to the granted content

Approvals must link to the subject, tenant, target system, permission set, duration, and request version. If someone changes the tenant or adds an admin permission after approval, the old approval must not automatically apply to the new content.

A canonical representation of the content and a protected integrity check may be stored to detect tampering. A standalone hash value does not prove who approved it; it must reside within a record or message with trusted provenance and integrity.

Verify that the approval is still valid at execution time. A cancelled request or changed policy must not continue granting permissions simply because an old message remained in the queue.

## 7. Secure account bootstrapping and activation

### 7.1. Activation conditions require evidence

Creating an account and proving a user is entitled to use it are two different things. A system may pre-create it in a pending state, then require the subject to complete an authentication flow or method registration per policy.

For enterprises using centralized login, the account can be bound to a subject ID at a configured trusted source. Activation must verify the signed-in user matches that binding, not just a display email.

For local accounts, an appropriate bootstrap flow is needed: verify join conditions, set up a secret or authentication method, enroll additional factors if mandatory, and check account state before issuing a session.

Do not send the same default password to multiple people, do not store plaintext passwords in provisioning requests, and do not treat "force change at next login" as sufficient protection for an exposed password.

### 7.2. If using activation invitations

An invitation needs an unpredictable code generated from a suitable random source, bound to purpose, account, tenant, and expiration. The code should only be usable the specified number of times, typically once per activation step.

If only verifying a server-issued code, store a one-way verification value instead of the raw usable token. Protect codes from URLs, browser history, logs, analytics systems, and support channels.

Rules that must be explicitly stated include:

1. How long the code is valid and which server clock checks it.
2. Whether the code can be used for another account or tenant.
3. Whether resending an invitation invalidates the prior code.
4. How two concurrent requests using the same code are handled.
5. What happens when the request is cancelled, the account is suspended, or join conditions change.
6. Whether possessing the code suffices for activation or other authentication evidence is still required.

A forwarded email can leak the code to someone else. If the risk model demands stronger identity verification, the invitation code is just one condition in the flow, not a substitute for that evidence.

### 7.3. Do not issue sessions too early

Completing one step like email verification or entering an invitation code does not satisfy the full authentication policy. If the account mandates MFA, a pending MFA-enrollment state must not have the business permissions of a completed account.

Likewise, an account active in tenant A is not automatically considered joined to tenant B. Activating a new tenant relationship must follow separate conditions without transferring permissions between the two organizations.

## 8. Idempotency, concurrency, and partial failures

### 8.1. Designing for at-least-once delivery

Events may be redelivered, workers may rerun, and responses may be lost after the target system has already created the account. Thus **idempotency** is required: reprocessing the same valid intent must not create extra accounts or grant extra permissions beyond that intent.

An idempotency key should namespace the caller, operation type, target system, and a stable request ID. Same key with different payload must be detected and rejected, never silently returning the result of a different request.

Beyond request-level keys, unique constraints are needed for mapping source identity to account within the chosen scope. If two differently keyed requests attempt to create an account for the same subject, per-request idempotency alone will not prevent duplicates.

### 8.2. A timeout does not prove the target did not create

Consider the scenario:

```text
Orchestrator sends account creation command
    → Target system creates successfully
    → Response is lost
    → Orchestrator receives timeout
```

Subsequent behavior must query or reconcile via the stable linking key, or resend using a target-supported idempotency mechanism. Do not automatically create a new account under a different name just to bypass the error.

If the target lacks reliable idempotency, lookup, or uniqueness constraints, evaluate the integration's assurance capabilities. When the outcome cannot be determined, it may be necessary to pause for handling instead of blindly creating again.

Locks or leases at the orchestrator can reduce duplicate runs but do not by themselves solve every case where an old worker calls the target after its lease expires. End-to-end guarantees must consider both target behavior and effect verification mechanisms.

### 8.3. Out-of-order events

An older version joiner event may arrive after a cancellation or scope-change event. The system needs version numbers, meaningful ordering, or a way to re-read current state from the authoritative source.

Do not compare sender wall-clock timestamps alone unless the source contract guarantees their ordering semantics. Before granting or activating, check that the request still reflects the current desired state.

Stale events must not reactivate a suspended account or restore a revoked role. If a conflict cannot be resolved automatically, there must be a pending-resolution state and explanatory logs.

### 8.4. Partial failures and compensating actions

Provisioning across multiple systems rarely shares a single database transaction. Account creation in target A may succeed while permission assignment in target B fails.

Classify mandatory versus optional steps, store per-step results, define activation ordering, and establish deterministic failure behavior. An incomplete mandatory step must not be masked by an overall "success" status.

Compensating actions must have exact scope. Do not automatically delete an account that existed prior to the request, or revoke permissions granted by another workflow, just because one step of the current request failed.

If choosing to hold the account disabled for retries, set a monitoring deadline and reconciliation. If choosing to roll back granted parts, prove those parts truly belong to the provisioning intent being undone.

### 8.5. Retries must be bounded and observable

Transient errors can be retried with backoff and limits. Data errors, identity conflicts, or missing approvals must not be retried infinitely like network errors.

Track attempt counts, next retry time, reason, total deadline, and where requests requiring intervention go. Retries must not bypass version checks, caller privileges, or approved content validation.

## 9. Reconciling desired state and actual state

A success result at creation time does not guarantee state stays correct. Admins may edit directly at the target, connectors may miss events, or role mappings may change.

Reconciliation must compare at least:

- Expected accounts against actual accounts and linking keys.
- Active status, tenant memberships, and managed permission sets.
- Hanging provisioning steps or unknown outcomes.
- Excess permissions, missing permissions, duplicate accounts, or accounts lacking a valid authoritative source.

Define which source manages which attributes. If a permission may be granted separately by another workflow, the reconciler must not delete it simply because it is absent from an unauthoritative source record.

Do not treat an empty, truncated, or failed source snapshot as proof that all accounts must be removed. Verify completeness, scope, version, and safety thresholds before bulk-modifying target state.

Detection, remediation proposals, and auto-remediation can be separated by risk level. Sensitive or high-impact changes require defined scope limits and approvals; do not use "auto-reconciliation" as blanket permission to overwrite everything.

Each drift item needs severity, an accountable owner, a remediation SLA, and evidence of proper restoration. A dashboard showing drift counts without linkage to remediation actions is not enough to prove identity management requirements are met.

## 10. Service accounts and non-human identities

Accounts serving applications, connectors, or background jobs also require controlled provisioning. They should not be created like normal users with a shared password across the operations team.

Each service identity needs an accountable owner, purpose, environment, permission set, target scope, and revocation conditions. If secrets or keys are used, specify storage, distribution, rotation, and revocation per the chosen authentication mechanism.

Do not provision production accounts through the same open flow meant for test environments. Connector identities need least privilege sufficient to create or configure accounts within their delegated scope; full system admin should not be the integration default.

If the platform supports workload identities or short-lived credentials, they can replace static secrets. Regardless of mechanism, provisioning privileges must still be defined and audited separately.

When a service account owner leaves their role, transfer ownership or revoke per policy. Do not leave an account unmanaged simply because it is still running.

## 11. Sample measurable and verifiable requirements

Illustrative context: an enterprise provisions access to a multi-tenant learning platform from designated HR and centralized login sources. Baseline policy grants only the learner role in the approved tenant; instructor assignments and admin privileges require separate decisions.

The deadlines and thresholds below are **parameters of a hypothetical system**, not mandatory defaults for all products.

| ID | Security requirement | Acceptance evidence |
|---|---|---|
| PA-01 | Only human or service identities with provisioning privilege in the corresponding tenant and target system may submit effective requests | Tenant A's connector cannot create members or grant permissions in tenant B |
| PA-02 | Identities must be linked by namespaced source keys; email and display name must not be used as grounds for auto-merging | Two subjects with different source IDs sharing an email do not automatically share an account or permissions |
| PA-03 | Before creating or granting, verify current source state, tenant scope, and request version | Stale joiner event arriving after cancellation does not create or reactivate an account |
| PA-04 | Auto-granted permissions include only policy-allowed sets; sensitive permissions require valid scoped approval | Self-submitting an admin role or modifying permissions post-approval does not grant those permissions |
| PA-05 | Approval must bind to subject, tenant, target, permission set, duration, and content version; security-relevant changes require re-evaluation | Approved request cannot be redirected to another person or have permissions added by editing the body |
| PA-06 | New accounts must stay in a state without unauthorized usage rights until activation conditions are met | Account created but missing mandatory steps cannot log into corresponding business functions |
| PA-07 | Activation flow must verify subject via chosen method and all mandatory conditions; successful email delivery does not count as activation | Recipient of code failing mandatory evidence does not obtain a full application session |
| PA-08 | If invitations are used in the sample system, codes expire in at most 24 hours, are single-use, bound to account and tenant; resending invalidates prior codes | Old, wrong-tenant, expired, or reused codes fail activation; two concurrent requests do not activate twice |
| PA-09 | Replaying the same provisioning intent creates no extra accounts or duplicate grants; same idempotency key with different content is rejected | Simulated duplicates and post-create timeouts leave only one account per canonical mapping |
| PA-10 | Every mandatory step must have target status and confirmation; unknown results must not falsely report completion | Target acknowledging command without confirming configuration does not create false completion |
| PA-11 | For a transient step error, the sample system retries up to 5 times within 30 minutes of first attempt; hitting limit or timeout moves to intervention and alerts in 60 seconds | Timing and failure tests show bounded retries and no skipped state checks before retry |
| PA-12 | 95% of valid approved requests reaching effective time must be ready for activation across all mandatory targets within 5 minutes; user activation completion time is measured separately | Reports capture start time, per-target confirmations, ready time, and all SLA breaches |
| PA-13 | Each tenant must complete one reconciliation pass every 24 hours per sample policy; failed or incomplete source loads must not bulk-modify target states | Intentionally returning incomplete or failed snapshots causes no bulk account changes; emits reconciliation failure events |
| PA-14 | Compensating actions affect only resources or permissions demonstrably belonging to the request scope being undone | Single-target failure does not delete pre-existing accounts or revoke permissions from independent workflows |
| PA-15 | Creation, linking, approval, granting, activation, retries, errors, and drift fixes must emit correlated events without secrets or excess personal data | Full request trace works with zero passwords, invitation tokens, or service keys in logs |

PA-12 measures **activation readiness**, not when the user opens the email or completes login. The start point is when the request is approved, reaches its effective time, and meets contract processing conditions. Connector failures and overdue requests must remain in metrics rather than being filtered out to inflate percentages.

PA-11 applies to errors classified as retryable. Before each retry, resolve unknown prior outcomes and verify the intent is still valid; an identity error or missing approval must not burn attempts as if it were merely a network error.

If a target cannot verify a requirement like PA-08 or PA-09, document the limitation and design compensating controls before considering the integration compliant. A flag in the orchestrator does not create capabilities the target system lacks.

## 12. Logging, data, and operational evidence

### 12.1. What must events explain?

An event may follow this structure:

```json
{
  "event_type": "ACCOUNT_PROVISIONING_STEP_COMPLETED",
  "correlation_id": "request-demo-518",
  "provisioning_request_id": "provision-demo-092",
  "source_instance_id": "hr-source-demo-a",
  "subject_ref": "subject-ref-demo-17",
  "tenant_id": "tenant-demo-a",
  "target_system": "learning-platform-demo",
  "step": "BASE_ENTITLEMENT_CONFIGURED",
  "source_revision": 42,
  "policy_version": "joiner-policy-v3",
  "approval_ref": "approval-demo-61",
  "occurred_at": "2026-01-15T12:00:00Z"
}
```

These IDs are mock data. Information must suffice to know who or which policy authorized it, which source was used, which step finished, and what state remains pending.

Do not log passwords, invitation codes, connector admin tokens, or full HR records. For identity and contact data, define purpose, access permissions, retention, and cleanup methods.

Approval references, source revisions, and policy versions must cross-reference evidence retained per policy. Simply logging "created successfully" without knowing which account, tenant, and permissions were granted is insufficient to investigate an improper grant incident.

### 12.2. Separating technical metrics from security outcomes

Track request intake time, approval wait time, per-target latency, retry counts, conflict counts, drift counts, and time-to-activation-readiness.

API success rate does not replace the count of accounts having the exact right state and permissions. Likewise, speeding up provisioning by skipping approvals or enabling accounts before conditions are met is a policy change, not mere performance tuning.

Stalled requests need clear ownership and handling procedures. Tracing a request from source event to target account is part of recovery and audit requirements.

## 13. Acceptance test matrix

| Test group | Scenario | Result to verify |
|---|---|---|
| Happy path | Valid identity, right tenant, sufficient approvals | One account with right subject, right membership, and right permission set |
| Caller privilege | User or connector lacking target creation privilege | No account created or permissions assigned |
| Cross-tenant | Connector A sends request for tenant B | Cannot expand scope from input data |
| Identity conflict | Two different source IDs share the same email | Does not auto-merge accounts, data, or permissions |
| Attribute change | Email changes while keeping stable source identity | Does not create a new subject just because contact address changed |
| Re-onboarding | Reactivating a subject whose prior permissions were revoked | Does not auto-restore all old permissions |
| Post-approval edit | Changing subject, tenant, target, or adding permissions | Old approval cannot be used for new content |
| Out-of-policy grant | Submitting admin role in self-declared request | Does not grant role without an authorizing decision |
| Activation | Missing mandatory factor, wrong federated identity, or wrong tenant | Does not create a complete usable state |
| Invitations | Using expired code, superseded code, or already-used code | Does not complete activation; obeys timing and anti-reuse rules |
| Concurrency | Two workers or two activation requests running simultaneously | Does not create duplicate accounts or consume one code multiple times |
| Lost response | Target creates successfully but orchestrator times out | Reconciles result and does not create an extra account |
| Stale events | Joiner arrives after a newer cancellation or revocation change | Does not re-enable account or permissions from stale state |
| Partial failure | Account creation succeeds but mandatory permission grant fails | No false completion; enters proper hold, retry, or compensation state |
| Compensation scope | Accounts or permissions already existing from another workflow | Does not delete or revoke outside the scope of the request being undone |
| Retries and deadlines | Transient error persisting up to sample limit | Moves to intervention and alerts on time; no infinite retries |
| Reconciliation | Target permission drift, missing or failed source snapshot | Detects drift; does not bulk-modify from invalid source |
| Data and logs | Inspecting success, failure, and manual support flows | Correlated evidence present, containing no secrets or excess data |

Tests should use mock identities, tenants, and target systems with varied relationships. For invitation expirations or retry schedules, use a controllable clock to test before, at, and after boundaries.

Verify outcomes against actual target state, memberships, and effective permissions, not just orchestrator responses. For partial failures, verify what must *not* happen, such as unintended admin permissions or duplicate accounts.

## 14. Requirement traceability and specification template

Risks, requirements, design, and tests can be linked in a chain:

```text
Risk: provisioning account to wrong person
  → Requirements: PA-02, PA-03, and PA-07
  → Design: stable source key, identity linking, and activation conditions
  → Tests: duplicate email, changed email, mismatched activation identity

Risk: unauthorized admin privilege grant
  → Requirements: PA-04 and PA-05
  → Design: versioned permission mapping and content-bound approvals
  → Tests: self-declared permissions, post-approval edits, and cross-tenant

Risk: duplicate creation or false completion
  → Requirements: PA-09, PA-10, and PA-14
  → Design: idempotency, target mapping, and per-step states
  → Tests: lost responses, concurrent processing, and partial failures
```

When adding an identity source, tenant, target system, or mapping rule, re-evaluate attribute authority, connector scope, activation conditions, and reconciliation capability. Renaming groups or changing integration configs can also introduce unintended permissions.

A requirement for an account type can follow this template:

> Upon receiving **[event or request]** from **[authorized source and caller]**, the system must verify **[identity, tenant, version, and join conditions]**, apply **[policy or approval]**, then create or link **[target account]** using **[stable key]**. Grant only **[permission set and scope]** and permit activation only when **[authentication conditions and mandatory confirmations]** are satisfied. Reprocessing must **[not create duplicates]**; partial failures must lead to **[state, retry, or compensating action]**. Outcomes must be confirmed within **[deadline]**, reconciled per **[cadence and scope]**, and proven via **[events and test cases]**.

A complete provisioning specification clarifies why an account is created, whom it belongs to, which permissions it receives, and when it becomes usable. When those decisions have trusted sources, observable states, and acceptance criteria, account provisioning becomes an implementable and verifiable security requirement.
