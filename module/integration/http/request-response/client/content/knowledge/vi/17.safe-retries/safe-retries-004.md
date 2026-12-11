# Nguy cơ nhân đôi nghiệp vụ khi timeout sau khi máy chủ đã xử lý

## 1. Bài toán: client không thấy thành công không có nghĩa server chưa làm gì

Bài thuộc chương **Thử lại an toàn** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Khi thiết kế HTTP client tin cậy cho ứng dụng tích hợp, timeout, retry và hủy kết nối có thể gây ra lỗi nghiêm trọng hơn một request thất bại: **thực hiện cùng một nghiệp vụ nhiều lần**.

Giả sử hệ thống Checkout gửi `POST /payments` để thu **500.000 VND**. Server thanh toán ghi giao dịch thành công vào cơ sở dữ liệu nhưng response `201 Created` bị mất trên mạng. Client chờ quá thời hạn và nhận timeout, rồi tự động gửi lại `POST`. Nếu server không nhận biết đây là **cùng một ý định nghiệp vụ**, hai lần gọi có thể tạo hai khoản thu.

```mermaid
sequenceDiagram
    participant C as Checkout / HTTP client
    participant S as Payment API
    participant D as Database
    C->>S: POST /payments (order=O-42, 500000)
    S->>D: Tạo giao dịch P-1
    D-->>S: COMMIT thành công
    S--xC: Response 201 bị mất / kết nối reset
    Note over C: Timeout: không biết P-1 đã được tạo
    C->>S: Retry POST /payments (cùng order)
    S->>D: Tạo giao dịch P-2
    D-->>S: COMMIT thành công
    S-->>C: 201 Created (P-2)
    Note over C,D: Client chỉ thấy một response thành công; server đã tạo hai giao dịch
```

**Thông điệp quan trọng nhất:** Timeout phản ánh **giới hạn thời gian quan sát của client**, không phải trạng thái commit của server. Kết quả sau timeout thường là **không xác định (ambiguous outcome)**, cần được xác minh thay vì tự động coi là thất bại chưa xử lý.

Sau bài này, bạn sẽ biết:

- Phân biệt timeout ở giai đoạn kết nối, gửi request, chờ headers và đọc body; hiểu lúc nào server có thể đã xử lý.
- Chỉ ra sự khác biệt giữa **retry**, **idempotency**, **deduplication**, **đối soát** và các mức đảm bảo thực thi.
- Thiết kế idempotency key với phạm vi, vòng đời, kiểm tra cùng nội dung và **ràng buộc duy nhất ở storage**.
- Xử lý request đồng thời, timeout sau commit, side effect bên ngoài database và việc mất response.
- Áp dụng retry có ngân sách với JDK HttpClient, Spring RestClient hoặc WebClient mà không nhân đôi nghiệp vụ.
- Kiểm thử fault injection bằng cách để server xử lý thành công rồi cố ý không trả response.

**Phạm vi:** Java 17+, các HTTP client trong module (JDK, Spring RestClient, WebClient, Feign) và mô hình server có database giao dịch. Code dưới đây là các ví dụ minh họa thiết kế. Trước khi đưa vào production phải điều chỉnh hợp đồng API, thư viện, transaction boundaries và security của hệ thống thực.

## 2. Vì sao không thể suy ra kết quả từ một timeout?

Có nhiều điểm mà request có thể thất bại ở góc nhìn client:

```mermaid
flowchart TD
    A[Client bắt đầu HTTP operation] --> B{Kết nối đã lập?}
    B -->|Chưa| C[Lỗi DNS / connect / TLS]
    B -->|Rồi| D{Server đã nhận đủ request?}
    D -->|Không rõ| E[Kết quả không xác định]
    D -->|Có| F{Nghiệp vụ đã commit?}
    F -->|Chưa biết| E
    F -->|Đã commit| G{Response về tới client?}
    G -->|Có| H[Nhận 2xx / 4xx / 5xx]
    G -->|Mất response| E
    C --> I[Đánh giá lỗi và retry theo hợp đồng]
    E --> J[Tra cứu/đối soát bằng operation ID]
```

| Giai đoạn lỗi | Quan sát của client | Có thể suy ra server chưa tạo side effect không? |
|---|---|---|
| DNS không phân giải được hostname trước khi mở kết nối | Lỗi phân giải tên | Thường không có request mới qua kết nối đó; vẫn cần kiểm tra các attempt trước và retry nội bộ. |
| Không thiết lập được TCP connection | Connect timeout/refused | Request trên connection mới này thường chưa tới ứng dụng; **không suy ra toàn operation chưa được xử lý** nếu đã có attempts khác. |
| TLS handshake thất bại | `SSLHandshakeException` hoặc lỗi transport | Request HTTP mới thường chưa được gửi thành công; không tự coi lỗi này là HTTP 500. |
| Lỗi khi ghi request body | `IOException`, connection reset | Một phần hoặc toàn bộ body có thể đã đến server; kết quả phụ thuộc giao thức/nghiệp vụ. |
| Đã gửi request, chờ response headers | Read/response timeout | **Có thể server đã commit** rồi response bị chậm/mất. |
| Nhận 201 headers, mất giữa response body | Lỗi đọc body | Server có thể đã commit; client chưa có response hoàn chỉnh để xử lý. |
| Caller cancel sau khi gửi POST | Hủy future/subscription hoặc ngắt kết nối | **Không** rollback những gì server đã làm. |

Trong hệ thống nhiều hop, reverse proxy có thể nhận đủ request, gửi xuống backend rồi timeout trước khi trả response. Từ client, nhìn thấy HTTP `504 Gateway Timeout` cũng **không chứng minh backend chưa xử lý**.

**Kết luận:** Một kết quả transport là lỗi, HTTP status là lỗi và nghiệp vụ chưa xảy ra là **ba phát biểu khác nhau**. Chỉ kết luận trạng thái nghiệp vụ khi có chứng cứ từ giao thức/hợp đồng server.

### 2.1. Các trạng thái cần mô hình hóa

Thay vì chỉ có `SUCCESS/FAILED`, một operation có side effect thường cần trạng thái:

| Trạng thái | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| `NOT_STARTED` | Chưa gửi request nào hoặc xác minh chắc server chưa nhận, theo bằng chứng có thể tin cậy | Có thể gửi lần đầu. |
| `IN_PROGRESS` | Server đã nhận intent và đang xử lý | Tra cứu/chờ, không tạo intent mới. |
| `SUCCEEDED` | Server xác nhận operation hoàn tất | Dùng kết quả đã ghi nhận. |
| `FAILED_FINAL` | Server xác nhận thất bại cuối cùng, không có side effect cần xử lý tiếp | Báo lỗi theo hợp đồng. |
| `UNKNOWN` | Timeout/mất response/thiếu bằng chứng | Tra cứu trạng thái hoặc điều phối đối soát, không coi là thất bại chắc chắn. |

Đôi khi upstream trả 500 nhưng đã thực hiện một phần side effect bên ngoài trước đó. **HTTP 500 không tự là bằng chứng rollback**. Nếu downstream có transaction cục bộ, hỏi rõ commit boundary và side effect nào nằm ngoài transaction.

## 3. Retry khác gì với idempotency?

