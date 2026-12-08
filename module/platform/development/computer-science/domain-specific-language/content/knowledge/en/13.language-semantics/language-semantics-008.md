# Runtime Errors

## 1. Execution Errors in DSL Semantics

A Domain-Specific Language (DSL) expresses operations, rules, or states within a specific domain. Once the DSL text has been parsed and verified against rules checkable prior to execution, tooling can begin running the program. During this phase, the system interacts with live data, resources, external services, and the active environment. Conditions that emerge only at that moment can prevent an operation from completing as expected.

A **runtime error** is an error detected while the DSL is being interpreted, executed, or translated into operations against target systems. Errors can arise from actual data, environment state, resource limits, access permissions, network failures, or a domain rule that cannot be satisfied at execution time.

For example, a syntactically valid pipeline:

~~~text
pipeline "daily-revenue" {
    source "orders.csv"
    filter status == "PAID"
    aggregate total = sum(amount)
    output "daily-revenue.csv"
}
~~~

The parser may accept this structure. The semantic checker may also confirm that all fields are declared in the expected schema. Yet at runtime, `orders.csv` might not exist, the runner might lack read permissions, or an actual record might contain an `amount` value that cannot be converted into a number. These situations may be discovered only during execution.

DSL semantics must define not only the outcome of successful cases. It must also define what the system does when an operation fails: halt the entire program, skip a record, retry, branch to error handling, roll back side effects, or return a partial result.

## 2. Distinguishing Syntax Errors, Static Semantic Errors, and Runtime Errors

These three error groups arise at different stages and require different diagnostic approaches.

| Error Category | When Detected | Example | Common Handling |
|---|---|---|---|
| Syntax error | When lexer or parser reads source | Missing closing brace, malformed statement structure | Fix the DSL text |
| Static semantic error | After parsing, before running | Reference to nonexistent name, incompatible argument type | Fix declarations, types, or constraints |
| Runtime error | During interpretation or operation execution | File not found, timeout, service rejects request | Fix data or environment, retry when appropriate, or halt cleanly |

Example:

~~~text
aggregate total = sum(amount)
~~~

- If the closing parenthesis of the function call is missing, the parser reports a syntax error.
- If the schema is known and `amount` is a string field unsupported by `sum`, the static checker can report a semantic error before execution.
- If the schema declares `amount` as numeric but actual data contains an invalid string, a conversion error may appear while processing records.

The boundary between groups depends on what information tooling has available. If the DSL has a complete schema and data is pre-validated, many data errors can be caught early. If data is read dynamically from live sources at runtime, the same issue becomes a runtime error.

A runtime error is not necessarily a bug in the engine itself. Distinguish **expected domain or operational errors** (e.g., invalid data, permission denied) from **unexpected internal errors** (e.g., a `NullPointerException` caused by an interpreter bug). DSL users need actionable diagnostics; engine maintainers need technical stack traces to fix internal bugs.

## 3. Common Root Causes of Runtime Errors

No single list applies to every DSL. However, the following causes frequently occur in pipeline, query, build, deployment, and workflow languages.

### 3.1. Input Data Errors

Actual data may differ from the schema or assumptions used when designing the DSL:

- Empty file or missing required records.
- Value cannot be converted to the expected type.
- Field is `null` when the operation does not support `null`.
- Record is missing fields or contains out-of-range values.
- Truncated data, wrong encoding, or malformed formatting.
- Duplicate data violating uniqueness constraints.

Example:

~~~text
amount = "one hundred"
total = sum(amount)
~~~

If data is validated only when read, the engine may discover that `"one hundred"` cannot be parsed as a number. The DSL must define whether the error attaches to the record, the field, or the entire aggregation.

### 3.2. Resource and Filesystem Errors

Operations can fail because resources are unavailable:

- Source file or destination directory does not exist.
- Disk out of space.
- File is locked or held by another process.
- Read-only filesystem.
- Memory or file descriptor limits exceeded.
- Path name invalid on the current operating system.

