# Theo dõi tài nguyên theo mức sử dụng, bão hòa và lỗi

## 1. Mục tiêu bài học

Trong chương **Dashboard ứng dụng** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana giúp nhóm vận hành quan sát sức khỏe service và hạ tầng bằng metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Khi ứng dụng chậm, người trực cần biết vấn đề đến từ nhu cầu tăng, CPU hết năng lực, bộ nhớ chịu áp lực, thiết bị lưu trữ bị nghẽn, mạng phát sinh lỗi hay một dependency đang gặp sự cố.

Một dashboard tài nguyên tốt cần có phương pháp kiểm tra nhất quán. **USE method** đề xuất kiểm tra từng resource theo ba khía cạnh:

- **Utilization — Mức sử dụng:** resource đang bận hoặc được dùng ở mức nào.
- **Saturation — Mức bão hòa:** có bao nhiêu công việc phải chờ, xếp hàng hoặc không được phục vụ ngay.
- **Errors — Lỗi:** có lỗi phần cứng, lỗi I/O, packet drops, OOM hoặc sự kiện thất bại nào không.

USE thường áp dụng cho tài nguyên hạ tầng như CPU, memory, storage và network. **RED** (Rate, Errors, Duration) mô tả trải nghiệm request của service. Hai góc nhìn bổ sung cho nhau: RED cho biết người dùng đang chịu ảnh hưởng; USE giúp tìm tài nguyên có thể gây ra triệu chứng.

Sau bài học, người học có thể:

1. Phân biệt utilization, saturation và errors, không đánh đồng CPU busy với CPU saturation.
2. Lập danh sách tài nguyên trong data path của một ứng dụng.
3. Chọn metric phù hợp cho CPU, memory, disk, filesystem và network.
4. Viết PromQL sử dụng đúng counter, gauge, rate(), increase() và aggregation.
5. Dùng PSI, queue depth, load average, throttling và drops để nhận biết bão hòa.
6. Thiết kế dashboard Grafana có biến job/instance/device, overview và drilldown theo resource.
7. Đặt Unit, thresholds, legend và time range sao cho biểu đồ có ý nghĩa.
8. Kết hợp USE với RED, logs và traces để kiểm chứng ảnh hưởng tới ứng dụng.
9. Chẩn đoán No data, counter reset, thiếu collector, nhầm đơn vị và metric không đại diện cho resource.

> **Phạm vi:** ví dụ PromQL trong bài dùng Prometheus Node Exporter trên Linux. Tên metric, labels và collector khả dụng tùy phiên bản, kernel, hệ điều hành, container runtime và cấu hình scrape. Với Kubernetes/container, cần bổ sung cAdvisor, kubelet hoặc exporter tương ứng. Thay selector mẫu bằng labels thực tế trong hệ thống.

## 2. USE method và cách suy nghĩ theo resource

USE là phương pháp kiểm tra hiệu năng tài nguyên, không phải một dashboard template cố định. Với **mỗi resource trong data path**, hãy hỏi ba câu:

| Khía cạnh | Câu hỏi | Ví dụ |
|---|---|---|
| Utilization | Resource bận bao nhiêu thời gian hoặc đã dùng bao nhiêu capacity? | CPU busy %, memory available %, disk busy time |
| Saturation | Công việc phải chờ hoặc bị giới hạn ở đâu? | CPU run queue, memory PSI, disk queue depth, network drops |
| Errors | Resource có báo lỗi hoặc từ chối công việc không? | NIC errors/drops, OOM kills, disk/controller errors |

Một tài nguyên có thể có utilization thấp nhưng saturation cao nếu một phần công việc bị chặn ở queue, lock hoặc giới hạn quota. Ngược lại, utilization cao chưa chắc là sự cố nếu latency và queue vẫn trong mục tiêu vận hành.

### 2.1. Resource khác với service

- **Resource:** CPU core, RAM, disk device, filesystem, NIC, connection pool, thread pool hoặc queue.
- **Service:** ứng dụng hoặc thành phần cung cấp chức năng, ví dụ checkout, catalog, payment.
- **Request:** một lần gọi API hoặc một công việc nghiệp vụ.

Một service có thể chạy trên nhiều nodes; một node có thể chạy nhiều services. Dashboard cần cho phép chuyển từ service bị ảnh hưởng sang các resources mà service phụ thuộc.

### 2.2. USE và RED bổ sung cho nhau

| USE — tài nguyên | RED — request |
|---|---|
| CPU utilization/saturation | Request rate |
| Memory pressure/OOM | Request errors |
| Disk latency/queue | Request duration |
| Network errors/drops | Dependency failures |

Không dùng CPU utilization thay cho request latency. Một CPU node có thể bận nhưng service vẫn đáp ứng tốt nhờ scale-out; service có thể chậm dù CPU thấp do database, lock, network hoặc dependency.

### 2.3. Luồng điều tra

~~~mermaid
flowchart TD
    A[RED hoặc SLO cho thấy service bất thường] --> B[Xác định service, instance và time range]
    B --> C[USE: CPU]
    B --> D[USE: Memory]
    B --> E[USE: Disk / filesystem]
    B --> F[USE: Network]
    C --> G{Có saturation hoặc errors?}
    D --> G
    E --> G
    F --> G
    G -->|Có| H[Drilldown logs, kernel events và traces]
    G -->|Không| I[Kiểm tra dependency, locks, quotas và ứng dụng]
    H --> J[Xác nhận nguyên nhân và phạm vi ảnh hưởng]
    I --> J
