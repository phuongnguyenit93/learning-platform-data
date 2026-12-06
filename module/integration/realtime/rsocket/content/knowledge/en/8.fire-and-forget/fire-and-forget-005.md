# Designing Application-Layer Confirmations When Processing Results Are Needed

## Lesson Objectives

Fire-and-forget (FNF) lets one side send a payload without waiting for a business reply in the same interaction. This makes signaling fast and simple, yet raises an important question: if the client needs to know whether the server received the command, persisted it, or finished executing the work, where should we design the confirmation mechanism?

After this lesson, you can:

- Distinguish between send operation completion and confirmation that the server processed the business logic.
- Choose between request-response, status querying, and a status update stream.
- Design command IDs, correlation IDs, and idempotency keys to support safe retries.
- Determine confirmation timing aligned with storage and processing boundaries.
- Handle timeouts, dropped connections, duplicate sends, and business errors.
- Implement a confirmation API using Spring Boot and RSocket.

## What Does FNF Confirm and What Does It Not Confirm?

In RSocket, request-fire-and-forget is a one-way interaction model. The requester sends a payload; the responder processes it according to the application contract and sends no response payload for that request.

For example, a client sends a cache invalidation signal:

```java
Mono<Void> sent = requester
    .route("cache.invalidate")
    .data(new CacheInvalidation("product:42"))
    .send();
```

The `Mono<Void>` publisher from the client API indicates that the send operation completed or errored under the client's lifecycle. It carries no business result such as "cache was invalidated," "command was durably saved," or "processing succeeded." After sending finishes, the client cannot infer server-side processing status solely from publisher completion.

You must distinguish the following milestones:

| Milestone | Meaning | Can it be inferred from FNF? |
|---|---|---|
| Client constructs command | Application created the payload and prepared to send | Yes, on the client side |
| Client completes send operation | Client-side send API completed per library contract | Observable on the client side |
| Server receives and decodes payload | Payload arrived at the responder and was decoded | No business confirmation returned to the requester |
| Server accepts command | Command is valid and recorded according to application policy | No |
| Work starts | Worker began execution | No |
| Work completes | Business result was committed or confirmed failed | No |

When a connection drops around the time of sending, the client may not know whether the server received the payload. If it resends automatically, the server may receive a duplicate command. This is an indeterminate outcome state; it does not necessarily mean failure.

Therefore, FNF fits when the sender accepts receiving no processing result per message, such as best-effort signals, loss-tolerant telemetry, or non-critical notifications. When outcomes affect money, data, access permissions, or business state, an explicitly designed confirmation is required.

## Choosing the Right Type of Confirmation

Not every system needs to wait until all work completes. Identify what the sender actually needs to know.

| Confirmation level | Question answered | Example status |
|---|---|---|
| Accepted | Did the server authenticate, validate, and record the command? | `ACCEPTED`, `REJECTED` |
| Queued | Was the job saved to a durable queue? | `QUEUED` |
| Processing | Has a worker started executing it? | `PROCESSING` |
| Final outcome | Did the business operation succeed or fail? | `SUCCEEDED`, `FAILED` |

An `ACCEPTED` reply only means the server accepted the command under the published contract. It must not be interpreted as `SUCCEEDED`. If the API only confirms enqueueing, documentation and status names must state exactly that.

There are three common implementation approaches:

1. **Use request-response from the start:** the client sends the command and receives an acceptance or rejection confirmation. This fits when the server can decide quickly.
2. **Submit the command then query status:** the client receives a command ID, then calls a status route when needed. This is simple and fits long-running jobs.
3. **Submit the command then subscribe to an update stream:** the client opens a request-stream to receive state transitions. This is useful when realtime updates across multiple processing steps are needed.

If confirmation is needed, request-response is usually a more natural choice than FNF. Only keep FNF for commands when an independent confirmation channel is thoroughly designed and operated.

## Command and Confirmation Model

A command contract should carry stable identifiers. Example:

```java
import java.time.Instant;

record RebuildCommand(
    String commandId,
    String idempotencyKey,
    String target
) {}

record SubmissionAck(
    String commandId,
    String state,
    Instant acceptedAt
) {}

record StatusQuery(String commandId) {}

record JobStatus(
    String commandId,
    String state,
    String detail,
    Instant updatedAt
) {}
```

Each field serves a distinct role:

- `commandId` identifies a command in the system and is used for querying status and linking logs.
- `idempotencyKey` identifies the same business intent when the client resends due to timeout or connection loss.
- `state` describes the processing milestone reached.
- `acceptedAt` and `updatedAt` help consumers understand when the state was recorded.

