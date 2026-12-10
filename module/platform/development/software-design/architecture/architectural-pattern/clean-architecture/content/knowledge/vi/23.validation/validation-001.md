# Phân loại kiểm tra cú pháp, điều kiện ứng dụng và invariant của domain

Một API tạo đơn hàng nhận JSON gồm SKU, số lượng và khóa idempotency. Ba câu hỏi khác nhau xuất hiện:

- JSON có đúng cấu trúc và kiểu dữ liệu mà endpoint chấp nhận không?
- Người gọi có quyền tạo đơn trong tenant này, sản phẩm còn được bán và yêu cầu có trùng một thao tác đã xử lý không?
- Đơn hàng có hợp lệ theo quy tắc nghiệp vụ: có ít nhất một dòng, không lặp SKU, số lượng dương và trạng thái chuyển đổi đúng không?

Nếu dồn tất cả vào controller, use case hoặc database, quy tắc sẽ bị trùng lặp, khó kiểm thử và có thể bị bỏ qua khi một đường vào khác (message consumer, CLI, batch job) gọi nghiệp vụ. **Clean Architecture phân loại validation theo trách nhiệm và nguồn sự thật**: input adapter kiểm tra hình dạng dữ liệu bên ngoài; application kiểm tra điều kiện để thực hiện use case; domain bảo vệ invariant luôn phải đúng; persistence adapter/database bảo vệ tính toàn vẹn trước cạnh tranh và lỗi đồng thời.

Bài thuộc chương **Validation** của module Clean Architecture, với mục tiêu tách chính sách nghiệp vụ khỏi UI, database và framework theo Dependency Rule. Ta dùng ví dụ **PlaceOrder** để theo dõi dữ liệu từ HTTP đến use case, domain và database.

Sau bài học, bạn có thể:

- Phân biệt validation cú pháp/shape, application preconditions và domain invariants.
- Chọn đúng tầng chịu trách nhiệm, tránh lặp business rule ở controller.
- Chuẩn hóa input và tạo kiểu dữ liệu có nghĩa trước khi gọi use case.
- Biểu diễn lỗi validation bằng mã ổn định, có đường dẫn trường và không làm lộ dữ liệu nhạy cảm.
- Bảo vệ invariant trong entity/value object kể cả khi không có HTTP request.
- Kết hợp kiểm tra ở application với constraint và concurrency control ở database.
- Viết unit test cho parser, domain, use case và integration test cho persistence.

## 1. Ba loại validation giải quyết ba câu hỏi

| Loại | Câu hỏi | Ví dụ | Nơi sở hữu |
| --- | --- | --- | --- |
| **Cú pháp và cấu trúc (input validation)** | Dữ liệu đầu vào có đọc được và đúng contract biểu diễn không? | JSON hợp lệ, `items` là mảng, `sku` là string, `quantity` là số nguyên an toàn, giới hạn kích thước request. | Input adapter / parser ở ranh giới ngoài. |
| **Điều kiện ứng dụng (application preconditions)** | Use case này có thể và được phép thực hiện trong ngữ cảnh hiện tại không? | Actor có quyền `orders:create`, sản phẩm thuộc tenant và đang bán, khóa idempotency chưa xung đột. | Application/use case, phối hợp qua ports. |
| **Invariant của domain (business invariants)** | Trạng thái nghiệp vụ có luôn hợp lệ theo luật của domain không? | Đơn phải có ít nhất một dòng, SKU không trùng sau chuẩn hóa, số lượng dương, đơn đã hủy không thể xác nhận. | Entity, value object, aggregate hoặc domain service. |

Ba loại có thể cùng kiểm tra một giá trị nhưng vì **lý do khác nhau**. Ví dụ `quantity`:

- Parser xác nhận JSON có trường `quantity` kiểu number và biểu diễn được bằng số nguyên an toàn.
- Use case có thể giới hạn tổng số dòng hoặc kiểm tra hạn mức đặt hàng theo hợp đồng của chức năng.
- `Quantity` value object bảo vệ quy tắc số lượng phải nằm trong miền domain cho phép, bất kể caller là HTTP hay worker.

Database constraint là lớp bảo vệ bổ sung khi dữ liệu được ghi đồng thời hoặc có đường ghi khác; nó không thay thế ba trách nhiệm trên.

## 2. Xác định trust boundary trước khi kiểm tra

Validation bắt đầu từ nơi dữ liệu đi vào hệ thống. HTTP body, query string, message queue, file import và dữ liệu từ đối tác đều là **input chưa đáng tin** cho đến khi được parse và xác minh.

~~~mermaid
flowchart TD
  A["HTTP / Message / CLI input"] --> B["Parse & structural validation"]
  B --> C["Authenticate caller / verify producer"]
  C --> D["Application authorization & preconditions"]
  D --> E["Load scoped resources through ports"]
  E --> F["Domain value objects & entity invariants"]
  F --> G["Persist with constraints / concurrency control"]
  G --> H["Output DTO / presenter"]
~~~

Thứ tự chi tiết giữa authentication và kiểm tra shape có thể khác theo threat model. Thường cần giới hạn kích thước và parse tối thiểu trước khi xử lý; nhưng nên xác thực/ủy quyền trước khi tiết lộ resource existence hoặc trả lỗi chi tiết có thể hỗ trợ enumeration. **Không tra cứu dữ liệu tenant bằng ID do caller tự khai trước khi xác minh actor.**

### 2.1. Không tin kiểu TypeScript từ JSON

`req.body` là dữ liệu runtime. Khai báo:

~~~ts
const input = req.body as PlaceOrderInput;
~~~

chỉ làm compiler tin vào assertion; nó không kiểm tra JSON. Một attacker có thể gửi `quantity: "100"`, `quantity: 1.5`, `items: null` hoặc object có trường bất ngờ. Cần parse từ `unknown` tại adapter.

### 2.2. Mỗi nguồn vào có adapter riêng, cùng một application contract

HTTP controller có thể parse JSON; message consumer parse schema sự kiện; CLI parse arguments. Sau bước chuyển đổi, tất cả gọi cùng input boundary:

~~~text
HTTP JSON ──> HTTP parser ──┐
Queue message -> message parser ─┼─> PlaceOrderInputBoundary
CLI arguments -> CLI parser ────┘
                                      |
                                      v
                               Domain model
~~~

Không đưa `Express.Request`, `KafkaMessage`, raw JSON hoặc framework validator object vào domain. Adapter chuyển dữ liệu ngoài thành kiểu application hiểu.

## 3. Input validation: kiểm tra shape, kiểu và giới hạn giao thức

