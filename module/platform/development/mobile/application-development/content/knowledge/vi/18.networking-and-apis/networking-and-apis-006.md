# Ngăn tạo giao dịch trùng bằng định danh và cơ chế idempotency

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **idempotency** (tính lũy đẳng) và vì sao timeout, mất mạng, người dùng bấm hai lần hoặc worker chạy lại có thể tạo **giao dịch nghiệp vụ trùng**.
2. Phân biệt **ý định người dùng**, **thao tác nghiệp vụ**, **một lần thử HTTP**, **bản ghi local**, **tài nguyên server**, **event** và **correlation ID**.
3. Thiết kế **Idempotency-Key** ổn định theo một thao tác, được lưu qua process death và dùng lại khi retry, không tái sử dụng cho thao tác mới.
4. Phân biệt HTTP GET/PUT/DELETE với POST/PATCH, idempotency theo HTTP và bảo đảm thực sự của API.
5. Xây dựng hợp đồng request/response cho **lần đầu, lần gửi lại, lần đang xử lý và lần dùng cùng key với payload khác**.
6. Sử dụng **ràng buộc unique, transaction, fingerprint và atomic commit** tại backend để xử lý các request tới đồng thời.
7. Thiết kế **local outbox**, trạng thái lưu ngoại tuyến và worker Android/iOS sao cho ứng dụng vẫn phục hồi khi bị kill hoặc đổi tài khoản.
8. Phân loại timeout, 409/422, 401/403, 429/5xx, lỗi dữ liệu và kết quả chưa xác định để retry đúng và không báo đồng bộ thành công sai.
9. Kiểm tra các điểm giới hạn: **TTL của key**, đồng bộ đa thiết bị, webhook/event trùng, thao tác liên dịch vụ và tính nhất quán giữa database với hệ thống bên ngoài.
10. Viết test đồng thời, mất phản hồi sau server commit, restart, login/logout và những tình huống tạo trùng khó phát hiện trên thiết bị di động.

**Bối cảnh:** Đây là một bài thuộc chương **API và kết nối mạng** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**. Ứng dụng ví dụ **FieldReports** chạy Android và iOS, tạo biên bản hiện trường, chụp ảnh, lưu ngoại tuyến và đồng bộ. Một biên bản có thể được gửi khi mạng yếu, khi người dùng nhấn nút Lưu nhiều lần hoặc khi background worker chạy lại. Yêu cầu là **một ý định tạo biên bản chỉ được ghi nhận thành một giao dịch nghiệp vụ**, nhưng ý định tạo biên bản khác vẫn được phép tạo bản ghi mới.

## 1. Một giao dịch trùng có thể phát sinh như thế nào?

Xét luồng gửi báo cáo R-204:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant App as Ứng dụng di động
    participant API as API
    participant DB as Server database
    U->>App: Nhấn Tạo biên bản
    App->>API: POST /reports (attempt 1)
    API->>DB: INSERT R-204
    DB-->>API: COMMIT thành công
    Note over API,App: Mất response trên đường truyền
    App-->>U: Timeout, chưa biết kết quả
    U->>App: Nhấn Thử lại
    App->>API: POST /reports (attempt 2)
    API->>DB: INSERT R-204-bản-sao
    DB-->>API: COMMIT thành công
    API-->>App: 201 Created
```

Nếu server đơn thuần **INSERT mỗi lần thấy POST**, hai request cùng mục đích có thể tạo hai bản ghi. Người dùng không chủ ý tạo hai báo cáo.

Các nguồn phát sinh trùng:

- Người dùng **double tap** nút Lưu hoặc mở hai màn hình cùng dữ liệu.
- Client **timeout** khi server đã ghi xong nhưng response không về.
- HTTP client/proxy/SDK tự **retry**, hoặc người dùng chủ động nhấn thử lại.
- Background worker được **lên lịch lại** sau khi OS dừng hoặc process bị kill.
- Đường gửi offline có nhiều consumer đọc cùng bản ghi outbox.
- Notification, webhook hoặc message queue phân phối sự kiện **ít nhất một lần**.
- Hai thiết bị cùng tạo một thao tác nghiệp vụ giống nhau.
- App đổi tài khoản nhưng một request cũ của tài khoản trước vẫn trả kết quả.

**Lưu ý:** Không phải hai request có payload giống nhau luôn là trùng. Người dùng có thể chủ động tạo **hai báo cáo khác nhau có cùng tiêu đề/nội dung**. Hệ thống phải phân biệt bằng **định danh ý định**, không chỉ so sánh text.

## 2. Định nghĩa idempotency theo kết quả nghiệp vụ

Một phép toán có tính lũy đẳng nếu thực hiện nhiều lần với cùng một ý định có **hiệu ứng dự kiến** như thực hiện một lần.

Ở mức trực giác:

\[
f(f(x)) = f(x)
\]

Trong API, điều quan trọng hơn phép toán thuần túy là:

> Khi client giao lại **cùng một thao tác nghiệp vụ** nhiều lần, backend không tạo ra nhiều hiệu ứng nghiệp vụ ngoài ý định ban đầu.

Ví dụ:

| Thao tác | Đích idempotency |
| --- | --- |
| Tạo báo cáo | Một ý định tạo → một report trên server |
| Chuyển trạng thái “Đã kiểm tra” | Một lệnh → trạng thái mong muốn, không tạo nhiều audit business events sai |
| Upload một ảnh | Một attachment identity → không nhân đôi file/row/side effect |
| Chấp thuận yêu cầu | Một approval intent → không phê duyệt hai lần hoặc phát hai lần tác dụng phụ |
| Thêm số lượng +1 | Cần operation ID; tự lặp phép cộng làm số lượng tăng nhiều lần |
| Đồng bộ offline | Cùng outbox command retry → không sinh hai server objects |

### 2.1. “Đúng một lần” không tự có từ TCP/HTTPS

Ở hệ phân tán, client có thể **không biết** server đã commit hay chưa khi mất response. Không thể chỉ dựa vào giao thức mạng để bảo đảm mọi ý định được thực thi *exactly once* ở mọi thành phần.

Một cách mô tả chính xác hơn là:

- **At-least-once delivery:** hệ thống có thể giao lại request/event để tránh mất việc.
- **Deduplicated effect:** phía nhận nhớ định danh và chỉ tạo một hiệu ứng nghiệp vụ theo hợp đồng.
- **Effectively once trong phạm vi xác định:** có thể đạt hành vi người dùng mong đợi khi storage, key, TTL, authorization và downstream được quản lý đúng.
- **Không phải “toàn hệ thống exactly once”** nếu có external services không hỗ trợ idempotency, cache hết hạn, nhiều vùng dữ liệu hoặc side effect chưa được kiểm soát.

**Không quảng cáo idempotency như bảo đảm tuyệt đối** nếu hợp đồng chỉ giữ key trong một khoảng thời gian hoặc chỉ bảo vệ một endpoint.

## 3. Phân biệt chống nhấn hai lần, chống gọi trùng và idempotency

Ba biện pháp phổ biến giải quyết các tầng khác nhau:

| Biện pháp | Nơi dùng | Giúp ngăn | Không ngăn được |
| --- | --- | --- | --- |
| **Disable nút Lưu** trong lúc đang xử lý | UI | Một số double tap trong cùng màn hình | Mạng retry, process death, hai thiết bị |
| **Debounce/throttle** | UI hoặc event stream | Event dồn sát nhau theo khoảng thời gian | Server commit rồi mất response; event ở thời điểm khác |
| **Single-flight / in-flight dedup** | Client/service | Hai coroutine trong process cùng tải/gửi một việc | Retry sau restart; nhiều process/instance |
| **Unique work** | Android WorkManager | Đặt trùng job có cùng tên theo policy | Hai HTTP attempts từ một worker hoặc server nhận từ thiết bị khác |
| **Idempotency-Key được server thực thi** | API/backend | Cùng thao tác bị gửi lại vẫn một hiệu ứng nghiệp vụ | Hai **key khác nhau** nhưng thực chất cùng một lệnh; downstream không idempotent |
| **Ràng buộc unique nghiệp vụ** | Database | Hai đối tượng vi phạm bất biến domain | Duplicate events/side effects bên ngoài database |
| **Inbox dedup theo eventId** | Consumer/webhook | Event được giao lại nhiều lần | Hai event IDs khác nhau đại diện cùng nghiệp vụ |

**Kết luận:** Khóa nút Lưu giúp UX, nhưng cơ chế quyết định để chống trùng khi mạng không đáng tin là **định danh thao tác ổn định + thực thi idempotency tại phía tạo hiệu ứng**.

## 4. Sáu loại định danh không nên nhầm

| Định danh | Đại diện cho | Sinh ở đâu? | Khi retry? |
| --- | --- | --- | --- |
| `localReportId` | Bản nháp/báo cáo trong database trên thiết bị | Local repository | Giữ nguyên cho bản nháp đó |
| `operationId` / `idempotencyKey` | **Một ý định ghi cụ thể** | Client hoặc backend theo contract | **Giữ nguyên** trong các attempt của ý định |
| `httpAttemptId` | Một lần gửi HTTP để debug | Transport/telemetry | **Có thể đổi** mỗi attempt |
| `serverReportId` | Tài nguyên server đã tạo | Backend | Không tự tạo lại khi replay |
| `correlationId` / trace ID | Theo dõi đường đi request giữa service | Observability | Có thể đổi theo attempt hoặc được nối span |
| `eventId` / webhook ID | Một thông điệp/notification trong hệ thống | Producer của event | Consumer dùng để dedup event delivery |

Có thể thêm `accountId`, `tenantId`, `organizationId`, `resourceRevision`/ETag và `draftVersion`; chúng **không phải** phương án thay thế cho operationId.

### 4.1. Hai thao tác khác nhau trên cùng report

Ví dụ:

```text
localReportId = "local-r-204"

Ý định A: tạo report
  operationId = "op-111"
  payload    = {title: "Biên bản A", ...}

Ý định B: đổi title của report sau khi tạo
  operationId = "op-222"
  payload    = {title: "Biên bản A - đã sửa", ...}
