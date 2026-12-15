# Disable account

## 1. Disabling an account is an access-control change

Disabling an account is the operation that makes an account unusable for access within a defined scope. Common situations include employee offboarding, suspected account compromise, contractor term expiration, or an administrator needing to suspend access during an investigation.

In the **Identity management** chapter, disable requirements must tie to the entire identity lifecycle and access paths. An `enabled=false` column has security meaning only when relevant components actually check or enforce it.

If the system blocks new logins yet old access tokens continue reading data for hours, the account has not been disabled against the goal of "stopping access." If refresh tokens can still exchange for new tokens, UI logout is also insufficient.

This lesson focuses on turning the goal of stopping access into concrete, measurable, and verifiable requirements; linking requirements to risks, authentication/authorization architecture, logging, and operational recovery.

Initial requirement example:

> When an employee leaves, the administrator must disable the account.

A clearer specification:

> Once a disable command is successfully recorded at the authoritative state source, the system must reject new session creation for the account within the specified scope. Within at most 60 seconds, all APIs, workers, and download paths in scope must stop providing access based on existing sessions or credentials of that account. Re-enabling the account must not revive previously revoked sessions.

The 60-second mark is a design example and must be agreed upon based on risk and actual system capability.

## 2. Distinguishing nearby states and operations

| Concept | Meaning | What must not be inferred |
|---|---|---|
| Disable account | Halt access capability per administrative policy | Does not automatically delete data or all user-created resources |
| Lockout from failed attempts | Restrict authentication to counter guessing or abuse | Not necessarily an identity suspension decision |
| Logout | End a session or set of sessions | Does not automatically block logging in again with valid credentials |
| Revoke token | Invalidate a token or token chain | Does not automatically disable all login methods |
| Revoke role | Remove one permission source | User may still retain permissions from other groups or relationships |
| Remove tenant member | End membership status within one organization | Does not automatically block the account in other organizations |
| Delete account | Process record and data lifecycle per policy | Not synonymous with temporary disable or immediate erasure of all history |
| Reactivate | Allow account to resume operation under conditions | Does not automatically restore old sessions or all past permissions |

Do not collapse these states into one flag if they have different causes, authorities, and recovery paths.

For example, an account may be disabled due to departure while simultaneously held in suspension due to an incident. Lifting a support-team restriction must not automatically discard the HR system's termination decision.

## 3. Defining targets and disable scopes

### 3.1. Identity, account, and membership

A model may include:

- **Internal subject/identity:** stable identifier used to correlate activities.
- **Access account:** status and methods allowing the subject to sign in.
- **Membership:** member relationship within a tenant, organization, or project.
- **External identity:** provider and subject identifier pair mapped to an internal account.
- **Service identity:** machine or workload account with its own lifecycle.

A person may belong to tenants A and B. Disabling membership A does not necessarily lock access to B. Conversely, disabling a global account must apply to all memberships and access paths within that account's scope.

### 3.2. Every command must have an explicit scope

| Scope | Sample impact | Authority to define |
|---|---|---|
| Single session | End session on a specific device | Account owner or authorized administrator |
| Single membership | No access to the designated tenant | Tenant admin within delegated scope |
| Global account | No access across tenants via that account | Body with global identity administration authority |
| Service identity | Stop workload authentication capability | Operational owner and matching incident policy |
| Account batch | Bulk offboarding or incident handling | Bulk operation privileges and appropriate controls |

A command like "disable user 123" is insufficient if the ID does not clarify tenant, subject type, and identity source. The server must resolve and verify the target from trusted sources rather than trusting tenant or user IDs in the request body.

If a token holds permissions for multiple tenants, revoking scope A must have an appropriate enforcement path. Tenant isolation cannot be claimed if the enforcement point only understands a single global active status.

## 4. From threats to requirements

