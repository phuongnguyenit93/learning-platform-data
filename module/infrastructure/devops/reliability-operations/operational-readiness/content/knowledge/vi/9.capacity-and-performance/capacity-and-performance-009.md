# Xác định hành vi khi quá tải, giới hạn lưu lượng và ưu tiên xử lý

Một dịch vụ có thể hoạt động tốt ở tải bình thường nhưng mất ổn định khi traffic tăng đột biến, một dependency phản hồi chậm hoặc một nhóm khách hàng tạo ra phần lớn lưu lượng. Nếu dịch vụ tiếp tục nhận mọi request, hàng đợi có thể tăng không giới hạn, latency kéo dài, timeout và retry khuếch đại tải, cuối cùng làm nhiều thành phần cùng suy giảm. Operational Readiness cần chứng minh dịch vụ biết giới hạn năng lực của mình, từ chối hoặc trì hoãn công việc có kiểm soát, bảo vệ chức năng quan trọng và phục hồi sau khi tải giảm.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, quản lý hành vi quá tải liên kết capacity, performance, SLI/SLO, observability, cảnh báo và ứng phó sự cố. Bài học này tập trung vào cách thiết kế admission control, rate limiting, backpressure, bounded queue, load shedding và ưu tiên xử lý; cách kiểm soát retry và bảo vệ dependency; cách duy trì công bằng giữa khách hàng; cùng cách kiểm chứng các hành vi này trước production bằng thử nghiệm và bằng chứng ORR.

## 1. Quá tải xảy ra như thế nào?

Quá tải xảy ra khi tốc độ công việc đến hoặc nhu cầu tài nguyên vượt quá khả năng xử lý an toàn của một thành phần trong một khoảng thời gian. Nút thắt có thể là CPU, memory, thread pool, connection pool, database, queue, network, giới hạn API của nhà cung cấp hoặc một tài nguyên dùng chung.

Một hệ thống không nhất thiết phải đạt 100% CPU mới bị quá tải. Thread pool có thể cạn trong khi CPU thấp vì các thread đang chờ I/O; database có thể hết connection; queue có thể tăng nhanh dù worker vẫn xử lý đều; hoặc một dependency có latency cao làm request giữ tài nguyên lâu hơn.

### 1.1. Tốc độ đến và tốc độ xử lý

Gọi:

- \(\lambda\): tốc độ request/công việc đến, ví dụ request mỗi giây.
- \(\mu\): tốc độ xử lý tối đa ổn định của hệ thống trong điều kiện xác định.
- \(L\): số công việc đang ở trong hệ thống, gồm đang xử lý và đang chờ.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Khi tốc độ đến kéo dài cao hơn tốc độ xử lý, backlog sẽ tăng. Trong mô hình ổn định đơn giản, định luật Little mô tả quan hệ:

\[
L = \lambda W
\]

Nếu latency tăng, số request đồng thời và lượng tài nguyên bị giữ lại cũng tăng. Điều này có thể tạo vòng lặp: request chậm giữ connection/thread lâu hơn, số request đồng thời tăng, hàng đợi dài hơn và latency tiếp tục tăng.

```mermaid
flowchart TD
    A[Traffic tăng hoặc dependency chậm] --> B[Request đến nhanh hơn năng lực xử lý]
    B --> C[Queue và concurrency tăng]
    C --> D[Latency và timeout tăng]
    D --> E[Client retry hoặc gửi lại]
    E --> F[Tải bổ sung vào hệ thống]
    F --> B
    C --> G[Admission control / rate limit / load shedding]
    G --> H[Giữ tải trong giới hạn an toàn]
    H --> I[Bảo vệ chức năng quan trọng và phục hồi]
```

### 1.2. Các dấu hiệu quá tải

| Dấu hiệu | Điều có thể đang xảy ra | Tín hiệu cần xem |
|---|---|---|
| CPU cao kéo dài | Công việc tính toán vượt năng lực hoặc vòng lặp không hiệu quả. | CPU utilization, run queue, throughput, latency. |
| CPU thấp nhưng latency cao | Thread/connection chờ I/O, lock contention hoặc dependency chậm. | Thread state, connection wait, trace span, dependency latency. |
| Queue depth tăng liên tục | Worker xử lý chậm hơn tốc độ enqueue. | Queue depth, oldest message age, enqueue/dequeue rate. |
| Connection pool cạn | Request giữ kết nối lâu hoặc pool quá nhỏ/quá tải. | Active/idle/pending connection, acquisition wait, timeout. |
| 429/503 tăng | Rate limit hoặc service overload đang từ chối request. | Rejection rate, reason, client/tenant, Retry-After. |
| Timeout và retry tăng | Request không hoàn tất trong deadline, client gửi lại. | Timeout rate, retry rate, attempts per request, dependency load. |
| Memory tăng và GC kéo dài | Nhiều request/queue giữ object, cache hoặc payload. | Heap, GC pause, allocation rate, queue memory. |
| Một tenant chiếm phần lớn tài nguyên | Thiếu fairness hoặc giới hạn theo tenant. | Traffic/concurrency/CPU theo tenant hoặc client. |

Một tín hiệu đơn lẻ không đủ để kết luận. Ví dụ CPU cao có thể là tải hợp lệ trong một đợt batch; 429 tăng có thể là kết quả đúng của rate limiting. Cần xem cùng SLI, throughput, queue age, error rate và tác động đến người dùng.

## 2. Xác định giới hạn an toàn trước khi thiết kế bảo vệ

Các cơ chế overload chỉ hiệu quả khi nhóm biết năng lực của dịch vụ và điểm bắt đầu suy giảm. Capacity test cần tìm vùng hoạt động ổn định, không chỉ tìm thông lượng cao nhất trong một thời điểm.

Hãy xác định:

- Throughput ổn định theo loại request và tỷ lệ request hỗn hợp.
- Latency p50/p95/p99 ở các mức tải.
- Giới hạn concurrency, thread pool, connection pool và queue.
- Mức sử dụng CPU, memory, I/O, network và tài nguyên phụ thuộc.
- Hành vi khi một dependency chậm hoặc không khả dụng.
- Thời gian cần để scale out và giới hạn scale tối đa.
- Headroom cần giữ cho rollout, failover và công việc nền.
- Tải tối đa có thể duy trì mà vẫn đáp ứng SLO của hành trình quan trọng.

Không đặt ngưỡng chỉ dựa trên một con số phần trăm CPU. Một service có thể đạt SLO ở CPU 85% nhưng suy giảm ở CPU 55% khi database connection pool đã bão hòa. Ngưỡng nên dựa trên thử nghiệm có kiểm soát, dữ liệu production và các nút thắt thực tế.

### 2.1. Phân loại công việc theo mức quan trọng

Trước khi từ chối traffic, cần biết công việc nào bảo vệ kết quả người dùng quan trọng và công việc nào có thể trì hoãn hoặc bỏ qua.

| Nhóm công việc | Ví dụ | Cách xử lý khi quá tải |
|---|---|---|
| Critical / user-facing core | Xác nhận thanh toán, tạo đơn hàng, xác thực giao dịch. | Giữ capacity dự phòng; ưu tiên admission trong giới hạn an toàn. |
| Important interactive | Tra cứu đơn hàng, cập nhật hồ sơ, tìm kiếm cơ bản. | Giảm mức ưu tiên hoặc giới hạn theo SLO và tải hiện tại. |
| Degradable | Gợi ý sản phẩm, cá nhân hóa, nội dung phụ. | Tắt hoặc dùng dữ liệu cache/fallback. |
| Background / batch | Báo cáo, đồng bộ không khẩn cấp, re-index. | Tạm dừng, giảm concurrency hoặc trì hoãn. |
| Best-effort / optional | Telemetry phụ trợ, cập nhật thống kê không thiết yếu. | Loại bỏ có kiểm soát nếu cần, bảo đảm không làm mất dữ liệu bắt buộc. |

Không được để client tự khai báo mức ưu tiên tùy ý. Priority phải được gán từ identity, route, product policy hoặc metadata đã xác thực để tránh một client nâng mọi request lên critical.

## 3. Admission control: quyết định có nhận công việc hay không

Admission control là cơ chế quyết định request/công việc có được phép đi vào phần xử lý tốn tài nguyên hay không. Mục tiêu là giữ concurrency và backlog trong giới hạn mà hệ thống có thể phục vụ an toàn.

Admission control có thể được thực hiện tại API gateway, ingress, service edge, worker, database client hoặc từng dependency boundary. Đặt kiểm soát càng gần điểm nhận traffic càng giúp tránh tiêu tốn tài nguyên cho request chắc chắn không thể xử lý; tuy nhiên, cần nhiều lớp khi các nút thắt khác nhau nằm ở nhiều thành phần.

### 3.1. Giới hạn concurrency

Concurrency limit giới hạn số công việc đang được xử lý đồng thời. Khi đạt giới hạn, hệ thống có thể từ chối ngay, chờ trong một hàng đợi ngắn có giới hạn hoặc trả tín hiệu để upstream giảm tốc.

Ví dụ, một service chỉ cho phép tối đa 200 request đồng thời đi vào handler thanh toán. Giới hạn này phải được xác định từ năng lực thực tế và tính đến số replica, pool dùng chung và tải từ các route khác. Nếu mỗi replica cho phép 200 request nhưng có 10 replica, tổng concurrency có thể lên đến 2.000; dependency phía sau phải chịu được mức đó.

Concurrency limit giúp bảo vệ tài nguyên khi thời gian xử lý tăng, nhưng không trực tiếp giới hạn tốc độ request theo giây. Khi request rất ngắn, concurrency 200 có thể cho throughput cao; khi request kéo dài, throughput sẽ giảm. Nên kết hợp concurrency với rate limit, deadline và queue bound khi phù hợp.

### 3.2. Queue có giới hạn

Queue hấp thụ dao động ngắn hạn giữa tốc độ đến và tốc độ xử lý. Queue không tạo thêm năng lực xử lý; nó chỉ trì hoãn công việc. Nếu queue không giới hạn, backlog có thể chiếm memory/disk, làm request hết deadline trước khi được xử lý và kéo dài thời gian phục hồi.

Khi thiết kế queue, xác định:

- Capacity tối đa theo số message, byte hoặc cả hai.
- Thời gian chờ tối đa (queue age/TTL) trước khi công việc không còn giá trị.
- Chính sách khi queue đầy: reject, shed, spill sang storage hoặc pause producer.
- Số worker/concurrency và giới hạn tài nguyên mỗi worker.
- Retry, dead-letter queue và điều kiện đưa message vào DLQ.
- Cách giữ thứ tự hoặc tính công bằng giữa tenant/priority.
- Cách xử lý message đã hết deadline hoặc bị hủy ở phía client.

Queue cần được giám sát bằng depth và tuổi message cũ nhất. Queue depth thấp nhưng oldest message age cao vẫn có thể cho thấy một số công việc bị kẹt. Nếu consumer xử lý chậm hơn producer trong thời gian dài, cần giảm đầu vào hoặc tăng capacity có kiểm soát.

### 3.3. Deadline và cancellation

Mỗi request nên có deadline phù hợp với hành trình người dùng. Deadline cần được truyền qua các service call để tránh một request tiếp tục tiêu tốn tài nguyên sau khi client đã timeout hoặc người dùng đã hủy thao tác.

Khi hết deadline:

- Không bắt đầu công việc mới nếu không còn đủ thời gian hữu ích.
- Hủy hoặc dừng phần việc có thể hủy an toàn.
- Không retry nếu deadline còn lại không đủ cho một lần thử có ý nghĩa.
- Giải phóng connection, thread, buffer và tài nguyên đã giữ.
- Với tác vụ cần hoàn tất dù client rời đi, chuyển sang workflow bền vững có trạng thái và idempotency rõ ràng.

Không phải mọi thao tác đều có thể cancel ngay; cần xác định điểm an toàn và cơ chế bù trừ cho thao tác đã ghi dữ liệu hoặc gọi dependency.

## 4. Rate limiting: giới hạn tốc độ yêu cầu

Rate limiting giới hạn số request hoặc đơn vị công việc được chấp nhận trong một khoảng thời gian. Nó có thể áp dụng theo client, API key, user, tenant, IP, route, dependency hoặc toàn dịch vụ.

Rate limit giúp bảo vệ năng lực, kiểm soát công bằng, ngăn burst quá lớn và thực thi quota sản phẩm. Tuy nhiên, rate limit không thay thế concurrency limit: request rate có thể nằm trong giới hạn nhưng request chậm vẫn làm concurrency tăng cao.

### 4.1. Các thuật toán phổ biến

| Thuật toán | Cách hoạt động | Ưu điểm | Hạn chế |
|---|---|---|---|
| Fixed window | Đếm request trong từng cửa sổ cố định, reset khi sang cửa sổ mới. | Dễ hiểu, dễ triển khai. | Có thể tạo burst ở ranh giới hai cửa sổ liên tiếp. |
| Sliding window log | Lưu timestamp request trong cửa sổ trượt. | Chính xác theo cửa sổ. | Tốn bộ nhớ/chi phí khi lưu từng request. |
| Sliding window counter | Kết hợp counter cửa sổ hiện tại và trước đó để ước lượng. | Nhẹ hơn log, giảm burst ở ranh giới. | Là phép ước lượng, phụ thuộc cách tính. |
| Token bucket | Token được nạp đều đến một mức tối đa; request tiêu thụ token. | Cho phép burst có giới hạn và kiểm soát tốc độ trung bình. | Cần chọn refill rate và bucket size phù hợp. |
| Leaky bucket / pacing | Xử lý request theo tốc độ ổn định, làm phẳng burst. | Đầu ra đều hơn. | Có thể tăng queue delay; cần giới hạn queue. |

### 4.2. Token bucket

Token bucket có hai tham số chính:

- Refill rate \(r\): số token được bổ sung mỗi giây.
- Bucket capacity \(B\): số token tối đa có thể tích lũy.

Request tiêu thụ token theo trọng số hoặc số đơn vị công việc. Nếu bucket không đủ token, request bị từ chối hoặc chờ theo policy. Với request tiêu thụ một token, giới hạn trung bình xấp xỉ \(r\) request/giây và burst tối đa được điều khiển bởi \(B\), tùy trạng thái bucket.

Ví dụ cấu hình minh họa:

```yaml
rate_limit:
  scope: tenant
  algorithm: token_bucket
  refill_rate_per_second: 80
  burst_capacity: 120
  cost_per_request:
    default: 1
    export_report: 10
  on_limit:
    action: reject
    http_status: 429
    retry_after: true
```

Đây là ví dụ cấu trúc, không phải ngưỡng mặc định. API export tiêu tốn nhiều CPU/IO hơn request đọc đơn giản nên có thể được tính cost cao hơn. Cost phải được hiệu chỉnh từ phép đo, tránh để client lợi dụng endpoint có cost khai báo thấp.

### 4.3. Scope của rate limit

Rate limit có thể được áp dụng ở nhiều cấp:

- **Global:** bảo vệ tổng năng lực của service hoặc dependency.
- **Per route:** giới hạn endpoint tốn tài nguyên cao.
- **Per tenant/customer:** bảo đảm một tenant không chiếm hết năng lực.
- **Per user/API key:** kiểm soát mức sử dụng theo danh tính.
- **Per source IP:** hữu ích ở edge nhưng không đủ để nhận diện người dùng sau NAT/proxy.
- **Per dependency:** giới hạn request đi đến database, payment provider hoặc API bên ngoài.

Khi chạy nhiều replica, limiter cục bộ có thể cho phép tổng traffic vượt ngưỡng mong muốn. Có thể dùng centralized/distributed limiter hoặc chia ngân sách theo replica. Centralized limiter có chi phí và phụ thuộc riêng; cần xác định hành vi khi limiter backend lỗi, độ trễ và tính nhất quán cần thiết.

### 4.4. Phản hồi khi vượt giới hạn

Với HTTP API, `429 Too Many Requests` thường biểu thị client vượt rate limit; `503 Service Unavailable` có thể dùng khi service tạm thời không đủ khả năng phục vụ. Có thể gửi `Retry-After` nếu biết thời điểm phù hợp để thử lại. Client cần tôn trọng tín hiệu này và dùng exponential backoff cùng jitter.

Không trả `Retry-After: 0` cho mọi trường hợp nếu điều đó khiến client retry ngay và tạo burst mới. Nếu request không nên thử lại, hãy nêu rõ hoặc dùng mã lỗi/response body theo hợp đồng API. Với gRPC hoặc message protocol, dùng status và metadata tương đương theo quy ước đã thống nhất.

## 5. Backpressure: làm chậm nguồn gửi khi downstream không theo kịp

Backpressure là tín hiệu hoặc cơ chế khiến producer giảm tốc khi consumer/downstream không thể xử lý nhanh như tốc độ đầu vào. Nó đặc biệt quan trọng trong pipeline bất đồng bộ, streaming, message broker và hệ thống reactive.

Các cách thực hiện gồm:

- Producer chỉ gửi tiếp khi consumer yêu cầu hoặc báo còn capacity.
- Giới hạn số message in-flight và kích thước batch.
- Pause/resume consumer hoặc partition khi backlog vượt ngưỡng.
- Dùng bounded queue giữa các stage và propagate tín hiệu bận về upstream.
- Điều chỉnh concurrency/prefetch theo năng lực downstream.
- Trả `429/503` hoặc tín hiệu retry có delay cho caller đồng bộ.
- Giảm tốc producer bằng quota, pacing hoặc flow control.

Backpressure hoạt động tốt khi tín hiệu được truyền xuyên suốt các tầng. Nếu một tầng nhận tín hiệu nhưng tầng trước vẫn enqueue vô hạn, backlog chỉ chuyển vị trí. Hãy kiểm tra toàn bộ pipeline từ edge đến worker và dependency.

### 5.1. Backpressure trong message processing

Giả sử producer gửi 5.000 message/giây nhưng consumer chỉ xử lý ổn định 3.000 message/giây. Backlog tăng khoảng 2.000 message mỗi giây trong điều kiện đơn giản. Nếu kéo dài 10 phút, queue có thể tăng khoảng 1,2 triệu message. Nhóm cần giảm tốc producer, tăng consumer trong giới hạn dependency hoặc áp dụng chính sách loại bỏ/ưu tiên cho message không còn giá trị.

Không nên chỉ tăng consumer concurrency nếu database phía sau đã bão hòa. Điều đó có thể làm số connection và query đồng thời tăng thêm, khiến dependency suy giảm nặng hơn. Backpressure cần đặt tại đúng nút thắt.

### 5.2. Backpressure và queue age

Queue depth cho biết số lượng công việc đang chờ; queue age cho biết công việc cũ nhất đã chờ bao lâu. Một queue có depth lớn nhưng worker xử lý nhanh có thể phục hồi sớm; queue nhỏ nhưng message cũ bị kẹt có thể vi phạm deadline. Theo dõi cả hai và đặt ngưỡng dựa trên thời gian công việc còn hữu ích.

## 6. Load shedding và graceful degradation

Load shedding là chủ động từ chối hoặc loại bỏ một phần công việc khi hệ thống tiến gần hoặc vượt giới hạn an toàn. Graceful degradation là duy trì chức năng cốt lõi bằng cách giảm hoặc tắt chức năng phụ trong điều kiện suy giảm.

Các hành động có thể gồm:

- Tắt recommendation, personalization hoặc nội dung phụ.
- Dùng cache hoặc snapshot gần nhất thay vì gọi dependency chậm.
- Giảm độ chi tiết của response hoặc bỏ enrichment không thiết yếu.
- Tạm dừng batch, export, report hoặc re-index.
- Giảm tần suất refresh hoặc polling.
- Từ chối request mới cho route tốn tài nguyên cao.
- Giữ capacity cho giao dịch cốt lõi và tenant/luồng ưu tiên.

### 6.1. Chọn việc để shed

Không nên shed request ngẫu nhiên nếu có thể xác định mức độ quan trọng. Hãy dựa trên business criticality, deadline, chi phí xử lý, trạng thái giao dịch và khả năng thử lại.

Ví dụ với thương mại điện tử:

1. Giữ xác thực, tạo đơn và xác nhận trạng thái thanh toán trong giới hạn an toàn.
2. Giảm recommendation, đánh giá sản phẩm và cá nhân hóa.
3. Trì hoãn email marketing, báo cáo và đồng bộ không khẩn cấp.
4. Từ chối sớm các truy vấn tìm kiếm/export tốn tài nguyên khi hệ thống đã bão hòa.

Một thao tác đang ở giữa transaction hoặc có side effect không thể bị bỏ ngang tùy tiện. Cần xác định điểm commit, idempotency, compensation và cách báo trạng thái không xác định cho caller.

### 6.2. Fallback phải có giới hạn

Fallback sang cache, replica hoặc provider dự phòng có thể giữ chức năng nhưng cũng có thể chuyển tải sang một dependency khác. Cần xác minh dữ liệu cache có đủ mới, fallback source có capacity và việc chuyển đổi không tạo vòng lặp retry. Nếu fallback không còn an toàn, trả lỗi rõ ràng có thể tốt hơn trả dữ liệu sai.

### 6.3. Circuit breaker không phải rate limiter

Circuit breaker ngăn gọi tiếp một dependency đang lỗi hoặc chậm bằng cách chuyển trạng thái closed/open/half-open theo policy. Nó bảo vệ caller và dependency khỏi các request chắc chắn khó thành công, nhưng không trực tiếp giới hạn tốc độ traffic đến toàn bộ service. Rate limiting giới hạn tốc độ hoặc quota; concurrency limit giới hạn số công việc đồng thời; circuit breaker bảo vệ đường gọi đến dependency. Các cơ chế có thể phối hợp.

## 7. Ưu tiên xử lý và công bằng giữa khách hàng

Khi capacity không đủ cho mọi request, hệ thống cần chính sách quyết định ai được phục vụ trước. Priority không chỉ là một con số trong header; nó cần được gắn với quyền lợi, mục tiêu dịch vụ và khả năng chống lạm dụng.

### 7.1. Priority class

Có thể định nghĩa các lớp:

| Class | Ý nghĩa | Ví dụ policy |
|---|---|---|
| P0 - Critical | Luồng thiết yếu có tác động lớn nếu thất bại. | Có reserved capacity; chỉ shed khi đạt hard safety limit. |
| P1 - High | Chức năng quan trọng nhưng có thể giảm throughput tạm thời. | Giữ quota tối thiểu, ưu tiên queue và concurrency. |
| P2 - Normal | Request tương tác thông thường. | Phục vụ theo fair share và rate limit mặc định. |
| P3 - Best effort | Tác vụ phụ hoặc nền. | Có thể trì hoãn, pause hoặc shed trước. |