```

Hai ý định **phải có key khác nhau**. Không tái sử dụng `op-111` cho payload mới, vì server có thể trả bản ghi của request cũ hoặc báo key-payload conflict.

### 4.2. Không lấy reportId làm key mặc định cho mọi thao tác

Một báo cáo có thể được tạo, cập nhật, đính kèm ảnh, xóa ảnh và xác nhận. Nếu dùng cùng một key là reportId cho mọi endpoint, hệ thống không phân biệt được **loại thao tác** và **phiên bản chỉnh sửa**.

Chọn scope key theo hợp đồng, ví dụ `(tenantId, operationType, idempotencyKey)` và request fingerprint. Không tự cho rằng đây là schema đúng với mọi API; phải thống nhất với backend.

## 5. Vòng đời một idempotency key

Một key cần được sinh **một lần khi ý định nghiệp vụ mới được chấp nhận**, lưu cùng thao tác và dùng lại cho mọi lần gửi lại.

```mermaid
stateDiagram-v2
    [*] --> DraftEditing
    DraftEditing --> IntentAccepted: Người dùng xác nhận Lưu
    IntentAccepted --> PersistedCommand: Sinh key và commit local
    PersistedCommand --> Sending: Worker lấy cùng key
    Sending --> Acked: Server xác nhận kết quả
    Sending --> Unknown: Timeout / mất response
    Sending --> Retryable: 429 / lỗi tạm thời
    Unknown --> Reconcile: Kiểm tra trạng thái
    Reconcile --> Sending: Retry cùng key
    Reconcile --> Acked: Đã tìm thấy kết quả
    Retryable --> Sending: Backoff, cùng key
    Acked --> [*]
    DraftEditing --> DraftEditing: Sửa nội dung khi chưa chốt ý định
```

### 5.1. Quy tắc quan trọng

1. **Một ý định mới → key mới.**
2. **Một attempt mới của cùng ý định → key cũ.**
3. **Payload đã chốt cùng key phải ổn định** theo quy tắc fingerprint của server.
4. Nếu app chết sau khi local commit, phải **khôi phục key từ storage**.
5. Nếu server trả `422`/mismatch, không “sửa bằng cách lấy key mới” cho cùng ý định mà chưa phân tích tình trạng server.
6. Nếu key hết hạn ở server, retry cũ có thể bị coi như **request hoàn toàn mới**; cần reconciliation hoặc một định danh nghiệp vụ bền hơn.

Một `UUID`/identifier ngẫu nhiên đủ entropy thường phù hợp. Tránh key dự đoán được, số thứ tự ngắn, timestamp đơn lẻ, email hoặc token. **Key không phải credential hay authorization proof.**

## 6. HTTP idempotency: GET/PUT/DELETE khác POST/PATCH

Theo [RFC 9110, mục 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2), một HTTP method được coi là idempotent nếu nhiều request giống nhau có **hiệu ứng mong muốn lên server** như một request.

| HTTP method | Theo semantics chuẩn | Diễn giải cần lưu ý |
| --- | --- | --- |
| `GET` | Safe và idempotent | Không nên kích hoạt thao tác ghi nghiệp vụ do link/prefetch |
| `HEAD` | Safe và idempotent | Dùng lấy metadata, không được tạo resource |
| `PUT` | Idempotent theo semantics | Đặt representation/trạng thái của resource tại URI xác định; ứng dụng phải thực thi đúng |
| `DELETE` | Idempotent theo semantics | Sau xóa lần đầu, lần sau có thể trả 404 nhưng **hiệu ứng yêu cầu** không lặp |
| `POST` | **Không mặc định idempotent** | Tạo resource, kích hoạt workflow có thể lặp nếu không có contract |
| `PATCH` | **Không mặc định idempotent** | `increment: +1` lặp khác với “set value = 5”; tùy patch semantics |

### 6.1. GET không phải nơi gửi lệnh ghi

Sai:

```http
GET /reports/R-204/approve
```

Browser prefetch, crawler, messenger link preview hoặc cache có thể kích hoạt GET. Việc chấp thuận một báo cáo là side effect có quyền và phải dùng phương thức/hợp đồng rõ ràng, thường POST hoặc cơ chế tương đương có xác thực và chống trùng.

### 6.2. PUT có thể làm API tạo báo cáo tự nhiên idempotent

Ví dụ:

```http
PUT /reports/client-created-UUID
Content-Type: application/json
Authorization: Bearer <token>

{"title":"Kiểm tra hiện trường"}
```

Nếu URI/ID được client chọn và server thực thi PUT theo semantics phù hợp, gửi lại cùng representation tới cùng resource **không tạo thêm resource**. Nhưng:

- `PUT` không tự giải quyết việc hai thiết bị muốn tạo **hai business intents** khác nhau.
- Nếu cần tránh ghi đè revision mới, dùng **conditional requests**, ví dụ `If-Match` và ETag theo contract.
- Nếu server lại `INSERT` mỗi lần dù gọi PUT, đổi HTTP method không chữa lỗi.
- Audit records hoặc logs có thể ghi nhiều request; HTTP idempotency nói về **hiệu ứng được người dùng yêu cầu**, không bảo đảm mọi telemetry giống nhau.

## 7. Header Idempotency-Key và tình trạng tiêu chuẩn

`Idempotency-Key` là header phổ biến để giúp **POST/PATCH** được retry an toàn theo hợp đồng API.

**Thông tin cần chính xác tại ngày 15/12/2026:** tài liệu IETF *The Idempotency-Key HTTP Header Field* là **Internet-Draft `draft-ietf-httpapi-idempotency-key-header-09`**, xuất bản ngày **21/11/2026**, **chưa phải RFC chính thức**. Bản draft mô tả trường theo **HTTP Structured Fields kiểu String**, có dấu ngoặc kép quanh giá trị. API thương mại hiện hữu có thể dùng cú pháp header khác; **luôn tuân thủ tài liệu của API thật**.

Ví dụ **theo cú pháp draft**:

```http
POST /api/reports HTTP/1.1
Host: reports.example.org
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "8e03978e-40d5-43e8-bc93-6894a57f9324"

{"clientReportId":"local-r-204","title":"Biên bản R-204"}
```

Một số nhà cung cấp hiện có ví dụ **không bao quanh key bằng dấu ngoặc kép**. Không tự chuyển đổi giữa hai quy tắc khi chưa có hợp đồng: bên nhận phải parse đúng phiên bản/cách biểu diễn đã công bố.

### 7.1. Bên nào bảo đảm idempotency?

- **Client:** sinh và dùng lại key; gửi payload nhất quán, xử lý kết quả.
- **API gateway/backend:** nhận key và **thực thi dedup bằng storage đồng bộ**, không chỉ đọc header.
- **Database:** ràng buộc unique/transaction cho hiệu ứng nghiệp vụ.
- **Downstream:** xử lý message/webhook hoặc lệnh tới bên thứ ba mà không nhân đôi side effect.

**Chỉ thêm header vào request không khiến server tự động idempotent.**

### 7.2. Stripe là một ví dụ về contract vendor-specific

Trong [Stripe API – Idempotent requests](https://docs.stripe.com/api/idempotent_requests), hành vi phụ thuộc API version:

- API v1 lưu **status code và body** của request đầu sau khi endpoint bắt đầu chạy; các retry cùng key có thể nhận lại **cả phản hồi 500**.
- API v1 có chính sách dọn key sau một thời gian được công bố (ví dụ sau ít nhất 24 giờ); dùng key cũ **sau khi đã được dọn** có thể thành request mới.
- API v2 có semantics xử lý kết quả lỗi khác v1.

Đây là **ví dụ thực tế để học**, không phải quy tắc bắt buộc của mọi API. **Không xây client chung bằng cách áp mặc định “mọi 500 được cache” hoặc “TTL luôn 24 giờ”.**

## 8. Thiết kế hợp đồng request và response

Trước khi viết SDK client, backend và mobile team phải thống nhất hành vi.

| Tình huống | Ví dụ HTTP response | Hành vi phía client |
| --- | --- | --- |
| Lần đầu tạo thành công | `201 Created`, `reportId` | Ghi mapping local→server; đánh dấu được xác nhận |
| Retry cùng key/payload sau khi đã commit | Có thể trả lại `201` và nội dung cũ, hoặc phản hồi tương đương | Không tạo lệnh mới; cập nhật cùng resource |
| Cùng key/payload khi request trước còn chạy | Theo bản IETF draft: `409 Conflict` | Chờ/backoff, thăm dò trạng thái, không đổi key |
| Cùng key nhưng payload khác | Theo draft: `422 Unprocessable Content` | Dừng retry tự động; điều tra payload/key |
| Thiếu key ở endpoint bắt buộc | Theo draft: `400 Bad Request` | Sửa client/hợp đồng, không retry mù |
| Backend nhận xử lý async | `202 Accepted`, `operationId` | **Chưa** coi là business commit cuối; theo dõi status |
| Chưa xác thực/hết phiên | `401 Unauthorized` | Re-auth phù hợp; không dùng tài khoản khác |
| Không có quyền | `403 Forbidden` | Không lấy payload/cache thuộc account khác |
| Version conflict | `409` hoặc `412` theo API | Giải quyết revision/conflict; phân biệt idempotency conflict |
| Rate limit | `429 Too Many Requests` | Tôn trọng `Retry-After` và chính sách backoff |
| Tạm lỗi server | `5xx`, timeout, connection reset | Chỉ retry có key/contract an toàn, xử lý unknown outcome |

**HTTP status không có ý nghĩa nhất quán tuyệt đối giữa các API.** IETF draft gợi ý 400/409/422 cho những tình huống cụ thể; endpoint có thể có mã lỗi khác cho domain conflict. Client nên phân loại bằng **HTTP status + error code/body có cấu trúc**, không coi mọi `409` là “đang xử lý idempotency”.

### 8.1. Contract mẫu của FieldReports

```text
POST /api/reports
Authorization: Bearer ...
Idempotency-Key: "<opaque-uuid>"
Body: CreateReport(title, notes, clientReportId, attachments)

