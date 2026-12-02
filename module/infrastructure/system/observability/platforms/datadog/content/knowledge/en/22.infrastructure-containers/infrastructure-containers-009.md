# Phân biệt tài nguyên host, container và ứng dụng

Một ứng dụng chậm không nhất thiết vì host hết CPU. Một container gần chạm memory limit không nhất thiết có heap leak. Một host còn nhiều RAM cũng không bảo đảm container được phép dùng thêm bộ nhớ.

Để đọc đúng dữ liệu trong Datadog, cần xác định mỗi phép đo thuộc đối tượng nào, ranh giới tài nguyên nào, đơn vị nào và khoảng thời gian nào. Bài học dùng các ví dụ Linux và Kubernetes để giải thích ba lớp host, container và ứng dụng; các nguyên tắc đối chiếu cũng áp dụng khi triển khai theo mô hình khác.

## 1. Ba lớp trả lời ba nhóm câu hỏi

| Lớp | Đối tượng được quan sát | Câu hỏi chính |
|---|---|---|
| Host hoặc node | Máy vật lý hoặc máy ảo và hệ điều hành | Toàn máy có áp lực tài nguyên không? |
| Container | Nhóm tiến trình trong ranh giới runtime/cgroup | Workload được cấp gì, đang dùng gì, có bị giới hạn không? |
| Ứng dụng | Runtime, mã nghiệp vụ và hành vi dịch vụ | Công việc nào tiêu tốn tài nguyên hoặc gây chậm/lỗi? |

Ba lớp liên quan với nhau nhưng không đồng nghĩa.

Ví dụ một node có 8 CPU logic và 32 GiB RAM. Nó chạy nhiều pod checkout, một proxy, log forwarder, kubelet và Agent. Một pod checkout có container app và sidecar. App chạy JVM với heap, threads, connection pools và code nghiệp vụ.

```mermaid
flowchart TD
    H[Host hoặc node] --> C1[Container app]
    H --> C2[Container sidecar]
    H --> C3[Container workload khác]
    H --> O[Tiến trình hệ thống và Agent]
    C1 --> P[Process ứng dụng]
    P --> R[Runtime: heap, GC, threads]
    P --> B[Nghiệp vụ: requests, jobs, queues]
```

Sơ đồ mô tả một trường hợp triển khai, không phải quan hệ một-một bắt buộc. Một container có thể chạy nhiều process; một service có thể trải trên nhiều container và host; nhiều service có thể cùng nằm trên một host.

### Một thói quen đọc số liệu

Trước khi nói “CPU là 90%”, hãy hoàn thành câu:

> CPU của đối tượng nào, 90% so với mẫu số nào, trong khoảng thời gian nào, được tổng hợp từ những chuỗi nào?

Câu hỏi tương tự áp dụng cho memory, disk, network và mọi metric tài nguyên khác.

## 2. Tài nguyên host là năng lực dùng chung

Host metrics bao quát hoạt động hệ điều hành: CPU, memory, disk, I/O, network, swap và các trạng thái liên quan.