Parser nên nhận `unknown`, trả về một DTO đã được xác nhận về cấu trúc hoặc danh sách lỗi có đường dẫn. Nó không cần truy vấn database hay quyết định luật nghiệp vụ.

### 3.1. Contract đầu vào

Ví dụ API:

~~~json
{
  "items": [
    { "sku": "sku-101", "quantity": 2 },
    { "sku": "sku-205", "quantity": 1 }
  ],
  "idempotencyKey": "checkout-2026-00017"
}
~~~

Actor/tenant **không nằm trong body**. Authentication adapter tạo actor đã xác minh và truyền riêng. Client không được tự đặt `tenantId`, `customerId` hay `permissions`.

### 3.2. Kết quả parse có kiểu

~~~ts
// adapters/http/place-order-parser.ts
import type {
  PlaceOrderCommand,
} from "../../application/place-order-contract";

export type InputIssue = Readonly<{
  path: string;
  code:
    | "REQUIRED"
    | "INVALID_TYPE"
    | "INVALID_FORMAT"
    | "TOO_LONG"
    | "TOO_MANY_ITEMS"
    | "UNKNOWN_FIELD";
}>;

export type ParseResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly InputIssue[] }>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

export function parsePlaceOrderBody(
  raw: unknown,
): ParseResult<PlaceOrderCommand> {
  if (!isRecord(raw)) {
    return {
      ok: false,
      issues: [{ path: "$", code: "INVALID_TYPE" }],
    };
  }

  const issues: InputIssue[] = [];
  for (const key of Object.keys(raw)) {
    if (key !== "items" && key !== "idempotencyKey") {
      issues.push({ path: key, code: "UNKNOWN_FIELD" });
    }
  }

  const rawItems = raw.items;
  const items: Array<{ skuText: string; quantityNumber: number }> = [];
  if (!Array.isArray(rawItems)) {
    issues.push({ path: "items", code: "INVALID_TYPE" });
  } else if (rawItems.length === 0) {
    issues.push({ path: "items", code: "REQUIRED" });
  } else if (rawItems.length > 50) {
    issues.push({ path: "items", code: "TOO_MANY_ITEMS" });
  } else {
    rawItems.forEach((entry, index) => {
      const path = "items[" + index + "]";
      if (!isRecord(entry)) {
        issues.push({ path, code: "INVALID_TYPE" });
        return;
      }
      for (const key of Object.keys(entry)) {
        if (key !== "sku" && key !== "quantity") {
          issues.push({
            path: path + "." + key,
            code: "UNKNOWN_FIELD",
          });
        }
      }

      if (typeof entry.sku !== "string") {
        issues.push({ path: path + ".sku", code: "INVALID_TYPE" });
      } else if (entry.sku.length > 64) {
        issues.push({ path: path + ".sku", code: "TOO_LONG" });
      } else if (!entry.sku.trim()) {
        issues.push({ path: path + ".sku", code: "REQUIRED" });
      }

      if (typeof entry.quantity !== "number" ||
          !Number.isSafeInteger(entry.quantity)) {
        issues.push({
          path: path + ".quantity",
          code: "INVALID_TYPE",
        });
      }

      if (typeof entry.sku === "string" &&
          entry.sku.trim() &&
          entry.sku.length <= 64 &&
          typeof entry.quantity === "number" &&
          Number.isSafeInteger(entry.quantity)) {
        items.push({
          skuText: entry.sku,
          quantityNumber: entry.quantity,
        });
      }
    });
  }

  const key = raw.idempotencyKey;
  if (typeof key !== "string") {
    issues.push({
      path: "idempotencyKey",
      code: "INVALID_TYPE",
    });
  } else if (key.length > 80) {
    issues.push({
      path: "idempotencyKey",
      code: "TOO_LONG",
    });
  } else if (!/^[A-Za-z0-9._:-]{8,80}$/.test(key)) {
    issues.push({
      path: "idempotencyKey",
      code: "INVALID_FORMAT",
    });
  }

  if (issues.length > 0 || !Array.isArray(rawItems) ||
      items.length !== rawItems.length || typeof key !== "string") {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: {
      items,
      idempotencyKey: key,
    },
  };
}
~~~

Parser kiểm tra:

- Object/array/string/number đúng kiểu runtime.
- Số lượng phần tử và độ dài chuỗi để giới hạn input.
- Số lượng có thể biểu diễn chính xác bằng integer JavaScript.
- Idempotency key có định dạng giao thức được công bố.
- Trường ngoài contract bị từ chối để tránh client gửi nhầm tên hoặc adapter âm thầm bỏ qua dữ liệu.

Giới hạn byte của HTTP body nên được đặt ở web server/reverse proxy **trước khi parse JSON**; giới hạn số item và độ dài field trong parser là lớp kiểm tra tiếp theo. Không chờ parser nhận một payload khổng lồ rồi mới từ chối.

Parser **cố ý không từ chối `quantity = -1` hoặc `quantity = 0`**. Đây là giá trị số nguyên có hình dạng hợp lệ nhưng không hợp lệ theo quy tắc `Quantity` của domain. Sự phân biệt này giúp test và ownership rõ ràng.

Giới hạn `items <= 50` là một giới hạn endpoint để kiểm soát payload/chi phí. Domain aggregate cũng có thể có giới hạn riêng nếu đó là invariant thực sự; nếu hai giới hạn cùng tồn tại, cần đặt tên và thông điệp lỗi khác nhau thay vì vô tình coi giới hạn HTTP là luật phổ quát của domain.

### 3.3. Không chuẩn hóa dữ liệu theo cách làm đổi ý nghĩa

Parser có thể trim khoảng trắng không có ý nghĩa giao thức, nhưng cần xác định rõ:

- SKU có phân biệt hoa thường không? Nếu không, domain `Sku` chịu trách nhiệm canonicalize.
- Email có được chuyển lowercase toàn bộ không? Không phải mọi local-part đều có semantics giống nhau.
- Unicode normalization có được hỗ trợ không? Cần thống nhất cách so sánh và lưu.
- Ngày giờ có bắt buộc timezone/offset không? Không tự đoán timezone từ chuỗi địa phương.
- Tiền có được parse qua floating point không? Không; dùng decimal string/integer minor units.

Normalization là một phần của contract; đừng âm thầm sửa input khiến hai identifier khác nhau trở thành cùng một resource ngoài ý muốn.

## 4. Application validation: điều kiện để thực hiện use case

Application/use case biết **ai đang yêu cầu việc gì, trong ngữ cảnh nào và cần những dependency nào**. Nó không nên lặp lại việc kiểm tra JSON hay phụ thuộc framework validator, nhưng phải enforce quyền và preconditions của use case.

