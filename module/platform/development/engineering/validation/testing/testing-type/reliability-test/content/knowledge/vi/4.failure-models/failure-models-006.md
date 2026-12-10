# Lỗi trong tiến trình, host, dependency, mạng và dữ liệu

*Chương: Mô hình lỗi*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, kiểm thử độ tin cậy xem dịch vụ duy trì chất lượng ra sao khi tải tăng, thành phần dừng hoạt động, dependency suy giảm, mạng bị gián đoạn hoặc dữ liệu không còn đúng. Sau khi hiểu chuỗi fault, error và failure, bước tiếp theo là nhận diện **miền phát sinh lỗi** để xây dựng kịch bản có thể quan sát, kiểm soát và lặp lại.

Một dịch vụ thường phụ thuộc vào nhiều lớp: tiến trình ứng dụng chạy trên host, giao tiếp qua mạng, gọi database hoặc message broker, rồi đọc và ghi dữ liệu. Lỗi ở một lớp có thể biểu hiện ở lớp khác. Ví dụ, API timeout có thể do tiến trình bị treo, host thiếu tài nguyên, database chậm hoặc kết nối mạng bị phân vùng. Vì vậy, bài kiểm thử cần xác định điểm inject, tín hiệu xác nhận, hành vi mong đợi và bằng chứng phục hồi cho từng miền.

## 1. Bản đồ các miền lỗi

Năm miền chính trong bài học:

1. **Tiến trình (process):** ứng dụng hoặc worker bị crash, treo, hết tài nguyên nội bộ, khởi động lặp hoặc dừng không đúng cách.
2. **Host:** máy ảo, máy vật lý, container host, hệ điều hành hoặc tài nguyên hạ tầng gặp lỗi.
3. **Dependency:** database, cache, message broker, dịch vụ nội bộ hoặc API bên ngoài không đáp ứng hợp đồng.
4. **Mạng (network):** kết nối chậm, mất gói, phân vùng, DNS lỗi, TLS hoặc định tuyến không hoạt động.
5. **Dữ liệu (data):** dữ liệu bị mất, hỏng, cũ, trùng, sai thứ tự, sai schema hoặc không nhất quán giữa các bản sao.

~~~mermaid
flowchart TD
    U["Client / người dùng"] --> G["Gateway / service"]
    G --> P["Tiến trình ứng dụng"]
    P --> H["Host / runtime / OS"]
    P --> N["Mạng"]
    N --> D["Dependency"]
    D --> DB["Database / cache / broker"]
    DB --> V["Dữ liệu được lưu và đồng bộ"]
    P --> O["Metrics / logs / traces"]
    H --> O
    N --> O
    D --> O
    V --> O
~~~

Sơ đồ thể hiện các lớp thường gặp trong một dịch vụ. Trong thực tế, gateway, host và dependency có thể phân tán trên nhiều vùng. Một lỗi có thể đi qua nhiều lớp trước khi trở thành failure mà người dùng nhìn thấy.

| Miền lỗi | Ví dụ điều kiện bất thường | Biểu hiện có thể thấy | Câu hỏi trọng tâm |
|---|---|---|---|
| Tiến trình | Crash, deadlock, OOM, thread pool cạn | Process restart, request treo hoặc lỗi | Ứng dụng có tự phục hồi và giữ đúng trạng thái không? |
| Host | Node mất điện, disk lỗi, CPU steal, kernel hoặc runtime bất thường | Nhiều process cùng mất kết nối, node không healthy | Lỗi có được cô lập trong failure domain dự kiến không? |
| Dependency | Database chậm, broker unavailable, API ngoài throttling | Timeout, retry, queue tăng, fallback | Dịch vụ chính có giới hạn tác động và giữ hợp đồng không? |
| Mạng | Packet loss, latency, partition, DNS lỗi | Kết nối chập chờn, timeout, lỗi phân vùng | Hệ thống xử lý được kết nối không ổn định và trạng thái không chắc chắn không? |
| Dữ liệu | Corruption, mất bản ghi, stale read, duplicate | Kết quả sai, sai lệch đối soát, không khôi phục được | Dữ liệu có giữ được tính toàn vẹn và phục hồi trong RPO không? |

Không nên kết luận miền lỗi chỉ từ một triệu chứng. Một process không phản hồi có thể do deadlock, host bị quá tải hoặc dependency khiến tất cả worker chờ vô hạn. Hãy kết hợp metric ở nhiều lớp với log, trace và sự kiện hạ tầng theo cùng một timeline.

## 2. Lỗi trong tiến trình ứng dụng

Tiến trình là đơn vị thực thi ứng dụng hoặc worker. Lỗi trong tiến trình thường ảnh hưởng trực tiếp đến request đang xử lý, trạng thái trong bộ nhớ, pool kết nối và khả năng nhận công việc mới.

### 2.1. Crash và dừng đột ngột

Crash xảy ra khi process kết thúc ngoài dự kiến, ví dụ do exception không được xử lý, lỗi runtime, bị hệ điều hành chấm dứt hoặc container bị dừng. Request đang xử lý có thể thất bại; message đang tiêu thụ có thể được giao lại tùy cơ chế acknowledgement.

Những điều cần kiểm tra:

- Health check và bộ điều phối có phát hiện process dừng không?
- Process mới có khởi động trong thời gian cho phép không?
- Readiness chỉ được bật sau khi dependency và trạng thái cần thiết đã sẵn sàng chưa?
- Request hoặc message đang dang dở có được xử lý lại an toàn không?
- Restart có làm mất dữ liệu chỉ tồn tại trong bộ nhớ không?
- Có restart loop do nguyên nhân gốc chưa được xử lý không?

