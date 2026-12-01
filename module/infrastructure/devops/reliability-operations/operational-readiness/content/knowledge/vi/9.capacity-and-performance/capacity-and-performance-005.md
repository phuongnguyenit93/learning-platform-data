# Xác định điểm nghẽn và giới hạn năng lực của từng thành phần

Một dịch vụ có thể hoạt động tốt khi tải thấp nhưng trở nên chậm, từ chối request hoặc mất ổn định khi lưu lượng tăng. Nguyên nhân không nhất thiết nằm ở thành phần nhận request đầu tiên. API có thể còn CPU, trong khi database đã cạn connection; worker có thể chạy khỏe nhưng queue tăng liên tục; ứng dụng có thể xử lý nhanh nhưng bị giới hạn bởi quota của nhà cung cấp bên ngoài. Vì vậy, đánh giá năng lực phải lần theo toàn bộ đường đi của công việc và tìm ra thành phần giới hạn tốc độ của cả hành trình.

Trong Operational Readiness Review (ORR), nhóm cần chứng minh dịch vụ có thể phục vụ tải dự kiến với độ trễ và tỷ lệ lỗi chấp nhận được, vẫn còn dư địa khi tải tăng hoặc một phần năng lực bị mất, và có thể phát hiện trước khi hệ thống bão hòa. Bản đánh giá cần chỉ ra giới hạn của từng thành phần, điều kiện đo, điểm nghẽn hiện tại, biện pháp xử lý và owner theo dõi.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, năng lực và hiệu năng được xem xét gắn với hành trình người dùng, SLI/SLO, phụ thuộc, cảnh báo và khả năng ứng phó. Mục tiêu không phải đạt một con số request/second cao nhất trong một bài test riêng lẻ, mà là xác định mức tải dịch vụ có thể duy trì một cách ổn định trong điều kiện production đã định nghĩa.

## 1. Phân biệt tải, năng lực và điểm nghẽn

Ba khái niệm cần được dùng nhất quán:

- **Tải (workload/load):** lượng công việc hệ thống phải xử lý trong một khoảng thời gian, cùng đặc điểm của công việc đó. Tải có thể được mô tả bằng request/second, giao dịch/giây, message/giây, người dùng đồng thời, kích thước dữ liệu hoặc tỷ lệ đọc/ghi.
- **Năng lực (capacity):** lượng công việc một thành phần hoặc toàn dịch vụ có thể xử lý trong những điều kiện xác định mà vẫn đáp ứng các mục tiêu chất lượng.
- **Điểm nghẽn (bottleneck):** thành phần hoặc giới hạn làm giảm năng lực đầu cuối, khiến các phần khác phải chờ, tăng backlog, tăng độ trễ hoặc từ chối công việc.

Năng lực không phải một hằng số độc lập với điều kiện. Nó thay đổi theo kích thước request, tỷ lệ đọc/ghi, độ phức tạp truy vấn, cache hit ratio, số replica, cấu hình connection pool, vùng triển khai, quota và mục tiêu latency. Khi báo cáo “dịch vụ chịu được 1.000 request/giây”, phải nêu rõ request nào, trong bao lâu, ở cấu hình nào, với độ trễ và tỷ lệ lỗi ra sao.

**Throughput** là lượng công việc hoàn thành trong một đơn vị thời gian. **Latency** là thời gian từ lúc công việc bắt đầu đến khi có kết quả. **Concurrency** là số công việc đang được xử lý hoặc chờ xử lý đồng thời. Một hệ thống có throughput cao nhưng latency quá lớn vẫn có thể không đáp ứng trải nghiệm người dùng.

Điểm nghẽn thường xuất hiện ở một trong các dạng:

- Tài nguyên đã bão hòa: CPU, bộ nhớ, disk I/O, network hoặc connection.
- Giới hạn đồng thời: thread pool, worker pool, connection pool, semaphore hoặc số request đang xử lý.
- Hàng đợi tích tụ: message broker, task queue, executor queue hoặc hàng đợi nội bộ.
- Giới hạn dịch vụ: quota, rate limit, số connection tối đa hoặc giới hạn của nhà cung cấp.
- Đường đi tuần tự: một bước xử lý lâu hoặc phụ thuộc bắt buộc nằm trên critical path.
- Tranh chấp: lock, hot key, partition lệch tải, truy vấn cạnh tranh hoặc contention trên tài nguyên dùng chung.

## 2. Bắt đầu từ hành trình và mô hình tải

Không bắt đầu bằng cách tăng CPU hoặc số pod. Trước tiên cần hiểu công việc thực tế mà hệ thống phải xử lý.

### Mô tả workload

Với từng hành trình hoặc chức năng trọng yếu, ghi:

| Thuộc tính | Câu hỏi | Ví dụ |
|---|---|---|
| Tốc độ đến | Có bao nhiêu request hoặc giao dịch trong một giây/phút? | 300 lần tạo đơn/giây ở giờ cao điểm |
| Burst | Lưu lượng tăng đột ngột đến mức nào và kéo dài bao lâu? | Lưu lượng tăng gấp 3 trong 2 phút |
| Concurrency | Có bao nhiêu request, session hoặc job đồng thời? | 1.200 request đang xử lý |
| Kích thước | Request, response, message hoặc file trung bình và lớn nhất bao nhiêu? | Payload trung bình 20 KB, phân vị cao 200 KB |
| Cơ cấu công việc | Tỷ lệ đọc/ghi, loại endpoint và độ phức tạp ra sao? | 70% đọc, 30% ghi |
| Fan-out | Một request tạo bao nhiêu truy vấn hoặc lời gọi phụ thuộc? | Một request gọi 3 dịch vụ và thực hiện 5 query |
| Thời gian xử lý | Thời gian xử lý trung bình và phân vị cao là bao nhiêu? | p50 80 ms, p95 450 ms |
| Tính thời vụ | Có đỉnh theo giờ, ngày, mùa hoặc chiến dịch không? | Tăng mạnh vào cuối tháng |
| Tăng trưởng | Tải tăng theo người dùng, dữ liệu hoặc chức năng mới ra sao? | Dự báo giao dịch tăng 30% mỗi quý |

