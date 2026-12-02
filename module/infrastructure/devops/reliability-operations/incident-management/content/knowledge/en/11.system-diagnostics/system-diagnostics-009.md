# Kiểm tra giới hạn tài nguyên, hàng đợi và điểm nghẽn

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mối quan hệ giữa **tải đầu vào**, **năng lực xử lý**, **mức sử dụng**, **saturation**, **thông lượng hữu ích**, **độ dài/tuổi hàng đợi** và **thời gian hoàn thành hành trình người dùng**.
- Phân biệt một tài nguyên có mức sử dụng cao với **điểm nghẽn đang giới hạn throughput**; tìm bước mà tải đến vượt khả năng phục vụ hoặc công việc bị giữ lại lâu nhất.
- Kiểm tra có hệ thống các giới hạn **CPU, bộ nhớ, I/O, mạng, file descriptor, connection/thread pool, database, queue/broker, worker concurrency và autoscaling** mà không làm production suy giảm thêm.
- Dùng metrics, logs, traces và chỉ số nghiệp vụ để xác lập giả thuyết có thể kiểm chứng; đọc đúng các dấu hiệu như **CPU throttling, OOM/restart, lock wait, pool acquire, consumer lag, queue age, retry/requeue và DLQ**.
- Chọn giảm thiểu theo tác động và rủi ro dưới sự điều phối **Incident Command**, kiểm soát việc tăng capacity, điều tiết tải và xác nhận phục hồi sau khi backlog được xử lý an toàn.
- Chuyển bằng chứng về giới hạn tài nguyên thành cải tiến **runbook, alert, capacity planning, postmortem không đổ lỗi và game day**.

## 1. Một hệ thống chậm không nhất thiết thiếu CPU

Khi người dùng báo đơn hàng, hóa đơn hoặc thông báo bị trễ, phản xạ thường gặp là mở CPU dashboard, thấy 90% rồi tăng số pod. Nhưng mức sử dụng CPU cao **chưa chứng minh CPU là điểm nghẽn**, và CPU thấp **không chứng minh hệ thống đủ năng lực**.

Ví dụ, một worker có CPU 30% vẫn chỉ xử lý được 50 job/phút vì tất cả các luồng đều chờ kết nối database. Ngược lại, một worker nén PDF có CPU 95% và xử lý 500 job/phút trong khi chỉ có 200 job/phút đi vào có thể vẫn đáp ứng tốt nhu cầu. Chẩn đoán đúng phải nối **tài nguyên**, **dòng công việc** và **tác động người dùng**.

Trong module **DEVOPS_INCIDENT_MANAGEMENT**, bài này tập trung vào pha chẩn đoán hệ thống của chu trình: phát hiện tác động, phân cấp severity, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục và cập nhật thông tin. Một biểu đồ kỹ thuật là **bằng chứng để ra quyết định**, không thay thế tiêu chí thành công nghiệp vụ.

> **Nguyên tắc:** Bắt đầu từ điều người dùng không hoàn tất được, lần theo hàng đợi và điểm chờ của mỗi bước, rồi xác minh giới hạn nào thực sự làm giảm **throughput hoàn thành hữu ích**. Đừng mở rộng capacity hoặc phát lại công việc chỉ vì thấy queue dài.

### 1.1. Phân biệt các thuật ngữ

| Thuật ngữ | Ý nghĩa vận hành | Câu hỏi cần hỏi |
| --- | --- | --- |
| **Offered load / arrival rate** | Tốc độ công việc mới được đưa tới hệ thống | Mỗi phút có bao nhiêu **logical operations** mới? |
| **Service capacity** | Năng lực xử lý bền vững trong điều kiện đã định | Ở tải/loại việc hiện tại, tối đa hoàn tất bao nhiêu? |
| **Throughput hữu ích** | Công việc **hoàn tất thành công** trong một đơn vị thời gian | Có bao nhiêu đơn/hóa đơn đạt trạng thái cuối hợp lệ? |
| **Utilization** | Phần năng lực tài nguyên đang được dùng | CPU cores đang dùng, pool connections đang sử dụng là bao nhiêu? |
| **Saturation** | Áp lực vượt hoặc sát giới hạn, thường thể hiện ở chờ/từ chối/throttling | Có queue wait, throttled, rejected, OOM hoặc lock wait không? |
| **Queue depth** | Số đơn vị công việc đang chờ theo định nghĩa của queue | Có tính in-flight, retry, scheduled, DLQ không? |
| **Queue age** | Thời gian công việc đã chờ; có thể là tuổi item cũ nhất | Người dùng lâu nhất đang bị chậm bao lâu? |
| **Concurrency / in-flight** | Số công việc được giữ và chưa hoàn tất cùng lúc | Chúng đang chạy hay đang chờ I/O/lock/pool? |
| **Bottleneck** | Khâu đang giới hạn thông lượng/độ trễ của đường xử lý xét đến | Nếu khâu đó tốt hơn, business outcome có cải thiện? |
| **Backpressure** | Tín hiệu hoặc cơ chế khiến upstream điều tiết khi downstream không theo kịp | Có từ chối, giảm tốc độ hoặc giữ queue có giới hạn không? |

**Giới hạn cấu hình** không đồng nghĩa **điểm nghẽn đang hoạt động**. Việc một HPA có `maxReplicas=8` chỉ trở thành vấn đề về capacity khi workload cần năng lực cao hơn số instance hiện có và không có khâu khác đang giới hạn kết quả.

### 1.2. Phân biệt triệu chứng với cơ chế

| Dữ kiện | Có thể là triệu chứng | Điều cần kiểm chứng |
| --- | --- | --- |
| Người dùng đợi hóa đơn 8 phút | Tác động nghiệp vụ | Job có vào queue, được nhận, hoàn tất hay lỗi không? |
| Queue backlog = 2.000 | Tác vụ đang tích lũy | Enqueue nhanh hơn completion, consumer giảm hay metric bao gồm retry? |
| CPU throttled periods cao | Bị giới hạn CPU theo quota trong những chu kỳ đo | Tác động lên service time/throughput có phù hợp timeline không? |
| Database connections đạt max | Pool/DB limit bị chạm | Đang chạy query hay nhiều connection bị giữ mà không làm việc? |
| Consumer lag tăng | Vị trí đọc trong stream tụt lại phía sau producer | Có partition bị kẹt, xử lý chậm, rebalance hoặc timestamp delay không? |
| 503/reject tăng | Cơ chế bảo vệ hoặc tài nguyên hết khả năng phục vụ | Đây là trigger hay phản ứng fail-fast sau khi downstream đã chậm? |

Một chỉ số có thể là *triệu chứng của khâu A* nhưng đồng thời là *nguyên nhân trực tiếp làm khâu B chậm*. Điều quan trọng là xác định **đang giải thích kết quả nào**.

