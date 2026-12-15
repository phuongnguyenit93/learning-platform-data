# Controlled JIT Extension

Just-in-Time (JIT) grants special privileges for a defined time interval to perform a specific task. When work is not yet finished, the need to extend time can be valid, yet extending is itself a new authorization decision: the system permits the user or workload to continue acting on sensitive resources longer than originally planned.

In Privileged Access Management (PAM), controlled extension must tie additional duration to remaining legitimate need, current risk posture, least-privilege scope, and actual revocation capability. This applies to administrative sessions, infrastructure access, temporary privileged groups, and service account access where provisioning mechanisms support expiration.

In the **JIT and JEA** chapter, two constraints must hold simultaneously: JIT limits time; Just Enough Administration (JEA) limits permitted actions. Extending time does not implicitly open extra commands, hosts, data, or vault credential retrieval.

## 1. Extension is a decision to continue granting access

Suppose an on-call engineer receives permission to restart a service on `APP-PAY-02` from 09:00 to 09:30. At 09:20, verifying the outcome still needs another fifteen minutes. The system can evaluate shifting the expiration milestone from 09:30 to 09:45, provided need, user, resource, and privilege level remain appropriate.

One cannot rely solely on the user having an active session. Ongoing activity may reflect legitimate work, or it may reflect out-of-scope actions or a hijacked session.

| Situation | Appropriate handling | Reason |
| --- | --- | --- |
| Original job unfinished, scope unchanged, access still valid | Consider extension per policy | Continuing need can be verified |
| Extra servers, commands, or permission types needed | Request new grant or separate scope evaluation | This is a permission change, not merely a time change |
| Access already expired | Close old grant; evaluate new request | Do not backdate to cover a period without access |
| Handling incident and needing to exceed normal limits | Use defined exception or break-glass workflow | Avoid silently breaking cumulative caps |
| Signals suggesting account compromise | Reject extension and trigger appropriate response | Prior approval does not guarantee current state is safe |

Distinguish **eligibility to request access**, **activated permission**, **login session**, and **credentials or tokens used at the target**. Extending eligibility does not equate to extending a session; changing an expiration on a PAM record does not guarantee tokens at target resources change along with it.

## 2. Defining the timing contract

An extension policy should clearly define milestones:

- `t_start`: start time of the initial access grant.
- `expires_at`: currently effective expiration milestone.
- `requested_expires_at`: expiration milestone the user wants to reach.
- `max_single_extension`: maximum duration addable in one extension.
- `absolute_deadline`: final cap across the entire grant.
- `extension_count`: number of extensions already successfully applied.
- `renewal_window`: interval before expiration during which requests are allowed.

For example, a grant may be sustained for at most ninety minutes from `t_start`, each extension adding at most fifteen minutes, with at most two extensions allowed. These are illustrative values; the system must select limits based on task, risk level, and operational capability.

### 2.1. Distinguish adding duration from resetting TTL

If the current deadline is 09:30, requesting an extra fifteen minutes may mean a new milestone of 09:45. If the UI instead interprets it as "fifteen minutes from now", a request at 09:20 yields 09:35. Two interpretations produce different results.

Therefore, display and record **current expiration milestone**, **proposed milestone**, and **added duration**. Avoid a "add 15 minutes" button without specifying the base timestamp.

A model for setting bounds can be expressed as:

```text
absolute_deadline = min(
    t_start + max_total_lifetime,
    approved_change_window_end,
    task_deadline
)

requested_expires_at > expires_at
requested_expires_at - expires_at <= max_single_extension
requested_expires_at <= absolute_deadline
extension_count + 1 <= max_extensions
```

Include change window or task deadlines in the calculation only when policy actually uses them. If a mandatory condition lacks trustworthy data, the system must reject or route to exception handling per rules.

### 2.2. Keep the original start milestone fixed

Never reset `t_start` after each extension. If every extension initializes a fresh maximum lifetime, a user can retain access nearly continuously even if each extension is short.

Per-grant caps can also be bypassed by submitting consecutive new requests for the same job. For high-risk privileges, also cross-check history per user, task, and asset over an appropriate window. Frequent access needs should prompt re-evaluating how work and roles are structured.

### 2.3. Use authoritative system time

Expiration milestones must rely on clocks on the provisioning system and enforcement components, with time synchronization and timezone-unambiguous formats. Store UTC and convert when displaying to users.

A user submitting a request before expiration does not permit the system to apply it after expiration. Re-check validity right before updating and at enforcement points. Time spent awaiting approval or network errors do not automatically create a grace period.

## 3. Re-evaluate before agreeing

An extension request should include why the work remains unfinished, progress achieved, remaining work, additional duration needed, and reference to the task or incident. A note saying "need more time" is usually insufficient for approvers to evaluate.

