# Xử lý lỗi phụ thuộc, timeout, thử lại và khuếch đại lưu lượng

Trong **DEVOPS_ALERTING_STRATEGY**, một dịch vụ hiếm khi hoạt động độc lập. API có thể gọi database, cache, message broker, dịch vụ xác thực hoặc một API bên ngoài. Khi dependency chậm hoặc lỗi, request có thể bị treo, timeout rồi được thử lại nhiều lần. Nếu nhiều tầng cùng retry, lưu lượng tới dependency đang yếu có thể tăng mạnh và biến một sự cố cục bộ thành sự cố lan rộng.

Mục tiêu vận hành là giới hạn thời gian và số lần một request tiêu tốn tài nguyên, chỉ retry khi có cơ hội thành công, ngăn retry storm và phát hiện sớm tác động tới người dùng. Một chiến lược an toàn cần phối hợp **timeout/deadline, retry có giới hạn, backoff và jitter, idempotency, retry budget, circuit breaker, bulkhead và load shedding**. Cảnh báo cần theo dõi cả lỗi gốc lẫn dấu hiệu khuếch đại như retry rate, connection pool saturation và queue age.

## 1. Hiểu đường đi của một request qua dependency

Một request từ người dùng có thể đi qua nhiều thành phần:

```mermaid
flowchart LR
    U[Client] --> G[API Gateway]
    G --> A[Service A]
    A --> B[Service B]
    B --> D[(Database)]
    B --> C[External API]
```

Nếu Service B chậm, Service A có thể giữ connection và worker trong lúc chờ. Gateway và client cũng có thể tiếp tục chờ hoặc retry. Một dependency lỗi vì vậy không chỉ tạo lỗi ở chính nó mà còn giữ tài nguyên ở tất cả tầng gọi phía trên.

Hãy phân biệt các loại lỗi:

| Loại lỗi | Ví dụ | Cách xử lý thường phù hợp |
|---|---|---|
| Lỗi tạm thời (transient) | Kết nối reset ngắn, throttling, một node vừa failover | Có thể retry có giới hạn nếu request an toàn và còn deadline |
| Lỗi lâu dài (persistent) | Dependency mất hoàn toàn, cấu hình sai, DNS sai | Retry liên tục không giúp phục hồi; fail fast, breaker hoặc fallback |
| Lỗi do đầu vào/nghiệp vụ | Validation, quyền truy cập, tài nguyên không tồn tại | Thường không retry tự động |
| Lỗi quá tải | HTTP 429, queue đầy, connection pool cạn | Giảm tải, tuân thủ `Retry-After` nếu có, giới hạn concurrency |
| Lỗi không rõ kết quả | Client timeout sau khi server có thể đã commit giao dịch | Không retry mù; cần idempotency hoặc kiểm tra trạng thái trước |

Một HTTP 5xx không tự động có nghĩa request có thể retry an toàn. Cần xét loại thao tác, hợp đồng API, mã lỗi cụ thể và việc server có thể đã thực hiện side effect hay chưa.

## 2. Timeout và deadline bảo vệ tài nguyên

Timeout giới hạn thời gian chờ cho một thao tác. Deadline là thời điểm cuối cùng mà toàn bộ request còn được phép hoàn tất. Khi deadline hết, các tầng phía dưới cần hủy công việc còn có thể hủy và trả kết quả phù hợp thay vì tiếp tục tiêu tốn tài nguyên.

### Chọn timeout theo ngân sách request

Giả sử API có mục tiêu phản hồi trong 800 ms. Ngân sách đó cần được chia cho xử lý nội bộ và các dependency. Ví dụ:

| Thành phần | Ngân sách tham khảo |
|---|---:|
| Gateway và xử lý đầu vào | 80 ms |
| Service A | 120 ms |
| Dependency B | 250 ms |
| Database | 200 ms |
| Tổng dự phòng và serialize response | 150 ms |
| **Tổng** | **800 ms** |

