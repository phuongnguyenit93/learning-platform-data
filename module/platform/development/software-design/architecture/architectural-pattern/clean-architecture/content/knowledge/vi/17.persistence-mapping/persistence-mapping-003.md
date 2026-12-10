# Khôi phục entity từ dữ liệu lưu trữ mà vẫn bảo vệ tính hợp lệ của miền

Khi đọc một bản ghi từ cơ sở dữ liệu, ứng dụng không chỉ đang chuyển các cột thành thuộc tính của một object. Trong Clean Architecture, **khôi phục entity** (*rehydration* hoặc *reconstitution*) là quá trình dựng lại **đối tượng miền có danh tính, trạng thái và bất biến hợp lệ** từ dữ liệu đã được lưu trước đó. Kết quả phải là một entity mà use case có thể tin cậy để tiếp tục thực hiện nghiệp vụ, không phải một bản sao tùy ý của hàng dữ liệu SQL.

Ví dụ bảng `orders` có `state_code = 'S'` (đã gửi hàng) nhưng `shipped_at = NULL`. Nếu ORM tạo được `Order` bất chấp sự mâu thuẫn này, use case có thể quyết định cho đổi địa chỉ hoặc tính phí sai. Ngược lại, nếu mapper âm thầm đổi trạng thái thành `PLACED` cho “dễ xử lý”, ứng dụng đã **bịa lại lịch sử nghiệp vụ**. Cách đúng là **phát hiện dữ liệu không tương thích**, phân biệt rõ với “không tìm thấy đơn”, rồi khôi phục hoặc migration bằng quy trình có chủ đích.

Bài thuộc chương **Ánh xạ lưu trữ** của module Clean Architecture. Trọng tâm là đi từ **row/document/ORM model → snapshot miền đã giải mã → factory khôi phục có bảo vệ invariant → entity**. Cách này phục vụ mục tiêu tách chính sách nghiệp vụ khỏi database, framework và giao diện theo **Dependency Rule**; repository/gateway ở vòng ngoài phụ thuộc vào domain/use case, còn entity không biết tên cột, SQL hay ORM.

## 1. Vì sao đọc dữ liệu có thể làm hỏng miền?

Một entity không chỉ là tập trường lưu trữ. Nó có thể chứa:

- **Danh tính ổn định:** `orderId` phân biệt đơn này với đơn khác.
- **Value object:** địa chỉ giao hàng, tiền tệ, mã sản phẩm, thời điểm.
- **Bất biến nội tại:** số lượng dòng hàng dương, tổng tiền bằng tổng các dòng, trạng thái vận chuyển nhất quán với thời điểm gửi hàng.
- **Quy tắc hành vi:** chỉ chuyển đơn sang đóng gói từ trạng thái được phép, không cho sửa địa chỉ sau khi gửi.
- **Metadata phối hợp:** version để kiểm soát cập nhật đồng thời.
- **Domain event mới phát sinh:** chỉ được tạo khi một hành vi nghiệp vụ **thật sự diễn ra**, không phải chỉ vì bản ghi vừa được đọc.

Dữ liệu lưu trữ có thể trở nên không hợp lệ do schema cũ, migration thiếu bước, script vận hành, bug phiên bản trước, cập nhật ngoài ứng dụng, bản ghi thiếu quan hệ hoặc phép chuyển kiểu sai. Việc “đã nằm trong database” **không bảo đảm** nó thỏa chính sách hiện tại.

### Một ví dụ cụ thể

```text
orders:
  order_id = "O-17"
  customer_id = "C-9"
  state_code = "S"             # SHIPPED
  shipped_at_epoch_ms = NULL   # mâu thuẫn nghiệp vụ
  total_minor_units = 325000

order_lines:
  (O-17, position=1, sku="BOOK-A", quantity=2, unit_price_minor=150000)
  (O-17, position=2, sku="BOOK-B", quantity=1, unit_price_minor=25000)
```

Tổng tiền 325.000 đơn vị nhỏ nhất có thể đúng, nhưng trạng thái **SHIPPED thiếu thời điểm đã gửi** không thỏa quy tắc của miền ví dụ. Mapper phải nhận diện sự mâu thuẫn này thay vì cho ra entity nửa hợp lệ.

### Ba kết quả đọc hoàn toàn khác nhau

| Tình huống | Ý nghĩa | Ứng xử đúng |
| --- | --- | --- |
| Không có order ID theo phạm vi tìm kiếm | Không tìm thấy tài nguyên | Repository trả `null`/kết quả `NOT_FOUND` theo hợp đồng |
| Có order và snapshot hợp lệ | Entity khôi phục thành công | Trả domain `Order` hoàn chỉnh |
| Có order nhưng snapshot không thể tạo entity hợp lệ | Dữ liệu lưu trữ bất thường, không phù hợp hợp đồng miền | Báo lỗi tích hợp/toàn vẹn dữ liệu, không gán thành `NOT_FOUND` |

Một lỗi parse tiền, mã trạng thái không nhận biết hoặc mất dòng hàng **không được bị che thành kết quả nghiệp vụ “đơn không tồn tại”**. Điều đó khiến dữ liệu hỏng khó phát hiện và có thể đánh lừa người dùng.

## 2. Tách các khái niệm Create, Rehydrate, Mapper và Repository

| Thành phần | Đầu vào | Trách nhiệm | Không nên làm |
| --- | --- | --- | --- |
| **Factory tạo mới** `Order.place(...)` | Command/giá trị cho một đơn mới | Kiểm tra dữ liệu, xác lập trạng thái khởi tạo và event của hành vi tạo | Khôi phục trạng thái lịch sử tùy ý |
| **Factory khôi phục** `Order.rehydrate(snapshot)` | Trạng thái miền được giải mã | Kiểm tra **toàn bộ invariant** rồi dựng entity có identity/version lịch sử | Phát `OrderPlaced` chỉ vì vừa đọc; bỏ qua validate |
| **Persistence mapper** | SQL row, document, ORM DTO | Chuyển enum, kiểu, đơn vị, null, quan hệ, thứ tự dòng và lỗi dữ liệu sang **snapshot miền** | Tự quyết định luật nghiệp vụ hay “chữa” dữ liệu sai trong im lặng |
| **Repository output port** | Câu hỏi từ use case, ví dụ `getById(orderId)` | Cam kết trả entity hợp lệ hoặc kết quả/lỗi được mô tả | Lộ `OrderRow`/`PrismaModel`/`SQLException` |
| **Persistence adapter** | Port và database/driver | Đọc dữ liệu nhất quán, gọi mapper, phân loại lỗi, trả entity qua port | Yêu cầu domain import driver hoặc ORM |
| **Use case** | Mục tiêu và danh tính actor | Điều phối hành vi trên entity đã hợp lệ | Tự điền giá trị mặc định vào dữ liệu hỏng |

**Sự khác biệt quan trọng:** `place` và `rehydrate` có thể cùng dùng một bộ kiểm tra invariant, nhưng **không có cùng tác dụng phụ**. `place` diễn đạt một hành vi mới, có thể phát domain event. `rehydrate` dựng lại *sự thật đã được lưu*, không phải phát lại một hành động tạo mới.

### Vì sao không gọi constructor công khai cho mọi trường hợp?

Nếu dùng `new Order(id, status, total, ...)` mà không có validation, mọi caller đều có thể tạo state bất hợp lệ. Nếu buộc tất cả trường đều có default, snapshot không đầy đủ có thể biến thành order “hợp lệ giả”. Một cách thường dễ kiểm soát hơn là **constructor private/protected**, factory tạo mới riêng và factory khôi phục có kiểm tra rõ.

Tuy vậy, không có quy định cứng về tên `rehydrate`, `restore`, `fromSnapshot` hay `reconstitute`. Điều bắt buộc về mặt thiết kế là **đối tượng sau khi dựng lại thỏa bất biến cần thiết và không làm phát sinh sự kiện ngoài ý muốn**.

## 3. Mô hình luồng và hướng phụ thuộc theo Clean Architecture

```mermaid
flowchart LR
    UI["HTTP controller"] --> UC["GetOrderDetails use case"]
    UC --> PORT["OrderRepository (output port)"]
    UC --> DOMAIN["Order / DeliveryAddress / OrderLine"]
    SQL["SqlOrderRepository (adapter)"] --> PORT
    SQL --> MAPPER["OrderSnapshotMapper"]
    MAPPER --> DOMAIN
    SQL --> GW["OrderRowsGateway / transaction"]
    GW --> DB[("SQL DB / ORM")]
    ROOT["Composition root"] --> UC
    ROOT --> SQL
    ROOT --> GW
```

Trong **phụ thuộc mã nguồn**, `application` chỉ tham chiếu `OrderRepository` và domain; `SqlOrderRepository` cùng mapper ở vòng ngoài có quyền import domain và port. Domain **không** import `OrderSnapshotMapper`, `DbOrderRow`, framework hoặc `EntityManager`. Composition root ghép adapter cụ thể vào use case.

Ở **runtime**, lời gọi `useCase → repository instance → database` là bình thường. Nó không vi phạm Dependency Rule vì use case không import implementation phía ngoài.

### Một aggregate có thể cần nhiều hàng dữ liệu

```mermaid
flowchart TD
    Head["orders row: O-17"] --> Snapshot["OrderSnapshot (domain-shaped data)"]
    Lines["order_lines rows: O-17"] --> Snapshot
    Snapshot --> Validate{"Kiểm tra kiểu và invariant"}
    Validate -->|"Hợp lệ"| Entity["Order entity"]
    Validate -->|"Không hợp lệ"| Failure["DataIntegrityFailure"]
    Missing["Không có orders row"] --> NotFound["null / NOT_FOUND"]
```

Hai nhánh **không tìm thấy** và **dữ liệu sai** phải được phân biệt ngay trong adapter. Với một aggregate, mapper còn cần kiểm tra **đầy đủ quan hệ con** trước khi kết luận có thể khôi phục thành công.

## 4. Xác định bất biến miền trước khi viết mapper

Ví dụ dùng `Order` và các quy tắc **minh họa** (không đại diện cho mọi sàn thương mại điện tử):

**R1.** `id` và `customerId` là chuỗi không rỗng; `version` là số nguyên an toàn, không âm.

