# Idempotency When Retrying After Disconnection

> **Chapter:** Connections and Recovery  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY — build asynchronous network clients/servers with Netty, applying EventLoop, Channel, pipelines, codecs, backpressure, and TLS for safe connection recovery.

## Learning Objectives

After this lesson, learners can:

1. Explain why a disconnect or timeout prevents the client from knowing whether the server executed a command.
2. Distinguish **message redelivery**, **idempotent processing**, **at-least-once delivery**, and **exactly-once business effect**.
3. Design idempotency keys, business responses, and a deduplication store shared across multiple server instances.
4. Integrate retry mechanics into the Netty connection lifecycle without blocking the EventLoop or mismanaging `ByteBuf`.
5. Test critical failure points: lost ACKs, server crashes before/after commit, concurrent retries, payload mismatches, and key retention expiration.

## 1. The Problem: Losing a Connection Does Not Mean the Command Failed

Suppose a client sends an order-creation command to a Netty server. The server receives the command, writes the order to the database, and commits successfully. Just as the server prepares to return the result, the TCP connection drops. The client sees only a timeout.

From the client's side, two possibilities are indistinguishable from socket state alone:

- The command **never reached the server** or the transaction rolled back: it must be retried to complete.
- The command **already committed** yet the result never reached the client: uncontrolled resending will create another order or charge money again.

Netty can detect Channel closure, write failures, or timeouts, but cannot deduce commit status from those network events. Completion of a **ChannelFuture** after a write is also not confirmation that the business operation finished. Likewise, TCP ACKs belong to the transport layer, not application transaction commitments.

~~~mermaid
sequenceDiagram
    participant C as Netty Client
    participant S as Netty Server
    participant D as Database
    C->>S: CREATE_ORDER, key=K
    S->>D: Write order + key K in one transaction
    D-->>S: COMMIT, orderId=O42
    S--xC: RESULT(K, O42) lost
    Note over C: Timeout, reconnect
    C->>S: CREATE_ORDER, key=K (retry)
    S->>D: Look up stored result for K
    D-->>S: O42
    S-->>C: RESULT(K, O42)
~~~

**Principle:** When the outcome is uncertain, the client may resend **the same logical request with the same idempotency key**. The server is responsible for ensuring the business effect is not duplicated and returning a consistent result.

## 2. Understanding Idempotency and Its Guarantee Scope

An idempotent operation has the property that applying it multiple times leaves the system in the same state as applying it once. In distributed systems, this is commonly realized by recognizing that a **logical operation** has already been executed and returning the prior result for duplicate deliveries.

Examples:

| Operation | Naturally Idempotent? | Notes |
| --- | --- | --- |
| Set order status to PAID | Possibly | If setting the same value does not re-trigger side effects |
| Increment balance by 100 | No | Each execution adds another 100 |
| Create new order with random ID | No | Retries can create multiple orders |
| Create order with key K, checked against durable dedup store | Yes, under key K | Same logical operation creates only one order while the key remains valid |
| Send email after creating order | Not automatically | Requires outbox and deduplication at event publisher/recipient |

Distinguish three guarantee levels:

- **At-most-once delivery/processing:** commands may be lost, while duplication is avoided; unsuitable when completion is mandatory.
- **At-least-once delivery:** the client keeps retrying until receiving a final result or escalating to reconciliation; messages may arrive multiple times.
- **Idempotent effect:** even if the server receives the same operation multiple times, the business impact is constrained to once and the recorded result is returned.

Never claim **exactly-once end-to-end** solely because you use Netty, TCP, or a request key. Single-execution of **effects** holds only within the boundary where the system can record keys and deduplicate atomically. For emails, external payment providers, brokers, or other systems, add idempotency mechanisms at each boundary.

## 3. Identifying a Logical Operation

A command needs an identifier that stays **stable across all retries**, including across reconnects:

~~~json
{
  "type": "COMMAND",
  "requestId": "req-9d28",
  "idempotencyKey": "order-client-4f2a",
  "operation": "CREATE_ORDER",
  "payload": {
    "cartId": "cart-782",
    "shippingAddressId": "addr-31"
  }
}
~~~

Response once the transaction has committed:

~~~json
{
  "type": "RESULT",
  "requestId": "req-9d28",
  "idempotencyKey": "order-client-4f2a",
  "outcome": "COMMITTED",
  "result": {
    "orderId": "O42"
  }
}
~~~

Role of each field:

- **requestId** correlates request/reply at the protocol layer; it may remain the same across retries for traceability.
- **idempotencyKey** uniquely identifies the business operation. The key must be **reused** across retries of the same operation; a genuinely new operation must use a new key.
- **operation + payload** are canonicalized and hashed on the server. Same key with different content is an **IDEMPOTENCY_CONFLICT** error, never silently executed as a new operation.
- **tenantId/userId** must come from the authenticated identity on the connection or token, not trusted solely because the client included it in the payload.

An unpredictable UUID/ULID can be generated per operation. Never use IP address, `Channel.id()`, reconnect count, or retry-time timestamp as the key since they change across connections. Sequential counters fit only when scope, restart recovery, and wraparound handling are clearly defined.

The uniqueness scope is typically **(tenant_id, operation_type, idempotency_key)**. The same key under different tenants must be isolated. The server computes the payload hash itself from a canonical representation of **business-significant** fields, including operation and schema version where needed; avoid hashing raw JSON if field order or whitespace can vary. Never blindly trust a client-supplied hash.

## 4. Result Contracts and Uncertain States

Protocol design must distinguish terminal outcomes from inconclusive states:

| Outcome | Meaning | What Client Does |
| --- | --- | --- |
| COMMITTED | Effect committed; result may come from deduplication store | Finish operation, stop retrying |
| REJECTED | Definitive rejection before any effect (e.g., invalid input or key conflict) | Finish operation; fix request with a new operation/key if needed |
| RETRYABLE | Cannot provide a final conclusion yet; possibly transient failure | Retry with the same key using backoff, or query status |
| Timeout / Channel loss | Unknown whether server committed or not | Keep the same key; retry or reconcile |
| UNKNOWN (at client) | Retry budget exhausted without a reliable answer | Record trace, look up by key, escalate to reconciliation; never invent a new operation |

Never mark completion when **writeAndFlush** succeeds. Only a final business response, matched to the right key with clear semantics, allows removing the request from the pending list.

If a server error occurs after the transaction committed but before sending the response, the server may return a transient error or drop the connection. The client resends the old key; the server must read the committed result from the deduplication store.

## 5. Netty Client: Keeping Pending State Independent of `Channel`

A `Channel` is a specific connection instance and can be replaced on reconnect. The list of pending operations must live at the **application client session scope**, not be lost with the old Channel. For operations that must survive a **client process** crash, this list must also be persisted durably before the first send.

The Java example below assumes the pipeline already decodes frames into immutable **Command/Reply** objects, and codecs, TLS, authentication, and reconnects are configured separately:

~~~java
import io.netty.channel.Channel;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

enum Outcome { COMMITTED, REJECTED, RETRYABLE }

record Command(String key, String operation, String payloadJson) {}

record Reply(String key, Outcome outcome, String resultJson) {
    boolean isTerminal() {
        return outcome == Outcome.COMMITTED || outcome == Outcome.REJECTED;
    }
}

final class PendingCommands {
    private record Pending(Command command, CompletableFuture<Reply> future) {}

    // Shared across all Channels created by reconnect attempts.
    private final ConcurrentMap<String, Pending> pending = new ConcurrentHashMap<>();

    CompletableFuture<Reply> register(Command command) {
        Pending candidate = new Pending(command, new CompletableFuture<>());
        Pending previous = pending.putIfAbsent(command.key(), candidate);

        if (previous == null) {
            return candidate.future();
        }
        if (!previous.command().equals(command)) {
            throw new IllegalArgumentException("Same key with different command");
        }
        return previous.future();
    }

    void sendIfReady(Channel channel, Command command) {
        channel.eventLoop().execute(() -> {
            if (channel.isActive() && pending.containsKey(command.key())) {
                channel.writeAndFlush(command);
            }
        });
    }

