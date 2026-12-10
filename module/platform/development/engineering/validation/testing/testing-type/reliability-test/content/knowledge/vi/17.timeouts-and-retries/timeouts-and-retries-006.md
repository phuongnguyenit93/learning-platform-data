# Retry storm khi nhiều client cùng gặp sự cố

Retry giúp một client vượt qua lỗi tạm thời, nhưng khi nhiều client cùng gặp lỗi và cùng thử lại theo một lịch giống nhau, retry có thể làm sự cố nặng hơn. Một dependency đang quá tải nhận thêm request từ tất cả client; thời gian xử lý tăng, timeout xuất hiện nhiều hơn, rồi các client lại gửi thêm request. Vòng phản hồi này có thể biến một sự cố nhỏ thành **retry storm**: lưu lượng retry tăng đột biến, tài nguyên bị tiêu hao vào các lần gọi lặp và hệ thống khó phục hồi ngay cả sau khi nguyên nhân ban đầu đã giảm.

Retry storm thường xuất hiện khi nhiều instance khởi động cùng lúc, một dependency hoặc network path gặp gián đoạn, timeout được cấu hình giống nhau, backoff không có jitter, hoặc nhiều tầng trong chuỗi dịch vụ đều tự retry. Khi dependency phục hồi, các client có thể đồng loạt kết nối và gửi lại backlog, tạo một đợt tải thứ hai ngay đúng lúc hệ thống còn yếu.

Kiểm thử độ tin cậy cần xác minh hành vi của cả hệ thống nhiều client: retry có được phân tán theo thời gian, tổng tải retry có nằm trong ngân sách, deadline và cancellation có được tôn trọng, dependency có được bảo vệ, và lưu lượng có tăng trở lại có kiểm soát sau recovery hay không. Một test chỉ chạy một client không thể bộc lộ đầy đủ hiện tượng đồng bộ này.

## 1. Retry storm là gì?

Retry storm là tình trạng số lượng lời gọi lặp tăng mạnh do nhiều client cùng retry trong một khoảng thời gian, thường làm tăng tải lên chính dependency đang gặp vấn đề. Nó có thể xảy ra ở một dịch vụ đơn lẻ hoặc lan truyền qua nhiều tầng.

Ví dụ:

1. Một dependency xử lý chậm hoặc tạm thời không phản hồi.
2. Hàng nghìn client gửi request và chờ đến timeout gần như cùng lúc.
3. Các client bắt đầu retry sau một khoảng cố định giống nhau.
4. Dependency vừa phục hồi phải xử lý cả request mới lẫn request retry.
5. Queue, thread pool, connection pool hoặc CPU bị quá tải.
6. Latency tăng khiến nhiều request mới lại timeout.
7. Các client tiếp tục retry, làm tải tăng thêm.

Retry storm không chỉ là “có nhiều retry”. Một hệ thống có thể có tỷ lệ retry cao nhưng vẫn ổn định nếu retry được giới hạn, phân tán và dependency còn capacity. Ngược lại, một đợt retry ngắn nhưng đồng bộ có thể tạo peak lớn hơn nhiều so với tải bình thường.

### Phân biệt các hiện tượng liên quan

| Hiện tượng | Đặc điểm | Quan hệ với retry storm |
| --- | --- | --- |
| Thundering herd | Nhiều client cùng thức dậy hoặc gọi một tài nguyên tại một thời điểm | Có thể là nguồn tạo retry storm |
| Retry amplification | Một logical request tạo nhiều wire request hoặc fan-out nhiều tầng | Làm tăng tổng tải |
| Connection storm | Nhiều client cùng mở lại kết nối sau outage | Có thể xảy ra trước hoặc cùng retry storm |
| Queue buildup | Công việc đến nhanh hơn tốc độ xử lý | Có thể là hậu quả và làm timeout tăng |
| Cascading failure | Một dependency lỗi kéo theo các dịch vụ khác lỗi | Retry storm có thể khuếch đại sự lan truyền |
| Recovery surge | Lưu lượng tăng mạnh ngay khi dependency phục hồi | Có thể tạo đợt retry storm thứ hai |

## 2. Vì sao nhiều client retry cùng lúc?

Các nguyên nhân phổ biến:

- **Backoff cố định:** mọi client chờ cùng 1 giây rồi retry.
- **Không có jitter:** exponential backoff vẫn giữ cùng lịch nếu tất cả client bắt đầu cùng lúc.
- **Khởi động đồng loạt:** deployment, autoscaling hoặc restart khiến các client cùng tạo connection và request.
- **Timeout đồng nhất:** request được gửi cùng thời điểm và timeout tại cùng một mốc.
- **Sự cố diện rộng:** DNS, load balancer, database hoặc broker ảnh hưởng đồng thời nhiều instance.
- **Retry nhiều tầng:** caller, service, SDK, proxy và driver đều retry độc lập.
- **Retry không có giới hạn tổng:** mỗi request có thể thử lại lâu hơn deadline nghiệp vụ.
- **Không có retry budget:** số retry toàn cụm tăng theo số client mà không bị chặn.
- **Phục hồi cùng lúc:** khi dependency mở lại, mọi client đang chờ đều gửi request gần như đồng thời.

Số lượng client không phải yếu tố duy nhất. Một client có thể fan-out một request thành nhiều dependency calls; một service có thể nhận request từ nhiều upstream. Hãy tính cả fan-out, concurrency và retry ở từng tầng.

## 3. Vòng phản hồi khuếch đại tải

Khi dependency bị chậm, retry làm tăng số request đến trong khi năng lực xử lý có thể đang giảm. Một mô hình đơn giản:

`λ_total = λ_new + λ_retry`

Trong đó:

- `λ_new` là tốc độ request mới.
- `λ_retry` là tốc độ request được gửi lại.
- `λ_total` là tổng tốc độ request dependency phải xử lý.

Nếu tỷ lệ request lỗi hoặc timeout là `p` và mỗi request có thể được thử lại tối đa theo một chính sách, số lần gọi trung bình có thể tăng đáng kể. Trong mô hình đơn giản với một xác suất thất bại độc lập và retry không giới hạn, số lần gọi kỳ vọng tăng theo `1/(1-p)`. Thực tế, lỗi thường tương quan theo thời gian và tải, nên công thức này chỉ minh họa cơ chế khuếch đại, không phải dự báo chính xác.

Khi tải tăng làm xác suất timeout tăng, `p` không còn độc lập với số retry. Đây là vòng phản hồi dương:

`tải tăng → latency tăng → timeout tăng → retry tăng → tải tăng`

Dependency có thể rơi vào trạng thái **overload collapse**: phần lớn tài nguyên dùng để xử lý request hết hạn, retry hoặc công việc trùng lặp thay vì hoàn thành công việc hữu ích. Giảm tải retry, giới hạn concurrency và từ chối sớm có thể giúp hệ thống phục hồi nhanh hơn.

## 4. Định lượng mức khuếch đại

Không chỉ đếm số request mới. Cần so sánh logical operations với số attempts và wire requests.

Ví dụ, trong một cửa sổ một phút:

| Chỉ số | Giá trị ví dụ |
| --- | ---: |
| Logical operations từ caller | 10.000 |
| Attempts do ứng dụng tạo | 18.000 |
| Wire requests quan sát tại gateway | 22.000 |
| Request được dependency hoàn tất hợp lệ | 8.500 |
| Retry attempts | 8.000 |
| Requests bị timeout hoặc từ chối | 13.500 |

Trong ví dụ, một logical operation tạo trung bình 2,2 wire requests. Tỷ lệ này là hệ số khuếch đại quan sát được trong cửa sổ, không phải số lần retry trung bình của từng operation. Một phần wire requests vượt số attempts ứng dụng có thể đến từ retry ở SDK, proxy hoặc tầng khác.

Các tỷ lệ hữu ích:

- **Retry ratio:** retry attempts chia cho logical operations hoặc attempts, cần ghi rõ mẫu số.
- **Request amplification:** wire requests chia cho logical operations.
- **Useful completion ratio:** logical operations hoàn tất hợp lệ chia cho logical operations bắt đầu.
- **Retry success ratio:** retry attempts dẫn đến kết quả hợp lệ chia cho tổng retry attempts.
- **Wasted work ratio:** request hết hạn, duplicate hoặc bị bỏ sau khi dependency đã xử lý chia cho tổng request.

