# Tách dữ liệu khỏi đối tượng mà vẫn giữ hợp đồng bên ngoài

> **Chương:** Chuyển đổi thiết kế  
> **Module:** DATA_ORIENTED_PROGRAMMING — tiếp cận thiết kế phần mềm từ hình dạng, vòng đời, hợp đồng và luồng dữ liệu; tách logic xử lý khỏi cấu trúc lưu dữ liệu, hạn chế trạng thái biến đổi khó kiểm soát và chỉ tối ưu bộ nhớ/locality, ECS, batch, SIMD khi có số đo.  
> **Trọng tâm:** Chuyển từ mô hình dữ liệu nằm trong object sang data store và system xử lý tách biệt, **không phá các API, giá trị quan sát được và cam kết vận hành mà người dùng thư viện/ứng dụng đang phụ thuộc**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **hợp đồng bên ngoài** với **cách tổ chức dữ liệu và mã nguồn bên trong**.
2. Lập danh mục hợp đồng của một class/service: constructor, method, property, identity, errors, serialization, side effects và lifetime.
3. Nhận biết lý do chuyển khỏi mô hình “mỗi object giữ toàn bộ dữ liệu và xử lý” khi cần thay đổi layout, xử lý theo lô hoặc chia sẻ dữ liệu giữa systems.
4. Sử dụng facade/adapter để giữ nguyên API trong khi trạng thái chuyển sang repository, table, SoA hoặc ECS store.
5. Viết phép biến đổi dữ liệu dạng pure function và phân định ranh giới mutation/transaction.
6. Giữ đúng aliasing, snapshot, copy, identity, stable IDs và quy tắc tồn tại của handle.
7. Bảo đảm hành vi khi có concurrent calls, retry, I/O và lỗi một phần không bị thay đổi ngoài hợp đồng.
8. Thiết kế kế hoạch di trú nhiều giai đoạn có kiểm thử liên phiên bản, canary, rollback và điều kiện contract.
9. Xây correctness gate gồm golden tests, contract tests, differential tests và invariant về count/ID/value.
10. Đo lợi ích end-to-end cùng chi phí chuyển đổi, allocation, GC, peak memory và bảo trì trước khi lựa chọn SoA/SIMD.
11. Liên hệ việc tách data khỏi object với ECS, dense/sparse arrays và batch systems mà không đánh đồng mọi bài toán với ECS.
12. Biết khi nào nên dừng ở mức adapter + plain data thay vì tự xây framework hoặc tối ưu bộ nhớ quá sớm.

## 2. Vấn đề: đổi kiến trúc nội bộ nhưng khách hàng vẫn gọi API cũ

Một thư viện ban đầu có class `Order`. Mỗi object giữ dữ liệu của một đơn hàng và tự xử lý các thao tác:

```ts
const order = new Order("O-10", 2500n, 2);
order.add(3);

console.log(order.id);             // "O-10"
console.log(order.getQuantity());  // 5
console.log(order.totalMinor());   // 12500n
console.log(order.snapshot());     // Dữ liệu hiện tại
```

Sau vài năm, backend có thể cần:

- Xử lý hàng trăm nghìn đơn trong batch.
- Nhận/snapshot dữ liệu từ queue, network và database.
- Chạy rule/validation ở nhiều ngữ cảnh mà không tạo rất nhiều object.
- Thay layout hoặc kết hợp cột nhằm tăng locality của hot loop.
- Tích hợp ECS hoặc hệ thống data-oriented khác.
- Kiểm soát mutation, audit và idempotency tốt hơn.

Ta muốn chuyển thành:

```text
Public API:
    Order.add(), Order.snapshot(), Order.totalMinor()
                         |
                         v
                   Facade / Adapter
                         |
                         v
               State store / Data tables
                         |
                         v
               Pure transforms / Systems
```

Nhưng nếu đổi trực tiếp cách gọi `order.add(3)` thành `addOrderLine(store, handle, 3)`, tất cả consumer dùng API cũ sẽ phải sửa. Đó là **migration phá hợp đồng bên ngoài**, dù thuật toán mới có thể nhanh hơn.

### 2.1. Mục tiêu chính xác

**Hợp đồng bên ngoài giữ nguyên; cấu trúc sở hữu dữ liệu và logic bên trong được phép thay đổi.**

Không có nghĩa mọi chi tiết của object cũ đều phải giữ mãi. Cần phân biệt:

- Chi tiết được **công bố, dùng thực tế hoặc được test như một hợp đồng**: phải giữ hoặc quản lý breaking change.
- Chi tiết nội bộ chưa công bố: có thể thay đổi nếu không làm khác hành vi có thể quan sát.
- Hành vi chưa rõ trong tài liệu nhưng consumer đang phụ thuộc: cần điều tra, không tự tuyên bố “không phải API”.

### 2.2. Hai hướng migration

| Hướng | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| **Big bang rewrite** | Thay toàn bộ class và callsites ngay | Hệ thống nhỏ, không có consumer độc lập, rủi ro thấp |
| **Incremental / branch by abstraction** | Giữ facade, đổi implementation và storage bên dưới theo pha | Nhiều client, dữ liệu lâu dài, cần canary/rollback |

Ở hệ thống có nhiều người dùng hoặc nhiều phiên bản chạy cùng lúc, đổi dần thường giúp quản lý rủi ro tốt hơn.

## 3. “Hợp đồng bên ngoài” bao gồm những gì?

API không chỉ là danh sách method names hay interface TypeScript. Hợp đồng có thể gồm nhiều lớp.

| Lớp | Ví dụ | Rủi ro khi chuyển dữ liệu |
| --- | --- | --- |
| Signature | `new Order(id, price, qty)` | Thay constructor bằng factory bắt caller sửa |
| Tên và kiểu trả về | `totalMinor(): bigint` | Đổi sang `number` mất precision |
| Postconditions | `add(3)` tăng đúng 3 | Bị mất write khi batch flush |
| Errors | Invalid units phải throw `RangeError` | Đổi sang silent clamp hoặc rejection |
| Error timing | Throw ngay khi gọi `add` | Chuyển lỗi sang lúc `await flush` |
| Mutation visibility | `getQuantity` thấy thay đổi ngay | Write-back trì hoãn |
| Identity | `order.id` ổn định | Slot reuse tạo ID trùng hoặc sai |
| Object semantics | `order1 === order1`, `instanceof Order` | Trả plain DTO thay class |
| Snapshot/aliasing | `snapshot()` là bản chụp độc lập | Trả view live, caller mutate storage |
| Ordering | Sự kiện `add` rồi `cancel` | Batch sort lại thao tác |
| Serialization | `JSON.stringify(order)` dùng schema cũ | BigInt/raw columns không encode được |
| Side effects | Event được phát sau commit | Di chuyển logic khiến publish trước commit |
| Concurrency | Hai yêu cầu cùng cập nhật đúng thứ tự/revision | Lost update, data race |
| Lifecycle | Handle không hợp lệ sau release/destroy | Stale reference trỏ entity khác |
| Performance/SLO | API từng đáp ứng deadline | Adapter tăng copy/GC quá cao |
| Security | Permission checks trước mutation | Bypass vì gọi thẳng system nội bộ |

**Có thể một phần được quyết định là ngoài phạm vi hợp đồng** — chẳng hạn consumers không được introspect private fields — nhưng phải ghi quyết định đó.

### 3.1. Hợp đồng TypeScript không thay runtime

```ts
type OrderPort = {
  readonly id: string;
  add(units: number): void;
  getQuantity(): number;
  totalMinor(): bigint;
};
```

Interface hỗ trợ kiểm tra code TypeScript, nhưng không tự xác minh JSON đầu vào, runtime errors, concurrency hay cách một callback được gọi. Cần tests ở những ranh giới thực.

### 3.2. Hợp đồng của class khác hợp đồng của DTO

Một consumer có thể sử dụng:

```ts
if (order instanceof Order) {
  // Một số code phụ thuộc runtime constructor/prototype.
}
```

Nếu new implementation trả plain object có cùng properties, `instanceof` sẽ khác. Vì thế “shape giống nhau” không đủ với mọi public class.

Ngược lại, nếu boundary công khai chỉ gửi JSON object và cấm phụ thuộc prototype, thay class nội bộ bằng plain data có thể không phá hợp đồng.

## 4. Bắt đầu bằng bản đồ người dùng và đường dữ liệu

Trước khi sửa class, liệt kê ai tạo, đọc, ghi và serialize nó.

```mermaid
flowchart LR
  A["HTTP / UI / SDK callers"] --> F["Order public facade"]
  B["Batch imports"] --> F
  C["Message consumers"] --> F
  F --> M["Internal state / operations"]
  M --> D["DB / cache / event log"]
  M --> E["Reporting / analytics"]
```

Với mỗi consumer, tìm:

1. Cách tạo instance (constructor, factory, dependency injection).
2. Method/property được gọi và thứ tự gọi.
3. Có giữ reference lâu hoặc truyền qua worker không.
4. Có gọi `JSON.stringify`, spread, destructure, `Object.keys` hay dùng reflection không.
5. Có yêu cầu stable ID, revision và khả năng lưu/reload không.
6. Có side effects, log, event hoặc transaction liên quan không.
7. Có các phiên bản client/library cùng chạy không.
8. Có test/hợp đồng chính thức hoặc tình huống production đang phụ thuộc không.

Không đọc nguồn ngoài phạm vi được cấp quyền trong môi trường làm việc thực tế; ở đây danh sách là **phương pháp thiết kế**, không yêu cầu truy cập mã nguồn dự án khác.

### 4.1. Bảng inventory minh họa

| Consumer | Phụ thuộc | Mức ổn định cần giữ |
| --- | --- | --- |
| REST endpoint | `new Order`, `add`, `totalMinor` | Public API và lỗi |
| Admin UI | `snapshot` và JSON schema | Field names, types, freshness |
| Worker | `add` rồi `cancel` | Thứ tự/side effects |
| Analytics | Dữ liệu batch xuất ra | Count, ID, money totals |
| Persistence | DTO versioned | Có thể đọc dữ liệu cũ |
| Tests của khách hàng | `instanceof`, object reference | Constructor/prototype |
| ECS simulation | Mapping ID → dense slot | Handle/generation/lifetime |

Một ứng viên migration có thể thay đổi nội bộ mỗi hàng, nhưng phải chỉ ra cơ chế duy trì các phụ thuộc tương ứng.

## 5. Kiến trúc trước và sau: không nhầm tách data với từ bỏ encapsulation

### 5.1. Trước: object vừa giữ dữ liệu vừa thực thi logic

```text
Order instance A:
  id, unitPriceMinor, quantity, status
  add(), cancel(), totalMinor(), snapshot()

Order instance B:
  id, unitPriceMinor, quantity, status
  add(), cancel(), totalMinor(), snapshot()
```

