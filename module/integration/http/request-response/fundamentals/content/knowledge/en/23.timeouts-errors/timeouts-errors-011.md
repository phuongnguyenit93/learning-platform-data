# Thăm dò định kỳ (polling), long polling và giới hạn yêu cầu chờ lâu

Một ứng dụng gửi yêu cầu xuất báo cáo và nhận `202 Accepted` cùng mã công việc `job-874`. Trong khi worker đang chạy, giao diện cần trả lời câu hỏi **“Báo cáo đã xong chưa?”**. Nếu cứ gọi `GET /jobs/job-874` mỗi 200 mili giây, hàng nghìn người dùng có thể tạo lưu lượng thăm dò lớn dù trạng thái hầu như không đổi. Nếu giữ một HTTP request mở trong hai phút để chờ cập nhật, proxy hoặc HTTP client có thể hết hạn và ngắt kết nối. **Thăm dò định kỳ (*polling*)** và **long polling** giải quyết bài toán theo hai cách khác nhau, mỗi cách có giới hạn thời gian, tài nguyên và ngữ nghĩa riêng.

Bài thuộc chương **Thời gian và lỗi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Từ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, ta sẽ tìm hiểu cách thiết kế API xem trạng thái, chờ thay đổi một cách có giới hạn, phân biệt timeout của caller với HTTP `408`/`504`, xử lý cache/`ETag`/`Retry-After`, tránh mất cập nhật và giảm tải server. Bài có ví dụ Java 17, JavaScript Fetch, `curl`, NGINX, tracing và bài tập thực hành.

## 1. Bài toán: client cần biết trạng thái thay đổi theo thời gian

Giả sử API nhận một công việc tạo báo cáo:

```http
POST /report-jobs HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"reportType":"annual-transactions","year":2026}
```

Server trả lời:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /report-jobs/job-874
Cache-Control: no-store

{"jobId":"job-874","state":"QUEUED"}
```

**`202 Accepted` không xác nhận công việc đã hoàn tất.** Client cần theo dõi một resource trạng thái, chẳng hạn:

```http
GET /report-jobs/job-874 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "jobId":"job-874",
  "state":"RUNNING",
  "progress":{"percent":42},
  "version":7
}
```

Một `GET` trả `200 OK` nghĩa **lời gọi lấy trạng thái thành công**, không có nghĩa **job đã thành công**; trường `state` vẫn đang là `RUNNING`.

Cần phân biệt ba vòng đời:

- **HTTP request lifetime:** từ lúc gửi GET đến khi đọc xong response.
- **Observation lifetime:** khoảng thời gian UI còn muốn theo dõi job.
- **Job lifetime:** thời gian backend xử lý cho đến trạng thái cuối như `SUCCEEDED`, `FAILED` hoặc `CANCELLED`.

Ba khoảng thời gian này có thể khác nhau hoàn toàn. Đóng tab hoặc hủy một GET thăm dò **không tự hủy job**.

## 2. Polling định kỳ: hỏi, nhận câu trả lời ngay, đợi rồi hỏi tiếp

**Polling định kỳ** là mô hình trong đó client gọi endpoint status theo lịch:

```text
Client                          Server
  │── GET /jobs/874 ────────────>│
  │<── 200 RUNNING ──────────────│
  │       đợi 3 giây             │
  │── GET /jobs/874 ────────────>│
  │<── 200 RUNNING ──────────────│
  │       đợi 3 giây             │
  │── GET /jobs/874 ────────────>│
  │<── 200 SUCCEEDED ────────────│
```

Đặc điểm:

1. Mỗi GET thông thường trả response **ngay sau khi đọc trạng thái hiện tại**.
2. Client quyết định **khoảng nghỉ** giữa các lần gọi; có thể kết hợp hint từ server.
3. HTTP exchange là những request ngắn, không giữ nhiều pending request trên server.
4. Nếu trạng thái không đổi, vẫn có request mới tiêu tốn network, auth, gateway, log và công sức đọc trạng thái.
5. Nếu không có cơ chế cache/conditional request, nhiều response có thể lặp lại cùng JSON.

### Ví dụ tính tải thăm dò

Giả sử có **10.000 client** cùng theo dõi, mỗi client gọi GET status **2 giây/lần** khi ổn định:

\[
\text{Request rate trung bình} \approx \frac{10\,000}{2}=5\,000\ \text{requests/giây}
\]

Đây là ước lượng đơn giản, **không kể** retry, client đồng bộ thời điểm, backoff, CDN/cache hay nhiều màn hình cùng mở. Nếu giảm chu kỳ còn 0,2 giây, số request trung bình tăng khoảng **10 lần** thành **50.000 request/giây**.

**Không chọn interval chỉ theo “UI cần nhanh”** mà bỏ qua số người theo dõi, tốc độ thay đổi dữ liệu, chi phí đọc DB và giới hạn của gateway.

## 3. Long polling: server đợi **một thay đổi** trước khi trả response

**Long polling** cũng dùng HTTP request thông thường, thường là GET, nhưng **server không trả ngay khi chưa có cập nhật**. Server giữ request pending trong một **khoảng chờ giới hạn**. Khi trạng thái mới xuất hiện hoặc hết khoảng chờ, server trả **một HTTP response hoàn chỉnh**; client sau đó có thể gửi request tiếp theo.

Ví dụ client đã biết version 7:

```http
GET /report-jobs/job-874/changes?afterVersion=7&waitMs=15000 HTTP/1.1
Host: api.example.test
Accept: application/json
Cache-Control: no-cache
```

Nếu sau 4 giây có trạng thái version 8:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "jobId":"job-874",
  "state":"RUNNING",
  "version":8,
  "progress":{"percent":63}
}
```

Nếu **không có thay đổi trước 15 giây**, API minh họa có thể trả:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store
```

Trong contract này:

- `200` + body là **có trạng thái mới**.
- `204` là **chờ hết khoảng được phép nhưng không có trạng thái mới**; không phải job đã xong.
- Sau cả hai trường hợp, client có thể gửi **long-poll GET tiếp theo** cùng cursor/version đã xác nhận.
- Hết `waitMs` trên server **không nhất thiết là lỗi**. Response `204` là **normal idle completion** theo thiết kế ở đây.

**Đây là quy ước API, không phải mọi long polling đều phải dùng `204`.** API khác có thể trả `200` với `changed=false`, hoặc dùng conditional GET trả `304 Not Modified` khi điều kiện thích hợp. Quan trọng là **contract nhất quán, có giới hạn thời gian và client phân biệt được no-change với lỗi**.

### Sơ đồ sequence

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP Server
    participant W as Worker
    C->>S: GET /changes?afterVersion=7&waitMs=15000
    Note over S: Kiểm tra version hiện tại
    Note over S: Chưa đổi, giữ request pending
    W->>S: Job update: version 8
    S-->>C: HTTP 200 + version 8
    C->>S: GET /changes?afterVersion=8&waitMs=15000
    Note over S: Không có thay đổi trong 15s
    S-->>C: HTTP 204 No Content
    C->>S: GET /changes?afterVersion=8&waitMs=15000
```

Long polling **không tạo một kết nối HTTP bất tử**. Nó là **chuỗi các HTTP exchanges hữu hạn**, mỗi exchange có thể kéo dài hơn một GET thông thường nhưng vẫn có một response cuối.

## 4. Bảng so sánh polling định kỳ và long polling

| Tiêu chí | Polling định kỳ | Long polling |
|---|---|---|
| Thời gian trả GET khi không đổi | Thường gần như ngay | Server giữ đến khi có thay đổi hoặc hết wait timeout |
| Số request khi dữ liệu hiếm đổi | Có thể lớn nếu interval ngắn | Có thể ít hơn, tùy wait window và reconnect |
| Số request **đang mở** | Thường ngắn, ít pending | Có thể gần bằng số client đang theo dõi |
| Độ trễ nhận cập nhật | Trung bình chịu ảnh hưởng interval | Có thể thấp khi server wake ngay |
| Tài nguyên server | Nhiều lần xử lý GET | Nhiều pending waits, connections/streams và state |
| Chi phí implementation | Đơn giản | Cần wait/subscribe, giới hạn deadline, chống race |
| Hành vi qua proxy | Thường dễ tương thích | Phải xét idle timeout, max request duration, buffering |
| Mất mạng | Chờ GET lần sau | Current wait bị mất; reconnect bằng version/cursor |
| Dùng cache/ETag | Rất hữu ích cho status GET | Có thể dùng validators nhưng phải kiểm soát semantics chờ |
| Phù hợp | Status đổi chậm, độ trễ chấp nhận được | Muốn cập nhật sớm, thay đổi thưa nhưng nhiều watchers |
| Rủi ro vận hành | Poll storm, DB read amplification | Concurrent pending waiters, connection exhaustion, fan-out spike |

**Long polling không luôn rẻ hơn polling.** Khi có nhiều người theo dõi, server có thể phải giữ hàng chục nghìn yêu cầu pending, mỗi yêu cầu tiêu thụ một phần connection, memory, metric/tracing context và đôi khi cả thread.

### Ba câu hỏi chọn mô hình

1. Trạng thái thay đổi bao lâu một lần, người dùng chấp nhận trễ bao nhiêu?
2. Có bao nhiêu client theo dõi đồng thời và có thể giữ bao nhiêu pending request?
3. Network/proxy/client có cho phép một request chờ 10–30 giây, hay có giới hạn ngắn hơn?

Nếu cần **một luồng sự kiện liên tục** với nhiều update trên một response, hãy cân nhắc **SSE** hoặc **WebSocket** thay vì gọi long polling là streaming.

## 5. Tham số `afterVersion` và vấn đề bỏ lỡ cập nhật

Tại sao không đơn giản gửi `GET /wait?waitMs=15000` mà không nói client đã biết trạng thái nào?

Giả sử:

```text
t=0.00   Client nhận state version=7
t=0.05   Worker ghi version=8
t=0.10   Client bắt đầu long poll
t=0.11   Server đăng ký chờ "thay đổi tiếp theo"
t=15.11  Không có thay đổi khác, server trả no-change
```

Nếu server chỉ đợi **event mới sau khi subscribe**, client **bỏ lỡ version 8** dù cập nhật đã xảy ra giữa hai requests. Đây là **lost wakeup/lost notification**.