Response 201:
  reportId, serverRevision, localClientReportId

Response duplicate:
  Cùng reportId/semantic result với request đã commit

409 IDEMPOTENCY_IN_PROGRESS:
  Cùng key và fingerprint đang thực thi → retry sau

422 IDEMPOTENCY_PAYLOAD_MISMATCH:
  Cùng key nhưng payload chốt khác → không retry tự động

202 ACCEPTED:
  operationId + URL/status method để theo dõi, nếu API xử lý async
```

Contract phải nêu: key được scope theo gì, bao lâu còn hiệu lực, cần quoting không, payload nào tham gia fingerprint, khi nào lưu kết quả, replay có trả cùng status/body không, và làm gì khi server không trả response.

## 9. Một key, một payload đã chốt

Để phát hiện việc **tái sử dụng key cho lệnh khác**, backend thường giữ **fingerprint** cho nội dung thao tác.

Ví dụ:

```text
Key K
  POST /reports
  account A
  body = {"title":"Biên bản A","photoIds":["p1"]}
  fingerprint = F1

Retry hợp lệ:
  Key K + cùng hành động + cùng payload đã chốt → F1

Retry sai:
  Key K + title = "Biên bản B" → F2 → mismatch
```

### 9.1. Những lỗi tinh vi về payload

- Mỗi retry tự sinh timestamp mới **trong body**.
- Danh sách ảnh được đảo thứ tự dù server coi thứ tự có nghĩa.
- JSON serializer đổi cách biểu diễn số/trường null và backend hash **raw bytes**.
- App lấy nội dung form **đang được chỉnh sửa** thay vì snapshot đã chốt.
- Một SDK tự gắn device/session fields khác vào payload của cùng key.
- Refresh token làm đổi header `Authorization`: auth có thể thay đổi hợp lệ, nhưng **fingerprint** không nên lấy bừa secret này như nội dung nghiệp vụ.
- Một revision bị cập nhật rồi key cũ được dùng để gửi patch mới.

**Phương án:** Khi user xác nhận một ý định, lưu **snapshot command** có schema/version và key; mọi retry dùng snapshot đó. Nếu có bản sửa mới, tạo **command mới và key mới**, đồng thời giải quyết thứ tự phụ thuộc.

### 9.2. Hash raw JSON khác hash semantic

Có thể dùng:

- Canonical JSON theo quy tắc được định nghĩa;
- Hash các field nghiệp vụ quan trọng đã chuẩn hóa;
- So sánh payload snapshot có cấu trúc;
- Fingerprint có `operationType`, route, tenant và phiên bản schema.

Tránh tưởng rằng SHA-256 tự giải quyết semantic equality: hai JSON khác whitespace/field order có thể cùng nghĩa nhưng khác byte. **Chọn và công bố fingerprint rule**, tránh hash/token/log chứa dữ liệu riêng tư.

## 10. Backend phải xử lý request đồng thời một cách nguyên tử

Đây là nơi dễ xuất hiện lỗi nhất.

**Mẫu sai:**

```text
if not exists(idempotencyKey):
    createReport()
    saveKey(idempotencyKey)
```

Hai server instances có thể cùng đọc “không tồn tại” trước khi bất kỳ bên nào ghi, rồi cả hai tạo báo cáo.

### 10.1. Ràng buộc duy nhất tại database

Một schema minh họa trên PostgreSQL:

```sql
CREATE TABLE api_idempotency (
    tenant_id       TEXT NOT NULL,
    operation_type  TEXT NOT NULL,
    key_value       TEXT NOT NULL,
    fingerprint     TEXT NOT NULL,
    outcome_code    INTEGER,
    report_id       UUID,
    completed_at    TIMESTAMPTZ,
    expires_at      TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, operation_type, key_value)
);

CREATE TABLE reports (
    id                 UUID PRIMARY KEY,
    tenant_id          TEXT NOT NULL,
    client_report_id   TEXT NOT NULL,
    title              TEXT NOT NULL,
    UNIQUE (tenant_id, client_report_id)
);
```

Đây là **mô hình minh họa**, chưa gồm ACL, migrations, indices vận hành, soft delete, auth subject, retention và các dữ liệu thật. Unique `(tenant_id, client_report_id)` chỉ phù hợp khi domain quy định client ID **duy nhất toàn tenant** và ý định tạo cùng resource không được nhân đôi. Nếu ID chỉ unique theo thiết bị hoặc account, scope phải điều chỉnh.

### 10.2. Pseudocode transaction an toàn hơn

```text
BEGIN DATABASE TRANSACTION

  1. Xác thực user, tenant, quyền ghi và validate body.

  2. Thử INSERT một reservation row cho
       (tenant, operationType, key, fingerprint)
     bằng ràng buộc UNIQUE.
     Ví dụ dùng INSERT ... ON CONFLICT DO NOTHING.

  3. Nếu reservation được INSERT bởi transaction này:
       - Tạo business report (hoặc ghi operation/outbox).
       - Ghi mapping report ID và trạng thái COMPLETED
         vào chính idempotency row trong CÙNG transaction.
       - COMMIT.
       - Sau commit mới gửi response ra mạng.

  4. Nếu reservation đã tồn tại:
       - Kiểm tra fingerprint và phạm vi quyền.
       - Nếu khác: reject mismatch.
       - Nếu đã hoàn tất: trả semantic result đã lưu.
       - Nếu đang xử lý: trả trạng thái in-progress theo contract.

ROLLBACK khi có lỗi trước COMMIT.
```

**Điểm sống còn:** Nếu record key được commit **tách rời** khỏi việc tạo báo cáo mà không có recovery, crash có thể để lại key “thành công” nhưng không có resource, hoặc tạo resource nhưng không nhớ key.

**Với một transaction DB duy nhất**, việc INSERT idempotency record và tạo report có thể được commit **cùng nhau**. Khi hai request tới đồng thời, unique constraint và transaction isolation làm một bên phải chờ/đối chiếu kết quả; không rely vào biến in-memory hay Redis lock đơn giản thay cho atomicity của business storage.

### 10.3. Khi công việc chạy rất lâu

Không giữ một DB transaction mở hàng phút chỉ để gọi API thanh toán, upload ảnh hoặc một SDK bên ngoài.

Thiết kế tốt hơn:

1. Ghi **durable operation record** (PENDING) và **outbox intent** atomically.
2. Worker claim operation bằng cơ chế concurrency control/lease có thời hạn.
3. Thực hiện side effect bên ngoài bằng **downstream idempotency key**.
4. Ghi kết quả/ack và chuyển trạng thái.
5. Nếu worker chết, recovery xem lease hết hạn và retry/đối chiếu.
6. API có thể trả `202 Accepted` cùng `operationId` để client theo dõi.

Không chỉ tạo `status=PROCESSING` rồi để vĩnh viễn khi worker crash. Cần **timeout/lease, recovery và quy tắc replay**.

## 11. Backend trả lại kết quả gì khi replay?

Có hai hướng thông dụng, phải được ghi trong contract:

**A. Replay response snapshot**

- Backend lưu `statusCode` và response body (hoặc một biểu diễn an toàn) cho cùng key.
- Lần retry nhận kết quả nhất quán với request gốc.
- Có thể phải cache cả một số lỗi nếu endpoint quy định như vậy.
- Cần cân nhắc PII và quyền khi lưu/trả response; TTL và storage.

**B. Replay semantic outcome**

- Backend lưu **reportId/serverRevision/operation status**.
- Khi retry, xác thực lại caller rồi trả thông tin resource/operation phù hợp.
- Có thể không trả từng byte response giống lần đầu; quan trọng là **không tạo hiệu ứng mới**.
- Nếu resource bị thu hồi quyền, không phát bản snapshot nhạy cảm cho người không còn quyền.

Không tự viết mobile client yêu cầu mọi retry đều trả cùng 201 nếu API chỉ bảo đảm “cùng business result”. Cần dùng **serverReportId** và contract để đối chiếu.

### 11.1. Response có thể bị mất sau commit

```mermaid
sequenceDiagram
    participant C as Mobile
    participant S as API
    participant DB as Database
    C->>S: POST key K (attempt 1)
    S->>DB: Commit report R-204 + outcome K
    DB-->>S: COMMIT OK
    Note over C,S: Response 201 bị mất
    C->>S: POST key K (attempt 2)
    S->>DB: Lookup scope + K
    DB-->>S: Completed → R-204
    S-->>C: R-204 (không INSERT mới)
```

Đây là điều idempotency giải quyết: **không cần client biết chắc attempt 1 có thành công không mới được retry**.

## 12. Không thể atomic hai hệ thống khác nhau bằng một DB transaction

Giả sử tạo báo cáo còn phải:

- Upload ảnh sang object storage;
- Gửi email cho quản lý;
- Phát message qua queue;
- Kích hoạt hệ thống bên thứ ba.

Một transaction trong PostgreSQL **không tự bao trùm** email server, object storage và message broker. Nếu server tạo report, gửi email, rồi crash trước khi ghi outcome, email có thể được gửi lại.

### 12.1. Transactional outbox phía server

```mermaid
flowchart TD
    API["API POST key K"] --> TX["Một DB transaction"]
    TX --> R["INSERT report R"]
    TX --> IDEM["Ghi idempotency outcome K"]
    TX --> O["INSERT outbox event E"]
    O --> PUB["Background publisher"]
    PUB --> Q["Message broker (có thể giao lại)"]
    Q --> INBOX["Consumer inbox UNIQUE eventId"]
    INBOX --> SIDE["Tác dụng phụ ở service khác"]
