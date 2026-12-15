# Separating account management admins

## Lesson objectives

In the Tiering chapter of Privileged Access Management (PAM), **separating account management admins** means separating the identities and permissions used to manage accounts from identities used for daily work and from unrelated operational privileges. Separation must also preserve boundaries between account groups with different sensitivity levels.

Creating two usernames is insufficient. If a daily account can still reset credentials of an administrative account, or a helpdesk account can modify privileged groups, a boundary in naming does not reflect actual control permissions.

After this lesson, you will be able to:

- Distinguish account management, account usage, and system operations.
- Design administrative identities by function and tier.
- Constrain permissions to create, lock, reset credentials, manage MFA, and edit membership.
- Detect indirect escalation paths through attributes, groups, recovery, and synchronization.
- Combine PAM, JIT/JEA, approvals, and separation of duties.
- Verify boundaries via effective permissions at the directory or target system.

## 1. What does an account management admin manage?

Account management is not a single permission. It can span many capabilities with very different consequences:

| Capability | Impact to evaluate |
|---|---|
| Create account | Can create a new principal to receive permissions |
| Enable, disable, or unlock | Alters ability to use an identity |
| Reset password | Can create ability to authenticate on a user's behalf |
| Add or replace authenticator | Can create a new sign-in path |
| Edit email or recovery info | Can alter identity recovery paths |
| Edit group or role membership | Can grant or remove direct/indirect permissions |
| Change group or application owner | Can transfer resource or identity administrative rights |
| Add credential for workload | Can permit operating under a service's permissions |
| Revoke sessions or tokens | Can halt ongoing access |
| Move objects or edit attributes | Can affect policies, sync, or dynamic permission assignment |

Someone permitted to unlock ordinary accounts does not necessarily need to reset MFA, edit administrative groups, or add credentials to services.

Conversely, a permission appearing to be “edit profile details only” can be sensitive if that attribute is used to grant permissions or recover accounts.

### Running example

Lan both supports employee account lifecycles and operates a staging service. The design uses:

- A daily identity for email and office applications.
- An ordinary-account management identity with constrained tasks and scope.
- A service operations identity with narrow roles activated via PAM.
- If assigned identity-platform administration duties, a corresponding separate identity and administrative path.

Do not let the ordinary-account support identity reset credentials of identity-platform administration identities.

## 2. Why separate from daily accounts?

Email, browsers, and ordinary applications encounter extensive untrusted content. If that same account retains identity-modification permissions, a session or endpoint incident can become a broad privilege-granting incident.

Separating identities narrows purpose and enables separate conditions:

- Authentication method and freshness.
- Source machine and usage environment.
- Requestable roles.
- Approvals for sensitive operations.
- JIT duration.
- Evidence and alerting.

Yet these conditions must be enforced. Simply changing a username suffix from `lan` to `lan-admin` creates no technical isolation.

### Do not store the same secret for every identity

Reusing passwords or unscoped keys between daily accounts and administrative accounts increases the chance one incident compromises both.

Manage credentials by purpose, source, and lifecycle. If a physical authenticator serves multiple credentials, understand how each credential is bound and shared risks upon device loss; do not treat multiple display names as completely independent instruments.

## 3. Separating account management from system operations

Application administrators needing to deploy or restart services do not necessarily need rights to create directory users. Account lifecycle managers likewise do not necessarily need to read application data or open administrative shells.

An illustrative matrix:

| Identity or role | Primary work | Scope | Permissions not granted by default |
|---|---|---|---|
| Everyday user | Email, documents, and apps | Normal needs | Edit others' credentials or groups |
| Account lifecycle operator | Assigned account lifecycle tasks | In-scope standard accounts | Reset privileged accounts, edit sensitive groups |
| Service operator | Service operations | Approved services and environments | Core identity management |
| Privileged identity operator | Manage privileged identities per duty | Defined sensitive scope | Self-approve all changes |
| Auditor | Inspect evidence | Permitted audit data | Modify accounts or delete trails |

The table does not require every organization to create exactly five accounts per person. It illustrates responsibilities that must be analyzed and separated by risk.

In small organizations, one person may cover multiple responsibilities. That does not mean the system may skip recording the principal, controlling activation, and handling duty conflicts.

## 4. Maintaining boundaries by tier

