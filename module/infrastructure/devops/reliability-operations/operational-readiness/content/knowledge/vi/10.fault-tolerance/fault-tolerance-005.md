# Cô lập tài nguyên giữa các luồng xử lý để giới hạn phạm vi ảnh hưởng

Một dịch vụ thường xử lý nhiều loại công việc cùng lúc: request của người dùng, tác vụ nền, báo cáo, đồng bộ dữ liệu và lời gọi đến các dịch vụ phụ thuộc. Nếu tất cả dùng chung một thread pool, connection pool, queue hoặc giới hạn tài nguyên, một luồng bị chậm có thể chiếm hết năng lực của các luồng còn lại. Ví dụ, một nhà cung cấp thanh toán phản hồi chậm khiến các request giữ connection lâu; pool dùng chung cạn dần và cả chức năng xem đơn hàng cũng không còn kết nối để xử lý.

Cô lập tài nguyên giữa các luồng xử lý (bulkhead/resource isolation) là cách phân chia năng lực và giới hạn để lỗi, quá tải hoặc hành vi bất thường ở một luồng không dễ dàng lan sang luồng khác. Ý tưởng này giống các khoang kín trên tàu: một khoang bị ngập không nhất thiết làm toàn bộ con tàu chìm. Trong hệ thống phần mềm, “khoang” có thể là thread pool, connection pool, queue, worker group, quota, process, container, node pool hoặc một miền triển khai riêng.

Trong module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, cô lập tài nguyên là một năng lực thiết kế và vận hành giúp giới hạn blast radius, bảo vệ luồng nghiệp vụ quan trọng và duy trì SLI/SLO khi một phụ thuộc hoặc workload suy giảm. Operational Readiness Review (ORR) cần kiểm tra cả thiết kế phân vùng, giới hạn thực tế, hành vi khi quá tải và bằng chứng rằng một luồng bị sự cố không làm cạn tài nguyên của các luồng còn lại.

## 1. Vì sao dùng chung tài nguyên có thể khuếch đại sự cố

Chia sẻ tài nguyên giúp tiết kiệm chi phí và đơn giản hóa vận hành. Tuy nhiên, khi các luồng có đặc tính tải hoặc mức độ quan trọng khác nhau, chia sẻ hoàn toàn có thể tạo ra cạnh tranh không kiểm soát.

Một số tình huống điển hình:

- Request gọi một dependency chậm giữ thread và connection lâu, khiến request khác không có chỗ xử lý.
- Job báo cáo chạy truy vấn nặng chiếm connection database và I/O, làm API giao dịch tăng latency.
- Một tenant gửi lượng lớn request hoặc message, chiếm worker và queue của tenant khác.
- Retry dồn dập khi dependency lỗi tạo thêm traffic, khiến hệ thống đang suy giảm càng quá tải.
- Một loại message có payload lớn hoặc xử lý lâu chiếm worker, làm các message nhỏ và quan trọng phải chờ.
- Tác vụ export tạo nhiều file hoặc object tạm, làm đầy disk mà ứng dụng chính cũng sử dụng.
- Một nhóm request tiêu thụ CPU hoặc bộ nhớ bất thường, gây throttling hoặc OOM cho toàn process/container.

Vấn đề cốt lõi là các luồng không có ranh giới năng lực hoặc chính sách chia sẻ rõ ràng. Khi một luồng tiêu thụ nhiều hơn dự kiến, hệ thống không còn cách bảo vệ phần năng lực cần thiết cho luồng khác.

### Blast radius và failure domain

**Blast radius** là phạm vi hệ thống, chức năng hoặc người dùng bị ảnh hưởng khi một thành phần gặp lỗi. **Failure domain** là miền mà một lỗi có thể lan truyền trong một cấu trúc triển khai hoặc vận hành.

Một pool chung có thể khiến nhiều endpoint cùng nằm trong một failure domain. Tách pool theo dependency hoặc theo nhóm nghiệp vụ có thể giảm phạm vi ảnh hưởng, nhưng chỉ khi các tài nguyên quan trọng phía sau cũng có giới hạn phù hợp. Nếu hai pool riêng vẫn gọi vào cùng một database đã hết connection, sự cố vẫn có thể hội tụ tại database.

Mục tiêu của bulkhead không phải loại bỏ mọi lỗi. Mục tiêu là giữ cho lỗi trong một miền có giới hạn, bảo toàn năng lực tối thiểu cho các luồng khác và giúp đội vận hành nhận biết, xử lý sự cố theo phạm vi nhỏ hơn.

## 2. Xác định luồng nào cần được cô lập

Không nên tách tài nguyên theo cảm tính hoặc tạo một pool riêng cho mọi endpoint. Trước tiên, phân loại luồng theo đặc tính tải, mức độ quan trọng, phụ thuộc và hậu quả nếu bị chậm.

