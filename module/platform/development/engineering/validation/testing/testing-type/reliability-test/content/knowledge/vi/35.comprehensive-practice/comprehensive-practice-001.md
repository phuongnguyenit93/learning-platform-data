# Đo tác động của dependency phản hồi chậm lên một API Java

## Mục tiêu và bối cảnh

Bài thực hành thuộc module VALIDATION_TESTING_TYPE_RELIABILITY_TEST — kiểm thử độ tin cậy. Mục tiêu là đo có hệ thống ảnh hưởng của một dependency phản hồi chậm tới API Java, xác định điểm suy giảm, kiểm tra hành vi timeout và retry, đánh giá khả năng cô lập lỗi, rồi xác minh hệ thống phục hồi sau khi dependency trở lại bình thường.

Một API có thể vẫn trả HTTP response trong lúc dependency chậm, nhưng thời gian phản hồi, số request đang chờ, số thread hoặc virtual thread đang hoạt động, connection pool và hàng đợi có thể tăng nhanh. Khi nhiều request cùng chờ một dependency, độ trễ có thể lan sang endpoint khác, làm cạn tài nguyên dùng chung và gây lỗi dây chuyền. Vì vậy, phép thử cần đo cả request đi qua dependency lẫn các luồng công việc không phụ thuộc vào nó.

Bài học sử dụng một API Java minh họa có endpoint tra cứu đơn hàng. API gọi một dependency inventory để lấy thông tin tồn kho. Khi inventory phản hồi chậm, nhóm kiểm thử quan sát tác động lên API, sau đó thử các cấu hình timeout, giới hạn concurrency, circuit breaker và fallback nếu nghiệp vụ cho phép.

Sau bài thực hành, người học có thể:

- Thiết lập baseline khi dependency hoạt động bình thường.
- Tạo tải có thể tái lập và tiêm độ trễ vào đúng đường gọi dependency.
- Đo latency, throughput, error rate, timeout, queueing và tài nguyên phía Java.
- Phân biệt độ trễ ở dependency với thời gian chờ ở pool, scheduler hoặc gateway.
- Kiểm tra timeout budget, retry amplification, bulkhead và circuit breaker.
- Xác định tác động lan truyền sang endpoint không phụ thuộc.
- Đánh giá SLI/SLO, điều kiện phục hồi và bằng chứng sau khi gỡ fault.

Các ngưỡng trong ví dụ là giá trị minh họa để giải thích cách thiết kế. Khi triển khai, phải thay bằng SLO, timeout budget, giới hạn tài nguyên và hợp đồng của hệ thống đang kiểm thử.

## 1. Mô hình hệ thống cần đo

Giả sử API Java cung cấp hai endpoint:

- GET /orders/{id}: lấy thông tin đơn hàng và gọi inventory-service để bổ sung trạng thái tồn kho.
- GET /health/summary: trả về dữ liệu nội bộ không cần gọi inventory-service.

Luồng xử lý của endpoint đơn hàng:

    Client
      |
      v
    API Gateway
      |
      v
    Order API (Java)
      |                 \
      |                  \--> Metrics / Logs / Traces
      v
    Inventory Client
      |
      v
    Inventory Service
      |
      v
    Inventory Database

Endpoint summary là đối chứng hữu ích: nó đi qua cùng API process nhưng không gọi inventory. Nếu endpoint này cũng chậm khi inventory bị làm chậm, có thể tài nguyên dùng chung hoặc cơ chế điều phối đã bị ảnh hưởng.

Cần ghi rõ ranh giới đo:

1. Client đo thời gian end-to-end từ lúc gửi request tới khi nhận response.
2. Gateway đo thời gian upstream và thời gian chờ kết nối.
3. Order API đo tổng thời gian handler, thời gian gọi inventory và thời gian xử lý nội bộ.
4. Inventory client đo thời gian lấy connection, thời gian chờ response và thời gian timeout.
5. Inventory service đo thời gian xử lý nội bộ nếu có quyền instrument.
6. JVM và runtime cung cấp số liệu về thread, heap, garbage collection, CPU và connection pool.

Không thể chỉ nhìn latency của inventory rồi kết luận đó là toàn bộ thời gian API bị ảnh hưởng. Một request có thể mất thêm thời gian chờ connection pool, xếp hàng trong executor hoặc retry trước khi nhận kết quả cuối.

## 2. Định nghĩa giả thuyết và phạm vi