Ví dụ application contract:

~~~ts
// application/place-order-contract.ts
import type { Order } from "../domain/order";

export type VerifiedActor = Readonly<{
  tenantId: string;
  customerId: string;
  permissions: readonly string[];
}>;

// Application sở hữu command DTO; input adapter chỉ parse ra kiểu này.
export type PlaceOrderCommand = Readonly<{
  items: readonly Readonly<{
    skuText: string;
    quantityNumber: number;
  }>[];
  idempotencyKey: string;
}>;

export function fingerprintCommand(
  command: PlaceOrderCommand,
): string {
  // Canonical JSON: object keys/field order are explicit; SKU is normalized.
  return JSON.stringify({
    items: command.items.map((item) => ({
      sku: item.skuText.trim().toUpperCase(),
      quantity: item.quantityNumber,
    })),
  });
}

export type PlaceOrderInput = Readonly<{
  actor: VerifiedActor;
  command: PlaceOrderCommand;
}>;

export type PlaceOrderResult =
  | Readonly<{ ok: true; orderId: string }>
  | Readonly<{
      ok: false;
      code:
        | "FORBIDDEN"
        | "PRODUCT_NOT_AVAILABLE"
        | "IDEMPOTENCY_CONFLICT"
        | "INVALID_ORDER"
        | "CONFLICT";
    }>;

export type CatalogProduct = Readonly<{
  sku: string;
  unitPriceMinor: bigint;
  currency: string;
}>;

export interface ProductCatalog {
  findSellableProducts(
    tenantId: string,
    skuValues: readonly string[],
  ): Promise<readonly CatalogProduct[]>;
}

export interface OrderRepository {
  save(order: Order): Promise<void>;
}

export interface OrderIdGenerator {
  next(): string;
}

export interface Clock {
  nowEpochMs(): number;
}

export class IdempotencyKeyAlreadyClaimed extends Error {}

export interface CompletedOrderLookup {
  findCompleted(
    tenantId: string,
    customerId: string,
    key: string,
  ): Promise<Readonly<{ fingerprint: string; orderId: string }> | null>;
}

export interface IdempotencyStore extends CompletedOrderLookup {
  saveCompleted(input: {
    tenantId: string;
    customerId: string;
    key: string;
    fingerprint: string;
    orderId: string;
  }): Promise<void>;
}

export interface PlaceOrderTransaction {
  readonly orders: OrderRepository;
  readonly idempotency: IdempotencyStore;
}

export interface PlaceOrderUnitOfWork {
  run<T>(
    work: (tx: PlaceOrderTransaction) => Promise<T>,
  ): Promise<T>;
}

export interface PlaceOrderInputBoundary {
  execute(input: PlaceOrderInput): Promise<PlaceOrderResult>;
}
~~~

`CatalogProduct`, `Order` và `Money` là kiểu application/domain được định nghĩa ở vòng trong. Contract không đưa ORM model hoặc HTTP response vào use case.

### 4.1. Những kiểm tra thuộc application

| Điều kiện | Vì sao là application precondition? |
| --- | --- |
| Actor có `orders:create`. | Quyền thực hiện use case phụ thuộc identity/permission của invocation. |
| Sản phẩm tồn tại và được bán trong tenant. | Cần phối hợp truy vấn catalog qua port; use case quyết định cách xử lý khi không có. |
| Idempotency key đã dùng với payload khác. | Là điều kiện của thao tác/use case và lưu dấu qua repository. |
| Customer thuộc tenant và có quyền đặt hàng. | Phụ thuộc actor/resource scope, không phải invariant nội tại của một `Order` mới. |

Dependency tạm không sẵn sàng là **system fault**, không phải validation/precondition của người dùng. Adapter phân loại lỗi kỹ thuật; application có thể ánh xạ sang failure result theo contract, còn lỗi cấu hình hoặc dữ liệu hỏng thường đi qua error boundary nội bộ.

Không có nghĩa mọi precondition đều nằm trong một class interactor lớn. Có thể tách policy/authorization service hoặc application service nhỏ, miễn là ownership rõ và vẫn nằm trong vòng trong.

### 4.2. Use case phối hợp preconditions rồi gọi domain

~~~ts
// application/place-order.ts
import {
  fingerprintCommand,
  IdempotencyKeyAlreadyClaimed,
  type PlaceOrderInputBoundary,
  type PlaceOrderInput,
  type PlaceOrderResult,
  type CompletedOrderLookup,
  type ProductCatalog,
  type PlaceOrderUnitOfWork,
  type OrderIdGenerator,
  type Clock,
} from "./place-order-contract";
import { Order } from "../domain/order";
import { Sku } from "../domain/sku";

export class PlaceOrder implements PlaceOrderInputBoundary {
  constructor(
    private readonly catalog: ProductCatalog,
    private readonly idempotencyLookup: CompletedOrderLookup,
    private readonly uow: PlaceOrderUnitOfWork,
    private readonly ids: OrderIdGenerator,
    private readonly clock: Clock,
  ) {}