**R2.** Trạng thái nằm trong `PLACED`, `PACKING`, `SHIPPED`, `CANCELLED`. Không tự động gán trạng thái mặc định cho mã không biết.

**R3.** Đơn có ít nhất một dòng hàng. Mỗi `sku` không rỗng, không trùng trong đơn; `quantity` là số nguyên dương; `unitPriceMinor` là số nguyên không âm theo **đơn vị nhỏ nhất**. Không dùng float cho các phép cộng tiền thiếu kiểm soát.

**R4.** `currencyCode` là chuỗi ba chữ cái viết hoa theo quy ước của bài, và tất cả dòng hàng dùng cùng currency của order.

**R5.** `totalMinorUnits` bằng tổng `quantity × unitPriceMinor` của tất cả dòng; phép nhân/cộng phải nằm trong miền số nguyên an toàn của JavaScript. Tổng được lưu trong DB là một thông tin cần **kiểm tra**, không phải nguồn được tin tuyệt đối.

**R6.** `createdAtEpochMs` là mốc UTC hợp lệ dưới dạng số nguyên không âm. Nếu trạng thái là `SHIPPED`, `shippedAtEpochMs` phải có giá trị không trước `createdAtEpochMs`; trạng thái khác phải có `shippedAtEpochMs = null`. Đây là quy tắc đơn giản hóa của ví dụ: một hệ thống cho phép hủy sau giao hàng hoặc trả hàng cần model khác.

**R7.** `DeliveryAddress` có `line1`, `city`, mã quốc gia gồm hai chữ cái; `postalCode` được phép rỗng. Đây là kiểm tra **cấu trúc**, không phải xác minh địa chỉ có tồn tại ngoài đời.

**R8.** Khi **tạo order mới**, domain có thể ghi nhận `ORDER_PLACED`. Khi **khôi phục** order đã có, tập domain event chưa phát phải **rỗng**.

**R9.** Toàn bộ header và dòng hàng phải được đọc từ một snapshot nhất quán theo hợp đồng; không trộn header version N với lines version N+1 do đọc xen giữa hai thao tác ghi.

Một mapper “đọc được mọi kiểu dữ liệu” nhưng bỏ qua R1–R9 **không phải** mapper phù hợp với miền đang sử dụng.

### Ma trận invariant và vị trí kiểm tra

| Bất biến | Mapper/decoder | Domain factory | Database |
| --- | --- | --- | --- |
| Mã trạng thái SQL `P/K/S/X` | Chuyển sang tên miền, từ chối mã lạ | Chỉ chấp nhận trạng thái hợp lệ | Có thể có CHECK |
| ID không rỗng | Không ép null thành chuỗi | Kiểm tra ID hợp lệ | PK/NOT NULL khi phù hợp |
| Đơn ≥ 1 dòng | Kiểm tra load đầy đủ | Từ chối mảng rỗng | FK không tự bảo đảm luôn có dòng |
| Số lượng và đơn giá | Parse số nguyên an toàn | Kiểm tra dương/không âm và overflow | CHECK/DECIMAL/BIGINT |
| Tổng khớp chi tiết | Đưa tổng và lines vào snapshot | Tính lại và so sánh | Trigger/constraint nếu cần |
| `SHIPPED` có timestamp | Chuyển null/epoch minh bạch | Kiểm tra quan hệ status–timestamp | CHECK bổ sung nếu hợp lý |
| Domain event lúc đọc | Không tự tạo mới | `rehydrate` không thêm event | Không thuộc trách nhiệm DB |
| Snapshot nhất quán | Đọc trong transaction/snapshot thích hợp | Chỉ kiểm tra giá trị đã nhận | Isolation/transaction |

**Lặp lại một bất biến ở nhiều tầng có thể là cố ý.** Domain là nơi diễn đạt chân lý của model; database kiểm soát cạnh tranh và chống đường ghi ngoài luồng; mapper là ranh giới chuyển dữ liệu không đáng tin sang dạng hiểu được.

## 5. Domain: value object và factory khôi phục có kiểm tra

Dùng TypeScript để minh họa các ranh giới. Mỗi code block dưới đây là **một file riêng**, và code cố ý không chứa Express, Prisma hoặc decorator ORM trong domain.

### 5.1. Địa chỉ là value object, không phải DTO của bảng

```typescript
// domain/orders/DeliveryAddress.ts
export type AddressState = Readonly<{
  line1: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

export class InvalidDomainState extends Error {
  constructor(public readonly reason: string) {
    super(reason);
    this.name = "InvalidDomainState";
  }
}

export class DeliveryAddress {
  private constructor(
    public readonly line1: string,
    public readonly city: string,
    public readonly postalCode: string,
    public readonly countryCode: string
  ) {}

  static fromState(state: AddressState): DeliveryAddress {
    if (!state ||
        typeof state.line1 !== "string" ||
        typeof state.city !== "string" ||
        typeof state.postalCode !== "string" ||
        typeof state.countryCode !== "string") {
      throw new InvalidDomainState("ADDRESS_FIELDS_INVALID");
    }

    const line1 = state.line1.trim();
    const city = state.city.trim();
    const postalCode = state.postalCode.trim();
    const countryCode = state.countryCode.trim().toUpperCase();

    if (!line1 || !city || !/^[A-Z]{2}$/.test(countryCode)) {
      throw new InvalidDomainState("ADDRESS_INVALID");
    }
    return new DeliveryAddress(
      line1, city, postalCode, countryCode
    );
  }

  toState(): AddressState {
    return {
      line1: this.line1,
      city: this.city,
      postalCode: this.postalCode,
      countryCode: this.countryCode
    };
  }

  equals(other: DeliveryAddress): boolean {
    return this.line1 === other.line1 &&
      this.city === other.city &&
      this.postalCode === other.postalCode &&
      this.countryCode === other.countryCode;
  }
}
```

`fromState` bảo vệ invariant dù được gọi khi tạo mới hay khi đọc DB. Adapter có thể chuyển các cột `ship_address_line1`, `ship_city` thành `AddressState`, nhưng domain **không biết tên cột**.

Lưu ý: chuẩn hóa chữ hoa của mã quốc gia chỉ là quy tắc được xác nhận trong miền ví dụ. Không nên tự trim, làm tròn tiền hoặc sửa địa chỉ lịch sử theo cảm tính. **Chuẩn hóa mang ý nghĩa nghiệp vụ phải được định nghĩa**, không được phát sinh chỉ vì mapper đang tiện xử lý.

### 5.2. OrderLine và snapshot miền

```typescript
// domain/orders/Order.ts
import {
  DeliveryAddress,
  InvalidDomainState,
  type AddressState
} from "./DeliveryAddress";

export type OrderStatus =
  | "PLACED"
  | "PACKING"
  | "SHIPPED"
  | "CANCELLED";

export type OrderLineState = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

export type OrderState = Readonly<{
  id: string;
  customerId: string;
  version: number;
  status: OrderStatus;
  currencyCode: string;
  createdAtEpochMs: number;
  shippedAtEpochMs: number | null;
  address: AddressState;
  lines: readonly OrderLineState[];
  totalMinorUnits: number;
}>;

export type OrderDomainEvent =
  Readonly<{ kind: "ORDER_PLACED"; orderId: string }>;

function isNonEmpty(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function totalOf(
  lines: readonly OrderLineState[]
): {
  safeLines: ReadonlyArray<OrderLineState>;
  total: number;
} {
  if (!Array.isArray(lines) || lines.length === 0) {
    throw new InvalidDomainState("ORDER_REQUIRES_LINES");
  }

  const seen = new Set<string>();
  const normalized: OrderLineState[] = [];
  let total = 0;

  for (const line of lines) {
    if (!line || !isNonEmpty(line.sku) ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceMinor) ||
        line.unitPriceMinor < 0) {
      throw new InvalidDomainState("ORDER_LINE_INVALID");
    }

    const sku = line.sku.trim();
    if (seen.has(sku)) {
      throw new InvalidDomainState("DUPLICATE_ORDER_SKU");
    }
    seen.add(sku);

    const lineTotal = line.quantity * line.unitPriceMinor;
    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(total + lineTotal)) {
      throw new InvalidDomainState("ORDER_AMOUNT_OVERFLOW");
    }
    total += lineTotal;

    normalized.push(Object.freeze({
      sku,
      quantity: line.quantity,
      unitPriceMinor: line.unitPriceMinor
    }));
  }

  return {
    safeLines: Object.freeze(normalized),
    total
  };
}
```

Ở đây `OrderLineState` là **dạng dữ liệu của miền**, không phải `order_lines` row. Dù dùng object thuần thay vì class `OrderLine`, các dòng hàng vẫn được kiểm tra, sao chép và đóng băng trước khi được giữ bên trong entity. Các hệ thống cần hành vi phức tạp hơn có thể tạo `OrderLine` thành entity/value object riêng.

### 5.3. Rehydrate kiểm tra toàn bộ trạng thái trước khi tạo object

