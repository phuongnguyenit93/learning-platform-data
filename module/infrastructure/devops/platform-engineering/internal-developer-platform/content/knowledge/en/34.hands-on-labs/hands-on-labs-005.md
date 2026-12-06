# Provisioning Environments and Supporting Resources with Durable Stateful Jobs

## 1. Lab objective

In this lab, you will design and implement a workflow to provision a staging environment for a service. Requests are accepted through a self-service API, persisted durably, queued, executed via workers and provider adapters, and return queryable results to the developer.

An environment may include a namespace, quota, network policy, workload identity, database/schema, queue/topic, secret references, DNS, and observability configuration. Creating these resources can take from seconds to minutes, depends on multiple providers, and can partially fail. Therefore, the API should not hold the HTTP connection open until every step finishes. The API accepts the request, creates a durable operation record, and returns an operation ID; workers execute independently and update progress.

The lab uses an illustrative architecture with PostgreSQL as the durable operation store, a message broker or queue, workflow workers, and provider adapters. You can replace the broker with your organization's existing queue service. To experiment safely, start with mock providers or a sandbox account with limited quotas and permissions.

After the lab, you will be able to:

1. Design an asynchronous API that returns an operation ID.
2. Build a state machine with explicit states, transitions, and audits.
3. Ensure idempotency when clients resend requests.
4. Use a transactional outbox so jobs are never lost between the database and queue.
5. Build workers with leases, heartbeats, and post-restart recovery.
6. Provision resources through provider adapters using least privilege.
7. Handle retries, timeouts, partial failures, and compensation.
8. Enforce policy, quota, approval, and ownership prior to side effects.
9. Track operations via correlation IDs, logs, metrics, and events.
10. Test failure scenarios and prove the workflow can recover.

**End-of-lab outcome:** a developer can request a staging environment, receive an operation ID immediately, track each provisioning step, obtain endpoints/resource references upon completion, and inspect root causes and next actions when the workflow fails.

## 2. Context and problem statement

A team wants to create a staging environment for the `checkout-api` service. The current manual process requires opening multiple tickets:

- Platform team creates the namespace.
- Security/platform identity grants workload identity.
- Data platform creates the database/schema.
- Messaging team creates the queue.
- Network team applies network policies.
- Developer manually configures CI/CD and hunts down endpoints.
- Operators update ticket statuses.

Steps depend on one another. A database might be created before the namespace; the identity provider might time out; the queue API might return rate limits. If a user resends the request due to no response, the system could create duplicate resources.

The goal is to turn this sequence of tasks into a stateful operation with clear ownership.

### 2.1. User story

"As an authorized team developer, I want to request a staging environment for my service to receive a namespace, identity, database, and queue under a supported profile without opening multiple separate tickets."

### 2.2. Definition of done

An operation is marked `SUCCEEDED` only when:
- Service/team/owner have been verified.
- Policy and quota have been checked.
- Namespace and quota are ready.
- Workload identity is provisioned within scope.
- Database/schema and queue have been provisioned.
- Secret references are created or bound.
- Network policies and required labels are applied.
- Catalog has resource references and owner.
- Developer receives endpoints/references and next steps.
- Audit, telemetry, and cleanup metadata are stored.

If a capability is not yet in lab scope, explicitly note the limitation and do not pretend the environment is complete.

### 2.3. Out of lab scope

The lab does not run production migrations, grant cloud-account-wide admin privileges, store secret values in operation records, or use production resources. Building a full portal is unnecessary; an API and CLI/test client suffice to demonstrate the workflow.

## 3. Architecture to build

A request flows through the API, durable store, outbox, queue, workers, and adapters. Operation state is stored in the database; the queue only wakes up workers. If messages are lost or duplicated, the outbox dispatcher and reconciler can recover.

~~~mermaid
flowchart TD
    Dev["Developer / CLI / Portal"] --> API["Self-service API"]
    API --> Auth["Identity, authorization, policy"]
    Auth --> DB["PostgreSQL: operations and outbox"]
    DB --> Dispatcher["Outbox dispatcher"]
    Dispatcher --> Queue["Durable queue"]
    Queue --> Worker["Workflow worker"]
    Worker --> Store["Operation state and event log"]
    Worker --> NS["Namespace adapter"]
    Worker --> Identity["Workload identity adapter"]
    Worker --> Data["Database adapter"]
    Worker --> MQ["Queue/topic adapter"]
    Worker --> Secrets["Secret reference adapter"]
    NS --> Providers["Cloud / Kubernetes / managed services"]
    Identity --> Providers
    Data --> Providers
    MQ --> Providers
    Secrets --> Providers
    Store --> Status["Status API / event stream"]
    Status --> Dev
    Reconciler["Recovery and reconciliation loop"] --> Store
    Reconciler --> Queue
~~~

### 3.1. Component responsibilities

| Component | Responsibility |
| --- | --- |
| Self-service API | AuthN/AuthZ, input validation, idempotency, create operation |
| Policy evaluator | Check eligibility, quota, region, profile, and approvals |
| Operation store | Persist state, request snapshot, step results, and audit |
| Transactional outbox | Write message in the same transaction as the operation |
| Dispatcher | Publish outbox records to the queue |
| Queue | Distribute commands; may deliver at least once |
| Workflow worker | Perform state transitions and step orchestration |
| Provider adapter | Call provider APIs with standard scope and contract |
| Status API | Return state/timeline/next action |
| Reconciler | Find stuck operations, missing messages, and provider drift |

### 3.2. Queue is not the source of truth

Messages can be redelivered, delayed, or processed after a restart. The database holds the authoritative state. Messages contain only the operation ID, event/command ID, and minimal metadata for a worker to fetch the current operation.

### 3.3. Workers do not depend on browser sessions

Once the API returns 202 Accepted, the client can close the terminal or browser. The workflow continues independently of the user session.

## 4. Prerequisites and test environment

Prepare an isolated environment that can be reset. Choose an implementation fitting your organization's toolchain.

### 4.1. Minimum components

- PostgreSQL or a database supporting transactions and unique constraints.
- Durable queue or broker with acknowledgements.
- An API service.
- A worker process.
- Mock providers or sandbox provider APIs.
- Test identity principal and team fixture.
- Structured logging and metrics endpoints.
- Test client to submit and poll operations.

