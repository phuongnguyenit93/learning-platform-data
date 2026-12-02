# Đánh giá chia sẻ tài nguyên và rủi ro cam kết vượt năng lực

Một cluster Kubernetes thường chạy nhiều workload trên cùng nhóm node. Các Pod cùng chia sẻ CPU, bộ nhớ, lưu trữ tạm, thiết bị và băng thông của hạ tầng. Để quyết định có thể đặt thêm Pod hay không, scheduler dựa trên lượng tài nguyên workload khai báo yêu cầu và phần tài nguyên allocatable của từng node. Khi container chạy, runtime và kernel tiếp tục kiểm soát việc sử dụng theo request, limit và tình trạng thực tế của node.

Rủi ro xuất hiện khi tổng tài nguyên mà workload có thể sử dụng vượt quá năng lực vật lý hoặc phần năng lực an toàn của node. Với CPU, việc cho phép tổng limit lớn hơn allocatable có thể tận dụng phần CPU nhàn rỗi, nhưng khi nhiều container cùng tăng tải, chúng sẽ cạnh tranh và có thể bị throttling. Với memory, overcommit nguy hiểm hơn vì bộ nhớ không thể được chia sẻ bằng cách giảm tốc độ xử lý; khi nhu cầu thực tế vượt phần node có thể cung cấp, container có thể bị OOMKilled hoặc Pod bị evict do node pressure.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần đánh giá đồng thời request, limit, usage, QoS, quota, autoscaling và headroom để quyết định cluster có thể nhận thêm workload mà vẫn duy trì độ ổn định hay không.

## 1. Tài nguyên được chia sẻ ở những lớp nào?

Khi nhiều Pod chạy trên cùng node, chúng chia sẻ nhiều loại tài nguyên:

- **CPU:** thời gian xử lý của các core. Container có thể cạnh tranh CPU khi nhiều workload cùng bận.
- **Memory:** RAM vật lý và bộ nhớ được kernel quản lý. Container cần đủ memory cho heap, cache, buffer và tiến trình con.
- **Ephemeral storage:** dung lượng đĩa cục bộ dùng cho writable layer, log container và emptyDir.
- **Thiết bị chuyên dụng:** GPU hoặc tài nguyên mở rộng do device plugin công bố. Một số thiết bị được cấp theo đơn vị nguyên.
- **I/O lưu trữ:** các Pod có thể cùng truy cập một thiết bị hoặc hệ thống lưu trữ từ xa và tranh chấp IOPS, throughput, latency.
- **Network:** các Pod cùng chia sẻ năng lực NIC, đường mạng, CNI và các dịch vụ mạng.

Kubernetes có mô hình request/limit chuẩn cho CPU, memory và ephemeral storage. Extended resources như GPU có thể được khai báo và lập lịch theo số lượng do node công bố. Tuy nhiên, băng thông mạng và IOPS của storage không có một bộ request/limit dùng chung trong API core giống CPU/memory; việc quản lý các giới hạn này thường phụ thuộc CNI, CSI, storage backend hoặc công cụ của nhà cung cấp.

~~~mermaid
flowchart TD
    N["Node allocatable và năng lực thực tế"] --> C["CPU"]
    N --> M["Memory"]
    N --> E["Ephemeral storage"]
    N --> X["GPU / extended resources"]
    N --> I["Storage I/O và network"]
    C --> P1["Pod A"]
    C --> P2["Pod B"]
    M --> P1
    M --> P2
    E --> P1
    E --> P2
    I --> P1
    I --> P2
~~~

Một node có thể còn CPU nhưng thiếu memory, hoặc còn CPU và memory nhưng hết ephemeral storage. Vì vậy, đánh giá năng lực không thể dựa trên một chỉ số duy nhất.

## 2. Phân biệt request, limit và usage

Ba loại số liệu này trả lời ba câu hỏi khác nhau:

| Số liệu | Ý nghĩa | Vai trò trong quản lý tài nguyên |
|---|---|---|
| **Request** | Mức tài nguyên workload khai báo cần để được lập lịch. | Scheduler dùng để tính khả năng nhận Pod; request CPU còn ảnh hưởng đến phân chia CPU khi tranh chấp. |
| **Limit** | Mức sử dụng tối đa được cấu hình cho container đối với tài nguyên hỗ trợ limit. | Runtime/kernel thực thi giới hạn khi container chạy. |
| **Actual usage** | Lượng tài nguyên container hoặc node đang sử dụng tại thời điểm đo. | Dùng để theo dõi tải, hiệu năng và phát hiện áp lực tài nguyên. |

Ví dụ một container khai báo:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "2"
    memory: "2Gi"
~~~

Scheduler tính Pod theo request 500m CPU và 512Mi memory cho container này, cộng với request của các container khác và Pod overhead theo quy tắc tương ứng. Khi chạy, container có thể dùng CPU cao hơn 500m nếu node còn năng lực, nhưng không vượt CPU limit 2 CPU theo cơ chế throttling. Memory có thể tăng trên 512Mi đến giới hạn 2Gi; nếu chạm giới hạn, tiến trình có thể bị kernel OOM kill.

Request không phải phần CPU hoặc RAM vật lý được tách riêng và dành độc quyền. Limit cũng không phải dự báo usage. Một workload có request thấp nhưng limit cao có thể chạy tốt khi cluster nhàn rỗi, rồi gây tranh chấp khi nhiều workload cùng tăng tải.

### 2.1. Ba tỷ lệ cần theo dõi

Có thể dùng ba tỷ lệ để đánh giá một node hoặc nhóm node. Các tỷ lệ này là công cụ phân tích, không phải ngưỡng mặc định bắt buộc của Kubernetes.

**Tỷ lệ request commitment:**

\[
\text{Request ratio} =
\frac{\sum \text{effective requests}}{\text{allocatable}}
\times 100\%
\]

Tỷ lệ này cho biết bao nhiêu phần allocatable đã được workload đăng ký qua request. Scheduler thường không nhận thêm Pod nếu request mới làm vượt năng lực phù hợp trên node.

**Tỷ lệ limit overcommit:**

\[
\text{Limit ratio} =
\frac{\sum \text{effective limits}}{\text{allocatable}}
\times 100\%
\]

Tỷ lệ này cho biết tổng trần sử dụng được khai báo có lớn hơn năng lực node hay không. Với Pod thông thường, có thể cộng limits của các container chạy đồng thời; Pod có init container hoặc restartable init container cần dùng effective limits theo quy tắc tính tài nguyên của Kubernetes. Nếu container không có limit cho tài nguyên đang xét, container đó không có trần per-container được khai báo và tỷ lệ limit không thể được xem là một tổng hữu hạn đầy đủ. CPU limit ratio trên 100% có thể là lựa chọn chủ ý. Memory limit ratio cao làm tăng rủi ro nếu nhiều workload cùng tiến gần limit.

**Tỷ lệ usage:**

\[
\text{Usage ratio} =
\frac{\text{actual usage}}{\text{allocatable}}
\times 100\%
\]

Tỷ lệ usage phản ánh tình trạng tại thời điểm đo. Nó có thể thay đổi nhanh theo tải và không cho biết node còn bao nhiêu ngân sách request để scheduler đặt Pod mới.

Không nên thay thế một tỷ lệ bằng tỷ lệ khác. Node có usage thấp nhưng request ratio cao vẫn có thể không nhận được Pod mới. Ngược lại, request ratio thấp nhưng usage cao có thể cho thấy workload đang dùng vượt request hoặc node có tiến trình hệ thống tiêu thụ nhiều tài nguyên.

## 3. Overcommit CPU: tận dụng tốt nhưng phải chấp nhận cạnh tranh

CPU là tài nguyên có thể chia sẻ theo thời gian. Nếu một container không dùng hết phần CPU có thể chạy, workload khác có thể sử dụng phần năng lực còn lại. Vì vậy, tổng CPU limits lớn hơn CPU allocatable là một cách overcommit thường gặp.

Ví dụ node có 8 CPU allocatable:

- Tổng CPU requests của các Pod: 6 CPU.
- Tổng CPU limits: 12 CPU.
- Tổng CPU usage hiện tại: 4 CPU.

