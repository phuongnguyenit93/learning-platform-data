# Testing Network Loss, Session Resumption, and Idempotent Execution

In this project, you build a Java RSocket client and server, intentionally sever the TCP link, restore the connection while the RSocket session is still valid, and verify that a business command does not execute twice when the client misses the response.

The lab combines three distinct mechanisms with separate roles:

1. **RSocket Resume:** continues an active session and its running interactions after a temporary transport interruption.
2. **Application replay:** opens a new session and re-reads data from a durable cursor when the old session has expired or cannot resume.
3. **Idempotency/Deduplication:** detects previously processed commands or events so retries do not duplicate side effects.

RSocket Resume does not replace an inbox, database transactions, or business cursors. It recovers the frame stream of a retained session; the application must still handle cases where the client does not know whether a transaction committed, the server restarted, or the client re-sends a command on a new session.

## 1. Learning Outcomes

Upon completing the lab, you will be able to:

- Run an RSocket server over TCP and connect a client through a TCP proxy.
- Enable Resume on both client and server.
- Use Toxiproxy to disable and re-enable the network link without stopping either process.
- Observe a request-stream continuing after transport recovery.
- Simulate a scenario where the server commits a command but the response never reaches the client.
- Retry with the same command ID and receive the previously stored result.
- Prove that a command produces only one business effect.
- Distinguish successful Resume, rejected Resume, and cursor-based application replay.
- Test duplicate events, sequence gaps, and reuse of an idempotency key with a different payload.

**Verification Goal**

A command may be transmitted multiple times, yet within the same idempotency contract, its business effect is committed only once and retries receive the exact stored outcome.

## 2. Lab Architecture

The client connects to a TCP proxy. The proxy forwards traffic to the RSocket server. When the proxy is disabled, the socket closes while both client and server remain running. The Resume policy attempts to re-establish the transport and continue the session using the resume token and frame positions.

~~~mermaid
flowchart LR
    C[Java RSocket Client] <-->|TCP localhost:8666| P[Toxiproxy]
    P <-->|TCP host:7000| S[RSocket Server]
    S --> H[Command Handler]
    S --> E[Durable Event Log]
    H --> I[Command Inbox]
    H --> L[Business Ledger / Balance]
    C --> CI[Client Event Inbox]
    CI --> CU[Committed Cursor]
~~~

Components:

| Component | Responsibility |
|---|---|
| RSocket server | Handles request-response and request-stream with Resume enabled |
| RSocket client | Maintains RSocket session and subscriptions with Resume enabled |
| Toxiproxy | Interrupts/restores TCP traffic for repeatable network fault injection |
| Command inbox | Stores idempotency key, request hash, and committed response |
| Business ledger | Records business side effects with a unique key |
| Event log | Stores events by partition and sequence for replay |
| Client inbox/cursor | Records committed events and last contiguous processed position |

In the lab, both the server and database stay running while the proxy is disabled. This satisfies the condition for testing resumption of a living session. Restarting the server is a separate test because in-memory Resume state inside the process can be lost.

## 3. Setting Up the Java Project

Create two applications or two main classes:

- `rsocket-resume-server`: TCP server on port 7000.
- `rsocket-resume-client`: connects via proxy on port 8666.

Example Maven dependencies for RSocket Java:

~~~xml
<dependencies>
    <dependency>
        <groupId>io.rsocket</groupId>
        <artifactId>rsocket-core</artifactId>
        <version>1.1.5</version>
    </dependency>
    <dependency>
        <groupId>io.rsocket</groupId>
        <artifactId>rsocket-transport-netty</artifactId>
        <version>1.1.5</version>
    </dependency>
    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-core</artifactId>
    </dependency>
</dependencies>
~~~

If the project uses Spring Boot, let its dependency management align Reactor and Spring versions; keep `rsocket-core` and `rsocket-transport-netty` on matching versions. If using R2DBC/PostgreSQL for the inbox and event log, add `spring-boot-starter-data-r2dbc` and the corresponding R2DBC driver.

The examples below use raw RSocket Java so Resume configuration is explicit. In a Spring application, you can configure `RSocketServer`/`RSocketConnector` at the transport layer or via equivalent application beans/factories.

