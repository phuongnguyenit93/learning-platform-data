# Designing Consumer Adapters to Invoke Use Cases Instead of Containing All Business Logic

A sales system receives an `OrderPlaced` event from a message broker to reserve inventory. The consumer must read the message, validate its structure, invoke processing logic, and acknowledge the message to the broker. If the consumer itself checks stock levels, calculates quantities, updates the database, emits subsequent events, and handles refunds, the adapter becomes the home of business logic. Another consumer (HTTP, CLI, scheduler) will struggle to reuse the same policy; tests will also have to spin up a broker and database just to verify business rules.

In **Clean Architecture**, a consumer is an **input adapter**: it translates an external message into an input at the application boundary, invokes a use case, and translates the processing outcome into an ack/retry/quarantine according to the broker protocol. The use case owns the business workflow, invoking the domain model and output ports. Repositories, transactions, outboxes, and broker clients are implemented in the outer rings.

This lesson belongs to the **Events and Long-Running Workflows** chapter of the Clean Architecture module, aiming to separate business policies from UI, databases, and frameworks in accordance with the Dependency Rule.

After this lesson, you will be able to:

- Define responsibilities across broker consumers, input ports/use cases, domain, and infrastructure adapters.
- Parse and translate event contracts into typed inputs without leaking broker SDKs into the application.
- Design idempotency for at-least-once delivery and ack only after the use case commits.
- Distinguish message errors, business rejections, and infrastructure errors requiring retries.
- Use transactions/outboxes to ensure data changes and emitted events remain consistent.
- Decouple consumers from long-running workflows using application orchestrators/process managers.
- Test consumer adapters, use cases, and persistence at the appropriate layers.

## 1. Where Does the Consumer Adapter Sit?

~~~mermaid
flowchart TD
  A["Message broker"] --> B["Consumer adapter"]
  B --> C["Decode, validate envelope, map input"]
  C --> D["Input port: ReserveInventory"]
  D --> E["Application policy / orchestration"]
  E --> F["Domain: Inventory.reserve"]
  E --> G["Output ports"]
  G --> H["Repository / Unit of Work"]
  G --> I["Inbox / Outbox"]
  H --> J["Database"]
  I --> J
  J --> K["Outbox relay"]
  K --> A
  D --> L["Use-case result"]
  L --> B
  B --> M["ACK / retry / quarantine"]
~~~

| Component | Responsibility | Should Not Do |
| --- | --- | --- |
| Broker consumer adapter | Receive messages, decode, validate envelopes, map inputs, call input ports, handle ack/retry/DLQ. | Decide stock availability, pricing, business permissions, or order status. |
| Input port/use case | Coordinate workflows, check preconditions, enforce idempotency, invoke domain and output ports. | Know `KafkaConsumer`, `ServiceBusReceivedMessage`, headers, or ack APIs. |
| Domain | Protect invariants such as valid reservation quantities and non-negative inventory. | Parse JSON, publish directly to the broker, or read headers. |
| Output adapters | Persist data, inbox/outbox, transactions, call brokers/external APIs. | Leak ORM models or broker SDKs back into the use case. |
| Composition root | Wire broker listeners, consumer adapters, use cases, and concrete adapters. | Let use cases look up dependencies via a service locator. |

The consumer may contain **protocol mechanics**: schema versions, message IDs, retry counts, acks. It does not contain business decisions such as "VIP orders get priority," "substitute SKU if out of stock," or "cancel order after three failures."

## 2. Start from the Event Contract, Not the Broker SDK

Suppose the publisher emits an event after an order is created:

~~~json
{
  "eventId": "evt-01J8Q7W4",
  "eventType": "sales.order-placed",
  "schemaVersion": 1,
  "occurredAt": "2026-12-10T08:15:30Z",
  "tenantId": "tenant-42",
  "data": {
    "orderId": "order-908",
    "lines": [
      { "sku": "SKU-101", "quantity": 2 },
      { "sku": "SKU-205", "quantity": 1 }
    ]
  }
}
~~~

An event contract describes an event that has occurred, not an arbitrary broker command. Key principles:

- `eventId` is stable across retries and redeliveries; do not generate a new ID each time the consumer receives the same event.
- `eventType` and `schemaVersion` identify the meaning and payload version.
- `occurredAt` is when the publisher recorded the event; it is not the same as when the consumer processes it.
- `tenantId` should only be trusted if the publisher and transport channel are authenticated/authorized; do not trust payload values merely because a message arrived from a queue.
- `data` contains the data needed by consumers; avoid sending credentials, tokens, unnecessary sensitive data, or entire database entities.

The Application should not receive the entire broker envelope if it only needs a few business fields. The adapter translates the event into a command/input suited to the use case.

### 2.1. Parsing from `unknown`

Broker SDKs typically return bytes, strings, or objects without runtime type guarantees. A type assertion does not validate the payload:

~~~ts
const event = JSON.parse(message.body) as OrderPlacedV1;
~~~

This is merely an assertion to the compiler. Structure must be decoded and validated before mapping:

~~~ts
// adapters/messaging/order-placed-parser.ts
export type OrderPlacedV1 = Readonly<{
  eventId: string;
  eventType: "sales.order-placed";
  schemaVersion: 1;
  occurredAt: string;
  tenantId: string;
  data: Readonly<{
    orderId: string;
    lines: readonly Readonly<{
      sku: string;
      quantity: number;
    }>[];
  }>;
}>;

type ParseResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; reason: string }>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

export function parseOrderPlacedV1(
  raw: unknown,
): ParseResult<OrderPlacedV1> {
  if (!isRecord(raw) ||
      raw.eventType !== "sales.order-placed" ||
      raw.schemaVersion !== 1 ||
      typeof raw.eventId !== "string" ||
      !raw.eventId ||
      raw.eventId.length > 128 ||
      typeof raw.occurredAt !== "string" ||
      Number.isNaN(Date.parse(raw.occurredAt)) ||
      typeof raw.tenantId !== "string" ||
      !raw.tenantId ||
      !isRecord(raw.data) ||
      typeof raw.data.orderId !== "string" ||
      !raw.data.orderId ||
      !Array.isArray(raw.data.lines) ||
      raw.data.lines.length === 0 ||
      raw.data.lines.length > 100) {
    return { ok: false, reason: "INVALID_EVENT_ENVELOPE" };
  }

  const lines: Array<{ sku: string; quantity: number }> = [];
  for (const line of raw.data.lines) {
    if (!isRecord(line) ||
        typeof line.sku !== "string" ||
        !line.sku.trim() ||
        line.sku.length > 64 ||
        typeof line.quantity !== "number" ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity < 1) {
      return { ok: false, reason: "INVALID_EVENT_LINE" };
    }
    lines.push({ sku: line.sku, quantity: line.quantity });
  }

  return {
    ok: true,
    value: {
      eventId: raw.eventId,
      eventType: "sales.order-placed",
      schemaVersion: 1,
      occurredAt: raw.occurredAt,
      tenantId: raw.tenantId,
      data: {
        orderId: raw.data.orderId,
        lines,
      },
    },
  };
}
~~~

The parser checks shape, types, and payload limits. It does not query inventory or decide whether an order can be reserved. For instance, validating that `quantity` is a positive integer enforces the event contract; the use case/domain still protects core inventory business invariants.

### 2.2. Handling Schema Versions

Do not silently interpret a new event version using an old parser. You can:

- Use a dedicated parser for each version and map to a single stable application input.
- Use a schema registry/contract tests to detect publisher-consumer version mismatches.
- Reject/quarantine unsupported versions instead of ignoring required fields.
- Only add optional fields or make compatible changes per agreed versioning rules.

~~~ts
import { parseOrderPlacedV2 } from "./order-placed-v2-parser";

function parseOrderPlaced(raw: unknown) {
  if (!isRecord(raw)) {
    return { ok: false as const, reason: "INVALID_ENVELOPE" };
  }
  if (raw.schemaVersion === 1) return parseOrderPlacedV1(raw);
  if (raw.schemaVersion === 2) return parseOrderPlacedV2(raw);
  return { ok: false as const, reason: "UNSUPPORTED_SCHEMA_VERSION" };
}
~~~

The adapter can translate both `OrderPlacedV1` and `OrderPlacedV2` into the same `ReserveInventoryInput`. The use case does not need to know which version the publisher is using.

