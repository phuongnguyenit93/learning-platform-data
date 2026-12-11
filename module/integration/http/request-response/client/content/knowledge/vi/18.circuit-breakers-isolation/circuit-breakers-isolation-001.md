# Circuit breaker và các trạng thái closed, open, half-open

## 1. Vấn đề cần giải quyết: lỗi từ một dịch vụ lan rộng

Ứng dụng Đặt hàng gọi HTTP tới Inventory API để kiểm tra tồn kho, tới Pricing API để lấy giá và tới Shipping API để ước tính vận chuyển. Một buổi cao điểm, Inventory bắt đầu trả `503 Service Unavailable`, đôi khi chờ hết read timeout. Nếu mỗi request của Order API tiếp tục gọi Inventory, điều gì có thể xảy ra?

- Thread hoặc reactive subscription dành nhiều thời gian chờ một dependency đang gặp sự cố.
- Connection pool và hàng đợi pending tăng, làm chậm cả những request không liên quan.
- Cơ chế retry ở application, API gateway hoặc service mesh làm tải tới Inventory tăng thêm.
- Timeout dồn dập trở thành lỗi hàng loạt của Order API — **cascading failure**.
- Khi Inventory hồi phục, một “cơn bão” request mới có thể khiến nó lại quá tải.

**Circuit breaker** (bộ ngắt mạch) là cơ chế cho phép những cuộc gọi bình thường đi qua, đo tỷ lệ thất bại hoặc chậm theo chính sách và **tạm từ chối những lời gọi mới** khi dependency có dấu hiệu không khỏe. Sau một khoảng chờ, nó cho phép một số cuộc gọi **thăm dò có kiểm soát** để đánh giá khả năng phục hồi.

Bài học thuộc chương **Ngắt mạch và cô lập** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**. Mục tiêu module là thiết kế HTTP client tin cậy cho tích hợp dịch vụ — từ URI, header, phương thức, response và xác thực đến timeout, retry, connection management, quan sát và kiểm thử mạng bất thường với JDK HttpClient, Spring RestClient/WebClient.

Sau bài học, bạn có thể:

1. Giải thích trạng thái **`CLOSED`, `OPEN` và `HALF_OPEN`** bằng những sự kiện cụ thể, không chỉ nhớ tên.
2. Phân biệt **circuit breaker** với timeout, retry, bulkhead, rate limiter và fallback.
3. Cấu hình **Resilience4j CircuitBreaker** theo sliding window, minimum calls, failure/slow-call rate và phép thử HALF_OPEN.
4. Gắn breaker quanh một lời gọi HTTP đồng bộ hoặc một reactive publisher đúng phạm vi.
5. Phân loại lỗi `404`, `429`, `503`, timeout và lỗi network để không mở breaker vì kết quả nghiệp vụ hợp lệ.
6. Xây fallback an toàn, tránh **thành công giả** khi đọc dữ liệu quan trọng hoặc ghi giao dịch.
7. Kiểm thử chuyển trạng thái và chứng minh **OPEN không gửi request mới tới backend**.

> **Phạm vi phiên bản:** Ví dụ dùng Java 17+, Resilience4j 2.x (API Java thông dụng) và Spring Framework 6.x/Spring Boot 3.x khi nói tới integration. Cấu hình annotation/starter, cách đặt metric, exception handling và thứ tự ghép các resilience decorators phụ thuộc dependency thực tế; luôn kiểm tra phiên bản đang khóa của dự án trước khi triển khai. Ví dụ URL `example.com` chỉ minh họa, không phải dịch vụ thật.

## 2. Ba trạng thái: tên dễ nhớ nhưng nghĩa thường bị hiểu sai

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Đủ mẫu và tỷ lệ lỗi/chậm đạt ngưỡng
    OPEN --> HALF_OPEN: Hết khoảng chờ, được phép thăm dò
    HALF_OPEN --> CLOSED: Các phép thử đáp ứng policy
    HALF_OPEN --> OPEN: Các phép thử vẫn lỗi/chậm quá ngưỡng
```

| Trạng thái | Breaker có cho phép gọi upstream? | Nó đang quan sát điều gì? | Người dùng có thể thấy gì? |
| --- | --- | --- | --- |
| **CLOSED** | Có, nếu không bị cơ chế khác từ chối | Kết quả và thời gian của những call được cho qua | Dữ liệu thật hoặc lỗi HTTP/transport |
| **OPEN** | Thông thường **không** với call mới | Chủ yếu thời gian chờ trước khi có thể thử phục hồi | Lỗi bị từ chối nhanh hoặc fallback có chủ đích |
| **HALF_OPEN** | Chỉ **một số phép thử được phép** | Các call probe có thành công, thất bại hoặc chậm không | Một số caller nhận dữ liệu thật, số khác có thể bị từ chối |

**CLOSED không đồng nghĩa dependency chắc chắn khỏe.** Nó chỉ nói rằng policy chưa quyết định mở circuit. **OPEN không đồng nghĩa mọi request đang chạy đã bị hủy.** Nó chủ yếu chặn call mới. **HALF_OPEN không đồng nghĩa hệ thống đã phục hồi.** Đó là giai đoạn lấy mẫu để quyết định có đóng lại hay mở tiếp.

### 2.1. Circuit breaker bao quanh một cuộc gọi

```mermaid
flowchart TD
    A["Caller / OrderService"] --> B["Circuit breaker"]
    B --> C{"State có cho phép?"}
    C -->|CLOSED| D["Thực thi HTTP call"]
    C -->|HALF_OPEN còn probe slot| D
    C -->|OPEN hoặc hết probe slot| E["CallNotPermitted / từ chối"]
    D --> F{"Outcome theo policy"}
    F -->|Success / ignored / failure| G["Cập nhật thống kê, có thể đổi state"]
    E --> H["Fallback hoặc lỗi nghiệp vụ"]
    G --> I["Trả dữ liệu / truyền exception"]
```

Breaker là một **lớp bảo vệ quanh operation**, không phải HTTP request factory. Nó không tự phân giải DNS, mở TCP socket, đàm phán TLS hay parse JSON. Những việc đó vẫn nằm ở HTTP client và transport.

## 3. CLOSED: trạng thái cho phép nhưng không bỏ qua lỗi

Khi circuit **CLOSED**, lời gọi được phép đi qua breaker. Sau khi call kết thúc, breaker ghi nhận kết quả theo cấu hình, chẳng hạn:

- **Success:** operation thành công theo policy ghi nhận.
- **Failure:** exception được cấu hình tính là lỗi.
- **Ignored:** một exception không nên góp vào thống kê sức khỏe dependency.
- **Slow call:** thời lượng vượt `slowCallDurationThreshold`; có thể được tính vào tỷ lệ chậm kể cả call cuối cùng thành công.

Breaker thường dùng **sliding window** để không phải giữ toàn bộ lịch sử vô hạn. Khi tỷ lệ lỗi hoặc slow-call đủ cao **và số mẫu đã đạt mức tối thiểu**, breaker chuyển sang `OPEN`.

**Ví dụ:** với `minimumNumberOfCalls = 5` và `failureRateThreshold = 50%`, sau năm call được tính:

| Call | Kết quả | Số failure trên tổng số được ghi nhận |
| --- | --- | --- |
| 1 | Thành công | 0/1 |
| 2 | HTTP 503 được phân loại failure | 1/2 |
| 3 | Thành công | 1/3 |
| 4 | HTTP 503 được phân loại failure | 2/4 |
| 5 | Timeout được phân loại failure | 3/5 = 60% |

Nếu chưa đạt năm call, breaker **không đánh giá ngưỡng failure rate theo cấu hình minh họa**. Ở call thứ năm, tỷ lệ failure 60% đạt/vượt ngưỡng 50%, circuit có thể chuyển **OPEN**. Những call tới tiếp theo bị từ chối cho tới khi đến giai đoạn thăm dò hoặc có can thiệp điều hành.

### 3.1. Có phải exception nào cũng là failure?

Không. `404 Not Found` của một SKU không tồn tại có thể là kết quả nghiệp vụ bình thường. `400 Bad Request` có thể phản ánh client gửi sai dữ liệu. `401/403` có thể báo vấn đề credential hoặc quyền. Một chính sách đếm **mọi exception** thành failure sẽ mở breaker vì caller bị lỗi, dù upstream vẫn hoạt động.

Cách phân loại outcome cần dựa trên **HTTP contract, nguồn phát sinh lỗi và quy tắc ứng dụng**, không chỉ số status hoặc tên exception.

## 4. OPEN: fail fast, giảm tải nhưng không tự sửa sự cố

Khi breaker **OPEN**, những cuộc gọi mới thông thường bị chặn **trước khi thực thi HTTP request**. Với Resilience4j, trường hợp này thường xuất hiện dưới dạng `CallNotPermittedException`, có thể được wrapper/integration chuyển tiếp hoặc bọc lại.

Ví dụ:

```text
Order API
   |
   |  inventoryBreaker = OPEN
   v
