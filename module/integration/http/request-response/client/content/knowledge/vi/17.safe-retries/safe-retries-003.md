# Idempotency key cho thao tác ghi và thỏa thuận với máy chủ

Một ứng dụng Orders gửi `POST /api/reservations` để giữ hàng. Máy chủ đã ghi reservation vào database, nhưng kết nối mạng bị ngắt **trước khi response đến client**. Client chỉ thấy `SocketTimeoutException` hoặc lỗi I/O; nếu gửi lại POST như một giao dịch hoàn toàn mới, nó có thể tạo **hai** reservation cho cùng một đơn. Nếu tuyệt đối không retry, đơn hàng có thể bị bỏ dở dù thao tác đã thành công. Đây là bài toán mà **idempotency key** cùng **thỏa thuận giữa client và server** giúp giải quyết.

Trong chương **Thử lại an toàn** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, bài này đi từ URI, header và phương thức HTTP đến lưu trạng thái deduplication, xử lý cạnh tranh, timeout, retry, quản lý kết nối, quan sát và kiểm thử lỗi mạng. Trọng tâm không phải chỉ thêm header `Idempotency-Key` vào request, mà là thiết kế **một logical operation duy nhất** được nhiều HTTP attempts tham chiếu mà không nhân đôi tác dụng phụ.

> **Nguyên tắc xuyên suốt:** Client tạo một key cho **một ý định ghi dữ liệu**, giữ nguyên key khi retry ý định đó; server phải ghi nhận và thực thi key bằng cơ chế nguyên tử, bền vững theo phạm vi và thời hạn đã công bố. **Header đơn lẻ không biến POST thành idempotent nếu server không thực thi hợp đồng này.**

**Bối cảnh tiêu chuẩn:** tính đến tháng 12/2026, IETF có Internet-Draft `draft-ietf-httpapi-idempotency-key-header-09`, công bố **21/11/2026** và **chưa phải RFC chính thức**. Draft đề xuất header `Idempotency-Key` cùng các lỗi như 400, 409, 422; từng nhà cung cấp API có thể có quy tắc khác về cú pháp key, thời hạn lưu, trạng thái trả về và lỗi retry được. Bài dùng draft để định hướng, nhưng triển khai thật phải tuân thủ **API contract cụ thể**. [Nguồn IETF draft](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-09).

## 1. Tình huống thất lạc phản hồi sau khi server đã commit

Giả sử Orders giữ 2 sản phẩm cho đơn `order-682`:

~~~http
POST /api/reservations HTTP/1.1
Host: inventory.example
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>
Idempotency-Key: "45d7df4b-6f94-46b4-a659-9518d9e98e6a"

{"orderId":"order-682","sku":"SKU-42","quantity":2}
~~~

Máy chủ tạo reservation `res-9001` và chuẩn bị trả:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/reservations/res-9001

{"reservationId":"res-9001","orderId":"order-682","status":"HELD"}
~~~

Nhưng lúc server đã commit thì response bị mất vì TCP reset, proxy restart, client timeout hoặc caller hủy. Từ phía client, quan sát có thể chỉ là:

~~~text
java.net.SocketTimeoutException: Read timed out
~~~

Không thể suy ra:

- “Server chưa nhận request” — có thể server đã xử lý và commit.
- “Server chắc chắn đã xử lý” — có thể lỗi trước khi server nhận đủ body.
- “Retry là an toàn vì lỗi xảy ra ở client” — thao tác có tác dụng phụ vẫn có thể bị nhân đôi.

Đây là **ambiguous outcome**: server có thể đã thành công trong khi client không có bằng chứng hoàn tất. Idempotency key cho phép client **gửi lại cùng một ý định** để hỏi server xử lý/khôi phục kết quả mà không tạo giao dịch thứ hai.

### 1.1. Sơ đồ lost response và retry đúng

~~~mermaid
sequenceDiagram
    participant O as Orders client
    participant N as Network / proxy
    participant I as Inventory API
    participant D as Idempotency ledger + DB
    O->>N: POST reservations, key K, payload P
    N->>I: POST reservations, key K, payload P
    I->>D: Đăng ký K / tạo reservation res-9001
    D-->>I: COMMITTED, outcome đã lưu
    I--xN: 201 Created (mất response)
    N--xO: Timeout / reset
    Note over O: Không biết server đã commit chưa
    O->>N: POST lại, cùng K và P
    N->>I: Cùng K và P
    I->>D: Lookup K, so fingerprint và trạng thái
    D-->>I: COMPLETED, res-9001
    I-->>O: Trả outcome cũ / kết quả tương đương
~~~

Một hệ thống đúng chỉ có **một reservation** dù có hai HTTP attempts; tùy contract, response thứ hai có thể trả cùng status/body/`Location` như lần đầu hoặc một response tương đương mô tả cùng resource. Khả năng **replay chính xác bytes** không phải mặc định của mọi nhà cung cấp.

### 1.2. Idempotency không phải “exactly-once delivery”

Mạng vẫn có thể chuyển request hai lần, client vẫn có thể bị timeout và server vẫn có thể nhận duplicate. Idempotency nhằm giữ **tác dụng nghiệp vụ** tương đương một lần, không hứa:

- HTTP request chỉ được gửi đúng một lần.
- Server function chỉ được chạy đúng một lần trong mọi crash path.
- Mọi side effect ngoài database (email, message, payment provider) tự động chỉ xảy ra một lần.
- Client luôn nhận response đúng hạn.
- Hai logical operations khác nhau nhưng tình cờ có cùng payload sẽ bị gom làm một.

Thuật ngữ chính xác hơn là **deduplicate/replay requests theo một contract được định nghĩa**, thường kết hợp unique constraint, transaction, outbox và cơ chế hòa giải trạng thái.

## 2. Idempotent theo HTTP khác với “POST có Idempotency-Key”

Theo ngữ nghĩa HTTP trong RFC 9110, một phương thức được gọi là *idempotent* khi **hiệu ứng dự kiến** trên server của nhiều request giống nhau tương đương một request. Các method `GET`, `HEAD`, `OPTIONS`, `PUT` và `DELETE` được định nghĩa là idempotent theo semantics; `POST` và `PATCH` không mặc định như vậy.

| Method / thao tác | Idempotent theo HTTP? | Có cần key trong trường hợp ghi? |
| --- | --- | --- |
| `GET /api/stocks/SKU-42` | Có, theo semantics GET | Thường không, nếu đúng là chỉ đọc |
| `PUT /api/orders/682/status` đặt thành `APPROVED` | PUT có semantics idempotent | Có thể vẫn dùng key theo contract nếu có side effects ngoài trạng thái chính |
| `DELETE /api/reservations/res-9001` | DELETE có semantics idempotent | Có thể cần key hoặc business dedup nếu gửi notification/payment |
| `POST /api/reservations` tạo resource mới | Không mặc định | **Nên có** nếu cần retry an toàn |
| `POST /api/payments` thu tiền | Không mặc định | **Rất quan trọng**: tuân theo key/contract của payment provider |
| `PATCH /api/stocks/SKU-42` tăng thêm 2 | Không mặc định | Cần bảo vệ khỏi cộng số lượng hai lần |
| `PATCH` đặt một giá trị tuyệt đối | PATCH method không mặc định idempotent | Có thể đạt semantics idempotent bằng contract rõ ràng |

**Không đồng nhất safe với idempotent:** một GET có thể được thực hiện lại vì được định nghĩa là safe/idempotent, nhưng HTTP middleware có thể ghi logs/metrics trong quá trình thực hiện. Idempotency nói tới **hiệu ứng mà client yêu cầu**, không cấm mọi thay đổi nội bộ của server.

### 2.1. PUT không giải quyết mọi duplicate side effect

Ví dụ:

~~~http
PUT /api/orders/order-682/status HTTP/1.1
Content-Type: application/json

{"status":"CONFIRMED"}
~~~

Hai lần PUT có thể đều dẫn tới `status=CONFIRMED`, phù hợp ngữ nghĩa idempotent của trạng thái tài nguyên. Nhưng nếu mỗi lần xử lý server đều gửi một email xác nhận hoặc thực hiện một charge mới, các side effects đó **không** tự được loại trừ chỉ vì method là PUT. Cần outbox/dedup hoặc contract riêng cho tác dụng phụ.

### 2.2. Key không thay business unique identifier

| Định danh | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `orderId` | `order-682` | Thực thể/ý định nghiệp vụ |
| `reservationId` | `res-9001` | Resource được server tạo |
| `Idempotency-Key` | UUID ngẫu nhiên | Nhóm các attempts của **cùng một** logical operation |
| `X-Correlation-ID` | Trace/span ID | Theo dõi request qua log/trace; không bảo đảm dedup |
| HTTP attempt ID | `attempt-2` | Phân biệt từng lần gửi trên mạng |

Không dùng correlation ID làm idempotency key chỉ vì cả hai đều là chuỗi UUID. Một distributed trace có thể chứa **nhiều** thao tác ghi khác nhau, trong khi cùng logical operation có thể được retry qua nhiều traces/process restarts.

## 3. Key được tạo lúc nào, giữ ở đâu và dùng lại ra sao?

**Một key mới cho một logical operation mới; cùng key cho mọi lần gửi lại của logical operation ấy.**

Ví dụ workflow:

~~~text
Người dùng xác nhận order-682
   |
Ứng dụng tạo operationId / UUID key K
   |
Lưu operationId, key K, payload bất biến, trạng thái PENDING
   |
HTTP attempt 1: POST /reservations, key K
   |
Read timeout sau khi server có thể đã commit
   |
Process Orders bị restart
   |
Đọc bản ghi PENDING cùng key K, payload cũ
   |
HTTP attempt 2: POST /reservations, key K
   |
Nhận res-9001, lưu COMPLETED và kết thúc workflow
~~~

Nếu client chỉ giữ key trong biến local của một method, sau restart nó không thể biết phải dùng lại key nào. Với các thao tác ghi quan trọng, nên **persist ý định/key trước khi gửi** vào outbox/workflow state hoặc bảng operation của chính hệ thống. Nếu ứng dụng là trình duyệt/mobile client, cần cân nhắc bảo quản operation ID qua reload/reconnect và tránh phát sinh key mới cho mỗi lần nhấn lại nút “Thanh toán”.

### 3.1. Chọn key khó va chạm và không lộ thông tin

Ví dụ Java:

~~~java
import java.util.UUID;

String idempotencyKey = UUID.randomUUID().toString();
// Ví dụ: 45d7df4b-6f94-46b4-a659-9518d9e98e6a
~~~

UUID v4 là lựa chọn thông dụng cho key opaque có xác suất va chạm thấp. Các hệ thống có thể dùng định danh có cấu trúc nhưng cần đảm bảo uniqueness theo **scope server yêu cầu**. Không đưa thông tin nhạy cảm như số thẻ, số điện thoại, email hay token vào key. Key không phải secret để xác thực, nhưng vẫn không nên tùy tiện ghi cùng payload cá nhân vào log.

**Key không thay đổi khi retry**:

~~~java
// SAI: Mỗi HTTP attempt tạo key mới, server tưởng là giao dịch mới.
for (int attempt = 1; attempt <= 3; attempt++) {
    sendReservation(UUID.randomUUID().toString(), request);
}

// ĐÚNG về vòng đời key: tạo trước vòng retry, giữ nguyên.
String key = UUID.randomUUID().toString();
for (int attempt = 1; attempt <= 3; attempt++) {
    sendReservation(key, request);
}
~~~

Đây là pseudocode về danh tính, **không** phải retry policy hoàn chỉnh: production còn cần lọc lỗi, deadline, backoff, giới hạn attempts, kiểm tra replayability của body và trạng thái giao dịch. Hàm `sendReservation` do ứng dụng định nghĩa.

### 3.2. Không dùng lại key cho ý định mới

Hai request cùng payload nhưng là **hai giao dịch hợp lệ** phải có hai key khác nhau:

~~~text
Operation A: order-682 giữ 2 SKU-42 -> key K1
Operation B: order-683 giữ 2 SKU-42 -> key K2
Retry của A                       -> key K1 (không đổi)
Thay đổi số lượng A từ 2 thành 3   -> phải có contract rõ:
                                       ý định mới/key mới hoặc 422,
                                       không được âm thầm reuse K1.
~~~

Một common bug là tạo key từ hash payload. Khi hai khách hàng cùng mua sản phẩm giống nhau, hash có thể giống nhau và khiến server **gộp nhầm hai đơn hợp lệ**. Hash payload nên dùng làm **fingerprint kiểm tra mismatch**, không thay thế key định danh ý định.

## 4. Thỏa thuận client–server: key được hiểu trong phạm vi nào?

Một API chỉ ghi “hãy gửi `Idempotency-Key`” là **chưa đủ**. Client và server cần tài liệu hợp đồng nêu rõ:

| Thành phần hợp đồng | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| API áp dụng | Endpoint/method nào bắt buộc có key? | `POST /api/reservations` |
| Định dạng header | `Idempotency-Key` Structured Field hay provider-specific? | UUID string, giới hạn length |
| Scope uniqueness | Key là duy nhất theo toàn service, tenant, account, route hay operation type? | `(tenantId, operationType, key)` |
| Payload match | Server so body bytes hay business fields đã chuẩn hóa? | Hash của request canonical |
| Key retention | Giữ bao lâu? Sau hết hạn có thể bị dùng như key mới không? | 24 giờ chỉ là ví dụ |
| Result replay | Trả nguyên status/body/headers hay trả kết quả tương đương? | 201/`res-9001` |
| In-flight collision | Request thứ hai đến khi request đầu đang chạy làm gì? | 409 + chỉ dẫn backoff |
| Mismatch | Cùng key, payload khác xử lý ra sao? | 422 hoặc provider-specific error |
| First failure | Cache 4xx? 5xx? retryable transient? | Quy định theo trạng thái commit |
| Timeouts/network loss | Khi không chắc server đã ghi, client hỏi lại thế nào? | Retry cùng key / GET status |
| Auth & tenancy | Caller chỉ được xem kết quả thuộc quyền nào? | Kiểm tra auth trước replay |
| Side effects downstream | Làm sao tránh gửi event/charge hai lần? | Outbox + downstream key |
| Observability | Ghi log operation/key hash thế nào? | Correlation ID, key hash/truncated |

**Ký hợp đồng phải nói rõ client phải làm gì sau từng loại response.** Ví dụ 409 “đang xử lý” không đồng nghĩa 409 “xung đột nghiệp vụ vĩnh viễn”; nếu cùng dùng status 409, cần có `error code` hoặc Problem Details `type` để phân biệt.

### 4.1. IETF draft -09 và provider-specific syntax

IETF `draft-ietf-httpapi-idempotency-key-header-09` định nghĩa giá trị header theo **HTTP Structured Fields, kiểu String**, nên ví dụ giao thức trong draft dùng dạng **có dấu ngoặc kép**:

~~~http
Idempotency-Key: "45d7df4b-6f94-46b4-a659-9518d9e98e6a"
~~~

Trong nhiều API thương mại, header cùng tên hoặc `idempotency-key` được tài liệu provider thể hiện dưới dạng UUID **không có dấu ngoặc kép**. Không tự ý thêm/bỏ dấu ngoặc kép hoặc mã hóa lại key khi gọi một provider hiện hữu: **hợp đồng endpoint thực tế quyết định cú pháp**. HTTP header name không phân biệt chữ hoa/thường, nhưng giá trị opaque key cần được giữ chính xác theo quy tắc so sánh của server.

Vì draft vẫn đang trong quá trình tiêu chuẩn hóa (tháng 12/2026), không được mô tả các hành vi của nó là bắt buộc chung cho mọi HTTP API. [Nguồn IETF draft 21/11/2026](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-09).

## 5. Các kết quả điển hình của server

Khi server thực thi dedup theo key và fingerprint, client có thể gặp các tình huống:

| Tình huống | Trạng thái idempotency | Response gợi ý theo IETF draft | Hành động client |
| --- | --- | --- | --- |
| Key chưa tồn tại | Mới | Xử lý bình thường, 201/200/202 theo API | Lưu operation result |
| Key + payload khớp, trước đó đã hoàn tất | `COMPLETED` | Replay kết quả tương đương | Kết thúc logic, không tạo key mới |
| Key + payload khớp, request trước còn chạy | `IN_PROGRESS` | **409 Conflict** | Chờ có backoff hoặc kiểm tra status rồi retry cùng key |
| Key đã dùng nhưng payload khác | `MISMATCH` | **422 Unprocessable Content** | **Không retry y nguyên**; sửa lỗi logic/key |
| Endpoint yêu cầu key mà thiếu | `MISSING_KEY` | **400 Bad Request** | Sửa client, không retry vô nghĩa |