A DSL declaring a valid output path cannot guarantee the system will succeed in writing results. Write capability depends on storage state and permissions at runtime.

### 3.3. Access Permission Errors

An operation can be syntactically and semantically valid while the executor lacks authorization:

- Reading a data source.
- Writing an output file.
- Accessing a database table or schema.
- Calling a service.
- Creating, updating, or deleting infrastructure resources.
- Reading secrets or protected configuration values.

Permission errors should clearly report which operation was denied and which resource was involved. Never embed credentials or secret values in error messages.

### 3.4. Network and External Service Errors

DSLs may invoke APIs, query databases, or dispatch jobs to another engine. Common causes include:

- Hostname resolution failure.
- Connection establishment failure.
- Connection closed mid-stream.
- Service returns an error status code.
- Service overloaded or rate-limited.
- Malformed response or schema mismatch.
- Service completes the operation but the response is lost in transit.

The last case is especially critical: a timeout does not prove the operation failed on the target system. If the engine sends a resource-creation request and loses connectivity before receiving the response, blind retries can create duplicate resources.

### 3.5. Runtime Domain Rule Errors

Some rules can be verified only when current state is known:

- Insufficient balance to execute a transaction.
- Order already cancelled before the processing step begins.
- Resource modified concurrently by another process.
- Current state forbids transitioning to the next state.
- Quota exhausted.
- Business conditions changed between planning and execution.

These may be expected domain rejections rather than bugs. The DSL must distinguish business rejections from infrastructure outages so users can choose appropriate handling.

### 3.6. Execution Resource Errors

Even with valid inputs, a task may fail to complete due to:

- Out of memory.
- Execution timeout.
- Cancellation by user or orchestrator.
- Too many concurrent tasks.
- Exceeding record counts, data size, or recursion depth limits.
- Deadlocks or lock contention.

These limits should be expressed in runtime configuration or DSL policies when they are part of the execution contract.

### 3.7. Engine Internal Errors

Internal errors are unexpected or improperly handled tool conditions, such as:

- Bugs in the interpreter or code generator.
- Invalid AST/IR state slipping past checks.
- Type conversion failures from faulty implementation.
- Runtime invariant violations.
- Unmapped exceptions thrown by dependencies.

The engine should log stack traces and developer diagnostics in appropriate internal logs while showing users a stable error code and a message that does not leak sensitive internals.

## 4. Error Models and Diagnostics

A helpful error report provides enough context for users to understand what happened and decide next steps. Displaying only an exception class name or `Failed` is rarely sufficient.

### 4.1. Error Diagnostic Fields

A diagnostic model may include:

| Field | Purpose | Example |
|---|---|---|
| Error code | Stable code for lookup and automated handling | `DSL-IO-004` |
| Category | Root-cause group | `DATA`, `PERMISSION`, `NETWORK`, `RESOURCE` |
| Message | Concise user-facing description | Unable to read data source |
| Source location | Related DSL statement location | `daily.pipe`, line 2, column 5 |
| Operation | Operation being executed | Reading `orders.csv` |
| Resource | Involved resource | `/data/orders.csv` |
| Retryability | Whether retrying is safe/appropriate | `TRANSIENT`, `NON_RETRYABLE`, `UNKNOWN` |
| Execution ID | Run identifier for tracing | `run-2026-11-15-001` |
| Cause | Technical cause or root error | Permission denied |
| Context | Safe metadata aiding investigation | Step `source`, partition 3 |

Not every error populates every field. For example, a domain rule error might have no resource path; a timeout error might have unknown final status for an external operation.

### 4.2. Stable Error Codes

Error codes enable documentation, logs, dashboards, and host programs to recognize errors without parsing message strings. Message wording can be improved or localized, while error codes should remain stable within published compatibility guarantees.

Example code prefixes:

| Prefix | Error Group |
|---|---|
| `DSL-SYNTAX` | Syntax parsing error |
| `DSL-STATIC` | Static semantic validation error |
| `DSL-DATA` | Invalid runtime data |
| `DSL-IO` | Resource read or write failure |
| `DSL-AUTH` | Authentication or authorization error |
| `DSL-NET` | Connectivity or external service error |
| `DSL-RESOURCE` | Resource limit, timeout, or cancellation |
| `DSL-DOMAIN` | Unsatisfied business rule |
| `DSL-INTERNAL` | Internal engine error |

This convention is illustrative. Projects should maintain an error-code registry and document each code.

### 4.3. Mapping Errors Back to DSL Source

Runtime errors should map back to the DSL statement, expression, or declaration that triggered the operation. This requires source spans or source maps carried through parsing and code generation.

Example:

~~~text
daily.pipe:2:5: DSL-IO-004
Cannot read source "orders.csv".
Cause: File not found at configured path.
Execution: run-2026-11-15-001
~~~

The report identifies the source statement, actionable cause, and execution ID for log correlation. If the DSL compiles to SQL or Java code, tooling should map backend errors back to the corresponding DSL snippet.

### 4.4. Root Cause and Causal Chains

An error may be wrapped across multiple layers:

~~~text
PipelineExecutionError
  caused by DataReadError
    caused by FileSystemException
~~~

Outer layers provide domain context; inner layers preserve the technical cause. Error wrapping should retain causes and stack traces in internal logs. Never replace every root cause with a generic exception that destroys traceability.

## 5. Domain Failures vs. Infrastructure Failures

Distinguishing these two groups guides handling decisions:

- **Domain failure:** a business or domain-model condition is unsatisfied. For example, an order was cancelled and therefore cannot be paid.
- **Infrastructure failure:** an operation cannot complete due to supporting systems. For example, the database is unreachable or disk is full.

A domain failure typically requires changing input data, state, or business decisions. An infrastructure failure may be transient and sometimes retryable.

Example:

~~~text
workflow "approve-order" {
    load order "ORD-1042"
    require order.status == "PENDING"
    approve order
}
~~~

If the order status is `CANCELLED`, the `require` condition fails. That is a domain failure or business rejection. If the order service stops responding, that is an infrastructure failure. Do not report both with a generic `"Approval failed"` message when users need to know how to respond.

Some systems model domain failures as normal control-flow outcomes such as `Rejected` or `NotEligible` instead of exceptions. This choice depends on whether that outcome is a routine possibility in the business flow or an exceptional condition that should abort execution.

## 6. How Errors Propagate Across Steps

A DSL may execute a single statement, a sequential pipeline, or a workflow graph. When a step fails, the engine must define the blast radius.

### 6.1. Fail-Fast

Under fail-fast, an unhandled error in the current step halts the containing execution unit.

~~~text
pipeline "report" {
    source "orders.csv"
    filter status == "PAID"
    aggregate total = sum(amount)
    output "report.csv"
}
~~~

If `source` fails, `filter`, `aggregate`, and `output` do not run. This is straightforward and suits cases where results are valid only if all inputs process successfully.

### 6.2. Continuing When Errors Are Isolated

Some record-processing tasks can skip failing records and continue:

~~~text
for each row in source("orders.csv") {
    on_error skip_record {
        transform row
    }
}
~~~

This is hypothetical syntax. If a DSL supports record skipping, it must explicitly define which errors are skippable, maximum error counts, how skipped records are logged, and whether the final outcome counts as partial success.

Not every exception should be skipped. Source disconnection, disk exhaustion, or invariant violations can make continuing unsafe.

### 6.3. Error Scopes

Errors can be handled at multiple levels:

- **Expression:** a conversion or function fails.
- **Record:** a single data item cannot be processed.
- **Step:** a pipeline statement fails to complete.
- **Block:** a group of operations treated as a unit.
- **Workflow:** the entire process halts or transitions to an error state.
- **Run:** execution terminates as failed, cancelled, or partially completed.