~~~

## 3. Chuẩn bị dữ liệu và metric inventory

### 3.1. Node Exporter và Prometheus

Node Exporter thu thập các metrics hệ thống Linux và xuất theo định dạng Prometheus. Prometheus scrape metrics; Grafana dùng Prometheus data source để truy vấn.

| Resource | Metric family tiêu biểu | Dùng để xem |
|---|---|---|
| CPU | node_cpu_seconds_total, node_load1 | CPU time, load average |
| Memory | node_memory_MemTotal_bytes, node_memory_MemAvailable_bytes | Capacity và bộ nhớ có thể cấp phát |
| VM pressure | node_vmstat_pgmajfault, node_pressure_* | Major faults và PSI nếu collector hỗ trợ |
| Filesystem | node_filesystem_size_bytes, node_filesystem_avail_bytes | Dung lượng và inode |
| Disk I/O | node_disk_io_time_seconds_total, node_disk_io_time_weighted_seconds_total | Busy time và queue proxy |
| Network | node_network_receive_bytes_total, node_network_transmit_bytes_total | Throughput |
| Network errors | node_network_*_errs_total, node_network_*_drop_total | Errors và packet drops |

Node Exporter cung cấp nhiều metric hơn danh sách này. Chỉ đưa vào dashboard những metric có câu hỏi vận hành rõ ràng; số lượng time series lớn không đồng nghĩa dashboard hữu ích.

### 3.2. Xác minh metric trước khi viết panel

Trong Grafana Explore chọn Prometheus data source và thử:

~~~promql
up{job=~".*node.*"}
~~~

Kiểm tra tên job, instance và trạng thái scrape. Sau đó tìm metric cụ thể:

~~~promql
node_cpu_seconds_total
~~~

Mở một series và xem labels có mặt. Đừng mặc định mọi môi trường đều có job="node" hoặc labels instance, device, mountpoint giống ví dụ.

### 3.3. Đơn vị và loại metric

| Loại | Ý nghĩa | Cách truy vấn thường dùng |
|---|---|---|
| Counter | Chỉ tăng, có thể reset khi process/reboot | rate() hoặc increase() trước khi aggregate |
| Gauge | Có thể tăng/giảm theo trạng thái hiện tại | Vẽ trực tiếp, avg_over_time hoặc max_over_time khi phù hợp |
| Histogram | Phân bố observations theo buckets, sum và count | rate() trên buckets rồi histogram_quantile() |

node_cpu_seconds_total, disk I/O time, network bytes và error/drop counters là counters. node_memory_MemAvailable_bytes, node_load1, node_disk_io_now và filesystem capacity là gauges.

### 3.4. Dùng rate trước khi aggregate counter

Với counter, hãy tính rate trên từng series trước rồi mới cộng/gộp:

~~~promql
sum by (instance) (
  rate(node_network_receive_bytes_total[5m])
)
~~~

Không aggregate raw counters của nhiều targets trước rate(). Prometheus cần nhìn thấy reset của từng series để tính tốc độ chính xác. Trong Grafana, có thể dùng [$__rate_interval] để cửa sổ rate thích ứng với scrape interval và time range.

## 4. Thiết kế dashboard tổng thể

Một dashboard USE có thể tổ chức theo ba tầng:

1. **Overview:** node/service đang được chọn, CPU/memory/disk/network headline, trạng thái scrape và số lỗi.
2. **Resource rows:** từng hàng CPU, memory, disk/filesystem và network, mỗi hàng có utilization, saturation và errors.
3. **Drilldown:** per-core, per-device, per-mountpoint, per-interface và liên kết tới logs/traces.

### 4.1. Bố cục gợi ý

~~~text
Application / Infrastructure Resource Health

[Environment] [Job] [Instance] [Time range]

[Scrape up] [CPU busy] [Memory used] [Disk free] [Network errors]

CPU
  [Busy by host] [Load / CPU count] [CPU pressure / throttling]

Memory
  [Available %] [Memory pressure] [Major faults / OOM events]

Disk
  [Filesystem free %] [Device busy %] [Queue depth / latency]

Network
  [RX / TX throughput] [Drops / errors] [Queue / link capacity]

[RED request rate / errors / duration] [Logs] [Traces]
~~~

### 4.2. Chọn visualization

| Dạng dữ liệu | Visualization phù hợp | Lưu ý |
|---|---|---|
| Utilization theo thời gian | Time series | Percent, axes rõ ràng |
| Capacity hiện tại | Stat hoặc Gauge | Hiển thị giá trị và threshold |
| Queue depth, load, pressure | Time series | Chọn đơn vị và baseline |
| Errors/drops theo thời gian | Time series hoặc Stat | Dùng rate để thấy tốc độ phát sinh |
| Nhiều devices/interfaces | Table hoặc Time series theo dimension | Dùng legend và sort rõ |
| Trạng thái scrape | State timeline hoặc Stat | up là scrape health, không phải application health |