Tên class và số lượng lớp tùy tổ chức. Điều quan trọng là mỗi lớp có định nghĩa nghiệp vụ, chủ sở hữu, quota/reservation và quy tắc khi quá tải.

### 7.2. Priority queue và starvation

Priority queue phục vụ công việc ưu tiên cao trước. Nếu luôn có P0 đến liên tục, P2/P3 có thể không bao giờ được xử lý (starvation). Có thể dùng weighted fair queueing, aging hoặc giới hạn tỷ lệ capacity dành cho lớp cao để giữ công bằng.

Ví dụ, phân bổ tối đa 50% capacity cho P0 khi có backlog, giữ phần còn lại cho các lớp khác; phần capacity P0 không dùng có thể được mượn theo policy. Đây chỉ là ví dụ. Tỷ lệ phải dựa trên nhu cầu và mức độ quan trọng thực tế.

### 7.3. Fairness theo tenant

Một tenant lớn có thể tạo nhiều traffic hơn các tenant khác. Nếu dùng một queue chung, tenant đó có thể chiếm worker và connection. Các cách kiểm soát:

- Per-tenant rate limit và concurrency limit.
- Weighted fair queue hoặc round-robin giữa tenant.
- Quota riêng theo tier/hợp đồng.
- Reserved capacity cho nhóm khách hàng quan trọng nếu có cơ sở.
- Giới hạn burst và queue depth theo tenant.
- Theo dõi tỷ lệ từ chối, latency và throughput riêng từng tenant.

Không nên dùng IP làm khóa fairness duy nhất vì nhiều người dùng có thể chung NAT, proxy hoặc gateway. Ưu tiên danh tính đã xác thực và tenant ID được xác minh ở server.

### 7.4. Chống giả mạo priority

Client không được tự đặt `priority=P0` nếu không có quyền. Gateway hoặc service xác định priority từ identity, subscription, route và policy đã được phê duyệt. Ghi audit khi priority thay đổi và theo dõi tỷ lệ request theo class. Cần giới hạn ai có thể sửa policy để tránh một cấu hình sai làm mất công bằng.

## 8. Kiểm soát retry và tránh khuếch đại tải

Retry có thể cải thiện khả năng chịu lỗi tạm thời nhưng khi hệ thống quá tải, retry đồng loạt có thể làm sự cố nặng hơn. Mỗi retry là một request mới tiêu thụ tài nguyên; retry ở nhiều tầng có thể nhân số lần gọi.

### 8.1. Nguyên tắc retry an toàn

- Chỉ retry lỗi được phân loại là tạm thời và có khả năng thành công khi thử lại.
- Dùng exponential backoff để tăng khoảng cách giữa các lần thử.
- Thêm jitter để tránh nhiều client retry cùng thời điểm.
- Giới hạn số lần thử và tổng retry budget.
- Tôn trọng `Retry-After` hoặc deadline từ server.
- Không retry vượt quá deadline của request gốc.
- Chỉ retry thao tác có tính idempotent hoặc có idempotency key/cơ chế chống lặp.
- Tránh retry ở nhiều tầng cùng lúc nếu không có ngân sách tổng.

### 8.2. Retry budget

Retry budget giới hạn tỷ lệ hoặc số lượng retry so với traffic gốc trong một khoảng thời gian. Khi budget cạn, request mới không retry hoặc chuyển sang fallback/fail-fast theo policy. Cơ chế này giúp retry không chiếm hết năng lực dành cho request mới.

### 8.3. Deadline propagation

Nếu API gateway có deadline 2 giây, service A dùng 1,8 giây rồi gọi service B với timeout 2 giây nữa, tổng thời gian có thể vượt deadline người dùng. Hãy truyền deadline còn lại xuống downstream, đặt timeout từng bước phù hợp và không bắt đầu retry khi không còn đủ thời gian hữu ích.

### 8.4. Retry, idempotency và side effect

Không retry mù quáng thao tác tạo đơn, thanh toán hoặc gửi tiền. Nếu request có thể đã thành công ở server nhưng response bị mất, client không biết kết quả. Cần idempotency key, deduplication hoặc truy vấn trạng thái trước khi thử lại để tránh tạo side effect trùng.

## 9. Phối hợp các cơ chế bảo vệ

Một thiết kế overload thường kết hợp nhiều cơ chế ở các lớp khác nhau. Mỗi cơ chế nên có một mục đích rõ và có giới hạn để tránh xung đột.

| Cơ chế | Bảo vệ điều gì? | Vị trí thường gặp | Tín hiệu vận hành |
|---|---|---|---|
| Rate limit | Tốc độ request/usage theo scope. | API gateway, service edge, dependency client. | Allowed/rejected rate, quota usage. |
| Concurrency limit | Số công việc đang xử lý đồng thời. | Handler, worker, pool. | Active/in-flight, pending, rejected. |
| Admission control | Chọn request được đi vào xử lý. | Edge và trước tài nguyên đắt. | Admission decision và rejection reason. |
| Bounded queue | Bộ nhớ và backlog chờ. | Worker, broker, pipeline. | Depth, oldest age, enqueue/dequeue. |
| Backpressure | Tốc độ producer so với consumer. | Streaming/message pipeline. | Pause/resume, demand, in-flight. |
| Load shedding | Tải không thiết yếu khi hệ thống quá tải. | Gateway, service, worker. | Shed count theo class/route. |
| Circuit breaker | Dependency đang lỗi/chậm. | Outbound client. | State, failure rate, half-open attempts. |
| Bulkhead | Cô lập tài nguyên giữa nhóm công việc. | Thread/connection pool, worker pool. | Pool saturation và queue riêng. |
| Graceful degradation | Chức năng cốt lõi khi phụ thuộc suy giảm. | Application/business layer. | Feature fallback state và business outcome. |
| Autoscaling | Tăng/giảm capacity khi tải thay đổi. | Platform/cluster. | Desired/ready replicas, scale latency. |

