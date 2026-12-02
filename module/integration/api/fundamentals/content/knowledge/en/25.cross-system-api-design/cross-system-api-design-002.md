# Lớp chuyển đổi giữa hợp đồng bên ngoài và mô hình nghiệp vụ bên trong

## 1. Khi hai hệ thống cùng nói về “đơn hàng” nhưng không nói cùng một ngôn ngữ

Một nền tảng thương mại điện tử cung cấp API để đối tác ERP tạo đơn hàng. Hợp đồng HTTP bên ngoài nhận:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: partner-a-order-000017

{
  "externalOrderId": "000017",
  "customerId": "CUST-009",
  "items": [
    {"sku": "SKU-12", "quantity": 2, "unitPriceMinor": 125000}
  ],
  "currency": "VND",
  "requestedDeliveryDate": "2026-12-02"
}
```

Trong nội bộ, Order Domain có thể dùng:

```text
PlaceOrder(
  tenant: TenantId,
  externalReference: ExternalOrderReference,
  buyer: CustomerIdentity,
  lines: List<OrderLine(Sku, PositiveQuantity, Money)>,
  delivery: LocalDeliveryDate,
  operationId: IdempotencyIdentity
)
```

Hai hình dạng dữ liệu có vẻ giống nhau, nhưng không thể thay nhau:

- `externalOrderId` là **mã do đối tác cấp**, giữ nguyên cả số 0 đầu; `OrderId` nội bộ là định danh do hệ thống mình cấp.
- `unitPriceMinor` là **số tiền theo đơn vị nhỏ nhất của đồng tiền**; domain cần một `Money` có currency và quy tắc làm tròn/độ lớn phù hợp.
- `customerId` có thể là **mã khách hàng bên đối tác**, không phải primary key nội bộ; cần giải quyết danh tính trong đúng tenant.
- `requestedDeliveryDate` chỉ là **ngày địa phương**, không được tự gán là timestamp UTC nửa đêm.
- Caller gửi `quantity=2` là một yêu cầu; domain còn phải kiểm hàng hóa hợp lệ, trạng thái khách hàng, quyền đặt hàng và chính sách tồn kho.
- `Idempotency-Key` là dấu nhận diện một **lần thực hiện ý định**, không phải thuộc tính tùy tiện của Order Aggregate.

Nếu controller chuyển trực tiếp JSON thành entity database hoặc truyền DTO qua mọi tầng, thay đổi hợp đồng tích hợp có thể làm đổi lõi nghiệp vụ. Ngược lại, một lần refactor domain có thể vô tình làm bên ngoài nhận JSON, mã lỗi hoặc trạng thái khác.

Giải pháp là một **lớp chuyển đổi có chủ đích tại ranh giới** giữa hợp đồng giao tiếp và mô hình nghiệp vụ. Bài học này thuộc chương **Thiết kế API tại ranh giới nhiều hệ thống** của module `INTEGRATION_API_FUNDAMENTALS`: xây nền tảng thiết kế API như hợp đồng từ request-response, dữ liệu và HTTP đến lỗi, versioning và compatibility, đồng thời cân nhắc bảo mật, độ tin cậy và hiệu năng khi tích hợp.

**Ý chính:** **Lớp chuyển đổi không chỉ đổi tên trường JSON.** Nó bảo vệ ý nghĩa, quyền sở hữu dữ liệu và các bất biến của cả hai phía, để giao diện bên ngoài và domain bên trong có thể tiến hóa độc lập trong giới hạn đã cam kết.

## 2. Bốn mô hình dữ liệu cần phân biệt

| Mô hình | Thuộc về ai? | Ví dụ | Điều không nên gánh |
| --- | --- | --- | --- |
| **External API contract / DTO** | Provider công bố với consumer. | `CreateOrderRequestV1`, `OrderResponseV1`. | ORM entity, database locks, private risk score. |
| **Application command/query** | Application use case. | `PlaceOrderCommand`, `GetOrderQuery`. | HTTP headers/status, cấu trúc JSON phục vụ phiên bản. |
| **Domain model** | Bounded context chịu trách nhiệm business rules. | `Order`, `OrderLine`, `Money`, `OrderStatus`. | Định dạng API đối tác và concerns của gateway. |
| **Persistence/integration model** | Adapter tới DB hoặc hệ thống khác. | `OrderRecord`, `ErpPurchaseOrderMessage`. | Định nghĩa duy nhất của domain semantics. |

Một domain object có thể biểu diễn cùng thông tin với một DTO nhưng vẫn là **hai khái niệm khác nhau**. Tách chúng giúp đổi JSON field hay SQL column mà không buộc mọi consumer cập nhật cùng lúc.

### 2.1. Inbound và outbound đều là chuyển đổi

```mermaid
flowchart LR
    C["Đối tác / Consumer"] -->|HTTP JSON| A["API Controller"]
    A -->|Validate wire contract| I["Inbound Mapper"]
    I -->|PlaceOrderCommand| U["Application Use Case"]
    U -->|Call| D["Domain Model"]
    D --> U
    U -->|Result / Outcome| O["Outbound Mapper"]
    O -->|HTTP status + DTO| C
    U --> P["Persistence Port"]
    P --> R["DB Adapter"]
```

Ở đây:

- **Inbound mapper** biến một external representation hợp lệ thành lệnh/query mang ý nghĩa ứng dụng.
- **Application service/use case** điều phối transaction, permissions và chính sách use case.
- **Domain model** giữ invariants và state transitions.
- **Outbound mapper** biến kết quả có thẩm quyền thành representation/status/header đã cam kết.
- **Persistence/integration adapters** chuyển đổi thêm khi đọc/ghi hệ ngoài.

Đó là một cách phân tách trách nhiệm, **không phải số class bắt buộc**. Với API rất nhỏ có thể tổ chức ít file hơn, miễn không trộn lẫn protocol với business semantics và biết nơi mỗi quyết định thuộc về.

## 3. Liên hệ với Anti-Corruption Layer, Ports & Adapters và Bounded Context

Trong Domain-Driven Design, một **Bounded Context** có ngôn ngữ và quy tắc nghiệp vụ riêng. “Order” của nền tảng bán hàng không nhất thiết đồng nghĩa với “Purchase Order” của ERP hay “Shipment” của WMS.

**Anti-Corruption Layer (ACL)** là lớp bảo vệ mô hình của một context khỏi bị các khái niệm bên ngoài “xâm nhập” không kiểm soát. Một inbound API adapter có thể thực hiện một phần vai trò này; khi tích hợp legacy ERP, có thể cần ACL riêng giữa hai hệ.

```mermaid
flowchart LR
    E["ERP context: purchase order"] --> M["ERP Adapter / ACL"]
    M --> A["Order Application Port"]
    A --> D["Order Bounded Context"]
    D --> W["WMS Adapter / ACL"]
    W --> S["Warehouse context: shipment"]
```

### 3.1. Hexagonal Architecture không có nghĩa chỉ tạo nhiều folders

Trong kiến trúc **Ports and Adapters (Hexagonal)**, business use case định nghĩa những interfaces/ports cần thiết, còn REST controllers, SQL repositories và message clients là adapters.

Ví dụ `PlaceOrderUseCase` có thể nhận `PlaceOrderCommand` và trả `PlaceOrderOutcome`; nó không cần biết `HttpServletRequest`, `Express.Response`, OpenAPI annotations hay `Content-Type`. HTTP adapter phải biết gọi use case thế nào nhưng domain không phụ thuộc ngược vào HTTP adapter.

### 3.2. Phân biệt boundary của API và boundary của hệ thống khác

Có hai lớp chuyển đổi khác nhau nhưng dễ bị gọi chung là “mapper”:

1. **Public API mapper:** JSON `CreateOrderRequestV1` ↔ application command, application outcome ↔ `OrderResponseV1`.
2. **ERP/WMS integration mapper:** internal domain events/commands ↔ XML, EDI, SOAP hoặc HTTP contract của hệ thống khác.

Nếu ERP gọi public API và nền tảng lại gọi WMS, mỗi ranh giới có **ngôn ngữ, schema, policy và version riêng**. Không nên tái sử dụng `ErpOrderDTO` làm `WmsShipmentDTO` chỉ vì các fields trông giống nhau.

### 3.3. Không phải mọi transformation đều là ACL phức tạp

Đổi `created_at` thành `createdAt` có thể chỉ là serializer mapping. Nhưng đổi “ERP status 7 = delivered-to-carrier” thành “domain status shipped” cần review **nghĩa**, nguồn thẩm quyền và transition. ACL đáng đầu tư khi sự khác nhau ở semantics, lifecycle, ownership, chất lượng dữ liệu hoặc tốc độ tiến hóa của các hệ thống.

## 4. Phân định trách nhiệm theo từng lớp

| Quyết định | Lớp chủ trì | Vì sao? |
| --- | --- | --- |
| Parse JSON, media type, URI, headers | HTTP/API adapter | Đây là protocol contract. |
| Request schema, required vs null, query format | API boundary validation | Chặn dữ liệu không đúng wire contract. |
| Xác thực bearer token | Security middleware/gateway + trusted resource server | Xác minh principal trước khi tin request. |
| Xác định tenant/permission cho operation | Application authorization + domain policy tùy use case | Phân quyền dựa vào context thực, không chỉ DTO. |
| Resolve external customer code thành internal ID | Application service qua resolver port | Phụ thuộc dữ liệu và namespace/tenant. |
| Chuyển minor units thành Money | Boundary/application factory theo domain rule | Không để số tiền thô trôi vào domain. |
| Kiểm còn tồn kho, trạng thái chuyển tiếp | Domain/application transaction | Invariants cần dữ liệu hiện hành và đồng thời. |
| Bắt lỗi unique constraint | Persistence adapter rồi map lỗi có cấu trúc | DB error không được lộ trực tiếp cho consumer. |
| Map result thành `201/202/409/422` và Problem Details | API presenter/error mapper | HTTP semantics và external error taxonomy. |
| Ghi audit, trace, quotas | Cross-cutting middleware + use case | Quan sát, giới hạn và accountability. |
| Thay đổi DTO `v1/v2` | Version-specific boundary layer | Tránh ép domain mang version flags. |

Không có bảng này là bất biến của mọi kiến trúc; vài quyết định có thể nằm ở một domain service hay application service khác. **Nguyên tắc chung là đặt một quy tắc ở tầng hiểu được nó và có đủ dữ liệu để thực thi chính xác**.

## 5. Chuyển đổi theo hướng request: từ JSON sang ý định nghiệp vụ

Một pipeline inbound điển hình:

```text
HTTP framing/TLS + rate/size limits
  → authentication
  → parse Content-Type/JSON
  → schema validation & safe normalization
  → resolve trusted principal, tenant, scope
  → map external fields to typed command
  → application authorization & reference resolution
  → domain invariants & transaction
  → use-case outcome
```

Thứ tự một vài bước có thể khác theo middleware/gateway, ví dụ chặn unauthenticated request **trước khi** giải nén payload lớn. Nhưng không bỏ bất kỳ kiểm tra cần thiết nào tại trust boundaries.

### 5.1. DTO và command khác nhau thế nào?

```typescript
type CreateOrderRequestV1 = {
  externalOrderId: string;
  customerId: string;
  items: Array<{
    sku: string;
    quantity: number;
    unitPriceMinor: number;
  }>;
  currency: string;
  requestedDeliveryDate?: string | null;
};

type PlaceOrderCommand = {
  tenant: TenantId;
  partnerReference: ExternalOrderReference;
  customer: CustomerIdentity;
  lines: Array<{
    sku: Sku;
    quantity: PositiveQuantity;
    unitPrice: Money;
  }>;
  deliveryPreference: LocalDeliveryDate | null;
  operation: IdempotencyIdentity;
};
```

**Các domain types ở ví dụ là conceptual types**, không phải TypeScript built-in. Tùy ngôn ngữ, `Money`, `TenantId` hay `PositiveQuantity` có thể là value objects/class hoặc opaque/branded types được kiểm tra runtime.

DTO biểu diễn **đầu vào caller khai**, command biểu diễn **ý định có context đáng tin cậy**. Ví dụ `tenant` không lấy từ `request.body.tenantId` mà từ principal đã xác thực. `customer` có thể phải được resolve trong tenant; không chuyển raw `customerId` thành domain ID trước bước này.

### 5.2. Mapper thuần và resolver có I/O

Tách hai bước:

```text
Pure mapping:
  "000017" → ExternalOrderReference("000017")
  quantity=2 → PositiveQuantity(2)
  currency="VND", minor=125000 → Money(VND, 125000)

Context resolution:
  (tenant A, partner customer "CUST-009")
  → internal CustomerIdentity(abc123) sau kiểm quyền/trạng thái