In multi-tenant systems, idempotency keys should be scoped appropriately, such as combining tenant, command type, and the client-provided key. Never use a guessable value as an access credential to status data.

## Approach 1: Confirming Acceptance via Request-Response

This is a good option when the server can authenticate, validate, and record the command in a short time. The handler returns `ACCEPTED` only after the command is persisted according to the system's durability policy.

Server-side example:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
class JobController {

    private final JobService jobService;

    JobController(JobService jobService) {
        this.jobService = jobService;
    }

    @MessageMapping("jobs.submit")
    Mono<SubmissionAck> submit(RebuildCommand command) {
        return jobService.acceptOnce(command)
            .map(job -> new SubmissionAck(
                job.commandId(),
                "ACCEPTED",
                job.acceptedAt()
            ));
    }

    @MessageMapping("jobs.status")
    Mono<JobStatus> status(StatusQuery query) {
        return jobService.findStatus(query.commandId());
    }
}
```

Client side:

```java
Mono<SubmissionAck> accepted = requester
    .route("jobs.submit")
    .data(command)
    .retrieveMono(SubmissionAck.class);

Mono<JobStatus> currentStatus = accepted.flatMap(ack ->
    requester
        .route("jobs.status")
        .data(new StatusQuery(ack.commandId()))
        .retrieveMono(JobStatus.class)
);
```

Here, `acceptOnce` must ensure the command is validated and recorded consistently. If the job is placed on a queue, confirmation should only be returned after the queue or outbox write succeeds per the system's guarantees.

Do not keep a request-response open for minutes just waiting on a background task. Confirm acceptance quickly, return the command ID, and provide a status route for the client.

## Approach 2: Tracking Outcomes via Request-Stream

For long-running tasks, the server can expose a status stream. The client sends the command ID to subscribe to updates:

```java
record WatchJob(String commandId) {}

@MessageMapping("jobs.watch")
Flux<JobStatus> watch(WatchJob request) {
    return jobService.watch(request.commandId());
}
```

The client receives multiple status updates:

```java
Flux<JobStatus> updates = requester
    .route("jobs.watch")
    .data(new WatchJob(commandId))
    .retrieveFlux(JobStatus.class);
```

A stream may emit `QUEUED`, `PROCESSING`, then `SUCCEEDED` or `FAILED`. Upon reaching a terminal state, the client can cancel the subscription or let the server complete the stream.

Account for the possibility that the client disconnects while watching. If statuses are only emitted as ephemeral events, the client might miss the final update. A safe design typically combines:

- Persisting current state queryable by `commandId`.
- Allowing the stream to emit the current state first, followed by subsequent transitions.
- If exact replay is required, storing event history and supporting a cursor or sequence number.
- On reconnect, having the client query current state or resume from the saved cursor.

If the client subscribes to the stream after the command has already finished, the server must still return the terminal state from the state store. Never rely on the client always being online to catch a single ephemeral event.

## Approach 3: Keeping FNF and Using an Independent Confirmation Channel

Some architectures need to send via FNF because the requester must not hold a request-response per command. In that case, commands can be sent via FNF while statuses arrive over a separate request-stream, request-channel, or event system.

Flow diagram:

```mermaid
sequenceDiagram
    participant C as Client
    participant R as RSocket Server
    participant D as Durable Command Store
    participant W as Worker

    C->>R: Subscribe to watch commandId
    R-->>C: Current status / update stream
    C->>R: FNF command(commandId)
    R->>D: Validate and record command
    D-->>R: Recorded
    R->>W: Dispatch job
    W->>D: Update PROCESSING
    D-->>R: Status event
    R-->>C: PROCESSING
    W->>D: Commit SUCCEEDED or FAILED
    D-->>R: Outcome event
    R-->>C: Terminal status
