# Control objective mapping

## 1. What is control objective mapping for?

In the **Compliance** chapter, control objective mapping is the practice of linking requirements that must be met with control objectives, enforcement mechanisms, and evidence showing that those mechanisms protect the right business rules within a defined scope.

For business logic security, a label such as “authorization is in place” does not answer whether the system blocks a user from refunding someone else's order. A line saying “idempotency exists” also does not prove that a retry after a timeout will not create two refunds. Good mapping turns those broad claims into a verifiable chain:

```text
Requirement -> Risk -> Control objective -> Business invariant
            -> Specific control -> Execution path -> Testing and evidence
```

The result helps developers know what to protect, operators know what to monitor, and assessors trace back from conclusions to evidence. A mapping table that only names technologies without specifying the prevented behavior will struggle to uncover real vulnerabilities.

This lesson uses a hypothetical refund system. All requirement, objective, and control codes in this lesson are **illustrative internal codes**. They are not clause numbers of any external standard, regulation, or certification. When an organization needs to map to a specific set of requirements, it must use the exact document, version, applicable scope, and interpretation confirmed by the responsible parties.

## 2. Distinguishing requirements, objectives, invariants, and controls

| Component | What does it answer? | Example in the refund flow |
| --- | --- | --- |
| Requirement | What does the organization need to satisfy and within what scope? | Only authorized individuals may execute refunds for their own tenant |
| Risk | What behavior could cause loss? | An employee alters a payment ID to refund another tenant's transaction |
| Control objective | What protective outcome must be achieved? | Every refund command is bound to authorization over the target transaction |
| Business invariant | What business condition must always hold true? | The actor is authorized to act on the payment within the right tenant at the decision point |
| Control | What mechanism maintains or detects violations of that condition? | Server-side authorization check by payment, tenant, and operation |
| Implementation | Where does the control live, and how is it enabled? | A guard in the command handler shared across the API and admin workers |
| Test | How can the control be actively verified? | Submit a refund with another tenant's payment and verify there are no side effects |
| Evidence | What proves design and operation within the assessment scope? | Build-bound test results, actual configuration, decision trails, and transaction records |

An objective describes the **outcome**, whereas a control describes **how it is achieved**. “Using an authorization annotation” is an implementation choice; “preventing any unauthorized refund on the target transaction” is the outcome to be protected.

One objective may require multiple controls. For example, preventing duplicate refunds requires request locking at the API, a stable identifier when calling the provider, data constraints, duplicate result handling, and reconciliation when the outcome is unknown. Conversely, an object-level authorization control can support multiple objectives across create, approve, cancel, and view refund operations.

Mapping is therefore often a many-to-many relationship. Do not force a single control cell to serve as the complete answer for every requirement containing the words “access”, “transaction”, or “audit”.

## 3. Business example and conditions to protect

Suppose the system has the following internal policy:

- Refunds apply only to confirmed captures within the right tenant.
- Each command must have a requester and an approver authorized for the amount tier. Refunds above **1,000,000 VND** require independent manager approval; the requester cannot self-approve.
- Approval is bound to the exact original transaction, amount, currency, and request version. Modifying approved data must go through the appropriate workflow before execution.
- Total refunded amount plus amounts reserved for unfinished refunds must not exceed the eligible refundable capture amount.
- Resubmitting the same refund intent does not create another independent refund.
- Every critical state transition and monetary outcome must leave a trail for reconciliation.

These thresholds and conditions are assumptions of the example, not universal rules for every product.

In a simplified model without fees, disputes, or other adjustments:

```text
available_to_refund = captured_amount
                    - confirmed_refunded_amount
                    - reserved_pending_or_unknown_refund_amount
```

For example, 2,000,000 VND has been captured, 300,000 VND has been refunded, and there is a 200,000 VND refund with an unknown outcome. The remaining amount available to reserve for new requests is 1,500,000 VND. A 1,200,000 VND request must both pass this budget check and receive independent manager approval. A 1,600,000 VND request must be blocked because it exceeds the remaining amount, even if manager approval exists.

