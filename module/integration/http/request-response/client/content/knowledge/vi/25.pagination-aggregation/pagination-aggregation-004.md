# Điều tiết tốc độ đọc theo quota của nhà cung cấp

> **Chương:** Phân trang và tổng hợp  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry và quản lý kết nối. Thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Phạm vi:** Đọc nhiều trang dữ liệu từ một HTTP API có **rate limit, quota theo thời gian và giới hạn đồng thời**; điều phối request, xử lý 429, không làm mất dữ liệu khi tổng hợp và không gây tải quá mức cho đối tác. Ví dụ dùng Java 17+, Spring Framework 6.1+, Reactor và các khái niệm HTTP hiện đại. Các giới hạn, headers và chính sách thực tế phải lấy từ **hợp đồng cụ thể của nhà cung cấp**.

## 1. Bài toán: đọc được mọi trang nhưng không vượt quota

Một dịch vụ tích hợp cần đồng bộ danh mục 50.000 sản phẩm từ API đối tác. API phân trang:

```http
GET /v1/products?limit=100&cursor=eyJwYWdlIjoxfQ HTTP/1.1
Host: catalog.partner.example
Authorization: Bearer <scoped-token>
Accept: application/json
```

Hợp đồng minh họa của đối tác quy định:

- Tối đa **120 request mỗi phút** cho một API key.
- Tối đa **10.000 request mỗi ngày** cho cùng key.
- Tối đa **4 request đồng thời** đang xử lý.
- Khi vượt giới hạn có thể trả `429 Too Many Requests` với `Retry-After`.
- Mỗi response có tối đa 100 bản ghi và một opaque `nextCursor`.

Nếu đọc tuần tự, cần ít nhất 500 page requests, chưa tính retries và các trang rỗng. Nếu khởi chạy 500 GET cùng lúc hoặc 4 instances của ứng dụng cùng tự cho phép 120 request/phút, workload sẽ vượt giới hạn, kích hoạt 429, tăng retry và có thể ảnh hưởng tất cả consumer cùng API key.

**Tốc độ đọc an toàn không phải đơn giản là số threads.** Nó là khả năng kiểm soát:

1. **Bao nhiêu requests/đơn vị thời gian** được khởi chạy.
2. **Bao nhiêu requests đang in-flight** cùng lúc.
3. **Bao nhiêu quota units** mỗi operation thực sự tiêu tốn.
4. **Bao nhiêu requests được phép retry** sau 429, 503 hoặc lỗi mạng.
5. **Bao nhiêu dữ liệu** có thể buffer trong bộ nhớ khi pages trả về nhanh hơn bước xử lý.
6. **Bao nhiêu thời gian còn lại** trước deadline của job.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt rate limit, quota, burst capacity, concurrency limit, bandwidth limit và API call cost.
- Tính request budget từ số trang, page size, retry overhead, nhiều cửa sổ và số replicas.
- Đọc `429`, `Retry-After` và các headers rate-limit theo tài liệu nhà cung cấp; không tự suy mọi vendor dùng cùng định dạng.
- Dùng pacing, token bucket, sliding window, semaphore/bulkhead và bounded queues đúng vai trò.
- Thiết kế **một bộ điều phối dùng chung** cho các jobs cạnh tranh quota; tránh một limiter độc lập ở mỗi replica.
- Xây pipeline phân trang bằng JDK HttpClient, Spring RestClient và WebClient mà không tự kích hoạt request vô hạn.
- Điều chỉnh tốc độ khi gần cạn quota, xử lý hủy, deadline, retry jitter và backpressure.
- Giữ tính đầy đủ, thứ tự và deduplication của dữ liệu khi page requests lỗi/được retry.
- Kiểm thử fake clock, scripted 429, quota reset, cursor loop, nhiều workers và recovery.

## 2. Rate limit và quota không phải cùng một con số

| Ràng buộc | Ví dụ | Câu hỏi kiểm soát |
| --- | --- | --- |
| Rate limit | 120 calls/min | Một thời điểm được phát request nhanh tới đâu? |
| Daily/monthly quota | 10.000 calls/ngày | Còn bao nhiêu ngân sách trước reset? |
| Burst allowance | 20 calls trong burst ngắn | Có được khởi chạy nhiều request cùng lúc? |
| Concurrency limit | Tối đa 4 in-flight | Bao nhiêu requests có thể chờ response đồng thời? |
| Weighted cost | Search cost 5 units, GET detail cost 1 unit | Một request thực sự tốn bao nhiêu đơn vị quota? |
| Bandwidth limit | 50 MiB/phút | Response lớn có tiêu tốn budget dữ liệu không? |
| Per-tenant limit | 30 calls/min/tenant | Một tenant có chiếm hết pool toàn hệ thống không? |
| Per-app/API-key limit | 120 calls/min/key | Nhiều instances dùng cùng key có cùng pool không? |
| Endpoint-specific cap | Export endpoint 10 calls/min | Có giới hạn riêng cho từng route không? |

Quota là một **quyền sử dụng hữu hạn** với quy tắc accounting của provider. Rate limit là một loại quota ngắn hạn, nhưng có thể có nhiều cửa sổ chạy đồng thời.

### 2.1. Phạm vi quota phải khớp phạm vi limiter

Giả sử provider tính theo **API key**, không theo instance:

```text
Quota provider: 120 calls / minute / API key

Instance A -> local limiter 120/min
Instance B -> local limiter 120/min
Instance C -> local limiter 120/min
Instance D -> local limiter 120/min
-----------------------------------
Potential total = 480/min  (SAI)
```

Một limiter đúng phải phối hợp mọi workload dùng **cùng quota identity**, hoặc phân bổ hạn mức cố định/động sao cho tổng không vượt giới hạn. Kết luận không đổi nếu cùng API key xuất hiện trong scheduled jobs, synchronous endpoints và background consumers.

### 2.2. Giới hạn tổng hợp nhiều dimensions

Giả sử một operation cần:

```text
1 request unit trong pool api-key/minute
1 request unit trong pool api-key/day
1 request unit trong pool tenant/minute
3 cost units trong pool search-cost/minute
1 in-flight slot cho endpoint /search
```

Request chỉ được phép khởi chạy khi **tất cả điều kiện** còn ngân sách. Nếu còn 20 calls/min chung nhưng tenant cụ thể đã hết 30 calls/min của tenant, request của tenant đó vẫn phải chờ.

Lưu ý **request counts**, **cost units** và **in-flight slots** không nhất thiết cùng loại đơn vị; đừng lấy một số `remaining=10` ở header này để cộng vào budget của header khác.

### 2.3. Rate limit không luôn là cửa sổ 60 giây cố định

Nhà cung cấp có thể triển khai:

- Fixed window: reset tại ranh giới phút/giờ.
- Sliding window: xét mọi requests trong N giây gần nhất.
- Token bucket: token tích lũy dần, burst có giới hạn.
- Leaky bucket/pacing: đầu ra được làm phẳng theo tốc độ định sẵn.
- Concurrency limiter: giới hạn số active operations tại cùng thời điểm.
- Weighted quota với chi phí khác nhau theo endpoint, page size hoặc tài nguyên.

Không suy algorithm chỉ từ câu “100 requests/min”. Nếu chưa biết burst policy, **pacing đều và chừa biên an toàn** thường thận trọng hơn cố gửi 100 requests ngay đầu phút.

## 3. Tính budget đọc toàn bộ dữ liệu trước khi khởi chạy

### 3.1. Số trang tối thiểu

Nếu provider cho page size cố định `P`, tổng số bản ghi dự kiến `N`:

\[
pages_{min} = \left\lceil \frac{N}{P} \right\rceil
\]

Ví dụ `N = 50.000`, `P = 100`:

\[
pages_{min} = \left\lceil \frac{50.000}{100} \right\rceil = 500
\]

Đây chỉ là ước lượng: nếu API không có total count đáng tin, dữ liệu thay đổi khi quét hoặc pagination dùng cursor và có trang rỗng, số requests thực tế có thể khác.

### 3.2. Tốc độ bền vững và thời gian tối thiểu

Với 120 calls/phút, về trung bình:

\[
rate = 120/60 = 2\ \text{requests/s}
\]

500 requests cần ít nhất **xấp xỉ 250 giây** ở giới hạn trung bình này, chưa tính network, quota dành cho operations khác, 429, retries, backoff và xử lý dữ liệu.

Nếu dành 20% buffer cho jobs khác, effective target là:

\[
rate_{target} = 2 \times (1-0.20) = 1.6\ \text{requests/s}
\]

Thời gian chỉ riêng dispatch:

\[
T \approx 500/1.6 = 312.5\ \text{s}
\]

Đây là ước lượng capacity, không phải cam kết SLA. Với cursor tuần tự, latency từng page còn ảnh hưởng tổng thời gian.

### 3.3. Tính giá trị khi quota gần cạn

Giả sử header/provider cho biết còn `R=36` request units trước reset sau `W=45s`. Chừa dự phòng `S=6` units:

\[
safe\_rate \leq \frac{\max(0,R-S)}{W}
=\frac{30}{45}\approx0.667\ \text{requests/s}
\]

Tương đương một request khoảng mỗi 1,5 giây trong cửa sổ này. **Công thức chỉ là hướng lập kế hoạch**:

- Reset header phải được hiểu đúng (delta seconds hay timestamp).
- Các consumers khác cùng key có thể tiêu tốn quota đồng thời.
- Provider có thể tính cả lỗi 429/401 vào quota.
- Có thể có daily quota hoặc endpoint cost thấp hơn giới hạn phút.
- Scheduling/clock/network jitter cần được dự phòng.

Không dùng một phép chia đơn giản để thay bộ limiter đúng semantics của provider.

### 3.4. Retry amplification

Nếu 500 pages đều được gọi một lần và 10% phải retry một lần:

```text
initial requests = 500
retry requests   = 50
total attempts   = 550
```

Nếu application retry tối đa 3 attempts **và** gateway cũng retry 3 attempts, số requests có thể bị khuếch đại. Trước khi tính thời gian quét, phải biết **ai sở hữu retry policy** và đo attempts thật tại transport/origin.

### 3.5. Page size không nhất thiết càng lớn càng tốt

| Page size | Lợi ích | Chi phí |
| --- | --- | --- |
| Nhỏ | Response nhanh, memory nhỏ, retry ít bytes | Nhiều requests, dễ hết per-request quota |
| Lớn | Ít request, có thể dùng quota tốt hơn | Body lớn, decode chậm, timeout/memory và bandwidth cao |
| Tùy biến theo provider | Cân bằng calls và bytes | Có thể làm cost units/page thay đổi |

Chọn page size dựa trên provider max, limit theo bytes, median/p99 response, serialization cost và consistency. **Không tăng page size vượt hợp đồng** chỉ để né 429.

## 4. Phân trang và điều tiết tốc độ là hai lớp khác nhau

Một paginator quyết định **trang tiếp theo là gì**. Một rate controller quyết định **khi nào được gửi request**. Hai trách nhiệm cần tách để dễ kiểm thử.

```mermaid
flowchart LR
    A["Job/sync coordinator"] --> B["Paginator<br/>cursor/offset/next link"]
    B --> C["Quota admission<br/>request cost + deadline"]
    C --> D["Concurrency/bulkhead"]
    D --> E["HTTP client<br/>timeouts/TLS/auth"]
    E --> F["Provider API"]
    F --> G["Page parse + validate"]
    G --> H["Bounded sink + checkpoint"]
    H --> B
    F --> I["429 / Retry-After"]
    I --> J["Shared quota state + backoff"]
    J --> C
```

### 4.1. Offset/limit pagination

```http
GET /v1/items?offset=200&limit=100
```

Có thể tính các offsets trước và đôi khi phát requests song song, nhưng dữ liệu có thể thêm/xóa trong quá trình quét, dẫn đến trùng hoặc bỏ sót. Sự tồn tại của offset **không bảo đảm snapshot consistency**.

### 4.2. Cursor pagination

```json
{
  "items": [{"id":"A-100"},{"id":"A-101"}],
  "nextCursor": "opaque-token-2",
  "hasMore": true
}
```

Trang kế tiếp phụ thuộc token từ response trước; nhiều API cursor **không cho phép parallel fetch của cùng chuỗi cursor**. Dùng concurrency cao ở cấp trang không giúp job đọc một cursor chain nhanh hơn, trừ khi API cho nhiều partitions/snapshot shards độc lập.

**Không tự decode/chỉnh sửa opaque cursor.** Giữ nguyên token, encode đúng cách theo URI builder và tránh log/token leakage.

### 4.3. Pagination qua Link header

Một số API dùng:

```http
Link: <https://api.partner.example/v1/items?cursor=abc123>; rel="next"
```

Parser phải đọc đúng cú pháp Link, không regex lấy URL đầu tiên. Với client tích hợp dịch vụ, **next URL cũng là một outbound destination mới cần kiểm tra**:

- Scheme HTTPS và host/port phải được approve.
- Không follow link tới origin lạ mang Bearer token.
- Query/token phải được encode đúng, không ghi vào log nhạy cảm.
- Có giới hạn số trang, tổng bytes và deadline.

Không dùng `response.next` do bên thứ ba cung cấp làm URL tuyệt đối không kiểm tra; đó có thể thành vector SSRF.

### 4.4. “Trang rỗng” không luôn nghĩa đã kết thúc

Kết thúc theo **contract của API**: `nextCursor==null`, `hasMore=false`, tổng count/offset hoặc trạng thái terminal được quy định. Có provider trả trang rỗng nhưng vẫn có cursor tiếp theo. Đừng suy “items empty → end” nếu hợp đồng không nói vậy.

### 4.5. Chống cursor loop

Trong job đang chạy, giữ một tập bounded identifiers hoặc các bằng chứng tiến triển, ví dụ:

```text
page 1 -> nextCursor A
page 2 -> nextCursor B
page 3 -> nextCursor A   <-- loop
```

Cần fail rõ khi token lặp, page count vượt cap hoặc server trả token không tiến triển. Với dữ liệu cực lớn, không giữ vô hạn toàn bộ cursors trong RAM; dùng max-pages, persisted checkpoints và phát hiện chu kỳ phù hợp. Không để lỗi provider khiến job gọi vô hạn và thiêu quota.

## 5. Chu trình HTTP response: thành công, 429 và những lỗi không nên retry

| Kết quả | Hành động đọc pagination |
| --- | --- |
| `200 OK` có page hợp lệ | Validate, commit/checkpoint theo policy rồi xét next cursor |
| `204 No Content` | Chỉ coi là terminal nếu contract nói vậy; không tự parse JSON |
| `304 Not Modified` | Chỉ dùng khi đã có cached representation phù hợp, xử lý validators |
| `400/422` | Sai query/cursor/page size/schema; sửa input, không retry mù |
| `401` | Token hết hạn: refresh đúng audience có giới hạn, vẫn tính attempt |
| `403` | Thiếu scope/quota access; không retry vô hạn |
| `404/410` | Resource/cursor/session không tồn tại/hết hạn; quyết định restart theo contract |
| `408` | Có điều kiện retry, kiểm tra deadline và outcome |
| `409/412` | Trạng thái snapshot/version conflict; không tiếp tục với offset giả |
| `429 Too Many Requests` | Dừng phát requests cùng quota pool, đọc Retry-After/provider reset |
| `500/502/503/504` | Retry có điều kiện với backoff/jitter và giới hạn attempts |
| Connect/TLS failure | Phân biệt network transient với certificate/config; TLS verify fail không retry |
| Timeout sau GET | Có thể retry idempotent read nếu deadline còn, nhưng vẫn tiêu tốn quota |

### 5.1. 429 không phải tín hiệu “tăng concurrency cho nhanh”

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 8
Content-Type: application/problem+json

{"type":"about:blank","title":"Too Many Requests","status":429}
```

HTTP 429 báo caller đang bị rate-limited. Khi nhận 429:

1. Dừng hoặc giảm admission cho **quota identity liên quan**.
2. Đọc `Retry-After` nếu có và được provider áp dụng cho limit đó.
3. Xem các headers quota còn lại/reset theo contract.
4. Không khởi chạy một loạt retries đồng thời ngay khi timer hết.
5. Duy trì upper bound cho queue, attempts, deadline và số jobs.
6. Ghi metrics về 429, quota exhaustion và thời gian bị throttle.

**429 không đảm bảo request không bị tính quota.** Điều này tùy provider; không dựa vào nó để retry miễn phí.

### 5.2. Retry-After có hai dạng

Theo HTTP semantics, `Retry-After` có thể là:

```http
Retry-After: 12
```

Tức là số giây trì hoãn **ít nhất** trước retry, hoặc HTTP-date:

```http
Retry-After: Fri, 11 Dec 2026 03:05:00 GMT
```

Dạng HTTP-date cần xử lý clock skew; response `Date` từ server có thể hỗ trợ diễn giải nhưng không tự loại bỏ skew/network delay. Nếu giá trị lỗi/missing, dùng documented fallback/backoff, không suy có thể retry lập tức.

### 5.3. 429 khác 503

`429` thường nói về quota/admission của caller; `503` thường nói service chưa sẵn sàng hoặc quá tải. Cả hai có thể chứa `Retry-After` và cần tôn trọng policy, nhưng:

- Không gộp 429 thành origin outage trong circuit breaker.
- Không tăng quota rate khi provider 503.
- Không tự retry 503 bất tận nếu upstream đang phục hồi.
- Rate limit tại client là **phòng ngừa**; 429 từ provider là **phản hồi điều chỉnh thực tế**.

### 5.4. HTTP headers về quota không có một shape duy nhất

Một provider có thể công bố:

```http
X-RateLimit-Limit: 120
X-RateLimit-Remaining: 18
X-RateLimit-Reset: 1796977500
```

Provider khác có thể dùng những trường như:

```http
RateLimit-Limit: 120
RateLimit-Remaining: 18
RateLimit-Reset: 36
```

**Không coi hai `Reset` ở đây có cùng đơn vị.** Một API có thể dùng Unix epoch seconds, API khác dùng delay seconds hoặc biểu diễn có nhiều cửa sổ. Đặc tả/triển khai về RateLimit fields đã có nhiều phiên bản; phải đọc tài liệu **chính provider** và test parser theo response thực, không tự đóng khung một tiêu chuẩn chung cho mọi dịch vụ.

### 5.5. Header là quan sát, không phải phép cấp quota tuyệt đối

Giá trị `Remaining: 18` tại thời điểm response được tạo có thể đã lỗi thời khi client đọc nó, vì:

- Các instances khác cùng key đang gửi requests.
- Provider có windows thay đổi.
- Có requests đang in-flight nhưng chưa cập nhật remaining.
- Headers nằm sau proxy, có cache hoặc network delay.

Dùng headers làm tín hiệu để **giảm tốc/đồng bộ policy**, không cho rằng “còn 18 nên có thể ngay lập tức bắn 18 calls”.

## 6. Ba lớp giới hạn cần đi cùng nhau

### 6.1. Rate limiter: kiểm soát tốc độ **khởi chạy**

Rate limiter quyết định thời điểm một request được phép gửi. Chẳng hạn để tránh vượt 120 calls/phút, một scheduler thận trọng có thể bắt đầu khoảng mỗi 600–650 ms, tức dưới ~100 calls/phút cho một pool.

**Sai:** khởi chạy 120 requests vào một giây đầu, rồi ngủ 59 giây, nếu provider dùng sliding window hoặc giới hạn burst thấp.  
**Tốt hơn:** điều tiết đều, vẫn giữ khả năng giảm tốc khi nhận header `Remaining` hoặc `429`.

### 6.2. Bulkhead/concurrency limiter: kiểm soát in-flight

Giả sử average response latency là 800 ms và target start rate 1,6 calls/s. Dựa trên Little's Law ở trạng thái ổn định:

\[
L \approx \lambda W = 1.6\times0.8 \approx1.28
\]

Trung bình có khoảng 1–2 requests in-flight; p99 latencies cao có thể tạo nhiều requests đồng thời. Một semaphore 4 permits có thể bảo vệ giới hạn concurrency của provider, nhưng **4 permits không bảo đảm ≤120 calls/min** nếu latency chỉ 50 ms.

Ngược lại, 120 calls/min rate limiter **không bảo đảm ≤4 in-flight** khi origin chậm 20 giây. Phải có cả hai.

### 6.3. Backpressure: kiểm soát lượng dữ liệu và công việc trong bộ nhớ

Nếu mỗi trang chứa 1.000 records và response đến nhanh hơn một worker persist dữ liệu, queue có thể tăng không giới hạn:

```text
HTTP receive -> decode -> [unbounded in-memory pages] -> database
```

Thiết kế tốt:

```text
HTTP receive -> decode -> [bounded queue] -> commit/checkpoint -> next page
```

Backpressure chỉ giới hạn tốc độ consumer tiêu thụ; nó **không tự bảo đảm** quota provider nếu một operator prefetch hoặc tự subscribe nhiều HTTP requests. Cần kết hợp limiter tại **điểm thực sự khởi chạy HTTP exchange**.

### 6.4. Ba lớp trả lời ba câu khác nhau

| Thành phần | Chặn khi nào? | Thực hiện ở đâu? |
| --- | --- | --- |
| Rate limiter | Chưa đến thời điểm/request budget | Dispatcher hoặc transport boundary |
| Concurrency/bulkhead | Đã có quá nhiều calls đang chạy | Quanh lifecycle của mỗi HTTP exchange |
| Bounded queue/backpressure | Consumer chậm hoặc số jobs pending quá lớn | Giữa page producer và downstream processor |

Đừng thay cả ba bằng một `ThreadPoolExecutor` nhiều threads, một `Flux.parallel()` hoặc một `Semaphore` duy nhất.

## 7. Các thuật toán điều tiết tốc độ

### 7.1. Fixed window counter

Giới hạn 120 calls trong phút lịch:

```text
03:00:00 ... 03:00:59 -> max 120 calls
03:01:00 ... 03:01:59 -> max 120 calls
```

Ưu điểm: đơn giản, dễ lưu counter phân tán. Nhược điểm: có thể cho 120 calls cuối phút và 120 calls đầu phút tiếp theo, tạo burst 240 requests gần như liền nhau. Nếu provider dùng sliding window, local fixed window không bảo vệ đủ.

### 7.2. Sliding window

Mỗi thời điểm kiểm tra requests trong đúng N giây vừa qua:

```text
At t=60s, count requests during (0, 60]
At t=61s, count requests during (1, 61]
```

Phù hợp khi provider thực thi sliding window nhưng cần data structure/event log hoặc approximate counters. Phải rõ thời điểm tính request (admission, arrival tại provider, hay completed) vì network delay và retry làm lệch.

### 7.3. Token bucket

Token được nạp với tốc độ `r` cho tới capacity `B`; mỗi request tốn `cost` token. Điều kiện:

\[
tokens(t+\Delta t)=\min(B,tokens(t)+r\Delta t)
\]

Khi request tới:

\[
tokens \ge cost \Rightarrow permit,\quad
tokens \gets tokens-cost
\]

Nếu chưa đủ token, request phải chờ/được xếp hàng hoặc reject local. Token bucket cho burst có giới hạn và average rate, nhưng **capacity B phải phù hợp burst allowance của provider**; không tự chọn `B=120` chỉ vì có 120 calls/min.

### 7.4. Leaky bucket / pacing

Tốc độ phát requests ra được làm phẳng:

```text
Incoming jobs: |||||||||||||||
Permitted starts: |---|---|---|---|---|
```

Pacing thận trọng giúp giảm nguy cơ 429 nếu provider không cho burst. Nhưng một job cần deadline ngắn có thể phải chờ queue lâu; cần admission rejection/deferred job policy thay vì xếp hàng vô hạn.

### 7.5. Weighted-cost limiter

Một API có thể tính:

```text
GET /items?limit=100      -> 1 unit
GET /items?limit=1000     -> 3 units
POST /export              -> 10 units
```

Nếu unit cost thay đổi theo page size, không thể dùng một permit per HTTP call để đảm bảo quota. Dispatcher phải biết `estimatedCost` trước gửi, đặt reservation phù hợp và reconcile actual cost nếu provider báo lại.

Không tự hoàn tiền tokens cho timeout nếu provider có thể đã tính phí request. **Refund/reconcile chỉ theo hợp đồng accounting**, không dựa vào client exception.

### 7.6. Chọn thuật toán theo provider

| Đặc tính provider | Khởi điểm thiết kế |
| --- | --- |
| RPS cố định, burst không rõ | Pacing dưới giới hạn, có buffer |
| RPS + burst rõ | Token bucket đúng refill/capacity |
| Rolling N-second cap | Sliding-window hoặc policy tương đương thận trọng |
| Minute + day quotas | Multi-window admission; ưu tiên budget sắp cạn |
| Weighted endpoint costs | Weighted/token cost units theo endpoint |
| Shared key nhiều replicas | Distributed coordinator/gateway/atomic store |
| Per-tenant + global | Hierarchical quotas và fairness |

Không có thuật toán nào tự xử lý đồng thời pagination correctness, response size, security hay retry semantics.

## 8. Phân bổ quota khi có nhiều jobs và tenants

Giả sử hai sync jobs và synchronous UI requests dùng cùng một provider key:

```text
provider total: 120 calls/min
  |- interactive requests (reserve 30/min)
  |- incremental sync     (target 50/min)
  |- full sync            (target 30/min)
  |- safety/retry buffer  (10/min)
