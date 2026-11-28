# Thiết kế retry có giới hạn với exponential backoff và jitter

Ứng dụng bán hàng gọi API kho để tạo bản giữ hàng. Lần đầu nhận `503 Service Unavailable` do hệ thống kho đang chuyển vùng. Nếu client gửi lại ngay, và hàng nghìn client khác cũng làm thế, API vừa phục hồi có thể chịu một **đợt lưu lượng lớn hơn lần đầu**, tiếp tục quá tải. Nhưng nếu client không bao giờ thử lại, một sự cố thoáng qua vài trăm mili giây lại làm hỏng nhiều đơn hàng có thể hoàn thành.

**Retry** là gửi lại một thao tác sau khi gặp lỗi hoặc không nhận được kết quả. **Exponential backoff** làm khoảng chờ tăng dần giữa các lần thử. **Jitter** bổ sung ngẫu nhiên để các client không đồng loạt thử lại đúng cùng một thời điểm. Cả ba chỉ có ích khi kèm **giới hạn số lần, tổng thời gian, ngân sách tài nguyên và điều kiện an toàn của thao tác**.

Bài thuộc chương **Độ tin cậy và hành vi khi có sự cố** của module **INTEGRATION_API_FUNDAMENTALS**. Theo mục tiêu module, API được thiết kế như **hợp đồng giao tiếp giữa các hệ thống**: từ request–response, HTTP và dữ liệu trao đổi đến lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Vì thế bài sẽ không chỉ đưa một công thức chờ, mà thiết kế **chính sách retry hai phía cùng hiểu**, có thể triển khai, kiểm thử và giám sát.

Các URL, thời hạn, tỷ lệ, ngưỡng, code và ví dụ sau là **lựa chọn minh họa**, không phải mặc định bắt buộc của HTTP hay mọi nhà cung cấp. Quy tắc retry của endpoint thực tế phải được công bố trong API contract và phù hợp rủi ro nghiệp vụ.

## 1. Retry giải quyết vấn đề gì, và không giải quyết vấn đề gì?

Hệ thống tích hợp có thể gặp sự cố **tạm thời**:

- Một kết nối TCP bị ngắt trước khi gửi đủ dữ liệu.
- Reverse proxy trả `502 Bad Gateway` khi upstream khởi động lại.
- Service trả `503 Service Unavailable` trong lúc quá tải ngắn.
- Client bị giới hạn tần suất và nhận `429 Too Many Requests`.
- Một request bị timeout do mạng chậm hoặc hàng đợi quá tải.
- Một replica chưa thấy dữ liệu mới trong mô hình nhất quán cuối cùng, nếu endpoint **có hợp đồng riêng cho retry trường hợp này**.

Trong những tình huống phù hợp, retry có thể chuyển kết quả từ thất bại thành thành công **mà người dùng không phải thao tác lại**. Nhưng retry không tự khắc phục:

- Credential bị từ chối, quyền không đủ hoặc cấu hình endpoint sai.
- Dữ liệu request không đạt validation hay vi phạm quy tắc nghiệp vụ.
- Một precondition `If-Match` đã sai vì resource đổi phiên bản.
- Một bug luôn tái hiện, lỗi schema hoặc dịch vụ phụ thuộc ngừng hoạt động dài.
- Side effect đã commit nhưng response bị mất: gửi lại mù có thể **nhân đôi** thao tác.

**Lỗi có thể xuất hiện tạm thời không đồng nghĩa request luôn an toàn để retry.** Phải xem cả **nguyên nhân lỗi** lẫn **ngữ nghĩa của thao tác**.

### 1.1. Mục tiêu của retry policy

Một retry policy tốt phải trả lời sáu câu hỏi:

1. **Retry khi nào?** Phân loại kết quả HTTP, lỗi mạng và lỗi nghiệp vụ.
2. **Retry thao tác nào?** Method và endpoint có idempotent hoặc idempotency protection không?
3. **Chờ bao lâu?** Backoff tăng dần, jitter và thông tin `Retry-After` từ server.
4. **Dừng khi nào?** `maxAttempts`, deadline toàn thao tác, quota và retry budget.
5. **Giữ gì giữa các lần thử?** Cùng logical operation, request payload và `Idempotency-Key`.
6. **Đo và điều chỉnh thế nào?** Telemetry, lỗi cuối cùng, tỷ lệ hồi phục, tổng tải và trải nghiệm người dùng.

Đừng triển khai chỉ bằng một câu lệnh kiểu “`catch` lỗi rồi gọi lại” vì nó không trả lời được các câu hỏi trên.

## 2. Tình huống xuyên suốt: tạo reservation khi API kho tạm quá tải

Request tạo bản giữ hàng:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 1c77f118-efdd-466d-9dcf-d90da24ab95b

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 3}]
}
```

Giả sử provider **công bố** rằng endpoint hỗ trợ `Idempotency-Key`, có lưu kết quả theo phạm vi tenant/client/thao tác và ngăn tạo reservation trùng trong thời hạn quy định. Lần đầu API chưa nhận công việc vì quá tải:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 2
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/temporarily-unavailable",
  "title": "Dịch vụ tạm thời chưa sẵn sàng",
  "status": 503,
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "detail": "Có thể thử lại theo chính sách retry đã công bố."
}
```

`Retry-After: 2` là **gợi ý chờ ít nhất khoảng hai giây** trước khi thử lại theo semantics của response, không phải bảo đảm yêu cầu tiếp theo sẽ thành công. Với một deadline toàn thao tác chỉ còn một giây, client **nên dừng**, không tự bỏ qua thời gian chờ để “cố thêm một lần”.

Sau một lần thử lại được phép:

```http
HTTP/1.1 201 Created
Location: /v1/reservations/res_8472
Content-Type: application/json

{
  "id": "res_8472",
  "externalOrderId": "order-1042",
  "status": "reserved"
}
```

Nếu response `201` thất lạc, client vẫn dùng **cùng idempotency key và cùng payload tương đương** khi retry, vì trạng thái server có thể đã commit. Không đổi key mỗi lần network timeout.

### 2.1. Một lần thử không nhất thiết bằng một transaction

Một request có thể đi qua gateway, service, database và queue. Khi client mất kết nối, ta không biết chắc lệnh đã dừng ở lớp nào. Vì vậy:

| Điều client thấy | Điều thực tế có thể xảy ra | Có thể retry ngay không? |
| --- | --- | --- |
| Chưa thiết lập được kết nối | Thường server chưa nhận request, nhưng cần đánh giá stack/proxy cụ thể | Có thể, nếu thao tác và retry policy phù hợp. |
| Timeout đọc response | Server có thể chưa xử lý, đang xử lý hoặc **đã commit** | Chỉ retry an toàn khi có idempotency/bảo vệ side effect hoặc đối soát. |
| HTTP `503` từ gateway | Upstream có thể chưa nhận hoặc đã xử lý một phần | Không tự kết luận “chắc chắn chưa commit”. |
| HTTP `429` | Đã chạm giới hạn tại một lớp | Tôn trọng thời gian chờ/quota; không mở thêm luồng retry. |
| HTTP `201` | Đã có thành công theo hợp đồng | **Dừng retry**, không gửi lại vì muốn “chắc chắn”. |

## 3. Chọn lỗi nào được retry

### 3.1. Phân loại HTTP status

| Status/tình huống | Có thể retry? | Quy tắc thận trọng |
| --- | --- | --- |
| `408 Request Timeout` | Có điều kiện | Server không nhận đầy đủ request đúng hạn; vẫn đánh giá idempotency và deadline. |
| `429 Too Many Requests` | Thường có điều kiện | Tôn trọng `Retry-After` nếu có, tránh tạo thêm áp lực. |
| `500 Internal Server Error` | Chỉ khi contract cho phép và lỗi có khả năng tạm thời | Không phải mọi `500` là transient; kết quả side effect có thể chưa rõ. |
| `502 Bad Gateway` | Thường có điều kiện | Có thể do upstream tạm lỗi; request có thể đã được xử lý. |
| `503 Service Unavailable` | Thường có điều kiện | Tôn trọng `Retry-After`, load-shedding và circuit breaker. |
| `504 Gateway Timeout` | Có điều kiện | Upstream có thể đã commit; không retry `POST` mù. |
| `400 Bad Request` | Thường **không** | Cú pháp request cần sửa. |
| `401 Unauthorized` | Không retry y nguyên với credential cũ | Có thể thực hiện luồng cấp/refresh credential **riêng**, có giới hạn, rồi gửi lại nếu an toàn. |
| `403 Forbidden` | Thường **không** | Không đủ quyền; chờ vài mili giây không sửa được quyền. |
| `404 Not Found` | Mặc định **không** | Chỉ cân nhắc khi API công bố eventual consistency/polling riêng. |
| `409 Conflict` | **Tùy mã lỗi** | Xung đột nghiệp vụ thường cần can thiệp; `IDEMPOTENCY_OPERATION_IN_PROGRESS` có thể được retry theo hợp đồng. |
| `412 Precondition Failed` | Không retry y nguyên | Phải đọc lại resource/ETag, giải quyết xung đột. |
| `422 Unprocessable Content` | Thường **không** | Sửa validation hoặc ngữ nghĩa request. |
| `501 Not Implemented` | **Không** | Server không hỗ trợ chức năng, backoff không sửa được. |
| `2xx` thành công | **Không** | Kết thúc hoặc chuyển sang workflow tiếp theo theo hợp đồng. |