| Condition group | What to verify | When condition no longer holds |
| --- | --- | --- |
| Identity | Account remains valid, not locked or revoked | Reject; handle active access per policy |
| Authentication | Assurance level and freshness meet requirements | Require step-up auth if policy allows |
| Device and session | Device allowed, session shows no new risk signals | Block extension or escalate to incident handling |
| Task | Ticket still open, user still assigned | Reject if need no longer exists |
| Scope | Roles, actions, and assets unchanged from approved scope | Convert to a new privilege evaluation request |
| Timing | Not yet expired, within cumulative caps and allowed window | Reject or use explicit exception workflow |
| Approval | Right approver, no self-approval, still matches request | Do not apply when mandatory approval is missing |
| Enforcement capability | Target system can apply and verify the deadline | Do not report success based solely on internal records |

Requiring re-authentication does not substitute for work approval. Conversely, manager consent does not substitute for identity and risk posture checks.

For service accounts or workloads, do not mechanically apply interactive MFA prompts. Rely on workload identity, execution environment constraints, trusted request origins, and policies managed by service owners.

## 4. Approval bound to exact request content

Approvers must see at minimum who holds access, what privileges, on which assets, how long it has been used, what work remains, and the proposed new expiration. Decisions should bind to a specific request version.

If the requester changes the expiration milestone, asset list, or privilege type post-approval, do not reuse the old decision by default. The system must define which edits invalidate approval and trigger re-evaluation.

Different branches can be designed:

- Low-risk, very narrow-scope tasks: automated decision per pre-approved policy if all conditions still pass.
- Routine administrative tasks: an independent approver checks remaining work and additional duration.
- High-impact tasks: require additional asset or security authority under separation of duties.

Controlled automation must still record evaluated conditions and policy version. Never treat keyboard activity, an open connection, or a task sending heartbeats as sufficient reason to extend.

Approvers should not be able to bypass hard caps through routine approval actions. If exceptions exist, represent them as a distinct decision type with separate authority, justification, deadline, and evidence.

## 5. Extension request lifecycle

Track the state of the **access grant** and the state of the **extension request** separately. While a request is pending, the old grant remains valid only until the old expiration milestone.

| Request state | Meaning | Has access been extended yet? |
| --- | --- | --- |
| `REQUESTED` | Proposal received | Not yet |
| `APPROVED` | Decision matching request content exists | Not yet |
| `APPLYING` | Updating relevant enforcement components | Not yet considered complete |
| `APPLIED` | New deadline verified applied per system contract | Yes, within verified scope |
| `REJECTED` | Fails policy or denied | No |
| `EXPIRED` | Request no longer applicable because deadline passed | No |
| `RECONCILIATION_REQUIRED` | Update outcome uncertain or systems inconsistent | Must reconcile; do not report success |

State names are design examples, not a universal standard across PAM products.

A grant in a revoked state must not be resurrected by a late-arriving extension result. If access expires while waiting for approval, the extension request must close per policy; continuing need moves to a new access grant request.

### 5.1. Application sequence

1. Receive request with deduplication ID, grant ID, and proposed expiration.
2. Read current state from authoritative source; verify caller, task, scope, and deadline.
3. Collect approval or evaluate automated policy according to risk level.
4. Immediately before applying, re-check validity of grant, policy version, approval, and risk posture.
5. Update deadline on components that actually govern access via platform-safe mechanisms.
6. Read back or verify outcome per integration contract, then record the applied extension.
7. Notify confirmed new expiration and continue monitoring, revoking at deadline or early-revocation conditions.

Updating time only in the UI while groups, tokens, sessions, or target permissions do not follow leaves the workflow incomplete.

### 5.2. Policy decision illustration

The pseudocode below illustrates only the evaluation step. It does not create an atomic transaction between the PAM database and target systems.

```text
evaluate_extension(grant, request, context, policy, now):
    require grant.state == ACTIVE
    require now < grant.expires_at
    require request.expected_revision == grant.revision
    require request.scope_fingerprint == grant.scope_fingerprint
    require identity_and_risk_checks_pass(context, policy)
    require approval_matches_request(request, context, policy)
    require task_is_still_valid(context)
    require inside_renewal_window(now, grant, policy)

    proposed_end = request.requested_expires_at
    require proposed_end > grant.expires_at
    require proposed_end - grant.expires_at <= policy.max_single_extension
    require proposed_end <= compute_absolute_deadline(grant, context, policy)
    require grant.extension_count < policy.max_extensions

    return AuthorizedIntent(
        grant_id = grant.id,
        expected_revision = grant.revision,
        old_end = grant.expires_at,
        new_end = proposed_end,
        request_id = request.id,
        policy_version = policy.version
    )
```

Evaluation results must bind to the exact grant revision and request content. Before updating, enforcement must detect if the grant was altered, revoked, or expired after evaluation. An old approval decision is not an indefinite license to update.