### Cách đúng: gửi một version/cursor đã quan sát

Client nói: “Tôi đã thấy version 7; nếu trạng thái hiện tại là version lớn hơn 7, hãy trả ngay. Nếu không, mới chờ tối đa 15 giây.”

```text
Client: afterVersion=7
Server (atomic):
   nếu currentVersion > 7:
       trả current state ngay
   ngược lại:
       đăng ký chờ một cách nguyên tử
       thức dậy nếu version đổi hoặc deadline tới
       kiểm tra lại điều kiện trong vòng lặp
```

**Kiểm tra điều kiện và đăng ký chờ phải cùng một vùng đồng bộ** (lock, atomic subscribe protocol hoặc giao thức tương đương). Nếu thực hiện riêng rẽ, update có thể xảy ra **sau check nhưng trước subscribe**, tạo một cửa sổ mất tín hiệu.

### Client chỉ cập nhật version **sau khi parse/validate thành công**

Nếu server trả JSON version 8 nhưng network cắt giữa body, client chưa có state 8 đáng tin. Nó không được nâng `lastSeenVersion` lên 8 chỉ vì đã đọc headers hoặc nhận vài byte đầu. Giữ version 7 và gọi lại; server sẽ trả trạng thái mới.

### Version cho **snapshot** khác cursor cho **event log**

Một status resource có thể chỉ cần trạng thái **mới nhất**: từ version 7 sang 10, client nhận snapshot version 10 là đủ để biết job đang RUNNING hoặc SUCCEEDED.

Nhưng với nghiệp vụ cần **nhận mọi event** (ví dụ mỗi giao dịch, mỗi notification cần audit), nếu nhảy từ 7 lên 10 mà chỉ nhận snapshot 10, client có thể bỏ lỡ event 8 và 9. Khi đó cần **event log có thứ tự, cursor/offset, phân trang/gap detection và retention**, không dùng “version hiện tại” như bảo đảm chuyển phát mọi sự kiện.

## 6. Server đợi phải có **deadline**, không đợi vô hạn

Một long-poll endpoint tốt cần một **maximum wait** dù client yêu cầu chờ lâu hơn:

```text
requestedWaitMs = 60000
serverMaxWaitMs  = 15000
effectiveWaitMs = min(requestedWaitMs, serverMaxWaitMs)

Khi effectiveWaitMs hết:
    trả normal no-change response theo contract
    giải phóng pending waiter và tài nguyên request
```

Cấu hình minh họa:

| Hạn mức | Ví dụ | Mục đích |
|---|---:|---|
| Long-poll server wait | 15 giây | Kết thúc request dù không có update |
| Proxy upstream read idle timeout | 25 giây | Không cắt trong khoảng server chờ theo design |
| Client per-request timeout | 28 giây | Cho network/TLS/queue/response hoàn tất |
| Observation lifetime ở UI | 2 phút | Sau đó dừng theo dõi, job vẫn có thể chạy |
| Job execution deadline | 5 phút | Giới hạn worker, độc lập với HTTP poll |

Đây là **các số để minh họa quan hệ**, không phải cấu hình tối ưu cho mọi dịch vụ. Với mạng di động, proxy nhiều hop, load balancer hard limit, body lớn hoặc server queue delay, cần margin khác. Quan trọng là **long-poll wait ngắn hơn effective timeout của các hop và client**.

### Giới hạn từng hop không tự truyền sang nhau

```text
Browser ──> CDN ──> API Gateway ──> Application
   28s       20s         25s           15s wait
```

Trong ví dụ này, CDN giới hạn khoảng chờ 20 giây nên chưa chắc cắt một request chỉ chờ 15 giây. Nhưng nếu application bị queue 8 giây **trước khi bắt đầu wait 15 giây**, tổng thời gian 23 giây có thể vượt CDN limit. **Cần budget cho toàn request**, không chỉ thời gian chờ event.

### Idle timeout khác total deadline

Ví dụ NGINX `proxy_read_timeout` thường đo khoảng **giữa hai thao tác đọc response từ upstream**, không phải tổng deadline toàn request. Nếu upstream gửi heartbeat mỗi 10 giây và idle timeout 20 giây, request có thể kéo dài rất lâu. Vì vậy server vẫn cần **server max wait/total request cap** để tránh long polling vô hạn.

## 7. Hết hạn chờ long poll không phải mặc định HTTP `408` hoặc `504`

Khi server **chủ động đặt long-poll wait=15s** và không có cập nhật, việc kết thúc với **`204 No Content`** hoặc một response no-change hợp đồng là **normal completion**.

Điều này khác với:

- **`408 Request Timeout`:** HTTP server chưa nhận đủ **request message** trong thời gian sẵn sàng chờ. Đây **không** phải status chuẩn để nói “không có job update trong 15 giây”.
- **`504 Gateway Timeout`:** gateway/proxy không nhận **upstream response cần thiết** đúng hạn. Có response 504 thật thì lỗi xảy ra trong đường proxy/upstream, không phải “hết lịch poll bình thường”.
- **Client local timeout:** Java `HttpTimeoutException`, JavaScript abort/TimeoutError hoặc `curl exit 28`. Đây **không tự là HTTP status**.
- **`429 Too Many Requests`:** polling quá nhanh hoặc vượt quota, server có thể yêu cầu giảm nhịp.
- **`503 Service Unavailable`:** dịch vụ status/queue quá tải hoặc bảo trì, có thể kèm `Retry-After`.

| Quan sát client | Có HTTP response thật? | Xử lý hợp lý |
|---|---|---|
| `200` + version mới | Có | Parse và cập nhật state/cursor |
| `204` theo contract không đổi | Có | Giữ cursor, đợi/reconnect |
| `304 Not Modified` với `If-None-Match` hợp lệ | Có | Dùng representation cũ, không parse body |
| `408` | Có nếu status đến | Điều tra server đang chờ nhận request chưa hoàn chỉnh |
| `429` | Có | Giảm tốc độ, backoff và tôn trọng policy |
| `502`/`504` | Có | Điều tra proxy/upstream; retry GET có giới hạn |
| Client timeout trước response | Không nhất thiết | Không khẳng định job FAILED; reconnect với cursor đã xác nhận |
| `200` rồi body reset | Đã có status, body chưa hoàn chỉnh | Giữ cursor cũ, không dùng JSON dở |

**Không biến mọi timeout thành lỗi nghiệp vụ của job**. Polling là một cơ chế **quan sát**; job có thể vẫn chạy hoặc đã hoàn thành trong lúc client mất kết nối.

## 8. HTTP headers hữu ích cho polling

| Header | Vai trò | Lưu ý |
|---|---|---|
| `Accept: application/json` | Client yêu cầu representation JSON | Server vẫn có thể trả body lỗi HTML từ proxy; kiểm tra Content-Type |
| `Content-Type: application/json` | Server mô tả media type body | Với `204`/`304` không có body mới để parse |
| `Cache-Control: no-store` | Ngăn HTTP cache lưu response theo semantics | Hợp cho trạng thái nhạy cảm/đổi nhanh |
| `Cache-Control: private, no-cache` | Chỉ cache riêng và phải revalidate trước khi tái sử dụng | Có thể dùng conditional GET/ETag khi thiết kế đúng |
| `ETag` | Validator cho representation trạng thái | Không tự là event cursor lossless |
| `If-None-Match` | Client yêu cầu response conditional | `304` chỉ khi điều kiện phù hợp, không mang body |
| `Retry-After` | Chỉ dẫn thời điểm thử lại trong các ngữ cảnh HTTP nhất định | Dùng làm polling hint ở `200/202` là contract API riêng |
| `Vary` | Cho cache biết header request chọn representation | Cần review nếu status có variant theo Accept/auth |
| `Location` | URI do server chỉ tới, ví dụ status resource sau POST | Không bắt buộc cho mọi response `202` |
| `Authorization`/`Cookie` | Xác thực truy cập status | Không chuyển tới origin lạ theo URL bất kỳ |

### Conditional GET trong polling định kỳ

Server từng trả:

```http
HTTP/1.1 200 OK
ETag: "job-874-v7"
Cache-Control: private, no-cache
Content-Type: application/json

{"jobId":"job-874","state":"RUNNING","version":7}
```

Client sau đó gửi:

```http
GET /report-jobs/job-874 HTTP/1.1
Host: api.example.test
If-None-Match: "job-874-v7"
Accept: application/json
```

Nếu representation không đổi:

```http
HTTP/1.1 304 Not Modified
ETag: "job-874-v7"
Cache-Control: private, no-cache
```

**`304` không có response body mới.** Client sử dụng representation cũ theo điều kiện cache hợp lệ. Nếu chưa có representation cũ, không được tự chế JSON từ status 304; cần GET đầy đủ lại theo contract.

**`no-cache` không đồng nghĩa `no-store`**. `no-cache` yêu cầu revalidation trước khi tái sử dụng trong HTTP caching; `no-store` không cho cache lưu response theo semantics của directive.

### Conditional GET có đồng nghĩa long polling?

Không. Một conditional GET bình thường với `If-None-Match` thường **trả ngay `304`** khi không đổi. Nó chỉ trở thành long polling nếu **server cố ý giữ request một khoảng chờ** trước khi quyết định no-change, theo contract cụ thể. Cả hai có thể kết hợp, nhưng đó là **lựa chọn API**, không phải behavior tự có của ETag.

## 9. Polling hint, backoff và jitter

Nếu 10.000 client cùng nhận `202` rồi cùng polling chính xác ở giây 0, 5, 10, 15, server có thể gặp **thundering herd**: lưu lượng bùng theo từng đợt dù mức trung bình không cao.

### Jitter làm lệch thời điểm

Ví dụ client chọn delay quanh 3 giây:

```text
baseIntervalMs = 3000
jitterMs = random(-500, +500)
nextPollMs = clamp(baseIntervalMs + jitterMs, min=1000, max=15000)
```

Trong production, thay vì một interval cứng cho mọi client, có thể tăng delay dần khi status không đổi. Sau lỗi tạm thời dùng **exponential backoff có jitter** và giới hạn số lần thử.

### Phân biệt no-change, transient error, terminal state

