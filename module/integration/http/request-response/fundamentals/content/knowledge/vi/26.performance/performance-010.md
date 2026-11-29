# Giới hạn tốc độ, hàng đợi chờ và kiểm soát quá tải

Một hệ thống HTTP có thể hoạt động rất tốt khi nhận 100 request mỗi giây, nhưng khi lượng truy cập tăng vọt lên 1.000 request mỗi giây thì phản hồi chậm dần, bộ nhớ tăng, connection pool cạn, hàng đợi dài thêm và cuối cùng gần như mọi request đều timeout. Phản ứng đầu tiên thường là “tăng số thread” hoặc “cho request chờ lâu hơn”. Hai thay đổi đó đôi khi chỉ khiến sự cố nặng hơn: chúng đẩy thêm công việc vào một database đã bão hòa và giữ tài nguyên cho những request mà client không còn chờ.

Một hệ thống **kiểm soát quá tải (overload control)** có mục đích khác: *giữ phần công việc được chấp nhận nằm trong năng lực xử lý hữu ích, trả tín hiệu rõ ràng khi phải từ chối hoặc trì hoãn, và bảo vệ những request đã được nhận khỏi sụp đổ dây chuyền*.

~~~text
                      1.000 requests/s đến
                               |
                               v
                  [Kiểm soát tốc độ / quota]
                      |                |
                      |                +--> 429 Too Many Requests
                      v
                [Admission control]
                      |                |
                      |                +--> 503 Service Unavailable
                      v
                 [Hàng đợi có giới hạn]
                      |                |
                      |                +--> Từ chối khi không còn chỗ
                      v
                 [Workers / DB / I/O]
                      |
                      v
                200 / 201 / 4xx / ...
~~~

Sơ đồ trên chỉ minh họa *một* cách bố trí. Thực tế có thể áp dụng giới hạn ở CDN, API gateway, application hoặc ngay trước dependency đắt tiền; một số hệ thống **từ chối trực tiếp thay vì xếp hàng**. Điều quan trọng là biết *cơ chế nào đang kiểm soát điều gì* và *response HTTP nào cho client hiểu đúng*.

Bài **“Giới hạn tốc độ, hàng đợi chờ và kiểm soát quá tải”** thuộc chương **Hiệu năng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request–response qua URL, method, status, headers, body, phiên bản giao thức và kết nối, bài học tập trung vào **bảo vệ khả năng phục vụ của client–server** khi lưu lượng tăng, kết hợp việc đọc thông điệp, cache, redirect, content negotiation và lỗi truyền tải đúng ngữ nghĩa.

**Sau bài học, bạn có thể:**

- Phân biệt **rate limit, quota, concurrency limit, queue limit, backpressure, load shedding** và **circuit breaker**.
- Đọc đúng **429 Too Many Requests**, **503 Service Unavailable**, **Retry-After** và các trường **RateLimit**; tránh coi mọi lỗi là “thử lại ngay”.
- Chọn giữa **fixed window, sliding window, token bucket, leaky bucket** và giới hạn đồng thời theo mục tiêu burst, fairness, độ chính xác và chi phí.
- Ước lượng năng lực hàng đợi bằng **arrival rate, service rate, concurrency, Little's Law**, đồng thời nhận ra tail latency và bão hòa.
- Áp các chính sách ở **edge, gateway, application, database pool** mà không nhân đôi quota hoặc để request tràn tới downstream.
- Thiết kế **retry có ngân sách, exponential backoff và jitter**, chỉ áp vào thao tác an toàn theo hợp đồng idempotency.
- Thực hành với **HTTP messages, Java/Spring Boot, Java HttpClient, curl**, metrics và test tải trong môi trường được phép.

## 1. Hiểu đúng bài toán: năng lực, lưu lượng và hàng đợi

### 1.1. Lưu lượng đến không đồng nghĩa công việc đã xử lý xong

Ký hiệu:

- \(\lambda\): tốc độ request **đến** hệ thống, đơn vị requests/s.
- \(\mu\): tốc độ **hoàn tất hữu ích** ở workload hiện tại, requests/s.
- \(N\): số requests đang chờ hoặc đang xử lý trong một ranh giới được chọn.
- \(W\): thời gian một request nằm trong ranh giới đó.

Ví dụ giả định:

~~~text
Arrival rate:           150 requests/s
Sustainable completion: 100 requests/s
Difference:              50 requests/s
~~~

Nếu cứ nhận tất cả và không có thay đổi năng lực, số request còn tồn đọng **có xu hướng tăng**. Sau 10 giây, tồn đọng lý tưởng hóa có thể tăng khoảng 500 requests, chưa tính timeouts, retry, drops và thay đổi throughput khi bão hòa. Đây là **mô hình minh họa**, không phải quy luật chính xác của mọi queue động.

### 1.2. Vì sao chỉ tăng queue không tạo thêm năng lực?

Giả sử service có thể xử lý bền vững 100 requests/s. Tăng queue từ 100 lên 10.000 slots có thể trì hoãn lúc trả lỗi, nhưng **không tăng công suất xử lý**. Những requests xếp sau hàng nghìn requests khác có thể chờ quá lâu và trở nên vô ích.

~~~text
                 Hàng đợi nhỏ                    Hàng đợi rất lớn
Requests đến --> [....] --> workers      --> [........................] --> workers
                    |                                    |
               Từ chối sớm                         Chờ lâu, dễ timeout
                    |                                    |
              Client biết tải cao                  Client retry tạo thêm tải
~~~

Hàng đợi có ích để hấp thụ **dao động ngắn**, nhưng phải có **giới hạn về số lượng và thời gian chờ**, theo workload và deadline của người dùng.

### 1.3. Năng lực không phải một RPS cố định cho mọi request

| Workload | Chi phí khả dĩ |
|---|---|
| GET /health trả vài byte | Rất ít CPU/DB |
| GET /products có CDN HIT | Có thể không chạm application |
| GET /search truy vấn phức tạp | DB CPU và I/O |
| POST /checkout | Locks, transaction, dependency |
| POST /upload 50 MB | Băng thông, body streaming, storage |

Vì vậy **100 RPS checkout** và **100 RPS health check** không tiêu thụ tài nguyên như nhau. Một limiter đếm mỗi request bằng 1 có thể chưa đủ công bằng; đôi khi cần **weighted costs** hoặc pool riêng cho thao tác đắt.

### 1.4. Bão hòa và thời gian chờ có thể tăng phi tuyến

Khi công suất gần bằng lượng đến, mỗi biến động nhỏ về service time hoặc arrival burst có thể kéo dài queue wait. Ngay cả khi CPU sử dụng chưa đạt 100%, hệ thống vẫn có thể bão hòa ở **DB connections, mutex, thread pool, network egress hoặc external API quotas**.

Đừng kết luận “CPU còn 40% nghĩa là có thể nhận thêm 40% traffic”. Phải đo **tài nguyên giới hạn thực sự**, số request in flight, queue depth, p95/p99 và lỗi.

### 1.5. Mục tiêu là useful throughput, không phải nhận tất cả

Một server trả 200 thật nhanh cho 100 requests/s có thể hữu ích hơn server “nhận” 300 requests/s nhưng giữ chúng đến timeout, khiến client retry liên tục. Hệ thống nên tối ưu:

- **Tỷ lệ hoàn tất đúng trong deadline**.
- **Latency distribution**, nhất là p95/p99.
- **Error rate và thời gian phục hồi**.
- **Tính công bằng** giữa clients/tenants.
- **Tài nguyên** CPU, memory, connections, queue.
- **Tính đúng nghiệp vụ**, ví dụ không phát sinh hai khoản thanh toán do retries.

## 2. Phân biệt sáu công cụ kiểm soát tải

Các thuật ngữ có thể cùng xuất hiện trong một hệ thống nhưng **không thay thế cho nhau**.

| Cơ chế | Hạn chế gì? | Ví dụ |
|---|---|---|
| **Rate limit** | Số request/tài nguyên trên một khoảng thời gian hoặc tốc độ trung bình | 100 requests/phút mỗi API key |
| **Quota** | Tổng lượng được phép trong một kỳ hoặc một ngân sách | 1 triệu API calls/tháng |
| **Concurrency limit** | Số tác vụ đang được xử lý đồng thời | Tối đa 40 concurrent DB queries |
| **Queue limit** | Số công việc được phép chờ / thời gian chờ | Tối đa 80 queued requests, tối đa 200 ms |
| **Backpressure** | Truyền tín hiệu giảm tốc từ nơi tiêu thụ về nơi sinh công việc | Client ngừng phát mới, giảm concurrency |
| **Load shedding** | Chủ động loại bỏ/từ chối việc ít hữu ích khi quá tải | Trả 503 cho request mới để giữ phần đã nhận |

### 2.1. Rate limit: hạn chế tốc độ đến

Ví dụ một API key được phép **60 requests/phút**. Nếu client phát 200 requests trong một giây, limiter có thể trả **429** dù server hiện vẫn còn CPU rảnh: đó là **chính sách sử dụng dịch vụ**, không nhất thiết là hệ thống đang gặp sự cố.

Ngược lại, client chỉ gửi 30 requests/phút nhưng mỗi request tải báo cáo nặng cũng có thể làm service quá tải. Rate limit không thay thế concurrency/cost control.

### 2.2. Quota: ngân sách tiêu thụ dài hạn

Quota có thể gắn với kỳ thanh toán, tổ chức, account, ứng dụng hoặc tính năng:

~~~text
Plan BASIC:
  20.000 API calls/day
  5 concurrent report jobs

Plan PRO:
  200.000 API calls/day
  20 concurrent report jobs
~~~

Đây là ví dụ nghiệp vụ. Hết quota có thể cần **nâng gói, chờ kỳ mới hoặc liên hệ hỗ trợ**, chứ không đơn giản retry sau 1 giây.

### 2.3. Concurrency limit: số việc cùng lúc

Một service có thể chấp nhận trung bình 200 requests/s nếu mỗi request xử lý 20 ms, nhưng không thể xử lý 200 requests **cùng lúc** khi tất cả đồng thời chiếm DB connection hoặc memory.

**Semaphore** là cơ chế đơn giản để giới hạn số handler cùng đi qua critical section. Nhưng nếu đặt semaphore **sau** khi đã lấy DB connection, nó không bảo vệ DB pool đúng điểm.

### 2.4. Queue limit: khả năng chờ có ranh giới

Một hàng đợi hữu ích cần biết:

- **Capacity**: tối đa bao nhiêu phần tử đang chờ?
- **Max wait**: request được chờ bao lâu?
- **Scheduling policy**: FIFO, ưu tiên, weighted fair queueing?
- **Cancellation**: khi client ngắt hoặc hết deadline có bỏ công việc không?
- **Admission outcome**: hết chỗ thì trả gì?

Một queue không giới hạn có thể biến burst thành **OutOfMemoryError, p99 tăng mạnh và cascading failure**.

### 2.5. Backpressure: không chỉ trả một status

Backpressure có thể là:

- HTTP server trả **429/503** và client tạm giảm tốc.
- Client SDK giảm **concurrency** khi thấy latency/errors tăng.
- Queue consumer giảm số jobs đang nhận.
- HTTP/2 hoặc QUIC transport điều tiết bytes qua **flow control**.

**Transport flow control không đồng nghĩa application rate limit.** HTTP/2 stream windows điều tiết lượng dữ liệu, không quyết định user được gọi API bao nhiêu lần mỗi phút.

### 2.6. Load shedding: nói “không” sớm để giữ hệ thống khỏe

Khi request mới có rất ít cơ hội hoàn thành trong deadline, từ chối sớm có thể tốt hơn đưa vào queue:

~~~text
New request arrives
       |
       v
Sufficient capacity and deadline?
    /               \
  Yes               No
   |                 |
Accept          Reject quickly
   |             with honest HTTP status
   v                 |
Process         Client can back off
~~~

Từ chối không tự động là thất bại thiết kế; **từ chối có kiểm soát** thường là cách duy trì availability cho phần công việc còn xử lý được.

## 3. HTTP phản hồi quá tải: 429, 503 và Retry-After

Một chính sách tốt không chỉ giới hạn nội bộ mà còn truyền tín hiệu **đúng HTTP semantics** cho client. Đặc biệt, phải phân biệt **client vượt giới hạn của mình** với **dịch vụ không đủ khả năng phục vụ tạm thời**.

### 3.1. 429 Too Many Requests

**429 Too Many Requests** được mô tả trong RFC 6585, áp dụng khi client đã gửi quá nhiều requests trong một khoảng thời gian theo chính sách của server.

~~~http
HTTP/1.1 429 Too Many Requests
Date: Sun, 29 Nov 2026 10:00:00 GMT
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "API key đã vượt giới hạn ngắn hạn."
}
~~~

Những điều client nên hiểu:

- Request này **không được chấp nhận theo chính sách giới hạn**; không suy đoán nghiệp vụ đã hoàn tất.
- **Retry-After: 30** là thông tin nên đợi khoảng **30 giây** trước khi thử lại theo nghĩa của header.
- Không nên đồng loạt retry ngay khi nhận 429, càng không nên nhân traffic bằng cách tạo nhiều retries song song.
- Status 429 **không xác nhận CPU server đang bão hòa**: giới hạn có thể là chính sách công bằng hoặc thương mại.

Thời gian phục hồi và việc có được phép retry phải dựa trên **hợp đồng API**; một quota theo tháng có thể không được giải quyết bằng cách chờ vài giây.

### 3.2. 503 Service Unavailable

**503 Service Unavailable** mô tả service tạm thời không thể phục vụ request, ví dụ bảo trì hoặc overload. Khi một gateway/app quá tải ở mức hệ thống, 503 thường mang thông điệp phù hợp hơn 429.

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Dịch vụ đang quá tải, thử lại sau."
}
~~~

**503 không bảo đảm mọi request đều có thể retry một cách an toàn.** Nếu request là POST thanh toán, ứng dụng cần biết **trạng thái đã commit** và cơ chế idempotency; một lỗi upstream/network xảy ra sau khi side effect đã bắt đầu không tự bảo đảm không có thay đổi dữ liệu.

### 3.3. 429 hay 503 trong từng tình huống?

| Tình huống | HTTP status thường thích hợp | Ghi chú |
|---|---|---|
| Một API key vượt 100 calls/phút | **429** | Từ chối theo chính sách key |
| Một tenant vượt quota request được cấp | **429** | Thời gian chờ/phục hồi theo kỳ quota |
| Toàn bộ worker pool quá tải | **503** | Service tạm không sẵn sàng |
| Gateway không có upstream khỏe | **503** | Phân biệt với upstream trả 503 |
| Gateway chờ upstream quá lâu | **504 Gateway Timeout** | Không phải 429 |
| Gateway nhận phản hồi upstream không hợp lệ | **502 Bad Gateway** | Phân biệt lỗi gateway |
| Server hết thời gian nhận request từ client | **408 Request Timeout** | Không mặc định là rate limit |
| Payload vượt kích thước cho phép | **413 Content Too Large** | Policy kích thước, không phải 429 mặc định |
| Endpoint lỗi do logic ứng dụng | 4xx/5xx phù hợp | Không biến mọi lỗi thành 503 |

Một hệ thống có thể dùng **429 cho rate limit** và **503 cho overload admission control** trên cùng endpoint. Status cần phản ánh **lý do thực sự**, không chỉ do một middleware tiện trả mã nào.

### 3.4. Retry-After nhận hai dạng