## 6. Handling concurrent requests and integration errors

### 6.1. Two simultaneous extension requests

Suppose the current deadline is 09:30 and used extension count is zero. Two requests both read that state and both propose adding fifteen minutes. If each process blindly adds duration or increments the counter without concurrency control, the system could add twice or overwrite each other's outcomes.

Commonly needed mechanisms include:

- Short locks or conditional updates on `revision` to detect state changes.
- Stable request IDs and idempotency mechanisms so resending the same request does not extend another time.
- Binding idempotency keys to caller, grant, and payload; reject if same key has different content.
- Using the approved absolute expiration timestamp on API retries where supported, instead of repeating "add duration" commands.
- Re-checking cumulative limits and extension counts when confirming outcomes.

Never hold a database lock while waiting for a human approver. Pending requests should save a reference version; upon resuming, detect changes and re-evaluate.

### 6.2. Slow approvals or updates near expiration

A user submits a request at 09:29, access expires at 09:30, and the approver consents at 09:31. This is no longer extending an active grant. The system must not backdate timestamps to make a gap appear valid.

For requests near expiration, leave sufficient time for approval and application. Submission windows reduce this scenario, yet do not replace time checks at update time.

If target-system updates can stretch past the old deadline, integration contracts must define when decisions remain acceptable, how stale decisions are rejected, and how uncertain states are handled. Never assume starting an API call before expiration suffices to continue access past expiration.

### 6.3. Timeouts do not prove failure

After sending an update, PAM may receive a timeout even though the target system applied it. Resending an add-duration command can over-extend access.

In this situation, query by operation ID or re-read target state, use platform idempotency features, and reconcile desired vs. actual expiration. If outcome is unknown, display an indeterminate state rather than claiming success or retrying blindly forever.

The reverse can also occur: the target extended access while PAM recording failed. Reconciliation must detect permissions existing past allowed records. If consistent state cannot be restored within defined safety bounds, trigger appropriate revocation or isolation workflows and alert accountable owners.

Compensation must also rely on the current revision. Never use stale data to overwrite a revocation decision or a newer valid change.

## 7. Enforcing deadlines across access layers

Map permissions from the PAM request to where resources actually accept actions. Each mechanism expires and revokes differently.

| Mechanism | What to clarify on extension | What to clarify on expiration |
| --- | --- | --- |
| Temporary privileged group membership | Where duration updates; whether replication or caching exists | How group removal affects open tokens and sessions |
| Session via PAM gateway or proxy | Which component controls session lifetime; whether synced with target permissions | Whether gateway terminates sessions and blocks reconnects on time |
| Short-lived tokens | Whether token deadline can change or a new token must be issued | How long old tokens remain valid; whether revocation or online check exists |
| Credential lease or dynamic secrets | Which lease is extended; how target backend receives changes | Whether lease expiry revokes target permissions or only ends management record |
| JEA endpoint | Which endpoint users enter and what effective command set applies | Whether open sessions continue working after access removal |
| Long-running workloads | Which workload identity may continue, which tasks remain valid | Whether running processes or established connections are stopped |

For some tokens carrying internally signed expirations, one cannot simply edit a record to give the old token a new deadline. The system may need to issue another token via a supported flow. If old and new tokens coexist, account for overlap windows and reuse of old tokens.

A vault lease and actual credential permissions on the target system are two states needing reconciliation. Never assume changing a TTL in a vault always causes the OS, database, or target API to enforce the corresponding deadline.

Nor is it necessary to rotate every password after each extension simply because it is a privileged account. Rotation must follow credential lifecycle and usage-mechanism policy. When secret compromise is suspected or a shared credential is revoked, identify affected sessions, services, and connections for consistent handling.

Most importantly, never equate permission expiration with stopping all already-started work. A process, query, or deployment operation may continue after its initiating privilege expires. Policy must specify whether running tasks are allowed to finish or must be canceled, who is accountable, and limits on remaining impact.

## 8. Example: extending an incident service task

Suppose the on-call engineer must resolve an incident on `APP-PAY-02`. The JEA role permits only viewing status and restarting service `ContosoBillingAgent`; no editing executables, changing security configs, or retrieving service credentials.

Illustrative policy:

- Initial grant starts at 09:00 and initially expires at 09:30.
- Each extension adds at most fifteen minutes.
- Entire grant cannot extend beyond 10:30, i.e., ninety minutes from start.
- Maximum two successful extensions.
- Requests accepted only within the last fifteen minutes of current expiration.
- Requires one independent approver and an open incident ticket.

Milestones below are shown in the same timezone for clarity.