```

**Nguyên tắc:**

- Report, idempotency outcome và outbox row được commit **atomically trong một database**.
- Publisher có thể gửi cùng event nhiều lần nếu crash giữa publish và đánh dấu sent.
- Consumer cần **inbox dedup theo eventId** trong cùng transaction với cập nhật nội bộ.
- Side effect ngoài DB của consumer cần key idempotency riêng với nhà cung cấp, hoặc cơ chế reconciliation.

### 12.2. EventId khác operationId

Một operation “Tạo report” có thể phát `ReportCreated` và `PhotoProcessingRequested`, mỗi event có **eventId riêng**. Cùng event bị giao lại thì consumer dedup theo eventId. Nếu một business action hợp pháp phát hai events khác nhau, không nên loại cả hai chỉ vì chung reportId.

## 13. Client offline-first: outbox là điểm neo bền vững

Ứng dụng di động có thể offline trong nhiều giờ. Khi user bấm Lưu, đừng tạo một `UUID` chỉ trong biến RAM rồi gửi mạng ngay.

**Đúng hơn:**

1. Validate dữ liệu form.
2. Sinh **localReportId** và **operationId/key** cho ý định.
3. Chụp **payload snapshot**.
4. Trong local transaction: lưu bản nháp và một **outbox command** liên quan.
5. Sau local commit, UI báo **“Đã lưu trên thiết bị, chờ đồng bộ.”**
6. Worker đọc outbox và gửi với **key đã lưu**.
7. Nếu timeout, retry cùng key.
8. Khi backend xác nhận, lưu `serverReportId`, revision và chuyển state.
9. Khi app khởi động lại, đọc dữ liệu và outbox từ storage, không bắt đầu thao tác mới.

```mermaid
sequenceDiagram
    actor U as User
    participant UI as Android/iOS UI
    participant DB as Local DB + Outbox
    participant W as Background worker
    participant API as API có Idempotency-Key
    U->>UI: Nhấn Lưu
    UI->>DB: Commit draft + operation K
    DB-->>UI: Local commit OK
    UI-->>U: Đã lưu trên thiết bị
    W->>DB: Đọc PENDING K
    W->>API: POST K, payload snapshot
    alt Success + serverReportId
        API-->>W: 201 / replay result
        W->>DB: Ghi serverReportId, SYNCED
    else Timeout/unknown
        API--xW: Không nhận response
        W->>DB: Giữ K và trạng thái cần thử/đối chiếu
    end
```

### 13.1. Vì sao local transaction là một phần của chống trùng?

Nếu báo cáo đã lưu vào DB nhưng key/outbox chưa được commit và app chết, lúc khởi động lại không biết có nên gửi dưới **key cũ hay mới**.

Cần bảo đảm **bản nháp + định danh ý định + payload đã chốt** cùng trạng thái có thể phục hồi. Với Room/SQLite, dùng transaction được cung cấp; với file ảnh ngoài DB, cần staging và khôi phục vì file system không tự atomic cùng transaction SQLite.

## 14. Android Kotlin: lưu operation ID vào Room

Ví dụ schema ngắn gọn (giả định dự án đã có Room, converters và DI):

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "outbox_commands",
    indices = [
        Index(
            value = ["accountId", "idempotencyKey"],
            unique = true
        )
    ]
)
data class OutboxCommandEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val clientReportId: String,
    val idempotencyKey: String,
    val payloadJson: String,
    val status: String,
    val attempts: Int
)

@Entity(tableName = "local_reports")
data class LocalReportEntity(
    @PrimaryKey val id: String,
    val accountId: String,
    val title: String,
    val syncState: String
)
```

Ở ví dụ này `operationId` có thể bằng `idempotencyKey` theo thiết kế nội bộ, nhưng vẫn đặt tên rõ để không nhầm với report ID. `status` dạng String chỉ để đơn giản hóa; production nên dùng enum/typed converter và state machine có ràng buộc.

### 14.1. Tạo hai row trong cùng transaction

```kotlin
import androidx.room.withTransaction
import java.util.UUID

class ReportLocalRepository(
    private val database: ReportsDatabase,
    private val dao: ReportDao
) {
    suspend fun saveNewDraft(
        accountId: String,
        title: String
    ): String {
        val localId = UUID.randomUUID().toString()
        val key = UUID.randomUUID().toString()

        // Payload chốt cùng key; ví dụ yêu cầu serializer
        // theo schema ổn định của ứng dụng.
        val snapshotJson = encodeCreateReport(
            localId = localId,
            title = title
        )

        database.withTransaction {
            dao.insertLocalReport(
                LocalReportEntity(
                    id = localId,
                    accountId = accountId,
                    title = title,
                    syncState = "PENDING_SYNC"
                )
            )
            dao.insertCommand(
                OutboxCommandEntity(
                    operationId = key,
                    accountId = accountId,
                    clientReportId = localId,
                    idempotencyKey = key,
                    payloadJson = snapshotJson,
                    status = "PENDING",
                    attempts = 0
                )
            )
        }

        return localId
    }
}
```

`ReportsDatabase`, `ReportDao` và `encodeCreateReport` là thành phần ứng dụng phải định nghĩa; ví dụ trình bày **ranh giới transaction**, không phải một dự án Room hoàn chỉnh.

**Hợp đồng:** `saveNewDraft()` được gọi **một lần cho một ý định Lưu**, không gọi lại để retry network. Nếu người dùng bấm hai lần và tạo **hai local drafts + hai keys** thì backend có thể coi đó là hai ý định khác nhau. UI/ViewModel còn cần quản lý event single-flight, hoặc có domain key/draftId ổn định.

### 14.2. ID local và ID server phải có mapping

Sau khi server trả `serverReportId`:

```text
Local:
  localReportId = local-r-204
  operationId   = op-111
  syncState     = PENDING_SYNC

Server trả:
  serverReportId = 5c0f...UUID...
  serverRevision = 7

Local transaction cập nhật:
  local-r-204 ↔ 5c0f...UUID...
  op-111 = ACKED
  syncState = SYNCED (theo contract)
```

Không xóa local report rồi tạo một record mới chỉ vì server ID khác, nếu điều đó làm mất liên kết ảnh, bản nháp hoặc trạng thái giao diện.

## 15. Android: Retrofit API gửi cùng key trên mọi lần thử

Giả sử FieldReports API đã thống nhất cú pháp **theo bản IETF draft** với dấu ngoặc kép.

```kotlin
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.POST

data class CreateReportRequest(
    val clientReportId: String,
    val title: String
)

data class CreatedReportResponse(
    val reportId: String,
    val serverRevision: Long
)

interface ReportsApi {
    @POST("api/reports")
    suspend fun createReport(
        @Header("Idempotency-Key") headerValue: String,
        @Body request: CreateReportRequest
    ): retrofit2.Response<CreatedReportResponse>
}

fun idempotencyHeaderValue(key: String): String {
    // API ví dụ áp dụng Structured Field String từ IETF draft.
    // API vendor khác có thể yêu cầu key KHÔNG có dấu ngoặc.
    return "\"$key\""
}
```

Tại worker/repository:

```kotlin
// Pseudocode đặt bên trong coroutine xử lý outbox:
val pending: OutboxCommandEntity = dao.findNextPending()
val payload: CreateReportRequest =
    decodeSnapshot(pending.payloadJson)

val response = api.createReport(
    headerValue = idempotencyHeaderValue(
        pending.idempotencyKey
    ),
    request = payload
)

// Xử lý response theo status/error code contract.
// Chỉ ghi ACKED/SYNCED sau khi có xác nhận hợp lệ.
// Không sinh UUID mới ở đây.
```

**Không viết interceptor tạo UUID mới cho mỗi HTTP attempt**. Một interceptor có nhiệm vụ thêm key phải đọc từ **operation context/outbox** đã lưu, không tự sinh mỗi lần gọi `intercept`.

### 15.1. Hai tầng retry

Một SDK HTTP có thể tự retry kết nối, sau đó WorkManager retry job ở tầng ngoài. Cần đảm bảo **mọi tầng đều dùng cùng key cho cùng ý định** và có overall budget. Nếu thư viện tự retry POST mà không biết contract, tắt hoặc cấu hình lại để không vô tình thực thi hai lần với key khác nhau.

## 16. WorkManager: UniqueWork không thay idempotency tại backend

WorkManager hỗ trợ **unique work** để giới hạn công việc với tên cụ thể theo policy.

Ví dụ:

```kotlin
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun enqueueSync(workManager: WorkManager) {
    val request =
        OneTimeWorkRequestBuilder<SyncOutboxWorker>()
            .build()

    workManager.enqueueUniqueWork(
        "fieldreports-outbox-sync",
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

`SyncOutboxWorker` là worker của ứng dụng cần triển khai và có thể yêu cầu DI/constraints. `KEEP` chỉ là **một quyết định policy**: không được dùng vô điều kiện nếu nhu cầu công việc mới sẽ bị bỏ hoặc scope nhiều tài khoản cần tách.

### 16.1. Vì sao unique work chưa đủ?

- Một worker có thể gửi request, server commit, rồi worker bị stop trước khi nhận response.
- Worker lần sau tiếp tục từ outbox và gửi lại **cùng command**.
- Hai thiết bị vẫn có thể gửi cùng business intent bằng hai keys.
- Một job duy nhất có thể chứa **nhiều commands**, và một command có thể bị retry nhiều lần.
- WorkManager không kiểm soát idempotency của backend.

Vì vậy cần:

```text
Unique work      = hạn chế trùng lịch chạy worker
Outbox key        = nhận dạng một thao tác đã được lưu
Server idempotency = ngăn hiệu ứng nghiệp vụ trùng
Unique constraint = bảo vệ bất biến dữ liệu
```

### 16.2. Worker bị stop và retry

- Hủy coroutine/worker khi OS yêu cầu dừng; không nuốt `CancellationException`.
- Không cập nhật `SYNCED` trong `finally`.
- Giữ outbox ở trạng thái cần phục hồi khi không có ack.
- Với lỗi tạm, trả retry theo policy; với lỗi vĩnh viễn, báo để người dùng xử lý.
- Kiểm tra account scope khi worker chạy lại sau logout.

## 17. iOS Swift: lưu và gửi một command có key ổn định

Trên iOS, sinh key bằng `UUID()` **tại thời điểm người dùng xác nhận thao tác**, lưu nó cùng payload trong persistent store, rồi mỗi lần gửi lấy lại command đó.

```swift
import Foundation

struct CreateReportCommand: Codable, Sendable {
    let operationId: UUID
    let clientReportId: UUID
    let accountId: String
    let title: String
}