Phân biệt tốc độ đến (arrival rate) với tốc độ hoàn thành (completion rate). Khi request đến nhanh hơn khả năng xử lý trong thời gian đủ dài, backlog sẽ tăng. Hệ thống có thể vẫn trả lời thành công trong một khoảng ngắn nhờ queue, nhưng không thể duy trì trạng thái đó vô hạn.

### Chọn kịch bản tải có ý nghĩa

Một mô hình tải tốt nên có:

- Tải bình thường để xác định baseline.
- Tải cao thường xuyên để kiểm tra vận hành trong giờ cao điểm.
- Đỉnh ngắn hạn để kiểm tra burst và khả năng hấp thụ.
- Tải tăng dần để tìm điểm bắt đầu bão hòa.
- Tải kéo dài để phát hiện memory leak, tích tụ queue, connection leak và suy giảm theo thời gian.
- Tải khi mất một phần năng lực để kiểm tra headroom và failover.
- Tải theo cơ cấu nghiệp vụ thực tế, không chỉ lặp một endpoint nhẹ.

Không dùng một kịch bản duy nhất để đại diện cho mọi hành trình. Endpoint đọc cache có thể đạt throughput rất cao nhưng không đại diện cho luồng tạo đơn có ghi database, gọi thanh toán và phát sự kiện.

## 3. Lần theo chuỗi xử lý để tìm giới hạn đầu cuối

Vẽ đường đi của một đơn vị công việc từ lúc nhận đến lúc hoàn tất. Đánh dấu thành phần xử lý tuần tự, thành phần chạy song song, nơi tạo queue và mọi phụ thuộc bên ngoài.

Ví dụ một luồng tạo đơn:

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway / Load balancer"]
    G --> A["Order API"]
    A --> D["Order database"]
    A --> Q["Message broker"]
    Q --> W["Order worker"]
    W --> P["Payment provider"]
    W --> D
    W --> N["Notification service"]
    D -. "Connection / IOPS" .-> DBM["Database capacity"]
    Q -. "Queue depth / lag" .-> QM["Broker capacity"]
    P -. "Quota / latency" .-> PM["Provider limit"]
~~~

Với từng bước, hỏi:

1. Công việc đến với thành phần theo tốc độ nào?
2. Thành phần xử lý được bao nhiêu công việc mỗi giây trong điều kiện mục tiêu?
3. Nó cần bao nhiêu CPU, RAM, I/O, connection hoặc lời gọi phụ thuộc cho mỗi công việc?
4. Có giới hạn cứng như quota, max connection, thread count hoặc partition count không?
5. Khi không xử lý kịp, công việc được xếp hàng, retry, từ chối hay bị mất?
6. Tín hiệu nào cho biết thành phần sắp bão hòa?
7. Có thể tăng năng lực độc lập hay phải tăng đồng thời các thành phần khác?

Điểm nghẽn có thể dịch chuyển. Khi tăng số API replica, database có thể trở thành giới hạn mới. Khi tối ưu database, quota của payment provider có thể trở thành điểm nghẽn. Vì vậy, sau mỗi thay đổi năng lực phải đo lại toàn chuỗi.

## 4. Đọc các chỉ số throughput, latency và concurrency

### Throughput

Đo lượng công việc hoàn tất, không chỉ số request được nhận. Với hệ thống bất đồng bộ, cần tách:

- Request được chấp nhận.
- Message được ghi vào broker.
- Message được consumer nhận.
- Công việc được xử lý thành công.
- Kết quả nghiệp vụ cuối cùng được xác nhận.

Nếu API trả 202 sau khi enqueue, throughput của API không phản ánh throughput hoàn tất nghiệp vụ. Queue có thể tăng liên tục trong khi API vẫn báo thành công.

### Latency

Đo phân phối độ trễ bằng p50, p90, p95, p99 hoặc phân vị phù hợp với SLO. Trung bình có thể che khuất một nhóm request rất chậm. Đối với hành trình nhiều bước, đo cả thời gian đầu cuối và thời gian từng hop.

Phân biệt:

- **Service time:** thời gian thành phần thực sự xử lý công việc.
- **Queue wait time:** thời gian công việc chờ được xử lý.
- **End-to-end latency:** tổng thời gian người dùng chờ kết quả, gồm mạng, queue, xử lý và các phụ thuộc.

Khi hệ thống gần bão hòa, queue wait time có thể tăng nhanh dù service time không thay đổi nhiều.

### Concurrency và Little's Law

Trong một hệ thống ổn định, định luật Little mô tả quan hệ giữa số công việc trung bình trong hệ thống, tốc độ hoàn thành và thời gian lưu lại:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số công việc trung bình đang ở trong hệ thống, bao gồm xử lý và chờ.
- \(\lambda\) là throughput trung bình, tính bằng công việc/giây.
- \(W\) là thời gian trung bình một công việc ở trong hệ thống, tính bằng giây.

Ví dụ, nếu hệ thống hoàn tất 100 request/giây và mỗi request ở trong hệ thống trung bình 0,2 giây thì số request trung bình đang xử lý hoặc chờ là khoảng 20. Nếu latency tăng lên 1 giây trong khi throughput vẫn 100 request/giây, số request đồng thời trung bình tăng lên khoảng 100. Điều này có thể làm tăng bộ nhớ, connection và thread cần thiết.

Little's Law mô tả hệ thống ổn định với các đại lượng đo trên cùng phạm vi; không dùng nó để khẳng định một hệ thống đang có backlog tăng vô hạn là ổn định.

