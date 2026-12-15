# Account provisioning

## Lesson objectives

**Account provisioning** is the process of creating and configuring an account on a target system so that the right principal can use the service according to policy. This process typically includes linking the account with a source identity, setting managed attributes, establishing status, and applying initial authorized permissions.

In IAM, successfully creating a row in a user table is only part of provisioning. The account must also belong to the right person or workload, reside in the right organization, have appropriate permissions, and only be usable when activation conditions are met.

After this lesson, you will be able to:

- Distinguish account provisioning from identity enrollment, authentication, authorization, and SSO login.
- Describe the flow from an identity source to an account in a target application.
- Compare manual provisioning, event-driven automated provisioning, and just-in-time (first-login) provisioning.
- Design account linking, initial permissions, and activation conditions according to the principle of least privilege.
- Handle duplicate requests, partial failures, stale events, and drift between desired state and actual state.

## 1. What does account provisioning create?

An account is an object that a target system uses to identify a principal within its scope. An account may have an internal identifier, profile attributes, login links, status, and relationships with access permissions.

For example, a company hires Lan and maintains Lan's profile in the HR system. For Lan to use the documentation portal, the system needs to create a local account or establish an account link that the portal understands. If Lan also needs the timekeeping system and the customer support tool, each system may have a corresponding account.

A common relationship is:

```text
Lan's source identity
    ├── account at the documentation portal
    ├── account at the timekeeping system
    └── account at the customer support tool
```

A person does not always have only one account across the entire organization. A principal may have a regular account and a separate administrative account according to policy. Conversely, having multiple accounts must not eliminate the ability to identify the owner and purpose of each account.

### Objects to distinguish

| Object | Role | Example |
|---|---|---|
| Source identity record | Basis for identifying and managing a principal within the organization | Employee record with an active employment relationship |
| Target account | Representation of a principal in a specific system | Lan's account on the documentation portal |
| Authenticator | Means of proving control of an account or login identity | Registered passkey |
| Access permission | Allowed action on a resource within a specific scope | Reading employee policies |
| Service license | Condition for using features under a product model | License for a collaboration tool |

Assigning a license does not by itself prove identity, nor does it replace permission checks on data. Similarly, an account may have already been created without a local authenticator because sign-in is delegated to an identity provider.

## 2. Where provisioning fits in IAM

### 2.1. Different from identity proofing and enrollment

Identity proofing evaluates whether a principal is who they claim to be within the required scope. Enrollment establishes the identity relationship and necessary mechanisms according to policy. Provisioning delivers the account and required configuration to the target system.

An HR profile creation event can be an input to provisioning, but it does not by itself prove that all verification or activation requirements are complete. For services that allow self-asserted information, the system still needs to accurately represent that limitation rather than treating every created account as a high-assurance verified identity.

### 2.2. Different from authentication

Authentication verifies whether the accessing user or workload controls an appropriate authentication factor. Provisioning prepares the account object and configuration so the principal can be recognized by the target system.

An account existing does not mean the principal has signed in. A successful authentication also does not automatically mean every application has an account or has granted permissions to that principal.

### 2.3. Different from authorization

Provisioning can enforce decisions to assign groups or roles, but those decisions must come from appropriate policy and authority. A connector should not infer administrative privileges simply because a new account was created.

When a principal uses a service, the system must still check permissions for the current action and resource. An `ACTIVE` status does not mean the account can access all data.

### 2.4. Different from SSO and identity federation

SSO enables users to use a login relationship through an identity provider. An application may still need a local account to store configuration, permissions, licenses, or business data.

OAuth/OIDC and federated login mechanisms are not by themselves a complete account lifecycle management process. A system may use SSO for sign-in and a separate provisioning channel to create, update, or disable accounts.

## 3. Components in a provisioning architecture

```mermaid
flowchart LR
    A[Authoritative identity source] --> B[IAM lifecycle management system]
    B --> C[Policy and approvals when needed]
    C --> D[Desired account state]
    D --> E[Provisioning connector]
    E --> F[Target application or directory]
    F --> G[Read back and reconcile state]
    G --> B
    B --> H[Auditing and processing monitoring]
```

### 3.1. Authoritative identity source

An authoritative source provides data that the organization authorizes for managing a specific type of principal or attribute.

| Principal type | Source or process that may be used | Details to clarify |
|---|---|---|
| Employee | HR system | Employment relationship, effective date, and organizational unit |
| Contractor or partner | Contract management process, assigned sponsor | Relationship owner, scope, and expiration date |
| Customer | Service registration and customer management flow | Enrollment conditions and assurance level per service |
| Workload | Provisioning platform or runtime environment management system | Owner, project, environment, and intended purpose |

