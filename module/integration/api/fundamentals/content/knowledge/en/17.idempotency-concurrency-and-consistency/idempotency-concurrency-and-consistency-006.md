# Phân biệt chống gửi trùng ở API với chống xử lý trùng trong nghiệp vụ

Một người dùng bấm **“Thanh toán”**, mạng chập chờn và ứng dụng không nhận được phản hồi. Ứng dụng gửi lại `POST /payments`. Gateway lại tự retry vì thấy kết nối bị ngắt. Hệ thống thanh toán đã nhận yêu cầu đầu tiên nhưng callback đến trễ, còn worker xử lý sự kiện trong queue được chạy lại sau khi crash. Nếu mọi tầng đều có khả năng gửi lại, làm thế nào bảo đảm khách hàng **không bị thu tiền hai lần**?

Có hai vấn đề liên quan nhưng **không đồng nhất**:

1. **Chống gửi trùng ở API (request deduplication / idempotent request handling):** nhận diện các lần thử lại của **cùng một yêu cầu logic**, không thực thi lại hoặc trả lời theo hợp đồng đã lưu.
2. **Chống xử lý trùng trong nghiệp vụ (business deduplication / exactly-once business effect):** bảo vệ **bất biến nghiệp vụ** như “mỗi payment intent được thu thành công tối đa một lần”, bất kể yêu cầu đến qua bao nhiêu HTTP request, khóa idempotency, worker, webhook hoặc đường tích hợp.

Một hệ thống có thể chống trùng request rất tốt nhưng vẫn thực hiện nghiệp vụ hai lần khi **cùng ý định được gửi bằng hai khóa khác nhau**. Ngược lại, database có thể ngăn ghi hai khoản thu nhờ khóa nghiệp vụ duy nhất nhưng client vẫn nhận nhiều phản hồi gây bối rối, quá nhiều lỗi hoặc retry storm nếu API không có cơ chế idempotency phù hợp.

Bài học thuộc chương **Tính lũy đẳng, đồng thời và tính nhất quán** của module `INTEGRATION_API_FUNDAMENTALS`, tập trung thiết kế API như hợp đồng giao tiếp giữa các hệ thống: phân biệt HTTP/request-response với trạng thái nghiệp vụ, xác định ranh giới retry an toàn, kết hợp transaction, khóa duy nhất, outbox/inbox, tính nhất quán và quan sát vận hành.

Các tên header, trạng thái, mã lỗi, URI, sơ đồ, bảng và ngưỡng thời gian ở đây là **ví dụ minh họa**, không phải một chuẩn API thống nhất bắt buộc. Riêng các ngữ nghĩa HTTP như tính idempotent của phương thức được xác định bởi HTTP; cách một hệ thống dùng `Idempotency-Key` và thời gian lưu record phải được mô tả trong hợp đồng cụ thể.

## 1. Hai lớp bảo vệ trả lời hai câu hỏi khác nhau

| Góc nhìn | Chống gửi trùng ở API | Chống xử lý trùng trong nghiệp vụ |
|---|---|---|
| Câu hỏi chính | “Đây có phải lần thử lại của **cùng request logic** không?” | “**Hiệu ứng nghiệp vụ này** đã được thực hiện hoặc đang thực hiện chưa?” |
| Khóa nhận diện | `Idempotency-Key`, client/request scope, request fingerprint | `paymentIntentId`, `orderId`, `externalTransactionId`, business operation ID |
| Phạm vi thời gian | Thường có cửa sổ lưu record, ví dụ 24 giờ theo policy | Theo tuổi thọ bất biến nghiệp vụ, có thể lâu hơn rất nhiều |
| Mục tiêu | Trả kết quả nhất quán khi retry, không thực thi lại cùng yêu cầu | Không phát sinh hai khoản thu/hai ledger entry cho cùng một nghiệp vụ |
| Nơi triển khai | Gateway/API service, idempotency store, request handler | Domain service, transaction database, unique constraints, ledger, consumer |
| Đầu vào trùng | Cùng khóa, cùng payload theo quy tắc fingerprint | Cùng business ID/transition dù header/payload hoặc kênh gọi khác |
| Concurrent requests | Phải claim khóa atomically hoặc xử lý trạng thái in-progress | Phải kiểm tra business invariant atomically tại điểm commit |
| Sai lầm phổ biến | Lưu response cache nhưng side effect đã bị chạy hai lần | Dùng hash payload để xem mọi giao dịch giống nhau là một |

**Điểm cốt lõi:** hai lớp nên **bổ sung**, không thay thế nhau. Một request idempotent hợp lệ vẫn phải đi qua các kiểm tra quyền, schema, trạng thái nghiệp vụ và unique constraint.

### Minh họa một vòng đời

```mermaid
flowchart TD
  A["Client POST + Idempotency-Key"] --> B["API xác thực + xác định key scope"]
  B --> C{"Record cùng key<br/>đã tồn tại?"}
  C -->|Đã hoàn tất cùng request| D["Trả kết quả đã lưu/đối soát<br/>không tạo effect mới"]
  C -->|Đang xử lý| E["Chờ, báo in-progress<br/>hoặc yêu cầu retry theo policy"]
  C -->|Khác request fingerprint| F["Từ chối sử dụng lại key sai"]
  C -->|Chưa có| G["Claim key atomically"]
  G --> H["Domain service kiểm tra<br/>business operation ID"]
  H --> I{"Hiệu ứng nghiệp vụ<br/>đã tồn tại?"}
  I -->|Có| J["Đối soát/trả kết quả hiện hành"]
  I -->|Chưa| K["Transaction: ràng buộc duy nhất<br/>+ trạng thái + kết quả"]
  K --> L["Lưu kết quả request / outbox"]
  J --> L
  L --> M["Trả response; hỗ trợ retry an toàn"]
```

Sơ đồ thể hiện **một thiết kế điển hình**; thực tế bước xác thực, claim, transaction, outbox và phản hồi cần được phối hợp để chống race/crash. Không được coi việc đọc `record chưa có` rồi mới ghi riêng lẻ là atomically claim.

## 2. Vì sao duplicate xuất hiện ngay cả khi client chỉ bấm một lần?

Không cần lỗi ứng dụng mới có trùng request. Tại hệ thống phân tán, caller thường không biết chắc server đã hoàn tất hay chưa nếu kết nối đứt đúng thời điểm.

| Nguồn trùng | Điều xảy ra | Rủi ro |
|---|---|---|
| Người dùng bấm nhiều lần | Hai lần click tạo hai HTTP request | Hai lần tạo đơn nếu không có business boundary |
| Client timeout rồi retry | Request đầu đã commit, response mất | Caller tạo operation mới nếu dùng khóa mới |
| Gateway/proxy retry | Mất kết nối phía upstream | Request thứ hai tới service khác |
| Mobile offline queue | Đồng bộ cùng command nhiều lần | Command lặp sau restart |
| Queue at-least-once delivery | Worker crash trước khi ACK | Message được giao lại |
| Webhook provider retry | Provider không nhận được 2xx hoặc callback lặp | Đối soát/thay trạng thái hai lần |
| Event replay/rebuild | Consumer đọc lại log cũ | Tác dụng ngoài không mong muốn |
| Hai worker race | Cùng xử lý một business ID | Double commit nếu không có constraint |
| Hai hệ thống tích hợp gửi cùng nghiệp vụ | Cùng `externalOrderId` qua hai API clients | Cùng đơn/lệnh bị tạo hai lần |

**Trùng vận chuyển ≠ trùng nghiệp vụ.** Hai request giống nhau về payload vẫn có thể đại diện **hai giao dịch hợp lệ khác nhau**; hai request khác nhau về payload có thể lại cùng chỉ một ý định nghiệp vụ.

## 3. Case xuyên suốt: checkout và thu tiền

Giả sử một hệ thống nhận thao tác:

```http
POST /v1/payment-intents/pi_2048/captures HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: capture-pi2048-attempt-01
Accept: application/json

{
  "amount": 250000,
  "currency": "VND",
  "captureReference": "order_2048"
}
```

Để ví dụ rõ ràng, hợp đồng quy định:

- `pi_2048` là **business payment intent** đã được xác lập.
- Nghiệp vụ chỉ cho **một capture toàn phần thành công** với intent này. Đây là **quy tắc giả định**; hệ thống hỗ trợ nhiều partial capture cần mô hình khác.
- `Idempotency-Key` định danh **một lần yêu cầu capture logic** do client chọn, không phải ID của intent.
- `captureReference` phục vụ đối chiếu đơn hàng, **không tự thay thế** `paymentIntentId` trừ khi contract định nghĩa.
- Server kiểm tra token, tenant, quyền capture và amount/currency trước khi tác động tiền.

Phản hồi thành công lần đầu:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/captures/cap_810
Cache-Control: no-store

