# Nhận diện CPU bị hạn chế và tiến trình bị dừng do thiếu bộ nhớ

Trong module `DEVOPS_ORCHESTRATION_FUNDAMENTALS`, quản lý tài nguyên giúp workload chạy ổn định trong giới hạn của node và cluster. Hai hiện tượng thường gặp là CPU throttling khiến ứng dụng chạy chậm dù container vẫn sống, và OOM kill khiến tiến trình bị hệ điều hành kết thúc khi vượt giới hạn bộ nhớ. Cả hai đều liên quan tới tài nguyên container, nhưng cơ chế và dấu hiệu chẩn đoán khác nhau.

CPU request và limit ảnh hưởng tới lập lịch và mức CPU container có thể sử dụng. Memory request giúp scheduler chọn node và ảnh hưởng tới cách kubelet đánh giá Pod khi node thiếu bộ nhớ; memory limit giới hạn bộ nhớ của container. Khi chẩn đoán, cần phân biệt CPU bị giới hạn bởi cgroup, bộ nhớ vượt limit trong container và node bị thiếu bộ nhớ trên toàn máy.

## 1. Requests và limits có vai trò khác nhau

Kubernetes cho phép khai báo `requests` và `limits` cho từng container:

- **Request** là lượng tài nguyên được dùng để lập lịch Pod. Scheduler cộng requests của các Pod để đánh giá node có đủ capacity hay không. Trên Linux, CPU request còn được dùng để thiết lập trọng số CPU tương đối khi có cạnh tranh.
- **Limit** là mức sử dụng tối đa được áp dụng ở tầng thực thi. CPU limit được thực thi bằng cơ chế quota/throttling của cgroup; memory limit được thực thi bằng giới hạn bộ nhớ của cgroup và có thể dẫn tới OOM kill.

Ví dụ một API container cần tối thiểu khoảng nửa CPU và 512 MiB bộ nhớ để hoạt động ổn định, đồng thời được giới hạn ở một CPU và 1 GiB bộ nhớ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/inventory-api:1.8.0
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

Trong ví dụ, `500m` là nửa CPU logic; `1` là một CPU logic. Scheduler dùng request để quyết định Pod có thể được đặt lên node hay không. Container có thể dùng CPU cao hơn request khi còn capacity và limit cho phép. Ngược lại, khi cạnh tranh CPU, request ảnh hưởng tới trọng số tương đối giữa các container.

Nếu không khai báo CPU limit, container không bị giới hạn bởi quota CPU ở mức container theo cấu hình đó, nhưng vẫn chia sẻ CPU vật lý với workload khác và chịu giới hạn capacity của node. Nếu không khai báo memory limit, container không có giới hạn cgroup riêng từ PodSpec, nhưng vẫn có thể bị ảnh hưởng bởi giới hạn node hoặc các cơ chế quản lý khác. Bỏ limit không có nghĩa tài nguyên là vô hạn.

## 2. CPU throttling là gì?

CPU throttling xảy ra khi container đã dùng hết lượng CPU được cấp theo quota trong một chu kỳ. Trên Linux, kubelet và container runtime cấu hình cgroup để giới hạn thời gian CPU mà nhóm tiến trình được chạy trong một khoảng thời gian. Khi container tiêu thụ hết quota trước khi chu kỳ tiếp theo bắt đầu, các tiến trình trong cgroup bị tạm ngừng chạy CPU cho tới khi quota được làm mới.

Ví dụ, container có limit một CPU logic. Trong một khoảng đo, nó có thể sử dụng tối đa xấp xỉ một giây CPU cho mỗi giây thời gian thực, dù ứng dụng có nhiều thread sẵn sàng chạy. Nếu ứng dụng tạo nhiều thread và cố dùng hai CPU cùng lúc, nó có thể tiêu thụ quota của cả khoảng thời gian rất sớm rồi bị throttled trong phần còn lại của chu kỳ.