## 4. Configuring Resume on Both Ends

RSocket Resume is an optional feature. The client must request Resume during SETUP and the server must enable Resume support. Configuring only one side is insufficient.

With RSocket Java 1.1.x, Resume is configured with a session duration and retry policy:

~~~java
import io.rsocket.core.Resume;
import reactor.util.retry.Retry;

import java.time.Duration;

public final class ResumePolicies {

    private ResumePolicies() {}

    public static Resume create() {
        return new Resume()
            .sessionDuration(Duration.ofMinutes(2))
            .retry(Retry.fixedDelay(
                Long.MAX_VALUE,
                Duration.ofMillis(500)
            ));
    }
}
~~~

Meaning:

- `sessionDuration`: how long the server retains state needed for the client to resume after transport loss.
- `retry`: reconnection retry policy during resumption.
- Short retry intervals give fast lab feedback; production requires tuning backoff, retry limits, and session duration to network conditions, load, and SLOs.

Do not enable both `resume(...)` and `reconnect(...)` on the same connector. The two modes have different semantics, and RSocket Java treats them as mutually exclusive; Resume takes precedence if both are configured.

### Server Configuration

~~~java
import io.rsocket.SocketAcceptor;
import io.rsocket.Closeable;
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.TcpServerTransport;

public final class ResumeServer {

    public static void main(String[] args) {
        SocketAcceptor acceptor =
            SocketAcceptor.with(new CommandAndEventResponder());

        Closeable server = RSocketServer.create(acceptor)
            .resume(ResumePolicies.create())
            .bindNow(TcpServerTransport.create("0.0.0.0", 7000));

        Runtime.getRuntime().addShutdownHook(
            new Thread(server::dispose));
        server.onClose().block();
    }
}
~~~

`CommandAndEventResponder` is the lab handler implemented in the following sections. In Spring Boot, start the server in a lifecycle bean and retain the handle returned by `bind(...)` to dispose of the server on application context shutdown.

### Client Configuration

~~~java
import io.rsocket.RSocket;
import io.rsocket.core.RSocketConnector;
import io.rsocket.transport.netty.client.TcpClientTransport;

import java.time.Duration;

RSocket socket = RSocketConnector.create()
    .keepAlive(Duration.ofSeconds(1), Duration.ofSeconds(5))
    .resume(ResumePolicies.create())
    .connect(TcpClientTransport.create("localhost", 8666))
    .block(Duration.ofSeconds(10));
~~~

In the lab, short keepalives speed up transport-loss detection. `keepAlive(interval, maxLifeTime)` sets the `KEEPALIVE` cadence and maximum peer timeout. This detects dead peers; it is not the Resume session retention window. `sessionDuration` and `keepalive` serve separate purposes.

Keep the socket alive throughout the lab. Never call `socket.dispose()` to simulate a network outage; that intentionally closes the RSocket on the client side. Instead, we sever the transport via Toxiproxy so both processes preserve their session state.

## 5. Creating a TCP Fault Proxy with Toxiproxy

Toxiproxy is a TCP proxy with an HTTP API to toggle proxies and inject network toxics. It allows repeatable fault simulation without changing RSocket code.

Start Toxiproxy with Docker Desktop:

~~~powershell
docker run --rm -d --name toxiproxy -p 127.0.0.1:8474:8474 -p 127.0.0.1:8666:8666 ghcr.io/shopify/toxiproxy
~~~

Create the `rsocket` proxy listening on port 8666 and forwarding to the server on port 7000:

~~~powershell
curl.exe -X POST http://127.0.0.1:8474/proxies -H "Content-Type: application/json" --data-raw '{"name":"rsocket","listen":"0.0.0.0:8666","upstream":"host.docker.internal:7000","enabled":true}'
~~~

`host.docker.internal` lets the Docker Desktop container reach services running on the host machine. If the server runs in another container, use its service/container name on the Docker network instead.

Check the proxy:

~~~powershell
curl.exe http://127.0.0.1:8474/proxies/rsocket
~~~

Disable the link:

~~~powershell
curl.exe -X POST http://127.0.0.1:8474/proxies/rsocket -H "Content-Type: application/json" --data-raw '{"enabled":false}'
~~~

