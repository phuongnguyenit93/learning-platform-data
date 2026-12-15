# Identity suspension: suspending identities in the IAM lifecycle

## 1. Why suspend an identity?

**Identity suspension** is temporarily blocking or restricting an identity's access within a defined scope while retaining the necessary records and trails for management, investigation, or restoration per policy.

For example, an employee taking a leave of absence may be blocked from accessing enterprise applications during that period. An account showing signs of compromise may be suspended immediately to limit impact. A workload appearing outside its permitted environment may have credential issuance stopped and resource access blocked.

Suspension is typically reviewable for removal, though it does not mean the system automatically reopens access after a period of time. Restoration must rely on current conditions and appropriate authority.

In IAM, suspension spans multiple layers:

```text
Suspension decision
  → block issuance of new access
  → handle existing sessions and credentials
  → enforce across related applications, APIs, and resources
  → verify effectiveness
  → evaluate continuing suspension, restoring, or terminating the relationship
```

Merely changing a status field in the database is insufficient to assert that all access has stopped. The system must know where enforcement succeeded, where it is still pending, and the window during which stale access might still be accepted.

## 2. Distinguish suspension from similar operations

State names may differ across products. Designs should define actual behavior rather than assuming every `disabled` or `inactive` field has the same effect.

| Concept | Purpose | Boundary to remember |
|---|---|---|
| Identity or access relationship suspension | Temporarily block or restrict access by scope and reason | May affect multiple accounts and access mechanisms |
| Disabling an account | Stop using an account in a specific system | Does not necessarily affect other accounts, old sessions, or issued tokens |
| Lockout from failed logins | Rate-limit authentication attempts via anti-abuse mechanisms | Does not replace handling an identity compromise incident |
| Revoking a session | Stop accepting a specific session | Does not necessarily stop all other sessions or block new logins |
| Revoking a factor or key | Stop trusting one authentication method | Other factors, tokens, and permissions may still remain |
| Removing an entitlement | Remove ability to perform a set of actions | Account can still access other functions |
| Relationship termination and deprovisioning | End access standing, revoke or clean up accounts per lifecycle | Not merely a pause waiting for return |
| Record deletion | Remove data per data lifecycle workflow | Not the default mechanism for immediate access blocking |

For example, blocking password login does not necessarily stop an active SSO session or a valid API key. Similarly, removing an admin role may be a sufficient control for restricting privileges, yet fails to meet the requirement of suspending all enterprise access.

Suspension also does not erase prior identity proofing results. The organization may still know who owns the account while deciding that the person is currently barred from access. Identity, authentication, and permission to use are distinct dimensions.

## 3. Define reason, scope, and authority

### 3.1. Reasons must have a basis and owner

Common categories of scenarios include:

- Work relationship temporarily does not permit access.
- Indicators of account, device, or credential compromise.
- A mandatory condition of a partner relationship is no longer met.
- Pausing a service or workload runtime environment.
- Administrative request approved by an authorized party per policy.

Each category needs its own initiation source, accountable owner, and lift criteria. A status change from an HR source may resolve an employment-leave suspension; it does not by itself conclude that a security compromise incident has been resolved.

### 3.2. Clearer scope yields better-controlled impact

Suspension can apply at several levels:

| Scope | Example | What to avoid |
|---|---|---|
| All access in management domain | Block all corporate accounts of a subject during compromise response | Blocking one account and reporting everything is stopped |
| One organizational relationship or tenant | Partner pauses participation in organization A's project | Accidentally blocking an independent valid relationship in organization B |
| One application or resource group | Pause access to financial system | Using generic status names that cause systems to misinterpret scope |
| Privileges or sensitive actions | Pause ability to grant admin permissions | Leaving equivalent rights available through another grant path |
| One workload or environment | Block service identity in an unpermitted environment | Accidentally using an operator's account in place of the blocked workload |

Scope must map to specific accounts, identity links, sessions, and resources. Do not identify subjects solely by mutable display names or emails; use trustworthy identifiers and bindings within the appropriate scope.

### 3.3. Who can suspend, and who can lift?

Rights to request, approve, and execute may belong to different roles. High-impact operations require appropriate authentication conditions, scope limits, and separation of duties.

Support staff should not unilaterally lift a security suspension simply because a caller correctly answers personal details. Managers also do not automatically hold authority to release holds placed by other departments.

Requests from an application or connector must have verified source and scope. The server must never trust a client-sent `suspended=false` field to override an authoritative decision.

## 4. One identity may have multiple suspension reasons

A single boolean flag easily causes bugs when multiple events affect one identity simultaneously.