```mermaid
flowchart TD
    A[Ứng dụng có thread cần CPU] --> B[Cgroup kiểm tra CPU quota]
    B --> C{Còn quota trong chu kỳ?}
    C -->|Có| D[Tiến trình được chạy trên CPU]
    C -->|Không| E[Tiến trình bị throttled]
    D --> F[Tiếp tục tiêu thụ quota]
    F --> B
    E --> G[Chờ chu kỳ mới cấp quota]
    G --> B
```

CPU throttling thường làm tăng độ trễ và giảm throughput. Ứng dụng có thể vẫn báo `Running`, không bị restart và không có sự kiện OOM. Một endpoint có thể phản hồi chậm, readiness hoặc liveness probe có thể timeout nếu timeout quá ngắn so với mức throttling, từ đó gây ra restart gián tiếp.

CPU request không phải trần CPU. Nếu container có request `500m` và limit `2`, nó có thể dùng nhiều hơn nửa CPU khi node còn tài nguyên, tối đa theo limit. Nếu chỉ khai báo request mà không có limit, container có thể dùng CPU còn trống; khi có tranh chấp, trọng số CPU của nó dựa trên request tương đối với các container khác.

## 3. Nhận diện CPU bị hạn chế

Một số dấu hiệu thường gặp khi container bị throttled:

- CPU usage thường xuyên tiến sát CPU limit.
- Throughput giảm hoặc p95/p99 latency tăng khi tải đồng thời tăng.
- Số chu kỳ CPU bị throttled hoặc tổng thời gian throttling tăng.
- Container không nhất thiết restart và không nhất thiết có trạng thái lỗi trong `kubectl get pods`.
- Tăng CPU limit trong thử nghiệm có kiểm soát làm giảm throttling và cải thiện độ trễ.

`kubectl top` hiển thị mức sử dụng CPU trung bình trong cửa sổ đo, nhưng không trực tiếp cho biết container bị throttled bao lâu. Trong hệ thống có Prometheus/cAdvisor, có thể theo dõi các metric như `container_cpu_cfs_throttled_periods_total`, `container_cpu_cfs_periods_total` và `container_cpu_cfs_throttled_seconds_total`. Tên và khả năng có metric phụ thuộc cgroup version, kubelet, cAdvisor và cấu hình thu thập.

Ví dụ truy vấn tỷ lệ chu kỳ bị throttled trong Prometheus:

```promql
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total[5m])
)
/
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_periods_total[5m])
)
```

Tỷ lệ cao kéo dài là tín hiệu cần điều tra, nhưng phải đặt cạnh latency, throughput, CPU usage và limit. Throttling trong một số thời điểm không nhất thiết là lỗi; ứng dụng có thể đang sử dụng quota hiệu quả và vẫn đáp ứng SLO.

## 4. CPU request và limit nên được chọn thế nào?

CPU request nên phản ánh nhu cầu cơ bản mà ứng dụng cần để đạt hiệu năng mục tiêu dưới tải dự kiến. Nếu request quá thấp, scheduler có thể xếp quá nhiều workload lên một node; khi cạnh tranh CPU, container có trọng số thấp và có thể bị chậm. Nếu request quá cao, cluster có thể từ chối đặt Pod dù CPU thực tế đang nhàn rỗi.

CPU limit cần được chọn dựa trên hành vi tải và mức độ chấp nhận throttling. Limit quá thấp có thể bóp nghẹt ứng dụng khi có burst ngắn. Bỏ limit có thể giúp workload tận dụng CPU rảnh, nhưng cần kiểm soát tổng capacity, quota namespace và ảnh hưởng tới workload khác.

| Cấu hình | Hệ quả thường gặp |
|---|---|
| Request thấp, limit thấp | Pod dễ được lập lịch nhưng có thể bị throttled sớm; trọng số khi tranh chấp cũng thấp. |
| Request hợp lý, limit cao hơn | Có capacity cơ bản để lập lịch và khoảng headroom cho burst, trong giới hạn cluster. |
| Request cao, limit cao | Pod có thể khó được xếp lịch dù mức sử dụng thực tế không cao. |
| Request có, không có limit | Scheduler vẫn tính request; container có thể dùng CPU rảnh và không bị quota CPU riêng. |
| Không request, có limit | Kubernetes có thể mặc định request bằng limit nếu không có admission policy khác; cần kiểm tra PodSpec thực tế sau admission. |