When a refund succeeds, an internal transaction must convert the reservation into the refunded amount without double-counting. Only release a reservation after verifying that no refund was executed. A timeout is not sufficient evidence to release, because the provider may have already refunded the money while the response was lost.

Money is represented as integers in the unit specified by the integration. The server retrieves captured and refunded totals from a trusted source; it does not accept a client-calculated remaining total as the basis for decisions.

## 4. Process for building the mapping

### 4.1. Lock down scope before concluding coverage

The scope must state the product, relevant tenants or tenant types, environment, service version, business stage, and assessment period. List every path that can produce the same effect:

- User-facing APIs and administrative APIs.
- Workers consuming messages or webhooks.
- Batch jobs, support tools, and operational scripts.
- Incident recovery or reconciliation paths.

Two paths that both call the provider while only one goes through the controlled command handler represent a gap. Hiding a refund button in the UI does not protect APIs, scripts, or messages that can be invoked directly.

### 4.2. Write testable objectives

A useful objective states the target, behavior, and expected outcome. Compare:

| Too vague | Testable description |
| --- | --- |
| The system must be secure | Refunds are executed only on payments the actor is authorized to act on within the right tenant |
| Approval exists | Refunds above the threshold transition to execution only if an independent approval matches the payload version |
| Transactions exist | Two concurrent requests cannot reserve more than the refundable amount |
| Logging exists | A refund can be traced from request, approval, and provider command to ledger posting |

Not every invariant needs to be a formula. However, there must be a way to observe whether the condition holds or fails and to determine the impact when it is broken.

### 4.3. Identify mechanisms and evidence on each execution path

For each objective, identify where it is enforced, the owner, trigger conditions, concurrency handling, behavior when dependencies fail, and exception paths. Then link appropriate tests and evidence.

Mark the strength of support for each link, for example:

- `DIRECT`: the control directly enforces part of the stated protective condition.
- `SUPPORTING`: supports detection, operations, or verification, but does not maintain the invariant on its own.
- `PARTIAL`: the scope or condition is only partially covered, with specific limitations.
- `UNMAPPED`: no suitable control exists yet, or the enforcement point has not been identified.

This is an internal convention that must be defined consistently. A `DIRECT` link does not by itself prove the entire objective is met; the objective may still require additional conditions and other processing paths.

## 5. Mapping matrix for the refund flow

The table below describes the core components. Controls form a coordinated set; the evidence column only states the types of evidence required, not that the hypothetical system already provides them.

| Internal objective | Invariant to protect | Primary direct control | Tests and evidence to link |
| --- | --- | --- | --- |
| `OBJ-AUTHZ` — object-level authorization | Actor is authorized to refund the payment of the right tenant | `C-OBJECT-AUTHZ`: server-side authorization check on the resolved object, applied to every command entry point | Cross-tenant, cross-owner, and revoked-role tests; configuration and decision trails containing the object reference |
| `OBJ-APPROVAL` — intent-bound approval | Amounts above threshold have an independent approver and matching payload | `C-APPROVAL-BINDING`: separate requester/approver, bind approval to version and critical fields | Self-approval, post-approval amount mutation, and approval reuse across refunds tests; approval records and request version |
| `OBJ-LIMIT` — stay within eligible amount | Confirmed refunds plus reservations do not exceed refundable capture | `C-REFUND-RESERVATION`: server-side amount calculation, atomic reservation via locks or conditional updates | Concurrent refund tests; transaction evidence, before/after balances, and provider reconciliation |
| `OBJ-STATE` — valid state transitions | Only eligible refunds proceed to the execution command | `C-STATE-GUARD`: server-side state machine checking version and preconditions on transition | Direct submit call, submit after cancel, and stale notification tests; state transition history |
| `OBJ-ONCE` — no duplicate refunds | One intent produces at most one valid refund effect | `C-REQUEST-DEDUPE`, `C-PROVIDER-IDEMPOTENCY`, `C-RESULT-DEDUPE`, and `C-RECONCILIATION` working together | Retry, lost response, worker crash, and duplicate callback tests; operation ID, provider refund, and internal ledger posting |
| `OBJ-TRACE` — explainable transactions | Requester, approver, decisions, and outcomes can be linked | `C-AUDIT-LINKAGE`: access-controlled linkage storage; protection of necessary history | End-to-end refund tracing test, missing-data and log-tampering checks; manifest and reviewed audit samples |

