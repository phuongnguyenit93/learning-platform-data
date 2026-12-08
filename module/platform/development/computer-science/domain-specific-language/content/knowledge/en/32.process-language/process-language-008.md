# Parallel Branches in Process DSLs

## Learning objectives

After this lesson, learners can:

- Explain parallel branches in a process DSL and distinguish them from sequential conditional branches.
- Describe how a workflow spawns multiple branches from a fork point and synchronizes at a join point.
- Distinguish AND-split, AND-join, XOR, OR, and join policies such as all, any, and quorum.
- Design input data, local variables, outputs, and shared state across branches.
- Control race conditions, data overwrites, completion ordering, and concurrency limits.
- Handle errors, timeouts, retries, cancellations, and compensation when one branch fails.
- Build nested parallel branches and avoid deadlocks or worker exhaustion.
- Persist checkpoints, recover, and resume workflows with multiple active branches.
- Monitor, explain, and test parallel behavior in asynchronous or distributed environments.

## 1. What is a parallel branch?

A parallel branch is an execution flow created when a process splits work into multiple parts that can proceed independently. Branches start from the same point in a workflow, can run concurrently, and typically meet at a synchronization point before the process continues.

For example, when processing an order, the system can concurrently:

- Check inventory.
- Authorize payment.
- Evaluate fraud risk.
- Calculate shipping fees.

These tasks can execute independently because they read different data or call separate services. Once the required results are ready, the workflow decides whether to proceed with creating the order or reject it.

A process DSL can express this as:

~~~text
workflow "process_order" {
    parallel {
        branch "inventory":
            checkInventory(order)

        branch "payment":
            authorizePayment(order)

        branch "risk":
            evaluateRisk(order)
    } join all

    createOrder(order)
}
~~~

The syntax above merely illustrates the idea. Each DSL may choose different keywords, yet must clearly express the branch start point, branch body, and synchronization rules.

Parallel branches reduce wait time when tasks are independent, improve utilization of services or workers, and model the natural structure of the process. However, they also introduce synchronization, data sharing, partial failures, timeouts, and completion-order challenges.

## 2. Parallel, concurrent, and sequential

Three concepts are often conflated:

- **Sequential:** subsequent work starts only after preceding work finishes.
- **Concurrent:** multiple tasks can coexist and make progress over overlapping time intervals.
- **Parallel:** multiple tasks literally execute at the exact same instant, typically across multiple CPU cores or workers.

A workflow can run concurrently without running in parallel across multiple CPUs. For example, an asynchronous runtime can interleave multiple I/O tasks on a single thread.

For a DSL designer, what matters is workflow semantics: which branches are permitted to progress independently, when they synchronize, and which data is shared. The runtime decides whether to use threads, coroutines, event loops, or distributed workers.

### 2.1. When to use parallel branches

- Independent checks that can run at the same time.
- A process waiting on approvals from multiple parties.
- Multiple data sources that need to be queried concurrently.
- Preparatory tasks that can run before a joint decision is made.
- A workflow dispatching work to multiple workers or services.

### 2.2. When not to split branches

If step B requires the result of step A, those two steps have a dependency and must be chained sequentially or connected via an explicit data-passing mechanism.

For example, final tax cannot be computed before knowing the goods total if tax calculation directly depends on the subtotal. Independent calculations can run in parallel, but must synchronize before aggregation.

### 2.3. Parallelism does not automatically make processes faster

If branches contend on the same database lock, a rate-limited API, or a small worker pool, spawning many branches can increase processing time. Measure actual timings and identify bottleneck resources.

## 3. Fork and Join

The two foundational constructs of parallel branches are fork and join.

- **Fork:** creates multiple branches from a single point in a workflow.
- **Join:** synchronizes branches and decides when the main flow may continue.

Diagram:

~~~text
              Start
                |
              Fork
           /    |    \
          v     v     v
       Branch A B     C
          |     |     |
          v     v     v
           \    |    /
               Join
                |
             Continue
~~~

### 3.1. Fork

When a workflow reaches a fork, the runtime creates an execution path for each branch. Each path can have its own branch ID while remaining linked to the same workflow instance and fork instance.

A fork needs to determine how many branches are created, whether branches start immediately or get queued, what data is passed to each branch, whether each branch has its own deadline, and whether there is a concurrency cap on active branches.

### 3.2. Join

A join receives completion signals from branches and applies a synchronization policy. It can wait for all branches, only one branch, a minimum count, or a custom condition.

The join needs to know which branches were actually activated. This is especially important for conditional branches or dynamically generated branches.

### 3.3. Fork ID and branch ID

A workflow can contain multiple forks, including nested forks. Therefore, each fork invocation needs a unique identifier. A branch ID identifies a branch belonging to a specific fork.

Illustrative state structure:

~~~text
ForkInstance {
    forkId
    workflowInstanceId
    expectedBranches
    completedBranches
    failedBranches
    joinPolicy
}
~~~

Do not rely solely on branch names to distinguish them if the same branch can run multiple times inside loops or across different instances.

### 3.4. Completion signal

When a branch ends, the runtime emits a completion signal containing the branch ID, status, result, and metadata. The join uses these signals to update aggregated state.

A branch completing does not equate to the branch succeeding. Distinguish `SUCCEEDED`, `FAILED`, `CANCELLED`, `TIMED_OUT`, or equivalent states.

## 4. AND-split and AND-join

An AND-split activates all outgoing branches. An AND-join waits for all required branches to finish.

Example:

~~~text
parallel {
    branch "credit_check":
        checkCredit(customer)

    branch "identity_check":
        verifyIdentity(customer)

    branch "address_check":
        verifyAddress(customer)
} join all
~~~

The workflow continues only when all three branches complete under the `all` policy.

### 4.1. Synchronization condition

For an AND-join, a simple condition is:

~~~text
completedCount == expectedCount
~~~

However, in real workflows, `expectedCount` must accurately reflect activated branches. If a branch was intentionally skipped while the join still waits for it, the workflow hangs.

### 4.2. Completed successfully vs. completed in any state?

A `join all` can mean:
- Wait for all branches to finish, whether succeeded or failed, and then evaluate outcomes.
- Proceed only if all branches succeeded.
- Cancel remaining branches immediately when one branch fails.

These are distinct policies. The DSL needs to distinguish `join all completed` from `join all succeeded` or provide a separate failure policy.

### 4.3. AND-join in process graphs

In workflows with multiple paths, an AND-join should not statically count every possible incoming edge in the diagram. It needs to know which branches were activated in the current run. Otherwise, unselected conditional branches could cause the join to wait forever.

## 5. XOR, OR, and other branching types

Not every branch point spawns parallel work.

### 5.1. XOR-split

Exclusive OR (XOR) selects exactly one branch based on conditions:

~~~text
choose {
    when order.total > 1000000:
        route "manual_review"

    otherwise:
        route "automatic_review"
}
~~~

Only one path is chosen, so this is an alternative choice rather than parallel fan-out.

### 5.2. OR-split

Inclusive OR (OR) can activate one or more branches depending on conditions:

~~~text
parallel choose {
    when customer.isVip:
        branch "vip_service":
            prepareVipService(customer)

    when order.requiresGiftWrap:
        branch "gift_wrap":
            prepareGiftWrap(order)

    when order.requiresExportDocs:
        branch "export_docs":
            prepareExportDocuments(order)
} join activated all
~~~

Zero branches might be activated if no condition matches, unless the DSL requires a default branch.

### 5.3. OR-join

An OR-join must wait for all branches that were activated, not all branches defined in the workflow. This is why the runtime must track the activation set.

### 5.4. Comparison table

| Type | Branches activated | Continuation condition |
|---|---:|---|
| XOR-split | Exactly one | Selected branch completes |
| AND-split | All branches | Per `join all` policy |
| OR-split | One or more | Join waits for all activated branches |
| Dynamic fan-out | Count depends on data | Join waits for spawned branch set or per policy |

### 5.5. Avoid ambiguous "OR" naming

A DSL should use explicit policy names like `join activated all`, `join any success`, or `join quorum 3`. The phrase `join any` alone may leave unclear whether remaining branches are canceled or keep running.

## 6. Join policies

A join decides when the workflow is permitted to continue after a fork.

### 6.1. Join all

Waits for all activated branches to finish:

~~~text
parallel {
    branch "a": taskA()
    branch "b": taskB()
    branch "c": taskC()
} join all
~~~

Suitable when every result is needed.

### 6.2. Join all succeeded

Proceeds successfully only if all branches succeed. On error, the workflow moves to an error path or executes compensation.

### 6.3. Join any completed

Continues as soon as the first branch finishes, regardless of success or failure. What happens to remaining branches must be specified.

### 6.4. Join first success

Continues when the first branch succeeds. If one branch fails, the engine can wait for others. If all fail, the join enters an error state.

### 6.5. Join quorum or N-of-M

Waits for at least N branches to succeed:

~~~text
parallel {
    branch "replica_a": readReplica("A")
    branch "replica_b": readReplica("B")
    branch "replica_c": readReplica("C")
} join quorum 2
~~~

Suitable for voting processes or reading data from multiple replicas. Quorum must clarify whether it counts successes or all completed outcomes.

### 6.6. Join condition

A DSL can permit a decision expression:

~~~text
join when successfulBranches >= 2
~~~

The condition must be evaluated on every completion signal. Restrict expressions to avoid side effects or unauthorized state access.

### 6.7. Join timeout

A join can have a time limit:

~~~text
join all timeout 30 minutes
~~~

Upon expiration, the engine needs a policy: fail, continue with partial results, drop slow branches, or escalate to manual review.