Handling scopes should be clearly defined. For example, catching an error inside an expression does not imply ignoring a workflow-level failure.

### 6.4. Step Dependencies

In graph-based workflows, failure of one step can block dependent steps from running:

~~~text
       Read source
        /      \
       v        v
   Validate   Enrich
       \        /
        v      v
       Combine
          |
          v
        Output
~~~

If `Read source` fails, `Validate` and `Enrich` lack inputs. The engine must mark them as `skipped` or `blocked`, distinguishing them from steps that actually ran and failed.

## 7. Error-Handling Strategies in a DSL

A DSL may offer constructs allowing authors to specify how expected errors are handled. Such constructs must have clear semantics and avoid turning every operation into a complex `try/catch` block.

### 7.1. Propagation to Caller

This is the simplest approach: an operation raises an error, and without a matching handler it propagates to the enclosing block or workflow. The runtime preserves the cause and attaches context.

~~~text
pipeline "daily" {
    source "orders.csv"
    transform records
    output "daily.csv"
}
~~~

Without explicit error handling, the pipeline stops when a step fails. This is usually a predictable default for sequentially dependent operations.

### 7.2. Catching Errors and Fallback Handling

A DSL may provide constructs similar to `try/catch`:

~~~text
try {
    read source "orders.csv"
} catch DATA_SOURCE_NOT_FOUND as error {
    use fallback_source "archive/orders.csv"
}
~~~

The syntax above is illustrative. Semantics must determine:

- Does the handler catch by error code, category, or type?
- Does the handler also catch internal errors?
- Which fields does the `error` variable expose?
- If the handler itself fails, which error propagates?
- Can the handler resume from the failing step or must it restart a unit?

Prefer catching specific error categories. Catching all errors and continuing can hide bugs or cause the system to emit corrupted outputs.

### 7.3. Success and Failure Branches

Some DSLs model outcomes with two explicit branches:

~~~text
result = execute_payment(order)

match result {
    success payment {
        record payment
    }
    failure reason {
        notify_operator(reason)
    }
}
~~~

This model fits when failure is an expected business outcome that must be handled explicitly. Result types can be statically checked to ensure authors handle all critical cases.

### 7.4. Default Values or Fallbacks

Configuration lookups may permit default values:

~~~text
timeout = config("service.timeout") default 30s
~~~

Fallbacks suit situations where replacement values are clearly meaningful and safe. Do not use default values to mask serious errors, such as substituting `0` for corrupted financial data without recording the failure.

### 7.5. Skipping or Quarantining Failing Items

In batch processing, a DSL can route invalid records to quarantine:

~~~text
process source "orders.csv" {
    on_invalid_record {
        write rejected_record to "rejected.csv"
    }
}
~~~

Outputs must record succeeded counts, rejected counts, and rejection reasons. If data was dropped, the final status should not report pure success without additional context.

## 8. Retries and Transient Errors

Retrying means re-executing an operation after it fails. Retries help for transient issues such as timeouts, brief disconnects, or overload responses. Retries are not a universal fix for every error.

### 8.1. Classifying Retryability

| Error Type | Should Retry? | Rationale |
|---|---|---|
| Transient DNS or connection error | Possible | Issue may resolve on its own |
| HTTP 429 or 503 | Possible, following service guidance | Respect `Retry-After` and rate limits |
| Timeout with unknown state | Only with safety mechanisms | Operation may already have completed on target |
| Invalid input data | Generally no | Re-running identical data does not fix the cause |
| Permission denied | Generally no | Requires permission or configuration change |
| Sustained resource exhaustion | Avoid continuous retries | Can worsen system overload |
| Unknown internal error | Do not auto-retry by default | May repeat bugs or side effects |

### 8.2. Backoff and Retry Limits