| Risk | Example | Control to specify |
|---|---|---|
| R-01: Old sessions continue accessing | Departed employee keeps cookies or access tokens | Revoke sessions and check sufficiently fresh state |
| R-02: Minting new tokens from old evidence | Refresh tokens, SSO, or API keys continue creating access | Block all issuance and usage paths for related credentials |
| R-03: Exceeding admin scope | Tenant A admin disables global account or tenant B member | Scope commands by privilege and authority |
| R-04: Unauthorized self-recovery | Password reset or SSO login automatically switches account back to active | Separate credential recovery from administrative state |
| R-05: Stale events revive account | Old active sync arrives after disable command | Versioning, ordering, and source precedence rules |
| R-06: Old sessions revive after enable | System checks only active, ignoring session generation | Monotonic security versions, mandatory fresh sessions |
| R-07: Jobs and streams keep running | Data export jobs or WebSockets continue after disable | Checkpoints inside workers and long-lived connections |
| R-08: Incomplete revocation reported as success | API flips flag or enqueues without tracking endpoints | Separate command acceptance from enforcement completion |
| R-09: Causing disruption via unauthorized commands | Outsiders or support staff bulk-lock accounts | Auth, action privileges, anti-spoofing, and audit |
| R-10: Unintended data or service loss | Disabling owner then deletes resources or locks shared workloads | Separate personal access from asset and service lifecycles |
| R-11: Uninvestigable actions | Unknown who disabled, why, and what was affected | Durable audit, operation IDs, and enforcement state |

The risk list helps define test scope. Do not test only whether the login screen says the account is disabled.

## 5. State model and authoritative sources

### 5.1. Access state and revocation progress are two different things

When a valid command commits, the account must transition to a state disallowing access per the decision. Propagation to other systems may not finish instantaneously.

They can be tracked separately:

```text
accountAccessState:
    ACTIVE
    DISABLED

enforcementProgress:
    PENDING
    VERIFIED
    PARTIAL_FAILURE
    OVERDUE
```

For example, an account has `accountAccessState=DISABLED` and `enforcementProgress=PENDING`. That means the authoritative source blocked access, while the system is completing or verifying enforcement at relevant points.

Do not leave the account `ACTIVE` just because the revocation queue is busy. Do not automatically revert to `ACTIVE` when a connector fails in order to "restore consistency."

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> DisabledPending: Valid command commits
    DisabledPending --> DisabledVerified: Points in scope verified
    DisabledPending --> DisabledAttention: Failure or overdue
    DisabledAttention --> DisabledVerified: Error fixed and verified
    DisabledVerified --> ActiveNewGeneration: Eligible for reactivation
    DisabledAttention --> ActiveNewGeneration: Permitted to reactivate per workflow
    ActiveNewGeneration --> DisabledPending: Next disable command
```

The diagram shows both access state and progress for readability. Actual data design should preserve this distinction.

### 5.2. Multiple suspension reasons

A design may store a set of access-blocking conditions:

```text
suspensionConstraints:
    employment-ended
    security-incident-open
    contract-expired
