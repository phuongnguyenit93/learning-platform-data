# Reusing Use Cases from HTTP, Background Jobs, CLI, or Batch Processing

In the **Application Layer** chapter, this lesson focuses on how multiple entry points share a single application use case. Within the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, the goal is organizing software using layered architecture: the presentation layer receives external interactions, the application layer orchestrates use cases, business components protect rules, and the data access layer works with storage mechanisms.

A business capability may be triggered by an HTTP request, a scheduled job, a command-line interface (CLI), a message, or a data file for batch processing. If each trigger re-implements the rules and processing sequence on its own, the system ends up with multiple versions of the same behavior. When rules change, those versions easily drift apart. The application layer solves this by providing a use case contract that different input adapters invoke in common.

After this lesson, you will be able to:

- Distinguish a use case from the protocol or mechanism that triggers it.
- Design an application contract callable from HTTP, background jobs, CLI, and batch processing.
- Organize adapters to translate input data and caller context into appropriate commands.
- Handle transactions, access permissions, retries, idempotency, and errors consistently across trigger types.
- Test use cases independently of adapters while separately verifying each adapter's mapping.

## 1. Use Cases Are Independent of Entry Points

A use case describes a goal the application must accomplish, such as approving an order, recording a payment, issuing an invoice, or updating a profile. It is not synonymous with an endpoint, a CLI command, or a method invoked by a scheduler.

For example, the goal of **approving an order** can be triggered in several ways:

- A staff member sends an HTTP request from an admin screen.
- A background job automatically processes eligible orders after a deadline.
- An operator runs a CLI command to process a specific order.
- A batch program reads a list of order IDs from a file and processes each line.

If all four paths ask the application to execute the exact same approval behavior, they should call the same use case contract. Each adapter is responsible for understanding how it receives data, identifying the initiator, and translating data into application inputs. The use case is responsible for orchestrating the workflow and ensuring required rules are enforced.

What is reused is **application behavior**, not HTTP requests, controllers, CLI commands, or file formats. A background job does not need to loop back and call the system's own HTTP endpoint. It can invoke the application contract directly in the same process. Likewise, a batch processor should not copy approval logic into its file-reading loop.

Do not force two requests with different meanings into the same use case simply because they share a few steps. For instance, manual approval and auto-approval might have different policies, authority, or preconditions. In that case, they can be two separate use cases that call a shared business rule or common component. Share a single contract only when the operation's goal and guarantees are truly the same.

## 2. Use Case Contracts in the Application Layer

An application contract describes an operation in the language of the application. It should not depend on `HttpServletRequest`, `ResponseEntity`, `CommandLineRunner`, CSV formats, or scheduler annotations.

For example, the approve-order use case can be expressed as follows:

~~~java
import java.util.UUID;

public record ActorId(String value) {}

public record ApproveOrderCommand(
        UUID orderId,
        ActorId actorId,
        String reason
) {}

public record ApprovalResult(
        UUID orderId,
        String status,
        boolean changed
) {}

public interface ApproveOrder {
    ApprovalResult execute(ApproveOrderCommand command);
}
~~~

`ApproveOrderCommand` holds the data the use case needs: which order is approved, who performs it, and the reason. `ActorId` is an identifier in the application's language, not a Spring Security principal object. `ApprovalResult` describes the outcome in application semantics, not an HTTP response or CLI output line.

Not every use case needs `actorId` or `reason`. Include them in the command only when they are meaningful for permission checks, auditing, or business rules. Values such as correlation ID, tenant, or execution timestamp should also be passed in only when the application actually needs them; avoid turning commands into bags carrying every protocol header and metadata field.

An application service implementation can coordinate components like this:

~~~java
import java.time.Clock;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ApproveOrderService implements ApproveOrder {
    private final OrderRepository orders;
    private final ApprovalAuthorization authorization;
    private final Clock clock;

    ApproveOrderService(
            OrderRepository orders,
            ApprovalAuthorization authorization,
            Clock clock) {
        this.orders = orders;
        this.authorization = authorization;
        this.clock = clock;
    }

    @Override
    @Transactional
    public ApprovalResult execute(ApproveOrderCommand command) {
        var order = orders.getById(command.orderId());
        authorization.checkCanApprove(command.actorId(), order);
        var result = order.approve(
                command.actorId(), command.reason(), clock.instant());
        orders.save(order);
        return new ApprovalResult(
                order.id(), result.status().name(), result.changed());
    }
}
~~~

This is an illustrative example; `OrderRepository`, `ApprovalAuthorization`, `Order`, and `Clock` are contract or model types defined by the project. The main point is that the application service orchestrates loading the order, checking permissions, invoking business behavior, and saving the result within an appropriate unit of work. `@Transactional` is how Spring typically sets transaction boundaries for local persistence operations; projects using other frameworks can apply an equivalent mechanism.

