# Xây dựng ma trận kiểm thử theo operation và hành vi được cam kết

## 1. Một API trả đúng JSON nhưng vẫn vi phạm hợp đồng như thế nào?

Một nhóm phát triển triển khai `POST /v1/orders`. Bài kiểm thử hiện tại chỉ gửi một request hợp lệ, thấy `201 Created` rồi kết luận endpoint hoạt động. Trong môi trường thực:

- Client retry sau khi mất response khiến **hai đơn hàng** được tạo từ cùng một ý định.
- Request tham chiếu sản phẩm của tenant khác nhưng vẫn được xử lý.
- Thiếu `currency` được hệ thống thay bằng đơn vị mặc định không phù hợp.
- Đơn tạo thành công nhưng `Location` trỏ tới một URL chưa truy cập được.
- Một request bị từ chối với `500` thay vì lỗi validation có cấu trúc như hợp đồng.

Tất cả đều là vấn đề **hành vi quan sát được**; nhiều lỗi không thể bị phát hiện bằng bài test “JSON parse được” hoặc “status thuộc nhóm 2xx”.

Đối với mô-đun `INTEGRATION_API_FUNDAMENTALS` — học thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request-response, dữ liệu và HTTP đến lỗi, phiên bản và khả năng tương thích — một hệ thống kiểm thử cần trả lời:

> **Mỗi operation đã cam kết điều gì, trong những điều kiện nào, và bài kiểm thử nào chứng minh điều đó từ góc nhìn consumer?**

Chương **Kiểm thử hợp đồng và đánh giá chất lượng thiết kế** sử dụng **ma trận kiểm thử theo operation và hành vi được cam kết** để chuyển những lời hứa trong API contract thành **case có định danh, dữ liệu đầu vào, kết quả dự kiến, cơ chế kiểm chứng và mức ưu tiên**.

### 1.1. Một ma trận kiểm thử tốt không phải chỉ là danh sách endpoint

Một bảng như sau là quá mỏng:

| Endpoint | Kết quả |
| --- | --- |
| `GET /orders` | PASS |
| `POST /orders` | PASS |
| `PATCH /orders/{id}` | PASS |

Nó không nói được `POST` đã được thử khi trùng idempotency key chưa, `GET` có bị lộ dữ liệu giữa tenant không, hay `PATCH` có bảo vệ lost update không.

Ma trận có giá trị cần nêu **operation + trường hợp/điều kiện + cam kết + assertion + bằng chứng**. Từ đó có thể kiểm tra những thay đổi của provider có phá consumer dù schema không đổi hay không.

### 1.2. Phạm vi của bài

Bài hướng dẫn:

1. Trích xuất lời hứa từ HTTP contract, schema, quy tắc nghiệp vụ và tiêu chí độ tin cậy.
2. Chia operation thành các **nhóm hành vi kiểm được**, gồm thành công, biên, lỗi, phân quyền, concurrency và recovery.
3. Xây dựng **ma trận có truy vết** giữa requirement, operation và test case.
4. Chọn test data, cách thiết lập/khôi phục môi trường và oracle đánh giá.
5. Tổ chức test ở nhiều cấp (schema, provider, consumer, integration, end-to-end) mà không nhầm phạm vi bảo đảm.
6. Dùng ma trận làm **release gate** khi thay đổi hợp đồng.

Những mã lỗi, endpoint và schema trong bài là **một API giả định nhất quán để học cách thiết kế test**, không phải quy tắc bắt buộc cho mọi hệ thống.

## 2. Định nghĩa chính xác: operation, behavior và test oracle

### 2.1. Operation là một đơn vị giao tiếp có điều kiện

Trong HTTP API, operation thường được nhận diện bởi **HTTP method + path template**, chẳng hạn:

- `GET /v1/orders/{orderId}`: đọc representation của một đơn.
- `POST /v1/orders`: yêu cầu tạo đơn.
- `PATCH /v1/orders/{orderId}`: cập nhật một phần theo contract.
- `GET /v1/orders`: truy vấn collection.
- `POST /v1/exports`: yêu cầu một tác vụ xuất dữ liệu bất đồng bộ.

Nhưng contract không chỉ nằm ở method/path. Với một operation, **request headers, media type, token scope, query, body, điều kiện trạng thái và thời gian** đều có thể làm thay đổi hành vi.

Một webhook gửi từ provider tới receiver là một **operation ở ranh giới hệ thống khác**, cần kiểm thử sender contract, signing input, khả năng giao lặp và ACK theo đúng chiều.

### 2.2. Hành vi được cam kết là điều consumer có quyền dựa vào

Ví dụ với `GET /v1/orders/{id}`:

| Cam kết | Cách quan sát |
| --- | --- |
| Đơn tồn tại và caller có quyền | `200`, JSON đúng schema, đúng order ID |
| Đơn không tồn tại trong phạm vi được phép tra cứu | `404` theo chính sách |
| Caller không đủ quyền | Không trả nội dung; `403` hoặc `404` che giấu theo contract |
| Field số tiền | Số nguyên đơn vị tiền nhỏ, `currency` phù hợp |
| Conditional GET | Khi `If-None-Match` khớp, `304` theo semantics HTTP |
| Lỗi nguồn bắt buộc | Không trả body giả thành một đơn hợp lệ |
| Dữ liệu riêng | Không bị shared cache chuyển sang principal/tenant khác |

Những điều này mới là **đầu vào của ma trận**, không chỉ các câu “GET hoạt động” hay “POST hoạt động”.

### 2.3. Test oracle: làm sao biết kết quả đúng?

**Test oracle** là quy tắc hoặc nguồn dùng để quyết định kết quả quan sát có đạt yêu cầu hay không. Ví dụ:

- **HTTP oracle:** status, header, content type, response schema.
- **Schema oracle:** required/optional, kiểu, giới hạn, định dạng, enum.
- **Business oracle:** tổng tiền được tính theo giá và quy tắc nguồn có thẩm quyền.
- **Security oracle:** chỉ nhận dữ liệu đúng phạm vi quyền.
- **State oracle:** sau `201` đơn tồn tại đúng trạng thái; sau `412` dữ liệu không đổi.
- **Temporal oracle:** retry trong phạm vi idempotency không tạo tác dụng phụ lần hai.
- **Consumer oracle:** một client còn được hỗ trợ vẫn xử lý được response mới mà không hiểu sai.

Nếu test chỉ kiểm tra HTTP `200` mà không xác nhận **giá trị, nguồn và quyền** của body, oracle chưa đủ để chứng minh contract.

### 2.4. Phân biệt hợp đồng công bố và hành vi tình cờ của implementation

Một client có thể đang dựa vào thứ tự field JSON hoặc message lỗi bằng tiếng Việt, dù hợp đồng không hứa hai chi tiết đó. Kiểm thử cần:

1. Xác định những điều **được công bố** trong contract.
2. Ghi nhận những hành vi consumer **thực tế đang phụ thuộc** để đánh giá rủi ro migration.
3. Không mặc định đưa toàn bộ hành vi tình cờ thành “bảo đảm vĩnh viễn”.
4. Khi thay đổi một hành vi ngoài contract nhưng đang có consumer phụ thuộc, lên kế hoạch tương thích hoặc thông báo thay đổi.

**Ma trận vừa chứng minh lời hứa, vừa giúp phát hiện những giả định ẩn** có thể gây sự cố khi API tiến hóa.

## 3. Ví dụ xuyên suốt: Orders API và bộ cam kết tối thiểu

Để không dựng case rời rạc, giả sử một nền tảng tích hợp có Orders API cho đối tác bán hàng. Các thông tin dưới đây là **contract giả định cho bài học**.

### 3.1. Operation inventory

| ID | Operation | Mục đích | Cam kết đáng kiểm tra |
| --- | --- | --- | --- |
| OP-01 | `GET /v1/orders/{orderId}` | Đọc một đơn | Quyền, representation, ETag và not found |
| OP-02 | `POST /v1/orders` | Tạo đơn | Validation, `201`, Location, idempotency và không tạo trùng |
| OP-03 | `PATCH /v1/orders/{orderId}` | Cập nhật ghi chú của đơn | `If-Match`, `412`, quyền, partial update |
| OP-04 | `GET /v1/orders` | Lọc/sắp xếp/phân trang | Filter semantics, cursor, isolation, empty result |
| OP-05 | `POST /v1/exports` | Tiếp nhận tác vụ xuất CSV | `202`, durable accept, trạng thái và quyền |
| OP-06 | `GET /v1/operations/{operationId}` | Theo dõi tác vụ | Lifecycle, retention, quyền và terminal result |
| EV-01 | `POST /integrations/order-events` | Webhook inbound từ provider | Chữ ký, timestamp, dedup, authorization, ACK |

### 3.2. Cam kết chung của hợp đồng giả định

- Mọi endpoint người dùng yêu cầu **HTTPS** và token hợp lệ; token có phạm vi tenant và scope.
- `orderId` là chuỗi opaque; không suy ID liên tục hay vị trí tenant từ ký tự trong ID.
- Số tiền dùng `totalAmountMinor` là **integer không âm** cùng `currency` được hỗ trợ.
- Không có giá trị mặc định cho trường mà thiếu nó sẽ tạo quyết định nghiệp vụ sai.
- JSON request/response phải theo media type và schema từng operation.
- Error có cấu trúc `application/problem+json` với `type`, `title`, `status` và extension `code` theo API giả định.
- `POST /v1/orders` hỗ trợ `Idempotency-Key` theo phạm vi tenant + operation + key trong thời hạn được công bố, ví dụ 24 giờ.
- `PATCH` yêu cầu strong ETag trong `If-Match` để ngăn lost update theo policy.
- `GET /v1/orders` dùng cursor opaque gắn với filter/sort; thứ tự có tie-breaker ổn định theo ID.
- Tác vụ export `202` chỉ được trả **sau khi yêu cầu được tiếp nhận bền vững**.
- Webhook có thể được gửi **ít nhất một lần**, do đó receiver phải chống xử lý lặp.

Con số **24 giờ** và các quy ước operation là **giả định dạy học**, không phải chuẩn chung cho API idempotency.

### 3.3. Một response ví dụ

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "order-5831-v7"

{
  "id": "ORD-5831",
  "status": "CONFIRMED",
  "currency": "VND",
  "totalAmountMinor": 850000,
  "items": [
    {"sku": "SKU-01", "quantity": 2, "unitPriceMinor": 425000}
  ],
  "note": "Giao giờ hành chính"
}
```

Test không chỉ so chuỗi JSON với fixture. Nó có thể phải kiểm chứng bất biến **tổng tiền tương ứng với đơn giá và số lượng**, chính sách chiết khấu/thuế nếu có, đúng tenant và ETag đại diện cho phiên bản phù hợp.

### 3.4. Giới hạn bộ ví dụ

Vì bài tập trung **cách dựng ma trận**, ví dụ không giả định đã có mọi dịch vụ thật, database schema hay bộ quy tắc thuế/vận chuyển chi tiết. Những phép tính và response bên dưới cần điều chỉnh theo **contract cụ thể của API thực** trước khi dùng làm test sản xuất.

## 4. Các chiều cần xét trong ma trận

### 4.1. Nhóm chiều kiểm thử

| Chiều | Câu hỏi | Dữ liệu ví dụ |
| --- | --- | --- |
| **Operation** | Method/path/event nào? | `POST /v1/orders` |
| **Đầu vào** | Hợp lệ, thiếu, sai kiểu, giá trị biên? | `quantity=0`, `quantity=1` |
| **Trạng thái tài nguyên** | Đang tồn tại, đã xóa, đã khóa, đã xử lý? | `DRAFT`, `CONFIRMED`, `CANCELLED` |
| **Danh tính/quyền** | Ai gọi và có quyền gì? | Owner, tenant khác, token thiếu scope |
| **HTTP semantics** | Status, header, media type, conditional request? | `201`, `Location`, `412` |
| **Dữ liệu output** | Shape và ngữ nghĩa có đúng không? | `totalAmountMinor`, currency |
| **Thời gian** | Timeout, TTL, retry, rate limit? | Trễ response sau commit |
| **Tính đồng thời** | Hai request song song ảnh hưởng gì? | Hai PATCH cùng ETag |
| **Phụ thuộc** | Database, payment, inventory, queue lỗi? | Queue không thể commit |
| **Phiên bản** | Client cũ/provider mới có hiểu không? | Enum mới, response field mới |
| **Bảo mật** | Có lộ dữ liệu, bypass auth, injection? | Tenant A đọc order B |
| **Quan sát** | Có log/metric/tracing và dấu hiệu vi phạm? | Duplicate side effects count |

Không nhân mọi giá trị của mọi chiều để tạo hàng triệu test. Cần lựa chọn dựa trên **contract, ranh giới nguy hiểm và khả năng xảy ra**, sử dụng equivalence partition, boundary value, pairwise khi hữu ích và risk-based prioritization.

### 4.2. Tổ hợp “operation × behavior” là trục chính

```mermaid
flowchart LR
    A["Operation inventory"] --> M["Ma trận kiểm thử"]
    B["Observable contract promises"] --> M
    C["Risk / boundary / state"] --> M
    D["Consumer assumptions"] --> M
    M --> E["Case ID + precondition + input"]
    E --> F["HTTP + state + security assertions"]
    F --> G["CI evidence + owner + release decision"]
