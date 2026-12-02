# Circuit breaker, bulkhead và cô lập lỗi lan truyền

Trong một hệ thống gồm nhiều dịch vụ, một thành phần chậm hoặc ngừng hoạt động có thể ảnh hưởng tới những thành phần vẫn khỏe mạnh. Ví dụ, dịch vụ API nhận request từ người dùng, gọi service thanh toán, service hồ sơ và database. Nếu service thanh toán phản hồi rất chậm, các thread của API có thể bị giữ lại để chờ. Request mới tiếp tục đến, hàng đợi tăng, bộ nhớ và connection pool cạn dần. Cuối cùng, API có thể ngừng phục vụ cả những request không cần thanh toán.

**Circuit breaker** và **bulkhead** là hai mẫu thiết kế giúp giới hạn phạm vi của sự cố. Circuit breaker ngừng gọi một dependency đang có dấu hiệu lỗi để tránh lặp lại các request chắc chắn hoặc có khả năng thất bại. Bulkhead chia tài nguyên thành các vùng độc lập để một nhóm công việc không chiếm hết thread, connection, queue hoặc bộ nhớ của nhóm khác. Kết hợp với timeout, retry có kiểm soát và fallback, chúng giúp hệ thống suy giảm có giới hạn thay vì sụp đổ dây chuyền.

Bài học thuộc chương **Chịu lỗi** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Nội dung kết nối tiến trình, luồng, đồng bộ, mạng và hệ phân tán để giải thích cách lỗi lan truyền qua dependency, cách giới hạn tài nguyên và cách thiết kế hành vi khi một thành phần không sẵn sàng.

Sau bài này, bạn có thể:

- Giải thích failure propagation, cascading failure và overload feedback loop.
- Phân biệt circuit breaker, bulkhead, timeout, retry và fallback.
- Mô tả ba trạng thái Closed, Open và Half-Open của circuit breaker.
- Chọn cửa sổ thống kê, ngưỡng lỗi, số request tối thiểu và thời gian mở phù hợp.
- Thiết kế bulkhead bằng thread pool, semaphore, connection pool và bounded queue.
- Kết hợp timeout, deadline, retry budget, exponential backoff và jitter.
- Xác định thao tác nào an toàn để retry và khi nào cần idempotency.
- Chọn fallback hoặc graceful degradation phù hợp với dữ liệu và nghiệp vụ.
- Đọc metric, log và trace để phát hiện lỗi lan truyền.
- Phân tích một chuỗi dependency và đề xuất ranh giới cô lập.

## 1. Vì sao lỗi có thể lan truyền?

Trong hệ thống đơn giản, một thành phần lỗi có thể chỉ làm một chức năng ngừng hoạt động. Trong hệ thống phân tán, một request thường đi qua nhiều dịch vụ và tài nguyên dùng chung. Khi một dependency chậm hoặc lỗi, các thành phần gọi nó có thể giữ tài nguyên lâu hơn bình thường.

### 1.1. Dependency và phạm vi lỗi

Giả sử một request đi theo chuỗi:

```mermaid
flowchart LR
    U["Client"] --> A["API service"]
    A --> P["Profile service"]
    A --> O["Order service"]
    O --> Pay["Payment service"]
    O --> DB["Order database"]
```

API phụ thuộc vào Profile và Order. Order phụ thuộc vào Payment và database. Nếu Payment chậm, Order có thể chờ lâu; API cũng chờ Order; cuối cùng thread và connection ở nhiều tầng bị giữ lại.

Dependency có thể là:

- Dịch vụ từ xa qua HTTP, RPC hoặc message broker.
- Database, cache, object storage hoặc filesystem.
- Thread pool, connection pool hoặc queue nội bộ.
- Dịch vụ xác thực, DNS, logging hoặc hệ thống cấu hình.
- Thiết bị hoặc tài nguyên phần cứng dùng chung.

Không chỉ lỗi “crash” mới nguy hiểm. Dependency trả lời rất chậm, trả dữ liệu không hợp lệ hoặc chỉ lỗi một phần cũng có thể làm caller tiêu tốn tài nguyên và kéo dài request.

### 1.2. Cascading failure

**Cascading failure** là tình huống một sự cố ban đầu làm nhiều thành phần khác suy giảm hoặc ngừng hoạt động theo dây chuyền.

Một chuỗi thường gặp:

1. Database hoặc service phụ trợ bắt đầu chậm.
2. Request ở caller giữ thread và connection lâu hơn.
3. Số request đang chờ tăng, queue và memory tăng.
4. Thread pool hoặc connection pool cạn.
5. Request không liên quan tới dependency lỗi cũng bị chặn.
6. Timeout và retry tạo thêm request tới hệ thống đang quá tải.
7. Nhiều dịch vụ cùng suy giảm, làm recovery khó hơn.

### 1.3. Vòng phản hồi quá tải

Một hệ thống có thể rơi vào vòng phản hồi dương:

```mermaid
flowchart TD
    A["Dependency chậm hoặc lỗi"] --> B["Request giữ tài nguyên lâu"]
    B --> C["Pool cạn và queue tăng"]
    C --> D["Latency và timeout tăng"]
    D --> E["Retry tạo thêm tải"]
    E --> A
```