Không nên tăng limit chỉ dựa trên một lần thấy CPU usage cao. Hãy kiểm tra throttling, số thread, độ trễ, CPU của node, các workload cùng node và hiệu quả xử lý của ứng dụng. Nếu code có vòng lặp tốn CPU hoặc thuật toán kém hiệu quả, tăng limit chỉ che khuất nguyên nhân.

## 5. Memory request và memory limit

Memory request tham gia quyết định scheduling. Scheduler cần bảo đảm tổng memory requests phù hợp với allocatable memory của node. Memory request cũng là một tín hiệu quan trọng khi kubelet lựa chọn Pod trong tình huống node bị thiếu bộ nhớ.

Memory limit giới hạn bộ nhớ container có thể sử dụng theo cgroup. Bộ nhớ có thể bao gồm heap, stack, native allocation, cache và các vùng nhớ khác thuộc nhóm tiến trình. Ứng dụng có thể vượt memory request mà vẫn chạy nếu chưa vượt limit và node còn khả năng đáp ứng.

Nếu container chạm memory limit, kernel có thể kích hoạt OOM handling trong cgroup và kết thúc một hoặc nhiều tiến trình thuộc container. Nếu tiến trình chính bị kết thúc, container sẽ dừng và kubelet ghi nhận trạng thái kết thúc như `OOMKilled`. Với Pod do Deployment quản lý, kubelet có thể restart container theo restart policy; Pod có thể vẫn tồn tại và tiếp tục ở trạng thái `Running` sau khi container khởi động lại.

Vì vậy, cần phân biệt:

- **Vượt request:** không tự động làm container bị kill. Pod có thể tiếp tục chạy, nhưng có thể bị xếp vào nhóm dễ bị eviction hơn khi node chịu áp lực.
- **Vượt memory limit:** có thể kích hoạt OOM kill trong cgroup và làm container kết thúc.
- **Node hết bộ nhớ:** kubelet có thể thực hiện node-pressure eviction để bảo vệ node, kể cả khi container chưa chạm memory limit riêng.

## 6. OOMKilled trong container khác với node-pressure eviction

Hai hiện tượng có thể trông giống nhau vì đều khiến workload ngừng hoạt động, nhưng nguyên nhân khác nhau.

| Hiện tượng | Phạm vi thiếu bộ nhớ | Thành phần chính | Dấu hiệu thường gặp |
|---|---|---|---|
| Container OOM kill | Container vượt memory limit của cgroup | Kernel OOM handling trong cgroup | Container `Last State: Terminated`, `Reason: OOMKilled`; container có thể restart. |
| Node-pressure eviction | Node thiếu memory khả dụng so với ngưỡng eviction | Kubelet | Pod có trạng thái `Failed`/`Evicted`, message hoặc Events nêu node memory pressure. |
| Tiến trình tự thoát do lỗi cấp phát | Có thể là logic ứng dụng hoặc thư viện | Ứng dụng/runtime | Exit code và log tùy ứng dụng; không nhất thiết có `OOMKilled`. |

OOM kill theo container thường xảy ra khi một container vượt memory limit riêng. Node-pressure eviction xảy ra khi kubelet phát hiện node vượt ngưỡng áp lực bộ nhớ và cần giải phóng tài nguyên. Khi eviction, kubelet lựa chọn Pod dựa trên nhiều yếu tố như việc mức sử dụng có vượt request hay không, priority và mức sử dụng tương đối so với request. QoS class có mối liên hệ với cách Pod được bảo vệ, nhưng không nên chỉ nhìn nhãn QoS để dự đoán chính xác Pod nào bị evict.

Node-pressure eviction là gián đoạn không tự nguyện và không bị PodDisruptionBudget ngăn chặn. Nếu Pod bị evict, controller có thể tạo Pod thay thế, nhưng Pod mới vẫn cần được scheduling lên node có đủ capacity.

## 7. QoS class và khả năng bị ảnh hưởng khi node thiếu bộ nhớ

Kubernetes gán QoS class cho Pod dựa trên requests và limits của các container:

- **Guaranteed:** mọi container có CPU và memory request/limit được khai báo, request bằng limit cho từng tài nguyên tương ứng và các giá trị đều hợp lệ, khác 0.
- **Burstable:** Pod có ít nhất một request hoặc limit nhưng không thỏa điều kiện Guaranteed.
- **BestEffort:** không container nào khai báo CPU hoặc memory request/limit.

Ví dụ cấu hình Guaranteed cho một container:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: latency-sensitive
spec:
  containers:
    - name: app
      image: ghcr.io/example/latency-sensitive:1.0.0
      resources:
        requests:
          cpu: "1"
          memory: 1Gi
        limits:
          cpu: "1"
          memory: 1Gi
```

Trong node-pressure eviction, kubelet ưu tiên bảo vệ workload theo thuật toán eviction; Pod đang dùng nhiều hơn request thường có rủi ro cao hơn. Priority của Pod và mức sử dụng tương đối với request cũng tham gia xếp hạng. QoS class giúp hiểu một phần cách Pod được phân loại, nhưng `Guaranteed` không phải cam kết Pod không bao giờ bị kết thúc, và `BestEffort` không có nghĩa Pod luôn bị xóa đầu tiên trong mọi tình huống.

Đối với container OOM kill, QoS class không ngăn kernel thực thi memory limit của chính container. Một Pod `Guaranteed` vẫn có thể OOMKilled nếu ứng dụng vượt memory limit được khai báo bằng request/limit bằng nhau.

## 8. Ví dụ: CPU throttling và OOM kill trong cùng một workload

Một API container có cấu hình:

```yaml
resources:
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    cpu: 500m
    memory: 512Mi
```

Khi tải tăng, ứng dụng cần 1 CPU để xử lý request nhưng chỉ có limit 500m. Cgroup throttles tiến trình khi quota đã hết; độ trễ tăng, nhưng container có thể vẫn `Running`. Nếu ứng dụng tiếp tục tăng heap và native memory tới 600 MiB, vượt limit 512 MiB, kernel có thể OOM kill tiến trình trong container. Khi đó trạng thái container có thể cho thấy `OOMKilled` và kubelet restart container theo chính sách.

Nếu cả node đồng thời thiếu bộ nhớ vì nhiều Pod khác nhau cùng tăng usage, kubelet có thể node-pressure evict một Pod. Đây là sự kiện ở cấp node, không chỉ là container vượt limit riêng. Sau eviction, Pod do Deployment quản lý có thể được tạo lại trên node khác nếu scheduler tìm được capacity.

## 9. Đọc trạng thái và sự kiện để xác định nguyên nhân

Không nên kết luận nguyên nhân chỉ từ mã thoát. Exit code 137 thường tương ứng với tiến trình bị `SIGKILL`, nhưng có thể xuất hiện do OOM killer hoặc do một tiến trình bị buộc dừng vì lý do khác. Cần kết hợp `Reason`, `Last State`, Events, log và trạng thái node.

```bash
# Xem Pod, số lần restart và node
kubectl get pods -A -o wide

# Xem trạng thái chi tiết, reason và Events của Pod
kubectl describe pod <pod-name>

# Xem log của lần chạy hiện tại
kubectl logs <pod-name> -c <container-name>

# Xem log lần chạy trước sau khi container restart
kubectl logs <pod-name> -c <container-name> --previous

# Xem mức dùng tài nguyên hiện tại nếu Metrics Server hoạt động
kubectl top pod <pod-name> --containers
kubectl top node <node-name>

# Kiểm tra trạng thái và điều kiện áp lực của node
kubectl describe node <node-name>

# Xem sự kiện gần đây trong namespace
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Khi kiểm tra `kubectl describe pod`, chú ý các trường `State`, `Last State`, `Reason`, `Exit Code`, `Restart Count` và phần Events. `Reason: OOMKilled` ở Last State là dấu hiệu mạnh cho thấy container bị OOM kill. Nếu Pod có `Status: Failed` và message `Evicted`, hãy kiểm tra node condition như `MemoryPressure`, message eviction và các Pod khác trên node.

