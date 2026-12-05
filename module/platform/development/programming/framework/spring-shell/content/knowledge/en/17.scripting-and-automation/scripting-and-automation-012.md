# Safe Re-Runnability When Re-Executing a Script

Automation scripts often get re-run because a process was interrupted, the network dropped, an operator never received the result, or a pipeline needs to retry after a transient failure. If every run creates new resources, increments values, or sends another notification, re-running can cause duplicate data and unintended side effects.

A script that is safe to re-run must bring the system to the desired state without producing extra unintended effects when the same request is executed multiple times. This property is called **idempotency**. Spring Shell provides ways to read and execute commands from a file; ensuring safe re-execution belongs to the design of each command, service, and target system.

## How Are Spring Shell Scripts Executed?

In Spring Shell 3.3.x, the built-in `script` command accepts a local file and replays the commands in the file sequentially, one command at a time. File contents follow the shell's command-line reading rules: lines starting with `//` are comments, and lines ending with `\` continue onto the next line.

```text
// scripts/provision-staging.shell
connect
login
environment-use staging
resource-ensure --name customer-api \
                --region ap-southeast-1
deployment-ensure --service customer-api --version 2.7.1
```

You can run the script using the built-in `script` command inside a shell session. Spring Shell 3.x also includes `ScriptShellRunner`, which accepts a process argument starting with `@` such as `@scripts/provision-staging.shell`; this runner takes precedence over the non-interactive and interactive runners.

```text
java -jar customer-cli.jar @scripts/provision-staging.shell
```

Both invocation methods replay commands in file order. They do not guarantee that each command executes only once, do not provide a transaction wrapping the entire script, and do not automatically undo earlier successful commands when a later step fails. Design operations so state can be inspected and scripts can be safely re-run.

## What Is Idempotency?

An idempotent operation has the same effect on system state whether executed once or multiple times with the same intent and input data.

For example, setting a service's state to `enabled` is idempotent:

```text
service-enable --name customer-api
service-enable --name customer-api
```

After the first run, the service is enabled. The second run confirms or preserves the same state; it does not create another service.

By contrast, incrementing a quantity is not idempotent:

```text
inventory-add --sku ABC-01 --quantity 10
inventory-add --sku ABC-01 --quantity 10
```

If the command adds 10 on every call, re-running the script raises stock to 20. To make this operation safe, shift semantics to setting an absolute quantity or use a stable request identifier so the system recognizes duplicate calls.

| Operation type | Example | Re-run behavior |
|---|---|---|
| Set desired state | `service-set --enabled true` | Idempotent if the same value puts the system into the same state |
| Ensure resource exists | `resource-ensure --name api` | Idempotent if keyed uniquely and creation handles duplicates safely |
| Synchronize configuration | `config-apply --file app.yml` | Idempotent if the same config produces the same target state |
| Relative increment/decrement | `counter-increment --by 1` | Not idempotent; every call adds another change |
| Create new record without business key | `order-create` | May create duplicate records on re-run |
| Send email or broadcast notification | `notification-send` | May send multiple times without deduplication |
| Delete a resource that no longer exists | `resource-delete --name api` | Can be idempotent if "already absent" is treated as success |

Idempotency is about **state effects**, not necessarily identical character-for-character output. The first run might return `Created`, and the second `Already exists`; both runs are still idempotent if the target state is identical and no duplicate side effect occurs.

## Why Might a Script Be Re-Run?

A pipeline may send a command to a service, the service succeeds, yet the response is lost on the way back. From the CLI's perspective, a timeout does not reveal whether the operation failed or only the response was lost. Re-running without idempotency can create extra resources.

Common scenarios:

- The machine running the script stopped after several commands already succeeded.
- Connection dropped after the target system processed the request but before the CLI received the response.
- An operator re-ran the script because they were unsure whether the previous run finished.
- A pipeline automatically retried when the process returned an error or timed out.
- One script ran on multiple agents due to CI/CD configuration or overlapping schedules.
- A command succeeded, but the script's checkpointing or logging step failed.

In these situations, looking solely at the process exit code or logs is insufficient to determine the actual state. Query the target system's state or use an idempotency protocol supported by the service.

## Designing Commands Around Desired State

Prefer commands that express the final desired state rather than describing a relative change. Names like `ensure`, `set`, `sync`, and `apply` suggest target-state semantics; however, the command name alone does not make an operation idempotent. The implementation itself must uphold that contract.

For example, a `resource-ensure` command can look up a resource by a stable key and ensure it exists:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

enum EnsureResult {
    CREATED,
    ALREADY_MATCHES,
    UPDATED
}

@ShellComponent
class ResourceCommands {

    private final ResourceService resourceService;

    ResourceCommands(ResourceService resourceService) {
        this.resourceService = resourceService;
    }

