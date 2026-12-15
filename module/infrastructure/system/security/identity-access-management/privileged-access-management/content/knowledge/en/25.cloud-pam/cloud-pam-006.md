# Cloud break-glass

An organization routes all cloud administrative access through federated sign-in and a PAM portal. Administrators use individual identities, strong authentication, and time-bound grants. This is the normal operational access path.

However, if the identity federation configuration is mismodified, the identity provider goes down, or the PAM portal itself cannot issue sessions, on-call staff may be unable to sign in to fix the issue. At that moment, the system needs a pre-designed and verified emergency access path.

Cloud break-glass is a mechanism allowing authorized personnel to recover cloud control in situations where normal access paths fail to meet the need. It is not a shared admin account to "get in quickly," nor is it a mechanism to bypass all controls during an incident.

This lesson explains how to incorporate break-glass into Cloud Privileged Access Management (PAM): defining activation criteria, building an adequately independent access path, bounding permissions, storing credentials, preserving evidence, and restoring controlled state after use. The material uses a provider-neutral model; policy examples are design descriptions, not directly runnable configurations.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish break-glass from JIT provisioning, routine admin accounts, and account recovery procedures.
- Identify dependencies that could render an emergency path unusable.
- Design recovery identities and permission scopes by cloud tier.
- Organize storage for credentials and authentication factors while keeping them activatable when primary systems fail.
- Operate an emergency session with accountability, time bounds, and evidence.
- Verify session revocation, appropriate credential rotation, and periodic risk-based drills.

## 2. What Problem Does Break-Glass Solve?

Normal administrative paths can depend on multiple components:

```text
Administrator
     |
     v
Identity provider / SSO
     |
     v
PAM, approval, or temporary access issuance
     |
     v
Cloud federation and authorization
     |
     v
Cloud control plane and resources
```

A failure in any critical component can block accountable personnel from executing recovery operations.

For example:

- A federation configuration change causes all administrative sign-ins to be denied.
- A policy or group mapping grants incorrect permissions.
- The PAM service or secrets vault is unreachable.
- A network outage prevents on-call staff from reaching the normal access portal.
- The identity provider is compromised and can no longer be trusted as an authentication source for recovery actions.
- A cloud account or management scope loses valid administrators.

Break-glass provides a prepared option for defined scenarios. It must have an entry point, custodians, activation conditions, action scope, and a closure procedure.

No break-glass path guarantees access when the provider's entire control plane is down. Distinguish an organizational access-path failure from a cloud service outage that the organization cannot resolve with another credential.

## 3. Distinguishing Easily Confused Mechanisms

| Mechanism | Purpose | Relationship to Break-Glass |
| --- | --- | --- |
| Routine JIT | Short-term access for governed work | May fail if the provisioning component is broken |
| JEA / Just Enough Administration | Constrains operations by task | Should apply to emergency paths where feasible |
| Operational account with standing privileges | Serves day-to-day work | Must not be renamed break-glass to legitimize broad access |
| Cloud emergency access identity | Recovers when normal paths fail or cannot be trusted | One component of a break-glass design |
| Account recovery | Regains control of identity, ownership, or authenticators | May require provider support and is not synonymous with a break-glass session |
| Data / service recovery | Restores applications to operation | Break-glass only supplies execution permissions where suitable |

A high-privilege account whose credentials nobody can locate is not a reliable recovery path. A thorough runbook that depends on the very SSO system that is down is not a usable plan for that scenario either.

## 4. Defining Activation Conditions

Activation conditions must bind to concrete recovery needs, not merely "the system is having an incident."

A policy might allow activation when:

1. Normal administrative access paths fail and emergency action is needed to recover.
2. Normal access paths are suspected compromised and a separate trust domain is required.
3. Authorized authority confirms the task cannot wait for normal processes due to defined operational impact.
4. Recovery scope and executor are recorded per incident response procedures.

The following situations should generally go through normal workflows:

- Forgetting to request access before a scheduled maintenance window.
- Wanting to skip approval for an urgent task when no access-path outage exists.
- Wanting to read production data outside an assignment.
- A deployment pipeline wanting emergency credentials instead of a workload identity.
- Needing to grant long-term admin access for a new hire.