Các instance tạo qua `new` sở hữu trạng thái riêng. Mã gọi bên ngoài thao tác thông qua methods.

### 5.2. Sau: data + operations + facade

```text
Order instance A ── handle A ──┐
Order instance B ── handle B ──┼─> OrderStore
Order instance C ── handle C ──┘     |
                                   v
                         OrderData records
                                   |
                                   v
                      Validate / Add / Cancel
                           Pure transforms
```

Lúc này:

- Facade cung cấp API cũ.
- Store sở hữu trạng thái, identity và lifecycle.
- Pure operations thực hiện logic trên plain data/immutable values hoặc một context có mutation boundaries rõ.
- Bên ngoài không biết storage dùng `Map`, `Array`, SoA hay ECS.

**Encapsulation không biến mất; nó chuyển từ “private fields ở mỗi object” sang “module boundary/facade có quyền kiểm soát data store”.**

### 5.3. Tách logic trước, đổi layout sau

Hai quyết định khác nhau:

1. **Tách logic và dữ liệu:** chuyển business rules thành hàm kiểm thử được, data model rõ ràng.
2. **Tối ưu biểu diễn:** từ records/Map sang SoA, dense arrays, ECS archetype, pool, SIMD.

Bước 1 có thể mang lợi ích về khả năng kiểm thử và quản lý state ngay cả khi không có speedup. Bước 2 chỉ đáng áp dụng khi đo đúng hotspot và có khả năng giữ semantics.

## 6. Đặc tả một hợp đồng Order dùng xuyên bài

Để so hai implementation, ta thống nhất domain:

- Constructor `new Order(id, unitPriceMinor, quantity)`.
- `id` là chuỗi 1–64 ký tự, không rỗng hoặc có khoảng trắng đầu/cuối.
- `unitPriceMinor` phải là `bigint` không âm.
- `quantity` là số nguyên an toàn dương.
- `getQuantity()` trả trạng thái mới nhất trong cùng process sau một call thành công.
- `add(units)` chỉ nhận số nguyên an toàn dương; nếu vượt `Number.MAX_SAFE_INTEGER`, ném `RangeError("QUANTITY_OVERFLOW")`.
- Khi `cancel()` thành công, `status` chuyển sang `CANCELLED`; gọi cancel lặp lại là no-op.
- Sau cancel, `add` ném `Error("ORDER_CANCELLED")`. Thứ tự kiểm tra với units được quy định: **kiểm tra trạng thái trước**, rồi tới units.
- `totalMinor()` trả `BigInt(quantity) * unitPriceMinor`. Trong ví dụ, cancel **không xóa total**; nó chỉ đổi status. Nếu business yêu cầu total sau cancel bằng 0, đó là hợp đồng khác phải được viết rõ.
- `snapshot()` trả object value độc lập, không cho caller sửa state trong Store qua snapshot.
- `toJSON()` trả schema ổn định, tiền dưới dạng decimal string (vì JSON không chứa BigInt trực tiếp).
- Một instance `Order` có identity theo reference; hai lần `new Order` với cùng business `id` vẫn là hai object khác nhau trong ví dụ. Store dùng **opaque handle** để tránh gộp nhầm hai object theo id.
- Không có method dispose trong phiên bản hợp đồng tối giản này; lifetime giải phóng object/store được xem riêng ở mục sau.

### 6.1. Shared types

```ts
type OrderStatus = "OPEN" | "CANCELLED";

type OrderSnapshot = Readonly<{
  id: string;
  unitPriceMinor: bigint;
  quantity: number;
  status: OrderStatus;
}>;

type OrderWireV1 = Readonly<{
  schemaVersion: 1;
  id: string;
  unitPriceMinor: string;
  quantity: number;
  status: OrderStatus;
}>;
```

### 6.2. Shared validation rules

```ts
function requireId(id: string): void {
  if (
    typeof id !== "string" ||
    id.length === 0 ||
    id.length > 64 ||
    id.trim() !== id
  ) {
    throw new RangeError("INVALID_ID");
  }
}

function requirePrice(value: bigint): void {
  if (typeof value !== "bigint" || value < 0n) {
    throw new RangeError("INVALID_PRICE");
  }
}

function requirePositiveUnits(
  value: number,
  errorCode = "INVALID_UNITS"
): void {
  if (!Number.isSafeInteger(value) || value <= 0) {
    throw new RangeError(errorCode);
  }
}
```

Type annotations không thay các kiểm tra runtime. Với input qua JSON, dùng `unknown` decoder và schema validation bổ sung; hàm trên mô tả preconditions trên các giá trị đã có type theo API nội bộ.

## 7. Baseline: class cũ giữ dữ liệu và xử lý

Code sau dùng tên `LegacyOrder` để có thể đặt cạnh ứng viên mới trong tài liệu; trong ứng dụng cũ, đây chính là implementation của export công khai `Order`.

```ts
class LegacyOrder {
  readonly id: string;

  private readonly unitPriceMinor: bigint;
  private quantity: number;
  private status: OrderStatus = "OPEN";

  constructor(
    id: string,
    unitPriceMinor: bigint,
    quantity: number
  ) {
    requireId(id);
    requirePrice(unitPriceMinor);
    requirePositiveUnits(quantity, "INVALID_QUANTITY");

    this.id = id;
    this.unitPriceMinor = unitPriceMinor;
    this.quantity = quantity;
  }

  getQuantity(): number {
    return this.quantity;
  }

  add(units: number): void {
    if (this.status === "CANCELLED") {
      throw new Error("ORDER_CANCELLED");
    }

    requirePositiveUnits(units);

    if (
      this.quantity >
      Number.MAX_SAFE_INTEGER - units
    ) {
      throw new RangeError("QUANTITY_OVERFLOW");
    }

    this.quantity += units;
  }

  cancel(): void {
    this.status = "CANCELLED";
  }

  totalMinor(): bigint {
    return BigInt(this.quantity) * this.unitPriceMinor;
  }

  snapshot(): OrderSnapshot {
    return Object.freeze({
      id: this.id,
      unitPriceMinor: this.unitPriceMinor,
      quantity: this.quantity,
      status: this.status
    });
  }

  toJSON(): OrderWireV1 {
    const value = this.snapshot();
    return {
      schemaVersion: 1,
      id: value.id,
      unitPriceMinor: value.unitPriceMinor.toString(),
      quantity: value.quantity,
      status: value.status
    };
  }
}
```

### 7.1. Baseline test nhanh

```ts
const oldOrder = new LegacyOrder("O-10", 2500n, 2);
const before = oldOrder.snapshot();

oldOrder.add(3);

console.log(oldOrder.getQuantity()); // 5
console.log(oldOrder.totalMinor());  // 12500n
console.log(before.quantity);        // 2, snapshot độc lập

oldOrder.cancel();
// oldOrder.add(1) phải ném ORDER_CANCELLED.
```

### 7.2. Những semantics có thể dễ bị bỏ sót

- `add` thay đổi trạng thái **ngay khi method trả về**.
- `totalMinor` không dùng `number` cho tổng tiền.
- Snapshot không trả reference tới mutable internal record.
- `toJSON` không đưa trực tiếp BigInt vào `JSON.stringify`.
- `cancel` idempotent.
- Nếu add quá giới hạn, quantity cũ không thay đổi.
- Thứ tự lỗi trong `add` được xác định.
- Hai object có cùng `id` không tự gộp state.

Một bản di trú “tối ưu” nhưng thay bất kỳ điểm nào trên đây cần được coi là thay hợp đồng, không chỉ refactor.

## 8. Bước tách thứ nhất: plain data và các phép xử lý thuần

Ta chuyển business rules thành các hàm chỉ phụ thuộc đầu vào và trả về giá trị mới. Chúng không biết storage là `Map`, table hay SoA.

### 8.1. Data model riêng

```ts
type OrderData = Readonly<{
  id: string;
  unitPriceMinor: bigint;
  quantity: number;
  status: OrderStatus;
}>;

function createOrderData(
  id: string,
  unitPriceMinor: bigint,
  quantity: number
): OrderData {
  requireId(id);
  requirePrice(unitPriceMinor);
  requirePositiveUnits(quantity, "INVALID_QUANTITY");

  return {
    id, unitPriceMinor, quantity, status: "OPEN"
  };
}
```

### 8.2. Pure operations giữ error policy

```ts
function addUnits(
  data: OrderData,
  units: number
): OrderData {
  if (data.status === "CANCELLED") {
    throw new Error("ORDER_CANCELLED");
  }

  requirePositiveUnits(units);

  if (
    data.quantity > Number.MAX_SAFE_INTEGER - units
  ) {
    throw new RangeError("QUANTITY_OVERFLOW");
  }

  return {
    ...data,
    quantity: data.quantity + units
  };
}

function cancelOrder(data: OrderData): OrderData {
  if (data.status === "CANCELLED") {
    return data;
  }

  return { ...data, status: "CANCELLED" };
}

function totalMinor(data: OrderData): bigint {
  return BigInt(data.quantity) * data.unitPriceMinor;
}
```

### 8.3. Tại sao dùng immutable return?

- Hàm có thể test không cần database hoặc world.
- Nếu ném lỗi, chưa có record mới được commit.
- Cùng input hợp lệ luôn trả cùng kết quả.
- Dễ so baseline với candidate.
- Có thể dùng operation với repository AoS, cache hoặc batch.

Đổi lại, `{...data}` tạo record mới. Với workload lớn, có thể dùng mutable arrays bên trong một transaction/ownership boundary để tránh allocation mỗi row. **Tư duy DOP không yêu cầu mọi mutation đều bị cấm**; yêu cầu là dữ liệu/hợp đồng và vị trí mutation rõ, có thể kiểm soát.

### 8.4. Không để business function tự phát event

```ts
// Không nên giấu I/O ngay trong phép cộng số lượng.
function addUnitsWithHiddenPublish(
  data: OrderData,
  units: number
): OrderData {
  const next = addUnits(data, units);
  // publishEvent(next) ở đây làm hàm mất tính thuần.
  return next;
}
```

Nếu event phải phát sau commit, đặt nó tại application orchestration/outbox. Một pure function có thể trả cả trạng thái mới và mô tả sự kiện dự định phát, nhưng không commit side effect bên trong hàm tính toán.


## 9. Store giữ dữ liệu, facade giữ API

Ở bước đầu, chưa cần SoA. `WeakMap` có thể chuyển trạng thái khỏi private fields của mỗi object mà vẫn giữ vòng đời gắn với chính facade.

### 9.1. Store theo object identity