    @ShellMethod(key = "resource-ensure")
    public String ensure(
            @ShellOption(value = "--name") String name,
            @ShellOption(value = "--region") String region) {

        EnsureResult result = resourceService.ensureExists(name, region);
        return switch (result) {
            case CREATED -> "Created resource " + name;
            case ALREADY_MATCHES -> "Resource " + name + " is already in the desired state";
            case UPDATED -> "Updated resource " + name;
        };
    }
}
```

`ResourceService.ensureExists(...)` must operate by unique key, such as the resource name within a tenant scope. Check-then-create must be protected by a unique constraint, upsert, or appropriate transaction. A bare `find()` followed by `insert()` without concurrency protection can still create duplicates when two scripts run concurrently.

A service contract can be expressed like this:

```java
public EnsureResult ensureExists(String name, String region) {
    // Look up by stable business key.
    // If absent: insert-if-absent/upsert protected by a unique constraint.
    // If present: update attributes needed to converge to the desired state.
    // If already matching: produce no extra side effects.
}
```

This is an outline of the business contract; concrete database implementation depends on your DBMS and resource ownership rules. The key requirement is enforcing uniqueness at the persistence layer, not merely via an in-memory check in Java.

### Setting Absolute Values Instead of Relative Changes

| Prone to repeated effects | Safer design direction |
|---|---|
| `replica-increment --by 1` | `replica-set --count 3` |
| `balance-add --amount 100` | `balance-set --expected-version ...` or transaction with idempotency key |
| Keyless `user-create` | `user-ensure --external-id U-1024` |
| `deploy` always creating a new deployment | `deployment-ensure --service api --version 2.7.1` |
| `append-line` appending to a file every run | `file-write --content ...` or writing by key/explicit marker |

Not every business operation can be turned into a setter. For payments, order placement, loyalty point credits, or sending notifications, the intent is usually an event that must be recorded once. In those cases, use an idempotency key and deduplication in the handling service.

## Using Idempotency Keys for Operations with Side Effects

When an operation produces side effects that cannot be expressed purely as target state, assign a stable identifier key to **one business intent**. Every retry of the same intent must resend that exact key.

Example script creating a deployment request:

```text
deployment-request \
  --service customer-api \
  --version 2.7.1 \
  --idempotency-key release-staging-2026-11-26
```

If the request times out, the retry must use the same `release-staging-2026-11-26`. Never generate a new UUID on every retry, because the service will treat each invocation as a distinct request.

A service handling idempotency keys typically needs to:

1. Define the key scope, such as tenant/caller plus operation and key.
2. Store the key alongside a fingerprint of the business parameters.
3. If the key does not exist yet, record the request and apply the change inside one transaction or an equivalent consistency protocol.
4. If the key already exists with matching parameters, return the previous result or an equivalent response.
5. If the key exists with a different payload, reject with a validation/conflict error instead of silently applying the new intent.
6. Set a key retention period long enough to cover the workflow's retry and recovery window.

Recording the key and mutating data must be atomic. If saving the key succeeds while the business operation fails, retries may mistakenly assume it completed. If the business operation succeeds without saving the key, retries may apply the side effect twice. The AWS Builders' Library analyzes this requirement thoroughly when designing APIs with idempotency tokens.

An idempotency key is not client-side magic. The receiving service must perform deduplication, persist results, and handle concurrent duplicate requests. If the target system lacks idempotency key support, the CLI must query and reconcile state before deciding to resend an operation with side effects.

## Structuring Scripts to Resume After Errors

A long script should be broken into steps with clear boundaries. Each step should be runnable independently, verifiable afterward, and re-runnable without corrupting previously achieved results.

```text
// scripts/provision-staging.shell

// 1. Validate deployment target and current state
target-show
target-validate --environment staging

// 2. Ensure resources and configuration
resource-ensure --name customer-api --region ap-southeast-1
config-apply --service customer-api --file config/staging.yml

// 3. Ensure version is deployed
deployment-ensure --service customer-api --version 2.7.1

