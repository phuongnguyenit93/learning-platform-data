# Chạy song song phiên bản và hỗ trợ chuyển đổi dần cho phía gọi

Một doanh nghiệp có API đơn hàng được sử dụng bởi ứng dụng web, ứng dụng di động, hệ thống ERP và một số đối tác. API v1 đã hoạt động ổn định nhưng representation của tiền, quy tắc pagination và một số workflow cần thiết kế lại. Nhóm phát triển muốn phát hành v2 mà **không buộc tất cả client nâng cấp trong cùng một ngày**.

Nếu thay đổi API v1 tại chỗ, client cũ có thể đọc sai số tiền hoặc mất khả năng tạo đơn. Nếu tắt v1 ngay khi v2 ra mắt, một ứng dụng di động chưa được người dùng cập nhật vẫn gửi request vào endpoint đã biến mất. Ngược lại, nếu để v1 và v2 hoạt động vô thời hạn mà không quản lý, số nhánh code, lỗ hổng bảo mật, chi phí kiểm thử và độ phức tạp dữ liệu sẽ tăng dần.

Giải pháp là **chạy song song những hợp đồng còn cần hỗ trợ**, cho consumer **chủ động chuyển đổi có kiểm soát**, đo bằng chứng sử dụng thực tế và chỉ thu hồi phiên bản cũ theo chính sách công bố. Đây không đơn giản là tạo thêm URL `/v2`: mọi phiên bản phải được phục vụ đúng, cùng tôn trọng bất biến nghiệp vụ, ranh giới bảo mật và khả năng khôi phục khi có sự cố.

Bài thuộc chương **Tiến hóa hợp đồng, phiên bản và khả năng tương thích**, trong module `INTEGRATION_API_FUNDAMENTALS`. Phạm vi module là xây nền tảng thiết kế API như hợp đồng giữa các hệ thống, từ HTTP request-response và mô hình dữ liệu tới lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Vì vậy, bài học xem việc hỗ trợ song song là **một bài toán hợp đồng, vận hành, dữ liệu và quản trị vòng đời**, không chỉ là cấu hình gateway.

Những URI, ngày, số tiền, giới hạn tải và chính sách trong bài là **ví dụ học tập**. Chúng chỉ trở thành cam kết khi được công bố trong hợp đồng API cụ thể.

## 1. Mục tiêu học tập và từ vựng cốt lõi

Sau bài này, bạn có thể:

- Phân biệt **phát hành phiên bản mới**, **chạy song song**, **chuyển client**, **ngừng hỗ trợ** và **xóa triển khai**.
- Thiết kế v1/v2 có representation khác nhau nhưng **cùng dựa vào trạng thái nghiệp vụ nhất quán**.
- Chọn versioning qua URI, header hoặc media type và hiểu ảnh hưởng tới cache, gateway, SDK và HTTP semantics.
- Tổ chức rollout theo **consumer/cohort**, theo dõi traffic còn lại và giảm rủi ro khi nâng cấp.
- Phối hợp **expand → migrate → contract** ở API, dữ liệu, event/webhook và background job.
- Kiểm soát authentication, authorization, idempotency, quotas, retry, rollback và observability trong thời gian song song.
- Xác định tiêu chí ngừng v1 dựa trên **bằng chứng**, không chỉ theo ngày dự kiến.

| Khái niệm | Ý nghĩa |
|---|---|
| **API version** | Một bộ cam kết có thể quan sát đối với request, response, lỗi và hành vi |
| **Parallel support / coexistence** | Có nhiều phiên bản API còn được phục vụ trong cùng thời kỳ |
| **Migration** | Consumer thay đổi cách gọi và xử lý từ hợp đồng cũ sang hợp đồng mới |
| **Compatibility window** | Khoảng thời gian server bảo đảm đáp ứng những client/contract được hỗ trợ |
| **Canary / cohort rollout** | Chuyển một tập consumer nhỏ sang phiên bản mới rồi mở rộng |
| **Deprecation** | Thông báo một phiên bản không nên được dùng cho tích hợp mới và sẽ được thay thế |
| **Sunset / retirement** | Mốc/nguyên tắc ngừng hỗ trợ hoặc ngừng phục vụ một phiên bản |
| **Expand–migrate–contract** | Mở rộng hỗ trợ trước, di chuyển consumer, rồi thu hẹp phần cũ khi an toàn |

**Chạy song song không nhất thiết có nghĩa chạy hai cụm service hoặc hai database.** Có thể là một ứng dụng chung chứa hai HTTP adapters, hoặc nhiều deployment độc lập phía sau router. Quyết định phụ thuộc khác biệt hợp đồng, mức cách ly, khả năng triển khai và chi phí vận hành.

## 2. Vì sao không thể “đổi /v1 thành /v2 rồi xong”?

Giả sử v1 trả:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord_2048",
  "totalAmount": 250000,
  "currency": "VND",
  "status": "confirmed"
}
```

Trong hợp đồng v1, `totalAmount` là **số tiền cuối cùng khách hàng phải trả**.

V2 muốn biểu diễn minh bạch hơn:

```http
GET /v2/orders/ord_2048 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord_2048",
  "pricing": {
    "subtotalMinor": 280000,
    "discountMinor": 30000,
    "payableMinor": 250000,
    "currency": "VND"
  },
  "status": "confirmed"
}
```

Hai response mô tả **cùng đơn hàng**, nhưng **không cùng schema**. Client v1 phải tiếp tục thấy `totalAmount: 250000`; client v2 dùng `pricing.payableMinor: 250000`.

Nếu cùng lúc chạy hai phiên bản mà sửa dữ liệu gốc để `totalAmount` chuyển thành “tổng trước giảm giá”, thì v1 vẫn bị phá. **Phiên bản mới không bảo vệ client cũ nếu logic chia sẻ bên dưới âm thầm đổi nghĩa dữ liệu cũ**.

### Ba ranh giới cần phân biệt

1. **Contract boundary:** v1 và v2 nhận/trả representation và lỗi như đã cam kết.
2. **Domain boundary:** đơn hàng, tiền, quyền và vòng đời là sự thật nghiệp vụ chung.
3. **Deployment boundary:** route, adapter hoặc service nào triển khai hợp đồng đó.

Không nên để mỗi phiên bản tự sở hữu một bản sự thật về số tiền hay trạng thái đơn trừ khi có một kế hoạch đồng bộ dữ liệu rất rõ.

## 3. Mô hình đích: nhiều contract adapters, một domain nhất quán

```mermaid
flowchart TD
    W["Web client v2"] --> R["API router / version negotiation"]
    M["Mobile client v1"] --> R
    P["Partner ERP v1"] --> R
    R --> V1["V1 HTTP adapter"]
    R --> V2["V2 HTTP adapter"]
    V1 --> D["Shared domain services / authorization"]
    V2 --> D
    D --> DB[("Canonical order state")]
    D --> O["Outbox / events"]
```

**Ý tưởng chính:** API adapter chịu trách nhiệm chuyển đổi **format, field, default, error mapping và contract-specific behavior**; domain service bảo vệ business invariants, quyền trên tài nguyên và transaction.

Điều này không có nghĩa tất cả xử lý phải đi qua cùng một hàm. V1 và v2 có thể có workflows khác nhau thực sự; khi đó cần ranh giới domain riêng hoặc use case adapter riêng được kiểm thử. Nhưng những thao tác được coi là cùng nghiệp vụ **phải thống nhất hiệu ứng cuối**.

### Hai sai lầm đối nghịch

- **Copy toàn bộ service thành v1 và v2 rồi chỉnh độc lập:** dễ phát sinh hai quy tắc tính tiền, kiểm tra quyền và xử lý idempotency khác nhau.
- **Ép mọi behavior v1 đi theo logic v2 mới:** client v1 có thể nhận error/status/response khác contract cũ dù URL còn tồn tại.

Thiết kế hợp lý thường nằm ở giữa: **chia sẻ domain invariants, tách contract-specific adaptation** và viết test cho từng phiên bản.

## 4. Khi nào thật sự cần chạy song song?

Coexistence thường cần khi:

- Client mobile không được nâng cấp đồng loạt.
- Đối tác ERP phải thay đổi tích hợp theo chu kỳ phát hành dài.
- Schema hoặc semantics mới **không tương thích** với consumer cũ.
- Một workflow chuyển từ synchronous sang asynchronous.
- Cần đổi cách pagination, ID, lỗi hoặc versioned event payload.
- Có migration dữ liệu/broker/webhook qua nhiều dịch vụ.
- Hệ thống cần canary và rollback khi rủi ro cao.

**Không phải mỗi thay đổi đều cần API version mới.** Thêm optional field với reader tolerant, bổ sung endpoint độc lập hoặc sửa một bug mà không làm thay đổi contract có thể thực hiện trong phiên bản hiện tại sau khi kiểm chứng.

Ngược lại, **đổi tên phiên bản không tự cho phép bỏ mọi nghĩa vụ bảo mật và tương thích**. V1 còn được hỗ trợ thì phải đáp ứng bảo mật và dữ liệu đúng, không chỉ tồn tại route.

## 5. Trước khi thiết kế v2, kiểm kê “hợp đồng đang sống”

Đừng bắt đầu bằng sửa controller. Hãy xác định ai đang gọi những gì:

| Đối tượng | Cần ghi nhận |
|---|---|
| Ứng dụng web | Release cadence, khả năng feature flag, phiên bản frontend còn cache |
| Mobile | Phiên bản app còn sử dụng, mạng offline, thời gian nâng cấp thực tế |
| ERP/đối tác | Owner, liên hệ kỹ thuật, khung thay đổi, sandbox và SLA |
| Server-to-server | Client credentials, deployment/SDK version, scheduled jobs |
| Webhook subscribers | Event types, schema version, URL, retry/ACK và khả năng nâng cấp |
| Background jobs | Job tạo bởi v1 còn sống khi v2 phát hành không? |
| Data consumers | Export, reports, warehouse reader, replay event log |
| API gateways/caches | Route, headers, cache key, rate limit, redirect, auth proxy |
| Operations | Log/trace, alerting, playbook và người chịu trách nhiệm |

**Không thể suy ra một consumer đã biến mất chỉ vì không gọi API trong vài ngày.** Đối tác có thể chạy theo tháng, job theo quý, mobile offline lâu hoặc một workflow chỉ xuất hiện khi sự cố.

### Bản kiểm kê tối thiểu

```text
consumer: partner-erp-A
currentContract: v1
supportedEndpoints: GET orders, POST create order, POST cancel
lastConfirmedOwner: partner technical contact
expectedMigrationWindow: Q1/2027 (ví dụ)
sdkVersion: custom HTTP client
offlineOrBatchUsage: monthly reconciliation
webhookUsage: order.shipped schema 1.0
risk: high (financial reconciliation)
migrationState: planning
```

Chỉ số `lastSeenAt` hữu ích nhưng **không thay xác nhận của consumer** về các luồng hiếm được sử dụng.

## 6. Chọn cơ chế versioning: URI, header hay media type

Ba cách phổ biến:

| Cách | Request minh họa | Lợi ích | Đánh đổi |
|---|---|---|---|
| **URI version** | `GET /v1/orders/ord_1` | Rõ trong URL, dễ route/log/test | URL thay khi migrate, có thể nhân số đường dẫn |
| **Header version** | `API-Version: 2027-01-15` | URL giữ nguyên | Client/gateway/cache phải xử lý header |
| **Media type negotiation** | `Accept: application/vnd.example.order.v2+json` | Gắn representation version với content negotiation | Parser/tooling và `Vary: Accept` cần đúng |

`API-Version` trong ví dụ là **header tùy biến của API giả định**, không phải header chuẩn chung mọi hệ thống phải hỗ trợ.

### Ví dụ bằng URI

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
```

