# Tier 2 workstation identity — Identities in the Tier 2 workstation administration layer

## 1. Understand Tier 2 scope before granting permissions

In a common administrative tiering model:

- **Tier 0** includes components and permissions capable of controlling identity or the trust foundation.
- **Tier 1** includes server systems, platforms, and applications according to organization-defined scope.
- **Tier 2** includes user workstations and support/administration work on endpoints in that layer.

This is a conceptual model for designing trust boundaries. Not every organization or platform uses the same number of tiers or classification scheme. In this lesson, Tier 0 has higher impact on the trust foundation than Tier 2; a higher number does not mean higher privilege.

**Tier 2 workstation identity** must be viewed across multiple layers:

1. Device identity of the workstation.
2. Individual identity used for daily work.
3. Administrative identity used to support workstations.
4. Technical identity of endpoint management agents, services, or tools.
5. Local accounts on each machine.

Conflating these layers leads organizations to mistakenly assume “registered machine” equals “the person using the machine is administered”, or “workstation administrator” equals “permitted to administer servers and identities”.

In PAM, the goal is to let support staff perform the right work on assigned workstations while preventing credentials and permissions from crossing tier boundaries unintentionally.

## 2. Distinguishing identity types

### 2.1. Device identity

A device identity represents an endpoint in a management system or identity infrastructure. Depending on architecture, it may be bound to a machine object, key, certificate, or device enrollment mechanism.

This identity can help establish:

- Which device is connecting.
- Whether it falls within management scope.
- Whether device keys or evidence are valid.
- Device state and classification from an authoritative source.

It does not by itself confirm who the active operator is or what permissions that person holds.

A hostname or self-declared header is not sufficient evidence of device identity.

### 2.2. Daily user identity

Users use this identity to read email, use applications, and perform business tasks.

Daily accounts should not hold broad local administrator rights or infrastructure administration rights by default simply because the owner also performs technical work.

One person may be assigned multiple responsibilities, but usage and corresponding permissions must be separated. Daily identities hold sessions on workstations exposed to content from many sources, so attaching high privileges increases the consequences if the machine is compromised.

### 2.3. Tier 2 administrative identity

This is the identity used for workstation support tasks within a specific scope.

For example:

- Viewing status of assigned endpoints.
- Deploying an approved software package.
- Running packaged remediation tasks.
- Managing selected workstation configurations.
- Retrieving a machine's local credentials through a PAM workflow.
- Performing certain recovery operations for standard users under delegation.

Tier 2 administrative rights do not automatically include rights on servers, CAs, IdPs, PAM, or Tier 0/Tier 1 administrative accounts.

### 2.4. Endpoint management agent or service identity

An agent may run with high privileges on workstations for patching, inventory, or support. The agent's identity differs from the support operator.

It is necessary to determine:

- How the agent authenticates to the control service.
- Which types of tasks the control service is permitted to send.
- Who can create, approve, or modify tasks.
- Each operator's device scope.
- How agent credentials and tokens are constrained.

If a platform can execute code on every PAW and sensitive system, that platform carries greater control capability than an ordinary endpoint support tool. It must be classified by actual capability.

### 2.5. Local administrator account

Local accounts exist on individual machines and are not synonymous with support accounts in the directory.

If multiple machines share the same local administrator password, exposing one secret can impact many endpoints. Per-device credential management, retrieval permissions, and proper lifecycles are needed.

| Identity type | Represents | Does not prove by itself |
|---|---|---|
| Device | Endpoint enrolled via mechanism | User has administrative rights |
| Standard user | Individual performing daily work | Workstation or server administrative rights |
| Tier 2 administrator | Person performing assigned support work | Administrative rights on other tiers |
| Agent or workload | Technical component | Arbitrary authority of task sender |
| Local account | Principal on one machine | Actual individual identity if shared |

## 3. Critical boundary: Tier 2 is not the place to use higher-privilege identities

### 3.1. Why does cross-tier login introduce risk?

User workstations are exposed to browsers, documents, applications, and peripheral devices. When an administrative account with higher scope logs onto that endpoint, depending on sign-in mechanisms, the machine may gain exposure to credentials, tokens, sessions, or identity usage capabilities.

Even when a password cannot be extracted, a party controlling the endpoint may attempt to hijack the session or abuse remaining authentication capabilities.

Therefore, identity or server administration accounts should not be used for routine support tasks on workstations.

### 3.2. Separating identities by duty

One person may have illustrative identities:

~~~text
lan.work          → daily work
lan.support.t2    → workstation support within scope
lan.ops.t1        → assigned server administration
lan.identity.t0   → assigned identity administration work
~~~

Account names only assist recognition. Real boundaries require:

- Effective authorization.
- Restrictions on where sign-in or usage is allowed.
- Control over administrative paths.
- Credential and session management.
- Defined source environments.
- Monitoring and revocation.

Renaming an account with a `t2` suffix does not automatically reduce its permissions.

### 3.3. No automatic inheritance across tiers

A more sensitive tier administration account should not automatically be usable on all lower tiers merely because it holds strong rights.

When the same person needs to support a workstation, they use the identity and support path suited to that task. This avoids introducing high-scope identities into environments that could be compromised.

Conversely, a Tier 2 account must not be elevated to Tier 1 or Tier 0 simply because its owner holds other organizational responsibilities.

### 3.4. Administrative workstations are not automatically Tier 2

A PAW is a workstation in form, yet it may be used to administer the identity platform or critical systems.

If the Tier 2 team has permission to control a PAW holding a Tier 0 session, they may gain an impact path to higher privileges. Therefore, classification must follow function and control relationships, not device form factor alone.

Endpoint management tools, device groups, and support permissions must exclude or specially handle sensitive administrative machines according to the organization's model.

## 4. Designing permissions for Tier 2 support identities

### 4.1. Start from concrete tasks

Not every support task requires full local administrator.

For example:

| Need | Potentially suitable permission expression |
|---|---|
| View machine health | Read permitted status information |
| Install standard application | Run managed package deployment task |
| Fix an endpoint service | Parameterized and resource-constrained action |
| Assist user session | Control or observe via appropriate workflow |
| View local admin password | Scoped checkout for exact device, time-limited with evidence |
| Recover standard account | Delegated action, excluding privileged identities |

Actions must be enforced on the backend or target system. A reminder to “only use admin rights to fix errors” creates no technical boundary.

### 4.2. Restrict by device set

Permissions must bind to assigned endpoint sets, such as by organizational unit, location, or function.

The exact relationship must be preserved:

~~~text
Identity A is allowed to run action X on device set R
~~~

Do not merge actions and devices separately from multiple grants and create broader cross-combinations.

If scope relies on groups or labels, control who can modify membership or labels. Support staff must not be able to place a sensitive PAW into the endpoint group they manage.

### 4.3. JIT for higher needed privileges

When broad local administrative rights are needed, they can be granted via JIT if supported by the platform:

1. Support operator creates a request for a specific device and task.
2. Authorized approver approves if required.
3. PAM verifies authentication, source device, and window.
4. Permissions or credentials are provided with limits.
5. Activity is recorded.
6. Permissions, sessions, and credentials are processed upon completion.

“Eligible to request” must be distinguished from “currently holding permissions”. Belonging to a support group does not mean requiring standing privileges across all endpoints.

### 4.4. Restrict self-expansion capabilities

The following capabilities require separate scrutiny:

- Adding oneself to administrative groups.
- Changing device scope.
- Modifying authorization policies.
- Deploying arbitrary scripts to all endpoints.
- Reading credentials across all machines.
- Altering PAW management sources or configurations.
- Disabling logging or endpoint protection.

They can break the boundary of all remaining support actions.

## 5. Delegating user identity recovery

### 5.1. Password reset is a high-impact permission

Support teams often need to handle user accounts. However, permissions to reset passwords or re-enroll MFA can lead to control over that identity.

Constraints are needed on:

- Account types handled.
- User set in scope.
- Permitted actions.
- Requester verification procedures.
- Accounts and roles that must be excluded.
- Approval or independence requirements when needed.

Do not protect only a group named `administrator`. Sensitive identities may hold privileges through nested groups, cloud roles, delegations, or other systems.

### 5.2. Do not let Tier 2 support manage authenticators of higher-tier identities

If a Tier 2 support account can change MFA factors or reset the password of a core trust platform administrator, it can become a cross-tier path.

Effective permissions and recovery flows must be evaluated, not merely roles on the main UI.

For example, excluding Tier 0 accounts in a reset form is insufficient if the same support account can call another API to perform that operation.

### 5.3. Daily identities can also be sensitive

An account without an `admin` suffix can still:

- Own an application.
- Manage a pipeline.
- Hold deployment tokens.
- Hold rights granted to a workload.
- Access critical data.