Header **Retry-After** theo HTTP Semantics có thể dùng:

~~~http
Retry-After: 15
~~~

nghĩa là **delay-seconds**; hoặc một HTTP-date:

~~~http
Retry-After: Sun, 29 Nov 2026 10:10:00 GMT
~~~

nghĩa là chỉ một thời điểm theo lịch. Với dạng HTTP-date, client cần cân nhắc đồng hồ, Date header và skew. Không viết parser chỉ hiểu integer rồi crash khi server gửi HTTP-date hợp lệ.

### 3.5. Retry-After có phải bắt buộc?

Không. Một response **429** hoặc **503** có thể không có Retry-After. Client cần chính sách fallback phù hợp: ví dụ bounded exponential backoff, jitter, retry budget hoặc không retry, tùy request và API.

**Không coi thiếu Retry-After là lời mời retry lập tức.** Ngay cả khi có Retry-After, đó không phải bảo đảm thành công hoặc “giữ chỗ” cho request kế tiếp.

### 3.6. Các trường RateLimit

RFC 9333 mô tả các header fields hỗ trợ biểu diễn giới hạn:

~~~http
HTTP/1.1 200 OK
RateLimit-Limit: 100
RateLimit-Remaining: 23
RateLimit-Reset: 42
Content-Type: application/json

{"items":[1,2,3]}
~~~

Mục đích thông tin:

- **RateLimit-Limit**: thông tin về hạn mức có ý nghĩa đối với chính sách hiện hành.
- **RateLimit-Remaining**: lượng còn lại theo cách server công bố.
- **RateLimit-Reset**: thời gian tương đối đến khi có khả năng đặt lại hạn mức theo chính sách.

Các trường này **không phải một giao thức đặt chỗ**: trạng thái có thể thay đổi do requests đồng thời, nhiều cửa sổ/quota khác nhau hoặc backend phân tán. Client không được giả định **Remaining=23** bảo đảm 23 requests tiếp theo luôn được chấp nhận.

### 3.7. RateLimit-Policy và cách công bố chính sách

Một service có thể công bố chính sách một cách có cấu trúc khi triển khai hỗ trợ:

~~~http
RateLimit-Policy: 100;w=60
~~~

Ví dụ trên minh họa **100 đơn vị trong cửa sổ 60 giây** theo cú pháp chính sách liên quan RateLimit. Ý nghĩa cụ thể phải được đọc theo RFC/implementation và các chính sách phối hợp; không suy rằng chỉ có **một** cửa sổ hay một thuật toán backend.

Một số sản phẩm sử dụng các header riêng như:

~~~http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1795946400
~~~

**X-RateLimit-Reset không có một định dạng phổ quát** giữa các nhà cung cấp (có thể là epoch hoặc cách tính khác). Phải đọc tài liệu API, không nhầm với RateLimit-Reset theo RFC.

### 3.8. Ưu tiên tín hiệu nào khi có nhiều header?

Nếu response có **Retry-After** và RateLimit fields, client phải tuân các chính sách/hợp đồng được công bố và tránh retry sớm. Không mặc định rằng **RateLimit-Reset** là timestamp Unix, hoặc nó luôn bằng **Retry-After**.

Một client vững nên:

1. Đọc status 429/503 trước.
2. Parse Retry-After nếu có và hợp lệ.
3. Đọc thông tin RateLimit theo phiên bản/hợp đồng đã hỗ trợ.
4. Áp **local retry budget, operation deadline và jitter**.
5. Không retry thao tác không an toàn nếu không có hợp đồng idempotency.

### 3.9. 429/503 không phải lỗi network transport

Khi client nhận:

~~~http
HTTP/1.1 429 Too Many Requests
~~~

nó đã nhận được **một HTTP response hợp lệ**. Điều đó khác với **DNS failure, TLS handshake failure, TCP reset hoặc timeout không có response**.

Trong metrics, nên tách **HTTP responses** (429, 503) khỏi **transport failures**. Cùng có thể dẫn đến thao tác thất bại, nhưng cách điều tra và retry khác nhau.

### 3.10. Headers không thay thế tài liệu API

Hai APIs có thể cùng trả 429 nhưng:

- API A giới hạn burst ngắn, khuyên thử lại sau vài giây.
- API B hết quota tính phí trong tháng.
- API C giới hạn concurrency của một job và yêu cầu polling.

Client phải hiểu **endpoint contract, billing/quota policy và side-effect semantics**. Không xây một “429 handler” chung để ngủ 1 giây và retry vô hạn mọi API.

## 4. Thuật toán giới hạn tốc độ: chọn theo hành vi burst và độ chính xác

### 4.1. Fixed window counter

Chia thời gian thành các cửa sổ cố định, ví dụ mỗi phút:

~~~text
12:00:00 ............ 12:00:59 | 12:01:00 ............ 12:01:59
       Window A                 |        Window B
       max 100                  |        max 100
~~~

Mỗi request tăng bộ đếm của cửa sổ hiện tại. Vượt 100 thì từ chối.

**Ưu điểm:** đơn giản, dễ triển khai bằng counters và TTL. **Nhược điểm:** *boundary burst* — client có thể gửi gần 100 requests vào cuối một phút, rồi gần 100 requests đầu phút tiếp theo, tạo gần 200 requests trong một khoảng rất ngắn dù không vượt quota của từng window.

### 4.2. Sliding log

Lưu timestamp từng request của client, loại các timestamps cũ ngoài khoảng **60 giây gần nhất** rồi quyết định.

~~~text
now = 12:01:17
window = [12:00:17, 12:01:17]
count timestamps in this moving interval
~~~

**Ưu điểm:** kiểm soát gần sát rolling window. **Nhược điểm:** memory và thao tác per-request lớn nếu traffic cao; phải xử lý tính nhất quán/clock khi phân tán.

### 4.3. Sliding window counter

Dùng counters của window hiện tại và window trước, ước tính trọng số theo phần thời gian còn lại:

\[
\widehat{N} = N_{\mathrm{current}}
  + \alpha N_{\mathrm{previous}},\qquad 0 \le \alpha \le 1
\]

**Ưu điểm:** ít trạng thái hơn sliding log. **Nhược điểm:** là **ước lượng**, có thể lệch với vị trí thực của các requests trong window trước; cách tính và edge cases tùy implementation.

### 4.4. Token bucket

Một “xô” giữ token:

- Dung lượng tối đa \(B\) token.
- Bổ sung theo tốc độ \(r\) token/giây.
- Mỗi request tiêu thụ một hoặc nhiều token.
- Không đủ token thì **từ chối**, chờ hoặc đưa vào cơ chế khác theo policy.

~~~text
Tokens refill at 10/s
          |
          v
   +------------------+
   | capacity B = 20  |
   | available tokens |
   +------------------+
          |
          v
    request cost=1?
       /       \
     Đủ       Thiếu
      |          |
    Trừ 1     429 / deny
    Accept
~~~

Token bucket cho phép **burst tối đa theo lượng token tích lũy** sau khi hệ thống không dùng hết quota, đồng thời duy trì **tốc độ trung bình dài hạn** gần refill rate.

### 4.5. Leaky bucket / paced output

Một cách dùng phổ biến của leaky bucket là **làm đều tốc độ đầu ra**:

~~~text
Burst input
  |||||||||
     |
     v
 [buffer có giới hạn]
     |
     | tốc độ phục vụ đều
     v
   | | | | |
~~~

Nếu buffer hết chỗ, requests mới bị từ chối hoặc xử lý theo policy. Trong tài liệu/hệ thống khác nhau, thuật ngữ *leaky bucket* có biến thể dùng như thuật toán meter tương đương token bucket; cần xem implementation để biết nó **đếm** hay **xếp hàng để điều tiết**.

### 4.6. So sánh thuật toán

| Thuật toán | Hỗ trợ burst | Bộ nhớ/trạng thái | Tính chính xác và trade-off |
|---|---|---|---|
| Fixed window | Có boundary burst lớn | Thấp | Dễ làm nhưng méo tại ranh giới |
| Sliding log | Giới hạn rolling window khá sát | Cao theo request count | Chính xác hơn, chi phí timestamp |
| Sliding counter | Giảm burst ở ranh giới | Thấp–trung bình | Ước lượng có sai số |
| Token bucket | Có burst trong dung lượng bucket | Thấp mỗi key | Kiểm soát burst và average |
| Leaky bucket dạng queue | Làm đều đầu ra | Buffer + timer/worker | Tăng wait; cần giới hạn queue |

### 4.7. Không có thuật toán “tốt nhất” cho mọi API

Chọn dựa trên câu hỏi:

- User có được phép **burst hợp lệ** không?
- Có cần **giới hạn cứng trong rolling 1 phút** hay chỉ long-term average?
- Đếm mỗi HTTP request bằng 1 hay có **cost weight**?
- Có bao nhiêu users/API keys và trạng thái cần giữ?
- Limiter chạy một instance hay **phân tán**?
- Có yêu cầu **công bằng theo tenant** hoặc loại endpoint?
- Khi store phân tán lỗi, hệ thống **fail-open** hay **fail-closed** theo chính sách nào?

Một thuật toán nhanh nhưng thiếu policy identity và concurrency có thể vẫn không bảo vệ được hệ thống khi overload.

## 5. Token bucket: bài toán số và những quyết định triển khai

Token bucket là một mô hình dễ dùng để hiểu **burst allowance** khác **tốc độ phục vụ trung bình**.

### 5.1. Công thức cập nhật token

Giả sử tại thời điểm \(t\), bucket có \(T(t)\) token. Sau khoảng thời gian \(\Delta t\) mà không tiêu thụ:

\[
T(t+\Delta t)=\min\big(B,\ T(t)+r\Delta t\big)
\]

với:

- \(B\): dung lượng bucket.
- \(r\): tốc độ bổ sung token/giây.
- \(\Delta t\): khoảng thời gian **tính bằng giây**.

Khi một request cost \(c\) đến:

\[
\text{allow} \iff T(t) \ge c,\qquad
T_{\mathrm{after}}=T(t)-c
\]

Nếu thiếu token, limiter có thể từ chối hoặc xác định thời gian chờ; **hành vi chờ không phải bắt buộc của token bucket**.

### 5.2. Ví dụ B=20, r=10 token/giây

Ban đầu bucket đầy **20 token**. Đột ngột có **35 GET requests** đến gần như cùng lúc, mỗi request tốn **1 token**:

~~~text
Capacity = 20
Initial tokens = 20
Requests at once = 35

Allowed immediately = 20
Rejected/deferred = 15
Tokens left = 0
~~~

Nếu không có request nào khác, sau **0,5 giây** bucket tích lũy khoảng **5 token**; sau **1 giây** khoảng **10 token**, không vượt dung lượng 20. Từ chối tức thời request thứ 21 không nhất thiết nghĩa server đã CPU-bound: nó chỉ phản ánh policy.

### 5.3. Dung lượng B khác tốc độ r

| Cấu hình | Burst khả dĩ sau khi idle | Tốc độ dài hạn gần đúng |
|---|---|---|
| B=5, r=10/s | Tối đa 5 requests cost 1 ngay lúc đầy | 10/s |
| B=20, r=10/s | Tối đa 20 | 10/s |
| B=100, r=10/s | Tối đa 100 | 10/s |

Tăng B làm burst lớn hơn nhưng **không làm tăng refill rate**. Với dependency dễ bị spike, B quá lớn có thể cho phép số request đồng thời tăng đột ngột; cần kết hợp **concurrency limit**.

### 5.4. Thời gian đợi ước lượng

Nếu bucket còn \(T=1\) token, request mới cần \(c=5\) token, \(r=2\) token/s, thì thời gian **lý tưởng** để tích thêm 4 token:

\[
\Delta t = \frac{\max(0,c-T)}{r}=\frac{5-1}{2}=2\ \text{giây}
\]

**Đây không phải bảo đảm** request sẽ được chấp nhận sau đúng 2 giây: requests khác có thể tranh token, token refill có thể lượng tử hóa, hệ thống phân tán có sai lệch và một policy khác có thể tiếp tục từ chối.

### 5.5. Weighted tokens

Một API có thể tiêu thụ:

~~~text
GET /health          cost = 1
GET /products        cost = 1
GET /reports/heavy   cost = 10
POST /export         cost = 20
~~~

Nếu cost phản ánh tương đối CPU/DB hoặc chi phí thương mại, weighted limiting có thể công bằng hơn đếm đều. Nhưng:

- Cost estimation có thể sai hoặc thay theo payload.
- Không được để client tự khai cost rẻ hơn thực tế.
- Một request có thể dùng **nhiều tài nguyên** khác nhau (CPU, DB, bandwidth).
- Weighted rate limit vẫn cần **concurrency/circuit-breaker** bảo vệ downstream.

### 5.6. Điều kiện cạnh tranh

Hai threads cùng nhìn thấy **1 token** rồi cả hai trừ 1 sẽ vi phạm policy nếu cập nhật không nguyên tử.

~~~text
Thread A reads token=1
Thread B reads token=1
Thread A allows
Thread B allows
=> 2 requests được phép dù chỉ có 1 token
~~~

Giải pháp là **critical section/atomic operation** đủ chặt trên mỗi bucket. Với store phân tán, cần primitive nguyên tử phù hợp (ví dụ operation/script tại nơi giữ trạng thái); chỉ tăng counter rồi kiểm tra ở nhiều nodes mà không đồng bộ có thể vượt hạn mức.

### 5.7. Clock và thời gian monotonic

Trong cùng một JVM, tính **elapsed refill time** bằng **System.nanoTime()** là phù hợp hơn dùng wall clock có thể chỉnh lại. Khi hạn mức tính theo lịch ngày/tháng hoặc phối hợp nhiều nodes, cần chính sách thời gian/clock thống nhất khác.

Không lấy nanoseconds của **hai JVM khác nhau** để so trực tiếp; nanoTime không phải timestamp tuyệt đối toàn cục.

### 5.8. Có cần chờ token ngay trong handler?

Một implementation có thể:

- **Fail fast** trả 429 ngay.
- Chờ token tối đa một khoảng rất ngắn nếu client deadline còn đủ.
- Đưa request vào một queue có **capacity và max wait** rõ ràng.

Không nên để 10.000 HTTP threads cùng **Thread.sleep** chờ refill. Điều đó tiêu thụ worker slots, làm server chậm và khiến ngay cả requests đủ token đến sau cũng khó phục vụ.

### 5.9. Token bucket không đảm bảo fairness khi cạnh tranh

Giả sử tenant A gửi 1.000 requests/giây còn tenant B gửi 1 request/giây. Nếu dùng một bucket toàn hệ thống theo thứ tự đến, A có thể chiếm gần hết token; B vẫn bị từ chối dù dùng ít.

Có thể cần **per-tenant buckets**, reserved capacity hoặc weighted fair scheduling. Thêm per-tenant rate limit không loại bỏ nhu cầu **global overload guard** để bảo vệ tổng tài nguyên.

## 6. Hàng đợi, Little's Law và deadline

Một hàng đợi biến **burst đến** thành **độ trễ chờ**. Nó có thể bảo vệ worker trước spike ngắn, nhưng khi tăng vô hạn sẽ làm p95/p99 xấu và gây memory pressure.

### 6.1. Little's Law trong điều kiện ổn định

\[
L=\lambda W
\]

Trong đó:

- \(L\): số công việc trung bình ở trong ranh giới đo.
- \(\lambda\): thông lượng trung bình qua ranh giới khi hệ ở trạng thái ổn định.
- \(W\): thời gian trung bình một công việc nằm trong ranh giới.

Nếu hệ hoàn tất trung bình **80 requests/s** và một request ở trong hệ **0,1 s**, số requests trong hệ trung bình xấp xỉ:

\[
L = 80\times0.1 = 8
\]

Đây là **giá trị trung bình dài hạn**, không nói trực tiếp p99 hay số threads phải cấu hình.

### 6.2. Riêng phần hàng đợi

Khi cùng assumptions đúng, có thể xét riêng:

\[
L_q=\lambda W_q
\]

Giả sử queue có trung bình **40 requests đang chờ**, throughput ổn định **100 requests/s** thì thời gian chờ trung bình xấp xỉ:

\[
W_q = \frac{L_q}{\lambda}=\frac{40}{100}=0.4\ \text{giây}
\]

**0,4 giây là trung bình**, không phải thời gian chờ chắc chắn của request đứng cuối. Để bảo vệ p95/p99, cần đo queue wait histogram và deadline.

### 6.3. Request quá deadline có còn đáng xử lý?

~~~text
Client deadline: 500 ms
Queue wait:      600 ms
Handler time:    100 ms
~~~

Request này đã hết deadline trước khi handler bắt đầu. Nếu vẫn xử lý, server có thể tạo DB writes/CPU work mà client đã bỏ cuộc. Tuy nhiên không phải lúc nào server cũng biết client đã hủy ngay lập tức; application cần **deadline/cancellation propagation** theo capability/contract.

### 6.4. Queue capacity và queue wait đều quan trọng

Ví dụ:

~~~text
Max pending count = 100
Max queue wait = 200 ms
~~~

Có thể từ chối vì **đếm số lượng đầy** dù wait dự kiến còn ngắn, hoặc từ chối vì **deadline không đủ** dù queue chưa đầy. Một policy chỉ giới hạn số lượng mà bỏ qua max wait có thể tạo latency quá cao khi service rate giảm.

### 6.5. Tại sao queue size không được suy đơn giản từ throughput?

Nếu target hoàn tất **100/s** và muốn average queue wait không quá **0,1s**, Little's Law gợi ý **khoảng 10 requests trung bình đang chờ** trong trạng thái ổn định. Nhưng queue capacity không nên đặt cứng bằng 10 chỉ từ phép tính đó: arrival bursts, variance, multi-class workloads và tail latency cần được test.

### 6.6. FIFO có thể gây head-of-line blocking

~~~text
Queue FIFO:
  [Report 10s] [GET tiny] [GET tiny] [GET tiny]
~~~

Nếu chỉ có một worker, report 10 giây đứng đầu khiến các GET nhỏ chờ rất lâu. Có thể tách **work queues**, ưu tiên class phù hợp hoặc giới hạn expensive jobs riêng.

Tuy nhiên, priority tuyệt đối cho GET nhỏ có thể khiến report jobs **starve**. Fair scheduling và reserved capacity cần cân nhắc SLO của từng loại.

### 6.7. Queue memory và metadata

Mỗi request đang chờ có thể giữ:

- Request object và headers.
- Authentication context.
- Buffered request body hoặc references.
- Future/promise/callback.
- Timeout/cancellation state.
- Connection/stream resources.

Queue 10.000 entries không nhất thiết chỉ là 10.000 integers. Với request body lớn, buffering còn có thể gây **memory exhaustion** hoặc I/O spill.

### 6.8. Queue ở đâu?

~~~text
Client request
    |
    v
Gateway accept backlog
    |
    v
Gateway upstream queue
    |
    v
Application worker/executor queue
    |
    v
Database connection pool queue
    |
    v
Database lock / I/O wait
~~~

**Queue A nhỏ không có nghĩa toàn hệ thống không có queue lớn**. Mỗi lớp có thể giữ request chờ, gây latency tổng và timeout khó truy vết. Cần biết lớp nào được phép queue và giới hạn end-to-end.

### 6.9. Giảm queue không đồng nghĩa bỏ hết burst handling

Một queue ngắn có thể hấp thụ spike **20–50 ms** mà không tạo lỗi cho người dùng. Mục tiêu không phải “queue = 0” mọi lúc, mà **queue có giới hạn và không làm mất khả năng hoàn thành trước deadline**.

### 6.10. Khi service rate thay đổi

Nếu DB chậm đột ngột, capacity của hệ có thể giảm từ 100/s xuống 30/s. Queue capacity được tính từ capacity cũ sẽ không còn phù hợp. Một controller điều chỉnh concurrency/queue admission dựa trên **observed latency, queue wait và errors** có thể cần thiết, nhưng phải có safeguards tránh dao động.

## 7. Overload control: admission, backpressure và load shedding

### 7.1. Admission control trước khi làm việc đắt tiền

Admission control là quyết định **có cho request bắt đầu tiêu thụ tài nguyên đắt hay không**. Nó có thể dựa trên:

- Token/quota còn lại.
- Số requests in flight.
- Queue capacity và **deadline**.
- Sức khỏe downstream.
- Sự ưu tiên của workload.
- Budget theo user/tenant/organization.

~~~text
Request arrived
    |
    v
Authenticated identity available?
    |
    v
Rate budget?
  /     \
 No     Yes
 |       |
429      v
      Global capacity?
        /     \
      No      Yes
      |        |
     503       v
          Deadline feasible?
            /        \
           No        Yes
           |          |
          503       Execute
~~~

Đây là một flow mẫu; trong thực tế có thể cần **kiểm tra global capacity trước auth đắt tiền** để bảo vệ endpoint authentication. Chính sách phải tránh tạo chi phí lớn chỉ để quyết định từ chối.

### 7.2. Từ chối sớm tốt hơn tạo timeout muộn

Giả sử request không thể hoàn tất trong **deadline 1 giây**:

| Hành vi | Thời gian client chờ | Ảnh hưởng server |
|---|---:|---|
| Từ chối bằng 503 ngay khi admission | 10–30 ms giả định | Giữ worker cho requests khác |
| Đưa vào queue 3 giây rồi timeout | Hơn 1 giây hoặc lâu hơn | Giữ state, tăng backlog, có thể gây retries |

Những số liệu chỉ minh họa. **Từ chối sớm hợp lý** phải được thiết kế với retry policy để client không đồng loạt gửi lại ngay, biến 503 thành một cơn bão mới.

### 7.3. Backpressure theo chuỗi services

~~~text
Mobile clients
    |
    v
API Gateway
    |
    v
Order Service ---> Payment Service ---> Database
     ^                ^                    ^
     |                |                    |
   Giảm nhận      Giới hạn in-flight    DB pool limit
   work mới       + timeout
~~~

Nếu Payment Service chỉ xử lý được 100 giao dịch đồng thời, Order Service không nên mở 5.000 outgoing calls tới Payment rồi chờ. Nó cần giới hạn **concurrency to dependency**, queue ngắn hoặc trả phản hồi overload lên upstream.

### 7.4. Circuit breaker khác rate limiter

**Circuit breaker** thường theo dõi outcome của calls tới dependency:

~~~text
Closed: cho call đi, thu thập lỗi/latency
  |
  | failure threshold phù hợp
  v
Open: từ chối nhanh calls mới
  |
  | khoảng chờ / kiểm tra phục hồi
  v
Half-open: cho phép số calls thử nhỏ
  |
  v
Closed hoặc lại Open
~~~

Rate limiter giới hạn **tốc độ sử dụng**; circuit breaker bảo vệ khi **dependency có dấu hiệu lỗi**. Một service khỏe nhưng bị gọi vượt quota cần limiter; một dependency đang hỏng dù traffic thấp có thể cần circuit breaker.

### 7.5. Bulkhead: khoanh vùng thiệt hại

Một application có endpoints:

~~~text
/checkout  -> DB + payment
/search    -> Search backend
/report    -> Expensive reporting
~~~

Nếu report jobs sử dụng chung mọi worker và DB connections, chúng có thể khiến checkout thất bại. **Bulkhead** tách pool/concurrency budgets hoặc reserved slots cho từng class, giúp một subsystem quá tải không làm sập toàn bộ.

Không tạo quá nhiều pools tùy tiện; phải đo hiệu quả và mức sử dụng tài nguyên.

### 7.6. Adaptive concurrency limit

Một controller có thể tăng/giảm số in-flight tối đa theo latency/queueing signals để tìm vùng năng lực phù hợp:

~~~text
Observed latency tăng mạnh / errors tăng
  -> giảm concurrency admission

Ổn định, queue thấp, error thấp
  -> thử tăng dần theo policy
~~~

Không có quy tắc kiểu “latency > 100 ms thì luôn giảm 10 workers” cho mọi hệ. Adaptive algorithms cần **baseline, smoothing, hysteresis, minimum/maximum bounds và thử tải** để tránh oscillation.

### 7.7. Load shedding theo ưu tiên

Trong giai đoạn overload, một hệ thống có thể ưu tiên:

1. Requests có deadline ngắn nhưng còn khả năng hoàn tất.
2. Giao dịch quan trọng có contract và idempotency.
3. Requests nhỏ/chỉ đọc giúp giữ trải nghiệm cơ bản.
4. Công việc background có thể trì hoãn.

Tuy nhiên, “ưu tiên” không được biến thành **phân biệt đối xử ngoài hợp đồng** hoặc vô tình để một tenant khác đói tài nguyên. Cần chính sách fairness và auditing phù hợp.

### 7.8. Hủy công việc không còn cần thiết

Nếu client đã timeout hoặc ngắt kết nối, backend có thể đang thực hiện query dài. Việc propagate **cancellation/deadline** tới DB/outbound HTTP calls giúp giải phóng tài nguyên khi an toàn.

**Không tự rollback một tác vụ đã commit** chỉ vì client ngắt. Phải phân biệt *cancellation of work not yet committed* với *compensation of committed business action*.

### 7.9. Khi overload lan truyền thành cascading failure

~~~text
Service C chậm
    |
    v
Service B giữ nhiều connections khi chờ C
    |
    v
Service B hết workers -> response chậm
    |
    v
Service A retry B nhiều lần
    |
    v
Traffic tới B/C tăng thêm -> lỗi lan rộng
~~~

Biện pháp gồm **timeouts có deadline**, concurrency limits ở dependencies, bounded queues, circuit breakers, retries có ngân sách và load shedding.

### 7.10. Request timeout không tự giải phóng mọi tài nguyên

Client có thể hết hạn request sau 2 giây, nhưng backend đang chạy một tác vụ I/O không có cancellation support hoặc thread bị lock. Đo **in-flight, thread states và actual cancellation rate**, không chỉ đo số 504 hoặc số lỗi timeout.

## 8. Đặt giới hạn ở đâu: edge, gateway, application và downstream

Một hệ thống thường cần **nhiều cơ chế ở các tầng khác nhau**, không phải nhiều lớp lặp lại y hệt quota.

~~~text
                 Internet clients
                        |
                        v
                 CDN / WAF / Edge
               [coarse abuse control]
                        |
                        v
                   API Gateway
             [API key / tenant quotas]
                        |
                        v
                Application ingress
              [global in-flight limit]
                        |
               +--------+--------+
               |                 |
               v                 v
        Reporting worker     Checkout worker
        [small pool]          [reserved pool]
               |                 |
               +--------+--------+
                        |
                        v
                 DB / Dependencies
              [connection/call limits]
~~~

### 8.1. Edge / CDN / WAF

Phù hợp cho:

- Chặn traffic bất thường và request floods sớm.
- Áp giới hạn thô theo IP/network khi có lý do.
- Bảo vệ băng thông/cổng ứng dụng trước khi traffic vào origin.

Nhược điểm:

- Edge có thể **chưa biết tenant/API key hợp lệ** nếu auth chỉ diễn ra sau.
- IP address có thể chung cho nhiều người qua NAT/proxy.
- Nhiều edge regions cần phối hợp trạng thái/quota nếu muốn giới hạn toàn cục.

### 8.2. API gateway

Thường có đủ routing/authentication context để giới hạn:

~~~text
tenant_id + endpoint_class + API_key_plan
~~~

Gateway cũng biết status của requests được từ chối để phát **429**, hoặc biết upstream health để trả **503**. Nhưng request quá tải **tại downstream service** vẫn có thể cần giới hạn riêng.

### 8.3. Application layer

Ứng dụng biết:

- Endpoint nào đắt (reports, exports, searches).
- Loại thao tác cần bảo vệ idempotency.
- Tenant/authorization semantics.
- Sức khỏe queue/pools.

Nó có thể giới hạn in-flight hoặc trả **202 Accepted** cho tác vụ **thực sự đã được nhận vào một workflow bất đồng bộ**, nếu contract hỗ trợ. **Không dùng 202 để che việc đã từ chối vì overload**.

### 8.4. Dependency-specific limit

Một Payment Service có capacity khác Database:

~~~text
Payment API:
   max concurrent outbound calls = 20

Database:
   connection pool size = 30
   max expensive reports = 5
~~~

Những con số là minh họa. Limit cần được chọn từ **metrics và load tests**, không copy từ blog hay áp đồng loạt cho mọi môi trường.

### 8.5. Giới hạn ở nhiều tầng có thể gây bất ngờ

Ví dụ:

~~~text
Gateway: 100 req/s mỗi tenant
App:     80 req/s tổng mỗi instance
Pods:    5
~~~

Gateway cho 100 req/s vào service tổng thể, app mỗi pod có 80 req/s local bucket. Capacity tổng “trên giấy” 400/s nhưng vẫn có thể có **429 cục bộ** nếu load balancer phân phối lệch hoặc một pod bị mất capacity.

Đừng suy **global limit = sum(local limits)** nếu có state/traffic skew hoặc autoscaling. Chính sách phải xác định rõ **theo tenant toàn cụm** hay **theo instance**.

### 8.6. Nhân đôi quota không phải defense-in-depth tốt

Một tenant được 100 req/min ở gateway nhưng app cũng áp 100 req/min với cửa sổ khác có thể thấy 429 sớm khó giải thích. Nếu cần nhiều tầng, nên phân công:

- **Gateway:** business quotas.
- **Application:** global in-flight guard.
- **Dependency:** resource concurrency guard.

Từng tầng có lý do và telemetry riêng, dễ chẩn đoán hơn nhiều lớp rate limit trùng.

### 8.7. Multi-region/global limit

Nếu tenant chỉ được 1.000 req/phút trên toàn hệ thống, **hai regions tự cấp 1.000 mỗi nơi** có thể cho phép tới 2.000 requests/phút khi client phân tán.

Để thực thi global quota cần phối hợp:

- Centralized/partitioned counter hoặc token allocation.
- Redis/database/kv store với atomic primitives phù hợp.
- Một mô hình phân phối quota có **mức sai số cho phép**.
- Kế hoạch khi store latency/failure.

**Global exactness có chi phí về network latency, availability và consistency**. Không phải mọi request nên chờ global lock nếu hệ thống chấp nhận approximate quota.

### 8.8. Fail-open và fail-closed khi limiter store hỏng

| Policy | Điều xảy ra | Trade-off |
|---|---|---|
| **Fail-open** | Cho request qua khi không kiểm tra được quota | Bảo đảm availability hơn, dễ bị abuse/overload |
| **Fail-closed** | Từ chối khi quota store không trả lời | Bảo vệ hạn mức, có thể gây outage rộng |
| **Local fallback** | Dùng budget tạm cục bộ | Có thể vượt global quota, cần expiry/limits |