```

Trục chính vẫn là **một operation trong một kịch bản có thể quan sát**. Các chiều bảo mật, consistency hoặc phiên bản là cách **chia kịch bản**, không phải một lý do để bỏ test operation cụ thể.

### 4.3. Chọn equivalence class và giá trị biên

Với `quantity` là integer trong khoảng `[1, 99]`:

| Lớp giá trị | Giá trị đại diện | Kỳ vọng |
| --- | --- | --- |
| Ngay dưới min | `0` | Lỗi validation |
| Min | `1` | Có thể hợp lệ nếu các điều kiện khác đúng |
| Giữa khoảng | `10` | Hợp lệ |
| Max | `99` | Hợp lệ |
| Ngay trên max | `100` | Lỗi validation |
| Sai kiểu | `"2"`, `1.5`, `null` | Theo policy schema, thường từ chối |
| Thiếu trường | Không có `quantity` | Nếu required, từ chối |

**Những con số này là giả định của ví dụ.** Một API khác có max khác, chấp nhận số thập phân hoặc có quy tắc thiếu trường riêng; test phải bám đúng contract thay vì copy bảng.

### 4.4. Kiểm thử nhiều chiều theo rủi ro

Ví dụ `POST` cùng lúc có:

- Tenant B cố dùng `orderId` của tenant A.
- Dùng lại idempotency key nhưng payload khác.
- Queue/downstream timeout sau khi một phần thao tác đã xảy ra.

Ba điều kiện có thể tương tác, nhưng không cần kiểm thử **mọi** tổ hợp input x role x status x dependency. Ưu tiên các tổ hợp có thể dẫn tới **lộ dữ liệu, thu tiền/tạo đơn trùng, sai quyền hoặc mất tính toàn vẹn**. Với phần rủi ro thấp, dùng pairwise/fixtures tối thiểu để cân đối chi phí.

## 5. Thiết kế một hàng ma trận có thể thực thi

### 5.1. Bộ cột nên có

| Cột | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Case ID** | Định danh ổn định để tìm trong CI/issue | `ORD-CREATE-007` |
| **Operation** | Method + path/event type | `POST /v1/orders` |
| **Contract reference** | Requirement/schema clause cần chứng minh | `ORD-CREATE-IDEMP-01` |
| **Scenario/intent** | Điều kiện thực tế cần kiểm | Retry cùng ý định sau mất response |
| **Preconditions** | Dữ liệu/role/dependency state | Đã có commit của lần đầu, response bị mất |
| **Input/action** | Request/chuỗi thao tác | POST lần hai cùng key và payload |
| **Expected HTTP** | Status/header/body | Kết quả replay theo contract |
| **Expected state/side effects** | Bất biến nghiệp vụ | Chỉ một order được tạo |
| **Oracle/evidence** | Dựa vào đâu để assert | DB query + request trace + CI artifact |
| **Priority** | P0/P1/P2 theo hậu quả | P0 |
| **Automation layer** | Schema/contract/integration/E2E | Integration + fault injection |
| **Owner/status** | Ai duy trì và kết quả gần nhất | API team / automated |

Ma trận có thể quản lý trong test repository, hệ thống quản lý ca kiểm thử hoặc bảng theo dõi. Không bắt buộc mọi nhóm dùng cùng cột, nhưng **thiếu expected state và oracle** là lỗi phổ biến khiến test trông đầy đủ mà không bảo vệ nghiệp vụ.

### 5.2. Ví dụ một hàng có thể kiểm chứng

| Case ID | Contract | Preconditions | Action | Expected result | Verification |
| --- | --- | --- | --- | --- | --- |
| `ORD-CREATE-007` | Idempotency của POST | Lần đầu commit; response mất | Retry cùng key và body | Không tạo đơn thứ hai, replay theo hợp đồng | Số order logic = 1; DB/outbox/response được đối chiếu |

Một case chưa hoàn chỉnh nếu chỉ ghi “POST lần hai trả 200”. API có thể trả `200` nhưng vẫn tạo **hai bản ghi**. Cần oracle đối với state và side effects.

### 5.3. Thiết lập tiền điều kiện rõ ràng

Đừng viết “có sẵn một đơn hợp lệ” mà không nói:

- Đơn thuộc tenant nào?
- Trạng thái hiện tại và version ETag là gì?
- Có tác vụ thanh toán hoặc shipment ngoài hệ thống chưa?
- Test chạy bằng danh tính nào?
- Cần giả lập upstream healthy/timeout hay commit rồi mất response?
- Kết quả DB/outbox có thể đo/đối soát bằng cách nào?

**Fixture phải đủ xác định để tái hiện**, nhưng không cần copy toàn bộ database production vào bài test.

## 6. Ma trận tổng quan theo operation trước khi đi sâu từng case

### 6.1. Mức độ bao phủ ban đầu

| Behavior group | OP-01 GET detail | OP-02 POST create | OP-03 PATCH | OP-04 GET list | OP-05/06 Async | EV-01 Webhook |
| --- | --- | --- | --- | --- | --- | --- |
| Happy path | Có | Có | Có | Có | Có | Có |
| Schema/type/format | Response | Request/response | Patch body | Filter/response | Job/result | Envelope |
| Missing/not found | `404` | Referenced resource | `404` | Empty list | Operation `404` | Resource thiếu |
| Authentication/authorization | Có | Có | Có | Có | Có | Chữ ký + sender rights |
| Conflict/concurrency | ETag read | Idempotency | `If-Match`/`412` | Snapshot/cursor | Job state race | Dedup/ordering |
| Dependency failure | Required read fails | Commit uncertain | Update fails | Search unavailable | Queue failure | Inbox failure |
| Retry/timeout | Conditional GET | Duplicate POST | Lost ACK | Cursor expiry | Poll/retry | At-least-once |
| Performance/limits | Cache | Rate/body | Contention | Page size | Queue backlog | Burst deliveries |
| Backward compatibility | Response enum | Required fields | Preconditions | Sort/cursor | State names | Event schema |

Đây là **bản heatmap có/không**, không phải bằng chứng test đã PASS. Bản chi tiết ở các phần sau cần có **test ID và expected assertions cụ thể**. Khi một ô `N/A`, phải ghi tại sao (ví dụ POST không dùng ETag theo contract), tránh coi N/A là “chưa kịp viết test”.

### 6.2. Đặt ưu tiên dựa trên hậu quả

Một quy ước phù hợp để lập kế hoạch:

- **P0 — an toàn dữ liệu và hợp đồng cốt lõi:** truy cập chéo tenant, duplicate payment/order, mất cập nhật, xử lý sai trạng thái, báo `202` khi job chưa lưu.
- **P1 — tương thích và độ tin cậy:** giới hạn input, error mapping, pagination, retry/backoff, cache freshness được cam kết.
- **P2 — trải nghiệm và kiểm tra mở rộng:** thông báo dễ hiểu, trường metadata bổ sung, performance không thiết yếu.

Priority không thể chỉ suy từ HTTP method. Một `GET` trả dữ liệu cá nhân có thể P0; một `POST` gửi tín hiệu tùy chọn có thể P1 tùy hậu quả và contract.

## 7. Ma trận OP-01: GET chi tiết tài nguyên

### 7.1. Những hợp đồng cần chứng minh

`GET /v1/orders/{orderId}` không chỉ cần trả dữ liệu. Test phải xác minh:

1. Một caller được phép đọc nhận representation đúng.
2. Caller không được phép đọc **không thấy nội dung** của người khác.
3. Lỗi “không tồn tại” khác với lỗi nguồn dữ liệu không khả dụng.
4. Trường dữ liệu được biểu diễn bằng đúng kiểu/đơn vị.
5. Conditional GET tuân `ETag`/`If-None-Match` theo HTTP.
6. Response riêng tư không được đưa vào shared cache trái chính sách.

### 7.2. Ma trận chi tiết

| Case ID | Tiền điều kiện / đầu vào | HTTP và body mong đợi | Assertion bổ sung | Mức |
| --- | --- | --- | --- | --- |
| `GET-01` | Đơn tồn tại, owner có `orders:read` | `200` và JSON đúng schema | ID/status/amount khớp state nguồn | P0 |
| `GET-02` | `orderId` không tồn tại trong scope | `404` theo policy | Không tạo resource hay side effect | P1 |
| `GET-03` | Không có credential | `401` với challenge phù hợp auth scheme | Không trả PII | P0 |
| `GET-04` | Token sai/hết hạn | Lỗi xác thực theo contract | Không trả representation | P0 |
| `GET-05` | Token hợp lệ, thiếu scope | `403` hoặc `404` che giấu theo policy | Không lộ order fields | P0 |
| `GET-06` | Tenant B yêu cầu order của tenant A | Từ chối theo isolation policy | Không lộ existence/metadata ngoài policy | P0 |
| `GET-07` | Owner gửi `If-None-Match` khớp ETag | `304` không có representation body | Validator/quyền được áp dụng đúng | P1 |
| `GET-08` | `If-None-Match` cũ, resource đã đổi | `200` body mới + ETag mới | Không dùng snapshot cũ khi contract yêu cầu revalidation | P1 |
| `GET-09` | Order có `note=null` nếu được phép | `200`, null đúng schema/semantics | Không biến `null` thành chuỗi rỗng | P1 |
| `GET-10` | Order có nhiều items và tiền ở biên | `200`, kiểu và currency đúng | Tổng tiền theo quy tắc được công bố | P1 |
| `GET-11` | Nguồn order bắt buộc timeout | Lỗi tạm phù hợp, ví dụ `503` | Không tự trả `404` hoặc order giả | P0 |
| `GET-12` | Proxy/cache có response của tenant A | Tenant B không nhận body A | Phải test qua cache thật hoặc giả lập tương đương | P0 |
| `GET-13` | Field nhạy cảm chỉ admin được đọc | Body theo field-level policy | User thường không thấy field admin | P0 |
| `GET-14` | ETag yếu dùng `If-None-Match` | Revalidation đúng weak comparison | Không nhầm với `If-Match` cho write | P2 |

**Điểm quan trọng:** Không phải mọi API bắt buộc phải hỗ trợ ETag hoặc cho biết resource tồn tại theo cùng mã 403/404. Những case `GET-07`/`GET-08`/`GET-14` áp dụng vì **contract ví dụ đã cam kết conditional GET**. Khi triển khai thật, thay expected result theo hợp đồng đã công bố.

### 7.3. Ví dụ assert đầy đủ

```text
Given order ORD-5831 belongs to TENANT-A and is CONFIRMED
And request identity belongs to TENANT-A with orders:read
When GET /v1/orders/ORD-5831
Then HTTP status equals 200
And Content-Type is application/json
And response.id equals ORD-5831
And response.totalAmountMinor is integer >= 0
And response.currency equals VND
And ETag is present according to contract
And Cache-Control prevents unintended shared caching
And no field outside caller's projection is present
```

**Kiểm tra JSON body đơn độc không chứng minh response đã đi qua đúng authorization hoặc cache policy.** Test của GET thường cần nhiều oracle ở những lớp khác nhau.

## 8. Ma trận OP-02: POST tạo tài nguyên

### 8.1. Định nghĩa kết quả thành công trước khi viết test

Hợp đồng giả định:

- Request gửi JSON chứa `items`, `currency` và tham chiếu khách/đối tượng hợp lệ trong tenant.
- `Idempotency-Key` bắt buộc cho operation này.
- Khi tạo đồng bộ thành công, trả `201 Created` với `Location: /v1/orders/{id}`.
- Sau khi nhận `201`, order có thể được đọc theo quyền hợp lệ (cam kết read-after-create của bài).
- Không tạo hai order logic khi retry **cùng ý định, cùng key, cùng payload** trong khoảng bảo đảm.
- Nếu cùng key nhưng payload khác, trả lỗi xung đột theo contract, không âm thầm tạo một order khác.

### 8.2. Request mẫu

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: order-5831-attempt
Content-Type: application/json

{
  "currency": "VND",
  "items": [
    {"sku": "SKU-01", "quantity": 2}
  ]
}
```