The application layer does not need to know who sent an HTTP request, what the CLI command is named, or which file a batch job is reading. It receives a command and executes the use case per the defined contract.

## 3. Diagram of Multiple Adapters Sharing One Use Case

Input adapters convert their own data formats into the same command:

~~~mermaid
flowchart TD
    H[HTTP Controller] -->|ApproveOrderCommand| U[ApproveOrder contract]
    S[Scheduled Job] -->|ApproveOrderCommand| U
    C[CLI Command] -->|ApproveOrderCommand| U
    B[Batch Importer] -->|ApproveOrderCommand per line| U
    U --> A[ApproveOrderService]
    A --> P[Check permissions and business rules]
    A --> R[OrderRepository]
    R --> D[(Database)]
~~~

In a layered application, these adapters typically belong to the presentation area or inbound integration area; the use case service belongs to the application layer. Repositories and storage adapters are components used by the application layer through appropriate contracts. Specific package or module placements may vary, as long as dependency directions and contract ownership are clear.

These logical layers can run inside the same Spring application. Having multiple input adapters does not require splitting into multiple services or processes. Conversely, if you later need to deploy the CLI or worker in a separate process, the application contract and message exchange can be packaged at an appropriate boundary.

## 4. HTTP Adapter: Converting Requests into Commands

The controller receives data under the HTTP contract, obtains the authenticated identity, and converts it into a command. For example:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
import java.util.UUID;

record ApproveOrderRequest(@NotBlank String reason) {}
record ApprovalResponse(UUID orderId, String status) {}

@RestController
class OrderApprovalController {
    private final ApproveOrder approveOrder;

    OrderApprovalController(ApproveOrder approveOrder) {
        this.approveOrder = approveOrder;
    }

    @PostMapping("/orders/{orderId}/approval")
    ResponseEntity<ApprovalResponse> approve(
            @PathVariable UUID orderId,
            @Valid @RequestBody ApproveOrderRequest request,
            @AuthenticationPrincipal OperatorPrincipal principal) {

        var command = new ApproveOrderCommand(
                orderId,
                new ActorId(principal.actorId()),
                request.reason());
        var result = approveOrder.execute(command);
        var response = new ApprovalResponse(
                result.orderId(), result.status());
        return ResponseEntity.ok(response);
    }
}
~~~

`OperatorPrincipal` is an application principal type supplied by the security system after authentication. The controller does not take `actorId` from a client-declared body field. It converts HTTP data into a command, calls the use case, and maps the result into a response. The controller does not load orders, check approval conditions, or write data itself.

The HTTP adapter can also validate request syntax and map application errors to status codes. Those details belong to the HTTP contract; they should not alter the meaning of `ApproveOrderCommand`.

## 5. Adapter for Background Jobs and Schedules

A scheduled job can find due orders and invoke the same use case for each order. Finding the list can be done via a separate query/use case so the job does not access internal tables or repositories directly:

~~~java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import java.time.Clock;

@Component
class AutoApprovalJob {
    private static final int PAGE_SIZE = 100;
    private static final ActorId SYSTEM_ACTOR = new ActorId("system:auto-approval");

    private final FindOrdersDueForApproval findDue;
    private final ApproveOrder approveOrder;
    private final Clock clock;

    AutoApprovalJob(
            FindOrdersDueForApproval findDue,
            ApproveOrder approveOrder,
            Clock clock) {
        this.findDue = findDue;
        this.approveOrder = approveOrder;
        this.clock = clock;
    }

    @Scheduled(fixedDelayString = "${jobs.order-approval.delay}")
    void run() {
        var dueOrders = findDue.execute(clock.instant(), PAGE_SIZE);
        for (var orderId : dueOrders) {
            approveOrder.execute(new ApproveOrderCommand(
                    orderId, SYSTEM_ACTOR, "AUTO_APPROVAL"));
        }
    }
}
~~~

`FindOrdersDueForApproval` is a separate read contract, while `ApproveOrder` executes each approval operation. The job only orchestrates the schedule and passes the configured system identity. Auto-approval is only appropriate when business policy permits it; a system actor must not be used to bypass conditions or permissions that ought to be checked.

In a production environment, the job needs record limits, pagination or checkpoints, outcome recording, and per-order error handling. If an order fails transiently, a retry can be scheduled; errors caused by rule violations typically need to be recorded for handling rather than retried infinitely. When multiple workers can run concurrently, an appropriate work-claiming or locking mechanism is needed to prevent racing execution.

Background jobs can be triggered by a scheduler, message broker, or internal event. The corresponding adapter still converts the message into a use case command. For messages that may be redelivered, assume the same message can arrive multiple times and design the operation to be safe when repeated.