### 6.8. Selection table

| Need | Suggested policy |
|---|---|
| All results required | all succeeded |
| Only one response needed | first success |
| First response regardless of status | any completed |
| Majority or minimum vote count | quorum N |
| Wait for conditionally activated branches | activated all |
| Deadline with partial results acceptable | join condition combined with timeout |

## 7. Dynamic parallel branches (dynamic fan-out)

Some workflows do not know the branch count ahead of time. Branch count can depend on the number of items in a collection or the number of required reviewers.

Example:

~~~text
parallel for reviewer in request.reviewers {
    branch reviewer.id:
        collectApproval(reviewer, request)
} join all
~~~

If the request has five reviewers, the runtime creates five branch instances.

### 7.1. Determining the branch set

Dynamic fan-out must snapshot the item set at fork time. A collection snapshot prevents the collection from mutating mid-fork.

### 7.2. Empty branch set

If the collection is empty, `join all` can complete immediately since there are no branches to wait for. However, some processes require at least one reviewer. That constraint should be validated separately.

### 7.3. Concurrency limits

If there are thousands of items, launching thousands of tasks at once can exhaust resources. Enforce a limit:

~~~text
parallel for item in items
    maxConcurrency = 20
{
    process(item)
} join all
~~~

The runtime can track all logical branches while executing at most 20 branches at a time.

### 7.4. Per-item results

Each branch should return results keyed by a stable identifier such as reviewer ID or item ID. Never rely on completion order to match results back to input elements.

### 7.5. Partial fan-out

Some workflows can stop spawning branches once a condition is reached, such as having enough approvals. In that case, the runtime needs to record the created branch set and why remaining branches were not spawned.

## 8. Branch data scope

At a fork, workflow data is shared or passed into branches. Scope design dictates what values each branch can read and write.

### 8.1. Shared input data

Branches often read the same snapshot:

~~~text
parallel {
    branch "payment":
        authorizePayment(orderSnapshot)

    branch "inventory":
        reserveItems(orderSnapshot)
}
~~~

If `orderSnapshot` is immutable, branches can read safely without update contention.

### 8.2. Branch-local variables

Each branch should have its own local scope:

~~~text
parallel {
    branch "payment":
        let paymentResult = authorizePayment(order)

    branch "inventory":
        let inventoryResult = reserveItems(order)
}
~~~

`paymentResult` does not automatically exist in the `inventory` scope. Results must be exported via an output or merge contract.

### 8.3. Branch outputs

A branch can declare an output:

~~~text
branch "payment" {
    output payment = authorizePayment(order)
}
~~~

The join collects outputs by branch ID and produces a result structure:

~~~text
ParallelResult {
    payment
    inventory
    risk
}
~~~

### 8.4. Avoid mutable global variables

If every branch writes to a shared global variable, outcomes can depend on execution timing. Instead, have each branch return its own output and perform aggregation at the join.

### 8.5. Snapshots and versions

A fork can capture a data snapshot at version `V`. Having branches read the same snapshot keeps results consistent. If reading live latest data is required, specify it explicitly and account for branches seeing different versions.

## 9. Merging results and handling concurrent writes

Once branches finish, the workflow may need to combine outputs.

### 9.1. Field-level merging

If each branch updates a separate field, results can be merged cleanly:

~~~text
merge {
    paymentStatus = payment.status
    inventoryStatus = inventory.status
    riskLevel = risk.level
}
~~~

### 9.2. Merge strategy

If multiple branches write to the same key, the DSL needs an explicit strategy:

- **Reject conflict:** raise an error if multiple values write the same key.
- **First writer wins:** retain the first written value.
- **Last writer wins:** retain the last written value under a defined order.
- **Priority wins:** choose the result from the higher-priority branch.
- **Reducer:** combine values using operations like sum, min, max, or a custom reducer.
- **Manual resolution:** route to a conflict-resolution step.

Last-writer-wins should not rely on raw thread-write timing if reproducible results are needed. Relying on completion order can change outcomes across runs.

### 9.3. Reducer

Example summing outputs:

~~~text
merge totalCost using sum(branch.totalCost)
~~~

Reducers should be deterministic and ideally associative if the engine can combine results in arbitrary order.

### 9.4. Conflict detection

An engine can track each branch's write set. At join time, it detects two branches modifying the same key and applies the merge policy.

### 9.5. Optimistic concurrency

If branches update a shared database record, version checks or compare-and-set can be used. A branch reading version 4 only commits if version is still 4. If another branch wrote version 5, the update must retry or report a conflict.

### 9.6. No silent implicit merges

If two branches write the same field and the DSL defines no merge rule, the runtime should raise an error rather than silently picking an unstable value.

## 10. Synchronization and barriers

A barrier is a point where branches must meet before proceeding.

### 10.1. Basic barrier

