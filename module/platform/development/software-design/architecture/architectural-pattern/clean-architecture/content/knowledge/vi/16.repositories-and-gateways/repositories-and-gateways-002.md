# Định nghĩa hợp đồng theo nhu cầu use case hoặc domain thay vì theo bảng dữ liệu

Trong Clean Architecture, **Repository** và **Gateway** thường là các **output port** mà phía chính sách ứng dụng hoặc miền cần để tương tác với dữ liệu, dịch vụ ngoài và cơ chế kỹ thuật. Điểm cốt lõi không phải đặt tên interface là `IRepository` hoặc cho nó đủ bốn hàm CRUD. Điểm cốt lõi là: **use case hoặc domain cần khả năng gì để đạt mục tiêu nghiệp vụ, và khả năng đó phải có những bảo đảm nào?**

Giả sử khách hàng muốn **đổi địa chỉ giao hàng trước khi đơn được đóng gói**. Một thiết kế xuất phát từ bảng `orders` có thể tạo `OrderTableRepository.update({ id, address_line1, status, ... })` rồi để controller tự sửa cột. Hệ thống trông gọn khi mới viết, nhưng quy tắc “chỉ được sửa trước khi đóng gói”, “khách chỉ sửa đơn của mình” và “không ghi đè thay đổi đồng thời” dễ bị phân tán giữa HTTP controller, câu SQL và service.

Thiết kế xuất phát từ **use case `ChangeDeliveryAddress`** sẽ hỏi khác đi: cần tải đối tượng đơn hàng ở trạng thái hợp lệ, thực thi **hành vi đổi địa chỉ** trên domain model và lưu thay đổi **có kiểm soát phiên bản**. Hợp đồng repository có thể là `getById(orderId)` và `saveAddressIfVersionMatches(order, expectedVersion)`, không cần phơi ra toàn bộ cách lưu các bảng. Với nhu cầu truy vấn danh sách đơn trên màn hình, một **read/query port** riêng có thể trả projection nhẹ hơn, không bắt buộc dựng đầy đủ aggregate. Với dịch vụ tính phí vận chuyển, một **gateway** có thể đưa ra `quoteDelivery(...)` mà không tiết lộ SDK của hãng vận chuyển.

Bài thuộc chương **Repository và Gateway** của module Clean Architecture, hướng dẫn suy ra hợp đồng từ **mục tiêu tác nhân, quy tắc miền, điều kiện nhất quán và các trường hợp lỗi**. Người học sẽ áp dụng **Dependency Rule** để tách entity, use case, output port, persistence adapter, external-service gateway và composition root; từ đó tái cấu trúc một hệ thống phụ thuộc database thành hệ thống dễ thay đổi và kiểm thử hơn.

## 1. Sai lầm phổ biến: thiết kế repository bằng cách nhìn vào bảng

Một cách làm thường thấy là nhìn schema trước:

```text
orders
  id
  customer_id
  status
  address_line1
  city
  postal_code
  country_code
  version

order_items
  order_id
  product_id
  quantity
  price_cents

customers
  id
  display_name
```

Sau đó tạo một interface chung:

```typescript
// Ví dụ mang tính phản diện: để lộ ngôn ngữ lưu trữ
interface TableRepository<T> {
  findAll(where: Record<string, unknown>): Promise<T[]>;
  findById(id: string): Promise<T | null>;
  insert(row: T): Promise<void>;
  update(id: string, fields: Partial<T>): Promise<void>;
  delete(id: string): Promise<void>;
}
```

Với `OrderRow`, controller có thể gọi:

```typescript
await orderTable.update(orderId, {
  address_line1: req.body.address,
  status: "PACKING"
});
```

Đoạn mã vừa cho phép người gọi **đổi địa chỉ** vừa có khả năng **đổi trạng thái đóng gói**, hoàn toàn không mô tả lý do nghiệp vụ. Nó còn trao cho phía trong quyền cập nhật bất kỳ cột nào của bảng mà không đi qua hành vi và invariant của entity.

Vấn đề không nằm ở CRUD tự thân: nhiều ứng dụng nội bộ đơn giản có CRUD hợp lệ. Vấn đề xuất hiện khi **interface mà chính sách phụ thuộc vào chỉ phản ánh schema thay vì kết quả use case cần**.

| Thiết kế từ bảng | Rủi ro | Định hướng theo use case/domain |
| --- | --- | --- |
| `update(table, id, fields)` | Caller có thể sửa trạng thái sai luật | `order.changeDeliveryAddress()` rồi lưu có kiểm soát |
| `findAll({ where: ... })` | Rò query language, khó đổi DB, khó kiểm soát truy cập | `listForCustomer(customerId, page)` |
| `save(OrderOrmEntity)` | Domain phụ thuộc ORM, lazy loading, annotation | Port nhận domain aggregate hoặc lệnh có nghĩa |
| `deleteById()` | Không phân biệt xóa vật lý, hủy hay lưu trữ | `CancelOrder` hoặc `ArchiveOrder` theo chính sách |
| `getOrdersJoinCustomers()` | Query SQL quyết định hình dạng contract | `OrderOverviewReader.listForCustomer()` |
| `getConnection()/transaction` | Use case điều khiển cơ chế DB | Port mô tả **ranh giới nhất quán** cần thiết |
| `PrismaWhereInput` làm tham số | ORM schema trở thành API ứng dụng | Filter/sort/pagination do application định nghĩa |

**Không phải cứ có `findById` hoặc `save` là “sai Clean Architecture”.** Nếu domain cần tải và lưu một aggregate, `getById(orderId)` và `save(order)` có thể là những tên hoàn toàn hợp lý. Điều cần xem xét là **đối tượng, ngữ nghĩa và hậu điều kiện** của chúng có đến từ nhu cầu phía trong hay không.

## 2. Bắt đầu từ mục tiêu tác nhân, không từ số bảng

Một phương pháp thực hành là đi từ phát biểu nghiệp vụ:

> “Khách hàng muốn đổi địa chỉ nhận hàng của đơn chưa bước vào đóng gói; hệ thống phải xác nhận họ sở hữu đơn, địa chỉ có định dạng hợp lệ và việc đổi không ghi đè lên trạng thái đơn mới hơn.”

Từ đó suy ra:

| Câu hỏi | Câu trả lời của ví dụ |
| --- | --- |
| Tác nhân | Khách hàng đã xác thực |
| Mục tiêu | Đổi địa chỉ nhận hàng |
| Use case | `ChangeDeliveryAddress` |
| Domain object | `Order` và value object `DeliveryAddress` |
| Điều kiện | Đơn thuộc khách và còn ở `PLACED` |
| Hậu điều kiện | Địa chỉ mới được lưu, phiên bản đơn tăng |
| Rủi ro đồng thời | Kho bắt đầu đóng gói cùng lúc khách đổi địa chỉ |
| Khả năng cần từ storage | Tải đơn + phiên bản; lưu địa chỉ **chỉ khi** phiên bản và trạng thái còn phù hợp |
| Kết quả có ý nghĩa | Đã đổi, không đổi vì cùng địa chỉ, không tìm thấy/quyền bị che, không thể đổi, xung đột phiên bản |
| Lỗi vận hành cần phân biệt | Không commit chắc chắn, kết quả commit chưa xác minh |

Nếu nhóm chỉ hỏi “bảng orders có cột nào?”, họ sẽ không tự phát hiện đủ các thông tin trên.

### Trình tự suy ra output port

1. **Viết tên use case theo mục tiêu:** `ChangeDeliveryAddress`.
2. **Viết kịch bản thành công và thất bại:** trước đóng gói, sau đóng gói, không sở hữu, thay đổi đồng thời.
3. **Xác định hành vi miền:** `Order.changeDeliveryAddress(newAddress)`.
4. **Liệt kê thông tin cần đọc:** đơn, trạng thái, khách sở hữu, địa chỉ hiện tại, phiên bản.
5. **Liệt kê tác dụng phụ cần ghi:** địa chỉ mới và phiên bản, trong một update có điều kiện.
6. **Định nghĩa hợp đồng port:** dữ liệu, lỗi, mức nhất quán, ý nghĩa của “save thành công”.
7. **Chọn adapter sau cùng:** SQL, document store hoặc API ngoài phải chứng minh mình đáp ứng port.

Đây là **thiết kế từ trong ra ngoài**: chính sách xác định nhu cầu; cơ sở dữ liệu là một cách cung cấp nhu cầu đó.

## 3. Repository, gateway và query port: khác nhau ở ý nghĩa

Ba tên này thường bị dùng lẫn; điều quan trọng là trách nhiệm chứ không phải hậu tố class.