Suppose An's account is blocked for two reasons:

1. An is on leave, so corporate access is suspended.
2. Security is investigating a suspected credential exposure.

When An returns to work, the first reason can be lifted. The second reason remains, so the account must not automatically reopen.

A useful model stores **each suspension hold independently**, with its own ID, source, scope, timestamp, and resolution status. Effective access is computed from holds applicable to the current request alongside other baseline conditions.

```text
Allow an action when:
  account and access relationship are eligible
  AND no active suspension hold applies to that action
  AND current permissions allow it
  AND authentication evidence and context satisfy policy
```

Do not merely count total holds while ignoring scope. A hold applying specifically to application A does not necessarily block application B. Conversely, a domain-wide hold must be evaluated for every resource in that domain.

Illustrative data example, using dummy references:

```json
{
  "subject_ref": "subject-example-A",
  "revision": 12,
  "holds": [
    {
      "hold_ref": "hold-example-1",
      "reason_code": "RELATIONSHIP_PAUSED",
      "scope": "CORPORATE_ACCESS",
      "owner": "WORKFORCE_OPERATIONS",
      "state": "RELEASED"
    },
    {
      "hold_ref": "hold-example-2",
      "reason_code": "CREDENTIAL_COMPROMISE_REVIEW",
      "scope": "CORPORATE_ACCESS",
      "owner": "SECURITY_OPERATIONS",
      "state": "OPEN"
    }
  ],
  "effective_corporate_access": "SUSPENDED"
}
```

Review time must also be distinguished from auto-expiration time. "Review after 24 hours" does not mean the system automatically lifts suspension after 24 hours. If policy permits a restriction to auto-expire, define exact conditions and still verify remaining holds.

## 5. Designing state and execution flow

Track at least two dimensions:

- **Hold state:** active, proposed for release, or released per workflow.
- **Enforcement state:** not yet sent to target systems, applying, partially succeeded, or confirmed at mandatory enforcement points.

A hold created and active in IAM may still be awaiting processing by a legacy application. Do not mask that lag under a generic "completed" label.

```mermaid
flowchart TD
    A[Receive suspension request] --> B[Verify source, subject, scope, and authority]
    B --> C[Record active suspension hold]
    C --> D[Block new access decisions centrally]
    C --> E[Emit revocation and sync tasks]
    E --> F[Sessions, tokens, keys, and target accounts]
    F --> G{Mandatory points confirmed?}
    G -- No --> H[Track missing parts and follow up]
    H --> F
    G -- Yes --> I[Record enforced scope]
    I --> J[Review per hold]
    J --> K{Eligible to lift hold?}
    K -- No --> J
    K -- Yes --> L[Release authorized hold and re-evaluate access]
```

Priority may differ between scheduled suspensions and emergency incident response. For scenarios needing immediate impact containment, central blocking and revocation tasks should start immediately within authorized scope, rather than waiting for every application to finish updating before blocking begins.

If a suspension has a future effective timestamp, the system needs both scheduled execution at that time and time-condition checks at appropriate decision points. Do not rely solely on a cron/scheduled job that could be missed without detection.

## 6. Which layers must access revocation traverse?

### 6.1. Authentication and new token issuance

The IdP or authentication system must reject flows within the suspension scope, including relevant methods such as passwords, passkeys, identity links, or machine-to-machine token issuance.

Blocking only passwords can leave other methods working. An IdP session may also permit SSO without prompting for a password again, so session state and conditions for issuing new access must be handled properly.

### 6.2. IdP sessions and application sessions

IdP sessions and application sessions are typically distinct objects. Terminating an IdP session does not guarantee all applications have cleared their internal sessions.

Applications need mechanisms to receive events, check state, or enforce blocking by design. When multiple devices or parallel sessions exist, know which scope requires revocation rather than only logging out the visible browser.

### 6.3. Access tokens and refresh tokens

Revoking a refresh token prevents using it to request new tokens per the corresponding enforcement mechanism. It does not immediately stop all already-issued access tokens from being accepted by resources.

With self-contained tokens, resources may continue accepting them until expiration unless appropriate status checks, revocation mechanisms, or update events exist. Short lifetimes bound the exposure window in a given model, though they do not replace all immediate revocation requirements.

Design options can combine token lifetimes, resource-side state checks, revocation events, and bounded caches. Latency and availability impacts must be assessed, and actual effectiveness measured.

### 6.4. API keys, certificates, and other credentials

An identity may hold API keys, remote access keys, certificates, or application credentials outside the standard login flow. These must be included in the binding inventory and handling plan.