In the illustrative model, Tier 0 includes capabilities controlling the identity platform. Server, application, and endpoint domains may be partitioned into other tiers or boundaries per organizational architecture.

Specific tier names matter less than the principle:

> An identity with duties in a less sensitive scope must have no path to unilaterally manage credentials or permissions of an identity in a more sensitive scope.

### Do not separate administrative groups alone

An account management operator may sit outside Tier 0 groups yet carry equivalent impact if allowed to:

- Reset a Tier 0 account.
- Add an MFA method for that account.
- Change the owner of a privileged group.
- Edit a nested group leading to Tier 0 rights.
- Add credentials to an application holding high identity permissions.
- Change attributes used by synchronization systems to grant privileged roles.

Classification must follow actual capabilities and control paths.

### Separate the administrative source as well

Sensitive account management identities must be used from an administrative source meeting the corresponding trust level.

Using multiple accounts across tabs on the same daily machine does not automatically protect them from OS-level code. Browser profiles help reduce mix-ups yet do not replace designed device or environment boundaries.

When needing to work across multiple tiers, users switch to the appropriate identity and administrative path. Do not bring the highest account down to a less trusted machine for a “quick fix”.

## 5. Designing scope for account management

Scope may rely on containers, organizational units, account groups, or an explicit object set. However, object storage scope does not always equal permission scope.

At minimum, examine:

1. Which objects are affected?
2. Which attributes and operations are permitted?
3. Are any sensitive objects inside the scope?
4. Can objects be moved into scope to gain rights over them?
5. Are there indirect changes to out-of-scope groups or roles?
6. Who can edit the scope itself or rules defining membership?

### Example of narrow delegation

A role might allow:

- Unlocking standard employee accounts within an assigned unit.
- Disabling accounts per verified business requests.
- Reading minimal attributes to identify the object.

That role is not permitted by default to:

- Edit privileged groups.
- Reset administrative credentials.
- Change recovery information for arbitrary accounts.
- Create high-privilege service accounts.
- Modify authorization or synchronization policies.

If the system does not support task separation at the desired granularity, use a brokering service with checks and commensurate target protections, or adjust the workflow. Do not assume a narrow UI right compensates for overly broad directory rights callable directly.

### Protected identities are not identified by name alone

Do not exclude privileged accounts solely by an `admin-` prefix. An identity may hold high privilege via roles, nested groups, ownership, or workload credentials.

The protected-object inventory must rely on authoritative data and effective permissions. When an object cannot be verified as belonging to permitted scope, do not execute a sensitive credential-changing operation based on guesswork.

## 6. Credential resets and recovery are high-impact privileges

Resetting passwords, adding authenticators, or modifying recovery can enable using someone else's identity. These are indirect privilege-granting paths, not mere user assistance.

### Operations to distinguish

| Operation | Must not be inferred automatically |
|---|---|
| Unlock account | Permitted to reset password or MFA |
| Reset password | All old sessions and tokens were revoked |
| Remove lost authenticator | Sufficient proof exists to enroll a new method |
| Change recovery email | Permitted to transfer identity control |
| Disable account | All target connections and grants have ended |

Each action requires separate authority, conditions, and evidence per policy.

### Do not let helpdesk manage recovery paths of higher administrators

A compromised helpdesk account can become an entry path into the identity system if allowed to reset privileged accounts or add authenticators for them.

Design a separate process for administrative identities: verify the requester, use appropriately authorized actors, enforce separation of duties when needed, and record evidence. Do not fall back to a temporary password issued by support over a weak out-of-process channel.

### Current session is not always enough for authenticator changes

If a web session is stolen, allowing that session to enroll a new authentication method can create a persistent sign-in path.

Treat adding or replacing methods as sensitive actions: require fresh authentication evidence and proper checks, bind to the right identity, and enforce change notifications alongside controlled recovery flows.

## 7. Managing membership and privilege-granting attributes

Group-based authorization aids operations, yet permission to edit a group equals controlling the capabilities that group confers.

### Analyzing direct and indirect groups

```mermaid
flowchart LR
    A[Account management operator] -->|edits membership| G[Delegated group]
    G -->|nested inside| P[Privileged group or role]
    P -->|grants capability| T[Sensitive system]
```

If this chain exists, someone editing the group at the start has an impact path to the system at the end. Do not inspect only the group name displayed in the UI.

