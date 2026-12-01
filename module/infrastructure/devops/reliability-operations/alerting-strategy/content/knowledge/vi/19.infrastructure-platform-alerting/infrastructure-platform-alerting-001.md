# Cảnh báo mức bão hòa CPU, bộ nhớ và tài nguyên theo tác động

Một máy chủ dùng CPU 90% chưa chắc đang gặp sự cố; một container chỉ dùng 60% CPU cũng có thể làm request chậm nếu bị throttling hoặc phải chờ CPU. Bộ nhớ còn ít chưa chắc người dùng đã bị ảnh hưởng, nhưng memory pressure tăng cùng OOM kill và restart có thể làm dịch vụ gián đoạn. Vì vậy, cảnh báo hạ tầng cần đánh giá mức sử dụng tài nguyên cùng dấu hiệu bão hòa, headroom và tác động lên dịch vụ.

Mục tiêu của cảnh báo tài nguyên không phải báo mọi lần CPU, memory hay disk vượt một con số cố định. Mục tiêu là phát hiện khi năng lực còn lại không đủ đáp ứng tải hiện tại hoặc tải dự kiến, rồi liên hệ tín hiệu đó với latency, error rate, throughput, queue age và SLO. Một cảnh báo tốt giúp đội trực biết tài nguyên nào đang cạn, workload nào bị ảnh hưởng, còn bao lâu trước khi giới hạn trở thành sự cố và cần kiểm tra điều gì trước.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt utilization, saturation, pressure và exhaustion.
- Thiết kế cảnh báo CPU dựa trên mức sử dụng, run queue, throttling và tác động dịch vụ.
- Đánh giá bộ nhớ qua MemAvailable, container limit, memory pressure và OOM events.
- Nhận biết rủi ro từ disk space, inode, I/O latency, file descriptors và connection pools.
- Chọn cách tổng hợp theo node, container và service mà không che khuất instance nóng.
- Kết hợp tín hiệu hạ tầng với SLI/SLO, đặt ngưỡng, thời gian duy trì và điều kiện nâng cấp.
- Viết các bước triage và tiêu chí phục hồi an toàn cho cảnh báo bão hòa tài nguyên.

## 1. Utilization không đồng nghĩa với saturation

Trước khi đặt ngưỡng, cần phân biệt bốn khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Utilization (mức sử dụng) | Tỷ lệ năng lực đang được dùng trong một khoảng thời gian | CPU busy 85%; memory working set dùng 70% limit |
| Saturation (bão hòa) | Công việc phải chờ vì tài nguyên không còn đáp ứng ngay | Run queue dài, CPU throttling, connection waiters, I/O queue tăng |
| Pressure (áp lực) | Hệ điều hành hoặc runtime phải trì hoãn, thu hồi hoặc tái sử dụng tài nguyên để tiếp tục | Memory PSI tăng, reclaim/major page faults, I/O pressure |
| Exhaustion (cạn kiệt) | Một giới hạn đã bị chạm hoặc không còn tài nguyên cần thiết | OOM kill, hết inode, hết file descriptor, connection pool không còn slot |

Utilization là tín hiệu hữu ích nhưng chưa đủ để quyết định paging. Một workload xử lý batch có thể chạy CPU cao trong thời gian dài mà latency của API vẫn ổn. Ngược lại, CPU utilization trung bình toàn node có thể thấp trong khi một core hoặc một pod nóng làm một endpoint chậm. Hãy tìm bằng chứng chờ đợi, pressure hoặc lỗi tài nguyên và liên hệ với trải nghiệm người dùng.

## 2. Xây chuỗi bằng chứng từ tài nguyên tới tác động

Một cảnh báo có thể hành động nên kết nối được ba lớp:

1. **Tài nguyên:** CPU, memory, disk, I/O, network, file descriptors hoặc connection pool đang thay đổi thế nào?
2. **Workload:** request/worker nào bị chờ, throttled, restart, retry hoặc giảm throughput?
3. **Tác động dịch vụ:** latency, error ratio, request success, queue age hoặc SLO có xấu đi không?

Ví dụ chuỗi bằng chứng CPU:

```text
CPU limit gần đạt
      |
      v
Container bị throttling / run queue tăng
      |
      v
Request phải chờ CPU, worker xử lý chậm
      |
      v
p95 latency hoặc queue age tăng
      |
      v
SLO có nguy cơ vi phạm
```

Ví dụ chuỗi bằng chứng memory:

```text
Memory headroom giảm
      |
      v
Memory pressure / reclaim tăng
      |
      v
GC pause, page fault hoặc allocation failure
      |
      v
OOM kill / restart / request lỗi
      |
      v
Availability và latency suy giảm
```

Các chuỗi trên là giả thuyết thường gặp, không phải quan hệ nhân quả mặc định. Cần xác nhận bằng metric của đúng workload và cùng khoảng thời gian.

## 3. Cảnh báo CPU: xem cả mức sử dụng và thời gian chờ

CPU là tài nguyên lập lịch. Một hệ thống có thể dùng nhiều CPU mà vẫn hoạt động tốt nếu còn headroom và request được xử lý kịp. Dấu hiệu đáng quan tâm hơn là workload phải chờ CPU, bị giới hạn bởi quota hoặc làm SLI xấu đi.

### 3.1. Đo CPU utilization trên node

Với node_exporter, `node_cpu_seconds_total` là counter tích lũy thời gian CPU theo mode. Có thể ước lượng tỷ lệ CPU không idle:

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
```

Kết quả là phần trăm thời gian CPU không ở mode idle, tính trung bình trên các CPU của từng instance. Đây là utilization tổng quát; nó không cho biết trực tiếp request có đang chờ hay bị throttling. Cần chú ý cách exporter báo các mode và cách tính iowait theo mục tiêu dashboard của tổ chức.

Để phát hiện node có CPU utilization cao kéo dài, có thể dùng ngưỡng kết hợp `for`:

```yaml
- alert: NodeCpuUtilizationHigh
  expr: |
    100 * (
      1 - avg by (instance) (
        rate(node_cpu_seconds_total{mode="idle"}[5m])
      )
    ) > 90
  for: 15m
  labels:
    severity: warning
    team: platform
  annotations:
    summary: "Node CPU utilization remains high"
    description: "CPU non-idle time on {{ $labels.instance }} is above 90% for 15 minutes. Check run queue and workload impact."