Không dùng Gauge cho mọi metric. Gauge phù hợp một giá trị capacity tại thời điểm hiện tại; Time series phù hợp xu hướng và tương quan với incident.

## 5. Variables để chuyển giữa hosts và devices

Variables giúp một dashboard phục vụ nhiều nodes mà không phải nhân bản panel.

### 5.1. Job variable

Tạo variable job kiểu Query trên Prometheus:

~~~promql
label_values(up, job)
~~~

### 5.2. Instance variable

~~~promql
label_values(up{job=~"$job"}, instance)
~~~

Bật Multi-value nếu cần so sánh nhiều hosts; bật Include All nếu muốn xem toàn bộ. Khi dùng Multi-value/All, selector PromQL nên dùng regex matcher:

~~~promql
instance=~"$instance"
~~~

### 5.3. Device variable

~~~promql
label_values(node_disk_io_time_seconds_total{instance=~"$instance"}, device)
~~~

### 5.4. Mountpoint variable

~~~promql
label_values(node_filesystem_size_bytes{instance=~"$instance"}, mountpoint)
~~~

Nếu All value được cấu hình thành .* , regex matcher có thể chọn tất cả. Tránh dùng instance="$instance" khi variable có nhiều giá trị hoặc All.

### 5.5. Dashboard links

Tạo link từ overview sang dashboard node detail, truyền các variables đã chuẩn hóa như environment, job và instance. Không đưa credentials, raw request values hoặc thông tin cá nhân vào URL.

## 6. CPU — utilization, saturation và errors

CPU có nhiều core; vì vậy nên chuẩn hóa utilization theo tổng số CPU hoặc hiển thị theo core để so sánh hosts có cấu hình khác nhau.

### 6.1. Utilization — CPU busy %

node_cpu_seconds_total là counter tích lũy CPU time theo mode. Có thể tính CPU compute busy bằng cách lấy phần bù của nhóm idle-like states (idle, iowait và steal):

~~~promql
100 * (
  1 - avg by (instance) (
    sum by (instance, cpu) (
      rate(node_cpu_seconds_total{
        job=~"$job",
        instance=~"$instance",
        mode=~"idle|iowait|steal"
      }[$__rate_interval])
    )
  )
)
~~~

Kết quả là phần trăm CPU time dành cho thực thi, trung bình qua các logical CPUs trên mỗi instance; công thức loại idle, iowait và steal khỏi phần busy. Tùy mục tiêu, có thể vẽ riêng user, system, iowait, steal và idle:

~~~promql
sum by (instance, mode) (
  rate(node_cpu_seconds_total{
    job=~"$job",
    instance=~"$instance"
  }[$__rate_interval])
)
~~~

iowait là CPU idle trong lúc chờ I/O theo cách Linux accounting ghi nhận; không nên cộng nó vào CPU busy như thể CPU đang thực thi công việc. steal có thể quan trọng trên virtual machines vì hypervisor đang cấp CPU cho workload khác.

### 6.2. Saturation — load average so với số CPU

~~~promql
node_load1{job=~"$job", instance=~"$instance"}
/
count by (instance) (
  node_cpu_seconds_total{
    job=~"$job",
    instance=~"$instance",
    mode="idle"
  }
)
~~~

Tỷ lệ load average 1 phút trên số logical CPUs là một heuristic để so sánh giữa hosts. Load average trên Linux bao gồm runnable tasks và tasks ở trạng thái uninterruptible sleep; nó không phải CPU utilization và không phải lúc nào cũng chỉ phản ánh CPU queue.

Nếu kernel và Node Exporter có Pressure Stall Information (PSI) collector, có thể xem thời gian CPU tasks phải chờ:

~~~promql
100 * rate(node_pressure_cpu_waiting_seconds_total{
  job=~"$job",
  instance=~"$instance"
}[$__rate_interval])
~~~

PSI CPU waiting cho biết tỷ lệ thời gian có task bị trì hoãn vì CPU contention theo định nghĩa kernel. Chỉ dùng query khi metric tồn tại và collector đã bật.

### 6.3. Container CPU throttling

Với cAdvisor/container metrics, tỷ lệ periods bị throttled có thể là dấu hiệu container bị giới hạn CPU quota:

~~~promql
100 *
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace=~"$namespace",
    pod=~"$pod"
  }[$__rate_interval])
)
/
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{
    namespace=~"$namespace",
    pod=~"$pod"
  }[$__rate_interval])
)
~~~

Metric names và labels phụ thuộc cAdvisor/kubelet version và cgroup mode. Throttling là dấu hiệu quota đang giới hạn container; cần đối chiếu CPU usage, limits, request latency và scheduling trước khi tăng quota.

### 6.4. Errors — CPU

CPU không có một counter lỗi phổ quát tương tự network drops. Trong USE, CPU throttling/quota là tín hiệu **saturation** vì công việc bị giới hạn; không xếp nó thành hardware error. Với khía cạnh errors, kiểm tra:

- CPU hardware/MCE errors qua exporter hoặc hệ thống quản lý phần cứng.
- Kernel/host errors liên quan CPU nếu hệ thống xuất metric hoặc logs tương ứng.
- Node scrape failure chỉ là telemetry health, không phải lỗi CPU.