// 4. Verify final state
deployment-verify --service customer-api --version 2.7.1
```

Commands in the example must be implemented by the application with matching contracts. Specifically, `target-validate` should reject accidentally targeting production; `resource-ensure`, `config-apply`, and `deployment-ensure` should converge toward the desired state; `deployment-verify` should read state from the target system.

Do not assume the script runner creates a transaction for the entire file or rolls back earlier steps automatically. If a step fails, state may have been partially modified. On re-run, the script should inspect each step and resume from actual state rather than assuming the prior run either failed completely or succeeded completely.

### Preflight and Environment Validation

Before executing data-modifying operations, verify:

- Correct endpoint, tenant, account, and environment.
- Correct application version or artifact to deploy.
- Active account holds required permissions.
- Prerequisite resources exist or can be created.
- No other workflow is concurrently modifying the same resources.
- Run parameters match the approved manifest.

A `plan` or `validate` command can print proposed changes. If the script engine does not guarantee stopping when a command errors, put preflight checks in an orchestration wrapper or have each mutating command check mandatory preconditions right before acting.

### Checkpointing and Resume

For long scripts, you can save a checkpoint after each confirmed completed step. Checkpoints aid progress visibility and indicate where to resume, but must never replace checking real target-system state.

Safety rules:

- Record a checkpoint only after confirming the side effect completed.
- When possible, persist business state and the checkpoint in the same transaction.
- If a request's outcome is unknown due to a timeout, query target state or the idempotency key before marking it failed.
- When resuming, re-verify steps marked complete; do not skip blindly if resources could have been altered by another actor.
- Tie checkpoints to script version, target environment, and input fingerprint so progress from a run with different parameters is never reused by mistake.

A local checkpoint file is insufficient to coordinate multiple machines running concurrently. For distributed pipelines, store state in a database or a workflow system with concurrency control.

## Error Handling and Bounded Retries

Not every error should be retried. Retries fit transient errors such as timeouts, brief connection drops, or temporarily overloaded services. Validation errors, invalid parameters, missing permissions, or business conflicts usually require stopping and fixing the root cause.

| Error category | Suggested action |
|---|---|
| Timeout, connection reset, HTTP 503/429 per service contract | Bounded retry with delay and backoff; keep the same idempotency key |
| Malformed or missing parameter | Stop, fix script or configuration |
| Insufficient permissions | Stop, resolve permissions; do not keep retrying |
| Resource exists with different configuration than desired | Reconcile and apply intentional update or report conflict |
| Unclear whether previous request succeeded | Query state or reuse the same idempotency key before resending |
| Logic bug or violated invariant | Stop and investigate; retrying will likely repeat the same error |

Retries should have a maximum attempt count, increasing delays, and jitter when multiple clients may retry simultaneously. Avoid independent retries at every layer: if the script retries 3 times and an underlying service also retries 3 times, request volume multiplies exponentially. The Azure Retry pattern recommends tailoring strategy by error type, bounding attempts, and avoiding retries that overload an already struggling service.

## Side Effects That Are Hard to Repeat Safely

Some operations cannot be made idempotent simply by checking "does it already exist":

| Side effect | Re-run risk | Control mechanism |
|---|---|---|
| Sending email or SMS | Recipients receive duplicate notifications | Persist notification key, use outbox/dedup in the sending service |
| Payment or refund | Transaction recorded multiple times | Caller-supplied idempotency key enforced by the payment service |
| Creating an order | Multiple identical orders created | External request ID/unique business key and server-side deduplication |
| Crediting points or debiting balance | Balance altered multiple times | Unique ledger event ID, transaction, and deduplication |
| Deleting or rotating credentials | Re-run may delete or invalidate newly issued credentials | Check version/owner, persist result, and use conditional operations |
| Calling webhook or publishing event | Consumers receive duplicate events | Stable event ID and idempotent consumer |

For these side effects, clarify whether the requirement is "once per script", "once per release", or "once per business action". That scope dictates how keys are generated and retained. Too broad a key blocks a valid new action; too short-lived a key allows stale requests to repeat after expiry.

## Preventing Two Scripts from Running Concurrently on the Same Resource

Idempotency handles repeating the same intent, but does not automatically resolve all conflicts between two distinct workflows. Two scripts may simultaneously observe "does not exist" and both try to create a resource. One script may deploy version A while another deploys version B.

For shared resources, consider:

- Distributed locks scoped by tenant/resource or by environment.
- Unique constraints and upserts in the database.
- Optimistic locking/version checks to reject updates based on stale state.
- Time-bounded deployment leases or workflow locks with release mechanisms if a process crashes.
- Re-checking desired state right before committing changes.

Locks require timeouts and expiration handling. Never hold locks indefinitely if an agent terminates mid-run. When using optimistic locking, if the version changes, reload state and reconcile intentionally rather than blindly resending the stale update.

## Testing Re-Runnability

A script should be considered safe only after testing at least these scenarios:

1. **First run:** resources are created/updated properly and commands report results.
2. **Second run with the same input:** final state stays unchanged as expected; no extra resources or side effects are created.
3. **Stopping after each step:** simulate process crash after step 1, 2, 3 and re-run the entire script.
4. **Lost response after server processing:** simulate a timeout and confirm retries cause no second side effect.
5. **Same key, same payload:** service returns the prior result or an equivalent response.
6. **Same key, different payload:** service rejects the mismatched request.
7. **Two concurrent scripts:** no duplicates or unintended state overwrites occur.
8. **Wrong target:** preflight rejects out-of-scope environments.
9. **Target data modified manually:** re-run detects drift and either reconciles or reports conflict per policy.
10. **Non-retryable error:** validation/authorization failures stop without infinite retries.

Example test matrix:

| Run | Initial state | Expected outcome |
|---|---|---|
| Run 1 | `customer-api` does not exist | Creates one resource and saves target config |
| Run 2 | Resource already matches config | Creates no duplicate; reports already in desired state |
| Retry after timeout | Server created it, client missed response | Same idempotency key returns the previous request's result |
| Resume after stopping at config step | Resource exists, config incomplete | Keeps resource, finishes converging configuration |
| Parallel run | Two processes request the same resource | Only one resource exists per unique key; other process gets current state or clear conflict |

Test at both levels: unit tests for idempotent services and integration tests re-running the actual script file through Spring Shell. Unit tests alone do not prove that the parser, script runner, command ordering, and target system work together properly when mid-script errors occur.

## Pre-CI/CD Checklist for Scripts

- [ ] Every state-changing command has a documented idempotency contract.
- [ ] Resources are identified by stable keys or idempotency keys.
- [ ] Keys remain unchanged across retries of the same intent.
- [ ] Server rejects same key with a different payload.
- [ ] Key creation and side-effect recording are atomic or backed by an equivalent recovery protocol.
- [ ] Script validates the target, tenant, environment, and input version.
- [ ] A mechanism exists to discover actual state after timeouts or partial failures.
- [ ] Retries are bounded and distinguish transient errors from non-retryable errors.
- [ ] Concurrency control exists when multiple pipelines can touch the same resource.
- [ ] Tested running the script twice and resuming after stopping at each step.
- [ ] Side effects such as email, payment, and event publishing have dedicated deduplication.

## Common Errors

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Re-running script creates extra resources | Command performs unconditional create each time | Switch to ensure/upsert with a unique key or idempotency token |
| Stock/balance doubles | Command applies a relative delta | Use a versioned setter or unique ledger event ID |
| Emails sent multiple times | Sending notification is a side effect without deduplication | Use notification ID/outbox and idempotent consumers |
| Retry creates a new request | Generating a random idempotency key on every run | Persist and reuse the key for the same business intent |
| Old key blocks a valid request | Key scope is too broad or not tied to operation scope | Define key scope and lifecycle per business rules |
| Script stops mid-run and re-running corrupts state | Assuming the entire file is one transaction | Design each step to be reconcilable and re-runnable |
| Two pipelines create the same resource | Existence check performed only on the client | Use unique constraints/upserts, locks, or optimistic locking |
| Retries overload the service | Unbounded retries or stacked retry layers | Cap attempts, add backoff and jitter, retry only transient errors |
| Checkpoint says done but resource was not created | Writing checkpoint before side effect completed | Persist atomically or re-verify state before resuming |

## Workflow for Designing Re-Runnable Scripts

1. Define the target state of every resource and every command.
2. Classify operations: read, set state, create resource, relative mutation, or side effect.
3. Convert eligible operations to ensure/set/apply semantics using stable business keys.
4. For non-repeatable side effects, design idempotency keys in the receiving service and persist results.
5. Split scripts into steps that can be verified and reconciled independently.
6. Add preflight checks, target validation, and permission checks before mutating data.
7. Design bounded retries; never retry validation or authorization errors.
8. Add locking or version checks if scripts may execute concurrently.
9. Test double runs, timeouts, partial failures, resume, and payload mismatches.
10. Log script run IDs, operation IDs, and idempotency keys for traceability.

When commands converge toward the desired state and side effects have deduplication, re-running an entire script becomes a reliable recovery mechanism after interruptions. The script runner merely replays commands; safety comes from the contracts of the commands and the systems executing the business logic.

## References

- [Spring Shell 3.3.4 — Script](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/script.html): `script` command reads a local file and replays commands sequentially; supports `//` comments and `\` line continuation.
- [Spring Shell 3.4.3 API — ScriptShellRunner](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/ScriptShellRunner.html): runner accepting `@`-prefixed process arguments to run script files with higher priority than other runners.
- [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): caller-provided idempotency keys, handling duplicate requests, payload validation, and atomic coordination between keys and side effects.
- [AWS Well-Architected — Make all responses idempotent](https://docs.aws.amazon.com/wellarchitected/2023-10-03/framework/rel_prevent_interaction_failure_idempotent.html): using idempotency tokens to retry requests without creating duplicate records or side effects.
- [Microsoft Azure Architecture Center — Retry pattern](https://learn.microsoft.com/azure/architecture/patterns/retry): distinguishing transient faults, bounded retries, backoff, and risks of non-idempotent operations.