- **No-change (`204`/`304` theo contract):** không nhất thiết tăng lỗi backoff mạnh; chỉ lập lịch lần tiếp theo.
- **`429`/`503`:** tôn trọng `Retry-After` khi hợp lệ và policy rate limit, hạn chế retry.
- **Network timeout/reset:** có thể thử lại GET an toàn, nhưng tính quota/deadline và tránh tất cả client reconnect cùng lúc.
- **`SUCCEEDED`/`FAILED`/`CANCELLED`:** dừng thăm dò, chuyển UI sang trạng thái cuối.
- **`UNKNOWN` hoặc `RUNNING`:** tiếp tục theo dõi có giới hạn; không gộp thành `FAILED`.

### Parse `Retry-After` đúng đơn vị

`Retry-After` có thể là số giây:

```http
Retry-After: 5
```

hoặc HTTP-date:

```http
Retry-After: Sun, 29 Nov 2026 10:00:10 GMT
```

Khi parse ngày, xét clock skew; khi header thiếu/sai/có giá trị quá lớn, dùng policy fallback/clamp và deadline. Việc sử dụng `Retry-After` như **interval long poll tiếp theo** ở response `204` là quy ước API cần công bố; HTTP không bắt buộc mọi response 204 có header này.

## 10. Luôn có **tối đa một pending long poll** trên một luồng theo dõi

Một lỗi client rất thường gặp:

```javascript
// SAI: interval mở GET mới dù request trước còn đang chờ.
setInterval(async () => {
  await fetch("/events?afterVersion=7&waitMs=15000");
}, 1000);
```

Sau 15 giây, một client có thể có khoảng **15 request long poll đồng thời**. Với 10.000 client, điều này có thể gây hơn 100.000 pending requests, vượt pool, số connection/stream hoặc memory quota.

### Luồng đúng

```text
request A → đợi kết quả/timeout → xử lý response
                                   ↓
                         đợi interval + jitter
                                   ↓
request B → đợi kết quả/timeout → xử lý response
                                   ↓
                                  ...
```

Chỉ khởi động request B khi A đã kết thúc (hoặc được cancel/reconciled) và có đủ tài nguyên. Giữ **cursor/version** nhất quán với response đã validate.

Khi có nhiều tab/browser cùng theo dõi một job, có thể thêm **dedup ở UI/state layer** hoặc coordination để không mỗi component tạo một long-poll loop độc lập; nhưng không tự chia sẻ credentials/status giữa user/tenant khác nhau.

## 11. Long poll “một response” khác SSE “một stream nhiều events”

Các cơ chế dễ bị đánh đồng:

| Cơ chế | Hình dạng giao tiếp | Dữ liệu mới xuất hiện bằng cách nào? |
|---|---|---|
| Polling GET | Nhiều GET ngắn | Response hiện tại ngay, client nghỉ rồi hỏi lại |
| Long polling | Nhiều GET có thể chờ lâu | Mỗi GET kết thúc bằng **một response** khi có thay đổi hoặc wait deadline |
| SSE | Một `GET` có response `text/event-stream` kéo dài | Server gửi nhiều event frames trong cùng response |
| WebSocket | Kênh hai chiều nâng cấp/thiết lập riêng | Hai bên gửi message theo protocol WebSocket |
| Webhook | Server gọi HTTP endpoint của bên nhận | Dịch vụ chủ động gửi callback khi sự kiện diễn ra |

Với SSE:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

event: progress
data: {"version":8,"percent":63}

event: completed
data: {"version":9,"state":"SUCCEEDED"}

```

Đây **không phải hai HTTP responses**; đó là hai SSE events **trong một HTTP response stream**. Cần xử lý heartbeat, proxy buffering, reconnection, `Last-Event-ID` khi contract hỗ trợ, event retention và auth.

Long polling thường phù hợp khi muốn dùng **GET + JSON response hữu hạn** và sẵn có infrastructure HTTP; SSE/WebSocket có thể phù hợp khi có nhiều cập nhật liên tục hoặc nhu cầu độ trễ cực thấp.

## 12. HTTP/1.1, HTTP/2, HTTP/3 và kết nối dài

### HTTP/1.1 trên TCP

- Một long poll thường chiếm một HTTP request chưa hoàn tất trên một connection theo cách client/server triển khai.
- Browser có thể giới hạn số kết nối đồng thời theo origin; nhiều long polls gây cản trở các request khác, đặc biệt khi connection pool nhỏ.
- `keepalive_timeout` thường quản lý kết nối **nhàn rỗi giữa các requests**, không phải tổng thời gian một response đang chờ.
- `Content-Length` và `Transfer-Encoding: chunked` của HTTP/1.1 quyết định hoàn chỉnh body; đóng connection giữa body có thể làm response incomplete.

### HTTP/2

- Multiplex nhiều streams trên một TCP/TLS connection, nên không cần một TCP connection riêng cho mọi long poll.
- Tuy nhiên HTTP/2 có **giới hạn concurrent streams, flow control, memory và resource server**; 10.000 pending GET không trở nên miễn phí.
- `RST_STREAM` hủy một stream, không tự là HTTP `408`/`504` và không chắc hủy job backend.
- Nếu server đã gửi status `200` rồi body bị reset, client có **response headers nhưng chưa có body hoàn chỉnh**.

### HTTP/3

- Dùng QUIC/UDP và TLS 1.3 tích hợp, multiplex streams ở tầng QUIC.
- QUIC `RESET_STREAM`/`STOP_SENDING` là tín hiệu stream, không phải HTTP status.
- HTTP/3 cũng có giới hạn stream/concurrency và timeout của gateway; không thể giả định request chờ vô hạn vì không dùng TCP.

### Server crash hoặc deployment giữa lúc chờ

Trong mọi phiên bản, một process restart có thể khiến pending requests lỗi. Client cần **reconnect bằng version/cursor đã xác nhận** và backoff/jitter, không biến một lần reset thành trạng thái job FAILED. Server phải lưu state ở nơi phù hợp nếu muốn client resume qua instances.

## 13. Proxy, load balancer và CDN: giới hạn của một long request

Giả sử long poll được giữ trong 15 giây tại backend:

```text
Browser  ──> CDN  ──> Reverse Proxy  ──> App Server
  28s         20s       25s read idle      15s wait
```

Các giới hạn trên có thể thuộc nhiều loại:

- **Connect timeout:** thiết lập kết nối tới upstream, không phải thời gian chờ event.
- **Response-header/first-byte timeout:** chờ response bắt đầu, có thể cắt long poll nếu backend im lặng quá lâu.
- **Read idle timeout:** thời gian tối đa giữa hai lần đọc từ upstream.
- **Total request duration/hard cap:** một số CDN/LB đặt thời gian tối đa cho một request bất kể heartbeat.
- **Send/write timeout:** server/proxy bị chậm khi gửi response về client.
- **Keep-alive idle timeout:** khoảng nhàn rỗi **giữa requests**, khác thời gian handler đang thực sự chờ trong một request.

Không có một giá trị “HTTP timeout chuẩn 30 giây”. Mỗi dịch vụ/ngăn xếp có chính sách riêng. Nếu một tầng cắt trước khi backend trả no-change response, client có thể thấy `502`/`504`, reset hoặc local timeout; **không có nghĩa job đang theo dõi đã FAILED**.

### Ví dụ cấu hình NGINX

Cấu hình minh họa để học, **không copy nguyên xi vào production**:

```nginx
upstream status_api {
    server 127.0.0.1:8096;
    keepalive 16;
}

server {
    listen 8080;

    location /events {
        proxy_pass http://status_api;
        proxy_http_version 1.1;

        proxy_connect_timeout 3s;
        proxy_send_timeout 10s;
        proxy_read_timeout 25s;
    }
}
```

Trong ví dụ, backend chỉ nên giữ một long poll **ngắn hơn** effective upstream header/read timeout và các giới hạn của client/CDN. Một server bị queue thêm 15 giây trước khi bắt đầu chờ 15 giây có thể vượt 25 giây; cần **deadline tổng**.

**`proxy_read_timeout 25s` không phải total request deadline 25 giây**: NGINX thường hiểu nó là timeout giữa hai lần đọc từ upstream. Nếu backend gửi dữ liệu đều đặn, thời gian tổng có thể dài hơn. Với long polling JSON trả một lần ở cuối, backend im lặng trong lúc chờ nên cần chọn max wait và margin đủ an toàn.

### Buffering: long polling khác SSE

- Long polling trả **một response đầy đủ** khi có update/no-change; proxy buffering thường không ngăn server gửi một response sau khi handler kết thúc, nhưng có thể ảnh hưởng timing/size.
- SSE gửi **nhiều event trong một response đang mở**; proxy response buffering có thể giữ event/heartbeat và làm tăng trễ. Khi dùng SSE cần cấu hình buffering, flush và heartbeat phù hợp.
- Với upload/request body streaming, `proxy_request_buffering` lại ảnh hưởng một chiều khác. GET long poll thông thường **không cần upload body**.

Đừng đặt mục tiêu “tắt mọi buffering và timeout” để cho request sống mãi: điều đó làm tăng rủi ro cạn connection/file descriptor và khó rolling deploy.

## 14. Thiết kế backend: không giữ một thread bận để đợi sự kiện

Mỗi pending long poll cần một cơ chế chờ. Một thiết kế ngây thơ:

```text
Mỗi HTTP request long poll:
    mở DB connection
    trong 15s:
        query DB mỗi 100ms
        sleep 100ms
    trả response
```

Cách này vừa giữ nhiều DB connections, vừa **đổi polling ở client thành polling tốn kém ở backend**. Với 5.000 long poll đồng thời, 5.000 DB queries mỗi 100ms là cực lớn.

### Một kiến trúc tốt hơn

```mermaid
flowchart LR
    W["Worker / business update"] --> DB["Durable state + version"]
    W --> BUS["In-process notification / event bus"]
    C["Client: GET afterVersion=v"] --> API["Status API"]
    API --> DB
    API --> WAIT["Bounded pending waiter"]
    BUS --> WAIT
    WAIT --> API
    API --> C
