# Thiết kế hệ thống đặt hàng từ yêu cầu nghiệp vụ tới sơ đồ phụ thuộc

## 1. Bắt đầu từ yêu cầu, không bắt đầu từ framework

Giả sử cần xây dựng chức năng đặt hàng cho một cửa hàng trực tuyến. Khách hàng chọn sản phẩm và số lượng, hệ thống tính tiền theo giá hiện tại, giữ tồn kho, tạo đơn hàng và bắt đầu thanh toán.

Mục tiêu thiết kế là giữ chính sách đặt hàng độc lập với HTTP framework, database và nhà cung cấp thanh toán. Clean Architecture giúp xác định entity, use case, port, adapter và composition root; ta sẽ đi từ yêu cầu đến dependency graph rồi kiểm thử các boundary.

### Yêu cầu nghiệp vụ

| ID | Yêu cầu | Kết quả mong đợi |
| --- | --- | --- |
| R1 | Khách hàng gửi danh sách sản phẩm và số lượng | Server kiểm tra sản phẩm và số lượng |
| R2 | Giá do hệ thống catalog cung cấp | Không tin giá hoặc tổng tiền do client gửi |
| R3 | Đơn hàng phải có ít nhất một dòng; quantity là số nguyên dương | Dữ liệu không hợp lệ bị từ chối |
| R4 | Tất cả dòng trong một đơn dùng cùng currency | Tổng tiền có đơn vị nhất quán |
| R5 | Phải giữ đủ tồn kho trước khi xác nhận tạo đơn | Thiếu hàng thì không tạo đơn |
| R6 | Giá và tên sản phẩm được chụp tại thời điểm đặt | Lịch sử đơn không đổi khi catalog cập nhật |
| R7 | Đơn mới ở trạng thái pending_payment | Chỉ chuyển confirmed sau khi thanh toán thành công |
| R8 | Client retry không được tạo nhiều đơn cho cùng yêu cầu | Dùng idempotency key và unique constraint |
| R9 | Hệ thống phát sự kiện OrderPlaced sau khi lưu đơn | Consumer thanh toán xử lý bất đồng bộ |

### Giả định phạm vi

- Ví dụ dùng một database cho orders, inventory reservation và outbox để có thể commit chúng trong cùng transaction.
- Payment provider là hệ thống bên ngoài, không tham gia transaction database.
- Số tiền lưu bằng đơn vị nhỏ nhất của currency (ví dụ VND đồng hoặc USD cent), không dùng floating point.
- Chính sách thuế, vận chuyển, coupon và hoàn tiền chưa nằm trong lát cắt đầu tiên; có thể bổ sung thành policy/use case riêng.

Các giả định này phải được xác nhận với nghiệp vụ trước khi triển khai thật. Chúng xác định những gì transaction có thể bảo đảm và những gì cần workflow phân tán.

## 2. Chuyển yêu cầu thành use case và tiêu chí chấp nhận

Use case chính là **Place Order**. Actor là khách hàng đã xác thực. Input chứa customer ID từ security context, danh sách product ID/quantity và idempotency key. Client không được quyết định giá, trạng thái thanh toán hoặc tenant/customer identity.

Luồng thành công:

1. Kiểm tra idempotency key đã được dùng chưa.
2. Lấy thông tin sản phẩm có thể bán từ catalog.
3. Tạo order với snapshot tên, đơn giá, quantity và currency.
4. Trong transaction: giữ tồn kho, lưu order và ghi outbox event.
5. Trả order ID cùng trạng thái pending_payment.
6. Worker đọc outbox và bắt đầu thanh toán bằng idempotency key của order.

Tiêu chí chấp nhận:

- Có sản phẩm không tồn tại hoặc không bán được → từ chối, không giữ kho.
- Quantity bằng 0, âm hoặc không nguyên → từ chối.
- Tồn kho không đủ → không có order và không có OrderPlaced event.
- Thành công → order, reservation và outbox record cùng commit.
- Cùng customer + idempotency key được gửi lại → trả về đơn đã tạo, không tạo đơn mới.
- Thanh toán thành công → order chuyển pending_payment sang confirmed.
- Thanh toán thất bại → order chuyển payment_failed và reservation được giải phóng theo workflow.

## 3. Xác định domain model và invariant

Các khái niệm miền chính:

- **Order:** đơn hàng, có trạng thái và tổng tiền.
- **OrderLine:** snapshot sản phẩm, đơn giá và số lượng tại thời điểm đặt.
- **InventoryReservation:** lượng tồn được giữ cho một order.
- **OrderPlaced:** sự kiện thông báo đơn đã được tạo và sẵn sàng xử lý thanh toán.
- **Payment:** kết quả xử lý với nhà cung cấp thanh toán.

Một số invariant quan trọng:

1. Order có ít nhất một OrderLine.
2. Quantity là số nguyên dương.
3. Đơn giá là số nguyên không âm theo minor unit.
4. Các dòng có cùng currency.
5. Tổng tiền bằng tổng line total, tính bằng integer arithmetic.
6. Order mới có trạng thái pending_payment.
7. Chỉ order pending_payment mới được chuyển sang confirmed hoặc payment_failed.
8. Giá và tên sản phẩm được snapshot; không đọc lại catalog để hiển thị lịch sử đơn.

Ví dụ entity:

~~~ts
// src/domain/order.ts
export type OrderStatus =
  | "pending_payment"
  | "confirmed"
  | "payment_failed";

export type OrderLineInput = Readonly<{
  productId: string;
  productName: string;
  unitPriceMinor: number;
  quantity: number;
  currency: string;
}>;

export type OrderLine = OrderLineInput & Readonly<{
  lineTotalMinor: number;
}>;

export class Order {
  private constructor(
    readonly id: string,
    readonly customerId: string,
    readonly idempotencyKey: string,
    readonly lines: readonly OrderLine[],
    readonly totalMinor: number,
    readonly currency: string,
    readonly createdAt: string,
    private currentStatus: OrderStatus,
  ) {}

  static place(input: {
    id: string;
    customerId: string;
    idempotencyKey: string;
    lines: readonly OrderLineInput[];
    createdAt: string;
  }): Order {
    if (input.lines.length === 0) {
      throw new Error("ORDER_REQUIRES_LINES");
    }

    const currency = input.lines[0].currency;
    if (!currency.trim()) {
      throw new Error("INVALID_CURRENCY");
    }
    const seenProducts = new Set<string>();
    let totalMinor = 0;

    const lines = input.lines.map(line => {
      if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
        throw new Error("INVALID_QUANTITY");
      }
      if (
        !Number.isSafeInteger(line.unitPriceMinor) ||
        line.unitPriceMinor < 0
      ) {
        throw new Error("INVALID_UNIT_PRICE");
      }
      if (line.currency !== currency) {
        throw new Error("MIXED_CURRENCY");
      }
      if (seenProducts.has(line.productId)) {
        throw new Error("DUPLICATE_PRODUCT_LINE");
      }
      seenProducts.add(line.productId);

      const lineTotalMinor = line.unitPriceMinor * line.quantity;
      if (!Number.isSafeInteger(lineTotalMinor)) {
        throw new Error("LINE_TOTAL_OVERFLOW");
      }
      totalMinor += lineTotalMinor;
      if (!Number.isSafeInteger(totalMinor)) {
        throw new Error("ORDER_TOTAL_OVERFLOW");
      }
      return { ...line, lineTotalMinor };
    });

    return new Order(
      input.id,
      input.customerId,
      input.idempotencyKey,
      lines,
      totalMinor,
      currency,
      input.createdAt,
      "pending_payment",
    );
  }

  get status(): OrderStatus {
    return this.currentStatus;
  }

  markConfirmed(): void {
    if (this.currentStatus !== "pending_payment") {
      throw new Error("ORDER_NOT_PENDING_PAYMENT");
    }
    this.currentStatus = "confirmed";
  }

  markPaymentFailed(): void {
    if (this.currentStatus !== "pending_payment") {
      throw new Error("ORDER_NOT_PENDING_PAYMENT");
    }
    this.currentStatus = "payment_failed";
  }
}
~~~

Entity tính tổng từ giá do server lấy được và giữ snapshot. Nó không biết catalog API, SQL, payment provider hay HTTP request. Factory `place` tạo trạng thái ban đầu hợp lệ; các transition tiếp theo được bảo vệ bằng method.

## 4. Định nghĩa các port mà use case cần

Application layer sở hữu các abstraction vì PlaceOrder cần các khả năng này:

~~~ts
// src/application/ports/order-ports.ts
import type { Order } from "../../domain/order";

export type ProductSnapshot = Readonly<{
  id: string;
  name: string;
  unitPriceMinor: number;
  currency: string;
  sellable: boolean;
}>;

export type ReservationItem = Readonly<{
  productId: string;
  quantity: number;
}>;

