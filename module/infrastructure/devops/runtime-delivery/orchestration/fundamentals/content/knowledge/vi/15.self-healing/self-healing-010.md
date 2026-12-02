# Theo dõi hệ thống đã hội tụ thực sự sau sự cố

Sau khi một Pod được tạo lại hoặc một node trở về trạng thái Ready, sự cố có thể trông như đã kết thúc. Tuy nhiên, một trạng thái xanh đơn lẻ chưa chứng minh toàn hệ thống đã phục hồi. Deployment có thể còn Pod phiên bản cũ; Service có thể chưa có đủ endpoint; database có thể chưa đồng bộ; HPA có thể chưa đạt số replica cần thiết; hoặc request từ người dùng vẫn gặp lỗi dù mọi Pod đều Running.

Trong Kubernetes, **hội tụ** (convergence) là quá trình trạng thái thực tế tiến đến và duy trì trạng thái mong muốn. Controller có thể đã xử lý xong một phần công việc trong control plane, nhưng dữ liệu, đường đi lưu lượng và hành vi nghiệp vụ vẫn cần được kiểm chứng. Vì vậy, theo dõi sau sự cố cần kết hợp trạng thái resource, trạng thái workload, node, endpoint, dependency, metric và phép thử từ góc nhìn người dùng.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu cách cluster duy trì trạng thái mong muốn, tự phục hồi và chẩn đoán sự cố. Bài học này tập trung vào cách xác nhận hệ thống đã hội tụ thực sự sau khi phục hồi, nhận biết trạng thái xanh tạm thời và quyết định khi nào có đủ bằng chứng để đóng sự cố.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa một thao tác phục hồi thành công và hệ thống đã hội tụ ổn định.
- Kiểm tra `observedGeneration`, replica status và condition của workload controller.
- Xác minh node, Pod, EndpointSlice, HPA, PDB và dependency đã trở về trạng thái mong muốn.
- Kết hợp metric, log, trace và synthetic checks để đánh giá hành vi từ góc nhìn người dùng.
- Xác định một khoảng quan sát ổn định trước khi kết luận sự cố đã được xử lý.
- Lập checklist xác minh phục hồi theo lớp và lưu bằng chứng sau sự cố.

## 1. Hội tụ thực sự có nghĩa là gì?

Một hệ thống được xem là hội tụ khi các thành phần liên quan đã đạt trạng thái mục tiêu và duy trì trạng thái đó đủ lâu dưới điều kiện tải phù hợp. Để đánh giá, cần trả lời ít nhất bốn câu hỏi:

1. **Control plane đã quan sát cấu hình mới chưa?** Controller đã xử lý generation hiện tại của resource hay vẫn đang theo trạng thái cũ?
2. **Workload đã đạt số lượng và trạng thái mong muốn chưa?** Replica đã được tạo, cập nhật, Ready và Available đầy đủ chưa?
3. **Đường đi lưu lượng và dependency đã phục hồi chưa?** Service có endpoint phù hợp, network hoạt động, storage được mount và dịch vụ phụ thuộc đáp ứng không?
4. **Ứng dụng đã phục vụ đúng chưa?** Error rate, latency, throughput và phép thử nghiệp vụ đã trở về mức chấp nhận được chưa?

Có thể hình dung quá trình theo các lớp:

```mermaid
flowchart TD
    A[Thay doi desired state hoac bat dau recovery] --> B[Control plane quan sat generation moi]
    B --> C[Controller va scheduler hoa giai workload]
    C --> D[Node va container dat trang thai mong muon]
    D --> E[Service va EndpointSlice cap nhat duong di traffic]
    E --> F[Dependency va du lieu duoc kiem tra]
    F --> G[Metric va synthetic test xac nhan dich vu]
    G --> H{On dinh trong cua so quan sat?}
    H -->|Chua| I[Tiep tuc dieu tra va theo doi]
    I --> B
    H -->|Roi| J[Ghi nhan bang chung va dong su co]
```

