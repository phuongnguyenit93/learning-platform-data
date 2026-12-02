# Giảm phụ thuộc bằng mô hình dữ liệu trao đổi độc lập với schema lưu trữ

Một hệ thống bán hàng có API `GET /v1/orders/{orderId}` dành cho ứng dụng di động, đối tác vận chuyển và dịch vụ chăm sóc khách hàng. Ban đầu toàn bộ đơn hàng được lưu trong một bảng `orders`, gồm các cột `id`, `customer_id`, `state_code`, `total_minor` và `created_at`. Sau một năm, doanh nghiệp tách thanh toán sang Billing Service, chuyển trạng thái đơn hàng sang workflow engine và thay khóa chính của database.

Nếu response API được sinh trực tiếp từ hàng dữ liệu hoặc entity ORM, thay đổi nội bộ có thể buộc tất cả client sửa parser, đổi field, đổi cách hiểu trạng thái và thậm chí đổi ID. Đây là **phụ thuộc không cần thiết**: đối tác muốn biết một đơn hàng gồm gì và đang ở trạng thái nào, không cần biết doanh nghiệp lưu dữ liệu trong bảng nào.

Giải pháp là thiết kế **mô hình dữ liệu trao đổi** (*exchange model*, *API representation*, *DTO*) như một hợp đồng ổn định tại ranh giới hệ thống. Lớp ánh xạ chuyển đổi giữa dữ liệu nội bộ và mô hình công khai. Nhờ vậy, schema lưu trữ, quan hệ bảng, ORM và cấu trúc dịch vụ có thể tiến hóa mà không tự động trở thành thay đổi phá vỡ hợp đồng API.

Bài thuộc chương **Thiết kế API tại ranh giới nhiều hệ thống** của module **INTEGRATION_API_FUNDAMENTALS**. Theo mục tiêu xây nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống, bài học tập trung vào mô hình request-response, kiểu dữ liệu và HTTP, đồng thời cân nhắc bảo mật, độ tin cậy, hiệu năng và khả năng tương thích khi nhiều hệ thống cùng trao đổi dữ liệu.

Sau bài học, bạn có thể:

- Phân biệt **schema lưu trữ**, **mô hình nghiệp vụ nội bộ** và **mô hình trao đổi qua API**.
- Thiết kế representation không lộ các ràng buộc ngẫu nhiên của bảng, ORM và hệ thống nguồn.
- Chọn ID, status, đơn vị tiền, timestamp, nullable và danh sách liên kết có ngữ nghĩa ổn định.
- Xây lớp chuyển đổi có kiểm tra quyền, nguồn sự thật và tính nhất quán.
- Tiến hóa database/ERP/CRM mà vẫn giữ contract của client cũ.
- Nhận diện rủi ro mass assignment, rò rỉ PII, N+1 queries, cache không đúng và dữ liệu tổng hợp chậm.
- Kiểm thử schema, mapping, hành vi, versioning và migration ở ranh giới tích hợp.

## 1. Vấn đề thật sự: client bị kéo vào quyết định lưu trữ

Xét một API phản hồi thẳng theo cấu trúc bảng:

```json
{
  "id": 184752,
  "cust_fk": 3519,
  "state_cd": "P3",
  "gross_minor_vnd": 1290000,
  "created_ts": "2026-11-27 09:45:00",
  "deleted_flag": 0,
  "row_version": 17
}
```

Payload này hé lộ nhiều chi tiết nội bộ:

- `id` là khóa chính số của database, có thể không ổn định khi hợp nhất/di chuyển dữ liệu.
- `cust_fk` là foreign key, không nhất thiết là customer identifier công khai.
- `state_cd: "P3"` là mã trạng thái riêng của storage, buộc client hiểu bảng mã nội bộ.
- `gross_minor_vnd` gắn tên field với đơn vị và chính sách lưu trữ riêng.
- `created_ts` thiếu timezone, dễ gây lỗi khi hệ thống phân bố nhiều vùng.
- `deleted_flag` và `row_version` là metadata lưu trữ, không nhất thiết dành cho người tiêu dùng API.

Giả sử nhóm database đổi cột `gross_minor_vnd` thành `amount_minor` và đưa status sang bảng `order_state_history`. Nếu API serialize trực tiếp entity, client có thể phải cập nhật mặc dù **nghiệp vụ “đọc đơn hàng” không hề thay đổi**.

Một mô hình trao đổi ổn định hơn:

```json
{
  "orderId": "ord_7H2K9",
  "status": "paid",
  "total": {
    "amountMinor": 1290000,
    "currency": "VND"
  },
  "createdAt": "2026-11-27T02:45:00Z"
}
```

Client được hứa một ý nghĩa rõ ràng:

- `orderId` là định danh tài nguyên công khai và ổn định.
- `status` thuộc tập giá trị nghiệp vụ được tài liệu hóa.
- `total` mang số tiền cùng đơn vị/currency rõ ràng.
- `createdAt` là một thời điểm có múi giờ xác định.
- Metadata lưu trữ không bị lộ chỉ vì entity có các cột đó.

**Điểm cốt lõi:** Mô hình trao đổi được quyết định từ nhu cầu của consumer và ngữ nghĩa nghiệp vụ; schema lưu trữ được quyết định từ nhu cầu ghi, truy vấn, ràng buộc và tối ưu nội bộ. Hai mô hình có thể giống nhau ở một vài trường nhưng **không nên bị ràng buộc phải giống nhau**.

## 2. Ba mô hình khác nhau trong cùng một ứng dụng

| Mô hình | Trách nhiệm | Ai sở hữu? | Ví dụ |
|---|---|---|---|
| **Persistence model** | Lưu trữ, index, FK, transaction, ORM mapping | DB/data-owning service | `orders.state_cd`, `payment_records` |
| **Domain/application model** | Quy tắc, value object, invariants, workflows | Domain/service | `Order`, `Money`, `PaymentStatus` |
| **Exchange/API model** | Dữ liệu và ngữ nghĩa mà hệ thống khác được phép dựa vào | Chủ sở hữu API contract | `OrderResponse`, `CreateOrderRequest` |

Một số ứng dụng nhỏ không cần ba tập class vật lý riêng biệt, nhưng ba **trách nhiệm** vẫn khác nhau. Càng nhiều consumer độc lập, càng nhiều nguồn dữ liệu hoặc chu kỳ triển khai khác nhau, việc tách ranh giới càng có giá trị.

### 2.1. Luồng đọc và ghi

```mermaid
flowchart LR
    C["Client / Partner"] --> H["HTTP API contract"]
    H --> V["Auth + request validation"]
    V --> A["Application / domain rules"]
    A --> R["Repositories / adapters"]
    R --> DB[("DB / CRM / ERP / Billing")]
    A --> M["Response mapper / projection"]
    M --> H
```

**Luồng vào**: request DTO → xác thực và validation → command/domain operation → persistence hoặc upstream calls.

**Luồng ra**: domain/read model → field selection và kiểm tra quyền → response DTO → JSON/HTTP.

Trong code thực tế, không nên tin rằng mapper tự làm tất cả công việc bảo mật. Authorization thường cần được thực hiện từ khi chọn nguồn dữ liệu, tiếp tục áp dụng field-level policy trước khi dựng response.

### 2.2. Ranh giới này là hợp đồng, không chỉ một thư viện mapping

Tách một class `OrderEntity` thành `OrderDto` rồi copy toàn bộ field với cùng tên **không tự tạo độc lập**. Nếu mọi lần thêm cột DB lại tự động thêm field DTO, hoặc response public chứa trực tiếp enum nội bộ, coupling vẫn còn.

Cần quyết định có chủ đích:

- Field nào consumer thật sự cần?
- Định danh nào được cam kết ổn định?
- Value semantics nào phù hợp xuyên hệ thống?
- Dữ liệu được phép tiết lộ cho vai trò nào?
- Khi schema DB đổi, mapping có giữ nguyên API representation được không?
- Khi có nhiều nguồn sự thật, ai chịu trách nhiệm hợp nhất?

## 3. Các dạng coupling khi expose schema lưu trữ

| Loại phụ thuộc | Dấu hiệu | Hậu quả |
|---|---|---|
| **Cấu trúc** | Field public trùng tên cột DB | Rename/split/merge bảng gây breaking change |
| **Kiểu dữ liệu** | Public dùng DB-specific type hoặc FK numeric | Chuyển DB/ORM làm đổi wire type |
| **Mã trạng thái** | Client biết `P3`/`S7` của storage | Đổi workflow engine phá client |
| **Quan hệ** | Client phải đi qua nhiều bảng hoặc endpoint tương tự JOIN | N+1 calls, phụ thuộc cấu trúc nội bộ |
| **Thứ tự/khóa** | Pagination dùng row ID không có ý nghĩa ổn định | Data migration gây đảo thứ tự/duplicate |
| **Bảo mật** | Entity serializer tự phơi tất cả cột | Lộ internal flags, PII, dữ liệu chỉ dành cho admin |
| **Hiệu năng** | Response luôn tải toàn bộ entity graph | Payload lớn, N+1, DB overfetch |
| **Triển khai** | Client phải nâng khi schema migration chạy | Không thể deploy độc lập |
| **Ngữ nghĩa** | Cùng field nhưng đơn vị, timezone, status mang nghĩa của một DB | Consumer hiểu sai thông tin nghiệp vụ |

API phụ thuộc schema lưu trữ khiến **quyết định tối ưu nội bộ trở thành nghĩa vụ tích hợp công khai**. Chi phí lớn nhất thường xuất hiện về sau, khi client của nhiều đối tác đã được triển khai và không thể cập nhật cùng một ngày.