Prepare a way to declare incidents when the primary ticketing or approval channel is unavailable. Temporary records can be created via a designated alternate channel and reconciled afterward. The alternate channel must verify requester and authorizer; an unauthenticated chat message must not serve as an access grant command.

## 5. Failure Models and Required Independence

Independence must be evaluated per failure scenario.

| Failing Component | Question for the Emergency Path |
| --- | --- |
| SSO / identity provider | Can authentication succeed without depending on the broken federation? |
| PAM / session service | Can credentials be retrieved and cloud accessed without this PAM? |
| Secrets vault | Do credentials have an appropriate alternate storage method, or do they live solely in that vault? |
| Corporate network | Are authorized connectivity paths, devices, and access info available? |
| Email or messaging system | Are recovery factors and authorizer verification still operational? |
| Cloud policy | Does the emergency principal hold effective rights for recovery actions? |
| Cloud control plane | Are needed APIs working; if not, what fallback applies? |
| Compromised admin account | Could an attacker disable or seize the emergency path as well? |

### 5.1. Independence Is Not Merely Having Another Username

Two identities with different usernames that share one IdP, one lost authenticator device, or one credential vault can fail together.

Commonly overlooked dependencies include:

- Runbooks readable only after SSO sign-in.
- Emergency account passwords stored in a vault accessible only via SSO.
- Recovery email hosted inside the very tenant where admin access was lost.
- MFA requiring a single device or single person.
- Emergency provisioning running inside the same scope blocked by policy.
- All credential custodians being in the same location or unavailable shift.
- Access devices needing a malfunctioning management service to boot or fetch configs.

Not everything must be independent of everything. Explicitly state which failures the design withstands and which dependencies remain.

### 5.2. Expressing as a Dependency Chain

One way to test a design is writing out the full chain:

```text
To fix federation:
  need to sign into cloud with emergency identity
    need credentials and authentication factor
      need to open storage medium
        need to sign into the failing SSO
```

This chain reveals a circular dependency. Change the storage method or authentication point so the recovery path actually satisfies the scenario.

If the issue is a cloud policy blocking the emergency principal too, adding another MFA method will not solve it. Analyzing the exact failure layer avoids preparing multiple credentials that lack actual recovery permissions.

## 6. Designing Cloud Emergency Identities

### 6.1. Governance Scope Must Be Clear

Clouds can have multiple tiers: organization, tenant, account, subscription, project, and resources. Naming and authorization mechanics vary by platform.

Determine which tier needs recovery. An identity fixing permissions at a project level does not automatically fix identity federation at the organization level. Conversely, using org-wide privileges to resolve a small project issue creates an oversized blast radius.

Recovery tiers can be designed as:

- Recovering sign-in and authorization paths at the global admin tier.
- Recovering operational rights inside a critical account or project.
- Recovering specific resources via narrow operations.
- Recovering identity ownership via a dedicated process if all sign-in points are lost.

Not every tier needs separate standing credentials. Decisions depend on failure scenarios, provisioning capabilities, and required recovery time.

### 6.2. Local Identities or Supported Emergency Mechanisms

An emergency path may use an identity authenticated directly by the cloud or another emergency mechanism supported by the platform. What must be proven is that it does not depend on the component being backed up.

Never assume a specific account type always bypasses federation, access conditions, or higher-level policies. Verify configurations and effective permissions on the platform in use.

The highest-ownership identity, root or equivalent, must be governed per the provider's specific capabilities and restrictions. Do not use it for every emergency task if a narrower recovery principal suffices.

### 6.3. Attributing Usage to Individuals

Prefer designs enabling attribution to the executing human. If an emergency identity safeguarded by multiple people must be used:

- Explicitly designate who checks out and who actively uses it.
- Record handover timestamps, purpose, and scope.
- Restrict concurrent use if that destroys accountability.
- Correlate sign-in sessions and cloud operations to the incident record.
- Reconcile activity after use.

A shared principal does not become an individual identity just by writing someone's name in a ticket description. It is a limitation that must be addressed via handover controls, logging, and appropriate session design.

### 6.4. Separate Human Paths from Workloads

Applications, agents, and pipelines must not run using human break-glass credentials.

Workloads need their own identities and recovery mechanisms. If a recovery workflow requires automation, define the principal, scope, trigger conditions, and auditing for that automation. Never drop emergency passwords into pipeline environment variables for convenience.