Datadog System Check cung cấp những metric như `system.cpu.user`, `system.cpu.system`, `system.cpu.idle`, `system.cpu.num_cores` và các metric memory. Trên Linux, `system.mem.usable` sử dụng MemAvailable khi có. [Datadog System Check](https://docs.datadoghq.com/integrations/system/).

| Nhóm | Ý nghĩa khi điều tra | Điều chưa biết chỉ từ metric host |
|---|---|---|
| CPU | Mức bận và các loại thời gian CPU | Container/hàm nào đóng góp |
| Memory | RAM dùng, khả dụng, cache, swap | Heap hoặc native allocation của app |
| Disk/I/O | Dung lượng, hàng đợi, độ trễ thiết bị | Request nào tạo I/O |
| Network | Lưu lượng, lỗi theo phạm vi thu thập | Dependency nào làm request chậm |
| Load/pressure | Công việc chờ hoặc áp lực tương ứng | Nguyên nhân mã nguồn cụ thể |

### Host CPU không chỉ là tổng app chính

Ngoài container ứng dụng, host còn thực hiện công việc của kernel, runtime, network, filesystem và các daemon. Vì vậy:

```text
Host CPU bận
  có thể đến từ ứng dụng
  hoặc workload khác
  hoặc công việc hệ thống
  hoặc sự kết hợp của chúng.
```

Nếu checkout chậm trên một node, hãy xem cả các workload khác trên node đó. Một tác vụ backup có thể gây cạnh tranh mà dashboard chỉ lọc service checkout không thể hiện.

### “Free memory thấp” cần được giải thích

Hệ điều hành có thể dùng RAM cho cache. Free thấp chưa đủ kết luận host thiếu bộ nhớ; cần xem available/usable và dấu hiệu áp lực phù hợp.

Ngược lại, available nhìn có vẻ đủ tại một thời điểm chưa chứng minh không có spike ngắn hoặc sự cố trước đó. Đọc đồ thị theo thời gian, không chỉ giá trị cuối.

## 3. Container là ranh giới cấp phát và kiểm soát

Container metrics thường đến từ runtime, cgroups hoặc các nguồn Kubernetes. Chúng mô tả tài nguyên trong phạm vi container, không phải toàn host.

Trên Linux, cgroups tổ chức tiến trình theo cây và cho phép accounting/điều khiển tài nguyên. Một số thống kê của cgroup bao gồm cả nhóm con; phạm vi đó phải được tính khi tổng hợp. [Linux cgroup v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html).

Một container có thể:

- Được giới hạn CPU thấp hơn năng lực host.
- Có memory limit riêng.
- Chạy nhiều process hoặc threads.
- Dùng filesystem, volume và network theo cấu hình runtime.
- Restart và tạo một vòng đời mới.
- Chia sẻ một số tài nguyên với container khác theo mô hình triển khai.

Do đó, “host còn tài nguyên” và “container còn headroom” là hai câu cần kiểm tra riêng.

### Pod không tự đồng nghĩa với container app

Pod có thể gồm app, proxy và helper. Tổng tài nguyên pod có thể tăng vì sidecar trong khi runtime app gần như không đổi.

Khi xem một số tổng, xác định nó thuộc:

1. Container app.
2. Một sidecar.
3. Toàn pod.
4. Toàn workload qua nhiều pod.
5. Node đang chạy workload.

Không dùng số toàn pod để kết luận app process đã tăng cùng lượng đó nếu chưa xem từng container.

## 4. Ứng dụng có nhiều tài nguyên bên trong runtime

Ứng dụng vừa tiêu thụ tài nguyên hệ điều hành, vừa quản lý các pool và giới hạn riêng.

| Thành phần ứng dụng | Ví dụ dấu hiệu | Tín hiệu cần thêm |
|---|---|---|
| Heap | Bộ nhớ object tăng, GC thay đổi | Runtime metrics, allocation/heap analysis |
| Threads hoặc concurrency | Thread pool đầy, nhiều công việc chờ | Threads, queue, profile |
| Connection pool | Chờ lấy connection | Pool metrics, traces, logs |
| Event loop | Tác vụ bị trễ | Event-loop/runtime metrics phù hợp |
| Cache | Hit ratio và kích thước thay đổi | Cache metrics cùng footprint |
| Hàng đợi nghiệp vụ | Backlog tăng | Queue depth, throughput, age |
| Mã nghiệp vụ | Một thao tác tốn CPU | Profile hoặc custom instrumentation |

Datadog runtime metrics cung cấp dữ liệu về memory, GC và parallelization tùy ngôn ngữ/cấu hình. Với Java, `jvm.heap_memory` là heap used, khác heap committed hoặc heap max. [Runtime metrics](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/).

### Giới hạn ứng dụng có thể thấp hơn giới hạn container

Một API có connection pool tối đa 20 trong khi container còn CPU và RAM. Khi các request giữ connection lâu, request mới có thể chờ dù tài nguyên hạ tầng không cao.

Tăng CPU không trực tiếp giải quyết điều kiện chờ pool nếu nguyên nhân là truy vấn lâu hoặc connection không được trả về.

Tương tự, một luồng xử lý đơn có thể bận hết một CPU trong khi host nhiều lõi còn rảnh. Muốn hiểu giới hạn đó cần xem mô hình concurrency và profile, không chỉ host utilization.

## 5. Đọc requests và limits trong Kubernetes

Trong Kubernetes, requests tham gia quyết định scheduling; usage có thể vượt request khi điều kiện cho phép. Limits là ranh giới khác: CPU thường được thực thi bằng throttling, còn memory có thể dẫn đến OOM kill khi có áp lực và vượt giới hạn. [Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

Ví dụ cấu hình một container:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

Ví dụ này minh họa ngữ nghĩa, không phải mức cấp phát khuyến nghị.

| Giá trị | Cách hiểu |
|---|---|
| CPU request 500m | Request tương đương 0,5 CPU |
| CPU limit 1 | Giới hạn tương đương 1 CPU theo cấu hình |
| Memory request 512Mi | Giá trị dùng trong quyết định cấp chỗ/scheduling |
| Memory limit 1Gi | Ranh giới bộ nhớ cần đối chiếu ở runtime |

Usage vượt request không tự là lỗi. Container sử dụng 700m CPU với request 500m và limit 1 CPU có thể hoàn toàn hợp lệ.

Không xem request là mức tiêu thụ thực tế hoặc một máy đo tài nguyên đã được dùng. Không xem limit là lượng tài nguyên mà workload luôn nhận được tức thì.

### Capacity, allocatable và requests khác nhau

Node capacity mô tả năng lực máy. Allocatable là phần có thể cấp cho pod sau các phần dành cho hệ thống theo cấu hình. Requests là nhu cầu khai báo của workload.

Một pod có thể Pending do không đủ chỗ theo requests dù biểu đồ usage hiện tại còn thấp. Đây là quyết định scheduling, không mâu thuẫn với số đo sử dụng tức thời.

Khi cluster có pod-level resource configuration hoặc cơ chế cấp phát mới, đối chiếu phiên bản và cấu hình thực tế. Không luôn lấy tổng limits của các container rồi coi đó là mọi ranh giới có hiệu lực.

## 6. CPU: một lượng dùng, nhiều tỷ lệ đúng

Giả sử một container checkout có:

```text
Host: 8 CPU logic
CPU request: 0,5 CPU
CPU limit: 1 CPU
CPU usage quan sát: 0,9 CPU
```

Cùng lượng 0,9 CPU tạo ra ba tỷ lệ:

| Mẫu số | Phép tính | Kết quả | Ý nghĩa |
|---|---:|---:|---|
| Toàn host | 0,9 / 8 × 100 | 11,25% | Đóng góp tương đối so với 8 CPU |
| Request | 0,9 / 0,5 × 100 | 180% | Usage so với nhu cầu khai báo |
| Limit | 0,9 / 1 × 100 | 90% | Usage so với giới hạn container |

Ba tỷ lệ đều có thể đúng. Chúng trả lời những câu hỏi khác nhau.

180% request không có nghĩa container đã vi phạm CPU limit. 11,25% host cũng không có nghĩa container còn được phép dùng gần 7 CPU nữa.

### Chuyển đơn vị trước khi chia

Datadog có các metric CPU dùng đơn vị khác nhau. Ví dụ `container.cpu.usage` và `container.cpu.limit` được mô tả bằng nanocore; `kubernetes.cpu.limits` dùng core, còn `kubernetes.cpu.usage.total` dùng nanocore. [Container metrics](https://docs.datadoghq.com/integrations/container/), [Kubernetes data collected](https://docs.datadoghq.com/containers/kubernetes/data_collected/).

```text
1 core = 1.000 millicore = 1.000.000.000 nanocore
900.000.000 nanocore = 900 millicore = 0,9 core
```

Không chia 900.000.000 nanocore cho limit 1 core rồi gắn ký hiệu phần trăm. Phải đưa về cùng đơn vị.

Tên có chữ `total` không chứng minh đó là counter tích lũy cần lấy rate. Đọc metric type và mô tả trong Metrics Catalog/tài liệu của nguồn.

### Ví dụ công thức trong dashboard

Nếu hai metric có cùng container identity và cùng đơn vị:

```text
a = avg:container.cpu.usage{env:staging,service:checkout} by {container_id}
b = avg:container.cpu.limit{env:staging,service:checkout} by {container_id}

CPU usage theo core: a / 1000000000
CPU usage so với limit (%): 100 * a / b
```

Đây là mẫu minh họa query và formula. Chỉ dùng tags/grouping thực tế tồn tại trên cả hai nguồn, và xác nhận mỗi group tương ứng đúng container.

Nếu limit thiếu, bằng 0, biểu diễn không giới hạn hoặc không có ý nghĩa theo runtime, tỷ lệ phải được xử lý là không xác định theo chính sách dashboard. Không tự coi đó là 0% sử dụng.

## 7. CPU throttling và host contention là hai cơ chế khác nhau

### Container bị giới hạn

Host có thể còn CPU nhưng container đã dùng hết quota trong một số khoảng. Nhiều threads chạy song song có thể tiêu ngân sách nhanh, sau đó phải chờ.

Usage trung bình theo một cửa sổ dài có thể thấp hơn limit nhưng vẫn có throttling ở các khoảng ngắn. Vì vậy xem cả limit, usage, dữ liệu throttling và latency.

Ví dụ giả định:

```text
Tải đến theo burst.
Container có limit 1 CPU.
Một số khoảng ngắn dùng hết quota.
Sau burst có khoảng nghỉ.
Trung bình một phút chỉ là 0,6 CPU.
```

Không thể dùng trung bình 0,6 để kết luận chưa từng chạm ranh giới.

### Host chịu cạnh tranh

Một container không chạm quota vẫn có thể chậm khi host có nhiều công việc cạnh tranh CPU hoặc có áp lực khác.

| Dấu hiệu | Hướng kiểm chứng |
|---|---|
| Throttling tăng, host tương đối rảnh | Giới hạn container và burst |
| Nhiều container cùng chậm trên một node | Áp lực dùng chung của node |
| Chỉ một process tăng CPU | Hành vi workload hoặc mã cụ thể |
| Một CPU bận, toàn host chưa cao | Giới hạn song song hoặc luồng nóng |
| CPU thấp nhưng request chậm | Chờ I/O, lock, pool hoặc dependency |

Mỗi dòng là một giả thuyết cần đối chiếu, không phải chẩn đoán chắc chắn.

### Vì sao hai họ metric CPU không khớp hoàn toàn?

Datadog giải thích `kubernetes.cpu.*` và `container.cpu.*` có thể khác vì nguồn và timestamp tính toán khác nhau. Trước khi kết luận Agent sai, đối chiếu source, interval, tags và aggregation. [Discrepancies in Kubernetes CPU usage metrics](https://docs.datadoghq.com/containers/faq/cpu-usage-metrics/).

Không cộng hai họ metric nếu chúng đang mô tả cùng mức sử dụng của cùng container. Đó có thể là hai phép quan sát của một đối tượng, không phải hai lượng CPU độc lập.

## 8. Memory: các lớp lồng nhau không được cộng tùy ý

Ví dụ một thời điểm quan sát:

```text
Host: 32 GiB RAM, usable 10 GiB
Container app: usage 900 MiB, limit 1.024 MiB
Process app: RSS 780 MiB
JVM: heap used 420 MiB, heap max 768 MiB
```

Không cộng 900 + 780 + 420 để nói ứng dụng dùng 2.100 MiB. Đây là các đại lượng có phạm vi chồng lấn.

| Đại lượng | Vai trò |
|---|---|
| Host usable | Bối cảnh bộ nhớ toàn máy |
| Container usage | Accounting trong phạm vi container/cgroup |
| Process RSS | Phần resident theo cách hệ điều hành đo |
| Heap used | Object heap đang được runtime sử dụng |
| Heap max | Giới hạn heap theo cấu hình/runtime |
| Memory limit | Giới hạn ranh giới container có hiệu lực |

### Heap chưa đầy, container vẫn có thể thiếu bộ nhớ

Ngoài heap, process còn có threads/stack, code, vùng native, direct buffers và thành phần khác. Accounting container còn có thể bao gồm các khoản như page cache hoặc tài nguyên kernel theo hệ điều hành/cgroup.

Tài liệu cgroup v2 mô tả memory accounting cho user memory, page cache, cấu trúc kernel và socket buffers. Vì vậy container memory không phải tên khác của heap. [cgroup v2 memory accounting](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html#memory).

Nếu heap max gần bằng memory limit, phần ngoài heap có thể thiếu headroom. Nhưng cũng không dùng một tỷ lệ heap/limit cố định cho mọi runtime và workload. Cần đo footprint cùng tải, startup, concurrency và các hành vi quan trọng.

### RSS, usage và working set

Datadog có các trường riêng như `container.memory.usage`, `container.memory.rss`, `container.memory.working_set` và `container.memory.cache`. Chúng không thể thay thế nhau chỉ vì cùng đơn vị byte. [Container memory metrics](https://docs.datadoghq.com/integrations/container/).

Working set không tự chứng minh “tất cả đều là bộ nhớ không thể thu hồi”; cache không tự chứng minh “bỏ được ngay không ảnh hưởng”. Đọc định nghĩa theo nguồn đo và đối chiếu áp lực thực tế.

Đừng lấy RSS trừ heap used rồi gọi phần chênh lệch là số native memory chính xác. Hai phép đo có semantics và thời điểm khác nhau; dùng runtime/native memory tooling phù hợp để phân tích sâu.

## 9. OOM, runtime exception và eviction cần phân biệt

Ba hiện tượng có thể tạo triệu chứng “ứng dụng dừng” nhưng thuộc các lớp khác nhau:

| Hiện tượng | Lớp cần điều tra | Bằng chứng nên tìm |
|---|---|---|
| Runtime hết heap hoặc vùng được quản lý | Ứng dụng/runtime | Exception, GC, heap và cấu hình |
| Container/process bị OOM kill | Hệ điều hành/cgroup | Termination reason, memory events, usage/limit |
| Pod bị eviction do node pressure | Node/Kubernetes | Pod events, node conditions, áp lực tài nguyên |

Kubelet có thể thực hiện node-pressure eviction khi tài nguyên như memory, disk hoặc inode chịu áp lực. Đây không đồng nghĩa mọi trường hợp đều do container vượt memory limit riêng. [Node-pressure eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/).

Trong ví dụ container limit 1 GiB, host còn 10 GiB usable không loại trừ OOM trong ranh giới container. Ngược lại, container chưa chạm limit vẫn có thể chịu ảnh hưởng khi node thiếu tài nguyên.

### Đọc dữ liệu trước vòng đời mới

Sau restart, process có thể dùng rất ít RAM và heap trông bình thường. Xem khoảng trước restart và vòng đời cũ.

Ghi lại container identity, start time, restart count và version. Đừng ghép dữ liệu của process cũ với process mới rồi coi là một chuỗi liên tục.

Một mã thoát đơn lẻ chưa đủ để chốt nguyên nhân. Kết hợp trạng thái, events, logs và metric liên quan.

## 10. Disk và network cũng có nhiều phạm vi

### Disk

Cần phân biệt:

- Dung lượng filesystem trên host.
- Writable layer của container.
- Ephemeral storage của pod/workload.
- Persistent volume hoặc volume từ hệ thống lưu trữ khác.
- I/O do process hoặc container tạo.
- Latency của thiết bị hoặc dịch vụ lưu trữ.

Một container ghi file có thể làm đầy filesystem dùng chung, ảnh hưởng workload khác. Một volume có dung lượng trống vẫn có thể có I/O latency cao.

Không cộng metric usage ở các mount trùng cùng thiết bị rồi kết luận tổng đĩa đã dùng gấp đôi. Đối chiếu mount, device, volume và scope.

### Network

Một request ứng dụng có thể đi qua process app, sidecar/proxy, network stack và thiết bị của host. Traffic quan sát ở các lớp có thể chồng lấn.

Tổng byte gửi ở host không trực tiếp cho biết số byte của một API endpoint. Độ trễ network thấp cũng chưa chứng minh dependency xử lý nhanh.

| Câu hỏi | Tín hiệu ưu tiên |
|---|---|
| Host có quá tải thiết bị hoặc đường truyền không? | Host/network metrics |
| Container nào tạo traffic? | Container/network attribution |
| Dependency nào làm request chậm? | Trace và network telemetry phù hợp |
| Ứng dụng đang chờ pool hay I/O? | Runtime/pool metrics và traces |
| File/volume nào đầy? | Filesystem/volume metrics cùng workload metadata |

Cùng cách đọc CPU và memory, trước hết xác định đối tượng, đơn vị và nguồn thu thập.

## 11. Tags nối các lớp, nhưng không tự đồng nhất phạm vi

Datadog Unified Service Tagging dùng `env`, `service` và `version` để liên kết telemetry. Các tags này giúp lọc và so sánh dữ liệu giữa metrics, logs và traces. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Bộ định danh điều tra có thể gồm:

| Mục đích | Metadata phù hợp |
|---|---|
| Dịch vụ logic | env, service, version |
| Vị trí workload | cluster, namespace, node |
| Instance triển khai | pod/container identity |
| Vòng đời process | PID đi cùng host/container và start time |
| Request cụ thể | trace ID/span ID khi có |
| Tài nguyên lưu trữ | device, mount, volume |

Có tag `service:checkout` trên một metric không tự chứng minh metric đó chỉ đo CPU của request checkout. Nó còn phụ thuộc nguồn và cách gắn tag.

Ví dụ một host chạy nhiều service. Nếu toàn host metrics được gắn service theo một cấu hình chung, query service có thể trả số host tổng. Phải đọc metric scope trước khi dùng tag để quy trách nhiệm.

### Kiểm tra join giữa usage và limit

Để tính tỷ lệ theo container, usage và limit phải ghép cùng đối tượng. Nếu usage group theo container nhưng limit group theo deployment, formula có thể chia một instance cho tổng limits của cả nhóm.

Chuẩn hóa grouping và xác nhận số group trước khi đặt monitor.

Không mặc định hostname của VM, Kubernetes node name và tên hiển thị trên một công cụ khác luôn giống hệt nhau. Dùng metadata mapping thực tế để tránh liên kết nhầm.

## 12. Aggregation có thể che hoặc tạo ra vấn đề

### Tổng và trung bình trả lời khác nhau

Giả sử trước scale-out có 4 replicas, mỗi replica dùng 0,5 CPU. Sau scale-out có 8 replicas, mỗi replica vẫn dùng 0,5 CPU.

| Thời điểm | Replicas | CPU mỗi replica | Tổng CPU |
|---|---:|---:|---:|
| Trước | 4 | 0,5 | 2 CPU |
| Sau | 8 | 0,5 | 4 CPU |

Tổng tăng gấp đôi không chứng minh mỗi instance kém hiệu quả. Cần so thêm throughput, latency và công việc mỗi instance thực hiện.

Ngược lại, trung bình thấp có thể che một container nóng. Xem phân bố hoặc từng instance khi mục tiêu là tìm outlier.

### Tỷ lệ toàn nhóm và tỷ lệ từng container

Hai container có:

| Container | Usage | Limit | Usage/limit |
|---|---:|---:|---:|
| A | 0,9 CPU | 1 CPU | 90% |
| B | 0,1 CPU | 3 CPU | 3,33% |

```text
Tỷ lệ tổng usage / tổng limit
  = 1 / 4 = 25%

Trung bình hai tỷ lệ
  = (90% + 3,33%) / 2
  ≈ 46,67%
```

Hai số có ý nghĩa khác nhau. Cả hai đều có thể che việc A gần limit nếu chỉ nhìn một giá trị chung.

### Không cộng các phần chồng lấn

Các lỗi tổng hợp thường gặp:

- Cộng host memory với container memory trên cùng host.
- Cộng container memory với RSS của process bên trong.
- Cộng hai họ metric CPU đo cùng container.
- Cộng metrics ở cgroup cha và cgroup con có tính bao hàm.
- Trộn dữ liệu workload cũ và mới trong rollout mà không xét số lượng.

Trước khi sum, xác nhận các chuỗi là những phần độc lập của tổng cần đo.

## 13. Độ phân giải và dữ liệu thiếu ảnh hưởng kết luận

Một lần restart do spike bộ nhớ có thể xảy ra giữa hai lần lấy mẫu. Biểu đồ không hiển thị đúng đỉnh không có nghĩa đỉnh chưa từng tồn tại.

Một metric không có dữ liệu cũng không có nghĩa tài nguyên bằng 0. Các nguyên nhân cần phân biệt:

| Khả năng | Cách kiểm tra |
|---|---|
| Workload kết thúc hoặc restart | Vòng đời và events |
| Collector/Agent lỗi | Status, check health, lỗi gửi |
| Filter loại dữ liệu | Chính sách collection hiệu lực |
| Metric không hỗ trợ trên môi trường | OS, runtime và phiên bản |
| Tag đổi sau rollout | Grouping và metadata mới |
| Khoảng thời gian không đúng | Timestamp và múi giờ |
| Độ trễ pipeline | Dữ liệu mới sau khoảng chờ hợp lý |

Khi so hai lớp, giữ cùng cửa sổ thời gian và hiểu rollup. Một đỉnh CPU 2 giây không thể so như cùng phép đo với trung bình 5 phút.

Nếu cần xác định xu hướng sau deploy, dùng khoảng đủ đại diện cho warm-up và tải thực tế. Nếu cần điều tra spike ngắn, ưu tiên bằng chứng có độ phân giải và vòng đời phù hợp.

## 14. Kết nối tài nguyên với trải nghiệm dịch vụ

Tài nguyên là đầu vào và giới hạn vận hành. Sức khỏe ứng dụng còn cần đo bằng công việc thực hiện và kết quả.

| Tín hiệu tài nguyên | Cần đối chiếu với |
|---|---|
| CPU tăng | Throughput, latency, queue, errors |
| Memory tăng | Tải, concurrency, process age, GC, restart |
| I/O tăng | Batch, truy vấn, latency lưu trữ |
| Network tăng | Request volume, payload size, dependency |
| Threads tăng | Workload, pool, thời gian chờ |
| Replica count tăng | Throughput mỗi replica và tổng footprint |

Một worker CPU cao có thể đang hoàn thành batch hiệu quả. Một API CPU thấp có thể đang chờ database rất lâu.

Trace View cho phép xem đường đi và thời gian của request, cùng ngữ cảnh liên quan khi có dữ liệu. Độ dài span phản ánh thời gian thao tác trong trace; nó không phải trực tiếp là CPU time của process. [Datadog Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

Ví dụ request mất 2 giây có thể dành phần lớn để chờ I/O. Không suy “2 giây latency” thành “2 CPU-giây”.

### Dùng ba loại bằng chứng

1. Triệu chứng dịch vụ: điều gì chậm hoặc lỗi?
2. Ranh giới tài nguyên: chỗ nào bị giới hạn hoặc áp lực?
3. Cơ chế ứng dụng: công việc hoặc chờ đợi nào giải thích triệu chứng?

Có đủ ba lớp sẽ giúp chọn hành động tốt hơn so với chỉ thấy một đường vượt ngưỡng.

## 15. Quy trình điều tra theo cùng workload

### Bước 1: cố định đối tượng và thời gian

Ghi service, environment, version, pod/container, node và khoảng sự cố. Xác định workload có scale hoặc restart trong khoảng không.

### Bước 2: đọc sức khỏe ứng dụng

Xem latency, errors, throughput và queue. Chọn request hoặc tác vụ tiêu biểu để điều tra.

### Bước 3: kiểm tra container

So usage với giới hạn hiệu lực, xem throttling, memory, restart và sidecar. Tách app container khỏi tổng pod khi cần.

### Bước 4: kiểm tra host

Xem các workload lân cận, CPU/memory pressure, disk và network. Xác định sự cố là cục bộ một node hay rộng hơn.

### Bước 5: kiểm tra runtime/mã

Dùng process metrics, runtime metrics, traces, logs hoặc profiles để hiểu đoạn công việc và chờ đợi.

### Bước 6: đề xuất thay đổi có phép đo lại

Ví dụ:

| Giả thuyết | Phép kiểm chứng |
|---|---|
| CPU limit quá thấp so với burst | So throttling/latency khi thử cấu hình có kiểm soát |
| Một hàm tốn CPU | Profile dưới tải đại diện |
| Native memory tăng | Đối chiếu RSS, heap và công cụ native phù hợp |
| Sidecar gây áp lực | Tách usage từng container và hành vi sidecar |
| Node có cạnh tranh | So node bị ảnh hưởng với node đối chứng |
| Connection pool đầy | Pool wait, traces và số công việc đồng thời |

Không thay đồng thời replica count, heap, CPU limit và thread pool rồi cố suy ra yếu tố nào giải quyết sự cố.

## 16. Case study: host rảnh nhưng checkout tăng latency

Dữ liệu bài tập:

```text
Host: 8 CPU
Container checkout:
  request = 0,5 CPU
  limit = 1 CPU
  usage = 0,9 CPU trung bình trong khoảng quan sát

Host utilization:
  chưa cao

Ứng dụng:
  p95 tăng lúc tải đến theo burst
  throttling tăng trong cùng khoảng
  heap và RSS tương đối ổn định
```

### Cách đọc đúng

Usage checkout chỉ tương đương 11,25% năng lực 8 CPU của host, nhưng đã bằng 90% CPU limit của container. Host rảnh không loại trừ việc container bị ràng buộc bởi quota.

Đây là giả thuyết phù hợp với dữ liệu, chưa đủ để chốt rằng chỉ tăng limit là giải pháp cuối cùng.

### Kiểm chứng tiếp

- Xem profile có công việc CPU ngoài dự kiến không.
- Kiểm tra workload có burst và concurrency như giả định không.
- Thử một thay đổi cấu hình ở canary, giữ tải đối chiếu.
- Đo p95, throttling, throughput và tổng CPU sau thay đổi.
- Đánh giá năng lực node trước khi mở rộng cấu hình cho mọi replica.

Nếu latency cải thiện mà tổng CPU/throughput phù hợp, giả thuyết được củng cố. Nếu throttling giảm nhưng latency vẫn cao, tiếp tục xem dependency hoặc giới hạn trong ứng dụng.

### Một hành động thiếu căn cứ

Tăng số threads chỉ vì host còn CPU có thể làm container tiêu quota nhanh hơn và chờ nhiều hơn. Quyết định cần dựa trên ranh giới thực sự của workload.

## 17. Case study: heap còn trống nhưng container restart

Dữ liệu bài tập:

```text
Container memory limit: 1 GiB
Heap max: 768 MiB
Heap used gần thời điểm sự cố: khoảng 420 MiB
Process RSS và container memory tăng theo tải
Có termination reason cần đối chiếu với OOM
Host còn nhiều memory usable
```

### Cách đặt câu hỏi

- Bộ nhớ ngoài heap có tăng không?
- Số threads, buffers hoặc công việc đồng thời có thay đổi?
- Có memory-backed volume hoặc cache liên quan không?
- Số liệu cuối trước restart có bỏ lỡ spike không?
- Giới hạn hiệu lực có đúng với manifest dự kiến không?
- Sự cố thuộc container limit hay node pressure?

Không kết luận “heap chưa đầy nên không thể OOM”. Cũng không kết luận “RSS trừ heap chính là leak native”.

### Đánh giá phương án

Tăng memory limit có thể giảm nguy cơ trước mắt nếu nguyên nhân phù hợp, nhưng cần đánh giá node headroom và tổng số replicas. Giảm heap có thể tạo thêm khoảng cho phần khác nhưng cũng tăng áp lực GC. Sửa nguồn tăng allocation hoặc concurrency có thể là phương án dài hạn.

Mỗi lựa chọn cần kịch bản thử, dữ liệu đối chiếu và điều kiện rollback.

## 18. Thiết kế dashboard phân biệt ba lớp

Một dashboard điều tra nên có filter chung nhưng giữ nhãn scope rõ:

| Vùng | Nội dung gợi ý |
|---|---|
| Dịch vụ | Throughput, errors, latency, queue |
| Runtime/process | Heap, GC, threads, process CPU/RSS |
| Container | CPU usage/limit, throttling, memory usage/limit, restart |
| Pod/workload | Replicas, rollout, phân bố instance |
| Host/node | CPU, memory usable, I/O, network, pressure |
| Thay đổi | Deploy, restart, scale và cấu hình liên quan |

Đặt tiêu đề nói rõ đơn vị và mẫu số:

```text
Container CPU — core
Container CPU — % limit
Container memory — MiB
JVM heap used/max — MiB
Host usable memory — GiB
Checkout p95 latency — ms
```

Tránh tiêu đề chỉ là “CPU %” hoặc “Memory” nếu dashboard trộn nhiều lớp.

Dùng cùng time range khi so sánh, nhưng không ép mọi đồ thị dùng cùng aggregation nếu điều đó làm mất ý nghĩa. Ghi chú phép tổng hợp quan trọng và cách xử lý missing data.

Không cần đưa mọi container ID lên metric dài hạn nếu mục tiêu chỉ là theo dõi xu hướng service. Giữ dimensions phù hợp câu hỏi để quản lý cardinality, đồng thời có đường drill-down khi cần điều tra instance.

## 19. Bài tập vận dụng

Bạn nhận cảnh báo checkout tăng độ trễ. Dashboard có:

- Host CPU 25%.
- Container app CPU 800 triệu nanocore.
- Container CPU limit 1 tỷ nanocore.
- CPU request 400m.
- Container memory 850 MiB, limit 1 GiB.
- Heap used 350 MiB, heap max 700 MiB.
- Proxy sidecar có CPU tăng.
- Không có thông tin vòng đời container trong ảnh chụp.

Hãy thực hiện:

1. Đổi CPU usage sang core và millicore.
2. Tính usage so với request và limit.
3. Giải thích vì sao host CPU 25% chưa đủ kết luận app còn headroom.
4. Nêu vì sao không cộng container memory với heap used.
5. Chọn dữ liệu cần để phân biệt app, proxy và node contention.
6. Chọn dữ liệu cần để kiểm tra OOM, restart và spike bị bỏ lỡ.
7. Thiết kế ba giả thuyết cùng phép kiểm chứng.
8. Đề xuất một thay đổi canary và tiêu chí đánh giá.
9. Thiết kế một dashboard có nhãn scope, đơn vị và grouping rõ.

Kết quả tính CPU là 0,8 core, tương đương 800m, bằng 200% request và 80% limit. Các tỷ lệ này cần được gắn đúng ý nghĩa, không dùng thay thế nhau.

Một kết luận vận hành tốt nêu rõ tài nguyên ở lớp nào đang chịu áp lực, workload nào bị ảnh hưởng, bằng chứng ứng dụng nào giải thích ảnh hưởng và phần nào vẫn cần kiểm chứng.