```

Ngưỡng 90% và thời gian 15 phút chỉ là ví dụ. Hãy hiệu chỉnh theo loại node, workload, lịch batch và headroom cần giữ.

### 3.2. Kiểm tra run queue và load

CPU utilization cao cùng run queue tăng thường cho thấy công việc phải chờ CPU. Trên Linux, node_exporter có thể cung cấp `node_load1`, `node_load5` và `node_load15`. Load average không phải phần trăm CPU; nó phản ánh số tiến trình runnable và ở trạng thái uninterruptible theo cách Linux tính load.

Có thể so sánh load với số CPU logic:

```promql
node_load1
/
count by (instance) (node_cpu_seconds_total{mode="idle"})
```

Tỷ lệ load trên số CPU lớn hơn 1 có thể gợi ý mức tranh chấp CPU, nhưng cần đọc cùng workload và loại tiến trình. I/O wait cũng có thể làm load tăng dù CPU chưa bận tính toán. Không dùng load average đơn lẻ làm bằng chứng rằng ứng dụng đã hết CPU.

### 3.3. Container CPU throttling

Trong môi trường container, CPU limit có thể khiến workload bị throttling dù node vẫn còn CPU tổng thể. Với cAdvisor, hai metric thường gặp là `container_cpu_cfs_periods_total` và `container_cpu_cfs_throttled_periods_total`.

Tỷ lệ chu kỳ bị throttling có thể ước lượng bằng:

```promql
100 *
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{container!=""}[5m])
)
/
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{container!=""}[5m])
)
```

Đây là tỷ lệ chu kỳ CFS có throttling trên tổng chu kỳ được ghi nhận, không phải tỷ lệ CPU bị mất hoặc phần trăm request bị chậm. Tên metric và nhãn có thể khác theo phiên bản cAdvisor/kubelet và cấu hình scrape; hãy xác minh trước khi sử dụng.

Để đánh giá impact, đối chiếu throttling với CPU usage so với limit, request latency, throughput và queue. Throttling cao nhưng không có tác động SLI có thể là cảnh báo capacity cho đội sở hữu workload; throttling cùng latency hoặc queue age tăng có thể cần nâng severity.

### 3.4. CPU pressure và các giới hạn khác

Linux Pressure Stall Information (PSI) có thể cung cấp thời gian workload bị stall do thiếu CPU. Nếu hệ thống xuất metric PSI, theo dõi `some` và `full` theo loại tài nguyên; tên metric phụ thuộc exporter và cách expose. PSI giúp nhận biết áp lực mà utilization không thể hiện đầy đủ.

Với Kubernetes, kiểm tra CPU requests/limits, số replica, node allocatable, pod scheduling và throttling. Pod Pending do thiếu CPU capacity là một dạng tác động hạ tầng ngay cả khi các pod đang chạy vẫn khỏe.

## 4. Cảnh báo bộ nhớ: headroom, pressure và OOM

Bộ nhớ có nhiều lớp: RAM node, working set của container, heap của runtime và giới hạn cgroup. Một con số memory usage duy nhất có thể không phản ánh chính xác nguy cơ.

### 4.1. Memory available trên node

Với node_exporter, `node_memory_MemAvailable_bytes` ước lượng lượng bộ nhớ có thể cấp phát cho ứng dụng mà không cần swap quá mức. Có thể tính tỷ lệ available:

```promql
100 *
node_memory_MemAvailable_bytes
/
node_memory_MemTotal_bytes
```

Nếu tỷ lệ available thấp kéo dài, kiểm tra reclaim, swap, major page faults, memory PSI và OOM events. Đừng chỉ dùng `MemFree`: Linux sử dụng RAM trống làm page cache và cache có thể thu hồi được, nên `MemFree` thấp không tự động có nghĩa hệ thống thiếu bộ nhớ.

### 4.2. Container memory so với limit

Với cAdvisor, có thể theo dõi working set so với giới hạn container:

```promql
100 *
container_memory_working_set_bytes{container!=""}
/
container_spec_memory_limit_bytes{container!=""}
```

Trong triển khai thực tế cần loại bỏ container không có limit hợp lệ, metric limit bằng 0 hoặc nhãn hệ thống không đại diện workload. Nếu limit không được đặt hoặc metric không có, tỷ lệ có thể không có ý nghĩa. Xem thêm `container_memory_usage_bytes`, working set, cache và cgroup memory events để hiểu cách runtime đo.

Một cảnh báo warning có thể bắt đầu khi working set vượt 85% limit trong 10 phút; cảnh báo page nên dựa trên OOM/restart, memory pressure hoặc tác động dịch vụ, không chỉ một lần vượt phần trăm.

### 4.3. OOM kill và restart

OOM kill là bằng chứng mạnh rằng một tiến trình đã bị hệ thống chấm dứt do áp lực bộ nhớ. Trong Kubernetes, kiểm tra container restart count, termination reason `OOMKilled`, pod events và log trước khi process dừng.

Nếu có metric `kube_pod_container_status_restarts_total`, có thể theo dõi số lần restart tăng:

```promql
increase(kube_pod_container_status_restarts_total[10m]) > 0
```

Metric này chỉ cho biết restart count tăng; nó không chứng minh mọi lần restart đều do OOM. Đối chiếu `last_terminated_reason`, pod events hoặc metric OOM riêng nếu được expose. Cảnh báo OOM của workload trọng yếu có thể cần page ngay cả khi request success chưa giảm rõ, vì restart lặp có thể làm mất headroom và gây gián đoạn tiếp theo.

### 4.4. Memory pressure và garbage collection

Ứng dụng managed runtime có thể chịu GC pause dài, allocation failure hoặc heap gần giới hạn trước khi có OOM. Đối chiếu:

- Heap used và heap limit/max heap.
- GC pause duration và tần suất GC.
- Allocation rate và promotion rate.
- RSS/working set của container so với cgroup limit.
- Memory PSI, reclaim và major page faults trên node.
- Latency, error rate, restart và throughput của workload.

Heap còn 70% nhưng container working set gần limit vẫn có thể gặp OOM do native memory, thread stack, direct buffer hoặc sidecar. Ngược lại, heap usage cao trong thời gian ngắn có thể bình thường nếu GC thu hồi được và SLI ổn định.

## 5. Các tài nguyên khác cần theo dõi theo tác động

CPU và memory không phải nguồn bão hòa duy nhất. Một dịch vụ vẫn có thể suy giảm khi disk, I/O, network, file descriptor hoặc connection pool chạm giới hạn.

| Tài nguyên | Tín hiệu cần theo dõi | Dấu hiệu tác động |
|---|---|---|
| Disk capacity | Available bytes, phần trăm dung lượng và tốc độ tăng | Ghi log/database thất bại, pod eviction hoặc ứng dụng read-only |
| Inode | Inode available và tốc độ tiêu thụ | Không tạo được file dù còn dung lượng byte |
| Disk I/O | I/O latency, queue depth, utilization và await | Request chờ đọc/ghi, database latency tăng |
| Network | Throughput, drops, errors, retransmits và saturation | Timeout, retry, packet loss hoặc latency theo vùng |
| File descriptors | Open FD so với limit, FD exhaustion errors | Không mở được socket/file mới |
| Connection pool | Active, idle, pending waiters, wait time và timeout | Request chờ connection, DB/provider bị quá tải |
| Ephemeral storage | Container writable layer và node ephemeral storage | Pod eviction, log/cache ghi thất bại |
| Thread/worker pool | Active threads, queue wait, rejected tasks | Request bị từ chối hoặc queue age tăng |

Ví dụ, filesystem còn 30% dung lượng nhưng inode chỉ còn 1%. Một cảnh báo chỉ theo bytes sẽ bỏ lỡ nguy cơ không tạo được file. Tương tự, disk utilization cao không tự chứng minh I/O đang gây chậm; cần xem latency và queue cùng ứng dụng bị ảnh hưởng.

## 6. Chọn phạm vi cảnh báo: node, container hay service

Một alert ở cấp node giúp đội platform phát hiện vấn đề hạ tầng; một alert ở cấp container giúp đội workload xác định pod bị giới hạn; một alert ở cấp service cho biết tác động tổng thể. Các cấp này bổ sung nhau.

| Phạm vi | Câu hỏi | Cách dùng |
|---|---|---|
| Node | Máy hoặc VM nào thiếu tài nguyên? | Phát hiện host nóng, capacity pool thiếu headroom |
| Container/pod | Workload nào chạm limit hoặc bị throttling/OOM? | Xác định deployment, pod hoặc container cần điều tra |
| Service | Người dùng có đang bị ảnh hưởng? | Kết nối resource pressure với latency, errors, throughput và SLO |
| Cluster/platform | Năng lực tổng thể có đủ cho tải và scheduling? | Phát hiện nhiều pod Pending, allocatable thấp hoặc nhiều node cùng pressure |

Không tổng hợp tất cả pod bằng trung bình rồi kết luận khỏe. Một pod duy nhất có thể phục vụ traffic quan trọng và bị throttling nặng trong khi các pod khác rảnh. Dùng `max`, phân vị hoặc nhóm theo service/region tùy câu hỏi; giữ nhãn đủ để điều tra nhưng tránh cardinality không cần thiết.

## 7. Kết hợp resource pressure với SLI/SLO

Để quyết định severity, hãy kết hợp tín hiệu tài nguyên với tín hiệu dịch vụ:

- CPU cao + run queue/throttling tăng + p95 latency tăng: bằng chứng mạnh về CPU đang ảnh hưởng request.
- Memory available thấp + memory PSI/OOM tăng + restart/error rate tăng: rủi ro hoặc tác động memory rõ ràng.
- Disk I/O latency tăng + database query latency tăng: có thể là nghẽn I/O cần điều tra.
- Connection pool wait tăng + upstream latency và timeout tăng: request đang bị chặn bởi pool hoặc dependency.
- CPU cao nhưng throughput ổn định, queue không tăng và SLI đạt: có thể là capacity warning thay vì page.

Một số hướng thiết kế:

1. **Warning dự phòng:** resource headroom giảm kéo dài nhưng SLI còn đạt; tạo ticket hoặc thông báo owner để xử lý capacity.
2. **Page theo tác động:** resource pressure cùng latency/error/queue vượt ngưỡng hoặc có OOM/restart lặp trên workload trọng yếu.
3. **Page theo nguy cơ gần:** time-to-exhaustion nhỏ hơn thời gian phản ứng/khắc phục, dù SLI hiện vẫn đạt.
4. **Incident:** người dùng đã gặp lỗi diện rộng hoặc SLO burn vượt chính sách; điều phối theo quy trình incident.

Không đợi tất cả SLI xấu đi mới page. OOM lặp trên một service quan trọng hoặc volume sắp đầy trước khi có thể khắc phục có thể cần phản ứng khẩn cấp. Ngược lại, utilization cao đơn lẻ không nhất thiết cần đánh thức đội trực.

## 8. Ví dụ PromQL cho các tín hiệu tài nguyên

Các metric và nhãn trong ví dụ cần được xác minh với phiên bản exporter, kube-state-metrics, cAdvisor và hệ thống scrape đang dùng. Tên metric có thể khác giữa các môi trường.

### 8.1. CPU non-idle trên node

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
) > 90
```