## 7. Limiting Permissions While Still Fixing Incidents

Least privilege on an emergency path must be understood relative to **anticipated recovery tasks**, not everything an administrator might ever wish to do.

For example, to recover federation, a permission set might need to:

- Read current identity federation configuration.
- Restore a verified configuration.
- Fix required group mappings or trusts.
- Re-grant operational permissions to designated principals.
- Read relevant audit logs to verify outcomes.

That task does not require rights to export customer data or delete application backups.

### 7.1. Narrow Recovery Path vs. Ultimate High-Privilege Path

A design may include a narrow functional recovery path for common failures and a higher-privilege path for situations unresolvable with narrow rights.

Both paths require distinct activation conditions and controls. Never let the high-privilege path become the default just because it is easy to operate.

If a principal can modify IAM to grant itself broader permissions, that remains a major escalation capability. Even when the initial policy lacks data-read rights, evaluate its ability to self-grant or delegate read rights.

### 7.2. JIT Has a Starting Point

A design claiming "all privileges are granted only during emergencies" must answer: which component grants permissions when the relevant IAM or PAM component is broken?

You may have to retain a standing recovery permission or a pre-staged activation capability. When doing so, protect it via permission scope, credential storage, authenticators, alerting, and drills.

Never describe a standing high-privilege account as "no standing privilege" merely because it is rarely used.

### 7.3. Emergency Policies Do Not Bypass All Boundaries

An emergency principal does not automatically bypass all denies, organization policies, resource locks, or access conditions. Actual capability depends on platform and constraint type.

Test the exact recovery operations required in the target configuration. A "sign-in succeeded" test does not prove the principal can fix a policy that locked out administrators.

If the organization uses mechanisms protecting critical recovery rights from modification, verify they do not block permitted recovery actions. Conversely, avoid overly wide exceptions that let a leaked credential bypass every control.

## 8. Storing Credentials and Authentication Factors

### 8.1. Strong Authentication Still Applies to Emergency Paths

An emergency is not a default excuse for password-only access.

Choose authentication factors matching what the cloud supports and the failure model to survive. Factors may need to be independent of corporate phones, IdP, or networks being backed up.

Designs must cover backup devices, custodians, storage locations, and replacement procedures if lost or broken. Never disable MFA across the board just to avoid lockouts in an unanalyzed scenario.

### 8.2. Controlled and Available Storage

You may use an appropriate independent vault, encrypted media, or tamper-evident sealed custody per organizational procedures. Any choice must answer:

- Who can open it, and where is opening evidence logged?
- Can it be opened when SSO, PAM, or the primary network is down?
- Are backup copies protected and inventoried?
- Are decryption materials stored apart from the encrypted data?
- Can unauthorized access or lost media be detected?
- Can on-call staff retrieve the right materials and factors within required timeframes?

Never copy credentials into wikis, tickets, or group chats for availability.

### 8.3. Dual Control Must Have Real Effect

Dual control requires two parties participating as designed to reduce the risk of unilateral privilege use. For example, one requester and one factor custodian may need to coordinate per supported mechanisms.

Two signatures on a post-incident form do not prove dual control occurred at time of use. Likewise, two pieces of information both retrievable by the same person create no real separation.

Do not invent ad-hoc schemes to split passwords or auth codes without evaluating usability and security. Balance control with the risk of not reaching the second person; if a special solo-emergency mode exists, predefine its conditions, authority, and post-review.

### 8.4. Avoid Creating Unnecessary Long-Lived Access Keys

If the task only needs an admin UI with strong authentication, do not create extra long-term API keys "just in case."

If CLI or API access is needed in a defined scenario, design authentication, scope, and credential lifecycle separately. Short-lived session credentials still require storage protection and revocation capability; never log tokens into transcripts, shell history, or automation logs.

## 9. Preparing Runbooks Usable When Primary Systems Fail

Runbooks must remain accessible during the very scenarios they resolve. Content should guide designated operators under control without turning documentation into a secret store.

A minimal runbook needs:

| Item | Question to Answer |
| --- | --- |
| Activation conditions | Where did the normal path fail or lose trust? |
| Authority | Who decides, who executes, who oversees? |
| Access target | Exact tenant, organization, account, or project? |
| Credential retrieval | Which procedure opens the custody medium? |
| Device and network | Which device, which connection, what pre-staging is needed? |
| Permission check | How are identity, scope, and recovery steps verified? |
| Expected actions | Which changes are allowed, and what sequence minimizes impact? |
| Evidence | Where are actions, session IDs, and outcomes recorded? |
| Closure | How are sessions revoked, credentials handled, and controls restored? |
| Failure branch | If sign-in fails or permissions lack, who and which process takes over? |

Cloud identifiers must be exact—avoid writing just "production." When an organization has multiple tenants or accounts with similar names, the runbook needs stable IDs and a way to confirm the target before changing anything.

Prepare provider support contacts and procedures if scenarios require them. Support-contact rights, ownership verification capability, and recovery details must also be maintained; do not assume any on-call engineer can immediately ask the provider to unlock access.

### 9.1. Access Devices

Devices used in emergency sessions must be sufficiently trustworthy and carry necessary tools. If installing a CLI or fetching configs requires a management system that is down, resolve that dependency upfront.

Never enter emergency credentials on a machine suspected of compromise just because it is already open. Have device plans suited to the scenario, especially when activation stems from a security incident.

### 9.2. Operational Channels

Console, CLI, API, or recovery tools each have distinct dependencies. A cloud-provided shell may depend on the very permissions or services that are broken, so do not assume it is always a fallback.

Pick channels matching the recovery operation and tested capabilities. Keep current principal, target account, and configuration context crystal clear to avoid executing the right command on the wrong environment.

## 10. Activation and Usage Workflow

A reference flow has six phases:

```text
Confirm situation
        |
        v
Authorize and assign executor
        |
        v
Retrieve emergency access means
        |
        v
Verify identity, target, and permissions
        |
        v
Execute bounded recovery changes
        |
        v
Verify, close session, and reconcile evidence
```

### 10.1. Confirm Incident and Access Need

Record which access path failed, which systems are affected, and why normal processes cannot satisfy the need.

You do not need full root cause before recovering, yet you must have a clear hypothesis and objective. For example: "restore admin sign-in trust on the designated tenant," rather than "give full access to the on-call team."

If IdP compromise is suspected, account for the fact that identities, email, or approvals through that IdP may be untrustworthy. Use the alternate verification channel designed for that scenario.

### 10.2. Assign Executor and Session Bounds

Designate the executor, overseer or approver per policy, and incident coordinator.

Record objective, cloud scope, start time, and re-evaluation checkpoint. An operational time limit does not expire a session automatically; know which technical mechanism actually bounds the credentials and session.

If extension is needed, record why and keep constraining scope. Never leave an emergency session open across multiple shifts with unclear accountability.

### 10.3. Retrieve Credentials

Follow checkout or custody-opening procedures. Record the handover without recording secret values.

If tamper seals look abnormal, devices are missing, or signs point to unauthorized credential access, switch to the suspected-compromise branch. Do not simply update the inventory and use them normally.

### 10.4. Verify Before High-Impact Actions

Before editing configurations:

- Confirm the signed-in principal.
- Confirm target tenant, account, subscription, or project.
- Confirm effective permissions for the planned action.
- Read current state and record necessary details.
- Identify how to revert or restore configuration if the operation fails.
- Check audit collection within verifiable bounds.

Never use a destructive action to test permissions. If you only need to confirm config-read capability, do not delete a real policy to prove the principal can administer IAM.

### 10.5. Make the Smallest Change Sufficient to Recover

Prefer targeted, explainable, verifiable changes. For instance, fixing one misconfigured trust is usually better than deleting all organization access conditions.

If a temporary grant must be created to continue repairs, constrain recipient principal, actions, and duration via supported platform mechanisms. Record the grant so it can be revoked afterward.

Never use an emergency session to tackle unrelated backlog tasks merely because "I already have access."

### 10.6. Confirm the Normal Path Works

Test the normal administrative path with an appropriate identity and run a meaningful operation within allowed scope.

Being able to sign in is insufficient if required admin permissions remain missing. Conversely, an old still-active session does not prove a fresh sign-in will succeed. Verify the exact behavior that was repaired.

Account for configuration or permission propagation delays where the platform exhibits them. Distinguish pending changes from failed changes so you do not needlessly keep broadening permissions.

## 11. Evidence and Monitoring for Emergency Sessions