Không gắn nhãn CPU errors cho CPU utilization cao hoặc throttling. Nếu không có error metric, ghi rõ panel chưa có telemetry thay vì hiển thị 0 lỗi giả định.

## 7. Memory — utilization, pressure và OOM

### 7.1. Utilization — dùng MemAvailable

Trên Linux, MemAvailable ước lượng lượng bộ nhớ có thể cấp phát cho workload mà không cần swap. Không nên tính used memory đơn giản bằng MemTotal - MemFree, vì page cache/buffers có thể được reclaim.

~~~promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{
    job=~"$job",
    instance=~"$instance"
  }
  /
  node_memory_MemTotal_bytes{
    job=~"$job",
    instance=~"$instance"
  }
)
~~~

Có thể hiển thị cả available GiB:

~~~promql
node_memory_MemAvailable_bytes{
  job=~"$job",
  instance=~"$instance"
} / 1024^3
~~~

### 7.2. Saturation — memory PSI và major page faults

Nếu PSI memory metrics tồn tại:

~~~promql
100 * rate(node_pressure_memory_waiting_seconds_total{
  job=~"$job",
  instance=~"$instance"
}[$__rate_interval])
~~~

Metric cho biết thời gian tasks bị trì hoãn vì memory pressure. Có thể xem major page faults:

~~~promql
rate(node_vmstat_pgmajfault{
  job=~"$job",
  instance=~"$instance"
}[$__rate_interval])
~~~

Major faults có thể cần đọc dữ liệu từ storage; chúng là tín hiệu bổ sung, không phải mọi major fault đều chứng minh memory đang bão hòa.

### 7.3. Errors — OOM và allocation failures

Memory errors thường được phát hiện qua sự kiện OOM kill, container OOM, kernel logs hoặc metrics của runtime. Nếu exporter cung cấp counter OOM, có thể tính:

~~~promql
increase(node_vmstat_oom_kill{
  job=~"$job",
  instance=~"$instance"
}[15m])
~~~

Chỉ dùng metric khi nó tồn tại trên kernel/exporter thực tế. Trong Kubernetes, có thể bổ sung container OOM events và pod termination reason từ nguồn phù hợp. Không suy ra OOM chỉ từ memory utilization cao.

### 7.4. Swap và cgroup limits

Theo dõi swap-in/swap-out khi host sử dụng swap; theo dõi memory working set và limit ở cấp container. Host còn nhiều RAM nhưng một container vẫn có thể chạm cgroup memory limit và bị OOM kill.

Vì vậy dashboard ứng dụng chạy trên Kubernetes cần hiển thị host memory và container memory cùng lúc, với labels namespace/pod/container được kiểm soát cardinality.

## 8. Disk và filesystem — capacity khác I/O saturation

Disk có ít nhất hai câu hỏi riêng:

1. **Filesystem capacity:** còn bao nhiêu dung lượng/inode để ghi dữ liệu?
2. **Block device performance:** thiết bị bận bao lâu, có queue và latency bao nhiêu?

Một filesystem đầy không đồng nghĩa device bận 100%; một disk bận không đồng nghĩa filesystem sắp hết chỗ.

### 8.1. Filesystem utilization — dung lượng đã dùng

~~~promql
100 * (
  1 -
  node_filesystem_avail_bytes{
    job=~"$job",
    instance=~"$instance",
    fstype!~"tmpfs|overlay|squashfs"
  }
  /
  node_filesystem_size_bytes{
    job=~"$job",
    instance=~"$instance",
    fstype!~"tmpfs|overlay|squashfs"
  }
)
~~~

Loại trừ filesystem ảo hoặc không cần theo dõi theo môi trường thực tế. Dùng avail_bytes cho không gian còn khả dụng với user không đặc quyền; free_bytes có semantics khác.

### 8.2. Inode utilization

~~~promql
100 * (
  1 -
  node_filesystem_files_free{
    job=~"$job",
    instance=~"$instance",
    fstype!~"tmpfs|overlay|squashfs"
  }
  /
  node_filesystem_files{
    job=~"$job",
    instance=~"$instance",
    fstype!~"tmpfs|overlay|squashfs"
  }
)
~~~

Filesystem có thể hết inode trước khi hết byte. Hãy theo dõi cả dung lượng và inode nếu workload tạo nhiều file nhỏ.

### 8.3. Disk utilization — busy time

~~~promql
100 * rate(node_disk_io_time_seconds_total{
  job=~"$job",
  instance=~"$instance",
  device=~"$device"
}[$__rate_interval])
~~~

Đây là tỷ lệ thời gian thiết bị có I/O đang diễn ra theo thống kê diskstats. Trên thiết bị multi-queue hoặc storage ảo, busy percentage không phản ánh đầy đủ throughput/capacity; cần đọc cùng queue depth và latency.

### 8.4. Saturation — queue depth

~~~promql
rate(node_disk_io_time_weighted_seconds_total{
  job=~"$job",
  instance=~"$instance",
  device=~"$device"
}[$__rate_interval])
~~~

Rate của weighted I/O time thường được dùng như ước lượng số I/O trung bình đang outstanding. Đây là queue-depth proxy dựa trên Linux diskstats; diễn giải cẩn thận với device mapper, RAID, NVMe và thiết bị ảo.

