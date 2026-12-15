# Indefinite standing privilege

## 1. Privilege granted for a task that outlives the task

An engineer needs to fix a configuration issue on a production application cluster for 45 minutes. They are added to an administrative group and resolve the incident. Six months later, the administrative privilege still remains because no one filed a revocation request, the approver transferred teams, and the original ticket was closed.

This is the **indefinite standing privilege** anti-pattern: an identity retains continuous capability to perform privileged operations while scope, duration, or business need is no longer bound or verified. The privilege may reside in an admin group, cloud role, sudo rule, database admin right, service account policy, or an elevation path to a stronger identity.

The problem is not merely "unused privileges." Whenever the account, device, or workload is compromised, administrative capability is already available without requiring a new authorization decision. Exposure extends outside work shifts, outside change windows, and long after the user has changed responsibilities.

In PAM, two questions must be separated:

- **What is this identity allowed to do?** This is a matter of privilege scope, related to least privilege and JEA.
- **When and for how long is this identity allowed to do it?** This is a matter of validity window, related to JIT, leases, and revocation.

Narrowing scope while leaving privileges permanent still leaves standing access. Setting a short duration on an overly broad role still leaves high impact within the validity window. Good design must address both dimensions.

After this lesson, learners can identify privileged access lacking an endpoint, distinguish ending a grant from ending actual privilege usability, design a grant–expire–revoke lifecycle, and handle exceptions responsibly.

## 2. Identifying exactly which privileges are "standing"

### 2.1. Do not conflate accounts, credentials, grants, and sessions

A long-lived account does not automatically mean long-lived administrative privilege. Conversely, a short-lived credential does not prove administrative privilege was granted temporarily.

| Component | Meaning | What to check |
|---|---|---|
| Identity | User or workload identity | Who owns it, who is accountable, and is the identity still needed? |
| Entitlement or eligibility | Assigned permission or condition permitting privilege activation | Can it immediately turn into admin privilege? Are activation conditions constrained? |
| Active grant | Authorization to perform a set of actions within a scope | Does it have a start time, end time, and revocation mechanism? |
| Credential | Means to prove identity or use another identity | Can the credential still be used after the grant expires? |
| Session or token | Established access context | Can an open session continue operating after privilege is revoked? |
| Groups, nested roles, and escalation paths | Direct or indirect ways an identity receives rights | Are there other admin paths outside the grant just revoked? |

For example, someone holds "eligible to activate admin" year-round while receiving an active admin grant for only 30 minutes. Activation conditions must be inspected: if that person can self-activate at any time, across all resources, and renew continuously, the residual risk can closely resemble standing privilege. Eligibility also requires an owner, scope, reviews, and revocation capability.

A service account whose tokens expire after 15 minutes yet is allowed to request new admin tokens indefinitely still maintains a long-lived privileged path. Shortening token lifetime limits each token's usage window; it does not remove the underlying entitlement.

### 2.2. Effective privileges can arrive via multiple paths

When inventorying, do not search solely for an "administrator" field on each account. Trace paths leading to administrative capability:

- Direct assignment of an administrative role to an identity.
- Administrative group memberships, including nested groups.
- Ability to assume or impersonate a high-privilege role or service account.
- Ability to edit policies, groups, or mappings to self-grant privileges.
- Credentials of an admin account available for checkout at any time.
- Permissions to modify pipelines, runners, or deployment configs leading to privileged workloads.
- Permission to invoke an emergency mechanism without limits or oversight.
- Direct access paths to target systems bypassing temporary authorization mechanisms.

A record stating "grant expired" only speaks to that record. To conclude an identity no longer holds administrative capability within the examined scope, direct paths, indirect paths, and related session states must all be checked.

### 2.3. "Indefinite" often appears in operational forms

A value like `expires_at: null` is not required for the anti-pattern to exist. The following situations also create nearly endless privileges:

- Grants renewed automatically without a fresh need.
- Policies carrying time limits without an enforcement component executing revocation.
- End times recorded in tickets while target systems know nothing of that deadline.
- Periodic reviews always clicking "retain" without checking owners and tasks.
- Admin groups kept for convenience, disabling accounts only upon employee termination.
- Expiration enforced in the PAM UI while users still connect directly with old credentials.
- Workload identities created for a migration that keep running post-migration.

