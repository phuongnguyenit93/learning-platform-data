# Đánh giá tác động tải của tác vụ nền đến dịch vụ đang phục vụ

Tác vụ nền thường được chạy để tạo báo cáo, xử lý ảnh, đồng bộ dữ liệu, gửi thông báo, tính toán định kỳ hoặc tiêu thụ message. Những công việc này không trực tiếp phục vụ request của người dùng tại thời điểm chạy, nhưng vẫn sử dụng CPU, memory, disk, network và các dịch vụ dùng chung. Nếu một batch Job tăng concurrency quá nhanh, nó có thể chiếm CPU của API, làm database hết connection, đẩy storage latency lên cao hoặc khiến queue của dịch vụ online tăng. Kết quả là request đang phục vụ bị chậm hoặc lỗi dù Pod API vẫn Running và Ready.

Đánh giá tác động cần nhìn toàn bộ đường đi của tài nguyên và dependency, không chỉ xem CPU của Pod chạy Job. Một tác vụ nền có thể dùng ít CPU nhưng tạo nhiều truy vấn database; một tác vụ khác có thể đọc file lớn và làm nghẽn disk/network; một đợt CronJob chạy đồng thời có thể tạo tải đột biến vào đúng giờ cao điểm. Vì vậy, cần có baseline của dịch vụ online, đo tải tăng thêm do job, đặt ngân sách tài nguyên và giới hạn concurrency, sau đó kiểm tra hành vi khi tải cao điểm hoặc khi dependency suy giảm.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần biết cách đánh giá tác động của Job, CronJob và worker nền lên dịch vụ đang phục vụ; thiết kế scheduling và resource controls; theo dõi SLO, queue và dependency; rồi chọn biện pháp giảm tải hoặc cô lập phù hợp.

## 1. Vì sao tác vụ nền có thể làm chậm dịch vụ online?

Kubernetes đặt các Pod lên node dựa trên requests, affinity, taints/tolerations và các ràng buộc scheduling khác. Sau khi chạy, container vẫn chia sẻ tài nguyên vật lý của node và có thể cùng gọi một database, cache, object storage hoặc API bên ngoài. Tách Pod không có nghĩa là tách hoàn toàn tài nguyên.

Các kiểu tranh chấp thường gặp:

| Tài nguyên hoặc dependency | Tác vụ nền có thể làm gì? | Ảnh hưởng đến dịch vụ đang phục vụ |
|---|---|---|
| CPU | Render, nén, mã hóa, tính toán hoặc chạy nhiều worker đồng thời. | API bị CPU contention hoặc throttling, latency tăng. |
| Memory | Nạp nhiều file, giữ batch lớn trong RAM hoặc tạo cache riêng. | Node MemoryPressure, OOMKill hoặc eviction. |
| Disk I/O | Quét file, giải nén, ghi artifact, tạo snapshot hoặc log lớn. | Database/logging trên cùng node hoặc volume bị tăng latency. |
| Network | Upload/download nhiều object, gọi API hàng loạt hoặc đồng bộ dữ liệu. | Băng thông và connection bị tranh chấp; request online chậm. |
| Database | Chạy truy vấn scan lớn, migration, bulk insert hoặc mở nhiều connection. | Connection pool cạn, lock contention, IOPS tăng, query online chờ. |
| Cache/message broker | Warm cache, xóa key, publish/consume burst hoặc retry dồn dập. | Cache hit giảm, broker lag tăng, consumer online bị chậm. |
| API bên ngoài | Gửi batch request vượt quota hoặc rate limit. | Bị throttling, retry storm và ảnh hưởng các luồng nghiệp vụ khác. |

Tác động có thể xuất hiện ở nhiều tầng cùng lúc. Ví dụ một Job đọc 10.000 file, xử lý ảnh bằng CPU rồi ghi metadata vào database. Job vừa tranh CPU với API trên node, vừa tạo disk I/O và tăng số connection tới database. Chỉ quan sát CPU của Job sẽ bỏ qua hai nút thắt còn lại.

## 2. Phân biệt workload online và workload nền

Dịch vụ online thường có yêu cầu latency và availability rõ ràng. Tác vụ nền thường có thể trì hoãn hoặc giảm tốc độ trong một khoảng thời gian, miễn là hoàn thành trước deadline hoặc giữ queue age trong giới hạn.

| Đặc tính | Dịch vụ online | Tác vụ nền |
|---|---|---|
| Mục tiêu chính | Trả lời request đúng SLO. | Hoàn tất công việc và giữ backlog trong giới hạn. |
| Nhạy cảm với latency | Cao, thường theo P95/P99. | Có thể chấp nhận chậm hơn, tùy deadline. |
| Khả năng trì hoãn | Thấp; request đang đến cần được xử lý. | Có thể pause, throttle hoặc chạy ngoài giờ cao điểm. |
| Tín hiệu tải | RPS, concurrency, latency, error rate. | Queue depth, queue age, completion rate, job duration. |
| Kiểu mở rộng | Thêm replica để chia request nếu ứng dụng stateless. | Tăng worker/parallelism theo backlog và capacity dependency. |
| Rủi ro khi retry | Có thể làm request storm. | Có thể tạo retry burst hoặc xử lý lặp nếu thiếu idempotency. |