## 6. CLI Adapter: Converting Arguments into Commands

A CLI typically receives order ID and reason from arguments or interactive prompts. After syntax validation and operator identification, the adapter calls the same contract:

~~~java
import java.util.UUID;

class ApproveOrderCli {
    private final ApproveOrder approveOrder;

    ApproveOrderCli(ApproveOrder approveOrder) {
        this.approveOrder = approveOrder;
    }

    int execute(
            UUID orderId,
            String reason,
            ActorId authenticatedOperator) {
        var command = new ApproveOrderCommand(
                orderId, authenticatedOperator, reason);
        var result = approveOrder.execute(command);
        System.out.printf("Order %s: %s%n",
                result.orderId(), result.status());
        return 0;
    }
}
~~~

This is the body of a CLI adapter; libraries like Spring Shell, picocli, or another argument parser can call this method. The adapter is responsible for printing messages and choosing exit codes. It does not need to re-implement approval rules. `authenticatedOperator` must come from an authentication mechanism suited to the operational environment; never assume anyone can simply pass an arbitrary actor string.

## 7. Batch Adapter: Invoking the Use Case per Record

Batch processors commonly read data from CSVs, exported spreadsheets, interchange files, or other data sources. The adapter parses each record, validates format, maps it into a command, and invokes the same use case:

~~~java
import java.util.UUID;

for (var row : approvalFile.rows()) {
    UUID orderId;
    try {
        orderId = UUID.fromString(row.orderId());
    } catch (IllegalArgumentException invalidRow) {
        report.invalid(row.lineNumber(), "Invalid order ID");
        continue;
    }

    try {
        var command = new ApproveOrderCommand(orderId, batchActor, row.reason());
        var result = approveOrder.execute(command);
        report.success(row.lineNumber(), result.status());
    } catch (BusinessRuleViolation rejected) {
        report.rejected(row.lineNumber(), rejected.getCode());
    }
}
~~~

The snippet above only illustrates mapping and error classification; `approvalFile`, `batchActor`, and `report` types are defined by the adapter. A batch job can continue past malformed or business-rejected records while summarizing results so operators know which lines succeeded and which need attention.

Do not catch every exception and ignore it. Configuration errors, lost database connections, or programming bugs may require halting the batch to avoid generating a false success report. Distinguish per-line data errors, recordable business rejections, and infrastructure failures requiring retries or halting the process.

For large datasets, processing each record in its own transaction may suit better than one transaction wrapping the entire file. Chunking can also balance performance and recoverability. The choice depends on atomicity requirements: the whole file must succeed, each line is independent, or each group of lines is a unit of work. If the process stops midway, checkpoints or deduplication keys help resume without reprocessing completed data incorrectly.

## 8. Rules to Preserve When Reusing Use Cases

### Caller Context and Authorization

HTTP may obtain identity from a session or token; CLI may use an operator account; scheduled jobs use a service account; batch jobs may run under the uploader's identity or a system account. Each adapter is responsible for authenticating the identity source and passing a trustworthy identifier into the command when the application needs it.

Do not rely solely on HTTP security filters to protect critical rules. The same use case may be invoked from a CLI or scheduler, where no HTTP filter exists. Action permissions and business conditions need to be checked at the appropriate boundary inside the application or business model. Adapters can still enforce extra checks of their own, such as endpoint access or admin command privileges.

### Transactions and Atomicity Scope

For a single operation, the transaction boundary usually wraps the use case so needed storage changes succeed or roll back together. When a batch calls a use case many times, each call can be its own transaction or a chunk can share a transaction. Avoid keeping a single transaction open for thousands of records by default, as it can hold locks too long, inflate memory usage, and make rollbacks very expensive.

If a use case must call an external service over the network, consider not holding the database transaction open during network waits. External exchange steps can be separated from local updates, using outbox/inbox or a multi-step workflow when high reliability is required. A local database transaction does not automatically guarantee a distributed operation executes once.

### Idempotency, Retries, and Concurrency Handling

Schedulers, message brokers, and batches may re-run after timeouts or crashes. An operation should define its behavior when receiving the same request multiple times. For instance, approving an already-approved order can return the current result if that is the chosen convention, or return a conflict if duplicate calls must be treated as errors. What matters is that the behavior is explicit and consistent.

If duplicate prevention is required at the storage level, checking state in memory alone is insufficient. Unique keys, optimistic locking, idempotency records, or leased work claiming can be used. When multiple workers process an order simultaneously, protect state transitions so outcomes are not overwritten or side effects triggered twice.

Retries should apply only to recoverable errors, with bounded attempts, backoff intervals, and observability. Business errors such as an ineligible order do not disappear on repeated retries. Separate technical retries from asking users to fix data or seek different approval.