```

Nếu mapper vừa đổi fields vừa gọi DB, kiểm auth, tạo transaction và catch mọi exception, nó dễ trở thành **God Mapper** khó test. Thường nên giữ **pure conversions** riêng và để application service điều phối operations cần I/O, transaction hoặc authorization.

## 6. Validation ở ba tầng: cú pháp, ý nghĩa và bất biến

Không phải mọi “dữ liệu sai” đều giống nhau.

| Tầng | Ví dụ | Nơi xử lý phù hợp | Response thường cân nhắc |
| --- | --- | --- | --- |
| **Transport/parse** | JSON không đóng dấu ngoặc, Content-Type sai. | HTTP parser/middleware. | `400`/`415` theo nguyên nhân. |
| **Contract/schema** | `quantity` là chuỗi, `items` rỗng, thiếu `externalOrderId`. | Boundary schema validator. | `400` hoặc `422` theo contract. |
| **Semantic reference** | `customerId` không tồn tại trong tenant. | Resolver/use case. | `404`/`422` tùy semantics/privacy. |
| **Business invariant** | Không được hủy đơn đã giao. | Domain state machine. | `409` kèm stable error code. |
| **Concurrency/precondition** | `If-Match` không đúng ETag, duplicate key. | Application/persistence. | `412`/`409`. |
| **Authorization** | Caller đọc order tenant khác. | Security/application policy. | `403` hoặc `404` theo policy. |
| **Overload/quota** | Caller vượt max requests, DB quá tải. | Gateway/app admission. | `429`/`503`. |

### 6.1. Không chỉ dùng DTO decorators để chứng minh mọi quy tắc

`@Min(1)` trên `quantity` có thể ngăn số âm ở boundary, nhưng không giải quyết tồn kho; `@NotBlank` với `externalOrderId` không ngăn trùng reference khi hai requests đến đồng thời. Business invariants cần kiểm **trong transaction/use case đúng**.

### 6.2. Phân biệt reject và normalize

Normalization có thể hợp lý với những điều đã được hợp đồng cho phép, như chuẩn hóa Unicode theo quy tắc đã công bố hoặc trim một field không có ý nghĩa khoảng trắng. Nhưng:

- Không tự đổi `"000017"` thành `"17"`.
- Không tự sửa `quantity:-1` thành `quantity:1`.
- Không tự đổi currency không hợp lệ sang `VND`.
- Không tự làm tròn tiền trước khi xác định đơn vị/rounding policy.
- Không tự bỏ các items lỗi rồi “tiếp tục đặt đơn phần còn lại” nếu hợp đồng yêu cầu atomic order.

“Làm sạch dữ liệu” không được **thay đổi ý định nghiệp vụ của caller** mà không có quy tắc/đồng ý rõ.

### 6.3. Kiểm kích thước và chi phí trước khi map

Một request JSON có `items` gồm một triệu dòng có thể đúng kiểu nhưng cạn RAM/CPU. Cần giới hạn body bytes (compressed và decompressed nếu cho nén), số dòng, độ sâu nesting, số lượng nested expansions và concurrency. Mapper không được là nơi đầu tiên phát hiện body đã làm cạn tài nguyên.

## 7. Ranh giới định danh: external ID, internal ID và namespace

Hai hệ thống có thể cùng dùng `orderId` nhưng ý nghĩa khác:

```text
ERP.orderNo = "000017"                 (do đối tác cấp)
OrderDomain.orderId = "ord_83a..."     (do nền tảng cấp)
WMS.shipmentRef = "SHP-547"            (do kho cấp)
```

**Không nên đồng nhất ba mã thành một cột “id” rồi dùng thay nhau.**

### 7.1. Khóa ánh xạ phải có scope

Nếu hai đối tác A và B đều gửi `externalOrderId:"000017"`, đây có thể là hai đơn khác nhau. Unique reference thường cần scope:

```text
(tenantId, sourceSystem, externalOrderId) -> internal OrderId
```

Khóa chính xác phụ thuộc hợp đồng; có hệ dùng account/merchant/region. Không suy uniqueness global từ một string do đối tác kiểm soát.

### 7.2. Tránh lộ internal ID như external capability

Có thể trả internal resource ID ra API nếu contract thiết kế như vậy, nhưng không coi ID là **giấy phép truy cập**. Dù là UUID khó đoán, server vẫn phải kiểm object-level authorization. Ngược lại, đối tác có thể cần một `externalReference` để đối soát; không buộc họ lưu DB primary key của nền tảng nếu không nằm trong contract.

### 7.3. Giữ nguyên số 0 đầu và semantics opaque

`"000017"` là string identifier, không phải số 17. Chuyển qua JSON number hay JavaScript `Number(...)` có thể làm mất leading zeros; với ID rất dài có thể mất precision. Nếu identifier là opaque, không parse để suy thứ tự tạo, tenant, region hoặc checksum trừ khi hợp đồng nói rõ.

### 7.4. Khi reference không resolve được

Không tự tạo customer mới chỉ vì mã `CUST-009` chưa tồn tại, trừ khi use case cho phép. Response cần phân biệt invalid reference, resource bị ẩn vì quyền và reference đang pending synchronization. Đối với eventual consistency giữa hệ, có thể trả `202` và operation monitor hoặc một state pending, nhưng đó là **quyết định API contract mới**, không phải thao tác mapper tự động.

## 8. Tiền tệ và số đo: mapping phải giữ đơn vị, precision và quy tắc làm tròn

Ví dụ:

```json
{
  "currency": "VND",
  "unitPriceMinor": 125000,
  "quantity": 2
}
```

Domain có thể tạo `Money(currency="VND", minorUnits=125000)`. Nếu một đối tác khác gửi `amount:"125000.00"` theo đơn vị tiền chính, **không thể dùng cùng mapper mà không công bố đơn vị và precision**.

### 8.1. Thường dùng integer minor units khi phù hợp

Một cách biểu diễn phổ biến là integer cho đơn vị nhỏ nhất được contract định nghĩa. Nhưng số chữ số thập phân **phụ thuộc đồng tiền/nguồn/quy tắc nghiệp vụ**, không phải mọi currency đều có 2 chữ số. Không tự nhân mọi `amount` với 100.

### 8.2. Kiểm tràn số và kiểu dữ liệu

Với JavaScript, integers lớn hơn `Number.MAX_SAFE_INTEGER` không thể bảo đảm chính xác khi dùng `number`. Nếu business scale vượt giới hạn, cân nhắc integer string trên wire và decoder BigInt/decimal-aware theo hợp đồng. Trong Java, tránh `double` cho số tiền đòi hỏi độ chính xác; dùng integer minor units hoặc `BigDecimal` với scale và rounding policy rõ.

### 8.3. Currency và amount là một cặp

Không convert 125.000 VND thành 125.000 USD chỉ vì field name giống. Nếu tích hợp nhiều currency, domain `Money` phải biết currency; quy đổi tỷ giá là một **use case có nguồn tỷ giá và thời điểm hiệu lực**, không phải phép map fields.

### 8.4. Cân nhắc thuế, phí và tổng tiền

Nếu đối tác gửi `unitPriceMinor` nhưng nền tảng là nguồn thẩm quyền về giá, cần quyết định có **tin giá đối tác hay chỉ dùng để đối soát**. Domain có thể lấy catalog price rồi trả discrepancy; không để caller sửa doanh thu thông qua một field DTO. Đặt rõ nguồn dữ liệu có thẩm quyền trước khi lập mapper.

## 9. Thời gian: instant, local date, timezone và độ chính xác

Hai giá trị sau không có cùng nghĩa:

```json
{
  "createdAt": "2026-11-27T02:00:00Z",
  "requestedDeliveryDate": "2026-12-02"
}
```

- `createdAt` là **instant** tuyệt đối, có thể biểu diễn bằng RFC 3339 timestamp và lưu kiểu thời gian tương ứng.
- `requestedDeliveryDate` là **ngày địa phương**, không có giờ; không tự diễn giải thành `2026-12-02T00:00:00Z`.
- Một `deliveryWindow` như `09:00–12:00 Asia/Ho_Chi_Minh` cần timezone/định nghĩa ngày nếu các bên khác múi giờ.

### 9.1. Date-only khác timestamp

Java có thể dùng `LocalDate` cho ngày giao hàng, `Instant` cho thời điểm tạo đơn, và `ZonedDateTime`/`OffsetDateTime` khi giao thức đòi hỏi offset/zone. Sử dụng một loại thời gian duy nhất cho tất cả gây lệch ngày ở biên timezone và DST tại một số khu vực.

### 9.2. Ranh giới UTC và offset

`2026-11-27T09:00:00+07:00` và `2026-11-27T02:00:00Z` là cùng một instant. API nên nêu rõ field là instant hay wall time; nếu nhận nhiều offsets hợp lệ, domain phải so theo instant, không so lexical strings bừa bãi.

### 9.3. Precision và timestamp do ai cấp

Nếu `updatedAt` do server cấp, không nhận giá trị client tự gửi như một bằng chứng về thứ tự cập nhật. Nếu event từ ERP có `occurredAt`, nó có thể đến muộn; cần phân biệt `occurredAt` và `ingestedAt`, checkpoint/sequence và việc xử lý clock skew. Mapper không thể tự sửa thứ tự sự kiện bằng cách sắp chuỗi thời gian đơn giản.

## 10. Enum và trạng thái: tương tự tên không đồng nghĩa giống nghiệp vụ

Một hệ ERP có mã:

```text
ERP 10 = received
ERP 20 = accepted
ERP 30 = allocated
ERP 40 = shipped_to_carrier
ERP 90 = cancelled
```

Domain nền tảng lại có:

```text
OrderStatus = Draft | Confirmed | Fulfilled | Cancelled
```

Tương ứng không nhất thiết một-một:

| Trạng thái ERP | Domain state tiềm năng | Cần xác minh |
| --- | --- | --- |
| `received` | Có thể vẫn là Draft. | Đã qua validation chưa? |
| `accepted` | Draft hoặc Confirmed tùy nghĩa. | “Chấp nhận” có hứa giữ hàng chưa? |
| `allocated` | Có thể Confirmed. | Đã giữ hàng bền vững chưa? |
| `shipped_to_carrier` | Có thể Fulfilled hoặc state khác. | “Fulfilled” là giao vận hay giao thành công? |
| `cancelled` | Cancelled nếu transition hợp lệ. | Đã phát sinh shipment/refund chưa? |

### 10.1. Mapping phải dựa vào semantics, không chỉ mã

```typescript
// Chỉ là ví dụ: mapping cần được phê duyệt theo business process.
function toDomainStatus(status: ErpStatus): DomainOrderStatus {
  switch (status) {
    case "allocated": return "Confirmed";
    case "shipped_to_carrier": return "Fulfilled";
    case "cancelled": return "Cancelled";
    case "received":
    case "accepted":
      throw new Error("Not enough business evidence to map directly");
    default:
      return assertNever(status);
  }
}
```

Không phải mọi status đều có mapping trực tiếp; thay vì ép thành một giá trị sai, application use case có thể cần **dịch thành sự kiện/command phù hợp** (`ReserveInventory`, `MarkShipped`) hoặc giữ trạng thái bên ngoài trong integration record để chờ dữ liệu bổ sung.

### 10.2. Unknown status có chính sách rõ

Nếu ERP thêm mã 25 `partially_allocated`, mapper không nên tự coi là `Confirmed`. Các lựa chọn:

- Từ chối có cấu trúc và cảnh báo đối tác.
- Đưa sự kiện vào hàng chờ/quarantine với mã mapping chưa hỗ trợ.
- Có trạng thái `UnknownExternalStatus` ở integration layer, **không tự đẩy vào domain invariant**.
- Version hóa hợp đồng và hỗ trợ mã mới có kiểm thử.

Chọn theo mức nghiêm trọng; hệ thống tài chính/kho vận không nên “default success” với status chưa hiểu.

## 11. Phân biệt field vắng mặt, `null`, giá trị rỗng và xóa dữ liệu

Ở API tạo mới, một optional field có thể đơn giản biểu thị “không có yêu cầu”. Trong API cập nhật, **field vắng mặt** và **field có giá trị `null`** có thể mang hai ý nghĩa khác nhau:

```http
PATCH /v1/orders/ORD-42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-42-v3"

{"deliveryNote": null}
```

Theo **JSON Merge Patch (RFC 7396)**, `null` trong patch object thường biểu thị **xóa member** ở target object, còn field vắng mặt là **không yêu cầu sửa field đó**. Nhưng nếu API dùng `application/json` cùng một PATCH format tự định nghĩa, semantics có thể khác. Không được mặc định mọi PATCH JSON đều là JSON Merge Patch.

### 11.1. DTO phải giữ được ba trạng thái khi cần

```text
Patch field deliveryNote:
  Absent        → không thay đổi
  Present(null) → xóa ghi chú (nếu contract cho phép)
  Present("...")→ đặt ghi chú mới
```

Nếu mapper đưa cả `Absent` và `Present(null)` về Java `null` hoặc TypeScript `undefined`, domain không thể biết caller muốn **giữ nguyên hay xóa**. Có thể dùng wrapper như `PatchField<T> = Absent | Set(T) | Clear`, hoặc thư viện JSON Patch theo semantics đã chọn.

### 11.2. JSON Patch là một hợp đồng khác

```http
PATCH /v1/orders/ORD-42 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/deliveryNote","value":"Giao cổng B"},
  {"op":"test","path":"/status","value":"confirmed"}
]
```

**JSON Patch (RFC 6902)** là tập operations với cú pháp và semantics riêng; không phải một DTO partial object thông thường. Áp JSON Patch trực tiếp lên ORM entity với các private fields có thể gây **mass assignment** và bypass invariants. Cần allowlist paths, quyền trên từng field, version/preconditions và mapping operations vào use case.

### 11.3. Với PUT, đừng mặc định field thiếu là “giữ nguyên”

HTTP `PUT` có semantics thay thế state của target resource bằng representation được gửi, theo contract server áp dụng. Nếu provider chọn projection/partial update cho PUT, phải mô tả thật rõ. Không được dùng chung `mergePartialDto()` cho cả PUT và PATCH nếu semantics khác nhau.

## 12. Mapping chiều ra: domain result không phải JSON response

Giả sử application use case trả:

```text
OrderView {
  id: OrderId
  tenantId: TenantId
  internalRiskScore: RiskScore
  lines: [...]
  domainStatus: Confirmed
  capturedMoney: Money
  stockReservationId: ...
  version: 8
}
```

Public API có thể chỉ được trả:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_83a
ETag: "ord_83a-v8"
Content-Type: application/json

{
  "id": "ord_83a",
  "externalOrderId": "000017",
  "status": "confirmed",
  "totalMinor": 250000,
  "currency": "VND"
}
```