```typescript
// domain/orders/Order.ts (tiếp)

export class Order {
  private readonly pendingEvents: OrderDomainEvent[] = [];

  private constructor(
    public readonly id: string,
    public readonly customerId: string,
    public readonly version: number,
    public readonly status: OrderStatus,
    public readonly currencyCode: string,
    public readonly createdAtEpochMs: number,
    public readonly shippedAtEpochMs: number | null,
    private readonly addressValue: DeliveryAddress,
    private readonly lineValues: ReadonlyArray<OrderLineState>,
    public readonly totalMinorUnits: number
  ) {}

  static rehydrate(state: OrderState): Order {
    if (!state ||
        !isNonEmpty(state.id) ||
        !isNonEmpty(state.customerId) ||
        !Number.isSafeInteger(state.version) ||
        state.version < 0) {
      throw new InvalidDomainState("ORDER_ID_OR_VERSION_INVALID");
    }

    if (!["PLACED", "PACKING", "SHIPPED", "CANCELLED"]
          .includes(state.status)) {
      throw new InvalidDomainState("ORDER_STATUS_INVALID");
    }

    if (typeof state.currencyCode !== "string" ||
        !/^[A-Z]{3}$/.test(state.currencyCode)) {
      throw new InvalidDomainState("CURRENCY_INVALID");
    }

    if (!Number.isSafeInteger(state.createdAtEpochMs) ||
        state.createdAtEpochMs < 0) {
      throw new InvalidDomainState("CREATED_AT_INVALID");
    }

    if (state.status === "SHIPPED") {
      if (!Number.isSafeInteger(state.shippedAtEpochMs) ||
          state.shippedAtEpochMs! < state.createdAtEpochMs) {
        throw new InvalidDomainState("SHIPPED_AT_REQUIRED");
      }
    } else if (state.shippedAtEpochMs !== null) {
      throw new InvalidDomainState("SHIPPED_AT_UNEXPECTED");
    }

    const address = DeliveryAddress.fromState(state.address);
    const { safeLines, total } = totalOf(state.lines);

    if (!Number.isSafeInteger(state.totalMinorUnits) ||
        total !== state.totalMinorUnits) {
      throw new InvalidDomainState("ORDER_TOTAL_MISMATCH");
    }

    // Không thực thi lại place(), ship() hoặc phát domain event.
    return new Order(
      state.id.trim(),
      state.customerId.trim(),
      state.version,
      state.status,
      state.currencyCode,
      state.createdAtEpochMs,
      state.shippedAtEpochMs,
      address,
      safeLines,
      total
    );
  }

  static place(input: {
    id: string;
    customerId: string;
    currencyCode: string;
    nowEpochMs: number;
    address: AddressState;
    lines: readonly OrderLineState[];
  }): Order {
    // Factory tạo mới tái sử dụng kiểm tra invariant.
    const calculated = totalOf(input.lines).total;

    const order = Order.rehydrate({
      id: input.id,
      customerId: input.customerId,
      version: 0,
      status: "PLACED",
      currencyCode: input.currencyCode,
      createdAtEpochMs: input.nowEpochMs,
      shippedAtEpochMs: null,
      address: input.address,
      lines: input.lines,
      totalMinorUnits: calculated
    });

    // Sự kiện chỉ ghi nhận khi hành vi đặt đơn mới diễn ra.
    order.pendingEvents.push({
      kind: "ORDER_PLACED",
      orderId: order.id
    });
    return order;
  }

  get deliveryAddress(): DeliveryAddress {
    return this.addressValue;
  }

  get lines(): ReadonlyArray<OrderLineState> {
    return this.lineValues;
  }

  get domainEvents(): readonly OrderDomainEvent[] {
    return [...this.pendingEvents];
  }

  canStartPacking(): boolean {
    return this.status === "PLACED";
  }

  toState(): OrderState {
    return {
      id: this.id,
      customerId: this.customerId,
      version: this.version,
      status: this.status,
      currencyCode: this.currencyCode,
      createdAtEpochMs: this.createdAtEpochMs,
      shippedAtEpochMs: this.shippedAtEpochMs,
      address: this.addressValue.toState(),
      lines: this.lineValues.map(line => ({ ...line })),
      totalMinorUnits: this.totalMinorUnits
    };
  }
}
```

**Những điểm cần quan sát:**

1. Constructor private không cho adapter tạo `Order` sai trạng thái rồi sửa từng thuộc tính.
2. `rehydrate` giữ **identity, version, timestamp và trạng thái lịch sử**, sau khi xác minh tất cả bất biến.
3. `place` tạo một order ở phiên bản ban đầu và là **nơi ghi nhận event của hành vi tạo**; `rehydrate` không có event mới.
4. `totalMinorUnits` được đối chiếu với phép tính từ các dòng hàng; không tin cột tổng chỉ vì DB trả về một con số.
5. `Order` không biết SQL, tên cột, JSON, transaction hay ORM. Nó nhận `OrderState` **đã diễn đạt bằng ngôn ngữ miền**.

**Giới hạn minh họa:** các giá trị tiền dùng JavaScript safe integer; nếu số tiền vượt giới hạn này hoặc cần độ chính xác thập phân theo loại tiền, có thể dùng `bigint` hoặc thư viện decimal phù hợp, cùng contract rõ về serialization. Ràng buộc “mã quốc gia 2 ký tự” và “trạng thái SHIPPED phải có thời điểm” là **quy ước ví dụ**, không tự động áp dụng cho mọi doanh nghiệp.

## 6. SQL row không phải OrderState và càng không phải entity

Một schema hạ tầng có thể như sau:

```sql
CREATE TABLE orders (
  order_id            TEXT PRIMARY KEY,
  customer_id         TEXT NOT NULL,
  version             BIGINT NOT NULL,
  state_code          CHAR(1) NOT NULL,
  currency_code       CHAR(3) NOT NULL,
  created_at_epoch_ms BIGINT NOT NULL,
  shipped_at_epoch_ms BIGINT NULL,
  ship_address_line1  TEXT NOT NULL,
  ship_city           TEXT NOT NULL,
  ship_postal_code    TEXT NOT NULL,
  ship_country_code   CHAR(2) NOT NULL,
  total_minor_units   BIGINT NOT NULL
);

CREATE TABLE order_lines (
  order_id         TEXT NOT NULL REFERENCES orders(order_id),
  line_no          INTEGER NOT NULL,
  sku              TEXT NOT NULL,
  quantity         INTEGER NOT NULL,
  unit_price_minor BIGINT NOT NULL,
  PRIMARY KEY (order_id, line_no)
);
```

Đây là **schema ví dụ**, chưa đầy đủ index, ràng buộc nghiệp vụ, transaction hay chính sách xóa. Lưu ý `state_code='S'` không xuất hiện trong domain: domain dùng `SHIPPED`.

Đối tượng ORM/driver trả về có thể có kiểu không đồng nhất:

- `BIGINT` có thể được driver trả thành `bigint`, `string` hoặc `number` theo cấu hình.
- Timestamp có thể trả `Date` hoặc `string`, cần contract timezone rõ.
- Nullable column trả `null`, không phải một số 0 tùy tiện.
- `CHAR` có thể được xử lý khác nhau giữa driver; cần quy tắc chuẩn hóa đã xác nhận.
- Schema cũ có enum chưa biết hoặc dữ liệu trước migration.
- Query nhiều bảng có thể tạo dòng trùng, thiếu hoặc lệch thứ tự.

Vì vậy, ở boundary của adapter, nên coi payload DB như **dữ liệu phải kiểm tra**, không mặc định mọi type annotation từ ORM chứng minh được dữ liệu đang ở trạng thái hợp lệ.

## 7. Viết Persistence Mapper giải mã có chủ đích

### 7.1. Định nghĩa row DTO ngoài domain

```typescript
// adapters/sql/OrderSnapshotMapper.ts
import {
  Order,
  type OrderLineState,
  type OrderState,
  type OrderStatus
} from "../../domain/orders/Order";
import { InvalidDomainState }
  from "../../domain/orders/DeliveryAddress";

// Giá trị raw có thể khác nhau theo driver/cấu hình/legacy data.
export type RawOrderHead = Readonly<{
  order_id: unknown;
  customer_id: unknown;
  version: unknown;
  state_code: unknown;
  currency_code: unknown;
  created_at_epoch_ms: unknown;
  shipped_at_epoch_ms: unknown;
  ship_address_line1: unknown;
  ship_city: unknown;
  ship_postal_code: unknown;
  ship_country_code: unknown;
  total_minor_units: unknown;
}>;

export type RawOrderLine = Readonly<{
  line_no: unknown;
  sku: unknown;
  quantity: unknown;
  unit_price_minor: unknown;
}>;

export class InvalidStoredOrderSnapshot extends Error {
  constructor(public readonly reason: string) {
    super("INVALID_STORED_ORDER_SNAPSHOT");
    this.name = "InvalidStoredOrderSnapshot";
  }
}
```

`RawOrderHead` và `RawOrderLine` là **kiểu của adapter**, không phải kiểu được đưa vào use case. Dùng `unknown` nhấn mạnh rằng dữ liệu đi vào phải được kiểm tra ở runtime, ngay cả khi driver có generic type `query<T>()`.

### 7.2. Decoder cho chuỗi, số nguyên và mã trạng thái

```typescript
// adapters/sql/OrderSnapshotMapper.ts (tiếp)
function invalid(field: string): never {
  throw new InvalidStoredOrderSnapshot(field);
}

function textField(value: unknown, field: string): string {
  if (typeof value !== "string") invalid(field);
  return value;
}

function safeInt(value: unknown, field: string): number {
  if (typeof value === "number" && Number.isSafeInteger(value)) {
    return value;
  }

  if (typeof value === "bigint" &&
      value >= BigInt(Number.MIN_SAFE_INTEGER) &&
      value <= BigInt(Number.MAX_SAFE_INTEGER)) {
    return Number(value);
  }

  if (typeof value === "string" &&
      /^-?(0|[1-9][0-9]*)$/.test(value)) {
    const parsed = Number(value);
    if (Number.isSafeInteger(parsed)) return parsed;
  }

  return invalid(field);
}

function optionalInt(
  value: unknown,
  field: string
): number | null {
  return value === null ? null : safeInt(value, field);
}

const STATUS_CODES: Readonly<Record<string, OrderStatus>> = {
  P: "PLACED",
  K: "PACKING",
  S: "SHIPPED",
  X: "CANCELLED"
};

function orderStatus(value: unknown): OrderStatus {
  const code = textField(value, "state_code");
  const status = STATUS_CODES[code];
  if (!status) return invalid("state_code");
  return status;
}
```

**Không chuyển `null` thành `0`, chuỗi trống thành `PLACED` hoặc mã không biết thành `CANCELLED`.** Phép chuyển đổi “cho chạy được” có thể làm sai chính sách sâu bên trong.

`safeInt` chỉ chấp nhận số nguyên được biểu diễn chính xác trong miền `Number.MAX_SAFE_INTEGER`, từ chối số thập phân, giá trị không hữu hạn, chuỗi không theo định dạng đã quy ước và số quá lớn. Đây là lựa chọn kỹ thuật tương thích với domain của ví dụ; với tiền lớn, cần thiết kế domain type khác trước khi đổi decoder.

**Về thời gian:** ví dụ lưu epoch milliseconds để phép chuyển minh bạch. Nếu DB dùng `TIMESTAMP WITHOUT TIME ZONE`, phải xác định timezone nguồn bằng schema/contract, không tự đoán local timezone của server. Nếu dùng ISO 8601, yêu cầu offset hoặc `Z` rõ và kiểm tra round-trip.

### 7.3. Dựng danh sách dòng theo vị trí và phát hiện quan hệ lỗi

