# Ánh xạ tại ranh giới thay vì để cấu trúc nội bộ lan ra ngoài

Trong chương **API dữ liệu** của **Data-Oriented Programming (DOP)**, một nguyên tắc thiết kế cốt lõi là: **dữ liệu mà hệ thống dùng để tính toán và lưu trữ không nhất thiết là dữ liệu mà hệ thống phải công bố ra bên ngoài**. Một bản ghi nội bộ có thể chứa khóa liên kết, trường phục vụ tối ưu truy vấn, trạng thái kỹ thuật, thông tin nhạy cảm và bộ đệm hiệu năng cao. Người sử dụng API chỉ cần một **hợp đồng dữ liệu phù hợp với tác vụ**, ổn định và có quyền truy cập rõ ràng.

Vì vậy, thay vì trả nguyên object nội bộ hoặc nhận request rồi chép trực tiếp lên entity, hãy tạo các hàm **ánh xạ tại ranh giới** (*boundary mapping*): chuyển dữ liệu bên ngoài đã được kiểm tra thành lệnh hoặc giá trị nội bộ, và chuyển kết quả nội bộ thành **DTO** (*Data Transfer Object*) hoặc schema response có chủ đích.

Đây không chỉ là một cách trình bày JSON. Ranh giới ánh xạ giúp **giảm coupling**, **chống rò rỉ dữ liệu**, **ngăn cập nhật trường ngoài quyền**, **quản lý phiên bản API** và **giữ tự do thay đổi cách lưu trữ**. Với các phần xử lý nóng của **Data-Oriented Design (DOD)**, ranh giới này còn cho phép lõi xử lý dùng **SoA, ECS, batch hoặc SIMD** mà không phải đưa biểu diễn bộ nhớ ấy vào hợp đồng công khai.

## 1. Vấn đề khi công bố trực tiếp cấu trúc nội bộ

Giả sử hệ thống đơn hàng lưu một record như sau:

```ts
type OrderRecord = Readonly<{
  id: string;
  ownerUserId: string;
  state: "CREATED" | "PAID" | "PICKING" | "SHIPPED" | "CANCELLED";
  createdAtMs: number;
  version: number;
  shippingAddress: {
    recipient: string;
    line1: string;
    city: string;
  };
  lines: ReadonlyArray<{
    sku: string;
    quantity: number;
    salePriceMinor: number;
  }>;
  internalRiskScore: number;
  internalNote: string;
}>;
```

Các trường này phục vụ nhiều mục đích khác nhau: `ownerUserId` để kiểm tra quyền, `version` để chống mất cập nhật, `internalRiskScore` và `internalNote` để vận hành nội bộ, `lines` để tính tiền, `state` để quản lý trạng thái.

Một API trả nguyên record như dưới đây chứa rủi ro rõ rệt:

```ts
// Ví dụ không nên làm: thiếu kiểm tra quyền và thiếu hợp đồng response.
async function unsafeGetOrder(
  orderId: string,
  repository: { findById(id: string): Promise<OrderRecord | null> }
) {
  return repository.findById(orderId);
}
```

Nếu lớp HTTP tự động serialize giá trị trả về, người gọi có thể nhìn thấy `internalRiskScore`, `internalNote` hoặc địa chỉ không được phép xem. Hơn nữa, việc đổi tên `state` hoặc tách `lines` sang bảng khác có thể vô tình làm thay đổi JSON response. Client sẽ bị buộc phải hiểu cấu trúc kỹ thuật của server.

**Vấn đề không nằm ở việc record có nhiều trường**, mà ở chỗ một biểu diễn được thiết kế cho **quản lý nội bộ** lại trở thành **hợp đồng công khai không được kiểm soát**.

## 2. Ranh giới dữ liệu và vai trò của mapper

Có thể hình dung hệ thống theo chiều vào và chiều ra:

```mermaid
flowchart LR
    A["HTTP / Queue / SDK<br/>Dữ liệu chưa tin cậy"] --> B["Parse + validate<br/>Input DTO"]
    B --> C["Ánh xạ thành command<br/>và ngữ cảnh nghiệp vụ"]
    C --> D["Logic xử lý<br/>Dữ liệu nội bộ"]
    D --> E["Lưu trữ / đọc dữ liệu<br/>Repository"]
    D --> F["Ánh xạ đầu ra<br/>Response DTO"]
    F --> G["Serialize theo<br/>API contract"]
```

Những vai trò nên được phân biệt:

| Thành phần | Trách nhiệm | Không nên làm |
|---|---|---|
| **Input schema / parser** | Kiểm tra JSON, kiểu, độ dài, phạm vi và trường được phép nhận | Tin rằng TypeScript tự kiểm tra dữ liệu HTTP |
| **Input mapper** | Chuyển input thành command hoặc giá trị nội bộ có ý nghĩa | Chép tùy tiện mọi trường request lên record |
| **Domain/application logic** | Áp dụng bất biến, quyền thực hiện và quy tắc nghiệp vụ | Phụ thuộc vào tên trường JSON của một phiên bản API |
| **Repository/storage adapter** | Ánh xạ dữ liệu lưu trữ; quản lý transaction và version | Đưa layout bảng/ORM vào response công khai |
| **Output mapper** | Chỉ tạo các trường cần công bố, đổi tên/định dạng theo contract | Dùng spread từ object chứa dữ liệu nhạy cảm |
| **Serializer/transport** | Biến DTO thành JSON, Protobuf hoặc định dạng đã thỏa thuận | Tự quyết định ngữ nghĩa nghiệp vụ của trường |