```http
GET /v2/orders/ord_2048 HTTP/1.1
Host: api.example.test
```

### Ví dụ bằng header

```http
GET /orders/ord_2048 HTTP/1.1
Host: api.example.test
API-Version: 2027-01-15
```

Nếu response thay theo `API-Version` và có cache trung gian, cần thiết kế `Vary: API-Version` hoặc cache key tương đương; đừng để v1 và v2 chia sẻ nhầm một cached representation.

### Ví dụ bằng Accept

```http
GET /orders/ord_2048 HTTP/1.1
Host: api.example.test
Accept: application/vnd.example.order.v2+json
```

Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.example.order.v2+json
Vary: Accept

{"id":"ord_2048","pricing":{"payableMinor":250000,"currency":"VND"}}
```

Không có một hình thức versioning tốt nhất tuyệt đối. **Chọn theo nhu cầu client, hạ tầng, cache, gateway, tài liệu và chi phí migration**, rồi giữ quy tắc nhất quán.

## 7. Version negotiation phải xác định trường hợp thiếu, sai và không hỗ trợ

Nếu API dùng header/media type thay vì URI, server cần trả lời:

- Client không gửi version thì dùng contract nào?
- Có default v1 để tương thích client cũ không?
- Khi client yêu cầu phiên bản không tồn tại, có từ chối rõ không?
- Có được tự động downgrade sang bản gần nhất không?
- Có thể phân biệt response bằng `Content-Type` hay response header nào?
- Rate limit, cache và log phân biệt requested/resolved version thế nào?

### Không downgrade âm thầm

Một client gửi:

```http
GET /orders/ord_2048 HTTP/1.1
API-Version: 2099-01-01
```

Server **không nên âm thầm trả v1** nếu client mong semantics của version chưa tồn tại. Cần mã lỗi contract-level rõ (ví dụ `400` với mã `UNSUPPORTED_API_VERSION` cho header custom). Khi dùng `Accept` media type không được hỗ trợ, `406 Not Acceptable` có thể phù hợp theo nội dung negotiation. **Mã cụ thể phụ thuộc cách versioning và hợp đồng**, không có một status mặc định cho mọi API.

Ví dụ policy:

```text
URI /v1: always v1 while supported
URI /v2: always v2 while supported
No implicit redirect v1 -> v2
Unknown major version: clear 404/unsupported-version policy
Header-versioned API:
  missing version -> documented default only
  unknown version -> explicit error, not silent fallback
```

**Tính dự đoán được quan trọng hơn việc cố “giúp” client bằng chuyển phiên bản ngầm.**

## 8. Routing phiên bản không được làm lệch HTTP semantics

Gateway thường thực hiện routing:

```mermaid
flowchart TD
  A["HTTPS request"] --> B["Authenticate connection / route"]
  B --> C{"Requested contract"}
  C -->|v1| D["V1 representation + error mapping"]
  C -->|v2| E["V2 representation + error mapping"]
  C -->|unknown| F["Unsupported version policy"]
  D --> G["Authorized domain operation"]
  E --> G
```

Cần thận trọng với:

- **Method:** POST create v1 không được chuyển thẳng thành GET hoặc request khác làm đổi effect.
- **Redirect:** `301/302/307/308` có semantics khác; đừng tự redirect POST của client cũ sang URL v2 mà chưa kiểm tra.
- **Request body:** schema v1 phải được parse/validate theo v1 trước khi map sang command domain.
- **Headers:** `Content-Type`, `Accept`, `Idempotency-Key`, `If-Match`, auth và locale có thể ảnh hưởng hành vi.
- **Status/error:** mapping v1 phải bảo toàn những mã được cam kết, không chỉ success body.
- **CORS:** nếu frontend ở origin khác, preflight/actual response phải hoạt động theo endpoints/headers của từng version.
- **TLS/hostname:** cả phiên bản cũ và mới phải dùng cấu hình bảo mật đúng.

Routing sai có thể làm một request “v1” tới v2 parser, nhưng client chỉ nhận một lỗi 400 không giải thích được hoặc — tệ hơn — tạo effect nghiệp vụ không mong muốn.

## 9. Ví dụ triển khai: adapters chuyển representation từ canonical model

Một canonical order model có thể dùng:

```typescript
type Money = {
  amountMinor: number;
  currency: "VND";
};

type OrderDomain = {
  id: string;
  tenantId: string;
  status: "draft" | "confirmed" | "shipped";
  subtotal: Money;
  discount: Money;
  payable: Money;
  revision: number;
};
```

`V1` adapter giữ contract cũ:

```typescript
function serializeOrderV1(order: OrderDomain) {
  return {
    id: order.id,
    totalAmount: order.payable.amountMinor,
    currency: order.payable.currency,
    status: order.status
  };
}
```

`V2` adapter cung cấp representation mới:

```typescript
function serializeOrderV2(order: OrderDomain) {
  return {
    id: order.id,
    pricing: {
      subtotalMinor: order.subtotal.amountMinor,
      discountMinor: order.discount.amountMinor,
      payableMinor: order.payable.amountMinor,
      currency: order.payable.currency
    },
    status: order.status
  };
}
```

Cả hai dùng cùng giá trị `order.payable` nên **không thể vô tình biến v1 totalAmount thành subtotal chỉ vì v2 cần subtotal**.

### Nhưng adapter không chỉ là JSON serializer

V1 và v2 có thể khác:

- Tên/cách hiểu request field, null/default, enum.
- Cách validate và trả lỗi field-level.
- Response status, Location, ETag, retry semantics.
- Pagination/cursor và sort mặc định.
- Những state transitions được phép.
- Auth scope và filtering theo field — **không được làm v1 kém an toàn**.

Nếu hai contract khác hành vi thật sự, phải đặt logic tương ứng ở **use case/policy adapter rõ ràng**, không cố “dịch” bừa từ JSON.

## 10. Shared domain không có nghĩa dùng chung mọi business workflow

Giả sử v1 `POST /orders` đồng bộ trả `201 Created` sau khi đơn đã được ghi. V2 muốn `202 Accepted` để xử lý dài hơn.

V1:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: create-ord-71

{"cartId":"cart_71"}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_2048
Content-Type: application/json

{"id":"ord_2048","status":"confirmed"}
```

V2:

```http
POST /v2/order-jobs HTTP/1.1
Content-Type: application/json
Idempotency-Key: create-job-71

{"cartId":"cart_71","operation":"create-order"}
```

```http
HTTP/1.1 202 Accepted
Location: /v2/order-jobs/job_71
Content-Type: application/json

{"id":"job_71","status":"queued"}
```

**Không nên** ép v1 nhận `202` hoặc trả job URI thay order URI khi v1 vẫn còn cam kết synchronous creation. Nếu domain không thể giữ semantics v1 do kiến trúc mới, cần **một chiến lược migration thực sự**: adapter tương thích có thể chờ kết quả trong giới hạn, endpoint v1 được duy trì riêng, hoặc thông báo phá vỡ và thay version theo chính sách.

V2 workflow dài hơn cần **job status, cancellation policy, idempotency, eventual outcome và retention**. Chỉ thêm job ID không tự bảo đảm nâng cấp an toàn.

## 11. Chạy song song và dữ liệu: một nguồn sự thật hay hai bộ dữ liệu?

Trong thời kỳ song song, hai phiên bản có thể truy cập:

1. **Một database/model canonical** qua các adapter.
2. **Một database chung đang trong giai đoạn schema migration**.
3. **Hai kho dữ liệu riêng** với cơ chế đồng bộ/đối soát được thiết kế.

Phương án đầu thường giảm khó khăn nếu business invariants giống nhau. Phương án thứ ba có thể cần trong tách hệ thống lớn, nhưng tăng rủi ro:

- Double writes và trạng thái lệch.
- Thứ tự event và consistency.
- Người dùng đọc khác nhau giữa v1 và v2.
- Race conditions, rollback dữ liệu khó.
- Chi phí đối soát và kiểm soát truy cập.