Chọn tùy endpoint và security/business risk. Không đặt fail-open mặc định cho endpoint có chi phí tiền lớn hoặc tấn công brute-force mà chưa đánh giá.

## 9. Identity, công bằng và an toàn của bộ giới hạn

Một limiter không thể hoạt động đúng nếu nó không biết **đang giới hạn ai**.

### 9.1. Per-IP limit không phải per-user limit

Một IP công cộng có thể đại diện cho:

- Hàng nghìn người dùng sau NAT.
- Một công ty qua proxy tập trung.
- Một mạng di động/ISP.
- Một cloud gateway.

Do đó **100 requests/phút mỗi IP** có thể vô tình chặn nhiều người dùng vô can. Ngược lại, attacker phân tán trên hàng nghìn IP có thể vượt qua giới hạn per-IP. Dùng per-IP cho coarse abuse control nhưng cần **identity đáng tin** khi chính sách là per-account/per-tenant.

### 9.2. X-Forwarded-For và ranh giới proxy

Một request có thể mang:

~~~http
X-Forwarded-For: 203.0.113.10, 10.10.0.5
~~~

Nhưng nếu request đến trực tiếp từ Internet, **client có thể tự tạo X-Forwarded-For**. Không dùng header này làm identity limiter nếu edge chưa xóa/ghi đè giá trị do nguồn không tin cậy và bạn chưa xác định chain trusted proxies.

Tương tự, **Forwarded** theo RFC 7239 cần ranh giới tin cậy. Với per-tenant quotas, ưu tiên identity sau authentication/authorization phù hợp hơn tự suy user từ IP.

### 9.3. Authenticated API key/tenant

Một mô hình:

~~~text
API key -> xác thực -> tenantId
tenantId + endpointClass -> rate bucket/quota
~~~

Không ghi nguyên API key vào metrics/logs hoặc dùng key thô làm label có cardinality vô hạn. Có thể dùng **ID nội bộ đã chuẩn hóa**, hashing/anonymization đúng policy, và aggregate metrics thay vì log secrets.

### 9.4. Authentication endpoint và brute-force

Một trang đăng nhập chưa biết identity đã xác thực. Giới hạn chỉ theo userId **sau khi login thành công** sẽ không bảo vệ khỏi password guessing. Có thể kết hợp:

- Per-source/network coarse limits.
- Per-account/login-identifier attempts có bảo vệ chống enumeration.
- Device/session risk signals khi được phép.
- Global overload guards.
- Audit và security policies riêng.

**Rate limit không thay thế MFA, credential hygiene hoặc chính sách chống credential stuffing.** Cũng không nên trả 429 chứa thông tin “tên user này tồn tại” nếu có nguy cơ account enumeration.

### 9.5. High-cardinality key exhaustion

Nếu attacker gửi mỗi request với một key ngẫu nhiên, một bucket per-key không có TTL/eviction có thể làm memory tăng:

~~~text
unique keys = 1 million
state per key = 200 bytes (minh họa)
total raw state ~200 MB
~~~

Chưa kể object overhead, maps và locks. Cần:

- TTL/expiry cho state không hoạt động.
- Số keys tối đa hoặc admission policy.
- Eviction strategy chấp nhận được.
- Giới hạn trước khi tạo state per-user.
- Theo dõi memory và cardinality.

### 9.6. Fairness: một tenant không được chiếm hết global capacity

Ví dụ:

~~~text
Global capacity 100 RPS
Tenant A sends 1000 RPS
Tenant B sends 10 RPS
~~~

Nếu admission FIFO theo thứ tự đến, tenant A có thể chiếm hết slots. Một thiết kế có thể gồm:

~~~text
Per-tenant rate budget
          +
Global concurrency guard
          +
Reserved priority/fair queue
~~~

Fair scheduling có nhiều kỹ thuật: round-robin, weighted fair queues, shares theo plan, reserved capacity. Không có thuật toán nào miễn phí; cần xét **quota/billing contract, latency của tenants nhỏ và nguy cơ starvation**.

### 9.7. Gắn giới hạn với chi phí request thực

Chỉ đếm GET /reports = 1 request có thể bất công khi report có số bản ghi rất khác nhau. Có thể giới hạn:

- Requests/s.
- DB query cost units.
- Bytes upload/download.
- Concurrent long-running jobs.
- CPU/compute budget theo tenant.

Chi phí thực có thể chỉ biết **sau khi xử lý**. Có thể dùng *ước lượng trước* để admission, rồi accounting sau theo hợp đồng; không cho client tự tự do khai cost.

### 9.8. Không lộ quá nhiều thông tin trong rate-limit responses

RateLimit headers hữu ích cho clients, nhưng không nên tiết lộ:

- Tên database/cluster cụ thể.
- Tenant khác đang dùng bao nhiêu resources.
- Nội bộ cấu trúc network.
- Các bucket hoặc keys dùng chống gian lận.

Một HTTP 429 có thể trả **thông tin hữu ích vừa đủ** (Retry-After, policy công khai, request ID), còn chi tiết nội bộ nên ở telemetry được bảo vệ.

## 10. HTTP version, kết nối, body, cache và redirect khi quá tải

### 10.1. HTTP/1.1 keep-alive không phải concurrency limit nghiệp vụ

Giữ kết nối TCP lâu hơn giúp tiết kiệm handshake. Nhưng một kết nối có thể gửi nhiều requests nối tiếp; đồng thời client có thể mở nhiều connections.

**Max connections ≠ max requests/s ≠ max DB queries in flight**. Nếu mục tiêu bảo vệ database, đặt limit ở chỗ nhận biết database operations.

### 10.2. HTTP/2 multiplexing

HTTP/2 cho phép nhiều streams trên một connection. Các thiết lập như **SETTINGS_MAX_CONCURRENT_STREAMS** quản lý số streams đồng thời mà endpoint chấp nhận, nhưng:

- Không định nghĩa quotas trên một API key hay tenant.
- Không thay thế rate limit theo thời gian.
- Không biết request nào đắt.
- Không bảo vệ pool DB trừ khi tương quan với application admission.

Client có thể gửi nhiều streams hợp lệ mà vẫn vượt sức xử lý nghiệp vụ.

### 10.3. HTTP/3 và QUIC flow control

HTTP/3 dùng QUIC, có cơ chế điều tiết dữ liệu và streams. **Flow control theo bytes/streams** bảo vệ buffer và transport; nó không đưa ra quyết định rằng **GET /report** tốn 10 tokens hoặc tenant đã hết quota.

Không nhầm lỗi stream/connection reset với response HTTP 429/503 có headers. Chúng thuộc các tầng khác nhau.

### 10.4. Body upload lớn và admission quá muộn

~~~text
Client POST /upload 1 GB
   |
   | đã gửi gần hết body qua Internet
   v
Server mới kiểm tra quota và trả 429
~~~

Đây là lãng phí băng thông và tài nguyên. Nếu có thể, kiểm tra **authentication/quota/content length** trước khi đọc toàn bộ body, hoặc cung cấp upload session/target được cấp phép trước.

**Expect: 100-continue** có thể giúp một số clients đợi server chấp nhận headers trước khi gửi body, nhưng không bảo đảm tuyệt đối không có body gửi sớm vì client/proxy behavior khác nhau.

### 10.5. Content-Length và transfer encoding

Server có thể áp body size limit:

~~~http
HTTP/1.1 413 Content Too Large
~~~

nếu payload vượt policy. Nếu body streaming/chunked hoặc Content-Length thiếu/không đáng tin, cần enforcement theo **bytes thực nhận**, không chỉ header được client khai.

**413 khác 429:** Một file quá lớn không trở nên hợp lệ chỉ bằng retry sau 10 giây.

### 10.6. Rate limiting trước hay sau cache?

~~~text
Client -> CDN cache HIT -> 200
                 |
                 +--> không đến origin
~~~

Nếu limiter chỉ nằm ở origin, **cache HIT có thể không tiêu quota origin**. Nếu quota là per-billing API request, doanh nghiệp có thể muốn đếm cả cache hits ở gateway/edge; nếu quota để bảo vệ DB thì đếm cache hits có thể không phù hợp.

**Policy phải nói rõ tính quota ở lớp nào**, thay vì chỉ tuyên bố “100 requests/phút” mà không xác định tính một 304/cache HIT ra sao.

### 10.7. 304, 429 và caching

**304 Not Modified** là kết quả cache validation, không phải một redirect hay một cách báo overload. Request validation vẫn tiêu tốn tài nguyên mạng/server nhất định, dù không có response body đầy đủ.

Response 429 có thể chứa thông tin theo account/IP và nên áp caching policy cẩn trọng, ví dụ:

~~~http
Cache-Control: private, no-store
~~~

để tránh shared cache trả nhầm phản hồi limit của user này cho user khác. **Không xem 429 mặc định cacheable theo cùng cách với 200**; phải tuân HTTP caching semantics và chính sách dữ liệu.

### 10.8. 503 qua CDN/proxy

Một 503 có thể xuất phát từ:

- CDN/WAF.
- API gateway.
- Application.
- Upstream service.
- Maintenance rule.

Đừng chỉ thấy **503 Service Unavailable** rồi kết luận **Java backend đã hết threads**. Cần **request IDs, status source, proxy metrics và response headers/logs** để biết tầng trả.

### 10.9. Redirects làm tăng số requests và quota

~~~text
GET /old -> 301 /new
GET /new -> 200
~~~

Client đã tạo **hai HTTP requests** nếu theo redirect; mỗi tầng có thể đếm cả hai theo policy. Quá nhiều 301/302 hops làm tăng load và latency, đặc biệt khi CDN/gateway caches không nhất quán.

Đừng cố tối ưu quota bằng cách bỏ HTTPS redirect bảo mật; hãy công bố canonical HTTPS URL từ đầu và xác định rate accounting trong hợp đồng API.

### 10.10. Content negotiation và quota

Một API có thể trả JSON nhỏ cho client A, file CSV lớn cho client B:

~~~http
Accept: application/json
~~~

so với:

~~~http
Accept: text/csv
~~~

Cost khác nhau dù URI giống. **Accept-Encoding**, Content-Encoding, Vary, compression CPU và response bytes cũng ảnh hưởng load. Weighted limits có thể được xem xét nhưng phải dựa vào số liệu thực.

### 10.11. Không biến mọi overload thành TCP reset

Trả một response **429/503 có Retry-After** giúp cooperative clients biết lý do và điều chỉnh. Nhưng trong overload nghiêm trọng, server có thể **không còn đủ tài nguyên để tạo HTTP response**, dẫn đến connection failures.

Vì vậy cần admission ở tầng **đủ sớm**, còn đủ capacity cho health/metrics/rejections. Không mong mọi request trong DDoS đều nhận một JSON 429 hoàn chỉnh.

## 11. Client có trách nhiệm: retry, backoff, jitter và idempotency

Một server tự giới hạn tốt vẫn có thể bị đánh sập nếu clients xử lý 429/503 bằng cách **retry ngay lập tức**, hoặc nếu mỗi proxy trong chuỗi đều retry cùng request nhiều lần.

### 11.1. Retry storm

~~~text
1.000 clients cùng nhận HTTP 503
             |
             | retry ngay sau 0 ms
             v
1.000 requests mới đến cùng thời điểm
             |
             v
Service vẫn quá tải -> lại 503
             |
             v
Vòng lặp tự khuếch đại
~~~

Ngay cả khi backend ban đầu chỉ chậm trong vài giây, retries đồng loạt có thể kéo dài downtime. Cần **backoff + jitter + attempt budget + deadline + idempotency**.

### 11.2. Exponential backoff

Một mô hình:

\[
d_n = \min(d_{\max},\ d_0 2^n)
\]

với \(d_0\) là base delay và \(n=0,1,2,\ldots\) cho các lần chờ kế tiếp.

Ví dụ \(d_0=0.2\) giây và \(d_{\max}=5\) giây:

~~~text
Retry wait #1: up to 0.2 s
Retry wait #2: up to 0.4 s
Retry wait #3: up to 0.8 s
Retry wait #4: up to 1.6 s
Retry wait #5: up to 3.2 s
Further: cap at 5 s
~~~

Đây là **mức trần trước jitter**, không phải lịch gửi requests cố định cho mọi client.

### 11.3. Jitter giảm tình trạng đồng bộ

Nếu mọi client chờ đúng 1, 2, 4 giây, requests có thể tiếp tục đến cùng lúc. Với **full jitter**, chọn ngẫu nhiên:

\[
\text{delay}_n\sim U(0,\ d_n)
\]

Các client retry rải ra theo thời gian, giảm thundering herd. Một số hệ thống dùng **equal jitter** hoặc **decorrelated jitter**; điều quan trọng là chọn chính sách có ngân sách và kiểm thử, không chỉ thêm số ngẫu nhiên vô hạn.

### 11.4. Tôn trọng Retry-After nhưng không vượt operation deadline

Nếu server gửi:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

nhưng nghiệp vụ yêu cầu kết quả trong **5 giây**, client **không nên ngủ 30 giây rồi tiếp tục như chưa có chuyện gì**. Nó có thể:

- Ngừng thử và trả tín hiệu “thử lại sau” cho caller.
- Đặt công việc vào một workflow nền có deadline riêng nếu được thiết kế.
- Thông báo user thay vì giữ HTTP connection đợi.

Retry-After là **hướng dẫn thời điểm có thể thử**, không bắt buộc mọi caller phải đợi đến đó.

### 11.5. Bounded attempts

Một hợp đồng client minh họa:

~~~text
maxAttempts = 3      # bao gồm request đầu
totalDeadline = 5 s
maxBackoff = 2 s
retryableStatuses = {429, 503}
allowedMethods = {GET, HEAD} trong use case này
~~~

Đừng nhầm **3 attempts** với **3 retries**: 3 attempts nghĩa là request đầu cộng tối đa **2 lần thử lại**.

### 11.6. Không retry mọi status

| Kết quả | Retry mặc định? | Vì sao |
|---|---|---|
| 200/201 thành công | Không | Đã có kết quả |
| 400 Bad Request | Thường không | Client cần sửa input |
| 401 Unauthorized | Không retry mù quáng | Cần quy trình authentication |
| 403 Forbidden | Không retry mù quáng | Quyền truy cập không được phép |
| 404 Not Found | Tùy contract; thường không | Resource không tồn tại theo context |
| 409 Conflict | Tùy conflict/idempotency contract | Không đơn thuần chờ rồi làm lại |
| 413 Content Too Large | Không retry cùng payload | Cần giảm/chia payload |
| **429** | Có thể sau backoff theo policy | Quota/rate limit; có thể hết dài hạn |
| **503** | Có thể cho thao tác an toàn | Service tạm không sẵn sàng |
| 502/504 | Cân nhắc theo contract | Có thể request upstream đã thực hiện side effect |
| DNS/TLS failure | Không đồng nhất | DNS tạm, certificate invalid hoặc policy lỗi cần xử lý riêng |

“Có thể retry” **không phải bắt buộc retry**, nhất là khi deadline hết, quota dài hạn hoặc có rủi ro lặp giao dịch.

### 11.7. GET/HEAD và phương thức có side effects

HTTP định nghĩa GET/HEAD là **safe methods** theo semantics; một ứng dụng GET gây side effect quan trọng là thiết kế sai contract. Với POST/PUT/PATCH/DELETE cần suy xét **idempotency và trạng thái đã commit**.

