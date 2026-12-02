# Đo nhu cầu thực tế để chọn tài nguyên cho ứng dụng

Một Pod Kubernetes có thể chạy được với cấu hình CPU và bộ nhớ rất nhỏ ở môi trường thử nghiệm nhưng bị chậm, `OOMKilled` hoặc không được schedule khi vận hành thực tế. Ngược lại, đặt `requests` quá cao làm cluster có vẻ hết chỗ dù ứng dụng dùng rất ít tài nguyên; đặt `limits` thiếu cân nhắc có thể làm CPU bị throttling hoặc tiến trình chết khi chạm giới hạn memory. **Chọn tài nguyên đúng là bài toán đo đạc theo tải và mục tiêu chất lượng dịch vụ, không phải đoán một cặp số “đủ lớn”.**

Trong chương **Tài nguyên tính toán** thuộc mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, bài học kết nối cơ chế scheduling, Pod/Deployment, QoS, autoscaling, giám sát và xử lý sự cố theo nguyên tắc **trạng thái mong muốn và vận hành an toàn**. Mục tiêu là biết cách thu thập bằng chứng về tải thực, chuyển số liệu thành `requests`/`limits` ban đầu, kiểm nghiệm rồi điều chỉnh thay vì sao chép cấu hình giữa các ứng dụng.

Sau bài học, bạn có thể:

- Phân biệt **mức dùng thực tế**, **CPU/memory requests**, **CPU/memory limits** và **node allocatable**.
- Chọn metric thích hợp: CPU usage, CPU throttling, memory working set/RSS, OOM, latency, throughput, queue depth và retry/error rate.
- Thiết kế phép đo đủ các giai đoạn: khởi động, tải nền, tải cao, đỉnh đột biến, xử lý batch và rollout.
- Ước lượng tài nguyên theo **phân phối và độ biến động**, có headroom và giới hạn năng lực cluster.
- Hiểu cách đo tài nguyên gắn với HPA/VPA, ResourceQuota/LimitRange, requests khi scheduling và giới hạn khi runtime.
- Thực hành xem tài nguyên của một Deployment trong namespace lab và điều chỉnh request có kiểm soát, không gây tải phá hoại.

## 1. Phân biệt bốn con số thường bị nhầm

Kubernetes quản lý CPU/memory theo những khái niệm có vai trò khác nhau:

| Khái niệm | Ví dụ | Ai sử dụng? | Ý nghĩa |
| --- | --- | --- | --- |
| **CPU usage thực tế** | `180m` tại thời điểm quan sát | Monitoring, HPA, người vận hành | CPU mà container thực sự tiêu thụ theo khoảng đo |
| **CPU request** | `250m` | Scheduler và cơ chế phân chia CPU khi cạnh tranh | Lượng CPU được khai báo để đặt Pod và làm trọng số chia sẻ |
| **CPU limit** | `1000m` | Container runtime/cgroup | Trần CPU trung bình theo kỳ áp đặt; có thể xảy ra throttling |
| **Node allocatable** | Ví dụ `3900m` trên node 4 CPU | Scheduler | Phần tài nguyên node Kubernetes xem là có thể phân bổ cho Pod |

Với bộ nhớ:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Memory sử dụng** | `300Mi` working set tại một thời điểm | Tín hiệu quan sát; không phải toàn bộ định nghĩa bộ nhớ không thể thu hồi |
| **Memory request** | `384Mi` | Ngân sách scheduler dùng khi đặt Pod; liên quan bảo vệ tương đối khi node thiếu bộ nhớ |
| **Memory limit** | `512Mi` | Ngưỡng giới hạn bộ nhớ container; chạm ngưỡng trong điều kiện kernel không thu hồi đủ bộ nhớ có thể dẫn tới OOM kill |
| **Memory allocatable của node** | Ví dụ `7Gi` | Ngân sách scheduling, đã trừ phần dự trữ theo cấu hình node |

**CPU là tài nguyên có thể chia sẻ/giới hạn bằng thời gian xử lý; memory không giống CPU.** Khi vượt CPU limit, container thường bị hạn chế thời gian dùng CPU, có thể tăng latency nhưng chưa chắc bị kill. Khi không đáp ứng được memory limit, tiến trình có thể bị OOMKilled. Đặt memory request không tạo ra “vùng RAM đã được đặt riêng vật lý” dành độc quyền cho container.

### 1.1. Đơn vị CPU và memory

CPU:

- `1000m = 1` đơn vị CPU Kubernetes, thường tương ứng khả năng dùng một logical CPU.
- `500m = 0.5` CPU; `100m = 0.1` CPU.
- `250m` không phải “Pod chỉ được chạy trên 25% một core cố định”: scheduler đặt Pod theo request, còn runtime phân chia và giới hạn theo cgroup/policy.

Memory:

- `Mi` là mebibyte (lũy thừa 1024); `Gi` là gibibyte.
- `M` và `G` là đơn vị thập phân, khác `Mi`/`Gi`.
- Các giá trị như `400m` cho memory không biểu thị 400 MiB; hậu tố `m` là milli-unit và rất dễ bị dùng sai cho bộ nhớ.

Ví dụ Container spec:

```yaml
resources:
  requests:
    cpu: 250m
    memory: 384Mi
  limits:
    cpu: "1"
    memory: 512Mi
```

Đây **không phải “cấu hình tốt cho mọi ứng dụng”**; chỉ là minh họa cách khai báo. Không lấy các con số ví dụ áp lên production khi chưa đo ứng dụng thật.

### 1.2. Các nguồn tài nguyên khác

CPU và memory là trọng tâm, nhưng workload thực tế còn có:

- **Ephemeral storage**: log, writable layer, `emptyDir` dùng đĩa, buffer và file tạm. Khi node thiếu storage có thể phát sinh eviction; `ephemeral-storage requests/limits` có cơ chế riêng.
- **Network**: băng thông, connection, retransmit, DNS, latency; requests CPU/memory không bảo đảm băng thông mạng.
- **Persistent storage**: IOPS/throughput/latency và dung lượng PVC; CPU thấp không có nghĩa ứng dụng không nghẽn storage.
- **GPU/thiết bị mở rộng**: loại tài nguyên đặc biệt được scheduler/quản lý bởi device plugin, không thể chọn chỉ từ CPU/memory metric.

Một ứng dụng phản hồi chậm có thể do database hoặc disk I/O, **không phải thiếu CPU**. Phải liên hệ resource metric với tín hiệu hoạt động của hệ thống.

## 2. Nhu cầu “thực” là nhu cầu đạt SLO ở tải đại diện

Chọn request/limit không thể chỉ dựa vào một lần `kubectl top` khi traffic gần như bằng 0. Trước hết cần xác định **ứng dụng phải phục vụ được tải nào và chất lượng ra sao**.