Trước khi chạy, viết giả thuyết có thể kiểm chứng. Ví dụ:

- Khi inventory thêm 300 ms latency, p95 của GET /orders/{id} tăng nhưng endpoint summary vẫn nằm trong ngưỡng bình thường.
- Khi latency của inventory vượt timeout budget, request đơn hàng thất bại trong thời gian có giới hạn.
- Khi concurrency tới inventory bị giới hạn, tải chậm không làm cạn toàn bộ tài nguyên xử lý request của API.
- Khi circuit breaker mở, request mới không tiếp tục chờ dependency đang chậm.
- Sau khi fault được gỡ, latency và error rate trở về baseline trong thời gian phục hồi đã định.

Phân biệt giả thuyết về hiệu năng với invariant an toàn:

| Nhóm | Ví dụ cần xác minh |
|---|---|
| Performance | p95/p99 latency của API không vượt ngưỡng đã thống nhất |
| Capacity | Số request đang chờ và concurrency không tăng không giới hạn |
| Isolation | Endpoint không phụ thuộc inventory không bị suy giảm đáng kể |
| Correctness | Fallback không trả dữ liệu tồn kho sai hoặc gây hiểu nhầm |
| Recovery | Sau khi gỡ fault, circuit breaker đóng lại theo chính sách và backlog được xử lý |
| Reliability | API không crash, không rò rỉ connection và không mất khả năng phục vụ |

Phạm vi nên giới hạn vào một dependency và một nhóm endpoint trong lần thử đầu. Sau khi hiểu hành vi cơ bản, mới mở rộng sang nhiều dependency, nhiều fault kết hợp hoặc tải dài hạn.

## 3. Thiết kế baseline

Baseline là phép đo trong điều kiện dependency hoạt động bình thường. Không có baseline thì không biết độ trễ tăng thêm do fault hay vốn đã tồn tại trong hệ thống.

Ghi lại:

- Build SHA và image digest của Order API.
- Phiên bản Inventory Service.
- Topology, số replica, CPU/memory limit và network path.
- Cấu hình connection pool, timeout, retry, executor và circuit breaker.
- Phiên bản workload, seed dữ liệu và số client.
- SLI/SLO áp dụng cho endpoint.
- Metric, log và trace được bật trong lần chạy.

Chạy theo các pha:

1. Warm-up để JIT, connection pool và cache ổn định.
2. Ramp-up từ tải thấp tới tải mục tiêu.
3. Steady state đủ lâu để có số mẫu phù hợp.
4. Ramp-down để quan sát việc giải phóng tài nguyên.

Không lấy dữ liệu warm-up trộn với steady state nếu mục tiêu là so sánh độ trễ ổn định. Giữ nguyên tải, dataset, số replica và cấu hình khi chạy các kịch bản có fault.

Một bảng baseline minh họa:

| Chỉ số | Baseline ví dụ | Ghi chú |
|---|---:|---|
| Throughput | 400 request/giây | Tải ổn định đã xác nhận |
| API p50 | 35 ms | Phân vị 50 |
| API p95 | 90 ms | Phân vị 95 |
| API p99 | 160 ms | Phân vị 99 |
| Inventory p95 | 45 ms | Thời gian xử lý dependency |
| Error rate | 0,1% | Theo định nghĩa request đủ điều kiện |
| Active connections | 40 | Giá trị ổn định |
| Pending requests | Gần 0 | Không có backlog kéo dài |

Các số trên chỉ minh họa cách ghi baseline, không phải mục tiêu chung cho mọi API.

## 4. Instrumentation cho API Java

Cần có metric ở cả cấp API và cấp dependency. Dùng metric có nhãn giới hạn cardinality; không đưa order ID, user ID hoặc request ID làm label của time series. Các ID này phù hợp hơn với trace hoặc log có kiểm soát.

### 4.1. Metric cần thu thập