Therefore, classification must rely on actual permissions and control relationships. A “standard user” label does not replace checking capabilities that lead to privilege.

## 6. Managing device identities and local accounts

### 6.1. Enrollment and authoritative sources

Device identities must be created through a governed enrollment process. You must know:

- Who can bring devices under management.
- Who can assign classifications or groups.
- How device keys, certificates, or secrets are issued.
- Which owner and lifecycle state a device is bound to.
- Conditions required to receive Tier 2 support policies.

Do not use user-entered hostnames as the sole basis. A device bearing the same name as a managed machine does not automatically possess the same identity.

### 6.2. Device identity is not administrative entitlement

Proving a machine belongs to the organization may be an access condition. It does not by itself grant the user rights to administer other machines or call privileged APIs.

A decision must still combine:

~~~text
User or workload identity
    + device identity and state when required
    + action
    + resource
    + conditions and time
~~~

A managed device whose user lacks sufficient permissions must still be denied.

### 6.3. Per-device local administrative credentials

If local administrative accounts are required, secrets should be managed separately per endpoint with controlled retrieval.

It is necessary to define:

- Who can retrieve credentials for which machine.
- What approvals or justifications are mandatory.
- Whether credentials are used via PAM or disclosed.
- When rotation or revocation is required.
- How vault and target states are updated.
- How abnormal bulk credential retrieval is detected.

A permission to view local passwords across the entire organization has a vastly larger scope than supporting a single device.

### 6.4. Rotating passwords does not automatically close all sessions

If a credential was used to open a session, changing the password may not terminate that session. Target system session and token lifecycles must be checked.

Upon task completion or incident, related layers must be verified rather than relying only on a “rotated” status in the vault.

### 6.5. Reimaging, replacing, and decommissioning devices

When rebuilding or replacing a machine, legacy identities must be handled per procedure:

- Disable or remove unused credentials.
- Issue appropriate identities for the new device.
- Avoid cloning the same private key or device secret across deployment images.
- Update inventory, owner, and management scope.
- Protect or dispose of data per lifecycle.
- Retain necessary evidence prior to deletion.

A new machine with the same hostname should not silently be treated as the exact old device based solely on the name string.

## 7. Support paths through PAM

### 7.1. Administrative source must be accepted

Tier 2 accounts should be used from a source environment compliant with support policy, such as a PAW or managed administrative environment.

Do not conclude every Tier 2 workstation is trustworthy enough to hold administrative credentials for the entire endpoint fleet.

The source environment's protection level must match the permissions exercised. The management path of that source environment itself also needs review.

### 7.2. Reference flow

~~~mermaid
flowchart TD
    A[Support operator uses separate Tier 2 identity] --> B[Authenticate and verify source environment]
    B --> C[Select endpoint and support action]
    C --> D[Resolve identity, classification, and resource scope]
    D --> E{Within Tier 2 scope and eligible?}
    E -- No --> F[Deny or route to appropriate authority]
    E -- Yes --> G[Verify approval and window]
    G --> H[Grant bounded task, session, or credential]
    H --> I[Record activity and outcome]
    I --> J[End, revoke, and verify]
~~~

### 7.3. Do not introduce higher-tier identities onto endpoints to fix errors

When encountering an out-of-scope task, the support operator must escalate or raise an appropriate request. Do not log in with a Tier 0 or Tier 1 account on a user machine merely to bypass a permission error.

If the support tool offers credential brokering or exposure reduction, actual behavior must still be verified. Do not infer that all forms of remote support leave zero tokens or identity usage capabilities on the target.

### 7.4. Constraining tasks and data paths

Support sessions may require controls over clipboard, file transfer, drive redirection, or credential forwarding. These conditions must fit the task and enforcement capability.

If only a predefined task needs to run, a full desktop or unrestricted shell is not necessarily required.

Conversely, if a full-privilege session was granted, describe that privilege level accurately. Logging does not by itself turn a session into JEA.

## 8. Illustrative policy configuration

The model below expresses intent only, not syntax of a specific platform:

~~~yaml
tier2_support_policy:
  subject_class: "tier2-support-identity"

  source:
    approved_support_environment_required: true
    trusted_recent_device_state_required: true
    suitable_mfa_required: true

  targets:
    classification: "managed-user-workstations"
    assigned_scope_required: true
    privileged_admin_workstations_excluded: true

  capabilities:
    prefer_scoped_support_actions: true
    broad_local_admin_requires_separate_activation: true
    higher_tier_administration_allowed: false

  identity_recovery:
    delegated_standard_users_only: true
    privileged_identities_excluded: true
    verification_process_required: true

  local_credentials:
    unique_per_device_management: true
    scoped_checkout_required: true
    disclosed_secret_lifecycle_managed: true

  lifecycle:
    approved_window_if_required: true
    enforce_expiry: true
    verify_revocation: true

  governance:
    protect_scope_and_classification_changes: true
    record_operator_and_target_identity: true
