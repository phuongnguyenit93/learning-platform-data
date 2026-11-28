# Cân nhắc gộp request với giới hạn tải và độ phức tạp xử lý lỗi

Một màn hình quản lý đơn hàng cần hiển thị trạng thái của 40 đơn, số sản phẩm trong từng đơn và tình trạng giao hàng. Cách đơn giản nhất là gọi 40 lần `GET /v1/orders/{id}`, rồi thêm những lời gọi tới service vận chuyển. Đội frontend đề xuất thay chúng bằng một `POST /v1/orders:batchGet`. Số lượt HTTP giảm rõ rệt, nhưng nếu API gộp phải đọc 40 đơn, kiểm tra quyền trên từng đơn, gọi 40 lần tới dịch vụ khác và gom một response lớn, **tải ở backend không tự động giảm**.

Một tình huống khác còn nhạy cảm hơn: nhân viên muốn hủy 30 đơn một lần. Trong 30 đơn có đơn không thuộc quyền, đơn đã giao và đơn đang được xử lý bởi worker khác. API nên **hủy tất cả hoặc không hủy đơn nào**, hay **hủy những đơn hợp lệ và báo lỗi từng mục**? Khi mạng mất sau khi 20 đơn đã hủy, client sẽ biết những đơn nào cần retry ra sao?

**Gộp request (batching) là một lựa chọn hợp đồng API để giảm chi phí trao đổi, không phải lời bảo đảm rằng công việc luôn rẻ hơn, nhanh hơn hoặc có một kết quả thành công duy nhất.** Thiết kế đúng phải cân bằng giảm overhead, tải thực thi, chi phí mạng, giới hạn tài nguyên, độ tin cậy, phân quyền và độ phức tạp xử lý lỗi.

Bài thuộc chương **Hiệu năng, bộ nhớ đệm và sử dụng tài nguyên** của module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu module là xây nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống, từ request-response, dữ liệu HTTP đến lỗi và tính tương thích, đồng thời cân nhắc bảo mật, độ tin cậy, hiệu năng và nhu cầu tích hợp.

Các endpoint, ngưỡng và kết quả trong bài là **chính sách minh họa**, không phải giới hạn bắt buộc của HTTP. Khi thiết kế sản phẩm thật, cần đo lưu lượng, SLO, kiểu tài nguyên, chi phí truy vấn và hành vi consumer trước khi chọn batch size hay status code.

## 1. “Gộp request” có thể có nhiều nghĩa

Không nên dùng từ *batch* để mô tả mọi kỹ thuật lấy nhiều dữ liệu; chúng khác nhau về ngữ nghĩa và cách xử lý lỗi.

| Mô hình | Ví dụ | Mục tiêu | Điểm cần quyết định |
|---|---|---|---|
| **Nhiều HTTP request độc lập** | 40 lần `GET /orders/{id}` | Đơn giản, lỗi từng request độc lập | Overhead, concurrency, rate limit |
| **Batch read** | `POST /orders:batchGet` với 40 ID | Đọc nhiều tài nguyên trong một trao đổi | Quyền từng ID, miss và result mapping |
| **Bulk mutation** | `POST /orders:bulkCancel` với 30 ID | Thực hiện nhiều thao tác thay đổi trạng thái | Atomicity, partial failure, idempotency |
| **Composite request** | Một request gồm nhiều subrequest khác method | Giảm round-trip và điều phối | Phụ thuộc thứ tự, lỗi con, quyền, budget |
| **Aggregation/BFF** | `GET /order-dashboard` trả nhiều loại dữ liệu | Phù hợp nhu cầu một màn hình | Fan-out, cache, độ trễ đuôi |
| **Batching ở data layer** | `SELECT ... WHERE id IN (...)` | Giảm N+1 query nội bộ | Chỉ số index, IN size, sort |
| **Asynchronous job** | `POST /bulk-operation-jobs` | Tách việc lớn khỏi HTTP request ngắn | Trạng thái job, tiến độ, tải kết quả |
| **HTTP/2 multiplexing** | Nhiều GET đồng thời trên một connection | Giảm overhead connection và giới hạn song song ở transport | Không thay đổi semantic từng GET |

**Đừng đồng nhất “gộp trên HTTP” với “gộp ở database”**. Một request chứa 40 ID có thể được xử lý bằng một truy vấn hiệu quả hoặc bằng 40 RPC không hiệu quả. Ngược lại 40 HTTP GET có thể được cache và phục vụ trên một connection HTTP/2 mà không cần sửa hợp đồng API.

## 2. Xác định vấn đề cần tối ưu trước khi chọn batch

Cùng một gợi ý “gộp lại cho nhanh” có thể xuất phát từ các nút nghẽn khác nhau:

- **Round-trip latency:** mỗi lời gọi chờ mạng trước khi gửi lời gọi kế tiếp.
- **Connection/TLS overhead:** nhiều kết nối mới hoặc không tái sử dụng connection.
- **HTTP/header overhead:** mỗi request có header, auth, trace và routing riêng.
- **API gateway quota:** giới hạn request count có thể cao so với hiệu ứng nghiệp vụ.
- **N+1 database/RPC:** backend gọi phụ thuộc theo từng item.
- **Serialization/payload:** dữ liệu bị lặp hoặc tổng response quá lớn.
- **Frontend orchestration:** nhiều promise, partial states và retry phức tạp.
- **Backend CPU/IO:** scan, joins, aggregate, authorization và downstream calls quá nặng.

Batch thường hữu ích cho một số loại overhead, nhưng **không làm biến mất phần công việc nghiệp vụ**. Nếu một đơn cần phép tính chi phí cao, gộp 100 đơn vẫn có thể cần 100 phép tính ấy.

### Đặt câu hỏi trước

1. Hiện có bao nhiêu requests, chúng **nối tiếp hay song song**?
2. Bottleneck là **network round-trip**, database, downstream service hay payload?
3. Các kết quả có thể được cache riêng hoặc xử lý độc lập không?
4. Cần **kết quả hoàn chỉnh cùng lúc** hay có thể hiển thị dần?
5. Batch có làm tăng khó khăn về **partial failure, timeout, quyền và retry** không?
6. Khi API quá tải, cần hạn chế **số request** hay **đơn vị công việc**?

Nếu chưa trả lời, giảm request count có thể cải thiện dashboard nhưng làm p99 latency hoặc tải database xấu hơn.

## 3. Ví dụ cơ bản: 40 GET hay một batch read?

Ứng dụng cần lấy trạng thái 40 đơn để hiển thị.

### Cách A — 40 GET độc lập

```http
GET /v1/orders/ord_001 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
```

Sau đó tương tự cho `ord_002` ... `ord_040`. Ưu điểm:

- Dễ hiểu, dễ thử bằng cURL và dễ cache theo từng URI/ETag.
- Mỗi request có status, timeout và retry riêng.
- Một đơn lỗi không buộc 39 đơn còn lại phải lỗi theo.
- Có thể hiển thị kết quả tiến dần, hoặc đồng thời nhiều GET khi transport hỗ trợ.

Nhược điểm:

- Nếu gọi tuần tự, phải trả giá nhiều vòng round-trip.
- Nếu gọi song song không giới hạn, dễ tạo burst và vượt quota.
- Nhiều headers/auth checks, nhiều request logs và gateway overhead.
- Có thể gây N+1 nếu backend cũng gọi downstream theo từng request.

### Cách B — Một batch read

```http
POST /v1/orders:batchGet HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer <token>

{
  "ids": ["ord_001", "ord_002", "ord_003", "ord_040"],
  "fields": ["id", "status", "updatedAt"]
}
```

Giả sử server trả danh sách kết quả có ánh xạ từng ID:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "results": [
    {"id":"ord_001","status":200,"data":{"id":"ord_001","status":"draft"}},
    {"id":"ord_002","status":200,"data":{"id":"ord_002","status":"shipped"}},
    {"id":"ord_003","status":404,"error":{"code":"RESOURCE_UNAVAILABLE"}},
    {"id":"ord_040","status":200,"data":{"id":"ord_040","status":"confirmed"}}
  ]
}
```

Đây là **một hợp đồng custom batch**, không phải cấu trúc do HTTP quy định. HTTP `200` biểu thị **request bao ngoài được xử lý theo contract**, còn trường `results[].status` là **mã trạng thái logic của từng mục** do API định nghĩa. Client phải đọc cả hai tầng.

### Giá trị và chi phí thay đổi ra sao?

Batch giảm số lượt HTTP từ 40 xuống 1, nhưng server vẫn phải:

- Xác thực caller và **phân quyền riêng cho từng order**.
- Tải dữ liệu (một truy vấn `WHERE id IN (...)` hay nhiều truy vấn).
- Bảo đảm mỗi ID trả kết quả tương ứng, kể cả không tồn tại/không được phép.
- Giới hạn số ID, payload bytes và chi phí truy vấn.
- Quy định lỗi khi chỉ một số item không thành công.
- Xử lý một response lớn và một timeout bao trùm.

Do đó phải tối ưu **đường thực thi bên trong**, không chỉ thêm endpoint gộp ở controller.

## 4. Phân tích latency: giảm round-trip nhưng tăng thời gian ở server

Một mô hình sơ bộ:

```text
Sequential individual requests:
T_seq ≈ N × (network_overhead + server_work_per_item)

Parallel individual requests with max concurrency C:
T_par ≈ ceil(N/C) × (network_overhead + server_work_per_item)
         + scheduling/contention effects

One batch:
T_batch ≈ network_overhead + batch_parse/auth/aggregation_overhead
          + batch_server_work(N) + serialization