    // Called once a new connection is ready for the application protocol.
    void resendOnReadyChannel(Channel channel) {
        channel.eventLoop().execute(() -> {
            if (!channel.isActive()) return;
            for (Pending p : pending.values()) {
                channel.write(p.command());
            }
            channel.flush();
        });
    }

    void onReply(Reply reply) {
        if (!reply.isTerminal()) return;

        Pending p = pending.get(reply.key());
        if (p != null && pending.remove(reply.key(), p)) {
            p.future().complete(reply);
        }
    }
}
~~~

Connecting into the lifecycle:

1. When the user initiates a new operation, generate the key **once**, call **register**, then **sendIfReady** if a ready Channel exists.
2. When the Channel closes, **keep pending entries**; the reconnect manager creates a new Channel with backoff and jitter.
3. Call **resendOnReadyChannel** only after TCP connect, TLS handshake, and application-layer authentication (if any) all complete.
4. The handler receiving **Reply** calls **onReply**; the key is removed from pending only upon a terminal outcome. Duplicate or late replies are safely ignored.

This example keeps pending state in RAM and does not implement timeouts, capacity limits, durable journals, retry budgets, or terminal failure policies. In a real product, those must be added. **Command must be immutable data**; the codec should allocate a fresh frame/`ByteBuf` for each send. Never reuse a `ByteBuf` already released by Netty or whose ownership was transferred.

There is a valid race: an ACK completes right as a resend task is queued on the EventLoop. A duplicate command can still leave the client. The **server-side** deduplication store is the mandatory safety anchor; you cannot rely on the client registry to eliminate every duplicate.

## 6. Server: Recording the Key and Effect in the Same Transaction

The durable deduplication store must be shared across all instances handling the same key space. A **ConcurrentHashMap** inside one handler/instance only deduplicates locally; after a restart or when a load balancer routes a retry to another node, that record is gone.

An illustrative PostgreSQL table:

~~~sql
CREATE TABLE processed_commands (
    tenant_id      TEXT NOT NULL,
    operation      TEXT NOT NULL,
    idem_key       TEXT NOT NULL,
    request_hash   TEXT NOT NULL,
    state          TEXT NOT NULL,
    result_json    JSONB,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation, idem_key)
);
~~~

Repository execution flow (pseudocode, not directly runnable SQL):

~~~text
BEGIN TRANSACTION
  INSERT processed_commands(tenant, operation, key, hash, state='PROCESSING')
  ON CONFLICT DO NOTHING

  IF insert succeeded:
      perform business mutations (e.g., INSERT orders)
      write event to transactional outbox if needed
      UPDATE processed_commands
        SET state='COMMITTED', result_json=<final result>
      COMMIT
      RETURN COMMITTED and stored result

  ELSE (key already exists):
      SELECT request_hash, state, result_json by tenant + operation + key
      IF hash differs:
          COMMIT / end read
          RETURN REJECTED: IDEMPOTENCY_CONFLICT
      IF state='COMMITTED':
          COMMIT / end read
          RETURN COMMITTED with result_json
      IF no decisive result yet:
          COMMIT / end read
          RETURN RETRYABLE or wait per policy
END
~~~

Mandatory points:

- **Unique constraint** over the key scope guarantees only one transaction wins processing rights. Two concurrent requests from two Channels/instances must never both execute order creation.
- Recording the key, executing business logic, storing the result, and (if applicable) writing the outbox must **commit atomically**. If the server crashes mid-transaction, everything rolls back; a retry then executes cleanly.
- In the design above, `PROCESSING` exists only **inside an uncommitted transaction** and is never treated as proof of processing. If `PROCESSING` is deliberately committed up front, dedicated leases, takeovers, timeouts, and recovery workflows are required.
- Under PostgreSQL `READ COMMITTED` isolation, an **INSERT ... ON CONFLICT DO NOTHING** may block waiting for a concurrent transaction with the same key to finish before determining insert success vs. conflict. Other DBs/isolation levels require designing and verifying equivalent contention handling.
- Send **COMMITTED** only after the commit succeeds; never cache a speculative result before attempting the business write.
- When the same key is resent after commit, return the **exact stored result**, including order ID or status—never synthesize a new result.