- **Retry:** client **gửi lại** request sau khi lần trước lỗi, timeout hoặc kết quả tạm thời không chấp nhận được.
- **Idempotency:** thực hiện cùng một operation có định danh ổn định nhiều lần nhưng **hiệu ứng nghiệp vụ cuối cùng không thay đổi** sau lần đầu đã chấp nhận.
- **Deduplication:** server phát hiện request cùng intent/key và tránh tạo lại side effect.
- **Reconciliation (đối soát):** dùng operation ID, idempotency key hoặc tham chiếu nghiệp vụ để xác định **điều gì thực sự xảy ra** khi kết quả client không rõ.

HTTP định nghĩa các method có semantics khác nhau, nhưng **HTTP method không thay thế idempotency nghiệp vụ**:

| Method | Semantics phổ biến | Cần cảnh giác |
|---|---|---|
| `GET`/`HEAD` | Safe và idempotent theo HTTP, không chủ ý tạo side effect nghiệp vụ | Backend viết sai hợp đồng có thể vẫn tăng đơn, đặt hàng...; monitor/log kỹ thuật không tính như business side effect. |
| `PUT` | Idempotent theo semantics HTTP | Được gửi lại cùng biểu diễn có thể an toàn theo hợp đồng, nhưng không bảo đảm callback gửi email/charge không bị lặp nếu implementation lỗi. |
| `DELETE` | Idempotent theo semantics HTTP | Lần hai có thể trả 404; status khác không nhất thiết có nghĩa side effect khác. |
| `POST` | Không mặc định idempotent | Tạo thanh toán, reservation, order hay gửi email thường cần idempotency key hoặc operation identifier. |
| `PATCH` | Không mặc định idempotent | `increment counter` khác `set value`; phải xét patch semantics cụ thể. |

**Cùng payload không có nghĩa cùng operation.** Hai khách hàng có thể cùng đặt một mặt hàng và số lượng; nếu server deduplicate bằng body hash toàn cục sẽ vô tình gộp hai đơn hợp lệ. Cần một **định danh intent** do caller giữ ổn định cho một operation, nhưng **khác nhau giữa các operation độc lập**.

### 3.1. Vì sao có idempotency vẫn cần retry policy?

Idempotency bảo vệ trước duplicate side effect khi server thực thi đúng, nhưng không:

- Bảo đảm upstream đang khỏe hoặc luôn trả response;
- Bảo đảm mọi lần retry thành công trước deadline;
- Cho phép unlimited retries mà không gây quá tải;
- Giải quyết hai sự kiện thanh toán khác nhau có cùng business meaning nhưng caller dùng hai keys khác nhau;
- Bảo đảm tính duy nhất qua **hai hệ thống không chung transaction** nếu side effect bên ngoài không hỗ trợ deduplication.

Vì thế, idempotency và retry bổ trợ nhau: **idempotency xử lý hiệu ứng, retry xử lý khả năng nhận kết quả trong điều kiện lỗi tạm thời**, còn reconciliation xử lý trạng thái không xác định.

## 4. Idempotency key: tạo một lần cho một intent

Một giao thức thông dụng là client gửi header `Idempotency-Key` với giá trị ngẫu nhiên có entropy cao và giữ nguyên cho mọi lần thử của **cùng một intent**.

Ví dụ:

```http
POST /payments HTTP/1.1
Host: payments.example.com
Content-Type: application/json
Idempotency-Key: 98bdfb70-35d3-4694-ab21-b88fbead2b91
Authorization: Bearer <token>

{"orderId":"O-42","amountMinor":500000,"currency":"VND"}
```

**Chú ý:** `Idempotency-Key` chỉ có tác dụng khi **server thực sự hỗ trợ và thực thi**. Client tự thêm một header mà upstream bỏ qua không tránh được việc tính tiền hai lần. Tên header, định dạng khóa, phạm vi và thời gian lưu phải được xác nhận trong hợp đồng API đối tác; `Idempotency-Key` là convention thường dùng, không phải “phép màu” tự có ở mọi HTTP server.

### 4.1. Key phải được tạo và lưu ở đâu?

Với ứng dụng Checkout:

1. Khi tạo intent `payment-for-order-O-42`, tạo **một key** (ví dụ UUID ngẫu nhiên).
2. Lưu key cùng **business operation ID** trong trạng thái bền vững của Checkout.
3. Gửi key đó cùng request POST.
4. Nếu timeout, retry hoặc phải phục hồi sau process restart, **tái sử dụng key đã lưu**.
5. Khi khách thực sự chủ động tạo một intent thanh toán **mới**, tạo key mới theo quy trình nghiệp vụ.

**Sai:** đặt `UUID.randomUUID()` bên trong hàm retry, bởi mỗi attempt sẽ mang key khác nhau. Khi đó server coi từng request là một operation mới.

```java
// SAI: tạo key mới cho mỗi lần retry.
for (int attempt = 0; attempt < 3; attempt++) {
    String key = java.util.UUID.randomUUID().toString();
    sendPayment(key, request);
}

// ĐÚNG về ý tưởng: key gắn với operation, không gắn với attempt.
String key = persistedPaymentIntent.idempotencyKey();
for (int attempt = 0; attempt < 3; attempt++) {
    sendPayment(key, request);
}
```

Lỗi ở `sendPayment` phải được phân loại và có thể dừng vòng lặp; vòng trên chỉ minh họa **vị trí tạo key**, không phải retry loop production.

### 4.2. Phạm vi và tính nhất quán của key

Server nên xác định key theo ít nhất:

```text
tenant/account identifier
+ operation kind (POST /payments)
+ idempotency key
```

Bên cạnh đó lưu **fingerprint của request đã chuẩn hóa** (ví dụ loại operation, order ID, amount, currency, beneficiary), để phát hiện một key được tái sử dụng với nội dung khác.

| Trường hợp | Server nên xử lý |
|---|---|
| Key chưa từng thấy | Đăng ký intent một cách atomic rồi xử lý. |
| Key trùng, fingerprint giống, kết quả đã có | Trả lại trạng thái/kết quả cũ, **không gọi lại side effect**. |
| Key trùng, fingerprint khác | Từ chối rõ ràng (thường 409/422 tùy hợp đồng), không sửa ngầm operation trước. |
| Key trùng, intent còn `IN_PROGRESS` | Trả trạng thái đang xử lý/202/409 hoặc chờ có giới hạn theo hợp đồng; không chạy song song hai bản. |
| Khác tenant nhưng trùng chuỗi key | Không cho phép tenant A đọc thông tin kết quả tenant B; scope lookup/authz theo tenant. |
| Key hết thời hạn lưu | Không giả định dedup còn hiệu lực; phải có chính sách retention, tra cứu/đối soát bằng business operation ID nếu cần. |

**Không đưa raw request body nhạy cảm vào log.** Fingerprint có thể là hash của các trường đã chuẩn hóa, nhưng không dùng hash làm bằng chứng bí mật hoặc chống giả mạo trừ khi cơ chế bảo mật đáp ứng yêu cầu. Authn/authz phải thực hiện trước khi tiết lộ trạng thái operation.

### 4.3. Thời gian lưu key và yêu cầu nghiệp vụ

Ví dụ API cho biết key được lưu **24 giờ**. Nếu sau 25 giờ client retry mà vẫn dùng key cũ, server có thể coi đó là intent mới, dẫn đến duplicate. Thời gian retention không nên được chọn tùy ý chỉ để tiết kiệm DB, mà phải dựa vào:

- Cửa sổ retry của client và job reprocessing;
- Tối đa thời gian operation có thể còn `IN_PROGRESS`;
- Thời gian mạng/queue có thể đưa lại message trễ;
- Khả năng điều tra/đối soát các giao dịch tài chính;
- Chính sách bảo mật và lưu giữ dữ liệu.

Với payment/order, đôi khi cần một **business uniqueness constraint tồn tại lâu hơn** key cache, ví dụ `UNIQUE (merchant_id, business_payment_reference)` để không bị duplicate sau khi idempotency record đã được dọn. Key chỉ bảo vệ tốt trong phạm vi và thời hạn server cam kết.

## 5. Server phải thực thi deduplication theo cách atomic

Cách làm sai điển hình:

```java
// SAI: check-then-insert không atomic.
if (!repository.existsByIdempotencyKey(key)) {
    chargeCard();
    repository.saveResult(key, result);
}
```

Nếu hai request trùng key đến **đồng thời**, cả hai thread/pod có thể quan sát “chưa tồn tại” rồi cùng gọi `chargeCard()`. Đặt `synchronized` trong một JVM chỉ bảo vệ một instance, không bảo vệ nhiều pod hoặc restart.

**Giải pháp nền:** dùng ràng buộc duy nhất ở storage chia sẻ (DB unique constraint/conditional write), transaction hoặc distributed coordination phù hợp; phải định nghĩa rõ operation state machine.

### 5.1. Schema minh họa bằng PostgreSQL

```sql
CREATE TABLE payment_idempotency (
    tenant_id          VARCHAR(100) NOT NULL,
    operation_type     VARCHAR(100) NOT NULL,
    idempotency_key    VARCHAR(150) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    operation_id       UUID NOT NULL,
    status             VARCHAR(30) NOT NULL,
    response_code      INTEGER,
    response_body      JSONB,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, operation_type, idempotency_key),
    UNIQUE (tenant_id, operation_id)
);
```

```sql
-- Ví dụ bước "claim" atomic.
INSERT INTO payment_idempotency (
    tenant_id, operation_type, idempotency_key,
    request_fingerprint, operation_id, status
) VALUES (
    :tenantId, 'CREATE_PAYMENT', :idempotencyKey,
    :fingerprint, :operationId, 'IN_PROGRESS'
)
ON CONFLICT (tenant_id, operation_type, idempotency_key)
DO NOTHING;
```

Phân biệt theo **số row được insert**:

- **1 row**: request này đã claim key.
- **0 row**: key đã được claim hoặc xử lý ở transaction khác. Đọc record theo tenant+key, kiểm tra fingerprint, status và kết quả; không thực hiện side effect lần hai.

Đây là **khung minh họa, không phải thuật toán hoàn chỉnh cho external payment**. Bản production còn phải xử lý transaction chưa commit, lock contention, stale `IN_PROGRESS`, crash giữa các bước và side effect ngoài DB. PostgreSQL `ON CONFLICT` bảo đảm tính duy nhất row theo constraint, nhưng **không bảo đảm việc gọi một hệ thống thanh toán bên ngoài chỉ xảy ra một lần** nếu không có phối hợp bổ sung.

### 5.2. Cùng một DB: có thể atomic hóa operation và kết quả

Nếu **side effect hoàn toàn nằm trong cùng transactional database**, có thể thực thi trong một transaction:

1. Claim idempotency key/khóa record phù hợp.
2. Kiểm tra fingerprint và trạng thái, ngăn concurrent execution.
3. Ghi payment ledger hoặc reservation business row.
4. Ghi kết quả replayable (`SUCCEEDED`, response code/body hoặc resource ID).
5. Commit toàn bộ trong **cùng transaction**.

Khi transaction commit thành công, retry với cùng key chỉ đọc kết quả; khi transaction rollback, cả business write và record trạng thái có thể rollback theo chính sách, không để record “đã làm” nhưng business write chưa xảy ra.

```mermaid
flowchart TD
    A[POST + key + request fingerprint] --> B{Claim key atomic}
    B -->|Key mới| C[Thực thi side effect trong DB transaction]
    C --> D[Lưu kết quả + COMMIT]
    D --> E[Trả response]
    B -->|Key cũ| F{Fingerprint khớp?}
    F -->|Không| G[Từ chối conflict]
    F -->|Có| H{Status}
    H -->|SUCCEEDED / FAILED_FINAL| I[Replay kết quả]
    H -->|IN_PROGRESS| J[Trả pending / retry-later]
```

Không nên giữ database row lock lâu trong khi chờ external provider hoặc response mạng: điều đó có thể tăng contention và deadlock. Nếu side effect phải rời DB, dùng outbox/state machine như phần sau.

### 5.3. Side effect ở hệ thống ngoài cần protocol riêng

Nếu Payment API lưu row `IN_PROGRESS` rồi gọi một **payment provider bên ngoài**:

```text
Bước 1: Lưu intent trong DB
Bước 2: Gọi external payment processor
Bước 3: Cập nhật intent SUCCEEDED
```

Có ba điểm dễ crash:

- Crash sau bước 1: intent tồn tại nhưng chưa biết đã gửi provider chưa.
- Crash sau provider **đã thu tiền** nhưng trước bước 3: DB vẫn ghi `IN_PROGRESS`.
- Timeout từ provider ở bước 2: cũng không biết chắc provider có commit hay chưa.

Vì vậy `UNIQUE(idempotency_key)` ở DB nội bộ **không đủ** để đảm bảo không gọi external processor hai lần sau restart. Cần thêm:

- Một **provider-side idempotency key** ổn định (có thể dựa trên operation ID đã lưu) nếu provider hỗ trợ;
- Transactional outbox/worker có trạng thái, sao cho yêu cầu gửi được ghi bền vững cùng intent; worker có thể được chạy lại nhưng provider dedup theo key;
- API tra cứu giao dịch theo merchant reference/provider transaction ID và **reconciliation**;
- Cơ chế xử lý những trường hợp không còn biết kết quả (human review, dead-letter queue, compensation theo hợp đồng).

**Không tuyên bố “exactly once” chỉ vì dùng một DB transaction cục bộ cộng HTTP.** Trong mạng có lỗi, ứng dụng thường hướng tới **at-least-once delivery + idempotent effect** hoặc “effectively-once business outcome” trong phạm vi cam kết, không phải lời hứa mọi gói tin chỉ gửi một lần.

## 6. Hợp đồng HTTP khi request trùng hoặc vẫn đang chạy

Một API an toàn cần nói rõ caller nên làm gì với retry:

| Trường hợp | Status có thể dùng | Payload/hành vi nên mô tả |
|---|---|---|
| Tạo payment thành công lần đầu | `201 Created` hoặc `200 OK` | Có `paymentId` và business status ổn định. |
| Retry trùng key sau khi thành công | Có thể replay chính response 201/200 hoặc trả resource 200 theo hợp đồng | Không tạo payment thứ hai; cùng `paymentId`. |
| Request đã nhận nhưng chưa hoàn tất | `202 Accepted` + status URL, hoặc `409 Conflict` nếu đang xử lý | Trả operation ID/trạng thái để caller polling hoặc retry sau hạn chờ. |
| Cùng key nhưng nội dung khác | `409 Conflict` / `422 Unprocessable Content` theo hợp đồng | Không chạy side effect; thông báo xung đột nhưng không rò dữ liệu tenant khác. |
| Validation lỗi trước khi claim key | `400`/`422` | Nêu rõ có hay không lưu kết quả validation cho key đó. |
| Rate limiting/tạm quá tải | `429`/`503`, có thể kèm `Retry-After` | Chỉ retry có giới hạn, vẫn giữ key và deadline. |
| Kết quả hiện không thể xác minh | Có thể dùng trạng thái `UNKNOWN` qua status endpoint | Không giả báo “payment failed” nếu server có thể đã thu tiền. |

