# Thiết kế consumer adapter gọi use case thay vì chứa toàn bộ nghiệp vụ

Một hệ thống bán hàng nhận sự kiện `OrderPlaced` từ message broker để giữ hàng trong kho. Consumer phải đọc message, kiểm tra cấu trúc, gọi logic xử lý và xác nhận message với broker. Nếu consumer tự kiểm tra tồn kho, tính số lượng, cập nhật database, gửi sự kiện tiếp theo và xử lý hoàn tiền, adapter sẽ trở thành nơi chứa nghiệp vụ. Một consumer khác (HTTP, CLI, scheduler) khó tái sử dụng cùng chính sách; kiểm thử cũng phải dựng broker và database chỉ để kiểm tra quy tắc nghiệp vụ.

Trong **Clean Architecture**, consumer là **input adapter**: nó chuyển message bên ngoài thành input của application boundary, gọi use case và chuyển kết quả xử lý thành ack/retry/quarantine theo giao thức broker. Use case sở hữu workflow nghiệp vụ, gọi domain model và các output ports. Repository, transaction, outbox và broker client được triển khai ở vòng ngoài.

Bài thuộc chương **Sự kiện và luồng dài** của module Clean Architecture, với mục tiêu tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule.

Sau bài học, bạn có thể:

- Phân định trách nhiệm giữa broker consumer, input port/use case, domain và infrastructure adapter.
- Parse và chuyển event contract thành input có kiểu mà không đưa broker SDK vào application.
- Thiết kế idempotency cho delivery at-least-once và chỉ ack sau khi use case commit.
- Phân biệt lỗi message, business rejection và lỗi hạ tầng cần retry.
- Dùng transaction/outbox để bảo đảm thay đổi dữ liệu và sự kiện phát ra nhất quán.
- Tách consumer khỏi workflow dài bằng application orchestrator/process manager.
- Kiểm thử consumer adapter, use case và persistence ở đúng tầng.

## 1. Consumer adapter nằm ở đâu?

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

| Thành phần | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| Broker consumer adapter | Nhận message, decode, kiểm tra envelope, map input, gọi input port, xử lý ack/retry/DLQ. | Quyết định tồn kho, giá, quyền nghiệp vụ hoặc trạng thái đơn. |
| Input port/use case | Điều phối workflow, kiểm tra preconditions, idempotency, gọi domain và output ports. | Biết `KafkaConsumer`, `ServiceBusReceivedMessage`, header hoặc ack API. |
| Domain | Bảo vệ invariant như số lượng dự trữ hợp lệ và không âm kho. | Parse JSON, publish trực tiếp lên broker hoặc đọc header. |
| Output adapters | Lưu dữ liệu, inbox/outbox, transaction, gọi broker/API ngoài. | Đưa ORM model hoặc broker SDK ngược vào use case. |
| Composition root | Nối broker listener, consumer adapter, use case và concrete adapters. | Để use case tự tìm dependency qua service locator. |

Consumer có thể chứa **kỹ thuật giao thức**: schema version, message ID, retry count, ack. Nó không chứa quyết định nghiệp vụ như “đơn VIP được ưu tiên”, “thiếu hàng thì thay SKU” hoặc “hủy đơn sau ba lần thất bại”.

## 2. Bắt đầu từ event contract, không bắt đầu từ broker SDK

Giả sử publisher phát event sau khi đơn được tạo:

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

Event contract mô tả sự kiện đã xảy ra, không phải một lệnh tùy ý của broker. Một số nguyên tắc:

- `eventId` ổn định qua retry và redelivery; không tạo ID mới mỗi lần consumer nhận lại cùng event.
- `eventType` và `schemaVersion` xác định ý nghĩa và phiên bản payload.
- `occurredAt` là thời điểm publisher ghi nhận sự kiện; không đồng nghĩa thời điểm consumer xử lý.
- `tenantId` chỉ được tin nếu publisher và đường truyền đã được xác thực/ủy quyền; không tin giá trị payload chỉ vì message đến từ queue.
- `data` chứa dữ liệu cần cho consumer; tránh gửi credential, token, dữ liệu nhạy cảm không cần thiết hoặc toàn bộ entity database.