{
  "id": "cap_810",
  "paymentIntentId": "pi_2048",
  "amount": 250000,
  "currency": "VND",
  "status": "succeeded"
}
```

Nếu response mất, client **thử lại cùng Idempotency-Key và cùng request theo quy tắc**, server không được tạo `cap_811` cho cùng lần gửi logic. Nhưng điều gì xảy ra nếu người dùng mở tab khác và gửi `Idempotency-Key: capture-pi2048-attempt-02`? **Request dedupe theo key không bắt được**, còn **business invariant theo `pi_2048` phải ngăn lần capture toàn phần thứ hai**.

### Ba request, một ý định thu tiền

| Request | Key API | Business intent | Điều phải xảy ra |
|---|---|---|---|
| Lần đầu | `attempt-01` | `pi_2048` | Tạo hoặc nhận biết kết quả capture |
| Retry sau timeout | `attempt-01` | `pi_2048` | Không chạy capture lại; phục hồi response |
| Tab khác hoặc hệ thống khác | `attempt-02` | `pi_2048` | Không có capture thứ hai; domain xử lý “đã capture” |
| Thanh toán đơn khác hợp lệ | `attempt-03` | `pi_2049` | Cho phép nếu tất cả điều kiện đáp ứng |

Ví dụ này cho thấy **Idempotency-Key không phải “khóa chống thanh toán trùng tuyệt đối”**; nó chỉ giải một lớp vấn đề.

## 4. HTTP idempotency và Idempotency-Key không đồng nghĩa

Theo ngữ nghĩa HTTP, một method được gọi **idempotent** nếu nhiều request **giống nhau** tới tài nguyên có tác dụng dự định tương đương một request. Đây là đặc tính **ngữ nghĩa method**, không phải lời hứa response byte-for-byte giống nhau.

| Method | Idempotent theo ngữ nghĩa HTTP? | Điều cần lưu ý |
|---|---|---|
| `GET` | Có; đồng thời safe | Đọc không được tạo business side effect theo thiết kế; log/metrics vẫn thay đổi |
| `HEAD` | Có; safe | Tương tự GET nhưng không có body |
| `PUT` | Có | Thay trạng thái resource tới representation mong muốn; có thể có ETag/audit mới |
| `DELETE` | Có | Xóa lại có thể trả `404` sau lần `204`; hiệu ứng dự định cuối tương đương |
| `POST` | **Không mặc định** | Có thể tạo tài nguyên hoặc hành động mới mỗi lần |
| `PATCH` | **Không mặc định** | Có patch idempotent, có patch tăng giá trị/chèn mảng không idempotent |

Ví dụ `PUT /v1/users/u17/settings` đặt `{"theme":"dark"}` thường đem tới cùng trạng thái cuối khi lặp lại. Nhưng một thao tác `POST /v1/wallets/w1/transactions` cùng amount hai lần có thể biểu thị **hai giao dịch hợp lệ**.

`Idempotency-Key` là một **cơ chế ở tầng ứng dụng/API** thường được dùng để bảo vệ các POST/PATCH có side effect. Tên header và hành vi xử lý/TTL đang hoặc đã được dùng ở nhiều hệ thống, nhưng **không tự biến mọi POST thành idempotent ở mọi tầng**. Hợp đồng API cụ thể phải quy định endpoint nào hỗ trợ, key gồm định dạng gì, cách nhận diện cùng request và response khi trùng.

### Đừng hiểu “idempotent” là “không có side effect”

Idempotent **không có nghĩa không thay đổi gì**; nó có nghĩa **lặp cùng request không tạo thêm hiệu ứng dự định so với một lần**. `DELETE` vẫn thay đổi tài nguyên, `PUT` vẫn ghi. Và kể cả API endpoint được thiết kế idempotent, các side effect phụ như event, email hoặc webhook vẫn phải kiểm soát nếu cần không xảy ra trùng.

## 5. Khóa Idempotency-Key nên đại diện cho điều gì?

Khóa nên đại diện cho **một ý định gửi request logic**, được client **giữ nguyên qua những lần retry** của chính ý định đó.

Ví dụ:

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: create-order-client-7b48
Content-Type: application/json

{"cartId":"cart_71","shippingMethod":"standard"}
```

Nếu mất response, client thử lại:

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: create-order-client-7b48
Content-Type: application/json

{"cartId":"cart_71","shippingMethod":"standard"}
```

**Không được tự sinh khóa mới cho mỗi lần retry** nếu mục đích là tiếp tục chính thao tác đã gửi. Ngược lại, khi người dùng thật sự quyết định **một thao tác mới**, client cần ý định/khóa mới theo hợp đồng.

### Scope của key

Một key như `create-order-client-7b48` không nên được xem là duy nhất **toàn bộ Internet** nếu nhiều tenant/client có thể trùng chuỗi. Server có thể xác định identity cho record bằng:

```text
(tenantId, authenticatedClientId, operationScope, idempotencyKey)
```

Trong đó `operationScope` có thể là endpoint/action hoặc một namespace do API công bố. **Chọn scope nhất quán** để tránh hai endpoint khác nhau vô tình đụng record hoặc một caller đoán key của caller khác.

### Định dạng và bảo mật

- Khóa nên có entropy đủ tốt nếu client tự sinh, ví dụ UUID ngẫu nhiên, tùy yêu cầu của hệ thống.
- Quy định chiều dài/ký tự hợp lệ và giới hạn kích thước; không cho khóa cực dài làm tăng chi phí lưu trữ.
- Không dùng mật khẩu, số thẻ, dữ liệu cá nhân hoặc token bí mật làm key.
- Không coi key là token xác thực; **cùng key không cấp quyền xem kết quả của người khác**.
- Server phải áp dụng authentication/authorization trước khi replay response nhạy cảm.
- Khóa nên được giữ đúng qua retry, nhưng **không tái sử dụng cho hai ý định nghiệp vụ khác nhau**.

## 6. Cùng key nhưng request khác: vì sao cần fingerprint?

Nếu client gửi:

```http
POST /v1/payment-intents/pi_2048/captures HTTP/1.1
Idempotency-Key: capture-001
Content-Type: application/json

{"amount":250000,"currency":"VND"}
```

rồi lại gửi:

```http
POST /v1/payment-intents/pi_2048/captures HTTP/1.1
Idempotency-Key: capture-001
Content-Type: application/json

{"amount":350000,"currency":"VND"}
```

thì **đây không phải lần retry cùng yêu cầu**; client đã thay nội dung mà vẫn dùng key cũ. Server không được âm thầm trả thành công của khoản thu 250.000 đồng như thể request 350.000 đồng được chấp nhận; cũng không nên tạo khoản thu mới bằng cùng key.

Một chính sách hợp lý là so sánh **request fingerprint** đã lưu khi claim key:

```text
requestFingerprint =
  stableEncode(method, route/target scope, normalizedRequestBody,
               semanticHeadersRelevantToOperation)
```

Lưu ý cách canonicalize payload phải được quy định; không đơn giản hash raw JSON bytes nếu whitespace hoặc thứ tự object member không mang ý nghĩa đối với contract. Ngược lại, **không được bỏ qua những field có ý nghĩa nghiệp vụ**, như amount/currency, vì có thể trộn hai thao tác khác nhau.

Khi reuse key sai, có thể trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/idempotency-key-reused",
  "title":"Idempotency key was reused with a different request",
  "status":409,
  "code":"IDEMPOTENCY_KEY_REUSED"
}
```

`409` là **một lựa chọn API hợp lý**, không phải status bắt buộc cho mọi hệ thống. Cần tài liệu hóa mã lỗi ổn định, không đưa fingerprint/secret hoặc payload của request cũ vào response.

## 7. Bốn trạng thái xử lý key và ý nghĩa của retry

Một cơ chế request-level idempotency thường có trạng thái:

| Trạng thái record | Ý nghĩa | Phản hồi khi retry cùng key và fingerprint |
|---|---|---|
| **ABSENT** | Chưa có lần xử lý nào được ghi nhận trong thời gian bảo vệ | Claim rồi thực thi |
| **IN_PROGRESS** | Có request đang xử lý hoặc chưa xác định xong | Chờ/`409`/`202`/`Retry-After` theo contract; không chạy song song |
| **COMPLETED** | Đã có kết quả cuối và đủ thông tin để replay | Trả kết quả đã lưu hoặc đối soát tài nguyên, không thực thi lại |
| **FAILED/RECONCILE_REQUIRED** | Có lỗi/chưa biết effect ngoài đã xảy ra chưa | Theo policy xác minh/truy vấn trạng thái; không tạo effect mới mù quáng |

Lựa chọn trạng thái cần gắn với **độ tin cậy thực tế của hiệu ứng**. Nếu request timeout sau khi đã gửi lệnh tới payment provider nhưng chưa nhận kết quả, việc đánh dấu `FAILED` rồi cho retry tự do có thể làm phát sinh thu tiền hai lần.

### Luồng retry sau khi response bị mất

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant DB as DB / idempotency store
    C->>A: POST capture + key K
    A->>DB: Claim K, validate request
    A->>DB: Commit capture/result + K outcome
    DB-->>A: Committed
    A--xC: 201 Created (response mất)
    Note over C: Client không biết thao tác đã thành công
    C->>A: POST capture + cùng key K
    A->>DB: Lookup K + fingerprint
    DB-->>A: COMPLETED, cap_810
    A-->>C: Replay kết quả theo contract
    Note over C: Vẫn chỉ một capture business
