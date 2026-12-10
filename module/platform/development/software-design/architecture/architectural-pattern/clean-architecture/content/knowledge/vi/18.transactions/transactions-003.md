# Triển khai unit of work hoặc transaction port khi ứng dụng cần điều khiển giao dịch

Một khách đã đặt đơn hàng gồm ba sản phẩm. Khi khách yêu cầu **giữ hàng**, hệ thống phải bảo đảm rằng các sản phẩm được giữ đủ số lượng, trạng thái đơn đổi sang **RESERVED** và một bản ghi sự kiện **OrderStockReserved** được lưu để công việc giao hàng tiếp tục. Nếu giữ hàng thứ nhất thành công nhưng hàng thứ hai hết, không được để lại phần hàng đã giữ. Nếu cập nhật trạng thái đơn thành công nhưng chưa lưu sự kiện, worker phía sau có thể không bao giờ biết đơn đã sẵn sàng.

Đây là bài toán về **ranh giới giao dịch (transaction boundary)**: một nhóm thay đổi phải được **commit cùng nhau hoặc rollback cùng nhau**. Viết `BEGIN`/`COMMIT` trực tiếp trong use case có thể giải quyết trước mắt, nhưng sẽ khiến chính sách ứng dụng phụ thuộc SQL driver và connection. Ngược lại, để mỗi repository tự mở transaction riêng khiến nhiều lời gọi ghi **không nằm trong cùng giao dịch**, dù tất cả đều có phương thức `save()`.

Trong **Clean Architecture**, use case biết **mục tiêu nhất quán cần đạt** và khi nào các thay đổi phải được gộp nguyên tử. Application có thể định nghĩa **Unit of Work (UoW)** hoặc **transaction port** để diễn đạt yêu cầu ấy bằng hợp đồng độc lập công nghệ. Persistence adapter hiện thực giao dịch bằng connection, transaction manager, SQL/ORM, lock và cơ chế isolation. **Dependency Rule** bảo đảm entity/use case không import `Prisma.TransactionClient`, `EntityManager`, `Connection` hoặc exception của driver.

Bài thuộc chương **Giao dịch** của module Clean Architecture: áp dụng Dependency Rule để tách chính sách nghiệp vụ khỏi giao diện, database và framework, thiết kế entity, use case, boundary, adapter và composition root, rồi kiểm thử tính đúng của phụ thuộc.

Sau bài học, bạn có thể:

- Giải thích **atomicity**, **consistency**, **isolation**, **durability** và giới hạn của ACID trong phạm vi một database.
- Phân biệt transaction của **một repository** với transaction bao trùm **một mục tiêu ứng dụng** cần nhiều thay đổi.
- Chọn giữa **atomic operation port**, **Unit of Work callback port** và transaction management ở adapter.
- Thiết kế UoW do application sở hữu, với các repository được **ràng buộc cùng transaction** và không làm lộ driver.
- Hiểu quy tắc quan trọng: callback **resolve thì UoW có thể commit**, callback **throw thì rollback**; tránh trả `Result.failure` sau khi đã ghi.
- Xây dựng use case giữ tồn kho + cập nhật đơn + ghi **transactional outbox** theo một giao dịch.
- Xử lý cạnh tranh, version, conditional update, deadlock, timeout, trạng thái commit chưa chắc chắn và idempotency.
- Viết unit, contract, concurrency và integration test để chứng minh rollback thật, không chỉ mock phương thức `begin`/`commit`.

## 1. Vấn đề xuất phát từ một use case, không phải từ câu lệnh BEGIN

Giả sử `ReserveOrderStock` cần thực hiện:

1. Kiểm tra actor được quyền giữ hàng cho đơn thuộc tenant của mình.
2. Đọc đơn và các dòng hàng.
3. Xác nhận đơn còn ở trạng thái có thể giữ hàng.
4. Giữ tồn kho theo từng mã SKU.
5. Đánh dấu đơn đã được giữ hàng nếu version còn khớp.
6. Ghi một sự kiện outbox để worker tiếp tục quy trình fulfillment.
7. Chỉ trả **RESERVED** khi toàn bộ thay đổi trong database đã commit.

Nếu bước 4 thay đổi tồn kho của ba SKU nhưng bước 5 thất bại, hệ thống phải **trả lại thay đổi tồn kho**. Nếu bước 6 thất bại, cả tồn kho và trạng thái đơn phải rollback. Nếu bước 7 trả thành công trước commit, API có thể báo “đã giữ” dù database rollback sau đó.

### 1.1. Ba cách tổ chức dễ gặp

| Cách làm | Khi nào có thể đúng? | Rủi ro |
| --- | --- | --- |
| Mỗi repository tự mở/commit transaction riêng. | Một thao tác độc lập, không cần kết hợp với thay đổi khác. | Khi nhiều repository tham gia một use case, không có atomicity chung. |
| Use case gọi trực tiếp `db.transaction(...)` của ORM. | Có thể nhanh trong prototype; không lý tưởng với Dependency Rule. | Application import ORM concrete, khó fake/test/đổi driver. |
| Use case gọi `UnitOfWork.run(tx => ...)` qua port. | Khi application cần điều khiển **phạm vi nguyên tử** của nhiều capability. | Phải thiết kế commit/rollback, scope và lỗi rõ; không được dùng làm “SQL escape hatch”. |

**Transaction không phải mục tiêu tự thân.** Nó là cơ chế bảo vệ một **bất biến xuyên nhiều thay đổi**. Trước khi tạo abstraction, hãy viết rõ điều gì phải xảy ra cùng nhau và điều gì không thể nằm trong một database transaction.

### 1.2. Tính chất ACID cần hiểu đúng

| Tính chất | Ý nghĩa thực tế trong bài | Điều không tự được bảo đảm |
| --- | --- | --- |
| **Atomicity** | Giữ SKU A, SKU B, đổi trạng thái đơn và chèn outbox commit cùng nhau hoặc rollback cùng nhau. | Gửi email/HTTP đến hệ thống khác không tự rollback cùng DB. |
| **Consistency** | Constraint và quy tắc ứng dụng giữ trạng thái hợp lệ từ trước đến sau giao dịch. | Database không tự biết mọi bất biến nghiệp vụ nếu code/schema không diễn đạt chúng. |
| **Isolation** | Các transaction concurrent không quan sát trạng thái trung gian theo mức isolation đã chọn. | Không phải mọi isolation level đều chặn mọi dạng race; cần kiểm tra từng invariant. |
| **Durability** | Sau khi DB xác nhận commit thành công, thay đổi được lưu theo bảo đảm của hệ DB. | Client luôn nhận được ACK; network có thể đứt sau khi commit. |

ACID thuộc về **hệ thống lưu trữ và phạm vi transaction cụ thể**, không mở rộng mặc nhiên sang broker, payment provider hoặc nhiều service độc lập.

## 2. Phân biệt Unit of Work, transaction port và atomic operation port

**Unit of Work** gom những thay đổi thuộc **một đơn vị công việc** và điều phối commit/rollback nhất quán. Trong nhiều ORM, UoW còn theo dõi entity đã thay đổi và flush một lần. Trong Clean Architecture, điều đáng chú ý là **hợp đồng nguyên tử** chứ không phải bắt buộc bắt chước API change tracker của ORM.

### 2.1. Atomic operation port: hợp đồng nhỏ, có nghĩa nghiệp vụ

Nếu một use case cần đúng **một hành động nguyên tử**, có thể định nghĩa:

~~~ts
// Application-owned output port.
export interface OrderReservationGateway {
  reserveOrderAndStock(
    command: ReserveOrderCommand,
  ): Promise<
    | { kind: "RESERVED"; newVersion: number }
    | { kind: "INSUFFICIENT_STOCK" }
    | { kind: "CONFLICT" }
  >;
}
~~~

Adapter triển khai transaction **bên trong một phương thức**. Ưu điểm: use case không cần điều khiển nhiều repository. Nhược điểm: phương thức có thể mang toàn bộ điều phối nghiệp vụ vào persistence adapter nếu mở rộng thiếu kiểm soát.

**Dùng khi:** thao tác cụ thể có thể mô tả đầy đủ bằng một port mà adapter chỉ thực hiện **bảo đảm kỹ thuật**; chính sách đã được domain/application quyết định. Không gộp toàn bộ luật tính giá, quyền hoặc quyết định workflow vào một stored procedure rồi gọi đó là Clean Architecture.

### 2.2. Unit of Work callback port: application sở hữu phạm vi giao dịch

~~~ts
// Application-owned port.
export interface ReservationUnitOfWork {
  run<T>(
    work: (scope: ReservationTxScope) => Promise<T>,
  ): Promise<T>;
}
~~~

Trong callback, application sử dụng **các port repository/gateway scoped** để đọc, áp domain policy, rồi ghi. Adapter giữ một database transaction cho mọi thao tác được gọi trong callback. `run()` chỉ resolve **sau commit thành công**, reject khi callback throw hoặc commit không thành công.

**Dùng khi:** use case phải kết hợp nhiều repository và kết quả trung gian ảnh hưởng đến quyết định tiếp theo, hoặc cần bảo đảm outbox/ledger/state nhất quán và quan hệ ấy không nên ẩn trong một phương thức SQL duy nhất.

### 2.3. “Transaction port” không nhất thiết phải có các phương thức `begin()/commit()/rollback()`

Một interface kiểu:

~~~ts
interface LeakyTransactionPort {
  begin(): Promise<void>;
  commit(): Promise<void>;
  rollback(): Promise<void>;
}
~~~

chưa diễn đạt **repository nào dùng chung transaction**, ai sở hữu connection và ai cleanup khi exception xảy ra. Nó có thể buộc use case `try/catch/finally` mọi nơi, dễ quên rollback hoặc trả success trước commit.

Callback `run(work)` thường an toàn hơn vì adapter **sở hữu vòng đời**:

- Mở transaction.
- Tạo scoped ports dùng đúng connection.
- Gọi callback và đợi hoàn tất.
- Commit nếu callback resolve và không có quy tắc rollback khác.
- Rollback nếu callback throw.
- Giải phóng connection trong `finally`.

Một API begin/commit trực tiếp **có thể hợp lệ** khi có lý do cụ thể, nhưng cần hợp đồng vòng đời và guard chặt, không để leaked session hoặc transaction mở không được đóng.

## 3. Ranh giới phụ thuộc và luồng gọi