## 4. Thiết kế exchange model từ use case, không từ danh sách cột

Trước khi viết DTO, hỏi:

1. Consumer là ai: web, mobile, đối tác vận chuyển, kế toán, dashboard hay hệ thống khác?
2. Consumer cần **thực hiện quyết định gì** dựa trên response?
3. Dữ liệu nào là bắt buộc để hoàn thành quyết định đó?
4. Field nào có nguồn sự thật và ý nghĩa rõ ràng?
5. Dữ liệu nào nhạy cảm hoặc không được phép tiết lộ?
6. Những thuộc tính nào có thể thay đổi nhanh và cần freshness/consistency riêng?
7. Những field nào dự kiến có khả năng mở rộng trong tương lai?

Ví dụ tài nguyên đơn hàng có thể phục vụ ba nhu cầu:

| Consumer | Cần biết | Không nên buộc họ biết |
|---|---|---|
| Ứng dụng mua hàng | ID, items, total, status, timeline công khai | DB FK, fraud score, lock version |
| Đối tác vận chuyển | Mã giao hàng, địa chỉ được phép nhận, trạng thái bàn giao | Chi tiết thanh toán, giá vốn, toàn bộ profile |
| Hệ thống kế toán | Mã tham chiếu, khoản tiền, thuế, currency, chứng từ | Cấu trúc session và trạng thái giỏ hàng |
| Chăm sóc khách hàng | Summary, trạng thái, những action được phép | Credentials, thông tin risk nội bộ |

Không phải cứ **một entity** là có **một DTO cho mọi consumer**. Có thể có resource representations riêng theo operation, vai trò hoặc mục đích — với các schema/hợp đồng rõ để tránh over-fetching và lộ dữ liệu.

### 4.1. Tránh cả hai cực đoan

**Cực đoan A — expose ORM trực tiếp:** nhanh ở thời điểm đầu nhưng khó thay DB/schema, dễ lộ dữ liệu.

**Cực đoan B — tạo hàng chục lớp mapping phức tạp không mang giá trị:** tăng chi phí bảo trì, lỗi chuyển đổi và độ trễ không cần thiết.

Nên dùng **độ tách phù hợp**: DTO rõ ở ranh giới public, mapping có test, nội bộ tự do chọn cách tổ chức. Với CRUD nội bộ rất đơn giản và chỉ có một consumer cùng vòng deploy, mô hình có thể gần nhau; quyết định là **có chủ đích**, không phải ghép cứng mặc định.

## 5. Ví dụ SQL nội bộ và API representation độc lập

### 5.1. Schema lưu trữ phiên bản A

Giả sử một database có:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    public_id VARCHAR(40) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    state_cd VARCHAR(12) NOT NULL,
    total_minor BIGINT NOT NULL,
    currency_cd CHAR(3) NOT NULL,
    created_utc TIMESTAMP NOT NULL
);
```

Đây là **schema giả định minh họa**, không phải khuyến nghị portable cho mọi DB. Quy ước timezone/timestamp thực tế phụ thuộc database driver và cách lưu. Có hệ quản trị hỗ trợ timestamp-with-timezone và có hệ không.

API cần trả:

```json
{
  "orderId": "ord_7H2K9",
  "status": "paid",
  "total": {
    "amountMinor": 1290000,
    "currency": "VND"
  },
  "createdAt": "2026-11-27T02:45:00Z"
}
```

Mapping tường minh:

| Storage A | Domain/API | Quy tắc |
|---|---|---|
| `orders.public_id` | `orderId` | Public ID opaque, không dùng primary key DB |
| `orders.state_cd = P3` | `status = paid` | Ánh xạ theo business semantics |
| `orders.total_minor` | `total.amountMinor` | Đơn vị minor của currency, không tự đổi |
| `orders.currency_cd` | `total.currency` | ISO currency code, validate |
| `orders.created_utc` | `createdAt` | Serialize thành instant RFC 3339/ISO 8601 có offset |
| `orders.customer_id` | Không trả | Chỉ dùng nội bộ kiểm tra phạm vi/quyền |

### 5.2. Schema lưu trữ phiên bản B

Sau khi tách hệ thống, dữ liệu được tổ chức lại:

```sql
CREATE TABLE order_headers (
    internal_id UUID PRIMARY KEY,
    external_order_key VARCHAR(40) NOT NULL UNIQUE,
    account_ref UUID NOT NULL,
    lifecycle_state VARCHAR(20) NOT NULL,
    opened_at_utc TIMESTAMP NOT NULL
);

CREATE TABLE order_amount_snapshots (
    order_internal_id UUID NOT NULL,
    revision BIGINT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    PRIMARY KEY (order_internal_id, revision)
);
```

Billing và fulfillment còn có service/DB riêng. **Public response có thể giữ nguyên** nếu lớp projection biết ghép snapshot và chuyển `lifecycle_state` sang giá trị được cam kết.

```mermaid
flowchart LR
    C["Consumer: GET /v1/orders/ord_7H2K9"] --> API["Order API v1 contract"]
    API --> MAP["Stable OrderResponse projection"]
    MAP --> A["Storage A: orders row"]
    MAP --> B["Storage B: header + amount snapshots"]
    MAP --> S["Billing / Fulfillment services"]
```

Các nhánh A/B thể hiện **lựa chọn kiến trúc hoặc giai đoạn migration**, không hàm ý một request luôn cần đọc cả A và B. Trong rollout, phải có cơ chế định tuyến và nguồn sự thật tránh ghép dữ liệu sai revision.

### 5.3. Điều gì được phép thay mà không đổi contract?

Có thể đổi tên cột, split table, normalize dữ liệu, tối ưu index, chuyển từ một DB sang service khác hoặc thay ORM **khi**:

- Các field public vẫn có cùng ý nghĩa và kiểu.
- Public ID vẫn ổn định.
- Trạng thái trả ra đúng quy tắc nghiệp vụ cũ.
- Authorization, visibility và dữ liệu private không bị đổi ngoài ý muốn.
- Freshness/consistency bảo đảm ít nhất như hợp đồng đã cam kết.
- Status/header/error/retry semantics không bị thay ngầm.
- Performance và SLO không giảm ngoài mức chấp nhận.

**Độc lập schema không có nghĩa thay đổi nội bộ luôn vô hại**. Mapping có thể che thay đổi storage, nhưng không thể “ảo thuật” khôi phục một ngữ nghĩa mà hệ thống mới không còn cung cấp.

## 6. Tách DTO đọc và DTO ghi

Một lỗi phổ biến là dùng một model cho database, response và body cập nhật:

```json
{
  "id": 184752,
  "customerId": 3519,
  "status": "paid",
  "totalMinor": 1290000,
  "isApproved": true,
  "createdAt": "2026-11-27T02:45:00Z"
}
```

Nếu client có thể gửi nguyên object vào `POST`/`PATCH`, các field như `isApproved`, `totalMinor` hoặc `customerId` có thể bị sửa trái phép (*mass assignment/overposting*).

Nên có các hợp đồng theo mục đích:

- **CreateOrderRequest**: những field caller được phép cung cấp, ví dụ items và delivery preference.
- **UpdateOrderRequest** hoặc **OrderPatch**: tập field cập nhật được phép, ngữ nghĩa absent/null rõ.
- **OrderResponse**: public ID, state và các giá trị server đã chốt.
- **OrderAdminResponse** nếu có: field chỉ dành cho quyền phù hợp, không reuse bừa DTO public.

### 6.1. Request tạo đơn chỉ nhận ý định

```json
{
  "clientOrderRef": "customer-cart-991",
  "items": [
    {"sku": "SKU-001", "quantity": 2}
  ],
  "fulfillmentMethod": "delivery",
  "shippingAddressId": "addr_52H"
}
```

Client **không** được tự gửi `status: paid`, `totalMinor` hoặc `internalPaymentId` như nguồn sự thật. Server tính tiền, kiểm tra địa chỉ thuộc quyền caller và chọn transition hợp lệ.

### 6.2. Response là kết quả đã được server diễn giải

```json
{
  "orderId": "ord_7H2K9",
  "status": "reserved",
  "total": {
    "amountMinor": 1290000,
    "currency": "VND"
  },
  "items": [
    {
      "sku": "SKU-001",
      "quantity": 2,
      "lineTotalMinor": 1290000
    }
  ],
  "createdAt": "2026-11-27T02:45:00Z"
}
```

Đây là **hợp đồng response**, không phải ảnh chụp nguyên một hàng storage. Ngay cả khi backend dùng cùng tên cho một số field, quyền sửa và nguồn tính của chúng là khác nhau.

## 7. Định nghĩa hợp đồng máy đọc được bằng OpenAPI/JSON Schema

OpenAPI 3.1 cho phép định nghĩa schema response độc lập với entity/database. Ví dụ rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Biểu diễn đơn hàng được phép xem
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '401':
          description: Thiếu credential hợp lệ
        '403':
          description: Không có quyền
        '404':
          description: Không tìm thấy hoặc không được tiết lộ
components:
  schemas:
    Money:
      type: object
      additionalProperties: false
      required: [amountMinor, currency]
      properties:
        amountMinor:
          type: integer
          format: int64
          minimum: 0
        currency:
          type: string
          minLength: 3
          maxLength: 3
          description: Mã tiền tệ theo hợp đồng
    OrderResponse:
      type: object
      required: [orderId, status, total, createdAt]
      properties:
        orderId:
          type: string
          description: Định danh công khai ổn định; không phụ thuộc DB PK.
        status:
          type: string
          enum: [reserved, payment_pending, paid, shipping, cancelled]
        total:
          $ref: '#/components/schemas/Money'
        createdAt:
          type: string
          format: date-time
          description: Thời điểm UTC khi đơn được tạo
```