### 2.1. Mô tả workload trước khi đo

| Câu hỏi | Ví dụ cần ghi nhận |
| --- | --- |
| Công việc chính? | API HTTP stateless, worker queue, batch Job, cache, JVM service |
| SLO? | p95 HTTP latency dưới ngưỡng do sản phẩm đặt, tỉ lệ lỗi chấp nhận |
| Tải nền? | Request/giây hoặc message/giây vào giờ thấp điểm |
| Tải cao? | Giờ cao điểm ngày thường, khuyến mãi, cuối tháng, backfill |
| Đột biến? | Tải tăng gấp vài lần trong thời gian ngắn, burst và thời gian phục hồi |
| Khởi động? | Mất bao lâu để nạp config, JIT, warm cache, kết nối DB, Ready? |
| Tính đồng thời? | Số connection đang mở, số worker/thread, batch size |
| Triển khai? | Replica count, HPA, rolling update, maxSurge, maxUnavailable |
| Phụ thuộc? | Database, message broker, filesystem, dịch vụ bên thứ ba |
| Nền tảng? | Node architecture, OS, cgroup, kernel, runtime, CNI/CSI, quota |

Một **Pod API nhàn rỗi** với CPU 15m không chứng minh request 50m đủ khi traffic tăng. Một worker queue có CPU 700m trong lúc backlog tăng không nhất thiết cần CPU request 700m nếu nghẽn chính nằm ở downstream API.

### 2.2. Đo theo nhiều cửa sổ

Nên có dữ liệu từ:

1. **Cold start:** tiến trình bắt đầu, khởi tạo cache/JIT, thực thi migration hợp lệ, trước khi Ready.
2. **Steady state:** tải điển hình đủ dài để bộ nhớ/cache/GC ổn định.
3. **Peak:** giờ cao điểm thực và bài load test có kiểm soát.
4. **Burst:** đỉnh ngắn, đo cả CPU throttling và latency, không chỉ CPU trung bình.
5. **Failure/degradation:** DB chậm, retry tăng, node thiếu tài nguyên hoặc mạng trễ trong môi trường thử nghiệm.
6. **Rollout/scale:** nhiều Pod cùng khởi động, scale-out của HPA, cache lạnh.

Đối với ứng dụng có chu kỳ tuần/tháng hoặc batch, đo trong **ít nhất một khoảng quan sát đại diện với chu kỳ đó**; không tự suy ra kích thước production từ vài phút quan sát ở staging. Giữ nhãn release/image digest để so sánh khi thuật toán hoặc runtime đổi.

## 3. Bộ metric cần thu thập

### 3.1. Metric CPU

| Metric/quan sát | Cách hiểu | Cạm bẫy |
| --- | --- | --- |
| CPU usage theo thời gian | Tốc độ sử dụng CPU, thường từ counter CPU-seconds | Giá trị trung bình cửa sổ dài che đỉnh ngắn |
| CPU p50/p95/p99 theo Pod/container | Phân phối nhu cầu trong các cửa sổ đã chọn | “p95 CPU” không tự là CPU request tối ưu cho mọi SLO |
| CPU throttling periods/time | Container bị giới hạn CPU khi đòi thêm theo limit/cgroup | Usage có thể thấp do bị throttle, không phải vì ít nhu cầu |
| CPU saturation/run queue | Tiến trình có đang chờ CPU? | Khó suy luận nếu không có metric runtime/node |
| Latency/throughput/error | Ảnh hưởng CPU tới trải nghiệm | Latency tăng có thể do dependency khác |
| GC/JIT, thread pool, event-loop lag | Giải thích hành vi theo runtime | Một process đa luồng khác process đơn luồng |

CPU được đo tốt nhất bằng **rate của counter thời gian CPU đã dùng**, không phải tổng counter tại một thời điểm. Ví dụ, nếu container dùng trung bình 0,2 giây CPU trong mỗi giây thực của khoảng đo, nhu cầu xấp xỉ `200m`.

### 3.2. Metric memory

| Metric | Ý nghĩa thực tế | Giới hạn diễn giải |
| --- | --- | --- |
| `container_memory_working_set_bytes` | Ước lượng bộ nhớ đang hoạt động, loại bớt một phần cache có thể thu hồi | Không phải định nghĩa “bộ nhớ tối thiểu tuyệt đối không thể reclaim” |
| RSS / anonymous memory | Dữ liệu bộ nhớ gắn với process; hữu ích khi tìm leak | Không bao gồm mọi loại cache/page memory theo cùng cách |
| Container memory usage / cgroup stats | Tổng bộ nhớ được cgroup ghi nhận theo metric | Có thể gồm cache; cần phân tích theo nguồn đo |
| `OOMKilled` và exit code 137 khi phù hợp | Dấu hiệu tiến trình bị kernel/kubelet kill vì bộ nhớ hoặc các lý do terminate tương ứng | Exit code 137 một mình **không chứng minh** OOM |
| GC heap/non-heap, runtime metrics | Đặc biệt quan trọng với JVM/.NET/Node.js/Go | Heap limit khác cgroup memory limit |
| Memory usage sau tải và sau GC | Phát hiện cache/leak hoặc tăng không giảm | Chỉ lấy p95 có thể bỏ qua đỉnh nguy hiểm |

**Memory cần quan tâm đỉnh và khả năng tăng dần theo thời gian**. Nếu ứng dụng thường dùng 280Mi nhưng đôi khi tăng lên 490Mi trước GC, một limit 400Mi có thể gây OOM dù “trung bình chỉ 280Mi”.

### 3.3. Không bỏ quên metric nghiệp vụ

Nếu tăng CPU limit từ 300m lên 700m nhưng p95 vẫn tệ và database wait cao, cải thiện có thể không đáng kể. Để kết luận đúng cần ghép:

- **Traffic:** requests/second, message throughput, số worker và backlog.
- **Quality:** p95/p99 latency, timeout, lỗi 5xx, retry rate.
- **Dependencies:** DB pool wait, query latency, disk I/O, network latency.
- **Availability:** Pod Ready, restarts, OOMKilled, eviction, scheduling failure.
- **Cost/capacity:** tổng CPU/memory requests và số node phải cung cấp.

Đây cũng là các tín hiệu nền cho HPA hoặc hệ thống autoscaling ngoài CPU.

## 4. Lấy dữ liệu ở đâu và độ tin cậy ra sao?

### 4.1. `kubectl top` để kiểm tra nhanh

```bash
# Cần Metrics Server hoặc API metrics.k8s.io tương thích
kubectl top nodes
kubectl -n compute-sizing-lab top pods
kubectl -n compute-sizing-lab top pod --containers
```