A source may be authoritative for one attribute but not authoritative for all access permissions. For example, the HR system can confirm department membership, but granting database administrator privileges still requires separate policy and an authorized approver.

### 3.2. Lifecycle orchestration system

This component receives events or reads source data, determines required accounts, applies policy, and tracks execution. It needs to know which party manages each data field and each permission group.

If there are multiple sources, precedence rules must be defined per attribute or decision. The most recently updated record should not arbitrarily overwrite all data regardless of whether that source has authority.

### 3.3. Connectors and target systems

A connector translates the desired state into operations supported by the target system, such as calling an API, updating a directory, or using an account provisioning protocol.

Connectors must handle differences in field names, permission groups, statuses, and technical limits. A `DISABLED` status in one system does not necessarily have all the same effects as a similarly named status field in another system.

## 4. Common provisioning models

| Model | Implementation | Strengths | Aspects requiring control |
|---|---|---|---|
| Manual | Operators create accounts based on approved requests | Usable when a system lacks integration | Operational errors, lack of audit trail, and inconsistent configuration |
| Scheduled or batch | Periodically reads source and creates/updates accounts | Suitable for integrations without real-time events | Latency and how changes between runs are detected |
| Event-driven | Lifecycle events trigger the provisioning process | Shortens time from source change to target system | Duplicate requests, out-of-order events, stale events, and partial failures |
| JIT, just-in-time | Creates the account when the principal first signs in per policy | Avoids pre-creating accounts that may never be used | Mislinking principals, default permissions, and post-login management |
| Via API or dedicated protocol | Uses a channel supported by the target system to manage accounts | Automation and structured reconciliation | Connector permissions, API semantics, and actual level of support |

SCIM is an example of a protocol used to exchange and manage identity objects between systems. A product supporting SCIM does not automatically guarantee it supports every operation, every attribute, or every status semantic that an organization needs.

### JIT does not eliminate lifecycle management responsibility

With JIT, the application must validate the sign-in result according to the protocol and trust configuration before creating or linking an account. The issuer, subject identifier, and organization scope must be controlled.

An existing account should not be automatically claimed simply because the email in a login result matches a stored email. Different identity providers and different organizations may have different identifier scopes.

JIT also does not automatically revoke permissions when a user stops signing in again. Organizations still need mechanisms to handle relationship changes, close accounts, and reconcile existing accounts.

## 5. End-to-end provisioning flow

### Step 1: Confirm need and effective time

The system needs to know why the account is being created: a new employee, an application access request, a sponsored partner, or a deployed workload.

Inputs must come from an authorized source or process. A user self-entering a department name or sending `createAdmin=true` from the browser is not sufficient to generate corresponding privileges.

If there are start and end dates, they must be factored into the decision. An existing hiring record does not automatically authorize full service usage before the effective date.

### Step 2: Resolve and link the right principal

The system needs a stable source identifier and a mapping relationship to the target account. Display names, emails, or usernames can change or be reused according to each system's policy.

Example of a mapping relationship:

```text
Organization: org_demo_4
Source identity: person_demo_52
Target system: knowledge-portal
Account purpose: STANDARD
Target account: account_demo_73
```

The correlation key combination must fit the actual data model. If the organization allows separate administrative accounts, account purpose may be a necessary component so two valid accounts are not mistakenly merged.

When encountering an account with the same email, the system must verify the mapping relationship through a proper process. Do not automatically attach the new person's permissions to the old account just to avoid a duplicate error.

### Step 3: Compute configuration and authorized permissions

The system determines the desired state: managed attributes, baseline groups, required licenses, and authorized permissions.

Some permissions may be granted automatically by policy; sensitive permissions may require approval or additional conditions. Baseline permission grants should be limited to identified needs, avoiding overly broad roles used merely to reduce configuration effort.

RBAC can map access profiles to groups or roles. ABAC can use attributes such as organization, employment relationship, and resource scope. Regardless of the model used, attributes affecting permissions must have clear update sources and authority.

### Step 4: Create or update the target account

The connector performs authorized operations. On systems that support it, the account can be created in a pending-activation state to prepare attributes and permissions before allowing normal access.

If the target system creates active accounts immediately by default, the flow must have equivalent controls so resources are not exposed or overly broad temporary permissions created while configuration is incomplete.