Một ranh giới có thể kết hợp nhiều vai trò trong một hàm nhỏ nếu hệ thống đơn giản. Nhưng cần giữ rõ **dữ liệu nào được tin cậy**, **dữ liệu nào được phép ghi** và **dữ liệu nào được phép gửi cho consumer**.

## 3. Xây hợp đồng từ nhu cầu người dùng API

Trước khi viết mapper, hãy xác định request/response dựa trên **tác vụ của consumer**, không dựa vào số cột của database.

Ví dụ API đọc đơn hàng của chính người dùng có thể công bố:

```json
{
  "id": "order-42",
  "status": "preparing",
  "placedAt": "2026-01-10T09:30:00.000Z",
  "currency": "VND",
  "totalMinor": 240000,
  "items": [
    {
      "sku": "BOOK-A",
      "quantity": 2,
      "unitPriceMinor": 120000
    }
  ]
}
```

Các quyết định trong hợp đồng phải được diễn giải:

- `id` là định danh công khai của đơn, không nhất thiết là khóa nội bộ của database.
- `status` dùng từ vựng dành cho consumer, không buộc client biết mọi trạng thái kỹ thuật trong workflow.
- `placedAt` có định dạng timestamp ISO 8601 và múi giờ được quy định; ví dụ trên dùng UTC.
- `totalMinor` và `unitPriceMinor` là số nguyên theo **đơn vị tiền nhỏ nhất của currency**; với VND trong ví dụ này đó là đồng, không phải xu.
- `items` thể hiện giá tại **thời điểm bán**, không thay bằng giá catalog hiện tại.
- Không có `ownerUserId`, `internalRiskScore`, `internalNote` hay địa chỉ giao hàng.

Đây là một **contract cụ thể**, không phải bản sao đầy đủ của entity. View dành cho nhân viên giao hàng có thể cần địa chỉ và tên người nhận nhưng không cần giá nội bộ; view cho kế toán có thể cần thông tin tổng hợp khác. **Đừng dùng một DTO khổng lồ cho tất cả vai trò**.

## 4. Ánh xạ đầu ra theo danh sách trường được phép

Hàm mapper có thể nhận một record đã được đọc theo đúng quyền và trả một object hoàn toàn mới theo contract:

```ts
type PublicOrderStatus =
  | "pending" | "paid" | "preparing" | "shipped" | "cancelled";

type OrderItemResponseV1 = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

type OrderResponseV1 = Readonly<{
  id: string;
  status: PublicOrderStatus;
  placedAt: string;
  currency: "VND";
  totalMinor: number;
  items: ReadonlyArray<OrderItemResponseV1>;
}>;

function assertNever(value: never): never {
  throw new Error("Trạng thái nội bộ chưa có ánh xạ: " + value);
}

function mapPublicStatus(
  state: OrderRecord["state"]
): PublicOrderStatus {
  switch (state) {
    case "CREATED": return "pending";
    case "PAID": return "paid";
    case "PICKING": return "preparing";
    case "SHIPPED": return "shipped";
    case "CANCELLED": return "cancelled";
    default: return assertNever(state);
  }
}

function toOrderResponseV1(order: OrderRecord): OrderResponseV1 {
  const items = order.lines.map((line) => ({
    sku: line.sku,
    quantity: line.quantity,
    unitPriceMinor: line.salePriceMinor,
  }));

  let totalMinor = 0;
  for (const line of order.lines) {
    const amount = line.quantity * line.salePriceMinor;
    totalMinor += amount;
  }
  if (!Number.isSafeInteger(totalMinor) || totalMinor < 0) {
    throw new Error("Tổng tiền nội bộ không hợp lệ");
  }

  return {
    id: order.id,
    status: mapPublicStatus(order.state),
    placedAt: new Date(order.createdAtMs).toISOString(),
    currency: "VND",
    totalMinor,
    items,
  };
}
```

Hàm `toOrderResponseV1` minh họa phép biến đổi **đầu vào tường minh → đầu ra tường minh**. Nó không sửa `order`, không đọc request hoặc database, không dựa vào serializer để giấu trường. Mỗi trường được công bố đều có mặt chủ đích trong object trả về.

Khi thêm `warehouseBin` vào `OrderRecord`, response không tự đổi. Khi đổi cách lưu trạng thái nội bộ, chỉ cần sửa `mapPublicStatus` nếu từ vựng API giữ nguyên. `assertNever` giúp trình biên dịch phát hiện trường hợp enum mới chưa xử lý khi dùng kiểu `OrderRecord["state"]` đầy đủ.

**Giới hạn của ví dụ:** dữ liệu nội bộ được giả định đã hợp lệ; ở hệ thống thực tế phải bảo đảm `createdAtMs` là thời gian hợp lệ, số lượng/đơn giá là số nguyên an toàn và kết quả nhân/trừ thuế tuân theo quy tắc miền nghiệp vụ. `toISOString()` sẽ ném lỗi nếu thời gian không hợp lệ. Cách tính tổng chỉ cộng đơn giá × số lượng; nếu có giảm giá, thuế, hoàn tiền hoặc phí vận chuyển, tổng tiền cần dựa vào hợp đồng kế toán đúng, không tự suy ra từ những trường thiếu.

### Vì sao không dùng spread?