  async execute(input: PlaceOrderInput): Promise<PlaceOrderResult> {
    const { actor, command } = input;

    if (!actor.permissions.includes("orders:create")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    // Catalog query theo SKU duy nhất; domain vẫn phát hiện duplicate
    // trong command sau canonicalization.
    const skuValues: string[] = [];
    for (const item of command.items) {
      const sku = Sku.create(item.skuText);
      if (!sku.ok) return { ok: false, code: "INVALID_ORDER" };
      skuValues.push(sku.value.value);
    }
    const uniqueSkuValues = [...new Set(skuValues)];
    const fingerprint = fingerprintCommand(command);
    const previous = await this.idempotencyLookup.findCompleted(
      actor.tenantId,
      actor.customerId,
      command.idempotencyKey,
    );
    if (previous) {
      return previous.fingerprint === fingerprint
        ? { ok: true, orderId: previous.orderId }
        : { ok: false, code: "IDEMPOTENCY_CONFLICT" };
    }

    const products = await this.catalog.findSellableProducts(
      actor.tenantId,
      uniqueSkuValues,
    );
    if (products.length !== uniqueSkuValues.length) {
      return { ok: false, code: "PRODUCT_NOT_AVAILABLE" };
    }

    const orderId = this.ids.next();
    const placed = Order.place({
      id: orderId,
      tenantId: actor.tenantId,
      customerId: actor.customerId,
      items: command.items,
      products,
      nowEpochMs: this.clock.nowEpochMs(),
    });
    if (!placed.ok) {
      return { ok: false, code: "INVALID_ORDER" };
    }

    try {
      return await this.uow.run(async (tx) => {
        const previous = await tx.idempotency.findCompleted(
          actor.tenantId,
          actor.customerId,
          command.idempotencyKey,
        );
        if (previous) {
          return previous.fingerprint === fingerprint
            ? { ok: true as const, orderId: previous.orderId }
            : { ok: false as const, code: "IDEMPOTENCY_CONFLICT" as const };
        }

        await tx.orders.save(placed.value);
        await tx.idempotency.saveCompleted({
          tenantId: actor.tenantId,
          customerId: actor.customerId,
          key: command.idempotencyKey,
          fingerprint,
          orderId,
        });
        return { ok: true as const, orderId };
      });
    } catch (error) {
      if (!(error instanceof IdempotencyKeyAlreadyClaimed)) throw error;
      // Transaction vừa rồi đã rollback; đọc kết quả của request thắng cuộc.
      const previous = await this.uow.run((tx) =>
        tx.idempotency.findCompleted(
          actor.tenantId,
          actor.customerId,
          command.idempotencyKey,
        ),
      );
      if (!previous) throw error;
      return previous.fingerprint === fingerprint
        ? { ok: true, orderId: previous.orderId }
        : { ok: false, code: "IDEMPOTENCY_CONFLICT" };
    }
  }
}
~~~

Đoạn trên minh họa **phân chia trách nhiệm**. Đọc idempotency trước catalog giúp replay của một thao tác đã hoàn tất vẫn trả kết quả cũ ngay cả khi catalog thay đổi; kiểm tra lại trong UoW để xử lý race. `PlaceOrderUnitOfWork` bảo đảm order và idempotency record được lưu cùng transaction. Check-then-insert vẫn có thể race giữa hai transaction; unique constraint trên `(tenant_id, customer_id, idempotency_key)` là lớp bảo vệ cuối. Adapter phải chuyển unique conflict thành tín hiệu có kiểu; application đọc record thắng cuộc để so sánh fingerprint và trả kết quả cũ hoặc `IDEMPOTENCY_CONFLICT`. `fingerprintCommand` tạo biểu diễn JSON ổn định từ các field có nghĩa, không hash raw JSON theo thứ tự key tùy ý.

Ví dụ giữ thứ tự dòng trong fingerprint. Nếu thứ tự dòng không mang ý nghĩa nghiệp vụ, canonicalizer nên sắp xếp theo SKU trước khi serialize; nếu thứ tự là một phần của contract, giữ nguyên. Quyết định này phải thống nhất giữa idempotency lookup và cách domain diễn giải command.

Use case không cần kiểm tra lại `typeof command.items === "object"` nếu boundary contract bảo đảm command đã parse; tuy nhiên ở ranh giới tin cậy khác (internal message/job) vẫn cần adapter/parser riêng. TypeScript type không phải runtime security boundary.

### 4.3. Authorization và validation không phải một thứ

- **Authentication:** xác minh caller/producer là ai.
- **Authorization:** caller có quyền thực hiện hành động trên resource trong ngữ cảnh này không?
- **Input validation:** payload có đúng shape/format không?
- **Domain invariant:** thao tác có giữ trạng thái nghiệp vụ hợp lệ không?

Không map mọi lỗi thành “invalid input”. Token không hợp lệ, thiếu quyền, sản phẩm không tồn tại và số lượng âm có ý nghĩa khác nhau, ảnh hưởng status code, audit và cách xử lý.

## 5. Domain invariants: luôn đúng bất kể đường vào

Domain invariant là điều kiện mà domain model phải bảo vệ **trước và sau mọi hành vi hợp lệ**. Nó không phụ thuộc HTTP, framework hay loại database.

Ví dụ với đơn hàng:

- Đơn phải có ít nhất một dòng.
- SKU sau canonicalization không được trùng trong cùng đơn.
- Quantity phải là số nguyên dương và nằm trong giới hạn nghiệp vụ.
- Đơn chỉ có thể chuyển từ trạng thái được phép sang trạng thái tiếp theo.
- Tổng tiền phải tính từ các dòng hàng với currency/precision nhất quán.

Nếu chỉ kiểm tra các điều kiện này trong controller, một message consumer hoặc script nội bộ có thể tạo aggregate sai.

### 5.1. Value object bảo vệ giá trị đơn lẻ

~~~ts
// domain/result.ts
export type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

// domain/sku.ts
export class Sku {
  private constructor(readonly value: string) {
    Object.freeze(this);
  }

  static create(raw: string): Result<Sku, "INVALID_SKU"> {
    if (typeof raw !== "string") {
      return { ok: false, error: "INVALID_SKU" };
    }
    const canonical = raw.trim().toUpperCase();
    if (!/^[A-Z0-9][A-Z0-9._-]{0,31}$/.test(canonical)) {
      return { ok: false, error: "INVALID_SKU" };
    }
    return { ok: true, value: new Sku(canonical) };
  }
}

// domain/quantity.ts
export class Quantity {
  private constructor(readonly value: number) {
    Object.freeze(this);
  }

  static create(
    raw: number,
  ): Result<Quantity, "INVALID_QUANTITY"> {
    if (typeof raw !== "number" ||
        !Number.isSafeInteger(raw) || raw < 1 || raw > 20) {
      return { ok: false, error: "INVALID_QUANTITY" };
    }
    return { ok: true, value: new Quantity(raw) };
  }
}

// domain/money.ts
export class Money {
  private constructor(
    readonly minorUnits: bigint,
    readonly currency: string,
  ) {
    Object.freeze(this);
  }

  static create(
    minorUnits: bigint,
    currency: string,
  ): Result<Money, "INVALID_MONEY"> {
    if (typeof minorUnits !== "bigint" ||
        typeof currency !== "string" ||
        minorUnits < 0n || !/^[A-Z]{3}$/.test(currency)) {
      return { ok: false, error: "INVALID_MONEY" };
    }
    return {
      ok: true,
      value: new Money(minorUnits, currency),
    };
  }