### 4.2. Provider choices

You can use Kubernetes namespaces in a sandbox cluster, cloud resource APIs in a sandbox account, or mock adapters. Multiple cloud providers are unnecessary. A simulated adapter can inject delays, timeouts, duplicate responses, and partial failures to test the workflow.

### 4.3. Access permissions

Create a test principal permitted only to request one staging profile within one tenant. Worker identity needs least-privilege permissions on the sandbox namespace/project. Do not use personal admin credentials or share tokens over chat.

### 4.4. Prepare fixtures

Create:
- Team: `payments-dev`.
- Service: `checkout-api`.
- Environment: `staging`.
- Profile: `standard-staging`.
- Quota: limits on namespaces, CPU, memory, and database size.
- Resource TTL: e.g. 72 hours for lab environments.
- Approver: if the profile requires approval.

### 4.5. Record baseline

Record API request latency, duration of each provider step, retry counts, queue wait times, and manual interventions. You will use these figures when testing failure scenarios.

## 5. Design the request contract

The API must describe developer intent without letting clients decide sensitive permissions or provider identifiers.

### 5.1. Sample request

~~~http
POST /v1/environments HTTP/1.1
Authorization: Bearer <test-token>
Idempotency-Key: payments-dev-checkout-staging-001
Content-Type: application/json

{
  "serviceId": "payments/checkout-api",
  "environment": "staging",
  "profile": "standard-staging",
  "region": "ap-southeast-1",
  "resources": {
    "database": {
      "class": "small"
    },
    "queue": {
      "class": "standard"
    }
  },
  "requestedTtlHours": 72
}
~~~

The token is a placeholder only. Clients must not send `ownerTeamId`, `tenantId`, `privilegedRole`, or cloud account credentials for the backend to trust. The backend resolves those from identity and registries.

### 5.2. Validation rules

- `serviceId` exists and caller has request permission.
- Environment is in the supported set.
- Profile is published and not deprecated.
- Region is in the allowlist.
- Resource classes are permitted by the profile.
- TTL is within policy bounds.
- Quota is sufficient or an approval path exists.
- Resource names are normalized and conflict-free.
- Inputs contain no secret values.

### 5.3. Response 202 Accepted

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-01JQ8M7V
Content-Type: application/json

{
  "operationId": "op-01JQ8M7V",
  "status": "QUEUED",
  "serviceId": "payments/checkout-api",
  "environment": "staging",
  "statusUrl": "/v1/operations/op-01JQ8M7V",
  "submittedAt": "2026-12-01T09:00:00Z"
}
~~~

202 means the request was accepted and the operation record was durably persisted. It does not mean resources have been created or the service is ready.

### 5.4. Status endpoint

~~~http
GET /v1/operations/op-01JQ8M7V HTTP/1.1
Authorization: Bearer <test-token>
~~~

The response can include `status`, `currentStep`, `progress` summary, timestamps, retryability, safe error details, resource references, `nextAction`, and links to docs/runbooks. Only callers authorized for the tenant/service may view the operation.

## 6. Design the operation state machine

The state machine is the contract among the API, workers, status UI, operators, and support. Every transition must have conditions, an actor, and a timestamp.

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> VALIDATING
    VALIDATING --> REJECTED
    VALIDATING --> AWAITING_APPROVAL
    VALIDATING --> QUEUED
    AWAITING_APPROVAL --> REJECTED
    AWAITING_APPROVAL --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> RETRY_WAIT
    RETRY_WAIT --> QUEUED
    RUNNING --> COMPENSATING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> CANCELLING
    CANCELLING --> CANCELLED
    COMPENSATING --> FAILED
    COMPENSATING --> PARTIAL
    FAILED --> [*]
    REJECTED --> [*]
    SUCCEEDED --> [*]
    CANCELLED --> [*]
    PARTIAL --> [*]
~~~

### 6.1. State meanings

| State | Meaning |
| --- | --- |
| ACCEPTED | Operation record has been saved |
| VALIDATING | Checking inputs, identity, and policy |
| AWAITING_APPROVAL | Waiting for authorized approval |
| QUEUED | Ready to be claimed by a worker |
| RUNNING | Worker is executing a step |
| RETRY_WAIT | Step can be retried after backoff |
| CANCELLING | Stopping or cleaning up per policy |
| COMPENSATING | Undoing/reconciling side effects |
| SUCCEEDED | Definition of done achieved |
| FAILED | Ended in failure, no automatic retry |
| REJECTED | Rejected prior to execution |
| CANCELLED | Stopped per defined semantics |
| PARTIAL | Remaining resources or side effects require handling |

### 6.2. Distinguish FAILED from PARTIAL

If the namespace was created but database provisioning failed and cleanup did not finish, the operation should not report `FAILED` as though no side effects occurred. Use `PARTIAL` or an equivalent state with a remediation owner.

### 6.3. Guarded transitions

For example, `RUNNING` → `SUCCEEDED` is valid only when all required steps meet the definition of done. Workers must check the current state/version before writing a transition to prevent stale workers from overwriting newer results.

### 6.4. State version

Each update increments a version or uses optimistic concurrency. Workers update only when the current version matches the version read; conflicts require reloading and re-deciding.

### 6.5. Terminal states

`SUCCEEDED`, `FAILED`, `REJECTED`, `CANCELLED`, and `PARTIAL` have distinct semantics. `PARTIAL` may need a separate remediation workflow; do not delete operation history upon completion.

## 7. Design the durable data model

Operation records must contain enough information for a worker to resume after a restart without depending on process memory.

### 7.1. The operations table

~~~sql
CREATE TABLE operations (
    operation_id        text PRIMARY KEY,
    tenant_id           text NOT NULL,
    service_id          text NOT NULL,
    requester_id        text NOT NULL,
    operation_type      text NOT NULL,
    idempotency_key     text NOT NULL,
    request_hash        text NOT NULL,
    request_json        jsonb NOT NULL,
    status              text NOT NULL,
    current_step        text,
    state_version       bigint NOT NULL DEFAULT 1,
    attempt_count       integer NOT NULL DEFAULT 0,
    submitted_at        timestamptz NOT NULL DEFAULT now(),
    started_at          timestamptz,
    completed_at        timestamptz,
    next_attempt_at     timestamptz,
    lease_owner         text,
    lease_expires_at    timestamptz,
    last_error_code     text,
    last_error_safe     text,
    correlation_id      text NOT NULL,
    expires_at          timestamptz,
    UNIQUE (tenant_id, requester_id, operation_type, idempotency_key)
);
~~~