PSI I/O bổ sung góc nhìn về thời gian tasks bị trì hoãn do I/O congestion ở cấp host:

~~~promql
100 * rate(node_pressure_io_waiting_seconds_total{
  job=~"$job",
  instance=~"$instance"
}[$__rate_interval])
~~~

PSI I/O là tín hiệu tổng hợp theo host, không chỉ ra riêng device nào gây chờ; đối chiếu nó với queue depth và latency theo device.

### 8.5. Disk latency trung bình

~~~promql
(
  rate(node_disk_read_time_seconds_total{
    job=~"$job", instance=~"$instance", device=~"$device"
  }[$__rate_interval])
  +
  rate(node_disk_write_time_seconds_total{
    job=~"$job", instance=~"$instance", device=~"$device"
  }[$__rate_interval])
)
/
clamp_min(
  rate(node_disk_reads_completed_total{
    job=~"$job", instance=~"$instance", device=~"$device"
  }[$__rate_interval])
  +
  rate(node_disk_writes_completed_total{
    job=~"$job", instance=~"$instance", device=~"$device"
  }[$__rate_interval]),
  1e-9
)
~~~

Kết quả là thời gian I/O trung bình mỗi operation theo đơn vị seconds/operation. Đây là trung bình đọc/ghi gộp, có thể che latency tail; nếu cần, vẽ read và write riêng.

### 8.6. Errors — lỗi thiết bị và filesystem

Node Exporter không cung cấp một bộ disk hardware error metrics thống nhất cho mọi thiết bị. Bổ sung:

- Kernel logs cho I/O errors, filesystem errors và controller resets.
- SMART/NVMe exporter cho health/error counters nếu phần cứng hỗ trợ.
- Cloud provider metrics cho volume status, burst balance và throttling.
- Logs từ storage controller, RAID hoặc hypervisor.

Không dùng filesystem free space làm đại diện cho disk errors. Hai tín hiệu trả lời hai câu hỏi khác nhau.

## 9. Network — throughput, saturation và errors

### 9.1. Utilization — receive/transmit throughput

~~~promql
8 * sum by (instance, device) (
  rate(node_network_receive_bytes_total{
    job=~"$job",
    instance=~"$instance",
    device=~"$device"
  }[$__rate_interval])
)
~~~

Đây là receive throughput theo bits/second. Transmit:

~~~promql
8 * sum by (instance, device) (
  rate(node_network_transmit_bytes_total{
    job=~"$job",
    instance=~"$instance",
    device=~"$device"
  }[$__rate_interval])
)
~~~

Để tính utilization phần trăm của link, cần biết tốc độ link thực tế và tính cả hướng RX/TX theo cách phù hợp. Không giả định một NIC luôn có tốc độ cố định; virtual NIC, bonding và cloud interfaces có thể có giới hạn khác nhau.

### 9.2. Saturation — queue và drops

Network saturation có thể biểu hiện qua transmit queue, drops, retransmissions hoặc latency tăng. Ví dụ packet drops:

~~~promql
sum by (instance, device) (
  rate(node_network_receive_drop_total{
    job=~"$job",
    instance=~"$instance",
    device=~"$device"
  }[$__rate_interval])
  +
  rate(node_network_transmit_drop_total{
    job=~"$job",
    instance=~"$instance",
    device=~"$device"
  }[$__rate_interval])
)
~~~

Drops là tín hiệu có thể do queue overflow, driver, congestion hoặc chính sách thiết bị. Không phải mọi drop đều đồng nghĩa link đã bão hòa; cần đối chiếu throughput, queue, retransmissions và switch/cloud network metrics.

### 9.3. Errors — receive/transmit errors

~~~promql
sum by (instance, device) (
  rate(node_network_receive_errs_total{
    job=~"$job",
    instance=~"$instance",
    device=~"$device"
  }[$__rate_interval])
  +
  rate(node_network_transmit_errs_total{
    job=~"$job",
    instance=~"$instance",
    device=~"$device"
  }[$__rate_interval])
)
~~~

Errors có thể đến từ NIC, driver, cable, transceiver, MTU mismatch hoặc thiết bị upstream. Nếu interface ảo không xuất metric hoặc counter không tăng, kiểm tra nguồn metric và switch/provider telemetry.

## 10. Tổng hợp USE theo resource

Bảng sau giúp rà soát dashboard trước khi publish:

| Resource | Utilization | Saturation | Errors |
|---|---|---|---|
| CPU | Busy %, user/system/idle | Load per CPU, CPU PSI, throttling | Hardware/scheduling events; throttling cần phân loại riêng |
| Memory | MemAvailable/total, container working set/limit | Memory PSI, major faults, reclaim/swap pressure | OOM kills, allocation failures |
| Disk/filesystem | Device busy %, filesystem/inode used | Queue depth, I/O latency, I/O pressure | I/O errors, filesystem/controller/SMART events |
| Network | RX/TX rate và link capacity | Queue length, drops, retransmissions | RX/TX errors, carrier/driver errors |
| Thread/connection pool | Active/used slots trên capacity | Waiting threads, pending connections | Rejections, timeouts, failed acquisition |

USE không chỉ dành cho hardware. Có thể áp dụng cùng cách suy nghĩ cho connection pools, thread pools, worker queues và rate limits của ứng dụng. Hãy dùng metrics của runtime/application cho những resource phần mềm này.