## 3. Defining the Input Boundary for the Use Case

The Application owns the contract that the consumer calls. The contract contains only the data the use case needs, without broker messages, ack handles, headers, or SDK types.

~~~ts
// application/inventory/reserve-inventory-contract.ts
export type ReserveInventoryInput = Readonly<{
  eventId: string;
  tenantId: string;
  orderId: string;
  lines: readonly Readonly<{
    sku: string;
    quantity: number;
  }>[];
}>;

export type ReserveInventoryResult =
  | Readonly<{ kind: "reserved"; reservationId: string }>
  | Readonly<{ kind: "rejected"; reason: "INSUFFICIENT_STOCK" | "UNKNOWN_SKU" }>
  | Readonly<{ kind: "duplicate" }>;

export interface ReserveInventoryInputBoundary {
  execute(
    input: ReserveInventoryInput,
  ): Promise<ReserveInventoryResult>;
}
~~~

A `rejected` result is a handled business decision, such as insufficient stock. It differs from exceptions caused by database timeouts or broker outages. The consumer can ack a terminal result such as `reserved`, `rejected`, or `duplicate`; transient errors must be retried according to operational policy.

## 4. Consumer Adapter Only Translates Messages into Use Case Calls

The consumer receives a broker message, parses the body, maps it to input, and calls the input boundary. Ack is a broker operation, so it lives in the adapter.

~~~ts
// adapters/messaging/order-placed-consumer.ts
import type {
  ReserveInventoryInputBoundary,
} from "../../application/inventory/reserve-inventory-contract";
import { parseOrderPlaced } from "./order-placed-parser";

export interface BrokerMessage {
  readonly id: string;
  readonly body: unknown; // Broker decoder already converted bytes to a JSON value; payload is still untrusted.
  ack(): Promise<void>;
}

export interface QuarantinePublisher {
  publish(input: {
    sourceMessageId: string;
    reason: string;
    body: unknown;
  }): Promise<void>;
}

export class OrderPlacedConsumer {
  constructor(
    private readonly reserveInventory: ReserveInventoryInputBoundary,
    private readonly quarantine: QuarantinePublisher,
  ) {}

  async handle(message: BrokerMessage): Promise<void> {
    const parsed = parseOrderPlaced(message.body);
    if (!parsed.ok) {
      // Only ack after quarantine has been durably written.
      await this.quarantine.publish({
        sourceMessageId: message.id,
        reason: parsed.reason,
        body: message.body,
      });
      await message.ack();
      return;
    }

    const event = parsed.value;
    await this.reserveInventory.execute({
      eventId: event.eventId,
      tenantId: event.tenantId,
      orderId: event.data.orderId,
      lines: event.data.lines,
    });

    // The use case has committed a terminal result before ack.
    await message.ack();
  }
}
~~~

This example intentionally omits `if (stock < quantity)`, does not update inventory tables, and does not publish `InventoryReserved` directly. That is the policy and orchestration of the use case.

For a concrete broker, `BrokerMessage` wraps the corresponding SDK. With Kafka, ack may mean committing an offset; with visibility-lock queues, ack is complete/delete; with brokers supporting nack, the adapter configures requeue/delay. Never leak these differences into the application.

### 4.1. Who Decides Ack, Retry, and Quarantine?

| Scenario | Use Case / Adapter | Typical Broker Action |
| --- | --- | --- |
| Valid event, processed successfully | Use case returns `reserved`. | Ack after commit. |
| Event already processed previously | Use case returns `duplicate`. | Ack. |
| Insufficient stock per business rule | Use case returns `rejected`, optionally recording result/outbox. | Ack; business workflow handles the rejection outcome. |
| Payload has invalid schema/unsupported version | Adapter does not call use case; sends to durable quarantine/DLQ. | Ack after DLQ publish succeeds or reject per broker policy. |
| Database timeout, lock timeout, or transient dependency error | Use case/adapter raises retryable error. | Do not ack; retry with backoff. |
| Programming bug or repeated poison message | Error boundary/ops policy classifies and bounds retries. | Bounded retry then DLQ/alert. |

Do not catch every exception and ack: messages can be lost even when the transaction did not commit. Also do not retry an unparseable payload indefinitely; it will tie up workers and cause a poison-message loop.