struct ReportCreationPayload: Encodable {
    let clientReportId: String
    let title: String
}

struct CreatedReport: Decodable, Sendable {
    let reportId: String
    let serverRevision: Int
}

enum ReportTransportError: Error {
    case invalidResponse
    case acceptedForProcessing
    case idempotencyInProgress
    case payloadMismatch
    case httpStatus(Int)
}

func sendCreateReport(
    _ command: CreateReportCommand,
    accessToken: String,
    session: URLSession
) async throws -> CreatedReport {

    guard let url = URL(
        string: "https://reports.example.org/api/reports"
    ) else {
        throw URLError(.badURL)
    }

    var request = URLRequest(url: url)
    request.httpMethod = "POST"
    request.setValue(
        "application/json",
        forHTTPHeaderField: "Content-Type"
    )
    request.setValue(
        "Bearer \(accessToken)",
        forHTTPHeaderField: "Authorization"
    )

    // Ví dụ API chọn cú pháp IETF draft: quoted string.
    // Đọc contract của server thực trước khi áp dụng.
    request.setValue(
        "\"\(command.operationId.uuidString)\"",
        forHTTPHeaderField: "Idempotency-Key"
    )

    request.httpBody = try JSONEncoder().encode(
        ReportCreationPayload(
            clientReportId: command.clientReportId.uuidString,
            title: command.title
        )
    )

    let (data, response) = try await session.data(for: request)

    guard let http = response as? HTTPURLResponse else {
        throw ReportTransportError.invalidResponse
    }

    switch http.statusCode {
    case 200, 201:
        return try JSONDecoder().decode(
            CreatedReport.self,
            from: data
        )
    case 202:
        throw ReportTransportError.acceptedForProcessing
    case 409:
        throw ReportTransportError.idempotencyInProgress
    case 422:
        throw ReportTransportError.payloadMismatch
    default:
        throw ReportTransportError.httpStatus(http.statusCode)
    }
}
```

**Đây là ví dụ transport**, cố ý đơn giản hóa:

- `202 Accepted` được biểu diễn bằng một error enum để caller phân luồng; production nên dùng `SendOutcome.accepted(operationId)` thay vì coi đó là thất bại.
- `409` có thể mang nghĩa **business version conflict** thay vì idempotency-in-progress; phải đọc **machine error code** từ body theo API.
- Không log `accessToken` hoặc raw response chứa dữ liệu nhạy cảm.
- `URLSession.data(for:)` ném khi request lỗi mạng; lỗi đó **không chứng minh server chưa tạo báo cáo**.
- `CreateReportCommand` phải được lưu vào SQLite/Core Data/SwiftData hoặc persistent store thích hợp **trước khi gửi** nếu cần phục hồi.

### 17.1. Đừng tạo key trong sendCreateReport

Sai:

```swift
func sendAgain(_ payload: ReportCreationPayload) async throws {
    let newKey = UUID() // Sai nếu đây là retry cùng thao tác
    // Gửi request ...
}
```

Đúng hơn là nhận **command đã lưu** như hàm `sendCreateReport(_ command: ...)`; mọi attempt lấy cùng `operationId`. Nếu user xác nhận bản báo cáo mới, tạo một `CreateReportCommand` mới.

## 18. iOS: BGTaskScheduler và background URLSession

Một `Task` SwiftUI `.task` hoặc task được tạo trong ViewController **không tự sống qua process death**. Để đồng bộ bền vững hơn:

- Lưu command/outbox vào persistent store.
- Khi được phép, yêu cầu background processing theo **BGTaskScheduler** và thực thi theo điều kiện OS.
- Với truyền file nền dài, nghiên cứu **background URLSession** và delegate/reattachment theo hợp đồng.
- Khi được chạy lại, khôi phục command và **key cũ** từ storage.
- Không hứa OS luôn chạy đúng một thời điểm, hoặc sau mọi trường hợp user force quit.
- Hạn chế giữ token không phù hợp; kiểm tra auth/account khi worker chạy.

**Đặc biệt với background URLSession:** Apple mô tả upload chạy nền qua session nền thường cần **upload từ file**, không phải mọi cách gửi `Data`/stream đều tiếp tục khi ứng dụng thoát. Phải chọn đúng API và giữ mapping `taskIdentifier → operationId` để giải quyết callback sau khi app được relaunch.

### 18.1. Callback có thể đến muộn hoặc bị giao lại

Khi URLSession delegate nhận kết quả của một upload, đừng tạo lệnh mới chỉ vì app đang ở một process mới. Tra cứu **task-to-operation mapping**, kiểm tra `accountId`, đối chiếu response và cập nhật outbox đúng resource. Nếu không còn nhận được response mà server có thể đã commit, truy vấn trạng thái/retry cùng key.

## 19. UI và ViewModel: hạn chế tạo hai ý định do double tap

Idempotency tại backend bảo vệ **retry cùng key**, nhưng nếu UI tạo **hai keys khác nhau cho hai tap liên tiếp**, backend hợp lệ có thể tạo hai báo cáo.

Một state machine cho nút Lưu:

```text
EDITING
  └─ user tap Save
       → ACCEPTING_INTENT
       → LOCAL_COMMIT
       → SAVED_LOCALLY / PENDING_SYNC
       → SYNCED hoặc ERROR_STATE

Khi ACCEPTING_INTENT/LOCAL_COMMIT:
  những tap lặp không tạo operation mới;
  cùng sự kiện không được sinh thêm key.
```

### 19.1. Android Kotlin dùng Mutex ở tầng nhận ý định

```kotlin
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class SaveIntentHandler(
    private val repository: ReportLocalRepository
) {
    private val mutex = Mutex()
    private var acceptedLocalReportId: String? = null

    suspend fun acceptOnce(
        accountId: String,
        title: String
    ): String = mutex.withLock {
        acceptedLocalReportId?.let { return@withLock it }

        val id = repository.saveNewDraft(
            accountId = accountId,
            title = title
        )
        acceptedLocalReportId = id
        id
    }
}
```

**Giới hạn rất quan trọng:** `Mutex` và biến trong ví dụ chỉ bảo vệ **instance đang sống trong RAM**. Sau process death hoặc khi có nhiều instance, cần khôi phục operation identity từ **local DB** và kiểm tra trạng thái draft. Nếu người dùng thật sự bắt đầu một báo cáo mới, handler phải có **scope mới**; không dùng cùng `acceptedLocalReportId` cho mọi report về sau.

### 19.2. iOS áp dụng cùng nguyên tắc

- SwiftUI `Button` có thể disable lúc tiếp nhận ý định.
- ViewModel hoặc actor giữ **in-flight operation** cho một phiên chỉnh sửa.
- Local transaction lưu key/payload; sau đó UI lấy state từ repository.
- Khi scene bị tạo lại, đọc operation đã chốt từ persistence.
- Actor serialization giúp tránh data race trong process nhưng **không thay server dedup**.

## 20. Trạng thái UI đúng: lưu local khác đồng bộ server

| Trạng thái | Khi nào xảy ra | Gợi ý thông điệp |
| --- | --- | --- |
| `EDITING` | Chưa chấp nhận ý định Lưu | “Chưa lưu” |
| `LOCAL_SAVING` | Đang commit local report/outbox | “Đang lưu trên thiết bị” |
| `SAVED_LOCALLY` | Local commit thành công | “Đã lưu trên thiết bị” |
| `PENDING_SYNC` | Có outbox chưa có ack | “Chờ đồng bộ” |
| `SENDING` | Một attempt đang chạy | “Đang đồng bộ…” |
| `REMOTE_UNKNOWN` | Timeout sau request có thể đã commit | “Đang xác minh kết quả đồng bộ” |
| `SYNCED` | Có xác nhận remote và local state đã cập nhật | “Đã đồng bộ” |
| `ACTION_REQUIRED` | Conflict, quyền, lỗi dữ liệu | “Cần xử lý để tiếp tục đồng bộ” |
| `LOCAL_SAVE_FAILED` | Local commit thất bại | “Chưa lưu được. Hãy thử lại” |

**Đừng chỉ hiển thị spinner màu xanh.** Người dùng TalkBack/VoiceOver cần có nhãn và trạng thái có thể đọc, nhưng không nên phát announcement sau từng lần retry/backoff.

### 20.1. `202 Accepted` không phải `SYNCED`

Nếu backend xử lý bất đồng bộ và trả:

```http
HTTP/1.1 202 Accepted
Location: /operations/op-111
```

Nghĩa là request được **nhận để xử lý**, không tự chứng minh report đã tạo xong. Client cần theo dõi operation status hoặc nhận sự kiện xác nhận theo contract, rồi ghi mapping server ID.

## 21. TTL: vấn đề đặc biệt với ứng dụng offline lâu

Server thường lưu idempotency records trong một thời hạn để tiết kiệm storage. Nhưng ứng dụng di động có thể offline **nhiều ngày hoặc nhiều tuần**.

Nếu key K đã được dùng và server dọn nó sau TTL:

1. App gửi K lần 1, server commit.
2. Response mất.
3. App offline quá lâu.
4. Server xóa dedup record K.
5. App gửi lại K.
6. Nếu không có ràng buộc khác, server có thể coi là **lệnh tạo mới**.

### 21.1. Chiến lược bảo vệ dài hạn

- Công bố TTL và thời điểm bắt đầu tính.
- Dùng **client resource ID** ổn định với UNIQUE constraint có lifetime gắn nghiệp vụ.
- Có endpoint tìm/truy vấn resource theo client ID/operation ID và auth.
- Nếu cần đảm bảo mạnh, giữ operation ledger đủ lâu theo yêu cầu pháp lý/vận hành, không chỉ dựa vào cache 24 giờ.
- Với ứng dụng offline dài hạn, thiết kế reconciliation trước khi retry một key quá hạn.
- Nếu resource bị xóa/soft-delete, xác định **có được tái sử dụng client ID không**; tránh tạo lại object cũ bất ngờ.

**TTL không nên là một giả định ngầm trong client.** Nó là một phần của hợp đồng API cần test.

## 22. Đa thiết bị: hai keys khác nhau có thể vẫn cùng nghiệp vụ

Giả sử user A mở cùng tác vụ kiểm tra công trình trên điện thoại và tablet, cả hai tạo một biên bản cho **inspectionId=I-77**.

```text
Điện thoại:
  key = K1, inspectionId = I-77