Khi thành công:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ORD-5831
Cache-Control: no-store

{
  "id": "ORD-5831",
  "status": "CONFIRMED",
  "currency": "VND",
  "totalAmountMinor": 850000
}
```

`850000` là giá trị fixture giả định; test phải lấy giá/thuế/chiết khấu theo nguồn và quy tắc nghiệp vụ chứ không hard-code như một chân lý chung.

### 8.3. Ma trận chi tiết

| Case ID | Tiền điều kiện / hành động | HTTP kỳ vọng | Hậu điều kiện bắt buộc | Mức |
| --- | --- | --- | --- | --- |
| `POST-01` | Body hợp lệ, quyền tạo đủ | `201`, body + `Location` | Đúng một order, có thể GET theo contract | P0 |
| `POST-02` | Thiếu `items` required | Lỗi validation theo contract | Không tạo order | P1 |
| `POST-03` | `items=[]` nếu không được phép | Lỗi validation | Không tạo order | P1 |
| `POST-04` | `quantity=0` / âm | Lỗi validation có field path | Không trừ tồn kho | P1 |
| `POST-05` | `quantity` lớn hơn max | Lỗi validation | Không tạo order | P1 |
| `POST-06` | `quantity="2"` kiểu string | Lỗi schema theo policy | Không tự ép kiểu ngoài contract | P1 |
| `POST-07` | Currency không hỗ trợ | Lỗi validation | Không lấy default sai đơn vị | P1 |
| `POST-08` | SKU thuộc tenant khác / không được phép | Lỗi không tiết lộ tài nguyên ngoài quyền | Không tạo/order link chéo tenant | P0 |
| `POST-09` | Thiếu token hoặc scope tạo | `401`/`403` phù hợp | Không tạo order | P0 |
| `POST-10` | Thiếu `Idempotency-Key` | Lỗi theo hợp đồng | Không thực hiện ngoài chính sách | P1 |
| `POST-11` | Gửi cùng key/payload sau success | Replay result theo contract | Tổng số order logic vẫn bằng 1 | P0 |
| `POST-12` | Gửi cùng key với payload khác | Conflict/error theo contract | Không tạo order thứ hai | P0 |
| `POST-13` | Hai request đồng thời cùng key/payload | Kết quả nhất quán | Duy nhất một business operation | P0 |
| `POST-14` | Commit thành công nhưng response mất, client retry | Response/lookup đúng contract | Không tạo side effect trùng | P0 |
| `POST-15` | Downstream timeout trước khi biết kết quả | Lỗi/trạng thái chưa rõ theo contract | Không báo chắc chắn rollback khi không có bằng chứng | P0 |
| `POST-16` | Media type không hỗ trợ | `415` theo contract | Không tạo order | P1 |
| `POST-17` | Body vượt giới hạn đã công bố | `413` khi phù hợp | Không tiêu thụ bộ nhớ không giới hạn | P1 |
| `POST-18` | Rate limit vượt ngưỡng | `429`/retry guidance theo contract | Không phát side effects ngoài trạng thái được cam kết | P1 |
| `POST-19` | ID trả trong Location | Sau `201`, GET đúng order | Không trả Location trỏ sang tenant khác | P0 |
| `POST-20` | Timestamp/price thay đổi giữa kiểm tra và commit | Kết quả theo policy giao dịch | Không tính tiền/tồn kho dựa trên snapshot không được bảo vệ | P0 |

### 8.4. Một test idempotency cần quan sát dữ liệu thật

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Orders API
    participant D as Orders DB
    C->>A: POST order + Idempotency-Key K
    A->>D: Commit ORD-5831
    D-->>A: Success
    A--xC: Response bị mất
    C->>A: POST cùng key K và payload
    A->>D: Tra cứu kết quả ý định K
    D-->>A: ORD-5831 đã tạo
    A-->>C: Kết quả theo idempotency contract
    Note over C,D: Kiểm tra sau cùng: một order logic, một lần side effect
```

Không chỉ khẳng định **“request thứ hai trả 2xx”**. Một hệ thống có thể trả `200` nhưng đã tạo hai shipment, thanh toán hoặc email. Hãy dùng trạng thái nguồn, outbox, worker logs/metrics và định danh nghiệp vụ để xác minh hậu điều kiện.

### 8.5. Không có “exactly once” tự động chỉ nhờ HTTP

`Idempotency-Key`, transaction và unique constraint có thể cho những bảo đảm cụ thể trong phạm vi, thời hạn và nguồn lưu được định nghĩa. Nếu một downstream service không hỗ trợ idempotency, hoặc key hết hạn trước khi client retry, không thể tuyên bố **exactly-once end-to-end** chỉ vì controller có bộ nhớ key.

Ma trận phải chỉ rõ **phạm vi cam kết** và thử cả tình huống request/lệnh ghi bị mất response.

## 9. Ma trận OP-03: PATCH và cập nhật cạnh tranh

### 9.1. Phân biệt patch body với precondition

Hợp đồng giả định `PATCH /v1/orders/{id}` cho phép sửa `note` khi order chưa khóa, yêu cầu:

```http
PATCH /v1/orders/ORD-5831 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-5831-v7"

{"note":"Liên hệ trước khi giao"}
```

Server phải đánh giá **đúng media type/merge-patch semantics đã công bố**, quyền và ETag mạnh, rồi cập nhật trên phiên bản hiện tại nếu còn hợp lệ. Với JSON Merge Patch, `null` trong object có semantics xóa member theo định dạng, nên test cần phân biệt **xóa trường** với **gán null** nếu domain yêu cầu.

### 9.2. Ma trận chi tiết

| Case ID | Hành động | HTTP dự kiến | Bất biến / test oracle | Mức |
| --- | --- | --- | --- | --- |
| `PATCH-01` | Owner cập nhật note với ETag hiện hành | `200` hoặc `204` theo contract | Note mới, version thay đổi đúng |
| `PATCH-02` | Thiếu `If-Match` bắt buộc | `428 Precondition Required` theo policy | Không ghi thay đổi |
| `PATCH-03` | ETag không còn khớp | `412 Precondition Failed` | Không mất cập nhật của writer khác |
| `PATCH-04` | Weak ETag trong `If-Match` | Không thỏa strong comparison khi chỉ có weak tag | Không ghi nếu precondition sai |
| `PATCH-05` | Hai writer cùng ETag v7 | Một ghi thành công, ghi sau nhận conflict/precondition failure | Không lost update |
| `PATCH-06` | Caller thiếu quyền sửa | `403`/`404` theo policy | Không đổi note |
| `PATCH-07` | Tenant B sửa order tenant A | Từ chối theo policy | Không cross-tenant write |
| `PATCH-08` | Order đã khóa không cho sửa note | `409` hoặc mã domain tương ứng | Không đổi trạng thái |
| `PATCH-09` | Patch vào field không cho cập nhật | Validation/error theo contract | Không ghi field có quyền cao |
| `PATCH-10` | `note` quá dài | Validation có field path | Không có partial write |
| `PATCH-11` | Body malformed hoặc media type sai | `400`/`415` theo contract | Không đổi resource |
| `PATCH-12` | Patch nhiều field, một field không hợp lệ | Lỗi theo contract | Không áp dụng nửa chừng nếu cam kết atomic |
| `PATCH-13` | Response mất sau commit | Kết quả chưa rõ theo HTTP observation | GET/ETag và reconciliation không áp dụng lại trái nghĩa |
| `PATCH-14` | Có cache của GET order | Invalidation/freshness theo policy | Không trả bản stale ngoài cam kết |

### 9.3. Lịch hai request cạnh tranh

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Orders API
    participant D as Database
    A->>S: GET ORD-5831
    S-->>A: ETag v7
    B->>S: GET ORD-5831
    S-->>B: ETag v7
    A->>S: PATCH note A, If-Match v7
    S->>D: Atomic compare version v7 then update v8
    D-->>S: Updated
    S-->>A: 200/204 + ETag v8
    B->>S: PATCH note B, If-Match v7
    S->>D: Compare current v8 != v7
    D-->>S: Precondition fails
    S-->>B: 412