Ví dụ POST thanh toán:

~~~text
Client POST /charge
  -> server đã commit nhưng response bị mất
Client retry POST /charge
  -> có thể tạo charge thứ hai nếu không có idempotency
~~~

Một **Idempotency-Key** chỉ giúp khi server có hợp đồng xử lý key phù hợp. Không copy retry logic GET sang POST chỉ vì nhận 503.

### 11.8. Retry budget toàn chuỗi

~~~text
Mobile client -> Gateway -> Service A -> Service B
       3 attempts  3 attempts  3 attempts
~~~

Nếu ba tầng độc lập retry tối đa 3 attempts, một action có thể tạo **tới 27 downstream attempts** trong trường hợp xấu (mô hình nhân bậc đơn giản). Thực tế còn phụ thuộc nơi gặp lỗi.

Thiết kế nên quyết định **tầng nào được retry**, giới hạn tổng budget và truyền deadline/cancellation để tránh khuếch đại.

### 11.9. Hedged requests cũng có chi phí

Gửi một request dự phòng khi request đầu chậm có thể giảm tail latency ở một số hệ read-only, nhưng **tăng đồng thời tải lên server**. Không dùng hedging trong overload hoặc trên thao tác ghi nếu không có chính sách idempotency/cancellation mạnh.

### 11.10. Không biến 429 thành vòng polling dày

Nếu API tạo job trả **202 Accepted** với URI tra cứu trạng thái, caller nên polling theo **API contract** (có backoff và deadline), không hỏi vài mili-giây một lần cho tới khi nhận 200.

**202 Accepted khác 429 Too Many Requests**: 202 có thể nói công việc đã được tiếp nhận; 429 nói request bị từ chối vì giới hạn. Không tráo đổi hai status để tránh xây queue hoặc giữ request.

## 12. Spring MVC: demo token bucket và giới hạn in-flight

Phần này xây **ví dụ Java 17+, Spring Boot 3 / Spring MVC (Servlet synchronous)**. Mục tiêu là làm rõ hai chính sách khác nhau:

- **Token bucket**: giới hạn tốc độ requests đi qua trong một JVM.
- **Semaphore**: giới hạn số requests đồng thời thực sự đi qua phần xử lý handler.

Ví dụ chạy trên **localhost:8080** trong một ứng dụng Spring Boot có dependency web phù hợp. Mọi số liệu/cấu hình là **để học**, chưa đủ cho production.

### 12.1. Filter chặn sớm

~~~java
import java.io.IOException;
import java.util.concurrent.Semaphore;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class DemoAdmissionFilter extends OncePerRequestFilter {

    // Chỉ trong MỘT application instance.
    // Cho burst 8 requests, bổ sung trung bình 5 tokens/s.
    private final SimpleTokenBucket bucket =
        new SimpleTokenBucket(8, 5.0);

    // Tối đa 2 synchronous handlers đang chạy cùng lúc.
    private final Semaphore inFlight = new Semaphore(2);

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws ServletException, IOException {

        // Giữ chỗ xử lý trước khi tiêu token.
        if (!inFlight.tryAcquire()) {
            reject(
                response,
                HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                "overloaded",
                "1"
            );
            return;
        }

        try {
            if (!bucket.tryConsumeOne()) {
                reject(
                    response,
                    429,
                    "rate_limited",
                    "2"
                );
                return;
            }

            chain.doFilter(request, response);
        } finally {
            // Phải trả slot cả khi handler ném exception.
            inFlight.release();
        }
    }

    private static void reject(
        HttpServletResponse response,
        int status,
        String code,
        String retryAfterSeconds
    ) throws IOException {
        response.setStatus(status);
        response.setHeader("Retry-After", retryAfterSeconds);
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("application/json");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write(
            "{\"error\":\"" + code + "\"}"
        );
    }

    static final class SimpleTokenBucket {
        private final int capacity;
        private final double refillPerSecond;
        private double tokens;
        private long lastRefillNanos;

        SimpleTokenBucket(int capacity, double refillPerSecond) {
            if (capacity <= 0 || refillPerSecond <= 0.0) {
                throw new IllegalArgumentException(
                    "capacity and refill rate must be positive"
                );
            }
            this.capacity = capacity;
            this.refillPerSecond = refillPerSecond;
            this.tokens = capacity;
            this.lastRefillNanos = System.nanoTime();
        }

        synchronized boolean tryConsumeOne() {
            long now = System.nanoTime();
            long elapsed = Math.max(0L, now - lastRefillNanos);

            double refilled =
                elapsed / 1_000_000_000.0 * refillPerSecond;
            tokens = Math.min(capacity, tokens + refilled);
            lastRefillNanos = now;

            if (tokens < 1.0) {
                return false;
            }
            tokens -= 1.0;
            return true;
        }
    }
}
~~~

### 12.2. Controller với endpoint nhanh và endpoint chờ

~~~java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DemoLoadController {

    @GetMapping("/demo/ping")
    public ResponseEntity<Map<String, Object>> ping() {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("message", "pong"));
    }

    @GetMapping("/demo/work")
    public ResponseEntity<Map<String, Object>> work() {
        try {
            Thread.sleep(300);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return ResponseEntity.status(503)
                .body(Map.of("error", "interrupted"));
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("message", "finished", "waitMs", 300));
    }
}
~~~

**Thread.sleep(300)** tạo **wall-clock wait**, không phải 300 ms CPU computation. Nó phù hợp để thấy in-flight slots bị chiếm bởi một handler chờ; không dùng như mô hình hiệu năng thật của DB hoặc I/O.

### 12.3. Vì sao dùng tryAcquire() thay vì acquire()?

~~~java
if (!inFlight.tryAcquire()) {
    // Trả 503 và dừng nhanh.
}
~~~

**tryAcquire()** không chờ một slot sẵn sàng. Nếu đổi thành **acquire()** không giới hạn, nhiều servlet threads có thể xếp hàng vô hạn để lấy semaphore — bạn đã tạo **một queue mới trong application**.

Nếu cần cho chờ ngắn, có thể cân nhắc **tryAcquire(timeout, unit)** và nhớ xử lý interrupt, deadline, tổng số threads đang chờ. Demo cố ý **reject fast** để dễ quan sát.

### 12.4. Thứ tự concurrency guard và token bucket

Demo kiểm tra **semaphore trước**, rồi mới trừ token. Lý do: request bị 503 vì không còn execution slot **không làm mất token** trong chính sách minh họa.

Nếu đảo thứ tự, một request có thể bị trừ quota rồi ngay sau đó nhận 503 do quá tải; nhiều API có thể không muốn cách accounting đó. Tuy nhiên, điều này phụ thuộc hợp đồng: **một số APIs chủ đích đếm mọi attempts** kể cả failed attempts. Cần quyết định tường minh.

### 12.5. Hai status thể hiện hai nguyên nhân

**429** từ demo:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Cache-Control: no-store
Content-Type: application/json;charset=UTF-8

{"error":"rate_limited"}
~~~

**503** khi không có execution slot:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 1
Cache-Control: no-store
Content-Type: application/json;charset=UTF-8

{"error":"overloaded"}
~~~

Các header ordering, capitalization và charset trên wire **có thể khác theo servlet container/configuration**. Đây là responses minh họa, chưa phải output đã chạy.

### 12.6. Đây chưa phải production limiter

Những giới hạn quan trọng:

1. Bucket và semaphore **chỉ tồn tại trong một JVM**, không bảo đảm quota toàn cụm.
2. Bucket là **global** cho mọi requests; chưa có per-user/tenant fairness.
3. Filter áp cho mọi endpoint; trong production cần xem **health checks, auth, static routes, admin APIs**.
4. Không có distributed store, TTL per-key hoặc xử lý quota account dài hạn.
5. **Retry-After: 2** là giá trị ví dụ tĩnh, **không phải thời điểm reset chính xác** được tính từ bucket.
6. Semaphore chỉ bao vòng **xử lý synchronous Servlet filter**. Với async request processing, **chain.doFilter có thể trả về trước khi response hoàn tất**, làm slot bị giải phóng sớm; phải gắn lifecycle/cancellation phù hợp.
7. Có thể có **container/socket queues trước filter**. Filter không tạo bảo đảm end-to-end bounded queue.
8. Thiếu metrics, audit, config reload, deployment safety và load-test calibration.
9. Bộ lọc không bảo vệ một dependency cụ thể nếu resource bị dùng **ngoài phạm vi filter** (background tasks, event consumers).
10. Filter không thay thế security controls, authentication/authorization, TLS hoặc DDoS protection ở edge.

### 12.7. Vì sao không trả chính xác RateLimit-Remaining trong demo?

Để trả **RateLimit-Remaining/Reset** chính xác và có nghĩa với clients, limiter cần công bố **trạng thái nhất quán của policy**, bao gồm refill và multi-window behavior. Ví dụ cố ý chỉ trả **Retry-After tĩnh minh họa** để tránh dạy học viên đặt Remaining bằng một biến global không có identity.

### 12.8. Mở rộng sang per-tenant trong thực tế

Một thiết kế có thể:

~~~text
1. Authenticate request.
2. Resolve tenantId từ security context.
3. Lookup bucket theo tenantId + endpoint class.
4. Enforce quota bằng atomic shared state nếu cần global limit.
5. Enforce global in-flight semaphore/bulkhead tại app.
6. Emit 429 hoặc 503 với headers/body phù hợp.
7. Record tenant-safe metrics, không log API key thô.
~~~

Chú ý **memory cardinality, TTL state, key eviction, fairness, proxy trust** và concurrency. Không dùng raw header **X-Tenant-ID** do client tự khai làm identity nếu chưa xác thực chữ ký/quyền của header đó.

## 13. Java HttpClient: retry 429/503 có giới hạn cho GET

Một client tốt cần xử lý tín hiệu overload **đúng ngữ nghĩa và không khuếch đại tải**. Đoạn code sau chỉ dùng **GET** tới demo local, **không follow redirects**, có:

- Tối đa **3 attempts**, tính cả request đầu.
- Deadline tổng khoảng **8 giây**.
- Timeout mỗi request không quá **3 giây**.
- Backoff tăng dần với **full jitter**.
- Hỗ trợ **Retry-After delay-seconds** và **RFC 1123 HTTP-date**.
- Dừng nếu phải đợi quá deadline.
- Không retry các status ngoài **429/503**.

### 13.1. Mã Java 17+ hoàn chỉnh

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public class BoundedGetRetryDemo {

    private static final URI TARGET = URI.create(
        "http://localhost:8080/demo/ping"
    );
    private static final int MAX_ATTEMPTS = 3;
    private static final long OVERALL_MS = 8_000;

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        long deadlineNanos =
            System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(OVERALL_MS);

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remainingMs = remainingMillis(deadlineNanos);
            if (remainingMs <= 0) {
                System.out.println("Overall deadline exhausted");
                return;
            }

            HttpRequest request = HttpRequest.newBuilder(TARGET)
                .timeout(
                    Duration.ofMillis(Math.min(3_000, remainingMs))
                )
                .GET()
                .build();

            // Lỗi DNS/TLS/connection trong demo này được truyền lên,
            // không tự retry mọi exception.
            HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
            );

            int status = response.statusCode();
            System.out.printf(
                "Attempt %d -> status %d%n", attempt, status
            );

            if (status != 429 && status != 503) {
                System.out.println("Final body: " + response.body());
                return;
            }

            if (attempt == MAX_ATTEMPTS) {
                System.out.println("Max attempts reached; stop");
                return;
            }

            long baseMaxMs = Math.min(
                2_000L, 200L * (1L << (attempt - 1))
            );
            long jitterMs = ThreadLocalRandom.current()
                .nextLong(baseMaxMs + 1L);
            jitterMs = Math.max(50L, jitterMs);

            long serverHintMs = retryAfterMillis(response);
            long delayMs = Math.max(jitterMs, serverHintMs);

            remainingMs = remainingMillis(deadlineNanos);
            if (delayMs >= remainingMs) {
                System.out.println(
                    "Cannot retry within overall deadline"
                );
                return;
            }

            System.out.println(
                "Back off for " + delayMs + " ms"
            );
            Thread.sleep(delayMs);
        }
    }

    private static long remainingMillis(long deadlineNanos) {
        long nanos = deadlineNanos - System.nanoTime();
        return TimeUnit.NANOSECONDS.toMillis(nanos);
    }

    private static long retryAfterMillis(
        HttpResponse<?> response
    ) {
        String value = response.headers()
            .firstValue("Retry-After")
            .orElse("")
            .trim();

        if (value.isEmpty()) {
            return 0L;
        }

        // Giới hạn tối đa dùng ở demo để tránh header quá lớn.
        try {
            long seconds = Long.parseLong(value);
            return Math.min(60L, Math.max(0L, seconds)) * 1_000L;
        } catch (NumberFormatException ignored) {
            // Thử dạng HTTP-date dưới đây.
        }

        try {
            Instant date = ZonedDateTime.parse(
                value, DateTimeFormatter.RFC_1123_DATE_TIME
            ).toInstant();
            long delta = Duration.between(
                Instant.now(), date
            ).toMillis();
            return Math.min(60_000L, Math.max(0L, delta));
        } catch (DateTimeParseException ignored) {
            return 0L;
        }
    }
}
~~~

### 13.2. Bảo vệ nào đã có?

- **Không retry POST/PUT/PATCH**: body và side effects không bị phát lại bởi ví dụ.
- **Không tự follow redirect**: 301/302/307 không làm client gửi sang host bất ngờ.
- **Có bounded attempts**: 429/503 không tạo vòng vô hạn.
- **Có jitter**: nếu nhiều clients chạy, lịch retries không hoàn toàn đồng nhất.
- **Có deadline**: không ngủ khi biết chắc không thể hoàn thành trong ngân sách.
- **Có Retry-After**: không bỏ qua hướng dẫn chờ của server nếu hợp lệ.

### 13.3. Những gì ví dụ chưa xử lý

1. **Không hỗ trợ mọi dạng HTTP-date lịch sử**; chỉ parse dạng RFC 1123 phổ biến. Production client cần parser đúng HTTP Semantics nếu cần hỗ trợ đầy đủ.
2. **Không retry IOException/HttpTimeoutException**, DNS/TLS errors; đó là chủ đích để tránh retry lỗi bảo mật hoặc không rõ outcome.
3. Không tích hợp **idempotency keys**, authentication, global retry budget hoặc distributed concurrency.
4. **Thread.sleep** chặn thread hiện tại; trong server phản ứng quy mô lớn cần cơ chế async scheduling phù hợp.
5. Giới hạn server hint **60 giây** là để ngăn sleep vô hạn trong demo; nếu server yêu cầu chờ quá deadline, code **dừng**, không âm thầm thử lại sớm.
6. Không xử lý RateLimit fields để lập lịch; chỉ dựa vào Retry-After và fallback backoff.
7. Không bảo đảm request hoàn tất trước deadline nếu network bất thường; chỉ kiểm tra và gắn timeout từng attempt theo phần ngân sách còn lại.
8. Không có circuit breaker hoặc metrics theo endpoint.

### 13.4. Vì sao không đổi HttpClient Redirect.ALWAYS?

**Redirect** và **retry do overload** là hai quyết định độc lập:

~~~text
302 Location: /new
  -> cân nhắc URI/method/auth khi theo redirect

429 Retry-After: 2
  -> cân nhắc thời gian và khả năng retry chính request