~~~text
parallel {
    branch "a": prepareA()
    branch "b": prepareB()
    branch "c": prepareC()
}
barrier
continueWorkflow()
~~~

The barrier opens only when the synchronization condition is met.

### 10.2. Countdown barrier

The runtime can initialize a counter equal to the number of expected branches. Each completion signal decrements the counter once. When it reaches 0, the barrier opens.

You must prevent a duplicate completion signal from decrementing the counter twice. Track completion per branch ID using atomic updates.

### 10.3. Repeated barriers

Some workflows loop through multiple rounds, each with its own barrier. Bind barriers to iteration IDs so signals from an earlier round cannot accidentally open a later barrier.

### 10.4. Barriers and timeouts

Barriers need deadlines or timeout policies if a branch can hang. Otherwise, the workflow could wait indefinitely.

### 10.5. Join vs. barrier level of abstraction

A barrier typically describes a low-level synchronization mechanism for running tasks. A workflow join can additionally enforce business policies like quorum, first success, cancellation, or partial result handling.

## 11. Errors in parallel branches

One branch can fail while other branches are still running. The workflow must define behavior for the entire fork.

### 11.1. Fail-fast

When a branch errors, the engine marks the fork failed and requests cancellation of remaining branches if possible:

~~~text
parallel {
    branch "payment": authorizePayment(order)
    branch "inventory": reserveItems(order)
} join all failure failFast
~~~

Fail-fast reduces waiting time, though it does not guarantee other tasks stop instantaneously.

### 11.2. Wait-all then fail

The engine waits for all branches to finish and then aggregates errors. This helps when collecting all failures or performing per-branch cleanup.

### 11.3. Partial success

A workflow can accept partial results:

~~~text
join quorum 2
on insufficientResults:
    route "manual_review"
~~~

Define which results count as sufficient and how remaining branches are handled.

### 11.4. Branch-level error handler

Each branch can have its own handler:

~~~text
branch "shipping_quote" {
    try:
        quoteShipping(order)
    catch Timeout:
        output quote = defaultQuote
}
~~~

Local handlers can turn errors into fallback results. Distinguish legitimate fallbacks from hiding critical errors.

### 11.5. Fork-level error handler

A fork-level handler can receive the list of errors, succeeded outputs, and each branch's status. It decides on retries, compensation, manual review, or failing the workflow.

### 11.6. Error aggregation

When multiple branches fail, the engine can construct a `ParallelFailure` containing fork ID, list of branch IDs, error codes and messages, failure timestamps, retry counts, succeeded branches, and partial outputs.

Avoid keeping only the last error if root-cause investigation is needed.

## 12. Timeouts and deadlines

Timeouts limit the waiting duration for an individual branch or the entire fork.

### 12.1. Branch timeout

~~~text
branch "credit_check" {
    timeout = 15 seconds
    checkCredit(customer)
}
~~~

If the branch fails to finish within the allowed time, it moves to a timed-out state.

### 12.2. Fork deadline

~~~text
parallel {
    branch "a": taskA()
    branch "b": taskB()
} join all timeout 2 minutes
~~~

A fork-level deadline bounds total waiting time. A branch with its own timeout can finish (or time out) before the overall deadline.

### 12.3. Timeout does not mean stopping the task

A timeout may only mean the runtime stopped waiting for the result. An external service can continue processing the request. Therefore, cancellation must be dispatched separately and the target system must support it to actually halt work.

### 12.4. Deadline propagation

When a branch calls downstream services, remaining deadlines should be propagated downward so child tasks do not outlive the parent workflow.

### 12.5. Clocks and time

Use a clock abstraction for testing timeouts. In distributed workflows, clocks across machines can drift; compute deadlines against reliable time sources and account for clock skew.

## 13. Cancellation and stopping remaining branches

Cancellation is a request to terminate running work.

### 13.1. Cooperative cancellation

A branch checks a cancellation token at safe points. Once marked, the branch stops and runs necessary cleanup.

### 13.2. Cancellation propagation

If a parent workflow is canceled, cancellation can propagate down to child branches and any tasks they started.

### 13.3. Cancellation is not rollback

Stopping a task does not automatically reverse database updates, sent emails, or requests that already reached external systems. Those side effects require transactions or compensating actions.

### 13.4. Grace period

A runtime can give branches a short grace period to clean up before marking them canceled. If the grace period expires, branches can move to an intervention-needed state.

### 13.5. Cancellation race

A branch may finish right as a cancellation arrives. The runtime needs a rule specifying whether final state is decided by event order, result commit, or cancellation acknowledgement. State updates must be atomic so two terminal states are never written simultaneously.

## 14. Retry and idempotency in parallel branches

One branch can retry independently of other branches.

### 14.1. Branch-level retry