Mô tả này tách *wire shape* khỏi schema storage, nhưng chưa định nghĩa hết hành vi, ví dụ status transition, nguyên tắc tính tiền, timezone, cập nhật quyền hoặc endpoint ghi. Những phần đó cần tài liệu nghiệp vụ và kiểm thử riêng.

### 7.1. Dùng schema độc lập không có nghĩa tự động tương thích

Nếu server đổi `amountMinor` từ số nguyên sang chuỗi mà không version, client SDK cũ vẫn có thể lỗi. Nếu mở rộng enum `status`, SDK có decoder đóng có thể crash.

Độc lập với database **cho phép chủ động quyết định lúc nào thay API**; nó không miễn trách nhiệm quản lý version và tương thích ngược.

## 8. ID công khai và khóa nội bộ: hai vòng đời khác nhau

Một khóa chính trong database thường tối ưu truy cập hoặc liên kết bảng. Một public ID là **định danh mà consumer được phép lưu lại, dùng trong URI, audit và tích hợp lâu dài**.

### 8.1. Các quy tắc nên cân nhắc

- Public ID ổn định qua backup/restore/migration và chuyển storage provider.
- Không dùng giá trị chứa bí mật hoặc lộ trực tiếp thông tin nhạy cảm.
- Tránh dựa vào tính liên tiếp của auto-increment để phân quyền hoặc làm con trỏ pagination.
- Nếu có nhiều hệ thống nguồn, định nghĩa phạm vi unique và quy tắc ánh xạ.
- Không recycle public ID cho đối tượng nghiệp vụ khác sau xóa/merge.
- Khi record được hợp nhất, phải công bố alias/redirect/lookup semantics phù hợp.
- Mọi endpoint nhận public ID vẫn phải kiểm tra **object-level authorization**.

Ví dụ:

```text
Public API ID:          ord_7H2K9
Order DB internal UUID: 1d5b... (ví dụ nội bộ)
Billing external ref:   bil_74Q
ERP order reference:    ER-2026-10987
```

Một *identity mapping* nội bộ có thể nối các giá trị này. Client không cần biết bản ghi đã chuyển từ internal UUID sang một internal ID khác.

### 8.2. Không coi ID khó đoán là authorization

Kể cả public ID dùng chuỗi ngẫu nhiên/opaque, client biết ID của người khác cũng **không được** đọc hoặc cập nhật trái quyền. Một endpoint đúng phải kiểm tra quyền của principal với resource/tenant trong mỗi request.

## 9. Chuẩn hóa tên và giá trị trạng thái ở biên

Nội bộ ERP có thể lưu:

```text
0  = NEW
15 = ALLOCATED
20 = WAIT_PAY
30 = PAID_CONFIRMED
40 = PICKING
90 = CANCELLED
```

Hệ CRM lại dùng `OPEN`, `IN_PROGRESS`, `CLOSED`. Không nên gửi nguyên cả hai bảng mã và yêu cầu consumer tự hợp nhất.

Một contract công khai có thể định nghĩa:

| API status | Nghĩa công khai | Các trạng thái nguồn có thể map |
|---|---|---|
| `reserved` | Đơn đã được chấp nhận và giữ tài nguyên theo policy | ERP 15 |
| `payment_pending` | Kết quả thanh toán chưa hoàn tất | ERP 20 |
| `paid` | Đơn được xác nhận thanh toán theo nguồn có thẩm quyền | ERP 30 |
| `shipping` | Đơn đã vào workflow fulfillment | ERP 40 |
| `cancelled` | Đơn được hủy theo chính sách | ERP 90 |

**Bảng này chỉ mang tính minh họa.** Trong hệ thống thật, một trạng thái ERP không nhất thiết map trực tiếp thành API status nếu nguồn thanh toán chưa xác minh. Mapping phải dựa trên invariants, không chỉ so một chuỗi.

### 9.1. Có trạng thái mới trong storage thì sao?

Nếu ERP thêm `ON_HOLD_RISK`:

- **Không** mặc định map thành `paid` để client “đỡ bị lỗi”.
- Cân nhắc ánh xạ thành một trạng thái công khai đã có **nếu đúng ngữ nghĩa**.
- Nếu không có trạng thái tương đương, cần nâng hợp đồng có kiểm soát hoặc dùng trạng thái tổng quát đã được công bố từ đầu.
- Quan sát lỗi mapping và chuyển workflow sang trạng thái an toàn; không âm thầm bỏ trạng thái.
- Với dữ liệu tài chính/quyền, unknown phải **fail-safe**, không tự xác nhận thành công.

Một lớp mapping tách biệt giúp phát hiện sự khác biệt của source model sớm, thay vì để SDK client gặp giá trị nội bộ không được giải thích.

### 9.2. Phân biệt public enum với internal enum

Dù tên giá trị giống nhau ở một giai đoạn, nên tránh import một enum internal vào package chứa public API schema và ngược lại. Nếu hai enum dùng cùng file và được generator tự động expose, việc thêm case nội bộ có thể tạo breaking change không chủ đích.

## 10. Đơn vị tiền, thời gian và dữ liệu có ngữ nghĩa dài hạn

### 10.1. Tiền tệ

Một DB cũ có thể lưu `amount_decimal` dưới kiểu `DECIMAL(18,2)`, một billing engine mới lưu minor units và currency. Public API nên chọn một biểu diễn nhất quán, ví dụ:

```json
{
  "amountMinor": 1290000,
  "currency": "VND"
}
```

Mô tả rõ:

- `amountMinor` tính theo **minor unit của mã tiền tệ**, không luôn bằng “cents”.
- Với VND, đơn vị nhỏ nhất theo quy ước tiền tệ không giống một đồng tiền có hai chữ số thập phân.
- Có chấp nhận số âm cho hoàn tiền/số dư không? Không dùng cùng schema với amount phải không âm nếu nghiệp vụ cho phép âm.
- Giá trị có vượt phạm vi biểu diễn chính xác của JavaScript `number` không? Nếu cần, cân nhắc string decimal hoặc cơ chế riêng **từ đầu**, không tự đổi type về sau.
- Rounding, thuế/phí và chính sách chốt giá phải được mô tả bằng rule rõ ràng.

Nếu hệ nội bộ đổi `DECIMAL` sang integer minor, mapper vẫn có thể giữ API `amountMinor`, miễn phép chuyển có quy tắc rounding và kiểm thử không mất dữ liệu.

### 10.2. Thời gian

Không expose một cột `created_at` theo local server timezone mà không có offset:

```json
{"createdAt":"2026-11-27 09:45:00"}
```

Ưu tiên một instant có offset rõ:

```json
{"createdAt":"2026-11-27T02:45:00Z"}
```

Nếu nghiệp vụ cần “ngày kinh doanh” theo timezone địa phương, đó là **một giá trị khác** với instant; ví dụ có thể dùng `businessDate` và mô tả timezone/cutoff. Không thay instant bằng local date một cách âm thầm.

### 10.3. Null, missing và giá trị suy ra

- Field **vắng mặt**: chưa được cung cấp hoặc không xuất hiện trong representation.
- Field **null**: có ý nghĩa riêng nếu contract cho phép, ví dụ “chưa biết”.
- Field **zero/empty string**: giá trị thực, không được tùy ý đồng nhất với null.
- Field **suy ra**: do server tính, ví dụ `total` hoặc `availableActions`, không nhất thiết có cột DB.

Khi chuyển storage, mapper phải giữ đúng sự phân biệt này. Nếu trước đây `estimatedDeliveryAt` có thể null, mà schema mới bỏ luôn field, client dùng generated SDK có thể phản ứng khác.

## 11. Mô hình trao đổi nên chứa hành vi quan sát được, không lộ implementation detail

Một response tốt trả về:

- Tài nguyên **là gì**, có trạng thái nào, được phép làm gì.
- Giá trị đã được server xác nhận và nguồn ngữ nghĩa.
- Các liên kết hoặc ID công khai cần cho workflow.
- Metadata có giá trị hợp đồng: `ETag`, `createdAt`, `expiresAt` khi phù hợp.

Một response không nên tự động tiết lộ:

- Tên bảng, schema, shard, partition hoặc internal sequence.
- ORM lazy-loading proxy và internal FK chain.
- Database credentials, access tokens hoặc secret metadata.
- Fraud score/feature flags nội bộ không được phép công bố.
- Raw exception, stack trace, SQL query text.
- Internal event payload chỉ phục vụ replication.
- Dữ liệu user/tenant khác vì join sai.

**Hợp đồng công khai được thiết kế cho consumer**, không phải một endpoint “dump trạng thái mọi cột”.

## 12. Ánh xạ inbound: DTO thành command, không gán thẳng vào ORM

Request từ client là **dữ liệu không tin cậy**. Một luồng ghi lành mạnh:

```mermaid
flowchart TD
  A["HTTP request JSON"] --> B["Parse + giới hạn kích thước"]
  B --> C["Schema validation"]
  C --> D["Authentication + tenant/object authorization"]
  D --> E["Allowlist field mapping -> command"]
  E --> F["Domain rules + concurrency control"]
  F --> G["Transaction / persistence / outbox"]
  G --> H["Build response DTO"]
  H --> I["HTTP status + headers + JSON"]
```

Thứ tự cụ thể các bước (đặc biệt auth và parsing) có thể điều chỉnh để bảo vệ hệ thống và tránh rò rỉ thông tin; **bất biến** là không cho request vượt qua kiểm tra cần thiết và không gán mọi trường JSON trực tiếp vào entity.