~~~

**HttpClient.Redirect.ALWAYS** không phải một hệ thống retry 429/503 và không đảm bảo làm theo Retry-After. Ngược lại, tự viết retry code không cho phép bạn bỏ qua security checks khi một response trong chuỗi có Location.

### 13.5. Retry-After không luôn tương đương RateLimit-Reset

Một service có thể trả:

~~~http
HTTP/1.1 429 Too Many Requests
RateLimit-Remaining: 0
RateLimit-Reset: 45
Retry-After: 60
~~~

Client không nên đọc **45** và retry sớm hơn **60** chỉ vì trường kia nhỏ hơn. Cách phối hợp nên theo chuẩn/hợp đồng mà service công bố; ở ví dụ GET an toàn, **Retry-After là hướng dẫn chờ chính** được parser hỗ trợ.

### 13.6. Tránh sử dụng timer dày để “canh token”

Một client nhiều threads nếu cứ **polling mỗi 1 ms** tới server để tìm lúc có quota sẽ tạo thêm tải. Nếu có nhu cầu gửi thường xuyên, dùng **local rate limiter hoặc scheduler** theo chính sách từ server, chứ không biến 429 thành vòng busy wait.

## 14. curl: quan sát 429, 503 và thử tải rất nhỏ trên localhost

Với Spring demo ở mục 12 đang chạy, có thể dùng curl để đọc raw responses và thử **mức tải nhỏ tại localhost do bạn quản lý**. Không thực hiện burst/parallel commands với API Internet hay production chưa được cho phép.

### 14.1. Kiểm tra một request

~~~bash
curl -i -v 'http://localhost:8080/demo/ping'
~~~

Thông thường khi bucket còn token và có execution slot, request nhận **200 OK** với JSON.

### 14.2. Đọc headers của 429/503

~~~bash
curl -sS -D - -o /dev/null \
  -w 'status=%{response_code} total=%{time_total}\n' \
  'http://localhost:8080/demo/work'
~~~

**-D -** in response headers; **-o /dev/null** bỏ body hiển thị; **-w** in status và timing. Để có 429/503, phải tạo trạng thái quota/overload tương ứng, không phải mọi request đều nhận lỗi.

### 14.3. Thử token bucket bằng các GET nhanh

Trong Bash có thể thử:

~~~bash
for i in $(seq 1 15); do
  curl -sS -o /dev/null \
    -w 'status=%{response_code}\n' \
    'http://localhost:8080/demo/ping'
done
~~~

Bucket demo có **capacity 8, refill 5 tokens/s**. Nếu 15 requests diễn ra rất nhanh trên một instance vừa khởi động, bạn **có thể** thấy một số 429 sau khi tokens cạn. Nhưng kết quả phụ thuộc thời gian requests, refill, thread scheduling và các request khác; **không hứa chính xác 8 responses 200 và 7 responses 429 trong mọi lần chạy**.

### 14.4. Thử concurrency guard

Trong Bash, trên máy local được phép:

~~~bash
for i in $(seq 1 8); do
  curl -sS -o /dev/null \
    -w 'status=%{response_code}\n' \
    'http://localhost:8080/demo/work' &
done
wait
~~~

Đây là 8 requests chạy gần đồng thời tới endpoint chờ khoảng 300 ms, trong khi semaphore cho **2 synchronous handlers**. Một số có thể nhận 503 do hết slots; một số có thể nhận 429 nếu bucket cạn. **Không suy số chính xác** nếu chưa đo timing/concurrency thực.

### 14.5. So thời gian của 200 và từ chối sớm

~~~bash
curl -sS -o /dev/null \
  -w 'status=%{response_code} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'http://localhost:8080/demo/work'
~~~

Một 503 từ filter có thể nhanh hơn 200 sau Thread.sleep(300) — đó là **fail fast theo chủ đích**, không phải bằng chứng mọi request đều được xử lý nghiệp vụ nhanh hơn.

### 14.6. curl có hỗ trợ retry nhưng không thay thế logic nghiệp vụ

Các tùy chọn như **--retry**, **--retry-delay** hoặc **--retry-max-time** có thể hữu ích khi thử lỗi tạm thời, theo chính sách và phiên bản curl. Tuy nhiên:

- Không dùng retries mù quáng cho POST có side effects.
- Không coi một command retry thành công là bằng chứng không có requests trùng.
- Không gửi nhiều retries song song vào môi trường đang quá tải.
- Kiểm tra exit code và status cuối, không chỉ body.

Đối với response 429/503, ưu tiên xem **headers và server/client policy** trước khi bật retry tự động.

### 14.7. Không benchmark production bằng vòng lặp không giới hạn

Một lệnh kiểu sau **không nên chạy**:

~~~bash
while true; do curl 'https://production.example.com/checkout'; done
~~~

Nó có thể gây tăng tải, kích hoạt side effects và vi phạm phạm vi kiểm thử. Dùng **staging, data giả, RPS/concurrency cap, thời lượng ngắn và tiêu chí dừng**.

### 14.8. PowerShell

~~~powershell
curl.exe -i -v 'http://localhost:8080/demo/ping'
~~~

Trên Windows PowerShell, gọi **curl.exe** khi cần đúng chương trình curl. Các ví dụ Bash dùng **for ...; do** và toán tử chạy nền **&** phải được chuyển cú pháp khi chạy trên PowerShell.

### 14.9. Đọc HTTP trace, không chỉ tổng thời gian

Một response 200 nhanh sau nhiều retries có thể ẩn hàng loạt 429/503 trước đó. Nếu phép đo dùng công cụ có chức năng retry, cần ghi:

~~~text
attempt count
status at each attempt
Retry-After observed
delays applied
total wall-clock time
final status
transport errors
~~~

Chỉ đo **time_total của request cuối** không mô tả thời gian toàn bộ workflow mà user đã trải nghiệm.

## 15. Observability: đo gì để biết bộ giới hạn có tác dụng?

Chỉ đếm tổng **429** là không đủ. Một hệ thống từ chối 100% requests bằng 429 có thể có latency rất thấp nhưng hoàn toàn không phục vụ người dùng.

### 15.1. Các nhóm metrics tối thiểu

| Nhóm | Metric nên có | Câu hỏi trả lời |
|---|---|---|
| **Arrival** | Incoming requests/s, attempts/s | Tải thực sự đến bao nhiêu? |
| **Admission** | Accepted, rate-rejected 429, overload-shed 503 | Vì sao từ chối? |
| **Useful throughput** | Successful completions/s | Có bao nhiêu request hoàn tất đúng? |
| **Latency** | p50/p95/p99, queue wait, handler duration | User đang chờ ở đâu? |
| **Concurrency** | In-flight, semaphore occupancy | Có sát giới hạn không? |
| **Queue** | Depth, wait histogram, abandoned/deadline-expired | Có backlog không còn hữu ích? |
| **Dependencies** | DB acquire wait, calls in flight, errors | Bottleneck nằm ở đâu? |
| **Client behavior** | Retry count, backoff, abandonment | Có retry storm không? |
| **Limiter state** | Tokens, allowed/rejected decisions, store errors | Policy có vận hành đúng? |
| **Fairness** | Accepted/rejected theo tenant class | Một khách có chiếm hết capacity không? |

### 15.2. Một tập metrics có nhãn an toàn

~~~text
http_requests_total{route="/demo/work",method="GET",status="503"}
http_admission_decisions_total{reason="global_concurrency"}
http_admission_decisions_total{reason="rate_limit"}
http_in_flight_requests
http_queue_depth{pool="reports"}
http_queue_wait_seconds_bucket{pool="reports",le="0.1"}
http_request_duration_seconds_bucket{route="/orders",le="1.0"}
dependency_in_flight{service="payment"}
retry_attempts_total{upstream="payment"}
~~~

Đây là **tên metrics minh họa**, không phải tên bắt buộc từ Micrometer/Prometheus. Dùng **route templates/endpoint classes**, không đưa **raw URL đầy query, API keys, user IDs hoặc request IDs** vào label vì cardinality và privacy.

### 15.3. Phân biệt offered load và accepted load

Ví dụ trong một giây:

~~~text
Incoming:      200 requests
Accepted:      100 requests
429:            70 requests
503:            30 requests
Successful:     98 responses
Other outcomes: 2 errors/timeouts
~~~

Một dashboard chỉ đo **100 requests accepted** có thể bỏ qua lượng tải thật **200** và không biết clients đang bị giới hạn tới mức nào. Cần đo **offered load** tại tầng đầu và outcomes tại các tầng sau.

### 15.4. p95 của successful requests không đủ

Nếu sau bật limiter:

~~~text
Before:
  accepted = 100%, successful = 90%, p95(success) = 2.0 s

After:
  accepted = 10%, successful of accepted = 99%, p95(success) = 0.1 s
~~~

thì p95 đẹp nhưng 90% traffic bị từ chối. Có thể cần **nâng capacity, sửa bottleneck hoặc điều chỉnh policy**, tùy SLO. Luôn công bố **tỷ lệ 429/503, admitted throughput, completed throughput và latency** cùng nhau.

### 15.5. Theo dõi queue wait thay vì chỉ depth

Queue depth cao là dấu hiệu hữu ích, nhưng một queue 30 entries có thể:

- Chờ vài ms nếu workers xử lý nhanh.
- Chờ vài giây nếu một dependency đang khóa.

Đo **queue wait histogram** và **age of oldest item** giúp biết requests còn khả năng hoàn thành trước deadline không.

### 15.6. Metrics cho client retries

Nên phân biệt:

~~~text
original_business_operations
initial_http_attempts
retry_http_attempts
attempts_by_status
operations_completed
operations_abandoned
~~~

Nếu retry attempts tăng cùng 503, client có thể đang khuếch đại tải. Một request ID/operation ID có thể giúp gắn attempts cùng nghiệp vụ, nhưng **không ghi raw secret identifiers** vào logs.

### 15.7. Tìm nguồn 503

Quan sát logs/metrics từ:

~~~text
CDN/WAF
API Gateway / Load balancer
Application
Downstream
~~~

Một 503 client nhận được có thể không bao giờ tới ứng dụng. Phải liên kết **request ID hoặc trace ID**, đồng thời xác minh source-of-response; không kết luận từ một application log không có request.

### 15.8. Distributed tracing và queue spans

Một trace minh họa:

~~~text
Gateway ingress:       800 ms
  Queue wait:          500 ms
  Application handler: 280 ms
    DB call:           210 ms
~~~

Các spans có thể lồng nhau. **Không cộng duration của span cha và con**, cũng không suy phần chênh lệch là network RTT nếu scope chưa tương thích.

### 15.9. Hành vi limiter store phân tán

Nếu dùng Redis/kv store để cấp rate tokens, cần đo:

- Store operation latency.
- Availability/timeouts.
- Atomic operation failures.
- Fail-open/fail-closed/fallback decisions.
- Key cardinality/memory/evictions.
- Approximation error giữa regions/instances.

Một limiter store quá chậm có thể làm request latency **tăng trước khi vào application**, trở thành bottleneck mới.

### 15.10. Chỉ số hoạt động thật của chính sách

Một policy tốt có thể đạt:

~~~text
Sustained accepted RPS: ổn định ở capacity hữu ích
p95 accepted latency:   trong SLO
Queue wait:             bounded
429/503:                hợp lý theo offered load
Dependency errors:      không leo thang
Recovery after spike:   nhanh và không retry storm
Fairness:               tenants nhỏ vẫn có capacity
~~~

**Không có một tỷ lệ 429 hoặc mức sử dụng CPU tối ưu chung**; phải dựa vào ứng dụng, business quota và SLO.

## 16. Kiểm thử tải và hiệu chỉnh giới hạn có kiểm soát

Một token bucket dung lượng lớn hoặc semaphore tối đa 100 không tự chứng minh giá trị 100 là đúng. Cần thử ở **workload đại diện** và quan sát throughput/tail/error khi tăng arrivals.

### 16.1. Xác định mục tiêu test

Ví dụ:

> Khi arrival rate vượt năng lực xử lý, hệ thống phải trả 429/503 nhanh, giữ p95 của **accepted requests** trong giới hạn, không làm DB pool cạn và hồi phục khi burst kết thúc.

Đây là mục tiêu khác với “xử lý càng nhiều RPS càng tốt”. Đo cả accepted success rate và rejected attempts.

### 16.2. Một ma trận test

| Kịch bản | Thứ cần kiểm tra |
|---|---|
| Steady load dưới rate limit | Không từ chối sai, p95 ổn định |
| Burst vừa đủ token | Có chấp nhận burst như policy |
| Burst vượt token | Có 429, không tốn CPU lớn cho rejection |
| Concurrency vượt slots | Có 503 hoặc queue bounded như policy |
| Load kéo dài trên capacity | Không queue tăng vô hạn |
| Một tenant chiếm nhiều traffic | Tenant nhỏ còn capacity theo fairness policy |
| DB chậm đột ngột | In-flight giảm/admission bảo vệ DB |
| Limiter store outage | Fail-open/fail-closed đúng kế hoạch |
| Client retry 429/503 | Jitter và budget, không thundering herd |
| POST nhạy cảm gặp 503 | Không duplicate effects |
| Multi-instance scaling | Limit toàn cụm/per-instance đúng contract |
| Hủy request giữa queue | Cancellation/slot accounting đúng |

### 16.3. Bảo đảm phép thử không gây hại

- Chỉ test trên **staging/sandbox hoặc hệ thống có quyền rõ ràng**.
- Dùng accounts, API keys và dữ liệu thử nghiệm.
- Không kích hoạt thanh toán, gửi email/SMS thực hoặc xóa dữ liệu người dùng.
- Giới hạn **concurrency/RPS, thời lượng và quy mô payload**.
- Có **stop conditions** và rollback procedure.
- Xem capacity của load generator, không chỉ server.

### 16.4. Ramp load và hold

Một kịch bản minh họa:

~~~text
0–2 min:     10 RPS  (warm-up)
2–4 min:     25 RPS  (steady baseline)
4–6 min:     50 RPS  (gần limit)
6–7 min:    100 RPS  (short burst)
7–9 min:     25 RPS  (recovery)
~~~

Chọn mức tải theo hạ tầng thật; không lấy những con số này làm lời khuyên chạy vào môi trường production.

### 16.5. Đo open-loop và closed-loop khác nhau

**Closed-loop:** Virtual users gửi request sau khi request trước kết thúc. Khi server chậm, tốc độ requests có thể tự giảm, che bớt queue saturation.

**Open-loop/arrival-rate:** Phát requests theo lịch đến mục tiêu, có thể bộc lộ queue buildup và 429/503. Phải kiểm tra load generator có thực sự phát đúng offered rate.

Vấn đề **coordinated omission** có thể làm tail latency bị đánh giá thấp nếu test không ghi nhận phần chờ mà workload thực sẽ chịu. Cần biết mô hình traffic trước khi diễn giải p99.

### 16.6. Đo cả body, methods và content negotiation

Đừng test chỉ **GET /health** rồi chọn giới hạn cho **POST /checkout**. Workload nên có các nhóm:

~~~text
GET cached resource
GET search with DB
POST small JSON
POST large body / upload
GET streaming export
Authenticated vs unauthenticated routes
~~~

Các loại khác nhau có CPU, DB, network, body buffering và authentication costs khác nhau. Header **Accept-Encoding**, cache status và payload distribution cần được kiểm soát.

### 16.7. Đo improvement đúng cách