CircuitBreaker.executeSupplier(...)
   |
   +--> CallNotPermittedException
   |
   +--> KHÔNG gửi GET /v1/stocks/SKU-42 mới
   |
   +--> Application xử lý Unavailable hoặc fallback an toàn
```

**Lợi ích:** giảm việc giữ thread trong I/O, giảm yêu cầu vào upstream lỗi và giúp dependency có cơ hội hồi phục. **Giới hạn:**

- Những call đã được cho qua trước khi OPEN có thể vẫn đang chạy.
- OPEN không tự giải phóng response body hoặc connection leak đã có.
- OPEN không tự giảm CPU/hàng đợi do một fallback quá chậm.
- OPEN không tự áp timeout cho call probe sau này.
- OPEN không bảo đảm gateway hoặc client khác ngừng gọi cùng upstream.

**Breaker được mở không có nghĩa tất cả HTTP attempts trong hệ thống bằng 0.** Các instance ứng dụng khác có state riêng, health checks, calls đang chạy và sidecar/service mesh vẫn có thể tạo request. Khi kiểm thử cần đếm request đúng ở **client/operation đang được bảo vệ**.

### 4.1. OPEN có phải luôn trả thành công từ cache?

Không. Một application có thể:

1. Trả **Unavailable** có cấu trúc và yêu cầu thử lại sau.
2. Dùng **cache còn hợp lệ** cho thông tin hiển thị không quan trọng, với dấu `stale/degraded`.
3. Ẩn phần gợi ý sản phẩm và tiếp tục chức năng chính.
4. **Fail closed** với thanh toán, ghi reservation, quyền truy cập và dữ liệu không được phép cũ.

Không được tự trả `available=0` chỉ vì không kiểm tra được Inventory; **không biết** tồn kho khác với **đã xác minh hết hàng**.

## 5. HALF_OPEN: thăm dò chứ không xả toàn bộ traffic

Sau khi thời gian chờ mở circuit (`waitDurationInOpenState`) đủ điều kiện, breaker có thể chuyển `HALF_OPEN`. Ở đó, chỉ một số call **probe** được cho phép đi qua.

Giả sử cấu hình:

```text
permittedNumberOfCallsInHalfOpenState = 3
failureRateThreshold = 50%
slowCallRateThreshold = 50%
```

Nếu ba probe hoàn tất với 0 failure và 0 slow call, policy thường có thể đóng breaker. Nếu hai trong ba probe thất bại, tỷ lệ 66,7% vượt ngưỡng 50%, circuit mở lại. **Một probe thành công đơn lẻ chưa đủ chứng minh hồi phục** khi policy đợi đủ số phép thử.

```mermaid
sequenceDiagram
    participant A as Caller A
    participant B as Breaker HALF_OPEN
    participant U as Upstream
    participant C as Caller tiếp theo
    A->>B: Call probe 1
    B->>U: Gửi HTTP
    U-->>B: 200 OK
    C->>B: Request khi không còn probe slot
    B-->>C: Từ chối nhanh
    Note over B: Đủ probe hoàn tất và đánh giá rate
    B->>B: CLOSED nếu phục hồi, OPEN nếu tiếp tục lỗi
```

Với cấu hình Resilience4j thông dụng, việc chuyển từ OPEN sang HALF_OPEN sau thời gian chờ có thể là **lazy**: chuyển khi call tiếp theo tới. Có tùy chọn tự động chuyển trạng thái dựa trên lịch nếu được bật; không mặc định “hết 10 giây là một HTTP probe được gửi tự động”.

### 5.1. Probe chưa hoàn tất thì sao?

Nếu một probe không kết thúc vì **I/O treo**, breaker có thể còn chờ kết quả để đánh giá trạng thái theo policy. Do đó mỗi probe vẫn cần **timeout thực**, deadline tổng và giải phóng tài nguyên. Đừng tăng số probe rồi bỏ connect/read timeout.

Nếu có exception được cấu hình `ignored`, số call được thống kê để quyết định state có thể khác số request thật. Khi test, cần xác nhận đúng semantics của ignored exception trong phiên bản Resilience4j đang dùng.

## 6. Sliding window: đếm theo số call hay thời gian?

Resilience4j CircuitBreaker thường hỗ trợ:

| Sliding window | Cách nghĩ | Phù hợp khi | Cảnh giác |
| --- | --- | --- | --- |
| **COUNT_BASED** | Giữ thống kê của N call gần nhất | Tần suất tương đối ổn định, muốn mẫu theo call | Khi traffic rất thưa, N call có thể trải dài lâu |
| **TIME_BASED** | Tổng hợp call trong N giây gần nhất | Muốn phản ánh sự cố theo thời gian gần đây | Traffic rất thưa có thể không đủ `minimumNumberOfCalls` |

Ví dụ **COUNT_BASED 20** không phải là “chờ 20 request trước khi từng exception được đếm”; nó là **cửa sổ thống kê tối đa 20 call gần nhất**, với mức tối thiểu tùy `minimumNumberOfCalls`. Khi đủ mẫu và điều kiện ngưỡng thỏa, breaker có thể mở **trước khi cửa sổ đầy 20**.

### 6.1. Số mẫu tối thiểu quan trọng hơn nhiều người nghĩ

Nếu chỉ hai request xuất hiện trong một phút và một request lỗi, tỷ lệ lỗi quan sát là 50%, nhưng cỡ mẫu quá nhỏ có thể khiến breaker đổi trạng thái thất thường. `minimumNumberOfCalls` ngăn việc tính threshold trên ít mẫu hơn số đã quy định.

Ngược lại, đặt minimum quá cao trên một endpoint chỉ có vài cuộc gọi mỗi giờ khiến circuit gần như không bao giờ mở trong đợt lỗi; khi đó cần cân nhắc **timeouts, alerting, loại window và mức ưu tiên của operation**.

### 6.2. Failure rate và slow-call rate là hai chỉ số khác nhau

- **Failure rate:** phần trăm call được ghi nhận là thất bại theo exception policy.
- **Slow-call rate:** phần trăm call có duration lớn hơn ngưỡng chậm.

Một server luôn trả HTTP 200 nhưng mất 8 giây mỗi call có thể vẫn làm cạn thread/pool. Breaker có thể mở vì **slow-call rate** nếu cấu hình. Tuy nhiên, breaker chỉ biết call chậm **sau khi thời lượng/call được ghi nhận theo implementation**; nó không thay timer để dừng call đang treo.

## 7. Khi nào breaker chuyển trạng thái?

| Trạng thái hiện tại | Sự kiện | Kết quả thường gặp |
| --- | --- | --- |
| CLOSED | Chưa đủ minimum calls | Tiếp tục CLOSED, thu thập dữ liệu |
| CLOSED | Đủ mẫu, failure rate đạt ngưỡng | OPEN |
| CLOSED | Đủ mẫu, slow-call rate đạt ngưỡng | OPEN |
| OPEN | Chưa đủ thời gian chờ | Call mới bị chặn |
| OPEN | Đã đủ thời gian chờ + điều kiện chuyển | HALF_OPEN |
| HALF_OPEN | Còn quota probe | Cho phép HTTP call thăm dò |
| HALF_OPEN | Hết quota probe đang cấp | Call mới có thể bị chặn |
| HALF_OPEN | Đủ kết quả probe, policy khỏe | CLOSED |
| HALF_OPEN | Đủ kết quả probe, policy lỗi/chậm | OPEN |
| Bất kỳ state | Operator cưỡng bức/reset state | Theo API vận hành, không tự là phản hồi HTTP |

Resilience4j còn hỗ trợ các trạng thái như **`DISABLED`, `FORCED_OPEN` và `METRICS_ONLY`** cho những mục đích vận hành đặc biệt. Đừng giả định dashboard chỉ có ba trạng thái.

**Không dùng breaker để diễn giải HTTP status.** `OPEN` là **state của cơ chế bảo vệ ở client**, không phải HTTP status do upstream trả về. Một `CallNotPermittedException` thường xảy ra **không có HTTP response mới**, nên không được ghi nó là status 503 từ Inventory nếu chưa có response đó.

## 8. Một tình huống số học: khi nào thực sự OPEN?

Giả sử cấu hình Count-based:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      inventoryRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 10
        minimumNumberOfCalls: 5
        failureRateThreshold: 50
        slowCallRateThreshold: 60
        slowCallDurationThreshold: 800ms
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
```

Giả sử năm call đầu đều được ghi nhận, kết quả:

| Call | Kết quả | Thời gian | Failure? | Slow? |
| --- | --- | ---: | --- | --- |
| 1 | HTTP 200 + JSON đúng | 120 ms | Không | Không |
| 2 | HTTP 503 | 85 ms | Có | Không |
| 3 | HTTP 200 + JSON đúng | 950 ms | Không | Có |
| 4 | Timeout khi chờ response | 1.200 ms | Có | Có |
| 5 | HTTP 200 + JSON đúng | 100 ms | Không | Không |

