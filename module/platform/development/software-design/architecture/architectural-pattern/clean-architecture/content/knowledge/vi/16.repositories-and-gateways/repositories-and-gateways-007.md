# Biểu diễn không tìm thấy, xung đột và lỗi truy cập mà không lộ exception của driver

Một khách hàng sửa địa chỉ nhận hàng khi đơn đã đặt nhưng chưa đóng gói. Ứng dụng phải phân biệt ít nhất ba trường hợp: **đơn không tồn tại hoặc không được phép nhìn thấy**, **đơn đã bị người khác sửa kể từ lần khách đọc** và **người gọi không có quyền thực hiện thao tác**. Ngoài ra, database có thể mất kết nối, driver có thể báo thiếu quyền truy cập bảng hoặc trả một mã lỗi khóa/tranh chấp.

Đó là những tình huống **không cùng ý nghĩa**. Tuy nhiên, một repository viết vội thường ném thẳng `QueryFailedError`, `PrismaClientKnownRequestError` hoặc một exception SDK ra controller. Controller lại giải mã thông điệp SQL bằng cách tìm chữ `"duplicate"`, `"permission denied"` hay `"not found"` rồi quyết định HTTP 404, 403 hoặc 409. Khi đổi driver, thông điệp lỗi và kiểu exception đổi theo; nếu gửi raw error ra client, hệ thống còn có thể làm lộ tên bảng, câu SQL, thông tin kết nối hoặc metadata của bên thứ ba.

Trong **Clean Architecture**, entity và use case sở hữu **ngữ nghĩa nghiệp vụ**; repository/gateway port do vòng trong định nghĩa mô tả các **kết quả và bảo đảm** cần thiết; adapter ở vòng ngoài dịch mã lỗi của driver/SDK sang **hợp đồng ổn định**. Input adapter quyết định cách biểu diễn lỗi qua HTTP, CLI hoặc worker. **Dependency Rule** không cho application import exception của ORM, SQL driver, SDK hay framework HTTP.

Bài thuộc chương **Repository và Gateway** của module Clean Architecture, tập trung giải quyết câu hỏi: **Làm thế nào biểu diễn “không tìm thấy”, “xung đột” và “lỗi truy cập” mà vẫn giữ được an toàn thông tin, đúng ngữ nghĩa và khả năng thay công nghệ?**

Sau bài học, bạn có thể:

- Phân biệt **kết quả dự kiến** của một thao tác với **sự cố hạ tầng bất thường**.
- Nhận diện sự khác nhau giữa `NOT_FOUND`, `FORBIDDEN`, `VERSION_CONFLICT`, `NOT_EDITABLE` và lỗi truy cập **của tài khoản database/SDK**.
- Thiết kế output port với **discriminated union**, lỗi có tên và **hậu điều kiện** rõ; không xuất loại exception của driver qua boundary.
- Viết adapter SQL kiểm tra số hàng bị tác động, cập nhật theo `version` và **dịch chính xác những mã lỗi đã biết**.
- Phân loại lỗi gateway bên ngoài như resource absent, provider conflict, token tích hợp hết hạn và timeout mà không đánh đồng với lỗi người dùng.
- Thiết kế HTTP/CLI/worker mapping có quy tắc retry, idempotency và che giấu tài nguyên không thuộc quyền.
- Viết unit test, adapter contract test và integration test để chứng minh **nghĩa của port** thay vì chỉ chứng minh chữ ký giống nhau.

## 1. Vì sao không truyền exception của driver qua vòng trong?

Ví dụ:

~~~ts
// Sai: application phụ thuộc driver và thông điệp lỗi công nghệ.
import { QueryFailedError } from "typeorm";

class ChangeShippingAddress {
  async execute(input: ChangeAddressInput) {
    try {
      await dataSource.getRepository(OrderRow).update(
        { id: input.orderId },
        { shipping_address: input.address },
      );
    } catch (error) {
      if (error instanceof QueryFailedError) {
        return { httpStatus: 409, detail: error.message };
      }
      throw error;
    }
  }
}
~~~

Mã này trộn ít nhất ba trách nhiệm:

1. **Application policy:** đơn nào được sửa, actor nào có quyền, xử lý version cũ ra sao.
2. **Persistence mechanism:** ORM, bảng, câu cập nhật và exception driver.
3. **Presentation/transport:** HTTP status và thông điệp cho client.

Một lỗi query có thể do mất kết nối, thiếu quyền bảng, deadlock, sai schema hoặc ràng buộc unique. Không thể suy ra tất cả đều là `409 Conflict`. Đổi ORM, đổi database hoặc thêm CLI sẽ buộc use case sửa dù luật nghiệp vụ không thay.

Mặt khác, truyền `error.message` ra HTTP có thể lộ các chuỗi như tên constraint, schema, giá trị bị từ chối, SQL text hoặc tên dịch vụ. **Không bao giờ coi thông điệp từ driver/SDK là thông điệp hiển thị cho người dùng cuối**.

### 1.1. Ranh giới cần giữ