```ts
// Không an toàn cho DTO công khai: mang theo mọi trường nội bộ.
const exposed = { ...order };

// Cũng rủi ro: chỉ cần sau này model thêm một trường nhạy cảm,
// serializer có thể tự gửi trường đó.
const exposedAgain = { ...order, status: mapPublicStatus(order.state) };

// Thay vào đó: dùng mapper với danh sách trường được cho phép.
const publicDto = toOrderResponseV1(order);
```

Các dòng trên giả định `order` là một biến `OrderRecord` đã tồn tại. Không nên dùng cách “trải toàn bộ rồi xóa một số trường nhạy cảm”: một trường mới có thể bị lộ nếu người phát triển quên thêm nó vào danh sách xóa. **Allowlist đầu ra** an toàn và ổn định hơn denylist.

## 5. Ánh xạ đầu vào: request không phải entity nội bộ

Rủi ro ở chiều vào thường được gọi là **mass assignment/overposting**: client gửi thêm các trường không được phép đổi, chẳng hạn `state`, `ownerUserId` hoặc `internalRiskScore`, rồi server chép toàn bộ body vào record.

```ts
// Mẫu chống chỉ định:
function unsafeUpdateOrder(
  order: OrderRecord,
  body: Record<string, unknown>
) {
  return { ...order, ...body };
}

// Request có thể chứa state: "SHIPPED" hoặc ownerUserId khác.
```

Đúng hơn, request cập nhật địa chỉ chỉ nên nhận **địa chỉ**, còn định danh đơn lấy từ route, danh tính người dùng lấy từ cơ chế xác thực và các điều kiện nghiệp vụ được đánh giá trên server.

### 5.1. Contract đầu vào riêng

```ts
type ShippingAddress = Readonly<{
  recipient: string;
  line1: string;
  city: string;
}>;

type ChangeAddressRequestV1 = Readonly<{
  shippingAddress: ShippingAddress;
}>;

type ParseResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; code: string; message: string }>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function parseChangeAddressBody(
  body: unknown
): ParseResult<ChangeAddressRequestV1> {
  if (!isRecord(body) ||
      Object.keys(body).some((key) => key !== "shippingAddress")) {
    return {
      ok: false,
      code: "INVALID_BODY",
      message: "Body chỉ được chứa shippingAddress",
    };
  }

  const address = body.shippingAddress;
  if (!isRecord(address) ||
      Object.keys(address).some((key) =>
        !["recipient", "line1", "city"].includes(key)
      )) {
    return {
      ok: false,
      code: "INVALID_ADDRESS",
      message: "Cấu trúc địa chỉ không hợp lệ",
    };
  }

  const keys = ["recipient", "line1", "city"] as const;
  for (const key of keys) {
    const value = address[key];
    if (typeof value !== "string" ||
        value.trim().length === 0 ||
        value.trim().length > 200) {
      return {
        ok: false,
        code: "INVALID_FIELD",
        message: "Địa chỉ thiếu trường hoặc trường có độ dài sai",
      };
    }
  }

  // Sau khi kiểm tra tất cả trường, tạo bản ghi mới.
  return {
    ok: true,
    value: {
      shippingAddress: {
        recipient: (address.recipient as string).trim(),
        line1: (address.line1 as string).trim(),
        city: (address.city as string).trim(),
      },
    },
  };
}
```

Parser nhận `unknown`, kiểm tra cấu trúc và độ dài, từ chối các trường không có trong hợp đồng rồi tạo một bản ghi mới với **đúng ba trường cho phép**. Nếu client gửi `state` ở top-level hoặc `internalNote` trong địa chỉ, request sẽ bị từ chối.

Việc chọn **từ chối** trường lạ là chính sách minh họa. Một số API cho phép bỏ qua trường mới để tương thích tiến; nếu chọn chính sách đó vẫn phải **chỉ ánh xạ các trường được phép**, không được tự đưa trường lạ vào model. Không nên tin việc UI ẩn một ô nhập là đủ chống mass assignment.

### 5.2. Dùng một command nội bộ, không gắn chặt vào HTTP

```ts
type ChangeAddressCommand = Readonly<{
  orderId: string;
  actorUserId: string;
  newAddress: ShippingAddress;
}>;

function toChangeAddressCommand(
  orderId: string,
  actorUserId: string,
  request: ChangeAddressRequestV1
): ChangeAddressCommand {
  return {
    orderId,
    actorUserId,
    newAddress: request.shippingAddress,
  };
}
```

Hàm này tách cách biểu diễn của HTTP khỏi ý nghĩa của thao tác. Một consumer khác như queue hoặc CLI có thể tạo cùng `ChangeAddressCommand` bằng adapter riêng, không bắt logic nghiệp vụ phụ thuộc tên `shippingAddress` trong JSON HTTP.

**Danh tính không lấy từ body.** `actorUserId` phải đến từ ngữ cảnh xác thực đã được server kiểm chứng, không phải chuỗi do client tự khai.

## 6. Điều phối: kiểm tra quyền, bất biến và ghi có điều kiện

Mapper không thay thế service nghiệp vụ. Sau khi parse request, server vẫn phải xác nhận người dùng được phép đổi địa chỉ và đơn còn trong trạng thái có thể sửa. Nếu hai yêu cầu cập nhật đồng thời, cần bảo vệ tránh ghi đè phiên bản mới.

Đây là mẫu điều phối có thể ghép với các kiểu/hàm ở mục trên:

```ts
type OrderRepository = Readonly<{
  findById(id: string): Promise<OrderRecord | null>;
  saveIfVersion(
    updated: OrderRecord,
    expectedVersion: number
  ): Promise<boolean>;
}>;

type ApiError = Readonly<{
  error: Readonly<{ code: string; message: string }>;
}>;

type ApiResult<T> =
  | Readonly<{ status: 200; body: T }>
  | Readonly<{ status: 400 | 404 | 409; body: ApiError }>;

function apiError(
  status: 400 | 404 | 409,
  code: string,
  message: string
): ApiResult<never> {
  return { status, body: { error: { code, message } } };
}

async function changeOrderAddress(
  orderId: string,
  actorUserId: string,
  requestBody: unknown,
  repository: OrderRepository
): Promise<ApiResult<OrderResponseV1>> {
  const parsed = parseChangeAddressBody(requestBody);
  if (!parsed.ok) {
    return apiError(400, parsed.code, parsed.message);
  }

  const command = toChangeAddressCommand(
    orderId, actorUserId, parsed.value
  );
  const order = await repository.findById(command.orderId);

  // Ví dụ dùng 404 cho cả không tồn tại và không có quyền,
  // tránh tiết lộ một ID có thuộc về người khác không.
  if (order === null || order.ownerUserId !== command.actorUserId) {
    return apiError(404, "NOT_FOUND", "Không tìm thấy đơn hàng");
  }
  if (order.state !== "CREATED") {
    return apiError(409, "ORDER_LOCKED",
      "Đơn hàng không còn cho phép đổi địa chỉ");
  }

  const nextOrder: OrderRecord = {
    ...order, // Spread ở nội bộ, không phải response công khai.
    shippingAddress: command.newAddress,
    version: order.version + 1,
  };
  const saved = await repository.saveIfVersion(
    nextOrder, order.version
  );
  if (!saved) {
    return apiError(409, "VERSION_CONFLICT",
      "Đơn hàng đã được cập nhật bởi yêu cầu khác");
  }
  return { status: 200, body: toOrderResponseV1(nextOrder) };
}
```

Trong triển khai thật, `saveIfVersion` phải thực hiện **kiểm tra phiên bản và ghi một cách nguyên tử**, ví dụ bằng câu lệnh cập nhật có điều kiện `WHERE id = ? AND version = ?` hoặc transaction phù hợp. Nếu chỉ đọc version rồi ghi sau mà không có điều kiện, hai request có thể làm mất thay đổi của nhau.

Một lưu ý về quyền và lỗi: trả 404 cho tài nguyên không thuộc người gọi chỉ là **một chính sách**. Một số API có thể trả 403; hãy chọn nhất quán và không rò rỉ thông tin nhạy cảm qua thông báo lỗi hoặc thời gian phản hồi.

Ví dụ chưa bao gồm xác thực HTTP token, kiểm tra giới hạn request, retry, lỗi database, log an toàn hay idempotency của thao tác. Đây là phần trách nhiệm của lớp transport và hạ tầng. Ngoài ra, phép tăng `version` cần bảo đảm vẫn trong phạm vi số nguyên an toàn; có thể dùng phiên bản do database cấp.

## 7. Phân biệt ba kiểu ánh xạ ở các ranh giới khác nhau

Thường có ít nhất ba họ mapper:

| Ranh giới | Đầu vào | Đầu ra | Mục tiêu |
|---|---|---|---|
| **API ingress** | Request JSON, query, message | Command/value nội bộ đã xác thực | Không để input tùy ý thao túng model |
| **Storage adapter** | Row/document từ database | Record miền hoặc cấu trúc tính toán | Không để schema lưu trữ chi phối logic |
| **API egress** | Kết quả miền hoặc read model | Response DTO/protocol schema | Không rò rỉ trường/lifecycle nội bộ |

**Input mapper** không nên quyết định rằng người dùng được phép thay đổi một đơn: đó là quy tắc nghiệp vụ và phân quyền. **Output mapper** không nên tự mở transaction để lấy thêm dữ liệu: nếu cần quan hệ, lớp truy vấn hoặc application service nên chuẩn bị đúng dữ liệu đã được cấp quyền. **Storage mapper** có thể biết tên cột, nhưng phần logic không cần phụ thuộc vào cách ORM đại diện mối quan hệ.

Ranh giới tường minh không có nghĩa mọi hàm đều cần một class mapper và nhiều tầng trừu tượng. Một hàm `toOrderResponseV1` nhỏ, thuần và có kiểm thử thường là đủ. Chỉ thêm kiến trúc chung khi số lượng hợp đồng và nhu cầu thực sự đòi hỏi.

## 8. Ánh xạ quan hệ: ID, DTO lồng nhau và danh sách

Mô hình nội bộ có thể lưu `customerId`, `productId`, `orderId` và các bảng liên quan; API không nhất thiết trả một object graph khổng lồ.

| Nhu cầu | Response hợp lý | Cần tránh |
|---|---|---|
| Danh sách 20 đơn | ID, trạng thái, thời điểm, tổng tiền | Tải cả địa chỉ, mọi dòng lịch sử và ghi chú nội bộ |
| Chi tiết một đơn | Các dòng và giá chốt; thông tin được cấp quyền | Dùng giá Product hiện tại để tính lại giá lịch sử |
| Dựng lựa chọn sản phẩm | ID, tên, giá và trạng thái khả dụng | Tự gửi toàn bộ mô hình inventory/warehouse |
| Báo cáo tổng hợp | Nhóm theo ngày/trạng thái; số lượng/tổng | Trả hàng triệu row để client tự cộng nếu query có thể tổng hợp |