Máy tính bảng:
  key = K2, inspectionId = I-77
```

Idempotency-Key chỉ dedup **K1 với K1**, **K2 với K2**. Nếu backend chấp nhận cả hai, vẫn tạo hai reports.

Nếu domain quy định **mỗi inspection chỉ có tối đa một report đang mở**, cần **ràng buộc unique nghiệp vụ**:

```sql
CREATE UNIQUE INDEX reports_one_per_inspection
    ON reports (tenant_id, inspection_id)
    WHERE deleted_at IS NULL;
```

Ví dụ index giả định schema có `inspection_id` và `deleted_at`. Nếu sản phẩm **cho phép nhiều report/inspection**, ràng buộc này sẽ sai. Quyết định phụ thuộc **bất biến nghiệp vụ**, không phải kỹ thuật idempotency thuần túy.

### 22.1. Khi nào hai hành động là thực sự khác nhau?

Hai báo cáo có cùng tiêu đề nhưng hai lần kiểm tra khác nhau **không được gộp** chỉ vì text giống hệt. Cần operation ID hoặc domain identity giúp phân biệt.

Đối với sửa cùng report từ hai thiết bị, cần **optimistic concurrency** (revision/ETag, `If-Match`), conflict resolution hoặc merge có kiểm soát. Idempotency **không thay thế** điều khiển phiên bản.

## 23. Bảo mật: key không phải chứng chỉ truy cập

Một API nhận `Idempotency-Key` không được trả report của account A cho một request từ account B chỉ vì B gửi lại cùng key.

### 23.1. Thiết kế scope và authorization

- Authenticate **mỗi request**, kể cả retry.
- Scope dedup theo tenant/account/operation type phù hợp.
- Check quyền **trước khi trả cached response** có dữ liệu nhạy cảm.
- Không dùng key tuần tự dễ đoán làm mã truy cập.
- Không chứa token, email, số điện thoại hoặc dữ liệu cá nhân trong key.
- Giới hạn độ dài, tập ký tự và số lượng key được tạo để chống resource exhaustion.
- Cân nhắc DoS: attacker gửi vô số key mới làm đầy idempotency table.
- Không log toàn bộ Authorization header, body hay report photos.
- Nếu có nhiều organization trong cùng tài khoản, tránh dùng scope quá rộng khiến dedup “đụng” giữa tổ chức.

### 23.2. Một lỗi cache nguy hiểm

```text
Request A: tenant=A, key=K → createReport A → cached response A

Request B: tenant=B, key=K → backend chỉ lookup by key
                          → trả cached response A (rò dữ liệu)
```

**Đúng:** key lookup phải nằm trong phạm vi tenant/operation, và **authorization vẫn kiểm tra**. Một ID có entropy cao không cho phép bỏ bước phân quyền.

### 23.3. Session thay đổi trong lúc worker chạy

Khi A logout và B login:

- Pending commands của A vẫn thuộc A.
- Không dùng access token của B để gửi payload A.
- Chính sách có thể tạm dừng đến khi A đăng nhập lại hoặc dùng cơ chế được cấp quyền rõ.
- Callback cũ của A không render lên UI của B.
- Nếu endpoint đã được A gọi trước logout rồi response đến muộn, ghi kết quả đúng **account-scoped local storage** hoặc bỏ qua UI theo policy.

## 24. Phân loại retry cho mobile network

| Hiện tượng | Có thể retry? | Key | Ghi chú |
| --- | --- | --- | --- |
| Offline trước khi gửi | Có khi có mạng | **Giữ nguyên** | Không biết server nhận hay chưa nếu client đã bắt đầu gửi |
| DNS/reset/timeout | Có theo API contract | **Giữ nguyên** | Có thể là unknown outcome |
| `429` | Có theo `Retry-After`/backoff | **Giữ nguyên** | Không bão request |
| `502/503/504` | Thường có thể theo chính sách | **Giữ nguyên** | Có thể có side effect phía sau gateway |
| `500` | Tùy contract idempotency/vendor | **Giữ nguyên** nếu retry hợp lệ | Có API replay cả lỗi 500 |
| `401` | Sau re-auth phù hợp | **Giữ nguyên** nếu vẫn cùng operation/account | Không dùng credential của account khác |
| `403` | Thường không retry cho đến khi quyền đổi | Không sinh key mới để vượt quyền | Lỗi quyền cần hiển thị |
| `400/422 payload mismatch` | Không retry tự động | **Không đổi key để lách lỗi** | Điều tra input/schema/operation |
| `409 in-progress` | Thường poll/backoff | **Giữ nguyên** | Phải xác nhận machine error code |
| `409/412 revision conflict` | Cần conflict resolution | Lệnh sửa sau giải quyết có thể là **ý định mới** | Idempotency không tự merge |
| `202 Accepted` | Theo dõi operation | Không POST lại mù | Theo status API |
| Server report bị xóa | Theo domain policy | Không tự tạo mới bằng retry | Tôn trọng quyền/soft delete |

### 24.1. Backoff có jitter và overall budget

Retry có giới hạn và có random jitter giúp tránh hàng nghìn máy cùng gửi khi mạng phục hồi. Worker nên tôn trọng network constraints, pin/dung lượng khi cần.

**Ví dụ quy tắc giả định**: sau lần thất bại thứ n, chờ theo exponential backoff với jitter và giới hạn max delay. Không chọn con số cố định cho mọi API; cần đọc hướng dẫn backend, `Retry-After`, độ ưu tiên và thời hạn nghiệp vụ.

### 24.2. Cancellation không rollback

Nếu người dùng đóng màn hình trong lúc POST:

- UI task có thể cancel và ngừng render.
- Server có thể tiếp tục xử lý request.
- Local outbox phải giữ trạng thái cho reconciliation.
- Không tự tạo một create command mới vì callback của task cũ không về.

## 25. Webhook và event queue: tiêu thụ trùng cũng cần idempotent

Sau khi backend tạo report, có thể phát `ReportCreated` vào queue hoặc webhook cho hệ thống phân tích.

Các hệ thống message thường có thể **giao lại cùng message**. Consumer cần dedup:

```sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Consumer thực hiện:

```text
BEGIN
  - Check/claim eventId bằng UNIQUE constraint.
  - Nếu đã xử lý, bỏ qua an toàn.
  - Nếu mới, cập nhật domain storage và ghi processed_events.
COMMIT
```

Nếu consumer còn gửi email hoặc gọi dịch vụ thanh toán **bên ngoài DB transaction**, cần downstream idempotency/reconciliation; row `processed_events` đơn lẻ không khiến email và DB cập nhật thành một giao dịch nguyên tử.

### 25.1. Event ID có thể khác semantic operation ID

Một report có thể phát nhiều event hợp lệ theo thời gian: Created, Updated, Approved. Không bỏ event Updated vì cùng reportId. Ngược lại, cùng eventId được broker giao lại không được nhân đôi side effect.

## 26. Tư duy xác minh: từng lớp phải chịu trách nhiệm

Một thiết kế end-to-end nên phân công:

| Lớp | Trách nhiệm bắt buộc |
| --- | --- |
| **UI** | Giảm double tap, biểu diễn pending/commit đúng, không phát hai ý định vô cớ |
| **ViewModel / Use case** | Chốt một command, quản lý local transaction, không đổi key khi retry |
| **Local repository** | Lưu command snapshot và mapping ID bền vững |
| **Scheduler/worker** | Đọc outbox, retry có điều kiện, chịu stop/restart mà không mất key |
| **HTTP client** | Gửi key theo contract, không tự sinh key theo attempt |
| **API backend** | Authenticate, fingerprint, enforce dedup atomically |
| **Business database** | Unique constraint và transaction bảo vệ bất biến |
| **Outbox/inbox bên server** | Giao event ít nhất một lần với consumer dedup |
| **Downstream provider** | Idempotent side effect hoặc reconciliation |
| **Observability** | Theo dõi correlation/attempt/operation và phát hiện duplicate |

Không có lớp nào đơn độc đảm bảo mọi tình huống. **Hai ranh giới đáng kiểm tra nhất** là sau local commit trước HTTP send, và sau server commit trước client nhận ack.

## 27. Những lỗi thiết kế phổ biến

**1. Sinh UUID trong `onClick` ở mọi tap.** Hai tap thành hai commands khác nhau. Cần single-flight/accepted-intent state và persistence.

**2. Sinh key mới trong retry interceptor.** Một logical operation trở thành nhiều operations.

**3. Chỉ dùng debounce.** Không bảo vệ request sau mất mạng/restart hoặc từ thiết bị khác.

**4. Dùng cùng key cho nhiều lệnh.** Payload mismatch hoặc trả cached response sai.

**5. Hash toàn bộ raw JSON mà không quy định canonicalization.** Retry bị nhận thành payload khác vì thứ tự field/whitespace.

**6. Đưa access token vào idempotency fingerprint.** Refresh token làm các attempt giống nghiệp vụ bị báo mismatch; lộ secret.

**7. Dùng key như permission.** Cached response có thể rò dữ liệu account khác.

**8. Check key bằng SELECT rồi INSERT không có UNIQUE constraint.** Hai server instances có thể tạo hai resources.

**9. Ghi idempotency record sau side effect trong transaction khác.** Server crash ở khoảng trống làm retry tạo trùng.

**10. Giữ DB transaction mở trong lúc upload file lớn hoặc gọi provider khác.** Tạo lock contention, timeout và không bao trùm external side effect.

**11. Coi `202` là đã hoàn tất.** UI báo SYNCED khi job chỉ mới được tiếp nhận.

**12. Coi timeout là thất bại remote.** Server có thể đã commit.

**13. Đánh dấu SYNCED trong `finally`.** Cleanup không phải xác nhận nghiệp vụ.

**14. Xóa outbox trước khi ghi server ID mapping.** Crash giữa hai bước làm mất khả năng reconciliation.