### Outcomes and Errors per Adapter

The use case returns outcomes in the language of the application. Each adapter decides how to present that outcome:

| Adapter | Success Outcome | Errors to Express |
|---|---|---|
| HTTP | Response body and status code | Map input, permission, and business errors to HTTP codes per API |
| Scheduled job | Logs, metrics, run status | Record per-item errors, retry transient errors, or mark run failed |
| CLI | Operator message and exit code | Clear message; non-zero exit code when command fails per CLI contract |
| Batch | Summary report and per-line status | Classify failed lines, allow continuing or halting per batch policy |

Do not put `ResponseEntity`, exit codes, or CSV report structures into the use case's return value. Translating at the adapter prevents a use case from being coupled to one presentation style.

### Tracing and Auditing

When the same use case is invoked from multiple sources, logs need to help identify the trigger source, actor, correlation ID, and target object. Pass needed context explicitly or use a controlled context mechanism. Do not implicitly read thread-local HTTP request data inside an application service, because schedulers and batches may have no request.

Important actions should record the actor and audit outcomes in a reliable store. If events must be emitted after persisting data, consider a transactional outbox to avoid cases where data commits without sending the message or a message is sent before a transaction rolls back.

## 9. When Should a Use Case Be Split?

Not every entry point should call the exact same method. Split use cases if their goals, rules, permissions, or guarantees differ significantly. A few examples:

- `ApproveOrder` performed by staff may require management permissions and an approval reason.
- `AutoApproveEligibleOrders` can be a separate use case applying automatic policies and a system actor; it may invoke `ApproveOrder` per order if semantics are genuinely compatible.
- `ImportOrders` can be responsible for orchestrating an import workflow, aggregating errors, and checkpointing; each valid order after parsing can be passed to the appropriate create-order use case.
- `RetryFailedNotifications` is a different operation from sending a notification the first time, because retry policies and tracked state differ.

Splitting use cases does not mean duplicating rules. Shared business rules can live in the business model or an appropriate domain service. The application layer orchestrates them per goal. Do not build one generic method full of flags like `isScheduled`, `isBatch`, `isCli` if those flags force a single operation into confusing behavioral branches.

## 10. Testing Reusability

The application layer should be tested through use case contracts without starting an HTTP server, shell, or scheduler to verify core rules:

| Test Scope | Focus | Example |
|---|---|---|
| Use case unit tests | Orchestration, permissions, and business rules | Valid order transitions to approved; unauthorized actor is rejected |
| Idempotency tests | Repeated calls have deterministic behavior | Re-approving the same order returns the defined outcome without duplicate side effects |
| HTTP adapter tests | Mapping request/principal to command | Order ID, actor, and reason are passed properly; application errors become proper responses |
| Scheduled job tests | Selecting and invoking due items | Job passes system actor, limits item count, and logs errors per policy |
| CLI tests | Parsing arguments and formatting output | Invalid order ID is rejected; success prints message and returns proper exit code |
| Batch tests | Mapping each line and recovery | Invalid lines are reported, valid lines are processed; checkpoints prevent unintended reprocessing |

A good sign is that unit tests for `ApproveOrderService` do not need changes when adding a CLI or batch adapter. When adding an adapter, testing mainly covers how the adapter converts inputs, actor, and results. If you have to modify the use case just because a CSV format or HTTP header name changed, adapter details may be leaking into the application contract.

## 11. Design Self-Review

When wanting to invoke a capability from multiple sources, ask yourself:

1. Do the trigger sources truly require the same goal and business guarantees?
2. Is there a clear application contract for all adapters to invoke directly?
3. Does the command contain the data the use case needs while avoiding HTTP, CLI, or file-format dependencies?
4. Is caller identity authenticated at the adapter and authorization checked in the right place?
5. Are transaction scope, retries, idempotency, and concurrency handling suited to single requests vs. batches?
6. Does each adapter have its own way of presenting results and errors without changing the application contract?
7. Can the use case be tested independently of how it is triggered?

If an adapter has to call an internal endpoint over HTTP just to reuse business logic, consider calling the application contract directly when they share a deployment boundary. If multiple adapters are duplicating rules, move those rules into the appropriate use case or business model. If behaviors have different goals, split use cases rather than forcing them into a shared API.

## Conclusion

The application layer lets multiple entry points share behavior by exposing protocol-independent use case contracts. HTTP, schedulers, CLI, and batch jobs convert their own data into commands, supply trustworthy caller context, and invoke the same contract when business goals align. The application layer orchestrates rules and transactions; each adapter handles receiving input, boundary authentication, presenting outcomes, and error recovery specific to its channel. This design reduces duplication, keeps behavior consistent, and allows adding new triggers without rewriting the use case.