~~~

Constraints such as `privileged_identities_excluded` must be enforced on effective permissions and every related path. A UI filter alone is insufficient.

Pseudocode:

~~~text
authorize_tier2_support(connection, request):
    operator = get_authenticated_operator(connection)
    require(operator.identity_class == TIER2_SUPPORT)
    require(operator.is_active)

    source = get_trusted_source_context(connection)
    require(source.is_approved_for_tier2_support)
    require(source.meets_required_current_state)

    target = resolve_managed_target(request.target_id)
    require(target.is_in_assigned_tier2_scope(operator))
    require(not target.is_protected_administrative_endpoint)

    action = resolve_known_support_action(request.action)
    require(operator.has_matching_action_resource_grant(action, target))
    require(action.parameters_are_within_allowed_scope)

    require(required_approval_is_current)
    require(access_window_is_open)
    require(authentication_assurance_is_sufficient)

    issue_bounded_support_operation(operator, action, target)
~~~

The snippet illustrates logic and does not include every implementation requirement. Classifications and permissions must originate from authoritative sources; clients must not self-assert a `tier2` flag to receive authorization.

## 9. Commonly overlooked cross-tier paths

### 9.1. Nested groups and permissions outside the primary directory

A Tier 2 account may indirectly belong to a broad group or hold a role in another platform.

Effective permissions must be checked, including:

- Direct and indirect membership.
- Application or cloud roles.
- Reset, MFA replacement, or credential issuance permissions.
- Automation modification permissions.
- Device management and deployment task permissions.
- Resource label or classification modification permissions.

A report checking only familiar group names can miss critical control relationships.

### 9.2. Endpoint management platform covering PAWs

If a support operator can push scripts to an identity administrator's PAW, that permission can impact Tier 0.

Appropriate separation of scope, roles, management sources, or controls is needed. Merely placing PAWs in a differently named group is insufficient if Tier 2 personnel can still alter that group's membership.

### 9.3. User accounts holding privileged sessions on regular machines

Account separation provides incomplete value if higher-tier identities are still used on regular machines.

Check where credentials, tokens, and sessions actually appear. Sign-in behavior must match the designed tiering.

### 9.4. Diagnostic and remote control tools

Permissions to collect data, control screens, or run tasks can create significant impact. Classification must reflect actual capabilities, not just a “read-only support” name.

For example, screen-viewing permissions may expose sensitive data; running arbitrary diagnostic tools may be broader than reading state.

### 9.5. Credentials reused across multiple machines

A shared credential creates a trust relationship across endpoints. When one machine is impacted, the blast radius can spread to others.

Per-machine secret management, constrained tasks, and usage-path controls reduce risk, yet account permissions and actual access paths still need verification.

## 10. Evidence and lifecycle of Tier 2 identities

### 10.1. Recording the right principals

A support session must link:

~~~text
Assigned support person
    → authenticated Tier 2 identity
    → source environment
    → request and approval
    → endpoint and device identity
    → target action or session
    → technical account if applicable
    → outcome and revocation
~~~

If a shared local account is used for a machine, it is necessary to know which individual retrieved and used it. Do not log as if the target system directly authenticated the individual identity when it actually saw only the technical account.

### 10.2. Events to observe

Examples:

- Tier 0/Tier 1 identities appearing on Tier 2 endpoints outside policy.
- Tier 2 support identities attempting to use permissions on cross-tier resources.
- Retrieving local credentials for multiple machines outside expected work.
- Changes to device groups or support scope.
- Resetting or changing MFA for a protected identity.
- Deploying tasks to sensitive PAWs.
- JIT permissions not fully revoked.
- Sign-ins using an unassigned identity.

Do not log passwords, tokens, or private keys. Evidence must be sufficient for reconciliation without creating another secret store.

### 10.3. Role changes and offboarding

When a support operator changes teams or leaves:

- Revoke eligibility and grants that are no longer appropriate.
- Process pending approvals or requests.
- Terminate sessions and tokens per policy.
- Review disclosed credentials.
- Revoke permissions in related platforms.
- Update accountable owners and delegations.