## 2. Mô hình dòng công việc và hàng đợi

### 2.1. Vẽ đúng đường đi của một logical operation

Trước khi chẩn đoán, hình dung các bước có thể giữ việc lại:

```mermaid
flowchart LR
    U[Người dùng yêu cầu hóa đơn] --> A[Billing API]
    A --> B[(Job store / outbox)]
    B --> Q[[Invoice jobs queue]]
    Q --> W[Invoice worker]
    W --> R[PDF renderer]
    R --> S[(Object storage)]
    W --> D[(Invoice status DB)]
    D --> N[Thông báo hoàn tất]
    N --> U
```

API có thể trả `202 Accepted` khi đã ghi job; **nghiệp vụ chỉ thành công** khi bản PDF hợp lệ đã được tạo, lưu, ghi trạng thái và sẵn sàng cho người dùng theo yêu cầu. Nếu queue là nơi chính gây chờ, HTTP API có thể xanh hoàn toàn trong khi thời gian hoàn thành nghiệp vụ vượt giới hạn.

Ở mỗi cạnh cần có:

- Tốc độ đi vào, tốc độ xử lý thành công và lỗi.
- Số việc đang chờ và số đang xử lý (in-flight).
- Thời gian chờ, thời gian thực hiện và thời gian hoàn tất đầu-cuối.
- Retry, requeue, DLQ và chính sách ack.
- Thông tin cohort (version, region, loại tác vụ) và một khóa liên kết logical operation.

### 2.2. Backlog tăng khi lượng công việc vào lớn hơn ra

Với một queue mà mỗi job được đếm **một lần** và không có đường requeue đặc biệt, trong một khoảng thời gian:

```text
backlog_end ≈ backlog_start
              + logical_jobs_arrived
              - logical_jobs_completed
              - logical_jobs_removed_by_other_terminal_paths
```

Nếu mỗi phút có 400 job mới mà chỉ 250 job hoàn thành, backlog có xu hướng tăng khoảng **150 job/phút**, sau 10 phút khoảng **1.500 job**, với điều kiện các số đo cùng phạm vi và cùng đơn vị. Với broker at-least-once, các metric `messages_published` có thể đếm cả retry/requeue; ack không nhất thiết là business success. **Không lấy hiệu hai counter bất kỳ rồi gọi đó là backlog.**

Ví dụ: một job được consumer đọc, lỗi, requeue rồi đọc lại. Broker có thể ghi hai deliveries nhưng nghiệp vụ vẫn có **một** job logic chưa hoàn thành. Để chẩn đoán hiệu quả, nên tách:

1. **New jobs** — công việc nghiệp vụ mới.
2. **Attempts/deliveries** — tổng số lần thử xử lý.
3. **Successes** — job có trạng thái cuối thành công, không đếm trùng.
4. **Failures and terminal dispositions** — từ chối, hủy có chủ đích, DLQ.
5. **Ready/in-flight/scheduled/retry/DLQ** — từng vùng của backlog theo broker/ứng dụng.

### 2.3. Độ dài queue và tuổi queue trả lời hai câu hỏi khác nhau

Queue depth cao có thể là một **burst ngắn** mà worker đang rút dần nhanh; nó không nhất thiết làm vi phạm mục tiêu nếu tuổi job thấp. Ngược lại, một queue chỉ vài chục item vẫn có thể chứa một job bị chặn hàng giờ do **head-of-line blocking** hoặc một partition không được xử lý.

Hãy đo:

| Metric | Câu hỏi | Bẫy |
| --- | --- | --- |
| Ready jobs | Có bao nhiêu việc chưa được consumer nhận? | Không gồm in-flight ở nhiều broker |
| Oldest ready job age | Có job nào chờ quá lâu không? | Có thể thấp giả nếu item già bị chuyển sang in-flight/DLQ |
| End-to-end completion time | Người dùng chờ từ lúc yêu cầu tới trạng thái cuối bao lâu? | Phải bao gồm queue wait, retries và công đoạn sau worker |
| Consumer active / partitions assigned | Worker có thực sự nhận được việc không? | Nhiều pod không có nghĩa nhiều consumer hữu ích |
| Enqueue rate vs successful completion rate | Queue có xu hướng tích hay được xử lý dần? | Retry hoặc delayed messages gây lệch |
| DLQ and retry backlog | Công việc có bị chuyển sang nhánh lỗi không? | Ready queue giảm vì DLQ tăng không phải phục hồi nghiệp vụ |

### 2.4. Little's Law: dùng được khi nào?

Trong hệ thống ổn định với định nghĩa nhất quán về luồng và thời gian lưu trú, **Little's Law** liên hệ số công việc trung bình trong hệ thống (`L`), throughput/arrival rate trung bình (`λ`) và thời gian trung bình trong hệ thống (`W`):

```text
L = λ × W

Ví dụ ở trạng thái ổn định:
  10 job/giây × 3 giây trong hệ thống ≈ 30 job trung bình
```

Nếu queue đang tăng liên tục, hệ thống **chưa ở trạng thái ổn định**, không được lấy công thức để dự đoán chính xác backlog hoặc thời gian đợi tức thời. Cũng phải chọn đúng ranh giới: thời gian từ nhận request đến hoàn tất nghiệp vụ khác thời gian nằm trong broker.

Một chỉ dấu quan trọng là khi utilization tiến gần giới hạn, **thời gian chờ có thể tăng phi tuyến** do biến thiên thời gian xử lý, burst traffic, tranh chấp tài nguyên và lịch phục vụ. Tránh suy rằng tăng tải 10% chỉ làm latency tăng 10%.

## 3. Các nhóm giới hạn tài nguyên và dấu vết cần kiểm tra

### 3.1. CPU: sử dụng, throttling và thời gian xử lý

Một pod tiêu thụ nhiều CPU có thể là điều bình thường với tác vụ nén hoặc render. Để xác định CPU đang giới hạn throughput, cần xem đồng thời:

- CPU sử dụng theo **cores** và theo pod/container; so với **requests/limits** nếu dùng Kubernetes.
- Số chu kỳ bị **CFS throttling** hoặc chỉ số tương đương theo phiên bản cgroup/runtime.
- Thời gian xử lý job, run queue, latency và successful jobs/sec.
- Số pod/replicas hiện tại, target HPA, max replicas, resource requests và lịch thay đổi version.
- CPU thực tế ở node và khả năng scheduling thêm pod; nút “tăng replicas” không tạo capacity nếu cluster không còn chỗ.

Một container có CPU usage thấp hơn `limit` nhưng vẫn bị throttling trong các burst ngắn; trung bình 5 phút có thể che peak. Ngược lại, tỷ lệ chu kỳ CFS throttled cao **không trực tiếp tương đương** phần trăm CPU time bị mất hoặc phần trăm hiệu năng giảm. Phải đối chiếu workload, thời gian xử lý và throughput.