```

Các công thức **đơn giản hóa**, không dự báo chính xác: cache, keep-alive, HTTP/2 multiplexing, kết nối, tải và tail latency thay đổi kết quả.

### Ví dụ số học minh họa

Giả sử mỗi round-trip thêm khoảng 40 ms, server xử lý mỗi ID tốn 8 ms, chưa xét queue:

| Cách | Tính gần đúng | Kết quả lý tưởng |
|---|---|---:|
| 40 GET tuần tự | `40 × (40 + 8)` ms | 1.920 ms |
| 40 GET, 8 request đồng thời | `5 × (40 + 8)` ms | 240 ms |
| 1 batch, xử lý tuyến tính 40 ID | `40 + 40×8 + overhead` | Khoảng 360 ms nếu overhead bằng 0 |
| 1 batch, database xử lý tập hiệu quả | `40 + batch_query_cost + overhead` | Cần **đo thực tế** |

Đây là số **giả định**. Nó cho thấy **batch có thể nhanh hơn tuần tự, nhưng không đương nhiên nhanh hơn GET song song giới hạn**, nhất là nếu batch thực thi từng item nối tiếp hoặc bị block bởi một item chậm.

### Tail latency và “straggler”

Khi batch chỉ trả response sau khi tất cả mục xử lý xong:

\[
T_{\text{batch}}\approx\max(T_1,T_2,\ldots,T_N)+T_{\text{aggregate}}
\]

Công thức áp dụng khi các item được xử lý song song; nếu tuần tự thì gần tổng chi phí. **Một item chậm có thể giữ lại toàn bộ batch**, làm p99 của màn hình xấu hơn, ngay cả khi số requests giảm.

Nếu UI cần hiển thị dần, nhiều GET/streaming hoặc chia batch thành các nhóm nhỏ có thể phù hợp hơn.

## 5. Đừng quên HTTP/2, HTTP/3 và connection reuse

Một lý do truyền thống để gộp request là tránh nhiều connections và round trips. Nhưng **HTTP/2 multiplexing** và cơ chế phù hợp của HTTP/3 có thể truyền nhiều streams trên ít kết nối, giảm một số loại overhead.

Điều đó không có nghĩa batching trở nên vô ích:

- Mỗi request vẫn đi qua auth, routing, rate limits và application handlers.
- Browser/server có giới hạn concurrent streams, connection và flow control.
- 40 request vẫn có thể là 40 DB reads hoặc 40 downstream RPCs.
- TLS, DNS và connection reuse phụ thuộc deployment thực tế.
- Một batch có thể tối ưu query tập tốt hơn các GET riêng lẻ.

**Bài toán nên giải bằng đo đạc thực tế trên giao thức và hạ tầng đang dùng**, không dựa vào giả định “mỗi GET mở một TCP connection”.

### So sánh

| Yếu tố | Nhiều GET trên HTTP/2 | Một batch POST |
|---|---|---|
| Transport concurrency | Có thể multiplex | Một request HTTP |
| Cache theo từng URI | Tự nhiên hơn | Phải thiết kế riêng |
| Status từng item | HTTP status độc lập | Phải đặt trong response body |
| Retry từng item | Đơn giản hơn | Client/server phải chọn subset |
| Payload tổng | Có thể nhiều headers | Header overhead giảm |
| Backend batch query | Không tự có | Có cơ hội tối ưu |
| Phân quyền | Mỗi endpoint/resource | Phải kiểm tra từng item |
| Partial failure | Tự nhiên | Cần quy ước rõ |
| Timeout | Từng request riêng | Có thể all-or-one response |

## 6. Phân biệt batch read, bulk mutation và composite

**Batch read** gồm nhiều yêu cầu đọc, thường không có business side effects:

```json
{"ids":["ord_1","ord_2","ord_3"]}
```

**Bulk mutation** gồm nhiều commands thay đổi trạng thái:

```json
{
  "action": "cancel",
  "orderIds": ["ord_1","ord_2","ord_3"]
}
```

**Composite request** có thể gồm các suboperations khác nhau và phụ thuộc nhau:

```json
{
  "requests": [
    {"id":"a","method":"GET","path":"/v1/customers/cus_17"},
    {"id":"b","method":"GET","path":"/v1/orders?customerId=cus_17"}
  ]
}
```

Composite có nhiều rủi ro bổ sung: **cho phép method/path nào**, thứ tự thực thi, dependencies, fan-out, quyền và liệu một subrequest có thể tham chiếu kết quả subrequest trước không. Một API không có nhu cầu composite thực sự **không nên** cho phép client gửi “bất kỳ HTTP request bên trong JSON”.

### Không tự suy ra atomicity từ tên endpoint

- `batchGet`: thường kết quả từng item độc lập.
- `bulkCancel`: có thể atomic hoặc partial; phải ghi rõ.
- `batchTransactions`: tên gọi gợi transaction nhưng **không chứng minh** transaction xuyên DB/service.
- `composite`: càng không tự bảo đảm subrequests thành công cùng lúc.

**Atomicity là một cam kết cụ thể của hợp đồng**, không phải thuộc tính do chữ *batch* tạo ra.

## 7. Thiết kế giới hạn: max items là điều kiện cần, không đủ

Một API đặt `maxBatchSize = 100` có thể vẫn nhận request cực nặng:

- 100 IDs đơn giản lấy từ index.
- 100 đơn, mỗi đơn mở rộng 200 line items và 30 payments.
- 100 truy vấn tìm kiếm có regex hoặc aggregate.
- 100 refunds tới hệ thống thanh toán ngoài.
- 100 file report phải nén và xuất dữ liệu.

**Số mục không phản ánh toàn bộ chi phí.** Cần nhiều lớp giới hạn:

| Ranh giới | Chính sách ví dụ | Vì sao |
|---|---|---|
| Số item | 1–50 IDs/batch read | Chặn payload/công việc quá lớn |
| Byte request | ≤ 64 KiB | Bảo vệ parser/memory |
| ID length | ≤ 128 ký tự/ID | Tránh input cực đoan |
| Số ID duy nhất | ≤ 50 | Kiểm soát DB IN/fan-out |
| Expand | Không cho trong batch, hoặc tối đa 1 quan hệ | Hạn chế nested data |
| Tổng nested rows | ≤ 500 | Tránh nhân cardinality |
| Chi phí ước lượng | ≤ 1.000 units | Chặn tổ hợp nặng |
| Response bytes | ≤ 1 MiB | Bảo vệ gateway/serializer |
| In-flight work | ≤ 8 xử lý con cùng lúc | Tránh bão downstream |
| Deadline | Ví dụ 2 giây cho batch read | Giữ SLO |
| Tổng batch jobs | Quota riêng per tenant | Tránh noisy neighbor |

Tất cả số liệu là **giả định phục vụ bài học**, không phải khuyến nghị copy nguyên. Với batch chứa các operation có cost rất khác nhau, cần **weighted cost budget**, không chỉ đếm items.

## 8. Giới hạn tải phải tính theo đơn vị công việc

Nếu hệ thống rate limit “100 request/phút” và một request batch chứa 50 thao tác, client có thể gửi **5.000 thao tác/phút** thay vì 100 nếu server chỉ tính một request. Điều này không nhất thiết sai: API có thể chủ đích ưu đãi batch, nhưng **không được là lỗ hổng ngoài dự kiến**.

Ví dụ quota:

```text
HTTP request budget:       100 requests/minute
Item processing budget:  1.000 work units/minute
One cheap read item:          1 unit
One expanded read item:       5 units
One expensive update:        20 units
Concurrent bulk operations:   2 jobs
```

Khi nhận batch 50 expanded items:

```text
estimatedCost = 50 × 5 = 250 work units
```

API kiểm tra cả request budget **và** cost budget trước khi nhận công việc. Khi phép tính chi phí thực cao hơn dự kiến, runtime deadlines, concurrency limits và DB resource caps là lớp bảo vệ tiếp theo.

### Hard limits và cost-based limits

- **Hard limits:** số IDs, số bytes, depth của nested filter, list length.
- **Cost model:** đặc điểm từng item, field selection, expand, join, downstream calls.
- **Runtime protection:** timeouts, memory/response cap, connection pool.
- **Rate/concurrency budgets:** tổng công việc theo caller, tenant và toàn hệ thống.
- **Backpressure:** từ chối công việc khi capacity cạn thay vì xếp hàng vô hạn.

**Không có giới hạn nào thay thế hoàn toàn các giới hạn khác.** Estimate có thể sai vì dữ liệu tăng hoặc downstream chậm.

## 9. Phân loại lỗi batch: lỗi bao ngoài và lỗi từng item

Một trong những điểm khó nhất của batching là có **hai tầng kết quả**:

1. **Envelope/request-level result:** API có hiểu request, xác thực, parse, chấp nhận xử lý batch không?
2. **Item-level result:** từng resource/operation thành công, lỗi, bị từ chối hay còn đang xử lý?

### Lỗi bao ngoài

Ví dụ body không đúng schema:

```http
POST /v1/orders:batchGet HTTP/1.1
Content-Type: application/json

{"ids":"not-an-array"}
```

Phản hồi:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/invalid-batch",
  "title":"Invalid batch request",
  "status":400,
  "code":"INVALID_BATCH_REQUEST",
  "detail":"ids must be an array."
}
```

Đây là lỗi **cả request không thể được xử lý theo hợp đồng**. Không nên trả `200` với 50 item errors giả nếu toàn bộ JSON không parse được.

### Item-level failure

Nếu body hợp lệ và server xử lý các ID, một item không tồn tại **không buộc** mọi item khác phải thất bại khi contract cho phép partial result.

```json
{
  "results": [
    {"requestId":"a","resourceId":"ord_1","status":200,
      "data":{"id":"ord_1","status":"confirmed"}},
    {"requestId":"b","resourceId":"ord_2","status":404,
      "error":{"code":"RESOURCE_UNAVAILABLE"}},
    {"requestId":"c","resourceId":"ord_3","status":403,
      "error":{"code":"ACTION_NOT_ALLOWED"}}
  ],
  "summary":{"succeeded":1,"failed":2}
}
```