Một process khởi động lại thành công chưa chứng minh dịch vụ đã phục hồi. Cần xác nhận request mới được phục vụ, queue được tiêu thụ, trạng thái nghiệp vụ đúng và không có giao dịch bị mất hoặc xử lý trùng.

### 2.2. Treo, deadlock và starvation

**Hang** là trạng thái process còn sống nhưng không tạo tiến triển hữu ích. **Deadlock** xảy ra khi các luồng hoặc tác vụ chờ tài nguyên lẫn nhau theo chu trình khiến không bên nào tiếp tục. **Starvation** xảy ra khi một luồng công việc liên tục không được cấp tài nguyên cần thiết.

Ví dụ:

- Một worker giữ lock trong lúc chờ phản hồi từ dependency.
- Hai luồng lấy lock theo thứ tự ngược nhau.
- Thread pool bị chiếm bởi tác vụ chờ I/O lâu, khiến request mới không có worker.
- Một hàng đợi ưu tiên cao liên tục chiếm tài nguyên khiến tác vụ nền không được xử lý.

Dấu hiệu cần quan sát gồm số thread hoạt động và chờ, thời gian chờ lock, số request đang xử lý, độ sâu queue, CPU usage và tiến độ hoàn tất. CPU thấp không loại trừ deadlock: process có thể gần như không dùng CPU nhưng mọi luồng đều đang chờ.

Kịch bản kiểm thử cần xác định rõ điều kiện gây chờ, thời gian quan sát, ngưỡng phát hiện và cách dừng. Tiêu chí đạt có thể yêu cầu watchdog phát hiện tình trạng không tiến triển, request kết thúc theo deadline và tài nguyên được giải phóng.

### 2.3. Cạn tài nguyên bên trong process

Một process có thể tiếp tục chạy nhưng dần mất khả năng xử lý do:

- Memory leak hoặc bộ nhớ tăng không giới hạn.
- File descriptor hoặc socket bị giữ mà không đóng.
- Connection pool, thread pool hoặc worker pool bị cạn.
- Bộ nhớ heap tăng khiến garbage collection diễn ra thường xuyên hoặc kéo dài.
- Buffer hoặc queue trong bộ nhớ tăng vượt giới hạn.
- Handle hoặc tài nguyên runtime không được giải phóng.

Bài soak test nên theo dõi xu hướng qua nhiều cửa sổ thời gian. So sánh mức nền, mức sử dụng trong steady-state và trạng thái sau khi giảm tải. Một chỉ số tăng khi tải tăng chưa chắc là leak; dấu hiệu đáng quan tâm là tài nguyên không trở về mức ổn định sau khi tải giảm hoặc tăng dần qua các chu kỳ tương đương.

### 2.4. Khởi động và dừng không đúng cách

Quá trình shutdown có thể bị gián đoạn trước khi request hoặc message đang xử lý hoàn tất. Quá trình startup có thể nhận traffic quá sớm khi cache, schema, kết nối hoặc consumer chưa sẵn sàng.

Cần kiểm tra:

- Readiness và liveness có mục đích riêng, ngưỡng và timeout phù hợp không?
- Khi nhận tín hiệu shutdown, process có ngừng nhận việc mới và hoàn tất hoặc nhả công việc đang xử lý không?
- Message chưa xác nhận có được giao lại theo semantics đã chọn không?
- Thời gian graceful shutdown có phù hợp với deadline của nền tảng không?
- Khi startup lỗi một dependency, process retry có giới hạn hay restart liên tục?
- Rolling restart có làm giảm capacity xuống dưới mức cần thiết không?

Không nên chỉ kiểm tra process có PID hoặc container ở trạng thái running. Trạng thái sẵn sàng cần gắn với khả năng hoàn thành luồng nghiệp vụ.

### 2.5. Ma trận kiểm thử process

| Fault được mô phỏng | Error cần theo dõi | Failure cần kiểm tra | Bằng chứng phục hồi |
|---|---|---|---|
| Dừng một process | Request dang dở, worker mất | Request lỗi hoặc message mất/trùng | Process mới ready, request và message được xử lý đúng |
| Treo worker | Queue tăng, thread chờ lâu | Deadline hoặc SLA xử lý bị vi phạm | Worker tiến triển lại, queue được xả |
| Tăng tiêu thụ bộ nhớ | Heap và GC tăng | OOM hoặc latency tăng mạnh | Tài nguyên ổn định sau tải, process không restart lặp |
| Cạn connection pool | Wait time và pool saturation tăng | Request timeout | Pool được giải phóng, luồng mới hoạt động |
| Shutdown giữa tác vụ | Tác vụ đang xử lý bị ngắt | Giao dịch dở dang hoặc message mất | Retry an toàn, trạng thái nghiệp vụ nhất quán |

## 3. Lỗi ở host và hạ tầng

Host là môi trường cung cấp CPU, bộ nhớ, lưu trữ, hệ điều hành và kết nối cho một hoặc nhiều process. Một host failure có thể ảnh hưởng đồng thời nhiều process, container hoặc dịch vụ được đặt cùng node.

### 3.1. Mất host hoặc node

Host có thể mất nguồn, mất kết nối quản trị, bị kernel panic, bị thu hồi máy ảo hoặc bị loại khỏi cluster. Các process trên host có thể biến mất cùng lúc.

Kiểm thử nên trả lời:

- Bộ điều phối có phát hiện node không còn khả dụng không?
- Workload có được lên lịch lại ở host khác không?
- Có đủ capacity dự phòng để tiếp nhận workload không?
- Load balancer có ngừng gửi traffic đến node lỗi không?
- Dữ liệu local hoặc volume gắn với host được xử lý thế nào?
- Các tác vụ đang chạy có thể tiếp tục, cần retry hay phải phục hồi từ checkpoint?

Nếu tất cả replica tập trung trong cùng một host hoặc cùng một failure domain, mất một host có thể làm mất toàn bộ dịch vụ dù số replica lớn. Cần kiểm tra vị trí triển khai thực tế và mức độc lập của các bản sao.

### 3.2. CPU, bộ nhớ và áp lực tài nguyên

CPU saturation có thể làm tăng queue và latency. Memory pressure có thể khiến host swap mạnh, runtime bị OOM kill hoặc kernel chấm dứt process. CPU steal trong môi trường ảo hóa cũng có thể làm thời gian xử lý tăng dù CPU utilization bên trong guest không phản ánh đầy đủ.

Theo dõi đồng thời:

- CPU usage, CPU throttling, run queue và thời gian chờ CPU.
- Memory working set, heap, swap, page fault và sự kiện OOM.
- I/O wait, disk latency, throughput và dung lượng còn lại.
- Số process, thread, file descriptor và socket trên host.
- Số workload cùng chia sẻ tài nguyên và mức độ tranh chấp.

Kịch bản quá tải cần tăng tải theo từng bước, có giới hạn và điều kiện dừng. Mục tiêu là xác minh cơ chế admission control, autoscaling, backpressure hoặc degraded mode. Không nên để thử nghiệm làm cạn tài nguyên của host dùng chung ngoài phạm vi đã xác định.

### 3.3. Lỗi lưu trữ và filesystem

Lỗi lưu trữ có thể xuất hiện dưới dạng latency cao, read/write error, filesystem chuyển sang read-only, volume mất kết nối hoặc hết dung lượng. Các biểu hiện này ảnh hưởng cả ứng dụng và database.

Cần phân biệt:

- **Capacity exhaustion:** hết dung lượng hoặc inode.
- **I/O degradation:** thao tác đọc/ghi chậm, latency không ổn định.
- **I/O error:** thao tác thất bại hoặc dữ liệu không thể đọc.
- **Volume detach/loss:** process không còn nhìn thấy volume.
- **Filesystem state:** filesystem chuyển trạng thái bảo vệ hoặc cần kiểm tra.

Kiểm thử có thể dùng volume thử nghiệm, dữ liệu tổng hợp và mô phỏng latency hoặc lỗi I/O ở phạm vi cô lập. Xác minh ứng dụng phát hiện lỗi ghi, không báo thành công giả, giữ lại bằng chứng và khôi phục dữ liệu theo quy trình đã định.

### 3.4. Đồng hồ và thời gian hệ thống

Clock skew hoặc thay đổi thời gian hệ thống có thể ảnh hưởng token hết hạn, lease, chứng thư, thứ tự sự kiện, scheduler và đối soát log. Thời gian không đồng bộ cũng khiến việc dựng timeline incident sai lệch.

Cần kiểm tra:

- Các host đồng bộ thời gian theo nguồn được quản lý.
- Timestamp trong log, trace và event có timezone và độ chính xác rõ.
- Lease và timeout không phụ thuộc vào đồng hồ wall-clock sai cách.
- Token hoặc certificate không bị từ chối do clock lệch ngoài dự kiến.
- Các phép đo RTO/RPO sử dụng nguồn thời gian nhất quán.

Khi kiểm thử, chỉ mô phỏng lệch thời gian trong môi trường thử nghiệm được cô lập. Không thay đổi đồng hồ trên host dùng chung vì có thể ảnh hưởng nhiều workload và hệ thống phụ thuộc.

## 4. Lỗi ở dependency

Dependency là thành phần mà dịch vụ cần gọi hoặc dựa vào để hoàn thành nghiệp vụ. Dependency có thể thuộc cùng hệ thống, do nhóm khác quản lý hoặc do nhà cung cấp bên ngoài vận hành.

Một dependency có thể gặp lỗi toàn phần hoặc suy giảm một phần. Ví dụ database vẫn nhận kết nối nhưng truy vấn ghi bị chậm; cache hoạt động nhưng trả dữ liệu cũ; API ngoài phản hồi nhưng giới hạn quota khiến một số request bị từ chối.

### 4.1. Database

Các failure mode thường gặp:

- Database unavailable hoặc từ chối kết nối.
- Query latency tăng do lock contention, truy vấn nặng hoặc I/O.
- Connection limit bị chạm.
- Primary failover khiến kết nối cũ bị ngắt.
- Replica lag làm read-after-write không đạt yêu cầu.
- Transaction timeout hoặc trạng thái commit không rõ với client.
- Schema hoặc migration không tương thích giữa các phiên bản ứng dụng.

Khi kiểm thử, theo dõi connection pool, query latency, lock wait, transaction outcome, replication lag và kết quả nghiệp vụ. Đặc biệt, nếu client mất kết nối khi commit, ứng dụng có thể không biết giao dịch đã được ghi hay chưa. Retry phải dựa trên idempotency hoặc cơ chế truy vấn trạng thái để tránh tạo giao dịch trùng.

### 4.2. Cache

Cache failure có thể là cache unavailable, miss rate tăng đột ngột, dữ liệu stale, eviction quá nhiều hoặc cache stampede khi nhiều request cùng tải lại một khóa.