Re-enable the link:

~~~powershell
curl.exe -X POST http://127.0.0.1:8474/proxies/rsocket -H "Content-Type: application/json" --data-raw '{"enabled":true}'
~~~

Toxiproxy's admin API has no authentication by default. The lab binds the admin port to loopback `127.0.0.1`; never expose port 8474 to untrusted networks.

## 6. Creating a Sequenced Request-Stream

The server emits events ordered by partition and sequence. The event source should be a durable event log or replayable broker; `Flux.interval` suffices only for simple stream tests, not for application replay across process restarts.

Example models:

~~~java
public record Event(
    String eventId,
    String partitionKey,
    long sequence,
    String eventType,
    String body
) {}

public record WatchRequest(
    String partitionKey,
    long afterSequence
) {}
~~~

The repository provides an event stream starting after a sequence:

~~~java
public interface EventRepository {

    Flux<Event> watchAfter(
        String partitionKey,
        long afterSequence
    );
}
~~~

Responder handling request-stream:

~~~java
@Override
public Flux<Payload> requestStream(Payload payload) {
    WatchRequest request = decodeWatchRequest(
        payload.getDataUtf8()
    );

    return eventRepository.watchAfter(
            request.partitionKey(),
            request.afterSequence()
        )
        .map(event ->
            DefaultPayload.create(encodeEvent(event)));
}
~~~

In the lab, the client can use `RSocket.requestStream(...)`:

~~~java
Flux<Event> events = socket
    .requestStream(DefaultPayload.create(
        encodeWatchRequest(
            new WatchRequest("orders-01", lastCommittedSequence)
        )
    ))
    .map(payload -> decodeEvent(payload.getDataUtf8()));
~~~

When Resume succeeds, the client retains its existing subscription; RSocket Java recovers the interrupted stream via frame resumption. Do not create a new subscription immediately when the proxy goes down, or the test becomes a brand-new request rather than verifying stream resumption.

## 7. Testing Network Loss and Stream Resumption

Follow this sequence:

1. Start the database, RSocket server, and Toxiproxy.
2. Start the client, connecting through `localhost:8666`.
3. Open a request-stream for partition `orders-01`.
4. Wait for the client to receive several consecutive events, such as sequences 1 through 5.
5. Disable the proxy using the API from Section 5.
6. Keep the proxy disabled for roughly 8 seconds, exceeding the lab's keepalive detection window.
7. Re-enable the proxy while still within the two-minute session duration.
8. Inspect client/server logs and verify the stream continues receiving events.

~~~mermaid
sequenceDiagram
    participant C as RSocket Client
    participant P as Toxiproxy
    participant S as RSocket Server
    participant E as Event Log
    C->>P: TCP + SETUP (Resume enabled)
    P->>S: SETUP
    C->>P: REQUEST_STREAM afterSequence=0
    P->>S: REQUEST_STREAM
    S->>E: Read event sequence
    E-->>S: Events 1..5
    S-->>P: PAYLOAD 1..5
    P-->>C: PAYLOAD 1..5
    Note over P,S: Disable proxy, transport is interrupted
    C->>P: Resume retry
    Note over C,S: Server session state remains alive
    Note over P,S: Re-enable proxy
    C->>P: RESUME token + last received position
    P->>S: RESUME
    S-->>P: RESUME_OK
    P-->>C: RESUME_OK
    S-->>C: Resume interrupted stream
~~~

Expected results:

- The client detects that the transport is no longer responsive.
- The client attempts to reconnect according to the Resume retry policy.
- When the proxy re-enables, the client sends `RESUME` instead of starting a new `SETUP` session.
- The server accepts the session token and returns `RESUME_OK` if session/frame state is still available.
- The active request-stream continues.

Log diagnostic connection labels, `partitionKey`, `sequence`, resume attempt count, resume success/rejected status, and recovery duration. Never use RSocket Stream ID as a business cursor; Stream ID identifies an interaction only within a connection/session.

## 8. Distinguishing Resume, Reconnect, and Replay

These three mechanisms address three different situations:

| Mechanism | Precondition | Behavior | Required State |
|---|---|---|---|
| RSocket Resume | Server still retains session and contiguous frame store | Continues active session and running streams | Resume token, frame positions, and frame store |
| Reconnect | Establishes a new RSocket connection | Starts new `SETUP` session; old interactions do not auto-resume | Client decides which requests to reissue |
| Application replay | Old session cannot resume or application needs data recovery | Subscribes/re-reads events after committed cursor | Durable event log, event ID, sequence, and cursor |

RSocket Resume is a protocol mechanism. It does not turn an in-memory `Flux` into a durable event log. If the server process restarts and its frame/session store resides only in RAM, the old session may no longer exist to resume.

In that case, the client must create a new connection, send a fresh `SETUP`, and re-read events from a business cursor. Never combine `reconnect()` with `resume()` on one connector as a substitute for application-layer replay decisions.

## 9. Creating Commands with Idempotency Keys

A command must carry a stable ID generated by the client before the first send attempt. Every retry of the same business intent must reuse that exact ID.

~~~java
public record CreditCommand(
    UUID commandId,
    UUID accountId,
    long amount,
    String currency
) {}

public record CreditResult(
    UUID commandId,
    long newBalance,
    boolean duplicate
) {}
~~~

Example client creating a command once:

~~~java
CreditCommand command = new CreditCommand(
    UUID.randomUUID(),
    accountId,
    5000,
    "VND"
);

String encodedCommand = encodeCommand(command);
~~~

Retain the `commandId` and command payload until a deterministic outcome is obtained. Never generate a fresh UUID on each retry; doing so causes the server to treat retries as separate commands.

Request-response is appropriate for commands needing a result. Fire-and-forget returns no response payload, so the client cannot rely on send completion to know whether the business transaction committed.

## 10. Creating a Command Inbox in the Database

Use database unique constraints to protect against concurrent retries from multiple requests or client instances.

~~~sql
CREATE TABLE command_inbox (
    command_id UUID PRIMARY KEY,
    request_hash CHAR(64) NOT NULL,
    state VARCHAR(16) NOT NULL,
    response_json JSONB,
    committed_at TIMESTAMPTZ
);

CREATE TABLE account_balance (
    account_id UUID PRIMARY KEY,
    balance BIGINT NOT NULL
);