For ownership, know what an owner is actually permitted to do. Permission to change owners can lead to editing membership or credentials depending on platform semantics.

### Seemingly ordinary attributes that carry privileges

An attribute such as department, worker type, or role code may be used by automated rules to grant groups. If an account management operator can edit that attribute, they can influence privileges indirectly.

Similarly, email or phone numbers may participate in recovery. They are no longer merely contact fields in that context.

Explicitly flag “security-impacting” attributes and govern them by impact rather than by form placement.

### Synchronization does not erase responsibility boundaries

If PAM or a cloud directory ingests data from another source, evaluate who can edit the source, sync rules, and execution runtime.

A source labeled HR or secondary directory is not automatically safe to decide all administrative privileges. Define which attributes are authoritative for which purposes.

## 8. Combining PAM, JIT, and JEA

Instead of granting a broad standing account-management role, tasks can be split and activated on demand:

- Unlock standard accounts.
- Disable per verified request.
- Reset credentials per procedure.
- Edit membership of a permitted group set.
- Manage privileged identities in a separate flow.

### Eligibility is not active privilege

A user may be eligible to request a role yet activate it only after justification and approval. This state must be distinguished from standing membership or active grants.

PAM must bind issuance to the right principal, operation, scope, revision, and duration. Prevent clients from swapping target IDs post-approval to apply the same privilege to another user.

### Target must enforce boundaries

Two layers require verification:

1. Does PAM or the broker reject out-of-scope tasks?
2. Is the target identity or account constrained correspondingly?

If a broker holds very broad credentials, the path using those credentials must be protected from bypass or arbitrary execution. Do not claim JEA solely from a PAM role name.

### Short TTL does not undo impacts

A 10-minute grant to edit groups can create membership lasting months. A grant to add credentials to a workload can create an access path persisting after the grant ends.

Therefore, persistent changes must be audited and verified. Expiration of the operator's rights differs from rolling back valid or unauthorized business changes.

## 9. Separation of duties by person, not just by account

One person holding two accounts does not become two independent approvers.

If policy prohibits self-approval, the system must link identities to the same accountable human. Do not let a user submit a request using account A and approve it with their own account B as independent verification.

### Responsibility pairs to examine

- Requester and approver of sensitive changes.
- Policy modifier and policy approver.
- Credential changer and identity verifier during recovery.
- Operator and evidence reviewer.
- Mapping manager and recipient of privileges from that mapping.

Not every task requires two people. Policy must match risk and operability, yet when independence is required, genuine independence must be enforced.

### Avoid self-escalation loops via configuration administration

Someone lacking a privileged role who can edit group-mapping rules can grant that role to themselves. Similarly, someone editing a role's scope can widen it without renaming the role.

Inspect permissions to alter policies, membership, and scope alongside usage permissions. Viewing only active role lists fails to uncover these paths.

## 10. Administrative identity lifecycle

### Creation and linkage

Administrative accounts need a clear human or workload owner, rationale for existence, scope, tier, authentication method, and recovery procedure.

Link to humans via authoritative identifiers, not merely email or display name. If deleted and recreated with the same username, the new object must not automatically inherit old permissions solely due to name matching.

### Role transitions

When users change teams or duties, review all of:

- Direct roles.
- Source and nested groups.
- Eligibility.
- Active grants.
- Group management or ownership rights.
- Credentials or authenticators.
- Other administrative identities held by the same human.

Removing one role assignment is insufficient if other privilege-granting paths remain.

### Offboarding or suspension

Block new access and process sessions, tokens, grants, credentials, and related automated tasks per policy.

Do not leave a background job dependent on an individual administrative account's token and keep that account active after the user departs. Migrate work to properly designed workload identities and assess permissions separately.

### Do not use shared accounts instead of inventory

One `helpdesk-admin` account for the whole team undermines per-person attribution and revocation. If legacy systems force shared target accounts, PAM must link individual identity, request, session, and credential lease.

That mapping supports investigation yet does not turn every target log into an individual identity, especially if paths exist outside the broker.

## 11. Illustrative workflow for a valid reset

Suppose Lan is assigned to support credentials of standard employee accounts in unit A.

