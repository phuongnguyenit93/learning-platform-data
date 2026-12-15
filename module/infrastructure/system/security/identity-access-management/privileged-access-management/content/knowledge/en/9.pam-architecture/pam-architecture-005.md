# Approval service in PAM architecture

## 1. What problem does an approval service solve?

In Privileged Access Management (PAM), someone may already be authenticated, belong to an operations team, and have an incident to resolve, yet still not be allowed to open an administrative session on a production system. Group membership answers which team they belong to; an approval workflow answers a narrower question: **who authorizes this principal to perform which task, on which resource, during what window, and under what conditions?**

The approval service orchestrates requests and approval decisions for privileged access. It persists requests, identifies authorized approvers, collects decisions, enforces separation of duties, and provides outcomes for the PAM system to enforce. An approval outcome must be specific enough to correlate with granted access and subsequent usage evidence.

For example, an on-call engineer needs diagnostic visibility on the production payments database for 20 minutes. The approval service may require both the service owner and security on-call to approve. PAM then grants a read-only session scoped strictly to that database, bound to the engineer's identity, expiring after the permitted duration. The user does not need a shared administrative password.

This lesson belongs to the PAM architecture section, focusing on administrative accounts, service identities, and sensitive infrastructure. The goal is to understand how to design an approval service supporting least privilege, Just-in-Time (JIT) access, Just Enough Administration (JEA), vault integration, and session monitoring, while preserving evidence for audit and incident response.

## 2. Distinguishing approval, policy evaluation, and access enforcement

These functions are related yet do not replace one another:

| Function | Core question | Example outcome |
|---|---|---|
| Identity authentication | Who is submitting the request or approval? | Verified user identity with required assurance level |
| Policy evaluation | Does the task comply with active rules? | Diagnostic session request permitted, requires two approval groups, max 20 minutes |
| Approval | Do authorized individuals consent to this specific request? | Service owner and security approve session for specified resource |
| Enforcement | Is this action permitted right now? | Session broker opens constrained session after verifying the grant |

The approval service may invoke a separate policy engine or embed an internal ruleset. The key is keeping responsibilities distinct: human consent is one input to a grant decision; it does not override mandatory policy limits.

If policy prohibits access from non-compliant devices, clicking "Approve" must not make that device compliant. Likewise, approving diagnostic access does not let the requester switch to an account with write privileges.

Low-risk tasks may be auto-approved by policy when conditions are met. In that case, log the automated decision, policy version, and evaluation context explicitly; do not fabricate a record pretending a human approved it.

## 3. Position in PAM architecture

```mermaid
flowchart LR
    U[Requester] --> G[PAM portal / API gateway]
    A[Approver] --> G
    I[IdP / MFA] --> G
    G --> AS[Approval service]
    AS --> P[Policy engine]
    AS --> O[Resource and owner catalog]
    AS --> D[(Requests, decisions, grants, outbox)]
    AS --> N[Notifications]
    B[Session broker / PEP] -->|Verify and consume grant| AS
    B --> V[Vault / ephemeral credential issuer]
    B --> T[Target system]
    AS --> E[Audit evidence store]
    B --> E
```

The PEP (Policy Enforcement Point) is where authorization is enforced. In this example, the session broker checks and consumes the grant before opening the connection; the target system continues enforcing account permissions, roles, or corresponding task limits.

Trust boundaries to maintain:

- Browsers and client apps submit requests; they do not self-assert approver roles, device trust, or "approved" status.
- The API authenticates user identity; the approval service verifies requester and approver authority per resource.
- Notification links only take users to an authenticated decision UI. Opening a link via an HTTP GET request must never cast an approval decision.
- The session broker uses an authenticated service identity to verify grants. An "approved" message on a queue is insufficient to open a session.
- The vault serves only authorized components per integration policy. Approvers do not need secret-viewing rights to approve a request.

If users still have direct SSH, RDP, or database connections using standing privileged accounts, the approval service can be bypassed. Therefore, PAM design must manage network paths, accounts, credentials, and enforcement points together.

## 4. What data must be attached to a request?

A request like "need admin access today" is too broad to control. The approval service must capture explicit scope and conditions.

| Data group | Required content | Control significance |
|---|---|---|
| Subject | Initiator, beneficiary, identity type | Distinguishes who submitted the request from who actually receives access |
| Resource | Stable resource ID, environment, tenant boundary | Prevents pivoting from staging to production or across systems |
| Task | Permission template, role, allowed action set | Supports least privilege and JEA |
| Purpose | Justification, incident or change ID, work context | Gives approvers a basis for evaluation |
| Timing | Activation window, max session duration, request expiry | Separates activation time from usage duration |
| Policy | Version, risk context, approval rule | Explains why the request needed specific decisions |
| Decision | Approver identity, outcome, timestamp, authority basis | Proves who decided and within what authority |
| Execution | Grant, activation, session, revocation | Links consent to actual privilege usage |