## 5. Nhận diện bão hòa tài nguyên

Một thành phần có thể bắt đầu suy giảm trước khi metric đạt 100%. Theo dõi cả mức sử dụng, hàng đợi chờ và thời gian hoàn thành.

### CPU

CPU saturation có thể biểu hiện qua:

- CPU utilization cao kéo dài.
- Run queue hoặc throttling tăng.
- Request latency tăng trong khi throughput không tăng tương ứng.
- GC, serialization, compression hoặc mã xử lý tốn CPU.
- Container bị giới hạn bởi CPU quota dù node còn CPU tổng thể.

Phân biệt CPU của process, container và node. Trong môi trường container, CPU throttling có thể làm latency tăng dù biểu đồ CPU trung bình không đạt 100%. Xem cả thời gian bị throttle, số core được cấp và giới hạn CPU.

### Bộ nhớ và garbage collection

Các dấu hiệu:

- Heap hoặc working set tăng liên tục.
- Allocation rate cao, GC pause hoặc thời gian CPU cho GC tăng.
- Container tiến gần memory limit và bị OOMKilled.
- Cache hoặc object pool tăng mà không có giới hạn.
- Native memory, thread stack hoặc buffer ngoài heap vượt dự kiến.

Không chỉ xem heap của runtime. Bộ nhớ container còn có native allocation, direct buffer, sidecar và page cache tùy nền tảng. Tải kéo dài giúp phát hiện rò rỉ hoặc cấu trúc dữ liệu tăng theo thời gian.

### Disk và storage I/O

Theo dõi:

- IOPS và throughput đọc/ghi.
- I/O latency và queue depth.
- Storage capacity, tốc độ tăng trưởng và thời gian còn lại trước khi đầy.
- WAL/log write, checkpoint, compaction và background maintenance.
- Burst credit hoặc giới hạn hiệu năng của loại volume nếu nền tảng có áp dụng.

Disk có thể chưa đầy nhưng đã bão hòa I/O. Một database có CPU thấp vẫn chậm nếu storage latency hoặc fsync wait cao.

### Network

Kiểm tra:

- Bandwidth và packet rate.
- Retransmission, packet loss, reset và connection timeout.
- NAT port hoặc conntrack table.
- TLS handshake rate và chi phí mã hóa.
- Network latency giữa các vùng hoặc giữa ứng dụng và database.
- Giới hạn băng thông của node, pod, interface hoặc dịch vụ mạng.

Request payload lớn hoặc fan-out nhiều dịch vụ có thể làm network trở thành điểm nghẽn trước CPU.

## 6. Nhận diện giới hạn đồng thời và pool

Nhiều hệ thống giới hạn số công việc đồng thời để bảo vệ tài nguyên. Khi pool quá nhỏ, request chờ dù CPU còn thấp; khi pool quá lớn, hệ thống có thể tạo quá nhiều connection hoặc tranh chấp tài nguyên.

| Thành phần | Giới hạn thường gặp | Tín hiệu cần xem |
|---|---|---|
| Web server | Max request, accept queue, worker thread | Active request, pending request, rejected connection |
| Thread pool/executor | Số worker và queue capacity | Active thread, queue depth, task wait, rejected task |
| Database connection pool | Max connection, min idle, acquisition timeout | Active/idle connection, pending borrower, wait time |
| HTTP client pool | Max connection, per-host limit, pending acquire | Connection leased, pending, timeout và reuse |
| Worker pool | Số consumer hoặc worker đồng thời | Active worker, processing time, backlog và error |
| Semaphore/rate limiter | Số thao tác hoặc tốc độ được phép | Wait/reject count, permit usage, rate limit response |
| File descriptor | Giới hạn process hoặc container | Open descriptor, failed accept/open |

### Connection pool không thể tăng tùy ý

Nếu mỗi API replica có connection pool tối đa 50 và triển khai 10 replica, tổng số connection có thể lên đến 500, chưa tính worker, job và công cụ quản trị. Database phải chịu được tổng connection này cùng chi phí bộ nhớ và xử lý cho mỗi connection.

Khi tăng replica mà giữ nguyên pool size, tổng số connection có thể vượt giới hạn database. Hãy tính tổng theo mọi workload, môi trường và đợt rollout có thể chạy đồng thời. Giới hạn pool cần cân bằng giữa khả năng xử lý song song và năng lực thực tế của database.

## 7. Kiểm tra database và kho dữ liệu

Database thường là điểm nghẽn vì nhiều request cùng đọc/ghi dữ liệu, tranh chấp lock và sử dụng connection pool dùng chung.

Các nhóm tín hiệu cần xem:

- Query throughput theo loại thao tác và bảng.
- Query latency p95/p99, slow query và execution plan.
- Active connection, idle connection, connection wait và timeout.
- Lock wait, deadlock, transaction duration và long-running transaction.
- CPU, memory, cache hit, buffer read và storage I/O.
- Replication lag, WAL/binlog, checkpoint, vacuum/compaction hoặc tác vụ nền.
- Tăng trưởng dữ liệu, index size, partition skew và hot row/hot key.

Một query chậm có thể do thiếu index, kế hoạch truy vấn không phù hợp, dữ liệu lệch, lock hoặc storage. Tăng số connection có thể làm tình hình tệ hơn nếu database đã bão hòa CPU hoặc I/O.

### Đo chi phí database trên mỗi giao dịch

Xác định mỗi request hoặc giao dịch tạo ra bao nhiêu query, loại query nào và bao nhiêu lần ghi. Nếu một request tạo 4 query trung bình, throughput 100 request/giây tạo khoảng 400 query/giây, chưa kể retry, background job và tác vụ khác.

Ưu tiên đo theo hành trình nghiệp vụ. Một endpoint đơn lẻ có thể nhẹ nhưng một luồng tổng hợp gọi nhiều query tuần tự có thể tạo độ trễ lớn và tải database cao.