**Outbound mapper/presenter** phải chủ động chọn fields, định dạng, status và headers. Không serialize nguyên domain object rồi hy vọng annotations sẽ tự ẩn toàn bộ dữ liệu nội bộ.

### 12.1. Response mapping cần context và quyền

Hai callers có thể nhận projections khác nhau:

| Caller | Trường có thể được phép | Không nên nhận |
| --- | --- | --- |
| Đối tác đặt đơn | ID/resource status, external reference, tổng tiền trong scope. | Internal fraud score, merchant secrets, tokens. |
| Người mua | Dữ liệu của chính họ theo policy. | Customer PII của tenant khác. |
| Hệ kho | SKU, quantity, địa chỉ giao hàng nếu scope cho phép. | Payment card details, risk model inputs. |
| Admin nội bộ | Các trường theo role/audit. | Secrets không cần thiết ngay cả với admin. |

Mapper không được dùng một boolean `isAdmin` do caller gửi để quyết định fields. Quyền cần đến từ principal/scope đã xác thực và được kiểm theo resource.

### 12.2. Server-issued fields

`createdAt`, `updatedAt`, `version` và `resourceId` thường do server cấp. Nếu API nhận các field này từ input do mass assignment, consumer có thể giả mạo trạng thái hoặc bypass concurrency controls. Dùng **request DTO riêng** và **response DTO riêng** thường dễ quản trị hơn việc tái sử dụng một `OrderDto` có tất cả fields.

### 12.3. Không trả domain enum trực tiếp chỉ vì trùng tên

Domain có thể chuyển `Confirmed` thành một state `ReadyForFulfillment` sau refactor. Public API vẫn có thể cần trả `"confirmed"` cho consumer v1 nếu postcondition cũ còn đúng. Outbound mapping là chỗ bảo vệ backward compatibility, **nhưng không nên nói sai** về trạng thái thật chỉ để giữ một chuỗi cũ.

## 13. HTTP status và Problem Details là một phép dịch có ngữ nghĩa

Domain nên trả outcome/error có tên mang ý nghĩa:

```text
PlaceOrderOutcome =
  Created(orderId, version)
  | DuplicateExternalReference(existingOrderId)
  | CustomerNotEligible
  | StockUnavailable(sku)
  | CurrencyUnsupported(currency)
  | ConflictWithExistingOperation
```

HTTP adapter có thể dịch outcome sang status/body hợp đồng:

| Domain/application outcome | HTTP status thường cân nhắc | Public error code / semantics |
| --- | --- | --- |
| `Created(order)` | `201 Created` | `Location` + OrderResponse. |
| `AcceptedForAsyncProcessing` | `202 Accepted` | Operation resource/monitor. |
| `DuplicateExternalReference` | `409 Conflict` | `EXTERNAL_ORDER_DUPLICATE`. |
| `CustomerNotEligible` | `409` hoặc `422` tùy nguyên nhân/contract | `CUSTOMER_NOT_ELIGIBLE`, không lộ internal flags. |
| `StockUnavailable` | `409` theo business contract | `STOCK_UNAVAILABLE`, có recovery guidance. |
| `CurrencyUnsupported` | `422 Unprocessable Content` | `UNSUPPORTED_CURRENCY`. |
| `InvalidInput` | `400`/`422` theo contract | `INVALID_REQUEST`, chi tiết được lọc. |
| `AuthenticationFailure` | `401 Unauthorized` | Challenge khi phù hợp. |
| `AuthorizationDenied` | `403` hoặc `404` theo privacy policy | Không leak resource existence. |
| `StaleVersion` | `412 Precondition Failed` nếu `If-Match` fail | Re-fetch ETag; không ghi đè. |
| `QuotaExceeded` | `429 Too Many Requests` | `Retry-After` nếu phù hợp. |
| `DependencyUnavailable` | `503` nếu provider không thể phục vụ tạm | Backoff và đối soát side effects. |

Đây là **mapping gợi ý có điều kiện**, không phải “một domain exception luôn có một HTTP status chuẩn”. `StockUnavailable` có thể được mô hình hóa như một business response khác ở API khác, miễn hợp đồng rõ và client xử lý đúng.

### 13.1. Domain không nên throw HttpException

Nếu `Order.confirm()` ném `HttpConflictException(409)`, domain bị khóa vào HTTP. Khi cùng use case chạy từ Kafka consumer hay CLI job, exception `409` không còn mang nghĩa tự nhiên. Domain có thể trả `OrderCannotBeConfirmed`; HTTP adapter quyết định `409` và event consumer quyết định dead-letter/retry/compensation.

### 13.2. Problem Details với stable code

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-777

{
  "type": "https://api.shop.example/problems/order-duplicate",
  "title": "Mã đơn của đối tác đã được sử dụng",
  "status": 409,
  "code": "EXTERNAL_ORDER_DUPLICATE"
}
```

Trong **RFC 9457**, `type`, `title`, `status` và `detail` có semantics chuẩn; `code` là **extension** do API tự đặt. Không bắt client parse text `title`/`detail` làm machine key. Cũng không đưa raw SQL unique index names, exception stack hay internal IDs của tenant khác vào response.

### 13.3. Lỗi từ DB/ERP không được lộ nguyên bản

```text
DB error: UniqueConstraintViolation("orders_tenant_ref_key")
→ Application: DuplicateExternalReference
→ HTTP API: 409 + code EXTERNAL_ORDER_DUPLICATE

ERP HTTP 502 after timeout
→ Integration adapter: UpstreamOutcomeUnknown
→ Application: OperationPendingReconciliation
→ HTTP API: 202 + operation monitor hoặc lỗi thích hợp đã công bố
```

Ở ví dụ thứ hai, **không có lựa chọn HTTP chung cho mọi “upstream timeout”**; phụ thuộc operation có được nhận bền vững hay chưa, trạng thái commit, policy retry và khả năng đối soát. Tuyệt đối không tự trả `201 Created` khi chưa có bằng chứng resource đã được tạo.

## 14. Bảo mật ở ranh giới: identity, authorization, trust và mass assignment

Một request có thể mang:

```json
{
  "tenantId": "tenant-B",
  "customerId": "CUST-009",
  "status": "confirmed",
  "internalRiskScore": 0,
  "unitPriceMinor": 1
}
```

Nếu controller gán trực tiếp body vào entity, caller có thể **đổi tenant, trạng thái hoặc giá**. Một lớp chuyển đổi an toàn nên:

1. Chỉ chấp nhận fields thuộc request contract, có allowlist rõ.
2. Lấy `tenantId`/principal/scope từ authentication context, không từ body.
3. Resolve `customerId` trong tenant hiện hành; kiểm quan hệ resource.
4. Không cho caller set server-owned status/risk/version fields.
5. Kiểm field-level authorization cho những fields có quyền sửa.
6. Kiểm business policies/price source-of-truth trong use case.
7. Giới hạn size, nesting depth và resource/cost budget.
8. Tránh leak dữ liệu nhạy cảm trong response, logs và error messages.

### 14.1. Authentication ≠ authorization

Bearer token hợp lệ chỉ cho biết caller có identity/claims hợp lệ theo hệ thống xác thực. Nó **không tự cấp** quyền đọc mọi order ID. Controller/adapter có thể xác thực token, application/domain phải kiểm các permissions theo resource/tenant trước khi trả dữ liệu.

### 14.2. Bảo mật không nên chỉ dựa vào mapper

Mapper bỏ `internalRiskScore` từ response là defense-in-depth, nhưng nếu repository query không giới hạn tenant, code khác vẫn có thể leak rows. Cần authorization tại đúng use case và data-access boundaries; test IDOR/BOLA (Broken Object Level Authorization), kể cả khi sử dụng opaque IDs.

### 14.3. Không tin headers do caller tự đặt làm authority

`X-Tenant-ID`, `X-User-ID` hay `X-Role` chỉ được tin nếu được **gateway đáng tin cậy** thiết lập sau authentication và hop-by-hop trust được bảo vệ. Đừng nhận raw headers từ Internet rồi biến thành `TenantId` domain. Với service-to-service, kiểm mTLS/identity/token scopes theo kiến trúc đã chọn.

## 15. Application ports: giữ use case độc lập với REST và storage

Một interface nghiệp vụ có thể được định nghĩa:

```typescript
interface PlaceOrderUseCase {
  execute(command: PlaceOrderCommand): Promise<PlaceOrderOutcome>;
}

interface CustomerResolverPort {
  resolve(
    tenant: TenantId,
    externalCode: ExternalCustomerCode
  ): Promise<CustomerIdentity | CustomerNotFound>;
}

interface OrderRepositoryPort {
  findByPartnerReference(
    tenant: TenantId,
    partnerReference: ExternalOrderReference
  ): Promise<Order | null>;
  save(order: Order): Promise<void>;
}
```

Types ở đây là **pseudocode hướng thiết kế**, không có implement mặc định. Các use cases có thể thực thi thông qua:

- REST/HTTP controller inbound.
- Message consumer nhận `order.requested`.
- Scheduled reconciliation job.
- Administrative CLI theo quyền.

Các adapters khác nhau chuyển **input contract tương ứng** thành command cùng ngữ nghĩa, tránh copy-paste business logic vào mỗi entrypoint.

### 15.1. Cẩn thận khi tái sử dụng một command

REST request từ đối tác và event đã được xác thực từ hệ thống nội bộ có nguồn tin cậy khác nhau. Dù dùng cùng `PlaceOrderCommand`, application layer vẫn cần kiểm principal/operation context phù hợp; không bỏ authorization chỉ vì command type giống nhau.

### 15.2. Domain event không phải external integration event

`OrderConfirmed` nội bộ có thể chứa aggregate references và details không công khai. Outbound event mapper tạo `order.confirmed.v1` với schema, payload, event ID và PII policy riêng. Publish raw domain object trực tiếp lên event bus public dễ làm schema thay khi domain refactor.

## 16. Chuyển đổi bên ngoài có thể là workflow, không chỉ hàm

Một mã khách hàng từ ERP có thể chưa có mapping trong hệ thống; việc resolve có thể cần gọi Master Data Service. Khi đó “mapping” là một **quá trình có I/O, timeout và trạng thái chưa biết**:

```mermaid
sequenceDiagram
    participant E as ERP Consumer
    participant A as Orders API
    participant M as Customer Resolver
    participant O as Order Use Case
    E->>A: POST create order with external customer
    A->>A: Parse + schema validate + authenticate
    A->>M: Resolve (tenant, external customer code)
    alt Mapping found and authorized
        M-->>A: Internal CustomerIdentity
        A->>O: PlaceOrderCommand
        O-->>A: Created order
        A-->>E: 201 + OrderResponse
    else Mapping known absent
        M-->>A: NotFound
        A-->>E: 422/404 by documented contract
    else Resolver temporarily unavailable
        M-->>A: Unavailable / unknown outcome
        A-->>E: Error or async operation per contract
    end
```

### 16.1. Timeout không chứng minh lookup thất bại

Nếu resolver timeout, có thể chỉ là network error; customer mapping vẫn có trong hệ nguồn. Không chuyển mọi timeout thành `CUSTOMER_NOT_FOUND` hay tự tạo customer mới. Cần retry với giới hạn, cache policy và khả năng phục hồi/async nếu use case phù hợp.

### 16.2. Tái sử dụng reference mapping có giới hạn

Cache external-to-internal ID giúp giảm số network calls, nhưng mapping có thể bị thu hồi/thay tenant. Cần TTL/invalidation và kiểm quyền khi dùng; không cache toàn cục theo `externalCode` mà bỏ tenant scope.

### 16.3. Khóa nhất quán khi mapping thay

Nếu external customer code được reassigned cho người khác, một đơn mới không được tự nối vào khách hàng cũ vì cache stale. Business contract nên định nghĩa external codes có immutable hay reusable, và reference version/snapshot cần thiết. Đây là câu hỏi **data ownership** không thể sửa bằng một mapper one-liner.

## 17. Idempotency ở ranh giới và trạng thái kết quả chưa rõ

Client có thể gửi lại cùng request vì timeout. Một API layer thường nhận:

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: order-partner-A-000017
Content-Type: application/json

{"externalOrderId":"000017","customerId":"CUST-009","items":[...]}
```

`Idempotency-Key` cần được gắn với **tenant/principal, operation type và request fingerprint** theo policy. Đây là metadata thực hiện operation; không phải `OrderId` domain.

### 17.1. Trình tự tránh hai lần tạo

```text
1. Validate key + request fingerprint trong trusted scope.
2. Atomically reserve/lookup logical operation record.
3. Nếu đã completed với cùng fingerprint → replay/result theo contract.
4. Nếu in progress → xử lý wait/conflict/operation lookup theo contract.
5. Nếu cùng key khác fingerprint → conflict, không tạo order.
6. Nếu key mới → thực hiện use case với uniqueness/invariants.
7. Commit outcome + idempotency record đủ bền, theo transaction/recovery design.
```

Một mapper chỉ copy key vào command không bảo đảm idempotency nếu storage/service không atomically điều phối.

### 17.2. Idempotency key và business unique reference khác nhau

- **Idempotency key:** một logical attempt, giúp retry cùng ý định không nhân side effects trong phạm vi/TTL.
- **Business key:** `(tenant, source, externalOrderId)` xác định business uniqueness nếu contract yêu cầu.

Hai requests có **keys khác nhau** nhưng cùng externalOrderId vẫn cần bảo vệ uniqueness ở transaction/database. Nếu key hết TTL, business unique constraint vẫn có thể ngăn tạo một order mới cho cùng reference theo policy.

### 17.3. Timeout sau commit