**15. Bỏ qua TTL.** Retry sau nhiều tuần có thể tạo resource mới.

**16. Coi WorkManager UniqueWork là server dedup.** Worker vẫn có thể gửi lại hoặc có nhiều nguồn.

**17. Không phân biệt 409 in-progress và version conflict.** Có thể retry một xung đột cần người dùng giải quyết.

**18. Nuốt 401/403 rồi lấy token tài khoản hiện tại bất kể command thuộc ai.** Có thể gửi data A dưới B.

**19. Không idempotent downstream webhook/email.** DB chỉ một report nhưng quản lý nhận hai thông báo.

**20. Dùng `reportId` để dedup mọi cập nhật.** Làm mất những chỉnh sửa hợp lệ sau lần tạo.

## 28. Thiết kế kiểm thử có tính quyết định

Không dùng `Thread.sleep(1000)` rồi hy vọng hai request đua nhau. Dùng fake transport, barrier, fault injection và DB unique constraint để **kiểm soát thứ tự**.

### 28.1. Server contract tests

- Gửi request K lần đầu, xác minh **một** resource được tạo.
- Gửi lại K với cùng payload sau commit, kết quả tham chiếu **cùng** resource.
- Gửi đồng thời 20 request K từ nhiều connections, chỉ **một transaction nghiệp vụ** commit.
- Gửi K với payload khác, nhận mismatch và không sửa resource cũ.
- Gửi K dưới tenant B, không truy cập outcome của tenant A.
- Tạo report rồi cắt kết nối **sau DB commit, trước response**; retry K.
- Crash server sau ghi business row nhưng trước response; recovery đúng.
- Với sự kiện server outbox, broker giao lại event; consumer chỉ một effect.

### 28.2. Mobile integration tests

- User nhấn Lưu hai lần trong 100ms; chỉ một accepted command local.
- App offline, lưu, kill process, mở lại và kiểm tra **key không đổi**.
- WorkManager job bị stop/restart khi mạng rớt; cùng key được gửi lại.
- iOS background upload result về sau app relaunch; task mapping tới command cũ.
- `401` trong account A, đổi B, A command không chạy bằng token B.
- `202 Accepted`, UI vẫn “đang xử lý”, không tự SYNCED.
- `429 Retry-After`, không retry liên tục.
- Key TTL hết hạn, client đối chiếu bằng clientReportId/domain key.
- Người dùng chủ động tạo hai reports giống nội dung, có **hai** keys và hai reports hợp lệ.

### 28.3. Mô phỏng network và backend race

Tạo một fake transport có các chế độ:

```text
Mode A: fail trước khi server nhận
Mode B: server commit, cắt response
Mode C: server trả 409 IDEMPOTENCY_IN_PROGRESS
Mode D: server trả 422 KEY_PAYLOAD_MISMATCH
Mode E: server trả 202 + operation status endpoint
Mode F: server trả 401 sau logout
Mode G: attempt 2 đến trước khi attempt 1 hoàn tất
Mode H: worker process restart giữa local ACK và UI update
```

**Không thể phân biệt Mode A và B chỉ từ cùng một network timeout ở client.** Test cần instrument backend/fake để chứng minh hệ thống có recovery và idempotency, không giả định kết quả.

## 29. Ma trận kiểm thử FieldReports

| ID | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| **IDEM01** | Một tap Lưu khi online | Một local command, một server report |
| **IDEM02** | Double tap trước local commit | Không tạo hai ý định vô cớ |
| **IDEM03** | Hai tap khi UI loading | Cùng thao tác không có key mới |
| **IDEM04** | App offline rồi Lưu | Local report + key/outbox commit atomically |
| **IDEM05** | App bị kill sau local commit | Key/payload khôi phục nguyên vẹn |
| **IDEM06** | Retry cùng K sau timeout | Không có report thứ hai |
| **IDEM07** | Server commit rồi cắt response | Retry K tìm lại cùng report |
| **IDEM08** | Server crash trước DB commit | Retry tạo đúng một report |
| **IDEM09** | Server crash sau commit trước response | Replay kết quả đã commit |
| **IDEM10** | 20 request đồng thời cùng K | Unique constraint ngăn double insert |
| **IDEM11** | Cùng K, body khác | Mismatch, không side effect |
| **IDEM12** | Cùng K, body giống nhưng JSON field order khác | Xử lý theo canonicalization đã công bố |
| **IDEM13** | Hai K khác nhau, payload giống | Hai ý định hợp lệ nếu domain cho phép |
| **IDEM14** | Hai devices cho cùng inspectionId có ràng buộc domain | Chỉ một report theo business invariant |
| **IDEM15** | Key reuse sau TTL | Có reconciliation, không tạo trùng ngoài ý muốn |
| **IDEM16** | Gửi key không có auth | Không vượt qua authorization |
| **IDEM17** | Tenant B gửi key của A | Không lộ cached response A |
| **IDEM18** | App A logout, B login | Outbox A không gửi bằng B token |
| **IDEM19** | HTTP 202 | Không đánh dấu SYNCED |
| **IDEM20** | HTTP 409 in-progress | Backoff/poll với K cũ |
| **IDEM21** | HTTP 409 revision conflict | Không retry mù, yêu cầu resolve |
| **IDEM22** | HTTP 422 mismatch | Chặn retry và báo lỗi lập trình/dữ liệu |
| **IDEM23** | HTTP 429 | Respect Retry-After/backoff |
| **IDEM24** | HTTP 500 vendor cache response | Theo đúng semantics vendor/API version |
| **IDEM25** | Worker Android stop/restart | Reuse K, outbox vẫn nhất quán |
| **IDEM26** | iOS process relaunch khi transfer nền | Map lại operation và key đúng |
| **IDEM27** | Gửi attachment lại | Không tạo hai attachment cho cùng intent |
| **IDEM28** | Server event delivered twice | Consumer inbox không nhân đôi effect |
| **IDEM29** | Hai legitimate edit revisions | Mỗi operation có key mới, revision hợp lệ |
| **IDEM30** | Xóa rồi gửi retry lệnh tạo cũ | Không tự tái tạo sai theo policy |
| **IDEM31** | Xóa local outbox trước server ack | Test phát hiện mất recovery |
| **IDEM32** | Storage full trước local commit | UI không báo SavedLocally |
| **IDEM33** | Server ack nhưng local update thất bại | Retry/reconcile cùng key sau recovery |
| **IDEM34** | Network proxy tự retry POST | Header key ổn định xuyên mọi attempt |
| **IDEM35** | Offline kéo dài nhiều ngày | TTL và domain dedup được kiểm chứng |
| **IDEM36** | User tạo hai reports giống nội dung có chủ đích | Không gộp sai hai ý định |
| **IDEM37** | Notification/widget mở báo cáo đã tạo | Không tự POST create do điều hướng |
| **IDEM38** | Trạng thái sync đổi giữa các phiên | UI hiện đúng account và server revision |
| **IDEM39** | Thông báo retry cập nhật liên tục | TalkBack/VoiceOver không bị spam |
| **IDEM40** | Log network lỗi | Không log token, payload, key dễ bị dùng sai |

**Lưu ý:** Đây là ma trận mẫu. Chọn rủi ro theo sản phẩm thật và xác định rõ state machine/contract trước khi đưa vào CI.

## 30. Case study: cùng một biên bản được gửi lại ba lần

### 30.1. Dữ kiện

Một nhân viên hiện trường tạo **R-204** có title “Kiểm tra khu A” và ba ảnh.

- **10:00** người dùng bấm Lưu khi offline.
- App tạo `localReportId=local-204`, `operationId=K-204` (giả định mã ví dụ), commit report/outbox.
- **10:10** có mạng, worker gửi POST với K-204.
- Backend commit report server `srv-901`.
- Response bị mất; client ghi `REMOTE_UNKNOWN`.
- **10:12** worker gửi lại K-204.
- **10:15** app bị OS kill và được tạo lại.
- **10:18** worker tiếp tục từ outbox; nếu chưa ack, có thể gửi K-204 lần nữa.

### 30.2. Bài toán

Không có cơ chế idempotency, ba lần gửi có thể tạo `srv-901`, `srv-902`, `srv-903`.

Với contract đúng:

```text
Attempt 1: K-204 → create srv-901, commit K-204 outcome.
Attempt 2: K-204 → replay srv-901.
Attempt 3: K-204 → replay srv-901 (nếu key còn hiệu lực)
                   hoặc reconcile clientReportId ổn định.
```

Đồng thời:

- Local report không bị xóa.
- Mỗi lần attempt có `httpAttemptId` riêng để debug.
- `serverReportId` chỉ map tới `srv-901`.
- K-204 không được tái sử dụng khi người dùng tạo **R-205**.
- Nếu người dùng cập nhật R-204 sau create, sinh **operation K-205** cho update và quản lý revision.

### 30.3. Kiểm tra trường hợp ảnh đính kèm

Nếu ba ảnh được upload qua endpoint riêng:

- Mỗi attachment có **attachment intent ID** ổn định.
- Retry cùng ảnh không tạo attachment row thứ hai.
- Server kiểm tra cùng parent report, quyền và checksum/fingerprint.
- Nếu ảnh upload xong nhưng callback mất, query/replay cùng ID.
- Khi hoàn tất toàn bộ thành phần bắt buộc mới chuyển trạng thái nghiệp vụ phù hợp.

Một report row không bị nhân đôi **chưa đủ** nếu email thông báo, ảnh và webhook vẫn bị gửi lặp.

### 30.4. Tiêu chí nghiệm thu

1. Sau mọi attempt, backend chỉ tồn tại **một** report theo intent K-204.
2. Ba ảnh mỗi ảnh được liên kết một lần theo domain contract.
3. Client lưu cùng K-204 qua app restart.
4. Không bao giờ dùng tài khoản B để gửi command của A.
5. UI không báo SYNCED trước ack và local reconciliation.
6. Nếu TTL của server đã hết, có đường đối chiếu bằng clientReportId/operation ledger.
7. Sự kiện downstream được dedup riêng.
8. Không log ảnh/token hoặc payload có dữ liệu riêng tư.
9. Mọi ca retry/conflict có error code, correlation và khả năng chẩn đoán.