  add(other: Money): Result<Money, "CURRENCY_MISMATCH"> {
    if (this.currency !== other.currency) {
      return { ok: false, error: "CURRENCY_MISMATCH" };
    }
    return {
      ok: true,
      value: new Money(
        this.minorUnits + other.minorUnits,
        this.currency,
      ),
    };
  }
}
~~~

Các constructor là private để caller không tạo instance bỏ qua validation. `Sku` chuẩn hóa chữ hoa; `Quantity` bảo vệ miền 1–20; `Money` dùng `bigint` minor units để không mất độ chính xác tiền. Trong sản phẩm thật, currency scale và quy tắc làm tròn cần dựa trên currency/domain policy; ví dụ này dùng integer minor units và không chuyển qua floating point.

### 5.2. Entity bảo vệ invariant tổng thể

~~~ts
// domain/order.ts
import { Sku } from "./sku";
import { Quantity } from "./quantity";
import { Money } from "./money";
import type { Result } from "./result";

export type OrderStatus = "PLACED" | "CANCELLED";

export type OrderLine = Readonly<{
  sku: Sku;
  quantity: Quantity;
  unitPrice: Money;
}>;

export class Order {
  private constructor(
    readonly id: string,
    readonly tenantId: string,
    readonly customerId: string,
    readonly lines: readonly OrderLine[],
    readonly total: Money,
    private currentStatus: OrderStatus,
    readonly placedAtEpochMs: number,
  ) {}

  get status(): OrderStatus {
    return this.currentStatus;
  }

  static place(input: {
    id: string;
    tenantId: string;
    customerId: string;
    items: readonly {
      skuText: string;
      quantityNumber: number;
    }[];
    products: readonly {
      sku: string;
      unitPriceMinor: bigint;
      currency: string;
    }[];
    nowEpochMs: number;
  }): Result<Order, string> {
    if (!input || typeof input !== "object" ||
        typeof input.id !== "string" || !input.id.trim() ||
        typeof input.tenantId !== "string" ||
        !input.tenantId.trim() ||
        typeof input.customerId !== "string" ||
        !input.customerId.trim() ||
        !Number.isSafeInteger(input.nowEpochMs) ||
        input.nowEpochMs < 0 ||
        !Array.isArray(input.items) ||
        input.items.length === 0 ||
        !Array.isArray(input.products)) {
      return { ok: false, error: "INVALID_ORDER" };
    }

    const productsBySku = new Map<
      string,
      (typeof input.products)[number]
    >();
    for (const product of input.products) {
      if (!product || typeof product !== "object" ||
          typeof product.sku !== "string" || !product.sku.trim()) {
        return { ok: false, error: "INVALID_PRODUCT_SNAPSHOT" };
      }
      productsBySku.set(
        product.sku.trim().toUpperCase(),
        product,
      );
    }
    const seen = new Set<string>();
    const lines: OrderLine[] = [];
    let total: Money | undefined;

    for (const item of input.items) {
      if (!item || typeof item !== "object") {
        return { ok: false, error: "INVALID_ORDER_LINE" };
      }
      const sku = Sku.create(item.skuText);
      const quantity = Quantity.create(item.quantityNumber);
      if (!sku.ok || !quantity.ok) {
        return { ok: false, error: "INVALID_ORDER_LINE" };
      }
      if (seen.has(sku.value.value)) {
        return { ok: false, error: "DUPLICATE_SKU" };
      }
      seen.add(sku.value.value);

      const product = productsBySku.get(sku.value.value);
      if (!product) {
        return { ok: false, error: "PRODUCT_MISSING" };
      }
      const unitPrice = Money.create(
        product.unitPriceMinor,
        product.currency,
      );
      if (!unitPrice.ok) {
        return { ok: false, error: "INVALID_PRICE" };
      }
      if (total && total.currency !== unitPrice.value.currency) {
        return { ok: false, error: "CURRENCY_MISMATCH" };
      }
      const lineTotal = Money.create(
        unitPrice.value.minorUnits *
          BigInt(quantity.value.value),
        unitPrice.value.currency,
      );
      if (!lineTotal.ok) {
        return { ok: false, error: "INVALID_TOTAL" };
      }
      if (!total) {
        total = lineTotal.value;
      } else {
        const added = total.add(lineTotal.value);
        if (!added.ok) {
          return { ok: false, error: added.error };
        }
        total = added.value;
      }
      lines.push(Object.freeze({
        sku: sku.value,
        quantity: quantity.value,
        unitPrice: unitPrice.value,
      }));
    }

    if (!total) return { ok: false, error: "EMPTY_ORDER" };
    return {
      ok: true,
      value: new Order(
        input.id,
        input.tenantId,
        input.customerId,
        Object.freeze(lines),
        total,
        "PLACED",
        input.nowEpochMs,
      ),
    };
  }