### 7.2. The operation_steps table

~~~sql
CREATE TABLE operation_steps (
    operation_id       text NOT NULL REFERENCES operations(operation_id),
    step_name          text NOT NULL,
    step_order         integer NOT NULL,
    status             text NOT NULL,
    attempt_count      integer NOT NULL DEFAULT 0,
    provider           text,
    external_ref       text,
    input_hash         text,
    result_json        jsonb,
    started_at         timestamptz,
    completed_at       timestamptz,
    last_error_code    text,
    PRIMARY KEY (operation_id, step_name)
);
~~~

Do not store secret values in `result_json`. Store secret references or provider handles with restricted access.

### 7.3. The operation_events table

~~~sql
CREATE TABLE operation_events (
    event_id          bigserial PRIMARY KEY,
    operation_id      text NOT NULL REFERENCES operations(operation_id),
    event_type        text NOT NULL,
    from_state        text,
    to_state          text,
    actor_type        text NOT NULL,
    actor_id          text,
    event_json        jsonb NOT NULL DEFAULT '{}',
    occurred_at       timestamptz NOT NULL DEFAULT now()
);
~~~

The event log enables building timelines and audits. Do not mutate event history; corrections should be new events.

### 7.4. The outbox table

~~~sql
CREATE TABLE outbox (
    outbox_id         bigserial PRIMARY KEY,
    message_id        text NOT NULL UNIQUE,
    aggregate_id      text NOT NULL,
    event_type        text NOT NULL,
    payload_json      jsonb NOT NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    published_at      timestamptz,
    publish_attempts  integer NOT NULL DEFAULT 0
);
~~~

### 7.5. Indexes and retention

Create indexes on `status`/`next_attempt_at`, `lease_expires_at`, `tenant`/`service`, and outbox `published_at`. Retention must follow audit, privacy, and operational policies. Do not delete operations that still have partial resources or unfinished remediation.

## 8. Idempotency: preventing duplicate requests and duplicate side effects

Clients may time out after the server has saved the operation. When resending the request, the server must recognize it as the same intent.

### 8.1. Idempotency key

Keys are scoped by tenant, requester, operation type, and endpoint/action. Do not use a single global key across all users.

### 8.2. Request hash

Compute a hash from the canonicalized request body and permitted context. If the key matches but the payload hash differs, return `CONFLICT`; do not silently use the new payload.

### 8.3. Expected behavior

| Case | Outcome |
| --- | --- |
| New key | Create operation |
| Same key, same payload | Return existing operation ID |
| Same key, different payload | 409 Conflict |
| First request still running | Return current operation |
| First request already succeeded | Return existing operation result |
| Key past retention window | Per policy, may be treated as a new request |

### 8.4. Provider-level idempotency

API idempotency is insufficient if a worker calls a provider twice. Each step needs a deterministic resource name or provider idempotency token, external reference, and reconciliation logic.

### 8.5. Ambiguous timeouts

If a provider creates a resource but the response is lost, the worker must not assume creation failed. Before retrying, query the provider by deterministic tag/name/operation reference to find an already created resource.

## 9. Transactional outbox: never lose a job

A common bug is committing an operation to the database and then publishing a queue message; if the process dies between the two actions, the operation gets stuck in `QUEUED` with no message.

### 9.1. Atomic write

Within a single transaction:
1. Insert operation.
2. Insert initial event.
3. Insert outbox message.
4. Commit.

If the transaction rolls back, neither the operation nor the outbox record exists.

### 9.2. API pseudocode

~~~python
def submit_environment(request, principal):
    context = authorize_and_resolve_context(request, principal)
    normalized = validate_and_normalize(request, context)
    key = require_idempotency_key()
    request_hash = stable_hash(normalized)

    with database.transaction():
        existing = find_by_idempotency_scope(
            context.tenant_id, principal.id, key
        )
        if existing:
            if existing.request_hash != request_hash:
                raise Conflict("IDEMPOTENCY_KEY_REUSED")
            return existing

        operation = create_operation(
            context=context,
            request=normalized,
            request_hash=request_hash,
            status="ACCEPTED"
        )
        append_event(operation, "OPERATION_ACCEPTED")
        insert_outbox(
            message_id=operation.operation_id + ":start",
            aggregate_id=operation.operation_id,
            event_type="START_ENVIRONMENT",
            payload={"operationId": operation.operation_id}
        )
    return operation
~~~

The pseudocode illustrates the transaction boundary. Handling unique constraint races must rely on database constraints and retrying/reading the existing record after conflict.

### 9.3. Dispatcher

The dispatcher reads unpublished outbox records, publishes messages, and marks them published. If it crashes after publishing but before marking published, the message may be sent again; consumers must remain idempotent.

### 9.4. Queue semantics

Design for at-least-once delivery. Do not rely on assuming a message is delivered exactly once. Deduplicate using message IDs/operation state and step idempotency.

### 9.5. Outbox monitoring

Track the oldest unpublished record, publish attempts, queue lag, and poison messages. A steadily growing outbox backlog signals that the workflow is no longer accepting requests within SLA.

## 10. Worker lifecycle: lease, heartbeat, and recovery

Workers can crash, be redeployed, or lose connectivity to providers. Leases allow another worker to take over an operation after the lease expires.

### 10.1. Claim operation

Workers atomically claim an eligible `QUEUED`/`RETRY_WAIT` operation, assigning `lease_owner` and `lease_expires_at`. Never let two workers own the same operation simultaneously without concurrency guards.

### 10.2. Heartbeat

While running a long step, the worker renews its lease. If it fails to heartbeat before lease expiry, another worker may claim the operation. Step side effects still require idempotency because a lease does not guarantee the old worker stopped immediately.

### 10.3. Checkpoint

