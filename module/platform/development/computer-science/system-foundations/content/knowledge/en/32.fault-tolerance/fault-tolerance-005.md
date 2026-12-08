# At-Most-Once, At-Least-Once, and the Scope of Exactly-Once Guarantees

In a distributed system, a request may be sent over the network while the response is lost; a message may have been processed while its ACK never reaches the broker; a worker may finish updating a database and then crash before recording progress. When the system retries, the same piece of work may appear multiple times. When the system does not retry, work may vanish without the sender knowing.

Three semantics commonly describe how systems handle this: **at-most-once**, **at-least-once**, and **exactly-once**:

- **At-most-once:** a unit of work is delivered or takes effect no more than once; it may happen zero times.
- **At-least-once:** the system keeps retrying until acknowledgment is received per rules; work may be delivered or processed multiple times.
- **Exactly-once:** a logical unit of work produces exactly one observable effect within a defined guarantee scope, even though the underlying message or operation may be resent.

This lesson belongs to the **Fault Tolerance** chapter in the computer science system foundations track. Learners will distinguish message delivery, handler execution, and business effect; analyze failure windows around ACK, commit, and retry; design idempotency keys and deduplication; understand transactional inbox/outbox; and determine the boundaries within which a system can genuinely guarantee exactly-once.

## 1. Why do delivery semantics matter?

A call over a network is not like a function call inside the same process. When a client sends a request to a server, many outcomes are possible:

1. The request never leaves the client due to a local error.
2. The request leaves the client but is lost in transit.
3. The server receives the request but stops before processing it.
4. The server finishes processing, but the response is lost.
5. The client receives the response but stops before persisting the result.

In case 4, the client does not know whether the server executed the operation. If the client resends, the server may execute it a second time. If the client does not resend, the operation may have succeeded without the client receiving the result.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Send request
    S->>S: Execute business logic
    S--xC: Response lost
    Note over C: Client does not know if business logic completed
    C->>S: Retry request
    S->>S: May execute again
    S-->>C: Response
~~~

Delivery semantics define what the system prioritizes when it cannot be sure whether an operation executed: avoiding duplication, avoiding loss, or producing a single logical effect within a specific scope.

## 2. Distinguishing delivery, processing, and effect

The term *exactly-once* is often used loosely, yet at least three layers must be separated:

- **Delivery:** how many times is the message transferred to the consumer or endpoint?
- **Processing:** how many times does the handler or consumer execute its logic?
- **Effect:** how many times does the observable business change occur?

Consider a message instructing to add 100 points to an account:

- The broker may deliver the same message twice.
- The consumer may run the handler twice.
- If the consumer recognizes the processed message ID and skips the duplicate, the account only receives +100 points once.

Thus, delivery may be at-least-once, processing may happen multiple times, yet the effect is guaranteed once within the designed data transaction scope.

| Layer | Question to answer | Observable example |
|---|---|---|
| Delivery | How many times does the endpoint/consumer receive the message? | Broker redelivery after consumer loses connection |
| Processing | How many times does the handler run? | Processing-start logs show two entries for the same message ID |
| Effect | How many times does the business state change? | Account balance changes only once |

When reading product documentation or designing systems, always ask which layer, which data, and within which transaction boundary exactly-once is being claimed.

## 3. At-most-once: never process more than once

**At-most-once** guarantees that a message or logical operation is not processed more than once within the defined scope. In exchange, the system accepts the possibility that work is never processed at all.

A common implementation records message consumption or confirms read position before executing business logic:

1. Consumer fetches the message.
2. Consumer commits offset or sends ACK.
3. Consumer processes the message.
4. If the process stops after step 2 but before completing step 3, the message may never be redelivered.

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    B->>C: Message M
    C->>B: ACK / commit before processing
    B-->>C: Recorded
    Note over C: Consumer crashes before processing M
    Note over B: M is not redelivered per committed offset
~~~

Advantages:

- Avoids duplicate execution caused by delivery-layer retries.
- Can reduce deduplication and duplicate-handling overhead.
- Suitable for droppable data or operations where duplication is harmful and losing some events is acceptable.

Limitations:

- Messages can be lost from the pipeline if the consumer crashes after ACK/commit but before applying the effect.
- Unsuitable when business rules require every order, payment, or event to be processed.
- One cannot infer data was processed just because the broker received an ACK.

At-most-once does not mean the system always succeeds once. It only caps the maximum count; the actual count can be 0 or 1.

This cap must tie to a specific unit of identity, such as a broker record or a request ID. If a producer emits the same business intent as two messages with different IDs, per-record at-most-once can still process each record once and produce two effects. Recognizing two records as the same intent requires business keys or application-level deduplication.

## 4. At-least-once: keep retrying until confirmed

**At-least-once** prioritizes avoiding message loss. The sender or broker retains unacknowledged messages and retries delivery upon timeout, disconnect, or incomplete consumer ACK.

A typical sequence:

1. Broker delivers message M to consumer.
2. Consumer executes business logic.
3. Consumer sends ACK after processing.
4. If consumer crashes before ACK, broker redelivers M.

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    B->>C: Message M
    C->>C: Process M and commit effect
    Note over C: Crash before ACK
    B->>C: Redeliver message M
    C->>C: May process M again
    C->>B: ACK M
~~~

Advantages:

- Reduces risk of losing work when consumers or networks fail.
- Pairs naturally with retries, durable queues, and post-processing acknowledgments.
- Suitable for tasks that must complete, provided the system handles duplicate messages.

Limitations:

- A message may be delivered multiple times.
- Handlers can re-run after applying an effect when an ACK is lost.
- If the operation is not idempotent, retries can produce duplicate business effects.

At-least-once means work is delivered or processed one or more times depending on operating conditions and retries. It does not mean every request succeeds regardless of permanent errors, message expiration, retry limits, or dead-lettering.

## 5. Exactly-once: one logical effect within a defined scope

**Exactly-once** is typically understood as each logical unit of work producing exactly one observable effect, even if the message is redelivered or the handler runs again. To achieve this, the system must detect resends and ensure the processed-marker and business effect commit consistently.

A simple model:

1. Message has a stable ID.
2. Consumer checks whether the ID has already been processed.
3. If not, consumer records the ID and applies the effect in the same transaction.
4. If already processed, consumer skips the duplicate effect and returns ACK.

~~~mermaid
flowchart TD
    MSG["Receive message with stable ID"] --> CHECK{"ID already committed?"}
    CHECK -->|"Yes"| SKIP["Skip duplicate effect"]
    CHECK -->|"No"| TX["Begin transaction"]
    TX --> RECORD["Write ID to dedup table"]
    RECORD --> EFFECT["Update business data"]
    EFFECT --> COMMIT["Commit both together"]
    COMMIT --> ACK["ACK message"]
    SKIP --> ACK
~~~

The decisive point is that **recording the processed marker and applying the business effect must sit inside the same atomic boundary**. If the marker is written first and a crash occurs before the effect, the work is skipped. If the effect is applied first and a crash occurs before the marker, a retry can repeat the effect.

Exactly-once does not necessarily mean a message crosses the network only once. A system can deliver a message multiple times yet produce a single effect via idempotency and transactions.

## 6. Failure window between processing and ACK

Suppose a consumer performs two separate operations: updating a database and ACKing a broker. There is no shared transaction spanning both systems, so there is always a window between them where a crash leaves the state ambiguous.

| Operation order | Crash point | Possible outcome |
|---|---|---|
| ACK first, then update DB | After ACK, before DB commit | Message is not redelivered, yet the effect is lost |
| DB commit first, then ACK | After DB commit, before ACK | Broker redelivers; effect may be duplicated |
| Both DB commit and ACK complete | After both | Normally completes as desired |

The failure window cannot be eliminated merely by reversing the order of the two operations. ACKing first favors at-most-once and risks loss; committing first favors at-least-once and risks duplication. An additional mechanism such as atomic deduplication, transactional messaging, or a clearly scoped coordination protocol is required.

## 7. Idempotency: repeating without duplicating effects

An **idempotent** operation has the same state effect whether executed once or multiple times with the same logical input:

\[
f(f(x))=f(x).
\]