### 3.2. Bộ nhớ, GC và OOM

Các tín hiệu:

- Working set/RSS so với memory limit, xu hướng tăng và biến động theo job size.
- Heap, GC pause, allocation rate, major page faults và swap pressure nếu có.
- OOMKilled, restarts, container exit reason, readiness thay đổi.
- Concurrent jobs hoặc buffer/batch quá lớn, memory giữ sau khi job kết thúc.

**CPU thấp + thời gian xử lý tăng** có thể là GC pause, memory reclaim hoặc chờ I/O. **Memory cao** không tự chứng minh memory leak: có thể là cache hợp lệ. Cần so theo thời gian, sau GC, theo version/cỡ job và lượng công việc. Không bật heap dump lớn trên production đang cạn bộ nhớ mà chưa đánh giá tác động và dữ liệu nhạy cảm.

### 3.3. I/O và network

Đối với disk/object storage/network, đo **latency và hàng đợi** thay vì chỉ throughput:

| Tài nguyên | Metric hữu ích | Vì sao chỉ nhìn % sử dụng là chưa đủ |
| --- | --- | --- |
| Disk | p95/p99 I/O latency, IOPS, queue depth, throttling, errors | Disk bận có thể phục vụ nhanh; hoặc I/O chậm do contention/cloud quota |
| Object storage | request duration, 429/5xx, time-to-first-byte, retries | Băng thông không cao vẫn có thể bị giới hạn request rate |
| Network | RTT, retransmission/loss, connect/TLS latency, timeouts, bandwidth | Kết nối chậm do packet loss mà CPU thấp |
| File descriptors | FD usage, `EMFILE`, socket state, connection churn | Cạn FD khiến không mở được socket dù CPU còn |
| DNS/TLS | error, lookup/connect time, cert expiry, handshake failures | Timeout trước khi request đến downstream khác timeout server xử lý |

Nếu kết luận do “network”, cần chỉ ra cạnh và bước cụ thể (resolve, connect, TLS, read, write), không dùng một biểu đồ ping từ máy người trực làm đại diện toàn bộ đường đi của người dùng.

### 3.4. Database, connection pool và khóa

Một DB có CPU thấp nhưng nhiều request vẫn chờ vì:

- Pool phía ứng dụng hết slot, caller đợi **acquire connection**.
- Query chờ lock, transaction giữ khóa quá lâu.
- Storage I/O hoặc log flush chậm.
- Số connection đạt ngưỡng database, quá nhiều connection gây context switching.
- Query plan thay đổi, thiếu index, hot row/partition hoặc replication lag ảnh hưởng nhánh đọc.

Phân biệt **pool wait trước khi có kết nối** với **query execution sau khi lấy được kết nối**. Tăng pool size có thể làm DB quá tải nặng hơn nếu query đang chậm; tăng worker replicas cũng có thể nhân tổng số connection (`pods × pool_size_per_pod`) vượt database max connections.

| Quan sát | Giả thuyết cần kiểm tra |
| --- | --- |
| Pool acquire p95 tăng, active đạt pool max | Pool limit thấp hoặc connection bị giữ lâu; xem thời gian query/transaction |
| Active connections thấp, lock wait cao | Một số giao dịch đang chặn công việc; tăng pool không giải quyết lock |
| Query p95 tăng nhưng pool wait không tăng | Query/DB I/O/lock chậm hoặc query mix thay đổi |
| Connection error tăng khi scale pods | Tổng kết nối có thể vượt giới hạn DB |
| Replica lag tăng | Nhánh đọc có thể trả dữ liệu cũ; không dùng replica cho đối soát cần nhất quán nếu không phù hợp |

### 3.5. Broker, worker concurrency và giới hạn song song thực tế

Với message broker/stream, số pod tăng không đảm bảo số tác vụ chạy song song tăng. Một số giới hạn thường gặp:

- **Partition count:** trong cùng consumer group của một hệ thống partitioned stream, số partition có thể giới hạn số consumer nhận dữ liệu đồng thời.
- **Prefetch/concurrency per worker:** mức lấy trước, số luồng, giới hạn in-flight và xử lý tuần tự theo key.
- **Ack/retry semantics:** message processing thất bại liên tục, requeue, nack, DLQ hoặc visibility timeout dẫn tới xử lý lại.
- **Message size và thời gian xử lý:** một vài item lớn có thể chặn partition, trong khi dashboard hiển thị hàng đợi nhỏ.
- **Downstream capacity:** tăng consumer khiến database, API bên ngoài hoặc object storage bão hòa.

Đối với Kafka-like systems, **consumer lag** thường phản ánh khoảng cách giữa offset mà consumer đã xử lý/commit và phần dữ liệu mới ở partition, nhưng ý nghĩa cụ thể phụ thuộc metric và cách commit. Lag giảm chưa chắc business state hoàn tất nếu commit xảy ra trước side effect. Với broker kiểu queue, có thể có metric ready, unacked, delayed và DLQ khác nhau; không suy chúng là một số đếm duy nhất.

### 3.6. Autoscaling: scale có thực sự tạo throughput?

Một biểu đồ “desired replicas tăng” chưa chứng minh đã có worker mới **ready và xử lý thành công**. Kiểm tra:

1. **Trigger scale:** CPU/memory, queue length/age hay custom metric nào đang điều khiển autoscaler?
2. **Ceiling:** `maxReplicas`, quota, namespace, cluster/node capacity.
3. **Ready time:** pod scheduling, image pull, init, readiness, warmup, connection establishment.
4. **Useful concurrency:** partition, consumer group assignment, resource per replica.
5. **Downstream headroom:** storage, DB, provider, rate limit.
6. **Feedback behavior:** scale theo CPU có thể không phản ứng khi worker bị **I/O-bound**, còn scale theo queue có thể overshoot nếu metric lag/age trễ.

Chỉ thay đổi giới hạn HPA nếu hiểu trigger, chỗ nghẽn thật, ảnh hưởng chi phí và tác dụng phụ. Autoscaling là cơ chế mở rộng năng lực dưới điều kiện nhất định, không phải biện pháp chữa mọi lỗi chẩn đoán.

## 4. Tìm điểm nghẽn bằng bằng chứng, không phải bằng đồ thị đỏ nhất

### 4.1. Bắt đầu từ kết quả người dùng và khoanh phạm vi

Hỏi: “Đơn có được nhận nhưng hóa đơn không xuất hiện?”; “Lỗi chỉ xảy ra khi tạo PDF cỡ lớn?”; “Mọi vùng hay chỉ region A?”; “Business completion SLI đang ở mức nào và thay đổi từ khi nào?”