```

Câu trả lời replay **có thể giữ nguyên status/body/header quan trọng**, hoặc cung cấp response tương đương theo chính sách. Không hứa mọi byte hoàn toàn giống nhau: `Date`, trace ID và một số header vận hành có thể khác; nếu API hứa replay chính xác `201` và `Location`, phải lưu/thực hiện đúng hứa đó.

### Timeout ở trạng thái IN_PROGRESS

Khi request thứ hai đến lúc request thứ nhất chưa hoàn tất, **không thực thi đồng thời** chỉ vì chưa thấy `COMPLETED`. Có thể trả lỗi tạm `409 IDEMPOTENCY_REQUEST_IN_PROGRESS`, kèm hướng dẫn retry/backoff, hoặc chờ trong một khoảng giới hạn nếu hệ thống chịu được. Tên status/code cần nhất quán. `Retry-After` không buộc phải hiện diện trong mọi `409`; nếu dùng, cần tài liệu hóa.

## 8. Atomic claim: chỗ race thường bị bỏ sót

Một triển khai sai:

```typescript
// SAI: hai worker có thể cùng thấy key chưa tồn tại.
if (!(await cache.exists(key))) {
  await processPayment();
  await cache.set(key, "completed");
}
```

Nếu worker A và B cùng kiểm tra `exists` trước khi bất kỳ ai `set`, cả hai đều vào `processPayment()`. **Read-then-write không có bảo đảm nguyên tử không phải cơ chế idempotency đáng tin cậy.**

### Claim bằng unique constraint hoặc atomic primitive

Ví dụ schema:

```sql
CREATE TABLE idempotency_requests (
  tenant_id TEXT NOT NULL,
  client_id TEXT NOT NULL,
  operation TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  request_fingerprint TEXT NOT NULL,
  status TEXT NOT NULL,
  resource_id TEXT,
  http_status INTEGER,
  response_body JSONB,
  created_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (tenant_id, client_id, operation, idempotency_key)
);
```

Một transaction có thể thử INSERT và dựa vào unique constraint để chỉ có **một claimant** thành công cho cùng scope/key. Transaction còn phải định nghĩa xử lý conflict, trạng thái in-progress, timeout và recovery. Không nên giữ transaction database lâu trong lúc gọi mạng tới payment provider.

Ví dụ PostgreSQL minh họa:

```sql
INSERT INTO idempotency_requests (
  tenant_id, client_id, operation, idempotency_key,
  request_fingerprint, status, created_at, expires_at
)
VALUES (
  :tenant_id, :client_id, 'capture_payment', :key,
  :fingerprint, 'IN_PROGRESS', NOW(), :expires_at
)
ON CONFLICT DO NOTHING
RETURNING idempotency_key;
```

Nếu không insert được, server **đọc record hiện có trong đúng scope**, đối chiếu fingerprint rồi quyết định replay/in-progress/conflict. Đây là **một phần giải pháp**, chưa bảo đảm mọi side effect nguyên tử: cần kết hợp transaction nghiệp vụ, state machine và cơ chế phục hồi.

### Idempotency store là cache hay sổ trạng thái?

Nếu chỉ dùng Redis/TTL cache, mất record do restart/eviction có thể khiến request cũ chạy lại. Có thể chấp nhận ở những endpoint không có hậu quả nghiêm trọng, nhưng với tiền hoặc tài sản quan trọng phải có **bảo vệ nghiệp vụ bền vững** ngay cả khi idempotency cache bị mất. Nhiều thiết kế cần durable store hoặc liên kết trực tiếp record với transaction nghiệp vụ.

## 9. Business deduplication: bất biến phải sống lâu hơn request key

Đối với tình huống một full capture duy nhất trên payment intent:

> **Bất biến nghiệp vụ:** cùng `tenantId + paymentIntentId`, chỉ được có **một bản ghi capture thành công** thuộc loại full capture.

Đây là quy tắc **trên dữ liệu nghiệp vụ**; nó phải bảo vệ trường hợp:

- Một client gửi lại với key mới.
- Một service nội bộ gọi thẳng use case.
- Webhook hoặc queue báo cùng kết quả nhiều lần.
- Worker chạy lại sau crash.
- Hai phiên đồng thời xử lý trên hai instance.
- Idempotency record hết TTL.

Có thể mô hình hóa bằng **business operation ID duy nhất**, state machine và ràng buộc database:

```sql
-- Minh họa cho domain chỉ cho tối đa một full capture/intent.
CREATE UNIQUE INDEX uq_full_capture_per_intent
ON captures (tenant_id, payment_intent_id)
WHERE capture_type = 'FULL'
  AND status = 'SUCCEEDED';
```

Ràng buộc này bảo vệ **trạng thái cuối có một full capture thành công** theo schema giả định. Nhưng nó **không đủ một mình** để ngăn hai lệnh mạng đi tới payment provider trước khi cả hai được đánh dấu `SUCCEEDED`. Cần một **reservation/business operation record** được claim atomically trước side effect ngoài, rồi xử lý theo state machine và provider idempotency/reconciliation.

### Tránh chỉ dùng khóa request làm business key

`Idempotency-Key` thường do client chọn và có thể thay đổi. Business key do **nghiệp vụ và hệ thống xác lập**:

```text
Business effect identity:
(tenant_id, payment_intent_id, full_capture_slot)
```

hoặc một `captureOperationId` duy nhất, lưu cùng ý định capture và được truyền qua các tầng.

**Đúng ý nghĩa domain quan trọng hơn hình thức key.** Nếu cho partial capture, key `paymentIntentId` một mình quá thô vì có thể có nhiều capture hợp lệ; cần mô hình `captureOperationId`, số lần/trần tiền và business rule tương ứng.

## 10. Payload giống nhau không có nghĩa là nghiệp vụ trùng

Giả sử người dùng mua cùng một sản phẩm với cùng giá và số lượng vào hai ngày khác nhau:

```json
{"sku":"SKU-51","quantity":1,"amount":250000,"currency":"VND"}
```

Hai request có payload giống nhau **nhưng có thể là hai đơn hàng hợp lệ**. Nếu server hash payload và chặn tất cả hash trùng trong 24 giờ, khách hàng có thể không đặt được đơn thứ hai.

Ngược lại, hai request:

```json
{"paymentIntentId":"pi_2048","amount":250000,"currency":"VND"}
```

```json
{"paymentIntentId":"pi_2048","amount":250000,"currency":"VND","note":"retry from mobile"}
```

khác payload nhưng đều có thể yêu cầu **cùng một full capture trên `pi_2048`**. Domain phải chặn hiệu ứng trùng ngay cả khi request fingerprint không trùng.

### Quy tắc chọn business key

Hỏi:

1. “Cùng một nghiệp vụ” được định nghĩa bằng **ID ý định**, **số tham chiếu đối tác**, **phiếu giao dịch** hay **cấu trúc dữ liệu**?
2. Có bao nhiêu lần thực hiện **hợp lệ** với một entity? Một hay nhiều?
3. Một hành động có nhiều giai đoạn (`authorize`, `capture`, `refund`) không?
4. Nếu amount/currency thay đổi, đó là chỉnh cùng ý định hay thao tác mới bất hợp lệ?
5. Khóa có cần scope theo merchant/tenant/provider/channel không?
6. Phải giữ uniqueness trong bao lâu, và có ràng buộc pháp lý/đối soát không?
7. Khi đã xử lý, replay cùng business ID nên trả kết quả cũ hay lỗi xung đột trạng thái?

Không định nghĩa xong các câu hỏi này thì **“deduplicate theo hash”** thường là giải pháp võ đoán.

## 11. Tính duy nhất cần được cưỡng chế tại điểm commit

Giả sử hai worker cùng nhận `captureOperationId = capop_17`. Cả hai đọc thấy “chưa xử lý” rồi cùng tạo capture. Cách kiểm tra ở application:

```typescript
if (!(await db.captures.exists({ captureOperationId }))) {
  await db.captures.create({ captureOperationId, ...data });
}
```

có thể race. Cần unique constraint/transaction hoặc cơ chế đồng bộ được chứng minh.

Ví dụ bảng:

```sql
CREATE TABLE capture_operations (
  tenant_id TEXT NOT NULL,
  operation_id TEXT NOT NULL,
  payment_intent_id TEXT NOT NULL,
  amount_minor BIGINT NOT NULL,
  currency TEXT NOT NULL,
  state TEXT NOT NULL,
  provider_reference TEXT,
  created_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (tenant_id, operation_id)
);
```

Ghi chú:

- `amount_minor` là số nguyên đơn vị nhỏ nhất theo **quy tắc tiền tệ của hệ thống**; không lấy số float cho phép tính tiền chính xác.
- `operation_id` nhận diện **một business capture operation**.
- Unique theo `operation_id` là một lớp; domain full-capture còn phải ràng buộc **mỗi payment intent có tối đa một lệnh full capture đang được nhận hoặc hoàn tất**.
- Tùy nghiệp vụ, cần unique thêm trên `tenant_id, payment_intent_id, capture_type` hoặc một bảng reservation với ID intent.
- Schema không tự quyết định action có được phép hay không; vẫn phải kiểm tra quyền và vòng đời state.

### Transaction giữ cùng các ghi chép nội bộ

Nếu dùng một database nhất quán, nên cố gắng commit **cùng transaction**:

1. Claim business operation hoặc kiểm tra state có điều kiện.
2. Ghi ledger/record nghiệp vụ.
3. Ghi outbox event cần phát.
4. Ghi request idempotency outcome liên quan, nếu cùng ranh giới dữ liệu.

Khi các bảng nằm ở các database khác nhau, **không được tuyên bố atomically commit giữa chúng** chỉ vì code gọi hai hàm liên tiếp. Cần protocol, saga hoặc reconciliation phù hợp.

## 12. Một state machine cho business operation

Lập trình “nếu chưa thấy `SUCCEEDED` thì gọi provider” thường không đủ: trạng thái **đang xử lý** có thể đã gửi lệnh thu tiền rồi nhưng chưa biết kết quả.

Ví dụ state:

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Claim unique business operation
    RESERVED --> REQUESTED: Dispatch với provider key ổn định
    REQUESTED --> SUCCEEDED: Xác nhận provider + ghi ledger
    REQUESTED --> FAILED_FINAL: Provider xác nhận thất bại dứt điểm
    REQUESTED --> UNKNOWN: Timeout / response thất lạc
    UNKNOWN --> SUCCEEDED: Reconcile xác nhận thành công
    UNKNOWN --> FAILED_FINAL: Reconcile xác nhận thất bại
    UNKNOWN --> REQUESTED: Retry an toàn cùng provider key
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
```