```

Nếu bài test chạy tuần tự hoàn toàn, nó chưa chứng minh code không gặp race trong transaction. Cần một test concurrency thực sự (hoặc điều khiển điểm tranh chấp một cách xác định) và assert trạng thái cuối.

### 9.4. Một thay đổi implementation có thể làm hỏng ma trận mà schema không đổi

Giả sử đội thay SQL có điều kiện theo version bằng quy trình “SELECT version, kiểm tra trong code, UPDATE không điều kiện”. Body response vẫn hợp lệ, nhưng hai request có thể đều đọc `v7` rồi ghi đè nhau. **Case PATCH-05** mới là hàng ma trận phát hiện sai hành vi.

## 10. Ma trận OP-04: collection queries và phân trang

### 10.1. Hợp đồng dữ liệu danh sách

Hợp đồng giả định:

```http
GET /v1/orders?status=CONFIRMED&limit=2&sort=createdAt_desc HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "data": [
    {"id":"ORD-5831","status":"CONFIRMED"},
    {"id":"ORD-5829","status":"CONFIRMED"}
  ],
  "nextCursor": "opaque-token-from-server",
  "hasMore": true
}
```

Client phải coi cursor là **opaque**. Server dùng sort ổn định với tie-breaker ID, và cursor gắn với các tham số filter/sort theo contract. Tài liệu phải nêu có bảo đảm snapshot hay chỉ phân trang trên tập dữ liệu có thể thay đổi.

### 10.2. Ma trận chi tiết

| Case ID | Scenario | Kỳ vọng | Mức |
| --- | --- | --- | --- |
| `LIST-01` | Không có filter, data tồn tại | `200`, cấu trúc `data/hasMore/nextCursor` hợp lệ | P1 |
| `LIST-02` | Filter `status=CONFIRMED` | Chỉ có record thỏa filter theo scope | P0 |
| `LIST-03` | Filter hợp lệ nhưng không có record | `200`, `data=[]`, không giả lỗi | P1 |
| `LIST-04` | Search/DB phụ thuộc lỗi | Lỗi tạm theo contract, không `data=[]` giả | P0 |
| `LIST-05` | `limit` dưới min/trên max | Validation hoặc cap theo policy công bố | P1 |
| `LIST-06` | Sort key không được hỗ trợ | Lỗi rõ; không cho sort field tùy ý | P1 |
| `LIST-07` | Nhiều record cùng `createdAt` | Tie-breaker ổn định, không rơi record do tie | P1 |
| `LIST-08` | Đọc trang 2 bằng cursor hợp lệ | Đúng filter/sort, không lặp record ngoài cam kết | P1 |
| `LIST-09` | Cursor bị sửa | `400` hoặc mã invalid cursor theo contract | P1 |
| `LIST-10` | Cursor hết hạn | Lỗi/tái khởi động theo contract, không trả kết quả ngẫu nhiên | P1 |
| `LIST-11` | Cursor sinh từ filter A dùng với filter B | Từ chối hoặc xử lý theo policy đã nêu | P1 |
| `LIST-12` | Tenant B dùng cursor của tenant A | Không truy cập dữ liệu A | P0 |
| `LIST-13` | Dataset có thêm/xóa khi phân trang | Đạt semantics snapshot/eventual mà contract công bố | P1 |
| `LIST-14` | Chuyển sang `hasMore=false` | `nextCursor` phù hợp hợp đồng, consumer dừng đúng | P1 |
| `LIST-15` | Thay default sort trong phiên bản mới | Consumer cũ không bị phá ngoài migration policy | P1 |
| `LIST-16` | Count là số ước lượng nếu có | Metadata nói rõ, không ngụy tạo total chính xác | P2 |

### 10.3. Không gán bảo đảm snapshot nếu API không hứa

Nếu API cho phép dữ liệu thay đổi giữa các trang, việc có record mới xuất hiện trước trang tiếp theo có thể làm các trang khác nhau ở thời điểm đọc. Test phải xem **contract nói gì**:

- Nếu **snapshot pagination** được cam kết, mọi trang phải có cùng tập snapshot/version theo contract.
- Nếu **keyset/cursor pagination** với semantics yếu hơn, test phải dùng bảo đảm được công bố (ví dụ không lặp ID dưới điều kiện định nghĩa).
- Nếu chỉ **offset pagination** trên collection đang biến động, không được tự kỳ vọng không bao giờ trùng/bỏ sót nếu nhà cung cấp đã công bố hạn chế.

**Sai lầm:** viết assertion quá mạnh hoặc quá yếu không dựa vào contract rồi kết luận provider “pass/fail” sai.

## 11. Ma trận OP-05/06: tác vụ bất đồng bộ và theo dõi trạng thái

### 11.1. Điều gì được hứa ở `202 Accepted`?

`POST /v1/exports` yêu cầu tạo tệp xuất đơn hàng. Contract ví dụ:

```http
POST /v1/exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: export-orders-20261127

{"format":"CSV","filter":{"status":"CONFIRMED"}}
```

Server chỉ được trả `202` **sau khi ghi nhận operation bền vững**:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/OP-731

{
  "operationId": "OP-731",
  "status": "PENDING",
  "statusUrl": "/v1/operations/OP-731"
}
```

`202` **không có nghĩa CSV đã tạo xong**. Client tra cứu operation theo quyền, cho đến trạng thái kết thúc theo contract.

### 11.2. Ma trận chi tiết

| Case ID | Scenario | Expected behavior | Mức |
| --- | --- | --- | --- |
| `ASYNC-01` | Request hợp lệ, queue/inbox khả dụng | `202`, operation ID + Location | P0 |
| `ASYNC-02` | Queue chưa ghi được bền vững | Không `202` giả, trả lỗi phù hợp | P0 |
| `ASYNC-03` | Sau `202` receiver restart | Operation vẫn tồn tại để theo dõi | P0 |
| `ASYNC-04` | Worker hoàn tất | `SUCCEEDED`, result/link theo contract | P1 |
| `ASYNC-05` | Worker lỗi cuối cùng | `FAILED`, error có cấu trúc | P1 |
| `ASYNC-06` | Worker có lỗi tạm thời | Retry có giới hạn, trạng thái không báo thành công giả | P1 |
| `ASYNC-07` | Caller query operation của tenant khác | Từ chối, không lộ file/link | P0 |
| `ASYNC-08` | Retry POST cùng idempotency key | Không tạo hai job logic theo phạm vi hứa | P0 |
| `ASYNC-09` | Hai poll song song khi state thay đổi | Response thuộc trạng thái hợp lệ, không nhảy lùi trái policy | P1 |
| `ASYNC-10` | Operation hết hạn retention | Mã lỗi/semantics hết hạn theo contract | P1 |
| `ASYNC-11` | Client tiếp tục poll quá nhanh | Rate limit/retry guidance phù hợp | P1 |
| `ASYNC-12` | Export chứa bản ghi bị cấm | File kết quả chỉ gồm record/field được phép | P0 |
| `ASYNC-13` | File export tạo xong nhưng download URL hết hạn | Hành vi refresh/re-issue theo contract | P1 |
| `ASYNC-14` | Client nhận `202`, nhưng worker không còn nhận job | Monitoring/reconciliation phát hiện và phục hồi | P0 |

### 11.3. Test cần chạy xuyên qua đường nhận và xử lý

Không đủ khi mock queue luôn trả thành công rồi test controller. Cần kiểm tra:

```text
HTTP POST
  -> verify request/auth
  -> durable operation + job/outbox committed
  -> 202/Location
  -> worker consumes (at-least-once may occur)
  -> terminal state
  -> authorized client queries/downloads result
```

Với operation long-running, oracle gồm **durability, trạng thái và quyền trên output**. Nếu worker tạo tệp chứa dữ liệu tenant khác, HTTP `202` đầu tiên vẫn hoàn toàn “đúng” nhưng contract đã bị phá.

## 12. Ma trận EV-01: webhook và event-driven integration

### 12.1. Hợp đồng inbound webhook

Ví dụ provider thanh toán gửi `order.paid`. Receiver tin một danh sách khóa signing đã được cấu hình, xác minh **HMAC-SHA256** trên **timestamp được ký + raw body bytes** theo contract minh họa, giới hạn cửa sổ thời gian và dedup theo `(verifiedProviderId,eventId)`.

```http
POST /integrations/order-events HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Webhook-Key-Id: payment-key-v3
X-Webhook-Timestamp: 1795766400
X-Webhook-Signature: v1=<signature-placeholder>

{
  "eventId":"evt-pay-0031",
  "eventType":"order.paid",
  "orderId":"ORD-5831",
  "paymentId":"PAY-0031"
}
```

Đây là **ví dụ**, header signature không có MAC hợp lệ và timestamp trong ví dụ không được dùng làm kiểm thử thời gian thật. Khi triển khai phải tạo chữ ký bằng fixture test với khóa riêng và fake clock; đồng thời dùng đúng định dạng của provider thực tế.

### 12.2. Ma trận chi tiết

| Case ID | Scenario | Điều cần chứng minh | Mức |
| --- | --- | --- | --- |
| `WEB-01` | Body/timestamp/chữ ký hợp lệ | Verify và ghi durable inbox trước ACK | P0 |
| `WEB-02` | Chữ ký sai | Từ chối; không thực thi nghiệp vụ | P0 |
| `WEB-03` | Đổi một byte body sau ký | Signature thất bại | P0 |
| `WEB-04` | Timestamp quá cũ/tương lai vượt cửa sổ | Từ chối replay theo policy | P0 |
| `WEB-05` | Replay cùng event trong cửa sổ | Không chạy side effect lần hai | P0 |
| `WEB-06` | Provider ký lại delivery với timestamp mới, event ID cũ | Dedup cùng logical event | P0 |
| `WEB-07` | Hai receiver nhận cùng event song song | Atomic unique constraint bảo vệ một lần xử lý | P0 |
| `WEB-08` | Provider hợp lệ nhưng order thuộc tenant khác | Business authorization từ chối | P0 |
| `WEB-09` | Inbox commit thất bại | Không trả ACK 2xx giả | P0 |
| `WEB-10` | ACK mất sau inbox commit | Retry được ACK trùng an toàn | P0 |
| `WEB-11` | Event `paid` đến sau `refunded` | Không hồi trạng thái trái business state machine | P0 |
| `WEB-12` | Event type mới chưa hỗ trợ | Hành vi theo contract, không dispatch sang quyền cao | P1 |
| `WEB-13` | Secret rotation, key cũ bị thu hồi | Chỉ chấp nhận keys đang được tin | P0 |
| `WEB-14` | Duplicate event ID nhưng nội dung logic khác | Conflict/quarantine, không dùng bản mới tùy tiện | P1 |
| `WEB-15` | Body quá lớn, JSON bất thường | Chặn sớm, không mất kiểm soát tài nguyên | P1 |

### 12.3. Nên kiểm tra những lớp độc lập

Chữ ký hợp lệ **không chứng minh** event mới, có quyền sửa order, hoặc event mới hơn trạng thái đang có. Vì vậy một case có thể yêu cầu:

1. **Cryptographic oracle:** signature đúng bytes/thuật toán/key đã cấu hình.
2. **Freshness oracle:** timestamp được ký còn trong cửa sổ.
3. **Idempotency oracle:** event ID logic không được xử lý lặp.
4. **Authorization oracle:** verified sender có quyền với order.
5. **Business oracle:** trạng thái order thay đổi hợp lệ; không tạo payment side effect trùng.

Chỉ kiểm thử signature PASS mà bỏ các oracle còn lại **không đạt hợp đồng webhook tổng thể**.

## 13. Ma trận hành vi lỗi: phân loại, status, cấu trúc và hướng xử lý

### 13.1. Cùng là lỗi nhưng không thể có một assertion chung

Một hợp đồng API cần cho consumer biết **lỗi có ý nghĩa gì** và **có nên thử lại không**. Test cần phân biệt:

- **Request invalid:** body không parse được, thiếu trường, sai enum, sai miền giá trị.
- **Authentication/authorization:** không có token, token lỗi, thiếu quyền trên tài nguyên.
- **Business conflict:** trạng thái không cho phép thao tác, dữ liệu đã đổi từ khi client đọc.
- **Rate limit:** quota/giới hạn tốc độ của caller.
- **Dependency/server failure:** nguồn bắt buộc không khả dụng, gateway timeout, hàng đợi đầy.
- **Unknown outcome:** request ghi có thể đã commit nhưng response chưa đến client.

**Không đồng nhất HTTP 4xx với “không retry bao giờ”**, cũng không coi mọi 5xx là “retry an toàn”. Retry còn phụ thuộc method, idempotency, backoff, `Retry-After` và tác dụng phụ.

### 13.2. Ma trận lỗi dùng chung

| Case ID | Điều kiện được tạo có kiểm soát | Expected HTTP | Assertion ngoài status | Mức |
| --- | --- | --- | --- | --- |
| `ERR-01` | JSON malformed | `400` theo contract | Problem body máy đọc được, không side effect | P1 |
| `ERR-02` | Trường required thiếu hoặc sai kiểu | `400`/`422` theo policy | `code` và field path phù hợp, không ghi dữ liệu | P1 |
| `ERR-03` | Media type không hỗ trợ | `415` | Không parser fallback tùy tiện | P1 |
| `ERR-04` | Credential thiếu/sai | `401` theo auth scheme | Challenge phù hợp khi dùng HTTP auth, không trả PII | P0 |
| `ERR-05` | Quyền bị từ chối | `403`/`404` theo policy | Không lộ dữ liệu ngoài phạm vi | P0 |
| `ERR-06` | Resource thật sự không tồn tại | `404` hoặc collection rỗng theo operation | Không nhầm với dependency lỗi | P1 |
| `ERR-07` | State xung đột | `409` hoặc domain error như hợp đồng | Không thay đổi state trái phép | P1 |
| `ERR-08` | ETag cũ ở conditional write | `412` | Không lost update | P0 |
| `ERR-09` | Thiếu precondition bắt buộc | `428` | Không ghi khi policy yêu cầu `If-Match` | P1 |
| `ERR-10` | Request vượt rate limit | `429` theo policy | Có retry guidance phù hợp, giới hạn thực thi | P1 |
| `ERR-11` | Service chưa thể phục vụ | `503` nếu phù hợp | Không tạo response nghiệp vụ giả | P1 |
| `ERR-12` | Gateway nhận upstream lỗi | `502` khi đóng vai gateway | Không map tùy tiện thành validation error | P1 |
| `ERR-13` | Gateway chờ upstream quá lâu | `504` khi đóng vai gateway | Không suy lệnh ghi đã rollback | P0 |
| `ERR-14` | Response lỗi chứa stack trace/secret | Không được xảy ra | Scan nội dung nhạy cảm/log policy | P0 |
| `ERR-15` | `Retry-After` hoặc `code` thay đổi | Theo contract được phát hành | Consumer retry/breaker xử lý đúng | P1 |
| `ERR-16` | Dependency không trả dữ liệu nhưng endpoint trả `200 data=[]` | Phải phát hiện là vi phạm nếu collection bắt buộc | Không báo truy vấn thành công giả | P0 |