```mermaid
sequenceDiagram
    participant C as ERP Client
    participant A as Orders API
    participant D as Database
    C->>A: POST key K, order 000017
    A->>D: Commit order ORD-42 + operation K
    D-->>A: Committed
    A--xC: Response 201 lost
    C->>A: Retry same key K
    A->>D: Lookup operation K
    D-->>A: Existing outcome ORD-42
    A-->>C: Stable result according to contract
```

Nếu controller retry downstream calls bằng **idempotency key mới**, protection bị vô hiệu. Client phải được hướng dẫn giữ cùng key, provider cần lưu kết quả/operation ID đủ lâu, và các bên phải đối soát trạng thái mơ hồ.

## 18. Transaction boundaries, outbox và eventual consistency

Một use case tạo order có thể cần phát event để WMS:

```text
DB: Order created
Event bus: order.created
WMS: Create shipment request
```

Nếu transaction ghi DB và publish event ở hai hệ riêng không có coordination, có thể gặp:

```text
Scenario A: DB commit thành công, publish event thất bại.
Scenario B: publish event thành công, DB transaction rollback.
Scenario C: event publish thành công nhưng response ACK mất; publisher retry.
```

Một thiết kế thường dùng **Transactional Outbox**:

1. Ghi Order và OutboxEvent trong cùng database transaction.
2. Worker đọc outbox và publish event ra broker, có retry.
3. Consumer xử lý idempotently theo event ID/aggregate version.
4. Theo dõi delivery lag, retries, dead-letter và reconciliation.

Outbox giúp tránh một số dual-write inconsistencies, **không tự bảo đảm exactly-once end-to-end** hoặc event order toàn hệ thống. Event payload cần mapper riêng và version contract; WMS có thể nhận duplicate/out-of-order messages.

### 18.1. Mapper outbound không tự gửi event trong domain constructor

Nếu `Order.create()` thực hiện HTTP POST tới WMS, domain bị ràng buộc network và transaction khó kiểm soát. Tốt hơn để application/service quản lý event records và adapter publish từ outbox; domain event biểu thị điều đã xảy ra trong bounded context.

### 18.2. Khi external system không hỗ trợ transaction chung

Đừng nghĩ hai hệ có thể rollback nguyên tử như một transaction SQL nội bộ. Với workflows nhiều dịch vụ, có thể cần saga/process manager, explicit status transitions và compensation, ví dụ hủy reservation ở WMS khi payment fail. Compensation là một **hành động nghiệp vụ riêng**, không nhất thiết đảo ngược mọi side effect như chưa từng xảy ra.

### 18.3. Không ép external event vào command sai ngữ nghĩa

Một event `shipment.dispatched` là **fact đã xảy ra ở WMS**, không phải yêu cầu `DispatchShipment`. Khi dịch vào Order Domain, có thể cần `RecordShipmentDispatched` với idempotency/event version; không gọi lại `ShipOrder` và vô tình phát một shipment thứ hai.

## 19. Retry, timeout và circuit breaker: chuyển đổi cả kết quả không chắc chắn

Khi Order Service gọi ERP hoặc WMS, không phải lỗi nào cũng chắc chắn “đã thất bại”:

| Tín hiệu từ downstream | Điều biết được | Điều chưa biết | Hướng xử lý |
| --- | --- | --- | --- |
| HTTP `200` với business status success | HTTP request có response success. | Side effects khác có thể chưa hoàn tất. | Theo contract của downstream. |
| HTTP `409` business conflict | Xung đột được provider xác nhận. | Có thể cần tra resource hiện tại. | Map stable domain conflict, tránh retry mù. |
| HTTP `429` | Quota/rate policy ở downstream. | Khi nào chắc chắn thành công. | `Retry-After`/backoff với budget. |
| HTTP `503` | Downstream tạm không thể phục vụ. | Request đã commit side effect chưa nếu response mơ hồ. | Idempotency/reconciliation. |
| Connection reset trước response | Không có authoritative HTTP result. | Request có được commit không. | Tra operation hoặc retry cùng key. |
| Timeout sau khi gửi body | Response không đến kịp. | Side effect có thể đã xảy ra. | Đừng tự coi fail để tạo lần hai. |
| Invalid JSON/contract drift | Response không đọc được theo hợp đồng. | Business operation có thể đã thành công. | Record as integration failure, đối soát, không biến thành success. |

### 19.1. Retry là một policy, không phải catch-all trong mapper

Chỉ retry operations an toàn theo semantics/contract; dùng total deadline, backoff có jitter, rate limits và circuit breaker khi cần. Không để mapper vừa gọi network vừa retry vô hạn: điều đó che lỗi và tăng tải. Khi open circuit, application phải biết “dịch vụ tạm không thể xác minh” thay vì “resource chắc chắn không tồn tại”.

### 19.2. Phân biệt failure categories trong domain/application

Một kiểu outcome:

```text
CustomerResolution =
  Found(customer)
  | DefinitivelyNotFound
  | Unauthorized
  | TemporarilyUnavailable
  | OutcomeUnknown
```

Nếu gom hết thành `null`, application không thể phân biệt 404 business absence với timeout. Từ đó dễ tạo dữ liệu trùng hoặc báo sai trạng thái. Không phải mọi SDK cần đúng năm variants như trên, nhưng outcome **không nên làm mất thông tin thiết yếu cho quyết định phục hồi**.

## 20. Thích ứng theo phiên bản: một domain, nhiều hợp đồng bên ngoài

Provider có thể phục vụ song song:

```text
Public API v1: status="ready"; amountMinor=250000
Public API v2: status="confirmed"; total={amount:"250000", currency:"VND"}
Internal domain: OrderStatus.Confirmed; Money(VND, 250000)
```

Một kiến trúc tốt có thể có:

```mermaid
flowchart TD
    V1["HTTP v1 request DTO"] --> M1["V1 mapper"]
    V2["HTTP v2 request DTO"] --> M2["V2 mapper"]
    M1 --> U["Shared application use case"]
    M2 --> U
    U --> D["Domain model"]
    D --> U
    U --> R1["V1 presenter"]
    U --> R2["V2 presenter"]
    R1 --> O1["HTTP v1 response contract"]
    R2 --> O2["HTTP v2 response contract"]
```

### 20.1. Versioning không có nghĩa nhân đôi domain

Nếu v2 chỉ đổi representation/field names, giữ một domain và mappers riêng có thể giảm chi phí. Nhưng nếu v2 thực sự đổi **business policy hoặc lifecycle**, không được giả rằng đổi mapper là đủ; có thể cần use case version, capability negotiation hoặc migration domain state.

### 20.2. Đổi field không được đổi ý nghĩa lặng lẽ

Nếu v1 `totalMinor` là tiền sau giảm giá, v2 `total.amount` là tiền trước giảm giá, đó **không chỉ là đổi shape**. Cần public semantics/version rõ và kiểm business mapping; tuyệt đối không dùng một field domain bất kỳ chỉ vì type khớp.

### 20.3. Chấm dứt v1 có kỷ luật

Đội nên theo dõi consumer versions, công bố deprecation/sunset, hỗ trợ SDK/migration và kiểm cả clients cũ đang chạy. Một v1 adapter có thể là nơi giữ compatibility, nhưng không được duy trì lỗ hổng authorization/privacy chỉ vì client cũ dựa vào behavior không an toàn.

## 21. Ví dụ mã TypeScript: mapper thuần, use case và presenter tách trách nhiệm

Ví dụ sau minh họa cấu trúc của một API, không nhằm trở thành framework production. Mục tiêu là cho thấy **hợp đồng HTTP v1 không đi thẳng vào Order entity**, đồng thời giữ nguồn tenant đáng tin cậy.

### 21.1. DTO, command và các value objects đơn giản

```typescript
type CreateOrderRequestV1 = {
  externalOrderId: string;
  customerId: string;
  currency: string;
  items: Array<{
    sku: string;
    quantity: number;
    unitPriceMinor: number;
  }>;
  requestedDeliveryDate?: string | null;
};

type TrustedIdentity = {
  principalId: string;
  tenantId: string;  // Đến từ authentication context được xác minh.
  scopes: ReadonlySet<string>;
};

type Money = {
  currency: "VND" | "USD";
  minorUnits: bigint;
};

type OrderLine = {
  sku: string;
  quantity: number;
  unitPrice: Money;
};

type PlaceOrderCommand = {
  tenantId: string;
  principalId: string;
  externalOrderReference: string;
  customerExternalCode: string;  // Resolver sẽ chuyển thành CustomerIdentity.
  lines: OrderLine[];
  requestedLocalDate: string | null;
  idempotencyKey: string;
};
```

Trong ví dụ, domain `Money.minorUnits` dùng `bigint` để minh họa tránh precision loss. **JSON không hỗ trợ BigInt trực tiếp**; outbound presenter phải chuyển có quy tắc sang number trong safe range hoặc string theo contract. Khai báo `TrustedIdentity` không tự tạo ra tính tin cậy: middleware vẫn phải xác minh token và không cho caller tự cấp giá trị.

### 21.2. Tạo command từ DTO đã validate

```typescript
function toSafeMinorUnits(value: number): bigint {
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new Error("INVALID_MINOR_UNITS");
  }
  return BigInt(value);
}

function parseLocalDate(date: string | null | undefined): string | null {
  if (date == null) return null;

  // Chỉ kiểm hình dạng ban đầu; thực tế cần parser calendar nghiêm ngặt.
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) {
    throw new Error("INVALID_LOCAL_DATE");
  }
  // Ví dụ 2026-02-30 có hình dạng đúng nhưng ngày không tồn tại.
  // Boundary validation thực tế phải kiểm calendar date hợp lệ.
  return date;
}

function mapV1ToCommand(
  dto: CreateOrderRequestV1,
  identity: TrustedIdentity,
  idempotencyKey: string
): PlaceOrderCommand {
  // Giả sử JSON schema validation đã chạy trước mapper.
  if (!identity.scopes.has("orders:create")) {
    throw new Error("FORBIDDEN");
  }
  if (!dto.externalOrderId || !dto.customerId) {
    throw new Error("INVALID_REFERENCE");
  }
  if (dto.currency !== "VND" && dto.currency !== "USD") {
    throw new Error("UNSUPPORTED_CURRENCY");
  }
  if (dto.items.length === 0 || dto.items.length > 100) {
    throw new Error("INVALID_ITEMS");
  }

  const lines: OrderLine[] = dto.items.map((line) => {
    if (!line.sku || !Number.isSafeInteger(line.quantity) ||
        line.quantity < 1) {
      throw new Error("INVALID_ORDER_LINE");
    }
    return {
      sku: line.sku,
      quantity: line.quantity,
      unitPrice: {
        currency: dto.currency as "VND" | "USD",
        minorUnits: toSafeMinorUnits(line.unitPriceMinor)
      }
    };
  });

  if (!idempotencyKey || idempotencyKey.length > 200) {
    throw new Error("INVALID_IDEMPOTENCY_KEY");
  }

  return {
    tenantId: identity.tenantId,
    principalId: identity.principalId,
    externalOrderReference: dto.externalOrderId,
    customerExternalCode: dto.customerId,
    lines,
    requestedLocalDate: parseLocalDate(dto.requestedDeliveryDate),
    idempotencyKey
  };
}
```

Đây là ví dụ giới hạn để thấy **data flow**. Production phải kiểm kiểu dữ liệu runtime sau parse (tránh `dto.items` không phải array), kiểm tên field/length, ngày lịch hợp lệ, Unicode policy, overflow khi nhân số lượng, cost limits và currency-specific rules. Một số validate steps có thể được làm ở schema validator; không chỉ dựa vào TypeScript types vì HTTP JSON là input không đáng tin.

### 21.3. Resolve customer và thực thi domain invariants

```typescript
interface CustomerResolver {
  resolveAuthorized(
    tenantId: string,
    externalCode: string,
    principalId: string
  ): Promise<{ internalId: string } | null>;
}

interface OrderPlacement {
  placeAuthorized(command: {
    tenantId: string;
    principalId: string;
    customerInternalId: string;
    externalOrderReference: string;
    lines: OrderLine[];
    requestedLocalDate: string | null;
    idempotencyKey: string;
  }): Promise<
    | { kind: "created"; id: string; version: number }
    | { kind: "duplicate"; existingId: string }
    | { kind: "stock-unavailable" }
  >;
}

async function placeOrder(
  command: PlaceOrderCommand,
  customers: CustomerResolver,
  orders: OrderPlacement
) {
  const customer = await customers.resolveAuthorized(
    command.tenantId,
    command.customerExternalCode,
    command.principalId
  );
  if (!customer) {
    return { kind: "customer-not-found" } as const;
  }
  return orders.placeAuthorized({
    tenantId: command.tenantId,
    principalId: command.principalId,
    customerInternalId: customer.internalId,
    externalOrderReference: command.externalOrderReference,
    lines: command.lines,
    requestedLocalDate: command.requestedLocalDate,
    idempotencyKey: command.idempotencyKey
  });
}
```

**`orders.placeAuthorized` là một port được kỳ vọng có implementation transaction/authorization/idempotency đầy đủ**. Đừng đọc `findByExternalRef` rồi `insert` mà thiếu DB unique constraint, bởi hai requests đồng thời có thể cùng thấy “chưa tồn tại”.

### 21.4. Presenter chỉ ánh xạ outcome thành HTTP