Sau năm call:

- Failure rate = **2/5 = 40%** — chưa đạt ngưỡng 50%.
- Slow-call rate = **2/5 = 40%** — chưa đạt ngưỡng 60%.
- Breaker tiếp tục **CLOSED**, dù đã có lỗi.

Nếu call 6 thất bại vì HTTP 503, failure rate là **3/6 = 50%**; với cùng chính sách và các mẫu này, breaker có thể chuyển **OPEN**. Mốc được xét là **từ khi đủ minimum calls và vượt/đạt threshold**, không phải cố định ở call thứ mười.

**Điều kiện:** những giả định trên chỉ đúng khi HTTP 503 và timeout được cấu hình ghi là failure, còn các HTTP 200 được xem là success. Nếu `recordException`/`ignoreException` hoặc response handling khác đi, phép đếm cũng khác.

## 9. Timeout, retry, bulkhead, rate limiter và breaker khác nhau

| Cơ chế | Giải quyết | Không tự giải quyết |
| --- | --- | --- |
| Connect/read/response timeout | Không chờ một pha HTTP mãi | Tổng thời gian gồm retry và nhiều hop |
| Overall deadline | Giới hạn thời gian logical operation | Tự rollback request đã được server commit |
| **Circuit breaker** | Chặn call mới khi dependency có tỷ lệ lỗi/chậm vượt policy | Dừng một I/O đã được cho qua hoặc giới hạn concurrency |
| Retry | Thử thêm một attempt khi lỗi được phép retry | Làm mọi request ghi trở thành idempotent |
| Bulkhead | Giới hạn số call đang chiếm tài nguyên đồng thời | Đánh giá health lâu dài của upstream |
| Rate limiter | Giới hạn số request theo thời gian | Ngăn tất cả request chậm giữ thread |
| Fallback | Tạo kết quả giảm cấp hoặc lỗi có chủ đích | Khẳng định dữ liệu thay thế là thật hoặc mới |

**Breaker không phải bulkhead.** Khi CLOSED, hàng trăm request có thể cùng đi qua nếu ứng dụng không giới hạn concurrency. Trước khi breaker đủ mẫu lỗi và chuyển OPEN, thread/pool đã có thể bão hòa.

**Breaker không phải timeout.** Một call được phép ở CLOSED hoặc HALF_OPEN có thể treo trong network nếu transport không đặt connect/read timeout. Breaker ghi nhận kết quả nhưng không tự làm socket hết chờ.

**Breaker không phải retry.** Khi OPEN, lặp lại lời gọi ngay thường chỉ nhận thêm lỗi từ chối, không khiến Inventory hồi phục nhanh hơn.

## 10. Khái niệm “cô lập”: đặt breaker ở đúng ranh giới

Một hệ thống có thể có:

```text
OrderService
  ├── InventoryReadGateway  → inventoryReadBreaker
  ├── InventoryReserveApi   → reservationWriteBreaker
  ├── PricingGateway        → pricingBreaker
  └── ProductSuggestion     → suggestionBreaker
```

Nếu dùng **một breaker duy nhất cho toàn bộ HTTP calls của ứng dụng**, lỗi ProductSuggestion có thể làm chặn Inventory khi Inventory vẫn khỏe. Nhưng nếu tạo **một breaker ID cho mỗi SKU/user/request**, số lượng state và metric labels có thể bùng nổ.

Nguyên tắc chọn granularity:

1. **Theo dependency hoặc nhóm operation** có chung failure domain/SLA.
2. Tách **read** khỏi **write** khi timeout, retry, fallback và tính quan trọng khác nhau.
3. Không chia nhỏ vô hạn theo tham số động như SKU, account hoặc request ID.
4. Xem xét route, vùng triển khai, tenant isolation **chỉ khi có lý do kỹ thuật và quy mô quản lý được**.
5. Đặt tên breaker **ổn định, không chứa dữ liệu nhạy cảm**, để cấu hình và dashboard khớp nhau.

Breaker hoạt động ở phía caller. Nếu có nhiều replica của Order API, mỗi replica thường có state breaker riêng **trừ khi hệ thống chủ động chia sẻ trạng thái bằng cơ chế khác**. Một replica có OPEN không chứng minh mọi replica đang OPEN.

## 11. Phân loại HTTP error trước khi ghi vào thống kê breaker

HTTP response và lỗi network cần được phân loại đúng.

| Tình huống | Có HTTP status thực? | Có nên tính breaker failure? |
| --- | --- | --- |
| `200 OK` + dữ liệu hợp lệ | Có | Thường thành công |
| `204 No Content` theo contract | Có | Thường thành công |
| `400 Bad Request` do client gửi sai | Có | Thường không — lỗi caller/contract |
| `401/403` thiếu quyền | Có | Cần policy riêng; không âm thầm fallback thành success |
| `404 Not Found` khi SKU không tồn tại | Có | Thường không — kết quả nghiệp vụ hợp lệ |
| `409 Conflict` có ý nghĩa nghiệp vụ | Có | Thường không, nếu contract cho phép |
| `429 Too Many Requests` | Có | Cần throttle/quota policy, không tự coi upstream đã sập |
| `500/502/503/504` | Có | Thường nên xem là dependency failure |
| DNS/TCP/TLS timeout, connection reset | Không, nếu chưa nhận response | Thường là network failure |
| `200` nhưng body giải mã lỗi/sai schema | Có | Có thể là dependency/contract failure, phải phân loại |
| `CallNotPermittedException` từ breaker OPEN | Không có response mới | **Không phải một HTTP failure mới từ backend** |

Một lỗi `404` có thể đến từ Inventory Service hoặc do **gateway route sai**; ý nghĩa phụ thuộc nguồn và API contract. Không chỉ nhìn status rồi gán “không có SKU” trong mọi bối cảnh.

### 11.1. Ignored exception không giống failure

Trong Resilience4j:

- Exception được **record as failure** làm tăng số lỗi thống kê.
- Exception không nằm trong predicate ghi nhận có thể được tính như **success** đối với breaker tùy cấu hình — dù ứng dụng vẫn thấy exception.
- Exception được **ignore** thì không tham gia thống kê theo policy của implementation.

Vì thế, khi chỉ muốn `StockNotFoundException` **không ảnh hưởng sức khỏe dependency**, hãy chọn policy ignore/record phù hợp và kiểm tra qua test; đừng chỉ đổi tên exception rồi nghĩ breaker tự hiểu ngữ nghĩa đó.

## 12. Resilience4j: cấu hình một circuit breaker bằng Java

Resilience4j cung cấp `CircuitBreakerConfig`, `CircuitBreaker`, `CircuitBreakerRegistry` cùng các decorator cho functional interface hoặc integration khác. Có thể tạo breaker trực tiếp mà không phụ thuộc Spring annotation.

Ví dụ cấu hình cho việc **đọc Inventory**:

```java
import java.time.Duration;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig.SlidingWindowType;

CircuitBreakerConfig config = CircuitBreakerConfig.custom()
        .slidingWindowType(SlidingWindowType.COUNT_BASED)
        .slidingWindowSize(20)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .slowCallRateThreshold(60.0f)
        .slowCallDurationThreshold(Duration.ofMillis(800))
        .waitDurationInOpenState(Duration.ofSeconds(10))
        .permittedNumberOfCallsInHalfOpenState(3)
        .build();

CircuitBreaker inventoryBreaker =
        CircuitBreaker.of("inventory-read", config);
```

Đây là **policy minh họa**, không phải giá trị chuẩn cho mọi hệ thống. Tùy tần suất request, SLA và đặc tính lỗi, threshold phù hợp có thể khác nhiều. Tên `inventory-read` cần ổn định giữa configuration, metrics và test.

| Cấu hình | Ý nghĩa thực tế |
| --- | --- |
| `slidingWindowType(COUNT_BASED)` | Theo dõi số call gần nhất |
| `slidingWindowSize(20)` | Cửa sổ tối đa 20 call |
| `minimumNumberOfCalls(10)` | Đợi tối thiểu 10 call được tính trước khi đánh giá các rate |
| `failureRateThreshold(50)` | Ngưỡng tỷ lệ thất bại 50% |
| `slowCallDurationThreshold(800ms)` | Call quá 800 ms được xem là chậm |
| `slowCallRateThreshold(60)` | Ngưỡng tỷ lệ slow call 60% |
| `waitDurationInOpenState(10s)` | Thời gian chờ trước khi có thể thử HALF_OPEN |
| `permittedNumberOfCallsInHalfOpenState(3)` | Số phép thử cho phép trong HALF_OPEN |

### 12.1. Ngưỡng lỗi không thay deadline HTTP

Một call HTTP đã được cho qua nhưng server không bao giờ trả response vẫn phải chịu **connect/read/response timeout** do transport cấu hình. Breaker chỉ có thể đo/nhận outcome theo policy; nó **không tự đặt deadline tuyệt đối** hay đảm bảo abort socket.

