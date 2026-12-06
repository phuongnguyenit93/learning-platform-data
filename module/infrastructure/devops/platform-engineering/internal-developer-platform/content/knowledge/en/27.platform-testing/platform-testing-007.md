# Testing Partial Failures and Compensating Actions Across Multiple Systems

An Internal Developer Platform (IDP) commonly orchestrates workflows spanning multiple systems: creating repositories, provisioning cloud resources, registering services in the catalog, creating databases, issuing secrets, configuring networking, deploying workloads, and sending notifications. Each system has its own API, transaction boundary, processing latency, and error reporting. A workflow may succeed across several steps and then fail on the next. For example, a database is created yet catalog registration times out; payment is captured yet shipment creation fails; or a cloud resource exists yet the worker stops before recording the result.

This is partial failure. In distributed workflows, no single database transaction encompasses every provider. Therefore, testing must prove the system can identify per-step status, prevent duplicate side effects, execute appropriate compensating actions, continue recovering even when compensation itself fails, and uphold business invariants at the end.

A compensating action is a business-level operation designed to mitigate or reverse the impact of a completed step. It does not necessarily restore the exact initial physical state. For example, a refund compensates for a payment capture; it creates a new transaction and may incur separate fees or processing delays. Thus, testing must verify both business outcomes and side-effect histories.

In an IDP, tests must cover the orchestrator, provider adapters, durable operation store, message broker, workers, secret manager, cloud APIs, and service catalog. The goal is knowing clearly what happened, what did not happen, which steps to retry, which steps to compensate, and when human intervention is required.

## 1. Identifying Partial Failures in Multi-System Workflows

A multi-system workflow typically consists of transactionally independent steps:

1. Authenticate the request and evaluate policies.
2. Create an operation record in the IDP.
3. Call providers to create resources.
4. Record resource IDs and states in the catalog.
5. Issue secrets or bindings for the workload.
6. Update deployment configuration.
7. Run health checks.
8. Mark the operation complete and send notifications.

Failures can occur at any boundary. Examples:

| Failure Point | Might Side Effects Already Exist? | Risk to Test |
|---|---|---|
| Before sending request to provider | Usually no | Safe retry if operation was not dispatched |
| Provider created resource but response timed out | Yes | Retry creating duplicate resources |
| Response succeeded but worker crashed before persisting | Yes | Orchestrator unaware the resource exists |
| Catalog write succeeded but event publish failed | Yes | Consumers never receive the event |
| Secret issued but workload binding failed | Yes | Orphaned secret or incomplete workflow |
| Compensation dispatched but response timed out | Possibly | Duplicate compensation or uncertain completion |
| Compensation fails after retries | Residual side effects may remain | Requires intervention state and reconciliation |

### 1.1. Distinguishing Failures Before vs. After Side Effects

An HTTP timeout does not indicate whether the provider executed the operation. If the request never left the client, no side effect occurred. If the provider committed yet the response was lost, the side effect exists even though the IDP is unaware.

Tests must simulate both cases. Mocking only timeouts before execution misses the hardest scenario: the side effect already happened, yet the caller never received the result.

### 1.2. Partial Failure Differs from Whole-Workflow Failure

A workflow may be unstarted, partially completed, facing an uncertain step outcome, actively compensating prior steps, partially compensated, recovered and moving forward, or awaiting manual intervention.

Do not collapse all of these into a single `FAILED` status. A generic status hides which resources exist, which payments were refunded, or which steps await retry.

## 2. Distributed Transactions and Sagas

When operations live in one database, ACID transactions provide atomicity. However, cloud providers, payment gateways, Git providers, and secret managers do not join a single local IDP transaction.

### 2.1. Distributed Transactions

Some systems support distributed transactions or two-phase commit (2PC). A coordinator prepares participants and then instructs them to commit. While this can enforce contractual atomicity, participants must support the protocol, coordinators must manage state, and locks may hold resources for extended periods.

Never assume a provider REST API supports 2PC merely because it exposes create and delete endpoints. When providers do not share a transaction coordinator, the IDP must design fault-tolerant step-by-step workflows.

### 2.2. Sagas

A saga breaks a workflow into local transactions. Each successful step can pair with a corresponding compensating action. If a downstream step fails, the orchestrator runs compensating actions according to dependencies and policies.

| Forward Step | Side Effect | Compensation |
|---|---|---|
| Reserve inventory | Holds stock quantity | Release reservation |
| Capture payment | Collects funds | Refund payment |
| Create shipment | Creates delivery order | Cancel shipment if not yet handed off |
| Create cloud database | Creates database | Delete database if no retained data exists |
| Bind secret to workload | Grants secret access | Revoke binding |