```

An account is eligible for `ACTIVE` only when all mandatory conditions are resolved and other lifecycle requirements are satisfied.

Each condition must have a source, person or service permitted to set/clear it, effective time, and decision trail. Do not allow one system to clear a condition managed by another source without authority.

A single flag can still be used in simple systems, provided it has an equivalent way to protect concurrent administrative decisions.

### 5.3. Source of truth and conflicts

Specify the accountable source for each data item:

| Data | Sample source | What must be defined |
|---|---|---|
| Employment status | HR system | When events take effect, how returning staff are handled |
| Incident suspension | Security management system | Who may lift it, what handling evidence is needed |
| Tenant membership | Organization admin service | Scope within which tenant admins may operate |
| Effective access state | Identity service or authoritative aggregator | How conditions combine and versions are issued |
| Sessions/tokens | Auth service and checkpoints | How they bind to effective state |

An event received more recently in time does not necessarily carry higher authority. A timestamp alone also cannot replace versions and source rules.

## 6. Authorization and controls for disable commands

### 6.1. Verifying actor and target

Sample requirement:

> Only a principal with disable privileges matching the target account's scope may submit an effective command. The server must verify the actor's status, privileges, and approval conditions at commit time. Tenant admins must not use membership APIs to alter global state.

Factors to check:

- Actor identity or automated service identity.
- Privileges per tenant and account type.
- Whether the target account falls within the managed scope.
- Authentication strength and freshness if it is a privileged operation.
- Reason and reference to an event or work ticket.
- Additional approvals for bulk operations or critical accounts.
- CSRF protection if using cookie sessions, along with matching API controls.

These mechanisms must be enforced server-side. Hiding buttons or requiring a reason in the UI does not stop direct API callers.

### 6.2. Do not turn disable into a denial-of-service tool

An unverified person must not get an account disabled merely by filing a support ticket, reporting "account hacked," or clicking forgot password.

If self-suspension exists, define sufficiently strong evidence, scope, behavior toward active sessions, and recovery path. If rapid incident-notification response is desired, its effect must likewise be bounded and separately risk-assessed.

Bulk operations require a verified target list, appropriate limits, and explicit atomicity or partial results. Never accept an unbounded filter and disable outside the actor's tenant.

### 6.3. Last admin account and emergency access

Stopping the last admin account can make the organization lose operational capability. However, forbidding it outright can leave a compromised account active.

Specifications must define how governance or recovery is ensured through an independent mechanism. In a confirmed incident, there must be a proper process to suspend the compromised account without relying on that very account.

Emergency access needs its own identity, privileges, expiration, credential protection, and audit. It is not a privilege to bypass all controls granted to regular support staff.

## 7. Specifying impact on each access path

### 7.1. Impact matrix

| Path or object | Requirement to clarify |
|---|---|
| Password login | Reject issuing new sessions even when password is correct |
| MFA and passkeys | Valid factors do not bypass `DISABLED` state |
| SSO/federated login | Successful IdP authentication does not automatically reopen local account |
| Access tokens | Tokens with valid signatures and unexpired timestamps must still be restricted per revocation policy |
| Refresh tokens | Do not issue new tokens for disabled scope; revoke related token chains per design |
| Session cookies | Do not continue granting access just because cookies remain in browser |
| Personal API keys | Blocked or revoked per defined scope |
| Password reset/recovery tokens | Must not alter administrative state or create sessions bypassing restrictions |
| Remembered devices | Do not bypass disable state upon re-authentication |
| Signed download URLs | Lifetime and checkpoints must meet access-termination contract |
| WebSockets/streams | Stop sending new data within defined limits |
| Jobs and background tasks | Check subject/scope at necessary checkpoints |
| Dependent app sessions | Mechanism to terminate or check status within committed limits |

Logging out at the Identity Provider (IdP) does not inherently end every local session across every application. Conversely, disabling in an application does not automatically disable the organization-wide IdP account.

### 7.2. Do not check only at token creation

If checking `ACTIVE` only at login time, long-lived access tokens still grant access after disable.

Enforcement options may include:

- Fetching sufficiently fresh session/account state at usage points.
- Using security versions and comparing against the current watermark.
- Validating tokens via a service supporting revocation state.
- Constraining access capability lifetimes within the revocation budget.
- Combining mechanisms based on risk level.

No option is automatically right by name alone. Effective deadlines must be proven from source to real APIs, including caches, replicas, and failure conditions.

### 7.3. Service identities are not identical to human owners

Disabling an employee should not automatically delete every organizational workload or integration key merely because that person is listed as creator. Yet retaining credentials that a departed person may know is also a risk.

Classify carefully:

- API keys directly bound to personal accounts.
- Service identities running independently for the organization.
- Shared credentials that individuals may have accessed.
- Tasks executing on behalf of an individual.
- System tasks holding separate business authority.

Offboarding workflows must revoke personal privileges, transfer ownership responsibility, and rotate at-risk credentials per policy. Do not apply one "disable creator turns off everything" rule to all asset types.

## 8. Command execution and state propagation

### 8.1. Transaction at the authoritative source

A disable command should produce a durable decision, a new security version, and trackable propagation work.

Pseudocode:

```text
function disableAccount(actorSession, command):
    actor = authenticate(actorSession)
    target = resolveTypedTarget(command.target, command.scope)

    begin protected transaction:
        actorAuthority = loadCurrentActorAuthority(actor, target.scope)
        require(actorAuthority.allows("account.disable", target))
        require(requiredApprovalsAreValid(command))
        require(requestMatchesIdempotencyRecordOrIsNew(command))

        account = lockTargetAccessState(target)

        if sameOperationAlreadyCommitted(command):
            return recordedOperationResult(command)

        addAuthorizedSuspensionConstraint(
            account,
            source = command.trustedSource,
            reasonCode = command.reasonCode
        )

        account.accessState = DISABLED
        account.securityVersion = nextSecurityVersion(account)
        operation = recordDisableOperation(account, actor, command)

        appendDurableAudit(operation)
        appendOutboxEvent(
            type = "account.disabled",
            target = target,
            version = account.securityVersion,
            operationId = operation.id
        )
    commit transaction

    return acceptedWithEnforcementProgress(operation)