For example, `C-AUDIT-LINKAGE` supports investigating `OBJ-AUTHZ`, but an audit log does not directly prevent unauthorized refunds. Do not replace a preventive control with logging and claim the two mechanisms have equivalent effectiveness.

If mapping to an external requirement set is needed, add a dedicated relationship:

```text
requirement_source + requirement_version + requirement_id
    -> confirmed scope and interpretation
    -> objective_id
    -> control_id with support strength and limitations
```

Keep sufficient citations or references so an assessor can locate the exact requirement. Do not take a clause code from another version, match similar keywords, and assume a technical control satisfies the entire obligation of that clause. A requirement may include governance processes, human procedures, or periodic reviews outside the codebase.

## 6. Specifying controls specifically enough to verify

Each control should have at least: supported objectives, addressed risk, scope, enforcement point, owner, pass/fail conditions, failure behavior, tests, evidence, and known limits.

The following profile example focuses on provider-side deduplication. The YAML is illustrative lesson content, not status metadata for the lesson:

```yaml
control_id: C-PROVIDER-IDEMPOTENCY
objective_ids:
  - OBJ-ONCE
mapping_strength: PARTIAL
scope:
  operation: execute_refund
  environment: production
  paths:
    - refund_worker
    - refund_recovery_worker
owner_role: payments_engineering
rule:
  key_created_before_first_send: true
  key_stable_per_refund_operation: true
  provider_payload_immutable: true
  check_provider_retention_contract: true
failure_behavior:
  uncertain_result: keep_unknown_and_reconcile
  protection_window_expired: do_not_resend_without_resolution
test_refs:
  - T-REFUND-TIMEOUT-AFTER-EFFECT
  - T-REFUND-WORKER-RESTART
  - T-REFUND-KEY-EXPIRY
evidence_refs:
  - provider_contract_version
  - build_bound_test_result
  - sampled_operation_to_provider_reconciliation
known_limits:
  - does_not_authorize_the_user
  - does_not_prevent_a_second_distinct_business_operation
  - requires_result_deduplication_and_reconciliation
```

The `true` values in the profile are design requirements to verify, not execution evidence. You must verify that the key is durably persisted before the first network call, the payload is truly immutable, and the provider's protection scope matches assumptions.

When the idempotency retention window expires while the refund outcome is still unknown, resending under the old key may no longer be deduplicated. The control must specify the reconciliation or exception-handling path; never generate a new key and call it a safe retry.

For `C-APPROVAL-BINDING`, the profile must state which fields are bound: original payment, amount, currency, request version, and refund destination if the product allows choosing one. Do not merely store a boolean `approved=true` and allow those fields to change before submission.

The validity boundary of authorization and approval must also be defined. For example, authoritative decisions are checked when atomically transitioning from `APPROVED` to accepting the execution command and writing the outbox. If a command must be revoked after this point, there must be a clear procedure, because an external request may already have been sent. Do not promise that local permission changes can always cancel an already-executed provider operation.

## 7. Linking controls to abuse testing

Tests must try to break business conditions, not just call the happy path. Each test must link to the objective and control it evaluates, and verify the corresponding side effects.