When an account already has a valid mapping, a duplicate event typically needs to update or confirm state rather than creating an additional account. Changes should only touch fields and permissions within the scope managed by the flow.

### Step 5: Prepare the sign-in mechanism

Depending on the architecture, the account may use local authentication or federated login. For local accounts, a secure authenticator setup process is needed. For SSO, a link to the exact identity verified by the provider must be established.

Long-lived passwords should not be sent in plaintext via email. An activation invitation must have controlled scope, expiration, and usage; opening an invitation does not automatically grant all permissions before required conditions are completed.

MFA enrollment must match the account's requirements. Provisioning should not automatically mark "MFA enabled" simply because the account exists at the IdP.

### Step 6: Conditional activation

An account should only be allowed for normal use when relevant conditions are met, such as an active source relationship, completed enrollment checks, an appropriate sign-in mechanism, and no activation-blocking decision.

A pre-scheduled job must re-check status at execution time. If the employee cancels onboarding or the contract has ended, an old activation job must not make the account active again.

### Step 7: Read back, record results, and reconcile

Sending a command successfully does not guarantee the target system has finished applying it. For asynchronous operations, the result must be tracked or state read back using supported mechanisms.

Results should clearly record which account was created, which permissions were applied, and which steps are still pending. Afterward, periodic or event-driven reconciliation helps detect missing accounts, extra accounts, or configurations that have drifted from policy.

## 6. Desired state vs. actual state

### 6.1. Why are both needed?

**Desired state** describes what the account should have according to the source and policy. **Actual state** describes what the target system actually has at the relevant observation.

Example:

| Component | Desired | Actual | Interpretation |
|---|---|---|---|
| Documentation portal account | Exists | Exists | Account creation condition met |
| Employee policy reader group | Present | Absent | Permission assignment step pending or failed |
| Account status | Pending activation | Pending activation | Correct condition before start date |
| Support tool account | Not yet authorized | Exists | Drift present requiring source investigation |

A request should not be considered complete simply because `provisioned=true` was set in the orchestration system. That flag must have clear meaning and scope: whether the command was sent, the account was created, or all required configuration was achieved.

### 6.2. Separate processing status from account status

| Status type | Illustrative examples | Meaning |
|---|---|---|
| Provisioning progress | `PENDING`, `RUNNING`, `PARTIAL`, `FAILED`, `SUCCEEDED` | Where the execution process stands |
| Target account status | `PENDING_ACTIVATION`, `ACTIVE`, `DISABLED` | Whether the account is usable under the target system's semantics |
| Sync status | `IN_SYNC`, `DRIFT_DETECTED`, `UNKNOWN` | Degree of alignment between desired and observed results |

These names are design examples only. An account may have been correctly created in a pending-activation state and the corresponding provisioning step considered successful. Conversely, an active account with excess permissions may represent drift that needs remediation.

### 6.3. Example desired-state record

The data below uses synthetic identifiers and timestamps, not a mandatory protocol format.

```json
{
  "provisioningRequestId": "prov_demo_28",
  "organizationId": "org_demo_4",
  "sourceSubjectId": "person_demo_52",
  "sourceRevision": 17,
  "targetSystem": "knowledge-portal",
  "accountPurpose": "STANDARD",
  "desiredAccountStatus": "PENDING_ACTIVATION",
  "accessProfile": "employee-basic",
  "managedEntitlements": [
    "employee-policy-reader"
  ],
  "effectiveFrom": "2026-01-20T01:00:00Z",
  "policyVersion": "employee-provisioning-v1",
  "correlationId": "corr_demo_61"
}
```

`sourceRevision` illustrates a data version within the scope of a single source, not a sequence number that can be arbitrarily compared across all sources. `managedEntitlements` lists the permissions the flow is responsible for managing; it does not automatically represent every permission existing in the target system.

The record contains no passwords or connection secrets. Secrets required by the connector must be managed through an appropriate mechanism and not placed in provisioning events or logs.

## 7. Error handling in distributed systems

### 7.1. Duplicate requests and idempotency

Events may be redelivered, connections may drop right after the target system creates the account, or an operator may retry a step with an uncertain outcome.

**Idempotency** here means that reprocessing the same request produces no additional effects beyond the authorized state, such as not creating two accounts or granting unintended permissions.

A request ID, stable principal mapping, and appropriate data constraints are required. Simply checking "account not found yet" and then creating it in two unprotected operations can hit race conditions when two processes run concurrently.