After each step:
- Record step status.
- Record external reference.
- Record safe output metadata.
- Append event.
- Update `current_step`/`state_version`.

Upon restart, a worker reads checkpoints and resumes from the unfinished step.

### 10.4. Worker pseudocode

~~~python
def process_operation(operation_id, worker_id):
    operation = claim_with_lease(operation_id, worker_id)
    if operation is None:
        return

    try:
        for step in ordered_steps(operation):
            current = reload_operation(operation_id)
            if current.status in TERMINAL_STATES:
                return
            if step_already_succeeded(operation_id, step.name):
                continue

            renew_lease(operation_id, worker_id)
            mark_step_running(operation_id, step.name)

            result = execute_idempotently(
                operation=current,
                step=step,
                provider_key=step_key(operation_id, step.name)
            )
            persist_step_result(operation_id, step.name, result)
            append_step_event(operation_id, step.name, "STEP_SUCCEEDED")

        verify_definition_of_done(operation_id)
        transition(operation_id, "SUCCEEDED")
    except RetryableError as error:
        schedule_retry(operation_id, classify(error))
    except PartialFailure as error:
        begin_compensation_or_mark_partial(operation_id, error)
    except Exception as error:
        fail_safely(operation_id, error)
    finally:
        release_lease_if_owned(operation_id, worker_id)
~~~

This code is pseudocode only: transactions and concurrency control are needed around claims, transitions, checkpoints, and leases.

### 10.5. Stale workers

An old worker might keep running after its lease expires due to a network partition. Every write must check `lease_owner`/version; provider actions need idempotency and fencing tokens if supported by the provider.

## 11. Split the workflow into provisioning steps

Break an environment into small steps with explicit dependencies. Do not write one long script without checkpoints.

### 11.1. Sample step plan

| Order | Step | Dependency | Result |
| ---: | --- | --- | --- |
| 1 | Validate service and owner | None | Verified identity |
| 2 | Evaluate policy and quota | Step 1 | Approved plan |
| 3 | Create namespace/project | Step 2 | Namespace reference |
| 4 | Apply quota and network policy | Step 3 | Guardrails ready |
| 5 | Create workload identity | Step 3 | Identity reference |
| 6 | Create database/schema | Step 2 | Database reference |
| 7 | Create queue/topic | Step 2 | Queue reference |
| 8 | Create secret references | Steps 5-7 | Secret handles |
| 9 | Register catalog resources | Steps 3-8 | Catalog links |
| 10 | Verify and publish result | Step 9 | Environment ready |

### 11.2. Dependency graph

~~~mermaid
flowchart TD
    Validate["Validate service and owner"] --> Policy["Policy and quota"]
    Policy --> Namespace["Create namespace"]
    Namespace --> Guardrails["Apply quota and network policy"]
    Namespace --> Identity["Create workload identity"]
    Policy --> Database["Create database/schema"]
    Policy --> Queue["Create queue/topic"]
    Identity --> SecretRefs["Create secret references"]
    Database --> SecretRefs
    Queue --> SecretRefs
    Guardrails --> Catalog["Register resource references"]
    SecretRefs --> Catalog
    Catalog --> Verify["Verify environment"]
~~~

### 11.3. Bounded parallelism

Database and queue can be provisioned in parallel after policy approval. However, concurrency must be bounded by tenant, provider quotas, and rate limits. Do not run all steps simultaneously when dependency or capacity constraints apply.

### 11.4. Step contract

Each step defines:
- Input/output schema.
- Preconditions.
- Provider identity/scope.
- Idempotency key.
- Timeout.
- Retry classification.
- Compensation behavior.
- Audit event.
- Verification query.

### 11.5. Deterministic resource naming

Resource names/tags should include stable service ID, environment, and resource kind, without secrets or personal data. Naming must avoid collisions and respect provider limits.

## 12. Provider adapters and resource contracts

Workflows should not depend directly on the specifics of each cloud API. Adapters standardize behavior while preserving needed semantics.

### 12.1. Illustrative adapter interface

~~~typescript
type ProvisionRequest = {
  tenantId: string;
  serviceId: string;
  environment: string;
  operationId: string;
  idempotencyKey: string;
  profile: string;
};

type ProvisionResult = {
  externalId: string;
  resourceName: string;
  status: "READY" | "PENDING";
  observedAt: string;
};

interface NamespaceProvider {
  ensureNamespace(input: ProvisionRequest): Promise<ProvisionResult>;
  getNamespace(externalId: string): Promise<ProvisionResult>;
  deleteNamespace(externalId: string, requestId: string): Promise<void>;
}
~~~

This interface illustrates the contract; production adapters need typed errors, timeouts/cancellation, authorization context, auditing, and provider-specific reconciliation.

### 12.2. Ensure semantics

Prefer operations that ensure desired resource state rather than blind creates. If a resource already exists and ownership tags match, the adapter can return the existing reference. If the resource exists with a different owner, return a conflict and do not take over.

### 12.3. Ownership tags

Attach stable service ID, tenant, environment, operation ID, and a managed-by marker if supported by the provider. Tags aid reconciliation and cleanup, though they do not replace authorization.

### 12.4. External references

Store provider type, account/project, region, external ID, and `observedAt`. Do not return credentials or sensitive raw provider payloads to clients.

### 12.5. Adapter conformance tests

Each adapter must pass the same contract suite: create/ensure, duplicate request, timeout ambiguity, not found, permission denied, rate limit, partial result, and cleanup.

## 13. Retries, backoff, and error classification

Retries are suitable only for transient errors and safely repeatable operations.

### 13.1. Error categories

| Category | Example | Behavior |
| --- | --- | --- |
| Validation | Invalid input | No retry; REJECTED |
| Authorization | Insufficient permissions | No retry; requires owner/access action |
| Policy denial | Region/profile disallowed | No retry; explain policy |
| Quota | Out of quota | Wait for quota/approval or fail per policy |
| Rate limit | Provider 429 | Retry per Retry-After/backoff |
| Timeout | Unclear whether provider created resource | Reconcile before retrying |
| Dependency unavailable | Provider 5xx/network | Bounded retry |
| Conflict | Resource name owned by someone else | Stop and require remediation |
| Permanent provider error | API does not support capability | FAILED or PARTIAL |