| Khái niệm | Nhu cầu điển hình | Ví dụ | Kết quả mong đợi |
| --- | --- | --- | --- |
| **Repository của aggregate** | Tải/lưu entity hoặc aggregate để thực hiện hành vi miền | `OrderRepository.getById()`, `saveAddressIfVersionMatches()` | Domain state và bảo đảm nhất quán |
| **Read/query port** | Phục vụ mục tiêu xem/tra cứu mà không cần dựng aggregate đầy đủ | `OrderOverviewReader.listForCustomer()` | Projection/read model có pagination |
| **External gateway** | Giao tiếp dịch vụ có khả năng ngoài quy trình nghiệp vụ nội bộ | `DeliveryQuoteGateway.quote()` | Giá/khả năng được dịch sang hợp đồng ứng dụng |
| **Notification gateway** | Gửi thông báo theo hợp đồng rõ | `DeliveryNotificationPort.enqueueAddressChanged()` | Biết đã enqueue, gửi hay deliver ở mức nào |
| **Clock/ID generator port** | Cung cấp cơ chế không xác định trước | `Clock.now()`, `IdGenerator.next()` | Kiểu dữ liệu trung lập công nghệ |

Một repository thường tạo cảm giác “bộ sưu tập aggregate” theo ngôn ngữ miền; gateway có phạm vi rộng hơn và có thể gọi HTTP, queue, tệp hoặc phần mềm bên ngoài. **Không nhất thiết một repository cho mỗi bảng**, và cũng **không bắt buộc một interface riêng cho mỗi use case**. Phạm vi hợp lý được quyết định bởi **hợp đồng hành vi có ý nghĩa và khả năng dùng chung thực sự**.

### 3.1. Aggregate boundary không trùng database table boundary

Một `Order` trong domain có thể chứa danh sách `OrderLine` và một `DeliveryAddress`. Khi lưu, adapter có thể dùng một bảng `orders`, nhiều bảng, tài liệu JSON hoặc event store. Port cho phép use case làm việc với **đơn hàng theo nghĩa miền**, thay vì trả ba bảng để caller tự ghép và quyết định trạng thái.

Ngược lại, một màn hình “100 đơn gần nhất” không nhất thiết cần xây 100 aggregate với đầy đủ dòng hàng rồi mới lấy mã, tổng tiền và trạng thái. Dùng **projection port** thường ít dữ liệu và ít phụ thuộc cấu trúc aggregate hơn.

### 3.2. Gateway không nhất thiết là “repository gọi HTTP”

Giả sử nghiệp vụ cần ước tính phí vận chuyển. Một interface như:

```typescript
export interface DeliveryQuoteGateway {
  quote(input: {
    destination: DeliveryAddress;
    totalWeightGrams: number;
  }): Promise<
    | { kind: "QUOTED"; amountMinorUnits: bigint; currency: string }
    | { kind: "DESTINATION_NOT_SUPPORTED" }
    | { kind: "QUOTE_UNAVAILABLE" }
  >;
}
```

Hợp đồng này nói về **khả năng lấy báo giá**, không nói `POST /pricing/v2/estimate`, header token hay tên SDK đối tác. Adapter ngoài chịu trách nhiệm chuyển DTO và lỗi của hãng vận chuyển sang `QUOTED`/`DESTINATION_NOT_SUPPORTED`/`QUOTE_UNAVAILABLE`.

**Đừng tùy tiện đặt `QUOTE_UNAVAILABLE` đồng nghĩa giá bằng 0.** Một quyết định nghiệp vụ cần báo giá thì không thể coi lỗi mạng là được vận chuyển miễn phí. Chính sách dùng giá dự phòng, nếu có, phải được thiết kế rõ ở phía trong.

## 4. Dependency Rule quyết định ai sở hữu hợp đồng

```mermaid
flowchart LR
    HTTP["HTTP Controller"] --> Input["ChangeDeliveryAddress input boundary"]
    UC["ChangeDeliveryAddress use case"] --> Domain["Order / DeliveryAddress (domain)"]
    UC --> Port["OrderRepository output port"]
    UC --> Input
    SQL["SqlOrderRepository adapter"] --> Port
    SQL --> Domain
    SQL --> Driver["SQL driver / DB"]
    Root["Composition root"] --> HTTP
    Root --> UC
    Root --> SQL
```

Sơ đồ biểu diễn **phụ thuộc mã nguồn** giữa các khối (trừ các cạnh về phía driver chỉ chi tiết sử dụng ở vòng ngoài):

- **Input boundary** thuộc phía application, được controller sử dụng và use case hiện thực.
- **Output port** do phía trong định nghĩa theo nhu cầu. Use case import port; SQL adapter cũng import port để implement.
- Domain `Order` không import HTTP, ORM, SQL adapter hoặc `OrderRow`.
- **Composition root** biết adapter cụ thể để inject implementation qua port vào use case.

Ở runtime, use case **gọi phương thức** trên object SQL adapter được đưa vào constructor. Nhưng ở compile time, use case **chỉ biết interface**, không import module SQL. Đây là khác biệt giữa **hướng gọi lúc chạy** và **hướng phụ thuộc mã nguồn**.

Nếu domain service cần repository trực tiếp như một phụ thuộc miền, hợp đồng có thể được sở hữu ở domain layer phù hợp. Nếu interactor ứng dụng là bên duy nhất cần khả năng đọc/ghi, port đặt ở application layer là lựa chọn đơn giản. **Quy tắc không phải “mọi repository interface bắt buộc nằm trong một folder cố định”, mà là policy không được phụ thuộc implementation phía ngoài.**

### Ví dụ sai hướng phụ thuộc

```typescript
// application/ChangeDeliveryAddress.ts — ví dụ KHÔNG NÊN
import { PrismaClient } from "@prisma/client";

class ChangeDeliveryAddress {
  constructor(private readonly prisma: PrismaClient) {}

  async execute(orderId: string, newAddress: string) {
    await this.prisma.orders.update({
      where: { id: orderId },
      data: { address_line1: newAddress }
    });
  }
}
```

Class này không thể áp quy tắc “chỉ sửa trước đóng gói” bằng entity nếu chỉ đổi cột trực tiếp; logic kiểm tra và cơ chế ghi nằm lẫn trong use case. Đổi ORM hoặc schema buộc sửa application code. **Giải pháp là làm rõ hành vi và port**, không phải bọc `PrismaClient` vào một interface y hệt tên hàm của Prisma.

## 5. Đặc tả nghiệp vụ ví dụ: đổi địa chỉ giao hàng

Đặt các giả định **chỉ cho bài học này**:

**R1.** Khách hàng chỉ được đổi địa chỉ cho đơn của chính mình; nếu không sở hữu, API có thể trả kết quả giống “không tìm thấy” để không tiết lộ đơn của người khác.

**R2.** Chỉ đơn có trạng thái `PLACED` được đổi địa chỉ. Khi đơn chuyển sang `PACKING`, `SHIPPED` hoặc `CANCELLED` thì use case từ chối.

**R3.** Địa chỉ có `line1`, `city` và mã quốc gia hai ký tự; `postalCode` có thể rỗng tùy quy tắc địa phương. Ví dụ chỉ minh họa kiểm tra hình dạng dữ liệu, **không phải kiểm tra địa chỉ thực tế có giao hàng được hay không**.

**R4.** Nếu địa chỉ mới bằng địa chỉ hiện tại, use case trả `ADDRESS_UNCHANGED`, không thực hiện bản ghi mới. Điều này chỉ áp dụng khi phiên bản client cung cấp còn khớp.

**R5.** Khách hàng gửi **expectedVersion** lấy từ lần xem đơn trước. Nếu đã có thay đổi giữa lần xem và lần ghi, không được im lặng ghi đè; trả `VERSION_CONFLICT`.

**R6.** Khi thành công, địa chỉ được cập nhật và version tăng trong một thao tác ghi **nguyên tử**. Khi use case trả `ADDRESS_CHANGED`, commit đã được xác minh.

**R7.** Nếu bị mất phản hồi quanh thời điểm commit, hệ thống **có thể chưa biết** thay đổi đã được ghi hay chưa. Lỗi `OUTCOME_UNKNOWN` khác với một `VERSION_CONFLICT` chắc chắn không có ghi bởi lời gọi đang xét.

Quy tắc R1–R7 đủ để suy ra những gì repository phải cung cấp. **Chưa có bảng dữ liệu nào được coi là tiền đề của thiết kế.**

### 5.1. Outcome table từ góc nhìn use case

| Tình huống | Kết quả ứng dụng | Có ghi địa chỉ mới không? |
| --- | --- | --- |
| Không có đơn hoặc đơn không thuộc actor | `ORDER_NOT_FOUND` | Không |
| Client gửi version đã cũ | `VERSION_CONFLICT` | Không trong lời gọi này |
| Trạng thái không phải `PLACED` | `ADDRESS_CHANGE_NOT_ALLOWED` | Không |
| Địa chỉ mới bằng cũ và version khớp | `ADDRESS_UNCHANGED` | Không |
| Ghi thành công với version còn phù hợp | `ADDRESS_CHANGED` cùng version mới | Có, đã commit |
| Giao dịch rollback được xác nhận | `TEMPORARILY_UNAVAILABLE` | Không trong lời gọi này |
| Mất phản hồi sau khi yêu cầu ghi có thể đã commit | `OUTCOME_UNKNOWN` | Chưa thể kết luận |

**Một điểm tinh tế:** sau `OUTCOME_UNKNOWN`, việc đọc lại thấy địa chỉ mới **không luôn chứng minh** chính lời gọi đang xét đã commit nếu có các người dùng/luồng khác có thể thay đổi cùng dữ liệu. Khi cần chứng minh **kết quả của từng lệnh**, phải thiết kế request ID, idempotency và lịch sử kết quả phù hợp, không chỉ dựa vào so sánh địa chỉ.