For example, setting an order status to SHIPPED is idempotent if repeating the command creates no further effect. Conversely, adding 100 points on each run is not idempotent:

\[
balance \leftarrow balance+100.
\]

Running this twice increases the balance by 200.

Operations can be designed to be idempotent by:

- Using stable operation IDs and storing executed results.
- Using unique constraints to prevent recording the same ID twice.
- Using desired-state assignment instead of repeated increments where appropriate.
- Using versions or compare-and-set to avoid repeated updates on the same version.
- Placing duplicate checking and business mutation inside the same transaction.

Idempotency is not the same as deduplication. Idempotency is a property of an operation or API; deduplication is a technique for detecting and filtering out repeated occurrences. Deduplication often helps achieve idempotent effects for a message stream.

## 8. Idempotency keys for APIs

For APIs that create transactions, clients can send a unique **idempotency key** for a single business intent. When retrying after a timeout, the client reuses that key rather than generating a new one.

Example:

~~~http
POST /payments HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: order-8472-payment-v1

{"order_id":"8472","amount":250000,"currency":"VND"}
~~~

The server stores the key along with processing state and result. If a request with the same key is resent:

- If the operation completed, the server returns the stored result.
- If the operation is in progress, the server may return an in-progress status or instruct the client to try again later.
- If a request has the same key but a different payload, the server should reject or signal a conflict instead of reusing an out-of-context result.

The key must represent a stable business intent. Clients must not generate a new key for each retry; doing so causes the server to treat each submission as a new operation.

### Key design considerations

- Keys must be sufficiently unique within the appropriate tenant, user, or API scope.
- Store a request hash or fingerprint to detect key reuse with different payloads.
- Set key retention long enough for retry windows, delayed processing, and replay possibilities.
- Store enough result or state to answer retries consistently.
- Handle concurrent requests sharing a key via unique constraints or atomic locks.

Deleting keys too early allows an older retried or replayed request to produce the effect a second time.

## 9. Deduplication in consumers

With message brokers, each message should carry a stable identifier, such as an event ID or command ID. Consumers store processed IDs in an inbox/deduplication table.

Example SQL schema:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    message_id TEXT NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

When processing a message, the consumer begins a transaction, inserts the ID into the table, and updates business data. If the primary key already exists, the message is a redelivery and must not re-apply the effect.

~~~sql
-- Illustrative PostgreSQL syntax
BEGIN;

INSERT INTO processed_messages (consumer_name, message_id)
VALUES ('billing-projection', 'evt-9f31')
ON CONFLICT DO NOTHING
RETURNING message_id;

-- Application checks the RETURNING result:
-- One row returned: update business data inside this transaction.
-- No row returned: ID already exists, skip duplicate effect.

COMMIT;
~~~

This sample illustrates PostgreSQL syntax; other database engines have different ways to retrieve inserted row counts. The application must update business data only when it actually wins the right to process that message ID. Both the insert and the business update must be inside the same transaction.

Deduplication tables must be stored durably. An in-RAM cache is insufficient across process restarts or consumer failovers to another machine. Retention duration must also be decided: too short permits old replays to repeat effects; forever can cause unbounded table growth.

## 10. Why must dedup and effect share the same transaction?

Consider two operations:

1. Write the message ID into `processed_messages`.
2. Credit funds to an account.

If the two operations are not in the same transaction:

- Write ID first, crash before crediting: retry sees ID exists and skips; funds are never credited.
- Credit first, crash before writing ID: retry credits funds a second time.

If both operations are in the same ACID transaction:

- Either both the ID and the effect commit.
- Or both roll back.
- When the broker redelivers after a crash, the consumer consistently sees either committed or uncommitted state.

~~~mermaid
flowchart TD
    START["Consumer receives message"] --> BEGIN["BEGIN transaction"]
    BEGIN --> INSERT["INSERT message ID"]
    INSERT --> DUP{"ID already exists?"}
    DUP -->|"Yes"| ROLLBACK["Apply no effect; finish duplicate handling"]
    DUP -->|"No"| UPDATE["Update business data"]
    UPDATE --> COMMIT["COMMIT"]
    COMMIT --> ACK["ACK broker"]
    ROLLBACK --> ACK