An expiration date only acts as a control when it leads to an actual, provable change in permissions.

## 3. Why does this anti-pattern persist in organizations?

### 3.1. Provisioning work is clear; revocation work is left blank

Access requests typically have an active user, a ticket, and time pressure. Revocation happens after the goal is achieved, when few people are still paying attention. If processes only define "who approves" without defining "who ensures privileges end," grants easily become unmanaged assets.

### 3.2. Privileges are tied to people rather than tasks

Statements like "the infra team needs admin" or "this person is senior so they need full access" turn administrative rights into a permanent attribute of a job title. In reality, the same person may need daily log-read rights, service-restart rights while on call, and policy-change rights only during controlled changes.

Without separating these tasks, the broadest role becomes the default choice.

### 3.3. Incidents create temporary privileges, but processes fail to record temporariness

During an incident, an exception can be reasonable. The anti-pattern begins when the exception lacks an owner, deadline, scope, and post-incident closure tasks. "Revoke later" is not a revocation mechanism.

### 3.4. Confusing PAM tools with control outcomes

An organization may have a vault, MFA, and session recording yet still maintain indefinite administrative privileges on target systems. These tools address different slices of risk:

| Control | Value delivered | Unresolved part if used alone |
|---|---|---|
| MFA | Strengthens authentication requirements | Does not narrow scope or expire administrative rights |
| Vault | Manages credential storage and issuance | Does not ensure target grants or rights expire |
| Credential rotation | Changes credentials, curbing reuse of old ones if properly enforced | Does not remove account entitlements; impact on active sessions must be checked separately |
| Session recording | Produces evidence for monitoring and investigation | Does not prevent all harmful actions or terminate rights |
| Periodic reviews | Offers opportunities to remove unneeded rights | Exposure window remains between reviews |
| JIT with verified revocation | Limits privilege windows per task | Still depends on role scope, activation conditions, and enforcement on targets |

These supporting controls should not be discarded. They must be placed within the same privilege lifecycle so each control has its own objective and evidence.

## 4. Risk grows with scope, duration, and access paths

The following qualitative model can guide design discussions:

```text
Privileged exposure
  depends on:
  action scope × resource sensitivity × usable duration of privilege
  × credential/session usability × number of open access paths
```

This is not a formula for calculating probability or financial loss. It shows that reducing one factor does not necessarily resolve the remaining factors.

With indefinite standing privilege, a single account-protection lapse can open a path to privileged impact at any moment. When privileges persist for months, changes to job roles, teams, devices, owners, and environments can invalidate the original grant assumptions.

Common consequences include:

- Dormant accounts still capable of modifying production systems.
- Old workloads retaining rights to read secrets or change infrastructure after ownership transfers.
- Privileges accumulating across multiple team transfers without revoking prior roles.
- Inability to determine which task justified a given administrative action.
- Inability to pinpoint when a right should have ended when investigating out-of-window access.
- An inflated set of identities able to alter configs, delete data, or tamper with evidence.

Inventories should prioritize privileges capable of modifying IAM/PAM, managing secrets, controlling critical infrastructure, and altering logs. Such rights can undermine the very controls governing other privileges.

## 5. Target design: privileges with purpose, scope, and an end condition

### 5.1. A grant must answer operational questions

A temporary authorization request should specify:

1. Which identity will use the privilege, by human or workload type?
2. Which specific task and reference ID justify the privilege?
3. Which actions are allowed, on which resources?
4. When are the start and end times?
5. What conditions must be met prior to activation?
6. Who has approval authority per policy, and are there role conflicts?
7. Which system enforces granting and revocation?
8. How is effective revocation verified on the target system?
9. If revocation fails, who receives alerts and what is the remediation step?
10. What evidence is retained to link request, decision, grant, session, and revocation outcome?

Approval requirements can vary by risk level. A bounded task pre-approved by policy may be processed automatically. A sensitive operation may require an independent approver. The core requirement is that grant conditions are defined, enforced, and evidenced—not reliant on rubber-stamp approvals.