```typescript
// adapters/sql/OrderSnapshotMapper.ts (tiếp)
function decodeLines(
  rows: readonly RawOrderLine[]
): readonly OrderLineState[] {
  const parsed = rows.map(row => ({
    lineNo: safeInt(row.line_no, "line_no"),
    sku: textField(row.sku, "sku"),
    quantity: safeInt(row.quantity, "quantity"),
    unitPriceMinor: safeInt(
      row.unit_price_minor, "unit_price_minor"
    )
  }));

  // SQL không bảo đảm thứ tự nếu thiếu ORDER BY.
  // Sau khi sắp, phát hiện vị trí trùng và khoảng trống.
  parsed.sort((a, b) => a.lineNo - b.lineNo);
  parsed.forEach((row, index) => {
    if (row.lineNo !== index + 1) {
      invalid("order_lines_sequence");
    }
  });

  return parsed.map(row => ({
    sku: row.sku,
    quantity: row.quantity,
    unitPriceMinor: row.unitPriceMinor
  }));
}
```

`line_no` ở đây là chi tiết hạ tầng dùng để bảo toàn thứ tự. Domain `OrderLineState` không cần biết cột `line_no` vì thứ tự đã được biểu diễn bằng vị trí trong mảng. Nếu thứ tự dòng **không phải** quy tắc miền, mapper vẫn nên tạo thứ tự ổn định để test/serialization nhất quán, nhưng không được bịa nghĩa nghiệp vụ.

Nếu `rows` rỗng do query bỏ sót bảng liên quan, domain factory sẽ từ chối theo R3. Không được tự tạo một dòng “sản phẩm mặc định” để che lỗi load.

### 7.4. Chuyển từ raw rows sang OrderState rồi gọi factory miền

```typescript
// adapters/sql/OrderSnapshotMapper.ts (tiếp)
export function restoreOrder(
  head: RawOrderHead,
  rawLines: readonly RawOrderLine[]
): Order {
  try {
    const state: OrderState = {
      id: textField(head.order_id, "order_id"),
      customerId: textField(head.customer_id, "customer_id"),
      version: safeInt(head.version, "version"),
      status: orderStatus(head.state_code),
      currencyCode: textField(
        head.currency_code, "currency_code"
      ),
      createdAtEpochMs: safeInt(
        head.created_at_epoch_ms, "created_at_epoch_ms"
      ),
      shippedAtEpochMs: optionalInt(
        head.shipped_at_epoch_ms, "shipped_at_epoch_ms"
      ),
      address: {
        line1: textField(
          head.ship_address_line1, "ship_address_line1"
        ),
        city: textField(head.ship_city, "ship_city"),
        postalCode: textField(
          head.ship_postal_code, "ship_postal_code"
        ),
        countryCode: textField(
          head.ship_country_code, "ship_country_code"
        )
      },
      lines: decodeLines(rawLines),
      totalMinorUnits: safeInt(
        head.total_minor_units, "total_minor_units"
      )
    };

    // Đường DUY NHẤT biến snapshot thành entity dùng được.
    return Order.rehydrate(state);
  } catch (error: unknown) {
    if (error instanceof InvalidStoredOrderSnapshot) {
      throw error;
    }
    if (error instanceof InvalidDomainState) {
      throw new InvalidStoredOrderSnapshot(
        "DOMAIN_INVARIANT_VIOLATION"
      );
    }
    throw error; // Không che bug lập trình bất ngờ.
  }
}
```

**Hai tầng bảo vệ:**

1. **Decoder adapter** giải quyết ngôn ngữ/kiểu của DB: `S → SHIPPED`, `"325000" → 325000`, null, vị trí các dòng.
2. **Domain rehydrate** bảo vệ bất biến nghiệp vụ: trạng thái–thời gian, đơn có dòng, total khớp, ID/version hợp lệ.

Mapper **không cần** biết vì sao status `SHIPPED` yêu cầu timestamp; nó chỉ đưa đủ dữ liệu đã giải mã cho domain kiểm tra. Nếu mapper tự viết tất cả luật, chính sách dễ bị nhân bản ở nhiều adapter.

## 8. Repository adapter phải đọc snapshot nhất quán

Giả sử adapter chạy hai query:

```sql
SELECT * FROM orders WHERE order_id = $1;
SELECT * FROM order_lines WHERE order_id = $1 ORDER BY line_no;
```

Nếu một luồng khác cập nhật order và lines **giữa hai query**, kết quả có thể là header phiên bản mới với dòng phiên bản cũ. Khi đó `totalMinorUnits` không khớp, hoặc tệ hơn, dữ liệu tình cờ khớp nhưng không phản ánh cùng một trạng thái nghiệp vụ.

Để có thể khôi phục aggregate tin cậy, cần mô tả **mức nhất quán đọc** và cơ chế bảo đảm: đọc trong một snapshot transaction thích hợp (ví dụ một transaction `REPEATABLE READ` theo semantics của DB), một query trả về graph nhất quán, hoặc cơ chế snapshot/version rõ ràng. **Hai câu SELECT tuần tự trong READ COMMITTED không mặc nhiên thấy cùng một snapshot.**

### 8.1. Output port ứng dụng chỉ trả entity hợp lệ

```typescript
// application/orders/OrderRepository.ts
import type { Order } from "../../domain/orders/Order";

export class OrderDataIntegrityFailure extends Error {
  constructor() {
    super("ORDER_DATA_INTEGRITY_FAILURE");
    this.name = "OrderDataIntegrityFailure";
  }
}

export interface OrderRepository {
  // null: không có order với ID đó.
  // Order: được rehydrate và thỏa invariant hiện tại.
  // OrderDataIntegrityFailure: có dữ liệu nhưng không hợp lệ.
  getById(orderId: string): Promise<Order | null>;
}
```

Đây là **hợp đồng của phía trong**. Nó không nhắc `RawOrderHead`, `SELECT` hoặc ORM entity. Lỗi `OrderDataIntegrityFailure` có ý nghĩa kỹ thuật trung lập: ứng dụng không nhận được một aggregate đáng tin để xử lý. Nó **không phải** `ORDER_NOT_FOUND` và không phải lỗi do khách nhập sai địa chỉ.

### 8.2. Gateway đọc của infrastructure có transaction/snapshot

```typescript
// adapters/sql/OrderRowsGateway.ts
import type {
  RawOrderHead,
  RawOrderLine
} from "./OrderSnapshotMapper";

export interface OrderRowsTransaction {
  loadHead(orderId: string): Promise<RawOrderHead | null>;
  loadLines(orderId: string): Promise<readonly RawOrderLine[]>;
}

export interface OrderRowsGateway {
  // Implementation phải bảo đảm head và lines cùng snapshot.
  // Có thể dùng transaction isolation phù hợp của DB.
  withConsistentSnapshot<T>(
    action: (tx: OrderRowsTransaction) => Promise<T>
  ): Promise<T>;
}
```

`OrderRowsGateway` là abstraction **nội bộ tầng SQL**, không phải port của application. Nó có thể được hiện thực bằng driver/ORM, và được phép biết transaction/connection. Phía application chỉ nhận `OrderRepository`.

### 8.3. SQL adapter ghép đọc dữ liệu và chuyển lỗi

```typescript
// adapters/sql/SqlOrderRepository.ts
import type { Order }
  from "../../domain/orders/Order";
import {
  type OrderRepository,
  OrderDataIntegrityFailure
} from "../../application/orders/OrderRepository";
import type { OrderRowsGateway }
  from "./OrderRowsGateway";
import {
  restoreOrder,
  InvalidStoredOrderSnapshot
} from "./OrderSnapshotMapper";

export class SqlOrderRepository implements OrderRepository {
  constructor(private readonly gateway: OrderRowsGateway) {}

  async getById(orderId: string): Promise<Order | null> {
    const snapshot = await this.gateway.withConsistentSnapshot(
      async tx => {
        const head = await tx.loadHead(orderId);
        if (!head) return null;

        const lines = await tx.loadLines(orderId);
        return { head, lines };
      }
    );

    if (!snapshot) return null;

    try {
      return restoreOrder(snapshot.head, snapshot.lines);
    } catch (error: unknown) {
      if (error instanceof InvalidStoredOrderSnapshot) {
        // Không lộ kiểu DB/mapper ra application.
        throw new OrderDataIntegrityFailure();
      }
      throw error;
    }
  }
}
```

Khi `loadHead` trả `null`, repository trả `null` mà **không dựng entity giả**. Khi có header nhưng thiếu lines hoặc enum lạ, mapper báo lỗi dữ liệu; adapter chuyển thành lỗi trung lập cho phía trong. Khi driver đứt kết nối, đó là **lỗi vận hành khác**, cần một taxonomy/adapter mapping riêng, không được biến thành `OrderDataIntegrityFailure` hoặc `null` nếu chưa xác định đúng nguyên nhân.

**Tính nguyên tử khi ghi** là vấn đề bổ sung: khi nhiều row của cùng aggregate được cập nhật, mọi đường ghi phải tuân thủ transaction và versioning tương ứng. Chỉ bảo vệ snapshot đọc không tự bảo đảm dữ liệu ghi ra luôn hợp lệ.

## 9. Use case nhìn thấy Order, không nhìn thấy Row

```typescript
// application/orders/GetDeliveryAddress.ts
import {
  type OrderRepository
} from "./OrderRepository";
import type { AddressState }
  from "../../domain/orders/DeliveryAddress";

export type GetDeliveryAddressResult =
  | {
      kind: "FOUND";
      address: AddressState;
      version: number;
      editable: boolean;
    }
  | { kind: "ORDER_NOT_FOUND" };

export class GetDeliveryAddress {
  constructor(private readonly orders: OrderRepository) {}

  async execute(input: {
    orderId: string;
    actorCustomerId: string;
  }): Promise<GetDeliveryAddressResult> {
    if (!input.orderId.trim() || !input.actorCustomerId.trim()) {
      throw new Error("INVALID_INPUT");
    }

    const order = await this.orders.getById(input.orderId);

    // Không tiết lộ đơn của khách hàng khác.
    if (!order || order.customerId !== input.actorCustomerId) {
      return { kind: "ORDER_NOT_FOUND" };
    }

    return {
      kind: "FOUND",
      address: order.deliveryAddress.toState(),
      version: order.version,
      editable: order.status === "PLACED"
    };
  }
}
```