### 9.1. Bulkhead

Bulkhead tách pool hoặc quota giữa các loại công việc để một nhóm không chiếm toàn bộ tài nguyên. Ví dụ, request đến Payment Provider có pool riêng với export report. Khi provider chậm, pool thanh toán có thể bão hòa nhưng không lấy hết thread dành cho tra cứu đơn hàng.

Bulkhead không tự tăng tổng capacity; nó giới hạn phạm vi ảnh hưởng. Cần chọn kích thước pool, queue và timeout theo năng lực thực tế, đồng thời theo dõi starvation hoặc utilization thấp do phân chia quá cứng.

### 9.2. Autoscaling không thay thế overload control

Autoscaling có độ trễ và giới hạn quota/capacity. Khi burst đến nhanh hơn thời gian tạo pod/node, service vẫn có thể quá tải. Scale out cũng không giúp nếu bottleneck là database hoặc provider có quota cố định. Cần giữ overload control tại service và dependency boundary kể cả khi có autoscaling.

## 10. Ví dụ xuyên suốt: Checkout trong giờ cao điểm

Giả sử một nền tảng thương mại điện tử có Checkout API, Payment Provider, Recommendation Service và hệ thống gửi email. Trong chiến dịch khuyến mãi, traffic tăng gấp bốn lần. Payment Provider tăng latency và bắt đầu trả timeout; Recommendation Service cũng chậm.

### 10.1. Xác định chức năng cần bảo vệ

Nhóm xác định các ưu tiên:

- Giữ khả năng tạo đơn và xác định trạng thái thanh toán.
- Không tạo giao dịch trùng khi client retry.
- Recommendation và nội dung cá nhân hóa có thể tắt tạm thời.
- Email xác nhận có thể đưa vào queue bền vững để gửi sau.
- Export report và batch analytics có thể pause trong thời gian cao điểm.

### 10.2. Áp dụng các cơ chế

| Tình huống | Cơ chế | Hành vi dự kiến |
|---|---|---|
| Traffic vượt năng lực edge | Per-tenant rate limit và admission control | Từ chối sớm request vượt quota, trả 429 và Retry-After phù hợp. |
| Checkout concurrency tăng | Concurrency limit và bounded queue | Giữ số request đang xử lý trong giới hạn; queue ngắn cho burst; reject khi đầy. |
| Payment Provider chậm | Circuit breaker, timeout và bulkhead | Cô lập pool thanh toán, ngừng gọi liên tục khi provider lỗi. |
| Recommendation chậm | Graceful degradation | Trả trang không có recommendation hoặc dùng cache có giới hạn tuổi. |
| Email backlog tăng | Backpressure và queue bền vững | Giảm producer rate hoặc trì hoãn worker, theo dõi queue age. |
| P0/P1 bị cạnh tranh bởi report | Priority class và fair queue | Giữ capacity cho checkout; pause report/batch. |
| Client retry đồng loạt | Retry budget, exponential backoff và jitter | Giảm request lặp, tôn trọng deadline và idempotency key. |

### 10.3. Tiêu chí thành công

Trong thử nghiệm giờ cao điểm, nhóm không chỉ kiểm tra throughput. Cần chứng minh latency/error rate của luồng checkout trọng yếu nằm trong ngưỡng đã duyệt; request bị từ chối có phản hồi rõ; queue không tăng không giới hạn; Payment Provider không bị retry storm; recommendation có thể degraded; email backlog có thể phục hồi; và không tạo đơn/giao dịch trùng.

Nếu rate limiter phân phối theo từng replica, phải tính tổng ngưỡng toàn cụm. Nếu circuit breaker mở, cần kiểm tra trạng thái half-open không gửi quá nhiều probe đồng thời. Nếu queue email đầy, cần xác định hành động bảo toàn sự kiện nghiệp vụ thay vì âm thầm mất message.

## 11. Thiết kế tín hiệu và cảnh báo cho overload

Hệ thống cần cho biết đang tiến gần giới hạn, đã từ chối bao nhiêu công việc, loại request nào bị ảnh hưởng và dependency nào là nút thắt.

Các chỉ số hữu ích:

- Incoming request rate theo route, tenant và priority class.
- Accepted/rejected/admitted request rate và reason.
- Active concurrency, pending requests và queue wait time.
- Queue depth, oldest message age, enqueue/dequeue rate và DLQ count.
- Rate limit usage, token balance hoặc quota consumption.
- Retry attempts/request, retry budget usage và timeout rate.
- Circuit breaker state và số lần chuyển trạng thái.
- CPU, memory, GC, thread pool, connection pool, I/O và network saturation.
- Dependency latency/error/connection và quota response.
- SLI/SLO theo hành trình người dùng và tỷ lệ fallback/degraded response.
- Tải và kết quả theo tenant/customer để phát hiện mất công bằng.

Không tạo metric label có cardinality vô hạn như user ID hoặc request ID. Dùng nhóm tenant/tier/route có kiểm soát, trace/log cho điều tra chi tiết và sampling phù hợp.

### 11.1. Cảnh báo theo triệu chứng và guardrail

Một cảnh báo hữu ích có thể kích hoạt khi:

- SLO burn rate tăng nhanh hoặc latency/error của hành trình trọng yếu vượt ngưỡng.
- Queue age vượt deadline nghiệp vụ hoặc queue depth tăng liên tục.
- Rejection rate tăng đến mức ảnh hưởng khách hàng.
- Concurrency/pool saturation kéo dài và không có dấu hiệu giảm.
- Retry ratio tăng vượt budget hoặc circuit breaker mở kéo dài.
- Một tenant chiếm bất thường phần capacity hoặc tenant khác bị starvation.
- Dependency quota/throttle tăng và gây tác động đến chức năng.