Request ratio là 75%, limit ratio là 150%, usage ratio là 50%. Node vẫn có thể chạy các workload này vì scheduler kiểm tra requests, không yêu cầu tổng CPU limits phải nhỏ hơn allocatable.

Nếu tất cả container cùng tăng tải, chúng sẽ cạnh tranh 8 CPU. Container có CPU limit có thể bị throttling khi chạm quota. Container không có limit có thể sử dụng phần CPU còn lại tùy cơ chế chia sẻ và tải trên node. CPU request tham gia xác định trọng số tương đối khi có tranh chấp, nhưng không bảo đảm container luôn nhận đúng lượng CPU request như một core vật lý riêng.

### 3.1. Khi nào CPU overcommit gây vấn đề?

- CPU usage của nhiều Pod cùng tăng vào giờ cao điểm.
- Container có CPU limit quá thấp nên bị throttling dù node vẫn còn CPU.
- Workload latency-sensitive chạy chung node với batch job có tải CPU đột biến.
- Request khai báo thấp hơn nhu cầu thực tế, khiến scheduler đặt quá nhiều workload.
- Node chạy nhiều DaemonSet hoặc tiến trình hệ thống ngoài phần dự trù.

CPU overcommit có thể làm tăng latency, giảm throughput và kéo dài thời gian xử lý. Nó không nhất thiết khiến Pod bị dừng ngay, nhưng có thể khiến SLO bị vi phạm.

### 3.2. Cách giảm rủi ro CPU

- Đo CPU usage ở cả giờ bình thường và đỉnh tải.
- Đặt request phản ánh nhu cầu đại diện, không hạ request chỉ để tăng mật độ Pod.
- Chọn CPU limit dựa trên đặc tính ứng dụng và mục tiêu latency; cân nhắc không đặt limit cho một số workload khi chính sách cluster cho phép.
- Tách batch workload và dịch vụ latency-sensitive nếu chúng gây nhiễu lẫn nhau.
- Theo dõi CPU throttling cùng latency và queue depth.
- Duy trì headroom để node xử lý burst và sự cố mất node.

## 4. Overcommit memory: rủi ro OOM và node pressure

Memory khác CPU vì container không thể được “chạy chậm hơn” để giải phóng bộ nhớ đã cấp. Khi memory usage tăng, kernel phải giữ các trang bộ nhớ cần thiết hoặc thu hồi một số vùng có thể thu hồi. Nếu áp lực tiếp tục tăng, container có thể vượt memory limit hoặc node có thể rơi vào MemoryPressure.

Giả sử node có 32Gi memory allocatable, tổng requests là 24Gi nhưng tổng limits là 48Gi. Request ratio là 75%, limit ratio là 150%. Cấu hình này có thể hoạt động khi usage thực tế thấp, nhưng nếu nhiều container cùng tăng gần limit, tổng nhu cầu có thể vượt RAM mà node có.

Hai tình huống cần phân biệt:

1. **Container vượt memory limit:** kernel có thể OOM kill tiến trình trong cgroup của container. Kubernetes thường hiển thị reason là OOMKilled và container có thể restart theo restartPolicy.
2. **Node thiếu memory:** kubelet nhận biết MemoryPressure và có thể evict Pod để bảo vệ node. Nếu áp lực quá nhanh, kernel OOM killer cũng có thể can thiệp trước khi kubelet kịp xử lý.

Memory request không giới hạn lượng RAM container có thể dùng. Nó là cơ sở scheduler tính chỗ đặt và là mốc quan trọng trong đánh giá áp lực tài nguyên. Nếu workload thường xuyên dùng gấp nhiều lần request, cluster có thể bị overcommit trên thực tế dù request ratio nhìn vẫn an toàn.

### 4.1. Vì sao memory overcommit khó dự báo?

- Heap của ứng dụng tăng theo số request hoặc kích thước dữ liệu.
- Cache có thể tự mở rộng theo thời gian.
- Garbage collection không giải phóng ngay mọi vùng memory cho hệ điều hành.
- Native memory, thread stack, buffer và thư viện ngoài heap có thể không nằm trong phép đo heap mà đội ứng dụng thường xem.
- Một đợt traffic spike có thể làm nhiều replica tăng memory cùng lúc.
- Sidecar, agent và init container cũng tiêu thụ memory.
- Page cache và tiến trình hệ thống làm node có ít bộ nhớ thực tế hơn số mà ứng dụng nhìn thấy.