```

The pseudocode illustrates invariants. Actor privilege protection, locking, versioning, and transactions must fit the actual architecture. If data spans multiple systems, a single local transaction does not automatically protect all concurrent changes.

Idempotency identifiers must bind appropriately to scope, target, and operation content. Retrying the same command must not cause different side effects or create a slew of new decisions; reusing a key while changing target or scope must be caught.

### 8.2. Preventing new sessions in a race with disable

Consider two concurrent operations:

1. User authenticates with the right password.
2. Administrator commits a disable command.
3. Login service completes session issuance from step 1's result.

If the requirement is no new sessions after the source disables, the session issuer needs sufficiently strong checks or transactional controls at issuance time. Do not check status only before password verification.

Two valid orderings must be defined:

- Session issued before disable command: treated as an existing session, revoked per commitment.
- Disable command takes effect before session issuance point: no new access session issued.

If multi-region issuers have only bounded consistency, the specification must state that exact bound or add controls to meet stricter requirements. Do not call a stale cache check "checked current status."

### 8.3. Distributed revocation and completion evidence

Targets may include auth services, APIs, file systems, caches, workers, admin portals, and integrated apps.

For each target, specify:

- State transfer method: events, API calls, or source reads.
- Version watermark applied by the target.
- Latency limits.
- Retries, duplicate events, and out-of-order handling.
- Detection of missing targets or lost events.
- Evidence of enforcement, not just evidence of dispatch.
- Behavior when overdue.

A "queued" or "connector received" message does not prove target APIs reject old sessions. Progress tables must distinguish command accepted, state applied, and result verified.

If a target misses the deadline, the account stays `DISABLED` at the source; the system records an actionable state, alerts, and applies additional isolation if defined by policy. Never lift the disable merely because revocation is hard to finish.

### 8.4. Caches and events must preserve security order

For example, version 12 is `DISABLED`. A late `ACTIVE` event at version 11 must not overwrite that state.

Consumers must process idempotently and apply only events matching version rules within the same source domain. Never compare two sequence numbers from two independent systems as one global sequence.

An `ACTIVE` event with a higher number is also insufficient to reactivate if it lacks authority to clear all suspension conditions. Versions solve ordering; source policies solve semantics and mutation rights.

When using caches, account for source data age, decision TTL, local caches, and propagation lag. Reading a stale `ALLOW` and caching it with a fresh TTL can extend access past commitments. Bound validity and prevent stale reads from reviving state after invalidation.

## 9. In-flight jobs, long-lived connections, and business transactions

### 9.1. Jobs acting on behalf of users

A queued data export job must not use a broad-privileged service identity to keep delivering data to a disabled account.

Sample requirement:

> Jobs acting on behalf of users must check status and permission scope upon pickup, before reading sensitive data, and before delivering outputs. If the associated account or membership has been disabled, the job must not continue delivering data past revocation limits.

This does not mean every task once initiated by the user must be cancelled. For example, an approved transaction recorded as an organizational obligation may carry independent execution authority. Classify clearly rather than inferring solely from a `createdBy` field.

### 9.2. WebSockets, streams, and downloads

If checking only on connection open, new data may continue streaming after disable.

Specifications must state:

- Event-driven or periodic rechecks.
- Maximum interval until sending stops or disconnection occurs.
- Affected channel and resource scopes.
- Handling when connection to the status source is lost.
- Status of files already generated but not yet downloaded.

A signed URL valid for one hour does not meet a 60-second access-termination commitment without extra controls. Checkpoints, fitting lifetimes, or corresponding invalidation capabilities are needed.

Data already sent and saved on a device cannot be clawed back solely by disable. Requirements should measure stopping new data delivery and access-path usage, rather than promising to erase every existing copy.

### 9.3. Permissions at effect-producing points

For actions like granting admin access or issuing payment orders, stricter conditions than general revocation bounds may apply:

> If the account is disabled before commit or before the defined order-issuance decision point, the action must produce no effect.

Appropriate concurrency controls are needed to uphold that condition. Checking the account at request start and waiting minutes before writing fails this requirement.

Valid effects completed before the disable point are not automatically reversed. Refunds, cancellations, or remediating attacker-caused changes are separate business/incident processes requiring corresponding authority and checks.

## 10. Preventing recovery or SSO from bypassing disable state

### 10.1. Password reset is not reactivation

A disabled person may still control their email. If clicking forgot password yields a full session, the administrative decision is nullified.

Requirements must state:

- Whether password reset is allowed in `DISABLED` state.
- If allowed, changing the secret still does not flip to `ACTIVE`.
- Recovery tokens do not grant business permissions beyond scope.
- Recovery outcomes do not automatically clear HR or security suspensions.
- Support staff cannot use reset endpoints as a shortcut to enable.

Likewise, re-enrolling MFA or proving email ownership does not prove permission to return to the organization.

### 10.2. SSO and auto-provisioning on login

If the system auto-provisions accounts on first federated login, prevent a disabled account from being recreated via an email change or an alternate mapping path.

Federated identities must rely on stable keys per the provider-and-subject contract alongside appropriate tenant/scope. Emails can change or be recycled, so they are insufficient evidence to merge, transfer permissions, or recreate suspended accounts.

A sample requirement:

> Successful federated login must check existing identity mappings and effective administrative state before provisioning an account or session. Do not recreate the same disabled principal via auto-provisioning, invitations, or account linking flows.

The system cannot reliably infer that two unrelated identities are the same person solely from display names. All linking rules need clear evidence and scope to avoid both bypassing suspensions and hijacking wrong accounts.

### 10.3. Sync sources must not auto-reopen without authority

Synchronization from HR, directories, or provisioning tools must have:

- Stable object and source identifiers.
- Versions or mechanisms to detect stale events.
- Precedence rules across multiple sources.
- Distinction between profile updates and access state changes.
- Valid reactivation workflows.
- Reconciliation when sources or connectors go down.

A fresh profile record is not an enable command. Deleting and recreating a source record also requires rules preventing old permissions from attaching to a different object via ID reuse.

## 11. Reactivating without reviving old permissions

### 11.1. Enable is a separate decision

Conditions may include:

- Authoritative source confirms return to active duty.
- All mandatory suspension conditions have been lifted.
- Incident handling or identity verification is complete.
- Review of memberships, roles, and special privileges.
- Rotating credentials or factors if compromise risk existed.
- Reconfirming owners, responsibilities, and contract dates when needed.
- Recording audits and notifications per policy.

Do not assume an account returning after months gets all prior roles back. Historical records can be preserved while requiring re-granting or review before use.

### 11.2. Security versions must keep increasing

Example:

```text
Before disable:
    accountState = ACTIVE
    securityVersion = 7
    oldSession.version = 7