Không phải mọi background job đều ít ưu tiên. Một tác vụ xử lý thanh toán, đồng bộ tồn kho hoặc hoàn tất giao dịch có thể có deadline và mức độ quan trọng cao. Cần phân loại theo nghiệp vụ, deadline và hậu quả nếu chậm, thay vì chỉ dựa vào tên Job.

Một cách hữu ích là phân nhóm:

- **Interactive-critical:** công việc ảnh hưởng trực tiếp đến giao dịch đang diễn ra; cần latency và độ tin cậy cao.
- **Time-sensitive background:** có deadline rõ, ví dụ gửi hóa đơn hoặc đồng bộ dữ liệu trước một mốc.
- **Best-effort batch:** có thể chạy khi còn capacity, trì hoãn khi dịch vụ online bận.
- **Maintenance:** compact, cleanup, reindex hoặc backup; cần giới hạn tài nguyên và chọn cửa sổ chạy phù hợp.

## 3. Xác định baseline của dịch vụ đang phục vụ

Không thể kết luận một Job gây ảnh hưởng nếu chưa biết dịch vụ online hoạt động ra sao khi không có Job. Baseline là số đo của hệ thống trong điều kiện đại diện, gồm giờ bình thường và giờ cao điểm.

Các chỉ số cần thu thập:

| Nhóm | Chỉ số gợi ý | Câu hỏi cần trả lời |
|---|---|---|
| Traffic | RPS, số request đồng thời, request size | Lưu lượng nền và peak khác nhau bao nhiêu? |
| Chất lượng | P50/P95/P99 latency, 4xx/5xx, timeout | SLO hiện tại còn bao nhiêu headroom? |
| CPU | Usage, throttling, run queue, node utilization | API đã gần giới hạn CPU chưa? |
| Memory | Working set, RSS, GC pause, OOM events | Bộ nhớ có tăng theo traffic hoặc theo thời gian không? |
| Network | Throughput, retransmit, connection count | NIC hoặc network path có gần bão hòa không? |
| Storage | IOPS, throughput, queue depth, latency | Volume hoặc node disk có bị nghẽn không? |
| Database | Active connections, pool wait, query latency, lock wait, IOPS | Database còn capacity cho batch không? |
| Queue | Arrival rate, completion rate, depth, oldest age | Backlog đang tăng hay được xử lý ổn định? |

Đo baseline trên cùng cửa sổ thời gian và cùng loại tải. Một ngày ít traffic không đại diện cho giờ cao điểm; một lần chạy thử ngắn không đủ để phát hiện memory leak hoặc queue backlog tăng dần.

Nên lưu cả giá trị trung bình và percentile. Trung bình CPU có thể thấp nhưng P99 latency tăng mạnh trong các đợt batch. Tương tự, số connection trung bình có thể ổn định nhưng peak connection làm database từ chối request.

## 4. Đo phần tải tăng thêm do background job

Để đánh giá nhân quả, chạy thử có kiểm soát và thay đổi một yếu tố tại một thời điểm:

1. Đo baseline khi job không chạy.
2. Chạy một replica hoặc một worker với concurrency thấp.
3. Tăng dần parallelism hoặc worker count theo các bước xác định.
4. Giữ mỗi mức đủ lâu để metric ổn định và backlog thể hiện xu hướng.
5. Ghi lại metric của job, dịch vụ online, node và dependency.
6. Dừng hoặc giảm tải khi dịch vụ online chạm ngưỡng bảo vệ.
7. Lặp lại ở giờ peak hoặc với dữ liệu gần giống production.

Bảng ví dụ dưới đây minh họa cách ghi kết quả:

| Worker nền | Throughput job | API P95 | API error rate | DB active connections | CPU throttling API |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 job/s | 120 ms | 0.1% | 90 | 2% |
| 1 | 18 job/s | 125 ms | 0.1% | 105 | 3% |
| 2 | 34 job/s | 145 ms | 0.2% | 130 | 5% |
| 4 | 55 job/s | 230 ms | 0.7% | 185 | 14% |
| 8 | 60 job/s | 510 ms | 2.4% | 290 | 31% |

Trong ví dụ, tăng worker từ bốn lên tám chỉ cải thiện throughput job một ít, nhưng API latency, error rate, database connections và CPU throttling tăng mạnh. Đây là dấu hiệu hệ thống đã vượt điểm mở rộng hiệu quả. Chọn tám worker chỉ vì queue còn dài sẽ làm giảm chất lượng dịch vụ online.