**“Một API version = một database riêng” không phải quy tắc.** Nếu dùng hai kho, phải công bố dữ liệu nào authoritative, latency đồng bộ, giới hạn read-your-writes và quy trình sửa divergence.

## 12. Expand–migrate–contract ở tầng dữ liệu

Ví dụ v1 database chỉ có `total_amount`, v2 muốn `subtotal_minor`, `discount_minor` và `payable_minor`.

**Bước expand:** thêm cấu trúc mới nhưng chưa loại cũ.

```sql
-- Minh họa schema migration, không chạy trực tiếp trong production.
ALTER TABLE orders
  ADD COLUMN subtotal_minor BIGINT NULL,
  ADD COLUMN discount_minor BIGINT NULL,
  ADD COLUMN payable_minor BIGINT NULL;
```

**Bước migrate:** code ghi dữ liệu mới đúng cách, backfill bản ghi cũ và xác minh invariant:

```text
payable_minor = subtotal_minor - discount_minor
             + taxes_or_fees_as_defined_by_domain
```

Công thức chỉ minh họa; nghiệp vụ thực có thuế, phí, refund, credit hoặc quy tắc làm tròn khác. Không dùng phép tính này để tự sửa mọi đơn cũ nếu không đủ dữ liệu.

**Bước contract:** khi cả hai contract đã không cần field/storage cũ, mới cân nhắc drop/rename theo lịch và kế hoạch backup/restore.

### Vì sao không xóa cột ngay?

Nếu một instance v1 hoặc worker cũ còn chạy, nó có thể tiếp tục đọc/ghi `total_amount`. Drop cột quá sớm làm deployment cũ chết ngay và **rollback ứng dụng trở nên bất khả thi**.

### Vấn đề dual-write

Trong giai đoạn chuyển tiếp có thể cần ghi cả field cũ/mới. Những ghi chép cần:

- **Một transaction** nếu cùng DB và có thể bảo đảm atomicity.
- Quy tắc **canonical source** khi hai field khác nhau.
- Backfill resumable/idempotent, kiểm tra số bản ghi đã xử lý.
- Detection cho trường hợp lệch dữ liệu, không sửa âm thầm.
- Quy trình rollback khi v2 ghi dữ liệu v1 không hiểu được.
- Không giữ dual-write lâu hơn cần thiết.

**Dual-write không tự an toàn:** gọi hai database độc lập nối tiếp không tạo một distributed transaction. Khi cross-system, cần outbox, CDC, saga hoặc reconciliation theo yêu cầu.

## 13. Tính tương thích dữ liệu phải hai chiều trong rollout hỗn hợp

Một kế hoạch thường chỉ nghĩ: “v2 đọc được dữ liệu v1”. Nhưng khi rollback, **v1 còn đọc được những gì v2 đã ghi không?**

Ví dụ v2 cho trạng thái `on_hold`, còn v1 enum chỉ hỗ trợ `draft`, `confirmed`, `shipped`.

| Tình huống | Nguy cơ |
|---|---|
| V1 đọc bản ghi do v1 ghi | Baseline |
| V2 đọc bản ghi cũ | Có thể cần default/backfill |
| V2 ghi bản ghi mới, v1 đọc | V1 không hiểu `on_hold` |
| V1 ghi trong khi v2 đang chạy | V2 có thể đòi field v1 không có |
| Rollback sau v2 ghi dữ liệu mới | V1 có thể crash hoặc hiểu sai |

Giải pháp có thể là:

- Chưa cho tạo `on_hold` trong thời gian v1 vẫn phục vụ cùng resource.
- Định nghĩa representation v1 an toàn cho trạng thái mới (chỉ khi không gây ngộ nhận nghiệp vụ).
- Cho v1 từ chối **một operation cụ thể** với mã lỗi hợp đồng rõ thay vì nói sai trạng thái.
- Tách tính năng mới chỉ cho resource/cohort mà v1 không được truy cập nếu được kiểm soát chặt.
- Duy trì v2 khi đã có dữ liệu không thể đọc bằng v1, thay vì hứa rollback toàn bộ.

**Tương thích rollout không chỉ là backward read, mà còn là forward-read/rollback-read với dữ liệu đã được ghi.**

## 14. Chiến lược chuyển đổi theo nhóm consumer

Không cần phát v2 cho 100% traffic cùng lúc. Một quy trình:

```mermaid
flowchart LR
    A["Internal sandbox / contract tests"] --> B["Internal clients"]
    B --> C["Pilot partner / limited tenant"]
    C --> D["Opt-in external consumers"]
    D --> E["Default for new integrations"]
    E --> F["Migrate remaining supported clients"]
    F --> G["Retire v1 by policy"]
```

Phân nhóm có thể theo:

- **Client ID / OAuth application**, thay vì IP thay đổi.
- **Tenant hoặc partner**, với thỏa thuận rõ.
- **Mobile app version** do client chủ động báo; không tin header này thay authentication.
- **Feature flag / capability**, khi cần thử một tính năng v2.
- **Region**, nếu dữ liệu và routing được cách ly phù hợp.
- **Endpoint/workflow**, vì một đối tác có thể migrate GET trước POST.

### Tránh route ngẫu nhiên gây phân nửa hợp đồng

Nếu gateway tự chuyển 10% request từ `/v1` sang logic v2 **với representation mới**, client v1 sẽ có lúc nhận JSON v1, lúc v2. Đó không phải canary an toàn.

**Canary hạ tầng** có thể chuyển một phần request **cùng contract v1** sang implementation mới có hành vi tương đương. **Canary contract** phải để consumer **opt-in** hoặc có adapter giữ response đúng phiên bản client đã chọn.

## 15. Giai đoạn rollout mẫu cho một API đối tác

Một lịch minh họa sau ngày hiện tại:

| Giai đoạn | Thời điểm ví dụ | Việc chính | Tiêu chí rời giai đoạn |
|---|---|---|---|
| 0. Chuẩn bị | 12/2026 | Contract v2, sandbox, migration guide, test SDK | Tests và owner chấp thuận |
| 1. Nội bộ | 01/2027 | Service/SDK nội bộ gọi v2 | Không có regression trọng yếu |
| 2. Pilot | 02/2027 | Một số đối tác tự nguyện | SLO, correctness, support ổn |
| 3. Mở rộng | 03–04/2027 | Phần lớn đối tác mới dùng v2 | Traffic và error budget đáp ứng |
| 4. Migration tồn đọng | 05–06/2027 | Hỗ trợ đối tác còn v1 | Có danh sách xác nhận chuyển |
| 5. Quyết định retirement | Sau đánh giá | Xét sunset theo chính sách | Không còn blocker quan trọng |

Đây **không phải cam kết ngừng v1 ngày nào**. Lịch phải phù hợp hợp đồng pháp lý/SLA, kỳ bảo trì của đối tác, phiên bản mobile còn dùng, quy định lưu trữ và mức độ rủi ro.

### Migration status không chỉ có “done / not done”

Một consumer có thể ở những trạng thái:

```text
DISCOVERED -> CONTACTED -> TESTING -> PILOT
           -> PARTIALLY_MIGRATED -> FULLY_MIGRATED
           -> VERIFIED_NO_V1_USAGE
```

Nếu client dùng v2 cho GET nhưng còn v1 cho một webhook hoặc job hiếm, chưa thể coi đã migrate hoàn toàn.

## 16. Migration guide phải đủ để consumer hành động

Một thông báo “hãy dùng `/v2`” là chưa đủ. Cần có **bảng mapping**:

| Hạng mục | V1 | V2 | Điều consumer cần sửa |
|---|---|---|---|
| Read order | `GET /v1/orders/{id}` | `GET /v2/orders/{id}` | Thay route theo opt-in |
| Payable amount | `totalAmount` | `pricing.payableMinor` | Đổi field mapping, giữ đơn vị |
| Currency | `currency` | `pricing.currency` | Đổi path/validate enum |
| Create async | `POST /v1/orders` trả 201 | `POST /v2/order-jobs` trả 202 | Poll job, xử lý cuối cùng |
| Error format | `{"code","message"}` | Problem Details + `code` | Parse error contract mới |
| List pagination | `page` + `size` | `cursor` + `limit` | Không tự chuyển page number thành cursor |
| Auth | Scope v1 theo policy | Scope v2 theo policy | Xin quyền mới nếu có, tránh giảm bảo mật |
| Webhook | Event schema v1 | Event schema v2 | Update consumer, ACK/retry đúng |

Với mỗi thay đổi, tài liệu cần **before/after HTTP examples**, các mã lỗi và điều kiện edge case, không chỉ bảng tên trường.

### Migration guide nên trả lời

1. Client phải đổi những điểm nào trong request?
2. Representation, field optional/nullable/default khác ra sao?
3. Có đổi **ý nghĩa**, đơn vị hoặc enum không?
4. Synchronous/async, status và resource links khác ra sao?
5. Có thay đổi auth scopes hoặc CORS policy không?
6. Retry, idempotency, timeout, rate limits và pagination khác thế nào?
7. Cần hỗ trợ phiên bản nào để tương thích với stored jobs/events?
8. Có thể rollback client không, và rollback có làm lặp nghiệp vụ không?

**Tài liệu tốt giúp consumer lập trình và kiểm thử được; không chỉ thông báo tồn tại v2.**

## 17. OpenAPI và SDK: mô tả hai contract như hai sản phẩm có thể dùng

Một trích đoạn OpenAPI minh họa:

```yaml
paths:
  /v1/orders/{orderId}:
    get:
      deprecated: true
      summary: Read an order using the v1 contract
      parameters:
        - in: path
          name: orderId
          required: true
          schema: {type: string}
      responses:
        '200':
          description: V1 order representation
  /v2/orders/{orderId}:
    get:
      summary: Read an order using the v2 contract
      parameters:
        - in: path
          name: orderId
          required: true
          schema: {type: string}
      responses:
        '200':
          description: V2 order representation
```