~~~text
branch "payment" {
    retry {
        maxAttempts = 3
        backoff = exponential
        retryOn = [TIMEOUT, TEMPORARY_UNAVAILABLE]
    }
    authorizePayment(order)
}
~~~

Retry policies must define retryable errors, maximum attempts, backoff delays, and termination criteria.

### 14.2. Idempotency key

If a payment request times out, the runtime may not know whether the transaction succeeded. Resending with the same idempotency key lets the target service recognize it as the same logical operation if supported.

### 14.3. Retrying the entire fork

Retrying an entire fork can re-run already-succeeded branches. This is hazardous when branches create side effects. Use this only if every branch is idempotent or the runtime caches and reuses results of completed branches.

### 14.4. Retrying only failed branches

A safer approach is retrying only failed branches while keeping committed results of succeeded branches. Branch states and versions must be persisted to resume accurately.

### 14.5. Backoff and jitter

Many branches retrying together after an infrastructure fault can cause traffic spikes. Exponential backoff and jitter spread retry attempts out.

## 15. Compensation and sagas

When multiple branches perform side effects across different systems, a single database transaction cannot roll everything back.

Example:
- The payment branch authorizes funds.
- The inventory branch reserves stock.
- The loyalty branch awards points.

If inventory fails after payment authorized funds, the workflow needs a compensating action to release the authorization hold.

### 15.1. Compensating action

Each action can declare a compensation:

~~~text
reserveInventory(order)
compensate:
    releaseInventory(order)
~~~

Compensating actions are new business operations, not history deletion or physical rollback across every system.

### 15.2. Saga

A saga splits a process into local transactions. When a step fails, the system executes corresponding compensations per policy.

### 15.3. Per-branch compensation

Each succeeded branch can register a compensation. If the fork fails, the runtime determines which branches produced side effects and runs compensation for them.

### 15.4. Compensation ordering

A policy can execute compensations in reverse commit order or by dependency graph. If branches are independent, compensations can run in parallel while still respecting resource limits and dependencies.

### 15.5. Compensation can also fail

If a compensating action errors, the workflow must persist `COMPENSATION_REQUIRED` or an equivalent state, retry, and provide a manual intervention path. Never mark the entire process as successfully rolled back while compensation remains incomplete.

## 16. Structured concurrency and branch lifecycle

Structured concurrency is the principle of organizing child tasks within a clear parent scope. Branches created inside a block have lifecycles bound to that block.

A model:

~~~text
parallel {
    branch "a": taskA()
    branch "b": taskB()
} join all
~~~

The block completes only when the join policy is satisfied and all scoped branches have been resolved according to rules.

### 16.1. Avoiding orphaned tasks

If a branch spawns child tasks and terminates without tracking them, background work may continue after the parent workflow ends. The runtime should require child tasks to belong to a scope or be explicitly detached.

### 16.2. Parent-child cancellation

Canceling a parent workflow normally propagates down to child branches. Conversely, one failing child branch does not automatically cancel the parent; that depends on the failure policy.

### 16.3. Resource cleanup

Scopes must guarantee release of locks, connections, temporary files, or leases when a branch finishes, is canceled, or times out.

### 16.4. Nested scopes

A branch can spawn nested forks. Child forks must be joined or detached under explicit semantics before the parent branch completes.

## 17. Concurrency limits and resource orchestration

Spawning too many branches can overload the system.

### 17.1. Max concurrency

~~~text
parallel for item in items
    maxConcurrency = 10
{
    process(item)
}
~~~

At most ten branches execute at once. Remaining branches wait in a queue.

### 17.2. Semaphore

Semaphores cap how many tasks access a shared resource concurrently. For instance, allow at most five simultaneous requests to the payment service.

### 17.3. Worker pools

The runtime can use worker pools to process branches. Pool sizes and queue capacities must be tuned to workload profiles.

### 17.4. Backpressure

If branches are spawned faster than they can be processed, the runtime needs backpressure or fan-out limits. Otherwise, queues and memory can grow unboundedly.

### 17.5. Resource isolation

One branch running heavy queries should not monopolize resources and starve other branches. CPU, memory, connection, or execution slot quotas can be enforced.

### 17.6. Fairness

If one workflow continuously spawns many branches, it can starve workers from other workflows. Schedulers can use fair queuing, tenant quotas, or weighted scheduling.

## 18. Deadlocks and inter-branch dependencies

Deadlocks occur when branches wait on each other or on resources that neither can release.

### 18.1. Circular waits

Example:
- Branch A holds lock X and waits for lock Y.
- Branch B holds lock Y and waits for lock X.

Neither can make progress.

### 18.2. Improper nested joins

A branch waits for a child fork to finish, while the child fork waits for a signal that only the parent branch can emit after the join. This forms a dependency cycle.

### 18.3. Exhausted worker pools

If all workers are blocked waiting on queued child tasks while no free workers remain to execute those child tasks, the system can suffer starvation or deadlock depending on the runtime.