Cần kiểm tra:

- Dịch vụ có thể tiếp tục với nguồn dữ liệu chính khi cache mất không?
- Cache miss có tạo tải dồn dập lên database không?
- Dữ liệu stale có vượt giới hạn nhất quán đã cam kết không?
- Cache invalidation có diễn ra sau cập nhật dữ liệu không?
- Fallback có giới hạn concurrency và thời gian chờ không?

Một fallback đọc thẳng database có thể giữ chức năng hoạt động trong sự cố ngắn, nhưng cũng có thể làm database quá tải nếu mọi request đồng loạt bỏ cache. Vì vậy, phải kiểm tra cả cơ chế fallback và tác động thứ cấp.

### 4.3. Message broker và hệ thống xử lý bất đồng bộ

Broker có thể unavailable, từ chối publish, consumer lag, phân phối message trùng hoặc redeliver message sau khi consumer chết. Message độc hại hoặc sai schema có thể trở thành poison message khiến một partition bị kẹt.

Các kiểm tra quan trọng:

- Publish acknowledgement phản ánh đúng mức độ bền vững cần thiết.
- Consumer chỉ xác nhận message sau khi xử lý đạt trạng thái yêu cầu.
- Retry có giới hạn và có backoff.
- Dead-letter queue có quy trình giám sát và xử lý.
- Message được xử lý lặp không tạo tác dụng phụ trùng.
- Ordering và partition key đáp ứng yêu cầu nghiệp vụ.
- Backlog có thể được xả trong thời hạn phục hồi dự kiến.

Đo queue depth chưa đủ; cần đo cả tuổi message lâu nhất, tốc độ đến, tốc độ xử lý và thời gian dự kiến để xả backlog.

### 4.4. API hoặc dịch vụ bên ngoài

Dịch vụ bên ngoài có thể trả 429 do quota, 5xx, timeout, phản hồi sai schema, thay đổi contract hoặc chậm hơn SLA. Lỗi có thể xảy ra theo tenant, vùng hoặc loại request.

Cần xác định:

- Timeout và deadline tổng thể của luồng nghiệp vụ.
- Retry có tôn trọng Retry-After hoặc giới hạn nhà cung cấp không?
- Circuit breaker có ngăn retry storm không?
- Dữ liệu hoặc kết quả fallback có được đánh dấu rõ không?
- Khi provider phục hồi, hệ thống có xử lý backlog và đối soát các giao dịch chưa rõ kết quả không?
- Có cách tra cứu trạng thái giao dịch trước khi gửi lại thao tác không?

Không nên tính một API bên ngoài là “đã thành công” chỉ vì kết nối TCP hoặc TLS được thiết lập. Cần xác minh kết quả ở cấp hợp đồng nghiệp vụ.

### 4.5. Ma trận kiểm thử dependency

| Dependency | Fault có thể inject | Tín hiệu quan sát | Hành vi mong đợi |
|---|---|---|---|
| Database | Latency, connection refusal, failover, replica lag | Pool wait, query latency, transaction status, lag | Deadline hữu hạn, retry an toàn, dữ liệu được đối soát |
| Cache | Unavailable, miss storm, stale value | Hit/miss rate, origin load, stale read | Fallback có giới hạn, dữ liệu theo đúng mức cam kết |
| Broker | Publish failure, consumer pause, redelivery | Publish error, queue age, consumer lag | Message không mất, xử lý lặp an toàn, backlog phục hồi |
| API ngoài | Timeout, 429, 5xx, schema change | Dependency latency, status, retry count | Backoff, circuit breaker, trạng thái giao dịch rõ |
| Dịch vụ nội bộ | Instance loss, degraded response | Trace liên dịch vụ, error rate, saturation | Lỗi được cô lập, luồng độc lập vẫn phục vụ |

## 5. Lỗi mạng và giao tiếp giữa các thành phần

Mạng là lớp vận chuyển giữa client, service và dependency. Một kết nối không ổn định có thể làm hệ thống không biết request đã tới nơi hay kết quả đã được commit. Đây là nguồn gốc phổ biến của trạng thái không chắc chắn và retry trùng.

### 5.1. Latency, jitter và packet loss

- **Latency:** thời gian truyền và xử lý qua mạng tăng.
- **Jitter:** latency dao động mạnh giữa các lần truyền.
- **Packet loss:** một phần packet bị mất và phải truyền lại hoặc kết nối thất bại.
- **Reordering:** packet đến không theo thứ tự gửi, cần được giao thức xử lý.
- **Bandwidth saturation:** băng thông bị chiếm hết, làm tăng queue và thời gian truyền.

Kịch bản nên đo latency theo percentile, packet loss, retransmission, throughput và thời gian hoàn thành nghiệp vụ. Độ trễ trung bình có thể che giấu các đợt jitter làm p99 vượt deadline.

### 5.2. Network partition và kết nối bất đối xứng

**Network partition** xảy ra khi các nhóm node không thể giao tiếp với nhau hoặc chỉ giao tiếp được theo một chiều. Trong hệ thống phân tán, một node bị cô lập có thể vẫn chạy và tin rằng nó đang giữ vai trò hợp lệ.

Rủi ro gồm:

- Hai node cùng nhận mình là leader.
- Hai phía chấp nhận ghi khác nhau.
- Quorum không đạt nên một số thao tác phải từ chối.
- Heartbeat mất khiến hệ thống đánh dấu node khỏe thành lỗi.
- Sau khi mạng nối lại, dữ liệu giữa các phía cần đồng bộ và giải quyết xung đột.