### 2.1. Phân loại theo nghiệp vụ và mức độ ưu tiên

Một dịch vụ thương mại điện tử có thể có các nhóm:

| Luồng | Đặc tính | Hậu quả nếu bị chậm hoặc bị chặn |
|---|---|---|
| Đăng nhập và xác thực | Nhiều request ngắn, cần phản hồi nhanh | Người dùng không thể truy cập dịch vụ |
| Checkout và tạo đơn | Giao dịch quan trọng, có ghi dữ liệu và gọi nhiều dependency | Mất doanh thu, giao dịch lỗi hoặc trạng thái không nhất quán |
| Xem danh sách đơn | Chủ yếu đọc, cần duy trì trải nghiệm sau giao dịch | Người dùng không tra cứu được đơn đã tạo |
| Báo cáo và export | Truy vấn dài, payload lớn, thường có thể chạy nền | Tác vụ nội bộ chậm nhưng không nên ảnh hưởng giao dịch |
| Đồng bộ và webhook | Có thể có burst, retry và xử lý bất đồng bộ | Backlog tăng, cập nhật dữ liệu chậm |
| Tác vụ quản trị | Ít request nhưng đôi khi tiêu thụ nhiều tài nguyên | Có thể ảnh hưởng hoạt động hỗ trợ và xử lý sự cố |

Luồng quan trọng không nhất thiết là luồng có nhiều request nhất. Một endpoint ít được gọi nhưng phục vụ xác nhận giao dịch hoặc thu hồi quyền có thể cần bảo vệ cao hơn một tác vụ báo cáo phổ biến.

### 2.2. Phân loại theo dependency

Các luồng khác nhau có thể phụ thuộc vào cùng một database, cache, payment provider, identity provider hoặc hệ thống file. Hãy lập bản đồ:

- Luồng nào gọi dependency nào?
- Dependency nào dùng chung connection pool, quota hoặc giới hạn phía nhà cung cấp?
- Một dependency chậm có thể giữ tài nguyên ở những lớp nào?
- Có đường đi nào tạo retry hoặc fan-out sang nhiều dependency không?
- Dependency nào là bắt buộc, dependency nào có thể fallback hoặc chạy bất đồng bộ?

Nếu một dependency chỉ phục vụ một luồng, cô lập theo dependency có thể đủ. Nếu dependency dùng chung cho nhiều luồng quan trọng, cần cân nhắc giới hạn tổng và phân bổ quota để một nhóm không chiếm hết năng lực.

### 2.3. Phân loại theo đặc tính tài nguyên

Các luồng có thể cạnh tranh trên nhiều loại tài nguyên:

- **CPU:** xử lý mã hóa, tính toán, nén, truy vấn hoặc chuyển đổi dữ liệu.
- **Memory:** payload lớn, cache, object graph, buffer và batch.
- **Threads/tasks:** request đồng bộ, worker, coroutine hoặc tác vụ nền.
- **Connections:** database, HTTP client, message broker và cache.
- **Queue capacity:** số message, byte, partition và tuổi message.
- **Disk/I/O:** file tạm, export, log, snapshot và dữ liệu spool.
- **Network:** băng thông, socket, connection tracking và giới hạn request.
- **Quota bên ngoài:** API rate limit, concurrent request hoặc giới hạn tài khoản cloud.

Một thiết kế chỉ tách thread pool nhưng vẫn dùng chung connection pool và queue có thể chỉ chuyển điểm nghẽn sang lớp khác. Cần xác định chuỗi tài nguyên mà một request giữ trong suốt vòng đời.

## 3. Các cách cô lập tài nguyên

Bulkhead có thể được triển khai ở nhiều lớp. Nên chọn mức cô lập đủ để bảo vệ luồng quan trọng mà không tạo ra quá nhiều thành phần khó vận hành.

### 3.1. Cô lập thread pool hoặc worker pool

Thay vì để mọi công việc dùng chung một executor, có thể tạo pool riêng cho nhóm tác vụ có đặc tính khác nhau, chẳng hạn lời gọi payment provider, tác vụ báo cáo và xử lý notification.

Ví dụ:

```text
Shared executor (không phân vùng)
  ├── Payment requests
  ├── Order queries
  ├── Report exports
  └── Notifications

Bulkhead executors
  ├── payment-pool       max 24 workers
  ├── order-read-pool    max 32 workers
  ├── report-pool        max 4 workers
  └── notification-pool  max 12 workers
```

Nếu report export bị treo, tối đa số worker của `report-pool` bị chiếm; các pool khác vẫn còn worker riêng. Cần cấu hình queue capacity, rejection policy, timeout và cách đóng tác vụ. Pool không giới hạn hoặc queue không giới hạn có thể biến cô lập thành tích lũy backlog và memory.