```ts
class OrderStore {
  private readonly records = new WeakMap<object, OrderData>();

  attach(owner: object, initial: OrderData): void {
    if (this.records.has(owner)) {
      throw new Error("ORDER_ALREADY_ATTACHED");
    }
    this.records.set(owner, initial);
  }

  read(owner: object): OrderData {
    const data = this.records.get(owner);

    if (data === undefined) {
      throw new Error("ORDER_NOT_ATTACHED");
    }
    return data;
  }

  update(
    owner: object,
    operation: (data: OrderData) => OrderData
  ): void {
    const before = this.read(owner);
    const after = operation(before);

    // Chỉ commit sau khi operation hoàn tất thành công.
    this.records.set(owner, after);
  }
}

const orderStore = new OrderStore();
```

`Map<string, OrderData>` theo business ID có thể làm gộp hai object khác nhau nếu legacy class cho phép tạo hai instance cùng ID. `WeakMap` theo facade object tránh đổi semantics này. Nó cũng không giữ key object sống chỉ vì entry còn tồn tại, nhưng **không enumerable** nên không phải global batch store.

### 9.2. Public facade vẫn mang tên `Order`

Đây là implementation mới của export công khai `Order` ở release sau; `LegacyOrder` ở mục 7 đại diện implementation cũ để đối chiếu.

```ts
class Order {
  readonly id: string;

  constructor(
    id: string,
    unitPriceMinor: bigint,
    quantity: number
  ) {
    const initial = createOrderData(
      id, unitPriceMinor, quantity
    );

    this.id = initial.id;
    orderStore.attach(this, initial);
  }

  getQuantity(): number {
    return orderStore.read(this).quantity;
  }

  add(units: number): void {
    orderStore.update(this, (data) => addUnits(data, units));
  }

  cancel(): void {
    orderStore.update(this, cancelOrder);
  }

  totalMinor(): bigint {
    return totalMinor(orderStore.read(this));
  }

  snapshot(): OrderSnapshot {
    const data = orderStore.read(this);

    return Object.freeze({
      id: data.id,
      unitPriceMinor: data.unitPriceMinor,
      quantity: data.quantity,
      status: data.status
    });
  }

  toJSON(): OrderWireV1 {
    const data = this.snapshot();

    return {
      schemaVersion: 1,
      id: data.id,
      unitPriceMinor: data.unitPriceMinor.toString(),
      quantity: data.quantity,
      status: data.status
    };
  }
}
```

### 9.3. Tại sao facade giúp di trú an toàn?

- Vẫn dùng `new Order(...)`, `add`, `cancel`, `getQuantity` và `totalMinor`.
- `instanceof Order` đúng với public constructor hiện tại.
- Sau `add`, state mới được quan sát ngay, không chờ queue flush.
- Error class/message được giữ.
- `snapshot` trả value độc lập như baseline.
- `toJSON` giữ schema v1 và decimal string cho BigInt.
- Hai object cùng business ID vẫn sở hữu state độc lập.
- Pure operation không biết về facade, DB hoặc layout.

### 9.4. Giới hạn cần công bố

Public reflection như `Object.keys(order)` có thể khác: TypeScript `private` của legacy class có thể tồn tại thành runtime properties khi biên dịch, còn bản mới không có chúng. Nếu clients đang dựa vào reflection, cần compatibility adapter hoặc breaking-change policy. `WeakMap` không hỗ trợ enumerate toàn bộ records; nếu nghiệp vụ cần batch/global query, phải thiết kế một store riêng có lifecycle và identity rõ. WeakMap cũng không tự làm các thao tác nhiều record có tính transaction.

## 10. Identity, lifetime và stable handles

### 10.1. Object identity không đồng nhất business ID

```ts
const a = new Order("O-10", 100n, 1);
const b = new Order("O-10", 100n, 1);

console.log(a === b); // false

a.add(1);
console.log(a.getQuantity()); // 2
console.log(b.getQuantity()); // 1
```

Dùng `Map` theo `id` sẽ phá hành vi này nếu public contract cho phép ID trùng giữa những object độc lập.

### 10.2. Stable ID khác dense index

Trong một data store lớn:

```text
Business ID "O-10" → opaque handle → denseIndex=27
                                   |
                                   v
                            SoA data columns
```

Sort, compaction hoặc swap-remove có thể đổi denseIndex. Business ID/handle còn sống phải luôn trỏ tới đúng entity, không “dính” sang hàng khác.

### 10.3. WeakMap và GC

- Key của `WeakMap` không giữ object còn sống chỉ vì map chứa nó.
- Entry có thể được thu hồi khi facade không còn reachable.
- Không thể dựa vào thời điểm GC để phát side effect hoặc cleanup tài nguyên quan trọng.
- Store theo `Map<symbol, Data>` enumerable nhưng giữ strong references tới record cho tới khi delete.
- Nếu hệ thống cần quản lý một world/repository iterable, phải có owner và protocol create/destroy; không dùng một Map vô hạn không có cleanup.

### 10.4. Explicit lifecycle nếu hệ thống có dispose

Hợp đồng `dispose/destroy` nên định nghĩa: gọi lặp no-op hay lỗi, đọc sau destroy trả gì, generation tăng thế nào khi slot tái sử dụng, subscriptions được hủy khi nào, và async tasks đang dùng handle phải làm gì. Không tự thêm silent cleanup vào object cũ nếu nó làm mất dữ liệu còn được consumer giữ reference.

## 11. Snapshot, aliasing và ownership

Tách state khỏi object dễ làm facade trả reference nội bộ thay vì value độc lập.

### 11.1. Ví dụ sai: trả record mutable

```ts
class UnsafeRepository {
  private readonly data = new Map<string, {
    quantity: number
  }>();

  readMutable(id: string) {
    return this.data.get(id);
  }
}
```

Nếu API trả trực tiếp kết quả `readMutable`, caller có thể viết `record.quantity=999` mà không qua validation.

### 11.2. Snapshot phải thật sự độc lập

```ts
const order = new Order("O-7", 10n, 2);
const snapshot = order.snapshot();

order.add(3);

console.log(snapshot.quantity); // 2
console.log(order.snapshot().quantity); // 5
```

Trong ví dụ snapshot chỉ có primitive fields nên shallow copy đủ. Nếu dữ liệu chứa array/object lồng nhau, `Object.freeze` tầng đầu không deep-freeze; cần copy sâu, cấu trúc bất biến hoặc ownership contract phù hợp.

### 11.3. Live view là API khác

Một `subarray` không copy payload nhưng có thể chia sẻ mutation, giữ backing buffer rất lớn, hết hiệu lực sau grow hoặc bị ghi đè khi pool reuse. Không âm thầm đổi `snapshot()` thành view vì mục tiêu performance. Nếu muốn một live view, hãy khai báo rõ read/write access, lifetime, quyền giữ qua `await` và cách invalidate.

### 11.4. `readonly` không phải runtime isolation

`Readonly<T>` của TypeScript chỉ có tác dụng ở compile time đối với những thao tác được kiểm tra; không tự đảm bảo object thực sự không đổi hoặc các worker không race.

## 12. Transaction, thứ tự gọi và lỗi quan sát được

### 12.1. Giữ read-your-writes synchronous

```ts
order.add(3);
const current = order.getQuantity();
// Phải nhìn thấy cập nhật trước đó ngay.
```

Nếu facade mới chỉ enqueue command rồi áp dụng ở cuối batch, `getQuantity` có thể trả giá trị cũ. Đây là một breaking behavioral change dù method signatures giống hệt.

Có thể triển khai overlay/pending state để bảo đảm read-your-writes, hoặc chủ động thay contract sang async trong một API version khác; không gọi đó là refactor trong suốt.

### 12.2. Cập nhật một record có tính nguyên tử trong memory

`OrderStore.update` chỉ `set` sau khi pure operation không throw. Nếu units sai hoặc quantity overflow, record cũ được giữ nguyên.

```ts
const x = new Order("O-20", 50n, 2);

try {
  x.add(Number.MAX_SAFE_INTEGER);
} catch {
  // Không được commit nửa chừng.
}

console.log(x.getQuantity()); // 2
```

Đây là lập luận cho synchronous store trong một context sở hữu độc quyền, không phải bảo đảm transaction giữa nhiều process.

### 12.3. Hai request có thể lost-update

```ts
const oldState = await repo.read(id);
const nextState = addUnits(oldState, 2);
await repo.write(id, nextState);
```

Nếu hai request cùng đọc quantity=5 rồi cùng ghi 7, một lần add biến mất. Dùng atomic SQL update, transaction lock, revision compare-and-swap hoặc một owner xử lý command tuần tự theo hợp đồng.

### 12.4. Optimistic concurrency ở DB

Giả sử repository có `revision` đã được migrate:

```sql
UPDATE orders
SET quantity = $1,
    revision = revision + 1
WHERE id = $2 AND revision = $3
RETURNING revision;
```

Không có row được trả có thể do conflict hoặc ID không tồn tại; caller phải xử lý bounded retry/error. Không retry một side effect bên ngoài nhiều lần mà không có idempotency.

### 12.5. Giữ transaction boundary và side effects

Nếu legacy method vừa debit, credit rồi publish event, việc tách systems không được làm mất atomicity giữa các dữ liệu bắt buộc cùng commit. Với DB/event bus, cân nhắc transactional outbox và idempotent consumer. Pure operations nên biểu diễn intent; application layer kiểm soát commit/ACK.

## 13. Serialization: internal layout có thể đổi, wire contract phải rõ

### 13.1. JSON bên ngoài vẫn có schema đã công bố

```json
{
  "schemaVersion": 1,
  "id": "O-10",
  "unitPriceMinor": "2500",
  "quantity": 2,
  "status": "OPEN"
}
```

`unitPriceMinor` là decimal string vì `JSON.stringify` không serialize BigInt theo mặc định. Nếu store chuyển sang SoA, không ép clients v1 tự ghép các cột để khôi phục object.

### 13.2. Adapter encode độc lập

```ts
function encodeOrderV1(state: OrderData): OrderWireV1 {
  return {
    schemaVersion: 1,
    id: state.id,
    unitPriceMinor: state.unitPriceMinor.toString(),
    quantity: state.quantity,
    status: state.status
  };
}
```

`Order.toJSON` có thể gọi adapter để tránh duplicate schema logic. Nếu response được ký/băm, field order và cách mã hóa canonical phải theo hợp đồng riêng, không chỉ so parsed JSON.

### 13.3. Decode từ `unknown` thay vì cast