Compensation depends on state. If a shipment has already been handed off to a carrier, cancellation may no longer be viable; the workflow needs a refund, return, or manual handling rather than assuming compensation always succeeds.

### 2.3. Orchestration vs. Choreography

In orchestration, a coordinator stores workflow state and decides the next step. In choreography, services emit events and other services react to them.

Orchestration makes ordering and global state easy to observe. Choreography reduces direct coupling to a coordinator yet requires testing event ordering, duplicate deliveries, missing events, and consumer loops.

Both models can be combined. Regardless of model, a durable source of truth is needed to track which steps an operation executed.

~~~mermaid
flowchart TD
    A["Start operation"] --> B["Reserve resource"]
    B --> C["Create provider resource"]
    C --> D["Register in catalog"]
    D --> E["Bind secret"]
    E --> F["Verify workload"]
    F --> G["Complete"]
    C -->|Failure| H["Compensate reservation"]
    D -->|Failure| I["Delete provider resource"]
    E -->|Failure| J["Unregister and delete resource"]
    F -->|Failure| K["Revoke binding and compensate"]
    H --> L["Record recovery outcome"]
    I --> L
    J --> L
    K --> L
~~~

## 3. Designing Testable Compensation

Compensation must be specified explicitly as a business operation, not merely an undo command.

Each step should declare:

- Action ID and operation ID.
- Affected resource or entity.
- Preconditions for execution.
- Expected side effects.
- Idempotency key.
- Compensation action.
- Conditions under which compensation remains feasible.
- Retry policy and deadline.
- Outcomes to verify.

### 3.1. Compensation Is Not a Perfect Inverse

A compensating action can create new state. For example, a refund does not erase a capture transaction; it creates a refund transaction linked to the original charge. Deleting a resource may not restore deleted data. Cancelling a shipment cannot retrieve a parcel already handed to a carrier.

Tests must verify business invariants—such as net captured amount minus refunded amount equaling the actual chargeable total—rather than merely asserting an API returned HTTP `200`.

### 3.2. Compensation Ordering

Normally compensation executes in reverse dependency order across completed steps. If step B depends on resource A, compensating B usually runs before deleting A. However, exact ordering must follow provider semantics.

Do not compensate a step if a dependent step still needs it to finish recovery. For instance, retaining a temporary resource briefly to read diagnostic data may be safer than immediate deletion.

### 3.3. Conditional Compensation

Compensation may depend on current state:

- Cancel shipment only if not yet handed off.
- Release reservation only if unconsumed.
- Delete database only if it contains no business data requiring retention.
- Revoke binding only if the binding still belongs to the current operation.

Conditions must be checked at the provider or inside an appropriate atomic operation. Reading state and compensating afterward risks race conditions if state changes in between.

### 3.4. Compensation Can Fail

Compensating actions are themselves requests to external systems. They can time out, hit rate limits, be denied by policy, or encounter provider outages. Hence compensation requires durable state, bounded retries, idempotency, deadlines, reconciliation, and manual recovery paths.

Never mark a workflow recovered while compensation remains pending or uncertain.

## 4. Define Invariants Before Writing Tests

An invariant is a condition that must remain true regardless of whether a workflow succeeds, fails, or recovers. Invariants form the foundation of distributed system testing.

Examples for a database provisioning workflow:

- An operation owns at most one logical database.
- Every created resource has an owner and operation reference.
- No active workload binding points to a deleted resource.
- Secrets are never granted to out-of-scope principals.
- An operation is `Completed` only after the resource is verified.
- An operation is `Compensated` only after compensable side effects are resolved or reach an approved terminal state.

Examples for an order/payment workflow:

- Never charge twice for the same order.
- Total reserved quantity never exceeds inventory.
- If an order cancels before shipment, captured payments are refunded per policy.
- Never create a shipment before payment reaches the required state.
- Refunds link only to valid captures.

### 4.1. Immediate vs. Eventual Invariants

Some invariants must hold immediately, such as blocking unauthorized principals from accessing secrets. Others hold after eventual consistency, such as the catalog eventually reflecting a provider-created resource.

Tests must specify convergence deadlines. Never accept "eventually consistent" without a deadline or stall detection.

### 4.2. Per-State Invariants

Do not check only the final state. While a workflow is `COMPENSATING`, verify no unrelated forward steps start; in `MANUAL_INTERVENTION_REQUIRED`, verify resources and evidence are preserved per policy; in `COMPLETED`, verify all postconditions.

## 5. State Models for Operations and Individual Steps

Both the overall operation and individual steps need clear state machines.

Operation example:

~~~text
PENDING -> RUNNING -> COMPENSATING -> COMPENSATED
RUNNING -> COMPLETED
RUNNING -> RETRY_WAIT
RUNNING -> RECONCILING
COMPENSATING -> COMPENSATION_RETRY_WAIT
COMPENSATING -> MANUAL_INTERVENTION_REQUIRED
RECONCILING -> RUNNING or COMPENSATING
~~~

Each step can have states `NOT_STARTED`, `REQUESTED`, `SUCCEEDED`, `FAILED`, `OUTCOME_UNKNOWN`, `COMPENSATION_REQUESTED`, `COMPENSATED`, `COMPENSATION_FAILED`, or `SKIPPED_BY_POLICY`.

### 5.1. Outcome Unknown

`OUTCOME_UNKNOWN` applies when the client cannot tell whether the provider committed. This differs from `FAILED`. Immediately retrying resource creation can produce duplicates; compensating blindly can delete an uncertain resource.

In this state, the workflow must query the provider by idempotency key, external reference, or resource identity to reconcile before deciding.

### 5.2. State Transitions Must Be Valid

Disallow transitioning from `COMPENSATED` to `SUCCEEDED` without a new operation or recorded recovery action. Disallow marking an operation `COMPLETED` while any step remains `OUTCOME_UNKNOWN`.

Test state machines using valid and invalid transition tables, including concurrent updates and late-arriving events.

## 6. Durable Operation Logs and Idempotency

Orchestrators must persist operation and step state durably instead of relying on worker memory.

Operation records may include:

- Operation ID.
- Request ID and idempotency key.
- Requester, service, and tenant.
- Workflow definition version.
- Current state.
- Created/updated timestamps and deadline.
- Correlation/trace ID.
- Recovery owner.

Step records may include:

- Step ID and sequence.
- Provider/system.
- Action type.
- Request fingerprint.
- External reference/resource ID.
- Attempt count.
- Last response category.
- Side-effect status.
- Compensation status.

### 6.1. Idempotency Keys

Every logical action needs a stable idempotency key. Retrying the same action must reuse that key. Generating a fresh key on each retry invites providers to execute side effects multiple times.

Idempotency keys need appropriate scope and retention. A database-create key can derive from operation ID and step ID, rather than solely from timestamps.

### 6.2. Deduplication

Event consumers must deduplicate by event ID or operation/step ID. Deduplication records must be persisted durably and committed atomically with local side effects whenever possible.

If a dedup record is written before the side effect and the process crashes, replayed events may be skipped despite no side effect occurring. If written after the side effect, replays may repeat side effects. Use transactions, inbox/outbox patterns, or provider idempotency to guard this boundary.

## 7. Designing a Layered Test Strategy

You cannot test every failure with a single end-to-end test. Combine layers with distinct goals.

| Test Layer | Goal | Example |
|---|---|---|
| Unit | Verify state transitions and compensation decisions | When step 3 fails, trigger compensation for step 2 |
| Component | Test orchestrator against fake providers | Timeouts, duplicate responses, retries |
| Contract | Test provider adapters against API contracts | Error mapping, idempotency, status semantics |
| Integration | Test real interactions across a subset of systems | DB + secret manager + catalog |
| End-to-end | Test complete user workflow | Provision service and clean up when a step fails |
| Fault injection | Deliberately inject faults at specific points | Kill worker after provider commit |
| Concurrency | Test races and duplicate execution | Two workers claim the same operation |
| Recovery/DR | Test restarts and durable recovery | Restart orchestrator while compensation is pending |

Unit tests verify logic rapidly. Integration and fault-injection tests prove real boundaries behave as designed. End-to-end tests are fewer in number but validate overall contracts and experiences.

## 8. Building a Multi-System Test Harness

The test harness must control each participant's responses and observe side effects.

Suggested components:

- Fake providers for each API.
- Test database or isolated schemas.
- In-memory or test message broker.
- Deterministic clock and scheduler.
- Fault-injection proxy.
- Event recorder.
- Operation state inspector.
- Resource inventory/assertion helpers.
- Cleanup controller.

### 8.1. Stateful Fake Providers

Fake providers should not return only static responses. They must simulate stateful behaviors:

- First request creates a resource yet times out the response.
- Retry with same idempotency key returns the existing resource.
- Retry with different key creates a new resource.
- Delete resource can fail or time out.
- Compensation executes yet response is lost.
- Rate limits trigger after N requests.
- Resources transition states asynchronously.

Stateful fakes make testing unknown outcomes and compensation retries far more realistic.

### 8.2. Fault-Injection Proxy

A proxy can intercept requests/responses and inject latency, connection resets, timeouts after upstream processing, HTTP `429`/`500`/`503`, truncated or malformed responses, duplicate responses/events, and reordering.