### 5.2. Separate baseline rights, eligibility, and active grants

A common structure consists of:

- **Baseline rights:** support routine work, such as reading service health.
- **Eligibility:** defines who may request a type of privileged task within a scope.
- **Active grant:** authorizes specific execution rights for a finite duration.
- **JEA or task roles:** constrain actions to avoid using full administrative rights.
- **Revocation and verification:** terminate the grant, handle related sessions or credentials per target capabilities, and confirm results.

For example, an on-call engineer only needs to restart a service. Granting a full OS admin role for 30 minutes improves duration, yet scope remains overly broad. A mechanism permitting restart of just that service, with constrained inputs and actor logging, meets the task with fewer rights.

Separating an admin account from a standard daily account helps distinguish usage contexts, yet a separate account by itself does not make privileges temporary. It must still participate in the same grant lifecycle.

### 5.3. Which object does TTL govern?

When saying "30-minute TTL," specify whether that is the TTL of the request, grant, credential, token, or session. These lifetimes are not necessarily identical.

A design objective can be:

- Grants are valid only within the approved window.
- No further privileged credentials or sessions are issued after the grant expires.
- Credentials/tokens and sessions are bound or handled so they do not create a privilege window exceeding organizational tolerance.
- Post-expiration, revocation results are verified within a defined latency threshold.
- Any discrepancy is recorded and remediated rather than defaulting status to success.

Never assume all systems evaluate permissions at the same point. Some evaluate on every operation; others cache permission context inside sessions or tokens. The actual behavior of the access path in use must be tested.

If a platform cannot terminate open sessions, the design must state that limitation, apply appropriate compensating controls, and formally accept residual risk per process. Never report "rights expired at TTL" solely from deleting a mapping in the control plane.

## 6. Grant lifecycle and termination conditions

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Rejected: Conditions not met
    Requested --> Approved: Matches policy or approved
    Approved --> Active: Granted and verified on target
    Active --> Revoking: Expired or terminated early
    Revoking --> RevokedVerified: Revocation verification passed
    Revoking --> RevocationFailed: Error or unverified
    RevocationFailed --> Revoking: Remediated and retried under control
    RevokedVerified --> [*]
    Rejected --> [*]
```

### 6.1. Granting also requires readback

An API returning success on a grant call is insufficient proof that the right identity received the right role on the right scope. Read back or verify via the target system's mechanism, and store the grant identifier so revocation does not guess from account names.

Duration should be established before granting. If granting succeeds but recording the expiration fails, the system needs a way to detect and resolve orphaned grants.

### 6.2. Early termination when work finishes

TTL is an upper bound, not an entitlement to hold privileges until expiry after work is done. Users or systems can proactively terminate grants early. Handling for active sessions must be clear to avoid interrupting a change mid-flight in a hazardous state.

Task completion, session termination, and grant closure are three related events that do not automatically equate to one another. Processes must track both task status and actual access state.

### 6.3. Revocation is a process that can fail

Expected scenarios include:

- Target system unreachable.
- Connector lost permissions to perform revocation.
- API returns an incomplete state or permission changes require propagation time.
- Identity was renamed or resource was moved.
- Grant was issued via multiple paths and only one path was removed.
- Sessions or tokens remain usable after membership removal.
- Revocation job failed to run due to scheduler, queue, or management service failures.

The state "revocation command sent" must remain distinct from "revocation verified." When outcomes are unknown, retain an unverified state, alert an assigned owner, and prioritize handling by privilege sensitivity.

Retries should use stable identifiers to avoid creating duplicate grants or wrongly removing memberships from other sources. An independent reconciliation loop helps catch expired grants whose initial revocation job was lost.

### 6.4. Renewal must not become an infinite loop

Renewals must tie to an ongoing valid need, a new expiration, and a policy decision. Never auto-renew simply because a session stays open, a heartbeat exists, or the user hasn't clicked complete.

For instance, a 30-minute grant auto-renewing every 25 minutes over several days may simply be standing privilege sliced into small records. Monitor both continuous access duration and consecutive grant chains for the same identity, role, and scope, rather than looking solely at individual grant TTLs.

## 7. Example policy and evidence for a grant

The YAML snippet below is an **illustrative model**, not a configuration schema for any PAM product. In implementation, map each attribute to actual capabilities of IAM, PAM, target systems, and monitoring systems.

```yaml
grant:
  id: grant-demo-004
  principal: human:ops-an
  purpose_ref: change-demo-082
  resource_scope:
    environment: production
    service: payment-worker
    instances:
      - app-demo-01
  task_role: service-restart-operator
  allowed_actions:
    - inspect_service_status
    - restart_named_service
  valid_from: "2026-01-15T09:00:00Z"
  expires_at: "2026-01-15T09:30:00Z"