~~~mermaid
flowchart TB
  subgraph OUT["Vòng ngoài: Infrastructure"]
    HTTP["HTTP / Worker Adapter"]
    SQLUOW["SqlReservationUnitOfWork"]
    REPOS["SQL scoped repositories"]
    DB["DB connection / transaction"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    IB["ReserveOrderStockInputBoundary"]
    UC["ReserveOrderStock Interactor"]
    UOW["ReservationUnitOfWork Port"]
    TX["ReservationTxScope Ports"]
  end
  subgraph DOMAIN["Domain"]
    ORDER["Order Entity"]
    POLICY["Reservation invariants"]
  end

  HTTP --> IB
  UC -. "implements" .-> IB
  UC --> UOW
  UC --> TX
  UC --> ORDER
  UC --> POLICY
  SQLUOW -. "implements" .-> UOW
  REPOS -. "implements" .-> TX
  SQLUOW --> REPOS
  REPOS --> DB
  ROOT --> UC
  ROOT --> SQLUOW
  ROOT --> HTTP
~~~

Sơ đồ trên mô tả **phụ thuộc mã nguồn và quan hệ hiện thực**, không phải mọi lời gọi runtime. Khi `ReserveOrderStock` gọi `uow.run(...)`, mã thực thi chạy vào `SqlReservationUnitOfWork` được composition root inject, nhưng use case **không import SQL UoW concrete**.

### 3.1. Vai trò theo tầng

| Thành phần | Sở hữu điều gì? | Không được làm |
| --- | --- | --- |
| **Entity/domain** | Chuyển trạng thái hợp lệ, quantity, invariant giữ hàng. | Import SQL transaction/ORM hoặc gửi event qua network. |
| **Use case** | Quyền, trình tự nghiệp vụ, phạm vi thay đổi cần atomicity. | `BEGIN`/`COMMIT`, chọn isolation theo API driver hoặc tạo connection. |
| **UoW port** | Cam kết callback được commit/rollback cùng transaction và scope gồm các capability cần thiết. | Trả `PrismaTransactionClient`/`EntityManager` ra vòng trong. |
| **Scoped repository ports** | Khả năng đọc/ghi có hậu điều kiện rõ, ví dụ CAS version và giữ stock nếu còn. | Để từng repository tự commit trong cùng use case. |
| **SQL UoW adapter** | Transaction lifetime, connection pinning, isolation, rollback và cleanup. | Tự ra quyết định ai được giữ hàng hoặc trạng thái nào hợp lệ. |
| **HTTP adapter** | Nhận request, verified actor, map kết quả thành status/response. | Nhận client SQL connection hoặc tin `tenantId` tự khai. |
| **Composition root** | Tạo driver, UoW adapter, interactor, route. | Đưa credential/config DB vào entity hoặc application DTO. |

### 3.2. UoW không có nghĩa mọi data access đều phải qua transaction

Một read-only query đơn giản có thể dùng `OrderOverviewReader` không cần transaction explicit. Một use case đọc nhiều bảng yêu cầu snapshot nhất quán có thể dùng **read-only transaction** riêng. Một thao tác ghi độc lập có thể dùng atomic repository method; chỉ dùng UoW cho những hành động mà **application thật sự cần kiểm soát ranh giới commit**.

Việc tạo `UnitOfWork` cho mọi query `findById()` chỉ để tăng số lớp là over-engineering.

## 4. Hợp đồng giao dịch: bốn câu phải trả lời

Trước khi viết implementation, định nghĩa:

1. **Phạm vi:** Những thay đổi nào tham gia **cùng một transaction**? (Inventory, order status, outbox ở một database.)
2. **Commit:** Khi `run()` resolve, có được bảo đảm transaction **đã commit thành công** không? (Trong bài: có.)
3. **Rollback:** Nếu callback throw, có bảo đảm **không có ghi nào trong transaction được commit** không? (Trong bài: có, nếu rollback thực hiện thành công; khi lỗi hạ tầng nghiêm trọng cần phân loại trạng thái chưa chắc chắn.)
4. **Isolation:** Các cập nhật đồng thời có thể xảy ra; transaction và câu lệnh conditional update phải bảo vệ invariant nào?

### 4.1. Kết quả lỗi trả về không tự rollback

Xét một adapter có hợp đồng:

~~~ts
async run<T>(work: (tx: TxScope) => Promise<T>): Promise<T> {
  await begin();
  try {
    const result = await work(txScope);
    await commit(); // Callback resolve => commit.
    return result;
  } catch (error) {
    await rollback();
    throw error;
  }
}
~~~

Nếu callback:

~~~ts
return uow.run(async (tx) => {
  await tx.inventory.reserveAvailable("SKU-A", 2);
  const ok = await tx.inventory.reserveAvailable("SKU-B", 3);
  if (!ok) return { ok: false, code: "INSUFFICIENT_STOCK" };
  return { ok: true };
});
~~~

thì callback **resolve bình thường** với `{ok:false}`, và UoW có thể **commit phần giữ SKU-A**. Đây là bẫy phổ biến khi kết hợp **Result pattern** với transaction callback.

Các cách đúng:

- Kiểm tra toàn bộ điều kiện **trước khi có ghi** (nếu đủ khả năng và không tạo race), rồi return error.
- Sau khi đã ghi bất kỳ phần nào, **ném một tín hiệu abort có kiểu rõ**, để UoW rollback; catch bên ngoài `run()` rồi map thành kết quả ứng dụng.
- Thiết kế UoW hiểu một **Result/Abort** riêng: adapter chỉ commit khi callback trả `Commit(value)`, rollback khi `Abort(value)`. Điều này cần contract explicit và tests; **không tự giả định** mọi object `ok:false` có nghĩa rollback.

**Quy tắc vàng:** `run()` chỉ được trả success sau commit. **Không được catch và nuốt exception ở bên trong callback sau khi đã ghi**, rồi vô tình cho transaction commit.

### 4.2. Exception abort nghiệp vụ khác với driver exception

Trong bài, `AbortReservation` là một tín hiệu nội bộ của application dùng để yêu cầu rollback khi thiếu hàng hoặc optimistic conflict phát hiện **sau khi đã bắt đầu ghi**. Nó không phải `SqlError`. Khi UoW rollback xong và rethrow, use case catch tín hiệu này **bên ngoài callback**, trả `INSUFFICIENT_STOCK` hoặc `CONFLICT`.

Lỗi driver chưa biết và lỗi commit phải được adapter dịch thành exception trung lập công nghệ và không biến bừa thành `INSUFFICIENT_STOCK`.

## 5. Ví dụ xuyên suốt: giữ tồn kho và phát sự kiện sau commit

Đây là **giả định giảng dạy**, không phải quy tắc của một nền tảng thương mại cụ thể:

1. Mỗi order có `id`, `tenantId`, `customerId`, `status`, `version` (ở persistence) và danh sách dòng hàng với `sku` và `quantity` nguyên dương.
2. Các trạng thái minh họa: `PLACED`, `RESERVED`, `CANCELLED`. Chỉ `PLACED` được chuyển sang `RESERVED`.
3. Một order có ít nhất một dòng; mỗi SKU chỉ xuất hiện **một lần sau chuẩn hóa** để không giữ trùng do input dữ liệu hỏng.
4. Chỉ customer sở hữu đơn, ở tenant của mình và có permission `order:reserve-stock` được thực hiện use case.
5. Inventory có `on_hand` và `reserved` theo cặp `(tenantId, sku)`; giữ `quantity` chỉ hợp lệ khi `on_hand - reserved >= quantity`.
6. Giữ inventory, đổi trạng thái order và chèn `OrderStockReserved` vào outbox phải nằm **cùng một database transaction**.
7. Khi một SKU thiếu, **không SKU nào bị giữ** và trạng thái đơn không đổi.
8. Khi order đã `RESERVED`, gọi lại trả `ALREADY_RESERVED` mà không tạo outbox mới.
9. Nếu một request khác đổi order/version đồng thời, thao tác phải bị từ chối/rollback; không ghi đè dữ liệu mới.
10. Outbox worker gửi sự kiện sau commit; delivery thường là at-least-once, không mặc định exactly once.

### 5.1. Bảng chuyển trạng thái

| Trạng thái ban đầu | Yêu cầu `reserve()` | Kết quả | Phát sự kiện mới? |
| --- | --- | --- | --- |
| `PLACED`, mọi SKU còn hàng. | Hợp lệ. | `RESERVED` sau commit. | Có, đúng một row outbox trong transaction. |
| `PLACED`, SKU thiếu. | Không đủ hàng. | Giữ `PLACED`; rollback mọi ghi. | Không. |
| `RESERVED`. | Gọi lại. | `ALREADY_RESERVED`; không ghi. | Không. |
| `CANCELLED`. | Không hợp lệ. | `NOT_RESERVABLE`; không ghi. | Không. |
| Order không thuộc actor/tenant. | Không được thấy. | `NOT_FOUND` theo policy ví dụ. | Không. |
| Có giao dịch khác sửa version. | Conflict. | `CONFLICT`; rollback. | Không. |

**Giữ tồn kho không đồng nghĩa thanh toán hay xuất kho.** Nếu nghiệp vụ thật có thanh toán, expiry, split fulfillment hoặc kho nhiều vị trí, cần mở rộng các policy và saga riêng.

## 6. Domain entity: quy tắc không biết transaction manager

~~~ts
// domain/order.ts
export type OrderState = "PLACED" | "RESERVED" | "CANCELLED";
export type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

export type OrderSnapshot = Readonly<{
  id: string;
  tenantId: string;
  customerId: string;
  status: OrderState;
  lines: readonly OrderLine[];
}>;

export class InvalidOrder extends Error {}
export class OrderNotReservable extends Error {}

export class Order {
  private constructor(
    public readonly id: string,
    public readonly tenantId: string,
    public readonly customerId: string,
    private state: OrderState,
    private readonly savedLines: readonly OrderLine[],
  ) {}

  static restore(snapshot: OrderSnapshot): Order {
    const validText = (s: unknown): s is string =>
      typeof s === "string" && s.trim().length > 0;
    if (!snapshot ||
        !validText(snapshot.id) ||
        !validText(snapshot.tenantId) ||
        !validText(snapshot.customerId) ||
        !["PLACED", "RESERVED", "CANCELLED"].includes(snapshot.status) ||
        !Array.isArray(snapshot.lines) || snapshot.lines.length === 0) {
      throw new InvalidOrder("Snapshot đơn hàng không hợp lệ");
    }

    const seen = new Set<string>();
    const lines: OrderLine[] = [];
    for (const line of snapshot.lines) {
      if (!line || !validText(line.sku) ||
          !Number.isSafeInteger(line.quantity) ||
          line.quantity <= 0 || seen.has(line.sku)) {
        throw new InvalidOrder("Dòng hàng sai hoặc SKU bị trùng");
      }
      seen.add(line.sku);
      lines.push(Object.freeze({
        sku: line.sku, quantity: line.quantity,
      }));
    }
    return new Order(
      snapshot.id,
      snapshot.tenantId,
      snapshot.customerId,
      snapshot.status,
      Object.freeze(lines),
    );
  }

  get status(): OrderState {
    return this.state;
  }
  get lines(): readonly OrderLine[] {
    return this.savedLines;
  }

  reserve(): void {
    if (this.state !== "PLACED") {
      throw new OrderNotReservable();
    }
    this.state = "RESERVED";
  }
}
~~~

Entity biết **khi nào được đổi trạng thái**, nhưng **không mở transaction** hoặc gọi trực tiếp `UPDATE inventory`. Trong ví dụ, lượng tồn được bảo vệ bằng một quy tắc miền đơn giản và **câu cập nhật có điều kiện** ở SQL để chống oversell. Một domain service `InventoryPolicy` có thể đóng gói quy tắc phức tạp hơn (hạn giữ, hạn mức kho, ưu tiên kênh bán), nhưng không tự truy cập DB.

### 6.1. Vì sao entity không tự `save()`?

Một entity tự gọi repository hoặc `commit()` vừa biết công nghệ persistence, vừa khó phối hợp cùng outbox và inventory. Phương thức `reserve()` chỉ thay đổi **trạng thái trong bộ nhớ**; use case yêu cầu adapter lưu nó cùng các thay đổi liên quan.

Mỗi đối tượng `Order` được khôi phục riêng cho một operation, không dùng một entity mutable singleton cho nhiều transaction.

## 7. Application contracts: output result, scoped ports và UoW

### 7.1. Input boundary/result

~~~ts
// application/reserve-stock-contract.ts
export type VerifiedActor = Readonly<{
  tenantId: string;
  customerId: string;
  permissions: readonly string[];
}>;

export type ReserveOrderStockInput = Readonly<{
  orderId: string;
  actor: VerifiedActor;
}>;

export type ReserveOrderStockResult =
  | Readonly<{
      ok: true;
      orderId: string;
      outcome: "RESERVED" | "ALREADY_RESERVED";
    }>
  | Readonly<{
      ok: false;
      code:
        | "INVALID_INPUT"
        | "FORBIDDEN"
        | "NOT_FOUND"
        | "NOT_RESERVABLE"
        | "INSUFFICIENT_STOCK"
        | "CONFLICT"
        | "DEPENDENCY_UNAVAILABLE";
    }>;

export interface ReserveOrderStockInputBoundary {
  execute(input: ReserveOrderStockInput):
    Promise<ReserveOrderStockResult>;
}
~~~

### 7.2. Các port tham gia một transaction

~~~ts
// application/reservation-unit-of-work.ts
import type { Order } from "../domain/order";

export type LoadedOrder = Readonly<{
  order: Order;
  version: number;
}>;

export interface TxOrderRepository {
  findInTenant(
    orderId: string,
    tenantId: string,
  ): Promise<LoadedOrder | null>;

  // Conditional update, kiểm tra tenant/owner/status/version.
  // true chỉ khi câu lệnh ghi đạt đúng một hàng.
  markReservedIfVersion(args: {
    orderId: string;
    tenantId: string;
    customerId: string;
    expectedVersion: number;
  }): Promise<boolean>;
}

export interface TxInventoryRepository {
  // Một UPDATE nguyên tử: trả false nếu SKU không có/thiếu số lượng.
  reserveAvailable(args: {
    tenantId: string;
    sku: string;
    quantity: number;
  }): Promise<boolean>;
}

export type OrderStockReservedEvent = Readonly<{
  eventId: string;
  type: "OrderStockReserved";
  tenantId: string;
  orderId: string;
  actorId: string;
  occurredAtEpochMs: number;
}>;

export interface TxOutboxWriter {
  append(event: OrderStockReservedEvent): Promise<void>;
}

export interface ReservationTxScope {
  readonly orders: TxOrderRepository;
  readonly inventory: TxInventoryRepository;
  readonly outbox: TxOutboxWriter;
}

export interface ReservationUnitOfWork {
  /**
   * Mọi port trong scope dùng cùng một transaction.
   * Callback resolve => commit; throw => rollback.
   * run() resolve chỉ sau khi commit thành công.
   * Không sử dụng scope sau khi callback kết thúc.
   */
  run<T>(
    work: (scope: ReservationTxScope) => Promise<T>,
  ): Promise<T>;
}

export interface Clock {
  nowEpochMs(): number;
}
export interface EventIdGenerator {
  next(): string;
}

export class ReservationStoreUnavailable extends Error {}
export class ReservationTransientAbort extends Error {}
export class ReservationStoreMisconfigured extends Error {}
export class CorruptReservationData extends Error {}
export class ReservationCommitUnknown extends Error {}
~~~

**Đặc tính thiết kế:** `ReservationTxScope` không có `query(sql)`, `client`, `save(any)` hay API provider. Các port có tên theo capability. Chúng được hiện thực bởi adapter SQL scoped nhưng **được khai báo ở application**.

`Clock` và `EventIdGenerator` là các port nhỏ để unit test có dữ liệu xác định. Chúng không đòi SQL transaction. Khi cần retry toàn transaction, phải cân nhắc tạo event ID **một lần cho logical command** để tránh sinh nhiều ID cho cùng ý định, và thiết kế idempotency riêng khi phù hợp.

### 7.3. Quyền sở hữu commit thuộc UoW, không thuộc scoped repositories

`TxOrderRepository.markReservedIfVersion()` chỉ nói **câu lệnh ghi đã khớp trong transaction**, chưa khẳng định thay đổi bền vững trên database. **Chỉ `ReservationUnitOfWork.run()` mới cam kết thành công sau commit**. Đây là lý do method scoped trả `boolean` về số row khớp, còn kết quả `RESERVED` cuối cùng chỉ được giao ra khi `run()` resolve.

Không cho scoped repository tự gọi `COMMIT`, vì như vậy các lời gọi sau không thể rollback tất cả.

## 8. Interactor: callback UoW + abort có kiểu để rollback

### 8.1. Tín hiệu abort chỉ thuộc application

~~~ts
// application/reserve-order-stock.ts
import { OrderNotReservable } from "../domain/order";
import type {
  ReserveOrderStockInput,
  ReserveOrderStockResult,
  ReserveOrderStockInputBoundary,
} from "./reserve-stock-contract";
import {
  ReservationStoreUnavailable,
  ReservationTransientAbort,
  type ReservationUnitOfWork,
  type Clock, type EventIdGenerator,
} from "./reservation-unit-of-work";

type AbortCode = "INSUFFICIENT_STOCK" | "CONFLICT";

class AbortReservation extends Error {
  constructor(public readonly code: AbortCode) {
    super(code);
  }
}

export class ReserveOrderStock
  implements ReserveOrderStockInputBoundary {

  constructor(
    private readonly unitOfWork: ReservationUnitOfWork,
    private readonly clock: Clock,
    private readonly eventIds: EventIdGenerator,
  ) {}

  async execute(
    input: ReserveOrderStockInput,
  ): Promise<ReserveOrderStockResult> {
    if (!input ||
        typeof input.orderId !== "string" ||
        !input.orderId.trim() ||
        !input.actor ||
        typeof input.actor.tenantId !== "string" ||
        !input.actor.tenantId.trim() ||
        typeof input.actor.customerId !== "string" ||
        !input.actor.customerId.trim() ||
        !Array.isArray(input.actor.permissions)) {
      return { ok: false, code: "INVALID_INPUT" };
    }
    if (!input.actor.permissions.includes("order:reserve-stock")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    // Tạo một lần theo logical invocation, không tạo trong từng SQL retry.
    const eventId = this.eventIds.next();
    const now = this.clock.nowEpochMs();

    try {
      return await this.unitOfWork.run(async (tx) => {
        const loaded = await tx.orders.findInTenant(
          input.orderId, input.actor.tenantId,
        );
        if (loaded === null ||
            loaded.order.tenantId !== input.actor.tenantId ||
            loaded.order.customerId !== input.actor.customerId) {
          return { ok: false, code: "NOT_FOUND" } as const;
        }

        if (loaded.order.status === "RESERVED") {
          return {
            ok: true,
            orderId: loaded.order.id,
            outcome: "ALREADY_RESERVED",
          } as const;
        }

        try {
          loaded.order.reserve();
        } catch (error) {
          if (error instanceof OrderNotReservable) {
            return { ok: false, code: "NOT_RESERVABLE" } as const;
          }
          throw error;
        }

        // Sau dòng đầu tiên có thể đã ghi. Từ đây mọi lỗi logic
        // cần rollback phải THROW, không return {ok:false}.
        for (const line of loaded.order.lines) {
          const reserved = await tx.inventory.reserveAvailable({
            tenantId: loaded.order.tenantId,
            sku: line.sku,
            quantity: line.quantity,
          });
          if (!reserved) {
            throw new AbortReservation("INSUFFICIENT_STOCK");
          }
        }

        const updated = await tx.orders.markReservedIfVersion({
          orderId: loaded.order.id,
          tenantId: loaded.order.tenantId,
          customerId: loaded.order.customerId,
          expectedVersion: loaded.version,
        });
        if (!updated) {
          throw new AbortReservation("CONFLICT");
        }

        await tx.outbox.append({
          eventId,
          type: "OrderStockReserved",
          tenantId: loaded.order.tenantId,
          orderId: loaded.order.id,
          actorId: input.actor.customerId,
          occurredAtEpochMs: now,
        });

        // Chưa hứa thành công lúc callback resolve:
        // UoW adapter phải commit xong rồi run() mới resolve.
        return {
          ok: true,
          orderId: loaded.order.id,
          outcome: "RESERVED",
        } as const;
      });
    } catch (error) {
      // Catch NGOÀI run() => UoW đã xử lý rollback trước khi rethrow.
      if (error instanceof AbortReservation) {
        return { ok: false, code: error.code };
      }
      if (error instanceof ReservationStoreUnavailable) {
        return { ok: false, code: "DEPENDENCY_UNAVAILABLE" };
      }
      if (error instanceof ReservationTransientAbort) {
        // Retry decorator có thể đã thử hết lượt.
        return { ok: false, code: "DEPENDENCY_UNAVAILABLE" };
      }
      // Misconfigured, corrupt hoặc unknown commit:
      // outer error boundary xử lý, không gán bừa thành NOT_FOUND.
      throw error;
    }
  }
}
~~~

### 8.2. Đọc kỹ vị trí `return` và `throw`

| Nhánh | Đã có write nào trước nhánh? | Cách thoát callback | Kết quả UoW |
| --- | --- | --- | --- |
| Không tìm thấy đơn / sai owner. | Không. | `return NOT_FOUND`. | Có thể commit transaction đọc-trống an toàn. |
| Order đã RESERVED. | Không. | `return ALREADY_RESERVED`. | Commit không có write. |
| Order CANCELLED. | Không. | `return NOT_RESERVABLE`. | Commit không có write. |
| SKU đầu thiếu ngay trước update thành công nào. | Có thể chưa, nhưng không dựa vào đó. | `throw AbortReservation`. | Rollback. |
| SKU thứ ba thiếu sau hai SKU đã giữ. | Có. | `throw AbortReservation`. | Rollback hai thay đổi trước. |
| Order version thay đổi sau khi đọc. | Có thể đã giữ một số SKU. | `throw AbortReservation("CONFLICT")`. | Rollback tồn kho. |
| Insert outbox thất bại. | Có. | Exception xuyên callback. | Rollback tồn kho + order. |
| Callback trả `RESERVED` và commit thành công. | Có. | Resolve, UoW commit. | Success. |
| Commit thất bại sau callback resolve. | Có. | `run()` reject. | Không trả `RESERVED`; phân loại trạng thái. |

**Điểm dễ bỏ sót:** Một entity được mutate trong bộ nhớ trước khi UoW rollback không đồng nghĩa database đã ghi. Không được để entity scoped ấy **thoát ra và được tái sử dụng** sau abort, vì nó vẫn có `status="RESERVED"` trong RAM. Use case trả kết quả dữ liệu thuần, không trả reference tới entity.

### 8.3. Event ID không thay thế idempotency key

`eventId` được tạo một lần trong mỗi lần gọi `execute()`. Nếu request được gửi lại sau timeout, đây có thể là **lần execute mới** với eventId khác. State check `RESERVED` giúp tránh outbox mới khi lần trước đã commit, nhưng không phải một giao thức idempotency tổng quát cho mọi workflow.

Với thao tác tạo tiền/đặt chỗ bên ngoài, cần idempotency key ổn định theo **ý định nghiệp vụ**, thường gắn với actor và operation, được lưu/đối soát theo transaction. Outbox có thể phát cùng event nhiều lần do worker retry, nên consumer phải xử lý **at-least-once delivery**.

## 9. SQL transaction adapter: một session, một commit, một scope

Ví dụ sau dùng **giao diện driver giả định** để chỉ rõ cấu trúc; không gắn với một ORM cụ thể. Một implementation thật có thể sử dụng PostgreSQL transaction client, TypeORM QueryRunner, Prisma interactive transaction hoặc transaction API tương đương **hoàn toàn ở vòng ngoài**.

### 9.1. Driver abstraction nằm trong infrastructure

~~~ts
// infrastructure/sql/sql-transaction-host.ts
export type SqlQueryResult<T> = Readonly<{
  rows: readonly T[];
  rowCount: number; // Được adapter driver chuẩn hóa.
}>;

export interface SqlTxSession {
  query<T>(
    sql: string,
    params: readonly unknown[],
  ): Promise<SqlQueryResult<T>>;
}

export interface SqlTransactionHost {
  /**
   * Host mở transaction, cấp session pinned tới cùng connection,
   * await callback, COMMIT nếu resolve, ROLLBACK nếu throw.
   * Promise chỉ resolve sau COMMIT thành công.
   * Lỗi driver được chuẩn hóa sang SqlDriverFailure.
   */
  withTransaction<T>(
    work: (session: SqlTxSession) => Promise<T>,
  ): Promise<T>;
}

export class SqlDriverFailure extends Error {
  constructor(
    readonly code: string | null,
    readonly phase:
      | "begin"
      | "statement"
      | "commit"
      | "rollback",
    readonly outcomeUnknown: boolean,
  ) {
    super("Lỗi driver SQL"); // Không chứa raw SQL hay PII.
  }
}
~~~

**Đây chưa phải mã thực thi BEGIN/COMMIT:** `SqlTransactionHost` là wrapper hạ tầng phải được implement và kiểm thử với driver thực. Contract nói rõ callback dùng cùng session/connection, commit sau callback, rollback khi throw, và cleanup. Không giả định mọi ORM tự thực hiện chính xác các bước này chỉ vì tên method là `transaction`.

### 9.2. Một UoW adapter dựng các repository scoped cùng session

~~~ts
// infrastructure/sql/sql-reservation-unit-of-work.ts
import type {
  ReservationUnitOfWork, ReservationTxScope,
} from "../../application/reservation-unit-of-work";
import {
  ReservationStoreUnavailable,
  ReservationTransientAbort,
  ReservationStoreMisconfigured,
  ReservationCommitUnknown,
} from "../../application/reservation-unit-of-work";
import {
  SqlDriverFailure, type SqlTransactionHost,
} from "./sql-transaction-host";
import { SqlTxOrderRepository } from "./sql-tx-order-repository";
import { SqlTxInventoryRepository } from "./sql-tx-inventory-repository";
import { SqlTxOutboxWriter } from "./sql-tx-outbox-writer";

function classifyDriverFailure(error: unknown): Error {
  if (!(error instanceof SqlDriverFailure)) {
    // Bao gồm AbortReservation của application và lỗi lập trình:
    // đẩy nguyên lên, không giả làm sự cố database.
    return error instanceof Error ? error : new Error("Lỗi không xác định");
  }

  if ((error.phase === "commit" || error.phase === "rollback") &&
      error.outcomeUnknown) {
    return new ReservationCommitUnknown();
  }
  if (error.code === "42501" || error.code === "28P01") {
    return new ReservationStoreMisconfigured();
  }
  if (error.code === "40001" || error.code === "40P01") {
    return new ReservationTransientAbort();
  }
  // Chỉ minh họa một số SQLSTATE PostgreSQL.
  if (error.code === "08001" ||
      error.code === "08006" ||
      error.code === "57P01") {
    return new ReservationStoreUnavailable();
  }
  // Chưa biết mã lỗi: outer handler phải giữ tính quan sát;
  // không suy thành thiếu hàng hoặc version conflict.
  return new Error("Sự cố giao dịch lưu trữ");
}

export class SqlReservationUnitOfWork
  implements ReservationUnitOfWork {
  constructor(private readonly host: SqlTransactionHost) {}

  async run<T>(
    work: (scope: ReservationTxScope) => Promise<T>,
  ): Promise<T> {
    try {
      return await this.host.withTransaction(async (session) => {
        let active = true;
        const requireActive = () => {
          if (!active) {
            throw new Error("Transaction scope đã kết thúc");
          }
        };

        const scope: ReservationTxScope = {
          orders: new SqlTxOrderRepository(session, requireActive),
          inventory: new SqlTxInventoryRepository(session, requireActive),
          outbox: new SqlTxOutboxWriter(session, requireActive),
        };

        try {
          return await work(scope);
        } finally {
          active = false; // Không dùng scope sau callback.
        }
      });
    } catch (error) {
      throw classifyDriverFailure(error);
    }
  }
}
~~~

`SqlTxOrderRepository`, `SqlTxInventoryRepository` và `SqlTxOutboxWriter` sẽ được mô tả ở phần tiếp theo. Chúng nhận **đúng một `session`** do UoW tạo. Không có repository tự dùng connection pool khác rồi commit ngoài scope.

**Vì sao bắt lỗi ngoài `withTransaction`?** Host đã thực hiện rollback khi callback throw, hoặc thử commit khi callback resolve. Catch phía ngoài chỉ **dịch lỗi driver**. Nếu lỗi là `AbortReservation` của application, adapter phải để nó đi qua như cũ để application map sau rollback.

**Lưu ý quan trọng về commit failure:** Trong một số DB, serialization failure báo tại COMMIT xác nhận transaction không được commit; một lỗi **mạng mất ACK** ở thời điểm COMMIT có thể để trạng thái chưa biết. Vì vậy `outcomeUnknown` phải được driver wrapper phân loại theo bằng chứng của nó, **không gán mọi lỗi commit thành “chưa commit”**.

### 9.3. Không dùng một connection cho các request đồng thời

Mỗi `run()` phải lấy một transaction/session **độc lập** từ pool. Một singleton `SqlReservationUnitOfWork` có thể an toàn nếu chỉ giữ **host stateless/thread-safe**; không giữ `this.currentSession` để các request ghi đè. Session được cấp **trong callback của lần gọi** và được giải phóng sau commit/rollback.

Nếu một implementation dùng AsyncLocalStorage/ambient transaction, cần review context propagation, async callback, background task và nested scope. Việc “truyền ngầm session” có thể tiện, nhưng mất khả năng nhìn rõ repository nào đang nằm trong transaction và khó phát hiện operation chạy ngoài scope.

## 10. Scoped repositories: câu lệnh nguyên tử ở đúng nơi

Trong ví dụ PostgreSQL, các thao tác đều dùng **cùng `SqlTxSession`**. Câu SQL được đặt trong adapter, không rò vào UoW port.

### 10.1. Đọc order + lines trong cùng session

~~~ts
// infrastructure/sql/sql-tx-order-repository.ts
import { Order, InvalidOrder } from "../../domain/order";
import type {
  TxOrderRepository, LoadedOrder,
} from "../../application/reservation-unit-of-work";
import type { SqlTxSession } from "./sql-transaction-host";
import {
  CorruptReservationData,
} from "../../application/reservation-unit-of-work";

type RawOrder = {
  id: unknown;
  tenant_id: unknown;
  customer_id: unknown;
  status: unknown;
  version: unknown;
};
type RawLine = { sku: unknown; quantity: unknown };

function asText(value: unknown): string {
  if (typeof value !== "string" || !value.trim()) {
    throw new CorruptReservationData();
  }
  return value;
}

function asSafeInt(value: unknown): number {
  // Một driver PostgreSQL có thể trả BIGINT dạng string.
  if (typeof value === "string" &&
      /^(0|[1-9]\d*)$/.test(value)) {
    const n = BigInt(value);
    if (n > BigInt(Number.MAX_SAFE_INTEGER)) {
      throw new CorruptReservationData();
    }
    return Number(n);
  }
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) || value < 0) {
    throw new CorruptReservationData();
  }
  return value;
}