Security attributes such as environment, owner, and resource relationships should be fetched or verified from server-side authoritative sources. Do not trust a client-sent `environment` field merely because it says "development." Ticket IDs also require policy-appropriate verification; a string shaped like an incident ID does not prove the incident exists or that the requester is assigned to it.

Once submitted for approval, the permission-defining content must be immutable per request version. Changing the resource, role, beneficiary, time window, or action scope must create a new version or request and re-evaluate associated decisions. An approval for an old version must not carry over to a broader version.

A digest of a canonical representation can bind decisions and grants to request content. Digests help detect tampering; they do not replace authentication, access control, or trusted storage.

## 5. Flow from request to privileged session

A typical deployment flow comprises:

1. **Intake:** authenticate requester, check tenant and permission to request the resource. Server normalizes IDs and permission templates.
2. **Initial evaluation:** policy engine determines whether the task may be requested, risk level, time limits, and required approval groups.
3. **Version freeze:** persist content to be approved and policy version; place request in pending state. Dispatch notifications via a retryable mechanism.
4. **Decision collection:** each approver is authenticated, verified for authority, and shown the exact scope to decide upon. Record approval or denial with basis.
5. **Aggregation:** transition to approved only when required counts, role groups, and separation-of-duties conditions are satisfied. Policy must clearly define the effect of a single denial.
6. **Activation:** the beneficiary requests to start a session. Approval service and PEP re-check dynamic conditions before consuming the grant.
7. **Actual provisioning:** the broker retrieves a credential from the vault, requests a short-lived credential, or provisions JIT privileges per target mechanisms. Actual scope must stay within approved scope.
8. **Monitoring and termination:** monitor the session, enforce time bounds, clean up temporary privileges, revoke credentials where applicable, and link evidence back to the original request.

An approval does not grant immediate access under all circumstances. By activation time, the account may have been disabled, resource ownership changed, device non-compliant, or the incident closed. Such changes must be evaluated under active policy.

## 6. Designing approval rules and separation of duties

### 6.1. Authority must be bound to the resource

Do not check merely that an approver has a generic `approver` role. They must hold authority over the specific resource, environment, and request type. Someone authorized to approve test environments may not be authorized for production payments.

Sources identifying owners and on-call personnel need update procedures. If no authorized approver can be found or data fails freshness checks, keep the request pending or route per defined escalation procedures—never auto-approve.

### 6.2. Separating requester, beneficiary, and approver

An operations assistant submitting a request on behalf of an engineer illustrates that these three identities can differ. Anti-self-approval rules must check both the initiator and the beneficiary, as well as organization-defined conflict relationships.

If a request requires two approvers, count two genuinely distinct human identities. Two accounts belonging to one person or one person sitting in two groups does not automatically satisfy a two-independent-person requirement. Define how accounts map to personnel identities and how dual-hatted individuals are handled.

| Illustrative sensitivity | Possible approval requirement | Accompanying limits |
|---|---|---|
| Test-environment diagnostics | Auto-approved by policy or resource owner | Narrow permission template, short duration |
| Production diagnostics | Service owner and designated on-call | Read-only session, step-up auth when needed |
| Production config change | Service owner and independent change approver | Valid ticket, change window, session monitoring |
| Platform admin account access | Strict risk-based workflow | Separation of duties, restricted access paths, full evidence |

This table illustrates design patterns; approver counts and durations must be set by organizational policy, not fixed values across all systems.

### 6.3. Delegation and escalation

Delegation requires a delegator, delegatee, scope, lifetime, and applicable conditions. The delegatee must still pass conflict-of-interest checks. The system logs both the person making the decision and the delegation basis.

Upon response timeout, the system may send reminders or escalate to other authorized individuals. Escalation does not mean auto-approving when time runs out. Reducing a two-person requirement to one person must be an explicit exception policy with clear conditions and evidence.

## 7. Request state and grant lifecycle

Distinguish the request's decision state from the privilege usage state. Maintaining two separate lifecycles explains cases where a request is approved yet no session opened, or a session ended while the approval history remains.

```mermaid
stateDiagram-v2
    [*] --> PENDING: Submit valid request version
    PENDING --> APPROVED: Required decisions and conditions met
    PENDING --> DENIED: Denial rule takes effect
    PENDING --> CANCELLED: Request cancelled
    PENDING --> EXPIRED: Waiting timeout expired
    APPROVED --> REVOKED: Revoked before or during use
    APPROVED --> EXPIRED: Expired for new activations
```