Một API liệt kê bản ghi nên định nghĩa rõ **lọc, sắp xếp, phân trang và giới hạn số phần tử**. Nếu server tải 100.000 đơn rồi mới `slice(0, 20)`, DTO có nhỏ vẫn không giải quyết chi phí truy vấn nguồn.

Đặc biệt cảnh giác với **N+1 query**: lấy 100 đơn, sau đó mỗi đơn lại truy vấn customer và lines riêng. Có thể dùng batch loading, join có chọn lọc trường hoặc projection ngay trong database; nhưng join quan hệ một-nhiều có thể nhân hàng và cần group đúng. Đừng mặc định một chiến thuật nhanh nhất cho mọi workload.

### Góc nhìn theo quyền và vai trò

Địa chỉ giao hàng có thể cần cho đơn vị vận chuyển nhưng không cần cho báo cáo doanh thu. Thay vì trả `OrderResponseV1` chứa mọi thông tin rồi trông chờ từng client tự ẩn, hãy tạo contract riêng, ví dụ `PickingOrderV1` dành cho người có quyền xử lý giao hàng. **Phân quyền diễn ra trước khi xây hoặc cấp view nhạy cảm**; tên DTO riêng không thay thế authorization.

## 9. Chuẩn hóa sự khác biệt về kiểu và ngữ nghĩa

Cấu trúc nội bộ và giao thức bên ngoài có thể biểu diễn cùng khái niệm theo cách khác nhau. Mapper phải làm rõ sự khác biệt đó:

| Khái niệm | Biểu diễn nội bộ | Biểu diễn API | Lưu ý |
|---|---|---|---|
| Thời điểm | `createdAtMs` (epoch milliseconds) | `placedAt` ISO 8601 UTC | Không dùng timestamp không rõ đơn vị |
| Tiền tệ | Số nguyên đơn vị nhỏ nhất / Decimal | `totalMinor` + `currency` | Tránh mơ hồ giữa VND và cents |
| Enum trạng thái | `PICKING` | `preparing` | Mapping có kiểm tra đầy đủ trạng thái |
| Thiếu dữ liệu | `undefined` hoặc quan hệ chưa có | `null` hoặc bỏ trường theo schema | Phân biệt “không biết” với “không có” |
| ID | Khóa nội bộ hoặc đối tượng ID | Chuỗi công khai ổn định | Tránh lộ ID có khả năng suy đoán nếu là bí mật; bản thân ID không cấp quyền |
| Danh sách | Collection nội bộ hoặc iterator | Array có thứ tự xác định | Giới hạn kích thước và hợp đồng thứ tự |
| Nhị phân/bộ đệm | Typed array, ArrayBuffer | Dạng nhị phân định nghĩa hoặc JSON số liệu | Nêu endianness, kiểu, version, layout nếu cần |
| Lỗi | Exception, domain error, kết quả có kiểu | HTTP status + error code ổn định | Không lộ stack trace hoặc SQL nội bộ |

**Không serialize thẳng cấu trúc chứa `Map`, `Set`, `Date`, `BigInt` hoặc cyclic reference rồi mặc định JSON sẽ biểu diễn đúng.** Ví dụ `JSON.stringify(new Map(...))` không trực tiếp xuất các entry như mảng object, còn `JSON.stringify(1n)` ném lỗi nếu không có cơ chế chuyển đổi phù hợp. Dữ liệu ở ranh giới phải được ánh xạ sang representation mà giao thức thực sự hỗ trợ.

Với số lớn hơn giới hạn số nguyên an toàn của JavaScript, đừng tùy tiện chuyển `bigint` sang `number`: có thể mất chính xác. Contract có thể chọn decimal string hoặc dạng numeric hỗ trợ bởi giao thức, đi kèm quy tắc parse rõ ràng.

### Giá trị thiếu trong update có ý nghĩa đặc biệt

Trong PATCH, **trường vắng mặt** thường biểu thị “không thay đổi”; `null` có thể nghĩa “xóa giá trị”, hoặc là một giá trị hợp lệ. Nếu nhập cả hai bằng thao tác `??`, bạn có thể xóa nhầm hoặc không thực hiện được yêu cầu xóa. Hãy định nghĩa contract PATCH riêng với ngữ nghĩa cho từng trường; nếu cần, dùng thao tác `set`/`clear` có phân biệt.

## 10. Độc lập phiên bản giữa API và model nội bộ

Một trong những lợi ích lớn nhất của boundary mapping là **API không phải thay theo mỗi lần refactor nội bộ**.

Ví dụ:

- Ban đầu database có một cột `status`; sau đó nội bộ tách thành `workflowState` và `fulfilmentState`.
- Nội bộ chuyển thời điểm từ mili giây sang một thư viện datetime khác.
- Dữ liệu sản phẩm chuyển từ một bảng sang nhiều bảng, hoặc từ ORM entity sang SoA.
- Một trường phục vụ tối ưu được thêm vào record cho mục đích cache.

Nếu response được dựng theo contract đã định nghĩa, những thay đổi ấy có thể được xử lý trong mapper mà client vẫn thấy `OrderResponseV1` ổn định, miễn ngữ nghĩa công khai không đổi.

### Khi cần API v2