Đây là điều kiện utilization; thêm `for` và đối chiếu load/PSI/SLI trước khi quyết định paging.

### 8.2. Container CPU throttling

```promql
100 *
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{container!=""}[5m])
)
/
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{container!=""}[5m])
)
> 25
```

Ngưỡng 25% chỉ minh họa tỷ lệ chu kỳ bị throttling. Đối chiếu CPU limit, request latency và throughput của cùng workload.

### 8.3. Memory available thấp trên node

```promql
100 *
node_memory_MemAvailable_bytes
/
node_memory_MemTotal_bytes
< 10
```

Điều kiện này cảnh báo available memory dưới 10%. Cần xem pressure, swap, OOM và loại node; không dùng `MemFree` thay thế một cách máy móc.

### 8.4. Container working set gần memory limit

```promql
100 *
container_memory_working_set_bytes{container!=""}
/
container_spec_memory_limit_bytes{container!=""}
> 85
```

Ví dụ này giả định limit metric hợp lệ và khác 0. Trong rule production, lọc container hệ thống/không có limit và tổng hợp theo namespace, workload hoặc pod theo nhu cầu.

### 8.5. Disk available thấp

```promql
100 *
node_filesystem_avail_bytes{fstype!="tmpfs", mountpoint!="/run"}
/
node_filesystem_size_bytes{fstype!="tmpfs", mountpoint!="/run"}
< 10
```