| Metric | Phạm vi | Mục đích |
|---|---|---|
| http_server_request_duration | API endpoint | Đo latency end-to-end tại server |
| http_server_requests_total | API endpoint/status | Đo throughput và error rate |
| dependency_client_duration | Inventory client | Đo thời gian gọi dependency |
| dependency_client_requests_total | Inventory client/result | Đếm success, timeout, connection error |
| dependency_inflight_requests | Inventory client | Đo số request đang chờ dependency |
| connection_pool_pending | HTTP client pool | Phát hiện chờ connection |
| connection_pool_active | HTTP client pool | Theo dõi mức sử dụng pool |
| executor_active_threads | Executor | Phát hiện bão hòa thread pool |
| executor_queue_depth | Executor | Theo dõi hàng đợi công việc |
| jvm_threads_live | JVM | Theo dõi thread |
| jvm_memory_used | JVM | Theo dõi heap và vùng nhớ |
| process_cpu_usage | Process | Phát hiện CPU saturation |
| jvm_gc_pause | JVM | Xác định ảnh hưởng của GC |
| circuit_breaker_state | Dependency client | Xác minh trạng thái đóng/mở |
| retry_attempts_total | Dependency client | Đo retry amplification |

Tên metric thực tế tùy thư viện instrumentation. Quan trọng là thống nhất đơn vị, loại kết quả và ranh giới thời gian.

### 4.2. Trace và correlation

Mỗi request nên có trace xuyên qua gateway, Order API và Inventory Service. Tối thiểu cần nhìn thấy:

- Span nhận request ở API.
- Span chờ hoặc lấy connection từ client pool nếu thư viện hỗ trợ.
- Span gọi inventory.
- Span retry nếu có.
- Span fallback hoặc circuit breaker short-circuit.
- Span ghi response.

Trace giúp phân biệt request chậm do dependency xử lý lâu với request chậm do API chờ connection hoặc retry nhiều lần. Cần sampling đủ để quan sát các request lỗi và chậm; nếu chỉ lấy mẫu ngẫu nhiên rất thấp, có thể bỏ sót chính nhóm request cần điều tra.

Không ghi secret, authorization header hoặc dữ liệu cá nhân vào span attribute. Dùng request ID ngẫu nhiên hoặc correlation ID đã được kiểm soát.

### 4.3. Ví dụ đo thời gian gọi dependency

Đo thời gian gọi dependency ở một lớp client tập trung giúp các endpoint có cùng cách ghi metric. Pseudocode Java:

    long started = System.nanoTime();
    String outcome = "success";
    try {
        return inventoryClient.fetch(orderId);
    } catch (TimeoutException ex) {
        outcome = "timeout";
        throw ex;
    } catch (Exception ex) {
        outcome = "error";
        throw ex;
    } finally {
        long elapsedNanos = System.nanoTime() - started;
        dependencyTimer.record(elapsedNanos, outcome);
    }

Đây là minh họa về cách đo elapsed time bằng monotonic clock. Trong ứng dụng thực tế, nên dùng Micrometer hoặc instrumentation của HTTP client để tránh tự xây metrics không đồng nhất. Không dùng wall clock để đo duration vì đồng hồ hệ thống có thể được điều chỉnh.

## 5. Tạo workload có thể tái lập

Workload phải phản ánh đặc điểm sử dụng thực tế:

- Tỷ lệ request gọi inventory và request không gọi inventory.
- Số client đồng thời hoặc arrival rate.
- Phân bố order ID, cache hit/miss và kích thước payload.
- Thời gian warm-up, ramp-up, steady state và ramp-down.
- Timeout của client kiểm thử.
- Retry ở phía client tạo tải hay không.
- Seed dữ liệu và phiên bản workload.

Một workload mẫu:

| Pha | Thời lượng | Arrival rate | Mục tiêu |
|---|---:|---:|---|
| Warm-up | 3 phút | 50 req/s | Ổn định JVM và pool |
| Ramp-up | 5 phút | 50 → 400 req/s | Tăng tải có kiểm soát |
| Baseline | 10 phút | 400 req/s | Ghi baseline |
| Fault | 8 phút | 400 req/s | Đo tác động latency |
| Recovery | 10 phút | 400 req/s | Đo phục hồi khi gỡ fault |
| Ramp-down | 2 phút | Giảm dần | Quan sát giải phóng tài nguyên |

Trong lần đầu, dùng tải ổn định để cô lập tác động của độ trễ. Sau đó mới thử burst, spike hoặc soak. Nếu tăng tải đồng thời với tăng latency, sẽ khó xác định nguyên nhân của suy giảm.

Cần có endpoint đối chứng không gọi inventory. Đo endpoint này ở cùng thời điểm và cùng process để nhận biết tác động lan truyền do thread, CPU, heap, pool hoặc gateway dùng chung.

## 6. Tiêm độ trễ vào đúng dependency

Có thể tạo độ trễ ở nhiều lớp:

- Fault proxy giữa Order API và Inventory Service.
- Network emulation ở môi trường test.
- Stub service có thể cấu hình response delay.
- Test double tại lớp client nếu chỉ cần kiểm tra logic xử lý.

Đối với bài đo độ tin cậy end-to-end, fault proxy hoặc môi trường network test thường thể hiện tốt hơn độ trễ thực trên đường giao tiếp. Stub trong tiến trình hữu ích cho unit/integration test nhưng không đo được đầy đủ tác động của network, connection pool và giao thức.

Một fault scenario nên khai báo:

| Thuộc tính | Giá trị ví dụ |
|---|---|
| Target | Link Order API → Inventory Service |
| Fault | Fixed latency |
| Delay | 300 ms |
| Jitter | 50 ms |
| Packet loss | 0% ở kịch bản chỉ đo latency |
| Trigger | Sau khi baseline đạt steady state |
| Duration | 8 phút |
| Recovery | Gỡ latency và xác minh metric trở lại |
| Safety limit | Dừng nếu error rate hoặc tài nguyên vượt ngưỡng |

Chạy từng mức độ trễ riêng, ví dụ 100 ms, 300 ms, 700 ms và 1.500 ms, với các giá trị phù hợp với timeout budget của dịch vụ. Không bắt đầu bằng nhiều loại lỗi cùng lúc.

Nếu fault proxy có thể áp dụng latency theo chiều đi và chiều về, ghi rõ hướng tác động. Nếu không, kết quả cần ghi giới hạn đó. Đảm bảo fault chỉ áp dụng cho môi trường kiểm thử và có bước heal tự động khi run kết thúc hoặc bị hủy.

## 7. Ma trận kịch bản

| Kịch bản | Cấu hình fault | Câu hỏi cần trả lời |
|---|---|---|
| Baseline | Không fault | API và dependency có ổn định trước thử nghiệm không? |
| Latency nhẹ | Thêm 100 ms | p95 API tăng bao nhiêu? |
| Latency vừa | Thêm 300 ms | Concurrency và pool thay đổi thế nào? |
| Latency gần timeout | Độ trễ sát timeout budget | Request timeout, retry và error rate ra sao? |
| Latency vượt timeout | Độ trễ cao hơn timeout | API kết thúc request đúng hạn không? |
| Latency có jitter | Delay thay đổi theo phân bố | p99 và tail latency có tăng mạnh không? |
| Dependency chậm kéo dài | Giữ delay trong nhiều phút | Thread, pool, heap và queue có tích lũy không? |
| Recovery | Gỡ fault khi tải còn giữ nguyên | Metric trở lại baseline trong bao lâu? |
| Endpoint đối chứng | Cùng tải nhưng không gọi inventory | Suy giảm có lan sang đường xử lý độc lập không? |
| Burst kết hợp latency | Tăng tải trong lúc dependency chậm | Hệ thống có giới hạn tải và bảo vệ tài nguyên không? |

Mỗi kịch bản nên chạy lặp lại đủ số lần để đánh giá biến thiên. Giữ nguyên build, topology, dataset và cấu hình khi so sánh một biến. Ghi run ID, config digest và fault timeline.

## 8. Phân tích timeout budget

Timeout phải được thiết kế từ deadline của request đầu cuối. Nếu API có deadline 800 ms, không thể cho phép một lần gọi dependency chờ 1.500 ms rồi mới trả response.

Ví dụ ngân sách minh họa:

| Thành phần | Budget |
|---|---:|
| Gateway và network đầu vào | 50 ms |
| Xử lý nội bộ Order API | 100 ms |
| Inventory call | 500 ms |
| Tổng thời gian dự phòng | 150 ms |
| Deadline end-to-end | 800 ms |

Đây là budget minh họa. Thực tế phải tính tới network, serialization, queueing, retry và các bước xử lý song song hoặc tuần tự. Timeout của dependency phải nhỏ hơn deadline còn lại của request, và timeout lồng nhau cần truyền deadline hoặc remaining budget để tránh mỗi lớp bắt đầu một bộ đếm độc lập.

Các câu hỏi khi kiểm thử:

- Timeout bắt đầu lúc lấy connection hay lúc gửi request?
- Có thời gian chờ pool trước khi gửi không?
- Timeout bao gồm response body hay chỉ tới header?
- Client có áp dụng timeout riêng cho connect, read và toàn request không?
- Khi caller đã hết deadline, công việc ở dependency có được hủy không?
- Retry có tiếp tục sau khi caller đã hết deadline không?