## 6. Domain model: hành vi đổi địa chỉ không phải cập nhật cột

Ví dụ TypeScript dưới đây phân tách từng file qua comment. Tất cả mã là **mã học tập độc lập framework**, không phải ứng dụng production hoàn chỉnh.

### 6.1. Value object `DeliveryAddress`

```typescript
// domain/orders/DeliveryAddress.ts
export type DeliveryAddressInput = Readonly<{
  line1: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

export class InvalidDeliveryAddress extends Error {
  constructor() {
    super("INVALID_DELIVERY_ADDRESS");
    this.name = "InvalidDeliveryAddress";
  }
}

export class DeliveryAddress {
  private constructor(
    public readonly line1: string,
    public readonly city: string,
    public readonly postalCode: string,
    public readonly countryCode: string
  ) {}

  static create(input: DeliveryAddressInput): DeliveryAddress {
    if (typeof input?.line1 !== "string" ||
        typeof input?.city !== "string" ||
        typeof input?.postalCode !== "string" ||
        typeof input?.countryCode !== "string") {
      throw new InvalidDeliveryAddress();
    }

    const line1 = input.line1.trim();
    const city = input.city.trim();
    const postalCode = input.postalCode.trim();
    const countryCode = input.countryCode.trim().toUpperCase();

    if (!line1 || !city || !/^[A-Z]{2}$/.test(countryCode)) {
      throw new InvalidDeliveryAddress();
    }

    return new DeliveryAddress(
      line1, city, postalCode, countryCode
    );
  }

  equals(other: DeliveryAddress): boolean {
    return this.line1 === other.line1 &&
      this.city === other.city &&
      this.postalCode === other.postalCode &&
      this.countryCode === other.countryCode;
  }
}
```

Value object này không có setter; khi thay địa chỉ ta tạo một giá trị mới. Kiểm tra “mã quốc gia gồm hai chữ cái” chỉ là **kiểm tra cấu trúc**, chưa xác nhận mã có thật hoặc điểm đến có được hỗ trợ. Nếu cần kiểm tra vùng vận chuyển, use case có thể phối hợp domain policy với một output gateway chuyên trách.

### 6.2. Entity `Order` chứa quy tắc được phép đổi địa chỉ

```typescript
// domain/orders/Order.ts
import {
  DeliveryAddress,
  type DeliveryAddressInput
} from "./DeliveryAddress";

export type OrderStatus =
  | "PLACED"
  | "PACKING"
  | "SHIPPED"
  | "CANCELLED";

export type OrderState = Readonly<{
  id: string;
  customerId: string;
  status: OrderStatus;
  address: DeliveryAddressInput;
}>;

export type AddressChangeOutcome =
  | "CHANGED"
  | "UNCHANGED"
  | "NOT_ALLOWED";

export class Order {
  private constructor(
    public readonly id: string,
    public readonly customerId: string,
    private currentStatus: OrderStatus,
    private currentAddress: DeliveryAddress
  ) {}

  static rehydrate(state: OrderState): Order {
    if (!state.id?.trim() || !state.customerId?.trim()) {
      throw new Error("INVALID_ORDER_IDENTIFIERS");
    }
    if (!["PLACED", "PACKING", "SHIPPED", "CANCELLED"]
          .includes(state.status)) {
      throw new Error("INVALID_ORDER_STATUS");
    }
    return new Order(
      state.id,
      state.customerId,
      state.status,
      DeliveryAddress.create(state.address)
    );
  }

  get status(): OrderStatus {
    return this.currentStatus;
  }

  get deliveryAddress(): DeliveryAddress {
    return this.currentAddress;
  }

  changeDeliveryAddress(
    next: DeliveryAddress
  ): AddressChangeOutcome {
    if (this.currentStatus !== "PLACED") {
      return "NOT_ALLOWED";
    }
    if (this.currentAddress.equals(next)) {
      return "UNCHANGED";
    }
    this.currentAddress = next;
    return "CHANGED";
  }

  toState(): OrderState {
    return {
      id: this.id,
      customerId: this.customerId,
      status: this.currentStatus,
      address: {
        line1: this.currentAddress.line1,
        city: this.currentAddress.city,
        postalCode: this.currentAddress.postalCode,
        countryCode: this.currentAddress.countryCode
      }
    };
  }
}
```

`changeDeliveryAddress()` kiểm tra **bất biến của trạng thái đơn** và không hề biết tên cột `address_line1`, ORM hay HTTP. `toState()` ở đây là **biểu diễn domain thuần** phục vụ reconstitution/test; nó không mang `@Column` hoặc `OrderRow`. Adapter có thể dùng accessor/toState để ánh xạ, nhưng domain không import mapper.

Kiểm tra **khách sở hữu đơn** có thể nằm ở use case/authorization policy vì nó liên quan **tác nhân đang gọi**. Entity bảo vệ hành vi trong chính trạng thái của nó. Nếu miền yêu cầu ownership là một invariant trực tiếp, có thể chuyển/đưa thêm quy tắc đó vào domain policy; quan trọng là **không đặt luật ở controller hoặc SQL query một cách vô tình**.

## 7. Output port: phát biểu nhu cầu từ use case

### 7.1. Interface repository có domain semantics

```typescript
// application/orders/OrderRepository.ts
import type { Order } from "../../domain/orders/Order";

export type LoadedOrder = Readonly<{
  order: Order;
  version: number;
}>;

export type SaveAddressOutcome =
  | { kind: "SAVED"; newVersion: number }
  | { kind: "VERSION_CONFLICT" }
  | { kind: "ORDER_NOT_FOUND" };

export type OrderWriteFailureCode =
  | "NOT_COMMITTED"
  | "OUTCOME_UNKNOWN";

export class OrderWriteFailure extends Error {
  constructor(public readonly code: OrderWriteFailureCode) {
    super(code);
    this.name = "OrderWriteFailure";
  }
}

export interface OrderRepository {
  // Tải aggregate và phiên bản nhằm phục vụ thay đổi có kiểm soát.
  getById(orderId: string): Promise<LoadedOrder | null>;

  // SAVED: địa chỉ mới đã commit, version tăng đúng 1.
  // VERSION_CONFLICT: không ghi bởi lệnh này; version hoặc
  // trạng thái tại thời điểm ghi không còn khớp điều kiện.
  // ORDER_NOT_FOUND: không có đơn tương ứng tại kiểm tra của adapter.
  saveAddressIfVersionMatches(input: {
    order: Order;
    expectedVersion: number;
  }): Promise<SaveAddressOutcome>;
}
```

Điều đáng chú ý:

- `getById` **không bị cấm**: use case cần aggregate theo ID và version để thực hiện hành vi.
- `saveAddressIfVersionMatches` mô tả **bảo đảm khi ghi**, không mô tả `UPDATE orders SET...` như thế nào.
- `LoadedOrder.version` mang metadata kiểm soát đồng thời ở application boundary. Một chiến lược khác có thể để version trong aggregate, miễn là ngữ nghĩa rõ.
- `SAVED` hứa **đã commit**; `VERSION_CONFLICT` hứa **không ghi của lời gọi đó**; `OUTCOME_UNKNOWN` không cho phép kết luận.
- Interface chỉ dùng domain entity và kiểu ứng dụng. Không có `OrderOrmEntity`, `SQLException`, `Prisma.OrderWhereInput` hay `EntityManager`.

Đây là port được thiết kế theo **một nhu cầu có thực**. Nếu nhiều use case dùng tải aggregate, `getById` là khả năng dùng chung; nếu nghiệp vụ thêm `CancelOrder`, cần xem có thể tái sử dụng `OrderRepository` với thao tác lưu phù hợp hay nên bổ sung port theo yêu cầu mới, **không tạo một method chỉ vì schema có thêm cột**.

### 7.2. Hợp đồng hành vi phải được ghi bằng lời

| Hoạt động | Tiền điều kiện / đầu vào | Hậu điều kiện / lỗi |
| --- | --- | --- |
| `getById` | Order ID hợp lệ theo phạm vi ứng dụng | Trả một `Order` rehydrate hợp lệ và version, hoặc `null` nếu không thấy |
| `saveAddressIfVersionMatches` | Order đã qua domain behavior, version hợp lệ | `SAVED` chỉ khi update nguyên tử được commit; version tăng |
| Ghi khi version đổi | Có actor/luồng khác đã sửa đơn | `VERSION_CONFLICT`, không ghi đè |
| Ghi khi đã vào PACKING | Trạng thái hiện tại không còn hợp lệ | `VERSION_CONFLICT` hoặc outcome từ chối nhất quán đã định nghĩa; không ghi |
| Ghi không thấy row | Order không tồn tại ở thời điểm kiểm tra | `ORDER_NOT_FOUND`, không ghi |
| Mất kết nối sau gửi lệnh | Chưa chứng minh rollback/commit | `OrderWriteFailure("OUTCOME_UNKNOWN")` |
| Rollback được xác nhận | Chắc chắn không commit lời gọi | `OrderWriteFailure("NOT_COMMITTED")` |