Đây **chỉ là trích đoạn**, không phải tài liệu OpenAPI hoàn chỉnh. Trong production cần response schemas, security schemes, error responses, examples và các ràng buộc chính xác.

### SDK version khác API contract version

Một SDK release `3.2.0` có thể hỗ trợ cả `/v1` và `/v2`. Ngược lại, một SDK `2.0.0` không chắc tương ứng với API v2. Cần công bố ma trận:

| SDK | API v1 | API v2 | Ghi chú |
|---|---|---|---|
| SDK 1.x (ví dụ) | Hỗ trợ | Không | Dành cho client cũ |
| SDK 2.x (ví dụ) | Hỗ trợ trong thời gian chuyển tiếp | Hỗ trợ | Có explicit API version selector |
| SDK 3.x (ví dụ) | Không còn hỗ trợ theo lịch | Hỗ trợ | Chỉ khi v1 retirement được công bố |

Đừng tự động thay mặc định SDK từ v1 sang v2 trong một bản cập nhật không báo thay đổi, đặc biệt khi đổi semantics. **Phiên bản API phải được chọn rõ hoặc theo default được tài liệu hóa**.

## 18. Bảo vệ client v1 trong lúc domain tiếp tục phát triển

Một version cũ được hỗ trợ không đồng nghĩa phải giữ mọi cấu trúc nội bộ cũ. Có thể đổi database, framework và domain services nhưng phải giữ **hợp đồng quan sát được** cho v1.

Những điểm cần test lại sau mỗi thay đổi domain:

- `totalAmount` còn là tổng phải trả, không thành subtotal.
- `GET /v1/orders` còn sort và pagination như cam kết.
- `POST /v1/orders` còn trả status/body/Location đúng.
- `PATCH` còn tôn trọng `If-Match` và semantics null/omission.
- Error codes/machine fields còn ổn định.
- Authz tenant/ownership không bị nới lỏng.
- Retry với `Idempotency-Key` cũ không tạo effect mới.
- Webhook v1 còn có event ID ổn định khi delivery retry.
- Cache-Control/ETag/cursor không bị đổi ngầm.

**Chạy song song làm tăng phạm vi regression testing**: mỗi thay đổi domain có thể tác động cả hai adapters.

## 19. Contract tests nên chạy thành ma trận phiên bản

Khi v1 và v2 cùng tồn tại, test mỗi endpoint riêng lẻ chưa đủ.

| Consumer | API | Bằng chứng cần có |
|---|---|---|
| Client v1 | V1 adapter mới | Đọc/ghi và lỗi theo contract v1 |
| Client v2 | V2 adapter mới | Đọc/ghi và lỗi theo contract v2 |
| Client v1 | Data do v2 ghi | Không crash/hiểu sai hoặc policy từ chối rõ |
| Client v2 | Data do v1 ghi | Đọc được trạng thái và defaults hợp lệ |
| V1 job/status | Deployment v2 mới | Job cũ vẫn theo dõi được nếu còn cam kết |
| V1 webhook consumer | Producer mới | Event schema v1 còn đúng và delivery retry giữ ID |
| V2 webhook consumer | Producer mới | Schema v2 và semantics đúng |
| V1/V2 đồng thời | Cùng resource | Không phá concurrency, authorization, idempotency |

### Ba lớp tương thích phải được kiểm tra

1. **Syntax:** parse media type/schema, required/optional, enum, null, pagination shape.
2. **Semantics:** amount, currency, state transitions, ownership và meaning of timestamps.
3. **Behavior:** status/error, retry, idempotency, caching, timeouts, side effects.

Một “test v1 xanh” chỉ chứng minh các trường hợp đã test; cần negative cases, lỗi mạng, concurrency và state hiếm khi có rủi ro đáng kể.

## 20. Consumer-driven contracts và sandbox đối tác

Đối tác thường không thể chia sẻ code nội bộ cho provider. Provider có thể cung cấp:

- Sandbox v1/v2 cùng trạng thái hoặc datasets tương ứng, với giới hạn rõ.
- OpenAPI schemas và **fixtures** đầy đủ.
- Contract tests mẫu theo request/response/error.
- Bộ dữ liệu thử có đơn draft, shipped, cancelled, không thuộc quyền.
- Test cases retry sau timeout, duplicate request, conflict ETag.
- Migration checklist để partner tự xác nhận hoàn tất.
- Cơ chế thông báo khi thay đổi contract và support channel.

**Sandbox không được thu tiền/đẩy webhook production ngoài chủ đích.** Trong giai đoạn pilot, phân tách test credentials, test tenants và secrets; không dùng dữ liệu cá nhân thật khi không cần.

### Consumer contract ví dụ

```text
Consumer: ERP partner A
Given:
  Order ord_2048 belongs to partner A tenant
  subtotal = 280000 VND; discount = 30000 VND

When:
  GET /v1/orders/ord_2048

Then:
  HTTP 200
  body.totalAmount = 250000 (final payable)
  body.currency = "VND"

When:
  GET /v2/orders/ord_2048

Then:
  HTTP 200
  body.pricing.payableMinor = 250000
  body.pricing.subtotalMinor = 280000
```

Đây là ví dụ contract về **một trạng thái domain**, giúp kiểm tra v1 và v2 không tính hai giá trị khác nhau.

## 21. Traffic shadowing: so sánh mà không nhân đôi side effect

**Shadow traffic** là kỹ thuật sao chép một phần request thực để gửi tới implementation mới và so sánh kết quả, nhưng **không dùng shadow response cho người dùng**. Nó có thể giúp kiểm tra read logic.

```mermaid
flowchart LR
  C["Client v1"] --> G["Gateway"]
  G --> A["V1 authoritative response"]
  G -.-> S["Shadow v2: isolated/dry-run"]
  A --> C
  S --> M["Diff metrics (redacted)"]
  A --> M
```

**Nguy cơ cực lớn:** không được sao chép `POST /payments` hay `POST /orders` tới v2 rồi để cả hai **thực thi side effect**. Shadowing không phải canary có hiệu lực về nghiệp vụ.

Biện pháp:

- Chỉ shadow **safe reads** hoặc dùng dry-run/test isolation được chứng minh.
- Tách credential/tenant và không ghi secrets vào logs.
- Không cấp quyền rộng hơn chỉ để shadow.
- Giới hạn throughput để shadow không làm quá tải DB/downstream.
- So sánh **canonical semantic outcomes**, không chỉ byte-for-byte JSON khác schema.
- Ghi rõ request nào không thể shadow an toàn.
- Không bỏ qua dữ liệu nhạy cảm trong sự khác nhau giữa hai representation.

### Khi cần thử write behavior

Dùng **test tenant**, mock PSP, synthetic transaction hoặc sandbox. Với production write, chuyển một cohort thật sang v2 theo opt-in; **không duplicate cùng operation tới hai implementations cùng thực thi**.

## 22. Canary contract khác canary deployment

Hai khái niệm:

| Loại | Mục tiêu | Điều kiện an toàn |
|---|---|---|
| **Deployment canary** | Kiểm tra bản build mới của implementation v1/v2 | **Giữ cùng contract** với caller đang dùng |
| **Contract canary** | Kiểm tra consumer dùng v2 mới | Consumer **chủ động yêu cầu v2**, có khả năng rollback |
| **Shadow traffic** | So sánh kết quả phụ, không ảnh hưởng response | Không tạo business effect mới |
| **A/B business experiment** | Thử hành vi sản phẩm mới | Phải làm rõ đây có phải đổi contract hay không |

Nếu 5% request `/v1` được gateway cho đi qua endpoint trả JSON v2, đó có thể là **phá vỡ v1 có chọn mẫu**, không phải rollout an toàn.

### Đường chuyển đổi theo consumer

Consumer có thể bật feature flag v2 trong một nhóm nhỏ, nhưng cần:

- Ghim version **theo logical operation** nếu các bước của workflow phải cùng semantics.
- Không đổi version giữa các lần retry của **một thao tác đang chạy** nếu idempotency mapping chưa được thiết kế.
- Cho phép rollback những **lời gọi tương lai** khi dữ liệu/operation đã tạo vẫn đọc được.
- Ghi telemetry theo requested/resolved version, client/cohort và outcome.
- Không thay feature flag một cách ngẫu nhiên giữa **POST tạo đơn** và **GET Location** khi URI/job resource khác.

## 23. Idempotency và business identity phải xuyên qua việc chuyển phiên bản

Một logical operation thanh toán có thể đi qua v1 rồi v2 vì client vừa cập nhật hoặc failover:

```http
POST /v1/payments HTTP/1.1
Idempotency-Key: checkout-2048
Content-Type: application/json

{"orderId":"ord_2048","amount":250000}
```

Sau timeout, client v2 lại gửi:

```http
POST /v2/payment-intents/pi_2048/captures HTTP/1.1
Idempotency-Key: checkout-2048
Content-Type: application/json

{"amountMinor":250000,"currency":"VND"}
```

**Cùng chuỗi Idempotency-Key chưa đủ** để hai endpoints tự được xem là cùng logical request. Request fingerprint, operation scope và contract khác nhau. Nếu hai adapter coi đó là hai operation độc lập, có nguy cơ double capture.

### Bảo vệ đúng

- Có **business operation identity** ổn định như `paymentIntentId` hoặc `captureOperationId` xuyên phiên bản.
- Domain enforce unique effect theo business invariant.
- Phân biệt **request idempotency của mỗi endpoint/version** với **business deduplication xuyên endpoints**.
- Định nghĩa migration state: operation bắt đầu ở v1 có cần retry **v1** hay có endpoint status neutral?
- Khi outcome chưa biết, dùng trạng thái `IN_PROGRESS/UNKNOWN` và reconciliation, không đổi version để “thử lại” bằng key mới.
- Không trả cached response của version khác khi client chưa chấp nhận schema đó.