The goal is linking:

```text
Authorized person
  → credential handover event
  → cloud session
  → specific API or change
  → recovery outcome
  → access closure and credential handling
```

Evidence categories can include:

| Group | Illustrative Content |
| --- | --- |
| Activation | Incident, reason, scope, authorizer |
| Handover | Who received, when, which medium per inventory ID |
| Authentication | Principal, timestamp, sign-in result, session ID if available |
| Execution | Actions, resources, effective principal, outcomes |
| Changes | Before and after state or protected config references |
| Closure | Closed sessions, revoked grants, handled credentials |
| Post-review | Runbook deviations, out-of-scope actions, follow-up remediation |

### 11.1. Alert Even on Successful Activity

Any use of an emergency identity should trigger attention per policy, including successful sign-ins and read-only queries.

Monitor additionally for:

- Password changes or registering new authentication factors.
- Creating additional API keys or credentials.
- Changing email, recovery info, or owners.
- Modifying roles, trusts, or policies of the emergency identity.
- Disabling auditing or changing log destinations.
- Creating new principals or granting persistent post-incident access.

If alerts only go to the very email system or tenant that is down, an appropriate alternate observation channel is needed. An alert generated that nobody receives fails operational objectives.

### 11.2. Cloud Audit Does Not Mean Every Activity Was Logged

Distinguish authentication events, control-plane changes, and data access. Know which event types are collected, at what scope, with what latency, and who can alter settings.

Never assume enabling one management audit type captures every data read or every action inside a VM.

Screen recordings or transcripts can assist, yet do not replace platform and target-resource audits. Those recordings may also contain secrets, so protect storage, read access, and retention.

### 11.3. Protect Audits Against High-Privilege Emergency Principals

If the emergency principal can alter audits, potential tampering must be assessed explicitly.

You can use a log destination with a separate administrative domain, retention locks, or external monitoring outside the scope being recovered. Check effective permissions on the archive, encryption keys, and top-level admin accounts; two separate destinations create no independence if the same principal controls both.

Never claim evidence cannot be lost solely because an immutability toggle was enabled. Verify limits of the real mechanism and potential event loss before reaching storage.

### 11.4. When Auditing Is Down

Runbooks must define behavior when audits are delayed, destinations fail, or logging cannot be verified.

You may require an observer, protected manual notes, or alternate recording in a permitted scenario. That does not mean all actions may proceed unconditionally.

If auditing itself must be repaired, define change scope, temporary evidence capture, and post-reconciliation. Never use an audit outage as an excuse to turn off unrelated controls.

## 12. Closing Sessions and Restoring Control

Closing break-glass is part of the recovery mission, not an optional chore after applications come back online.

### 12.1. Inventory What Was Created

During the session, the following may have arisen:

- Browser sessions and access tokens.
- CLI credentials or temporary tokens.
- Delegated sessions to other roles.
- Temporary grants or group memberships.
- New API keys or service principals.
- Connections to target resources.
- Still-running asynchronous jobs.
- Config files or credential caches on devices.
- Data exports or copies created for investigation.

Closing a browser tab does not prove any of these objects lost validity.

### 12.2. Revoke Using Real Platform Mechanisms

Use revocation capabilities supported by the platform for each session and credential type. Understand delays, scope, and cases where target tokens or sessions persist.

Changing a password does not automatically revoke all issued tokens, delegated sessions, or connections to target systems. Revoking an initial grant may also not immediately stop previously created sessions, depending on the mechanism.

Test critical behaviors within safe bounds: whether old sessions can still call APIs, whether old credentials remain valid, and whether temporary grants are truly removed.

### 12.3. Post-Use Credential Handling

Passwords or secrets exposed to an operator may require rotation per procedure. Temporary API keys must be deleted or revoked after the task if no longer needed.

Hardware authenticators do not automatically require replacement after every legitimate use. Inventory them, verify handover, and handle loss, suspected exposure, or custodian changes per policy.

For each credential type, the goal is restoring a trustworthy custody state—not applying an identical "rotate" action to everything.

After changes, verify the emergency path still works via appropriate checks and update custody records. Never close an incident with an old tamper-evident seal holding outdated credentials.

### 12.4. Inspect Residual Permissions and New Access Paths