Hội tụ không chỉ là việc một controller báo thành công. Nó là kết quả của nhiều lớp phối hợp. Nếu Deployment đủ replica nhưng Service không có endpoint Ready, người dùng vẫn không truy cập được. Nếu endpoint đã hoạt động nhưng database chưa đồng bộ, ứng dụng có thể trả dữ liệu cũ hoặc lỗi giao dịch.

## 2. Phân biệt trạng thái mong muốn, trạng thái đã quan sát và trạng thái thực tế

Trong Kubernetes, `spec` thường mô tả trạng thái mong muốn, còn `status` phản ánh trạng thái mà controller hoặc node đã quan sát và báo lại. Các trường này giúp xác định controller đã xử lý yêu cầu mới đến đâu.

### Generation và observedGeneration

Khi spec của một resource thay đổi, Kubernetes tăng `metadata.generation`. Một số resource status có `observedGeneration`, cho biết controller đã quan sát generation nào. Nếu `observedGeneration` nhỏ hơn `metadata.generation`, controller có thể chưa xử lý xong cấu hình mới nhất.

Đây là tín hiệu hữu ích nhưng không phải bằng chứng duy nhất của hội tụ. `observedGeneration` bằng generation chỉ cho biết controller đã quan sát phiên bản spec đó; workload vẫn có thể chưa Ready, thiếu endpoint hoặc gặp lỗi nghiệp vụ.

### Desired replicas và replica status

Với workload có replica, hãy so sánh số lượng mong muốn với số lượng đã tạo, cập nhật, Ready và Available. Các trường status khác nhau có ý nghĩa khác nhau:

- `replicas`: số Pod thuộc workload theo cách controller ghi nhận.
- `updatedReplicas`: số Pod đang dùng Pod template mới.
- `readyReplicas`: số Pod có condition Ready.
- `availableReplicas`: số Pod được xem là Available theo tiêu chí controller, có thể chịu ảnh hưởng của `minReadySeconds`.

Không nên dùng riêng số Pod tồn tại làm điều kiện kết luận. Pod có thể tồn tại nhưng chưa được schedule, chưa chạy container, chưa Ready hoặc chưa Available.

## 3. Kiểm chứng Deployment sau khi phục hồi

Deployment thường là controller quản lý ứng dụng stateless. Sau sự cố hoặc rollout, cần xác nhận controller đã quan sát spec mới và các replica mới đã thay thế replica cũ.

Ví dụ các điều kiện cần kiểm tra khi Deployment mong muốn ba replica:

| Tín hiệu | Trạng thái kỳ vọng | Ý nghĩa |
|---|---|---|
| `metadata.generation` và `status.observedGeneration` | Bằng nhau | Controller đã quan sát generation hiện tại |
| `spec.replicas` | 3 | Số replica mong muốn |
| `status.updatedReplicas` | 3 | Cả ba replica dùng Pod template mới |
| `status.readyReplicas` | 3 | Cả ba Pod đã Ready |
| `status.availableReplicas` | 3 | Cả ba Pod đã đạt điều kiện Available |
| ReplicaSet cũ | Đã scale về 0 nếu rollout thay toàn bộ template | Không còn bản sao cũ phục vụ ngoài dự kiến |
| Deployment conditions | Không có `ProgressDeadlineExceeded` | Rollout không bị đánh dấu thất bại do vượt deadline |

Lệnh cơ bản:

```bash
kubectl rollout status deployment/catalog
kubectl get deployment catalog
kubectl describe deployment catalog
kubectl get replicasets -l app=catalog
kubectl get pods -l app=catalog -o wide
```

`kubectl rollout status` giúp chờ tiến trình rollout hoàn tất theo trạng thái controller. Sau đó vẫn cần kiểm tra replica status, Pod Ready, endpoint và hành vi ứng dụng.

Một lưu ý: condition `Progressing=True` có thể vẫn tồn tại sau khi rollout hoàn tất, với reason như `NewReplicaSetAvailable`. Không nên hiểu đơn giản rằng condition Progressing luôn có nghĩa rollout vẫn đang chạy. Hãy xem `reason`, `message`, `observedGeneration`, replica counts và `Available` condition cùng nhau.