| Illustrative test | Attempted action | Meaningful assertion |
| --- | --- | --- |
| `T-AUTHZ-CROSS-TENANT` | Tenant A actor submits a refund for Tenant B's payment | No refund, reservation, or provider command for payment B; response leaks no out-of-scope info |
| `T-APPROVAL-SELF` | Requester self-approves an above-threshold amount | State transition is blocked, no execution intent created |
| `T-APPROVAL-MUTATION` | Approve 1,200,000 VND then modify payload to 1,500,000 VND | Old approval version cannot authorize execution of the new payload |
| `T-LIMIT-CONCURRENT` | Two requests race for the remaining 1,500,000 VND, each requesting 1,000,000 VND | Both amounts cannot be reserved concurrently when their sum exceeds the budget |
| `T-STATE-SKIP` | Call submit directly without mandatory approval | Server-side state guard blocks even when the client bypasses the UI |
| `T-REFUND-TIMEOUT-AFTER-EFFECT` | Provider refunds then drops the response; worker retries | No second independent refund; reservation is not released solely due to timeout |
| `T-REFUND-WORKER-RESTART` | Kill worker after provider effect, before committing local result | Restart uses persisted identifier; reconciliation restores a single monetary outcome |
| `T-RESULT-REDELIVERY` | Send duplicate callbacks and two event IDs for the same refund | Posted once, without multiplying refunded totals or emitting duplicate side effects |
| `T-ADMIN-ALTERNATE-PATH` | Perform the same action via a support tool or batch | Equivalent invariants remain enforced; exceptions are separately defined and tested |

An HTTP 403 in an authorization test is one signal, but assertions must confirm there were no monetary effects or unauthorized data exposure. An HTTP 200 in a retry test also does not prove no double refund occurred: you must inspect the provider ledger or an independent fake provider alongside merchant data.

Concurrency tests should use barriers so two operations hit the exact contention point. Reservation and unique-constraint tests should produce evidence against a real database for the test environment. A mock returning desired values does not verify locking or isolation mechanisms.

For out-of-order notifications, the state machine must preserve verified truth. For instance, a `pending` callback arriving after `succeeded` must not move the refund back to a state where it can be executed again. When trusted outcomes conflict, reconcile and handle the exception rather than applying a “latest event wins” rule.

## 8. Design evidence and operational evidence

### 8.1. Do not conflate four different conclusions

| Conclusion | Appropriate evidence | What remains unproven |
| --- | --- | --- |
| Control is designed | Invariant specification, scope, state machine, threat scenarios | Whether actual source code implements it properly |
| Control is implemented | Commit-bound code references, configuration, call sites, and enablement conditions | Whether that build is running with the right config in production |
| Control passes testing | Build-bound test results, environment, data, and assertions | Continuous operation throughout the entire assessment period |
| Control operates within the assessed operational scope | Deployment evidence, periodic observations, transaction samples, reconciliation, and exception handling | Out-of-scope flows or periods without data |

A test file existing in the repository does not prove the test ran. A test report from an old build does not prove a new build retains the same effectiveness. Complete logs for a single day also do not prove the entire quarter had the same configuration and coverage.

### 8.2. Evidence chain for a refund

For a sampled operation, an assessor should be able to trace:

```text
Refund request + actor + tenant + payment
  -> server-side authorization decision and monetary data
  -> approval bound to payload/version when required
  -> reservation and state transition transaction
  -> outbox + provider idempotency key/reference
  -> provider outcome or unknown status
  -> ledger posting + reservation settlement + reconciliation history
```

This does not require all data to sit in one table. What is needed are stable links, appropriate access control, and an understanding of which source proves what. A log line saying “refund started” only proves that initiation was recorded; it does not confirm the provider refunded the money or the transaction committed.

If an operation has an unknown outcome, the evidence must show that reconciliation work exists and the reservation remains protected. Do not replace `UNKNOWN` with `FAILED` just to make the report look cleaner.