### 7.2. Uncertain outcome due to connection failure

When an account creation API times out, do not assume the operation failed and unconditionally invoke create again. The account may already exist on the target system.

The flow should use the API's idempotency mechanism if available, or look up via a reliable correlation relationship to determine the outcome. A record with a matching email is not enough to conclude it is the account this request just created.

### 7.3. Partial failure

For example, the account was created and baseline groups were assigned, but the license assignment step failed. The result is `PARTIAL`, meaning not everything is undone and not everything is complete.

The system must save progress, determine whether activation is allowed in that situation, and retry the appropriate step. Do not delete every created account just to start over if that action could lose data or cause additional side effects.

### 7.4. Out-of-order events

An older new-hire event may arrive after a hire-cancellation or termination event. If applied in arrival order without checks, the system could recreate or reactivate an account that is no longer authorized.

The flow must consider source version, effective status, and precedence rules for decision types. At execution time, it should re-check the current desired state instead of blindly replaying all old actions.

A retry of a permission assignment from last week must not cause a permission revoked today to reappear.

### 7.5. Rate limits and unavailable sources

When a target system rate-limits or goes down, appropriate queues, retry backoff intervals, and alerts are needed. Do not increase call counts indefinitely or skip checks just to finish faster.

In particular, when current state is unknown, represent `UNKNOWN` or an equivalent pending status. Do not assume an account is ready simply because no new errors were received.

## 8. Reconciliation and configuration ownership

Reconciliation means comparing source data and desired state against what the target system actually has.

Common drifts include:

- The source requires an account, but the target system does not have one yet.
- An account exists, but no owner or valid basis for retention can be found.
- Managed attributes differ from the source.
- An account still holds expired permissions or has not received authorized permissions.
- An account was disabled, but another sync run is trying to re-enable it.

### Do not auto-remediate every discrepancy the same way

An account may be manually suspended by the security team due to an incident. The HR source still listing the employee as active does not mean the connector is allowed to override the suspension decision.

Similarly, there are attributes managed separately by the application and permissions managed by other approval workflows. The provisioning flow must know its scope to avoid overwriting valid configurations outside that scope.

For excess or unknown-origin permissions, the organization needs a policy to detect, review, and remediate them. "Outside the managed flow" does not mean an anomalous administrative privilege may be ignored.

### Read-back also has time limits

Observed results may be a point-in-time snapshot or subject to target-system sync lag. The observation timestamp should be recorded, and the system should know when convergence can be concluded.

The goal is to bring state into compliance with policy and clearly know what remains unconfirmed, rather than merely adding more success flags in the orchestration system.

## 9. End-to-end example: provisioning a new employee account

### 9.1. Before the start date

The HR system creates Lan's profile with a future start date. Policy allows preparing the documentation portal and timekeeping system accounts in advance, but without enabling normal usage permissions yet.

The IAM system links the source profile with the target accounts, creates a pending state, and applies authorized configuration. Administrative privileges or customer-data access are not part of the baseline package, so they are not granted.

### 9.2. Completing the sign-in mechanism

Lan completes enrollment steps and sets up an authenticator per policy. With SSO, the target application uses a link to the right principal at the identity provider.

If an application already has an account with the same email, the system does not automatically assign that account to Lan. The case must be resolved using principal correlation and an appropriate linking process.

### 9.3. At the effective time

The activation job re-checks the HR relationship, enrollment conditions, and any existing restriction decisions. Only when requirements are met are the relevant accounts allowed to be used within policy scope.

The system reads back results. If the documentation portal is ready but the timekeeping system still has a connector error, the report must clearly indicate each target's status instead of a generic notice claiming all accounts are ready.

### 9.4. After Lan transfers departments

A department change may alter the access profile. The flow needs to recompute current permissions, handle permissions that no longer have a basis, and grant new permissions when conditions are met.

Do not merely append permissions on every change. That approach easily leads to privilege accumulation. Details of handling changes belong to the account lifecycle, but provisioning design must record permission provenance from the start to support this step.

### 9.5. If Lan cancels onboarding

The source updates the relationship to no longer active. An old activation job or retry request must not recreate an active state.

Prepared accounts must be handled according to the corresponding termination process. That an account was never logged into is not a reason to skip lifecycle management.

## 10. Provisioning for workloads and privileged accounts

### 10.1. Workloads need a clear owner and purpose

A workload can be a service, an automated job, or an application component. Provisioned accounts or identities must be tied to an operational owner, project, environment, and minimum permissions for the task.