Immediate continuous retries from multiple workers can overwhelm a struggling service. Exponential backoff increases wait intervals between attempts:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt)
~~~

Jitter (random offset) can be added so workers do not retry in synchronized spikes. The DSL or runtime must cap retry counts, total wait duration, and maximum execution time.

Hypothetical syntax example:

~~~text
retry 3 times {
    call service "inventory"
}
~~~

Semantics must clarify whether `3` means total attempts or retries after the initial attempt, which errors are retried, and when to stop.

### 8.3. Idempotency

An operation is idempotent if executing it multiple times with identical inputs and matching conditions produces the same final state as executing it once. Reads usually behave this way; creating payments or sending emails generally are not automatically idempotent.

If a transaction-creation request retries after a timeout, the first request might have succeeded while the response was lost. Resending can create a duplicate transaction. To retry safely, target systems can support idempotency keys or status-lookup checks before resending.

Never permit automatic retries for non-idempotent side-effecting operations without protective safeguards or compensating rules.

## 9. Timeouts, Cancellation, and Resource Limits

An operation may hang instead of failing immediately. Timeouts cap waiting time; cancellation allows requesting that running work stop.

### 9.1. Timeouts

~~~text
call service "shipping" with timeout 5s
~~~

When the timeout expires, the runtime must determine:

- Is client-side request cancellation feasible?
- Might the target system continue processing?
- Can the final outcome be queried later?
- Which resources or locks must be released?
- Is the failure recorded as a timeout or an indeterminate state?

A client-side timeout does not imply the server-side operation was cancelled. For effectful operations, provide state reconciliation or idempotency.

### 9.2. Cancellation

A run may be cancelled by a user, scheduler, or system policy. The engine should propagate cancellation signals to supporting steps, stop launching new work, and release resources safely.

The `CANCELLED` status should be distinguished from `FAILED`. Cancellation can be an intentional control action rather than an error.

### 9.3. Resource Limits

The DSL or runtime can enforce limits:

~~~text
execution {
    timeout 10m
    memory_limit 2GB
    max_parallelism 4
}
~~~

This is an example syntax. When a limit is exceeded, the engine must report the resource type, enforced limit, and consuming step. Never raise limits infinitely or keep retrying a task rejected for exceeding quotas.

## 10. Consistency, Transactions, and Side Effects

Error handling grows complex when a DSL mutates external state—writing databases, provisioning resources, sending notifications, or updating external systems.

### 10.1. Atomic Transactions

Inside an atomic transaction, participating operations commit together or retain no changes, subject to the transaction manager's guarantees.

~~~text
transaction {
    debit account "A" amount 50
    credit account "B" amount 50
}
~~~

If `debit` succeeds and `credit` fails, the transaction can roll back to avoid imbalance. However, rollback is possible only when the backend supports transactions and every operation participates in the managed transaction scope.

Do not assume a DSL block with a `transaction` keyword automatically guarantees atomicity when operations span independent external services.

### 10.2. Compensation

In distributed workflows, not every action can roll back. Instead, systems can use compensating actions:

~~~text
workflow "book-trip" {
    reserve_flight
    reserve_hotel
    on_failure {
        cancel_flight_reservation
    }
}
~~~

This simplified example shows that if hotel booking fails after booking a flight, the system invokes flight cancellation to compensate. A compensating action does not always restore the exact prior state; it is a new business operation and can itself fail.

### 10.3. Partial Results

A pipeline may finish several steps and fail on the last one. The engine should persist step-level status and report which side effects occurred.

For example, three output files succeeded while the fourth failed due to disk space. The run status may be `PARTIAL_FAILURE`, accompanied by the list of created outputs and the failing step.

Without per-step state tracking, operators cannot tell whether to re-run the entire pipeline or resume from the failed step.

### 10.4. Checkpoints and Resume

Checkpoints store enough state to resume work from the last completed point. When resuming, the engine must determine:

- Which steps completed and whether their outputs remain valid?
- Have inputs changed since the previous run?
- Are there side effects that must not be repeated?
- Do DSL, runtime, and configuration versions match the prior run?
- Can state be recovered after an engine or server restart?

Resume must be designed alongside idempotency and consistency. Storing only a step index is insufficient when steps produce side effects or depend on changing data.

## 11. Errors in Record-Oriented Data Processing

Batch processing DSLs commonly choose between failing the whole batch, skipping bad records, or quarantining failing records.

Suppose a source contains the records:

| order_id | amount | status |
|---|---:|---|
| O-01 | 120.00 | PAID |
| O-02 | abc | PAID |
| O-03 | 75.00 | PENDING |
| O-04 | 50.00 | PAID |

If aggregation requires `amount` to be numeric, record `O-02` is invalid. Policies may include:

| Policy | Behavior | Consequence |
|---|---|---|
| Fail batch | Stop entire run upon hitting `O-02` | Prevents publishing incomplete data, though one bad row blocks the batch |
| Skip record | Skip `O-02` and continue | Partial output; requires reporting skipped record counts |
| Quarantine | Route `O-02` to an error file or dead-letter queue | Can be repaired and reprocessed separately |
| Coerce | Attempt conversion per defined rules | Safe only when conversion is domain-meaningful |
| Default | Substitute a fallback value | Risks distorting metrics if defaults lack justification |

A DSL may allow declaring policies:

~~~text
read "orders.csv" {
    on_invalid_record quarantine to "rejected-orders.csv"
    max_rejected 10
}
~~~

If invalid records exceed `max_rejected`, the engine can abort the batch. Define counting rules, check timing, and whether previously processed records are written to output.

## 12. Execution States

Do not represent entire execution outcomes with a single Boolean `success/failure` flag. A workflow may be running, waiting, cancelled, partially completed, or failed at a step.

An illustrative state model:

~~~text
PENDING
   |
   v
RUNNING ---------> CANCELLING
   |                    |
   |                    v
   |                 CANCELLED
   |
   +----> SUCCEEDED
   |
   +----> FAILED
   |
   +----> PARTIAL_FAILURE
~~~

State meanings:

| State | Meaning |
|---|---|
| `PENDING` | Created but not yet started |
| `RUNNING` | Currently executing |
| `SUCCEEDED` | Completed per defined policy |
| `FAILED` | Failed; completion criteria unmet |
| `PARTIAL_FAILURE` | Part of the work succeeded while another part failed |
| `CANCELLING` | Processing a cancellation request |
| `CANCELLED` | Stopped per cancellation request |

A system may also include `RETRYING`, `WAITING`, or `BLOCKED`. Define valid transitions and record the reason for each transition.

If policy allows skipping some invalid records, final status might be `SUCCEEDED_WITH_WARNINGS` or `PARTIAL_SUCCESS`. Exact state names matter less than publishing clear meanings so users are never misled into believing all data succeeded.

## 13. Logs, Traces, and Error Observability

A UI error message does not replace system observability. For DSLs executing in automated environments, record logs and traces to diagnose failures after runs finish.

### 13.1. Event-Structured Logging

Logs should capture structured events:

~~~text
execution.started
step.started
step.retry_scheduled
step.failed
execution.partial_failure
~~~

Each event can carry execution ID, step ID, timestamp, error code, duration, DSL source, and relevant resource info. Structured logs make search and aggregation far easier than unstructured text lines.

### 13.2. Step-Level Tracing

Traces connect steps within a run, especially when workflows span multiple services. A trace reveals which step waited longest, which retried, where failure originated, and which component consumed time.

### 13.3. Metrics

Useful metrics include:

- Counts of succeeded, failed, cancelled, and partially failed runs.
- Error rates by error code or step type.
- Average retry counts.
- Execution duration per step and overall workflow.
- Counts of rejected or quarantined records.
- Counts of timeouts or resource-limit violations.