### Kiểm tra read replica

Read replica có thể tăng năng lực đọc, nhưng cần xem replication lag và yêu cầu nhất quán. Không chuyển các thao tác cần đọc ngay dữ liệu vừa ghi sang replica nếu ứng dụng không xử lý được dữ liệu cũ. Cân bằng tải đọc cũng cần tránh một replica bị nóng hoặc nhận query nặng hơn các replica khác.

## 8. Kiểm tra queue, worker và xử lý bất đồng bộ

Queue hấp thụ burst và tách tốc độ nhận khỏi tốc độ xử lý, nhưng không tạo thêm năng lực xử lý vô hạn. Nếu tốc độ đến trung bình lớn hơn tốc độ hoàn thành trong thời gian dài, backlog sẽ tăng.

Theo dõi:

- Message arrival rate và completion rate.
- Queue depth và tuổi của message cũ nhất.
- Consumer lag, số worker hoạt động và thời gian xử lý.
- Retry count, redelivery, dead-letter queue và poison message.
- Kích thước message, số partition và phân bố key.
- Thời gian từ lúc enqueue đến lúc kết quả nghiệp vụ hoàn tất.

Ví dụ, queue nhận 800 message/giây nhưng worker chỉ hoàn tất 600 message/giây. Backlog tăng khoảng 200 message mỗi giây trong giai đoạn đó. Tăng worker có thể giúp nếu worker là giới hạn và database/provider còn đủ năng lực; nếu dependency đã bão hòa, tăng consumer có thể làm sự cố nặng hơn.

Xác định chính sách:

- Giới hạn số message đang xử lý đồng thời.
- Backpressure khi backlog hoặc dependency vượt ngưỡng.
- Retry có backoff, jitter và giới hạn.
- Dead-letter handling và quy trình replay an toàn.
- Idempotency để xử lý message trùng.
- Ưu tiên công việc quan trọng và giới hạn thời gian chờ.
- Cảnh báo theo tuổi message và tốc độ backlog tăng, không chỉ queue depth.

## 9. Kiểm tra phụ thuộc bên ngoài và quota

Một dịch vụ có thể bị giới hạn bởi API đối tác, payment provider, email gateway, dịch vụ xác thực hoặc nền tảng dùng chung.

Với mỗi phụ thuộc, ghi:

- Quota theo giây, phút, ngày hoặc theo tenant.
- Burst limit và cách nhà cung cấp tính request.
- Số connection hoặc request đồng thời được phép.
- Latency và error rate trong điều kiện bình thường.
- Timeout, retry, backoff và mã lỗi rate limit.
- Cách nhận biết quota còn lại hoặc mức sử dụng.
- Khả năng batch, cache, degrade hoặc xử lý bất đồng bộ.
- Hỗ trợ tăng quota, thời gian phê duyệt và owner liên hệ.

Không giả định quota được nâng ngay khi cần. Nếu một phụ thuộc có giới hạn thấp hơn năng lực của các thành phần nội bộ, phụ thuộc đó có thể quyết định capacity toàn dịch vụ. Cần tính cả retry vào tổng request gửi ra ngoài; retry storm có thể làm vượt quota nhanh hơn.

## 10. Xác định capacity của toàn dịch vụ

Với một luồng tuần tự mà mọi request đều đi qua các thành phần bắt buộc, năng lực đầu cuối bị giới hạn bởi thành phần có năng lực bền vững thấp nhất sau khi quy đổi về cùng đơn vị công việc. Đây là cách nhìn ban đầu; fan-out, song song, batch, cache và tỷ lệ request đi qua từng nhánh cần được tính riêng.

Ví dụ minh họa:

| Thành phần | Năng lực đo được trong điều kiện mục tiêu | Quy đổi về request tạo đơn/giây |
|---|---:|---:|
| 4 Order API replica | 80 request/giây mỗi replica | 320 |
| PostgreSQL | 500 query/giây; trung bình 2,5 query/request | 200 |
| Order worker | 150 đơn/giây | 150 |
| Payment provider | 120 lần gọi/giây cho luồng này | 120 |

Trong ví dụ này, payment provider có giới hạn thấp nhất, nên năng lực đầu cuối không thể vượt 120 đơn/giây nếu mọi đơn đều cần gọi provider một lần. Nếu tổ chức muốn giữ 25% headroom trước quota đó, mục tiêu vận hành có thể giới hạn quanh 90 đơn/giây cho luồng này. Đây chỉ là phép tính minh họa; thực tế cần tính retry, batch, tỷ lệ giao dịch không cần thanh toán, quota dùng chung và burst policy.

### Quy đổi theo fan-out và tỷ lệ sử dụng

Nếu một request gọi một dependency nhiều lần, phải quy đổi năng lực dependency về request đầu vào. Ví dụ một request gọi Search API trung bình 3 lần; Search API có năng lực 900 call/giây thì giới hạn tương đương khoảng 300 request đầu vào/giây, trước khi tính các luồng khác cùng dùng Search API.

Nếu chỉ 40% request đi qua một nhánh, capacity của nhánh đó cần được quy đổi theo tỷ lệ. Ngược lại, nếu một request tạo nhiều message hoặc query, cần nhân hệ số tương ứng.

### Không cộng năng lực của các bước tuần tự

Nếu API chịu 300 request/giây và database chịu 200 request/giây quy đổi, không thể kết luận toàn hệ thống chịu 500 request/giây. Với các bước bắt buộc nối tiếp, giới hạn thường bị chi phối bởi bước thấp nhất. Với các nhánh song song, cần tính năng lực từng nhánh và thời gian chờ tổng hợp.

### Phân biệt capacity danh nghĩa và capacity vận hành

Capacity danh nghĩa có thể là giới hạn cấu hình hoặc kết quả test ngắn hạn. Capacity vận hành phải đáp ứng:

- Tải và cơ cấu công việc dự kiến.
- SLO latency và error rate.
- Tải kéo dài, không chỉ burst vài giây.
- Headroom để hấp thụ biến động.
- Tình huống mất một replica, node hoặc vùng theo yêu cầu.
- Các tác vụ nền như backup, compaction, report và rotation.

## 11. Headroom và năng lực khi suy giảm

Headroom là phần năng lực còn dư so với tải dự kiến hoặc tải hiện tại. Không nên vận hành mọi thành phần sát giới hạn nếu cần hấp thụ burst, tăng trưởng hoặc lỗi một phần.

Một cách diễn đạt đơn giản:

\[
\text{Headroom} = \text{Sustainable capacity} - \text{Expected peak load}
\]

Có thể biểu diễn theo tỷ lệ so với sustainable capacity. Cần ghi rõ mẫu số và điều kiện đo để tránh nhầm giữa “còn 20% CPU” và “còn 20% năng lực giao dịch”.

Đánh giá ít nhất các kịch bản:

- Peak load bình thường.
- Burst vượt dự báo trong một khoảng thời gian.
- Mất một replica hoặc node.
- Mất một vùng hoặc một phần dependency.
- Rolling deployment khi phiên bản cũ và mới cùng tồn tại.
- Tác vụ nền chạy đồng thời với giờ cao điểm.
- Cache cold start hoặc cache outage.

Ví dụ, nếu ba replica mỗi replica xử lý bền vững 100 request/giây, tổng danh nghĩa là 300. Nếu cần chịu được mất một replica mà vẫn phục vụ peak 180 request/giây, hai replica còn lại phải xử lý được ít nhất mức đó trong khi vẫn đáp ứng SLO. Không nên dùng tổng danh nghĩa ba replica làm cam kết cho kịch bản failover.

Headroom cần được xác định theo từng thành phần. API có thể dư CPU nhưng database không còn connection; tổng CPU cluster còn thấp nhưng một partition queue đã nóng. Chỉ số trung bình toàn hệ thống có thể che khuất giới hạn cục bộ.

## 12. Scale và autoscaling

### Vertical scaling

Tăng CPU, RAM, IOPS hoặc network capacity cho một instance. Cách này có thể đơn giản và hữu ích khi workload không dễ phân tán, nhưng có giới hạn kích thước, chi phí và thời gian thay đổi. Một instance lớn hơn cũng có thể trở thành điểm lỗi tập trung.

### Horizontal scaling

Thêm instance, pod hoặc worker để phân phối công việc. Cách này phù hợp với workload có thể chia nhỏ và thành phần stateless hoặc có trạng thái dùng chung. Tuy nhiên, scale out không giải quyết được mọi bottleneck:

- Database hoặc dependency dùng chung có thể bị quá tải.
- Pool connection tổng tăng theo số replica.
- Hot partition hoặc hot key vẫn giới hạn một nhánh.
- Tăng worker có thể làm queue consumer cạnh tranh với database.
- Startup và warm-up có thể làm tải tăng tạm thời.

### Autoscaling

Autoscaler thường dựa trên CPU, memory, request rate, queue depth hoặc custom metric. Chọn tín hiệu phản ánh đúng giới hạn:

- CPU hữu ích khi CPU là bottleneck.
- Queue age hoặc lag hữu ích với worker bất đồng bộ.
- Concurrent request có thể phù hợp với server xử lý request dài.
- Custom metric có thể phản ánh throughput hoặc saturation theo nghiệp vụ.

Kiểm tra:

- Scale-up delay và thời gian khởi động instance mới.
- Cooldown, stabilization window và scale-down behavior.
- Min/max replica và quota hạ tầng.
- Warm-up cache, connection pool và readiness.
- Tác động lên database, broker và dependency khi tăng replica.
- Hành vi khi metric không có hoặc telemetry bị trễ.

Autoscaling không thể phản ứng tức thời với mọi burst. Cần capacity baseline đủ cho tải nền và cơ chế hấp thụ burst, backpressure hoặc load shedding khi scale chưa kịp.

## 13. Bảo vệ hệ thống khi quá tải

Một hệ thống sẵn sàng cần biết cách từ chối hoặc trì hoãn công việc an toàn khi nhu cầu vượt năng lực. Nếu tiếp tục nhận mọi request, queue và connection có thể tăng đến khi toàn bộ dịch vụ sụp đổ.

Các biện pháp thường dùng:

- **Admission control:** chỉ nhận lượng công việc có thể xử lý hoặc lưu vào queue trong giới hạn.
- **Rate limiting:** giới hạn tốc độ theo client, tenant, route hoặc loại nghiệp vụ.
- **Backpressure:** làm chậm upstream hoặc báo cho caller giảm tốc khi downstream không theo kịp.
- **Load shedding:** từ chối có chủ đích chức năng ít quan trọng để giữ tài nguyên cho luồng cốt lõi.
- **Bulkhead:** tách pool hoặc giới hạn tài nguyên giữa các nhóm công việc để một nhánh không chiếm hết năng lực.
- **Queue bounds:** giới hạn kích thước hoặc tuổi backlog, xác định cách xử lý khi vượt ngưỡng.
- **Timeout và cancellation:** giải phóng tài nguyên khi kết quả không còn hữu ích.
- **Graceful degradation:** tắt hoặc trì hoãn chức năng bổ trợ mà vẫn bảo toàn kết quả chính.

Không nên retry vô hạn khi quá tải. Retry cần giới hạn, backoff, jitter và idempotency. Nếu caller đã hết deadline, tiếp tục xử lý có thể chỉ tiêu tốn tài nguyên mà không tạo giá trị.

Đối với giao dịch có tác động tài chính hoặc dữ liệu, load shedding phải bảo toàn tính đúng đắn. Từ chối request trước khi nhận giao dịch thường an toàn hơn nhận rồi bỏ mất trạng thái ở giữa.