Không có một định nghĩa retry ratio duy nhất cho mọi tổ chức. Định nghĩa trong test và dashboard phải thống nhất để tránh so sánh hai metric cùng tên nhưng khác mẫu số.

## 5. Backoff và jitter để phân tán thời điểm retry

Backoff tạo khoảng nghỉ trước khi thử lại. Jitter thêm biến thiên để các client không cùng retry tại một thời điểm.

### Fixed backoff

Với fixed backoff, mọi client có thể chờ cùng khoảng, ví dụ 1 giây. Nếu chúng cùng timeout lúc 10:00:00, lần retry kế tiếp có thể tập trung gần 10:00:01. Điều này giữ nguyên nhịp đồng bộ.

### Exponential backoff

Exponential backoff tăng khoảng chờ theo số lần thất bại:

`delay_n = min(max_delay, initial_delay × multiplier^(n-1))`

Nó giảm tần suất retry khi sự cố kéo dài, nhưng nếu mọi client có cùng thời điểm bắt đầu và cùng cấu hình thì lịch vẫn có thể đồng bộ.

### Exponential backoff với jitter

Một lựa chọn phổ biến là full jitter:

`delay_n = random(0, min(max_delay, initial_delay × 2^(n-1)))`

Các thuật toán khác như equal jitter hoặc decorrelated jitter có phân bố khác. Không coi chúng tương đương; ghi rõ thuật toán, giới hạn và nguồn random đang dùng.

Jitter cần được áp dụng ở đúng tầng điều phối retry. Nếu client có jitter nhưng proxy phía trước lại retry cố định, tải vẫn có thể bị đồng bộ ở tầng proxy. Nếu tất cả client dùng cùng seed random, phân bố có thể lặp lại bất thường; test nên kiểm tra cách seed được tạo và vòng đời của random generator.

### Cách xác minh jitter

Với nhiều client, thu thập timestamp của từng attempt và xem phân bố theo thời gian:

- Số attempt trong từng bucket thời gian.
- Peak attempts/second.
- Độ lệch giữa các client.
- Phân vị khoảng chờ giữa hai attempts.
- Tỷ lệ retry vượt quá max delay.

Một test chỉ xác minh từng client chờ trong khoảng hợp lệ chưa chứng minh hệ thống đã phân tán tải. Cần đo phân bố toàn nhóm.

## 6. Retry budget giới hạn tổng tải retry

Max attempts giới hạn số lần thử của một logical operation. Retry budget giới hạn tổng retry của nhiều operation hoặc nhiều client trong một cửa sổ.

Ví dụ, chính sách có thể cho phép:

- Tối đa 2 retry cho một logical operation.
- Tổng retry không vượt 10% số request gốc trong một cửa sổ.
- Hoặc tối đa một lượng retry cố định mỗi giây cho một dependency.

Các con số này chỉ là ví dụ; budget phải dựa trên capacity và SLO thực tế.

Khi budget cạn:

- Attempt đầu có thể vẫn được phép theo chính sách.
- Không bắt đầu retry mới.
- Trả lỗi hoặc degraded result sớm theo hợp đồng.
- Ghi metric và lý do `retry_budget_exhausted`.
- Không giữ request chờ backoff nếu biết chắc không còn quyền retry.

Retry budget cần có phạm vi rõ: per process, per dependency, per tenant hay toàn cụm. Budget cục bộ trên mỗi instance có thể cộng lại thành tổng retry lớn khi số instance tăng. Nếu cần bảo vệ dependency toàn cụm, phải tính đến tổng budget của tất cả instance hoặc dùng cơ chế phân bổ quota phù hợp.

## 7. Deadline tổng và cancellation

Một logical operation phải có deadline tổng xuyên suốt chuỗi retry. Không được reset timeout đầy đủ ở mỗi attempt hoặc mỗi service hop.

Trước mỗi retry, tính thời gian còn lại:

`remaining = deadline - now`

Nếu deadline đã hết hoặc không còn đủ thời gian cho attempt có ích, dừng retry. Backoff cũng phải nằm trong ngân sách thời gian tổng.

Cancellation cần dừng:

- Backoff đang chờ.
- Attempt mới chưa gửi.
- Request đang chạy nếu transport hỗ trợ hủy.
- Công việc tiếp theo trong chuỗi fan-out.

