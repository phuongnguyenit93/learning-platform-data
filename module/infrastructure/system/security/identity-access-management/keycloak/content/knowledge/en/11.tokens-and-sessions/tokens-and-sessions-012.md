# Changing Passwords, Permissions, or Account Status While Sessions Remain Active

Account information can change while a user still holds active sessions and issued tokens. An administrator changing a password, revoking a role, or disabling an account does not mean all state copies across browsers, applications, and APIs automatically update at the same time.

To understand the impact, separate current data in Keycloak from proofs issued prior to the change. Then determine which paths are blocked immediately, which require new tokens, and which require additional revocation or authorization checks.

## 1. Lesson Objectives

After this lesson, you can:

- Analyze the distinct impacts of changing credentials, changing permissions, and changing account status.
- Distinguish new logins, refreshes, old access tokens, and application sessions.
- Understand why permissions inside JWTs do not automatically update when a role is revoked.
- Design routine change workflows and incident-response workflows with fast revocation requirements.
- Test self-service, password-recovery, and administrative paths that behave differently.
- Reconcile federation sources, brokering, offline access, and credentials outside Keycloak.

This lesson uses Keycloak as a general identity platform, independent of language or framework. Exact effects of individual credential-change paths and logout mechanisms must be checked against your version, flows, and deployment configuration.

## 2. Four Coexisting State Layers

```text
Current data at authoritative source
  -> user status, credentials, roles, groups

Keycloak sessions
  -> SSO sessions, client sessions, offline sessions if any

Issued tokens
  -> payload and lifetimes signed at a point in time

Application state
  -> session cookies, permission caches, copied profile data
```

A change in the first layer is not a command that rewrites every object in subsequent layers.

Example:

```text
09:00  User holds invoice-approver, receives access token T1.
09:05  Role invoice-approver is revoked.
09:06  API receives T1 again.
```

T1 still holds the claims issued at 09:00. The API decides per its verification mechanism and policy; the JWT payload does not morph into the 09:05 state.

### Questions before every operation

Instead of asking only "was the account edited," ask:

```text
Can new logins still occur?
Can refreshes still occur?
Do APIs still accept old tokens?
Does the app still retain a session or cached permissions?
Are there other long-lived access paths or independent credentials?
```

## 3. Conceptual Impact Matrix

| Change | Direct impact to understand | What must not be assumed |
|---|---|---|
| Change password | Alters credential used for future password authentications | All sessions/tokens were revoked, or all sessions definitely stay alive |
| Delete an OTP/passkey | Removes one authentication method | Account has no other login method |
| Remove role | Alters permission set managed at corresponding source | Old JWTs lost the role |
| Leave group | Removes one membership path and linked permissions | Role is no longer granted via another source |
| Set `enabled=false` | Disables account in Keycloak and blocks new operations per mechanism | Local-verifying JWT APIs know immediately |
| Terminate session | Stops associated session/refresh context per operation | Prevents someone with valid credentials from logging back in |
| Delete user | Deletes record within source scope executed | All business data and external credentials vanished |

This table does not replace live testing. Notably, changing passwords through different paths can handle sessions differently.

## 4. Changing Passwords: Separating New Credentials from Existing Access

Changing a password alters the credential the user supplies on the next password authentication. However, an active session usually does not send a password on every request; it uses cookies, access tokens, or refresh tokens.

Thus, check whether the specific password-change path executes additional session-termination actions.

### Paths to test separately

1. User self-service password change while logged in.
2. User password recovery via a reset flow.
3. Administrator resetting credentials.
4. User changing a temporary password via a required action.
5. Password changed at a federation source or external system.

Never conclude "Keycloak always keeps all sessions after password change" or "Keycloak always kills all sessions" without checking the exact path, options, and version.

### Routine change vs. compromised credential response

Routine changes may have a policy keeping the current session while handling others per product needs.

When credential compromise is suspected, merely changing the password may be insufficient. Inspect sessions, refreshes, offline access, other credentials, and prior actions taken by the actor.

A session already held by an attacker does not become safe merely because they no longer know the new password.

## 5. Password Change Is Not Fresh Authentication or New MFA

An administrator resetting a user's password does not prove the user just authenticated. A provisioning job rotating credentials also creates no proof the user approved a transaction.

If the application requires freshness or authentication level, check the corresponding evidence per OIDC contract and Keycloak policy instead of equating authentication timestamp with password update time.

Similarly, updating credentials does not grant or remove roles. Permission changes must be governed separately.

### Other login methods still need review