Để xem generation và replica counts nhanh:

```bash
kubectl get deployment catalog -o jsonpath='{.metadata.generation}{" / "}{.status.observedGeneration}{" replicas="}{.status.replicas}{" updated="}{.status.updatedReplicas}{" ready="}{.status.readyReplicas}{" available="}{.status.availableReplicas}{"\n"}'
```

Nếu controller đã quan sát generation nhưng `updatedReplicas` thấp hơn desired replicas, rollout vẫn chưa thay xong Pod. Nếu `updatedReplicas` đủ nhưng `readyReplicas` thấp, hãy điều tra startup, readiness, resource pressure, dependency hoặc volume của Pod mới.

## 4. Kiểm chứng StatefulSet, Job và DaemonSet

Không phải mọi workload đều có cùng tiêu chí hội tụ.

### StatefulSet

StatefulSet cần được kiểm tra theo số replica, trạng thái Ready, revision và danh tính Pod. Các trường hữu ích gồm `currentReplicas`, `readyReplicas`, `updatedReplicas`, `currentRevision` và `updateRevision`.

```bash
kubectl get statefulset database
kubectl describe statefulset database
kubectl get pods -l app=database -o wide
kubectl get pvc
```

Nếu `updateStrategy` là RollingUpdate, cần xác nhận Pod đã được cập nhật theo revision mới và các ordinal cần thiết đều Ready. Với database, Ready của Pod chưa chứng minh replica dữ liệu đã đồng bộ hoặc quorum đã ổn định. Hãy kiểm tra trạng thái replication, lag, leader/follower role và tính toàn vẹn bằng công cụ native của database.

### Job

Với Job, tiêu chí hội tụ thường là số lần hoàn thành đạt `spec.completions` hoặc condition `Complete=True`. Nếu Job thất bại, xem `Failed` condition, `backoffLimit`, số lần thử và log của các Pod.

```bash
kubectl get jobs
kubectl describe job data-repair
kubectl get pods -l job-name=data-repair
```

Một Job có `Complete=True` chứng minh controller ghi nhận các Pod hoàn tất theo điều kiện Job, nhưng không tự chứng minh side effect bên ngoài đúng. Cần xác minh kết quả dữ liệu hoặc nghiệp vụ mà Job được giao thực hiện.

### DaemonSet

DaemonSet thường cần một Pod trên mỗi node phù hợp. Các trường như `desiredNumberScheduled`, `currentNumberScheduled`, `updatedNumberScheduled`, `numberReady` và `numberAvailable` giúp xác định agent nền tảng đã phủ đủ node hay chưa.

```bash
kubectl get daemonset -A
kubectl describe daemonset <daemonset-name> -n <namespace>
```

Nếu một node mới được thêm vào nhưng DaemonSet chưa có Pod Ready trên node đó, network agent, log collector hoặc security agent có thể chưa hoạt động đầy đủ. Số Pod Ready toàn cluster có thể che giấu một node cụ thể đang thiếu agent; hãy kiểm tra theo node.

## 5. Kiểm tra node và năng lực cluster

Sau sự cố node, cần xác nhận node đã trở về trạng thái phù hợp và workload đã được phân bố lại đúng.

```bash
kubectl get nodes
kubectl describe node <node-name>
kubectl get pods -A -o wide
```

Các tín hiệu nên xem:

- Node condition `Ready=True`.
- Không còn `MemoryPressure`, `DiskPressure` hoặc `PIDPressure` ngoài dự kiến.
- Kubelet tiếp tục gửi heartbeat và node lease được cập nhật.
- Node có `Allocatable` phù hợp và không còn tình trạng thiếu tài nguyên nghiêm trọng.
- Các Pod quan trọng đã được phân bố trên các node/failure domain theo thiết kế.
- Không còn Pod thay thế bị `Pending` do thiếu CPU, memory, volume topology hoặc taint/toleration.