Metrics highlight trends. They do not replace detailed logs for a specific execution.

### 13.4. Protecting Sensitive Data

Never write passwords, tokens, secrets, or full sensitive records into error messages. Logs should store only the minimum data needed to investigate. When referencing records, use IDs or access-controlled identifiers.

## 14. Designing Runtime Error APIs

Runtimes can use exceptions, typed result values, or a combination of both to represent failures.

### 14.1. Exceptions for Exceptional Situations

Exceptions fit when an operation cannot continue along the normal flow and the error must unwind to the caller. Example:

~~~java
try {
    executionEngine.run(program);
} catch (DslExecutionException error) {
    diagnosticReporter.report(error.diagnostic());
}
~~~

DSL exceptions should carry an error code, source location, execution context, and cause. Never throw an unstructured string message alone.

### 14.2. Typed Results for Expected Failures

When failure is a routine business outcome, use explicit typed results:

~~~java
sealed interface PaymentResult {
    record Success(String paymentId) implements PaymentResult {}
    record Rejected(String reason) implements PaymentResult {}
}
~~~

Callers must handle all cases enforced by the type system. This fits outcomes like `Rejected`, `NotEligible`, or `NotFound` when those are normal domain possibilities.

### 14.3. Avoid Using Exceptions for Every Control Branch

If a workflow routinely sees `NotFound` or `NotEligible`, throwing and catching exceptions for every branch degrades readability and performance. Conversely, do not return a generic `null` for every error, which discards root-cause details.

Practical convention:

- Use typed results for expected business states.
- Use structured exceptions for errors interrupting operations.
- Preserve technical causes when wrapping errors.
- Do not leak internal exceptions as part of the public DSL contract.

## 15. Safety Principles for Error Handling

Error handling itself introduces risk if handlers are overly broad or perform uncontrolled fallback actions.

Principles to follow:

1. **Never swallow errors silently.** When skipping, record counts, scope, and reasons.
2. **Never retry indefinitely.** Every retry policy needs attempt limits and time caps.
3. **Never blindly retry side-effecting operations.** Require idempotency or state verification.
4. **Never use fallbacks that corrupt data.** Replacement values must have clear business justification.
5. **Never catch everything and mark success.** Final status must reflect actual outcomes.
6. **Release resources.** Close files, connections, transactions, and locks on both success and failure paths.
7. **Bound exposed error details.** Never expose secrets, sensitive payloads, or unnecessary internals.
8. **Preserve root-cause trails.** Retain cause, execution ID, and source location.
9. **Distinguish cancellation from failure.** Cancellation can be a valid control result.
10. **Never continue on inconsistent state.** If post-error state cannot be determined, halt or enter a safe recovery procedure.

## 16. Testing Error Behavior

DSL testing must verify more than happy paths. Expected failures and post-error behavior must also be tested.

### 16.1. Testing by Error Category

| Scenario | What to Verify |
|---|---|
| Missing source | Accurate error code and source location |
| Missing read permission | No data read; logs do not leak credentials |
| Type mismatch in data | Failing record or step handled according to policy |
| Timeout | Wait time bounded and state not misinterpreted |
| Transient service error | Retried per configured count and backoff |
| Retry of resource-creation operation | No duplicates created with idempotency key |
| Mid-workflow step failure | Dependent steps marked properly |
| In-flight cancellation | Work halts cleanly and resources are released |
| Error handler also fails | Both original error and handler error preserved in diagnostics |
| Internal engine error | User gets appropriate error code; internal logs hold technical details |

### 16.2. Fault Injection

Fault injection deliberately induces failures in test environments—such as forcing service timeouts, dropping connections, exhausting disk space, or returning malformed payloads. This confirms the engine truly honors error policies rather than merely working when every system is healthy.

### 16.3. Testing Post-Error Consistency

For effectful operations, verify state after failure:

- Did transactions roll back as expected?
- Were temporary files cleaned up?
- Were partially created resources recorded?
- Did retries create duplicate records?
- Did resume skip already-completed steps properly?
- Does execution status reflect partial failure?

Verifying only that an exception was thrown is insufficient. Verify remaining data state and side effects as well.

## 17. Process for Designing an Error Policy for a DSL

Use the following workflow when specifying execution semantics:

1. **List operations that can fail.** E.g., reads, writes, queries, service calls, data conversions, and state updates.
2. **Identify causes and observability.** Distinguish data, domain, permission, infrastructure, resource, and internal errors.
3. **Choose error scopes.** Determine whether errors affect an expression, record, step, block, or whole workflow.
4. **Set default policies.** Define fail-fast, continue, rollback, or partial-success behavior when no handler exists.
5. **Identify handleable errors.** Select error codes or categories authors are allowed to catch.
6. **Define retries and timeouts.** Specify attempt counts, backoff, time limits, and idempotency requirements.
7. **Define recovery behavior.** Specify transactions, compensation, checkpoints, and resume for side effects.
8. **Design the diagnostic model.** Include error codes, source locations, execution IDs, and causes.
9. **Design execution states.** Distinguish succeeded, failed, cancelled, and partial outcomes.
10. **Test fault paths.** Inject malformed data and environment faults to verify behavior.
11. **Document for users.** Explain which errors are catchable, which propagate, and how to read diagnostics.

Policies must be reviewed with domain users and operators. A sensible default for a configuration DSL may be inappropriate for a transactional or distributed workflow DSL.

## 18. Common Mistakes

### 18.1. Treating Every Failure as One Generic Exception

If every situation turns into `ExecutionFailed`, users cannot tell malformed data from a temporarily unavailable service. Use stable error codes and cause categories.

### 18.2. Designing Only the Happy Path

A DSL may run smoothly on sample data yet fail unpredictably on missing files, denied permissions, or service timeouts. Specify error behavior alongside each operation's semantics.

### 18.3. Catching Too Broadly

A handler that catches all errors and continues can hide internal bugs or emit wrong results. Handle only error categories for which DSL authors have enough context to recover.

### 18.4. Unbounded Retries

Continuous retries amplify load on struggling systems and can prevent workflows from ever terminating. Cap attempt counts, durations, and retryable error types.

### 18.5. Ignoring Side Effects

Re-running an operation that creates transactions, sends emails, or provisions resources can repeat side effects. Require idempotency keys, state checks, or compensating actions.

### 18.6. Reporting Success After Dropping Data

If some records were skipped, outputs may be incomplete. Statuses and metrics must reflect that.

### 18.7. Losing Source Locations During Code Generation

If backend errors cannot map back to DSL code, users are forced to read generated SQL or target code to diagnose issues. Preserve source spans or source maps.

### 18.8. Logging Excessive Sensitive Data

Comprehensive logging does not mean logging every payload. Limit logged content, mask credentials, and restrict log access.

## 19. Self-Check Questions

1. Distinguish syntax errors, static semantic errors, and runtime errors with examples.
2. List at least five categories of root causes for runtime errors in a DSL.
3. Why should domain failures be distinguished from infrastructure failures?
4. What fields should a helpful runtime error diagnostic include?
5. Explain fail-fast, record-level error handling, and workflow-level error handling.
6. When should you retry? Why does a timeout not prove the target operation failed to complete?
7. How does idempotency make retries safe? Give an example of an operation that can produce duplicate side effects.
8. Distinguish rollback from compensation in distributed workflows.
9. Why should `PARTIAL_FAILURE` be distinguished from `SUCCEEDED`?
10. Propose an error policy for a batch data-processing DSL covering data errors, invalid-record limits, retries, and final outputs.
11. What problems can arise from a handler that catches all errors and continues?
12. Describe how to test a runtime when an external service times out after already receiving a resource-creation request.