Do đó, không nên chọn memory request chỉ dựa vào mức sử dụng trung bình. Cần đo peak theo chu kỳ tải, kiểm thử tải và tính thêm headroom.

### 4.2. Cách giảm rủi ro memory

- Đặt request gần nhu cầu ổn định và có xét peak đại diện.
- Đặt limit phù hợp với dung lượng node và đặc tính bộ nhớ của ứng dụng.
- Theo dõi working set, OOMKilled, restart count và node MemoryPressure.
- Tránh gom nhiều workload có memory burst đồng thời trên cùng node.
- Kiểm soát cache và concurrency trong ứng dụng.
- Kiểm thử khi một node mất đi để xác nhận workload còn lại không gây quá tải trên các node còn sống.

## 5. Ephemeral storage và các nút thắt I/O

Ephemeral storage trên node được dùng bởi container writable layer, log container và các volume emptyDir dựa trên đĩa. Workload có thể khai báo request và limit cho ephemeral storage. Nếu usage tăng cao, node có thể gặp DiskPressure hoặc Pod bị evict theo chính sách kubelet.

Một Pod có thể dùng CPU và memory ở mức thấp nhưng vẫn làm đầy đĩa do log không giới hạn, file tạm lớn hoặc cache ghi ra filesystem. Vì vậy, cần theo dõi dung lượng và inode, không chỉ CPU/memory.

~~~yaml
resources:
  requests:
    ephemeral-storage: "2Gi"
  limits:
    ephemeral-storage: "5Gi"
~~~

Request giúp scheduler tính nhu cầu lưu trữ tạm khi lập lịch. Limit được kubelet sử dụng để quản lý mức sử dụng local ephemeral storage theo cơ chế accounting của node. Khả năng đo lường và thực thi có thể phụ thuộc cấu hình filesystem và kubelet.

Đối với PersistentVolume, dung lượng PVC và khả năng provision là một lớp khác. Tuy nhiên, các Pod vẫn có thể tranh chấp IOPS, throughput và latency trên cùng storage backend. Một PVC 1Ti không có nghĩa workload được bảo đảm một mức IOPS cụ thể. Cần xem thông số StorageClass, CSI driver, QoS của nhà cung cấp và metrics backend.

Network cũng có thể là nút thắt khi nhiều Pod cùng truyền dữ liệu lớn. Kubernetes core không cung cấp request/limit băng thông mạng chung tương tự CPU/memory; cần dựa vào CNI, policy, service mesh hoặc cơ chế QoS của hạ tầng.

## 6. QoS, priority và eviction khi node thiếu tài nguyên

Kubernetes phân loại Pod thành Guaranteed, Burstable hoặc BestEffort dựa trên request/limit CPU và memory theo quy tắc QoS. Phân loại này giúp hiểu mức độ khai báo tài nguyên, nhưng không phải bảo đảm Pod sẽ không bị evict.

| QoS class | Điều kiện cơ bản | Đặc điểm |
|---|---|---|
| Guaranteed | Mọi container có CPU và memory request/limit, request bằng limit cho từng tài nguyên. | Khai báo chặt chẽ, dễ dự đoán hơn; thường có lợi thế khi node pressure so với workload khai báo ít hơn. |
| Burstable | Không thỏa Guaranteed nhưng có ít nhất một request hoặc limit CPU/memory. | Có request làm cơ sở, có thể sử dụng vượt request đến limit. |
| BestEffort | Không container nào khai báo request hoặc limit CPU/memory. | Không đăng ký ngân sách CPU/memory; thường là nhóm dễ bị ảnh hưởng đầu tiên khi thiếu tài nguyên. |

Khi node pressure, thứ tự eviction không chỉ dựa vào tên QoS. Kubelet xét liệu Pod có đang sử dụng vượt request hay không, Pod priority và mức sử dụng tương đối so với request. QoS class là tín hiệu hữu ích để dự đoán nhưng không thay thế việc xem các yếu tố này.