**Không có một bộ status code duy nhất mà mọi payment provider bắt buộc dùng**. Một số API replay chính xác status/body ban đầu, số khác trả operation resource. Tài liệu hợp đồng phải nói rõ client có thể nhận được những gì và liệu retry có an toàn.

### 6.1. Status endpoint giảm sự mơ hồ

Một thiết kế hữu ích:

```http
POST /payments
Idempotency-Key: <stable-key>
Content-Type: application/json

{"orderId":"O-42","amountMinor":500000,"currency":"VND"}
```

Nếu client timeout, thay vì gửi lại POST vô hạn:

```http
GET /payment-operations/by-key/<stable-key>
Authorization: Bearer <token>
```

Trả kết quả minh họa:

```json
{
  "operationId": "f4477bcc-9058-4c4f-bcf7-c86f6cdd960f",
  "state": "SUCCEEDED",
  "paymentId": "P-1"
}
```

Cần xác minh caller có quyền xem operation tương ứng. Key trong URL có thể lộ qua access logs/proxy history; production nên cân nhắc **opaque operation ID** hoặc một endpoint tra cứu qua đường dẫn/header/body phù hợp với chính sách bảo mật. Nếu dùng key trong URL, đánh giá secret/log leakage, hạn chế retention và không dùng key làm bearer credential.

**Không tồn tại operation trên status endpoint cũng chưa chắc nghĩa là chưa xử lý:** hệ thống có thể chưa đồng bộ, đã hết retention hoặc upstream tra cứu bất nhất. Hợp đồng cần xác định mức nhất quán và chính sách khi trạng thái chưa rõ.

## 7. Nhiều attempt cùng lúc: trường hợp concurrency và timeout

Hai retry của cùng một key có thể đến **chồng lấn**:

```mermaid
sequenceDiagram
    participant A as Caller attempt A
    participant B as Caller attempt B
    participant S as Payment service
    participant D as Shared DB
    A->>S: POST key=K
    S->>D: Claim K -> IN_PROGRESS
    Note over S: Processing chậm...
    B->>S: POST key=K
    S->>D: Claim K -> conflict
    D-->>S: K đã có, fingerprint giống
    S-->>B: 202 Pending / 409 In progress
    S->>D: Finalize K -> SUCCEEDED, P-1
    S-->>A: 201 P-1 (có thể mất trên mạng)
    B->>S: GET status của K
    S-->>B: SUCCEEDED, P-1
```

Nếu server chỉ lưu key **sau khi** gọi provider, cả A và B có thể cùng charge trước khi key được ghi — dedup quá muộn. **Claim phải diễn ra trước side effect**, theo một cơ chế atomic mà các server replicas cùng nhìn thấy.

Tuy nhiên, không nên khóa tài nguyên vô hạn:

- `IN_PROGRESS` có lease/heartbeat/timeout xử lý với logic phục hồi rõ ràng.
- Không cho một worker khác mặc nhiên chạy lại external side effect khi lease hết; nó phải **đối soát trước** hoặc dùng provider-side idempotency.
- Tất cả replicas phải dùng một nguồn lưu kết quả đủ nhất quán; cache in-memory riêng từng pod không đủ.
- Retry trùng key và fingerprint khác phải bị từ chối, kể cả khi request đầu đang chạy.
- Caller phải giới hạn attempts và deadline, không polling từng mili giây hoặc tạo tải nhân đôi do timeout quá ngắn.


## 8. Thiết kế HTTP client: kết quả UNKNOWN là một trạng thái hợp lệ

Một client gọi operation có side effect không nên biến mọi `IOException` thành “payment failed”. Nó có thể trả một outcome có kiểu rõ ràng cho tầng nghiệp vụ.

```java
public enum PaymentAttemptOutcome {
    CONFIRMED_SUCCESS,   // Upstream xác nhận kết quả theo hợp đồng.
    ACCEPTED_PENDING,    // Upstream đã nhận nhưng xử lý chưa xong.
    REJECTED_FINAL,      // Upstream xác nhận từ chối, chưa có side effect cần đối soát.
    UNKNOWN             // Không thể khẳng định server đã xử lý hay chưa.
}
```

Không phải mọi HTTP 4xx đều là `REJECTED_FINAL`; ví dụ `409` có thể là “idempotency key đang được xử lý” và `429` có thể là rate limiting. HTTP 5xx có thể xảy ra **sau khi** ghi nhận side effect, nên không tự ghi trạng thái business `FAILED`.

### 8.1. JDK HttpClient: dùng một key ổn định, không tự POST lại sau timeout

