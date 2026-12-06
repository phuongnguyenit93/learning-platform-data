# Phân tích mức sử dụng, bão hòa và lỗi của tài nguyên bằng PromQL

## 1. Bài toán vận hành: CPU chưa đầy nhưng ứng dụng vẫn chậm?

Một dịch vụ `checkout` chạy trên Kubernetes có p95 HTTP latency tăng từ 120 ms lên 900 ms. Dashboard tổng quan cho biết mức sử dụng CPU của node chỉ khoảng 60%, bộ nhớ còn 30% và lưu lượng mạng chưa chạm giới hạn. Tuy vậy, người dùng vẫn thấy request chậm và một số yêu cầu trả HTTP 503.

Có ít nhất bốn giả thuyết khác nhau:

- Container bị giới hạn CPU nên **throttling** dù node còn năng lực xử lý.
- Một thiết bị lưu trữ có hàng đợi I/O dài và thời gian đọc cao, làm các request đợi database.
- Thread pool hoặc connection pool của ứng dụng đã đầy, khiến request xếp hàng dù CPU thấp.
- Lỗi mạng hoặc dependency gây retry, kéo dài thời gian xử lý và tăng tỷ lệ HTTP 5xx.

Nếu chỉ nhìn một ô “CPU %” rồi kết luận hệ thống khỏe, người vận hành rất dễ bỏ qua nút thắt thực sự. Cần đánh giá tài nguyên theo ba góc nhìn **mức sử dụng, bão hòa và lỗi**, đồng thời đối chiếu với triệu chứng ở tầng ứng dụng.

Đó là trọng tâm của bài học **“Phân tích mức sử dụng, bão hòa và lỗi của tài nguyên”**, thuộc chương **Truy vấn vận hành** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Bài kết nối việc thu thập metrics chuỗi thời gian, scrape, nhãn và PromQL với các quyết định vận hành: tìm bottleneck, đọc tín hiệu quá tải, xây dashboard và alert, kiểm soát cardinality và xác minh nguyên nhân sự cố.

### Sau bài học, bạn có thể

1. Dùng mô hình **USE (Utilization, Saturation, Errors)** để xây danh mục kiểm tra cho CPU, RAM, storage, network và tài nguyên ứng dụng.
2. Phân biệt **tài nguyên đang bận** với **yêu cầu đang phải đợi**, và phân biệt cả hai với **lỗi đã xảy ra**.
3. Dùng `rate()`, `sum by()`, `avg by()`, `increase()`, `predict_linear()`, vector matching và histogram trong những tình huống phù hợp.
4. Đọc metrics của **Node Exporter**, container/cAdvisor, kube-state-metrics và exporter ứng dụng mà không nhầm phạm vi đo.
5. Tính CPU busy %, memory available %, filesystem usage, disk IOPS/latency, network drops/errors và CPU throttling.
6. Phân tích vì sao CPU 60% không loại trừ saturation và vì sao RAM “dùng 90%” không tự đồng nghĩa thiếu bộ nhớ.
7. Kết hợp USE với **RED (Rate, Errors, Duration)** để điều tra triệu chứng phía người dùng.
8. Xây quy trình chẩn đoán với bằng chứng và cảnh báo tránh false positive/no-data.
9. Thực hành với node_exporter tại lab hoặc bộ số liệu giả lập mà không gây tải nguy hiểm cho hệ thống.

## 2. Phương pháp USE: ba câu hỏi cho mỗi tài nguyên

USE là phương pháp phân tích hiệu năng do Brendan Gregg phổ biến: đối với **mỗi tài nguyên**, hãy hỏi về **Utilization**, **Saturation** và **Errors**. Đây là một checklist để nhận diện bottleneck hệ thống, không phải một metric hay tính năng riêng của Prometheus.

| Góc nhìn | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Utilization — mức sử dụng** | Tài nguyên đang bận hoặc đang được dùng bao nhiêu so với năng lực? | CPU busy %, RAM còn khả dụng, disk busy time, NIC throughput |
| **Saturation — bão hòa** | Có công việc chờ được phục vụ, bị trì hoãn hoặc bị từ chối do hết năng lực không? | CPU run queue, CPU PSI, disk I/O queue, cgroup CPU throttling, connection pool pending |
| **Errors — lỗi** | Có bao nhiêu hoạt động lỗi hoặc bị mất? | Network RX/TX errors, packet drops, OOM kills, disk I/O errors, allocation failures |

```mermaid
flowchart LR
    R["Một tài nguyên<br/>CPU / RAM / Disk / Network / Pool"] --> U["Utilization<br/>Đang bận bao nhiêu?"]
    R --> S["Saturation<br/>Có công việc đang chờ?"]
    R --> E["Errors<br/>Có thất bại hoặc mất dữ liệu?"]
    U --> D["Phân tích cùng ngữ cảnh workload, thời gian và SLO"]
    S --> D
    E --> D
```

### 2.1. CPU bận cao chưa chắc có bottleneck

CPU busy 85% là một dấu hiệu sử dụng cao, nhưng nếu request latency thấp, run queue không tăng và không có throttling, chưa đủ để xác nhận sự cố. Với workload CPU-bound, busy 85% có thể bình thường hoặc gần ngưỡng cần scale tùy SLO.

### 2.2. Saturation có thể xuất hiện dù utilization trung bình thấp

Container bị giới hạn 0,5 CPU trên node 16 cores có thể bị throttling mạnh trong khi CPU busy toàn node chỉ 20%. Tương tự, một disk đơn đang nghẽn dù tổng storage capacity còn lớn.

**Nguyên tắc:** phạm vi tài nguyên phải nhất quán: node, device, container, process, pool hay service. Không lấy CPU% toàn node để phủ nhận saturation của một container.

### 2.3. Errors có thể âm thầm làm tăng latency

Network packet drop dẫn đến retransmission, storage I/O error dẫn đến retry, pool timeout dẫn đến HTTP 503. Lưu lượng hoặc utilization không nhất thiết tăng rõ trong mọi kiểu lỗi. Vì vậy mỗi tài nguyên cần ít nhất một tín hiệu **lỗi** hoặc phải ghi rõ rằng chưa có exporter đo được loại lỗi đó.

### 2.4. USE không thay thế RED

RED thường dùng để quan sát một **dịch vụ**:

- **Rate:** bao nhiêu yêu cầu mỗi giây?
- **Errors:** bao nhiêu yêu cầu thất bại?
- **Duration:** mất bao lâu để xử lý yêu cầu?

USE tập trung vào **các tài nguyên cung cấp năng lực** cho dịch vụ. Kết hợp tốt nhất là:

1. RED xác định triệu chứng và thời điểm ảnh hưởng người dùng.
2. USE khoanh vùng tài nguyên nào đang bận, bị chờ hoặc lỗi.
3. Logs, traces, profiling và kiểm tra hệ thống giúp xác minh nguyên nhân.
4. Sau khi xử lý, RED xác nhận tác động thực tế lên SLO đã được cải thiện.

## 3. Lập inventory tài nguyên trước khi viết truy vấn

“CPU utilization” có nhiều nghĩa tùy đối tượng đo. Hãy liệt kê những tầng tham gia vào request path.

```mermaid
flowchart TD
    C["Client / Ingress"] --> A["Ứng dụng Spring Boot / service"]
    A --> P["Worker threads / CPU quota"]
    A --> DB["Database / disk I/O"]
    A --> CACHE["Redis / cache / connection pool"]
    A --> N["Network path"]
    P --> H["Host / VM / Kubernetes node"]
    DB --> H
    N --> H
    H --> D["CPU / Memory / Block devices / NIC"]
```

| Phạm vi | Đối tượng điển hình | Metrics thường lấy từ |
| --- | --- | --- |
| Host/Linux VM | CPU cores, RAM, filesystems, block devices, NIC | Node Exporter |
| Container/cgroup | CPU usage/quota, throttling, working set, restart | cAdvisor/kubelet metrics |
| Kubernetes objects | Requests/limits, Pod state, Node conditions | kube-state-metrics |
| Process/JVM | CPU process, heap, GC, threads | `process_*`, Micrometer, JMX |
| HTTP service | RPS, lỗi 5xx, latency | Ứng dụng, ingress, service mesh |
| Database/pool | Connections in use/pending, query errors, waits | Exporter chuyên biệt hoặc Micrometer |
| Prometheus bản thân | Scrape duration, samples, active targets, TSDB head | Metrics tự sinh và self-scrape |

**Không giả định tất cả metrics đều tồn tại.** Phiên bản exporter, OS, quyền truy cập, collectors được bật, Kubernetes distribution và metric relabeling có thể làm một metric vắng mặt. Khi triển khai, kiểm tra tên/thể loại dữ liệu thật trên `/metrics` và trong Prometheus expression browser.

### 3.1. Các nhãn phải có nghĩa xuyên suốt

- `job`: nhóm scrape, không nhất thiết là tên service nghiệp vụ.
- `instance`: thường là địa chỉ target, không bảo đảm định danh duy nhất khi có nhiều cluster hoặc khi scrape qua load balancer.
- `cluster`, `namespace`, `node`, `pod`, `container`: các chiều topology, nếu thực sự có trên metrics.
- `device`: disk hoặc NIC, có thể xuất hiện nhiều tên cho cùng một backing resource.
- `mountpoint` và `fstype`: phân biệt các filesystems.
- `service`: tên logic do tổ chức gắn vào target/metric, không mặc định có trên Node Exporter.