Kết quả thử nghiệm cần được đọc cùng thời gian xử lý mỗi job, loại dữ liệu, cache warm/cold, số retry và mức tải database. Không so sánh hai lần chạy nếu payload hoặc trạng thái cache khác biệt lớn.

## 5. Đặt ngân sách tài nguyên cho background workload

Node có một lượng CPU và memory allocatable sau khi trừ phần dành cho hệ điều hành, kubelet, runtime và system workload. Requests của Pod được scheduler dùng để quyết định có thể đặt Pod lên node hay không. Limits giới hạn mức sử dụng của container đối với một số tài nguyên như CPU và memory.

Một cách lập ngân sách đơn giản:

\[
\text{Batch budget} =
\text{Allocatable}
- \text{Online reserve}
- \text{Platform reserve}
- \text{Safety headroom}
\]

Ví dụ một nhóm node có tổng 32 CPU và 128Gi memory allocatable:

| Phần ngân sách | CPU | Memory |
|---|---:|---:|
| Allocatable | 32 CPU | 128Gi |
| Dự phòng cho online workload | 18 CPU | 72Gi |
| Platform/system workload | 4 CPU | 16Gi |
| Safety headroom | 4 CPU | 16Gi |
| Còn lại cho batch theo request | 6 CPU | 24Gi |

Đây chỉ là ví dụ tính toán. Cần cộng requests của mọi workload có thể cùng chạy trên node pool, bao gồm DaemonSet, sidecar, Pod surge khi rollout và workload được reschedule sau sự cố. Không lấy tổng capacity danh nghĩa của máy thay cho allocatable.

### 5.1. Requests và limits có vai trò khác nhau

- **CPU request:** scheduler dùng để đặt Pod; cũng ảnh hưởng phân chia CPU khi contention.
- **CPU limit:** đặt trần CPU theo cơ chế quota/cgroup; container có thể bị throttling khi vượt mức.
- **Memory request:** scheduler dùng để tính khả năng đặt Pod và ảnh hưởng QoS.
- **Memory limit:** khi container vượt giới hạn, kernel có thể OOMKill tiến trình trong container.

Requests quá thấp có thể khiến batch được xếp vào node vốn không còn CPU thực tế; khi chạy, nó tranh chấp với online. CPU limit quá thấp có thể làm worker bị throttling, kéo dài thời gian xử lý và giữ connection lâu hơn. Memory limit quá cao hoặc không đặt có thể khiến một batch lớn gây MemoryPressure trên node.

Đặt requests theo số đo đại diện và limits theo giới hạn chịu đựng. Với workload nền có thể co giãn, cần kiểm tra hành vi khi node contention thay vì chỉ dựa trên kết quả chạy riêng.

### 5.2. Ví dụ Job có giới hạn tài nguyên

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: thumbnail-rebuild
  namespace: batch
spec:
  completions: 100
  parallelism: 2
  backoffLimit: 3
  activeDeadlineSeconds: 7200
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: processor
          image: example/thumbnail-worker:1.4
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
              ephemeral-storage: "1Gi"
            limits:
              cpu: "1"
              memory: "1Gi"
              ephemeral-storage: "2Gi"
~~~

Job này chạy tối đa hai Pod song song theo parallelism. Mỗi Pod request 500m CPU và 512Mi memory; giới hạn CPU 1 core, memory 1Gi và ephemeral storage 2Gi. Con số phải được kiểm chứng theo profile xử lý thực tế. Nếu mỗi job cần nhiều file tạm, cần đo ephemeral storage và tránh để container lấp đầy filesystem của node.

## 6. CPU contention và throttling

CPU là tài nguyên có thể chia sẻ theo thời gian. Khi nhiều container muốn chạy hơn số CPU khả dụng, kernel scheduler phân phối thời gian CPU theo mức ưu tiên và quota. CPU request góp phần xác định trọng số tương đối khi contention; CPU limit đặt quota tối đa cho container.

Tác vụ nền có thể ảnh hưởng API theo hai cách:

- Batch dùng CPU thực tế làm node bận, khiến API phải chờ CPU dù API chưa chạm limit riêng.
- Batch hoặc API chạm CPU limit, dẫn đến throttling và tăng thời gian thực thi.

CPU throttling có thể làm request latency tăng dù usage trung bình không đạt 100%. Vì vậy, cần xem throttled periods/time cùng CPU usage và request rate.

Biện pháp giảm tác động:

- Đặt CPU request phù hợp với nhu cầu của batch và online.
- Giới hạn parallelism hoặc worker replicas.
- Dùng node pool riêng cho batch nếu workload CPU-intensive và có khả năng tranh chấp lớn.
- Chọn thời gian chạy ngoài peak cho batch best-effort.
- Cân nhắc không đặt CPU limit quá thấp cho dịch vụ latency-sensitive sau khi đánh giá chính sách cluster và rủi ro noisy neighbor.
- Theo dõi node CPU pressure và API throttling khi batch bắt đầu.