~~~

ACK is usually sent after commit. If the process crashes after commit but before ACK, the broker redelivers; next time, the consumer finds the ID already exists and does not repeat the effect. The consumer can safely ACK the redelivery.

## 11. Transactional inbox and transactional outbox

The **Inbox pattern** stores the received message ID and business effect inside the same database transaction. It lets a consumer process at-least-once messages while avoiding duplicate effects within that database's scope.

The **Outbox pattern** solves the reverse direction: a service both updates its business database and needs to emit an event. If it updates the DB and then sends a message separately, a crash between the two steps can leave the DB changed without sending the event, or send the event while the DB rolls back.

Outbox stores the business change and the event to emit in the same transaction:

1. Transaction updates the order.
2. Same transaction inserts an event into the outbox table.
3. Commit both.
4. A relay reads the outbox and publishes events to the broker.
5. Relay marks events as sent or updates a checkpoint.

~~~mermaid
flowchart LR
    APP["Order service"] --> TX["Database transaction"]
    TX --> ORDER["Update orders"]
    TX --> OUTBOX["Insert outbox event"]
    ORDER --> COMMIT["Commit"]
    OUTBOX --> COMMIT
    COMMIT --> RELAY["Outbox relay"]
    RELAY --> BROKER["Message broker"]
    BROKER --> CONSUMER["Consumer + inbox dedup"]
~~~

Outbox guarantees the DB change and event record are created together in one transaction. The relay may still publish an event multiple times if the broker receives the event while the relay's ACK or checkpoint is lost. Consumers still need idempotency or inbox deduplication.

Therefore, outbox does not by itself produce network-wide exactly-once delivery. It achieves **no lost events between DB commit and event publication**, while preventing duplicate effects at the consumer requires a corresponding mechanism.

## 12. Exactly-once scope in message brokers

A broker may provide features such as producer idempotence, transactions, offset commits, and read-committed isolation. Those features can guarantee certain single-occurrence effects within the supported broker or stream-processing pipeline scope.

Example pipeline:

1. Consumer reads a message from topic A.
2. Processes the message and produces output for topic B.
3. Writes output and consumed offset inside the same broker transaction.
4. Transaction commits atomically; downstream consumers read in a mode showing only committed transactions if the broker requires such isolation settings.

If the worker crashes before commit, the incomplete transaction can be aborted and the input reprocessed. If commit succeeds yet the commit-result ACK is lost, the client/framework can recover transaction state and offsets from the broker, avoiding a second logical output within the broker-protected transaction domain when properly configured.

What matters is the guarantee boundary:

- Do input and output reside in the same broker/transaction domain?
- Is the offset or checkpoint committed alongside the output?
- Do consumers read at the proper isolation level so uncommitted transaction data is not observed?
- Are side effects outside the broker included in the same transaction or not?

Never extrapolate a broker's exactly-once claim into a conclusion that the entire system—including databases, emails, payments, and third-party APIs—is also exactly-once. The supported scope depends on product, version, configuration, and connector type.

## 13. Why is cross-system exactly-once hard?

Suppose a consumer receives a message, updates a database, and then calls an external provider's payment API. The database and the external API do not participate in a single atomic transaction.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant D as Database
    participant P as Payment API
    C->>D: Write PAYMENT_PENDING state
    D-->>C: Commit succeeded
    C->>P: Charge payment
    P->>P: Charge succeeded
    P--xC: Response lost
    Note over C: Unknown if payment was charged
    C->>P: Retry
    Note over P: May charge twice if idempotency unsupported
~~~

If the consumer retries, the provider may charge again. If the consumer does not retry, the transaction may never have happened. The consumer cannot deduce the outcome from a lost response.

Options:

- Provider supports stable idempotency keys for a payment intent.
- Provider offers a transaction status lookup API by reference code.
- Use a state machine to track PENDING, CONFIRMED, FAILED and reconcile unclear outcomes.
- Use sagas/compensation for multi-service workflows, accepting that steps can be undone via compensating business actions.