Use case này không thể “vô tình” nhận một `Order` có `SHIPPED` nhưng thiếu thời gian gửi, vì **repository đã cam kết rehydrate có kiểm tra**. Nếu gặp dữ liệu hỏng, lỗi `OrderDataIntegrityFailure` cần được xử lý tại error boundary/observability như lỗi nội bộ để điều tra, **không** đổi thành `ORDER_NOT_FOUND` và âm thầm che dữ liệu.

**Về bảo mật:** repository trả order theo ID, còn use case kiểm tra actor. Với môi trường nhiều tenant, hợp đồng đọc cần bao gồm phạm vi tenant và cơ chế bảo vệ tại query/adapter; không nên chỉ dựa vào việc ID “khó đoán”.

### Vì sao không trả ORM model từ repository?

Nếu `getById()` trả `PrismaOrder` hoặc `JpaOrderEntity`, use case bị ràng buộc vào thuộc tính nullable, lazy proxy, trạng thái entity manager và enum DB. Khi đổi ORM hoặc tách bảng, chính sách phải đổi theo.

Nếu trả `Order` từ một factory khôi phục hợp lệ, use case chỉ biết **ngôn ngữ miền**. Việc mapper tốn thêm một số hàm là chi phí có chủ đích để tách ranh giới thay đổi.

## 10. Khôi phục không được phát lại domain event hoặc tác dụng phụ

Tưởng tượng `Order.place()` tạo event `ORDER_PLACED` để kích hoạt email, audit hay outbox. Nếu persistence adapter gọi `Order.place()` mỗi khi SELECT row rồi đặt lại `id`/`status`, mỗi lần xem đơn có thể phát lại **sự kiện đặt hàng**. Đây là bug rất nghiêm trọng.

```mermaid
sequenceDiagram
    participant UC as GetDeliveryAddress
    participant Repo as SqlOrderRepository
    participant Mapper as OrderSnapshotMapper
    participant Domain as Order.rehydrate
    UC->>Repo: getById("O-17")
    Repo->>Repo: Đọc head + lines nhất quán
    Repo->>Mapper: restoreOrder(head, lines)
    Mapper->>Domain: rehydrate(validated state)
    Domain-->>Mapper: Order, pendingEvents = []
    Mapper-->>Repo: Order
    Repo-->>UC: Order
    Note over UC,Domain: Không gọi Order.place và không publish event
```

### Phân biệt các thao tác dễ nhầm

| Hành động | Có phải hành vi nghiệp vụ mới? | Có thể phát domain event mới? |
| --- | --- | --- |
| `Order.place(input)` | Có, đặt đơn mới | Có, nếu chính sách quy định |
| `Order.rehydrate(state)` | Không, dựng lại trạng thái đã tồn tại | **Không** |
| `Order.markShipped(at)` | Có, chuyển trạng thái theo rule | Có, nếu thực hiện hợp lệ |
| ORM load/caching | Không | **Không** |
| Event replay trong event-sourced model | Dựng trạng thái từ event lịch sử | Không phát lại event outbound như event mới |
| Migration/repair lịch sử | Hành động dữ liệu có kiểm soát | Có thể có audit riêng, không tự xem như nghiệp vụ mới |

Với **event sourcing**, rehydrate thường áp dụng các event cũ để tái tạo state. Điều quan trọng là **replay lịch sử không tự tạo outbound event mới** hoặc gọi email/payout lần nữa. Nếu code domain dùng chung method xử lý event, cần phân biệt mode “apply historical event” với “decide new event”.

## 11. Null, enum, số tiền và thời gian là bốn nguồn lỗi lớn

### 11.1. Null và giá trị vắng mặt

Giả sử `ship_postal_code` nullable ở schema cũ. Bài toán thực tế phải quyết định:

- Miền có thật sự cho phép không có postal code không?
- Nếu có, value object có biểu diễn `null` hay chuỗi rỗng? Điều gì khác nhau?
- Nếu không, đó là dữ liệu lịch sử cần migration hay một record bị hỏng?
- Có bảo đảm tất cả luồng ghi mới không tạo null nữa không?

**Không tự đổi `null` thành chuỗi rỗng chỉ để hàm rehydrate chạy thành công.** Nếu có chính sách chuyển đổi lịch sử (ví dụ cơ quan giao hàng chấp nhận địa chỉ không postal code), hãy mô tả nó như một migration có kiểm thử, thay vì một fallback ẩn trong mapper.

### 11.2. Enum lịch sử và unknown state

```typescript
// Không nên:
const status = STATUS_CODES[raw] ?? "PLACED";
```

Nếu `raw="R"` là trạng thái `RETURNED` từ một phiên bản mới hơn, dòng trên sẽ biến một đơn trả hàng thành đơn mới đặt. Cách an toàn là **từ chối enum không được hỗ trợ**, nâng version/model nếu đó là trạng thái hợp lệ hoặc thực hiện migration có kiểm soát.

Đối với trạng thái cũ có thể chuyển nghĩa hợp lệ, có thể dùng mapper **có version/schema cụ thể**; ví dụ `legacyState='W'` tương ứng `PACKING` chỉ khi đã được xác nhận bởi nghiệp vụ. Mọi mapping cần test dữ liệu lịch sử.

### 11.3. Tiền và phép toán không chính xác

Không dùng `parseFloat("123.45")` rồi nhân `100` và mặc định mọi loại tiền đều có hai chữ số thập phân. Trong ví dụ, lưu **minor units nguyên** để so sánh tổng. Nếu dùng `DECIMAL` trong SQL, cần một decimal value object/library hoặc converter có bảo đảm không làm tròn ngoài ý muốn.

`Number.isSafeInteger` không bảo vệ nếu tổng phép nhân/cộng bị vượt range **trước khi kiểm tra** rồi bị làm tròn; vì vậy hàm `totalOf` kiểm tra tích và tổng. Với lượng tiền lớn hoặc nhiều cấp thuế/chiết khấu, nên dùng `bigint` hoặc decimal có scale rõ ràng và chuyển qua JSON bằng định dạng đã xác định.

### 11.4. Timestamp, timezone, lịch và DST

- Một `Instant`/epoch milliseconds biểu diễn **thời điểm tuyệt đối**.
- Một `LocalDate` kiểu “2026-12-10” biểu diễn **ngày lịch**, không tự có giờ hay timezone.
- `TIMESTAMP WITHOUT TIME ZONE` không đủ để suy ra UTC nếu schema không quy định.
- Nếu cần hạn “14 ngày lịch tại Việt Nam”, không thể thay bừa bằng “14 × 24 giờ UTC” ở mọi bối cảnh.
- Không tạo `new Date()` trong mapper để lấp timestamp hỏng; làm như vậy sẽ tạo **lịch sử giả**.

Kiểu thời gian nên được chọn theo ý nghĩa miền, còn persistence adapter làm việc chuyển đổi đúng đơn vị/offset.

## 12. Toàn vẹn aggregate: child collection, quan hệ và lazy loading

Một entity có nhiều phần con cần được khôi phục **đầy đủ theo ranh giới aggregate**. Với `Order`, giả định các dòng hàng là thành phần bắt buộc của aggregate.

### Rủi ro khi tải một phần

1. ORM lazy-load các dòng hàng sau khi transaction kết thúc → lỗi session hoặc dữ liệu đọc từ thời điểm khác.
2. Mapper gọi `Order.rehydrate` trước khi đã tải lines → domain thấy mảng rỗng và báo hỏng.
3. Query JOIN nhân bản dòng hàng vì join thêm bảng khác → tổng tiền bị nhân đôi.
4. Quan hệ thiếu foreign key/row bị xóa → order không còn các chi tiết bắt buộc.
5. Một số dòng được nạp từ replica trễ trong khi header từ primary → snapshot sai.
6. Quan hệ con được tải theo thứ tự không xác định → logic position/serialization thay đổi.

**Repository cần định nghĩa aggregate nào được trả về**, còn adapter phải load/mapping đủ thành phần tương ứng. Nếu chỉ cần vài trường để hiển thị danh sách, dùng **query/read model port** riêng thay vì trả một `Order` domain không đầy đủ.

### Ranh giới khác biệt: aggregate vs read projection

| Tình huống | Nên trả | Vì sao |
| --- | --- | --- |
| Đổi địa chỉ theo trạng thái, version, đơn sở hữu | `Order` được rehydrate có invariant | Use case cần hành vi miền |
| Hiển thị danh sách mã đơn và tổng tiền | `OrderSummary`/read projection | Không cần load mọi dòng và mọi hành vi |
| Báo cáo doanh thu tháng | Read model/report projection | Aggregate có thể quá nặng và không phù hợp phân tích |
| Chuẩn bị xác nhận gửi hàng | Aggregate hoặc snapshot miền phù hợp transaction | Cần chính sách chuyển trạng thái và concurrency |
| Tìm kiếm toàn văn đơn hàng | Search projection | Mức nhất quán/độ trễ cần có contract riêng |

**Không dùng “Order domain nửa chừng” để tối ưu query**. Một class tên `Order` nhưng thiếu các trường bất biến cần thiết là nguồn gây lỗi tinh vi. Thay vào đó, thiết kế DTO/read model với ý nghĩa giới hạn, không cho lẫn vào những use case có nhiệm vụ ghi.

## 13. Identity, version và concurrency khi khôi phục

Khôi phục phải bảo toàn **identity** và **version** của entity. Nếu mapper cấp ID mới hoặc reset version về 0, mọi kiểm tra optimistic concurrency của use case có thể bị vô hiệu.

Ví dụ hai người cùng đọc `Order O-17, version 4`:

```mermaid
sequenceDiagram
    participant A as Khách hàng A
    participant B as Nhân viên kho
    participant DB as Order repository
    A->>DB: getById(O-17)
    DB-->>A: Order version=4, PLACED
    B->>DB: Chuyển PACKING với expectedVersion=4
    DB-->>B: Saved version=5
    A->>DB: Đổi địa chỉ với expectedVersion=4
    DB-->>A: VERSION_CONFLICT
```

Mapper không được tạo object có `version=0` chỉ vì constructor tạo mới mặc định như vậy. Khi cập nhật, output port phải dùng **conditional update/compare-and-swap** hoặc transaction tương đương.