Không giải quyết mọi vấn đề CPU bằng cách tăng limit. Nếu node đã bão hòa, tăng limit chỉ cho phép container cạnh tranh nhiều hơn và có thể làm workload khác chậm thêm.

## 7. Memory pressure, OOM và eviction

Memory khác CPU vì bộ nhớ đang được cấp phát không tự được chia sẻ lại theo chu kỳ ngắn. Một batch có thể nạp toàn bộ dataset vào RAM, giữ object lớn hoặc tạo nhiều process song song. Nếu tổng memory vượt khả năng node, kubelet có thể báo MemoryPressure và hệ thống có thể evict Pod; kernel cũng có thể OOMKill container vượt memory limit.

Các tín hiệu cần theo dõi:

- Working set và RSS của từng container.
- Memory peak trong lúc xử lý batch.
- OOMKilled và restart count.
- Node memory available và MemoryPressure.
- Số file hoặc object được xử lý đồng thời.
- Heap/GC pause nếu runtime có garbage collection.

Biện pháp:

- Chia batch thành chunk thay vì nạp toàn bộ dữ liệu vào RAM.
- Giới hạn số task đồng thời trong mỗi Pod.
- Đặt memory request/limit theo peak thực tế có headroom.
- Dùng streaming và backpressure thay vì buffer không giới hạn.
- Tách batch memory-heavy khỏi node pool của API.
- Tránh tăng parallelism khi memory mỗi worker tăng theo kích thước input.

Memory limit quá thấp làm batch bị OOM và retry, từ đó tạo thêm tải. Memory limit quá cao có thể cho phép một Pod chiếm phần lớn RAM node. Cần cân bằng giữa khả năng hoàn thành công việc và bảo vệ workload khác.

## 8. Disk, ephemeral storage và network I/O

Tác vụ nền thường tạo tải I/O lớn mà CPU metrics không thể hiện đầy đủ. Các ví dụ gồm nén/giải nén archive, đọc object hàng loạt, ghi file tạm, tạo report hoặc đồng bộ dữ liệu.

### 8.1. Disk và ephemeral storage

Ephemeral storage có thể được dùng cho writable layer, logs và emptyDir trên filesystem của node. Nếu Job ghi file tạm không giới hạn, nó có thể làm đầy disk, ảnh hưởng kubelet, container runtime và các Pod khác.

Theo dõi:

- Node filesystem available.
- Container ephemeral storage usage.
- Disk read/write bytes và operations.
- I/O latency và queue depth.
- Log volume và kích thước temporary directory.

Giảm tác động bằng cách giới hạn ephemeral-storage request/limit, dọn file tạm, stream dữ liệu, giới hạn kích thước batch và đặt Job trên node có storage phù hợp. PVC có thể tách một phần I/O sang backend riêng nhưng không đảm bảo backend đó không bị chia sẻ với database hoặc workload khác.

### 8.2. Network và API bên ngoài

Một Job tải nhiều file hoặc gọi API theo lô có thể làm tăng network throughput, connection count và retry. Nếu dịch vụ ngoài áp dụng rate limit, nhiều worker đồng thời có thể bị 429 rồi retry cùng lúc.

Biện pháp:

- Giới hạn số request đồng thời và tốc độ request.
- Dùng exponential backoff với jitter cho retry.
- Tôn trọng Retry-After và quota của dịch vụ ngoài.
- Chia batch theo kích thước vừa phải.
- Theo dõi egress throughput, connection count, retransmit và response code.
- Tránh retry vô hạn hoặc retry ngay lập tức trên toàn bộ worker.

Tăng worker chỉ tăng khả năng gửi request; nó không làm quota của dịch vụ ngoài tăng theo.

## 9. Dependency dùng chung thường là nút thắt quan trọng nhất

Nhiều tác vụ nền tiêu thụ tài nguyên ở hệ thống ngoài Pod. Database là ví dụ điển hình: mỗi worker mở một pool connection, chạy truy vấn và ghi dữ liệu. Nếu số worker tăng, số connection có thể tăng theo cấp số nhân khi mỗi Pod có pool lớn.

Ước lượng đơn giản:

\[
\text{Potential connections} =
\text{Worker replicas}
\times \text{Pool size per worker}
\]

Nếu 12 worker, mỗi worker có pool tối đa 20 connection, tổng số connection tiềm năng là 240. Con số này chưa tính API, migration, monitoring và connection dành cho quản trị. Nếu database chỉ có thể phục vụ an toàn 300 connection, batch đã dùng phần lớn capacity còn lại.

Cần kiểm soát:

- Connection pool size riêng cho batch.
- Query concurrency và transaction duration.
- Batch size và commit interval.
- Lock contention và index maintenance.
- Read/write IOPS và replication lag.
- Rate limit của object storage, cache và API bên ngoài.

Các biện pháp hữu ích:

- Dùng connection pool riêng hoặc workload identity/database role riêng để dễ quota và audit.
- Đặt giới hạn connection ở tầng application và database proxy.
- Chạy bulk operation theo chunk.
- Ưu tiên truy vấn index-friendly và tránh full table scan trong giờ cao điểm.
- Dùng read replica cho workload đọc nếu semantics dữ liệu cho phép.
- Dùng queue hoặc staging table để làm phẳng burst ghi.
- Throttle worker theo tín hiệu pool wait, database latency hoặc replication lag.

Không nên tăng parallelism chỉ dựa trên CPU còn trống nếu database đã bão hòa. Replica mới có thể làm database tệ hơn và khiến cả online lẫn batch cùng chậm.

## 10. Kiểm soát concurrency và parallelism

Concurrency là số công việc đang được thực hiện đồng thời; parallelism trong Job là số Pod có thể chạy cùng lúc. Hai mức cần được kiểm soát riêng:

- **Job-level parallelism:** số Pod của một Job chạy đồng thời.
- **Worker-level concurrency:** số task mỗi Pod xử lý đồng thời.
- **Dependency concurrency:** số connection/query/request mà mỗi task tạo ra.

Ví dụ một Job có parallelism 8 và mỗi Pod xử lý 10 task cùng lúc có thể tạo 80 task đang hoạt động. Nếu mỗi task mở một database connection, batch có thể tạo đến 80 connection hoặc hơn tùy pool và code.

Công thức lập ngân sách sơ bộ:

\[
\text{Total active tasks}
= \text{Job Pods}
\times \text{Tasks per Pod}
\]

\[
\text{Potential dependency load}
= \text{Total active tasks}
\times \text{Calls per task}
\]

Các công thức này là ước lượng upper bound đơn giản. Thực tế phụ thuộc connection reuse, batching, thời gian chờ và cách ứng dụng thực thi.

### 10.1. Đặt giới hạn ở nhiều tầng

Không chỉ đặt parallelism cho Job. Cần có giới hạn cho:

- Số Job được phép chạy đồng thời trong namespace.
- Số Pod worker của mỗi Job.
- Số task trong mỗi worker Pod.
- Số connection tới database.
- Số request tới API bên ngoài.
- Kích thước batch và số lần retry.
- Tổng resource requests của batch namespace.

Nếu chỉ giới hạn một tầng, các Job khác nhau có thể cùng chạy và vượt ngân sách tổng. ResourceQuota có thể giới hạn tổng requests/limits hoặc số lượng Job/Pod trong namespace; application queue hoặc scheduler riêng có thể giới hạn số batch đang hoạt động.

### 10.2. Job và CronJob cần tránh chạy chồng ngoài ý muốn

Với CronJob, trường concurrencyPolicy điều khiển cách xử lý lần chạy mới khi lần trước vẫn đang hoạt động:

- **Allow:** cho phép nhiều Job chạy đồng thời.
- **Forbid:** bỏ qua lần chạy mới nếu Job trước vẫn hoạt động.
- **Replace:** thay Job đang chạy bằng Job mới theo semantics của CronJob.

Ví dụ tác vụ tổng hợp dữ liệu chỉ nên có một lần chạy tại một thời điểm:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-summary
  namespace: batch
spec:
  schedule: "0 2 * * *"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 900
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 3
  jobTemplate:
    spec:
      parallelism: 1
      completions: 1
      backoffLimit: 2
      activeDeadlineSeconds: 3600
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: summary
              image: example/daily-summary:1.0
              resources:
                requests:
                  cpu: "250m"
                  memory: "512Mi"
                limits:
                  cpu: "750m"
                  memory: "1Gi"
~~~

Forbid giảm nguy cơ các lần tổng hợp chồng lên nhau nhưng không giới hạn những CronJob khác hoặc worker độc lập. Cần phối hợp với ResourceQuota, queue concurrency và lịch chạy để tránh nhiều batch cùng khởi động vào một thời điểm.

## 11. Scheduling và cô lập workload nền

Nếu online và batch cùng dùng một node pool, requests/limits và scheduling policy cần bảo vệ capacity của online. Với workload nặng hoặc có burst khó dự đoán, có thể dùng node pool riêng.

### 11.1. Node pool riêng cho batch

Node batch có thể được gắn label và taint. Pod batch được cấu hình nodeSelector/affinity và toleration tương ứng. Pod online không có toleration sẽ không được scheduler đặt lên node bị taint.

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: archive-compress
  namespace: batch
spec:
  parallelism: 3
  completions: 12
  template:
    spec:
      nodeSelector:
        workload-pool: batch
      tolerations:
        - key: workload
          operator: Equal
          value: batch
          effect: NoSchedule
      restartPolicy: Never
      containers:
        - name: compressor
          image: example/archive-worker:2.0
          resources:
            requests:
              cpu: "1"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "2Gi"
~~~