~~~mermaid
flowchart TB
  subgraph OUT["Vòng ngoài: giao thức và hạ tầng"]
    HTTP["HTTP / CLI / Worker Adapter"]
    SQL["SQL Repository Adapter"]
    SDK["External Gateway Adapter"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    IB["ChangeAddressInputBoundary"]
    UC["ChangeShippingAddress Use Case"]
    RP["ShippingAddressRepository Port"]
    GP["External Gateway Port"]
    DTO["Result / Error Contracts"]
  end
  subgraph DOM["Domain"]
    ORDER["Order Entity / Address Policy"]
  end

  HTTP --> IB
  UC -. "implements" .-> IB
  UC --> ORDER
  UC --> RP
  UC --> DTO
  SQL -. "implements" .-> RP
  SDK -. "implements" .-> GP
  ROOT --> UC
  ROOT --> SQL
  ROOT --> SDK
  ROOT --> HTTP
~~~

Các mũi tên là **phụ thuộc mã nguồn/quan hệ hiện thực hợp đồng**. Khi chạy, use case gọi một repository port và adapter SQL thực hiện I/O, nhưng use case **không import concrete SQL adapter**. Gateway minh họa một capability khác cũng phải dịch lỗi nhà cung cấp trước khi trả về vòng trong.

### 1.2. Port không phải bản sao API của driver

Không nên định nghĩa:

~~~ts
interface OrderRepository {
  query(sql: string, params: unknown[]): Promise<DriverQueryResult>;
}
~~~

Đây chỉ là một driver wrapper mỏng đặt sai tầng. Một port tốt nêu **thứ use case cần**:

~~~ts
interface ShippingAddressRepository {
  findInTenant(id: string, tenantId: string):
    Promise<LoadedOrder | null>;

  updateAddressIfVersion(change: AddressChange):
    Promise<"UPDATED" | "CONFLICT">;
}
~~~

Chữ ký nêu rõ thao tác tải có giới hạn tenant và cập nhật có điều kiện. SQL/NoSQL/in-memory adapter có thể hiện thực cùng hợp đồng, miễn là chúng giữ **cùng ngữ nghĩa**.

## 2. Chia lỗi theo ý nghĩa, không theo tên class exception

Một sơ đồ hữu ích:

~~~text
Một thao tác ứng dụng
  ├─ Kết quả nghiệp vụ có thể dự kiến
  │   ├─ NOT_FOUND: không tìm thấy trong phạm vi người gọi được thấy
  │   ├─ FORBIDDEN: actor không có quyền thực hiện use case
  │   ├─ NOT_EDITABLE: trạng thái domain không cho sửa
  │   └─ VERSION_CONFLICT: dữ liệu đã đổi, cần đọc lại
  └─ Sự cố dependency/infrastructure
      ├─ UNAVAILABLE: mất kết nối, timeout tạm thời
      ├─ MISCONFIGURED: tài khoản DB/SDK thiếu quyền hoặc credential sai
      ├─ CORRUPT_DATA: row/protocol không đáp ứng contract
      └─ UNEXPECTED: lỗi driver chưa biết hoặc lỗi lập trình
~~~

**Kết quả có thể dự kiến** không nhất thiết là thành công; `NOT_FOUND` và `CONFLICT` có thể là các nhánh bình thường cần xử lý. **Lỗi hạ tầng** không nên bị giả làm “không tồn tại” hay “người dùng thiếu quyền”.

| Tình huống | Chủ sở hữu ý nghĩa | Contract khuyến nghị | Có trả nguyên exception cho client? |
| --- | --- | --- | --- |
| ID không tồn tại trong tenant đang truy vấn. | Repository port + application. | `null` hoặc `NOT_FOUND`. | Không. |
| Actor thiếu quyền `order:change-address`. | Use case/authorization policy. | `FORBIDDEN`. | Không. |
| ID tồn tại nhưng thuộc người khác. | Use case/data-access policy. | Thường che thành `NOT_FOUND` để tránh dò tồn tại; tùy policy. | Không. |
| Đơn đã đóng gói. | Entity/domain. | `NOT_EDITABLE`. | Không. |
| Version đã đổi giữa đọc và ghi. | Port định nghĩa, adapter thực thi. | `CONFLICT` → `VERSION_CONFLICT`. | Không. |
| DB từ chối `SELECT` vì service account thiếu quyền. | Infrastructure configuration. | `StoreMisconfigured`/internal fault. | **Không trả 403 của người dùng.** |
| DB mất kết nối hoặc timeout. | Infrastructure. | `StoreUnavailable`/retryable failure có kiểm soát. | Không. |
| Row lưu status lạ, tiền hoặc version sai. | Adapter data mapping/domain rehydration. | `CorruptStoredOrder`. | Không. |
| Carrier SDK báo API key sai. | Gateway/integration configuration. | `GatewayMisconfigured`/internal fault. | **Không trả 403 của người dùng.** |

Từ “lỗi truy cập” có **hai nghĩa rất dễ nhầm**:

1. **Actor không được phép dùng một capability nghiệp vụ**: `FORBIDDEN` tại application (hoặc chính sách quyền miền).
2. **Service/database/SDK không được phép dùng hạ tầng**: lỗi configuration/credentials ở adapter, cần giám sát và sửa vận hành.

Hai trường hợp đều có thể chứa chữ “permission denied”, nhưng **không được gộp** vì người dùng không thể sửa quyền tài khoản service.

## 3. Ba nguyên tắc chọn cách biểu diễn kết quả

### 3.1. Dùng kiểu kết quả cho nhánh dự kiến

Khi một thao tác lookup có thể không có dữ liệu, `Promise<Entity | null>` thường đủ rõ. Khi một thao tác ghi có thể bị cạnh tranh, dùng union:

~~~ts
type SaveOutcome =
  | Readonly<{ kind: "SAVED"; newVersion: number }>
  | Readonly<{ kind: "CONFLICT" }>;
~~~

Điều này cho phép TypeScript buộc caller xử lý các nhánh có ý nghĩa mà không phải `try/catch` theo message.

### 3.2. Dùng lỗi có tên cho sự cố hạ tầng cần truyền lên

Một lỗi mất kết nối không phải “kết quả nghiệp vụ” của việc sửa địa chỉ. Có thể ném một **loại lỗi trung lập công nghệ** như `StoreUnavailable`, đã được adapter dịch từ driver. Application có thể chủ động biến loại lỗi **dự kiến xử lý được** thành `DEPENDENCY_UNAVAILABLE`; lỗi không biết vẫn để error boundary ngoài cùng xử lý.

Không bắt buộc mọi dự án dùng exception cho hạ tầng. Một hệ thống dùng `Result<T, E>` cho mọi đường đi cũng hợp lý. Quan trọng là **định nghĩa và thực thi nhất quán**; không để `Error & { sqlState: ... }` của driver lọt qua port.

### 3.3. Định nghĩa hậu điều kiện và nguồn gốc

| Hợp đồng | Điều caller được phép tin |
| --- | --- |
| `findInTenant` trả `null`. | Không tìm thấy record *trong phạm vi tenant*; không khẳng định ID không tồn tại trên toàn hệ thống. |
| `updateAddressIfVersion` trả `UPDATED`. | Cập nhật đúng record/tenant/version/status đã commit theo hợp đồng. |
| `updateAddressIfVersion` trả `CONFLICT`. | Không có cập nhật nào được cam kết cho yêu cầu này; trạng thái có thể đã thay đổi. |
| Adapter ném `StoreUnavailable`. | Không khẳng định thao tác chưa commit; có thể là kết quả chưa biết nếu timeout xảy ra sau commit. |
| Adapter ném `StoreMisconfigured`. | Vấn đề quyền/cấu hình của service, không suy ra actor nghiệp vụ bị cấm. |

**Chữ ký giống nhau chưa đủ.** Một fake trả `UPDATED` trước khi ghi xong hoặc một SQL adapter bắt mọi exception thành `CONFLICT` đều vi phạm **nghĩa của hợp đồng**.

## 4. Thiết kế tình huống xuyên suốt: sửa địa chỉ giao hàng

Để tập trung vào ranh giới lỗi, chúng ta dùng các **giả định giảng dạy**:

1. Đơn hàng thuộc một `tenantId` và một `customerId`; khách chỉ được sửa đơn của mình.
2. Actor phải được xác thực, có quyền `order:change-shipping-address` và tenant phù hợp.
3. Chỉ đơn `PLACED` chưa đóng gói mới được đổi địa chỉ. `PACKED`, `SHIPPED`, `CANCELLED` không cho sửa.
4. Địa chỉ gồm `countryCode = "VN"`, `provinceCode` và `line1` không rỗng. Đây là cấu trúc mẫu, không phải bộ quy tắc địa chỉ thực tế.
5. Client truyền `expectedVersion` lấy từ lần đọc trước. Nếu bản ghi đã thay đổi, thao tác phải trả `VERSION_CONFLICT` thay vì ghi đè ý định mới.
6. Mọi luồng sửa cùng một đơn đều sử dụng version tăng nguyên tử.
7. Không gọi hãng vận chuyển, không thu tiền và không phát email trong use case này.
8. Trạng thái lỗi trả về **không được chứa câu SQL, constraint name, connection string hoặc SDK response**.

Một hệ thống thật có thể hỗ trợ thay địa chỉ khi đơn đang đóng gói bằng quy trình phê duyệt riêng, hoặc có địa chỉ quốc tế; cần thay domain policy có chủ đích, không sửa SQL controller để lách invariant.

### 4.1. Các đường ra của use case

| Điều kiện | Kết quả application | Hành động khuyến nghị |
| --- | --- | --- |
| ID/địa chỉ/version sai cấu trúc. | `INVALID_INPUT` | Người dùng sửa input, không retry nguyên payload. |
| Actor đã xác thực nhưng thiếu quyền thao tác. | `FORBIDDEN` | Cấp quyền phù hợp; không gọi repository. |
| Không tìm thấy trong tenant, hoặc không đúng chủ. | `NOT_FOUND` | Không tiết lộ resource thuộc người khác. |
| Order status không phải `PLACED`. | `NOT_EDITABLE` | Không ghi; trình bày lý do theo policy UI. |
| Version client cũ hơn bản ghi. | `VERSION_CONFLICT` | Tải lại và yêu cầu người dùng xác nhận lại thay đổi. |
| Version khớp, DB cập nhật và commit. | `UPDATED` + version mới. | Hiển thị thành công. |
| DB mất kết nối hoặc sự cố tạm thời. | `DEPENDENCY_UNAVAILABLE` hoặc lỗi hạ tầng có tên. | Retry có giới hạn hoặc trả 503. |
| DB credential sai / row hỏng. | Lỗi nội bộ có tên; được outer handler che giấu. | Cảnh báo vận hành; không đổ lỗi người dùng. |

### 4.2. Vì sao cần version từ client?

Chỉ dùng version đọc từ repository ngay trong use case sẽ chống **race giữa lần đọc của use case và lần ghi**, nhưng không chống **stale intent từ UI** nếu đơn đã bị người khác sửa *trước khi* use case đọc. Vì vậy input chứa `expectedVersion` từ lần người dùng xem đơn trước đó.

Use case so phiên bản client với phiên bản hiện tại **trước khi thay đổi entity**; SQL adapter vẫn kiểm tra version nguyên tử **khi ghi**. Hai kiểm tra bảo vệ hai thời điểm khác nhau.

## 5. Domain: tách invariant khỏi mã lỗi database

Một entity nhỏ có thể bảo vệ trạng thái và dữ liệu địa chỉ:

~~~ts
// domain/order.ts
export type OrderStatus =
  | "PLACED" | "PACKED" | "SHIPPED" | "CANCELLED";

export type ShippingAddress = Readonly<{
  countryCode: "VN";
  provinceCode: string;
  line1: string;
}>;

export type OrderSnapshot = Readonly<{
  id: string;
  tenantId: string;
  customerId: string;
  status: OrderStatus;
  shippingAddress: ShippingAddress;
}>;

export class InvalidOrder extends Error {}
export class AddressNotEditable extends Error {}

function normalizedAddress(input: ShippingAddress): ShippingAddress {
  if (!input ||
      input.countryCode !== "VN" ||
      typeof input.provinceCode !== "string" ||
      !/^[0-9A-Za-z-]{2,20}$/.test(input.provinceCode) ||
      typeof input.line1 !== "string" ||
      !input.line1.trim() || input.line1.trim().length > 200) {
    throw new InvalidOrder("Địa chỉ nhận hàng không hợp lệ");
  }
  return Object.freeze({
    countryCode: "VN",
    provinceCode: input.provinceCode,
    line1: input.line1.trim(),
  });
}

export class Order {
  private constructor(
    public readonly id: string,
    public readonly tenantId: string,
    public readonly customerId: string,
    private state: OrderStatus,
    private address: ShippingAddress,
  ) {}

  static restore(snapshot: OrderSnapshot): Order {
    const nonempty = (v: unknown): v is string =>
      typeof v === "string" && v.trim().length > 0;
    const validStatuses: readonly OrderStatus[] =
      ["PLACED", "PACKED", "SHIPPED", "CANCELLED"];

    if (!snapshot ||
        !nonempty(snapshot.id) ||
        !nonempty(snapshot.tenantId) ||
        !nonempty(snapshot.customerId) ||
        !validStatuses.includes(snapshot.status)) {
      throw new InvalidOrder("Snapshot đơn hàng không hợp lệ");
    }
    return new Order(
      snapshot.id, snapshot.tenantId, snapshot.customerId,
      snapshot.status, normalizedAddress(snapshot.shippingAddress),
    );
  }

  get status(): OrderStatus {
    return this.state;
  }

  get shippingAddress(): ShippingAddress {
    return this.address;
  }

  changeShippingAddress(next: ShippingAddress): void {
    if (this.state !== "PLACED") throw new AddressNotEditable();
    this.address = normalizedAddress(next);
  }
}
~~~

**Lưu ý về logic miền:** `Order.changeShippingAddress()` không hỏi “driver có báo 23505 không?”. Nó chỉ biết trạng thái và invariant của đơn. `AddressNotEditable` là **lỗi miền** có thể dự kiến, không phải exception persistence. Application map nó thành `NOT_EDITABLE`.

Trong TypeScript, `Readonly` chỉ hạn chế thay đổi lúc biên dịch; `normalizedAddress` tạo object mới và `Object.freeze` nông là đủ cho ba trường primitive này. Với địa chỉ có nested object/array, cần sao chép có chủ đích.

## 6. Application: input/output DTO có ý nghĩa độc lập giao thức

~~~ts
// application/change-shipping-address-contract.ts
import type { ShippingAddress } from "../domain/order";

export type VerifiedActor = Readonly<{
  tenantId: string;
  customerId: string;
  permissions: readonly string[];
}>;

export type ChangeShippingAddressInput = Readonly<{
  orderId: string;
  expectedVersion: number;
  nextAddress: ShippingAddress;
  actor: VerifiedActor;
}>;

export type ChangeShippingAddressResult =
  | Readonly<{
      ok: true;
      orderId: string;
      outcome: "UPDATED";
      newVersion: number;
    }>
  | Readonly<{
      ok: false;
      code:
        | "INVALID_INPUT"
        | "FORBIDDEN"
        | "NOT_FOUND"
        | "NOT_EDITABLE"
        | "VERSION_CONFLICT"
        | "DEPENDENCY_UNAVAILABLE";
    }>;

export interface ChangeShippingAddressInputBoundary {
  execute(input: ChangeShippingAddressInput):
    Promise<ChangeShippingAddressResult>;
}
~~~

`VerifiedActor` là **hợp đồng nguồn tin cậy**. HTTP/CLI adapter phải xác minh actor qua middleware/SSO/service identity được cấp quyền. Client **không được tự khai** `permissions` hoặc `tenantId` trong body rồi được tin trực tiếp.

### 6.1. Lỗi application không phải HTTP status

`FORBIDDEN` không có nghĩa use case trả `res.status(403)`; đó là code thuộc application. Một HTTP adapter có thể map thành 403, CLI thành exit code và worker thành dead-letter/config alert. Application không import framework để quyết định transport.

### 6.2. Không bắt mọi exception domain thành 400

Địa chỉ không hợp lệ do input phải trở thành `INVALID_INPUT`; snapshot lưu trữ hỏng do ORM adapter đọc không nên âm thầm biến thành “người dùng nhập sai địa chỉ”. Cần phân biệt lỗi phát sinh từ dữ liệu **đến từ caller** và lỗi từ **bản ghi tồn tại**. Đặt vị trí parse/validate phù hợp giúp phân loại đúng nguồn lỗi.

## 7. Repository port: nhỏ, có cam kết rõ và không lộ driver

~~~ts
// application/shipping-address-repository.ts
import type { Order, ShippingAddress } from "../domain/order";

export type LoadedOrder = Readonly<{
  order: Order;
  version: number;
}>;

export type AddressChange = Readonly<{
  orderId: string;
  tenantId: string;
  customerId: string;
  expectedVersion: number;
  address: ShippingAddress;
}>;

export type AddressWriteOutcome =
  | Readonly<{ kind: "UPDATED"; newVersion: number }>
  | Readonly<{ kind: "CONFLICT" }>;

export interface ShippingAddressRepository {
  // Không đọc record ngoài tenant. Không tìm thấy trong tenant => null.
  findInTenant(
    orderId: string,
    tenantId: string,
  ): Promise<LoadedOrder | null>;

  // Chỉ ghi đúng order/tenant/customer/status/version, một cách nguyên tử.
  // UPDATED chỉ được trả khi cập nhật đã commit thành công.
  // CONFLICT bảo đảm yêu cầu này không commit cập nhật.
  updateAddressIfVersion(
    change: AddressChange,
  ): Promise<AddressWriteOutcome>;
}

// Abstractions thuộc application, KHÔNG chứa exception của driver.
export class StoreUnavailable extends Error {
  constructor() {
    super("Kho dữ liệu tạm thời không khả dụng");
  }
}

export class StoreMisconfigured extends Error {
  constructor() {
    super("Kho dữ liệu chưa được cấu hình đúng");
  }
}

export class CorruptStoredOrder extends Error {
  constructor() {
    super("Dữ liệu đơn hàng lưu trữ không hợp lệ");
  }
}

export class UnexpectedStoreFailure extends Error {
  constructor() {
    super("Sự cố lưu trữ không phân loại được");
  }
}
~~~

**Bốn điều cần giữ trong hợp đồng:**

1. `findInTenant` không bao giờ khẳng định “ID không tồn tại toàn hệ thống”; chỉ biết trong tenant được truy vấn. Nếu row tồn tại nhưng mapping hỏng, **ném lỗi**, không trả `null`.
2. `updateAddressIfVersion` chỉ cập nhật khi bản ghi vẫn đúng **tenant, customer, trạng thái và version**; không được ghi đè bản mới.
3. `UPDATED` phải đồng nghĩa với **đã commit**, không phải “đã gửi câu lệnh SQL và sẽ thử lưu”.
4. `StoreMisconfigured` là lỗi quyền tài khoản hạ tầng; use case/HTTP **không** được hiểu là `FORBIDDEN` của actor.

### 7.1. Vì sao không dùng một `save(order)` chung?

`save(order): Promise<void>` không nói rõ:

- Có kiểm tra version không?
- Có hạn chế tenant và customer không?
- Có ngăn ghi sau khi đơn thành `PACKED` không?
- Có commit trước khi resolve không?
- Khi không ghi được thì làm thế nào?

Một port theo nhu cầu `ChangeShippingAddress` mang tên `updateAddressIfVersion` thể hiện hậu điều kiện cụ thể. Không phải mọi phương thức repository đều cần tên dài, nhưng **bảo đảm quan trọng không được biến mất sau một CRUD interface mơ hồ**.

## 8. Interactor phân loại kết quả nghiệp vụ và một số lỗi dependency

~~~ts
// application/change-shipping-address.ts
import {
  AddressNotEditable, InvalidOrder,
} from "../domain/order";
import type {
  ChangeShippingAddressInput,
  ChangeShippingAddressResult,
  ChangeShippingAddressInputBoundary,
} from "./change-shipping-address-contract";
import {
  StoreUnavailable,
  type ShippingAddressRepository,
} from "./shipping-address-repository";

export class ChangeShippingAddress
  implements ChangeShippingAddressInputBoundary {

  constructor(
    private readonly orders: ShippingAddressRepository,
  ) {}

  async execute(
    input: ChangeShippingAddressInput,
  ): Promise<ChangeShippingAddressResult> {
    if (!input ||
        typeof input.orderId !== "string" || !input.orderId.trim() ||
        !Number.isSafeInteger(input.expectedVersion) ||
        (input.expectedVersion < 0 ||
         input.expectedVersion >= Number.MAX_SAFE_INTEGER) ||
        !input.actor ||
        typeof input.actor.tenantId !== "string" ||
        !input.actor.tenantId.trim() ||
        typeof input.actor.customerId !== "string" ||
        !input.actor.customerId.trim() ||
        !Array.isArray(input.actor.permissions)) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    if (!input.actor.permissions.includes("order:change-shipping-address")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    // Validate dữ liệu caller TRƯỚC khi gọi DB, không bỏ guard của domain.
    if (!input.nextAddress ||
        input.nextAddress.countryCode !== "VN" ||
        typeof input.nextAddress.provinceCode !== "string" ||
        !/^[0-9A-Za-z-]{2,20}$/.test(input.nextAddress.provinceCode) ||
        typeof input.nextAddress.line1 !== "string" ||
        !input.nextAddress.line1.trim() ||
        input.nextAddress.line1.trim().length > 200) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    try {
      const loaded = await this.orders.findInTenant(
        input.orderId, input.actor.tenantId,
      );

      if (loaded === null ||
          loaded.order.tenantId !== input.actor.tenantId ||
          loaded.order.customerId !== input.actor.customerId) {
        // Mask đối tượng ngoài phạm vi quyền, tránh lộ sự tồn tại.
        return { ok: false, code: "NOT_FOUND" };
      }

      if (loaded.version !== input.expectedVersion) {
        return { ok: false, code: "VERSION_CONFLICT" };
      }

      try {
        loaded.order.changeShippingAddress(input.nextAddress);
      } catch (error) {
        if (error instanceof AddressNotEditable) {
          return { ok: false, code: "NOT_EDITABLE" };
        }
        // InvalidOrder ở đây là lỗi invariant ngoài mong đợi,
        // vì input đã được validate; không che lỗi lập trình.
        throw error;
      }

      const write = await this.orders.updateAddressIfVersion({
        orderId: loaded.order.id,
        tenantId: loaded.order.tenantId,
        customerId: loaded.order.customerId,
        expectedVersion: loaded.version,
        address: loaded.order.shippingAddress,
      });
      if (write.kind === "CONFLICT") {
        return { ok: false, code: "VERSION_CONFLICT" };
      }
      return {
        ok: true,
        orderId: loaded.order.id,
        outcome: "UPDATED",
        newVersion: write.newVersion,
      };
    } catch (error) {
      if (error instanceof StoreUnavailable) {
        return { ok: false, code: "DEPENDENCY_UNAVAILABLE" };
      }
      // StoreMisconfigured, CorruptStoredOrder, UnexpectedStoreFailure:
      // outer error boundary xử lý, KHÔNG giả thành FORBIDDEN/NOT_FOUND.
      throw error;
    }
  }
}
~~~

**Vì sao use case không catch toàn bộ lỗi?** Một database credential sai, row corruption hoặc bug mapping không phải kết quả nghiệp vụ của khách đổi địa chỉ. Đổ tất cả về `INVALID_INPUT`/`NOT_FOUND` sẽ che sự cố vận hành, khiến monitoring bỏ lỡ vấn đề và thông báo sai nguyên nhân.

### 8.1. Không quên thứ tự kiểm tra

Luồng được thiết kế:

1. Kiểm tra shape và actor.
2. Kiểm tra quyền dùng use case.
3. Kiểm tra dữ liệu địa chỉ caller.
4. Đọc record trong tenant.
5. Kiểm tra owner, rồi version client.
6. Yêu cầu domain đổi địa chỉ theo trạng thái.
7. Ghi nguyên tử với tenant/owner/version/status.
8. Trả kết quả chỉ sau khi adapter cam kết đã commit.

Trong hệ thống thật, thứ tự kiểm tra và mã lỗi có thể phải điều chỉnh để không để lộ tài nguyên, đặc biệt khi có nhiều vai trò. Ví dụ ở đây chọn **không tiết lộ sự tồn tại của đơn thuộc người khác** và chỉ công bố `NOT_EDITABLE` sau khi đã xác nhận chủ.

### 8.2. Kiểm tra quyền không thay thế điều kiện SQL

Một đối thủ không được phép sửa đơn người khác, nhưng một lỗi mapping hoặc request cạnh tranh vẫn có thể xảy ra. `updateAddressIfVersion` phải đặt điều kiện `tenant_id` và `customer_id` trong SQL, không chỉ dùng `id`; domain/application bảo vệ luật, database adapter bảo vệ tính nguyên tử và giới hạn truy cập ở thời điểm ghi.

## 9. Adapter SQL: chuyển row và exception tại đúng ranh giới

SQL driver có thể trả row với kiểu `unknown`, epoch là `Date`, version là số hoặc string, hoặc ném error theo mã riêng. Adapter chịu trách nhiệm xác thực representation và chuyển sang `Order` thuộc domain, **không trả thẳng row/ORM proxy**.

### 9.1. Giao diện driver chỉ tồn tại bên trong infrastructure

~~~ts
// infrastructure/sql/sql-shipping-address-repository.ts
import { Order, InvalidOrder } from "../../domain/order";
import type { ShippingAddress } from "../../domain/order";
import type { OrderStatus } from "../../domain/order";
import type {
  ShippingAddressRepository,
  LoadedOrder, AddressChange, AddressWriteOutcome,
} from "../../application/shipping-address-repository";
import {
  StoreUnavailable, StoreMisconfigured,
  CorruptStoredOrder, UnexpectedStoreFailure,
} from "../../application/shipping-address-repository";

type SqlOrderRow = Readonly<{
  id: unknown;
  tenant_id: unknown;
  customer_id: unknown;
  status: unknown;
  country_code: unknown;
  province_code: unknown;
  address_line_1: unknown;
  version: unknown;
}>;

// Adapter-private abstraction; application KHÔNG thấy SqlDriver.
interface SqlDriver {
  findOrderInTenant(
    id: string, tenantId: string,
  ): Promise<SqlOrderRow | null>;
  updateAddressAtomically(
    change: AddressChange,
  ): Promise<0 | 1>; // 1 => COMMIT thành công.
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function driverCode(error: unknown): string | null {
  if (!isRecord(error)) return null;
  return typeof error.code === "string" ? error.code : null;
}

function translateDbFailure(error: unknown): Error {
  // Ví dụ cho PostgreSQL SQLSTATE, không áp dụng máy móc mọi driver.
  const code = driverCode(error);
  if (code === "08001" || code === "08006" ||
      code === "57P01" || code === "40001" ||
      code === "40P01") {
    return new StoreUnavailable();
  }
  if (code === "42501" || code === "28P01") {
    return new StoreMisconfigured();
  }
  return new UnexpectedStoreFailure();
}

function textValue(value: unknown): string {
  if (typeof value !== "string" || !value.trim()) {
    throw new CorruptStoredOrder();
  }
  return value;
}

function orderStatus(value: unknown): OrderStatus {
  if (value !== "PLACED" && value !== "PACKED" &&
      value !== "SHIPPED" && value !== "CANCELLED") {
    throw new CorruptStoredOrder();
  }
  return value;
}

function countryCode(value: unknown): "VN" {
  if (value !== "VN") throw new CorruptStoredOrder();
  return value;
}

function mapRow(row: SqlOrderRow): LoadedOrder {
  if (typeof row.version !== "number" ||
      !Number.isSafeInteger(row.version) ||
      row.version < 0 || row.version >= Number.MAX_SAFE_INTEGER) {
    throw new CorruptStoredOrder();
  }
  const address: ShippingAddress = {
    countryCode: countryCode(row.country_code),
    provinceCode: textValue(row.province_code),
    line1: textValue(row.address_line_1),
  };

  try {
    return {
      order: Order.restore({
        id: textValue(row.id),
        tenantId: textValue(row.tenant_id),
        customerId: textValue(row.customer_id),
        status: orderStatus(row.status),
        shippingAddress: address,
      }),
      version: row.version,
    };
  } catch (error) {
    if (error instanceof InvalidOrder) throw new CorruptStoredOrder();
    throw error;
  }
}

export class SqlShippingAddressRepository
  implements ShippingAddressRepository {

  constructor(private readonly db: SqlDriver) {}

  async findInTenant(
    orderId: string, tenantId: string,
  ): Promise<LoadedOrder | null> {
    let row: SqlOrderRow | null;
    try {
      row = await this.db.findOrderInTenant(orderId, tenantId);
    } catch (error) {
      throw translateDbFailure(error);
    }
    // null = không tìm thấy trong tenant; row lỗi = dữ liệu hỏng.
    return row === null ? null : mapRow(row);
  }

  async updateAddressIfVersion(
    change: AddressChange,
  ): Promise<AddressWriteOutcome> {
    let affected: 0 | 1;
    try {
      affected = await this.db.updateAddressAtomically(change);
    } catch (error) {
      throw translateDbFailure(error);
    }
    if (affected === 1) {
      return { kind: "UPDATED", newVersion: change.expectedVersion + 1 };
    }
    if (affected === 0) return { kind: "CONFLICT" };
    throw new UnexpectedStoreFailure();
  }
}
~~~

**Lưu ý:** `orderStatus()` và `countryCode()` kiểm tra giá trị **tại runtime**, không dùng ép kiểu `as` để hợp thức hóa dữ liệu ngoại lai. `Order.restore()` kiểm tra bất biến thêm một lần; nếu dữ liệu đã lưu vẫn không hợp lệ, adapter chuyển lỗi domain thành `CorruptStoredOrder`.

`translateDbFailure()` ở đây chỉ dùng một tập mã giả định dành cho **PostgreSQL**; một ORM có thể bọc SQLSTATE ở `error.original.code`, một DBMS khác dùng mã khác. Adapter cần căn cứ **API driver thực tế**, không copy bảng mã này sang mọi thư viện. Không có bất kỳ `PrismaError`/`PgError` nào trong interface application.

### 9.2. Vì sao catch I/O và mapping riêng?

Lời gọi `db.findOrderInTenant()` có thể thất bại vì mạng hoặc permission. `mapRow()` có thể thất bại vì dữ liệu bị hỏng. Nếu catch tất cả rồi trả `null`, hệ thống sẽ giấu cả hai loại lỗi thành “không tìm thấy”.

Thiết kế ở trên chỉ bắt và dịch **driver exception** quanh từng lời gọi I/O. Sau đó parse dữ liệu riêng và ném `CorruptStoredOrder` nếu không thể khôi phục entity.

### 9.3. Không dùng message matching làm cơ chế chính

~~~ts
// Sai: message có thể đổi theo ngôn ngữ/version/driver.
if (String(error).includes("permission denied")) {
  return { kind: "FORBIDDEN" };
}
if (String(error).includes("duplicate key")) {
  return { kind: "CONFLICT" };
}
~~~

Mã trạng thái có tài liệu, tên constraint xác định và ngữ nghĩa của thao tác là các tín hiệu tốt hơn. Với **mã không nhận diện được**, đừng gán đại `CONFLICT`; ném lỗi ứng dụng/hạ tầng không công bố chi tiết, log nội bộ có redaction và giám sát.

## 10. Cập nhật có điều kiện: không tìm thấy và xung đột không đồng nghĩa

Giả sử bảng `orders` lưu `id`, `tenant_id`, `customer_id`, `status`, `version` và các cột địa chỉ. Một câu cập nhật minh họa:

~~~sql
UPDATE orders
SET country_code = :countryCode,
    province_code = :provinceCode,
    address_line_1 = :line1,
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND customer_id = :customerId
  AND status = 'PLACED'
  AND version = :expectedVersion;
~~~

**Điều kiện của port:** driver phải trả số hàng cập nhật sau khi transaction đã commit thành công, theo phương thức database hỗ trợ. Nếu dùng transaction explicit, `updateAddressAtomically` không được resolve như `1` trước khi commit.

| Kết quả SQL | Ý nghĩa ở port | Tại sao |
| --- | --- | --- |
| Một hàng được sửa và commit. | `UPDATED`. | Record còn đúng tenant, owner, status và version. |
| Không có hàng nào khớp. | `CONFLICT` cho đường ghi sau một lần load. | Row có thể đã đổi version/status/bị xóa; không đoán chi tiết bằng row count. |
| Lỗi kết nối/timeout. | `StoreUnavailable`. | Không biết chắc lệnh đã commit hay chưa; cần đánh giá khi retry. |
| Driver báo thiếu quyền bảng. | `StoreMisconfigured`. | Đây là quyền của tài khoản ứng dụng tới DB, không phải actor. |
| Số hàng sửa lớn hơn 1. | Lỗi vi phạm contract. | Điều kiện ID phải xác định duy nhất bản ghi. |

### 10.1. Hai kiểm tra version khác nhau

Giả sử:

1. Người dùng đọc đơn version `7` và chuẩn bị địa chỉ mới.
2. Người khác sửa đơn thành version `8`.
3. Người dùng gửi `expectedVersion = 7`.
4. Use case đọc version `8` và trả `VERSION_CONFLICT` ngay, không sửa domain.

Hoặc:

1. Use case đọc version `7`, client cũng có `7`.
2. Một worker cập nhật đơn thành `8` trước lệnh ghi.
3. SQL `WHERE version = 7` không khớp; adapter trả `CONFLICT`.
4. Use case trả `VERSION_CONFLICT`, không báo “đã cập nhật”.

Hai cơ chế bổ trợ nhau: kiểm tra trong use case xử lý **stale client intent**, điều kiện SQL bảo vệ **race ngay lúc ghi**.

### 10.2. Vì sao không tự ánh xạ mọi `0 affected rows` thành `NOT_FOUND`?

`0` có thể do order bị đóng gói, version khác, owner/tenant khác, hoặc bản ghi bị xóa. Sau khi đã load thành công, an toàn và nhất quán nhất thường là trả **CONFLICT** rồi cho caller đọc lại. Nếu sản phẩm muốn phân biệt `NOT_FOUND` sau xóa, cần một **lần đọc lại có tenant/authorization** và hiểu rằng trạng thái có thể tiếp tục thay đổi giữa các truy vấn.

Không nên nới `WHERE` để “đảm bảo UPDATE được một hàng”: làm vậy có thể vượt qua authorization hoặc ghi đè trạng thái mới.

### 10.3. Thành công không có nghĩa vừa phát lệnh

Nếu driver trả `rowsAffected = 1` nhưng transaction rollback sau đó, repository **không được** trả `UPDATED`. Cần chờ commit. Ngược lại, nếu commit thành công nhưng kết nối mất trước khi client nhận ACK, caller có thể thấy `StoreUnavailable` dù dữ liệu đã thay đổi.

Đây là lý do retry cần hiểu **trạng thái chưa chắc chắn** thay vì khẳng định “lỗi mạng tức là chưa ghi”. Với thay đổi địa chỉ, có thể đọc lại order/version để đối soát; với tác động tài chính hoặc sự kiện bên ngoài, cần idempotency key và transaction/outbox phù hợp.

## 11. Ánh xạ mã lỗi database: không gộp tất cả thành CONFLICT

Một adapter có thể căn cứ mã lỗi được **driver công bố và tài liệu hóa**, nhưng mỗi mã chỉ có ý nghĩa trong **ngữ cảnh của thao tác**. Ví dụ mã SQLSTATE của PostgreSQL:

| Mã ví dụ | Ý nghĩa kỹ thuật thường gặp | Cách xử lý trong adapter |
| --- | --- | --- |
| `23505` | Vi phạm unique constraint. | Chỉ map thành business conflict khi **đúng constraint đã biết** và thao tác yêu cầu tính duy nhất ấy. |
| `23503` | Vi phạm foreign key. | Không tự coi là `NOT_FOUND`; có thể là integrity fault hoặc conflict có nghĩa nếu hợp đồng đã xác định. |
| `40001` | Serialization failure. | Sự cố tranh chấp transaction; có thể retry **toàn transaction** có giới hạn khi an toàn. |
| `40P01` | Deadlock detected. | Retry có backoff nếu thao tác phù hợp; không giả thành stale client version. |
| `08001`, `08006` | Sự cố thiết lập/kết nối. | `StoreUnavailable`, cần đánh giá trạng thái commit chưa chắc chắn. |
| `42501` | Insufficient privilege của kết nối DB. | `StoreMisconfigured`/fault; **không trả FORBIDDEN của actor**. |
| `28P01` | Xác thực DB thất bại. | `StoreMisconfigured`; cảnh báo cấu hình/credential. |
| Mã không biết | Không đủ dữ liệu để suy ra nghiệp vụ. | `UnexpectedStoreFailure`; log nội bộ có kiểm soát. |

**Bảng này là ví dụ**, không phải hợp đồng chung cho mọi database. ORM có thể bọc mã lỗi theo loại riêng; SQL Server, MySQL hoặc các hệ thống NoSQL có tập mã và ngữ nghĩa khác. Adapter cần kiểm thử theo **driver và phiên bản thực tế**.

### 11.1. Vi phạm unique constraint không tự động là cùng một conflict

Giả sử một use case tạo mã xác nhận ngoài hệ thống có ràng buộc unique `orders_external_reference_key`. Khi `23505` xảy ra:

~~~ts
function classifyUniqueViolation(
  code: string,
  constraint: string | null,
): "REFERENCE_TAKEN" | "UNEXPECTED" {
  if (code === "23505" &&
      constraint === "orders_external_reference_key") {
    return "REFERENCE_TAKEN";
  }
  return "UNEXPECTED";
}
~~~

Mã `REFERENCE_TAKEN` có thể thuộc contract của **use case cấp tham chiếu** vì đó là một kết quả có ý nghĩa với caller. Nhưng `23505` từ constraint của bảng audit/outbox hoặc một index kỹ thuật không liên quan **không được map** thành “mã tham chiếu trùng”. Nó là lỗi nội bộ cần điều tra.

**Không đưa tên constraint vào API public**: tên bảng/index là chi tiết schema. Phép so sánh constraint chỉ xuất hiện trong adapter.

### 11.2. Có nên retry serialization failure ngay trong repository?

Chỉ khi adapter sở hữu **toàn bộ transaction cần chạy lại** và các bước có thể được lặp an toàn. Nếu một transaction chứa việc tạo ID ngẫu nhiên, gửi event ra mạng hoặc side effect không có idempotency, retry một lệnh riêng lẻ có thể làm sai kết quả.

Ứng dụng có thể định nghĩa một policy retry cho `StoreUnavailable` hoặc một loại lỗi tạm thời chi tiết hơn. Cần có:

- Số lần thử tối đa, backoff và jitter.
- Deadline/timeout tổng của request.
- Cơ chế hủy khi client ngắt kết nối nếu phù hợp.
- Điều kiện idempotency và chiến lược đối soát sau kết quả không chắc chắn.
- Metrics phân biệt retry thành công, retry hết lượt và lỗi cấu hình.

Không retry `StoreMisconfigured` chỉ vì nó “cũng là exception”: permission hay credential sai thường không tự hết sau vài mili-giây.

## 12. Gateway bên ngoài: cùng nguyên tắc, ngữ nghĩa khác SQL

Không chỉ repository SQL mới có lỗi. **Gateway** gọi API đối tác, payment provider hoặc carrier SDK cũng cần tách **mã nhà cung cấp** khỏi **ngữ nghĩa ứng dụng**.

Ví dụ độc lập: use case kiểm tra một khu vực giao hàng có được hãng vận chuyển hỗ trợ không. Application chỉ cần:

~~~ts
// application/carrier-serviceability-port.ts
export type ServiceabilityRequest = Readonly<{
  provinceCode: string;
  service: "STANDARD" | "EXPRESS";
}>;

export type Serviceability =
  | Readonly<{ kind: "SUPPORTED" }>
  | Readonly<{ kind: "UNSUPPORTED" }>;

export interface CarrierServiceabilityGateway {
  check(input: ServiceabilityRequest): Promise<Serviceability>;
}

export class CarrierUnavailable extends Error {}
export class CarrierMisconfigured extends Error {}
export class InvalidCarrierReply extends Error {}
~~~

Ứng dụng cần biết hãng **có/không phục vụ**; nó không cần HTTP status, raw JSON, SDK error class hoặc header vendor. Port không hứa đặt chỗ, mua vận đơn hoặc bảo đảm còn công suất ở thời điểm thanh toán.

### 12.1. Mỗi mã nhà cung cấp phải được diễn giải theo tài liệu

Giả sử API đối tác **được đặc tả riêng cho ví dụ** như sau:

| Provider response | Ngữ nghĩa vendor giả định | Cách chuyển ở gateway |
| --- | --- | --- |
| HTTP 200 + `available: true`. | Dịch vụ hỗ trợ. | `SUPPORTED`. |
| HTTP 200 + `available: false`. | Dịch vụ không hỗ trợ. | `UNSUPPORTED`. |
| HTTP 404 + `code: "AREA_UNSUPPORTED"`. | Đối tác đặc tả mã riêng này cho vùng không hỗ trợ. | `UNSUPPORTED`. |
| HTTP 404 nhưng body lạ. | Không rõ do URL sai, endpoint không có hay vùng không hỗ trợ. | `InvalidCarrierReply` hoặc fault cấu hình; **không suy diễn**. |
| HTTP 409 + `code: "CAPACITY_CHANGED"`. | Khả năng cung cấp đang thay đổi. | Lỗi/nhánh app được thiết kế rõ; không giả `UNSUPPORTED`. |
| HTTP 401/403. | API key/service account không được đối tác chấp nhận. | `CarrierMisconfigured`, **không phải FORBIDDEN của khách**. |
| HTTP 429/503, timeout. | Rate limit hoặc dịch vụ tạm không khả dụng. | `CarrierUnavailable`; retry có giới hạn. |
| JSON sai kiểu hoặc currency khác hợp đồng. | Dữ liệu không đáp ứng protocol. | `InvalidCarrierReply`; theo dõi tích hợp. |

**HTTP 404 của nhà cung cấp không tự động là HTTP 404 cho khách của chúng ta.** Nó chỉ có thể trở thành `UNSUPPORTED` khi API vendor thật sự định nghĩa ý nghĩa ấy. Tương tự, `409` vendor có thể là “quote hết hạn”, “hạn mức đối tác” hoặc “xung đột reservation”, không nhất thiết là stale client version.

### 12.2. Ví dụ adapter chuyển response vendor

~~~ts
// infrastructure/carrier/carrier-serviceability-adapter.ts
import type {
  CarrierServiceabilityGateway,
  ServiceabilityRequest, Serviceability,
} from "../../application/carrier-serviceability-port";
import {
  CarrierUnavailable, CarrierMisconfigured, InvalidCarrierReply,
} from "../../application/carrier-serviceability-port";

// API giả định; kiểu response ngoài được giữ trong infrastructure.
type VendorReply = Readonly<{
  statusCode: number;
  body: unknown;
}>;
interface VendorClient {
  checkArea(input: {
    province_code: string;
    service_code: "STD" | "EXP";
  }): Promise<VendorReply>;
}

function objectBody(value: unknown): Record<string, unknown> {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new InvalidCarrierReply("Cấu trúc response không đúng hợp đồng");
  }
  return value as Record<string, unknown>;
}

export class CarrierServiceabilityAdapter
  implements CarrierServiceabilityGateway {

  constructor(private readonly vendor: VendorClient) {}

  async check(input: ServiceabilityRequest):
    Promise<Serviceability> {
    if (!input ||
        typeof input.provinceCode !== "string" ||
        !input.provinceCode.trim() ||
        (input.service !== "STANDARD" && input.service !== "EXPRESS")) {
      throw new TypeError("Yêu cầu gọi carrier port không hợp lệ");
    }
    const serviceCode = input.service === "EXPRESS" ? "EXP" : "STD";
    let reply: VendorReply;

    try {
      reply = await this.vendor.checkArea({
        province_code: input.provinceCode,
        service_code: serviceCode,
      });
    } catch {
      // Trong production cần phân loại thêm credential/config và timeout
      // từ exception SDK; không gửi raw exception ra application.
      throw new CarrierUnavailable("Carrier tạm không thể gọi");
    }

    if (!reply || !Number.isInteger(reply.statusCode)) {
      throw new InvalidCarrierReply("Trạng thái carrier không hợp lệ");
    }
    if (reply.statusCode === 401 || reply.statusCode === 403) {
      throw new CarrierMisconfigured("Credential tích hợp không hợp lệ");
    }
    if (reply.statusCode === 429 || reply.statusCode === 503) {
      throw new CarrierUnavailable("Carrier tạm không khả dụng");
    }

    const body = objectBody(reply.body);
    if (reply.statusCode === 200) {
      if (body.available === true) return { kind: "SUPPORTED" };
      if (body.available === false) return { kind: "UNSUPPORTED" };
      throw new InvalidCarrierReply("Thiếu available hợp lệ");
    }
    if (reply.statusCode === 404 &&
        body.code === "AREA_UNSUPPORTED") {
      return { kind: "UNSUPPORTED" };
    }
    // 409 hoặc 404 không khớp code cần hợp đồng riêng;
    // không suy diễn thành business conflict.
    throw new InvalidCarrierReply("Trạng thái carrier chưa hỗ trợ");
  }
}
~~~

Đây là **schema đối tác giả định** cho bài học. Adapter thật phải kiểm tra version, mã lỗi SDK, định dạng input, số lần retry, timeout và error body theo tài liệu chính thức của nhà cung cấp. Ví dụ không coi mọi exception SDK là credential fault: chỉ phản hồi 401/403 đã được quan sát mới được phân loại như vậy; lỗi gọi mạng trong `catch` được đơn giản hóa thành unavailable.

### 12.3. Không để SDK quyết định ngôn ngữ lỗi của sản phẩm

Không nên trả `vendorReply.body.message` trực tiếp cho khách: nó có thể viết bằng ngôn ngữ khác, chứa ID nội bộ, đường dẫn endpoint, số tham chiếu hoặc mô tả hệ thống. Gateway nên chuyển thành code nội bộ, application quyết định outcome, presenter chọn thông báo theo ngôn ngữ người xem.

## 13. HTTP adapter: ánh xạ mã ứng dụng, không giải mã driver

Controller nhận input HTTP đã parse, actor từ middleware xác thực và một `ChangeShippingAddressInputBoundary`. Nó không cần biết SQLSTATE hay loại exception của ORM.

~~~ts
// infrastructure/http/change-address-route.ts (minh họa)
import type { ShippingAddress } from "../../domain/order";
import type {
  ChangeShippingAddressInputBoundary,
} from "../../application/change-shipping-address-contract";

function isAddress(value: unknown): value is ShippingAddress {
  if (!value || typeof value !== "object" ||
      Array.isArray(value)) return false;
  const a = value as Record<string, unknown>;
  return a.countryCode === "VN" &&
    typeof a.provinceCode === "string" &&
    typeof a.line1 === "string";
}

export function registerChangeAddressRoute(
  router: Router,
  useCase: ChangeShippingAddressInputBoundary,
): void {
  router.put(
    "/orders/:orderId/shipping-address",
    requireVerifiedCustomer,
    async (req, res, next) => {
      try {
        const body: unknown = req.body;
        if (!body || typeof body !== "object" ||
            Array.isArray(body)) {
          res.status(400).json({ code: "INVALID_INPUT" });
          return;
        }
        const input = body as Record<string, unknown>;
        if (!isAddress(input.nextAddress) ||
            typeof input.expectedVersion !== "number") {
          res.status(400).json({ code: "INVALID_INPUT" });
          return;
        }

        const result = await useCase.execute({
          orderId: req.params.orderId,
          expectedVersion: input.expectedVersion,
          nextAddress: input.nextAddress,
          actor: {
            tenantId: req.auth.tenantId,
            customerId: req.auth.customerId,
            permissions: req.auth.permissions,
          },
        });

        if (result.ok) {
          res.status(200).json({
            orderId: result.orderId,
            outcome: result.outcome,
            version: result.newVersion,
          });
          return;
        }

        const statusByCode = {
          INVALID_INPUT: 400,
          FORBIDDEN: 403,
          NOT_FOUND: 404,
          NOT_EDITABLE: 409,
          VERSION_CONFLICT: 409,
          DEPENDENCY_UNAVAILABLE: 503,
        } as const;

        res.status(statusByCode[result.code]).json({
          code: result.code,
          requestId: req.requestId, // ID đã cấp ở middleware, không PII.
        });
      } catch (error) {
        // StoreMisconfigured/CorruptStoredOrder/UnexpectedStoreFailure:
        // Error handler log nội bộ có kiểm soát và trả thông điệp chung.
        next(error);
      }
    },
  );
}
~~~

`Router`, `requireVerifiedCustomer`, `req.auth` và `req.requestId` là thành phần giả định của HTTP framework/middleware. **Chỉ kiểm tra hình dạng** ở adapter; application/domain vẫn validate invariant. HTTP không được nhận `req.body.tenantId` hoặc `req.body.permissions` làm nguồn quyền.

### 13.1. Phân biệt thông điệp người dùng và mã lỗi

Một presenter có thể chuyển:

| Application code | HTTP status ví dụ | Thông điệp thân thiện (vi-VN) |
| --- | --- | --- |
| `INVALID_INPUT` | 400 | “Địa chỉ hoặc phiên bản gửi lên chưa hợp lệ.” |
| `FORBIDDEN` | 403 | “Bạn không có quyền thực hiện thao tác này.” |
| `NOT_FOUND` | 404 | “Không tìm thấy đơn phù hợp.” |
| `NOT_EDITABLE` | 409 | “Đơn đã qua giai đoạn cho phép sửa địa chỉ.” |
| `VERSION_CONFLICT` | 409 | “Đơn đã thay đổi. Vui lòng tải lại và kiểm tra thông tin.” |
| `DEPENDENCY_UNAVAILABLE` | 503 | “Dịch vụ tạm thời không thể xử lý yêu cầu.” |

Thông điệp này không chứa SQLSTATE, tên bảng, constraint, địa chỉ DB, token hay nội dung raw của SDK. HTTP status có thể thay đổi theo hợp đồng API đã công bố; **code ứng dụng và ý nghĩa** vẫn phải được định nghĩa nhất quán.

### 13.2. Error handler cho lỗi ngoài dự kiến

Outer error handler nên:

1. Ghi một **correlation/request ID** để truy vết.
2. Phân loại `StoreMisconfigured` và `CorruptStoredOrder` thành sự cố cần cảnh báo phù hợp.
3. Ghi log an toàn, có redaction; không đưa credential hoặc query parameter nhạy cảm vào response.
4. Trả lỗi máy đọc chung, ví dụ HTTP 500 với `code: "INTERNAL_ERROR"`; trường hợp thực sự tạm không khả dụng có thể dùng 503.
5. Không bắt exception bất ngờ thành 403, 404 hoặc 409 chỉ vì message chứa chữ tương tự.

Không có yêu cầu nào buộc application định nghĩa một union gồm **mọi lỗi lập trình có thể xảy ra**. Trường hợp bất thường phải được quan sát và điều tra, không bị che bởi một “success-shaped error”.

## 14. CLI và worker: cùng ngữ nghĩa, cách phản ứng khác

Use case có thể được gọi từ CLI quản trị hoặc background job, không phải chỉ từ HTTP.

| Result | HTTP | CLI | Worker |
| --- | --- | --- | --- |
| `UPDATED` | 200, kèm version mới. | Exit 0, báo thành công. | ACK job. |
| `NOT_FOUND` | 404 hoặc policy mask. | Báo ID không có trong phạm vi quyền. | Có thể ACK job lỗi thời, tùy mục tiêu. |
| `FORBIDDEN` | 403. | Báo quyền không hợp lệ. | Báo lỗi cấu hình identity, thường không retry mù quáng. |
| `NOT_EDITABLE` | 409. | Báo trạng thái không cho sửa. | ACK/DLQ theo yêu cầu tác vụ, không cố vượt invariant. |
| `VERSION_CONFLICT` | 409, yêu cầu tải lại. | Tải lại và xin người dùng xác nhận. | Re-read/re-evaluate với giới hạn, không ghi đè. |
| `DEPENDENCY_UNAVAILABLE` | 503, cân nhắc Retry-After. | Exit code tạm lỗi. | Retry có backoff, giới hạn và idempotency. |
| `StoreMisconfigured` hoặc unexpected exception. | Lỗi nội bộ được che. | Báo vận hành, không in raw credential. | Alert/DLQ phù hợp, không retry vô hạn. |

Trong môi trường CLI, exit code là quy ước của công cụ, không phải mã nghiệp vụ tự nhiên. Worker cần hiểu **delivery semantics**: job có thể đến nhiều lần, service có thể chết sau commit, và thời gian chờ retry không đồng nghĩa trạng thái chưa thay đổi.

### 14.1. `CONFLICT` không có nghĩa “retry ngay bằng cùng dữ liệu”

Nếu khách sửa địa chỉ dựa trên version `7` nhưng order đã thành version `8`, retry cùng `expectedVersion = 7` mãi mãi sẽ tiếp tục conflict. Cần **đọc lại dữ liệu**, so sánh thay đổi, có thể xin xác nhận mới của người dùng.

Với background task, có thể có chính sách merge/idempotency riêng, nhưng không được đổi input sang version mới một cách âm thầm nếu điều đó làm mất ý định hoặc quyền của người dùng.

### 14.2. Timeout sau commit là kết quả chưa chắc chắn

Một retry khi client không biết lệnh đầu đã commit phải phân biệt:

- Đọc lại thấy địa chỉ đúng và version đã tăng: có thể coi trạng thái mục tiêu đã đạt, nhưng cần xác minh đúng semantics và không có tác động phụ trùng.
- Đọc lại thấy địa chỉ khác: cần xử lý conflict hoặc yêu cầu người dùng xác nhận lại.
- Không đọc lại được: trả unavailable và tiếp tục giám sát/đối soát.

Với thao tác có phát sự kiện hoặc thanh toán, chỉ so sánh vài field có thể không đủ; cần idempotency key, outbox hoặc transaction phù hợp với cam kết doanh nghiệp.

## 15. Bảo mật: không tiết lộ sự tồn tại, hạ tầng hoặc thông tin cá nhân

### 15.1. `NOT_FOUND` có thể là kết quả được cố ý che giấu

Một actor hỏi đơn `ORDER-B` thuộc người khác. Use case trả `NOT_FOUND` giống trường hợp ID hoàn toàn không tồn tại, thay vì “đơn có thật nhưng bạn không được xem”. Cách này hạn chế **resource enumeration** và tránh tiết lộ quan hệ sở hữu.

Ngược lại, actor đã xác thực nhưng thiếu quyền thao tác chung `order:change-shipping-address` có thể nhận `FORBIDDEN` trước khi repository được gọi. Đây là **khác biệt chính sách có chủ đích**: thiếu capability khác với tài nguyên ngoài phạm vi xem.

Không có quy tắc bắt buộc mọi API phải chọn 404 thay 403 cho mọi trường hợp. Quyết định phụ thuộc mô hình quyền, yêu cầu audit và rủi ro lộ tài nguyên. Điều quan trọng là **định nghĩa và kiểm thử**, không để thông điệp SQL vô tình quyết định.

### 15.2. Phòng vệ tenant ở nhiều lớp

- HTTP adapter lấy tenant/actor từ nguồn xác thực, không từ body tự khai.
- Use case kiểm tra tenant và owner từ entity đã tải.
- Repository có bộ lọc tenant ngay trong `SELECT`.
- SQL `UPDATE` kiểm tra tenant/customer/version/status ở thời điểm ghi.
- Nếu database có row-level security (RLS), chính sách ấy có thể bổ trợ, nhưng phải hiểu quyền của service account và hợp đồng adapter.

RLS có thể khiến truy vấn không thấy row hoặc từ chối truy vấn theo chính sách. Một lỗi DB `42501` của **tài khoản kết nối** không được tùy tiện biến thành “khách này thiếu quyền”; khi RLS có semantics cụ thể cần thiết kế adapter và contract nhất quán.

### 15.3. Raw exception có thể làm lộ nhiều hơn SQL text

Nội dung không nên đưa vào public response hoặc log không kiểm soát:

- Connection URI, hostname/database name, username và schema.
- SQL text/parameters chứa địa chỉ, email, token hoặc PII.
- Constraint/index name phản ánh thiết kế database.
- Raw provider request/response, API key hoặc mã tham chiếu bên ngoài.
- Stack trace, file path và phiên bản framework/driver chi tiết.

Nên có **mã lỗi ứng dụng ổn định**, correlation ID và log nội bộ có redaction/retention phù hợp. Nếu cần giữ `cause` gốc để debug, chỉ giữ trong hệ thống quan sát đáng tin cậy, không serialize đối tượng exception sang client.

### 15.4. Logging phải không tạo ra một đường rò rỉ mới

Thay vì:

~~~ts
// Không nên log nguyên object chứa SQL params và PII.
logger.error({ error, input, orderRow });
~~~

Ưu tiên:

~~~ts
// Mã minh họa: có request ID và mã lớp lỗi, không lộ payload.
logger.error({
  requestId: trustedRequestId,
  component: "SqlShippingAddressRepository",
  failureCode: "STORE_UNAVAILABLE",
  operation: "updateAddressIfVersion",
});
~~~

Nếu tổ chức cần thêm diagnostic, hãy dùng redaction/allowlist và quyền truy cập log. Không mặc định lưu cả địa chỉ giao hàng hoặc query parameter.

## 16. Kiểm thử domain và use case không cần database

Ở mức domain, cần chứng minh các chuyển trạng thái:

~~~ts
// domain/order.test.ts — phác thảo với node:assert
import { strict as assert } from "node:assert";
import { Order, AddressNotEditable } from "./order";

const base = {
  id: "ORD-7",
  tenantId: "TENANT-1",
  customerId: "CUSTOMER-1",
  shippingAddress: {
    countryCode: "VN" as const,
    provinceCode: "79",
    line1: "Địa chỉ cũ",
  },
};

const placed = Order.restore({ ...base, status: "PLACED" });
placed.changeShippingAddress({
  countryCode: "VN", provinceCode: "79", line1: "Địa chỉ mới",
});
assert.equal(placed.shippingAddress.line1, "Địa chỉ mới");

const packed = Order.restore({ ...base, status: "PACKED" });
assert.throws(() => packed.changeShippingAddress({
  countryCode: "VN", provinceCode: "79", line1: "Địa chỉ mới",
}), AddressNotEditable);
assert.equal(packed.shippingAddress.line1, "Địa chỉ cũ");
~~~

Domain test không biết 404, 409, SQLSTATE, Prisma hay PostgreSQL. Những điều ấy không thay đổi tính hợp lệ của phép chuyển trạng thái.

### 16.1. Fake repository cho use case

~~~ts
// application/change-shipping-address.test.ts (minh họa)
import { strict as assert } from "node:assert";
import { Order } from "../domain/order";
import { ChangeShippingAddress } from "./change-shipping-address";
import type {
  ShippingAddressRepository,
} from "./shipping-address-repository";

const actor = {
  tenantId: "TENANT-1",
  customerId: "CUSTOMER-1",
  permissions: ["order:change-shipping-address"],
} as const;

const nextAddress = {
  countryCode: "VN" as const,
  provinceCode: "79",
  line1: "Địa chỉ mới",
};

function makeRepo(
  version: number,
  writeResult: "UPDATED" | "CONFLICT",
) {
  let reads = 0;
  let writes = 0;
  const repo: ShippingAddressRepository = {
    async findInTenant() {
      reads++;
      return {
        order: Order.restore({
          id: "ORD-7", tenantId: "TENANT-1",
          customerId: "CUSTOMER-1",
          status: "PLACED",
          shippingAddress: {
            countryCode: "VN", provinceCode: "79",
            line1: "Địa chỉ cũ",
          },
        }),
        version,
      };
    },
    async updateAddressIfVersion(change) {
      writes++;
      assert.equal(change.expectedVersion, version);
      return writeResult === "UPDATED"
        ? { kind: "UPDATED", newVersion: version + 1 }
        : { kind: "CONFLICT" };
    },
  };
  return {
    repo,
    counters: () => ({ reads, writes }),
  };
}

const ok = makeRepo(7, "UPDATED");
const updated = await new ChangeShippingAddress(ok.repo).execute({
  orderId: "ORD-7", expectedVersion: 7,
  actor, nextAddress,
});
assert.deepEqual(updated, {
  ok: true, orderId: "ORD-7",
  outcome: "UPDATED", newVersion: 8,
});
assert.deepEqual(ok.counters(), { reads: 1, writes: 1 });

const stale = makeRepo(8, "UPDATED");
const conflict = await new ChangeShippingAddress(stale.repo).execute({
  orderId: "ORD-7", expectedVersion: 7,
  actor, nextAddress,
});
assert.deepEqual(conflict, { ok: false, code: "VERSION_CONFLICT" });
assert.deepEqual(stale.counters(), { reads: 1, writes: 0 });

const forbidden = makeRepo(7, "UPDATED");
const denied = await new ChangeShippingAddress(forbidden.repo).execute({
  orderId: "ORD-7", expectedVersion: 7, nextAddress,
  actor: { ...actor, permissions: [] },
});
assert.deepEqual(denied, { ok: false, code: "FORBIDDEN" });
assert.deepEqual(forbidden.counters(), { reads: 0, writes: 0 });
~~~

Test chứng minh use case **không ghi khi stale version hoặc thiếu quyền**, nhưng fake không thực hiện SQL transaction. Không được suy ra optimistic locking đã an toàn chỉ vì unit test xanh.

### 16.2. Ma trận tình huống application

| Điều kiện | Kỳ vọng | Quan sát quan trọng |
| --- | --- | --- |
| ID rỗng, version âm/không nguyên, address sai. | `INVALID_INPUT`. | Không truy vấn repository. |
| Actor thiếu permission. | `FORBIDDEN`. | Không truy vấn repository. |
| Repository trả `null`. | `NOT_FOUND`. | Không ghi. |
| Repository trả đơn khác owner/tenant. | `NOT_FOUND`. | Không lộ sự tồn tại, không ghi. |
| Order `PACKED`. | `NOT_EDITABLE`. | Domain từ chối, không ghi. |
| Client version khác loaded version. | `VERSION_CONFLICT`. | Không gọi write. |
| Write trả `CONFLICT`. | `VERSION_CONFLICT`. | Không báo thành công. |
| Write trả `UPDATED`. | Kết quả thành công/version mới. | Kỳ vọng port đã commit. |
| Repository ném `StoreUnavailable`. | `DEPENDENCY_UNAVAILABLE`. | Không giả thành 404/403. |
| Repository ném `StoreMisconfigured`. | Outer error boundary xử lý. | Không trả `FORBIDDEN` của khách. |
| Repository ném `CorruptStoredOrder`. | Outer error boundary xử lý. | Không giả thành `NOT_FOUND`. |

### 16.3. Test đầy đủ không chỉ assert status

Một unit test hữu ích kiểm tra cả:

- Có/không gọi output port khi thiếu quyền.
- Nội dung `AddressChange` được chuyển đúng, không dùng giá trị cũ.
- `newVersion` chỉ được trả khi có commit.
- Mã lỗi không chứa raw driver message.
- Tác động domain không được thực hiện khi dữ liệu input không hợp lệ.
- Kết quả không lộ `tenantId`/`customerId` ngoài những trường được công bố.

## 17. Adapter contract test: kiểm tra lời hứa của port bằng driver giả và DB thật

### 17.1. Test bộ phân loại SQLSTATE

Một fake driver có thể ném một object với `code` đã định:

~~~ts
// infrastructure/sql/sql-shipping-address-repository.test.ts
import { strict as assert } from "node:assert";
import { SqlShippingAddressRepository } from
  "./sql-shipping-address-repository";
import {
  StoreUnavailable, StoreMisconfigured, UnexpectedStoreFailure,
} from "../../application/shipping-address-repository";

const failWith = (code: string) => ({
  async findOrderInTenant(): Promise<null> {
    throw { code, detail: "Nội dung raw không được lộ" };
  },
  async updateAddressAtomically(): Promise<0> {
    return 0;
  },
});

await assert.rejects(
  new SqlShippingAddressRepository(failWith("08006"))
    .findInTenant("ORD-7", "TENANT-1"),
  StoreUnavailable,
);

await assert.rejects(
  new SqlShippingAddressRepository(failWith("42501"))
    .findInTenant("ORD-7", "TENANT-1"),
  StoreMisconfigured,
);

await assert.rejects(
  new SqlShippingAddressRepository(failWith("UNKNOWN"))
    .findInTenant("ORD-7", "TENANT-1"),
  UnexpectedStoreFailure,
);
~~~

Test này chỉ chứng minh **translator khi driver trả một error shape như giả định**. Nó không chứng minh driver thật luôn đặt SQLSTATE trong `error.code`. Cần thêm test với ORM/driver thật, tốt nhất ở một môi trường database có kiểm soát.

### 17.2. Test mapper dữ liệu lưu trữ

| Giá trị driver trả | Kỳ vọng |
| --- | --- |
| `null`. | Repository trả `null`; không ném lỗi. |
| Row hợp lệ version `7`. | Trả `Order` đã restore và `version=7`. |
| Row `status="UNKNOWN"`. | Ném `CorruptStoredOrder`. |
| Row `version="7"` khi hợp đồng chỉ nhận number. | Ném `CorruptStoredOrder` hoặc adapter parse theo quy ước được xác định. |
| Row địa chỉ thiếu `province_code`. | Ném `CorruptStoredOrder`. |
| Driver trả lỗi `42501`. | Ném `StoreMisconfigured`, không `FORBIDDEN`. |

Không nên bắt dữ liệu hỏng thành `null`: điều đó làm mất tín hiệu sửa dữ liệu và khiến khách tưởng đơn không tồn tại.

### 17.3. Integration test optimistic concurrency

Với database thật:

1. Tạo đơn `PLACED` version `7`.
2. Cho hai transaction/request cùng đọc version `7`.
3. Cả hai gọi update có điều kiện với version `7`.
4. Xác nhận **chỉ một** transaction cập nhật và commit thành công; transaction còn lại nhận `CONFLICT` hoặc sự cố serialization được xử lý đúng hợp đồng.
5. Đọc lại và xác nhận version `8` và địa chỉ của người thắng.
6. Đổi order sang `PACKED` bằng một đường ghi khác; xác nhận update địa chỉ không thể ghi đè.

Test còn phải xác nhận cùng một `id` ở tenant khác không bị cập nhật khi tenant không khớp. Nếu schema cho phép ID trùng giữa các tenant, khóa chính/unique key phải được thiết kế phù hợp.

### 17.4. Test commit và trạng thái không chắc chắn

Đừng chỉ test `rowsAffected = 1`. Hãy thử:

- Driver báo đã ảnh hưởng một hàng nhưng transaction rollback → **không được trả UPDATED**.
- Connection chết trước commit → unavailable, không kết luận đã ghi.
- Commit thành công nhưng client mất ACK → kiểm tra code đối soát/retry an toàn.
- Unique constraint bất ngờ bị vi phạm → không map bừa thành version conflict.
- SQL adapter trả nhiều hơn một row → lỗi adapter, không báo cập nhật thành công.

### 17.5. Contract test cho gateway SDK

Fake response:

~~~ts
const vendor200 = {
  async checkArea() {
    return { statusCode: 200, body: { available: true } };
  },
};
const vendor403 = {
  async checkArea() {
    return { statusCode: 403, body: { code: "INVALID_API_KEY" } };
  },
};
~~~

Adapter test phải kiểm tra 200 → `SUPPORTED`, 404 + `AREA_UNSUPPORTED` → `UNSUPPORTED`, 403 → `CarrierMisconfigured`, 429/503 → `CarrierUnavailable`, JSON lạ → `InvalidCarrierReply`. Nếu schema SDK thực khác kiểu giả định, contract test từ integration sandbox sẽ phát hiện trước khi logic miền bị ảnh hưởng.

## 18. Những anti-pattern cần tránh

### 18.1. Repository trả nguyên lỗi hạ tầng

~~~ts
// Sai: use case phải import cụ thể loại lỗi driver.
throw new PrismaClientKnownRequestError(...);
~~~

Thay bằng outcome hoặc lỗi ứng dụng/hạ tầng **độc lập driver** do port công bố.

### 18.2. `catch (error) { return null; }`

~~~ts
// Sai: DB mất kết nối cũng bị xem như không có bản ghi.
try {
  return await db.find(id);
} catch {
  return null;
}
~~~

Chỉ trả `null` khi **đã thực hiện truy vấn đúng và biết chắc không có record trong scope**. Lỗi kết nối/credential/data corruption có đường riêng.

### 18.3. `catch (error) { return CONFLICT; }`

Không phải mọi exception lúc ghi là xung đột. Timeout có thể xảy ra sau commit; credential sai không phải version cũ; schema migration thiếu cột không phải lỗi cạnh tranh. Chỉ trả `CONFLICT` khi điều kiện cập nhật không khớp hoặc có tín hiệu **được hợp đồng định nghĩa** rõ.

### 18.4. Dịch `42501` thành HTTP 403 cho người dùng

Một tài khoản ứng dụng thiếu quyền `UPDATE orders` không chứng minh khách thiếu quyền. Trả 403 có thể khiến mọi khách bị từ chối cho đến khi service credential được sửa mà monitoring không cảnh báo. Đây là **lỗi vận hành** cần outer handler/alert.

### 18.5. Từ `0 rows` suy ra đơn đã bị xóa

`0` có thể do version, tenant, owner hoặc status. Với thao tác update đã load thành công, `CONFLICT` có thể là hợp đồng đúng hơn. Muốn phân biệt phải có query bổ sung **và** kiểm tra quyền; không trả ra chi tiết tài nguyên của người khác.

### 18.6. Thả raw exception vào output DTO

~~~ts
// Sai: JSON serialize có thể chứa SQL text, metadata và PII.
return { ok: false, error: driverError };
~~~

Output DTO nên chứa mã lỗi ổn định, thông tin an toàn được cho phép, có thể là `requestId`; logging chẩn đoán là trách nhiệm riêng.

### 18.7. Generic CRUD không có bảo đảm nhất quán

`update(id, data)` làm mờ yêu cầu về tenant, version, trạng thái và commit. Nếu vẫn dùng generic repository ở hạ tầng, application port phải nêu chính xác **nghĩa** mà use case dựa vào.

### 18.8. Retry mọi lỗi hoặc mọi conflict

Retry credential sai tạo thêm tải và cảnh báo, không giải quyết gốc rễ. Retry `VERSION_CONFLICT` với version cũ có thể vô hạn. Retry thao tác có side effect không idempotent có thể gây tác động lặp. Cần policy riêng theo **tính an toàn của thao tác và loại lỗi**.

### 18.9. Đổi ORM khiến toàn bộ application phải đổi mã lỗi

Nếu hàng chục use case kiểm tra `P2002`, `P2025` hoặc `sqlState`, exception driver đã thành một phần của API application. Cần tạo một **adapter translation boundary** để biến mã công nghệ thành ngữ nghĩa port được sở hữu ở phía trong.

### 18.10. Để gateway SDK quyết định chính sách sản phẩm

API đối tác báo `409 CAPACITY_CHANGED` không mặc nhiên có cùng ý nghĩa với `VERSION_CONFLICT` của đơn nội bộ. Ứng dụng phải nêu rõ khi nào cho phép báo giá lại, chọn nhà cung cấp khác hoặc từ chối; gateway chỉ dịch response theo ngữ nghĩa đã được định nghĩa.

## 19. Quy trình refactor một repository đang làm lộ driver error

Giả sử code cũ:

~~~ts
// Mã cũ: use case biết SQL và HTTP.
async function updateAddress(req: Express.Request, res: Express.Response) {
  try {
    await prisma.order.update({
      where: { id: req.params.id },
      data: { address: req.body.address },
    });
    res.status(200).json({ ok: true });
  } catch (error) {
    res.status(409).json({ error: String(error) });
  }
}
~~~

Refactor theo các bước:

1. **Ghi lại hợp đồng hiện tại và rủi ro:** ai được sửa, trạng thái nào hợp lệ, tenant, version, lỗi và dữ liệu đang lộ.
2. **Đặc tả các outcome:** `INVALID_INPUT`, `FORBIDDEN`, `NOT_FOUND`, `NOT_EDITABLE`, `VERSION_CONFLICT`, `DEPENDENCY_UNAVAILABLE` và lỗi nội bộ.
3. **Tách entity/domain policy:** thao tác `Order.changeShippingAddress` chỉ kiểm tra invariant, không import ORM.
4. **Định nghĩa input/output DTO:** actor đáng tin, client expectedVersion, địa chỉ; result union không có HTTP status.
5. **Định nghĩa output port do application sở hữu:** `findInTenant`, `updateAddressIfVersion` với hậu điều kiện rõ.
6. **Viết adapter SQL:** map row/exception, không trả ORM proxy và không dùng message matching tùy tiện.
7. **Thêm optimistic concurrency:** kiểm tra client version và SQL `WHERE tenant/owner/status/version` nguyên tử.
8. **Phân loại lỗi hạ tầng:** unavailable, misconfigured, corrupt, unexpected; không giả thành quyền nghiệp vụ.
9. **Thu gọn controller:** parse HTTP, lấy actor xác thực, gọi input boundary, map result sang HTTP.
10. **Tách logging/monitoring:** correlation ID và mã lỗi an toàn, redaction, không lộ SQL/SDK response.
11. **Viết test theo tầng:** domain, use case fake, adapter driver fake, integration SQL concurrency, gateway contract.
12. **Thử các race/commit failure:** 0 row, deadlock, rollback, unknown commit outcome và stale client intent.
13. **Thay từng route/kênh gọi:** tránh vừa có logic cũ trong controller vừa có policy mới ở use case.
14. **Kiểm tra Dependency Rule:** application/domain không import driver exception, ORM, SDK, HTTP framework.

### 19.1. Refactor không đồng nghĩa thay lỗi nghiệp vụ

Nếu sản phẩm trước đó trả 404 khi người dùng không thấy đơn thuộc người khác, đừng vô tình đổi thành 403 rồi tiết lộ tài nguyên chỉ vì mapper mới có nhãn `ACCESS_DENIED`. Nếu đổi policy có chủ đích, phải ghi rõ API contract, tác động bảo mật và test.

### 19.2. Kiểm tra hệ thống quan sát trước khi công bố

Một sự cố bị phân loại nhầm có thể khiến khách mất cơ hội xử lý hoặc đội vận hành không nhận cảnh báo:

- 503 hợp lý cho dependency tạm không phục vụ.
- 500 hoặc báo nội bộ phù hợp cho credential/schema hỏng.
- 409 dành cho xung đột nghiệp vụ/phiên bản đã biết.
- 404 che tài nguyên không tìm thấy trong phạm vi quyền.
- 403 cho capability nghiệp vụ mà actor thiếu.

Đây là **ví dụ mapping**; hợp đồng API có thể dùng Problem Details, gRPC status hoặc code khác. Điều không đổi là **không dùng exception driver làm sự thật nghiệp vụ**.

## 20. Bài tập thực hành

### Bài tập A — Phân biệt hai loại “permission denied”

Khách A đã có quyền sửa địa chỉ nhưng database báo SQLSTATE `42501`; ở lượt khác, khách B không có quyền `order:change-shipping-address`.

**Yêu cầu:** mỗi trường hợp thuộc tầng nào, nên trả gì cho HTTP và đội vận hành?

**Gợi ý:** `42501` là lỗi quyền của kết nối DB, adapter dịch thành `StoreMisconfigured` để outer handler trả thông điệp nội bộ chung và cảnh báo; khách B bị use case trả `FORBIDDEN`, HTTP có thể map 403. Không dùng cùng mã 403 cho cả hai.

### Bài tập B — `NOT_FOUND` hay `CONFLICT`?

Use case đã đọc order version `7` thành công. Trước khi ghi, worker chuyển đơn sang `PACKED` và tăng version `8`. Lệnh `UPDATE WHERE status='PLACED' AND version=7` ảnh hưởng 0 hàng.

**Yêu cầu:** adapter nên trả gì? Vì sao không kết luận order không tồn tại?

**Gợi ý:** `CONFLICT` vì điều kiện ghi không còn khớp. Row vẫn có thể tồn tại nhưng status/version đã đổi. Use case trả `VERSION_CONFLICT`; khi đọc lại sẽ thấy `PACKED` và xử lý theo policy.

### Bài tập C — Stale client intent

Khách đọc đơn version `4`, người khác sửa thành `5`. Khi khách gửi địa chỉ mới, use case đọc version `5` rồi ghi với chính version `5` và trả thành công.

**Yêu cầu:** điều gì còn thiếu dù SQL đã dùng optimistic locking?

**Gợi ý:** Client phải gửi `expectedVersion=4`; use case so với loaded version `5` và trả `VERSION_CONFLICT`. Chỉ SQL CAS với phiên bản mới đọc không bảo vệ ý định dựa trên dữ liệu UI cũ.

### Bài tập D — SQL unique violation

Use case đặt mã tham chiếu nhận lỗi `23505` từ index `orders_external_reference_key`; một lần khác `23505` đến từ constraint của bảng audit.

**Yêu cầu:** có thể trả `REFERENCE_TAKEN` cho cả hai không?

**Gợi ý:** Không. Chỉ map khi constraint và operation khớp hợp đồng tạo mã tham chiếu. Unique violation khác có thể là lỗi nội bộ. Không đưa tên constraint ra response.

### Bài tập E — API nhà vận chuyển trả 403

Carrier SDK trả `403 INVALID_API_KEY` nhưng người dùng đã xác thực và được phép kiểm tra khu vực giao.

**Yêu cầu:** vì sao không trả `FORBIDDEN` của người dùng?

**Gợi ý:** Đây là lỗi credential của service tích hợp; gateway dịch thành `CarrierMisconfigured`/internal fault, đội vận hành xử lý. User không thể tự cấp lại API key cho ứng dụng.

### Bài tập F — Không lộ tài nguyên tenant khác

Khách TENANT-A gửi ID đơn chỉ tồn tại ở TENANT-B. Một developer muốn trả `FORBIDDEN` vì “ID tồn tại nhưng sai tenant”.

**Yêu cầu:** đề xuất hợp đồng repository và mapping an toàn.

**Gợi ý:** `findInTenant(id, TENANT-A)` trả `null`; use case trả `NOT_FOUND` cho scope tenant hiện tại. Nếu định phân biệt 403, cần policy công bố rõ và đánh giá enumeration; không dùng exception driver để suy điều đó.

### Bài tập G — Mất ACK sau commit

DB đã cập nhật địa chỉ version `9` rồi kết nối mất trước khi adapter nhận kết quả. Client nhận `DEPENDENCY_UNAVAILABLE` và muốn tự động gửi lại.

**Yêu cầu:** nêu ít nhất hai rủi ro và cách đối soát.

**Gợi ý:** Kết quả chưa chắc chắn; retry có thể conflict vì version cũ hoặc gây side effect lặp nếu thao tác phức tạp hơn. Đọc lại dữ liệu có phân quyền, kiểm tra địa chỉ/version, thêm idempotency key/outbox nếu có hiệu ứng ngoài.

### Bài tập H — Test fake có chứng minh SQL an toàn?

Unit test use case dùng fake trả `{ kind:"UPDATED", newVersion:8 }`, nhưng adapter thật chạy `UPDATE orders SET address=... WHERE id=:id`.

**Yêu cầu:** chỉ ra lời hứa port bị vi phạm và test cần bổ sung.

**Gợi ý:** Thiếu tenant/owner/status/version CAS và cam kết chỉ trả UPDATED sau commit. Cần adapter contract/integration test với hai transaction cạnh tranh, order thuộc tenant khác, status PACKED và rollback.

### Bài tập I — Bắt lỗi theo message

Lập trình viên viết `if (error.message.includes("duplicate")) return CONFLICT`. Sau khi đổi locale/driver, message khác nhưng vẫn cùng loại lỗi.

**Yêu cầu:** cách sửa nào bền hơn?

**Gợi ý:** Tách translator trong adapter, dùng mã lỗi chính thức và tên constraint đã biết với operation phù hợp, có test theo driver/ORM. Mã lạ là unexpected, không phỏng đoán.

### Bài tập J — Chọn retry policy cho ba lỗi

Ba lỗi xảy ra liên tiếp: `VERSION_CONFLICT` với expectedVersion cũ, `StoreUnavailable` vì deadlock và `StoreMisconfigured` vì credential sai.

**Yêu cầu:** trường hợp nào có thể retry, điều kiện nào cần thêm?

**Gợi ý:** Conflict yêu cầu đọc lại/đánh giá ý định, không retry cùng payload vô hạn. Deadlock có thể retry toàn transaction có giới hạn nếu an toàn/idempotent. Credential sai không nên retry liên tục; cần sửa cấu hình và cảnh báo.

## 21. Checklist review Repository/Gateway error boundary

- [ ] Output port thuộc application, không import ORM/SQL/SDK exception.
- [ ] `NOT_FOUND` có ý nghĩa trong **phạm vi truy cập xác định**, không suy diễn về toàn hệ thống.
- [ ] Lỗi actor thiếu quyền được quyết định ở application/authorization policy.
- [ ] Lỗi credential hoặc permission của DB/SDK **không** bị map thành `FORBIDDEN` của actor.
- [ ] Xung đột có nghĩa rõ: stale client version, optimistic concurrency hoặc constraint nghiệp vụ đã biết.
- [ ] Dữ liệu bản ghi hỏng không bị che thành `NOT_FOUND`.
- [ ] Không catch toàn bộ exception rồi trả `null`, `false`, `CONFLICT` hoặc `INVALID_INPUT`.
- [ ] Adapter chỉ dịch mã lỗi/constraint đã được tài liệu hóa trong đúng ngữ cảnh thao tác.
- [ ] Mã lỗi driver chưa nhận diện không bị suy đoán là kết quả nghiệp vụ.
- [ ] Kết quả port dùng type/discriminated union rõ; lỗi bất thường có loại trung lập công nghệ.
- [ ] `UPDATED`/`SAVED` chỉ có nghĩa khi commit thành công; không trả trước commit.
- [ ] `CONFLICT` bảo đảm thao tác hiện tại không ghi thành công theo contract.
- [ ] SQL cập nhật có điều kiện tenant, owner, trạng thái và version khi nghiệp vụ yêu cầu.
- [ ] Mọi đường ghi cùng aggregate cập nhật version nhất quán.
- [ ] Input có expectedVersion từ UI khi cần bảo vệ stale client intent.
- [ ] Không dùng HTTP status của provider/SDK để quyết định thẳng HTTP status public.
- [ ] Đã xét timeout sau commit và idempotency/đối soát khi retry.
- [ ] Controller chỉ map application code, không parse SQLSTATE hoặc exception message.
- [ ] Error presenter/response không chứa SQL text, stack trace, raw SDK body, token, schema hay PII.
- [ ] Logging/trace sử dụng correlation ID, redaction và quyền truy cập phù hợp.
- [ ] Unit test domain/use case dùng fake port; không cần khởi tạo DB/SDK.
- [ ] Adapter contract test bao phủ null, conflict, permission, unavailable, corruption và mã lạ.
- [ ] SQL integration test bao phủ CAS, rollback, race và phân tách tenant.
- [ ] SDK contract test xác minh mã nhà cung cấp theo schema đã thỏa thuận.
- [ ] Dependency Rule được kiểm tra: vòng trong không import concrete adapter và framework.

## Kết luận

**Không tìm thấy, xung đột và lỗi truy cập không phải ba cách gọi khác nhau của một exception.** `NOT_FOUND` là kết quả tra cứu trong một phạm vi quyền, `VERSION_CONFLICT` là cam kết chống ghi đè khi dữ liệu thay đổi, còn `FORBIDDEN` là quyết định authorization của ứng dụng. Trong khi đó, DB thiếu privilege, SDK sai credential, mất kết nối và dữ liệu lưu trữ hỏng là **sự cố hạ tầng hoặc tích hợp**, không thể đổ cho người dùng.

Trong Clean Architecture, **repository/gateway port** công bố các khả năng và hậu điều kiện có ý nghĩa với use case; **adapter** hiện thực SQL/API và dịch mã lỗi công nghệ; **entity** bảo vệ bất biến; **use case** quyết định kết quả ứng dụng; **HTTP/CLI/worker adapter** chọn cách trình bày, phản ứng và retry; **composition root** kết nối chúng theo Dependency Rule.

Khi error contract được thiết kế rõ, đổi ORM hoặc hãng vận chuyển không buộc sửa chính sách, kiểm thử có thể xác minh từng tầng và người dùng không phải nhìn thấy SQLSTATE, stack trace hay thông tin nội bộ. Quan trọng hơn, hệ thống phân biệt được **xung đột cần đọc lại**, **quyền cần kiểm tra**, **dịch vụ tạm lỗi** và **sự cố cấu hình cần xử lý**, thay vì vô tình làm sai nghiệp vụ hoặc tiết lộ dữ liệu qua một exception của driver.