Trước:

~~~text
Peak offered load = 200 RPS
Completed success = 50 RPS
Timeout/error rate high
p99 accepted latency = 12 s
Queue grows continuously
~~~

Sau:

~~~text
Peak offered load = 200 RPS
Completed success = 90 RPS
429/503 = bounded rejects with clear policy
p99 accepted latency = 700 ms
Queue stays bounded
Recovery after burst improves
~~~

Đây là số liệu giả định. **Từ chối có kiểm soát** có thể cải thiện useful throughput, nhưng phải cân nhắc yêu cầu người dùng và phân bổ công bằng. Không gọi “thành công” nếu limiter làm phần lớn traffic hợp lệ bị từ chối ở mức tải thấp hơn năng lực thật.

### 16.8. Điều kiện dừng

Một phép thử cần dừng khi:

- Tài nguyên hạ tầng vượt ngưỡng an toàn.
- Errors/timeouts tăng không kiểm soát.
- DB pool/queue bị căng đến mức đe dọa service khác.
- Tài nguyên của load generator bắt đầu bão hòa.
- Có dấu hiệu side effects hoặc dữ liệu thử không cô lập đúng.

Ngưỡng cụ thể do người vận hành phê duyệt; không có giá trị RPS hay CPU universal.

### 16.9. Báo cáo sau test

~~~text
Environment/build:
Region/HTTP version:
Client load model:
Test window and duration:
Request mix/method/body sizes:
Rate limit policy and scope:
Concurrency/queue limits:
Actual offered RPS:
Accepted RPS:
Completed success RPS:
429 / 503 / transport errors:
p50 / p95 / p99 (with scope):
In-flight and queue wait:
DB/CPU/GC/network:
Client retries/backoff:
Recovery time:
Findings and next hypothesis:
~~~

### 16.10. Capacity thay đổi theo thời gian

Một limit đúng tuần này có thể sai sau khi:

- Database chậm vì data growth.
- Deployment có regression.
- Traffic mix đổi từ GET sang report.
- Một vùng hạ tầng gặp outage.
- Autoscaling thêm/bớt instances.

Do đó policy nên có **observability, versioning, review và an toàn khi thay đổi**. Không điều chỉnh limit dựa trên một con số RPS đo một lần rồi quên theo dõi.

## 17. Tình huống chẩn đoán: đọc lỗi trước khi tăng giới hạn

### 17.1. Tình huống A — Một tenant bị 429, server còn CPU

~~~text
Tenant A: 100 requests trong 1 giây
Policy:   20 tokens burst, 10 tokens/s
Result:   nhiều 429
CPU app:  25%
~~~

**Diễn giải:** Rate limiter có thể đang thực thi đúng chính sách; 429 không chứng minh server quá tải. Kiểm tra **policy dành cho tenant A, thời điểm reset, key dùng để đếm, distributed state** và liệu burst có phù hợp contract.

**Không sửa ngay:** Tăng worker pool vì thấy 429.

### 17.2. Tình huống B — 503 đồng loạt nhưng app CPU thấp

~~~text
Client: 503 Service Unavailable
Gateway upstream queue: cao
App CPU: 20%
DB connection acquire: 2 s
~~~

**Giả thuyết:** DB pool hoặc downstream capacity đang giới hạn, làm request bị dồn. CPU thấp không phủ định overload.

**Kiểm tra tiếp:** DB connections active/pending, query duration, locks, transaction hold time, gateway in-flight, application request queue và retries.

**Không sửa ngay:** Chỉ tăng timeout hoặc servlet threads.

### 17.3. Tình huống C — Nhiều users bị 429 chung IP

~~~text
Company NAT public IP: one address
Employees: 200 distinct users
Per-IP limit: 100 requests/minute
~~~

**Giả thuyết:** Per-IP limit đang gộp nhiều người. Cần dùng identity đã xác thực hoặc policy có chia sẻ phù hợp, không coi một IP là một con người.

### 17.4. Tình huống D — Limiter store lỗi và API ngừng phục vụ

~~~text
Redis unavailable
Limiter policy: fail-closed
All requests -> 503
Application/DB vẫn hoạt động
~~~

**Diễn giải:** Overload signal có thể đến từ **hạ tầng kiểm soát quota**, không phải service business logic. Cần theo dõi limiter store, fallback policy và phạm vi áp dụng.

**Không sửa bằng:** Tắt limiter cho mọi endpoint nhạy cảm mà không đánh giá abuse/chi phí.

### 17.5. Tình huống E — 429 nhanh nhưng business success giảm

~~~text
Before: 95 successful requests/s, p95 250 ms
After:  20 successful requests/s, p95 50 ms, 429 nhiều
~~~

**Diễn giải:** p95 của accepted requests đẹp do đã từ chối quá nhiều, không chắc là cải thiện hệ thống. Cần so **offered load, success throughput, reject rate và SLO**.

### 17.6. Tình huống F — Retry storm sau một outage ngắn

~~~text
12:00:00 database chậm trong 5 s
12:00:05 DB phục hồi
12:00:05 clients đồng loạt retry 503
12:00:06 DB lại bão hòa
~~~

**Giả thuyết:** Retry synchronization/amplification gây bão hòa lại. Kiểm tra attempts per operation, Retry-After, backoff/jitter, client rate limit và global concurrency.

### 17.7. Tình huống G — API 429 dù RateLimit-Remaining vẫn dương

~~~http
HTTP/1.1 429 Too Many Requests
RateLimit-Remaining: 5
Retry-After: 2
~~~

**Không tự khẳng định server sai.** Có thể có **nhiều policies/windows** (ví dụ limit concurrent và per-minute), dữ liệu header đã thay đổi vì requests đồng thời hoặc có lỗi triển khai. Cần đọc **các giới hạn mà header đại diện**, version/scope và server telemetry. Nếu phát hiện header công bố sai contract, sửa sự nhất quán.

### 17.8. Tình huống H — HTTP/2 một connection nhưng rất nhiều streams

~~~text
1 TCP connection
100 concurrent HTTP/2 streams
Each stream starts a DB query
DB pool only 20
~~~

**Diễn giải:** Giới hạn TCP connections không bảo vệ DB pool. Cần application/dependency concurrency controls; protocol stream-level controls không hiểu chi phí truy vấn.

### 17.9. Tình huống I — Token bucket theo mỗi pod khác global quota

~~~text
Pod A: 20 req/s
Pod B: 20 req/s
Pod C: 20 req/s
Published tenant quota: 20 req/s toàn hệ thống
~~~

Nếu ba buckets độc lập, một tenant có thể gửi gần **60 req/s** khi load trải đều. **Giải pháp:** shared atomic state/quota partitioning hoặc hợp đồng minh bạch về per-instance limits và mức sai lệch chấp nhận.

### 17.10. Tình huống J — 202 nhưng job chưa hề được nhận

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/42
~~~

Nếu service trả 202 nhưng không persist/enqueue job thành công vì queue đầy, client có thể tưởng công việc đã được tiếp nhận. **202 không nên dùng để che việc admission thất bại**. Khi queue full, phản hồi overload phù hợp và phải có acceptance/commit contract rõ.

### 17.11. Tình huống K — Upload bị tính quota sau khi gửi hết body

~~~text
Client uploads 2 GB
Server then replies 429 because quota is exhausted
~~~

**Vấn đề:** băng thông và memory/CPU có thể đã tiêu tốn trước khi từ chối. Cần xem khả năng **early admission**, body size/quota checks và protocol upload session. Server vẫn phải enforce actual bytes để chống khai Content-Length sai.

### 17.12. Tình huống L — CDN trả 503 nhưng origin không có log

~~~text
Browser -> CDN: 503
Origin requests during incident: near zero
~~~

**Giả thuyết:** Sự cố/quy tắc ở CDN, DNS/upstream health hoặc CDN-to-origin connection. Đối chiếu CDN logs/headers, load balancer health và connection errors trước khi sửa Java service.

### 17.13. Tình huống M — 429 do tài khoản hết quota tháng

~~~text
Plan quota: 1 million calls/month
Remaining: 0
Client retries every second
~~~

**Diễn giải:** Đây không phải burst ngắn có thể hồi phục sau 1 giây. Client nên hiển thị/quản lý quota đúng contract, ngừng retries và có thể hướng dẫn nâng quota hoặc chờ kỳ reset.

### 17.14. Tình huống N — User A chiếm hết slots

~~~text
Global in-flight limit = 50
Tenant A keeps 50 long-running jobs active
Tenant B GET /status cannot obtain slot
~~~

**Giải pháp cần xem:** bulkhead, per-tenant in-flight budgets, fairness, reserved capacity cho health/status, deadline/cancellation của jobs. Không chỉ tăng global slots làm DB quá tải thêm.

### 17.15. Tình huống O — Thay 429 bằng 200 rỗng

Một team muốn tránh client “bị lỗi” nên luôn trả **200 OK với danh sách rỗng** khi server hết quota. Cách này làm sai ngữ nghĩa: client có thể hiểu **không có dữ liệu** thay vì **request đã bị từ chối**.

**Cách đúng:** Dùng **429/503** phù hợp cùng body có cấu trúc, Retry-After nếu hợp lý và metrics rõ ràng. Không biến overload thành **success giả**.

## 18. Checklist thiết kế và vận hành

### 18.1. Chính sách nghiệp vụ

- Có **đơn vị hạn mức** rõ: requests, bytes, jobs, DB-cost units?
- Giới hạn theo **IP, API key, tenant, account, endpoint class** nào?
- Có phân biệt **burst allowance** và long-term quota không?
- Có workload nào phải được **reserved capacity** không?
- Có cơ chế giải thích/giải quyết hết quota cho người dùng không?
- Có xác định thời điểm reset/quy tắc tính failed attempts không?

### 18.2. Admission và hàng đợi

- Có giới hạn **in-flight** ở chỗ bảo vệ dependency đắt không?
- Queue có **capacity và max wait** không?
- Có **deadline/cancellation propagation** tới công việc đang chờ không?
- Có phát hiện và loại bỏ công việc đã quá hạn không?
- Có chặn được queue/threads tăng không giới hạn ở servlet, executor và DB pool không?
- Có đo **queue depth, age, wait histograms và drop reasons** không?

### 18.3. HTTP contracts

- Dùng **429** cho client vượt rate/quota, **503** cho tạm không sẵn sàng do overload?
- Có phân biệt **408/413/502/504** khi đúng ngữ nghĩa không?
- **Retry-After** có đúng thời gian, parse được cả seconds/date không?
- RateLimit fields có được tính theo **phạm vi nhất quán** không?
- Error body có không chứa user/cluster secrets không?
- Cache-Control có tránh shared-cache leak với response cá nhân không?
- CORS/Access-Control-Expose-Headers được cân nhắc nếu browser SDK cần đọc RateLimit headers hợp lệ không?

### 18.4. Security và fairness

- Chỉ tin **X-Forwarded-For/Forwarded** từ trusted proxies?
- Có per-tenant fair shares khi cần?
- Có chống high-cardinality per-key state exhaustion?
- Có hạn chế account enumeration và abuse trên login/password reset?
- Có xác minh API keys/tenant identity trước khi tính chính sách phù hợp?
- Có kế hoạch fail-open/fail-closed khi limiter store lỗi?

### 18.5. Client

- Có **retry budget và overall deadline**?
- Có backoff có **jitter**?
- Có tôn trọng Retry-After khi retry là hợp lệ?
- Có ngừng retry khi quota dài hạn chưa thể phục hồi?
- Có tránh retries với POST thanh toán không có idempotency contract?
- Có phân biệt HTTP 429/503 với TLS/DNS/timeout không?
- Có kiểm tra redirects và auth scope nếu client auto-follow không?

### 18.6. Observability và kiểm thử

- Có đo **offered, accepted, completed, rejected** RPS?
- Có p50/p95/p99 latency cho successful/failed và overall workflow?
- Có CPU, memory, GC, DB pool, dependency và queue metrics?
- Có per-tenant fairness/limit hit metrics với cardinality an toàn?
- Có workload test **cache HIT/MISS, request body sizes, HTTP versions**?
- Có test phục hồi sau burst và outage/retry storm?
- Có stop conditions và quyền thử tải rõ ràng?

### 18.7. Chọn cách kiểm soát nhanh

~~~text
Client vượt hạn mức sử dụng?
        -> Per-identity rate/quota limit -> 429

Service không còn capacity xử lý?
        -> Global admission/load shedding -> 503

Dependency bị bão hòa dù app còn CPU?
        -> Dependency concurrency / bulkhead / circuit breaker

Request chờ quá deadline?
        -> Reject/cancel pending work; không queue vô hạn

Burst ngắn hợp lệ?
        -> Token bucket hoặc bounded queue theo SLO

Many clients retry đồng thời?
        -> Backoff+jitter+retry budget+Retry-After

Một tenant chiếm hết slots?
        -> Per-tenant limits và fairness/reservations
~~~

## 19. Bài tập thực hành có đáp án

Các bài tập là **tình huống minh họa**, không giả định các domain ví dụ có endpoint thật. Với bài có số liệu, giả sử các đơn vị và điều kiện được cho là ổn định **chỉ trong phạm vi bài toán**; hệ thống thật vẫn phải đo, không suy capacity tuyệt đối từ một công thức.

### Bài 1 — Rate limit hay concurrency limit?

Một hệ thống cho mỗi API key tối đa 60 requests/phút nhưng chỉ chạy tối đa 4 báo cáo cùng lúc. Đây là một hay hai cơ chế?

**Đáp án:** **Hai cơ chế**: rate limit 60 requests/phút theo API key, và concurrency limit 4 reports in flight. Một client có thể nằm dưới 60/phút nhưng cùng lúc gửi 10 báo cáo và bị chặn bởi giới hạn đồng thời.

### Bài 2 — 429 hay 503?

Một tenant vượt hạn mức 100 requests/phút, các tenants khác vẫn hoạt động bình thường. Status HTTP nào thể hiện lý do thích hợp?

**Đáp án:** Thường là **429 Too Many Requests**. Đây là hạn mức của client/tenant, không chứng minh service tạm ngừng phục vụ cho mọi người.

### Bài 3 — Global overload

Database không nhận được thêm connections và tất cả requests mới đều khó hoàn thành. Gateway quyết định từ chối sớm. Status nào thường hợp lý?

**Đáp án:** **503 Service Unavailable**, có thể kèm Retry-After nếu có hướng dẫn thời gian phù hợp. Cần bảo vệ requests đang xử lý và điều tra DB pool/downstream.

### Bài 4 — Retry-After delay-seconds

Client nhận:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
~~~

Điều gì nên xảy ra?

**Đáp án:** Không retry ngay. Nếu thao tác cho phép retry, client có thể chờ khoảng **20 giây** hoặc dừng sớm nếu **deadline** không cho phép. Không có bảo đảm request sau 20 giây chắc chắn thành công.

### Bài 5 — Retry-After HTTP-date

Header sau có đúng cùng dạng với **Retry-After: 20** không?

~~~http
Retry-After: Sun, 29 Nov 2026 10:10:00 GMT
~~~

**Đáp án:** **Không.** Đây là dạng **HTTP-date**, chỉ một thời điểm. Client phải parse ngày/giờ và xem clock/skew; không cố parse thành một số giây.

### Bài 6 — Fixed window boundary burst

Limiter cho tối đa **100 requests trong mỗi phút lịch**. Client gửi 100 requests ở cuối phút A và 100 requests ở đầu phút B. Có thể có gần 200 requests chỉ trong vài giây không?