Khi latency tăng, thời gian một request chiếm thread cũng tăng. Nếu arrival rate không đổi, số request đồng thời có thể tăng theo định luật Little: `L = λ × W`, trong đó L là số công việc trung bình trong hệ thống, λ là tốc độ đến và W là thời gian trung bình trong hệ thống. Khi W tăng mà λ giữ nguyên, L tăng và cần nhiều tài nguyên hơn.

## 2. Các cơ chế bảo vệ và vai trò của chúng

Circuit breaker và bulkhead giải quyết hai phần khác nhau của vấn đề. Timeout, retry và fallback bổ sung để kiểm soát thời gian chờ và hành vi khi thất bại.

| Cơ chế | Câu hỏi nó trả lời | Mục tiêu |
| --- | --- | --- |
| Timeout/deadline | Chờ tối đa bao lâu? | Giới hạn thời gian giữ tài nguyên |
| Retry | Có nên thử lại không? | Vượt qua lỗi tạm thời |
| Circuit breaker | Có nên tiếp tục gọi dependency này lúc này không? | Ngừng tạo request tới dependency đang lỗi |
| Bulkhead | Một nhóm công việc được dùng tối đa bao nhiêu tài nguyên? | Ngăn một nhóm chiếm hết tài nguyên |
| Fallback | Khi thao tác chính thất bại, có thể trả gì? | Duy trì chức năng suy giảm có kiểm soát |
| Rate limit/load shedding | Có nên nhận thêm công việc không? | Giữ hệ thống trong giới hạn năng lực |

Không cơ chế nào thay thế hoàn toàn cơ chế còn lại. Circuit breaker không tự giải phóng một thread đang bị block nếu lời gọi không có timeout; bulkhead không làm dependency khỏe lại; retry không sửa được lỗi vĩnh viễn.

## 3. Circuit breaker là gì?

**Circuit breaker** là mẫu thiết kế theo dõi kết quả gọi một dependency và tạm thời chặn các lời gọi mới khi tỷ lệ hoặc số lượng lỗi vượt ngưỡng. Tên gọi lấy cảm hứng từ cầu dao điện: khi phát hiện điều kiện bất thường, mạch được ngắt để tránh tiếp tục gây hại; sau một khoảng thời gian, hệ thống thử lại có kiểm soát.

### 3.1. Mục tiêu

- Tránh gọi lặp lại một dependency đang lỗi hoặc quá chậm.
- Giảm số thread và connection bị giữ trong các lời gọi chắc chắn khó thành công.
- Bảo vệ dependency khỏi lượng retry hoặc request mới quá lớn.
- Cho hệ thống caller trả lỗi nhanh hoặc dùng fallback.
- Tạo khoảng thời gian để dependency phục hồi.

Circuit breaker thường được đặt quanh lời gọi tới một dependency cụ thể, không nhất thiết bao quanh toàn bộ ứng dụng.

### 3.2. Circuit breaker không phải retry

Retry thực hiện lại một thao tác sau lỗi được xem là tạm thời. Circuit breaker quyết định có cho phép bắt đầu lời gọi mới hay không dựa trên trạng thái và lịch sử kết quả.

Nếu retry không giới hạn, nó có thể làm quá tải nặng hơn. Nếu circuit breaker mở, lời gọi mới thường bị từ chối ngay mà không gọi dependency. Hai cơ chế cần phối hợp để retry không vượt qua mục tiêu bảo vệ.

### 3.3. Circuit breaker không sửa dependency

Khi breaker mở, service phía sau vẫn có thể đang lỗi. Breaker chỉ cô lập caller khỏi việc tiếp tục gọi trong một khoảng thời gian; nó không restart, sửa dữ liệu hay khôi phục dependency.

## 4. Ba trạng thái của circuit breaker

Mô hình phổ biến có ba trạng thái: **Closed**, **Open** và **Half-Open**.

### 4.1. Closed — cho phép gọi

Ở trạng thái Closed, request được phép đi tới dependency. Breaker ghi nhận kết quả như thành công, lỗi hoặc timeout trong một cửa sổ thống kê.

Nếu tỷ lệ lỗi, số lỗi liên tiếp hoặc tỷ lệ slow call vượt ngưỡng theo cấu hình, breaker chuyển sang Open.

### 4.2. Open — ngắt lời gọi

Ở trạng thái Open, breaker từ chối lời gọi mới ngay lập tức hoặc chuyển sang fallback. Dependency không nhận thêm request từ caller này trong thời gian breaker mở.

Sau thời gian chờ cấu hình (*open duration* hoặc *wait duration in open state*), breaker có thể chuyển sang Half-Open.

### 4.3. Half-Open — thử phục hồi

Half-Open cho phép một số lượng nhỏ probe request đi tới dependency để kiểm tra nó đã phục hồi chưa.

- Nếu các probe thành công đủ điều kiện, breaker đóng lại.
- Nếu probe thất bại hoặc chậm vượt ngưỡng, breaker mở lại.
- Các request vượt quá số probe cho phép có thể bị từ chối hoặc fallback trong khi đang thử.

Half-Open giúp tránh việc hàng trăm request đồng loạt đổ vào dependency ngay khi hết thời gian Open.