### 12.1. Anti-pattern: mass assignment

```javascript
// Không nên làm: copy tùy ý mọi field từ client vào entity.
Object.assign(orderEntity, requestBody);
await repository.save(orderEntity);
```

Nếu request có `{"status":"paid","tenantId":"tenant-other"}`, code có thể vô tình cho phép caller sửa trạng thái thanh toán hoặc chiếm resource khác.

### 12.2. Mapping allowlist có validation

```typescript
type CreateOrderRequest = {
  clientOrderRef: string;
  items: Array<{ sku: string; quantity: number }>;
  fulfillmentMethod: "pickup" | "delivery";
  shippingAddressId?: string;
};

type CreateOrderCommand = {
  tenantId: string;
  actorId: string;
  clientOrderRef: string;
  items: Array<{ sku: string; quantity: number }>;
  fulfillmentMethod: "pickup" | "delivery";
  shippingAddressId?: string;
};

function toCommand(
  dto: CreateOrderRequest,
  principal: { tenantId: string; actorId: string }
): CreateOrderCommand {
  // Giả định dto đã qua parser/schema validation.
  return {
    tenantId: principal.tenantId,  // Không lấy từ request body.
    actorId: principal.actorId,    // Không lấy từ request body.
    clientOrderRef: dto.clientOrderRef,
    items: dto.items.map(x => ({
      sku: x.sku,
      quantity: x.quantity
    })),
    fulfillmentMethod: dto.fulfillmentMethod,
    shippingAddressId: dto.shippingAddressId
  };
}
```

Đoạn code là **mã minh họa**, không phải production validator. Schema validation chưa đủ bảo đảm `shippingAddressId` thuộc caller, SKU còn bán, quantity total hợp lệ hay một client chưa từng tạo order với `clientOrderRef` đó. Các rule nghiệp vụ và transaction cần xử lý riêng.

### 12.3. PUT/PATCH cần hợp đồng khác create

- `PUT` theo ngữ nghĩa thay thế trạng thái mục tiêu được công bố; không mặc nhiên cho phép client ghi mọi field trong response.
- `PATCH` cần media type, semantics của absent/null và tập path/field được phép.
- Với `application/merge-patch+json`, null thường có ngữ nghĩa xóa thuộc tính; DTO không được serialize mọi optional field chưa nhập thành null nếu có thể xóa dữ liệu.
- Field chỉ đọc và field suy ra phải được ngăn sửa bất kể request đúng JSON schema tổng quát.
- Khi cần chống lost update, dùng version/`ETag` và `If-Match` theo hợp đồng.

## 13. Ánh xạ outbound: domain/read model thành response có kiểm soát

Một outbound mapper có thể tạo response một cách tường minh:

```typescript
type DomainOrderView = {
  publicId: string;
  internalState: "ALLOCATED" | "WAIT_PAY" | "PAID_CONFIRMED";
  totalMinor: bigint;
  currency: string;
  createdAt: Date;
};

type OrderResponse = {
  orderId: string;
  status: "reserved" | "payment_pending" | "paid";
  total: { amountMinor: number; currency: string };
  createdAt: string;
};

function mapOrderResponse(view: DomainOrderView): OrderResponse {
  const statusMap = {
    ALLOCATED: "reserved",
    WAIT_PAY: "payment_pending",
    PAID_CONFIRMED: "paid"
  } as const;

  const mappedStatus = statusMap[view.internalState];

  if (!mappedStatus) {
    throw new Error("Unmapped internal order state");
  }

  const amountMinor = Number(view.totalMinor);
  if (!Number.isSafeInteger(amountMinor) || amountMinor < 0) {
    throw new Error("Amount cannot be represented safely");
  }

  return {
    orderId: view.publicId,
    status: mappedStatus,
    total: {
      amountMinor,
      currency: view.currency
    },
    createdAt: view.createdAt.toISOString()
  };
}
```

**Chú ý giới hạn số nguyên:** OpenAPI phía trên dùng `amountMinor` là `integer/int64`, còn JavaScript `number` chỉ biểu diễn an toàn tất cả các số nguyên trong khoảng `-(2^53 - 1)` tới `2^53 - 1`. Mapper này kiểm tra phạm vi trước khi chuyển từ `bigint` sang `number`; không được âm thầm làm tròn dữ liệu tài chính. Một API production cần chọn hợp đồng phù hợp toàn bộ miền giá trị hợp lệ và các SDK hỗ trợ:

- Giữ JSON integer nếu client/serializer xử lý chính xác toàn bộ miền giá trị đã công bố, hoặc business contract giới hạn an toàn trong phạm vi JavaScript.
- Nếu cần decimal string để giữ precision xuyên ngôn ngữ, định nghĩa `type: string` cùng pattern/giới hạn ngay từ đầu, hoặc đưa vào field/API version mới có migration.

Không tự đổi `integer` sang `string` chỉ vì storage chuyển kiểu: **đó là breaking wire change**. Trong ví dụ, nếu gặp giá trị vượt phạm vi biểu diễn an toàn, ứng dụng phải xử lý theo error/failure policy thay vì gửi `200` với amount sai.

### 13.1. Tránh rò rỉ internal exception từ mapper

Nếu gặp internal state lạ, nên ghi metric/log có correlation ID và xử lý lỗi an toàn. Không serialize enum lạ một cách mù quáng hay trả stack trace công khai. Nếu lỗi mapping làm không thể tạo representation đúng, phải coi đó là một sự cố cần điều tra; tránh phản hồi `200` với dữ liệu sai.

## 14. Từ một schema lưu trữ sang nhiều representation

Một API có thể tách theo nhiệm vụ:

```json
{
  "orderId": "ord_7H2K9",
  "status": "paid",
  "total": {"amountMinor": 1290000, "currency": "VND"}
}
```

Đó là `OrderSummary`. Với GET chi tiết:

```json
{
  "orderId": "ord_7H2K9",
  "status": "paid",
  "total": {"amountMinor": 1290000, "currency": "VND"},
  "items": [
    {"sku": "SKU-001", "quantity": 2, "lineTotalMinor": 1290000}
  ],
  "createdAt": "2026-11-27T02:45:00Z"
}
```

Không cần serialize toàn bộ entity graph chỉ để trả list summary. Có thể dùng **read projection tối ưu cho endpoint** ngay từ DB hoặc read model, miễn giữ schema và quyền truy cập.

### 14.1. Có nên cho client chọn fields?

Các endpoint có thể hỗ trợ sparse fieldsets như `fields=orderId,status` hoặc include liên kết. Nhưng khi đó:

- Cache key, ETag và validation phải xét projection.
- Quyền field-level vẫn được thực thi.
- Field mandatory/optional trong schema phải được mô tả phù hợp.
- Giới hạn include-depth và số join để tránh lạm dụng tài nguyên.
- Không biến API thành cơ chế query tùy ý vượt quyền.

Nếu nhu cầu đơn giản, nhiều response DTO có mục đích rõ đôi khi dễ vận hành hơn một hệ query tùy biến lớn.

## 15. Từ nhiều hệ thống nguồn sang một hợp đồng trao đổi

Khi dữ liệu nằm ở Orders, Billing, Inventory và Shipping, một API gateway hoặc Backend-for-Frontend có thể cần tổng hợp.

```mermaid
flowchart LR
  C["Client"] --> A["Order Composition API"]
  A --> O["Orders service"]
  A --> B["Billing service"]
  A --> S["Shipping service"]
  O --> M["Response projection"]
  B --> M
  S --> M
  M --> C
```

Có hai câu hỏi độc lập:

1. **Schema contract:** Client nhận những field gì với ngữ nghĩa nào?
2. **Consistency contract:** Những field đó có thuộc cùng một thời điểm/snapshot nghiệp vụ không?

Một response tổng hợp có thể trông hợp lệ nhưng ghép:

```json
{
  "orderId": "ord_7H2K9",
  "status": "paid",
  "payment": {"status": "pending"},
  "shipment": {"status": "not_started"}
}
```

Đó có thể là **trạng thái eventual consistency hợp lệ** nếu đơn vừa được thanh toán và projection chưa bắt kịp, hoặc là lỗi mapping nghiêm trọng nếu `status: paid` được cam kết chỉ xuất hiện sau khi payment ledger xác nhận.

### 15.1. Bảng nguồn sự thật cho từng field

| Trường public | Nguồn sự thật | Freshness/consistency | Hành vi khi nguồn lỗi |
|---|---|---|---|
| `orderId` | Orders service | Ổn định | Không tạo ID giả |
| `status` | Order workflow + quy tắc thanh toán | Theo state machine đã chốt | Dùng trạng thái có căn cứ hoặc lỗi |
| `total` | Pricing/ledger snapshot | Gắn với quote/order revision | Không tự tính lại từ item current price |
| `payment.status` | Billing ledger | Có thể cập nhật bất đồng bộ | `pending/unknown` nếu hợp đồng cho phép |
| `shipment.status` | Shipping service | Eventual consistency có giới hạn | Partial response hoặc error theo contract |
| `createdAt` | Orders service | Không thay đổi | Không thay bằng thời gian request |

**Nguồn sự thật phải rõ.** Nếu hai dịch vụ đồng thời “sở hữu” trường `total` nhưng tính khác nhau, mapper chỉ che được khác biệt bề mặt, không giải quyết được mâu thuẫn nghiệp vụ.

### 15.2. Khi dependency không khả dụng

Lựa chọn phải theo business contract:

- Trả lỗi 503 nếu thiếu trường bắt buộc và không thể bảo đảm correctness.
- Trả một representation một phần **chỉ nếu schema đã định nghĩa rõ** trạng thái unavailable/unknown và quyền.
- Dùng cached snapshot nếu chính sách freshness và privacy cho phép; nêu thời điểm cập nhật khi cần.
- Tách endpoint riêng cho dữ liệu ít liên quan hoặc thay đổi tốc độ khác nhau.
- Dùng materialized read model nếu tổng hợp synchronous fan-out có độ trễ không chấp nhận được.

Không tự trả `200` với `payment.status: "paid"` chỉ để che downtime Billing Service khi thực tế không có bằng chứng thanh toán.

## 16. Anti-Corruption Layer tại biên hệ thống

**Anti-Corruption Layer (ACL)** là lớp chuyển đổi giúp miền nghiệp vụ của hệ thống này không bị những khái niệm hoặc model nội bộ của hệ thống khác chi phối.

Ví dụ công ty dùng ERP cũ:

```json
{
  "DOC_NO": "ERP-2026-9981",
  "CUST_KUNNR": "0000001250",
  "DOC_ST": "L2",
  "AMT_LOC": "1290000",
  "CURRENCY_LOCAL": "VND"
}
```

API bên ngoài không nhất thiết phải trả nguyên field/enum ERP. Một adapter có thể:

1. Nhận/gửi định dạng ERP theo interface được phép.
2. Validate và chuyển đổi mã khách hàng, trạng thái, money.
3. Map sang domain concepts và public resource ID.
4. Xử lý lỗi ERP theo error contract chung.
5. Giữ ổn định API khi ERP được thay thế.

### 16.1. ACL không phải “cứ thêm một lớp proxy”

Một proxy chỉ đổi `DOC_ST` thành `status` nhưng vẫn yêu cầu client biết ý nghĩa `L2` chưa tạo ranh giới ngữ nghĩa thực sự.

ACL tốt cần có:

- Bảng ánh xạ với **ý nghĩa nghiệp vụ**, không chỉ tên trường.
- Kiểm tra được các invariant quan trọng.
- Quy tắc xử lý giá trị/kiểu không biết.
- Error translation phù hợp, không lộ raw internal error.
- Test theo những phiên bản upstream đang được hỗ trợ.
- Quan sát mapping failures và nguồn dữ liệu lỗi.
- Owner rõ khi adapter cần cập nhật vì hệ thống nguồn đổi.

Không bắt buộc ACL cho mọi lời gọi nội bộ. Nó đặc biệt có giá trị khi **miền khác nhau, hệ thống legacy hoặc các phía có chu kỳ tiến hóa độc lập**.

## 17. Thiết kế mapping có nguyên tắc thay vì “copy field”

Một mapping có thể là:

- **1 → 1:** `public_id` → `orderId`.
- **N → 1:** nhiều internal states → một status công khai phù hợp ngữ nghĩa.
- **1 → N:** một amount object → amount + currency trong mô hình lưu trữ.
- **Computed:** total = snapshot có quy tắc tính, không nhất thiết là một cột.
- **Enrichment:** bổ sung metadata shipping/billing từ hệ khác.
- **Redaction:** bỏ PII hoặc field chỉ dành cho quyền khác.
- **Normalization:** đổi timestamp có timezone, mã quốc gia, đơn vị số.
- **Lookup:** map public ID ↔ internal ID qua bảng tham chiếu.

### 17.1. Một mapping specification có thể review

| API field | Source | Transform | Điều kiện và lỗi |
|---|---|---|---|
| `orderId` | `orders.public_id` | Copy opaque ID | Không được null |
| `status` | Workflow state + payment proof | Mapping theo bảng state | Unknown → an toàn, ghi sự cố |
| `total.amountMinor` | Order pricing snapshot | Copy/convert chính xác | Không dùng current catalog price |
| `total.currency` | Order currency snapshot | Normalize ISO code | Currency sai → lỗi dữ liệu nguồn |
| `createdAt` | Created instant | Serialize RFC 3339 | Không dùng local clock không rõ TZ |
| `customerEmail` | PII profile | Chỉ khi caller có quyền field | Không có quyền → không serialize |
| `availableActions` | Domain policy | Derive từ trạng thái + quyền | Không coi là authorization cuối |

Bảng mapping giúp review giữa API design, domain, data, security và đối tác. Nó cũng là nguồn viết unit tests có chủ đích.

### 17.2. Mapping không được xóa dấu vết của dữ liệu không hợp lệ

Nếu nội bộ có trạng thái `UNKNOWN_17` không được công bố, âm thầm gán `cancelled` có thể làm sai nghiệp vụ. Một lựa chọn an toàn là chặn projection, báo metric mapping failure và trả lỗi đúng contract; nếu API có public state `unknown` được thiết kế từ trước, có thể dùng nó theo invariant cho phép.

## 18. Tối ưu hiệu năng mà không leak schema DB

Khi có thêm lớp mapping, người triển khai thường lo “thêm DTO làm API chậm”. Trong nhiều hệ thống, **chi phí cấp phát/map vài field nhỏ hơn nhiều so với mạng, DB và upstream**, nhưng đây là nhận định cần đo, không phải định luật.

Rủi ro hiệu năng thường đến từ cách truy vấn:

- N+1 queries do ORM lazy-loading.
- Select all columns dù response chỉ cần 5 field.
- Join quá nhiều bảng cho một list endpoint.
- Fan-out synchronous tới nhiều service không có deadline.
- Mỗi item trong trang tự gọi Billing/Shipping.
- Serialize entity graph có vòng tham chiếu, dữ liệu lớn.
- Mapping tính toán đắt lặp lại nhiều lần.
- Cache key không xét variant/tenant khiến miss hoặc rò rỉ.

### 18.1. Từ entity graph sang projection query

Thay vì:

```text
GET 100 orders
  SELECT * FROM orders LIMIT 100
  foreach order:
    SELECT * FROM order_items WHERE order_id = ...
    SELECT * FROM payments WHERE order_id = ...
    SELECT * FROM customers WHERE customer_id = ...
→ Hàng trăm truy vấn
```

Một endpoint summary có thể chọn dữ liệu tối thiểu:

```sql
SELECT
  o.public_id,
  o.state_cd,
  o.total_minor,
  o.currency_cd,
  o.created_utc
FROM orders o
WHERE o.tenant_id = :trusted_tenant_id
ORDER BY o.created_utc DESC, o.id DESC
LIMIT :page_size;
```

Query trả dữ liệu đủ cho mapping. Điều kiện `trusted_tenant_id` phải lấy từ authentication/authorization context đáng tin, không chỉ từ query string do client tự khai.

Nếu cần dữ liệu nhiều bảng, cân nhắc batch retrieval, join có kiểm soát, precomputed read models hoặc async composition. **Đừng bỏ qua kiểm tra quyền khi chuyển từ ORM entity sang query projection nhanh hơn.**

### 18.2. Các chỉ số cần theo dõi

| Chỉ số | Gợi ý |
|---|---|
| API p95/p99 latency | Tác động tới client |
| DB queries/request | Phát hiện N+1 |
| Rows read/rows returned | Overfetch |
| Response bytes | DTO nhỏ hay quá nhiều field |
| Mapping CPU/allocations | Chi phí chuyển đổi |
| Dependency fan-out count | Số upstream calls |
| Cache hit/miss | Giá trị của read model/cache |
| Timeout/partial response ratio | Độ tin cậy tổng hợp nhiều nguồn |
| Mapping failures | Sai khác giữa source và contract |

Không tối ưu bằng cách cho client trực tiếp truy cập database chỉ vì tránh vài microsecond mapping; cần so toàn bộ chi phí, tính ổn định và quyền truy cập.

## 19. Tách read model khỏi write model khi nhu cầu khác nhau

Một ứng dụng có thể dùng:

- Write model phục vụ transaction và invariants.
- Read projection phục vụ query, search, list hoặc dashboard.
- Public DTO là representation được lựa chọn cho consumer.

```mermaid
flowchart LR
  C["Client"] --> API["Orders API"]
  API --> CMD["Command / write service"]
  CMD --> DB[("Transactional DB")]
  DB --> O["Outbox / change events"]
  O --> PROJ["Projection updater"]
  PROJ --> READ[("Read model")]
  READ --> API
```

Ở kiến trúc dạng CQRS/read model, **độ mới dữ liệu** có thể khác DB giao dịch. Public contract cần nói rõ nếu GET trả snapshot eventual consistent, nhất là khi client vừa POST rồi lập tức GET.

### 19.1. Read-your-writes không tự có

Nếu POST thành công commit DB chính nhưng projection updater chưa chạy:

```text
T0 POST /orders → 201 Created, orderId=ord_7H2K9
T1 GET /orders/ord_7H2K9 → read projection chưa cập nhật
T2 Projection nhận event
T3 GET /orders/ord_7H2K9 → 200 có order
```

Nếu hợp đồng hứa read-after-write ngay, cách triển khai trên cần giải pháp như đọc từ nguồn có thẩm quyền, đợi projection theo bounded timeout hoặc dùng consistency token/cơ chế khác. Nếu chấp nhận eventual consistency, tài liệu phải mô tả trạng thái tạm thời, retry/backoff và thời gian/đảm bảo khi phù hợp.

**Mô hình trao đổi độc lập không thay thế consistency contract.** API có thể che storage layout nhưng không nên che sai đặc tính đồng bộ của dữ liệu.

## 20. Mapping và tính nhất quán khi nhiều field từ nhiều nguồn

Giả sử một `OrderResponse` có:

- `status` lấy từ Orders Service revision 18.
- `total` lấy từ Billing revision 16.
- `shipment` lấy từ Fulfillment revision 19.