Đây là **state machine minh họa**, không nhất thiết đúng với mọi provider hoặc mọi loại thanh toán. `FAILED_FINAL` chỉ được dùng khi có bằng chứng thất bại dứt điểm; timeout đơn thuần cần `UNKNOWN` hoặc trạng thái chờ đối soát.

Cần quy tắc:

- Ai được chuyển trạng thái nào và trong điều kiện gì?
- Có được retry cùng `operationId` không, và provider có nhận idempotency key không?
- Callback đến trước response sync thì xử lý thế nào?
- Duplicate callback có được chấp nhận là quan sát cùng trạng thái?
- Refund và chargeback là **nghiệp vụ mới** có ID riêng, không phải xóa lịch sử capture.
- Audit/ledger append-only khi cần; không âm thầm sửa tiền đã chuyển ngoài hệ thống.

## 13. Đừng đánh đồng “một HTTP response” với “một hiệu ứng cuối cùng”

Trong hệ thống phân tán, **không có cơ chế chung đơn giản** để bảo đảm mọi HTTP handler, database, queue, email và payment provider đều chỉ thực thi một lần tuyệt đối trong mọi lỗi.

Các thuật ngữ thường gặp:

| Thuật ngữ | Điều có thể bảo đảm | Giới hạn |
|---|---|---|
| **At-most-once delivery** | Không chủ động giao lặp | Có thể mất message; không tự bảo đảm nghiệp vụ thành công |
| **At-least-once delivery** | Có retry để tăng khả năng được xử lý | Consumer có thể nhận trùng |
| **Exactly-once processing** trong một phạm vi cụ thể | Có thể có bảo đảm của một hệ thống/transaction xác định | Không tự bao trùm side effect ở hệ thống ngoài |
| **Effectively-once business effect** | Dù xử lý nhiều lần, trạng thái nghiệp vụ cuối chỉ có một effect theo invariant | Cần uniqueness, idempotent consumer, reconciliation và ranh giới rõ |

Nên mô tả **bất biến quan sát được** thay vì chỉ gắn nhãn marketing “exactly once”.

Ví dụ hợp đồng rõ hơn:

> Mọi yêu cầu capture cho cùng `paymentIntentId` được ánh xạ vào tối đa một full-capture operation đang hoạt động/đã thành công. Nếu provider response bị mất, hệ thống đối soát trước khi thực hiện thêm. Client retry cùng `Idempotency-Key` không tạo yêu cầu capture mới trong thời gian bảo vệ đã công bố.

Đây là một **lời hứa có thể kiểm thử**, khác với tuyên bố mơ hồ “hệ thống không bao giờ xử lý trùng bất kỳ thứ gì”.

## 14. Webhook và queue: event delivery trùng nhưng nghiệp vụ không được trùng

Payment provider có thể gửi webhook thông báo `payment.succeeded` nhiều lần để bảo đảm hệ thống nhận được.

Ví dụ:

```http
POST /v1/webhooks/payments HTTP/1.1
Content-Type: application/json
X-Provider-Signature: <signature>

{
  "eventId": "evt_771",
  "eventType": "payment.succeeded",
  "paymentIntentId": "pi_2048",
  "providerTransactionId": "txn_900",
  "amount": 250000,
  "currency": "VND"
}
```

Consumer nên bảo vệ hai cấp:

1. **Event-level inbox dedupe:** cùng `provider + eventId` không được xử lý như event hoàn toàn mới mỗi lần provider retry.
2. **Business-level uniqueness:** một provider có thể gửi **hai event ID khác nhau** cùng mô tả `txn_900` hoặc cùng chuyển trạng thái intent. Không được ghi hai khoản thu vào ledger chỉ vì event ID khác.

### Ví dụ inbox table

```sql
CREATE TABLE webhook_inbox (
  provider TEXT NOT NULL,
  event_id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  received_at TIMESTAMPTZ NOT NULL,
  processed_at TIMESTAMPTZ,
  status TEXT NOT NULL,
  PRIMARY KEY (provider, event_id)
);
```

Unique inbox chặn event ID trùng. Khi xử lý:

- Xác minh chữ ký, timestamp/replay window và mapping tenant **trước khi tin payload**.
- Cố gắng insert/claim event một cách nguyên tử.
- Ghi thay đổi trạng thái và ledger theo business invariant.
- Đánh dấu inbox processed **cùng transaction** với hiệu ứng nội bộ nếu cùng DB.
- ACK provider theo hợp đồng **sau khi đã nhận/ghi bền vững mức cần thiết**, tránh ACK rồi mất event.
- Nếu xử lý async, có thể ACK sau khi **lưu bền vững vào inbox/queue** và tiếp tục xử lý nền; không nhất thiết chờ toàn bộ nghiệp vụ xong, tùy provider contract.

**Sai:** nhận webhook, trả 200 ngay, sau đó mới ghi vào bộ nhớ queue không bền vững; crash giữa hai bước có thể mất sự kiện dù provider không gửi lại.

### Event ID khác với business operation ID

`evt_771` là định danh **lần phát sự kiện**. `txn_900` là định danh **giao dịch provider**. `pi_2048` là **ý định thanh toán**. Chúng không thể hoán đổi tùy tiện:

```text
event ID       -> Chống xử lý lại cùng event delivery
transaction ID -> Chống ghi hai ledger entries cho cùng giao dịch provider
payment intent -> Kiểm tra invariants của ý định thanh toán
```

Một hệ thống đúng cần biết **khóa nào bảo vệ bất biến nào**.

## 15. Consumer idempotent và transactional inbox

Một queue at-least-once có thể giao cùng message hai lần khi consumer crash trước ACK. Nếu handler làm:

```typescript
// SAI: mỗi lần giao message đều tăng doanh thu.
async function onPaymentSucceeded(event: PaymentEvent) {
  await db.dailyRevenue.increment(event.amount);
  await message.ack();
}
```

thì hai deliveries có thể tăng doanh thu hai lần. Thay vì tăng trực tiếp không có guard, hãy ghi một **ledger entry có unique transaction ID** và tính tổng từ ledger hoặc cập nhật aggregate trong cùng transaction có guard.

Ví dụ SQL khái niệm:

```sql
BEGIN;

INSERT INTO payment_ledger (
  tenant_id, provider_transaction_id, amount_minor, currency
)
VALUES (
  :tenant_id, :provider_txn_id, :amount_minor, :currency
)
ON CONFLICT (tenant_id, provider_transaction_id) DO NOTHING;

-- Chỉ cập nhật aggregate/outbox nếu INSERT ở trên thực sự tạo row.
-- Phải kiểm tra affected rows trong ứng dụng hoặc dùng CTE phù hợp.

UPDATE webhook_inbox
SET status = 'PROCESSED', processed_at = NOW()
WHERE provider = :provider AND event_id = :event_id;

COMMIT;
```

Điều kiện bắt buộc là **ledger có unique constraint tương ứng**. Đoạn này không phải giải pháp hoàn chỉnh: cần claim inbox, chống race, xác minh payload, kiểm tra amount/currency và bảo đảm chỉ một consumer thực hiện work. Với lệnh `ON CONFLICT DO NOTHING`, **không được cứ tiếp tục tăng aggregate** như thể vừa tạo khoản thu mới.

### Thứ tự sự kiện cũng quan trọng

Webhook `payment.succeeded` có thể đến trước `payment.processing`. Dedup không giải quyết **out-of-order delivery**. Cần state machine hoặc version/timestamp có ý nghĩa từ nguồn đáng tin:

- Không lùi từ `SUCCEEDED` về `PROCESSING` chỉ vì một event cũ đến muộn.
- Không dùng thời gian nhận HTTP để suy ra thứ tự nghiệp vụ.
- Có thể truy vấn provider authoritative state khi thiếu sự kiện.
- Nếu event khác nhau mang cùng transition, ghi nhận không tạo effect trùng.

## 16. Outbox: commit trạng thái và ý định phát event cùng nhau

Giả sử order service cập nhật `order.status = paid` rồi publish event `OrderPaid` lên broker. Nếu DB commit thành công nhưng publish lỗi, consumer downstream không được báo. Nếu publish trước DB commit rồi transaction rollback, event có thể mô tả một trạng thái **không tồn tại**.

**Transactional outbox** giảm lỗ hổng này trong phạm vi một database:

```mermaid
sequenceDiagram
    participant A as API / Domain Service
    participant DB as Database
    participant R as Outbox relay
    participant Q as Queue
    participant C as Consumer
    A->>DB: Transaction: update order + insert outbox row
    DB-->>A: Commit
    A-->>A: Trả kết quả / lưu idempotency outcome
    R->>DB: Đọc outbox chưa phát
    DB-->>R: Event evt_881
    R->>Q: Publish evt_881
    Q-->>C: Deliver evt_881
    Note over R,Q: Relay/queue có thể retry<br/>nên event được giao trùng
    C->>C: Inbox + business dedupe
```

Outbox làm **dữ liệu và ý định phát event** cùng commit; **không đảm bảo broker hoặc consumer chỉ thấy event một lần**. Relay có thể crash ngay sau khi publish nhưng trước khi đánh dấu outbox đã gửi, rồi publish lại. Vì vậy consumer vẫn phải idempotent.

### Khi nào outbox là đủ?

Outbox có thể bảo đảm không mất **ý định phát thông điệp** khi DB commit, nếu relay được vận hành đúng. Nó không thay thế:

- Business uniqueness.
- Kiểm tra quyền và trạng thái.
- Idempotency của consumer.
- Cơ chế đối soát payment provider/email/SMS ngoài database.
- Monitoring các event tồn đọng/độc hại.

## 17. Gọi hệ thống ngoài: nơi atomicity bị chia cắt

Một API thu tiền thường phải tương tác PSP (Payment Service Provider). Không thể transaction SQL thông thường để **atomic commit** đồng thời database của mình và hệ thống PSP độc lập.

Rủi ro điển hình:

1. Server nhận capture và claim `operationId`.
2. Server gọi PSP.
3. PSP **thu tiền thành công**.
4. Response từ PSP bị timeout.
5. Server nghĩ thất bại rồi gửi **capture mới với provider key mới**.

Kết quả có thể là **hai khoản thu** nếu PSP cho phép và business invariant phía mình không bảo vệ bước tạo lệnh thứ hai.

### Thiết kế an toàn hơn

- Tạo **business capture operation ID ổn định** trước khi gọi PSP.
- Nếu PSP hỗ trợ idempotency request, truyền **một provider idempotency key ổn định** cho cùng operation. Không tự tạo key mới trên mỗi retry.
- Lưu trạng thái `REQUESTED/UNKNOWN` khi chưa chắc kết quả.
- Dùng API truy vấn giao dịch, webhook hoặc reconciliation theo `providerReference`/business ID.
- Không khởi tạo một operation khác cho cùng full-capture intent trước khi xác định tình trạng cũ.
- Ghi ledger với unique provider transaction reference khi xác nhận thành công.
- Giới hạn retry/backoff; phân biệt lỗi dứt điểm với timeout mạng.
- Giữ audit về các attempts mà không biến số attempts thành nhiều hiệu ứng tài chính.

### Ví dụ bảng đối soát

| Tình huống | Có thể kết luận gì? | Hành động đúng |
|---|---|---|
| PSP trả success + transaction ID rõ | Đã có bằng chứng thành công | Ghi/đối soát ledger theo unique transaction ID |
| PSP trả failure dứt điểm theo contract | Không được capture thành công ở lần đó | Đặt state thất bại; nghiệp vụ quyết định lần mới |
| PSP timeout sau khi nhận request | **Không biết** đã thu hay chưa | Giữ UNKNOWN, truy vấn/đối soát hoặc retry cùng provider key |
| PSP webhook success đến trước response sync | Nghiệp vụ đã có bằng chứng thành công | Đồng bộ state; response sync đến sau không được tạo effect mới |
| Hai webhooks success trùng ID | Một delivery được gửi lại | Inbox dedupe |
| Hai webhooks khác ID cùng provider transaction | Cùng effect từ hai deliveries khác | Business ledger unique constraint |
| PSP hỗ trợ partial captures | Nhiều lần capture có thể hợp lệ | Cần domain key per capture operation, không chặn mọi capture theo intent |

**Không nên gọi external side effect từ bên trong database transaction kéo dài** nếu nó giữ lock quá lâu và không thể rollback PSP. Có thể thiết kế saga/state machine để chia ranh giới nhất quán.

## 18. Ma trận điểm lỗi: chống trùng ở đâu?

| Điểm lỗi | Rủi ro nếu chỉ có API key | Lớp bảo vệ cần thêm |
|---|---|---|
| Client timeout trước khi gửi request | Có thể chưa tới server | Retry cùng key; kiểm tra trạng thái sau |
| Server commit DB nhưng response mất | Lần retry nhận kết quả sai nếu record thiếu | Lưu outcome/đối soát với entity và key |
| API claim key rồi crash trước business effect | Key kẹt IN_PROGRESS | Lease/recovery/resume an toàn theo trạng thái |
| Hai instance cùng xử lý key | Double execution nếu check-then-set | Atomic claim/unique constraint |
| Hai key khác nhau cùng payment intent | Cả hai request qua API dedupe | Business operation reservation/unique invariant |
| Idempotency record TTL hết | Request cũ có thể được coi là mới | Business uniqueness bền vững |
| DB commit rồi publish event thất bại | Consumer không biết đã thành công | Transactional outbox |
| Relay publish xong rồi crash trước ACK | Event publish trùng | Consumer inbox + business dedupe |
| Consumer commit ledger rồi crash trước queue ACK | Event được giao lại | Ledger unique, inbox transaction |
| PSP thu tiền nhưng response timeout | Có thể gọi PSP lần nữa | Provider key ổn định, UNKNOWN + reconciliation |
| Webhook khác eventId cùng transactionId | Inbox từng event đều qua | Unique business transaction reference |
| Quá nhiều retry đồng thời | Tăng tải, lock contention | Backoff/jitter, rate/concurrency budgets |
| Request hợp lệ của nghiệp vụ mới có cùng payload | False duplicate nếu dedupe bằng hash | Business ID/intent rõ ràng |
| Quyền caller bị thu hồi trước replay | Lộ response cũ nếu trả theo key bất kỳ | Recheck authorization trước khi replay |

Dòng quan trọng nhất: **không có một cache key nào tự khép kín toàn bộ đường đi từ HTTP tới database, broker và PSP.**

## 19. TTL: cửa sổ retry của API không phải tuổi thọ nghiệp vụ

Giả sử API lưu idempotency record **24 giờ** (ngưỡng minh họa). Một request tạo capture bị retry sau 25 giờ với cùng key. Record có thể không còn, nên request-level dedupe không nhận ra lần xử lý cũ. Nếu API **dựa duy nhất** vào record này, có thể tạo effect trùng.

Business invariant như “full capture này đã thành công” thường phải được bảo vệ **ít nhất bằng vòng đời dữ liệu nghiệp vụ và chính sách retention phù hợp**, không đơn giản xóa theo TTL idempotency.

### Cần công bố rõ trong hợp đồng

| Câu hỏi | Ví dụ câu trả lời của API |
|---|---|
| Client phải gửi key ở endpoint nào? | Bắt buộc cho POST capture |
| Scope key là gì? | Theo tenant + client + operation |
| Key được lưu ít nhất bao lâu? | 24 giờ theo policy được công bố |
| Sau thời gian đó thì sao? | Không hứa replay response cũ; business uniqueness vẫn được thực thi |
| Có cho dùng cùng key với payload khác? | Không; trả mã lỗi xác định |
| Retry khi đang IN_PROGRESS? | Chờ/backoff hoặc lỗi tạm đã định nghĩa |
| Replay thành công trả status/body gì? | Trả status/result đã lưu hoặc resource hiện hành theo hợp đồng |
| Lỗi validation có bị cache theo key không? | Theo policy phải xác định |
| Lỗi server tạm thời có bị cache mãi không? | Không; cần định nghĩa retry/recovery |
| Record hết hạn có thể xóa khi nào? | Theo TTL và yêu cầu kiểm toán/đối soát |

**Không nên hứa mọi response `500` sẽ được replay mãi**, bởi một lỗi tạm có thể xảy ra trước hoặc sau side effect. Hệ thống cần phân loại kết quả *chắc chắn chưa thực hiện*, *đã thực hiện* và *chưa xác định*.

## 20. Response contract khi nhận duplicate

Một API có thể chọn **replay kết quả**, **trả trạng thái hiện hành**, hoặc **từ chối xung đột** tùy tình huống. Phải phân biệt request duplicate và business duplicate.

### Trường hợp A: retry cùng key, cùng fingerprint đã hoàn tất

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: create-order-a17
Content-Type: application/json

{"cartId":"cart_71"}
```

Lần đầu `201 Created`, `Location: /v1/orders/ord_71`. Retry có thể được định nghĩa trả **`201` với cùng `Location` và body đã lưu**; đó là một contract hợp lệ.

Một API khác có thể trả `200 OK` với resource hiện tại và chỉ ra đã xử lý trước đó, nhưng cần **tài liệu hóa rõ**. Không có quy tắc HTTP chung bắt buộc status replay phải giống byte-for-byte.

### Trường hợp B: cùng key nhưng khác fingerprint

Một response ví dụ:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/idempotency-key-reused",
  "title":"Idempotency key conflicts with an earlier request",
  "status":409,
  "code":"IDEMPOTENCY_KEY_REUSED"
}
```

Client phải **sửa việc sử dụng key**, không retry vô hạn.

### Trường hợp C: key mới nhưng business intent đã xử lý