## 11. Xây dashboard Grafana theo từng tầng

### 11.1. Row 1 — Overview

Tạo Stat panels cho node scrape up, CPU busy %, memory used %, filesystem free % nhỏ nhất và network errors/drop rate.

up == 1 chỉ cho biết Prometheus scrape target thành công. Nó không chứng minh ứng dụng phục vụ request tốt hoặc toàn bộ collector metrics có đầy đủ.

### 11.2. Row 2 — CPU

Đề xuất Time series CPU busy % theo instance, CPU modes, load per CPU và CPU PSI hoặc container throttling nếu có. Giữ trục percent trong khoảng hợp lý; không trộn CPU percent và load average trên cùng một trục.

### 11.3. Row 3 — Memory

Đề xuất memory used % và available GiB, memory PSI, major page faults per second và OOM events trong 15 phút/1 giờ.

Đặt chú thích rằng cache/buffers có thể reclaim; dùng MemAvailable để đánh giá khả năng cấp phát trên Linux.

### 11.4. Row 4 — Disk

Đề xuất filesystem used % theo mountpoint, inode used %, device busy %, queue depth và average I/O latency, I/O errors từ exporter/logs khi có.

Tách filesystem capacity và block-device performance thành các panel riêng.

### 11.5. Row 5 — Network

Đề xuất RX/TX bits per second, RX/TX errors per second, RX/TX drops per second, queue length hoặc retransmissions từ exporter phù hợp.

Legend nên gồm instance/device. Nếu có nhiều interfaces, dùng Table để sort theo drop/error rate.

### 11.6. Row 6 — Application symptoms

Đưa RED panels vào cùng dashboard hoặc link tới service dashboard: request rate, request error ratio và p95/p99 request duration.

Khi resource saturation tăng nhưng RED bình thường, theo dõi xu hướng và capacity. Khi cả USE và RED cùng bất thường, ưu tiên drilldown vào resource và trace liên quan.

## 12. Thresholds và alerting

Không có một ngưỡng USE đúng cho mọi workload. Threshold phụ thuộc capacity, latency SLO, baseline, workload pattern, autoscaling và mức độ dự phòng.

### 12.1. Đặt threshold theo ý nghĩa

| Metric | Cách đặt threshold |
|---|---|
| CPU busy | Dựa vào baseline, thời gian duy trì và tác động tới latency/queue |
| Load per CPU | Dựa vào loại workload và CPU PSI/run queue |
| Memory available | Dựa vào headroom, memory PSI, swap và OOM risk |
| Filesystem free | Dựa vào tốc độ tăng dữ liệu và thời gian cần để mở rộng |
| Disk latency/queue | Dựa vào thiết bị, workload I/O và latency SLO |
| Network drops/errors | Bắt đầu điều tra khi counter rate tăng bất thường so với baseline |

Không cảnh báo chỉ vì CPU vượt 80% trong một phút nếu workload được thiết kế chạy CPU-bound và latency vẫn tốt. Ngược lại, CPU 40% nhưng throttling/PSI cao ở container có thể cần điều tra.

### 12.2. Alert trên triệu chứng và nguyên nhân

Grafana khuyến nghị alert cho user-facing services dựa trên triệu chứng như RED/SLO; USE panels giúp tìm nguyên nhân. Có thể tạo cảnh báo resource saturation để chủ động capacity, nhưng nên phân biệt:

- **User impact alert:** error ratio hoặc latency vượt SLO.
- **Resource risk alert:** memory pressure, disk headroom thấp, drops hoặc queue tăng.
- **Telemetry health alert:** target down, scrape failures hoặc missing metrics.

Không gộp cả ba thành một trạng thái service down. Cần mô tả rõ người nhận phải làm gì khi alert firing.

### 12.3. No data không phải zero

Nếu metric không có series, Grafana có thể trả No data. Đừng đổi No data thành 0 cho mọi panel; điều đó có thể che exporter chết hoặc collector chưa bật. Dùng alert riêng cho scrape health/metric absence.

## 13. Correlate resource metrics với logs và traces

Khi một resource có tín hiệu bất thường:

1. Xác định instance/device và time range.
2. Kiểm tra service nào đang chạy trên resource đó.
3. Mở Loki Explore theo service/instance/time để tìm kernel/application errors.
4. Mở Tempo trace đại diện từ exemplars hoặc tìm traces theo service và time.
5. Đối chiếu RED metrics để xác nhận người dùng có bị ảnh hưởng.

~~~mermaid
flowchart LR
    A[USE dashboard: CPU / memory / disk / network] --> B[Chọn instance và thời gian]
    B --> C[Loki: kernel và application logs]
    B --> D[Tempo: trace của request chậm/lỗi]
    B --> E[Prometheus: RED metrics]
    C --> F[Đối chiếu timeline]
    D --> F
    E --> F
    F --> G[Xác định resource và service bị ảnh hưởng]
~~~

Ví dụ: disk queue và I/O latency tăng, sau đó p95 API tăng. Logs cho thấy database slow query; trace cho thấy database span chiếm phần lớn thời gian. Ba tín hiệu cùng hỗ trợ giả thuyết storage bottleneck, nhưng cần xác minh trên nhiều traces và thiết bị liên quan.