Khi lưu lượng cao, đặt `minimumNumberOfCalls` quá lớn có thể khiến hệ thống đợi lâu trước khi mở. Khi lưu lượng thấp, đặt ngưỡng quá nhỏ có thể dẫn tới OPEN chỉ vì vài lần lỗi ngẫu nhiên.

## 13. Cấu hình exception recording theo hợp đồng Inventory

Chọn lỗi nào được tính là **upstream unavailability**, lỗi nào cần bỏ qua trong thống kê và lỗi nào phải đi lên application không thể làm bằng một quy tắc “mọi exception đều fail”.

Ví dụ với `RestClient`:

```java
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

CircuitBreakerConfig inventoryPolicy =
        CircuitBreakerConfig.custom()
                .slidingWindowSize(20)
                .minimumNumberOfCalls(10)
                .failureRateThreshold(50)
                .recordException(error ->
                        error instanceof HttpServerErrorException
                        || error instanceof ResourceAccessException)
                .ignoreExceptions(HttpClientErrorException.class)
                .build();
```

Trong ví dụ:

- Những exception `HttpServerErrorException` (HTTP 5xx) và `ResourceAccessException` (thường liên quan transport/I/O của Spring blocking client) được đánh giá là failure.
- Những exception thuộc `HttpClientErrorException` (HTTP 4xx) được **ignore trong thống kê breaker**. **Chúng vẫn được ném tới caller** theo luồng exception, không biến thành thành công nghiệp vụ.
- Các exception khác không khớp predicate có thể được xem là outcome thành công đối với breaker mặc dù caller nhận lỗi. Đây là một **quyết định của policy**, nên các lỗi decoder/schema quan trọng cần được ánh xạ vào nhóm được đếm nếu chúng thực sự phản ánh dependency failure.

**Cẩn trọng:** bỏ qua **toàn bộ 4xx** chỉ là một policy khởi đầu. HTTP 429 có thể phản ánh quota và cần hướng xử lý riêng, 401/403 cần báo lỗi credential, còn 404 có thể là NotFound hợp lệ. Trong production, thiết kế **typed error classes** hoặc predicate chi tiết và test trước khi triển khai.

### 13.1. Breaker ghi outcome khác với business exception mapping

Đôi khi `retrieve().body(...)` mặc định ném `HttpClientErrorException.NotFound`. Ứng dụng có thể muốn trả `Optional.empty()`:

```java
public java.util.Optional<Stock> findStock(String sku) {
    try {
        return java.util.Optional.ofNullable(
                guardedInventoryHttpCall(sku));
    } catch (HttpClientErrorException.NotFound notFound) {
        return java.util.Optional.empty();
    }
}
```

`guardedInventoryHttpCall(...)` là method được tạo ở adapter; đoạn minh họa chỉ đúng nếu **404 nghĩa là SKU không tồn tại theo contract**. Breaker nên bao quanh HTTP call và ghi nhận exception theo policy trước khi adapter chuyển nó thành Optional. Nếu bạn **nuốt 404 thành Optional.empty() ngay bên trong supplier** mà breaker đo, breaker sẽ thấy một kết quả “thành công”; điều đó có thể chấp nhận nếu đó là semantics có chủ đích, nhưng phải rõ ràng.

## 14. Bọc Spring RestClient bằng circuit breaker

Để thấy rõ ranh giới, dùng `RestClient` đồng bộ kết hợp `CircuitBreaker.decorateSupplier`:

```java
import java.util.function.Supplier;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import org.springframework.web.client.RestClient;

public record Stock(String sku, int available) {}

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        // requestFactory cần timeout/pool được cấu hình riêng.
        .build();

Supplier<Stock> networkSupplier = () ->
        restClient.get()
                .uri("/v1/stocks/{sku}", "SKU-42")
                .retrieve()
                .body(Stock.class);

Supplier<Stock> guarded =
        CircuitBreaker.decorateSupplier(
                inventoryBreaker, networkSupplier);

Stock result = guarded.get();
```

`inventoryBreaker` đã được tạo từ `CircuitBreakerConfig` ở mục 12. Đoạn mã là **minh họa cách dùng các thành phần**, không phải một file Java hoàn chỉnh để copy nguyên các khai báo top-level.

**Luồng xử lý:**

1. Caller gọi `guarded.get()`.
2. Breaker kiểm tra permission.
3. Nếu CLOSED/HALF_OPEN còn slot, supplier thực thi `RestClient` và tạo HTTP request.
4. Nếu HTTP thành công, breaker ghi result theo timing/outcome.
5. Nếu supplier ném lỗi, breaker áp exception policy.
6. Nếu OPEN, supplier **không được chạy**, caller nhận `CallNotPermittedException`.

### 14.1. Quan sát số request thực tế

Nếu có một interceptor hoặc test HTTP server đếm số request thực sự đi tới backend, khi OPEN số đó **không tăng** đối với những call bị breaker chặn. Nhưng breaker decorator **không tự nhận diện retry bên trong RestClient/transport**. Nếu transport hoặc gateway retry ngầm, một lần supplier được phép có thể tạo hơn một network attempt.

### 14.2. Thời điểm đặt breaker trong adapter

Một cấu trúc nên cân nhắc:

```text
OrderService (domain)
      |
StockGateway (domain port)
      |
InventoryGatewayAdapter
      |  - kiểm tra input
      |  - circuit breaker quanh HTTP operation
      |  - ánh xạ HTTP status/DTO sang kết quả domain
      |
RestClient/WebClient + timeout + pool + TLS
      |
Inventory HTTP API
```

Đừng để logic doanh nghiệp phải import `CallNotPermittedException` ở mọi nơi. Adapter có thể chuyển nó thành **DependencyUnavailable** hoặc một result có kiểu, đồng thời vẫn giữ nguyên nhân để observability. Không map mọi lỗi thành `OutOfStock`.

## 15. Spring Boot: cấu hình breaker bằng properties

Khi dùng **Resilience4j Spring Boot integration**, có thể cấu hình instance qua YAML. Ví dụ:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      inventoryRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallRateThreshold: 60
        slowCallDurationThreshold: 800ms
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
        automaticTransitionFromOpenToHalfOpenEnabled: false
```

Đặt tên instance phải khớp chính xác tên được code/annotation sử dụng. Có thể tổ chức cấu hình theo nhiều profiles: local test có cửa sổ nhỏ, production có ngưỡng dựa trên SLO và traffic thật.

### 15.1. Annotation là một cách gắn breaker, không phải cách duy nhất

Với starter/aspect Resilience4j tương thích Spring Boot 3, có thể sử dụng annotation:

```java
import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public final class InventoryService {
    private final RestClient client;

    public InventoryService(RestClient client) {
        this.client = client;
    }

    @CircuitBreaker(
            name = "inventoryRead",
            fallbackMethod = "whenUnavailable")
    public Stock find(String sku) {
        return client.get()
                .uri("/v1/stocks/{sku}", sku)
                .retrieve()
                .body(Stock.class);
    }

    private Stock whenUnavailable(String sku, Throwable cause) {
        // Không giả số lượng tồn kho!
        throw new InventoryUnavailableException(
                "Không xác minh được tồn kho", cause);
    }
}