### Hợp đồng ghi mẫu

```typescript
// application/orders/OrderWritePort.ts
import type { Order } from "../../domain/orders/Order";

export type SaveOrderResult =
  | { kind: "SAVED"; newVersion: number }
  | { kind: "VERSION_CONFLICT" }
  | { kind: "ORDER_NOT_FOUND" };

export interface OrderWritePort {
  saveIfVersionMatches(input: {
    order: Order;
    expectedVersion: number;
  }): Promise<SaveOrderResult>;
}
```

`OrderWritePort` chỉ phát biểu nhu cầu của application; SQL adapter có thể dùng `UPDATE ... WHERE version = :expectedVersion` trong transaction. **Rehydrate đúng version là điều kiện cần, không phải điều kiện đủ** để ngăn lost update. Tính nguyên tử của thao tác ghi phải được test ở adapter thực.

### Hạn chế quan trọng

- `SAVED` cần quy định **đã commit hay mới nhận lệnh**.
- `VERSION_CONFLICT` khác một timeout không biết giao dịch đã commit chưa.
- Nếu nhiều đường ghi thay đổi cùng aggregate, tất cả phải tuân theo quy ước version/transaction.
- `Order.toState()` chỉ xuất snapshot; nó không tự ghi vào database.
- Nếu entity có child collection thay đổi, lưu phải kiểm soát deletion/insertion và total trong cùng ranh giới nhất quán.

## 14. Tại sao không “nới lỏng” invariant cho dữ liệu cũ một cách tùy tiện?

Một mâu thuẫn phổ biến khi đưa kiến trúc vào hệ thống lâu năm:

> “Dữ liệu cũ đang có nhiều order thiếu địa chỉ; nếu `rehydrate` validate chặt sẽ làm trang quản trị lỗi. Hay cho `rehydrate` bỏ qua validate để mọi bản ghi đều vào được?”

Cách giải quyết này làm **domain không còn đáng tin** và đẩy gánh nặng xử lý null/sai state vào mọi use case. Thay vào đó cần **phân loại nguồn bất tương thích** và quyết định rõ:

| Trường hợp | Hướng xử lý |
| --- | --- |
| Dữ liệu thật sự hỏng do bug | Quarantine/repair theo quy trình có audit, không che trong mapper |
| Schema cũ có trường không tồn tại | Migration/backfill có kiểm chứng, hoặc mapper theo version rõ |
| Quy tắc mới không áp dụng hồi tố | Thiết kế mô hình thể hiện **trạng thái lịch sử hợp lệ**, không ép tất cả bản ghi vào rule mới thiếu căn cứ |
| Read UI cần hiển thị dữ liệu hỏng để sửa | Tạo **admin read projection** cho kiểm tra, không giả dạng một aggregate hợp lệ |
| Mã enum cũ có nghĩa tương đương | Conversion có version và test tương thích, theo quyết định nghiệp vụ |
| Dữ liệu thuộc hệ thống khác chưa đáng tin | Anti-Corruption Layer và staging/validation trước khi đưa vào domain |

### Một pipeline migration an toàn

1. **Thống kê** số record theo loại sai lệch mà không lộ dữ liệu nhạy cảm.
2. **Xác nhận** với người sở hữu nghiệp vụ xem record nào hợp lệ theo lịch sử.
3. **Định nghĩa quy tắc chuyển đổi rõ** cho từng dạng, bao gồm trường hợp không thể tự chữa.
4. **Viết migration/backfill có thể thử và đối soát** trên bản sao dữ liệu.
5. **Bổ sung constraint** ở database nếu phù hợp để chặn dữ liệu mới sai.
6. **Chạy contract/integration tests** với cả dữ liệu cũ và mới.
7. **Triển khai theo trình tự tương thích**, có phương án rollback và theo dõi lỗi.
8. **Giữ `rehydrate` nghiêm ngặt với mô hình đã thống nhất**, thay vì mặc định không kiểm tra.

Có thể tồn tại **phiên bản entity/domain model** hoặc các kiểu state phân biệt để mô tả sự tiến hóa nghiệp vụ; việc đó cần thiết kế chứ không chỉ thêm một nhánh `if(legacy) return anything`.

## 15. Kiểm thử mapper bằng dữ liệu hợp lệ và bị hỏng

Ví dụ Vitest dưới đây chạy trực tiếp `restoreOrder`, không yêu cầu database. Nó kiểm tra **phép ánh xạ và invariant tại boundary**, nhưng không chứng minh transaction/snapshot của database là chính xác.

### 15.1. Fixture hợp lệ và các case dữ liệu hỏng

```typescript
// tests/OrderSnapshotMapper.test.ts
import { describe, expect, it } from "vitest";
import {
  restoreOrder,
  InvalidStoredOrderSnapshot,
  type RawOrderHead,
  type RawOrderLine
} from "../adapters/sql/OrderSnapshotMapper";

const validHead: RawOrderHead = {
  order_id: "O-17",
  customer_id: "C-9",
  version: "4",
  state_code: "P",
  currency_code: "VND",
  created_at_epoch_ms: "1796832000000",
  shipped_at_epoch_ms: null,
  ship_address_line1: "12 Nguyen Hue",
  ship_city: "Ho Chi Minh City",
  ship_postal_code: "",
  ship_country_code: "VN",
  total_minor_units: "325000"
};

const validLines: readonly RawOrderLine[] = [
  {
    line_no: 2,
    sku: "BOOK-B",
    quantity: 1,
    unit_price_minor: "25000"
  },
  {
    line_no: 1,
    sku: "BOOK-A",
    quantity: "2",
    unit_price_minor: "150000"
  }
];

describe("restoreOrder", () => {
  it("khôi phục Order hợp lệ và giữ ID/version/trạng thái", () => {
    const order = restoreOrder(validHead, validLines);
    expect(order.id).toBe("O-17");
    expect(order.version).toBe(4);
    expect(order.status).toBe("PLACED");
    expect(order.totalMinorUnits).toBe(325000);
    expect(order.lines.map(x => x.sku))
      .toEqual(["BOOK-A", "BOOK-B"]);
    expect(order.deliveryAddress.countryCode).toBe("VN");
    expect(order.domainEvents).toEqual([]);
  });

  it("từ chối mã trạng thái DB không nhận biết", () => {
    expect(() => restoreOrder(
      { ...validHead, state_code: "?" }, validLines
    )).toThrow(InvalidStoredOrderSnapshot);
  });

  it("không mặc định timestamp khi SHIPPED", () => {
    expect(() => restoreOrder(
      { ...validHead, state_code: "S" }, validLines
    )).toThrow(InvalidStoredOrderSnapshot);
  });

  it("không chấp nhận tổng DB khác tổng các dòng", () => {
    expect(() => restoreOrder(
      { ...validHead, total_minor_units: "999" }, validLines
    )).toThrow(InvalidStoredOrderSnapshot);
  });

  it("từ chối tập hợp dòng hàng không đầy đủ", () => {
    expect(() => restoreOrder(validHead, []))
      .toThrow(InvalidStoredOrderSnapshot);
  });

  it("từ chối vị trí dòng trùng nhau", () => {
    expect(() => restoreOrder(validHead, [
      validLines[0],
      { ...validLines[1], line_no: 2 }
    ])).toThrow(InvalidStoredOrderSnapshot);
  });

  it("không ép null địa chỉ thành chuỗi rỗng", () => {
    expect(() => restoreOrder(
      { ...validHead, ship_city: null }, validLines
    )).toThrow(InvalidStoredOrderSnapshot);
  });

  it("không làm tròn số nguyên lớn vượt safe range", () => {
    expect(() => restoreOrder(
      { ...validHead, total_minor_units: "9007199254740993" },
      validLines
    )).toThrow(InvalidStoredOrderSnapshot);
  });
});
```

Các fixture dùng dữ liệu minh họa; chúng không chứng minh rằng bản ghi thật có ngày giao hàng đúng nghiệp vụ. Để bảo đảm test không phụ thuộc múi giờ local, timestamp được biểu diễn theo **epoch milliseconds** và kiểm tra dưới dạng số nguyên.

### 15.2. Kiểm tra tạo mới có event, khôi phục thì không

```typescript
// tests/OrderFactories.test.ts
import { expect, it } from "vitest";
import { Order }
  from "../domain/orders/Order";

const draft = {
  id: "O-19",
  customerId: "C-9",
  currencyCode: "VND",
  nowEpochMs: 1796832000000,
  address: {
    line1: "12 Nguyen Hue",
    city: "Ho Chi Minh City",
    postalCode: "",
    countryCode: "VN"
  },
  lines: [
    { sku: "BOOK-A", quantity: 1, unitPriceMinor: 150000 }
  ]
};

it("chỉ tạo domain event khi thật sự đặt đơn", () => {
  const created = Order.place(draft);
  expect(created.domainEvents).toEqual([
    { kind: "ORDER_PLACED", orderId: "O-19" }
  ]);

  const restored = Order.rehydrate(created.toState());
  expect(restored.domainEvents).toEqual([]);
  expect(restored.id).toBe(created.id);
  expect(restored.version).toBe(0);
  expect(restored.totalMinorUnits).toBe(150000);
});
```

Test này ngăn refactor vô tình thay `Order.rehydrate` bằng `Order.place` và phát event lặp. Việc **publish** event thực tế thuộc tầng application/output port/outbox theo contract riêng, không phải tự động khi gọi getter trên entity.

### 15.3. Repository phân biệt không tìm thấy và dữ liệu hỏng