The proxy must let tests pinpoint the exact fault location. Dropping a response after upstream returned `201` behaves very differently from dropping a request before it reaches upstream.

### 8.3. Deterministic Time

Retries, lease expirations, timeouts, and deadlines depend on time. Use fake clocks for fast, repeatable tests. Avoid long real sleeps in unit tests. Integration tests may use real wall time with short controlled timeouts.

### 8.4. Isolated Test Data

Every test uses its own operation ID, tenant, resource namespace, and idempotency keys. Never use production resources or shared test resources where cleanup might wipe another test's data.

## 9. Testing Provider Contracts

Provider adapters must normalize HTTP statuses and provider error codes, async operation statuses, idempotency semantics, retryability, external resource identities, compensation support, event/webhook delivery guarantees, and consistency delays.

Contract tests should verify both successes and failures:

- Resource create returns external ID.
- Duplicate idempotency key does not create a second resource.
- Resource lookup locates resources after timeouts.
- Delete resource returns the right state if already deleted.
- Cancel operation is rejected if the resource is no longer cancellable.
- Error `409` maps to conflict rather than infinite retries.

### 9.1. Provider Sandboxes Differ from Production

Sandboxes may not fully simulate production quotas, consistency, webhook delays, or failure behaviors. Document gaps and supplement with fake providers or fault proxies for scenarios the sandbox cannot emulate.

### 9.2. Contract Drift

Providers can change APIs or semantics. Run contract tests periodically and when upgrading adapter versions. Save sanitized request/response fixtures to catch schema changes, excluding tokens or customer data.

## 10. Testing Critical Crash Points

Commonly overlooked crash points lie between two side effects:

1. After persisting the operation, before enqueuing the first step.
2. After dispatching the provider request, before receiving the response.
3. After the provider commits, before the worker stores the external ID.
4. After saving step success, before enqueuing the next step.
5. After publishing an event, before marking the outbox record sent.
6. After a consumer executes a side effect, before committing the inbox/dedup record.
7. After dispatching compensation, before persisting the compensation result.
8. After compensation finishes, before updating operation state.

At each point, restart the worker or kill the process and verify the workflow resumes cleanly with zero duplicates and zero lost side effects.

### 10.1. Failure Matrix

| Fault Point | Expected Recovery | Invariant to Verify |
|---|---|---|
| Worker dies before provider call | Step is retried | No unintended resources |
| Provider commits, response lost | Reconcile by key/reference | At most one logical resource |
| Worker dies after response, before persist | Reconcile then resume | External resource linked to operation |
| Outbox publish fails | Publisher retries | Event eventually sent logically once |
| Consumer receives event twice | Inbox deduplicates | Side effects do not repeat |
| Downstream step fails | Compensation runs per dependencies | Business invariants upheld |
| Compensation times out after commit | Reconcile compensation | No double compensation |
| Compensation fails permanently | Manual intervention state | Residual resources recorded |

## 11. Testing Compensation Independently

Do not check only that a compensation API was called. Verify preconditions, ordering, idempotency, and consequences.

### 11.1. Compensating the Right Steps

When step N fails, compensate only prior steps that created side effects requiring compensation. Do not invoke compensation for steps that never ran or were already compensated.

### 11.2. Dependency-Ordered Compensation

If step B depends on resource A, compensating B usually must run before deleting A. Test recorders capture invocation order and verify alignment with the dependency graph.

### 11.3. Idempotent Compensation

Calling compensation twice must cause no harmful side effects. For example, releasing a reservation a second time returns already-released; deleting a resource may return not-found, which the orchestrator treats as successful if the resource is genuinely gone.

### 11.4. Compensation Timeouts

Simulate a provider executing a refund/delete/release while its response times out. On retry, the system must query status or reuse an idempotency key. Never issue a second refund or delete a newer resource owned by a different operation.

### 11.5. Infeasible Compensation

If a shipment was handed off or a database already contains unpurgeable data, compensation may be rejected. The workflow must transition to manual intervention or forward recovery, preserve evidence, and never pretend a full rollback occurred.

## 12. Testing Orchestrators and Choreography

### 12.1. Orchestrator Tests

Verify step selection per workflow version, valid state transitions, durable checkpoints, retry schedules, compensation ordering, timeouts/deadlines, cancellation semantics, worker leases/fencing, resumption after restarts, and transitions to manual intervention.

### 12.2. Choreography Tests

Verify duplicate events, out-of-order events, late events arriving after operation cancellation, consumer unavailability, old/new event schema versions, dead-letter/replays, and event cycles across services.

### 12.3. Eventual Consistency