### 18.4. Prevention measures

- Validate dependency graphs before running.
- Enforce consistent lock acquisition ordering.
- Never hold locks while waiting on slow services or human tasks.
- Use async waits instead of blocking workers.
- Cap fork nesting depth.
- Use timeouts and deadlock detection where appropriate.
- Avoid circular dependencies across branch outputs.

### 18.5. Distinguishing deadlocks from slow tasks

A slow branch that is still making progress is not deadlocked. Monitoring should inspect wait states, dependencies, and idle durations without progress to tell them apart.

## 19. Completion order and determinism

Parallel branches can finish in a different order than declared.

For instance, branch B runs in 100 ms while branch A takes 2 seconds. B will likely finish before A even though A was written first.

### 19.1. Completion order

Completion order is the order in which branches actually finish. It depends on resources, networks, scheduling, and data.

### 19.2. Declaration order

Declaration order is the order branches appear in the DSL. It can be used for displaying results or breaking ties, yet does not match completion order.

### 19.3. Stable results

If results are collected into a list, sort by branch key or input order if deterministic output is desired. Never default output order to completion timing.

### 19.4. Deterministic merging

Reducers should produce deterministic results. With floating-point addition, addition order can affect rounding errors. When exactness is required, use `Decimal` or a deterministic aggregation scheme.

### 19.5. Event ordering

Events emitted by different branches can reach the join in any order. If event ordering matters, use sequence numbers, causal metadata, or an explicit sorting rule.

## 20. Persistence, checkpoints, and resume

Long-running workflows may pause or experience runtime restarts while some branches are waiting.

### 20.1. Durable fork state

The runtime needs to persist workflow instance ID, fork ID, branch IDs and individual branch statuses, join policy, completed outputs, retry counts and deadlines, cancellation state, and workflow definition version.

### 20.2. Checkpoints

Checkpoints capture enough state to recover a fork:

~~~text
ParallelCheckpoint {
    forkId
    expectedBranchIds
    branchStates
    branchOutputs
    joinPolicy
    completedCount
    workflowVersion
}
~~~

### 20.3. Resume

When the runtime restarts:
1. Read the checkpoint.
2. Identify branches that succeeded, failed, or were running.
3. Reconcile in-flight actions against the outbox or external systems.
4. Restore deadlines and retry policies.
5. Resume incomplete branches.
6. Re-evaluate the join condition.

### 20.4. Do not re-run already-committed branches

If the runtime crashes after a branch called an external service successfully but before saving the result, resume might re-run the action. Idempotency keys or deduplication are needed to prevent duplicate side effects.

### 20.5. Workflow versioning

If the workflow definition changes while a fork is active, specify whether running instances keep the old version or migrate. Migration must handle branch states, join policies, and output schemas.

## 21. Security and trust boundaries

Branches can execute on different workers or services. Never assume every branch holds identical permissions.

### 21.1. Per-branch capabilities

Permissions can be scoped individually:

~~~text
branch "read_profile" {
    capabilities = [ReadCustomerProfile]
    loadProfile(customerId)
}

branch "charge_payment" {
    capabilities = [CreatePayment]
    charge(order)
}
~~~

### 21.2. Least privilege

Each branch receives only the permissions required for its work. The profile-reading branch does not need payment-charging permissions.

### 21.3. Tenant context

Tenant ID or security context must be propagated and verified by the runtime. Never rely on variables self-assigned by a branch.

### 21.4. Secret propagation

Do not inject secrets into every branch context if only one branch needs them. Use secret references or scoped access capabilities.

### 21.5. Logs and sensitive data

Traces should record branch ID, status, and necessary error codes, while avoiding logging tokens, payment details, or unnecessary personal data.

## 22. Observing and operating parallel branches

When many branches run concurrently, operators need visibility into each branch's progress and their relationships.

### 22.1. Fork dashboard

A dashboard can show workflow instance and fork ID, join policy, list of branch IDs, current statuses, start and end times, retry counts, deadlines, and latest outputs or errors.

### 22.2. Distributed tracing

Share a trace ID for the workflow, with child spans for the fork and each branch. Parent-child spans reveal which branch is slow.

### 22.3. Metrics

Useful metrics:
- Open forks count.
- Running or waiting branches count.
- Fork-to-join duration.
- Branch duration by type.
- Timeout and failure rates.
- Retry counts.
- Queue depth.
- Worker utilization.
- Rate of joins completing with partial results.

### 22.4. Correlation IDs

Every branch log should carry workflow ID, fork ID, and branch ID. When calling external services, propagate correlation IDs to connect logs across systems.

### 22.5. Manual intervention

A fork can hang because an external branch stops responding. Operators need clear policies on whether to retry, skip the branch, supply a substitute result, or cancel the workflow. Every manual intervention must be audited.

## 23. Designing DSL syntax for parallel branches