### 13.2. Exponential backoff with jitter

An illustrative formula:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n) + jitter
\]

Full jitter between 0 and the exponential cap can prevent workers from retrying in lockstep. Honor `Retry-After` if returned by the provider.

### 13.3. Retry budget

Cap retry count, total duration, and concurrency. When the budget is exhausted, transition to `FAILED` or await an operator depending on classification. Infinite retries cause queue backlogs to grow and overload providers.

### 13.4. Poison messages

Unparseable messages or operations that do not exist must go to dead-letter/quarantine with alerts and an investigation procedure. Do not drop silently.

### 13.5. Retry only after reconciling ambiguous outcomes

A timeout after create might be a success whose response was lost. Query the provider by operation tag/external reference before calling create again.

## 14. Partial failures and compensation

Provisioning multiple resources is a distributed transaction. You cannot assume every provider supports atomic rollback.

### 14.1. Partial failure example

Namespace, quota, and identity succeeded; database succeeded; queue provider failed permanently. The environment has not met the definition of done.

### 14.2. Choosing a compensation policy

There are three options:
- **Compensate all:** delete already-created resources if safe and required by policy.
- **Keep partial:** retain resources, mark `PARTIAL`, and assign remediation to the owner.
- **Forward recovery:** fix the dependency and resume remaining steps.

Choose based on data/state, cost, reversibility, and business impact.

### 14.3. Compensation is not a database transaction rollback

Deleting a cloud resource is an independent side effect that can fail. Compensation also needs idempotency, retries, audits, and its own state.

### 14.4. Do not delete irreversible data

If a database already holds data or a resource is used outside the workflow, do not auto-delete it. Stop at `PARTIAL` and ask the owner/operator to decide.

### 14.5. Partial resource inventory

The operation must store every external resource created, its owner, creation time, and cleanup status. The reconciler needs to know which resources may be cleaned up and which must be kept.

## 15. Security, identity, approvals, and quotas

Provisioning workflows have resource-creation privileges and therefore must enforce security at the API, worker, and provider boundaries.

### 15.1. Resolve caller context

From the verified token, the backend resolves:
- Principal ID.
- Team membership.
- Tenant.
- Service ownership.
- Permitted environments/profiles.
- Requested action.
- Approval requirements.

Never trust these fields if the client sends them in the request body.

### 15.2. Separate identities

Use separate identities for the API, dispatcher, and each provider worker where possible. The API accepting user requests does not need direct permission to create cloud resources. Workers have only the scope needed for supported profiles and environments.

### 15.3. Policy decision before side effects

Policy checks:
- Is caller authorized for the service/team?
- Is the profile permitted in the tenant/region?
- Are resource class and TTL within bounds?
- Is quota sufficient?
- Does data classification require approval?
- Are required tags/owner valid?
- Is the environment frozen or in incident mode?

Persist the policy version, decision, evidence, and approver reference into operation events.

### 15.4. Quota reservation

Under concurrent requests, simply checking quota and then provisioning can exceed limits due to races. Use quota reservations or atomic accounting:
1. Compute current capacity.
2. Reserve the needed amount within a transaction.
3. Provision.
4. Commit actual usage or release the reservation on failure.
5. Reconcile stuck reservations after crashes.

### 15.5. Approvals

Approval is an explicit state in the workflow. Record approver, decision, reason, timestamp, and expiry. When an approval expires or the request payload changes, require re-evaluation by policy.

### 15.6. Secrets

Operation records contain only secret references/handles. Never write secret values to `request_json`, `result_json`, event payloads, logs, or error messages. Redact provider errors before returning them to clients.

### 15.7. Cancellation authorization

Only the requester, service owner, or authorized operator may cancel. Cancellation must inspect current state and executed steps; do not assume stopping a worker finishes cleanup.

## 16. Audit, observability, and developer status

A durable workflow must answer who requested it, what happened, which resources were created, and why an operation is waiting or failed.

### 16.1. Correlation model

Use distinct IDs:
- `operationId`: one environment provisioning request.
- `correlationId`: links logs/events across services.
- `stepId`: one step in the workflow.
- `providerRequestId`: request ID returned by a provider.
- `externalResourceId`: resource at the provider.
- `idempotencyKey`: identifies retries of the same intent.

Do not overload one ID for every purpose.

### 16.2. Structured logs

Log these fields:
- `timestamp`.
- `severity`.
- `service`/`component`.
- `operationId`/`correlationId`.
- `tenantId`/`serviceId`.
- `stepName`/`attempt`.
- `provider`.
- `duration`.
- `errorCode`.
- `workerId`.

Do not log access tokens, secret values, raw request headers, or sensitive payloads.

### 16.3. Metrics

Track:
- Request acceptance rate and latency.
- Queue depth/oldest message age.
- Outbox backlog.
- Operation duration p50/p95/p99.
- Step duration and retry count.
- Operation success/failure/partial rates.
- Lease expiry/stale worker count.
- Provider errors/rate limits/timeouts.
- Compensation/cleanup failures.
- Manual remediation backlog.
- Quota reservation age.

### 16.4. Status timeline

Developers should see:
- Request accepted.
- Validation passed.
- Approval pending/approved.
- Namespace ready.
- Identity ready.
- Database ready.
- Queue ready.
- Catalog updated.
- Environment verification.
- Completed/failed/partial.

Do not display internal stack traces or out-of-scope secret/provider diagnostics.

### 16.5. Next action

The Status API can return:
- `WAIT_FOR_APPROVAL`.
- `RETRY_AFTER`.
- `CONTACT_SERVICE_OWNER`.
- `OPEN_SUPPORT_CASE`.
- `REVIEW_POLICY_DENIAL`.
- `OPERATOR_REMEDIATION_REQUIRED`.

Next actions must match state and authorization. Do not advise users to retry if the operation has unreconciled side effects.

### 16.6. Alerting

Alert on queue backlogs, outbox age, stuck operations, expired leases, repeated provider failures, dead-letter growth, cleanup failures, and partial operations exceeding SLA. Route alerts to capability owners.

## 17. Step-by-step lab: build the operation API