Trong bảng, “COMPLETED” là trạng thái của mô hình triển khai được chọn, không phải một enum bắt buộc do HTTP định nghĩa. IETF draft khuyến nghị 400/409/422 theo các trường hợp trên, nhưng provider có thể dùng status và error code khác. [Nguồn IETF draft `2.6–2.7](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-09).

### 5.1. Retry cùng key sau khi đã thành công

~~~http
POST /api/reservations HTTP/1.1
Idempotency-Key: "45d7df4b-6f94-46b4-a659-9518d9e98e6a"
Content-Type: application/json

{"orderId":"order-682","sku":"SKU-42","quantity":2}
~~~

Server đã có record `(K, fingerprint(P)) -> res-9001`:

~~~http
HTTP/1.1 201 Created
Location: /api/reservations/res-9001
Content-Type: application/json

{"reservationId":"res-9001","orderId":"order-682","status":"HELD"}
~~~

Nếu server tuyên bố **replay response**, nó có thể lưu và trả lại status/body/headers đã chọn. Nếu server tuyên bố **same outcome**, nó có thể trả 200 với cùng `reservationId`. Cả hai có thể thỏa mãn mục tiêu **không tạo thêm reservation**, nhưng phải công bố rõ vì client cần biết cách decode và đối soát.

### 5.2. Key trùng nhưng nội dung khác

~~~http
POST /api/reservations HTTP/1.1
Idempotency-Key: "45d7df4b-6f94-46b4-a659-9518d9e98e6a"
Content-Type: application/json

{"orderId":"order-682","sku":"SKU-42","quantity":3}
~~~

Khác `quantity: 2` của lần đầu. Máy chủ có fingerprint sẽ phát hiện mismatch và trả lỗi, ví dụ:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://inventory.example/problems/idempotency-mismatch",
  "title": "Idempotency key already belongs to a different operation",
  "status": 422
}
~~~

Đây là **lỗi người gọi thay đổi ý định nhưng reuse key cũ**, không phải lỗi network tạm thời. Không retry 422 bằng vòng lặp backoff. Nếu có nghiệp vụ đổi quantity sau khi đặt hàng, dùng endpoint sửa reservation/operation mới với key riêng và kiểm soát trạng thái hiện có.

### 5.3. Request trùng đang xử lý

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 1

{
  "type": "https://inventory.example/problems/idempotency-in-progress",
  "title": "Request with this key is still processing",
  "status": 409
}
~~~

Header `Retry-After` trong ví dụ là lựa chọn **của API cụ thể**, không phải yêu cầu bắt buộc từ IETF draft. Client cần tôn trọng deadline, không bắn hàng nghìn retries liên tiếp; nếu server có `GET /operations/{id}`, ưu tiên theo dõi trạng thái thay vì liên tục gửi lại POST.

## 6. Máy chủ phải thực thi idempotency bằng trạng thái bền vững và nguyên tử

Một key chỉ hữu ích nếu server có thể trả lời ba câu hỏi một cách đáng tin:

1. Key này đã từng được nhận trong **scope xác thực phù hợp** chưa?
2. Nếu có, fingerprint của request mới có **trùng với logical operation ban đầu** không?
3. Operation trước đó đã **hoàn tất**, **đang chạy**, hay **cần phục hồi**?

Một state machine khái niệm:

~~~mermaid
stateDiagram-v2
    [*] --> UNSEEN
    UNSEEN --> IN_PROGRESS: Claim key nguyên tử
    IN_PROGRESS --> COMPLETED: Commit business effect + result
    IN_PROGRESS --> TERMINAL_FAILURE: Lỗi xác định, policy cho lưu kết quả
    IN_PROGRESS --> RECOVERY_REQUIRED: Worker crash / lease hết hạn
    RECOVERY_REQUIRED --> IN_PROGRESS: Recovery có fencing / reconcile
    RECOVERY_REQUIRED --> COMPLETED: Phát hiện effect đã commit
    COMPLETED --> [*]: Hết retention theo contract
    TERMINAL_FAILURE --> [*]: Hết retention theo contract
~~~

`UNSEEN` và các nhãn là tên khái niệm, không phải enum của IETF. Có thể dùng schema khác, nhưng **phải có cơ chế chống race giữa hai request đồng thời**.

### 6.1. Vì sao check-then-insert đơn giản là sai?

~~~java
// SAI: hai requests đồng thời đều có thể đọc "không có key".
if (!repository.existsByKey(key)) {
    createReservation();  // Tác dụng phụ xảy ra trước khi bảo vệ key.
    repository.saveKey(key);
}
~~~

Interleaving gây duplicate:

~~~text
Request A                         Request B
---------                         ---------
SELECT key K: không có
                                  SELECT key K: không có
INSERT reservation A
                                  INSERT reservation B
INSERT idempotency K
                                  INSERT idempotency K: unique violation
~~~

Unique violation ở **bước cuối** không làm reservation B tự biến mất nếu reservation đã commit độc lập. Phải **claim key nguyên tử trước tác dụng phụ**, và kết hợp commit business effect với kết quả idempotency trong cùng consistency boundary khi có thể.

### 6.2. Claim key bằng unique constraint

Một thiết kế với relational database có khóa duy nhất:

~~~sql
-- Minh họa PostgreSQL; không phải migration bắt buộc cho mọi hệ thống.
CREATE TABLE api_idempotency (
    tenant_id           varchar(80)  NOT NULL,
    operation_type      varchar(80)  NOT NULL,
    idempotency_key     varchar(128) NOT NULL,
    request_fingerprint char(64)     NOT NULL,
    state               varchar(24)  NOT NULL,
    business_operation_id uuid       NOT NULL,
    resource_id         varchar(120),
    response_status     integer,
    response_body       jsonb,
    lease_version       bigint       NOT NULL DEFAULT 0,
    lease_until         timestamptz,
    created_at          timestamptz  NOT NULL,
    expires_at          timestamptz  NOT NULL,
    PRIMARY KEY (tenant_id, operation_type, idempotency_key)
);

CREATE INDEX api_idempotency_expires_idx
    ON api_idempotency (expires_at);

CREATE TABLE reservations (
    reservation_id       varchar(120) PRIMARY KEY,
    tenant_id            varchar(80) NOT NULL,
    business_operation_id uuid       NOT NULL,
    order_id             varchar(120) NOT NULL,
    sku                  varchar(120) NOT NULL,
    quantity             integer      NOT NULL,
    UNIQUE (tenant_id, business_operation_id)
);
~~~

Key thực tế phải giới hạn độ dài, ký tự và scope; `tenant_id` lấy từ **principal đã xác thực**, không tin giá trị header mà caller tự khai. `business_operation_id` là định danh nghiệp vụ bền vững của ý định, giúp đối soát kể cả khi key cache hết hạn.

Thao tác claim phải dùng câu lệnh nguyên tử, chẳng hạn:

~~~sql
INSERT INTO api_idempotency (
    tenant_id, operation_type, idempotency_key,
    request_fingerprint, state, business_operation_id,
    created_at, expires_at
) VALUES (
    :tenant, 'RESERVE_STOCK', :key,
    :fingerprint, 'IN_PROGRESS', :operationId,
    now(), now() + interval '24 hours'
)
ON CONFLICT DO NOTHING
RETURNING tenant_id, operation_type, idempotency_key;
~~~

Nếu nhận được một row từ `RETURNING`, request này **đã claim thành công**. Nếu không, phải đọc record hiện tại, so fingerprint và quyết định replay, trả 409 đang xử lý hay 422 mismatch. Không được coi `ON CONFLICT DO NOTHING` là bằng chứng “request thứ hai thành công” rồi trả 201 với một resource chưa được xác định.

**24 giờ chỉ là giá trị ví dụ** để minh họa `expires_at`, không phải thời gian chuẩn áp dụng cho mọi API. TTL phải thỏa thuận bằng hợp đồng và đo với latency/retry/recovery thực tế.

### 6.3. Claim key không đủ nếu business effect commit riêng

Giả sử server:

~~~text
Transaction A: INSERT idempotency(K, IN_PROGRESS) -> commit
Transaction B: INSERT reservation res-9001 -> commit
Crash trước khi UPDATE idempotency(K, COMPLETED)
~~~

Lúc khởi động lại, ledger vẫn là `IN_PROGRESS`, nhưng reservation **đã tồn tại**. Nếu recovery xóa ledger và gọi lại nghiệp vụ không kiểm tra, sẽ tạo `res-9002`. Thiết kế đúng cần:

- Có định danh `business_operation_id` ổn định, unique constraint ở bảng nghiệp vụ.
- Khi có thể, **ghi business effect và outcome idempotency trong cùng database transaction**, để commit cùng nhau.
- Nếu claim phải commit trước để concurrent requests nhìn thấy trạng thái `IN_PROGRESS`, phần xử lý tiếp theo phải **khôi phục được** và giữ unique business operation ID.
- Nếu side effect nằm ở database/service khác, dùng outbox/workflow/đối soát, không kỳ vọng một transaction nội bộ bảo đảm atomicity xuyên nhiều hệ thống.

Một quy trình vững hơn (khái niệm):

~~~mermaid
sequenceDiagram
    participant C1 as Request đầu K
    participant C2 as Request song song K
    participant S as ReservationService
    participant DB as DB với unique key
    C1->>S: POST K, fingerprint F
    S->>DB: Claim(K,F) nguyên tử và commit nhanh
    DB-->>S: OWNED, state IN_PROGRESS
    C2->>S: POST K,F
    S->>DB: Lookup(K,F)
    DB-->>S: IN_PROGRESS
    S-->>C2: 409 in-progress
    S->>DB: Transaction: lock/validate owner, create reservation<br/>+ update COMPLETED
    DB-->>S: Commit cùng nhau, res-9001
    S-->>C1: 201 Created res-9001
~~~

Trong sơ đồ, hai bước trong transaction phải được triển khai cùng consistency boundary; `lease_version`/fencing cần bảo vệ trường hợp worker bị coi là chết nhưng thực ra vẫn đang thực thi. Nếu crash ở giữa transaction, database rollback cả business insert và update outcome. Nếu crash **sau** commit nhưng **trước** response, lần retry đọc `COMPLETED` và thấy `res-9001`.

### 6.4. Không giữ database lock quá lâu trong lúc gọi network

Không nên mở transaction rồi giữ row lock của idempotency record trong lúc chờ HTTP call tới payment provider 5–30 giây. Điều này gây pool exhaustion, deadlock và tăng contention. Với external side effects:

1. Claim operation bền vững ở DB.
2. Ghi outbox record trong transaction chứa state/ý định nghiệp vụ.
3. Worker xử lý outbox, chuyển **same stable operation ID/idempotency key** xuống dependency.
4. Lưu downstream result và hoàn tất state một cách có kiểm soát.
5. Recovery đọc operation/outbox còn dở và đối soát; không tự tạo ý định mới.

Một idempotency key ở **cửa API đầu vào** không tự bảo đảm message broker, email service hoặc payment provider chỉ nhận một event. Ranh giới downstream phải có dedup/idempotency tương ứng.

## 7. Fingerprint: phát hiện cùng key nhưng payload khác

Server không nên chỉ dựa vào key để trả outcome cũ nếu caller vô tình thay payload. Có thể lưu **request fingerprint**:

~~~text
scope = authenticatedTenantId + operationType
fingerprint = SHA-256(canonicalRepresentationOfOperation)
dedup lookup key = (scope, Idempotency-Key)
~~~

Fingerprint cần bao phủ những dữ liệu quyết định tác dụng phụ:

- HTTP operation/route tương ứng, resource ID hoặc business command type.
- Các trường body có ý nghĩa: `orderId`, `sku`, `quantity`, tiền tệ/số tiền, người nhận, điều kiện cập nhật.
- Các tham số query/path ảnh hưởng outcome.
- Những header có ngữ nghĩa nghiệp vụ như `If-Match` hoặc version nếu contract dùng.
- Scope được xác minh: tenant/account đã xác thực; không đưa vào hash từ header do người gọi tự giả.

Thông thường **không** đưa các giá trị thuần tracing như `X-Correlation-ID` hoặc bearer token đã xoay vòng vào fingerprint, vì chúng có thể đổi giữa các attempts hợp lệ mà không đổi operation. Tuy nhiên, **identity/tenant của người thực hiện** vẫn phải ràng buộc ở scope và authorization checks.

### 7.1. So sánh raw bytes hay canonical representation?

Hai body JSON này có ý nghĩa tương đương:

~~~json
{"orderId":"order-682","sku":"SKU-42","quantity":2}
~~~

~~~json
{
  "quantity": 2,
  "sku": "SKU-42",
  "orderId": "order-682"
}
~~~

Hash trực tiếp byte stream sẽ cho hai hash khác nhau vì thứ tự key/whitespace. Nếu server muốn coi hai body là cùng operation, nó phải dùng quy tắc **canonicalization** được công bố: parse JSON, chuẩn hóa thứ tự field, kiểu số/string, unicode, null/default và schema version theo luật nhất quán, rồi hash nội dung. Nếu server chọn so raw bytes, client phải gửi **cùng byte representation** ở mọi attempt và được thông báo điều này.

| Cách so | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Raw body bytes | Đơn giản, rõ ràng, không phụ thuộc serializer semantic | JSON hợp lệ cùng nghĩa nhưng khác whitespace có thể bị coi mismatch |
| Canonical JSON / business fields | Phù hợp khái niệm cùng logical operation | Dễ bug với số 2/2.0, null/default, array order, version và serializer |
| Hash chỉ một vài fields | Ít dữ liệu lưu | Bỏ sót trường quan trọng -> trả outcome của operation khác |
| Hash token/trace/headers ngẫu nhiên | Tránh ít va chạm về mặt byte | Retry hợp lệ đổi token/trace lại bị chặn |

Khi payload chứa tiền, không dùng floating-point thiếu xác định; quy định số ở đơn vị nhỏ nhất (ví dụ cents) hoặc decimal chuẩn hóa. Khi payload có danh sách items, xác định thứ tự có ảnh hưởng nghiệp vụ không. Nếu version API thay đổi schema mà cùng key cũ còn tồn tại, cần có logic so fingerprint tương thích hoặc dữ liệu gốc phục vụ replay.

### 7.2. Nếu fingerprint không được dùng?

IETF draft cho phép server không tính fingerprint, nhưng điều đó khiến server **không phát hiện được** việc key cũ được reuse cho payload mới. Khi thiết kế dịch vụ ghi quan trọng như reservation/payments, fingerprint là một hàng rào hữu ích; đồng thời kiểm tra resource/businessOperationId giúp giảm rủi ro gộp nhầm.

**Không lưu raw request body nhạy cảm vô thời hạn** chỉ để so duplicate. Nếu hash đủ phục vụ contract, lưu fingerprint/metadata tối thiểu và response đã được redacted/encrypted nếu cần. SHA-256 bảo vệ tính toàn vẹn so sánh, không biến payload dễ đoán thành bí mật; với dữ liệu có entropy thấp, cân nhắc HMAC hoặc hạn chế quyền đọc log/DB theo yêu cầu bảo mật.

## 8. In-flight requests và concurrency: 409 không chỉ là “lỗi chung”

Hai requests có thể tới gần như cùng thời điểm với cùng key và cùng payload:

~~~text
T0  Request A gửi K
T1  Server claim K = IN_PROGRESS
T2  Request B gửi K trước khi A hoàn tất
T3  Server xác định B trùng K và fingerprint
T4  Server trả 409 "operation still in progress" cho B
T5  A commit và trả 201
T6  B retry K sau backoff hoặc GET operation status
T7  Server trả outcome res-9001; không ghi lần hai
~~~

409 ở đây thường là **xung đột tạm thời do cùng logical operation đang chạy**, không phải thông báo rằng client cần tạo key mới. Việc tạo key mới để “né 409” có thể lập tức tạo duplicate.

### 8.1. Phân biệt 409 do idempotency và 409 do nghiệp vụ

~~~json
{
  "type": "https://inventory.example/problems/idempotency-in-progress",
  "title": "Operation is already processing",
  "status": 409
}
~~~

So với:

~~~json
{
  "type": "https://inventory.example/problems/out-of-stock",
  "title": "Insufficient inventory",
  "status": 409
}
~~~

Hai response cùng HTTP 409 nhưng chỉ response đầu có thể có chiến lược **backoff rồi kiểm tra/retry cùng key**. Response thứ hai là lỗi nghiệp vụ, không sửa được bằng retry ngay. Vì vậy contract nên dùng Problem Details `type` hoặc business error code rõ ràng thay vì chỉ kiểm `status == 409`.

### 8.2. Chọn chiến lược cho duplicate in-flight

| Chiến lược server | Khi phù hợp | Ưu/nhược |
| --- | --- | --- |
| Trả 409 ngay | Operation có thể chậm | Không giữ thêm server thread; client cần status query/backoff |
| Chờ kết quả cũ có timeout hữu hạn | Operation thường kết thúc rất nhanh | Caller có thể nhận kết quả ngay nhưng chiếm quota/thread/connection |
| Trả 202 Accepted + operation status URL | Tác vụ bất đồng bộ/long-running | Rõ ownership, cần polling/webhook/reconciliation |
| Đồng bộ qua lock phân tán trong thời gian dài | Ít trường hợp thật sự cần | Có nguy cơ tắc nghẽn và stale lock; phải có lease/fencing |

Chọn cách nào phải **được ghi trong API contract**, bao gồm status, `Retry-After`/poll interval, thời gian tối đa và cách truy vấn operation. Không mặc định 409 luôn retryable; tránh retry storm trong khoảng operation chưa hoàn tất.

## 9. Crash recovery: trạng thái IN_PROGRESS không được kẹt vĩnh viễn

Một idempotency record ở `IN_PROGRESS` có thể còn lại khi worker/service chết. Nếu server cứ trả 409 mãi, client không thể tiến lên; nếu server xóa record ngay và chạy lại, có thể tạo side effect trùng.

### 9.1. Lease và fencing token

Để một worker được quyền xử lý operation đang dở, server có thể dùng:

~~~text
state = IN_PROGRESS
lease_owner = worker-17
lease_until = 2026-12-11T12:01:00Z
lease_version = 7
business_operation_id = c67f... (không đổi)
~~~

Khi lease hết:

1. Recovery worker kiểm tra DB business effect bằng `business_operation_id`.
2. Nếu operation đã commit, khôi phục `COMPLETED` và trả outcome cũ.
3. Nếu chưa commit, claim quyền xử lý bằng **compare-and-swap/transaction nguyên tử**, tăng `lease_version`.
4. Worker cũ nếu thức dậy sau đó **không được phép commit** với fencing token `7` khi quyền đã lên `8`.
5. Nếu downstream đã có tác dụng phụ nhưng kết quả chưa được ghi, đối soát theo downstream operation ID/idempotency key, không tạo operation mới.

**Lease hết hạn không chứng minh work cũ không còn chạy.** Fencing hoặc DB uniqueness là bắt buộc khi có khả năng hai workers xử lý cùng operation. Không dùng một Redis lock đơn lẻ rồi tin rằng network partition không thể xảy ra.

### 9.2. Hoàn tất business effect và ledger cùng transaction

Trong một database duy nhất, bước ghi reservation và cập nhật ledger nên cùng commit:

~~~sql
BEGIN;

-- Lock đúng record đã claim, kiểm tra owner/lease_version.
SELECT state, lease_version, business_operation_id
FROM api_idempotency
WHERE tenant_id = :tenant
  AND operation_type = 'RESERVE_STOCK'
  AND idempotency_key = :key
FOR UPDATE;

-- Chỉ owner hợp lệ, chưa hoàn tất mới được ghi nghiệp vụ.
INSERT INTO reservations (
    reservation_id, tenant_id, business_operation_id,
    order_id, sku, quantity
) VALUES (
    :reservationId, :tenant, :operationId,
    :orderId, :sku, :quantity
);

UPDATE api_idempotency
SET state = 'COMPLETED',
    resource_id = :reservationId,
    response_status = 201,
    response_body = :safeResponseJson
WHERE tenant_id = :tenant
  AND operation_type = 'RESERVE_STOCK'
  AND idempotency_key = :key;

COMMIT;
~~~

**Đây là SQL minh họa cho luồng owner đã được xác thực, không phải script tự chạy an toàn khi copy-paste.** Code production phải kiểm tra `state`, `lease_version`, row count, fingerprint, tenant authorization và business constraints ngay trong transaction; bảo vệ lỗi unique constraint bằng cách truy vấn operation đã tồn tại, không phát hành reservation mới. Nếu rollback, cả reservation và trạng thái completed phải rollback; không trả 201 trước khi commit.

### 9.3. Khi tác dụng phụ nằm ở dịch vụ khác

Ví dụ Inventory service vừa ghi reservation nội bộ vừa gọi Payment provider. Một database transaction tại Inventory **không bao trùm được** việc Payment đã charge:

~~~text
Inventory: tạo reservation -> COMMITTED
Payment: charge card -> COMMITTED
Inventory: crash trước khi lưu payment result
Recovery: không biết Payment đã charge chưa
~~~

Giải pháp là **stable downstream operation ID**, idempotency key tương ứng ở Payment và reconciliation/status query; thường kết hợp transactional outbox, inbox dedup và workflow/Saga. Không hứa “exactly once xuyên microservices” chỉ nhờ idempotency ledger của Inventory.

## 10. TTL, retention và những gì xảy ra khi key hết hạn

Idempotency key cần lưu đủ lâu để bao phủ thời gian có thể retry/đối soát. Nhưng lưu vô hạn mọi raw response gây chi phí và vấn đề dữ liệu cá nhân. Hợp đồng phải nêu **thời hạn hiệu lực** và hành vi sau khi hết hạn.

| Điều kiện | Hành vi cần quy định |
| --- | --- |
| Key còn retention, operation completed | Replay/same outcome |
| Key còn retention, operation in progress | 409/202/chờ hữu hạn |
| Key đã hết retention, business operation còn tồn tại | Dùng business operation ID/unique constraint/status lookup để tránh duplicate |
| Key đã hết retention và mọi dedup state bị xóa | Request với key cũ **có thể bị coi là mới** nếu contract cho phép |
| Key expired nhưng transaction còn chạy | Không xóa “mù”; phải giữ/recover processing state |
| Privacy yêu cầu xóa body | Xóa/giới hạn response snapshot, vẫn giữ fingerprint hoặc business ref đủ cho dedup nếu hợp lệ |

### 10.1. Ví dụ rủi ro TTL

~~~text
Ngày 1, 10:00: POST payment, key K -> charge thành công
Ngày 2, 10:01: ledger K hết TTL và bị xóa
Ngày 2, 10:02: một retry muộn gửi lại K
Nếu server không còn business dedup -> charge lần hai
~~~

Vì vậy “server giữ key 24 giờ” không cho phép caller retry vô hạn trong nhiều ngày. Client phải hạn chế retry trong thời hạn công bố; sau đó **đối soát bằng order/payment ID** hoặc yêu cầu người vận hành giải quyết outcome chưa rõ. Những operation cực kỳ quan trọng thường cần business uniqueness lâu hơn TTL của HTTP request cache.

### 10.2. TTL không được chọn chỉ bằng read timeout

Nếu read timeout của một attempt là 2 giây nhưng workflow có retries, deploy restarts, queue jobs và đối soát trong 6 giờ, TTL 5 giây là quá ngắn. Các yếu tố:

- Thời gian chờ mạng, retry/backoff và deadline tổng của từng request.
- Thời gian sống của message/outbox, retry job và mobile offline queue.
- Khả năng server crash, failover, replication lag và khôi phục.
- Thời gian caller hợp lệ có thể gửi lại cùng logical operation.
- Chi phí lưu key/result và chính sách lưu dữ liệu cá nhân.

Đừng mặc định “24 giờ là chuẩn HTTP”: nhiều nhà cung cấp công bố retention khác nhau, tùy endpoint, tài khoản và phiên bản. **Bắt buộc đọc API contract thực tế.**

## 11. Client Java: tạo intent một lần và gửi cùng key qua RestClient

Ở phía client, lỗi phổ biến nhất là đặt `UUID.randomUUID()` **bên trong từng HTTP attempt** hoặc thay đổi body khi retry. Một gateway an toàn nên nhận một **intent bất biến đã được lưu bền vững**, và không tự tạo key trong hàm `reserve(...)`.

### 11.1. DTO và operation intent

~~~java
import java.util.Objects;
import java.util.UUID;

public record ReservationRequest(
        String orderId,
        String sku,
        int quantity) {
    public ReservationRequest {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(sku, "sku");
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}

public record ReservationResponse(
        String reservationId,
        String orderId,
        String status) {}

public record ReservationIntent(
        UUID operationId,
        String idempotencyKey,
        ReservationRequest request) {
    public ReservationIntent {
        Objects.requireNonNull(operationId, "operationId");
        Objects.requireNonNull(idempotencyKey, "idempotencyKey");
        Objects.requireNonNull(request, "request");
    }
}
~~~

Tại lúc người dùng xác nhận:

~~~java
ReservationIntent intent = new ReservationIntent(
        UUID.randomUUID(),
        UUID.randomUUID().toString(),
        new ReservationRequest("order-682", "SKU-42", 2));

// Trong hệ thống thực, persist intent và state trước khi gửi HTTP.
operationRepository.savePending(intent);
~~~

`operationRepository` là repository do ứng dụng triển khai. Trường hợp process crash, worker đọc intent này từ storage rồi gửi lại **chính request và key cũ**. `operationId` là khóa bền vững để đối soát local workflow và có thể được gửi tới downstream nếu contract cho phép.

### 11.2. Gateway RestClient — truyền key từ intent

~~~java
import java.util.List;
import java.util.Objects;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class InventoryReservationGateway {
    private final RestClient client;

    public InventoryReservationGateway(RestClient client) {
        this.client = Objects.requireNonNull(client);
    }

    public ReservationResponse reserve(
            ReservationIntent intent, String accessToken) {
        Objects.requireNonNull(intent);
        Objects.requireNonNull(accessToken);

        // Ví dụ dùng IETF draft Structured Field String.
        // Với provider đang dùng key raw, theo contract provider thay vì thêm quotes.
        String headerValue = "\"" + intent.idempotencyKey() + "\"";

        ReservationResponse result = client.post()
                .uri("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer " + accessToken)
                .header("Idempotency-Key", headerValue)
                .body(intent.request())
                .retrieve()
                .body(ReservationResponse.class);

        if (result == null || result.reservationId() == null) {
            throw new IllegalStateException(
                    "Inventory returned no reservation result");
        }
        return result;
    }
}
~~~

Đoạn code giả định `RestClient` đã được cấu hình trước với base URL tin cậy, request factory, TLS, connect/read timeout và observability phù hợp; các DTO nằm trong package ứng dụng. Nó **không** tự triển khai retry. Dùng chung `RestClient`; `accessToken` truyền theo mỗi lời gọi, không lưu mutable token của người dùng trong singleton.

**Quan trọng:** nhiều nhà cung cấp hiện có định dạng header không có dấu ngoặc kép. Ví dụ `Idempotency-Key: 45d...` có thể là đúng theo API provider đó, trong khi IETF draft -09 dùng Structured Field String với `"..."`. Nếu ký request bằng HMAC, request signing phải sử dụng header/payload thực tế theo quy tắc ký của server.

### 11.3. Điều gì xảy ra ở nhánh lỗi?

Với `RestClient.retrieve()` mặc định:

| Tình huống | Kết quả điển hình | Hành động gateway/workflow |
| --- | --- | --- |
| 201 + JSON hợp lệ | `ReservationResponse` | Đánh dấu operation completed |
| 201/200 replay | DTO cùng logical resource | Đánh dấu completed, không coi là giao dịch mới |
| 400 thiếu/sai key | Exception 4xx | Sửa client, không retry y nguyên |
| 422 mismatch | Exception 4xx | Báo bug key/body, không đổi key để né |
| 409 in-progress | Exception 409 có error type | Backoff/status lookup, cùng key, còn deadline |
| 409 business conflict | Exception 409 khác error type | Không retry vô điều kiện |
| 429/503 | Exception HTTP status | Chỉ retry theo provider contract và ngân sách |
| Connect/read timeout | `ResourceAccessException` hoặc lỗi I/O liên quan | Outcome chưa xác định; **giữ intent/key** |
| HTTP 200 JSON sai | Lỗi converter/validation | Không tự kết luận server chưa commit; đối soát |

Các exception class có thể khác theo Spring/request factory và status handler đã cấu hình. Không dùng `catch (Exception e) { return new ReservationResponse("new-id", ...) }` để biến lỗi thành thành công. Không log raw authorization/body chứa dữ liệu cá nhân khi phân loại lỗi.

### 11.4. JDK HttpClient: giữ nguyên request bytes khi gửi lại

Trong HTTP client mức thấp, client có thể chủ động serialize payload **một lần** để bảo đảm các attempts dùng cùng bytes:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
String json = mapper.writeValueAsString(intent.request());
String headerValue = "\"" + intent.idempotencyKey() + "\"";

HttpRequest httpRequest = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example/api/reservations"))
        .timeout(Duration.ofSeconds(2))
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .header("Authorization", "Bearer " + accessToken)
        .header("Idempotency-Key", headerValue)
        .POST(HttpRequest.BodyPublishers.ofString(json))
        .build();

HttpResponse<String> response = httpClient.send(
        httpRequest, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() == 201 || response.statusCode() == 200) {
    ReservationResponse result = mapper.readValue(
            response.body(), ReservationResponse.class);
    // Validate result và persist completed operation.
} else {
    // Phân loại theo status + provider error body, không retry mù.
}
~~~

`httpClient`, `intent` và `accessToken` là các biến đã có, ví dụ chạy trên blocking worker thread. `BodyPublishers.ofString(json)` có khả năng phát lại dữ liệu từ chuỗi bất biến, phù hợp hơn một one-shot `InputStream` cho retry. Với `POST` body streaming hoặc file đang thay đổi, phải bảo đảm **repeatable body**; cùng key nhưng bytes khác có thể bị server từ chối 422.

**Không xem `HttpRequest.timeout(...)` là deadline toàn workflow**: nó áp dụng cho exchange/attempt theo JDK semantics, trong khi queue nghiệp vụ, backoff, nhiều attempts và trạng thái đối soát nằm ngoài.

## 12. Retry policy: key là điều kiện cần, không phải giấy phép retry vô hạn

Trước khi thử lại một thao tác ghi, phải trả lời:

1. Server có **cam kết dedup** theo key cho endpoint/method này không?
2. Key và payload có **không đổi** qua attempts/restart không?
3. Key còn **nằm trong retention window** của server không?
4. Lỗi có thực sự tạm thời theo contract, hay là lỗi 400/401/422/business conflict?
5. Có đủ **deadline còn lại** cho thêm attempt/backoff không?
6. Endpoint có cung cấp **query theo operation ID** để xác minh trạng thái mà không gửi lại POST không?
7. Retry ở SDK, reverse proxy, service mesh, load balancer và ứng dụng có cùng được bật không?

### 12.1. Bảng phân loại retry đề xuất

| Tình huống | Có retry POST cùng key ngay không? | Lý do |
| --- | --- | --- |
| Không nhận response vì TCP reset/read timeout | **Có thể**, sau khi xem contract và deadline; ưu tiên query status nếu hỗ trợ | Outcome chưa xác định, key giúp dedup |
| 409 `idempotency-in-progress` | Có thể **sau backoff/poll** | Operation cũ vẫn đang chạy |
| 409 `out-of-stock` | **Không** | Lỗi nghiệp vụ không sửa bằng retry |
| 422 `idempotency-mismatch` | **Không** | Key đã gắn với payload khác |
| 400 thiếu key | **Không** tới khi sửa request | Lỗi hợp đồng |
| 401/403 | Không retry nguyên request; xử lý xác thực/quyền | Token/quyền không hợp lệ |
| 429 | Có thể theo `Retry-After`/provider error policy | Rate limiting, cần backoff và quota |
| 503 | Có thể theo provider policy | Server tạm quá tải; không flood |
| 500 | **Không có quy tắc chung** | Có API cache/replay cả lỗi server; cần contract và reconciliation |
| 201/200 thành công | **Không** | Logical operation đã hoàn tất |
| 202 đang xử lý | Dùng status endpoint hoặc polling theo hợp đồng | Không coi là failure để gửi POST liên tục |

### 12.2. Retry-After và backoff có jitter

Một policy điển hình với GET/idempotent POST đã được server bảo vệ:

~~~text
maxTotalAttempts = 3             // 1 đầu + tối đa 2 retries
initialBackoff = 150 ms
maxBackoff = 1 s
jitter = +/- 50% (hoặc full jitter)
operationDeadline = 4 s
perAttemptTimeout = min(2 s, thời gian còn lại)
retryable = 429/503 hoặc lỗi I/O được contract cho phép
~~~

Nếu server trả `Retry-After: 5` nhưng deadline còn 2 giây, **không** đợi 5 giây rồi cố gửi request sau deadline. Hãy kết thúc với trạng thái chờ/không xác định và lên lịch đối soát khi workflow có hỗ trợ.

Với provider dùng HTTP 409/422 cho duplicate concurrency, chỉ retry nếu **error code/header** chỉ rõ đây là xung đột tạm thời. [Adyen API idempotency](https://docs.adyen.com/development-resources/api-idempotency/) mô tả cả `409`/`422` cho request trùng đang xử lý, cùng header `transient-error: true` ở các lỗi phù hợp. Điều này cho thấy không thể viết một bộ lọc `status == 422 => always permanent` cho **mọi provider**; quy tắc 422 mismatch của IETF draft và mã lỗi vendor có thể khác nhau.

### 12.3. Deadline bao trùm tất cả attempts

~~~mermaid
flowchart TD
    A["PENDING intent với key K đã persist"] --> B{"Còn deadline/retention?"}
    B -->|Không| Z["Dừng retry; đối soát theo operation ID"]
    B -->|Có| C["HTTP attempt với key K và body P"]
    C --> D{"Outcome"}
    D -->|Success/replay| E["Lưu COMPLETED"]
    D -->|MISMATCH/terminal 4xx| F["Dừng, báo lỗi rõ ràng"]
    D -->|In-progress / transient| G{"Retry policy cho phép?"}
    D -->|Timeout / lost response| H["UNKNOWN; đối soát hoặc retry cùng K"]
    H --> G
    G -->|Có| I["Backoff + jitter, tôn trọng Retry-After"]
    G -->|Không| Z
    I --> B
~~~

**Cần tách trạng thái cuối của HTTP attempt và trạng thái cuối của business operation.** Một attempt thất bại không chứng minh operation thất bại. Khi không chắc chắn, lưu trạng thái `UNKNOWN/PENDING_RECONCILIATION` thay vì báo đã rollback.

### 12.4. Không để nhiều lớp tự retry độc lập

Ví dụ nếu ứng dụng retry tối đa 3 attempts, service mesh retry mỗi attempt thêm 2 lần, SDK cũng retry thêm 2 lần, tổng số HTTP exchanges có thể tăng rất nhanh:

~~~text
App attempts:             3
SDK attempts mỗi app:     2
Mesh attempts mỗi SDK:    2
Số lần lên mạng tối đa:  3 * 2 * 2 = 12
~~~

Đây là mô hình nhân tổng quát, không phải khẳng định mỗi thư viện luôn retry như vậy. Cần kiểm tra **effective retry policy** của JDK client, OkHttp, Spring Retry, Resilience4j, OpenFeign, LoadBalancer, sidecar/proxy và API gateway. Với POST có side effect, tốt nhất có **một nơi sở hữu deadline/attempt budget**; các tầng khác chỉ retry tự động khi thật sự có quyền và cùng key/payload.

## 13. Idempotency key không tự động đi qua mọi tầng hạ tầng

Một request có thể đi qua:

~~~mermaid
flowchart LR
    A["Mobile/browser"] --> B["API Gateway"]
    B --> C["Orders service"]
    C --> D["Inventory service"]
    C --> E["Payment service"]
    D --> F["Message broker / worker"]
~~~

Ở mỗi ranh giới, cần xác định ai tạo và ai hiểu key:

| Ranh giới | Thao tác | Cần lưu ý |
| --- | --- | --- |
| Browser → Orders | `POST /orders` | Key của **tạo đơn** do client phát/khôi phục theo ý định |
| Orders → Inventory | `POST /reservations` | **Key riêng theo reservation operation**, không dùng cùng key cho mọi side effect |
| Orders → Payment | `POST /charges` | Dùng key theo hợp đồng payment provider, không mặc định cùng scope với Inventory |
| Orders → Message broker | Publish `OrderConfirmed` | Outbox event ID bền vững; consumer phải dedup |
| Retry job → provider | Gửi lại pending operation | Lấy key/payload từ storage, không tạo lại tùy tiện |

**Không dùng một key toàn cục cho cả workflow nhiều bước** nếu mỗi provider chỉ hiểu key trong phạm vi endpoint/account riêng. Một logical order có thể gồm ba logical write operations khác nhau, mỗi operation cần key riêng, liên kết bằng `orderId`/`operationId`.

### 13.1. Proxy và load balancer

Kiểm tra:

- API gateway có **forward** `Idempotency-Key` không? Có đổi case hoặc cú pháp value theo chính sách header không?
- WAF có giới hạn header length, ký tự, quote, HMAC signature không?
- Load balancer chuyển cùng key sang instance khác: ledger có phải **shared/strongly consistent** không? Một `ConcurrentHashMap` riêng từng instance không đủ.
- Có multi-region active-active không? Replication lag/partition có làm hai regions cùng claim key không?
- Lỗi 502/503 từ proxy khác lỗi business từ upstream; retry có thể qua instance khác nhưng vẫn phải dùng cùng key.
- Token/correlation headers theo từng caller có được giữ đúng, không bị forward sang host không được tin cậy khi redirect không?

### 13.2. Khi hệ thống dedup bị lỗi

Nếu database/ledger idempotency không thể kiểm tra key, server **không nên âm thầm bỏ qua dedup rồi thực hiện ghi như request thường**. Với tác vụ có rủi ro tạo duplicate, hành vi an toàn là fail closed — ví dụ `503 Service Unavailable` với error code rõ và chỉ dẫn retry/reconciliation — thay vì tạo charge/reservation mới không được bảo vệ.

Một số provider có quy tắc riêng khi idempotency layer unavailable. Đọc chính sách của họ; **client không được tự gỡ header để “vượt lỗi”** nếu điều đó có thể gây tác dụng phụ trùng. Trách nhiệm về tính đúng đắn quan trọng hơn việc cố trả HTTP 200 bằng mọi giá.

## 14. Lưu response và lỗi: replay không phải cứ trả 201

Một API cần quyết định **kết quả nào được lưu** sau attempt đầu:

| Outcome ban đầu | Có nên lưu/replay không? | Ghi chú |
| --- | --- | --- |
| 201 Created + resource ID | Thường **có** | Key trỏ tới đúng resource đã tạo |
| 200 business success | Thường **có** | Trả kết quả cùng operation |
| 202 Accepted với operation ID | Có thể lưu trạng thái và cho status query | Trạng thái cuối có thể chưa đến |
| 400 validation không tạo side effect | Tùy contract | Không cần claim key nếu validation trước claim; phải công bố |
| 409 business conflict xác định | Tùy contract | Có thể là terminal outcome hoặc có thay đổi dữ liệu sau |
| 409 in-progress | Không coi là completed outcome | Phải đọc lại trạng thái sau khi operation gốc xong |
| 422 key mismatch | Không làm thay đổi kết quả ban đầu | Không overwrite fingerprint/result cũ |
| 500 trước khi có side effect | Tùy contract | Có thể cho phép retry, nhưng phải biết trạng thái thực |
| 500 **sau khi business commit** | Cần truy xuất operation/result đã commit | Không chạy lại tác dụng phụ |
| Network disconnect khi gửi body | Outcome phía client là UNKNOWN | Server cần bảo vệ theo key/business ID |

Một số provider chọn **lưu nguyên status/body của lần xử lý đầu**, kể cả HTTP 500, để trả kết quả lặp lại nhất quán; provider khác cho phép retry một số lỗi tạm thời. Không dùng giả định “cùng key luôn trả 201” hay “500 luôn retry được” cho mọi API. Nếu chỉ replay một HTTP 500 được lưu, client có thể cần truy vấn operation status hoặc đối soát thay vì gửi lại vô hạn cùng key.

### 14.1. Không trả dữ liệu đã lưu cho người không có quyền

Khi một request mới cùng key truy cập API, server vẫn phải:

1. Xác thực caller.
2. Xác định tenant/account thật từ principal.
3. Kiểm tra caller có quyền truy vấn chính resource/operation không.
4. Tra ledger trong scope đúng.
5. Chỉ trả cached outcome sau kiểm tra authorization, với chính sách dữ liệu cá nhân phù hợp.

Một kẻ tấn công không được phép lấy `reservationId`, payment metadata hoặc body cũ chỉ bằng cách đoán/chiếm một idempotency key. Key **không phải authentication token**.

## 15. Bảo mật, quan sát và khả năng vận hành

Idempotency là **một phần của tính đúng đắn nghiệp vụ**, nhưng cần được quan sát như một thành phần vận hành độc lập với số HTTP status thành công.

### 15.1. Những metric nên có

| Metric | Ví dụ nhãn có cardinality kiểm soát | Mục đích |
| --- | --- | --- |
| `idempotency.claimed` | operation type, service, result | Tỉ lệ operation mới |
| `idempotency.replayed` | operation type, outcome class | Bao nhiêu retries được dedup thành công |
| `idempotency.in_progress_conflict` | route template, operation type | Kiểm tra duplicate concurrent và 409 tăng |
| `idempotency.payload_mismatch` | operation type | Phát hiện reuse key sai và bug client |
| `idempotency.recovery_required` | operation type, age bucket | Phát hiện operation treo sau crash |
| `idempotency.ledger_unavailable` | dependency, error class | Dedup store không hoạt động, cần fail closed |
| `http.client.attempts` | method, route template, status group | Phân biệt số HTTP attempts với số logical operations |
| `operation.deadline_exceeded` | dependency, logical outcome | Deadline tổng hết nhưng status nghiệp vụ còn UNKNOWN |
| `downstream.idempotency_replay` | downstream dependency | Phát hiện retries ở các bước ngoài API gateway |

**Không** đưa key raw, `orderId`, SKU, user ID, email, bearer token hoặc full URL có query nhạy cảm vào **metric labels** vì dễ bùng nổ cardinality hoặc lộ dữ liệu.

### 15.2. Log cho một logical operation khác log từng attempt

Ví dụ log có cấu trúc:

~~~json
{
  "event": "reservation_idempotency_replay",
  "operationType": "RESERVE_STOCK",
  "dependency": "inventory",
  "keyHashPrefix": "a21d7e82",
  "attempt": 2,
  "result": "COMPLETED",
  "httpStatus": 201,
  "elapsedMs": 142
}
~~~

`keyHashPrefix` chỉ là đại diện gọn để tương quan trong log có giới hạn, **không** phải uniqueness key dùng cho DB hay cơ sở quyết định replay. Dùng tracing/correlation ID để liên kết attempts; phân biệt `operationId` ổn định với trace/span ID có thể thay đổi. Khi ghi log chi tiết hơn, kiểm soát quyền truy cập và retention.

### 15.3. Các kiểm soát bảo mật thiết yếu

- **Xác thực trước replay:** không cho client truy xuất cached response của tenant khác dù trùng key.
- **Scope cô lập:** record key trong database gắn tenant/account/operation type; không tin `X-Tenant-ID` do client tự khai nếu chưa được gateway xác thực.
- **Chống header abuse:** validate length, encoding và character set theo provider/draft; tránh ký tự điều khiển, log injection hoặc key dài hàng MB.
- **Đảm bảo entropy:** key opaque đủ khó va chạm; không dùng số tăng đơn giản toàn cục khi kẻ khác có thể đoán.
- **Không chứa PII trong key:** không ghép số thẻ, email, số điện thoại trực tiếp.
- **Lưu dữ liệu tối thiểu:** response snapshot có thể chứa PII; mã hóa, giới hạn quyền và TTL phù hợp.
- **Không tiết lộ key tồn tại qua lỗi chéo tenant:** lỗi mismatch/replay phải tuân thủ authorization, tránh side channel dò resource.
- **Giới hạn tốc độ:** attacker có thể tạo hàng triệu keys khác nhau để bơm phồng ledger; áp dụng auth, rate limit, quota lưu trữ và cleanup.
- **TLS và host allowlist:** header/key không thay thế HTTPS, certificate validation và kiểm soát redirect; không forward bearer token/key tới host lạ.

### 15.4. Lỗi operation state cần một quy trình xử lý riêng

Không nên mặc định dọn toàn bộ records `IN_PROGRESS` quá 5 phút. Một số operation có thể hợp lệ mất 10 phút hoặc đang chờ downstream. Thiết kế scheduled reconciliation:

~~~text
Chọn IN_PROGRESS có lease hết hạn
    |
Kiểm tra business_operation_id trong DB
    |
    +-- Đã commit -> sửa ledger thành COMPLETED, trả lại outcome cũ
    |
    +-- Chưa commit -> acquire ownership mới bằng fencing token
    |                 rồi xử lý lại cùng logical operation
    |
    +-- Downstream không rõ -> query/reconcile provider
                         không tự ý charge/reserve lần nữa
~~~

Với nghiệp vụ thanh toán, log/audit phải ghi rõ mọi hành động recovery; tránh biến quy trình hỗ trợ sự cố thành một đường tắt bỏ idempotency để “giải quyết nhanh”.

## 16. Kiểm thử từ client đến server: phải chứng minh một tác dụng phụ

Mocking một method client hoặc assert header đã được gửi **chưa chứng minh server chống duplicate**. Cần test trên HTTP stack thực kết hợp database/ledger và tình huống đồng thời.

### 16.1. Client unit/integration test: cùng key trên hai HTTP attempts

Ví dụ Spring `MockRestServiceServer` test tầng client RestClient (Spring Framework 6.1+, JUnit 5, `spring-test`):

~~~java
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class IdempotencyClientTest {
    @Test
    void sendsSameKeyForSameIntent() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient restClient = builder.build();

        ReservationIntent intent = new ReservationIntent(
                UUID.randomUUID(),
                "45d7df4b-6f94-46b4-a659-9518d9e98e6a",
                new ReservationRequest("order-682", "SKU-42", 2));

        String target = "https://inventory.example/api/reservations";
        String keyHeader = "\"" + intent.idempotencyKey() + "\"";
        String body =
                "{\"reservationId\":\"res-9001\","
                        + "\"orderId\":\"order-682\",\"status\":\"HELD\"}";

        // Hai expectations: hai HTTP attempts nhưng cùng key.
        for (int i = 0; i < 2; i++) {
            server.expect(requestTo(target))
                    .andExpect(method(HttpMethod.POST))
                    .andExpect(header("Idempotency-Key", keyHeader))
                    .andRespond(withSuccess(body, MediaType.APPLICATION_JSON));
        }

        InventoryReservationGateway gateway =
                new InventoryReservationGateway(restClient);
        ReservationResponse first =
                gateway.reserve(intent, "test-token");
        ReservationResponse second =
                gateway.reserve(intent, "test-token");

        assertEquals(first.reservationId(), second.reservationId());
        server.verify();
    }
}
~~~

Với ví dụ, các record `ReservationIntent`/`ReservationRequest`/`ReservationResponse` và gateway là những kiểu đã định nghĩa ở phần 11; cần Jackson converter/record support trên classpath. Test này chứng minh **client gửi cùng key và đọc đúng response**. Mock server được cấu hình sẵn hai câu trả lời, nên test **không** chứng minh logic dedup phía server. Một test end-to-end phải dùng server thật hoặc in-memory/fake ledger có unique constraint/atomicity cùng business DB.

### 16.2. Test server: hai request đồng thời không được tạo hai reservations

Mô hình test tích hợp:

~~~text
Server: Inventory chạy với DB thử nghiệm có unique constraints
Concurrent callers: 50
Barrier: cùng thời điểm bắt đầu gửi POST K và payload P
Expected:
    - Chỉ có MỘT business_operation_id được xử lý
    - Chỉ có MỘT row reservation cho operation đó
    - Các requests còn lại nhận same outcome hoặc "in-progress"
    - Sau khi operation hoàn tất, cùng K+P phải trả cùng resource
    - Không có request nào tạo res-9002 với cùng business intent
~~~

Dùng `CountDownLatch`/`CyclicBarrier` và một HTTP server thực, **không** chỉ gọi Java method trực tiếp rồi xem `synchronized` hoạt động. Nếu chạy nhiều replicas, test phải qua load balancer tới **nhiều instance dùng chung ledger**. Một `ConcurrentHashMap` riêng từng instance không đủ cho production.

### 16.3. Ma trận server contract

| # | Input / fault | Server response hợp lệ theo contract mẫu | Chứng minh |
| --- | --- | --- | --- |
| 1 | POST K+P lần đầu | 201 và res-9001 | Tạo một resource |
| 2 | POST lại K+P sau hoàn tất | 201 replay hoặc same outcome | Vẫn là res-9001 |
| 3 | POST K+P đồng thời | 409 in-progress, 202 hoặc wait hữu hạn | Không có duplicate |
| 4 | POST K+P' khác quantity | 422 mismatch theo draft (hoặc vendor code) | Không ghi resource thứ hai |
| 5 | Không gửi key trên endpoint yêu cầu | 400 | Không xử lý tác dụng phụ |
| 6 | Key trùng nhưng tenant khác | Operation thuộc scope khác | Không lộ resource của tenant khác |
| 7 | Key trùng nhưng operation type khác | Theo scope contract | Không replay nhầm API |
| 8 | Request đầu lỗi validation | Status theo contract | Không tạo side effect hoặc cache sai |
| 9 | 201 commit rồi TCP reset | Client thấy UNKNOWN, retry K+P | Trả res-9001; chỉ một row |
| 10 | 500 trước khi business commit | Theo first-failure policy | Không tạo duplicate, không “ghost success” |
| 11 | 500 sau khi business commit | Recovery/replay có trạng thái thật | Không chạy lại side effect |
| 12 | Worker crash khi `IN_PROGRESS` | Recover lease/operation | Không kẹt 409 vĩnh viễn |
| 13 | Worker cũ thức lại sau lease | Fencing reject stale owner | Không commit lần hai |
| 14 | Key vừa hết retention | Theo expiry contract | Có business constraint chống charge/reserve lặp nếu cần |
| 15 | Ledger DB unavailable | Lỗi rõ, fail closed | Không bypass dedup |
| 16 | 100 keys khác nhau | 100 logical operations hợp lệ (nếu được phép) | Không gộp payload giống nhau do fingerprint |
| 17 | Large headers/key abuse | 400/431 hoặc giới hạn thích hợp | Không gây OOM/log injection |
| 18 | Different JSON field order | Theo canonicalization policy | So fingerprint nhất quán |
| 19 | Retry sau process restart | Key/payload lấy từ durable intent | Không sinh key mới |
| 20 | Multi-region replication lag | Test consistency/failover | Không cho hai regions đồng thời claim K |

Một số test cần fault injection vào đúng thời điểm: *sau commit nhưng trước write response*, *sau claim trước business transaction*, *sau downstream commit trước lưu kết quả*. Không thể mô phỏng chính xác mọi điều này chỉ bằng mock interface.

### 16.4. Kiểm thử lost response đúng cách

Sự kiện “server trả 503 trước khi commit” **khác** “server đã trả 201 nhưng packet bị mất”. Với trường hợp thứ hai:

1. Đặt điểm chặn sau khi database commit và idempotency ledger ghi `COMPLETED`.
2. Cắt response/network trước khi client nhận đủ body.
3. Xác minh client ghi `UNKNOWN`/pending reconciliation, **giữ key**.
4. Gửi lại đúng key+payload hoặc query operation status theo contract.
5. Assert chỉ có **một** reservation và một business operation ID.
6. Kiểm tra response replay/consistent outcome và cơ chế cleanup connection.

Đây là test quan trọng nhất để phát hiện “idempotency header có tồn tại nhưng server lại xử lý hai lần”.

### 16.5. Load test và giới hạn tài nguyên

Hãy đo cùng lúc số logical operations, số HTTP attempts, ledger writes/reads, unique-conflict rate, in-flight operations, pool leased/pending, retry backoff và p95/p99. Một hệ thống có dedup đúng nhưng trả 409 hàng loạt do worker quá chậm hoặc DB lock contention vẫn có SLA kém.

Ngoài test correctness, kiểm tra:

- Không giữ một database transaction mở trong lúc chờ HTTP downstream lâu.
- Connection pool của app và DB không bão hòa do poll/retry quá nhiều.
- Retention cleanup không khóa bảng quá lâu hoặc xóa record còn in-progress.
- Rate limit theo tenant ngăn attacker tạo vô số unique keys.
- Snapshot response/PII được bảo vệ và không làm DB phình không kiểm soát.

## 17. Ví dụ một hợp đồng API hoàn chỉnh và các khác biệt giữa nhà cung cấp

Một thỏa thuận cho `POST /api/reservations` có thể được viết thành tài liệu dành cho cả client và server như sau. Đây là **hợp đồng mẫu do bài học thiết kế**, không đại diện cho API thực tế của một nhà cung cấp:

| Thuộc tính | Contract mẫu RESERVE_STOCK |
| --- | --- |
| Endpoint | `POST /api/reservations` qua HTTPS |
| Xác thực | Bearer token; server suy ra `tenantId` từ principal |
| Header bắt buộc | `Idempotency-Key` dạng Structured Field String theo draft -09 |
| Giới hạn key | UUID v4 string, dài tối đa 128 bytes ở backend mẫu |
| Scope | `(authenticated tenantId, "RESERVE_STOCK", key)` |
| Ý định của caller | Một lần giữ hàng cho một business operation ID |
| Payload | `{orderId, sku, quantity}`; validate trước xử lý |
| Fingerprint | SHA-256 từ canonical business fields + schema version |
| Chính sách đồng thời | Cùng key/payload khi `IN_PROGRESS` trả 409 + error code |
| Duplicate sau commit | Trả lại cùng `reservationId`, status 201, body tương đương |
| Mismatch | 422 + `idempotency-mismatch`, không mutate outcome gốc |
| Thiếu key | 400 + `idempotency-key-required`, không ghi reservation |
| Retention | 48 giờ kể từ khi claim, **chỉ là giá trị giả định** |
| Sau TTL | Không tự retry POST; caller đối soát qua `businessOperationId` |
| Error 503 của ledger | Fail closed; không bỏ header và tiếp tục ghi |
| Query trạng thái | `GET /api/operations/{operationId}`, có auth |
| Retry client | Tối đa 3 attempts, exponential backoff + jitter, deadline 4 giây |
| Mô hình bảo đảm | At-most-once **business effect cho operation được dedup** trong boundary đã thiết kế, không hứa exactly-once delivery |

### 17.1. Vì sao cần một API truy vấn trạng thái?

Khi người dùng đặt hàng qua mạng di động, 4 giây deadline có thể hết dù reservation vẫn đang chạy. Nếu Orders chỉ có `POST`, nó có thể retry/đợi 409 liên tục. Một endpoint đọc theo operation ID cho phép:

~~~http
GET /api/operations/1ec0cc4f-4fde-4693-a102-603f90a4cb14 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "1ec0cc4f-4fde-4693-a102-603f90a4cb14",
  "state": "COMPLETED",
  "resourceId": "res-9001"
}
~~~

Phạm vi quyền truy cập phải theo tenant và operation owner. `GET` được xem là đọc trạng thái, không được bí mật tạo thêm reservation khi caller poll. Nếu `IN_PROGRESS`, trả trạng thái đó và chỉ dẫn thời điểm nên poll lại. Khi server chưa biết outcome vì downstream failure, có thể trả `UNKNOWN/RECONCILING` thay vì tuyên bố chắc chắn thất bại.

### 17.2. Định dạng lỗi máy chủ

Để client không xử lý tất cả `409` giống nhau, server nên trả mã lỗi ổn định và Problem Details:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 2

{
  "type": "https://inventory.example/problems/idempotency-in-progress",
  "title": "Operation with this key is processing",
  "status": 409,
  "code": "IDEMPOTENCY_IN_PROGRESS",
  "operationId": "1ec0cc4f-4fde-4693-a102-603f90a4cb14"
}
~~~

`type` và `code` ở đây là **giá trị ví dụ** do server định nghĩa; HTTP `Retry-After` cũng là lựa chọn của server. Client chỉ retry theo contract và ngân sách còn lại, không tạo key mới để vượt lỗi.

### 17.3. Tại sao không thể copy retry policy giữa Stripe và Adyen?

Các nhà cung cấp có chính sách công khai khác nhau, cho thấy “idempotency key” là **khái niệm chung nhưng hợp đồng thực thi có thể khác**:

| Đặc điểm | Stripe API v1 (theo tài liệu chính thức) | Stripe API v2 / Adyen (theo tài liệu tương ứng) |
| --- | --- | --- |
| Replay thành công | Stripe v1 lưu status code/body của request sau khi endpoint bắt đầu thực thi | Stripe v2 nhấn mạnh không lặp lại successful operations nhưng có thể hoàn tất work lỗi/dở và trả response cập nhật |
| HTTP 500 lần đầu | Stripe v1 có thể replay **cùng 500 đã lưu** | Không suy ra chính sách của v2/Adyen giống v1 |
| Retention | Stripe v1 cho biết có thể xóa key sau ít nhất 24 giờ | Cần xem retention riêng theo provider |
| So payload | Stripe v1 so tham số mới với request đầu, mismatch là lỗi | IETF draft gợi ý fingerprint, Adyen có cơ chế theo hợp đồng provider |
| Trùng đồng thời | Stripe v1 không lưu result của xung đột trước khi endpoint bắt đầu xử lý | Adyen có thể trả HTTP 409 hoặc 422 với error code 704 khi request trùng đang xử lý |
| Quyết định retry | Theo error response và tài liệu từng version | Adyen có header `transient-error: true` khi có thể retry theo chính sách |

Nguồn: [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests), [Stripe — Low-level errors](https://docs.stripe.com/error-low-level), [Adyen — API idempotency](https://docs.adyen.com/development-resources/api-idempotency/).

**Bài học thiết kế:** Nếu client coi mọi 500 là transient và retry mãi cùng key, Stripe v1 có thể trả lại một lỗi 500 đã được cache theo hợp đồng v1. Nếu client coi mọi 422 là permanent mismatch, có thể xử lý sai một tình huống **Adyen concurrent duplicate** có `transient-error`. Vì thế cần đọc **status + provider error code/header + operation state**, không chỉ status integer.

### 17.4. Thỏa thuận về key có phải hợp đồng bảo mật?

Không. Server phải bảo đảm:

1. Key không cho phép bỏ qua auth/authorization.
2. Không trả cached response của người khác nếu key được đoán/trùng.
3. Thời hạn lưu kết quả phù hợp yêu cầu dữ liệu cá nhân.
4. Mismatch không lộ payload gốc qua error message.
5. Retry không chuyển bearer token sang host khác qua redirect.

Idempotency key là **mã định danh retry**, không phải password, signature hay token ủy quyền.

## 18. Các anti-pattern và cách sửa

| Anti-pattern | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Tạo UUID mới ở mỗi attempt | Mỗi lần thử trở thành operation mới | Tạo một lần, persist với logical intent |
| Dùng `orderId` như key chung cho mọi loại tác vụ | Reserve, charge, refund khác scope | Có operation type/key riêng, liên hệ qua orderId |
| Dùng fingerprint của payload làm idempotency key | Hai giao dịch hợp lệ giống payload có thể bị gộp | UUID/opaque key cho operation, hash chỉ để so mismatch |
| Dùng trace ID làm key | Một trace chứa nhiều side effects; retries có trace khác | Dùng operation ID ổn định |
| Thay body khi retry nhưng giữ key | Server 422 hoặc replay sai mục đích | Giữ payload bất biến; thay đổi là ý định mới |
| Kiểm `existsByKey` rồi thực hiện ghi | Hai requests song song cùng qua kiểm tra | Unique constraint/claim nguyên tử trước side effect |
| Chỉ dedup trong memory của một pod | Restart/multi-instance đều mất trạng thái | Ledger bền vững và có consistency phù hợp |
| Commit business effect trước khi lưu ledger | Crash có thể khiến retry tạo duplicate | Commit business + completed ledger trong một transaction khi có thể |
| Gọi payment provider khi đang giữ DB lock dài | Pool/transaction bão hòa, deadlock | Transactional outbox và downstream idempotency |
| Xóa `IN_PROGRESS` khi lease vừa hết | Worker cũ vẫn có thể chạy | Reconciliation + fencing + unique business ID |
| Dùng 409 chung cho “in progress” và out-of-stock | Client retry sai lỗi nghiệp vụ | Stable error code/Problem Details |
| Retry mọi 422 với backoff | Mismatch không tự sửa được | Dừng và sửa client, ngoại trừ vendor error cụ thể cho phép |
| Retry mọi HTTP 500 vô hạn | Có provider cache 500; gây retry storm | Policy theo API/version, deadline, đối soát |
| Retry POST mà không hỏi server hỗ trợ key | Header bị server bỏ qua | Xác minh contract và integration test |
| TTL 1 phút cho workflow retry nhiều giờ | Key hết hạn rồi operation bị tạo lại | Retention theo workflow, unique business ID |
| Không giới hạn số keys của tenant | Ledger bị abuse/disk đầy | Quota, rate limit và validation |
| Cache response nhạy cảm rồi trả khi key trùng | Có nguy cơ lộ PII xuyên tenant | Auth trước replay, scope chặt, encryption/retention |
| Gỡ key khi idempotency service lỗi | Ghi không được bảo vệ, có thể double charge | Fail closed, retry/reconcile theo contract |
| Để mesh + SDK + app retry độc lập | Attempts nhân lên, vượt deadline | Quy hoạch một retry budget có owner |
| Đổi key ngay khi gặp 409 in-progress | Tạo operation mới dù request đầu vẫn chạy | Chờ/poll hoặc retry cùng key |
| Báo “thất bại chắc chắn” sau read timeout | Server có thể đã commit | Lưu UNKNOWN và đối soát |
| Đưa raw key/operationId vào metric labels | Cardinality cao, lộ thông tin | Counter theo outcome class/route template |
| Chỉ unit-test header mà không test race | Server vẫn có thể insert hai lần | Concurrency test với real DB unique constraint |

### 18.1. Checklist code review phía client

- Key được tạo **ngoài** vòng retry và lưu vào storage khi operation quan trọng?
- Payload/body có thể phát lại nguyên vẹn ở mọi attempts?
- Header syntax có đúng API provider và phiên bản của nó không?
- Có phân biệt `HTTP 409 in-progress` với `409 business conflict`?
- Có phân loại timeout/lost response thành `UNKNOWN` thay vì `FAILED` chắc chắn?
- Retry có max attempts, backoff/jitter, `Retry-After` và deadline tổng?
- Có cơ chế kiểm tra status nếu key hết hạn hoặc request đã commit nhưng không nhận response?
- Không có hai lớp retry không được kiểm soát ở SDK, mesh và app?
- Token/tenant lấy đúng scope, không ghi secret vào log?

### 18.2. Checklist code review phía server

- Scope key kết hợp tenant/account/operation type có được kiểm tra authorization?
- Unique constraint/atomic claim có chống được nhiều requests đồng thời?
- Fingerprint có bao phủ các trường ảnh hưởng tác dụng phụ và xử lý canonicalization rõ?
- Có phân biệt `IN_PROGRESS`, `COMPLETED`, `MISMATCH`, `RECOVERY_REQUIRED`?
- Business effect và completed ledger có commit nguyên tử khi thuộc một DB?
- Với external side effects, có outbox/downstream key/reconciliation?
- Crash ở từng thời điểm có thể recover mà không ghi trùng?
- Retention cleanup có tránh xóa key đang xử lý hoặc còn cần đối soát?
- 400/409/422/500/503 policy được tài liệu hóa và test với client?
- Ledger unavailable có fail closed thay vì bỏ dedup?
- Replay có kiểm tra quyền truy cập và retention của response snapshot?

## 19. Bài thực hành: thiết kế Reservation API retry an toàn

### 19.1. Đề bài

Xây **hai ứng dụng thử nghiệm**:

- **Orders client:** nhận `orderId` và yêu cầu giữ hàng; gửi `POST /api/reservations` qua JDK HttpClient, Spring RestClient hoặc WebClient. Lưu `ReservationIntent`/idempotency key trước khi gửi.
- **Inventory server:** hỗ trợ key bắt buộc, fingerprint, unique constraints, state machine `IN_PROGRESS`/`COMPLETED`, replay và status lookup. Có tính năng fault injection để cắt response tại các thời điểm xác định.

Đặt giả định:

~~~text
Logical operation: RESERVE_STOCK
Business key:       order-682 + operationId
Payload:            {"orderId":"order-682","sku":"SKU-42","quantity":2}
Expected result:    res-9001, HELD
HTTP method:        POST
Idempotency scope:  authenticatedTenant + RESERVE_STOCK + key
Retry policy:       max 3 attempts, exponential backoff + jitter
Total deadline:     4 seconds
Key retention:      48 hours (giá trị lab, không phải chuẩn)
~~~

### 19.2. API phía server

REST controller cần tách việc **parse/validate header** khỏi việc claim và thực hiện tác dụng phụ. Mẫu cấu trúc:

~~~java
import java.security.Principal;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class ReservationController {
    private final IdempotentReservationService service;
    private final IdempotencyKeyParser keyParser;
    private final TenantAuthorization tenantAuthorization;

    public ReservationController(
            IdempotentReservationService service,
            IdempotencyKeyParser keyParser,
            TenantAuthorization tenantAuthorization) {
        this.service = service;
        this.keyParser = keyParser;
        this.tenantAuthorization = tenantAuthorization;
    }

    @PostMapping("/api/reservations")
    public ResponseEntity<?> reserve(
            @RequestHeader("Idempotency-Key") String rawHeader,
            @RequestBody ReservationRequest request,
            Principal principal) {

        String key = keyParser.parseAndValidate(rawHeader);
        String tenantId = tenantAuthorization.tenantOf(principal);
        return service.execute(tenantId, key, request);
    }
}
~~~

**Đây là skeleton hướng dẫn thiết kế**, không phải ứng dụng đầy đủ có thể chạy độc lập. `IdempotentReservationService`, `IdempotencyKeyParser` và `TenantAuthorization` là thành phần do người học phải triển khai; `parseAndValidate` phải tuân theo định dạng header đã công bố. Mẫu này chưa thể hiện mapping 400 cho missing/invalid header, 409/422, lock/transaction, auth failure và exception handler; cần hoàn thiện trong bài tập. Không tự tin tưởng `X-Tenant-ID` hoặc parse UUID không kiểm soát rồi bỏ qua Structured Fields format của contract.

Luồng service mong muốn:

~~~text
1. AuthN/AuthZ, kiểm tra tenant + quyền tạo reservation.
2. Validate payload/required key và xác định operationId.
3. Tạo canonical fingerprint từ request.
4. Atomically claim(scope, key, fingerprint) trên shared ledger.
5. Nếu COMPLETED:
       Verify authorization; replay/same outcome, không tạo mới.
   Nếu IN_PROGRESS:
       Trả 409 + error code hoặc 202 theo hợp đồng.
   Nếu MISMATCH:
       Trả 422, giữ nguyên outcome cũ.
   Nếu OWNED:
       Transaction: tạo reservation unique theo business operation ID
                    + ghi outcome COMPLETED trong cùng DB commit.
       Trả 201 và resourceId.
6. Nếu crash/infrastructure error:
       Không xóa ledger mù; recovery đối soát business resource,
       dùng lease/fencing nếu có worker takeover.
7. Lưu event/outbox cho downstream side effect trong transaction;
   consumer dùng operation ID/key riêng để chống xử lý trùng.
~~~

### 19.3. Ba cạm bẫy buộc phải kiểm thử

**Bẫy 1 — Retry với key mới:** cố tình viết client tạo `UUID.randomUUID()` trong `catch (IOException)`, sau đó mô phỏng server commit rồi reset TCP. Đo số reservation tăng. Sửa bằng durable intent cùng key.

**Bẫy 2 — Concurrent check-then-insert:** cố tình dùng `if (!exists(key)) createReservation()` và cho 50 requests qua một barrier. Đo hai hoặc nhiều business effects khi không có unique claim, rồi sửa bằng DB unique constraint và transaction.

**Bẫy 3 — Claim và commit không đồng bộ:** cố tình crash giữa lúc reservation được commit và ledger updated. Quan sát `IN_PROGRESS` tồn tại dù đã có resource, rồi sửa bằng shared transaction hoặc reconciliation dựa trên business operation ID.

### 19.4. Tiêu chí nghiệm thu định lượng

| Kịch bản | Metric/kiểm chứng bắt buộc | Điều kiện đạt |
| --- | --- | --- |
| 1 POST thành công | Số reservation, response status | Đúng một resource |
| 10 retries cùng K, P | Business rows count, IDs trả về | Vẫn đúng một resource ID |
| 50 concurrent K, P | Race log, rows count, 409/replay | Không có hai business effects |
| K+P rồi K+P' | HTTP status/error code | Mismatch bị chặn, row count không đổi |
| Crash sau commit trước response | Fault injection + retry cùng K | Một resource, replay/reconcile được |
| Crash sau claim trước commit | Recovery state, lease/fencing | Không kẹt vĩnh viễn và không tạo trùng |
| 503 của ledger | Business rows count | Fail closed, không ghi reservation mới |
| 429 và `Retry-After` | Attempt count, elapsed time | Có backoff, không vượt deadline |
| 409 in-progress | Error type và policy | Không đổi key, không retry ngay vô hạn |
| 409 out-of-stock | Error type và policy | Không bị retry như in-progress |
| Key expired sau TTL | Business ID lookup | Không tạo duplicate khi retry muộn |
| Hai tenants dùng same key | Quyền truy cập, response body | Không lộ outcome của tenant khác |
| Hai ý định cùng payload, khác key | Business rows count | Hai operations độc lập được xử lý nếu hợp lệ |
| Restart Orders | Durable intent key | Key/body vẫn khớp sau restart |
| Response sau 201 bị cắt | Client logical state | UNKNOWN rồi đối soát, không báo FAILED chắc chắn |

Để tránh test giả, chạy request qua **HTTP server và database test thật**, không chỉ mock `ReservationService` hoặc đưa sẵn cùng response vào `MockRestServiceServer`. Cấu hình pool, timeout, retry layers và network faults trong môi trường cô lập. Đo in-flight operations và ledger contention để tránh tình trạng đúng chức năng nhưng sụp SLA.

### 19.5. Mẫu báo cáo bài thực hành

| Trường | Giá trị cần ghi |
| --- | --- |
| Spring/Java/HTTP engine version | *(điền)* |
| Contract key syntax/scope | *(điền)* |
| Retention policy | *(điền)* |
| Fingerprint canonicalization | *(điền)* |
| DB constraints/transaction boundary | *(điền)* |
| Tình huống crash đã fault-inject | *(điền)* |
| Retry/filter/deadline policy | *(điền)* |
| Business resource count sau 50 concurrent calls | *(đo)* |
| p95/p99 logical operation latency | *(đo)* |
| Tỉ lệ replay/409/mismatch | *(đo)* |
| Failure modes còn chưa bảo vệ | *(ghi rõ)* |

**Kết quả đạt** không chỉ là “thấy header `Idempotency-Key` trong log”, mà là bằng chứng toàn hệ thống chịu được duplicate network attempts, lost response, process restart và concurrency **mà không thực hiện lại tác dụng phụ đã commit** trong phạm vi hợp đồng.

## 20. Câu hỏi tự kiểm tra

1. Vì sao một read timeout sau POST không chứng minh server chưa commit?
2. Idempotency có đồng nghĩa “HTTP request được gửi chính xác một lần” không?
3. Phân biệt `Idempotency-Key`, `orderId`, `reservationId` và `X-Correlation-ID`.
4. Vì sao phải tạo key **ngoài** vòng retry và persist trước khi gọi HTTP với thao tác quan trọng?
5. Hai đơn khác nhau có cùng payload có nên dùng cùng key không?
6. PUT/DELETE có semantics idempotent theo HTTP nhưng tại sao các side effects ngoài trạng thái chính vẫn cần dedup?
7. Scope uniqueness cần bao gồm tenant/account, operation type và endpoint như thế nào?
8. Khi nào server nên dùng request fingerprint? Fingerprint khác key ở vai trò gì?
9. Vì sao hash raw JSON bytes có thể cho kết quả khác dù business payload tương đương?
10. Nếu client đổi bearer token nhưng giữ nguyên logical operation, fingerprint có nên tính token không?
11. Hai requests cùng key đến đồng thời: tại sao `SELECT exists` rồi `INSERT` không đủ?
12. DB unique constraint trên key có đủ nếu reservation đã commit trước khi key được lưu không?
13. Vì sao nên commit reservation và `COMPLETED` ledger trong một transaction khi cùng DB?
14. Nếu external payment đã charge nhưng local ledger chưa update, recovery cần làm gì?
15. Một operation đang `IN_PROGRESS` bị crash: vì sao không xóa row ngay sau lease timeout?
16. Fencing token bảo vệ tình huống worker cũ thức dậy muộn như thế nào?
17. HTTP 409 “idempotency-in-progress” khác 409 “out-of-stock” ra sao?
18. Theo IETF draft -09, HTTP 400/409/422 thường tương ứng các trường hợp nào? Những status này có áp dụng cho mọi provider không?
19. Nếu Stripe API v1 replay cả 500 đã cache, việc retry 500 liên tục cùng key có thể xảy ra điều gì?
20. Khi Adyen trả 422 cùng error code 704 và `transient-error: true`, tại sao không xử lý như 422 fingerprint mismatch của draft?
21. Vì sao retry sau lúc server xóa key hết TTL có thể tạo side effect lần thứ hai?
22. Key retention cần tính thêm những thành phần nào ngoài connect/read timeout?
23. Vì sao cần một status-query endpoint cho operation kéo dài hoặc có outcome chưa xác định?
24. Nếu ledger unavailable, server có nên bỏ idempotency và vẫn thực hiện charge không?
25. Tại sao cùng một idempotency key của Orders không nên dùng bừa cho Inventory, Payment và message broker?
26. Nếu App, SDK và service mesh đều retry, số attempts có thể tăng thế nào?
27. `Retry-After` lớn hơn thời gian deadline còn lại nên được xử lý ra sao?
28. Fingerprint/response snapshot nên bảo vệ PII và tránh metric cardinality như thế nào?
29. Làm sao tạo test chứng minh **tác dụng phụ chỉ thực hiện một lần**, thay vì chỉ kiểm tra header?
30. Tại sao một HTTP 201 đã được gửi không chứng minh client chắc chắn đã nhận kết quả?

## 21. Tài liệu tham khảo chính thức

- [IETF Internet-Draft — The Idempotency-Key HTTP Header Field, draft-ietf-httpapi-idempotency-key-header-09 (21/11/2026)](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-09): định nghĩa key, Structured Field syntax, uniqueness, fingerprint, scope/retention, xử lý duplicate và các lỗi gợi ý 400/409/422. **Chưa phải RFC chính thức ở thời điểm viết.**
- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ý nghĩa idempotent của các phương thức HTTP và status codes.
- [IETF RFC 9651 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc9651): cú pháp Structured Fields (String item) mà draft `Idempotency-Key` tham chiếu.
- [IETF RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): định dạng phản hồi lỗi có `type`/`title`/`status` để phân biệt các trường hợp 409/422.
- [Stripe — API Idempotent Requests](https://docs.stripe.com/api/idempotent_requests): cách dùng key, replay, retention và các khác biệt giữa API v1/v2.
- [Stripe — Advanced Error Handling / Idempotency](https://docs.stripe.com/error-low-level): xử lý lỗi mức thấp và retry theo contract của Stripe.
- [Adyen — API Idempotency](https://docs.adyen.com/development-resources/api-idempotency/): transient-error, lỗi trùng 409/422, retention và retry.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, `retrieve()`, status handling và HTTP client configuration.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html): unit/integration tests cho RestClient.
- [PostgreSQL — INSERT ... ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): cơ sở cho claim row nguyên tử với unique constraint.

**Kết luận:** Idempotency key làm cho **nhiều lần gửi qua mạng được gắn với một ý định ghi dữ liệu**, nhưng chỉ đúng khi server có contract rõ về key scope, payload match, concurrency, retention, replay và failure recovery. Client phải lưu key/payload trước attempt đầu, giữ nguyên qua mọi retries, dùng deadline/backoff và biết dừng để đối soát khi outcome chưa rõ. Server phải claim key nguyên tử, bảo vệ business effect bằng transaction/unique constraint, xử lý crash và side effects downstream bằng outbox/fencing/reconciliation phù hợp. **Không có “retry an toàn” chỉ nhờ gắn header nếu phía server không thực thi những cam kết đó.**