Một timeout ở client không nhất thiết dừng xử lý phía server. Request có thể vẫn chạy và giữ tài nguyên ở dependency. Trace và metric ở hai phía giúp phát hiện request bị bỏ rơi nhưng vẫn tiếp tục thực thi.

## 9. Retry và khuếch đại tải

Retry có thể giúp vượt qua lỗi tạm thời, nhưng khi dependency đã chậm, retry làm tăng số request và có thể kéo dài sự cố.

Giả sử mỗi request được retry tối đa hai lần sau lần thử đầu. Khi dependency chậm, một request logic có thể tạo tối đa ba request vật lý. Nếu client và API gateway cùng retry, số lần gọi có thể nhân lên nhiều hơn.

Ví dụ, với hai lớp mỗi lớp cho phép tối đa ba lần thử, một thao tác có thể dẫn tới tối đa chín lần gọi tới dependency nếu chính sách được lồng mà không có giới hạn chung.

Cần đo:

- Logical requests và physical dependency attempts.
- Retry rate và số lần thử trung bình.
- Số retry sau timeout.
- Retry có dùng exponential backoff và jitter không.
- Có giới hạn tổng deadline xuyên suốt các lần thử không.
- Có retry cho lỗi không retryable hoặc thao tác không idempotent không.

Không retry một thao tác ghi nếu chưa có idempotency key hoặc cơ chế đảm bảo không tạo side effect trùng. Với lỗi latency, retry ngay lập tức thường làm tăng áp lực lên dependency đang quá tải. Một chính sách tốt cần giới hạn số lần, backoff, jitter và tổng deadline.

## 10. Bulkhead và giới hạn concurrency

Bulkhead cô lập tài nguyên dành cho một dependency để nó không chiếm toàn bộ khả năng xử lý của API. Có thể giới hạn số request đồng thời tới inventory bằng semaphore, thread pool riêng hoặc connection pool riêng tùy kiến trúc.

Khi dependency chậm:

- Số request in-flight tới inventory tăng tới giới hạn.
- Request vượt giới hạn có thể bị từ chối nhanh hoặc đi qua fallback.
- Endpoint không phụ thuộc inventory vẫn có tài nguyên để xử lý.
- Hàng đợi phải có giới hạn; queue không giới hạn chỉ trì hoãn thời điểm cạn tài nguyên.

Khi kiểm thử, thay đổi một tham số bulkhead mỗi lần và đo trade-off giữa throughput, rejection rate, latency và tài nguyên. Giới hạn quá thấp có thể làm giảm throughput bình thường; giới hạn quá cao có thể không bảo vệ được hệ thống khi dependency treo.

Nếu dùng thread pool riêng, cần đo active threads, queue depth, rejected tasks và thời gian chờ. Nếu dùng virtual threads, vẫn cần giới hạn concurrency và connection tới dependency; virtual threads không làm dependency xử lý nhanh hơn và không loại bỏ giới hạn socket, pool hoặc downstream capacity.

## 11. Circuit breaker và fallback

Circuit breaker ngăn tiếp tục gửi request tới dependency đang liên tục thất bại hoặc quá chậm theo chính sách đã định. Các trạng thái thường gồm:

- CLOSED: request được phép đi qua và thống kê kết quả.
- OPEN: request mới bị short-circuit trong thời gian chờ.
- HALF_OPEN: cho phép một số request thử để xác định dependency đã hồi phục.

Trong bài thử, cần xác minh:

1. Ngưỡng lỗi hoặc slow-call threshold được tính đúng.
2. Breaker chuyển sang OPEN theo cấu hình.
3. Request khi OPEN không tiếp tục chờ inventory.
4. Sau thời gian chờ, HALF_OPEN chỉ cho phép số probe giới hạn.
5. Dependency đã khỏe thì breaker trở lại CLOSED.
6. Nếu probe thất bại, breaker trở lại OPEN theo chính sách.
7. Endpoint độc lập vẫn phục vụ bình thường.

Fallback chỉ hợp lệ khi nghiệp vụ định nghĩa rõ. Ví dụ, API có thể trả dữ liệu đơn hàng mà không có trạng thái tồn kho mới, kèm trạng thái “inventory unavailable”. Không được biến lỗi dependency thành một câu trả lời thành công giả khiến client tin rằng tồn kho đã được xác minh.