The diagram depicts primary business states; decision history must still be retained after expiration or revocation. A denied request must not flip back to approved due to a late-arriving stale message. Reopening, if allowed, must follow explicit rules and create new history or versions.

For single-activation grants, the lifecycle may be:

```text
AVAILABLE -> RESERVED -> ACTIVE -> CLOSED
    |           |          |
    +-> EXPIRED +-> FAILED  +-> REVOKED
```

`RESERVED` indicates an activation has claimed the right to consume the grant while session establishment is not yet complete. Setting this state and binding `activation_id` must be atomic. When a broker retries after a network error, it resumes the same activation instead of creating another session.

If it is unknown whether the target session was created, do not revert the grant to `AVAILABLE`. Reconcile using `activation_id` or the target's equivalent identifier. If retrying requires a new activation, policy must ensure the prior attempt is invalidated and history explicitly recorded. Do not promise "exactly-once execution" across multiple systems based solely on a local database transaction.

## 8. Grants must be narrow, time-bound, and verifiable

A grant represents authorization for an action within a concrete scope. It may be represented by a server-side record with an unpredictable reference, or a signed token with appropriate verification mechanisms.

A design should bind at least:

- Approved request and content version.
- Beneficiary identity, tenant, and target resource.
- Task, permission template, and mandatory constraints.
- Earliest valid start time and activation deadline.
- Maximum session or JIT privilege duration after activation.
- Allowed activation count; unique ID to prevent unintended replay.
- Components permitted to receive and redeem the grant, such as a specific session broker pool.
- Revocation status and conditions requiring re-verification.

An unpredictable reference does not replace authorization checks. The caller still must be authenticated and authorized to redeem the grant. For signed tokens, signatures protect integrity; immediate revocation and replay prevention typically still require authoritative state checks or equivalent controls. Never place passwords or private keys inside a grant.

Distinguish three time boundaries:

| Boundary | Question |
|---|---|
| Decision deadline | By when must authorized approvers decide? |
| Activation window | During what window may the beneficiary start the session? |
| Actual usage deadline | When must the session or JIT privilege end? |

For example, being allowed to start between 09:05–09:15 and use for up to 20 minutes differs from an absolute end time of 09:25. If policy specifies both, the session deadline must take the earlier limit. Evaluate time using trusted server clocks with skew-handling rules; never rely on browser clocks.

## 9. Example production diagnostics request

Suppose an on-call engineer needs to diagnose query latency on the payments database. A server-normalized request might take the following illustrative form; this is not an API specification of any concrete PAM product.

```json
{
  "request_id": "req-00521",
  "request_version": 1,
  "requester_id": "user-oncall-17",
  "beneficiary_id": "user-oncall-17",
  "tenant_id": "tenant-internal",
  "resource_id": "db-payments-prod-01",
  "action": "database.session.open",
  "role_template": "diagnostic-readonly",
  "purpose": "Diagnose query latency",
  "incident_id": "INC-00521",
  "start_not_before": "2026-11-26T09:05:00+07:00",
  "start_before": "2026-11-26T09:15:00+07:00",
  "session_max_seconds": 1200,
  "absolute_access_deadline": "2026-11-26T09:30:00+07:00",
  "max_activations": 1,
  "policy_version": "pam-policy-v7",
  "approval_rule": "service-owner-and-security-oncall"
}
```

Before consenting, the UI clearly displays production status, exact resource ID, read-only role, duration, beneficiary, and incident ID. Approvers need enough context to grasp impact; do not show only a generic title with an approve button.

If both authorized approvers consent and the engineer activates at 09:12, the end deadline is the earlier of 09:32 and 09:30, namely 09:30. If the user attempts activation at 09:16, it is denied even though the absolute access deadline has not yet passed.

Upon receiving the grant, the broker asks the vault or identity service to issue credentials matching the `diagnostic-readonly` template. The database itself must actually restrict read permissions and data scope; a template name does not create technical enforcement on its own. The broker ties the session ID to the request, records activity per policy, and terminates access on time.

If the credential is a shared password retrieved from a vault, design controls against password exposure and post-session reuse. Depending on the system, rotate credentials, revoke temporary privileges, or apply target-side limits. Deleting a grant in the approval service does not invalidate an old password.

## 10. Safe activation and concurrency handling

The gap between approval time and session launch introduces TOCTOU risk: conditions verified earlier may have changed by the time access is used. Dynamic checks must happen close to execution, with clear validity lifetimes.