Kiểm thử cần xác minh chính sách nhất quán và khả dụng đã chọn. Không thể yêu cầu mọi phía luôn chấp nhận ghi trong mọi network partition mà vẫn bảo đảm mọi thuộc tính nhất quán mạnh. Hợp đồng cần xác định phía nào được quyền ghi, thao tác nào bị từ chối hoặc chuyển sang degraded mode, và cách đồng bộ sau khi kết nối trở lại.

### 5.3. DNS, định tuyến và TLS

Lỗi mạng ở lớp tên miền hoặc bảo mật thường bị nhầm với dependency unavailable:

- DNS lookup chậm, trả địa chỉ cũ hoặc không phân giải được.
- Route hoặc security group chặn một phần luồng kết nối.
- Chứng thư TLS hết hạn, sai hostname hoặc chuỗi chứng thư không hợp lệ.
- Connection pool giữ địa chỉ IP cũ sau khi endpoint thay đổi.
- Kết nối chỉ lỗi từ một subnet hoặc một vùng.

Cần kiểm tra DNS resolution time, lỗi handshake, certificate validity, connection reset và sự khác nhau giữa các vùng. Không tắt xác minh TLS để làm bài kiểm thử “pass”; hãy mô phỏng lỗi chứng thư trong môi trường thử và xác minh client từ chối kết nối theo chính sách.

### 5.4. Bài kiểm thử mạng cần xác định gì?

| Điều kiện | Tín hiệu | Kết quả cần xác minh |
|---|---|---|
| Tăng latency | p95/p99, timeout, queue wait | Deadline được tôn trọng, không giữ tài nguyên vô hạn |
| Packet loss | Retransmission, connection reset, request error | Kết nối phục hồi hoặc lỗi được báo rõ |
| Partition | Heartbeat, quorum, leader state | Không có split-brain; thao tác theo đúng consistency policy |
| DNS failure | Lookup error, stale endpoint | Failover endpoint và cache DNS hoạt động đúng |
| TLS failure | Handshake error, certificate validation | Kết nối bị từ chối an toàn, cảnh báo có ngữ cảnh |
| Băng thông bão hòa | Throughput, network queue, latency | Backpressure và giới hạn tải ngăn lan truyền |

## 6. Lỗi dữ liệu và tính toàn vẹn

Dữ liệu là kết quả lâu dài mà nhiều dịch vụ phụ thuộc. Một hệ thống có thể trở lại trạng thái healthy sau sự cố nhưng vẫn chứa dữ liệu sai. Vì vậy, kiểm thử độ tin cậy phải xác minh dữ liệu trước, trong và sau failure.

### 6.1. Các dạng lỗi dữ liệu

**Mất dữ liệu (data loss):** một bản ghi hoặc thay đổi đã được xác nhận nhưng không còn tồn tại sau sự cố hoặc phục hồi.

**Hỏng dữ liệu (corruption):** nội dung bị thay đổi ngoài ý muốn, không thể giải mã, sai checksum hoặc vi phạm schema.

**Dữ liệu cũ (stale data):** thành phần đọc một phiên bản cũ hơn mức nhất quán được cam kết.

**Dữ liệu trùng (duplication):** cùng một thao tác nghiệp vụ tạo nhiều bản ghi hoặc tác dụng phụ.

**Sai thứ tự (reordering):** sự kiện được xử lý theo thứ tự khác với yêu cầu nghiệp vụ.

**Ghi một phần (partial write):** một phần cập nhật thành công trong khi phần còn lại thất bại, làm trạng thái tổng thể không hợp lệ.

**Schema incompatibility:** producer và consumer hoặc các phiên bản ứng dụng hiểu cấu trúc dữ liệu khác nhau.

**Replica divergence:** các bản sao không hội tụ hoặc hội tụ về trạng thái sai sau khi kết nối lại.

### 6.2. Bất biến nghiệp vụ và đối soát

Để phát hiện lỗi dữ liệu, cần xác định các invariant — điều kiện luôn phải đúng theo nghiệp vụ. Ví dụ:

- Một payment ID chỉ có một kết quả ghi nhận cuối cùng.
- Tổng số lượng phân bổ không vượt số lượng tồn kho.
- Một order đã xác nhận phải có các dòng chi tiết hợp lệ.
- Tổng debit và credit trong một giao dịch kế toán phải cân bằng.
- Một message có cùng idempotency key không tạo tác dụng phụ lần hai.
- Mỗi sự kiện đã xác nhận được lưu hoặc có thể truy vết theo chính sách lưu trữ.

Đối soát nên so sánh nguồn sự thật với các bản sao hoặc kết quả dẫn xuất. Cần xác định khóa đối chiếu, khoảng thời gian, quy tắc xử lý giao dịch đang pending và cách phân loại chênh lệch. Không chỉ đếm tổng số dòng; hai bảng có cùng số dòng vẫn có thể chứa bản ghi sai hoặc thiếu/thừa bù trừ nhau.

### 6.3. Backup, restore và RPO

Backup chỉ là bằng chứng có thể khôi phục khi đã thực hiện restore và xác minh dữ liệu. Cần kiểm tra:

- Backup hoàn tất và có metadata nhận diện phiên bản, thời điểm, phạm vi.
- Restore có thể thực hiện trong môi trường mục tiêu.
- Dữ liệu sau restore vượt qua checksum, schema và invariant nghiệp vụ.
- Điểm phục hồi cuối cùng đáp ứng RPO.
- Thời gian khôi phục dịch vụ và dữ liệu đáp ứng RTO.
- Các giao dịch phát sinh sau snapshot được xử lý theo quy trình replay hoặc đối soát.