Compare before and after across relevant roles, trusts, principals, keys, authenticators, policies, and audit configurations.

Look especially for changes creating persistence:

- Broad permissions granted to personal accounts.
- A new principal with no owner.
- Policy exceptions lacking expiration.
- Long-lived access keys created during troubleshooting and never revoked.
- A second federation or widened trust no longer needed.
- An audit modification reducing visibility.

A system whose availability was restored while leaving unmanaged admin rights behind has not completed the break-glass mission.

## 13. Illustrative Scenario: Losing Admin Access Due to Federation Config

An enterprise has multiple cloud accounts. Operations signs in through the corporate IdP and receives roles via PAM. A trust modification causes all new administrative sign-ins to be denied.

The prepared emergency path includes:

- A recovery identity independent of the modified federation.
- Authenticators and credentials stored via a tested mechanism.
- Permissions to restore trust configuration at the right tier.
- Runbooks accessible when the IdP is unavailable.
- Alerts on emergency identity usage sent through an appropriate channel.
- Change audits routed to the designated protected destination.

### 13.1. Activation

The coordinator confirms the failure occurred after the change, rather than a single user's password issue. The assigned operator retrieves access materials and logs the incident ID.

Before editing, they confirm the exact tenant and read current configuration. Comparison relies not on a random file passed in chat, but on a managed config source accessible under these conditions.

### 13.2. Recovery

The operator fixes the specific faulty trust section while keeping unrelated constraints intact.

If expected permissions prove insufficient, they follow the defined escalation branch, evaluate additional privilege needs, and record justification. They do not delete broad policies piecemeal just to test step by step.

Once configuration takes effect, a second person tests a fresh sign-in via the normal path and a representative administrative action.

### 13.3. Closure and Reconciliation

The on-call team closes the emergency session, handles credentials, removes temporary grants, and inspects audits.

Post-incident review determines how a trust change could take down the entire admin path, which pre-change checks were missing, and which tests to add—rather than merely marking the incident "resolved with backup account."

## 14. Cases Break-Glass Cannot Solve

| Situation | Limit to Understand |
| --- | --- |
| Cloud control plane cannot process needed APIs | Another credential will not bring the API back |
| All credentials and authenticators lost | May require account recovery workflow or provider support |
| Policy blocks even the emergency principal at a tier it cannot edit | Needs governance or recovery at the right tier |
| Account compromised along with all recovery paths | May lack a trustworthy internal root to self-recover |
| Application data corrupted while IAM still works | Needs data recovery; do not default to emergency privileges |
| Network outage blocks cloud from all prepared paths | Needs alternate connectivity or operations plan |
| Credentials valid yet target suspended by provider | Resolve root cause and process, not swap principals |

Recognizing limits avoids repeated login attempts, creating extra keys, or broadening privileges when the root cause lies outside access control.

Business continuity plans may require service failover, data restoration, or waiting on the provider. Those plans must be designed separately, not inferred from owning an emergency account.

## 15. Drills Based on Failure Scenarios

A drill must test a specific hypothesis. For example: "IdP is unavailable while the cloud control plane remains operational."

Do not merely ask on-call staff to open a login page and take a screenshot.

### 15.1. Layers to Verify

1. **People:** accountable staff recognize the scenario, reach custodians, and verify authority.
2. **Documentation:** runbooks and cloud identifiers are accurate and reachable under simulated outage conditions.
3. **Credentials:** custody media open properly without leaking secrets.
4. **Authentication:** sign-in succeeds via the fallback path without using the simulated failing dependency.
5. **Authorization:** a representative safe recovery action executes successfully.
6. **Evidence:** alerts are received, audits capture events, and actions correlate to the executor.
7. **Closure:** sessions and grants close, credentials are handled, and backup readiness is restored.

### 15.2. Reference Test Suite

| Scenario | What Must Be Proven |
| --- | --- |
| SSO unavailable | Emergency auth path does not fall back onto SSO |
| PAM cannot issue sessions | Access materials retrieved via prepared alternate path |
| Primary custodian absent | Backup custodian acts with proper authority |
| Primary authenticator lost | Backup option is stored and works properly |
| Wrong account or tenant selected | Detection step catches it before changes occur |
| Signed in yet lacks permission to fix | Permission escalation branch avoids arbitrary broadening |
| Audits delayed or alerts not received | Missing evidence detected and fallback branch applied |
| Old credentials used post-closure | Denied or bounded per verified revocation behavior |
| Leftover temporary grant or role | End-of-session inventory detects it |
| Runbook or recovery info outdated | Assigned owner and concrete fix tracked |