PodPriority cho phép phân biệt mức quan trọng của workload. Priority cao có thể giúp Pod được ưu tiên trong một số quyết định scheduling và eviction, nhưng không tạo thêm CPU hay memory. Nếu mọi Pod đều có priority cao, lợi ích phân biệt giảm đi; priority cũng cần được quản lý theo chính sách rõ ràng.

PodDisruptionBudget (PDB) giới hạn số Pod có thể bị gián đoạn tự nguyện trong một số thao tác eviction qua Eviction API. PDB không bảo vệ Pod trước mọi sự cố node hoặc OOM kill, và không tạo ra năng lực tài nguyên bổ sung. PDB giúp bảo vệ availability trong quá trình bảo trì, còn capacity planning phải bảo đảm cluster có chỗ cho workload được di chuyển.

## 7. Namespace quota không thay thế capacity của node

ResourceQuota kiểm soát tổng tài nguyên hoặc số lượng object được sử dụng trong namespace. LimitRange có thể đặt giá trị mặc định và giới hạn request/limit cho container.

Ví dụ quota:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: production
spec:
  hard:
    requests.cpu: "30"
    requests.memory: "60Gi"
    limits.cpu: "60"
    limits.memory: "120Gi"
    pods: "80"
~~~

Quota giúp ngăn một namespace chiếm phần lớn ngân sách được cấp. Nhưng quota còn dư không có nghĩa Pod sẽ schedule được: từng node vẫn phải có đủ allocatable và đáp ứng affinity, taints, topology, storage. Ngược lại, node có thể còn tài nguyên nhưng namespace đã chạm quota nên API server từ chối tạo Pod.

LimitRange có thể điền request/limit mặc định khi manifest thiếu giá trị. Default quá thấp làm scheduler tính thiếu; default quá cao làm Pod khó đặt và tăng request commitment. Cần xem effective spec sau admission để biết Pod thực sự được tính với mức nào.

## 8. Đánh giá capacity và rủi ro cam kết vượt năng lực

Đánh giá capacity phải thực hiện ở cả cấp node và cấp cluster. Tổng allocatable của cluster chỉ là tổng lý thuyết; Pod còn bị ràng buộc bởi topology, affinity, volume, loại node và khả năng chịu lỗi.

### 8.1. Ví dụ tính toán trên một node

Giả sử node có:

| Chỉ số | CPU | Memory |
|---|---:|---:|
| Allocatable | 8 CPU | 32Gi |
| Requests hiện tại | 6 CPU | 24Gi |
| Usage hiện tại | 4 CPU | 18Gi |
| Limits hiện tại | 12 CPU | 48Gi |

Node đang có request ratio 75%, usage ratio 50% CPU và 56.25% memory, limit ratio 150% cho cả hai tài nguyên.

Một Pod mới khai báo:

~~~yaml
resources:
  requests:
    cpu: "1500m"
    memory: "6Gi"
  limits:
    cpu: "2"
    memory: "8Gi"
~~~

Sau khi thêm Pod, tổng request là 7.5 CPU và 30Gi memory, tương đương 93.75% allocatable cho cả hai tài nguyên. Pod vừa về mặt ngân sách request nếu các điều kiện scheduling khác đều đáp ứng.

Tuy nhiên, tổng limit tăng thành 14 CPU và 56Gi memory. CPU limit ratio là 175%; memory limit ratio cũng là 175%. Nếu CPU tải đồng thời tăng, container có thể bị throttling. Nếu memory usage đồng thời tăng gần limit, tổng nhu cầu có thể vượt năng lực node và gây OOM hoặc eviction.

Ví dụ này cho thấy scheduler có thể chấp nhận Pod theo request trong khi vận hành vẫn cần đánh giá rủi ro từ limit và usage. “Schedule được” không đồng nghĩa “an toàn dưới mọi tải”.

### 8.2. Xem xét sự cố mất node

Một cluster có thể đủ tài nguyên khi tất cả node hoạt động nhưng không đủ khi mất một node. Nếu workload phải tiếp tục phục vụ sau khi một node hỏng, hãy tính lại capacity với số node còn lại.