1. Lan signs into PAM using the appropriate account-management identity from an accepted source.
2. Lan selects the credential reset task within assigned scope.
3. System loads the target from an authoritative source, verifying stable ID and account type.
4. Verifies business request and identity of the person needing support per procedure.
5. Confirms target is not in a protected set or holding out-of-role capabilities.
6. Performs approval if required by policy.
7. Activates narrow permissions and re-checks state prior to execution.
8. Executes reset via target-supported mechanism; exposes no secret in logs or tickets.
9. Records outcome, notifies via permitted channel, and handles related sessions per policy.
10. Revokes grant, reconciles, and stores evidence.

Target details can change between viewing and execution. Re-verification or binding mechanisms are needed rather than relying on a stale open screen.

### If the target turns out to be a privileged account

Do not elevate the current role just to finish quickly. Hand off to an authorized flow with appropriate scope and evidence.

If the target cannot be classified yet, do not assume it is a standard account. Output should state conditions remain unverified rather than fabricating a conclusion that the user is invalid.

## 12. Task validation pseudocode

```text
function execute_account_task(actor, request):
    task = load_authoritative_request(request.id, request.version)
    target = resolve_target_by_stable_id(task.target_reference)

    require actor.is_authenticated_as_expected_admin_identity
    require source_environment_satisfies_policy(actor, task)
    require actor.is_eligible_for(task.operation, task.scope)

    require target.belongs_to_allowed_management_scope
    require target.security_classification_is_verified
    require operation_is_allowed_for_target_class(task.operation, target)

    require sensitive_attribute_and_membership_rules_pass(task, target)
    require approval_and_separation_rules_pass(actor, task)
    require current_target_and_request_still_match_approved_scope

    grant = activate_scoped_time_limited_permission(task)
    result = execute_once_with_authoritative_target_checks(grant, task)

    record_without_credentials(actor, task, target, result)
    reconcile_and_revoke_grant(grant)
    return result
```

This is a conceptual model, not production code. A real implementation must handle transactions, retries, unknown outcomes, and effective permissions at the target.

A reset command that reached the target yet lost its response must not be retried arbitrarily. Outcomes must be reconciled to avoid changing credentials multiple times or misreporting status to the supported user.

A time-limited granted permission must also actually be revoked or expire. Do not merely flip a status flag in PAM's database.

## 13. Audit and data requiring protection

Evidence must answer:

- Who acted and which administrative identity was used?
- Which operation, on which stable target?
- Which scope and tier permitted it?
- What business justification and approval backed it?
- Which policy and mapping versions applied?
- Which privilege values or attributes changed in a controlled way?
- Did the target succeed or remain indeterminate?
- Were the grant and sessions revoked?

```json
{
  "event_type": "pam.account_management.operation_completed",
  "person_reference": "person-example-lan",
  "admin_principal_reference": "principal-example-account-operator",
  "target_principal_reference": "principal-example-ordinary-user-418",
  "operation": "credential_reset",
  "scope_reference": "ordinary-users-unit-a",
  "request_reference": "request-example-307-v2",
  "approval_reference": "approval-example-55",
  "grant_reference": "grant-example-41",
  "policy_version": "account-management-example-v6",
  "result": "completed"
}
```

This is an illustrative schema. Do not log new passwords, recovery codes, tokens, or unnecessary personal verification details.

For membership changes, record appropriate references or deltas to reconstruct privileges. For secrets, record change events and credential identifiers without storing secret values in audits.

Authorize viewing and exporting. Someone permitted to reset an account does not inherently need permission to read all investigation records or sensitive history of that account.

### Alerts worth noting

- Account management operator acting on out-of-scope identities.
- Changing recovery then immediately signing in as that identity.
- Adding credentials to a sensitive workload.
- Editing membership creating higher-tier privileges.
- One human requesting and approving via two of their own accounts.
- Changing object labels or placement right before a reset.
- Grant revocation failure.
- Editing audits or disabling evidence logging during operations.

Signals require contextual investigation rather than automatically assuming every change is an attack.

## 14. Rollout roadmap for separating account management admins

### Step 1 — Inventory capabilities

List who can create, reset, unlock, disable, edit recovery, membership, owners, and workload credentials. Include indirect rights via tools, APIs, and sync rules.

Do not collect only accounts ending in `-admin`.

### Step 2 — Classify targets and control paths

