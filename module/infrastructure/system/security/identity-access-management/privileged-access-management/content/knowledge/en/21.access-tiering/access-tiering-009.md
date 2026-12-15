# Do not use high-tier identities in lower tiers

## 1. The principle to protect

In an administrative tiering model, an identity with permissions to control sensitive systems should not be used in an environment with a lower trust level.

The reason is not merely that an administrator might make a mistake. When a privileged identity is used on an endpoint, depending on authentication mechanisms, that endpoint or intermediate component may be exposed to credentials, tokens, sessions, or the capability to use that identity.

If that environment is compromised, the impact can extend far beyond the resource the administrator was fixing.

For example:

- An identity administration account is used to log onto an ordinary application server.
- A server administration account is used to fix an issue on a user's laptop.
- Credentials of a PAM-controlling account are embedded in a script running on a support machine.
- A high-privilege cloud session is opened inside a browser used for daily work.

In PAM, the goal of this principle is maintaining boundaries between administrative zones: granting the right identity, right permissions, and right access path for each task, rather than carrying one high-privilege identity across the entire system.

This lesson uses a familiar illustrative model:

| Tier | Illustrative scope |
|---|---|
| Tier 0 | Identities and components capable of controlling the trust foundation |
| Tier 1 | Servers, platforms, and applications per organizational classification |
| Tier 2 | User workstations and endpoint support work |

In this model, Tier 0 is more sensitive than Tier 2; a higher number does not mean higher privilege. Organizations may use different models or multiple independent zones. Rely on defined trust boundaries rather than applying numeric comparisons mechanically.

## 2. Why using high-privilege identities in lower environments is dangerous

### 2.1. Identity scope exceeds the task

Suppose an operator needs to restart a service on an application server. If they use an account with permissions to modify the identity system, the account's capabilities far exceed the work.

An incident on that server can turn into an incident involving an organization-wide identity. The administrator intending a minor task cannot constrain what an abused account can do.

Least privilege must apply to the **chosen identity**, not merely the user's intent.

### 2.2. Passwords are not the only thing worth protecting

Objects that can be exposed or abused include:

| Object | Risk to evaluate |
|---|---|
| Reusable password or secret | May be usable on other resources within the account's scope |
| Private key or key-usage right | May assist unauthorized authentication per mechanism capability |
| Ticket or token | May allow calling services without re-entering passwords |
| Session cookie | May sustain an active application session |
| Open administrative session | May be hijacked or used to execute actions |
| Checked-out credential | May persist outside PAM's control path |
| Configuration files, history, and logs | May retain secrets or details aiding privilege use |

Specific exposure depends on protocol and configuration. One should not claim every logon type sends the same kind of secret to the target. Yet neither should one conclude that not sending a password means zero session or token risk.

### 2.3. MFA does not solve all post-login risks

MFA protects the authentication step per chosen mechanism. Once a session is created, a compromised endpoint may attempt to influence the session or the user's actions.

A hardware-protected key may be hard to extract, yet the controlling environment can still be abused to request key usage or execute actions through the session.

Therefore, “the account has MFA” is insufficient reason to allow using that account on arbitrary endpoints.

### 2.4. Exposure can persist after the user leaves

Signing out does not guarantee all tokens, caches, or created permissions disappear. Some objects have independent lifecycles and require corresponding revocation mechanisms.

If a high-privilege identity was used in an inappropriate environment, merely closing the connection window provides insufficient grounds to conclude the risk has ended.

## 3. Tiers are control relationships, not just asset types

### 3.1. Classifying by impact capability

A system may not bear the name “identity” and still control a Tier 0 component.

For example:

- A platform capable of modifying virtual machines running identity services.
- A backup system capable of restoring or replacing trusted components.
- A deployment platform capable of pushing code to identity-administration PAWs.
- A management tool capable of modifying PAM policies or credentials.
- A key-management or certificate-issuance system capable of creating trusted identities.

These relationships must be evaluated during tiering. Do not treat a machine as Tier 1 merely because it is an ordinary server if permissions on it can control the Tier 0 platform.

### 3.2. A PAW is not automatically Tier 2

A PAW is a workstation in form, yet its trust level depends on the administrative work it serves and who can control it.

If a Tier 2 support account can control a PAW used for Tier 0, the boundary already has a cross-tier path.

Also examine:

- Who holds local administrative permissions.
- The device management platform.
- Remote control permissions.
- Software and script repositories.
- Configuration sources.
- Update and recovery mechanisms.

### 3.3. Do not equate network connectivity with privileged login

Tiering principles do not mean banning every packet or data flow across tiers.

DNS, time, log collection, or other services may have necessary flows. Permissions and data of each flow must be evaluated, especially capabilities to issue commands, alter configuration, or use credentials.

What this lesson seeks to prevent is bringing identities and administrative capabilities across trust boundaries outside policy—not applying a slogan in place of system design.

## 4. Separating identities by duty and usage location

### 4.1. One person can hold multiple administrative identities

Example:

~~~text
ha.work             → daily work
ha.support.t2       → workstation support within scope
ha.server.t1        → assigned server administration
ha.identity.t0      → assigned identity-platform administration
~~~

Names are illustrative only. Real boundaries require:

- Distinct grants and roles.
- Clear resource scopes.
- Usage-location restrictions.
- Appropriate authentication policies.
- Session and credential management.
- Approved administrative sources.
- Monitoring and revocation.

Simply appending suffixes to names while keeping permissions and usage identical does not create tiering.

### 4.2. Do not use high-tier identities for lower-tier work out of convenience

Someone authorized across multiple tiers still chooses the right identity for each task.

To fix a laptop, use the assigned Tier 2 support path and identity. To fix an application server, use the corresponding Tier 1 identity and path.

Do not use a Tier 0 identity for all tasks simply because that account is “guaranteed to have enough permissions”.

### 4.3. The same principal with different roles requires careful evaluation

In some architectures, one principal holds multiple roles or eligible privileges. Selecting a lower-privilege role for one session does not automatically resolve all risks for a principal capable of receiving higher privileges.

Evaluate:

- Which other permissions or eligibility the principal holds.
- What scope issued tokens carry.
- Whether additional privileges can be activated from the same session.
- Which factors and recovery paths control the principal.
- Where compromised credentials can be reused.
- Whether constraints enforce independently.

In models requiring tier-separated identities, a role label in the UI is not automatically equivalent to isolated identities.

### 4.4. Protecting factors and recovery paths

Do not reuse passwords across identities in different tiers. If a secret is exposed in a lower tier, it must not unlock higher-tier accounts.

For hardware authenticators capable of holding multiple credentials, evaluate usage, verification policies, and shared risks; do not automatically conclude one physical device always breaks or always satisfies tiering.

Password reset, MFA replacement, or recovery paths of higher-tier accounts must also be protected. If lower-tier administrators can take over higher-tier accounts via support flows, separating accounts in the primary sign-in flow is insufficient.

## 5. Identifying source, identity, target, and action together

An access decision should evaluate all of:

~~~text
Source environment
    + identity used
    + action
    + target resource
    + access method
    + conditions and time
~~~

Checking only the identity or only the device is insufficient.

### 5.1. Illustrative matrix

| Source | Identity | Target and task | Decision direction |
|---|---|---|---|
| Approved PAW for identity administration | Tier 0 | In-scope identity system | May permit when all conditions are met |
| Approved PAW for identity administration | Tier 0 | Fix ordinary application server | Use identity and route suited to task; do not carry Tier 0 identity over |
| Approved server administration environment | Tier 1 | Assigned server | May permit within scope |
| Daily work laptop | Tier 1 | Open server administration session | Not automatically permitted solely because account has rights |
| Approved support environment | Tier 2 | In-scope user workstation | May permit assigned support action |
| Support environment | Tier 2 | Reset factors of Tier 0 account | Deny outside authority |

“May permit” is not a default right. MFA, entitlement, approval, window, and other policy conditions remain required.

### 5.2. High-trust source does not make all identities and tasks suitable

A critical PAW should not become the place to execute all lower-trust tasks merely because the machine is well protected.

Content from lower-tier systems, tools, and retrieved data can still pose risks to the source environment. Constrain tasks, tools, and data flows to the PAW's purpose.

### 5.3. Missing classification must not be assumed safe

If a resource's zone or source controller is unknown, verify before granting sensitive privileges.

Do not fold new resources into a broad scope simply because they lack labels or their name resembles an approved machine.

## 6. Enforcing boundaries across multiple layers

### 6.1. Effective permissions