```typescript
// tests/SqlOrderRepository.test.ts
import { expect, it } from "vitest";
import { SqlOrderRepository }
  from "../adapters/sql/SqlOrderRepository";
import type {
  OrderRowsGateway,
  OrderRowsTransaction
} from "../adapters/sql/OrderRowsGateway";
import { OrderDataIntegrityFailure }
  from "../application/orders/OrderRepository";

function fakeGateway(
  head: unknown | null,
  lines: readonly unknown[]
): OrderRowsGateway {
  return {
    async withConsistentSnapshot<T>(
      action: (tx: OrderRowsTransaction) => Promise<T>
    ): Promise<T> {
      return action({
        async loadHead() {
          return head as Awaited<
            ReturnType<OrderRowsTransaction["loadHead"]>
          >;
        },
        async loadLines() {
          return lines as Awaited<
            ReturnType<OrderRowsTransaction["loadLines"]>
          >;
        }
      });
    }
  };
}

it("không tìm thấy: trả null", async () => {
  const repo = new SqlOrderRepository(fakeGateway(null, []));
  expect(await repo.getById("O-missing")).toBeNull();
});

it("có header nhưng mất lines: báo lỗi toàn vẹn", async () => {
  const repo = new SqlOrderRepository(fakeGateway({
    order_id: "O-17",
    customer_id: "C-9",
    version: 4,
    state_code: "P",
    currency_code: "VND",
    created_at_epoch_ms: 1796832000000,
    shipped_at_epoch_ms: null,
    ship_address_line1: "12 Nguyen Hue",
    ship_city: "Ho Chi Minh City",
    ship_postal_code: "",
    ship_country_code: "VN",
    total_minor_units: 325000
  }, []));

  await expect(repo.getById("O-17"))
    .rejects.toBeInstanceOf(OrderDataIntegrityFailure);
});
```

Fake gateway ở đây phục vụ test **đường phân loại lỗi**. Nó chưa đảm bảo đọc trong transaction nhất quán; contract `withConsistentSnapshot` phải được kiểm tra riêng với implementation thật.

## 16. Kiểm thử integration: những điều fake không chứng minh được

Một bộ test mapper có thể đạt 100% trong khi SQL adapter vẫn sai do query JOIN trùng dòng, transaction isolation không đủ, dữ liệu bị thay giữa hai SELECT hoặc version không tăng khi ghi.

Các nhóm integration test cần cân nhắc:

| Tình huống | Cách gây ra | Quan sát cần chứng minh |
| --- | --- | --- |
| **Round-trip** | Tạo order hợp lệ, lưu, tải lại | ID/status/address/lines/total/version không đổi nghĩa |
| **Dữ liệu không hợp lệ** | Seed order `S` nhưng `shipped_at=NULL` | Adapter trả `OrderDataIntegrityFailure`, không trả entity |
| **Dòng bị thiếu** | Seed header không có lines | Repository không trả order giả hợp lệ |
| **Vị trí dòng trùng/gãy** | Seed các line_no sai | Mapper/repository từ chối rõ |
| **Dữ liệu decimal/BigInt** | Seed tiền rất lớn hoặc sai đơn vị | Không mất precision hoặc từ chối theo contract |
| **Snapshot đọc nhất quán** | Luồng B cập nhật header + lines trong transaction khi A đọc | A nhận snapshot cũ **hoặc** mới, không trộn |
| **Lost update** | Hai writer dùng cùng expectedVersion | Không ghi đè âm thầm; xung đột rõ |
| **Đổi driver/ORM** | Chạy cùng fixture với adapter mới | Enum/null/timestamp/BigInt mapping tương đương |
| **Legacy migration** | Load dữ liệu từ schema cũ | Chỉ các mapping đã xác nhận được chấp nhận |
| **Fault injection** | Mất kết nối giữa thao tác ghi và nhận kết quả | Không nói “rollback chắc chắn” khi chưa có bằng chứng |
| **Authorization/tenant** | Đọc ID thuộc tenant khác | Không lộ data ngoài phạm vi cho phép |

**Điểm quan trọng:** một test dùng fake trong cùng process không thể chứng minh isolation của database dưới concurrency. Cần test hạ tầng thực, transaction thực và khi cần, nhiều connection/worker độc lập.

### Kiểm thử snapshot đọc trong hai transaction

Phác thảo:

```text
Transaction A:
  BEGIN ở isolation phù hợp.
  SELECT orders O-17 (version=4).
  [tạm dừng để mô phỏng interleaving]

Transaction B:
  BEGIN.
  UPDATE orders O-17 (version=5, total_minor_units mới).
  UPDATE order_lines O-17 theo total mới.
  COMMIT.

Transaction A:
  SELECT order_lines O-17.
  Kiểm tra header/lines đều thuộc một snapshot nhất quán.
  COMMIT.
```

Nếu adapter hứa `withConsistentSnapshot` nhưng đọc ở mức `READ COMMITTED` với hai statement và không có cơ chế bổ sung, test có thể phát hiện sự không nhất quán. Phải hiểu isolation semantics của hệ DB được dùng, không suy đoán chỉ từ tên API ORM.

## 17. Khác biệt ORM entity và domain entity

Một số framework như JPA/Hibernate, Entity Framework hoặc TypeORM hỗ trợ tạo object từ row bằng reflection, proxy, constructor đặc biệt hoặc cơ chế hydration riêng. **Khả năng tạo object thành công không chứng minh domain invariant được bảo vệ**.

### Hai chiến lược thường gặp

**A. Tách persistence model và domain model (thường rõ ranh giới nhất):**

```text
OrderJpaEntity / OrderRecord / ORM Model
                |
                v
        OrderSnapshotMapper
                |
                v
         Order.rehydrate()
                |
                v
          Domain Order
```

Ưu điểm: domain không có annotation ORM, dễ test độc lập; schema có thể đổi. Chi phí: cần mapper và quy tắc đồng bộ identity/version.

**B. Dùng một object làm cả persistence và domain:**

Có thể giảm mapping ở ứng dụng nhỏ, nhưng dễ làm domain phụ thuộc annotation, lazy loading, constructor của ORM và đặc thù transaction. Nếu chọn cách này, phải chứng minh mọi đường load đều thực thi validate và không cho tồn tại object nửa khởi tạo; **không chỉ dựa vào việc code compile**.

### Những bẫy cần biết

- ORM có thể tạo entity **không gọi constructor public**, nên validation trong constructor chưa chắc được chạy.
- Lazy proxy có thể làm domain method đọc collection chưa tải hoặc sau khi session đóng.
- ORM dirty checking có thể ghi thay đổi “vô tình” khi mapper chỉnh thuộc tính.
- ORM cascade có thể insert/delete children ngoài ranh giới mong muốn.
- Getter gọi trong serialization có thể kích hoạt query, tạo N+1 hoặc lỗi transaction.
- Annotation/relationship metadata rò lên entity có thể vi phạm Dependency Rule.
- Lifecycle hook `AfterLoad` có thể hỗ trợ kiểm tra, nhưng không thay thế được **hợp đồng nhất quán khi đọc nhiều bảng**, và không nên khiến read phát event nghiệp vụ.

Nếu ORM object được giữ ở vòng ngoài, mapper có thể dựng domain object rõ ràng bằng factory có invariant, rồi dùng persistence adapter để save trạng thái theo port.

## 18. Xử lý lỗi, quan sát và an toàn khi dữ liệu sai

Một hệ thống production cần phân biệt ít nhất:

| Nguồn | Ví dụ | Cách biểu diễn ở application |
| --- | --- | --- |
| **Không tìm thấy** | Không có row cho order ID | `null`, `ORDER_NOT_FOUND` |
| **Dữ liệu không hợp lệ** | Enum lạ, thiếu lines, tổng sai | `OrderDataIntegrityFailure` |
| **Storage unavailable** | DB timeout trước khi đọc được | Lỗi vận hành trung lập, có retry policy |
| **Bug bất ngờ** | Lỗi lập trình mapper không được phân loại | Exception chung và error boundary |
| **Không rõ kết quả ghi** | Mất ACK sau COMMIT | Outcome unknown riêng, không trộn với lỗi đọc |
| **Không được phép xem** | Actor/tenant không có quyền | Chính sách authorization có kiểm tra, tránh rò thông tin |

### Observability khi khôi phục lỗi

Adapter nên ghi lại thông tin **tối thiểu và an toàn**:

- Tên adapter, nơi đọc dữ liệu, code lỗi ổn định như `ORDER_TOTAL_MISMATCH` hoặc `UNKNOWN_STATUS`.
- Correlation ID/trace, schema version nếu có, lượng record lỗi và diễn tiến migration.
- Một định danh order được xử lý theo chính sách bảo mật (có thể hash/pseudonymize nếu cần).
- Không ghi địa chỉ khách hàng, token, mật khẩu hoặc toàn bộ row raw vào log công khai.
- Không sửa dữ liệu DB ngay trong GET hoặc khi mapper throw chỉ vì muốn “tự lành”.

Một record lỗi có thể yêu cầu **quarantine/repair** với audit và quyền quản trị; đó là một workflow riêng, không phải side effect ngầm của `getById`.

### Lộ lỗi ra HTTP

HTTP controller có thể trả 500 với mã lỗi tổng quát cho khách hàng khi có lỗi toàn vẹn, trong khi telemetry nội bộ ghi `OrderDataIntegrityFailure`. Không biến thành 404 vì “UI không biết hiển thị thế nào”; như vậy che nguyên nhân kỹ thuật, làm số liệu lỗi và đối soát bị sai.

Với dữ liệu nhạy cảm, việc trả 404 thay cho 403 có thể là quyết định bảo mật riêng, **khác hoàn toàn** với việc biến dữ liệu hỏng thành “không tìm thấy”.

## 19. Quy trình tái cấu trúc mapper từ entity gắn bảng

Giả sử hệ thống đang dùng:

```typescript
// Cách tổ chức khiến domain bám ORM
class OrderService {
  async getOrder(id: string) {
    return orm.orders.findUnique({
      where: { order_id: id },
      include: { lines: true }
    });
  }
}
```

Một lộ trình từng bước:

1. **Liệt kê các use case thực sự cần aggregate Order**, phân biệt các màn hình chỉ cần read projection.
2. **Xác định bất biến hiện hành** với chuyên gia nghiệp vụ: identity, trạng thái, thời điểm, tổng, lines, địa chỉ, version.
3. **Viết domain value object/entity** không mang ORM type; xây `Order.rehydrate` kiểm tra toàn bộ state.
4. **Tạo output port `OrderRepository`** ở phía trong theo nhu cầu của use case, mô tả rõ `null` vs dữ liệu không hợp lệ.
5. **Đưa ORM model vào infrastructure**; tách `RawOrderHead`, `RawOrderLine` và `OrderSnapshotMapper`.
6. **Đảm bảo đọc đủ aggregate trong snapshot nhất quán**, không trộn lazy proxy/transaction ở domain.
7. **Viết unit test mapper và entity factory** với record hợp lệ, null, unknown enum, overflow, thiếu lines, total mismatch, event không bị phát lại.
8. **Viết integration/contract test với DB thực** để kiểm tra row mapping, isolation, lazy loading, concurrency và schema migration.
9. **Ghép adapter tại composition root**; use case không import ORM.
10. **Chuyển từng caller** khỏi trả raw ORM model, giữ khả năng quan sát và rollback deployment.
11. **Sửa dữ liệu lịch sử bằng migration có audit** khi gặp bất tương thích, không chèn default ngầm.
12. **Chặn đường ghi không được kiểm soát** hoặc thêm DB constraint phù hợp để dữ liệu không tiếp tục bị phá.