export class SqlTxOrderRepository implements TxOrderRepository {
  constructor(
    private readonly sql: SqlTxSession,
    private readonly requireActive: () => void,
  ) {}

  async findInTenant(
    orderId: string, tenantId: string,
  ): Promise<LoadedOrder | null> {
    this.requireActive();
    const header = await this.sql.query<RawOrder>(
      "SELECT id, tenant_id, customer_id, status, version " +
      "FROM orders WHERE id = $1 AND tenant_id = $2",
      [orderId, tenantId],
    );
    if (header.rows.length === 0) return null;
    if (header.rows.length !== 1) throw new CorruptReservationData();
    const row = header.rows[0];
    const id = asText(row.id);
    const ownerTenant = asText(row.tenant_id);

    const lines = await this.sql.query<RawLine>(
      "SELECT sku, quantity FROM order_lines " +
      "WHERE order_id = $1 AND tenant_id = $2 ORDER BY sku",
      [id, ownerTenant],
    );
    try {
      const order = Order.restore({
        id,
        tenantId: ownerTenant,
        customerId: asText(row.customer_id),
        status: row.status as "PLACED", // Domain kiểm tra runtime.
        lines: lines.rows.map((line) => ({
          sku: asText(line.sku),
          quantity: asSafeInt(line.quantity),
        })),
      });
      const version = asSafeInt(row.version);
      if (version >= Number.MAX_SAFE_INTEGER) {
        throw new CorruptReservationData();
      }
      return { order, version };
    } catch (error) {
      if (error instanceof InvalidOrder) throw new CorruptReservationData();
      throw error;
    }
  }

  async markReservedIfVersion(args: {
    orderId: string;
    tenantId: string;
    customerId: string;
    expectedVersion: number;
  }): Promise<boolean> {
    this.requireActive();
    const result = await this.sql.query<never>(
      "UPDATE orders SET status = 'RESERVED', " +
      "version = version + 1 " +
      "WHERE id = $1 AND tenant_id = $2 AND customer_id = $3 " +
      "AND status = 'PLACED' AND version = $4",
      [
        args.orderId, args.tenantId,
        args.customerId, args.expectedVersion,
      ],
    );
    if (result.rowCount !== 0 && result.rowCount !== 1) {
      throw new CorruptReservationData();
    }
    return result.rowCount === 1; // Chưa phải commit.
  }
}
~~~