**Quy tắc thực tế cho client:** giữ **cùng version/endpoint và cùng request key** cho retry của một operation đang chạy, trừ khi tài liệu chuyển đổi nói rõ cách nối operation giữa hai version.

## 24. Concurrency: v1 và v2 cùng cập nhật một tài nguyên

Một khách hàng dùng app v1, nhân viên vận hành dùng app v2 để sửa cùng đơn. Nếu cả hai phiên bản có thể ghi:

- `If-Match`/ETag hoặc revision phải quy chiếu **cùng trạng thái canonical**.
- Domain state transitions không được chạy song song vượt invariant.
- V1 adapter không được bỏ qua revision mới chỉ vì field nằm ở vị trí khác.
- Event được ghi sau transaction phải phản ánh version/sequence đúng.
- Cập nhật từng field phải qua quyền và validation của phiên bản tương ứng.
- Nếu v1 không hiểu state v2 tạo, phải có policy từ chối an toàn thay vì ghi đè.

Ví dụ:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
If-Match: "rev-18"
Content-Type: application/merge-patch+json

{"shippingAddress":{"city":"Đà Nẵng"}}
```

Nếu v2 vừa commit `rev-19`, request với `If-Match: "rev-18"` có thể nhận:

```http
HTTP/1.1 412 Precondition Failed
ETag: "rev-19"
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/stale-resource-version",
  "title":"Resource version is no longer current",
  "status":412,
  "code":"STALE_RESOURCE_VERSION"
}
```

Ví dụ này giả định cả hai version dùng cùng revision scheme. Nếu ETag cho v1/v2 **khác representation**, không tùy tiện dùng một strong ETag chung cho hai JSON bodies khác nhau. Có thể dùng ETag theo representation và một **domain revision nội bộ** để bảo vệ conditional updates, với contract rõ cho client. Strong validators cần tôn trọng representation bytes, không chỉ số phiên bản domain.

## 25. Cache và CDN trong thời gian chạy song song

Với URI version:

```text
/v1/orders/ord_2048
/v2/orders/ord_2048
```

URI khác nên thường tách cache key theo URL, nhưng vẫn cần xét Authorization, tenant, field selection và freshness.

Với header/media-type version:

```http
GET /orders/ord_2048 HTTP/1.1
API-Version: 2027-01-15
```

Response có thể cần:

```http
HTTP/1.1 200 OK
Vary: API-Version
Cache-Control: private, no-store
Content-Type: application/json
```

**`Vary: API-Version` không tự làm dữ liệu cá nhân an toàn cho shared cache**. Cần cache key và cache policy theo quyền/tenant hoặc tránh shared caching response nhạy cảm.

### Những lỗi vận hành cần tránh

- CDN cache response v2 rồi trả cho client v1.
- Cùng một `ETag` strong cho hai representation khác bytes.
- Không invalidation cả v1 lẫn v2 sau domain update.
- Cache `301/308` redirect v1→v2 rồi gây hỏng các request sau.
- Reuse cursor pagination v1 trên v2 dù sort/filter semantics khác.
- Cache body theo path-only khi version được chọn qua header.
- `Vary: Origin` của CORS bị ghi đè khi thêm `Vary: API-Version`.

Khi thêm `Vary`, phải **gộp** các request header ảnh hưởng representation, không xóa `Vary` đã tồn tại.

## 26. Authentication và authorization không được bị phân nhánh yếu đi

V1 còn được hỗ trợ không có nghĩa dùng auth yếu vĩnh viễn. Hai phiên bản cần bảo vệ:

- Token signature/expiry/issuer/audience hoặc session theo policy hiện tại.
- Quyền trên từng resource, tenant, field và action.
- BOLA/IDOR: không cho v1 đọc ID của tenant khác chỉ vì chưa cập nhật policy.
- Không cho phép **downgrade sang v1** để né scope hoặc validation của v2.
- Không mở route admin cũ chỉ để tương thích partner không có quyền.
- Ghi audit theo business actor và operation, không chỉ HTTP version.
- CORS origin allowlist và CSRF defense nếu dùng cookie từ browser.
- Không đưa dữ liệu cá nhân mới vào v1 response chỉ vì domain model đã có field đó.

### Sửa lỗ hổng bảo mật có thể phá behavior cũ

Nếu v1 từng để lộ đơn của tenant khác, phải sửa ngay theo yêu cầu an toàn, dù một consumer từng dựa vào lỗi đó. Cần phân biệt **compatibility đã được cam kết** với **behavior sai và không an toàn**. Không trì hoãn khắc phục lỗ hổng để bảo vệ một dạng “tương thích” bất hợp pháp.

### Chuyển từ API key sang OAuth

Một migration authentication cần:

1. Định nghĩa scope/client credentials phù hợp.
2. Cấp quyền trước khi ngừng credential cũ.
3. Tạo test cho token expiry/refresh và 401/403.
4. Giới hạn overlap, theo dõi lộ credential và thu hồi đúng thời điểm.
5. Không chấp nhận cả hai cơ chế một cách tùy tiện khiến policy yếu đi.
6. Dùng thông báo đối tác và mốc hỗ trợ được phê duyệt.

Versioning không tự giải quyết kế hoạch thay đổi auth.

## 27. Quota, rate limiting và hiệu năng hai phiên bản

Khi v1 và v2 cùng hoạt động, một đối tác có thể gửi **cùng logic nghiệp vụ qua cả hai version** để tăng quota nếu hệ thống chỉ giới hạn theo route.

Ví dụ:

```text
/v1/orders: 1.000 requests/min
/v2/orders: 1.000 requests/min
```

Nếu đếm độc lập, caller có thể có 2.000 calls/phút dù capacity thực không đổi. Hãy thiết kế:

- Quota theo **client/tenant/business operation** trên cả hai version nếu cùng dùng tài nguyên.
- Concurrency limits/weighted cost cho những request v2 nặng hơn.
- Retry budgets không reset khi đổi URL/SDK.
- Circuit breaker và load shedding bảo vệ cùng downstream.
- SLO theo contract version và tổng dependency health.
- Capacity dành cho v1 trong compatibility window; không làm v1 không dùng được do tài nguyên bị v2 chiếm hết.

**Một request v2 có thể đắt hơn request v1** vì nhiều expand fields hoặc tổng hợp dữ liệu. Rate limit theo HTTP request count không phản ánh mọi chi phí; cần đo work units khi phù hợp.

## 28. Webhook và event trong thời gian hỗ trợ song song

Tích hợp thường gồm cả **API do đối tác gọi** lẫn **webhook do API gửi**. Chuyển GET/POST lên v2 chưa chắc webhook consumer đã sẵn sàng.

Ví dụ producer phát `order.shipped`:

- Subscriber cũ chỉ hiểu schema 1.0.
- Subscriber mới muốn schema 2.0 có thêm tracking.
- Cả hai cần cùng **event identity**, bảo đảm retry không tạo nhiều hiệu ứng.

### Mô hình subscription version riêng

```json
{
  "subscriptionId":"sub_71",
  "endpoint":"https://partner.example.test/webhooks/orders",
  "eventTypes":["order.shipped"],
  "eventSchemaVersion":"1.0"
}
```

Một subscriber khác có thể opt-in `2.0`. Điều này **không buộc API REST version và webhook schema version phải cùng số**.

### Khi phát hai representations

Nếu một domain event được serialize v1 và v2 cho hai subscribers:

- Giữ **logical event ID/source** theo semantics đã công bố.
- Dùng **delivery ID riêng** cho từng subscription/attempt.
- Không tạo hai **domain events** chỉ vì serialize hai kiểu JSON.
- Nếu cả v1/v2 payload đến cùng một consumer do cấu hình dual delivery, phải có **cách chống double effect**.
- Kiểm tra compatibility của required fields, enum, signature, timestamp, retry, error ACK.
- Trong giai đoạn thay đổi, giữ outbox event gốc bất biến và tạo representation theo version subscriber đúng contract.

### Tránh reset event ID khi thay schema

```text
Business occurrence: order ord_2048 shipped
Logical eventId: evt_8f76a6d2
Webhook v1 delivery: schema 1.0, deliveryId del_A
Webhook v2 delivery: schema 2.0, deliveryId del_B
```

Mô hình này chỉ phù hợp khi hệ thống **định nghĩa một event identity chung** qua representations. Nếu upstream provider tạo event IDs khác khi publish lại, consumer cần định danh nghiệp vụ bổ sung để chống trùng. **Không tự suy event ID tương đương chỉ từ payload giống nhau**.

## 29. Job bất đồng bộ có thể sống lâu hơn release API

Giả sử v1 cho tạo export job:

```http
POST /v1/export-jobs HTTP/1.1
Content-Type: application/json
Idempotency-Key: export-2048

{"format":"csv","from":"2026-11-01","to":"2026-12-01"}
```

Response:

```http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_71
Content-Type: application/json

{"id":"job_71","status":"queued"}
```

Job có thể chạy vài giờ. Giữa lúc job chưa xong, hệ thống triển khai v2. Nếu xóa `/v1/export-jobs/job_71` ngay, client v1 không thể poll kết quả dù job vẫn đang chạy.

### Những nghĩa vụ kéo dài

- Status/resource URI cũ còn hoạt động trong **job retention window** đã cam kết.
- Download artifact được phân quyền; job ID không phải bearer credential.
- Callback/webhook hoàn tất dùng schema phù hợp subscription.
- `resultExpiresAt` và loại lỗi khi artifact hết hạn được công bố.
- Job được tạo theo contract cũ vẫn xử lý đúng field/default/unit khi worker mới chạy.
- Cancel/retry/status chuyển trạng thái có mapping và business invariants đúng.
- Nếu muốn chuyển status URI, phải có opt-in/redirect semantics được test trên SDK cũ.

**Retire API routes không chỉ dựa vào request count; còn phải xem các tài nguyên và workflows đã được tạo trước đó.**

## 30. Lỗi và Problem Details phải version-aware

V1 có thể trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{"code":"ORDER_NOT_CANCELLABLE","message":"Order cannot be cancelled"}
```