### 13.3. Ví dụ Problem Details với validation

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "violations": [
    {"path": "/items/0/quantity", "code": "OUT_OF_RANGE"}
  ]
}
```

`code` và `violations` là **extension do API ví dụ thiết kế**, không phải field bắt buộc của tất cả Problem Details. Kiểm thử cần xác nhận **HTTP status ngoài response** khớp với `status` trong body, `type/code` đúng chính sách và `path` cho phép client xác định trường bị lỗi.

Không nên assert toàn bộ `detail` theo câu chữ khi hợp đồng cho phép dịch/localize. Ưu tiên các **mã và cấu trúc đã hứa**, còn text có thể được kiểm tra ở mức hiển thị nếu thuộc contract riêng.

### 13.4. Test lỗi cần chứng minh *không có side effect*

Với request invalid, kiểm tra thêm:

```text
before = getBusinessState(orderScope)
response = POST invalidRequest
after = getBusinessState(orderScope)

assert response matches invalid-request contract
assert after has no unauthorized/new business effect
assert no payment or shipment job created as a consequence
```

Một API có thể báo `422` đúng nhưng vẫn đã ghi một phần dữ liệu trước khi validate xong. Khi hợp đồng hứa thao tác atomic, đó là **vi phạm lớn hơn lỗi response body**.

## 14. Ma trận bảo mật theo danh tính, tài nguyên và hành động

### 14.1. Authentication và authorization là hai trục khác nhau

**Authentication** xác định danh tính caller. **Authorization** quyết định caller đã xác thực có được thực hiện hành động trên tài nguyên cụ thể hay không. Ma trận phải tách:

| Principal | Token | Quyền dự kiến với `ORD-5831` |
| --- | --- | --- |
| Owner thuộc `TENANT-A` | Hợp lệ, `orders:read` | Được đọc |
| Staff thuộc `TENANT-A` | Hợp lệ, role chỉ xem danh sách | Tùy field/resource policy |
| User thuộc `TENANT-B` | Hợp lệ, `orders:read` trong tenant B | **Không được** đọc đơn A |
| Owner A thiếu `orders:write` | Hợp lệ nhưng scope thiếu | Được đọc, không được PATCH |
| Guest | Không credential | Bị từ chối |
| Token hết hạn | Credential không còn hợp lệ | Bị từ chối |
| Service account phụ | Hợp lệ, scope export | Chỉ dùng operation được cấp |

Một token hợp lệ và có scope `orders:read` **không tự cấp quyền đọc mọi đơn**. Test phải kiểm tra object-level authorization và field-level projection theo tenant/resource.

### 14.2. Ma trận cross-operation của quyền

| Case ID | Identity/context | Operation | Expected security outcome |
| --- | --- | --- | --- |
| `SEC-01` | Không token | GET detail | Không có dữ liệu riêng |
| `SEC-02` | Token giả/hết hạn | POST create | Không tạo order |
| `SEC-03` | Token A xem order B | GET detail | Không lộ order B |
| `SEC-04` | Token A sửa order B | PATCH | Không có write |
| `SEC-05` | Token A list orders | GET list | Chỉ record A, kể cả count/facets |
| `SEC-06` | Token B dùng cursor A | GET list | Không có record A |
| `SEC-07` | Token B đoán operation ID A | GET operation | Không lộ job/URL A |
| `SEC-08` | Token A hết quyền sau khi cache đã ghi | GET detail | Không vượt quyền qua cache hit |
| `SEC-09` | Client gửi field admin-only trong PATCH | PATCH | Không tự cấp quyền cập nhật |
| `SEC-10` | Webhook sender ký đúng nhưng order ngoài phạm vi | Webhook | Không cập nhật order |
| `SEC-11` | Error message cho resource không có quyền | Bất kỳ | Không tiết lộ tenant/PII ngoài policy |
| `SEC-12` | Response file export | GET result | File không chứa field bị cấm |

**Không chỉ test HTTP `403`.** Với `SEC-05`, server có thể trả `200` nhưng chứa `totalCount` tính cả đơn của tenant khác; đó vẫn là rò dữ liệu.

### 14.3. Thêm kiểm thử input và abuse protection

Các input không tin cậy phải được validate và đưa vào query/store an toàn. Ví dụ:

- Filter chứa ký tự đặc biệt không được đổi semantics database query ngoài contract.
- Sort field không có trong allowlist phải bị từ chối.
- Body lớn/JSON sâu không làm cạn RAM hoặc connection pool.
- URL được yêu cầu server fetch (nếu API có tính năng đó) phải tuân chính sách chống SSRF.
- Webhook signature không được coi hợp lệ dựa trên một header key ID tùy ý.
- Token hoặc API secret không được xuất hiện trong response lỗi/trace công khai.

Ma trận abuse không nhất thiết phải chứa payload tấn công chi tiết; điều quan trọng là xác minh **đường kiểm soát và hậu điều kiện từ chối an toàn**.

## 15. Ma trận độ tin cậy: timeout, retry, fallback và dữ liệu chưa chắc chắn

### 15.1. Bài test độ tin cậy phải có failure point rõ

Không viết một case mơ hồ “dependency down”. Với POST, cùng là timeout nhưng điểm cắt quyết định hậu quả:

1. **Trước khi lệnh ghi được gửi**: có thể chưa có side effect.
2. **Sau khi gửi nhưng trước khi biết kết quả**: outcome có thể chưa rõ.
3. **Sau khi DB commit nhưng trước khi trả HTTP**: client mất response dù side effect đã tồn tại.
4. **Sau khi trả ACK nhưng trước khi worker hoàn thành**: kết quả còn pending.

Để kiểm tra idempotency/consistency, phải mô phỏng các điểm khác nhau, không chỉ tắt toàn bộ server.

### 15.2. Ma trận failure injection

| Case ID | Điểm gây lỗi | Contract expectation | Oracle | Mức |
| --- | --- | --- | --- | --- |
| `REL-01` | Orders DB unavailable trước GET | Không trả order giả | HTTP + DB/response validation | P0 |
| `REL-02` | Inventory timeout khi tạo order | Không tự suy còn hàng hoặc hết hàng | Business invariant | P0 |
| `REL-03` | DB commit order rồi mất HTTP response | Retry không tạo order thứ hai | DB unique + outbox | P0 |
| `REL-04` | Queue export chưa commit | Không trả `202` | Inbox/queue state | P0 |
| `REL-05` | Worker export crash sau tạo file | Retry/recovery không tạo file rò dữ liệu hoặc hai side effect ngoài policy | Worker/job state | P0 |
| `REL-06` | Webhook được ACK nhưng worker chưa xử lý | Có durable record và recovery | Inbox/outbox | P0 |
| `REL-07` | Dependency chậm tới gần deadline | Không đợi vô hạn và không vi phạm deadline contract | Timing + traces | P1 |
| `REL-08` | Rate limit 429 dưới tải | Retry/backoff theo guidance, không làm bùng tải | Load metrics | P1 |
| `REL-09` | Circuit breaker mở | Response lỗi/fallback đúng use case | Error + data freshness | P1 |
| `REL-10` | Chỉ có cache quá hạn | Không trả bản cũ như dữ liệu hiện hành | `asOf`/availability | P0 |
| `REL-11` | Nhiều request cùng retry | Concurrency/queue bounded | Resource metrics + business state | P1 |
| `REL-12` | Consumer mất kết nối sau khi nhận vài byte response | Không suy data/commit theo response không hoàn chỉnh | Client recovery path | P1 |

### 15.3. Không thay UNKNOWN bằng dữ liệu “đẹp”

Một lỗi thường gặp:

```json
{"availableStock":0,"paymentCompleted":false}
```

Nếu API không thể tra cứu inventory/payment vì dependency lỗi, `0` hoặc `false` có thể bị consumer xem là **sự thật đã được xác minh**. Ma trận phải phân biệt:

- Dữ liệu thật sự có giá trị 0/false.
- Chưa có giá trị.
- Không thể lấy dữ liệu.
- Có bản cache cũ với `asOf`.
- Kết quả thao tác ghi chưa rõ.

Ở operation bắt buộc dữ liệu mới, test phải kỳ vọng **lỗi hoặc trạng thái chưa xác minh theo hợp đồng**, không giả đáp án.

### 15.4. Kiểm soát số lần retry và an toàn lệnh ghi

Một test client có thể xác minh:

```text
Given POST attempt timed out after server committed
When client retries with same Idempotency-Key and same payload
Then no second business operation is created
And client can reconcile the original outcome
And retry budget/backoff policy is not exceeded
```

Không vì server có idempotency mà cho phép client **retry vô hạn**. Hợp đồng có phạm vi, TTL, giới hạn tải và trường hợp provider/downstream có thể không hỗ trợ idempotency.

## 16. Ma trận HTTP cache, freshness và khả năng tương thích

### 16.1. Response cache được cũng là một phần hợp đồng

Với GET order riêng, ví dụ định nghĩa:

```http
Cache-Control: private, no-store
```

Test cần kiểm tra:

- Header được phát ở mọi nhánh response liên quan, không chỉ 200 happy path.
- Shared proxy/CDN không trả representation riêng của tenant A cho B.
- Conditional GET không bỏ qua kiểm tra quyền.
- Một bản `304` không làm client tái sử dụng nội dung sau khi quyền bị thu hồi trái policy.
- Nếu ETag đổi theo representation, server không xác nhận nhầm bản mới/cũ.

### 16.2. Ma trận cache và thời gian

| Case ID | Kịch bản | Assertion | Mức |
| --- | --- | --- | --- |
| `CACHE-01` | Response chứa dữ liệu cá nhân | Cacheability theo privacy contract | P0 |
| `CACHE-02` | Request B đi qua shared cache sau request A | Không trả dữ liệu của A | P0 |
| `CACHE-03` | `If-None-Match` khớp trên selected representation | `304`/headers hợp lệ theo HTTP | P1 |
| `CACHE-04` | ETag cũ khi order được sửa | `200` body và validator mới | P1 |
| `CACHE-05` | Redis cache stale nhưng GET cần mới | Không trả stale ngoài policy | P1 |
| `CACHE-06` | TTL bị thay trong release candidate | Không phá freshness commitment | P1 |
| `CACHE-07` | Cache invalidation đến chậm | Quan sát được độ trễ, không hứa consistency sai | P1 |
| `CACHE-08` | Query/locale/currency/tenant khác nhưng cache key trùng | Test phát hiện biến thể sai | P0 |
| `CACHE-09` | 500 request cùng miss | Coalescing/limits bảo vệ origin | P1 |
| `CACHE-10` | Origin lỗi và stale fallback được bật | Chỉ dùng stale nơi và thời gian cho phép | P1 |

### 16.3. Kiểm thử freshness không chỉ đọc header

`Age: 0` có thể là response vừa được tạo từ một **database replica đã trễ**. Nếu contract cần “dữ liệu nguồn được quan sát trong vòng 5 phút”, test cần biết **business `asOf`/version** và nguồn dữ liệu thực, không chỉ HTTP response age.

Một test cũng phải phân biệt **GET dùng cho hiển thị** với **điểm chốt giao dịch**. Cache tồn kho có thể giúp UI phản hồi nhanh nhưng không được thay quyết định giữ hàng nguyên tử tại nguồn có thẩm quyền.

## 17. Ma trận tương thích phiên bản và consumer-driven contract testing

### 17.1. Test nào bảo vệ consumer cũ?

Một provider thêm field response hoặc enum mới. Schema validator trên provider mới có thể PASS, nhưng SDK cũ bị lỗi khi deserialize. Cần chạy **consumer cũ với candidate provider**:

| Cặp phiên bản | Mục tiêu |
| --- | --- |
| Client cũ + Provider cũ | Baseline/đối chứng |
| Client cũ + Provider mới | Backward compatibility quan trọng nhất |
| Client mới + Provider cũ | Nếu rollout phân tán cho phép tổ hợp này |
| Client mới + Provider mới | Target behavior |
| Webhook sender mới + receiver cũ | Event/schema/signature evolution |
| Webhook sender cũ + receiver mới | Receiver tương thích với delivery còn hiệu lực |

Không bắt buộc tổ hợp không thể xuất hiện trong kiến trúc phải được hỗ trợ, nhưng rollout phải **chứng minh nó không xuất hiện** hoặc có version negotiation/routing phù hợp.

### 17.2. Ma trận thay đổi phổ biến

| Case ID | Candidate change | Consumer assertion | Mức |
| --- | --- | --- | --- |
| `COMP-01` | Thêm response field tùy chọn | Client cũ vẫn parse/hiểu đúng | P1 |
| `COMP-02` | Thêm enum `RETURNED` | Client cũ không gán nhầm thành `DELIVERED` | P0 |
| `COMP-03` | Bỏ field `estimatedDeliveryAt` | Test consumer phụ thuộc field báo breaking | P1 |
| `COMP-04` | Đổi `201` sang `202` | Client cũ không tự cho rằng resource đã tồn tại | P0 |
| `COMP-05` | Thêm required request field | Request cũ có migration hoặc bản cũ được hỗ trợ | P1 |
| `COMP-06` | Thay status `422` thành `400` | SDK error handling được xác minh | P1 |
| `COMP-07` | Giảm page limit | Client không bỏ sót record khi phân trang | P1 |
| `COMP-08` | Thay OAuth scopes | Client còn hiệu lực theo kế hoạch/permission policy | P0 |
| `COMP-09` | Thay signature algorithm của webhook | Receiver xử lý version/rotation đúng | P0 |
| `COMP-10` | Thay retry/idempotency TTL | Không sinh duplicate do client cũ retry | P0 |
| `COMP-11` | Đổi đơn vị số tiền nhưng không đổi schema | Test semantic phát hiện sai khác | P0 |
| `COMP-12` | Tăng shared-cache lifetime | Không giảm mức bảo mật/freshness đã hứa | P0 |

**Static spec diff** có thể phát hiện field removed, required changed, enum changed, nhưng không chắc phát hiện **ý nghĩa tiền, timeout, retry behavior, data provenance hoặc privacy leak**. Ma trận cần các case hành vi và consumer real-world.

### 17.3. Consumer-driven contract không phải kiểm thử end-to-end

Một consumer contract test thường nói: “Với request/điều kiện này, consumer cần provider đáp ứng những field/status/semantics này.” Provider có thể chạy tập contract của các consumer đăng ký.

Tuy vậy:

- Một mock provider có thể đáp ứng contract nhưng runtime production vẫn lỗi.
- Consumer test chỉ bảo vệ **những expectation được khai báo**; thiếu expectation về authorization/idempotency thì không được bảo vệ.
- Không phải consumer nào cũng tự xuất bản contract; provider phải có bộ test chuẩn chung.
- Quy tắc phân quyền và transaction thường cần integration/security tests bên cạnh consumer contract.

**Consumer-driven contract testing bổ sung, không thay thế provider testing, integration testing hoặc kiểm tra vận hành.**

## 18. Tạo fixture, dữ liệu biên và môi trường kiểm thử có thể tái hiện

### 18.1. Một test cần biết state trước và sau

Ma trận có nhiều case cùng nhắc tới `ORD-5831`. Nếu test song song cùng sửa ID đó, chúng có thể ảnh hưởng nhau và tạo lỗi khó lặp lại. Cần cơ chế tạo fixture có kiểm soát:

- **Tenant A/B** độc lập, có identity và token test hợp lệ theo scope.
- **Order đang ở DRAFT/CONFIRMED/CANCELLED**, với version và ETag đã biết.
- **Product có giá và tồn kho xác định**, đồng thời có bản record khác tenant.
- **Operation export** ở PENDING/RUNNING/SUCCEEDED/FAILED.
- **Webhook đã ghi inbox** và trường hợp chưa có event ID.
- **Dependency fault switches** để gây timeout, commit rồi mất response, queue full.
- **Test clock** cho TTL, deadline, timestamp signature và retention.

Nếu test cần đọc production data có thật, đó không còn là fixture độc lập; cần môi trường/định danh/thông tin nhạy cảm được quản lý riêng. Không copy PII thật vào log hoặc test snapshot.

### 18.2. Ví dụ fixture mô tả bằng YAML

```yaml
fixtureId: orders-contract-v1
tenants:
  - id: TENANT-A
    users:
      - id: USER-A
        scopes: [orders:read, orders:create, orders:write]
  - id: TENANT-B
    users:
      - id: USER-B
        scopes: [orders:read]