Remove grants that allow higher-tier accounts to be used broadly out of scope or allow lower-tier accounts to control higher-tier resources.

Inspect:

- Direct and nested groups.
- Roles in other platforms.
- Delegated permissions.
- Credential reset or issuance rights.
- Policy, script, and automation modification rights.
- Device scope or classification modification rights.

A sign-in policy can reduce exposure yet does not replace fixing incorrect permissions.

### 6.2. Restricting identity usage types

A system can have multiple ways to use an account:

- Interactive logon.
- Remote desktop.
- Network access.
- Running services.
- Scheduled tasks.
- APIs or administrative tools.
- PAM-brokered flows.

Blocking one type does not automatically block the rest. Map policies to mechanisms that the OS, applications, and identity platforms actually enforce.

Do not test only one interface and conclude the account is blocked on all paths.

### 6.3. Network and administrative sources

Restricting paths to privileged resources reduces the access surface. However, an IP address or network location does not by itself prove identity and endpoint state.

Combine approved administrative sources, authentication, permissions, and connection methods. Do not trust a self-declared client header claiming a device belongs to an allowed tier.

### 6.4. Target systems still need enforcement

If a portal denies access yet the account can still log in directly, the boundary does not cover that direct path.

Controls must align across IdP, PAM, gateway, OS, or target application. Know which point is responsible for blocking what.

### 6.5. Policy changes and existing sessions

When removing privileges or changing classifications, handle existing sessions and tokens. Do not assume updating a group immediately invalidates all old sessions.

Define revocation mechanisms, lifetimes, latency, and how results are verified at enforcement points.

## 7. Designing PAM so it does not bridge wrong tiers

### 7.1. Selecting the right target identity

When a user submits a request, PAM must provide actions or credentials suited to the target resource.

For example, restarting a Tier 1 service should use a constrained capability or technical account with sufficient permissions on that service. Do not use Tier 0 identity-administration credentials as a universal credential for every machine.

Do not push a high-privilege identity down to a target simply because PAM holds the secret and the user cannot see it. The target system is still exposed to a form of authentication or session whose scope requires evaluation.

### 7.2. Separating operator from technical account while keeping accountability

A session may consist of:

~~~text
Task-appropriate individual identity
    → request and approval
    → action- or role-based entitlement
    → target-appropriate technical account
    → actual session or task
~~~

Preserve this linkage to know who did what without forcing a single broadly privileged personal account across every tier.

If the target system only sees the technical account, do not log as if it directly authenticated the individual user.

### 7.3. Protecting gateways and credential-holding components

A gateway able to open sessions or use high-tier credentials is a sensitive component.

If a lower-tier administrative group can alter code, configuration, or read secrets of that gateway, they can affect high-tier administrative capabilities.

Separating gateways by tier can help, yet is insufficient if the same weak management platform still controls all gateways. Update sources, backups, automation, and configuration permissions must all be evaluated.

### 7.4. Shared portals do not erase task boundaries

One portal can serve multiple administrative zones. Verify roles, principals, requests, and credentials per task rather than assuming one login with a high-privilege identity covers all lower work.

Specific organization depends on architecture, yet the goal must hold: do not use high-privilege identities as general-purpose work accounts and do not push their credentials to out-of-scope targets.

### 7.5. Credential checkout must be restricted

If viewing or copying credentials is allowed, control over usage paths diminishes. Define where users may use that secret and on which resources.

Prefer brokered sessions or tasks where appropriate. If disclosure is unavoidable, manage duration, purpose, rotation or revocation, and usage evidence.

## 8. Automation must also obey boundaries

### 8.1. Do not use human administrative accounts in lower-tier scripts

A script running on a support machine should not hold an identity-platform administrator's credentials to invoke an operation.

Use a dedicated workload identity with:

- Specific actions.
- Specific resources.
- Credentials or tokens with an appropriate lifecycle.
- Issuance and usage conditions.
- Revocation capability.
- Evidence of the human or process that created the task.

Merely renaming an account to a service name does not make permissions safe.

### 8.2. Separating task invocation from task editing

Someone may be allowed to request a packaged recovery task without being allowed to edit that task's code.

If callers can modify scripts executing under a high-tier identity, restrictions on the request screen lose meaning.

Govern code sources, runners, parameters, and deployments commensurate with actual impact.

### 8.3. Verifying delegated flows