Bảng là **chính sách gợi ý**, không phải mệnh đề “mọi `5xx` đều được retry”. Provider có thể phát một mã lỗi ứng dụng ổn định để consumer phân loại cụ thể hơn, nhưng **không được cho code override semantics bảo mật hoặc idempotency**.

### 3.2. Lỗi network và TLS

| Lỗi | Cách xử lý |
| --- | --- |
| Connect timeout hoặc connection reset trước khi gửi request hoàn chỉnh | Có thể transient; áp giới hạn và policy. |
| Read timeout khi chờ response | Kết quả có thể **chưa rõ**, cần bảo vệ duplicate side effect. |
| DNS timeout tạm thời | Có thể retry giới hạn; kiểm tra cấu hình DNS và deadline. |
| DNS `NXDOMAIN` hoặc hostname sai cố định | Không retry liên tục; thường là cấu hình hoặc tên không tồn tại. |
| TLS certificate sai hostname/hết hạn/CA không được tin | **Không** retry như lỗi tạm thời; không tắt certificate verification để “chữa lỗi”. |
| Request bị hủy chủ động do người dùng hoặc deadline | **Không** retry; phải tôn trọng cancellation. |

Một số thư viện gộp nhiều lỗi dưới tên `IOException` hoặc `NetworkError`. **Tên exception quá chung không đủ để quyết định retry.** Nên phân biệt lỗi trước kết nối, trong lúc gửi, sau khi gửi và lỗi cấu hình bảo mật nếu nền tảng cho phép.

### 3.3. Phân loại theo application error code

Ví dụ hợp đồng có thể công bố:

```json
{
  "code": "DEPENDENCY_TEMPORARILY_UNAVAILABLE",
  "status": 503,
  "retryable": true
}
```

Trong ví dụ, `retryable` là **extension field** do ứng dụng định nghĩa, không phải bảo đảm của HTTP hay RFC 9457. Dù code này có retry được, client còn phải kiểm tra **logical operation, `Idempotency-Key`, deadline và ngân sách**.

Ngược lại:

```json
{
  "code": "INSUFFICIENT_STOCK",
  "status": 409,
  "retryable": false
}
```

không nên bị lặp vô hạn để “chờ hết hàng tự hồi phục”; đó thường là kết quả nghiệp vụ yêu cầu thay đổi số lượng/kho hoặc trao đổi với người dùng.

### 3.4. Chỉ retry một lỗi `404` đặc biệt khi có hợp đồng

Một API eventual-consistency có thể trả `404` trong thời gian replica chưa thấy tài nguyên vừa tạo. Nếu provider **công bố rõ** rằng `GET /operations/{id}` có thể chưa thấy job trong khoảng propagation và đưa ra thời hạn polling, client có thể poll giới hạn.

Đừng áp ngoại lệ này cho mọi endpoint `404` vì nó tạo traffic không cần thiết và có thể che lỗi route/permission. **Polling trạng thái job** là một workflow có contract, không phải lời mời retry mọi kết quả “not found”.

## 4. Điều kiện an toàn của thao tác trước khi retry

Chính sách retry phải bắt đầu từ **ngữ nghĩa thao tác**, không chỉ status.

| Thao tác | Rủi ro khi gửi lại | Chính sách thường phù hợp |
| --- | --- | --- |
| `GET /v1/products` | Đọc dữ liệu, không có side effect dự định | Có thể retry transient failures có giới hạn; vẫn xét chi phí, cache và deadline. |
| `HEAD /v1/products/42` | Chỉ lấy metadata | Tương tự GET nếu implementation tuân semantics. |
| `PUT /v1/products/42` cùng representation | HTTP idempotent về tác động dự định | Có thể retry khi phù hợp, nhưng xét conditional update và các tác dụng phụ ngoài dự định. |
| `DELETE /v1/reservations/42` | HTTP idempotent về tác động dự định | Có thể retry, nhưng response có thể khác và workflow cần xác minh trạng thái. |
| `POST /v1/reservations` | Có thể tạo bản ghi/trừ tồn lần nữa | Chỉ retry sau timeout khi provider có idempotency/business uniqueness/reconciliation đúng contract. |
| `POST /v1/payments/capture` | Có thể thu tiền nhiều lần | Cần idempotency key của provider, business reference và đối soát outcome. |
| `PATCH /v1/inventory` tăng số lượng | Có thể cộng hai lần nếu lặp | Không retry mù nếu thiếu cơ chế bảo vệ side effect. |
| `POST /v1/emails/send` | Có thể gửi email lặp | Cần dedup message/operation ID hoặc công bố khả năng lặp. |

**HTTP method idempotent không có nghĩa mọi implementation thực tế hoàn toàn không có side effect trùng**: chẳng hạn service có thể phát event hoặc gửi thông báo mỗi lần nhận `PUT`, là lỗi/đặc điểm cần được xử lý theo contract nghiệp vụ. Đồng thời, `POST` có thể trở nên an toàn để retry khi provider **chủ động** bảo đảm cùng logical attempt không nhân đôi side effect.

### 4.1. Retry cùng `Idempotency-Key`

Với endpoint tạo reservation hỗ trợ key:

```text
Lần thử 1: key=K, payload=B, client= sales-web, tenant=A
Lần thử 2: key=K, payload=B, client= sales-web, tenant=A
Lần thử 3: key=K, payload=B, client= sales-web, tenant=A
```

Ba request phải được provider nhìn như **một logical operation** theo namespace và retention đã công bố, không phải ba đơn mới. Đừng sinh key mới cho mỗi lần retry.

Nếu client đổi `quantity` từ 3 sang 5, đó là **nội dung khác**: theo hợp đồng key có fingerprint, server phải từ chối reuse hoặc yêu cầu key mới cho thao tác mới. Không dùng idempotency key để thay **`If-Match`/ETag** trong bài toán concurrent update.

### 4.2. Kết quả chưa rõ cần đối soát

Khi `POST` tới một payment provider bị timeout sau khi request đã gửi, client không thể biết khoản tiền đã được thu chưa. Phương án an toàn có thể gồm:

- Dùng provider idempotency key xuyên suốt retry trong retention được công bố.
- Truy vấn trạng thái bằng transaction ID/business reference trước khi quyết định phát lệnh mới.
- Có workflow `PENDING/UNKNOWN_OUTCOME` với reconciliation, không vội báo “thất bại chắc chắn”.
- Ghi event/audit theo side effect đã được xác nhận, không theo số lần HTTP request.

**Exponential backoff không thể tự chữa lỗi duplicate charge.** Tốc độ retry chậm hơn chỉ làm sự cố khó tái hiện hơn, không loại bỏ nguyên nhân.

## 5. Exponential backoff: chờ tăng dần theo cấp số nhân

Thay vì gửi lại ngay lập tức sau mỗi lỗi, đặt khoảng chờ tăng dần:

\[
d_k = \min(d_{\max},\ d_0 \times 2^{k-1})
\]

Trong đó:

- \(k\) là **số thứ tự lần retry**, bắt đầu từ 1. **Lần gửi đầu tiên không được tính là một retry**.
- \(d_0\) là độ trễ cơ sở, ví dụ 250 mili giây.
- \(d_{\max}\) là trần backoff, ví dụ 4.000 mili giây.
- \(d_k\) là **độ trễ danh nghĩa trước lần retry thứ \(k\)**, chưa áp jitter hoặc `Retry-After`.

### 5.1. Ví dụ với `d0 = 250 ms` và `dmax = 4.000 ms`

| Lần gửi | Loại | Khoảng chờ trước lần gửi |
| --- | --- | --- |
| 1 | Initial attempt | 0 ms |
| 2 | Retry 1 | `min(4000, 250 × 2⁰) = 250 ms` |
| 3 | Retry 2 | `min(4000, 250 × 2¹) = 500 ms` |
| 4 | Retry 3 | `min(4000, 250 × 2²) = 1.000 ms` |
| 5 | Retry 4 | `min(4000, 250 × 2³) = 2.000 ms` |
| 6 | Retry 5 | `min(4000, 250 × 2⁴) = 4.000 ms` |
| 7 | Retry 6 | `min(4000, 250 × 2⁵) = 4.000 ms` |

Tại lần retry thứ 5, độ trễ chạm trần nên **không tiếp tục tăng vô hạn**. Tuy nhiên, chỉ có trần delay **không đủ giới hạn tổng thời gian**, vì client vẫn có thể thử lại mãi với delay 4 giây. Phải có `maxAttempts` và deadline.