Ví dụ cluster có ba node giống nhau, mỗi node allocatable 8 CPU và 32Gi memory. Tổng allocatable là 24 CPU và 96Gi. Khi mất một node, năng lực còn lại chỉ là 16 CPU và 64Gi. Nếu tổng request của workload là 20 CPU và 72Gi, cluster không thể đặt lại toàn bộ workload sau sự cố dù trước đó tổng request thấp hơn tổng allocatable.

Cần xác định mức dự phòng phù hợp với mục tiêu availability: N+1 node, một vùng khả dụng bị mất, hay mức suy giảm dịch vụ có thể chấp nhận. Pod topology spread và anti-affinity có thể phân tán replica, nhưng không tạo ra tài nguyên mới.

### 8.3. Tính cả HPA và rollout surge

Capacity không chỉ cần đủ cho số replica hiện tại. Hãy tính:

- HPA maxReplicas, không chỉ minReplicas.
- maxSurge của Deployment khi rollout tạo Pod mới trước khi xóa Pod cũ.
- Sidecar, init container và Pod overhead.
- DaemonSet chạy trên mỗi node.
- Workload hệ thống và phần tài nguyên reserved.
- Pod có thể được reschedule khi node drain hoặc mất node.
- PVC topology và giới hạn attach volume.

Nếu HPA có thể tăng từ 4 lên 12 replica, request của workload có thể tăng gấp ba. Nếu rollout cho phép surge thêm 25%, cluster còn cần chỗ tạm thời cho Pod bổ sung trong giai đoạn chuyển phiên bản.

## 9. Quy trình đánh giá chia sẻ tài nguyên trước khi triển khai

Một quy trình thực tế có thể thực hiện theo các bước sau:

1. **Đo usage đại diện:** thu thập CPU, memory, ephemeral storage, I/O và network qua nhiều chu kỳ tải, bao gồm giờ cao điểm.
2. **Xác định request:** chọn mức request đủ đại diện cho nhu cầu vận hành, có xét đến peak và mức biến động.
3. **Đặt limit có chủ đích:** đánh giá riêng CPU limit, memory limit và ephemeral storage limit; không sao chép cùng một tỷ lệ cho mọi loại tài nguyên.
4. **Tính tổng replica:** nhân request/limit với số replica hiện tại và maxReplicas; cộng sidecar, init container và overhead.
5. **Kiểm tra phân bố theo node:** xem allocatable, request đã phân bổ, taints, affinity, topology, GPU và volume constraints.
6. **Tính tình huống suy giảm:** mô phỏng mất một node, node drain, rollout surge hoặc một zone không khả dụng.
7. **Đặt headroom:** giữ phần năng lực cho burst, system daemon, workload mới và Pod cần được thay thế.
8. **Theo dõi và điều chỉnh:** so sánh request với usage, throttling, OOM, eviction, Pending và SLO để cập nhật cấu hình.

Headroom không phải một tỷ lệ cố định cho mọi cluster. Dịch vụ latency-sensitive, batch workload và ứng dụng memory-heavy có mức dự phòng khác nhau. Nên dùng kết quả tải thử, lịch sử metrics và yêu cầu availability để xác định.

## 10. Công cụ quan sát và lệnh kiểm tra

### 10.1. Xem tài nguyên và mức request/limit trên node

~~~bash
kubectl describe node <node-name>
~~~

Phần **Allocated resources** hiển thị tổng requests và limits đã khai báo trên node, cùng tỷ lệ so với allocatable. Đây là góc nhìn hữu ích để nhận diện request commitment và limit overcommit.

### 10.2. Xem usage hiện tại

~~~bash
kubectl top nodes
kubectl top pods -A
kubectl top pods -n production --containers
~~~

Các lệnh này dựa trên Metrics API. Chúng cho biết usage tại thời điểm thu thập, không thay thế lịch sử metrics. Để đánh giá peak và xu hướng, nên dùng hệ thống monitoring có lưu trữ chuỗi thời gian.

### 10.3. Xem cấu hình và sự kiện

~~~bash
kubectl get pods -n production -o wide
kubectl describe pod <pod-name> -n production
kubectl describe resourcequota -n production
kubectl describe limitrange -n production
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Tìm các dấu hiệu như:

- **FailedScheduling:** request không vừa node hoặc ràng buộc không đáp ứng.
- **OOMKilled:** container bị kết thúc do memory limit hoặc cơ chế OOM.
- **Evicted:** kubelet loại Pod do node pressure hoặc điều kiện eviction.
- **MemoryPressure / DiskPressure:** node đang thiếu tài nguyên tương ứng.
- **CPU throttling:** container bị giới hạn CPU; cần metrics cgroup hoặc monitoring để quan sát.
- **ResourceQuota exceeded:** namespace không còn ngân sách quota cho request/limit hoặc object mới.

Không phải mọi nguyên nhân đều xuất hiện trong cùng một lệnh. Kết hợp Pod events, node conditions, container lastState, metrics và log ứng dụng để xác định chuỗi sự kiện.

## 11. Những hiểu lầm thường gặp

- **“Request ratio dưới 100% nghĩa là node an toàn.”** Nó chỉ cho biết tổng request chưa vượt allocatable. Usage có thể tăng vượt request và gây CPU contention hoặc memory pressure.
- **“Limit ratio trên 100% luôn là lỗi.”** Với CPU, tổng limit cao hơn allocatable có thể là chính sách overcommit có chủ đích. Với memory, cần đánh giá khả năng các container cùng tăng usage và tác động OOM.
- **“CPU và memory overcommit có rủi ro giống nhau.”** CPU có thể được chia thời gian và throttling; memory thiếu có thể dẫn đến OOM kill hoặc eviction.
- **“Pod có request thì được giữ riêng tài nguyên vật lý.”** Request là ngân sách scheduling và cơ sở phân chia tài nguyên, không phải CPU core hoặc RAM vật lý được tách riêng.
- **“kubectl top cho biết scheduler còn nhận thêm Pod được không.”** kubectl top cho biết usage hiện tại; scheduler xét request đã phân bổ và allocatable cùng các ràng buộc.
- **“QoS Guaranteed có nghĩa không bao giờ bị evict.”** Node pressure, Pod priority và các điều kiện khác vẫn có thể ảnh hưởng; Guaranteed không thay thế capacity planning.
- **“ResourceQuota còn dư nghĩa là cluster còn capacity.”** Quota là giới hạn namespace, còn scheduling phải tìm node phù hợp.
- **“Tổng capacity của cluster luôn dùng được cho mọi Pod.”** Affinity, topology, storage, extended resources và sự cố node có thể làm năng lực bị phân mảnh hoặc giảm.
- **“Tăng thêm node luôn giải quyết được overcommit.”** Workload có thể bị giới hạn bởi quota, node type, storage backend, network hoặc cấu hình scheduling.

## 12. Câu hỏi tự kiểm tra

1. Request ratio, limit ratio và usage ratio đo ba trạng thái nào?
2. Vì sao CPU limit overcommit thường có thể chấp nhận hơn memory limit overcommit?
3. Một node có 8 CPU allocatable, tổng request 6 CPU và tổng limit 12 CPU. Điều gì có thể xảy ra khi tất cả container cùng tăng tải?
4. Vì sao memory usage vượt request chưa chắc gây OOM ngay, nhưng có thể làm node rơi vào MemoryPressure?
5. QoS class và Pod priority ảnh hưởng đến quyết định eviction khác nhau như thế nào?
6. ResourceQuota và allocatable của node cần được kiểm tra độc lập ra sao?
7. Vì sao phải tính HPA maxReplicas và rollout maxSurge khi lập kế hoạch capacity?
8. Nếu mất một node, cần tính lại tổng request trên số node còn lại như thế nào?
9. Những loại tài nguyên nào Kubernetes core không có request/limit dùng chung tương tự CPU và memory?

Quản lý chia sẻ tài nguyên là cân bằng giữa mật độ triển khai và khả năng chịu tải. Request giúp scheduler lập kế hoạch theo ngân sách; limit kiểm soát trần sử dụng; usage cho biết điều gì đang xảy ra; QoS, priority và eviction ảnh hưởng đến cách cluster phản ứng khi thiếu tài nguyên. Khi đánh giá cả từng node, toàn cluster và tình huống mất năng lực, đội ngũ có thể chọn mức overcommit có kiểm soát và giữ đủ headroom để workload tiếp tục hoạt động ổn định.