Giữ riêng:

- `T0`: lúc hành trình người dùng bắt đầu suy giảm.
- `T_detect`: lúc alert hoặc nhân sự phát hiện.
- `T_change`: deploy, cấu hình, traffic hay dependency change.
- `T_mitigate` và `T_recover`: lúc hành động có hiệu lực và kết quả nghiệp vụ phục hồi.

Đừng lấy thời điểm alert làm T0 khi telemetry cho thấy ảnh hưởng đã bắt đầu sớm hơn. Phân cấp severity theo tác động và chính sách tổ chức, không chỉ từ một ngưỡng CPU 90%.

### 4.2. Tìm bước giới hạn throughput

Một cách nhanh là xác định **ở đâu dòng việc dồn lại**:

```mermaid
flowchart TD
    A[Business completion SLI giảm] --> B[Đối chiếu new jobs, success, queue age]
    B --> C{Arrivals vượt successful completions?}
    C -- Không --> D[Kiểm tra deadline, trạng thái cuối, lỗi đo hoặc job cụ thể bị kẹt]
    C -- Có --> E[Khoanh queue/consumer đang tích việc]
    E --> F{Consumer active và xử lý?}
    F -- Không --> G[Readiness, crash, partition assignment, config]
    F -- Có --> H[So service time, in-flight và thời gian chờ]
    H --> I{Khâu nào chạm giới hạn?}
    I --> J[CPU/memory/IO/pool/lock/downstream]
    J --> K[Kiểm tra giả thuyết và guardrails]
    K --> L[IC chọn giảm thiểu an toàn]
    L --> M[Đo thành công nghiệp vụ, backlog và công việc tồn]
    D --> K
    G --> K
```

**Điểm nghẽn không nhất thiết là nơi có latency lớn nhất**: một bước có latency cao nhưng throughput đủ có thể không giới hạn cả hệ thống, trong khi một tài nguyên hạn chế số công việc đồng thời có thể giữ backlog dài. Cần nhìn **thời gian nằm trong bước** và **năng lực xử lý hữu ích**.

### 4.3. Một bảng kiểm định giả thuyết

| Giả thuyết | Nếu đúng dự đoán | Bằng chứng làm yếu |
| --- | --- | --- |
| **H1: producer tăng tải** | New logical jobs/min tăng trước queue depth; worker throughput không tăng tương ứng | New jobs ổn định nhưng service time tăng |
| **H2: CPU quota giới hạn worker** | Throttled periods/processing time tăng, CPU limit thấp; completion giảm theo workload | Throttle không đổi, chủ yếu chờ DB pool/I/O |
| **H3: database pool nghẽn** | Pool acquire wait/in-flight ở max, DB time hoặc connection holding dài | Pool wait thấp, renderer CPU chiếm critical path |
| **H4: giới hạn consumer partitions** | Pods ready tăng nhưng active assignments/throughput không tăng | Partitions đủ, mọi consumer đều đang xử lý tối đa |
| **H5: retry amplification** | Attempts/job tăng khi new jobs không đổi, downstream load tăng | Attempts/logical job ổn định, không có requeue đáng kể |
| **H6: quan sát sai** | Chỉ metric thay đổi, job state và số hoàn tất nghiệp vụ vẫn bình thường | Completion SLI và transaction state đều suy giảm |

Các giả thuyết có thể đồng thời đúng: một bản render mới tốn CPU hơn (trigger), pod bị giới hạn CPU (bottleneck), autoscaler chạm trần (yếu tố góp phần), retry thiếu backoff (khuếch đại). Tránh dừng ở một từ “CPU cao” như lời giải thích đầy đủ.

## 5. Truy vấn PromQL và dashboard minh họa

**Các tên metric, nhãn và dashboard dưới đây là giả định.** Cần điều chỉnh theo instrumentation, loại metric, đơn vị và các biến thể của exporter/runtime. Không sao chép truy vấn như thể chúng chắc chắn tồn tại trong production.

### 5.1. Tốc độ tạo job và hoàn tất thành công

```promql
# Job nghiệp vụ mới được đưa vào hệ thống mỗi phút
60 * sum by (region) (
  rate(invoice_jobs_enqueued_total{
    kind="new_invoice"
  }[5m])
)
```

```promql
# Job có trạng thái cuối thành công mỗi phút
60 * sum by (region) (
  rate(invoice_jobs_completed_total{
    outcome="success"
  }[5m])
)
```

Nếu counter completed có thể được phát **nhiều lần cho một job** do retry hoặc duplicate processing, nó chưa đo unique completed operations. Tương tự, việc message ack có thể xảy ra trước commit; hãy xác nhận ngữ nghĩa counter trước khi đối chiếu số liệu.

### 5.2. Ready backlog, in-flight và tuổi job cũ nhất

```promql
# Số job sẵn sàng trong queue, giả định là gauge
sum by (region) (
  invoice_queue_ready_jobs{queue="invoice-jobs"}
)
```

```promql
# Tuổi job cũ nhất còn chờ, giả định là gauge tính bằng giây
max by (region) (
  invoice_queue_oldest_age_seconds{queue="invoice-jobs"}
)
```

Đọc cùng `in_flight`, retry delay, DLQ và completion SLI. Một broker có thể loại job in-flight khỏi ready queue nên ready giảm chưa chắc người dùng đã được phục vụ. Nếu oldest age bằng 0 khi consumer lấy item quá hạn rồi xử lý lâu, business end-to-end age vẫn có thể tăng.

### 5.3. CPU usage và throttled periods theo pod

```promql
# CPU usage đo bằng số core trung bình theo pod
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="billing",
    container="invoice-worker"
  }[5m])
)
```

```promql
# Tỷ lệ chu kỳ CFS bị throttling (khi exporter/runtime hỗ trợ)
sum by (pod) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="billing",
    container="invoice-worker"
  }[5m])
)
/
clamp_min(
  sum by (pod) (
    rate(container_cpu_cfs_periods_total{
      namespace="billing",
      container="invoice-worker"
    }[5m])
  ),
  1e-6
)
```

**Không diễn giải tỷ lệ chu kỳ bị throttling thành “CPU chậm đi X%”**. Cần đối chiếu thời gian xử lý job, CPU quota, resource requests/limits và cấu hình CFS/cgroup. Một số môi trường không phát các metric đó hoặc có tên khác.

### 5.4. Giới hạn HPA và replica hiện tại

```promql
# Ví dụ nếu kube-state-metrics xuất các metric này
kube_horizontalpodautoscaler_status_current_replicas{
  namespace="billing", horizontalpodautoscaler="invoice-worker"
}
```

```promql
kube_horizontalpodautoscaler_spec_max_replicas{
  namespace="billing", horizontalpodautoscaler="invoice-worker"
}
```