Ví dụ minh họa cách gửi **một attempt** qua JDK HttpClient. Khi không nhận được response, trả `UNKNOWN` và để tầng orchestration tra cứu operation hoặc áp dụng retry an toàn **chỉ khi hợp đồng server cho phép**.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class PaymentTransport {

    public enum Outcome {
        CONFIRMED_SUCCESS, ACCEPTED_PENDING, REJECTED_FINAL, UNKNOWN
    }

    public record AttemptResult(
            Outcome outcome, Integer status, String body) {}

    private final HttpClient client;

    public PaymentTransport(HttpClient client) {
        this.client = client;
    }

    public AttemptResult postOnce(
            URI endpoint,
            String jsonBody,
            String persistedIdempotencyKey,
            Duration remainingBudget
    ) throws InterruptedException {

        if (remainingBudget.isZero() || remainingBudget.isNegative()) {
            return new AttemptResult(Outcome.UNKNOWN, null, "");
        }

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(remainingBudget)
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", persistedIdempotencyKey)
                .POST(HttpRequest.BodyPublishers.ofString(jsonBody))
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            int code = response.statusCode();
            if (code == 200 || code == 201) {
                return new AttemptResult(
                        Outcome.CONFIRMED_SUCCESS, code, response.body());
            }
            if (code == 202) {
                return new AttemptResult(
                        Outcome.ACCEPTED_PENDING, code, response.body());
            }
            if (code == 400 || code == 422) {
                // Chỉ final nếu payment API đã quy định điều đó.
                return new AttemptResult(
                        Outcome.REJECTED_FINAL, code, response.body());
            }

            // 409 có thể đang xử lý; 429/5xx có thể mơ hồ.
            return new AttemptResult(
                    Outcome.UNKNOWN, code, response.body());
        } catch (IOException error) {
            // Lỗi ghi body, reset, timeout hoặc mất response:
            // server có thể đã xử lý. Không POST retry ở đây.
            return new AttemptResult(Outcome.UNKNOWN, null, "");
        }
    }
}
```

**Những điểm cần bổ sung khi triển khai thật:**

- `persistedIdempotencyKey` phải lấy từ operation record đã được lưu bền vững trước khi gọi, **không tạo random bên trong `postOnce()`**.
- `remainingBudget` phải được tính lại từ deadline của operation và nhỏ hơn giới hạn cục bộ. Không cấp lại toàn bộ budget cho mỗi lần gọi.
- `response.body()` ở đây chỉ minh họa JSON nhỏ. Với response lỗi lớn/không đáng tin, phải **giới hạn số byte** và không log raw body, vì có thể chứa secret/PII.
- Quy tắc 200/201/202/400/422 phải xác nhận với **API payment thật**; một số API dùng 200 cho trạng thái `PENDING`, hoặc lỗi nội dung request không chứng minh đã rollback.
- `InterruptedException` được truyền lên để caller ngừng operation/cancellation; không nuốt interrupt rồi retry.
- Với `IOException`, nên giữ exception/cause ở metadata/trace được redacted, nhưng không đổi thành business `FAILED`. Ví dụ trả `UNKNOWN` gọn để minh họa interface.
- JDK client/transport, proxy hoặc các lớp bên dưới có thể có logic phục hồi/truyền lại trong một số tình huống. **Đếm request server thực nhận** để xác định số attempts thực tế thay vì chỉ đếm `postOnce()`.

### 8.2. Spring RestClient: giữ nguyên bản chất HTTP error và transport error

`RestClient.retrieve()` thường ném `RestClientResponseException` khi status 4xx/5xx, còn lỗi I/O thường được bọc trong `ResourceAccessException`. Đừng catch rộng rồi đánh đồng các exception với “server chưa thanh toán”.

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public final class PaymentGateway {

    public record PaymentRequest(
            String orderId, long amountMinor, String currency) {}

    public record PaymentReceipt(String paymentId, String state) {}

    private final RestClient client;

    public PaymentGateway(RestClient client) {
        this.client = client;
    }

    public PaymentReceipt sendWithKnownKey(
            PaymentRequest request, String stableKey) {

        try {
            return client.post()
                    .uri("/payments")
                    .header("Idempotency-Key", stableKey)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(request)
                    .retrieve()
                    .body(PaymentReceipt.class);
        } catch (RestClientResponseException responseError) {
            // HTTP status đã có. Phân loại theo contract riêng.
            throw new PaymentOutcomeUncertainException(
                    "Payment response status: "
                    + responseError.getStatusCode().value(),
                    responseError);
        } catch (ResourceAccessException transportError) {
            // Không thấy response hoàn chỉnh: có thể đã commit.
            throw new PaymentOutcomeUncertainException(
                    "Payment transport outcome unknown", transportError);
        }
    }

    public static final class PaymentOutcomeUncertainException
            extends RuntimeException {
        PaymentOutcomeUncertainException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

Ở đây các HTTP error đều được đẩy lên để tầng nghiệp vụ **phân loại rõ ràng**; không có ý nói tất cả HTTP 4xx đều có kết quả không xác định. Trong thực tế nên dùng các exception/outcome riêng cho `REJECTED_FINAL`, `IN_PROGRESS` và `UNKNOWN`. Phần có tác dụng phụ không nên được gói trong `@Retryable` tổng quát khi chưa có idempotency contract.

Nếu dùng Spring Boot, tạo `RestClient` từ `RestClient.Builder` được inject, gắn request factory, pool, connect/read timeout phù hợp. Dùng chung client theo upstream và quản lý shutdown; **không tạo một transport mới cho mỗi retry**. Không đặt access token tĩnh toàn cục nếu token thay đổi theo tenant; áp header auth theo request.

### 8.3. Với WebClient, resubscribe có thể gửi POST lần nữa

Trong Reactor, `retryWhen` có thể subscribe lại publisher nguồn, khiến WebClient thực hiện **một HTTP exchange khác**.

```java
// Nguy hiểm nếu server không hỗ trợ idempotency.
Mono<PaymentReceipt> unsafe = webClient.post()
        .uri("/payments")
        .bodyValue(request)
        .retrieve()
        .bodyToMono(PaymentReceipt.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200)));
```

Đoạn trên chỉ minh họa **anti-pattern**; không khuyến khích chạy. Với POST có side effect, cách an toàn mặc định là gọi một attempt, dùng `timeout`/cancellation để giải phóng công việc phía client khi deadline hết, rồi đưa operation sang trạng thái **UNKNOWN** để tra cứu. Nếu contract hỗ trợ idempotency key, có thể tạo retry policy whitelist với cùng key, deadline tổng và backoff.

**Cancellation trong Reactor không phải rollback:** `timeout` có thể hủy subscription upstream nhưng server vẫn đang xử lý. Một `onErrorResume(TimeoutException.class, e -> Mono.empty())` có thể che kết quả không xác định thành “không có thanh toán”, gây lỗi nghiệp vụ nghiêm trọng.

## 9. Retry an toàn là quyết định có ngân sách và có điều kiện

Ngay cả khi upstream cam kết idempotency, retry cũng phải giới hạn số lần và thời gian. Một operation có deadline tổng **2 giây** không được phép chạy ba attempts mỗi lần 2 giây rồi backoff thêm.

```mermaid
flowchart TD
    A[Operation ID + key bền vững] --> B[Attempt HTTP]
    B --> C{Nhận kết quả rõ ràng?}
    C -->|Success| D[SUCCEEDED]
    C -->|Final rejection| E[FAILED_FINAL]
    C -->|Pending/ambiguous| F{Có status lookup?}
    F -->|Có| G[Tra cứu operation]
    G --> H{Status đã xác nhận?}
    H -->|Có| I[Trả trạng thái thật]
    H -->|Chưa| J{Retry theo hợp đồng an toàn và còn budget?}
    F -->|Không| J
    J -->|Không| K[UNKNOWN + reconciliation]
    J -->|Có| L[Retry cùng key, cùng fingerprint]
    L --> B
```

Một policy nên thỏa tất cả điều kiện:

1. **Server bảo đảm idempotency theo key/operation ID**, hoặc request là một hành động đã xác nhận có thể replay an toàn. Nếu không, ưu tiên status query/reconciliation thay vì retry.
2. **Request body có thể phát lại** (file bất biến, JSON nhỏ tái tạo được, không phải input stream chỉ đọc một lần).
3. **Lỗi được phân loại**: ví dụ 429/503, một số lỗi transport, hoặc trạng thái pending được server hướng dẫn retry; không retry mọi exception.
4. **`maxAttempts` có hạn**, bao gồm lần đầu; biết rõ các tầng retry khác.
5. **Cùng key và cùng fingerprint** qua mọi attempt; không thay đổi amount/beneficiary khi retry.
6. **Còn deadline** đủ cho backoff và attempt có ích; nếu không, dừng.
7. **Retry-After** được đọc theo hợp đồng nếu có; không chờ quá deadline còn lại.
8. **Giới hạn concurrent retry và backoff jitter** để không tạo retry storm khi upstream quá tải.
9. **Caller cancel** thì hủy work phía client theo transport, không tạo subscription/thread độc lập tiếp tục POST.

### 9.1. Timeline so sánh retry đúng và sai

Giả sử deadline tổng 1.200 ms, reserve 100 ms, mỗi attempt cap 400 ms.

| Mốc | Trạng thái | Quyết định |
|---|---|---|
| `t=0` | Gửi POST key K, operation O-42 | Chỉ một intent. |
| `t=300 ms` | Transport timeout sau khi server đã commit | Mark `UNKNOWN`, không tạo key mới. |
| `t=350 ms` | Gọi status API theo operation O-42 | Nếu `SUCCEEDED`, kết thúc không retry. |
| `t=520 ms` | Status trả `IN_PROGRESS` | Theo hợp đồng, có thể tiếp tục polling có hạn. |
| `t=850 ms` | Còn 350 ms trước deadline, reserve 100 ms | Chỉ thực hiện thêm call nếu thời gian hữu ích đủ. |
| `t=1.100 ms` | Còn đúng reserve | Không gửi retry mới; đưa trạng thái sang reconciliation. |

Nếu server không có status API, việc gửi lại **cùng key** chỉ an toàn khi upstream thực thi key đúng. Nếu cả idempotency lẫn status lookup đều không có, với side effect nhạy cảm giải pháp có thể là **không tự retry** và thực hiện đối soát/thủ công theo cơ chế doanh nghiệp.

### 9.2. Đừng nhân số attempts qua nhiều tầng

Có thể có nhiều tầng retry không nhìn thấy từ gateway:

```text
Order Service (Resilience4j / Spring Retry)
    -> Spring RestClient / Feign
    -> Apache / OkHttp / JDK HTTP client internals
    -> Service mesh / gateway / reverse proxy
    -> Payment API