### 5.2. Không nhầm attempt count với retry count

Nếu hợp đồng ứng dụng nói:

```text
maxAttempts = 4
```

thì có **1 initial attempt + tối đa 3 retries**, không phải 4 retries sau initial request. Cần thống nhất cách đặt tên ở code, config, telemetry và tài liệu để tránh nhân đôi số lần gửi.

### 5.3. Vì sao exponential backoff tốt hơn retry tức thì?

Backoff cho server và các dependency thời gian:

- Hoàn tất xử lý đang tồn đọng.
- Khôi phục sau load shedding, deploy, failover hoặc network hiccup.
- Giảm số request dư thừa khi lỗi kéo dài.
- Tránh client chiếm socket/worker vì loop lỗi liên tục.

Nhưng **nếu mọi client có cùng công thức và cùng thời điểm lỗi**, họ vẫn có thể đồng bộ các lần retry ở 250 ms, 500 ms, 1 s... Đây là lý do cần jitter.

## 6. Jitter: tránh nhiều client cùng “thức dậy” một lúc

Giả sử 10.000 client cùng nhận `503` lúc 10:00:00 và dùng backoff cố định 1 giây. Một giây sau, **cả 10.000 request có thể đổ tới cùng lúc**. Dịch vụ chưa kịp phục hồi lại bị đẩy vào quá tải.

**Jitter** tạo độ lệch ngẫu nhiên giữa các client. Nó không phải “đợi lâu hơn cho chắc”, mà là **phân tán thời điểm thử lại** để giảm đỉnh tải đồng bộ.

### 6.1. Full jitter

Với độ trễ danh nghĩa \(d_k\):

\[
\mathrm{wait}_k \sim \mathrm{Uniform}(0,\ d_k)
\]

Ví dụ retry 3 có \(d_3 = 1.000\) ms: chọn ngẫu nhiên một giá trị trong **0–1.000 ms**. Với một tập client lớn và nguồn ngẫu nhiên độc lập, thời điểm retry được phân tán hơn so với tất cả đợi đúng 1.000 ms.

**Ưu điểm:** dễ hiểu, giảm đồng bộ tốt; thường là lựa chọn mặc định có cơ sở.

**Lưu ý:** full jitter có thể trả giá trị gần 0. Nếu chính sách vận hành yêu cầu độ trễ tối thiểu, hoặc server gửi `Retry-After`, phải tôn trọng ràng buộc đó.

### 6.2. Equal jitter

Một biến thể giữ ít nhất nửa backoff:

\[
\mathrm{wait}_k = \frac{d_k}{2} + \mathrm{Uniform}\left(0,\frac{d_k}{2}\right)
\]

Với \(d_k = 1.000\) ms, delay nằm trong **500–1.000 ms**. Cách này tránh các retry quá sát nhau nhưng độ phân tán thấp hơn full jitter và có thể chờ lâu hơn ở những tình huống cụ thể.

### 6.3. Decorrelated jitter

Một biến thể có tính đến delay trước:

```text
previous = baseDelay
next = min(capDelay, randomUniform(baseDelay, previous * 3))
previous = next
```

Nó tạo các khoảng chờ biến thiên theo lần trước, có thể phù hợp một số workload. Tuy nhiên, đây **không phải một chuỗi exponential cố định nhân đôi mỗi lần**; cần test phân phối, trần, giá trị tối thiểu và tình huống nhiều client cùng lỗi.

### 6.4. So sánh ba chiến lược

| Chiến lược | Công thức minh họa | Đặc tính | Điều cần chú ý |
| --- | --- | --- | --- |
| **No jitter** | `wait = d_k` | Dễ dự đoán, nhưng các client dễ đồng bộ | Không nên là lựa chọn mặc định cho lượng client lớn. |
| **Full jitter** | `U(0, d_k)` | Phân tán tốt, có thể có wait rất ngắn | Kết hợp floor/`Retry-After` và quota khi cần. |
| **Equal jitter** | `d_k/2 + U(0, d_k/2)` | Có floor, bớt retry quá sớm | Độ phân tán ít hơn full jitter. |
| **Decorrelated jitter** | `min(cap, U(base, 3 × previous))` | Không phụ thuộc duy nhất vào retry index | Cần quản lý trạng thái, test và giải thích rõ. |

**Đừng trộn tên công thức.** “Exponential backoff with jitter” là một họ chính sách; client SDK và server cần ghi **biến thể, base, cap, max attempts và cách xử lý `Retry-After`**. Việc thay full jitter thành equal jitter có thể làm thay đổi lưu lượng khi sự cố xảy ra.

### 6.5. Ví dụ các khoảng full jitter

Giả sử base 250 ms và cap 4.000 ms:

| Retry | Backoff danh nghĩa | Full jitter có thể chọn |
| --- | ---: | ---: |
| 1 | 250 ms | Từ 0 đến 250 ms |
| 2 | 500 ms | Từ 0 đến 500 ms |
| 3 | 1.000 ms | Từ 0 đến 1.000 ms |
| 4 | 2.000 ms | Từ 0 đến 2.000 ms |
| 5 | 4.000 ms | Từ 0 đến 4.000 ms |

**Bảng không phải dự đoán chính xác thời gian lần tới.** Các khoảng thể hiện miền lấy mẫu; kết quả sẽ thay đổi theo nguồn random.

## 7. `Retry-After`: khi server yêu cầu đợi, client phải phối hợp

`Retry-After` là HTTP header cho biết **thời gian phải chờ trước khi thực hiện request tiếp theo** trong những phản hồi phù hợp. Nó có thể là:

- **`delay-seconds`:** số giây không âm, ví dụ `Retry-After: 3`.
- **`HTTP-date`:** một ngày/giờ tuyệt đối theo định dạng HTTP, ví dụ `Retry-After: Fri, 27 Nov 2026 10:00:05 GMT`.

Provider có thể dùng `Retry-After` trên `503`, `429` và một số trường hợp khác theo semantics HTTP. Không mặc định mọi response `5xx` luôn có header ấy.

### 7.1. Tổ hợp với jitter thế nào?

Giả sử full jitter chọn 300 ms nhưng server yêu cầu chờ 2 giây. Client **không được** gửi lại sau 300 ms. Một chính sách bảo thủ:

```text
computedBackoff = fullJitter(backoffForRetryIndex)
serverNotBefore = parseValidRetryAfter(response)  // nếu có
wait = max(computedBackoff, serverRequiredDelay)
```

Để giảm việc nhiều client cùng thử lại đúng thời điểm hết `Retry-After`, có thể **cộng thêm jitter nhỏ sau mốc tối thiểu** hoặc phân phối thời điểm trong một cửa sổ **sau** mốc ấy; không lấy jitter âm làm gửi sớm hơn yêu cầu. Chiến lược phải được tài liệu hóa và tuân deadline.

**Trần backoff riêng của client không tự cho phép vi phạm `Retry-After` lớn hơn trần.** Nếu server yêu cầu chờ 20 giây còn max delay client là 4 giây, client phải chọn **chờ tới mốc hợp lệ nếu deadline cho phép**, hoặc **dừng retry**; không retry sau 4 giây.

### 7.2. Xử lý `Retry-After` dạng HTTP-date

Với ngày tuyệt đối, client tính thời gian chờ bằng đồng hồ phù hợp; có thể tham khảo `Date` response khi có và đã được xử lý tin cậy, cân nhắc clock skew. Nếu header không hợp lệ, không nên biến nó thành một thời gian chờ âm hoặc vô hạn theo lỗi parser.

Đề xuất hành vi:

1. Parse chỉ **định dạng hợp lệ** theo HTTP-date/delay-seconds.
2. Loại giá trị âm, chuỗi không đúng grammar hoặc thời gian quá vô lý theo policy.
3. Với thời điểm quá khứ, yêu cầu tối thiểu từ header có thể đã trôi qua; vẫn áp backoff và budget của client.
4. Nếu không thể tin cậy/parse `Retry-After`, áp **local backoff policy** và log giảm nhạy cảm.
5. Nếu header yêu cầu chờ quá **deadline còn lại**, dừng với lỗi cuối cùng/thông tin deadline, không “lách” header.

### 7.3. `Retry-After` không phải bằng chứng retry là an toàn

Server có thể trả `Retry-After` nhưng nếu `POST` có side effect mà outcome chưa rõ, client vẫn cần idempotency/reconciliation. Header chỉ gợi ý **thời gian**, không chứng minh thao tác đã rollback.

### 7.4. Server nên phát tín hiệu nhất quán