**Lưu ý ở adapter:** `row.status as "PLACED"` là type assertion, không xác thực runtime. `Order.restore` vẫn xác minh enum; khi sai sẽ ném `InvalidOrder` rồi adapter chuyển sang `CorruptReservationData`. Có thể thay assertion bằng parser `parseOrderState` tại adapter để rõ ngữ nghĩa hơn. Không dùng type assertion để tin dữ liệu driver.

**Không truy vấn từng dòng order bằng N+1** trong trường hợp nhiều order: use case hiện tại chỉ tải **một order**, nên một query header + một query lines là cấu trúc hữu hạn. Nếu batch reserve hàng trăm order, cần thiết kế port batching theo nhu cầu thay vì lặp mỗi order một query trong transaction dài.

### 10.2. Giữ tồn kho bằng conditional UPDATE

~~~ts
// infrastructure/sql/sql-tx-inventory-repository.ts
import type {
  TxInventoryRepository,
} from "../../application/reservation-unit-of-work";
import type { SqlTxSession } from "./sql-transaction-host";
import {
  CorruptReservationData,
} from "../../application/reservation-unit-of-work";

export class SqlTxInventoryRepository
  implements TxInventoryRepository {
  constructor(
    private readonly sql: SqlTxSession,
    private readonly requireActive: () => void,
  ) {}

  async reserveAvailable(args: {
    tenantId: string;
    sku: string;
    quantity: number;
  }): Promise<boolean> {
    this.requireActive();
    if (!Number.isSafeInteger(args.quantity) ||
        args.quantity <= 0) {
      throw new TypeError("Quantity không hợp lệ");
    }
    const result = await this.sql.query<never>(
      "UPDATE inventory " +
      "SET reserved = reserved + $3 " +
      "WHERE tenant_id = $1 AND sku = $2 " +
      "AND on_hand - reserved >= $3",
      [args.tenantId, args.sku, args.quantity],
    );
    if (result.rowCount !== 0 && result.rowCount !== 1) {
      throw new CorruptReservationData();
    }
    return result.rowCount === 1;
  }
}
~~~

Câu `UPDATE ... WHERE on_hand - reserved >= quantity` dùng điều kiện tại **thời điểm database ghi**, không tách thành `SELECT available` rồi `UPDATE` không điều kiện. Với PostgreSQL và locking/transaction semantics phù hợp, các giao dịch cạnh tranh trên cùng một inventory row sẽ không thể cùng giữ vượt khả năng tồn nếu tất cả đường ghi tuân thủ cùng constraint/câu conditional update.

**Kiểm tra thiết kế thực:** phải bảo đảm `on_hand >= 0`, `reserved >= 0`, `reserved <= on_hand` ở database và mọi đường điều chỉnh tồn cũng bảo vệ invariant. Nếu lượng hàng có đơn vị phân số hoặc vượt `Number.MAX_SAFE_INTEGER`, cần Value Object/decimal phù hợp, không giả sử `number` luôn chính xác.

### 10.3. Ghi transactional outbox

~~~ts
// infrastructure/sql/sql-tx-outbox-writer.ts
import type {
  TxOutboxWriter, OrderStockReservedEvent,
} from "../../application/reservation-unit-of-work";
import type { SqlTxSession } from "./sql-transaction-host";
import {
  CorruptReservationData,
} from "../../application/reservation-unit-of-work";

export class SqlTxOutboxWriter implements TxOutboxWriter {
  constructor(
    private readonly sql: SqlTxSession,
    private readonly requireActive: () => void,
  ) {}

  async append(event: OrderStockReservedEvent): Promise<void> {
    this.requireActive();
    if (!event.eventId.trim() ||
        !event.orderId.trim() ||
        !event.tenantId.trim() ||
        !event.actorId.trim() ||
        !Number.isSafeInteger(event.occurredAtEpochMs)) {
      throw new TypeError("Outbox event không hợp lệ");
    }
    const result = await this.sql.query<never>(
      "INSERT INTO outbox " +
      "(event_id, tenant_id, event_type, payload_json) " +
      "VALUES ($1, $2, $3, $4)",
      [
        event.eventId,
        event.tenantId,
        event.type,
        JSON.stringify(event),
      ],
    );
    if (result.rowCount !== 1) {
      throw new CorruptReservationData();
    }
  }
}
~~~

**Không có lời gọi Kafka, email hoặc carrier SDK trong ba repository scoped.** UoW chỉ bảo đảm tính nguyên tử **giữa order, inventory và outbox row** trên cùng database. Worker riêng giao event sau commit và cần retry/dedup cho delivery.

### 10.4. Vì sao các repository phải dùng cùng connection?

Nếu `SqlTxOrderRepository` mở transaction A, `SqlTxInventoryRepository` dùng autocommit B và `SqlTxOutboxWriter` dùng transaction C, cả ba **không** có atomicity chung. Tên `UnitOfWork` ở application không sửa được lỗi cấu hình này. Một integration test ép outbox fail sau khi inventory đã update phải chứng minh **tất cả** được rollback, kể cả từ ba repository khác nhau.

## 11. Schema và ràng buộc database hỗ trợ giao dịch

Một schema PostgreSQL tối giản, **chỉ minh họa**:

~~~sql
CREATE TABLE orders (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('PLACED', 'RESERVED', 'CANCELLED')
    ),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE order_lines (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (tenant_id, order_id, sku),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders(tenant_id, id)
);