**Đáp án:** **Có.** Fixed windows có rủi ro **boundary burst**. Sliding window hoặc token bucket phù hợp hơn nếu muốn hạn chế burst ngắn theo chính sách.

### Bài 7 — Token bucket tại thời điểm đầu

Bucket **B=10 token**, mỗi GET tốn 1 token. Client gửi **18 GET cùng lúc** khi bucket đầy. Theo mô hình lý tưởng, bao nhiêu được chấp nhận ngay?

**Đáp án:** **10** requests được chấp nhận, **8** bị từ chối hoặc trì hoãn theo policy. Điều này không có nghĩa worker capacity là 10: đó là rate budget.

### Bài 8 — Refill sau 1,2 giây

Sau Bài 7, bucket còn 0 token. Tốc độ refill **r=5 token/s**. Nếu không có request mới, sau 1,2 giây bucket có bao nhiêu token?

**Đáp án:** Khoảng \(5\times1.2=\mathbf{6}\) token, chưa chạm capacity 10. Triển khai thật có thể lượng tử hóa refill.

### Bài 9 — Thay burst capacity

Cùng refill rate 10 token/s, tăng capacity từ B=20 lên B=100. Điều gì đổi?

**Đáp án:** **Burst allowance** tăng từ tối đa 20 lên 100 requests cost 1 khi bucket đầy. **Long-term refill rate** vẫn 10 token/s; không tạo thêm capacity CPU/DB.

### Bài 10 — Token weighted

Bucket còn **7 tokens**. Một báo cáo cần **cost=10 tokens**. Refill **2 tokens/s**. Bỏ qua cạnh tranh, phải chờ ít nhất bao lâu để đủ?

**Đáp án:** \((10-7)/2=\mathbf{1,5}\) giây lý tưởng. Các requests khác hoặc policy khác có thể khiến thời gian thực dài hơn.

### Bài 11 — Little's Law

Một dịch vụ ổn định hoàn tất trung bình **80 requests/s**, mỗi request ở trong scope đo trung bình **0,25 giây**. Số requests trong hệ trung bình?

**Đáp án:** \(L=\lambda W=80\times0.25=\mathbf{20}\). Đây là average concurrency trong scope, không phải p99 hay số threads bắt buộc.

### Bài 12 — Queue wait

Trong trạng thái ổn định, queue có trung bình **30 items**, thông lượng qua queue là **100 items/s**. Average wait xấp xỉ bao nhiêu?

**Đáp án:** \(W_q=L_q/\lambda=30/100=\mathbf{0,3}\) giây. Kết quả là **mean wait**, không phải max/p95.

### Bài 13 — Backlog tăng

Arrival rate đều **120 RPS**, sustainable completion rate **100 RPS**, không drops và không đổi capacity. Trong 10 giây, backlog tăng lý tưởng xấp xỉ bao nhiêu?

**Đáp án:** \((120-100)\times10=\mathbf{200}\) requests. Trong thực tế có timeouts, traffic variation và capacity sụt khi overload; đây là mô hình đơn giản.

### Bài 14 — Queue size 10.000

Worker capacity không đổi nhưng team tăng queue capacity từ 100 lên 10.000 để giảm 503. Có chắc p95/p99 tốt lên không?

**Đáp án:** **Không.** Queue lớn có thể che lỗi ngắn hạn nhưng làm tăng wait, memory và số công việc quá deadline. Phải đo queue wait và useful throughput, không chỉ số 503.

### Bài 15 — 202 Accepted

Job queue đã đầy và service **không nhận được** một report job. Team muốn trả 202 để client thấy “thành công”. Có đúng semantics không?

**Đáp án:** **Không.** 202 gợi ý request đã được tiếp nhận để xử lý bất đồng bộ. Nếu không nhận job vì overload, phải báo status phù hợp, tránh success giả.

### Bài 16 — 413 khác 429

Client upload một file **3 GB**, nhưng API chỉ cho phép body tối đa 100 MB. Có nên trả 429 và hẹn 5 giây thử lại cùng file không?

**Đáp án:** **Không.** Dùng **413 Content Too Large** theo policy kích thước. Retry cùng file sau 5 giây không khắc phục điều kiện vượt giới hạn bytes.

### Bài 17 — HTTP/2 streams

Một client mở **một HTTP/2 connection** nhưng phát 100 requests đồng thời đến DB. Giới hạn số TCP connections = 10 có đủ bảo vệ DB không?

**Đáp án:** **Không.** HTTP/2 multiplexes streams; số TCP connections không bằng số HTTP requests hay DB queries. Cần application/downstream concurrency limit.

### Bài 18 — NAT và per-IP fairness

200 người dùng cùng một công ty dùng chung một public IP, limiter chỉ cho 100 requests/phút mỗi IP. Có khả năng chặn người dùng hợp lệ không?

**Đáp án:** **Có.** Per-IP có thể gộp nhiều users qua NAT. Với quotas theo account/tenant, dùng identity được xác thực và chính sách fairness; per-IP vẫn có thể hữu ích cho coarse abuse control.

### Bài 19 — X-Forwarded-For giả mạo

Ứng dụng lấy **X-Forwarded-For** từ Internet làm key limiter mà không có trusted proxy validation. Hệ quả?

**Đáp án:** Client có thể thay header để đổi danh tính/IP tính quota, dẫn tới bypass hoặc làm sai fairness. Edge cần strip/overwrite metadata không tin cậy và ứng dụng chỉ trust proxy đã xác định.

### Bài 20 — Global quota trên nhiều pods

Một tenant có quota **20 requests/s toàn cụm** nhưng có 3 pods, mỗi pod độc lập cấp 20/s. Client phân phối đều requests. Tổng có thể gần bao nhiêu?

**Đáp án:** Có thể gần **60 requests/s**, vượt quota toàn cụm. Cần shared/partitioned quota state với mức nhất quán phù hợp, hoặc đổi contract thành limit khác.

### Bài 21 — Limiter state high-cardinality

Một attacker gửi 1 triệu request với một triệu key ngẫu nhiên. Hệ thống tạo bucket không bao giờ expire cho từng key. Rủi ro?

**Đáp án:** Memory/state exhaustion, có thể trở thành DoS. Dùng TTL/eviction, key-count budgets, identity validation và coarse admission trước khi tạo state mới.

### Bài 22 — Fail-open hay fail-closed?

Shared quota store tạm hỏng. Team muốn mặc định cho mọi request qua limiter. Có luôn là lựa chọn an toàn không?

**Đáp án:** **Không.** Fail-open tăng availability nhưng có thể gây abuse/chi phí và overload; fail-closed bảo vệ quota nhưng gây outage. Phải chọn theo endpoint/security/business risk và có fallback/observability được phê duyệt.

### Bài 23 — Retry storm

1.000 clients nhận 503 rồi đều retry đúng sau 1 giây, lặp lại. Cần hai thay đổi phía client nào?

**Đáp án:** **Exponential backoff có jitter** và **retry budget/deadline**; đồng thời tuân Retry-After khi hợp lệ. Hạn chế retries lồng nhau giữa gateway/services.

### Bài 24 — Retry-After vượt deadline

HTTP client cần kết quả trong 4 giây, nhưng API trả **429 Retry-After: 30**. Client có nên chờ 30 giây trong cùng synchronous operation?

**Đáp án:** **Không**, nếu contract deadline 4 giây. Dừng/propagate overload hoặc chuyển sang workflow khác đã được thiết kế; không retry sớm hơn hướng dẫn mà gây thêm tải.

### Bài 25 — POST thanh toán gặp timeout

Client POST thanh toán bị timeout; không biết server đã commit chưa. Có nên retry vô điều kiện?

**Đáp án:** **Không.** Cần API idempotency/transaction outcome contract, có thể tra cứu trạng thái theo operation key. Timeout không chứng minh giao dịch chưa được xử lý.

### Bài 26 — Retry amplification

Ba tầng service cùng dùng tối đa 3 attempts cho mỗi request tương ứng. Trong mô hình nhân đơn giản tệ nhất, một action có thể tạo tới bao nhiêu attempts ở tầng cuối?

**Đáp án:** \(3\times3\times3=\mathbf{27}\) attempts. Cần thiết kế retry ở tầng phù hợp, budget chung và cancellation.

### Bài 27 — Đo success sau bật limiter

Trước giới hạn: **90 successful requests/s**, p95=250 ms. Sau giới hạn: **20 successful requests/s**, p95(success)=50 ms, nhiều 429. Có thể gọi là cải thiện không?

**Đáp án:** **Chưa đủ.** Latency successful requests giảm nhưng throughput hữu ích cũng giảm mạnh. Cần xem offered load, accepted fraction, 429/503, user experience, SLO và capacity.

### Bài 28 — CPU thấp nhưng 503

Service trả nhiều 503, CPU 20%, DB pool pending cao và query time thấp. Nút thắt có thể ở đâu?

**Đáp án:** **DB connection acquire wait**, connection leak/transaction giữ lâu, hoặc giới hạn concurrency trước DB. Đo active/pending/acquire duration và load trên DB, không kết luận thiếu CPU.

### Bài 29 — CDN trả 503

Browser thấy 503 nhưng application logs không có request tương ứng. Có chắc backend đã trả 503 không?

**Đáp án:** **Không.** CDN/gateway/load balancer có thể tạo 503 trước khi đến origin. Cần đối chiếu request IDs, upstream health, proxy logs và network errors.

### Bài 30 — Thiết kế hệ thống API có nhiều loại tải

Một nền tảng có:

~~~text
GET /products: nhiều requests nhỏ, cacheable
GET /reports: query DB đắt, có thể kéo dài vài giây
POST /checkout: thao tác ghi nhạy cảm
Traffic: nhiều tenants, một số có burst lớn
Architecture: CDN -> Gateway -> Spring pods -> Database
~~~

Hãy đề xuất chính sách rate, concurrency, queue, HTTP responses, client retries và metrics.

**Đáp án gợi ý:**

1. **Edge/CDN:** cache GET /products đúng cache/authorization policy; chống abuse thô. Không dùng IP làm identity per-tenant duy nhất.
2. **Gateway:** xác thực/định danh tenant, áp rate/quota phù hợp plan và burst token bucket; phát **429** và Retry-After/RateLimit fields theo contract.
3. **Spring/application:** global in-flight guard và **bulkhead cho reports**, queue bounded với max wait/deadline; quá tải trả **503**, không xếp hàng vô hạn.
4. **Database:** concurrency/query limits và đo connection acquire wait; tránh để reports chiếm hết tài nguyên checkout.
5. **Checkout:** không retry POST mù quáng; dùng idempotency/transaction outcome contract và HTTPS/TLS chuẩn.
6. **Clients:** GET có retry budget, Retry-After, backoff+jitter; tránh retry storm.
7. **Fairness:** per-tenant shares và global capacity; shared quota state nếu cần limit toàn cụm.
8. **Observability:** đo incoming/accepted/successful, 429/503 theo lý do, p95/p99 accepted và end-to-end, queue age, concurrency, DB pool, retry counts, cache HIT/MISS.
9. **Validation:** thử arrival rates theo workload thực, burst, database slowdown, pod failure, limiter store outage và recovery, trên môi trường được phép.

## 20. Tổng kết

~~~text
                     HTTP requests đến
                             |
                             v
               Identity / Route / Cost class
                             |
                  +----------+----------+
                  |                     |
              Quota/rate còn?           Không
                  |                     |
                  v                     v
                Có                     429
                  |
                  v
             Global capacity?
               /        \
             Có         Không
              |           |
              v           v
      Deadline/queue?     503
         /        \
       Hợp       Không
        |           |
        v           v
     Execute       503
        |
        v
    Dependency limit / backpressure
        |
        v
    200/201/.../4xx/5xx theo nghiệp vụ

Client nhận 429/503
        |
        v
    Có thể retry an toàn và còn deadline?
        /                         \
      Không                       Có
       |                           |
    Dừng/báo lỗi          Retry-After + backoff/jitter
                                   |
                                   v
                          Bounded next attempt
~~~

**Tám nguyên tắc cần nhớ:**

1. **Rate limit** kiểm soát lượng đến theo thời gian; **quota** kiểm soát ngân sách; **concurrency/queue limit** bảo vệ công suất xử lý trong một thời điểm.
2. **Hàng đợi không tạo thêm capacity.** Queue phải có số lượng và thời gian chờ tối đa, cùng cancellation/deadline và chính sách khi đầy.
3. **429** phù hợp khi client vượt giới hạn sử dụng; **503** phù hợp khi service tạm không phục vụ được vì overload/maintenance. Phân biệt với **408/413/502/504** và lỗi transport.
4. **Token bucket** cho burst trong capacity B và refill r; fixed/sliding windows có trade-off khác nhau. Không có một thuật toán phù hợp mọi use case.
5. **Backpressure, admission và load shedding** bảo vệ work hữu ích, còn bulkheads/circuit breakers kiểm soát sự lan truyền của lỗi giữa dependencies.
6. **Limiter phải biết identity đúng**, tránh IP/NAT/Forwarded spoofing; quota phân tán cần consistency và policy fail-open/fail-closed rõ.
7. **Client retries là một phần của overload control**: Retry-After, exponential backoff, jitter, attempts/deadline budget và idempotency phải đi cùng nhau.
8. **Đo cả offered load, accepted load, successful throughput, 429/503, queue wait và p95/p99**, rồi kiểm thử có kiểm soát trước khi tăng/giảm giới hạn.

Một hệ thống HTTP bền vững không phải hệ thống luôn nhận tất cả mọi request. Đó là hệ thống **đưa ra quyết định phục vụ có giới hạn, có công bằng, có phản hồi đúng ngữ nghĩa và có khả năng hồi phục sau burst**, để những requests được chấp nhận vẫn hoàn thành đáng tin cậy trong deadline.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 503 Service Unavailable, Retry-After, methods, statuses và headers.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): 429 Too Many Requests và các lưu ý giới hạn tốc độ.
- [RFC 9333 — RateLimit Fields for HTTP](https://www.rfc-editor.org/rfc/rfc9333): RateLimit-Limit, RateLimit-Remaining, RateLimit-Reset, RateLimit-Policy và interpretation.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): response body application/problem+json.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache keys, freshness, 304 và Cache-Control.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request/response messages, framing và connections.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): concurrent streams, flow control, SETTINGS_MAX_CONCURRENT_STREAMS.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics trên QUIC và stream behavior.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): proxy metadata và trust implications.
- [RFC 9110 — Methods and Idempotency](https://www.rfc-editor.org/rfc/rfc9110#section-9.2.2): safe/idempotent semantics của HTTP methods.
- [Spring — OncePerRequestFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/OncePerRequestFilter.html): Spring Servlet filter lifecycle.
- [Spring — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): responses, HTTP status và headers.
- [Java SE 21 — Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html): bounded concurrent entry.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): client request/response, timeout và redirect policy.
- [Java SE 21 — System.nanoTime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime()): đo elapsed time trong JVM.
- [curl manual](https://curl.se/docs/manpage.html): response_code, write-out, --retry, --retry-delay và giới hạn thời gian.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): nguyên lý load shedding và bảo vệ capacity.
- [Google SRE Book — Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/): cascading failures, backpressure, retries và recovery.
- [AWS Builders' Library — Timeouts, Retries and Backoff with Jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/): retry budgets, backoff và jitter.