`results[].status` là **quy ước của batch API**, không phải HTTP status code của từng request thực tế độc lập. Client cần hiểu ý nghĩa từ contract. Trong môi trường cần che sự tồn tại của resource, `403` và `404` có thể được **map về cùng mã 404** cho caller, không tiết lộ đối tượng không có quyền.

## 10. 200, 207 Multi-Status hay một mã HTTP khác?

Không có một status HTTP chung bắt buộc cho mọi JSON batch response. Những lựa chọn thường gặp:

| Status HTTP | Khi nào có thể hợp lý | Điểm cần nêu rõ |
|---|---|---|
| **`200 OK`** | Batch được xử lý và response chứa kết quả từng item, kể cả partial failure | `200` **không đồng nghĩa mọi item 200** |
| **`207 Multi-Status`** | Muốn biểu diễn nhiều trạng thái theo ngữ nghĩa multistatus | Xuất phát từ **WebDAV**; cần mô tả representation và kiểm tra client/tooling |
| **`201 Created`** | Tạo một **batch resource/job resource** | Không tự khẳng định từng mutation hoàn tất |
| **`202 Accepted`** | Chấp nhận xử lý bất đồng bộ | Phải có status resource hoặc kết quả kiểm tra sau |
| **`400 Bad Request`** | Envelope/syntax/định dạng batch sai | Chưa thực hiện tác vụ theo policy |
| **`401/403`** | Xác thực hoặc quyền thực hiện batch bị từ chối | Không thay thế kiểm tra quyền từng item |
| **`413 Content Too Large`** | Request body vượt giới hạn | Không tiếp tục parse/xử lý |
| **`429 Too Many Requests`** | Caller vượt quota | Backoff/`Retry-After` theo hợp đồng |
| **`503 Service Unavailable`** | Hệ thống quá tải hoặc tạm không nhận xử lý | Tránh retry storm; xét outcome uncertain |

### Lưu ý về 207

`207 Multi-Status` được định nghĩa trong WebDAV để trả thông tin nhiều trạng thái. Có API JSON dùng 207 theo hợp đồng riêng, nhưng **không có nghĩa mọi SDK, proxy hoặc client HTTP sẽ tự hiểu cấu trúc `results` bạn thiết kế**. Nếu chọn 207, phải định nghĩa rõ media type, schema và cách consumer hiểu lỗi; không cho rằng mã 207 tự giải quyết partial failure.

**Một hợp đồng `200` + kết quả từng item rõ ràng thường dễ triển khai hơn**, nhất là khi batch là một lệnh ứng dụng custom. Điều quan trọng không phải “mã nào hay nhất” mà là **tính nhất quán và khả năng consumer xử lý chính xác**.

## 11. Partial success: phản hồi phải cho client đối soát được

Một batch hủy đơn gồm ba phần tử:

```http
POST /v1/orders:bulkCancel HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json
Idempotency-Key: bulk-cancel-742

{
  "items": [
    {"requestId":"a","orderId":"ord_1"},
    {"requestId":"b","orderId":"ord_2"},
    {"requestId":"c","orderId":"ord_3"}
  ]
}
```

Giả sử policy là **partial processing**, server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "batchId":"batch_742",
  "mode":"PARTIAL",
  "results":[
    {"requestId":"a","orderId":"ord_1","outcome":"SUCCEEDED",
     "httpStatus":200,"newStatus":"cancelled"},
    {"requestId":"b","orderId":"ord_2","outcome":"FAILED",
     "httpStatus":409,"error":{"code":"ORDER_ALREADY_SHIPPED"}},
    {"requestId":"c","orderId":"ord_3","outcome":"FAILED",
     "httpStatus":404,"error":{"code":"RESOURCE_UNAVAILABLE"}}
  ],
  "summary":{"total":3,"succeeded":1,"failed":2}
}
```

Các mã con `httpStatus` chỉ là **quy ước dữ liệu mô tả kết quả**, không phải các HTTP responses thực sự đã gửi. Client phải đối chiếu theo `requestId` hoặc `orderId` theo schema đã công bố.

### Contract cần quy định ít nhất

- Kết quả **đủ một entry cho mỗi item đầu vào** hay chỉ các item được xử lý?
- Có giữ **thứ tự đầu vào** không?
- ID trùng trong input sẽ được xử lý một lần hay được trả hai kết quả?
- Nếu item chưa được bắt đầu trước timeout, trạng thái là `NOT_ATTEMPTED` hay `UNKNOWN`?
- Nếu một item thất bại, xử lý các item sau có tiếp tục không?
- Khi một item bị từ chối quyền, có được trả ID và chi tiết lỗi không?
- Retry cả batch có gây xử lý lại item đã thành công không?
- Khi response mất, client tra cứu kết quả qua `batchId` ở đâu?

**Không được dùng `failed: 2` trong summary làm nguồn thông tin duy nhất**: client cần biết chính xác hai item nào và trạng thái nào, hoặc có endpoint tra cứu tương ứng.

## 12. All-or-nothing: tính nguyên tử phải có ranh giới rõ

Một API khác có thể đòi **atomic batch**: nếu bất kỳ đơn nào không thể hủy, **không đơn nào được hủy**.

Ví dụ request giống mục trước nhưng body có:

```json
{
  "mode":"ATOMIC",
  "items":[
    {"requestId":"a","orderId":"ord_1"},
    {"requestId":"b","orderId":"ord_2"},
    {"requestId":"c","orderId":"ord_3"}
  ]
}
```

Nếu `ord_2` đã giao, phản hồi có thể:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/batch-not-committed",
  "title":"Batch operation could not be committed",
  "status":409,
  "code":"BATCH_ATOMIC_ABORTED",
  "violations":[
    {"requestId":"b","code":"ORDER_ALREADY_SHIPPED"}
  ],
  "committed":false
}
```

**Lời hứa `committed:false` phải được bảo đảm thật**: chẳng hạn các thay đổi nằm trong **một transaction** cùng database và rollback khi có lỗi. Nếu batch gọi ba dịch vụ ngoài không hỗ trợ transaction chung, **không được quảng cáo all-or-nothing** chỉ vì code dùng `Promise.all` hoặc có một hàm `rollback()`.

### Lợi ích và đánh đổi

| Atomic | Partial |
|---|---|
| Consumer dễ hiểu invariant “tất cả hoặc không gì” | Có thể hoàn tất mục hợp lệ dù vài mục lỗi |
| Có thể dùng một DB transaction khi phù hợp | Thường là nhiều giao dịch độc lập |
| Một item lỗi làm abort cả batch | Client phải xử lý per-item outcomes |
| Lock contention/deadlock có thể tăng với batch lớn | Dễ phát sinh trạng thái không đồng đều |
| Cần quy tắc lỗi và rollback chắc chắn | Cần idempotency/đối soát theo từng item |
| Không phù hợp khi cần side effect ngoài không đảo ngược được | Phù hợp bulk operational tasks có retry chọn lọc |

**Chọn atomicity từ yêu cầu nghiệp vụ**. “Hủy 30 đơn” thường là 30 nghiệp vụ có thể độc lập; “chuyển khoản giữa hai tài khoản” có invariant cần đồng bộ. Không có một chế độ mặc định đúng cho mọi batch.

## 13. Transaction, lock và concurrent modification

Một atomic batch có thể kiểm tra quyền/state rồi bắt đầu ghi; trong lúc đó worker khác đổi trạng thái đơn. Nếu kiểm tra ngoài transaction rồi ghi sau, kết quả có thể sai.

Ví dụ SQL khái niệm:

```sql
BEGIN;

-- Cố gắng đặt trạng thái mới chỉ với đơn đúng tenant,
-- đúng quyền và trạng thái cho phép.
UPDATE orders
SET status = 'cancelled',
    revision = revision + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :order_id
  AND status = 'draft'
  AND revision = :expected_revision;

-- Nếu số rows không đúng kỳ vọng hoặc một item lỗi,
-- ROLLBACK toàn batch.
-- Nếu tất cả thành công, COMMIT.
COMMIT;
```

Đây **không phải triển khai atomic batch hoàn chỉnh**; còn thiếu xử lý nhiều item, quyền cụ thể, transaction isolation, locking, outbox và affected rows. Cần:

- Xử lý multi-row update / khóa theo thứ tự ổn định để giảm deadlock.
- Kiểm tra **đầy đủ quyền và business invariants** cho từng resource.
- Kiểm tra số hàng thực sự được cập nhật trước commit.
- Dùng optimistic concurrency (ETag/revision) hoặc locking phù hợp.
- Ghi outbox event trong transaction khi cần.
- Không giữ transaction/DB lock qua RPC ngoài kéo dài.
- Trả lỗi đúng khi batch bị abort; không khẳng định thành công một phần nếu không có.

Khi transaction vượt nhiều database/PSP, cần đánh giá saga/compensation và khả năng thất bại không thể hoàn tác. **Saga không tương đương atomic rollback**.

## 14. Input trùng và ánh xạ kết quả: tránh mất dấu từng yêu cầu

Batch input có thể lặp ID:

```json
{
  "items":[
    {"requestId":"x1","orderId":"ord_1"},
    {"requestId":"x2","orderId":"ord_1"}
  ]
}
```

Nếu API là **batch read**, có thể chỉ đọc `ord_1` một lần và trả **hai kết quả** giữ tương quan, hoặc từ chối input trùng theo hợp đồng. Nếu là **bulk cancel**, lặp cùng ID có thể gây xung đột nghiệp vụ hoặc trở thành retry nội bộ: phải định nghĩa.

### Ba lựa chọn

1. **Reject duplicates:** đơn giản, trả `400 DUPLICATE_BATCH_ITEM` trước khi xử lý.
2. **Deduplicate execution + preserve mapping:** xử lý một lần cho resource ID rồi trả kết quả cho mọi `requestId` tương ứng.
3. **Allow independent operations:** chỉ khi domain cho phép hai operation trên cùng resource có ý nghĩa khác nhau, mỗi operation cần ID riêng.