There is no general way to guarantee an exact single effect with an external system that provides neither idempotency, transactions, nor reliable status lookup.

## 14. Exactly-once effect does not mean exactly-once execution

A handler may run twice because a message is redelivered. If the first run committed successfully while ACK was lost, the second run must recognize the work is already done. Thus:

- Execution count may be greater than 1.
- Delivery count may be greater than 1.
- Business effect count can equal 1.

This is typically the practical way to achieve an exactly-once effect. The system does not need to prevent all repeat executions; it needs to ensure repeat runs produce no extra effects.

Example consumer handling an ORDER_PAID event:

1. Receives event ID evt-123.
2. Transaction records evt-123 in inbox and transitions order to PAID.
3. Commits.
4. ACK is lost; broker redelivers evt-123.
5. Consumer sees ID already exists and does not change state again.
6. Consumer ACKs the redelivery.

The handler was invoked twice, yet the order transitioned to PAID only once.

## 15. Retries, timeouts, and backoff

Retries are necessary to survive transient errors, yet retries do not automatically make operations safe. Before retrying, determine:

- Is the error likely transient or a permanent business error?
- Could the request have already caused an effect even though the client got no response?
- Is the operation idempotent?
- Is there an idempotency key or deduplication?
- How much retry budget and deadline remain?

Common techniques:

- **Exponential backoff:** increase wait intervals between retries.
- **Jitter:** add randomness so multiple clients do not retry simultaneously.
- **Retry budget:** cap total retry counts or total retry time.
- **Timeout:** limit wait duration for a single call.
- **Circuit breaker:** temporarily pause calling a failing service to avoid amplifying incidents.
- **Dead-letter queue (DLQ):** route messages unprocessable within retry policies to a quarantine area for investigation.

~~~mermaid
flowchart TD
    SEND["Execute operation"] --> RESULT{"Outcome"}
    RESULT -->|"Success"| DONE["Completed"]
    RESULT -->|"Transient error"| RETRY{"Retry budget remaining?"}
    RETRY -->|"Yes"| WAIT["Backoff + jitter"]
    WAIT --> SEND
    RETRY -->|"No"| DLQ["DLQ / error / reconcile"]
    RESULT -->|"Permanent business error"| FAIL["Do not retry blindly"]
~~~

Do not retry all 4xx or database errors alike. For example, authentication errors, invalid data, or business-rule violations typically require fixing input; retrying will not make them disappear. Timeouts can represent indeterminate outcomes, making idempotency essential.

## 16. Ordering and delivery semantics are separate concerns

At-most-once, at-least-once, and exactly-once address delivery or effect counts. They do not automatically guarantee message ordering.

Example of two events for the same account:

1. Set balance to 100.
2. Set balance to 50.

If the second event is processed first and the first event afterward, the final state can become 100 even though the desired business order yields 50. Even when each event produces only one effect, ordering can still be wrong.

To manage ordering, use:

- Per-entity sequence/version numbers.
- Partition keys so events for the same entity land on one ordered partition.
- Version checks prior to applying an event.
- Buffering events until in-order sequence arrives or gaps are detected.
- Business timestamps only when explicit clock-skew rules exist.

Deduplication handles duplicate events; ordering handles out-of-order events. Systems often need both.

## 17. Designing a redelivery-safe consumer

An at-least-once consumer can follow this workflow:

1. Receive message with a stable message ID.
2. Start a database transaction.
3. Attempt to insert the message ID into the inbox with a unique constraint.
4. If the ID already exists, apply no effect; commit/finish duplicate handling.
5. If the ID is new, verify business rules and update data in the same transaction.
6. Commit the transaction.
7. Only ACK the broker after commit.

Pseudocode:

~~~text
onMessage(message):
    begin database transaction

    inserted = insert inbox(message.consumer, message.id)
               if not exists

    if inserted:
        apply business change(message.payload)

    commit database transaction
    acknowledge broker message
~~~

If the process crashes before commit, the database rolls back and the broker can redeliver. If it crashes after commit but before ACK, the broker redelivers, yet the unique constraint prevents duplicate effects. If ACK succeeds, the message does not need broker redelivery.