```

An independent confirmation channel needs a way to correlate replies with the original command. Use `commandId` or `correlationId` so the client knows which command each status belongs to. If a client sends multiple commands concurrently, never correlate replies merely by arrival order.

This pattern involves more moving parts than request-response. Choose it only when there is a clear architectural reason, such as when the client already maintains a shared realtime stream across many commands.

## Confirmation Timing and Durability

Confirmation must be tied to a concrete commitment. If the server returns `ACCEPTED` before persisting the command, the process could crash immediately afterward and lose the work even though the client received confirmation.

A reliable ingestion workflow typically includes:

1. Authenticate the sender and verify permission to execute the command.
2. Validate structure, limits, and business preconditions.
3. Check the idempotency key to detect already-processed requests.
4. Write the command or outbox record in an appropriate transaction.
5. Return the acceptance confirmation only after the transaction commits.
6. Have a worker pick up the job, update status, and store the final outcome.

If you need to update a database and publish a message to a broker, consider the Transactional Outbox pattern. It avoids gaps between committing business data and emitting the event. Implementation details depend on the system's database and broker.

There is no single universal confirmation for all stages. For example:

- `ACCEPTED`: the server recorded the command.
- `QUEUED`: the job was persisted for worker execution.
- `SUCCEEDED`: the business outcome was committed.
- `FAILED`: a terminal error was determined according to the retry policy.

Status names need clear definitions; avoid ambiguous words like `OK` or `DONE` when they do not specify which commitment was reached.

## Retries, Timeouts, and Handling Duplicate Commands

A timeout only indicates that the client did not receive a result within the wait window. It does not prove the server did not process the command. The server may have committed while the response was lost, or the command may never have reached the server.

To handle this situation:

- The client generates a stable `commandId` and `idempotencyKey` for one business intent.
- When retrying the same intent, the client sends the same idempotency key.
- The server places a unique constraint over the appropriate key scope so two concurrent requests cannot create two jobs.
- If the key already exists, the server returns the status or result of the prior command.
- The client uses the status route to distinguish `PROCESSING`, `SUCCEEDED`, and `FAILED`.

Never generate a new idempotency key for each retry. Doing so makes the server treat each send as an entirely different command.

Classify errors before retrying:

| Error type | Handling approach |
|---|---|
| Malformed payload or insufficient permissions | Reject; fix data or permissions before resending |
| Transient errors such as connection loss or overload | Bounded retry, exponential backoff, and jitter |
| Timeout with indeterminate outcome | Look up by commandId/idempotencyKey before creating a new command |
| Unrecoverable business error | Mark FAILED and return an appropriate reason |
| Same command sent multiple times | Return recorded status/result; do not re-execute side effects |

Idempotency does not happen automatically just because a payload has an `idempotencyKey` field. The server must store the key, state, and associated outcome, while safely handling concurrent requests. Key retention must exceed the duration over which the client or infrastructure can retry.

## Rate Limiting and Server Protection

FNF has no response stream for the requester to adjust pace per item like request-stream or request-channel. If the client sends faster than processing capacity, the server can accumulate queues, increase latency, or exhaust resources.

Measures commonly needed include:

- Limiting command counts per client, tenant, or route.
- Using bounded-capacity queues with a rejection policy when full.
- Limiting payload size and send rate.
- Batching small events if business logic allows.
- Using leases if the RSocket implementation and configuration support them, while understanding lease limitations.
- Monitoring received, rejected, pending commands, and processing duration.

If the sender needs demand-based throttling or needs to know when the server is ready for the next item, consider request-stream or request-channel. Do not use FNF for an unbounded high-volume data stream without application-layer quotas and load control.

## Security and Observability

A status confirmation route can expose business data. The server must verify that the caller is authorized to view the corresponding command; knowing `commandId` should not automatically grant access.

Do not place tokens, sensitive data, or full business payloads in logs. Log fields that aid investigation, such as:

- `commandId` and `correlationId`.
- Command type and route.
- Tenant or normalized identity per logging policy.
- Prior/new status and transition timestamp.
- Retry count, processing duration, and classified error code.

Useful metrics include accepted, rejected, and failed command rates, backlog depth, latency from `ACCEPTED` to terminal state, and duplicate requests deduplicated.

## Design Checklist

Before choosing FNF or implementing confirmation, answer:

1. Does the sender need to know sent, accepted, queued, or completed?
2. If no confirmation arrives, can the outcome remain unknown or must it be determined immediately?
3. Can the same command be resent without creating duplicate side effects?
4. Where is command status stored and for how long is it retained?
5. How does the client recover status after a reconnect?
6. Who is authorized to submit commands and who is authorized to read statuses?
7. How does the server rate-limit and handle full queues?

If you only need to send best-effort signals, FNF is a compact choice. If acceptance confirmation is needed, use request-response. If tracking a long-running task is needed, combine a command ID with status queries or request-stream. If durable storage and work distribution across multiple services are needed, consider a broker and the outbox pattern.

## Self-Check Exercise

**Scenario:** A client sends a report-generation command using FNF. The connection drops immediately after sending. The client does not know whether the server saved the command.

- Why can't you conclude the command failed solely from the connection error?
- Which field will you use to identify the same business intent when retrying?
- What data must the server persist before returning `ACCEPTED`?
- Which status will the client query to know the report has finished?
- If the client loses connection while receiving the status stream, how does it recover the final status?

A sound design must answer these questions without assuming that the network is always stable or the client is always online.