Khi đưa ví dụ `sum by(instance)` vào production đa cluster, cần cân nhắc thêm `cluster` vào target labels. Chỉ dùng `on(cluster,...)` nếu cả hai phía join đều có nhãn cluster đồng nhất; external labels của Prometheus không tự xuất hiện như nhãn local trên mọi time series khi truy vấn trong chính server.

## 4. Các nguyên tắc PromQL không được sai

### 4.1. Counter dùng rate(), gauge dùng giá trị hiện tại

| Kiểu | Ví dụ | Phép toán thích hợp |
| --- | --- | --- |
| Counter tích lũy | `node_cpu_seconds_total` | `rate(...[5m])`, `increase(...[1h])` |
| Counter sự kiện lỗi | `node_network_receive_errs_total` | `rate`/`increase` |
| Gauge tại thời điểm | `node_memory_MemAvailable_bytes` | Giá trị hiện tại, `avg_over_time`, `min_over_time` |
| Gauge hàng đợi | `node_disk_io_now` | Instant query hoặc `avg_over_time(...[5m])` |
| Gauge tải hệ thống | `node_load1` | Instant query; chuẩn hóa theo cores khi diễn giải |
| Classic histogram buckets | `http_request_duration_seconds_bucket` | `rate` mỗi bucket, `sum by(le)`, `histogram_quantile` |

Không dùng `rate()` trên `node_memory_MemAvailable_bytes` hoặc `node_load1` như cách tính mức sử dụng. Và không dùng raw `node_network_receive_bytes_total` như bytes/s nếu chưa lấy rate.

### 4.2. Rate trước, aggregate sau

Một container hoặc host có thể restart khiến counter về 0. Với counter theo nhiều devices/instances:

```promql
sum by (instance) (
  rate(node_network_receive_bytes_total[5m])
)
```

Đây là mẫu tốt: xử lý reset của từng series rồi mới tổng hợp. Không gộp raw counters của nhiều sources trước khi tính rate, vì reset riêng từng source có thể bị che.

### 4.3. Đơn vị là một phần của phép đo

| Đại lượng | Đơn vị cơ bản | Biến đổi thường dùng |
| --- | --- | --- |
| CPU seconds/s | “CPU cores đang sử dụng” khi cộng CPU execution time | `rate(cpu_seconds_total[5m])` |
| Bytes/s | Băng thông ở phía host | Nhân `8` để được bits/s |
| Giây/I/O | Latency trung bình disk operation | Nhân `1000` → ms/I/O |
| Tỷ lệ 0–1 | Utilization/ratio | Nhân `100` → % |
| Bytes còn | Memory/filesystem capacity | Chia `1024^3` → GiB |
| Events/s | Rate lỗi | Nhân `60` → errors/minute |
| Count trong khoảng | Sự kiện tích lũy | `increase(counter[1h])`, hiểu nội suy |

Lỗi phổ biến: nhân 100 hai lần khi Grafana đã dùng unit Percent (0–1), hoặc gắn unit bytes/s cho một phép tính đang có kết quả bits/s.

### 4.4. Mất series không đồng nghĩa giá trị 0

Nếu target bị drop bởi `relabel_configs`, collector không hỗ trợ metric, hoặc scrape ngừng, series có thể biến mất trong instant query. Không nên tự áp dụng `or vector(0)` để “che” mọi no-data: nó có thể khiến alert và dashboard trông khỏe khi nguồn monitoring thực sự hỏng.

Bắt đầu bằng:

```promql
up{job="node"}
```

Kiểm tra Targets và API `/api/v1/targets`. Sau đó mới diễn giải USE metrics. `up=1` chỉ chứng minh scrape thành công, **không** chứng minh mọi collector hoặc mọi metric quan trọng đã có dữ liệu.

### 4.5. Chọn range phù hợp scrape interval

Với `scrape_interval=15s`, một cửa sổ `[5m]` thường đủ mẫu cho rate tương đối ổn định. `[30s]` có thể nhiễu, thiếu điểm hoặc mất series khi miss scrape. `[30m]` mượt hơn nhưng có thể che saturation ngắn và phản ứng chậm.

Trong Grafana, có thể sử dụng biến rate interval do datasource hỗ trợ, nhưng phải kiểm tra khoảng cửa sổ thực tế. `step`/refresh của Grafana **không thay đổi** tần suất scrape.

## 5. CPU host: mức sử dụng (Utilization)

Node Exporter trên Linux thường xuất `node_cpu_seconds_total{cpu="0",mode="idle"}` và các modes như user, system, iowait, steal.

Metric là **counter CPU-time tính theo giây**. Ví dụ một CPU core ở trạng thái idle 0,2 giây mỗi giây quan sát có idle rate gần 0,2. Với nhiều cores, cần tổng hợp đúng.

### 5.1. CPU busy fraction trung bình trên host

```promql
1 -
avg by (instance) (
  rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
```

Nếu muốn hiển thị phần trăm:

```promql
100 * (
  1 -
  avg by (instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

Giả sử host có 4 cores với idle rates lần lượt 0,1; 0,2; 0,4; 0,5:

```text
Average idle fraction = (0.1 + 0.2 + 0.4 + 0.5) / 4 = 0.30
Busy fraction = 1 - 0.30 = 0.70
CPU busy = 70%
```

Đây là **ước lượng non-idle time** trên host, không phải CPU quota usage của một container. Nó cũng xem non-idle modes theo cách tổng quát; khi cần phân biệt CPU đang thực thi với I/O wait, hãy quan sát từng mode riêng.

### 5.2. Xem tỷ trọng mỗi CPU mode

```promql
100 *
avg by (instance, mode) (
  rate(node_cpu_seconds_total{job="node"}[5m])
)
```

Nếu `iowait` tăng, có thể có tác vụ chờ I/O; không nên kết luận “CPU đang làm việc 100%” chỉ từ `1-idle`. `iowait` phản ánh thời gian CPU rỗi trong lúc có tác vụ đợi I/O theo kernel accounting, không phải phép đo toàn bộ disk latency.

### 5.3. Số logical CPUs của mỗi host

```promql
count by (instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

Mỗi logical CPU thường có một series `mode="idle"`. Kết quả là số logical CPUs mà Node Exporter đo được, **không mặc định là quota CPU của container**.

### 5.4. CPU execution cores, không phải %

Một câu hỏi khác: “Host dùng trung bình bao nhiêu CPU core cho user + system work?”

```promql
sum by (instance) (
  rate(node_cpu_seconds_total{
    job="node",
    mode=~"user|system"
  }[5m])
)
```

Kết quả là số core-seconds/second (xấp xỉ cores) theo hai modes này. Nó không bao gồm mọi loại CPU time và có thể khác `1-idle`. Không so trực tiếp giá trị `2.8 cores` với một ngưỡng `80%` nếu chưa chuẩn hóa theo năng lực host.

## 6. CPU host: bão hòa (Saturation)

**CPU saturation** mô tả công việc muốn dùng CPU nhưng không được phục vụ kịp thời. Busy % cao có thể tương quan với saturation, nhưng không phải cùng khái niệm.

### 6.1. Load average trên mỗi logical CPU

Linux Node Exporter thường cung cấp `node_load1`, `node_load5`, `node_load15`.

```promql
node_load1{job="node"}
/ on(instance)
count by (instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

Phép ghép `on(instance)` là cần thiết trong ví dụ này: `node_load1` còn nhãn `job`, còn `count by(instance)` đã loại nhãn `job`. Nếu bỏ `on(instance)`, phép chia vector-vector theo matching mặc định có thể không tìm thấy cặp và trả rỗng. Trong môi trường đa cluster hoặc nhiều nguồn có thể trùng tên instance, phải chuẩn hóa định danh và dùng khóa rộng hơn (ví dụ `cluster,instance`) ở cả hai vế thay vì gộp trùng các hosts.

Kết quả là **1-minute load average / logical CPU count**, một tín hiệu sàng lọc:

| Load1/cores | Ý nghĩa sơ bộ |
| ---: | --- |
| 0.25 | Trung bình load thấp so với cores |
| ~1.0 | Load xấp xỉ số logical CPUs |
| 2.0 | Load gấp đôi số cores, nên điều tra chờ đợi |

**Giới hạn:** Linux load average tính cả tác vụ runnable và một số tác vụ ở trạng thái uninterruptible sleep (thường liên quan I/O). Vì vậy `load1/cores > 1` **không chứng minh** CPU queue là bottleneck; có thể là disk I/O, cgroup limits hoặc hoạt động khác. Nó cũng là mức trung bình theo thời gian, không trực tiếp đo scheduler latency.

### 6.2. Linux Pressure Stall Information (PSI) cho CPU

Trên kernel và cấu hình Node Exporter hỗ trợ PSI, có thể có:

```promql
100 *
rate(node_pressure_cpu_waiting_seconds_total{job="node"}[5m])
```

Đây là tỷ lệ phần trăm thời gian trong cửa sổ mà workload trải nghiệm **CPU pressure “some”** theo nguồn PSI, không phải phần trăm CPU busy và không phải tỷ lệ request chậm.

Ví dụ `15%` gợi ý trong khoảng quan sát có CPU contention đáng chú ý. Cần kiểm tra cả CPU busy, quota throttling, run queue và latency ứng dụng để kết luận.

Nếu metric vắng mặt, có thể kernel không có PSI, collector chưa bật hoặc exporter không truy cập được nguồn dữ liệu. **Không diễn giải vector rỗng thành PSI=0%.**

### 6.3. Kết hợp hai tín hiệu

Một biểu thức điều tra minh họa:

```promql
(
  100 * (
    1 - avg by (instance) (
      rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
    )
  ) > 85
)
and on(instance)
(
  node_load1{job="node"}
  / on(instance)
  count by(instance) (
    node_cpu_seconds_total{job="node",mode="idle"}
  ) > 1
)
```

Nó giữ hosts có busy cao **và** load/cores >1. Tuy vậy đây chỉ là tiêu chí điều tra, không phải định nghĩa duy nhất của CPU saturation. Một host có I/O-bound load cao cần xem disk và PSI để tránh chẩn đoán nhầm.

## 7. CPU trong container: quota và throttling khác CPU% của host

Một Pod chạy với CPU limit 500m (0,5 core) trên node 16 cores. Nó có thể bị throttled khi muốn dùng nhiều hơn quota, dù host còn 10 cores rỗi.

Metric cAdvisor/kubelet có thể gồm:

- `container_cpu_usage_seconds_total`: CPU execution time của container.
- `container_cpu_cfs_periods_total`: số CFS periods đã quan sát.
- `container_cpu_cfs_throttled_periods_total`: số periods có throttling.
- `container_cpu_cfs_throttled_seconds_total`: thời gian bị throttle theo semantics cgroup/collector.

Sự xuất hiện của từng metric phụ thuộc cgroup version, runtime, Kubernetes/kubelet và collectors đang bật.

### 7.1. CPU cores được sử dụng trong container

```promql
sum by(namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    container!="",
    container!="POD",
    pod!=""
  }[5m])
)
```

Nếu kết quả `0.42`, container đang dùng trung bình khoảng `0.42 CPU cores` trong cửa sổ, không phải “42% CPU node” và cũng chưa đủ thông tin để nói bao nhiêu % quota.

### 7.2. Tỷ lệ CFS periods bị throttled

```promql
100 *
sum by(namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    container!="",
    pod!=""
  }[5m])
)
/
sum by(namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{
    container!="",
    pod!=""
  }[5m])
)
```

Ví dụ 40% nghĩa là khoảng 40% **scheduling periods** có throttling, **không phải** 40% CPU-time bị mất và cũng không phải 40% requests bị chậm. Đó là dấu hiệu contention ở cấp quota.

Nếu denominator bằng 0 hoặc metric không xuất hiện, không cố tạo một phần trăm giả bằng cách che lỗi no-data.

### 7.3. CPU usage / declared CPU limit

Khi kube-state-metrics có metric limit với các nhãn và đơn vị tương ứng:

```promql
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    container!="",
    container!="POD",
    pod!=""
  }[5m])
)
/
on(namespace, pod, container)
max by(namespace, pod, container) (
  kube_pod_container_resource_limits{
    resource="cpu",
    unit="core"
  } > 0
)
```

Biểu thức cho tỷ lệ so với **declared CPU limit** của container. `> 0` loại giới hạn 0 trong nguồn minh họa. Nó đòi hỏi cAdvisor và kube-state-metrics có nhãn `namespace,pod,container` khớp nhau; trong môi trường multi-cluster phải có `cluster` đồng nhất và thêm vào cả hai vế/khóa.

**Cảnh báo:** một container không được đặt CPU limit có thể không có series phù hợp; không được diễn giải kết quả rỗng là 0% CPU. CPU requests cũng **không** phải CPU limits; không tráo hai đại lượng.

### 7.4. Phân biệt utilization và saturation của container

| Tín hiệu | Giúp trả lời |
| --- | --- |
| Usage / CPU limit | Container đang dùng bao nhiêu phần năng lực được giới hạn? |
| Throttled periods ratio | Bao nhiêu CFS periods từng bị giới hạn CPU? |
| CPU PSI hoặc run queue (nếu có) | Có công việc chờ CPU không? |
| RPS, p95 latency, errors | Người dùng có bị ảnh hưởng không? |

Một container có usage/limit 70% nhưng throttled period ratio cao vẫn cần điều tra các bursts ngắn bị quota chặn. Trung bình 5 phút có thể che đỉnh tải trong từng CFS period.

## 8. Memory host: đánh giá khả dụng, không chỉ “used”

Trên Linux, bộ nhớ dành cho page cache có thể được reclaim khi ứng dụng cần. Vì vậy chỉ nhìn `MemTotal - MemFree` có thể khiến RAM trông đầy ngay cả lúc hệ thống còn nhiều bộ nhớ có thể thu hồi.

Node Exporter thường có:

- `node_memory_MemTotal_bytes`.
- `node_memory_MemAvailable_bytes`.
- `node_memory_MemFree_bytes`, `node_memory_Cached_bytes` và các thành phần khác.

### 8.1. Tỷ lệ bộ nhớ đã sử dụng theo MemAvailable

```promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{job="node"}
  /
  node_memory_MemTotal_bytes{job="node"}
)
```

Nếu tổng 32 GiB và available 8 GiB:

```text
Estimated used/unavailable = (32 - 8) / 32 × 100 = 75%
Available fraction = 8 / 32 × 100 = 25%
```

Đây là tỷ lệ **không còn readily available** theo ước lượng của kernel, không phải số byte do riêng một process hoặc container chiếm giữ.

### 8.2. Available memory còn bao nhiêu GiB?

```promql
node_memory_MemAvailable_bytes{job="node"}
/ 1024 / 1024 / 1024
```

Kết quả tính bằng GiB. Khi đánh giá rủi ro, kết hợp **tỷ lệ** với **số byte tuyệt đối**: 10% RAM trên host 512 GiB khác hoàn toàn 10% trên VM 2 GiB.

### 8.3. Giảm memory available theo thời gian

```promql
min_over_time(
  node_memory_MemAvailable_bytes{job="node"}[30m]
)
/ 1024 / 1024 / 1024
```

`min_over_time` cho biết mức available thấp nhất trong cửa sổ, hữu ích khi nhìn các đợt memory pressure ngắn mà biểu đồ instant bỏ qua. Đây là hàm cho **gauge**, không phải counter rate.

## 9. Memory saturation và errors: PSI, page faults, OOM

RAM utilization cao **chưa đủ** khẳng định hệ thống đang thiếu bộ nhớ. Cần bằng chứng về stall, paging, reclamation hoặc OOM.

### 9.1. Memory pressure từ PSI

Nếu Node Exporter hỗ trợ Linux PSI:

```promql
100 *
rate(node_pressure_memory_waiting_seconds_total{
  job="node"
}[5m])
```

Kết quả xấp xỉ phần trăm thời gian có task chờ do memory pressure (“some”), theo PSI. Nếu tăng cùng với p95 và page faults, giả thuyết thiếu memory được củng cố.

Để biết các thời điểm **mọi** non-idle tasks liên quan bị stall do memory pressure, một số kernels/exporters có metric `node_pressure_memory_stalled_seconds_total` (“full”). Không dùng nếu chưa xác minh nó thực sự xuất hiện.

### 9.2. Major page faults rate

```promql
rate(node_vmstat_pgmajfault{job="node"}[5m])
```

`node_vmstat_pgmajfault` thường là counter được Node Exporter thu thập từ Linux VM statistics; `rate` cho số major faults/giây. Không phải mọi major fault đều đồng nghĩa swap, cũng không phải mỗi fault là một request thất bại. Diễn giải cùng page cache, workload và disk I/O.

### 9.3. Container memory working set

```promql
sum by(namespace, pod, container) (
  container_memory_working_set_bytes{
    container!="",
    container!="POD",
    pod!=""
  }
)
```

Đây là ước lượng working set của container do cAdvisor phát, không phải bản sao tuyệt đối của RSS, cũng không phải trực tiếp “bytes trước khi OOM”. Nó có thể bao gồm các thành phần reclaimability khác nhau tùy kernel/cgroup.

Muốn so với declared memory limit của container:

```promql
sum by(namespace, pod, container) (
  container_memory_working_set_bytes{
    container!="",
    container!="POD",
    pod!=""
  }
)
/
on(namespace, pod, container)
max by(namespace, pod, container) (
  kube_pod_container_resource_limits{
    resource="memory",
    unit="byte"
  } > 0
)
```

Cần kiểm tra đơn vị, nhãn, metric availability và giới hạn thực tế. Khi container không đặt limit, biểu thức có thể không trả series; không tự coi là 0% hoặc “không rủi ro”.

### 9.4. OOMKilled là một kết quả lỗi, không phải tỷ lệ utilization

Kube-state-metrics có thể cung cấp:

```promql
kube_pod_container_status_last_terminated_reason{
  reason="OOMKilled"
} == 1
```

Series này cho biết **lý do lần terminate gần nhất** đối với container theo định nghĩa exporter; nó không phải counter số OOM trong 5 phút. Một số Pod/containers có thể chưa từng terminate và không có series. Khi cần **số lần restart**, dùng metric restart counter riêng và đối chiếu lý do terminate, events và logs:

```promql
increase(
  kube_pod_container_status_restarts_total[1h]
)
```

Đừng quy mọi restart thành OOM: có thể do crash, liveness failure, rollout hoặc nguyên nhân khác.

## 10. Filesystem: dung lượng đang dùng và rủi ro hết chỗ

Filesystem capacity là một dạng utilization theo **khả năng lưu trữ**, khác disk I/O busy time.

Node Exporter thường có:

- `node_filesystem_size_bytes`: tổng dung lượng filesystem.
- `node_filesystem_avail_bytes`: bytes khả dụng cho non-root users.
- `node_filesystem_free_bytes`: bytes tự do, có thể bao gồm không gian dành riêng cho root.
- `node_filesystem_files`, `node_filesystem_files_free`: inode counts khi exporter hỗ trợ.
- `node_filesystem_readonly`: trạng thái read-only.
- `node_filesystem_device_error`: lỗi khi thu thập filesystem stats (không phải tổng lỗi đọc/ghi vật lý).

### 10.1. Tỷ lệ dung lượng không khả dụng

```promql
100 * (
  1 -
  node_filesystem_avail_bytes{
    job="node",
    fstype!~"tmpfs|overlay|squashfs"
  }
  /
  node_filesystem_size_bytes{
    job="node",
    fstype!~"tmpfs|overlay|squashfs"
  }
)
```

Kết quả được chia theo labels như `instance,device,mountpoint,fstype`. Tỷ lệ này mô tả phần **không còn available cho non-root**, có thể bao gồm reserved blocks chứ không đồng nhất chính xác với số bytes chứa file.

Lọc `fstype` trong ví dụ **chỉ là minh họa**. Trong Kubernetes/VM, còn những filesystem hoặc mountpoint ảo/temporary khác cần loại theo topology và cấu hình thực tế. Đừng copy regex mà không kiểm tra `node_filesystem_*` hiện có.

### 10.2. Available GiB và kiểm tra dung lượng tuyệt đối

```promql
node_filesystem_avail_bytes{
  job="node",
  mountpoint="/"
} / 1024^3
```

Trong PromQL, toán tử `^` thực hiện lũy thừa số học, nên `1024^3` là GiB conversion. Nếu một host có nhiều mountpoints hay mountpoint root không phù hợp, hãy chọn filesystem đúng với ứng dụng/data path.

### 10.3. Inode exhaustion

Một filesystem có thể còn nhiều bytes nhưng đã hết inodes do hàng triệu file nhỏ.

```promql
100 * (
  1 -
  node_filesystem_files_free{job="node"}
  /
  node_filesystem_files{job="node"}
)
```

Metric có thể không áp dụng cho mọi loại filesystem; phải đảm bảo denominator dương và có inode accounting hợp lệ trước khi dùng làm alert.

### 10.4. Filesystem read-only và exporter stat errors

```promql
node_filesystem_readonly{job="node"} == 1
```

```promql
node_filesystem_device_error{job="node"} == 1
```

`node_filesystem_device_error` thường biểu thị exporter gặp vấn đề lấy số liệu filesystem, **không** phải counter các I/O errors xảy ra trong kernel. Một filesystem đã chuyển sang read-only có thể do lỗi I/O nghiêm trọng nhưng cần xác minh kernel logs/hardware telemetry và ngữ cảnh mount.

## 11. Dự báo hết dung lượng: predict_linear có giới hạn

Một phép dự báo tuyến tính cho available bytes sau 24 giờ:

```promql
predict_linear(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint="/data"
  }[6h],
  24 * 3600
)
```

Nếu giá trị dự báo nhỏ hơn 0, đường xu hướng tuyến tính hiện tại ngụ ý có nguy cơ hết chỗ trong 24h:

```promql
predict_linear(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint="/data"
  }[6h],
  24 * 3600
) < 0
```

Hàm `predict_linear` dùng hồi quy tuyến tính của **gauge** và cần đủ mẫu trong range. Nó **không** dự báo chính xác các đợt batch, cleanup, compaction, log rotation, filesystem expansion hoặc thay đổi workload.

### 11.1. Không dùng forecast một mình

Khi xây alert capacity, nên kết hợp:

- Dung lượng available hiện tại ở GiB và tỷ lệ.
- Tốc độ giảm theo thời gian có ổn định không.
- Thời gian dự báo và khả năng autoscaling/retention.
- Những mountpoints critical và cơ chế cleanup an toàn.
- Scrape availability và trạng thái read-only.

Một filesystem 2% available nhưng vẫn ổn định nhiều năm cần quy tắc khác với filesystem 40% available nhưng mất 10 GiB/giờ.

## 12. Disk I/O: capacity khác utilization và saturation

**Disk đầy** và **disk I/O nghẽn** là hai vấn đề khác nhau:

- Filesystem utilization: còn bao nhiêu bytes/inodes?
- Block-device utilization: thiết bị dành bao nhiêu thời gian làm I/O?
- Saturation: có hàng đợi, tăng thời gian hoàn thành I/O không?
- Errors: có operation thất bại, timeouts, retries, device fault không?

Từ Linux diskstats, Node Exporter thường có:

| Metric | Kiểu | Câu hỏi |
| --- | --- | --- |
| `node_disk_read_bytes_total` | Counter | Đọc bao nhiêu bytes? |
| `node_disk_written_bytes_total` | Counter | Ghi bao nhiêu bytes? |
| `node_disk_reads_completed_total` | Counter | Bao nhiêu read operations đã xong? |
| `node_disk_writes_completed_total` | Counter | Bao nhiêu write operations đã xong? |
| `node_disk_read_time_seconds_total` | Counter | Tổng thời gian ghi nhận của read operations |
| `node_disk_write_time_seconds_total` | Counter | Tổng thời gian ghi nhận của write operations |
| `node_disk_io_time_seconds_total` | Counter | Thời gian thiết bị được ghi nhận là có I/O |
| `node_disk_io_time_weighted_seconds_total` | Counter | Tổng thời gian có trọng số theo I/O đang tiến hành |
| `node_disk_io_now` | Gauge | Số I/O đang thực hiện tại thời điểm đo |

Tên device như `sda`, `nvme0n1`, `dm-0` và các partitions có thể cùng chỉ về những lớp storage lồng nhau. Đừng `sum by(instance)` tùy tiện trên tất cả devices, vì có thể đếm lại I/O qua device mapper, partitions và backing disk.

### 12.1. Disk throughput bytes/s

```promql
rate(node_disk_read_bytes_total{
  job="node",
  device="nvme0n1"
}[5m])
```

```promql
rate(node_disk_written_bytes_total{
  job="node",
  device="nvme0n1"
}[5m])
```

Đơn vị bytes/giây, có thể chia `1024^2` để hiển thị MiB/s. Throughput cao **không tự nói device bão hòa** nếu thiết bị còn năng lực và latency thấp.

### 12.2. Disk IOPS

```promql
rate(node_disk_reads_completed_total{
  job="node",
  device="nvme0n1"
}[5m])
+
rate(node_disk_writes_completed_total{
  job="node",
  device="nvme0n1"
}[5m])
```

Hai series matching khi cùng labels `instance,job,device`. Đây là **operations/giây**, không phải requests HTTP/giây hoặc storage throughput bytes/s.

### 12.3. Disk busy fraction

```promql
100 *
rate(node_disk_io_time_seconds_total{
  job="node",
  device="nvme0n1"
}[5m])
```

Giá trị gần 100% là dấu hiệu thiết bị được ghi nhận liên tục bận I/O. Tuy nhiên, với NVMe/multi-queue, RAID, virtual disks, disks có concurrency cao và cách kernel accounting thay đổi, %busy **không đo trực tiếp mức sử dụng năng lực tối đa** hay “đĩa chỉ xử lý được thêm 0% request”.

### 12.4. Độ sâu I/O trung bình

```promql
rate(node_disk_io_time_weighted_seconds_total{
  job="node",
  device="nvme0n1"
}[5m])
```

Theo ngữ nghĩa weighted I/O time, kết quả xấp xỉ **số I/O đang hoạt động trung bình** trong cửa sổ. Nó phản ánh I/O in-flight, không tách riêng công việc đang chờ trong queue khỏi operations đang phục vụ.

Khi busy fraction cao **và** I/O in-flight/latency cùng tăng, giả thuyết bottleneck storage mạnh hơn so với chỉ một metric.

## 13. Disk latency: thời gian trung bình mỗi I/O

Ước lượng thời gian read operation:

```promql
1000 *
rate(node_disk_read_time_seconds_total{
  job="node",
  device="nvme0n1"
}[5m])
/
rate(node_disk_reads_completed_total{
  job="node",
  device="nvme0n1"
}[5m])
```

Kết quả là **milliseconds/read operation** (định nghĩa theo Linux diskstats). Phép chia có ý nghĩa khi read IOPS dương; nếu không có read trong cửa sổ, có thể gặp denominator bằng 0 hoặc kết quả không xác định.

Tương tự cho write:

```promql
1000 *
rate(node_disk_write_time_seconds_total{
  job="node",
  device="nvme0n1"
}[5m])
/
rate(node_disk_writes_completed_total{
  job="node",
  device="nvme0n1"
}[5m])
```

### 13.1. Đọc latency theo workload

Giả sử read latency tăng từ 2ms lên 50ms, `node_disk_io_time_weighted_seconds_total` tăng nhanh và p95 API cũng tăng. Đây là bằng chứng cho giả thuyết I/O bottleneck, nhưng cần kiểm tra:

- Có cùng disk/mountpoint chứa dữ liệu của workload không?
- I/O đang bị giới hạn bởi cloud volume IOPS/throughput quota không?
- Request thực sự chờ database/storage hay chờ network/pool?
- Có một đợt backup, compaction, snapshot hoặc batch import không?
- Disk latency exporter đo từ OS có cùng phạm vi với latency ứng dụng không?

### 13.2. Disk hardware errors cần exporter khác khi cần

Node Exporter diskstats thường cho utilization, throughput và I/O timings; nó **không bảo đảm** có một counter tổng lỗi phần cứng cho mọi device. Khi cần kiểm tra lỗi disk/media, sử dụng kernel logs, SMART/NVMe telemetry, cloud volume status hoặc exporter chuyên biệt theo hệ thống.

Không gắn nhầm `node_filesystem_device_error` thành số I/O errors vật lý. Đó là tín hiệu về lỗi đọc **thống kê filesystem** của collector.

## 14. Network: utilization, drops, errors và retransmissions

Network là một nguồn bottleneck phổ biến nhưng “network utilization” cũng cần mẫu số là **băng thông năng lực thực**. Chỉ biết bytes/s chưa đủ để nói NIC đã dùng bao nhiêu phần trăm đường truyền.

Node Exporter thường cung cấp:

- `node_network_receive_bytes_total` và `node_network_transmit_bytes_total`.
- `node_network_receive_packets_total` và `node_network_transmit_packets_total`.
- `node_network_receive_errs_total` và `node_network_transmit_errs_total`.
- `node_network_receive_drop_total` và `node_network_transmit_drop_total`.
- Một số TCP metrics như `node_netstat_Tcp_RetransSegs` tùy collector/OS.

### 14.1. RX/TX bytes/s và bits/s

```promql
rate(node_network_receive_bytes_total{
  job="node",
  device="eth0"
}[5m])
```

Đơn vị bytes/s. Nếu muốn bits/s:

```promql
8 *
rate(node_network_receive_bytes_total{
  job="node",
  device="eth0"
}[5m])
```

Với đường truyền 1 Gbit/s, **chỉ khi đã biết và xác minh tốc độ thực của interface**, bạn mới có thể ước lượng utilization:

```text
NIC utilization fraction ≈ measured bits/s / effective link bits/s
```

Nếu throughput RX là 125 MB/s trên link 1 Gbit/s, phần lớn băng thông vật lý có thể đã được sử dụng; nhưng số liệu thực còn phụ thuộc overhead, bonding, duplex, virtual NIC, limits và sharing path.

### 14.2. Network errors/giây

```promql
sum by(instance, device) (
  rate(node_network_receive_errs_total{
    job="node",
    device!="lo"
  }[5m])
)
```

### 14.3. Packet drop rate

```promql
sum by(instance, device) (
  rate(node_network_receive_drop_total{
    job="node",
    device!="lo"
  }[5m])
)
```

Đơn vị packets/giây. Một vài packet drops có thể do đường dữ liệu/collector semantics; cần xem baseline theo NIC và thời điểm trùng ứng dụng lỗi. Không coi mọi drop là nguyên nhân của HTTP 5xx.

### 14.4. Tỷ lệ RX errors trên packet rate

```promql
rate(node_network_receive_errs_total{
  job="node",
  device="eth0"
}[5m])
/
rate(node_network_receive_packets_total{
  job="node",
  device="eth0"
}[5m])
```

Đây là tỷ lệ khi packet rate có giá trị dương. Nếu không có packet, phép chia có thể cho `NaN`/`Inf`; không “làm đẹp” bằng mẫu số `clamp_min(...,1)` mà không hiểu ảnh hưởng đối với lưu lượng rất thấp.

### 14.5. TCP retransmissions

```promql
rate(node_netstat_Tcp_RetransSegs{
  job="node"
}[5m])
```

Kết quả là retransmitted TCP segments/s theo nguồn kernel; **không tự quy thành tỷ lệ HTTP requests thất bại**. Số retransmissions có thể tăng khi packet loss, congestion, latency cao hoặc đường truyền không ổn định.

Quan sát thêm NIC drops/errors, round-trip time ở ứng dụng/ingress và logs/traces. Với Kubernetes overlay và virtual NIC, cần xác định device nào thực sự đại diện cho traffic của workload.

## 15. Bão hòa tài nguyên ở ứng dụng: pools, queues, JVM

Node CPU/RAM/disk có thể bình thường mà một **tài nguyên logic** của service đã đầy:

- Thread pool xử lý request còn rất ít thread rảnh.
- Database connection pool đã dùng hết connections.
- Worker queue tích tụ backlog.
- Kafka consumer bị lag; mỗi batch được xử lý chậm hơn tốc độ xuất bản.
- GC pauses kéo dài làm request không được phục vụ đúng hạn.
- Semaphore hoặc rate limiter từ chối các requests mới.

### 15.1. Dùng USE cho connection pool

Giả sử ứng dụng tự instrument:

```text
app_db_pool_connections_active{pool="orders"} 20
app_db_pool_connections_max{pool="orders"} 20
app_db_pool_pending_requests{pool="orders"} 14
app_db_pool_acquire_timeouts_total{pool="orders"} 5
```

Đây là **metrics giả định** dùng để giải thích ngữ nghĩa; không phải tên bắt buộc do mọi JDBC/HikariCP exporter xuất.

Utilization:

```promql
100 *
app_db_pool_connections_active
/
app_db_pool_connections_max
```

Saturation:

```promql
app_db_pool_pending_requests
```

Errors:

```promql
rate(app_db_pool_acquire_timeouts_total[5m])
```

Nếu active=max, pending tăng và timeout rate >0, đây là bằng chứng rõ về bottleneck pool dù CPU host chỉ 30%.

### 15.2. Với Spring Boot/Micrometer

HikariCP, Tomcat, JVM và thread pool metrics có thể có các meter như `hikaricp.connections.active`, `hikaricp.connections.pending`, `jvm.threads.live`, `jvm.gc.pause` tùy dependency, framework và auto-configuration.

Tên khi xuất Prometheus được chuẩn hóa (dấu chấm thành gạch dưới và đơn vị/hậu tố tương ứng); **phải kiểm tra `/actuator/prometheus` thực tế** trước khi dùng. Không coi `jvm_threads_live_threads` đơn thuần là thread saturation nếu chưa biết thread limit/queue latency.

### 15.3. Định nghĩa “lỗi” phù hợp cấp tài nguyên

Với connection pool, lỗi có thể là timeout lúc lấy connection. Với queue, lỗi có thể là rejected tasks. Với cache, lỗi có thể là backend unreachable chứ **cache miss không mặc nhiên là lỗi** — cache miss là kết quả hợp lệ của lookup, chỉ là dấu hiệu giảm hiệu quả caching.

USE là khung hỏi; metric cần phù hợp ngữ nghĩa của từng resource.

## 16. Ghép USE với RED để khoanh vùng nguyên nhân

Giả sử Spring Boot xuất classic histogram và counter HTTP theo nhãn `service`, `status`.

### 16.1. Request rate (RED — Rate)

```promql
sum by(service) (
  rate(http_requests_total[5m])
)
```

### 16.2. HTTP 5xx ratio (RED — Errors)

```promql
sum by(service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by(service) (
  rate(http_requests_total[5m])
)
```

Nếu metric sử dụng `code` thay vì `status`, sửa matcher theo exposition thật. Tránh mẫu số bằng 0 hoặc không có traffic; không đồng nhất no-data với tỷ lệ lỗi 0%.

### 16.3. P95 duration (RED — Duration)

```promql
histogram_quantile(
  0.95,
  sum by(service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Đối với **classic histogram**, phải giữ `le` khi tổng hợp bucket. Với native histogram, cú pháp và loại sample khác; chỉ dùng dạng phù hợp với nguồn dữ liệu thực.

### 16.4. Ghép góc nhìn theo timestamp

Tình huống minh họa:

| Mốc | RED của checkout | USE được thấy | Giả thuyết |
| --- | --- | --- | --- |
| 10:00 | 150 RPS, p95 120ms, 5xx 0,1% | CPU 45%, PSI thấp, disk latency 2ms | Hệ thống bình thường |
| 10:05 | 200 RPS, p95 400ms, 5xx 0,2% | CPU host 60%, container throttling 35% | CPU quota có thể giới hạn |
| 10:10 | 200 RPS, p95 900ms, 5xx 2% | DB pool pending 20, disk read latency 40ms | Pool/DB I/O đang nghẽn |
| 10:15 | 180 RPS, p95 750ms, 5xx 6% | Network retransmission tăng, dependency timeout | Có thể lỗi network/dependency |

Đây là bảng **giả lập để luyện phân tích**, không phải dữ liệu một incident thực tế. Cần kiểm tra liệu các metrics đo đúng node/container/instance đang phục vụ requests, và xác minh với logs/traces trước khi kết luận.

## 17. Một ca phân tích chi tiết: CPU 60% nhưng latency tăng

Một service có 4 replicas trên node 16 cores, mỗi container limit 500m CPU.

Dữ liệu giả lập trong cùng cửa sổ 5 phút:

| Metric | Giá trị |
| --- | ---: |
| Node CPU busy | 60% |
| Node load1 / 16 cores | 0,4 |
| Pod CPU usage | 0,43 cores/container |
| Container CPU limit | 0,5 cores/container |
| CFS throttled periods ratio | 38% |
| Node available memory | 28% |
| Node memory PSI some | 0,1% |
| Disk busy | 20% |
| HTTP p95 | 850ms, tăng từ 120ms |
| HTTP 5xx rate | 0,2%, chưa tăng mạnh |

### 17.1. Đọc dữ liệu theo USE

- **CPU node utilization** chỉ 60%, chưa có bằng chứng node hết CPU.
- **Container CPU utilization/limit** là `0.43 / 0.5 = 86%`.
- **CPU saturation ở quota**: 38% CFS periods bị throttled; đây là dấu hiệu container thường chạm hạn chế CPU trong các khoảng ngắn.
- **RAM và storage** chưa thấy pressure rõ theo các số đã cung cấp.
- **RED latency** tăng mạnh nhưng errors còn ít: hệ thống có thể đang đáp ứng chậm trước khi bắt đầu lỗi.

**Giả thuyết ưu tiên:** CPU quota/throttling của container góp phần vào latency, không phải host CPU thiếu năng lực tổng thể.

### 17.2. Xác minh, không “nâng limit rồi kết luận”

Các bước hợp lý:

1. Xem throttling rate và p95 có tăng cùng lúc trên đúng Pods không.
2. So với một Pod tương đồng chưa bị throttling hoặc một đợt tải baseline.
3. Kiểm tra ứng dụng có GC pauses, thread pool queue hay synchronous downstream waits không.
4. Kiểm tra CPU requests, limits, scheduling và khả năng các Pods tranh tài nguyên.
5. Trong một môi trường có kiểm soát, thay quota/replica theo quy trình thay đổi rồi so p95, RPS, error rate và chi phí.
6. Nếu p95 không cải thiện, quay lại hypothesis và tiếp tục kiểm tra dependency.

Causal diagnosis cần thực nghiệm/đối chứng, không chỉ tương quan hai đồ thị.

## 18. Một ca khác: RAM còn nhiều nhưng database timeout

Dữ liệu giả lập:

| Nơi đo | Tín hiệu |
| --- | --- |
| Node memory | Available 40%, PSI rất thấp |
| Application JVM heap | Khoảng 45% max |
| DB connection pool | Active 30/30, pending 100 |
| DB pool acquire timeouts | Tăng từ 0 lên 12/giây |
| Disk phía database | Read latency tăng từ 3ms lên 60ms |
| HTTP service | P95 tăng 1,2s; 5xx tăng 4% |

Trong trường hợp này:

- **Host memory utilization** không chỉ ra thiếu RAM.
- **Connection pool utilization 100% và saturation 100 pending** là bottleneck ở tài nguyên logic.
- **Timeouts** là errors đã xuất hiện.
- **Disk read latency** tăng là một dấu hiệu downstream cần điều tra; có thể làm giữ connections lâu hơn.
- Chỉ mở rộng pool có thể khiến database quá tải hơn; phải xác minh nguyên nhân queries giữ connections lâu, lock waits, disk storage hoặc transaction scope.

Cách dùng USE ở đây là đi theo **chuỗi phụ thuộc**, không chỉ một máy.

## 19. Bài thực hành: xây dashboard USE cho Linux node

Bài lab dùng Node Exporter và Prometheus. Chỉ thực hiện trên host thử nghiệm hoặc hệ thống có quyền truy cập phù hợp. Không bắt buộc tạo tải CPU/disk để hoàn thành bài; chủ yếu học cách đọc và liên hệ metrics.

### 19.1. Chuẩn bị Node Exporter

Trên máy Linux có binary Node Exporter phù hợp architecture và version:

```bash
./node_exporter --web.listen-address="127.0.0.1:9100"
```

Kiểm tra endpoint:

```bash
curl -fsS http://127.0.0.1:9100/metrics
```

Đừng mở `9100` công khai trên Internet. Nếu Prometheus ở máy khác, phải dùng địa chỉ/port reachable thật và bảo vệ bằng network policy/firewall/TLS khi cần.

Node Exporter có nhiều collectors; CPU, memory, filesystem, diskstats, netdev là những nhóm phổ biến trên Linux. PSI có thể không xuất hiện trên kernel/exporter của bạn.

### 19.2. Cấu hình Prometheus scrape

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: node
    static_configs:
      - targets:
          - "127.0.0.1:9100"
```

Kiểm tra:

```bash
promtool check config ./prometheus.yml
```

Sau khởi chạy/reload, đợi vài lần scrape rồi thử:

```promql
up{job="node"}
```

Kỳ vọng 1 nếu scrape thành công.

### 19.3. Tập truy vấn cơ bản

**CPU busy %**

```promql
100 * (
  1 - avg by(instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

**CPU load/cores**

```promql
node_load1{job="node"}
/ on(instance)
count by(instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

**Memory usage % theo MemAvailable**

```promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{job="node"}
  / node_memory_MemTotal_bytes{job="node"}
)
```

**Filesystem available GiB theo mountpoint**

```promql
node_filesystem_avail_bytes{
  job="node",
  fstype!~"tmpfs|overlay|squashfs"
} / 1024^3
```

**Disk read throughput MiB/s**

```promql
rate(node_disk_read_bytes_total{job="node"}[5m]) / 1024^2
```

**Disk busy-time % sơ bộ**

```promql
100 * rate(node_disk_io_time_seconds_total{job="node"}[5m])
```

**RX network throughput bytes/s**

```promql
rate(node_network_receive_bytes_total{
  job="node",
  device!="lo"
}[5m])
```

**Network RX errors/s**

```promql
rate(node_network_receive_errs_total{
  job="node",
  device!="lo"
}[5m])
```

### 19.4. Tập truy vấn bão hòa nếu có metric

**CPU PSI some %**

```promql
100 * rate(node_pressure_cpu_waiting_seconds_total{job="node"}[5m])
```

**Memory PSI some %**

```promql
100 * rate(node_pressure_memory_waiting_seconds_total{job="node"}[5m])
```

**Disk I/O in-flight trung bình**

```promql
rate(node_disk_io_time_weighted_seconds_total{job="node"}[5m])
```

Nếu một query PSI trả vector rỗng, kiểm tra availability của nguồn PSI trên kernel và Node Exporter. Không ghi là “pressure=0”.

### 19.5. Các bước phân tích

1. Mở Targets, đảm bảo `up=1`.
2. Ghi số CPU cores, CPU busy, node load và memory available hiện tại.
3. Chọn một disk đúng với ứng dụng, ghi IOPS, throughput, busy, weighted I/O time và read/write latency.
4. Chọn một NIC có traffic thật, ghi RX/TX throughput, drops và errors.
5. Đánh dấu những chỉ số **không có dữ liệu** thành “chưa quan sát được”, không đánh dấu “không lỗi”.
6. Nếu có một workload hoặc time range đặc biệt, xem `max_over_time`/`min_over_time` hoặc range query để tìm spike.
7. So kết quả với RED metrics của dịch vụ liên quan; ghi lại giả thuyết và bằng chứng còn thiếu.
8. Viết một nhận định ngắn: tài nguyên nào bận, ở đâu có dấu hiệu đợi, lỗi nào đã được quan sát và bước xác minh tiếp theo.

### 19.6. Mẫu biên bản

| Resource | Utilization | Saturation | Errors | Nhận định |
| --- | --- | --- | --- | --- |
| CPU node-a | 72% busy | Load/cores 0,9; PSI 3% | Chưa có error signal trực tiếp | Theo dõi tải tăng |
| Memory node-a | Available 22% | PSI 0,2% | Không thấy OOM gần đây | Chưa đủ bằng chứng memory pressure |
| Disk nvme0n1 | Busy 94% | I/O in-flight 7, read 35ms | Chưa có hardware error metric | Nghi bottleneck I/O, cần xác minh DB workload |
| NIC eth0 | RX 200 Mbit/s | Link capacity chưa biết | RX drops 25/s | Điều tra queue/network path |

Đây là **ví dụ cách ghi nhận**, không phải kết quả của một host thật. Phân biệt “chưa có metric về errors” với “errors = 0” là kỹ năng quan trọng.

## 20. Cảnh báo USE: kết hợp tín hiệu, tránh ngưỡng cứng vô nghĩa

Không có một ngưỡng CPU/RAM/disk phù hợp mọi máy, vì loại workload, SLO, headroom, hạ tầng và mức nhiễu khác nhau.

Cảnh báo tốt thường có:

- Một điều kiện **tài nguyên** có ý nghĩa (utilization/saturation/errors).
- Khoảng duy trì `for` phù hợp để tránh báo nhiễu do spike ngắn.
- Phạm vi labels đủ định danh node/device/service.
- Mức độ nghiêm trọng gắn với tác động người dùng hoặc độ khẩn cấp.
- Alert riêng khi **nguồn dữ liệu mất** thay vì mặc định kết quả 0.
- Runbook giải thích bước xác minh và điều kiện ngoại lệ.

### 20.1. Ví dụ recording rule CPU busy % theo host

```yaml
groups:
  - name: host-use-recordings
    interval: 30s
    rules:
      - record: instance:node_cpu_busy:ratio5m
        expr: |
          1 - avg by(instance) (
            rate(node_cpu_seconds_total{
              job="node",
              mode="idle"
            }[5m])
          )
```

Result 0–1, không nhân 100 để dễ đặt ngưỡng như `> 0.9`.

### 20.2. Ví dụ alert CPU busy kết hợp load/cores

```yaml
groups:
  - name: host-use-alerts
    rules:
      - alert: HostCpuBusyWithHighLoad
        expr: |
          (
            1 - avg by(instance) (
              rate(node_cpu_seconds_total{
                job="node",
                mode="idle"
              }[5m])
            ) > 0.90
          )
          and on(instance)
          (
            node_load1{job="node"}
            / on(instance)
            count by(instance) (
              node_cpu_seconds_total{
                job="node",
                mode="idle"
              }
            ) > 1
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Host {{ $labels.instance }} có CPU busy và load cao"
          description: "Kiểm tra PSI, CPU throttling và p95 latency của workload."
```

Đây là ví dụ cho môi trường lab/khởi điểm. Cần chỉnh ngưỡng theo baseline, topology và SLO. `node_load1` có thể tăng do uninterruptible I/O, nên alert không tự chứng minh CPU là nguyên nhân.

### 20.3. Ví dụ alert filesystem sắp hết dung lượng

```yaml
groups:
  - name: filesystem-use-alerts
    rules:
      - alert: HostFilesystemSpaceLow
        expr: |
          (
            node_filesystem_avail_bytes{
              job="node",
              fstype!~"tmpfs|overlay|squashfs"
            }
            /
            node_filesystem_size_bytes{
              job="node",
              fstype!~"tmpfs|overlay|squashfs"
            }
          ) < 0.10
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Filesystem {{ $labels.mountpoint }} gần đầy trên {{ $labels.instance }}"
          description: "Kiểm tra absolute GiB, tốc độ tăng dữ liệu, inode và quy trình cleanup."
```

Nếu filesystem có size=0 hoặc mountpoint không thuộc phạm vi cần monitor, query/alert cần filter rõ. Không đặt một cảnh báo chung cho tmpfs, overlay và persistent data volumes mà không phân nhóm chính sách.

### 20.4. Alert cho dropped packets/IO errors

Một mạng có thể có baseline drops khác 0; thay vì ngưỡng tùy ý toàn hệ thống, đo và xác định per-device baseline, sau đó kết hợp tác động traffic. Với lỗi phần cứng disk, cần đúng nguồn metrics phù hợp; không dùng `node_filesystem_device_error` làm counter I/O errors.

## 21. Dashboard USE: tổ chức theo tài nguyên và drill-down

Một dashboard tốt cho SRE không chỉ có một số lớn “CPU %”. Có thể dùng hai mức:

**Tổng quan service/cluster:** RED, trạng thái target, top 10 nodes theo CPU busy, disk latency, memory pressure, và tỷ lệ lỗi network. Chỉ dùng để quyết định drill-down ở đâu.

**Chi tiết một node/container:** USE theo CPU, RAM, disk, NIC, và các tài nguyên logic của ứng dụng.

| Panel | Query/tín hiệu | Trục và label |
| --- | --- | --- |
| CPU busy % | `100*(1-avg by(instance)(rate(node_cpu_seconds_total{mode="idle"}[5m])))` | % theo host |
| CPU load/cores | `node_load1 / on(instance) count by(instance)(node_cpu_seconds_total{mode="idle"})` | tỷ lệ tương đối; khóa ghép phải phù hợp |
| CPU PSI | `100*rate(node_pressure_cpu_waiting_seconds_total[5m])` | % pressure time |
| Memory available | `node_memory_MemAvailable_bytes / 1024^3` | GiB |
| Memory PSI | `100*rate(node_pressure_memory_waiting_seconds_total[5m])` | % pressure time |
| Filesystem space | `1-avail/size` | % theo mountpoint |
| Disk I/O rate | `rate(node_disk_reads_completed_total[5m])` | IOPS theo device |
| Disk read latency | `rate(read_time)/rate(reads_completed)` | seconds/read (nhân 1000 → ms) |
| Disk weighted I/O | `rate(node_disk_io_time_weighted_seconds_total[5m])` | I/O in-flight trung bình |
| NIC RX/TX | `rate(node_network_*_bytes_total[5m])` | bytes/s theo device |
| NIC drops/errors | `rate(node_network_*_drop_total[5m])` | events/s theo device |
| HTTP p95 và 5xx | Histogram + counter từ service | seconds, % |
| Container throttling | CFS throttled periods / total periods | % periods |

Một số ô ghi biểu thức **rút gọn** như `avail/size`, `read_time` hoặc wildcard `node_network_*_...` để mô tả panel; không phải PromQL hoàn chỉnh có thể copy. Sử dụng các truy vấn đầy đủ ở phần trước.

### 21.1. Tương quan thời gian

Dùng cùng time range để so:

- Khi p95 bắt đầu tăng?
- CPU PSI, throttling hay disk latency bắt đầu tăng trước hay sau?
- HTTP error rate tăng cùng thời điểm hay trễ vài phút?
- Có rollout, autoscaling, backup, compaction hoặc thay đổi mạng?
- Số targets và scrape duration có thay đổi không?

Một dashboard có các panel dùng ranges khác nhau có thể tạo cảm giác tương quan không có thật. Trong Grafana, kiểm tra overrides cho time range, step, rate window và units.

### 21.2. Top-N có thể che nguồn gây lỗi

`topk(5, CPU_busy)` giúp biết host nào bận nhất, nhưng không chứng minh đó là host phục vụ service đang lỗi. Muốn dùng topk để triage, vẫn cần metadata map Pod → Node và route → service. Đừng copy mọi label Kubernetes vào mọi metric chỉ để có nhiều tùy chọn filter; high cardinality làm hệ thống giám sát chậm thêm.

## 22. Tình huống dữ liệu thiếu và sức khỏe giám sát

Một quy tắc vận hành nguy hiểm là “không có metric errors nghĩa là không có errors”.

Ba tình huống riêng:

1. **Exporter/scrape fail:** target active có thể `up=0`, metrics ứng dụng/host không còn được cập nhật.
2. **Target biến mất khỏi discovery:** không còn series `up` hiện hành cho target đó; `up==0` có thể không báo.
3. **Collector không hỗ trợ một metric:** `up=1` nhưng ví dụ `node_pressure_cpu_waiting_seconds_total` không tồn tại.

Các kiểm tra:

```promql
up{job="node"} == 0
```

```promql
absent(up{job="node"})
```

```promql
count by(instance) (
  node_pressure_cpu_waiting_seconds_total{
    job="node"
  }
)
```

`absent(up{job="node"})` chỉ phát hiện **không có bất kỳ** series nào của job; nó không phát hiện một node biến mất khi nhiều nodes còn lại vẫn được scrape. Muốn kiểm tra inventory đầy đủ, cần danh sách node kỳ vọng từ Kubernetes/CMDB hoặc một metric độc lập và phép so khớp chính xác.

`count by(instance)(metric)` chỉ hiển thị các instance **có metric**, không tạo một dòng `0` cho các instance thiếu metric. Khi làm coverage dashboard, cần kết hợp với inventory.

## 23. Những lỗi diễn giải PromQL thường gặp

| Lỗi | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| `node_cpu_seconds_total` được coi là CPU% | Đây là counter thời gian CPU | Dùng `rate` và normalize theo cores |
| CPU host 60% nên kết luận Pod không bị CPU bottleneck | Pod có CPU quota riêng | Xem container usage/limit, throttling |
| `node_load1 / cores > 1` = CPU chắc chắn quá tải | Load còn tính uninterruptible waits | Kiểm tra CPU PSI, iowait, disk |
| RAM used từ `MemTotal - MemFree` cao nên báo thiếu RAM | Page cache có thể reclaim | Dùng `MemAvailable` và pressure/OOM signals |
| Disk space còn 50% nên I/O không nghẽn | Capacity và I/O performance khác nhau | Xem busy, queue, await, IOPS |
| `rate(node_disk_io_time...)≈1` = dùng hết 100% năng lực NVMe | Busy time không phải saturation chuẩn cho multi-queue | Kết hợp latency/queue và giới hạn thiết bị |
| `node_filesystem_device_error` là số disk I/O errors | Là tín hiệu lỗi collector lấy filesystem stats | Dùng kernel/hardware telemetry phù hợp |
| RX 300 MB/s là 30% NIC | Chưa biết tốc độ link/effective bandwidth | Chỉ tính % khi có capacity tin cậy |
| Network errors count tăng = HTTP 5xx từ service | Không có mối quan hệ một-một | Ghép theo time/path, kiểm tra logs |
| `container_cpu_cfs_throttled_periods` = phần trăm CPU time mất | Nó đo periods có throttling | Dùng đúng ratio và diễn giải là % periods |
| CPU usage trên node chia CPU limit container | Sai phạm vi | Dùng cùng container metric/limit |
| Rate trên gauge memory | Gauge không phải counter | Dùng instant, range gauge functions |
| Sum raw counters rồi rate | Che counter reset của từng series | Rate từng series trước sum |
| Gộp mọi device để tính disk performance | Có thể đếm lặp mapper/partitions | Chọn đúng backing device |
| Không có metric → tự coi 0 | Có thể exporter/collector hỏng | Alert coverage và quan sát no-data |
| CPU cao → scale ngay | Có thể bị DB pool/IO throttle hoặc spike bình thường | Đối chiếu USE + RED, đặt giả thuyết |
| Một ngưỡng cố định cho mọi service | Workload/headroom/SLO khác nhau | Dùng baseline và chính sách theo tier |
| Thêm user_id/request_id để drill-down | High cardinality, rủi ro dữ liệu | Logs/traces và nhãn bounded |

### 23.1. Phân biệt “đủ dữ liệu” với “đúng dữ liệu”

Một dashboard đủ panel vẫn có thể sai nếu labels bị relabeling nhầm, instance bị scrape qua Service VIP, data source trộn cluster, metric units thay đổi sau nâng cấp, hoặc query bỏ sót targets down/missing.

Trước khi tự động hóa hành động theo alert USE, cần xác minh:

- Nguồn metric và phạm vi đo.
- Units và loại counter/gauge/histogram.
- Label consistency và unique identity.
- Scrape health, số instances và freshness.
- Time window và baseline.
- Ngưỡng được chứng minh bằng quan sát, không sao chép máy móc.

## 24. Quy trình phân tích sự cố từ triệu chứng đến nguyên nhân

Có thể dùng runbook theo thứ tự:

### Bước 1 — Mô tả tác động người dùng

Xác định p95/p99 tăng, 5xx tăng, throughput giảm hay timeout, trên service/region/route nào và bắt đầu lúc nào.

### Bước 2 — Kiểm tra dữ liệu đang thu thập có đáng tin không

`up`, Targets, scrape duration, sample count và dấu hiệu target mất. Không đưa kết luận từ metric đang stale.

### Bước 3 — Lập bảng USE theo tài nguyên liên quan

Với CPU, RAM, disk, NIC, container quota, pool: ghi utilization, saturation, errors, mỗi trường kèm metric và cửa sổ quan sát. Ô không có metric ghi “unknown”, không ghi 0.

### Bước 4 — Đối chiếu topology

Pod nằm trên node nào? Database dùng volume nào? NIC nào truyền traffic? Connection pool nào đang phục vụ route chậm? Một metric node-CPU cao trên host không liên quan có thể là nhiễu.

### Bước 5 — Tìm bottleneck đủ bằng chứng

Ví dụ: throttling tăng đồng thời p95 tăng trên đúng Pod, hoặc disk latency/queue tăng và database query duration kéo dài.

### Bước 6 — Phân biệt nguyên nhân gốc và hệ quả

CPU tăng có thể là **hệ quả** của retry storm; HTTP errors có thể là hệ quả của database pool timeout; disk busy có thể tăng sau khi application requests tăng. Phải xét thứ tự thời gian và causal path.

### Bước 7 — Thực nghiệm thay đổi có kiểm soát

Thay limits, mở rộng replica, điều chỉnh concurrency, sửa query/IO, giảm retry hoặc traffic **chỉ khi được phê duyệt**. Đo trước/sau bằng cùng query và workload.

### Bước 8 — Xác nhận SLO phục hồi

USE hết saturation là một tín hiệu tốt, nhưng kết luận hoàn thành khi RED/SLI của người dùng phục hồi và không tạo bottleneck mới.

## 25. Bài tập áp dụng

**Câu 1.** Host có CPU busy 30% nhưng container throttled periods ratio 45%. Điều nào có thể đúng?

*Đáp án:* Container bị giới hạn CPU quota trong những bursts ngắn dù host chưa đầy. Cần so Pod usage/limit, PSI và latency.

**Câu 2.** Một Linux node có `MemTotal=64GiB`, `MemFree=2GiB` nhưng `MemAvailable=18GiB`. Có chắc RAM đã cạn?

*Đáp án:* Không. `MemAvailable` ước lượng lượng RAM có thể cấp thêm; cache có thể reclaim. Cần xem pressure, major faults và OOM.

**Câu 3.** Filesystem còn 40% nhưng disk read latency 80ms và weighted I/O time tăng. Kết luận?

*Đáp án:* Dung lượng lưu trữ còn, nhưng block I/O có dấu hiệu saturation. Capacity bytes và I/O throughput/latency là hai vấn đề khác nhau.

**Câu 4.** PromQL `node_load1/count(cpu)` trả 2.0. Có chứng minh CPU bottleneck không?

*Đáp án:* Chưa. Load average gồm runnable và uninterruptible tasks; cần CPU PSI, mode iowait, disk latency, container throttling và workload context.

**Câu 5.** `rate(node_network_receive_errs_total[5m])` trả 0,2. Đơn vị là gì?

*Đáp án:* Trung bình 0,2 RX error events/giây trong cửa sổ. Không phải 0,2% và không phải 0,2 HTTP 5xx/giây.

**Câu 6.** Một container có `usage=0.3 cores` và CPU limit 0,5 cores. CPU usage/limit?

*Đáp án:* `0.3/0.5=0.6` hay 60% quota trung bình trong cửa sổ.

**Câu 7.** Nếu `kube_pod_container_resource_limits` không có series cho một Pod, có thể coi Pod dùng 0% limit không?

*Đáp án:* Không. Có thể Pod không có limit hoặc exporter/collector không cung cấp dữ liệu; cần kiểm tra Kubernetes spec.

**Câu 8.** Vì sao `rate(node_disk_read_time_seconds_total)/rate(node_disk_reads_completed_total)` có thể không xác định?

*Đáp án:* Không có read operations trong cửa sổ nên mẫu số bằng 0; không nên diễn giải thành latency 0ms.

**Câu 9.** `up=1` nhưng không có node PSI. Có thể kết luận không có pressure?

*Đáp án:* Không. Collector/kernel có thể không hỗ trợ PSI. `up=1` chỉ khẳng định scrape thành công.

**Câu 10.** Trong một sự cố, p95 và DB pool pending cùng tăng nhưng CPU node ổn định. Nên điều tra gì?

*Đáp án:* Pool saturation, thời gian giữ connection, DB query latency/lock waits, downstream resources; không scale CPU theo phản xạ.

**Câu 11.** Vì sao không lấy `avg` của CPU utilization của hosts có 2 và 64 cores rồi gọi đó là utilization toàn cluster?

*Đáp án:* Trung bình không có trọng số khiến host 2 cores và 64 cores đóng góp như nhau. Khi cần cluster CPU utilization, phải trọng số theo số logical cores hoặc dùng tổng busy-core rate chia tổng core count của các hosts trong scope.

**Câu 12.** Alert `up==0` có phát hiện một node biến mất khỏi service discovery không?

*Đáp án:* Không nhất thiết. Node đã biến mất sẽ không có series `up` hiện hành; cần so inventory node kỳ vọng với active targets.

## 26. Những điều cần ghi nhớ

- Phương pháp **USE** hỏi với từng tài nguyên: **Utilization — Saturation — Errors**. Nó giúp tránh chỉ nhìn CPU% hoặc RAM% rồi kết luận.
- Utilization cao không tự là bottleneck; **saturation** thể hiện công việc bị chờ hoặc bị giới hạn; **errors** có thể tăng ngay cả khi mức sử dụng không cao.
- Với CPU host, dùng `rate(node_cpu_seconds_total{mode="idle"}[5m])` và `avg by(instance)` để tính busy%; với container, xem riêng quota/limit và throttling.
- CPU load/cores chỉ là proxy cần kiểm chứng; PSI có thể cho tín hiệu pressure trực tiếp hơn khi được hệ thống hỗ trợ.
- Với memory, `MemAvailable` hợp lý hơn `MemFree` để đánh giá khả dụng; kết hợp PSI, major faults và OOM thay vì nhìn RAM “used”.
- Filesystem capacity, inode và **block-device I/O latency/saturation** là ba khía cạnh khác nhau. Đĩa còn nhiều chỗ vẫn có thể nghẽn I/O.
- Network phải đo throughput cùng capacity link để diễn giải utilization; drops/errors/retransmissions giúp nhìn failure.
- Với tài nguyên logic như connection pool, dùng active/max, pending và timeout để nhận diện saturation mà host metrics có thể bỏ sót.
- Luôn tính `rate()` **trước** tổng hợp counter giữa devices/instances để xử lý reset, và luôn kiểm tra đơn vị kết quả.
- Kết hợp **RED của service** với **USE của tài nguyên** theo cùng thời gian/topology để xác định giả thuyết, rồi xác minh bằng logs/traces và thay đổi có kiểm soát.
- Thiếu metric là **không có dữ liệu**, không phải “tài nguyên khỏe”; theo dõi coverage và scrape health.
- Threshold, recording rules và alerts phải gắn với mục tiêu dịch vụ, có ngưỡng duy trì, runbook và xử lý no-data rõ ràng.

### Tài liệu tham khảo chính thức và phương pháp

- [Brendan Gregg — USE Method](https://www.brendangregg.com/usemethod.html): định nghĩa, checklist và các ví dụ utilization/saturation/errors.
- [Prometheus — Monitoring Linux host metrics with Node Exporter](https://prometheus.io/docs/guides/node-exporter/): cài đặt, scrape và truy vấn metrics host.
- [Prometheus Node Exporter — Repository](https://github.com/prometheus/node_exporter): collectors, platform support, metric names và nguồn dữ liệu.
- [Node Exporter — Node Mixin recording rules](https://github.com/prometheus/node_exporter/tree/master/docs/node-mixin): các công thức CPU, memory và disk I/O để tham khảo.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `avg_over_time`, `predict_linear` và histograms.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, `avg by`, vector matching, comparisons và set operators.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job`, `instance`, `up` và các metric scrape.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, annotations, expressions và thời điểm đánh giá.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): đánh giá và lưu series tính toán.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): phân tích p95 và aggregation classic histogram theo `le`.