Nếu client cần hiển thị thông tin tham khảo, eventual consistency có thể chấp nhận. Nhưng nếu phải phê duyệt giao hàng dựa trên **“paid” và “address verified” tại cùng một điểm nhất quán**, read tổng hợp tự ghép ba revision rời rạc có thể nguy hiểm.

Cần định nghĩa:

1. Một field nào cần snapshot cùng transaction?
2. Dịch vụ nào quyết định điều kiện nghiệp vụ cuối?
3. Có operation-level version hoặc event sequence không?
4. Dữ liệu chậm bao lâu được chấp nhận?
5. Nếu source chưa đồng bộ, API trả `pending/unknown` hay error?
6. Có cần tách endpoint command và query để không dùng read projection làm quyết định ghi?

Không để lớp HTTP composition tự “chốt thanh toán” chỉ vì hai response tình cờ có giá trị tương thích.

## 21. API error contract cũng phải độc lập với lỗi storage

Một database có thể trả:

```text
duplicate key value violates unique constraint orders_public_id_key
```

Hoặc ERP trả `E_DUP_REF`. Không nên chuyển nguyên thông báo đó ra public HTTP API.

Một response theo RFC 9457 minh họa:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-reference-conflict",
  "title": "Mã tham chiếu đơn hàng đã được sử dụng",
  "status": 409,
  "code": "ORDER_REFERENCE_CONFLICT",
  "detail": "Hãy dùng một tham chiếu khác hoặc tra cứu đơn đã tạo."
}
```

Public error code là hợp đồng ổn định nếu được client sử dụng; **không cần trùng tên constraint**. Một lỗi storage cùng loại ở hai DB khác nhau có thể được map về cùng mã public theo ý nghĩa.

### 21.1. Không map mọi lỗi DB thành 409

| Lỗi nguồn | Ý nghĩa public hợp lý | Lưu ý |
|---|---|---|
| Unique business reference conflict | `409 Conflict` nếu xung đột trạng thái hiện tại | Có thể cần tra cứu ý định cũ |
| Timeout DB trước khi kết quả rõ | `503/504/500` tùy tầng và contract | Không khẳng định rollback nếu chưa biết |
| Unknown internal state | 5xx hoặc trạng thái unknown được định nghĩa | Không tự biến thành 200 |
| Record không tồn tại/không được thấy | `404` theo visibility | Cẩn thận tenant enumeration |
| Stale conditional update | `412 Precondition Failed` khi `If-Match` không thỏa | Không ghi đè |
| Validation/syntax | `400/422` tùy contract | Không chuyển nguyên SQL error |
| Business stock conflict | `409` kèm mã miền | Không lộ cấu trúc inventory ledger |

Một lỗi có thông điệp giống duplicate key vẫn cần xác định **constraint nào** bị vi phạm và quyền/ý nghĩa nghiệp vụ; không tự trả `ORDER_REFERENCE_CONFLICT` cho mọi unique constraint.

### 21.2. Timeout sau commit và idempotency

Nếu POST đã ghi thành công nhưng response bị mất, retry phải theo idempotency contract. Database migration không được làm mất cơ chế dedup hoặc thay đổi fingerprint theo cách khiến **cùng ý định** bị nhận làm ý định khác.

Đây là ví dụ một chi tiết storage cần được giấu khỏi client nhưng **bảo đảm idempotency xuyên migration** vẫn phải được giữ.

## 22. Không expose bảng DB như API đa năng

Một kiểu API thường thấy:

```text
GET /database/orders?select=*&join=customers&where=...
PATCH /database/orders/184752
```

Nếu cung cấp trực tiếp khả năng query/ghi theo schema lưu trữ, client trở nên phụ thuộc vào cột, table, FK, schema normalization và các giới hạn runtime. Đồng thời nguy cơ truy vấn đắt, injection và thiếu kiểm soát field/quyền tăng.

Một API tích hợp nên mô tả **tài nguyên và thao tác theo nghiệp vụ**, ví dụ:

```text
GET  /v1/orders
GET  /v1/orders/{orderId}
POST /v1/orders
POST /v1/orders/{orderId}/cancellation-requests
```

Có thể hỗ trợ filter/sort/pagination theo allowlist và giới hạn tài nguyên. Không cần mở toàn bộ ngôn ngữ SQL hay expose mọi entity relationship.

**Ranh giới API không nhằm cấm query mạnh**, mà nhằm giữ quyền quyết định về contract, tính bảo mật và hiệu năng ở đúng phía sở hữu dịch vụ.

## 23. Dữ liệu trao đổi cho event/webhook cũng cần độc lập

Một hệ thống có thể phát event khi đơn được thanh toán:

```json
{
  "eventId": "evt_810",
  "eventType": "order.paid",
  "occurredAt": "2026-11-27T02:47:00Z",
  "resourceId": "ord_7H2K9",
  "orderVersion": 18,
  "data": {
    "orderId": "ord_7H2K9",
    "status": "paid"
  }
}
```

Event này **không nên** là dump hàng CDC nội bộ:

```json
{
  "table": "orders",
  "pk": 184752,
  "op": "UPDATE",
  "before": {"state_cd": "P2"},
  "after": {"state_cd": "P3"}
}
```

CDC có vai trò hợp lệ trong đồng bộ dữ liệu nội bộ, analytics hoặc materialization, nhưng **database change event không tự đồng nghĩa business event**. Một thay đổi cột có thể không mang ý nghĩa nghiệp vụ, và một business event có thể phát sinh từ nhiều bảng.

Với webhook/event dành cho đối tác:

- Dùng event type và schema có version/compatibility policy.
- Dùng **public resource ID** và identifiers ổn định.
- Công bố ordering, duplicate delivery, retry và idempotency expectations.
- Chỉ chứa field cần thiết; không phát raw DB row/PII.
- Phân biệt event xảy ra và current state khi event đến muộn.
- Nếu payload theo snapshot, xác định version/nguồn của snapshot.
- Cung cấp cách GET tài nguyên hiện tại hoặc reconciliation khi cần.

Tách event exchange model khỏi CDC schema làm giảm rủi ro một migration DB phá hàng trăm consumer.

## 24. ETag, caching và version của representation

Nếu API dùng `ETag`, validator phải phản ánh **selected representation**, không chỉ version của một bảng.

Ví dụ `GET /v1/orders/ord_7H2K9` trả cả status Orders và amount từ Billing. Nếu ETag chỉ lấy `orders.row_version`, Billing có thể đổi amount mà ETag vẫn giữ nguyên, khiến server trả `304 Not Modified` sai.

Một cách thiết kế:

- Tạo representation snapshot/version có bảo đảm cho các nguồn liên quan.
- Dùng content hash của bytes serialized response khi chi phí chấp nhận được.
- Dùng aggregate revision được cập nhật khi bất kỳ field public nào đổi.
- Với dữ liệu eventual consistent, gắn validator với snapshot đang phục vụ và mô tả freshness.
- Xem xét `Vary`, tenant, quyền field và cache policy trước khi chia sẻ.

**Không lấy DB row version làm public ETag một cách máy móc**. Nó có thể đúng với một record đơn giản nếu mọi thay đổi ảnh hưởng representation đều đổi version; nhưng không luôn đúng khi projection phụ thuộc nhiều nguồn.

### 24.1. Cache theo identity và quyền

Nếu response public bị ảnh hưởng bởi quyền/tenant, caching cần:

- Auth và object-level authorization trước khi trả response/304.
- Không chia sẻ body giữa các identity trái phép.
- Cache key có scope đáng tin nếu ứng dụng tự cache.
- `Cache-Control: private/no-store` khi phù hợp chính sách.
- ETag không chứa bí mật và không tái sử dụng trái representation scope.
- Invalidation khi quyền hoặc field projection đổi.

Tách storage schema không giúp gì nếu một shared cache trả nhầm data của tenant khác.

## 25. Thay database mà giữ API contract: expand → migrate → contract

Giả sử hệ thống phải chuyển từ bảng `orders` sang `order_headers + order_amount_snapshots`.

### 25.1. Expand: chuẩn bị schema và compatibility layer

1. Thêm bảng/field mới, giữ đường đọc/ghi cũ hoạt động.
2. Viết mapper/projection có thể lấy dữ liệu từ schema mới.
3. Xác định source of truth ở từng giai đoạn.
4. Chọn CDC/outbox, backfill hoặc dual write **có kiểm soát**.
5. Thêm metrics kiểm tra đối soát theo public ID và business values.
6. Chạy test với API contract đang phục vụ client cũ.

Đừng bật dual write đơn giản mà không có phương án khi một nhánh ghi thành công và nhánh kia thất bại. Outbox/eventual projection và reconciliation thường dễ vận hành hơn nếu bảo đảm transaction xuyên DB không có.

### 25.2. Migrate: di chuyển dữ liệu và chuyển đọc có quan sát

- Backfill dữ liệu lịch sử theo batch và kiểm tra số lượng/checksum/semantics.
- Shadow-read cả đường cũ và mới, so **public projection** thay vì so raw rows.
- Dùng canary theo cohort/region khi chuyển source đọc.
- Giữ public ID, status, tiền, timezone và field-level rights nhất quán.
- Kiểm tra performance/latency, timeouts, error codes, cache validators.
- Kiểm thử với SDK/client đang hỗ trợ; không đòi họ nâng chỉ vì storage đổi.
- Đối soát những operation đang in-flight hoặc trạng thái bất đồng bộ.

### 25.3. Contract: ngừng schema cũ sau khi đủ bằng chứng

- Chỉ gỡ đường cũ khi dữ liệu và read projections đã được đối soát.
- Có điều kiện dừng/cancel migration nếu mapping failure tăng.
- Giữ rollback plan cho code và **dữ liệu đã phát sinh ở schema mới**.
- Kiểm tra các batch, offline clients và tác vụ chạy hiếm.
- Xóa field/bảng nội bộ không còn dùng mà không đổi hợp đồng public.

Một schema migration tốt thường **không yêu cầu đổi major API version** nếu contract thực sự giữ nguyên. Nếu phải đổi ý nghĩa field hoặc hành vi, đó là quyết định tiến hóa API riêng, cần thông báo và lộ trình tương thích.

```mermaid
flowchart LR
  A["Expand: schema mới + mapping"] --> B["Backfill + compare projections"]
  B --> C["Canary reads từ nguồn mới"]
  C --> D{"Public contract và SLO đạt?"}
  D -->|Chưa| E["Dừng/chuyển lại nguồn cũ, điều tra"]
  E --> B
  D -->|Đạt| F["Chuyển nguồn đọc/ghi có kiểm soát"]
  F --> G["Contract: gỡ storage cũ theo kế hoạch"]