Không nên tạo pool quá lớn chỉ để tránh queue. Tổng số worker vẫn tiêu thụ CPU, memory, context switch và connection phía sau. Cần tính tổng năng lực qua tất cả pool và số instance.

### 3.2. Cô lập connection pool theo dependency

Một ứng dụng có thể dùng pool riêng cho database giao dịch, database báo cáo và từng HTTP dependency. Nếu payment provider chậm, connection dành cho payment không chiếm hết connection phục vụ order database.

Ví dụ:

```text
Application
  ├── order-db-pool       max 40 connections
  ├── reporting-db-pool   max 8 connections
  ├── payment-http-pool   max 20 connections
  └── identity-http-pool  max 12 connections
```

Các con số chỉ minh họa. Pool cần có giới hạn chờ, thời gian chờ lấy connection, idle timeout và maximum lifetime phù hợp. Tổng connection từ mọi instance, job và công cụ quản trị phải nằm trong giới hạn database hoặc nhà cung cấp.

Pool riêng không bảo vệ được database nếu tất cả pool vẫn kết nối đến cùng một database và tổng giới hạn vượt capacity. Có thể cần quota theo workload, read replica riêng, resource group, workload management hoặc giới hạn truy vấn ở tầng database.

### 3.3. Cô lập queue và consumer

Queue riêng hoặc partition riêng giúp nhóm message có đặc tính khác nhau không chặn nhau. Ví dụ, thông báo email có thể có backlog lớn nhưng không nên làm chậm event xác nhận đơn hàng.

Các lựa chọn:

- Queue riêng cho nhóm nghiệp vụ hoặc mức ưu tiên.
- Consumer group và worker pool riêng.
- Giới hạn số message đang xử lý đồng thời.
- Giới hạn kích thước message và số byte đang chờ.
- Dead-letter queue cho message lỗi lặp lại.
- Quota theo producer hoặc tenant để tránh một nguồn gửi quá nhiều.

Queue riêng không tự bảo đảm cô lập nếu mọi consumer vẫn dùng chung một database hoặc một pool không giới hạn. Cần kiểm tra cả đường xử lý sau khi message được lấy khỏi queue.

### 3.4. Cô lập ở cấp process, container hoặc node

Khi cần ranh giới mạnh hơn, có thể chạy workload trong process, container, pod, VM hoặc node pool riêng. Cơ chế như CPU/memory request và limit, cgroup, namespace, node affinity và scheduling policy giúp hạn chế một workload chiếm tài nguyên của workload khác.

Ví dụ, report worker có thể chạy trong deployment riêng với CPU/memory limit thấp hơn và autoscaling riêng; API checkout có node pool hoặc mức ưu tiên scheduling được bảo vệ. Tuy nhiên, các workload vẫn có thể chia sẻ network, storage, control plane, node, cluster quota hoặc dịch vụ nền tảng. Cần xác định failure domain còn dùng chung.

### 3.5. Cô lập theo tenant hoặc khách hàng

Trong hệ thống multi-tenant, một tenant có thể tạo lượng request hoặc job vượt xa các tenant khác. Cô lập theo tenant có thể sử dụng:

- Rate limit hoặc token bucket riêng.
- Concurrent request limit.
- Quota theo số message, dung lượng hoặc thời gian xử lý.
- Queue partition hoặc worker scheduling có trọng số.
- Database resource group hoặc pool giới hạn theo tenant khi cần.
- Giới hạn export, báo cáo và tác vụ nền theo tenant.

Không phải lúc nào cũng cần hạ tầng riêng cho từng tenant. Quota công bằng và admission control có thể đủ. Với tenant có yêu cầu cô lập dữ liệu, pháp lý hoặc hiệu năng đặc biệt, có thể cần database, namespace hoặc account riêng.

### 3.6. Cô lập theo vùng hoặc availability zone

Phân vùng workload theo vùng giúp giới hạn ảnh hưởng của lỗi mạng hoặc hạ tầng ở một vùng. Tuy nhiên, cô lập vùng cần được thiết kế cùng replication, routing, failover, consistency và capacity dự phòng. Nếu mọi vùng cùng phụ thuộc một database hoặc control plane trung tâm, failure domain vẫn có thể vượt qua ranh giới vùng.

## 4. Thiết kế giới hạn và phân bổ năng lực

Cô lập chỉ hiệu quả khi giới hạn được tính dựa trên năng lực thật. Chia một pool thành bốn pool mà tổng giới hạn vẫn vượt capacity của dependency chỉ làm sự cố xuất hiện ở phía sau.

### 4.1. Tính tổng tài nguyên trước khi chia pool

Giả sử mỗi instance có các pool riêng. Tổng connection hoặc worker của dịch vụ là tổng giới hạn trên tất cả instance và workload:

\[
R_{total}=N_{instances}\times\sum_{i=1}^{k}R_i
\]

Trong đó (R_i) là giới hạn tài nguyên của pool thứ (i). Nếu autoscaling có thể tăng số instance, phải tính theo quy mô tối đa được phép, không chỉ số instance trung bình.

Ví dụ: 6 instance, mỗi instance có 24 connection cho giao dịch và 8 connection cho báo cáo. Tổng tối đa là:

\[
6\times(24+8)=192\text{ connections}
\]

Nếu database chỉ dành 160 connection cho ứng dụng, cấu hình này không an toàn dù mỗi pool riêng có vẻ nhỏ. Cần giảm giới hạn, phân bổ lại, dùng read replica hoặc dành headroom cho quản trị, migration và các dịch vụ khác.

### 4.2. Dành năng lực cho luồng quan trọng

Một thiết kế có thể dành một phần năng lực tối thiểu cho luồng quan trọng và giới hạn phần còn lại. Ví dụ, report worker chỉ được dùng tối đa 10% connection hoặc 4 worker; checkout được bảo đảm một pool riêng đủ cho tải dự kiến.

Phân bổ cần xem xét:

- Tải bình thường, tải đỉnh và burst.
- Số instance tối đa khi autoscaling.
- Năng lực tối đa của dependency và quota nhà cung cấp.
- Headroom cho retry hợp lệ, tác vụ quản trị và recovery.
- Tác động khi một pool hoặc instance bị lỗi.
- Công bằng giữa tenant và các nhóm nghiệp vụ.

Không nên dành toàn bộ capacity cho luồng quan trọng đến mức các luồng phụ không thể hoàn thành công việc cần thiết như cleanup, reconciliation hoặc xử lý dead-letter. Phân bổ phải cân bằng giữa ưu tiên và khả năng vận hành tổng thể.

### 4.3. Queue capacity và admission control

Queue có giới hạn hữu hạn. Khi đầy, hệ thống cần chính sách rõ: từ chối request, trả mã retryable, áp dụng backpressure, ghi nhận vào durable storage hoặc giảm chức năng. Queue vô hạn thường chỉ trì hoãn lỗi và có thể làm cạn memory hoặc disk.

Admission control quyết định có nhận thêm công việc hay không dựa trên năng lực hiện tại. Có thể dùng:

- Giới hạn request đang xử lý đồng thời.
- Rate limit theo client, tenant hoặc dependency.
- Queue length và queue age threshold.
- Từ chối sớm công việc ít ưu tiên khi gần cạn tài nguyên.
- Giảm payload hoặc tắt chức năng phụ trong chế độ suy giảm.

Phản hồi từ chối cần rõ ràng và có semantics phù hợp để client không retry vô hạn. Nếu trả lỗi retryable, cần hướng dẫn backoff hoặc `Retry-After` khi thích hợp.

### 4.4. Rejection policy và timeout

Khi pool đầy, cần quyết định cách xử lý tác vụ mới:

- Reject ngay để bảo vệ tài nguyên và phản hồi nhanh.
- Đưa vào queue có giới hạn và deadline.
- Chạy ở caller thread chỉ khi hành vi đó an toàn và không làm nghẽn luồng nhận request.
- Hạ ưu tiên hoặc trì hoãn công việc nền.

Không dùng queue vô hạn hoặc block vô thời hạn. Thời gian chờ phải nằm trong deadline tổng của request. Nếu caller chỉ còn 100 ms nhưng pool queue có thể chờ 30 giây, hệ thống sẽ giữ tài nguyên cho công việc không còn giá trị với người dùng.

## 5. Kết hợp bulkhead với các cơ chế chịu lỗi khác

Bulkhead là một phần của thiết kế chịu lỗi. Nó hoạt động tốt hơn khi kết hợp với timeout, retry có giới hạn, circuit breaker, rate limiting, backpressure và graceful degradation.

### 5.1. Timeout và deadline

Timeout giới hạn thời gian một thao tác có thể giữ tài nguyên. Mỗi lời gọi đến dependency cần timeout phù hợp với SLO và deadline của request. Cần phân biệt connect timeout, response/read timeout và tổng deadline. Nếu chỉ đặt timeout ở lớp ngoài, thread bên trong vẫn có thể bị giữ lâu nếu thao tác không được hủy đúng cách.

### 5.2. Circuit breaker

Circuit breaker ngăn tiếp tục gọi một dependency đang lỗi hoặc chậm vượt ngưỡng. Khi mở mạch, lời gọi mới được từ chối hoặc chuyển sang fallback thay vì tiếp tục chiếm connection và worker.

Bulkhead và circuit breaker giải quyết hai phần khác nhau: bulkhead giới hạn lượng tài nguyên mà một luồng có thể chiếm; circuit breaker ngăn lời gọi đến dependency đã có dấu hiệu không khỏe. Khi kết hợp, cần tránh để circuit breaker mở quá muộn sau khi pool đã cạn.