Không phải mọi thay đổi đều có thể ẩn trong mapper. Nếu ý nghĩa `totalMinor` đổi từ tổng trước giảm giá sang tổng sau giảm giá, hoặc enum trạng thái công khai đổi theo cách làm client cũ xử lý sai, phải quản lý **breaking change**:

1. Xác định rõ semantic change và client nào bị ảnh hưởng.
2. Định nghĩa schema v2 hoặc cơ chế versioning theo quy ước sản phẩm.
3. Duy trì adapter v1 khi có nhu cầu tương thích trong giai đoạn chuyển tiếp.
4. Viết **contract tests** cho cả v1 và v2.
5. Theo dõi việc sử dụng phiên bản cũ trước khi ngừng hỗ trợ.

```ts
// Hai hợp đồng có thể cùng được tạo từ một mô hình nguồn.
type OrderResponseV2 = Readonly<{
  orderId: string;
  lifecycle: Readonly<{ stage: PublicOrderStatus }>;
  placedAt: string;
  money: Readonly<{ currency: "VND"; totalMinor: number }>;
}>;

function toOrderResponseV2(order: OrderRecord): OrderResponseV2 {
  const v1 = toOrderResponseV1(order);
  return {
    orderId: v1.id,
    lifecycle: { stage: v1.status },
    placedAt: v1.placedAt,
    money: { currency: v1.currency, totalMinor: v1.totalMinor },
  };
}
```

Đây là ví dụ **khác nhau về cấu trúc** để minh họa versioning; thực tế chỉ nên giới thiệu v2 khi có thay đổi cần thiết, tránh tăng số phiên bản và mã bảo trì không cần thiết. Việc `toOrderResponseV2` gọi v1 có thể phù hợp khi các ngữ nghĩa vẫn tương đồng, nhưng nếu v2 có quy tắc khác, hãy ánh xạ độc lập để không bị phụ thuộc sai.

## 11. Quyền sở hữu dữ liệu và trạng thái biến đổi

Tách model khỏi DTO còn giúp **giới hạn quyền sửa dữ liệu**:

- Server sở hữu bản ghi nội bộ và bất biến nghiệp vụ.
- Consumer nhận DTO có hợp đồng đọc, không phải tham chiếu có khả năng sửa bộ nhớ server.
- Để thay đổi, consumer gửi một **command/request** có danh sách trường được phép.
- Server kiểm tra quyền, dữ liệu, trạng thái hiện tại và phiên bản trước khi chốt thay đổi.

Trong HTTP JSON, dữ liệu được serialize qua mạng nên client không giữ tham chiếu tới object trong bộ nhớ server. Nhưng **bên trong cùng tiến trình**, một mapper trả trực tiếp mảng mutable hoặc object lồng nhau có thể khiến consumer khác sửa dữ liệu gốc:

```ts
// Không nên để DTO nội bộ chia sẻ array có thể mutate:
function unsafeItemsView(order: OrderRecord) {
  return { items: order.lines };
}

// Tạo bản ghi kết quả riêng và chỉ công bố các trường cần dùng:
function safeItemsView(order: OrderRecord) {
  return {
    items: order.lines.map((line) => ({
      sku: line.sku,
      quantity: line.quantity,
    })),
  };
}
```

Ví dụ `safeItemsView` tạo các item mới; các giá trị chỉ gồm chuỗi/số nên không làm lộ tham chiếu lồng nhau mutable qua đường này. `Readonly` của TypeScript hữu ích nhưng không tự đóng băng object ở runtime. Cũng không nên luôn deep-copy mọi cấu trúc: chi phí cấp phát có thể cao; cần chọn theo quyền sở hữu, vòng đời và yêu cầu nhất quán.

## 12. Mapping có tốn hiệu năng không? Đánh đổi với DOD

Ánh xạ tạo object mới và đổi định dạng có chi phí CPU, bộ nhớ và garbage collection. Nhưng việc **bỏ hoàn toàn ranh giới** để tiết kiệm một phép copy có thể gây coupling, rò rỉ dữ liệu hoặc lỗi quyền khó sửa. Nên đánh giá **tổng chi phí của đường xử lý**:

| Đường xử lý | Thiết kế thường hợp lý | Cân nhắc hiệu năng |
|---|---|---|
| API trả một đơn | Mapper từ record/read model sang DTO | Chi phí tạo vài object thường nhỏ so với I/O mạng/DB; cần đo |
| API trả hàng nghìn đơn | Query chỉ lấy trường cần, ánh xạ theo lô | Tránh N+1, object không dùng, payload quá lớn |
| Export hàng triệu bản ghi | Streaming/iterator/chunk và output schema | Không giữ toàn bộ DTO trung gian trong RAM |
| Tính toán vector số nội bộ | SoA/typed array, xử lý theo lô | Không ép mọi vòng lặp nóng dựng DTO |
| ECS mô phỏng | Component store tối ưu cho system | Map sang DTO khi ra API, không serialize thẳng archetype/chunk |
| Giao thức nhị phân hiệu năng cao | Schema rõ và bộ đệm có bố cục được version hóa | Kiểm soát padding, alignment, endian, lifetime, ownership |

### 12.1. Mapping tại ranh giới, không mapping mỗi bước trong vòng lặp

Ví dụ một system ECS xử lý 100.000 thực thể bằng các mảng `positionX`, `positionY`, `velocityX` và `velocityY`. Không cần biến từng thực thể thành object HTTP ở mỗi frame rồi mới tính chuyển động. Chỉ nên dựng DTO cho thực thể hoặc nhóm thực thể mà API thực sự gửi, tại **thời điểm xuất dữ liệu**.