`kubectl top` thường hiển thị CPU dưới dạng millicore và memory dưới dạng Mi. Đây là **ảnh chụp mức sử dụng gần thời điểm đo**, không phải bảng đo lịch sử hoặc đo “CPU peak toàn ngày”. Giá trị tùy pipeline metric và chu kỳ cập nhật; có thể không trùng tuyệt đối với số liệu từ công cụ OS/runtime.

Nếu hiện `Metrics API not available` hoặc `error: Metrics API not available`, **không có nghĩa ứng dụng không dùng CPU/memory**. Cluster có thể thiếu Metrics Server, pipeline chưa sẵn sàng hoặc RBAC không cho xem. Không tự cài add-on vào cluster dùng chung khi chưa được phép.

### 4.2. Prometheus, cAdvisor, kubelet và nguồn quan sát khác

Khi cluster có hệ thống metric phù hợp, có thể phân tích theo **Pod, container, namespace, node, release** và lưu lịch sử. Một số truy vấn PromQL minh họa:

```promql
# CPU cores mà container nginx đang dùng trung bình trong 5 phút
rate(container_cpu_usage_seconds_total{
  namespace="compute-sizing-lab",
  container="nginx"
}[5m])
```

```promql
# Working set bytes của container nginx
container_memory_working_set_bytes{
  namespace="compute-sizing-lab",
  container="nginx"
}
```

```promql
# Giá trị working set cao nhất trong 1 giờ cho từng chuỗi metric
max_over_time(container_memory_working_set_bytes{
  namespace="compute-sizing-lab",
  container="nginx"
}[1h])
```

```promql
# Tỷ lệ kỳ CPU bị throttling, nếu metric cgroup này được thu thập
rate(container_cpu_cfs_throttled_periods_total{
  namespace="compute-sizing-lab",
  container="nginx"
}[5m])
/
rate(container_cpu_cfs_periods_total{
  namespace="compute-sizing-lab",
  container="nginx"
}[5m])
```

**Không phải mọi cluster đều có đúng những metric/label trên.** Phiên bản kubelet, cgroup v1/v2, CRI, pipeline scrape, cardinality và exporter có thể thay đổi tên/label hoặc khiến metric không có. Thích nghi truy vấn với hệ thống đo của bạn; khi chia cho 0 hoặc thiếu series phải xử lý dữ liệu rỗng. Một tỷ lệ throttled periods cao cần được đọc **cùng latency, CPU usage và nhu cầu thực**, không kết luận chỉ từ một con số.

### 4.3. Dùng log và Events để chẩn đoán giới hạn

```bash
kubectl -n compute-sizing-lab get pods -o wide
kubectl -n compute-sizing-lab describe deployment sizing-web
kubectl -n compute-sizing-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Trong `describe pod`, tìm requests/limits thực tế, scheduling events, `OOMKilled`, `Evicted` hoặc container đang restart. Metric CPU/memory trong vài phút gần đây không luôn giải thích một sự cố đã xảy ra từ hôm trước; cần log và hệ thống quan sát có retention phù hợp.

## 5. Thiết kế phép đo trước khi chọn requests và limits

Một chu trình đo có thể tổ chức theo bảy bước.

### Bước 1 — Chốt baseline và tiêu chí chấp nhận

Ghi lại:

- Image digest, Java/JVM/Node/Go runtime version và cấu hình GC/worker pool nếu có.
- Container CPU/memory requests/limits hiện tại, số replica và node loại nào.
- SLO mục tiêu, tải điển hình/tải đỉnh, lỗi và giới hạn downstream.
- Các yếu tố gây nhiễu: đồng thời rollout, CPU contention, cache cold, thiếu DB connection pool, throttling.

Không so sánh hai thí nghiệm nếu một lần dùng hai replica trên node rảnh còn lần kia một replica trên node quá tải mà không lưu sự khác biệt.

### Bước 2 — Xây đường tải gần thực tế

Phân phối request nên phản ánh **tỷ lệ endpoint và kích thước payload**, không chỉ gọi `GET /health` liên tục. Với batch, tạo volume dữ liệu và queue length giống chu kỳ làm việc thật. Tránh phát sinh transaction tính phí hoặc email thật khi stress test.

### Bước 3 — Thu thập theo từng Pod/container

Theo dõi CPU/memory mỗi container, số Pod Ready, restart/oom, throughput, latency, errors và dependency. Nếu Pod có sidecar/agent, đừng tính memory của app container rồi bỏ qua overhead và sidecar khi đánh giá Pod/node.

### Bước 4 — Tăng tải từng bước

Ví dụ:

```text
Nền / idle → 25% target → 50% → 75% → 100% target
                         → burst cao hơn target trong test được phép
```

Giữ mỗi mức tải đủ lâu để GC/cache, connection pool và hàng đợi ổn định. Stop test khi đạt ngưỡng bảo vệ (errors, latency, DB saturation, CPU/memory/node pressure) đã thống nhất. Không “thử đến khi production sập”.

### Bước 5 — Ghi cả đỉnh và thời gian hồi phục

Ghi **mức sử dụng CPU**, **throttling**, **memory peak**, **OOM**, **p95/p99 latency**, **queue backlog** và lúc tải quay về nền. Với memory, cần xét spike lúc khởi động hoặc khi xử lý payload lớn, không chỉ phân phối sau warm-up.

### Bước 6 — Thử cấu hình ứng viên

Đặt requests/limits ứng viên, triển khai bản thử nghiệm mới (đổi Pod template), đo lại **cùng workload** và so SLO. Không tăng request tùy ý chỉ vì usage thường xuyên gần request: CPU request không phải hard ceiling; cần xem latency, contention và HPA behavior.

### Bước 7 — Giám sát lại sau khi phát hành

Metric khác nhau khi có traffic thật, node placement khác hoặc release mới. Vì vậy chọn tài nguyên là **vòng lặp đo → quyết định → triển khai → xác nhận → điều chỉnh**, không phải một thao tác duy nhất.

## 6. Ước lượng CPU request từ dữ liệu đo

Giả sử một API stateless có hai replica chạy cùng loại node. Ở tải đại diện, mỗi container có số liệu minh họa:

| Chỉ số theo container | Quan sát giả định |
| --- | ---: |
| CPU median trong cửa sổ 1 phút | 90m |
| CPU p95 trong cửa sổ 1 phút | 180m |
| CPU p99 trong cửa sổ 1 phút | 350m |
| Đỉnh ngắn quan sát trong test | 470m |
| p95 latency ở target throughput | 110 ms |
| CPU throttling lúc tăng tải | Có xuất hiện khi limit thấp |

Một cấu hình **ứng viên để kiểm nghiệm**, không phải công thức bắt buộc:

```yaml
resources:
  requests:
    cpu: 250m
  limits:
    cpu: "1"