CREATE TABLE inventory (
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    on_hand BIGINT NOT NULL CHECK (on_hand >= 0),
    reserved BIGINT NOT NULL CHECK (
        reserved >= 0 AND reserved <= on_hand
    ),
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE outbox (
    event_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    published_at TIMESTAMPTZ NULL
);
~~~

Các cột/kiểu và khóa chỉ là ví dụ. Sản phẩm thực tế còn cần created/updated timestamps, correlation ID, actor audit, retention, partitioning, trạng thái outbox, security và foreign key phù hợp nghiệp vụ.

### 11.1. Constraint không thay policy của domain

`CHECK(reserved <= on_hand)` bảo vệ một invariant dữ liệu ngay trong DB; `Order.reserve()` quyết định chuyển trạng thái nào hợp lệ. Chúng bổ sung cho nhau. SQL constraint có thể tạo lỗi khi một code path khác bỏ qua domain, nhưng **không biến database thành nơi duy nhất ra quyết định nghiệp vụ**.

### 11.2. Kiểm tra thứ tự khóa để giảm deadlock

Hai order đồng thời giữ cùng SKU theo thứ tự khác nhau có thể tạo deadlock:

~~~text
Tx A: lock SKU-X → đợi SKU-Y
Tx B: lock SKU-Y → đợi SKU-X
~~~

Một cách giảm nguy cơ là giữ các SKU theo **cùng một thứ tự** cho mọi transaction. Trong interactor, có thể thay vòng lặp:

~~~ts
const sortedLines = [...loaded.order.lines].sort(
  (a, b) => a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0,
);
for (const line of sortedLines) {
  const reserved = await tx.inventory.reserveAvailable({
    tenantId: loaded.order.tenantId,
    sku: line.sku,
    quantity: line.quantity,
  });
  if (!reserved) {
    throw new AbortReservation("INSUFFICIENT_STOCK");
  }
}
~~~

Thứ tự này dùng so sánh mã SKU rõ ràng, có thể chuẩn hóa theo thứ tự database/collation nếu cần. **Sắp xếp nhất quán giúp giảm deadlock, không bảo đảm loại bỏ hoàn toàn deadlock** vì còn index, foreign key, trigger và transaction khác.

### 11.3. Transaction ngắn, không giữ lock qua I/O ngoài

Trong transaction chỉ thực hiện các thao tác DB cần thiết. Không:

~~~ts
await uow.run(async (tx) => {
  await tx.inventory.reserveAvailable(...);
  await paymentSdk.chargeCard(...); // HTTP bên ngoài, không rollback cùng DB.
  await sendEmail(...);             // Không rollback khi DB rollback.
});
~~~

Lời gọi network kéo dài lock, tăng nguy cơ timeout và làm sai cam kết nguyên tử. Thay bằng **transactional outbox**, hoặc một **saga/process manager** nếu có nhiều dịch vụ phải phối hợp; cần thiết kế bù trừ/idempotency theo domain.

## 12. Isolation, khóa và kiểm soát cạnh tranh

### 12.1. Isolation level không phải “bật SERIALIZABLE là xong”

| Isolation (khái quát) | Điều hữu ích | Vấn đề cần lưu ý |
| --- | --- | --- |
| **READ COMMITTED** | Mỗi statement đọc dữ liệu đã commit; phổ biến và tương đối ít contention. | Hai câu SELECT có thể thấy hai snapshot khác nhau; read-check-write thuần dễ race. |
| **REPEATABLE READ** | Hữu ích khi nhiều lần đọc cần một snapshot ổn định trong transaction. | Behavior và phát hiện serialization conflict tùy DB; không được giả định chặn mọi nghiệp vụ anomaly trên mọi hệ. |
| **SERIALIZABLE** | Mức bảo đảm mạnh hơn về tương đương tuần tự khi engine hỗ trợ đúng. | Có thể phải retry transaction bị abort, contention/chi phí cao hơn; không thay idempotency hoặc kết nối hệ ngoài. |

Tên isolation level **không bảo đảm cùng hành vi trên mọi DBMS**. Chọn theo invariant và cơ chế driver hiện tại. Ví dụ dựa vào **conditional UPDATE** cho tồn kho và **optimistic version** cho order để bảo vệ hai điểm tranh chấp ngay tại câu ghi, đồng thời transaction bảo đảm nguyên tử giữa các bảng.

### 12.2. Kiểm tra stock-then-write không đủ

Sai:

~~~sql
SELECT on_hand, reserved
FROM inventory
WHERE tenant_id = :tenantId AND sku = :sku;

-- Nếu client thấy available >= quantity thì UPDATE không điều kiện:
UPDATE inventory
SET reserved = reserved + :quantity
WHERE tenant_id = :tenantId AND sku = :sku;
~~~

Hai transaction có thể cùng đọc số khả dụng cũ rồi cùng tăng `reserved`. Nếu constraint DB bảo vệ, một lệnh có thể fail; nếu không có, tồn kho có thể âm. Cách vững hơn dùng **UPDATE có điều kiện** trên cùng row và kiểm tra số hàng affected, hoặc locking strategy được chứng minh phù hợp.

### 12.3. Optimistic version bảo vệ order state

Câu:

~~~sql
UPDATE orders
SET status = 'RESERVED', version = version + 1
WHERE tenant_id = :tenantId
  AND id = :orderId
  AND customer_id = :customerId
  AND status = 'PLACED'
  AND version = :expectedVersion;
~~~

phải ảnh hưởng **đúng một hàng** mới được xem là match. Nếu người khác đã chuyển đơn sang `CANCELLED` hoặc tăng version, trả false; interactor **throw AbortReservation("CONFLICT")`**, để mọi SKU đã giữ trong transaction rollback.

**Mọi đường sửa cùng order phải cập nhật version nhất quán**. Một job sửa state nhưng không tăng version có thể phá cam kết optimistic concurrency.

### 12.4. `SELECT ... FOR UPDATE` dùng khi nào?

Khi cần đọc-chỉnh-sửa một số row với nhiều bước phức tạp không diễn đạt đủ bằng conditional UPDATE, có thể khóa row:

~~~sql
SELECT id, status, version
FROM orders
WHERE tenant_id = :tenantId AND id = :orderId
FOR UPDATE;
~~~

Lock cần đặt trong transaction và có thứ tự ổn định. Nó không tự khóa toàn bộ hệ thống hoặc mọi bảng khác, và có thể tăng thời gian chờ. Dùng optimistic locking hay pessimistic locking phải dựa trên contention, nguyên tắc bảo vệ bất biến và cơ chế DB; **không đồng nhất** hai cách.

## 13. Lỗi, rollback và trạng thái commit chưa chắc chắn

### 13.1. Phân biệt ba kết quả

| Sự kiện | Kết luận an toàn | Hướng xử lý |
| --- | --- | --- |
| Callback throw `AbortReservation` và DB rollback đã được xác nhận. | Không ghi nào trong transaction được commit. | Map thành `INSUFFICIENT_STOCK` hoặc `CONFLICT`. |
| DB báo serialization abort và xác nhận transaction bị hủy. | Transaction không commit. | Có thể retry **toàn transaction** theo chính sách, không chỉ một câu query. |
| Connection mất khi đang gửi COMMIT và không nhận ACK. | **Không biết chắc** DB đã commit hay chưa. | `ReservationCommitUnknown`, đối soát bằng trạng thái/idempotency; không tuyên bố rollback chắc chắn. |

**Không gán mọi timeout là “đã rollback”.** Nếu transaction ở phía server đã commit nhưng client mất phản hồi, retry mù quáng có thể tạo sự kiện/side effect trùng ở các workflow khác.

### 13.2. Lỗi nào nên được chuyển thành result nghiệp vụ?

- `AbortReservation("INSUFFICIENT_STOCK")`: nghiệp vụ đã biết và rollback xong → result.
- `AbortReservation("CONFLICT")`: optimistic conflict sau một phần write → result.
- `ReservationStoreUnavailable`: use case có thể trả `DEPENDENCY_UNAVAILABLE` nếu policy API cho phép; không khẳng định commit chắc chắn chưa xảy ra trong mọi trường hợp.
- `ReservationTransientAbort`: transaction đã được xác nhận không commit do serialization/deadlock; có thể retry toàn callback với giới hạn trước khi chuyển thành `DEPENDENCY_UNAVAILABLE`.
- `ReservationStoreMisconfigured`: service credential/schema issue → outer error handler/monitoring, không giả thành `FORBIDDEN` của khách.
- `CorruptReservationData`: dữ liệu DB không đáp ứng contract → internal fault, không trả `NOT_FOUND`.
- `ReservationCommitUnknown`: không báo thành công, nhưng **cũng không kết luận thất bại nghiệp vụ**; cần đường đối soát.

### 13.3. Có nên retry `run()` tự động?

Một retry policy có thể phù hợp cho deadlock/serialization abort đã được xác định **không commit**. Nhưng retry toàn callback sẽ:

- Đọc lại entity.
- Tính lại điều kiện.
- Gọi lại các scoped repository.
- Tạo thêm tải và lock.

Phải bảo đảm callback không gửi network, không sửa global state, không giữ reference entity ngoài transaction và không sinh hiệu ứng ngoài không thể rollback. Giới hạn số lần retry, backoff và deadline. Tránh retry `INSUFFICIENT_STOCK`/`NOT_RESERVABLE` hoặc credential sai. Với lỗi **commit unknown**, không tự retry như một rollback đã chắc chắn; cần đối soát/idempotency phù hợp.

### 13.4. Rollback thất bại phải được ghi nhận

Nếu callback throw `AbortReservation` nhưng connection mất trong lúc rollback, adapter có thể không biết transaction thực tế đã chấm dứt chưa. Transaction host phải phân loại lỗi theo driver/connection, log an toàn và cleanup; không được trả `INSUFFICIENT_STOCK` với cam kết rollback mạnh hơn bằng chứng hiện có.

Một wrapper tốt phân biệt **callback exception**, **SQL statement failure**, **commit failure** và **rollback failure**. Nó không được vô tình nuốt lỗi callback gốc hoặc dùng một catch-all biến tất cả thành `CONFLICT`.

## 14. Transactional outbox giải quyết được gì, chưa giải quyết được gì?

Giả sử interactor:

~~~ts
await tx.orders.markReservedIfVersion(...);
await emailGateway.sendReservationNotice(...);
~~~

Email có thể được gửi dù DB rollback; hoặc DB đã commit nhưng email thất bại. Không có transaction SQL nào tự rollback email đã gửi.

**Transactional outbox** tách thành:

~~~mermaid
sequenceDiagram
  participant API as Input Adapter
  participant UC as ReserveOrderStock
  participant UOW as ReservationUnitOfWork
  participant DB as SQL DB
  participant WORKER as Outbox Worker
  participant BROKER as Message Broker
  API->>UC: execute(input)
  UC->>UOW: run(callback)
  UOW->>DB: BEGIN
  UOW->>DB: UPDATE inventory
  UOW->>DB: UPDATE orders
  UOW->>DB: INSERT outbox
  UOW->>DB: COMMIT
  DB-->>UOW: commit confirmed
  UOW-->>UC: result
  UC-->>API: RESERVED
  WORKER->>DB: read committed outbox
  WORKER->>BROKER: publish(event)
  BROKER-->>WORKER: ACK
  WORKER->>DB: mark outbox delivered
~~~

Sơ đồ mô tả **luồng runtime**, không phải hướng import. Outbox worker chỉ thấy row đã commit. Nó có thể crash **sau publish nhưng trước đánh dấu delivered**, nên phát lại cùng event. Consumer cần dedup bằng `eventId` hoặc xử lý idempotent.

### 14.1. Outbox là cam kết lưu ý định, không phải exactly-once delivery

| Bảo đảm | Outbox có giúp? | Ghi chú |
| --- | --- | --- |
| State order và sự kiện cần giao được lưu cùng transaction. | Có, nếu outbox cùng DB transaction. | Không có sự kiện về state chưa commit. |
| Worker không thấy row outbox chưa commit. | Theo isolation DB. | Worker chỉ đọc row đã commit. |
| Broker chắc chắn nhận đúng một lần. | **Không tự bảo đảm.** | ACK lost/crash có thể dẫn đến duplicate. |
| Consumer thực hiện side effect đúng một lần. | **Không tự bảo đảm.** | Cần idempotency/unique constraint/dedup. |
| Một HTTP request sang payment provider rollback theo DB. | **Không.** | Cần saga/compensation hoặc protocol chuyên biệt. |

Nếu cần giữ hàng và thu tiền ở service khác, transaction trong DB đặt hàng vẫn chỉ giải quyết **atomicity local**. Một saga có thể xác định bước, timeout và hành động bù, nhưng **bù trừ không giống rollback ACID**: nó là một hành động nghiệp vụ mới có thể thất bại và phải được quan sát.

## 15. Hiện thực transaction host với connection pinning

Để hiểu cụ thể `withTransaction()`, hãy xem một wrapper giả định cho driver có API tương tự `pg.Pool`. Đoạn mã chỉ dùng các interface của hạ tầng; **không đem kiểu này vào application**.

### 15.1. Host thực hiện BEGIN, callback, COMMIT hoặc ROLLBACK

~~~ts
// infrastructure/sql/pg-like-transaction-host.ts
import type {
  SqlTransactionHost, SqlTxSession, SqlQueryResult,
} from "./sql-transaction-host";
import { SqlDriverFailure } from "./sql-transaction-host";

type RawDbResult<T> = Readonly<{
  rows: readonly T[];
  rowCount: number | null;
}>;
interface PgLikeClient {
  query<T = never>(
    sql: string, params?: readonly unknown[],
  ): Promise<RawDbResult<T>>;
  release(): void;
}
interface PgLikePool {
  connect(): Promise<PgLikeClient>;
}

function sqlState(error: unknown): string | null {
  if (!error || typeof error !== "object") return null;
  const code = (error as { code?: unknown }).code;
  return typeof code === "string" ? code : null;
}

function definiteCommitAbort(code: string | null): boolean {
  // Ví dụ PostgreSQL: serialization failure / deadlock abort.
  return code === "40001" || code === "40P01";
}

export class PgLikeTransactionHost implements SqlTransactionHost {
  constructor(private readonly pool: PgLikePool) {}

  async withTransaction<T>(
    work: (session: SqlTxSession) => Promise<T>,
  ): Promise<T> {
    let client: PgLikeClient;
    try {
      client = await this.pool.connect();
    } catch (error) {
      throw new SqlDriverFailure(sqlState(error), "begin", false);
    }

    try {
      try {
        await client.query("BEGIN");
      } catch (error) {
        throw new SqlDriverFailure(sqlState(error), "begin", false);
      }

      const session: SqlTxSession = {
        async query<R>(
          sql: string, params: readonly unknown[],
        ): Promise<SqlQueryResult<R>> {
          try {
            const result = await client.query<R>(sql, params);
            if (result.rowCount === null) {
              throw new Error("Driver thiếu row count");
            }
            return {
              rows: result.rows,
              rowCount: result.rowCount,
            };
          } catch (error) {
            throw error instanceof SqlDriverFailure
              ? error
              : new SqlDriverFailure(
                  sqlState(error), "statement", false,
                );
          }
        },
      };

      let value: T;
      try {
        value = await work(session);
      } catch (original) {
        try {
          await client.query("ROLLBACK");
        } catch (rollbackError) {
          // Không trả lỗi nghiệp vụ như thể rollback đã chắc chắn.
          throw new SqlDriverFailure(
            sqlState(rollbackError), "rollback", true,
          );
        }
        throw original; // Preserve AbortReservation / driver failure.
      }

      try {
        await client.query("COMMIT");
        return value; // Chỉ success SAU COMMIT.
      } catch (commitError) {
        const code = sqlState(commitError);
        throw new SqlDriverFailure(
          code, "commit", !definiteCommitAbort(code),
        );
      }
    } finally {
      client.release();
    }
  }
}
~~~

**Điều mã minh họa phải thể hiện:**

- Một lời gọi `pool.connect()` lấy connection riêng, mọi scoped query đều chạy qua `client` đó.
- Callback throw → host gửi `ROLLBACK`, sau đó chuyển tiếp exception gốc nếu rollback được xác nhận.
- Callback resolve → host gửi `COMMIT`, **đợi COMMIT thành công** rồi mới trả `value`.
- `finally` giải phóng connection kể cả khi có exception.
- Khi COMMIT trả một lỗi có thể xác định là transaction bị abort, wrapper có thể ghi nhận thất bại có xác nhận; khi mất kết nối không biết ACK, gắn `outcomeUnknown=true` để application không giả định rollback.

Đây là **wrapper giảng dạy**, chưa xử lý đầy đủ mọi trường hợp của một PostgreSQL driver thật (pool release với connection hỏng, lỗi protocol, cancellation, timeout, có nên gửi ROLLBACK sau COMMIT lỗi, connection health checks, instrumentation). Không copy nguyên vào production mà không kiểm tra contract driver và integration tests.

### 15.2. Phân biệt lỗi rollback với lỗi commit

Một lỗi trong callback **trước COMMIT** và ROLLBACK đã được database xác nhận thường có thể kết luận transaction không commit. Nhưng một lỗi **gửi COMMIT** không rõ trạng thái không thể biến thành “rollback xong” chỉ bằng cách gọi tiếp `ROLLBACK` — COMMIT có thể đã được server thực hiện và ACK bị mất. Hệ thống phải **đối soát**.

Ngay cả khi connection đã được release, `SqlDriverFailure` của adapter chỉ còn là **mã lỗi kỹ thuật**; application thấy `ReservationCommitUnknown` hoặc một fault trung lập công nghệ, không thấy `pg.DatabaseError`.

### 15.3. Không che một lỗi không liên quan thành driver failure

`SqlTxSession.query` trong đoạn minh họa chỉ phân loại lỗi phát sinh từ `client.query`. Các kiểm tra domain và `AbortReservation` xảy ra trong callback không bị đổi thành lỗi SQL. Với driver thật, việc phân biệt lỗi query và lỗi mapping cần làm rõ: **row corruption không phải mất kết nối**, và exception do code ứng dụng phát sinh không phải SQLSTATE.

## 16. Vòng đời UoW: scope, nested transaction và async tasks

### 16.1. Không dùng scope sau khi run kết thúc

Sai:

~~~ts
let leaked: ReservationTxScope | undefined;

await unitOfWork.run(async (tx) => {
  leaked = tx;
  return "OK";
});

// Cố truy cập session đã commit/đóng:
await leaked!.inventory.reserveAvailable({
  tenantId: "T-1", sku: "SKU-A", quantity: 1,
});
~~~

`ReservationTxScope` chỉ có hiệu lực trong callback. Ví dụ adapter có `requireActive()` để phát hiện một phần cách dùng sai. Tuy nhiên một guard đơn giản không thể phát hiện mọi thao tác đã được khởi chạy **trước khi callback resolve nhưng chưa await**.

### 16.2. Không tạo fire-and-forget work trong transaction

Sai:

~~~ts
await unitOfWork.run(async (tx) => {
  // Promise chưa được await, callback có thể resolve và COMMIT.
  void tx.outbox.append(event);
  return "DONE";
});
~~~

Một transaction manager không thể bảo đảm tham gia/rollback một promise bị bỏ quên. Caller **phải await tất cả các I/O** thuộc transaction:

~~~ts
await unitOfWork.run(async (tx) => {
  await tx.outbox.append(event);
  return "DONE";
});
~~~

Không nhất thiết dùng `Promise.all` cho nhiều lệnh ghi trên **một connection**: một số driver/transaction client không hỗ trợ concurrent commands theo cách mong muốn, và thứ tự lock/rollback trở nên khó kiểm soát. Thường nên chạy có thứ tự rõ khi một bước phụ thuộc bước trước.

### 16.3. UoW singleton chỉ an toàn nếu không giữ session hiện tại

Một singleton `SqlReservationUnitOfWork` chỉ giữ `SqlTransactionHost` hoặc pool có thể an toàn. Ngược lại:

~~~ts
class UnsafeSingletonUnitOfWork {
  private currentSession: SqlTxSession | null = null;
  // Request A và B có thể ghi đè field này.
}
~~~

Nếu repository scoped đọc `currentSession` từ field singleton, query của A có thể chạy trong transaction của B. Đó là lỗi cách ly vừa về dữ liệu, vừa về commit/rollback, tương tự presenter dùng `lastViewModel` chung.

Tạo session per `run` và truyền **tường minh qua constructor scoped repositories** giúp giảm rủi ro.

### 16.4. Nested transactions và savepoint

Một use case có thể gọi service con vốn tự gọi `unitOfWork.run()`. Tình huống này **không đơn giản**:

- Nếu UoW bên trong mở transaction mới trên connection khác, nó **commit độc lập**; rollback bên ngoài không undo được.
- Nếu dùng cùng transaction, `COMMIT` bên trong không nên commit toàn bộ transaction khi outer work chưa hoàn thành.
- Nếu dùng **SAVEPOINT**, rollback phần bên trong có thể có semantics khác transaction độc lập và phải được driver/DB hỗ trợ.

Các chiến lược khả thi:

1. **Cấm nested UoW** trong cùng workflow; service con nhận `ReservationTxScope` hoặc các port scoped do outer use case truyền.
2. Cấp một **ambient transaction scope** nhưng có guard và ownership explicit; khó hơn khi async context phức tạp.
3. Định nghĩa semantics savepoint rõ nếu thật sự cần một phần thao tác có thể rollback riêng.

Trong bài, chọn **một outer UoW** do `ReserveOrderStock` sở hữu, mọi helper nghiệp vụ thuần hoặc repository scoped **không mở transaction mới**.

### 16.5. Transaction timeout và hủy request

HTTP client ngắt kết nối không có nghĩa database đã rollback. Nếu có `AbortSignal` hoặc deadline, adapter phải hiểu driver hỗ trợ cancellation ở giai đoạn nào; sau khi đã gửi COMMIT, việc client không còn chờ không chứng minh operation thất bại.

Một hệ thống cần quy định thời hạn tối đa, connection pool acquisition timeout, lock timeout và cách giải thích lỗi thành công/unknown. Không nhét `req.signal` hay HTTP client object vào domain; có thể truyền một **deadline/cancellation abstraction** nếu use case thật sự cần chính sách dừng.

## 17. UoW và retry: dùng cùng logical command nhưng không trộn side effect

### 17.1. Retry ở mức toàn bộ transaction

Nếu `SqlReservationUnitOfWork` gặp `40001` (serialization failure xác nhận transaction abort), retry **một câu UPDATE** riêng thường không đủ. Transaction đã bị abort; cần đọc lại dữ liệu và chạy lại callback trong transaction mới.

Một lớp retry decorator có thể bọc UoW:

~~~ts
// Mã khái niệm, không áp dụng cho unknown commit.
class RetryableUnitOfWork implements ReservationUnitOfWork {
  constructor(
    private readonly inner: ReservationUnitOfWork,
    private readonly maxAttempts: number,
  ) {}

  async run<T>(
    work: (scope: ReservationTxScope) => Promise<T>,
  ): Promise<T> {
    for (let attempt = 1; attempt <= this.maxAttempts; attempt++) {
      try {
        return await this.inner.run(work);
      } catch (error) {
        if (!(error instanceof ReservationTransientAbort) ||
            attempt === this.maxAttempts) {
          throw error;
        }
        // Backoff + jitter + deadline được thêm ở implementation thật.
      }
    }
    throw new Error("Không thể tới nhánh này");
  }
}
~~~

`ReservationTransientAbort` là loại lỗi trung lập công nghệ thuộc application port; SQL adapter tạo nó **chỉ khi có bằng chứng giao dịch đã bị abort**, không map `ReservationCommitUnknown` thành loại này. Mã trên chỉ minh họa ranh giới retry, chưa phải implementation production vì thiếu backoff, deadline và chính sách cancellation.

**Câu hỏi quan trọng:** callback có thể chạy nhiều lần an toàn không? Nếu callback ghi log vô hại có thể bị ghi trùng; nếu gửi email/charge card hoặc thay biến global, retry có thể gây hại. Với ví dụ, các thay đổi database rollback cùng nhau, event ID được tạo **trước `run()`** và không gọi SDK ngoài trong callback.

### 17.2. Retry result `CONFLICT` khác retry transient abort

`CONFLICT` do optimistic version không khớp sau khi order đã đổi là kết quả nghiệp vụ cần **đọc lại và đánh giá ý định**, không phải lỗi database tạm thời. Không tự retry cùng snapshot cũ để “ép thành công”.

`INSUFFICIENT_STOCK` cũng không phải tín hiệu để transaction manager tự thử lại 100 lần. Nếu sản phẩm hỗ trợ chờ bổ sung hàng, đó là một **workflow nghiệp vụ khác** (chờ nhập kho, reservation timeout, queue), không phải retry kỹ thuật vô hạn.

### 17.3. Idempotency khi kết quả commit chưa rõ

Giả sử database đã commit nhưng kết nối bị mất khi trả ACK. Client gọi lại `ReserveOrderStock`:

- Nếu đọc thấy order `RESERVED` và đúng quyền, use case trả `ALREADY_RESERVED` và không tạo outbox mới.
- Nếu thấy `PLACED`, có thể xem xét chạy lại theo hợp đồng và trạng thái inventory.
- Nếu không thể đọc lại, cần giữ trạng thái **unknown**, thông báo phù hợp và đối soát vận hành.

Đây là idempotency theo **trạng thái order** trong ví dụ một chiều. Với API tạo resource/thu tiền, chỉ đọc trạng thái thường chưa đủ; cần lưu **operationId/idempotency key** cùng kết quả và bảo đảm unique, kể cả response retry.

## 18. Khi một transaction không thể bao trùm mọi thành phần

### 18.1. Nhiều database trong một workflow

Một đơn hàng ở database A và tài khoản điểm thưởng ở database B không tự dùng chung transaction chỉ vì hai repository đều được đặt vào `ReservationTxScope`. Nếu hai connection/DB không có distributed transaction protocol với cam kết cụ thể, local UoW **không thể hứa all-or-nothing**.

Các lựa chọn:

- Thiết kế lại ownership để các thay đổi thật sự cần nguyên tử cùng nằm trong một database/aggregate boundary khi khả thi.
- Dùng **outbox + event-driven workflow**, eventual consistency và idempotent consumer.
- Dùng **saga/process manager** với các bước được ghi trạng thái, timeout và bù trừ.
- Dùng distributed transaction/2PC khi công nghệ và yêu cầu thực sự chấp nhận độ phức tạp, availability và vận hành của nó.

Không gọi hai local transaction nối tiếp rồi đặt tên `DistributedUnitOfWork`, vì lỗi giữa hai lần commit vẫn để trạng thái nửa vời.

### 18.2. Kết hợp payment gateway bên ngoài

Ví dụ đặt hàng cần thu tiền qua payment SDK:

~~~text
Local DB transaction: lưu order + outbox "PaymentRequested"
        ↓ sau COMMIT
Worker/process manager: gọi payment provider với idempotency key
        ↓
Local DB transaction: lưu payment result + cập nhật order + outbox
~~~

Đây là một quy trình **nhiều bước, eventual consistency**; không phải một transaction ACID kéo dài qua hai service. Cần xác định chính sách giữ hàng khi payment failed, timeout hoặc webhook đến trùng, và cơ chế bù/trả hàng.

### 18.3. Saga không phải một lệnh rollback toàn hệ thống

Một bù trừ như **release reservation** là một nghiệp vụ mới, có thể thất bại do inventory đã đổi. Vì vậy saga cần lưu trạng thái, retry, dedup, giới hạn thời gian, alert và khả năng đối soát. Application/domain phải định nghĩa ý nghĩa bù trừ; adapter chỉ hiện thực gọi DB/SDK.

## 19. So sánh các cách triển khai trong thực tế

| Tiêu chí | Atomic operation port | UoW callback port | Ambient transaction / AsyncLocalStorage |
| --- | --- | --- | --- |
| Use case quyết định phạm vi multi-repository. | Hạn chế; một operation gói sẵn. | **Rõ và trực tiếp.** | Có thể, nhưng phạm vi thường ẩn. |
| Application biết driver cụ thể. | Không, nếu port đúng. | Không, nếu scope chỉ dùng interface. | Không nhất thiết, nhưng dễ rò API transaction context. |
| Dễ unit test logic trong callback. | Cần fake operation có nghĩa. | Tốt với fake UoW và scoped ports. | Khó theo dõi context nếu implicit. |
| Vòng đời connection. | Adapter sở hữu. | Adapter UoW sở hữu. | Context manager/DI sở hữu, cần kiểm soát kỹ. |
| Dễ tránh nested transaction sai. | Tốt nếu operation đóng kín. | Cần quy ước outer owner. | Khó nếu service tự bắt đầu transaction. |
| Rủi ro logic nghiệp vụ rơi vào SQL adapter. | Cao hơn nếu operation quá tổng quát/lớn. | Ít hơn vì interactor điều phối rõ. | Tùy cách code, dễ che đi coupling. |
| Thích hợp | Một thao tác atomic đơn, SQL đã tối ưu. | Nhiều scoped capabilities cần commit chung. | Framework lớn đã có transaction context đáng tin và test đầy đủ. |

**Không có công thức “mỗi use case phải có một UoW class”.** Lựa chọn tốt là loại port nhỏ nhất nhưng thể hiện đầy đủ cam kết nghiệp vụ và giữ hướng phụ thuộc đúng. Khi use case chỉ cần một câu `UPDATE ... WHERE version=?`, repository operation atomically có thể đủ; khi phối hợp order, inventory và outbox, callback UoW thể hiện ranh giới rõ hơn.

## 20. Unit test domain và application: rollback cần một fake biết transaction

Một mock chỉ kiểm tra `uow.run` đã được gọi **không đủ**. Với nhánh thiếu SKU sau một số lệnh ghi, fake UoW nên **staging các thay đổi**: callback resolve thì commit bản sao, throw thì bỏ bản sao. Đây là một mô hình giả nhỏ giúp test interactor, không thay thế transaction của database.

### 20.1. Unit test entity trước

~~~ts
// domain/order.test.ts (minh họa với node:assert)
import { strict as assert } from "node:assert";
import { Order, OrderNotReservable, InvalidOrder } from "./order";

const snapshot = {
  id: "ORDER-7",
  tenantId: "TENANT-1",
  customerId: "CUSTOMER-1",
  status: "PLACED" as const,
  lines: [
    { sku: "SKU-A", quantity: 2 },
    { sku: "SKU-B", quantity: 3 },
  ],
};

const order = Order.restore(snapshot);
order.reserve();
assert.equal(order.status, "RESERVED");
assert.throws(() => order.reserve(), OrderNotReservable);

const cancelled = Order.restore({
  ...snapshot, status: "CANCELLED",
});
assert.throws(() => cancelled.reserve(), OrderNotReservable);
assert.equal(cancelled.status, "CANCELLED");

assert.throws(() => Order.restore({
  ...snapshot,
  lines: [
    { sku: "SKU-A", quantity: 2 },
    { sku: "SKU-A", quantity: 3 },
  ],
}), InvalidOrder);
~~~

Domain test không khởi động database, transaction manager hoặc message broker. Một lỗi tính quota/hạn mức ở domain cần được kiểm thử tại đây, không chỉ trong SQL integration test.

### 20.2. Fake UoW có commit và rollback staging

~~~ts
// application/reserve-order-stock.test.ts
import { strict as assert } from "node:assert";
import { Order, type OrderState } from "../domain/order";
import { ReserveOrderStock } from "./reserve-order-stock";
import type {
  ReservationUnitOfWork, ReservationTxScope,
  OrderStockReservedEvent,
} from "./reservation-unit-of-work";

type FakeState = {
  status: OrderState;
  version: number;
  reserved: Record<string, number>;
  outbox: OrderStockReservedEvent[];
};

class InMemoryReservationUow implements ReservationUnitOfWork {
  state: FakeState = {
    status: "PLACED",
    version: 7,
    reserved: { "SKU-A": 0, "SKU-B": 0 },
    outbox: [],
  };
  onHandB = 10;
  forceConflict = false;
  failOutbox = false;
  commits = 0;
  rollbacks = 0;

  async run<T>(
    work: (scope: ReservationTxScope) => Promise<T>,
  ): Promise<T> {
    // Staging: cùng một bản sao trong mọi scoped port.
    const draft: FakeState = {
      status: this.state.status,
      version: this.state.version,
      reserved: { ...this.state.reserved },
      outbox: [...this.state.outbox],
    };
    const self = this;
    const scope: ReservationTxScope = {
      orders: {
        async findInTenant(id, tenantId) {
          if (id !== "ORDER-7" || tenantId !== "TENANT-1") {
            return null;
          }
          return {
            order: Order.restore({
              id: "ORDER-7",
              tenantId: "TENANT-1",
              customerId: "CUSTOMER-1",
              status: draft.status,
              lines: [
                { sku: "SKU-A", quantity: 2 },
                { sku: "SKU-B", quantity: 3 },
              ],
            }),
            version: draft.version,
          };
        },
        async markReservedIfVersion(args) {
          if (self.forceConflict ||
              args.tenantId !== "TENANT-1" ||
              args.customerId !== "CUSTOMER-1" ||
              args.orderId !== "ORDER-7" ||
              draft.status !== "PLACED" ||
              args.expectedVersion !== draft.version) {
            return false;
          }
          draft.status = "RESERVED";
          draft.version += 1;
          return true;
        },
      },
      inventory: {
        async reserveAvailable(args) {
          if (args.tenantId !== "TENANT-1") return false;
          const onHand = args.sku === "SKU-A" ? 10 :
            args.sku === "SKU-B" ? self.onHandB : 0;
          const current = draft.reserved[args.sku] ?? 0;
          if (onHand - current < args.quantity) return false;
          draft.reserved[args.sku] = current + args.quantity;
          return true;
        },
      },
      outbox: {
        async append(event) {
          if (self.failOutbox) throw new Error("Injected outbox fault");
          draft.outbox.push(event);
        },
      },
    };

    try {
      const result = await work(scope);
      this.state = draft; // COMMIT fake sau callback.
      this.commits++;
      return result;
    } catch (error) {
      this.rollbacks++; // Bỏ draft => ROLLBACK fake.
      throw error;
    }
  }
}

const actor = {
  tenantId: "TENANT-1",
  customerId: "CUSTOMER-1",
  permissions: ["order:reserve-stock"],
};
const request = { orderId: "ORDER-7", actor };
const clock = { nowEpochMs: () => 20_000 };
const ids = { next: () => "EVENT-7" };
~~~

**Fake này giả định một quá trình xử lý tuần tự**, không khóa thật giữa các process, không có SQL isolation, không crash và không thể tái hiện lỗi commit ACK. Nó đủ để unit test **lựa chọn nhánh và yêu cầu rollback của interactor**, nhưng chỉ DB integration test mới chứng minh atomicity thực tế.

### 20.3. Khi thiếu SKU thứ hai, SKU thứ nhất phải rollback

~~~ts
// Cùng tệp test, dùng helper/biến từ mục 20.2.
const insufficient = new InMemoryReservationUow();
insufficient.onHandB = 2; // SKU-B cần 3.

const result = await new ReserveOrderStock(
  insufficient, clock, ids,
).execute(request);

assert.deepEqual(result, {
  ok: false,
  code: "INSUFFICIENT_STOCK",
});
assert.equal(insufficient.state.status, "PLACED");
assert.equal(insufficient.state.version, 7);
assert.deepEqual(insufficient.state.reserved, {
  "SKU-A": 0,
  "SKU-B": 0,
});
assert.equal(insufficient.state.outbox.length, 0);
assert.equal(insufficient.rollbacks, 1);
assert.equal(insufficient.commits, 0);
~~~

Nếu interactor sai và `return {ok:false}` sau khi đã giữ SKU-A, fake sẽ **commit draft** và assertion dự trữ 0 thất bại. Đó là một regression test rất cụ thể cho bẫy **Result pattern không tự rollback**.

### 20.4. Khi outbox lỗi, không được giữ stock hoặc đổi order

~~~ts
const failure = new InMemoryReservationUow();
failure.failOutbox = true;

await assert.rejects(
  new ReserveOrderStock(failure, clock, ids).execute(request),
  /Injected outbox fault/,
);

assert.equal(failure.state.status, "PLACED");
assert.equal(failure.state.version, 7);
assert.equal(failure.state.reserved["SKU-A"], 0);
assert.equal(failure.state.reserved["SKU-B"], 0);
assert.equal(failure.state.outbox.length, 0);
assert.equal(failure.rollbacks, 1);
~~~

Test giả lập lỗi outbox tại cuối callback và xác minh **không có ghi một phần nào sống sót** trong fake. Nó **không chứng minh** SQL transaction thật đã rollback; integration test phải tạo lỗi outbox thực (ví dụ constraint/trigger/test double driver) rồi đọc lại các bảng.

### 20.5. Commit thành công và gọi lại không tạo event trùng

~~~ts
const success = new InMemoryReservationUow();
const useCase = new ReserveOrderStock(success, clock, ids);

assert.deepEqual(await useCase.execute(request), {
  ok: true,
  orderId: "ORDER-7",
  outcome: "RESERVED",
});
assert.equal(success.state.status, "RESERVED");
assert.equal(success.state.version, 8);
assert.deepEqual(success.state.reserved, {
  "SKU-A": 2,
  "SKU-B": 3,
});
assert.equal(success.state.outbox.length, 1);

assert.deepEqual(await useCase.execute(request), {
  ok: true,
  orderId: "ORDER-7",
  outcome: "ALREADY_RESERVED",
});
assert.equal(success.state.outbox.length, 1);
assert.deepEqual(success.state.reserved, {
  "SKU-A": 2,
  "SKU-B": 3,
});
~~~

Với ứng dụng thật, repeated request phải đi qua authentication, authorization và một UoW thật. Trạng thái `ALREADY_RESERVED` giúp giảm double reservation sau **một commit đã được lưu**; nếu workflow cần idempotency theo request ID, phải thêm contract lưu kết quả theo operation key.

### 20.6. Conflict sau một số lần giữ cũng phải rollback

~~~ts
const conflictUow = new InMemoryReservationUow();
conflictUow.forceConflict = true;

assert.deepEqual(
  await new ReserveOrderStock(
    conflictUow, clock, ids,
  ).execute(request),
  { ok: false, code: "CONFLICT" },
);
assert.deepEqual(conflictUow.state.reserved, {
  "SKU-A": 0, "SKU-B": 0,
});
assert.equal(conflictUow.state.outbox.length, 0);
assert.equal(conflictUow.rollbacks, 1);
~~~

Với actor thiếu quyền, nên assert UoW **không được gọi**, và với order thuộc tenant khác nên trả `NOT_FOUND`. Dùng fake có bộ đếm để kiểm chứng **không phát sinh write trước khi xác minh quyền**.

## 21. Adapter contract và integration tests: chứng minh transaction thật

Một UoW fake có thể “rollback” chỉ bằng cách bỏ bản sao. Điều đó không chứng minh các concrete repositories dùng cùng connection, SQL locking hoạt động hay COMMIT thật chờ đủ. Vì vậy cần test với database phù hợp môi trường triển khai.

### 21.1. Ma trận tối thiểu

| Tình huống | Cần chứng minh | Loại test |
| --- | --- | --- |
| SKU A đủ, SKU B thiếu. | Không tăng reserved của A/B, order vẫn PLACED, outbox rỗng. | Use case fake + DB integration. |
| Order version đổi giữa đọc và ghi. | Stock rollback, outbox không được ghi. | Concurrency integration. |
| Chèn outbox vi phạm constraint. | Transaction rollback order + inventory. | DB integration. |
| SQL adapter callback trả success nhưng COMMIT thất bại. | `run()` không resolve success. | Transaction host integration/fault injection. |
| Statement SQL lỗi nhưng callback vẫn throw. | ROLLBACK được gọi, lỗi gốc không bị nuốt. | Adapter test. |
| DB permission lỗi. | `ReservationStoreMisconfigured`, không `FORBIDDEN`. | Error mapping + integration tùy điều kiện. |
| Callback ném `AbortReservation`. | UoW rollback rồi rethrow **đúng tín hiệu**. | Adapter contract test. |
| Session được dùng sau callback. | Guard từ chối hoặc driver báo lỗi rõ. | Adapter lifecycle test. |
| Hai request reserve cùng SKU ít hàng. | Không oversell; tối đa số đơn cho phép được commit. | Concurrency DB integration. |
| Hai request reserve cùng order. | Tối đa một lần chuyển PLACED→RESERVED; không có hai outbox event tương ứng. | Concurrency DB integration. |
| Worker giao outbox event hai lần. | Consumer dedup/idempotent theo eventId. | Worker contract/integration. |
| Mất ACK ngay khi COMMIT. | Không giả định đã rollback; có đường đối soát. | Fault-injection/chaos test có kiểm soát. |

### 21.2. Integration test rollback qua ba bảng

Với database tách biệt cho test:

1. Insert order `PLACED` version 7 và hai dòng hàng.
2. Insert inventory với SKU-A còn đủ, SKU-B thiếu.
3. Chạy `ReserveOrderStock.execute()`.
4. Kiểm tra result `INSUFFICIENT_STOCK`.
5. Dùng **một connection mới** đọc `inventory.reserved`, `orders.status/version` và `outbox`.
6. Xác minh reserved vẫn bằng 0, order vẫn PLACED/version 7, không có outbox event.

**Vì sao đọc bằng connection mới?** Để chứng minh trạng thái **đã commit/rollback nhìn thấy từ ngoài transaction**, không chỉ đọc dữ liệu staging/session cũ.

### 21.3. Tạo lỗi outbox sau khi inventory và order đã update

Có thể dùng một constraint hoặc một adapter fault injection chỉ dành cho môi trường test để làm `INSERT outbox` thất bại. Kỳ vọng:

~~~text
BEGIN
UPDATE inventory SKU-A       -- tác động 1 row, chưa commit
UPDATE inventory SKU-B       -- tác động 1 row, chưa commit
UPDATE orders                -- tác động 1 row, chưa commit
INSERT outbox                 -- FAIL
ROLLBACK                     -- tất cả thay đổi bị hủy
~~~

Đọc lại mọi bảng từ connection khác. Nếu một repository dùng autocommit ngoài transaction, test sẽ phát hiện `reserved` hoặc `status` đã bị thay đổi dù outbox thất bại.

### 21.4. Kiểm thử concurrency có barrier, không dùng sleep may rủi

Giả sử chỉ có 3 đơn vị SKU-X còn khả dụng, hai order độc lập đều yêu cầu 2 đơn vị. Dùng hai connection/transaction riêng, điều khiển đồng thời:

1. T1 và T2 bắt đầu từ một trạng thái stock giống nhau.
2. T1 giữ SKU-X bằng conditional UPDATE và chưa commit.
3. T2 thử giữ SKU-X trên connection khác; tùy DB/isolation, T2 đợi, bị serialization abort hoặc sau T1 commit trả 0 row.
4. T1 commit thành công; T2 không được commit một reservation khiến `reserved > on_hand`.
5. Kiểm tra số order RESERVED, inventory, outbox và version tương ứng.

Dùng barrier/driver hooks/test container phù hợp để tạo lịch xác định; không dùng `sleep(10)` làm bảo đảm thứ tự. Nếu dùng `SERIALIZABLE`, test phải chấp nhận loại lỗi abort/retry theo contract, nhưng **không chấp nhận oversell hoặc state nửa vời**.

### 21.5. Thử trường hợp COMMIT unknown không thể giả bằng một `throw` tùy ý

Nếu fake `run` ném lỗi trước COMMIT, đó là rollback/failure đã biết; **không giống** mất ACK sau khi server COMMIT. Một fault test thực tế cần mô phỏng mất kết nối ngay sát COMMIT, hoặc test wrapper SQL với kết quả `outcomeUnknown=true`, rồi kiểm tra outer handler/đối soát **không tự khẳng định rollback**.

Khi không đủ điều kiện tạo lỗi mạng thật, hãy mô tả giới hạn test trung thực. Không dùng fake unit test để tuyên bố hệ thống đã chứng minh được exactly-once hoặc khả năng đối soát mọi lỗi phân tán.

### 21.6. Architecture test bảo vệ Dependency Rule

Các ràng buộc tĩnh nên được kiểm tra:

- `domain` không import `infrastructure`, ORM, SQL transaction client, HTTP hoặc message broker.
- `application` chỉ import domain và các port/contract thuộc vòng trong.
- `SqlReservationUnitOfWork` phụ thuộc vào `ReservationUnitOfWork` interface, **không ngược lại**.
- HTTP adapter chỉ thấy `ReserveOrderStockInputBoundary`; không có `PrismaClient`/`pg.Pool` trong handler.
- `OrderStockReservedEvent` là dữ liệu theo hợp đồng, không phải Kafka SDK message.
- Không có vòng import `application → sql-adapter → application concrete implementation`; composition root là nơi nối hai phía.

Static import tests không chứng minh rollback hay isolation, nhưng giúp ngăn logic hạ tầng trôi vào use case sau những lần refactor.

## 22. Những lỗi thiết kế dễ gặp khi áp dụng Unit of Work

### 22.1. Tạo transaction cho từng repository call

~~~ts
await inventoryRepo.reserve(...); // Tự commit transaction 1.
await orderRepo.markReserved(...); // Tự commit transaction 2.
await outboxRepo.append(...);      // Tự commit transaction 3.
~~~

Không có atomicity chung. Cần đưa cả ba vào **cùng transaction scope** hoặc một atomic operation port phù hợp.

### 22.2. Use case import transaction client của ORM

~~~ts
import type { Prisma } from "@prisma/client";
type AppTx = Prisma.TransactionClient; // Sai hướng phụ thuộc.
~~~

Không đổi module chứa type sang tên `application/ports.ts` là đủ; port vẫn phụ thuộc Prisma. Hãy khai báo các capability thuộc application, còn Prisma adapter chuyển đổi.

### 22.3. Trả `ok:false` sau khi đã có write

~~~ts
return uow.run(async (tx) => {
  await tx.inventory.reserveAvailable(...);
  return { ok: false, code: "OUT_OF_STOCK" };
});
~~~

Nếu callback resolve, UoW có thể commit. Phải **throw abort** sau một phần write, hoặc dùng explicit `Abort`/`Commit` protocol đã được UoW hỗ trợ.

### 22.4. Catch exception bên trong callback rồi tiếp tục

~~~ts
return uow.run(async (tx) => {
  try {
    await tx.outbox.append(event);
  } catch (error) {
    logger.warn("Bỏ qua lỗi outbox");
  }
  return { ok: true };
});
~~~

Nếu outbox là một phần bắt buộc của transaction, việc nuốt lỗi và commit state mà không có event sẽ vi phạm cam kết. Log có thể được ghi, nhưng lỗi phải làm rollback hoặc được xử lý bằng cơ chế tương đương, không biến thành “thành công một phần” vô tình.

### 22.5. Mở transaction rồi gửi HTTP/payment/email

I/O ngoài transaction làm kéo dài lock, không rollback cùng DB và có thể gây side effect trước khi biết commit. Dùng outbox/saga hoặc thiết kế ranh giới khác.

### 22.6. Dùng một current transaction field singleton

Session của request A có thể bị B ghi đè; rollback/commit có thể áp vào sai connection. Dùng transaction/session local mỗi invocation, scoped repositories nhận session tường minh.

### 22.7. Nested transaction “commit riêng” bên trong outer UoW

Inner DB transaction trên connection khác có thể commit dù outer rollback. Định nghĩa rõ owner outer transaction, không cho helper tự mở transaction mới nếu cần chung atomicity.

### 22.8. Fake UoW không thực hiện rollback

Một fake chỉ gọi callback và lưu thay đổi trực tiếp vào shared map có thể làm test hiểu sai về hợp đồng. Với unit test cần mô phỏng staging và rollback hoặc assert từng thao tác; DB integration test vẫn bắt buộc để chứng minh cơ chế thật.

### 22.9. Xem deadlock/serialization abort là version conflict của khách

Deadlock do database lên lịch lock, không nhất thiết do client gửi version cũ. Có thể retry **toàn transaction** có giới hạn khi chắc chắn abort, không nhất thiết trả mã `CONFLICT` yêu cầu người dùng cập nhật UI.

### 22.10. Đọc lỗi timeout như “chưa ghi”

Mất ACK khi COMMIT không chứng minh rollback. Cần `ReservationCommitUnknown`/trạng thái tương đương và idempotency/đối soát phù hợp, không phát lại hiệu ứng không thể rollback.

### 22.11. Cho scoped repository trả entity sống sau commit

Entity/ORM proxy còn gắn transaction đã đóng có thể lazy-load hoặc bị sửa ngoài boundary. Trả application DTO bất biến, hoặc entity chỉ dùng trong transaction; không đưa session/query builder ra view/controller.

### 22.12. Đổi mọi SQL exception thành một mã nghiệp vụ

`StoreMisconfigured` không phải `FORBIDDEN` của actor; `CorruptReservationData` không phải `NOT_FOUND`; SQL constraint/serialization failure cần phân loại theo ngữ cảnh, không parse message tùy tiện.

### 22.13. Dùng SERIALIZABLE để thay toàn bộ domain invariant

Isolation mạnh không tự định nghĩa ai được giữ hàng, trạng thái nào hợp lệ, idempotency, outbox và quyền truy cập. Domain/use case vẫn quyết định chính sách, SQL bảo vệ race tại thời điểm ghi.

### 22.14. Hứa “exactly once” chỉ vì có outbox

Outbox giúp lưu **ý định phát sự kiện** cùng DB transaction. Worker có thể publish trùng sau crash; consumer cần idempotent processing hoặc dedup theo hợp đồng. Không đánh đồng DB atomicity với broker delivery.

## 23. Lộ trình refactor từ transaction phân tán sang UoW rõ ràng

Giả sử code cũ:

~~~ts
// Sai: ba repository commit độc lập, rồi gửi email trực tiếp.
async function reserveOrder(orderId: string) {
  await inventoryService.reserveLines(orderId);
  await orderRepository.setReserved(orderId);
  await emailClient.sendReserved(orderId);
  return { ok: true };
}
~~~

Có thể refactor theo thứ tự:

1. **Xác định bất biến cần giữ:** stock, state order và outbox phải commit/rollback cùng nhau; email/fulfillment là tác động sau commit.
2. **Ghi lại behavior/lỗi hiện có:** thiếu SKU thứ ba, version conflict, DB lỗi, outbox lỗi, actor khác tenant, retry request.
3. **Viết test tái hiện thành công một phần:** giữ SKU-A rồi fail SKU-B, order/outbox phải không đổi.
4. **Tách policy vào domain:** `Order.reserve()` và quy tắc stock; không để service adapter tự quyết định trạng thái.
5. **Định nghĩa input boundary/DTO:** actor từ nguồn tin cậy, `orderId`, result codes trung lập HTTP/SQL.
6. **Thiết kế output ports scoped:** `TxOrderRepository`, `TxInventoryRepository`, `TxOutboxWriter` có hậu điều kiện rõ.
7. **Chọn atomic port hay UoW callback:** dựa trên số capability cần use case phối hợp và mức độ kiểm soát transaction.
8. **Viết UoW adapter chung một session:** wrapper mở transaction, commit/rollback, cleanup; không share session theo singleton field.
9. **Thay SQL read-check-write bằng conditional UPDATE/locking:** bảo vệ available stock và order version.
10. **Thêm outbox trong cùng transaction:** không gửi network trước khi commit.
11. **Chỉnh control flow:** `return` trước writes là an toàn; sau writes muốn rollback phải `throw` hoặc dùng abort protocol.
12. **Phân loại driver failures:** transient abort, unavailable, misconfigured, corrupt và unknown commit.
13. **Kiểm thử từng tầng:** domain unit, use case fake UoW staging, SQL adapter contract, DB rollback/concurrency.
14. **Kiểm tra runtime thực:** isolation level, pool lifetime, lock time, timeout, query plan và commit ACK.
15. **Thu gọn controller:** chỉ gọi input boundary và map result, không trực tiếp gọi transaction client.
16. **Xóa đường cũ:** không để một route còn reserve ngoài UoW hoặc gửi email trực tiếp.
17. **Thiết lập quan sát/đối soát:** request ID, event ID, số rollback, transient abort, commit unknown và outbox lag, không log PII.

### 23.1. Ghi lại quyết định kiến trúc

Một ADR ngắn có thể có nội dung:

~~~text
Decision: ReserveOrderStock dùng ReservationUnitOfWork.run(callback).
Atomic scope: inventory rows + order status/version + outbox row.
Port owner: application; SQL implementation: infrastructure.
Commit semantics: run resolves only after database COMMIT confirmed.
Abort semantics: callback throws => rollback; result failure returned
                 after earlier write is forbidden by convention.
Concurrency: conditional stock UPDATE, order version CAS.
External actions: worker consumes outbox after commit.
Retry: confirmed serialization/deadlock abort only, bounded.
Unknown COMMIT: special fault; reconcile, do not blindly retry.
Validation: fake staged UoW + real database integration tests.
Alternative considered: one atomic SQL operation port.
~~~

ADR ghi **cam kết kỹ thuật và lý do chọn abstraction**, để khi đổi ORM không mất tính nguyên tử hoặc vô tình thêm một repository autocommit.

## 24. Bài tập thực hành

### Bài tập A — Chọn UoW hay atomic repository method

Use case thứ nhất chỉ đổi email của một profile với `UPDATE profiles WHERE id = ... AND version = ...`. Use case thứ hai giữ tồn kho 3 SKU, đổi order state và ghi outbox.

**Yêu cầu:** với mỗi use case, chọn kiểu output port ít phức tạp nhất nhưng đủ cam kết.

**Gợi ý:** Câu cập nhật profile đơn lẻ có thể dùng một phương thức repository nguyên tử. Giữ hàng nhiều repository và outbox phù hợp UoW callback hoặc một atomic operation port thật sự giữ mọi cam kết, tránh làm use case import transaction client.

### Bài tập B — Phân biệt return failure và throw abort

Trong `uow.run()`, callback đã gọi `reserveAvailable(SKU-A)` thành công. Lời gọi `reserveAvailable(SKU-B)` trả false. Developer viết `return { ok:false, code:"INSUFFICIENT_STOCK" }`.

**Yêu cầu:** điều gì có thể xảy ra và sửa thế nào?

**Gợi ý:** Callback resolve nên UoW sẽ commit phần đã giữ SKU-A. Sau khi đã ghi, ném `AbortReservation` để UoW rollback; catch **bên ngoài `run()`** rồi map thành result, hoặc sử dụng transaction API có protocol Abort explicit.

### Bài tập C — Ba repository, ba connection

`OrdersRepository` dùng transaction trên connection A; `InventoryRepository` lấy connection B từ pool ở autocommit; `OutboxWriter` ghi bằng connection C.

**Yêu cầu:** tại sao interface `UnitOfWork.run()` vẫn chưa đủ và test nào phát hiện?

**Gợi ý:** Tên interface không gộp các transaction. Cần cả ba scoped adapters dùng **cùng session/connection**. Ép outbox insert lỗi sau khi stock/order đã update rồi đọc lại mọi bảng từ connection khác; không thay đổi nào được commit.

### Bài tập D — Optimistic locking và oversell

Hai khách cùng giữ hai đơn vị SKU-A, kho chỉ còn ba đơn vị. Cả hai transaction cùng đọc `available=3`, sau đó cập nhật `reserved = reserved + 2` không điều kiện.

**Yêu cầu:** chỉ ra race và đề xuất SQL bảo vệ.

**Gợi ý:** Dùng `UPDATE inventory SET reserved=reserved+:q WHERE ... AND on_hand-reserved>=:q` với row count và transaction semantics đúng, thêm check constraint. Ít nhất một request phải không commit nếu tổng vượt tồn.

### Bài tập E — Outbox lỗi sau khi order đã đổi

Inventory và order update thành công trong transaction, nhưng `INSERT outbox` vi phạm unique constraint.

**Yêu cầu:** expected status/order, inventory, outbox sau khi xử lý?

**Gợi ý:** Callback ném lỗi, toàn bộ transaction rollback. Order trở lại PLACED, reserved trở lại mức cũ, không có event mới. Không catch lỗi rồi trả `RESERVED`.

### Bài tập F — Email trong transaction

Developer đề xuất:

~~~ts
await uow.run(async (tx) => {
  await tx.orders.markReservedIfVersion(...);
  await emailClient.send(...);
  await tx.outbox.append(...);
});
~~~

**Yêu cầu:** nêu hai rủi ro và đề xuất thiết kế khác.

**Gợi ý:** Email không rollback nếu DB rollback; cuộc gọi mạng kéo dài lock/transaction. Thay bằng outbox trong cùng DB transaction và worker gửi sau commit với retry/dedup.

### Bài tập G — Nested transaction trong service con

Interactor A mở UoW, gọi service B. B tự mở connection mới, ghi ledger và commit; sau đó A ném exception và rollback.

**Yêu cầu:** vì sao ledger vẫn có dữ liệu và cách khắc phục?

**Gợi ý:** Transaction B độc lập, outer rollback không undo. Để A làm owner, truyền scoped ports cho B, hoặc thiết kế một atomic operation thuộc cùng database UoW. Nếu liên quan hai service khác nhau, xem xét saga/outbox thay vì hứa local ACID.

### Bài tập H — Serialization failure và timeout khi COMMIT

Hai lỗi: (1) database trả rõ `40001` xác nhận transaction bị abort; (2) kết nối mất sau khi gửi COMMIT nhưng chưa có ACK.

**Yêu cầu:** khi nào có thể retry toàn transaction, khi nào phải đối soát trước?

**Gợi ý:** Trường hợp (1) có thể retry có giới hạn nếu callback an toàn và deadline còn. Trường hợp (2) không biết commit thành công hay không; dùng idempotency/đọc lại/đối soát, không coi như rollback chắc chắn.

### Bài tập I — Test fake không chứng minh rollback thật

Unit test dùng in-memory fake staging, thấy `rollbacks=1`, stock không đổi. SQL adapter thật gọi `inventoryRepo.reserve` bằng autocommit.

**Yêu cầu:** test nào còn thiếu?

**Gợi ý:** Integration test DB thật ép fail sau một số write rồi đọc bằng connection mới. Cần kiểm tra transaction/session identity và dữ liệu của order/inventory/outbox cùng rollback.

### Bài tập J — Request bị hủy khi database đã commit

HTTP client đóng kết nối lúc service đang gửi COMMIT. Server vẫn commit nhưng response không đến client. Client gửi lại thao tác.

**Yêu cầu:** đề xuất behavior an toàn cho `ReserveOrderStock` và giới hạn của giải pháp.

**Gợi ý:** Lần gọi lại đọc order đã RESERVED thì trả `ALREADY_RESERVED`, không giữ lần hai hay tạo event mới. Với workflow phức tạp hơn cần operation ID/idempotency key bền vững; đừng kết luận mọi request bị disconnect là rollback.

### Bài tập K — Dùng SERIALIZABLE cho mọi giao dịch

Một nhóm muốn đặt isolation mức cao nhất cho mọi query, không thêm version, không kiểm tra tồn kho và không test retry.

**Yêu cầu:** phản biện đề xuất này.

**Gợi ý:** SERIALIZABLE có thể tăng contention và serialization abort, không thay domain policy, authorization, conditional update, outbox hoặc idempotency. Chọn isolation theo invariant và đo trên DB thật; cần chiến lược retry confirmed abort.

### Bài tập L — Phụ thuộc sai chiều

Use case định nghĩa:

~~~ts
import type { Prisma } from "@prisma/client";

export interface ReservationUnitOfWork {
  run<T>(fn: (db: Prisma.TransactionClient) => Promise<T>): Promise<T>;
}
~~~

**Yêu cầu:** sửa chữ ký để giữ Dependency Rule.

**Gợi ý:** Application định nghĩa `ReservationTxScope` gồm `TxOrderRepository`, `TxInventoryRepository` và `TxOutboxWriter`; UoW `run<T>(work:(scope:ReservationTxScope)=>Promise<T>):Promise<T>`. Prisma adapter hiện thực scope ở vòng ngoài.

### Bài tập M — Kiểm soát rollback bằng kết quả có kiểu

Một nhóm không muốn ném exception để rollback nghiệp vụ; họ thiết kế `run()` nhận callback trả `{kind:"COMMIT",value}` hoặc `{kind:"ABORT",value}`.

**Yêu cầu:** hợp đồng UoW cần bảo đảm điều gì, test nào quan trọng?

**Gợi ý:** `ABORT` phải rollback trước khi trả kết quả; `COMMIT` chỉ trả value sau commit thành công; driver exception luôn rollback/được phân loại; scope không được dùng sau hoàn tất. Unit/adapter/integration tests chứng minh cả hai nhánh, đặc biệt ABORT sau khi đã ghi một phần.

### Bài tập N — Lưu trữ nằm ở hai database

Đơn hàng nằm ở DB-A, tồn kho ở DB-B, message broker ở dịch vụ C. Team đặt tất cả vào một class `GlobalUnitOfWork` rồi gọi ba API tuần tự.

**Yêu cầu:** chỉ ra cam kết sai và phương án thay thế.

**Gợi ý:** Một local UoW không tạo atomicity xuyên DB-A/DB-B/broker. Phải xác định ownership, saga/outbox/eventual consistency hoặc distributed transaction protocol thật nếu được hỗ trợ và cần thiết. Mỗi bước cần idempotency và bù trừ phù hợp.

## 25. Checklist review Unit of Work và transaction port

- [ ] Mục tiêu nghiệp vụ xác định rõ **những thay đổi phải commit/rollback cùng nhau**.
- [ ] Không mở transaction chỉ vì pattern yêu cầu; có lý do atomicity hoặc snapshot cụ thể.
- [ ] Application sở hữu `ReservationUnitOfWork` và scoped port interfaces; không import SQL/ORM.
- [ ] Domain entity không biết connection, transaction client, HTTP hoặc broker.
- [ ] `run()` được đặc tả rõ: callback resolve ⇒ commit, callback throw ⇒ rollback.
- [ ] `run()` chỉ resolve **sau khi COMMIT được xác nhận**, không trả success trước commit.
- [ ] UoW adapter dùng **cùng connection/session** cho các repository scoped của một invocation.
- [ ] Không có repository tự autocommit ngoài transaction khi workflow yêu cầu chung atomicity.
- [ ] Scoped ports chỉ chứa capability ứng dụng, không trả generic SQL query builder/ORM session.
- [ ] Các thay đổi sau một phần write gặp lỗi dùng **throw Abort** hoặc explicit abort protocol để rollback.
- [ ] Không catch rồi nuốt exception bắt buộc rollback bên trong callback.
- [ ] Không giữ entity/transaction scope mutable sau khi callback kết thúc.
- [ ] Không fire-and-forget I/O chưa await bên trong transaction.
- [ ] UoW singleton không lưu `currentSession` hoặc actor hiện tại trong shared mutable state.
- [ ] Có quy tắc cho nested UoW; tránh inner transaction commit độc lập ngoài ý muốn.
- [ ] Transaction có deadline/timeout và cleanup rõ ràng; không giữ lock khi chờ network/UI.
- [ ] Dữ liệu tồn kho được bảo vệ bằng conditional UPDATE/locking phù hợp, không chỉ SELECT rồi UPDATE mù.
- [ ] Order status và version được kiểm tra tại câu SQL ghi nguyên tử.
- [ ] Mọi đường sửa aggregate cập nhật version nhất quán.
- [ ] SKU được khóa theo thứ tự nhất quán nếu giúp giảm deadlock.
- [ ] Có database constraints bảo vệ giá trị âm và quan hệ reserved/onHand theo schema.
- [ ] Outbox cùng database transaction, không thay bằng gửi broker/email trực tiếp.
- [ ] Worker/consumer hỗ trợ at-least-once và dedup/idempotency.
- [ ] Không dùng local transaction để hứa rollback HTTP/payment/external service.
- [ ] Có saga/process manager/bù trừ nếu nhiều resource manager không dùng chung transaction.
- [ ] Có phân loại **confirmed transient abort**, unavailable, misconfigured, corruption và **unknown commit**.
- [ ] Không retry business conflict/insufficient stock vô hạn; retry confirmed abort theo deadline/backoff.
- [ ] Lỗi COMMIT mất ACK không được khẳng định đã rollback, có đường đối soát.
- [ ] Phân quyền tenant/actor được kiểm tra tại application và query/update scope phù hợp.
- [ ] HTTP adapter không nhận transaction client, không trả raw driver error hoặc dữ liệu nhạy cảm.
- [ ] Domain unit test xác minh state transition và invariant độc lập database.
- [ ] Use case fake UoW test kiểm chứng lỗi sau write gây **rollback**, không phải chỉ ghi nhận result.
- [ ] Adapter test chứng minh rollback/commit semantics và không nuốt exception gốc.
- [ ] DB integration test ép lỗi outbox/stock sau các write khác và kiểm tra rollback cả ba bảng.
- [ ] Concurrency test có barrier/2 connections xác minh không oversell và không có outbox trùng.
- [ ] Có kiểm tra commit unknown và retry/idempotency theo mức khả thi, không hứa exactly once khi chưa chứng minh.
- [ ] Architecture/static test giữ Dependency Rule và composition root là nơi nối concrete adapter.
- [ ] Observability có correlation ID, metrics rollback/abort/unknown, không log SQL params/PII tùy tiện.
- [ ] ADR hoặc contract document nói rõ isolation, transaction scope, giới hạn và phương án thay thế.

## Kết luận

**Unit of Work hoặc transaction port không phải một cách đặt tên khác cho `BEGIN`/`COMMIT`.** Giá trị của chúng trong Clean Architecture là cho phép application **diễn đạt ranh giới nhất quán cần thiết**, trong khi persistence adapter chịu trách nhiệm kết nối, khóa, isolation, commit, rollback và lỗi của driver theo Dependency Rule.

Với `ReserveOrderStock`, domain chỉ quyết định đơn có thể chuyển sang `RESERVED` hay không; interactor kiểm tra actor, điều phối các repository và yêu cầu một transaction bao trùm tồn kho, trạng thái order và outbox; `SqlReservationUnitOfWork` cấp các scoped ports trên cùng connection và chỉ trả kết quả thành công **sau commit**. Nếu hết hàng ở SKU cuối, optimistic conflict hoặc outbox thất bại, toàn bộ thay đổi phải rollback — **trả `ok:false` sau khi ghi một phần không tự làm được điều này**.

Một thiết kế đáng tin còn phải xử lý **lỗi commit không chắc chắn, idempotency, transaction isolation và các tác động ngoài database**. Fake UoW giúp kiểm tra luồng nghiệp vụ, nhưng integration test với DB thật mới chứng minh cam kết nguyên tử. Hãy chọn abstraction vừa đủ, không để entity/use case import ORM hoặc transaction manager, và không hứa ACID cho những hệ thống không cùng transaction. Đó là cách kiểm soát giao dịch mà vẫn giữ **lõi nghiệp vụ độc lập công nghệ, kiểm thử được và dễ thay đổi**.