If `quarantine.publish()` fails, do not ack the original message; the broker can redeliver it. Quarantine/DLQ needs idempotency by source message ID to avoid creating multiple copies when publishing succeeds but the ack is lost.

The quarantine adapter must enforce strict retention and access controls; if payloads must be stored for replay, encrypt data and redact credentials/secrets before logging or displaying to operators. Do not treat the DLQ as an indefinite storage bin for arbitrary raw requests.

## 5. The Use Case Retains All Business Decisions

The use case receives neutral input, checks preconditions, and coordinates the domain with output ports. Reservation example:

~~~ts
// application/inventory/reserve-inventory.ts
import type { Inventory } from "../../domain/inventory";
import type {
  ReserveInventoryInput,
  ReserveInventoryResult,
  ReserveInventoryInputBoundary,
} from "./reserve-inventory-contract";

export type InventoryOutcomeEvent =
  | Readonly<{
      eventId: string;
      causationId: string;
      tenantId: string;
      orderId: string;
      type: "InventoryReserved";
      reservationId: string;
    }>
  | Readonly<{
      eventId: string;
      causationId: string;
      tenantId: string;
      orderId: string;
      type: "InventoryReservationRejected";
      reason: "INSUFFICIENT_STOCK" | "UNKNOWN_SKU";
    }>;

export interface ReserveInventoryTransaction {
  readonly inbox: {
    claim(eventId: string): Promise<boolean>;
  };
  readonly inventory: {
    loadMany(
      tenantId: string,
      skus: readonly string[],
    ): Promise<ReadonlyMap<string, Inventory>>;
    saveMany(items: readonly Inventory[]): Promise<void>;
  };
  readonly outbox: {
    append(event: InventoryOutcomeEvent): Promise<void>;
  };
}

export interface ReserveInventoryUnitOfWork {
  run<T>(
    work: (tx: ReserveInventoryTransaction) => Promise<T>,
  ): Promise<T>;
}

export interface ReservationIdGenerator {
  next(): string;
}

export interface EventIdGenerator {
  next(): string;
}

export class ReserveInventory
  implements ReserveInventoryInputBoundary {
  constructor(
    private readonly uow: ReserveInventoryUnitOfWork,
    private readonly reservationIds: ReservationIdGenerator,
    private readonly eventIds: EventIdGenerator,
  ) {}

  async execute(
    input: ReserveInventoryInput,
  ): Promise<ReserveInventoryResult> {
    const uniqueSkus = [...new Set(input.lines.map((line) => line.sku))];

    return this.uow.run<ReserveInventoryResult>(async (tx) => {
      const claimed = await tx.inbox.claim(input.eventId);
      if (!claimed) return { kind: "duplicate" };

      const reservationId = this.reservationIds.next();
      const stocks = await tx.inventory.loadMany(
        input.tenantId,
        uniqueSkus,
      );
      // Keep the latest aggregate per SKU if the event contains multiple lines for the same SKU.
      const workingStocks = new Map(stocks);

      for (const line of input.lines) {
        const stock = workingStocks.get(line.sku);
        if (!stock) {
          await tx.outbox.append({
            type: "InventoryReservationRejected",
            eventId: this.eventIds.next(),
            causationId: input.eventId,
            tenantId: input.tenantId,
            orderId: input.orderId,
            reason: "UNKNOWN_SKU",
          });
          return { kind: "rejected", reason: "UNKNOWN_SKU" };
        }

        const reserved = stock.reserve({
          orderId: input.orderId,
          quantity: line.quantity,
          reservationId,
        });
        if (!reserved.ok) {
          await tx.outbox.append({
            type: "InventoryReservationRejected",
            eventId: this.eventIds.next(),
            causationId: input.eventId,
            tenantId: input.tenantId,
            orderId: input.orderId,
            reason: "INSUFFICIENT_STOCK",
          });
          return {
            kind: "rejected",
            reason: "INSUFFICIENT_STOCK",
          };
        }
        workingStocks.set(line.sku, reserved.value);
      }

      await tx.inventory.saveMany([...workingStocks.values()]);
      await tx.outbox.append({
        type: "InventoryReserved",
        eventId: this.eventIds.next(),
        causationId: input.eventId,
        tenantId: input.tenantId,
        orderId: input.orderId,
        reservationId,
      });
      return { kind: "reserved", reservationId };
    });
  }
}
~~~