```

Giả sử lớp A thử lại 3 lần và lớp B cũng có 3 attempts, upstream có thể nhận **tối đa 9 attempts** cho một lời gọi ở lớp A, chưa kể các hop khác. Một số proxy mặc định chỉ retry method được coi là an toàn, nhưng không được suy đoán chính sách triển khai.

Hãy chọn **một nơi sở hữu retry nghiệp vụ**, vô hiệu hoặc cấu hình rõ retry transport/proxy có thể tác động tới POST, và kiểm chứng tổng số HTTP requests thực nhận bằng integration test. Từ góc nhìn tài chính, ngay cả khi server dedup, 9 requests vẫn tạo tải và có thể giữ locks/threads.

## 10. Operation ID, idempotency key và kết quả bền vững

Một kiến trúc thực tế có hai ID:

- **Business operation ID**: `paymentIntentId`, do hệ thống sở hữu, dùng để tra cứu/đối soát lâu dài.
- **Idempotency key**: khóa của một HTTP operation theo contract với upstream, dùng lại qua attempts trong cửa sổ retention.

Chúng có thể cùng giá trị nếu thiết kế/cross-system policy cho phép, nhưng ý nghĩa phải rõ. Nếu một operation cần gọi nhiều đối tác khác nhau, mỗi upstream có thể có **key riêng** được suy ra/lưu theo relation với operation ID.

```text
payment_intent
  intent_id
  merchant_id
  order_id
  amount_minor
  currency
  upstream_idempotency_key
  state: NEW | SUBMITTING | UNKNOWN | SUCCEEDED | FAILED_FINAL
  provider_payment_id
  last_attempt_at
  last_observed_status
  next_reconciliation_at
```

**Một quy tắc quan trọng:** Khi ứng dụng restart, record intent bền vững cho phép truy lại cùng key. Nếu key chỉ nằm trong memory của request handler, tiến trình restart sẽ mất cơ chế chống trùng và một job retry sau đó có thể tự tạo key mới.

### 10.1. Transactional outbox và worker

Khi xử lý payment hoặc gọi external gateway, có thể dùng outbox:

```mermaid
flowchart LR
    A[HTTP order request] --> B[DB transaction]
    B --> C[Lưu payment intent]
    B --> D[Lưu outbox event]
    D --> E[Worker nhận event]
    E --> F[Payment provider với stable key]
    F --> G[Status/reconciliation]
    G --> H[Finalize intent]