```

## 26. Tương thích ngược của exchange model cũng cần chủ động

Một DTO không bị ảnh hưởng bởi schema storage **có thể vẫn cần tiến hóa** để đáp ứng use case mới. Cần phân biệt:

| Thay đổi API DTO | Tác động phổ biến | Cách giảm rủi ro |
|---|---|---|
| Thêm optional response field | Có thể fail ở strict parser | Contract test với SDK cũ |
| Thêm enum status mới | Client có exhaustiveness assumption | Fallback/unknown handling hoặc version mới |
| Xóa/đổi tên field | Client cũ cần field sẽ hỏng | Alias/deprecation/major version |
| Đổi number → string | Wire/type breaking | Field mới hoặc versioning |
| Đổi field required → optional | Null/missing assumptions thay đổi | Test deserialization và semantics |
| Đổi đơn vị tiền | Semantic breaking dù type không đổi | Field/contract version mới |
| Đổi default sort/pagination | Client có thể thiếu/trùng item | Công bố/kiểm thử cursor semantics |
| Thay `200` bằng `202` | Kết quả nghiệp vụ chuyển sang async | Migration workflow/SDK |
| Đổi quyền field | Projection thay đổi và cache rủi ro | Auth test, policy, version notes |
| Thay storage schema nhưng giữ DTO | Lý tưởng là transparent | Contract/behavior/performance tests |

**Public API contract là một ranh giới ổn định có quản trị**, không phải một snapshot bất biến vĩnh viễn. Khi cần thay đổi, đánh giá ảnh hưởng tới client được triển khai lâu ngày và sử dụng chính sách version/deprecation phù hợp.

## 27. Kiểm thử tách contract và storage

Cần kiểm thử ít nhất ba lớp.

### 27.1. Unit tests của mapper

| Tình huống | Kỳ vọng |
|---|---|
| Internal status P3 | Public `paid` theo invariant |
| Internal status không biết | Không âm thầm map thành `paid` |
| Timestamp có timezone nội bộ | Public instant UTC đúng |
| Amount lớn | Không overflow/mất precision |
| Thiếu field bắt buộc ở source | Không trả 200 thiếu field trái schema |
| Field PII và caller thiếu quyền | Không xuất hiện trong response |
| Public ID được ánh xạ qua migration | Giữ nguyên |
| DB A và DB B cùng business snapshot | Public DTO tương đương |
| Source null vs missing | Theo contract, không tự tạo false value |
| Request chứa field internal-only | Không gán vào domain/entity |

### 27.2. Contract tests qua HTTP/SDK

- Response đúng OpenAPI schema, status, header và error code.
- SDK cũ deserialize representation qua server mới.
- GET/HEAD/ETag theo đúng selected representation.
- Auth/tenant/object/field-level authorization không bị bypass.
- POST/PATCH dùng allowlist và không nhận mass assignment.
- Không đổi public ID khi chạy migration.
- Pagination/filter/sort/URL giữ behavior như contract.
- Caching không làm lộ data chéo tenant hoặc reuse stale version.
- Retry/idempotency qua schema migration không tạo side effect trùng.

### 27.3. Migration/integration tests

- Backfill đúng số bản ghi, snapshot và references.
- Shadow read A/B ra cùng public DTO cho cùng dữ liệu chuẩn.
- Các source khác nhau chậm đồng bộ được báo đúng freshness.
- Query count và p95/p99 latency trong giới hạn.
- Rollback khi schema B đã ghi dữ liệu mới không phá invariant.
- CDC/outbox event không bị lặp/mất; consumer vẫn nhận schema công khai.
- Database outage chỉ ảnh hưởng endpoint theo failure policy, không trả success giả.

**So sánh raw row A/B chưa đủ.** Hai schema có thể khác nhau hoàn toàn về cấu trúc nhưng vẫn biểu diễn cùng một đơn hàng; tiêu chí quan trọng là **public behavior và business invariants**.

## 28. Ma trận kiểm thử tổng hợp

| ID | Tình huống | Điều cần xác minh |
|---|---|---|
| `XM-001` | GET một order ở storage A | DTO đúng schema |
| `XM-002` | GET cùng order ở storage B | DTO công khai tương đương |
| `XM-003` | Đổi DB PK từ number sang UUID | Public ID giữ nguyên |
| `XM-004` | Rename cột state | Public status giữ ý nghĩa |
| `XM-005` | Internal status mới không map được | Fail-safe và metric mapping failure |
| `XM-006` | Join thêm Billing Service | Không trả amount sai revision |
| `XM-007` | Billing timeout | Theo failure policy, không giả paid |
| `XM-008` | Currency VND minor units | Đúng unit/precision |
| `XM-009` | Timestamp từ hệ có offset khác | Chuẩn hóa instant đúng |
| `XM-010` | Field null/absent | Không biến “unknown” thành zero/empty |
| `XM-011` | Request gửi `isApproved` | Không sửa field server-only |
| `XM-012` | Request gửi tenantId khác principal | Không bypass tenant scope |
| `XM-013` | Caller biết public ID tenant khác | Không xem/sửa được |
| `XM-014` | Field PII chỉ admin được xem | Không lộ với user khác |
| `XM-015` | List 100 orders | Không tạo N+1 nặng |
| `XM-016` | Pagination qua migration | Stable ordering/cursor semantics |
| `XM-017` | Source B trả dữ liệu eventual consistent | Có freshness/state policy rõ |
| `XM-018` | POST rồi GET ngay | Đúng read-after-write policy |
| `XM-019` | ETag chỉ có row version cũ | Không false 304 khi Billing đổi |
| `XM-020` | CDN cache nhiều tenant | Không cross-tenant leak |
| `XM-021` | Duplicate request sau timeout | Idempotency giữ xuyên migration |
| `XM-022` | Payment result unknown | Không tự khẳng định paid |
| `XM-023` | ERP trả error nội bộ | Public Problem Details không lộ SQL/ERP secrets |
| `XM-024` | Webhook được phát qua DB migration | Schema public event không đổi bất ngờ |
| `XM-025` | CDC event lặp | Consumer event dedup theo contract |
| `XM-026` | SDK cũ gọi server mới | Compatibility trong cửa sổ hỗ trợ |
| `XM-027` | Shadow read DTO từ A và B | Phát hiện sai khác field/semantics |
| `XM-028` | Canaries đọc source B | Metrics/alerts theo source/version |
| `XM-029` | Rollback sau ghi schema B | Dữ liệu không bị mất/đổi nghĩa |
| `XM-030` | Response thêm một field tùy chọn | Kiểm thử strict old decoder |
| `XM-031` | Aggregate gồm Orders + Shipping | Không ghép sai trạng thái terminal |
| `XM-032` | Unknown enum từ ERP | Không map tới trạng thái nguy hiểm |
| `XM-033` | Cache hit cho response private | Không trả sai identity |
| `XM-034` | Gateway/proxy rewrite response | Header/body/Content-Type đúng |
| `XM-035` | Source schema đổi tên cột lần nữa | Không buộc client sửa serializer |
| `XM-036` | P95 sau chuyển read model | Giữ SLO performance |
| `XM-037` | User bị thu hồi field permission | DTO/ETag/cache không hợp thức hóa field cũ |
| `XM-038` | Bulk import từ đối tác | Input validation và mapping errors theo item |
| `XM-039` | Backfill thiếu một record | Không trả dữ liệu giả, có reconciliation |
| `XM-040` | Một source không khả dụng giữa fan-out | Deadline/fallback theo contract, không treo toàn hệ |

Không phải mọi API đều cần chạy đủ 40 ca; chọn theo risk, use case và hạ tầng. Tuy nhiên, **auth/tenant, kiểu dữ liệu, consistency, mapping unknown và migration** là các vùng không nên bỏ qua khi tách schema giữa nhiều hệ thống.

## 29. Tình huống thực hành: thay ERP nhưng không đổi app đối tác

Một nhà bán lẻ có API:

```http
GET /v1/orders/ord_7H2K9 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

Hợp đồng đã công bố:

```json
{
  "orderId": "ord_7H2K9",
  "status": "paid",
  "total": {"amountMinor": 1290000, "currency": "VND"},
  "createdAt": "2026-11-27T02:45:00Z"
}
```

ERP cũ có một bảng orders; ERP mới dùng ba thực thể OrderHeader, PaymentLedger, CurrencyAmount. Đồng thời, hệ mới đưa trạng thái `PAYMENT_REVIEW` mà ERP cũ không có. Đối tác vận chuyển đang dùng SDK Java được cập nhật mỗi sáu tháng.