V2 có thể dùng Problem Details:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/order-not-cancellable",
  "title":"Order cannot be cancelled",
  "status":409,
  "code":"ORDER_NOT_CANCELLABLE"
}
```

Đừng để exception middleware mới **đổi toàn bộ lỗi v1 sang schema v2** ngoài ý muốn. Client cũ có thể đang đọc `error.code` hoặc content type cụ thể.

### Các lỗi cần xem xét riêng

- Validation errors, field paths và locale.
- `401` + `WWW-Authenticate` khi token hết hạn.
- `403/404` và policy che tồn tại tài nguyên.
- `409` business state conflict.
- `412` ETag/If-Match concurrency.
- `429` và `Retry-After`.
- `503/504`, timeout và outcome chưa rõ.
- Unsupported/deprecated version errors.

**Không coi mọi lỗi là cùng một JSON** và không chuyển `403` thành `200` để frontend “không hỏng”. Tương thích behavior bao gồm **lỗi hợp lệ** mà consumer được kỳ vọng xử lý.

## 31. Deprecation không phải cắt dịch vụ ngay lập tức

Ba trạng thái nên được phân biệt:

| Trạng thái | Ý nghĩa | Kỳ vọng client |
|---|---|---|
| **Supported** | API còn được duy trì và hỗ trợ theo cam kết | Có thể tiếp tục dùng |
| **Deprecated but supported** | Không khuyến nghị cho tích hợp mới, đã có đường migration | Nên chuyển, vẫn hoạt động trong compatibility window |
| **Retired / sunset** | Phiên bản không còn được phục vụ theo chính sách công bố | Không còn phụ thuộc endpoint cũ |

**Deprecation không tự có nghĩa mọi request phải lỗi.** Trong giai đoạn deprecated, v1 thường vẫn đáp ứng contract để caller có thời gian di chuyển.

### Header thông báo

HTTP có cơ chế `Deprecation`, `Sunset` và `Link` phục vụ truyền thông vòng đời. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798761600
Sunset: Wed, 30 Jun 2027 00:00:00 GMT
Link: <https://api.example.test/docs/migrate-v1-to-v2>; rel="deprecation"
Cache-Control: private, no-store

{"id":"ord_2048","totalAmount":250000,"currency":"VND"}
```

Giá trị ngày/Unix timestamp trong ví dụ **chỉ minh họa**; hệ thống thực phải tạo timestamp đúng với lịch chính thức và theo cú pháp của header tương ứng. `Deprecation` và `Sunset` không thay thế **email đối tác, changelog, portal, SDK release notes và support coordination**.

### Vẫn cần chọn thời điểm đúng

Một phiên bản v1 được dùng bởi mobile có thể không được cập nhật trong nhiều tháng. Hợp đồng B2B có thể yêu cầu notice dài. **Ngày sunset phải được phê duyệt theo SLA/pháp lý/rủi ro**, không suy từ việc đã phát hành v2.

## 32. Cách xử lý request sau ngày retirement

Khi v1 không còn được phục vụ, có vài lựa chọn:

- Trả mã rõ như `410 Gone` **khi server biết resource/endpoint đã bị bỏ vĩnh viễn** và chính sách áp dụng.
- Trả `404 Not Found` khi phù hợp routing/policy, không tiết lộ thêm thông tin.
- Trả error representation machine-readable với migration link, nếu vẫn an toàn.
- Giữ endpoint thông tin migration riêng trong giai đoạn phù hợp.

Không nên áp `426 Upgrade Required` như mã “hãy dùng v2 API” chung: trong HTTP, `426` có ngữ nghĩa **nâng cấp giao thức** và thường liên quan `Upgrade` header, không phải mọi chuyển major version REST.

### Không redirect POST mù quáng

Một v1 `POST /payments` sau sunset không nên tự redirect thành v2 POST chỉ để giữ traffic chảy, vì:

- Request schema khác.
- Authentication/scope khác.
- Idempotency fingerprint/operation scope khác.
- Có thể đổi meaning đơn vị.
- Client có thể không theo redirect đúng method/body.
- Duplicate payment có thể xảy ra.

**Ưu tiên lỗi rõ và migration do consumer chủ động**, trừ khi bạn có adapter/redirect đã được chứng minh bảo toàn semantics và an toàn qua mọi trường hợp cần hỗ trợ.

## 33. Quan sát tiến độ migration bằng dữ liệu có ngữ cảnh

Một dashboard hữu ích:

| Metric / chiều | Câu hỏi |
|---|---|
| `requests_by_api_version` | Traffic v1/v2 đang giảm/tăng? |
| `distinct_active_clients_by_version` | Còn bao nhiêu client v1 chủ động gọi? |
| `last_seen_version_per_client` | Client cụ thể đã im lặng bao lâu? |
| `endpoint_usage_by_version` | Những endpoint v1 nào chưa được chuyển? |
| `error_rate_by_version` | V2 có tăng 4xx/5xx không? |
| `latency_p95_p99_by_version` | SLO/cost thay đổi thế nào? |
| `business_effects_by_version` | Có trùng/thiếu effect khi cùng domain không? |
| `idempotency_replay_by_version` | Retry xuyên version có an toàn không? |
| `webhook_subscriptions_by_schema` | Subscriber nào còn cần event v1? |
| `jobs_in_flight_by_contract` | Job v1 còn chưa hoàn tất? |
| `cursor_and_artifact_retention` | Có tài nguyên cũ còn cần route? |
| `migration_support_incidents` | Đối tác nào đang gặp khó? |
| `security_policy_denials_by_version` | Có version nào bỏ sót auth không? |

Những tên chỉ số là **ví dụ**. Tránh dùng user ID, raw token, order ID, webhook secret làm metric labels; cardinality cao và rủi ro riêng tư. Chi tiết theo client nên được kiểm soát quyền trong log/report và dùng khi hỗ trợ có căn cứ.

### Hai cảnh báo khi đọc số liệu

1. **V1 traffic = 0 trong tuần này không chứng minh hết phụ thuộc v1:** có month-end jobs hoặc app offline.
2. **V2 request count tăng không chứng minh migration thành công:** client có thể thử v2 cho GET nhưng vẫn phát tiền qua v1, hoặc retry storm gây tăng attempts.

Theo dõi **từng use case và business effect**, không chỉ tổng HTTP requests.

## 34. Tiêu chí quyết định có thể ngừng v1

Một checklist “go/no-go” cần dữ kiện:

- Các consumer bắt buộc đã **ký nhận migration**, hoặc có cơ sở hợp đồng để dừng.
- Traffic v1 còn lại đã được điều tra, gồm cron, month-end, mobile/offline.
- Không còn job/status/result artifact cần v1 theo retention đã cam kết.
- Webhook/event schema v1 còn được hỗ trợ độc lập nếu subscriber cần, hoặc đã migration.
- Dữ liệu do v2 ghi không còn cần v1 đọc/ghi hoặc có policy rõ.
- v2 đã qua contract, load, security, fault-injection tests.
- Đã thông báo deprecation/sunset, hướng dẫn và hỗ trợ đối tác.
- Gateway, CDN, caches, dashboards và SDK docs đã cập nhật.
- Có cơ chế xử lý request còn sót, error code và migration link.
- Có monitoring/incident escalation trong và sau ngày retirement.
- Có quyết định rõ có cần giữ **read-only legacy endpoints** cho một giai đoạn hay không.

**Việc tất cả client được quản lý nội bộ đã nâng cấp chưa đủ nếu còn public consumers không kiểm soát.** Chính sách hỗ trợ công khai và điều khoản hợp đồng quyết định phạm vi bắt buộc.

## 35. Rollback trong thời gian chạy song song: dễ ở routing, khó ở dữ liệu

Nếu v2 có lỗi, có thể tạm dừng pilot cohort và đưa **các lời gọi mới** của consumer về v1. Nhưng việc rollback không luôn an toàn:

- V2 đã ghi một enum/state mà v1 không hiểu.
- V2 đã tạo job có URI chỉ v2 cung cấp.
- V2 đã phát event schema mới mà consumer cũ không đọc.
- V2 đã thay dữ liệu tiền/thuế không thể phục hồi tự động.
- V2 đã khởi tạo PSP operation, không thể “rollback payment” bằng đổi route.
- V2 đã cấp token/scope theo auth model mới.
- Backfill/dual-write chưa đồng bộ xong.

### Hai kiểu rollback

| Kiểu | Thực chất | Có thể thực hiện nhanh không? |
|---|---|---|
| **Traffic rollback** | Các request mới lại dùng contract/implementation cũ | Có thể, **nếu dữ liệu và workflow vẫn tương thích** |
| **State rollback** | Đảo ngược những thay đổi domain/data đã commit | Khó, có thể không thể với external side effects |

**Đừng hứa “có feature flag nên rollback được”** khi v2 đã ghi dữ liệu không tương thích hoặc tạo hiệu ứng không đảo ngược.

### Thiết kế rollback trước rollout

1. Xác định những schema/state không thể đọc bởi v1.
2. Tạm hoãn feature tạo dữ liệu incompatible trong pilot nếu cần.
3. Chuẩn bị data migration/reconciliation có kiểm thử.
4. Tách các operation đang chạy để hoàn tất theo contract ban đầu.
5. Giữ outbox/event identity và business operation IDs.
6. Xác định ngưỡng tự dừng canary và người có quyền quyết định.
7. Với sự cố bảo mật, ưu tiên containment dù không thể rollback client.