```

Một transaction có thể ghi **intent + outbox event** cùng nhau. Worker lấy event và gọi provider, sau đó cập nhật trạng thái; nếu worker crash, event được xử lý lại. Vì vậy **worker delivery có thể at-least-once**, và **provider idempotency/reconciliation** mới giúp tránh charge trùng.

Không đánh đồng “outbox đảm bảo event không bị mất trong transaction cục bộ” với “provider chỉ nhận đúng một HTTP request”. Outbox bảo đảm độ bền giao việc, còn hiệu ứng xuyên hệ thống cần protocol dedup độc lập.

### 10.2. Hồi phục record IN_PROGRESS bị treo

Không nên để `IN_PROGRESS` tồn tại mãi. Có thể dùng lease có hạn và reaper/reconciliation worker, nhưng phải đảm bảo:

- Khi lease hết, **không giả định side effect chưa xảy ra**;
- Tìm provider payment theo provider reference/merchant operation ID/idempotency key nếu API có hỗ trợ;
- Nếu provider xác nhận thành công, finalize record mà **không charge lại**;
- Nếu xác nhận thất bại cuối, cập nhật `FAILED_FINAL`;
- Nếu chưa biết, giữ `UNKNOWN`, lên lịch tra cứu tiếp và cảnh báo nếu vượt ngưỡng;
- Chỉ retry create khi contract idempotency vẫn còn hiệu lực và policy cho phép.

Với giao dịch tài chính, có thể cần đối soát cả dữ liệu cuối ngày/settlement theo quy trình của tổ chức.

## 11. Timeout và hủy không xóa side effect đã xảy ra

Có thể dùng blocking JDK, RestClient, Feign hoặc WebClient. Dù tầng client có:

- `connectTimeout` và `read/responseTimeout`;
- Deadline end-to-end;
- `CompletableFuture.cancel(true)`;
- `Subscription.cancel()` hoặc Reactor `timeout`;

... thì chúng chỉ điều khiển **việc chờ/gửi/đọc tại phía client**, không tạo transaction rollback ở payment server. Với nhiều hop, việc gửi TCP RST hoặc HTTP/2 stream reset có thể xảy ra **sau** server commit.

Do đó khi caller cancel:

1. Dừng các **attempt mới** và background retries gắn với request.
2. Release connection/response streams theo client thực tế; hủy không đồng nghĩa socket đóng ngay trong mọi transport.
3. Ghi lại intent và trạng thái `UNKNOWN` nếu request có thể đã tới upstream.
4. Chuyển phần xác minh sang job/reconciliation bền vững nếu business cần biết kết quả, kể cả người dùng đã rời trang.
5. Khi trạng thái thực sự có, cung cấp kết quả qua GET status, webhook/event hoặc cơ chế thông báo tương ứng.

**Không để business-critical reconciliation chạy như một `subscribe()` fire-and-forget trong WebFlux handler.** Khi client disconnect, subscription request có thể bị hủy, và job không bền vững có thể mất sau process restart. Dùng queue/outbox, trạng thái lưu trong DB và worker được quản lý.

## 12. Bảo mật và giới hạn quyền với idempotency

Idempotency record không chỉ là optimization. Nó có thể chứa kết quả payment, order và metadata nhạy cảm, vì vậy cần bảo vệ:

- **Scope key theo tenant/merchant và operation type**. Không để tenant B đoán được key của A rồi đọc `paymentId` hay response cũ.
- **Authorize trước khi replay** kết quả từ record dedup; không coi việc có key là quyền truy cập.
- **Fingerprint không thay thế auth**. Hash payload không cho phép xác nhận caller sở hữu operation.
- **Key phải khó đoán và đủ độ dài/entropy** theo yêu cầu hợp đồng; giới hạn độ dài header để tránh abuse.
- **Không log token**, private data hoặc đầy đủ body/headers; có thể log key đã hash/đã rút gọn sau khi đánh giá chính sách bảo mật.
- **Rate limit và quota** cho requests trùng key/polling; tránh kẻ xấu giữ quá nhiều `IN_PROGRESS` rows.
- **Đường dẫn status query** không tiết lộ operation của tenant khác; đặc biệt không gắn raw key nhạy cảm vào URL nếu access logs không được redacted.
- **Retention** và xóa dữ liệu tuân theo yêu cầu compliance nhưng không làm mất khả năng đối soát/không trùng nghiệp vụ trong cửa sổ cần thiết.

Nếu idempotency key được client trình bày trong request, xử lý nó như metadata có ảnh hưởng bảo mật; kiểm tra cấu trúc, kích thước, phép so sánh và cách ghi log.

## 13. Quan sát: tách HTTP attempt khỏi business operation

Một hệ thống có thể ghi “1 client action, 3 HTTP attempts, 1 payment” mà vẫn thành công. Nếu chỉ đếm HTTP 201, có thể hiểu sai tác dụng phụ.

| Chỉ số | Ý nghĩa |
|---|---|
| `business_operation_id` trong trace/log | Gom nhiều HTTP attempts về một intent. |
| `idempotency_outcome`: NEW / REPLAY / IN_PROGRESS / CONFLICT | Biết server đã dedup hay chưa, có sự cố key reuse hay không. |
| `attempt_number` và `retry_reason` | Theo dõi retries do timeout, 429/503 hoặc socket reset. |
| `unknown_outcome_count` | Có bao nhiêu operation client chưa xác định kết quả. |
| `reconciliation_lag` và `reconciliation_success_rate` | Đo thời gian chuyển UNKNOWN sang trạng thái đã xác nhận. |
| `duplicate_business_effect_count` | Chỉ số quan trọng nhất: có side effect bị lặp hay không. |
| `http_status`, transport cause, connect/read timeout | Phân biệt HTTP response với lỗi I/O. |
| `pool_pending`, `leased` và deadline remaining | Phát hiện lỗi do chờ connection khiến retry tăng. |
| `payment_provider_reference` trong log có kiểm soát | Giúp đối soát transaction trên provider. |

Metric labels nên có cardinality thấp, ví dụ tên upstream, operation type, result category, HTTP status. **Không gắn mọi idempotency key hoặc operation ID làm metric label**; các ID này có thể vào trace/log với quyền truy cập, retention và redaction phù hợp.

### 13.1. Cách phân tích một sự cố thực tế

Một incident có thể biểu hiện: người dùng nhấn “Thanh toán” một lần nhưng có hai khoản thu. Quy trình tìm nguyên nhân:

1. Xác định các business operations liên quan tới `orderId` và thời điểm.
2. Ghép mọi HTTP attempts qua trace/correlation ID và idempotency key.
3. Tìm xem key có **thay đổi giữa attempts** không, hay hai requests cùng key đã vượt race vì thiếu unique constraint.
4. Kiểm tra payment provider có hỗ trợ idempotency và key đã được truyền tới provider chưa.
5. Xác nhận response 201 bị mất ở hop nào, proxy/client có retry POST tự động không.
6. Kiểm tra storage record/transaction có ghi kết quả **trước khi** trả response không.
7. Khắc phục giao dịch lặp bằng quy trình nghiệp vụ có kiểm soát; không tự động refund/charge trong quá trình điều tra khi trạng thái chưa chắc.
8. Bổ sung regression tests: timeout sau commit, concurrent duplicate requests và process restart.

**Đừng chỉ tăng read timeout để “hết duplicate”.** Timeout dài hơn có thể giảm tần suất nhưng không loại bỏ được tình huống mất response hoặc retry trong tương lai.

## 14. Kiểm thử fault injection: server commit rồi không trả response

Test quan trọng nhất cho bài này phải chứng minh hai điều **độc lập**:

1. Sau timeout/mất response, **cùng idempotency key không tạo side effect thứ hai**.
2. Client **không báo chắc là thất bại** chỉ vì không nhận được response.

### 14.1. Tình huống kiểm thử đầu-cuối

Dùng WireMock, MockWebServer, test HTTP server điều khiển socket hoặc proxy test có fault injection. Với bài toán payment, server stub hoặc ứng dụng server thực (trên DB test) cần thực hiện theo trình tự:

```text
1. Client tạo intent O-42 và lưu idempotency key K trong DB.
2. Client POST /payments, header K.
3. Server claim K và ghi payment P-1 vào DB test -> COMMIT.
4. Sau commit, test server đóng kết nối / không gửi HTTP response.
5. Client nhận timeout hoặc IOException -> trạng thái UNKNOWN.
6. Client tra cứu status K hoặc gửi lại POST K theo contract server.
7. Server trả kết quả P-1 đã lưu, không tạo P-2.
8. Assert số business payment rows = 1, số charge calls tới provider = 1
   (khi provider idempotency được giả lập đúng).