To be safe, the inbox insert and business change must share the same database transaction. If the business change calls an external service, the database transaction cannot cover that external side effect; an idempotency key, outbox/saga, or separate coordination mechanism is required.

## 18. Choosing semantics by workload type

| Workload | Commonly considered semantics | Reason |
|---|---|---|
| Telemetry where losing some samples is tolerable | At-most-once or best-effort | Reduces load; no need to reprocess every sample |
| Logs or events requiring complete retention | At-least-once + idempotent consumer | Prioritizes no loss, accepts dedup |
| Balance updates, accounting ledgers | At-least-once delivery + transactional dedup | Requires single business effect and auditability |
| Creating payments via external API | Retry with idempotency key and reconciliation | Response may be lost after provider execution |
| Stream processing pipeline within the same broker | Transactional exactly-once if broker scope supports it | Can commit input offsets together with output |
| Sending emails | At-least-once risks duplicate emails; at-most-once risks lost emails | Must choose priority and control via ID/provider |
| Updating cache state | Idempotent write or at-most-once depending on data | Can be reconstructed from source of truth |

No single semantic is optimal for every system. Weigh the cost of lost work, the cost of duplicate effects, recoverability, and business value.

## 19. Measurement and operations

A system with retries and deduplication should monitor:

- Initial message deliveries vs. redeliveries.
- Retry counts by cause and latency.
- Deduplicated duplicate messages skipped.
- Transaction rollbacks and commits.
- DLQ message count and oldest message age.
- Idempotency keys currently in processing state.
- Rate of timed-out requests with unknown business outcomes.
- Latency from receipt to ACK.

Do not measure successful ACKs alone. An ACK might be sent before the business effect commits depending on implementation order. Metrics must reflect the actual boundary the system intends to guarantee.

When duplicates are observed, distinguish:

- Normal redelivery after a crash or timeout.
- Producer emitting the same event multiple times.
- Client generating a new key for the same intent.
- Broker or connector replay during recovery.
- Consumer dedup store purged or expired.

## 20. Common misconceptions

1. **Assuming at-most-once means always succeeding once:** it allows 0 or 1 times.
2. **Assuming at-least-once has no duplicates:** retries after a lost ACK can redeliver already-processed messages.
3. **Assuming exactly-once means a message crosses the network only once:** messages can be resent or reprocessed while effects are deduplicated.
4. **Assuming broker ACK means business logic committed:** this depends on ACK ordering and consumer transactions.
5. **Assuming an idempotency key only needs to be unique per HTTP request:** retries of the same intent must reuse the key.
6. **Assuming in-RAM deduplication is durable enough:** restarts or failovers lose processed markers.
7. **Assuming writing dedup before or after business logic suffices:** both operations must share a transaction to eliminate failure windows.
8. **Assuming outbox guarantees the broker receives events only once:** relays can republish; consumers still need dedup.
9. **Assuming broker exactly-once covers databases and external APIs:** guarantees apply only inside supported transaction domains.
10. **Assuming exactly-once guarantees ordering:** ordering requires sequence/version numbers or separate mechanisms.
11. **Assuming retries always improve reliability:** uncontrolled retries can amplify overload and cause duplicate effects.
12. **Assuming TCP ACK or HTTP 200 confirms business commit:** verify which step sends that ACK/response.

## 21. Key takeaways

At-most-once ensures work is not processed more than once but may lose work. At-least-once prioritizes no lost work via retries, so messages or handlers may appear multiple times. Exactly-once is meaningful only when specifying the layer and boundary: delivery, processing, or business effect.

In practical systems, the common way to achieve an exactly-once effect is combining at-least-once delivery with stable message IDs, idempotency, durable deduplication, and transactions spanning both the processed marker and the business mutation. Inbox and outbox narrow the failure gap between databases and brokers, but do not automatically turn external services into a single distributed transaction.

When integrating external APIs, use idempotency keys, status lookups, or reconciliation/compensation workflows. Ordering, retries, timeouts, DLQs, and durability must be designed explicitly. **An exactly-once claim is only valuable when it states which effect is guaranteed, within what boundary, for what retention window, and under which failure assumptions.**