RPO đo lượng dữ liệu tối đa có thể mất theo mục tiêu. Với dữ liệu giao dịch, hãy xác định mốc commit hoặc sequence number cuối cùng còn tồn tại, rồi so sánh với thời điểm sự cố. RTO cần được đo đến lúc luồng nghiệp vụ hoạt động đúng, không chỉ đến lúc database process khởi động.

### 6.4. Kiểm thử nhất quán trong điều kiện lỗi

Một bài kiểm thử có thể thực hiện chuỗi nghiệp vụ đại diện:

1. Ghi một bản ghi có định danh duy nhất.
2. Đọc lại từ các đường đọc được hỗ trợ.
3. Tạo cập nhật hoặc sự kiện tiếp theo.
4. Mô phỏng mất kết nối, retry hoặc failover trong thời điểm đã chọn.
5. Đọc lại từ primary, replica hoặc API nghiệp vụ.
6. Đối soát bản ghi, trạng thái và tác dụng phụ.
7. Xác minh không có mất, trùng hoặc sai thứ tự vượt ngoài hợp đồng.

Ghi nhận request ID, idempotency key, transaction ID, message ID và timestamp để nối các bước. Khi kết quả của một thao tác chưa rõ vì client mất kết nối, cần tra cứu trạng thái trước khi retry thao tác không idempotent.

## 7. Lỗi kết hợp và failure lan truyền qua nhiều miền

Trong thực tế, incident lớn thường không nằm gọn trong một miền. Ví dụ:

- Network latency làm database call chậm.
- Process giữ connection lâu và pool cạn.
- Retry làm request tăng đột biến.
- Host CPU bị bão hòa.
- Message backlog tăng và dữ liệu cập nhật trễ.
- Người dùng nhận timeout hoặc trạng thái giao dịch không xác định.

~~~mermaid
flowchart TD
    A["Network latency tăng"] --> B["Dependency call chậm"]
    B --> C["Process giữ connection"]
    C --> D["Pool và thread pool cạn"]
    D --> E["Retry làm tải tăng"]
    E --> F["Host saturation"]
    F --> G["Request timeout / failure"]
    E --> H["Message backlog"]
    H --> I["Dữ liệu cập nhật trễ"]
    G --> J["Incident ảnh hưởng SLI/SLO"]
    I --> J
    J --> K["Khôi phục và đối soát dữ liệu"]
~~~

Khi phân tích sự cố, hãy tìm **điểm khởi phát**, **cơ chế khuếch đại**, **failure quan sát được** và **điều kiện kéo dài phục hồi**. Không giả định thành phần phát cảnh báo đầu tiên là nguyên nhân gốc. Ví dụ, CPU cao có thể chỉ là hậu quả của retry storm bắt nguồn từ dependency timeout.

### 7.1. Failure domain và common-cause failure

Failure domain là phạm vi thành phần có thể cùng bị ảnh hưởng bởi một sự cố. Có thể phân tích theo:

- Process hoặc container.
- Host hoặc node.
- Rack, availability zone hoặc region.
- Network segment, DNS hoặc control plane.
- Dependency dùng chung.
- Tài khoản, quota hoặc cấu hình dùng chung.
- Kho dữ liệu, backup system hoặc key management.

Nhiều replica chỉ tăng khả năng chịu lỗi khi chúng đủ độc lập ở những miền quan trọng. Nếu tất cả replica dùng cùng một network route, cùng một database hoặc cùng một cấu hình sai, một common-cause fault có thể làm cả cụm thất bại.

Khi thiết kế bài kiểm thử, hãy lập sơ đồ dependency và đánh dấu các thành phần dùng chung. Kiểm tra từng miền trước, sau đó chọn một số tình huống kết hợp có căn cứ từ rủi ro thực tế.

## 8. Thiết kế ma trận kiểm thử theo miền lỗi

Ma trận giúp bảo đảm mỗi bài kiểm thử có mục tiêu, phạm vi và bằng chứng rõ. Không cần chạy tất cả tình huống cùng lúc; hãy ưu tiên theo mức độ ảnh hưởng, khả năng xảy ra và khả năng phát hiện.

| ID | Miền | Fault mô phỏng | Failure cần quan sát | Tiêu chí phục hồi |
|---|---|---|---|---|
| PROC-01 | Process | Dừng một worker khi đang xử lý | Request/message dang dở | Retry an toàn, không mất/trùng, worker mới ready |
| PROC-02 | Process | Worker bị treo | Queue age tăng, deadline vi phạm | Watchdog phát hiện, worker phục hồi, backlog xả |
| HOST-01 | Host | Một node mất khả dụng | Capacity giảm, traffic lỗi | Workload được lên lịch lại trong RTO |
| HOST-02 | Host | Disk latency hoặc dung lượng thấp trong môi trường thử | Ghi chậm hoặc thất bại | Không báo thành công giả, dữ liệu kiểm tra được |
| DEP-01 | Dependency | Database timeout | API lỗi, pool wait tăng | Timeout hữu hạn, retry an toàn, đối soát đúng |
| DEP-02 | Dependency | Broker ngừng tiêu thụ | Queue backlog tăng | Consumer phục hồi, message được xử lý đủ |
| NET-01 | Network | Latency và packet loss | Timeout, retry, latency tăng | Deadline và backoff đúng, không retry storm |
| NET-02 | Network | Partition giữa các node | Quorum hoặc leader state thay đổi | Không split-brain, đồng bộ sau khi nối lại |
| DATA-01 | Data | Mô phỏng replica lag | Stale read | Đọc theo consistency policy, replica hội tụ |
| DATA-02 | Data | Restore từ backup | Dữ liệu thiếu hoặc sai | RTO/RPO đạt, invariant và đối soát pass |