A highly privileged intermediary service should not do anything dictated by caller-supplied data. It must verify initiating identity, action, target, and conditions.

Cross-zone automation flows can be designed under control, yet are not a default exception for reusing high-privilege credentials.

## 9. Illustrative policy and logic

The configuration below expresses intent only, not syntax of a specific product:

~~~yaml
administrative_identity_boundary:
  model: "explicit-trust-zones"

  identities:
    separate_by_administrative_purpose: true
    high_tier_identity_is_not_general_support_identity: true
    shared_password_across_tiers_allowed: false

  access_decision:
    validate_source_identity_action_and_target: true
    use_authoritative_resource_classification: true
    unknown_required_classification: "deny-and-review"
    high_tier_identity_on_lower_trust_target: "deny"

  enforcement:
    cover_applicable_logon_and_api_paths: true
    direct_access_must_not_bypass_pam_policy: true
    protect_existing_session_revocation: true

  pam:
    target_credential_must_match_task_scope: true
    protect_gateways_that_handle_high_tier_access: true
    prevent_low_tier_operators_from_reconfiguring_high_tier_routes: true

  exceptions:
    require_authority_scope_and_expiry: true
    automatic_fallback_on_failure: false

  evidence:
    record_source_identity_target_and_method: true
    exclude_reusable_secrets: true
~~~

Pseudocode:

~~~text
authorize_administrative_access(connection, request):
    actor = authenticated_principal(connection)
    source = trusted_source_context(connection)
    target = resolve_authoritative_target(request.target_id)
    action = resolve_known_action(request.action)

    require(actor.is_active)
    require(source.is_approved_for_this_administrative_purpose)
    require(target.classification_is_known)

    relationship = evaluate_trust_boundary(
        actor.administrative_scope,
        source,
        target,
        request.access_method
    )

    if relationship.exposes_higher_tier_identity_to_lower_trust:
        deny("IDENTITY_BOUNDARY_VIOLATION")

    require(actor.has_matching_action_resource_entitlement)
    require(current_approval_if_needed)
    require(access_window_is_open)
    require(authentication_assurance_is_sufficient)

    target_identity = select_scoped_execution_identity(action, target)
    require(target_identity.matches_the_approved_task)

    return bounded_access_decision(actor, target_identity, action, target)
~~~

Logic must rely on governed relationships, not merely comparing two tier numbers sent by clients. Decisions must bind to actual operations and be re-evaluated when conditions change.

~~~mermaid
flowchart TD
    A[Administrative request] --> B[Identify source, identity, action, and target]
    B --> C[Query authoritative classification and trust relationship]
    C --> D{Exposes high-tier identity in lower zone?}
    D -- Yes --> E[Deny and route to task-appropriate identity or path]
    D -- No --> F[Check entitlement, approval, authentication, and time]
    F --> G{Eligible?}
    G -- No --> H[Deny and record reason]
    G -- Yes --> I[Grant bounded session or task]
    I --> J[Monitor, terminate, and verify revocation]
~~~

## 10. Exceptions and break-glass

### 10.1. Incidents do not automatically erase boundaries

An authentication failure, an under-privileged account, or time pressure does not automatically allow using the strongest account in a lower environment.

Prepared emergency routes are needed, specifying identity, resources, actions, methods, duration, and activation authority.

Prioritize keeping scope matched to the work, even when normal approval workflows are unavailable.

### 10.2. Risk-bearing exceptions must be named accurately

If a situation forces out-of-model exposure, explicitly record:

- Why safer routes cannot be used.
- Which identities and resources are involved.
- Risks and mitigations.
- Authorized approver.
- Time window.
- Closure plan and handling of credentials and sessions.
- Post-review and measures to prevent recurrence.

Do not treat a logged exception as proof the risk is gone. Corresponding closure steps must be carried out.

### 10.3. Do not fabricate history

Post-incident approvals or reviews must record exact timestamps and authority bases. Do not backdate records to appear as prior normal approval before use.

Repeated break-glass usage for predictable work signals operational paths need improvement, not justification to convert exceptions into standing privileges.

## 11. Detecting and handling cross-tier misuse

### 11.1. Evidence to link

Observability must capture:

- Identity and its administrative scope.
- Source device or environment.
- Target resource and classification version.
- Logon type or access method.
- Action and permissions used.
- Request, approval, and window.
- Technical account on target if applicable.
- Outcome, session, and revocation status.