**Hãy giải quyết:**

1. Field public nào cần giữ ổn định xuyên migration?
2. Có nên gửi ngay `PAYMENT_REVIEW` cho SDK Java cũ không?
3. Nguồn sự thật nào quyết định `status: paid`?
4. Có thể cho ERP mới làm tròn `amountMinor` theo một đơn vị khác không?
5. Nếu tách PaymentLedger làm GET chậm thêm 2 giây, nên tối ưu ở đâu?
6. Khi `If-None-Match` khớp version OrderHeader nhưng PaymentLedger đổi, được trả 304 không?
7. Nếu POST đã commit trong ERP mới nhưng HTTP timeout, client phải làm gì?
8. Cần những phép thử nào trước khi tắt ERP cũ?

**Gợi ý hướng giải:**

- Giữ `orderId`, kiểu/đơn vị của `total`, ý nghĩa `status`, format `createdAt`, lỗi, auth và cache contract.
- Chỉ map `PAYMENT_REVIEW` về status public khi đúng ngữ nghĩa; nếu chưa có giá trị tương đương, cần cơ chế version/compatibility hoặc safe state đã được công bố.
- Chỉ trả `paid` khi nguồn có thẩm quyền xác nhận điều kiện nghiệp vụ tương ứng.
- Không đổi currency/precision/rounding lặng lẽ; mapper dùng conversion chính xác hoặc phiên bản public mới nếu cần.
- Tối ưu query/projection/read model, cache đúng quyền, tránh synchronous fan-out không cần thiết; đo p95/p99 và failure.
- Không trả 304 khi selected representation đã thay đổi; ETag phải phản ánh cả những dependency liên quan.
- Giữ idempotency key và tra cứu operation/resource theo contract; không tạo ý định mới vì timeout.
- Test A/B public projections, tenant/field permissions, canary, contract SDK cũ, migration backlog, rollback và đối soát data.

**Tiêu chí chấm:** Người học phải phân biệt **đổi schema lưu trữ** với **đổi hợp đồng công khai**, chỉ ra mapping/nguồn sự thật và giải thích tác động tới consumer. Một đáp án chỉ nói “dùng DTO để ẩn database” là chưa đủ nếu không giải quyết trạng thái mới, consistency, authorization và rollback.

## 30. Những anti-pattern cần tránh

**“API response cứ serialize entity ORM là nhanh nhất.”** Có thể làm lộ field, phụ thuộc DB/ORM, lazy loading và vòng tham chiếu.

**“Có DTO class là đã độc lập.”** Nếu DTO được tự sinh 1:1 từ table và tự đổi theo migration, coupling vẫn nguyên.

**“Một entity luôn có một DTO.”** Các consumer/use case khác nhau có quyền và nhu cầu biểu diễn khác nhau.

**“Tên cột và tên public field nên giống để khỏi mapping.”** Có thể giống khi hữu ích, nhưng không nên biến đó thành nghĩa vụ tương thích.

**“Mã trạng thái nội bộ có thể gửi thẳng; client tự hiểu.”** Buộc client vào nguồn ERP/workflow cụ thể.

**“Public ID cứ dùng DB auto-increment; không cần kế hoạch migration.”** Nếu thay nguồn dữ liệu/merge, có thể mất ổn định và phát sinh rủi ro enumeration.

**“ID opaque nghĩa là không cần authorization.”** Sai: object-level/tenant-level rights vẫn bắt buộc.

**“Cùng JSON shape là cùng semantic.”** Khác đơn vị tiền, timezone, state transition hoặc rounding có thể phá nghiệp vụ.

**“Nếu source dữ liệu trả unknown thì map thành paid cho đơn giản.”** Nguy hiểm, đặc biệt với thanh toán.

**“Nếu có mapper thì không cần API versioning.”** Public contract vẫn có thể thay đổi theo use case.

**“Read model trả 200 nghĩa là dữ liệu luôn mới nhất.”** Cần công bố consistency/freshness nếu projection bất đồng bộ.

**“Một ETag từ DB row là đủ cho response tổng hợp.”** Sai khi representation còn phụ thuộc dịch vụ/bảng khác.

**“Mapping gây overhead nên cho đối tác query DB trực tiếp.”** Có thể tăng coupling, rò rỉ và nguy cơ hiệu năng/bảo mật lớn hơn.

**“Schema migration xong là có thể xóa storage cũ ngay.”** Cần backfill, shadow reads, in-flight, rollback và consumers hiếm khi online.

**“Có CDC là có business event chuẩn.”** CDC row changes và business event có mục đích/semantics khác nhau.

**“Client phải update mỗi khi ERP đổi.”** Đó là dấu hiệu cần xem lại lớp chống phụ thuộc ở ranh giới API.

## 31. Checklist thiết kế exchange model độc lập

- [ ] Có phân biệt rõ persistence, domain/application và API exchange responsibilities.
- [ ] Public DTO được thiết kế từ use case/consumer, không tự copy toàn bộ DB columns.
- [ ] Mọi field public có định nghĩa nghĩa vụ hợp đồng, nguồn sự thật và owner.
- [ ] Public IDs ổn định qua split/merge/migration và không thay thế authorization.
- [ ] API status không leak internal state codes; unknown được xử lý an toàn.
- [ ] Money có currency, đơn vị, range, precision và rounding rõ.
- [ ] Timestamps có timezone/instant semantics; local business date được tách khi cần.
- [ ] Phân biệt missing/null/zero và field tính toán.
- [ ] Create/update request models tách khỏi response; có allowlist field mapping.
- [ ] Không có mass assignment, BOLA/BOPLA hay lộ PII vì serializer.
- [ ] Field-level và tenant permissions được áp trước khi dựng representation/cache.
- [ ] OpenAPI/JSON Schema phản ánh đúng JSON runtime, không phụ thuộc tên entity.
- [ ] Mapper có unit tests cho mọi business state, conversion và tình huống lỗi.
- [ ] Có kế hoạch anti-corruption mapping khi tích hợp ERP/CRM/legacy.
- [ ] Một field tổng hợp có nguồn có thẩm quyền và freshness/consistency rõ.
- [ ] Khi dependency lỗi, không trả 200 với dữ liệu nghiệp vụ đoán mò.
- [ ] Read model eventual consistency có read-after-write policy hoặc hướng dẫn client.
- [ ] Projection/query giới hạn overfetch/N+1/fan-out, có latency budget.
- [ ] API errors dùng business/HTTP contract, không trả raw DB/ERP errors.
- [ ] ETag/cache validator đúng selected representation gồm các nguồn liên quan.
- [ ] Public event/webhook schema không là dump CDC table không kiểm soát.
- [ ] Database migration có expand, backfill, shadow read, canary, reconciliation.
- [ ] Rollback được thiết kế cho **dữ liệu mới**, không chỉ source code.
- [ ] SDK/client cũ được kiểm thử trong cửa sổ hỗ trợ; không có breaking change vô tình.
- [ ] Có metric mapping failures, dependency latency, p95/p99, data mismatch và error rates.
- [ ] Tài liệu công bố rõ status, field semantics, error/retry và deprecation.
- [ ] Đã xác định khi nào không cần thêm một lớp mapping phức tạp quá mức.

**Kết luận:** Một API có thể trở thành ranh giới tích hợp lâu bền khi **dữ liệu trao đổi là một hợp đồng nghiệp vụ ổn định**, còn schema lưu trữ chỉ là lựa chọn triển khai của hệ thống sở hữu dữ liệu. Lớp mapping/anti-corruption giúp chuyển đổi ID, trạng thái, tiền, thời gian và dữ liệu từ nhiều nguồn mà không đẩy mọi thay đổi database sang client. Tuy nhiên, để thực sự giảm phụ thuộc, cần đi kèm **nguồn sự thật, phân quyền, ngữ nghĩa nhất quán, kiểm thử hợp đồng, đo lường hiệu năng và migration có kiểm soát**. Tách DTO khỏi ORM mới chỉ là bước đầu; mục tiêu cuối là cho các hệ thống tiến hóa **độc lập nhưng vẫn giao tiếp đúng điều đã cam kết**.

### Tài liệu tham khảo

- **OpenAPI Specification 3.1** — request/response models, schemas, security và versioned contracts: https://spec.openapis.org/oas/v3.1.1.html
- **JSON Schema Draft 2020-12** — type, required, null, enum, constraints và contract validation: https://json-schema.org/draft/2020-12
- **RFC 9110 — HTTP Semantics** — methods, status, representation metadata, validators và conditional requests: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs** — lỗi public tách khỏi internal exceptions: https://www.rfc-editor.org/rfc/rfc9457
- **RFC 7396 — JSON Merge Patch** — missing/null semantics khi cập nhật: https://www.rfc-editor.org/rfc/rfc7396
- **OWASP API Security Top 10 (2023)** — object/field authorization và rủi ro bảo mật API: https://owasp.org/API-Security/editions/2023/en/0x00-header/
- **Martin Fowler — Anti-Corruption Layer** — giảm sự xâm nhập của foreign domain model vào model nội bộ: https://martinfowler.com/bliki/AntiCorruptionLayer.html
- **Microsoft Azure Architecture Center — Anti-Corruption Layer pattern** — adapter bảo vệ domain model khi tích hợp hệ thống khác: https://learn.microsoft.com/en-us/azure/architecture/patterns/anti-corruption-layer
- **Martin Fowler — CQRS** — phân biệt read/write models khi nhu cầu khác nhau: https://martinfowler.com/bliki/CQRS.html
- **Pact — Consumer-driven contract testing** — xác minh những tương tác mà consumer thực sự dựa vào: https://docs.pact.io/