```

Một hướng xử lý:

1. Client gửi last-seen version/cursor.
2. Server đọc **trạng thái hiện tại** và so sánh version trong một giao thức không bỏ lỡ notification.
3. Nếu đã có version mới, trả ngay.
4. Nếu chưa, đăng ký pending waiter với **deadline, capacity limit và cancellation**.
5. Worker ghi state/version bền vững, sau đó phát notification **sau khi commit**.
6. Waiter được đánh thức, **đọc lại durable state** và trả snapshot/version.
7. Nếu hết hạn, trả response no-change theo contract và giải phóng waiter.

### Notification chỉ để đánh thức, durable state mới là nguồn chân lý

Một event bus in-memory có thể mất thông báo khi API instance restart hoặc event bị drop. Vì thế waiter được đánh thức nên **đọc lại trạng thái**; client gửi last-seen version cho request sau. Nếu notification mất nhưng state đã đổi, lần long poll kế tiếp vẫn thấy version mới khi kiểm tra durable store.

Với nhiều API instances, một `notifyAll` trong RAM của instance A **không đánh thức** waiter trên instance B. Cần pub/sub distributed, changefeed hoặc kiến trúc event fanout phù hợp. Ngoài ra phải có **maximum wait** để server vẫn trả về ngay cả khi notification bị mất.

### Giới hạn số lượng pending waiters

Ví dụ:

```text
maxPendingWaiters=2000
maxWaitMs=15000
maxWatchersPerUser=5
maxWatchersPerJob=200
globalOpenConnections/Streams limit=phù hợp hạ tầng
```

Các số chỉ là minh họa. Khi vượt quota, server có thể trả **`429 Too Many Requests`** (caller vượt hạn mức) hoặc **`503 Service Unavailable`** (admission capacity cạn), kèm retry hint thích hợp.

**Không để request pending vô hạn** hoặc phụ thuộc vào một thread/blocking DB connection cho mỗi waiter trong production lớn. Dùng asynchronous/nonblocking I/O, event-driven wait và cơ chế hủy/cleanup của framework nếu quy mô yêu cầu.

## 15. JavaScript Fetch: polling định kỳ **tuần tự**

Ví dụ dưới đây chỉ cần một endpoint trả **`200` JSON trạng thái**. Nó không dùng long polling. Mỗi GET có timeout riêng, không tạo request chồng lên nhau.

```javascript
function sleepWithSignal(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason ?? new Error("Cancelled"));
      return;
    }

    let timer;
    const onAbort = () => {
      clearTimeout(timer);
      signal?.removeEventListener("abort", onAbort);
      reject(signal.reason ?? new Error("Cancelled"));
    };

    timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, ms);

    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

async function pollJobStatus(
  url,
  { userSignal, observationMs = 60000 } = {}
) {
  const deadline = performance.now() + observationMs;
  let failures = 0;

  while (performance.now() < deadline) {
    if (userSignal?.aborted) {
      throw userSignal.reason ?? new Error("Stopped observing");
    }

    const remaining = deadline - performance.now();
    const signal = AbortSignal.any([
      userSignal ?? new AbortController().signal,
      AbortSignal.timeout(Math.max(
        1, Math.min(3000, remaining)
      ))
    ]);

    let response;
    try {
      response = await fetch(url, {
        method: "GET",
        headers: { Accept: "application/json" },
        cache: "no-store",
        signal
      });
    } catch (error) {
      if (userSignal?.aborted) throw error;

      failures++;
      if (failures > 5) {
        return { observation: "UNAVAILABLE" };
      }

      const backoff = Math.min(
        15000, 1000 * 2 ** failures
      );
      await sleepWithSignal(
        Math.min(backoff, Math.max(0, deadline - performance.now())),
        userSignal
      );
      continue;
    }

    if (response.status === 429 ||
        response.status === 503) {
      failures++;
      if (failures > 5) {
        return { observation: "RATE_LIMITED_OR_UNAVAILABLE" };
      }
      await sleepWithSignal(
        Math.min(5000, Math.max(0, deadline - performance.now())),
        userSignal
      );
      continue;
    }

    if (response.status !== 200) {
      throw new Error(
        "Unexpected status lookup HTTP " + response.status
      );
    }

    const type = response.headers.get("Content-Type") ?? "";
    if (!type.toLowerCase().startsWith("application/json")) {
      throw new Error("Expected JSON status representation");
    }

    const job = await response.json();
    failures = 0;

    if (["SUCCEEDED", "FAILED", "CANCELLED"]
        .includes(job.state)) {
      return { observation: "TERMINAL", job };
    }

    if (!["QUEUED", "RUNNING", "ACCEPTED",
          "CANCELLING", "UNKNOWN"].includes(job.state)) {
      throw new Error("Unknown job state");
    }

    // 2–3 giây, phân tán thời điểm giữa các watchers.
    const delay = 2000 + Math.floor(Math.random() * 1000);
    await sleepWithSignal(
      Math.min(delay, Math.max(0, deadline - performance.now())),
      userSignal
    );
  }

  return { observation: "TIMED_OUT" };
}
```

Dùng:

```javascript
const controller = new AbortController();

const outcome = await pollJobStatus(
  "/report-jobs/job-874",
  {
    userSignal: controller.signal,
    observationMs: 60000
  }
);

// Nút "Dừng theo dõi" chỉ ngừng polling, không hủy job:
// controller.abort(new Error("user stopped watching"));

console.log(outcome);
```

**Ý nghĩa:**

- Một vòng lặp `while + await` giúp các GET **không chạy chồng lên nhau**.
- `AbortSignal.timeout(3000)` áp vào **một GET**, không phải lifetime của worker.
- `observationMs=60000` là thời hạn client còn muốn quan sát; hết hạn trả `TIMED_OUT`, **không tự gửi cancel job**.
- `429`/`503` được thử lại có giới hạn, nhưng ví dụ cố ý dùng một backoff đơn giản và chưa parse `Retry-After`; production cần policy đầy đủ.
- `response.json()` có thể thất bại sau khi status 200 đã tới nếu body bị cắt; lỗi đó cần được phân loại thích hợp, không coi job FAILED.
- `AbortSignal.any` cần môi trường hỗ trợ; dùng fallback nếu client runtime cũ.
- Khi đọc trạng thái nhạy cảm, endpoint vẫn cần authorization, cache policy, size limit và validation schema.

### Tại sao không dùng `setInterval` tùy tiện?

`setInterval` không biết request trước đã kết thúc hay chưa. Khi mạng chậm, callback tiếp theo tạo GET mới gây **overlapping requests**. Vòng lặp dùng `await` cho kết quả có thứ tự và kiểm soát được capacity.

## 16. JavaScript Fetch: long polling với cursor và timeout lớn hơn wait

Ví dụ tiếp theo dùng contract:

- `GET /events?since=N&waitMs=15000`;
- `200` JSON có `version` lớn hơn N;
- `204` không đổi cho tới server wait deadline;
- `429`/`503` là quá tải/rate-limit;
- `408`/`502`/`504` hay network exception là lỗi trao đổi, **không tự là job FAILED**.

```javascript
function waitWithAbort(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason ?? new Error("Cancelled"));
      return;
    }

    const timer = setTimeout(finish, ms);

    function abort() {
      clearTimeout(timer);
      signal?.removeEventListener("abort", abort);
      reject(signal.reason ?? new Error("Cancelled"));
    }

    function finish() {
      signal?.removeEventListener("abort", abort);
      resolve();
    }

    signal?.addEventListener("abort", abort, { once: true });
  });
}

async function followVersionedState(
  baseUrl,
  {
    initialVersion = 0,
    userSignal,
    observationMs = 90000
  } = {}
) {
  const deadline = performance.now() + observationMs;
  const serverWaitMs = 15000;
  const clientRequestCapMs = 19000;
  let cursor = initialVersion;
  let transientFailures = 0;

  while (performance.now() < deadline) {
    if (userSignal?.aborted) {
      throw userSignal.reason ?? new Error("Stopped watching");
    }

    const remaining = deadline - performance.now();
    if (remaining <= 0) break;

    const effectiveWaitMs = Math.min(
      serverWaitMs,
      Math.max(0, Math.floor(remaining) - 3000)
    );

    const url = new URL(baseUrl, location.href);
    url.searchParams.set("since", String(cursor));
    url.searchParams.set("waitMs", String(effectiveWaitMs));

    // Request timeout lớn hơn server wait, nhưng vẫn không
    // vượt observation deadline trong chừng mực có thể.
    const requestTimeout = Math.max(
      1,
      Math.min(
        clientRequestCapMs,
        remaining,
        effectiveWaitMs + 3500
      )
    );
    const signal = AbortSignal.any([
      userSignal ?? new AbortController().signal,
      AbortSignal.timeout(requestTimeout)
    ]);

    let response;
    try {
      response = await fetch(url.href, {
        method: "GET",
        headers: { Accept: "application/json" },
        cache: "no-store",
        signal
      });
    } catch (error) {
      if (userSignal?.aborted) throw error;

      // Request lỗi không có version mới được xác nhận.
      transientFailures++;
      if (transientFailures > 6) {
        return {
          observation: "CONNECTION_UNAVAILABLE",
          lastConfirmedVersion: cursor
        };
      }
      const backoff = Math.min(
        10000, 500 * 2 ** transientFailures
      );
      await waitWithAbort(
        Math.min(backoff, Math.max(0, deadline - performance.now())),
        userSignal
      );
      continue;
    }

    if (response.status === 200) {
      const type = response.headers.get("Content-Type") ?? "";
      if (!type.toLowerCase().startsWith("application/json")) {
        throw new Error("Expected JSON long-poll result");
      }

      const update = await response.json();
      if (!Number.isSafeInteger(update.version) ||
          update.version <= cursor) {
        throw new Error("Invalid or stale version");
      }

      // Chỉ xác nhận cursor SAU KHI nhận/parse thành công.
      cursor = update.version;
      transientFailures = 0;
      console.log("Updated version", cursor, update);

      if (["SUCCEEDED", "FAILED", "CANCELLED"]
          .includes(update.state)) {
        return {
          observation: "TERMINAL",
          lastConfirmedVersion: cursor,
          update
        };
      }
      continue; // Bắt đầu long poll tiếp theo, không overlap.
    }

    if (response.status === 204) {
      // Normal no-change theo contract; giữ nguyên cursor.
      transientFailures = 0;
      const jitter = 100 + Math.floor(Math.random() * 400);
      await waitWithAbort(
        Math.min(jitter, Math.max(0, deadline - performance.now())),
        userSignal
      );
      continue;
    }

    if ([429, 502, 503, 504].includes(response.status)) {
      transientFailures++;
      if (transientFailures > 6) {
        return {
          observation: "SERVER_UNAVAILABLE",
          lastConfirmedVersion: cursor
        };
      }
      const backoff = Math.min(
        10000, 500 * 2 ** transientFailures
      );
      await waitWithAbort(
        Math.min(backoff, Math.max(0, deadline - performance.now())),
        userSignal
      );
      continue;
    }

    throw new Error(
      "Unexpected long-poll HTTP " + response.status
    );
  }

  return {
    observation: "TIMED_OUT",
    lastConfirmedVersion: cursor
  };
}
```

Dùng:

```javascript
const controller = new AbortController();