Node pool riêng giảm tranh chấp CPU và memory với online workload, nhưng không tự cô lập database, network egress, object storage hoặc control plane. Nếu batch và online vẫn ghi cùng database, dependency đó vẫn cần quota và concurrency limit.

Cũng cần giữ đủ node capacity cho DaemonSet, system Pod và quá trình node upgrade. Node pool batch hết capacity có thể để Job Pending; đây có thể là hành vi chấp nhận được với best-effort batch nếu backlog được theo dõi.

### 11.2. PriorityClass và preemption

PriorityClass cho phép scheduler ưu tiên Pod quan trọng hơn khi cần chọn vị trí. Pod có priority cao hơn có thể preempt Pod priority thấp hơn nếu cần giải phóng tài nguyên và các điều kiện preemption phù hợp.

Với batch best-effort, tránh đặt priority cao hơn online service. Có thể dùng priority thấp hoặc một PriorityClass không preempt Pod khác:

~~~yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: batch-low
value: 1000
globalDefault: false
preemptionPolicy: Never
description: "Low-priority background workloads"
~~~

Pod dùng class này qua trường priorityClassName. Với preemptionPolicy: Never, Pod batch không chủ động preempt Pod priority thấp hơn, nhưng bản thân nó vẫn có thể bị Pod có priority cao hơn preempt. Đây không phải cơ chế reservation hoặc hard isolation; vẫn cần requests, quotas và node placement phù hợp.

Không thay đổi priority của workload online hoặc batch chỉ để “ép scheduler” khi chưa hiểu tác động đến preemption và availability.

### 11.3. ResourceQuota và LimitRange

ResourceQuota giới hạn tổng tài nguyên hoặc số object trong namespace. LimitRange đặt mặc định và giới hạn request/limit cho từng container hoặc Pod. Hai cơ chế giúp ngăn batch namespace tiêu thụ tài nguyên vượt ngân sách.

Ví dụ quota:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: batch-budget
  namespace: batch
spec:
  hard:
    requests.cpu: "6"
    requests.memory: 24Gi
    limits.cpu: "12"
    limits.memory: 48Gi
    pods: "30"
    count/jobs.batch: "20"
~~~

Quota là rào chắn tổng ở namespace; nó không đảm bảo tài nguyên được dành riêng trên node hoặc database. Nếu quota hết, Pod/Job mới có thể không được tạo hoặc không được chấp nhận. Cần theo dõi quota usage và có cảnh báo trước khi chạm trần.

## 12. Backpressure và lịch chạy để làm phẳng tải

Nếu công việc đến theo burst, có thể dùng queue để tách tốc độ tiếp nhận khỏi tốc độ xử lý. Worker chỉ tiêu thụ theo concurrency cho phép. Khi online traffic tăng, giảm số worker hoặc giảm tốc độ lấy message để nhường capacity.

Các cơ chế phổ biến:

- **Rate limiting:** giới hạn số task hoặc API call trong một đơn vị thời gian.
- **Concurrency limiting:** giới hạn số task đồng thời.
- **Backpressure:** ngừng nhận thêm công việc khi queue, memory hoặc dependency đạt ngưỡng.
- **Batch sizing:** xử lý theo chunk nhỏ để giới hạn transaction và memory.
- **Jittered scheduling:** thêm độ lệch thời gian để nhiều CronJob không cùng bắt đầu đúng một phút.
- **Quiet window:** chạy maintenance trong khung giờ có tải thấp.
- **Adaptive throttling:** giảm worker concurrency khi database latency hoặc pool wait tăng.

Backpressure cần lan truyền đến nơi tạo công việc. Nếu worker giảm tốc nhưng producer tiếp tục tạo message nhanh hơn nhiều so với completion rate, queue sẽ tăng mãi. Cần theo dõi queue age và đặt cảnh báo khi backlog dự kiến vượt deadline.

Không dùng retry tức thời khi dependency quá tải. Retry nên có exponential backoff, jitter, giới hạn số lần và dead-letter path cho công việc không thể xử lý. Nếu nhiều worker cùng retry một lỗi, retry storm có thể làm dependency không có thời gian phục hồi.

## 13. Đo hiệu quả và tiêu chí dừng batch

Một thử nghiệm background job cần có điều kiện dừng rõ ràng. Không chờ đến khi người dùng báo lỗi mới giảm concurrency.

Có thể đặt guardrail theo các nhóm:

| Guardrail | Ví dụ tiêu chí | Hành động khi vượt ngưỡng |
|---|---|---|
| Online latency | P95/P99 vượt budget đã định trong nhiều cửa sổ liên tiếp. | Giảm worker concurrency hoặc pause batch. |
| Error rate | 5xx/timeout vượt ngưỡng SLO. | Dừng tăng parallelism, kiểm tra dependency và rollback thay đổi batch. |
| CPU throttling | API throttling tăng rõ so với baseline. | Giảm batch CPU budget hoặc chuyển node pool. |
| Memory pressure | Node MemoryPressure, OOM hoặc eviction tăng. | Dừng batch mới, giảm memory per worker/parallelism. |
| Database | Pool wait, active connections, lock wait hoặc query latency chạm giới hạn. | Giảm query concurrency, batch size hoặc dùng read replica phù hợp. |
| Queue | Oldest message age vượt deadline hoặc backlog tăng liên tục. | Kiểm tra worker errors/dependency; không tăng worker mù quáng. |
| External API | 429, 5xx hoặc quota throttling tăng. | Giảm request rate và tôn trọng Retry-After. |

