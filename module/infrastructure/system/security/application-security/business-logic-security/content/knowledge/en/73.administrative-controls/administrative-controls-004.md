# Administrative emergency path: safe emergency administration paths

## 1. Objectives and scope

An administrative emergency path is a pre-prepared administrative execution path used to respond during severe incidents or when normal administrative paths are unavailable. It encompasses activation conditions, operator authentication, permission scope, execution, monitoring, and ending emergency-privilege use.

This lesson belongs to the **Administrative Controls** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. The focus is protecting business rules under high operational pressure: avoiding bypassed approvals, arbitrary price or ledger edits, acting outside assigned objects, and duplicate execution of a single request.

After this lesson, learners can:

- Classify emergency actions and define permitted conditions of use.
- Design temporary permissions scoped by person, action, tenant, resource, and duration.
- Preserve business invariants when operating through a fallback administrative path.
- Build a verifiable lifecycle for activation, execution, revocation, and review.
- Handle transactions, idempotency, and rollout state in multi-worker systems.
- Test abuse of emergency paths and failures when dependent components suffer outages.

Role names, identifiers, durations, and architectures below are illustrative assumptions for an e-commerce platform. Organizations must decide specific policies matching their own product and operational model.

## 2. Introductory scenario: needing to stop duplicate refunds

The system detects a group of workers at risk of resending refund requests with new deduplication keys. The on-call team wants to suspend sending refund requests for `TENANT-A`, preserve the queue, and reconcile already-sent transactions. At the same time, the normal administrative login service is failing.

An appropriate emergency path must let accountable personnel quickly execute `refund.dispatch.suspend` on the exact processing channel. The system must continue preserving history, distinguish unsent transactions from undetermined-outcome transactions, and record who changed the control state.

Other tasks such as issuing new refunds, changing payout destinations, marking all transactions successful, or deleting duplicate records require separate workflows with corresponding business conditions. They do not become bundled permissions alongside the suspend operation.

Three outcomes must be distinguished in this scenario:

| Outcome | Meaning | Required evidence |
| --- | --- | --- |
| Suspend command accepted | Backend persisted the control decision | Command record, state version, and durable audit |
| Components applied suspension | Dispatching components received and enforced the new policy | Version-based confirmation, worker status, and outbound permission state |
| In-flight transactions clearly handled | Commands that may have reached the provider are tracked | Execution list and reconciliation results |

A successful HTTP response to a suspend request only proves the outcome defined by the API. If the system has only saved the suspend intent, the UI must display "applying" rather than claiming all transactions stopped immediately.

## 3. Classifying actions and activation conditions

### 3.1. Pre-prepared action catalog

An emergency administrative path is easier to control when it provides actions with clear semantics and specific conditions. For example:

| Action category | Example | Illustrative conditions |
| --- | --- | --- |
| Impact containment | Suspend refund dispatching for a channel belonging to one tenant | Signs of duplicate-send bug; preserve pending records |
| Platform admin recovery | Fix misconfigured locked-out login settings | Evidence of lost normal admin path; use prepared fallback identity |
| Configuration rollback | Revert to a verified configuration version | Target version, impact scope, and compatibility known |
| Business data mutation | Create adjustment entries or refunds | Goes through business services, limits, and separate approval |
| Broad-scope operation | Change configuration across multiple tenants or channels | Scope approval, object count limits, and per-item result checks |

Capabilities that edit any table or run arbitrary commands make blast radius hard to prove. For recurring recovery needs, build discrete actions with explicit inputs, preconditions, and postconditions.

Even a containment action can cause damage if abused: suspending payments can disrupt service. Therefore, suspension permissions also require object bounds and observability.

### 3.2. Verifiable activation conditions

Policy must define:

- Which incident types or outage states allow using the emergency path.
- Who can propose, who activates, and who is accountable for monitoring.
- Which actions may be used, maximum scope, and pre-approval conditions.
- Permission duration, renewal conditions, and escalation paths if no approver is available.
- Minimum evidence and how to record it while incident management tools are degraded.