| Timestamp | Event | Outcome per illustrative policy |
| --- | --- | --- |
| 09:20 | Proposes moving expiration from 09:30 to 09:45, with remaining work | Accepted for evaluation |
| 09:24 | Approval complete, conditions pass, target confirms 09:45 | Records first extension |
| 09:40 | Proposes moving expiration from 09:45 to 10:00 | Eligible for review: within window, count, and total cap |
| 09:43 | Target confirms 10:00 after re-checking conditions | Records second extension |
| 09:55 | Proposes continuing to 10:15 | Routine extension rejected because two extensions already used |
| 10:00 | No valid exception decision present | Executes expiration and revocation per designed mechanism |

The 10:30 limit is an additional ceiling, not a promise that users always get until 10:30. All conditions must hold simultaneously; hitting the extension count limit still stops extensions even before reaching the time ceiling.

If at 09:40 the engineer needs config-edit rights or needs to add server `DB-PAY-01`, that request must be evaluated as a scope change. Never bundle new privileges into an extension of an existing role.

If work completes at 09:35, end access early per workflow instead of holding it until 09:45. The expiration milestone is a maximum usable limit, not a mandatory duration to retain access.

## 9. Evidence for each extension

An audit-worthy decision record must connect initial request, extension, and actual target state. Retain:

- Grant ID, extension request ID, and related session or workload.
- Requester, privilege recipient, approver, or automated policy making the decision.
- Reason, task ID, and evidence of unfinished work.
- Scope of role, actions, assets, and version trail of approved scope.
- Initial start timestamp, old deadline, proposed deadline, and confirmed actual deadline.
- Extension count and cumulative duration before and after change.
- Submission, approval, application, read-back, and end/revocation timestamps.
- Outcomes of key conditions, policy version, and denial reasons.
- Operation ID on target system and references to session logs or execution events.

Keep proposed deadline and confirmed deadline separate. If the target applies a different milestone from what was permitted, record the discrepancy and handle per integration contract; never alter the approval record to make two values appear to match.

Never put passwords, tokens, or secret contents into logs. Evidence must be protected against alteration or deletion by the very role being monitored, with appropriate viewer controls because justifications and diagnostics may contain sensitive details.

An event chain stating only "approver agreed" proves neither that privileges were extended accurately nor that they were revoked on time. Reconcile against enforcement components and resource states.

## 10. Scenarios to verify

The table below suggests cases to test when implementing or modifying an extension mechanism. These are design criteria; actual behavior must be verified on the environment and platform in use.

| Scenario | Desired behavior |
| --- | --- |
| Valid extension before expiration, scope unchanged | Updates only to approved milestone; verified at target |
| User requests earlier than permitted window | Denied per policy; TTL not expanded |
| New milestone exceeds cumulative cap or allowed count | Not applied via routine extension flow |
| Requester is also approver when self-approval disallowed | Approval invalid |
| Request content changes post-approval | Old decision not reused for new content |
| Access expires while pending | Old request closes; deadline not backdated |
| Two requests update same revision | Conflict detected, no double-addition outside decision |
| Resending same request due to lost response | Does not increase deadline or counter again |
| Same idempotency key with different content | Rejected due to request mismatch |
| Revocation occurs concurrently with extension | Late extension result does not revive revoked access |
| Target updated but response lost | Reconciles outcome, does not arbitrarily repeat duration-adding action |
| PAM or approval service unavailable | Does not silently extend; old expiration mechanism continues enforcing per design |
| Group removed or TTL expired while sessions, tokens remain | Remaining access capability detected and handled |
| Workload repeatedly requests extensions | Still bounded by identity, task, and total limits |

When verifying, inspect UI, PAM records, and actual operational capability at targets. A UI displaying "Expired" is insufficient if an admin session can still run actions past expiration.

## 11. Monitoring to avoid turning JIT into standing privilege

Useful metrics include percentage of grants requiring extensions, consecutive extensions per user and asset, approval wait time, volume of requests hitting limits, time from expiration to actual revocation, and cases where PAM state mismatches target state.

High extension frequency must be examined alongside root causes. Initial duration may be too short, operational workflows may have unnecessary waiting steps, roles may be ill-suited, or someone may be trying to hold privileges longer than the task requires. Never automatically raise all TTLs just to cut request volume.

For service account tasks, distinguish a finite-duration job from a service meant to run continuously. Infinitely extending a JIT grant to sustain a continuously running service masks the need to design proper workload identity, least privilege, and credential lifecycles.

When emergency exceptions are needed, use defined workflows with accountable owners, explicit scope and deadline, monitoring, and post-use review. Never treat approval errors, disconnects, or unfinished work as a default extension mechanism.

JIT extension is controlled when additional time has verifiable justification, properly authorized decisions, explicit cumulative caps, and deadlines enforced where privileges are actually used. JEA scope, credential protection, session monitoring, and revocation evidence must continue holding throughout that entire period.