Fallback phải được đo riêng: tỷ lệ fallback, độ cũ dữ liệu, nguồn cache, và các thao tác bị từ chối vì thiếu dữ liệu bắt buộc. Nếu fallback đọc cache, kiểm tra stale data và chính sách thời gian tối đa cho phép.

## 12. Ví dụ cấu trúc client Java

Ví dụ dưới đây minh họa cách tổ chức một adapter dependency. API thực tế có thể dùng Spring RestClient, WebClient, Java HttpClient hoặc thư viện khác. Cần cấu hình timeout và pool tại HTTP client, sau đó áp dụng giới hạn concurrency/circuit breaker ở lớp phù hợp.

    public final class InventoryGateway {
        private final InventoryHttpClient client;
        private final Semaphore permits;
        private final Duration timeout;

        public InventoryGateway(
                InventoryHttpClient client,
                int maxConcurrentCalls,
                Duration timeout) {
            this.client = client;
            this.permits = new Semaphore(maxConcurrentCalls);
            this.timeout = timeout;
        }

        public InventoryResult lookup(String sku) {
            boolean acquired = permits.tryAcquire();
            if (!acquired) {
                throw new DependencyCapacityException("inventory bulkhead full");
            }

            try {
                return client.lookup(sku, timeout);
            } finally {
                permits.release();
            }
        }
    }

Đây là pseudocode rút gọn. Trong ứng dụng thực tế, cần đảm bảo timeout thực sự được áp dụng ở transport layer và permit được giữ tới khi request kết thúc hoặc bị hủy. Nếu client trả về future hoặc publisher bất đồng bộ, không được release permit ngay sau khi khởi tạo request; phải release khi completion, error hoặc cancellation.

Cũng cần phân biệt timeout của HTTP client với timeout của semaphore acquisition. Nếu chờ permit không có giới hạn, request vẫn có thể bị treo trước khi gọi dependency. Có thể dùng tryAcquire với timeout ngắn hoặc từ chối ngay tùy chính sách.

## 13. Đánh giá tác động và đọc kết quả

Với mỗi run, so sánh baseline, fault và recovery theo cùng cửa sổ đo.

| Chỉ số | Baseline | Khi fault | Sau recovery |
|---|---:|---:|---:|
| API p50/p95/p99 | Đo | Đo | Đo |
| Inventory p50/p95/p99 | Đo | Đo | Đo |
| API throughput | Đo | Đo | Đo |
| API error rate | Đo | Đo | Đo |
| Dependency timeout rate | Đo | Đo | Đo |
| Retry attempts/request | Đo | Đo | Đo |
| In-flight dependency calls | Đo | Đo | Đo |
| Pool pending/active | Đo | Đo | Đo |
| Executor queue/rejections | Đo | Đo | Đo |
| CPU/heap/GC | Đo | Đo | Đo |
| Circuit breaker state | Đo | Đo | Đo |
| Endpoint đối chứng p95 | Đo | Đo | Đo |

Các câu hỏi phân tích:

- API p95 tăng gần bằng độ trễ thêm vào dependency hay tăng nhiều hơn do queueing?
- p99 có tăng nhanh hơn p95 không, cho thấy tail latency hoặc retry?
- Throughput có giảm trong khi in-flight request tăng không?
- Pool pending có tăng dù dependency service time chưa quá cao không?
- Endpoint đối chứng có bị ảnh hưởng bởi thread pool, CPU hoặc connection pool dùng chung không?
- Error rate tăng do timeout, bulkhead rejection, circuit breaker hay lỗi nội bộ?
- Sau khi gỡ fault, queue và in-flight request có giảm về baseline không?
- Có request nào tiếp tục chạy sau khi caller đã timeout không?

Nếu latency API tăng nhiều hơn latency dependency, hãy điều tra thời gian chờ trước khi gửi, queueing, retry, serialization và gateway. Nếu endpoint đối chứng cũng chậm, đó là dấu hiệu dependency chậm đang tiêu thụ tài nguyên dùng chung hoặc gây áp lực lên runtime.

## 14. SLI/SLO cho bài thực hành

Chọn SLI theo hành vi mà người dùng hoặc hệ thống phụ thuộc thực sự cảm nhận:

- Availability của endpoint theo định nghĩa request đủ điều kiện.
- Latency p95/p99 theo cửa sổ thời gian.
- Tỷ lệ timeout của dependency.
- Tỷ lệ request bị bulkhead reject hoặc circuit breaker short-circuit.
- Tỷ lệ fallback và tỷ lệ response có dữ liệu stale.
- Thời gian phục hồi sau khi gỡ fault.