Bảng này **không bắt buộc SQL adapter phải dùng optimistic locking** theo một cú pháp cụ thể. Nó yêu cầu adapter chứng minh được kết quả. Một document DB có compare-and-swap cũng có thể đáp ứng, miễn đủ điều kiện.

**Không gộp `VERSION_CONFLICT` và `OUTCOME_UNKNOWN`.** Trong trường hợp đầu, việc ghi bị từ chối chắc chắn; trường hợp sau, thao tác có thể đã thành công. Client có hành động khôi phục khác nhau.

## 8. Use case: ghép hành vi entity với hợp đồng repository

```typescript
// application/orders/ChangeDeliveryAddress.ts
import {
  DeliveryAddress,
  InvalidDeliveryAddress,
  type DeliveryAddressInput
} from "../../domain/orders/DeliveryAddress";
import {
  type OrderRepository,
  OrderWriteFailure
} from "./OrderRepository";

export type ChangeDeliveryAddressCommand = Readonly<{
  orderId: string;
  actorCustomerId: string;
  expectedVersion: number;
  newAddress: DeliveryAddressInput;
}>;

export type ChangeDeliveryAddressResult =
  | { kind: "ADDRESS_CHANGED"; newVersion: number }
  | { kind: "ADDRESS_UNCHANGED"; version: number }
  | { kind: "ORDER_NOT_FOUND" }
  | { kind: "ADDRESS_CHANGE_NOT_ALLOWED" }
  | { kind: "INVALID_ADDRESS" }
  | { kind: "INVALID_INPUT" }
  | { kind: "VERSION_CONFLICT" }
  | { kind: "TEMPORARILY_UNAVAILABLE" }
  | { kind: "OUTCOME_UNKNOWN"; orderId: string };

export class ChangeDeliveryAddress {
  constructor(private readonly orders: OrderRepository) {}

  async execute(
    command: ChangeDeliveryAddressCommand
  ): Promise<ChangeDeliveryAddressResult> {
    if (!command.orderId?.trim() ||
        !command.actorCustomerId?.trim() ||
        !Number.isSafeInteger(command.expectedVersion) ||
        command.expectedVersion < 0) {
      return { kind: "INVALID_INPUT" };
    }

    let address: DeliveryAddress;
    try {
      address = DeliveryAddress.create(command.newAddress);
    } catch (error: unknown) {
      if (error instanceof InvalidDeliveryAddress) {
        return { kind: "INVALID_ADDRESS" };
      }
      throw error;
    }

    const loaded = await this.orders.getById(command.orderId);

    // Cố ý không tiết lộ sự tồn tại của đơn người khác.
    if (!loaded || loaded.order.customerId !== command.actorCustomerId) {
      return { kind: "ORDER_NOT_FOUND" };
    }

    if (loaded.version !== command.expectedVersion) {
      return { kind: "VERSION_CONFLICT" };
    }

    const change = loaded.order.changeDeliveryAddress(address);
    if (change === "NOT_ALLOWED") {
      return { kind: "ADDRESS_CHANGE_NOT_ALLOWED" };
    }
    if (change === "UNCHANGED") {
      return {
        kind: "ADDRESS_UNCHANGED",
        version: loaded.version
      };
    }

    try {
      const saved = await this.orders.saveAddressIfVersionMatches({
        order: loaded.order,
        expectedVersion: loaded.version
      });

      switch (saved.kind) {
        case "SAVED":
          return {
            kind: "ADDRESS_CHANGED",
            newVersion: saved.newVersion
          };
        case "VERSION_CONFLICT":
          return { kind: "VERSION_CONFLICT" };
        case "ORDER_NOT_FOUND":
          return { kind: "ORDER_NOT_FOUND" };
      }
    } catch (error: unknown) {
      if (!(error instanceof OrderWriteFailure)) {
        throw error;
      }
      if (error.code === "NOT_COMMITTED") {
        return { kind: "TEMPORARILY_UNAVAILABLE" };
      }
      return {
        kind: "OUTCOME_UNKNOWN",
        orderId: command.orderId
      };
    }
  }
}
```

Ở đây use case:

- Xác nhận format input cơ bản và chuyển dữ liệu thành `DeliveryAddress`.
- Kiểm tra quyền sở hữu mà không tiết lộ đơn của người khác.
- Dùng entity bảo vệ trạng thái `PLACED`.
- Kiểm tra version từ client và tiếp tục bảo vệ phiên bản trong **lệnh ghi nguyên tử**.
- Chuyển outcome repository thành outcome application theo **ý nghĩa**, không biết SQLSTATE hoặc HTTP status.
- Không tự diễn giải một timeout là thất bại chắc chắn.

### Tại sao kiểm tra version hai lần?

Lần đầu trong use case: báo nhanh nếu khách hàng đang thao tác trên **một phiên bản đã cũ** so với dữ liệu vừa tải. Lần thứ hai là **điều kiện tại thời điểm ghi** của adapter; giữa hai lần có thể có nhân viên kho chuyển trạng thái từ `PLACED` sang `PACKING`.

```mermaid
sequenceDiagram
    actor Customer as Khách hàng
    participant UC as ChangeDeliveryAddress
    participant Repo as OrderRepository
    participant Warehouse as Kho
    Customer->>UC: đổi địa chỉ với expectedVersion=7
    UC->>Repo: getById(orderId)
    Repo-->>UC: Order(PLACED), version=7
    Warehouse->>Repo: cập nhật trạng thái PACKING, version=8
    UC->>Repo: saveAddressIfVersionMatches(expected=7)
    Repo-->>UC: VERSION_CONFLICT
    UC-->>Customer: VERSION_CONFLICT, không ghi đè
```

Use case **không thể** thay thế update có điều kiện bằng “`if(order.status === PLACED) await save(order)`” thông thường: trạng thái có thể đổi trước `save`. Chính hợp đồng repository phải nói rõ điều kiện nguyên tử đó.

### Giới hạn thực tế của result `ADDRESS_UNCHANGED`

Khi địa chỉ giống nhau, ví dụ trả `ADDRESS_UNCHANGED` mà không ghi. Giữa lần đọc và lúc trả response, actor khác vẫn có thể sửa đơn. Nếu sản phẩm đòi **snapshot tuyến tính hóa** của mọi phản hồi, phải thiết kế mức nhất quán mạnh hơn, chẳng hạn thao tác kiểm tra điều kiện nguyên tử trong repository. Không nên tuyên bố `UNCHANGED` luôn là trạng thái mới nhất nếu contract chưa hứa điều đó.

## 9. SQL adapter: hiện thực contract, không quyết định chính sách thay use case

Một implementation có thể ánh xạ domain sang bảng `orders`, nhưng **schema không xuất hiện ở port**.

### 9.1. Row và SQL client chỉ thuộc infrastructure

```typescript
// adapters/sql/SqlOrderRepository.ts
import {
  Order,
  type OrderStatus
} from "../../domain/orders/Order";
import {
  type OrderRepository,
  type LoadedOrder,
  type SaveAddressOutcome,
  OrderWriteFailure
} from "../../application/orders/OrderRepository";

type DbOrderRow = {
  order_id: string;
  customer_id: string;
  state_code: string;
  address_line1: string;
  city: string;
  postal_code: string;
  country_code: string;
  version: number | string;
};

type VersionRow = { version: number | string };
type IdRow = { order_id: string };

export interface SqlClient {
  query<T>(
    statement: string,
    values: readonly unknown[]
  ): Promise<{ rows: T[] }>;
}

// Các loại tín hiệu sau là abstraction của tầng SQL driver/gateway.
// Chỉ phát chúng nếu code driver thật có thể chứng minh tình trạng.
export class SqlCommitUnknown extends Error {}
export class SqlRollbackConfirmed extends Error {}

function validVersion(raw: number | string): number {
  const version = Number(raw);
  if (!Number.isSafeInteger(version) || version < 0) {
    throw new Error("INVALID_STORED_ORDER_VERSION");
  }
  return version;
}

function toDomain(row: DbOrderRow): Order {
  return Order.rehydrate({
    id: row.order_id,
    customerId: row.customer_id,
    status: row.state_code as OrderStatus,
    address: {
      line1: row.address_line1,
      city: row.city,
      postalCode: row.postal_code,
      countryCode: row.country_code
    }
  });
}

export class SqlOrderRepository implements OrderRepository {
  constructor(private readonly db: SqlClient) {}

  async getById(orderId: string): Promise<LoadedOrder | null> {
    const result = await this.db.query<DbOrderRow>(
      `SELECT order_id, customer_id, state_code,
              address_line1, city, postal_code, country_code,
              version
         FROM orders
        WHERE order_id = $1`,
      [orderId]
    );

    const row = result.rows[0];
    return row
      ? { order: toDomain(row), version: validVersion(row.version) }
      : null;
  }

  async saveAddressIfVersionMatches(input: {
    order: Order;
    expectedVersion: number;
  }): Promise<SaveAddressOutcome> {
    const address = input.order.deliveryAddress;

    let result: { rows: VersionRow[] };
    try {
      result = await this.db.query<VersionRow>(
        `UPDATE orders
            SET address_line1 = $1,
                city = $2,
                postal_code = $3,
                country_code = $4,
                version = version + 1
          WHERE order_id = $5
            AND version = $6
            AND customer_id = $7
            AND state_code = 'PLACED'
        RETURNING version`,
        [
          address.line1,
          address.city,
          address.postalCode,
          address.countryCode,
          input.order.id,
          input.expectedVersion,
          input.order.customerId
        ]
      );
    } catch (error: unknown) {
      if (error instanceof SqlRollbackConfirmed) {
        throw new OrderWriteFailure("NOT_COMMITTED");
      }
      if (error instanceof SqlCommitUnknown) {
        throw new OrderWriteFailure("OUTCOME_UNKNOWN");
      }
      // Lỗi chưa phân loại: error boundary phải xử lý riêng.
      // Không tùy tiện tuyên bố chắc chắn chưa commit.
      throw error;
    }

    const updated = result.rows[0];
    if (updated) {
      return {
        kind: "SAVED",
        newVersion: validVersion(updated.version)
      };
    }

    // UPDATE trả 0 row: không có thao tác cập nhật nào được ghi.
    // Query sau đây chỉ giúp chọn response gần đúng ở thời điểm đọc.
    const present = await this.db.query<IdRow>(
      "SELECT order_id FROM orders WHERE order_id = $1",
      [input.order.id]
    );

    return present.rows.length
      ? { kind: "VERSION_CONFLICT" }
      : { kind: "ORDER_NOT_FOUND" };
  }
}
```