An `emergency=true` field, an HTTP header, or a chat message saying "management agreed" is insufficient to activate permissions. The backend must verify decisions from an authoritative source. An incident ID helps link evidence, but merely knowing an incident ID does not grant access.

## 4. Threat model for the emergency administrative path

Pressure to recover quickly can lead both legitimate staff and attackers to try expanding privileges. Malicious intent, operator mistakes, and system faults must be considered together.

| Threat | How it arises | Required control |
| --- | --- | --- |
| Forged emergency state | Client sends activation parameters itself | Verify grant and incident status from authoritative source |
| Borrowing admin permissions | Authorized person takes requests and acts out of scope | Record real identity; bind actions to granted decision |
| Cross-tenant expansion | Swapping resource IDs in request | Verify tenant–resource ownership and permitted object list |
| Self-granting broad permissions | One person edits policy and creates grants for themselves | Separate policy management from emergency capability use |
| Approving one thing, executing another | Changing action, parameters, or version after approval | Bind approval to normalized content and specific version |
| Permissions outliving the incident | Grant expired in UI while token still carries privileges | Check validity on backend and revoke at execution points |
| Duplicate operations | Client retries after timeout or changes request key | Idempotency, atomic quotas, and business constraints |
| Erased traces | Operator has permission to alter audit store | Separate business write permissions from evidence administration |
| Fallback fails alongside primary | Shared dependency on same IdP, secrets store, or workstation | Dependency analysis and drills for losing each component |
| False-success suspension | A worker on stale config continues sending transactions | Track rollout progress, versions, and remaining send permissions |

Emergency paths can also be abused to cause denial of service. Consequently, the system must record activations, rejections, and changes that degrade service availability.

## 5. Business invariants that must remain protected

### 5.1. Permissions travel with exact objects

Emergency permissions must answer: who, which action, which tenant, which resource, during what window, and under what limits. Broad roles like `ADMIN` fail to capture this scope.

If a grant allows suspending `CHANNEL-12` of `TENANT-A`, the backend must verify that the channel actually belongs to tenant A. Such relationships are read from authoritative data, not merely from client-declared pairs.

### 5.2. Financial data still obeys product rules

A refund still needs a valid funding source, right currency, and remaining limit. In a simple model, the invariant may be:

```text
refunded amount + reserved amount + new refund
    <= refundable amount per transaction ledger
```

Suspending dispatch must not automatically release reservations for undetermined-outcome transactions. Marking a timed-out call as failed and creating a compensating transaction can cause duplicate refunds.

Adjustments or reimbursements must be modeled as business operations with corresponding accounting entries. Editing an old order's price to make numbers "reconcile" breaks transaction history explainability.

### 5.3. Meaningful data changes invalidate old approvals

Authorization decisions must bind to the reviewed action, object, parameters, and conditions. Expanding from one tenant to multiple tenants or switching from suspend to resume requires a new decision per policy.

OWASP advises preserving transaction authorization step order, protecting authorized data, and running pre-execution checks in the [Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html). In this lesson, those principles apply to business-impacting administrative commands.

### 5.4. Resends do not create effects beyond the decision

The same valid request must have a stable identifier. Resending may only return existing status or resume processing of that exact request. Changing request keys must not bypass command limits or expand permissions.

### 5.5. Critical actions remain attributable

It must be possible to link operator, grant, incident, policy version, resource, command, and outcome. These records must survive after the login session ends or the incident closes.

These guarantees depend on real privilege boundaries. An account simultaneously holding privileges to modify runtime code, write directly to the database, and delete audits can bypass application checks. Deployment designs must restrict such privileges and document platform permissions capable of overriding application controls.

## 6. Preparing identities and dependencies before an incident

### 6.1. Distinguishing recovery accounts from incident grants

Two objects require separate management:

| Object | Purpose | Lifecycle |
| --- | --- | --- |
| Prepared platform recovery identity | Enables administrative recovery when primary path fails | May be maintained long-term per platform design |
| Incident emergency grant | Allows one person a bounded set of actions | Short-lived, revocable, checked at use time |

Expiration of an incident grant does not necessarily mean deleting the platform recovery identity. Conversely, an existing fallback identity does not mean operators may invoke any application capability at any time.

Control AC-2(2) in [NIST SP 800-53 Revision 5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf) addresses automatically removing or disabling temporary and emergency accounts after an organization-defined time period. When applying it, distinguish account types and lifecycles accurately; do not infer identical rules for every recovery identity across all products.

### 6.2. Fallback paths must have a clear root of trust

If the normal IdP is down, the fallback path still needs a pre-arranged authentication mechanism, such as an independent identity on the target platform with strong authentication. Do not fall back to trusting a username or IP address declared by the request.

Inventory dependencies for the entire emergency path:

- Identity services, authentication devices, and time sources.
- Secrets stores, signing keys, and procedures to access them.
- Administrative workstations and network routes to target systems.
- Policy stores, grant state, and permission evaluators.
- Audit stores, alerting tools, and coordination communication channels.

[Microsoft Entra documentation on emergency access accounts](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access) illustrates avoiding dependence on failing identity federation, using strong authentication, monitoring activity, and periodically testing accounts. Account and role configurations in that guide apply to Entra; the application model here must be designed for the specific system.

### 6.3. Defining behavior when individual components fail

| Failing component | Behavior to decide beforehand |
| --- | --- |
| Normal IdP | Use registered and tested fallback authentication path |
| Normal approval tool | Use on-call approvers or policy-permitted replacement mechanism |
| Grant state store | Deny grant-requiring actions if validity cannot be verified; only use fallback if explicitly designed |
| Centralized log collector | Persist durable audits in fallback store and sync per policy |
| Business database | Do not claim data mutated without commit; consider prepared containment measures at other layers |
| Payment provider | Track undetermined requests; keep deduplication and reconciliation |

An offline authorization mechanism, if needed, must define trusted signing sources, scope, duration, replay protection, and revocation handling. Never invent an offline mode mid-incident and treat requests with arbitrary signatures as valid.

## 7. Issuing bounded emergency grants

### 7.1. Illustrative grant contents

A grant is an authorization decision record from an authoritative source. Clients may pass a grant ID by reference, but must not dictate grant contents.

```json
{
  "grantId": "EGR-027",
  "incidentId": "INC-2026-1122-07",
  "subjectStaffId": "STAFF-17",
  "tenantIds": ["TENANT-A"],
  "resourceIds": ["CHANNEL-12"],
  "actions": ["refund.dispatch.suspend"],
  "approvedPayloadDigest": "SERVER_COMPUTED_DIGEST",
  "maxNewCommands": 1,
  "notBefore": "2026-11-22T10:00:00Z",
  "expiresAt": "2026-11-22T10:15:00Z",
  "policyVersion": "emergency-policy-8",
  "state": "ACTIVE"
}
```

The 15-minute duration and one-command limit are illustrative only. The backend uses a trusted clock and checks `notBefore <= now < expiresAt`. Never use browser-submitted time.

The digest must be generated from the action and normalized data, including critical fields such as tenant, resource, and preconditions. The backend compares against the digest from a protected record; comparing two hashes both supplied by the client provides no guarantee.

### 7.2. Separating proposal, authorization, and execution permissions

Normal policy for high-risk operations may require an approver independent of the proposer. Independence should rely on staff identity, preventing two accounts belonging to the same person from approving each other.

For certain pre-defined impact-containment actions, policy may allow on-call staff to activate first and undergo independent review afterward. An example is suspending a channel exhibiting error risks, with specific scope and a mandated review deadline.

This exception must be pre-built into the action catalog. It does not automatically apply to new refunds, changing recipients, or editing ledgers. If an action requires prior approval and no authorized approver is available, escalate to a defined fallback path or continue permitted containment measures.