Ví dụ mục tiêu minh họa:

- p95 của endpoint đơn hàng không vượt 500 ms trong kịch bản latency 300 ms nếu hợp đồng dịch vụ cho phép.
- Endpoint summary không tăng p95 quá ngưỡng biến động đã định.
- Request kết thúc trong deadline đã cấu hình.
- Không có queue tăng không giới hạn.
- Sau khi gỡ fault, các SLI bắt buộc trở lại baseline trong 2 phút.

Không sao chép các ngưỡng ví dụ vào production. SLO phải xuất phát từ nhu cầu nghiệp vụ và ngân sách latency thực tế. Đánh giá từng assertion riêng; một endpoint có thể giữ availability nhưng vi phạm latency SLO.

## 15. Xác minh phục hồi và RTO

Thời điểm gỡ fault không đồng nghĩa với thời điểm hệ thống đã phục hồi. Cần định nghĩa recovery completion rõ ràng, chẳng hạn:

- Inventory p95 trở lại dải baseline.
- API p95/p99 và error rate trở lại SLO.
- Circuit breaker chuyển về CLOSED theo chính sách.
- In-flight request và queue depth trở lại mức ổn định.
- Connection pool không còn pending bất thường.
- Endpoint đối chứng tiếp tục đáp ứng SLO.
- Không còn retry storm hoặc request bị bỏ rơi.

Đo các mốc:

1. T_fault_start: fault được áp dụng.
2. T_degradation: SLI đầu tiên vượt ngưỡng.
3. T_fault_end: fault được gỡ.
4. T_dependency_recovered: dependency trở lại trạng thái bình thường.
5. T_api_recovered: API đáp ứng tiêu chí phục hồi.
6. T_stable: các chỉ số giữ trong dải ổn định qua cửa sổ xác nhận.

Có thể tính thời gian phục hồi từ T_fault_end tới T_stable nếu đó là định nghĩa vận hành đã thống nhất. Nếu RTO được tính từ lúc sự cố bắt đầu, cần dùng mốc bắt đầu tương ứng. Không đổi định nghĩa sau khi đã xem kết quả.

## 16. Chạy dài hạn và biến thể nâng cao

Sau khi hoàn thành kịch bản latency đơn, mở rộng thử nghiệm:

- Giữ latency trong thời gian dài để phát hiện connection leak hoặc tích lũy backlog.
- Tạo jitter để mô phỏng mạng biến động.
- Tăng tải trong lúc dependency chậm.
- Restart một replica của API khi dependency đang chậm.
- Cho dependency phục hồi từng phần, không chuyển ngay từ chậm sang bình thường.
- Thử nhiều endpoint dùng chung dependency.
- Thử một endpoint có fallback và một endpoint bắt buộc phải có dữ liệu dependency.
- Lặp lại qua nhiều chu kỳ fault/recovery để kiểm tra circuit breaker và pool reset.

Mỗi lần chạy dài hạn phải theo dõi CPU, heap, GC, thread, socket, pool, queue và số request đang chờ. Khi có invariant bị vi phạm hoặc tài nguyên vượt giới hạn an toàn, dừng fault, lưu trạng thái và giữ bằng chứng để điều tra.

Không tăng độ phức tạp của fault scenario trước khi có baseline đáng tin cậy. Khi thêm biến mới, giữ lại các tham số khác để kết quả có thể giải thích.

## 17. Lỗi thường gặp

- Chỉ đo thời gian của dependency mà không đo end-to-end API.
- Chỉ đo p50, bỏ qua p95/p99 và tail latency.
- Dùng tải khác nhau giữa baseline và fault.
- Không có endpoint đối chứng để phát hiện tác động lan truyền.
- Tiêm latency vào sai đường giao tiếp.
- Không ghi rõ delay theo một chiều hay hai chiều.
- Đặt timeout dài hơn deadline của request.
- Retry không giới hạn hoặc retry ở nhiều lớp mà không có ngân sách chung.
- Cho phép queue không giới hạn khi dependency chậm.
- Dùng circuit breaker nhưng không kiểm tra trạng thái và quá trình half-open.
- Trả fallback như thể dữ liệu dependency đã được xác minh.
- Release bulkhead permit trước khi request bất đồng bộ thực sự hoàn tất.
- Chỉ đo trạng thái breaker mà không đo request short-circuit và tỷ lệ lỗi.
- Kết thúc test ngay khi gỡ fault mà không đợi các chỉ số ổn định.
- Không lưu config digest, fault timeline và build SHA.
- Dùng một run duy nhất để kết luận về phân vị tail latency.
- Không cleanup fault khi runner bị hủy hoặc gặp lỗi.