const result = await followVersionedState(
  "/events",
  {
    initialVersion: 0,
    userSignal: controller.signal,
    observationMs: 90000
  }
);

console.log(result);
```

### Từng bước cần nhớ

1. **Một outstanding GET** ở mỗi thời điểm, tránh request chồng.
2. `since` mang **version client đã xác nhận**; response lỗi không làm thay đổi cursor.
3. `waitMs` là **yêu cầu tối đa**; server vẫn phải tự clamp.
4. Request timeout được đặt **lớn hơn wait server dự kiến** để tránh caller hủy mỗi lần trước no-change response.
5. Với `204`, **không parse JSON body**; giữ cursor và gửi request mới.
6. Với `200`, đọc đủ body rồi mới validate `version` và update.
7. Với `429`/`503`/`504`, không coi trạng thái nghiệp vụ đã thất bại; retry bounded và jitter.
8. Với observation deadline, **dừng theo dõi**, không tự hủy job.
9. Cần đọc `Retry-After`, auth/CORS/URL policy và state schema đầy đủ trong production; ví dụ cố ý đơn giản hóa những phần đó.
10. Khi rất gần observation deadline, `effectiveWaitMs` có thể về 0: server nên trả ngay trạng thái hiện tại hoặc no-change; không khởi động một request chờ dài hơn khoảng còn lại.

**Lưu ý lỗi body:** `response.json()` sau `200` vẫn có thể ném do stream reset/truncated JSON; ví dụ không catch riêng lỗi này. Trong hệ thống thật, nên phân loại rồi **giữ cursor cũ** và áp bounded retry thay vì đánh job FAILED.

## 17. Java 17 HttpClient: GET chờ lâu vẫn là HTTP request hữu hạn

Java `java.net.http.HttpClient` phân biệt timeout thiết lập connection mới với timeout của từng request:

- `HttpClient.Builder.connectTimeout(Duration)` liên quan connection establishment theo API.
- `HttpRequest.Builder.timeout(Duration)` giới hạn một HTTP request theo semantics Java.
- `HttpTimeoutException` là **local timeout**, không phải HTTP response `408` hay `504`.
- `HttpResponse.statusCode()` có thể là `200`/`204`/`429`/`504` nếu client thực sự nhận được response đó.

Ví dụ Java 17 dưới đây dùng **Jackson Databind** (dependency ngoài JDK) để đọc version trong JSON. Host demo là localhost `127.0.0.1:8096`, khớp server phần tiếp theo.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class LongPollingClientDemo {
    static final ObjectMapper JSON = new ObjectMapper();
    static final String ENDPOINT =
        "http://127.0.0.1:8096/events";

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        long cursor = 0;
        long started = System.nanoTime();
        long budget = Duration.ofSeconds(60).toNanos();
        int failures = 0;

        while (System.nanoTime() - started < budget) {
            // Server demo cap waitMs ở 5000 ms.
            String url = ENDPOINT
                + "?since=" + cursor + "&waitMs=5000";

            HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(8))
                .GET()
                .build();

            try {
                HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8
                    )
                );

                int status = response.statusCode();
                if (status == 204) {
                    // Không có body và không có version mới.
                    failures = 0;

                } else if (status == 200) {
                    JsonNode root = JSON.readTree(response.body());
                    long next = root.path("version")
                        .asLong(-1);

                    if (next <= cursor) {
                        throw new IllegalStateException(
                            "Stale or invalid server version"
                        );
                    }

                    // Chỉ nâng cursor sau khi body parse thành công.
                    cursor = next;
                    failures = 0;
                    System.out.println(
                        "Update version=" + cursor
                        + " body=" + response.body()
                    );

                } else if (status == 429
                        || status == 503
                        || status == 502
                        || status == 504) {
                    failures++;
                    System.err.println(
                        "Transient HTTP status=" + status
                    );

                } else {
                    throw new IllegalStateException(
                        "Unexpected HTTP " + status
                    );
                }

            } catch (HttpTimeoutException e) {
                failures++;
                System.err.println(
                    "Local request timeout; cursor stays " + cursor
                );
            } catch (IOException e) {
                failures++;
                System.err.println(
                    "I/O error: " + e.getClass().getSimpleName()
                );
            }

            if (failures > 5) {
                System.err.println(
                    "Observation unavailable; job state unknown"
                );
                break;
            }

            // Jitter nhỏ tránh đồng bộ reconnect.
            Thread.sleep(
                100 + ThreadLocalRandom.current().nextInt(400)
            );
        }

        System.out.println(
            "Stopped observing. Last confirmed version=" + cursor
        );
    }
}
```

### Lưu ý về đoạn Java

- Cần thêm **Jackson Databind** vào project; không mặc định JDK có `JsonNode/ObjectMapper`.
- Demo server chỉ phát `version`, không có job terminal state; vì vậy client **chỉ dừng sau budget 60 giây** hoặc quá số lần lỗi.
- Nếu chỉ thấy `204`, request long poll vẫn đã thành công và cursor không đổi.
- Mỗi GET timeout 8 giây, còn server giữ tối đa 5 giây; margin cần điều chỉnh theo mạng/proxy thật.
- `HttpRequest.timeout` không tự chia sẻ một overall deadline với các attempts trong loop; code dùng `System.nanoTime()` riêng. Lần GET sát deadline có thể vượt tổng một ít vì chưa clamp timeout theo remaining budget.
- `IOException` sau headers/body có thể chứa incomplete response; không tự suy HTTP status từ exception.
- `URLEncoder` và `ThreadLocalRandom` được nêu ở import nhưng URL ví dụ chỉ có số, không cần encode chuỗi tùy ý.
- Với long polling production, cần xử lý `Retry-After`, body size, JSON schema, auth, conditional GET và tracing; đây là ví dụ đường đi chính.

## 18. Java HttpServer localhost: long polling **không mất wakeup**

Để nhìn thấy server chờ rồi trả khi có version mới, dựng một HTTP server chỉ bind `127.0.0.1`. Bài thử không dùng DB hay event bus; một biến `version` trong RAM được bảo vệ bằng một monitor `synchronized`.

Contract demo:

```text
GET /events?since=0&waitMs=5000
    → 200 JSON nếu version hiện tại > since
    → 204 nếu chưa có thay đổi trong <= 5s
    → 429 nếu quá nhiều pending waiters

POST /publish
    → tăng version lên 1 rồi đánh thức waiters
    → trả 200 JSON version mới
```