```ts
type DecodeResult<T> =
  | { ok: true; value: T }
  | { ok: false; reason: string };

function isRecord(
  input: unknown
): input is Record<string, unknown> {
  return typeof input === "object" &&
    input !== null &&
    !Array.isArray(input);
}

function decodeOrderV1(
  input: unknown
): DecodeResult<OrderData> {
  if (!isRecord(input) || input.schemaVersion !== 1) {
    return { ok: false, reason: "INVALID_VERSION" };
  }

  const { id, unitPriceMinor, quantity, status } = input;

  if (
    typeof id !== "string" ||
    id.length < 1 ||
    id.length > 64 ||
    id.trim() !== id ||
    typeof unitPriceMinor !== "string" ||
    unitPriceMinor.length > 40 ||
    !/^(0|[1-9][0-9]*)$/.test(unitPriceMinor) ||
    !Number.isSafeInteger(quantity) ||
    (quantity as number) <= 0 ||
    (status !== "OPEN" && status !== "CANCELLED")
  ) {
    return { ok: false, reason: "INVALID_FIELDS" };
  }

  return {
    ok: true,
    value: {
      id,
      unitPriceMinor: BigInt(unitPriceMinor),
      quantity: quantity as number,
      status
    }
  };
}
```

Giới hạn decimal string 40 chữ số chỉ là policy minh họa. Production cần giới hạn payload bytes/depth trước parse, domain fields và các dạng object có accessor nếu chưa tin cậy.

### 13.4. Round-trip

```ts
const state = createOrderData("O-10", 2500n, 2);
const restored = decodeOrderV1(encodeOrderV1(state));

if (
  !restored.ok ||
  restored.value.id !== state.id ||
  restored.value.unitPriceMinor !== state.unitPriceMinor ||
  restored.value.quantity !== state.quantity ||
  restored.value.status !== state.status
) {
  throw new Error("Wire schema changed");
}
```

## 14. Lộ trình di trú incremental

```mermaid
flowchart TD
  A["P0 Legacy class"] --> B["P1 Chốt contract và baseline tests"]
  B --> C["P2 Trích xuất data + pure operations"]
  C --> D["P3 Facade + repository tương thích"]
  D --> E["P4 Chuyển nội bộ sang data API"]
  E --> F["P5 Đổi layout/hot path khi cần"]
  F --> G["P6 Canary, cutover, cleanup"]
```

### 14.1. P0 → P1: inventory và oracle

Ghi constructor/method/property, error type/timing, snapshot, JSON schema, identity, order, I/O semantics. Lưu golden fixtures; đo baseline và xác định hot paths.

### 14.2. P1 → P2: tách operations

Cho class cũ tạm gọi `addUnits` và `cancelOrder` thay vì duplicate business logic; có tests trước khi thay storage. Mục đích là giảm số thay đổi cùng lúc.

### 14.3. P2 → P3: thay implementation dưới facade

Đổi `Order` sang Store nhưng giữ export, contract và synchronous behavior. Thực hiện differential tests trước khi mở rộng rollout.

### 14.4. P3 → P4: đổi callsites nội bộ

Các internal systems có thể dùng data API/command trong batch. Public callers vẫn gọi facade. Không bắt external clients nâng cấp chỉ vì data store đã thay.

### 14.5. P4 → P5: tối ưu có điều kiện

Chỉ chuyển sang SoA, ECS hoặc pooling nếu profiling xác nhận bottleneck. Phải đo cả adapters, packing/unpacking, memory và maintenance cost.

### 14.6. P5 → P6: rollout và dọn legacy

Shadow/canary, so kết quả per-ID và p95/p99/peak memory, có kill switch. Sau khi data/consumers/rollback window đã an toàn, mới bỏ đường legacy. Không đổi public API và wire schema cùng lúc với layout nếu có thể tách release.

## 15. Database, event và client phiên bản cũ

### 15.1. Dữ liệu ngoài process còn tồn tại lâu

Các bản cũ có thể nằm trong DB rows, backup, queue, DLQ, event log, browser cache, mobile offline, snapshot hoặc external integrations. Di trú class trong memory không tự di trú các bản này.

### 15.2. Expand → migrate → contract

- **Expand:** thêm schema/decoder mới nhưng giữ đường cũ.
- **Migrate:** backfill theo batch, giới hạn I/O và đối soát revision/count/value.
- **Cutover:** chỉ chuyển read/write source sau khi old writer không còn và data đủ nhất quán.
- **Contract:** xóa field/adapter cũ sau khi old reader, queue retention và rollback dependency kết thúc.

### 15.3. Dual-write và stale field

Nếu writer cũ chỉ cập nhật field `quantity`, writer mới ghi cả `quantity` và `item_count`, reader mới ưu tiên `item_count` có thể đọc dữ liệu stale dù field khác null. Trong mixed-writer window, giữ old source làm nguồn đọc; sau barrier/backfill/consistency mới flip. `new ?? old` không chứng minh freshness.

### 15.4. Events và transaction outbox

Khi data system mới phát events, bảo đảm state change và ý định phát event được commit đúng. Outbox giảm khoảng hở giữa DB commit và event publish; consumer phải chịu được retry/duplicate. Không cộng side effects trước mốc commit đã đặc tả.

### 15.5. External API và client offline

Client v1 có thể gửi command sau nhiều tuần. Adapter v1 phải biết decode, validate quyền/domain/revision hiện tại và xử lý conflict/idempotency. Public contract có thể được duy trì lâu hơn một data format nội bộ; version và sunset policy cần tách.

## 16. Tách dữ liệu khỏi object không đồng nghĩa dùng SoA

| Representation | Điểm mạnh | Đánh đổi |
| --- | --- | --- |
| Plain data object | Rõ, dễ test, dễ serialize | Nhiều object trong batch lớn |
| `Map<Id, Data>` | Lookup/iterate trực tiếp | Retention/lifecycle |
| `WeakMap<Facade, Data>` | Gắn lifetime với facade | Không enumerate |
| Dense AoS array | Batch, sort dễ | Row index thay đổi |
| SoA/typed arrays | Scan nhiều entity, locality | ID mapping, capacity, precision |
| ECS archetype | Component queries hiệu quả | Structural mutation phức tạp |
| Columnar storage | Scan/analytics/I/O theo cột | Versioning, encode/decode cost |

### 16.1. Chọn theo access pattern

- Lookup theo entity ID thường xuyên → Map/repository.
- Scan một vài trường của hàng triệu entity → SoA là ứng viên đáng đo.
- Business rules phức tạp trên vài object → plain data thường dễ hơn.
- Nhiều component systems → ECS/SoA.
- Public JSON API với client cũ → DTO adapter dù internal layout khác.

Không có quy tắc “DOP bắt buộc dùng typed arrays”. Tách data/logic có thể đã đủ để cải thiện khả năng kiểm thử và bảo trì; đổi layout là một quyết định riêng.


## 17. AoS→SoA: giữ mapping theo ID và precision

Sau khi có facade và operations độc lập, có thể thử SoA cho những hot loops thực sự scan nhiều entity. Ví dụ dữ liệu vị trí:

```ts
type ParticleState = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

type ParticleSoA = {
  ids: string[];
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
  activeCount: number;
  indexById: Map<string, number>;
};
```

Ở đây dùng `Float64Array` để giữ representation binary64 tương thích `number` JavaScript trong miền số hữu hạn. Nếu thay bằng Float32, cần numeric contract và tolerance vì phép chuyển có thể làm tròn.

### 17.1. Pack từ plain data sang cột

```ts
function packParticles(
  source: readonly ParticleState[]
): ParticleSoA {
  const n = source.length;

  const output: ParticleSoA = {
    ids: [],
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
    activeCount: n,
    indexById: new Map<string, number>()
  };

  for (let i = 0; i < n; i++) {
    const p = source[i];

    if (
      p.id.length === 0 ||
      output.indexById.has(p.id) ||
      !Number.isFinite(p.x) ||
      !Number.isFinite(p.y) ||
      !Number.isFinite(p.vx) ||
      !Number.isFinite(p.vy)
    ) {
      throw new Error("Invalid particle at " + i);
    }

    output.ids.push(p.id);
    output.indexById.set(p.id, i);
    output.x[i] = p.x;
    output.y[i] = p.y;
    output.vx[i] = p.vx;
    output.vy[i] = p.vy;
  }

  return output;
}
```

Bản code giả định input gồm plain records thông thường, không có getter gây side effects. Thực tế nên validate ở boundary và kiểm soát data size/quota trước khi cấp các typed arrays lớn.

### 17.2. Unpack về snapshots cho consumer cũ

```ts
function unpackParticles(
  data: ParticleSoA
): ParticleState[] {
  const n = data.activeCount;

  if (
    !Number.isSafeInteger(n) ||
    n < 0 ||
    n > data.ids.length ||
    n > data.x.length ||
    n > data.y.length ||
    n > data.vx.length ||
    n > data.vy.length
  ) {
    throw new Error("Invalid activeCount");
  }

  const result: ParticleState[] = [];

  for (let i = 0; i < n; i++) {
    result.push({
      id: data.ids[i],
      x: data.x[i],
      y: data.y[i],
      vx: data.vx[i],
      vy: data.vy[i]
    });
  }

  return result;
}
```

### 17.3. Loop theo cột

```ts
function advancePositions(
  data: ParticleSoA,
  dt: number
): void {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("INVALID_DT");
  }

  for (let i = 0; i < data.activeCount; i++) {
    data.x[i] = data.x[i] + data.vx[i] * dt;
    data.y[i] = data.y[i] + data.vy[i] * dt;
  }
}
```

Hàm trên là kernel minh họa, không hứa rollback toàn batch nếu phép cộng làm tràn thành Infinity ở phần tử cuối. Nếu public API cũ yêu cầu nguyên tử khi có lỗi số học, cần precompute/validate tất cả output rồi mới commit hoặc dùng một transaction strategy khác.

### 17.4. Sort một cột là lỗi identity

```text
IDs = [P-1, P-2]
x   = [ 10,  20]

Chỉ sort x:
IDs = [P-1, P-2]
x   = [ 20,  10]  // Sai mapping theo ID.
```

Count và tổng vẫn đúng. Khi reorder, áp dụng **cùng permutation** lên mọi cột và rebuild `indexById`. Kiểm tra dữ liệu theo ID, không chỉ theo vị trí.

### 17.5. Active count khác capacity

SoA có capacity 10.000 nhưng activeCount 6.000 chỉ được tính trên `[0,6000)`. Slot đã xóa có thể chứa dữ liệu cũ. Facade không được trả snapshot từ dense index không còn active hoặc không thuộc đúng handle.

## 18. ECS: entity handle là ranh giới giữa object và dữ liệu

ECS tách identity của entity, dữ liệu components và systems. Public facade có thể giữ API `character.move` hoặc `character.snapshot`, còn nội bộ định tuyến tới ECS world.

```mermaid
flowchart LR
  A["Public facade"] --> B["Stable handle + generation"]
  B --> C["ECS world"]
  C --> D["Position / Velocity columns"]
  C --> E["Inventory components"]
  F["Movement system"] --> D
  G["Snapshot adapter"] --> A
  G --> D
  G --> E
```