final class InventoryUnavailableException
        extends RuntimeException {
    InventoryUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Trong ví dụ, `RestClient` được inject từ một bean transport đã cấu hình timeout/pool. `Stock` được định nghĩa ở mục 14. **Fallback method** có cùng tham số gốc và thêm `Throwable`, return type tương thích với method được bảo vệ.

**Lưu ý Spring AOP:** Annotation hoạt động thông qua proxy/aspect phù hợp. **Self-invocation** (method trong cùng bean gọi trực tiếp `this.find(...)`) có thể bỏ qua proxy và khiến breaker không chạy. Cần kiểm tra runtime wiring bằng integration test; không coi có annotation trong source là bằng chứng circuit thực sự hoạt động.

### 15.2. Fallback method vẫn phải phân loại nguyên nhân

`whenUnavailable(...)` ở trên thận trọng ném một exception. Trong production, một lỗi `404` nghiệp vụ có thể cần `NotFound` thay vì generic unavailable. Nếu dùng một fallback chung cho tất cả exception, có nguy cơ che mất `401/403`, `400` hoặc decode error. Thiết kế từng nhánh rõ theo contract, hoặc giữ phân loại ở adapter.

## 16. Spring WebClient: bảo vệ một reactive publisher

Với `WebClient`, HTTP call thông thường xảy ra khi **subscribe**. Để breaker đo **tín hiệu reactive sau khi subscription**, dùng integration `resilience4j-reactor` và operator phù hợp:

```java
import java.time.Duration;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();

Mono<Stock> read = webClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .timeout(Duration.ofSeconds(2))
        .transformDeferred(
                CircuitBreakerOperator.of(inventoryBreaker));
```

**Vì sao `transformDeferred`?** Nó áp decorator theo subscription, giúp mỗi subscription được breaker xét permission tương ứng. Import `CircuitBreakerOperator` cần dependency **`resilience4j-reactor`** tương thích; thêm `WebClient` mà không có integration này sẽ không tự bảo vệ publisher bằng breaker.

Trong ví dụ, `timeout(...)` nằm **trước** `CircuitBreakerOperator` để exception timeout của reactive call đi qua breaker và có thể được ghi nhận theo policy. Nếu đổi thứ tự operator, breaker có thể chỉ thấy tín hiệu cancellation thay vì timeout exception; do đó **thứ tự áp operator ảnh hưởng metrics**.

### 16.1. Không tự subscribe fire-and-forget

Anti-pattern:

```java
public void refresh() {
    webClient.get()
            .uri("/v1/stocks/SKU-42")
            .retrieve()
            .bodyToMono(Stock.class)
            .subscribe(this::saveStock);
}
```

Khi return type `void`, caller không quản lý subscription, deadline hoặc lỗi. Nếu caller đã timeout, request có thể vẫn chạy và update state muộn. Ưu tiên **trả `Mono/Flux`**, để operation cancellation và fallback được điều phối ở cùng pipeline.

### 16.2. Timeout của Flux streaming

`Flux<T>` có thể phát từng phần tử trong thời gian dài. Một `timeout(Duration)` thường liên quan thời gian **không có tín hiệu giữa các lần phát**; nó không phải deadline tuyệt đối cho một SSE stream phát heartbeat đều đặn. Circuit breaker cũng không thay cơ chế giới hạn byte/stream duration hoặc huỷ subscription.

## 17. Quản lý fallback: không đồng nghĩa với kết quả đúng

Fallback là **hành vi ứng dụng khi bảo vệ/tầng HTTP không tạo được kết quả mong muốn**. Nó không bắt buộc là một DTO bình thường.

| Tác vụ | Fallback khả thi | Fallback nguy hiểm |
| --- | --- | --- |
| Tên sản phẩm phụ trợ trên UI | Placeholder có `degraded=true` | Giả tên đã được xác minh |
| Danh sách gợi ý | Ẩn widget, giữ flag không có dữ liệu | Trả danh sách rỗng như đã tìm hết mọi kết quả |
| Tồn kho tại checkout | `Unavailable`/cần xác minh sau | `available=0` hoặc `available=999` |
| Giá thanh toán | Không cho commit khi chưa xác minh | Dùng giá cũ không được contract cho phép |
| Reservation/Payment POST | Kết quả chưa rõ + tra cứu/đối soát | Trả receipt `SUCCESS` giả |
| Quyền truy cập | Fail closed theo policy | Trả `allow=true` khi auth service lỗi |

Một fallback đọc cache phải biết **cache timestamp, TTL, scope tenant và tính nhạy cảm dữ liệu**. Nếu cache stale quá lâu hoặc không có nguồn/không được phép dùng, trả lỗi an toàn thay vì dữ liệu giả.

### 17.1. Kiểu kết quả phản ánh degraded rõ ràng

```java
public sealed interface StockLookup
        permits StockLookup.Found, StockLookup.Missing,
                StockLookup.Unavailable {

    record Found(Stock value) implements StockLookup {}
    record Missing() implements StockLookup {}
    record Unavailable(String reason) implements StockLookup {}
}
```

Lớp ứng dụng phải xử lý ba nhánh: có dữ liệu đáng tin, không tồn tại theo contract, hoặc không thể xác minh. **Không được gộp `Missing` và `Unavailable`** chỉ để code ngắn hơn.

### 17.2. Không gọi lại chính upstream từ fallback khi OPEN

Nếu fallback gọi thẳng tới Inventory một lần nữa, nó đã **bỏ qua mục đích của breaker**; khi upstream lỗi, request lại tiếp tục dồn vào đó. Một fallback gọi dependency B cũng cần timeout, breaker/bulkhead và deadline riêng, tránh lan truyền lỗi qua nhiều tầng dự phòng.

## 18. Retry và breaker: cùng dùng nhưng phải biết thứ tự

Một operation HTTP có thể được bọc:

```text
Mẫu A: Retry ở ngoài breaker
  Retry -> CircuitBreaker -> HTTP

Mẫu B: Breaker ở ngoài retry
  CircuitBreaker -> Retry -> HTTP
```

Hai cách **không hoàn toàn giống nhau**:

| Cách ghép | Breaker thường thấy | Rủi ro |
| --- | --- | --- |
| Retry bên ngoài | Mỗi attempt có thể đi qua breaker và được ghi nhận riêng | Một logical request tạo nhiều failure samples |
| Breaker bên ngoài | Một lần thực hiện gồm nhiều retry có thể được breaker tính như một outcome | Nhiều HTTP attempts bị che sau một sample |

Semantics chính xác phụ thuộc implementation decorator và nơi retry thực thi (Feign core, Spring Retry, Reactor, gateway, mesh). Đừng suy luận chỉ từ số lần gọi Java method; **đếm HTTP requests tới backend** và kiểm tra metric breaker để biết thực tế.

### 18.1. Retry amplification

```mermaid
flowchart LR
    A["1 logical call"] --> B["App retry tối đa 3"]
    B --> C["Gateway retry tối đa 2"]
    C --> D["Mesh retry tối đa 2"]
    D --> E["Trong trường hợp xấu: 12 attempts tới backend"]
```

Nếu tất cả tầng cùng retry mà không phối hợp, dependency đang quá tải có thể chịu thêm tải. Cần giới hạn attempts, backoff có jitter, deadline tổng và retry budget.

### 18.2. Khi breaker OPEN, đừng retry ngay lập tức

Một `CallNotPermittedException` thường có nghĩa breaker đang chặn để upstream được nghỉ. Retry ngay với delay rất ngắn có thể chỉ tạo chuỗi exception, làm hao CPU/threads/metric mà không gửi HTTP. Tùy contract, hãy trả unavailable hoặc áp chính sách thăm dò có giới hạn, **không tự vòng lặp chờ breaker mở** ở mỗi request người dùng.

## 19. Idempotency: breaker không bảo vệ giao dịch đã ghi

Giả sử client gửi:

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.com
Content-Type: application/json
Idempotency-Key: order-842-reserve

{"sku":"SKU-42","quantity":2}
```

Server có thể đã ghi reservation nhưng response bị mất. Breaker ghi một lỗi network và có thể chuyển OPEN. **Điều đó không chứng minh reservation chưa được tạo**.

```mermaid
sequenceDiagram
    participant C as Order API
    participant B as CircuitBreaker + HTTP client
    participant S as Inventory
    C->>B: reserve(order, operationKey)
    B->>S: POST /reservations
    S->>S: Commit thành công
    Note over B,S: Response bị mất
    B-->>C: Transport error
    Note over C: Result UNKNOWN; breaker có thể ghi failure
```

Chính sách an toàn:

1. Giữ **cùng idempotency key** cho các attempt của cùng logical operation nếu upstream thực thi hợp đồng này.
2. Không tạo receipt success giả bằng fallback.
3. Khi kết quả không rõ, dùng status lookup/operation ID/outbox hoặc đối soát theo API.
4. Ngừng gửi attempt mới khi deadline đã hết hoặc breaker OPEN.
5. Phân biệt **logical business result** với **outcome HTTP quan sát được**; mạng thất bại không đồng nghĩa giao dịch thất bại.

## 20. Bulkhead và giới hạn pool: bảo vệ trước khi breaker OPEN

Một ứng dụng có breaker `minimumNumberOfCalls=20` vẫn có thể cho **20 HTTP calls đang chậm** đi qua trước khi có đủ mẫu để OPEN. Nếu mỗi call chờ 10 giây, thread và pool có thể cạn trước thời điểm state chuyển.

```text
Order incoming requests
       |
       v
Bulkhead / concurrency admission (ví dụ tối đa 12)
       |
       v
CircuitBreaker inventoryRead
       |
       v
HTTP client / connection pool (timeout + reuse)
       |
       v
Inventory API
```

| Giới hạn | Đơn vị cần chú ý |
| --- | --- |
| Bulkhead | Số operation đồng thời |
| Connection pool | Số kết nối khả dụng/đang leased và queue |
| Rate limiter | Số request theo thời gian |
| Circuit breaker | Permission theo tỷ lệ lỗi/chậm và state |
| Deadline | Thời gian tối đa của operation |

**Không tăng pool vô hạn để giải quyết breaker OPEN hoặc HTTP timeout**; nếu upstream lỗi, tăng socket chỉ làm khuếch đại tải. Nếu stream response không được đóng, pool sẽ cạn dù breaker có policy rất tốt.

## 21. Observability: phải biết breaker mở vì sao

Một dashboard tốt không chỉ hiển thị tỷ lệ HTTP 5xx của Order API. Fallback có thể khiến Order trả 200 dù Inventory đang không hoạt động.

Nên theo dõi:

| Tín hiệu | Ý nghĩa |
| --- | --- |
| Circuit breaker state | CLOSED, OPEN, HALF_OPEN và các state đặc biệt |
| Failure rate / slow-call rate | Ngưỡng nào bị vượt |
| Call outcomes | Successful, failed, ignored, not permitted |
| Rejected calls | Bao nhiêu request bị chặn trước transport |
| Fallback invocations | Bao nhiêu request nhận degraded/exception |
| HTTP status từ upstream | `404`, `429`, `503`, `504` nếu có response |
| Transport exceptions | DNS/TLS/connect/read timeout/reset |
| Pool leased/pending | Có nghẽn tài nguyên |
| Logical operation duration | Có vượt SLA hay không |
| Retry attempts per operation | Có retry amplification |
| Probe result/transition event | HALF_OPEN có phục hồi hay mở lại |

**Tên metric cụ thể** phụ thuộc Resilience4j, Micrometer, Spring Boot, connector và phiên bản. Không tự khẳng định mọi metric đều có sẵn khi chỉ thêm dependency.

### 21.1. Nghe sự kiện chuyển trạng thái bằng Resilience4j

```java
inventoryBreaker.getEventPublisher()
        .onStateTransition(event -> {
            // Dùng logger có cấu trúc và metric phù hợp.
            System.out.println(
                    "Circuit state: "
                    + event.getStateTransition());
        });
```

Ví dụ chỉ in ra transition để minh họa. Trong production:

- Không log mỗi request bị từ chối ở mức ERROR không giới hạn gây bão log.
- Dùng tên dependency/operation đã chuẩn hóa, không đưa request ID, SKU hoặc token thành metric labels.
- Không ghi credential, cookie, full URI có query nhạy cảm hoặc raw error body.
- Bảo đảm callback observability **nhanh và không block**, vì event handler không nên tự tạo bottleneck.

## 22. Giai đoạn recovery: tránh “thundering herd”

Khi breaker HALF_OPEN và một số probe thành công, state có thể chuyển CLOSED. Nếu hàng nghìn request đang chờ ở gateway/service cùng lúc, dependency vừa hồi phục có thể nhận **đợt tải tăng đột biến**.

Breaker không phải một cơ chế **ramp-up traffic** tự động. Để giảm thundering herd:

1. Giữ rate limiter/bulkhead có giới hạn ngay cả khi breaker CLOSED.
2. Retry với exponential backoff và jitter, không thử lại cùng thời điểm.
3. Cân nhắc cache cho dữ liệu đọc phù hợp và tránh tạo requests dư thừa.
4. Điều chỉnh ngưỡng/half-open probes dựa trên SLO và capacity thực.
5. Theo dõi p95/p99, tỷ lệ timeout và pool saturation khi chuyển sang CLOSED.
6. Không tự gọi thêm health checks quá dày để “ép” HALF_OPEN, vì chúng cũng tạo tải.

**Probe nên đại diện cho operation thật cần bảo vệ.** Một endpoint `/health` luôn trả 200 không chứng minh endpoint `/v1/reservations` đã có thể xử lý database transaction. Nếu dùng probe riêng, phải hiểu nó đang đo điều gì và tránh đánh đồng với tất cả API của dependency.

## 23. Unit test: từ CLOSED sang OPEN bằng số call có kiểm soát

Test chuyển trạng thái nên dùng một supplier giả, **không cần mạng và không cần sleep**. Mục tiêu là xác minh threshold, số call thực sự được thực thi và việc OPEN từ chối call mới.

Ví dụ JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import org.junit.jupiter.api.Test;

class CircuitBreakerStatesTest {

    @Test
    void opensAfterFailureThresholdAndSkipsSupplier() {
        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
                .slidingWindowType(
                        CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
                .slidingWindowSize(4)
                .minimumNumberOfCalls(4)
                .failureRateThreshold(50.0f)
                .build();

        CircuitBreaker breaker = CircuitBreaker.of(
                "inventory-test-open", config);

        AtomicInteger actualInvocations = new AtomicInteger();
        Supplier<String> guarded = CircuitBreaker.decorateSupplier(
                breaker, () -> {
                    int n = actualInvocations.incrementAndGet();
                    if (n == 2 || n == 4) {
                        throw new IllegalStateException("upstream lỗi");
                    }
                    return "ok";
                });

        assertEquals("ok", guarded.get());                   // 1
        assertThrows(IllegalStateException.class, guarded::get); // 2
        assertEquals("ok", guarded.get());                   // 3
        assertThrows(IllegalStateException.class, guarded::get); // 4

        // 2/4 = 50% và đã đủ minimumNumberOfCalls.
        assertEquals(CircuitBreaker.State.OPEN, breaker.getState());
        assertEquals(4, actualInvocations.get());

        assertThrows(CallNotPermittedException.class, guarded::get);
        // Supplier không chạy lần thứ năm: từ chối trước network.
        assertEquals(4, actualInvocations.get());
    }
}
```

**Test này chứng minh gì?**

- Ngưỡng 50% trong bốn mẫu được tính dẫn đến `OPEN`.
- Call thứ năm gặp `CallNotPermittedException`.
- Supplier bị bảo vệ **không chạy** thêm — mô hình tương đương với việc không gửi HTTP request mới.

**Test này chưa chứng minh** Feign, RestClient, WebClient hay connector thực tế được nối đúng breaker. Cần integration test với test HTTP server để xác nhận request count và request headers/network behavior.

### 23.1. Lỗi bị ignore cần test riêng

Tạo policy `ignoreExceptions(StockNotFoundException.class)` và cho supplier ném exception đó. Kiểm tra:

1. Exception vẫn tới caller/adapter để biến thành NotFound.
2. Metrics breaker không tính nó như dependency failure.
3. Không chuyển OPEN chỉ vì nhiều SKU không tồn tại theo contract.
4. Khi xen lẫn `503`, chính những failure được đếm vẫn có thể kích hoạt breaker.

Đừng test bằng một `404` từ HTTP server mà không biết client sẽ convert thành exception class nào; `RestClient`, Feign và WebClient có thể dùng các loại exception khác nhau.

## 24. Unit test: chủ động cho HALF_OPEN thăm dò và đóng lại

Một cách test state machine mà không dùng timer wall-clock là **chuyển state bằng API test có kiểm soát**. Ví dụ:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.junit.jupiter.api.Test;

class HalfOpenProbeTest {

    @Test
    void closesWhenAllPermittedProbesSucceed() {
        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
                .permittedNumberOfCallsInHalfOpenState(3)
                .failureRateThreshold(50.0f)
                .build();

        CircuitBreaker breaker = CircuitBreaker.of(
                "inventory-test-halfopen", config);
        breaker.transitionToOpenState();

        // Chỉ dùng thao tác chuyển state trực tiếp cho unit test.
        breaker.transitionToHalfOpenState();
        assertEquals(CircuitBreaker.State.HALF_OPEN,
                breaker.getState());

        AtomicInteger probes = new AtomicInteger();
        Supplier<String> guarded = CircuitBreaker.decorateSupplier(
                breaker, () -> {
                    probes.incrementAndGet();
                    return "recovered";
                });

        for (int i = 0; i < 3; i++) {
            assertEquals("recovered", guarded.get());
        }

        assertEquals(3, probes.get());
        assertEquals(CircuitBreaker.State.CLOSED,
                breaker.getState());
    }
}
```

API `transitionToOpenState()` và `transitionToHalfOpenState()` ở đây phục vụ **unit test có tính quyết định**. Trong production, tránh ép state thủ công để “lách” ngưỡng, trừ khi có runbook vận hành và kiểm soát quyền phù hợp.

### 24.1. Kiểm thử quota probe khi đồng thời

Để kiểm tra không có request thăm dò thứ tư vượt quota ba:

1. Đặt `permittedNumberOfCallsInHalfOpenState = 3`.
2. Tạo ba probe có latch/barrier, giữ chúng **đang chạy**.
3. Gửi call thứ tư trong khi cả ba slot đã được cấp.
4. Assert call thứ tư bị `CallNotPermittedException` và không chạm upstream.
5. Nhả ba probe, kiểm tra CLOSED/OPEN theo kết quả.

Không dùng `Thread.sleep` tùy tiện để đoán ba probe đã bắt đầu; **latch** giúp test tái lập trên CI có tốc độ khác nhau.

### 24.2. Khi probe tiếp tục lỗi

Trong một test khác, cho hai trong ba probe thất bại; với `failureRateThreshold = 50%`, sau khi thu đủ outcome, circuit có thể mở lại. Cần kiểm tra:

- State `OPEN` sau khi đủ probe và policy đánh giá.
- Các call mới tiếp tục bị từ chối trước transport.
- Không có thêm HTTP request dù ứng dụng vẫn gọi proxy method.
- Khi mở lại, thời gian chờ/khả năng chuyển HALF_OPEN được áp theo cấu hình.

## 25. Integration test: kiểm tra backend request count

Để chứng minh breaker **thật sự được nối vào HTTP client**, dùng test server có socket thật như MockWebServer hoặc WireMock, với HTTP client và breaker đã cấu hình. Một kịch bản:

```text
Thiết lập:
  Breaker: COUNT_BASED window=4, minimumCalls=4,
           failureRateThreshold=50%
  HTTP test server: 4 response có thứ tự:
           200, 503, 200, 503
  HTTP transport: connect/read timeout nhỏ, hữu hạn

Thực thi:
  Gửi lần lượt 4 request qua cùng một breaker
  Xác minh breaker chuyển OPEN
  Gọi request thứ 5

Assert:
  Call thứ 5 bị từ chối hoặc đi vào fallback được cho phép
  Test server chỉ nhận 4 HTTP request, không phải 5
  Tổng attempts đã tính đến retry ở HTTP client/gateway
  Không có connection/pool lease bị giữ sau cleanup
```

Khi dùng Resilience4j Spring annotation, test phải tạo **bean proxy thực sự**; gọi trực tiếp constructor hoặc tự gọi method trong cùng bean có thể bỏ qua aspect. Khi dùng WebClient publisher, test phải **subscribe** để request thực thi.

### 25.1. Cẩn trọng với retry tự động

Nếu RestClient/Feign/HTTP transport hoặc gateway retry `503`, “gọi bốn lần” có thể tạo **nhiều hơn bốn HTTP requests**. Để test riêng breaker, tắt retry hoặc cấu hình rõ số attempt. Sau đó viết test kết hợp retry riêng, đo cả **logical calls** và **network attempts**.

### 25.2. Kết nối không đến server không luôn do breaker

Không có request ở test server còn có thể do DNS fail, chưa subscribe, request chưa được gửi, timeout khi acquire pool hoặc test wiring lỗi. Muốn chứng minh do breaker OPEN, kiểm tra **breaker state**, exception `CallNotPermittedException`/đường fallback và **counter của supplier/HTTP call**, không chỉ dựa vào một backend counter.

## 26. Kiểm thử khi dependency hồi phục

Một bài test recovery đầy đủ cần:

1. Tạo đủ failure để breaker OPEN.
2. Xác minh call mới bị chặn.
3. Đưa breaker sang HALF_OPEN bằng API test hoặc đợi điều kiện timeout theo configuration.
4. Cho phép chính xác số probe đã cấu hình.
5. Trả HTTP 200 với body hợp lệ cho các probe.
6. Xác minh CLOSED sau khi đủ kết quả thành công.
7. Gửi thêm một request mới và xác nhận nó thật sự tới backend.

**Không chỉ assert cuối cùng CLOSED.** Cần chứng minh trong giai đoạn OPEN có rejection và trong HALF_OPEN số probe không vượt quota. Nếu dùng test giả lập thời gian, nhớ rằng **virtual-time scheduler của Reactor không tự điều khiển clock của Resilience4j**; đừng cho rằng `StepVerifier.withVirtualTime` sẽ tự chuyển breaker state mà không có tích hợp clock phù hợp.

### 26.1. Probe là một request thực, có thể tạo side effect

Nếu breaker bảo vệ POST đặt hàng, phép thử HALF_OPEN có thể là **một POST thật**, không phải health check vô hại. Nó cần idempotency và kiểm soát side effect như mọi POST khác. Không được gửi “probe giả” vào endpoint ghi chỉ để kiểm tra đường mạng, trừ khi upstream cung cấp chế độ test/read-only rõ ràng.

## 27. Test tình huống bất thường của network

Circuit breaker thường được dùng khi upstream **không chỉ trả 5xx**, mà còn có lỗi TCP/TLS/DNS/timeout.

| Fault injection | Biểu hiện tại HTTP client | Breaker nên làm gì? |
| --- | --- | --- |
| DNS server không trả lời | Resolve timeout/unknown host | Ghi failure theo transport policy |
| TCP connect bị chặn | Connect timeout | Ghi failure nếu dependency/network failure |
| TLS certificate sai | TLS handshake/validation exception | Báo lỗi bảo mật; không tự tắt validation, policy có thể ghi failure |
| TCP connect thành công, TLS server im lặng | Handshake timeout | Ghi timeout, không coi là HTTP status |
| Server nhận request, không trả headers | Response timeout | Ghi failure và giải phóng task/connection |
| HTTP `503` trả ngay | HTTP status thực | Ghi failure theo policy 5xx |
| Gateway trả `504` | HTTP status từ gateway | Không nhầm với local socket timeout |
| HTTP `200` nhưng JSON sai schema | Decoder/contract exception | Quyết định ghi failure theo contract |
| Server trả `200` rồi cắt body | Lỗi đọc body | Không ghi success chỉ từ headers |
| Body trả rất chậm | Slow-call duration | Có thể làm tăng slow-call rate |
| Pool acquire hết hạn | Không có HTTP request được gửi | Tách resource saturation phía client khỏi backend outage khi thiết kế record policy |
| Breaker OPEN | Call bị từ chối | Không phát HTTP attempt mới |
| HALF_OPEN probe đứt giữa body | Probe failure | Có thể mở lại, phải cleanup response |

Một bài test có ích phải ghi **nguồn lỗi** và **số HTTP requests backend thực nhận**. Không chỉ assert tổng thời gian hoặc xuất hiện chữ `timeout` trong exception message.

## 28. Race và cancellation: OPEN không thu hồi request cũ

Giả sử request A, B, C được cho qua khi CLOSED. B và C trả 503 đủ làm breaker OPEN. Nhưng A đang đọc một body rất chậm.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as CircuitBreaker
    participant U as Inventory
    A->>B: Xin phép khi CLOSED
    B-->>A: Được phép
    A->>U: HTTP GET
    Note over B,U: Các request khác lỗi -> breaker OPEN
    Note over A,U: A có thể vẫn đang đọc body chậm
    A-->>B: Hoàn tất hoặc timeout sau đó
    Note over B: Breaker ghi outcome theo lifecycle của A
```

**Breaker OPEN không tự bắt buộc A dừng.** Phải có transport timeout/deadline, cancellation của async/Reactive Streams và response lifecycle rõ ràng. Nếu không, pool vẫn có connection `leased` và thread vẫn blocked dù mọi request mới đã bị chặn.

### 28.1. Phân biệt từ chối nhanh và timeout của caller

- **CallNotPermittedException**: breaker từ chối call mới do state/permission, thường chưa tạo network request.
- **Connect/read timeout**: transport đã cố thực thi một giai đoạn I/O nhưng không hoàn tất trong giới hạn.
- **Overall deadline exceeded**: operation logic hết ngân sách, có thể xảy ra khi chờ pool/retry/processing.

Chúng có cách đo metric và xử lý retry khác nhau. Không map tất cả thành `HTTP 503` giả từ upstream.

## 29. Khi nào không nên dùng một breaker chung?

Ví dụ một API Inventory có hai endpoint:

```text
GET  /v1/stocks/{sku}     -> tra cứu, cacheable theo policy
POST /v1/reservations     -> ghi giao dịch, có idempotency key
```

Nếu chung một breaker, nhiều lỗi GET có thể làm chặn POST ghi đang cần thiết, hoặc một số lỗi POST do validation làm breaker OPEN và ảnh hưởng GET. Tách `inventoryRead` và `reservationWrite` có thể hợp lý, **nếu chúng có SLA, error semantics và fallback policy khác nhau**.

Tuy nhiên, hai endpoint cũng có thể dùng chung một database đang chết; không có một câu trả lời đúng cho mọi hệ thống. Hãy xác định failure domain và độ quan trọng của operation để quyết định:

| Tiêu chí | Tách breaker | Dùng chung breaker |
| --- | --- | --- |
| Endpoint có policy retry khác | Thường hợp lý | Dễ trộn policy |
| Read và write khác mức quan trọng | Thường hợp lý | Có nguy cơ chặn sai chức năng |
| Cùng dependency, cùng SLA và error semantics | Có thể thừa | Có thể đơn giản hơn |
| Tần suất mỗi endpoint rất thấp | Cửa sổ có thể thiếu mẫu | Mẫu chung ổn định hơn nhưng che lỗi cục bộ |
| Số instance quá nhiều | Metric/cardinality khó quản trị | Đơn giản hơn |

**Không tạo breaker theo SKU** để giảm nhiễu; tên động có thể tạo hàng triệu breaker/metric series. Cố định danh tính theo dependency/operation và dùng input như dữ liệu của request, không là metric dimension.

## 30. Trạng thái đặc biệt và thao tác vận hành

Ngoài CLOSED/OPEN/HALF_OPEN, Resilience4j có thể có:

| Trạng thái | Ý nghĩa vận hành khái quát | Cảnh giác |
| --- | --- | --- |
| `DISABLED` | Không thực hiện quyết định bảo vệ/đo theo cách thông thường | Dependency lỗi vẫn có thể nhận traffic |
| `FORCED_OPEN` | Cưỡng bức từ chối call bất kể ngưỡng | Cần runbook để hoàn nguyên |
| `METRICS_ONLY` | Thu metric nhưng không mở breaker để chặn | Không giảm tải khi dependency lỗi |

Những state này **không phải response HTTP** và không nên gắn tùy tiện với `HTTP 503`. Việc chuyển state thủ công phải được kiểm soát quyền và ghi audit, đặc biệt trong hệ thống thanh toán hoặc phụ thuộc quan trọng.

### 30.1. Reset metrics có thể làm mất thông tin sự cố

Reset/recreate breaker có thể làm thay đổi state và thống kê. Không chạy “reset all breakers” như một phương pháp xử lý sự cố mặc định: nó có thể xả nhiều request vào upstream chưa khỏe và làm mất ngữ cảnh chẩn đoán. Giữ audit trail, xác định đúng instance và có phương án giảm tải.

## 31. Checklist thiết kế circuit breaker

1. **Ranh giới:** breaker bọc đúng dependency/operation, không đặt ở tầng quá rộng hay mỗi SKU?
2. **Name:** ID ổn định và khớp config, tracing, metrics và code?
3. **Closed:** window và minimum calls có phù hợp lưu lượng, tránh mở vì mẫu quá ít?
4. **Failure policy:** HTTP 4xx nghiệp vụ, 429, 5xx, timeout, decoding error và `CallNotPermitted` được phân loại rõ?
5. **Slow calls:** đã quyết định threshold thời gian và tỷ lệ chậm dựa trên p95/p99/SLO?
6. **Open:** đã hiểu OPEN chặn call mới, không tự hủy những call đang chạy?
7. **Half-open:** đã giới hạn probe, có timeout và cơ chế xử lý khi probe chưa kết thúc?
8. **Recovery:** có giới hạn traffic/bulkhead/rate limiter khi CLOSED trở lại?
9. **Timeout:** connect, pool lease, read/response timeout và overall deadline đã thiết lập tại HTTP stack?
10. **Retry:** có attempt budget, backoff/jitter và thứ tự decorator rõ ràng?
11. **Fallback:** có trả degraded/cached với timestamp/source khi được phép, không tạo kết quả giả?
12. **Side effect:** POST thanh toán/reservation có idempotency key và reconciliation khi mất response?
13. **Resource:** response body/stream có được tiêu thụ/đóng trên mọi nhánh, connection pool có ổn?
14. **Observability:** metric state transition, outcome, rejection, fallback, HTTP/transport status và retry count đủ?
15. **Tests:** có unit test CLOSED→OPEN, HALF_OPEN probes và integration test **backend request count**?
16. **Versions:** Resilience4j integration, Spring Boot/Cloud, JDK HttpClient/Apache/Netty đúng phiên bản, không trộn API lỗi thời?
17. **Runbook:** khi circuit OPEN kéo dài, team có quy trình kiểm tra downstream, phục hồi và manual override không?

## 32. Tóm tắt bằng bảng quyết định

| Khi quan sát điều này | State/động thái | Điều **không nên** làm |
| --- | --- | --- |
| Một số call lỗi nhưng chưa đủ mẫu | CLOSED; tiếp tục đo | Mở circuit bằng logic tùy tiện không dựa policy |
| Đủ mẫu, 5xx/timeout đạt threshold | Chuyển OPEN, từ chối call mới | Retry vô hạn để “thử xem đã hồi phục chưa” |
| OPEN và chưa đến thời điểm probe | Fail fast/fallback có điều kiện | Gọi bypass breaker vào cùng upstream |
| OPEN đủ thời gian và có call mới | Cho phép HALF_OPEN theo policy | Xả toàn bộ traffic cùng lúc |
| HALF_OPEN có ít probe thành công | Tiếp tục lấy đủ kết quả | Tuyên bố recovered chỉ vì một call 200 |
| HALF_OPEN đủ probe khỏe | CLOSED | Tắt rate limiter/bulkhead ngay |
| HALF_OPEN nhiều probe thất bại | OPEN trở lại | Coi đây là lỗi auth/404 mà không phân loại |
| Caller timeout nhưng HTTP còn chạy | Hủy/đóng theo transport, theo dõi cleanup | Tưởng breaker OPEN giải phóng socket |
| POST có timeout sau khi gửi | Result unknown, idempotency/lookup | Trả success giả hoặc retry với key mới |
| Fallback trả cache | Gắn source, age và policy phù hợp | Dùng cache cũ làm giá checkout/tồn kho thật |

## 33. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “CLOSED nghĩa là dependency chắc chắn khỏe.” | Chỉ là state đang cho phép call; có thể vẫn có failure rải rác. |
| “OPEN nghĩa mọi request đã chạy bị dừng.” | Chủ yếu từ chối call mới; in-flight cần timeout/cancel riêng. |
| “HALF_OPEN nghĩa đã phục hồi.” | Chỉ là giai đoạn thăm dò có giới hạn. |
| “Breaker tự tạo timeout cho network.” | HTTP transport và overall operation phải có timeout độc lập. |
| “Breaker đếm mọi 4xx là outage.” | 404/400 thường là business/caller result; 429 có quota policy riêng. |
| “Response HTTP 200 luôn là success nghiệp vụ.” | Body có thể sai schema, bị cắt hoặc trái quy tắc miền. |
| “Có `503` từ upstream thì phải retry ngay.” | Có thể làm tăng tải; xét idempotency, backoff và deadline. |
| “`CallNotPermittedException` là HTTP 503 do backend trả.” | Thường không có HTTP request/response mới. |
| “Circuit breaker kiểm soát số connection.” | Connection pool/bulkhead mới quản lý giới hạn tài nguyên. |
| “Một lỗi đầu tiên chắc chắn làm OPEN.” | Cần đủ mẫu và đạt threshold, trừ policy/forced state đặc biệt. |
| “Đặt window=20 tức đợi đúng 20 call mới có thể OPEN.” | Nếu minimum nhỏ hơn, policy có thể đánh giá khi đủ minimum. |
| “Một probe thành công sẽ đóng circuit.” | Tùy số phép thử và policy; thường cần đủ kết quả probe. |
| “Hết 10 giây OPEN tự gửi HTTP health probe.” | Transition có thể lazy; không tự tạo request không có caller. |
| “Fallback trả object nghĩa dependency đã khỏe.” | Object có thể degraded hoặc stale. |
| “Timeout POST bảo đảm server chưa commit.” | Response có thể mất sau khi commit; cần đối soát. |
| “Tăng max pool sẽ sửa circuit breaker mở.” | Có thể chỉ làm upstream bị quá tải hơn. |
| “Resilience4j annotation ở private/internal self-call luôn có hiệu lực.” | Spring AOP/proxy wiring và self-invocation phải được kiểm tra. |
| “Có Resilience4j dependency thì HTTP call tự được bảo vệ.” | Phải decorator/operator/annotation hoạt động và instance đúng tên. |
| “Metric HTTP 200 từ Order API nghĩa tất cả upstream khỏe.” | Fallback có thể che lỗi; theo dõi breaker và fallback riêng. |
| “Một breaker cho mỗi request ID giúp isolation.” | ID động gây bùng nổ state và metric cardinality. |

## 34. Tổng kết

**Circuit breaker là một state machine ở phía caller** nhằm hạn chế cascading failure khi HTTP dependency lỗi hoặc chậm:

- **`CLOSED`:** cho phép call đi qua, thu thập đủ kết quả và đo failure/slow-call rate trên sliding window.
- **`OPEN`:** từ chối call mới trước khi phát request, giảm áp lực lên dependency đang gặp sự cố.
- **`HALF_OPEN`:** cho phép số lượng nhỏ phép thử, rồi quyết định **CLOSED** nếu phục hồi hoặc **OPEN** nếu vẫn không đạt policy.

Với **Resilience4j**, các thông số `minimumNumberOfCalls`, `slidingWindowSize`, `failureRateThreshold`, `slowCallRateThreshold`, `waitDurationInOpenState` và `permittedNumberOfCallsInHalfOpenState` quyết định khi nào state thay đổi. **HTTP status/exception classification** quan trọng không kém: một `404` nghiệp vụ hoặc `429` quota không nhất thiết là bằng chứng backend đã hỏng.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, breaker chỉ là **một thành phần của HTTP client đáng tin cậy**. Phải kết hợp nó với transport timeout, overall deadline, retry có giới hạn, bulkhead/rate limiter, connection pooling, cancellation, fallback có nhãn và idempotency cho thao tác ghi. Kiểm thử cần chứng minh **OPEN không gửi request mới**, **HALF_OPEN giới hạn probe**, và **các request đang chạy vẫn được dọn tài nguyên**. Khi các ranh giới đó rõ ràng, circuit breaker giúp hệ thống chịu lỗi tốt hơn mà không che giấu sự thật nghiệp vụ.