## 31. Bài tập thực hành

### 31.1. Đề bài

Bạn thiết kế cơ chế tạo báo cáo cho **FieldReports**:

- Android dùng Kotlin/Room/Retrofit/WorkManager.
- iOS dùng Swift/URLSession/persistent store/BGTaskScheduler.
- API có `POST /api/reports`, sau đó ảnh được upload qua endpoint riêng.
- Người dùng có thể offline lâu, bị OS kill hoặc thay đổi tài khoản.
- Server hỗ trợ transaction database, idempotency record và unique constraints.
- Một số email/webhook được phát sau khi tạo report.
- API phân biệt `201`, `202`, `409 IDEMPOTENCY_IN_PROGRESS`, `409 VERSION_CONFLICT`, `422 KEY_PAYLOAD_MISMATCH`, `401`, `403` và `429`.

**Thiết kế sai hiện tại:**

```text
onSaveClick:
    operationKey = randomUUID()
    POST report
    if timeout:
        operationKey = randomUUID()
        POST report lần nữa
    show "Đã đồng bộ"

Background worker:
    enqueue mỗi lần app resume
    gửi tất cả report có trạng thái PENDING
    không có unique work
    không lưu key trong database

Server:
    if not exists(key):
        insertReport()
        insertKey()

Webhook consumer:
    mỗi event nhận được thì gửi một email
```

### 31.2. Yêu cầu

1. Chỉ ra **ít nhất 12 vấn đề**, phân loại ở UI, mobile data layer, HTTP, backend, message consumer và bảo mật.
2. Giải thích các ID: localReportId, operationId/idempotencyKey, serverReportId, eventId, attemptId và correlationId.
3. Thiết kế Room/outbox schema lưu key và payload snapshot theo account.
4. Mô tả một transaction local ghi draft + outbox; giải thích cách phục hồi sau process kill.
5. Viết giao diện Retrofit `@Header("Idempotency-Key")` và cách truyền **cùng key** từ outbox.
6. Viết Swift URLSession request dùng key đã lưu, không sinh lại trong send function.
7. Vẽ state machine từ SAVED_LOCALLY đến SYNCED/REMOTE_UNKNOWN.
8. Sửa backend dedup bằng UNIQUE constraint và transaction; giải thích race giữa hai server instances.
9. Phân loại 409 in-progress và 409 version conflict bằng machine error code.
10. Thiết kế cơ chế retry an toàn nếu server commit rồi response mất.
11. Giải quyết TTL khi client offline lâu hơn thời gian server giữ key.
12. Tạo consumer inbox dedup để webhook delivery lặp không phát email hai lần.
13. Nêu cơ chế bảo vệ giữa account A và B, bao gồm cached response và outbox.
14. Viết ít nhất **15 test** bao gồm double tap, concurrent requests, payload mismatch, restart, WorkManager stop, iOS background, TTL, 401/403, webhook, validation và server ack lost.
15. Đề xuất tiêu chí phát hành và telemetry an toàn.

### 31.3. Gợi ý tự đối chiếu

<details>
<summary>Mở gợi ý sau khi tự giải</summary>

**Định danh:** Một thao tác tạo mới có operationId sinh một lần; các network attempts có IDs khác nhưng key giữ nguyên. localReportId để nối local data, serverReportId do backend cấp, eventId để dedup event delivery.

**Android/iOS:** Chốt payload và key trong persistent outbox; UI chỉ nhận SavedLocally sau local transaction. WorkManager unique work chỉ tránh đặt nhiều lịch, không thay server dedup. Swift task/URLSession không sống qua process death nếu không có persistence và API nền hợp lý.

**Backend:** Ràng buộc UNIQUE `(tenant, operationType, key)` và transaction gồm tạo report + lưu outcome. Nếu side effect nằm ở hệ thống ngoài, dùng server outbox và downstream idempotency.

**Timeout:** Server có thể đã commit. Retry cùng key hoặc query trạng thái; không tự tạo ID mới. 202 chỉ có nghĩa accepted, cần chờ final state.

**Bảo mật:** Auth mỗi request, scope tenant/account, không dùng key như token. Cached outcome phải được phép truy cập, không trả data A cho B.

**Kiểm thử:** Hai requests cùng key chạy đồng thời, response mất sau commit, retry sau app restart, key hết hạn, webhook trùng, two devices/domain constraint, local storage full, server response 409/422/401/429, offline và account switch.

</details>

## 32. Checklist triển khai

- [ ] Phân biệt **ý định nghiệp vụ** với một HTTP attempt.
- [ ] Sinh key mới **một lần** khi chấp nhận thao tác mới.
- [ ] Dùng **cùng key** cho mọi retry của thao tác đó.
- [ ] Không tái sử dụng key cho payload/operation khác.
- [ ] Không chỉ dựa vào debounce, disable button hoặc WorkManager UniqueWork.
- [ ] HTTP client không tự phát sinh key mới trong retry interceptor.
- [ ] Contract API công bố header syntax, scope, TTL, fingerprint, conflict semantics và replay.
- [ ] Nhận biết bản IETF `Idempotency-Key` hiện là Internet-Draft, không tự coi mọi API cùng cú pháp.
- [ ] GET không gây side effect; PUT/DELETE dùng đúng semantics nếu được chọn.
- [ ] `POST`/`PATCH` cần cơ chế bổ sung khi có nguy cơ duplicate.
- [ ] Client lưu **snapshot payload + operationId** qua process death.
- [ ] Local report + outbox được ghi trong cùng transaction nếu cùng database.
- [ ] Các file đính kèm ngoài DB có staging/recovery.
- [ ] Backend có UNIQUE constraint ở storage dùng chung nhiều instances.
- [ ] Tạo business resource và lưu idempotency outcome **atomically** khi cùng database.
- [ ] Không chỉ SELECT-then-INSERT không khóa/unique.
- [ ] Long-running job dùng durable operation record, lease/recovery thay vì DB transaction kéo dài.
- [ ] Replay cùng key/payload không tạo effect mới.
- [ ] Key dùng với payload khác bị reject và có machine error code.
- [ ] Authorization và tenant scope được kiểm tra **cả khi replay**.
- [ ] Không log token/payload hoặc coi key là quyền truy cập.
- [ ] TTL đủ phù hợp; offline dài có reconciliation/client business ID bền.
- [ ] Chống trùng đa thiết bị bằng bất biến domain nếu nghiệp vụ yêu cầu.
- [ ] Thao tác update có revision/ETag khi cần kiểm soát xung đột.
- [ ] WorkManager/BGTaskScheduler không bị hiểu nhầm là guarantee exactly once.
- [ ] Background transfer khôi phục mapping task→operation.
- [ ] 202/REMOTE_UNKNOWN chưa được hiển thị là SYNCED.
- [ ] Retry có backoff, Retry-After, overall budget và key ổn định.
- [ ] 401/403/409/422 phân loại đúng, không retry mù.
- [ ] Server outbox/consumer inbox xử lý event được giao lại.
- [ ] Downstream email/upload cũng có idempotency hoặc reconciliation.
- [ ] Có test đồng thời, response lost, server crash, process death, TTL và account switch.
- [ ] Có telemetry/correlation an toàn và release gate ngăn giao dịch trùng.

## Tài liệu tham khảo

Tài liệu API và trạng thái Internet-Draft có thể thay đổi. Luôn ưu tiên **hợp đồng endpoint thực tế** và phiên bản thư viện/hệ điều hành của dự án.

1. [RFC 9110 — HTTP Semantics, Idempotent Methods (9.2.2)](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).
2. [IETF HTTPAPI — Idempotency-Key Header Field, draft-09, 21/11/2026](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-09) — **Internet-Draft, chưa phải RFC tại thời điểm viết**.
3. [IETF HTTPAPI — Trạng thái draft hiện hành](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/).
4. [RFC 9651 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc9651.html).
5. [RFC 9562 — UUIDs](https://www.rfc-editor.org/rfc/rfc9562.html).
6. [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html).
7. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests) — ví dụ contract vendor-specific, lưu ý API v1/v2 khác nhau.
8. [Stripe — Idempotency and low-level errors](https://docs.stripe.com/error-low-level#idempotency).
9. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
10. [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager).
11. [Android Developers — Managing work and unique work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).
12. [Android Developers — Coroutines in CoroutineWorker](https://developer.android.com/develop/background-work/background-tasks/persistent/threading/coroutineworker).
13. [Android Developers — Room transactions](https://developer.android.com/reference/androidx/room/RoomDatabaseKt).
14. [Android Developers — Room](https://developer.android.com/training/data-storage/room).
15. [Android Developers — Data layer architecture](https://developer.android.com/topic/architecture/data-layer).
16. [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession).
17. [Apple Developer — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
18. [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
19. [Apple Developer — URLRequest](https://developer.apple.com/documentation/foundation/urlrequest).
20. [Apple Developer — UUID](https://developer.apple.com/documentation/foundation/uuid).
21. [PostgreSQL — Unique constraints](https://www.postgresql.org/docs/current/ddl-constraints.html).
22. [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html).
23. [PostgreSQL — Transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html).
24. [SQLite — UPSERT](https://www.sqlite.org/lang_upsert.html).
25. [MDN — HTTP 202 Accepted](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/202).
26. [MDN — HTTP 409 Conflict](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/409).

**Ghi nhớ:** Để ngăn tạo giao dịch trùng, **không chỉ khóa nút Lưu và không chỉ thêm một header**. Phải định danh một **ý định nghiệp vụ** ổn định, lưu nó qua mất mạng và process death, retry bằng cùng key, thực thi dedup **nguyên tử tại backend**, bảo vệ bất biến dữ liệu và các side effects bên ngoài, rồi chỉ báo trạng thái theo bằng chứng đã commit. Khi timeout sau khi gửi lệnh ghi, kết quả remote có thể **chưa xác định**; idempotency và reconciliation là cách an toàn để tiếp tục.