Kết hợp dung lượng tuyệt đối còn lại, inode và tốc độ tăng. Loại trừ filesystem ảo hoặc mount không liên quan theo cấu hình thực tế.

### 8.6. File descriptor gần giới hạn

```promql
100 *
process_open_fds
/
process_max_fds
> 85
```

Đây là tỷ lệ file descriptor của process. Cần xác nhận metric được expose và có cùng nhãn/đơn vị; đối chiếu lỗi `too many open files`, socket count và xu hướng tăng.

## 9. Đặt ngưỡng theo headroom và thời gian phản ứng

Ngưỡng nên phản ánh thời gian đội vận hành cần để xử lý trước khi giới hạn gây tác động. Với một tài nguyên có headroom `H` và tốc độ tiêu thụ `r`, ước lượng đơn giản:

\[
\text{Time-to-exhaustion} \approx \frac{H}{r}
\]

Ví dụ, volume còn 12 GB và tăng 2 GB mỗi giờ thì time-to-full ước tính khoảng 6 giờ nếu tốc độ không đổi. Nếu cần 4 giờ để phê duyệt và mở rộng volume, safety margin chỉ còn 2 giờ. Cảnh báo cần được xử lý trong ca hiện tại dù ứng dụng chưa báo lỗi ghi dữ liệu.

Khi chọn ngưỡng, xem xét:

- Headroom tối thiểu cần giữ để hấp thụ burst hoặc failover.
- Tốc độ tăng/giảm trong cửa sổ đại diện, tránh dự báo từ một spike ngắn.
- Thời gian nhận cảnh báo, xác minh, phê duyệt và thực hiện khắc phục.
- SLO và thời gian chịu đựng của workload.
- Khả năng scale, quota, capacity của dependency và giới hạn vật lý.
- Lịch batch, deploy, backup và hoạt động theo giờ.