Một node có `Ready=True` vẫn có thể chịu tải cao hoặc thiếu dung lượng lưu trữ. Hãy xem metric CPU, memory, filesystem, network và số Pod. Nếu node đã phục hồi nhưng mọi replica quan trọng vẫn tập trung trên cùng node hoặc zone, hệ thống có thể tiếp tục dễ tổn thương trước sự cố tương tự.

## 6. Xác minh Service và EndpointSlice

Khi Pod đã Ready, cần xác nhận Service thực sự đưa các bản sao đó vào tập endpoint. Selector sai, readiness chưa đạt hoặc EndpointSlice cập nhật chậm có thể khiến Service không chuyển được lưu lượng như mong muốn.

```bash
kubectl get service catalog
kubectl get endpointslice -l kubernetes.io/service-name=catalog -o wide
kubectl get endpointslice -l kubernetes.io/service-name=catalog -o yaml
```

Kiểm tra:

- Service selector khớp nhãn của Pod mong muốn.
- EndpointSlice có đúng số địa chỉ và port.
- Condition `ready` phù hợp với trạng thái Pod.
- Không còn endpoint cũ hoặc endpoint terminating ngoài dự kiến.
- Client trong cluster phân giải DNS và kết nối đến Service thành công.
- Nếu dùng ingress/gateway/load balancer bên ngoài, health check và backend pool cũng đã cập nhật.

EndpointSlice đúng vẫn chưa chứng minh request nghiệp vụ thành công. Hãy thử gọi Service từ một client đại diện và kiểm tra response, latency, mã lỗi và log ở Pod đích.

## 7. Xác minh autoscaling và PodDisruptionBudget

Sau sự cố tải cao hoặc node failure, HPA có thể vẫn đang điều chỉnh replica. Cần kiểm tra cả trạng thái HPA và khả năng đáp ứng của cluster.

```bash
kubectl get hpa -A
kubectl describe hpa catalog -n shop
```

Các tín hiệu quan trọng gồm:

- `currentReplicas` và `desiredReplicas` có đang tiến về mục tiêu phù hợp không.
- Metric hiện tại có được thu thập hợp lệ không.
- Condition `AbleToScale` và `ScalingActive` có báo lỗi không.
- `ScalingLimited` có cho biết replica bị giới hạn bởi min/max hoặc chính sách không.
- Pod mới có được schedule và Ready hay còn Pending.

HPA đạt `desiredReplicas` không có nghĩa toàn bộ Pod đã sẵn sàng. HPA điều chỉnh số replica theo metric; workload controller, scheduler và node vẫn cần hoàn tất việc tạo và chạy Pod.

Với PDB, kiểm tra số lượng disruption được phép trước khi tiếp tục drain hoặc bảo trì:

```bash
kubectl get pdb -A
kubectl describe pdb catalog-pdb -n shop
```

Nếu `disruptionsAllowed` bằng 0, thao tác voluntary eviction có thể bị chặn. PDB giúp bảo vệ số Pod sẵn sàng khi bảo trì; nó không chứng minh dịch vụ khỏe và không bảo vệ khỏi mọi lỗi node ngoài ý muốn.

## 8. Kiểm tra dependency và dữ liệu

Pod Ready không đảm bảo mọi dependency đều hoạt động tốt. Sau sự cố, cần kiểm tra những thành phần mà ứng dụng cần để xử lý nghiệp vụ:

- Database: connection pool, query latency, replication lag, leader/quorum và lỗi transaction.
- Message broker: consumer lag, partition assignment, backlog và khả năng publish/consume.
- Cache: hit rate, eviction, kết nối và tính hợp lệ của dữ liệu cache.
- DNS và service discovery: phân giải tên, endpoint và thời gian phản hồi.
- Storage: PVC Bound, volume attach/mount, latency, IOPS, dung lượng và khả năng ghi/đọc.
- Dịch vụ ngoài cluster: API provider, secret manager, object storage và hệ thống định danh.

Với workload stateful, cần xác minh dữ liệu chứ không chỉ trạng thái Pod:

1. Volume được gắn vào đúng workload và đúng node/topology.
2. Ứng dụng hoàn tất recovery sau khi khởi động lại.
3. Replication hoặc quorum đã đạt điều kiện vận hành.
4. Không có transaction bị treo hoặc backlog bất thường.
5. Có thể đọc/ghi dữ liệu thử theo quy trình an toàn.
6. Backup gần nhất và điểm khôi phục vẫn đáp ứng chính sách.

Không thực hiện phép thử ghi tùy tiện lên volume production. Dùng health check native, giao dịch kiểm thử có kiểm soát hoặc môi trường restore riêng để xác minh dữ liệu.

## 9. Xác minh bằng metric, log, trace và synthetic checks

Trạng thái Kubernetes cho biết controller và node nhìn thấy điều gì. Observability cho biết ứng dụng thực sự hoạt động ra sao.

### Metric: đo chất lượng phục vụ

Theo dõi các tín hiệu như:

- Request rate và throughput.
- Error rate theo mã HTTP hoặc loại lỗi nghiệp vụ.
- Latency p50, p95 và p99.
- CPU, memory, throttling, OOM, disk I/O và network.
- Số kết nối, queue depth, database connection pool và consumer lag.
- Pod restart count, readiness transitions, Pending duration và eviction count.

So sánh với baseline trước sự cố hoặc SLO. Một hệ thống có thể có error rate thấp trong lúc lưu lượng gần bằng không; vì vậy cần xem cả traffic và synthetic requests để tránh kết luận sai.

### Log: tìm lỗi còn sót lại

Log giúp xác định lỗi lặp lại, retry storm, timeout, connection refused, schema mismatch hoặc lỗi khởi động. Sau khi Pod được thay thế, cần kiểm tra cả log của Pod mới và các thành phần phụ thuộc. Một lỗi có thể đã biến mất ở workload nhưng vẫn còn trong database, gateway hoặc worker queue.

### Trace: xác định đường đi request

Distributed trace giúp kiểm tra request qua gateway, service, database và broker. Sau sự cố, trace có thể cho thấy một hop vẫn chậm dù Pod đã Ready. Đây là bằng chứng hữu ích để xác định lớp chưa hội tụ.

### Synthetic checks: kiểm tra từ góc nhìn client

Synthetic check gửi request định kỳ qua đường đi thật hoặc đại diện cho người dùng. Một bộ kiểm tra có thể xác minh:

- DNS và TLS hoạt động.
- Endpoint công khai hoặc nội bộ trả response đúng.
- Một thao tác đọc/ghi nghiệp vụ thử nghiệm hoàn tất.
- Request đi qua gateway và đến backend mong muốn.
- Response time và error rate nằm trong ngưỡng chấp nhận.

Probe nội bộ của Pod không thay thế synthetic check. Probe chủ yếu phục vụ quyết định cục bộ của kubelet; synthetic check xác nhận đường đi rộng hơn.

## 10. Dùng khoảng quan sát ổn định để tránh kết luận quá sớm

Sau khi các trạng thái trở về xanh, cần tiếp tục quan sát trong một khoảng thời gian phù hợp với hệ thống. Khoảng này nên đủ dài để bao gồm:

- Ít nhất một số chu kỳ thu thập metric và alert evaluation.
- Một khoảng tải đại diện, không chỉ thời điểm lưu lượng thấp.
- Thời gian hoàn tất retry/backoff hoặc hàng đợi đang xử lý backlog.
- Chu kỳ health check và cập nhật endpoint.
- Thời gian database replication hoặc cache warm-up ổn định.

Không có một thời lượng cố định phù hợp cho mọi hệ thống. Dịch vụ stateless ít dependency có thể cần khoảng quan sát ngắn hơn; hệ thống thanh toán, database hoặc xử lý hàng đợi có thể cần kiểm tra lâu hơn để xác nhận transaction, lag và backlog đã ổn định.