activation:
  policy_ref: pam-task-access-v3
  approval_ref: approval-demo-019
  requester_may_approve_own_request: false
  recheck_conditions_before_grant: true

closure:
  deny_new_activation_after_expiry: true
  revoke_target_grant: true
  verify_effective_access_removed: true
  inspect_related_sessions: true
  revocation_owner: platform-oncall
  verification_deadline_seconds: 120
  on_verification_failure: open_security_alert

evidence:
  correlate:
    - purpose_ref
    - approval_ref
    - grant_id
    - principal
    - target_assignment_id
    - session_id
  store_credentials_in_evidence: false
```

The values of 30 minutes and 120 seconds are purely illustrative assumptions. Organizations must choose limits suited to the task, availability impact, target system characteristics, and operational needs. Brief config changes, lengthy upgrades, and emergency response flows may require different windows.

A useful closure record might include:

```json
{
  "grant_id": "grant-demo-004",
  "expiry_at": "2026-01-15T09:30:00Z",
  "revocation_requested_at": "2026-01-15T09:30:01Z",
  "target_assignment_removed_at": "2026-01-15T09:30:04Z",
  "verification_completed_at": "2026-01-15T09:30:07Z",
  "verification_scope": "assigned task role and tracked privileged session",
  "verification_result": "PASS",
  "evidence_ref": "evidence-demo-004"
}
```

Never set `verification_result: PASS` if only a request-accepted acknowledgment was received. Verification scope must be stated honestly: checking one task role does not conclude the identity retains zero privileges across the entire organization.

Evidence must suffice to reconstruct decisions and outcomes without containing passwords, private keys, access tokens, or secret contents. Reference appropriate secure records rather than copying credentials into tickets or logs. Permissions to alter or delete evidence must also be controlled so privileged users do not decide which trails survive.

## 8. Detecting indefinite and overdue privileges

### 8.1. Start from effective authorization data

Inventory sources should reflect the systems enforcing privileges: IAM assignments, group memberships, target permission configurations, workload policies, and managed account paths. Tickets and PAM records explain justification; they must be reconciled against actual state.

At minimum, each privileged path should identify:

- Principal and identity type.
- Accountable owner and resource-owning unit.
- Role or action set, and resource scope.
- Direct assignment source, groups, intermediate roles, or checkout credentials.
- Start time and end time, if any.
- Request ID, authorization decision, or accepted exception.
- Observed target state and most recent observation timestamp.
- Revocation state, verification result, and related usage events.

If an owner is missing or the privilege source is unknown, flag it as an issue to resolve—never infer a privilege is valid just because it has existed for a long time.

### 8.2. Reconcile across discrepancy categories

The pseudocode below illustrates the verification logic, not a runnable product query:

```text
now = trusted_current_time()

for each access_path in observed_privileged_access:
    if access_path.observation_is_stale:
        record_finding("OBSERVATION_STALE", access_path)
        continue

    record = match_authorized_grant_or_exception(access_path)

    if record is missing:
        record_finding("UNTRACKED_PRIVILEGE", access_path)
        continue

    if record.has_no_end_time:
        record_finding("NO_EXPIRY", access_path)

    if record.owner_is_missing:
        record_finding("OWNER_MISSING", access_path)

    if record.expires_at exists and now >= record.expires_at:
        record_finding("EXPIRED_BUT_ACCESS_OBSERVED", access_path)