### 4.4. Sơ đồ trạng thái

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Tỷ lệ lỗi / slow call vượt ngưỡng
    Open --> HalfOpen: Hết thời gian chờ
    HalfOpen --> Closed: Probe thành công
    HalfOpen --> Open: Probe thất bại
```

### 4.5. Ví dụ theo thời gian

Giả sử breaker theo dõi 20 lời gọi gần nhất:

1. Khi 20 lời gọi đều thành công, trạng thái vẫn Closed.
2. Nếu 12 lời gọi thất bại và tỷ lệ lỗi vượt ngưỡng 50%, breaker mở.
3. Trong 10 giây tiếp theo, lời gọi mới bị từ chối nhanh.
4. Sau 10 giây, breaker chuyển Half-Open và cho phép 2 probe.
5. Nếu cả hai probe thành công, breaker đóng lại; nếu có probe thất bại, breaker mở lại theo chính sách.

Đây là ví dụ minh họa. Ngưỡng, cửa sổ và số probe cần chọn theo lưu lượng, latency và đặc điểm dependency thực tế.

## 5. Cấu hình ngưỡng circuit breaker

Một breaker quá nhạy có thể mở do vài lỗi ngẫu nhiên; một breaker quá chậm có thể để nhiều request giữ tài nguyên trong lúc dependency đã suy giảm.

### 5.1. Failure rate threshold

**Failure rate** là tỷ lệ lời gọi được phân loại thất bại trong cửa sổ quan sát:

$$
FailureRate = \frac{FailedCalls}{RecordedCalls} \times 100\%
$$

Ví dụ 8 lỗi trong 20 lời gọi được ghi nhận tạo failure rate 40%. Nếu ngưỡng là 50%, breaker chưa mở chỉ dựa trên metric này.

### 5.2. Minimum number of calls

Không nên tính tỷ lệ trên một mẫu quá nhỏ. Một lỗi trong một lời gọi tạo tỷ lệ 100%, nhưng có thể chỉ là lỗi đơn lẻ.

**Minimum number of calls** quy định số mẫu tối thiểu trước khi breaker đánh giá failure rate. Nếu traffic thấp, cửa sổ có thể cần thời gian dài hơn hoặc dùng tín hiệu khác.

### 5.3. Sliding window

Breaker thường dùng một trong hai kiểu cửa sổ:

- **Count-based window:** ghi nhận kết quả của N lời gọi gần nhất.
- **Time-based window:** ghi nhận kết quả trong một khoảng thời gian gần đây.

Count-based phù hợp khi muốn đánh giá theo số mẫu; time-based giúp cửa sổ có ý nghĩa theo thời gian khi traffic biến động. Cả hai cần tránh quyết định trên quá ít mẫu.

### 5.4. Slow call rate

Một dependency có thể vẫn trả lời thành công nhưng quá chậm. Nếu chỉ đếm exception, breaker có thể không nhận ra nó đang giữ thread và connection quá lâu.

**Slow call rate** theo dõi tỷ lệ lời gọi vượt một ngưỡng thời gian. Ví dụ, nếu hơn 60% lời gọi mất trên 800 ms trong cửa sổ đủ mẫu, breaker có thể mở dù phần lớn lời gọi cuối cùng vẫn thành công.

### 5.5. Open duration và probe limit

Thời gian Open quá ngắn có thể khiến breaker liên tục đóng/mở khi dependency chưa ổn định. Thời gian quá dài có thể làm caller từ chối request ngay cả khi dependency đã phục hồi.

Half-Open cần giới hạn số probe đồng thời hoặc tổng số probe. Số lượng nhỏ giảm tải thử nghiệm nhưng cũng làm quá trình nhận biết phục hồi chậm hơn.

### 5.6. Phân loại kết quả

Không phải mọi lỗi đều phản ánh dependency đang lỗi:

- HTTP 5xx, connection reset và timeout thường là ứng viên tính là failure.
- HTTP 4xx do input sai thường là lỗi nghiệp vụ/client, không nên làm breaker mở.
- Lỗi validation cục bộ hoặc lỗi lập trình trong caller không nhất thiết phản ánh dependency.
- Cancellation do client đã ngắt có thể cần được bỏ qua trong thống kê breaker.

Quy tắc phân loại phụ thuộc giao thức và thư viện. Nếu tính mọi exception là failure, lỗi do caller có thể làm breaker mở nhầm.

## 6. Bulkhead là gì?

**Bulkhead** là mẫu thiết kế chia tài nguyên thành các vùng độc lập để sự cố hoặc tải cao ở một vùng không làm cạn tài nguyên của vùng khác. Tên gọi lấy từ các vách ngăn trong tàu: một khoang bị ngập không nhất thiết làm toàn bộ tàu chìm.

### 6.1. Mục tiêu

- Giới hạn số request đồng thời tới từng dependency.
- Ngăn một nhóm request giữ hết thread hoặc connection.
- Tách workload theo tenant, loại request hoặc mức ưu tiên.
- Giữ một phần capacity cho chức năng quan trọng.
- Giảm phạm vi ảnh hưởng khi một thành phần chậm hoặc lỗi.

### 6.2. Ví dụ không có bulkhead

Một API dùng chung pool 100 thread cho ba dependency:

| Dependency | Số lời gọi đang chờ |
| --- | ---: |
| Hồ sơ | 10 |
| Thanh toán | 80 |
| Tìm kiếm | 10 |

Nếu 80 lời gọi thanh toán bị treo, chúng có thể chiếm phần lớn pool. Request hồ sơ hoặc tìm kiếm mới không còn thread để chạy, dù các dependency này vẫn khỏe.

### 6.3. Ví dụ có bulkhead

Chia pool hoặc semaphore riêng:

| Dependency | Giới hạn đồng thời |
| --- | ---: |
| Hồ sơ | 30 |
| Thanh toán | 20 |
| Tìm kiếm | 20 |
| Dự phòng/điều phối | 30 |

Nếu thanh toán chậm, tối đa 20 lời gọi trong vùng đó bị giữ tài nguyên. Các vùng khác vẫn còn capacity. Số lượng trên chỉ là ví dụ; cần tính theo số CPU, thời gian giữ tài nguyên và giới hạn downstream.

## 7. Các cách triển khai bulkhead

Bulkhead có thể được áp dụng ở nhiều tầng, từ một semaphore trong process tới ranh giới container hoặc cluster.

### 7.1. Thread-pool bulkhead

Mỗi dependency hoặc nhóm workload dùng một thread pool riêng với số worker và queue riêng.

Ưu điểm:

- Một dependency chậm không chiếm hết worker của dependency khác.
- Có thể cấu hình timeout, queue và mức ưu tiên riêng.
- Dễ quan sát số worker bận và queue theo vùng.

Chi phí:

- Tăng số thread và memory stack.
- Context switch và scheduling overhead có thể tăng.
- Pool quá nhỏ làm throughput thấp; pool quá lớn lại gây oversubscription.

Không nên tạo một thread pool không giới hạn cho mỗi request hoặc mỗi khách hàng. Pool cần số lượng worker và queue có giới hạn.

### 7.2. Semaphore bulkhead

Semaphore giới hạn số lời gọi đồng thời mà không nhất thiết tạo thread pool riêng. Trước khi gọi dependency, request phải lấy permit; khi hoàn tất hoặc thất bại, permit được trả lại.

```text
if acquirePermit():
    try:
        callDependency()
    finally:
        releasePermit()