Ở đây `UPDATE ... WHERE version = expectedVersion AND state_code = 'PLACED'` bảo đảm việc ghi địa chỉ không vượt qua một thay đổi trạng thái đồng thời; thêm điều kiện `customer_id` là lớp bảo vệ bổ sung tại thời điểm ghi. SQL adapter **không phát minh** quy tắc chỉ đổi khi `PLACED`; quy tắc đã được phát biểu ở domain và contract của port. Điều kiện SQL là **cơ chế củng cố bất biến khi concurrency**.

### 9.2. Những giới hạn phải nêu rõ với ví dụ SQL

1. `SqlClient` là abstraction minh họa. Driver thật phải phân loại rõ **đã rollback** với **chưa biết commit** trước khi phát `SqlRollbackConfirmed`/`SqlCommitUnknown`. Không thể lấy mọi exception chung và tự gán nhãn an toàn.
2. Một câu `UPDATE ... RETURNING` thông thường của PostgreSQL là thao tác nguyên tử. Nhưng **nếu ứng dụng còn cập nhật outbox, audit record hoặc nhiều aggregate**, cần transaction bao trùm những thay đổi phải đi cùng nhau.
3. Query `SELECT` sau một `UPDATE` trả 0 row chỉ quan sát tình trạng **ở thời điểm query đó**. Nó không phải snapshot nguyên tử xuyên suốt với UPDATE; contract phải chấp nhận cách phân loại này hoặc yêu cầu transaction/isolation mạnh hơn.
4. `Order.rehydrate()` có thể từ chối trạng thái lạ/địa chỉ sai từ database. Đây là **lỗi dữ liệu/adapter**, không được đổi thành “order không tồn tại” hoặc “khách nhập địa chỉ sai”.
5. Mã trên chưa có retry/metrics, driver configuration, transaction lifecycle, connection pooling, audit, tenant boundary, bảo mật hay migration. **Không nên dùng nguyên trạng làm hệ thống production**.

**Lưu ý về version:** tất cả những đường ghi có ảnh hưởng đến trạng thái/địa chỉ của cùng order phải tuân thủ quy ước tăng version. Nếu một job của kho đổi `state_code` mà không tăng version, điều kiện `state_code='PLACED'` vẫn chặn chuyển sang PACKING, nhưng các thay đổi khác có thể làm cơ chế chống lost update không đầy đủ.

## 10. Một read port nên trả projection theo câu hỏi của người dùng

Bây giờ xét mục tiêu khác: **khách hàng muốn xem danh sách 20 đơn gần nhất** với trạng thái, số tiền và thành phố nhận hàng. Nếu chỉ có `OrderRepository.getById` và `findAll()` trả aggregate, nhóm có thể tải toàn bộ `order_items`, payment, shipping events chỉ để hiển thị một danh sách.

Một read/query port đặt theo nhu cầu:

```typescript
// application/orders/OrderOverviewReader.ts
export type OrderOverview = Readonly<{
  orderId: string;
  status: "PLACED" | "PACKING" | "SHIPPED" | "CANCELLED";
  totalMinorUnits: string;
  currencyCode: string;
  deliveryCity: string;
  placedAtEpochMs: number;
}>;

export type OrderOverviewPage = Readonly<{
  items: readonly OrderOverview[];
  nextCursor: string | null;
}>;

export interface OrderOverviewReader {
  listForCustomer(input: {
    customerId: string;
    limit: number;
    cursor: string | null;
  }): Promise<OrderOverviewPage>;
}
```

Phía trong cần danh sách đơn **theo customer**, không cần cung cấp `SELECT * FROM orders JOIN ...` hoặc `where: Prisma.OrderWhereInput`. SQL adapter có thể dùng index, projection, join hoặc read model riêng. Nếu đổi từ SQL sang search index, contract vẫn giữ được nếu **ngữ nghĩa kết quả và mức nhất quán** phù hợp.

### 10.1. Vì sao không ép mọi truy vấn đi qua repository aggregate?

- Query chỉ đọc không nhất thiết cần dựng `Order` cùng tất cả hành vi/invariant để hiển thị vài field.
- Đọc hàng loạt qua aggregate có thể gây **N+1 queries** hoặc tải lượng dữ liệu lớn.
- Báo cáo và tìm kiếm có mô hình tối ưu riêng; CQRS nhẹ là lựa chọn hữu ích nếu nhu cầu thật.
- Projection port **không được tùy tiện dùng để ghi** vì nó chưa bảo vệ aggregate invariant.
- Nếu dùng read replica/eventually consistent index, contract phải nói rõ **độ trễ và dữ liệu có thể cũ**.

Không có yêu cầu phải áp dụng CQRS phức tạp cho mọi ứng dụng. Với CRUD đơn giản, một repository có phương thức đọc và ghi có thể vẫn đủ. **Chỉ tách read port khi nó làm rõ nhu cầu và có lợi ích cụ thể**.

### 10.2. Hợp đồng pagination cũng không được phụ thuộc ORM

Nếu ứng dụng cần `limit` tối đa 50, sort theo `placedAt` giảm dần và cursor, hãy ghi chúng thành contract. Đừng cho frontend truyền bất kỳ tên cột nào vào `orderBy`. Cursor nên có nghĩa và phạm vi ổn định, được adapter xử lý an toàn; sự thay đổi index hay database không làm use case phải biết cấu trúc token của driver.

**Bảo mật:** cả `getById` lẫn `listForCustomer` phải thực hiện chính sách quyền truy cập phù hợp. `listForCustomer` nhận ID từ ngữ cảnh đáng tin và use case kiểm tra authorization; không để client thay `customerId` tùy ý rồi query đơn của người khác.

## 11. Đặt tên output port theo năng lực, không theo SQL hoặc HTTP

So sánh:

| Tên thiên cơ chế | Tên gần nhu cầu bên trong hơn | Giải thích |
| --- | --- | --- |
| `OrdersTable.updateFields` | `OrderRepository.saveAddressIfVersionMatches` | Ghi đúng thay đổi và bảo đảm concurrency |
| `Db.selectOrdersJoinItems` | `OrderOverviewReader.listForCustomer` | Trả dữ liệu màn hình cần, không lộ join |
| `StripeClient.refund` | `RefundPayoutGateway.initiatePayout` | Phân biệt bắt đầu hoàn tiền với đã hoàn tất |
| `HttpClient.postShippingRate` | `DeliveryQuoteGateway.quote` | Năng lực báo giá, không gắn endpoint |
| `Redis.setEmailSent` | `NotificationDeduplicationPort.markProcessed` | Mục tiêu chống xử lý lặp, không gắn storage |
| `KafkaProducer.send` | `DomainEventPublisher.publish` | Hợp đồng sự kiện, cần định nghĩa bảo đảm delivery |
| `FileSystem.readConfigFile` | `PricingRulesSource.loadCurrentRules` | Hợp đồng quy tắc hiện hành thay vì vị trí tệp |

Những tên này chỉ đúng khi **ngữ nghĩa thực tế khớp**. Nếu `initiatePayout` mới đưa lệnh vào queue, nó không được trả “tiền đã hoàn”. Nếu `publish` chỉ đưa message vào buffer, contract không thể hứa event đã được nhận bởi consumer.

### Khi nào phương thức port có thể mang tên `save`?

`save(order)` có thể đủ rõ nếu:

- Port phục vụ **aggregate Order** và hành vi domain đã được thực hiện trước đó.
- Adapter định nghĩa điều kiện optimistic concurrency/transaction và cách xác định outcome.
- Trạng thái nào được persist, version/identity thế nào đã rõ.
- Không có API `save(anyRow)` mở đường sửa tùy ý.
- Use case không tự xây partial ORM entity để “lách” domain rule.