CREATE TABLE account_ledger (
    command_id UUID PRIMARY KEY
        REFERENCES command_inbox(command_id),
    account_id UUID NOT NULL,
    amount BIGINT NOT NULL,
    currency VARCHAR(8) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Meaning:

- `command_id` is the idempotency key; the primary key prevents creating two inbox rows for the same command.
- `request_hash` binds the ID to the specific command contents.
- `response_json` caches the outcome to return on retries.
- `account_ledger.command_id` acts as a second unique key for the business effect.
- `state` is committed only as `COMPLETED`; `PROCESSING` rows must finish within the same transaction before commit.

Compute the hash over a canonical representation of the command covering all significant business fields. Do not hash raw JSON bytes if the serializer may reorder properties without changing logical data.

### Writing Inbox and Business Effect in One Transaction

Transaction sequence:

1. Attempt to insert `command_id` and `request_hash`.
2. If insert succeeds, execute the business effect.
3. Insert the ledger entry and compute the new balance/result.
4. Save `response_json` and update inbox state to `COMPLETED`.
5. Commit the transaction.
6. Emit the response from the handler only after the transaction commits.

SQL insert example:

~~~sql
INSERT INTO command_inbox (
    command_id,
    request_hash,
    state
)
VALUES (
    :commandId,
    :requestHash,
    'PROCESSING'
)
ON CONFLICT (command_id) DO NOTHING
RETURNING command_id;
~~~

If the statement returns a row, this request owns the new execution. If no row returns, read the existing inbox entry:

~~~sql
SELECT command_id, request_hash, state, response_json
FROM command_inbox
WHERE command_id = :commandId
FOR UPDATE;
~~~

- If the hash matches and state is `COMPLETED`, return the stored response.
- If the hash differs, return an idempotency conflict error because the same ID was reused with different contents.
- Do not re-execute the business effect when a completed result already exists.

In PostgreSQL, the insert may wait for an in-flight transaction holding the same unique key to commit or roll back. Once the first transaction commits, the second reads the completed row. Keep inbox, ledger, balance updates, and response storage inside the same transaction to avoid leaving partially committed `PROCESSING` rows.

### Illustrative Reactive Service

Repository methods below represent R2DBC operations. `TransactionalOperator` wraps the entire flow so inbox and business updates commit or roll back atomically.

~~~java
public Mono<CommandOutcome> executeOnce(CreditCommand command) {
    String requestHash = hashCanonical(command);

    return transactionalOperator.transactional(
        inbox.insertIfAbsent(command.commandId(), requestHash)
            .flatMap(inserted -> {
                if (!inserted) {
                    return inbox.findForUpdate(command.commandId())
                        .flatMap(existing -> {
                            if (!existing.requestHash()
                                    .equals(requestHash)) {
                                return Mono.error(
                                    new IdempotencyConflictException(
                                        command.commandId()));
                            }

                            if (!"COMPLETED".equals(existing.state())) {
                                return Mono.error(
                                    new IllegalStateException(
                                        "Inbox row is not complete"));
                            }

                            return Mono.just(
                                new CommandOutcome(
                                    existing.result(),
                                    false));
                        });
                }

                return ledger.insert(command)
                    .then(balance.credit(
                        command.accountId(),
                        command.amount()))
                    .flatMap(newBalance -> {
                        CreditResult result = new CreditResult(
                            command.commandId(),
                            newBalance,
                            false);

                        return inbox.complete(
                                command.commandId(),
                                result)
                            .thenReturn(
                                new CommandOutcome(result, true));
                    });
            })
    );
}
~~~

This serves as a skeleton for your project's repositories. Ensure `insertIfAbsent`, `findForUpdate`, `ledger`, `balance`, and `complete` participate in the same connection/transaction managed by `TransactionalOperator`.

## 11. Simulating Server Commit Followed by Lost Response

This is the core scenario to verify idempotency:

- Client sends command `C1`.
- Server writes the inbox, writes the ledger, updates the balance, and commits.
- Server intentionally delays the response to create a failure window.
- Client times out or the proxy disconnects before receiving the response.
- Client re-sends the exact command `C1` with the same `commandId`.
- Server detects the completed inbox entry and returns the stored response.

In the handler, delay the response after the service finishes its transaction:

~~~java
@Override
public Mono<Payload> requestResponse(Payload payload) {
    CreditCommand command =
        decodeCommand(payload.getDataUtf8());

    return commandService.executeOnce(command)
        .delayUntil(outcome ->
            outcome.newlyCommitted()
                ? Mono.delay(Duration.ofSeconds(2))
                : Mono.empty()
        )
        .map(outcome ->
            DefaultPayload.create(
                encodeResult(outcome.result())));
}
~~~

`executeOnce` completes the transaction before `delayUntil` begins waiting. If the client times out during this two-second window, the command has already committed even though the response never reached the client. On retry, `newlyCommitted=false`, so the simulated delay is skipped.

This is lab fault injection. Remove the delay in real workloads.

### Retrying with the Same Command ID

~~~java
Mono<CreditResult> sendCredit(
        RSocket socket,
        CreditCommand command) {

    Payload request = DefaultPayload.create(
        encodeCommand(command));

    return socket.requestResponse(request)
        .map(response ->
            decodeCreditResult(response.getDataUtf8()));
}
~~~

First attempt with a short timeout:

~~~java
Mono<CreditResult> firstAttempt =
    sendCredit(socket, command)
        .timeout(Duration.ofMillis(500));
~~~

On `TimeoutException`, wait for the network link to recover if using Toxiproxy, then invoke `sendCredit(socket, command)` again with the original `command` object. Example retry with delay waiting for the proxy to reopen:

~~~java
Mono<CreditResult> retried = firstAttempt.onErrorResume(
    TimeoutException.class,
    error -> Mono.delay(Duration.ofSeconds(3))
        .then(sendCredit(socket, command))
);
~~~

This assumes the existing socket can still resume. If the server rejects Resume or the session expired, open a fresh RSocket connection first and then resend the same command ID and payload. Never generate a new command ID for retries.

Expected outcomes:

- The first attempt may time out on the client.
- The server still committed the ledger and balance update.
- The second attempt reads the completed inbox row.
- The second response returns the same command ID and stored outcome.
- The ledger contains only a single row for that command ID.

Do not retry all errors indefinitely. Retry only transient or indeterminate errors per policy; validation, authorization, or idempotency conflict errors should propagate directly to the caller.

## 12. Preventing Idempotency Key Reuse with Different Payloads

A buggy client might reuse the same `commandId` while changing the amount or account. Never blindly return the old response.

Add a test:

1. Send `commandId = X`, amount `5000`.
2. Resend `commandId = X`, amount `9000`.
3. Server computes a different request hash.
4. Server returns `IdempotencyConflictException`.
5. Balance and ledger remain unchanged.

This is a client contract violation, not a legitimate duplicate. Record a `commands.idempotency_conflict` metric and log a hashed/tokenized command ID according to data protection policies.

## 13. Storing Cursors and Deduplicating Event Streams

Resume keeps active interactions running, but when a new session must be opened, the client needs to know which events were durably processed. Store cursors per consumer and partition.

~~~sql
CREATE TABLE event_inbox (
    event_id UUID PRIMARY KEY,
    partition_key VARCHAR(120) NOT NULL,
    sequence_no BIGINT NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (partition_key, sequence_no)
);

CREATE TABLE consumer_cursor (
    consumer_name VARCHAR(120) NOT NULL,
    partition_key VARCHAR(120) NOT NULL,
    last_committed_sequence BIGINT NOT NULL,
    PRIMARY KEY (consumer_name, partition_key)
);
~~~

When processing an event:

1. Open a transaction.
2. Insert `event_id`, partition, sequence, and payload hash.
3. If the event already exists with the same hash, treat it as a duplicate and skip side effects.
4. If the same ID or sequence exists with a different hash, record a conflict.
5. Verify that the next sequence equals `last_committed_sequence + 1`.
6. Execute the business effect.
7. Update the cursor.
8. Commit inbox, business effect, and cursor in the same transaction.

If sequence 12 arrives while the cursor is at 10, do not advance the cursor to 12 immediately. Detect the gap at 11, buffer, or request replay of the missing event by policy. The cursor always represents the last contiguous committed sequence, not the highest sequence seen.

### Why Store Last Committed Instead of Last Received?

Suppose the client receives event sequence 25, then crashes before committing to the database. If the cursor had been incremented to 25 upon receipt, reconnecting would start from 26 and permanently skip the unprocessed event.

The cursor must advance only after the event and its business side effect commit in the same transaction. During replay, uncommitted events are redelivered; the inbox filters out duplicates for events that already committed.

## 14. Combining Resume with Application Replay

Recovery flow should have two branches:

~~~mermaid
flowchart TD
    A[Transport lost] --> B[Try RSocket RESUME]
    B --> C{RESUME_OK?}
    C -->|Yes| D[Continue existing streams]
    C -->|No / session expired| E[Open new SETUP session]
    E --> F[Load last committed cursor]
    F --> G[Subscribe after cursor]
    G --> H[Inbox dedup + sequence check]
    H --> I[Commit event and cursor]
    I --> G
~~~

When Resume succeeds, the existing stream continues. Never open a second stream from the cursor alongside a resumed stream, or the client may process the same events across two subscriptions.

When Resume is rejected, the session expires, or the server loses state:

1. Open a new connection with a fresh `SETUP`.
2. Read `last_committed_sequence` from the consumer database.
3. Send `request-stream` with `afterSequence` set to the committed cursor.
4. Receive uncommitted events again.
5. Let the inbox handle duplicates and sequence gaps.
6. Continue advancing the cursor after each successful transaction.

Example opening a new RSocket session when the old one cannot resume:

~~~java
long cursor = cursorRepository
    .lastCommittedSequence("orders-client", "orders-01")
    .block();

RSocket newSocket = RSocketConnector.create()
    .resume(ResumePolicies.create())
    .connect(TcpClientTransport.create("localhost", 8666))
    .block(Duration.ofSeconds(10));

Flux<Payload> replay = newSocket.requestStream(
    DefaultPayload.create(
        encodeWatchRequest(new WatchRequest("orders-01", cursor))));
~~~

The new connector starts with `SETUP` and establishes a fresh session with Resume enabled for future interruptions. The application must explicitly re-open the stream from the committed cursor; a new session cannot restore interaction state from an expired session.

RSocket Resume may store frame state in process memory. Resuming across server restarts requires implementing a compatible persistent frame store/session manager and session recovery logic; that is an advanced topic. This lab uses an in-memory session and tests application replay when the session is gone.

## 15. Running Fault Tests with Toxiproxy

### Test A — Resuming an Active Stream

1. Start the server and client.
2. Open the `orders-01` stream.
3. Wait to receive sequences 1 through 5.
4. Call the API to disable the proxy.
5. Wait for the client to log transport interruption.
6. Re-enable the proxy after about 8 seconds, still within the two-minute session duration.
7. Verify the existing stream continues without creating a new subscription.

### Test B — Response Lost After Commit

1. Construct a command with a `commandId`.
2. Send the command to the server.
3. Verify the server logs `COMMITTED` for that command ID.
4. During the two-second delay before the response, disable the proxy.
5. Client times out waiting for the response.
6. Re-enable the proxy.
7. Resend the exact same command ID and payload.
8. Verify the server returns the stored inbox result.

Verification queries:

~~~sql
SELECT command_id, COUNT(*)
FROM account_ledger
GROUP BY command_id
HAVING COUNT(*) > 1;
~~~

Expected result: zero rows. Inspect the specific command:

~~~sql
SELECT
    i.command_id,
    i.state,
    i.response_json,
    COUNT(l.command_id) AS ledger_rows
FROM command_inbox i
LEFT JOIN account_ledger l
    ON l.command_id = i.command_id
WHERE i.command_id = :commandId
GROUP BY i.command_id, i.state, i.response_json;
~~~

Expected result: `state = COMPLETED`, `response_json` populated, and `ledger_rows = 1`.

### Test C — Expired Resume or Server Restart

1. Disable the proxy longer than `sessionDuration`, or stop and restart the server.
2. Client attempts Resume, but the server no longer has matching session state.
3. Application creates a new connection.
4. Client loads its committed cursor.
5. Client re-opens the stream from that cursor.
6. Verify already-committed events do not trigger a second business effect.

## 16. Observable Outcome Matrix

| Scenario | Resume | Application Replay | Dedup |
|---|---|---|---|
| Brief transport loss, server alive | Succeeds | No new stream needed | Protects command retries if any |
| Transport lost longer than session duration | May be rejected | Starts from committed cursor | Filters duplicate events/commands |
| Server restarts, RAM store lost | Usually cannot restore old session | Required to resume data flow | Prevents duplicate side effects |
| Client times out after business commit | Connection may stay up or resume | Not always needed | Retrying same command ID returns stored result |
| Client sends same ID with different payload | N/A | N/A | Rejects conflict |
| Missing event sequence | Resume does not recreate lost business events | Replays missing sequence | Inbox preserves uniqueness |

## 17. Observability and Logging During Tests

Emit structured logs with fields suitable for correlation:

~~~json
{
  "event": "rsocket.resume.attempt",
  "session_label": "orders-client",
  "transport": "tcp",
  "result": "resume_ok",
  "resume_attempt": 2,
  "elapsed_ms": 1840
}
~~~

For commands:

~~~json
{
  "event": "command.completed",
  "command_id": "f7c9f40e-5e9a-4d52-8b2f-45b5c22f6e90",
  "request_hash_prefix": "a18f7d2c",
  "outcome": "duplicate_response",
  "ledger_effects": 1
}
~~~

Recommended metrics:

- `rsocket.resume.attempts`
- `rsocket.resume.success`
- `rsocket.resume.rejected`
- `rsocket.resume.duration`
- `rsocket.connection.interruptions`
- `commands.completed`
- `commands.duplicate`
- `commands.idempotency_conflict`
- `events.duplicate`
- `events.sequence_gap`
- `events.replay.count`
- `consumer.last_committed_sequence`

Do not use `command_id`, `event_id`, `user_id`, or `stream_id` as metric tags because cardinality can grow without bound. Specific IDs belong in controlled logs/traces.

## 18. Mistakes to Avoid

| Mistake | Consequence | Fix |
|---|---|---|
| Enabling Resume only on the client | Server rejects or cannot resume session | Enable on both sides |
| Killing the server to simulate network loss | Wipes in-memory session state too | Disable proxy while keeping server alive |
| Treating Resume as business exactly-once | Application retries can still duplicate side effects | Use inbox/idempotency keys |
| Generating a new UUID on every retry | Server treats retries as new commands | Generate ID once before first attempt |
| ACKing before database commit | Client believes command succeeded before data is durable | Respond only after transaction commits |
| Check-then-insert without unique constraint | Race condition under concurrent requests | Use primary key/unique constraint |
| Reusing same ID for different payloads | Incorrectly returns stale response | Compare canonical request hashes |
| Saving cursor immediately upon receipt | Loses uncommitted events on crash | Update cursor inside the transaction |
| Opening a new subscription after Resume succeeds | Two streams may process the same events | Continue using existing subscription |
| Skipping replay after Resume expires | Misses unreceived data | Open new session from durable cursor |
| Using RAM frame store when restart survival is needed | No state left to resume session | Use persistent store or application replay |

## 19. Extension Exercises

Once the baseline lab runs reliably, try these extensions:

1. **Bidirectional network degradation:** inject latency toxics on both upstream and downstream and observe keepalive detection.
2. **Dropped response:** sever only downstream so the server receives and commits the request while the client misses the response.
3. **Dropped request:** sever only upstream to verify whether the command ever reached the server.
4. **Concurrent duplicates:** send the same command ID from two clients in parallel; verify only one transaction creates a ledger effect.
5. **Payload conflict:** reuse the same command ID with a different amount; verify conflict rejection.
6. **Sequence gap:** omit one event in a test fixture, emit the next sequence, and verify the consumer does not advance its cursor past the gap.
7. **Session expiry:** keep the proxy disabled past `sessionDuration`, then test application replay.
8. **Server restart:** restart the server and verify the client uses its durable cursor to open a new stream.
9. **Outbox:** replace an external service side effect with a transactional outbox; worker emits events with stable event IDs and downstream deduplicates too.
10. **Bounded frame storage:** generate high traffic while transport is interrupted to evaluate frame store capacity, memory usage, and when Resume becomes unviable.

## 20. Completion Criteria

- [ ] Both client and server enable RSocket Resume.
- [ ] Client connects through Toxiproxy to the TCP server.
- [ ] Request-stream continues after a brief network interruption.
- [ ] Logs distinguish resume attempts, successes, and rejections.
- [ ] Commands carry a stable idempotency key.
- [ ] Inbox enforces a unique key and canonical request hash.
- [ ] Inbox, business effect, and response commit in the same transaction.
- [ ] Retries after timeout return the previously stored result.
- [ ] One command creates at most one ledger effect.
- [ ] Reusing a command ID with a different payload is rejected.
- [ ] Event inbox and cursor commit alongside business effects.
- [ ] Failed Resume triggers a new session and replays from the committed cursor.
- [ ] RSocket Stream ID is never used as a business cursor.
- [ ] Server restart and session expiry tests lose zero committed events.

## 21. Summary

This lab demonstrates three recovery layers working together. RSocket Resume continues sessions and streams across brief transport interruptions while session state remains intact. Application replay recovers data from an event log when a new session is needed. Inbox tables and idempotency keys protect business effects when requests are retried or responses are lost after commit.

The overarching takeaway is that **transport resumption does not guarantee business exactly-once processing**. Use Resume to maintain seamless stream continuity, durable cursors for data replay, and transactions with unique keys to make retries safe.

References:
- [RSocket Java — RSocketServer Javadoc 1.1.5](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java — RSocketConnector Javadoc 1.1.5](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocket Protocol — Resume Operation](https://github.com/rsocket/rsocket/blob/master/Protocol.md)
- [RSocket Java — Resume configuration example](https://github.com/rsocket/rsocket-java/issues/1009)
- [Spring Framework — RSocket Reference](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Shopify Toxiproxy — README and HTTP API](https://github.com/Shopify/toxiproxy)