Grant users must not expand the capability catalog, change policies, or increase their own grant's limits. Changing emergency policy is itself a sensitive administrative action needing separate controls.

## 8. Lifecycle of activation, revocation, and closure

The following state machine describes an incident grant, not a platform recovery identity:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Policy decision
    REQUESTED --> REJECTED: Conditions not met
    APPROVED --> ACTIVE: Authenticate and activate
    APPROVED --> EXPIRED: Expired before activation
    APPROVED --> REVOKED: Revoked before activation
    ACTIVE --> REVOKED: Proactively revoked
    ACTIVE --> EXPIRED: Permission deadline reached
    REVOKED --> CLOSED: Access block verified and review completed
    EXPIRED --> CLOSED: Access block verified and review completed
    REJECTED --> [*]
    CLOSED --> [*]
```

If policy permits directly activating a containment action pre-approved at the policy level, the system still must record the basis of that decision. Never fabricate a dummy approver to make data resemble a normal flow.

An activation workflow may include:

1. Identify the incident and minimum action required.
2. Authenticate the operator through a still-trusted path.
3. Verify activation authority and corresponding approval decision.
4. Capture content, scope, and preconditions of the action.
5. Create a short-lived grant, write audit logs, and emit monitoring signals.
6. Permit execution via authorization checkpoints at the target service.

Renewal requires a new decision or new grant version per policy; do not automatically add time whenever an operator sends a request. An expired grant must not be revived merely by changing the client clock.

Marking `REVOKED` in a central store is only part of revocation. Permission caches, issued tokens, login sessions, and already-accepted background tasks must be accounted for. `CLOSED` is only used once revocation behavior has been verified within the system's guarantee boundaries and review obligations are complete.

## 9. Execution architecture: checking permissions near the resource

An illustrative architecture:

```mermaid
flowchart TD
    A[Authenticated operator] --> B[Emergency Admin API]
    B --> C[Verify identity, grant, and scope]
    C --> D[Business control service]
    D --> E[(Grant, command, control state, audit, and outbox)]
    E --> F[Workers applying versioned config]
    F --> G[Transaction dispatch points]
    G --> H[Payment provider]
    G --> I[Rollout state and in-flight transactions]
    E --> J[Monitoring and independent review]