Do not search only for account names ending in `t0`. An account without a special name can still hold trust-platform administrative rights.

### 11.2. Signals worth investigating

Examples:

- Tier 0 identity appearing on an out-of-scope server.
- Server administration account used on a user laptop.
- High-tier credentials checked out from an inappropriate source environment.
- A support tool holding rights to edit sensitive PAWs.
- A lower-tier script invoking tasks using broad administrative credentials.
- Multiple cross-tier sessions coexisting inside a non-compliant environment.
- Classification policies or PAM routes altered right before access.

A sign-in event does not by itself prove all secrets were exposed. It indicates evidence and actual exposure scope must be determined.

### 11.3. When exposure has occurred

Per response procedures, it may be necessary to:

1. Halt misuse and preserve evidence.
2. Shift coordination to a still-trusted environment.
3. Identify potentially affected credentials, tokens, and sessions.
4. Revoke related privileges or sessions per enforcement capability.
5. Replace or disable secrets when needed.
6. Inspect actions that occurred on other resources.
7. Remediate endpoints and root causes creating the cross-tier path.
8. Verify recovery prior to reuse.

Changing a password does not automatically guarantee old tokens or sessions have expired. Each related layer must be checked.

Do not immediately wipe machines by default if doing so destroys needed evidence; coordinate containment, investigation, and recovery per procedure.

## 12. Scenario: a server administrator supports a laptop

One person performs both server operations and endpoint support. They hold a Tier 1 administrative account and a Tier 2 support identity.

A user laptop encounters an application error. The support account lacks one remediation action, whereas the Tier 1 account holds broader permissions.

The inappropriate response is logging into the Tier 1 account on the laptop to bypass the error. The job's scope is Tier 2, yet the identity is introduced onto a machine capable of affecting many servers.

A better workflow:

1. Verify the exact laptop and support scope.
2. Use the Tier 2 identity from an approved environment.
3. Request the additional action or device-specific JIT local rights if needed.
4. Obtain an authorized decision per policy.
5. Execute via PAM path or managed task.
6. Record outcome and terminate privileges.
7. Keep the Tier 1 account within server administration environments and tasks.

If the laptop is an identity administrator's PAW, the resource must be reclassified or routed properly. Do not continue the Tier 2 flow merely because inventory currently reads “workstation”.

If the operator already used the Tier 1 account before detection, records must capture the actual event and assess exposure. Do not merely relabel the request and pretend the boundary was never crossed.

## 13. Rollout and verification

Before applying broad blocks, map identities, effective permissions, resources, and usage paths. Misused service accounts or automation may create dependencies requiring remediation.

A practical roadmap may include observing, fixing permissions and work paths, piloting on a representative scope, and then expanding. Suitable recovery paths must be prepared to avoid locking out legitimate administration.

| Test case | Required outcome |
|---|---|
| Tier 0 identity to out-of-scope application server | Blocked per policy |
| Tier 1 identity to user workstation | Not used as a support account |
| Person with multiple identities chooses wrong account | Blocked or guided to task-appropriate route |
| Unmanaged source self-declares as PAW | Not trusted as evidence |
| Resource lacks classification | Not automatically granted sensitive privileges |
| Sensitive PAW labeled as standard machine | Detected via control relationships and classification controls |
| Account holds rights via nested groups | Evaluated by effective permissions |
| Interactive path blocked while API or other task remains open | Related paths inspected and addressed |
| PAM selects overly strong credential for low task | Not executed outside designed scope |
| Lower-tier person edits high-tier gateway or runner | Blocked by administrative boundary |
| Script uses broad human administrative credential | Detected and migrated to appropriate workload identity |
| Role or classification changes while session is open | Session and permissions handled per published mechanism |
| Password or MFA reset of high-tier identity | Outside lower-tier support authority |
| Exception expires | No further access opened under old exception |
| Credential revocation post-exposure | Verify tokens, sessions, and related permissions alike |
| Logs inspected | Contain source, principal, target, and method; expose no secrets |
| Emergency path rehearsed | Usable and does not become a routine administrative path |

The principle of not using high-tier identities in lower tiers protects the identity's blast radius, not merely account naming order. Boundaries take effect when identity, source environment, resource, action, and execution path all match the duty, while every exposure or exception is managed until actual permissions are under control.