### 18.1. Generation tránh stale-handle bug

```text
T1: A = (slot 12, generation 4)
T2: destroy A, slot 12 được free
T3: B = (slot 12, generation 5)

Handle của A không thể truy cập component của B.
```

Nếu chỉ lưu slot index, facade cũ có thể “sống lại” dưới identity của B. Điều này phá hợp đồng object reference ngay cả khi count của world không sai.

### 18.2. Structural change và archetype

Thêm `Velocity` cho entity có thể di chuyển một row từ archetype A sang B. Test:

- Entity ID vẫn đúng.
- Các component cũ được mang theo.
- Count của A giảm 1, B tăng 1, world total không đổi.
- Lookup index và generation được cập nhật.
- View row cũ invalid theo contract.
- Deferred commands có commit phase rõ.

### 18.3. Không mọi đối tượng đều thành entity

Đơn hàng kế toán có transaction, audit và currency invariants có thể phù hợp với repository + data functions hơn là ECS. ECS đáng dùng khi access pattern dựa trên component set và các systems xử lý số lượng lớn entities.

## 19. Xử lý theo lô, SIMD và compatibility

### 19.1. Một-một và xử lý batch khác error semantics

Baseline:

```ts
for (const order of orders) {
  order.add(1);
}
```

Nếu order thứ 3 đã bị cancel, baseline có thể đã cập nhật 2 order đầu rồi mới throw. Thay bằng một atomic batch (all-or-nothing) thay đổi observable behavior. Hai chính sách đều có thể hợp lý nhưng **không tương đương nếu chưa thay hợp đồng**.

### 19.2. Partial result phải giữ provenance

```ts
type BatchResult = Readonly<{
  updated: readonly {
    sourceIndex: number;
    value: OrderData;
  }[];
  errors: readonly {
    sourceIndex: number;
    message: string;
  }[];
}>;

function addBatchPartial(
  rows: readonly OrderData[],
  units: number
): BatchResult {
  const updated: {
    sourceIndex: number;
    value: OrderData;
  }[] = [];
  const errors: {
    sourceIndex: number;
    message: string;
  }[] = [];

  for (let i = 0; i < rows.length; i++) {
    try {
      updated.push({
        sourceIndex: i,
        value: addUnits(rows[i], units)
      });
    } catch (error) {
      errors.push({
        sourceIndex: i,
        message: error instanceof Error
          ? error.message
          : String(error)
      });
    }
  }

  return { updated, errors };
}
```

Kết quả mới tính trong memory; chưa chắc đã được commit. Nếu yêu cầu atomic batch, phải validate tính toán toàn bộ trước, rồi commit trong transaction có revision/idempotency.

### 19.3. SIMD và số thực

Vector hóa có thể thay thứ tự phép cộng float. Nếu domain cho phép tolerance, test theo ID và ngưỡng có căn cứ, trên lengths `0,1,w−1,w,w+1` với w là lane width; luôn kiểm tra tail, activeCount và no-out-of-bounds.

Với tiền, IDs, count, accepted/rejected events phải chính xác. Không dùng một `epsilon` để bỏ qua mất một entity hoặc một đơn vị tiền nhỏ nhất.

### 19.4. Số liệu cần đo

- Kernel-only: vòng tính toán trên dữ liệu đã chuẩn bị.
- Boundary-inclusive: pack/unpack, facade, validation, allocations.
- End-to-end: request→response/commit, queue, DB/I/O, serialization.
- p50/p95/p99, throughput, CPU, GC, allocation rate, peak RSS, retained buffers.
- Input nhỏ/lớn, cold/warm, sorted/shuffled, concurrency và backpressure.

Không so kernel SoA 2 ms với toàn pipeline legacy 10 ms rồi tuyên bố tăng tốc 5×.

## 20. Contract tests và differential tests cho hai implementation

### 20.1. Một interface hành vi dùng trong test

```ts
type OrderPublic = {
  readonly id: string;
  getQuantity(): number;
  add(units: number): void;
  cancel(): void;
  totalMinor(): bigint;
  snapshot(): OrderSnapshot;
  toJSON(): OrderWireV1;
};

type OrderFactory = (
  id: string,
  unitPriceMinor: bigint,
  quantity: number
) => OrderPublic;
```

### 20.2. Capture errors và state theo cùng scenario

```ts
function captureError(action: () => void) {
  try {
    action();
    return { threw: false, name: "", message: "" };
  } catch (error) {
    if (!(error instanceof Error)) {
      throw new Error("Unexpected thrown value");
    }

    return {
      threw: true,
      name: error.name,
      message: error.message
    };
  }
}

function runOrderScenario(factory: OrderFactory) {
  const order = factory("O-10", 2500n, 2);
  const first = order.snapshot();

  order.add(3);
  const afterAdd = order.snapshot();

  const invalid = captureError(() => order.add(0));
  const afterInvalid = order.snapshot();

  order.cancel();
  order.cancel();
  const afterCancel = order.snapshot();

  const cancelled = captureError(() => order.add(1));

  return {
    id: order.id,
    first,
    afterAdd,
    invalid,
    afterInvalid,
    afterCancel,
    cancelled,
    quantity: order.getQuantity(),
    total: order.totalMinor(),
    wire: order.toJSON(),
    serialized: JSON.stringify(order)
  };
}
```

### 20.3. Kiểm thử đối chiếu old/new

```ts
import test from "node:test";
import assert from "node:assert/strict";

test("Order public behavior preserved", () => {
  const legacy = runOrderScenario(
    (id, price, qty) => new LegacyOrder(id, price, qty)
  );
  const migrated = runOrderScenario(
    (id, price, qty) => new Order(id, price, qty)
  );

  assert.deepEqual(migrated, legacy);
});
```

Hai implementation có thể cùng dùng một helper sai, do đó cần thêm **fixtures có kết quả tính tay**.

### 20.4. Golden test về tiền và snapshot

```ts
test("total, snapshot, JSON remain stable", () => {
  const order = new Order("O-1", 2500n, 2);
  const oldSnapshot = order.snapshot();

  order.add(3);

  assert.equal(order.getQuantity(), 5);
  assert.equal(order.totalMinor(), 12500n);
  assert.equal(oldSnapshot.quantity, 2);
  assert.equal(Object.isFrozen(oldSnapshot), true);

  assert.deepEqual(order.toJSON(), {
    schemaVersion: 1,
    id: "O-1",
    unitPriceMinor: "2500",
    quantity: 5,
    status: "OPEN"
  });
});
```

### 20.5. Test errors và không partial commit

```ts
test("invalid mutation leaves state untouched", () => {
  const order = new Order("O-2", 1n, 2);

  assert.throws(
    () => order.add(0),
    { name: "RangeError", message: "INVALID_UNITS" }
  );
  assert.equal(order.getQuantity(), 2);

  assert.throws(
    () => order.add(Number.MAX_SAFE_INTEGER),
    { name: "RangeError", message: "QUANTITY_OVERFLOW" }
  );
  assert.equal(order.getQuantity(), 2);

  order.cancel();

  assert.throws(
    () => order.add(0),
    { name: "Error", message: "ORDER_CANCELLED" }
  );
});
```

### 20.6. Test identity với hai facade cùng business ID

```ts
test("same id does not alias independent instances", () => {
  const a = new Order("O-X", 10n, 1);
  const b = new Order("O-X", 10n, 1);

  a.add(4);

  assert.equal(a.getQuantity(), 5);
  assert.equal(b.getQuantity(), 1);
  assert.notStrictEqual(a, b);
});
```

Nếu public contract ban đầu yêu cầu ID global unique, phải test reject duplicate thay vì test độc lập. Ví dụ này theo contract ở mục 6.


## 21. Property-based, metamorphic và fault tests

Một test với đơn hàng có quantity=2, add 3 chưa bao phủ các giới hạn, aliasing hoặc trạng thái cancel.

### 21.1. Thuộc tính của Order

Với input hợp lệ và không overflow:

\[
q_{\mathrm{after}} = q_{\mathrm{before}} + u
\]

\[
total_{\mathrm{after}} =
q_{\mathrm{after}} \times unitPriceMinor
\]

Các invariant khác:

- `id` không đổi sau mọi phép mutation.
- `cancel` idempotent; sau cancel, add không đổi state.
- Nếu add ném `RangeError`, snapshot trước/sau bằng nhau.
- Hai object khác identity không chia sẻ trạng thái theo hợp đồng ví dụ.
- `decode(encode(snapshot))` giữ mọi field có ý nghĩa.
- Sort/pack/unpack không làm lệch giá trị theo ID.
- Public JSON version không phụ thuộc layout nội bộ.

### 21.2. Sinh fixtures có seed

```ts
function seededRandom(seed: number) {
  let state = seed >>> 0;

  return () => {
    state = (
      Math.imul(1664525, state) + 1013904223
    ) >>> 0;

    return state / 4294967296;
  };
}

function randomInt(
  random: () => number,
  min: number,
  max: number
): number {
  return min + Math.floor(
    random() * (max - min + 1)
  );
}
```

Generator này chỉ để tái lập test, không dùng cho bảo mật. Nếu test fail, lưu seed và các operations khiến thất bại.

### 21.3. Differential tests nhiều chuỗi thao tác

```ts
test("legacy and facade agree on generated steps", () => {
  for (let seed = 0; seed < 100; seed++) {
    const random = seededRandom(seed);
    const id = "O-" + seed;
    const price = BigInt(randomInt(random, 0, 100000));
    const qty = randomInt(random, 1, 100);

    const legacy = new LegacyOrder(id, price, qty);
    const migrated = new Order(id, price, qty);

    const updates = randomInt(random, 1, 20);

    for (let i = 0; i < updates; i++) {
      const units = randomInt(random, 1, 100);
      legacy.add(units);
      migrated.add(units);

      assert.deepEqual(
        migrated.snapshot(), legacy.snapshot()
      );
    }

    legacy.cancel();
    migrated.cancel();

    assert.deepEqual(
      migrated.toJSON(), legacy.toJSON()
    );
  }
});
```

Phép thử này không mô phỏng DB concurrency hoặc async side effects. Với các ranh giới đó, cần integration/fault tests riêng.

### 21.4. Kiểm thử các giá trị biên

| Loại | Trường hợp |
| --- | --- |
| Constructor | ID rỗng, ID quá 64 ký tự, khoảng trắng, quantity=0 |
| Numeric | Giá âm, quantity không nguyên, NaN/Infinity, MAX_SAFE_INTEGER |
| Overflow | `q+units` vượt miền integer an toàn |
| State | Cancel hai lần, add sau cancel |
| Identity | Hai instance cùng ID, hai reference trỏ cùng instance |
| Snapshot | Mutation sau khi chụp, nested values nếu có |
| Serialization | BigInt decimal, field order nếu canonical, unknown version |
| Batch | N=0,1, vừa chia hết hoặc không chia hết chunk size |
| SoA | ID duplicate, empty, reorder, activeCount khác capacity |
| ECS | Spawn/destroy/reuse, stale generation, component migration |
| Async | Lost update, error sau commit trước ACK, buffer reuse sớm |