## 14. Lab: xây dashboard USE cho một Linux node

### 14.1. Điều kiện lab

Cần Linux node có Node Exporter, Prometheus scrape Node Exporter thành công, Grafana có Prometheus data source, quyền tạo dashboard và Explore. PSI, cAdvisor hoặc disk/network exporters bổ sung nếu muốn làm các bước mở rộng.

Nếu không có Linux node thật, dùng môi trường demo có metrics tương ứng. Không giả định tất cả metric families đều có mặt.

### 14.2. Bước 1 — Xác minh scrape

Trong Explore chạy:

~~~promql
up{job=~".*node.*"}
~~~

Chọn một instance, xác nhận up=1, rồi kiểm tra các metric families:

~~~promql
node_cpu_seconds_total
node_memory_MemAvailable_bytes
node_filesystem_avail_bytes
node_disk_io_time_seconds_total
node_network_receive_bytes_total
~~~

Nếu một metric không tồn tại, kiểm tra Node Exporter version, collector, operating system và labels.

### 14.3. Bước 2 — Tạo variables

Tạo job, instance, device và mountpoint variables theo mục 5. Bật Multi-value/All nếu cần. Dùng regex matcher cho các biến có thể chứa nhiều giá trị.

### 14.4. Bước 3 — Tạo CPU panels

Tạo Time series cho CPU busy %:

~~~promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{
      job=~"$job",
      instance=~"$instance",
      mode="idle"
    }[$__rate_interval])
  )
)
~~~

Tạo panel load per CPU:

~~~promql
node_load1{job=~"$job", instance=~"$instance"}
/
count by (instance) (
  node_cpu_seconds_total{job=~"$job", instance=~"$instance", mode="idle"}
)
~~~

Đặt unit Percent cho CPU busy và không đặt Percent cho load per CPU.

### 14.5. Bước 4 — Tạo memory panels

~~~promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{job=~"$job", instance=~"$instance"}
  /
  node_memory_MemTotal_bytes{job=~"$job", instance=~"$instance"}
)
~~~

Đặt unit Percent. Thêm available GiB và major page faults/s để có ngữ cảnh pressure.

### 14.6. Bước 5 — Tạo disk panels

Tạo filesystem used % theo mountpoint, device busy % và queue-depth proxy theo mục 8. Đặt unit Percent cho capacity/busy, operations queue cho queue depth và seconds/op cho latency.

### 14.7. Bước 6 — Tạo network panels

Tạo RX/TX bits/s, drops/s và errors/s theo interface. Đặt unit bits/sec cho throughput; packets/sec hoặc errors/sec cho counters đã lấy rate.

### 14.8. Bước 7 — Thêm RED và liên kết điều tra

Thêm hoặc liên kết tới dashboard service có request rate, error ratio và p95/p99. Tạo data links tới Loki/Tempo với service, instance và time range đã được chuẩn hóa.

### 14.9. Bước 8 — Kiểm chứng

Thay instance, device, mountpoint và time range. So sánh hai hosts có số CPU khác nhau; xác nhận CPU busy đã được chuẩn hóa. Kiểm tra No data, scrape health và legend.

**Kết quả mong đợi:** dashboard có overview và bốn resource rows; mỗi resource được xem qua utilization, saturation và errors, hoặc ghi rõ loại telemetry còn thiếu.

## 15. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| CPU busy luôn 0 hoặc 100 | Counter selector sai, rate window quá ngắn hoặc labels không khớp | Kiểm tra raw series và scrape interval |
| CPU busy vượt 100% | Aggregate sai theo core/instance hoặc query cộng nhiều hosts | Aggregate đúng labels và chuẩn hóa theo logical CPUs |
| Load cao nhưng CPU busy thấp | Tasks chờ I/O, uninterruptible sleep hoặc workload khác | Kiểm tra iowait, disk queue, PSI |
| Memory used luôn gần 100% | Dùng MemFree thay MemAvailable hoặc tính cache là used | Dùng MemAvailable và xem reclaimable cache |
| Host memory ổn nhưng pod OOM | Container chạm cgroup limit | Xem container working set, limit và OOM events |
| Disk busy thấp nhưng latency cao | Device ảo/multi-queue hoặc backend storage nghẽn | Xem queue, I/O latency, provider metrics và trace |
| Filesystem còn bytes nhưng ghi file thất bại | Hết inode, quota hoặc permission | Xem inode usage, quota và filesystem logs |
| Network throughput thấp nhưng drops tăng | Queue/driver/upstream issue hoặc metric scope sai | Kiểm tra interface counters, queue và switch/provider |
| Error panel luôn bằng 0 | Metric family không được export hoặc No data bị đổi thành 0 | Kiểm tra series tồn tại và scrape health |
| Nhiều series trùng lặp | Aggregate thiếu label hoặc exporter scrape trùng targets | Xem label sets và Prometheus targets |
| Panel chậm khi chọn All | Query quét quá nhiều instances/devices | Thu hẹp variables, dùng recording rules và time range |
| rate() trả No data | Range window có quá ít samples | Dùng $__rate_interval và kiểm tra scrape interval |
| Counter giảm sau restart | Counter reset bình thường | Dùng rate()/increase() trước aggregation |
| PSI metric không tồn tại | Kernel/exporter/collector không hỗ trợ hoặc chưa bật | Kiểm tra kernel PSI và Node Exporter collectors |
| Disk error metrics thiếu | Node Exporter không cung cấp hardware errors chung | Bổ sung SMART, kernel logs hoặc cloud storage exporter |