```

Đây là **kế hoạch phân bổ**, không phải bốn pools độc lập tự cấp phép 120/min. Nếu traffic interactive thấp, có thể cho full sync mượn quota theo policy, nhưng phải giữ global cap.

### 8.1. Fairness và starvation

Một crawler full sync không được ăn hết permits khiến user-facing API bị 429. Có thể dùng:

- Weighted fair queue giữa các loại jobs.
- Reserved capacity cho business-critical reads.
- Per-tenant caps và global cap cùng lúc.
- Priority with aging để batch jobs không bị starve mãi.
- Deadline-aware admission: nếu thời gian chờ vượt SLA, từ chối/defer thay vì trả request chậm vô nghĩa.

Không thiết kế tuyệt đối ưu tiên realtime mà không có giới hạn; job đồng bộ có thể vĩnh viễn không hoàn thành. Cần SLA, lịch chạy và retry budget cho từng class.

### 8.2. Quota reservation và cancellation

Khi một request được cấp permit nhưng caller hủy **trước khi gửi**, có thể hoàn lại local reservation nếu hệ thống biết chắc chưa khởi chạy. Khi đã gửi bytes, provider có thể tính quota dù response mất; không tự refund. Với distributed quota reservations, phải có TTL/lease và chính sách xử lý crashed worker.

### 8.3. Failed reads cũng tiêu tốn budget

Một số providers tính 4xx, 5xx, timeout, auth failure hoặc 429 vào quota; số khác tính khác. Vì vậy:

- Mọi outbound attempt phải được ghi nhận.
- Không mở vòng retry vô tận trên 401 vì vừa tốn quota vừa có thể làm khóa account.
- Không giả định một 304 revalidation hoặc một page rỗng là miễn phí.
- Nếu provider cho cost header, dùng để điều chỉnh future budget theo contract.

### 8.4. Admission và queue giới hạn

Một global limiter 100 calls/phút nhưng có 10.000 pending jobs sẽ tạo queue vài giờ. Cần:

1. Maximum waiting jobs và bytes in memory.
2. Per-job deadline và priority.
3. Quy tắc từ chối `429/503` ở **service của mình** hoặc trả `202 Accepted` cho durable async jobs theo contract.
4. Cancellation propagation từ caller để gỡ job không còn cần.
5. Metrics queue wait, rejected/deferred và estimated completion.

**“Tôn trọng quota” không có nghĩa giữ mọi request treo chờ mãi.**

## 9. Retry đúng cách sau 429, 503 và lỗi transport

### 9.1. Phân biệt retry delay và quota admission

Retry một GET bị 429 phải vượt qua **hai cổng**:

1. **Retry policy:** lỗi có retry được không, còn attempts/deadline không, phải chờ `Retry-After` bao lâu?
2. **Quota admission:** tại thời điểm chuẩn bị retry, pool đã cấp permit cho request mới chưa?

Không lấy việc `Retry-After` đã hết làm bằng chứng có thể bắn cùng lúc 100 requests. Khi một đợt 429 kết thúc, mọi jobs phải **đi qua shared limiter lần nữa**.

### 9.2. Exponential backoff có jitter

Nếu provider không gửi `Retry-After` nhưng error được xem transient, một fallback:

\[
cap_n=\min(cap_{max},base\times2^{n-1})
\]

\[
delay_n \sim Uniform(0,cap_n)
\]

Ví dụ `base=250ms` và `cap_max=4s`; jitter giúp tránh nhiều clients retry đồng loạt. Nhưng local backoff không được vi phạm yêu cầu tối thiểu do provider gửi trong `Retry-After`.

### 9.3. Retry-After là giới hạn thời gian **không được retry sớm hơn**

Giả sử response:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

Nếu remaining operation deadline chỉ còn 4 giây, **không** ngủ 4 giây rồi retry. Phải dừng/defer operation vì không thể tôn trọng 30 giây mà vẫn hoàn thành trong deadline. Với full sync kéo dài hàng giờ, có thể checkpoint rồi schedule lại sau reset trong durable job.

### 9.4. Nhiều tầng retry: một retry budget dùng chung

```text
Application retry: 3 attempts
HTTP library follow-up: up to 2 possible sends
Proxy retry: up to 2 attempts
=> Actual origin hits can exceed the application's count
```

Không nhân con số một cách máy móc để suy đúng số vì không phải mọi tầng luôn retry, nhưng **retry amplification** là rủi ro thực. Chọn nơi sở hữu retry và kiểm thử số request origin nhận trên môi trường tương đương.

### 9.5. Hủy và deadline

Nếu inbound caller disconnect hoặc job bị cancel:

- Không schedule page request/retry mới.
- Cancel HTTP futures/publishers còn in-flight theo khả năng transport.
- Release concurrency permits và bounded queue slots.
- Không bỏ qua dữ liệu đã commit/checkpoint.
- Có thể còn HTTP requests đang xử lý ở provider: cancellation không rollback server.

Nếu xử lý nền phải tiếp tục sau caller disconnect, nó phải là **durable job có ownership riêng**, không phải một `subscribe()` không ai quản lý.

## 10. Kiến trúc một bộ điều phối đọc theo quota

```mermaid
sequenceDiagram
    participant J as Pagination job
    participant Q as Shared quota coordinator
    participant B as Bulkhead / in-flight
    participant H as HTTP client
    participant P as Provider API
    participant S as Persistent sink
    J->>Q: Request permit(key, endpoint, cost, deadline)
    Q-->>J: Permit at scheduled time
    J->>B: Acquire concurrency slot
    B-->>J: Slot granted
    J->>H: GET current page
    H->>P: HTTP GET
    alt 200 page
        P-->>H: Page + nextCursor + quota headers
        H-->>J: Parsed Page
        J->>S: Validate, dedupe, commit, checkpoint
        S-->>J: Durable ACK
        J->>Q: Observe quota state, release slot
        J->>J: Next cursor if any
    else 429
        P-->>H: 429 + Retry-After
        H-->>J: Throttled outcome
        J->>Q: Cool down quota pool
        J->>J: Retry same page later, if allowed
    end
```

### 10.1. Permit nên được cấp khi nào?

Một thiết kế hợp lý:

- Dùng bounded admission queue để chờ quota.
- Không giữ HTTP connection, response buffer hoặc worker chờ vài phút.
- Với concurrency slot khan hiếm, **không giữ slot khi chờ Retry-After**.
- Tại thời điểm thực gửi, bảo đảm cả quota và concurrency còn hợp lệ.
- Nếu reservation được cấp trước nhưng schedule trễ/cancel, có quy tắc xử lý permit chưa dùng.

Không có một thứ tự acquire universal cho mọi thư viện. Nếu lấy quota token rồi chờ semaphore quá lâu, token có thể bị lãng phí hoặc gửi quá muộn; nếu lấy semaphore rồi chờ quota 10 phút, slot bị giữ. Một coordinator có thể giữ quyền **chỉ khi dispatch** hoặc dùng leases/reservation có thời hạn.

### 10.2. State machine của từng trang

```text
PAGE_READY
  -> WAIT_QUOTA
  -> WAIT_IN_FLIGHT
  -> REQUEST_RUNNING
  -> PAGE_RECEIVED
  -> VALIDATED
  -> COMMITTED
  -> CHECKPOINTED
  -> NEXT_PAGE

REQUEST_RUNNING -> THROTTLED_429 -> WAIT_QUOTA
REQUEST_RUNNING -> TRANSIENT_ERROR -> BACKOFF -> WAIT_QUOTA
REQUEST_RUNNING -> NON_RETRYABLE_ERROR -> FAILED
ANY_PENDING_STATE -> CANCELLED / DEADLINE_EXCEEDED
```

Không advance cursor ngay khi nhận 200 nếu write downstream có thể fail. **Checkpoint chỉ sau khi dữ liệu page đã được ghi bền vững** theo exactly-once-at-sink/idempotent-upsert design; nếu crash giữa commit/checkpoint, retry cùng page phải xử lý duplicates an toàn.

### 10.3. Một provider key có thể bị dùng ở nhiều ứng dụng

Nếu API key chia sẻ cả với các services ngoài cluster mà bạn không kiểm soát, local/distributed limiter chỉ thấy một phần traffic. Header remaining/429 từ provider phải được dùng để **throttle lại** và nên phối hợp ownership/credential partition với partner/team khác.

### 10.4. Quota policy là dữ liệu vận hành

Policy nên có:

```yaml
# Ví dụ cấu hình logic, không phải Kubernetes manifest chuẩn.
provider: catalog-partner
quotaIdentity: catalog-api-key-prod
limits:
  - scope: api-key
    units: requests
    max: 120
    window: 60s
  - scope: api-key
    units: requests
    max: 10000
    window: 24h
concurrency:
  maxInFlight: 4
pagination:
  maxPageSize: 100
  maxPagesPerJob: 10000
safetyReserve:
  fraction: 0.20
retry:
  maxAttempts: 3
  honorRetryAfter: true
```

Đây là **policy model minh họa**, không giả định mọi provider reset theo chu kỳ 24 giờ hay có đúng tên trường này. Với hạn mức “mỗi ngày”, reset có thể theo UTC midnight, timezone, rolling 24h hoặc billing day; phải dùng contract chính thức.

## 11. Java 17: phân tích Retry-After không đoán đơn vị

Một utility nhỏ có thể parse **hai dạng chuẩn** của `Retry-After` mà không dùng `X-RateLimit-Reset` làm thời gian chờ tùy tiện.

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String raw, Instant receivedAt) {
        if (raw == null || raw.isBlank()) {
            return Optional.empty();
        }
        String value = raw.trim();

        if (value.matches("[0-9]+")) {
            try {
                return Optional.of(
                        Duration.ofSeconds(Long.parseLong(value)));
            } catch (NumberFormatException ex) {
                return Optional.empty();
            }
        }

        try {
            Instant retryAt = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration left = Duration.between(receivedAt, retryAt);
            return Optional.of(left.isNegative()
                    ? Duration.ZERO
                    : left);
        } catch (DateTimeParseException ex) {
            return Optional.empty();
        }
    }
}
```

**Phạm vi:** đây là ví dụ parser cho HTTP-date/delta-seconds, chưa phải scheduler production. Nó dùng clock tại client nhận response; hệ thống thực phải xem `Date`, độ trễ mạng, clock skew, giá trị cực lớn và provider contract. Không đưa values âm/lỗi vào timer; không bỏ qua header chỉ vì local backoff nhỏ hơn.

### 11.1. Không rút ngắn Retry-After để “vừa deadline”

```java
Duration requiredWait = RetryAfterParser.parse(
        "30", Instant.now()).orElse(Duration.ofSeconds(1));
Duration remaining = Duration.ofSeconds(4);

if (requiredWait.compareTo(remaining) >= 0) {
    // Không retry trong operation này; checkpoint/defer nếu job durable.
}
```

Sai lầm thường gặp:

```java
// SAI: biến minimum wait 30s thành 4s, rồi vẫn gửi retry.
Duration actual = requiredWait.compareTo(remaining) < 0
        ? requiredWait
        : remaining;
```

Nếu remaining không đủ, dừng/defer; không được coi việc ngủ `remaining` giây là đã tôn trọng `Retry-After` dài hơn.

### 11.2. Test parser bằng clock cố định

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class RetryAfterParserTest {
    @Test
    void deltaSeconds() {
        assertEquals(
                Duration.ofSeconds(12),
                RetryAfterParser.parse(
                        "12", Instant.EPOCH).orElseThrow());
    }

    @Test
    void httpDate() {
        Instant received = Instant.parse(
                "2026-12-11T03:04:48Z");
        assertEquals(
                Duration.ofSeconds(12),
                RetryAfterParser.parse(
                        "Fri, 11 Dec 2026 03:05:00 GMT",
                        received).orElseThrow());
    }

    @Test
    void malformedInputHasNoAssumedDelay() {
        assertTrue(RetryAfterParser.parse(
                "tomorrow maybe", Instant.EPOCH).isEmpty());
    }
}
```

Khi parse thất bại, retry policy phải có fallback được xác định và giới hạn attempts, không mặc định retry ngay lập tức. **HTTP-date phải là ngày có đúng thứ trong tuần** khi parse bằng formatter nghiêm ngặt.

## 12. Local rate limiter với Resilience4j: một process, một quota identity

Resilience4j cung cấp rate limiter để giới hạn permissions ở JVM. Ví dụ một **local conservative pacing**:

```java
import java.time.Duration;
import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.ratelimiter.RateLimiterConfig;

RateLimiterConfig config = RateLimiterConfig.custom()
        .limitForPeriod(1)
        .limitRefreshPeriod(Duration.ofMillis(650))
        .timeoutDuration(Duration.ZERO)
        .build();

RateLimiter localLimiter = RateLimiter.of(
        "catalog-key-prod", config);