Đây chỉ là ví dụ phân bổ. Hãy dựa trên latency thực tế, percentile cao, mức độ quan trọng của từng dependency và SLO của API. Không đặt timeout bằng đúng SLO cho từng dependency; nếu mỗi tầng đều dùng hết ngân sách, tổng request sẽ vượt deadline.

### Các loại timeout cần phân biệt

- **Connect timeout:** giới hạn thời gian thiết lập kết nối TCP/TLS hoặc kết nối tới pool.
- **Request/response timeout:** giới hạn thời gian chờ toàn bộ phản hồi của một lần gọi.
- **Read/write timeout:** giới hạn thời gian đọc hoặc ghi dữ liệu; với stream dài cần chính sách riêng.
- **Pool acquisition timeout:** giới hạn thời gian chờ lấy connection từ pool.
- **Overall deadline:** giới hạn thời gian từ đầu tới cuối request, xuyên qua các service.

Timeout phải đủ ngắn để giải phóng tài nguyên khi dependency không đáp ứng, nhưng không quá ngắn tới mức biến các request hợp lệ ở percentile cao thành lỗi giả. Theo dõi timeout theo dependency và operation để phát hiện cấu hình không phù hợp.

### Truyền deadline qua các tầng

Khi Service A gọi Service B, hãy truyền deadline hoặc thời gian còn lại thay vì cấp cho B một timeout mới không liên quan. Nếu request còn 180 ms, B không nên tiếp tục làm việc trong 500 ms.

Một quy tắc đơn giản:

```text
remaining_budget = request_deadline - current_time
dependency_timeout = min(configured_dependency_timeout, remaining_budget)

if remaining_budget <= 0:
    fail_fast_or_cancel()
else:
    call_dependency(timeout=dependency_timeout)
```

Thời gian truyền qua mạng có thể làm deadline bị lệch; dùng cơ chế deadline/cancellation được framework hỗ trợ và không dựa vào đồng hồ wall-clock chưa đồng bộ giữa các máy. Khi request bị hủy, cần kiểm tra thư viện client và server có thực sự dừng công việc hay chỉ ngừng chờ kết quả.

## 3. Chỉ retry lỗi tạm thời và thao tác an toàn

Retry tạo thêm một lần thực hiện request. Chỉ bật khi xác định được điều kiện retry và giới hạn số lần thử.

Có thể cân nhắc retry khi:

- Kết nối bị reset trước khi request được gửi hoặc trước khi server xử lý.
- Dependency trả về lỗi tạm thời có hợp đồng cho phép retry.
- API trả HTTP 429 hoặc 503 kèm hướng dẫn thử lại và request còn đủ deadline.
- Một lỗi transient đã biết có khả năng tự hết trong thời gian ngắn.

Không nên retry tự động trong các trường hợp:

- Validation hoặc lỗi nghiệp vụ không thể thành công nếu không đổi dữ liệu đầu vào.
- 401/403 do thiếu quyền hoặc credential sai.
- 404 khi tài nguyên không tồn tại theo hợp đồng API.
- Request đã hết deadline hoặc caller đã hủy.
- Kết quả lần trước không rõ và thao tác có side effect nhưng không có idempotency.
- Dependency đang quá tải kéo dài và retry sẽ tăng thêm tải.

Danh sách mã HTTP chỉ là gợi ý; ứng dụng phải dựa vào hợp đồng của API. Một số API có thể dùng mã khác nhau cho lỗi transient, hoặc trả 500 dù thao tác đã được commit.

### Idempotency trước khi retry thao tác ghi

Một thao tác idempotent có thể được thực hiện nhiều lần mà kết quả nghiệp vụ cuối cùng tương đương một lần. GET thường được thiết kế không có side effect; POST tạo thanh toán hoặc tạo đơn hàng thường không tự động idempotent.

Với thao tác ghi, dùng idempotency key hoặc request ID duy nhất do caller tạo:

1. Caller gửi request cùng idempotency key trong mọi lần thử lại.
2. Server lưu key, trạng thái xử lý và kết quả gắn với thao tác.
3. Nếu nhận lại cùng key, server trả kết quả đã lưu hoặc trạng thái đang xử lý thay vì tạo giao dịch mới.
4. Key cần có phạm vi, thời gian lưu và quy tắc xử lý khi payload khác nhau.

Không tạo key mới cho mỗi retry; làm vậy sẽ biến một thao tác logic thành nhiều thao tác riêng. Với timeout sau khi server có thể đã commit, hãy truy vấn trạng thái theo key trước khi quyết định gửi lại.

## 4. Dùng exponential backoff và jitter

Retry ngay lập tức có thể khiến nhiều client đồng loạt gọi lại dependency đúng lúc nó đang quá tải. Exponential backoff tăng dần khoảng chờ giữa các lần thử; jitter thêm độ ngẫu nhiên để các client không đồng bộ retry cùng thời điểm.

Một dạng full jitter phổ biến:

\[
delay_n = random(0, \min(cap, base \times 2^n))
\]

Trong đó:

- `base` là thời gian chờ ban đầu.
- `n` là số lần retry đã thực hiện, bắt đầu từ 0.
- `cap` là giới hạn tối đa của thời gian chờ.
- `random(0, x)` chọn thời gian ngẫu nhiên trong khoảng từ 0 tới x.

Ví dụ với `base=100 ms`, `cap=2 s`, các khoảng tối đa tăng lần lượt là 100 ms, 200 ms, 400 ms, 800 ms và 1.600 ms. Jitter khiến các client phân tán thời điểm gọi lại thay vì cùng retry ở các mốc cố định.

Nếu server trả `Retry-After`, client nên tuân thủ theo hợp đồng và vẫn áp dụng giới hạn deadline/retry budget. Không retry sớm hơn thời gian server yêu cầu. Cần xử lý cả dạng số giây và HTTP date nếu API hỗ trợ.

## 5. Giới hạn số lần retry và retry budget

Giới hạn số lần thử cho mỗi request là lớp bảo vệ đầu tiên. Tuy nhiên, khi traffic tăng rất lớn, ngay cả một retry cho mỗi request cũng có thể làm tăng tải đáng kể. Retry budget giới hạn tổng lượng retry được phép trong một khoảng thời gian hoặc theo tỷ lệ so với request gốc.

Ví dụ chính sách:

- Tối đa 2 lần retry sau lần gọi ban đầu cho một request.
- Tổng retry của một service không vượt 5% số request gốc trong cửa sổ 1 phút.
- Khi retry budget cạn, trả lỗi có kiểm soát hoặc dùng fallback thay vì tiếp tục thử.
- Có giới hạn concurrency riêng cho retry để chúng không chiếm hết worker/connection.

Các con số chỉ là ví dụ. Chọn theo capacity dependency, SLO, tỷ lệ transient error và khả năng phục hồi. Đếm retry riêng với request gốc để nhìn thấy phần lưu lượng phát sinh thêm.

Retry chỉ nên được đặt ở một tầng có đủ ngữ cảnh về deadline và idempotency. Nếu client, gateway, service A và service B đều retry độc lập, số lần gọi cuối cùng có thể tăng theo cấp số nhân.

## 6. Hiểu khuếch đại lưu lượng do retry

Giả sử một request đi qua ba tầng: API Gateway, Service A và Service B. Mỗi tầng cho phép tối đa 3 attempts (gồm lần đầu và hai lần retry). Trong trường hợp xấu, số lần gọi ở tầng dưới có thể tăng theo tích số:

\[
3 \times 3 \times 3 = 27\text{ attempts}
\]

Một request ban đầu có thể tạo ra tới 27 lần gọi ở dependency sâu nhất nếu mọi tầng cùng retry và mỗi attempt đều kích hoạt tầng tiếp theo. Nếu mỗi tầng cho phép 4 attempts, số lần có thể lên tới (4^3=64). Con số thực tế phụ thuộc vị trí lỗi và logic retry, nhưng ví dụ cho thấy retry lồng nhau có thể làm tải tăng rất nhanh.