## 16. Bài tập tự kiểm tra

### Bài tập A — Utilization hay saturation?

CPU busy là 95%, load per CPU là 0,7 và CPU PSI gần 0. Có thể kết luận CPU đã bão hòa không?

**Đáp án:** chưa. CPU đang được sử dụng nhiều nhưng ít thời gian chờ theo PSI; cần xem latency, throughput và workload baseline trước khi kết luận saturation.

### Bài tập B — Load average

Một host có 8 logical CPUs và load1 là 16. Giá trị load/CPU là bao nhiêu? Có thể gọi là CPU utilization 200% không?

**Đáp án:** 2.0, nhưng đó là load average trên mỗi logical CPU, không phải CPU utilization 200%. Load bao gồm runnable và uninterruptible tasks.

### Bài tập C — Memory

Vì sao dùng MemAvailable tốt hơn MemFree để tính memory headroom trên Linux?

**Đáp án:** MemAvailable ước lượng lượng RAM có thể cấp phát sau khi tính đến cache/buffers có thể reclaim; MemFree chỉ là bộ nhớ hoàn toàn chưa dùng.

### Bài tập D — Disk

Filesystem còn 40% dung lượng nhưng API latency tăng và disk queue depth tăng. Có mâu thuẫn không?

**Đáp án:** không. Capacity và I/O performance là hai khía cạnh khác nhau; filesystem còn chỗ nhưng device có thể đang bão hòa.

### Bài tập E — Counter reset

Tại sao nên dùng rate trước sum cho network byte counters?

**Đáp án:** rate xử lý counter resets trên từng series. Nếu cộng counters trước, reset của một instance có thể làm sai phép tính.

### Bài tập F — Network drops

Packet drops tăng nhưng throughput không gần link capacity. Có thể kết luận network không bão hòa không?

**Đáp án:** chưa. Queue nhỏ, driver, shaping, upstream congestion hoặc interface ảo có thể gây drops trước khi throughput quan sát được đạt link capacity.

### Bài tập G — USE và RED

CPU saturation tăng nhưng request latency vẫn ổn. Nên làm gì?

**Đáp án định hướng:** theo dõi headroom và xu hướng, kiểm tra autoscaling/capacity; không nhất thiết phát incident user-impact nếu SLO vẫn tốt. Giữ alert resource risk riêng.

### Bài tập H — No data

Panel network errors hiện No data. Có thể đổi No data thành 0 để dashboard sạch hơn không?

**Đáp án:** không nếu chưa xác minh metric có tồn tại. No data có thể là collector thiếu, scrape lỗi hoặc interface không export metric; cần hiển thị telemetry health riêng.

### Checklist hoàn thành

- [ ] Giải thích utilization, saturation và errors theo USE.
- [ ] Phân biệt USE resource health với RED user experience.
- [ ] Xác minh Node Exporter và labels trước khi viết query.
- [ ] Tính CPU busy và load per CPU đúng đơn vị.
- [ ] Dùng MemAvailable, memory PSI và OOM signals khi có.
- [ ] Phân biệt filesystem capacity với disk I/O utilization/queue.
- [ ] Theo dõi network throughput, drops và errors.
- [ ] Dùng rate trước aggregation cho counters.
- [ ] Tạo variables và panels theo host/device/mountpoint.
- [ ] Đặt thresholds theo baseline và tác động tới SLO.
- [ ] Correlate USE với RED, logs và traces.
- [ ] Phân biệt No data với zero.

## 17. Tài liệu tham khảo chính thức

- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/).
- [Grafana — Node Exporter quickstart and dashboard](https://grafana.com/grafana/dashboards/13978-node-exporter-quickstart-and-dashboard/).
- [Grafana — Prometheus Node Exporter](https://grafana.com/oss/prometheus/exporters/node-exporter/).
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
- [Prometheus — Node Exporter](https://github.com/prometheus/node_exporter).
- [Prometheus — Node Exporter USE mixin](https://github.com/prometheus/node_exporter/tree/master/docs/node-mixin).
- [Brendan Gregg — The USE Method](https://www.brendangregg.com/Articles/USEmethod.html).
- [Brendan Gregg — USE Method slides](https://www.brendangregg.com/Slides/LISA2012_methodologies.pdf).

**Ghi nhớ:** USE yêu cầu kiểm tra **Utilization, Saturation và Errors cho từng resource**. Utilization cho biết mức dùng; saturation cho biết công việc phải chờ hoặc bị giới hạn; errors cho biết resource đang thất bại. Hãy chọn metric đúng đơn vị, dùng rate() trước aggregation cho counters, phân biệt filesystem capacity với disk I/O, và không coi No data là zero. Đặt USE cạnh RED để biết tài nguyên nào có thể giải thích tác động tới người dùng; dùng logs và traces để kiểm chứng trước khi kết luận nguyên nhân.