Workloads should not default to interactive user sign-in or share an employee's personal account. If the platform supports managed identities and credentials, the design should consider using them appropriately rather than copying long-lived secrets across multiple locations.

When a workload is deleted or changes owners, related links and permissions must also be managed. An ownerless service account poses a major challenge for later review and privilege revocation.

### 10.2. Privileged accounts are not in broad defaults

An active employee account does not automatically lead to an active administrative account. Privileged access requires business justification, scope, approval where applicable, and an appropriate authentication mechanism.

Separating regular and privileged accounts or sessions is a policy-driven option. In all cases, the system must be able to link the account to an accountable principal and track permission grants.

## 11. Protecting the provisioning channel

### 11.1. Connectors are sensitive-privilege components

Connectors can create accounts and assign groups, so their credentials must be carefully managed. Permissions should be scoped to the target systems, organizations, attributes, and operations required by the task.

Do not use a single global administrative credential if a narrower appropriate scope can be granted. Do not place connector secrets in events, logs, or configurations exposed to application users.

### 11.2. Protecting event sources and organizational scope

The server must validate the event source, structure, and relationship to the source principal. A request from organization A must not be allowed to create or update an account in organization B simply because the sender modified the `organizationId` field.

Role mapping must be controlled on the server side. Self-asserted values such as `department`, `role`, or `accountPurpose` do not automatically become privilege-granting decisions.

### 11.3. Protecting activation and sign-in links

Invitations and activation links must avoid exposure through logs or unnecessary channels. Reuse or forwarding must not grant permissions beyond what policy allows.

If the flow requires recipient proof or additional authentication, those conditions must be verified before completion. Do not treat possessing a URL as sufficient for all risk levels.

## 12. Auditing and operational evaluation

Each operation should have an audit trail sufficient to answer:

- For which principal and in which organization was the account created or updated?
- Which source or request triggered the operation?
- Which policy and approvals authorized the initial permissions?
- Which target account, attributes, and permissions were applied?
- Was the outcome confirmed on the target or only dispatched?
- Were there partial failures, exceptions, or manual interventions?

Correlation IDs help track a request across multiple components. Logs do not need to contain passwords, access tokens, or full personal data to meet this goal.

Useful metrics include time from effective event to account readiness, number of failed or partial requests, reconciliation lag, ownerless accounts, and instances of excess privilege. A high API call success rate does not by itself prove every account complies with policy.

Reporting scope must be clear. "Account created", "baseline permissions configured", and "ready for user" may be three distinct milestones.

## 13. Common mistakes

| Mistake | Consequence | Appropriate design direction |
|---|---|---|
| Treating a `users` row as complete provisioning | Account may lack permissions, sign-in, or proper status | Define completion criteria per target system |
| Using email as the sole basis for linking | May mislink accounts and permissions | Use stable identifiers, org scope, and controlled mapping relationships |
| Granting broad roles so users do not lack access | Violates least privilege and is hard to revoke later | Minimal access profile plus a process for additional permissions |
| Auto-enabling accounts as soon as source has a record | Early access or bypassing enrollment conditions | Check effective time and activation conditions |
| Retrying create operations without checking prior outcome | Duplicate accounts or unintended configuration | Handle idempotency and determine outcome via reliable correlation |
| Replaying old events in arrival order | Reactivates revoked accounts or permissions | Check version, current state, and precedence rules |
| Only adding permissions across changes | Privilege accumulation | Compute desired state and track permission provenance |
| Sync overwriting all manual states | May reverse security suspension decisions | Define field ownership and decision precedence |
| Treating JIT or SSO as full lifecycle management | Missed accounts and permissions when relationships change | Have separate update, termination, and reconciliation mechanisms |
| Reporting success immediately upon sending command | Misses partial failures on the target system | Track results and read back via supported mechanisms |

## 14. Key takeaways

- Account provisioning delivers authorized accounts and configurations to the right target systems; creating a user record is only part of the process.
- Source identity, account, authenticator, license, and access permissions serve distinct roles.
- Account linking requires stable identifiers and clear scope; matching names or emails are not enough to auto-merge.
- Initial permissions must be justified, scoped to need, and must not bypass activation conditions.
- Automation must handle duplicate requests, stale events, partial failures, and semantic differences across systems.
- Desired state, actual state, and reconciliation show whether accounts truly comply with policy.
- Provisioning is the beginning of account management; the design must support changes, permission revocation, auditing, and least privilege throughout the entire lifecycle.