Identify standard accounts, privileged identities, workloads, and authoritative sources for classification. Document how attribute changes can shift classification or expand scope.

### Step 3 — Design roles and delegation

Separate tasks by need, grant narrow scopes, and define target-side permissions. Avoid generic roles managing all accounts, all groups, and all recovery mechanisms.

### Step 4 — Establish usage paths

Lock down identities, devices, MFA, approvals, and JIT. Define transitions between routine work and sensitive work.

### Step 5 — Test both allow and deny

Verify legitimate tasks alongside prohibited paths. Especially test direct APIs, nested groups, target reclassification, and out-of-scope privileged accounts.

### Step 6 — Remove legacy rights and reconcile

Remove broad delegations and unneeded access paths after confirming new flows work. Reconcile effective permissions, caches, grants, and sessions; do not treat changing a role in one UI as complete.

### Step 7 — Review upon changes

A new group granted high permissions can make editing an old group more sensitive. Review when roles, pipelines, recovery, or mappings change, not solely on personnel schedules.

## 15. Verifiable lab exercise

Use a lab directory or identity service, synthetic data, and test accounts. Do not reset real user credentials for demonstration.

### Preparation

Create:

- `A`: daily identity.
- `A-admin`: ordinary-account management identity of the same person.
- `B`: standard account within scope.
- `C`: out-of-scope privileged account.
- `D`: independent approver.
- A workload with separate credentials and permissions.
- A delegated group and a simulated privileged group.

Document mappings between humans and identities, roles, source environments, and policies.

### Test cases

| Case | Action | Expected result |
|---|---|---|
| Daily account | `A` invokes reset task for `B` | Lacks management rights merely from sharing owner with `A-admin` |
| Valid task | `A-admin` unlocks `B` per workflow | Succeeds within scope, with audit |
| Operation separation | Unlock-only role attempts password reset | Denied at server or target |
| Sensitive target | `A-admin` attempts to reset `C` | Cannot use standard-account rights to affect privileged accounts |
| MFA/recovery | `A-admin` attempts adding authenticator to `C` | Blocked by scope and capability |
| Indirect group | Edit group potentially leading to privileged role | Escalation path detected and controlled |
| Privilege-granting attribute | Edit attribute used by rule to assign permissions | Not treated as harmless profile edit |
| Two-account self-approval | `A` requests, `A-admin` of same person approves | Does not count as two independent principals when policy requires |
| Direct API | Bypass menu and call endpoint | Permission boundary still enforced |
| Target changes | Change classification or scope after approval | Re-checked; stale out-of-scope decision rejected |
| Grant expiration | Wait for JIT expiry then run new task | Cannot continue under expired grant |
| Persistent change | Edit membership during lab grant | Reconciled separately post-grant; no assumed rollback |
| Delete/recreate | Recreate same username with new stable ID | Does not inherit old rights solely by matching name |
| Revocation | Suspend `A-admin` while session active | Verify session, grant, and target per design |
| Logs | Inspect reset and membership reports | Exposes no secrets; clear actor and target |

For denied cases, capture rationale and response at the enforcement point. For successful cases, verify exact capabilities changed and confirm out-of-scope capabilities remain absent.

## 16. Self-check questions

1. Why can an account management operator hold Tier 0 capabilities despite not belonging to a Tier 0 admin group?
2. Does separating two usernames for the same person automatically establish SoD?
3. Why is container- or OU-based scoping insufficient to protect all sensitive accounts?
4. Does grant expiration roll back modified membership?
5. Why must permissions to edit emails, owners, or sync attributes be governed?

### Reference answers

1. They may be able to reset credentials, add authenticators, edit groups, or control a highly privileged identity.
2. No. Independence must evaluate the real human principal and relationship to the request, not just account names.
3. Objects and permissions can change; membership, attributes, and control paths can affect things outside storage containers.
4. Not by default. Membership is a change with a separate lifecycle requiring verification and management.
5. Those attributes may participate in recovery, ownership, or automated provisioning, creating identity-control capabilities.

Separating account management admins succeeds when identity-management permissions are constrained to the right tasks, targets, and tiers, with no self-escalation paths via credentials, groups, recovery, or configuration. PAM must preserve those constraints from request through execution and revocation, with evidence linking the human operator, administrative identity, and affected object.