Không được âm thầm loại bỏ ID trùng mà trả mảng ngắn hơn nếu client đang ghép kết quả theo index.

### Sử dụng requestId

`requestId` trong từng item chỉ là **client correlation key**, không nhất thiết là idempotency key và không cấp quyền. Nó nên unique trong một batch nếu dùng làm khóa mapping. Cần validate độ dài/ký tự để tránh injection hoặc metric cardinality cao.

## 15. Quyền từng phần tử và cô lập tenant

Một người có scope `orders:read` vẫn không có quyền đọc mọi đơn. Nếu batch gồm:

```json
{"ids":["ord_own","ord_same_tenant_other_user","ord_other_tenant"]}
```

API phải kiểm tra **action + resource + tenant + ownership/relationship** cho từng ID, không chỉ xác thực một token cho batch envelope.

**Sai:**

```typescript
// Pseudocode sai: chỉ có route-level permission.
requireScope(actor, "orders:read");
return db.orders.findMany({ id: { in: request.ids } });
```

**Đúng về nguyên tắc:**

```typescript
requireScope(actor, "orders:read");
const authorizedScope = deriveScopeFromVerifiedActor(actor);
const rows = await queryOrdersWithinScope(request.ids, authorizedScope);
return mapResultsByInputId(rows, request.ids, {
  hideUnauthorizedExistence: true,
  allowedFieldsOnly: true
});
```

Ví dụ vẫn chỉ là pseudocode; `deriveScopeFromVerifiedActor` phải dùng membership/quyền đã xác thực, không lấy nguyên `tenantId` từ body client. Với policy theo assignment, filter phải phản ánh đúng quan hệ.

### Không rò rỉ sự tồn tại

Nếu `ord_other_tenant` tồn tại nhưng caller không có quyền, response `403` có thể xác nhận sự tồn tại. Với hệ cần che existence, có thể dùng kết quả `RESOURCE_UNAVAILABLE` giống item không tồn tại thật.

Ngoài body cần chú ý:

- Tổng `count` theo batch có thể tiết lộ bao nhiêu ID hợp lệ.
- Thứ tự phản hồi và thời gian xử lý có thể trở thành side channel.
- `expand` subresources cũng cần quyền theo field/child.
- Cache không được phân phối nhầm dữ liệu giữa tenant/user.
- Batch export không được chuyển quyền sang service account toàn DB.

**Batching không làm giảm số lần phải ra quyết định quyền trên những đối tượng khác nhau.** Có thể batch policy checks để hiệu quả hơn, nhưng semantics phải giữ đúng.

## 16. Idempotency và retry: lớp batch và lớp item

Retry một batch **có thể tạo hiệu ứng trùng** khi response mất sau khi một số item đã được xử lý.

Giả sử một bulk cancel có partial processing:

```text
Item A: committed cancelled
Item B: committed cancelled
Item C: đang gọi downstream
HTTP response: timeout
Client: không biết item nào đã xong
```

Nếu client gửi lại **toàn bộ batch như lệnh mới**, B và A có thể bị xử lý lại, phát thêm webhook hoặc lỗi “already cancelled”. Với operation quan trọng phải có **stable logical identity**.

### Hai tầng định danh

- **Batch idempotency key:** nhận diện lần gửi cùng một nhóm thao tác logic để replay/đối soát.
- **Per-item operation ID:** nhận diện từng hiệu ứng nghiệp vụ khi có thể replay riêng, dùng để chống trùng xuyên qua batch khác nhau.

Ví dụ:

```http
POST /v1/orders:bulkCancel HTTP/1.1
Idempotency-Key: bulk-cancel-intent-742
Content-Type: application/json

{
  "items":[
    {"operationId":"cancel-ord1-attempt1","orderId":"ord_1"},
    {"operationId":"cancel-ord2-attempt1","orderId":"ord_2"}
  ]
}
```

**`operationId` phải đại diện một ý định nghiệp vụ**, không tự sinh mới mỗi retry. Với những action đã idempotent theo domain, có thể không cần per-item key riêng, nhưng vẫn cần hợp đồng và cơ chế nhận diện state cuối.

### Quy tắc retry

1. **Giữ nguyên batch Idempotency-Key và fingerprint** khi retry cùng logical batch.
2. Với partial result đã nhận, client có thể retry **chỉ item retryable**, nhưng phải giữ operation ID cũ; đó có thể là **batch mới** với key mới và subset, nếu contract cho phép.
3. Với timeout/`5xx`, **không suy ra chưa có item nào commit**.
4. Với partial action gọi PSP/downstream, cần state `UNKNOWN`/reconciliation.
5. Nếu batch idempotency record hết TTL, **business uniqueness** vẫn phải bảo vệ effect.
6. Không retry item `403`, `404`, `422` hoặc conflict nghiệp vụ vĩnh viễn theo kiểu mù quáng.
7. Retry có backoff/jitter, deadline và quota để tránh khuếch đại tải.

**Batch idempotency key không thay thế unique constraint hoặc state machine ở domain.**

## 17. Status của item: SUCCEEDED, FAILED, NOT_ATTEMPTED và UNKNOWN

Một `results[].status` kiểu integer chưa chắc mô tả đủ trạng thái trong một batch dài.

| Outcome | Ý nghĩa | Hướng client |
|---|---|---|
| `SUCCEEDED` | Item hoàn tất theo cam kết của operation | Không thực hiện lại như operation mới |
| `FAILED` | Có kết quả thất bại được xác định | Xem error code, chỉ sửa/retry nếu phù hợp |
| `NOT_ATTEMPTED` | Server biết chắc item chưa được bắt đầu/thực thi | Có thể submit lại theo policy |
| `IN_PROGRESS` | Item vẫn đang xử lý | Poll/đợi; không tạo operation mới |
| `UNKNOWN` | Server/client chưa chắc effect ngoài đã xảy ra | Đối soát theo operation ID, không retry mù |

### Không đánh dấu UNKNOWN thành FAILED chỉ để dễ hiển thị

Nếu payment provider timeout sau khi nhận request, API **không thể tự biết** khoản hoàn tiền đã được thực hiện hay chưa. Dán nhãn `FAILED` rồi retry bằng key mới có thể hoàn hai lần. Batch chứa external side effects phải có **trạng thái chờ xác minh**, kể cả khi HTTP request bao ngoài đã kết thúc.

### Kết quả từng item là hợp đồng dài hạn

Nếu client dựa vào `operationId`, `code` và `outcome` để tiếp tục công việc, chúng phải có semantics và tương thích ổn định giống một API bình thường. Không dùng chuỗi `message` có thể được dịch làm logic xử lý lỗi.

## 18. Deadline, timeout và hủy công việc theo batch

Một batch 50 item có thể chạy quá lâu nếu một item bị kẹt ở service phụ thuộc. Có nhiều cấp deadline:

- **HTTP request deadline** của caller/gateway.
- **Batch execution deadline** của service.
- **Per-item timeout** hoặc quota thời gian.
- **Downstream call deadline** và circuit breaker.
- **Queue/job deadline** nếu xử lý bất đồng bộ.

### Sơ đồ luồng

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Batch API
    participant P as Policy/data store
    participant D as Downstream
    C->>A: POST batch (40 IDs) + deadline
    A->>A: Parse, authorize batch envelope, check cost
    A->>P: Load/authorize items trong scope
    loop Xử lý có giới hạn concurrency
      A->>D: Suboperation + remaining deadline
      D-->>A: Success/error/timeout
    end
    alt Hoàn thành tất cả trước deadline
      A-->>C: 200 + results per item
    else Hết thời gian/chưa rõ external outcome
      A-->>C: Kết quả theo policy hoặc job status
      Note over C,A: Không tự gắn mọi item chưa trả lời thành FAILED
    end
```

Nếu response HTTP đã bắt đầu stream, server có thể **không còn đổi HTTP status** sau khi lỗi xuất hiện. Phải thiết kế framing/error semantics trước, hoặc dùng job API khi cần báo trạng thái có thể kéo dài.

### Cancellation không đồng nghĩa rollback

Caller disconnect có thể hủy những công việc **chưa khởi động**, nhưng operation đã commit hoặc lệnh PSP đã gửi không thể tự đảo ngược. Nếu all-or-nothing chỉ trong một DB transaction chưa commit, rollback có thể khả thi; với partial external work, cần reconciliation hoặc compensation như nghiệp vụ cho phép.

## 19. Xử lý nội bộ: tránh 1 batch = 100 RPC đồng thời

Một controller có thể nhận một batch rồi dùng:

```typescript
// SAI nếu số item lớn và downstream thiếu khả năng chịu tải.
const results = await Promise.all(
  request.ids.map(id => callDownstreamForOrder(id))
);
```

Với 500 IDs, `Promise.all` tạo 500 operations gần đồng thời, làm cạn connection pool hoặc đẩy downstream vượt quota. **Một HTTP request không có nghĩa backend chỉ phải phục vụ một đơn vị công việc.**

### Giới hạn song song

Một cách tiếp cận:

```typescript
type ItemResult = {
  requestId: string;
  outcome: "SUCCEEDED" | "FAILED";
  data?: unknown;
  error?: { code: string };
};