for each grant with expected_end_time <= now:
    if grant.revocation_verification is missing:
        record_finding("REVOCATION_NOT_VERIFIED", grant)

for each renewable_privilege_chain:
    if chain.exceeds_continuous_access_policy:
        record_finding("CONTINUOUS_PRIVILEGE_EXCEEDS_POLICY", chain)
```

Matching requires sufficiently precise identifiers. Matching by role name alone can miss differences in tenant, environment, or resource scope. Nested assignments must be resolved into effective paths or checked using a suitable effective-permissions mechanism.

Having no fresh observation data does not mean no privilege remains. Dashboards should distinguish "no privilege found after check," "not yet checked," and "privilege still exists."

### 8.3. Priority signals for investigation

The following signals are especially useful when combined with resource sensitivity:

- Privileges lacking expiration, owner, or demand ID.
- Identities that changed teams yet still retain the former team's rights.
- Incident-granted privileges persisting after incident closure.
- Decommissioned workloads whose administrative identity or trust path still functions.
- A principal receiving a new grant right before the old grant expires, repeating continuously.
- Administrative activity occurring after a grant was supposed to end.
- PAM reporting expiration while target logs still record privileged actions.
- JIT path rights revoked while direct access still succeeds.
- Revocation jobs repeatedly reporting success without target readback.

Anomalous signals are grounds for inspection, not proof of malicious intent. Long shifts, emergency remediation, or planned maintenance may explain part of the activity, yet explanations must correlate to actual authorizations and valid decisions.

## 9. Measuring whether standing privileges are actually dropping

If you only count accounts onboarded to a vault or grants carrying TTLs, reports can look impressive while long-lived admin paths stay intact.

| Metric | Sample definition | Meaning and limitations |
|---|---|---|
| Privileged paths without expiration | Principal–privilege–scope tuples without end times / total inventoried privileged tuples in scope | Must include indirect paths; skewed if inventory is incomplete |
| Overdue active grants | Expired grants where privilege is still observed on target | Should group by latency and sensitivity, not just total count |
| Revocation verification rate | Due grants with passing revocation verification / total grants due in period | Must report unobserved or failed grants separately |
| Verified revocation latency | Successful verification time minus requested end time | Can report median and high percentiles; incomplete cases must appear separately |
| Continuous privilege duration | Union duration of adjacent grant windows per defined rule | Detects renewal chains turning JIT into standing privilege |
| Ownerless or overdue exceptions | Exceptions lacking accountable owners, review dates, or past expiration | Reflects exception governance quality |
| Observation coverage | Systems or access paths with fresh effective-state data / total in scope | Prevents mistaking "no findings" for "no risk" |

When computing privilege duration, do not double-count two overlapping grants for the same principal, privilege, and scope. For before-and-after comparisons, keep classification and scope consistent; adding more systems to the inventory can raise finding counts even while controls improve.

Beyond revocation speed, monitor operational friction: valid requests denied, slow activations, mid-change revocations, and emergency-mechanism usage frequency. The goal is cutting unnecessary standing rights while still supporting work through controlled paths.

Do not claim "zero standing privilege" if out-of-scope admin paths, unconstrained activation eligibility, or insufficient observation data remain. Describe the migrated scope, remaining exceptions, and verification boundaries.

## 10. Safely transitioning from long-lived rights to task-based rights

### 10.1. Inventory and classify before removing rights

Do not bulk-delete admin groups based solely on group names. A membership may support automation, recovery, or operational tasks not yet fully documented.

List access paths, owners, dependent systems, and tasks using the privileges. Classify into:

- No longer needed: verify with owner and revoke per process.
- Needed intermittently: move to time-bound task grants.
- Needed frequently with narrow scope: evaluate task roles or bounded delegation.
- Continuously running workloads: handle via workload identity and least-privilege models.
- Emergency paths or technical constraints: govern as conditional exceptions.

"Not recently seen in logs" is supporting data, not sole proof to delete a privilege. A recovery right may be rarely used yet essential; missing logs may simply indicate a monitoring gap.

### 10.2. Pilot on a concrete task group

Pick a task with clear inputs, understood risk, and a willing owner—for example, restarting a service on a group of test hosts.

Before removing standing roles, prove the new path supports all valid work: activation, execution, expiration, session termination when needed, early revocation, and error handling. Also test an out-of-scope operation to verify the task role truly constrains actions.

Only after the new path and recovery mechanisms are accepted should the old privilege path be removed. Keeping both paths indefinitely means introducing JIT has not reduced standing privilege.

### 10.3. Expand by system and sensitivity

Track task success rates, support escalations, and evidence quality. Tune roles, durations, or workflows based on real task data.

Avoid restoring standing privileges simply because the new workflow adds latency. First pinpoint the cause: insufficient role, wrong scope, missing on-call approver, or slow connector. Fixes might be policy-based auto-approval for bounded tasks, proper eligibility setup, or improving grant–revoke mechanics.

Any rollback to legacy paths for incident handling needs an owner, deadline, and exception closure step. An unbounded "temporary rollback" can recreate the very anti-pattern being eliminated.

## 11. Workloads and exceptions: do not force one model onto every identity

### 11.1. Continuously running workloads

A service running around the clock needs continuous permissions to perform legitimate functions. Do not require human approval every time the service calls an API. Nor should continuous runtime needs justify global administrative roles.

Appropriate design may include:

- Separate identities per workload and environment.
- Permissions scoped by task, resource, and execution conditions.
- Short-lived credentials or tokens where supported by the platform.
- Re-issuance conditions tied to valid workload identity rather than a shared static secret.
- Controls over who can modify the workload, trust policies, and pipelines.
- Revoking or adjusting entitlements when workloads retire, change owners, or change functions.
- Owners, periodic reviews, and monitoring for permissions exceeding need.

Report honestly: a workload holding long-term entitlements for core functions still holds those long-term rights, even if individual tokens live only a few minutes. Improving credential lifetimes and eliminating excessive admin rights are two separate tasks.

### 11.2. Systems lacking native TTL

If a target system lacks native expiration, external grant–revoke automation can be used, provided independent reconciliation and target verification exist. This mechanism relies on connectors, schedulers, and target reachability, so their failure modes must be managed.

Compensating controls may include narrower roles, network restrictions, vault-managed credentials, session monitoring, scheduled revocations, and drift alerts. Compensating controls should not be treated as proof that privileges expire automatically.

### 11.3. Conditional exceptions

A governed exception should contain at minimum:

- Specific technical or business justification.
- Principal, privilege, and resource scope.
- Business owner and technical owner.
- Authorized risk acceptor.
- Start date, end date, or mandatory review milestone requiring a follow-up decision.
- Compensating controls and how they are verified.
- Plan to reduce scope or transition to a better model.
- Review evidence and decision to continue or revoke.

"Due for review" must never be equated with "privilege revoked." If an exception maintains long-term privileges, dashboards must show that clearly. The goal is preventing unmanaged privileges, not renaming standing privileges as "exceptions" to bypass controls.

### 11.4. Break-glass

Emergency access paths may need to exist when normal approval or PAM systems fail. Consequently, emergency mechanisms must be designed and tested independently: protect access material, restrict eligible users, detect usage, and conduct post-incident reviews.

After use, verify access closure, handle credentials per design, and remove ad-hoc rights created during remediation. Break-glass must not become a daily admin path or an unmonitored self-renewal loophole.

## 12. Scenario: removing standing roles while privileged sessions persist

An operations team has 12 engineers holding an admin role on an application cluster. The organization switches to 30-minute PAM grants and removes permanent memberships. Dashboards show every grant expired on schedule.

During testing, the team discovers an administrative session opened before expiration can still execute commands. At the same time, a nested group still grants equivalent rights to two engineers.

Layer-by-layer analysis shows:

1. Direct membership removal occurred.
2. Reporting logic relied solely on the PAM expiration timestamp.
3. Authenticated sessions behave differently from new connection attempts.
4. Inventory failed to resolve rights through nested groups.
5. Therefore, "grant expired" does not prove "administrative capability ended."

Remediation updates both design and verification criteria: inspect all access paths in scope, determine target session management behavior, limit or terminate sessions per supported mechanisms, and log anything unverifiable.

A desired timeline for the next test:

```text
09:00  Grant activated for the specific task and resource
09:02  Privileged session opened, binding session_id to grant_id
09:18  Task completes; user requests early termination
09:18  Stop issuing new sessions/credentials under this grant
09:19  Handle active sessions and remove rights per designed mechanism
09:19  Check direct rights, related indirect paths, and sessions
09:20  Close grant with verification result and evidence reference
```

Timestamps in the example are hypothetical. If verification fails or the target cannot be observed, the grant must not close as verified. Keeping discrepancies visible lets operations address exactly where rights persist.

## 13. Hands-on exercise in a test environment

### 13.1. Prepare the scope

Use a test identity, a resource containing no real data, and a task role with clearly allowed actions—for instance, checking status and restarting a demo service. Prepare an out-of-scope operation, such as altering resource policy, to verify bounded permissions.

Before testing, record initial permission states and ensure a separate admin path exists to restore the environment. Tests changing roles and sessions must only run within authorized scopes.

### 13.2. Test cases and evidence to collect

| Test case | Expected observation |
|---|---|
| Before activation | Privileged action denied; baseline rights still work |
| Inside grant window | Approved task succeeds on the exact target resource |
| Out-of-scope action | Denied even while grant is active |
| After expiry, new connection | Cannot reuse expired grant |
| After expiry, existing open session | Behavior matches session-management design; discrepancies logged |
| Early revocation | Rights and sessions handled per policy, with readback |
| Indirect privilege paths | No equivalent paths remain outside documented exceptions |
| Simulated revocation connector failure | Error/unverified state recorded and alert sent to right owner |
| Reconciliation after connector recovery | Overdue grant detected, processed, and verified |
| Renewal request | Backed by valid need and fresh policy decision; no infinite auto-extension |

Retain evidence of principal, grant, scope, timing, decisions, target events, and verification results. Never store credentials in lab notes.

### 13.3. Evaluating outcomes

The exercise succeeds when the participant proves three things: the right work runs inside the right scope, privilege duration is constrained as designed, and revocation gaps are detected rather than masked by success statuses.

If old sessions remain usable post-expiry, describe the exact conditions, duration, and missing mechanism. If another group still grants privileges, document that path. This is input to fix the design, not a reason to skip verification.

## 14. Self-check questions

**Does an admin account stored in a vault with MFA enabled still have standing privilege?**

Possibly yes. Vaults and MFA govern credentials and authentication. You must check entitlements, activation eligibility, grant duration, access paths, and target session behavior.

**Does a token expiring after 10 minutes prove a workload lacks long-term rights?**

No. The workload may still be entitled to request new tokens or rely on a long-term trust path. Evaluate underlying entitlements, token issuance conditions, and workload permission scope.

**Why is removing group membership insufficient to close a grant as verified?**

The identity may retain privileges via nested groups, other roles, or established sessions/tokens. Conclusions must rest on all checked paths and access states within the defined scope.

**Must all long-term privileges be revoked immediately?**

No. Understand tasks and dependencies before changing things. Continuous workloads, legacy systems, and emergency mechanisms may require tailored designs or exceptions. Long-term rights must have clear purpose, owners, scope, controls, and review decisions.

**Does a short-lived grant auto-renewing for a week solve the anti-pattern?**

Not sufficiently. Examine continuous effective duration, justification for each renewal, and actual privilege usability. Splitting a long-term right into small grants does not by itself reduce exposure duration.

**What is the strongest evidence that a grant has ended?**

An evidence chain linking the decided end time with revocation execution and target verification, covering sessions and related access paths within the defined scope. A single expiry timestamp or API response cannot replace that chain.

## 15. Guiding principle

Every privileged right must tie to an explainable task or function, a minimal scope, and a managed lifecycle. For task-granted rights, termination must be enforced and verified. For still-needed long-term rights, owners, justifications, boundaries, and residual risks must be clearly visible.

When assessing PAM, trace all the way from business need to effective permissions, and from expiration time to verified cessation of privilege usability. That is how indefinite standing privileges are uncovered even when an organization already has a vault, MFA, short-lived grants, and full reporting dashboards.