**Tên hành động nên vừa đủ chuyên biệt, không tối đa hóa độ dài.** Nếu một tổng hợp entity có nhiều use case cập nhật trạng thái thông qua cùng cơ chế versioning, một `save(order, expectedVersion)` chuẩn có thể dễ duy trì hơn hàng chục `saveSpecificField...()`. Quy tắc là **hợp đồng xuất phát từ nhu cầu**, không phải tất cả method buộc nhúng tên use case.

## 12. Chọn ranh giới transaction và tính nhất quán từ invariant

Không nên tự chia các bước nghiệp vụ ra thành nhiều repository call rồi hy vọng framework ghép transaction đúng:

```typescript
// Ví dụ sai nếu cần hai thao tác nguyên tử:
const stock = await inventoryRepository.getByProductId(productId);
if (stock.available >= quantity) {
  await inventoryRepository.decreaseAvailable(productId, quantity);
  await reservationRepository.insert(reservation);
}
```

Dưới concurrency, hai yêu cầu có thể cùng đọc một tồn kho rồi đều trừ, hoặc lần trừ thành công nhưng insert reservation thất bại. Đây là vấn đề **ranh giới nhất quán**, không chỉ cách chia class.

Những lựa chọn có chủ đích:

1. **Một aggregate/repository transaction:** nếu bất biến thuộc cùng aggregate và storage, đưa thao tác cần nguyên tử vào repository/port phù hợp.
2. **Application transaction boundary:** dùng một port Unit of Work/transaction runner **trung lập framework** để điều phối nhiều repository trong cùng DB khi thật sự cần; không truyền raw `EntityManager` vào use case.
3. **Domain service cùng output port chuyên trách:** khi luật phân bổ cần một quyết định nguyên tử, có thể dùng `InventoryAllocationPort.tryAllocate(...)` với hợp đồng rõ ràng.
4. **Giao dịch phân tán:** nếu nhiều dịch vụ/DB tham gia, phải mô tả workflow, idempotency, outbox/saga, compensation và kết quả bất đồng bộ; không thể hứa atomicity toàn cục chỉ bằng một interface.

Tránh đẩy toàn bộ chính sách vào stored procedure “để dễ atomic”. Một số điều kiện có thể cần kiểm tra tại lúc ghi, nhưng **ý nghĩa và giới hạn** phải xuất phát từ domain/use case; adapter triển khai ràng buộc kỹ thuật tương ứng.

### Định nghĩa mức bảo đảm trước khi chọn adapter

| Câu hỏi | Ví dụ cần ghi vào hợp đồng |
| --- | --- |
| Khi resolve `SAVED`, điều gì đã xảy ra? | Địa chỉ mới và version đã commit |
| Nếu ghi bị xung đột, có side effect nào không? | Không ghi bởi lệnh đó |
| Khi fail trước gửi query? | Có thể xác nhận chưa commit |
| Khi fail sau gửi COMMIT? | Có thể `OUTCOME_UNKNOWN` |
| Dữ liệu đọc lại có ngay mới nhất không? | Phụ thuộc contract read-your-writes/replica |
| Retry có an toàn không? | Cần version, idempotency và chính sách xung đột |
| Hai request đồng thời được xử lý thế nào? | Một ghi thắng; ghi cũ phải bị từ chối/đối soát |
| Có side effect ngoài DB không? | Xác định outbox, delivery và dedupe riêng |

Đừng ghi `throws Error` làm toàn bộ hợp đồng lỗi. Một port có thể dùng **result union** cho kết quả dự kiến, **typed failure** cho sự cố vận hành và exception không dự kiến cho bug; phải nhất quán và kiểm thử được.

## 13. Kiểm thử use case không phụ thuộc bảng dữ liệu

Với repository interface, unit test application có thể dùng fake. Điều quan trọng là fake **mô phỏng đúng hợp đồng**, không tự chứng minh production adapter có transaction.

### 13.1. Fake repository dùng snapshot và version

```typescript
// tests/FakeOrderRepository.ts
import {
  Order,
  type OrderState
} from "../domain/orders/Order";
import type {
  OrderRepository,
  LoadedOrder,
  SaveAddressOutcome
} from "../application/orders/OrderRepository";

export class FakeOrderRepository implements OrderRepository {
  private state: OrderState | null;
  private version: number;

  constructor(state: OrderState | null, version = 0) {
    this.state = state;
    this.version = version;
  }

  async getById(orderId: string): Promise<LoadedOrder | null> {
    if (!this.state || this.state.id !== orderId) return null;
    return {
      order: Order.rehydrate(this.state),
      version: this.version
    };
  }

  async saveAddressIfVersionMatches(input: {
    order: Order;
    expectedVersion: number;
  }): Promise<SaveAddressOutcome> {
    if (!this.state || this.state.id !== input.order.id) {
      return { kind: "ORDER_NOT_FOUND" };
    }
    if (this.version !== input.expectedVersion ||
        this.state.status !== "PLACED" ||
        this.state.customerId !== input.order.customerId) {
      return { kind: "VERSION_CONFLICT" };
    }

    this.state = input.order.toState();
    this.version += 1;
    return { kind: "SAVED", newVersion: this.version };
  }

  current(): { state: OrderState | null; version: number } {
    return { state: this.state, version: this.version };
  }

  advanceToPacking(): void {
    if (!this.state) throw new Error("ORDER_NOT_FOUND");
    this.state = { ...this.state, status: "PACKING" };
    this.version += 1;
  }
}
```

Fake **không phơi raw table row** ra use case; nó lưu domain state trong test. Đây là cách giảm sự phụ thuộc của unit test vào ORM/schema. `advanceToPacking()` là helper của test dùng giả lập một thay đổi trạng thái trước khi lưu; nó không phải public API của application.

### 13.2. Unit test theo kết quả nghiệp vụ

```typescript
// tests/ChangeDeliveryAddress.test.ts
import { describe, expect, it } from "vitest";
import { ChangeDeliveryAddress }
  from "../application/orders/ChangeDeliveryAddress";
import { FakeOrderRepository }
  from "./FakeOrderRepository";
import type { OrderState } from "../domain/orders/Order";

const initial: OrderState = {
  id: "O-17",
  customerId: "C-9",
  status: "PLACED",
  address: {
    line1: "10 Old Street",
    city: "Ha Noi",
    postalCode: "",
    countryCode: "VN"
  }
};

const next = {
  line1: "24 New Street",
  city: "Ha Noi",
  postalCode: "",
  countryCode: "VN"
};

describe("ChangeDeliveryAddress", () => {
  it("đổi địa chỉ và tăng version khi đơn còn PLACED", async () => {
    const fake = new FakeOrderRepository(initial, 3);
    const uc = new ChangeDeliveryAddress(fake);

    expect(await uc.execute({
      orderId: "O-17",
      actorCustomerId: "C-9",
      expectedVersion: 3,
      newAddress: next
    })).toEqual({
      kind: "ADDRESS_CHANGED",
      newVersion: 4
    });

    expect(fake.current().state?.address.line1)
      .toBe("24 New Street");
  });

  it("không tiết lộ đơn thuộc khách khác", async () => {
    const fake = new FakeOrderRepository(initial, 3);
    const uc = new ChangeDeliveryAddress(fake);

    expect(await uc.execute({
      orderId: "O-17",
      actorCustomerId: "C-OTHER",
      expectedVersion: 3,
      newAddress: next
    })).toEqual({ kind: "ORDER_NOT_FOUND" });

    expect(fake.current().version).toBe(3);
  });

  it("từ chối version cũ trước khi ghi", async () => {
    const fake = new FakeOrderRepository(initial, 4);
    const uc = new ChangeDeliveryAddress(fake);

    expect(await uc.execute({
      orderId: "O-17",
      actorCustomerId: "C-9",
      expectedVersion: 3,
      newAddress: next
    })).toEqual({ kind: "VERSION_CONFLICT" });
  });

  it("không đổi địa chỉ sau khi kho bắt đầu đóng gói", async () => {
    const fake = new FakeOrderRepository(
      { ...initial, status: "PACKING" },
      4
    );
    const uc = new ChangeDeliveryAddress(fake);

    expect(await uc.execute({
      orderId: "O-17",
      actorCustomerId: "C-9",
      expectedVersion: 4,
      newAddress: next
    })).toEqual({ kind: "ADDRESS_CHANGE_NOT_ALLOWED" });
  });

  it("địa chỉ bằng nhau không gây ghi hoặc tăng version",
    async () => {
      const fake = new FakeOrderRepository(initial, 3);
      const uc = new ChangeDeliveryAddress(fake);

      expect(await uc.execute({
        orderId: "O-17",
        actorCustomerId: "C-9",
        expectedVersion: 3,
        newAddress: initial.address
      })).toEqual({
        kind: "ADDRESS_UNCHANGED",
        version: 3
      });

      expect(fake.current().version).toBe(3);
    }
  );
});
```

Các test trên biểu đạt **mục tiêu nghiệp vụ** và biến thể kết quả, không assert “Prisma.update được gọi với SQL gì”. Khi thay cơ sở dữ liệu, test use case giữ nguyên.