// Pseudocode: mapLimit cần worker pool có concurrency bound,
// hỗ trợ deadline/cancellation và thu kết quả theo requestId.
async function processBatchRead(
  actor: Actor,
  items: Array<{ requestId: string; orderId: string }>
): Promise<ItemResult[]> {
  validateItemCount(items, 1, 50);
  validateUniqueRequestIds(items);

  const scopedOrders = await batchLoadAuthorizedOrders(actor, items);
  return mapLimit(items, 8, async item => {
    const order = scopedOrders.get(item.orderId);
    if (!order) {
      return {
        requestId: item.requestId,
        outcome: "FAILED",
        error: { code: "RESOURCE_UNAVAILABLE" }
      };
    }
    return {
      requestId: item.requestId,
      outcome: "SUCCEEDED",
      data: projectFieldsByPermission(actor, order)
    };
  });
}
```

Code là **minh họa kiến trúc**, chưa có helper, error handling và actual backpressure. Với batch read thuần từ DB, **một truy vấn set-based** và projection có thể rẻ hơn gọi RPC từng item. Nếu cần call downstream, nên chọn **batch API của downstream** nếu thực sự hỗ trợ hiệu quả, hoặc dùng concurrency bound và bulkhead.

### Quy tắc quan trọng

- Giới hạn cả **số batch đang chạy** và **số item operations đồng thời**.
- Truyền remaining deadline tới downstream.
- Không reset retry budget riêng cho từng item nếu tổng tải cần trần.
- Dùng semaphore/bounded queue để tránh memory blow-up.
- Không giữ DB locks qua external calls kéo dài.
- Đo cost thực và điều chỉnh max concurrency theo saturation.

## 20. Batch query ở database: cơ hội tối ưu và bẫy

Batch đọc theo ID có thể trở thành:

```sql
SELECT id, status, updated_at
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND id IN (:id_list);
```

Đây là **SQL minh họa**, không phải câu dùng trực tiếp với mọi driver (binding danh sách thường có cú pháp riêng). Cần:

- Bind values an toàn; không nối trực tiếp chuỗi ID vào SQL.
- Bảo đảm tenant/predicate phân quyền trong query.
- Giới hạn số ID và kích thước danh sách để DB không có kế hoạch quá lớn.
- Đánh giá index và execution plan.
- Kết quả SQL **không mặc định theo thứ tự `id_list`**; map lại theo request IDs.
- Tải quan hệ theo batch để tránh N+1, không join nhiều bảng 1:N gây nhân dòng lớn.
- Kiểm soát read isolation/snapshot nếu consumer yêu cầu dữ liệu nhất quán cùng thời điểm.

### Tính nhất quán giữa các item

Một batch GET có thể đọc `ord_1` lúc 10:00:00 và `ord_2` lúc 10:00:01 nếu chia nhiều queries. Đây **không tự là một snapshot atomic**. Nếu consumer thực sự cần một snapshot logic, contract phải xác định cách sử dụng transaction isolation/read timestamp/version.

Ngược lại, một DB query duy nhất **không tự bảo đảm nhất quán xuyên nhiều microservices**. Không hứa một “ảnh chụp đồng thời” chỉ vì đã gộp các lời gọi vào một HTTP request.

## 21. Độ lớn response, pagination và streaming

Một batch có thể nhỏ ở input nhưng lớn ở output. Ví dụ 50 đơn, mỗi đơn chứa 100 line items và ảnh:

```text
50 parent orders
× 100 child items
= 5.000 child objects
+ nested shipping/payment metadata
```

Điều này làm tăng thời gian serialize, RAM, băng thông và ảnh hưởng timeouts.

### Thiết kế hợp lý

- **Field selection** cho các thuộc tính cần thiết.
- Giới hạn `expand` và các nested collections.
- Max response bytes hoặc max child item count, có semantics rõ khi vượt giới hạn.
- Pagination cho collection gốc và nested collection khi cần.
- Không trả dữ liệu blob nhị phân lớn inline nếu có endpoint tải file riêng.
- Nén response khi thích hợp nhưng đo CPU compression và latency.
- Với kết quả rất lớn, cân nhắc streaming hoặc async export **có framing và error protocol** được thiết kế rõ.

**Không nên âm thầm cắt bớt danh sách mà không trả metadata**. Nếu batch yêu cầu 50 IDs nhưng response chỉ chứa 30 và không nói 20 mục kia thế nào, client không thể phân biệt lỗi, bỏ qua, kết quả thiếu hay hết hạn.

## 22. Cache: batch có thể làm mất lợi ích của GET cache

Một GET tài nguyên đơn có thể dùng URI/ETag:

```http
GET /v1/orders/ord_1 HTTP/1.1
If-None-Match: "ord1-rev7"
```

Nếu representation chưa đổi và quyền hiện tại vẫn hợp lệ, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "ord1-rev7"
Cache-Control: private, max-age=30
```

Batch POST thường **không có cơ chế cache chung tự nhiên tương đương** theo từng order; cache key phải xét tập ID, order, field selection, tenant, quyền, phiên bản và freshness. Cùng 20 IDs nhưng thứ tự khác có thể tạo cache keys khác nhau nếu không chuẩn hóa.

### Các chiến lược

| Cách | Lợi ích | Đánh đổi |
|---|---|---|
| GET từng resource với ETag | Cache/validation độc lập | Nhiều HTTP calls |
| Batch GET custom với per-item ETag | Giữ khả năng conditional logic từng item nếu định nghĩa | Contract phức tạp hơn |
| Server-side cache từng ID | Batch handler vẫn tận dụng cache nội bộ | Phải tách theo tenant/quyền và invalidation |
| Whole-batch caching | Hit tốt khi tập ID lặp lại | Cardinality của tổ hợp ID rất lớn |
| BFF/materialized view cho dashboard | Trả dữ liệu sẵn theo use case | Độ trễ cập nhật và invalidation |
| Không cache dữ liệu riêng tư | Giảm nguy cơ rò rỉ | Tải backend tăng |

**Không dùng một cache key chỉ theo `/orders:batchGet`** cho response phụ thuộc body/credential. Với dữ liệu đơn hàng cá nhân, ví dụ `Cache-Control: private, no-store` là một lựa chọn giảm rủi ro; nếu cache nội bộ, phải có **scope/permission version** phù hợp và chính sách thu hồi quyền.

### Batch và conditional requests

Một `If-None-Match` của outer response không tự mô tả validator cho từng order. Nếu cần conditional batch read, phải định nghĩa rõ:

- Mỗi item có `etag` hay `resourceVersion`?
- Client gửi validators thế nào?
- Khi một item không đổi và item khác đổi, trả result ra sao?
- Cần kiểm tra quyền trước khi đáp ứng not-modified không?
- Outer ETag đại diện whole batch response được tính bằng cách nào?

Đôi khi **giữ nhiều GET đơn với HTTP/2 là lựa chọn đơn giản và đúng hơn**.

## 23. Fan-out, N+1 và BFF: batching ở đâu mới có ích?

Một endpoint `GET /dashboard` có thể tổng hợp:

```mermaid
flowchart TD
    C["Client"] --> B["Dashboard BFF"]
    B --> O["Orders service"]
    B --> P["Payments service"]
    B --> S["Shipping service"]
    O --> DB[("Orders DB")]
    P --> PS[("Payments DB")]
    S --> SP[("Shipping DB")]
```

Một BFF có thể giảm số request từ frontend, giúp server tự điều phối/caching. Nhưng **nếu BFF gọi 30 orders × 3 services = 90 RPC**, bottleneck chỉ chuyển từ client sang backend.

### Biện pháp

1. **Batch downstream API** nếu service thực sự cung cấp phương thức tập hiệu quả.
2. **Bounded concurrency** và per-service circuit breaker.
3. **Timeout/deadline** truyền xuyên các service.
4. **Bulkhead** để shipping chậm không làm chết mọi dashboard.
5. **Field projection** và read model tránh gọi dịch vụ không cần.
6. **Partial degradation** nếu use case cho phép: trả đơn nhưng trạng thái vận chuyển tạm thiếu với metadata rõ.
7. **Cache theo resource/tenant** khi hợp lệ.
8. **Quan sát fan-out factor** và downstream attempts per root request.

**Gộp ở edge nhưng không giới hạn bên trong là tạo “single large request” có thể làm system overload và khó debug hơn.**

## 24. Batching không phải cơ chế chống rate limit

Một số consumer muốn gộp request để “đỡ bị 429”. Nhưng nếu mỗi batch chứa 100 thao tác nặng, API cần tính quota theo **chi phí thực**, không cho phép lách giới hạn qua envelope.

Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 15

{
  "type":"https://api.example.test/problems/work-budget-exceeded",
  "title":"Work budget exceeded",
  "status":429,
  "code":"WORK_BUDGET_EXCEEDED"
}
```

Ở đây `429` nói caller vượt quota công việc, khác `422 QUERY_COMPLEXITY_LIMIT_EXCEEDED` khi một batch **bản thân vượt chính sách kích thước/chi phí vĩnh viễn**.

Không nên yêu cầu client đợi 15 giây rồi gửi lại **nguyên batch vốn vượt max items**; lỗi cấu trúc cần **chia nhỏ hoặc giảm độ phức tạp**, không phải chờ.

### Tải cộng dồn

Một batch 50 items không tiêu thụ 1 unit chỉ vì là một HTTP request. Hệ thống có thể cân bằng khuyến khích batch và fairness bằng cách:

```text
cost(batch) = fixed_request_overhead
            + sum(item_cost)
            + aggregation_cost
            + expected_downstream_cost
```

Công thức là mô hình, không phải chuẩn. Nếu có các operation có ảnh hưởng tài chính hoặc downstream capacity cố định, cần quota theo **loại nghiệp vụ** ngoài điểm chi phí.

## 25. Khi batch cần asynchronous job

Một yêu cầu cập nhật 10.000 đơn hoặc xuất 2 triệu bản ghi **không phù hợp** với việc nâng `maxBatchSize` lên rất lớn rồi giữ kết nối HTTP nhiều phút.

Một thiết kế thay thế:

```http
POST /v1/order-bulk-jobs HTTP/1.1
Content-Type: application/json
Authorization: Bearer <token>
Idempotency-Key: bulk-job-2026-11-27-a

{
  "operation":"cancel",
  "items":[{"operationId":"cancel-ord-1","orderId":"ord_1"}],
  "mode":"PARTIAL",
  "notifyOnCompletion":true
}
```

Khi tạo job resource:

```http
HTTP/1.1 201 Created
Location: /v1/order-bulk-jobs/job_742
Content-Type: application/json