Không dùng một ngưỡng 90% cho CPU, memory và disk như thể chúng có cùng ý nghĩa. CPU có thể chạy cao ổn định; memory có thể cần headroom cho burst và cache; disk có thể cạn theo tốc độ tăng và yêu cầu thời gian mở rộng.

## 10. Ví dụ rule kết hợp tài nguyên và tác động

Một rule cảnh báo CPU saturation có thể yêu cầu cả throttling và latency tăng:

```yaml
groups:
  - name: workload-resource-alerts
    rules:
      - alert: CheckoutCpuPressureAffectingLatency
        expr: |
          (
            100 *
            sum by (namespace, pod) (
              rate(container_cpu_cfs_throttled_periods_total{namespace="production", pod=~"checkout-.*", container!=""}[5m])
            )
            /
            sum by (namespace, pod) (
              rate(container_cpu_cfs_periods_total{namespace="production", pod=~"checkout-.*", container!=""}[5m])
            )
          ) > 25
          and on (namespace, pod)
          checkout_request_latency_p95_seconds > 0.8
        for: 10m
        labels:
          service: checkout
          team: payments
          severity: page
        annotations:
          summary: "CPU throttling is affecting checkout latency"
          description: "Checkout pods show sustained CPU throttling while p95 latency exceeds 800 ms. Check CPU limits, run queue and recent workload changes."
```

Đây là ví dụ minh họa, không phải rule dùng trực tiếp. Cần xác minh metric latency có cùng nhãn namespace/pod, giá trị là giây, pod regex đúng deployment và metric CFS tồn tại. Nếu latency metric chỉ có nhãn service/region, cần thiết kế phép join hoặc rule recording phù hợp thay vì dùng `and on` với labels không tương thích.

Một cảnh báo dự phòng riêng có thể theo dõi throttling cao kéo dài nhưng chưa có latency impact và định tuyến warning tới owner để review CPU requests/limits. Khi latency hoặc error rate tăng, rule impact có thể page.

## 11. Triage khi CPU hoặc memory saturation xảy ra

### CPU

1. Xác nhận node/pod/service và thời điểm bắt đầu.
2. Xem CPU utilization theo core và theo container; tránh chỉ xem trung bình toàn cluster.
3. Kiểm tra run queue/load, throttling, PSI và pod Pending.
4. Đối chiếu request rate, p95/p99 latency, queue age, error rate và throughput.
5. Chia theo release, replica, node và workload; xác định một pod nóng hay toàn service.
6. Kiểm tra CPU requests/limits, concurrency, batch job và thay đổi gần đây.
7. Chỉ thay đổi limit/replica hoặc di chuyển workload theo quy trình đã được phê duyệt; đánh giá tác động tới node và dependency.

### Memory

1. Xác nhận memory available của node và working set so với limit của container.
2. Kiểm tra memory PSI, reclaim, swap, major faults, GC pause và OOM events.
3. Xem pod restart, `OOMKilled`, heap/native memory và xu hướng tăng theo thời gian.
4. Đối chiếu latency, error rate, throughput và request bị ảnh hưởng.
5. Khoanh vùng container, release hoặc workload; xác định tăng trưởng có phải cache hợp lệ hay leak.
6. Không tăng limit nếu node không có headroom; không restart diện rộng khi chưa hiểu tác động.
7. Xác nhận pressure giảm, không còn OOM/restart mới và SLI ổn định sau thay đổi.

Nếu một node có pressure ảnh hưởng nhiều service, phối hợp đội platform và owner workload. Nếu chỉ một container bị giới hạn trong khi node còn capacity, tập trung vào resource request/limit và hành vi ứng dụng.

## 12. Triage các tài nguyên khác

- **Disk/inode:** xác định mount, dung lượng byte và inode còn lại; tìm growth source theo directory hoặc workload; kiểm tra retention trước khi dọn.
- **I/O:** đối chiếu read/write latency, queue depth, IOPS/throughput và database latency; xác định volume hoặc node chia sẻ.
- **Network:** xem drops, errors, retransmits, throughput và latency theo vùng; so sánh hai đầu kết nối trước khi kết luận network là nguyên nhân.
- **File descriptors:** xem open FD, process limit, socket state và lỗi mở file/socket; tìm leak theo process.
- **Connection pool:** xem active/idle, pending waiters, wait duration, timeout và downstream capacity; không tăng pool limit nếu database/provider không đáp ứng.
- **Ephemeral storage:** kiểm tra container writable layer, logs, image cache và node eviction; tránh xóa dữ liệu chưa xác định retention.