### 13.3. Kiểm tra race condition do fake không thể tự chứng minh

Ngay cả khi fake trả `VERSION_CONFLICT` đúng với test tuần tự, nó **không chứng minh** PostgreSQL, MongoDB hay service adapter mới chống lost update khi nhiều process chạy song song. Cần integration test:

1. Seed một đơn `PLACED`, version 7.
2. Tạo hai request thay địa chỉ đều dựa trên version 7.
3. Cho chúng gọi adapter trên các kết nối/worker đồng thời.
4. Xác minh **chỉ một** lời gọi trả `SAVED`; lời gọi khác `VERSION_CONFLICT`.
5. Đọc DB: địa chỉ khớp với lần thắng, version tăng **một đơn vị**, không có ghi đè âm thầm.
6. Lặp lại khi một tiến trình chuyển đơn sang `PACKING` đồng thời.
7. Thử lỗi kết nối gần COMMIT để bảo đảm adapter không tự kết luận rollback.

**Phải test hạ tầng thật hoặc tương đương về isolation**, không dùng mỗi fake trong một JavaScript event loop để kết luận tính nguyên tử.

## 14. Contract test để thay repository adapter an toàn

Khi thay `SqlOrderRepository` bằng document-store adapter, cùng interface TypeScript chưa đủ. Hãy xây **contract test suite** có các tình huống ứng dụng dựa vào.

| Contract scenario | Quan sát bắt buộc |
| --- | --- |
| `getById` một order hợp lệ | Trả domain aggregate hợp lệ và version |
| Order không tồn tại | `null` hoặc outcome đã quy định, không throw lỗi ORM “not found” ra lõi |
| Ghi địa chỉ ở version đúng, trạng thái PLACED | `SAVED` chỉ sau commit, version +1 |
| Ghi với version sai | `VERSION_CONFLICT` và không sửa địa chỉ |
| Ghi sau khi đơn vào PACKING | Không sửa địa chỉ, trả kết quả xung đột phù hợp |
| Hai writer cùng expectedVersion | Tối đa một ghi thành công |
| Đọc lại ngay sau ghi | Mức nhất quán theo contract, không trả giá trị cũ bất ngờ nếu đã hứa read-your-writes |
| Dữ liệu row sai trạng thái/đơn vị | Lỗi dữ liệu/adapter rõ ràng, không tạo Order không hợp lệ |
| Timeout sau COMMIT có thể xảy ra | Không báo “chắc chắn chưa commit” khi chưa biết |
| Transaction rollback đã được xác nhận | Không báo `SAVED`, không có side effect |
| Đổi thứ tự trường hoặc tên cột SQL | Domain/use case contract không cần thay |

### Một khung test có thể tái sử dụng

```typescript
// tests/OrderRepository.contract.ts
import { describe, expect, it } from "vitest";
import {
  Order,
  type OrderState
} from "../domain/orders/Order";
import { DeliveryAddress }
  from "../domain/orders/DeliveryAddress";
import type { OrderRepository }
  from "../application/orders/OrderRepository";

type Fixture = {
  repo: OrderRepository;
  seed(state: OrderState, version: number): Promise<void>;
  readStoredAddress(orderId: string): Promise<string | null>;
  close(): Promise<void>;
};

export function verifyOrderRepositoryContract(
  makeFixture: () => Promise<Fixture>
): void {
  describe("OrderRepository contract", () => {
    it("chỉ ghi địa chỉ khi version còn đúng", async () => {
      const fx = await makeFixture();
      try {
        await fx.seed({
          id: "O-17",
          customerId: "C-9",
          status: "PLACED",
          address: {
            line1: "Old",
            city: "Ha Noi",
            postalCode: "",
            countryCode: "VN"
          }
        }, 7);

        const loaded = await fx.repo.getById("O-17");
        expect(loaded).not.toBeNull();

        const order = loaded!.order;
        order.changeDeliveryAddress(DeliveryAddress.create({
          line1: "New",
          city: "Ha Noi",
          postalCode: "",
          countryCode: "VN"
        }));

        expect(await fx.repo.saveAddressIfVersionMatches({
          order,
          expectedVersion: 7
        })).toEqual({ kind: "SAVED", newVersion: 8 });

        expect(await fx.repo.saveAddressIfVersionMatches({
          order,
          expectedVersion: 7
        })).toEqual({ kind: "VERSION_CONFLICT" });

        expect(await fx.readStoredAddress("O-17")).toBe("New");
      } finally {
        await fx.close();
      }
    });
  });
}
```

Đây là **một phần** bộ kiểm thử. Fixture cho `SqlOrderRepository` phải dùng một database test cô lập và cleanup an toàn; fixture document store phải đảm bảo cùng dữ liệu đầu vào. Test này không thay thế fault injection, concurrency test hay kiểm thử migration dữ liệu.

### Đo contract về hiệu năng và mức nhất quán

Bảo đảm phi chức năng cũng quan trọng khi thay adapter:

- `listForCustomer` có giới hạn số bản ghi, sort ổn định và cursor có thể tiếp tục không?
- `getById` trả dữ liệu từ primary hay replica trễ; mức độ “mới” đã hứa là gì?
- Một aggregate lớn có bị tải ngầm hàng nghìn `OrderLine` mỗi lần đổi một địa chỉ?
- Query có gây N+1, full table scan hoặc giữ lock quá lâu không?
- Thay adapter có làm mất tracing/audit, chính sách phân quyền hoặc tenant isolation không?

Không cần đưa chỉ số p95 cụ thể vào mọi interface, nhưng **những kỳ vọng có ảnh hưởng đến use case** phải được biết và được xác minh bằng chỉ số/contract phù hợp.

## 15. Khi nào cần một port cho use case riêng, khi nào dùng chung?

Không có công thức máy móc “một table = một repository”, “một use case = một repository”, hoặc “mọi output port phải cực nhỏ”.

### Nên tách khi

- Hai khả năng có **bảo đảm khác nhau**: ghi aggregate nguyên tử và đọc báo cáo eventually consistent.
- Một nhóm method chỉ phục vụ **API đối tác** với lỗi/timeout riêng, không thuộc lưu aggregate.
- Cùng một tên `save` nhưng có hai ngữ nghĩa trái ngược: “ghi nhận yêu cầu” và “hoàn tất chuyển tiền”.
- Một interface quá lớn buộc use case/mock phải biết các chức năng không dùng.
- Sự thay đổi hạ tầng hoặc chính sách của một khả năng không nên kéo theo khả năng khác.

### Có thể dùng chung khi

- Nhiều use case cùng tải/lưu một aggregate với **cùng invariant và transaction semantics**.
- Các phương thức phục vụ cùng một abstraction miền ổn định như `OrderRepository`.
- Việc tách thêm interface chỉ tạo nhiều lớp chuyển tiếp không có ý nghĩa.
- Phạm vi hệ thống nhỏ; port hiện có đủ rõ và được kiểm thử tốt.

**Interface Segregation Principle** gợi ý client không phụ thuộc những phương thức mình không cần. Tuy nhiên, chia mọi method thành một interface riêng cũng có thể làm hệ thống rời rạc. Hãy tối ưu cho **nhu cầu và ranh giới thay đổi**, không cho số lượng file.

## 16. Quy trình tái cấu trúc từ repository gắn bảng sang repository gắn use case

Giả sử dự án hiện có:

```typescript
class OrderDataService {
  async updateOrder(id: string, patch: Record<string, unknown>) {
    // trực tiếp gọi ORM update
  }
  async listOrders(where: Record<string, unknown>) {
    // trả ORM entity
  }
}
```

Một lộ trình thực dụng:

1. **Chọn một hành vi quan trọng:** ví dụ khách đổi địa chỉ, không cố refactor cả module cùng lúc.
2. **Ghi điều kiện chấp nhận:** status, owner, phiên bản, xung đột, kết quả “đã thay”.
3. **Đưa invariant vào entity/domain policy:** `Order.changeDeliveryAddress()` không chứa framework.
4. **Tạo input contract của use case:** `ChangeDeliveryAddressCommand/Result` mang ý nghĩa nghiệp vụ.
5. **Rút output port từ nhu cầu:** `OrderRepository.getById` và `saveAddressIfVersionMatches`.
6. **Giữ implementation ORM hiện tại dưới adapter:** mapper chuyển `OrderRow` sang `Order`, rồi ghi có điều kiện.
7. **Ghép tại composition root:** use case chỉ nhận `OrderRepository`, không new Prisma/SQL client.
8. **Chuyển controller sang gọi use case:** validate HTTP, lấy actor từ principal, map result sang 2xx/4xx/5xx.
9. **Viết test hai tầng:** unit test use case với fake và contract/integration test adapter thật.
10. **Tách read model theo nhu cầu:** chỉ khi `listOrders` không nên trả aggregate hay có performance goal cụ thể.
11. **Theo dõi và chuyển dần:** giữ khả năng rollback deployment; tránh hai đường ghi cũ/mới vi phạm version convention.
12. **Xóa lối cập nhật chung nguy hiểm:** chỉ sau khi các caller đã đi qua use case/hành vi tương ứng.

### Vì sao không cần đổi database trước?