### 21.5. Metamorphic relations

Nếu một process chỉ reorder dữ liệu mà không đổi nội dung, output theo ID phải không đổi. Nếu một chunk được chia thành hai chunk mà thao tác là stateless và domain contract cho phép, kết quả hợp nhất phải tương đương. Nếu process là partial/first-wins hoặc có conflict/side effects, không áp những property trên một cách máy móc.

### 21.6. Mutation testing

Cố tình sửa implementation:

- Bỏ check cancel.
- Chuyển total sang Number.
- Cho quantity overflow.
- Trả record mutable thay snapshot.
- Dùng Map theo business ID.
- Sort một cột SoA độc lập.
- Bỏ tail của vòng lặp.
- Reuse slot mà không tăng generation.

Bộ test phải fail tương ứng. Nếu tất cả vẫn pass, bộ correctness gate còn thiếu.

## 22. Contract ngoài class: HTTP, JSON, SDK, events và cache

Một ứng dụng có thể có những consumer không import trực tiếp TypeScript class.

| Boundary | Hợp đồng quan sát được | Cách kiểm |
| --- | --- | --- |
| SDK | Constructor, methods, prototype, errors | Runtime contract tests |
| HTTP API | Path, status code, response schema, auth | Provider/consumer tests |
| Serialization | Field name, version, precision, optional | Golden fixtures, round-trip |
| Event bus | Event type, ID, ordering, retry | Compatibility matrix |
| Database | Primary keys, revisions, isolation | Migration/integration tests |
| Cache | Key namespace, TTL, value schema | Old/new decode tests |
| Mobile offline | Payload cũ và conflict policy | Replay tests |
| Batch export | Cardinality, stable identity, checksum | Reconciliation |

### 22.1. Không thay public JSON bằng internal SoA

Nếu internal store chuyển sang năm cột, public API vẫn có thể xuất:

```json
{
  "schemaVersion": 1,
  "id": "O-10",
  "unitPriceMinor": "2500",
  "quantity": 5,
  "status": "OPEN"
}
```

Codec/DTO là boundary adapter. Clients không cần biết dense row index hay ECS archetype.

### 22.2. Public `instanceof` và reflection

Nếu library công bố class, một facade class giữ export và methods tương ứng tốt hơn việc thay bằng plain object nếu consumers dựa vào `instanceof`. Nhưng `Object.keys`, `Object.getOwnPropertyDescriptors`, getters, prototype methods hoặc subclassing có thể vẫn bị ảnh hưởng. Lập danh sách thực tế và test từng contract; không giả định cùng method names là đủ.

### 22.3. Consumer version compatibility

Server internal release v2 có thể tiếp tục phục vụ wire v1 cho SDK v1. Không đồng nhất application version, DB schema version, event schema version và internal layout. Việc sunset/deprecate phải có kế hoạch riêng.

### 22.4. Stable errors và telemetry

Nếu API cũ trả HTTP 409 cho concurrency conflict, facade mới không nên âm thầm trả 200 và ghi đè giá trị. Tương tự, nếu lỗi validation phải xảy ra trước I/O, việc defer sang background task có thể phá behavior của caller và làm khó monitoring.

## 23. Benchmark trên hợp đồng tương đương

Mục tiêu ban đầu là tách data để cải thiện thiết kế; lợi ích hiệu năng phải được **đo**, không chỉ dựa vào cách viết code.

### 23.1. Những đường đi cần so

```text
Legacy:
  parse → validate → construct objects
  → object methods → serialize → commit

Facade + data:
  parse → validate → create data
  → store/facade lookup → operations
  → serialize → commit

Facade + SoA:
  parse → validate → pack columns
  → systems/loops → unpack DTO
  → serialize → commit
```

Nếu chỉ đo SoA kernel, phần pack/unpack có thể bị bỏ sót. Với request chỉ xử lý vài item, chi phí conversion có thể lớn hơn speedup.

### 23.2. Metrics và workload

- Throughput records/s, ops/s ở target concurrency.
- p50/p95/p99 latency end-to-end.
- CPU/event, allocation bytes/event, GC pause.
- Peak RSS/heap/external buffers, retained views.
- Bytes copy/pack/unpack và working set.
- Error rate, conflict/retry, identity mismatch.
- Dữ liệu 0,1,16,17,128,129,1.000,100.000 rows.
- Cold vs warm cache, data skew, nhiều/lẻ component sets.
- Soak tests cho memory retention và queue backlog.

### 23.3. Quy tắc đánh giá

Chỉ so các ứng viên **đã vượt correctness gate**. Một bản tăng tốc bằng cách bỏ validation, dùng Float32 cho tiền hoặc bỏ hai tail items là không tương đương.

Khi chênh lệch nhỏ hơn noise, đừng tuyên bố thắng. Ghi runtime/hardware/seed, warm-up, nhiều samples và confidence/uncertainty theo điều kiện đo.

### 23.4. Amdahl

Nếu hot loop chỉ chiếm 10% total latency và được tăng tốc gấp 5, tổng thời gian lý thuyết giảm khoảng 8% khi các phần khác giữ nguyên. Chuyển layout có thêm overhead có thể giảm hoặc xóa lợi ích đó.

### 23.5. Memory không chỉ là số allocations

`WeakMap`, store Map, pool hoặc cache có thể giảm allocation nhưng tăng retained memory. Một view 8 byte có thể giữ backing buffer 64 MiB nếu còn tham chiếu. Không chọn chỉ dựa vào objects allocated; đo peak memory, lifetime và concurrency.

## 24. Chi phí bảo trì và điểm dừng hợp lý

Chuyển data khỏi object có thể giúp code rõ hơn, nhưng cũng thêm các thành phần:

- Facade/proxy adapter.
- Data types/validation.
- Repository/Store ownership.
- Mapping giữa handle và stable ID.
- Migrations/compatibility layers.
- Tests old/new implementations.
- Metrics/feature flags/rollback logic.

### 24.1. Ví dụ chi phí thêm một trường

Nếu thêm `discountMinor`, cần xem:

1. Domain semantics và validation.
2. `OrderData` và pure operations.
3. Public method/snapshot nếu contract mở rộng.
4. DTO versioning và decoder v1/v2.
5. Database migrations/backfill.
6. Nếu SoA: thêm cột, grow, swap-remove, pack/unpack.
7. Cache/event schema.
8. Differential/property tests và performance fixtures.

Với một plain data store, bước 6 có thể không cần. Đây là lý do tách data và đổi layout là hai quyết định riêng.

### 24.2. Khi nào dừng ở facade + plain data?

- Public API đã được giữ ổn định.
- Business rules trở nên testable.
- Bottleneck không nằm ở object allocations/cache locality.
- Phần lớn workload nhỏ, IO-bound.
- Cấu trúc đơn giản đáp ứng SLO và memory budget.

Không cần ECS/SIMD chỉ để chứng minh đang làm DOP.

### 24.3. Khi nào đầu tư SoA/ECS?

- Hot path thật sự scan nhiều entity/cột.
- Dữ liệu được tái sử dụng qua nhiều systems.
- Speedup đã tính pack/unpack và concurrency.
- Precision, identity, lifecycle được kiểm thử.
- Nhóm có người sở hữu và có thể debug/rollback.
- Tổng chi phí thay đổi schema không quá lớn so với lợi ích.

### 24.4. Giữ reference, không nhân đôi production path vô hạn

Legacy implementation có thể tiếp tục làm oracle trong tests sau khi cutover. Nhưng hai code paths chạy production lâu dài tăng cost hỗ trợ schema, feature flags, QA và incident response. Quy định ngày/gate loại bỏ code cũ khi không còn cần rollback.

## 25. Rollout có kiểm soát

### 25.1. Chuẩn bị

1. Đóng băng hợp đồng và golden fixtures.
2. Trích xuất operations và làm tests.
3. Triển khai facade trên staging.
4. So dữ liệu theo ID, tiền, status, error policy.
5. Profile end-to-end, peak memory và concurrency.
6. Chuẩn bị flags/canary/fallback và runbook.
7. Xác minh version của DB/event/client độc lập với code.

### 25.2. Shadow compute không phải shadow side effects

Có thể chạy cả legacy và candidate trên **cùng snapshot** để đối chiếu, nhưng chỉ một đường được commit DB hoặc phát sự kiện.

```text
Request / canonical input
      |
      +--> Legacy computes result --> approved output
      |
      +--> Candidate computes result --> compare only
```

Shadow chạy hai lần có thể tăng CPU/memory. Nếu legacy method có I/O bên trong, phải tách/giả lập side effects để không ghi đôi.

### 25.3. Canary

Đưa một nhóm nhỏ traffic sang facade/data store mới. Quan sát:

- Mismatch trong results/snapshots theo stable ID.
- Error names/codes, HTTP status, timing.
- Duplicate/omitted events, retries.
- Latency p95/p99 và CPU.
- Allocation, GC, peak RSS.
- DB lock/replica lag nếu schema/storage cũng đổi.
- Lifetime bugs xuất hiện sau long-running requests.

### 25.4. Go/no-go và kill switch

Không tăng traffic nếu correctness mismatch hoặc hard constraint memory/SLO bị vi phạm. Kill switch chỉ có ích nếu dữ liệu mới **vẫn đọc được bằng code cũ**. Nếu candidate đã ghi một schema mà old code không hiểu, phải dùng forward-fix hoặc migration/restore policy.

### 25.5. Contract/drop legacy sau khi an toàn

Cần xác nhận không còn old writer, old reader hoặc message/snapshot version chưa có decoder phù hợp; backfill đạt invariant; rollback window đã kết thúc; mới xóa field/adapter cũ. Đừng xóa đường quay lại cùng ngày mở canary nếu hệ thống có data persistence.

## 26. Kế hoạch rollback và data recovery

### 26.1. Rollback code khác rollback dữ liệu

Nếu implementation mới chỉ thay Store trong memory và trả đúng schema cũ, rollback release có thể đơn giản. Nếu đồng thời thay DB table, ID, numeric units hoặc serialized event format, code cũ có thể không đọc được data mới.

### 26.2. Đường lui theo giai đoạn