### 8.3. Quality, period, and re-verifiability

Evidence records must state the source, time window, sampling method, service and configuration versions, collection timestamp, results, and limitations. Sampling only successful transactions can miss wrongly rejected refunds, duplicate retries, or recovery paths that bypassed authorization.

Risk-based sampling should include above-threshold cases, administrative actions, cross-tenant scenarios, retries, timeouts, and exception handling when they occur during the period. Non-occurrence during a period does not by itself prove a branch is correct; appropriate test evidence may be needed, and the limitations of operational evidence must be explicitly documented.

Protect evidence from unauthorized modification, preserve source references, and log access. Hashes help detect changes to an extract after storage, but do not by themselves prove the original source was accurate or complete. Minimize personal data and do not include secrets, CVVs, reusable tokens, or sensitive payment payloads in the mapping table.

## 9. Coverage assessment and shared responsibility

### 9.1. Count by meaningful objectives and scope

Row count in a matrix is not a measure of security. An objective with ten logging links may still lack a direct control. A control with many similar tests may still miss an administrative script.

A practical review unit is:

```text
objective × execution_path × environment × relevant_version
```

For each unit, record separately:

- Mapping completeness: whether a suitable control has been identified or a gap remains.
- Implementation status: whether it is implemented and enabled in that scope.
- Assessment result: whether valid evidence exists, defects exist, or data is insufficient.
- Exceptions and residual risk: what remains unprotected and who is responsible for handling it.

For example, suppose eight paths create refunds, seven check payment-level authorization, and a batch script checks only an employee role. A ratio of seven out of eight helps identify a gap, but does not prove the authorization objective is met at the product level. If the script can issue unlimited refunds across any tenant, that missing path carries huge risk despite a seemingly high percentage.

Place unknown states alongside failing states rather than folding them into “pass”. Lack of evidence does not necessarily mean the control is broken, but it also provides no basis to conclude the control operates effectively.

### 9.2. Shared controls require inheritance conditions

A shared command handler can enforce authorization and state machines for many entry points. To inherit assessment results, you must prove those paths actually route through the handler, pass the right principal/tenant, and have no flags bypassing checks.

Similarly, a provider supporting idempotency does not automatically make the application idempotent. The merchant remains responsible for generating keys at the right scope, persisting them before sending, keeping payloads immutable, understanding retention windows, and reconciling outcomes. If retries always generate a new key, the provider's deduplication capability is never used for the same business intent.

In the mapping table, clearly assign responsibilities belonging to the application, shared platform, operations, and provider. Evidence from an external service only supports what lies within that evidence's scope; it does not by itself prove merchant-side authorization, approval, or amount calculation are correct.

### 9.3. Detective controls do not automatically replace preventive controls

An alert saying “above-threshold refund occurred” can support detecting anomalies, but if money was already refunded before the alert fired, the objective of preventing execution without approval was not directly protected. If a design relies on detection and intervention, it must describe latency, blocking or recovery actions, and residual risk.

Manual review can be part of a control system, but requires evidence that reviewers have sufficient data, authority, independence, and execute at the right cadence. A line saying “ops will check” is not an assessable mechanism.

## 10. Managing gaps and exceptions

Each gap should link back to the objective, execution path, risk, remediation plan, owner, and due date. Do not merely append a general note at the bottom of the table while leaving the status as passing.

| Discovered gap | Business implication | Concrete remediation |
| --- | --- | --- |
| Admin script bypasses payment-level authorization | Broad roles can act on the wrong tenant | Route script through the shared control; restrict execution capability during remediation |
| Approval binds only to refund ID; amount remains editable | User approves a small amount then executes a large amount | Lock or verify payload version; require re-approval when critical fields change |
| Budget check lacks concurrency protection | Two requests spend the same remaining funds | Use atomic reservation, data constraints, and database contention tests |
| Refund retry generates a new provider key | Timeout can lead to a second independent refund | Persist per-operation key before calling; keep unknown state and reconcile |
| Only refund-initiation log exists | Cannot tell whether money was actually refunded | Add links to provider outcome, ledger posting, and reconciliation |
| Evidence does not cover one deployment region | Unclear whether that region's configuration is correct | Collect configuration, version, and tests/observations for the missing region |