Một tiêu chí thực tế là xác định trước các ngưỡng đóng sự cố: error rate dưới ngưỡng, latency p95/p99 trong SLO, replica Ready/Available đầy đủ, không có restart/eviction mới bất thường, queue lag giảm về mức bình thường và synthetic check thành công liên tục trong cửa sổ đã chọn.

## 11. Ví dụ: xác minh dịch vụ sau khi mất một node

Giả sử dịch vụ `catalog` chạy bốn replica trên ba node. Một node mất kết nối, hai Pod bị ảnh hưởng. Sau khi control plane phát hiện node lỗi, ReplicaSet tạo Pod thay thế trên các node còn lại.

Không nên kết luận phục hồi chỉ vì Deployment hiển thị `4/4`. Hãy xác minh theo trình tự:

1. **Workload:** Deployment đã quan sát generation hiện tại; `updatedReplicas`, `readyReplicas` và `availableReplicas` đạt bốn; rollout không có condition thất bại.
2. **Node:** các node còn lại Ready, không có MemoryPressure/DiskPressure và đủ allocatable cho bốn Pod.
3. **Phân bố:** Pod không bị dồn toàn bộ lên một node nếu yêu cầu thiết kế là phân tán.
4. **Service:** EndpointSlice có bốn endpoint Ready và client gọi Service thành công.
5. **Dependency:** database, cache và broker không còn lỗi hoặc lag tăng bất thường do dồn tải.
6. **Ứng dụng:** request rate trở lại bình thường, error rate giảm, latency p95/p99 đạt SLO.
7. **Ổn định:** không có Pod restart mới, endpoint flapping hoặc alert tái xuất hiện trong khoảng quan sát.

Các lệnh kiểm tra:

```bash
kubectl get deployment catalog
kubectl rollout status deployment/catalog
kubectl get pods -l app=catalog -o wide
kubectl get nodes
kubectl get endpointslice -l kubernetes.io/service-name=catalog
kubectl get hpa catalog -n shop
kubectl get events -A --sort-by=.lastTimestamp
```

Nếu tất cả Pod Ready nhưng latency vẫn cao, có thể node còn lại đang quá tải hoặc dependency chịu tải tăng. Khi đó, control plane đã phục hồi replica nhưng dịch vụ chưa hội tụ ở góc nhìn người dùng. Cần bổ sung capacity, điều chỉnh phân bố hoặc xử lý dependency trước khi đóng sự cố.

## 12. Checklist xác minh trước khi đóng sự cố

| Lớp | Câu hỏi xác minh | Bằng chứng gợi ý |
|---|---|---|
| Cấu hình/controller | Controller đã quan sát generation mới nhất chưa? | `observedGeneration`, conditions, rollout status |
| Workload | Đủ replica mới, Ready và Available chưa? | Deployment/StatefulSet/DaemonSet status, Pod conditions |
| Node | Node liên quan Ready và còn năng lực không? | Node conditions, allocatable, pressure và metrics |
| Scheduling | Có Pod Pending hoặc ràng buộc placement chưa thỏa không? | Pod Events, node affinity, taints, topology |
| Storage | Volume đã attach/mount và dữ liệu hợp lệ chưa? | PVC/PV, CSI events, application recovery checks |
| Network/service | EndpointSlice và đường đi Service/gateway đúng chưa? | Endpoint conditions, DNS, connection test |
| Dependency | Database, broker, cache và API ngoài ổn định chưa? | Replication lag, queue lag, error/latency metrics |
| Ứng dụng | Request và thao tác nghiệp vụ thành công chưa? | Logs, traces, synthetic checks, business metrics |
| Ổn định | Trạng thái có duy trì trong cửa sổ quan sát không? | Không có alert tái phát, restart/eviction bất thường |
| Vận hành | Nguyên nhân, hành động và rủi ro còn lại đã ghi nhận chưa? | Incident timeline, change record, follow-up actions |

Checklist này nên được điều chỉnh theo mức độ quan trọng và kiến trúc từng dịch vụ. Không phải mọi workload đều cần cùng một số replica hoặc cùng một bộ synthetic checks, nhưng mỗi tiêu chí phải có bằng chứng có thể kiểm tra.