If there are side effects in external systems (publishing to a broker, calling a payment gateway, sending emails), a DB transaction **does not** automatically span external systems. Use a transactional outbox to record publishing intent in the same transaction, then let a publisher retry; the consumer/target also needs an event ID or idempotency key to prevent duplicate effects. For payment gateways, pass the same idempotency key per provider contract and implement reconciliation when outcomes are uncertain.

## 7. Decoupling Network I/O and DB Work from the Netty EventLoop

Netty handlers only receive messages and coordinate tasks; DB queries using JDBC/blocking clients must run on a dedicated executor with bounded threads and queue. Never run **Future.get()**, **Thread.sleep()**, or blocking transactions inside **channelRead0**, as this stalls the EventLoop and increases latency for every Channel served by that EventLoop.

Example server handler with an asynchronous service interface:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.CompletionStage;

interface CommandService {
    // Implementation dispatches blocking DB work to another executor,
    // persisting deduplication and business effects in one transaction.
    CompletionStage<Reply> executeIdempotently(Command command);
}

final class CommandHandler extends SimpleChannelInboundHandler<Command> {
    private final CommandService service;

    CommandHandler(CommandService service) {
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, Command command) {
        service.executeIdempotently(command).whenComplete((reply, error) ->
            ctx.executor().execute(() -> {
                if (!ctx.channel().isActive()) return;

                if (error != null) {
                    // Do not assume transaction rolled back: retry with same key.
                    ctx.writeAndFlush(
                        new Reply(command.key(), Outcome.RETRYABLE, "TEMPORARY_ERROR")
                    );
                } else {
                    ctx.writeAndFlush(reply);
                }
            })
        );
    }
}
~~~

**CompletionStage** here must genuinely avoid blocking the EventLoop; merely changing the return type to a Future while still querying the DB directly solves nothing. Bound pending work, apply backpressure, rate limits, and appropriate overload responses when the executor/DB pool is full. When an old connection closes, failing to deliver the reply does not lose the committed record: the new connection resends the same key and reads the deduplication store.

**SimpleChannelInboundHandler** automatically releases reference-counted inbound messages after the callback. Therefore, before handing work to another executor, decode/copy needed data into immutable objects, or manage **retain/release** accurately; never keep a `ByteBuf` from the callback and use it after release. For response encoding, every retry must construct a fresh write buffer. TCP protocols still need frame decoders/encoders such as `LengthFieldBasedFrameDecoder` to delimit messages on the byte stream; TLS protects data in transit but does not replace deduplication keys.

## 8. Retry Policy, Key Retention Limits, and Reconciliation

A practical retry policy should include:

- **Conditions:** disconnect, response timeout, transient error, or uncertain outcome. For definitive validation errors, do not retry the same request endlessly.
- **Backoff with jitter:** e.g., waiting 0.5 s, 1 s, 2 s, 4 s capped at a configured maximum; prevents thousands of reconnecting clients from causing a retry storm.
- **Load limits:** max pending requests, command deadlines, write queue capacity, concurrent retry count, and socket writability (**Channel.isWritable()**). When unwritable, defer sending rather than growing buffers without bound.
- **Audit trail:** log key, operation type, attempt, confirmed status, and correlation ID; never log full tokens, sensitive info, or payment payloads.
- **Ending retries:** once budget is exhausted, transition **UNKNOWN** to a reconciliation queue or key-based lookup API. Never pick a new key, as that can create a duplicate transaction later.

The deduplication record's retention period (**retention/TTL**) must be **longer than the client's entire retry and reconciliation window**, including prolonged client offline periods. Once TTL expires and the record is deleted, an old request may be treated as new and re-executed. For money, orders, permissions, or high-consequence actions, design longer lifetimes and business keys, potentially retaining audit logs long-term. TTL is not an absolute safety guarantee if clients can send unexpectedly delayed retries.

Beyond idempotency keys, **business unique constraints** (e.g., one unique order per `checkoutId`) can act as a second layer of protection. Technical keys and business uniqueness address different failure modes; do not casually drop either when risk warrants both.

## 9. Failure Scenario Matrix