## 36. Fault injection để kiểm tra coexistence

Không chỉ test GET 200. Cần tạo lỗi tại những ranh giới quan trọng.

| Fault | Rủi ro khi song song | Test cần chứng minh |
|---|---|---|
| Router chọn sai version | V1 nhận JSON v2 | Không có cross-version response leakage |
| CDN cache nhầm | V1/v2 hoặc tenant nhận nhầm body | Cache key/Vary và privacy đúng |
| V2 ghi enum mới | V1 đọc sai state | Policy safe fallback/deny rõ |
| DB migration mới chỉ backfill một phần | V1/v2 số tiền lệch | Invariant và reconciliation đúng |
| Client retry POST khi đổi version | Duplicate business effect | Stable business ID, no double commit |
| PSP timeout | Outcome unknown | Không đổi version để thu lần hai |
| V2 service crash sau DB commit | Caller retry | Idempotency/outcome status chính xác |
| Job v1 còn chạy khi deploy v2 | Status endpoint mất | Job/status tương thích |
| Webhook v1 subscriber offline | Producer thay schema | Giữ schema v1 và retry đúng |
| Consumer nhận cả event v1/v2 | Ghi ledger trùng | Logical event/business dedupe |
| V1 security policy cũ | Bypass auth bằng downgrade | Cả hai version kiểm tra quyền |
| V2 nhiều request nặng | V1 bị starvation | Weighted quota/bulkhead |
| Rút ngắn cache TTL/quota | SLO cũ bị ảnh hưởng | Contract/metrics theo version |
| Rollback sau v2 writes | Data v1 không đọc được | Canary rollback plan thực tế |

### Kịch bản lỗi cần tập trung

- Response mất sau một `POST` commit, client upgrade giữa hai attempts.
- Same resource được sửa qua v1/v2 đồng thời.
- V1 client với ETag/cursor cũ vẫn đang hoạt động.
- Phiên bản SDK cũ chỉ parse enum v1.
- Token của đối tác được đổi scope trong lúc rollout.
- Partner gửi request v1 theo lịch cuối tháng.
- Job v1 hoàn tất sau thời điểm dự kiến sunset.
- Gateway route rolling update khiến một số node chưa biết version mới.

Mỗi test đo **HTTP outcome, business state, quyền, số effects và khả năng khôi phục**, không chỉ số lần trả 200.

## 37. Hướng dẫn triển khai một kế hoạch migration hoàn chỉnh

Một playbook cô đọng:

### Bước 1 — Định nghĩa v2 có giá trị thật

Viết rõ vấn đề v1 không giải quyết, những thay đổi cú pháp/ngữ nghĩa/hành vi và **lý do không thể thay đổi tương thích ngay trong v1**.

### Bước 2 — Giữ canonical domain invariants

Kiểm tra số tiền, tenant authorization, state machine, concurrency và business uniqueness ở shared domain; tránh hai phiên bản tính logic tài chính khác nhau.

### Bước 3 — Chuẩn bị API/data adapters

Triển khai routing rõ ràng, request validation v1/v2, response/error mapping, cache key, dual-read/dual-write/backfill nếu cần. Đảm bảo dữ liệu được ghi trong rollout còn đọc được theo phạm vi hỗ trợ.

### Bước 4 — Xuất bản contract artifacts

OpenAPI hai version, SDK selector, changelog, migration guide, sandbox fixtures, error code mapping, auth scopes và retry rules.

### Bước 5 — Kiểm thử theo ma trận

Old consumer/new provider, new consumer/old provider khi rollout yêu cầu, v1/v2 đồng thời sửa tài nguyên; chèn lỗi timeout, duplicate và external side effects.

### Bước 6 — Pilot có giới hạn

Chọn consumer tự nguyện, bật v2 cho những use case có thể rollback, giám sát latency, 4xx/5xx, auth denials, state divergence và support issues.

### Bước 7 — Migrate và xác minh

Chuyển theo nhóm/endpoint, xác nhận partner owner, quan sát **không còn lệ thuộc v1** trong các workflow hiếm và lưu bằng chứng.

### Bước 8 — Công bố lộ trình retirement

Thông báo version deprecated, sunset hợp lý, hỗ trợ chuyển đổi và cách API trả lỗi sau retirement. Không tự suy ngày ngừng từ một giai đoạn pilot thành công.

### Bước 9 — Contract hệ thống

Chỉ gỡ adapter/schema/feature flag và storage cũ khi retention, job, event và consumer obligations được giải quyết. Có runbook và observability trong thời gian sau ngừng v1.

## 38. Ma trận lựa chọn kiến trúc

| Tình huống | Lựa chọn ban đầu hợp lý | Cẩn trọng |
|---|---|---|
| V2 chỉ thêm response field tùy chọn | Có thể giữ cùng version sau test | Strict decoders và privacy |
| V2 đổi nghĩa `totalAmount` | Version/field mới, song song adapters | Không đổi v1 semantics |
| Mobile nâng cấp chậm | Overlap v1/v2 đủ dài | Offline requests, app releases |
| ERP có batch cuối tháng | Migration theo đối tác/use case | Đừng suy v1 hết dùng vì traffic tuần thấp |
| Cần đổi sync POST sang async job | Endpoint/contract mới rõ ràng | Status, idempotency, job retention |
| Đổi pagination offset sang cursor | Chạy song song endpoints/versions | Không replay cursor v1 qua v2 |
| Cần DB column mới | Expand/backfill/dual compatibility | Rollback-data-read compatibility |
| Có webhook version riêng | Version per subscription/payload | Event identity, duplicate deliveries |
| Sửa lỗ hổng tenant isolation | Sửa trên cả versions ngay | Không lấy compatibility làm lý do giữ bug |
| Muốn thử v2 với traffic thực | Pilot opt-in / safe read shadow | Không shadow write side effects |
| V1 cần ngừng do chi phí | Retirement policy và migration support | Nghĩa vụ consumer/jobs/events |
| Dữ liệu v2 không v1-readable | Hạn chế rollback hoặc thêm adapter | Không hứa rollback trong mọi trường hợp |

## 39. Những anti-pattern cần tránh

| Anti-pattern | Vì sao sai | Thay bằng |
|---|---|---|
| Đổi behavior v1 tại chỗ vì đã có v2 | Client cũ vẫn hỏng | V1 adapter giữ contract cũ |
| Dùng cùng serializer mới cho mọi version | V1 nhận schema v2 | Version-specific representations |
| Copy toàn bộ domain logic sang v2 | Dễ divergence nghiệp vụ/quyền | Chia sẻ invariants, tách adapters |
| API version = database riêng mặc định | Chi phí đồng bộ/đối soát lớn | Canonical model khi thích hợp |
| Rollout ngẫu nhiên v1 traffic sang v2 body | Phá client theo xác suất | Consumer opt-in vào v2 |
| Redirect mọi POST v1→v2 | Đổi schema, fingerprint, effect | Migration rõ / adapter an toàn |
| Shadow production payments | Double charge | Safe read shadow hoặc sandbox |
| Chỉ test v2 với client mới | Bỏ sót v1 và rollout hỗn hợp | Compatibility matrix |
| Bump `/v2` rồi bỏ idempotency cũ | Double effect khi retry | Business operation identity |
| Dùng một strong ETag cho hai JSON khác bytes | Sai semantics representation validator | ETag theo representation, domain revision riêng |
| Cache header-versioned API mà quên Vary | Trộn v1/v2 | Cache key/Vary đúng |
| Chỉ phân quyền v2, nới v1 | Downgrade bypass | Authz nhất quán, fix security |
| Xóa v1 DB columns khi còn workers cũ | Mất khả năng rollback | Expand-migrate-contract |
| V1 traffic thấp nghĩa là đã không ai dùng | Month-end/offline clients còn | Owner verification và full cycles |
| Chỉ đo HTTP status, không đo effects | Không thấy double payment | Domain/operation metrics |
| Chỉ công bố deprecation trong OpenAPI | Partner không tự cập nhật | Notices, docs, support |
| Ngừng v1 trước khi jobs cũ hết retention | Client không poll/download được | Job lifecycle obligations |
| Dùng v2 webhook và cấp event ID mới khi retry | Consumer dedupe hỏng | Stable logical event identity |
| Hứa rollback mọi thứ bằng feature flag | External effects/dữ liệu đã commit | Rollback plan theo state |
| Duy trì lỗ hổng vì compatibility | Tiếp tục vi phạm bảo mật | Sửa an toàn có kiểm soát |

## 40. Bài tập tình huống

Giả sử API đơn hàng đang chạy v1 và mới phát v2. V1 trả `totalAmount` là số tiền sau giảm giá; v2 trả `pricing.payableMinor`. Có mobile clients, ERP đối tác chạy batch cuối tháng và webhook subscribers dùng schema 1.0. Domain dữ liệu chung, payment dùng business operation ID để chống trùng.

**Câu 1.** Nếu v2 đổi cách tính tổng tiền, có thể sửa `totalAmount` của v1 thành tổng trước giảm giá để “dùng chung code” không?

**Câu 2.** Vì sao chạy `/v1` và `/v2` trên cùng server vẫn được xem là chạy song song phiên bản?

**Câu 3.** Gateway tự chuyển ngẫu nhiên 10% request `/v1/orders` sang representation v2. Đây có phải contract canary an toàn không?

**Câu 4.** API version đặt ở header `API-Version`. CDN cache chỉ theo path. Rủi ro là gì, cần làm gì?

**Câu 5.** V2 thêm trạng thái `on_hold` mà SDK v1 chỉ biết ba enum cũ. Rủi ro gì khi client v1 đọc dữ liệu v2 đã ghi?