if (!localLimiter.acquirePermission()) {
    // Reject/defer locally; DO NOT send HTTP request.
}
```

Ở cấu hình này, lý thuyết trung bình tối đa khoảng `60.000/650 ≈ 92` permissions/phút trên **một limiter instance**, thấp hơn ví dụ provider 120/phút; có safety margin. Cách refill theo periods của thư viện có thể cho timing gần ranh giới khác spacing từng mili-giây, vì thế cần test với quota thực.

**Giới hạn nghiêm trọng:**

- Nếu có 4 JVM dùng cùng API key và mỗi JVM có limiter này, tổng lý thuyết có thể ~368 calls/phút.
- Một application tạo mới limiter theo từng page/request sẽ reset hạn mức và mất mọi ý nghĩa.
- Limiter địa phương không biết các jobs ngoài process hoặc service khác đang dùng cùng key.
- `acquirePermission()` trả false khi không có permit (`timeoutDuration=ZERO`); caller phải **defer có bounded queue** hoặc trả local rejection, không quay `while(true)` busy-spin.
- Permit không tự bảo vệ maximum concurrent requests; thêm bulkhead.

### 12.1. Tách local admission failure khỏi HTTP 429

```text
LOCAL_RATE_LIMITED
  Request chưa gửi; không có HTTP status từ provider.

PROVIDER_429
  Request đã tới provider/proxy; response HTTP 429 được nhận.
```

Metrics, retry policy và điều phối reset khác nhau. Không tạo một `WebClientResponseException.TooManyRequests` giả để biểu diễn local permit rejection.

### 12.2. Có thể dùng decorator/operator, nhưng phải hiểu thời điểm cấp permit

Resilience4j có decorators dành cho synchronous và Reactor publishers qua các modules thích hợp. Khi dùng `RateLimiterOperator`, kiểm tra permit được kiểm tra vào subscription nào, `timeoutDuration` có block worker không, và error type khi không cấp permit. **Đặt limiter tại HTTP attempt**, không chỉ quanh construction một `Mono` lạnh mà caller có thể subscribe nhiều lần.

Thư viện version và Spring integration có thể thay đổi chi tiết API; kiểm tra tài liệu đúng version/BOM. Ví dụ ở mục này có mục đích minh họa local limiter, chưa thay thế rate coordinator phân tán.

## 13. JDK HttpClient: paginator tuần tự có pacing và checkpoint

Với **một job, một cursor chain**, cách an toàn và dễ kiểm chứng là đọc tuần tự, **đợi sau mỗi trang**, kiểm tra max-pages và chỉ chuyển cursor sau khi ghi dữ liệu bền vững.

### 13.1. DTO và sink contract

```java
import java.util.List;

public record Product(String id, String name) {}

public record ProductPage(
        List<Product> items,
        String nextCursor,
        boolean hasMore) {}

@FunctionalInterface
public interface PageSink {
    void persistAndCheckpoint(
            List<Product> items,
            String cursorUsed,
            String nextCursor) throws Exception;
}
```

`PageSink` phải xử lý duplicate IDs/idempotent upsert theo nghiệp vụ, và checkpoint bền vững cùng dữ liệu page (hoặc giao thức đảm bảo recovery không bỏ sót). Không chỉ tăng biến `pageNumber` trong RAM rồi gọi đó là checkpoint.

### 13.2. Paginator một worker, đọc tuần tự

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.TimeUnit;

public final class SequentialCatalogReader {
    private final HttpClient http;
    private final ObjectMapper json;
    private final String approvedBaseUrl;

    public SequentialCatalogReader(
            HttpClient http,
            ObjectMapper json,
            String approvedBaseUrl) {
        this.http = http;
        this.json = json;
        this.approvedBaseUrl = approvedBaseUrl;
    }

    public void readAll(PageSink sink) throws Exception {
        Set<String> seen = new HashSet<>();
        String cursor = null;
        int maxPages = 10_000;

        for (int pageNumber = 1;
             pageNumber <= maxPages; pageNumber++) {

            URI uri = buildUri(cursor);
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5))
                    .header("Accept", "application/json")
                    // Token của đúng API audience được thêm bởi auth layer.
                    .GET()
                    .build();

            HttpResponse<String> response = http.send(
                    request, HttpResponse.BodyHandlers.ofString());

            if (response.statusCode() == 429) {
                throw new QuotaDepletedException(
                        response.headers().firstValue(
                                "Retry-After").orElse(null),
                        cursor);
            }
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Unexpected HTTP status: "
                        + response.statusCode());
            }

            ProductPage page = json.readValue(
                    response.body(), ProductPage.class);
            if (page == null || page.items() == null) {
                throw new IOException("Invalid page payload");
            }
            if (page.hasMore() &&
                    (page.nextCursor() == null
                     || page.nextCursor().isBlank())) {
                throw new IOException(
                        "hasMore but nextCursor is missing");
            }
            if (page.hasMore() &&
                    !seen.add(page.nextCursor())) {
                throw new IOException("Pagination cursor loop");
            }

            // Persist page and checkpoint BEFORE advancing cursor.
            sink.persistAndCheckpoint(
                    page.items(), cursor, page.nextCursor());

            if (!page.hasMore()) {
                return;
            }
            cursor = page.nextCursor();

            // Conservative per-job pacing AFTER previous page completed.
            // Blocking sleep is acceptable ONLY on a dedicated worker.
            TimeUnit.MILLISECONDS.sleep(650);
        }

        throw new IOException("Maximum page count exceeded");
    }

    private URI buildUri(String cursor) {
        String path = approvedBaseUrl + "/v1/products?limit=100";
        if (cursor != null) {
            path += "&cursor=" + URLEncoder.encode(
                    cursor, StandardCharsets.UTF_8);
        }
        return URI.create(path);
    }
}
```

Exception đơn giản để controller/job scheduler có thể phân biệt quota throttling với lỗi payload:

```java
public final class QuotaDepletedException extends RuntimeException {
    private final String retryAfter;
    private final String cursor;

    public QuotaDepletedException(
            String retryAfter, String cursor) {
        super("Upstream quota depleted");
        this.retryAfter = retryAfter;
        this.cursor = cursor;
    }

    public String retryAfter() { return retryAfter; }
    public String cursor() { return cursor; }
}
```

### 13.3. Giới hạn của ví dụ

Code này minh họa **cách tổ chức một cursor chain**, không phải production-wide limiter:

- `approvedBaseUrl` phải lấy từ allowlisted configuration và được kiểm tra scheme/host/port; không lấy từ user input hoặc untrusted next link.
- `URLEncoder` sử dụng form-style encoding cho **giá trị query**; phù hợp khi API dùng parser query tương thích, cần kiểm tra encoding/opaque cursor với provider. Không dùng `URLEncoder` cho toàn bộ URL hay path.
- `Thread.sleep(650)` đặt sau khi response/commit, thận trọng nhưng **không điều tiết** jobs ở JVM/replicas khác.
- Một cursor chain được đọc tuần tự, nên concurrency trên chính chain này là một.
- `ObjectMapper` cần version hỗ trợ Java records và JSON contract phải tương thích. Response body `ofString()` cần giới hạn size ở gateway/transport khi có dữ liệu không tin cậy.
- Không xử lý `Retry-After` bằng cách sleep ngay trong method; ném typed exception cho scheduler checkpoint và defer job.
- Không hiển thị authorization token; cần auth đúng audience/scope, timeout, TLS và response validation thực.
- `maxPages` là guardrail; khi vượt cap phải báo **job incomplete**, không đánh dấu sync thành công.
- Không có global quota coordinator; cần thêm một lớp trước HTTP attempt nếu nhiều jobs dùng chung key.

### 13.4. Không bỏ trang đã thành công khi gặp 429

Giả sử trang 1–27 đã được lưu, trang 28 bị 429. Scheduler phải checkpoint **cursor dùng cho trang 28** và `Retry-After`, không quay lại trang 1, cũng không advance sang trang 29 khi chưa nhận trang 28.

Nếu đã lưu trang 28 nhưng crash trước checkpoint, khi khôi phục có thể đọc lại trang 28. Đây là lý do cần idempotent upsert hoặc transactional sink/checkpoint, thay vì giả định “mỗi page chỉ xử lý đúng một lần”.

### 13.5. Khi cần HTTP retry cho JDK reader

Đặt một wrapper retry theo đúng thứ tự:

```text
same cursor
   -> wait for shared quota admission
   -> acquire in-flight slot
   -> send HTTP GET with per-attempt timeout
   -> release slot
   -> if 200: parse / validate / persist / checkpoint
   -> if 429: update pool cooldown, wait >= Retry-After
   -> if transient error: bounded jitter backoff
   -> retry SAME cursor if deadline & attempt budget permit
```

Không dùng một policy “retry mọi exception với 100 ms delay”: retry phải **lại đi qua quota admission**, không chạy bypass limiter.

## 14. Spring RestClient: gắn limiter tại thời điểm gọi

Trong một Spring service dùng `RestClient`, có thể giới hạn calls trước khi thực thi HTTP:

```java
import io.github.resilience4j.ratelimiter.RateLimiter;
import java.util.concurrent.Semaphore;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public final class CatalogRestGateway {
    private final RestClient rest;
    private final RateLimiter localLimiter;
    private final Semaphore inFlight = new Semaphore(4, true);

    public CatalogRestGateway(
            RestClient rest, RateLimiter localLimiter) {
        this.rest = rest;
        this.localLimiter = localLimiter;
    }

    public ProductPage fetchPage(String cursor) {
        if (!inFlight.tryAcquire()) {
            throw new LocalBusyException();
        }

        try {
            if (!localLimiter.acquirePermission()) {
                throw new LocalQuotaRejectedException();
            }

            return rest.get()
                    .uri(builder -> {
                        builder.path("/v1/products")
                                .queryParam("limit", 100);
                        if (cursor != null) {
                            builder.queryParam("cursor", cursor);
                        }
                        return builder.build();
                    })
                    .retrieve()
                    .body(ProductPage.class);
        } catch (RestClientResponseException ex) {
            if (ex.getStatusCode().value() == 429) {
                // Report headers/status to shared quota coordinator.
                // Do not retry immediately inside this method.
            }
            throw ex;
        } finally {
            inFlight.release();
        }
    }
}

final class LocalBusyException extends RuntimeException {}
final class LocalQuotaRejectedException extends RuntimeException {}
```

### 14.1. Tại sao ví dụ này chưa phải bộ điều phối hoàn chỉnh?

- `localLimiter` và `Semaphore` nằm trong một JVM; nhiều replicas vẫn có thể vượt quota toàn key.
- Khi `Semaphore.tryAcquire()` thất bại, caller nên được **defer có giới hạn** hoặc nhận local busy response; không spin/loop vô tận.
- Lấy concurrency slot trước rồi kiểm tra limiter nhanh (`timeoutDuration=ZERO`) tránh giữ slot trong khi chờ limiter. Nếu cấu hình limiter chờ blocking, cần tránh giữ slot quá lâu; thay bằng dispatcher/asynchronous reservation.
- Catch `429` chỉ báo cho coordinator, chưa tự phân tích reset headers.
- `RestClient` có thể dùng JDK/Apache HC5 request factory; cần timeout, proxy, TLS, pooling và response body cleanup.
- Không dùng endpoint-specific token rộng hoặc tự follow next URL từ provider mà bỏ allowlist.
- `ProductPage` dùng chung DTO ở mục 13; trong dự án thật đặt mỗi Java class ở file thích hợp và import package đúng.

### 14.2. Tại sao không bọc mỗi RestClient call trong 5 retries?

Nếu mỗi HTTP request tới page 28 tạo 5 attempts, một cursor chain 500 pages có thể dùng đến 2.500 requests và làm cạn quota nhiều lần. Retry có giới hạn cần dựa vào lỗi transient, `Retry-After`, deadline, phép cấp quota mới và retry budget **cho cả job**, không chỉ method call.

### 14.3. Nếu có 200 pages cần đọc nhanh hơn

Chỉ tăng thread count giúp với **independent partitions** hoặc offset pages không có ordering dependency, nhưng phải dùng cùng shared quota. Với single cursor chain, nút thắt có thể là response latency và thứ tự cấp cursor, không phải thiếu threads. Không biến một serial cursor into parallel requests với cursor chưa được server cấp.

## 15. Spring WebClient: đọc tuần tự, pacing không chặn event-loop

Với reactive HTTP client, tránh `Thread.sleep` và `Future.get` trên event-loop. `Mono.delay` có thể trì hoãn subscription tới network publisher **mà không chặn thread**; tuy nhiên một delay ở **mỗi job riêng** không tạo global rate limiting nếu nhiều jobs chạy đồng thời.

### 15.1. Reactive fetch của một trang