If the suspension reason involves suspected secret exposure, affected credentials may need revocation or replacement. Administrative suspension and compromise response do not necessarily run the exact same task set, yet both must achieve the defined access objective.

### 6.5. Permissions at applications and resources

RBAC/ABAC must enforce suspension state or corresponding restrictions at decision points. An entitlement retained for audit visibility must not allow an access request to bypass a suspension order.

Some systems retain permission assignments while applying a blocking condition; others remove designated permissions. Document the impact and rationale of either approach. If permissions are removed, later restoration should not copy the entire old permission snapshot without evaluating current policy.

### 6.6. Already-initiated tasks

A data export job, background task, or long-lived connection may have been accepted prior to suspension. The workflow must define which actions are stopped, re-checked, or allowed to finish per policy and system behavior.

Do not assume rejecting new requests cancels all running tasks. At the same time, do not arbitrarily kill a shared service without identifying the executing identity, blast radius, and operational plan.

## 7. SSO and provisioning do not guarantee instant blocking everywhere

In an SSO environment, applications may rely on the IdP for login while retaining separate sessions and permissions. Therefore, inventory target systems and their respective suspension mechanisms.

| Integration type | What to verify |
|---|---|
| App using SSO and own session | Does a suspension event invalidate current sessions or only block the next login? |
| API using access tokens | Are existing tokens blocked at the resource, and within what timeframe? |
| Provisioned application | What application behavior does the status field map to? |
| App with local accounts | Does an independent login path still work after the IdP blocks? |
| Resource using keys or certificates | Where is revocation or rejection enforced? |
| System requiring manual action | Who is accountable, what is the deadline, and what is the confirmation evidence? |

An update via a provisioning protocol like SCIM may alter account state in whatever way the application supports. Never infer that a successful update means all application sessions, keys, and tokens have been revoked.

Enforcement status should be backed by evidence from the target system or appropriate verification. A queue accepting an event only proves receipt at an intermediate step, not that the resource stopped granting access.

If a system cannot meet the blocking latency target, document the lag, residual risk, and compensating controls. Never report "instant revocation" while knowing an unhandled access path remains.

## 8. Reliable execution: idempotency, ordering, and data sources

### 8.1. Repeated requests must not produce wrong state

A suspension request may be resent due to timeouts or lost responses. The system must recognize the same request so it does not create duplicate unrelated holds or unintended repeated side effects.

Similarly, retried revocation tasks must preserve their target. A connector must not disable the wrong account because a target identifier was changed or reassigned.

### 8.2. Stale events must not reopen access

Suppose an old `ACTIVE` event arrives after a newer suspension event. If the system simply applies the last-arriving message, the account can be wrongly reopened.

Versioning, ordering, or reconciliation rules are needed per source and object. Status from an HR source must also never overwrite an independent security suspension hold.

A commonly suitable model lets each authoritative source update its own data slice, while effective access state is computed from all applicable conditions. Do not let multiple sources arbitrarily write to a single shared `active` flag without coordination rules.

### 8.3. Concurrent operations require guard conditions

Suspension, entitlement grants, and token issuance can happen close together. Define the point at which the new state becomes authoritative, along with mechanisms to prevent stale tasks from completing under outdated assumptions.

A change record and emitted events can be saved in the same local transaction to reduce dropped events. Afterward, delivery, idempotent handling, confirmation, and reconciliation are still required; remote systems cannot be assumed to update atomically together.

Illustrative pseudocode for ingesting a suspension hold:

```text
apply_suspension(command):
    require authenticated_and_authorized_source(command)
    require valid_subject_and_scope(command)

    atomically:
        if already_processed(command.request_ref):
            return recorded_result(command.request_ref)

        subject = load_current_subject_for_update(command.subject_ref)
        hold = add_authorized_hold(subject, command)
        increment_access_revision_for_affected_scope(subject, command.scope)
        record_audit_event(hold, command.actor_ref)
        record_pending_enforcement_tasks(hold)
        record_command_result(command.request_ref, hold.reference)

    return suspension_recorded_with_enforcement_pending(hold)
```

`increment_access_revision_for_affected_scope` prevents stale state usage only when relevant points actually check or receive that revision update. Adding a number in a database with no enforcement consumer does not invalidate old sessions and tokens.

## 9. Post-suspension restoration is a new decision

Lifting one hold does not mean restoring every prior state. Before reopening access, evaluate:

1. Does the person or source requesting the lift hold authority for that exact hold?
2. Have the exit conditions of the hold been verified?
3. Do any other applicable suspension holds remain?
4. Are the work relationship, account, and identity source still valid?
5. Which factors, keys, or devices must be revoked, replaced, or re-verified?
6. Which permissions remain allowed under current roles, attributes, and approvals?
7. Which target systems are ready to enforce the new state in the right scope?

For suspected compromise, re-verifying the requester, handling affected factors, and requiring fresh login with an accepted method may be necessary. Resetting only the password does not necessarily address other factors, tokens, or exposed sessions.

### Do not resurrect old sessions and tokens

An easily missed bug is checking only current account status. While suspended, an old token was rejected because the account was blocked. Once the account flag reopens, that token could be accepted again if still unexpired and the system did not record a revocation boundary.

Therefore, session or access-generation revocations must remain effective after lifting suspension. Revoked session states, acceptance watermarks, or access generations can be used depending on the system model. These must be checked from a trusted source and must not be reset back to old states just to make the account active.

Users should establish fresh sessions after restoration per policy. If a resource cannot prevent old tokens from returning prior to expiration, recognize and address that limit in the restoration design instead of assuming all tokens disappeared.

### Evaluate current permissions

During suspension, the user may have changed departments, a project may have ended, or permission policies may have changed. Restoring the entire previous permission list can re-grant unneeded privileges.

Compute permissions from current sources and active approvals. Permission history is useful for investigation and comparison, not an automatic command to re-grant.

## 10. End-to-end example: two overlapping suspension holds

An is an employee with an SSO account, a session in the project management app, and a reporting API token. Timestamps below illustrate workflow order, not latency guarantees for every system.

| Time | Event | Expected state |
|---|---|---|
| T0 | HR source sends request to pause access relationship | IAM creates hold A, blocks new access per scope |
| T1 | Revocation tasks sent to IdP and applications | Track outcomes separately for sessions, tokens, and target accounts |
| T2 | Security receives suspected credential exposure report | Create independent hold B, add corresponding remediation tasks |
| T3 | One app fails to update due to connector error | Enforcement state remains incomplete; alerting and follow-up required |
| T4 | HR source confirms An returns to work | Hold A can be resolved; hold B still blocks access |
| T5 | Security confirms remediation conditions met | Lift hold B under authority, re-evaluate permissions and account conditions |
| T6 | An logs in fresh via accepted method | New session created; previously revoked sessions and tokens remain invalid |

Suppose between T0 and T5, An was removed from the old project. Upon restoration, those project permissions must not be auto-granted from a pre-suspension snapshot.

If the connector fails at T3, IdP blocking alone is insufficient to conclude the old app session stopped working. Operations must verify actual application behavior and apply the approved mitigation for that lag window.

If a manager asks to reopen the account at T4, the system must show that hold B remains for its owner to resolve. A narrow lift request must not turn into clearing all holds.

## 11. Workload identities and operational dependencies

A workload may need suspension when suspected compromised, running in the wrong environment, or no longer meeting operational conditions. Scope may include stopping new token issuance, revoking credentials, and blocking access at target services.

Know which identity a workload uses, which resources it accesses, and which owner is accountable. If multiple services share the same credential, suspension can have broad blast radius and obscure exact scope; this is why appropriately separated identities and permissions are needed.

Suspending an employee who owns a workload does not automatically mean every workload they manage must stop. A workload is a distinct identity, while ownership accountability should be transferred or reviewed per policy. Conversely, if that person controlled workload secrets and compromise is suspected, related credentials must be evaluated within incident scope.

When suspending a workload impacts critical functions, coordinate with the service owner on an approved path, such as failing over to a managed standby instance or identity. Never use another personal account or uncontrolled shared secret to bypass a suspension.

Revoked credentials should not automatically become usable again after restoration. If re-issuance is needed, go through a flow verifying the right workload, environment, permissions, and lifetime.

## 12. When sources or target systems fail

Operational incidents must have explicit state. Never interpret "unable to read suspension state" as "not suspended."

| Failure | Design handling approach |
|---|---|
| Connector fails to send block command | Keep task incomplete, retry with bounds, alert, and apply scoped compensating controls |
| Access state source unavailable | Apply defined degraded policy for the resource; do not auto-clear blocking conditions |
| Revocation events delayed | Use cache TTLs, supplementary checks, and reconciliation per resource requirements |
| Target system confirms error | Classify root cause, assign remediation owner, and record residual risk |
| Operation response lost | Verify actual state and use idempotent handling before resending |
| Lift command arrives before stale suspension command | Use revisions, source state, and reconciliation to enforce current decision |