## 14. Quy trình tìm bottleneck bằng đo lường

Một quy trình có thể lặp lại:

1. **Chọn hành trình:** xác định luồng nghiệp vụ và kết quả cuối cùng cần đo.
2. **Mô tả workload:** xác định arrival rate, burst, concurrency, payload, fan-out và cơ cấu đọc/ghi.
3. **Lập dependency map:** liệt kê các thành phần bắt buộc, pool, queue, quota và giới hạn.
4. **Đặt mục tiêu:** xác định throughput, latency, error rate, queue age và SLO cần đạt.
5. **Đo baseline:** chạy tải bình thường, thu metric theo từng thành phần và toàn hành trình.
6. **Tăng tải có kiểm soát:** tăng dần arrival rate hoặc concurrency để tìm điểm latency/error bắt đầu tăng mạnh.
7. **Xác định saturation:** đối chiếu CPU, memory, I/O, connection wait, queue lag, lock và quota.
8. **Kiểm tra giả thuyết:** thay đổi một yếu tố có kiểm soát, chẳng hạn index, pool size hoặc worker count, rồi đo lại.
9. **Kiểm tra tải kéo dài và lỗi một phần:** giữ tải đủ lâu, loại một target hoặc làm chậm dependency trong môi trường phù hợp.
10. **Ghi capacity và giới hạn:** nêu điều kiện đo, bottleneck, headroom, rủi ro và biện pháp.

Khi thử nghiệm, chỉ thay đổi một nhóm biến chính trong mỗi lượt nếu có thể. Nếu đồng thời tăng replica, connection pool và cache size, sẽ khó xác định thay đổi nào tạo ra kết quả. Ghi lại phiên bản ứng dụng, cấu hình, dữ liệu, loại máy, số replica, trạng thái cache và thời điểm test.

## 15. Thiết kế bài kiểm tra capacity và performance

### Load test

Mô phỏng tải dự kiến trong một khoảng thời gian và đo throughput, latency, error rate, resource usage. Kịch bản nên gần với tỷ lệ hành trình và dữ liệu thực tế.

### Stress test

Tăng tải vượt mức dự kiến để tìm giới hạn và quan sát cách hệ thống suy giảm. Cần biết khi nào từ chối, queue tăng, latency vượt SLO hoặc instance bị restart.

### Spike test

Tạo mức tăng đột ngột để đánh giá khả năng hấp thụ burst, autoscaling và queue. Đo thời gian scale-up và thời gian trở lại trạng thái ổn định.

### Soak test

Giữ tải trong thời gian dài để phát hiện rò rỉ bộ nhớ, connection leak, queue tích tụ, log growth và suy giảm hiệu năng.

### Failover/capacity test

Mô phỏng mất một phần năng lực để xác nhận phần còn lại có thể tiếp nhận tải. Ví dụ loại một replica, node hoặc vùng theo kế hoạch và quan sát SLO.

### Kiểm soát chất lượng phép đo

- Dùng load generator đủ năng lực để không trở thành bottleneck.
- Kiểm tra network giữa generator và hệ thống.
- Tránh chỉ dùng cache nóng nếu production có cold key hoặc dữ liệu lớn.
- Dùng dữ liệu thử có phân bố và kích thước gần thực tế.
- Tách lỗi do test harness, client hoặc môi trường khỏi lỗi hệ thống.
- Thu thập metric theo thành phần và theo request correlation.
- Lặp lại phép đo để hiểu biến động, không chọn riêng lần tốt nhất.
- Có điều kiện dừng nếu test làm ảnh hưởng hệ thống dùng chung.

## 16. Ví dụ: tìm điểm nghẽn của luồng đặt hàng

Giả sử nhóm kiểm tra một dịch vụ có Order API, PostgreSQL, broker, worker và payment provider. Mục tiêu thử nghiệm là duy trì 90 đơn/giây trong 30 phút, p95 thời gian xác nhận dưới ngưỡng SLO đã được service owner phê duyệt và không để backlog tăng liên tục.

Kết quả giả định:

| Thành phần | Quan sát khi tăng tải | Nhận định |
|---|---|---|
| Order API | CPU 55%, p95 nội bộ ổn định, request queue thấp | Chưa phải giới hạn chính |
| PostgreSQL | Connection wait tăng, lock wait cao, p95 query tăng mạnh | Có dấu hiệu bão hòa connection/transaction |
| Broker | Message publish ổn định, queue depth tăng nhẹ rồi giảm | Có headroom trong kịch bản này |
| Worker | Worker active gần max, nhưng thời gian xử lý tăng theo payment latency | Bị ảnh hưởng bởi dependency |
| Payment provider | Latency p95 tăng và rate limit response xuất hiện | Giới hạn ngoài cần tính vào capacity |

Nhóm không nên chỉ tăng số Order API replica vì CPU của API chưa bão hòa và việc tăng replica có thể làm tổng connection đến PostgreSQL tăng thêm. Các giả thuyết cần kiểm tra gồm query plan, index, transaction duration, pool size tổng và quota của payment provider.

Giả sử một phép đo riêng cho thấy PostgreSQL chịu được 500 query/giây với cơ cấu truy vấn mục tiêu, mỗi đơn tạo trung bình 2,5 query; năng lực quy đổi khoảng 200 đơn/giây. Payment provider giới hạn 120 call/giây cho tài khoản này, worker xử lý 150 đơn/giây và API xử lý 320 đơn/giây. Giới hạn lý thuyết của luồng là 120 đơn/giây trước khi tính headroom và các workload dùng chung.

Nếu tổ chức đặt mục tiêu vận hành 90 đơn/giây để còn dư địa trước quota, nhóm cần xác nhận retry không làm số call vượt giới hạn, các luồng khác không dùng chung quota quá mức và worker vẫn duy trì tốc độ xử lý. Nếu payment provider chậm, queue age phải được cảnh báo trước khi đơn vượt thời hạn nghiệp vụ; runbook cần chỉ rõ cách giữ trạng thái chờ và đối soát.