Hãy so thêm desired/current/available/ready replicas, scheduling failures và worker throughput. HPA có thể báo current = max nhưng không có nghĩa mọi pod ready, không có nghĩa mỗi pod nhận được partition, và không có nghĩa downstream chịu thêm tải.

### 5.5. p95 processing time của worker

```promql
# Classic histogram; bucket quan sát thời gian job xử lý (giây)
histogram_quantile(
  0.95,
  sum by (le, region, version) (
    rate(invoice_job_processing_seconds_bucket[5m])
  )
)
```

Processing time của worker **không bao gồm thời gian chờ queue** nếu instrumentation chỉ bọc handler. Cần thêm metric thời gian **từ lúc job được tạo tới trạng thái cuối**, và đảm bảo bucket/sample count đủ tin cậy. Không lấy trung bình các p95 vùng để tính p95 chung.

### 5.6. Pool wait và lỗi tài nguyên

Với DB pool, theo dõi gauge active/idle/pending và histogram acquire time nếu có; với bộ nhớ, quan sát working set, OOMKill và restart; với object storage, xem request errors/throttling và RTT. Không giả định metric `db_pool_wait_seconds` hay `worker_gc_pause` có sẵn khi chưa instrument.

**Không dùng correlation ID/job ID làm nhãn metrics Prometheus**: mỗi job tạo giá trị mới, khiến cardinality nổ. Dùng nhãn có tập giá trị hữu hạn như queue, region, service, version, job_type/outcome; tra sự kiện cụ thể qua structured logs, traces hoặc exemplars nếu hỗ trợ.

## 6. Thử nghiệm chẩn đoán và thay đổi capacity phải an toàn

### 6.1. Ưu tiên quan sát không tác động trước

Thứ tự ví dụ:

| Phép kiểm tra | Giá trị thông tin | Rủi ro thường gặp |
| --- | --- | --- |
| So business SLI, enqueue, successful throughput và queue age trên dashboard hiện có | Xác nhận tác động và khâu tích backlog | Metric lag hoặc định nghĩa sai |
| Kiểm tra replica ready/max, pod restarts và throttling | Phân biệt thiếu capacity, crash và limit | Thường thấp nếu chỉ đọc |
| Lấy mẫu traces theo cùng loại job và version | Tìm renderer/DB/storage nào giữ critical path | Sampling không đại diện |
| Lọc structured logs theo correlation/job ID trong cửa sổ ngắn | Kiểm tra retry, lỗi cụ thể và trạng thái cuối | Query quá rộng có thể gây tải/lộ dữ liệu |
| Kiểm tra config diff, worker concurrency, HPA và quotas | Tìm thay đổi liên quan | Chỉ đọc tương đối an toàn |
| Thực hiện thay đổi concurrency/replica ở production | Có thể giảm backlog | Có thể làm downstream, DB hoặc node bão hòa |
| Replay toàn bộ DLQ/load test production | Không phải kiểm tra tối thiểu | Rủi ro dữ liệu trùng và quá tải nghiêm trọng |

Read-only **không luôn zero-risk**: full scan bảng lớn hoặc bật debug logging toàn diện vẫn có thể làm tình hình nặng thêm. Giới hạn phạm vi, lượng mẫu và quyền truy cập.

### 6.2. Khi nào tăng worker, khi nào phải giảm tải?

**Có thể cân nhắc tăng worker** khi:

- Backlog và queue age vượt mục tiêu do completed throughput thấp hơn new jobs.
- Các worker đều đang được giao việc, hoạt động ổn định, bottleneck nằm ở tài nguyên có thể mở rộng theo replica.
- Broker có đủ khả năng song song và downstream còn headroom.
- Quota/cluster còn chỗ, startup nhanh tương đối và có metric theo dõi hiệu quả.
- Thao tác có idempotency/đảm bảo dữ liệu và được runbook/owner cho phép.

**Nên cân nhắc điều tiết tải hoặc kiểm soát công việc** khi:

- Downstream đang chạm rate limit/DB connection/pool, thêm worker chỉ dồn nhiều request hơn.
- Retry storm tạo phần lớn offered load thay vì new business operations.
- Một job loại nặng, lỗi schema hoặc poison message cứ lặp lại làm nghẽn partition.
- Broker queue không giới hạn có nguy cơ ăn hết storage/memory.
- Có thể fail-fast hoặc trì hoãn tác vụ ít ưu tiên để giữ hành trình quan trọng, với chính sách nghiệp vụ rõ ràng.

Không coi hai hướng là lựa chọn tuyệt đối. Trong một incident, IC có thể chọn **kết hợp** rollback release nặng CPU, scale có giới hạn và giảm tốc upstream; nhưng phải ghi thứ tự/thời điểm thao tác để nhìn được hiệu quả.

### 6.3. Guardrails cho một thay đổi production

Trước khi thay đổi HPA, concurrency, pool, rate limit, circuit breaker hoặc routing, kiểm tra:

- **Owner và quyền hạn:** ai thực hiện, ai chấp thuận theo severity, ai ghi timeline?
- **Blast radius:** một worker/canary/cohort hay toàn bộ region?
- **Dữ liệu và idempotency:** job đang chạy có bị chạy lại, kết quả có được ghi trùng không?
- **Downstream headroom:** connection counts, rate limit, storage capacity, DB contention.
- **Mốc đo:** business completion, queue age/depth, error/DLQ, CPU/memory/pool, throughput.
- **Điều kiện dừng:** ví dụ queue age tăng, downstream 5xx tăng, OOM, số job trùng xuất hiện.
- **Rollback:** có thể quay về config cũ không, có cần drain in-flight không?
- **Truyền thông:** mô tả tác động và kết quả dự kiến mà không hứa khôi phục trước khi đo.

Tăng concurrency hoặc số pod **không phải phép thử vô hại** trên production. Với những biện pháp không chắc an toàn, dùng sandbox/staging hoặc game day được thiết kế sau incident.

## 7. Case study giả định: worker tạo hóa đơn chạm giới hạn CPU

> **Toàn bộ tên dịch vụ, thời điểm, định mức và số liệu trong phần này đều giả định để học phân tích, không phải khuyến nghị cấu hình production.**

### 7.1. Triệu chứng và các giả thuyết ban đầu

Một nền tảng xử lý hóa đơn qua queue. Billing API trả HTTP `202` ngay sau khi nhận yêu cầu; hệ thống cần tạo PDF, lưu object và ghi trạng thái `READY` trong khoảng thời gian nghiệp vụ cho phép.

Lúc **09:12**, nhiều người dùng báo chờ hóa đơn lâu. Alert trên HTTP API vẫn xanh, nhưng **tỷ lệ job hoàn tất đúng hạn** giảm từ **99,0% xuống 73%** từ khoảng **09:04**. Đội bắt đầu chẩn đoán với ba giả thuyết:

- **H1 – Spike tải hợp lệ:** new invoice jobs/min tăng mạnh.
- **H2 – CPU worker bị giới hạn sau rollout:** phiên bản renderer mới tốn nhiều CPU, nhưng HPA không thể scale thêm.
- **H3 – Object storage hoặc database chậm:** worker chủ yếu chờ I/O, tăng CPU/replica không giúp.

Đội không vội tăng pod hay replay job. IC phân công Investigator xem SLI và queue, một người kiểm tra resource/HPA, một người xem traces/logs và config timeline.

### 7.2. Timeline

| Mốc giờ giả định | Dữ kiện đã quan sát/giả định |
| --- | --- |
| 08:50–09:00 | Baseline: completion SLI gần 99%, queue age thấp |
| 09:01 | Rollout renderer v4.2 bắt đầu có hiệu lực ở worker |
| 09:04 | Worker processing duration tăng; queue oldest age bắt đầu tăng |
| 09:12 | Alert nghiệp vụ và phản ánh người dùng; Incident Commander phân cấp theo tác động |
| 09:15 | Thấy HPA đã ở trần 8 replicas, CPU throttled periods tăng mạnh |
| 09:19 | Trace cho thấy phần render CPU dài hơn; object storage RTT và DB pool wait gần baseline |
| 09:21 | IC quyết định rollback renderer sang phiên bản tương thích đã biết an toàn |
| 09:23 | Kiểm tra an toàn downstream; điều chỉnh có giới hạn số worker để xử lý tồn theo runbook |
| 09:33 | Queue age/backlog giảm nhưng còn job quá hạn |
| 09:50 | Sau đối soát, các job tồn được xử lý hoặc có kế hoạch khắc phục rõ owner, business SLI ổn định |

Các mốc dùng một timezone thống nhất; trong incident thật cần ghi event time, ingest lag, thời điểm thay đổi có hiệu lực và nguồn từng kết luận. Rollback là **biện pháp giảm thiểu**, không tự chứng minh một nguyên nhân gốc duy nhất.

### 7.3. Tại sao backlog hình thành?

Các chỉ số sau là **tốc độ trung bình và snapshot giả định**, không phải phép đối soát giao dịch chính xác:

| Chỉ số | Baseline 08:50–09:00 | Incident 09:05–09:15 | Sau giảm thiểu 09:23–09:33 |
| --- | ---: | ---: | ---: |
| New invoice jobs/phút | 240 | 245 | 242 |
| Unique jobs completed/phút | 245 | 90 | 355 |
| Backlog cuối cửa sổ (ước lượng) | 80 | 1.630 | 1.430 |
| p95 worker processing time | 1,6 giây | 6,0 giây | 1,8 giây |
| p95 end-to-end invoice ready time | 12 giây | 8 phút | 3 phút |
| CPU throttled periods ratio (8 pods, giả định) | 4% | 42% | Giảm rõ sau rollback |
| HPA current / max replicas | 8 / 8 | 8 / 8 | 12 / 12 (điều chỉnh có kiểm soát) |
| Object storage request p95 | 90 ms | 95 ms | 92 ms |
| DB pool acquire p95 | 8 ms | 9 ms | 8 ms |

Giả sử backlog ở 09:05 khoảng **80 jobs** và job/new/success được đếm không trùng, từ 09:05 đến 09:15:

```text
Backlog tăng gần đúng trong 10 phút
= (245 - 90) jobs/phút × 10 phút
= 1.550 jobs

Backlog cuối ≈ 80 + 1.550 = 1.630 jobs
```

Giả sử từ **09:15 đến 09:21** workload vẫn gần mức incident, backlog tăng tiếp khoảng **6 × 155 = 930 jobs**, từ 1.630 lên xấp xỉ **2.560 jobs**. Trong giai đoạn **09:21–09:23**, rollback bắt đầu có hiệu lực nhưng phần capacity mở rộng chưa sẵn sàng; giả định completion rate tạm cân bằng với arrival rate nên backlog đầu cửa sổ 09:23 vẫn khoảng 2.560. Sau khi giảm thiểu hoàn tất, throughput **355 job/phút** lớn hơn new jobs **242/phút**, nên backlog có cơ sở **giảm khoảng 113/phút**. Trong 10 phút có thể giảm xấp xỉ 1.130 jobs, từ 2.560 xuống **1.430 jobs** như bảng, nếu không có các luồng khác đáng kể. Các giả định được ghi rõ để kiểm tra tính nhất quán; đây **không phải** phép đối soát event-level.

**Quan trọng:** p95 end-to-end ở cửa sổ sau giảm thiểu có thể vẫn cao vì một phần job đã chờ từ trước. Ngay cả khi worker processing p95 đã trở bình thường, việc rút backlog cũng cần thời gian; không đóng incident chỉ vì CPU và service time xanh.

### 7.4. Từ dấu hiệu đến cơ chế

Đội đối chiếu một tập invoice jobs tương đương theo kích thước và loại template:

- New jobs/min chỉ đổi từ 240 lên 245; **H1 spike traffic** bị làm yếu.
- Renderer v4.2 cần xử lý ảnh độ phân giải cao hơn; trace cho thấy thời gian ở bước CPU render tăng. CPU throttling tăng cùng duration và HPA chạm trần.
- Object storage RTT và DB pool acquire gần baseline; **H3 I/O bottleneck** hiện không được ủng hộ, dù không loại trừ mọi lỗi I/O hiếm gặp.
- Processing time tăng, throughput duy nhất giảm từ 245 xuống 90; mức hoàn tất thấp hơn tốc độ tạo mới giải thích backlog.
- Sau rollback renderer, processing time và throttling giảm; tăng worker giới hạn sau khi kiểm tra storage/DB headroom giúp **rút backlog**.

Đội tách hai hành động: **rollback làm giảm chi phí xử lý mỗi job** và **mở rộng worker làm tăng capacity tổng**, nhưng vì thực hiện gần nhau nên chưa thể định lượng riêng phần đóng góp của từng biện pháp nếu thiếu kiểm tra bổ sung.

### 7.5. Những giả thuyết dễ làm đội đi sai hướng

**“CPU throttling 42% nghĩa là hệ thống mất 42% CPU.”** Không đúng. Đây là tỷ lệ chu kỳ bị throttle theo metric giả định, không bằng phần trăm thời gian CPU bị tước hay throughput mất. Hãy đối chiếu cấu hình quota và đo service time/throughput.

**“HPA 8/8 nghĩa là chỉ cần maxReplicas=16.”** Chưa đủ. Có thể không còn node capacity, broker chỉ có 8 partitions, hoặc downstream không chịu thêm request. Trong ví dụ, đội kiểm tra partition/concurrency, capacity DB và object storage trước khi nâng giới hạn có kiểm soát.