Provider có thể trả:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/rate-limit-exceeded",
  "title": "Tạm vượt giới hạn yêu cầu",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED"
}
```

Thời gian chờ và quota cần phản ánh **phạm vi giới hạn** (tenant, client, token hoặc route theo contract) và không làm lộ thông tin nhạy cảm về caller khác. Không phải mọi API đều buộc gửi header rate-limit bổ sung; nếu có `RateLimit`-related fields, cần công bố đúng phiên bản/semantics mà hai bên hỗ trợ.

## 8. Bốn giới hạn cần thiết: attempts, timeout, deadline và retry budget

Một chính sách retry không được tồn tại vô hạn. Nên cấu hình đồng thời:

| Giới hạn | Trả lời câu hỏi | Ví dụ minh họa |
| --- | --- | --- |
| `maxAttempts` | Tối đa gửi tổng cộng mấy lần? | 4 = một lần đầu và tối đa ba retries. |
| `perAttemptTimeout` | Mỗi HTTP attempt được dùng bao lâu? | 1.500 ms, có thể giảm theo thời gian còn lại. |
| `operationDeadline` | Cả thao tác kể cả wait và attempts có tối đa bao lâu? | 6.500 ms kể từ lúc bắt đầu. |
| `retryBudget` | Trong toàn hệ thống được phép dùng thêm bao nhiêu request retry? | Ví dụ quota retry riêng theo service/client/tenant, được hiệu chỉnh theo tải. |

Một cấu hình minh họa:

```yaml
retryPolicy:
  maxAttempts: 4
  baseDelayMs: 250
  maxBackoffMs: 4000
  jitter: full
  perAttemptTimeoutMs: 1500
  operationDeadlineMs: 6500
  honorRetryAfter: true
  retriableStatuses: [408, 429, 502, 503, 504]
  requireIdempotencyForNonIdempotentOperations: true
```

Đây là **policy của client**, không phải file cấu hình chuẩn của một thư viện. Nó vẫn cần logic phân loại lỗi mạng, trạng thái nghiệp vụ, phương thức an toàn và retry budget.

### 8.1. Deadline toàn thao tác luôn bao gồm cả thời gian chờ

Với `maxAttempts=4`, không nên tính deadline riêng lại từ 0 ở mỗi lần thử. Deadline bắt đầu **trước initial attempt**, bao gồm:

```text
initial HTTP request
+ wait before retry 1
+ retry 1 HTTP request
+ wait before retry 2
+ retry 2 HTTP request
+ wait before retry 3
+ retry 3 HTTP request
<= operation deadline
```

Nếu chỉ còn 300 ms trước deadline, đừng khởi chạy HTTP attempt với timeout 1.500 ms rồi để nó chạy quá hạn. Timeout của attempt phải bị **giới hạn bởi thời gian còn lại**. Khi người dùng hủy thao tác, các wait và request đang chạy cũng phải được hủy theo chính sách cancellation.

### 8.2. Ví dụ deadline làm dừng trước maxAttempts

Giả sử client còn 900 ms trước deadline, nhưng local backoff là 400 ms và `Retry-After` hợp lệ yêu cầu chờ 2 giây. **Không có lịch retry nào vừa tôn trọng server vừa hoàn tất trước deadline**. Client dừng với kết quả phù hợp, dù số lần thử mới chỉ là 2/4.

Đây là behavior đúng; **`maxAttempts` là trần, không phải mục tiêu phải cố dùng đủ**.

### 8.3. Retry budget để tránh quá tải hàng loạt

Giả sử mỗi request gốc có thể tạo tối đa ba retries. Khi một dependency bị lỗi, lưu lượng vào nó có thể tăng tới gần bốn lần nếu mọi client cố gửi đủ attempts. **Per-request cap không đủ ngăn retry storm ở cấp hệ thống**.

Có thể thêm:

- **Token bucket riêng cho retry** theo ứng dụng/tenant/route, chỉ cho retry khi có token.
- Ngưỡng **retry-to-original-request ratio** để tổng retry không vượt ngân sách vận hành đã định.
- Circuit breaker/adaptive concurrency để giảm lưu lượng khi upstream lỗi liên tục.
- Load shedding, queue limit và chính sách ưu tiên tác vụ có deadline còn đủ.
- Quota trên client SDK hoặc gateway; không để mỗi tầng independently retry cùng một lỗi.

Ngưỡng retry budget là **policy vận hành**, không có một tỷ lệ chính xác an toàn cho mọi hệ thống. Cần đo theo mô hình tải và độ quan trọng của nghiệp vụ.

## 9. Retry storm và thác retry ở nhiều tầng

Một request có thể đi qua:

```text
Browser/Mobile -> BFF -> API Gateway -> Orders Service
                          -> Inventory Service -> Database
```

Nếu browser, BFF và Orders Service đều retry **ba attempts ở mỗi tầng** cho một lỗi dưới cùng, một logical operation có thể gây tới **3 × 3 × 3 = 27** lời gọi tầng sâu trong tình huống xấu, chưa kể retry ở load balancer và SDK của Inventory Service.

### 9.1. Sơ đồ thác retry

```mermaid
flowchart TD
    C["1 logical operation"]
    A["Browser retries 3 attempts"]
    B["BFF retries 3 attempts / attempt"]
    D["Orders Service retries 3 / attempt"]
    S["Tối đa 27 calls tới dependency<br/>nếu không phối hợp"]
    C --> A --> B --> D --> S
```

Con số 27 là ví dụ **trần khuếch đại của ba lớp, mỗi lớp ba attempts**. Không phải số lần mặc định của một HTTP framework. Điểm chính: nhiều layer tự retry độc lập có thể **nhân** tải, không chỉ cộng.

### 9.2. Chọn một điểm sở hữu retry

Một nguyên tắc thực dụng:

> **Định nghĩa ai chịu trách nhiệm retry cho logical operation**, và để các lớp còn lại truyền timeout/deadline/lỗi chính xác thay vì tự động thử lại độc lập.

Có thể áp:

- **BFF/SDK** retry có giới hạn cho cuộc gọi read-only tới API, gateway không tự retry cùng cuộc gọi.
- **Orders Service** là chủ sở hữu retry khi gọi Inventory Service vì hiểu deadline/idempotency, còn browser chỉ poll operation status.
- **Queue worker** xử lý retry bất đồng bộ với một retry budget riêng; request HTTP ingress không tiếp tục giữ kết nối vô hạn.

Thực tế có thể tồn tại retry ở transport và ở workflow, nhưng phải **phân tách ranh giới**, chia sẻ deadline/budget và tránh cùng xử lý một lỗi theo nhiều lớp mà không kiểm soát.

### 9.3. Jitter phân tán thời điểm, không làm giảm tổng số retry tối đa

Một hệ thống có full jitter có thể giảm burst nhưng vẫn tạo quá nhiều request nếu mọi client có `maxAttempts` cao. Vì vậy cần kết hợp **jitter + attempts cap + deadline + retry budget + overload control**. Chỉ thêm random sleep không giải quyết overload.

### 9.4. Circuit breaker và retry khác vai trò

- **Retry** thử lại một thao tác có khả năng thành công sau lỗi tạm thời.
- **Circuit breaker** tạm ngừng gửi tới dependency đang thất bại liên tục, rồi cho phép lượng request thăm dò nhỏ khi có dấu hiệu phục hồi.
- **Timeout/deadline** giới hạn thời gian một request được phép chờ.
- **Bulkhead/concurrency limit** giới hạn tài nguyên để lỗi không lan rộng.

Chúng bổ trợ, không thay thế nhau. Một circuit breaker sai có thể chặn cả dependency đã phục hồi; cần tín hiệu, thời gian mở/half-open và điều kiện đóng rõ ràng.

## 10. Pseudocode thuật toán retry có giới hạn

Thuật toán minh họa cho một client **chỉ được retry các thao tác đã được xác nhận an toàn theo hợp đồng**:

```text
function executeWithRetry(operation, policy, cancellation):
    startedAt = monotonicNow()
    deadline = startedAt + policy.operationDeadline
    lastFailure = none

    for attemptNumber from 1 through policy.maxAttempts:
        cancellation.throwIfCancelled()
        remaining = deadline - monotonicNow()
        if remaining <= 0:
            return DEADLINE_EXCEEDED(lastFailure)

        attemptTimeout = min(policy.perAttemptTimeout, remaining)
        result = sendOneAttempt(operation, attemptTimeout, cancellation)

        if result.isSuccess:
            return result

        lastFailure = result
        if not retryableFailure(result, operation.contract):
            return result
        if not safeToRetry(operation, result):
            return UNKNOWN_OUTCOME_OR_FAILURE(result)
        if attemptNumber == policy.maxAttempts:
            return RETRY_EXHAUSTED(result)
        if not retryBudget.allow(operation.caller, operation.route):
            return RETRY_BUDGET_EXHAUSTED(result)

        retryIndex = attemptNumber  // sau attempt 1 là retry thứ 1
        rawBackoff = min(cap, base * 2^(retryIndex - 1))
        wait = randomUniform(0, rawBackoff)  // full jitter
        wait = max(wait, validRetryAfterMinimum(result) or 0)

        remaining = deadline - monotonicNow()
        if wait >= remaining:
            return DEADLINE_EXCEEDED(lastFailure)
        cancellation.waitOrCancel(wait)

    return lastFailure