Start with an API that accepts requests, verifies callers, and writes operations/outbox in one transaction.

### 17.1. Step 1 — Create schema

Create the `operations`, `operation_steps`, `operation_events`, and `outbox` tables per Section 7. Add:
- Foreign keys and unique constraints.
- Indexes for polling/recovery.
- Check constraints for status if the schema uses enum/text validation.
- Migration version.
- Retention policy.

### 17.2. Step 2 — Implement authentication/authorization

Create a test principal belonging to `payments-dev`. Verify `serviceId` and `environment` against registries/policies. Write tests for:
- Valid caller.
- Caller not in team.
- Non-existent service.
- Disallowed profile.
- Region not in allowlist.
- Quota exceeded.

### 17.3. Step 3 — Implement idempotency

Send a request with a key. Resend the same payload and key; the response must return the same operation ID. Send a different payload with the same key; the API must return conflict.

### 17.4. Step 4 — Atomic operation + outbox

In one database transaction, insert the operation, `ACCEPTED` event, and outbox message. Inject a database failure before commit and verify no half-written operation exists.

### 17.5. Step 5 — Return 202

Return 202 only after the transaction commits. If the database is unavailable or cannot write the operation, return an appropriate server error; never return 202 for an unpersisted request.

### 17.6. Acceptance checkpoint A

- Operation has a stable ID.
- Request hash and idempotency scope are stored.
- Operation and outbox commit/roll back together.
- Callers only view operations within scope.
- Response includes status URL and correlation ID.
- No secret values in persisted requests.

## 18. Step-by-step lab: dispatcher and queue

The dispatcher turns outbox records into messages. Design so publishing is safely repeatable.

### 18.1. Step 1 — Claim outbox rows

Use appropriate transactions/locking so multiple dispatchers do not process the same row simultaneously. Use `SKIP LOCKED` if supported by the database. Bound batch sizes.

### 18.2. Step 2 — Publish message

Minimal message payload:

~~~json
{
  "messageId": "op-01JQ8M7V:start",
  "eventType": "START_ENVIRONMENT",
  "operationId": "op-01JQ8M7V",
  "schemaVersion": 1,
  "createdAt": "2026-12-01T09:00:00Z"
}
~~~

Do not put entire requests, secrets, or authorization tokens on the queue when workers can read operations from the store.

### 18.3. Step 3 — Mark published

After the broker confirms publish, update `published_at` and attempts. If the dispatcher crashes after publishing before updating, the message may be resent. Workers must deduplicate via operation state.

### 18.4. Step 4 — Consumer acknowledgement

Consumers acknowledge messages only after claiming/persisting processing state. If a worker crashes before ack, the broker redelivers. Never ack immediately upon receiving a message and process only in memory.

### 18.5. Acceptance checkpoint B

- Outbox dispatcher publishes pending records.
- Duplicate messages do not create duplicate operations.
- Broker outages do not lose accepted operations.
- Outbox backlog has metrics/alerts.
- Message payloads contain no secrets or redundant data.

## 19. Step-by-step lab: worker and provider adapters

Workers claim operations, inspect state, run steps, and persist checkpoints.

### 19.1. Step 1 — Implement leases

Use atomic updates/transactions to claim eligible operations. Leases have expiries and worker IDs. Test two workers trying to claim the same operation concurrently.

### 19.2. Step 2 — Implement step runner

Each step reads state before running. If a step already `SUCCEEDED` and its external reference remains valid, skip it. If state is unclear, reconcile with the provider before repeating side effects.

### 19.3. Step 3 — Implement mock adapters

Start with these adapters:
- Namespace provider.
- Workload identity provider.
- Database provider.
- Queue provider.
- Secret reference provider.

Mock adapters should support configurable delays, timeouts, rate limits, permanent errors, success-after-timeout, and partial success.

### 19.4. Step 4 — Persist checkpoints

After each step, write result metadata and external references. If a worker restarts, the new worker must resume from the first unfinished step.

### 19.5. Step 5 — Verify final state

Verify resource existence, owner tags, quota/network policies applied, valid identity scope, database/queue reachable via connection tests, and accurate catalog references.

### 19.6. Acceptance checkpoint C

- Two workers never execute exclusive steps simultaneously.
- Restarting a worker loses no progress.
- Retries do not create duplicate resources.
- Provider timeouts are reconciled.
- Each step has an audit event and external reference.
- Final success relies on verification, not solely provider create responses.

## 20. Design compensation and cleanup

Environments with TTLs need their own lifecycle workflow. Cleanup must also have state, authorization, and audits.

### 20.1. Resource manifest

Each operation keeps a manifest:
- Logical resource ID.
- Provider/account/region.
- External resource ID.
- Owner/service/environment.
- Creation operation.
- Dependency order.
- Cleanup policy.
- Retention/expiry.
- Current observed state.

### 20.2. Cleanup order

Usually clean up in reverse dependency order:
1. Stop or detach consumers.
2. Revoke secret references/credentials per policy.
3. Delete queue/topic after verifying retention.
4. Delete database/schema after backup/retention approval.
5. Delete workload identity bindings.
6. Delete namespace/resource group.
7. Remove catalog references and update lifecycle.
8. Release quota reservations.

Actual order depends on dependencies and data retention; do not automatically delete stateful resources without approval.

### 20.3. TTL controller

The reconciler finds expired environments, notifies owners, checks active usage/exceptions, and creates cleanup operations. TTL is not an unconditional license to delete.

### 20.4. Cleanup idempotency

Cleanup may rerun after timeouts. If a resource is already deleted, the adapter returns a success-equivalent; if a resource belongs to another owner, cleanup halts and raises a conflict.

### 20.5. Retention and audit

Retain operation/event/audit records per policy even after the environment is deleted. Do not delete history along with resources.

## 21. Test strategy for durable workflows

Tests must prove both the happy path and recoverability. A workflow passes only when state, provider, and developer status agree.

### 21.1. Unit tests

- State transition guards.
- Policy validation.
- Request canonicalization/hashing.
- Idempotency scoping.
- Retry classification/backoff.
- Resource naming.
- Compensation ordering.

### 21.2. Integration tests