For privileged functions or high-impact data, policy often requires sufficiently fresh state evidence before permitting access. Options to sustain low-sensitivity functions during outages must be explicitly defined; they must never invalidate a known suspension order.

Emergency access, if available, is a separate workflow with its own identity, scope, duration, and monitoring. Do not lift an entire suspension on an account under investigation merely to restore one operational function.

## 13. Logging, sensitive data, and measuring effectiveness

### Log enough to explain decisions

Logs must correlate request, hold, subject, scope, source, actor, policy version, and outcomes at each mandatory point.

Questions that must be answerable:

- Who or which source requested suspension, and when?
- Which scope became effective, and from when?
- Which systems blocked, which are pending, and what is the confirmation evidence?
- Who lifted which hold, and based on what conditions?
- After lifting, which other holds remain and which permissions were actually re-granted?

Suspension reasons may contain sensitive HR or investigative details. Separate reason codes needed for enforcement from details restricted to appropriate roles. Do not broadcast full investigative content to all applications or embed it in tokens.

Do not log passwords, OTPs, recovery codes, API keys, or access tokens. Account, session, and event references still require protection, access control, and appropriate retention periods.

### Measure time from decision to enforcement

A useful metric is the time from receiving an authoritative request to a specific resource actually rejecting access within the suspension scope. Measure across relevant access paths, not just the time to update an IAM record.

Metrics to track include:

- Blocking latency centrally and at each target system.
- Unfinished, failed, or overdue revocation tasks.
- Access observed after suspension effective time.
- Accounts, keys, or sessions not yet mapped to managed identities.
- Instances of wrong-scope lifts or reopening while other holds remained.
- Drift between desired IAM state and target system state.

If only part of the resources is observable, explicitly state the boundary of the conclusion. "Event sent" and "confirmed no access paths remain within verified scope" are two different levels of evidence.

## 14. Common design mistakes

| Mistake | Consequence | Design fix |
|---|---|---|
| Only resetting password | Other sessions, tokens, or keys keep working | Inventory and handle all access mechanisms in scope |
| Using one flag for all reasons | Lifting one reason clears other holds | Manage holds independently and compute effective state |
| Blocking only at IdP | Local sessions or dedicated accounts keep accessing | Enforce and verify at applications, APIs, resources |
| Assuming revoking refresh token deletes all access tokens | Underestimating residual access window | Design token mechanisms and measure latency at resources |
| Treating provisioning success as full revocation | Missing sessions, keys, or other login paths | Verify actual behavior of target systems |
| Auto-reopening on review date | Access restored while conditions remain unmet | Separate review schedule from authority to lift suspension |
| Restoring all permissions verbatim | Re-granting no-longer-needed privileges | Recompute from current sources and active approvals |
| Reopening account flag lets old tokens work again | Suspected compromised sessions return after restoration | Preserve revocation boundaries and require new sessions by design |
| Trusting last-arriving status update | Stale events overwrite newer decisions | Manage versions, source authority, and reconciliation |
| Not recording incomplete enforcement | Organization thinks everything is blocked | Track per-point results and remediation accountability |

## 15. Scenario-based self-check

**Scenario 1: An account was locked out due to multiple wrong password attempts. Can this be treated as a suspension for suspected compromise?**

Not automatically. Login brute-force lockouts have their own scope and mechanism. If suspension is needed due to a security event, define the hold, scope, sessions, tokens, and credentials requiring action.

**Scenario 2: A person has two suspension holds, and HR updated them as back at work. Should all access be opened?**

No. Only the hold within HR's authority is resolved accordingly. Remaining holds must be evaluated separately alongside current account conditions and permissions.

**Scenario 3: The IdP rejects new logins, yet the application retains an old session. Is suspension complete?**

Cannot be asserted for that application. Enforce session or request blocking at the application using the designed mechanism, then verify the result within the mandatory scope.

**Scenario 4: Lifting suspension causes a pre-incident token to be accepted again. Where is the bug?**

The system checked only current state without preserving revocation validity for the prior access generation. Protect revocation boundaries or appropriate session states so account restoration never revives discarded access credentials.

**Scenario 5: An employee is suspended, yet a service they manage still needs to run. Should the service use a colleague's account?**

No. Establish a dedicated workload identity, assess affected credentials, and transfer ownership or run managed failover per workflow. Using another personal account blurs accountability and can bypass suspension scope.

A complete identity suspension design must answer who is blocked, what is blocked, under which reason, where it has taken effect, and what conditions are required for restoration. State in IAM, sessions and tokens, resource permissions, and restoration lifecycles must align so suspension produces real access restriction.