```

**Giải thích thiết kế:**

- `monotonicNow()` dùng để đo duration tránh bị nhảy khi đồng hồ hệ thống điều chỉnh.
- `Retry-After` dạng HTTP-date vẫn cần chuyển từ wall-clock sang duration phù hợp tại thời điểm nhận.
- `retryableFailure` xem **HTTP status, exception cụ thể và code ứng dụng**, không bắt mọi lỗi.
- `safeToRetry` xác minh **idempotent semantics hoặc idempotency protection của endpoint**; với outcome chưa rõ, phải đối soát hoặc dùng key.
- `retryBudget.allow` phải có giới hạn thực tế ở đúng scope; không chỉ là hàm luôn trả true.
- `cancellation` cần hủy **cả HTTP attempt lẫn thời gian chờ**.
- Giá trị return cuối là **kết quả xác định cuối hoặc trạng thái chưa rõ**, không được tự đổi thành “thao tác chắc chắn thất bại” khi side effect có thể đã commit.

Pseudocode này mô tả policy, không phải source code của một SDK cụ thể. Phần triển khai phải xử lý chính xác resource cleanup, lỗi connection pool, clock, signal cancellation, TLS và telemetry.

## 11. Ví dụ TypeScript: tính backoff, jitter và deadline

Đoạn TypeScript sau minh họa **hàm lập lịch**, cố ý tách khỏi HTTP client để người đọc không nhầm nó thành một thư viện retry production.

```typescript
type RetrySettings = {
  maxAttempts: number;     // gồm initial attempt
  baseDelayMs: number;
  maxBackoffMs: number;
  totalDeadlineMs: number;
};

function fullJitterDelayMs(retryIndex: number, p: RetrySettings): number {
  // retryIndex = 1 cho lần retry thứ nhất; không truyền 0
  if (!Number.isInteger(retryIndex) || retryIndex < 1) {
    throw new Error("Invalid retry index");
  }
  const exponential = p.baseDelayMs * 2 ** (retryIndex - 1);
  const ceiling = Math.min(p.maxBackoffMs, exponential);
  return Math.random() * ceiling;
}

function equalJitterDelayMs(retryIndex: number, p: RetrySettings): number {
  const ceiling = Math.min(
    p.maxBackoffMs,
    p.baseDelayMs * 2 ** (retryIndex - 1)
  );
  return ceiling / 2 + Math.random() * (ceiling / 2);
}

function allowedToScheduleRetry(
  attemptNumber: number,
  elapsedMs: number,
  waitMs: number,
  p: RetrySettings
): boolean {
  const remainingMs = p.totalDeadlineMs - elapsedMs;
  return (
    attemptNumber < p.maxAttempts &&
    Number.isFinite(waitMs) &&
    waitMs >= 0 &&
    remainingMs > waitMs
  );
}
```

`Math.random()` chỉ dùng để **phân tán thời điểm retry**, không dùng để sinh secret, token hoặc `Idempotency-Key`. Sinh idempotency key cần nguồn ngẫu nhiên mật mã phù hợp nền tảng, ví dụ `crypto.randomUUID()` trong môi trường hỗ trợ và theo chính sách ứng dụng.

### 11.1. Tại sao chỉ kiểm `remaining > wait` vẫn chưa đủ?

Vì sau wait, HTTP attempt còn cần thời gian chạy. Trong implementation phải tính:

```text
remainingAfterWait = deadline - monotonicNow()
attemptTimeout = min(perAttemptTimeout, remainingAfterWait)
```

Nếu thời gian còn lại quá ít để attempt có ý nghĩa, policy có thể dừng sớm. Không có threshold tối thiểu chung; nó phụ thuộc SLO, network latency và rủi ro side effect.

### 11.2. Parse `Retry-After` an toàn

Ví dụ helper **đọc thời gian tương đối**, chưa xử lý HTTP-date:

```typescript
function retryAfterSecondsToMs(value: string | null): number | null {
  if (value === null || !/^[0-9]+$/.test(value.trim())) return null;
  const seconds = Number(value.trim());
  if (!Number.isSafeInteger(seconds)) return null;
  return seconds * 1000;
}
```

Khi triển khai đầy đủ, cần thêm parser HTTP-date chuẩn, giới hạn số nguyên/kích thước header và xử lý clock skew. `null` nghĩa là **không có hint hợp lệ từ helper này**, không có nghĩa “server cho phép retry tức thì”. Client vẫn phải áp local backoff.

### 11.3. Một vòng retry ở TypeScript nên giữ request bất biến

```typescript
// Ý tưởng ở tầng ứng dụng, không phải implementation fetch hoàn chỉnh.
const operation = {
  method: "POST",
  route: "/v1/reservations",
  idempotencyKey: "1c77f118-efdd-466d-9dcf-d90da24ab95b",
  payload: {
    externalOrderId: "order-1042",
    warehouseId: "WH-HCM",
    items: [{ sku: "SKU-101", quantity: 3 }]
  }
};

// Mỗi attempt dùng cùng logical operation, key và payload.
// Chỉ thay metadata của mỗi HTTP transmission, như trace/request ID.
// Không gọi một POST khác với key mới khi đang xử lý timeout.
```

Ở client thực, cần xác định body stream có thể **replay** không. Một request body dạng stream đã được đọc một lần có thể không gửi lại được nguyên vẹn; phải tái tạo nguồn dữ liệu/đệm có giới hạn phù hợp, không tự gửi body rỗng hoặc thay nội dung khi retry.

## 12. Một ví dụ timeline với attempts và tổng deadline

Giả sử `maxAttempts=4`, `baseDelay=250ms`, full jitter, `deadline=6.500ms`, mỗi HTTP attempt tối đa 1.500 ms. Các giá trị ngẫu nhiên **chỉ để minh họa**:

| Thời điểm | Sự kiện | Thời gian sử dụng |
| --- | --- | --- |
| `t=0ms` | Attempt 1 bắt đầu | — |
| `t=700ms` | Nhận `503` không có `Retry-After` | 700 ms |
| `t=700–820ms` | Jitter 1 chọn 120 ms (trong 0–250 ms) | 120 ms |
| `t=820ms` | Attempt 2 bắt đầu | — |
| `t=1.620ms` | Nhận `502` | 800 ms |
| `t=1.620–1.920ms` | Jitter 2 chọn 300 ms (trong 0–500 ms) | 300 ms |
| `t=1.920ms` | Attempt 3 bắt đầu | — |
| `t=2.420ms` | Nhận `503` | 500 ms |
| `t=2.420–3.020ms` | Jitter 3 chọn 600 ms (trong 0–1.000 ms) | 600 ms |
| `t=3.020ms` | Attempt 4 bắt đầu | — |
| `t=3.470ms` | Nhận `201 Created` | 450 ms; **dừng** |

Tổng thời gian minh họa: **3.470 ms**, nằm trong deadline 6.500 ms. Đây không phải lời hứa xác suất hoặc kết quả bắt buộc: lần thực tế có thể có error khác, `Retry-After` dài, hết retry budget hoặc timeout sớm.

### 12.1. Timeline khi server yêu cầu chờ quá deadline

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as API kho
    C->>S: Attempt 1, deadline còn 5s
    S-->>C: 503 + Retry-After: 10
    Note over C: 10s > 5s còn lại
    Note over C: Không phá Retry-After để retry
    C->>C: Dừng với nguyên nhân/deadline phù hợp
```

**Dừng trước khi hết số attempts là bình thường** khi server hint, deadline hoặc retry budget không cho phép thêm một attempt an toàn.

## 13. Chính sách khác nhau cho API đồng bộ và job bất đồng bộ

### 13.1. Đồng bộ: latency budget thường ngắn

Một request từ trình duyệt hiển thị tổng tồn kho có thể cần trả kết quả trong vài giây. Một hoặc hai retries ngắn cho lỗi transient có thể phù hợp, nhưng nếu đã hết deadline, client nên hiển thị trạng thái “chưa cập nhật” hoặc fallback đã được sản phẩm phê duyệt, **không treo UI vô hạn**.

Ngược lại, endpoint tạo reservation có side effect cần **idempotency key và kết quả rõ ràng**. Nếu việc thử lại đồng bộ không đủ thời gian, có thể trả trạng thái chưa xác định/operation ID theo hợp đồng và cho client theo dõi riêng, thay vì tái tạo request vô giới hạn.

### 13.2. Bất đồng bộ: retry có thể kéo dài hơn nhưng vẫn bị giới hạn

Một job nhập file qua đêm có thể dùng lịch retry dài hơn, ví dụ:

```yaml
jobRetryPolicy:
  maxAttempts: 7
  baseDelayMs: 1000
  maxBackoffMs: 60000
  jitter: full
  maximumJobAgeMinutes: 30
  deadLetterAfterExhausted: true
```

Vẫn cần:

- Operation/job ID ổn định, dedup và idempotency ở worker.
- Retry budget theo worker/tenant/dependency.
- Giới hạn **tuổi job**, không chỉ trần delay.
- Dead-letter hoặc trạng thái failure rõ sau khi hết attempts.
- Kiểm tra entitlement/authorization và dữ liệu nhạy cảm ở thời điểm thực thi theo policy.
- Phân biệt lỗi **permanent** để không chờ 30 phút vô ích.

**Job retry không phải HTTP retry:** một HTTP request `202 Accepted` chỉ nói server **đã nhận công việc**, còn worker có lifecycle và outcome riêng. Không gửi lại `POST` tạo job với key mới mỗi khi poll `GET /operations/{id}` thấy `pending`.

### 13.3. Retry của webhook hoặc event

Webhook thường được gửi lại khi receiver timeout hoặc trả lỗi. Sender cần policy có attempts, backoff, jitter, hạn lưu và dead-letter. Receiver phải **deduplicate theo event ID/producer scope** để không nhân đôi side effect khi cùng event được giao nhiều lần.

Nếu sender thấy `202` từ webhook receiver, phải xác định response ấy có nghĩa **đã persist message** hay chỉ enqueue không bền. Đừng hứa delivery “exactly once” chỉ từ việc có jitter.

## 14. Bảo mật: retry không được biến thành cách vượt policy

### 14.1. `401`, `403` và việc cấp token mới

Khi access token hết hạn, một client có thể thực hiện **luồng refresh hoặc đăng nhập lại** theo cơ chế đã hỗ trợ, rồi tiếp tục request an toàn. Nhưng:

- Không retry liên tục bằng **cùng token đã bị từ chối**.
- Giới hạn số lần token refresh, tránh “refresh storm” khi nhiều worker cùng hết hạn.
- Không gửi credential vào URL, log hoặc message lỗi.
- Không coi `403` là lỗi mạng để tự đổi identity/scope và thử đến khi được phép.
- Token mới không có nghĩa một `POST` trước đó chắc chắn chưa commit.

### 14.2. Phạm vi retry theo tenant/client

Một tenant tạo nhiều request lỗi không được chiếm hết ngân sách retry của mọi tenant khác. Có thể chia retry budget theo **authenticated tenant, client, route và dependency**, có công bằng tài nguyên và giới hạn đồng thời.

Không lấy `tenantId` do request body tự khai làm khóa quota đáng tin nếu server có principal đã xác thực. Không bỏ qua kiểm tra authorization ở retry thứ hai vì “lần đầu đã được cấp quyền”; quyền có thể đã bị thu hồi.

### 14.3. Retry không vô hiệu hóa giới hạn rate

Nhận `429` vì quota mà client lại tạo nhiều parallel retries hoặc chuyển IP/token khác để tránh limit là hành vi phá chính sách. Retry nên **giảm tải**, không chuyển thành cơ chế vượt rate limit.

### 14.4. Không dùng time-based retry làm bộ dò tài nguyên

Retry tự động khi gặp `403`/`404` có thể tăng số lần truy cập đến tài nguyên ngoài quyền và tạo dấu hiệu enumeration. Chỉ poll `404` theo **một workflow consistency đã công bố**, không phải quy tắc chung cho mọi endpoint.

## 15. Quan sát và đo hiệu quả retry policy

### 15.1. Metric nên tách request gốc và retry

| Metric gợi ý | Ý nghĩa | Cảnh báo khi |
| --- | --- | --- |
| `api_attempts_total` | Tổng số HTTP attempts (gốc + retries) | Tăng nhanh hơn logical operations |
| `api_logical_operations_total` | Số thao tác logic người dùng yêu cầu | So với attempts để thấy khuếch đại |
| `api_retries_total` | Số lần thử lại theo route, status/reason | Retry storm hoặc retry sai loại lỗi |
| `api_retry_success_total` | Bao nhiêu operation thành công **sau retry** | Đo hiệu ích thật của retry |
| `api_retry_exhausted_total` | Hết attempts hoặc retry budget | Policy/availability không đáp ứng |
| `api_deadline_exceeded_total` | Hết tổng deadline | Latency budget không phù hợp |
| `api_retry_delay_ms` | Phân phối thời gian chờ thực tế | Jitter không hoạt động hoặc wait quá dài |
| `api_attempt_latency_ms` | Độ trễ mỗi attempt | Upstream chậm/timeout |
| `api_operation_latency_ms` | Độ trễ end-to-end gồm waits | Trải nghiệm người dùng giảm |
| `api_retry_after_seen_total` | Mức độ provider gửi `Retry-After` | Kiểm tra compliance hoặc lạm dụng |
| `api_unknown_outcome_total` | Request side effect chưa rõ kết quả | Cần reconciliation/idempotency |

Tên metric là ví dụ. Đừng gắn `requestId`, raw `Idempotency-Key`, token, email hoặc URL chứa query cá nhân vào metric label vì **cardinality** và rủi ro rò dữ liệu.

### 15.2. Trace và log

Một logical operation có thể có nhiều attempts. Nên dùng **operation ID** liên kết các attempts và **request/trace ID riêng** cho mỗi lần truyền để điều tra:

```json
{
  "operationId": "checkout-order-1042",
  "attemptNumber": 3,
  "isRetry": true,
  "route": "POST /v1/reservations",
  "httpStatus": 503,
  "reasonCode": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "scheduledWaitMs": 450,
  "deadlineRemainingMs": 2300
}
```

Ví dụ không chứa token, payload đơn hàng đầy đủ hay key nhạy cảm. Có thể ghi **hash/redacted key** khi cần đối soát và phù hợp chính sách. Trace sampling có thể bỏ qua attempts; vì vậy metric tổng hợp và audit nghiệp vụ vẫn cần được thiết kế riêng.

### 15.3. SLO: thành công sau retry không miễn phí

Retry có thể nâng **success rate** nhưng làm tăng:

- Độ trễ end-to-end, nhất là p95/p99.
- Lưu lượng tới dependency lúc nó đang thiếu tài nguyên.
- Số kết nối, CPU, quota và chi phí.
- Xác suất va deadline của các thao tác khác.

Đừng tối ưu duy nhất “tỷ lệ thành công sau retry”. Nên xem cùng **latency, error budget, retry amplification, 429/503, số unknown outcome, duplicate side effects và nhu cầu người dùng**.

## 16. Hợp đồng API cần nói gì về retry?

Một provider muốn consumer retry đúng nên công bố:

| Thành phần contract | Nội dung cần rõ |
| --- | --- |
| **Endpoint/method** | Có side effect không, hỗ trợ retry theo cơ chế nào? |
| **Idempotency** | Có yêu cầu `Idempotency-Key`, namespace, fingerprint, TTL và hành vi replay không? |
| **Retryable failures** | HTTP status và application code nào có thể thử lại? Có trường hợp ngoại lệ? |
| **`Retry-After`** | Khi nào có, cách hiểu thời gian chờ và phạm vi quota? |
| **Rate limits** | Theo client/tenant/route hay phương diện khác, cách xử lý `429`? |
| **Deadline** | Timeout đề xuất/giới hạn operation, xử lý request đã nhận sau khi client ngắt? |
| **In-progress** | Nếu key đang xử lý, trả `409`, `202` hay status URL? |
| **Unknown outcome** | Cách tra operation/resource bằng business reference hoặc đối soát? |
| **Quá hạn retry** | Cách trả lỗi, giữ giao dịch ở `pending` hay coi failed? |
| **Observability** | Request ID, operation ID, mã lỗi, ngữ nghĩa các trường trace? |
| **Compatibility** | Nếu thay TTL, error code, Retry-After policy, SDK cần cập nhật gì? |

### 16.1. Ví dụ OpenAPI 3.1 rút gọn

```yaml
paths:
  /v1/reservations:
    post:
      summary: Tạo reservation có idempotency
      description: >
        Client được retry có giới hạn với cùng Idempotency-Key
        và cùng request khi gặp lỗi transient được công bố.
        Tôn trọng Retry-After và tổng deadline; không sinh key mới
        khi kết quả của attempt trước chưa rõ.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: >
            Định danh opaque cho một logical operation.
            Retention, namespace và fingerprint theo chính sách API.
          schema:
            type: string
            minLength: 1
            maxLength: 128
      responses:
        "201":
          description: Tạo thành công hoặc replay kết quả đã commit
        "400":
          description: Request hoặc key không hợp lệ
        "409":
          description: Cùng logical operation đang xử lý
        "422":
          description: Key được dùng lại với request không tương đương
        "429":
          description: Quá hạn mức, có thể có Retry-After
          headers:
            Retry-After:
              description: Delay-seconds hoặc HTTP-date theo HTTP
              schema:
                type: string
        "503":
          description: Tạm không sẵn sàng, có thể có Retry-After
          headers:
            Retry-After:
              description: Delay-seconds hoặc HTTP-date theo HTTP
              schema:
                type: string
```