Locking an account in the directory does not automatically guarantee all sessions or credentials on targets have expired.

### 10.4. Periodic reviews

Reviews should check actual permissions and usage patterns:

- Who still needs to support which machine sets?
- Which permissions can be narrowed to actions?
- Are temporary broad permissions still active past their need?
- Are any endpoints misclassified?
- Do any management tools create paths to higher tiers?
- Are there sessions of higher-tier identities on regular machines?

Do not merely confirm that a list of accounts still exists.

## 11. Handling compromise of a Tier 2 identity or endpoint

### 11.1. Determining the impact scope

A Tier 2 incident should not be dismissed lightly simply because of the tier name. Workstations can hold important data, tokens, and application sessions.

It is necessary to determine:

- Which user and support identities appeared.
- Which credentials or tokens may have been used.
- Whether local accounts were shared.
- Which endpoints were administered.
- Whether permissions existed on other platforms.
- Whether there are signs of higher-tier identity usage on the machine.
- Whether groups, policies, or endpoint management tasks were altered.

### 11.2. Containment and revocation

Per response procedures, it may be necessary to isolate endpoints, block identities, revoke sessions or permissions, handle credentials, and preserve evidence.

If higher-tier credentials are suspected to have appeared on the machine, investigation scope must expand accordingly. Do not simply change local passwords and conclude tier boundaries were unaffected.

### 11.3. Recovering from a trusted environment

Identity and permission remediation should be coordinated from a sufficiently trusted environment.

Rebuilding the machine, re-issuing device identity, and verifying baseline may be necessary. If the management or deployment source was compromised, resolve that source before treating rebuilt devices as trustworthy.

After recovery, verify support paths, effective permissions, and remaining sessions.

## 12. Scenario: helpdesk needs to fix a user machine

An employee encounters an application error on a managed laptop. The support operator has:

~~~text
Standard identity: minh.work
Support identity: minh.support.t2
Scope: endpoints of assigned business unit
Action: read status and deploy standard remediation package
~~~

Workflow:

1. Support operator uses an approved source environment.
2. Signs in with `minh.support.t2` and appropriate authentication.
3. Selects the endpoint by inventory identifier, not solely by the name provided by the caller.
4. PAM verifies device scope, action, and conditions.
5. Remediation task executes via managed mechanism.
6. Initiating identity and executing identity are linked.
7. Outcome is recorded and temporary permissions terminate.

If local administrator is needed, the support operator raises an additional request per policy. If the endpoint is actually a misclassified identity-administration PAW, the Tier 2 flow must block and route to the appropriate path.

The support operator does not use a Tier 0 administration account to bypass the error. Nor may they reset a Tier 0 administrator's MFA under the guise of “user recovery”.

This scenario illustrates that the boundary lies in actual permissions and objects, not merely in using differently named accounts.

## 13. Pre-deployment verification

Testing must cover identity, scope, access paths, and lifecycle.

| Test case | Required outcome |
|---|---|
| Standard account requests support action | Does not inherently possess Tier 2 identity permissions |
| Valid device but user lacks permission | Denied |
| Client self-declares name or device tier | Cannot replace authoritative classification sources |
| Tier 2 identity selects out-of-scope endpoint | Blocked |
| Holds action on machine A and another action on machine B | Does not generate arbitrary new permission combinations |
| Tier 2 identity requests server or IdP administration | Not granted outside authority |
| Higher-tier identity attempts login on Tier 2 endpoint | Blocked or detected per designed policy |
| Sensitive PAW appears in standard machine group | Detected and does not silently open support access |
| Support operator edits membership to expand scope | Cannot self-grant out-of-process access |
| Reset or replace MFA of protected identity | Blocked across UI and related paths |
| Retrieve local password of unassigned machine | Denied |
| JIT expires while session remains open | Permissions and session handled per published mechanism |
| Rotate local password after use | Verify both new credential and related old sessions |
| Reimage or replace device | Does not retain unintended legacy identity, keys, or rights |
| Personnel changes duties | Effective permissions and related platforms are updated |
| Suspected endpoint compromise | Can contain, revoke, and preserve evidence |
| Inspect logs | Links person, device, request, and target; exposes no secrets |

Managing Tier 2 identities enables support teams to work on workstations without pulling higher administrative privileges into the same environment. That boundary must be expressed through effective permissions, identity usage locations, device scope, PAM controls, and verifiable revocation procedures.