```java
import java.time.Duration;
import io.github.resilience4j.ratelimiter.RateLimiter;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveCatalogReader {
    private final WebClient client;
    private final RateLimiter localLimiter;
    private final ReactivePageSink sink;

    public ReactiveCatalogReader(
            WebClient client,
            RateLimiter localLimiter,
            ReactivePageSink sink) {
        this.client = client;
        this.localLimiter = localLimiter;
        this.sink = sink;
    }

    private Mono<ProductPage> fetchPage(String cursor) {
        return Mono.defer(() ->
                // Conservative delay between pages of THIS job only.
                Mono.delay(Duration.ofMillis(650))
                        .then(Mono.defer(() -> {
                            // Permission immediately before exchange.
                            if (!localLimiter.acquirePermission()) {
                                return Mono.<ProductPage>error(
                                        new LocalQuotaRejectedException());
                            }
                            return client.get()
                                    .uri(builder -> {
                                        builder.path("/v1/products")
                                                .queryParam("limit", 100);
                                        if (cursor != null) {
                                            builder.queryParam(
                                                    "cursor", cursor);
                                        }
                                        return builder.build();
                                    })
                                    .retrieve()
                                    .bodyToMono(ProductPage.class);
                        })));
    }

    public Mono<Void> crawl(String cursor, int pagesDone) {
        return Mono.defer(() -> {
            if (pagesDone >= 10_000) {
                return Mono.error(
                        new IllegalStateException("Page cap exceeded"));
            }

            return fetchPage(cursor)
                    .flatMap(page -> {
                        if (page.items() == null) {
                            return Mono.error(
                                    new IllegalStateException(
                                            "Invalid page content"));
                        }
                        if (page.hasMore()
                                && (page.nextCursor() == null
                                    || page.nextCursor().isBlank())) {
                            return Mono.error(
                                    new IllegalStateException(
                                            "Missing next cursor"));
                        }

                        return sink.persistAndCheckpoint(
                                page, cursor)
                                .then(Mono.defer(() ->
                                        page.hasMore()
                                                ? crawl(page.nextCursor(),
                                                        pagesDone + 1)
                                                : Mono.empty()));
                    });
        });
    }
}

interface ReactivePageSink {
    Mono<Void> persistAndCheckpoint(
            ProductPage page, String cursorUsed);
}
```

### 15.2. Cách đọc code

- `Mono.defer` tạo pipeline theo subscription, không gọi mạng khi chỉ khai báo `Mono`.
- `Mono.delay` trì hoãn việc subscribe tới WebClient publisher, không dùng blocking `sleep`.
- Local limiter với zero timeout kiểm tra permit trước request; nếu không có, phát **local admission error**, không tạo HTTP attempt.
- Mỗi trang chỉ bắt đầu **sau khi `sink.persistAndCheckpoint` hoàn tất**; đây là khác biệt với pipeline fetch-ahead không kiểm soát.
- `crawl` không tự `subscribe()`; controller/job owner subscribe một lần theo lifecycle được quản lý.
- Nếu nhận 429, mặc định `retrieve` biến thành `WebClientResponseException.TooManyRequests`; coordinator bên ngoài cần xử lý Retry-After, update global cooldown và chạy lại **same cursor** sau khi được cấp permit.
- Checkpoint phải durable/idempotent; `ReactivePageSink` là hợp đồng do ứng dụng triển khai, không được dùng `Mono.fromRunnable` có blocking database I/O trên event-loop.

### 15.3. Điểm chưa hoàn chỉnh và những giới hạn bắt buộc bổ sung

Đây là ví dụ **một cursor chain của một job**, không phải production distributor:

1. Chưa có distributed limiter, nên nhiều replicas/jobs vẫn có thể vượt pool chung.
2. Cần **global retry budget và Retry-After scheduling**, không thêm `.retry(1000)` vào toàn `crawl`.
3. Chưa có seen-cursor set; production phải phát hiện cursor lặp hoặc dùng checkpoint/progress detection.
4. Nếu page vượt memory max hoặc JSON quá lớn, cần buffer/body size limits.
5. Nếu provider trả `hasMore=true` với cùng cursor hiện tại, có nguy cơ vòng lặp; kiểm tra equality và terminal state.
6. Cần request/response timeout, TLS, egress allowlist, scoped token và graceful cancellation.
7. Recursive composition ở số trang rất lớn cần kiểm thử memory/call-stack behavior theo Reactor version; có thể dùng stateful iterative orchestration để kiểm soát tốt hơn.
8. `Mono.delay(650ms)` mỗi job làm chậm job nhưng không kiểm soát rate của 50 jobs; cần **shared admission** hoặc quota gateway.

### 15.4. Một cách khác: expand cho single cursor chain

Với APIs mà đọc page không cần đợi persist xong trước khi tìm next cursor:

```java
Flux<ProductPage> pages =
        fetchPage(null)
                .expand(page -> page.hasMore()
                        ? fetchPage(page.nextCursor())
                        : Mono.empty());
```

`expand` có thể tạo publisher cho trang tiếp khi nhận page; nó **không mặc nhiên chờ side-effect persist** ở downstream. Với checkpoint consistency bắt buộc, dùng `concatMap` với commit barriers hoặc cấu trúc `crawl` phía trên để không đọc trước khi ghi bền vững.

### 15.5. Dùng `flatMap(..., concurrency)` đúng chỗ

Với nhiều partitions độc lập (ví dụ tenant A, B, C có separate cursors):

```java
Flux.fromIterable(partitions)
        .flatMap(partition -> crawl(
                        partition.startCursor(), 0),
                3);
```

Giới hạn concurrency 3 trong `flatMap` chỉ điều khiển **số chains active trong pipeline này**; nó không bảo đảm giới hạn đồng thời 4 của provider khi còn jobs khác đang chạy. Mỗi network attempt vẫn phải đi qua **shared quota và in-flight gate**.

### 15.6. Reactive rate-limit operator không thay HTTP 429 handling

Nếu dùng Resilience4j Reactor integration như `RateLimiterOperator`:

```java
// Minh họa vị trí áp local limiter ở mỗi HTTP attempt.
Mono<ProductPage> onePage = webClient.get()
        .uri("/v1/products?limit=100")
        .retrieve()
        .bodyToMono(ProductPage.class)
        .transformDeferred(
                io.github.resilience4j.reactor.ratelimiter.operator
                        .RateLimiterOperator.of(localLimiter));
```

Đảm bảo dependency `resilience4j-reactor` đúng version và kiểm tra API/behavior đã dùng. Operator điều tiết subscription trong **một process**, có thể phát local `RequestNotPermitted` nếu không có permit. Nó không tự parse `Retry-After` hoặc hợp nhất quota của nhiều replicas. Với WebClient, local rejection nên được defer/queue ở tầng job, không retry bằng zero-delay spin.

## 16. Distributed rate limiting: không cấp toàn bộ quota cho mỗi replica

### 16.1. Các mô hình điều phối

| Kiến trúc | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Một worker điều phối mọi reads qua một queue | Dễ biết tổng attempts và cursor ownership | Cần HA và tránh bottleneck |
| Egress quota gateway dùng chung | Một nơi kiểm soát requests, TLS/auth/proxy | Thêm hop/chi phí vận hành |
| Shared token bucket trong Redis/DB | Nhiều replicas lấy permit chung | Cần atomicity, TTL/clock, failure strategy |
| Token lease phân bổ quotas cho replicas | Giảm roundtrip đến central store | Cần chống oversubscription và thu hồi lease |
| Per-replica static partition (tổng ≤ provider) | Đơn giản khi replica count cố định | Kém linh hoạt, scaling làm sai nếu quên cập nhật |

**Quy tắc:** một provider quota identity phải có **một điểm accounting logic**, cho dù được triển khai nhiều node. Không để mỗi node tự nghĩ quota toàn key thuộc về riêng mình.

### 16.2. Shared token bucket cần transaction nguyên tử

Một request có thể tiêu tốn đồng thời:

```text
key.minute   : 1 unit
key.day      : 1 unit
tenant.minute: 1 unit
endpoint.cost: 3 units
```

Không nên trừ từng counter bằng bốn calls rời rạc, rồi một bước lỗi ở giữa khiến state không đồng nhất. Cần một transaction/script/atomic operation cho tất cả dimensions cần kiểm tra và cập nhật, hoặc một protocol reservation có rollback/compensation rõ ràng.

Nếu dùng Redis Lua/function/transaction, kiểm tra hash slots/cluster restrictions, server time, TTL/counter reset và atomicity thật. **Không dùng cách đọc `GET` rồi `INCR` ở hai network calls** để điều phối quota cạnh tranh cao.

### 16.3. In-flight permits qua distributed leases

Quota “4 requests concurrently” cần đếm lifecycle requests đang xử lý. Nếu replica crash sau khi acquire mà không release, permit có thể bị giữ mãi. Nếu lease hết hạn nhưng request thực vẫn chạy, provider có thể thấy 5 concurrent calls.

Một thiết kế production phải cân nhắc:

- Lease TTL được chọn theo request maximum duration.
- Renew hoặc watchdog khi request hợp lệ kéo dài.
- Fencing/version để tránh release lease của request khác.
- Idempotent release trên complete/error/cancel.
- Quan sát stuck leases và cleanup crash recovery.
- Khả năng provider vẫn đang xử lý request sau local cancellation.

Một simple `Redis INCR/DECR` không có recovery thường chưa đủ cho strict global concurrency cap.

### 16.4. Khi central store tạm unavailable

Các lựa chọn phụ thuộc risk appetite:

1. **Fail closed:** tạm dừng/defer new HTTP dispatch, giữ job durable.
2. **Degraded safe quota:** mỗi replica có quota lease nhỏ đã được cấp trước, không vượt tổng leased amount.
3. **Manual override có phê duyệt:** trong một tình huống production đặc biệt với bảo vệ khác.

**Không fail open bằng cách mỗi replica tự cấp 120/min** vì đó chính là nguyên nhân gây vượt quota. Khi coordinator hồi phục, phải reconcile leases và reset semantics.

### 16.5. Provider 429 phải cập nhật tất cả workers

Giả sử instance A nhận 429 với `Retry-After: 30`, nhưng instance B, C và D vẫn gửi requests bằng local timers. Cùng key sẽ tiếp tục bị throttled.

Cần đưa observation vào **shared quota state**:

```text
quotaIdentity = catalog-api-key-prod
cooldownUntil = provider-safe-time
reason = PROVIDER_429
window = documented-provider-window
source = instance-A
```

Mọi workers thuộc cùng quota identity phải tôn trọng cooldown và được đánh thức dần theo pacing/fairness khi cooldown kết thúc. Một 429 của tenant-specific pool không nhất thiết dừng những tenants khác có quota độc lập — xác định scope từ contract.

### 16.6. Headers đến không theo thứ tự

Request A gửi trước, response A chậm; request B gửi sau và trả trước:

```text
t=1s: response B -> Remaining=4
t=2s: response A -> Remaining=5   (observation cũ)
```

Nếu coordinator gán `remaining = latest response received`, nó **tăng** quota từ 4 lên 5 dù A quan sát state cũ. Với cùng window, cần rules bảo thủ, request/observation sequencing, server reset identifiers và concurrency-safe updates. Không đơn giản `Math.max(current,observed)`.

Trong một window ổn định, lấy thông tin chặt hơn có thể an toàn hơn nhưng dễ underutilize; khi reset thật sự sang window mới, phải biết cách chuyển state, không giữ forever remaining nhỏ của window cũ.

### 16.7. Quota shared bởi bên ngoài ứng dụng

Nếu cùng API key do một batch service khác hoặc SaaS integration khác sử dụng, central limiter của bạn vẫn không thấy toàn bộ calls. Hạn mức ghi trong docs chỉ là **upper bound**, cần chừa safety margin và điều chỉnh theo observed headers/429. Tốt hơn là dùng API keys riêng theo workload/tenant nếu nhà cung cấp hỗ trợ.

## 17. Đọc nhanh không được đánh đổi tính đầy đủ của dữ liệu

### 17.1. Concurrency và offset drift

Dataset được sắp xếp theo thời gian cập nhật. Bạn đọc:

```text
t0: offset=0, limit=100    -> ids 1..100
t1: provider chèn item ở đầu danh sách
t2: offset=100, limit=100  -> có thể lặp id 100, hoặc bỏ sót id khác
```

Tăng concurrency không giải quyết drift; có thể làm nó khó quan sát hơn. Ưu tiên:

- Cursor/snapshot token do server cung cấp.
- Stable ordering kèm tie-breaker duy nhất như (updatedAt, id).
- High-water mark và incremental sync đúng contract.
- Idempotent upsert/dedup tại sink.
- Reconciliation pass hoặc full sync định kỳ khi cần.

### 17.2. Cursor expiry vì chờ quota quá lâu

Một số cursors chỉ hợp lệ vài phút. Nếu job bị 429 và `Retry-After=600` giây, token có thể hết hạn. Không mãi retry same cursor nếu server trả 410/400 với “cursor expired”.

Policy cần biết:

1. Cursor TTL/snapshot validity.
2. Có API renew/resume từ checkpoint không?
3. Có thể restart từ high-water mark hoặc stable sort key không?
4. Nếu restart từ đầu, sink có dedupe và có bounded retry không?
5. Có cần báo “partial sync” thay vì đánh dấu completed?