Mỗi dòng trong ma trận nên được mở rộng thành một test case có môi trường, phiên bản, dữ liệu, mức tải, thời gian inject, người vận hành, điều kiện dừng và artifact cần lưu. Tiêu chí phục hồi phải được xác định trước khi chạy.

## 9. Quy trình thực hiện một bài kiểm thử lỗi

### Bước 1: Xác định luồng nghiệp vụ và cam kết

Chọn một luồng có ý nghĩa với người dùng. Viết rõ SLI/SLO, deadline, mức nhất quán dữ liệu và hành vi được phép khi dependency không sẵn sàng.

### Bước 2: Vẽ dependency và failure domain

Ghi các process, host, network path, dependency và datastore liên quan. Đánh dấu thành phần dùng chung, replica, vùng triển khai và điểm có thể tạo common-cause failure.

### Bước 3: Chọn một fault có giả thuyết rõ

Mô tả fault, điều kiện kích hoạt, error dự kiến và failure cần ngăn. Bắt đầu với một fault đơn để hiểu quan hệ nhân quả; sau đó mới kiểm tra kết hợp nếu có căn cứ.

### Bước 4: Chuẩn bị môi trường và dữ liệu

Dùng môi trường được cô lập, dữ liệu tổng hợp hoặc đã ẩn danh, giới hạn tải và kiểm tra đường dừng. Chuẩn bị baseline, snapshot hoặc cách tái tạo trạng thái đầu vào. Đảm bảo có người vận hành và runbook phục hồi.

### Bước 5: Ghi nhận baseline

Đo latency, error rate, throughput, resource utilization, queue, dependency health và trạng thái dữ liệu trước khi inject. Nếu baseline đã bất thường hoặc telemetry không đủ, chưa nên bắt đầu bài thử.

### Bước 6: Inject fault và quan sát

Ghi thời điểm bắt đầu, phạm vi, cường độ và mã kịch bản. Theo dõi tín hiệu ở miền inject, các miền liên quan và ranh giới dịch vụ. Dừng khi đạt tiêu chí kết thúc hoặc chạm điều kiện an toàn.

### Bước 7: Loại bỏ fault và phục hồi

Dừng injection, xác minh cấu hình và thành phần trở lại bình thường. Quan sát queue, replica, pool, request và dữ liệu đến khi đạt tiêu chí phục hồi. Đo RTO/RPO và thực hiện đối soát.

### Bước 8: Kết luận và lưu bằng chứng

Phân loại kết quả là đạt, không đạt hoặc chưa đủ bằng chứng. Lưu timeline, metric, log, trace, dữ liệu đối soát, cấu hình và phiên bản để có thể tái lập.

## 10. Điều kiện dừng và bảo vệ phạm vi thử nghiệm

Fault injection có thể làm gián đoạn dịch vụ nếu phạm vi không được giới hạn. Trước khi chạy, xác định rõ:

- Môi trường, cluster, tenant và dữ liệu được phép tác động.
- Tốc độ tải tối đa và giới hạn cường độ fault.
- Người chịu trách nhiệm quan sát và quyền dừng thử nghiệm.
- Cách dừng injector và khôi phục cấu hình.
- Điều kiện dừng tự động, ví dụ error rate vượt ngưỡng an toàn, dữ liệu kiểm thử sai lệch, mất telemetry hoặc ảnh hưởng lan ra ngoài phạm vi.
- Cách xác minh sau khi dừng: process healthy, dependency phục vụ, backlog được xử lý và dữ liệu nhất quán.

Không inject lỗi vào production hoặc hệ thống dùng chung nếu chưa có phê duyệt, giới hạn phạm vi và kế hoạch ứng phó tương ứng. Nếu thử nghiệm không có khả năng dừng hoặc không có đường khôi phục đã xác minh, hãy xem đó là blocker trong kế hoạch kiểm thử.

## 11. Bằng chứng và chỉ số cần thu thập

| Nhóm bằng chứng | Ví dụ dữ liệu | Mục đích |
|---|---|---|
| Process | Restart count, exit reason, thread, heap, GC, pool | Xác định process crash, hang hoặc cạn tài nguyên |
| Host | CPU, memory, disk I/O, node condition, scheduling event | Xác định tác động ở tầng hạ tầng |
| Dependency | Latency, timeout, quota, connection, replica lag | Xác định dependency unavailable hoặc degraded |
| Network | RTT, packet loss, retransmission, DNS/TLS error | Phân biệt vấn đề kết nối và vấn đề xử lý |
| Data | Checksum, invariant, transaction ID, replication position | Xác minh toàn vẹn, mất/trùng và phục hồi |
| Service | SLI, SLO, p95/p99, throughput, error rate | Đo failure ở ranh giới người dùng |
| Recovery | RTO, RPO, backlog clearance, reconciliation | Chứng minh dịch vụ và dữ liệu đã phục hồi |

Mỗi bài chạy cần có run ID, phiên bản ứng dụng, cấu hình, môi trường, thời điểm, hồ sơ tải và mã fault injection. Đồng bộ thời gian giữa các thành phần để đối chiếu chính xác. Khi metric thiếu hoặc máy phát tải bị nghẽn, ghi rõ giới hạn bằng chứng.