Test nhiều client cần xác minh các client bị caller cancel không tiếp tục retry nền. Nếu caller đã bỏ request nhưng client vẫn tiếp tục gửi retry, hệ thống đang tạo tải không còn giá trị cho người dùng.

## 8. Phân loại lỗi trước khi retry

Retry storm có thể bị làm nặng bởi việc retry cả lỗi không thể tự phục hồi:

| Lỗi | Hành vi thường phù hợp |
| --- | --- |
| Timeout hoặc connection reset tạm thời | Retry có giới hạn nếu thao tác an toàn |
| HTTP 429/throttling | Tôn trọng Retry-After và budget |
| HTTP 502/503/504 | Có thể retry khi còn deadline và request an toàn |
| DNS tạm thời không phân giải | Backoff, thử lại có giới hạn |
| Authentication/authorization sai | Dừng và báo lỗi cấu hình |
| Schema/request không hợp lệ | Dừng, không retry payload không đổi |
| Business rejection | Theo hợp đồng nghiệp vụ; thường không retry ngay |
| Circuit breaker OPEN | Không gửi request đến dependency |
| Caller cancellation/deadline | Dừng retry |

Không chỉ dựa vào HTTP status. Một status có thể có ý nghĩa khác nhau theo API. Ví dụ, 409 có thể là xung đột có thể thử lại sau khi cập nhật version, hoặc là business conflict cần dừng.

## 9. Circuit breaker, load shedding và bulkhead

Các cơ chế bảo vệ nên phối hợp để hạn chế retry storm:

### Circuit breaker

Khi tỷ lệ lỗi hoặc timeout vượt ngưỡng, breaker OPEN để chặn lời gọi mới trong một khoảng. Sau đó HALF-OPEN cho phép một số probe giới hạn để kiểm tra dependency.

Với nhiều client, breaker cục bộ trên từng instance có thể mở ở các thời điểm khác nhau. Nếu tất cả chuyển HALF-OPEN cùng lúc, chúng có thể tạo một đợt probe lớn. Jitter hoặc phân bổ probe giúp tránh hiện tượng này.

### Load shedding

Khi tải vượt capacity an toàn, hệ thống từ chối sớm một phần request thay vì nhận tất cả rồi để timeout. Từ chối sớm giúp tiết kiệm thread, connection và bộ nhớ cho công việc có khả năng hoàn tất.

Load shedding cần ưu tiên theo mức quan trọng, tenant hoặc loại operation nếu sản phẩm có chính sách. Không bỏ qua hard gate về tính đúng dữ liệu.

### Bulkhead và concurrency limit

Bulkhead giới hạn tài nguyên dành cho một dependency hoặc nhóm công việc. Concurrency limit ngăn quá nhiều attempt cùng lúc. Cần giới hạn cả request gốc lẫn retry; nếu chỉ giới hạn request gốc, retry vẫn có thể chiếm hết pool.

### Queue và backpressure

Queue có thể hấp thụ burst ngắn, nhưng queue không có giới hạn sẽ biến retry storm thành backlog kéo dài. Đặt giới hạn kích thước/tuổi, chính sách overflow và tốc độ drain. Khi downstream chưa khỏe, không xả toàn bộ backlog cùng lúc.

## 10. Tầng retry và nguy cơ nhân số lần gọi

Một logical request có thể đi qua nhiều lớp:

`Caller → API service → SDK → service mesh → gateway → dependency`

Nếu mỗi lớp retry độc lập, số wire requests có thể nhân lên. Ví dụ, ba tầng mỗi tầng cho tối đa ba attempts có thể tạo đến 27 lời gọi ở trường hợp xấu nhất, tùy cách các tầng lồng nhau và lỗi quan sát được.

Kiểm thử cần kiểm kê:

- Retry policy của caller.
- Retry trong service code.
- Retry trong HTTP/gRPC SDK.
- Retry của database/broker driver.
- Retry ở proxy/service mesh/gateway.
- Retry của job scheduler hoặc message consumer.

Chọn một nơi chịu trách nhiệm chính cho retry của mỗi thao tác, hoặc định nghĩa rõ cách các tầng phối hợp. Propagate deadline và idempotency key xuyên suốt. Không để tầng dưới tiếp tục retry sau khi tầng trên đã hết deadline.