```

Lý do có thể thử `250m`: cao hơn CPU p95 theo cửa sổ một phút với phần dự phòng, nhưng chưa nhất thiết đặt request bằng mọi spike ngắn. Tuy nhiên cấu hình chỉ tốt nếu test chứng minh SLO vẫn đạt và có khả năng scale khi lưu lượng tăng.

**Phải tự hỏi:**

1. Nếu nhiều Pod bị schedule lên cùng node, CPU contention có làm p95/p99 latency xấu đi không?
2. HPA có sẵn không? Nếu dùng CPU utilization, request ảnh hưởng trực tiếp mẫu số.
3. Ứng dụng có latency-sensitive hoặc GC/JIT spike cần CPU burst không?
4. Có bị throttling theo CPU limit trước khi đạt throughput yêu cầu không?
5. Cluster có đủ CPU allocatable để chạy số replica tối thiểu cộng rollout surge?

Không có quy tắc “CPU request = CPU usage trung bình × 2” đúng trong mọi trường hợp. Có ứng dụng ưu tiên packing efficiency và scale-out, có ứng dụng yêu cầu latency rất ổn định ở mỗi Pod.

### 6.1. CPU request là ngân sách scheduler, không phải giới hạn cứng

Nếu container khai báo `requests.cpu: 250m` mà **không đặt CPU limit**, nó vẫn có thể dùng nhiều hơn 250m khi node còn CPU. Nếu có `limits.cpu: 1000m`, runtime có thể áp đặt giới hạn xấp xỉ 1 CPU theo chu kỳ CFS/cgroup; một ứng dụng nhiều thread vẫn bị throttle khi vượt budget.

Trong tình huống node tranh chấp CPU, request ảnh hưởng cách chia CPU tương đối; ứng dụng có request cao thường nhận tỷ trọng CPU lớn hơn khi cùng tranh tài nguyên, nhưng không được hứa một mức throughput chính xác.

### 6.2. Khi nào cân nhắc không đặt CPU limit?

Với workload nhạy latency, hạn chế CPU có thể làm chậm các đợt burst ngay cả khi node còn capacity. Một số tổ chức cho phép đặt **CPU request nhưng bỏ CPU limit**, đồng thời sử dụng quota, node isolation, monitoring và autoscaling.

Đây **không phải mặc định an toàn cho mọi môi trường**: cần xét chính sách ResourceQuota/LimitRange, khả năng noisy neighbor và phân phối tài nguyên node. Nên quyết định theo dữ liệu throttling và SLO thay vì khẳng định “luôn phải đặt limit” hoặc “luôn phải bỏ limit”.

## 7. Ước lượng memory request/limit và tránh OOMKilled

Giả sử một service xử lý batch trong container có kết quả đo minh họa:

| Chỉ số | Giá trị giả định |
| --- | ---: |
| Working set ổn định | 220–280Mi |
| Working set p95 | 310Mi |
| Đỉnh sau khởi động/lúc xử lý payload lớn | 360Mi |
| Thay đổi sau GC/giải phóng cache | Giảm về khoảng 250Mi |
| Bộ nhớ có thể tăng khi concurrent requests tăng | Có |

Một lựa chọn ban đầu cần thử nghiệm:

```yaml
resources:
  requests:
    memory: 384Mi
  limits:
    memory: 512Mi
```

`384Mi` cao hơn đỉnh quan sát `360Mi` một chút, còn limit `512Mi` cho thêm headroom. **Đây vẫn chưa phải bằng chứng đủ** nếu peak ở production lớn hơn, memory leak xuất hiện sau vài ngày hoặc cgroup memory usage khác working set.

### 7.1. Tại sao chọn memory khác CPU?

**CPU có thể chịu thiếu tạm thời bằng việc xử lý chậm; memory thiếu có thể khiến process bị kill.** Do đó sizing memory thường cần:

- Quan sát **đỉnh cao**, không chỉ median/p95.
- Đủ buffer cho biến động theo số request đang xử lý, payload size và cache.
- Xét runtime heap, thread stack, native allocations, memory-mapped files và page cache.
- Theo dõi xu hướng tăng theo uptime, kiểm tra memory leak.
- Đảm bảo request/limit phù hợp với khả năng cấp bộ nhớ của node và policy của namespace.

Với JVM, không suy ra “Java heap 400Mi nên memory limit 400Mi đủ”: heap chỉ là một phần cgroup memory, còn metaspace, JIT, direct buffers, thread stacks và native libraries. Cần cấu hình heap theo container memory budget, test khi GC xảy ra và đo RSS/working set thực.

### 7.2. `OOMKilled` khác `Evicted`

| Tình huống | Thường xảy ra ở đâu | Dấu hiệu |
| --- | --- | --- |
| Vượt memory limit của container | cgroup/runtime/kernel | `Last State: Terminated` với `Reason: OOMKilled` khi được báo về |
| Node thiếu bộ nhớ và kubelet cần reclaim | Node pressure/eviction manager | Pod có thể bị `Evicted`, Events phản ánh memory pressure |
| Process tự kết thúc do exception | Bên trong ứng dụng | Exit code/log của ứng dụng, không nhất thiết OOM |
| Container bị terminate vì rollout/liveness | Kubelet/controller lifecycle | Events, lastState; exit code riêng không đủ kết luận |

**Exit code 137 không đủ để kết luận OOMKilled**: nó có thể đại diện tiến trình bị SIGKILL vì các nguyên nhân khác. Đọc `Reason`, Events, memory metric và thông tin runtime để xác minh.

### 7.3. QoS class và rủi ro eviction

Trong mô hình container-level resources thông thường:

- **`Guaranteed`**: mọi container đều khai báo CPU/memory request và limit bằng nhau cho từng tài nguyên theo yêu cầu của Kubernetes.
- **`BestEffort`**: không có CPU/memory requests/limits phù hợp tiêu chí.
- **`Burstable`**: những trường hợp còn lại.

QoS ảnh hưởng cơ chế ưu tiên khi node thiếu bộ nhớ, nhưng **không phải lá chắn chống OOM** nếu container vượt memory limit. Trong các cluster hỗ trợ tính năng Pod-level resources mới, hãy kiểm tra quy tắc QoS và schema chính xác của phiên bản đang dùng.

Không đặt một memory limit cực thấp để ép ứng dụng có QoS “đẹp”. Ưu tiên đúng nhu cầu thực và cảnh báo OOM/eviction.

## 8. Scheduler xem requests, không xem “CPU đang rảnh” theo cách trực tiếp

Khi scheduler quyết định đặt Pod, nó dùng resource requests và các điều kiện khác để đánh giá node. Nó **không đơn giản nhìn `kubectl top node` rồi chọn node đang dùng CPU thấp nhất**.

Ví dụ minh họa một node:

| Khoản mục | CPU | Memory |
| --- | ---: | ---: |
| Node capacity | 4 CPU | 8Gi |
| Node allocatable (sau reserve) | 3900m | 7Gi |
| Requests của Pod đã được gán | 3400m | 6Gi |
| Ngân sách requests còn lại theo số học | 500m | 1Gi |

Một Pod mới `requests.cpu: 700m` sẽ không phù hợp về CPU request trên node này, **dù bảng theo dõi cho thấy mức CPU usage hiện tại chỉ 500m**. Ngược lại, một Pod request 100m có thể được schedule dù CPU usage thực của các Pod khác tăng đột ngột khi runtime.

### 8.1. Node allocatable khác capacity

`Capacity` là tài nguyên phần cứng/logical mà node công bố. `Allocatable` là phần dành cho Pod sau một số dự trữ/giới hạn của kubelet và hệ thống theo cấu hình. Khi tính capacity thực tế, còn phải xét:

- DaemonSet Pod chạy trên từng node, ví dụ log/monitoring/CNI/CSI.
- CPU/memory overhead của sidecar và Pod sandbox khi có tính.
- Requests của init container theo quy tắc tính hiệu lực riêng (không phải cứ cộng tất cả init containers như các app containers chạy đồng thời).
- Pod overhead qua RuntimeClass nếu áp dụng.
- Node affinity, taints, topology spread, anti-affinity, PV topology, pod-count limit và quota.
- `maxSurge`/`maxUnavailable` lúc Deployment rolling update; replica tạm thời có thể nhiều hơn steady state.

**Công thức cộng đơn giản** `2 replica × request mỗi container` chỉ là điểm khởi đầu. Với Pod nhiều container/init, cần xem chính tổng tài nguyên hiệu lực mà scheduler dùng.

### 8.2. Requests quá cao có giá phải trả

- Cluster scheduler báo `Insufficient cpu` / `Insufficient memory` và Pod Pending.
- Node autoscaler có thể phải thêm node, tăng chi phí dù CPU usage thực thấp.
- Rollout bị kẹt do không còn chỗ cho Pod surge.
- HPA dùng CPU utilization có thể bị ảnh hưởng khi request thay đổi.

Tuy nhiên **requests quá thấp** cũng không phải tối ưu: scheduler có thể nhồi nhiều Pod lên một node, gây tranh chấp CPU hoặc memory pressure khi tải tăng. Mục tiêu là **dự báo nhu cầu đúng với SLO và biến động**, không phải ép mọi Pod request sát mức idle.

## 9. HPA, VPA và ResourceQuota tương tác với sizing

### 9.1. HPA CPU utilization dùng request làm mẫu số

Với HPA dựa trên **CPU utilization**, tỷ lệ utilization thường được tính từ CPU usage so với CPU request của container/Pod được xét. Ví dụ:

```text
CPU usage đang đo = 200m
CPU request        = 250m
CPU utilization    = 80% của request