Không cần đổi database trước khi làm sạch boundary. Một SQL adapter mới vẫn có thể sử dụng schema cũ, trong khi use case/domain bắt đầu có mô hình và hợp đồng độc lập.

## 20. Các anti-pattern nên nhận diện sớm

| Anti-pattern | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `Object.assign(new Order(), row)` | Bỏ qua constructor/invariant, rò cột DB | Mapper → state → factory `rehydrate` |
| Dùng factory tạo mới để đọc order cũ | Reset ID/version, phát event lặp | Tách `place` và `rehydrate` |
| `status = known[raw] ?? "PLACED"` | Biến trạng thái lạ thành trạng thái nghiệp vụ sai | Từ chối enum lạ, migration/versioned mapper |
| `total = row.total ?? 0` | Che dữ liệu bị mất, có thể sai tiền | Dữ liệu thiếu → failure, tính/đối chiếu có luật |
| Coi mọi exception khi đọc là `NOT_FOUND` | Che DB outage, corruption và bug | Error taxonomy theo nghĩa thực |
| Tạo domain `Order` thiếu lines để tối ưu query | Đối tượng nửa hợp lệ được dùng cho lệnh ghi | Read projection riêng |
| Tải header và lines từ snapshot khác | Aggregate không nhất quán | Transaction snapshot/đọc nhất quán |
| Trả nguyên `PrismaOrder` từ repository port | Domain/application bị khóa ORM/schema | Mapper và output port trung lập |
| Dùng float cho tiền rồi làm tròn | Lệch tổng, mất precision | Minor units/decimal với scale rõ |
| Biến `null` timestamp thành `Date.now()` | Tạo lịch sử nghiệp vụ giả | Giữ null, validate hoặc migration có chủ đích |
| Không kiểm tra duplicate hoặc thứ tự lines | Nhân đôi tổng/quan hệ sai | Kiểm tra vị trí, key và số lượng |
| Bỏ qua kiểm tra version khi rehydrate | Ghi đè thay đổi đồng thời | Giữ version và conditional write |
| ORM hook phát event mỗi lần load | Duplicate notification/outbox | Không phát event mới khi rehydrate |
| Mapper tự sửa row trong GET | Side effect khó truy vết | Workflow repair riêng có audit |
| Chỉ test fixture đẹp | Dữ liệu legacy/sai state vỡ ở production | Negative tests, migration fixtures, DB integration |
| Domain import mapper/DTO DB | Vi phạm Dependency Rule | Adapter ngoài phụ thuộc domain, không ngược lại |

## 21. Checklist trước khi đánh dấu một mapper/repository hoàn thành

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Entity được dựng qua đường nào? | Factory `rehydrate` kiểm tra invariant, không bypass constructor |
| Có phân biệt tạo mới và khôi phục? | Rehydrate không phát domain event hoặc tác dụng phụ |
| Snapshot có đủ identity/status/version? | Không reset ID/version hoặc gán mặc định |
| Các kiểu DB có được giải mã an toàn? | Enum, null, BigInt/decimal, timestamp kiểm tra rõ |
| Domain value object có được tạo hợp lệ? | Địa chỉ, tiền, ngày không còn trạng thái nửa hợp lệ |
| Tập child entities có đầy đủ? | Không tạo aggregate thiếu phần bắt buộc |
| Có kiểm tra quan hệ giữa các field? | Total khớp lines, SHIPPED có timestamp |
| Có bảo đảm snapshot đọc nhất quán? | Header + child rows cùng trạng thái theo contract |
| `NOT_FOUND` khác dữ liệu hỏng? | Kết quả/lỗi tách biệt, logging phù hợp |
| Có read projection cho query đơn giản? | Không cần hydrate aggregate chỉ để in danh sách |
| Domain/application có import DB/ORM không? | Không, mọi mapping ở adapter |
| Các luồng ghi có bảo vệ version? | CAS/transaction, không overwrite âm thầm |
| Dữ liệu cũ cần xử lý ra sao? | Migration/versioned mapping được quyết định và kiểm thử |
| Test có cả tình huống sai? | Null, enum lạ, dòng thiếu, overflow, event lặp |
| Có integration test không? | Read consistency, mapping driver, concurrency được chứng minh |
| Có quản lý lỗi và dữ liệu nhạy cảm? | Không log raw PII, không sửa ngầm dữ liệu trong GET |

## 22. Bài tập thực hành

**Bài tập A — Phân biệt hai factory.** Một entity `Payment` có `Payment.create()` tự cấp mã mới và phát `PaymentCreated`. Repository đang gọi `create()` khi đọc hàng đã có. Hãy giải thích các sai lệch identity, event và transaction; thiết kế `Payment.rehydrate` không có tác dụng phụ, nhưng vẫn kiểm tra trạng thái.

**Bài tập B — Phát hiện dữ liệu mâu thuẫn.** Order ở `state_code='S'` nhưng `shipped_at_epoch_ms=NULL`; tổng lưu 350.000 trong khi hai dòng hàng cộng 325.000. Hãy phân loại lỗi mapper/miền, quyết định có nên trả null, đặt mặc định hay thực hiện migration.

**Bài tập C — Decimal và currency.** Database trả `total_amount = '123.45'` cùng `currency_code='JPY'`. Vì sao không thể tự nhân 100 rồi ghi minor units? Hãy đề xuất type converter và test round-trip theo currency.

**Bài tập D — Đọc snapshot.** Luồng A đọc header order version 7 rồi luồng B cập nhật toàn bộ dòng hàng và header thành version 8; A tiếp tục đọc lines. Vẽ sequence diagram chứng minh nguy cơ, so sánh transaction snapshot và một query đọc graph nhất quán.

**Bài tập E — Dữ liệu legacy.** Trước đây status `W` được dùng cho “đang đóng gói”, nhưng schema mới chỉ có `P/K/S/X`. Hãy đề xuất versioned mapper hoặc migration, giải thích vì sao không map mọi mã lạ thành `PLACED`.

**Bài tập F — ORM lazy load.** Repository trả một ORM Order object có `lines` lazy proxy, rồi use case gọi `order.total()` sau khi connection đóng. Hãy thiết kế ranh giới mapping tránh lỗi lazy loading và N+1.

**Bài tập G — Event replay.** Viết test bảo đảm load một order 100 lần không làm phát `ORDER_PLACED` 100 lần. Nếu dùng event sourcing, cần phân biệt cách apply historical events với quyết định phát events mới ra sao?

**Bài tập H — Read model.** Màn hình lịch sử cần mã, trạng thái và tổng tiền cho 50 đơn; có nhất thiết hydrate 50 aggregate không? Thiết kế `OrderSummaryReader.listForCustomer(...)` với mức nhất quán và pagination rõ.

**Bài tập I — Error taxonomy.** Một repository bắt mọi exception rồi trả `null`. Hãy thay bằng ba tình huống: không thấy row, row tồn tại nhưng hỏng, database unavailable. Chỉ rõ HTTP adapter nên hiển thị gì và telemetry cần ghi gì.

**Bài tập J — Migration an toàn.** Có 20.000 đơn từ schema cũ thiếu mã quốc gia. Lập kế hoạch thống kê, xác nhận quy tắc miền, backfill có audit, bổ sung constraint và test dữ liệu lịch sử mà không bịa địa chỉ.

### Câu hỏi tự kiểm tra

1. Khôi phục entity khác tạo entity mới ở điểm nào?
2. Tại sao object do ORM tạo thành công vẫn có thể bất hợp lệ trong domain?
3. Vì sao `Order.rehydrate` không nên gọi `Order.place` theo cách phát event?
4. Ranh giới giữa `RawOrderHead` và `OrderState` nằm ở đâu?
5. Mã trạng thái không nhận biết nên bị xử lý như thế nào?
6. Khi header có nhưng lines bị mất, đó có phải `ORDER_NOT_FOUND` không?
7. Vì sao mapper không được lấy thời điểm hiện tại để thay `shipped_at=NULL`?
8. Vì sao đọc aggregate từ hai truy vấn `READ COMMITTED` có thể không nhất quán?
9. Khi nào dùng read projection thay vì một domain entity được rehydrate đầy đủ?
10. Vì sao version phải được giữ nguyên khi khôi phục?
11. Test dùng fake có chứng minh được transaction snapshot của database không?
12. Khi thay ORM hoặc database, những bảo đảm nào của repository phải được giữ?
13. Nếu rule mới mâu thuẫn dữ liệu lịch sử từng hợp lệ, nên giải quyết ở nơi nào?
14. Vì sao `OrderDataIntegrityFailure` khác một lỗi do người dùng nhập sai?

## 23. Kết luận

**Khôi phục entity từ dữ liệu lưu trữ là một thao tác bảo vệ biên miền**, không chỉ là copy các cột thành field. Mapper chịu trách nhiệm chuyển kiểu, enum, null, tiền, thời gian và quan hệ từ ngôn ngữ persistence sang **snapshot miền**; factory `rehydrate` bảo đảm entity thỏa invariant trước khi use case dùng nó. Đọc dữ liệu **không phải** một hành vi tạo mới, nên không được cấp identity mới, reset version hay phát domain event như vừa thực hiện giao dịch nghiệp vụ.

Khi repository chỉ trả entity đã hợp lệ, phân biệt `NOT_FOUND` với dữ liệu hỏng, đọc aggregate theo snapshot nhất quán và giữ hướng import theo **Dependency Rule**, application không phải biết ORM/schema hoặc tự phòng thủ trước hàng loạt trạng thái nửa hợp lệ. Kết hợp kiểm thử domain, mapper, adapter thực và migration dữ liệu lịch sử sẽ giúp thay database/framework và tái cấu trúc hệ thống **mà không âm thầm phá vỡ tính đúng đắn nghiệp vụ**.