{
  "id":"job_742",
  "status":"queued",
  "statusUrl":"/v1/order-bulk-jobs/job_742"
}
```

Khi chỉ chấp nhận xử lý chưa có resource theo thiết kế, `202 Accepted` cũng có thể phù hợp. Contract cần cho client biết nơi theo dõi.

### Vòng đời job

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> COMPLETED
    RUNNING --> PARTIALLY_COMPLETED
    RUNNING --> FAILED
    QUEUED --> CANCELLED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> PARTIALLY_COMPLETED
```

Đây là state machine minh họa, không có nghĩa **cancellation rollback các item đã commit**. Với partial operation, trạng thái cuối cần phản ánh sự thật, ví dụ `PARTIALLY_COMPLETED` cùng kết quả từng item.

### Job cũng cần giới hạn

- Max item count/job và total item bytes.
- Quota số jobs đang chạy per tenant.
- Worker pool concurrency, resource budgets, deadlines.
- Idempotency job creation và per-item business effects.
- Permissions cho job status và artifact download.
- Result retention/expiry và audit.
- Webhook notification nếu hỗ trợ, kèm event ID ổn định và signature.
- Endpoint tải kết quả phân trang hoặc file khi output quá lớn.

**Async không tự làm công việc ít tốn tài nguyên hơn; nó giúp điều tiết lịch thực thi và tách tuổi thọ công việc khỏi một HTTP request ngắn.**

## 26. Chọn batch size: không chỉ tối đa hóa throughput

Một batch quá nhỏ không tiết kiệm overhead đáng kể. Batch quá lớn dễ gây:

- Tăng p99 latency và tail stragglers.
- Phình RAM/response buffer và thời gian GC.
- Cạnh tranh DB locks, connection và worker.
- Timeout và phải retry một response lớn.
- Failures khó đối soát; nhiều item chưa xác định khi kết nối mất.
- Khó cô lập caller/tenant gây tải bất thường.

### Phép thử theo kích thước

Thử các kích thước như `1, 5, 10, 25, 50` items và đo:

| Chỉ số | Để đánh giá |
|---|---|
| Median/p95/p99 latency | UX và tail latency |
| Throughput items/s | Hiệu quả thực tế |
| HTTP requests/s | Giảm overhead hay không |
| Downstream calls/item | Có giảm N+1 không |
| DB rows examined và lock wait | Chi phí truy vấn |
| CPU/heap/response bytes | Resource usage |
| Per-item failure rate | Tác động của partial errors |
| Timeout/retry rate | Độ tin cậy |
| Authorization denials | Phân quyền đúng |
| Cache hit rate | Có mất lợi ích cache không |
| 429/503 và queue wait | Saturation/fairness |

**Batch size tối ưu phụ thuộc workload**. Có thể có default nhỏ hơn max, để client điều chỉnh theo kết quả đo trong phạm vi công bố. Đừng tăng max batch size mà không đo cả p99 và độ ổn định lúc downstream suy giảm.

## 27. An toàn giao thức: GET với nhiều IDs, POST batch read và cache

Batch read mang tính **đọc** nhưng đôi khi được triển khai qua `POST` vì danh sách IDs dài. Điều này có những hệ quả:

- Theo HTTP, **GET là safe và idempotent**; `POST` không có hai tính chất ấy **theo method mặc định**, dù handler được thiết kế read-only.
- Một số intermediary/SDK chỉ tự retry hoặc cache GET theo policy; batch read POST cần quy ước rõ.
- Không nên đặt nội dung quá dài trong query string của GET; server/gateway có thể trả `414 URI Too Long`.
- POST batch read không tự có URL dễ chia sẻ và cached conditional GET tương đương.
- Phải bảo đảm POST read-only **không có side effect nghiệp vụ** như thay trạng thái đơn vì chỉ muốn thống kê usage.
- CORS preflight và security policy của browser có thể khác do method/header/body.

### Ví dụ các lựa chọn

```http
GET /v1/orders?ids=ord_1,ord_2,ord_3 HTTP/1.1
Accept: application/json
```

hoặc:

```http
POST /v1/orders:batchGet HTTP/1.1
Content-Type: application/json

{"ids":["ord_1","ord_2","ord_3"]}
```

Cả hai đều có thể là API hợp lệ. Cần chọn theo số IDs, cacheability, tooling, URI length, auth và failure contract. **Không nên dùng POST chỉ để “né” giới hạn URL và sau đó bỏ qua mọi rủi ro tải, cache và idempotency**.

## 28. Composite: phụ thuộc giữa subrequests làm lỗi phức tạp hơn

Một composite workflow có thể:

1. Tạo khách hàng.
2. Tạo đơn cho khách hàng mới.
3. Gửi thông báo.

Nếu client gửi một JSON chứa ba subrequests với dependencies, server phải quyết định:

- Chạy tuần tự hay song song?
- Dữ liệu từ bước A được dùng bởi bước B theo kiểu nào?
- Nếu A thành công, B thất bại, C có chạy không?
- Nếu toàn composite timeout, trạng thái từng bước được tra cứu ở đâu?
- Có rollback một khách hàng đã tạo khi bước sau lỗi không?
- Authz ở từng bước có dựa vào tài nguyên vừa tạo không?
- Lặp lại composite với cùng idempotency key có bảo đảm không sinh thêm customer/order?

Một **workflow có state machine/job resource** thường rõ ràng hơn **JSON chứa các HTTP request tùy ý**, nhất là khi các bước có side effects. Batching là để giảm round trips, không phải thay thế một mô hình transaction/saga được định nghĩa.

### Anti-pattern: generic HTTP tunnel

```json
{
  "requests": [
    {"method":"POST","path":"/admin/refunds","body":{"amount":100000}},
    {"method":"DELETE","path":"/v1/users/u17"}
  ]
}
```

Cho client tự chọn path/method tùy ý bên trong batch có thể trở thành **bypass authorization, SSRF nội bộ, request smuggling hoặc lỗ hổng routing** nếu không enforce cùng policy như các endpoint thật. Nếu không có nhu cầu sản phẩm rõ, ưu tiên **operation-specific batch API** với schema và allowlist.

## 29. Bảo mật và quyền riêng tư của batch

Ngoài phân quyền từng item, batching có các rủi ro riêng:

- **Enumeration:** đoán hàng trăm IDs trong một call, xem cái nào tồn tại.
- **Cross-tenant data leak:** batch query không thêm tenant filter.
- **Mass assignment:** bulk PATCH cho phép sửa field hệ thống/ownership.
- **Mixed-identity execution:** server nhận danh sách nhiều tenant nhưng dùng một service token rộng.
- **Cache poisoning/leak:** key không gắn body/query scope/permission.
- **Payload abuse:** nested JSON cực sâu, hàng nghìn IDs, regex/filter quá phức tạp.
- **Amplified downstream workload:** một request làm 100 RPC hoặc 100 database transactions.
- **Error side channel:** per-item error nói tài nguyên ngoài quyền là `shipped` thay vì che existence.
- **PII/logging:** ghi toàn bộ danh sách order/customer IDs vào log không có retention.
- **Webhook/job access:** batch result URI có thể bị đoán nếu chỉ dựa vào batchId.

### Kiểm soát

1. Authenticate và kiểm tra quyền gọi batch envelope.
2. Authorize **mỗi resource và mỗi action** trong đúng tenant.
3. Validate per-item schema/field allowlist và aggregate limits.
4. Áp rate/weighted quota/concurrency per caller/tenant.
5. Giảm thông tin lỗi cho đối tượng không được phép.
6. Tách cache theo quyền, tenant và representation.
7. Xử lý idempotency và concurrency đúng domain.
8. Không log token, PII hoặc raw body cần bảo mật.
9. Giới hạn job/artifact result access và thời gian lưu.
10. Kiểm tra proxy/intermediary và authorization của subrequests nếu có.

**Một batch có một token không có nghĩa token đó được phép với mọi tài nguyên trong batch.**

## 30. Luồng quyết định trước khi xử lý batch

```mermaid
flowchart TD
    A["Nhận batch request"] --> B{"Body/format/size hợp lệ?"}
    B -->|Không| C["400 / 413 với Problem Details"]
    B -->|Có| D["Xác thực actor, kiểm tra batch permission"]
    D --> E{"Rate/cost/concurrency budget còn?"}
    E -->|Không| F["429 / 503 / policy error"]
    E -->|Có| G["Validate item IDs, paths, duplicates"]
    G --> H{"Mode ATOMIC hay PARTIAL?"}
    H -->|ATOMIC| I["Kiểm tra toàn batch + transaction boundary"]
    H -->|PARTIAL| J["Giới hạn concurrency, xử lý item độc lập"]
    I --> K{"Tất cả có thể commit?"}
    K -->|Không| L["Rollback; lỗi batch theo contract"]
    K -->|Có| M["Commit + kết quả"]
    J --> N["Per-item outcome + idempotency"]
    M --> O["Trả response / lưu batch status"]
    N --> O
```

Đây là quy trình khái niệm. Thứ tự kiểm tra tính khả thi và quyền cần được thực thi **không tiết lộ thông tin**. Với atomic batch, không được tạo side effects trước khi bảo đảm transaction/compensation policy; với partial batch, cần lưu kết quả an toàn để đối soát sau timeout.

## 31. Ví dụ TypeScript: giới hạn chi phí trước khi chạy