Một response minh họa:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/payment-intent-already-captured",
  "title":"Payment intent has already been captured",
  "status":409,
  "code":"PAYMENT_INTENT_ALREADY_CAPTURED",
  "paymentIntentId":"pi_2048"
}
```

Hoặc API có thể chọn **trả entity hiện hành** để consumer đối soát nếu thao tác được định nghĩa là “đảm bảo đã capture”. **Đây là khác biệt về contract nghiệp vụ**; không nên để hai instance trả lúc `201` lúc `409` ngẫu nhiên.

### Trường hợp D: request đang xử lý

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 2

{
  "type":"https://api.example.test/problems/request-in-progress",
  "title":"Request is still being processed",
  "status":409,
  "code":"IDEMPOTENCY_REQUEST_IN_PROGRESS"
}
```

Đây là **policy ví dụ**. Có API trả `202 Accepted` và resource operation để client poll, hoặc đợi trong một khoảng ngắn. Đừng yêu cầu client tự suy ra từ thông điệp tiếng Anh; dùng status/code/header ổn định.

## 21. Phân biệt duplicate với concurrency conflict và validation

Có những lỗi đều nhìn như “request đã tồn tại” nhưng bản chất khác:

| Tình huống | Bản chất | Cách xử lý |
|---|---|---|
| Cùng key, cùng request, completed | Retry duplicate | Replay/đối soát; không effect mới |
| Cùng key, khác request | Lỗi sử dụng khóa | `409`/mã conflict theo contract |
| Khác key, cùng business operation ID | Business duplicate | Từ chối effect thứ hai hoặc trả entity hiện có |
| Cùng resource, phiên bản cũ | Optimistic concurrency conflict | `412 Precondition Failed` khi `If-Match` không khớp |
| State không cho transition | Business state conflict | `409` và domain code phù hợp |
| Payload sai schema | Validation error | `400` hoặc `422` theo contract |
| Credential không hợp lệ | Authentication | `401` và challenge phù hợp |
| Credential hợp lệ nhưng không có quyền | Authorization | `403`/`404` theo policy |
| Quota retry quá nhiều | Rate limit | `429`, backoff/`Retry-After` |
| PSP kết quả chưa biết | Uncertain external outcome | UNKNOWN + reconciliation, không gán bừa FAILED |

### `If-Match` không thay thế Idempotency-Key

`If-Match` với ETag kiểm tra **phiên bản của target resource** tại thời điểm request, giúp tránh lost update. Nó không nhận diện “lần thử lại của cùng một POST tạo giao dịch” nếu target resource chưa có hoặc không dùng ETag.

Ngược lại, `Idempotency-Key` không bảo đảm two different operations trên cùng resource không xung đột phiên bản. Có thể cần **cả hai**:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-rev-7"
Idempotency-Key: change-address-a17

{"shippingAddress":{"city":"Đà Nẵng"}}
```

Nếu PATCH đã commit nhưng response mất, retry cùng key có thể replay kết quả hợp lệ; nếu không có request record và ETag đã đổi, `If-Match` cũ sẽ trả `412`, client cần đối soát để biết đó là **lần commit của chính mình hay thay đổi của người khác**.

## 22. Bảo mật: key không cấp quyền và duplicate không được rò dữ liệu

Một record idempotency có thể lưu response tạo đơn, số tiền hoặc thông tin cá nhân. Nếu caller B đoán key của caller A, server **không được trả response của A** chỉ vì key khớp.

### Các lớp bảo vệ

- **Key scope theo tenant/client/principal/operation** phù hợp hợp đồng, không chỉ chuỗi do client gửi.
- **Authentication/authorization ở mỗi request**, bao gồm cả retry được replay; không chỉ kiểm tra lần đầu.
- **Chỉ trả dữ liệu mà caller hiện được phép xem**; nếu quyền bị thu hồi, cần mapping response phù hợp.
- **Không log raw credentials, thẻ, mật khẩu hay body nhạy cảm** cùng key.
- **Không dùng hash payload làm một secret**; hash có thể lộ thông tin nếu đầu vào dễ đoán.
- Giới hạn chiều dài key, body và số key mới để chống tràn kho lưu trữ/DoS.
- Quy định TTL và retention theo quyền riêng tư; không giữ mọi response nhạy cảm vô hạn vì mục tiêu replay.
- **Mã lỗi không làm lộ existence** của payment intent/đơn thuộc tenant khác.
- Phân biệt ID do provider gửi với ID đã xác minh chữ ký; không tin webhook body chưa xác thực.

### Đụng độ key và dữ liệu cross-tenant

Nếu storage chỉ dùng `Idempotency-Key` toàn cục, client B tạo `key=abc` có thể khiến client A bị conflict hoặc lộ trạng thái xử lý. Scope đúng làm giảm lỗi này. Với những API shared client credential có nhiều end-user, còn phải xác định replay response theo **user hay client** và quyền hợp lệ thay đổi như thế nào.

### Chống lạm dụng

Kẻ tấn công có thể gửi hàng triệu key mới để chiếm storage hoặc tạo request `IN_PROGRESS` mãi. Cần quota theo client/tenant, rate limiting, chống request fingerprint đắt, TTL hợp lý, cleanup và giới hạn số operation đồng thời.

## 23. Hiệu năng và chi phí: dedupe bền vững không miễn phí

Request-level idempotency và business uniqueness thêm chi phí:

- Ghi/read index có unique constraint.
- Transaction contention khi nhiều request cùng key.
- Lưu response body hoặc resource reference.
- Worker đối soát trạng thái UNKNOWN.
- Inbox/outbox retention và relay retry.
- Cache miss khi state record không nằm gần request service.
- Truy vấn PSP để xác định hiệu ứng ngoài.

Giải pháp nên tối ưu **đúng invariant**, không chỉ tốc độ:

1. Dùng **unique key có phạm vi** rõ để index không va chạm vô nghĩa.
2. Giữ response đã lưu ở mức cần thiết; tài nguyên lớn có thể replay bằng reference và schema hợp đồng.
3. Không giữ database lock qua lời gọi mạng lâu.
4. Phân chia worker xử lý theo business key nếu hữu ích, nhưng **không dựa riêng vào partitioning** để bảo đảm uniqueness.
5. Có timeout/lease/recovery để tránh `IN_PROGRESS` kẹt vĩnh viễn.
6. Thực thi cleanup TTL mà không xóa business ledger cần retention.
7. Đặt ngưỡng rate/concurrency cho retry storm.
8. Dùng metric đo thời gian claim, tỷ lệ replay, conflict và backlog.
9. Kiểm thử tải với nhiều instance và race, không chỉ unit test một process.

### Vì sao lock in-memory không đủ?

Một mutex trong một process chỉ bảo vệ những request vào **process đó**. Với autoscaling, hai instance có bộ nhớ riêng. Nếu cần tính duy nhất trên toàn service, dùng shared durable uniqueness/transaction hoặc cơ chế phân tán được thiết kế và kiểm chứng, kết hợp business constraint. Distributed lock có thể hết hạn khi worker còn chạy; **lock thôi không thay thế invariant ở DB**.

## 24. Pseudocode: tách request handling khỏi domain invariant

Ví dụ TypeScript mức thiết kế, không phải thư viện thanh toán hoàn chỉnh:

```typescript
type CaptureCommand = {
  tenantId: string;           // Lấy từ context đã xác thực.
  paymentIntentId: string;    // Business intent, đã được kiểm tra quyền.
  amountMinor: number;
  currency: string;
  captureOperationId: string; // Định danh effect nghiệp vụ.
};

async function handleCapture(
  actor: Actor,
  idempotencyKey: string,
  command: CaptureCommand
) {
  authorize(actor, "payments.capture", command);
  validateCaptureCommand(command);

  const scope = {
    tenantId: actor.activeTenantId,
    clientId: actor.clientId,
    operation: "capture-payment"
  };
  const fingerprint = fingerprintCapture(command);

  // claimKeyAtomic là CAS/unique insert trong durable store.
  const claim = await claimKeyAtomic(scope, idempotencyKey, fingerprint);

  if (claim.kind === "MISMATCH") throw conflict("IDEMPOTENCY_KEY_REUSED");
  if (claim.kind === "IN_PROGRESS") {
    throw conflict("IDEMPOTENCY_REQUEST_IN_PROGRESS");
  }
  if (claim.kind === "COMPLETED") {
    // Recheck quyền/scope của tài nguyên trước khi replay.
    return replayAuthorizedOutcome(actor, claim);
  }

  try {
    // reserveBusinessOperation phải bảo vệ uniqueness xuyên các key
    // và xuyên nhiều instance bằng transaction/unique constraint.
    const op = await reserveBusinessOperation(command);
    const result = await processOrReconcileCapture(op);

    // Đây chỉ là sơ đồ khái niệm; outcome lưu đúng với
    // transaction/saga và crash-recovery strategy đã chọn.
    await finalizeRequestOutcome(scope, idempotencyKey, result);
    return result;
  } catch (error) {
    // Không đánh dấu FAILED dứt điểm nếu PSP outcome UNKNOWN.
    await recordRecoverableState(scope, idempotencyKey, error);
    throw mapPublicError(error);
  }
}
```

Điều mã giả **chưa thể bảo đảm** nếu chỉ copy-paste:

- Atomically commit giữa idempotency store và DB business.
- Atomically commit giữa DB và PSP.
- Cách phục hồi khi process crash sau side effect nhưng trước `finalizeRequestOutcome`.
- Signature/webhook validation, authorization đầy đủ, reconciliation.
- Exactly-once trong queue hoặc cập nhật accounting.
- Tính tương thích của các response khi key đã hết TTL.

Một bản production cần state machine, transaction boundaries, unique constraints, outbox/inbox và recovery process được thiết kế và test cụ thể.

## 25. Ví dụ triển khai tầng database có atomicity rõ hơn

Với thao tác **chỉ thay đổi dữ liệu trong cùng một relational DB**, có thể dễ đạt hiệu ứng idempotent hơn. Giả sử use case “đánh dấu voucher đã dùng một lần” và toàn bộ trạng thái nằm trong một DB:

```sql
BEGIN;