Các dấu hiệu khuếch đại:

- Request rate tới dependency tăng dù traffic người dùng không tăng tương ứng.
- Retry count hoặc retry ratio tăng nhanh.
- Connection pool, worker thread hoặc queue bị chiếm bởi request đang chờ.
- Latency tăng, timeout nhiều hơn, dẫn tới nhiều retry hơn.
- Dependency càng chậm thì caller càng giữ tài nguyên lâu, khiến hệ thống phía trên cũng quá tải.

Đây là vòng phản hồi dương: lỗi làm request chậm; request chậm làm timeout; timeout kích hoạt retry; retry tăng tải; tải tăng khiến dependency chậm hơn nữa.

```mermaid
flowchart TD
    A[Dependency chậm hoặc lỗi] --> B[Request chờ lâu và timeout]
    B --> C[Client retry]
    C --> D[Lưu lượng tới dependency tăng]
    D --> E[Capacity và connection pool cạn]
    E --> A
```

Để phá vòng lặp, cần giảm retry, giới hạn concurrency, fail fast, dùng circuit breaker và bảo vệ tài nguyên của caller.

## 7. Circuit breaker ngăn gọi dependency đang lỗi

Circuit breaker theo dõi kết quả gọi dependency và tạm ngừng gửi request khi lỗi vượt ngưỡng. Mục tiêu là tránh tiếp tục làm quá tải dependency và giải phóng tài nguyên của caller.

Ba trạng thái phổ biến:

| Trạng thái | Hành vi |
|---|---|
| Closed | Request được gửi bình thường; breaker ghi nhận lỗi và thành công |
| Open | Request bị chặn nhanh hoặc chuyển sang fallback; không gọi dependency trong thời gian mở |
| Half-open | Cho phép một số probe giới hạn để kiểm tra dependency đã phục hồi chưa; thành công đủ điều kiện thì đóng lại, lỗi thì mở lại |

Ngưỡng mở breaker cần dựa trên tỷ lệ lỗi, số mẫu tối thiểu và cửa sổ thời gian. Không mở chỉ vì một lỗi đơn lẻ ở traffic rất thấp. Cũng không đặt thời gian open quá dài nếu dependency có thể phục hồi nhanh và probe an toàn.

Khi breaker open, API phải có hành vi rõ ràng: trả lỗi nhanh với mã phù hợp, dùng cache/fallback nếu dữ liệu đủ an toàn, hoặc đưa công việc vào queue có giới hạn. Không giả lập thành công nếu nghiệp vụ chưa hoàn tất.

Circuit breaker không thay thế timeout. Một request có thể vẫn bị treo trước khi breaker có đủ mẫu để mở; timeout bảo vệ từng call, breaker bảo vệ hệ thống khỏi tiếp tục gọi dependency đã suy giảm.

## 8. Bulkhead, concurrency limit và load shedding

Bulkhead cô lập tài nguyên giữa các dependency hoặc loại công việc. Nếu một dependency chậm, nó không được phép chiếm toàn bộ worker, connection hoặc queue của service.

Các biện pháp thường dùng:

- Connection pool riêng hoặc giới hạn connection theo dependency.
- Semaphore/concurrency limit cho số request đồng thời tới một dependency.
- Worker pool riêng cho tác vụ nền và request tương tác.
- Queue có giới hạn độ dài và tuổi message; từ chối hoặc drop theo chính sách khi quá ngưỡng.
- Rate limit theo client/tenant để một nguồn không chiếm toàn bộ capacity.
- Load shedding: từ chối sớm request ít ưu tiên khi hệ thống gần cạn tài nguyên.