- Database transactions/outbox.
- Broker publish/ack/redelivery.
- Worker leases and heartbeats.
- Provider adapter contracts.
- Operation status API.
- Authorization/tenant isolation.

### 21.3. End-to-end tests

Create a complete environment in the sandbox, verifying the resource manifest, catalog, identity, endpoints, and cleanup.

### 21.4. Concurrency tests

Send concurrent requests with the same idempotency key and with different keys. Verify one operation for the same key, no quota overrun, and no duplicate resources at providers.

### 21.5. Restart tests

Kill/restart API, dispatcher, and workers at these points:
- Before commit.
- After commit, before publish.
- After publish, before mark-published.
- After provider create, before persisting result.
- After checkpoint, before next step.
- During lease expiration.

### 21.6. Security tests

- Cross-tenant status access.
- Caller lacking service permissions.
- Overly broad worker scope.
- Secret leakage in logs/events.
- Approval bypass.
- Cleaning up resources not belonging to the operation.

## 22. Failure injection and game day

Execute in sandbox/mock providers. For each injected failure, identify which operation is affected and how it recovers.

### 22.1. Failure matrix

| Failure | Injection | Expected behavior |
| --- | --- | --- |
| API crash before commit | Stop API inside transaction | No accepted operation |
| API crash after commit | Stop before response | Client retry gets existing operation |
| Broker unavailable | Block publish | Outbox keeps pending |
| Duplicate message | Re-publish same message ID | Worker creates no duplicates |
| Worker crash | Kill between steps | Lease expiry and resume |
| Provider timeout after create | Drop response | Reconcile resource before retry |
| Rate limit | Return 429/Retry-After | Bounded backoff |
| Permanent denial | Provider returns 403 | No infinite retry |
| Database outage | Block writes | No ack / no false success |
| Compensation failure | Cleanup adapter fails | PARTIAL + remediation owner |
| Approval expired | Expire approval | Do not proceed with privileged step |
| Quota race | Concurrent requests | Reservation prevents oversubscription |

### 22.2. Game day flow

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant API as Self-service API
    participant DB as Operation store
    participant Worker as Worker
    participant Provider as Mock provider
    Dev->>API: Submit request + idempotency key
    API->>DB: Commit operation and outbox
    API-->>Dev: 202 + operation ID
    Worker->>DB: Claim operation and step
    Worker->>Provider: Ensure namespace
    Provider-->>Worker: Created resource
    Note over Worker,Provider: Simulate worker crash before checkpoint
    Worker->>DB: Lease expires without step completion
    Worker->>Provider: Reconcile by operation tag
    Provider-->>Worker: Existing resource found
    Worker->>DB: Persist external reference and continue
    Dev->>API: Get operation status
    API-->>Dev: Current step and safe next action
~~~

### 22.3. What to observe

- Are there duplicate resources?
- Does the operation get stuck?
- Is the lease released/expired?
- Does the new worker reconcile before retrying?
- Does the event log have an accurate timeline?
- Does the Status API display pending/partial properly?
- Are alerts fired when operations exceed SLA?
- Does manual remediation have an owner?

### 22.4. Stop conditions

Stop the game day if there are side effects outside the sandbox, cross-tenant access, secret exposure, resource deletions outside the manifest, or queue backlogs affecting shared services.

## 23. Troubleshooting and runbook

Runbooks must guide operators to locate operations, determine state, and recover safely.

### 23.1. Operation stuck in QUEUED

Check:
- Has the outbox record been published?
- Does the queue have a backlog or consumer lag?
- Did the message land in the dead-letter queue?
- Do workers have capacity?
- Is the operation held by a stale lease?

Do not create a new operation just to "retry".

### 23.2. Operation stuck in RUNNING

Check:
- `lease_owner` and `lease_expires_at`.
- Worker heartbeat.
- `current_step` and step attempts.
- Provider request status.
- Stale worker logs.
- Provider resource state.

Reclaim only after verifying the old worker is no longer executing or fencing/concurrency protection is in place.

### 23.3. Provider timeout

Query the provider by deterministic name/tag/external reference. If the resource exists and ownership matches, persist the reference and proceed. If the outcome cannot be determined, move to `NEEDS_RECONCILIATION` or an equivalent state.

### 23.4. PARTIAL operation

List created resources, failed steps, cleanup status, and owner. Decide between retry, forward recovery, or compensation. Record a remediation event and never delete operation history.

### 23.5. Manual retry

Manual retries must:
- Authenticate the operator.
- Verify the error is retryable.
- Reconcile provider state.
- Preserve idempotency keys.
- Record actor/reason.
- Emit an audit event.
- Cap attempts.

### 23.6. Support evidence

Provide operation ID, correlation ID, current step, error code, timestamps, provider request IDs, and safe diagnostics. Do not attach tokens/secret values.

## 24. Security and operational hardening

Before moving from lab to an internal pilot, harden the components.

### 24.1. API hardening

- Authentication/authorization on every endpoint.
- Request size/schema limits.
- Rate limiting per principal/tenant.
- Idempotency key validation.
- CSRF/CORS if browser clients exist.
- Input sanitization.
- Safe error responses.
- Audit and abuse detection.

### 24.2. Worker hardening

- Dedicated workload identity.
- Least-privilege provider scopes.
- Network egress restrictions.
- Queue message validation.
- Secret retrieval via secret manager.
- Concurrency/resource limits.
- Graceful shutdown and lease handling.
- Dependency patching.

### 24.3. Database/broker hardening

- Encryption in transit/at rest.
- Backup/restore.
- Least-privilege database roles.
- Retention and partitioning strategy.
- Broker auth/ACL.
- Dead-letter retention.
- Disaster recovery.
- Connection pool limits.

### 24.4. SLOs and capacity

Define:
- API acceptance availability.
- Queue wait time.
- Operation completion latency.
- Provider step success.
- Recovery time.
- Partial operation rate.
- Cleanup success.
- Backlog age.

Do not commit to an operation completion SLA independent of provider dependencies without dependency budgets and degraded behaviors.

### 24.5. Release safety

Deploy API/worker versions compatible with message schemas. Version messages, make backward-compatible changes, canary workers, drain old messages, and support rollbacks. Never deploy a new worker that misreads queued payloads.