**“Queue depth giảm là đã phục hồi.”** Chưa đủ. Ready queue có thể giảm vì job chuyển sang in-flight hoặc DLQ; và những job đã quá hạn cần đối soát/truyền thông với người dùng.

### 7.6. Cập nhật truyền thông tình huống

**09:17 – Đang điều tra và giảm thiểu (minh họa):**

> Một phần hóa đơn được tiếp nhận nhưng chưa sẵn sàng đúng hạn từ khoảng 09:04. Tốc độ tạo job mới gần như không đổi, trong khi tốc độ xử lý thành công giảm và hàng đợi tích lũy. Nhóm đang kiểm tra CPU throttling cùng giới hạn mở rộng của worker sau bản renderer mới; chưa kết luận nguyên nhân gốc duy nhất. Incident Commander đang điều phối biện pháp giảm thiểu an toàn và cập nhật tiến độ xử lý tồn.

**09:35 – Đang xác nhận khôi phục (minh họa):**

> Sau khi rollback renderer và điều chỉnh năng lực xử lý có kiểm soát, tốc độ hoàn tất đã vượt tốc độ tạo job mới và backlog bắt đầu giảm. Tuy vậy, vẫn còn hóa đơn chờ quá hạn; đội tiếp tục đối soát job, theo dõi DLQ và kết quả tải xuống thực tế trước khi công bố phục hồi hoàn toàn.

Đây là cách truyền thông phân biệt **triệu chứng**, **phát hiện**, **hành động**, **mức chắc chắn** và **việc còn lại**. Không nói “hết lỗi” chỉ khi worker hết throttling.

## 8. Điều phối Incident Command trong chẩn đoán capacity

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Xác định tác động và severity, ưu tiên giảm thiểu, phân công điều tra, điều phối thay đổi không xung đột |
| **Investigator/SME** | Đặt giả thuyết tải vs capacity vs dependency, thu thập bằng chứng metrics/traces/logs, ghi hạn chế telemetry |
| **Operations/Remediation lead** | Kiểm tra worker/HPA/quota/downstream headroom, thực thi thay đổi có guardrails, theo dõi rollback |
| **Communications lead** | Truyền thông hành trình bị ảnh hưởng, backlog và mức độ phục hồi đã xác minh |
| **Scribe** | Ghi T0, nguồn dữ liệu, giới hạn đã chạm, phép kiểm tra bị hoãn, mốc can thiệp và hậu quả |

Các phép quan sát độc lập có thể tiến hành song song; những thao tác **nâng replica, đổi concurrency, đổi pool size, traffic shift hay rollback** nên do IC điều phối để không che tác dụng của nhau hoặc tạo tải cộng dồn.

### 8.1. Quy tắc tránh “sửa theo biểu đồ đỏ”

Nếu một biểu đồ đỏ nhưng không trả lời câu hỏi về sự cố, hãy hoãn nó. Các phép đo nên hỗ trợ quyết định cụ thể:

- “Nếu tăng consumer sẽ không được thêm partition, vậy cần kiểm tra partition assignment trước.”
- “Nếu DB pool wait thấp nhưng worker render CPU lâu, không tăng pool DB.”
- “Nếu new jobs ổn định nhưng retry attempts tăng, cần xem retry amplification thay vì cho rằng marketing tăng traffic.”
- “Nếu oldest age giảm nhưng business completion còn thấp, cần kiểm tra DLQ và trạng thái cuối.”

Một phép thử có thể mang tính đọc nhưng vẫn gây tải nếu full scan bảng hoặc log index rộng. Trước mỗi phép kiểm tra, xác định **câu hỏi, phạm vi, thời gian, rủi ro, người phụ trách và điểm dừng**.

## 9. Từ chẩn đoán đến postmortem không đổ lỗi

Postmortem nên mô tả **nhiều lớp nguyên nhân** thay vì chỉ “thiếu CPU” hay “quên tăng HPA”:

| Nhóm | Ví dụ câu hỏi hệ thống |
| --- | --- |
| **Trigger** | Phiên bản mới, kích thước job, lưu lượng hoặc phụ thuộc nào thay đổi trước T0? |
| **Bottleneck trực tiếp** | Tài nguyên/giới hạn nào làm successful throughput giảm? |
| **Yếu tố góp phần** | HPA max, quota, partition, retry, resource limit, pool sizing có phù hợp workload không? |
| **Lỗ hổng phát hiện** | Vì sao alert dựa vào HTTP 202 thay vì invoice completion/queue age? |
| **Giảm thiểu** | Vì sao rollback/scale thành công, có rủi ro phụ hay không? |
| **Khôi phục** | Backlog được xử lý ra sao, có job trùng hoặc bị bỏ sót không? |
| **Phòng ngừa** | Test capacity, guardrail rollout, autoscaler metric, runbook nào cần cải tiến? |

Mẫu ghi nhận:

```text
Incident / user journey / business SLI:
T0, T_detect, T_mitigate, T_recover (mốc và độ bất định):
Các giới hạn tài nguyên được quan sát (metric, đơn vị, thời điểm):
Logical arrivals / successful completions / backlog / queue age:
Co-hort theo region, version, job type; baseline đối chiếu:
Critical path từ queue wait tới service time và trạng thái cuối:
Trigger, bottleneck, yếu tố góp phần, phản chứng:
Các thay đổi production, người phụ trách, guardrails:
Dữ liệu về retry, in-flight, DLQ và đối soát:
Lỗ hổng phát hiện/truyền thông/khôi phục:
Action items với owner, tiêu chí xác nhận và phương án diễn tập:
```

Không dừng ở lời giải thích “kỹ sư triển khai bản render nặng” hoặc “người trực không tăng số worker”. Hỏi vì sao **capacity test, rollout canary, resource limits, telemetry và cảnh báo nghiệp vụ** không ngăn được hoặc phát hiện được sớm hơn.

### 9.1. Chuyển thành cải tiến có thể đo được

| Bằng chứng | Cải tiến | Cách xác minh |
| --- | --- | --- |
| Processing time tăng sau renderer mới | Benchmark theo loại và kích cỡ job, canary rollout với business SLI | Regression test cho p95 service time và completion |
| CPU throttling + HPA ceiling | Rà resource requests/limits, scaling policy và cluster capacity | Diễn tập job cost tăng, kiểm tra scale không vượt downstream |
| Queue age lớn nhưng alert muộn | Alert completion age, oldest job age, backlog growth, DLQ | Game day xác nhận phát hiện trước vi phạm đáng kể |
| Backlog drain chậm | Runbook điều tiết tải, kiểm soát concurrency, xử lý DLQ/idempotency | Diễn tập trên dữ liệu giả định, đo thời gian drain |
| Tăng pod làm DB connection quá tải | Pool budget tổng, giới hạn concurrency, bulkheads | Test scale có guardrail về DB connections và storage errors |
| Metric không phân biệt unique jobs/attempts | Bổ sung logical job ID và outcome instrumentation | Đối soát metrics với trạng thái DB theo mẫu an toàn |