Load shedding cần có chính sách minh bạch: mã lỗi phù hợp, retry guidance nếu an toàn, và không làm rơi âm thầm các giao dịch quan trọng. Với queue, phải phân biệt reject trước khi nhận message với đã nhận nhưng xử lý thất bại; cơ chế ack/redelivery có thể tạo retry ở tầng broker.

## 9. Kết hợp timeout, retry và deadline trong một chính sách

Ví dụ chính sách cho API gọi một dependency:

```yaml
dependency_call:
  name: payment-gateway
  overall_request_deadline: 800ms
  connect_timeout: 100ms
  per_attempt_timeout: 250ms
  max_attempts: 2
  retryable_conditions:
    - connection_reset_before_processing
    - http_503
    - http_429_with_retry_after
  backoff:
    strategy: exponential_full_jitter
    base: 100ms
    cap: 300ms
  retry_budget_percent: 5
  concurrency_limit: 40
  circuit_breaker:
    minimum_samples: 20
    failure_ratio: 0.5
    open_duration: 10s
```

Đây là cấu hình minh họa, không phải giá trị dùng chung. Cần bảo đảm tổng thời gian của các attempts, backoff và xử lý nội bộ không vượt overall deadline. Ví dụ hai attempts mỗi lần tối đa 250 ms cộng backoff 100 ms có thể dùng tới 600 ms, chưa tính thời gian gateway, xử lý và các dependency khác; phải kiểm tra ngân sách end-to-end.

Một quy trình thực hiện:

1. Kiểm tra caller còn deadline hay không.
2. Kiểm tra circuit breaker và concurrency limit.
3. Gọi dependency với timeout không vượt thời gian còn lại.
4. Nếu thành công, trả kết quả.
5. Nếu lỗi, xác định lỗi có retryable và thao tác có idempotent không.
6. Kiểm tra max attempts và retry budget.
7. Chờ backoff/jitter nhưng không vượt deadline; tuân thủ `Retry-After` nếu có.
8. Retry hoặc trả lỗi/fallback có kiểm soát.
9. Ghi metric và trace cho attempt, retry reason, breaker state và thời gian chờ.

Không retry một request nếu thời gian còn lại không đủ cho một attempt có ý nghĩa. Không để retry giữ worker trong lúc chờ backoff nếu có thể lên lịch lại bằng cơ chế không chặn.

## 10. Xử lý retry trong hệ thống message và job nền

Với queue hoặc job worker, retry có thể đến từ application, broker redelivery hoặc visibility timeout. Nếu cả ba lớp cùng thử lại, một message có thể được xử lý nhiều lần.

Thiết kế an toàn cần:

- Consumer idempotent hoặc dùng deduplication key.
- Retry policy có giới hạn và backoff; không requeue ngay lập tức trong vòng lặp nóng.
- Phân biệt lỗi transient với lỗi dữ liệu/validation không thể tự phục hồi.
- Dead-letter queue cho message vượt số lần thử, kèm quy trình điều tra và replay có kiểm soát.
- Visibility/ack timeout phù hợp với thời gian xử lý; không để broker redeliver khi consumer vẫn đang xử lý hợp lệ.
- Giới hạn tốc độ replay để không làm quá tải dependency sau khi phục hồi.

Dead-letter queue không phải thùng chứa để bỏ quên lỗi. Cần metric về số message, tuổi message lâu nhất, lý do thất bại và owner chịu trách nhiệm xử lý.

## 11. Quan sát và cảnh báo lỗi dependency

Để phát hiện dependency failure và retry amplification, theo dõi cả chất lượng request và mức tiêu thụ tài nguyên:

| Tín hiệu | Metric gợi ý | Câu hỏi vận hành |
|---|---|---|
| Tỷ lệ lỗi dependency | `dependency_requests_total{outcome}` | Dependency nào đang lỗi và lỗi thuộc loại nào? |
| Timeout | `dependency_request_timeouts_total` | Có bao nhiêu request hết thời gian chờ? |
| Retry | `dependency_retry_attempts_total{reason}` | Retry tăng vì lỗi nào? |
| Retry ratio | retries / original requests | Lưu lượng phát sinh thêm đang chiếm bao nhiêu phần trăm? |
| Latency | histogram theo dependency/operation | p95/p99 có vượt timeout budget không? |
| Circuit breaker | state, open count, rejected calls | Breaker có mở liên tục hoặc không hồi phục không? |
| Pool/concurrency | active connections, pending acquisitions, in-flight calls | Caller có cạn tài nguyên không? |
| Queue | depth, oldest message age, redelivery, DLQ | Công việc có bị dồn hoặc xử lý lặp không? |
| User impact | SLI success rate, latency, burn rate | Người dùng có thực sự bị ảnh hưởng không? |

Nên gắn nhãn theo `service`, `dependency`, `operation`, `environment` và `region`. Tránh gắn request ID hoặc user ID vào metric labels vì cardinality tăng rất nhanh; dùng trace/log có kiểm soát để điều tra từng request.

### Cảnh báo nên tập trung vào tác động và xu hướng

Ví dụ các điều kiện cảnh báo:

- SLI API vi phạm ngưỡng hoặc burn rate SLO cao trong các cửa sổ ngắn/dài.
- Tỷ lệ timeout dependency tăng đồng thời với latency người dùng.
- Retry ratio vượt baseline hoặc retry budget bị cạn.
- Circuit breaker mở kéo dài hoặc số request bị từ chối tăng.
- Connection pool pending acquisition tăng và worker saturation.
- Queue oldest-message age vượt SLA hoặc DLQ tăng nhanh.
- Dependency không có telemetry hoặc scrape failure khiến không thể đánh giá sức khỏe.

Không page chỉ vì retry counter tăng nếu người dùng vẫn được phục vụ tốt và mức retry nằm trong budget. Ngược lại, nếu retry đang che một dependency lỗi nhưng latency và SLO của người dùng xấu đi, cần page đội sở hữu dịch vụ/dependency theo routing đã định nghĩa.

## 12. Ví dụ: retry storm làm checkout suy giảm

Giả sử Checkout gọi Payment Gateway. Gateway bắt đầu trả 503 và latency tăng:

| Thời điểm | Diễn biến | Phản ứng mong muốn |
|---|---|---|
| 10:00 | Gateway p99 tăng từ 120 ms lên 900 ms | Timeout và dependency latency alert bắt đầu cảnh báo |
| 10:02 | Client retry ngay, retry ratio tăng lên 35% | Giới hạn retry, áp dụng backoff/jitter và retry budget |
| 10:04 | Connection pool Checkout gần cạn, API latency vượt SLO | Bulkhead/load shedding; page đội Checkout và Payments |
| 10:05 | Circuit breaker mở khi failure ratio vượt ngưỡng | Fail fast hoặc fallback an toàn; giảm request tới Gateway |
| 10:08 | Gateway phục hồi, breaker chuyển half-open | Cho phép probe giới hạn và theo dõi kết quả |
| 10:10 | Probe thành công ổn định, breaker đóng | Tăng traffic dần, không replay toàn bộ backlog cùng lúc |
| 10:15 | SLI và retry ratio trở về bình thường | Xác minh phục hồi và theo dõi thêm trước khi resolve incident |

Trong sự cố này, chỉ tăng timeout sẽ làm request giữ worker lâu hơn. Chỉ tăng retry sẽ làm Gateway quá tải thêm. Cần đồng thời giới hạn thời gian, số lần thử và concurrency, đồng thời bảo vệ luồng người dùng bằng hành vi fail-fast/fallback phù hợp.