### 15.3. Drilling Without Causing a Real Outage

Use test environments, sample recovery resources, or safe verifiable changes. When production checks are required, scope and actions must be authorized with protections matched to impact.

Never disable all production SSO solely to prove an emergency account works. Combine failure simulation, independent dependency checks, and narrow testing on selected targets.

Schedule drills by risk, criticality, and system change rate. Re-test after changes affecting recovery paths such as IdP, PAM, cloud policies, authenticators, custodians, or storage locations.

Measure recovery time to understand real capability, yet never prioritize speed over verifying the right target and permissions. Fast access into the wrong tenant is not a good result.

## 16. Common Mistakes

### 16.1. All Credentials Sit in the Same SSO-Dependent Vault

A vault may be very secure in normal operations yet provide zero independence during an SSO outage if every way to unlock it goes through SSO.

Fix this by analyzing dependencies and preparing custody suited to the scenario, rather than copying secrets haphazardly.

### 16.2. Testing Only Sign-In

An account that can sign in yet lacks permissions to modify organization-level configuration still fails the mission.

Test representative recovery actions, effective permissions, and administrative boundaries.

### 16.3. Emergency Accounts Used Daily

Routine use spreads credentials across devices and masks anomalies. It also makes revocation or rotation hard because daily work now depends on that account.

Provide adequate normal operational paths and return emergency accounts to their intended purpose.

### 16.4. Disabling MFA or Audits to Simplify

This approach creates a standing high-privilege attack path.

Solve MFA and audit dependencies according to the failure model. When genuine exceptions are needed, design concrete scope and alternate evidence rather than dropping controls across the board.

### 16.5. Rotating Password and Assuming Revocation Is Done

Sessions, tokens, keys, and newly granted permissions have separate lifecycles. Inventory and handle each type instead of changing just one secret.

### 16.6. Sending Alerts to the Broken System

An emergency account with alerts that have no reachable delivery channel in the failure scenario still creates a blind spot.

Verify recipients and notification channels during the drill itself.

### 16.7. Failing to Update Storage Media

After rotating a password, backup custody still holds the old value. Only during the next incident does the organization discover the emergency path is unusable.

Every credential change must complete updates, handover, and usability verification per procedure.

## 17. Applied Exercise

You manage a cloud environment with one global management tier and three production projects. Users sign in via IdP, JIT rights come via PAM, and credentials live in a vault using SSO sign-in.

Design plans for two scenarios:

- IdP goes down while the cloud control plane remains usable.
- A policy change locks the operations team out of one project while the IdP remains operational.

For each scenario, describe:

1. Conditions permitting break-glass activation.
2. Which identity is used and which cloud tier requires action.
3. Dependencies that must be separated from the normal path.
4. How credentials, authenticators, and custodians are organized.
5. Minimum actions to recover.
6. Where authentication, execution, and closure evidence is collected.
7. How lingering sessions, tokens, and grants are handled.
8. A safe drill proving the plan works.

A strong solution does not assume both scenarios need the same all-powerful account. It distinguishes authentication failures from authorization failures and proves the fallback solves the exact failure.

## 18. Completion Criteria

A cloud break-glass design meets its objective when the organization can prove:

- Activation scenarios and plan limits are clearly defined.
- Access paths hold independence suited to the failures to survive.
- Principals have effective rights to execute recovery at the right cloud tier.
- Permission scope, self-escalation potential, and residual standing access are well understood.
- Credentials and authenticators are safely stored, have backup custodians, and can be retrieved when needed.
- Runbooks, devices, networks, and verification channels remain usable under simulated failure.
- Executor, cloud session, and changes correlate to the incident record.
- Audits and alerts have verified scope, recipients, and limits.
- Sessions, tokens, keys, grants, and residual permissions are handled after use.
- Drills verify both recovery actions and restoration of custody state.

Cloud break-glass is a governed recovery capability. Its value lies in returning accountable personnel to the exact required permissions when normal paths fail, while preserving enough control so an emergency access event never becomes unmanaged standing privilege.