Ví dụ chỉ minh họa **phần retry của contract**: chưa khai báo request/response JSON schema, security schemes, Problem Details đầy đủ, operation status và tài liệu SLA. `Retry-After` có thể là HTTP-date nên không mô tả như kiểu số nguyên đơn giản nếu API hỗ trợ cả hai dạng.

### 16.2. Hợp đồng lỗi bằng Problem Details

Ví dụ khi hết retry budget ở tầng client SDK, cần phân biệt **lỗi client-local** với HTTP response thật:

```json
{
  "category": "CLIENT_RETRY_EXHAUSTED",
  "attempts": 4,
  "lastHttpStatus": 503,
  "outcome": "unknown"
}
```

Đây là **object lỗi nội bộ SDK minh họa**, không phải Problem Details do server phát hoặc HTTP status mới. SDK không nên bịa một `HTTP 503` nếu không có response từ server.

Ở server, Problem Details (RFC 9457) có thể dùng `application/problem+json` với `type`, `title`, `status`, `detail`; trường `code` là **extension ứng dụng**. Client nên nhánh theo **status/type/code ổn định**, không parse câu thông báo tiếng Việt trong `detail` để quyết định retry.

### 16.3. Lỗi quá tải không nên che thành `200 OK`

Trả `200` kèm `{"success": false, "retry": true}` khi chưa thực hiện được operation sẽ khiến HTTP clients, gateway và dashboard hiểu sai kết quả. Dùng status phù hợp, error code máy đọc được và header `Retry-After` nếu cần; không trộn kết quả nghiệp vụ thất bại với thành công HTTP không có lý do.

## 17. Ma trận kiểm thử chính sách retry

Đánh giá chính sách bằng **fake server, deterministic clock/random trong test và counters có thể kiểm tra**, thay vì đợi lỗi production.

| ID | Tình huống | Kết quả cần xác nhận |
| --- | --- | --- |
| RET-01 | Attempt đầu trả `200` | Không retry, tổng attempts = 1. |
| RET-02 | `GET` nhận `503` thoáng qua rồi `200` | Có retry theo policy và trả thành công. |
| RET-03 | `GET` liên tục nhận `503` | Dừng ở `maxAttempts` hoặc deadline, không loop vô hạn. |
| RET-04 | `maxAttempts=4` | Tổng số request không vượt 4, gồm attempt đầu. |
| RET-05 | Backoff 250 ms, cap 4000 ms | Dãy danh nghĩa 250, 500, 1000, 2000, 4000, 4000... |
| RET-06 | Full jitter ở retry 3 | Wait thuộc `[0,1000ms]` theo policy, không luôn bằng 1000. |
| RET-07 | Equal jitter ở retry 3 | Wait thuộc `[500,1000ms]`. |
| RET-08 | 10.000 clients giả cùng lỗi | Phân phối retry không dồn cùng một mốc deterministic. |
| RET-09 | Server trả `Retry-After: 2`, jitter 300 ms | Retry không bắt đầu trước 2 giây kể từ mốc response phù hợp. |
| RET-10 | `Retry-After` HTTP-date hợp lệ | Parse đúng, cân nhắc clock skew, không retry sớm hơn mốc yêu cầu. |
| RET-11 | `Retry-After` sai grammar | Dùng local backoff và ghi nhận lỗi parse an toàn, không crash. |
| RET-12 | `Retry-After` lớn hơn deadline còn lại | Dừng; không phá quy tắc server để “cố dùng đủ attempts”. |
| RET-13 | `Retry-After` lớn hơn local cap | Không tự ép xuống cap rồi retry quá sớm. |
| RET-14 | `429` có rate-limit | Có backoff/quota, không tạo parallel retry vượt policy. |
| RET-15 | `400` do JSON không hợp lệ | Không retry; client cần sửa payload. |
| RET-16 | `401` do token hết hạn | Không retry cùng token vô hạn; luồng cấp token mới riêng và có giới hạn. |
| RET-17 | `403` thiếu quyền | Không retry y nguyên. |
| RET-18 | `404` thông thường | Không retry; ngoại lệ eventual consistency chỉ khi được công bố. |
| RET-19 | `409 INSUFFICIENT_STOCK` | Không tự retry vì là lỗi nghiệp vụ. |
| RET-20 | `409 IDEMPOTENCY_OPERATION_IN_PROGRESS` | Có thể retry cùng key theo contract, giới hạn deadline. |
| RET-21 | `412` do `If-Match` cũ | Không gửi lại y nguyên; cần giải quyết xung đột. |
| RET-22 | TLS certificate sai hostname | Không retry/tắt verify TLS. |
| RET-23 | DNS hostname không tồn tại cố định | Không retry vô hạn. |
| RET-24 | Read timeout của `POST` không có idempotency | Không blind retry; trả unknown outcome hoặc đối soát. |
| RET-25 | `POST` có `Idempotency-Key` và response mất sau commit | Retry cùng key/payload, chỉ một side effect. |
| RET-26 | Retry `POST` nhưng client tự đổi key | Test phát hiện hành vi sai; không nhân đôi reservation. |
| RET-27 | Retry `POST` đổi payload nhưng giữ key | Provider từ chối mismatch; không thực hiện như thao tác mới. |
| RET-28 | Client hủy request trong thời gian wait | Hủy wait và không gửi attempt kế tiếp. |
| RET-29 | Deadline hết trong HTTP attempt | Hủy/đóng attempt theo cơ chế; không tự gửi thêm request. |
| RET-30 | Timeout mỗi attempt lớn hơn thời gian còn lại | Timeout hiệu dụng bị giới hạn bởi deadline. |
| RET-31 | Retry budget hết trước `maxAttempts` | Dừng theo quota. |
| RET-32 | Circuit breaker đang open | Không gửi retry tới dependency cho tới khi policy cho phép. |
| RET-33 | Ba tầng cùng định retry | Có một tầng sở hữu retry hoặc ngân sách phối hợp; không khuếch đại vô hạn. |
| RET-34 | Worker retry khi service-side job đang pending | Không tạo job mới; poll operation status/đợi theo contract. |
| RET-35 | Webhook được gửi hai lần sau timeout | Receiver dedup theo event ID/producer scope. |
| RET-36 | Request chứa authorization token | Không ghi token vào log khi retry hoặc parse lỗi. |
| RET-37 | Caller tenant A dùng retry budget riêng | Không làm mất phần công bằng của tenant B theo chính sách. |
| RET-38 | Client hết attempts sau `504` và side effect chưa rõ | Không báo “chắc chắn chưa commit”; ghi unknown outcome. |
| RET-39 | Retry policy đổi base/cap trên bản SDK mới | Kiểm thử độ trễ, tải và tương thích hành vi. |
| RET-40 | Retry thành công nhưng p99 latency tăng | Dashboard quan sát operation latency, không chỉ HTTP success rate. |
| RET-41 | Backend lỗi liên tục nhưng request có low priority | Load shedding/circuit breaker hoặc retry budget chặn khuếch đại. |
| RET-42 | `Retry-After` dạng ngày quá khứ | Không tạo delay âm; vẫn theo local policy. |
| RET-43 | Body request là stream chỉ đọc một lần | SDK không retry với body bị mất hoặc khác nội dung. |
| RET-44 | Response `201` đã được nhận | Không retry để “đảm bảo thêm”. |

### 17.1. Acceptance criteria dạng Given–When–Then

```text
AC-RETRY-01: Giới hạn attempts và deadline
Given policy maxAttempts=4 và operationDeadline=6500ms
And   endpoint trả lỗi transient cho mọi attempt
When  client thực thi một logical operation
Then  tổng HTTP attempts không vượt 4
And   tổng thời gian không vượt deadline theo clock đo duration
And   không phát sinh request mới sau cancellation

AC-RETRY-02: Jitter và Retry-After
Given local full jitter chọn 300ms
And   API trả 503 với Retry-After: 2
When  client lên lịch retry
Then  attempt mới không bắt đầu trước khoảng chờ 2 giây
And   nếu deadline còn lại nhỏ hơn 2 giây thì dừng

AC-RETRY-03: POST timeout không nhân đôi kết quả
Given API tạo reservation đã công bố idempotency key K
And   attempt đầu tạo res_8472 rồi response bị mất
When  client retry với cùng key K và payload tương đương
Then  API trả kết quả cùng res_8472 theo contract
And   số reservation mới từ logical operation này bằng 1

AC-RETRY-04: 403 không phải sự cố mạng
Given client có token hợp lệ nhưng không có quyền với resource
When  API trả 403
Then  client không tự retry y nguyên theo exponential backoff
And   không gửi thêm request nhằm vượt quyền

AC-RETRY-05: Không retry storm ở nhiều tầng
Given Browser, BFF và Orders Service cùng có khả năng gọi downstream
When  dependency tạm trả 503
Then  policy xác định tầng sở hữu retry và retry budget chung
And   số downstream calls không tăng theo phép nhân không kiểm soát
```