```typescript
type HttpResponse = {
  status: number;
  headers: Record<string, string>;
  body: unknown;
};

function presentPlacement(
  outcome:
    | { kind: "created"; id: string; version: number }
    | { kind: "duplicate"; existingId: string }
    | { kind: "stock-unavailable" }
    | { kind: "customer-not-found" }
): HttpResponse {
  switch (outcome.kind) {
    case "created":
      return {
        status: 201,
        headers: {
          Location: "/v1/orders/" + encodeURIComponent(outcome.id),
          ETag: '"order-' + outcome.version + '"',
          "Content-Type": "application/json"
        },
        body: { id: outcome.id, status: "created" }
      };
    case "duplicate":
      return problem(409, "EXTERNAL_ORDER_DUPLICATE");
    case "stock-unavailable":
      return problem(409, "STOCK_UNAVAILABLE");
    case "customer-not-found":
      return problem(422, "UNKNOWN_CUSTOMER_REFERENCE");
  }
}

function problem(status: number, code: string): HttpResponse {
  return {
    status,
    headers: {
      "Content-Type": "application/problem+json",
      "Cache-Control": "no-store"
    },
    body: {
      type: "https://api.shop.example/problems/" + code.toLowerCase(),
      title: "Không thể thực hiện yêu cầu",
      status,
      code
    }
  };
}
```

Đây là **presenter minh họa**, cố ý không có đầy đủ auth/error branches, locale-specific texts, external reference resolution, JSON serialization và response filtering. `ETag` ở đây là chuỗi mẫu; production cần strong/weak validator semantics theo representation thực và không dùng version number đơn lẻ nếu không đủ bảo đảm.

### 21.5. Điểm học được từ phân tách này

- Controller biết HTTP; use case biết ý định; domain biết bất biến.
- Mapper dùng context đáng tin cậy, không tự tin body của caller.
- External IDs được giữ nguyên; internal IDs resolve ở service có đủ dữ liệu.
- Outcome có kiểu rõ trước khi đổi thành HTTP status.
- Có thể thêm `v2` presenters mà không thêm `if (apiVersion)` khắp domain.
- Các đoạn “không triển khai trong mẫu” được nêu rõ để không nhầm pseudo-demo là production correctness.

## 22. Một lớp chuyển đổi mỏng hay dày? Tiêu chí lựa chọn

Không có quy tắc “mapper phải đúng 20 dòng” hay “mỗi field một class”.

### 22.1. Lớp mỏng khi hai phía gần nhau về nghĩa

Một internal service API và một application use case có thể gần như một-một:

```text
GET /internal/v1/customers/{id}
  → GetCustomerQuery(InternalCustomerId)
  → CustomerProjection
  → CustomerResponse
```

Nếu cùng bounded context, cùng quyền và lifecycle, mapper chủ yếu đổi representation, không cần ACL phức tạp. Tuy nhiên, vẫn nên tách public DTO khỏi DB entity để giữ compatibility/security.

### 22.2. Lớp dày khi hệ thống khác nhau về semantics

ERP có status codes legacy, external customer references, currency conventions, async acknowledgments và batch retries. Khi đó ACL có thể cần:

1. Mapping registry theo tenant/source.
2. Resolver với cache/invalidation.
3. Semantic translation và quarantining unknown values.
4. Retry/timeout/outcome-unknown handling.
5. Idempotency và duplicate detection.
6. Version-specific serializers.
7. Audit/trace/reconciliation.

Nhưng **không nên nhồi tất cả vào một class mapper**. Hãy thiết kế components nhỏ có ownership rõ: translator, resolver, policy, adapter, dispatcher.

### 22.3. Chỉ số lựa chọn

| Dấu hiệu | Thiết kế thường phù hợp |
| --- | --- |
| 5–10 fields, cùng semantics | Pure mapper + validation. |
| Nhiều external identifiers có scopes | Typed IDs + resolver/registry. |
| Một trạng thái ngoài tương ứng nhiều domain transitions | Application workflow/orchestrator. |
| External system unreliable | Adapter có retry budget/circuit breaker, reconciliation. |
| Multiple external API versions | Versioned DTOs/presenters. |
| Cần audit mọi mapping decision | Structured audit event và correlation IDs. |
| Dữ liệu lớn và nested relations | Streaming/batching và projection/cost budgets. |
| Team APIs thay đổi độc lập | CDC/provider contract tests + versioning. |

## 23. Mapping collection, sorting và pagination không phải một phép rename

Đối tác có thể yêu cầu:

```http
GET /v1/orders?sort=createdAt:desc&limit=50&cursor=abc HTTP/1.1
Authorization: Bearer <access-token>
```

Domain query service có thể dùng một model riêng:

```text
SearchOrders(
  tenant: TenantId,
  filter: AuthorizedOrderFilter,
  ordering: StableOrderCreatedAtDescending,
  after: OrderKeysetCursor,
  pageSize: BoundedPositiveInt
)
```

### 23.1. Sort whitelist và tie-breaker