-- Đảm bảo operation ID chỉ được dùng một lần trong phạm vi tenant.
INSERT INTO voucher_redemptions (
  tenant_id, redemption_operation_id, voucher_id, customer_id
)
VALUES (
  :tenant_id, :operation_id, :voucher_id, :customer_id
)
ON CONFLICT (tenant_id, redemption_operation_id) DO NOTHING;

-- Chỉ khi INSERT thực sự tạo row mới:
--   kiểm tra voucher còn hợp lệ/có hạn mức
--   cập nhật voucher remaining_count có điều kiện
--   ghi outbox nếu cần.
-- Nếu không thỏa điều kiện, rollback toàn transaction.

COMMIT;
```

Đoạn SQL có chủ đích **không viết đầy đủ** bước cập nhật vì sẽ sai nếu không xác minh affected rows, giới hạn số lượt dùng, ownership và transaction isolation. Trong triển khai thật, cần:

- **Unique** trên operation ID để chống cùng operation chạy lặp.
- **Conditional update** trên quota (`remaining_count > 0`), hoặc locking phù hợp để chống hai operation hợp lệ dùng vượt quá số lượt.
- **Rollback** nếu không đủ điều kiện; không giữ record redemption thành công khi quota update thất bại.
- **Outbox** trong transaction nếu cần phát event.
- **Idempotency response layer** để retry không báo sai hoặc gây hiệu ứng phụ.

Ví dụ này cho thấy **chống trùng operation** và **chống race trên số lượng còn lại** là hai bất biến khác nhau, cần bảo vệ đồng thời.

## 26. Observability: đếm attempts khác đếm business effects

Nếu một giao dịch được client retry 5 lần, có thể có:

- 5 HTTP requests.
- 1 idempotency key.
- 1 business operation.
- 1 transaction được ghi sổ.
- 2 webhook deliveries.
- 1 kết quả thanh toán cuối cùng.

Dashboard chỉ nhìn request count dễ hiểu sai thành 5 giao dịch. Cần telemetry phân lớp.

| Metric / log field | Ý nghĩa |
|---|---|
| `http_requests_total` | Số lần endpoint nhận request |
| `idempotency_key_claimed_total` | Số key logic mới được nhận |
| `idempotency_replay_total` | Số lần trả kết quả cho retry |
| `idempotency_conflict_total` | Số lần reuse key sai fingerprint |
| `idempotency_in_progress_total` | Số lần request đến khi key đang xử lý |
| `business_operation_started_total` | Số operation nghiệp vụ mới |
| `business_operation_duplicate_total` | Số lần domain phát hiện effect đã có |
| `business_effect_committed_total` | Số hiệu ứng nghiệp vụ cuối được commit |
| `webhook_duplicate_delivery_total` | Số event deliveries bị lặp |
| `inbox_backlog` / `outbox_backlog` | Số message đang chờ xử lý/phát |
| `reconciliation_pending_total` | Số PSP effect chưa xác định |
| `reconciliation_age_seconds` | Độ trễ trạng thái UNKNOWN |
| `duplicate_external_charge_incidents` | Sự cố nghiệp vụ thực cần điều tra |

Đây là **tên metric ví dụ**, không phải một bộ metric chuẩn. Không dùng raw `Idempotency-Key`, transaction ID, user ID, order ID hoặc payload nhạy cảm làm **metric label** vì cardinality/riêng tư. Log có kiểm soát có thể chứa **correlation references** để đối soát, giới hạn retention và quyền truy cập.

### Phân biệt log request và audit nghiệp vụ

Một request replay thành công nên có dấu vết **request đã được replay**, nhưng **không ghi thêm một business effect**. Audit có thể lưu “user đã retry lúc X” nếu cần, song ledger thanh toán không được tăng số giao dịch vì số retries tăng.

## 27. Contract API và OpenAPI cần công bố những điều gì?

Một mô tả hợp đồng tối thiểu cho endpoint capture:

```yaml
paths:
  /v1/payment-intents/{paymentIntentId}/captures:
    post:
      summary: Request a full capture for a payment intent
      description: >
        Requests with the same Idempotency-Key and matching payload
        are treated as retries during the documented retention window.
        Each payment intent permits at most one full-capture business
        operation. Different keys do not permit duplicate capture.
      parameters:
        - in: path
          name: paymentIntentId
          required: true
          schema:
            type: string
        - in: header
          name: Idempotency-Key
          required: true
          description: >
            Client-generated logical request key. Reuse the same key
            for retries, and never reuse it for a different payload.
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [amount, currency]
              properties:
                amount:
                  type: integer
                  minimum: 1
                currency:
                  type: string
      responses:
        '201':
          description: Capture resource created or replayed as documented
        '202':
          description: Accepted for asynchronous processing, if supported
        '409':
          description: Idempotency conflict or business-state conflict
        '422':
          description: Invalid capture request
        '429':
          description: Rate limited