Application không nên nhận toàn bộ broker envelope nếu chỉ cần một số trường nghiệp vụ. Adapter chuyển event thành command/input phù hợp với use case.

### 2.1. Parse từ `unknown`

Broker SDK thường trả bytes, string hoặc object không có bảo đảm kiểu runtime. Type assertion không xác thực payload:

~~~ts
const event = JSON.parse(message.body) as OrderPlacedV1;
~~~

Đây chỉ là lời khẳng định với compiler. Cần decode và validate cấu trúc trước khi map:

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

Parser kiểm tra shape, kiểu và giới hạn payload. Nó không truy vấn kho hoặc quyết định đơn có được giữ hàng hay không. Ví dụ xác nhận `quantity` là số nguyên dương theo event contract; use case/domain vẫn bảo vệ các invariant của chính nghiệp vụ inventory.

### 2.2. Xử lý schema version

Không âm thầm diễn giải event version mới bằng parser cũ. Có thể:

- Dùng parser riêng cho từng version và map về một application input ổn định.
- Dùng schema registry/contract test để phát hiện publisher-consumer lệch phiên bản.
- Từ chối/quarantine version không hỗ trợ thay vì bỏ qua field bắt buộc.
- Chỉ thêm field optional hoặc thay đổi tương thích theo quy tắc versioning đã thống nhất.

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

Adapter có thể chuyển `OrderPlacedV1` và `OrderPlacedV2` thành cùng `ReserveInventoryInput`. Use case không cần biết publisher đang dùng version nào.

## 3. Định nghĩa input boundary cho use case

Application sở hữu contract mà consumer gọi. Contract chỉ chứa dữ liệu use case cần, không chứa broker message, ack handle, headers hoặc SDK types.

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

Kết quả `rejected` là một quyết định nghiệp vụ đã được xử lý, ví dụ kho không đủ hàng. Nó khác exception do database timeout hoặc broker outage. Consumer có thể ack một kết quả terminal như `reserved`, `rejected` hoặc `duplicate`; các lỗi tạm thời phải được retry theo chính sách vận hành.

## 4. Consumer adapter chỉ chuyển message thành lời gọi use case

Consumer nhận broker message, parse body, map sang input và gọi input boundary. Ack là thao tác broker nên ở adapter.

~~~ts
// adapters/messaging/order-placed-consumer.ts
import type {
  ReserveInventoryInputBoundary,
} from "../../application/inventory/reserve-inventory-contract";
import { parseOrderPlaced } from "./order-placed-parser";

export interface BrokerMessage {
  readonly id: string;
  readonly body: unknown; // Broker decoder đã đổi bytes thành JSON value; payload vẫn chưa đáng tin.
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
      // Chỉ ack sau khi quarantine đã được ghi bền vững.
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

    // Use case đã commit kết quả terminal trước khi ack.
    await message.ack();
  }
}
~~~

Ví dụ này cố ý không có `if (stock < quantity)`, không cập nhật bảng inventory và không publish `InventoryReserved` trực tiếp. Đó là chính sách và orchestration của use case.

Trong broker cụ thể, `BrokerMessage` được bọc từ SDK tương ứng. Với Kafka, ack có thể là commit offset; với queue có visibility lock, ack là complete/delete; với broker hỗ trợ nack, adapter cấu hình requeue/delay. Không đưa các khác biệt này vào application.

### 4.1. Ai quyết định ack, retry và quarantine?

| Tình huống | Use case / adapter | Hành động broker điển hình |
| --- | --- | --- |
| Event hợp lệ, xử lý thành công | Use case trả `reserved`. | Ack sau commit. |
| Event đã xử lý trước đó | Use case trả `duplicate`. | Ack. |
| Thiếu hàng theo business rule | Use case trả `rejected`, có thể ghi kết quả/outbox. | Ack; workflow nghiệp vụ xử lý kết quả từ chối. |
| Payload sai schema/không hỗ trợ | Adapter không gọi use case; gửi quarantine/DLQ bền vững. | Ack sau khi DLQ publish thành công hoặc reject theo broker policy. |
| Database timeout, lock timeout hoặc dependency tạm lỗi | Use case/adapter phát lỗi retryable. | Không ack; retry với backoff. |
| Lỗi lập trình hoặc message độc hại lặp lại | Error boundary/ops policy phân loại, giới hạn retry. | Bounded retry rồi DLQ/alert. |