export type OrderPlacedEvent = Readonly<{
  eventId: string;
  eventType: "OrderPlaced";
  orderId: string;
  customerId: string;
  totalMinor: number;
  currency: string;
  occurredAt: string;
}>;

export interface ProductCatalog {
  findForCheckout(productIds: readonly string[]): Promise<readonly ProductSnapshot[]>;
}

export interface Inventory {
  reserve(
    reservationId: string,
    items: readonly ReservationItem[],
  ): Promise<"reserved" | "unavailable">;
  release(reservationId: string): Promise<void>;
}

export interface OrderRepository {
  findById(id: string): Promise<Order | null>;
  findByIdempotencyKey(
    customerId: string,
    key: string,
  ): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

// Adapter map unique constraint violation thành lỗi application ổn định.
export class IdempotencyConflictError extends Error {
  constructor() {
    super("IDEMPOTENCY_KEY_CONFLICT");
  }
}

export interface Outbox {
  append(event: OrderPlacedEvent): Promise<void>;
}

export interface UnitOfWork {
  execute<T>(work: () => Promise<T>): Promise<T>;
}

export interface IdGenerator {
  next(): string;
}

export interface Clock {
  now(): Date;
}

export interface PaymentGateway {
  authorize(input: {
    orderId: string;
    amountMinor: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<"authorized" | "declined">;
}
~~~

`ProductCatalog` chỉ cung cấp dữ liệu cần cho checkout; `Inventory` giữ hàng; `OrderRepository` lưu aggregate; `Outbox` ghi sự kiện; `UnitOfWork` điều phối transaction. Các port không import SQL driver hoặc SDK của nhà cung cấp.

## 5. Viết PlaceOrder use case

Use case kiểm tra idempotency, lấy snapshot sản phẩm, tạo entity rồi điều phối transaction:

~~~ts
// src/application/place-order.ts
import { Order } from "../domain/order";
import { IdempotencyConflictError } from "./ports/order-ports";
import type {
  Clock,
  IdGenerator,
  Inventory,
  OrderRepository,
  Outbox,
  ProductCatalog,
  UnitOfWork,
} from "./ports/order-ports";

export type PlaceOrderResult =
  | { kind: "placed"; orderId: string; totalMinor: number; currency: string }
  | { kind: "already_placed"; orderId: string }
  | { kind: "invalid_request" }
  | { kind: "invalid_product" }
  | { kind: "invalid_currency" }
  | { kind: "out_of_stock" };

export class PlaceOrder {
  constructor(
    private readonly catalog: ProductCatalog,
    private readonly inventory: Inventory,
    private readonly orders: OrderRepository,
    private readonly outbox: Outbox,
    private readonly unitOfWork: UnitOfWork,
    private readonly ids: IdGenerator,
    private readonly clock: Clock,
  ) {}

  async execute(input: {
    customerId: string;
    idempotencyKey: string;
    items: readonly { productId: string; quantity: number }[];
  }): Promise<PlaceOrderResult> {
    if (
      !input.customerId.trim() ||
      !input.idempotencyKey.trim() ||
      input.items.length === 0 ||
      input.items.some(item =>
        !item.productId.trim() ||
        !Number.isSafeInteger(item.quantity) ||
        item.quantity <= 0
      ) ||
      new Set(input.items.map(item => item.productId)).size !== input.items.length
    ) {
      return { kind: "invalid_request" };
    }

    const existing = await this.orders.findByIdempotencyKey(
      input.customerId,
      input.idempotencyKey,
    );
    if (existing) {
      return { kind: "already_placed", orderId: existing.id };
    }

    const productIds = [...new Set(input.items.map(item => item.productId))];
    const products = await this.catalog.findForCheckout(productIds);
    const byId = new Map(products.map(product => [product.id, product]));

    if (
      byId.size !== productIds.length ||
      input.items.some(item => {
        const product = byId.get(item.productId);
        return (
          !product ||
          !product.sellable ||
          !product.name.trim() ||
          !Number.isSafeInteger(product.unitPriceMinor) ||
          product.unitPriceMinor < 0
        );
      })
    ) {
      return { kind: "invalid_product" };
    }
    const currencies = new Set(
      input.items.map(item => byId.get(item.productId)!.currency),
    );
    if (currencies.size !== 1 || ![...currencies][0]?.trim()) {
      return { kind: "invalid_currency" };
    }

    const orderId = this.ids.next();
    const order = Order.place({
      id: orderId,
      customerId: input.customerId,
      idempotencyKey: input.idempotencyKey,
      createdAt: this.clock.now().toISOString(),
      lines: input.items.map(item => {
        const product = byId.get(item.productId)!;
        return {
          productId: product.id,
          productName: product.name,
          unitPriceMinor: product.unitPriceMinor,
          quantity: item.quantity,
          currency: product.currency,
        };
      }),
    });

    const event = {
      eventId: this.ids.next(),
      eventType: "OrderPlaced" as const,
      orderId,
      customerId: input.customerId,
      totalMinor: order.totalMinor,
      currency: order.currency,
      occurredAt: order.createdAt,
    };

    try {
      return await this.unitOfWork.execute<PlaceOrderResult>(async () => {
        const reservation = await this.inventory.reserve(
          order.id,
          order.lines.map(line => ({
            productId: line.productId,
            quantity: line.quantity,
          })),
        );
        if (reservation === "unavailable") {
          return { kind: "out_of_stock" };
        }

        await this.orders.save(order);
        await this.outbox.append(event);
        return {
          kind: "placed",
          orderId: order.id,
          totalMinor: order.totalMinor,
          currency: order.currency,
        };
      });
    } catch (error) {
      if (error instanceof IdempotencyConflictError) {
        const winner = await this.orders.findByIdempotencyKey(
          input.customerId,
          input.idempotencyKey,
        );
        if (winner) {
          return { kind: "already_placed", orderId: winner.id };
        }
      }
      throw error;
    }
  }
}
~~~

Use case không nhận giá từ client. Nếu product không tồn tại hoặc không bán được, không tạo order. Nếu inventory không đủ, use case không lưu order/outbox. Khi thành công, reservation, order và outbox phải cùng transaction trong mô hình database được giả định ở bài này.

### 5.1. Idempotency cần cả kiểm tra ứng dụng lẫn constraint

Việc gọi `findByIdempotencyKey` trước khi tạo đơn xử lý retry thông thường. Hai request đồng thời vẫn có thể cùng đọc “chưa tồn tại”. Database cần unique constraint trên `(customer_id, idempotency_key)`; adapter map lỗi unique thành `IdempotencyConflictError`, transaction rollback reservation và outbox, sau đó use case đọc lại order đã thắng cuộc đua. Không dựa vào lần kiểm tra trước để bảo đảm uniqueness. Trong triển khai đầy đủ, lưu fingerprint của request cùng idempotency key: cùng key nhưng payload khác phải trả conflict, không âm thầm trả một order không tương ứng với yêu cầu mới. Ví dụ code lược bỏ fingerprint để tập trung vào dependency flow.

### 5.2. Ràng buộc persistence bảo vệ invariant đồng thời

Schema cần unique constraint cho idempotency và khóa ngoại để order line không mồ côi:

~~~sql
CREATE TABLE orders (
  id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  status TEXT NOT NULL,
  total_minor BIGINT NOT NULL CHECK (total_minor >= 0),
  currency TEXT NOT NULL,
  UNIQUE (customer_id, idempotency_key)
);

CREATE TABLE order_lines (
  order_id TEXT NOT NULL REFERENCES orders(id),
  product_id TEXT NOT NULL,
  product_name_snapshot TEXT NOT NULL,
  unit_price_minor BIGINT NOT NULL CHECK (unit_price_minor >= 0),
  quantity INTEGER NOT NULL CHECK (quantity > 0),
  line_total_minor BIGINT NOT NULL CHECK (line_total_minor >= 0),
  PRIMARY KEY (order_id, product_id)
);

CREATE TABLE outbox_events (
  event_id TEXT PRIMARY KEY,
  event_type TEXT NOT NULL,
  payload JSONB NOT NULL,
  occurred_at TIMESTAMPTZ NOT NULL,
  published_at TIMESTAMPTZ
);
~~~

Với mỗi SKU, SQL adapter có thể giữ hàng bằng cập nhật có điều kiện:

~~~sql
UPDATE inventory
SET available = available - $2
WHERE product_id = $1
  AND available >= $2;
~~~

Adapter phải xác nhận mỗi SKU cập nhật đúng một dòng. Nếu một dòng không đủ hàng, toàn bộ reservation phải được rollback hoặc quay về savepoint trước khi trả `unavailable`; không để lại phần tồn kho đã giữ dở dang. Khi giữ nhiều SKU, xử lý theo thứ tự product ID nhất quán để giảm nguy cơ deadlock. Order, reservation và outbox được commit trong cùng transaction.

Đây là semantics bắt buộc của port `Inventory.reserve`: kết quả `unavailable` không được để lại bất kỳ phần reservation nào. SQL adapter có thể kiểm tra/khóa tất cả SKU trước khi cập nhật, hoặc dùng savepoint để hoàn tác các cập nhật một phần. Outbox publisher chỉ đọc event đã commit; không gửi message trước khi transaction hoàn tất.

## 6. Adapter và composition root

Các adapter cụ thể triển khai port:

| Port | Adapter ví dụ | Trách nhiệm |
| --- | --- | --- |
| ProductCatalog | SqlProductCatalog hoặc HttpProductCatalog | Lấy snapshot giá/tên và trạng thái bán |
| Inventory | SqlInventory | Giữ số lượng trong transaction |
| OrderRepository | SqlOrderRepository | Lưu aggregate, tìm idempotency key |
| Outbox | SqlOutbox | Ghi event cùng transaction |
| UnitOfWork | SqlUnitOfWork | Mở/commit/rollback transaction |
| PaymentGateway | HttpPaymentGateway | Gọi provider trong worker sau commit |
| IdGenerator/Clock | UuidGenerator/SystemClock | Cung cấp ID và thời gian |

Composition root là nơi duy nhất lắp các implementation:

~~~ts
// src/bootstrap/create-place-order.ts
export function createPlaceOrder(pool: SqlPool) {
  const transactionContext = new SqlTransactionContext(pool);

  // Các adapter dùng chung transaction context để cùng tham gia một transaction.
  const unitOfWork = new SqlUnitOfWork(transactionContext);
  const orders = new SqlOrderRepository(transactionContext);
  const inventory = new SqlInventory(transactionContext);
  const outbox = new SqlOutbox(transactionContext);
  const catalog = new SqlProductCatalog(pool);

  return new PlaceOrder(
    catalog,
    inventory,
    orders,
    outbox,
    unitOfWork,
    new UuidGenerator(),
    new SystemClock(),
  );
}
~~~

`SqlTransactionContext` là abstraction hạ tầng để các adapter lấy đúng connection đang thuộc transaction hiện tại. Nếu mỗi adapter tự mở connection riêng, việc gọi chúng trong callback của UnitOfWork không bảo đảm atomicity. Catalog ở ví dụ đọc trước transaction; nếu giá cần được khóa hoặc xác nhận lại tại thời điểm commit, hãy thêm quote/version và kiểm tra phiên bản trong transaction.

## 7. Sơ đồ phụ thuộc và luồng runtime

### 7.1. Dependency graph

~~~mermaid
flowchart TB
  subgraph Outer["Frameworks, drivers và adapters"]
    HTTP["HTTP Controller"]
    SQL["SQL adapters"]
    OUTBOX["SQL outbox adapter"]
    MSG["Payment message handler"]
    PAY["Payment HTTP adapter"]
    ROOT["Composition root"]
  end
  subgraph Inner["Application và domain"]
    UC["PlaceOrder use case"]
    PORTS["Ports: Catalog, Inventory,<br/>OrderRepository, Outbox, UnitOfWork"]
    PAYMENTUC["ProcessPayment use case"]
    PAYMENTPORT["PaymentGateway port"]
    ENTITY["Order entity"]
  end
  HTTP --> UC
  UC --> PORTS
  UC --> ENTITY
  SQL --> PORTS
  OUTBOX --> PORTS
  MSG --> PAYMENTUC
  PAYMENTUC --> PORTS
  PAYMENTUC --> PAYMENTPORT
  PAY --> PAYMENTPORT
  ROOT --> HTTP
  ROOT --> SQL
  ROOT --> OUTBOX
  ROOT --> MSG
  ROOT --> PAY
  ROOT --> UC
  ROOT --> PAYMENTUC
~~~

Mũi tên là hướng source dependency: adapter phụ thuộc vào port ở phía trong; use case phụ thuộc port và entity; composition root biết các implementation để wiring. Message handler là inbound adapter gọi ProcessPayment; payment HTTP adapter triển khai PaymentGateway port. Payment adapter không được import vào Order entity.

### 7.2. Runtime flow

~~~mermaid
sequenceDiagram
  actor Customer
  participant API as HTTP adapter
  participant UC as PlaceOrder
  participant CAT as ProductCatalog
  participant INV as Inventory
  participant DB as UnitOfWork + SQL
  participant OB as Outbox publisher
  participant PAY as Payment worker
  Customer->>API: POST /orders
  API->>UC: execute(customer, items, idempotencyKey)
  UC->>CAT: findForCheckout(productIds)
  CAT-->>UC: Product snapshots
  UC->>DB: begin transaction
  UC->>INV: reserve(orderId, items)
  UC->>DB: save order + append outbox
  DB-->>UC: commit
  UC-->>API: placed(orderId)
  API-->>Customer: 202 pending_payment
  OB->>PAY: OrderPlaced
  PAY->>PAY: authorize payment (idempotency key)
~~~

Sơ đồ runtime cho biết thứ tự thực thi; dependency graph cho biết module nào được phép import module nào. Không dùng một sơ đồ để thay thế sơ đồ còn lại.

## 8. Xử lý thanh toán và failure boundary

Database transaction không thể atomic với payment provider bên ngoài. Không giữ transaction SQL mở trong lúc chờ HTTP payment API.

Workflow đề xuất:

1. PlaceOrder commit order pending_payment, inventory reservation và OrderPlaced outbox event.
2. Publisher gửi event; có thể retry nên consumer phải idempotent theo event ID/order ID.
3. Payment worker gọi provider với idempotency key ổn định theo order.
4. Nếu thành công, worker cập nhật order sang confirmed và ghi PaymentAuthorized event.
5. Nếu thất bại, worker cập nhật payment_failed, giải phóng reservation và ghi PaymentFailed event.
6. Nếu provider timeout nhưng chưa rõ kết quả, worker tra cứu trạng thái bằng idempotency key trước khi thử lại.

Đây là một **saga/workflow** với bước bù trừ, không phải một transaction phân tán duy nhất. Nếu inventory là một service/database riêng, bước reserve cũng trở thành remote operation và cần reservation token, timeout policy, retry cùng compensation release. Không được giả định rollback SQL có thể hoàn tác side effect đã xảy ra ở hệ thống khác.

## 9. Kiểm thử theo từng boundary

### 9.1. Domain test: tổng tiền và invariant

~~~ts
// test/order.test.ts
import { describe, expect, it } from "vitest";
import { Order } from "../src/domain/order";

describe("Order.place", () => {
  it("tính tổng từ snapshot giá server cung cấp", () => {
    const order = Order.place({
      id: "order-1",
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      createdAt: "2026-12-10T09:00:00.000Z",
      lines: [
        {
          productId: "book-1",
          productName: "Architecture Book",
          unitPriceMinor: 12000,
          quantity: 2,
          currency: "VND",
        },
      ],
    });

    expect(order.totalMinor).toBe(24000);
    expect(order.status).toBe("pending_payment");
    expect(order.lines[0].lineTotalMinor).toBe(24000);
  });

  it("từ chối quantity không dương", () => {
    expect(() => Order.place({
      id: "order-1",
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      createdAt: "2026-12-10T09:00:00.000Z",
      lines: [{
        productId: "book-1",
        productName: "Architecture Book",
        unitPriceMinor: 12000,
        quantity: 0,
        currency: "VND",
      }],
    })).toThrow("INVALID_QUANTITY");
  });

  it("từ chối các dòng khác currency", () => {
    expect(() => Order.place({
      id: "order-1",
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      createdAt: "2026-12-10T09:00:00.000Z",
      lines: [
        {
          productId: "book-1",
          productName: "Book",
          unitPriceMinor: 1000,
          quantity: 1,
          currency: "VND",
        },
        {
          productId: "course-1",
          productName: "Course",
          unitPriceMinor: 2000,
          quantity: 1,
          currency: "USD",
        },
      ],
    })).toThrow("MIXED_CURRENCY");
  });
});
~~~

### 9.2. Use case test: thiếu hàng không tạo order

~~~ts
// test/place-order.test.ts
import { describe, expect, it, vi } from "vitest";
import { Order } from "../src/domain/order";
import { PlaceOrder } from "../src/application/place-order";

describe("PlaceOrder", () => {
  it("giữ hàng, lưu order và ghi OrderPlaced trong use case", async () => {
    const save = vi.fn(async () => {});
    const append = vi.fn(async () => {});
    const reserve = vi.fn(async () => "reserved" as const);
    const next = vi.fn()
      .mockReturnValueOnce("order-1")
      .mockReturnValueOnce("event-1");
    const useCase = new PlaceOrder(
      {
        async findForCheckout() {
          return [{
            id: "book-1",
            name: "Architecture Book",
            unitPriceMinor: 12000,
            currency: "VND",
            sellable: true,
          }];
        },
      },
      { reserve, async release() {} },
      {
        async findById() { return null; },
        async findByIdempotencyKey() { return null; },
        save,
      },
      { append },
      { async execute(work) { return work(); } },
      { next },
      { now: () => new Date("2026-12-10T09:00:00.000Z") },
    );

    await expect(useCase.execute({
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      items: [{ productId: "book-1", quantity: 2 }],
    })).resolves.toEqual({
      kind: "placed",
      orderId: "order-1",
      totalMinor: 24000,
      currency: "VND",
    });

    expect(reserve).toHaveBeenCalledWith("order-1", [
      { productId: "book-1", quantity: 2 },
    ]);
    expect(save).toHaveBeenCalledOnce();
    expect(append).toHaveBeenCalledWith(expect.objectContaining({
      eventId: "event-1",
      eventType: "OrderPlaced",
      orderId: "order-1",
      totalMinor: 24000,
      currency: "VND",
    }));
  });

  it("không lưu order và outbox khi tồn kho không đủ", async () => {
    const save = vi.fn(async () => {});
    const append = vi.fn(async () => {});
    const reserve = vi.fn(async () => "unavailable" as const);
    const useCase = new PlaceOrder(
      {
        async findForCheckout() {
          return [{
            id: "book-1",
            name: "Architecture Book",
            unitPriceMinor: 12000,
            currency: "VND",
            sellable: true,
          }];
        },
      },
      { reserve, async release() {} },
      {
        async findById() { return null; },
        async findByIdempotencyKey() { return null; },
        save,
      },
      { append },
      { async execute(work) { return work(); } },
      { next: (() => {
        let count = 0;
        return () => count++ === 0 ? "order-generated" : "event-generated";
      })() },
      { now: () => new Date("2026-12-10T09:00:00.000Z") },
    );

    await expect(useCase.execute({
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      items: [{ productId: "book-1", quantity: 2 }],
    })).resolves.toEqual({ kind: "out_of_stock" });

    expect(reserve).toHaveBeenCalledOnce();
    expect(save).not.toHaveBeenCalled();
    expect(append).not.toHaveBeenCalled();
  });

  it("trả đơn đã có khi client retry cùng idempotency key", async () => {
    const existingOrder = Order.place({
      id: "order-existing",
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      createdAt: "2026-12-10T08:00:00.000Z",
      lines: [{
        productId: "book-1",
        productName: "Architecture Book",
        unitPriceMinor: 12000,
        quantity: 2,
        currency: "VND",
      }],
    });
    const save = vi.fn();
    const append = vi.fn();
    const useCase = new PlaceOrder(
      { async findForCheckout() { throw new Error("must not load catalog"); } },
      {
        async reserve() { throw new Error("must not reserve"); },
        async release() {},
      },
      {
        async findById() { return null; },
        async findByIdempotencyKey() {
          return existingOrder;
        },
        save,
      },
      { append },
      { async execute(work) { return work(); } },
      { next: () => "unused" },
      { now: () => new Date("2026-12-10T09:00:00.000Z") },
    );

    await expect(useCase.execute({
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      items: [{ productId: "book-1", quantity: 2 }],
    })).resolves.toEqual({
      kind: "already_placed",
      orderId: "order-existing",
    });
    expect(save).not.toHaveBeenCalled();
    expect(append).not.toHaveBeenCalled();
  });
});
~~~

Fake UnitOfWork trong unit test chỉ chạy callback. Nó không chứng minh rollback transaction thật; atomicity phải được kiểm tra bằng integration test với database.

### 9.3. Integration test cần có

Với database test thật, tối thiểu kiểm tra:

1. Reservation thành công, order và outbox cùng commit.
2. Inventory không đủ thì không có order/outbox.
3. Outbox insert lỗi thì order và reservation rollback.
4. Hai request đồng thời mua đơn vị tồn kho cuối cùng: chỉ một request thành công.
5. Unique constraint ngăn hai order cho cùng customer/idempotency key.
6. Consumer nhận lại cùng OrderPlaced event không tạo hai payment.

Ví dụ concurrency test ở mức ý tưởng:

~~~ts
it("chỉ một checkout giữ được đơn vị tồn kho cuối cùng", async () => {
  await seedInventory({ productId: "book-1", available: 1 });

  const results = await Promise.all([
    app.placeOrder.execute(checkoutInput("customer-a", "key-a")),
    app.placeOrder.execute(checkoutInput("customer-b", "key-b")),
  ]);

  expect(results.filter(result => result.kind === "placed")).toHaveLength(1);
  expect(results.filter(result => result.kind === "out_of_stock")).toHaveLength(1);
  expect(await database.availableStock("book-1")).toBe(0);
});
~~~

Test này phải chạy trên database/transaction adapter thật để kiểm tra atomic reservation; hai mock cùng trả về một giá trị không chứng minh concurrency safety.

## 10. Bảng quyết định kiến trúc

| Quyết định | Lý do | Rủi ro nếu đặt sai |
| --- | --- | --- |
| Order tính tổng và bảo vệ state transition | Đây là invariant của đơn hàng | Tổng tiền hoặc trạng thái bị sửa tùy ý |
| PlaceOrder điều phối catalog, inventory, order và outbox | Đây là workflow của actor | Controller/service khác lặp logic |
| Port nằm ở application | Use case sở hữu nhu cầu đối với capability | Core import database SDK |
| SQL adapter triển khai repository/inventory/outbox | Chi tiết persistence ở vòng ngoài | Khó thay database, khó test |
| Composition root lắp adapter | Concrete dependency tập trung một nơi | Wiring rải rác và coupling |
| Outbox cùng transaction | Không mất event khi order đã commit | Order tồn tại nhưng payment workflow không được kích hoạt |
| Payment chạy bất đồng bộ | Provider không nằm trong transaction SQL | Giữ lock lâu hoặc giả định atomicity xuyên hệ thống |

## 11. Trình tự triển khai thực tế

1. Chốt acceptance criteria, trạng thái order và chính sách giá/tồn kho.
2. Viết domain model và unit tests cho invariant.
3. Định nghĩa PlaceOrder input/output và các application ports.
4. Viết use case với fake adapters và kiểm thử nhánh thành công/thất bại.
5. Thiết kế schema, unique constraint, transaction và outbox.
6. Triển khai SQL adapters và integration tests cho atomicity/concurrency.
7. Triển khai HTTP adapter và map kết quả sang status code.
8. Lắp dependencies ở composition root.
9. Thêm outbox publisher, payment worker, retry và idempotency.
10. Thêm architecture tests để bảo vệ dependency direction.

### Checklist review

- Yêu cầu nghiệp vụ và tiêu chí chấp nhận có thể kiểm thử?
- Giá và customer identity có được lấy từ nguồn đáng tin cậy?
- Order có bảo vệ quantity, currency, total và state transition?
- Use case phụ thuộc port thay vì adapter?
- Inventory/order/outbox có cùng transaction theo giả định triển khai?
- Idempotency có unique constraint bảo vệ race condition?
- Payment provider có được xử lý ngoài transaction database?
- Có retry, idempotency và compensation cho workflow bất đồng bộ?
- Có unit, use case, integration và concurrency tests?
- Dependency graph có hướng vào domain/application?

## 12. Bài tập vận dụng

**Tình huống A — Thêm mã giảm giá:** Mã có giới hạn lượt sử dụng và ngày hết hạn. Hãy xác định phần nào thuộc value object/domain policy, port nào cần thêm và cách tránh hai checkout cùng dùng lượt cuối.

**Tình huống B — Inventory là service riêng:** Không còn cùng database với Order. Hãy mô tả reservation token, timeout, retry và compensation khi lưu order thất bại.

**Tình huống C — Đổi payment provider:** Hãy chỉ ra module nào cần thay và những phần nào của domain/use case có thể giữ nguyên.

**Gợi ý:** (A) policy đánh giá điều kiện coupon; coupon repository/usage port và atomic reservation hoặc constraint bảo vệ lượt cuối; (B) inventory reserve/release trở thành bước saga có token và idempotency; (C) thay PaymentGateway adapter và composition-root wiring, giữ domain Order cùng application workflow nếu contract không đổi.

## 13. Kết luận

Thiết kế hệ thống đặt hàng theo Clean Architecture bắt đầu từ yêu cầu và invariant: Order bảo vệ tổng tiền/trạng thái; PlaceOrder điều phối catalog, inventory, repository và outbox; các port thuộc application; adapter triển khai SQL, HTTP và message broker; composition root lắp implementation.

Dependency graph phải hướng vào domain/application, còn runtime workflow phải xử lý rõ transaction, idempotency, retry và side effect. Kiểm thử domain/use case xác nhận quy tắc; integration và concurrency tests xác nhận database thực thi invariant. Khi các boundary này rõ ràng, có thể thay database hoặc payment provider mà không phải viết lại chính sách đặt hàng.