```

**Lưu ý kỹ thuật:** Nếu mock HTTP server “commit” chỉ bằng cách tăng counter trong RAM, bạn chưa chứng minh unique constraint hoặc khả năng phục hồi sau restart. Dùng DB thật trong integration test hoặc test container khi cần chứng minh atomicity. Với provider bên ngoài, dùng fake provider cũng phải mô phỏng dedup theo key, không chỉ đếm request raw.

### 14.2. Test concurrency với cùng key

Gửi đồng thời hai requests:

```text
A: POST K, amount=500000, order=O-42
B: POST K, amount=500000, order=O-42
```

Assert:

- Chỉ có **một** operation record với key K trong tenant.
- Chỉ có **một** payment business effect.
- Response thứ hai là replay `SUCCEEDED` hoặc trạng thái `IN_PROGRESS` theo contract, không phải payment mới.
- Nếu B dùng **amount=800000** với cùng key, server trả lỗi fingerprint conflict và **không thay đổi payment cũ**.
- Sau restart một hoặc nhiều server instances, truy vấn key vẫn nhận ra operation đã lưu.
- Nếu key được gửi từ tenant khác, không có lộ kết quả/chi tiết thanh toán.

Test `synchronized` trên một instance không chứng minh dedup đa instance. Chạy hai replicas dùng chung database test và đưa requests đồng thời, chú ý transaction isolation, unique constraint và lock contention.

### 14.3. Ma trận kiểm thử đầy đủ

| Kịch bản | Kết quả cần bảo đảm |
|---|---|
| Response 201 bình thường | Client thấy `SUCCEEDED` và payment được tạo một lần. |
| Server commit rồi response bị cắt | Client `UNKNOWN`; tra cứu/retry cùng key chỉ có một payment. |
| Timeout trước khi gửi request | Không tạo payment mới cho attempt này; nếu operation đã thử trước đó vẫn phải kiểm tra. |
| HTTP 504 từ gateway sau backend commit | Không coi 504 là rollback; reconciliation thấy payment. |
| Hai requests cùng key đến đồng thời | Unique constraint/atomic claim ngăn hai executions. |
| Cùng key nhưng amount/currency khác | Fingerprint conflict; không sửa operation đã claim. |
| Caller tạo key mới mỗi retry | Test phải **phát hiện duplicate**; giữ làm negative test. |
| Provider commit rồi service crash trước khi update DB | Worker phục hồi và query provider/dedup, không charge lần nữa. |
| Retry worker sau process restart | Dùng lại key đã lưu bền vững. |
| Key hết retention | Không tự retry một side effect cũ; dùng business operation reference để đối soát. |
| HTTP 429/503 có `Retry-After` dài hơn deadline | Dừng retry và lưu trạng thái phù hợp. |
| Retry của HTTP library + application cùng bật | Đếm attempts thực nhận, phát hiện retry chồng tầng. |
| Caller cancel giữa HTTP POST | Hủy local work đúng cách; job reconciliation tồn tại bền vững. |
| Lỗi TLS truststore hoặc hostname | Không retry mù quáng và không tắt kiểm tra TLS. |
| Body upload chỉ đọc một lần | Không replay một InputStream đã tiêu thụ. |
| Body lỗi rất lớn/stream bị cắt | Không giữ body vô hạn trên heap; dọn resource. |

### 14.4. Test phải assert business effect, không chỉ HTTP status

Một test “client gọi retry và cuối cùng nhận 201” **chưa đủ**. Có thể server đã tạo hai payment nhưng chỉ trả response của lần hai. Phải assert DB ledger/charge count/resource uniqueness.

Tương tự, test “client timeout sau 300 ms” chưa chứng minh đã xảy ra **sau commit**. Cần cơ chế synchronization trong test: backend ghi record, báo tín hiệu COMMITTED cho test harness, rồi harness mới chủ động drop response.

Đối với fault injection trên socket thật, không dùng timing mong manh kiểu `Thread.sleep(300)` rồi hy vọng đúng thứ tự; dùng latch/barrier/fake transport/controlled proxy để đảm bảo có sự kiện commit trước disconnect.

## 15. Bài thực hành: Payment Gateway an toàn trước timeout sau commit

**Đề bài:** Một Checkout Service gọi Payment API tạo giao dịch. SLO trả HTTP cho client là 2 giây. Payment API có thể commit thành công rồi mất response. Một số instances chạy song song; service dùng PostgreSQL, có external payment provider hỗ trợ idempotency key và API tra cứu giao dịch.

Yêu cầu bạn thiết kế:

1. **Operation lifecycle** có `NEW`, `IN_PROGRESS`, `SUCCEEDED`, `FAILED_FINAL`, `UNKNOWN`, lưu bền vững cùng order ID, amount/currency, stable key và reference provider.
2. **REST contract** `POST /payments` nhận `Idempotency-Key`, trả kết quả cũ khi duplicate cùng fingerprint; trả lỗi khi key trùng mà body khác; cung cấp status endpoint theo operation ID.
3. **Storage schema** unique trên tenant + operation type + key; claim atomic trước side effect, không dùng check-then-insert; xác định transaction boundaries.
4. **External provider** nhận một stable idempotency key qua mọi attempts/worker restarts; nếu provider không hỗ trợ, hãy mô tả quy trình đối soát và giới hạn của đảm bảo chống duplicate.
5. **HTTP client** dùng JDK HttpClient, Spring RestClient hoặc WebClient, có connect/response timeout và deadline tổng 2 giây. Không tạo UUID trong hàm retry; không reset deadline qua mỗi attempt.
6. **Retry policy** có `maxAttempts`, backoff+jitter, phân loại 429/503 và lỗi transport, tôn trọng `Retry-After`, stop khi deadline hết. Nếu kết quả mơ hồ, ưu tiên status query và reconciliation.
7. **Worker phục hồi** xử lý record `UNKNOWN` hoặc `IN_PROGRESS` quá hạn bằng cách tra cứu provider trước khi phát lệnh mới; bảo đảm restart không mất key.
8. **Testing**: commit rồi drop response, hai POST đồng thời cùng key, mismatch fingerprint, provider commit rồi worker crash, key hết retention và backend HTTP 504.
9. **Observability**: số operations vs attempts vs charges, dedup replay, unknown backlog, reconciliation latency, p95/p99 và không rò secret.

**Tiêu chí đạt:** Dù client timeout sau server commit hoặc retry job chạy lại, **một business intent chỉ tạo một payment** trong các tình huống server/provider đã cam kết hỗ trợ idempotency. Không coi UNKNOWN là FAILED. Khi chưa thể biết kết quả, hệ thống ghi trạng thái và đối soát thay vì tạo intent khác.

## 16. Những sai lầm dễ gây nhân đôi nghiệp vụ

- **“Timeout nghĩa request chưa tới server.”** Sai: server có thể đã commit và chỉ response bị mất.
- **“HTTP 500/504 bảo đảm backend rollback.”** Sai: các hop hoặc side effect bên ngoài có thể đã xử lý.
- **“POST có Idempotency-Key header là an toàn.”** Sai: server phải thực thi key atomic và đúng phạm vi.
- **“Cùng JSON nghĩa cùng ý định thanh toán.”** Sai: hai operations độc lập có thể có body giống nhau.
- **“UUID mới cho mỗi retry giúp tránh conflict.”** Sai: nó xóa cơ chế dedup, tạo nhiều intents.
- **“`existsByKey()` trước rồi `save()` đủ chống race.”** Sai: hai replicas có thể cùng thấy chưa tồn tại.
- **“Lưu idempotency record sau khi charge là đủ.”** Sai: nếu crash/timeout trước khi lưu, retry có thể charge lại.
- **“Unique constraint DB nội bộ bảo đảm gọi external provider đúng một lần.”** Sai: còn khoảng trống giữa provider commit và local DB update.
- **“Có outbox nghĩa external HTTP exactly once.”** Sai: delivery có thể lặp; cần provider-side dedup/reconciliation.
- **“Key lưu 24 giờ thì retry sau vài ngày vẫn an toàn.”** Sai: sau retention, server có thể coi key là mới.
- **“Thấy 202/409 nghĩa không có side effect.”** Sai: có thể đang xử lý; phải đọc đúng status contract.
- **“Tăng read timeout sẽ giải quyết hoàn toàn duplicate.”** Sai: vẫn có lỗi mạng và mất response.
- **“Retry ở nhiều tầng càng tăng độ tin cậy.”** Sai: nhân attempts, gây quá tải và tăng nguy cơ duplicate.
- **“Cancel POST nghĩa server đã dừng.”** Sai: cancellation là tín hiệu phía client, không rollback server.
- **“Chỉ assert HTTP 201 ở test retry.”** Sai: phải assert business effect count bằng một và kiểm tra trạng thái khi response bị mất.

## 17. Tổng kết và câu hỏi tự kiểm tra

Một HTTP retry có thể lặp request nhưng không được phép nhân đôi một **ý định nghiệp vụ**. Khi client bị timeout sau khi server đã xử lý, kết quả là **không xác định** cho đến khi có bằng chứng. Với operation có side effect, cách an toàn là:

1. Tạo operation ID và idempotency key **một lần**, lưu bền vững.
2. Server **claim key atomic** trước side effect, kiểm tra fingerprint và replay kết quả cho duplicate.
3. Nếu tác động ra external provider, truyền key idempotent xuyên hệ thống hoặc xây quy trình **reconciliation**.
4. Có retry budget, deadline tổng, backoff, xử lý cancellation và đếm toàn bộ attempts thực tế.
5. Kiểm thử bằng tình huống **commit trước, response mất sau**, đồng thời kiểm chứng chỉ một business effect.

**Tự kiểm tra:** Vì sao socket timeout không cho phép kết luận server chưa ghi payment? Nếu hai POST cùng key tới hai replicas trong cùng mili giây, bước nào phải atomic? Vì sao unique key trong database cục bộ chưa đủ khi có payment provider bên ngoài? Khi key hết retention mà kết quả vẫn UNKNOWN, có nên retry không? Một test cần assert những gì ngoài HTTP status để chứng minh không tạo giao dịch trùng?