Lưu vào `LongPollServerDemo.java`, chạy bằng JDK 17+:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class LongPollServerDemo {
    private static final Object MONITOR = new Object();
    private static long version = 0;
    private static final Semaphore SLOTS = new Semaphore(4);

    static void respond(
        HttpExchange ex, int status, String type, String body
    ) throws IOException {
        ex.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );

        if (status == 204) {
            ex.sendResponseHeaders(204, -1);
            return;
        }

        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set("Content-Type", type);
        ex.sendResponseHeaders(status, bytes.length);

        try (var out = ex.getResponseBody()) {
            out.write(bytes);
        }
    }

    static long queryNumber(
        String query, String key, long fallback
    ) {
        if (query == null) return fallback;

        for (String pair : query.split("&")) {
            String[] parts = pair.split("=", 2);
            if (parts.length == 2 && parts[0].equals(key)) {
                return Long.parseLong(parts[1]);
            }
        }
        return fallback;
    }

    static void handleEvents(HttpExchange ex)
        throws IOException {
        if (!"GET".equals(ex.getRequestMethod())) {
            respond(ex, 405, "text/plain", "GET required");
            return;
        }

        final long since;
        final long waitMs;

        try {
            String query = ex.getRequestURI().getRawQuery();
            since = queryNumber(query, "since", 0);
            waitMs = queryNumber(query, "waitMs", 5000);
        } catch (NumberFormatException e) {
            respond(ex, 400, "text/plain", "Bad query number");
            return;
        }

        if (since < 0 || waitMs < 0 || waitMs > 5000) {
            respond(ex, 400, "text/plain", "Out of range");
            return;
        }

        if (!SLOTS.tryAcquire()) {
            ex.getResponseHeaders().set("Retry-After", "1");
            respond(ex, 429, "text/plain", "Too many waiters");
            return;
        }

        try {
            long deadline = System.nanoTime()
                + TimeUnit.MILLISECONDS.toNanos(waitMs);
            long seen;

            synchronized (MONITOR) {
                // Check và wait nằm trong CÙNG monitor.
                // Object.wait nhả MONITOR trong lúc chờ.
                while (version <= since) {
                    long remaining =
                        deadline - System.nanoTime();
                    if (remaining <= 0) break;

                    TimeUnit.NANOSECONDS.timedWait(
                        MONITOR, remaining
                    );
                }
                seen = version;
            }

            if (seen > since) {
                String body =
                    "{\"version\":" + seen
                    + ",\"state\":\"RUNNING\"}";
                respond(ex, 200, "application/json", body);
            } else {
                respond(ex, 204, "text/plain", "");
            }

        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            respond(ex, 503, "text/plain", "Interrupted");

        } finally {
            SLOTS.release();
        }
    }

    static void handlePublish(HttpExchange ex)
        throws IOException {
        if (!"POST".equals(ex.getRequestMethod())) {
            respond(ex, 405, "text/plain", "POST required");
            return;
        }

        long next;
        synchronized (MONITOR) {
            version++;
            next = version;
            MONITOR.notifyAll();
        }

        respond(ex, 200, "application/json",
            "{\"publishedVersion\":" + next + "}");
    }

    public static void main(String[] args)
        throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8096), 0
        );

        server.createContext("/events", ex -> {
            try {
                handleEvents(ex);
            } finally {
                ex.close();
            }
        });

        server.createContext("/publish", ex -> {
            try {
                handlePublish(ex);
            } finally {
                ex.close();
            }
        });

        server.setExecutor(
            Executors.newFixedThreadPool(8)
        );
        server.start();

        System.out.println(
            "Long poll demo on http://127.0.0.1:8096"
        );
        // Dừng bằng Ctrl+C sau bài thử.
    }
}
```

### Vì sao monitor và `while` ngăn lost wakeup?

Bên xử lý GET:

1. Vào `synchronized (MONITOR)`.
2. Kiểm tra `version <= since`.
3. Nếu chưa đổi, gọi `timedWait`, **nhả lock trong lúc chờ**.
4. Bên publish vào cùng monitor, **tăng version rồi `notifyAll()`**.
5. Waiter thức dậy, lấy lock và **kiểm tra lại điều kiện trong while**.

Vì check và chờ được phối hợp bằng cùng monitor, cập nhật không thể chen vào cửa sổ “đã kiểm tra nhưng chưa thực sự đăng ký chờ” như trong cách viết sai. Vòng `while` còn xử lý được **spurious wakeups**: không tự suy có event chỉ vì `wait()` vừa trả về.

### Ý nghĩa giới hạn 4 waiter

`Semaphore(4)` chỉ cho tối đa bốn requests vào khu vực chờ trong demo; request thứ năm nhận `429` cùng `Retry-After: 1`. Đây chỉ là minh họa **admission control**. Trong production cần rate limit theo caller/tenant, pending request cap, async runtime và tài nguyên được quản lý phù hợp.

### Giới hạn cố ý của demo

- Mọi state ở **RAM một tiến trình**; restart mất version.
- Không có auth/authorization, job thật, event log hoặc body validation ở POST `/publish`.
- `POST /publish` tạo side effect tăng version, **không có idempotency**; không retry bừa sau timeout.
- `notifyAll()` đánh thức mọi waiter: có thể gây fan-out spike nếu có nhiều watchers; production cần thiết kế pub/sub và scheduler.
- Mỗi long poll dùng một server handler/thread trong demo; không phù hợp quy mô hàng chục nghìn watcher.
- Nếu HTTP client ngắt giữa lúc server chờ, demo **không phát hiện disconnect ngay**; waiter vẫn chiếm slot đến update/max wait. Cần cancellation/async I/O ở framework thật.
- `GET /events` trả **snapshot version hiện tại**, không bảo đảm chuyển phát **mọi sự kiện** giữa hai versions. Một event feed lossless cần cursor/log/retention riêng.
- Ngoài body-size cap ở một vài ví dụ khác, demo này chưa đặt request header size, connection quota, graceful shutdown và worker lifetimes; chỉ dùng ở loopback để học.

## 19. Thực hành `curl`: chờ, nhận cập nhật, hết hạn và timeout

Khởi chạy `LongPollServerDemo.java` ở terminal A:

```bash
java --add-modules jdk.httpserver LongPollServerDemo.java
```

Server lắng nghe `127.0.0.1:8096`, state version bắt đầu bằng 0. Các lệnh bên dưới dành cho môi trường test/localhost; không bắn long polling hàng loạt vào production.

### A. Không có event: server trả 204 sau tối đa 5 giây

Ở terminal B:

```bash
curl --silent --show-error --include \
  --connect-timeout 2 \
  --max-time 8 \
  --write-out '\nhttp=%{http_code} exit=%{exitcode} total=%{time_total}s\n' \
  'http://127.0.0.1:8096/events?since=0&waitMs=5000'
```

Nếu không ai publish:

- GET được **giữ chờ gần 5 giây** (có sai khác do scheduling/network).
- Server trả `204 No Content`.
- Curl thường có `exit=0`, `http=204` nếu transfer hoàn tất.
- Không có JSON body để parse.
- Job/event không đổi, **không phải lỗi HTTP 408 hoặc 504**.

### B. Có event khi request đang pending: trả 200 sớm

Ở terminal B, bắt đầu một request long poll khác:

```bash
curl --silent --show-error --include \
  --max-time 8 \
  'http://127.0.0.1:8096/events?since=0&waitMs=5000'
```

Trước khi 5 giây hết, ở terminal C:

```bash
curl --silent --show-error --include \
  --request POST \
  'http://127.0.0.1:8096/publish'
```

Server tăng version từ 0 lên 1 và đánh thức pending waiter. Kết quả của terminal B có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"version":1,"state":"RUNNING"}
```

Gọi tiếp:

```bash
curl --silent --show-error --include \
  'http://127.0.0.1:8096/events?since=0&waitMs=5000'
```

Vì **version hiện tại lớn hơn 0**, server phải **trả ngay `200`**, không chờ update tiếp theo. Đó chính là tính chất giúp tránh **lost wakeup**.

Ngược lại, nếu gửi `since=1` và không publish thêm, server đợi tối đa 5 giây rồi `204`:

```bash
curl --silent --show-error --include \
  'http://127.0.0.1:8096/events?since=1&waitMs=5000'
```

### C. Caller hết hạn trước khi server chờ xong

```bash
curl --silent --show-error \
  --max-time 2 \
  --write-out 'http=%{http_code} curl_exit=%{exitcode}\n' \
  'http://127.0.0.1:8096/events?since=999&waitMs=5000'
```

Ở đây `since=999` được chọn cao hơn version hiện có trong buổi demo; không có event để đánh thức. Curl **có thể** hết local `--max-time 2` trước khi server chạm `waitMs=5000`, thường báo **exit code 28** và chưa có status phù hợp (`http=000`).

**`curl exit 28` không phải HTTP `408`, `504` hoặc `28`.** Đây là timeout của công cụ. Backend có thể tiếp tục giữ waiter tới max wait nếu chưa phát hiện disconnect, như demo đã cảnh báo.

### D. Sai tham số và quá nhiều waiters

```bash
curl --include \
  'http://127.0.0.1:8096/events?since=abc&waitMs=5000'

curl --include \
  'http://127.0.0.1:8096/events?since=0&waitMs=60000'
```

Theo contract demo, hai trường hợp này trả **`400`** vì tham số không hợp lệ hoặc vượt max wait, thay vì cho caller giữ request vô hạn.

Nếu có hơn bốn GET pending đồng thời trong demo, request không lấy được slot nhận **`429`** kèm `Retry-After: 1`. Không cần chạy một lệnh tạo hàng nghìn connection để thử giới hạn này; có thể kiểm tra bằng một số terminal trong môi trường localhost.

### Curl exit code và HTTP status là hai số khác nhau

| Quan sát | Ý nghĩa đúng |
|---|---|
| `http=200 exit=0` | Nhận JSON update hoàn chỉnh theo công cụ |
| `http=204 exit=0` | Normal no-change response của API demo |
| `http=429 exit=0` | Có response HTTP 429; curl mặc định có thể exit 0 cho 4xx |
| `http=000 exit=28` | Local transfer timeout trước khi có status phù hợp |
| `http=504 exit=0` | Gateway thật sự trả HTTP 504, dù curl không bật fail-on-status |
| `http=200 exit=18` | Có thể status 200 nhưng body thiếu theo transfer framing |

Nếu cần curl trả nonzero khi HTTP 4xx/5xx, dùng `--fail-with-body` trên phiên bản hỗ trợ; điều đó thay đổi **exit code**, không thay đổi HTTP status từ server. Với body bị cắt hoặc network lỗi, cần kiểm tra exit code I/O riêng.

## 20. Lỗi sau response headers: status đã có nhưng update chưa được xác nhận

Một long poll có thể bắt đầu trả version mới:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 100