Đừng bắt mọi exception rồi ack: message có thể mất dù transaction chưa commit. Cũng đừng retry vô hạn một payload không thể parse; nó sẽ chiếm worker và gây poison-message loop.

Nếu `quarantine.publish()` lỗi, không ack message gốc; broker có thể giao lại. Quarantine/DLQ cần idempotency theo source message ID để tránh tạo nhiều bản sao khi publish thành công nhưng ack bị mất.

Quarantine adapter phải áp dụng retention và quyền truy cập chặt; nếu cần lưu payload để replay, mã hóa dữ liệu và redact credential/secret trước khi log hoặc hiển thị cho operator. Không coi DLQ là nơi lưu trữ vô thời hạn cho toàn bộ request tùy ý.

## 5. Use case giữ toàn bộ quyết định nghiệp vụ

Use case nhận input trung lập, kiểm tra preconditions và phối hợp domain với output ports. Ví dụ giữ hàng:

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
      // Giữ aggregate mới nhất cho mỗi SKU nếu event có nhiều dòng cùng SKU.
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

Đây là skeleton thể hiện boundary và thứ tự transaction. Các kiểu `Inventory`, `InventoryOutcomeEvent`, `ReservationIdGenerator` và `EventIdGenerator` thuộc application/domain; implementation cụ thể được inject. Event phát ra có ID mới; `causationId` trỏ về event đầu vào để truy vết quan hệ nhân quả. `Inventory.reserve()` trả aggregate mới (hoặc value result), không lưu database. Use case chỉ gọi `saveMany()` sau khi tất cả dòng được giữ thành công để tránh ghi một phần.

Trong production, `loadMany()` phải khóa các row liên quan hoặc dùng optimistic version/CAS để hai order đồng thời không cùng đọc một lượng tồn kho rồi cùng ghi đè. Cũng cần unique constraint cho reservation theo tenant/order/SKU để một publisher phát hai event ID khác nhau cho cùng một order không giữ hàng hai lần.

Điểm quan trọng:

- Inbox claim, cập nhật inventory và append outbox phải nằm trong **cùng transaction**.
- `claim(eventId)` phải được bảo vệ bằng unique constraint. Nếu event đã commit, lần giao lại trả `duplicate`.
- Business rejection cũng là kết quả terminal; inbox và rejection event được commit để không retry vô hạn cùng một quyết định.
- Lỗi transient ném ra khỏi transaction khiến toàn bộ thay đổi rollback, bao gồm inbox claim; broker có thể retry.
- Không publish trực tiếp lên broker trong transaction database. Outbox relay phát event sau commit.

## 6. Idempotency và delivery at-least-once

Nhiều broker đảm bảo at-least-once: cùng một message có thể được giao nhiều lần. Consumer không nên giả định “mỗi event chỉ chạy một lần”.

### 6.1. Dùng event ID, không dùng delivery ID

`eventId` thuộc event và không đổi khi redelivery. `deliveryTag`, offset hoặc receipt handle thuộc một lần giao của broker; chúng không phải idempotency key nghiệp vụ.

~~~sql
CREATE TABLE processed_messages (
  consumer_name TEXT NOT NULL,
  event_id TEXT NOT NULL,
  processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, event_id)
);
~~~

Unique key `(consumer_name, event_id)` cho phép cùng event được xử lý độc lập bởi hai consumer khác nhau, nhưng chặn lặp trong cùng consumer. Việc claim phải atomic, ví dụ `INSERT ... ON CONFLICT DO NOTHING` và kiểm tra số dòng được insert.

### 6.2. Vì sao chỉ check trước khi làm là chưa đủ?

Luồng sai:

1. Consumer A kiểm tra event chưa tồn tại.
2. Consumer B cũng kiểm tra event chưa tồn tại.
3. Cả hai cùng giữ hàng.
4. Cả hai ghi nhận event đã xử lý.

Check và cập nhật nghiệp vụ phải nằm trong một transaction có unique constraint hoặc cơ chế atomic tương đương. Không dùng cache in-memory hoặc boolean trong process làm nguồn sự thật; nhiều replica không chia sẻ trạng thái đó và process có thể restart.