orders:
  - id: ORD-5831
    tenantId: TENANT-A
    status: CONFIRMED
    version: 7
    currency: VND
    totalAmountMinor: 850000
  - id: ORD-5832
    tenantId: TENANT-B
    status: DRAFT
    version: 2
clock:
  now: "2026-11-27T09:00:00Z"
```

Fixture này chỉ mô tả **một ví dụ**, không tạo token hợp lệ hay thiết lập database thật. Hệ thống test cần khởi tạo thông tin xác thực test qua cơ chế an toàn, phân tách môi trường và không lưu secret trong repository.

### 18.3. Đồng hồ và thời gian

Những test phụ thuộc TTL/timestamp thường bị flaky khi dựa vào đồng hồ thật và `sleep(300s)`. Có thể dùng **controllable clock** ở lớp ứng dụng khi hợp đồng cho phép, hoặc chạy bài test có mốc thời gian cố định với fake provider/queue.

Tuy nhiên:

- Test đơn vị với fake clock **không chứng minh** CDN thực tế tuân đầy đủ freshness.
- Deadline/latency cần kiểm tra ở lớp tương ứng, ví dụ integration/load tests.
- Cần tách **đồng hồ trong domain** và đồng hồ của broker/CDN/OS, không giả tất cả đều có thể mock.
- Khi test timestamp webhook, tính MAC theo **timestamp fixture đang được xác minh**, không dùng chữ ký placeholder.

### 18.4. Isolation khi chạy song song

Mỗi run nên dùng:

```text
testRunId = unique identifier generated by runner
tenantFixture = isolated tenant for this run
orderFixture = unique order ID or scoped namespace
idempotencyKey = unique per scenario, reused only within retry test
cleanup = remove/expire test resources by documented safe workflow
```

Nếu dùng cùng một idempotency key giữa hai test độc lập, một test có thể nhận response replay của test khác, làm kết quả trở nên không đáng tin. **Tính cô lập là phần của chất lượng oracle**, không phải chi tiết phụ.

### 18.5. Cleanup không được che sự cố

Một test tạo đơn rồi xóa ngay có thể che việc API tạo hai đơn nếu cleanup xóa cả hai. Cần assert số lượng record, outbox, payment/notification side effects **trước khi cleanup**. Với những side effect không thể hoàn tác, hãy dùng sandbox provider hoặc stub được kiểm soát nhưng vẫn kiểm thử contract qua integration boundary.

## 19. Chuyển một hàng ma trận thành test tự động

### 19.1. Gherkin: behavior từ phía consumer

```gherkin
Feature: Orders API giữ các cam kết đối với consumer

  Scenario: Đọc một đơn hợp lệ thuộc đúng tenant
    Given tenant TENANT-A có đơn ORD-5831 với version v7
    And người gọi thuộc TENANT-A có scope orders:read
    When người gọi GET /v1/orders/ORD-5831
    Then HTTP status bằng 200
    And response.id bằng ORD-5831
    And response.totalAmountMinor là số nguyên không âm
    And response không chứa field ngoài quyền của người gọi

  Scenario: Không đọc dữ liệu của tenant khác
    Given ORD-5831 thuộc TENANT-A
    And người gọi thuộc TENANT-B
    When người gọi GET /v1/orders/ORD-5831
    Then server từ chối theo chính sách che giấu đã công bố
    And không có dữ liệu của TENANT-A trong response

  Scenario: Retry tạo đơn sau khi mất phản hồi
    Given một POST tạo order dùng Idempotency-Key K đã commit
    And response HTTP lần đầu không tới client
    When client POST lại cùng body và cùng key K
    Then response phản ánh kết quả của cùng ý định theo contract
    And database chỉ có một order logic cho ý định đó
    And không có tác dụng phụ thứ hai ngoài phạm vi được phép

  Scenario: PATCH với ETag cũ không làm mất dữ liệu mới
    Given order ORD-5831 đã thay từ version v7 sang v8
    When người gọi PATCH với If-Match v7
    Then HTTP status bằng 412
    And order còn nguyên version v8

  Scenario: Queue export chưa ghi được thì không báo 202
    Given durable queue và inbox không thể commit
    When người gọi POST /v1/exports với request hợp lệ
    Then API không trả 202 Accepted
    And không có operation được báo đã nhận nhưng mất khỏi hệ thống

  Scenario: Webhook delivery trùng không xử lý lại nghiệp vụ
    Given event evt-pay-0031 đã được xác minh và ghi inbox
    When provider gửi lại một delivery có chữ ký hợp lệ của cùng event
    Then receiver nhận biết logical event đã tiếp nhận
    And không thực hiện lại tác dụng phụ thanh toán
```

Các dòng `Given`/`When`/`Then` chỉ tạo thành kiểm thử tự động nếu được nối với runner và bước thiết lập/kiểm tra thật. Không đánh dấu PASS dựa vào việc kịch bản đã được viết ra.

### 19.2. Test contract ở mức schema

Ví dụ một response order có thể được ràng buộc bởi JSON Schema minh họa:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["id", "status", "currency", "totalAmountMinor", "items"],
  "properties": {
    "id": {"type": "string", "minLength": 1},
    "status": {
      "type": "string",
      "enum": ["DRAFT", "CONFIRMED", "CANCELLED"]
    },
    "currency": {"const": "VND"},
    "totalAmountMinor": {"type": "integer", "minimum": 0},
    "items": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["sku", "quantity", "unitPriceMinor"],
        "properties": {
          "sku": {"type": "string", "minLength": 1},
          "quantity": {"type": "integer", "minimum": 1},
          "unitPriceMinor": {"type": "integer", "minimum": 0}
        }
      }
    }
  }
}
```

Schema này chỉ áp dụng cho **fixture chỉ có VND và các trạng thái được khai báo**; API hỗ trợ nhiều currency/trạng thái phải mở rộng schema tương ứng. Ngoài ra, schema không tự chứng minh:

- `totalAmountMinor` đã được tính theo công thức giá/thuế/discount thật.
- Caller có quyền đọc order.
- Một response `200` có đi kèm header caching phù hợp.
- Dữ liệu có đủ mới để chốt giao dịch.
- Hai lần POST có tạo duplicate hay không.

**Schema validation là một lớp oracle, không phải toàn bộ contract test.**

### 19.3. Ví dụ mô tả test case dạng máy đọc được

Một hệ thống quản lý ma trận có thể lưu (định dạng minh họa):