```typescript
type BatchReadItem = {
  requestId: string;
  orderId: string;
  expand?: Array<"items" | "shipments">;
};

type BatchReadRequest = {
  items: BatchReadItem[];
};

const POLICY = {
  maxItems: 50,
  maxExpandRelations: 1,
  maxEstimatedCost: 200,
  maxConcurrency: 8
} as const;

function estimateCost(items: BatchReadItem[]): number {
  let cost = 5; // Fixed request overhead, chỉ minh họa.
  for (const item of items) {
    cost += 1;
    if ((item.expand ?? []).length > POLICY.maxExpandRelations) {
      throw queryError("EXPAND_LIMIT_EXCEEDED");
    }
    for (const field of item.expand ?? []) {
      cost += field === "items" ? 3 : 5;
    }
  }
  return cost;
}

function validateBatch(req: BatchReadRequest) {
  if (!Array.isArray(req.items) ||
      req.items.length < 1 ||
      req.items.length > POLICY.maxItems) {
    throw queryError("BATCH_SIZE_LIMIT_EXCEEDED");
  }

  const requestIds = new Set(req.items.map(x => x.requestId));
  if (requestIds.size !== req.items.length) {
    throw queryError("DUPLICATE_REQUEST_ID");
  }

  for (const item of req.items) {
    validateOrderId(item.orderId);
    validateAllowedExpand(item.expand ?? []);
  }

  const cost = estimateCost(req.items);
  if (cost > POLICY.maxEstimatedCost) {
    throw queryError("BATCH_COST_LIMIT_EXCEEDED");
  }

  return { cost };
}

async function batchRead(actor: Actor, req: BatchReadRequest) {
  authenticateAndAuthorizeBatch(actor, "orders.batchRead");
  const { cost } = validateBatch(req);
  await chargeCallerWorkBudget(actor, cost);

  // Cần limit request bytes và deadline ở middleware/gateway.
  // Scoped query phải áp quyền tài nguyên cho mỗi order.
  const orders = await loadVisibleOrdersSetBased(actor, req.items);

  return mapResultsInInputOrder(req.items, orders, actor);
}
```

Đây là **pseudocode**; còn thiếu helpers, transaction/DB adapter, cancellation và actual response serialization. Điểm chính:

- Không để request tiến sâu xuống DB nếu vượt hard limit hoặc cost budget.
- `chargeCallerWorkBudget` cần atomic/admission behavior phù hợp để hai requests song song không vượt quota.
- `loadVisibleOrdersSetBased` phải gắn tenant/quyền ở truy vấn.
- Đầu ra phải map đúng theo `requestId` và tôn trọng projection/field auth.
- Không dùng `maxConcurrency: 8` thành lời hứa rằng DB tự chỉ chạy 8 queries; chính sách tầng thực thi phải được enforce.
- Các ngưỡng có thể cần khác nhau theo endpoint, tenant class và dạng operation.

## 32. Observability: request count không bằng work count

Khi chuyển từ 40 GET sang 1 batch POST, **request count giảm 40 lần** trong ví dụ. Nhưng nếu lượng DB work giữ nguyên, dashboard chỉ theo dõi HTTP requests có thể báo “đã tối ưu 97,5%” trong khi database không giảm tải.

### Chỉ số nên đo

| Chỉ số | Ý nghĩa |
|---|---|
| `batch_requests_total` | Số HTTP batch requests |
| `batch_items_received_total` | Số item đầu vào |
| `batch_items_unique_total` | Số item duy nhất sau dedupe (nếu áp dụng) |
| `batch_items_succeeded_total` | Số item được xử lý thành công |
| `batch_items_failed_total` | Số item thất bại có kết quả |
| `batch_items_unknown_total` | Item chưa biết outcome |
| `batch_size_histogram` | Phân phối kích thước batch |
| `batch_estimated_cost` | Chi phí ước lượng tại admission |
| `batch_execution_ms` | p50/p95/p99 latency |
| `batch_response_bytes` | Kích thước output |
| `downstream_calls_per_batch` | Có fan-out/N+1 không |
| `db_rows_examined_per_batch` | Khối lượng scan |
| `batch_partial_success_ratio` | Tỷ lệ có kết quả hỗn hợp |
| `batch_timeout_total` | Số batch vượt deadline |
| `batch_retry_total` | Số attempts sau retry |
| `work_budget_rejected_total` | Quota bị chặn |
| `bulk_jobs_queued/running` | Backlog async |
| `idempotency_replay_total` | Số yêu cầu được đối soát/replay |

Tên metric là **ví dụ**, không phải quy định chuẩn. Tránh dùng raw `orderId`, `requestId`, `Idempotency-Key`, tenant ID duy nhất hoặc body nhạy cảm làm **metric labels**. Thay vào đó dùng nhóm kích thước, endpoint, loại operation và error code cardinality thấp.

### Đo cả chi phí và trải nghiệm

Một batch có thể tăng throughput items/s nhưng giảm thời gian phản hồi cho *item đầu tiên* vì chờ hết 40 item. Với UI, cần đo cả **time-to-first-useful-data** nếu có ý nghĩa, không chỉ tổng response latency.

## 33. Kiểm thử contract và failure injection

### Ma trận test

| Tình huống | Kỳ vọng |
|---|---|
| Batch 1 item | Semantics nhất quán với endpoint đơn |
| Batch đúng max size | Xử lý trong budget |
| Batch vượt max size | Lỗi envelope rõ; không chạy downstream |
| Body vượt byte cap | `413`, không parse/allocate vượt mức |
| Item trùng | Theo policy reject/dedupe, mapping đúng |
| `requestId` trùng | Từ chối nếu contract yêu cầu unique |
| Mọi item hợp lệ | Đầy đủ results và summary |
| Một ID không tồn tại | Per-item 404 hoặc policy phù hợp |
| Một ID không có quyền | Không rò tồn tại, tenant hoặc field |
| Item không parse được | Lỗi item hoặc toàn batch theo schema policy |
| Atomic batch có một item invalid | Rollback tất cả, committed=false thật |
| Partial batch có một item invalid | Item hợp lệ vẫn có thể thành công |
| DB race đổi trạng thái trước commit | Không vi phạm invariant |
| Client timeout sau một số item commit | Đối soát được theo batch/operation ID |
| Retry cùng Idempotency-Key | Không nhân business effects |
| Retry cùng key khác payload | Conflict rõ, không xử lý lại |
| Hai batch khác key cùng resource/action | Domain unique/state ngăn double effect |
| Batching gọi downstream 50 item | Concurrency cap không bị vượt |
| Một item downstream chậm | Deadline/cancellation/partial outcomes phù hợp |
| `429 Retry-After` | Client không retry nóng hoặc chia nhỏ để lách quota |
| `503` sau một phần external work | Không đoán FAILED, có UNKNOWN/reconcile |
| Resource dùng ETag đã cũ | Precondition theo item/outer policy |
| Cursor/cache khác tenant | Không lấy dữ liệu ngoài quyền |
| Job async hoàn thành một phần | Status + results đúng và có retention |
| Cache hit trên resource đơn | So sánh hiệu quả với batch |
| HTTP/2 GET song song | Có benchmark thực tế, không giả định batch thắng |
| Request nhiều nested fields | Cost model/output cap bảo vệ |
| Authorization service timeout | Không tự allow cả batch |

### Fault injection có chủ đích

1. Mất response sau khi 20/30 item đã commit.
2. Crash trước khi ghi per-item outcome.
3. Crash sau DB commit nhưng trước khi publish outbox.
4. Downstream timeout khi một item có side effect chưa rõ.
5. Rate limit kích hoạt khi 100 batch cùng đến.
6. Một tenant gửi batch cực lớn trong khi tenant khác có request nhỏ.
7. Lỗi serialization ở item cuối sau 49 item đã xử lý.
8. DB đổi query plan khiến cost thực vượt estimate.
9. Quyền actor bị thu hồi giữa các items.
10. Retry sau khi batch idempotency TTL hết.

Đo **số business effects thật, thời gian hoàn thành, quota, downstream calls, bản ghi lỗi và khả năng đối soát**. Không chỉ kiểm tra rằng outer HTTP status là `200`.

## 34. Các anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách thay |
|---|---|---|
| Coi 1 batch = 1 work unit | Client bypass quota | Weighted cost/quota theo item |
| Giới hạn 10.000 IDs chỉ vì muốn ít requests | Timeouts, memory, DB overload | Small batches hoặc async jobs |
| `Promise.all` trên mọi item | Burst tới downstream | Bounded concurrency |
| Trả `200` rồi bỏ qua per-item status | Client tưởng toàn bộ thành công | Kết quả từng item, tổng hợp rõ |
| Trả `500` nếu một item lỗi | Che các item thành công, retry toàn batch nguy hiểm | Partial contract hoặc atomic rollback thật |
| Hứa atomic khi gọi nhiều PSPs | Không rollback được side effects | Domain saga/reconciliation hoặc partial |
| Gộp chỉ để né 429 | Vẫn tốn capacity | Work-budget và fairness |
| Dedupe chỉ theo payload | Gộp nhầm thao tác hợp lệ | Business operation ID |
| Mỗi retry sinh ID mới | Double effects | Idempotency stable keys |
| Chỉ kiểm tra quyền một lần ở đầu endpoint batch | Rò cross-tenant objects | Per-item/field authorization |
| Trả kết quả theo thứ tự DB ngẫu nhiên | Client map sai IDs | Mapping theo requestId |
| Tự bỏ IDs trùng không báo | Mất correlation | Policy duplicate rõ |
| Không kiểm soát response bytes | OOM/timeout | Output cap/field selection |
| Dùng whole-batch cache key theo path | Rò data/body mismatch | Scoped cache hoặc không cache |
| BFF đổi 40 GET thành 120 RPC | Fan-out ẩn | Batch data access, read model, metrics |
| Không phân biệt `FAILED` và `UNKNOWN` | Retry external action trùng | Reconciliation |
| Mọi item luôn phải chờ item chậm nhất | UX p99 kém | Chia batch, streaming/job hoặc partial |
| Dùng composite như HTTP proxy tùy ý | Bypass auth/routing | Operation-specific allowlist |
| Không test HTTP/2 GET riêng | Chọn batching sai bottleneck | Benchmark các phương án |