### 6.3. Ack sau commit

Thứ tự quan trọng:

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

Nếu process crash sau commit nhưng trước ack, broker giao lại; inbox nhận ra duplicate và use case trả `duplicate`, consumer ack. Nếu ack trước commit rồi process crash, event có thể mất vĩnh viễn.

Đây không phải exactly-once delivery. Mục tiêu thực tế là **at-least-once delivery + idempotent processing + atomic local transaction**, tạo hiệu ứng nghiệp vụ một lần trong phạm vi transaction được bảo vệ.

## 7. Outbox: phát event sau khi nghiệp vụ commit

Use case thường vừa cập nhật dữ liệu vừa cần phát event. Nếu commit database trước rồi publish thất bại, trạng thái đã đổi nhưng hệ thống khác không biết. Nếu publish trước rồi transaction rollback, event thông báo điều chưa xảy ra.

Transactional outbox ghi event vào database trong cùng transaction với aggregate:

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

Outbox relay đọc các dòng chưa publish, gửi tới broker và đánh dấu published. Relay cũng có thể publish trùng nếu crash sau gửi nhưng trước khi đánh dấu; consumer downstream vẫn cần idempotency. Outbox giải quyết atomicity giữa **local database state và ý định phát event**, không biến broker thành exactly-once.

Output port `outbox.append()` do application định nghĩa; adapter PostgreSQL ghi bảng; relay là infrastructure process. Use case không import broker publisher SDK. Event trong outbox có ID riêng và lưu `causationId`/correlation ID để nối với message đầu vào.

## 8. Long-running workflow không nằm trong consumer

Một đơn hàng có thể cần nhiều bước: giữ hàng, thanh toán, tạo vận đơn, gửi email. Những bước này kéo dài qua nhiều message và có thể thất bại từng phần. Consumer nên xử lý một message nhanh, gọi một use case và kết thúc invocation.

Đừng giữ một consumer call mở trong nhiều phút để chờ payment, shipment hoặc email. Hãy dùng **process manager/saga** có trạng thái được lưu:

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

Mỗi event đến kích hoạt use case tiếp tục workflow:

- `InventoryReserved` → use case yêu cầu capture payment.
- `PaymentCaptured` → use case yêu cầu tạo shipment.
- `PaymentFailed` → use case bắt đầu compensation giải phóng hàng.

Process manager lưu state/version, kiểm tra event ID và phát command/event qua ports. Compensation là hành động nghiệp vụ mới (refund, release reservation), không phải rollback database của bước đã commit từ lâu. Mỗi bước phải idempotent và có timeout/deadline rõ ràng.

Consumer adapter không cần biết toàn bộ saga. Nó chỉ map event phù hợp sang `ContinueFulfillmentInputBoundary`; use case/process manager quyết định bước tiếp theo.

## 9. Retry, ordering và poison message

### 9.1. Retry có phân loại

| Loại lỗi | Ví dụ | Hành vi |
| --- | --- | --- |
| Payload không hợp lệ | JSON hỏng, thiếu event ID, version không hỗ trợ. | Quarantine/DLQ; không retry vô hạn. |
| Business rejection | Không đủ hàng, order đã đóng. | Use case ghi kết quả nghiệp vụ; ack event. |
| Transient infrastructure | DB failover, timeout, broker dependency tạm lỗi. | Rollback, retry với exponential backoff và jitter. |
| Conflict có thể xử lý | Optimistic version conflict. | Reload/retry có giới hạn hoặc trả conflict theo policy. |
| Bug/contract violation | Null unexpected, mapping sai, invariant bị phá. | Alert, bounded retry rồi DLQ; không âm thầm ack. |

Retry policy thường do broker adapter/configuration thực thi; use case chỉ phân loại business result và để lỗi kỹ thuật được biểu diễn có kiểu. Giới hạn attempts, delay, max delivery age và DLQ phải được quan sát/alert.

### 9.2. Ordering không được mặc định

Broker có thể bảo toàn thứ tự trong một partition/session/key, nhưng không nhất thiết bảo toàn thứ tự toàn hệ thống. Nếu nghiệp vụ cần thứ tự theo aggregate:

- Publisher dùng aggregate ID làm partition/session key.
- Event có sequence/version tăng đơn điệu.
- Use case kiểm tra expected version khi apply event.
- Event đến quá sớm có thể retry/defer; event cũ/đã áp dụng có thể được bỏ qua theo idempotency/version policy.

Không dùng timestamp client làm thứ tự tuyệt đối. Clock skew và event phát trễ có thể khiến thứ tự timestamp khác thứ tự commit.

### 9.3. Quarantine cần đủ thông tin để điều tra

Lưu source message ID, event ID nếu parse được, event type/version, producer identity, reason code, first/last seen, delivery count và correlation ID. Redact payload nhạy cảm; không lưu raw token/secret. Có quy trình replay sau khi sửa schema hoặc code, nhưng replay phải giữ event ID gốc để idempotency hoạt động.

## 10. Bảo mật và tin cậy của message

Broker delivery không tự chứng minh event đúng nghiệp vụ. Cần:

- ACL/topic/queue permission giới hạn producer và consumer theo least privilege.
- Xác thực broker connection bằng workload identity, certificate hoặc credential quản lý an toàn.
- Schema validation và giới hạn kích thước/depth để chống payload bất thường.
- Kiểm tra tenant/resource scope ở application; không tin tenant do producer không được ủy quyền tự khai.
- Nếu event cross-boundary có yêu cầu integrity cao, dùng signature/envelope verification theo contract; quản lý key và replay window ở adapter.
- Không ghi secret, token hoặc dữ liệu cá nhân không cần thiết vào message.

Consumer adapter có thể xác minh producer metadata trước khi gọi use case. Use case vẫn enforce policy nghiệp vụ và tenant scope. Không đưa broker principal object vào domain.

## 11. Kiểm thử theo đúng boundary

### 11.1. Consumer adapter test

Test chứng minh adapter map input, ack sau khi use case hoàn tất và không gọi use case khi payload sai:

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
assert.equal(calls, 1); // Payload sai không gọi use case.
assert.equal(invalidAck, 1);
assert.equal(quarantines, 1);
~~~

Bổ sung các test:

- Sai schema → quarantine một lần, không gọi use case; ack chỉ sau publish quarantine.
- Quarantine publisher lỗi → handler reject/throw, không ack.
- Use case throw transient error → handler không ack để broker retry.
- Use case trả `rejected` hoặc `duplicate` → ack vì đây là terminal result đã commit.
- Ack lỗi sau commit → redelivery không tạo side effect lần hai.

Một test riêng cho retry có thể dùng fake use case ném lỗi database:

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

Broker listener bên ngoài adapter nhận exception và áp dụng retry/backoff đã cấu hình. Test này không giả định mọi broker dùng cùng API nack; nó chỉ chứng minh adapter không ack khi use case chưa trả kết quả terminal.

### 11.2. Use case tests

Dùng fake Unit of Work/ports để kiểm tra:

1. Event mới và đủ hàng → save inventory và append `InventoryReserved`.
2. Event ID đã claim → trả `duplicate`, không gọi domain/save/outbox lần nữa.
3. Không đủ hàng → không save một phần inventory; append rejection event.
4. SKU không tồn tại → kết quả terminal có reason rõ.
5. Inventory repository timeout → transaction rollback, lỗi được propagate để retry.
6. Outbox append thất bại → inventory update và inbox claim rollback cùng nhau.
7. Hai event khác ID cho cùng order/reservation → domain/persistence policy ngăn giữ hàng trùng.

### 11.3. Persistence và broker integration tests

Chạy với database/broker thật hoặc container tương ứng để xác minh:

- Unique constraint trên `(consumer_name, event_id)` ngăn hai worker claim cùng event.
- Inbox, inventory và outbox commit/rollback cùng transaction.
- Crash sau commit trước ack dẫn tới redelivery nhưng không nhân đôi side effect.
- Outbox relay gửi lại được sau crash; downstream consumer idempotent.
- Retry/backoff/DLQ hoạt động sau số lần giao tối đa.
- Schema version cũ/mới được parse đúng và version lạ bị quarantine.
- Partition/session key và sequence xử lý ordering theo aggregate.

Fake broker không chứng minh semantics ack/visibility/offset thực tế. Integration test phải xác minh cách broker cụ thể xử lý redelivery, lock expiry và dead-letter.