| Pha | Rollback dự kiến | Ràng buộc |
| --- | --- | --- |
| Pure function extraction | Trở về logic cũ | Không đổi data schema |
| Facade/WeakMap | Trở về class cũ | Dữ liệu chỉ trong memory phải xử lý restart |
| SoA nội bộ | Tắt hot-path mới | Snapshot/adapter còn tương thích |
| DB expand | Tắt code mới, giữ cột mới | Không drop old field |
| Dual-write/backfill | Giữ read-old cho đến consistency gate | Old writer/new writer coordination |
| Read cutover | Chuyển read về old nếu còn đồng bộ | Feature flag và data invariants |
| Contract/drop old | Có thể không rollback code cũ | Forward-fix/restore/migration riêng |

### 26.3. Snapshot/revision khi migrate dữ liệu sống

Nếu một backfill đọc record cũ rồi ghi record mới trong khi application vẫn mutate, có thể overwrite cập nhật mới. Dùng revision/transaction, write barrier, cursor/checkpoint và idempotent backfill. Đo số record không khớp sau migrate; không chỉ đếm “đã duyệt xong”.

### 26.4. Lỗi không đảo ngược

Nếu thay `bigint` bằng `Float32` rồi làm tròn tiền, không có down migration nào chắc chắn khôi phục giá trị gốc. Nếu entity ID mất generation, handle không thể luôn được phục hồi từ index. Đây là lý do precision và identity nằm trong correctness gate trước rollout.

## 27. Anti-pattern cần tránh

| Anti-pattern | Lỗi | Thay bằng |
| --- | --- | --- |
| Thay public class bằng DTO và cho là tương đương | Phá `instanceof`, methods, errors | Facade giữ hợp đồng hoặc version API |
| Chuyển state sang Map theo ID khi objects độc lập | Gộp state hai instances | Stable object handle/identity policy |
| Map global không cleanup | Memory retention không giới hạn | Owner/lifecycle, WeakMap khi phù hợp |
| Trả mutable data record như snapshot | Caller sửa storage ngoài validation | Snapshot copy/immutable boundary |
| Đổi sync method thành deferred batch | Read-your-writes bị phá | Overlay/commit barrier/API version mới |
| Bỏ validation để nhanh | Thay semantics và lộ dữ liệu sai | Runtime decoder + contract tests |
| Chuyển tiền từ BigInt sang Float32 | Mất precision | Exact integer representation |
| Sort một SoA column | ID/value mapping lệch | Cùng permutation mọi cột |
| Quên generation khi ECS recycle slot | Stale handle đọc entity mới | Handle index+generation |
| Ghi hai DB/event không transaction protocol | Partial commit/duplicate event | Transaction/outbox/idempotency |
| Giữ new field khi old writer còn ghi old-only | Đọc stale data | Writer barrier/backfill/read gate |
| So kernel-only và bỏ pack | Báo speedup ảo | Đo boundary-inclusive/E2E |
| Chỉ test happy-path | Không thấy cancel, overflow, rollback | Golden/differential/edge tests |
| Chuyển tất cả sang ECS không có profiling | Tăng complexity không cần | Chọn theo access pattern |
| Drop field cũ ngay khi code v2 lên | Old reader/rollback lỗi | Expand–migrate–contract |
| Thêm pooling mà không có ownership | Race/stale buffers | Explicit lease/lifetime |
| Shadow chạy I/O hai lần | Duplicate side effects | Compute-only shadow |
| Chỉ đo count/tổng mà không so ID | Missing/duplicate bị che | Per-ID equality |


## 28. Tình huống ra quyết định

### 28.1. Một REST API có 20 requests/giây

Mỗi request tạo một đơn hàng, kiểm tra tổng tiền rồi lưu DB; profiler cho thấy:

- DB/I/O chiếm phần lớn latency.
- Logic object chiếm rất ít thời gian.
- Lượng bản ghi mỗi request nhỏ.
- API và tests đang ổn định.

**Lựa chọn có căn cứ:** trích xuất pure validation/business logic để test được nếu cần, nhưng chưa có lý do đủ mạnh để chuyển dữ liệu sang SoA/ECS. Có thể giữ class hoặc facade + plain data. Ưu tiên DB query, index hoặc pipeline I/O nếu profiler chỉ ra đó là nút thắt.

### 28.2. Một simulation với 200.000 entity

Mỗi frame cập nhật Position/Velocity của phần lớn entity; profiler chỉ ra cache misses và object allocation đáng kể. Nhiều systems đọc cùng Position data.

**Lựa chọn có căn cứ:** thử ECS/SoA cho numeric columns, giữ external facade/adapter; đánh giá cost conversion, state lifetime, cache locality và SIMD. Thử trên nhiều frame, nhiều component combinations, active counts và structural changes; giữ scalar reference để đối chiếu per-ID.

### 28.3. SDK đã phát hành công khai

Một SDK có `new Order` và clients sử dụng `instanceof Order`, `snapshot`, `JSON.stringify`. Nội bộ muốn tách business data để chia sẻ rules với batch service.

**Lựa chọn có căn cứ:** giữ public class facade và `toJSON`, chuyển state sang Store theo object identity trong giai đoạn đầu. Thêm compatibility tests cho runtime prototype, errors, identity và snapshots. Nếu muốn thay SDK thành plain DTO, làm ở major version/deprecation plan riêng.

### 28.4. Một queue xử lý sự kiện có retry

Legacy object method ghi DB và phát event. Khi chuyển sang pure operations + event system, worker bắt đầu retry đồng thời.

**Rủi ro:** kết quả tính toán vẫn đúng nhưng event có thể được phát hai lần hoặc state bị ghi một phần.

**Lựa chọn có căn cứ:** đặt transaction boundary ở application layer, idempotency key theo event, transactional outbox nếu cần, ACK sau mốc commit; test crash sau commit trước ACK.

### 28.5. Migration lưu trữ sống trong nhiều release

DB thêm bảng/field mới, code v1 và v2 cùng chạy. V1 writer vẫn chỉ ghi old schema.

**Rủi ro:** v2 reader ưu tiên new field còn stale; rollback không đọc được dữ liệu mới.

**Lựa chọn có căn cứ:** expand schema, v2 compatibility mode, writer barrier, backfill/reconciliation, read cutover, reader barrier rồi contract. Không để refactor object/layout đồng thời phá schema contract.

### 28.6. Khi nào hai implementation “tương đương” nhưng khác performance?

Một bản dùng class và một bản dùng facade có thể:

- Cùng trả outputs/errors chính xác.
- Khác allocations, cache locality, GC.
- Khác retained memory vì store ownership.
- Khác p99 ở concurrency cao.
- Khác effort khi thêm field.

Vậy quyết định sau correctness gate dựa trên **workload, SLO, memory budget và chi phí bảo trì**, không phải sở thích “OOP” hay “DOP”.

## 29. Bài tập thực hành

### Bài 1 — Inventory hợp đồng

Một SDK có class `Session` với constructor, `start()`, `stop()`, `getStatus()`, `toJSON()`. Hãy liệt kê ít nhất tám hạng mục hợp đồng phải xác minh trước khi chuyển state sang repository.

### Bài 2 — Giữ constructor và prototype

Vì sao thay `new Order(...)` bằng object literal `{id, add(){...}}` có thể phá client dù cùng method names? Nêu hai cách di trú tương thích.

### Bài 3 — Hai object có cùng ID

Hai instance được tạo bằng `new Order("O-1",...)` và không chia sẻ state trong legacy. Một refactor dùng global `Map<orderId, OrderData>`. Phân tích lỗi và đề xuất storage key khác.

### Bài 4 — State bị biến đổi ngoài validator

Facade trả object raw từ repository qua `snapshot()`. Caller thay `snapshot.quantity=999`. Hãy giải thích vi phạm và sửa bằng cách nào.

### Bài 5 — Synchronous vs async

Legacy `add(3)` là synchronous, gọi `getQuantity()` ngay sau đó phải thấy số mới. Bản mới enqueue command sang worker xử lý sau. Có giữ hợp đồng không? Đề xuất hai hướng xử lý.

### Bài 6 — Overflow và thứ tự lỗi

`Order` đã cancel, caller gọi `add(0)`. Theo contract trong bài, lỗi nào phải xuất hiện? Nếu store update ghi quantity trước khi kiểm tra overflow thì điều gì sai?

### Bài 7 — BigInt và JSON

`unitPriceMinor` là `bigint`, nhưng SDK trả JSON cho client. Thiết kế schema v1 tránh mất precision, cách decode an toàn và test round-trip.

### Bài 8 — WeakMap hay Map?

Một public class không có `dispose` và nhiều instance tồn tại ngắn hạn. Nếu chuyển toàn bộ state sang `Map<symbol, Data>` nhưng không xóa entry thì xảy ra gì? Khi nào `WeakMap` là lựa chọn phù hợp và khi nào chưa đủ?

### Bài 9 — Sort SoA

Store có ID `[A,B]`, x `[10,20]`. Một tối ưu sort riêng x thành `[20,10]`. Vì sao count/tổng x không phát hiện sai? Test nào bắt được?

### Bài 10 — ECS generation

Entity A có handle `(slot=7,generation=4)`. Sau destroy, B dùng slot 7. Nếu facade chỉ lưu slot, lỗi gì có thể xảy ra? Nêu các invariants và test cần có.

### Bài 11 — Batch partial vs atomic

Ba order được xử lý theo thứ tự; order thứ ba đã cancel nên `add` ném lỗi. Baseline loop có thể đã cập nhật hai order đầu. Một bản optimized chọn all-or-nothing. Hai bản có tương đương không? Khi nào thay đổi này hợp lệ?

### Bài 12 — Schema v1/v2 cùng chạy

Writer v1 chỉ ghi `quantity`. Writer v2 ghi cả `quantity` và `item_count`. Reader v2 ưu tiên `item_count ?? quantity`. Hãy chỉ ra tình huống trả dữ liệu stale và đề xuất các phase an toàn.

### Bài 13 — Outbox và retry

Một business operation commit DB xong nhưng không publish event vì network lỗi. Nếu pure function được di chuyển ra khỏi class, nhóm cần thêm những thành phần nào để giữ side effect contract?

### Bài 14 — Contract test harness

Thiết kế một test chạy cùng chuỗi constructor → add → invalid add → cancel → add after cancel → snapshot → toJSON trên legacy và facade. Những field/exception nào phải so?

### Bài 15 — Chọn mức tối ưu

Một service có 95% requests dưới 50 records, DB chiếm 80% latency. Đề xuất SoA + SIMD có kernel nhanh 3× nhưng pack/unpack làm tăng p95 chung. Nên quyết định gì và cần số đo nào?

### Bài 16 — Bảo trì thêm field

Hệ thống SoA có Position, Velocity và Inventory. Thêm một field `z` cần kiểm tra những chỗ nào để không làm lệch ID và không phá serialization v1? So với plain data representation có đánh đổi gì?

### Bài 17 — Mutation trong snapshot lồng nhau