## 13. Những tín hiệu xanh dễ gây hiểu nhầm

**Deployment Available=True nhưng request vẫn lỗi.** Condition Available phản ánh số Pod Available theo controller; nó không đo toàn bộ luồng nghiệp vụ hoặc dependency.

**Pod Running nhưng chưa Ready.** Container đã chạy nhưng readiness hoặc readiness gate chưa đạt; Pod có thể chưa tham gia Service.

**HPA đã tăng desiredReplicas nhưng Pod còn Pending.** HPA đã quyết định scale, nhưng scheduler chưa tìm được node hoặc cluster chưa có capacity.

**Node Ready nhưng vẫn quá tải.** Ready chỉ phản ánh condition sức khỏe của node; CPU, memory, disk hoặc network vẫn có thể ở mức nguy hiểm.

**EndpointSlice có đủ endpoint nhưng client vẫn thất bại.** Cần kiểm tra dataplane, network policy, gateway, TLS, DNS và ứng dụng.

**Backup job Complete nhưng dữ liệu chưa được kiểm chứng.** Job hoàn tất không chứng minh restore được hoặc dữ liệu nhất quán.

**Alert đã hết nhưng backlog chưa xử lý xong.** Queue, retry hoặc reconciliation có thể còn tồn đọng; cần theo dõi thời gian xử lý và tốc độ giảm backlog.

## 14. Ghi nhận bằng chứng và cải thiện sau phục hồi

Khi kết luận hệ thống đã hội tụ, ghi lại:

- Thời điểm bắt đầu sự cố, thời điểm phát hiện và thời điểm phục hồi từng lớp.
- Thay đổi cấu hình hoặc thao tác đã thực hiện.
- Generation/revision và replica status sau phục hồi.
- Node, endpoint, storage và dependency có liên quan.
- Metric trước, trong và sau sự cố; thời điểm alert trở lại bình thường.
- Kết quả synthetic check hoặc phép thử nghiệp vụ.
- Khoảng quan sát ổn định và tiêu chí dùng để đóng sự cố.
- Rủi ro còn lại, hành động phòng ngừa và người chịu trách nhiệm.

Nếu hệ thống phục hồi nhờ tăng replica hoặc thêm node tạm thời, cần ghi rõ thay đổi đó là biện pháp tạm hay trạng thái vận hành mới. Sau sự cố, có thể cần điều chỉnh requests, HPA, capacity headroom, topology spread, PDB, probe hoặc quy trình backup. Mọi thay đổi tiếp theo nên được theo dõi như một hành động riêng, có mục tiêu và tiêu chí xác minh.

## 15. Nguyên tắc vận hành

- **Xác nhận controller đã thấy cấu hình mới:** đối chiếu generation và observedGeneration.
- **Kiểm tra replica thực sự sẵn sàng:** so sánh desired, updated, ready và available counts.
- **Kiểm tra toàn bộ đường đi:** node, Pod, EndpointSlice, Service, gateway và dependency.
- **Đánh giá dữ liệu stateful:** xác nhận volume, replication, quorum, backup và tính toàn vẹn.
- **Dùng observability từ nhiều lớp:** kết hợp metric, log, trace và synthetic checks.
- **Quan sát qua một khoảng ổn định:** tránh đóng sự cố chỉ dựa trên một lần kiểm tra xanh.
- **Ghi lại bằng chứng:** lưu trạng thái, thời điểm, metric và kết quả nghiệp vụ để hỗ trợ audit và cải thiện.

Hệ thống chỉ thực sự hội tụ sau sự cố khi controller đã xử lý cấu hình mới, workload và node đạt trạng thái mong muốn, đường đi lưu lượng cùng dependency hoạt động, dữ liệu hợp lệ và dịch vụ đáp ứng SLO trong một khoảng quan sát ổn định. Kết hợp bằng chứng từ Kubernetes với tín hiệu ứng dụng giúp người vận hành phân biệt phục hồi ở mức tài nguyên với phục hồi mà người dùng thực sự cảm nhận được.