| Scenario | Transaction State | Safe Recovery |
| --- | --- | --- |
| Disconnect before server receives command | Not executed | Retry with same key; server executes for the first time |
| Server crashes before DB transaction commits | Rolled back | Retry with same key; executes completely |
| Commit succeeds yet ACK is lost | Effect already applied | Retry with same key; server returns stored result |
| Two copies with same key hit two instances concurrently | In contention | Unique constraint/transaction lets one instance process; the other reads the result |
| Same key with altered payload | Invalid per contract | Return IDEMPOTENCY_CONFLICT; do not update with new payload |
| Late reply arrives after retry was sent | Multiple replies possible | Client matches key and completes once, ignoring duplicate replies |
| Client restarts while pending lived only in RAM | Loses active reconciliation state | Persist durable journal before first send or expose operation query API |
| Retry after deduplication record was purged | Could re-execute | Extend retention or enforce long-lived business unique keys |
| DB commits yet external event publishing fails | DB committed, event not emitted | Transactional outbox + consumer dedup + publisher retries |

## 10. Testing with Netty and Transactional Components

With **EmbeddedChannel**, you can test handlers/correlation/`ByteBuf` release and resend logic without opening real sockets. Conceptual unit test example (using **PendingCommands** above, imports and assertion framework omitted):

~~~java
PendingCommands registry = new PendingCommands();
Command request = new Command(
    "order-client-4f2a", "CREATE_ORDER", "{\"cartId\":\"cart-782\"}"
);
registry.register(request);

EmbeddedChannel channel = new EmbeddedChannel();
registry.resendOnReadyChannel(channel);
channel.runPendingTasks();
Command firstSend = channel.readOutbound();

// Simulate missing ACK requiring resend on a ready connection.
registry.resendOnReadyChannel(channel);
channel.runPendingTasks();
Command secondSend = channel.readOutbound();

assertEquals(firstSend.key(), secondSend.key());
assertEquals(firstSend, secondSend);
channel.finishAndReleaseAll();
~~~

This test proves the client preserves the key and payload; it **does not prove** business-effect deduplication. For the deduplication store, add integration tests against the same transaction mechanism used in production:

1. Send two commands with identical key/payload over two concurrent connections: expect one order row, one deduplication record, and two results with the same `orderId`.
2. Let commit succeed then intentionally drop the response: client retries; `orderId` remains identical and the order creation counter does not increase.
3. Inject failure/crash before commit: transaction rolls back; retry completes exactly once.
4. Send the same key with a different payload: returns `IDEMPOTENCY_CONFLICT` with no business state change.
5. Retry via a different server instance: still returns the stored result via the shared store.
6. Close the Channel while the DB task is still running: no `ByteBuf` leak, no blocked EventLoop, no lost committed record.
7. Simulate TTL expiration and attempt query/retry: verify key retention and reconciliation policy.

Measure **duplicate-hit rate**, **idempotency-conflict rate**, **pending/UNKNOWN requests**, **retry attempts**, commit latency, and DB lock wait times. These metrics help catch retry storms, hung operations, or clients misusing keys.

## 11. Design Exercise

**Prompt:** A ticketing application uses Netty where each payment action decrements available seats. Clients frequently lose connectivity right after tapping Buy. Design the flow for **CONFIRM_BOOKING**, ensuring retries never reserve extra seats or double-charge.

Design requirements:

- Define a request/response with a stable key, payload hash, and terminal outcomes.
- Specify the key storage table, unique constraint, transaction recording booking plus result; specify handling for two concurrent retries.
- Clarify what runs on the EventLoop vs. what must move to an executor/DB.
- Describe how to handle lost ACKs after commit, client restarts, expired TTLs, and external payment gateway calls.
- Write at least three test cases proving safety across different failure points.

**Passing criteria:** Across all deliveries of the same logical operation within the guarantee window, the database records only one booking and retries return the identical result. Whenever commit status is undetermined, the system keeps the key and supports reconciliation; never issue a new operation just to bypass a timeout.

## Implementation Takeaways

Idempotency is not a built-in property of a **Netty Channel** or **TCP reconnect**. The client preserves the operation identifier and retries in a controlled manner; the server persists that identifier alongside business effects inside an atomic transaction; responses confirm success only after commit. When processing spans brokers, payment gateways, or external services, extend deduplication design across every boundary.