Không đưa raw query `sort` trực tiếp vào SQL `ORDER BY`. Map từ public sort names sang **allowlist internal fields** và tạo total order bằng tie-breaker đủ ổn định:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND (
    created_at < :cursor_created_at
    OR (
      created_at = :cursor_created_at
      AND id < :cursor_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

Đây là **mẫu cho ordering cụ thể** (`createdAt DESC, id DESC`), không dùng nguyên khi sort thay hướng/nullable columns hoặc collations khác. Query phải kiểm quyền tenant và filter cả khi tiếp trang.

### 23.2. Cursor opaque và ràng buộc

Cursor có thể chứa sort position, filter digest, snapshot version, tenant scope, issued/expiry và token version. Nếu chỉ Base64 encode, caller có thể sửa; phải validate integrity/signature hoặc lưu state server-side theo threat model. **Cursor không thay authentication**.

### 23.3. Mapping không tạo ra snapshot consistency

Nếu bảng đang insert/delete/update, offset pagination có thể duplicate/miss records, còn keyset có thể bỏ những records có sort key bị sửa nhảy qua cursor. Một mapper chuyển `nextCursor` ↔ internal continuation token không giải quyết yêu cầu snapshot; cần query/storage consistency model, watermark hoặc export artifact.

### 23.4. Response shape và kết thúc

```json
{
  "items": [
    {"id":"ord_42","status":"confirmed"}
  ],
  "pageInfo": {
    "hasNextPage": false,
    "nextCursor": null
  }
}
```

Client có thể dựa vào `hasNextPage`/`nextCursor` để dừng. Không tự thay `200 + items:[]` thành `204` chỉ vì domain list rỗng nếu external contract hứa body dạng trang. Lớp chuyển đổi cũng phải bảo vệ **behavioral compatibility**.

## 24. Streaming và batch mapping khi dữ liệu lớn

Một API export một triệu orders có thể tiêu rất nhiều RAM nếu làm:

```typescript
// Anti-pattern: tất cả records được materialize cùng lúc.
const rows = await repository.findAllOrdersForTenant(tenantId);
const dto = rows.map(toPublicOrderDto);
return JSON.stringify(dto);
```

Tách mapping từng record có thể giảm peak memory:

```text
DB cursor / bounded pages
  → domain-safe projection
  → outbound DTO mapper per record
  → serializer (NDJSON/CSV)
  → optional compression stream
  → HTTP stream / object storage
```

### 24.1. Streaming cần backpressure end-to-end

Nếu DB trả rows nhanh hơn network/client nhận, buffers có thể tăng vô hạn. Cần dừng/giảm tốc upstream khi downstream không tiêu thụ kịp, giới hạn per-request buffers, số streams đồng thời, query cost và timeouts. Không dùng `streaming` như lý do bỏ pagination/filters/field selection.

### 24.2. Mapper có thể tạo N+1 queries

Nếu với mỗi Order, mapper gọi `customerService.getName(order.customerId)`, danh sách 1.000 orders có thể tạo 1.000 network calls. Hãy tách orchestration lấy dữ liệu theo batch/joins/prefetch trong application/query service rồi dùng pure mapper. Tránh một DTO mapping 1 dòng lại gây hàng trăm calls ẩn.

### 24.3. Lỗi giữa stream

Sau khi HTTP `200` headers đã gửi và một phần rows đã ra, provider không thể quay lại đổi status thành `500`. Consumer cần completeness marker/checkpoint/reconciliation theo contract nếu dữ liệu quan trọng. Streaming **không tự bảo đảm resume** hoặc exactly-once processing.

### 24.4. Bản export là một snapshot hoặc live stream?

Nếu consumer dùng export để đối soát tiền, cần biết tập dữ liệu đã được chốt tại mốc nào, total records/digest, và cách phát hiện file chưa đầy đủ. Đừng để mapper lặng lẽ xuất các pages ở những thời điểm khác nhau rồi gắn nhãn “snapshot” nếu không có bảo đảm từ tầng dữ liệu.

## 25. OpenAPI 3.1: mô tả hợp đồng ngoài, không rò domain

Một API schema rút gọn nên mô tả **đúng những gì consumer cần**, thay vì phản chiếu cấu trúc aggregate/repository:

```yaml
openapi: 3.1.0
info:
  title: Cross-System Orders API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [externalOrderId, customerId, items, currency]
      properties:
        externalOrderId:
          type: string
          minLength: 1
          maxLength: 120
          description: >
            Opaque reference do partner cấp, unique theo tenant và
            source system. Không bỏ số 0 ở đầu.
        customerId:
          type: string
          minLength: 1
          description: Mã customer external trong phạm vi tenant.
        currency:
          type: string
          enum: [VND, USD]
        requestedDeliveryDate:
          type: [string, "null"]
          format: date
          description: Ngày giao hàng địa phương, không phải UTC instant.
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            type: object
            additionalProperties: false
            required: [sku, quantity, unitPriceMinor]
            properties:
              sku:
                type: string
                minLength: 1
              quantity:
                type: integer
                minimum: 1
                maximum: 100000
              unitPriceMinor:
                type: integer
                minimum: 0
                description: >
                  Số nguyên trong đơn vị nhỏ nhất theo currency.
                  Nếu client runtime không giữ integer an toàn,
                  cần đàm phán representation phù hợp.
    OrderResponse:
      type: object
      required: [id, externalOrderId, status, totalMinor, currency]
      properties:
        id:
          type: string
          description: Opaque ID do provider cấp.
        externalOrderId:
          type: string
        status:
          type: string
          enum: [created, confirmed, cancelled]
        totalMinor:
          type: integer
        currency:
          type: string
          enum: [VND, USD]
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
          description: Application extension, không bắt buộc bởi RFC 9457.
paths:
  /orders:
    post:
      operationId: placeOrder
      summary: Tạo đơn hàng từ partner reference
      description: >
        Tenant và permissions lấy từ xác thực, không nhận từ body.
        Idempotency-Key được ràng buộc với tenant, operation
        và logical request theo chính sách công bố.
        Giá và tồn kho được kiểm theo business policy, không
        chỉ theo kiểu dữ liệu trong schema.
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 200
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrderRequest"
      responses:
        "201":
          description: Order resource đã được tạo
          headers:
            Location:
              schema:
                type: string
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderResponse"
        "400":
          description: Request malformed
        "401":
          description: Chưa xác thực
        "403":
          description: Không có quyền
        "409":
          description: Xung đột business key/state/idempotency
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "412":
          description: Conditional request precondition thất bại
        "422":
          description: Request hợp lệ về cú pháp nhưng sai semantic
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "429":
          description: Quota exceeded
        "503":
          description: Tạm không thể phục vụ
```

### 25.1. OpenAPI là hợp đồng, không phải executable business policy

Schema có thể nói `unitPriceMinor` là integer không âm, nhưng không tự chứng minh đó là **giá có thẩm quyền**, không kiểm tồn kho, DB uniqueness, cross-tenant authorization hay exactly-once. Mô tả semantics trong `description` phải được chuyển thành use case logic và tests. `securitySchemes` cũng **không tự xác thực token**.

### 25.2. Tránh lộ internal domain types

Đừng xuất raw `OrderAggregate` với private audit fields, outbox IDs, repository version history vào OpenAPI. Public schema có version/ownership riêng. Khi domain refactor, hãy xem external DTO có thật sự cần thay hay không, thay vì để generator đổi hàng loạt schema và SDK methods ngoài ý muốn.

### 25.3. Required, optional và null phải đúng

Với `requestedDeliveryDate` không nằm trong `required` và có `type:[string,"null"]`, API ví dụ cho phép **vắng mặt**, **null** và **date string**; nếu muốn ba trạng thái có nghĩa khác nhau ở POST, phải công bố. Với PATCH Merge Patch, `null` có thể mang nghĩa xóa; không dùng cùng semantics một cách mặc định.

## 26. Data ownership: tránh tạo nhiều nguồn sự thật

Một lớp chuyển đổi không thể thay thế quyết định ai sở hữu dữ liệu:

| Dữ liệu | Nguồn có thẩm quyền (minh họa) | Cách API đối xử |
| --- | --- | --- |
| `externalOrderId` | Đối tác ERP cấp trong namespace của họ. | Lưu như reference, kiểm uniqueness theo scope. |
| `OrderId` | Order Service cấp. | Public resource ID, không cho caller tùy ý set. |
| `unitPrice` | Catalog/Pricing Service theo policy. | Giá caller gửi có thể dùng đối soát, không tự làm authoritative. |
| `CustomerIdentity` | Customer/Identity Service. | Resolve external code qua trusted port. |
| `PaymentCaptured` | Payment Service. | Nhận fact/event có chứng cứ, không gán state tùy ý. |
| `ShipmentDispatched` | WMS/Shipping Service. | Dịch event và update workflow theo version. |
| `OrderStatus` | Order bounded context theo business flow. | Tính từ state transitions, không copy từ ERP status tùy ý. |

### 26.1. Quy tắc “last write wins” có thể phá nghĩa nghiệp vụ

Nếu ERP gửi một status cũ sau khi WMS đã đánh dấu shipment dispatched, việc `UPDATE orders SET status=:erp_status` có thể kéo đơn về trạng thái trước và làm phát lệnh giao hàng lần hai. Lớp chuyển đổi phải phân biệt nguồn, ordering/version và **fact vs command**; domain quyết định transition hợp lệ.

### 26.2. Conflict resolution phải được công bố

Khi hai hệ cập nhật address hoặc contact, ai được ghi đè ai? Có thể định nghĩa:

- Một trường thuộc độc quyền một owner.
- Field-level ownership (ERP sở hữu billing reference, Customer Service sở hữu verified contact).
- Workflow chấp thuận xung đột có người kiểm.
- Version/ETag và conditional updates.
- Sự kiện phiên bản mới hơn thắng nếu có **sequence thẩm quyền**; không dùng system clock không đồng bộ làm oracle.

Không có một mô hình phù hợp mọi tổ chức; điều quan trọng là **một luật quyết định có thể kiểm chứng**, không để mapper chọn ngẫu nhiên dữ liệu “đến sau”.

### 26.3. Mapping registry cũng có lifecycle

Nếu external customer ID được ánh xạ sang internal ID, registry cần xử lý **tạo mới, đổi, hết hiệu lực, merge/split, sai mapping và audit**. Một dữ liệu mapping đã tồn tại không đồng nghĩa đang hợp lệ mãi. Thiết kế TTL/version/history theo các tác động nghiệp vụ và khả năng đối soát.

## 27. Quan sát tại ranh giới: trace, audit và reconciliation

Mọi sự cố tích hợp đều khó hơn khi không biết request bên ngoài đã biến thành command và event nào:

```text
requestId=req-77
correlationId=corr-ERP-001
tenant=tenant-A
sourceSystem=ERP-PARTNER
externalRefHash=...
operationId=op-44
mappingVersion=erp-orders-map-v3
domainOrderId=ord_83a
outcome=OrderCreated
httpStatus=201
processingTimeMs=...
```

Đây là **các fields telemetry minh họa**, không phải một schema logging chuẩn. Không nên log raw access tokens, địa chỉ khách hàng, payment details hoặc toàn bộ request body. Hash các references có thể giảm trực tiếp lộ dữ liệu nhưng vẫn có rủi ro suy đoán với tập giá trị nhỏ; phải áp policy PII phù hợp.

### 27.1. Phân biệt request ID, correlation ID, idempotency key và trace ID

| Định danh | Mục đích | Sai lầm phổ biến |
| --- | --- | --- |
| `requestId` | Gắn một HTTP request/response cụ thể. | Dùng làm business key. |
| `correlationId` | Liên kết nhiều bước của một workflow qua systems. | Tin header từ Internet làm authorization identity. |
| `traceId` | Phân tán trace across services. | Công bố thông tin nhạy cảm trong baggage/span attributes. |
| `idempotencyKey` | Nhận diện logical operation để retry an toàn. | Tạo key mới ở mỗi attempt. |
| `externalOrderId` | Business reference của đối tác theo namespace. | Dùng làm global unique without tenant. |
| `OrderId` | Resource identity của provider. | Coi là quyền truy cập bearer capability. |

Không nên ép tất cả thành một `transactionId` rồi dùng lẫn lộn trong logs, mapping, authorization và retry.

### 27.2. Metric nào giúp phát hiện mapping lỗi?

- Tỷ lệ `INVALID_EXTERNAL_REFERENCE` theo source/version.
- Số unknown external statuses được quarantine.
- Số request mapping validation failure.
- Lỗi `409` duplicate theo tenant/source, không gắn raw IDs vào metric labels.
- Resolver cache hit/miss/stale rate, latency p95/p99.
- Downstream timeout/outcome unknown và reconciliation backlog.
- Idempotency replay/conflict, duplicate event suppression.
- Tỷ lệ deserialize failures của từng external schema version.
- Outbox lag và delivery retries, orphaned operations.
- Số unauthorized mapping attempts và cross-tenant denies.

### 27.3. Audit là fact, không phải log debug

Khi một request làm thay đổi số tiền/trạng thái, hệ thống có thể cần audit trail: actor, before/after business state, source evidence, mapping version và reason. Audit records cần access control, integrity và retention. Không dùng raw debug logs (dễ bị xoá, lộ PII hoặc thiếu ngữ nghĩa) làm nguồn duy nhất phục vụ đối soát tài chính.

## 28. Kiểm thử lớp chuyển đổi ở nhiều cấp

Một chiến lược hợp lý đi từ chuyển đổi thuần đến hành vi thực:

```mermaid
flowchart TD
    A["Unit tests: pure field/type mapping"] --> B["Application tests: resolver & business outcomes"]
    B --> C["HTTP contract tests: DTO, status, headers"]
    C --> D["Provider/integration tests: DB, auth, concurrency"]
    D --> E["Cross-system tests: retries, events, fault injection"]
    E --> F["Observability & reconciliation in deployment"]
```

### 28.1. Unit tests: kiểm mapping chính xác

Một bộ fixtures cần bao gồm:

```text
External ID "000017" → giữ "000017"
External ID "17"     → giữ "17" (khác reference với "000017")
quantity 2           → PositiveQuantity(2)
quantity 0/-1/1.5    → reject, không tự sửa
unitPriceMinor 125000 VND → Money(VND, 125000)
unitPriceMinor unsafe number → reject hoặc dùng string codec đã công bố
local date "2026-12-02" → LocalDate(2026-12-02)
local date "2026-02-30" → reject calendar-invalid
null vs missing PATCH field → Clear vs Unchanged
unknown ERP status 25 → explicit error/quarantine, không mặc định Confirmed
```

### 28.2. Property-based tests: những quy tắc không phụ thuộc một fixture

Với các mapping có thể đảo chiều hợp lệ:

```text
For every valid external ID string s:
  serialize(parseExternalReference(s)) = s

For every representable Money(currency, minorUnits):
  decode(encode(money)) = money

For every supported enum mapping:
  no unmapped external value is silently treated as a success state
```

Những bất biến này chỉ áp khi **mapping được định nghĩa đảo chiều**. Nếu chuyển nhiều external statuses về một domain state thì không có song ánh; không viết test `decode(encode(x))=x` khi contract cố ý mất thông tin. Thay vào đó test rằng mất thông tin là có chủ đích, được document và không ảnh hưởng quyết định cần phục hồi.

### 28.3. Application tests: resolve và authorization

Test resolver với:

- External customer thuộc tenant đúng → resolve thành trusted internal ID.
- Cùng external code ở tenant khác → ra ID khác hoặc denied theo policy.
- Reference không tồn tại → outcome rõ, không tự create.
- Resolver timeout → `Unavailable/OutcomeUnknown`, không biến thành NotFound.
- Customer bị disable sau khi cache mapping → kiểm trạng thái/quyền tại nơi thích hợp.

### 28.4. Contract tests: hình dạng không đủ nếu sai semantics

HTTP test kiểm status, headers, body, Problem Details, unknown fields, null/absent, version-specific responses và conditional behavior. Với provider/consumer contract, thêm exact business statuses mà client dựa vào. Nếu test chỉ `status is string`, server trả `"cancelled"` cho đơn confirmed vẫn có thể pass sai.

### 28.5. Integration tests: kiểm transaction và transport thật

Các tests quan trọng:

1. Hai POST cùng `(tenant, externalRef)` đến đồng thời → không có hai orders.
2. Same idempotency key và fingerprint → không nhân side effects.
3. Same key khác payload → conflict theo contract.
4. DB commit xong response bị mất → retry đúng operation.
5. Outbox publish duplicate → consumer deduplicate event ID.
6. Event đến sai thứ tự → state transition không lùi sai.
7. `If-Match` cũ → `412`, không ghi đè.
8. Token tenant B đọc order A → deny và không leak state.
9. Response v1 và v2 cùng thể hiện đúng business state theo contract riêng.
10. Quota/timeout/retry không khiến mapper hay worker tiêu tài nguyên vô hạn.

## 29. Ma trận kiểm thử ranh giới đa hệ thống

| Nhóm | Tình huống | Kỳ vọng |
| --- | --- | --- |
| JSON types | Integer được gửi dưới dạng chuỗi hoặc số thực | Validation reject hoặc decode theo contract rõ. |
| Null vs absent | PATCH thiếu field vs field null | Phân biệt Unchanged/Clear đúng media type. |
| Mass assignment | Caller gửi `status`, `riskScore`, `tenantId` không hợp đồng | Không cập nhật server-owned fields; reject/ignore theo policy. |
| Customer ID | Hai tenants dùng cùng `CUST-009` | Không resolve cross-tenant. |
| Opaque reference | `"000017"` và `"17"` | Không bị nhập làm một. |
| Money | Sai currency, unsafe integer, negative | Không làm tròn hoặc convert im lặng. |
| Decimal rounding | Giá cần scale/round theo business rule | Domain chính xác, không float drift. |
| Date-only | `2026-02-30` hoặc offset timezone | Reject ngày không có thật; không đổi local date thành UTC instant. |
| Enum | Status ERP chưa biết | Không tự map thành business success. |
| State transition | Shipping đã hoàn tất nhưng status cũ đến sau | Không đưa order trở lại Draft. |
| Error | DB unique violation | `409` + stable code, không lộ table/index. |
| Auth | Token đúng nhưng resource tenant khác | Không truy cập/tiết lộ dữ liệu. |
| Missing scope | Caller chưa có `orders:create` | Không chạy use case tạo order. |
| Idempotency | Replay same key/body | Stable result, một logical effect. |
| Business key | Keys khác nhau cùng externalRef | Unique constraint bảo vệ. |
| Outage | Customer resolver timeout | Không map thành “customer absent” chắc chắn. |
| Reconciliation | Response mất sau commit | Lookup/retry không tạo đơn mới. |
| Outbox | DB commit, publish worker crash | Event còn để publish lại sau recovery. |
| Duplicate event | Hai deliveries cùng eventId | Không nhân shipment. |
| Event ordering | Event version cũ đến sau mới | Không ghi lùi state sai. |
| Cursor | Giữ filter/sort/tenant và validator | Trang tiếp đúng scope và contract. |
| Cache | Caller/tenant/version khác | Không leak response cached. |
| V1/V2 | Hai DTO khác shape, cùng domain view | Mỗi version giữ semantics đã hứa. |
| Streaming | Client đọc chậm, cursor nhiều rows | Bounded buffers, cleanup khi abort. |
| Observability | Mapper failure | Correlation/audit đủ điều tra, không log secrets. |
| Contracts | Provider đổi error code/status | Consumer contract phát hiện breaking behavior. |
| Performance | Một nghìn orders với customer names | Không N+1 unbounded downstream calls. |

### 29.1. Không chỉ so output JSON sau khi bỏ qua authorization

Một unit test mapper từ object đã lấy từ database không phát hiện controller đã query **order của tenant khác**. Phải có test qua authentication, application scope và repository filter thật ở nơi phù hợp. Tương tự, API response đúng hình dạng không chứng minh order đã commit hoặc event được phát đúng một lần.

### 29.2. Đồng bộ với OpenAPI version

Nếu v1 `totalMinor` là integer nhưng v2 trả string để hỗ trợ giá trị lớn, test SDK của mỗi version phải giữ số chính xác; không tự dùng `Number(...)` trong adapter v2 chỉ để tái sử dụng domain method cũ. Contract test cần cả request serialization lẫn response deserialization.

## 30. Các anti-pattern thường gặp và cách sửa

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| **Controller trả ORM entity trực tiếp** | Lộ fields, đổi SQL schema làm đổi API, serialization cycles. | Outbound DTO với allowlist và presenter. |
| **DTO v1 đi sâu vào domain** | Domain bị ràng buộc API version và tên fields. | DTO → typed command trong boundary. |
| **Mapper gọi nhiều services ngầm** | N+1, timeout khó thấy, test không thuần. | Resolve/batch ở application use case. |
| **Catch-all null/default success** | Timeout/unknown status bị coi không tồn tại/đã thành công. | Outcome/error variants rõ, fail safely. |
| **Copy tenantId từ request body** | Cross-tenant access và privilege escalation. | Trusted principal + authorization. |
| **Lấy ID bên ngoài làm PK nội bộ toàn cục** | Collisions, reassignment, lộ structure. | Scoped external-reference mapping. |
| **Mọi money dùng float/double** | Precision, rounding/currency drift. | Money value object, unit/scale explicit. |
| **Mọi time là ISO string** | Nhầm LocalDate/Instant/time zone. | Typed temporal semantics. |
| **Switch enum default = Confirmed** | Unknown status biến thành success nguy hiểm. | Quarantine/explicit error/versioning. |
| **DB exception trả nguyên cho client** | Leak internals, unstable codes. | Application error → Problem Details mapper. |
| **Một mapper dùng chung mọi API versions** | Đổi v2 phá v1, conditional rối. | Versioned mappers/presenters. |
| **HTTP status code nằm trong domain** | Domain phụ thuộc REST. | Domain outcome; adapter quyết HTTP. |
| **Publish event trong DB transaction qua HTTP** | Dual-write và timeout ambiguity. | Outbox/async dispatch/reconciliation. |
| **Idempotency key đổi theo retry** | Duplicate side effects. | Stable logical operation identity và server dedup. |
| **Silent normalizing invalid values** | Thay ý định caller; sai dữ liệu. | Validate/reject hoặc normalize theo contract. |
| **Cache mapping không scope tenant** | ID trùng gây rò data hoặc sai customer. | Tenant/source-aware keys, invalidation. |
| **Bật streaming nhưng buffer vào array** | Peak RAM vẫn O(n). | End-to-end backpressure và bounded batches. |
| **Mapper là nơi giữ toàn bộ business policies** | “God Mapper”, transaction và rule fragmentation. | Đặt invariants ở domain/application layer. |

### 30.1. Đổi tên class không sửa được sai ranh giới

Một controller đổi tên thành `AntiCorruptionLayer` nhưng vẫn gán raw JSON vào ORM entity, tự retry vô hạn và trả stack trace thì kiến trúc vẫn sai. Đánh giá dựa trên **quyền sở hữu dữ liệu, dependency direction và hành vi khi lỗi**, không dựa vào nhãn folder/classes.

### 30.2. Tránh abstraction quá sớm

Với một API nhỏ nội bộ, tạo hàng chục interfaces chỉ để chuyển `name` ↔ `name` có thể làm code khó theo dõi. Bắt đầu bằng một mapper rõ, testable; tách thành resolver/adapters khi có I/O, nhiều versions, semantic gaps hoặc nhiều hệ cần tích hợp.

## 31. Case study: ERP gửi đơn, WMS nhận shipment và lớp chuyển đổi bị bỏ qua

### 31.1. Bối cảnh

Nền tảng nhận đơn từ hai đối tác ERP và gửi yêu cầu xử lý tới WMS:

```text
ERP A: orderNo "000017", status=20 (accepted)
ERP B: orderNo "000017", status=30 (allocated)

Order Domain: OrderId, CustomerId, Confirmed/Fulfilled
WMS: shipmentReference, dispatchStatus, deliveryWindow
```

Một đội triển khai ban đầu viết controller:

```typescript
// Anti-pattern: trực tiếp tin và gán tất cả properties.
async function postOrder(req: Request, db: OrderDatabase) {
  const order = await db.orders.create(req.body);
  await fetch("https://wms.example/shipments", {
    method: "POST",
    body: JSON.stringify(order)
  });
  return { status: 201, body: order };
}
```

**Đây là pseudocode cố tình không an toàn**, không chứa auth/error handling và không phải đoạn nên triển khai. Vấn đề:

1. Hai ERP có cùng `orderNo` dẫn tới collision vì không scope source/tenant.
2. Body có thể chứa `tenantId`, `status`, `price` hoặc `riskScore` tự khai.
3. ERP status 20 được coi như Confirmed dù chưa reserve hàng.
4. Raw DB entity đi thẳng vào WMS, khiến WMS biết các fields nội bộ không cần.
5. HTTP call WMS được thực hiện ngay sau insert nhưng không có transaction/outbox, nên có thể DB commit mà WMS không nhận.
6. Nếu WMS đã nhận nhưng HTTP response mất, retry có thể tạo hai shipments.
7. `req.body.externalOrderId` bị ép thành number 17 ở một luồng xử lý, làm mất `000017`.
8. Response trả raw entity có thể lộ internal risk score, version hoặc PII.
9. Không phân biệt reference chưa tồn tại với timeout của Customer Service.
10. Đổi DB column hoặc domain status có thể phá API/đối tác ngay.

### 31.2. Tổ chức lại kiến trúc

```mermaid
flowchart LR
    EA["ERP A"] --> GA["Public API v1"]
    EB["ERP B"] --> GA
    GA --> MP["Partner-specific DTO mapping"]
    MP --> RES["Scoped identity resolution"]
    RES --> UC["PlaceOrder Use Case"]
    UC --> DOM["Order Domain"]
    DOM --> OUT["Order + Outbox commit"]
    OUT --> PUB["Event publisher"]
    PUB --> WM["WMS ACL & shipment request"]
    UC --> PRES["Response presenter v1"]
    PRES --> GA
```

**Bước 1 — Hợp đồng và security.** Công bố `CreateOrderRequestV1` chỉ chứa fields caller được phép set. Authenticate caller, scope tenant/source từ trusted claims, validate body/rate/size.

**Bước 2 — Định danh.** Lưu `(tenantId, sourceSystem, externalOrderId)` và map tới internal `OrderId`; giữ nguyên leading zeros. Resolve customer trong đúng tenant.

**Bước 3 — Ý nghĩa tiền/ngày/state.** Tạo `Money` với currency + exact amount, `LocalDate` cho ngày giao, và dịch ERP status thành command/event được phép. Mã `accepted` không tự biến thành confirmed khi thiếu bằng chứng reserve.

**Bước 4 — Domain transaction.** Kiểm order invariant, price source, uniqueness, idempotency và customer authorization. Ghi Order + OutboxEvent cùng transaction khi phù hợp.

**Bước 5 — Gửi WMS qua ACL riêng.** Map `OrderConfirmed` sang `CreateShipmentRequest`, có event ID/idempotency và recovery. WMS status được dịch thành fact riêng để domain xử lý, không ghi đè OrderStatus bừa bãi.

**Bước 6 — HTTP presenter.** Map result thành `201` + resource ID, `409` duplicate, `422` invalid data, `503/202` tùy operation state; không đưa private DB fields cho đối tác.

**Bước 7 — Quan sát/đối soát.** Lưu correlation, source/tenant scope, mapping version, outbox lag và reconciliation jobs cho những operations chưa rõ kết quả.

### 31.3. Vì sao không gom tất cả vào một transaction toàn cục?

ERP, Order DB và WMS có công nghệ và phạm vi sở hữu riêng; rất khó hoặc không thể yêu cầu một ACID transaction end-to-end. Use case có thể đảm bảo **local transaction** và thực hiện **eventual consistency** qua outbox/saga/compensation. API contract phải nói rõ `201` nghĩa Order resource được tạo, **không mặc định** WMS shipment đã xử lý trọn vẹn. Nếu cần “đã chấp nhận để xử lý sau”, `202 + operation monitor` có thể phù hợp hơn — đó là quyết định protocol/behavior.

### 31.4. Phân biệt thành công kỹ thuật với thành công nghiệp vụ

```text
HTTP 201 order created:
  Order persisted with valid invariants
  WMS fulfillment may still be pending

HTTP 200 GET /operations/OP-9:
  GET thành công; body.status có thể là failed

WMS HTTP 200:
  Đã nhận response; cần kiểm business status nếu contract riêng nói vậy
```

Không công bố “shipment delivered” chỉ vì có HTTP `200` từ WMS ở API lấy trạng thái. Các bên cần biết **postcondition được bảo đảm** ở từng điểm.

### 31.5. Phép thử chấp nhận

Một acceptance test hợp lý:

- ERP A và B cùng gửi `"000017"` → hai references được phân biệt.
- Cùng ERP A gửi lại key cũ sau mất response → không tạo order/shipments trùng.
- Giá/currency sai → không commit order âm thầm.
- ERP unknown status → quarantine/error đúng policy.
- Customer Service timeout → không tự biến thành NotFound/create customer.
- Token tenant B thử đọc Order A → deny.
- DB commit, publisher crash → outbox còn, event có thể retry idempotently.
- WMS duplicate event → không giao cùng một đơn hai lần do event retry.
- Domain field mới/DB schema refactor → API v1 response không lộ thêm nội bộ ngoài contract.
- Outbound status/event version mới → WMS adapter tests phát hiện drift trước release.

## 32. Quy trình ra quyết định khi thiết kế lớp chuyển đổi

Khi gặp một API giữa hai hệ thống, có thể bắt đầu từ sáu câu hỏi theo thứ tự:

### 32.1. Điều gì là một cam kết bên ngoài?

Viết ra:

```text
Request:
  method/path/media type/headers
  required vs optional vs null
  IDs, units, enums, timestamps
  authentication và idempotency requirements

Response:
  success status/body/headers
  error status/type/code
  pagination/caching/consistency semantics
  compatibility và version guarantees
```

**Nếu chưa có hợp đồng rõ, không nên vội viết mapper** vì mọi field “tương tự” sẽ bị chuyển theo giả định.

### 32.2. Ai là nguồn có thẩm quyền?

Với mỗi business attribute, đánh dấu owner: caller, Order Domain, Customer Service, Pricing Service, Payment Service hay WMS. Một consumer-supplied field không đương nhiên là authoritative, nhất là tiền, trạng thái, tenant hoặc timestamps.

### 32.3. Khác biệt chỉ là hình dạng hay khác semantics?

| Trường hợp | Cách xử lý |
| --- | --- |
| `snake_case` ↔ `camelCase` | Serializer/pure mapper thường đủ. |
| `"000017"` ↔ internal `OrderId` | Scoped reference resolver. |
| `125000 minor VND` ↔ Money | Typed conversion với đơn vị và validation. |
| ERP `accepted` ↔ domain `Confirmed` | Review business postcondition; có thể cần workflow, không phải rename. |
| DTO v1/v2 khác fields nhưng cùng use case | Versioned boundary mappers/presenters. |
| External event xảy ra trễ, có duplicate | Event ACL + version/order + idempotent processing. |

### 32.4. Quyết định khi không thể ánh xạ

Một chuyển đổi **không có đủ dữ liệu** có thể trả `UnsupportedMapping`, `ReferenceNotFound`, `TemporarilyUnavailable` hay `OutcomeUnknown`. Không lặng lẽ chọn default business state. Nếu payload hợp lệ nhưng cần xử lý sau, có thể tạo operation bất đồng bộ theo contract; nếu không có khả năng xử lý an toàn, từ chối có mã lỗi rõ.

### 32.5. Quyết định nơi giữ lỗi, retry và transaction

- **Pure mapper:** chuyển kiểu/dữ liệu xác định, không I/O.
- **Resolver/application service:** đọc nguồn dữ liệu, kiểm quyền, điều phối use case.
- **Domain:** invariants và transitions.
- **Persistence/integration adapters:** DB constraints, external client/protocol quirks.
- **API presenter:** status/body/headers và public error contract.
- **Infrastructure policy:** retry budgets, circuit breaker, tracing/metrics.

Một số cross-cutting concerns trải nhiều tầng, nhưng mỗi quyết định cần owner và nguồn dữ liệu rõ.

### 32.6. Xác nhận bằng test và telemetry

Trước release, trả lời:

1. Mapping có giữ chính xác ý nghĩa khi round-trip hoặc khi mất thông tin có chủ đích?
2. Inputs xấu/không biết/thiếu quyền có bị từ chối an toàn?
3. Retry sau timeout có làm nhân side effects?
4. Status/error/headers của API có đúng contract đang hoạt động?
5. Mapper hoặc resolver có gây N+1, cache leak, memory/CPU amplification?
6. Đã có tiêu chí đối soát và khả năng điều tra vấn đề theo operation/source?

## 33. Bài tập vận dụng

**Bài 1 — Phân lớp.** `CreateOrderRequestV1`, `PlaceOrderCommand`, `OrderAggregate`, `OrderRecord` là bốn loại gì? Vì sao không dùng một class cho cả bốn mặc định?

**Bài 2 — ACL.** ERP `accepted` có luôn tương đương Order Domain `Confirmed` không? Khi nào cần ACL thay vì đổi tên enum?

**Bài 3 — Trusted tenant.** Caller gửi `tenantId:"tenant-B"` nhưng bearer token thuộc tenant A. Application use case nên dùng tenant nào?

**Bài 4 — External ID.** ERP A và ERP B cùng gửi `externalOrderId:"000017"`. Có nên coi là một đơn hay hai? Điều gì quyết định?

**Bài 5 — Leading zeros.** Mapping `"000017"` → number `17` có thể tạo lỗi gì trong đối soát?

**Bài 6 — Money.** Client gửi `unitPriceMinor:125000` và `currency:"VND"`. Tại sao domain cần `Money` chứ không chỉ `number`?

**Bài 7 — Giá có thẩm quyền.** Giá client gửi thấp hơn catalog. Mapper có nên ghi thẳng giá đó vào đơn không?

**Bài 8 — int64.** External amount lên tới 9.007.199.254.740.993 minor units. Vì sao dùng JavaScript `number` có nguy cơ sai?

**Bài 9 — Date-only.** `requestedDeliveryDate:"2026-12-02"` có phải `2026-12-02T00:00:00Z` không?

**Bài 10 — Timestamp.** `09:00+07:00` và `02:00Z` cùng ngày có phải cùng instant? Nếu sort theo instant, dùng so chuỗi nguyên văn có an toàn không?

**Bài 11 — Enum mới.** ERP thêm `partially_allocated`. Mapper có default sang `Confirmed` để tránh lỗi không?

**Bài 12 — Null vs absent.** Với `application/merge-patch+json`, thiếu `deliveryNote` và `"deliveryNote":null` thường khác gì?

**Bài 13 — PUT/PATCH.** Dùng một generic partial mapper cho cả PUT và PATCH mà không nêu semantics có an toàn không?

**Bài 14 — Mass assignment.** Request JSON chứa `status:"fulfilled"` dù người dùng chỉ được tạo đơn. Rủi ro và phòng vệ?

**Bài 15 — Response leak.** Controller serialize toàn `OrderAggregate` có `internalRiskScore`. Cần làm gì?

**Bài 16 — HTTP error.** DB unique constraint ném `ConstraintViolation(orders_tenant_ref_key)`. Có nên trả nguyên lỗi đó cho client?

**Bài 17 — Error taxonomy.** Vì sao `CustomerNotFound`, `CustomerResolverTimeout` và `CustomerUnauthorized` không nên cùng được map thành `null`?

**Bài 18 — Retry.** Client POST tạo order, server commit thành công nhưng trả response bị mất. Client nên tạo `Idempotency-Key` mới hay giữ key cũ?

**Bài 19 — Hai keys.** Cùng externalOrderId được gửi với hai idempotency keys khác nhau. Idempotency theo key đã đủ bảo vệ business uniqueness chưa?

**Bài 20 — Outbox.** DB đã commit nhưng publish event sang WMS thất bại. Transactional Outbox giúp gì? Nó có cam kết exactly-once end-to-end không?

**Bài 21 — Fact và command.** Nhận event `shipment.dispatched` từ WMS, có nên dịch thẳng thành command `DispatchShipment` để gọi WMS thêm lần nữa không?

**Bài 22 — HTTP 200.** WMS trả `HTTP 200` cho `GET /shipments/SHP-1` với body `status:"failed"`. Hành động shipment có thành công không?

**Bài 23 — V1/V2.** Domain đổi tên enum nội bộ từ `Confirmed` sang `ReadyToShip`. Có bắt buộc đổi `status` public v1 không?

**Bài 24 — Public compatibility.** V2 đổi từ integer `totalMinor` sang string `total.amount`. Vì sao không nên âm thầm thay shape trên v1?

**Bài 25 — Query cost.** Mapping 1.000 orders, mỗi row gọi Customer Service lấy tên. Hiệu năng có thể gặp vấn đề gì?

**Bài 26 — Cursor.** Tại sao mapper chuyển `nextCursor` thành một string opaque không tự bảo đảm không mất/lặp records khi bảng thay đổi?

**Bài 27 — CDC.** Consumer test với mock đọc đúng `id/status`. Đã chứng minh provider thật giữ authorization và transaction chưa?

**Bài 28 — Cache mapping.** Resolver cache key chỉ dùng `externalCustomerCode`, không dùng tenant. Rủi ro?

**Bài 29 — Timeout.** Gọi ERP bị connection reset sau khi gửi body. Có nên map thành “ERP từ chối yêu cầu” chắc chắn không?

**Bài 30 — Event dedup.** Outbox publisher phát lại cùng `order.created` sau mất ACK. Consumer WMS cần làm gì?

**Bài 31 — Audit.** `requestId` và `idempotencyKey` có cùng chức năng không? Tại sao nên phân biệt?

**Bài 32 — Chọn kiến trúc.** Một service nội bộ và domain có fields giống nhau; một ERP legacy có mã trạng thái khác biệt và thường timeout. Cả hai có cần ACL phức tạp như nhau không?

<details>
<summary>Gợi ý đáp án</summary>

1. Theo thứ tự: external DTO, application command, domain aggregate và persistence record. Chúng khác owner/lifecycle/validation/schema và thay đổi độc lập; một class duy nhất làm các ranh giới bị coupling.
2. Không. `accepted` có thể chưa giữ hàng hoặc chưa hoàn thành business postcondition của Confirmed. Cần review semantics, state machine và có thể đưa qua workflow/ACL riêng.
3. Tenant A từ trusted authentication context; không tin `tenantId` của caller. Còn phải kiểm quyền operation/resource, không chỉ lấy đúng ID.
4. Có thể là hai đơn nếu business uniqueness được scope theo `(tenant, source, externalRef)`. Hợp đồng và data ownership quyết định.
5. Mất định danh opaque, nhầm hai references, lỗi lookup/uniqueness và reconciliation; phải giữ nguyên string.
6. `Money` gắn số lượng với currency/units/precision/rounding; number trần có thể bị coi sai tiền hoặc trộn currency.
7. Không tự động. Cần chính sách owner giá, đối chiếu hoặc từ chối discrepancy; không cho caller thay giá có thẩm quyền bằng DTO tùy ý.
8. Vượt `Number.MAX_SAFE_INTEGER`, JS `number` không biểu diễn mọi integer chính xác. Cần wire contract string/precise codec và bigint/decimal bên trong.
9. Không. Đó là local date chưa có time zone; gán UTC midnight có thể làm lệch ngày/ý nghĩa giao hàng.
10. Cùng instant. So lexical chuỗi có offsets khác có thể sai; cần chuẩn hóa/so temporal instant.
11. Không. Unknown status phải có handling tường minh (reject/quarantine/versioning) và review workflow, tránh biến trạng thái chưa biết thành success.
12. Field thiếu thường là “giữ nguyên”, `null` là “xóa member” theo JSON Merge Patch; phải giữ khác biệt ở patch mapper.
13. Không. PUT và PATCH có HTTP semantics/format riêng, cần public contract và validation tương ứng.
14. Caller có thể ép server-owned state. Dùng request DTO allowlist, reject fields ngoài hợp đồng theo policy, auth và domain invariants.
15. Dùng outbound presenter/response DTO chủ động chọn fields theo principal/resource scope, không serialize aggregate raw.
16. Không. Dịch thành domain/app duplicate outcome rồi `409 + stable code` theo contract; lọc SQL/internal details.
17. Ba điều kiện dẫn tới recovery khác nhau: absent, unavailable và denied; gom thành null gây tạo trùng hoặc rò/chặn sai.
18. Giữ cùng logical idempotency key theo scope/TTL, truy vấn operation nếu cần; không tự tạo key mới vì mất ACK.
19. Chưa. Cần unique business constraint `(tenant, source, externalRef)` và concurrency protection.
20. Ghi Order + OutboxEvent trong transaction nội bộ giúp tránh bỏ quên event khi publish fail; dispatcher retry. Không tự bảo đảm exactly-once delivery/processing end-to-end.
21. Không. `shipment.dispatched` là fact đã xảy ra; domain nên record fact/transition có idempotency, không gửi thêm lệnh dispatch.
22. Không nhất thiết. HTTP GET thành công, nhưng business status là failed. Cần đọc đúng response contract.
23. Không nhất thiết nếu external semantics vẫn giữ được. Outbound mapper bảo vệ v1; nếu postcondition đổi thật, cần version/migration.
24. Clients v1 đang parse integer; đổi type/shape là breaking, cần v2 hoặc opt-in migration với tests.
25. N+1 downstream calls, tăng latency/traffic/quota, timeout; nên batch/prefetch ở application query service rồi map thuần.
26. Mapper không kiểm DB snapshot/ordering; cursor còn phụ thuộc consistent query, sort key và dataset mutations. Cần data consistency protocol/reconciliation.
27. Chưa. Mock test shape/request, provider integration/security/transaction tests mới kiểm behavior thực.
28. Hai tenants có cùng external code bị resolve sang customer của nhau, nguy cơ sai đơn và lộ dữ liệu. Cache key phải scope theo tenant/source, có invalidation.
29. Không. Outcome có thể đã commit. Cần OutcomeUnknown, operation lookup/retry theo idempotency và đối soát.
30. Dedupe theo event ID/aggregate version, lưu processed record đủ bền và bảo vệ business action không bị lặp.
31. Không. Request ID mô tả một HTTP attempt; idempotency key mô tả logical operation qua nhiều attempts. Dùng lẫn làm mất dedup hoặc trace.
32. Không. Ranh giới đơn giản có thể dùng pure DTO mapper; ERP legacy khác semantics cần resolver, ACL, retry/reconciliation và versioning. Độ phức tạp theo rủi ro chứ không theo nhãn kiến trúc.

</details>

## 34. Checklist đánh giá lớp chuyển đổi trước khi phát hành

1. **Ngữ cảnh:** Đã xác định rõ hai bên thuộc bounded contexts nào và đâu là public API boundary?
2. **Contract:** Request/response/status/headers/media types và các tính chất tương thích đã được công bố?
3. **Ownership:** Mỗi field có owner/source of truth; không tin giá, trạng thái hoặc quyền do caller tự khai?
4. **Inbound validation:** Parse, schema, length/depth/size, enum và unknown fields được kiểm trước use case?
5. **Trusted identity:** Tenant/principal/scope đến từ authentication context, không từ JSON body/headers không tin?
6. **Authorization:** Có object/field-level permissions và data-access tenant isolation ở nơi có thẩm quyền?
7. **Identifiers:** External ID và internal ID được tách, uniqueness có scope, leading zeros được giữ?
8. **Customer/reference resolution:** Có quy tắc resolve, invalidation, missing/unavailable/denied phân biệt?
9. **Money:** Currency, minor/major units, precision, overflow, rounding và giá có thẩm quyền rõ?
10. **Time:** Date-only, local time, instant, timezone/offset, precision và timestamp authority rõ?
11. **Enums:** Unknown values không tự default thành business success; mappings có business review?
12. **PATCH semantics:** Missing/null/clear và JSON Merge Patch/JSON Patch/PUT được phân biệt?
13. **Commands:** Application command mang ý định và trusted context, không mang raw HTTP/ORM semantics?
14. **Domain invariants:** State transitions, validations có tính transaction và business source of truth?
15. **Errors:** Domain outcomes được map thành HTTP codes/Problem Details ổn định, không lộ internal exceptions?
16. **Success:** `201` nghĩa resource đã tạo, `202` nghĩa accepted để xử lý; postcondition đúng?
17. **Response projection:** Chỉ trả fields được phép và đúng version, không serialize domain entity trực tiếp?
18. **Idempotency:** Logical operation key có scope/fingerprint/TTL, replay và concurrent requests được xử lý?
19. **Business uniqueness:** DB constraints/transaction ngăn duplicate khi keys khác nhau?
20. **Downstream failure:** Timeout/lost ACK được giữ là outcome unknown khi không có bằng chứng chắc chắn?
21. **Retry policy:** Có budget/backoff/circuit breaker, không retry mù operations có side effects?
22. **Outbox/event:** Domain event và integration event tách, DB/event dual-write được xử lý?
23. **External messages:** Fact/command, event ordering, dedup, schema versions và WMS/ERP ACL rõ?
24. **Consistency:** Khi dữ liệu thay đổi hoặc eventual consistency, API có hứa đúng điều mình kiểm được?
25. **Pagination:** Sort/filter/tenant/cursor bound đúng, stable ordering và page completion rõ?
26. **Cache:** Không dùng cached external mappings/responses vượt tenant, TTL/validation theo policy?
27. **Performance:** Mapping có N+1 I/O, unbounded memory, object expansion hoặc slow streaming không?
28. **Versioning:** DTOs/presenters v1/v2 độc lập, không lôi API version flags vào khắp domain?
29. **Testability:** Pure mappers, application use cases, HTTP contracts, DB/concurrency/security và end-to-end faults đều có nơi test?
30. **Observability:** Mapping version/source, correlation, operation state, audit và reconciliation có đủ điều tra?
31. **Privacy:** Logs, errors, events, external references và response fields không lộ secrets/PII ngoài quyền?
32. **Unknown mappings:** Không silently coerce dữ liệu không hiểu; có reject/quarantine/recovery?
33. **Compatibility:** Có consumer-driven contract, OpenAPI diff và kế hoạch deprecation/sunset khi cần?
34. **Thiết kế vừa đủ:** Lớp chuyển đổi được chia theo trách nhiệm, không là “God Mapper”, cũng không tạo abstractions vô ích?
35. **Xác minh business correctness:** Chạy kiểm thực tế trên trạng thái, side effects và data consistency, không chỉ JSON parse/HTTP 2xx?

## 35. Tài liệu tham khảo và những điểm cần ghi nhớ

- [Eric Evans — Domain-Driven Design](https://www.domainlanguage.com/ddd/): khái niệm bounded contexts, ubiquitous language và Anti-Corruption Layer. Đây là nguồn đọc nền tảng về modeling, không phải chuẩn HTTP.
- [Martin Fowler — Anti-Corruption Layer](https://martinfowler.com/bliki/AntiCorruptionLayer.html): lý do dùng translation layer để bảo vệ domain model khi tích hợp hệ thống khác.
- [Alistair Cockburn — Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture/): Ports and Adapters, giảm phụ thuộc domain vào UI/DB/transport.
- [Chris Richardson — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox): xử lý dual-write database và message publishing, kèm giới hạn của at-least-once delivery.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, status, representation, authentication-related responses, conditional requests và nguyên tắc idempotent methods.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): thông báo lỗi có cấu trúc và application extensions.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): ý nghĩa `null` và thiếu field trong merge patch.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): các thao tác `add/remove/replace/move/copy/test` cho patch documents.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): cách PATCH biểu thị partial modifications theo patch document format.
- [RFC 3339 — Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339): timestamp biểu thị time/offset; không thay thế business meaning của local date.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): contract requests/responses, schemas, headers, security schemes và versioned documentation.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): required/optional, nullable unions và constraints cho JSON payload validation.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Broken Object Level Authorization, unrestricted property access và resource consumption.
- [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html): lý do không bind request trực tiếp vào domain/persistence models; allowlists và DTO design.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authorization, validation, lỗi API, logging và headers.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): đọc mở rộng về nguồn dữ liệu có thẩm quyền, distributed failures, consistency, messages và reconciliation.