Cảnh báo CPU cao đơn lẻ có thể không cần page nếu không ảnh hưởng dịch vụ. Ngược lại, SLO checkout suy giảm hoặc queue age vượt thời hạn nghiệp vụ cần được ưu tiên ngay cả khi CPU còn thấp.

## 12. Kiểm thử hành vi khi quá tải

Các cơ chế overload phải được kiểm chứng bằng tải và tình huống lỗi có kiểm soát. Chỉ đọc cấu hình rate limit hoặc circuit breaker không chứng minh chúng hoạt động đúng.

### 12.1. Các loại thử nghiệm

| Thử nghiệm | Mục đích | Điều cần quan sát |
|---|---|---|
| Load test | Xác minh tải dự kiến và vùng hoạt động ổn định. | Throughput, latency, error, saturation và SLO. |
| Stress test | Tìm giới hạn và hành vi khi vượt tải. | Admission, rejection, queue bound, degradation và recovery. |
| Spike test | Kiểm tra burst tăng đột ngột. | Token bucket, concurrency, autoscaling delay và queue. |
| Soak test | Phát hiện vấn đề tích lũy theo thời gian. | Memory, connection leak, queue growth và retry. |
| Dependency fault test | Mô phỏng downstream chậm/lỗi. | Timeout, circuit breaker, bulkhead, retry budget và fallback. |
| Fairness test | Kiểm tra một tenant không chiếm hết capacity. | Throughput/latency/rejection theo tenant và priority. |
| Recovery test | Kiểm tra sau khi tải hoặc dependency trở lại bình thường. | Queue drain rate, half-open, autoscaler cooldown và SLI recovery. |

### 12.2. Kiểm tra queue và load shedding

Tạo tải vượt tốc độ xử lý trong thời gian xác định. Xác nhận queue không vượt capacity; khi đầy, hệ thống thực hiện đúng policy; message quan trọng không bị loại bỏ ngoài ý muốn; request hết deadline không tiếp tục tiêu tốn tài nguyên; và queue drain sau khi tải giảm.

### 12.3. Kiểm tra rate limit

Thử ở dưới, bằng và trên ngưỡng. Kiểm tra burst capacity, refill, ranh giới cửa sổ nếu dùng fixed/sliding window, scope theo tenant/route và tổng giới hạn qua nhiều replica. Xác minh response code/Retry-After và hành vi client khi retry.

### 12.4. Kiểm tra priority và fairness

Tạo tải hỗn hợp giữa P0/P1/P2/P3 và nhiều tenant. Xác nhận critical workload được phục vụ theo policy, lớp thấp không bị starvation vô hạn nếu chính sách yêu cầu fairness, và một tenant không thể nâng priority bằng metadata tự khai báo.

### 12.5. Kiểm tra recovery

Sau khi giảm tải hoặc phục hồi dependency, xác nhận:

- Backlog giảm theo tốc độ dự kiến và không gây burst thứ hai.
- Circuit breaker chuyển half-open/closed theo policy, không probe quá mức.
- Autoscaler scale down có cooldown phù hợp.
- Retry không đồng loạt phát lại mọi request.
- SLI/SLO trở lại bình thường.
- Không mất hoặc xử lý trùng công việc bền vững.
- Người trực có thể xác định hệ thống đã thoát trạng thái degraded.

## 13. Quy trình ứng phó khi service bị quá tải

Runbook overload nên hướng dẫn người trực xác định nút thắt, giữ chức năng quan trọng và giảm tải theo các bước an toàn.

### Bước 1: Xác nhận tác động

Kiểm tra SLI/SLO, latency, error rate, rejected request, queue age và phạm vi tenant/route. Xác định có sự cố người dùng hay chỉ là tải cao trong ngưỡng dự kiến.

### Bước 2: Tìm nút thắt

Đối chiếu CPU/memory, thread/connection pool, queue, database, network và dependency. Dùng trace và log đã lấy mẫu để xác định request đang chờ ở đâu.

### Bước 3: Giữ tải trong giới hạn an toàn

Kích hoạt hoặc điều chỉnh admission control/rate limit theo policy đã duyệt; giới hạn concurrency; pause batch hoặc worker không quan trọng; tránh tăng retry. Không tăng ngưỡng chỉ để làm giảm số 429 nếu dependency đã bão hòa.

### Bước 4: Bảo vệ luồng quan trọng

Giữ reserved capacity cho P0/P1, bật graceful degradation đã thử, tắt feature phụ hoặc dùng fallback có giới hạn. Xác minh thay đổi không làm sai trạng thái nghiệp vụ.

### Bước 5: Kiểm soát dependency

Dùng timeout, circuit breaker, bulkhead và retry budget đúng policy. Nếu provider có quota hoặc trả `Retry-After`, tuân thủ giới hạn và phối hợp escalation.

### Bước 6: Mở rộng capacity khi có ích

Chỉ scale out khi có quota, capacity và dependency headroom. Kiểm tra autoscaling không làm tăng tải lên database hoặc provider vượt khả năng.

### Bước 7: Theo dõi phục hồi

Quan sát SLI/SLO, queue age, rejection, retry và dependency. Chỉ bỏ chế độ degraded theo từng bước khi hệ thống ổn định. Không xóa backlog bằng cách phát lại toàn bộ cùng lúc.

### Bước 8: Ghi nhận và cải tiến

Lưu timeline, quyết định, ngưỡng đã thay đổi, nhóm request bị ảnh hưởng và kết quả. Sau sự cố, cập nhật capacity model, policy, dashboard, alert và runbook.