### 17.3. Không đánh dấu sync xong nếu còn page bị lỗi

```text
page 1   -> stored
page 2   -> stored
page 3   -> 429
page 4   -> not requested
...
```

Trả kết quả “đồng bộ thành công” chỉ vì trang 1–2 đã ghi là sai. Kết quả job nên có status:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `RUNNING` | Đang đọc một hoặc nhiều pages |
| `THROTTLED` | Đang chờ quota reset/Retry-After |
| `PAUSED` | Tạm dừng theo điều hành hoặc backpressure |
| `PARTIAL` | Có dữ liệu nhưng chưa quét hết |
| `COMPLETED` | Đã nhận terminal pagination condition và commit tất cả pages hợp lệ |
| `FAILED` | Lỗi không thể phục hồi theo policy |
| `CANCELLED` | Job được hủy; phải biết checkpoint còn hiệu lực |

### 17.4. Checkpoint và exactly-once processing

Khi job restart:

```text
Read page at cursor C
Write 100 items successfully
CRASH before checkpoint next cursor D
Restart from C -> process same 100 items again
```

Nếu sink không idempotent, dữ liệu sẽ trùng. Cần transactional write + cursor checkpoint khi có thể, hoặc idempotent upsert theo stable item ID/version và safe replay. **Không dùng “HTTP GET là idempotent” để chứng minh sink cũng exactly-once.**

### 17.5. Lọc và tổng hợp có thể tiêu tốn quota ngoài dự kiến

Một job tổng hợp nhiều endpoints:

```text
GET /orders?page=...
For each order:
  GET /customers/{id}
  GET /payments/{id}
```

100 orders/page nhưng 2 secondary calls/order làm cost ~201 requests/page. Đây là **N+1 HTTP requests**, có thể phá quota dù paginator chỉ đếm một GET/page.

Giải pháp:

- Provider batch endpoints nếu có.
- Caching hợp lệ cho dữ liệu reference không nhạy cảm.
- Dedup IDs trước khi gọi detail endpoints.
- Projection/expand fields do provider hỗ trợ, có thể làm tăng cost units nên kiểm tra docs.
- Dùng shared rate admission cho **mọi HTTP calls**, không chỉ page list endpoint.

### 17.6. Không gộp lỗi 429 thành trang rỗng

Phản mẫu:

```java
try {
    return fetchPage(cursor);
} catch (QuotaDepletedException ex) {
    return new ProductPage(
            java.util.List.of(), null, false); // SAI
}
```

Code này khiến job kết thúc sớm và báo success, mất dữ liệu. 429 là **trạng thái tạm dừng/điều tiết**, không phải terminal pagination condition.

## 18. Observability: biết đã đọc bao nhiêu, tốn bao nhiêu quota

### 18.1. Metrics nên tách ba cấp

| Cấp | Metric gợi ý | Ý nghĩa |
| --- | --- | --- |
| Logical job | `sync_jobs_started/completed/partial/failed` | Job đồng bộ, không phải HTTP calls |
| Pagination | `pages_read_total` | Pages nhận và validated |
| Pagination | `page_checkpoint_lag` | Trang đã nhận nhưng chưa commit |
| Pagination | `items_read_total` | Số item records nhìn thấy |
| Pagination | `items_upserted_total` | Bản ghi mới/cập nhật thành công |
| Pagination | `duplicate_ids_total` | Duplicates do paging drift/replay |
| Pagination | `cursor_loop_total` | Cursor lặp hoặc không tiến triển |
| Provider quota | `quota_tokens_remaining` | Remaining theo scope/window được diễn giải |
| Provider quota | `quota_cost_units_total` | Estimated/confirmed cost units |
| Provider quota | `quota_wait_seconds` | Thời gian requests chờ permit |
| Provider quota | `provider_429_total` | HTTP 429 thực sự từ provider |
| Provider quota | `quota_local_rejected_total` | Local gate từ chối trước gửi |
| HTTP transport | `http_attempts_total` | Số requests thực khởi chạy |
| HTTP transport | `http_inflight` | Requests đang chờ response |
| HTTP transport | `http_latency_seconds` | Latency theo endpoint alias |
| Retry | `retry_attempts_total` | Attempts ngoài initial, theo lý do |
| Retry | `retry_after_wait_seconds` | Thời gian chờ do server yêu cầu |
| Queue | `waiting_jobs` / `queue_depth` | Bounded admission queue |
| Data safety | `partial_sync_age_seconds` | Độ trễ đồng bộ dữ liệu chưa đủ |

Tên metrics trong bảng là **đề xuất**, không phải có sẵn trong Micrometer/Resilience4j hoặc CDN. Chọn labels low-cardinality (`provider_alias`, `operation`, `status_class`, `quota_scope`, `reason`), tránh API key, raw cursor, user ID, raw URL hoặc Authorization header.

### 18.2. Quota dashboard tối thiểu

Một dashboard hữu ích có:

- Requests/min thực tế so với quota documented.
- Remaining/reset theo từng window khi provider gửi.
- 429 rate và duration của cooldown.
- Local quota rejections/deferred jobs.
- In-flight counts và provider concurrency cap.
- p50/p95/p99 page latency, byte sizes và decode time.
- Pages/hour và items/minute được commit.
- Retry amplification: HTTP attempts / successfully committed pages.
- Partial job age, cursor expiry, failures và backlog dự kiến.

Nếu 429 bằng 0 nhưng backlog tăng vô hạn, limiter có thể quá bảo thủ hoặc quota thực không đủ cho SLA. Nếu throughput cao nhưng duplicate/missing records tăng, vấn đề là correctness chứ không đơn thuần tuning limiter.

### 18.3. Log quyết định điều tiết, không log secrets

```json
{
  "event": "quota_admission_deferred",
  "provider": "catalog-partner",
  "operation": "catalog.page",
  "quota_scope": "api-key-minute",
  "reason": "RATE_LIMIT_REMAINING_LOW",
  "required_cost_units": 1,
  "retry_after_ms": 8000,
  "estimated_remaining_units": 0,
  "job_state": "THROTTLED",
  "trace_id": "redacted-correlation-id"
}
```

Không ghi literal token, API key, cursor query, raw `next` URL, PII hay response body. Cursor có thể encode snapshot/tenant/filter information và có khi là capability token; xử lý như dữ liệu nhạy cảm theo hợp đồng.

### 18.4. Đồng bộ qua nhiều replicas cần đo từ provider side

Một limiter local có thể báo ~90 requests/min cho mỗi replica. Provider lại thấy 350/min và trả 429. Bởi vậy đo:

1. Local admission decisions.
2. HTTP attempts per replica.
3. Tổng across replicas/service identities.
4. Provider response quota headers và 429.
5. Gateway/proxy actual outbound attempts nếu có.

Sự lệch giữa các góc nhìn có thể do retry ở proxy, multiple API keys, prefetch, auth token refresh hoặc request bị reset trước response.

### 18.5. Error budget và retry budget

Một hệ thống có thể đặt “không quá 10% quota pool dành cho retries”. Nếu quota 120/phút, 12 calls/minute retries là giới hạn soft trong ví dụ. Không để một provider outage khiến mọi quota units bị tiêu tốn bởi retries thay vì useful reads.

Khi vượt retry budget, job chuyển `THROTTLED/PAUSED/PARTIAL` và đợi phục hồi theo policy. **Không chỉ tăng max retries** để đạt throughput ngắn hạn.

## 19. Kiểm thử bộ điều tiết: fake clock và test quota semantics

### 19.1. Tách thuật toán cấp permit khỏi network

Một design có thể biểu diễn:

```java
public interface QuotaGate {
    /**
     * Không khởi chạy HTTP request trong method này.
     * Nếu không được cấp permit ngay, trả quyết định defer/reject.
     */
    QuotaDecision tryAcquire(
            String quotaIdentity,
            String operation,
            int costUnits);
}

sealed interface QuotaDecision
        permits QuotaAllowed, QuotaDeferred {}

record QuotaAllowed(String reservationId)
        implements QuotaDecision {}

record QuotaDeferred(
        java.time.Duration minimumWait,
        String reason)
        implements QuotaDecision {}
```

Implementation production phải phân biệt:

- Cost units có thể thay đổi sau response.
- Reservation expiry/leases nếu distributed.
- Multiple windows và endpoint/tenant scope.
- Clock source, concurrent atomicity và cancellation.
- Provider cooldown sau 429.

Test giả lập trên clock cố định giúp chứng minh các invariants mà không phải đợi một phút thời gian thực.

### 19.2. Invariants cần kiểm tra

Với một quota 5 requests/10s:

```text
At t=0:    5 eligible permits (nếu provider cho burst)
At t=1:    next permit denied/deferred
At t=9.9:  still denied within window
At t=10+:  reset/replenish according to provider algorithm
```

Một token bucket có burst=1 sẽ có outcome khác fixed window cho 5 requests tại t=0; **test phải mô tả algorithm đã chọn**, không dùng cùng expectations cho mọi limiter.

Các property/invariant tests:

- Không vượt cap trong một cửa sổ theo algorithm mô hình.
- Weighted cost 3 units trừ đúng 3, không phải 1.
- Request bị local reject không khởi chạy transport.
- Multi-dimensional admission chỉ allow khi **tất cả dimensions** còn phép.
- Concurrent threads không cấp trùng permit.
- Canceled reservation xử lý refund theo state rõ ràng.
- Reset time hoặc clock skew không làm counter âm/vô hạn.
- 429 cooldown được các requests sau tôn trọng.
- Queue bị giới hạn, không tích tụ vô hạn.
- Nhiều replicas cùng một coordinator không vượt provider identity budget.

### 19.3. Reactor VirtualTime kiểm tra pacing mà không ngủ thật

Đây là test **thời gian giữa các items trong một publisher**, không phải bằng chứng quota toàn provider:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactivePacingTest {
    @Test
    void emitsAtConservativeInterval() {
        StepVerifier.withVirtualTime(() ->
                Flux.range(1, 3)
                        .concatMap(n ->
                                Mono.delay(
                                        Duration.ofMillis(650))
                                    .thenReturn(n)))
                .expectSubscription()
                .expectNoEvent(Duration.ofMillis(649))
                .thenAwait(Duration.ofMillis(1))
                .expectNext(1)
                .expectNoEvent(Duration.ofMillis(649))
                .thenAwait(Duration.ofMillis(1))
                .expectNext(2)
                .expectNoEvent(Duration.ofMillis(649))
                .thenAwait(Duration.ofMillis(1))
                .expectNext(3)
                .verifyComplete();
    }
}
```

`StepVerifier.withVirtualTime` cần tạo publisher **trong supplier** để các timers dùng virtual scheduler. `concatMap` chờ item trước complete rồi mới chạy item tiếp, nên các emissions được cách nhau theo delay minh họa. Khi test WebClient thật, VirtualTime không tự điều khiển network timings; cần mock HTTP server và test tách biệt.

### 19.4. Test 429 không bị biến thành “hết trang”

Với reader JDK ở mục 13, dùng MockWebServer 4.x và một sink đếm commits:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.net.http.HttpClient;
import java.util.ArrayList;
import java.util.List;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class CatalogQuotaStopTest {
    @Test
    void upstream429StopsBeforeNextCursorAdvance()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setBody("""
                    {"items":[{"id":"A","name":"Item A"}],
                     "nextCursor":"cur-2","hasMore":true}
                    """));
        server.enqueue(new MockResponse()
                .setResponseCode(429)
                .addHeader("Retry-After", "10")
                .setBody("quota exhausted"));
        server.start();

        try {
            SequentialCatalogReader reader =
                    new SequentialCatalogReader(
                            HttpClient.newHttpClient(),
                            new ObjectMapper(),
                            server.url("").toString()
                                    .replaceAll("/+$", ""));
            List<String> committed = new ArrayList<>();

            QuotaDepletedException error = assertThrows(
                    QuotaDepletedException.class,
                    () -> reader.readAll(
                            (items, oldCursor, nextCursor) ->
                                    committed.add(nextCursor)));

            assertEquals("10", error.retryAfter());
            assertEquals("cur-2", error.cursor());
            assertEquals(List.of("cur-2"), committed);
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Test này có độ trễ thực ~650 ms do reader chủ động pacing. Nó chứng minh **trang đã commit và 429 kế tiếp không bị coi là terminal**; chưa chứng minh scheduler sau đó tôn trọng 10 giây `Retry-After` hoặc phối hợp quota đa replicas. Test URL loopback cố ý chỉ dành cho môi trường mock, không áp production egress allowlist lên host này.

### 19.5. Kịch bản 429→200 sau Retry-After

Một test tích hợp quota coordinator nên dùng:

```text
Origin response for page C, attempt 1:
  HTTP 429
  Retry-After: 8