Với mọi loại tài nguyên, hãy ghi lại phạm vi, headroom, tốc độ thay đổi, workload bị ảnh hưởng và bằng chứng SLI. Hướng dẫn cần tách rõ thao tác chỉ đọc với hành động thay đổi hệ thống.

## 13. Thiết kế severity và định tuyến theo tác động

| Điều kiện | Severity gợi ý | Hành động |
|---|---|---|
| Utilization cao ngắn hạn, SLI ổn định, còn headroom | Không page hoặc dashboard | Theo dõi xu hướng |
| Headroom giảm kéo dài, time-to-exhaustion còn nhiều giờ/ngày | Warning/ticket | Giao owner và hạn xử lý |
| Throttling/pressure kéo dài, SLI bắt đầu xấu hoặc time-to-impact ngắn | Page theo chính sách | Đội trực xác minh và giảm thiểu |
| OOM lặp, pod crash, filesystem sắp đầy trước thời gian khắc phục | Page | Xử lý khẩn cấp và phối hợp owner |
| Nhiều service bị ảnh hưởng hoặc SLO burn vượt ngưỡng | Incident | Điều phối incident theo severity |

Severity cụ thể phải theo ma trận của tổ chức. Đừng để một cảnh báo warning không có owner; cũng đừng page chỉ vì một metric utilization chạm ngưỡng khi chưa đánh giá mức rủi ro.

## 14. Tiêu chí phục hồi

Một cảnh báo tài nguyên chỉ nên resolve khi điều kiện đo đã trở lại vùng bình thường theo thời gian xác nhận. Incident chỉ nên đóng sau khi các tín hiệu dịch vụ và công việc tồn đọng đã được kiểm tra.

| Loại tài nguyên | Bằng chứng phục hồi |
|---|---|
| CPU | Throttling/run queue/PSI giảm; latency và throughput ổn định; không còn pod Pending do CPU |
| Memory | Available/working set có headroom; pressure và OOM events dừng; restart không tiếp tục tăng |
| Disk/inode | Dung lượng và inode đủ; tốc độ tăng có kiểm soát; ứng dụng ghi dữ liệu thành công |
| I/O | Queue và latency trở lại vùng nền; database hoặc workload xử lý bình thường |
| Network | Drops/retransmits giảm; kết nối và request latency ổn định |
| File descriptors | Open FD có headroom; không còn lỗi exhaustion và xu hướng tăng bất thường |
| Connection pool | Waiters và wait time giảm; timeout trở lại bình thường; downstream không bị quá tải |

Nếu tài nguyên đã phục hồi nhưng SLI vẫn xấu, tiếp tục điều tra service. Nếu SLI đã ổn nhưng resource headroom vẫn quá thấp, giữ ticket capacity với owner và thời hạn thay vì đóng mọi công việc.

## 15. Những lỗi thường gặp

- **Page chỉ dựa trên CPU utilization:** workload có thể chạy CPU cao mà không bị ảnh hưởng. Đối chiếu run queue, throttling, PSI và SLI.
- **Dùng CPU trung bình toàn cluster:** một pod hoặc core nóng bị che khuất. Xem theo instance/workload và dùng max hoặc phân vị phù hợp.
- **Nhầm load average với CPU percentage:** load còn phản ánh tiến trình chờ I/O. Đọc cùng CPU count và I/O metrics.
- **Bỏ qua throttling:** node còn CPU nhưng container vẫn bị quota giới hạn. Theo dõi CFS throttled periods và latency.
- **Dùng MemFree để báo thiếu RAM:** page cache có thể thu hồi được. Ưu tiên MemAvailable và pressure.
- **Chỉ xem heap:** native memory, sidecar hoặc page cache có thể làm cgroup chạm limit. Đối chiếu working set và cgroup.
- **Coi mọi restart là OOM:** restart có nhiều nguyên nhân. Kiểm tra termination reason và pod events.
- **Coi disk bytes là toàn bộ dung lượng:** inode có thể cạn trước. Theo dõi cả inode.
- **Tăng resource limit mà không kiểm tra capacity node/dependency:** có thể chuyển bão hòa sang tầng khác. Xem headroom toàn hệ thống.
- **Đóng alert khi utilization giảm:** SLI, queue hoặc tác vụ tồn đọng có thể chưa phục hồi. Dùng tiêu chí phục hồi theo tác động.