**Câu 6.** V1 dùng offset pagination, v2 dùng cursor. Có nên cho client lấy `nextCursor` v2 rồi truyền trực tiếp thành `page` v1 không?

**Câu 7.** Client POST thanh toán v1 bị timeout rồi upgrade app lên v2. Có được tạo `Idempotency-Key` mới và gửi v2 POST ngay không?

**Câu 8.** Một partner đã dùng v2 GET mỗi ngày nhưng vẫn dùng v1 API cho báo cáo cuối tháng. Có thể đánh dấu migrated hoàn toàn không?

**Câu 9.** Đội backend muốn xóa cột `total_amount` ngay sau khi deploy v2. Cần kiểm tra điều gì?

**Câu 10.** V2 mới chỉ được test 200 OK. Tại sao điều đó không chứng minh compatibility?

**Câu 11.** Một webhook event `evt_71` gửi schema 1.0 cho subscriber A và schema 2.0 cho B. Có nên tạo hai domain events với hai business effects không?

**Câu 12.** Worker relay retry webhook schema 1.0 sau timeout. Event ID và delivery attempt ID phải xử lý thế nào?

**Câu 13.** Job v1 tạo ngày trước rollout, nhưng chỉ hoàn tất sau khi đã bật v2. Điều gì phải được bảo vệ?

**Câu 14.** V2 dùng token scope mới. Có nên bỏ resource authorization trên v1 để partner cũ không bị lỗi?

**Câu 15.** Một số user được chuyển sang v2, p99 latency của v1 tăng mạnh vì cùng DB quá tải. Có thể coi rollout v2 thành công không?

**Câu 16.** Shadow traffic sao chép POST refund thật từ v1 sang v2. Nguy cơ là gì và thay thế ra sao?

**Câu 17.** V2 trả `202 Accepted`/job URI, v1 trả `201 Created`/order URI. Client cũ có thể dùng chung code parse mà không migration không?

**Câu 18.** Đã hết một tuần không có traffic v1. Có nên sunset ngay?

**Câu 19.** V1 trả `201`, v2 trả `202`, cả hai cùng commit một full capture theo payment intent. Tầng nào cần bảo vệ tính duy nhất?

**Câu 20.** Có một flag để chuyển lại URL về v1 sau v2 pilot, nhưng v2 đã ghi state `on_hold` mà v1 không hiểu. Vì sao rollback có thể thất bại?

**Câu 21.** Server muốn trả `426 Upgrade Required` cho mọi client v1 vì “phải nâng cấp API”. Có phù hợp ngữ nghĩa HTTP thông thường không?

**Câu 22.** V1 bị lỗ hổng đọc xuyên tenant. Việc sửa v1 làm một client cũ từng khai thác lỗi nhận 404. Có phải giữ lỗi để đảm bảo backward compatibility không?

### Đáp án và giải thích

1. **Không.** V1 còn cam kết `totalAmount` là payable. Dùng canonical domain values rồi serialize riêng; thay nghĩa sẽ phá client cũ dù JSON schema giống.
2. **Vì chạy song song là phục vụ đồng thời hai contract**, không phải bắt buộc hai process/DB. Một binary có thể chứa hai adapters.
3. **Không.** Client yêu cầu v1 mà nhận representation v2 sẽ hỏng ngẫu nhiên. Contract canary cần opt-in hoặc giữ response đúng requested contract.
4. **Rò/mix response phiên bản**. Cần cache key tính version/`Vary: API-Version` và kiểm soát auth/tenant; với dữ liệu riêng có thể không shared-cache.
5. **Strict decoder/switch có thể lỗi hoặc hiểu sai**, thậm chí ghi đè trạng thái. Cần compatibility mapping hoặc chặn feature incompatible cho đến khi v1 rời đi.
6. **Không.** Offset và cursor có semantics riêng; cần client đổi pagination logic theo migration guide.
7. **Không nên.** Outcome chưa rõ. Giữ operation identity, đối soát, retry theo contract ban đầu hoặc dùng đường chuyển đổi được thiết kế; key mới có thể tạo double effect.
8. **Không.** Đối tác còn workflow v1 cần hỗ trợ. Migration trạng thái theo endpoint/use case, không chỉ daily traffic.
9. Kiểm tra instances/workers v1, dual-write, backfill, ability to rollback, job retention và database readers cũ.
10. Còn 4xx/5xx, error schema, retry, idempotency, auth, concurrent updates, caching, event/webhook và tình huống client v1.
11. **Không.** Một occurrence nghiệp vụ có thể có nhiều representations/deliveries. Giữ logical identity và dedupe theo contract; không tạo hai effects.
12. **Giữ event ID** qua retry; delivery ID/timestamp/signature có thể khác theo attempt. Inbox dedupe theo event identity.
13. V1 status URI, job semantics, result retention, auth và event schema phải còn đúng theo cam kết cho đến khi job kết thúc/retention hết.
14. **Không.** Authz resource phải bảo vệ cả hai versions; migration token/scope có lộ trình, không mở đường downgrade.
15. **Không.** V2 cần đạt SLO mà không làm v1 mất SLO; shared DB capacity, quota/bulkhead, rate budgets phải được đo.
16. Có thể **double refund/payment**, một side effect không đảo ngược bằng HTTP response. Chỉ shadow safe reads/dry-run isolated; thử writes trong sandbox hoặc pilot thật có kiểm soát.
17. **Không.** Sync/async, Location, resource lifecycle và success semantics khác; cần client/SDK migration.
18. **Không đủ căn cứ.** Cần kiểm tra batch cuối tháng, mobile offline, owner confirmation, contractual notice, pending jobs/webhooks và support policy.
19. **Domain/business operation layer** phải enforce uniqueness xuyên versions; request idempotency từng endpoint không đủ.
20. Flag chỉ rollback **traffic**, không đảo ngược dữ liệu đã ghi. Cần forward-read/rollback-read strategy, migrate data hoặc giữ v2 support.
21. **Thông thường không.** `426` dành cho yêu cầu nâng cấp giao thức HTTP, không phải generic REST major version migration. Dùng retirement policy/error thích hợp.
22. **Không.** Hành vi không an toàn không phải nghĩa vụ tương thích. Sửa trên các version còn hỗ trợ và quản lý thông báo/rủi ro.

## 41. Checklist trước khi cho v1 và v2 chạy song song

- [ ] Có lý do rõ ràng vì sao v2 cần thay contract, không chỉ đổi tên URL.
- [ ] Có inventory consumer/owner, mobile/offline, partner, webhook, batch/job và lịch dùng hiếm.
- [ ] Đã chọn URI/header/media-type versioning và quy tắc unknown/missing version rõ.
- [ ] Gateway không route v1 sang representation v2 trái contract.
- [ ] V1 và v2 được mô tả bằng OpenAPI/SDK/examples, bao gồm error/retry/behavior.
- [ ] Hai adapters giữ semantics cũ/mới trong khi chia sẻ domain invariants đúng.
- [ ] Canonical data model có chiến lược expand–migrate–contract/backfill/dual-write/rollback.
- [ ] Đã test v1 đọc dữ liệu v2 ghi và v2 đọc dữ liệu v1 ghi, với edge states.
- [ ] Có chiến lược cho enum mới, null/default, tiền/đơn vị, timezone, sort và cursor.
- [ ] Auth, scope, tenant isolation và field authorization được kiểm tra trên cả hai versions.
- [ ] Không thể bypass quyền/quota bằng downgrade hoặc gọi cả v1/v2.
- [ ] Idempotency, business operation IDs và effect uniqueness xuyên version được bảo vệ.
- [ ] Cả hai versions xử lý `If-Match`/concurrency trên resource canonical đúng cách.
- [ ] Cache keys, `Vary` và ETag theo representation được kiểm tra; tránh shared-cache dữ liệu nhạy cảm.
- [ ] Webhook subscriptions/event schema version được migrate độc lập khi cần, giữ event ID qua retry.
- [ ] Jobs được tạo bởi v1 còn status/result download cho đến khi hết nghĩa vụ retention.
- [ ] Đã có contract tests cho cú pháp, ngữ nghĩa, hành vi và các cặp consumer/provider hỗn hợp.
- [ ] Có sandbox, SDK selector, migration guide và hỗ trợ đối tác.
- [ ] Contract canary chỉ áp cho consumers opt-in; không mirror production writes có side effect.
- [ ] Có metric traffic, active clients, use cases, latency/errors, effects, jobs và webhook schemas theo version.
- [ ] Đã xác định cách traffic rollback khác state rollback; không hứa đảo ngược effect ngoài.
- [ ] Deprecation, Sunset, notices, lộ trình nghỉ v1 và hành vi sau retirement được công bố.
- [ ] Không rút v1 chỉ vì traffic ngắn hạn bằng 0; đã xét scheduled/offline consumers.
- [ ] Đã có go/no-go criteria, người chịu trách nhiệm và runbook ứng phó sự cố.

**Kết luận:** **Chạy song song API v1/v2 là cách quản lý sự thay đổi có kiểm soát, không phải nhân đôi mã nguồn rồi mong client tự chuyển.** Các consumer cũ vẫn phải nhận hợp đồng được hỗ trợ; consumer mới cần đường opt-in, tài liệu, SDK, sandbox và công cụ đối soát rõ ràng. Bên dưới, các phiên bản phải dùng **bất biến nghiệp vụ và dữ liệu nhất quán**, bảo vệ xác thực/phân quyền, idempotency, retry, caching, job và webhook xuyên vòng đời. Quá trình **expand → migrate → contract** chỉ hoàn tất khi có bằng chứng rằng những consumer cần hỗ trợ đã chuyển đổi, tài nguyên cũ không còn nghĩa vụ và kế hoạch retirement/rollback đã được kiểm chứng. Nhờ vậy, API có thể đổi mới mà không làm gián đoạn các hệ thống đang phụ thuộc vào nó.