Sau khi tối ưu query và giảm thời gian giữ transaction, cần chạy lại toàn hành trình. Nếu bottleneck chuyển sang payment provider, báo cáo capacity phải cập nhật giới hạn mới và biện pháp tương ứng.

## 17. Quan sát capacity trong production

Capacity test chỉ là một lát cắt. Production cần metric để phát hiện tải tăng, headroom giảm và bottleneck dịch chuyển.

| Lớp | Tín hiệu | Câu hỏi vận hành |
|---|---|---|
| Hành trình | Throughput hoàn tất, p95/p99, error rate, tỷ lệ bị từ chối | Người dùng còn hoàn thành được công việc không? |
| API | Request rate, active request, queue wait, CPU throttling, memory | API còn xử lý được tải đến không? |
| Runtime | Thread pool, GC pause, heap, restart, rejected task | Runtime có bị bão hòa hoặc rò rỉ không? |
| Database | Query latency, connection wait, lock, IOPS, storage growth | Database có giới hạn truy vấn, connection hay I/O? |
| Broker/worker | Arrival/completion rate, queue age, consumer lag, retry | Công việc bất đồng bộ có đang tích tụ không? |
| Network | Bandwidth, retransmission, connection error, TLS handshake | Đường truyền hoặc giới hạn kết nối có gây chậm không? |
| Dependency | Latency, quota usage, 429/rate limit, timeout | Phụ thuộc ngoài còn đủ năng lực không? |
| Autoscaling | Replica count, pending pod, scale event, startup time | Hệ thống có mở rộng kịp và đúng tín hiệu không? |
| Capacity forecast | Peak trend, growth rate, remaining storage/quota | Khi nào cần mở rộng hoặc thay đổi thiết kế? |

Dashboard cần cho phép lọc theo route, tenant, vùng, phiên bản và loại công việc khi các chiều này có ý nghĩa. Số liệu trung bình toàn cụm có thể che khuất một pod nóng, một shard quá tải hoặc một tenant chiếm phần lớn quota.

### Cảnh báo sớm

Thiết kế cảnh báo để hành động trước khi SLO bị vi phạm:

- Queue age hoặc consumer lag vượt ngưỡng trong một khoảng thời gian.
- Connection acquisition wait hoặc pool pending tăng liên tục.
- CPU throttling, memory pressure hoặc OOM risk tăng.
- Database lock wait, query latency hoặc storage I/O tăng.
- Quota dependency tiến gần giới hạn hoặc rate limit response xuất hiện.
- Tỷ lệ từ chối và retry tăng cùng lúc.
- Số target khỏe giảm làm headroom thấp hơn ngưỡng.
- Dự báo storage hoặc quota sẽ cạn trước chu kỳ bổ sung năng lực.

Mỗi alert cần owner, severity, ngưỡng, cửa sổ, runbook và hành động rõ. Tránh cảnh báo chỉ dựa trên CPU cao nếu CPU cao là trạng thái bình thường nhưng throughput và SLO vẫn tốt; cũng không bỏ qua queue age chỉ vì CPU thấp.

## 18. Capacity planning và dự báo tăng trưởng

Capacity planning kết hợp dữ liệu lịch sử, kế hoạch sản phẩm và giả định tăng trưởng để xác định khi nào cần thêm năng lực hoặc thay đổi kiến trúc.

Một bản dự báo nên nêu:

- Baseline hiện tại và peak đã quan sát.
- Tốc độ tăng trưởng người dùng, request, dữ liệu và workload nền.
- Mùa vụ, chiến dịch, ngày đặc biệt hoặc sự kiện có thể tạo burst.
- Thay đổi sản phẩm làm tăng fan-out, payload hoặc tỷ lệ ghi.
- Quota hạ tầng, nhà cung cấp, storage và thời gian nâng cấp.
- Lead time mua/cấp tài nguyên hoặc phê duyệt tăng quota.
- Headroom mục tiêu và ngưỡng bắt đầu hành động.
- Ngày xem xét lại dự báo và owner.

Không ngoại suy tuyến tính một cách máy móc nếu hành vi sử dụng thay đổi theo ngưỡng, chiến dịch hoặc mô hình tính phí. Dùng nhiều kịch bản như cơ sở, tăng trưởng cao và đột biến; ghi rõ giả định của từng kịch bản.

Đối với storage, ước tính tốc độ tăng dữ liệu, retention, index overhead, replica và backup. Đối với quota, tính cả traffic từ batch, retry, môi trường khác hoặc nhiều dịch vụ dùng chung tài khoản.

## 19. Hồ sơ và bằng chứng cần có trong ORR

Phần năng lực và hiệu năng trong hồ sơ dịch vụ nên gồm:

| Hồ sơ | Nội dung cần chứng minh |
|---|---|
| Workload model | Arrival rate, burst, concurrency, payload, fan-out và cơ cấu nghiệp vụ |
| Dependency map | Các thành phần bắt buộc, quota, pool, queue và owner |
| Capacity baseline | Cấu hình, throughput, latency, error rate và tài nguyên theo điều kiện đo |
| Bottleneck analysis | Điểm nghẽn, bằng chứng saturation và giới hạn quy đổi đầu cuối |
| Capacity target | Tải bình thường, peak, burst và headroom đã thống nhất |
| Test plan/results | Load, stress, spike, soak, failover và điều kiện dừng |
| Scaling policy | Vertical/horizontal scaling, autoscaling signal, min/max và cooldown |
| Overload policy | Rate limit, backpressure, queue bounds, load shedding và degradation |
| Quota inventory | Giới hạn dependency, mức sử dụng, owner và quy trình tăng quota |
| Observability | Dashboard, alert, metric theo thành phần và hành trình |
| Capacity forecast | Tăng trưởng, thời điểm cần mở rộng, lead time và giả định |
| Runbook | Xử lý saturation, queue backlog, quota exhaustion và capacity loss |
| Ownership | Nhóm dịch vụ, nền tảng, dữ liệu, nhà cung cấp và lịch trực |