Ngưỡng phải xuất phát từ SLO và capacity đã đo. Ví dụ, nếu API P99 budget là 400 ms, không nên đợi P99 lên 2 giây mới dừng batch. Có thể đặt cảnh báo ở mức thấp hơn để có thời gian phản ứng. Cũng cần phân biệt spike ngắn với vi phạm kéo dài; dùng nhiều cửa sổ hoặc threshold liên tiếp để tránh pause/resume liên tục.

Một chính sách vận hành có thể gồm:

1. Bắt đầu với một worker và concurrency thấp.
2. Tăng từng bước sau khi metric online ổn định.
3. Giữ mỗi bước đủ lâu để quan sát queue và dependency.
4. Dừng tăng khi throughput job không cải thiện tương xứng.
5. Tự động giảm concurrency khi guardrail online vi phạm.
6. Chỉ resume khi metric ổn định trở lại và nguyên nhân đã rõ.

## 14. Đánh giá tác động qua một tình huống thực tế

Giả sử hệ thống thương mại điện tử có checkout API và một Job tái tính toán báo cáo đơn hàng. API và Job cùng ghi vào database production.

Khi Job chạy với parallelism 2:

- API P95 tăng nhẹ nhưng còn trong SLO.
- Database connection pool còn headroom.
- Queue report giảm đều.
- CPU và I/O node ổn định.

Khi tăng parallelism lên 12:

- Worker tạo nhiều truy vấn tổng hợp và bulk write.
- Database active connections và lock wait tăng.
- Checkout API chờ connection lâu hơn.
- API P99 và timeout tăng, dù CPU của API Pod không cao.
- Job throughput gần như không tăng vì database đã là bottleneck.

Chẩn đoán đúng là dependency database bị bão hòa, không phải thiếu API replica. Thêm API Pod có thể làm số connection tới database tăng thêm. Các biện pháp phù hợp:

- Hạ Job parallelism và giới hạn query concurrency.
- Chạy truy vấn báo cáo trên read replica nếu dữ liệu và độ trễ replication chấp nhận được.
- Tạo snapshot hoặc staging dataset phù hợp cho báo cáo.
- Chia truy vấn theo partition và batch nhỏ.
- Dùng connection pool riêng với giới hạn thấp cho Job.
- Chuyển Job sang node pool batch để giảm CPU/I/O contention tại node.
- Chạy trong quiet window nếu deadline cho phép.
- Theo dõi checkout P95/P99, DB pool wait và lock wait trong suốt lần chạy tiếp theo.

Ví dụ này cho thấy phải chọn biện pháp theo đúng nút thắt. Node isolation giúp khi tranh chấp ở node; nó không sửa được database đã bão hòa.

## 15. Công cụ kiểm tra trong Kubernetes

Các lệnh sau giúp xem tài nguyên, trạng thái Job và dấu hiệu tranh chấp. Metric chi tiết về throttling, disk I/O và database thường cần hệ thống monitoring riêng.

~~~bash
# Xem Job và Pod do Job tạo
kubectl get jobs -n batch
kubectl get pods -n batch -o wide

# Xem tài nguyên hiện tại nếu Metrics Server có sẵn
kubectl top pods -n batch
kubectl top pods -n production
kubectl top nodes

# Xem requests/limits của workload
kubectl get job thumbnail-rebuild -n batch -o yaml
kubectl describe pod <worker-pod> -n batch

# Xem sự kiện scheduling, OOM và eviction
kubectl get events -n batch --sort-by=.lastTimestamp
kubectl get events -n production --sort-by=.lastTimestamp

# Xem quota và giới hạn namespace
kubectl get resourcequota -n batch
kubectl describe resourcequota batch-budget -n batch
kubectl get limitrange -n batch

# Xem HPA của dịch vụ online nếu có
kubectl get hpa -n production
kubectl describe hpa <online-hpa> -n production

# Tạm dừng một CronJob để ngăn lần chạy mới
kubectl patch cronjob daily-summary -n batch \
  --type merge -p '{"spec":{"suspend":true}}'
~~~

Lệnh patch cuối chỉ suspend các lần tạo Job mới từ CronJob; nó không tự dừng Job đang chạy. Nếu cần dừng công việc hiện tại, phải đánh giá checkpoint/idempotency và thao tác với Job/Pod theo runbook. Không xóa Pod worker một cách tùy tiện nếu việc đó khiến Job retry toàn bộ batch hoặc tạo thêm tải.