```

Đây là **trích đoạn minh họa** chứ không phải tài liệu OpenAPI hoàn chỉnh: thiếu security scheme, operation response schemas, status khác và nội dung mã lỗi. Trong production cần ghi rõ:

- Khóa có bắt buộc, giới hạn format, scope và TTL thế nào?
- Cùng key/cùng payload phản hồi ra sao, kể cả khi result đã xong hoặc đang chạy?
- Cùng key/khác payload bị xử lý thế nào?
- Nếu key đã hết TTL, client phải đối soát theo ID nào?
- Business operation được định danh và ràng buộc uniqueness ra sao?
- Lỗi business duplicate khác lỗi key duplicate thế nào?
- Synchronous hay asynchronous? Resource/operation status endpoint ở đâu?
- Side effect với PSP/webhook được bảo vệ và đối soát thế nào?
- Retry policy: timeout, 429/503, jitter, max attempts, deadline, idempotency.

Hợp đồng không cần tiết lộ nội bộ database, nhưng phải giúp client **không vô tình tạo request mới khi chỉ muốn retry request cũ**.

## 28. Ma trận kiểm thử tự động

### Request-level contract tests

| Test | Kỳ vọng |
|---|---|
| Gửi POST lần đầu với key K | Thực thi theo quyền, nhận business result |
| Retry cùng K + cùng fingerprint sau thành công | Không tạo effect mới; replay/đối soát kết quả đúng |
| Hai request cùng K tới hai instances đồng thời | Chỉ một claimant thực thi; request còn lại theo policy |
| Cùng K nhưng amount khác | Từ chối reuse key, không tạo capture mới |
| Cùng K nhưng khác client/tenant | Scope không bị lẫn và không rò response |
| K không hợp lệ hoặc quá dài | Trả lỗi validation phù hợp |
| Retry trong `IN_PROGRESS` | Không chạy cùng effect lần hai |
| Crash sau claim trước effect | Có recovery/lease không chạy trùng |
| Crash sau commit trước response | Retry nhận kết quả đúng, effect vẫn một |
| Lỗi mạng phía caller | Client retry cùng key, không key mới |
| Replay sau quyền bị thu hồi | Không lộ dữ liệu qua cached response |
| Request vượt rate limit | Không tạo idempotency records/side effect ngoài policy |

### Business-level tests

| Test | Kỳ vọng |
|---|---|
| Hai key API khác nhau cho cùng full payment intent | Tối đa một full capture business |
| Hai payment intents khác nhau cùng amount | Hai capture hợp lệ nếu policy cho phép |
| Cùng payload tạo hai đơn độc lập có ID ý định khác | Không gộp sai nghiệp vụ |
| Hai workers claim cùng business ID | Unique constraint/state machine chặn double effect |
| Webhook giao lặp cùng event ID | Inbox xử lý một lần về mặt effect |
| Hai event ID khác cùng provider transaction ID | Ledger có tối đa một entry cho transaction |
| Event out-of-order | Không lùi business state trái policy |
| Queue redelivery sau DB commit trước ACK | Không tăng ledger/aggregate lần hai |
| DB commit nhưng outbox relay chưa gửi | Relay có thể tiếp tục phát |
| Outbox relay publish lặp | Consumer chống duplicate |
| PSP timeout sau effect thực | UNKNOWN/reconciliation; không thu thêm tiền bằng key khác |
| PSP success webhook đến sớm | Synchronous handler không double commit |
| Record API key hết TTL | Business invariant vẫn giữ |
| Partial capture được phép | Không bị chặn nhầm bởi key quá thô |
| Hai operation tiêu quota cuối cùng | Conditional update không làm quota âm |

### Chaos/fault-injection tests

Cần chủ động mô phỏng crash/timeout ở từng ranh giới:

1. Sau khi nhận request, trước claim key.
2. Sau claim key, trước reserve business operation.
3. Sau reserve operation, trước gọi PSP.
4. Sau PSP success, trước khi API nhận response.
5. Sau DB commit, trước lưu/replay HTTP outcome.
6. Sau publish event, trước ACK outbox.
7. Sau consumer commit, trước ACK queue.
8. Khi worker đang reprocess và quyền/tenant policy thay đổi.

Ở mỗi trường hợp, kiểm tra **số business effects**, **khả năng phục hồi**, **không mất event cần thiết** và **không làm caller lặp side effect**. Chỉ test endpoint khi không có lỗi mạng là chưa đủ.

## 29. Bài tập tình huống

Giả sử API thanh toán có key request trong 24 giờ; mỗi `paymentIntentId` chỉ cho một full capture; các event provider có `eventId` và `providerTransactionId`. API dùng database có unique constraints, outbox và inbox.

**Câu 1.** Client gửi capture với key `K1`. Server đã thu tiền, response mất. Client nên retry với key nào và vì sao?

**Câu 2.** Hai request dùng `K1` và `K2` nhưng cùng `paymentIntentId`. Request-level dedupe có đủ ngăn thu hai lần không?

**Câu 3.** Hai đơn hàng độc lập cùng `amount`, `currency`, `sku` và `quantity`. Có nên deduplicate bằng hash toàn payload không?

**Câu 4.** Một client dùng cùng `K1` cho amount 250.000 rồi 350.000 đồng. Server nên phản hồi gì về việc reuse key?

**Câu 5.** Worker A và B cùng thấy `cache.exists(K1) = false`, rồi cùng chạy xử lý. Lỗi thiết kế là gì?

**Câu 6.** Idempotency record có TTL 24 giờ, request cũ retry sau 25 giờ. Bảo vệ nào phải tiếp tục ngăn full capture trùng?

**Câu 7.** Provider gửi lại cùng webhook `eventId = evt_1` ba lần. Cơ chế nào ngăn xử lý lại cùng delivery?

**Câu 8.** Provider gửi hai event `evt_1` và `evt_2` cùng `providerTransactionId = txn_9`. Inbox unique event ID đã đủ chưa?

**Câu 9.** Consumer đã ghi ledger thành công rồi crash trước khi ACK queue. Queue giao lại; làm sao không ghi doanh thu hai lần?

**Câu 10.** API đánh dấu `FAILED` ngay khi PSP timeout, rồi gọi PSP lại với key mới. Rủi ro chính là gì?

**Câu 11.** Order service commit trạng thái Paid rồi crash trước publish `OrderPaid`. Pattern nào khắc phục khả năng mất thông điệp?

**Câu 12.** Outbox relay publish event xong rồi crash trước đánh dấu delivered. Consumer cần bảo đảm gì?

**Câu 13.** `If-Match` không khớp phiên bản mới. Client được phép kết luận đây là cùng request đã commit rồi không?

**Câu 14.** Một sản phẩm chỉ còn một voucher, hai business operations hợp lệ cùng đến. Có cần bảo vệ gì ngoài unique operation ID?

**Câu 15.** User bị thu hồi quyền sau request đầu. User thử replay cùng `Idempotency-Key` để đọc response cũ. API phải làm gì?

**Câu 16.** Một PSP cho phép nhiều partial captures trên một intent. Business uniqueness `UNIQUE(paymentIntentId)` có phù hợp không?

**Câu 17.** Client gọi POST trùng ba lần, dashboard ghi nhận 3 HTTP requests. Điều đó có chứng minh có 3 giao dịch thanh toán không?

**Câu 18.** API chọn trả `409 IDEMPOTENCY_REQUEST_IN_PROGRESS`. Client nên retry như thế nào?

### Đáp án gợi ý

1. **Dùng lại `K1` và cùng request logic** trong cửa sổ bảo vệ. Nếu kết quả chưa rõ, đối soát theo operation ID; tạo key mới có thể tạo thao tác logic mới.
2. **Không.** Hai key khác nhau không bị request-level dedupe. Cần **business operation reservation/unique invariant** theo payment intent và state.
3. **Không.** Hai giao dịch có payload giống nhau vẫn có thể hợp lệ. Chọn ID ý định/đơn riêng để phân biệt.
4. **Từ chối reuse key với fingerprint khác**, ví dụ `409 IDEMPOTENCY_KEY_REUSED` theo hợp đồng; không thực thi amount mới.
5. **Race check-then-set**. Cần claim atomically bằng unique constraint/CAS và xử lý in-progress.
6. **Business uniqueness/ledger/state machine** bền vững, không dựa vào TTL request idempotency.
7. **Transactional inbox** với unique `(provider, eventId)` và ACK theo chính sách durable handling.
8. **Chưa đủ.** Hai event khác ID cùng một giao dịch; ledger cần unique theo **provider transaction ID**/business identity.
9. Dùng **unique ledger transaction key**, inbox/transaction và chỉ cập nhật aggregate khi ledger entry mới thực sự được insert.
10. PSP có thể **đã thu tiền thành công**. Timeout là UNKNOWN, cần retry cùng provider key hoặc reconcile, không tạo effect mới mù quáng.
11. **Transactional outbox** ghi event intent cùng transaction với trạng thái Paid, relay phát sau.
12. Chịu được **at-least-once delivery** qua inbox và business dedupe; outbox tự nó không bảo đảm consumer chỉ nhận một lần.
13. **Không.** `If-Match` chỉ biết resource đổi phiên bản; có thể do request khác. Cần idempotency outcome/operation status/GET đối soát.
14. **Có.** Unique operation ID chống một operation lặp; cần **conditional quota decrement/lock/isolation** để hai operation khác nhau không dùng vượt số còn lại.
15. **Kiểm tra lại quyền trước khi replay**; key không trao quyền đọc response cũ. Trả lỗi theo authz/privacy policy.
16. **Không.** Unique quá thô sẽ chặn nghiệp vụ hợp lệ. Cần `captureOperationId` riêng và giới hạn tổng tiền/các giai đoạn phù hợp.
17. **Không.** HTTP attempts, idempotency requests, business operations và committed effects là các chỉ số khác nhau; phải đo tách.
18. **Backoff/jitter, tôn trọng `Retry-After` nếu API cung cấp**, giữ cùng key/fingerprint, giới hạn attempts và dùng operation status để đối soát.

## 30. Checklist thiết kế hai lớp chống trùng

- [ ] Có định nghĩa rõ **request duplicate** và **business duplicate** theo domain.
- [ ] Client giữ nguyên `Idempotency-Key` cho retry của cùng yêu cầu logic.
- [ ] Key có format, scope theo tenant/client/operation, retention và collision policy công bố.
- [ ] Cùng key nhưng fingerprint khác bị xử lý theo lỗi ổn định; không âm thầm trả response sai.
- [ ] Claim key atomically, chặn hai instances chạy cùng effect.
- [ ] Có trạng thái **IN_PROGRESS/COMPLETED/UNKNOWN** và recovery sau crash.
- [ ] Response replay/đối soát có status, headers và body theo contract.
- [ ] Business operation có **ID ổn định**, không gộp mọi payload giống nhau thành một.
- [ ] Các invariants về số lần capture/order/refund được bảo vệ bằng transaction/unique constraint/state machine.
- [ ] Business uniqueness vẫn hiệu lực khi request idempotency record hết TTL/mất cache.
- [ ] Domain action có quyền theo tenant, actor, resource và state, kể cả khi request replay.
- [ ] Không coi `If-Match` thay thế Idempotency-Key hoặc ngược lại.
- [ ] Với PSP, external operation có provider key ổn định và đường đối soát khi outcome UNKNOWN.
- [ ] Webhook/queue dùng event ID inbox, còn ledger/business dùng transaction/operation ID riêng.
- [ ] Đánh dấu inbox processed và commit business effect atomically khi cùng DB.
- [ ] Outbox ghi ý định phát event cùng transaction business, consumer vẫn chống redelivery.
- [ ] Không hứa “exactly once” xuyên nhiều hệ thống khi chưa chứng minh phạm vi bảo đảm.
- [ ] Không ghi hai khoản thu hoặc hai aggregate increments từ retry trùng.
- [ ] Giới hạn key size, number of keys, concurrency và retry storm; không log secret/PII.
- [ ] Theo dõi HTTP attempts, key replays, business duplicates, committed effects và UNKNOWN backlog riêng.
- [ ] Đã test đồng thời nhiều instances, timeout, crash và event out-of-order/redelivery.
- [ ] TTL, reconciliation, retention và compatibility là một phần của API contract.

**Kết luận:** **Chống gửi trùng ở API** giúp client thử lại cùng request mà không lặp tác động trong cửa sổ được công bố; **chống xử lý trùng trong nghiệp vụ** bảo đảm một ý định kinh doanh không tạo ra hiệu ứng thứ hai khi request đến bằng key khác, qua queue/webhook hoặc sau khi record API hết hạn. Thiết kế đáng tin cậy cần cả hai: `Idempotency-Key` và atomic claim ở ranh giới HTTP, **business identity + unique constraints + state machine** tại điểm commit, cùng **outbox/inbox và reconciliation** khi đi qua hệ thống ngoài. Chỉ khi phân biệt rõ số lần gửi, số lần xử lý và số hiệu ứng cuối cùng, API tích hợp mới có thể retry an toàn và bảo vệ tính nhất quán lâu dài.