## 12. Mẫu đặc tả kịch bản lỗi theo miền

Có thể dùng mẫu sau để lập kế hoạch kiểm thử. Thay các placeholder bằng dữ liệu đã xác nhận và chỉ chọn một miền lỗi cho mỗi kịch bản đơn:

~~~yaml
scenario:
  id: "<scenario-id>"
  service: "<service-name>"
  business_flow: "<luồng nghiệp vụ>"
  failure_domain: "process | host | dependency | network | data"
  environment: "<môi trường cô lập>"
  build: "<commit hoặc phiên bản>"

fault:
  component: "<thành phần được inject>"
  type: "<crash, hang, latency, partition, stale-data...>"
  trigger: "<điều kiện bắt đầu>"
  intensity: "<mức độ>"
  duration: "<thời lượng>"
  scope: "<phạm vi tác động>"

expected_behavior:
  internal_error_signals:
    - "<metric hoặc trạng thái nội bộ>"
  user_visible_failure:
    - "<failure cần phát hiện>"
  allowed_degradation:
    - "<hành vi được phép theo hợp đồng>"
  forbidden_outcomes:
    - "<mất dữ liệu, duplicate, split-brain...>"

protection:
  timeout_deadline: "<giới hạn thời gian>"
  retry_policy: "<số lần, backoff, điều kiện retry>"
  isolation_or_fallback: "<cơ chế bảo vệ>"
  idempotency: "<quy tắc thao tác lặp>"

recovery:
  fault_removal: "<cách dừng injection>"
  rto_target: "<mục tiêu thời gian phục hồi>"
  rpo_target: "<mục tiêu dữ liệu>"
  backlog_target: "<tiêu chí xả backlog>"
  reconciliation: "<quy tắc đối soát>"

evidence:
  metrics: ["<metric>"]
  logs_traces: ["<nguồn log/trace>"]
  run_id: "<mã phiên chạy>"
  stop_conditions: ["<điều kiện dừng>"]
~~~

## 13. Những sai lầm thường gặp

- **Chỉ nhìn process:** bỏ qua host, network hoặc dependency đang gây chờ. Hãy đối chiếu tín hiệu từ nhiều lớp.
- **Đồng nhất host failure với process crash:** một host có thể còn hoạt động trong khi một process bị treo; hoặc host mất khiến nhiều process cùng biến mất. Hãy xác định đúng failure domain.
- **Coi timeout là bằng chứng dependency đã không xử lý:** client có thể mất phản hồi sau khi thao tác đã commit. Hãy tra cứu trạng thái giao dịch và bảo vệ retry.
- **Kiểm thử mạng chỉ bằng ping:** ping thành công không chứng minh DNS, TLS, connection pool hoặc luồng ứng dụng hoạt động đúng. Hãy kiểm tra request nghiệp vụ thật trong môi trường thử.
- **Chỉ kiểm tra database có thể kết nối:** bỏ qua lock, replica lag, commit outcome và tính đúng đắn dữ liệu. Hãy thực hiện đối soát sau bài thử.
- **Cho rằng restore thành công là dữ liệu đúng:** database có thể khởi động nhưng bản ghi bị thiếu hoặc sai. Hãy kiểm tra checksum, invariant và giao dịch đại diện.
- **Chỉ đo thời gian process khởi động:** bỏ qua thời điểm dịch vụ thực sự phục vụ đúng. Hãy đo RTO đến khi luồng nghiệp vụ và dữ liệu đạt tiêu chí.
- **Inject nhiều lỗi mà không có baseline:** không biết lỗi nào gây tác động. Hãy thiết kế giả thuyết và lưu baseline cho từng kịch bản.
- **Không theo dõi backlog sau phục hồi:** dependency đã khỏe nhưng queue vẫn còn tồn đọng. Hãy xác minh tốc độ xử lý và thời điểm backlog trở về ngưỡng.
- **Bỏ qua common-cause failure:** các replica dùng chung một điểm lỗi. Hãy đánh giá độc lập của host, zone, network, dependency và cấu hình.

## 14. Checklist hoàn tất một bài kiểm thử theo miền lỗi

- [ ] Miền lỗi và failure domain đã được xác định.
- [ ] Luồng nghiệp vụ, SLI/SLO và hành vi được phép đã được ghi rõ.
- [ ] Fault, error trung gian và failure cần quan sát có giả thuyết cụ thể.
- [ ] Môi trường, dữ liệu, mức tải và baseline đã sẵn sàng.
- [ ] Có giới hạn phạm vi, điều kiện dừng và cách dừng injector.
- [ ] Metric, log, trace và timeline được thu thập đồng bộ.
- [ ] Retry, fallback, isolation hoặc failover được kiểm tra theo hợp đồng.
- [ ] Dữ liệu được kiểm tra bằng invariant, checksum hoặc đối soát phù hợp.
- [ ] RTO, RPO và backlog clearance có bằng chứng.
- [ ] Kết quả được phân loại đạt, không đạt hoặc chưa đủ bằng chứng.

Một mô hình lỗi có giá trị khi nối được miền phát sinh với biểu hiện nội bộ, ảnh hưởng ở ranh giới dịch vụ và trạng thái sau phục hồi. Bằng cách kiểm thử riêng tiến trình, host, dependency, mạng và dữ liệu, sau đó kiểm tra các tình huống kết hợp có căn cứ, nhóm có thể tìm điểm yếu thực tế, giới hạn phạm vi lan truyền và chứng minh dịch vụ phục hồi đúng theo mục tiêu độ tin cậy.