## 25. Overall acceptance criteria

The lab is complete when the following behaviors are demonstrated.

| Area | Acceptance criterion |
| --- | --- |
| API | Returns 202 after durable commit; provides status URL |
| AuthZ | Callers request and view operations strictly within scope |
| Idempotency | Retries with same key/payload return existing operation |
| Conflict | Same key, different payload returns 409 |
| Outbox | Operation and outbox share the same transaction |
| Queue | Duplicate delivery handled safely |
| Worker | Leases, heartbeats, and checkpoints work |
| Recovery | Restarted worker resumes from unfinished step |
| Provider | Ensure/reconcile avoids duplicate resources |
| State machine | Valid transitions; terminal states not overwritten |
| Partial failure | PARTIAL/compensation maintains resource manifest |
| Security | No secret values stored/logged |
| Policy | Quotas, ownership, regions/profiles enforced |
| Audit | Actor, operation, step, and provider references have events |
| Observability | Correlation ID links API/queue/worker/provider |
| UX | Status and next action reflect real state |
| Cleanup | TTL/cleanup has approval, idempotency, and audit |

### 25.1. Evidence to save

- Sanitized API requests/responses.
- Operation timeline.
- Database records for operations/outbox/events.
- Worker logs by correlation ID.
- Provider resource manifest.
- Test outputs.
- Failure injection observations.
- Cleanup confirmation.
- Known limitations and next actions.

### 25.2. Definition of done

Developers can request, track, and receive results; operators can diagnose and recover; platform owners can prove idempotency, audit, security, and cleanup.

## 26. Extension exercises

After completing the core lab, choose one or more extensions.

### 26.1. Approval workflow

Add `AWAITING_APPROVAL` with approver groups, expiry, rejection reasons, and audits. Test expired approvals and out-of-scope approvers.

### 26.2. Quota reservation

Build atomic reservations for CPU/memory/database units. Test 20 concurrent requests when quota suffices for only 5.

### 26.3. Multi-region

Extend profiles for two regions with region-specific quotas, provider adapters, and placement policies. Handle one region becoming unavailable.

### 26.4. Resource updates

Add profile/scale update operations. Distinguish desired state, observed state, drift, and concurrent updates.

### 26.5. Environment extension

Allow TTL extensions. Check owner permission, max TTL, cost impact, and cleanup schedules.

### 26.6. Manual remediation

Build operator actions to resume/compensate `PARTIAL` operations. Require reason, approval, and audit.

### 26.7. Event stream

Expose operation events over SSE/webhooks. Handle reconnects, duplicate events, cursors, and authorization.

## 27. Common anti-patterns

### 27.1. Holding the HTTP request open until provisioning finishes

Requests easily time out and depend on the browser. **Return 202 after durable commit and provide a status API.**

### 27.2. Writing to the database and publishing to the queue separately

Crashing between the two steps loses jobs. **Use a transactional outbox.**

### 27.3. Assuming the queue is exactly-once

Duplicate delivery can still occur. **Design idempotent consumers and provider steps.**

### 27.4. Storing only the final status

You lose visibility into where the operation stopped. **Persist step checkpoints and event history.**

### 27.5. Keeping worker state in memory

Restarts lose progress. **Persist operation/step state and leases.**

### 27.6. Retrying every error

403, validation, and conflict errors do not resolve on retry. **Classify retryable vs permanent errors.**

### 27.7. Retrying create after timeout without reconciling

May create duplicate resources. **Query the provider by deterministic reference first.**

### 27.8. Deleting everything when one step fails

May delete resources holding data or shared by others. **Choose compensation policies based on reversibility and ownership.**

### 27.9. Calling PARTIAL as FAILED

Hides remaining resources. **Expose partial resources and a remediation owner.**

### 27.10. Trusting tenant ID from the frontend

Can lead to cross-tenant provisioning. **Resolve tenant from verified identity and enforce at backend/provider.**

### 27.11. Logging entire provider responses

Can expose secrets or sensitive data. **Redact and store only safe diagnostic fields.**

### 27.12. Cleaning up by name without verifying ownership

Can delete another service's resources. **Use manifests, owner tags, and authorization.**

## 28. Pre-pilot operational checklist

1. API acceptance only after durable commit?
2. Idempotency scope and request hash explicit?
3. Unique constraints preventing concurrent duplicates?
4. Outbox dispatcher has recovery?
5. Queue has DLQ and monitoring?
6. Workers have leases/heartbeats/fencing?
7. Step checkpoints and event history present?
8. Provider adapters support ensure/reconcile?
9. Retry budget/backoff/jitter configured?
10. Partial failure/compensation implemented?
11. Quota reservation prevents races?
12. Approvals include expiry/actor/reason?
13. Least privilege for API/workers/adapters?
14. Secrets strictly as references?
15. Tenant isolation tested?
16. End-to-end audit/correlation across systems?
17. SLOs/alerts for stuck operations?
18. Retry/reconcile/cleanup runbooks exist?
19. Database and broker backup/restore tested?
20. Message schema compatibility managed?
21. TTL/cleanup has owners and approvals?
22. Pilot cohort and resource budgets clear?
23. Stop conditions and rollbacks defined?
24. Support/on-call capacity ready?

## 29. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, provisioning environments and supporting resources is a long-running workflow with multiple dependencies and side effects. An API returning early success or a sequential script cannot ensure reliability. The system requires a durable operation store, state machine, transactional outbox, durable queue, workers with leases/checkpoints, idempotent provider adapters, bounded retries, reconciliation, and audited compensation.

The reference execution flow is **authenticate/authorize → validate/policy/quota → persist operation + outbox → dispatch command → claim lease → execute/checkpoint each step → verify resources → publish status → reconcile/clean up per lifecycle**. Portals or CLIs are merely clients; the database holds operation state, providers hold resource state, and the policy engine holds decision evidence. Across timeouts, duplicate messages, or worker restarts, the workflow must resume without creating duplicate resources or reporting false success.

The lab is complete when developers can track operations to outcomes, operators can handle partial failures, and platform owners can prove security, idempotency, auditability, recovery, and cleanup. These principles form the foundation for scalable, operable self-service provisioning in an IDP.