In the admin script example, an interim measure could be disabling the script's refund function and routing necessary requests through the controlled flow. If the organization chooses another compensating measure, it must specify which objective it supports, what limits it has, and what operational evidence is required.

An exception record typically requires: scope, rationale, potential impact, expiration, mitigations, authorized approver, and review conditions. Do not let implementers write “risk accepted” themselves in place of a duly authorized decision.

Risk acceptance does not turn a violated invariant into a protected invariant. Nor does it prove an external requirement permits that exception. In reports, keep control status, risk-treatment decisions, and requirement-compliance conclusions separate.

## 11. Maintaining the mapping as the system evolves

The mapping table should be reviewed when changes affect protective conditions, such as:

- Adding a new endpoint, worker, script, or recovery path.
- Changing approval thresholds, currencies, tenant models, or delegation permissions.
- Changing providers, idempotency contracts, or reconciliation workflows.
- Moving refunds from synchronous to asynchronous, or adding retries or queues.
- Changing schemas, isolation levels, locking mechanisms, or where refundable amounts are computed.
- Incidents or test results disproving an old assumption.

A practical update cycle includes:

1. Identify which requirements, objectives, and invariants changed.
2. List affected entry points and controls, including shared components.
3. Update design, implementation, tests, and mapping limitations.
4. Link new evidence to the deployed build/configuration.
5. Record un-reassessed portions and address gaps before issuing a new conclusion.

Even if only the monetary threshold policy changes from 1,000,000 to 2,000,000 VND, you must still verify which value applies to already-created requests, already-granted approvals, and queued workers. Do not leave the API using the new policy while workers use the old threshold while the matrix simply says “approval exists”.

For multi-point-in-time evidence, retain policy versions and effective windows. Separate analyses before and after the change may be needed instead of using an end-of-period configuration snapshot to describe the entire period.

Always check in both directions:

- Top-down from requirements to implementation: does every part of each objective have suitable controls, tests, and evidence?
- Bottom-up from execution paths to objectives: which endpoints, workers, or scripts create sensitive effects without being inside the mapping scope?

The second direction is especially useful for business logic security, because a single exception path can bypass every protective layer of the main flow.

## 12. Hands-on exercise and completion criteria

Build a mapping for the example refund flow across three paths: an admin API, a refund execution worker, and a recovery script. Suppose the API already checks payment-level authorization and the worker uses a stable provider key, while the script takes a payment ID and amount directly from an operator and calls the provider.

The deliverable must show:

1. Scope, business assumptions, and entry points capable of producing effects.
2. Objectives covering authorization, approval, monetary limits, state, deduplication, and traceability.
3. Invariants, controls, support strength, and owners for each objective.
4. Missing or partially covered links, especially in the recovery script.
5. Abuse tests with data and side-effect assertions, not just HTTP status codes.
6. Types of evidence to collect for assessing design, implementation, and operations.
7. Remediation plans for gaps, exceptions if any, and reassessment conditions.

An appropriate assessment statement is: “The worker has an idempotency mechanism supporting deduplication of retries for the same operation; this is insufficient to conclude the entire flow prevents duplicate refunds because the script creates separate operations and lacks reconciliation.” This statement describes what exists and what is missing without extrapolating from a single feature.

Before finalizing the matrix, verify that a reader can pick any objective and trace down to the exact controls, execution paths, tests, and evidence. They must also see unknown areas, exception paths, and residual risks. A valuable mapping is a verifiable description of how the system protects its business logic within a specific scope.