After disable:
    accountState = DISABLED
    securityVersion = 8

After approved enable:
    accountState = ACTIVE
    securityVersion = 9
    user must authenticate to obtain a new version 9 session
```

Version 7 sessions must not become valid again merely because `accountState` turns `ACTIVE`. Never roll versions back to 7 or erase revocation traces.

Versions inside tokens must be checked against a sufficiently fresh source or an equivalent enforcement mechanism. Reading the version from the token and trusting it is current solves nothing.

Old recovery codes, reset tokens, or limited sessions also need lifecycle invalidation rules. List every type, not just access tokens.

### 11.3. Conditionally retained data and permissions

Disabling usually retains records and history per policy to support audits, business continuity, or reactivation. That does not mean stored permissions remain active.

One model keeps old relationships inactive while requiring active account/membership checks at every decision. Another revokes grants and re-issues them after review.

Either way, enable behavior must be defined. Never let a restored account accidentally regain high privileges once granted temporarily or belonging to a previous department.

## 12. Sample acceptance-ready requirements set

The following requirements apply to a hypothetical platform with global accounts, tenant memberships, APIs, workers, and federated apps. Thresholds are design examples.

| ID | Requirement | Acceptance criteria |
|---|---|---|
| DA-01 | Every disable command must specify target type, scope, source, and stable identifier | Same local ID in two tenants never confused; membership command never changes global state |
| DA-02 | Only actors with current authority may disable within delegated scope | Admin A cannot disable B or global account; direct API calls cannot bypass checks |
| DA-03 | Valid commands must persist `DISABLED` state, new version, audit, and durable propagation work in an appropriate transaction | Post-commit decisions or events are not lost on process restart |
| DA-04 | Once disable takes effect at the source, authoritative issuers must not commit new access sessions for that scope | Login-disable race ordering protected; valid password/MFA does not bypass state |
| DA-05 | Within at most 60 seconds of disable commit, all points in scope must stop access based on old sessions, tokens, or credentials | Verify APIs, refresh, cookies, personal API keys, caches, and replicas across relevant regions |
| DA-06 | SSO, auto-provisioning, invitations, and identity linking must not create bypasses for a known disabled principal | Successful IdP login or email change does not recreate access |
| DA-07 | Password reset, MFA recovery, and support must not automatically clear administrative state | Successful reset, if allowed, still yields no full session or `ACTIVE` transition |
| DA-08 | User-delegated workers and download/stream paths must satisfy the same data-delivery stop contract | Revocation while jobs queue, URLs remain valid, or streams stay open stops new data past limit |
| DA-09 | Designated privileged actions must guard account state at commit/order-issuance time per policy | Disable racing against privilege grant or order issuance produces no unauthorized effect |
| DA-10 | Duplicate, stale, or out-of-order events must not downgrade versions or auto-enable | Older `ACTIVE` arriving after newer `DISABLED` does not revive account |
| DA-11 | Multiple suspension reasons must have separate lifting authority; clearing one reason is insufficient for `ACTIVE` | Closing an incident ticket while `employment-ended` remains keeps account blocked |
| DA-12 | Command acceptance, enforcement, and revocation verification states must be tracked separately; breaches must alert | A connector acknowledging a command does not mark the whole operation `VERIFIED` |
| DA-13 | Enable must be properly approved, increment security generation, and require fresh authentication | Old access/refresh tokens, cookies, and recovery evidence do not revive after enable |
| DA-14 | Disable does not auto-delete data, history, or independent workloads; assets follow type-specific policies | Data remains for audit; personal API keys blocked while independent services are not deleted unintentionally |
| DA-15 | When sufficiently fresh state cannot be verified, access must not be granted beyond accepted bounds | Cache/source failures do not degrade to indefinite allow; controlled operational error handling exists |
| DA-16 | Retrying the same operation must be idempotent and never alter target/scope under the same operation key | Replays produce no new effects; same key with different payload is detected |
| DA-17 | Audit must record actor, target, scope, reason code, version, operation ID, and outcome without secrets | Decision and progress are traceable without leaking tokens, passwords, or unnecessary sensitive profiles |

DA-05 requires enumerating enforcement points. Testing only the gateway or one application is insufficient to claim all paths are blocked.

DA-04 requires strong consistency at session issuance. If the architecture cannot provide it, change the design or agree on concrete adjusted requirements rather than accepting stale state reads.

DA-13 addresses old sessions; it does not promise restoring all prior permissions. Restored permissions must follow separate review decisions.

## 13. Risk – requirement – architecture traceability matrix

| Risk | Primary requirements | Enforcement components | Acceptance evidence |
|---|---|---|---|
| R-01: Old sessions remain usable | DA-05, DA-15 | Session store, APIs, caches, replicas | Old tokens/cookies denied within deadline |
| R-02: Minting new from old evidence | DA-04, DA-05, DA-06 | Session issuer, refresh, SSO | No new sessions created after effective disable point |
| R-03: Exceeding admin scope | DA-01, DA-02 | Admin API, membership source | Targets in other tenants/globally remain unaffected |
| R-04: Self-recovery | DA-06, DA-07 | Reset, MFA recovery, identity linking | No administrative state change via secret flows |
| R-05: Sync revives account | DA-10, DA-11 | Connectors, state sources, consumers | Stale events and unauthorized sources do not enable |
| R-06: Old sessions survive enable | DA-13 | Security version, token checkpoints | Pre-disable sessions stay denied |
| R-07: Jobs/streams keep running | DA-08, DA-09 | Workers, files, WebSockets, business services | New data or effects stop within bounds |
| R-08: False completion | DA-03, DA-12 | Outbox, orchestrator, reconciliation | Distinguishes ACK, applied, and verified, with breach alerts |
| R-09: Causing disruption | DA-02, DA-16, DA-17 | Admin privileges, idempotency, audit | Unauthorized commands do not alter accounts |
| R-10: Unintended asset loss | DA-14 | Offboarding workflow, workload management | Independent assets kept/transferred per policy |
| R-11: Missing trail | DA-17 | Audit and operations | Can link actor, version, and per-target progress |

The matrix supports pre-implementation design reviews and feeds test planning. Every new dependent app must enter the catalog and revocation contract.

## 14. Testing the full disable–enable lifecycle

### 14.1. Required datasets and environment

Prepare:

- Two tenants A/B and a person belonging to both.
- Tenant admins, global admins, and unprivileged subjects.
- Local-login accounts and SSO-linked accounts.
- Access tokens, refresh tokens, cookies, and personal API keys issued before disable.
- An independent service identity owned by the user.
- A queued export job, an open stream, and an unexpired file URL.
- Caches and an enforcement point that can be intentionally slowed down.
- Two suspension sources and ability to inject out-of-order events.

The environment must allow controlling race conditions or pausing at specific checkpoints. Testing login only several minutes after disable misses the critical access window.

### 14.2. Test scenarios

| Scenario | Action | Expected outcome |
|---|---|---|
| Valid disable | Authorized actor disables right target | Source commits `DISABLED`, new version, and trackable operation |
| Out of authority | Admin A disables B or global account | Denied, target unchanged |
| Membership scope | Disable A for user still in B | A blocked; B follows independent policy |
| Valid password/MFA | Log in after disable | No access session issued despite valid factors |
| Session-issuance race | Pause login before commit, commit disable, then resume | No new session minted per DA-04 |
| Old sessions | Call API with pre-disable token/cookie | Denied within 60-second limit across all points in scope |
| Refresh | Use refresh token after disable | No new access created in blocked scope |
| API key | Call API with personal key | Blocked per contract, not just password affected |
| SSO | IdP continues authenticating user | App still denies sessions for disabled principal |
| Self re-provisioning | Change email or use invite/creation flow for same principal | Creates no bypass around old state |
| Reset/recovery | Use still-controlled email to reset or swap factors | Does not auto-enable or obtain full session |
| Jobs/files/streams | Disable while flows have already started | No new data delivered past limits |
| Pending privilege | Disable before commit/order-issuance point | Produces no effect if policy requires active state at that point |
| Stale events | Send lower-version `ACTIVE` after `DISABLED` | State does not regress |
| Multiple reasons | Clear security hold while `employment-ended` stays | Remains disabled |
| Connector error | One target fails to receive or apply | Source stays `DISABLED`; operation never falsely `VERIFIED`; alerts fire |
| Lost event | Drop event to one node | Fallback/reconciliation still meets contract or reports clear breach |
| Retries | Send same operation multiple times | Idempotent, never alters scope or recreates unintended state |
| Valid enable | Properly clear conditions, complete review | New generation, only new sessions issued per policy |
| Old sessions post-enable | Replay every pre-disable credential | Does not revive |
| Independent assets | Disable owner of organizational workload | Does not delete/shut down workload out of policy; ownership transfers properly |
| Historical data | View audit via authorized actor post-disable | History stays accurate, subject linkage intact |

### 14.3. Technical evidence to collect

A "disable succeeded" response is insufficient. Evidence should include:

- Status and version at the authoritative source.
- Commit timestamp serving as revocation start marker.
- Target inventory, applied timestamps, and verification outcomes.
- API responses along with actual data or business effects.
- Results from using access/refresh tokens, cookies, keys, URLs, and streams.
- Queued tasks, generated files, and ability to continue downloading.
- Pre/post-enable states and results of replaying old sessions.
- Audits and alerts when targets fail or exceed deadlines.

Test accounts and synthetic secrets must be used. Never copy production tokens into logs or reports just to prove they were revoked.

## 15. Logging, notifications, and reconciliation

### 15.1. Key events

```text
identity.disable.requested
identity.disable.rejected
identity.disable.committed
identity.disable.target_applied
identity.disable.target_verified
identity.disable.propagation_failed
identity.disable.deadline_exceeded
identity.suspension_constraint.removed
identity.enable.approved
identity.enable.committed
identity.disabled_access.denied
```

Audits must distinguish requests, decisions, and effects. Logging a `requested` event does not prove disable occurred; logging `committed` does not prove all dependent systems denied access.

Do not include passwords, bearer tokens, recovery codes, or full HR records in events. Reasons should use proper codes referencing access-controlled records, avoiding leaking investigation details to everyone reading logs.

### 15.2. Purposeful notifications

Policy must specify who is notified: account owner, manager, tenant admin, security team, or operations.

Notifications to a suspected compromised account must weigh remaining trusted channels and minimal content. Never send new secrets or suspension-bypass instructions through a channel the attacker might control.

Public login messages should also avoid revealing HR or incident specifics. Users can receive appropriate next steps, while detailed reasons stay stored under access control.

### 15.3. Reconciliation to detect drift

Even with events, enable cross-checking between source and dependent apps:

- Source account `DISABLED` yet target remains active.
- Target reported `applied` yet API still accepts sessions.
- Account enabled yet one suspension condition remains uncleared.
- Membership removed yet personal tasks or keys stay active.
- A principal duplicated after a mapping change.
- Backlogged events or consumers lagging behind mandatory deadlines.

Periodic reconciliation is an added layer, never a substitute for 60-second revocation if the reconciliation cadence is longer. Every fallback path must enter the contract.

## 16. Metrics and operational criteria

| Metric | Sample definition | Purpose |
|---|---|---|
| Command commit latency | From valid command to source commit | Measure decision processing, separate from revocation time |
| Access-stop latency | From commit to all points in scope rejecting old evidence | Measure security outcome |
| On-time revocation rate | Operations where all mandatory points meet SLA / total due operations in period | Count more than just responsive points |
| Overdue targets | Number of unverified targets past deadline per operation | Spot integration weak points |
| Event latency | From commit to consumer enforcement | Support investigating slow sources |
| Post-disable access | Access attempts by disabled account/scope, separating blocked vs accepted | Detect ongoing attempts or breaches |
| Old sessions valid post-enable | Count of pre-disable evidence accepted again | Sample policy target is 0 |
| Reconciliation drift | Count of accounts/targets differing from effective state per definition | Track lifecycle quality |

An example criterion is 100% of verified operations in scope stopping access within 60 seconds under described load and configuration. This is a strict commitment: good averages or p95 do not prove the upper bound.

If the system cannot guarantee an out-of-control target, state the limitation, change the access mechanism, or agree on realistic scope requirements. Never record completion from a single successful send notification.

Metric labels should avoid containing secrets, sensitive investigation reasons, or unnecessary personal IDs. Per-operation details can live in access-controlled audits.

## 17. Specifications prone to gaps

| Insufficient phrasing | Problem | How to clarify |
|---|---|---|
| "Set enabled=false" | Specifies no enforcement points | List grant and usage paths required to check status |
| "Disable means logout" | Can re-login or use old tokens | Separate blocking new grants, revoking sessions, and credentials |
| "Unexpired JWT is valid" | Ignores lifecycle state | Freshness check or lifetime bound meeting revocation |
| "SSO locked means done" | Apps hold local sessions | Bring target apps and sessions into contract |
| "Reset password to reopen" | Uses secret flow to bypass admin decision | Authoritative enable with separate conditions |
| "Flip active flag back on" | Pre-disable sessions may revive | Increment security generation, require new sessions and permission review |
| "Connector ACK means complete" | Proves only receipt | Separate applied, verified, and deadlines |
| "Disable creator deletes everything" | Causes unintended asset loss or outages | Classify assets, personal privileges, and independent workloads |
| "Latest event wins" | Source may lack authority or stale event arrives late | Per-source versions and per-condition lifting rules |
| "Never disable the last admin" | May leave a compromised account active | Independent admin/recovery path and incident process |

## 18. Applied exercise

A platform currently exhibits these behaviors:

- Disable blocks only password login.
- Access tokens live 2 hours, refresh tokens live 30 days.
- SSO auto-provisions an account if the email is not found.
- Data export jobs use a service identity.
- Re-enabling an account flips only the active flag.
- The admin API returns "complete" immediately after enqueuing the request.

Write an improved specification covering:

1. Global disable and tenant membership scopes.
2. State sources, versioning, and handling multiple suspension causes.
3. Impact matrix on sessions, tokens, keys, SSO, reset, jobs, URLs, and streams.
4. Access-termination requirements with clear measurement markers and bounds.
5. Receipt, applied, verified, and overdue statuses.
6. Enable workflow that does not revive old evidence.
7. Tests for login-disable races, revocation while jobs queue, stale events, and old sessions post-enable.
8. Traceability matrix linking risks, requirements, enforcement components, and acceptance evidence.

A compliant specification lets developers pinpoint exactly where to block access, testers prove old evidence stops working, and operators see which targets have not yet applied decisions. Simply flipping a flag or reporting logout success cannot substitute for that evidence.