## 11. Recovery surge sau khi dependency phục hồi

Retry storm không kết thúc ngay khi dependency healthy. Hàng nghìn client có thể đang ở trạng thái backoff và cùng thức dậy. Producer có thể xả buffer, consumer có thể drain backlog, connection pool có thể mở rộng nhanh và breaker có thể cho phép probe cùng lúc.

Thiết kế recovery cần:

- Phân tán thời điểm reconnect bằng jitter.
- Giới hạn tốc độ mở connection mới.
- Giới hạn concurrency của retry và backlog drain.
- Mở breaker theo probe có kiểm soát.
- Tăng tải dần khi health và latency ổn định.
- Ưu tiên request mới hoặc công việc quan trọng theo chính sách.
- Theo dõi dependency capacity sau khi traffic quay lại.

Không tuyên bố recovery chỉ từ health check hoặc port mở. Cần xác minh request nghiệp vụ hoàn tất, queue giảm, latency trở lại vùng mục tiêu và không xuất hiện đợt timeout thứ hai.

## 12. Idempotency và tác dụng phụ khi retry đồng loạt

Retry nhiều lần có thể gây duplicate side effect nếu request đã được xử lý nhưng response bị mất. Với thao tác ghi:

- Dùng idempotency key ổn định cho cùng logical operation.
- Giữ key qua mọi attempt và tầng retry.
- Dependency phải xử lý duplicate theo hợp đồng.
- Đối soát business effect ở source of truth.
- Kết quả chưa xác định cần tra cứu trước khi tạo thao tác mới.

Một test retry storm phải đo không chỉ số wire requests mà cả số giao dịch, message hoặc side effect đã commit. Nhiều request có thể là hành vi retry hợp lệ; nhiều business effects ngoài dự kiến là lỗi correctness.

## 13. Thiết kế thử nghiệm nhiều client

Mục tiêu là tái tạo sự đồng bộ và quan sát cách hệ thống phân tán tải. Một kịch bản cần xác định:

- Số lượng client/instance và cách chúng được phân bố.
- Arrival rate, concurrency và operation mix.
- Thời điểm bắt đầu request và phân bố timeout.
- Loại lỗi dependency và thời lượng fault.
- Retry policy, backoff, jitter, max attempts và budget.
- Deadline tổng và cancellation behavior.
- Capacity giới hạn của dependency và client.
- Tiêu chí an toàn, điều kiện dừng và cách khôi phục.

Nên có ít nhất hai nhóm:

1. **Đối chứng đồng bộ:** nhiều client cùng bắt đầu, dùng lịch retry cố định hoặc cấu hình không jitter để tạo tình huống xấu có kiểm soát.
2. **Cấu hình bảo vệ:** cùng workload và fault, bật backoff/jitter, retry budget, deadline, concurrency limit và breaker theo thiết kế.

Không so sánh hai nhóm nếu tải đầu vào, topology hoặc fault duration khác nhau mà không ghi rõ. Mục tiêu là xác định cơ chế bảo vệ làm thay đổi peak retry, useful completion và recovery time ra sao.

## 14. Quy trình kiểm thử retry storm

### Chuẩn bị

1. Xác định dependency, endpoint và đường đi của request qua các tầng.
2. Ghi lại mọi retry policy và timeout ở caller, service, SDK, proxy và driver.
3. Xác định số client, replica, workload và operation mix.
4. Chọn fault profile có thể kiểm soát, ví dụ latency tăng, 503 hoặc network interruption.
5. Ghi baseline: request rate, retry rate, latency, error rate, CPU, queue và connection.
6. Đặt hard limit cho concurrency, retry rate, queue depth và thời gian fault.
7. Bật telemetry ở client, gateway và dependency.
8. Chuẩn bị idempotency key và dữ liệu đối soát cho thao tác ghi.

### Thực hiện