## 13. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Timeout quá dài hoặc không có timeout | Worker/connection bị giữ, request dồn lại | Đặt connect, pool và request timeout theo deadline |
| Mỗi tầng tự retry nhiều lần | Khuếch đại số request theo cấp số nhân | Chọn một tầng retry chính, giới hạn attempts và budget |
| Retry không có backoff/jitter | Client đồng loạt gọi lại, tạo retry storm | Exponential backoff với jitter và cap |
| Retry thao tác ghi không idempotent | Tạo giao dịch hoặc side effect trùng | Idempotency key và kiểm tra trạng thái trước retry |
| Retry lỗi validation/auth | Tăng tải nhưng không thể thành công | Phân loại retryable error theo hợp đồng |
| Retry sau khi deadline hết | Tốn tài nguyên cho kết quả không còn giá trị | Propagate deadline và fail fast |
| Không có concurrency limit | Retry chiếm hết connection/worker | Bulkhead, semaphore và load shedding |
| Breaker không có half-open/probe giới hạn | Dependency có thể bị dồn tải khi vừa phục hồi | Probe nhỏ, tăng tải dần và quan sát |
| Replay DLQ quá nhanh | Dependency vừa phục hồi lại bị quá tải | Rate limit replay và theo dõi backlog |
| Chỉ theo dõi dependency error, không theo dõi user SLI | Không biết lỗi có ảnh hưởng người dùng hay không | Liên kết dependency telemetry với SLO và business signal |

## 14. Checklist triển khai và vận hành

Trước khi bật retry cho một dependency, xác nhận:

- [ ] Có timeout cho connect, pool acquisition và request/response.
- [ ] Có overall deadline và deadline được truyền qua các tầng.
- [ ] Đã xác định lỗi nào được retry theo hợp đồng dependency.
- [ ] Thao tác ghi có idempotency key hoặc cơ chế chống side effect trùng.
- [ ] Có max attempts, exponential backoff, jitter và cap.
- [ ] Có retry budget và concurrency limit.
- [ ] Không có nhiều tầng retry lồng nhau ngoài chủ đích.
- [ ] Có circuit breaker, bulkhead hoặc load shedding phù hợp với mức quan trọng.
- [ ] Queue có giới hạn, dead-letter handling và replay rate control nếu áp dụng.
- [ ] Có metric cho timeout, retry reason, retry ratio, breaker, pool, queue và user SLI.
- [ ] Có alert cho tác động người dùng và retry amplification, không chỉ metric hạ tầng.
- [ ] Runbook nêu rõ cách giảm retry, mở/kiểm tra breaker, chuyển traffic và khôi phục dần.
- [ ] Đã kiểm thử dependency chậm, lỗi 429/503, connection reset, kết quả ghi không rõ và phục hồi sau breaker open.

## 15. Diễn tập failure mode

Thử nghiệm trong môi trường an toàn hoặc theo quy trình chaos engineering được phê duyệt:

1. Tăng latency dependency để xác nhận timeout và deadline hoạt động.
2. Trả 503/429 có kiểm soát để xác minh retry policy, `Retry-After` và backoff.
3. Ngắt kết nối sau khi server có thể đã commit để kiểm tra idempotency.
4. Tăng traffic và lỗi đồng thời để kiểm tra retry budget, concurrency limit và bulkhead.
5. Làm breaker mở, sau đó phục hồi dependency để kiểm tra half-open và probe.
6. Tạo backlog rồi phục hồi để xác minh replay không gây spike lưu lượng.
7. Kiểm tra alert route tới đúng service owner, kèm runbook và số liệu về user impact.

Đặt tiêu chí dừng thử nghiệm, giới hạn phạm vi và người giám sát. Không thử gây quá tải dependency production ngoài kế hoạch được phê duyệt.

Một chiến lược timeout và retry tốt không cố làm cho mọi request thành công bằng mọi giá. Nó bảo vệ deadline của người dùng, giới hạn tải phát sinh và giữ cho các tầng còn lại có đủ tài nguyên để phục vụ. Khi đo được dependency error, timeout, retry ratio, breaker state và SLO cùng nhau, đội trực có thể phân biệt lỗi phụ thuộc ban đầu với sự cố khuếch đại do chính cơ chế phục hồi tạo ra.