## 35. Bài tập tình huống

Giả sử một API đơn hàng có: batch read tối đa 50 IDs, batch mutation giới hạn 20 operations; cost budget 200 units, request bytes giới hạn 64 KiB; partial batch trả `200` với `results[]` theo `requestId`, atomic batch rollback bằng transaction cùng database; authz per-order và quota per-tenant. Các con số chỉ dành cho bài tập.

**Câu 1.** Một màn hình gọi 40 GET tuần tự. Đội frontend đề xuất batch. Trước khi làm, cần đo những gì để chắc batch cải thiện trải nghiệm?

**Câu 2.** Một batch 50 IDs làm server gọi đồng thời 50 RPC tới shipping service. Vì sao 1 HTTP request vẫn có thể gây quá tải?

**Câu 3.** Client nhận outer `200 OK`, nhưng `results[]` có 3 item `404`. Có thể thông báo “tất cả thành công” không?

**Câu 4.** Một bulk cancel gồm 20 đơn; một đơn đã shipped. Khi nào toàn bộ batch phải rollback, khi nào có thể partial success?

**Câu 5.** API hứa atomic nhưng mỗi item gọi một hệ thống PSP độc lập. Có thể bảo đảm rollback tất cả chỉ bằng database transaction của order service không?

**Câu 6.** Hai request IDs khác nhau cùng chỉ `ord_1` trong batch read. Có được chỉ trả một entry cho `ord_1` không?

**Câu 7.** Một batch chứa `ord_tenant_A` và `ord_tenant_B`, token thuộc tenant A. Chỉ kiểm tra `orders:read` có đủ không?

**Câu 8.** Client batch hủy 10 đơn, response mất sau khi 7 đơn đã hủy. Client nên retry ra sao nếu hệ thống có Idempotency-Key và per-item operation IDs?

**Câu 9.** API dùng `GET /orders?ids=...` nhưng URI quá dài, gateway trả `414`. Có những lựa chọn nào ngoài việc tăng giới hạn URI vô hạn?

**Câu 10.** Batch 50 IDs nhưng mỗi đơn expand 1.000 line items. Giới hạn 50 IDs có đủ bảo vệ không?

**Câu 11.** HTTP/2 cho phép nhiều GET đồng thời và cache theo ID đang có hit rate 90%. Có chắc batch POST tốt hơn không?

**Câu 12.** Một batch có 1 item lỗi validation, 19 item thành công. Đội backend muốn trả `500` để “báo có lỗi”. Hậu quả gì?

**Câu 13.** Tại sao `207 Multi-Status` không tự làm một JSON batch trở nên chuẩn và dễ xử lý cho mọi client?

**Câu 14.** Một tenant gửi 100 batch × 50 read items trong phút, quota chỉ đếm 100 HTTP requests. Rủi ro gì?

**Câu 15.** Một query batch trả order hiện tại khác thời điểm giữa hai item. Có phải vi phạm hợp đồng read batch mặc định không?

**Câu 16.** 10.000 đơn cần được cập nhật trong 30 phút. Tăng batch size 10.000 và giữ một HTTP request là lựa chọn tốt không?

**Câu 17.** Server đã xử lý thành công refund ở PSP nhưng mất response. Item nên là `FAILED` hay `UNKNOWN` khi chưa đối soát?

**Câu 18.** BFF giảm 30 HTTP calls từ browser thành một request, nhưng vẫn gọi 90 RPC nội bộ. Nên cải thiện ở đâu?

**Câu 19.** Consumer cần cập nhật một phần danh sách ngay khi item đầu tiên trả về. Một batch response chờ đủ 40 item có thể gây ảnh hưởng gì?

**Câu 20.** Trong benchmark, requests/s giảm 90%, items/s không đổi, DB CPU tăng 25% và p99 tăng. Có thể kết luận tối ưu đã thành công chỉ từ requests/s không?

### Đáp án và giải thích

1. Đo **round-trip, GET nối tiếp/song song, cache hit, HTTP version, p95/p99, backend work và time-to-first-data**. Không chỉ đếm requests.
2. Vì batch tạo **fan-out 50 RPC**; cần bounded concurrency, rate/work budget và có thể batch downstream.
3. **Không.** Outer `200` chỉ là batch envelope được xử lý theo contract; UI phải đọc từng item result.
4. **Atomic** khi nghiệp vụ cam kết all-or-nothing trong một transaction khả thi. **Partial** khi các đơn có thể xử lý độc lập và client chấp nhận kết quả từng item.
5. **Không.** DB transaction trong order service không rollback PSP độc lập; phải thiết kế partial/saga/reconciliation hoặc giới hạn atomicity.
6. **Chỉ nếu contract cho phép dedupe và vẫn giữ mapping cho cả hai request IDs**. Nếu không, reject duplicates hoặc trả đầy đủ entries.
7. **Không.** Phải kiểm tra quyền theo tenant, owner/assignment và field trên **từng order**.
8. Retry **cùng batch key/fingerprint** để replay/đối soát; nếu retry subset, giữ **per-item business operation IDs** theo hợp đồng; không coi timeout là tất cả thất bại.
9. Dùng **POST batch read có schema rõ**, chia thành nhiều GET nhỏ, hoặc thiết kế endpoint chuyên biệt; vẫn giữ giới hạn chi phí và cân nhắc cache.
10. **Không.** Cần nested row cap, response bytes, expand depth, cost budget, deadline.
11. **Không chắc.** Cache GET/HTTP2 multiplexing có thể tốt hơn; benchmark với traffic và cache thực tế.
12. Dễ khiến client retry toàn batch và **lặp các hiệu ứng đã thành công**; trả per-item failures trong envelope hoặc rollback atomic thật.
13. `207` có nguồn gốc/semantics WebDAV; **representation JSON custom vẫn cần schema và client agreement**.
14. Caller có thể tiêu thụ **5.000 item operations** dù quota chỉ thấy 100 requests; cần weighted work budget.
15. **Không nhất thiết.** Batch read không mặc định bảo đảm snapshot xuyên nhiều queries/services; contract phải định nghĩa nếu cần.
16. **Không.** Dùng **async bulk job** với quota, progress, retry, item outcomes và quyền truy cập.
17. **UNKNOWN** tới khi có bằng chứng từ PSP; không retry refund bằng operation mới mù quáng.
18. Đo downstream fan-out, dùng **set-based batch queries, service batch calls, cache/read model, bounded concurrency**, không chỉ giảm calls từ frontend.
19. Tăng **time-to-first-useful-data** và khiến straggler giữ toàn batch; cân nhắc chia nhóm hoặc streaming có protocol rõ.
20. **Không.** Số HTTP giảm nhưng chi phí DB và p99 xấu đi; hiệu quả phải đo **items throughput, cost và SLO**, không một metric.

## 36. Checklist thiết kế batch API an toàn

- [ ] Đã xác định bottleneck là round-trip, request overhead, cache, N+1 hay backend CPU/IO.
- [ ] Đã so sánh **nhiều GET song song có giới hạn / HTTP/2 / batch / BFF / async job**.
- [ ] Phân biệt rõ **batch read**, **bulk mutation** và **composite workflow**.
- [ ] Đã công bố **atomic hoặc partial**; không suy semantics từ chữ batch.
- [ ] Lỗi envelope phân biệt với **per-item results** và status/code ổn định.
- [ ] Kết quả map được về từng input nhờ `requestId`/resource ID và quy tắc ordering/duplicates.
- [ ] Có hard limits: số items, request bytes, ID size, nested depth, response bytes.
- [ ] Có **cost-based quota** theo item/expand/downstream, không chỉ request count.
- [ ] Có concurrency bounds cho từng batch và tổng batch/job đang chạy.
- [ ] Có end-to-end deadline, cancellation, resource caps và bảo vệ downstream.
- [ ] Batch query set-based khi phù hợp; tránh N+1 và fan-out không giới hạn.
- [ ] Phân quyền **từng item**, từng field, đúng tenant/ownership; không rò existence.
- [ ] Quy tắc duplicate input và idempotency per-batch/per-item được xác định.
- [ ] Retry, timeout và `UNKNOWN` không tạo lại external business effect.
- [ ] Atomic batch dùng transaction thật trong ranh giới có thể chứng minh; partial có kết quả rõ.
- [ ] Với khối lượng lớn, dùng async job và kết quả/retention/quota phù hợp.
- [ ] Caching per-resource/ETag/conditional requests không bị bỏ quên khi gộp.
- [ ] Cache body/tenant/permission được cô lập; không dùng path-only cache key.
- [ ] `429`/`503` và `Retry-After` được phân biệt khỏi lỗi batch vượt policy vĩnh viễn.
- [ ] Composite request nếu có chỉ cho các suboperations theo allowlist và không bypass auth.
- [ ] Đã benchmark p50/p95/p99, items/s, DB cost, downstream calls, cache hit và response bytes.
- [ ] Có test partial, atomic rollback, duplicates, unauthorized items, concurrent changes và crash/timeouts.
- [ ] Có tài liệu tương thích khi đổi max size, response schema, error codes hoặc mode.

**Kết luận:** Gộp request có thể giảm network overhead và đơn giản hóa một số luồng tích hợp, nhưng **giảm số HTTP request không đồng nghĩa giảm tải hoặc giảm lỗi**. Một batch tốt cần giới hạn **số phần tử, tổng chi phí, mức đồng thời và dung lượng kết quả**, đồng thời công bố rõ **lỗi toàn request với lỗi từng item, partial success với atomicity, retry và idempotency**. Hãy đo đúng bottleneck, bảo vệ phân quyền trên từng tài nguyên, tận dụng cache/HTTP multiplexing khi phù hợp và chuyển công việc lớn sang job bất đồng bộ. Khi đó batching mới cải thiện trải nghiệm mà vẫn duy trì tính đúng, khả năng vận hành và độ tin cậy của hợp đồng API.