The following pseudocode illustrates processing boundaries, not complete production code:

```text
activate(grant_ref, activation_key, authenticated_context):
    verify_caller_is_allowed_broker(authenticated_context)
    verify_beneficiary_binding(authenticated_context)
    obtain_current_context_from_authoritative_sources()

    transaction:
        grant = lock_grant(grant_ref)
        verify_request_version_and_decision_state(grant)
        verify_time_window_and_not_revoked(grant)
        verify_current_policy_and_context_are_acceptable(grant)

        previous = find_activation(grant.id, activation_key)
        if previous exists:
            require_same_request_parameters(previous)
            return previous.result_or_pending_state

        require grant.state == AVAILABLE
        require grant.allowed_activations == 1
        create_activation_with_unique_key(activation_key)
        set_grant_state(RESERVED)
        append_audit_and_outbox_event()
    commit

    result = ensure_target_session_for_same_activation()
    record_activation_outcome(result)
    return result
```

A real implementation must specify how context, policy version, and revocation signals are fetched and freshness-checked. Avoid holding database locks while waiting for human approval or long network calls. Context can be fetched beforehand, then bound versions and freshness limits checked inside the transaction; if data changed or is stale, re-evaluate before granting access.

Row locking, conditional updates, or optimistic version checks prevent two brokers from redeeming a single-use grant concurrently. `activation_key` must bind to the same grant, same principal, and same parameters; reusing a key with different content must be rejected. Enforce uniqueness in the datastore itself, not merely via an application read-before-write check.

Calling target systems sits outside local transactions. Brokers need controlled retries, pending-outcome tracking, session reconciliation, and cleanup of leftover access. If a target platform does not support reconcilable session or privilege creation, design appropriate limits and handling workflows before claiming retry safety.

## 11. Notifications, queues, and consistency

Notifications alert approvers to pending work; the approval service's state store remains the authoritative decision source. Emails, chat apps, or queue messages may arrive late, duplicate, or out of order.

A useful implementation pattern is the transactional outbox: update request state, write local audit events, and insert outbound events within one transaction. A separate publisher can retry delivery; consumers deduplicate by event ID or version. This reduces the risk of state changing while events are lost between commit and publish, though it does not automatically make cross-system delivery exactly-once.

Upon receiving an "approved" event, the broker must still verify authoritative state before opening a session. A revocation event might arrive before a delayed stale approval event; monotonically increasing versions and state-transition rules must prevent stale events from resurrecting revoked access.

The UI must also reflect true server state. If a user clicks approve and loses connectivity, retries must return the saved decision or in-progress status. Do not create an extra approver record or add an extra vote simply because the same HTTP request was resent.

## 12. Service outages and emergency access

For standard access paths, if a mandatory condition cannot be verified, do not open new sessions. However, distinguish notification failures from authority-check failures: losing an email relay need not block an already-logged-in user from acting on valid requests in the PAM portal.

| Scenario | Behavior to design |
|---|---|
| Notification delivery fails | Retain request, retry delivery, allow viewing queue via authenticated portal |
| Mandatory policy cannot be verified | Do not grant new access; if caching is used, enforce freshness and scope policies |
| Approver identity or authority unverifiable | Reject new decisions |
| Two approvers act concurrently | Concurrency-controlled updates, recompute conditions from persisted data |
| Decision saved but response lost | Retries return prior result via idempotency key |
| Approved, yet vault fails to issue credential | Record failed or pending activation; reconcile before allowing retry |
| Approval service stops while session is active | PEP and target retain established limits; apply policy rules for re-checks or termination |
| Revoked, yet broker misses event | Rely on state polling or leases per design; include target-side blocking and alerting |

Instant revocation cannot be promised via an asynchronous event alone. Designs must specify detection lag, polling frequency, terminating component, and maximum privilege lifetime on target systems.

Break-glass is a pre-designed emergency path for sustaining operations or recovery when normal paths fail. It needs strong identity, narrow scope and duration, accountable owners, evidence logging, notifications, and post-event review. This path must also be built for the expected outage type; a mechanism wholly dependent on an unreachable approval service will not resolve that outage.

Do not turn every timeout into automatic break-glass. If emergency credentials are used, govern storage, retrieval, and post-use rotation; if emergency JIT privileges are used, prove expiration and cleanup. Exceptions must leave dedicated history—never rewrite history to look "normally approved."

## 13. Approvals for service identities

Humans are not the only consumers of privileged access. Deployment pipelines, backup jobs, or automation tools may also need access to sensitive infrastructure.