## 10. Checklist trực on-call

- [ ] Đã xác định **business outcome** và thời gian hoàn thành người dùng đang bị ảnh hưởng.
- [ ] Đã tách **new logical jobs**, **attempts/deliveries** và **unique jobs completed**.
- [ ] Đã xem **arrival rate so với successful throughput** và kiểm tra xu hướng backlog.
- [ ] Đã đọc cả **queue depth, oldest age, in-flight, retry và DLQ**.
- [ ] Đã xác định queue/bước nào tích chờ, so thời gian **chờ** với **thực thi**.
- [ ] Đã kiểm tra CPU usage, CPU throttling, memory/OOM/GC, disk/network và nguồn metrics.
- [ ] Đã kiểm tra DB pool acquire, query/lock waits và downstream rate limits nếu có liên quan.
- [ ] Đã xác nhận autoscaler current/desired/max, pod readiness, partition/concurrency và cluster quota.
- [ ] Đã so một nhóm job lỗi với nhóm khỏe cùng version, cỡ job, region và thời gian.
- [ ] Đã viết giả thuyết có dự đoán và bằng chứng làm yếu; không coi utilization cao là root cause.
- [ ] Đã đánh giá rủi ro/idempotency/downstream capacity trước khi tăng worker, replay hoặc đổi traffic.
- [ ] Mọi thao tác production có owner, quyền hạn, guardrails, điểm dừng, rollback và IC phối hợp.
- [ ] Sau giảm thiểu đã xác nhận **business completion**, backlog drain, trạng thái cuối và các job còn tồn.
- [ ] Đã ghi timeline, bằng chứng, giới hạn quan sát và action items để cải tiến runbook/postmortem/game day.

## 11. Bài tập thực hành và gợi ý

**Bài 1 – CPU thấp nhưng queue tăng.** Worker có CPU 28%, queue depth tăng và pool acquire p95 từ 8 ms lên 2,5 giây. Điểm nghẽn ưu tiên kiểm tra là gì?

**Gợi ý:** Connection pool và downstream DB: xem active/idle/pending, transaction length, query/lock wait, DB max connections. CPU thấp không loại trừ I/O-bound. Không tăng pod/pool mù quáng vì có thể đẩy DB quá tải.

**Bài 2 – Tính tốc độ tích backlog.** Một queue nhận 400 job mới/phút, hoàn tất 250 job/phút trong 10 phút; backlog đầu là 300 và không có terminal path khác. Backlog cuối xấp xỉ bao nhiêu?

**Gợi ý:** Tăng (400 − 250) × 10 = 1.500; backlog cuối xấp xỉ **1.800 jobs**. Phải xác minh counter đo cùng logical jobs và không đếm requeue.

**Bài 3 – Queue nhỏ nhưng SLA vẫn lỗi.** Queue chỉ có 25 message, oldest ready age là 5 giây, nhưng người dùng chờ 15 phút. Bạn sẽ xem gì?

**Gợi ý:** In-flight jobs, job đang xử lý dài, delayed retry, DLQ, bước sau queue và end-to-end business completion. Ready age thấp không chứng minh toàn bộ hành trình nhanh.

**Bài 4 – HPA đã chạm max.** Autoscaler báo 8/8 replicas, worker throughput giảm. Có đủ cơ sở tăng max lên 16 chưa?

**Gợi ý:** Chưa. Kiểm tra worker service time, CPU limit/throttling, readiness, partition count, resource quota và downstream headroom. Mở rộng chỉ khi biết nó tăng throughput hữu ích và không gây lỗi dây chuyền.

**Bài 5 – CPU throttled ratio 35%.** Có thể nói throughput giảm chính xác 35% do CPU không?

**Gợi ý:** Không. Throttled-period ratio là tỷ lệ chu kỳ bị giới hạn theo metric, không phải tỷ lệ CPU time mất hoặc hệ số giảm throughput. So duration, completion, quota và baseline ở cùng workload.

**Bài 6 – Rút backlog.** Sau giảm thiểu, new jobs là 240/phút và completed 360/phút. Backlog có 1.200 jobs. Nếu điều kiện giữ nguyên và không có luồng khác, cần bao nhiêu phút để về 0?

**Gợi ý:** Tốc độ giảm khoảng 120 jobs/phút, nên khoảng **10 phút** theo mô hình đơn giản. Trong thực tế tốc độ và loại job thay đổi, cần theo dõi age, trạng thái cuối, requeue và DLQ trước khi công bố phục hồi.

**Bài 7 – Metric ready đột ngột giảm.** Queue ready về gần 0 nhưng DLQ tăng 900 và business completion vẫn thấp. Đây là khôi phục hay chuyển vị trí tồn đọng?

**Gợi ý:** Có khả năng chỉ chuyển công việc sang DLQ. Phải đối soát các job chưa có trạng thái cuối và phục hồi theo runbook an toàn, không replay hàng loạt chỉ để giảm DLQ.

**Bài 8 – Viết postmortem không đổ lỗi.** Trong sự cố có CPU throttling, bản render nặng CPU, HPA đạt max và alert chỉ theo HTTP 202. Hãy phân loại trigger, bottleneck, yếu tố góp phần và lỗ hổng phát hiện.

**Gợi ý:** Release tăng chi phí render là ứng viên trigger; CPU quota/throttling phù hợp với bottleneck; HPA ceiling hoặc partition/capacity hạn chế là yếu tố góp phần nếu đã xác minh; thiếu alert completion/queue age là lỗ hổng phát hiện. Đưa ra cải tiến với owner và phép kiểm tra hiệu quả, tránh quy trách nhiệm cá nhân.

---

**Ghi nhớ:** **Giới hạn tài nguyên** chỉ trở thành vấn đề khi cản trở công việc hữu ích; **hàng đợi** thể hiện sự chênh lệch giữa tải đến và khả năng hoàn tất; **điểm nghẽn** là khâu quyết định throughput/độ trễ của hành trình đang xét. Hãy đo từ kết quả người dùng qua queue wait, processing time và các giới hạn CPU/memory/I/O/DB/broker, kiểm tra giả thuyết bằng dữ liệu, giảm thiểu có guardrails trong Incident Command và xác nhận khôi phục đến trạng thái nghiệp vụ cuối. Bài học sau sự cố phải đi vào capacity planning, autoscaling, alert, runbook và postmortem không đổ lỗi.