Một snapshot có `items: Item[]`. Dùng `Object.freeze(snapshot)` nhưng không copy/freeze `items`. Caller sửa `items[0].quantity`. Phân tích vì sao `Readonly` và shallow freeze chưa đủ.

### Bài 18 — Quyết định rollback

Code v2 không còn đọc field cũ và đã drop cột mà code v1 query. Sau sự cố, đội ngũ muốn rollback container về v1. Có an toàn không? Cần những phương án phục hồi nào?

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Constructor signature/default, method names/return, lỗi và thời điểm lỗi, state transition, idempotency, snapshot vs live view, identity/reference, ordering, JSON schema, side effects, async/reentrancy và lifecycle.

**Bài 2.** Plain object có prototype/constructor khác; `instanceof` và subclassing/reflection có thể fail. Giữ class facade với API cũ, hoặc công bố major-version API mới cùng adapter/deprecation window.

**Bài 3.** Map theo ID gộp hai trạng thái và làm update A ảnh hưởng B. Dùng `WeakMap<Facade, Data>` nếu mỗi object sở hữu state, hoặc opaque handle unique theo instance; nếu domain yêu cầu ID unique, phải có migration hợp đồng riêng.

**Bài 4.** Caller mutate dữ liệu trong store ngoài validation, phá encapsulation và invariants. Trả snapshot value tách biệt; copy/deep-copy hoặc immutable structure cho nested data; không trả mutable record raw.

**Bài 5.** Không giữ hợp đồng vì getQuantity có thể đọc old value. Có thể commit local state synchronous trước khi enqueue I/O với consistency semantics rõ, hoặc đổi API thành async/version mới; nếu giữ legacy contract, read-your-writes phải đúng.

**Bài 6.** Theo ưu tiên kiểm tra trạng thái, ném `Error("ORDER_CANCELLED")` trước khi validate units. Mutation phải tính/validate trước commit; nếu overflow gây throw, quantity cũ không thay.

**Bài 7.** Encode `unitPriceMinor` thành decimal string kèm `schemaVersion`; decoder nhận `unknown`, kiểm tra format, length, range/units rồi `BigInt`, so toàn bộ fields qua round-trip. Không cast BigInt sang JSON number khi có nguy cơ mất precision.

**Bài 8.** Map giữ mạnh mọi record, gây retained memory/leak. WeakMap phù hợp trạng thái gắn với vòng đời object và không cần enumerate; không đủ cho global batch scans, vì không enumerable và GC không dùng làm business cleanup.

**Bài 9.** Count, ID set và tổng x không đổi nhưng mapping A→20, B→10 sai. So snapshot theo stable ID hoặc dùng một permutation chung cho mọi cột và cập nhật indexById.

**Bài 10.** Facade A có thể đọc component của B qua slot reuse. Dùng generation và checks trước access; test destroy, stale handle, spawn B, component cleanup, membership/count.

**Bài 11.** Không tương đương: partial mutations của baseline khác atomic rollback. Chỉ thay nếu public contract cho phép hoặc phát hành API version mới, có migration/consumer agreement và test mới.

**Bài 12.** Writer v1 cập nhật quantity nhưng không item_count, khiến new field non-null bị stale. Giữ read-old trong mixed-writer phase; hết writer v1 → backfill + consistency gate → flip read-new; chỉ drop cũ khi hết old reader/rollback dependency.

**Bài 13.** Đặt transaction boundary ở application layer, ghi outbox cùng state change, dispatcher retry publish, consumer idempotency, ACK/receipts sau commit. Pure operation chỉ tính state và intent, không thực hiện I/O ẩn.

**Bài 14.** So snapshots trước/sau, count, status, amount, BigInt, error class/message/timing, toJSON property types/version, identity, không partial commit và cancel idempotency. Thêm golden values để tránh hai implementation cùng sai.

**Bài 15.** Chưa chọn SoA/SIMD vì p95 chung xấu và DB là nút thắt; profile lại full path, đo conversion, memory, p99, concurrency và lợi ích với requests lớn. Có thể giữ plain data và tối ưu DB trước.

**Bài 16.** Cần sửa component schema, allocation/grow, move/swap-remove, serialization adapters, snapshots, index mapping, versioning, tests activeCount, per-ID value và workload benchmarks. Plain data dễ đổi hơn, nhưng có thể kém locality cho bulk scan.

**Bài 17.** `Object.freeze` chỉ khóa property của snapshot object; reference `items` và các Item vẫn mutable nếu chưa copy/freeze. Trả deep snapshot hoặc immutable value semantics; `Readonly` chủ yếu compile time.

**Bài 18.** Không an toàn: v1 query cột không còn. Cần forward-fix hoặc restore/migrate schema và data theo backup/checkpoint có kiểm chứng; chuẩn bị expand–migrate–contract và rollback window trước khi drop.

</details>

## 30. Checklist triển khai tách dữ liệu an toàn

### 30.1. Hợp đồng

- [ ] Đã liệt kê public constructors, methods, fields và overloads.
- [ ] Đã xác định identity của object, business ID và handle riêng.
- [ ] Có schema/DTO, numeric types và error policy rõ.
- [ ] Có contract về sync/async, ordering, side effects.
- [ ] Có quy tắc snapshot vs live view và mutation rights.
- [ ] Biết consumers có dùng `instanceof`, reflection hoặc subclassing không.
- [ ] Đã khảo sát cache, queue, DB, SDK và client offline.

### 30.2. Thiết kế implementation

- [ ] Pure business operations tách khỏi I/O khi hợp lý.
- [ ] Data store có owner, lifecycle và giới hạn resource.
- [ ] Facade giữ external API, runtime return types và errors.
- [ ] Không gộp objects theo ID trái với legacy contract.
- [ ] Không rò mutable internal data qua snapshots.
- [ ] Có transaction/concurrency/idempotency boundaries.
- [ ] Nếu SoA: activeCount, ID→index và precision được kiểm tra.
- [ ] Nếu ECS: generation, structural changes và stale handles được kiểm tra.
- [ ] Nếu batch/SIMD: tail, error semantics, ordering có tests.

### 30.3. Kiểm thử

- [ ] Có golden fixtures tính tay.
- [ ] Có differential tests legacy↔new trên cùng scenarios.
- [ ] Có input invalid, overflow, cancel và duplicate ID tests.
- [ ] Có snapshot immutability và JSON round-trip.
- [ ] Có property/metamorphic tests với seed tái lập.
- [ ] Có integration tests cho DB/queue retries/commit.
- [ ] Có test mixed-version client/data compatibility.
- [ ] Có negative/mutation tests chứng minh correctness gate bắt lỗi.

### 30.4. Đo và vận hành

- [ ] Profiler chứng minh hot path cần tối ưu.
- [ ] Đo kernel-only và end-to-end bao gồm pack/unpack.
- [ ] Có p95/p99, throughput, allocations/GC, peak memory.
- [ ] Có cost of maintenance khi thêm field/schema.
- [ ] Canary/shadow không nhân đôi side effects.
- [ ] Có feature flag, kill switch và data-safe rollback.
- [ ] Có gate hoàn tất backfill, writer/reader transition.
- [ ] Bỏ legacy paths chỉ sau khi không còn dependency.

## 31. Thuật ngữ và kết luận

- **External contract:** cam kết có thể quan sát bởi caller/consumer ngoài boundary.
- **Facade:** object/API giữ bề mặt công khai và chuyển lời gọi tới implementation bên trong.
- **Adapter:** chuyển đổi giữa hai hợp đồng/representation mà không làm consumer phải biết cấu trúc bên kia.
- **Anti-corruption layer:** lớp chống lan truyền domain/schema semantics của một hệ thống sang hệ thống khác.
- **Plain data:** dữ liệu dạng record/cột, có schema và vòng đời rõ, tách khỏi methods điều phối.
- **Pure function:** hàm không có side effects, trả kết quả từ input theo hợp đồng.
- **Store/Repository:** nơi sở hữu và truy cập trạng thái.
- **Object identity:** danh tính của một instance/reference.
- **Business identity:** khóa nghiệp vụ như `orderId`, có thể khác object identity.
- **Opaque handle:** token tham chiếu không để caller phụ thuộc index nội bộ.
- **Generation:** số thế hệ của slot, giúp phát hiện stale handle sau reuse.
- **Encapsulation:** kiểm soát quyền đọc/ghi dữ liệu qua một boundary rõ ràng.
- **Aliasing:** nhiều references cùng trỏ tới vùng dữ liệu, có thể ảnh hưởng mutation.
- **Snapshot:** giá trị biểu diễn state tại một thời điểm, không phải live view.
- **Live view:** reference chia sẻ dữ liệu với storage, có lifetime/ownership policy.
- **Read-your-writes:** sau một write thành công, caller thấy chính write đó khi đọc tiếp theo trong phạm vi hợp đồng.
- **Atomicity:** một thay đổi hoặc nhóm thay đổi cùng commit/rollback theo ranh giới xác định.
- **Idempotency:** retry không gây lặp một business effect.
- **Outbox:** lưu ý định phát event cùng transaction của dữ liệu.
- **AoS:** Array of Structures, lưu mỗi entity thành record riêng.
- **SoA:** Structure of Arrays, lưu dữ liệu theo cột.
- **ECS:** Entity–Component–System, tách identity, components và processing systems.
- **SIMD:** Single Instruction, Multiple Data, xử lý nhiều lane numeric.
- **Correctness gate:** điều kiện các invariants và contract tests phải đạt trước khi so hiệu năng.
- **Differential testing:** so cùng hành vi giữa implementation cũ và mới.
- **Expand–migrate–contract:** chiến lược tiến hóa schema qua nhiều giai đoạn tương thích.
- **Canary/shadow:** thử implementation mới trên phạm vi hạn chế hoặc chỉ tính để so mà không commit.
- **Rollback/forward-fix:** trở lại hệ thống an toàn hoặc sửa tiến lên khi data format đã thay.
- **TCO:** Total Cost of Ownership, tổng chi phí xây dựng, bảo trì và vận hành.

**Kết luận:** Tách dữ liệu khỏi đối tượng trong Data-Oriented Programming không có nghĩa phá bỏ các API đã được sử dụng. Cách làm an toàn là **đặc tả hợp đồng bên ngoài trước**, tách business rules thành operations có thể kiểm thử, chuyển state sang Store có ownership/lifetime rõ, rồi giữ một facade hoặc adapter để bảo toàn constructor, methods, identity, errors, snapshots, serialization và side effects. SoA/ECS/batch/SIMD chỉ là những bước tối ưu tiếp theo khi workload chứng minh giá trị. Một migration được coi là thành công khi cả **correctness**, compatibility, memory budget, hiệu năng đầu cuối và khả năng bảo trì/rollback đều được kiểm chứng — không chỉ khi code mới trông “data-oriented” hơn.