A service may emit an event before read APIs reflect the updated state. Tests should allow bounded consistency delays while rejecting workflows that stall forever. Reconciliation must converge to the right state within defined deadlines.

## 13. Testing Retries, Timeouts, and Unknown Outcomes

Retries are not universally safe. Tests should cover timeouts before the provider receives the request, timeouts after provider commit, connection resets mid-response, `429` with `Retry-After`, brief `503`s, `401` due to expired tokens, `403` due to missing permissions, `409` due to existing resources, and deadlines expiring before the next retry.

### 13.1. Do Not Retry Permanent Failures

Validation errors, policy denials, and permission failures usually require fixing inputs or permissions rather than blind retries. Tests confirm attempt counts do not grow past policy.

### 13.2. Competing Retries and Compensation

A failure might be retried concurrently with a cancel or compensation command. Use fencing tokens, operation versions, or compare-and-swap to prevent an older worker from continuing to create resources once the workflow enters `COMPENSATING`.

### 13.3. Retry Budgets

Test retry budgets to ensure provider outages do not cause unbounded request storms. Once a budget is spent, the operation must enter a clear state with a path for resumption or manual action.

## 14. Testing Concurrency and Race Conditions

Workflows can be processed by multiple workers due to expired leases, queue redeliveries, or scheduler retries.

Scenarios to test:

- Two workers claiming the same operation.
- Lease expiring while the old worker continues running.
- New worker starting compensation while old worker executes a forward step.
- Cancel request racing with provider success.
- Two operations creating the same logical resource.
- Stale update event arriving after a newer event.
- Two compensations attempting to delete/release the same resource.

### 14.1. Fencing Tokens

Leases or locks can expire while an old worker keeps executing. A fencing token increments on every claim; storage or provider adapters check the latest token before accepting writes. Tests must prove old workers cannot overwrite newer state.

### 14.2. Optimistic Concurrency

Use versions or `ETag`s when updating operation state. If the version changed, workers must re-read state and decide next steps rather than overwriting.

### 14.3. Races Between Forward Actions and Compensation

If cancellation arrives while a forward action's outcome is unknown, do not run compensation assuming the resource does not exist. Reconcile the outcome first, then pick the proper compensation.

## 15. Testing Outbox/Inbox and Event Delivery

Transactional outboxes persist business state and events in the same local transaction. Publishers later emit events and mark them published. Consumers use inbox/dedup records to avoid duplicate processing.

Key tests:

- Rolled-back transaction emits zero events.
- Committed transaction eventually publishes the event.
- Publisher crashes after publishing but before marking sent.
- Broker redelivers events.
- Consumer crashes after side effects but before inbox commit.
- Old/new event schemas are handled properly.
- DLQ replays create zero duplicates.

Never assume broker exactly-once delivery automatically guarantees exactly-once business side effects. Semantics must be tested end-to-end from broker to database/providers.

## 16. Fault Injection and Chaos Testing

Fault injection introduces targeted failures at chosen boundaries. Chaos testing expands to failure domains or production-like environments.

Examples:

- Stopping a worker mid-provisioning.
- Timing out a provider API after commit.
- Disconnecting the message broker.
- Injecting high latency into the secret manager.
- Returning `429` during active compensation.
- Restarting the database primary after writing step state.
- Dropping the cancel API response.
- Reordering events.
- Partitioning the network between orchestrator and provider.

### 16.1. Test Blast Radius

Run fault injection in isolated environments or limited test cohorts. Pre-define target resources, tenants, duration, and stop conditions. Never inject faults into production without an approved chaos program and clear guardrails.

### 16.2. Deterministic Fault Injection Before Chaos

Start with reproducible fault injection using explicit seeds and fault points. Once the test harness proves recovery logic, advance to chaos tests with longer failure durations or complex topologies.

### 16.3. Exit Criteria

A chaos test concludes only once faults are halted, operations converge or enter clear manual states, invariants are verified, no policy-violating orphaned resources remain, queue and retry backlogs return to baseline, and evidence plus timelines are saved.

## 17. Test Data and Cleanup

Compensation tests often create many external resources. Ensure test data is isolated and cleanup is safe.

- Tag resources with test run IDs and owners.
- Use dedicated tenants/projects/schemas.
- Never use production credentials.
- Set TTLs on test resources.
- Maintain a cleanup controller and inventory.
- Never delete resources whose ownership does not match the test run.
- Record uncleaned resources for manual handling.

### 17.1. Cleanup Must Not Mask Bugs

If test cleanup deletes everything matching a broad prefix, it can wipe data from parallel tests. Cleanup must target operation IDs or unique test run IDs, verifying owner and state.