A user may still hold OTPs, passkeys, alternate passwords in linked systems, or external IdP links. Changing a local password does not automatically eliminate every other login path.

During an incident, inventory all credentials and identity links that actually exist—not just the method the user typically uses.

## 6. Revoking Roles While Sessions Remain Active

A role can come from:

- Direct assignment.
- Groups and related inheritance.
- Composite roles.
- Mappers or sync from an identity source.
- An authorization mechanism outside Keycloak used by the application.

Removing a direct assignment does not guarantee the role lost effect if other sources still grant it.

### Example of multiple paths granting the same permission

```text
User A
  -> direct: billing-api:invoice-approver
  -> group /finance/reviewers
      -> composite finance-reviewer
          -> billing-api:invoice-approver
```

To revoke permissions, address every invalid grant path and check the effective role set afterward.

### New tokens vs. old tokens

New tokens are issued based on the state and configuration visible at processing time. They can reflect changed permissions once sources and syncs update.

Old tokens keep previous claims. An API performing only local JWT verification may continue accepting old permissions while the token remains valid unless other revocation or live permission checks exist.

Never judge revocation solely by viewing the current role list in the Admin Console.

## 7. Adding Permissions Mid-Session Also Needs Control

Risk is not limited to lingering old permissions. If a user receives a new privileged role while a session is active, subsequent issued tokens may reflect the new permission per configuration.

That does not prove the user satisfied a strong enough authentication level for the new privilege.

Example:

```text
Session created under standard policy
  -> admin grants sensitive approval role
  -> refresh or new transaction receives permission claim
  -> API must check level/freshness too if business rules require
```

Never use the presence of a new role to infer MFA was completed. Permissions and authentication context are two separate checks.

When modifying shared composites or groups, changes can affect many users with active sessions without touching individual user records. Assess bulk permission scope and consuming clients.

## 8. Groups, Tenants, and Attributes Affecting Permissions

Leaving a group or tenant can alter permissions, yet tokens or app sessions may still retain old memberships.

APIs must avoid scenarios like:

```text
Source revoked tenant-a membership
  -> old token still carries tenant_ids=[tenant-a]
  -> API keeps permitting sensitive actions based solely on old claims
```

If rapid membership revocation is required, design for required freshness using token lifetimes, live permission lookups, or suitable coordination.

### Profile attributes are not always permissions

Changing `department` or `tenantId` affects authorization only if the application interprets those values as permissions. When it does, write sources and edit permissions for those attributes become part of the security boundary.

Never allow users to edit privileged attributes themselves and then trust token signatures as making them authoritative.

### Changing scopes differs from changing permissions

Removing a role from a client's role scope mappings changes whether the role appears in tokens for that context. It does not remove the role from the user across all clients.

To revoke real permissions, update grant sources; to shrink claims in one token, update scopes and mappers. Both may be necessary.

## 9. Disabling an Account While Sessions Exist

Setting `enabled=false` disables the account in Keycloak. New logins and related refreshes must be handled per status and Keycloak's enforcement mechanism.

What must be checked is that parties holding only old tokens may not re-query account status on every request.

```text
Keycloak: user disabled

Local-verifying API:
  token still has valid signature and unexpired exp
  -> may not know disabled status without an appropriate mechanism
```

Consequently, an offboarding workflow must typically coordinate:

1. Block new logins via account status or authoritative source.
2. Terminate sessions and refresh capabilities.
3. Revoke permissions and other access paths.
4. Verify APIs and app sessions against required revocation timelines.

Never treat `enabled=false` as an instant broadcast automatically received by every application.

## 10. Ending Sessions Does Not Replace Disabling Accounts

If you only end sessions, a user with valid credentials and eligibility can log right back in. If a broker holds a valid upstream context, re-login may even happen with minimal interaction per policy.

If the objective is preventing continued use, address the conditions for creating new sessions as well. If the objective is simply recovering a broken session, disabling the account may be unnecessary.

### Defining the right scope

| Objective | Layers typically inspected |
|---|---|
| Fix one broken session | Target session and related app state |
| Routine password change | Credentials, policy choices for handling existing sessions |
| Revoke one permission | All grant sources, tokens, and related caches |
| Suspend an account | Status, sessions, refreshes, and APIs |
| Respond to account takeover | Credentials, IdP links, sessions, tokens, permissions, and signs of unintended changes |
| Offboard a user | All in-scope access paths, handoff, and data retention |

Do not apply a single action to every goal simply because a convenient UI button exists.

## 11. Deleting Users and Recreating with the Same Email

Deleting an account does not automatically erase business data, application API keys, or tokens held by independent-verifying APIs.