```

The emergency API may use a fallback authentication path, but the target service must still verify the grant, object relationships, and business preconditions. Placing checks only in the UI or gateway can leave internal call paths exposed.

The execution point must receive the initiator's identity from a trusted context. In service-to-service calls, record both workload identity and the real staff member. Never use client-asserted `actorId`, `role`, or `approvedBy` as the basis for authorization.

A service account must also be scoped by action and resource. Network-level access restrictions on emergency endpoints narrow the attack surface, but do not replace business checks.

If signed tokens carry grants, verify issuer, audience, expiration, and claims. When immediate revocation at command acceptance is required, check authoritative grant state or use a provably equivalent revocation mechanism. An unexpired token does not guarantee the grant is still usable.

## 10. Transactions and idempotency at command acceptance

### 10.1. Changes that must stay together

For the suspend command in the example, a short transaction must bind:

- Verifying the grant is valid and in scope.
- Verifying authorized content and current resource version.
- Consuming the grant's command-creation quota.
- Saving a unique command per request identifier.
- Updating desired control state and incrementing version.
- Persisting audit along with the outbox event to apply the change.

Do not hold a transaction open while waiting minutes for an approver. Approvals and grants must be saved beforehand; the command-acceptance transaction simply re-reads and checks current state.

### 10.2. Java pseudocode

The snippet below illustrates responsibilities, not a standalone runnable program. Repository functions, locks, quotas, and uniqueness must have matching database implementations.

```java
CommandReceipt acceptSuspend(
        UUID grantId,
        SuspendRequest request,
        StaffPrincipal actor) {

    return transactions.required(() -> {
        // Apply consistent lock ordering across all related flows.
        EmergencyContext ctx = repository.lockGrantAndChannel(
                grantId, request.channelId());
        Instant now = clock.instant();

        authorization.requireActiveEmergencyScope(
                actor, ctx, "refund.dispatch.suspend", now);

        ActionPayload payload = canonicalizeOnServer(ctx, request);
        ctx.grant().requireApprovedPayload(payload);

        Command previous = commands.findByRequestId(
                ctx.grant().id(), request.requestId());
        if (previous != null) {
            previous.requireSamePayload(payload);
            return previous.currentReceipt();
        }

        ctx.channel().requireVersion(request.expectedVersion());
        domainRules.requireSuspendAllowed(ctx);
        ctx.grant().consumeNewCommandQuota(1);

        long nextVersion = ctx.channel().requestSuspension();
        Command command = commands.createUnique(
                ctx.grant(), request.requestId(), payload, nextVersion);

        audit.appendEmergencyCommandAccepted(actor, ctx, command, now);
        outbox.appendControlStateChanged(ctx.channel(), command);

        return CommandReceipt.accepted(command.id(), nextVersion);
    });
}
```

Key points to understand:

- `request.channelId()` is untrusted input. After loading data, authorization checks must verify tenant, resource, and grantee relationships.
- Same `requestId` with different content must be rejected. The unique key can be `(grant_id, request_id)` for this model.
- The grant is locked or quota updated conditionally so two requests with different IDs cannot jointly exceed `maxNewCommands`.
- Version checks prevent acting on decisions based on changed resource state. Version conflicts require re-evaluation rather than silently patching preconditions and executing.
- Audit and outbox commit together with command and control state in the illustrative architecture.

The pseudocode checks the grant before returning an old command. Once the grant expires, operators can use a status-viewing endpoint with separate read permissions; viewing results does not re-grant execution privileges.

If the transaction rolls back, quota and state changes must also roll back. When retrying due to contention or transaction failure, re-run checks against the new state. Never rely on quota checked during a failed attempt as the basis for the next attempt.

### 10.3. Separating durable intent from external processing

An outbox ensures intent to apply changes is stored alongside internal state. Workers may receive events multiple times, so they must handle duplicate deliveries safely.

Configuration events should carry resource ID and control version. If version 43 is already applied, a late duplicate configuration event for version 42 must not overwrite the newer state. This rule applies to the designed configuration flow; do not arbitrarily discard financial transaction outcome events merely because they arrive late.

## 11. Suspension in distributed systems and in-flight transactions

### 11.1. Defining the suspension boundary

Flipping a flag in a database does not prove every worker has stopped. Workers may have cached old config, already received dispatch leases, or be awaiting responses from the provider.

A model should distinguish:

| Attribute | Example | Meaning |
| --- | --- | --- |
| Desired state | `SUSPENDED` | New policy requires stopping issuance of new send permissions |
| Control version | `42` | Identifies the latest change |
| Applying state | `APPLYING` | Insufficient confirmations from relevant components |
| Applied state | `SUSPENDED_CONFIRMED` | Proven new sends are blocked per system definition |
| Undetermined transactions | Execution list | Still require reconciliation even after new sends are blocked |

At suspend acceptance, the system can block issuing new send permissions via an atomic coordination mechanism. Sends accepted before that boundary still need tracking. Completing after the suspension point does not by itself prove the policy was ignored.

If the business requires zero dispatches after a confirmation point, a strong outbound control point and evidence that all senders are blocked or their leases expired are needed. Checking a flag right before a network call can still suffer a race between check and send.

### 11.2. Unreachable workers do not count as confirmed

If a worker is network-partitioned yet still able to reach the provider, receiving no signal from that worker does not prove it stopped. The system must maintain an unconfirmed state and apply pre-prepared additional containment measures if needed.

Measures may include controls at a centralized egress gateway, revoking send credentials, or scoped egress blocking. Feasibility and guarantees depend on architecture and must be verified before promising an absolute stop time.

### 11.3. Handling undetermined transactions

A request that reached the provider with a lost response must be reconciled by execution or stable reference. Never generate a new idempotency key to "retry to be sure." If the provider offers deduplication, understand its scope and key retention period.

Do not delete queues or history just to turn dashboards green. Keep lists of unsent commands, potentially sent executions, and confirmed transactions. Releasing reservations, recording refunds, or creating adjusting entries must follow authoritative outcomes.

## 12. Expired permissions, persistent effects, and service recovery

Emergency permissions and command effects have different lifecycles. If a grant expires at 10:15 while the refund channel remains suspended for investigation, the system must maintain the suspended state per policy. Expiring operator access must not automatically resume sending.

Auto-expiration of effects, if any, must be an explicitly reviewed part of a specific action. For loss-prevention measures in the example, do not default to re-enabling solely because the grant window ended.

Recovery requires a separate conditional command:

1. Verify the root cause is resolved or sufficiently effective controls are in place.
2. Identify undetermined transactions and how tracking continues.
3. Check current configuration version and active worker inventory.
4. Approve `refund.dispatch.resume` for the exact scope.
5. Re-open under controlled scope, observe results, and expand if criteria are met.

A grant holding only `refund.dispatch.suspend` must not be broadened into `resume` permission. Likewise, permission to restore a configuration does not implicitly include bulk refunding.

When reverting configuration, check current version to avoid overwriting a valid subsequent change. Once an external transaction has produced effects, an internal database rollback cannot undo that transaction. Appropriate business compensation or reconciliation is required.

## 13. Auditing, monitoring, and effective revocation

### 13.1. Minimum audit events

Record events for permission proposal, authorization decision, activation, execution, rejection, renewal, revocation, expiration, and review. For commands, record both acceptance and rollout outcome.

Simulated example:

```json
{
  "eventType": "EMERGENCY_COMMAND_ACCEPTED",
  "occurredAt": "2026-11-22T10:02:00Z",
  "incidentId": "INC-2026-1122-07",
  "grantId": "EGR-027",
  "actorStaffId": "STAFF-17",
  "workloadId": "ADMIN-CONTROL-SERVICE",
  "tenantId": "TENANT-A",
  "resourceId": "CHANNEL-12",
  "action": "refund.dispatch.suspend",
  "commandId": "ECMD-91",
  "controlVersionBefore": 41,
  "controlVersionAfter": 42,
  "policyVersion": "emergency-policy-8",
  "outcome": "ACCEPTED",
  "correlationId": "CORR-902"
}
```

Never write passwords, private keys, access tokens, or full sensitive payloads into audits. Evidence references should have separate access controls. Free-form inputs such as reason fields must be normalized and handled safely when writing or rendering.

Audits must be protected from modification or deletion by emergency-capability users. If the design writes to a durable local store before forwarding to a central system, monitor forwarding delays or outages.

In the illustrative architecture, if mandatory auditing fails to persist alongside a command, the acceptance transaction fails. Losing connectivity to central analytics may be handled differently if local auditing remains durable. This behavior must be decided upfront for each action type.

Rejection events must not sit solely inside a transaction that subsequently rolls back. A dedicated persistence path is needed to retain evidence of attempts using out-of-scope or expired grants.

### 13.2. Accountable alerting

Signals to monitor can include:

- Every use of a recovery identity or activation of an emergency grant.
- Changes to capability catalogs, durations, limits, or grant-issuance policies.
- Out-of-scope, post-expiration, or anomalous-context grant usage.
- Stuck rollout state, unconfirmed workers, or prolonged undetermined transactions.
- Halted audit writes or permission changes on the evidence store.

Emergency-permission users should not be able to disable all monitoring of their own activity. When the primary alert channel fails, coordinators should use a backup channel and complete reconciliation once the primary recovers.

### 13.3. Ending privilege use

Closure procedures must inventory and revoke issued grants, sessions, or temporary credentials. Verify that execution points received the revocation state or reached expiration per designed guarantees.

For already-accepted background tasks, explicitly decide whether to continue, stop, or reconcile. Do not assume revoking a grant cancels a transaction already sent externally.

If secrets were exposed or retrieved under a rotate-after-use mechanism, rotate them and update stores per procedure. Platform recovery identities must stay ready per design, with clear owners and periodic testing.

## 14. Testing abuse scenarios and dependency failures

The tests below are intended for controlled environments with simulated data. Inspect committed data, quotas, outboxes, audits, workers, and provider mocks; HTTP codes alone cannot prove business correctness.

| Scenario | Result to prove |
| --- | --- |
| Sending `emergency=true` without a grant | Gains no extra permission; no command accepted |
| Using another staff member's grant | Rejected by authenticated identity |
| Swapping resource to another tenant | Backend blocks invalid object relationship, leaks no out-of-scope data |
| Using suspend permission to invoke resume | Rejected because action differs from granted action |
| Changing parameters or version post-approval | Authorized content no longer matches; requires re-review |
| Calling before `notBefore` or exactly at `expiresAt` | Permission is not treated as valid |
| Revoking grant while client holds valid token | New requests obey revocation status at designed checkpoint |
| Resending same request and same content | Returns existing command; does not consume quota twice |
| Same request ID, different content | Content conflict rejected |
| Two request IDs competing for one command quota | At most one new command commits |
| Two admins operating on same channel version | Conflict detected; decision not overwritten by stale state |
| Transaction fails after deducting quota | Quota, command, state, and outbox do not partially commit |
| Stale config event arrives after newer event | Newer control state is preserved |
| One worker has not received suspension | UI does not claim full stop without evidence |
| Unreachable worker still holding send rights | System keeps unconfirmed state and triggers appropriate handling |
| Provider processes request but response lost | Track same execution and reconcile; no duplicate compensating transaction |
| Grant expires while channel is suspended | Does not auto-resume solely because grant expired |
| Central log collector down while local audit writes | Matches fallback policy and tracks backlog |
| Mandatory audit cannot be saved | Command does not commit in illustrative architecture |
| Normal IdP and approval tool both down | Fallback operates within prepared scope; conditions not relaxed |

For concurrency testing, use synchronization points to create genuine contention and verify post-commit postconditions. For timeout testing, distinguish unsent requests from sent requests with lost responses.

Periodic drills should cover fallback login, activating a harmless capability within test scope, checking audits/alerts, revoking, and verifying zero remaining permissions. Document unexpected dependencies such as a secrets store requiring login via the very IdP simulated as down.

## 15. Runbook for one emergency path usage

1. **Confirm the incident:** record impact, coordinator, resource scope, and why normal paths cannot serve.
2. **Select the minimal action:** prefer pre-defined capabilities with verifiable preconditions and outcomes.
3. **Authenticate and authorize:** use a still-trusted root of trust, deciding per policy with explicit duration and limits.
4. **Accept command:** check grant, scope, content, version, and quota in a transaction; save audit and outbox.
5. **Verify rollout:** monitor each component, remaining send permissions, and the list of in-flight transactions.
6. **Maintain reconciliation:** retain evidence, execution IDs, and reserved limits for undetermined outcomes.
7. **Controlled recovery:** use a new decision for resuming or reverting; verify current version and real impact.
8. **Revoke and review:** verify permissions ended, inventory impact, reconcile audits, and update procedures for any gaps found.

Useful operational metrics include time from detection to impact containment, time to full rollout confirmation, unconfirmed worker count, transactions awaiting reconciliation, grants awaiting revocation verification, and privilege usages pending completed review.

An incident handling cycle is only considered complete per defined criteria when access permissions, control states, and all related transactions have accountable owners and tracking evidence. Silencing an alert or closing an incident ticket does not replace verifying those outcomes.