### 11.4. Architecture tests

- `adapters/messaging/**` được import application input boundary và broker SDK.
- `application/**` không import broker SDK, message envelope hoặc ack/nack type.
- `domain/**` không import application adapter, database hoặc broker.
- Consumer không import repository implementation/ORM để tự ghi dữ liệu.
- Use case phụ thuộc ports; composition root nối concrete implementations.

## 12. Anti-pattern và checklist review

| Anti-pattern | Hệ quả | Cách sửa |
| --- | --- | --- |
| Consumer chứa toàn bộ nghiệp vụ. | Logic trùng, khó gọi từ entry point khác. | Chuyển policy/orchestration vào use case và domain. |
| Consumer gọi repository trực tiếp. | Bỏ qua application boundary và transaction policy. | Consumer gọi input port; use case gọi output ports. |
| Truyền broker message vào use case. | Application phụ thuộc SDK, headers và ack lifecycle. | Parse/map thành input DTO. |
| Ack trước khi commit. | Crash có thể làm mất event. | Ack sau terminal result và transaction commit. |
| Giả định message chỉ giao một lần. | Redelivery tạo side effect lặp. | Inbox/idempotency atomic với state change. |
| Publish event trực tiếp trong DB transaction. | Event và dữ liệu có thể lệch nhau. | Transactional outbox. |
| Retry mọi lỗi vô hạn. | Poison message làm nghẽn consumer. | Phân loại, backoff, bounded retry và DLQ. |
| Consumer chờ toàn bộ saga. | Giữ worker/lock quá lâu, khó phục hồi. | Process manager lưu trạng thái; mỗi event gọi một use case ngắn. |
| Tin tenant/producer trong payload. | Truy cập chéo tenant hoặc giả mạo event. | Broker ACL/authentication và application scope checks. |
| Dùng delivery tag làm idempotency key. | Mỗi lần redelivery có thể có tag khác. | Dùng event ID ổn định. |

Checklist:

- [ ] Consumer chỉ decode, validate envelope, map input, gọi use case và xử lý broker lifecycle.
- [ ] Use case không nhận broker SDK type hoặc raw message.
- [ ] Application contract do application sở hữu, event version được map ở adapter.
- [ ] Event ID ổn định qua redelivery; schema version được kiểm tra.
- [ ] Tenant/producer được xác thực theo trust boundary.
- [ ] Inbox claim có unique constraint và atomic với state change.
- [ ] Business rejection là kết quả terminal có thể audit/replay theo policy.
- [ ] Ack chỉ xảy ra sau commit; lỗi transient không bị ack nhầm.
- [ ] Quarantine/DLQ được ghi bền vững trước khi ack message lỗi.
- [ ] Outbox append cùng transaction với state change.
- [ ] Outbox relay và downstream consumer đều chịu được duplicate.
- [ ] Retry có backoff, jitter, giới hạn và alert.
- [ ] Ordering/version policy được xác định theo aggregate nếu cần.
- [ ] Long-running workflow có process state và compensation rõ ràng.
- [ ] Tests bao phủ adapter, use case, database/broker semantics và dependency direction.

## Kết luận

Consumer adapter là cổng vào của hệ thống message-driven. Nó xác minh envelope, chuyển event thành input DTO, gọi use case và điều khiển ack/retry/quarantine theo giao thức broker. **Use case mới là nơi điều phối chính sách nghiệp vụ**: kiểm tra preconditions, áp dụng domain behavior, quản lý idempotency và phối hợp repository/outbox qua ports. Domain giữ invariant mà không biết message broker tồn tại.

Với luồng `OrderPlaced`, consumer không tự giữ hàng. Nó gọi `ReserveInventory`; use case claim event trong inbox, tính kết quả qua domain, ghi inventory và outbox trong cùng transaction. Chỉ sau khi transaction commit consumer mới ack. Thiết kế này chịu được redelivery, tách biệt lỗi nghiệp vụ với lỗi hạ tầng và cho phép nhiều loại input adapter dùng chung chính sách. Workflow dài được tiếp tục qua process manager và các use case nhỏ, thay vì biến consumer thành một chương trình nghiệp vụ lớn.