### 17.2. Detecting Orphaned Resources

After tests, reconcile provider inventory against the operation ledger. Resources lacking valid operation owners or bindings must be reported. Do not inspect only internal databases, as providers may hold resources unknown to the catalog.

## 18. Assertions: Verifying Correct Outcomes Across All Systems

Partial-failure tests must assert across multiple layers:

### 18.1. Workflow State

- Operation is in the expected terminal state.
- Each step has valid state and attempt count.
- Compensation records reference original steps.
- No unresolved unknown outcomes remain when an operation is marked complete.

### 18.2. Provider State

- Resources exist or have been deleted/released per policy.
- No duplicate logical resources exist.
- External references link to the right operations.
- Payment/refund or reservation/release ledgers balance accurately.

### 18.3. Catalog and Bindings

- Catalog reflects observed resource state.
- No secret bindings point to deleted resources.
- Service ownership and tenant boundaries hold.
- Orphaned resources are detected.

### 18.4. Events and Audits

- Expected events were published.
- Duplicate events caused no duplicate side effects.
- Audits capture requester, executor, action, result, and compensation.
- Zero secrets or sensitive payloads appear in logs.

### 18.5. Recovery Time

Measure time from fault detection until the workflow converges or enters manual intervention. A workflow may converge to the right state yet take unacceptably long; verify recovery time objectives.

## 19. Test Case Matrix for Multi-System Workflows

| Scenario | Injected Fault | Expected Outcome |
|---|---|---|
| Full success | None | All steps finish, invariants hold |
| Provider create timeout before processing | Request timeout | Retried per policy, single resource |
| Provider create commits then response times out | Drop response after commit | Reconciled, no duplicates |
| Catalog unavailable | `503` on registration | Retried or resource compensated per policy |
| Secret binding fails | Permission denied | Deployment halted; revoked/cleaned per plan |
| Workload health fails | Readiness failure | Compensated or forward-recovered |
| Compensation times out after commit | Drop response | Reconciled, no double compensation |
| Compensation permanent failure | Provider denial | Manual intervention, clear residual state |
| Duplicate event | Redelivery | Logically single side effect |
| Out-of-order event | Delay/reorder | State never regresses to older version |
| Worker crash | Kill process at checkpoint | Resumes from durable state |
| Lease expiration | Old worker keeps running | Fencing blocks stale writes |
| Provider outage | Prolonged `503` | Circuit breaker, bounded retries |
| Deadline exceeded | Clock advance | Halts per policy, does not hold worker forever |
| Concurrent cancel and success | Race | Reconciles then picks valid state |

## 20. End-to-End Example: Multi-System Service Provisioning

Suppose a developer creates a new service. The IDP must create a source control repository, create a cloud database, create a secret and binding, register the service in the catalog, deploy the workload, and run health checks.

Suppose the repository and database were created and the secret manager issued the secret, yet catalog registration permanently fails due to invalid owner metadata.

The workflow must decide:

- Keep the repository so the developer can fix metadata and retry?
- Does the database already contain data, or can it be safely deleted?
- Has any workload used the secret yet?
- Should the secret and binding be revoked before deleting the database?
- Should the catalog record the operation as failed/compensating to avoid orphans?

A policy might choose this compensation sequence:

1. Do not deploy the workload because catalog registration failed.
2. Revoke the secret binding.
3. Revoke or delete the secret if no other consumers exist.
4. Delete the database if it contains no retained data and the provider confirms ownership.
5. Retain the repository in draft state so the developer can fix and resume.
6. Record the operation as `COMPENSATED_WITH_RETAINED_REPOSITORY` or `MANUAL_INTERVENTION_REQUIRED` per policy.

Tests must confirm side effects match the policy decision, rather than merely asserting HTTP `4xx` from the catalog.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant IDP as IDP Orchestrator
    participant Git as Source Control
    participant Cloud as Cloud Provider
    participant SM as Secret Manager
    participant Cat as Service Catalog
    Dev->>IDP: Create service
    IDP->>Git: Create repository
    Git-->>IDP: Repository ID
    IDP->>Cloud: Create database
    Cloud-->>IDP: Database ID
    IDP->>SM: Create secret and binding
    SM-->>IDP: Secret version
    IDP->>Cat: Register service
    Cat-->>IDP: Validation failure
    IDP->>SM: Revoke binding and secret
    SM-->>IDP: Revoked
    IDP->>Cloud: Delete owned empty database
    Cloud-->>IDP: Deleted
    IDP-->>Dev: Partial failure and recovery status
~~~

### 20.1. Assertions for This Example