Syntax needs to express fork, branch, join, and error handling clearly.

### 23.1. Explicit parallel blocks

~~~text
parallel {
    branch "a":
        taskA()

    branch "b":
        taskB()
} join all
~~~

Advantage: readable, easy to attach metadata, and easy to extend.

### 23.2. Parallel map

~~~text
parallel for item in items
    maxConcurrency = 8
{
    process(item)
} join all
~~~

Suits collection-driven fan-out.

### 23.3. Explicit join policies

~~~text
} join quorum 3
  timeout 5 minutes
  onFailure compensate
~~~

Properties can live in a separate policy block if syntax gets lengthy.

### 23.4. Output mapping

~~~text
} join all as results

let payment = results["payment"]
let inventory = results["inventory"]
~~~

The DSL must define the type of `results` and behavior when a branch fails.

### 23.5. Type checking

Parsers recognize syntax; type checkers must verify compatible branch outputs, valid join policies for the branch count, that quorum does not exceed max branches, unique output keys, correctly typed reducers, and no unauthorized writes to out-of-scope variables.

### 23.6. Static analysis

Workbenches can warn about:
- Forks with branches that never terminate.
- Joins waiting on unreachable branches.
- Two branches writing the same variable.
- Missing timeouts on potentially unbounded waits.
- Dependency cycles among branches.

## 24. Testing parallel branches

Testing concurrency is harder than testing sequential code because completion orders vary. Test semantics rather than assuming a single execution schedule.

### 24.1. Basic fork tests

Confirm all branches are created, each gets the right branch ID, and inputs are passed accurately.

### 24.2. Join-all tests

Have branches complete in varying orders. The join opens only after all required branches conclude.

### 24.3. Join-any and quorum tests

Test first branch succeeding, first branch failing, reaching quorum, failing to reach quorum, and whether remaining branches are canceled or continue per policy.

### 24.4. Dynamic fan-out tests

Test empty collections, single elements, many elements, and collections mutating during fork. Verify the expected branch set is snapshotted properly.

### 24.5. Merge conflict tests

Have two branches write the same key. Verify conflicts are reported or merge policies yield deterministic results.

### 24.6. Error and timeout tests

Test single-branch failure, multi-branch failure, timeouts, cancellation racing with branch completion, and compensation failures.

### 24.7. Retry and crash recovery tests

Simulate crashes before an action starts, after an external action succeeds but before saving the result, after some branches commit, and while the join updates state. Verify resume neither drops nor duplicates side effects.

### 24.8. Deadlock and resource limit tests

Create controlled dependency cycles, full queues, small worker pools, and nested forks. Verify timeouts, backpressure, or deadlock detection trigger properly.

### 24.9. Determinism tests

Use a mock scheduler or control completion orders to run identical inputs across multiple interleavings. Final outcomes must obey published semantics.

### 24.10. Load tests

Measure throughput, latency, memory, queue depth, and branch durations when many workflows fan out concurrently. Check fairness across tenants or workflows.

## 25. Common design mistakes

### 25.1. Confusing parallel with conditional choice

XOR selects one branch; AND-split activates multiple branches. Using the wrong construct can skip required work or duplicate execution.

### 25.2. Joins waiting on unactivated branches

Joins must depend on the actual spawned branch set, especially with OR-splits and dynamic fan-outs.

### 25.3. Sharing mutable variables across branches

Branches can overwrite one another. Use local outputs and merge policies.

### 25.4. Relying on completion order to merge results

Completion order is unstable. Use branch keys or deterministic reducers.

### 25.5. Canceling tasks and assuming rollback happened

Cancellation does not undo side effects that already happened. Transactions or compensation are required.

### 25.6. Uncontrolled retries of the whole fork

Already-succeeded branches may re-run and duplicate side effects. Persist results and retry only failed branches where appropriate.

### 25.7. Unbounded fan-out

Large collections can spawn excessive branches. Use `maxConcurrency`, queue limits, and backpressure.

### 25.8. Holding locks while waiting on long joins

Locks can block other branches from progressing and cause deadlocks. Never hold transactions or locks while waiting on services or human approvers.

### 25.9. Not persisting branch state

After restarts, the engine loses track of which branches ran or committed. Checkpoints and idempotency are required.

### 25.10. Not tracking fork and branch IDs

Logs lacking correlation make investigation very hard. Every event must link to workflow, fork, and branch.

## 26. Process for designing parallel branches

A design process can proceed as follows:

1. Identify tasks that are truly independent and can run concurrently.
2. Draw a dependency graph to locate fork and join points.
3. Choose the split type: AND, XOR, OR, or dynamic fan-out.
4. Choose the join policy: all, all succeeded, first success, quorum, or condition.
5. Define input snapshots, branch scopes, and output schemas.
6. Choose a merge strategy and handle write conflicts.
7. Specify failure policies, timeouts, cancellation, retries, and compensation.
8. Set `maxConcurrency`, quotas, and backpressure.
9. Check nested forks, lock ordering, and dependency cycles.
10. Design checkpoints, resume, branch identity, and idempotency.
11. Add tracing, metrics, auditing, and manual intervention.
12. Write tests covering varied completion orders, errors, timeouts, and crashes.
13. Benchmark performance under realistic workload scales.