Mỗi kết quả test cần ghi phiên bản ứng dụng, cấu hình, số replica, loại tài nguyên, dữ liệu thử, thời lượng, công cụ tạo tải và ngày thực hiện. Không ghi capacity như một con số độc lập với điều kiện.

## 20. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Workload có phản ánh hành trình thực tế không? | Có arrival rate, burst, concurrency, payload và fan-out |
| Đã lập bản đồ dependency và giới hạn chưa? | Có owner, pool, queue, quota và năng lực từng phần |
| Throughput và latency có được đo đúng không? | Có completion rate, p95/p99, queue wait và end-to-end latency |
| Bottleneck hiện tại có bằng chứng không? | Metric saturation, wait, queue hoặc quota chỉ ra thành phần giới hạn |
| Capacity đầu cuối đã được quy đổi chưa? | Đã tính fan-out, tỷ lệ nhánh, retry và dependency dùng chung |
| Headroom có đủ cho peak và mất năng lực không? | Đã thử peak và kịch bản mất replica/node/vùng phù hợp |
| Autoscaling có phản ứng kịp không? | Đã đo scale-up delay, warm-up, max replica và tác động dependency |
| Quá tải có được xử lý an toàn không? | Có admission control, backpressure, bounded queue và load shedding |
| Có bài test phù hợp không? | Có load, stress, spike, soak và failover evidence theo rủi ro |
| Production có quan sát được saturation không? | Có dashboard, alert, owner và runbook |
| Dự báo tăng trưởng có owner không? | Có giả định, quota, lead time và lịch review |

Nếu capacity chỉ đạt trong test ngắn, queue tăng liên tục, dependency đã chạm quota hoặc hệ thống không chịu được mất một phần năng lực theo yêu cầu, phần readiness này chưa có đủ bằng chứng. Rủi ro còn lại phải có owner, biện pháp giảm thiểu, thời hạn và người có thẩm quyền quyết định.

## 21. Những sai lầm thường gặp

**Chỉ nhìn CPU của API.** Bottleneck có thể nằm ở database, queue, connection pool hoặc dependency ngoài. Theo dõi toàn bộ đường đi của công việc.

**Dùng request được nhận làm throughput.** API trả thành công khi enqueue không chứng minh worker đã hoàn tất nghiệp vụ. Đo completion rate và queue age.

**Chỉ đo trung bình.** Average latency hoặc CPU có thể che khuất p99, một pod nóng hoặc một partition lệch tải. Xem phân vị và phân bố theo thành phần.

**Tăng replica mà không tính connection.** Scale API có thể làm database cạn connection. Tính tổng pool của mọi replica, worker và tác vụ nền.

**Tăng worker khi dependency đã bão hòa.** Nhiều worker hơn có thể tăng áp lực lên database hoặc nhà cung cấp. Đo giới hạn downstream trước khi tăng concurrency.

**Coi queue là năng lực bổ sung.** Queue chỉ trì hoãn công việc. Nếu arrival rate lớn hơn completion rate kéo dài, backlog và tuổi message sẽ tăng.

**Chỉ chạy load test ngắn.** Test ngắn có thể bỏ sót memory leak, connection leak, compaction và queue accumulation. Bổ sung soak test theo rủi ro.

**Không test khi mất một phần năng lực.** Hệ thống có thể đủ capacity khi mọi replica hoạt động nhưng quá tải ngay sau một node failure. Đo headroom ở kịch bản suy giảm.

**Tin autoscaling sẽ xử lý mọi burst.** Scale-up có độ trễ và quota. Cần baseline, queue bounds, rate limit và load shedding.

**Không tính retry vào quota.** Retry ở nhiều lớp có thể nhân số call và tạo retry storm. Đặt deadline, backoff, jitter và idempotency.

**Báo capacity mà không ghi điều kiện đo.** Con số không có workload, cấu hình, latency và thời lượng không thể dùng để lập kế hoạch hoặc đưa ra quyết định ORR.

## 22. Tiêu chí hoàn tất xác định bottleneck và capacity limit

Bước đánh giá có thể được xem là hoàn tất khi:

- Workload của các hành trình quan trọng đã được mô tả bằng tốc độ đến, burst, concurrency, payload và fan-out.
- Đường đi xử lý và dependency của từng hành trình đã được lập bản đồ.
- Throughput hoàn tất, latency theo phân vị, queue wait và concurrency được đo trên cùng phạm vi.
- Các giới hạn CPU, memory, I/O, network, pool, queue, database và quota đã được kiểm tra.
- Bottleneck hiện tại có bằng chứng và đã được quy đổi về năng lực đầu cuối.
- Capacity target và headroom được xác định theo peak, burst và kịch bản mất năng lực phù hợp.
- Autoscaling, backpressure, rate limit, load shedding và graceful degradation có hành vi rõ.
- Có kết quả test phù hợp với rủi ro và điều kiện đo được lưu lại.
- Dashboard, cảnh báo, runbook, owner và kế hoạch dự báo tăng trưởng đã được xác định.
- Rủi ro chưa xử lý có biện pháp giảm thiểu, thời hạn và người chấp nhận phù hợp.

Khi nhóm có thể giải thích thành phần nào giới hạn tốc độ của hành trình, giới hạn đó được đo trong điều kiện nào, còn bao nhiêu headroom và hệ thống sẽ phản ứng ra sao khi vượt giới hạn, đánh giá năng lực mới có đủ cơ sở để hỗ trợ quyết định production trong ORR.