This is a skeleton demonstrating boundaries and transaction order. `Inventory`, `InventoryOutcomeEvent`, `ReservationIdGenerator`, and `EventIdGenerator` belong to application/domain; concrete implementations are injected. Emitted events get new IDs; `causationId` points back to the input event to trace causality. `Inventory.reserve()` returns a new aggregate (or value result) without persisting to the database. The use case calls `saveMany()` only after all lines are reserved successfully to avoid partial writes.

In production, `loadMany()` must lock the relevant rows or use optimistic version/CAS so two concurrent orders cannot read the same stock level and overwrite each other. A unique constraint on reservations per tenant/order/SKU is also needed so that a publisher emitting two different event IDs for the same order does not reserve inventory twice.

Key points:

- Inbox claim, inventory updates, and outbox append must share the **same transaction**.
- `claim(eventId)` must be protected by a unique constraint. If the event already committed, redelivery returns `duplicate`.
- Business rejection is also a terminal result; the inbox entry and rejection event are committed so the same decision is not retried forever.
- Transient errors thrown out of the transaction roll back all changes, including the inbox claim; the broker can retry.
- Do not publish directly to the broker inside the database transaction. The outbox relay emits events after commit.

## 6. Idempotency and At-Least-Once Delivery

Many brokers guarantee at-least-once: the same message may be delivered multiple times. Consumers must never assume "each event runs only once."

### 6.1. Use Event ID, Not Delivery ID

`eventId` belongs to the event and does not change on redelivery. `deliveryTag`, offset, or receipt handle belong to a single broker delivery; they are not business idempotency keys.

~~~sql
CREATE TABLE processed_messages (
  consumer_name TEXT NOT NULL,
  event_id TEXT NOT NULL,
  processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, event_id)
);
~~~

The unique key `(consumer_name, event_id)` allows the same event to be handled independently by two different consumers while blocking duplicates within the same consumer. Claiming must be atomic, e.g., `INSERT ... ON CONFLICT DO NOTHING` and checking the inserted row count.

### 6.2. Why Checking Before Acting Is Not Enough

Incorrect flow:

1. Consumer A checks that the event does not exist yet.
2. Consumer B also checks that the event does not exist yet.
3. Both reserve inventory.
4. Both record that the event was processed.

Checking and updating business state must happen inside a single transaction with a unique constraint or an equivalent atomic mechanism. Do not use in-memory caches or in-process booleans as the source of truth; multiple replicas do not share that state and processes can restart.

### 6.3. Ack After Commit

Order matters:

~~~mermaid
sequenceDiagram
  participant B as Broker
  participant C as Consumer adapter
  participant U as Use case
  participant DB as Database
  B->>C: deliver event
  C->>U: execute(input)
  U->>DB: begin transaction
  U->>DB: claim inbox + update domain state + append outbox
  DB-->>U: commit
  U-->>C: terminal result
  C->>B: ACK
~~~

If the process crashes after commit but before ack, the broker redelivers; the inbox recognizes the duplicate, the use case returns `duplicate`, and the consumer acks. If ack happens before commit and the process crashes, the event can be lost permanently.

This is not exactly-once delivery. The practical goal is **at-least-once delivery + idempotent processing + atomic local transaction**, yielding an effective once-only business effect within the protected transaction boundary.

## 7. Outbox: Emitting Events After Business Commits

A use case often needs to both update data and emit an event. If it commits the database first and publishing fails, state has changed yet other systems do not know. If it publishes first and the transaction rolls back, the event announces something that never happened.

A transactional outbox writes the event to the database in the same transaction as the aggregate:

~~~sql
CREATE TABLE outbox_messages (
  event_id TEXT PRIMARY KEY,
  causation_id TEXT NOT NULL,
  correlation_id TEXT NULL,
  event_type TEXT NOT NULL,
  payload JSONB NOT NULL,
  occurred_at TIMESTAMPTZ NOT NULL,
  published_at TIMESTAMPTZ NULL
);
~~~