Applications may still hold old subject records in transaction history, caches, or dedicated sessions. Define clear policies for displaying and handling that data.

If an account is recreated with the same email, never assume it is the same identity and restore old permissions automatically. User IDs and configured subjects may differ; email addresses can be recycled or reassigned.

If business linkage must be restored, do so through an authoritative workflow—never via automatic email matching.

### Deleting at which source?

With federation, deletion or update behavior depends on the provider and configuration mode. With brokering, deleting a local record does not delete the upstream account, and subsequent logins may create a new record if policy permits.

Never use user deletion as a substitute for revocation design without understanding how sources might recreate identities.

## 12. Application Sessions and Permission Caches

An application might copy roles or memberships into its server-side session at initial login and never refresh them even after newer tokens carry updated data.

Example:

```text
New token no longer has invoice-approver
  yet application session still stores isApprover=true from earlier
```

Revoking in Keycloak will not automatically fix variables inside that session.

Determine:

- From which source the application checks permissions on each request.
- Permission cache lifetimes and invalidation mechanisms.
- How sessions behave upon logout or failed refresh.
- Whether new tokens update cached permission state.
- Whether sensitive operations query current authoritative state.

Never fix this merely by hiding a UI button. APIs must reject unauthorized direct requests.

## 13. Introspection and Checking Current Permissions

An architecture may use introspection or a permission-decision service to check status via a backchannel. This can support revocation goals, provided you understand exactly which data is checked live versus what remains a token snapshot.

Do not assume introspection recomputes every role and membership into live state on every call. Verify deployment behavior and API contracts.

An active token response also does not prove sufficient permissions for every resource. APIs still require matching audience and action policies.

### Caches add extra lag

If an API caches introspection or permission results, a source change may not take effect until the cache expires or invalidates.

Revocation requirements must trace the entire path:

```text
Source changes
  -> state synchronization
  -> session/token and verification mechanism
  -> application/API caches
  -> resource decision
```

Never set a revocation target faster than your slowest unmitigated path.

## 14. Offline Access and Credentials Outside Keycloak

A user may possess offline tokens, long-lived sessions, application API keys, SSH keys, or credentials in external systems.

Changing a password or deleting an online session must not be treated as revoking all of those objects.

Maintain inventories and owners for long-lived access paths. During offboarding or incident response, explicitly decide which paths must stop and use the authoritative admin mechanisms at each source.

For service accounts, an employee's employment status does not automatically substitute for client and service credential lifecycles. If tasks previously borrowed an employee's account, redesign to eliminate personal dependency and excess privilege.

## 15. Sync Sources Can Overwrite Changes

A manually disabled account may be re-enabled by an older provisioning job if the orchestrating source does not yet reflect the new state or events arrive out of order.

Similarly, a just-revoked role may be re-granted by a mapper or sync job.

Identify the authoritative source for:

| Data type | Example owning source |
|---|---|
| Employment status | HR system |
| Tenant membership | Tenant management system |
| Application roles | Access-approval workflow or admin catalog |
| External credentials | Corresponding IdP or directory |
| Incident-response status | Orchestration workflow with overriding authority by design |

Events need ordering or versioning so stale states cannot accidentally reverse offboarding. Retrying a job must be safe and never re-open blocked access.

Never edit only the Admin Console while ignoring automated configuration sources that will run again later.

## 16. Routine Change Workflow

For example, a user transfers departments and requires permission updates:

1. Receive request from authoritative source.
2. Verify exact user ID, realm, tenant, and effective time.
3. Compute new permission set, including direct assignments, groups, and composites.
4. Grant and revoke according to plan to prevent excess privilege or unintended disruption.
5. Decide whether to end sessions, require re-authentication, or invalidate caches.
6. Verify new tokens and APIs allow new permissions and reject old ones.
7. Verify old tokens against revocation latency targets.
8. Record results and reconcile post-sync.

Exact ordering depends on sensitivity. Never keep invalid privileges indefinitely merely to keep every screen working smoothly during a transition.

## 17. Workflow When Account Compromise Is Suspected

A sequence may include:

```text
Identify account and incident scope
  -> block new login paths when needed
  -> terminate related sessions and refresh paths
  -> remediate affected credentials and identity links
  -> audit unauthorized changes to permissions, memberships, and key data
  -> handle old tokens and external credentials
  -> verify at critical applications
  -> restore access via verified recovery workflow
```

Never merely change the password and assume remaining sessions belong to the legitimate owner. An attacker may have added another login method, changed recovery details, or created application API keys.

### Avoid overly broad actions as defaults