Origin response for page C, attempt 2:
  HTTP 200
  nextCursor: D

Assert:
  - attempt 2 uses same cursor C.
  - no HTTP retry before minimum 8s in scheduler's modeled time.
  - attempt 2 goes through shared permit gate again.
  - page C sink commits once under idempotent semantics.
  - checkpoint advances to D only after successful commit.
  - if job deadline < 8s: no attempt 2; job deferred/partial.
```

Với test dùng fake clock, phân biệt **scheduler time** và **HTTP server wall time**; nếu cần xác minh real transmission gap, sử dụng monotonic capture tại proxy/mock server với margin đủ lớn.

## 20. Kiểm thử nhiều replicas, cursor và dữ liệu thay đổi

### 20.1. Shared quota across 4 replicas

Setup:

```text
Quota provider mock: 6 requests / 10s / shared-api-key
Replicas: A, B, C, D
Each replica: 100 pending page reads
Shared coordinator: same quotaIdentity
```

Expected:

- Không vượt 6 permitted dispatches/10s theo algorithm/window mock.
- Concurrent global acquisition không double-spend token.
- Một replica crash/restart không reset quota pool.
- Quota headers của provider được xử lý theo ordering/window; response muộn không tự tăng remaining sai.
- Nếu provider trả 429, tất cả replicas giảm/dừng admission cho quota identity đó.
- Nếu Redis/coordinator unavailable, failure mode đã chọn được test (fail-closed/degraded partition).
- Nếu key được rotate, identity/scope được migrate có kiểm soát, không vô tình cộng hai pools.

### 20.2. Cùng key, hai quota windows

Mock:

```text
limit A: 6 requests / 10 seconds
limit B: 12 requests / 60 seconds
```

Sau 12 requests đầu trong một phút, short window có thể reset nhiều lần nhưng **long window đã cạn**. Không gửi thêm requests cho tới khi long-window budget trở lại; test phải chứng minh multi-window gate, không chỉ kiểm tra short rate.

### 20.3. Weighted endpoints

```text
quota remaining = 5 units
GET page limit=1000 -> cost=3
GET item details   -> cost=1
POST export        -> cost=5
```

Nếu page dùng 3 units, còn 2 units; export cost 5 phải defer, detail cost 1 có thể được cấp nếu fairness/admission policy cho phép. Không lấy số calls còn lại làm số cost units khi provider có weighted costs.

### 20.4. Cursor loop và trang rỗng có next cursor

Test cases:

1. Page A → B → A: job fail với `CURSOR_LOOP` thay vì gọi vô hạn.
2. Page A rỗng nhưng `hasMore=true` và next=B: **không** kết thúc nếu contract quy định tiếp.
3. Page A `hasMore=true` nhưng next=null: fail data/protocol validation.
4. Page A `hasMore=false` và body hợp lệ: commit page rồi mark completed.
5. Page A next link tới host lạ: URI allowlist chặn trước gửi; không forward Authorization.

### 20.5. Crash giữa commit và checkpoint

Test:

```text
page C -> sink wrote 100 items
simulate crash before checkpoint to D
restart from cursor C
page C read again
```

Expected: final item count đúng và không có duplicate business side effects. Nếu sink không hỗ trợ idempotent upsert hoặc transaction, job phải có dedup/reconciliation strategy trước khi gọi dữ liệu “đủ”.

### 20.6. Provider chèn/xóa records trong offset pagination

Mock provider có thể thêm một item ở đầu trước khi request offset thứ hai. Assert:

- Nếu job dùng offset đơn giản, test phát hiện duplicate/omission thay vì âm thầm pass.
- Nếu provider hỗ trợ snapshot cursor/stable keyset, dùng nó.
- Có reconciler so sánh high-water mark/item IDs nếu API không cung cấp snapshot.
- Sau khi retry một trang, không tự tăng offset nếu page chưa commit.

### 20.7. HTTP transport và resource limits

Tình huống cần test với MockWebServer/HttpServer/fixture tương đương:

- Response 200 chậm và body lớn, decoder memory cap.
- TCP connect timeout, TLS hostname verification failure.
- 401 refresh token có giới hạn; 403 không retry.
- 429 + HTTP-date Retry-After.
- 503 + Retry-After, 502/504 transient errors.
- Reset giữa body; response JSON bị cắt, không checkpoint trang chưa validate.
- Redirect cross-origin; không gửi scoped token sang origin lạ.
- Canceled subscription/future; release connection/permit và không mở page tiếp.
- Quá nhiều concurrent jobs; bounded queue và local reject hoạt động.

Test càng nhiều lớp càng dễ xác định lỗi nằm ở **pagination, limiter, HTTP connector, proxy hay sink**; không nên gom tất cả thành một test integration duy nhất khó chẩn đoán.

## 21. Phản mẫu thường làm hết quota hoặc mất dữ liệu

### 21.1. Tạo limiter mới cho từng request

```java
// SAI: mỗi request có một quota pool mới.
RateLimiter limiter = RateLimiter.ofDefaults(
        "temp-" + java.util.UUID.randomUUID());
```

Một limiter có ý nghĩa khi **được chia sẻ** giữa các calls thuộc cùng quota identity. Tạo lại sẽ khiến trạng thái quota reset mỗi request.

### 21.2. Một limiter 120/min trên mỗi replica

**Sai:** “Có 4 replicas, mỗi replica dùng 120/min, vậy đã tôn trọng provider 120/min.”  
**Đúng:** Giới hạn tính theo API key/provider scope, không theo số pods. Cần shared coordinator hoặc phân bổ quotas sao cho tổng không vượt.

### 21.3. Dùng semaphore thay rate limiter

```java
Semaphore inFlight = new Semaphore(4);
```

Đoạn này có thể bảo vệ ≤4 concurrent calls trong JVM, nhưng nếu mỗi GET hoàn tất 10ms, số calls/phút vẫn có thể rất lớn. Cần rate limiter riêng.

### 21.4. Tăng concurrency ngay khi thấy 429

429 là tín hiệu cần giảm/dừng admission, không phải “requests bị queue vì ít threads”. Tăng concurrency thường làm nhiều requests bị reject hơn và gây retry amplification.

### 21.5. Sleep một giây trong mọi request mà không đồng bộ

```java
// SAI khi nhiều threads cùng chạy:
Thread.sleep(1000);
sendRequest();
```

100 threads cùng ngủ một giây rồi thức dậy có thể tạo **100 requests cùng một thời điểm**. Cần shared schedule/gate để kiểm soát start times across workers.

### 21.6. Mọi 429 retry ngay lập tức

```java
return httpCall().retry(100);
```

Một vòng retry không honor `Retry-After` và không đi qua shared limiter có thể làm cạn quota nhanh, gây cascading failure. Phân loại local quota rejection và upstream 429.

### 21.7. Đợi Retry-After trong khi giữ connection/bulkhead slot

Nếu chờ 60 giây trong `Semaphore` critical section hoặc giữa lúc response body chưa đóng, bạn đang giữ tài nguyên dù request không hoạt động. Release slot/close response rồi đưa job về durable scheduler/queue.

### 21.8. 429 được map thành danh sách rỗng

```java
catch (QuotaDepletedException ex) {
    return java.util.List.of(); // SAI: mất các trang còn lại.
}
```

Phải dừng/defer tại **same cursor**, job status `THROTTLED/PARTIAL` và không mark completed.

### 21.9. Advance cursor trước khi commit

```text
Receive nextCursor=D
Save checkpoint=D
Persist page C -> FAIL
```

Job resume từ D, bỏ mất page C. Commit dữ liệu page và checkpoint theo cùng bảo đảm durability hoặc dùng idempotent replay.

### 21.10. Tự tính next cursor bằng page number

Opaque cursor có thể chứa snapshot state hoặc server-side pointer. Không decode, tăng đếm hoặc lấy `lastId` khi provider chưa quy định. Chỉ dùng cursor được server cung cấp theo contract.

### 21.11. Tăng page size vô hạn

Ít requests hơn không có nghĩa tổng cost thấp hơn nếu provider tính theo items/bytes, hoặc response quá lớn khiến timeout/heap pressure. Kiểm tra provider max page size và weighted costs.

### 21.12. Dùng `flatMap` không giới hạn để tải mọi pages

`Flux.flatMap` với concurrency lớn có thể tạo nhiều requests và buffers hơn quotas cho phép. Cursor chain không thể tự song song nếu next cursor chưa có. Dùng bounded concurrency cho partitions độc lập và shared admission gate cho tất cả HTTP attempts.

### 21.13. Bỏ qua quota ngày khi quota phút còn

Một limiter 120/min không bảo vệ 10.000/day. Job dài có thể dùng hết daily budget từ sáng, khiến các operations quan trọng khác bị block. Multi-window admission phải kiểm tra từng budget.

### 21.14. Coi header Remaining là chính xác tuyệt đối

Header còn 10 units không có nghĩa 10 requests được gửi cùng lúc nếu nhiều consumers dùng key. Observation có delay và races; giữ safety margin và atomic coordinator.

### 21.15. Tăng Remaining từ response cũ

Responses có thể đến không theo thứ tự; một observation cũ có Remaining lớn hơn không có nghĩa quota tăng. Merge state theo window/sequence, không blind overwrite.

### 21.16. Dùng cache để “miễn quota” mà không kiểm tra provider

Một local cache hit có thể tiết kiệm origin request, nhưng HTTP conditional GET/304 thường vẫn là **request** và có thể bị tính quota. Cache data riêng tư hoặc stale tồn kho còn có rủi ro correctness/privacy. Xem contract và freshness policy.

### 21.17. Hedged requests không accounting

Gửi cùng GET đến hai replicas của provider để giảm tail latency có thể **tiêu tốn hai quota units** dù một request bị cancel. Hedging phải được provider chấp nhận và có budget riêng; không tự bật cho paginated reads có hạn mức chặt.

### 21.18. Tin rằng client-side cancel được “hoàn quota”

Client cancel không chứng minh provider chưa nhận request. Nếu đã gửi, không tự refund token/units trừ khi có accounting contract xác nhận.

### 21.19. Queue vô hạn vì không muốn trả 429 cho caller

Hàng nghìn requests chờ permit có thể vượt deadline, cạn memory và tạo latency khó dự đoán. Trả local backpressure/defer với bounded queue và trạng thái rõ.

### 21.20. Giữ token/cursor trong logs

Cursor hoặc next link có thể chứa filter, tenant, snapshot capability; Authorization token là credential. Dùng hash/alias nếu cần điều tra, không ghi raw values vào logs/metrics.

## 22. Tình huống thực hành và lời giải định hướng

### A — Bốn replicas, một API key

Provider cho 100 requests/phút/key. Bốn pods mỗi pod cấu hình 100 requests/phút. Thực tế provider thấy 300–380 requests/phút.

**Đáp án:** Limiter phải theo **API key**, phối hợp các pods bằng shared coordinator/egress gateway hoặc budget partition có tổng ≤100. Không trông chờ autoscaler thay việc điều phối.

### B — Concurrency 4 nhưng vẫn bị 429

Mỗi request mất 20 ms, có 4 permits đồng thời. Provider chỉ cho 60 calls/phút.

**Đáp án:** Semaphore kiểm soát in-flight, không kiểm soát RPS. Thêm rate/pacing limiter; trong một phút vẫn có thể phát rất nhiều requests nếu chỉ giới hạn concurrent.

### C — Thêm 30 tasks cùng dùng quota

Một full sync dùng 90/120 calls/min; UI đã cần 60 calls/min, khiến provider trả 429.

**Đáp án:** Tổng nhu cầu 150 > 120. Dùng global budget, priority/fair scheduling, reserved capacity cho UI, delay full sync hoặc đàm phán quota lớn hơn. Không tăng threads.

### D — Retry-After 60 giây, deadline 5 giây

Provider trả 429, request caller chỉ còn 5 giây.

**Đáp án:** Không retry sau 5 giây và không trả page rỗng. Trả deferred/rate-limited theo contract hoặc chuyển sang durable job có checkpoint; không vi phạm 60 giây server yêu cầu.

### E — API có limit phút và limit ngày

Application chưa vượt 100/min nhưng đã dùng 10.000/day; mọi GET tiếp bị reject.

**Đáp án:** Rate limiter phút không đủ. Multi-window quota admission; scheduler dự đoán completion và dừng/defer khi daily cap cạn. Chừa quota cho nghiệp vụ ưu tiên.

### F — Cursor loop A → B → A

Provider lỗi và trả lại một token đã thấy. Job tiếp tục mãi cho tới khi hết quota.

**Đáp án:** Phát hiện repeated/non-progressing cursors, giới hạn max-pages và fail với protocol error. Không retry cùng loop như transient network error.

### G — Trang rỗng nhưng có nextCursor

API trả `items=[]`, `hasMore=true` và cursor mới.

**Đáp án:** Theo contract, vẫn đọc trang kế tiếp; không coi empty items là terminal nếu provider quy định hasMore/nextCursor quyết định kết thúc.

### H — Nửa số item bị trùng sau retry

Page đã được lưu nhưng app crash trước checkpoint; restart tải lại page.

**Đáp án:** Sink cần idempotent upsert hoặc atomic data+checkpoint, không giả định exactly-once end-to-end. Đếm duplicates và xác minh kết quả cuối.

### I — Remaining từ response cũ lớn hơn mới

Response B `Remaining: 4` tới trước; response A `Remaining: 7` tới sau, cùng window.

**Đáp án:** Không update `remaining = 7` vô điều kiện. Dùng window identity, sequence/observation ordering, conservative update và kiểm tra các calls in-flight khác.

### J — Provider tính cost theo page size

GET 100 items = 1 unit, GET 1000 items = 4 units; code nghĩ mỗi HTTP call bằng 1 unit.

**Đáp án:** Chuyển sang weighted quota, mỗi request reserve đúng cost; so sánh throughput theo cost/bytes chứ không chỉ calls. Một request ít hơn có thể tốn nhiều units hơn.

### K — Next URL trỏ host lạ

Page response chứa `next=https://untrusted.example/collect` và crawler tự đính kèm Bearer token.