```yaml
id: ORD-CREATE-007
operation: "POST /v1/orders"
contractRef: "ORD-CREATE-IDEMP-01"
priority: P0
preconditions:
  - "TENANT-A authenticated with orders:create"
  - "First request committed, first HTTP response lost"
actions:
  - "Retry identical body with identical Idempotency-Key"
assertions:
  http:
    - "Result follows replay semantics defined in contract"
  state:
    - "Exactly one logical order exists for the intent"
    - "No duplicate downstream side effect"
evidence:
  - "CI test run ID"
  - "DB state / outbox assertions"
owner: "Orders API team"
```

Đây là **mẫu mô tả test**, không phải cấu hình mặc định của một framework. Những câu chữ như “exactly one” cần được liên kết tới code assertion và nguồn dữ liệu quan sát được.

### 19.4. Khi nào cần mô phỏng, khi nào cần service thật?

| Loại test | Có thể chứng minh tốt | Không tự chứng minh |
| --- | --- | --- |
| Unit tests | Validation, state machine, mapping mã lỗi | DB transaction hoặc mạng thực |
| Schema/contract tests | Request/response shape và rules đã khai báo | Đúng nghiệp vụ, auth runtime, durability |
| Provider contract tests | Implementation đáp ứng expectation của consumer | Consumer production chắc chắn không lỗi |
| Integration tests | Gateway/service/DB/queue thực tương tác | Mọi mạng/consumer ở quy mô lớn |
| End-to-end workflow | Tạo đơn → xử lý → đọc trạng thái xuyên hệ thống | Mọi edge case và race nếu không thiết kế |
| Load/fault tests | Capacity, tail latency, behavior khi sự cố | Tất cả business invariants không được assert |
| Security tests | Auth, isolation, abuse paths theo test data | Toàn bộ các lỗ hổng có thể tồn tại |

Không cần đẩy mọi case vào end-to-end test. Nhiều điều kiện schema và state transition kiểm tốt ở unit/contract layer, còn race/durability/tenant leakage cần integration hoặc hệ thống tương đương đáng tin.

## 20. Truy vết từ yêu cầu hợp đồng tới bằng chứng

### 20.1. Traceability matrix giúp tránh “có test nhưng không biết bảo vệ gì”

| Requirement ID | Cam kết | Operation | Case ID | Test layer | Evidence |
| --- | --- | --- | --- | --- | --- |
| `REQ-ORD-READ-01` | Chỉ đọc order thuộc scope | OP-01 | `GET-05`, `GET-06`, `SEC-03` | Integration/security | CI artifact |
| `REQ-ORD-CREATE-01` | `201` và Location đúng | OP-02 | `POST-01`, `POST-19` | Provider/integration | CI artifact |
| `REQ-ORD-IDEMP-01` | Retry không tạo order trùng | OP-02 | `POST-11`–`POST-14` | Integration/fault | CI artifact |
| `REQ-ORD-PATCH-01` | Conditional write chống lost update | OP-03 | `PATCH-02`–`PATCH-05` | Concurrency integration | CI artifact |
| `REQ-LIST-CURSOR-01` | Cursor đúng filter/sort/scope | OP-04 | `LIST-08`–`LIST-13` | Integration | CI artifact |
| `REQ-EXP-DURABLE-01` | `202` chỉ sau durable accept | OP-05 | `ASYNC-01`–`ASYNC-03` | Queue/DB integration | CI artifact |
| `REQ-WEB-VERIFY-01` | Sender/timestamp/replay bảo vệ | EV-01 | `WEB-01`–`WEB-10` | Security/integration | CI artifact |
| `REQ-ERR-01` | Error codes không gây hiểu nhầm | Shared | `ERR-01`–`ERR-16` | Contract/provider | CI artifact |

“CI artifact” ở đây chỉ là placeholder về nơi lưu bằng chứng; khi dùng thật phải ghi **run ID, build/commit và revision hợp đồng** để người duyệt kiểm chứng.

### 20.2. Hai chiều kiểm tra cần có

**Từ requirement → test:** Mỗi lời hứa quan trọng có test nào? Nếu không, coverage thiếu ở đâu?

**Từ test → requirement:** Test này bảo vệ lời hứa nào? Nếu không, đó có thể là test implementation-specific hoặc một expectation ngoài contract, cần đánh giá có nên giữ.

Ví dụ một test assert thứ tự field JSON chính xác, trong khi API chỉ hứa thứ tự phần tử của một collection, có thể làm CI đỏ vì refactor serializer vô hại. Đây là **assertion ngoài hợp đồng**, khiến ma trận tạo false alarms và chặn phát hành không cần thiết.

### 20.3. Đo coverage theo cam kết, không đếm số test đơn thuần

Các chỉ số hữu ích:

- **Operation coverage:** số operation có ít nhất một scenario so với tổng operation.
- **Behavior coverage:** tỷ lệ điều kiện/hành vi đã hứa có case.
- **Critical promise coverage:** mọi cam kết P0 có test ở lớp đủ mạnh chưa?
- **Boundary coverage:** min/max, null/missing, invalid values, state transitions.
- **Consumer version coverage:** phiên bản client được hỗ trợ đã chạy với candidate chưa?
- **Failure mode coverage:** timeout trước/sau commit, retry, queue crash, cache stale.
- **Evidence freshness:** kết quả test có chạy trên **candidate build hiện tại** không?

Giả sử có 10 operation và mỗi operation có một happy-path test, operation coverage = 100% nhưng **behavior coverage có thể rất thấp**. Không được dùng chỉ số 100% này để kết luận “API đã được kiểm thử đầy đủ”.

### 20.4. Gợi ý tính độ phủ trọng số

Một mô hình ưu tiên nội bộ có thể gán:

```text
P0 promise weight = 5
P1 promise weight = 3
P2 promise weight = 1

weightedCoverage =
    sum(weight of promises with verified adequate tests)
    /
    sum(weight of all in-scope promises)
```

Đây chỉ là **cách hỗ trợ quản lý rủi ro**, không có tiêu chuẩn chung bắt buộc 5/3/1. Quan trọng hơn mọi con số: **không cho phép một P0 chưa được chứng minh bị bù bởi hàng trăm P2 đã PASS**. Với bảo mật, mất tiền và dữ liệu, dùng **hard gate** riêng.

## 21. Dùng ma trận để đánh giá release candidate và quản lý thay đổi

### 21.1. Mỗi khi contract đổi, cần biết hàng nào bị ảnh hưởng

Ví dụ provider đề xuất:

| Change | Phần ma trận cần chạy lại | Lý do |
| --- | --- | --- |
| Thêm trạng thái order `RETURNED` | `GET-01`, `COMP-02`, SDK tests, filter/list cases | Enum mới, state machine và consumer parsing |
| Đổi `201` sang `202` | `POST-01`, `POST-19`, `ASYNC-*`, `COMP-04` | Thay success semantics/durability |
| Tăng shared-cache TTL | `CACHE-*`, `SEC-08`, `COMP-12` | Freshness/privacy behavior |
| Thay HMAC signing input webhook | `WEB-01`–`WEB-05`, `COMP-09` | Receiver compatibility/replay |
| Thêm required field | `POST-02`/`POST-06`, `COMP-05`, old-client tests | Request cũ có thể bị từ chối |
| Đổi max page limit | `LIST-05`, `LIST-14`, `COMP-07` | Client có thể bỏ sót record |

Không chỉ chạy các test được hệ thống diff “chỉ ra”: một thay đổi semantics chưa được khai báo có thể tác động ở nơi khác. Cần xem **đồ thị phụ thuộc operation → behavior → consumer** và chạy suite regression thiết yếu.

### 21.2. Cổng phát hành

Một quy trình phù hợp:

```mermaid
flowchart TD
    A["Change proposal + baseline contract"] --> B["Map to operations and promises"]
    B --> C["Update/extend test matrix"]
    C --> D["Run static/schema/consumer tests"]
    D --> E["Run integration/security/fault tests"]
    E --> F{"Critical promises verified?"}
    F -->|"Không"| X["NO-GO / fix / migration plan"]
    F -->|"Có"| G["Review evidence + rollout criteria"]
    G --> H["Canary with behavior metrics"]
    H --> I{"Regression or contract violation?"}
    I -->|"Có"| J["Stop rollout, recover and reconcile"]
    I -->|"Không"| K["Expand rollout and monitor"]
```

`NO-GO` là kết quả hợp lý khi một cam kết quan trọng chưa có bằng chứng, dù số lượng test PASS rất lớn.

### 21.3. Mẫu status theo hàng kiểm thử

| Trạng thái | Ý nghĩa |
| --- | --- |
| **PASS** | Có kết quả kiểm tra được trên candidate và environment phù hợp |
| **FAIL** | Có bằng chứng vi phạm |
| **PENDING** | Chưa có kết quả hoặc thiếu oracle/fixture |
| **BLOCKED** | Test không chạy vì dependency/environment, không được tự tính PASS |
| **N/A** | Không áp dụng, kèm lý do được chấp nhận |

Một test `BLOCKED` do sandbox payment lỗi **không chứng minh** provider đúng. Nếu đó là P0, cần có môi trường/bằng chứng thay thế đạt mức bảo đảm tương đương trước khi duyệt.

### 21.4. Chống flaky tests và false positives

Nguồn gây flaky thường gồm:

- Data fixture dùng chung giữa test song song.
- Dựa vào thứ tự chạy hoặc thời gian thực không kiểm soát.
- Assert response text không nằm trong contract.
- Tạm dừng bằng `sleep` cố định để chờ worker hoàn thành.
- Sandbox provider không ổn định hoặc rate limit thay đổi.
- Kiểm tra DB trước khi transaction/outbox hoàn tất.
- Retry test không giữ đúng idempotency key.

Để giảm:

1. Isolation test data và fake clock khi có thể.
2. Poll bằng **điều kiện trạng thái trong deadline hữu hạn**, không ngủ mù.
3. Tách lỗi môi trường/test framework khỏi lỗi provider.
4. Ghi request ID, build/version, fixture và trạng thái nguồn trong artifacts được bảo vệ.
5. Không tự động retry test FAIL đến khi xanh rồi xóa dấu vết; cần biết lỗi do race thực hay môi trường.

Một ma trận chất lượng cao phải **có thể lặp lại, có thể điều tra và không đóng băng implementation ngoài contract**.

## 22. Bài tập: xây ma trận cho Delivery Slots API

Giả sử bạn là người kiểm thử hợp đồng cho API đặt khung giờ giao hàng giữa một sàn thương mại và nhà vận chuyển. API giả định có ba operation:

```http
GET /v1/delivery-slots?postalCode=700000&date=2026-11-28 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

```http
POST /v1/slot-reservations HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: reserve-ORD-5831
Content-Type: application/json

{
  "orderId": "ORD-5831",
  "slotId": "SLOT-17"
}
```

```http
DELETE /v1/slot-reservations/RES-9027 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

### 22.1. Những cam kết giả định

1. GET trả **danh sách slot được phép hiển thị**, có thể dùng cache cho UI tối đa 30 giây và gắn `asOf`.
2. Danh sách rỗng khi **nguồn tra cứu thành công và thật sự không có slot**; khi nguồn lỗi phải báo lỗi tạm thời.
3. Slot có thể hết chỗ sau khi GET; **GET không giữ chỗ**.
4. POST reserve yêu cầu token thuộc tenant của order và `Idempotency-Key`.
5. Việc giữ slot phải **atomic tại nguồn có thẩm quyền** để không giữ vượt sức chứa.
6. Retry cùng key/body trong thời hạn cam kết không tạo reservation thứ hai.
7. Nếu request commit nhưng response mất, client có cách tra cứu/đối soát.
8. DELETE hủy reservation khi còn được phép; contract ghi rõ hành vi nếu reservation đã hủy và nếu đã dùng để lên lịch giao.
9. Không được hủy reservation thuộc tenant khác.
10. Một thay đổi ở slot capacity có thể khiến cache UI cũ, nhưng **không được** khiến POST bỏ qua kiểm tra tại nguồn.