Nếu đổi CPU request thành 500m mà workload/usage không đổi:
CPU utilization    = 40% của request
```

Như vậy, đổi request có thể làm **HPA scale khác đi dù traffic giữ nguyên**. HPA còn áp dụng các chính sách tolerance, stabilization, tính toán replica và xử lý Pod chưa có metric/không Ready; không thể suy ra số replica thực tế chỉ bằng phép chia đơn lẻ.

**Trước khi tăng request để tránh Pending, hãy xem HPA** có đang dùng CPU utilization không và cân nhắc điều chỉnh mục tiêu/kiểm chứng scale behavior.

### 9.2. VPA gợi ý sizing từ lịch sử

**Vertical Pod Autoscaler (VPA)** khi được cài đặt/cấu hình có thể quan sát usage và khuyến nghị request cho container; tùy chế độ còn có thể chủ động thay request và yêu cầu tái tạo Pod hoặc dùng khả năng resize được cluster hỗ trợ.

VPA **không có sẵn trên mọi cluster** và phải được nhà quản trị cài đặt/cấp quyền phù hợp. Khuyến nghị dựa trên lịch sử có thể bỏ lỡ sự kiện hiếm, thay đổi traffic hoặc phụ thuộc SLO. Không biến một con số recommend thành “đúng tuyệt đối” mà không kiểm nghiệm.

Khi HPA dùng CPU/memory utilization và VPA tự chỉnh cùng loại request, hai vòng điều khiển có thể ảnh hưởng lẫn nhau. Cần thiết kế metric scaling phù hợp hoặc chỉ dùng VPA ở chế độ gợi ý để review trước; không bật auto-resize tùy tiện trên workload nhạy cảm.

### 9.3. LimitRange, ResourceQuota và policy namespace

- **LimitRange** có thể đặt default/min/max request/limit cho container/Pod trong namespace, làm manifest không ghi resources vẫn có giá trị thực tế được chèn.
- **ResourceQuota** giới hạn tổng requests/limits, object counts hoặc các nguồn tài nguyên khác trong namespace.
- Admission policy có thể từ chối workload không khai báo resources đúng quy định.

```bash
kubectl -n compute-sizing-lab get limitranges
kubectl -n compute-sizing-lab get resourcequotas
kubectl -n compute-sizing-lab describe resourcequota
```

`describe resourcequota` khi namespace không có ResourceQuota có thể chỉ trả thông tin không có resource; đó không phải lỗi sizing. **Luôn đọc resources của Pod thực đã được API lưu**, không chỉ manifest gốc, để phát hiện defaulting/mutation từ policy.

## 10. Thực hành an toàn: đo Deployment và chỉnh requests có kiểm soát

Lab này chỉ tạo một nginx Deployment 2 replica và Service trong namespace riêng, rồi quan sát requests, limits, scheduler và CPU/memory usage nếu cluster có Metrics Server. **Không tạo tải nặng, không cố tình OOM hoặc chiếm tài nguyên node.** Bài lab dạy quy trình quan sát; không đủ để sizing một ứng dụng production từ dữ liệu nginx rảnh.

**Điều kiện:** cluster học tập, `kubectl` đúng context, quyền tạo namespace/Deployment/Service/Pod và đọc Event/log, các node có thể kéo `nginx:stable-alpine`. Một số cluster áp dụng Pod Security Restricted sẽ chặn image chạy root/bind port 80; khi đó cần dùng image unprivileged/manifest phù hợp chính sách, không tắt bảo mật cluster.

### 10.1. Tạo namespace lab

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace compute-sizing-lab
kubectl auth can-i create deployments.apps -n compute-sizing-lab
kubectl auth can-i create services -n compute-sizing-lab
kubectl auth can-i list pods -n compute-sizing-lab
```