## 18. Checklist thực hiện

**Trước khi chạy**

- [ ] Xác định API, dependency và endpoint đối chứng.
- [ ] Ghi build, topology, cấu hình client và SLO.
- [ ] Chọn workload, dataset, seed và số lần lặp.
- [ ] Xác định metric, trace, log và correlation ID.
- [ ] Xác định fault target, latency, jitter, duration và heal.
- [ ] Xác định timeout budget, retry, bulkhead và circuit breaker.
- [ ] Đặt safety limit và kill switch.

**Trong khi chạy**

- [ ] Warm-up và xác nhận baseline ổn định.
- [ ] Giữ tải như nhau khi áp dụng fault.
- [ ] Xác nhận fault tác động đúng dependency.
- [ ] Ghi latency, throughput, errors, pool, queue và JVM.
- [ ] Theo dõi endpoint đối chứng.
- [ ] Kiểm tra timeout, retry và fallback.
- [ ] Ghi lại thời điểm fault, degradation và recovery.

**Sau khi chạy**

- [ ] Gỡ fault và xác minh cleanup.
- [ ] Đợi các SLI ổn định trong cửa sổ xác nhận.
- [ ] So sánh baseline, fault và recovery.
- [ ] Kiểm tra request còn chạy sau timeout.
- [ ] Xác minh queue, pool, thread và breaker trở lại bình thường.
- [ ] Tính thời gian phục hồi theo định nghĩa RTO.
- [ ] Lưu log, metric, trace, run ID và config digest.

## 19. Mẫu báo cáo kết quả

| Trường | Nội dung |
|---|---|
| Test ID / Run ID | Mã định danh lần chạy |
| Service build | Commit SHA và image digest |
| Dependency | Tên, phiên bản và topology |
| Endpoint | Endpoint chịu fault và endpoint đối chứng |
| Workload | Arrival rate, mix, seed, warm-up và thời lượng |
| Baseline | Latency, throughput, error rate và tài nguyên |
| Fault | Target, delay, jitter, duration, trigger và heal |
| Client policy | Timeout, retry, pool, bulkhead và breaker |
| Fault result | API/dependency p50, p95, p99, errors và in-flight |
| Resource impact | CPU, heap, GC, thread, queue và connection pool |
| Isolation | Mức ảnh hưởng tới endpoint đối chứng |
| Recovery | T_fault_end, T_dependency_recovered, T_api_recovered, T_stable |
| SLO/RTO | Assertion, ngưỡng, kết quả và cách tính |
| Evidence | Dashboard, trace, logs, fault controller output |
| Conclusion | PASS/FAIL/INVALID theo từng assertion |
| Follow-up | Thay đổi cấu hình hoặc thử nghiệm cần tiếp tục |

Một run phải được đánh dấu INVALID nếu không chứng minh được fault đã áp dụng đúng target, workload baseline không ổn định, telemetry thiếu nghiêm trọng hoặc cleanup không xác nhận được. FAIL nghĩa là phép thử hợp lệ nhưng hệ thống không đạt một hay nhiều assertion.

## Kết luận

Đo tác động của dependency phản hồi chậm cần quan sát toàn bộ đường đi của request và các tài nguyên dùng chung trong API Java. Baseline, workload tái lập, fault injection có kiểm soát và instrumentation ở API, HTTP client, dependency cùng JVM giúp xác định độ trễ đến từ đâu và lan truyền như thế nào.

Timeout budget, retry có giới hạn, bulkhead, circuit breaker và fallback có thể giảm tác động, nhưng phải được kiểm chứng bằng dữ liệu. Bài thử chỉ hoàn tất khi fault đã được gỡ, SLI trở lại mục tiêu, queue và pool ổn định, endpoint đối chứng được bảo vệ và thời gian phục hồi được đo theo định nghĩa rõ ràng. Báo cáo cần giữ run ID, build/config version, fault timeline, metric, trace và bằng chứng cleanup để kết quả có thể tái lập và đối chiếu trong các lần kiểm thử tiếp theo.