## 14. Điều kiện nghiệm thu cho hành vi quá tải

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| LOAD-ADM-01 | Request mới được admission trong giới hạn concurrency và tài nguyên đã xác định. | Stress test, active/pending metrics và rejection reason. |
| LOAD-QUEUE-02 | Queue có capacity/TTL rõ; khi đầy, policy thực thi đúng và không tăng không giới hạn. | Queue config, saturation test, oldest age và kết quả overflow. |
| LOAD-RATE-03 | Rate limit áp dụng đúng scope, burst và refill; tổng giới hạn nhiều replica được tính đúng. | Rate-limit test, quota metrics và response 429/Retry-After. |
| LOAD-BP-04 | Producer giảm tốc hoặc nhận tín hiệu bận khi consumer/downstream không theo kịp. | Backpressure test, in-flight count, producer/consumer rate. |
| LOAD-SHED-05 | Công việc best-effort/degradable được shed trước chức năng critical theo policy. | Mixed-priority overload test và business outcome. |
| LOAD-PRIO-06 | Priority được gán từ nguồn tin cậy; fairness/starvation nằm trong tiêu chí đã duyệt. | Identity/policy review và tenant fairness test. |
| LOAD-RETRY-07 | Retry có giới hạn, backoff/jitter, deadline và idempotency phù hợp. | Fault test, attempts/request, retry budget và duplicate check. |
| LOAD-DEP-08 | Dependency chậm/lỗi không làm cạn toàn bộ tài nguyên của service. | Circuit breaker, bulkhead, timeout và dependency fault exercise. |
| LOAD-REC-09 | Service phục hồi sau khi tải giảm mà không tạo burst hoặc mất công việc quan trọng. | Recovery test, queue drain, SLI recovery và reconciliation. |
| LOAD-OBS-10 | Người trực quan sát được overload, rejection, queue age, retry và tác động theo route/priority. | Dashboard, alert test và runbook exercise. |

Ngưỡng số cần được xác định theo tải, SLO, hợp đồng và kết quả capacity test của dịch vụ. Các ví dụ trong bài không phải giá trị mặc định. Tiêu chí chỉ được đánh dấu đạt khi thử nghiệm bao phủ đúng cấu hình, môi trường và các dependency quan trọng.

## 15. Những lỗi thiết kế thường gặp

**Queue không giới hạn để tránh từ chối request.** Backlog có thể chiếm hết memory/disk và khiến công việc hết hạn trước khi xử lý. Dùng queue bound, TTL và overflow policy.

**Chỉ rate limit theo IP.** NAT/proxy có thể gom nhiều người dùng chung IP; attacker có thể đổi IP. Kết hợp identity/tenant/route và global protection.

**Chỉ giới hạn request/giây.** Request chậm vẫn có thể giữ nhiều connection/thread. Kết hợp concurrency limit và deadline.

**Tăng worker concurrency khi dependency chậm.** Điều này có thể đẩy thêm tải đến database/provider đã bão hòa. Đặt giới hạn ở dependency boundary.

**Retry ngay khi nhận 429/503.** Retry tức thì tạo burst mới. Dùng Retry-After, exponential backoff, jitter và retry budget.

**Retry thao tác không idempotent.** Có thể tạo đơn hoặc giao dịch trùng. Dùng idempotency key và kiểm tra trạng thái.

**Ưu tiên cao không có kiểm soát.** Nếu mọi request tự gán P0, priority mất ý nghĩa. Gán priority từ identity/policy đáng tin cậy.

**Priority queue gây starvation.** Công việc thấp có thể không bao giờ được xử lý. Dùng fairness, aging hoặc quota capacity.

**Fallback không có capacity.** Chuyển traffic sang cache/provider khác có thể làm nút thắt mới quá tải. Kiểm thử fallback và giới hạn nó.

**Chỉ kiểm tra khi tải tăng, không kiểm tra phục hồi.** Queue drain và retry có thể gây đợt quá tải thứ hai. Kiểm thử cả giai đoạn recovery.

## 16. Checklist thực hành trước ORR

- [ ] Đã xác định năng lực ổn định, nút thắt và headroom theo loại request.
- [ ] Đã phân loại chức năng critical, important, degradable và best-effort.
- [ ] Có admission control và concurrency limit ở các điểm cần bảo vệ.
- [ ] Queue có giới hạn theo count/bytes, TTL, queue age và overflow policy.
- [ ] Rate limit có scope, algorithm, burst/refill và xử lý nhiều replica rõ ràng.
- [ ] Client nhận tín hiệu 429/503/Retry-After và tuân thủ retry policy.
- [ ] Backpressure được truyền đủ xa để producer thực sự giảm tốc.
- [ ] Load shedding giữ chức năng cốt lõi và không làm mất side effect quan trọng.
- [ ] Priority được gán từ identity/policy tin cậy; có fairness và chống starvation.
- [ ] Retry có backoff, jitter, budget, deadline và idempotency phù hợp.
- [ ] Circuit breaker, bulkhead và timeout bảo vệ dependency.
- [ ] Autoscaling có quota/capacity và không đẩy bottleneck xuống dependency.
- [ ] Dashboard/alert cho thấy rejection, queue age, retry, concurrency và tác động SLI/SLO.
- [ ] Đã thử load, stress, spike, dependency fault, fairness và recovery trong phạm vi phù hợp.
- [ ] Runbook overload có owner, điều kiện kích hoạt, hành động, guardrail và rollback.
- [ ] Evidence ghi rõ môi trường, phiên bản, tải, thời gian, kết quả và giới hạn.

Một dịch vụ sẵn sàng trước quá tải khi nó có thể nhận biết giới hạn, giữ backlog và concurrency trong phạm vi an toàn, điều tiết traffic theo quota và mức ưu tiên, bảo vệ dependency, giảm chức năng phụ có kiểm soát và phục hồi mà không tạo thêm một đợt tải mới. Các hành vi này cần được thử nghiệm và đưa vào runbook để người trực có thể xử lý dựa trên bằng chứng thay vì điều chỉnh ngưỡng tùy tình huống.