else:
    rejectFastOrFallback()
```

Semaphore phù hợp khi runtime đã quản lý thread hoặc async task. Cần bảo đảm permit luôn được trả trong mọi nhánh, kể cả exception và cancellation. Nếu quên release, capacity sẽ giảm dần tới khi không còn lời gọi nào được phép.

### 7.3. Connection-pool bulkhead

Mỗi dependency hoặc workload có thể có connection pool riêng với giới hạn tối đa. Khi một database hoặc service chậm, nó không chiếm toàn bộ connection dành cho các dependency khác.

Connection pool cần giới hạn:

- Tổng connection.
- Thời gian chờ lấy connection.
- Thời gian giữ connection.
- Idle timeout và validation policy.

Tăng pool size không luôn tăng throughput. Nếu database chỉ xử lý tốt 50 query đồng thời, mở 500 connection có thể làm queue và contention nặng hơn.

### 7.4. Bounded queue và load shedding

Queue cần có giới hạn dung lượng. Khi queue đầy, hệ thống có thể từ chối sớm, trả lỗi có thể retry sau hoặc giảm chất lượng chức năng.

Queue không giới hạn có thể biến overload thành độ trễ rất lớn và tiêu thụ memory tới khi process bị OOM. Bounded queue tạo điểm kiểm soát rõ ràng.

Load shedding loại bỏ công việc vượt năng lực trước khi nó tiêu tốn quá nhiều tài nguyên. Cần ưu tiên request quan trọng và tránh loại bỏ tùy tiện các thao tác đã bắt đầu có side effect.

### 7.5. Process, container và node isolation

Với hệ thống lớn, có thể tách workload thành process, container, VM hoặc node riêng. Ranh giới này cung cấp giới hạn tài nguyên và miền lỗi khác nhau:

- Process tách address space và giới hạn một số loại lỗi bộ nhớ.
- Container/cgroup có thể đặt CPU, memory, PID và I/O limits.
- VM tạo ranh giới kernel/guest riêng.
- Node hoặc cluster riêng giảm ảnh hưởng từ lỗi phần cứng hoặc quá tải cục bộ.

Các ranh giới này có chi phí vận hành, mạng và đồng bộ dữ liệu. Container không tự động tạo fault isolation tuyệt đối vì vẫn có thể chia sẻ kernel, host network, storage hoặc control plane.

## 8. Timeout, deadline và cancellation

Circuit breaker cần được kết hợp với timeout. Nếu một lời gọi có thể chờ vô hạn, breaker có thể ngăn request mới nhưng các request đã chạy vẫn giữ thread, connection và memory.

### 8.1. Timeout

**Timeout** là giới hạn thời gian chờ cho một thao tác cụ thể. Khi hết thời gian, caller ngừng chờ và xử lý kết quả như timeout/failure.

Timeout cần được đặt cho:

- Lấy connection từ pool.
- Thiết lập TCP/TLS connection.
- Gửi request và nhận response.
- Đọc/ghi database.
- Chờ lock hoặc semaphore.
- Chờ queue hoặc message.

Timeout ở từng tầng cần phối hợp. Nếu application timeout là 2 giây nhưng database query timeout là 10 giây, caller có thể bỏ cuộc trong khi query vẫn tiếp tục chiếm tài nguyên phía sau.

### 8.2. Deadline

**Deadline** là thời điểm tuyệt đối mà request phải hoàn tất. Một request có tổng ngân sách 1 giây có thể dùng:

- 100 ms cho xác thực.
- 500 ms cho truy vấn dependency.
- 200 ms cho xử lý và serialize.
- 200 ms dự phòng cho network và scheduling.

Các service downstream nên nhận deadline còn lại thay vì mỗi tầng tự bắt đầu một timeout mới dài như nhau. Nếu mỗi tầng đặt timeout độc lập 1 giây, chuỗi 4 tầng có thể kéo dài gần 4 giây.

### 8.3. Cancellation

Khi client timeout hoặc hủy request, caller nên truyền cancellation tới các thao tác downstream nếu giao thức và runtime hỗ trợ. Nếu không, công việc có thể tiếp tục chạy và tiêu tốn tài nguyên dù kết quả không còn được sử dụng.

Cancellation cần an toàn với side effect. Hủy một thao tác ghi không có nghĩa chắc chắn server chưa ghi dữ liệu; caller cần kiểm tra trạng thái hoặc dùng idempotency key.

## 9. Retry có kiểm soát

Retry có thể vượt qua lỗi tạm thời như packet loss ngắn, leader election hoặc một lần reset connection. Nhưng retry cũng tạo thêm tải và có thể khuếch đại sự cố.

### 9.1. Chỉ retry khi có lý do

Trước khi retry, xác định:

- Lỗi có khả năng tạm thời hay vĩnh viễn?
- Thao tác có idempotent không?
- Request còn deadline không?
- Dependency có đang quá tải hoặc breaker đang Open không?
- Có retry ở nhiều tầng cùng lúc không?

Không nên retry lỗi validation, permission denied hoặc dữ liệu sai nếu không có thay đổi đầu vào.

### 9.2. Exponential backoff

Exponential backoff tăng thời gian chờ sau mỗi lần retry. Trong công thức, `n` bắt đầu từ 0 ở lần retry đầu tiên:

$$
delay_n = min(maxDelay, baseDelay \times 2^n)
$$

Ví dụ base delay 100 ms và max delay 1.600 ms:

| Lần retry | Delay trước jitter |
| ---: | ---: |
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1.600 ms |

Giới hạn max delay và số lần retry để request không chờ vô hạn.

### 9.3. Jitter

Nếu hàng nghìn client retry cùng lúc theo một lịch giống nhau, chúng có thể tạo một đợt tải đồng bộ (*thundering herd*). Jitter thêm biến thiên ngẫu nhiên vào thời gian chờ để phân tán request.

Ví dụ full jitter chọn delay ngẫu nhiên trong khoảng từ 0 tới giá trị backoff hiện tại. Các chiến lược jitter khác có thể dùng khoảng hẹp hơn tùy yêu cầu.

### 9.4. Retry budget

**Retry budget** giới hạn tỷ lệ hoặc số lượng retry so với request gốc trong một khoảng thời gian. Khi budget cạn, hệ thống từ chối retry mới để không làm overload nặng hơn.

Có thể giới hạn số lần retry mỗi request và tổng retry rate của service. Cần tránh retry ở mọi tầng: nếu ba tầng đều retry 3 lần, một request gốc có thể tạo nhiều lần gọi downstream.

### 9.5. Idempotency

Một thao tác **idempotent** có thể thực hiện lặp lại mà kết quả nghiệp vụ cuối cùng không thay đổi sau lần thành công đầu tiên.

GET thường được thiết kế để không tạo side effect; POST tạo thanh toán hoặc đơn hàng có thể không idempotent nếu mỗi lần gọi tạo một giao dịch mới.

Với thao tác ghi, có thể dùng idempotency key hoặc request ID được lưu bền vững để server nhận ra lần gửi lại của cùng một ý định. Chỉ retry khi biết cách xử lý trường hợp response bị mất sau khi server đã thực hiện side effect.

## 10. Fallback và graceful degradation

Khi circuit breaker Open hoặc bulkhead từ chối lời gọi, ứng dụng cần quyết định hành vi thay thế. **Fallback** là kết quả hoặc đường xử lý dự phòng; **graceful degradation** là duy trì phần chức năng quan trọng trong khi tạm giảm hoặc bỏ một số chức năng phụ.

### 10.1. Các dạng fallback

- Trả dữ liệu cache gần nhất với timestamp rõ ràng.
- Dùng giá trị mặc định an toàn cho chức năng không thiết yếu.
- Trả thông tin một phần và đánh dấu phần chưa có.
- Xếp công việc vào queue để xử lý bất đồng bộ nếu nghiệp vụ cho phép.
- Trả lỗi có thể thử lại sau kèm mã hoặc thời gian gợi ý.
- Tắt tạm chức năng phụ như gợi ý, phân tích hoặc nội dung cá nhân hóa.

### 10.2. Fallback phải đúng ngữ nghĩa

Không phải dữ liệu cũ nào cũng an toàn:

- Giá sản phẩm cũ có thể gây giao dịch sai.
- Trạng thái thanh toán cũ có thể dẫn tới ghi nhận trùng.
- Cache hồ sơ cũ có thể chấp nhận được nếu hiển thị rõ thời điểm cập nhật.
- Giá trị mặc định cho quyền truy cập không được làm tăng quyền người dùng.

Fallback phải được đánh giá theo tính nhất quán, độ mới dữ liệu, bảo mật và tác động nghiệp vụ.

### 10.3. Fail fast

Khi breaker Open hoặc bulkhead hết permit, fail fast giúp caller nhận kết quả sớm thay vì xếp hàng chờ một dependency đang lỗi. Lỗi trả về cần có ý nghĩa rõ, ví dụ service unavailable hoặc dependency overloaded, để client có thể xử lý phù hợp.

Không nên trả thành công giả nếu thao tác quan trọng chưa thực hiện. Nếu dùng fallback, response cần phân biệt dữ liệu dự phòng với dữ liệu chính thức khi điều đó quan trọng với người dùng.

## 11. Kết hợp circuit breaker và bulkhead

Hai mẫu này bổ trợ nhau:

- Bulkhead giới hạn số lời gọi đang chạy hoặc đang chờ.
- Timeout giới hạn thời gian một lời gọi giữ tài nguyên.
- Circuit breaker ngăn bắt đầu thêm lời gọi khi dependency có dấu hiệu lỗi.
- Retry có budget chỉ thử lại lỗi tạm thời khi còn thời gian.
- Fallback hoặc fail fast xác định response khi không thể gọi dependency.

### 11.1. Thứ tự xử lý

Một luồng xử lý khái quát:

```mermaid
flowchart TD
    A["Request đến"] --> B["Kiểm tra deadline và chính sách"]
    B --> C{"Circuit breaker cho phép?"}
    C -- "Không" --> F["Fallback hoặc fail fast"]
    C -- "Có" --> D{"Lấy bulkhead permit?"}
    D -- "Không" --> F
    D -- "Có" --> E["Gọi dependency với timeout còn lại"]
    E --> G{"Kết quả"}
    G -- "Thành công" --> H["Trả kết quả"]
    G -- "Lỗi tạm thời và còn budget" --> I["Backoff + jitter rồi thử lại"]
    I --> C
    G -- "Lỗi khác" --> F