- Repository is retained per policy and tagged with the operation ID.
- Database is deleted only after verifying ownership and empty state.
- Secret and binding are revoked, leaving no active workload access.
- Catalog records the failure and compensation outcome.
- Zero deployments were created.
- Retrying the operation creates no duplicate repository/database/secret.
- The developer sees which step needs fixing and the recovery status.

## 21. Example Test Specification

A test plan can declare fault points and invariants:

~~~yaml
apiVersion: testing.platform.example/v1
kind: WorkflowFailureScenario
metadata:
  name: catalog-registration-failure
spec:
  workflow: service-provisioning
  fault:
    participant: service-catalog
    operation: register-service
    mode: permanent-validation-error
  expected:
    operationState:
      - COMPENSATING
      - COMPENSATED
    forwardSteps:
      repository: SUCCEEDED
      database: SUCCEEDED
      secret: SUCCEEDED
      deployment: NOT_STARTED
    compensations:
      secretBinding: COMPENSATED
      database: COMPENSATED
      repository: RETAINED_BY_POLICY
  invariants:
    - no-active-secret-binding
    - no-orphan-database
    - no-deployment-created
    - one-repository-per-operation
  evidence:
    requireAudit: true
    requireProviderInventory: true
~~~

This schema illustrates how to express scenarios; concrete states and compensations must match the workflow implementation. The test runner must inspect both the operation ledger and actual provider state.

### 21.1. Test Pseudocode

~~~typescript
it("compensates completed steps after catalog registration fails", async () => {
  catalog.failNextRegistration("INVALID_OWNER_METADATA");

  const operation = await orchestrator.start({
    operationId: "op-test-1001",
    serviceId: "svc-test-1001"
  });

  await orchestrator.waitForTerminalState(operation.id);

  const state = await operationStore.get(operation.id);
  const repo = await gitProvider.findByOperation(operation.id);
  const database = await cloudProvider.findByOperation(operation.id);
  const secret = await secretManager.findByOperation(operation.id);

  expect(state.status).toBe("COMPENSATED");
  expect(repo.status).toBe("RETAINED_DRAFT");
  expect(database).toBeNull();
  expect(secret.activeBindings).toHaveLength(0);
  expect(await deploymentProvider.countByOperation(operation.id)).toBe(0);
});
~~~

This is illustrative pseudocode. Real tests require isolated fixtures, stateful provider adapters, and assertions over audits and operation step histories.

## 22. Testing Manual Intervention and Forward Recovery

Not all compensation can be automated. When a provider rejects compensation or resource state is indeterminate, the workflow must enter manual intervention.

Tests must confirm the operation is not falsely marked `Completed` or `Compensated`, residual resources carry owners and references, a reason code and operator action are shown, alerts route to the right team, operators can retry compensation or choose forward recovery per policy, all manual actions are audited, and reconciliation updates operation state afterward.

### 22.1. Forward Recovery

Forward recovery advances the workflow to a new valid state instead of rolling backward. For example, if a database was created and holds data, rather than deleting the database, an operator can complete catalog registration after fixing metadata.

Forward-recovery tests must ensure operation versions increment, already-succeeded steps do not re-execute side effects, and resumed steps reuse the same resource references.

### 22.2. Operator Actions Must Not Break Idempotency

Operators may click retry multiple times or two responders may handle the same incident. Action APIs need idempotency, concurrency control, and optimistic locking. Test duplicate operator commands and stale UI state.

## 23. Testing Observability and Evidence

Partial failures require rich telemetry to identify completed steps and pending compensations.

| Metric | Meaning |
|---|---|
| `workflow_operations_total` | Operations by workflow and state |
| `workflow_step_failures_total` | Step failures by participant/category |
| `workflow_compensation_total` | Compensations by action/result |
| `workflow_compensation_duration_seconds` | Duration to complete compensation |
| `workflow_unknown_outcome_total` | Steps entering unknown outcome |
| `workflow_manual_intervention_total` | Operations requiring human handling |
| `workflow_recovery_duration_seconds` | Time from failure to recovered state |
| `workflow_orphan_resource_count` | Resources lacking valid bindings/owners |
| `workflow_duplicate_side_effect_total` | Detected duplicate side effects |
| `workflow_reconciliation_mismatch_total` | Discrepancies between ledger and providers |

Logs and traces should link operation ID, step ID, provider request ID, attempt, and compensation reference. Never put secrets or sensitive payloads in telemetry.

### 23.1. Test Run Evidence

Save scenario ID and test run ID, workflow definition version, fault injection point and timing, operation/step state transitions, provider request IDs and resource inventory, compensation order and outcomes, invariant assertions, runtime health, and recovery duration.