Khi xem CPU/memory bằng kubectl top, nhớ rằng đây là snapshot ngắn hạn. Để đánh giá peak, throttling, I/O latency và P99 online, cần dashboard/time series có cửa sổ đủ dài.

## 16. Các lỗi thường gặp khi đánh giá tác động

- **Chỉ nhìn CPU của Job:** bỏ qua database, network, disk và tác động đến API.
- **Tăng parallelism theo queue depth mà không đo dependency:** backlog giảm chậm hơn nhưng database có thể bị quá tải.
- **Chỉ đo trung bình:** che giấu P99 latency, peak connection và memory spike.
- **Dùng limits thay cho capacity planning:** limit không tạo thêm CPU/memory vật lý cho node.
- **Cho batch cùng priority với online mà không có quota:** workload nền có thể tranh tài nguyên khi node bận.
- **Cô lập node nhưng quên dependency:** database và external API vẫn bị dùng chung.
- **Chạy CronJob cùng giờ:** nhiều batch tạo burst đồng thời.
- **Retry ngay khi dependency lỗi:** tạo retry storm và làm chậm quá trình phục hồi.
- **Không giới hạn connection pool:** số worker nhân lên thành số connection lớn hơn dự kiến.
- **Không có guardrail tự động:** chỉ giảm tải sau khi SLO đã bị vi phạm lâu.
- **Dừng Pod mà không có checkpoint:** job phải chạy lại nhiều công việc, tăng tải và có thể tạo side effect trùng.
- **Nhầm quota với reservation:** ResourceQuota giới hạn tổng sử dụng namespace nhưng không dành riêng CPU cho online trên từng node.

## 17. Checklist trước khi chạy batch trong production

- [ ] Phân loại mức quan trọng và deadline của tác vụ nền.
- [ ] Xác định dịch vụ online và SLO cần bảo vệ.
- [ ] Đo baseline online trong điều kiện bình thường và peak.
- [ ] Xác định CPU, memory, disk, network và dependency bottleneck.
- [ ] Đặt requests/limits dựa trên số đo thực tế.
- [ ] Giới hạn Job parallelism và worker-level concurrency.
- [ ] Giới hạn connection pool và API rate của dependency.
- [ ] Kiểm tra ResourceQuota, LimitRange và PriorityClass.
- [ ] Quyết định có cần node pool riêng hoặc quiet window không.
- [ ] Đảm bảo retry có backoff, jitter và giới hạn.
- [ ] Thiết kế checkpoint/idempotency để có thể pause hoặc retry an toàn.
- [ ] Đặt guardrail cho latency, error rate, throttling, memory pressure và DB pool wait.
- [ ] Thử nghiệm từng mức concurrency và lưu kết quả.
- [ ] Có cách pause batch và runbook khôi phục khi online SLO bị ảnh hưởng.
- [ ] Kiểm tra queue age và deadline để bảo đảm giảm tải không làm backlog vượt giới hạn.

## 18. Câu hỏi tự kiểm tra

1. Vì sao tách Job thành Pod riêng chưa đủ để tránh ảnh hưởng dịch vụ online?
2. Những tài nguyên và dependency nào cần đo khi đánh giá một background job?
3. Baseline cần được thu thập trong những điều kiện tải nào?
4. CPU request và CPU limit ảnh hưởng đến scheduling và contention ra sao?
5. Vì sao CPU throttling có thể làm API latency tăng dù CPU usage trung bình chưa đạt 100%?
6. Một Job có parallelism 8 và mỗi Pod chạy 10 task đồng thời có thể tạo bao nhiêu task hoạt động?
7. Làm thế nào ước lượng số database connection tối đa từ worker replicas và pool size?
8. ResourceQuota và node pool riêng giải quyết hai loại rủi ro khác nhau như thế nào?
9. Vì sao PriorityClass với preemptionPolicy: Never không phải hard isolation?
10. CronJob concurrencyPolicy Forbid có ngăn mọi background job khác chạy đồng thời không?
11. Queue depth cao nhưng throughput không tăng khi thêm worker gợi ý nút thắt nào?
12. Những guardrail nào nên kích hoạt pause hoặc giảm concurrency trước khi online SLO bị vi phạm nghiêm trọng?

Đánh giá tác động tải của tác vụ nền cần bắt đầu từ SLO của dịch vụ online và số đo baseline, sau đó kiểm tra phần tài nguyên và dependency mà job dùng chung. Giới hạn requests, parallelism, worker concurrency, connection pool và tốc độ gọi API giúp kiểm soát tải; node pool, quota và priority policy bổ sung lớp bảo vệ ở scheduling. Khi có thử nghiệm tăng tải theo từng bước, guardrail rõ ràng và cơ chế pause/backpressure, đội ngũ có thể hoàn thành batch mà vẫn giữ dịch vụ đang phục vụ trong giới hạn chất lượng đã cam kết.