The outbox relay reads unpublished rows, sends them to the broker, and marks them published. The relay can also publish duplicates if it crashes after sending but before marking; downstream consumers still need idempotency. The outbox solves atomicity between **local database state and the intent to emit an event**, not turning the broker into exactly-once.

The output port `outbox.append()` is defined by the application; a PostgreSQL adapter writes the table; the relay is an infrastructure process. The use case does not import the broker publisher SDK. Events in the outbox have their own IDs and store `causationId`/correlation ID to link back to the input message.

## 8. Long-Running Workflows Do Not Live Inside Consumers

An order may require multiple steps: inventory reservation, payment, shipment creation, and sending emails. These steps span multiple messages and can fail partially. A consumer should process a single message quickly, invoke a single use case, and finish its invocation.

Do not hold a consumer call open for minutes waiting for payment, shipment, or email. Use a **process manager/saga** with persisted state:

~~~mermaid
stateDiagram-v2
  [*] --> AwaitingInventory
  AwaitingInventory --> AwaitingPayment: InventoryReserved
  AwaitingInventory --> Rejected: InventoryReservationRejected
  AwaitingPayment --> AwaitingShipment: PaymentCaptured
  AwaitingPayment --> ReleasingInventory: PaymentFailed
  ReleasingInventory --> Rejected: InventoryReleased
  AwaitingShipment --> Completed: ShipmentCreated
  AwaitingShipment --> CompensatingPayment: ShipmentFailed
  CompensatingPayment --> ReleasingInventory: PaymentRefunded
  ReleasingInventory --> Rejected: InventoryReleased
  Completed --> [*]
  Rejected --> [*]
~~~

Each incoming event triggers a use case to advance the workflow:

- `InventoryReserved` → use case requests payment capture.
- `PaymentCaptured` → use case requests shipment creation.
- `PaymentFailed` → use case initiates compensation to release inventory.

The process manager stores state/version, checks event IDs, and emits commands/events through ports. Compensation is a new business action (refund, release reservation), not a database rollback of a long-committed step. Each step must be idempotent and have clear timeouts/deadlines.

The consumer adapter does not need to know the entire saga. It simply maps relevant events to `ContinueFulfillmentInputBoundary`; the use case/process manager decides the next step.

## 9. Retries, Ordering, and Poison Messages

### 9.1. Classified Retries

| Error Type | Examples | Behavior |
| --- | --- | --- |
| Invalid payload | Malformed JSON, missing event ID, unsupported version. | Quarantine/DLQ; do not retry forever. |
| Business rejection | Insufficient stock, order already closed. | Use case records business outcome; ack event. |
| Transient infrastructure | DB failover, timeout, temporary broker dependency failure. | Rollback, retry with exponential backoff and jitter. |
| Recoverable conflict | Optimistic version conflict. | Reload/retry bounded times or return conflict per policy. |
| Bug/contract violation | Unexpected null, bad mapping, broken invariant. | Alert, bounded retry then DLQ; never silently ack. |

Retry policies are typically enforced by the broker adapter/configuration; the use case only classifies business results and ensures technical errors are typed. Attempt limits, delays, max delivery age, and DLQs must be observable and alerted on.

### 9.2. Ordering Is Not Guaranteed by Default

A broker may preserve ordering within a partition/session/key, but not necessarily globally. If business rules require per-aggregate ordering:

- Publishers use the aggregate ID as the partition/session key.
- Events carry a monotonically increasing sequence/version.
- The use case checks the expected version when applying events.
- Events arriving too early can be retried/deferred; stale/already-applied events can be skipped per idempotency/version policy.

Do not use client timestamps as an absolute ordering key. Clock skew and delayed publishing can make timestamp order differ from commit order.

### 9.3. Quarantine Needs Enough Information for Investigation

Store the source message ID, event ID if parseable, event type/version, producer identity, reason code, first/last seen timestamps, delivery count, and correlation ID. Redact sensitive payloads; never store raw tokens/secrets. Establish a replay procedure after fixing schemas or code, ensuring replay preserves the original event ID so idempotency works.

## 10. Message Security and Trust

Broker delivery does not automatically prove an event is business-valid. Required controls:

- ACL/topic/queue permissions restricting producers and consumers by least privilege.
- Broker connection authentication using workload identity, certificates, or securely managed credentials.
- Schema validation and size/depth limits to defend against malformed payloads.
- Tenant/resource scope checks in the application; do not trust a tenant self-asserted by an unauthorized producer.
- If cross-boundary events have high integrity requirements, use signatures/envelope verification per contract; manage keys and replay windows in adapters.
- Do not put secrets, tokens, or unnecessary personal data in messages.

The consumer adapter can verify producer metadata before invoking the use case. The use case still enforces business policies and tenant scope. Never pass broker principal objects into the domain.

## 11. Testing at the Right Boundaries

### 11.1. Consumer Adapter Test

Test proving the adapter maps inputs, acks after the use case completes, and does not invoke the use case on invalid payloads:

~~~ts
import { strict as assert } from "node:assert";
import { OrderPlacedConsumer } from "./order-placed-consumer";

let calls = 0;
let acks = 0;
let quarantines = 0;
const useCase = {
  async execute(input: {
    eventId: string;
    tenantId: string;
    orderId: string;
    lines: readonly { sku: string; quantity: number }[];
  }) {
    calls++;
    assert.equal(input.eventId, "evt-1");
    assert.equal(input.orderId, "order-1");
    return { kind: "reserved" as const, reservationId: "res-1" };
  },
};
const quarantine = {
  async publish() {
    quarantines++;
  },
};
const consumer = new OrderPlacedConsumer(useCase, quarantine);
const validOrderPlacedEvent = {
  eventId: "evt-1",
  eventType: "sales.order-placed",
  schemaVersion: 1,
  occurredAt: "2026-12-10T08:15:30Z",
  tenantId: "tenant-1",
  data: {
    orderId: "order-1",
    lines: [{ sku: "SKU-101", quantity: 2 }],
  },
};

await consumer.handle({
  id: "broker-delivery-1",
  body: validOrderPlacedEvent,
  async ack() { acks++; },
});

assert.equal(calls, 1);
assert.equal(acks, 1);
assert.equal(quarantines, 0);

let invalidAck = 0;
await consumer.handle({
  id: "broker-delivery-invalid",
  body: { eventType: "sales.order-placed", schemaVersion: 99 },
  async ack() { invalidAck++; },
});
assert.equal(calls, 1); // Invalid payload does not invoke the use case.
assert.equal(invalidAck, 1);
assert.equal(quarantines, 1);
~~~

Additional tests:

- Invalid schema → quarantine once, do not invoke use case; ack only after quarantine publish succeeds.
- Quarantine publisher fails → handler rejects/throws, does not ack.
- Use case throws transient error → handler does not ack so broker can retry.
- Use case returns `rejected` or `duplicate` → ack because this is a committed terminal result.
- Ack fails after commit → redelivery does not produce a second side effect.

A dedicated test for retries can use a fake use case throwing a database error:

~~~ts
let retryAcks = 0;
const retryingConsumer = new OrderPlacedConsumer(
  {
    async execute() {
      throw new Error("temporary database timeout");
    },
  },
  quarantine,
);

await assert.rejects(() => retryingConsumer.handle({
  id: "broker-delivery-retry",
  body: validOrderPlacedEvent,
  async ack() { retryAcks++; },
}));
assert.equal(retryAcks, 0);
~~~

The broker listener outside the adapter catches the exception and applies configured retry/backoff. This test does not assume every broker uses the same nack API; it only proves the adapter does not ack when the use case has not returned a terminal result.

### 11.2. Use Case Tests

Use a fake Unit of Work/ports to verify:

1. New event with sufficient stock → save inventory and append `InventoryReserved`.
2. Already-claimed event ID → return `duplicate`, do not call domain/save/outbox again.
3. Insufficient stock → do not partially save inventory; append rejection event.
4. Nonexistent SKU → terminal result with clear reason.
5. Inventory repository timeout → transaction rolls back, error propagates for retry.
6. Outbox append fails → inventory updates and inbox claim roll back together.
7. Two events with different IDs for the same order/reservation → domain/persistence policy prevents duplicate reservation.

### 11.3. Persistence and Broker Integration Tests

Run against real databases/brokers or matching containers to verify:

- Unique constraint on `(consumer_name, event_id)` prevents two workers from claiming the same event.
- Inbox, inventory, and outbox commit/roll back in the same transaction.
- Crash after commit before ack triggers redelivery without duplicating side effects.
- Outbox relay can resend after a crash; downstream consumers are idempotent.
- Retry/backoff/DLQ work after maximum delivery attempts.
- Old/new schema versions parse correctly and unknown versions are quarantined.
- Partition/session keys and sequences handle per-aggregate ordering.

Fake brokers do not prove actual ack/visibility/offset semantics. Integration tests must verify how the specific broker handles redelivery, lock expiry, and dead-lettering.

### 11.4. Architecture Tests

- `adapters/messaging/**` may import application input boundaries and broker SDKs.
- `application/**` must not import broker SDKs, message envelopes, or ack/nack types.
- `domain/**` must not import application adapters, databases, or brokers.
- Consumers must not import repository/ORM implementations to write data directly.
- Use cases depend on ports; the composition root wires concrete implementations.

## 12. Anti-Patterns and Review Checklist

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Consumer contains all business logic. | Duplicated logic, hard to invoke from other entry points. | Move policy/orchestration into use cases and domain. |
| Consumer calls repositories directly. | Bypasses application boundaries and transaction policies. | Consumer calls input port; use case calls output ports. |
| Passing broker messages into use cases. | Application depends on SDK, headers, and ack lifecycle. | Parse/map into input DTOs. |
| Acking before commit. | Crashes can lose events. | Ack after terminal result and transaction commit. |
| Assuming messages are delivered only once. | Redeliveries create duplicate side effects. | Inbox/idempotency atomic with state changes. |
| Publishing events directly inside DB transactions. | Events and data can diverge. | Transactional outbox. |
| Retrying every error indefinitely. | Poison messages clog consumers. | Classify, backoff, bounded retry, and DLQ. |
| Consumer waits for the entire saga. | Holds workers/locks too long, hard to recover. | Stateful process manager; each event invokes one short use case. |
| Trusting tenant/producer in payload. | Cross-tenant access or spoofed events. | Broker ACL/authentication and application scope checks. |
| Using delivery tag as idempotency key. | Each redelivery may have a different tag. | Use stable event ID. |

Checklist:

- [ ] Consumer only decodes, validates envelopes, maps inputs, calls use cases, and manages broker lifecycle.
- [ ] Use case does not accept broker SDK types or raw messages.
- [ ] Application contracts are owned by the application; event versions are mapped in adapters.
- [ ] Event IDs are stable across redeliveries; schema versions are validated.
- [ ] Tenants/producers are authenticated at trust boundaries.
- [ ] Inbox claims have unique constraints and are atomic with state changes.
- [ ] Business rejections are terminal results that can be audited/replayed per policy.
- [ ] Ack occurs only after commit; transient errors are never mistakenly acked.
- [ ] Quarantine/DLQ is durably written before acking invalid messages.
- [ ] Outbox appends share the same transaction as state changes.
- [ ] Outbox relays and downstream consumers both tolerate duplicates.
- [ ] Retries have backoff, jitter, limits, and alerts.
- [ ] Per-aggregate ordering/version policies are defined if required.
- [ ] Long-running workflows have explicit process state and compensation.
- [ ] Tests cover adapters, use cases, database/broker semantics, and dependency direction.

## Conclusion

The consumer adapter is the entry gate of a message-driven system. It verifies envelopes, translates events into input DTOs, invokes use cases, and controls ack/retry/quarantine according to the broker protocol. **The use case is where business policies are coordinated**: checking preconditions, applying domain behavior, managing idempotency, and coordinating repositories/outboxes via ports. The domain preserves invariants without knowing a message broker exists.

In the `OrderPlaced` flow, the consumer does not reserve inventory itself. It calls `ReserveInventory`; the use case claims the event in the inbox, computes the result via the domain, and writes inventory and the outbox in the same transaction. Only after the transaction commits does the consumer ack. This design tolerates redelivery, separates business errors from infrastructure failures, and allows multiple input adapter types to share the same policy. Long workflows continue through process managers and small use cases instead of turning the consumer into a monolithic business program.