## 10. Quan sát CPU throttling và bộ nhớ bằng metric

Metrics Server cung cấp số liệu CPU và memory usage cho `kubectl top`, hữu ích để quan sát mức sử dụng gần hiện tại. Tuy nhiên, `kubectl top` không thể hiện đầy đủ lịch sử, phân vị latency hay thời gian CPU bị throttled. Với môi trường cần chẩn đoán sâu, cần hệ thống metric và dashboard theo dõi container, node và ứng dụng.

Một số metric thường dùng trong Prometheus/cAdvisor, tùy phiên bản và cấu hình:

| Metric | Ý nghĩa |
|---|---|
| `container_cpu_usage_seconds_total` | Tổng thời gian CPU container đã sử dụng; dùng `rate()` để tính tốc độ sử dụng. |
| `container_cpu_cfs_throttled_periods_total` | Số chu kỳ CFS có throttling. |
| `container_cpu_cfs_periods_total` | Tổng số chu kỳ CFS được quan sát. |
| `container_cpu_cfs_throttled_seconds_total` | Tổng thời gian container bị throttled. |
| `container_memory_working_set_bytes` | Ước tính working set bộ nhớ container. |
| `container_memory_rss` | Resident set size theo cách thu thập của cAdvisor. |
| `kube_pod_container_resource_limits` | Limit tài nguyên container nếu kube-state-metrics được cấu hình. |
| `kube_pod_container_resource_requests` | Request tài nguyên container nếu kube-state-metrics được cấu hình. |

Để tìm nguyên nhân CPU throttling, đối chiếu tỷ lệ throttled periods với CPU usage, limit và latency. Để tìm nguy cơ OOM, theo dõi memory working set so với limit, tốc độ tăng bộ nhớ, số lần restart và sự kiện OOMKilled. Để phát hiện node pressure, quan sát `MemoryPressure`, available memory, eviction events và tổng mức sử dụng trên node.

Memory working set không phải lúc nào cũng bằng đúng lượng bộ nhớ kernel tính cho giới hạn cgroup. Cache, reclaimable memory và cách thu thập metric ảnh hưởng tới con số. Vì vậy, metric giúp nhận diện xu hướng; trạng thái cgroup, Events và log vẫn cần thiết khi điều tra một lần OOM cụ thể.

## 11. Quy trình chẩn đoán CPU throttling

Khi ứng dụng chậm nhưng container vẫn chạy, hãy kiểm tra theo trình tự:

1. Xác định thời điểm latency hoặc throughput bắt đầu xấu đi và workload/Pod liên quan.
2. Đọc CPU request và limit thực tế sau admission bằng `kubectl get pod -o yaml`.
3. So sánh CPU usage với limit trong cùng khoảng thời gian; kiểm tra throttled periods và throttled seconds nếu có metric.
4. Kiểm tra CPU pressure và mức cạnh tranh trên node, bao gồm workload khác có requests lớn hoặc burst.
5. Xem số thread, concurrency, garbage collection và profile ứng dụng để xác định mức CPU cần thiết.
6. Thử điều chỉnh request/limit trong môi trường kiểm soát, sau đó đo lại latency, throughput và mức sử dụng node.

Nếu throttling cao dù CPU usage trung bình không chạm limit, hãy xem metric theo cửa sổ ngắn và theo từng container. Một ứng dụng nhiều thread có thể dùng hết quota sớm trong chu kỳ rồi bị throttled, trong khi biểu đồ trung bình dài hơn không thể hiện rõ đỉnh sử dụng.

## 12. Quy trình chẩn đoán OOMKilled và node memory pressure

Khi container restart bất thường hoặc Pod bị Evicted, cần tách biệt lỗi cục bộ trong cgroup với áp lực bộ nhớ toàn node:

1. Kiểm tra `Last State` và `Reason`. `OOMKilled` thường chỉ ra OOM kill trong container; `Evicted` cho biết kubelet đã evict Pod.
2. Xem `kubectl logs --previous` để tìm dấu hiệu tăng heap, cache, buffer hoặc tải đột biến trước khi container dừng.
3. So sánh memory usage với request và limit; xem xu hướng theo thời gian thay vì chỉ đọc một mẫu sau khi restart.
4. Nếu Pod bị Evicted, kiểm tra node condition `MemoryPressure`, available memory, Events và các Pod khác trên node.
5. Xác định bộ nhớ tăng do heap, native allocation, memory leak, cache không giới hạn, tải tăng hay sidecar.
6. Chọn cách xử lý: sửa leak, giới hạn cache/concurrency, điều chỉnh request/limit, tăng capacity node hoặc phân bố workload.
7. Sau thay đổi, kiểm tra tỷ lệ restart, OOM events, memory headroom và hiệu năng dưới tải đại diện.

Tăng memory limit mà không xem xét node capacity có thể chuyển OOM cục bộ thành node pressure. Nếu mọi replica cùng có memory limit cao hơn nhiều so với capacity thực tế, một đợt tải tăng đồng thời có thể khiến kubelet evict nhiều Pod hoặc làm node không ổn định.

## 13. Thiết kế requests và limits theo hành vi ứng dụng

Để chọn cấu hình phù hợp, hãy dùng dữ liệu đo tải thực tế:

- CPU request nên phản ánh mức CPU cơ bản cần cho hiệu năng mục tiêu và được kiểm chứng khi nhiều Pod cùng chạy trên node.
- CPU limit nên cho phép burst cần thiết nhưng vẫn bảo vệ workload khác; theo dõi throttling thay vì chỉ nhìn usage trung bình.
- Memory request nên dựa trên nhu cầu bộ nhớ ổn định và giúp scheduler phân bố workload hợp lý.
- Memory limit cần có headroom cho peak, native memory, cache và biến động tải; tránh đặt sát working set bình thường.
- Giới hạn cache và concurrency ở tầng ứng dụng để bộ nhớ không tăng vô hạn theo số request.
- Đánh giá cả sidecar và init container vì chúng cũng tiêu thụ tài nguyên và ảnh hưởng tới Pod resource accounting.

Requests quá thấp có thể làm scheduler xếp quá nhiều Pod lên node và tăng nguy cơ eviction khi thiếu bộ nhớ. Requests quá cao có thể làm giảm khả năng tận dụng cluster. Limits quá thấp gây throttling hoặc OOM; limits quá cao có thể khiến một workload tiêu thụ phần lớn tài nguyên node khi tải tăng. Cấu hình tốt cần cân bằng giữa hiệu năng, độ bền và mức sử dụng cluster.

## 14. Những điểm cần nắm vững

- CPU request ảnh hưởng tới scheduling và trọng số tương đối khi tranh chấp; CPU limit tạo quota có thể gây throttling.
- CPU throttling làm chậm tiến trình nhưng không tự nó đồng nghĩa container bị OOM hoặc restart.
- Memory request hỗ trợ scheduling và là tín hiệu quan trọng khi kubelet xếp hạng Pod trong node-pressure eviction.
- Memory limit được thực thi ở cgroup; vượt limit có thể kích hoạt OOM kill và container được báo `OOMKilled`.
- Node-pressure eviction do kubelet xảy ra khi node thiếu tài nguyên khả dụng; nó khác OOM kill trong cgroup và không được PDB ngăn chặn.
- QoS class được xác định từ requests/limits; nó giúp phân loại Pod nhưng không bảo đảm Pod `Guaranteed` không bao giờ bị OOM hoặc eviction.
- Exit code 137 chỉ là dấu hiệu tiến trình bị SIGKILL; cần kiểm tra `Reason`, Events, log và trạng thái node.
- `kubectl top` cho biết usage gần hiện tại nhưng không thay thế metric throttling, lịch sử memory và log ứng dụng.
- Tăng limit cần đi cùng capacity planning, đo lường peak và kiểm tra ảnh hưởng tới các workload khác trên node.

Khi phân biệt được CPU throttling, container OOM kill và node-pressure eviction, người vận hành có thể xác định đúng lớp gây sự cố, chọn request/limit phù hợp và duy trì hiệu năng workload mà không làm mất ổn định node.