## 16. Checklist trước khi bật cảnh báo tài nguyên

- [ ] Đã phân biệt utilization, saturation, pressure và exhaustion.
- [ ] Metric, đơn vị, nhãn và nguồn exporter đã được xác minh.
- [ ] CPU alert xem cả utilization và run queue/throttling/PSI khi phù hợp.
- [ ] Memory alert xem MemAvailable, cgroup limit, pressure và OOM events.
- [ ] Tài nguyên liên quan như disk, inode, I/O, network, FD và pool được cân nhắc.
- [ ] Phạm vi node/container/service/cluster phù hợp với hành động.
- [ ] Không dùng trung bình tổng thể để che instance nóng.
- [ ] Có đối chiếu latency, error rate, throughput, queue age hoặc SLO.
- [ ] Ngưỡng và `for` dựa trên baseline, headroom và thời gian phản ứng.
- [ ] Warning có owner và hạn xử lý; page có tác động hoặc nguy cơ gần rõ ràng.
- [ ] Runbook phân biệt bước đọc dữ liệu và thao tác thay đổi.
- [ ] Tiêu chí resolve và đóng incident kiểm tra cả tài nguyên lẫn dịch vụ.
- [ ] Đã thử spike ngắn, saturation kéo dài, OOM, dữ liệu thiếu và phục hồi.

### Bài tập vận dụng

Một service checkout chạy trên Kubernetes có các dấu hiệu:

- CPU utilization trung bình node là 62%.
- Một số pod checkout bị CPU throttling 35% số chu kỳ trong 10 phút.
- p95 latency của checkout tăng từ 350 ms lên 1,1 giây.
- Error ratio vẫn dưới ngưỡng cảnh báo.
- Memory working set của các pod ở mức 70% limit, không có OOM restart.

Hãy trả lời:

1. Vì sao CPU trung bình node 62% không loại trừ CPU saturation ở workload?
2. Những metric nào cần kiểm tra tiếp để xác nhận mối liên hệ với latency?
3. Nên định tuyến cảnh báo ở mức nào và tới đội nào?
4. Vì sao không nên tăng CPU limit ngay mà chưa xem capacity node và scheduling?
5. Tiêu chí nào xác nhận dịch vụ đã phục hồi?

**Gợi ý đáp án:** CPU trung bình node có thể che một số pod bị giới hạn bởi cgroup quota. Cần xem throttled periods, CPU usage so với limit/request, run queue/PSI, pod placement, request rate, latency theo pod/endpoint và thay đổi gần đây. Vì p95 đã tăng rõ cùng throttling kéo dài, đây có thể là page hoặc mức phản ứng theo ma trận tổ chức tới đội Payments và Platform. Trước khi tăng limit, kiểm tra allocatable, requests/limits, số pod, node pressure và khả năng scheduling để tránh làm node quá tải. Phục hồi cần throttling và latency trở lại vùng mục tiêu, throughput ổn định, không phát sinh lỗi hoặc queue backlog, đồng thời có headroom đủ cho tải bình thường.

## Kết luận

Cảnh báo CPU, memory và tài nguyên cần phản ánh mức bão hòa và tác động, không chỉ một tỷ lệ utilization. Hãy kết hợp headroom, thời gian chờ, pressure, throttling, OOM và giới hạn tài nguyên với latency, error rate, throughput, queue age và SLO. Chọn phạm vi node, container hoặc service theo hành động; giữ instance nóng hiển thị; đặt ngưỡng theo thời gian phản ứng; và xác nhận phục hồi ở cả tầng hạ tầng lẫn dịch vụ. Khi đó, cảnh báo giúp đội trực xử lý đúng workload trước khi thiếu tài nguyên biến thành sự cố người dùng.