## 27. Comprehensive example: order processing with three branches

An order requires inventory reservation, payment authorization, and fraud risk assessment before confirmation.

~~~text
workflow "confirm_order" {
    let orderSnapshot = loadOrder(orderId)

    parallel {
        branch "inventory" {
            output reservation =
                reserveInventory(orderSnapshot.items)

            compensate:
                releaseInventory(reservation)
        }

        branch "payment" {
            output payment =
                authorizePayment(
                    orderSnapshot.total,
                    idempotencyKey = workflow.id + ":payment"
                )

            compensate:
                voidPayment(payment)
        }

        branch "risk" {
            output risk =
                evaluateRisk(orderSnapshot.customerId)
        }
    } join all succeeded
      timeout 90 seconds
      onFailure compensateCompletedBranches

    if risk.result == "LOW"
       and payment.status == "AUTHORIZED"
       and inventory.status == "RESERVED" {
        createOrder(
            orderSnapshot,
            reservation,
            payment
        )
    } else {
        route "manual_review"
    }
}
~~~

The syntax illustrates a policy in which all three branches must succeed before the workflow evaluates the combined result.

### 27.1. Fork

Upon reaching the `parallel` block, the runtime spawns three branch instances sharing the workflow ID and a dedicated fork ID. Each branch receives needed data from `orderSnapshot`.

### 27.2. Independent execution

The `inventory` branch calls the warehouse service. The `payment` branch calls the payment gateway. The `risk` branch scores fraud risk. They can finish in any order.

### 27.3. Join

`join all succeeded` waits for all three branches to succeed. If any branch fails or times out, the workflow applies the `onFailure` policy.

### 27.4. Compensation

If payment authorized funds while inventory failed, the runtime can call `voidPayment`. If inventory reserved stock, the runtime can call `releaseInventory`. Compensation must know which branches produced side effects and which outcomes committed.

### 27.5. Outcomes and decision

After the join, the workflow inspects named outputs to evaluate conditions. Referencing by branch key removes dependence on completion order.

### 27.6. Recovery

If the runtime restarts after payment authorization succeeded but before saving the output, the idempotency key prevents retried requests from creating duplicate authorizations if the gateway supports it. Checkpoints track which branches finished and which must continue.

### 27.7. Observability

Dashboards can show all three branches, per-branch durations, statuses, retry counts, and why a fork has not yet joined. Traces link calls across inventory, payment, and risk services.

## 28. Self-check exercises

### Exercise 1: Fork and Join

A workflow needs to check records, run a credit check, and verify an address concurrently. Identify the fork point, branch count, inputs, and join policy.

### Exercise 2: AND and XOR

Explain the difference between AND-split and XOR-split. Give a business scenario fitting each type.

### Exercise 3: Join policy

A process gathers confirmations from five services and requires only three to succeed. Choose a join policy and define handling if only two succeed before the deadline.

### Exercise 4: Dynamic fan-out

A request must go to a variable-length list of reviewers. Design `parallel-for`, `maxConcurrency`, branch IDs, and output mapping.

### Exercise 5: Shared state

Two branches both write a `decision` field. Explain the race condition and propose local outputs, a reducer, or a conflict policy.

### Exercise 6: Timeout and cancellation

A payment branch times out while the inventory branch already reserved stock. Describe the differences between timeout, cancellation, and compensation.

### Exercise 7: Retry and idempotency

An external request may have been processed even though the client received a timeout. Design an idempotency key and safe branch resumption.

### Exercise 8: Deadlock

A nested fork has branches waiting for each other's outputs. Sketch the dependency cycle and propose how to restructure it.

### Exercise 9: Deterministic merge

Three branches return numeric values in random completion order. Design a reducer and numeric type for stable results.

### Exercise 10: Testing

Create a test plan for a workflow with dynamic fan-out, quorum join, timeouts, compensation, and crash recovery. List key interleavings to simulate.

## Conclusion

Parallel branches allow process DSLs to model independent work launched from a fork and synchronized at a join. Designs must distinguish AND, XOR, OR, and dynamic fan-out; specify clear join policies; and manage scopes, outputs, and data merging. Because branches can finish in any order, the runtime must control concurrent writes, errors, timeouts, cancellations, retries, and compensation. For long-running workflows, fork and branch states must be persisted for safe checkpointing and resumption. Concurrency limits, backpressure, structured lifecycles, tracing, and multi-interleaving tests keep systems consistent when many branches execute concurrently or when part of a process fails.