```

Thứ tự thực tế phụ thuộc thư viện và mô hình đồng bộ/bất đồng bộ. Ví dụ, permit có thể được lấy trước khi kiểm tra breaker trong một số thiết kế; điều quan trọng là không giữ permit trong lúc chờ backoff và phải giải phóng permit sau mỗi lần gọi hoàn tất.

### 11.2. Không giữ tài nguyên trong lúc retry delay

Nếu một thread hoặc semaphore permit bị giữ trong suốt thời gian backoff, retry có thể làm bulkhead cạn dù không có request nào thực sự đang gọi dependency.

Thiết kế thường nên:

1. Thực hiện một attempt trong giới hạn timeout.
2. Giải phóng connection/permit sau attempt.
3. Chờ backoff mà không giữ tài nguyên downstream.
4. Kiểm tra deadline, retry budget và breaker trước attempt tiếp theo.

### 11.3. Phân vùng theo dependency và mức ưu tiên

Không nhất thiết cần một pool riêng cho mọi endpoint. Có thể nhóm theo dependency hoặc loại tài nguyên chung. Tuy nhiên, các chức năng có mức quan trọng khác nhau nên có ngân sách rõ ràng để request nền không chiếm hết capacity của request tương tác.

## 12. Ví dụ: service đơn hàng phụ thuộc thanh toán

Giả sử Order Service xử lý 500 request/s. Mỗi request cần gọi Payment Service; Payment bình thường trả lời trong 80 ms nhưng đang có sự cố khiến p99 tăng lên 5 giây và nhiều request timeout.

### 12.1. Nếu không có bảo vệ

- 500 request/s tiếp tục tới Order.
- Lời gọi Payment giữ worker khoảng 5 giây.
- Theo định luật Little, số lời gọi đang chờ có thể tiến tới khoảng 2.500 nếu tốc độ đến và thời gian chờ duy trì như giả định.
- Thread pool và connection pool bị chiếm.
- Request xem trạng thái đơn hàng hoặc thao tác không cần thanh toán cũng bị ảnh hưởng nếu dùng chung pool.
- Retry làm Payment nhận thêm tải khi đang suy giảm.

Con số 2.500 là phép ước lượng minh họa: `L = λ × W = 500 × 5`. Thực tế còn phụ thuộc concurrency limit, queue, timeout, tỷ lệ lỗi và request mix.

### 12.2. Thiết kế có bulkhead

Order Service dành tối đa 40 concurrent call và queue ngắn cho Payment. Request vượt giới hạn được từ chối sớm hoặc chuyển sang quy trình thanh toán bất đồng bộ nếu nghiệp vụ cho phép.

Các request đọc trạng thái đơn hàng dùng pool hoặc semaphore riêng, nên không bị 40 lời gọi Payment chiếm hết worker.

### 12.3. Thêm circuit breaker

Breaker theo dõi failure rate và slow call rate của Payment. Khi vượt ngưỡng với đủ mẫu, nó chuyển Open trong một khoảng thời gian. Order Service ngừng gọi Payment, trả trạng thái “đang xử lý” hoặc lỗi có thể thử lại theo hợp đồng API.

Sau thời gian Open, một số probe được phép đi qua. Nếu Payment phục hồi, breaker đóng lại. Nếu vẫn lỗi, breaker mở lại và tiếp tục bảo vệ caller.

### 12.4. Quy trình thanh toán an toàn

Thanh toán có side effect nên không thể retry tùy tiện. Order Service cần idempotency key hoặc transaction ID ổn định cho cùng một ý định thanh toán. Nếu timeout xảy ra sau khi Payment đã trừ tiền nhưng response bị mất, caller cần truy vấn trạng thái theo ID hoặc gửi lại cùng idempotency key, tránh tạo giao dịch thứ hai.

## 13. Quan sát và vận hành

Circuit breaker và bulkhead chỉ hữu ích khi trạng thái của chúng có thể quan sát được. Cần theo dõi cả caller lẫn dependency.

### 13.1. Metric cho circuit breaker

- Trạng thái hiện tại: Closed, Open hoặc Half-Open.
- Số lần chuyển trạng thái.
- Failure rate và slow call rate.
- Số lời gọi được cho phép, bị từ chối và probe.
- Số lỗi theo loại: timeout, connection error, HTTP status, cancellation.
- Thời gian breaker ở trạng thái Open.

### 13.2. Metric cho bulkhead

- Số worker đang hoạt động và số worker nhàn rỗi.
- Số permit đang dùng và permit còn trống.
- Queue depth, queue wait time và số lần queue đầy.
- Số request bị reject bởi bulkhead.
- Connection pool active/idle/pending.
- Thread count, memory và context switch nếu phù hợp.

### 13.3. Metric cho dependency và request

- Request rate, success/error rate và latency percentile.
- Timeout, retry attempt và retry budget exhaustion.
- Deadline exceeded và cancellation.
- Downstream saturation, CPU, memory, I/O và queue.
- Fallback count và tỷ lệ response suy giảm.

### 13.4. Log và distributed trace

Log nên ghi dependency, operation, timeout, breaker state, attempt number và lý do fallback mà không ghi secret hoặc dữ liệu nhạy cảm.

Distributed trace giúp thấy một request chờ bao lâu ở từng dependency, retry ở đâu và service nào tạo ra phần lớn latency. Cần giữ trace context qua RPC/message và tránh tạo quá nhiều span làm overhead tăng mạnh.

### 13.5. Cảnh báo theo hành vi

Không nên chỉ cảnh báo khi breaker Open; một breaker có thể mở ngắn trong đợt deploy bình thường. Cần kết hợp:

- Tỷ lệ lỗi và latency của dependency.
- Số request bị breaker từ chối.
- Bulkhead saturation kéo dài.
- Retry rate tăng bất thường.
- Error rate và SLO của chức năng đầu cuối.

## 14. Kiểm thử khả năng cô lập lỗi

Không nên chỉ kiểm tra đường thành công. Cần tạo tình huống dependency chậm, lỗi hoặc phục hồi để xác nhận hệ thống phản ứng đúng.

### 14.1. Các kịch bản thử

- Dependency trả 5xx liên tục.
- Dependency không phản hồi hoặc phản hồi sau timeout.
- Kết nối bị reset giữa request và response.
- Dependency thành công chậm hơn slow-call threshold.
- Queue bulkhead đầy.
- Một nhóm tenant tạo tải lớn hơn bình thường.
- Dependency phục hồi sau một khoảng Open.
- Response bị mất sau khi side effect đã hoàn tất.

### 14.2. Tiêu chí kiểm thử

- Request không giữ thread/connection vô hạn.
- Breaker chuyển Open đúng khi đủ mẫu và vượt ngưỡng.
- Half-Open chỉ cho phép số probe đã cấu hình.
- Bulkhead bảo vệ được pool của workload khác.
- Retry có giới hạn và có backoff/jitter.
- Permit/connection được giải phóng sau success, failure và cancellation.
- Fallback không vi phạm tính đúng đắn nghiệp vụ.
- Khi dependency phục hồi, hệ thống quay lại trạng thái bình thường mà không tạo burst lớn.

### 14.3. Fault injection và chaos testing

Fault injection có thể thêm latency, drop request, reset connection hoặc làm một dependency trả lỗi trong môi trường thử nghiệm. Chaos testing mở rộng kiểm tra bằng cách tạo sự cố có kiểm soát trong một phạm vi và thời gian xác định.

Bắt đầu trong môi trường test hoặc một phạm vi nhỏ có thể quan sát. Đặt điều kiện dừng và theo dõi SLO để tránh gây sự cố ngoài phạm vi dự kiến.

## 15. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Circuit breaker tự sửa dependency.” | Nó ngừng gọi trong một thời gian và thử phục hồi; không sửa service hoặc dữ liệu. |
| “Breaker Open nghĩa mọi request đều thất bại.” | Caller có thể dùng fallback hoặc một đường xử lý khác; chỉ lời gọi qua breaker bị chặn. |
| “Bulkhead và circuit breaker là một.” | Bulkhead giới hạn tài nguyên; breaker chặn lời gọi dựa trên tín hiệu lỗi. |
| “Timeout đã đủ để ngăn cascading failure.” | Timeout giới hạn thời gian chờ nhưng vẫn có thể tạo nhiều request đồng thời; cần bulkhead và load shedding. |
| “Retry càng nhiều càng đáng tin cậy.” | Retry không giới hạn khuếch đại tải và có thể tạo duplicate side effect. |
| “Mọi HTTP 4xx đều phải làm breaker mở.” | Lỗi client/input thường không phản ánh sức khỏe dependency; cần phân loại lỗi. |
| “Half-Open cho mọi request đi qua.” | Nó chỉ cho phép một số probe giới hạn để kiểm tra phục hồi. |
| “Thread pool lớn luôn tăng throughput.” | Pool quá lớn có thể gây oversubscription, queue và contention ở downstream. |
| “Queue dài giúp không mất request.” | Queue không giới hạn có thể làm latency và memory tăng tới khi hệ thống sụp. |
| “Fallback luôn có thể trả cache cũ.” | Dữ liệu cũ có thể sai hoặc không an toàn với thanh toán, quyền truy cập và nghiệp vụ nhạy cảm. |
| “Client timeout nghĩa thao tác server chưa xảy ra.” | Server có thể đã hoàn tất side effect nhưng response bị mất; cần idempotency hoặc truy vấn trạng thái. |
| “Container tự tạo fault isolation tuyệt đối.” | Container thường chia sẻ kernel và có thể chia sẻ network, storage hoặc control plane. |

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Cascading failure là gì?

**Trả lời:** Là sự cố ở một thành phần lan sang các thành phần phụ thuộc, khiến nhiều phần của hệ thống cùng suy giảm hoặc ngừng hoạt động.

**Câu 2.** Ba trạng thái chính của circuit breaker là gì?

**Trả lời:** Closed cho phép gọi và ghi nhận kết quả; Open chặn lời gọi mới; Half-Open cho phép một số probe kiểm tra khả năng phục hồi.

**Câu 3.** Vì sao circuit breaker cần minimum number of calls?

**Trả lời:** Để tránh mở breaker chỉ dựa trên tỷ lệ lỗi của một số mẫu quá nhỏ.

**Câu 4.** Bulkhead bảo vệ hệ thống bằng cách nào?

**Trả lời:** Chia giới hạn thread, connection, permit hoặc queue theo dependency/workload để một vùng không chiếm hết tài nguyên của vùng khác.

**Câu 5.** Phân biệt timeout và deadline.

**Trả lời:** Timeout giới hạn thời gian của một thao tác; deadline là thời điểm cuối cùng toàn bộ request phải hoàn tất và có thể được truyền qua nhiều tầng.

**Câu 6.** Vì sao retry cần exponential backoff và jitter?

**Trả lời:** Backoff giảm tốc độ thử lại theo thời gian; jitter phân tán thời điểm retry để tránh nhiều client đồng loạt tạo burst.

**Câu 7.** Khi nào cần idempotency key?

**Trả lời:** Khi retry thao tác có side effect, đặc biệt nếu caller có thể mất response sau khi server đã thực hiện thao tác.

**Câu 8.** Vì sao không nên giữ semaphore permit trong thời gian backoff?

**Trả lời:** Vì permit sẽ bị chiếm dù không có lời gọi downstream đang chạy, làm bulkhead cạn capacity không cần thiết.

**Câu 9.** Nêu một rủi ro khi dùng fallback dữ liệu cache cũ.

**Trả lời:** Dữ liệu cũ có thể gây quyết định sai, ví dụ hiển thị trạng thái thanh toán hoặc giá không còn chính xác.

**Câu 10.** Những metric nào giúp xác nhận bulkhead đang bảo vệ đúng?

**Trả lời:** Active worker/permit, queue depth và wait time, số request bị reject, connection pool usage, latency và SLO của các workload khác.

## Ghi nhớ

Lỗi ở một dependency có thể giữ thread và connection, làm queue tăng, gây timeout và kích hoạt retry; vòng phản hồi đó dẫn tới cascading failure. Circuit breaker theo dõi kết quả lời gọi và chuyển giữa Closed, Open, Half-Open để ngừng gọi khi dependency suy giảm rồi thử phục hồi có giới hạn. Bulkhead chia tài nguyên thành các vùng riêng bằng thread pool, semaphore, connection pool, bounded queue hoặc ranh giới process/container.

Timeout và deadline giới hạn thời gian giữ tài nguyên; retry cần có điều kiện, exponential backoff, jitter, retry budget và idempotency; fallback phải đúng ngữ nghĩa nghiệp vụ. Hãy kết hợp các cơ chế theo dependency, quan sát trạng thái breaker, mức sử dụng bulkhead, latency, error rate và retry rate. Kiểm thử cả lúc dependency lỗi, chậm, phục hồi và khi response bị mất sau side effect. Mục tiêu là giới hạn phạm vi ảnh hưởng và giữ các chức năng còn khỏe tiếp tục phục vụ.