### 5.3. Retry có giới hạn và backoff

Retry có thể giúp vượt qua lỗi tạm thời, nhưng retry không kiểm soát sẽ làm tăng tải đúng lúc dependency yếu nhất. Chỉ retry lỗi có khả năng phục hồi và thao tác an toàn để thử lại; dùng backoff, jitter, số lần tối đa và deadline tổng. Không retry đồng thời ở mọi tầng mà không tính tổng số lần gọi.

### 5.4. Rate limiting và fairness

Rate limiting bảo vệ hệ thống khỏi burst hoặc một client gửi quá nhiều request. Quota theo tenant giúp ngăn noisy neighbor. Có thể dùng token bucket, leaky bucket hoặc quota theo cửa sổ thời gian tùy yêu cầu.

Rate limit toàn cục bảo vệ dependency nhưng có thể chặn cả khách hàng tốt nếu một tenant gây burst. Kết hợp quota theo tenant với giới hạn tổng thường giúp cân bằng công bằng và bảo vệ hệ thống.

### 5.5. Backpressure và graceful degradation

Backpressure báo cho upstream giảm tốc khi downstream không theo kịp. Graceful degradation giảm hoặc tắt chức năng phụ để bảo vệ luồng quan trọng, ví dụ tạm dừng export hoặc gửi notification chậm trong khi vẫn cho phép checkout.

Chế độ suy giảm cần được thiết kế trước: chức năng nào có thể tạm dừng, dữ liệu nào được lưu để xử lý sau, giới hạn thời gian và cách khôi phục. Không nên âm thầm bỏ dữ liệu hoặc trả thành công giả khi công việc chưa hoàn tất.

## 6. Ví dụ thiết kế bulkhead cho dịch vụ checkout

Giả sử checkout thực hiện ba nhóm công việc: xử lý đơn hàng, gọi payment provider và tạo báo cáo. Trước khi cô lập, tất cả dùng chung executor và HTTP connection pool. Khi payment provider chậm, worker bị giữ lâu; báo cáo và thao tác tra cứu đơn cũng phải chờ.

Một thiết kế mới có thể phân vùng:

```text
Checkout service
  ├── order-command-pool
  │     └── order-db-pool
  ├── payment-call-pool
  │     └── payment-http-pool
  ├── order-read-pool
  │     └── order-read-db-pool
  └── report-worker-pool
        └── reporting-queue / read-replica
```

Các nhóm có queue và giới hạn concurrency riêng. Report worker bị giới hạn thấp và có thể tạm dừng khi hệ thống gần bão hòa. Payment call có timeout và circuit breaker; khi dependency lỗi, request mới được xử lý theo chính sách rõ ràng thay vì giữ worker vô hạn. Order read có pool riêng để duy trì tra cứu khi payment provider gặp sự cố.

Một cấu hình minh họa:

```yaml
bulkheads:
  order_command:
    max_concurrent: 24
    queue_capacity: 48
    acquire_timeout_ms: 100
  payment_call:
    max_concurrent: 16
    queue_capacity: 24
    acquire_timeout_ms: 50
    request_timeout_ms: 1200
  order_read:
    max_concurrent: 20
    queue_capacity: 40
    acquire_timeout_ms: 100
  report_worker:
    max_concurrent: 3
    queue_capacity: 30
    reject_when_queue_full: true
```

Các con số chỉ minh họa, không phải khuyến nghị mặc định. Cần kiểm thử tải, tính tổng qua số instance và đối chiếu với capacity của database, payment provider và CPU. `queue_capacity` phải có đơn vị rõ nếu queue giới hạn theo byte hoặc message; cấu hình thật cần schema xác định.

Khi payment provider chậm, payment pool có thể đạt giới hạn và từ chối hoặc timeout các lời gọi mới. Điều này làm một phần giao dịch thanh toán bị ảnh hưởng, nhưng order read và report worker vẫn còn pool riêng. Nếu payment call và order command cùng chia sẻ database connection không giới hạn, sự cố vẫn có thể lan sang database; vì vậy cần kiểm tra các điểm chia sẻ còn lại.

## 7. Ví dụ triển khai trong ứng dụng