Contract test cần kiểm tra **request count, thời điểm mỗi attempt, deadline, nội dung/key, kết quả database/event và telemetry**, chứ không chỉ assert cuối cùng là `200`. Sử dụng fake clock và bộ sinh số ngẫu nhiên có thể điều khiển trong test để kiểm tra biên chính xác; chạy thêm load test có randomness thật để đánh giá burst distribution.

## 18. Tình huống thực hành và hướng giải

### Tình huống A — “Cứ 100 ms gọi lại cho tới khi được”

Mobile app gặp `503` rồi thử lại liên tục mỗi 100 ms, không giới hạn.

**Hướng giải:** Thêm phân loại lỗi, `maxAttempts`, exponential backoff + jitter, deadline và retry budget. Nếu server phát `Retry-After`, phải tôn trọng; khi hết ngân sách thì trả trạng thái lỗi phù hợp cho UI.

### Tình huống B — “Mọi client chờ đúng 2 giây”

10.000 client cùng mất kết nối và dùng delay 2 giây cho retry thứ nhất.

**Hướng giải:** Chúng vẫn có nguy cơ gửi dồn tại cùng mốc. Dùng jitter phân tán thời điểm và load shedding/rate quota. Nếu server yêu cầu `Retry-After: 2`, chỉ đặt jitter **sau mốc tối thiểu**, không gửi sớm hơn hai giây.

### Tình huống C — “Max attempts = 4 nghĩa là retry 4 lần”

SDK gửi request đầu rồi bốn retries mặc dù config ghi `maxAttempts: 4`.

**Hướng giải:** Quy định `maxAttempts` gồm **initial attempt**. Test tổng số HTTP calls không quá bốn; đặt tên `maxRetries` nếu thật sự muốn đếm số lần gửi lại.

### Tình huống D — “Gặp 429 thì mở 20 kết nối”

Client bị rate limit và cố chia một request thành 20 parallel retries để tăng cơ hội thành công.

**Hướng giải:** Trái mục tiêu load shedding. Tôn trọng `Retry-After`, token bucket, rate limit scope và retry budget; không dùng concurrency để vượt hạn mức.

### Tình huống E — “Read timeout khi POST thanh toán”

Payment API không trả response sau 1,5 giây; client không biết khoản tiền đã được thu chưa.

**Hướng giải:** Không retry mù. Chỉ retry nếu provider hỗ trợ idempotency với cùng key hoặc có thể đối soát bằng transaction reference; trường hợp không rõ kết quả cần workflow riêng.

### Tình huống F — “Retry 503 bất kể còn deadline hay không”

API trả `Retry-After: 10` nhưng UI chỉ còn 3 giây trước deadline.

**Hướng giải:** Dừng, không tự chờ quá deadline và cũng không retry trước mốc server yêu cầu. UI báo đang tạm không sẵn sàng hoặc chuyển sang workflow khác theo hợp đồng.

### Tình huống G — “Đã có ETag nhưng không có idempotency”

Hai lệnh `POST /payments/capture` dùng cùng `If-Match`, sau timeout client muốn retry.

**Hướng giải:** ETag/`If-Match` không tự ngăn tạo hai charge. Dùng idempotency key của operation và reconciliation; kiểm tra conditional update là bài toán concurrency riêng.

### Tình huống H — “Backend tự động retry cả 403”

Middleware retry mọi status ngoài `2xx`; token bị từ chối quyền nhưng client thử thêm năm lần.

**Hướng giải:** Phân loại `401`/`403`/`404`/`412` và validation là lỗi không retry y nguyên; bảo vệ credential và quyền. Một cấu hình “retry all errors” là anti-pattern.

### Tình huống I — “Gateway và SDK đều retry”

SDK gửi ba attempts; gateway cũng gửi ba attempts cho mỗi lần SDK gọi.

**Hướng giải:** Có thể tạo tối đa chín upstream calls cho một logical operation. Chỉ định chủ sở hữu retry hoặc chia sẻ global retry budget/deadline, tránh tầng dưới tự retry khi tầng trên đã xử lý.

### Tình huống J — “Job export dùng retry vô hạn”

Worker xuất báo cáo nhận lỗi mạng rồi đưa message quay lại queue mãi.

**Hướng giải:** Đặt giới hạn attempts và tuổi job, backoff/jitter, queue/retry budget, dedup job ID, dead-letter hoặc trạng thái failure cuối, cùng khả năng người vận hành retry có kiểm soát.

### Tình huống K — “Trả `200` vì server sẽ retry sau”

API chưa xử lý lệnh nhưng trả `200 OK` và `{"retryLater": true}`.

**Hướng giải:** Nếu đã chấp nhận xử lý bất đồng bộ, cân nhắc `202 Accepted` với operation status URL; nếu tạm không thực hiện được, trả `503`/status thích hợp và `Retry-After`. Không làm sai nghĩa HTTP success.

### Tình huống L — “Timeout thành công nhưng duplicate event”

Client retry `POST` với cùng key, reservation không trùng, nhưng backend lại phát hai `reservation.created` events.

**Hướng giải:** Idempotency ở ingress cần gắn với business transaction/outbox; downstream consumer cần dedup event identity. **Không thể gọi hệ thống là an toàn retry nếu side effect downstream vẫn nhân đôi**.

## 19. Checklist trước khi phát hành retry policy

1. **Mục tiêu:** lỗi transient nào đang muốn phục hồi, và có đo được xác suất thành công khi retry?
2. **Method/operation:** endpoint có safe/idempotent semantics hoặc idempotency protection cho side effect?
3. **Phân loại lỗi:** status, network exception và application code nào retryable? `400`/`403`/`412` đã loại trừ?
4. **Unknown outcome:** timeout sau gửi request có thể đã commit không; có business reference/operation status để đối soát?
5. **Backoff:** base delay, exponential multiplier và cap có định nghĩa rõ?
6. **Jitter:** full/equal/decorrelated được chọn rõ, có test phân phối và floor khi cần?
7. **`Retry-After`:** parse cả delay-seconds và HTTP-date, chờ không sớm hơn hint hợp lệ và tôn trọng clock/deadline?
8. **Max attempts:** số lần tính gồm initial request, có trần rõ và test?
9. **Deadline:** toàn thao tác tính cả wait và attempts; per-attempt timeout không vượt remaining time?
10. **Cancellation:** dừng timer, connection và lần gửi kế tiếp khi caller hủy hoặc operation hết hạn?
11. **Retry budget:** giới hạn amplification và fairness theo tenant/client/dependency đã được thiết kế?
12. **Ownership:** tầng nào sở hữu retry, gateway/SDK/service/queue có tránh nhân attempts không kiểm soát?
13. **Overload control:** circuit breaker, concurrency limit và load shedding có phối hợp với retry không?
14. **Idempotency key:** key không đổi qua retry, giữ payload tương đương, namespace và TTL đã công bố?
15. **Bảo mật:** không retry để vượt `403`/`429`; token/PII/key không bị ghi log hoặc phản hồi thô?
16. **Async workflow:** `202` và job status, retry ở worker, dedup event/webhook có ranh giới riêng?
17. **Error contract:** HTTP status, Problem Details, mã lỗi ổn định và local SDK error được phân biệt?
18. **Observability:** operation vs attempt metrics, tỷ lệ hồi phục, retry storm, p95/p99 latency và unknown outcome được đo?
19. **Compatibility:** thay base, cap, status retryable, timeout hay `Retry-After` được kiểm thử với consumer cũ?
20. **Kiểm thử:** có fake clock/random, fault injection, lost response after commit, overload, deadline và nested retry?

## Ghi nhớ

**Exponential backoff làm thời gian chờ tăng dần; jitter phân tán các lần thử lại; giới hạn attempts, deadline và retry budget giữ cho hệ thống không tự làm quá tải khi gặp sự cố.** Nhưng đó chỉ là **cơ chế lập lịch**. Một chính sách retry đúng còn cần phân biệt lỗi transient với lỗi vĩnh viễn, tôn trọng `Retry-After` và biết khi nào thao tác **không an toàn để gửi lại**.

Với API có side effect, hãy giữ **cùng logical operation và `Idempotency-Key`**, xử lý timeout như một kết quả có thể chưa rõ và đối soát khi cần. Với hệ thống nhiều tầng, phải chọn **tầng sở hữu retry** và kiểm soát retry storm. Khi được diễn đạt thành error contract, deadline, thuật toán, ngân sách và contract tests rõ ràng, retry mới giúp nâng độ tin cậy **mà không nhân đôi giao dịch, kéo dài vô hạn hoặc gây thêm sự cố cho chính dịch vụ đang phục hồi**.