{"version":8,"state":"RUNNING",
```

Sau đó connection reset trước khi nhận đủ body. Tình huống này có hai sự thật:

1. Client **đã nhận HTTP status `200`**.
2. Client **chưa nhận một JSON representation đầy đủ**, nên chưa nên coi version 8 đã được xác nhận.

Khi reconnect:

```text
lastConfirmedVersion vẫn là 7
GET /events?since=7&waitMs=15000
```

Server sẽ thấy version lớn hơn 7 và trả trạng thái mới ngay (nếu bản snapshot vẫn được giữ). Không nâng cursor lên 8 chỉ vì đọc được chuỗi `"version":8` trong một phần body lỗi.

### HTTP framing cũng cần đầy đủ

- HTTP/1.1 có `Content-Length`: thiếu byte là incomplete.
- HTTP/1.1 chunked: thiếu chunk kết thúc hợp lệ là incomplete.
- HTTP/2/3: stream reset hoặc kết thúc không hợp lệ có thể làm body incomplete.
- `Content-Encoding: gzip`: client có thể nhận đủ một số byte nén nhưng thiếu trailer/checksum; decoder cần báo lỗi.
- `204`/`304` theo ngữ nghĩa **không có body mới**, nên không parse chúng như JSON.

Với một **snapshot versioned state**, retry GET bằng version cũ thường an toàn. Với **event feed** cần mọi event, phải có cursor và retention đủ để phát lại các event bị mất; nếu cursor đã hết hạn, API nên trả lỗi có nghĩa theo contract, ví dụ `410 Gone` khi không thể phục hồi lịch sử, và hướng dẫn lấy snapshot mới.

### Long polling không tự bảo đảm “exactly once”

Network có thể làm client nhận trùng một snapshot version; điều đó không nguy hiểm nếu xử lý state idempotent. Nhưng nếu mỗi lần nhận event lại thực hiện side effect như phát tiền/gửi email, cần **event ID/deduplication**; không dựa vào số lần response HTTP được nhận.

## 21. Cache, redirect, authentication và CORS có thể làm poll sai

### Cache làm trạng thái cũ tồn tại quá lâu

Nếu client GET status `RUNNING` qua CDN cache không revalidate và tiếp tục nhận representation cũ, UI có thể không biết job đã `SUCCEEDED`. Giải pháp tùy contract: `Cache-Control: no-store` cho status nhạy cảm; hoặc `private, no-cache` + `ETag/If-None-Match` với revalidation chính xác.

Khi long poll chờ event, **không để shared cache trả `204` no-change cũ cho một GET mới**. Dùng cache headers phù hợp, đồng thời kiểm tra cấu hình CDN override.

### Redirect đến trang đăng nhập

Một API có thể trả `302` tới `/login` khi session hết hạn. Nếu Fetch tự theo redirect rồi nhận HTML `200`, code gọi `response.json()` có thể báo parser error.

Kiểm tra **`response.url`, redirect chain, Content-Type và auth state**, không tự suy đây là lỗi event/cursor. Với Java HttpClient, redirect policy cần được cấu hình/quan sát rõ.

### CORS với browser Fetch

Nếu status API ở origin khác, frontend phải được cấp CORS phù hợp. Truy cập response headers tùy biến (ví dụ `ETag`, `Location`, `Retry-After` nếu browser không tự expose) có thể cần `Access-Control-Expose-Headers`. Header request khác chuẩn có thể cần preflight.

Một `TypeError: Failed to fetch` trong browser **không chỉ ra chắc DNS/TCP lỗi**; có thể là CORS, TLS, mixed content hoặc chính sách trình duyệt. Đối chiếu DevTools Network, gateway logs và request ID.

### Chuyển token tới URL tùy ý

Nếu API trả `statusUrl` hoặc `Location`, client/server không được tự chuyển `Authorization` sang domain lạ. Chuẩn hóa URI tương đối, kiểm tra origin/path allowlist và scope credential. Với backend consumer dùng URL do user gửi vào có rủi ro SSRF; chỉ gọi endpoint đã được phép.

## 22. Hủy thăm dò không phải hủy công việc

Một người dùng đóng tab hoặc bấm **“Dừng theo dõi”**:

- Periodic polling sẽ không gửi GET mới.
- Một long poll đang chờ có thể bị hủy bằng `AbortController.abort()`, `CompletableFuture.cancel(true)` hoặc đóng stream theo library.
- Gateway/backend **có thể hoặc không phát hiện ngay** việc client bỏ chờ.
- **Job nghiệp vụ không tự bị rollback**, nhất là nếu đã commit kết quả.

Nếu muốn hủy job thật, API nên có contract riêng:

```http
POST /report-jobs/job-874/cancel HTTP/1.1
Host: api.example.test
Accept: application/json
```

Có thể trả:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"job-874","state":"CANCELLING"}
```

Sau đó client vẫn phải tra cứu status để biết job đã `CANCELLED` hay đã `SUCCEEDED` trước khi cancel tới. `202` ở endpoint cancel **chưa phải bằng chứng cancellation hoàn tất**.

Một long poll chỉ để **xem trạng thái** thường dùng `GET`, có safe/idempotent semantics. Endpoint **tạo job, publish event hoặc hủy tác vụ** có side effects nên dùng method và idempotency contract phù hợp, không biến GET thành một thao tác thay đổi state.

### Polling client bị timeout, worker vẫn có thể hoàn thành

Khi client nhận `HttpTimeoutException`/`AbortError` sau 15 giây, đó chỉ là kết quả **lần GET chờ update**. Một worker có thể cập nhật trạng thái trong đúng thời điểm response bị cắt. Dùng cursor/version đã xác nhận rồi query lại; không POST tạo job khác chỉ vì **status poll** thất bại.

## 23. Tracing và metric để tìm chỗ nghẽn

Một luồng có nhiều requests ngắn hoặc nhiều long polls cần **liên hệ cả vòng đời theo dõi** chứ không chỉ trace một GET.

Ví dụ log định nghĩa cho ứng dụng:

```text
operation_id=job-874
watcher_id=watch-52
request_id=http-909
protocol=HTTP/2
method=GET
route=/events
cursor_in=7
cursor_out=8
wait_requested_ms=15000
wait_actual_ms=4700
response_status=200
body_complete=true
close_reason=event_available
active_waiters_at_start=817
```

Nếu hết hạn bình thường:

```text
operation_id=job-874
cursor_in=8
cursor_out=8
wait_requested_ms=15000
wait_actual_ms=15001
response_status=204
close_reason=no_change_deadline
```

Nếu caller bỏ chờ:

```text
operation_id=job-874
cursor_in=8
response_status=none
close_reason=client_disconnect
wait_actual_ms=3000
```

Đây chỉ là **schema telemetry minh họa**, không phải HTTP headers chuẩn. Trường `response_status=none` nghĩa **telemetry ở hop đó không có status đã hoàn thành**, không phải status HTTP thực.

### Metric cần theo dõi

| Metric | Câu hỏi |
|---|---|
| `poll_requests_per_second` | Tần suất GET status có tăng đột biến? |
| `longpoll_active_waiters` | Có bao nhiêu request đang pending? |
| `longpoll_wait_duration` | Phân phối thời gian chờ thực tế? |
| `longpoll_200_updates` | Bao nhiêu GET trả cập nhật? |
| `longpoll_204_no_change` | Bao nhiêu GET chỉ hết wait deadline? |
| `longpoll_429_rejected` | Capacity/rate-limit có bị chạm? |
| `client_aborted_waits` | Có nhiều client timeout trước server max wait? |
| `gateway_504_for_status` | Proxy đang cắt những request chờ lâu? |
| `cursor_gap_or_expired` | Có mất event hoặc cursor quá hạn? |
| `status_store_read_latency` | Truy vấn state có chậm/đắt không? |
| `event_fanout_duration` | Một update mất bao lâu tới tất cả watchers? |
| `job_terminal_latency` | Công việc thực sự hoàn thành mất bao lâu? |

**Không cộng tổng latency của GET polling vào job execution time.** Một job dài 45 giây được theo dõi bằng ba long poll 15 giây không có nghĩa worker thực thi ba lần. Xem các pha **submission, queue, execution, status visibility, client observation** riêng biệt.

### Tìm nguyên nhân của 504

Khi GET long poll bị `504`:

1. Xác nhận client **đã nhận HTTP 504 thật** từ gateway hay chỉ local timeout.
2. Xác định timeout ở hop nào bằng gateway error logs, không chỉ browser.
3. Đối chiếu `waitMs` server, thời gian queue trước wait và proxy total/read/header limits.
4. Kiểm tra event notification đến trước nhưng handler không wake hay không (lost wakeup).
5. Kiểm tra thread pool, connection pool, DB wait và active waiter count.
6. Đổi cấu hình **có cơ sở**: giảm max wait hoặc tăng limit có margin, chứ không tắt hết timeout.
7. Đảm bảo client reconnect **bằng cursor đã xác nhận**, có backoff/jitter.

## 24. Bộ kiểm thử chẩn đoán

Mọi thử nghiệm tạo nhiều pending requests, abort/timeout hay tác động proxy nên chạy trên **loopback/staging được phép**.

| Ca thử | Kịch bản | Điều cần chứng minh |
|---|---|---|
| **A. Polling đều** | GET status mỗi 3 giây | Không có requests chồng |
| **B. Không thay đổi** | Long poll version N, không publish | Server kết thúc bằng no-change sau max wait |
| **C. Update sớm** | Publish sau 2 giây | Pending GET trả 200 trước deadline |
| **D. Update trước subscribe** | Version tăng ngay trước long poll | GET trả ngay vì `currentVersion > since` |
| **E. Spurious wakeup** | Waiter thức nhưng version chưa đổi | Loop kiểm tra lại điều kiện, không trả event giả |
| **F. Server overload** | Vượt giới hạn pending waiters | HTTP 429/503 có retry policy |
| **G. Client timeout ngắn** | `--max-time < waitMs` | Curl exit 28; không tự HTTP 408/504 |
| **H. Proxy timeout thấp** | Upstream wait vượt read/header limit | Gateway có thể 504/reset, client giữ cursor |
| **I. Response body bị cắt** | 200 + JSON incomplete | Không tăng confirmed version |
| **J. Conditional GET** | `If-None-Match` còn đúng | `304` không có body mới |
| **K. Cursor expired** | Event log xóa phần client chưa đọc | Trả lỗi/recovery contract; không giả vờ đã đọc hết |
| **L. Browser đóng tab** | Abort pending poll | Cleanup waiter; job nghiệp vụ không tự hủy |
| **M. Load balancer rolling deploy** | Instance đang giữ long polls restart | Client reconnect, version durable |
| **N. Nhiều watchers cùng update** | 1 event đánh thức nhiều người | Fanout có quota, không thundering herd kéo dài |
| **O. HTTP/2 multiplex** | Hủy một stream | Stream khác có thể tiếp tục |
| **P. Job SUCCEEDED** | Status cuối hiện ra | Client dừng poll, không tiếp tục gọi GET mỗi 3s |
| **Q. Auth/CORS lỗi** | Session hết hạn hoặc origin khác | Không nhầm login HTML/CORS với no-change |
| **R. Retry-After quá dài** | Header vượt remaining budget | Tôn trọng deadline/policy, không đợi vô hạn |
| **S. Disconnect lúc publish** | Update tới cùng lúc network reset | Reconnect từ last-confirmed cursor, không mất state snapshot |

### Mục tiêu kiểm thử chính

Không chỉ kiểm tra "server trả 200". Một long polling triển khai tốt phải bảo đảm:

- **Không bỏ sót thay đổi** theo semantics snapshot/event-feed đã công bố.
- **Không tạo duplicate side effects** khi client retry một GET đọc trạng thái.
- **Có giới hạn** về wait duration, concurrent waiters và retry.
- **Có cleanup** khi timer hết hoặc caller disconnect.
- **Có đường phục hồi** sau restart, proxy reset hoặc cursor hết hạn.
- **Có phân biệt** transport/local timeout với HTTP status và trạng thái job.

## 25. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách đúng |
|---|---|---|
| Long polling = server giữ connection vô hạn | Có proxy/client limits và tài nguyên hữu hạn | Max wait và response no-change |
| `204` nghĩa job đã hoàn thành | Theo ví dụ 204 chỉ no-change | Giữ cursor, gửi GET tiếp |
| Dùng `408` cho mọi “không có update” | 408 về server chưa nhận đủ request | 204/200 no-change theo contract |
| Coi `curl exit 28` là HTTP 504 | Exit code của curl khác HTTP status | Log cả exit và http_code |
| Dùng `setInterval` tạo long polls | Các GET chồng lên nhau | Một outstanding request, await rồi mới tiếp |
| Đăng ký wait sau check không đồng bộ | Có thể mất update giữa check và subscribe | Atomic check-and-subscribe |
| Chỉ lưu version mà không có durable state | Restart có thể làm mất trạng thái | Durable snapshot/event log |
| Dùng snapshot version làm event log lossless | Có thể bỏ qua event trung gian | Cursor/sequence log + gap handling |
| Nâng cursor trước khi đọc hết JSON | Reset body khiến mất update | Chỉ update sau validate |
| Đặt client timeout nhỏ hơn server wait | Client luôn hủy trước normal response | Timeout hierarchy có margin |
| `proxy_read_timeout` là total deadline | Thường chỉ idle giữa reads | Server max wait và total budget riêng |
| Tăng max wait mà không giới hạn concurrency | Cạn file descriptors/threads | Pending waiter cap và async I/O |
| Poll mọi 100ms cho mọi client | RPS rất cao | Interval hợp lý, ETag/jitter |
| Không tôn trọng `429`/`503` | Retry storm | Backoff, Retry-After và quota |
| Thấy HTTP `200` của status là job thành công | Status GET và job state khác nhau | Đọc `state` |
| Hủy long poll nghĩa hủy payment/report | Chỉ là dừng quan sát | Cancel business API riêng |
| Parse `304` như JSON | 304 không có body mới | Dùng cached representation |
| Cache no-change response quá lâu | Client mãi không nhận version mới | no-store hoặc revalidation đúng |
| Dùng `Location` tùy ý rồi chuyển bearer token | Rò credential/SSRF | Allowlist origin/path và auth scope |
| Chỉ xem browser error không xem gateway | Không biết hop timeout | Trace multi-hop |
| Poll đến vô hạn khi tab không còn dùng | Lãng phí tài nguyên | Observation deadline và cleanup |

## 26. Bài tập tự kiểm tra

**Câu 1.** Polling định kỳ khác long polling ở cách server trả lời khi trạng thái không đổi thế nào?

**Đáp án:** Polling định kỳ thường trả trạng thái ngay rồi client nghỉ trước GET kế tiếp. Long polling giữ request tối đa một khoảng chờ để đợi update hoặc kết thúc bằng no-change response.

**Câu 2.** Có 10.000 client, mỗi client GET trạng thái mỗi 2 giây. Tốc độ trung bình khoảng bao nhiêu requests/giây?

**Đáp án:** Khoảng 5.000 requests/giây khi ổn định, chưa tính retry hay các yếu tố khác.

**Câu 3.** API long poll trả `204 No Content` sau 15 giây không có update. Có nghĩa job FAILED hoặc DONE không?

**Đáp án:** Không. Theo contract ví dụ, `204` chỉ báo hết thời gian đợi mà chưa có thay đổi.

**Câu 4.** Vì sao cần gửi `afterVersion`/`since` ở mỗi long poll?

**Đáp án:** Để server biết client đã xác nhận version nào, trả ngay nếu có version mới và không bỏ sót thay đổi xảy ra giữa hai GET.

**Câu 5.** Server check `version==7` rồi mới đăng ký waiter, trong lúc đó version đổi thành 8. Có thể xảy ra vấn đề gì?

**Đáp án:** Lost wakeup: notification đến trước khi waiter đăng ký, nên client vẫn chờ dù có update. Cần atomic check-and-subscribe.

**Câu 6.** Long polling có bảo đảm nhận mọi event nếu server chỉ trả snapshot version mới nhất không?

**Đáp án:** Không. Nếu version từ 7 nhảy tới 10, snapshot 10 có thể bỏ qua các event trung gian. Muốn lossless cần event log/cursor/retention.

**Câu 7.** Server wait 15 giây, client timeout 10 giây, kết quả thường ra sao khi không có event?

**Đáp án:** Client có thể hủy trước khi server trả normal no-change; cần đặt client timeout lớn hơn effective server wait với margin phù hợp.

**Câu 8.** `proxy_read_timeout 25s` trong NGINX có chắc chặn mọi response tổng thời gian trên 25 giây không?

**Đáp án:** Không. Nó thường đo khoảng giữa các reads từ upstream, không phải deadline tổng cho cả request.

**Câu 9.** Local `HttpTimeoutException` sau GET long poll có phải HTTP status `408` không?

**Đáp án:** Không. Timeout của client là lỗi cục bộ; 408 chỉ tồn tại khi server thật sự gửi HTTP response 408.

**Câu 10.** HTTP `504` trong GET long poll nói gì về business job?

**Đáp án:** Gateway không nhận upstream response đúng hạn. Không có bằng chứng job thất bại; giữ cursor rồi retry quan sát theo policy.

**Câu 11.** `ETag` và `If-None-Match` có tự biến GET thành long polling không?

**Đáp án:** Không. Conditional GET có thể trả 304 ngay. Long polling cần server chủ động giữ request một thời gian theo contract.

**Câu 12.** `304 Not Modified` có JSON body mới để parse không?

**Đáp án:** Không. Dùng representation đã cache hợp lệ; nếu không có bản cũ, phải GET đầy đủ.

**Câu 13.** Dùng `setInterval` mỗi giây với long poll có wait tối đa 15 giây có rủi ro gì?

**Đáp án:** Có nhiều request pending chồng lên nhau, cạn connection/stream quota và tăng tải server.

**Câu 14.** Một long poll `200` đang truyền JSON version 8 thì connection reset giữa body. Client có nên đổi cursor thành 8 không?

**Đáp án:** Không. Chỉ cập nhật cursor sau khi body hoàn chỉnh và validate; gửi lại GET từ version đã xác nhận trước đó.

**Câu 15.** `429 Too Many Requests` có phải “không có event mới” không?

**Đáp án:** Không. Đây là HTTP response rate limit. Client phải giảm tần suất/backoff thay vì xem là no-change bình thường.

**Câu 16.** Vì sao long polling có thể tiết kiệm GET rỗng nhưng vẫn gây cạn tài nguyên server?

**Đáp án:** Nó giữ nhiều pending requests/streams, memory và có thể thread/connection; cần admission control và async I/O.

**Câu 17.** `204` có cần `Cache-Control` trong long poll status nhạy cảm không?

**Đáp án:** Có thể rất cần. Không nên để cache tái sử dụng no-change response cũ khiến client bỏ qua trạng thái mới; contract ví dụ dùng no-store.

**Câu 18.** Hủy một long-poll request trong browser có hủy job xuất báo cáo không?

**Đáp án:** Không tự động. Đó là hủy chờ ở client/HTTP exchange; hủy nghiệp vụ cần API riêng và xác nhận trạng thái.

**Câu 19.** Tại sao `notifyAll()` trong demo Java đi cùng vòng `while` kiểm tra version?

**Đáp án:** Vì waiter có thể thức không phải do cập nhật, hoặc nhiều waiters thức cùng lúc. Vòng while kiểm tra lại điều kiện, tránh trả event giả và lost wakeup.

**Câu 20.** Khi backend có nhiều instances, monitor trong RAM của một instance có đánh thức waiter ở instance khác không?

**Đáp án:** Không. Cần shared durable state và notification/pub-sub giữa instances hoặc một cơ chế phân phối phù hợp; request sau vẫn phải kiểm tra version hiện tại.

**Câu 21.** Một HTTP/2 `RST_STREAM` trên long poll có tự là HTTP 504 không?

**Đáp án:** Không. Đó là tín hiệu stream reset, không phải response status 504 do gateway tạo.

**Câu 22.** Vì sao `200 OK` của endpoint theo dõi không chắc nghĩa job SUCCEEDED?

**Đáp án:** `200` mô tả thành công của GET status; body có thể chứa `state=RUNNING` hoặc `FAILED`. Phải đọc state nghiệp vụ.

**Câu 23.** Khi người dùng rời trang, nên tiếp tục giữ long polling vô hạn không?

**Đáp án:** Không. Dừng quan sát theo lifecycle và giải phóng tài nguyên, giữ jobId để tiếp tục sau nếu cần; không tự cancel job.

**Câu 24.** Khi nhận `Retry-After` vượt observation deadline còn lại, có nên chờ vô hạn không?

**Đáp án:** Không. Cần tôn trọng policy/deadline, có thể kết thúc phiên quan sát và cho người dùng theo dõi lại sau.

## Ghi nhớ

- **Polling định kỳ** gửi nhiều GET ngắn; **long polling** giữ một GET pending **có giới hạn** rồi trả một HTTP response khi có update hoặc hết wait deadline.
- **Long poll no-change không phải HTTP 408/504 mặc định.** API có thể dùng `204`/`200`/`304` theo contract; client phải phân biệt response thật với local timeout/transport error.
- **Gửi last-seen version/cursor và atomic check-and-subscribe** để tránh lost wakeup. Chỉ cập nhật cursor sau khi nhận và validate response hoàn chỉnh.
- **Snapshot version** đủ để biết trạng thái mới nhất; **event log + cursor + retention** mới phù hợp khi phải nhận mọi event theo thứ tự.
- **Tối đa một pending long poll mỗi watcher**, với server max wait, client timeout dài hơn có margin, observation deadline và bounded retries.
- **Long polling giảm request rỗng nhưng giữ nhiều pending resources.** Cần waiter quota, async I/O, backoff/jitter, distributed notifications và durable state.
- Proxy/CDN có **read idle timeout, response header timeout và đôi khi hard total limit** riêng; `keepalive_timeout` không thay thế per-request deadline.
- **`ETag/304` là cơ chế revalidation** có thể kết hợp polling; `no-cache` khác `no-store`. Không parse body cho 204/304.
- **Hủy chờ không hủy job**; lỗi `GET` status không chứng minh công việc thất bại. Trạng thái nghiệp vụ và trạng thái HTTP exchange phải được ghi riêng.
- Khi nhiều cập nhật liên tục hoặc cần push lâu dài, cân nhắc **SSE/WebSocket**, nhưng vẫn cần endpoint snapshot/status để phục hồi sau mất kết nối.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: GET, 200/204/202/304/408/429/503/504, Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: Cache-Control, ETag và conditional requests](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1 message framing và connection lifetime](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 multiplexing, stream resets](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3 stream semantics](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [MDN — Conditional requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests)
- [MDN — HTTP 204 No Content](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/204)
- [MDN — HTTP 304 Not Modified](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/304)
- [MDN — Retry-After](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Retry-After)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [MDN — Server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [Java SE 17 — TimeUnit.timedWait](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TimeUnit.html#timedWait(java.lang.Object,long))
- [NGINX — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [curl — command-line options and exit codes](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