Nếu namespace đã tồn tại hoặc thuộc người khác, chọn một tên lab riêng được phép sử dụng và thay nhất quán trong lệnh. Không áp dụng resource test vào namespace production.

### 10.2. Lưu manifest `sizing-web.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sizing-web
  labels:
    app: sizing-web
spec:
  replicas: 2
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: sizing-web
  template:
    metadata:
      labels:
        app: sizing-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 192Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 15
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: sizing-web
spec:
  type: ClusterIP
  selector:
    app: sizing-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Ý nghĩa:**

1. Hai replica cho phép quan sát requests của hai Pod và cách Deployment controller duy trì số lượng.
2. Mỗi container khai báo `requests.cpu: 50m`, `requests.memory: 64Mi` để scheduler có ngân sách ban đầu; limits CPU/memory cao hơn requests.
3. `readinessProbe` kiểm tra nginx trả trang mặc định trước khi được coi Ready.
4. `livenessProbe` chỉ kiểm tra nginx còn phản hồi đơn giản; không dựa vào database ngoài.
5. `Service` dùng selector khớp nhãn Pod template; nó không tự tạo tải lên ứng dụng.

Các giá trị resources được chọn để minh họa cách đọc/đổi cấu hình, **không phải khuyến nghị cho mọi web server**. Image tag có thể thay đổi; production nên dùng digest đã kiểm duyệt.

### 10.3. Apply và quan sát Pod/Deployment

```bash
kubectl -n compute-sizing-lab apply --dry-run=server -f sizing-web.yaml
kubectl -n compute-sizing-lab apply -f sizing-web.yaml
kubectl -n compute-sizing-lab rollout status deployment/sizing-web --timeout=180s

kubectl -n compute-sizing-lab get deployment,replicaset,pods -o wide
kubectl -n compute-sizing-lab describe deployment sizing-web
kubectl -n compute-sizing-lab get pods -l app=sizing-web -o wide
```

Trong namespace mới và cluster còn tài nguyên, Deployment thường tạo một ReplicaSet và hai Pod. Nếu `rollout status` timeout, cần xem Events, scheduling, image pull và readiness trước khi phân tích sizing.

### 10.4. Xem resources thực đang có

```bash
# Request/limit trong Pod template Deployment
kubectl -n compute-sizing-lab get deployment sizing-web \
  -o jsonpath='{.spec.template.spec.containers[0].resources}{"\n"}'

# Từng Pod có thể chịu defaulting hoặc mutation của admission
kubectl -n compute-sizing-lab get pods -l app=sizing-web -o yaml

# Tổng requests và trạng thái phân bổ trên node (nếu có quyền)
kubectl describe nodes
```

Hãy chú ý `describe nodes` phần `Allocated resources` và `Allocatable`. Cần quyền đọc node; nếu bị `Forbidden`, dùng thông tin Pod/Deployment đã có, không tự yêu cầu đặc quyền cluster-admin để tiếp tục lab.

### 10.5. Đo usage tức thời nếu có Metrics Server

```bash
kubectl top nodes
kubectl -n compute-sizing-lab top pod -l app=sizing-web --containers
```

So sánh request/limit với usage quan sát. Ví dụ giả định:

```text
POD                            CONTAINER   CPU(cores)   MEMORY(bytes)
sizing-web-xxxxx-aaa           nginx       2m           8Mi
sizing-web-xxxxx-bbb           nginx       1m           9Mi
```

**Đây chỉ là kết quả minh họa nginx đang rảnh.** Nó không chứng minh CPU request 2m hoặc memory request 10Mi là đủ khi có traffic. Nếu `kubectl top` không có dữ liệu, không cài add-on ngoài quyền được giao; vẫn có thể học cách xem request/limit và Events.

### 10.6. Tạo một số request vô hại

Có thể mở đường truy cập cục bộ tới Service:

```bash
kubectl -n compute-sizing-lab port-forward service/sizing-web 8080:80
```

Trong **một terminal khác** (ví dụ Bash ở máy có `curl`), gửi số request giới hạn:

```bash
curl -fsS http://127.0.0.1:8080/ > /dev/null

# Chỉ 20 request, cách nhau 1 giây; không phải stress test
for i in $(seq 1 20); do
  curl -fsS http://127.0.0.1:8080/ > /dev/null
  sleep 1
done
```

Nếu máy dùng PowerShell thay vì Bash, cú pháp vòng lặp và chuyển hướng output cần tương ứng với shell đó. Dừng `port-forward` bằng Ctrl+C sau khi quan sát. Với lượng request nhỏ, CPU metric có thể vẫn thấp; đó là bình thường. **Đừng lấy 20 request này làm capacity benchmark.** Bài performance test thật cần công cụ sinh tải riêng, dữ liệu đại diện và ngưỡng dừng.

### 10.7. Thay CPU/memory requests và quan sát rollout

Trong namespace lab, cập nhật request ứng viên:

```bash
kubectl -n compute-sizing-lab set resources deployment/sizing-web \
  --containers=nginx \
  --requests=cpu=100m,memory=96Mi \
  --limits=cpu=500m,memory=192Mi

kubectl -n compute-sizing-lab rollout status deployment/sizing-web --timeout=180s
kubectl -n compute-sizing-lab rollout history deployment/sizing-web

kubectl -n compute-sizing-lab get deployment sizing-web \
  -o jsonpath='{.spec.template.spec.containers[0].resources}{"\n"}'
kubectl -n compute-sizing-lab get pods -l app=sizing-web -o wide
```

Thay `resources` trong Pod template làm template khác, Deployment triển khai Pod mới. **Tăng request không tự làm CPU usage tăng**: nếu không tăng tải, nginx có thể vẫn dùng 1–2m. Nhưng scheduler giờ xem yêu cầu `100m/96Mi` cho mỗi Pod mới, nên cluster cần nhiều ngân sách requests hơn.

Trong production, thực hiện thay đổi bằng GitOps/manifest được quản lý thay vì sửa tay khiến Git và cluster bị drift. Nếu rollout thất bại, xem Pod Events và cân nhắc rollback:

```bash
# Chỉ dùng khi cần rollback bản thay đổi trong lab
kubectl -n compute-sizing-lab rollout undo deployment/sizing-web
kubectl -n compute-sizing-lab rollout status deployment/sizing-web --timeout=180s
```

### 10.8. Dọn dẹp

```bash
kubectl -n compute-sizing-lab delete -f sizing-web.yaml
```