```ts
type PositionColumns = Readonly<{
  ids: ReadonlyArray<string>;
  x: Float32Array;
  y: Float32Array;
}>;

type PositionDto = Readonly<{
  id: string;
  x: number;
  y: number;
}>;

function toPositionDtos(
  columns: PositionColumns,
  selectedIndices: ReadonlyArray<number>
): PositionDto[] {
  const count = columns.ids.length;
  if (columns.x.length !== count || columns.y.length !== count) {
    throw new Error("Các cột vị trí không cùng độ dài");
  }

  return selectedIndices.map((index) => {
    if (!Number.isInteger(index) || index < 0 || index >= count) {
      throw new Error("Chỉ số thực thể không hợp lệ");
    }
    return {
      id: columns.ids[index],
      x: columns.x[index],
      y: columns.y[index],
    };
  });
}
```

Hàm này **chỉ** chuyển những thực thể được chọn thành response DTO. Các buffer vẫn dùng bố trí SoA cho đường quét nóng. Ở hệ thống thực tế, phải xác định `selectedIndices` dựa trên phân quyền, giới hạn số phần tử, bảo đảm snapshot nhất quán và chính sách xử lý `NaN`/`Infinity` (JSON không biểu diễn các giá trị này như số bình thường). `Float32Array` có độ chính xác số thực giới hạn.

### 12.2. Batching, cache và SIMD không thay thế contract

Batching giảm overhead khi nhiều item dùng chung một thao tác; một số bố trí liên tục hỗ trợ locality và có thể thuận lợi cho SIMD. Nhưng việc xử lý nhanh hơn không đồng nghĩa API được phép lộ layout nội bộ. Nếu phải cung cấp nhị phân để tối ưu, hãy **định nghĩa một schema nhị phân bên ngoài** có version, đơn vị, thứ tự byte và giới hạn, rồi ánh xạ từ bộ đệm nội bộ sang schema ấy. Không nên gửi vùng nhớ tùy ý rồi bắt consumer suy đoán.

Quyết định tối ưu phải dựa trên đo lường: thời gian truy vấn, thời gian mapping, kích thước response, số object tạo, cấp phát, độ trễ p95/p99, khả năng cache và chi phí serialize. Cải thiện đường xử lý phải giữ **đúng ngữ nghĩa và bảo mật**.

## 13. Kiểm thử contract và kiểm chứng mapper

Có thể tách kiểm thử theo ranh giới:

1. **Input validation tests:** dữ liệu hợp lệ; sai kiểu; thiếu trường; trường thừa; trường mà người gọi cố sửa trái phép; giới hạn chiều dài/kích thước.
2. **Output allowlist tests:** response chỉ chứa trường được phê duyệt và không lộ `internalRiskScore`, `internalNote`, `ownerUserId`.
3. **Mapping semantics tests:** trạng thái nội bộ → trạng thái công khai; epoch milliseconds → ISO UTC; đơn vị tiền và giá lịch sử; `null`/missing.
4. **Authorization/ownership tests:** không đọc hoặc sửa đơn người khác; quyền khác nhau nhận những view khác nhau.
5. **Concurrency tests:** hai yêu cầu cùng version; chỉ một ghi có điều kiện thành công; không ghi đè cập nhật mới.
6. **Contract/version tests:** schema response v1 vẫn không đổi khi refactor storage; v2 tuân hợp đồng riêng.
7. **Integration tests:** serialization, API status/error code, giới hạn phân trang, truy vấn join và dữ liệu thực tế.
8. **Performance tests:** số bản ghi lớn; batch mapping, export streaming, kích thước payload và phân bổ chi phí I/O so với mapping.

### Ví dụ kiểm thử allowlist và mass assignment

Các lệnh dưới đây dùng các kiểu/hàm của những mục trước:

```ts
const sampleOrder: OrderRecord = {
  id: "order-42",
  ownerUserId: "user-7",
  state: "PICKING",
  createdAtMs: Date.parse("2026-01-10T09:30:00.000Z"),
  version: 3,
  shippingAddress: {
    recipient: "Mai",
    line1: "Số 5 Đường A",
    city: "TP.HCM",
  },
  lines: [{
    sku: "BOOK-A",
    quantity: 2,
    salePriceMinor: 120_000,
  }],
  internalRiskScore: 0.8,
  internalNote: "Không đưa ra API",
};

const response = toOrderResponseV1(sampleOrder);
const serialized = JSON.stringify(response);
if (serialized.includes("internalRiskScore") ||
    serialized.includes("internalNote") ||
    serialized.includes("ownerUserId")) {
  throw new Error("Response rò rỉ trường nội bộ");
}
if (response.status !== "preparing" ||
    response.totalMinor !== 240_000) {
  throw new Error("Ánh xạ response sai ngữ nghĩa");
}

const injected = parseChangeAddressBody({
  shippingAddress: {
    recipient: "Mai",
    line1: "Số 5 Đường B",
    city: "TP.HCM",
  },
  state: "SHIPPED",
});
if (injected.ok) {
  throw new Error("Parser không được nhận trường state từ client");
}
```

Các bài kiểm thử này hỗ trợ phát hiện lỗi, nhưng **không thay thế** rà soát quyền truy cập và kiểm thử tại endpoint thực. Cũng cần kiểm tra không có nơi khác trả nguyên `sampleOrder` hoặc log/serialize record nhạy cảm bằng một đường đi khác.