Evidence must be sanitized with appropriate retention. For tests running in provider sandboxes, save correlation IDs rather than credentials.

## 24. Common Mistakes

- **Testing only happy paths:** misses partial failures between two provider calls.
- **Mocking timeouts before side effects:** skips cases where providers committed yet responses vanished.
- **Treating compensation as database rollback:** compensation can create new transactions and cannot fully invert reality.
- **Ignoring compensation order:** base resources get deleted while dependent bindings still exist.
- **Non-idempotent compensation retries:** issues duplicate refunds or deletes wrong resources.
- **Marking `FAILED` without step state:** impossible to tell which side effects occurred.
- **Ignoring `OUTCOME_UNKNOWN`:** retries create duplicates or trigger wrong compensation.
- **Assuming exactly-once events:** duplicate deliveries repeat side effects.
- **Skipping crash tests between side effects and persistence:** worker restarts lose external references.
- **Skipping forward/compensation races:** old workers keep creating resources after cancellation.
- **Skipping provider inventory checks:** orphaned resources linger outside the catalog.
- **Overly broad test cleanup:** deletes resources from parallel tests or other tenants.
- **Asserting only HTTP status:** fails to verify final business invariants.
- **Skipping compensation failure tests:** workflows hang with no manual path.
- **Missing convergence deadlines:** eventual consistency turns into infinite waits.
- **Skipping operator action audits:** impossible to trace who completed recovery.

## 25. Test Design Checklist

Before promoting a multi-system workflow to production, confirm:

- [ ] Workflow has durable operation IDs and step IDs.
- [ ] Side effects and compensations are explicitly defined.
- [ ] Business invariants are defined upfront.
- [ ] Unknown outcomes are distinguished from failures.
- [ ] Idempotency keys remain stable across retries.
- [ ] Compensations have preconditions and dependency ordering.
- [ ] Compensation failures have retries, reconciliation, and manual paths.
- [ ] State machines reject invalid transitions.
- [ ] Test harness models provider state and side effects.
- [ ] Fault injection runs before and after provider commits.
- [ ] Worker crashes are tested at every persist/publish boundary.
- [ ] Duplicate, delayed, and out-of-order event tests exist.
- [ ] Concurrency, lease expiry, and fencing tests exist.
- [ ] Outbox/inbox and DLQ replay tests exist.
- [ ] Provider adapter contract tests exist.
- [ ] Eventual consistency and reconciliation deadline tests exist.
- [ ] Assertions verify ledger, provider inventory, catalog, and audits.
- [ ] Test data is isolated and cleanup enforces ownership guards.
- [ ] Manual intervention and forward recovery are tested.
- [ ] Metrics and evidence adequately explain full recovery.

## 26. Implementation Roadmap in an IDP

1. **Inventory workflows:** identify participants, transaction boundaries, side effects, and dependencies.
2. **Define invariants:** write conditions that must hold across success, compensation, and manual recovery.
3. **Model state machines:** operation/step states, unknown outcomes, and legal transitions.
4. **Standardize provider adapters:** idempotency, lookup, status, and compensation semantics.
5. **Build stateful test harnesses:** fake providers, fault proxies, fake clocks, and operation inspectors.
6. **Write unit/contract tests:** state transitions, error mapping, compensation eligibility, and provider behaviors.
7. **Add integration tests:** outbox/inbox, database, broker, secret manager, and catalog.
8. **Inject boundary faults:** post-commit, pre-persist, post-publish, and mid-compensation.
9. **Test concurrency:** duplicate workers, lease expirations, cancel races, and event ordering.
10. **Test recovery:** restarts, retries, reconciliation, manual intervention, and forward recovery.
11. **Measure and rehearse:** compensation duration, unknown outcomes, orphaned resources, and recovery objectives.

Start with a workflow involving three participants and controllable side effects, such as creating a resource, updating the catalog, and issuing a secret. Once the test harness proves failure-after-commit, duplicate deliveries, and compensation retries, expand to payments, networking, certificates, and providers with more complex semantics.

## 27. Conclusion

Testing partial failures and compensating actions must prove that multi-system workflows uphold invariants when earlier steps created side effects and a later step fails. Tests must simulate failures before and after provider commits, timeouts with unknown outcomes, duplicate events, worker crashes, races between forward steps and compensation, as well as failures of compensation itself.

A reliable IDP requires a durable operation ledger, explicit state machines, idempotency, provider reconciliation, dependency-ordered compensation, and manual/forward recovery when automation cannot resolve an issue. When test harnesses model provider state, inject deterministic faults, assert across both ledgers and external inventories, and capture full evidence, platform teams catch distributed bugs before they leak resources, duplicate transactions, or leave workflows in unexplainable states.