Chỉ xóa namespace nếu chính bạn đã tạo riêng và đã xác minh không chứa resource/dữ liệu người khác:

```bash
kubectl delete namespace compute-sizing-lab
```

## 11. Tính nhu cầu cho nhiều replica và rollout

Giả sử ứng dụng production cần **4 replica**, mỗi Pod chỉ có một container chính, với request ứng viên:

```yaml
requests:
  cpu: 250m
  memory: 384Mi
```

Tổng requests tối thiểu của riêng bốn container ứng dụng theo phép nhân:

```text
CPU:    4 × 250m = 1000m = 1 CPU
Memory: 4 × 384Mi = 1536Mi = 1.5Gi
```

Nếu chiến lược Deployment có `maxSurge: 1`, trong giai đoạn rollout có thể cần **một Pod mới thêm vào**, tương đương:

```text
CPU theo 5 container ứng dụng:    5 × 250m = 1250m
Memory theo 5 container ứng dụng: 5 × 384Mi = 1920Mi
```

Đây chỉ là tổng ứng dụng **trước** khi tính sidecar, init container, Pod overhead, DaemonSet, kube/system reserved, quota và ràng buộc topology. Nó không chứng minh một node có sẵn đúng lượng tài nguyên đó hoặc mọi Pod sẽ cùng nằm trên một node.

### 11.1. Peak tổng không phải lúc nào cũng bằng tổng các peak riêng

Nếu bốn replica nhận request tương đối độc lập, peak CPU của chúng có thể không xảy ra cùng thời điểm. Nhưng lúc khuyến mãi, cron/batch đồng loạt hoặc cold cache sau rollout, các peak có thể **tương quan mạnh**. Vì thế:

- Đo **tổng CPU/memory theo thời gian** bên cạnh phân phối per-Pod.
- Phân tích pod imbalance: một Pod giữ nhiều kết nối hơn, một partition worker nặng hơn.
- Test tình huống mất một replica/node để biết ba replica còn lại có giữ được SLO không.
- Không nhân p95 per-Pod một cách máy móc rồi coi đó là p95 tổng phân phối.

### 11.2. HPA, cluster autoscaler và thời gian scale

Tăng replica không tức thời: HPA cần metric, controller cần reconcile, scheduler cần node và kubelet cần khởi chạy Pod. Nếu cluster autoscaler phải thêm node, thời gian còn dài hơn. Ứng dụng có cache warm-up chậm cần tính **capacity dự phòng** để chịu tải trong lúc scale-out.

Autoscaler cũng có thể giúp tiết kiệm tài nguyên khi request đúng: nếu request bị đặt quá cao, số Pod bin-pack trên mỗi node giảm, làm chi phí tăng; nếu quá thấp, node dễ bị resource pressure khi tải tăng nhanh. Đây là cân bằng giữa **cost, latency, availability và rủi ro**.

## 12. Phân biệt các triệu chứng để tránh “chữa sai bệnh”

| Triệu chứng | Không nên kết luận vội | Cần xác minh |
| --- | --- | --- |
| CPU usage thấp nhưng p95 latency cao | “Không thiếu CPU nên không liên quan tài nguyên” | CPU throttling, run queue, I/O wait, DB pool, contention |
| CPU usage gần CPU request | “Container sắp bị kill” | CPU request không phải hard limit; xem actual limit, throttling và SLO |
| CPU usage chạm limit, latency tăng | “Cứ thêm replica là hết” | Throttling, per-request bottleneck, HPA, load balance |
| Memory working set thường dưới limit nhưng OOMKilled | “OOM không liên quan bộ nhớ” | Spike giữa hai lần đo, RSS/cache, heap/native memory, cgroup OOM |
| Pod Pending và `Insufficient cpu` | “Node đang dùng CPU quá cao” | Scheduler so request với allocatable và requests đã gán |
| Pod Evicted | “Container chắc chắn vượt memory limit” | Node-level memory/disk pressure, QoS, eviction Events |
| Job chạy chậm nhưng CPU thấp | “Tăng CPU request chắc chắn nhanh” | Network/IO/locks/downstream, queue backlog, concurrency |
| Thay request rồi HPA scale khác | “HPA bị lỗi” | CPU utilization denominator là request, stabilization và missing metrics |
| Thêm node nhưng Pod vẫn Pending | “Autoscaler không hoạt động” | Taints, affinity, quota, PVC topology, max node constraints |
| `kubectl top` không có số liệu | “Pod không tiêu thụ CPU” | Metrics Server/API/RBAC/telemetry chưa sẵn sàng |
| Pod OOM sau nâng image | “Chỉ cần tăng limit vô hạn” | Memory regression, GC/native leak, thay đổi payload/concurrency |
| CPU p95 ổn nhưng error rate tăng | “Tài nguyên đã đủ, lỗi không liên quan tải” | Throttling burst, dependency saturation, queue, downstream timeout |

### 12.1. Bộ lệnh gỡ lỗi theo tầng

```bash
kubectl config current-context
kubectl -n compute-sizing-lab get deployments,pods -o wide
kubectl -n compute-sizing-lab describe deployment sizing-web
kubectl -n compute-sizing-lab get events \
  --sort-by=.metadata.creationTimestamp

# Resources từ template và Pod thực
kubectl -n compute-sizing-lab get deployment sizing-web \
  -o jsonpath='{.spec.template.spec.containers[0].resources}{"\n"}'
kubectl -n compute-sizing-lab get pods -l app=sizing-web -o yaml

# Nếu Metrics Server có dữ liệu và người dùng có quyền:
kubectl -n compute-sizing-lab top pod -l app=sizing-web --containers
```

Với Pod cụ thể bị restart, lấy tên từ `get pods`:

```bash
# Thay TEN_POD bằng Pod thật
kubectl -n compute-sizing-lab describe pod TEN_POD
kubectl -n compute-sizing-lab logs TEN_POD -c nginx --previous
```

`--previous` chỉ có dữ liệu khi container trước đó đã tồn tại và runtime còn giữ log. Log không tự giải thích mọi OOM; ưu tiên `Last State`, Events và metric lịch sử.

### 12.2. Phân tích ba tình huống

**Tình huống A — CPU usage 120m, request 100m, limit 500m.** Việc usage cao hơn request không phải lỗi; container có thể sử dụng phần CPU rảnh. Cần xem contention, SLO, HPA và quota trước khi quyết định tăng request.

**Tình huống B — CPU request 2 CPU nhưng Pod luôn Pending trên cluster nhỏ.** Scheduler cần node đáp ứng effective request và các ràng buộc khác. Nếu bài test cho thấy ứng dụng chỉ cần 200m ở tải mục tiêu, request 2 CPU có thể quá cao; nhưng chỉ giảm request sau khi kiểm tra peak, OOM, burst và ảnh hưởng SLO. Không ép Pod chạy bằng cách xóa policy.