1. Khởi động tất cả client và xác nhận baseline ổn định.
2. Bắt đầu workload theo profile đã định.
3. Kích hoạt fault và ghi thời điểm fault có hiệu lực.
4. Quan sát timeout, disconnect và thời điểm retry đầu tiên của từng client.
5. Đo attempts/second, wire requests/second và peak concurrency.
6. Theo dõi queue, pool, CPU, memory, thread và dependency latency.
7. Áp dụng hoặc xác minh retry budget, breaker, load shedding và deadline.
8. Khôi phục dependency theo kế hoạch.
9. Quan sát reconnect và recovery surge.
10. Xác minh useful completion, backlog drain và SLI/SLO.
11. Đối soát business effects, duplicate và operation chưa xác định.
12. Lưu timeline, cấu hình, metric, log, trace và kết luận.

### Kiểm tra lặp lại

Lặp lại nhiều lần với seed hoặc profile được ghi nhận. Với jitter, thay seed để kiểm tra nhiều phân bố nhưng giữ cùng điều kiện đầu vào. So sánh peak load và phân bố retry giữa các lần chạy; không chỉ lấy trung bình vì peak mới là yếu tố thường làm dependency quá tải.

## 15. Ma trận kịch bản

| Kịch bản | Điều kiện tạo | Điều cần xác minh |
| --- | --- | --- |
| Nhiều client timeout đồng thời | Fault làm request cùng timeout | Retry không tạo peak vượt capacity an toàn |
| Fixed backoff | Tất cả client dùng cùng delay | Nhìn thấy và định lượng retry synchronization |
| Exponential không jitter | Nhiều client cùng bắt đầu | Các cụm retry vẫn đồng bộ theo chu kỳ |
| Exponential có jitter | Cùng workload, bật jitter | Retry được phân tán; peak giảm |
| Retry budget cạn | Kéo dài outage | Retry mới bị chặn theo budget |
| Deadline hết | Fault kéo dài qua caller deadline | Không có attempt sau deadline |
| Cancellation hàng loạt | Caller hủy nhiều operation | Backoff và attempt dừng; không tạo retry nền |
| Circuit breaker OPEN | Tỷ lệ lỗi vượt ngưỡng | Request bị chặn trước khi đến dependency |
| HALF-OPEN nhiều instance | Dependency vừa phục hồi | Probe được giới hạn, không tạo herd |
| Retry nhiều tầng | Bật retry ở caller và SDK/proxy | Wire request count phản ánh amplification |
| Recovery surge | Khôi phục dependency khi nhiều client đang backoff | Connection và request tăng dần có kiểm soát |
| Backlog drain | Buffer/queue tích tụ trong outage | Drain rate không làm downstream quá tải |
| Ghi có response bị mất | Dependency commit nhưng client timeout | Idempotency ngăn business effect trùng |
| Một dependency lỗi trong fan-out | Một nhánh chậm, nhánh khác khỏe | Retry không nhân tải lên các dependency khỏe |

## 16. Metric và bằng chứng cần thu thập

Theo dõi ở nhiều lớp:

**Client và logical operation**

- Logical operations started/completed/cancelled.
- Attempts và retries theo dependency/outcome.
- Wire requests quan sát tại gateway.
- Retry delay, attempt duration và overall operation duration.
- Deadline exceeded, retry exhausted và retry budget rejected.
- Số operation đang in-flight.

**Gateway và dependency**

- Request rate theo route/status/client cohort.
- Peak concurrent requests và active connections.
- Queue wait, thread pool saturation và connection pool wait.
- CPU, memory, disk, network và request queue.
- Latency p50/p95/p99, timeout và rejection.
- Useful completions so với total requests.

**Recovery**

- Thời điểm broker/dependency healthy.
- Thời điểm client trở lại READY.
- Thời điểm request nghiệp vụ đầu tiên thành công.
- Connection ramp-up và probe rate.
- Backlog size, oldest age và drain rate.
- Thời gian đến khi SLI/SLO ổn định.

Trace nên liên kết logical operation với từng attempt và wire request. Dùng operation ID trong trace/log, không dùng làm metric label có cardinality cao. Ghi retry reason, attempt number, deadline remaining và terminal outcome; không log secret hoặc payload nhạy cảm.

## 17. Tiêu chí đánh giá

Một cấu hình bảo vệ có thể được xem là đạt khi:

- Peak retry rate và peak concurrency nằm dưới giới hạn đã đặt.
- Request amplification không vượt ngưỡng được chấp nhận.
- Backoff/jitter phân tán retry thay vì tạo các cụm đồng bộ lớn.
- Retry budget chặn tải retry khi dependency không thể phục vụ.
- Deadline và cancellation ngăn request vô ích tiếp tục chạy.
- Circuit breaker/load shedding bảo vệ dependency và tài nguyên cục bộ.
- Request mới và retry được phục vụ theo chính sách ưu tiên.
- Recovery surge được ramp-up, dependency không bị quá tải lần hai.
- Backlog drain trong thời gian mục tiêu mà không làm downstream suy giảm.
- Logical operations hoàn tất đúng; không mất hoặc nhân đôi business effect.
- SLI/SLO, latency và error budget trở lại vùng mục tiêu.

FAIL nếu retry làm vượt hard capacity limit, tạo vòng lặp không giới hạn, tiếp tục sau deadline/cancel, làm mất hoặc nhân đôi dữ liệu, hoặc khiến dependency không phục hồi. INCONCLUSIVE nếu load generator, telemetry hoặc fault controller không đủ tin cậy để xác định peak và kết quả.

Không kết luận chỉ từ việc tỷ lệ retry giảm. Nếu retry bị chặn nhưng useful completion cũng về zero, hệ thống đã bảo vệ dependency nhưng chưa đáp ứng mục tiêu nghiệp vụ. Cần đánh giá đồng thời availability, correctness và recovery.

## 18. Những lỗi thiết kế và kiểm thử thường gặp

- Dùng fixed backoff cho nhiều client cùng bắt đầu.
- Cho rằng exponential backoff tự động giải quyết đồng bộ.
- Thêm jitter ở một tầng nhưng bỏ qua retry ẩn ở tầng khác.
- Đặt retry budget cục bộ rồi không tính tổng trên toàn cụm.
- Reset timeout đầy đủ cho từng attempt hoặc service hop.
- Retry lỗi permanent như credential sai hoặc schema invalid.
- Không hủy retry khi caller đã cancel.
- Không giới hạn concurrency và buffer.
- Cho tất cả client HALF-OPEN probe cùng lúc.
- Xả toàn bộ backlog ngay khi dependency healthy.
- Đếm attempts nhưng không đếm wire requests và business effects.
- Chỉ đo average retry rate mà bỏ qua peak attempts/second.
- Chỉ kiểm tra một client nên không thấy herd behavior.
- Không kiểm tra duplicate side effect sau response loss.
- Dùng cùng seed jitter cho mọi client khiến lịch retry vẫn đồng bộ.

## 19. Checklist nghiệm thu

- [ ] Đã kiểm kê retry ở caller, service, SDK, proxy, driver và scheduler.
- [ ] Logical operation, attempt, wire request và business effect được phân biệt.
- [ ] Max attempts và retry budget có phạm vi, mẫu số và cửa sổ rõ.
- [ ] Backoff có cap và jitter phù hợp.
- [ ] Phân bố retry được đo trên nhiều client, gồm peak attempts/second.
- [ ] Deadline tổng được truyền xuyên các tầng.
- [ ] Cancellation dừng backoff và attempt mới.
- [ ] Lỗi permanent không bị retry liên tục.
- [ ] Concurrency, connection, queue và buffer có giới hạn.
- [ ] Circuit breaker và load shedding bảo vệ dependency.
- [ ] HALF-OPEN probe và reconnect được phân tán.
- [ ] Recovery surge và backlog drain có ramp-up.
- [ ] Idempotency bảo vệ thao tác ghi qua nhiều attempts.
- [ ] Business effect và dữ liệu được đối soát sau outage.
- [ ] Metric/log/trace đủ để xác định amplification và nguyên nhân.
- [ ] Điều kiện dừng, rollback fault và khôi phục môi trường được xác định.

Retry chỉ giúp tăng khả năng phục hồi khi nó không tạo thêm một sự cố do chính các lần gọi lặp gây ra. Với nhiều client, cần kiểm tra phân bố thời điểm retry, tổng tải ở mọi tầng, deadline, retry budget, concurrency và hành vi sau recovery. Khi jitter làm giảm peak, budget và breaker giới hạn tải, còn idempotency bảo vệ dữ liệu, hệ thống có thể vượt qua lỗi tạm thời mà không tự khuếch đại outage thành retry storm.