  cancel(): Result<void, "ORDER_NOT_CANCELLABLE"> {
    if (this.currentStatus !== "PLACED") {
      return { ok: false, error: "ORDER_NOT_CANCELLABLE" };
    }
    this.currentStatus = "CANCELLED";
    return { ok: true, value: undefined };
  }
}
~~~

Ví dụ nhấn mạnh nơi bảo vệ invariant; một implementation production còn cần xác thực snapshot khi restore từ database, kiểm soát overflow theo giới hạn domain, và thiết kế immutable aggregate hoặc event/version nếu phù hợp. Không nên tin `products` do client gửi; ở ví dụ nó đến từ catalog port đã được application truy vấn trong tenant scope.

Catalog adapter phải kiểm tra dữ liệu trả về theo contract trước khi tạo `CatalogProduct`, ví dụ giá không âm, currency hợp lệ và SKU mapping không mơ hồ. Domain vẫn kiểm tra lại invariant cần thiết khi tạo order; adapter chịu trách nhiệm chuyển dữ liệu ngoài thành kiểu có nghĩa, domain chịu trách nhiệm bảo vệ trạng thái nghiệp vụ.

### 5.3. Domain không nên biết nguồn lỗi

`Order.place()` không trả HTTP 422, không tạo `ValidationError` của thư viện framework, không đọc database. Nó trả lỗi domain có nghĩa như `DUPLICATE_SKU` hoặc `INVALID_ORDER_LINE`. Presenter/HTTP adapter quyết định mã giao thức; application có thể ánh xạ domain error sang result của use case.

## 6. Phân biệt invariant, precondition và policy theo ngữ cảnh

Có những quy tắc dễ đặt nhầm tầng. Dùng các câu hỏi sau:

1. **Quy tắc có phải luôn đúng với mọi trạng thái hợp lệ của entity/aggregate?** Nếu có, domain.
2. **Quy tắc phụ thuộc actor, quyền, tenant, thời điểm gọi hoặc workflow cụ thể?** Thường application.
3. **Quy tắc chỉ nói request/message có đúng cấu trúc giao thức?** Input adapter.
4. **Quy tắc cần bảo vệ trước hai transaction ghi đồng thời hoặc mọi writer vào DB?** Database constraint/atomic operation bổ sung.

| Quy tắc | Phân loại chính | Ghi chú |
| --- | --- | --- |
| JSON `items` phải là array. | Input shape | HTTP/message parser. |
| Request body không quá giới hạn byte. | Transport/resource protection | HTTP server/gateway trước parse. |
| SKU có dạng/canonicalization hợp lệ. | Value object/domain | Parser chỉ kiểm tra string shape/length. |
| Quantity là integer biểu diễn an toàn. | Input representation | Parser. |
| Quantity từ 1 đến 20. | Domain invariant | `Quantity.create`. |
| Caller có quyền `orders:create`. | Application authorization | Actor đã xác minh. |
| Product đang bán trong tenant. | Application precondition + domain snapshot | Catalog query và policy. |
| Một order không chứa SKU trùng. | Domain invariant | Kiểm tra sau canonicalization. |
| Order đã hủy không thể xác nhận. | Domain state transition | Entity method. |
| Một idempotency key không tạo hai order. | Application protocol + persistence concurrency | Unique constraint/transaction. |
| `order_lines.quantity > 0`. | DB constraint + domain invariant | Defense in depth. |
| Version không đổi giữa đọc và ghi. | Persistence concurrency | Optimistic locking/CAS. |

### 6.1. Quy tắc có thể cần nhiều lớp bảo vệ

Ví dụ số lượng dương:

- `Quantity.create()` bảo vệ mọi code path trong domain.
- Parser bảo đảm giá trị là number nguyên an toàn để tránh input không thể biểu diễn.
- DB `CHECK(quantity > 0)` bảo vệ dữ liệu nếu có script/import hoặc writer khác.

Đây không phải ba bản sao vô nghĩa. Mỗi lớp bảo vệ **một boundary khác nhau**. Điều cần tránh là viết ba implementation không thống nhất, ba message lỗi khác nhau và ba nguồn sự thật về giới hạn.

### 6.2. Không biến mọi precondition thành invariant của entity

`Actor có quyền đặt hàng` không phải invariant nội tại của `Order`: entity có thể được tạo từ migration, event replay hoặc back-office với policy khác. Quyền là điều kiện của **hành động/use case**. Ngược lại, `Order` không có dòng hàng là trạng thái không hợp lệ bất kể actor có quyền hay không; nó thuộc domain.

## 7. Validation trong database và cạnh tranh đồng thời

Application có thể đọc sản phẩm còn bán rồi tạo đơn, nhưng giữa lúc đọc và ghi, dữ liệu có thể thay đổi. Kiểm tra ở application không tự tạo atomicity.

### 7.1. Constraint bảo vệ dữ liệu

Ví dụ schema giản lược:

~~~sql
CREATE TABLE orders (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  customer_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK (
    status IN ('PLACED', 'CANCELLED')
  ),
  version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE order_lines (
  tenant_id TEXT NOT NULL,
  order_id TEXT NOT NULL,
  sku TEXT NOT NULL,
  quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 20),
  PRIMARY KEY (tenant_id, order_id, sku),
  FOREIGN KEY (tenant_id, order_id)
    REFERENCES orders(tenant_id, id)
);
~~~

Primary key `(tenant_id, order_id, sku)` ngăn SKU trùng trong một order; check constraint bảo vệ miền quantity; foreign key ngăn line mồ côi. Domain vẫn phải có invariant tương ứng để đưa ra lỗi nghiệp vụ có ý nghĩa trước khi DB báo constraint violation.

### 7.2. Idempotency cần unique constraint

Hai request đồng thời có thể cùng kiểm tra `findCompleted()` và đều nhận `null`, rồi cùng tạo order. Một check-then-insert không atomic. Cần unique key ở persistence:

~~~sql
CREATE TABLE order_idempotency (
  tenant_id TEXT NOT NULL,
  customer_id TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  request_fingerprint TEXT NOT NULL,
  order_id TEXT NOT NULL,
  PRIMARY KEY (tenant_id, customer_id, idempotency_key)
);
~~~

Trong một transaction, insert record idempotency và order; khi unique conflict, đọc record hiện có và so sánh fingerprint. Cùng key/cùng payload có thể trả kết quả cũ; cùng key/khác payload trả `IDEMPOTENCY_CONFLICT`. Nếu commit mất ACK, request retry cũng cần đối soát theo key.

### 7.3. Optimistic concurrency bảo vệ state transition

Một lệnh đổi trạng thái có thể dùng version:

~~~sql
UPDATE orders
SET status = 'CANCELLED',
    version = version + 1
WHERE tenant_id = $1
  AND id = $2
  AND status = 'PLACED'
  AND version = $3;
~~~

Nếu affected row count bằng 0, state/version đã đổi hoặc resource không còn phù hợp. Adapter trả tín hiệu conflict; application quyết định mapping. Nếu nhiều bảng phải cùng đổi, dùng transaction/UoW trên cùng connection và rollback khi một bước thất bại.

**Không bắt lỗi constraint chung rồi trả `INVALID_INPUT`**: duplicate key có thể là idempotency race, FK failure có thể là data integrity issue, serialization failure có thể là transient abort. Cần phân loại theo constraint/code và ngữ cảnh.

## 8. Biểu diễn lỗi validation và ánh xạ ra giao thức

Lỗi nên có mã ổn định, vị trí và loại lỗi. Tránh đưa raw value, SQL message hoặc token vào response.

### 8.1. Error contract ở input boundary

Ví dụ lỗi parse:

~~~json
{
  "code": "INVALID_INPUT",
  "issues": [
    { "path": "items[0].quantity", "code": "INVALID_TYPE" },
    { "path": "items[1].sku", "code": "REQUIRED" }
  ]
}
~~~

Lỗi domain/application sau khi parse có thể có contract khác:

~~~json
{
  "code": "INVALID_ORDER",
  "reason": "DUPLICATE_SKU"
}
~~~

Không nhất thiết công khai toàn bộ internal domain code. Chọn mức chi tiết phù hợp security/product; nhưng trong logs/telemetry nội bộ cần giữ correlation ID và nguyên nhân đã phân loại.

### 8.2. HTTP mapping là trách nhiệm presenter/controller

| Kết quả | HTTP mapping thường dùng | Ghi chú |
| --- | ---: | --- |
| JSON/shape sai | 400 | Một số API dùng 422; cần nhất quán contract. |
| Token thiếu/không hợp lệ | 401 | Authentication failure. |
| Actor xác thực nhưng thiếu quyền | 403 | Authorization failure. |
| Resource không tồn tại/không thuộc scope | 404 | Có thể dùng để tránh resource enumeration. |
| Domain state conflict | 409 hoặc 422 | Chọn theo semantics API. |
| Dependency unavailable | 503 | Lỗi hạ tầng tạm thời. |
| Lỗi nội bộ/DB corruption | 500 | Không trả raw exception. |

Đây là convention, không phải luật bắt buộc duy nhất. Application trả result trung lập; controller không ép domain biết HTTP status.

### 8.3. Expected invalid input khác system fault

- Sai kiểu `quantity` là lỗi input có thể dự đoán.
- Quantity âm là lỗi domain có thể dự đoán.
- Thiếu quyền là kết quả authorization.
- DB timeout là dependency fault.
- Row database sai schema/enum là lỗi integrity hoặc mapping.

Có thể dùng `Result` cho lỗi dự kiến và exception cho fault bất ngờ/không thể tiếp tục. Nếu dùng exception cho domain rejection, dùng typed exception và bắt tại application boundary; đừng dùng exception chung cho mọi validation rồi nuốt thành `INVALID_INPUT`.

## 9. Kiểm thử từng tầng

Một bộ test tốt chứng minh đúng ownership: parser test shape; domain test invariant; use case test precondition/orchestration; adapter integration test constraint và race.

### 9.1. Parser tests: kiểm tra representation, không quyết định business rule

~~~ts
import { strict as assert } from "node:assert";
import { parsePlaceOrderBody } from "./place-order-parser";

const valid = {
  items: [{ sku: "sku-101", quantity: 2 }],
  idempotencyKey: "checkout-2026-00017",
};

const parsed = parsePlaceOrderBody(valid);
assert.equal(parsed.ok, true);

assert.equal(
  parsePlaceOrderBody({
    ...valid,
    items: [{ sku: "sku-101", quantity: "2" }],
  }).ok,
  false,
);

assert.equal(
  parsePlaceOrderBody({
    ...valid,
    items: [{ sku: "sku-101", quantity: 1.5 }],
  }).ok,
  false,
);

assert.equal(
  parsePlaceOrderBody({
    ...valid,
    items: [{ sku: "sku-101", quantity: -1 }],
  }).ok,
  true,
); // Số nguyên đúng representation; domain sẽ từ chối.

assert.equal(
  parsePlaceOrderBody({
    ...valid,
    tenantId: "TENANT-FROM-CLIENT",
  }).ok,
  false,
); // Không nhận identity trong body.
~~~

Test cuối đảm bảo caller không tự khai tenant. Parser không thay authentication adapter; request actor vẫn được xác minh riêng.

### 9.2. Domain tests: invariant luôn được giữ

~~~ts
import { strict as assert } from "node:assert";
import { Quantity } from "./quantity";
import { Sku } from "./sku";

assert.equal(Quantity.create(1).ok, true);
assert.equal(Quantity.create(20).ok, true);
assert.equal(Quantity.create(0).ok, false);
assert.equal(Quantity.create(-1).ok, false);
assert.equal(Quantity.create(1.5).ok, false);
assert.equal(Quantity.create(21).ok, false);

const sku = Sku.create(" sku-101 ");
assert.equal(sku.ok, true);
if (sku.ok) assert.equal(sku.value.value, "SKU-101");

assert.equal(Sku.create("bad sku").ok, false);
~~~

Test trực tiếp aggregate:

~~~ts
import { strict as assert } from "node:assert";
import { Order } from "./order";

const base = {
  id: "ORDER-1",
  tenantId: "TENANT-1",
  customerId: "CUSTOMER-1",
  items: [{ skuText: "sku-a", quantityNumber: 2 }],
  products: [{
    sku: "SKU-A",
    unitPriceMinor: 15000n,
    currency: "VND",
  }],
  nowEpochMs: 1_700_000_000_000,
};

const created = Order.place(base);
assert.equal(created.ok, true);
if (created.ok) {
  assert.equal(created.value.total.minorUnits, 30000n);
  assert.equal(created.value.status, "PLACED");
  assert.equal(created.value.cancel().ok, true);
  assert.equal(created.value.status, "CANCELLED");
  assert.equal(created.value.cancel().ok, false);
}

const duplicate = Order.place({
  ...base,
  items: [
    { skuText: "sku-a", quantityNumber: 1 },
    { skuText: "SKU-A", quantityNumber: 1 },
  ],
});
assert.deepEqual(duplicate, {
  ok: false,
  error: "DUPLICATE_SKU",
});
~~~

Domain test không cần HTTP server, DB hoặc framework. Các case này chứng minh duplicate được phát hiện **sau canonicalization**, tiền được tính bằng integer minor units và state transition được entity bảo vệ.

### 9.3. Application tests: quyền và preconditions

~~~ts
import { strict as assert } from "node:assert";
import { PlaceOrder } from "./place-order";
import type {
  CompletedOrderLookup,
  PlaceOrderCommand,
  PlaceOrderTransaction,
  PlaceOrderUnitOfWork,
} from "./place-order-contract";

let catalogCalls = 0;
const catalog = {
  async findSellableProducts() {
    catalogCalls++;
    return [];
  },
};
const fakeUow: PlaceOrderUnitOfWork = {
  async run<T>(
    _work: (tx: PlaceOrderTransaction) => Promise<T>,
  ): Promise<T> {
    throw new Error("Không được gọi UoW khi actor thiếu quyền");
  },
};
const fakeIdempotencyLookup: CompletedOrderLookup = {
  async findCompleted() {
    return null;
  },
};
const validCommand: PlaceOrderCommand = {
  items: [{ skuText: "SKU-101", quantityNumber: 1 }],
  idempotencyKey: "checkout-2026-00017",
};
const useCase = new PlaceOrder(
  catalog,
  fakeIdempotencyLookup,
  fakeUow,
  { next: () => "ORDER-TEST" },
  { nowEpochMs: () => 1_700_000_000_000 },
);

const denied = await useCase.execute({
  actor: {
    tenantId: "T-1",
    customerId: "C-1",
    permissions: [],
  },
  command: validCommand,
});
assert.deepEqual(denied, { ok: false, code: "FORBIDDEN" });
assert.equal(catalogCalls, 0);
~~~

Thêm test cho:

- Product không thuộc tenant/không bán được → `PRODUCT_NOT_AVAILABLE`.
- Idempotency key cùng payload → trả order cũ, không tạo mới.
- Idempotency key khác payload → `IDEMPOTENCY_CONFLICT`.
- Domain từ chối duplicate SKU/quantity → `INVALID_ORDER`.
- Catalog timeout → lỗi dependency được phân loại, không biến thành product không tồn tại.
- Hai request đồng thời dùng cùng key → persistence đảm bảo một kết quả duy nhất.

### 9.4. Persistence integration tests

Chạy trên DB/schema tương ứng để xác minh:

1. Insert quantity 0 hoặc 21 bị check constraint từ chối.
2. Hai line cùng `(tenant, order, sku)` bị unique constraint từ chối.
3. FK ngăn order line không có parent.
4. Hai request insert cùng idempotency key chỉ tạo một record/order.
5. Optimistic update chỉ cho một transaction đổi cùng version.
6. Tenant ID giống order ID ở tenant khác không đọc/ghi chéo scope.
7. Lỗi sau một write làm toàn transaction rollback.

Fake repository không chứng minh constraint, isolation hoặc transaction behavior của database thật. Ngược lại, DB integration test cũng không thay domain unit test; nó không phải nơi duy nhất xác minh luật nghiệp vụ.

## 10. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Controller kiểm tra mọi business rule. | Worker/CLI có thể bỏ qua controller; rule bị trùng. | Shape ở adapter, policy ở application, invariant ở domain. |
| Chỉ dùng TypeScript type assertion. | Type compile-time không xác minh runtime JSON. | Parse `unknown` ở boundary. |
| Entity chỉ có public setters. | Caller có thể tạo trạng thái sai mà không gọi hành vi domain. | Private constructor/factory và methods bảo vệ invariant. |
| Application tự tính mọi invariant. | Domain bị bypass bởi đường gọi khác. | Đưa luật luôn đúng vào entity/value object/domain service. |
| Domain gọi database để validate. | Domain phụ thuộc infrastructure và dễ race. | Application load data qua port; domain quyết định trên snapshot/arguments. |
| Dùng DB constraint thay domain model. | DB báo lỗi kỹ thuật, không diễn đạt policy/behavior. | Domain kiểm tra trước; DB constraint bảo vệ persistence. |
| Chỉ `SELECT` rồi mới `INSERT` idempotency. | Hai request có thể cùng qua check. | Unique constraint/transaction và xử lý conflict. |
| Catch mọi exception thành `INVALID_INPUT`. | Che outage, bug, corruption và cấu hình sai. | Phân loại expected rejection và system fault. |
| Trả raw SQL/validation exception. | Rò cấu trúc nội bộ hoặc dữ liệu nhạy cảm. | Error code ổn định, presenter mapping và safe logging. |
| Validate lại cùng một rule ở nhiều tầng nhưng khác giới hạn. | Hành vi không nhất quán. | Chỉ rõ mỗi lớp bảo vệ boundary nào và nguồn sự thật. |

## 11. Lộ trình refactor validation trong Clean Architecture

1. **Liệt kê các rule hiện có** trong controller, DTO decorator, use case, entity, repository và database.
2. **Phân loại từng rule**: representation/transport, actor/use-case precondition, invariant, persistence/concurrency.
3. **Viết test hiện trạng** cho các trường hợp hợp lệ và không hợp lệ quan trọng.
4. **Tạo parser ở input adapter** nhận `unknown`, giới hạn payload và trả issue có path/code.
5. **Tạo command DTO** không chứa HTTP request, raw token hoặc framework type.
6. **Xác minh actor tại authentication adapter**, truyền `VerifiedActor` riêng, không nhận identity từ body.
7. **Chuyển authorization/precondition vào application** và biểu diễn bằng result/typed failure.
8. **Tạo value object/entity factory** để bảo vệ invariant trong mọi đường gọi.
9. **Giữ application orchestration qua ports**, không cho domain truy vấn DB.
10. **Thêm DB constraints và atomic concurrency control** cho invariant cần bảo vệ trước writer/race.
11. **Thiết kế error mapping** từ parser/application/domain/adapter sang protocol, không làm lộ raw details.
12. **Kiểm thử từng boundary** bằng unit tests và integration tests tương ứng.
13. **Xóa logic trùng lặp** sau khi xác nhận các đường vào đều gọi cùng application/domain contract.

## 12. Checklist review

- [ ] Mọi input ngoài được parse từ `unknown` tại adapter.
- [ ] Có giới hạn request/body/array/string để chống payload quá lớn.
- [ ] Parser kiểm tra kiểu, shape, format và representation; không chứa SQL/business workflow.
- [ ] Không dùng type assertion như một cách thay runtime validation.
- [ ] Actor/tenant/permission đến từ nguồn đã xác minh, không từ body/query do caller tự khai.
- [ ] Application kiểm tra authorization và preconditions phụ thuộc actor/use case.
- [ ] Resource lookup có tenant scope và tránh lộ resource enumeration khi cần.
- [ ] Domain value object/factory bảo vệ miền giá trị hợp lệ.
- [ ] Entity/aggregate bảo vệ state transition và invariant tổng thể.
- [ ] Domain không import HTTP/framework/ORM hoặc đọc database trực tiếp.
- [ ] Rule được định nghĩa một nguồn sự thật; các lớp khác chỉ bảo vệ boundary/concurrency phù hợp.
- [ ] Tiền, thời gian, số nguyên và Unicode được parse/normalize không mất nghĩa.
- [ ] Database có constraint cho tính toàn vẹn cần bảo vệ trước mọi writer.
- [ ] Idempotency và concurrency được bảo vệ bằng unique constraint/transaction hoặc cơ chế atomic.
- [ ] Lỗi validation có code/path ổn định, không chứa raw secret/PII.
- [ ] Expected business rejection khác infrastructure fault và programming error.
- [ ] HTTP status mapping nằm ở adapter/presenter, không trong domain.
- [ ] Parser, domain, application và persistence có tests đúng trách nhiệm.
- [ ] Có integration test cho constraint, race và rollback quan trọng.
- [ ] Có architecture test bảo vệ Dependency Rule.

## Kết luận

Validation trong Clean Architecture không phải một hàm `validate()` duy nhất. **Input adapter** bảo đảm dữ liệu có cấu trúc và biểu diễn đúng contract; **application** bảo đảm actor, quyền, resource và điều kiện thực hiện use case phù hợp; **domain** bảo vệ invariant để mọi trạng thái và hành vi nghiệp vụ luôn hợp lệ. **Database** bổ sung constraint và concurrency control để các invariant không bị phá bởi writer khác hoặc hai thao tác đồng thời.

Với `PlaceOrder`, parser xác nhận JSON và giới hạn payload; use case kiểm tra quyền tạo đơn, sản phẩm trong tenant và idempotency; `Sku`, `Quantity`, `Money` và `Order` bảo vệ quy tắc nghiệp vụ; database bảo vệ unique key, foreign key và version. Các tầng phối hợp nhưng không thay thế trách nhiệm của nhau. Khi lỗi có mã rõ ràng và được kiểm thử tại đúng boundary, hệ thống dễ thay framework, database hoặc cách tiếp nhận request mà vẫn giữ nguyên chính sách nghiệp vụ.