**Tình huống C — Memory request 256Mi, limit 300Mi; usage thường 230Mi nhưng cuối ngày OOMKilled.** Có thể có spike batch/JVM/native memory hoặc leak không được đo ở một ảnh chụp. Thu metric theo thời gian, tái hiện workload, đo peak và chọn limit đủ headroom; điều tra nguyên nhân memory tăng thay vì tăng limit vô hạn.

## 13. Quy trình đề xuất để ra quyết định tài nguyên

Một bản đánh giá resource nên ghi bằng chứng và quyết định:

| Mục | Ví dụ bản ghi |
| --- | --- |
| Workload/release | `checkout-api`, image digest và env staging tương đương prod |
| SLO | p95 latency và error budget được phê duyệt |
| Tải test | Steady, peak, burst, số request/s, số replica |
| Metric đo | CPU rate, throttling, memory peaks, OOM, queue, latency |
| Cấu hình trước | CPU/mem requests và limits theo từng container |
| Cấu hình đề xuất | Requests/limits ứng viên cùng lý do |
| Ảnh hưởng scheduler | Tổng requests, node allocatable, surge, quota |
| Autoscaling | HPA/VPA policy, tác động khi request đổi |
| Kiểm tra xác nhận | SLO đạt, không OOM/restart bất thường, rollout thành công |
| Kế hoạch phục hồi | Revert manifest, rollout undo hoặc bản release cũ |

### 13.1. Checklist review trước khi triển khai production

1. **Có tải đại diện:** không sizing từ Pod idle, một ảnh chụp metrics hoặc một máy laptop.
2. **Có dữ liệu phân phối:** CPU p50/p95/p99 và burst; memory peak/trend cùng runtime stats.
3. **Có dữ liệu SLO:** throughput, latency, errors, queue/backlog, dependency health.
4. **Phân biệt request với limit:** không nghĩ request là trần CPU hoặc memory limit chỉ là gợi ý.
5. **Xem QoS/eviction:** giới hạn memory, headroom, node pressure và OOM history.
6. **Tính cả Pod/cluster:** nhiều container, init, DaemonSet, quota, node allocatable và rollout surge.
7. **Phối hợp HPA/VPA:** điều chỉnh mẫu số utilization và xác nhận scale behavior.
8. **Theo dõi tài nguyên phi CPU/memory:** disk/ephemeral storage, network, volume IOPS, device.
9. **Triển khai kiểm soát:** thay Pod template qua GitOps/CI, theo dõi rollout, metric và rollback.
10. **Đặt lịch review lại:** sau release lớn, thay loại node, traffic tăng hoặc phát hiện throttling/OOM.
11. **Không vượt chính sách bảo mật:** không xóa ResourceQuota/LimitRange hoặc tạo tác vụ stress trên production để “lấy số”.
12. **Ghi rõ tính không chắc chắn:** số liệu mẫu, kỳ đo, peak hiếm và giới hạn phép test.

## 14. Câu hỏi tự kiểm tra

1. CPU request khác CPU usage và CPU limit ở những điểm nào? CPU usage có thể lớn hơn request không?
2. Tại sao scheduler có thể từ chối Pod yêu cầu `700m` dù `kubectl top node` cho thấy CPU usage đang thấp?
3. Tại sao memory request không đảm bảo container tránh `OOMKilled` khi vượt memory limit?
4. CPU `250m` tương ứng bao nhiêu phần của một CPU? `Mi` khác `M` như thế nào?
5. Để sizing cho một API, vì sao phép thử chỉ gọi `/health` không đủ?
6. Những metric nào giúp phân biệt CPU limit đang gây throttling với việc ứng dụng bị chậm do database?
7. Vì sao memory working set p95 không đủ để chọn limit cho ứng dụng có spike/GC hoặc batch lớn?
8. `OOMKilled` khác `Evicted` ở điều kiện gây lỗi và bằng chứng trong Kubernetes thế nào?
9. CPU utilization của HPA thay đổi ra sao nếu usage 200m giữ nguyên nhưng CPU request tăng từ 250m lên 500m?
10. VPA có sẵn trên mọi cluster không? Khi nào cần thận trọng kết hợp VPA với HPA?
11. Vì sao tăng requests có thể làm chi phí cluster tăng dù usage thực tế không đổi?
12. Với 4 replica, mỗi replica request `250m` CPU và `384Mi` RAM, hãy ước lượng tổng requests của container chính. Điều gì đổi khi rollout có `maxSurge: 1`?
13. Tại sao nâng CPU limit không bảo đảm latency được cải thiện nếu hệ thống bị nghẽn I/O hoặc downstream API?
14. Làm thế nào bảo đảm một thay đổi resources không gây regression về SLO khi production traffic khác staging?

**Gợi ý đáp án:** (1) Request là ngân sách scheduling/chia sẻ; usage là đo thực; limit là trần runtime, usage có thể vượt request. (2) Scheduler dùng requests so với allocatable và requests đã gán, không lấy usage tức thời làm capacity. (3) Vượt giới hạn memory có thể bị OOM dù request cao. (4) 0,25 CPU; Mi là nhị phân, M là thập phân. (5) Tải, payload, đường xử lý và dependency khác nhau. (6) CPU throttling, usage, latency, DB/queue wait. (7) Peak hiếm, native memory và memory trend có thể cao hơn p95. (8) OOM theo container/cgroup, eviction do node pressure; đọc Reason/Events. (9) Từ 80% xuống 40% của request. (10) Không; cần cài và phối hợp metric/policy để tránh vòng điều khiển. (11) Ít Pod được schedule mỗi node, autoscaler có thể tăng node. (12) 1000m CPU, 1536Mi RAM cho 4 container; 5 container có thể cần 1250m/1920Mi, trước overhead. (13) Bottleneck không nằm ở CPU. (14) Đo lại trên tải đại diện, rollout có kiểm soát, canary/metric và phương án rollback.

**Ghi nhớ:** **Không chọn CPU/memory requests và limits chỉ từ “mức dùng hiện tại”.** Hãy bắt đầu bằng **workload + SLO**, đo **CPU/throttling, memory peak/OOM và hiệu năng theo tải**, sau đó chọn **requests phục vụ scheduling, limits phù hợp runtime**, kiểm nghiệm ảnh hưởng đến **replica/HPA/node capacity/rollout** và tiếp tục quan sát sau khi phát hành. Sizing tốt là một **quy trình liên tục dựa trên dữ liệu**, không phải một bộ số cố định dùng cho mọi ứng dụng.