Một mô hình code minh họa có thể tạo executor riêng cho từng loại công việc. Ví dụ Java với `ThreadPoolExecutor`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class WorkPools {
    private final ThreadPoolExecutor paymentPool = new ThreadPoolExecutor(
        8,
        16,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(24),
        new ThreadPoolExecutor.AbortPolicy()
    );

    private final ThreadPoolExecutor reportPool = new ThreadPoolExecutor(
        1,
        3,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(30),
        new ThreadPoolExecutor.AbortPolicy()
    );

    public ThreadPoolExecutor paymentPool() {
        return paymentPool;
    }

    public ThreadPoolExecutor reportPool() {
        return reportPool;
    }

    public void shutdown() {
        paymentPool.shutdown();
        reportPool.shutdown();
    }
}
```

Đoạn code chỉ minh họa hai pool có giới hạn và queue hữu hạn. Ứng dụng thực tế cần quản lý lifecycle qua dependency injection hoặc component quản lý, đặt tên thread, xử lý rejection có ngữ nghĩa nghiệp vụ, timeout/deadline, graceful shutdown và metric. Không được nuốt `RejectedExecutionException` rồi trả thành công nếu tác vụ chưa được nhận.

Khi một tác vụ bị reject, API có thể trả lỗi quá tải phù hợp hoặc đưa công việc vào một queue durable nếu nghiệp vụ cho phép. Với tác vụ thanh toán, cần idempotency và trạng thái giao dịch rõ ràng để client không gửi lặp làm tạo giao dịch trùng.

## 8. Kiểm thử tính hiệu quả của cô lập

Không thể kết luận bulkhead hoạt động chỉ vì đã cấu hình nhiều pool. Cần tạo tình huống một luồng bị quá tải hoặc dependency bị chậm và xác minh các luồng còn lại vẫn giữ được năng lực đã cam kết.

### 8.1. Kịch bản thử nghiệm

| Kịch bản | Tác động được tạo | Điều cần xác minh |
|---|---|---|
| Payment provider chậm | Tăng response time hoặc timeout ở payment dependency | Payment pool đạt giới hạn có kiểm soát; order read vẫn đáp ứng |
| Report workload quá lớn | Gửi nhiều export hoặc truy vấn dài | Report queue bị giới hạn; API giao dịch không bị chiếm worker |
| Một tenant tạo burst | Tăng request/message từ một tenant | Quota tenant hoạt động; tenant khác còn năng lực tối thiểu |
| Database gần cạn connection | Giới hạn connection hoặc làm query chậm trong môi trường thử | Pool tách biệt không vượt tổng capacity; cảnh báo và timeout hoạt động |
| Queue consumer dừng | Dừng một nhóm consumer | Backlog có giới hạn, oldest age được cảnh báo, luồng khác không bị ảnh hưởng |
| Một worker bị treo | Tạo tác vụ chờ hoặc giữ tài nguyên trong giới hạn thử | Chỉ pool tương ứng bị suy giảm; shutdown và recovery có thể thực hiện |
| Một node bị mất | Tắt node hoặc mô phỏng mất node | Capacity còn lại đáp ứng mức tải đã định; không phá vỡ quota toàn cụm |

Các thử nghiệm phải chạy trong môi trường được phép, có ngưỡng dừng và không gây ảnh hưởng ngoài phạm vi. Khi kiểm thử phụ thuộc bên ngoài, dùng sandbox hoặc fault injection được nhà cung cấp hỗ trợ thay vì cố ý gây tải lên hệ thống thật.

### 8.2. Metric cần theo dõi

Theo dõi riêng cho từng bulkhead:

- Số worker đang hoạt động, idle và tối đa.
- Queue depth, queue age và tỷ lệ reject.
- Thời gian chờ lấy slot và thời gian thực thi.
- Timeout, cancellation, retry và circuit breaker state.
- Connection active/idle/pending theo pool.
- CPU, memory, thread count và saturation theo process/container.
- SLI/SLO theo luồng nghiệp vụ, tenant hoặc dependency.

Dashboard tổng thể có thể cho thấy dịch vụ còn khỏe trong khi một pool cụ thể đã cạn. Vì vậy, cần có metric theo từng miền cô lập và cảnh báo khi queue hoặc concurrency chạm ngưỡng.

### 8.3. Tiêu chí chấp nhận

Một thử nghiệm cô lập có thể được xem là đạt khi:

- Tải của một luồng không làm vượt giới hạn pool/queue đã định.
- Luồng bị ảnh hưởng có hành vi từ chối, timeout hoặc fallback rõ ràng.
- Các luồng quan trọng khác vẫn đáp ứng SLI/SLO trong ngưỡng đã thống nhất.
- Tổng connection, worker, CPU, memory và quota vẫn nằm trong capacity.
- Backlog có thể được xử lý sau khi dependency phục hồi, không tăng vô hạn.
- Cảnh báo chỉ ra đúng bulkhead và dependency bị ảnh hưởng.
- Runbook giúp đội trực xác định pool cạn, dừng workload hoặc khôi phục.
- Không có dữ liệu bị mất hoặc trạng thái nghiệp vụ sai do rejection/retry.

Nếu luồng quan trọng vẫn bị ảnh hưởng, hãy tìm failure domain dùng chung như database, thread scheduler, network, CPU hoặc queue backend. Thêm một pool mới mà không giải quyết điểm hội tụ không làm blast radius giảm đáng kể.

## 9. Vận hành và điều chỉnh bulkhead

Bulkhead cần được theo dõi và điều chỉnh khi workload, số instance hoặc dependency thay đổi. Một giới hạn phù hợp ở tải hiện tại có thể quá thấp sau khi tăng traffic hoặc quá cao khi autoscaling mở rộng.

### 9.1. Cảnh báo và runbook

Alert nên phân biệt:

- Pool đạt gần max concurrency trong thời gian kéo dài.
- Queue depth hoặc queue age vượt ngưỡng.
- Tỷ lệ reject hoặc timeout tăng.
- Connection pool hết slot hoặc thời gian chờ tăng.
- Một tenant liên tục chạm quota.
- Circuit breaker mở hoặc chuyển trạng thái liên tục.
- SLI/SLO của một luồng suy giảm trong khi luồng khác vẫn bình thường.

Runbook cần hướng dẫn kiểm tra pool/queue nào bị bão hòa, dependency liên quan, workload/tenant gây tải và các hành động an toàn. Có thể giảm hoặc tạm dừng tác vụ nền, hạ concurrency, giới hạn tenant, bật chế độ suy giảm hoặc chuyển traffic nếu đã được thiết kế và phê duyệt.

Không tăng giới hạn ngay khi pool đầy mà chưa kiểm tra dependency. Nếu database đã bão hòa, tăng pool chỉ làm tăng số connection tranh chấp và có thể kéo dài sự cố.

### 9.2. Điều chỉnh theo dữ liệu

Khi thay đổi giới hạn, xem xét:

- Throughput và latency của từng luồng.
- Tỷ lệ sử dụng pool và thời gian chờ.
- Tỷ lệ reject và công việc bị trì hoãn.
- Capacity dependency và tổng số instance.
- Tác động đến các luồng khác và chi phí hạ tầng.
- Hành vi khi một instance hoặc zone mất.

Thay đổi nên được thực hiện theo từng bước, có baseline, owner, rollback và xác minh. Tránh thay đổi đồng thời pool size, timeout, retry và autoscaling vì sẽ khó xác định nguyên nhân nếu kết quả xấu đi.

### 9.3. Xử lý backlog sau sự cố

Sau khi dependency phục hồi, queue có thể chứa lượng công việc lớn. Nếu mở toàn bộ consumer hoặc bỏ giới hạn để xử lý nhanh, backlog có thể tạo một đợt quá tải thứ hai. Cần tăng tốc xử lý theo từng bước, giữ giới hạn downstream và theo dõi oldest age, error rate, duplicate và idempotency.

Với công việc không còn giá trị sau một deadline, có thể cần expire hoặc dead-letter theo chính sách nghiệp vụ. Không tự động xóa message chỉ để làm queue giảm; phải bảo đảm dữ liệu và nghĩa vụ xử lý được bảo toàn.

## 10. Các giới hạn và đánh đổi của bulkhead

Cô lập làm tăng khả năng kiểm soát nhưng cũng tạo chi phí và độ phức tạp:

- Nhiều pool có thể giữ tài nguyên idle và giảm hiệu suất sử dụng tổng thể.
- Giới hạn quá thấp làm reject sớm dù hệ thống còn capacity ở nơi khác.
- Giới hạn quá cao không ngăn được dependency bị quá tải.
- Nhiều queue và pool làm tăng số metric, dashboard, alert và cấu hình cần duy trì.
- Pool riêng trong cùng process vẫn chia sẻ CPU, heap, garbage collector và runtime.
- Container riêng vẫn có thể chia sẻ node, network, storage hoặc control plane.
- Tách theo tenant quá chi tiết có thể làm tăng chi phí và khó quản lý vòng đời.
- Cô lập quá mạnh có thể cản trở chia sẻ capacity linh hoạt khi tải thay đổi.

Vì vậy, nên bắt đầu từ các luồng có mức độ quan trọng hoặc đặc tính tải khác biệt rõ, sau đó tăng mức cô lập khi dữ liệu cho thấy cần thiết. Với một số hệ thống, weighted fair queue hoặc quota có thể đủ; với workload quan trọng hoặc không tin cậy, process hoặc infrastructure boundary riêng có thể cần thiết.

## 11. Bằng chứng trong Operational Readiness Review

ORR cần xác minh rằng thiết kế bulkhead có mục đích rõ, giới hạn được tính toán và hành vi khi một luồng bị lỗi đã được thử nghiệm. Hồ sơ nên gồm:

| Bằng chứng | Nội dung cần xác nhận | Owner thường phù hợp |
|---|---|---|
| Workload/dependency map | Các luồng, mức độ quan trọng, tài nguyên và dependency dùng chung | Service Owner / Development |
| Thiết kế phân vùng | Pool, queue, quota, process/container hoặc node boundary | Development / Platform |
| Capacity calculation | Tổng worker, connection, memory, CPU và quota qua mọi instance | Platform / Performance Engineering |
| Cấu hình và giới hạn | Max concurrency, queue capacity, timeout, rejection và retry | Application Owner |
| Fault injection/test report | Kết quả khi một dependency hoặc luồng bị quá tải | Reliability / Performance Engineering |
| Dashboard | Metric theo từng bulkhead, queue, pool và SLI/SLO | Operations / Observability |
| Alert routing | Ngưỡng, người nhận, escalation và hành động | Operations |
| Runbook | Cách giảm tải, dừng job, xử lý backlog và khôi phục | Operations cùng Development |
| Quyết định ngoại lệ | Rủi ro còn lại, owner, biện pháp giảm thiểu và hạn | Service Owner / người có thẩm quyền |

### Checklist readiness

- [ ] Các luồng nghiệp vụ và mức độ ưu tiên đã được xác định.
- [ ] Đã lập bản đồ tài nguyên và dependency dùng chung.
- [ ] Luồng quan trọng có năng lực được bảo vệ phù hợp.
- [ ] Pool và queue có giới hạn hữu hạn, timeout và rejection policy rõ.
- [ ] Tổng tài nguyên qua số instance tối đa không vượt capacity dependency.
- [ ] Quota hoặc fairness ngăn một tenant/workload chiếm hết năng lực.
- [ ] Timeout, retry, circuit breaker và backpressure phối hợp theo deadline.
- [ ] Metric và alert theo dõi riêng từng bulkhead.
- [ ] Đã thử một luồng bị chậm/quá tải và xác minh luồng khác vẫn đạt tiêu chí.
- [ ] Runbook nêu cách xử lý pool cạn, backlog, noisy neighbor và dependency failure.
- [ ] Có kế hoạch xử lý backlog sau khi dependency phục hồi.
- [ ] Các giới hạn và giả định được rà soát khi tải hoặc kiến trúc thay đổi.

Nếu thiếu bằng chứng cho một luồng quan trọng, không nên suy ra rằng cô lập hoạt động chỉ từ cấu hình. Có thể cần thêm fault injection, kiểm thử tải hoặc giới hạn rollout trước khi xác nhận readiness.

## 12. Những sai lầm thường gặp

- **Chỉ tách thread pool:** connection, queue hoặc database vẫn dùng chung và có thể trở thành điểm nghẽn chung. Theo dõi toàn bộ chuỗi tài nguyên.
- **Dùng queue không giới hạn:** backlog chuyển thành memory/disk exhaustion. Đặt capacity và chính sách khi queue đầy.
- **Tạo pool quá lớn:** tổng worker hoặc connection vượt capacity dependency. Tính theo số instance tối đa và headroom.
- **Không có rejection policy:** pool đầy khiến request chờ vô hạn hoặc bị mất không có dấu vết. Xác định semantics từ chối và retry.
- **Coi circuit breaker thay thế bulkhead:** breaker bảo vệ dependency khi lỗi, nhưng không tự phân bổ tài nguyên giữa các luồng.
- **Coi bulkhead thay thế timeout:** tác vụ vẫn có thể giữ slot lâu nếu không có deadline và cancellation phù hợp.
- **Không tính noisy neighbor:** một tenant hoặc producer có thể chiếm queue và quota. Dùng quota và fairness theo phạm vi phù hợp.
- **Không thử sự cố:** cấu hình riêng chưa chứng minh blast radius thực sự được giới hạn. Cần fault injection có kiểm soát.
- **Tăng giới hạn khi pool đầy:** có thể chuyển sự cố xuống database hoặc dependency. Kiểm tra nơi bão hòa trước khi tăng.
- **Không quản lý backlog sau phục hồi:** mở toàn bộ consumer có thể tạo quá tải lần hai. Drain backlog theo tốc độ an toàn.
- **Không có owner cho từng pool:** khi pool cạn, đội trực không biết ai điều chỉnh và ai chịu trách nhiệm. Gắn owner và runbook cho từng miền.

Cô lập tài nguyên có hiệu quả khi các luồng có ranh giới năng lực rõ, giới hạn được tính theo capacity thực và hành vi quá tải có thể dự đoán. Khi kết hợp bulkhead với timeout, retry có giới hạn, circuit breaker, rate limiting và backpressure, dịch vụ có thể giữ cho lỗi ở một dependency hoặc workload không dễ lan sang toàn bộ hệ thống. Bằng chứng từ kiểm thử và telemetry giúp đội vận hành xác nhận blast radius, bảo vệ SLI/SLO và đưa ra quyết định readiness có căn cứ.