**Điểm ghi nhớ:** Tại một **ranh giới nhiều hệ thống**, hợp đồng JSON/HTTP và mô hình domain thường khác nhau không chỉ về tên field mà cả **ngôn ngữ nghiệp vụ, quyền sở hữu, định danh, trạng thái, tiền, thời gian và cách phục hồi khi lỗi**. Lớp chuyển đổi đúng làm nhiệm vụ **hiểu và bảo vệ ý nghĩa**, chứ không chỉ copy dữ liệu:

- **Inbound:** nhận đúng contract, xác thực/kiểm quyền, chuyển external DTO thành command có trusted context; chỉ resolve references và thực thi invariants ở tầng có đủ dữ liệu.
- **Outbound:** chuyển domain outcome thành public representation/status/error đã cam kết, không làm lộ internals, giữ compatibility theo phiên bản.
- **Giữa hệ thống:** dùng ACL/ports/adapters để bảo vệ bounded contexts; xử lý idempotency, unique references, outbox, retries, events và trạng thái không chắc chắn bằng workflows rõ.
- **Khi tiến hóa:** thay DTO/mapping ở boundary nếu chỉ đổi representation; nếu thay business semantics thì phải review domain policy, contract version và migration. Không mặc định mapper có thể che mọi breaking change.
- **Để tin cậy:** kiểm thử cả wire contract lẫn quyền, transaction, concurrency, mất ACK, eventual consistency và data completeness; quan sát mapping/reconciliation trong vận hành thật.

Một API tích hợp tốt **không buộc đối tác hiểu cấu trúc domain hoặc database của mình, cũng không buộc domain sống theo các mã trạng thái của đối tác**. Nó tạo một đường dịch có thể hiểu, có thể kiểm thử và có trách nhiệm giữa các hệ thống — đồng thời giữ đúng những điều đã hứa với consumer.