### 22.2. Yêu cầu người học

Hãy lập ma trận ít nhất **18 case**, có những nhóm:

- 3 happy path tương ứng với GET, POST và DELETE.
- 3 trường hợp validation/biên.
- 3 trường hợp authentication/authorization và cross-tenant.
- 3 trường hợp retry/idempotency/concurrency.
- 2 trường hợp cache freshness hoặc negative response.
- 2 trường hợp dependency failure/timeout.
- 2 trường hợp trạng thái tài nguyên (đã hủy, slot hết chỗ hoặc order không hợp lệ).

Mỗi hàng cần **Case ID, operation, preconditions, input, expected HTTP, expected business state, oracle, priority**. Chọn ít nhất **4 case P0** có thể gây bán vượt slot, tạo trùng hoặc rò dữ liệu.

Sau đó:

1. Viết một kịch bản Gherkin cho **hai request reserve song song với sức chứa chỉ còn 1**.
2. Viết một test retry **commit rồi mất HTTP response**.
3. Viết một test phân biệt **GET thật sự không có slot** với **upstream timeout**.
4. Thiết kế fixture có tenant A/B, một slot còn 1 chỗ và một reservation đã hủy.
5. Nêu phần nào kiểm bằng schema test, phần nào bắt buộc integration/failure injection.
6. Xác định **GO/NO-GO** nếu tất cả GET tests xanh nhưng test reservation concurrency vẫn PENDING.

### 22.3. Ma trận tham khảo rút gọn

| ID | Operation | Scenario | Kỳ vọng chính | Oracle | Mức |
| --- | --- | --- | --- | --- | --- |
| `SLOT-GET-01` | GET slots | Có slot hợp lệ | `200`, đúng filter/scope | Response + source data | P1 |
| `SLOT-GET-02` | GET slots | Không có slot thật | `200`, `data=[]` | Source fixture | P1 |
| `SLOT-GET-03` | GET slots | Upstream timeout | Lỗi tạm, không `[]` giả | Fault injection | P1 |
| `SLOT-GET-04` | GET slots | Cache 45s vượt max 30s | Không phục vụ như dữ liệu fresh | Test clock + `asOf` | P1 |
| `SLOT-POST-01` | POST reserve | Còn slot, hợp lệ | Tạo một reservation | DB capacity + order state | P0 |
| `SLOT-POST-02` | POST reserve | Slot vừa hết trước commit | Không overbook | Atomic DB invariant | P0 |
| `SLOT-POST-03` | POST reserve | Hai request khác ý định đồng thời, capacity=1 | Tối đa một reservation thành công | Concurrent DB test | P0 |
| `SLOT-POST-04` | POST reserve | Retry cùng key sau commit | Không tạo reservation thứ hai | DB + idempotency store | P0 |
| `SLOT-POST-05` | POST reserve | Order tenant khác | Từ chối, không đặt slot | Security assertion | P0 |
| `SLOT-POST-06` | POST reserve | Idempotency key trùng nhưng payload khác | Conflict theo policy | Idempotency store + DB | P0 |
| `SLOT-POST-07` | POST reserve | Không có token | Lỗi xác thực, không ghi | HTTP + DB | P0 |
| `SLOT-DEL-01` | DELETE reservation | Reservation tồn tại, owner được phép | Hủy theo contract, capacity phục hồi đúng | DB transaction | P0 |
| `SLOT-DEL-02` | DELETE reservation | Đã hủy trước đó | Trả theo contract lặp DELETE | State không đổi sai | P1 |
| `SLOT-DEL-03` | DELETE reservation | Reservation tenant khác | Từ chối, không hủy | Auth/DB assertion | P0 |

Đây mới là **14 case khởi đầu**; người học cần thêm ít nhất 4 case về validation, trạng thái, timeout hoặc phụ thuộc để đạt số lượng yêu cầu. Không copy trực tiếp và coi là hoàn thành: cần hoàn thiện các **preconditions/expected HTTP cụ thể** theo contract được giả định và tạo fixture/automation tương ứng.

### 22.4. Gợi ý Gherkin cho concurrency

```gherkin
Feature: Không đặt vượt sức chứa delivery slot

  Scenario: Hai ý định reserve cạnh tranh chỗ cuối cùng
    Given slot SLOT-17 còn capacity đúng 1
    And hai order hợp lệ thuộc các principal được phép
    And hai request dùng hai idempotency key khác nhau
    When hai request POST /v1/slot-reservations được gửi đồng thời
    Then chỉ tối đa một reservation được tạo thành công
    And capacity cuối cùng không âm
    And request còn lại nhận kết quả hết chỗ/xung đột theo contract
    And không có hai downstream reservation side effect
```

Kịch bản phải chạy với **điểm cạnh tranh thật** hoặc một cơ chế đồng bộ hóa test deterministically. Hai request gửi nối tiếp nhau có thể PASS nhưng chưa thử race.

### 22.5. Cách đánh giá GO/NO-GO

Nếu GET tests đều xanh nhưng `SLOT-POST-03` (không overbook khi concurrent) là PENDING, **chưa đủ bằng chứng** rằng một bất biến nghiệp vụ P0 được bảo vệ. Với phạm vi release có thay đổi reservation, quyết định phù hợp là **NO-GO hoặc loại thay đổi POST khỏi release** cho tới khi case này được xác minh. Không dùng số lượng PASS nhiều ở GET để bù một điều kiện giữ hàng chưa kiểm.

## 23. Các lỗi thường gặp khi xây ma trận kiểm thử

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Mỗi endpoint chỉ có một happy path | Bỏ sót lỗi/biên/quyền/retry | Dựng behavior groups theo từng operation |
| Chỉ assert HTTP status | Dễ bỏ qua dữ liệu sai và side effect trùng | Kiểm tra body, headers, state và business oracle |
| Chỉ validate JSON Schema | Schema đúng nhưng số tiền, tenant, trạng thái sai | Thêm semantic/business/security assertions |
| Ghi “dependency down” không rõ điểm lỗi | Không phân biệt commit rồi mất response | Fault injection tại điểm quan trọng |
| Coi `GET 404` giống “database down” | Consumer hiểu sai không tồn tại | Tách not-found với temporary unavailable |
| Chỉ kiểm token hợp lệ | Lộ object tenant khác | Object/field-level authorization matrix |
| Bỏ qua retry POST | Tạo payment/order trùng | Idempotency + unknown outcome tests |
| Chỉ test sequential PATCH | Không phát hiện lost update race | Concurrent writes với ETag/version assertions |
| Test phân trang chỉ đọc trang đầu | Bỏ sót/trùng khi sort/filter/cursor | Multi-page, ties, cursor expiry, mutation |
| Dùng snapshot JSON cứng cho mọi field | Tests vỡ vì metadata không hứa | Assert fields/semantics nằm trong contract |
| Dùng chung dữ liệu mutable giữa suites | Flaky, phụ thuộc thứ tự | Isolated fixtures, unique IDs, cleanup sau assertions |
| Dùng `sleep` dài để chờ async | Chậm và flaky | Poll condition trong deadline, test clock khi phù hợp |
| Dùng mock queue rồi tuyên bố durable accept | Không chứng minh queue/DB commit | Integration tests với storage/broker behavior |
| Chỉ kiểm webhook signature | Replay, cross-tenant và ordering vẫn sai | Dedupe/authorization/business state tests |
| Coi tất cả tests PASS như nhau | P0 chưa test bị che bởi P2 | Hard gates theo mức hậu quả |
| Đếm test case thay behavior coverage | “100 tests” nhưng bỏ thiếu lời hứa chính | Traceability requirement → operation → case |
| Coi BLOCKED là PASS | Phát hành mà chưa có bằng chứng | Status BLOCKED/PENDING và release policy rõ |
| Dùng sản phẩm production thật làm fixture | Rủi ro quyền/PII và side effects | Sandbox/isolated data, test credentials |
| Chỉ test provider mới với SDK mới | Client cũ bị phá sau rollout | Consumer version matrix |
| Test theo implementation nội bộ quá chặt | Refactor vô hại khiến CI đỏ | Oracle gắn với hợp đồng, không phụ thuộc private state |

## 24. Checklist một trang trước khi chốt ma trận

### 24.1. Đã trích đủ lời hứa chưa?

1. Mọi **operation và event** còn được hỗ trợ đã có trong inventory?
2. Đã ghi **cú pháp lẫn ngữ nghĩa** của request, response, error và side effect?
3. Điều kiện auth, tenant, resource và field-level permission đã được nêu?
4. Đã xác định các status/header như `201`, `202`, `304`, `Location`, `ETag`, `Retry-After` nếu được cam kết?
5. Có chính sách idempotency, concurrency, retry/timeout và unknown outcome?
6. Có semantics filter/sort/pagination/cursor, cache/freshness và async/webhook?
7. Đã phân biệt baseline contract với hành vi tình cờ chưa được hứa?

### 24.2. Mỗi hàng có thể chạy và kết luận được chưa?

8. Có **Case ID**, operation và requirement reference?
9. Tiền điều kiện bao gồm trạng thái, tenant/role, dependency và thời điểm khi cần?
10. Input/action có thể tái hiện không?
11. Expected **HTTP status, headers và response body** có chính xác theo contract?
12. Có **business state oracle** cho mọi thao tác ghi và lỗi có side effect?
13. Có quyền/riêng tư assertion ở những đường có dữ liệu nhạy cảm?
14. Có test boundary, malformed, missing/null, wrong type và invalid enum?
15. Có test concurrency, duplicate delivery, retry sau mất response khi operation có thể bị lặp?
16. Test nào phải dùng integration/real dependency thay vì mock đã được chỉ rõ?
17. Fixture/test clock/cleanup có đủ cô lập, chạy được song song không?

### 24.3. Ma trận đã đủ làm release gate chưa?

18. Mỗi cam kết P0 có test phù hợp và **bằng chứng PASS trên candidate**?
19. Những thay đổi contract mới đã map tới case và consumer bị ảnh hưởng?
20. Có test old-client/new-provider, mixed version và webhook compatibility khi rollout cho phép?
21. Có đo behavior coverage theo **lời hứa**, không chỉ operation count?
22. Các case FAIL, BLOCKED, PENDING hoặc N/A có lý do/owner rõ?
23. Có link CI artifact, build/revision hợp đồng và người chịu trách nhiệm?
24. Có fault injection/canary/rollback/reconciliation cho rủi ro dữ liệu không?
25. Nếu thiếu bằng chứng quan trọng, quyết định phát hành có thể là **NO-GO**, thay vì đánh dấu xanh cho đủ số lượng?

## 25. Tổng kết

**Ma trận kiểm thử theo operation và hành vi được cam kết** là cách kiểm tra hợp đồng API ở cấp **điều consumer nhìn thấy và được phép tin**, chứ không chỉ theo số route hoặc hình dạng JSON. Mỗi operation phải được tách thành các lời hứa kiểm chứng được về **request/response, HTTP status, schema, dữ liệu, quyền, tính nhất quán, lỗi, retry, thời gian, hiệu năng và tính tương thích**.

Để ma trận thực sự bảo vệ hệ thống tích hợp, từng hàng cần **tiền điều kiện xác định, hành động, expected HTTP, expected business state, oracle, ưu tiên và bằng chứng**. Các case về mất response sau commit, race giữa hai writer, cross-tenant access, webhook replay hoặc queue chưa commit chứng minh tại sao **happy path test và schema validation là cần thiết nhưng không đủ**.

Cuối cùng, **truy vết requirement → operation → case → CI evidence** giúp nhóm nhận ra lời hứa nào chưa được bảo vệ khi API tiến hóa. Kết hợp ma trận với consumer tests, integration tests, fault injection và release gates theo rủi ro sẽ giúp nâng cấp API **mà không âm thầm phá vỡ hợp đồng giao tiếp, dữ liệu hoặc các quyết định nghiệp vụ của bên tích hợp**.