Rotating realm-wide signing keys is not a simple single-user revocation tool. Old keys may stay trusted during rollover, and changes affect many clients.

Choose mechanisms matched to incident scope and verify real impact instead of applying sweeping changes that may not even invalidate target tokens.

## 18. Timeline-Based Verification Scenarios

Use a test realm and test accounts. For each change type, log timestamps and test each path separately:

```text
T0: Log in, obtain tokens, and create application session.
T1: Apply a specific change.
T2: Attempt a new login.
T3: Attempt refresh from the existing session.
T4: Call API using pre-change access token.
T5: Call API using new token if still issuable.
T6: Inspect application session and caches.
```

Never manually alter JWT payloads to simulate changed permissions while skipping signature checks. Use real tokens issued in a controlled test environment.

### Changes to test

| Change | What to observe |
|---|---|
| Self-service password change | Old/new credentials and session handling policy of that path |
| Password reset via recovery | Required actions, notifications, and affected session scope |
| Admin password reset | Credential, session, and new-login behavior |
| Remove direct role | Remaining inherited paths and old tokens |
| Remove group/composite | Effective net permissions, not just direct assignments |
| Grant privileged role | Authentication level and freshness needed for new permission |
| Disable account | New logins, refreshes, and local-verifying APIs |
| Terminate session | Re-login capability and app logout reception |
| Revoke tenant membership | Tenant resource access via old tokens and caches |
| External source re-syncs | Does not unintentionally revert new state |
| Offline access | Separate revocation mechanisms and bounds |

## 19. Defining Revocation Time Targets

A requirement like "permissions must expire quickly" must translate into testable targets for critical APIs.

Evaluate:

- Time for change to reach authoritative source.
- Federation, provisioning, or cache lag.
- Remaining lifetime of issued tokens.
- API mechanisms checking current status or permissions.
- Application sessions and copied permission data.
- Offline paths or independent credentials.

No single timeout configuration replaces this entire analysis. Measure elapsed time from change to the last accepted access across each path.

For low-sensitivity data, a designed lag may be acceptable. For privileged operations, tighter checks and revocation may be necessary. Decisions require business ownership and enforcement at the actual execution points.

## 20. Evidence and Operations

A useful change record answers:

```text
Who requested it, who executed it, and why?
Exact user ID, realm, and tenant scope?
Which data/credentials/permissions changed?
Which sessions and access paths were handled?
How were new logins, refreshes, old tokens, and APIs tested?
Are any steps failing or pending synchronization?
```

Never record old/new passwords, tokens, cookies, or recovery codes in evidence. Minimize personal data and restrict session metadata visibility to authorized roles.

Automated workflows need per-step status and safe idempotent retries. If disabling the account succeeds yet the app fails to revoke an API key, record the incomplete step and continue remediating—never re-enable the account just to reset the workflow.

## 21. Common Mistakes

| Mistake | Correction |
|---|---|
| Password changes always kill or always keep all sessions | Check each change path and actual session configuration |
| Removing one assignment definitely removes the role | Trace all direct, group, and composite sources |
| JWTs auto-update after editing permissions | Separate token snapshots from current state |
| Disabling means all APIs know instantly | Verify verification and revocation mechanisms at APIs |
| Logout stops the user from creating new sessions | Handle account state and credentials if objective requires |
| New role proves MFA completed | Verify authentication context and freshness independently |
| Introspection recomputes all live roles | Check actual data and semantics, including caching |
| Deleting account wipes all external data and keys | Manage external sources and lifecycles separately |
| Recreating same email restores same identity | Use authoritative linking procedures |
| Manual edits suffice despite provisioning | Update source and control event ordering |

## 22. Self-Assessment Questions

1. Why can a single change affect new logins, refreshes, and old access tokens differently?
2. Which password-change paths must be tested individually?
3. Why does revoking a direct role not guarantee the role lost effect?
4. When a new role is granted mid-session, which authentication conditions might still be unmet?
5. How does disabling an account differ in objective from terminating a session?
6. How can an application's permission cache produce wrong behavior even when new tokens are accurate?
7. Does introspection automatically prove all roles reflect the current instant?
8. Which access paths commonly exist outside an online Keycloak session?
9. How can a stale provisioning job reverse an offboarding action?
10. What must be measured to know the system meets revocation time targets?

When accounts change while sessions remain active, test each access path individually rather than inferring from a single updated attribute in Keycloak. Credentials, permissions, status, sessions, and tokens play distinct roles. Aligning them with caches and application enforcement points ensures changes take effect within the right scope, within target timelines, and with auditable evidence.