Cách tổ chức policy và port thay đổi được **trong mã nguồn** mà không bắt buộc migration schema lớn ngay lập tức. Một adapter mới vẫn có thể dùng các bảng cũ; chính nó gánh ánh xạ và ràng buộc. Việc đổi database sau này sẽ an toàn hơn vì phía trong đã có hợp đồng hành vi và bộ test.

## 17. Những anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách sửa |
| --- | --- | --- |
| `GenericRepository<T>` lộ `where: any` ra application | Policy phụ thuộc query schema | Tên method theo mục tiêu, filter kiểu riêng |
| Interface có `insertRow()`, `updateColumn()`, `deleteRow()` | Use case thao tác cột thay vì hành vi miền | Port aggregate/khả năng cần thiết |
| Bắt mọi lỗi SQL thành `NOT_FOUND` | Mất phân biệt lỗi nghiệp vụ/hạ tầng | Error taxonomy và mapping trung lập |
| Trả `SAVED` khi mới enqueue command | Hứa commit chưa xảy ra | Xác minh kết quả cuối hoặc đổi contract |
| Dựa duy nhất vào `if(version === expected)` trong bộ nhớ | Race condition giữa load/save | Conditional update/transaction/CAS ở adapter |
| Mọi method repository đều trả ORM entity | Domain chịu lazy loading/schema | Mapper sang aggregate/value object hoặc read projection |
| Use case tự xây SQL query cho mỗi nhu cầu | Hướng phụ thuộc bị đảo | SQL nằm ở adapter |
| Nhồi toàn bộ logic nghiệp vụ vào stored procedure | Rule khó kiểm thử/di chuyển | Domain/use case nắm semantics, DB củng cố invariant |
| Một repository cho mỗi bảng kể cả bảng join | Ranh giới khác aggregate | Xác định aggregate và use-case need |
| Một interface cho mỗi method bất kể ngữ cảnh | Nhiều abstraction vô ích | Tách theo client/bảo đảm, không máy móc |
| Dùng read replica để kiểm tra điều kiện ghi cuối | Quyết định dựa trên trạng thái trễ | Kiểm tra tại ranh giới ghi nhất quán |
| Để client truyền thẳng `customerId` bất kỳ | Có thể đọc/sửa đơn người khác | Actor từ identity tin cậy, authorization ở application |
| Retry sau timeout với payload/version mới không kiểm tra | Có thể ghi đè hoặc làm trùng side effect | Đối soát, idempotency hoặc cơ chế recovery |
| Chỉ test fake rồi coi adapter production tương đương | Không phát hiện lỗi isolation/commit | Contract test, concurrency, fault injection |
| Gắn hết endpoint đối tác vào `OrderRepository` | Lẫn persistence và integration | Gateway riêng theo năng lực bên ngoài |

## 18. Checklist thiết kế hợp đồng repository/gateway

| Câu hỏi trước khi code | Dấu hiệu hợp đồng tốt |
| --- | --- |
| Có nói được mục tiêu use case không? | “Đổi địa chỉ trước đóng gói”, không phải “update orders” |
| Dữ liệu nào thật sự cần đọc? | Aggregate vừa đủ hoặc projection riêng |
| Cái gì là identity/domain value? | `Order`, `DeliveryAddress`, không phải `OrderRow` |
| Port do phía trong sở hữu? | Use case/domain định nghĩa, adapter ngoài implement |
| Có lộ SDK/ORM/SQL type không? | Không; mapper làm việc đó ở adapter |
| Khi save thành công nghĩa là gì? | Commit và hậu điều kiện đã được xác minh |
| Xung đột concurrent có được bảo vệ? | Version/CAS/transaction bảo đảm tại lúc ghi |
| Có phân biệt lỗi nghiệp vụ, chắc chắn rollback, unknown outcome? | Mã/kết quả khác nhau |
| Query cần độ tươi và pagination thế nào? | Contract read rõ ràng, không mặc định newest |
| Có thông báo/remote gateway không? | Phạm vi delivery/retry/idempotency được phát biểu |
| Có thể thay SQL bằng adapter khác? | Cùng contract suite chạy trên cả hai |
| Có quá nhiều method không liên quan? | Interface có cohesion theo khả năng cần thiết |
| Có quá nhiều interface cực nhỏ? | Mỗi abstraction giúp thay đổi/test rõ rệt |
| Có kiểm tra bảo mật và tenant scope? | Actor ID tin cậy, không lộ dữ liệu người khác |

## 19. Bài tập áp dụng

**Bài tập A — Từ bảng sang use case:** Một nhóm tạo `ProductTableRepository` có `findAll`, `insert`, `update`, `delete`. Nghiệp vụ thực tế là “tạm ngừng bán sản phẩm khi phát hiện hàng lỗi”. Hãy đề xuất use case, domain invariant, output port và kết quả. Vì sao `delete(productId)` thường không diễn đạt đúng mục tiêu?

**Bài tập B — Lost update:** Khách mở trang với order version 5, nhân viên kho chuyển đơn sang `PACKING` (version 6), khách bấm lưu địa chỉ. Viết expected outcome của `ChangeDeliveryAddress` và điều kiện SQL/CAS cần có. Hãy giải thích vì sao check `PLACED` ở application chưa đủ.

**Bài tập C — Query port:** Màn hình lịch sử đơn cần mã, tổng tiền, trạng thái, ngày đặt, không cần dòng hàng. Thiết kế `OrderHistoryReader.listForCustomer(...)` với filter/pagination rõ, không truyền `PrismaWhereInput` vào application.

**Bài tập D — Gateway khác repository:** Use case tính phí vận chuyển gọi đối tác có phản hồi “không hỗ trợ khu vực” hoặc “tạm thời unavailable”. Thiết kế `DeliveryQuoteGateway` và bản đồ lỗi. Vì sao “unavailable = phí 0 đồng” nguy hiểm?

**Bài tập E — Thay adapter:** `SqlOrderRepository` có optimistic locking và commit-before-success. Một document-store adapter mới chỉ thực hiện update dựa vào ID, không kiểm version. Hãy viết contract test mà adapter mới phải thất bại và sửa thiết kế để đáp ứng.

**Bài tập F — Transaction boundary:** Use case đặt hàng cần giữ tồn kho và ghi đơn trong hai bảng. Hai câu query rời có đủ không? Hãy đề xuất transaction/port theo bất biến và phân biệt trường hợp hai cơ sở dữ liệu riêng biệt.

**Bài tập G — Unknown commit:** Adapter mất kết nối sau khi gửi COMMIT cho thay đổi địa chỉ. Vì sao không thể tự trả `NOT_COMMITTED`? Cần thêm request ID/outcome ledger thế nào nếu muốn retry theo đúng một lần tác dụng phụ?

**Bài tập H — Refactor có kiểm soát:** Hệ thống hiện dùng `OrderDataService.updateOrder(id, patch)` ở 12 controller. Lập kế hoạch chuyển từng hành vi sang use case và output port, viết checklist để không bỏ sót đường ghi cũ không tăng version.

### Câu hỏi tự kiểm tra

1. Vì sao `Repository` không nên được thiết kế chỉ từ danh sách bảng?
2. `findById` có phải anti-pattern tuyệt đối không? Điều gì quyết định?
3. Repository của aggregate khác query/read port thế nào?
4. Gateway tích hợp dịch vụ ngoài cần chuyển đổi những gì, ngoài JSON field?
5. Vì sao `getById` rồi `save` thông thường có thể gây lost update?
6. Tại sao port phải nói rõ `SAVED` nghĩa đã commit hay chỉ được chấp nhận để xử lý?
7. `VERSION_CONFLICT` khác `OUTCOME_UNKNOWN` ở đâu?
8. Hướng gọi runtime từ use case tới SQL adapter có vi phạm Dependency Rule không?
9. Khi nào nên tách interface nhỏ, khi nào dùng chung một `OrderRepository`?
10. Test fake nào kiểm tra quy tắc, test nào chứng minh nguyên tử dưới concurrency?
11. Vì sao dùng read replica để quyết định cập nhật cuối là nguy hiểm?
12. Điều gì phải không đổi khi chuyển từ SQL adapter sang document-store adapter?

## 20. Kết luận

**Hợp đồng Repository/Gateway nên xuất phát từ điều use case hoặc domain cần, không từ hình dạng cơ sở dữ liệu đang có.** Một repository tốt cho phép phía trong **tải và lưu aggregate theo chính sách**, quy định rõ kết quả, lỗi và bảo đảm nhất quán; một query port tốt trả projection theo câu hỏi người dùng; một gateway tốt diễn đạt khả năng tích hợp mà không làm lộ SDK, HTTP endpoint hoặc chi tiết storage.

Khi entity giữ invariant, use case điều phối mục tiêu, output port mô tả năng lực và adapter triển khai cơ chế, **Dependency Rule** được áp dụng vào hành vi thực tế, không chỉ cách sắp xếp thư mục. Hợp đồng có thể kiểm thử bằng fake ở cấp application và bằng contract/integration test ở cấp adapter; nhờ đó có thể thay database, ORM hay dịch vụ ngoài **mà không âm thầm làm thay đổi chính sách nghiệp vụ**.