For workloads, requests should bind to verified service identity, environment, resource, task scope, and verifiable execution context. If software versions, job IDs, or artifact digests are used as conditions, the server must verify them from trusted sources rather than trusting caller-supplied strings.

For example, a production deployment change is approved by authorized personnel for a specific workload and change window. When the pipeline runs, PAM issues short-lived credentials for that workload, scoped to the right resource; the approver does not receive the pipeline's secret. If the pipeline shifts to a different workload, artifact, or scope outside approved conditions, the system must re-evaluate per policy.

Recurring jobs can use policy-based auto-approval with stable scope, clear owners, and review schedules. Do not force humans to click approve so often that they rubber-stamp requests; nor should a single broad approval serve as permanent administrative access for all future runs.

## 14. Audit evidence and incident response

A useful evidence chain must connect:

```text
Request + version
    -> policy and evaluation context
    -> individual decisions and authority basis
    -> grant and activation attempt
    -> issued credential/lease or JIT access
    -> privileged session and observed actions
    -> expiration, revocation, cleanup, and outcome
```

Each event should include event ID, request ID, request version, acting identity, server-side timestamp, outcome, and reason code. Where relevant, include grant ID, activation ID, session ID, and correlation ID. Content should answer "who approved what" without guessing from generic messages.

The evidence store needs read controls, write controls, retention periods, and protection against unauthorized tampering or deletion. Application server logs that can be altered do not inherently constitute immutable evidence. Combine append-only writes, tamper-evident storage per design, and separation between evidence-store admin and approval-service operation.

Never log secrets, usable tokens, or unnecessary sensitive content. Request justifications and session content may hold sensitive data; enforce data minimization, access controls, and policy-based retention. Video or command recording must also align with protocols and real technical capabilities.

During incident response, investigators must trace from an anomalous session back to the approval decision, then identify other related grants and sessions. Revocation must drive enforcement: block new activations, block or terminate sessions per policy, revoke target-side privileges, and handle potentially exposed credentials. Record both successes and failures of every step.

## 15. Common design pitfalls

| Pitfall | Consequence | Remediation |
|---|---|---|
| Approving a mutable resource label | Privilege used on a different target than approver saw | Use stable IDs, bind versions, and verify mappings |
| Allowing scope edits after approval | Narrow consent turns into broad access | Freeze content; re-approve on changes |
| Checking approvers only in UI | Rules bypassed via direct API calls | Enforce authority and separation of duties server-side |
| Counting clicks instead of distinct identities | One person satisfies multiple votes | Count distinct identities and groups per clear policy |
| Treating a ticket or MFA as sufficient approval | Ignores scope and authority | Use them as prerequisites combined with policy decisions |
| Allowing arbitrary grant reuse | One approval spawns unintended sessions | Bound activation count, use atomic updates and idempotency keys |
| Trusting approval messages without re-checking | Sessions opened from stale or revoked state | Check authoritative state at activation |
| Expiring only inside the approval service | Sessions, tokens, or target privileges persist | Enforce limits at broker and target, reconcile cleanup |
| Letting approval-service admins edit decisions | Self-granting and trail erasure | Separate admin roles, control changes, protect evidence |
| Bulk approving without per-request scope visibility | Approvers miss anomalous requests | Surface risk and concrete scope; restrict bulk actions |

## 16. Design exercise

Design an approval flow for the production database diagnostic request in the scenario above. No real system access is required; describe it with diagrams and decision tables.

1. List the initiator, beneficiary, two approval groups, and conditions disqualifying someone from deciding.
2. Specify resource ID, read-only permission template, activation window, absolute end deadline, and activation count.
3. Diagram request and grant states. Show where content freezes, where policy is re-checked, and where evidence is written.
4. Describe how the session broker redeems the grant, retrieves scoped credentials, and constrains the target session.
5. Handle the case where the activation response is lost after the session was created; specify how to avoid opening a second session on retry.
6. Handle mid-session revocation and loss of connectivity between the broker and approval service.

Self-check your design against these scenarios:

- Requester also belongs to an approval group: conflict rules apply before recording a valid vote.
- User switches from read-only to admin after one vote: the old version cannot grant new access.
- Two brokers redeem the same grant concurrently: only one activation receives usage rights; valid retries with the same key attach to that attempt.
- Stale approval event arrives after revocation event: must not resurrect privilege.
- Session starts near the end deadline: actual deadline obeys all relevant time limits.
- Vault times out after issuing a lease: reconcile and handle the lease rather than assuming nothing was issued.

A complete design must identify the enforcing component for each limit, failure handling when that component breaks, and evidence proving outcomes. That is how an approval service becomes genuine access control in PAM, rather than merely a log of consent clicks.