**Đáp án:** SSRF/credential leak. Không follow next absolute URL nếu chưa duyệt scheme/host/port và origin identity; tốt hơn dùng server-defined cursor trên fixed base URL. Không forward token cross-origin.

### L — 429 bị đổi thành thành công

Một error handler trả `Collections.emptyList()` sau khi gặp 429, khiến job báo đồng bộ đầy đủ.

**Đáp án:** 429 không mang terminal pagination semantics. Giữ cursor hiện tại, đánh dấu THROTTLED/PARTIAL và resume theo quota. Không biến transport failure thành kết quả nghiệp vụ hợp lệ.

### M — Crawler dùng 100% quota và làm chậm login

Cùng API key dùng cả scheduled sync và interactive authentication-related calls.

**Đáp án:** Kiểm tra có thật sự phải dùng cùng key không. Nếu có, reserve interactive capacity, per-operation priority và bounded retry budget. Nếu provider hỗ trợ, tách credentials/scopes/quotas theo workloads.

### N — Single cursor chain mở 50 threads

API chỉ cấp nextCursor sau khi trả previous page. Nhóm tạo 50 worker threads để “đọc nhanh hơn”.

**Đáp án:** Threads không giúp song song một chain phụ thuộc cursor. Tối ưu page size, latency, processing overlap có kiểm soát hoặc partitioned endpoints nếu provider hỗ trợ. Không tự đoán cursors chưa được cấp.

### O — Quota coordinator Redis lỗi

Khi Redis mất kết nối, mỗi replica tự chuyển sang limiter local với full 120/min.

**Đáp án:** Đây là fail-open không an toàn. Chọn fail-closed/durable defer hoặc quota leases đã phân bổ sao cho tổng không vượt provider cap; cảnh báo vận hành và reconcile sau recovery.

### P — Upload/download metadata có body lớn

Một page trả hàng chục MiB và parser buffer toàn bộ, trong khi 10 pages chạy song song.

**Đáp án:** Rate limiter không bảo vệ memory. Giảm page size/concurrency, response body limit, streaming parser, bounded sink/backpressure và thời gian xử lý. Kết hợp cả ba lớp rate/in-flight/backpressure.

### Q — 304 và quota

Client gửi conditional GET, origin trả 304. Nhóm cho rằng “không tải body nên không tính quota”.

**Đáp án:** 304 tiết kiệm bytes nhưng vẫn là HTTP attempt. Provider có thể tính quota theo request hoặc cost; xác minh contract trước khi đưa giả định vào quota accounting.

### R — Offset drift sau khi provider chèn item

Job đọc offset 0 rồi offset 100; provider chèn một item mới ở đầu giữa hai requests.

**Đáp án:** Có thể duplicate/omit items. Dùng snapshot/cursor hoặc keyset và dedupe/high-water strategy, kiểm thử mutations giữa pages. Điều tiết tốc độ không tự giải quyết consistency.

### S — Proxy tự retry 429 dù application đã chờ

Application ghi 1 retry, origin ghi 3 attempts vì proxy/SDK tự retry.

**Đáp án:** Kiểm tra retry ở HTTP client, proxy, service mesh, gateway; một tầng chịu trách nhiệm chính, đo attempts tại origin/gateway. Không quy 1 app retry = 1 provider request.

### T — Job full sync chưa thể hoàn tất trong SLA

Job cần 20.000 page requests, quota ngày còn 5.000 calls; business muốn hoàn thành hôm nay.

**Đáp án:** Bất khả thi với quota hiện tại nếu không có cách giảm số requests qua batch/page size phù hợp. Cần schedule đa ngày, incremental export/bulk API hoặc nâng quota có thỏa thuận; không phá hạn mức bằng concurrency hay nhiều IP.

## 23. Checklist triển khai trong production

### Hiểu hợp đồng quota

- [ ] Xác định provider quota identity chính xác: API key, application, tenant, IP, OAuth client hay endpoint.
- [ ] Biết mọi cửa sổ ngắn/dài, thời điểm reset và timezone.
- [ ] Biết provider dùng fixed/sliding/token bucket hay chỉ có documented upper bound.
- [ ] Biết burst capacity, per-route cost units và maximum in-flight.
- [ ] Biết requests lỗi, 304, 401, 429 có bị tính quota không.
- [ ] Biết định dạng/đơn vị từng rate-limit header và `Retry-After`.
- [ ] Có owner cập nhật policy khi provider thay hợp đồng.

### Thiết kế paginator và dữ liệu

- [ ] Pagination dừng theo contract `nextCursor/hasMore/total`, không theo suy đoán items rỗng.
- [ ] Opaque cursors được giữ nguyên và encode đúng theo query/path contract.
- [ ] Có max-pages, response byte cap, max elapsed time và cursor-loop protection.
- [ ] Chỉ checkpoint sau khi page data được persisted đủ an toàn.
- [ ] Sink idempotent/upsert hoặc có transaction data+checkpoint.
- [ ] Có chiến lược snapshot/keyset/high-water mark khi dữ liệu thay đổi.
- [ ] Không gọi next URL cross-origin hoặc gắn token vào origin chưa được phê duyệt.
- [ ] Không đánh dấu COMPLETED khi còn trang bị 429/timeout chưa xử lý.

### Rate, concurrency và backpressure

- [ ] Mọi outbound attempts thuộc quota identity đi qua cùng quota admission logic.
- [ ] Không tạo rate limiter mới trên từng page/request.
- [ ] Có concurrency/bulkhead cap tách khỏi rate limiter.
- [ ] Có bounded queue/backpressure cho page decode/persist và pending jobs.
- [ ] Có retry budget và safety reserve cho critical operations.
- [ ] Nếu có nhiều replicas, quota được điều phối hoặc phân bổ tổng có kiểm chứng.
- [ ] Multiple windows/weighted costs được kiểm tra atomic khi cần.
- [ ] Coordinator failure không fail-open với full local quota.
- [ ] Quota permits và in-flight leases có cancellation/crash cleanup.
- [ ] Khi 429, global cooldown theo đúng scope và workers không đồng loạt retry.

### HTTP client và retry

- [ ] 429 và local quota rejection được phân loại khác nhau.
- [ ] `Retry-After` hỗ trợ seconds và HTTP-date, với bounds và clock considerations.
- [ ] Không retry sớm hơn Retry-After hoặc khi deadline không đủ.
- [ ] Retry chỉ cho lỗi phù hợp, attempts được tính kể cả lần đầu.
- [ ] Mỗi retry cùng cursor, không tự advance cho tới khi page commit.
- [ ] Retry lại qua quota admission, không bypass limiter.
- [ ] HTTP transport/SDK/gateway/mesh retries được kiểm soát và đo thực.
- [ ] Token refresh, timeout, TLS, connection pooling và egress allowlist đúng.
- [ ] Cancellation không tạo orphan work, resource/permit được release.
- [ ] Reactive pipeline không block event loop bằng `sleep` hoặc `get`.

### Quan sát và chất lượng dữ liệu

- [ ] Đo actual provider requests, local permits, 429, cooldown và quota wait.
- [ ] Đo page/items committed, duplicate IDs, cursor loops và partial job age.
- [ ] Đo latency, queue depth, in-flight, retry amplification và memory bytes.
- [ ] Có alert khi quota sắp cạn hoặc backlog không thể hoàn thành trước deadline.
- [ ] Thống kê quota được gắn nhãn low-cardinality, không log API keys/cursors.
- [ ] Có periodic reconciliation cho missing/duplicate items nếu provider không cho snapshot.
- [ ] Trạng thái job THROTTLED/PARTIAL/FAILED/COMPLETED được phân biệt rõ.

### Kiểm thử

- [ ] Fake-clock tests cho fixed/sliding/token bucket và retry delays.
- [ ] Multi-window + weighted-cost concurrent admission tests.
- [ ] 429 có Retry-After, lỗi HTTP-date, reset header sai đơn vị.
- [ ] Cursor chain A→B→A, rỗng nhưng hasMore và nextCursor missing.
- [ ] Test 4 replicas với shared quota identity và 1 provider window.
- [ ] Test coordinator outage, lease expiry, cancel và crash/restart.
- [ ] Test 200 pages bị thay đổi giữa các calls, sink idempotent.
- [ ] Test transport 401/403/429/503, slow body, timeout, TLS và redirect.
- [ ] Test queue overflow, worker pool saturation và backpressure.
- [ ] Test origin request count để phát hiện retries ẩn từ proxy.

## 24. Lưu đồ ra quyết định trước mỗi trang

```mermaid
flowchart TD
    A["Còn trang để đọc?"] --> B{"Deadline & max-pages còn?"}
    B -- "Không" --> X["PAUSED/PARTIAL/FAILED theo contract"]
    B -- "Có" --> C["Tạo page request cùng cursor & quota cost"]
    C --> D{"Shared quota còn permits?"}
    D -- "Không" --> E["Bounded wait/defer job, giữ cursor"]
    E --> B
    D -- "Có" --> F{"In-flight slot có sẵn?"}
    F -- "Không" --> G["Bounded admission queue/reject"]
    G --> B
    F -- "Có" --> H["HTTP GET với timeout/TLS/auth"]
    H --> I{"Result?"}
    I -- "429" --> J["Parse Retry-After, cooldown quota identity"]
    J --> K{"Còn deadline để chờ?"}
    K -- "Có" --> E
    K -- "Không" --> X
    I -- "Transient 5xx/network" --> L["Bounded backoff + jitter"]
    L --> B
    I -- "Nonretryable" --> M["FAILED + diagnostic"]
    I -- "200 page" --> N{"Payload/cursor hợp lệ?"}
    N -- "Không" --> M
    N -- "Có" --> O["Persist + dedupe + checkpoint"]
    O --> P{"Provider nói còn trang?"}
    P -- "Có" --> A
    P -- "Không" --> Q["COMPLETED"]
```

Lưu đồ biểu diễn **trách nhiệm**, không thay mọi edge case của algorithm quota, multiple windows hoặc exactly-once sink. Khi có races giữa permit cấp trước và slot cấp sau, coordinator phải xử lý leases/reservations chính xác; không suy việc “đã tới node H” tự chứng minh provider không vượt quota.

## 25. Kết luận

Điều tiết tốc độ đọc theo quota của nhà cung cấp không chỉ là thêm `sleep(1000)` vào vòng lặp hoặc tăng/giảm số threads. Một tích hợp HTTP client đáng tin phải kiểm soát **request rate, budget theo nhiều cửa sổ, weighted cost, concurrency, retry và backpressure** theo **cùng phạm vi quota identity** mà provider thực thi.

Trong chương **Phân trang và tổng hợp**, yêu cầu quan trọng nhất là giữ correctness của pagination: đọc đúng cursor theo thứ tự, không coi 429 là trang rỗng, không advance checkpoint trước khi dữ liệu được lưu, không bỏ sót/trùng dữ liệu khi dữ liệu nguồn thay đổi và không cho retries làm cạn quota. Với Java/Spring, JDK HttpClient, RestClient và WebClient là các công cụ gửi HTTP; **rate coordination, queue fairness, distributed accounting và job recovery là những thành phần cần được thiết kế chủ động**.

Hãy bắt đầu với **quota contract thực của provider**, pacing thận trọng và deadline rõ, sau đó xây shared admission gate cho nhiều jobs/replicas, giữ Retry-After và retry budget xuyên mọi attempts, kiểm chứng bằng HTTP request counts và fake-clock/network tests. Một job chậm nhưng đầy đủ, có checkpoint và không làm nghẽn upstream thường đáng tin hơn một job nhanh nhưng vượt quota, retry bùng nổ hoặc báo hoàn tất khi chưa đọc hết trang.