## 14. Những nhầm lẫn thường gặp

**“Dùng DTO chỉ là đổi tên trường.”** Không. DTO xác định hợp đồng công khai, phạm vi dữ liệu, quyền và ngữ nghĩa độc lập với cách lưu nội bộ.

**“Đặt `private` hoặc `Readonly` trong TypeScript thì serialize an toàn.”** Không. Quy tắc kiểu biên dịch không tự quyết định trường JSON nào được gửi. Cần mapper/serializer có allowlist phù hợp.

**“Có mapper rồi không cần validate input.”** Sai. Mapper chỉ an toàn khi có hợp đồng đầu vào được kiểm tra tại trust boundary; kiểu TypeScript không xác thực dữ liệu HTTP runtime.

**“Có input schema rồi không cần kiểm tra phân quyền.”** Sai. Một request hợp lệ về cấu trúc vẫn có thể cố sửa bản ghi không thuộc người gọi hoặc yêu cầu thay đổi không được phép.

**“Bỏ trường nhạy cảm ở giao diện client là đủ.”** Sai. Dữ liệu đã trả về client vẫn có thể bị xem qua network/debug tools. Server phải giới hạn từ nguồn trả.

**“Bất cứ nơi nào cũng phải copy toàn bộ dữ liệu.”** Không. Mapping có thể chọn vài trường, stream theo chunk hoặc dùng adapter; chi phí sao chép phải được cân đối với bất biến và quyền sở hữu.

**“Thay đổi schema database đồng nghĩa phải nâng phiên bản API.”** Không nhất thiết. Nếu ngữ nghĩa bên ngoài giữ nguyên, mapper có thể che giấu thay đổi nội bộ. Chỉ thay API khi hợp đồng công khai thực sự đổi.

**“Dùng ECS/SoA thì không thể có API rõ ràng.”** Sai. Có thể giữ biểu diễn tối ưu trong lõi và chuyển thành contract ổn định tại ranh giới, chỉ cho dữ liệu được yêu cầu.

## 15. Bài tập thực hành

### Tình huống A — API hồ sơ người dùng

Record nội bộ có `id`, `email`, `displayName`, `passwordHash`, `roles`, `lastLoginIp`. Trang công khai chỉ cần ID, tên hiển thị và avatar. Một API hiện trả nguyên record rồi client tự ẩn trường.

> **Gợi ý:** Tạo `PublicProfileV1` chỉ gồm các trường được phép, mapper output theo allowlist; phân quyền riêng cho API “hồ sơ của chính tôi”. Không gửi `passwordHash` hoặc `lastLoginIp` rồi dựa vào UI để che.

### Tình huống B — Mass assignment khi sửa đơn

Endpoint `PATCH /orders/:id` cho phép đổi địa chỉ giao hàng, nhưng code dùng `{ ...order, ...request.body }`. Người gọi thêm `state: "SHIPPED"`.

> **Gợi ý:** Parse input chỉ chấp nhận địa chỉ, lấy người dùng từ ngữ cảnh xác thực, biến thành command, kiểm tra trạng thái và quyền, rồi thực hiện ghi có điều kiện theo version. Không chép body trực tiếp lên entity.

### Tình huống C — Refactor lưu trữ

Backend đổi `createdAtMs` thành một kiểu timestamp khác và tách `state` thành hai trạng thái kỹ thuật. Mobile app cũ vẫn cần `placedAt` và `status`.

> **Gợi ý:** Giữ contract v1 qua output mapper. Chuyển kiểu timestamp về ISO UTC và ánh xạ các trạng thái nội bộ theo quy tắc rõ ràng. Chỉ giới thiệu API v2 khi ý nghĩa bên ngoài cần đổi.

### Tình huống D — 100.000 vị trí trong ECS

Vòng mô phỏng lưu vị trí trong SoA. API giám sát chỉ yêu cầu tọa độ của 100 thực thể đang hiển thị. Có nên đổi toàn bộ SoA thành một mảng object ở mỗi frame?

> **Gợi ý:** Không. Giữ SoA cho đường mô phỏng, xác định 100 ID/chỉ số được phép xem, rồi dựng DTO cho đúng tập được yêu cầu ở ranh giới xuất. Nếu dữ liệu được cập nhật đồng thời, phải xác định snapshot hoặc quy tắc đọc nhất quán.

## Kết luận

**Ánh xạ tại ranh giới thay vì để cấu trúc nội bộ lan ra ngoài** là cách giữ cho **hợp đồng API phục vụ nhu cầu thực của consumer**, thay vì trở thành ảnh chụp của database, object nội bộ hoặc bố trí bộ nhớ. Ở chiều vào, hãy parse/validate rồi tạo command có trường và quyền được phép; ở chiều ra, hãy xây DTO theo **allowlist**, chuẩn hóa kiểu, đơn vị và ngữ nghĩa, bảo vệ thông tin nhạy cảm. Đặt quy tắc nghiệp vụ, phân quyền và ghi có điều kiện ở đúng lớp chịu trách nhiệm; tránh để mapper vô tình làm thay công việc đó. Nhờ ranh giới tường minh, DOP giữ được dữ liệu rõ hợp đồng, logic dễ kiểm thử và ít mutation chia sẻ, trong khi DOD có thể tối ưu SoA, ECS, batch hoặc SIMD ở lõi mà không buộc API công khai thay đổi theo mỗi lần tối ưu nội bộ.
