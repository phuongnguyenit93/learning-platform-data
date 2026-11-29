# Ảnh hưởng của ràng buộc lập lịch, volume và PDB khi thu nhỏ node

## Mục tiêu bài học

Thu nhỏ node trong Kubernetes không đơn giản là chọn một máy ít sử dụng CPU rồi tắt nó. Một node có thể gần như nhàn rỗi nhưng **vẫn không thể loại bỏ an toàn** nếu những Pod trên đó không được di chuyển sang các node khác, dữ liệu nằm trên storage gắn chặt với node hoặc **PodDisruptionBudget (PDB)** không cho phép gián đoạn tự nguyện. Ngược lại, một Pod có thể được phép eviction theo PDB nhưng vẫn **không thể được lập lịch lại** vì thiếu tài nguyên, sai zone, node affinity, taints hay giới hạn volume.

Chủ đề thuộc chương **Tự động mở rộng** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, nối kiến thức về Pod, Deployment, StatefulSet, Service, scheduling và persistent storage với quy trình scale-down node an toàn. Bài tập trung vào **vì sao một node không được thu nhỏ**, cách phân biệt các loại ràng buộc và phương pháp chứng minh node thực sự có thể bị loại bỏ mà không đánh đổi tính sẵn sàng hoặc dữ liệu.

Sau bài học, bạn có thể:

1. Phân biệt **scale replicas** của HPA với **scale nodes** của Cluster Autoscaler (CA), Karpenter hoặc giải pháp autoscaling tương đương.
2. Mô tả vòng đời thu nhỏ: chọn node ứng viên → kiểm tra khả năng di chuyển → disruption/eviction → lập lịch lại → tháo volume → giải phóng node ở provider.
3. Giải thích vì sao request CPU/memory thấp, utilization thấp hoặc node `Ready` chưa đủ chứng minh node có thể xóa.
4. Phân biệt ràng buộc **hard** và **soft**: `nodeSelector`, node affinity, pod affinity/anti-affinity, `topologySpreadConstraints`, taints/tolerations, topology/zone, resource requests và giới hạn node pool.
5. Dự đoán tác động của PVC/PV, local PV, `nodeAffinity` của PV, `ReadWriteOnce`, `ReadWriteOncePod`, `WaitForFirstConsumer`, CSI attach/detach và multi-attach tới node consolidation.
6. Đọc PDB, đặc biệt `minAvailable`, `maxUnavailable`, `disruptionsAllowed`, `currentHealthy`, `desiredHealthy` và quy tắc eviction.
7. Phân biệt **PDB cho phép eviction** với **scheduler có khả năng bố trí Pod thay thế**; đây là hai điều kiện cần nhưng không thay thế nhau.
8. Phân tích yếu tố khác như DaemonSet, static Pod, system Pods, emptyDir/hostPath, priority, Pod annotations, termination grace period, disruption budgets của node provisioner và cloud capacity.
9. Thực hiện lab có phạm vi bằng kind: quan sát PDB chặn drain, rồi trong môi trường riêng minh họa Pod mới Pending do anti-affinity; **không xóa node hoặc phá dữ liệu production**.
10. Xây dựng checklist trước bảo trì/thu nhỏ node, cách điều tra `scaleDownUnneeded`/`NotTriggerScaleDown` và phương án rollback/uncordon.

**Phạm vi và an toàn:** Các ví dụ lệnh cần thay context, namespace và node bằng giá trị thật. Không chạy `kubectl drain`, `kubectl delete node`, sửa PDB hoặc gỡ node group trong cluster production chỉ để thử một giả thuyết. Phần lab dùng cluster kind **hoàn toàn riêng của người học**, không có dữ liệu quan trọng. Bài không mặc định một phiên bản CA/Karpenter hoặc cloud cụ thể; hành vi chi tiết phải được kiểm tra theo phiên bản controller và provider đang vận hành.

## 1. Thu nhỏ node là vấn đề lập lịch lại, không chỉ đo tài nguyên

### 1.1. Tình huống điển hình

Cluster có ba worker nodes:

```text
Node A: 75% CPU requests, nhiều Pod
Node B: 15% CPU requests, chạy api-1 và db-0
Node C: 45% CPU requests, chạy api-0 và api-2

Mong muốn: xóa Node B để giảm chi phí.
```

Chỉ nhìn 15% CPU, Node B có vẻ là ứng viên. Nhưng:

- `db-0` có thể dùng **local PV gắn với Node B**, không di chuyển được mà vẫn dùng dữ liệu cũ.
- `api-1` có thể bị **hard pod anti-affinity** ngăn đặt cạnh `api-0`/`api-2` trên Node C.
- PDB của API có thể yêu cầu **mọi replica khỏe**, khiến `disruptionsAllowed=0`.
- Node A/C có thể không đủ **CPU/memory requests**, Pod limit, ephemeral storage hoặc topology capacity.
- Controller/node provisioner có thể bị chặn bởi **disruption budget riêng** hoặc chính sách bảo vệ workload.

Kết luận đúng: **node sử dụng ít tài nguyên chưa chắc có thể thu nhỏ**. Cần dự đoán chính xác điều gì xảy ra với **từng Pod có thể di chuyển** và ràng buộc dữ liệu trước khi hành động.

### 1.2. Ba điều kiện phải xem đồng thời

```mermaid
flowchart TD
    N["Node ứng viên thu nhỏ"] --> A{"Pod được phép<br/>disrupt/evict?"}
    A -->|"Không: PDB, chính sách..."| X["Không thu nhỏ an toàn"]
    A -->|"Có"| B{"Có nơi lập lịch lại<br/>đúng ràng buộc?"}
    B -->|"Không: affinity, resources..."| X
    B -->|"Có"| C{"Volume và dữ liệu<br/>có di chuyển hợp lệ?"}
    C -->|"Không: local PV, attach..."| X
    C -->|"Có"| D["Điều kiện cần cho drain/<br/>consolidation đã đạt"]
    D --> E["Còn kiểm tra controller policy,<br/>thời gian, provider và health"]
```

**Cả ba điều kiện đều cần** nhưng không bảo đảm cloud instance sẽ bị xóa ngay. Bộ autoscaler còn xét độ ổn định cluster, độ trễ, khả năng thay thế, giới hạn node pool, chính sách budget và giá/capacity của provider.

### 1.3. “Có thể evict” khác “có thể thay thế”

Giả sử API có hai Pod khỏe và PDB `minAvailable: 1`. Evict một Pod là hợp lệ vì còn một Pod Ready. Tuy nhiên, nếu Pod thay thế có `requiredDuringSchedulingIgnoredDuringExecution` chống đặt chung node với replica còn lại, mà toàn bộ các node phù hợp khác bị cordon/xóa, **Pod mới có thể Pending**. PDB chỉ cho phép gián đoạn một Pod; **không tạo thêm tài nguyên** và không nới ràng buộc của scheduler.

Chiều ngược lại cũng xảy ra: cluster có rất nhiều node trống nhưng PDB `disruptionsAllowed=0`, eviction tự nguyện vẫn có thể bị từ chối.

### 1.4. Sơ đồ “nút cổ chai”

```text
         PDB: được phép eviction?          →  CÓ / KHÔNG
         Scheduler: có placement hợp lệ?   →  CÓ / KHÔNG
         Storage: attach/mount được?        →  CÓ / KHÔNG
         Controller: cho phép disrupt?      →  CÓ / KHÔNG
         Provider: xóa/thay Node được?      →  CÓ / KHÔNG

Thu nhỏ an toàn khi mọi điều kiện bắt buộc đều thỏa,
sau đó theo dõi quá trình eviction, reschedule, volume và app.
```

## 2. HPA, VPA và node autoscaling giải quyết các bài toán khác nhau

### 2.1. Horizontal Pod Autoscaler (HPA)

HPA điều chỉnh `replicas` của workload có scale subresource (ví dụ Deployment) dựa trên CPU/memory utilization hoặc custom/external metrics, nếu hệ thống metric hỗ trợ. Khi tải giảm, HPA có thể giảm số Pod.

**HPA không trực tiếp xóa Node.** Việc replicas giảm có thể làm một số Node trống/bớt sử dụng, **tạo cơ hội** cho node autoscaler xem xét loại bỏ chúng. Nhưng PDB, storage và scheduling constraints vẫn có thể giữ node lại.

### 2.2. Vertical Pod Autoscaler (VPA)

VPA có thể đề xuất hoặc điều chỉnh CPU/memory requests/limits của Pod theo mode và phiên bản được triển khai. Thay đổi resource requests có thể:

- Khiến nhiều Pod cùng fit vào một Node hơn.
- Khiến Pod không còn fit vì requests tăng.
- Phát sinh nhu cầu restart/eviction hoặc in-place resize theo khả năng cluster/VPA.

**Không coi VPA là một công cụ xóa Node trực tiếp.** Với workload stateful, mọi cơ chế update gây disruption phải xem PDB, attach và bảo vệ dữ liệu.

### 2.3. Cluster Autoscaler và provisioner như Karpenter

**Cluster Autoscaler (CA)** thường gắn với các node groups/managed instance groups: theo dõi Pod Pending do thiếu tài nguyên để tăng năng lực; khi thu nhỏ, đánh giá node candidates và mô phỏng xem các Pod có thể đặt ở những node phù hợp khác, kết hợp disruption và những điều kiện bỏ qua/chờ.

**Karpenter** ở môi trường được hỗ trợ sử dụng mô hình `NodePool`/`NodeClaim` và các chính sách consolidation, drift, expiration, disruption budget… để điều khiển việc tạo/loại bỏ nodes. Nó cũng phải cân nhắc khả năng bố trí Pod, disruption safety, PDB và storage topology. **Cách chọn ứng viên và các flag khác CA**, không áp nguyên runbook CA sang Karpenter.

Một số nền tảng dùng autoscaler nội bộ, GKE Autopilot, AKS/EKS node autoscaling hoặc cloud-specific components. Bài mô tả **nguyên tắc chung**, không giả định tất cả có cùng flag, threshold và hành vi.

### 2.4. Bảng phân biệt

| Bộ điều khiển | Thay đổi | Tín hiệu thường dùng | Ảnh hưởng tới thu nhỏ Node |
|---|---|---|---|
| HPA | Số Pod replicas | Workload metrics | Có thể giải phóng Pod slots nhưng không xóa Node |
| VPA | Requests/limits hoặc khuyến nghị | Historical resource usage | Làm thay đổi Pod fit và cách cập nhật Pod |
| CA | Số node trong node groups | Unschedulable Pods, node utilization, simulation, policy | Xét liệu Pod trên Node có thể rời đi an toàn |
| Karpenter hoặc tương đương | NodeClaims/nodes | Requirements, provisioning, consolidation/disruption | Chọn thay thế/xóa nodes theo model và budgets riêng |
| Scheduler | Node cho Pod | Constraints, scoring, capacity | Quyết định Pod thay thế có nơi chạy hay không |
| PDB controller + Eviction API | Disruption allowance | Healthy/desired replicas, policy | Có thể từ chối eviction tự nguyện |
| CSI/storage controllers | Volume bind/attach/publish | PVC/PV, topology, driver | Quyết định dữ liệu có sử dụng được trên Node khác |

### 2.5. CPU usage thực tế khác requests được dùng để lập lịch

Scheduler bình thường xét **requests**, không phải CPU utilization đo tức thời, để quyết định Pod có thể fit. CA cũng thường dựa nhiều vào **resource requests và mô phỏng scheduling** khi đánh giá giảm số node, cùng các chính sách sử dụng khác.

Ví dụ:

```text
Node A allocatable CPU: 2000m
Pod X request:          1000m
Pod X thực dùng:         100m
Pod Y request:           500m
Pod Y thực dùng:          50m

Tổng requests:          1500m (75% allocatable)
Tổng usage thực:         150m (7,5% allocatable)
```

Nhìn dashboard CPU usage 7,5% rồi tin node dễ xóa là **nhầm**. Các Pod vẫn đang **giữ requests** phục vụ scheduler và bảo đảm capacity. Ở chiều ngược lại, requests quá nhỏ có thể khiến autoscaler xếp nhiều Pod lên một Node và gây throttling/OOM/lỗi khi tải tăng.

Không hạ requests tùy tiện chỉ để CA thu nhỏ nhanh hơn; phải dựa trên load test và SLO.

## 3. Vòng đời của một node scale-down

Một quy trình khái niệm:

```mermaid
flowchart TB
    S["Node hoạt động bình thường"] --> O["Autoscaler quan sát cluster"]
    O --> U["Node được coi là ứng viên<br/>sau policy/delay/threshold"]
    U --> SIM["Mô phỏng khả năng di chuyển<br/>Pods và các ràng buộc"]
    SIM --> Q{"Có điều kiện chặn?"}
    Q -->|"Có"| KEEP["Giữ Node, ghi reason/event/metric"]
    Q -->|"Không"| COR["Cordon/đánh dấu disruption<br/>theo controller"]
    COR --> EVICT["Eviction các Pods phù hợp<br/>tôn trọng PDB"]
    EVICT --> REPL["Controller tạo/duy trì Pod mới"]
    REPL --> SCHED["Scheduler bố trí lại"]
    SCHED --> VOL["CSI detach/attach/mount nếu cần"]
    VOL --> HEALTH["Ready, service traffic, app health"]
    HEALTH --> DELETE["Node/instance giải phóng<br/>theo provider"]
```

**Sơ đồ không cam kết thứ tự chính xác giữa mọi controller.** Một provisioner có thể tạo node thay thế trước, thực hiện drain trước khi deprovision, hoặc hủy node claim theo cơ chế riêng; trong một số chế độ proactive replacement, Node mới xuất hiện trước khi Node cũ rời đi. Hãy xem tài liệu đúng phiên bản.

### 3.1. Phase đánh giá ứng viên

Một node có thể bị bỏ qua do:

- Chưa đủ thời gian được xem là unneeded/underutilized.
- Node group/node pool đã chạm giới hạn tối thiểu.
- Có Pod không thể di chuyển hoặc eviction đang bị PDB chặn.
- Có Pod system/critical, local storage hoặc annotation bảo vệ tùy controller.
- Không còn node phù hợp để chuyển Pod, hoặc không có provider capacity để tạo replacement.
- Node đang trong quá trình thay đổi, unregistered, NotReady, hay provider policy riêng.
- Có disruption budget của node pool, concurrency limit hoặc các lệnh bảo trì khác.

**Không có một ngưỡng “CPU dưới 20% là xóa Node” cho mọi cluster.** Tùy giải pháp và version, autoscaler sử dụng thuật toán/các flag khác nhau.

### 3.2. Phase drain và Eviction API

`kubectl drain` là công cụ chủ động đánh dấu node unschedulable rồi cố gắng evict/delete các Pod tương ứng theo lựa chọn. Autoscaler thường có **quy trình draining riêng**, nhưng khái niệm eviction và PDB giúp giải thích vì sao disruption tự nguyện có thể bị chặn.

Eviction API trong policy group cho phép hệ thống kiểm tra PDB trước khi chấp nhận một eviction. Nếu ngân sách không cho phép, yêu cầu eviction có thể bị từ chối hoặc được thử lại sau.

**Cordon không di chuyển Pod đang chạy**; nó chỉ ngăn scheduling mới thông thường lên node. **Drain không đảm bảo Pod thay thế sẽ Ready ở Node khác**. Cloud instance cũng có thể không bị xóa chỉ vì `kubectl drain` đã thành công.

### 3.3. Phase lập lịch và giữ SLO

Khi Pod được evict:

1. Deployment/ReplicaSet/StatefulSet hoặc controller tương ứng nhận biết thiếu replica và tạo replacement khi cần.
2. Scheduler tìm node phù hợp với requests, labels, taints, affinity, topology và volume constraints.
3. Storage controller/CSI chuẩn bị volume nếu Pod cần PVC.
4. App/container khởi động, đạt readiness, EndpointSlice/Service cập nhật theo điều kiện riêng.
5. Connection cũ có thể cần drain/retry; không có bảo đảm zero dropped requests chỉ từ Kubernetes.

Một node có thể **rời cluster** dù replacement Pod chưa Ready nếu disruption budget cho phép và quy trình controller không đợi hoàn toàn trạng thái ứng dụng như bạn mong. Phải xem availability và SLO từ phía client.

### 3.4. Cơ chế tự động và thao tác thủ công không giống hệt nhau

Kết quả của `kubectl drain` trên cluster thử nghiệm là **bằng chứng về eviction/PDB của đường đó**, không phải phép mô phỏng chính xác mọi điều kiện CA/Karpenter. CA có thể giữ node vì lý do simulation hoặc local storage **trước khi** drain được gọi; Karpenter có thể có budget/NodePool constraints **ngoài** PDB. Hãy điều tra đúng controller thực tế.

## 4. Ràng buộc lập lịch cứng và mềm khi chuyển Pod khỏi node

Scheduler cần tìm một node mới thỏa điều kiện của Pod **ngay tại thời điểm lập lịch**. Đối với autoscaler, việc “nén” các Pod từ một node sắp xóa sang những node còn lại là một bài toán scheduling bổ sung, không chỉ phép cộng CPU/memory.

### 4.1. nodeSelector: chỉ một nhóm node được phép

```yaml
spec:
  template:
    spec:
      nodeSelector:
        workload-tier: storage
```

Pod chỉ có thể lên node mang label `workload-tier=storage`. Nếu node sắp xóa là **node duy nhất** có label đó, Pod không có nơi thay thế phù hợp dù rất nhiều node khác còn trống.

**Mẫu lỗi:** Một workload đang gắn nhãn `nodepool=legacy`. Nhóm muốn thu nhỏ toàn bộ pool legacy nhưng chưa sửa placement constraints hoặc chưa tạo pool khác có label phù hợp.

**Xử lý:** xác minh vì sao ràng buộc tồn tại (hardware, license, security, architecture, data locality). Nếu có thể thay đổi, cập nhật node labels/pod scheduling policy qua review và thử workload trên pool thay thế trước khi giảm capacity. **Không xóa nhãn khỏi Pod hoặc gắn nhãn tùy tiện lên node production** chỉ để autoscaler xóa nhanh.

### 4.2. Required node affinity

Ví dụ Pod chỉ được chạy trên các node có disk tier nhất định:

```yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: node.kubernetes.io/instance-type
                operator: In
                values:
                  - example.large
```

`example.large` chỉ là nhãn loại instance giả để giải thích, không phải loại cloud phổ quát. Đây là **hard constraint**: nếu không có node phù hợp, Pod sẽ Pending.

`IgnoredDuringExecution` có nghĩa thay đổi nhãn node sau khi Pod đã chạy **không tự buộc scheduler evict Pod đó** chỉ vì affinity không còn match. Nhưng **khi Pod bị thay thế**, scheduler lại kiểm tra required affinity, nên lỗi có thể chỉ xuất hiện lúc drain/rollout.

### 4.3. Preferred node affinity

```yaml
spec:
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          preference:
            matchExpressions:
              - key: workload-tier
                operator: In
                values: ["compute"]
```

Đây là **ưu tiên**, không phải yêu cầu bắt buộc. Khi thiếu node tier compute, scheduler có thể dùng node khác nếu mọi hard constraints đều thỏa. Vì vậy preferred constraints thường linh hoạt hơn cho scale-down, nhưng không bảo đảm Pod được đặt ở vùng/loại máy mong muốn hay tiết kiệm nhất.

**Không tự đổi required thành preferred** đối với workloads có ràng buộc pháp lý, license, data locality hoặc security.

### 4.4. Pod affinity và anti-affinity

Ví dụ yêu cầu hai replica không ở cùng node:

```yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: payments-api
        topologyKey: kubernetes.io/hostname
```

Khi hai worker nodes chạy hai replicas, việc xóa một worker sẽ để lại một worker có replica. **Pod thay thế không được phép colocate** vì hard anti-affinity và thiếu hostname domain mới.

Điều này có thể là **rào chắn có chủ đích để giữ fault isolation**, không phải “lỗi scheduler”. Muốn duy trì hai replicas với hard anti-affinity, phải có **ít nhất hai placement domains phù hợp**. Xóa node mà không có node thay thế làm giảm năng lực đáp ứng thiết kế HA.

Nếu anti-affinity là preferred, scheduler có thể colocate trong hoàn cảnh thiếu chỗ, nhưng khi đó hai replicas có thể nằm trên cùng node và **không còn chống lỗi node**. Quyết định này cần gắn với SLO, không chỉ tối ưu chi phí.

### 4.5. Pod affinity cũng có thể khóa một node

Một Pod phải chạy cùng hostname với service helper:

```yaml
podAffinity:
  requiredDuringSchedulingIgnoredDuringExecution:
    - labelSelector:
        matchLabels:
          app: local-agent
      topologyKey: kubernetes.io/hostname
```

Nếu chỉ một node có local-agent, Pod cần co-locate không thể chuyển sang node khác khi helper vẫn ở vị trí cũ. Phải xem **tập Pod đang là anchor** và ràng buộc của cả nhóm, thay vì chỉ xét một Pod riêng lẻ.

### 4.6. Node labels và Pod anti-affinity không phải policy phân quyền

Nhãn có thể được cập nhật bởi các chủ thể có quyền; không mặc định là định danh bảo mật mạnh. Nếu chỉ muốn workloads nhạy cảm vào dedicated nodes, kết hợp:

- RBAC/admission cho Pod specs và Node labels.
- Taints/tolerations để chặn Pods không được phép.
- Node affinity phù hợp để **yêu cầu** placement.
- Ràng buộc topology/zone và kiểm tra rủi ro dữ liệu.

Toleration một mình **không bắt buộc Pod chạy trên node có taint đó**; nó chỉ cho phép Pod chịu taint tương ứng.

## 5. Taints, topology spread và domain khả dụng

### 5.1. Taints/tolerations trong bài toán node consolidation

Ví dụ node:

```bash
kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>
```

Trong phần Taints có thể thấy:

```text
dedicated=analytics:NoSchedule
```

Pod không có toleration phù hợp sẽ không được scheduler đặt lên Node đó. Vì thế node khác trông vẫn còn 8 CPU trống nhưng không thể là đích di chuyển cho Pod từ node sắp xóa.

Tình huống ngược: một Pod có toleration để chạy trên node tainted **không nhất thiết được ép** vào node đó. Muốn có placement chính xác, thêm node affinity/selector hợp lệ và đánh giá tác động node pool.

### 5.2. NoSchedule và NoExecute khác nhau

| Effect | Hành vi cơ bản | Liên quan scale-down |
|---|---|---|
| `NoSchedule` | Ngăn Pod mới không có toleration phù hợp được schedule lên node | Hạn chế đích replacement |
| `PreferNoSchedule` | Scheduler cố tránh node, không phải cấm tuyệt đối | Có thể ảnh hưởng lựa chọn nhưng chưa chắc chặn |
| `NoExecute` | Ngoài ảnh hưởng scheduling còn có thể đuổi Pod không toleration đang chạy | Dễ phát sinh disruption ngoài đường scale-down |

Node bị `cordon` có trường `spec.unschedulable: true`. Cordon không phải giống hệt một taint do admin đặt, mặc dù scheduler đều hạn chế placement bình thường lên node đó.

### 5.3. topologySpreadConstraints

Ví dụ API muốn phân bố theo hostname:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: payments-api
```

`whenUnsatisfiable: DoNotSchedule` biểu thị hard constraint. Nếu một node rời đi, những Pod mới có thể không đặt được nếu phân bố trên **các eligible domains** sẽ vi phạm skew/minimum domain rules và các điều kiện scheduling khác.

**Không kết luận chỉ từ số replicas** mà còn phải xét số topology domains đủ điều kiện, Pod labels, nodeAffinity/taints được tính, và các trường như `minDomains`/`nodeAffinityPolicy`/`nodeTaintsPolicy` trong phiên bản Kubernetes sử dụng.

### 5.4. ScheduleAnyway là ưu tiên, không bảo đảm cân bằng hoàn hảo

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: payments-api
```

Khi dùng `ScheduleAnyway`, scheduler **cố ưu tiên** placement cân bằng nhưng không từ chối Pod chỉ vì skew chưa đạt. Điều này có thể làm Pod thay thế được schedule trên một vùng còn chỗ sau scale-down, **đổi lại độ phân tán lỗi giảm**.

Nếu hệ thống cần HA qua 3 zones do SLO, đổi DoNotSchedule thành ScheduleAnyway chỉ để thu nhỏ node có thể là một sự đánh đổi không được phép.

### 5.5. minDomains và bẫy giảm số vùng

Trên cluster hỗ trợ `minDomains`, người vận hành có thể yêu cầu số domain eligible tối thiểu khi dùng DoNotSchedule. Nếu quá ít domain còn khả dụng, bộ tính skew có quy tắc riêng (global minimum có thể được coi là 0). Vì vậy Pod mới có thể Pending khi autoscaler đề xuất xóa node **cuối cùng trong một topology domain**.

Điều tra cần kiểm tra:

1. Topology key là hostname, zone hay rack?
2. Có bao nhiêu eligible nodes/domains thực sự?
3. Pod selectors của spread constraint chọn đúng replicas không?
4. Node affinity/taints có loại bỏ một số domains khỏi phạm vi tính?
5. Requirement là fault tolerance hay chỉ ưu tiên cân bằng?

### 5.6. Hard constraint đôi khi là lựa chọn đúng

Nếu ngân sách yêu cầu “giữ hai replica ở hai availability zones”, scheduler chặn placement trong một zone duy nhất là **cơ chế bảo vệ SLA**. Sửa constraint để thu nhỏ node có thể tăng downtime khi hỏng zone. Quyết định tối ưu phải so chi phí node với chi phí sự cố.

## 6. Tài nguyên và thuộc tính node khiến Pod không fit

Ngoài affinity/topology, scheduler còn kiểm tra:

- CPU, memory và nhiều extended resources theo **requests**.
- Giới hạn số Pods/IPs mà Node/CNI hỗ trợ.
- Ephemeral-storage requests/capacity khi được tính.
- Node architecture, operating system, runtime class compatibility.
- GPU, RDMA, hugepages, device plugins hoặc hardware accelerator.
- HostPort conflicts, volume attach limits và CSI topology.
- Node conditions, taints và các plugin scheduler khác được cấu hình.

### 6.1. Ví dụ CPU fit, RAM không fit

```text
Node A allocatable:
  4 vCPU, 8 GiB RAM

Pods đang ở Node A:
  CPU requests = 2 vCPU
  Memory requests = 7 GiB

Pod cần di chuyển từ Node B:
  CPU request = 500m
  Memory request = 2 GiB
```

CPU có vẻ còn 2 vCPU, nhưng memory request còn 1 GiB, **không fit Pod cần 2 GiB**. Scale-down Node B không hợp lệ nếu không có node khác đáp ứng.

### 6.2. Kube-system/DaemonSet và nguồn resource ẩn

Node allocatable thường thấp hơn capacity vật lý do kube/system reserved và eviction thresholds. DaemonSet (CNI, log collector, security agent…) cũng dùng requests và Pod slots trên mỗi node.

Một phép tính thủ công chỉ dựa trên Deployment Pods có thể **bỏ sót tài nguyên của DaemonSets hoặc Pod hệ thống**. Autoscaler/scheduler có logic riêng cho những thành phần này; quan sát thực bằng:

```bash
kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>

kubectl --context <APPROVED_CONTEXT> \
  get pods -A -o wide --field-selector spec.nodeName=<NODE_NAME>
```

### 6.3. Kỳ vọng CA tạo node mới?

CA chủ yếu **tăng Node khi có Pod unschedulable thuộc phạm vi và điều kiện scale-up**. Nó không nhất thiết tạo node mới chỉ để giúp loại bỏ một node cũ mà tất cả Pod hiện đã chạy, đặc biệt khi scale-up policy/node groups không cho phép hoặc không có pending demand hợp lệ.

Một provisioner hỗ trợ consolidation with replacement có thể chủ động tạo node thay thế theo policy của nó, nhưng **không suy áp dụng điều đó cho CA**. Nếu yêu cầu HA cần thêm zone/hostname, giữ node hiện tại hoặc chuẩn bị capacity replacement phù hợp là một quyết định kiến trúc.

## 7. PodDisruptionBudget (PDB): ngân sách cho gián đoạn tự nguyện

PDB là resource trong API group `policy/v1` để diễn đạt **số lượng Pod của một nhóm workload cần được giữ healthy trong những disruption tự nguyện đi qua Eviction API**. Nó không điều khiển scheduler chọn Node và không tự tạo Pod thay thế.

### 7.1. Những dạng disruption cần phân biệt

| Tình huống | Loại | PDB bảo vệ đến mức nào? |
|---|---|---|
| `kubectl drain` dùng Eviction API | Voluntary | Eviction được kiểm tra theo PDB |
| Node scale-down qua autoscaler sử dụng Eviction API | Voluntary | Phải tôn trọng PDB, cùng các chính sách khác |
| Bảo trì Node có quá trình eviction chuẩn | Voluntary | PDB là một trong các hàng rào |
| Pod bị xóa trực tiếp bằng API Delete | Có thể là thao tác người dùng | **Delete trực tiếp không phải PDB eviction**; đừng dựa vào PDB để chặn |
| Deployment rollout thay Pod | Controller-managed update | PDB không phải bộ điều khiển rollout budget; Deployment strategy có cơ chế riêng |
| Node mất điện/kết nối, phần cứng hỏng | Involuntary | PDB **không ngăn được Node failure** |
| OOMKill, process crash, kubelet restart | Involuntary hoặc thay đổi bên trong Pod | PDB không phải cơ chế giữ process luôn healthy |
| HPA giảm replicas của Deployment | Scale operation | PDB không đồng nghĩa quyền phủ quyết mọi thao tác scale replicas |

**PDB không phải firewall cho Pod, cũng không phải cam kết bất biến “luôn còn N Pod Running”.** Nó là một cơ chế **điều phối gián đoạn tự nguyện**; phải kết hợp readiness, scheduler capacity, ReplicaSet/StatefulSet controller và an toàn ứng dụng.

### 7.2. Manifest minAvailable

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: orders
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

Đọc là: khi eviction tự nguyện xảy ra, hệ thống cố bảo vệ ít nhất **2 Pod healthy** trong tập được chọn, tính theo status/số replicas kỳ vọng của controller.

Điều kiện cần:

- PDB nằm **cùng namespace** với những Pod được chọn.
- `selector` phải khớp labels của các Pod mục tiêu.
- Pods cần đạt Ready để đóng góp vào `currentHealthy` theo semantics PDB.
- Cần hiểu ReplicaSet/Deployment/StatefulSet hay controller quản lý số replicas kỳ vọng.

PDB này **không chọn Node** và **không quy định Pod nào chạy ở zone nào**. Nếu còn 2 Pods healthy và minAvailable 2, eviction mới của một Pod healthy thường bị chặn.

### 7.3. Manifest maxUnavailable

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: orders
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: orders-api
```

Với một Deployment có replicas kỳ vọng hợp lệ, `maxUnavailable: 1` cho phép tối đa một Pod không healthy theo ngân sách voluntary disruption tại thời điểm đánh giá. **Không nên đồng thời cấu hình `minAvailable` và `maxUnavailable` trên cùng PDB**; chọn một trường theo mục tiêu.

`maxUnavailable` hợp với workload có owner controller cho phép tính desired replicas (thông thường các controller có scale subresource như Deployment/StatefulSet). Không áp ví dụ này một cách máy móc cho tập bare Pods không có controller; trường `minAvailable` có thể phù hợp hơn trong một số tình huống đó.

### 7.4. Số nguyên và phần trăm

PDB hỗ trợ biểu diễn:

```yaml
minAvailable: 80%
```

hoặc:

```yaml
maxUnavailable: 25%
```

Khi dùng phần trăm, **Kubernetes làm tròn lên** theo quy tắc tính budget. Ví dụ có 3 replicas kỳ vọng:

- `minAvailable: 80%` → ceil(2,4) = **3** Pod healthy cần giữ → không thể voluntary-evict một Pod healthy nếu chỉ có đúng 3.
- `maxUnavailable: 25%` → ceil(0,75) = **1** unavailable Pod được tính theo budget; điều này có thể vượt tỷ lệ phần trăm biểu diễn khi số replicas nhỏ.

**Số replica nhỏ làm phần trăm có tác động bậc thang.** Không chọn 80%/25% chỉ dựa trên cảm giác; phải thử với min/max replica thật, kể cả khi HPA scale xuống.

### 7.5. Đọc PDB status

```bash
kubectl --context <APPROVED_CONTEXT> -n orders \
  get pdb orders-api-pdb -o wide

kubectl --context <APPROVED_CONTEXT> -n orders \
  describe pdb orders-api-pdb

kubectl --context <APPROVED_CONTEXT> -n orders \
  get pdb orders-api-pdb \
  -o custom-columns=NAME:.metadata.name,ALLOWED:.status.disruptionsAllowed,HEALTHY:.status.currentHealthy,DESIRED:.status.desiredHealthy,EXPECTED:.status.expectedPods
```

Các status cần hiểu:

| Trường | Ý nghĩa |
|---|---|
| `status.currentHealthy` | Số Pod thuộc phạm vi PDB hiện được tính healthy |
| `status.desiredHealthy` | Số Pod healthy muốn giữ theo minAvailable/maxUnavailable |
| `status.expectedPods` | Số Pod kỳ vọng dùng để tính budget trong model controller |
| `status.disruptionsAllowed` | Số eviction tự nguyện có thể được chấp nhận theo PDB ở trạng thái quan sát |
| `status.conditions` | Trạng thái/điều kiện cập nhật budget của controller |
| `status.disruptedPods` | Theo dõi các Pod đã được chấp nhận eviction trong giai đoạn xử lý, nếu được ghi |

Các giá trị **do PDB controller cập nhật bất đồng bộ**, không bảo đảm tức thời. Eviction còn phải kiểm tra trạng thái mới nhất, và nhiều eviction đồng thời có thể làm available budget thay đổi. Không coi số `ALLOWED=1` trong một lần `kubectl get` là quyền vĩnh viễn để xóa bất cứ Pod nào.

### 7.6. Ví dụ tính budget

Giả sử một Deployment có 3 replicas kỳ vọng và tất cả đều Ready:

| PDB | Expected | Current healthy | Desired healthy | Disruptions allowed (điển hình) |
|---|---:|---:|---:|---:|
| `minAvailable: 3` | 3 | 3 | 3 | 0 |
| `minAvailable: 2` | 3 | 3 | 2 | 1 |
| `minAvailable: 1` | 3 | 3 | 1 | 2 |
| `minAvailable: 80%` | 3 | 3 | 3 | 0 |
| `maxUnavailable: 1` | 3 | 3 | 2 | 1 |
| `maxUnavailable: 25%` | 3 | 3 | 2 | 1 |

Các con số được **minh họa trong điều kiện steady state**, không có Pod đang terminating, PDB chồng lấp, tình huống unhealthy, rollout, hoặc status trễ. Trong thực tế, lệnh đọc API và controller implementation là nguồn kết quả chính xác.

### 7.7. Khi readiness tụt, ngân sách có thể về 0

Deployment kỳ vọng 3 Pod, PDB `minAvailable: 2`:

```text
Tất cả Ready: currentHealthy=3, desiredHealthy=2 → allowed khoảng 1
Một Pod NotReady: currentHealthy=2, desiredHealthy=2 → allowed khoảng 0
Hai Pod NotReady: currentHealthy=1, desiredHealthy=2 → allowed 0
```

**Node A chỉ có một Pod Ready nhưng PDB đang hết ngân sách** có thể không drain được vì các Pod khác ở node khác chưa Ready. Vì thế đôi khi phải điều tra readiness/dependency hoặc sửa lỗi rollout trước khi tiếp tục thu nhỏ node, thay vì tăng thời gian timeout drain vô hạn.

### 7.8. PDB selector là vấn đề nghiêm trọng

Trong API `policy/v1`, **selector rỗng dạng `{}` có thể chọn mọi Pod trong namespace** (khác semantics từng tồn tại ở API beta cũ). Việc thiếu selector hoặc sai nhãn cũng có thể gây PDB không bảo vệ đúng workload.

Ví dụ nguy hiểm nếu không chủ đích:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: too-broad-pdb
  namespace: orders
spec:
  minAvailable: 1
  selector: {}
```

Không apply ví dụ này trong namespace dùng chung. Nó có thể làm phạm vi PDB quá rộng, khiến ngân sách eviction của nhiều workload bị cộng vào một nhóm ngoài ý định.

Hãy dùng `matchLabels` chính xác, bảo đảm nhãn ổn định qua Deployment rollout và review mỗi thay đổi selectors.

## 8. PDB có thể chặn node drain đến bao giờ?

### 8.1. PDB bằng số replicas

Một Deployment có 2 replicas, đều Ready, và:

```yaml
spec:
  minAvailable: 2
```

Nếu node ứng viên chứa một Pod, việc eviction Pod healthy sẽ làm số healthy còn 1, **vi phạm PDB**. Node có thể bị giữ lại không phải vì scheduler thiếu tài nguyên mà vì **chính sách availability cấm disruption**.

Đây là một thiết kế có thể đúng nếu dịch vụ không được phép mất bất kỳ replica nào. Nhưng nếu autoscaling node/consolidation là yêu cầu, cần **headroom/replica dư hoặc chiến lược điều phối bảo trì**, không tự đặt PDB để tạo cảm giác HA rồi kỳ vọng node tự xóa.

### 8.2. PDB minAvailable lớn hơn số replicas

Ví dụ `replicas: 2` nhưng `minAvailable: 3`. PDB đòi giữ 3 healthy trong khi workload chỉ mong đợi 2. Eviction tự nguyện của healthy Pods có thể **không bao giờ có budget** trong steady state.

Đây là cấu hình mismatch cần báo owner. Có thể do HPA `minReplicas` vừa giảm, thay đổi Deployment spec hoặc copy PDB từ môi trường lớn hơn.

### 8.3. Single replica với PDB bảo vệ tuyệt đối

```yaml
spec:
  minAvailable: 1
```

Một Pod duy nhất Ready → voluntary eviction thường bị chặn để giữ ít nhất 1 healthy. Điều này **không bảo đảm dịch vụ HA**: Node crash vẫn có thể làm mất Pod. PDB chỉ có thể khiến bảo trì/scale-down khó hơn trong khi sự cố bất ngờ vẫn xảy ra.

Nếu cần availability khi maintenance, xem xét có thêm replicas, placement đa node/zone, ứng dụng có khả năng chịu failover và test readiness/sessions.

### 8.4. PDB unhealthyPodEvictionPolicy

Một Pod mắc kẹt NotReady đôi khi khiến node drain không tiến được. Field `unhealthyPodEvictionPolicy` cho phép chọn hành vi eviction đối với Pod unhealthy theo semantics version hỗ trợ:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: example-pdb
  namespace: orders
spec:
  minAvailable: 2
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: orders-api
```

Ý tưởng `AlwaysAllow`: cho phép eviction các Pod **unhealthy** phù hợp ngay cả khi ngân sách healthy đã căng, giúp tránh drain bị mắc ở Pod không sẵn sàng. Mặc định `IfHealthyBudget` có semantics bảo thủ hơn cho unhealthy Pods.

**Không hiểu `AlwaysAllow` là bỏ qua PDB cho mọi Pod.** Healthy Pods vẫn chịu budget, và ứng dụng/replica vẫn cần sức khỏe. Hãy dùng field này theo version policy/v1 thực tế, đánh giá sự cố nếu Pod NotReady vẫn giữ công việc hoặc dữ liệu quan trọng, và thử trên staging trước.

### 8.5. PDB không hạn chế direct deletion như eviction

`kubectl delete pod ...` có thể yêu cầu deletion trực tiếp, không phải `pods/eviction`. Vì thế có thể xóa Pod dù `disruptionsAllowed=0`, nhưng như vậy **bỏ qua hàng rào availability** mà bạn đang dựa vào.

Không dùng `kubectl delete pod --force --grace-period=0` để né PDB khi node scale-down bị chặn. Với StatefulSet/database có PVC RWO, force deletion còn có rủi ro **hai writers** khi node cũ mất kết nối.

### 8.6. PDB cũng không kiểm soát Deployment rollout như một runbook drain

Deployment có `strategy.rollingUpdate.maxUnavailable` và `maxSurge` để điều tiết quá trình cập nhật replicas. PDB mô tả ngân sách cho voluntary disruption **qua Eviction API**, không phải một thay thế tuyệt đối cho Deployment rolling update strategy.

Nếu rollout đang làm một số Pods NotReady, ngân sách PDB có thể về 0 và chặn drain **song song**. Không thực hiện node consolidation lớn cùng thời điểm Deployment/StatefulSet rollout quan trọng nếu chưa có kế hoạch phối hợp.

### 8.7. PDB chồng lấp

Nếu nhiều PDB trong một namespace có selectors chồng lấp cùng Pod, Eviction API có thể từ chối eviction trong tình huống chồng lấp không thể áp một ngân sách duy nhất hợp lệ. **Không tạo PDB cấp namespace rộng rồi đồng thời tạo PDB theo từng Deployment với giả định “ngân sách sẽ cộng/nhân” tự động.**

Khi điều tra:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pdb -o yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --show-labels -o wide
```

Đối chiếu selectors và owners, giảm overlap bằng review chứ không đơn giản xóa policy bảo vệ đang dùng trong production.

### 8.8. PDB phụ thuộc trạng thái Ready, không chỉ Running

Pod `Running` nhưng container readiness probe thất bại có thể **không được tính healthy**. Nếu PDB đang `disruptionsAllowed=0` do nhiều Pods NotReady, điều đầu tiên cần làm thường là:

1. Xem Deployment/StatefulSet desired vs available.
2. Kiểm tra readiness/liveness, Pod startup, endpoint dependencies.
3. Xem rollout đang dở, image pull, OOM, DNS/network hoặc CSI errors.
4. Chỉ tiến hành drain khi số healthy và policy đã ổn theo SLO.

Không tăng timeout drain rồi để một quá trình automation chạy mãi với thông báo “Cannot evict pod as it would violate the pod's disruption budget”.

## 9. HPA, PDB và quy mô replica biến động

### 9.1. HPA scale xuống có thể làm PDB đột nhiên chặt hơn

Giả sử PDB dùng `minAvailable: 80%`:

```text
HPA desired replicas = 10:
  desiredHealthy ≈ 8
  Có thể evict một số Pod nếu cả 10 Ready

HPA desired replicas = 3:
  desiredHealthy = ceil(2,4) = 3
  Với 3 Ready, disruptionsAllowed = 0
```

Trong thời gian tải thấp, HPA thu nhỏ Pod có thể khiến PDB **không cho evict replica còn lại**. Node autoscaler vì vậy có thể không giảm số node tương ứng. Đây là kết quả hợp lý của hai chính sách độc lập, không phải HPA hay CA “hỏng”.

### 9.2. maxUnavailable theo phần trăm có thể khác kỳ vọng

Với `maxUnavailable: 25%`:

```text
4 expected replicas → ceil(1,00) = 1 unavailable
3 expected replicas → ceil(0,75) = 1 unavailable
2 expected replicas → ceil(0,50) = 1 unavailable
1 expected replica  → ceil(0,25) = 1 unavailable
```

Với một replica, cho phép unavailable một replica **có thể làm service tạm không có endpoint healthy** dù PDB chứa “25%”. Khi chọn PDB, phải hiểu availability SLO và **quy tắc làm tròn**, không mặc định phần trăm luôn giữ ít nhất một Pod.

### 9.3. HPA scale-up không tự dọn mọi ràng buộc

Nếu HPA tăng từ 3 lên 6 Pods nhưng hard anti-affinity yêu cầu một Pod mỗi hostname và cluster chỉ có 3 eligible workers, thêm ba Pod Pending. Node autoscaler có thể tăng node nếu còn khả năng và cấu hình phù hợp, nhưng bị hạn chế node pool labels, zones, GPU, quotas hoặc provider capacity.

Khi HPA lại scale xuống, nodes mới có thể trở thành scale-down candidates. PDB, data locality và disruption policies vẫn ảnh hưởng khả năng loại bỏ.

### 9.4. Ngân sách gián đoạn nên được kiểm thử ở minReplicas

Một checklist:

| Câu hỏi | Vì sao quan trọng |
|---|---|
| `HPA.minReplicas` là bao nhiêu? | Budget thấp nhất lúc tải thấp |
| `HPA.maxReplicas` là bao nhiêu? | Placement và chi phí tải cao |
| PDB là số tuyệt đối hay phần trăm? | Cách làm tròn thay đổi theo replicas |
| Có hard anti-affinity/spread không? | Số nodes tối thiểu cần giữ |
| Mỗi Pod có PVC riêng hay shared? | Attach/migration constraints |
| App chịu được mất tạm một replica? | Xác định maxUnavailable hợp lý |
| Có load balancer draining và retries? | PDB không tự bảo đảm zero errors |

### 9.5. Khả năng thu nhỏ và khả năng chịu lỗi phải được đánh đổi có ý thức

Một service có yêu cầu **mỗi replica ở một zone riêng** sẽ có **mức node tối thiểu** khác một service cho phép nhiều replicas cùng zone/node. Nếu muốn autoscaler giảm chi phí sâu hơn, nhóm phải thống nhất độ chịu lỗi chấp nhận được, không sửa PDB hoặc hard topology constraints trong thầm lặng.

## 10. Volume và PVC: vì sao dữ liệu có thể giữ node lại?

Khác với một Pod stateless có thể được dựng lại từ image/configuration, một Pod stateful cần tiếp tục truy cập **cùng dữ liệu**. Kubernetes không tự di chuyển dữ liệu bền vững giữa những thiết bị vật lý hoặc vùng cloud chỉ vì scheduler chọn một node mới.

### 10.1. Phân biệt bốn lớp

```text
Pod/StatefulSet
   |
   +-- PVC (nhu cầu dung lượng và mode/access)
           |
           +-- PV (volume cụ thể và topology)
                   |
                   +-- CSI / cloud / local storage backend
```

- **PVC** là yêu cầu của workload trong namespace.
- **PV** đại diện một volume đã được cấp/bind, có mode, access, capacity, nodeAffinity và reclaim policy khi phù hợp.
- **StorageClass** điều khiển cách provision, binding, topology và expansion.
- **CSI driver/backend** thực hiện attach, stage, mount, publish, detach theo khả năng.

Node autoscaler có thể nhận ra Pod dùng PVC, nhưng **không thể giả định PVC nào cũng có thể attach lên node khác**. Phải xét **PV topology + driver access capability + dữ liệu + Pod scheduling**.

### 10.2. Local PV có thể gắn dữ liệu vào một node

Ví dụ PV local (chỉ giải thích, **không apply**):

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: example-local-data
spec:
  capacity:
    storage: 20Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: example-local
  local:
    path: /var/local/example-data
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - example-worker-a
```

Đây là **đoạn mô phỏng**: path, class và Node hostname không phải tài nguyên đã tồn tại. Nó biểu diễn dữ liệu nằm ở Node `example-worker-a`. Nếu node đó bị xóa và không có dữ liệu được migrate sang storage khác, Pod không thể chỉ chuyển sang Node B rồi dùng dữ liệu cũ như trước.

**Local PV khác network disk:** local PV có ràng buộc topology trực tiếp với node cụ thể. Để loại bỏ node, thường phải có kế hoạch **di chuyển/nhân bản dữ liệu bằng công cụ ứng dụng hoặc storage**, thay vì chỉ tăng replicas hoặc xóa Pod.

### 10.3. HostPath cũng không phải storage di chuyển được

`hostPath` mount đường dẫn trên node host vào Pod. Nếu Pod mới chạy ở node khác, cùng path có thể chỉ là **thư mục hoàn toàn khác**, hoặc không tồn tại.

Không dùng `hostPath` cho dữ liệu quan trọng rồi kỳ vọng Cluster Autoscaler tự di chuyển dữ liệu khi xóa node. Từ góc độ bảo mật, hostPath còn mở ra rủi ro truy cập filesystem của node; cần kiểm soát Pod Security/admission.

### 10.4. emptyDir và dữ liệu không bền vững

`emptyDir` sống theo vòng đời Pod trên Node; khi Pod bị xóa để reschedule, **nội dung của emptyDir bị mất**. Nó phù hợp cache/scratch khi ứng dụng có thể tái tạo dữ liệu, không phù hợp dữ liệu cần bảo toàn mà chưa có checkpoint.

Ví dụ:

```yaml
volumes:
  - name: cache
    emptyDir:
      sizeLimit: 2Gi
```

Trong CA, Pod dùng local storage có thể bị đánh giá theo flag/policy liên quan tới local storage, loại volume và annotation, **tùy phiên bản và cấu hình**. Karpenter và các autoscaler khác có logic khác. Không coi mọi emptyDir là blocker tuyệt đối cũng không coi mọi emptyDir an toàn để xóa; **nghiệp vụ phải chấp nhận mất cache/scratch**, và controller phải cho phép disruption.

### 10.5. RWO không có nghĩa “Pod chỉ chạy trên Node cũ”

Một PVC `ReadWriteOnce` thường chỉ cho phép volume được mount read-write bởi **một Node** tại một thời điểm, nhưng backend dạng network/block có thể **detach khỏi Node cũ rồi attach sang Node mới** nếu topology và driver hỗ trợ.

Vì vậy **RWO không tự chặn mọi node scale-down**. Điều kiện cần:

1. Pod/writer cũ ngừng sử dụng volume an toàn.
2. Volume được unmount/unpublish/detach đúng trình tự.
3. Node mới nằm trong zone/topology/backend accessibility.
4. CSI controller/node driver hỗ trợ attach/publish thành công.
5. App xử lý startup/recovery và dữ liệu nhất quán.

Nếu một bước thất bại, Pod thay thế có thể `Pending` hoặc `ContainerCreating` dù PVC `Bound`.

### 10.6. RWO khác RWOP, RWX

| Access mode | Ý nghĩa đơn giản | Liên quan node thu nhỏ |
|---|---|---|
| `ReadWriteOnce` | Một Node writer theo khả năng backend; nhiều Pod cùng Node có thể dùng | Cần detach/attach khi đổi Node; không là lock một Pod |
| `ReadWriteOncePod` | Một Pod sử dụng PVC theo semantics CSI/version hỗ trợ | Bảo vệ phạm vi Pod writer; reschedule vẫn phụ thuộc CSI/zone |
| `ReadWriteMany` | Nhiều Node có thể mount read-write nếu backend cho phép | Có thể linh hoạt placement hơn, nhưng vẫn cần app consistency |
| `ReadOnlyMany` | Nhiều Node có thể mount read-only khi hỗ trợ | Phù hợp một số shared-read workloads, không giải quyết writer |

**Không đánh đồng “RWX = an toàn khi nhiều database writers”**. Shared filesystem hoặc raw block nhiều writers vẫn cần locking/transactions/fencing theo ứng dụng.

### 10.7. Multi-Attach và Node đang mất kết nối

Pod database dùng RWO chuyển từ Node A sang Node B. Nếu backend còn thấy volume attached tại A, CSI có thể trả:

```text
Multi-Attach error for volume ...
```

Một tình huống đặc biệt nguy hiểm: Node A mất kết nối Kubernetes nhưng **process ứng dụng ở Node A còn ghi**. Force-detach và attach cùng volume ở B có thể dẫn đến split-brain/corruption tùy storage backend.

**Không xử lý bằng force-delete Pod, force-detach hoặc xóa `VolumeAttachment` bừa bãi.** Cần xác minh writer cũ đã dừng, thực hiện fencing theo backend và runbook của đội storage.

### 10.8. PV nodeAffinity và zone

Một disk cloud chỉ attach được trong zone A thường có topology binding tương ứng. Giả sử:

```text
Node A: zone-a  (Pod db-0, PV db-data thuộc zone-a)
Node B: zone-b  (CPU trống)
Node C: zone-b  (CPU trống)
```

Nếu Node A là node duy nhất trong zone-a và PV chỉ được dùng ở zone-a, **không thể move db-0 sang B/C** dù họ dư tài nguyên và PDB đã allow. Phải giữ/khởi tạo node tương thích ở zone-a hoặc có **storage/data migration** đã được phê duyệt.

Đừng sửa PV nodeAffinity để giả rằng disk trở thành multi-zone. Node affinity là **ràng buộc phản ánh hạ tầng**, không tạo tính năng storage mới.

### 10.9. WaitForFirstConsumer không sửa topology của PV đã Bound

StorageClass:

```yaml
volumeBindingMode: WaitForFirstConsumer
```

có thể trì hoãn provisioning/binding để chọn topology dựa trên Pod đầu tiên. Điều đó hữu ích khi **tạo PVC mới**, nhưng sau khi PVC đã Bound với volume ở zone cụ thể, việc evict Pod **không làm disk cũ tự được provision lại ở zone khác**.

Trong scale-down, phải xét **volume hiện hữu**, không dùng lý do "StorageClass có WFFC" để kết luận PVC đã Bound có thể chuyển sang mọi node.

### 10.10. CSI attach limits và Node mới

Node có thể có giới hạn số volume attach cùng lúc. Scheduler và CSI node allocatable volume count/capacity có thể hạn chế việc dồn nhiều stateful Pods lên một node, ngay cả khi CPU/RAM còn.

Các loại lỗi:

- Scheduler báo không có node phù hợp do volume limits.
- CSI controller trả lỗi attach hoặc quota.
- Node publish/stage thất bại do mount/device access.
- Dữ liệu đã attach nhưng Pod không Ready vì filesystem/app recovery.

Không nới giới hạn volume của driver bằng thông số ngẫu nhiên. Chọn Node có khả năng attach phù hợp hoặc phân bố workload an toàn.

## 11. Stateless, StatefulSet và dữ liệu khi consolidation

### 11.1. Deployment stateless dễ di chuyển hơn, nhưng vẫn có PDB

Một Deployment frontend không dùng PVC, có requests nhỏ, không hard affinity, readiness probe đúng và replicas đủ thường là workload dễ evict hơn. Tuy nhiên:

- PDB có thể ngăn eviction.
- Anti-affinity/topology spread vẫn có thể chặn replacement.
- Cần graceful shutdown cho HTTP/gRPC/WebSockets.
- HPA scale thấp có thể làm budget về 0.
- Các client có thể gặp lỗi trong khoảng EndpointSlice/LoadBalancer hội tụ.

**Stateless không đồng nghĩa “xóa Pod bất kỳ lúc nào không có tác động”.**

### 11.2. StatefulSet có identity/PVC theo ordinal

StatefulSet thường cung cấp tên Pod ổn định (ví dụ `db-0`, `db-1`), danh tính DNS và PVC riêng qua `volumeClaimTemplates`. Việc xóa `db-1` có thể tạo lại một Pod tên `db-1` trên node khác nhưng **vẫn yêu cầu cùng PVC của ordinal đó**.

Ví dụ phần template:

```yaml
volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      storageClassName: example-zone-csi
      accessModes:
        - ReadWriteOnce
      volumeMode: Filesystem
      resources:
        requests:
          storage: 20Gi
```

Trích này chỉ để học, StorageClass là placeholder. Với 3 replicas, PVC có thể là `data-db-0`, `data-db-1`, `data-db-2`. **PVC của db-1 không đổi zone chỉ vì Pod db-1 được tạo lại**.

### 11.3. PDB của database không thay thế quorum

Giả sử database 3 members cần đa số 2 để phục vụ ghi. PDB `minAvailable: 2` giảm nguy cơ drain hai Pods healthy cùng lúc, nhưng:

- PDB Ready status có thể không phản ánh quorum/leader state đúng lúc.
- Node/zone failure ngoài ý muốn không chờ PDB.
- PVC multi-attach/zone ảnh hưởng khôi phục member.
- Network partitions hoặc replication lag có thể khiến quorum mất dù Pods Ready.
- Cluster controller/database operator có thể có logic an toàn thêm.

Quorum, replication, leader election, backup và fencing **thuộc ứng dụng/operator**, không phải được Kubernetes PDB tự triển khai.

### 11.4. Không tự giảm PDB database chỉ để xóa node

Nếu `db-0` là leader hoặc member giữ quorum ở node mục tiêu, chỉnh PDB `minAvailable: 3` thành `minAvailable: 1` để cưỡng ép drain có thể khiến cluster còn không đủ quorum. Đặc biệt với một database đơn replica, không có Pod thay thế Ready tức thì để duy trì dịch vụ.

Trước thay đổi, cần owner/operator xác nhận:

1. Healthy members, leader/follower, replication lag.
2. Số failure domains còn lại.
3. PDB và quy trình rolling maintenance được vendor hỗ trợ.
4. Volume detach/attach và restore path.
5. Backup/recovery RPO/RTO.
6. Cửa sổ tác động SLO và kế hoạch rollback.

### 11.5. PVC retention khác node scale-down

Xóa một node không đồng nghĩa xóa PVC. Ngược lại, xóa PVC có thể kích hoạt PV `reclaimPolicy: Delete` và xóa backend storage. StatefulSet có `persistentVolumeClaimRetentionPolicy` với semantics riêng khi scale/delete StatefulSet.

**Đừng xóa PVC hoặc sửa reclaim policy để giải quyết Pod scheduling Pending** khi đang node consolidation; nó có thể phá dữ liệu thật. Cần tách ba vòng đời: Pod, Node và PVC/PV/backend.

## 12. Pod đặc biệt và các cơ chế chặn khác

### 12.1. DaemonSet

DaemonSet thường duy trì một Pod trên mỗi node phù hợp để chạy CNI/logging/security agent. Khi drain, công cụ `kubectl drain` thường cần `--ignore-daemonsets` để **bỏ qua việc cố evict DaemonSet Pods**; các Pod đó do DaemonSet controller quản lý theo vòng đời node, không phải được di chuyển như Deployment Pods.

**Bỏ qua DaemonSet không có nghĩa xóa được mọi dữ liệu trên node**. Các agent có thể cần flush logs, shutdown hooks hoặc phối hợp với node termination. Hành vi CA/Karpenter với DaemonSet overhead còn phụ thuộc controller/instance type.

### 12.2. Mirror/static Pod và system Pods

Static Pods được kubelet quản lý từ manifest trên node, không được scheduler tạo lại trên node khác theo cách Deployment. `kubectl drain` không thể xóa mirror Pod như một normal managed Pod.

Một số autoscaler có guardrails với các kube-system Pods/critical components, PDB và cấu hình bảo vệ. Với CA, các cờ liên quan tới skip-nodes-with-system-pods và local-storage có tồn tại trong một số phiên bản, nhưng **không nêu giá trị mặc định chung cho mọi bản và provider**. Với Karpenter, có cơ chế disruption khác.

Không bỏ qua bảo vệ kube-system/etcd/control-plane chỉ để giảm chi phí.

### 12.3. Pods không có controller

Một Pod được tạo trực tiếp không có Deployment/Job/StatefulSet owner có thể **không được tái tạo tự động** sau eviction. Một số phiên bản/config của autoscaler có thể tránh evict những Pod đó hoặc yêu cầu explicit protection policy.

Nếu Pod chứa công việc quan trọng, dùng controller phù hợp hoặc lập kế hoạch bảo trì theo owner, không xóa nó rồi kỳ vọng scheduler tự sinh bản thay thế.

### 12.4. Annotation bảo vệ eviction

Trong một số triển khai CA, annotation ví dụ:

```yaml
metadata:
  annotations:
    cluster-autoscaler.kubernetes.io/safe-to-evict: "false"
```

có thể làm autoscaler tránh tự evict Pod theo policy phiên bản tương ứng. Với Karpenter, có thể gặp annotation bảo vệ disruption như:

```yaml
metadata:
  annotations:
    karpenter.sh/do-not-disrupt: "true"
```

**Đây là những cơ chế implementation-specific**, không phải field API chuẩn khiến mọi `kubectl drain` hay mọi autoscaler vĩnh viễn không được phép xóa Pod. Một số dạng disruption bắt buộc/expiration, tình huống đặc biệt và phiên bản controller có cách xử lý khác nhau.

Không xóa các annotation này trên production trước khi tìm hiểu vì sao workload cần được bảo vệ: cache dữ liệu, migration, single writer, batch jobs hay trạng thái không có checkpoint.

### 12.5. Pod Priority và graceful termination

Pod priority, preemption, system-critical priority, `terminationGracePeriodSeconds` và `preStop` có thể ảnh hưởng cách hệ thống ưu tiên/đợi eviction/termination. Một Pod có termination grace dài có thể làm node drain chậm **dù PDB đã allow**.

Một Pod ưu tiên thấp không tự thành ứng viên có thể xóa nếu nó dùng local PV không thể move hoặc có protection policy. Preemption cũng không biến một node sai zone thành node có volume attachment hợp lệ.

### 12.6. Workload ngắn hạn và batch jobs

Job/CronJob Pods có thể đang chạy giao dịch không idempotent hoặc ghi checkpoint. Eviction giữa chừng có thể khiến job được retry/tiếp tục tùy `restartPolicy`/Job spec, nhưng **không bảo đảm side effects không bị lặp**.

Đối với batch workloads dài:

- Thiết kế checkpoint trên storage phù hợp, không dựa duy nhất vào `emptyDir`.
- Chọn graceful termination và retry/idempotency.
- Xác định thời điểm có thể bị evict theo policy/controller.
- Đừng giả định Job Pod không có PDB là mặc nhiên an toàn để xóa.

### 12.7. Disruption budgets của node provisioner

Karpenter NodePool có thể cấu hình disruption budgets (tùy phiên bản) để giới hạn số Node được disruption đồng thời theo reason/schedule/percentage/nodes. Đây **không phải PDB** và không được tính như cùng một ngân sách.

Một node có Pod mà PDB cho phép eviction nhưng NodePool disruption budget bằng 0 vẫn có thể **không được voluntary-consolidate**. Ngược lại, NodePool budget mở không có nghĩa được bỏ qua PDB.

Với CA, concurrency, delays, candidate selection và cấu hình node group đóng vai trò tương đương về giới hạn hành vi nhưng tên/tính năng khác. Runbook phải chỉ rõ **ai đang điều khiển Node**.

## 13. CA, Karpenter và lý do node vẫn còn

### 13.1. Cluster Autoscaler không xóa ngay node vừa ít tải

Trong CA, node thường phải vượt qua các điều kiện về việc được xem là unneeded, **thời gian chờ**, mô phỏng khả năng đặt Pods lên nodes khác, khả năng giảm node group, và những guardrails riêng. Các phiên bản có các cấu hình/flag như:

- `--scale-down-unneeded-time` hoặc thiết lập thời gian đủ dài trước scale-down.
- `--scale-down-utilization-threshold` đối với các loại candidate/mode liên quan.
- Các delay sau scale-up/scale-down/delete failures.
- Skip/protection behavior đối với system pods hoặc local storage tùy phiên bản.
- Unremovable node backoff và concurrent candidate/disruption limits.

**Không copy các giá trị mặc định hoặc flag từ bài viết cũ sang mọi bản CA.** Tên và semantics có thể thay theo phiên bản và provider. Lệnh `kubectl describe node` không hiển thị đầy đủ quyết định của CA; cần controller logs, events/config status và provider node group.

### 13.2. Những lý do “unremovable” có thể gặp

| Lý do | Ví dụ | Cần kiểm tra |
|---|---|---|
| Pod không thể move | Hard nodeAffinity chỉ match node mục tiêu | Có node replacement phù hợp? |
| Không đủ resource ở node còn lại | Memory request 4Gi nhưng chỉ còn 1Gi | Allocatable, requests, DaemonSet overhead |
| PDB budget bằng 0 | Hai replicas Ready, `minAvailable: 2` | PDB status và readiness/rollout |
| Local volume | Local PV nodeAffinity pin node | Kế hoạch data migration/restore |
| Multi-attach/zone | RWO PV zone A, target node zone B | PV nodeAffinity/CSI/backend attach |
| Pod hệ thống | Critical/daemon/static/unmanaged Pod | Phạm vi được hỗ trợ bởi controller |
| Taint | Node còn lại tainted NoSchedule | Tolerations và security/isolation |
| Node group min | Pool ở minSize | Node group/NodePool limits |
| Disruption concurrency | NodePool budget hoặc CA delays | Cấu hình controller và thay đổi đang chạy |
| Capacity thay thế | Spot capacity không có ở zone hợp lệ | Cloud provider quotas/capacity |
| Không đủ thời gian | Node mới trở nên rảnh | Delays/observation window |

Một node có thể thuộc **nhiều hàng** trong bảng. Khi điều tra, đừng sửa hết các điều kiện cùng lúc vì sẽ khó biết nguyên nhân thật và dễ mất khả năng rollback.

### 13.3. CA scale-down simulation không phải một cuộc drain đầy đủ

Autoscaler có thể **dự đoán** rằng tất cả movable Pods sẽ fit trên nodes còn lại, nhưng trạng thái thay đổi trước khi eviction hoàn thành:

- HPA có thể scale workload khác lên trong lúc đó.
- Pod mới đến trước, chiếm tài nguyên.
- CSI detach/attach bị chậm hoặc lỗi.
- PDB budget giảm do một Pod khác NotReady.
- Node mới gặp taint/condition ngoài dự kiến.

Vì vậy giảm Node vẫn cần **reconciliation, retry, backoff và observability**. Khi thấy node được chọn rồi hủy consolidation, chưa chắc đó là bug; có thể controller phát hiện điều kiện thay đổi.

### 13.4. Karpenter: consolidation khác scale-down utilization

Trong những deployment Karpenter hỗ trợ, controller có thể consolidation:

- Xóa node trống.
- Xóa node underutilized và chuyển Pod sang nodes khác.
- Thay một số nodes bằng node phù hợp/hiệu quả hơn nếu ràng buộc và policy cho phép.

Nhưng quyền quyết định vẫn bị giới hạn bởi Pod constraints, PDB, volume topology, disruption budget/annotations và cloud capacity. Những đối tượng như NodePool/NodeClaim, `disruption.consolidationPolicy`, `consolidateAfter`, `expireAfter` và ngân sách thay đổi theo API/version.

**Không coi Karpenter là một Cluster Autoscaler với tên flag khác.** Nếu cluster dùng Karpenter, điều tra NodePool/NodeClaim/Events của nó; nếu dùng CA, điều tra logs và node group CA đang quản lý. Nếu dùng cả hai trên cùng phạm vi node một cách sai thiết kế, có thể gây tranh chấp điều khiển vòng đời node; cần platform team xác nhận ownership.

### 13.5. “Disruption budget” của provisioner khác PDB

Ví dụ:

```text
PDB của API:                disruptionsAllowed = 1
Karpenter NodePool budget:  không cho voluntary disruption
-----------------------------------------------
Kết quả: node có thể vẫn không được consolidation
```

Hoặc:

```text
NodePool budget:            còn quota
PDB của API:                disruptionsAllowed = 0
-----------------------------------------------
Kết quả: eviction API vẫn có thể bị chặn
```

Hai cơ chế có **phạm vi quản lý khác nhau**. NodePool budget giới hạn node disruptions của provisioner; PDB giới hạn Pod evictions thuộc scope policy. Chúng không cộng như hai đại lượng cùng đơn vị.

### 13.6. Node không bị xóa vì node pool min size

Nếu một node group đã ở `minSize=2`, autoscaler tuân thủ mức tối thiểu dù một node trống. Tương tự NodePool có giới hạn/requirements liên quan.

Đây là **hạn chế hạ tầng chủ đích**. Nếu cần giảm min size, phải kiểm tra yêu cầu redundancy, zone coverage, DaemonSet/system pods và khả năng scale-up khi tải trở lại.

### 13.7. Không đọc metrics bằng một timestamp duy nhất

Autoscaler là vòng điều khiển, nên:

- Một node `Ready`/ít tải tại thời điểm 10:00 chưa chắc đủ điều kiện lúc 10:01.
- Một Pod `Ready` có thể thành NotReady ngay trước Eviction API.
- Status `disruptionsAllowed` là snapshot, không phải lease cho toàn bộ drain.
- Cloud node deletion/volume detach có thể bất đồng bộ.

Để kết luận, cần chuỗi **events/logs theo thời gian** cùng timestamps của node, Pod, PDB và PVC.

## 14. Ma trận tổng hợp: vì sao một node không thể thu nhỏ

Giả sử node `worker-b` đang có:

```text
orders-api-1:   Deployment, PDB minAvailable 3/3
ledger-db-0:    StatefulSet, local PV pin worker-b
metrics-agent:  DaemonSet
batch-job-x:    Job, emptyDir scratch, no checkpoint
```

Nếu chỉ sửa PDB của API cho phép evict, node vẫn có thể **không** loại bỏ an toàn vì ledger-db cần local PV và batch job chưa checkpoint. Nếu chỉ migrate ledger-db, PDB và batch job vẫn phải được xem xét.

| Pod | Quyền disruption | Scheduling replacement | Storage/data | Kết luận |
|---|---|---|---|---|
| orders-api-1 | PDB 0 allowed | Có thể fit nếu đủ nodes | Không PVC | PDB đang chặn |
| ledger-db-0 | PDB có thể cho phép | PV pin worker-b | Local PV không tự move | Cần data migration/Node giữ lại |
| metrics-agent | Do DaemonSet quản lý | Mỗi Node mới có Pod theo controller | Chủ yếu agent state | Xem policy DaemonSet/controller |
| batch-job-x | Có thể evict theo API | Job có thể retry | emptyDir mất nếu Pod bị xóa | Cần checkpoint/idempotency |

Đây là lý do cần phân tích **từng Pod** rồi hợp lại cho Node, không chỉ đọc tổng CPU request.

### 14.1. Xác định Pods trên Node

```bash
kubectl --context <APPROVED_CONTEXT> \
  get pods -A -o wide --field-selector spec.nodeName=<NODE_NAME>
```

Với từng Pod:

1. Namespace, owner/controller là gì?
2. Pod có `priorityClassName`, protection annotations, local storage?
3. Tồn tại PDB nào chọn Pod? Budget còn bao nhiêu?
4. Hard selectors/affinity/spread có thể khớp các nodes còn lại không?
5. Pod dùng PVC? PVC Bound tới PV/zone/driver nào?
6. Application có graceful shutdown, restore/recovery và retry?
7. Có system/DaemonSet/static restrictions không?

### 14.2. Chỉ đánh giá theo Node CPU là thiếu

```mermaid
flowchart LR
    N["Node underutilized"] --> R["Requests/allocatable"]
    N --> S["Scheduling constraints"]
    N --> P["PDB/eviction"]
    N --> V["PV/PVC/CSI topology"]
    N --> O["Owners/DaemonSet/Jobs"]
    N --> C["Autoscaler policy/provider"]
    R --> D["Quyết định consolidation"]
    S --> D
    P --> D
    V --> D
    O --> D
    C --> D
```

Một tập nodes có thể nhìn **tiết kiệm** trên dashboard nhưng là năng lực dự phòng cần thiết cho hard anti-affinity, zone diversity hoặc RWO volume placement.

## 15. Tác động lên dịch vụ khi Pod thực sự bị di chuyển

Ngay cả khi điều kiện cho phép node scale-down đã thỏa, ứng dụng có thể trải qua một khoảng gián đoạn:

### 15.1. Readiness và EndpointSlice

Khi Pod đang terminate, Kubernetes/Service dataplane xử lý endpoints theo trạng thái tương ứng; các connections mới không nên tiếp tục chọn backend không còn phục vụ. Nhưng update là **bất đồng bộ**, nên cần:

- Readiness phản ánh khả năng phục vụ thực.
- SIGTERM handler và `terminationGracePeriodSeconds` đủ cho tác vụ.
- `preStop` khi có lý do rõ, không dùng sleep vô hạn.
- Client retry có timeout và idempotency.
- Graceful drain cho HTTP keep-alive, gRPC, WebSocket.

PDB kiểm soát số Pods healthy có thể evict, **không kiểm soát mọi kết nối lâu sống hoặc session replication**.

### 15.2. Volumes và recovery

Một Pod stateless có thể Ready nhanh khi image đã cache. Pod stateful có thể cần:

1. CSI detach khỏi node cũ.
2. CSI attach tới node mới cùng zone hợp lệ.
3. Format/mount step phù hợp **không được làm mất dữ liệu cũ**.
4. Filesystem recovery khi cần.
5. Database replay WAL/reconcile replicas.
6. Readiness đạt sau kiểm tra nghiệp vụ.

Do đó **thời gian để một Pod được reschedule khác với thời gian ứng dụng phục vụ lại**. Trên dashboard, nên đo cả scheduling delay, mount delay và application ready duration.

### 15.3. HPA và sudden load sau consolidation

Sau khi workload bị dồn lên ít nodes, một đợt tải tăng đột ngột có thể làm HPA tạo Pods mới, trong khi node autoscaler cần thời gian provision nodes. Nếu Pod requests không phản ánh nhu cầu tài nguyên, các nodes còn lại có thể overload trước khi scale-up kịp.

Giảm chi phí bằng node scale-down cần kiểm tra **burst capacity, headroom, warmup latency và SLO**, không chỉ số nodes thấp nhất có thể đạt lúc nhàn rỗi.

### 15.4. PDB không phải “zero downtime”

PDB minAvailable 2 với 3 replicas có thể cho evict một Pod healthy, nhưng nếu toàn bộ traffic trước đó đi vào một Pod do sticky sessions hoặc connection pooling, nhiều request vẫn có thể lỗi khi Pod terminate. Cần readiness, connection draining và kiểm tra từ client thực để đánh giá downtime.

### 15.5. Cluster autoscaling không nên chạy như phương án backup

Nếu Pod có local PV và dữ liệu chỉ nằm trên node đó, autoscaler giữ node có thể là **hành vi bảo vệ dữ liệu**. Để thực sự tháo node, cần backup/migration/restore và thay đổi kiến trúc storage; tăng/giảm số node không tạo bản sao dữ liệu.

## 16. Lab kind có kiểm soát: PDB chặn eviction và anti-affinity chặn Pod thay thế

Lab này không mô phỏng toàn bộ thuật toán CA/Karpenter. Nó chứng minh **hai nguyên nhân độc lập** khiến một node không thể thu nhỏ mà vẫn giữ số replica mong muốn:

1. **PDB:** không cho Eviction API xóa Pod khỏe.
2. **Scheduler:** sau khi eviction được cho phép, replacement Pod có thể **Pending vì hard anti-affinity**.

**Cảnh báo bắt buộc:** Chỉ chạy phần `kubectl drain` trên **cluster kind mới, riêng của bạn, không có dữ liệu quan trọng và không có workload người khác**. Trong production, thay bằng các lệnh chỉ đọc ở mục troubleshooting/runbook và quy trình change của tổ chức. `kubectl drain` có thể làm mất tính sẵn sàng của ứng dụng; ở đây ứng dụng chỉ là NGINX demo không chứa dữ liệu.

### 16.1. Kết quả kỳ vọng và các giới hạn

```text
kind cluster:       eviction-lab
kubectl context:    kind-eviction-lab
Namespace:          node-scale-lab
Control-plane:      kind-eviction-lab-control-plane
Worker A:           kind-eviction-lab-worker
Worker B:           kind-eviction-lab-worker2

Deployment drain-api: 2 replicas, one Pod/worker (required anti-affinity)
PDB drain-api-pdb:   minAvailable=2 (ban đầu)
Storage:             không PVC, không dữ liệu quan trọng
```

Khi hai replicas Ready và PDB minAvailable 2, `disruptionsAllowed=0`. Drain Worker A **dự kiến bị từ chối eviction**. Sau đó (chỉ trong lab), sửa PDB minAvailable 1, drain Worker A có thể evict một Pod; nhưng replacement **không fit vào Worker B** do anti-affinity và Worker A đã cordon. Kết quả có thể là một replica Ready, một Pod Pending.

**Không phải số liệu chạy thật:** Đây là dự đoán từ manifests và semantics. Kết quả thực có thể khác do phiên bản Kubernetes, các Pod hệ thống được đặt trên worker, CNI/kind configuration và thời điểm controller hội tụ. Chỉ báo cáo “đã test” sau khi chính bạn chạy trên cluster phù hợp.

### 16.2. Điều kiện môi trường

Cần:

- `kubectl`, `kind` và container engine được kind hỗ trợ.
- Khả năng kéo image NGINX công khai dùng trong lab.
- Quyền tạo/xóa cluster kind riêng, label nodes, tạo namespace/workload/PDB và drain worker của cluster đó.
- Dung lượng máy đủ cho 1 control-plane và 2 workers.
- Không có bất kỳ dữ liệu/ứng dụng production hoặc cluster dùng chung trong phạm vi làm việc.

Không cần cài Cluster Autoscaler/Karpenter hoặc cloud provider. Nếu chỉ cần quan sát PDB/scheduler, `kubectl drain` cho thấy **một phần quy trình** mà node autoscaler cần tính tới.

### 16.3. Tạo cluster kind với hai workers

Lưu vào một file local của người học `kind-eviction.yaml`:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

Kiểm tra trước:

```bash
kubectl version --client
kind version
kind get clusters
```

**Nếu cluster `eviction-lab` đã tồn tại và không chắc thuộc quyền bạn, dừng và chọn tên khác**; không xóa cluster cũ. Với tên chưa dùng:

```bash
kind create cluster --name eviction-lab --config kind-eviction.yaml

kubectl config get-contexts
kubectl --context kind-eviction-lab cluster-info
kubectl --context kind-eviction-lab get nodes -o wide
```

Kỳ vọng Node có tên:

```text
kind-eviction-lab-control-plane
kind-eviction-lab-worker
kind-eviction-lab-worker2
```

Tên/role thực tế **phải được kiểm tra** trước khi label/drain. Nếu không khớp, không tự đoán node; sửa theo giá trị được `get nodes` trả về.

### 16.4. Gắn nhãn chỉ vào hai workers thuộc lab

Trên cluster riêng vừa tạo, sau khi đã xác minh Node names:

```bash
kubectl --context kind-eviction-lab \
  label node kind-eviction-lab-worker lab.autoscaling/worker=true

kubectl --context kind-eviction-lab \
  label node kind-eviction-lab-worker2 lab.autoscaling/worker=true

kubectl --context kind-eviction-lab \
  get nodes -L lab.autoscaling/worker
```

Nhãn này xác định **hai nodes đủ điều kiện** cho deployment. Control-plane không có nhãn, nên Pod demo không thể vô tình chạy ở control-plane ngay cả khi có thay đổi taints.

**Không dùng các lệnh label Node này trên cluster dùng chung**. Node labels có thể ảnh hưởng các workload khác đang dùng selectors.

### 16.5. Tạo namespace

```bash
kubectl --context kind-eviction-lab get namespace node-scale-lab
```

Nếu API trả NotFound trên cluster lab đúng:

```bash
kubectl --context kind-eviction-lab \
  create namespace node-scale-lab
```

Nếu namespace tồn tại và có tài nguyên của người khác, chọn tên khác, cập nhật mọi manifest và lệnh; không xóa namespace đó để làm sạch.

### 16.6. Manifest Deployment có hard anti-affinity

Lưu file local `drain-api.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: drain-api
  namespace: node-scale-lab
  labels:
    app.kubernetes.io/name: drain-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: drain-api
  template:
    metadata:
      labels:
        app: drain-api
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      nodeSelector:
        lab.autoscaling/worker: "true"
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: drain-api
              topologyKey: kubernetes.io/hostname
      containers:
        - name: web
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
```

Điểm cần xem:

- `nodeSelector` chỉ cho phép Pod đặt ở 2 workers đã label.
- `podAntiAffinity.required...` ngăn hai Pods `app=drain-api` cùng hostname.
- `replicas: 2` ⇒ trong steady state, mỗi worker có một Pod.
- App chỉ là web demo, không PVC, không yêu cầu lưu dữ liệu.
- Readiness probe cho phép PDB controller đếm healthy.

Không áp dụng hard anti-affinity này vào ứng dụng thật chỉ để demo. Với workload production, nó có thể **giảm khả năng scheduling** nếu cluster không đủ nodes.

### 16.7. Manifest PDB minAvailable 2

Lưu `drain-pdb.yaml`:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: drain-api-pdb
  namespace: node-scale-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: drain-api
```

PDB chọn đúng hai Pods được quản lý bởi Deployment. Khi cả hai Ready, nó giữ yêu cầu **2 Pod healthy** nên không cấp ngân sách eviction một Pod healthy.

### 16.8. Dry-run và áp dụng manifests

Trước khi tạo resource thật:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  apply --dry-run=server -f drain-api.yaml -o name

kubectl --context kind-eviction-lab -n node-scale-lab \
  apply --dry-run=server -f drain-pdb.yaml -o name

kubectl --context kind-eviction-lab -n node-scale-lab \
  diff -f drain-api.yaml

kubectl --context kind-eviction-lab -n node-scale-lab \
  diff -f drain-pdb.yaml
```

`kubectl diff` có thể trả exit code 1 khi có khác biệt; dry-run **không kiểm thử điều kiện actual reschedule, readiness hoặc PDB budget**.

Sau khi xác minh context/namespace/tệp:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  apply -f drain-api.yaml

kubectl --context kind-eviction-lab -n node-scale-lab \
  apply -f drain-pdb.yaml

kubectl --context kind-eviction-lab -n node-scale-lab \
  rollout status deployment/drain-api --timeout=180s

kubectl --context kind-eviction-lab -n node-scale-lab \
  get deployment,pods,pdb -o wide
```

Chờ đúng hai Pod Ready. Nếu rollout Pending, kiểm tra image pull, node labels, Pod anti-affinity và Nodes trước khi tiếp tục. **Không tiến hành drain nếu baseline chưa đạt.**

### 16.9. Chứng minh placement và PDB budget trước khi thay Node

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  get pods -l app=drain-api -o wide

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pdb drain-api-pdb -o wide

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pdb drain-api-pdb \
  -o custom-columns=NAME:.metadata.name,ALLOWED:.status.disruptionsAllowed,HEALTHY:.status.currentHealthy,DESIRED:.status.desiredHealthy,EXPECTED:.status.expectedPods

kubectl --context kind-eviction-lab -n node-scale-lab \
  describe pdb drain-api-pdb
```

Kết quả dự kiến:

```text
Pod 1: worker
Pod 2: worker2

PDB expectedPods:       2
PDB currentHealthy:     2
PDB desiredHealthy:     2
PDB disruptionsAllowed: 0
```

Nếu PDB status chưa phản ánh 2 Ready, kiểm tra Pod readiness, selector/owner và đợi controller hội tụ; **không vội chuyển bước**.

### 16.10. Kiểm tra toàn bộ Pods trên Worker A

Trước mọi drain:

```bash
kubectl --context kind-eviction-lab \
  get pods -A -o wide \
  --field-selector spec.nodeName=kind-eviction-lab-worker

kubectl --context kind-eviction-lab \
  describe node kind-eviction-lab-worker
```

**Chỉ chạy bước tiếp theo nếu đây là cluster kind của riêng bạn và không có workload lạ/quan trọng trên Worker A.** Có thể có DaemonSet Pods của hệ thống kind; thao tác drain thường bỏ qua chúng bằng `--ignore-daemonsets`. Nếu có system Pod không thuộc DaemonSet hoặc Pod không được quản lý, **dừng lab thay vì dùng `--force`**.

### 16.11. Bước A: thử drain và quan sát PDB chặn

**Chỉ chạy trên kind riêng vừa kiểm tra**:

```bash
kubectl --context kind-eviction-lab \
  drain kind-eviction-lab-worker \
  --ignore-daemonsets \
  --timeout=45s
```

Kết quả điển hình:

```text
Cannot evict pod as it would violate the pod's disruption budget
```

Lệnh drain có thể retry rồi **hết thời gian và exit nonzero**. Dù vậy Node đã có thể ở trạng thái **SchedulingDisabled/cordoned**. Ngay sau phép thử, đừng bỏ mặc nó:

```bash
kubectl --context kind-eviction-lab \
  get nodes

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pods,pdb -o wide

# Phục hồi scheduling của Worker A trong cluster lab.
kubectl --context kind-eviction-lab \
  uncordon kind-eviction-lab-worker
```

Kết luận: khi ngân sách là 0, **Eviction API có thể bảo vệ Pod**, dù Node có ít CPU. Nhưng điều này **chưa kiểm thử** tài nguyên storage/topology hoặc khả năng chính CA/Karpenter chọn Node.

Nếu lệnh drain thất bại vì lý do khác (Pod system/unmanaged, API error, timeout khác), **không ghi "PDB chặn"**. Đọc Events và lý do cụ thể rồi uncordon; không dùng `--force` để vượt qua.

### 16.12. Bước B tùy chọn: nới PDB trong lab, nhưng Pod mới Pending

Chỉ khi Bước A đã hoàn thành/uncordon và **đây chắc chắn là cluster demo không có dữ liệu quan trọng**, có thể làm thêm một phép thử để thấy **PDB allowance ≠ scheduling feasibility**.

Sửa minAvailable từ 2 xuống 1 trên PDB lab:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  patch pdb drain-api-pdb \
  --type=merge \
  -p '{"spec":{"minAvailable":1}}'

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pdb drain-api-pdb -o wide
```

Khi cả hai Pods còn Ready, kỳ vọng `disruptionsAllowed=1`. Nếu kết quả khác, **chưa chạy drain**; xem health và trạng thái controller.

Sau khi kiểm tra Node A vẫn schedulable và chỉ có Pod demo/DaemonSet thông thường:

```bash
kubectl --context kind-eviction-lab \
  drain kind-eviction-lab-worker \
  --ignore-daemonsets \
  --timeout=90s
```

Trên cluster đáp ứng assumptions:

1. Eviction của Pod demo trên Worker A được **PDB cho phép** vì còn Pod ở Worker B.
2. Node A bị **cordon**, không nhận scheduling mới.
3. Deployment tạo Pod thay thế để duy trì `replicas: 2`.
4. Node B đã có một Pod `app=drain-api`, nên replacement không được schedule lên B do **hard podAntiAffinity**.
5. Control-plane không có label `lab.autoscaling/worker=true` nên cũng không được chọn.
6. Replacement có thể ở trạng thái **Pending** dù PDB đã cho eviction.

Nếu drain báo thành công, điều đó **chỉ nghĩa Pods trên Node mục tiêu đã được xử lý theo drain**, không có nghĩa Deployment vẫn đạt 2/2 Available.

Quan sát:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  get deployment,pods,pdb -o wide

kubectl --context kind-eviction-lab -n node-scale-lab \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context kind-eviction-lab \
  get nodes
```

Với Pod Pending, thay tên lấy từ lệnh trên:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  describe pod <PENDING_POD_NAME>
```

Events có thể đề cập đến Pod anti-affinity, node selector và Node unschedulable. **Đọc nguyên nhân thực**, không ép một message cố định.

### 16.13. Phục hồi ngay sau Bước B

**Dù Bước B thành công hay thất bại**, không để Worker A cordoned sau bài:

```bash
kubectl --context kind-eviction-lab \
  uncordon kind-eviction-lab-worker

kubectl --context kind-eviction-lab -n node-scale-lab \
  rollout status deployment/drain-api --timeout=180s

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pods -l app=drain-api -o wide
```

Khi hai replicas đã Ready trên hai workers, phục hồi PDB baseline:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  patch pdb drain-api-pdb \
  --type=merge \
  -p '{"spec":{"minAvailable":2}}'

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pdb drain-api-pdb -o wide
```

Nếu Pod vẫn Pending sau uncordon, kiểm tra Node readiness, anti-affinity, deployment events và image readiness. Không chuyển sang thao tác delete Node. Lab đã chứng minh được điểm học bằng việc PDB cho phép eviction nhưng scheduler cần **placement domain bổ sung**.

### 16.14. Không dùng volume thật để tạo lỗi storage

Nhánh lab trên cố tình dùng Deployment **không có PVC**. Nếu muốn mở rộng kiến thức volume, chỉ thực hiện **quan sát read-only** trên một cluster lab đã có PVC do bạn sở hữu:

```bash
kubectl --context <APPROVED_LAB_CONTEXT> -n <LAB_NAMESPACE> \
  get pvc -o wide

kubectl --context <APPROVED_LAB_CONTEXT> -n <LAB_NAMESPACE> \
  describe pvc <LAB_PVC>

kubectl --context <APPROVED_LAB_CONTEXT> \
  get pv <LAB_PV_NAME> -o yaml

kubectl --context <APPROVED_LAB_CONTEXT> \
  get storageclasses -o wide
```

Đọc `nodeAffinity`, `volumeBindingMode`, `accessModes`, `volumeMode`, `csi.driver`, zone/Node topology và reclaim policy. Không phải mọi user đều có quyền đọc PV cluster-scoped; khi thiếu quyền hãy hỏi đội platform chứ không leo thang đặc quyền.

**Không tạo local PV trỏ vào thư mục host đang có dữ liệu, không force-detach RWO volume, không xóa PVC để “test node scale-down”.** Những tác động đó có thể gây mất dữ liệu thật và không cần thiết cho mục tiêu bài.

### 16.15. Kiểm tra tác động PDB và Deployment sau khôi phục

Đọc:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  get deployment drain-api -o yaml

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pdb drain-api-pdb -o yaml

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pods -l app=drain-api -o wide

kubectl --context kind-eviction-lab \
  get nodes
```

Kỳ vọng:

- Hai workers đều `Ready`, không còn `SchedulingDisabled`.
- Deployment `READY 2/2` (sau khi chờ rollout).
- Hai Pods trên hai hostnames khác nhau.
- PDB lại có minAvailable 2 và, khi hai Pods Ready, `disruptionsAllowed=0`.

Nếu còn Node cordoned hoặc workload Pending, **đừng dọn cluster ngay** khi bạn vẫn muốn chẩn đoán; đọc Events và sửa trạng thái lab. Tuy nhiên, nếu cluster là tài nguyên disposable và bạn đã ghi bằng chứng cần thiết, có thể chọn cleanup có kiểm soát.

### 16.16. Dọn dẹp an toàn

Chỉ trên **cluster kind thuộc riêng bạn**:

```bash
kubectl --context kind-eviction-lab \
  cluster-info

kubectl --context kind-eviction-lab -n node-scale-lab \
  get deployment,pods,pdb

# Dọn những object đã tạo trong lab, không dùng --all trên cluster chung.
kubectl --context kind-eviction-lab -n node-scale-lab \
  delete -f drain-pdb.yaml

kubectl --context kind-eviction-lab -n node-scale-lab \
  delete -f drain-api.yaml
```

Nếu đã xác minh namespace không có tài nguyên khác và thuộc sở hữu bạn:

```bash
kubectl --context kind-eviction-lab \
  delete namespace node-scale-lab

# CHỈ khi toàn bộ cluster kind là tài nguyên disposable của bài:
kind delete cluster --name eviction-lab
```

Lệnh cuối **xóa toàn bộ cluster kind**, không chỉ Node A. Không thực hiện trên bất kỳ cluster có dữ liệu hoặc nhiều người sử dụng. Nếu cluster lab còn phục vụ bài khác, chỉ xóa object/namespace của bài, không xóa cluster.

### 16.17. Bảng báo cáo thực hành

| Bước | Ghi lại | Ý nghĩa |
|---|---|---|
| Baseline | Hai Pod Ready và tên Node | Anti-affinity đã phân bổ 1 Pod/worker |
| PDB `minAvailable: 2` | currentHealthy=2, desiredHealthy=2, allowed=0 | Eviction healthy Pod không có budget |
| Drain lần 1 | Exit code, reason, Node cordon status | PDB có chặn Eviction API không? |
| Uncordon lần 1 | SchedulingDisabled còn không | Trả cluster về trạng thái có thể schedule |
| PDB `minAvailable: 1` | allowed=1 nếu cả hai healthy | Có ngân sách để evict một Pod |
| Drain lần 2 (tùy chọn) | Pod cũ, Pod Pending, Node | Scheduler không fit vì hard anti-affinity/selector |
| Uncordon lần 2 | Pod trở lại 2/2 Ready | Thêm lại một placement domain hợp lệ |
| Restore PDB | minAvailable=2 | Trở về baseline availability |

**Báo cáo phải nêu rõ “thử nghiệm trên kind lab”, không ghi “CA tự thu nhỏ node”**. Lab chỉ thử Eviction API, scheduler constraints và PDB; không triển khai CA/Karpenter hay cloud deprovisioning.

### 16.18. Mở rộng lab trên giấy: nếu có PVC local

Giả sử thay NGINX demo bằng StatefulSet có một `db-0` dùng PV local pin Worker A:

```text
db-0 PVC Bound -> PV nodeAffinity: Worker A
Worker B còn CPU/RAM
PDB minAvailable cho phép evict

Kết quả kỳ vọng nếu loại Worker A:
  db-0 vẫn cần PV local Worker A
  Không thể mount cùng dữ liệu trên Worker B
  Pod replacement có thể Pending
```

Giải pháp hợp lệ phải đến từ **data migration/replication/restore** hoặc giữ node có dữ liệu. Không ép scheduler bỏ qua PV nodeAffinity và không gỡ disk từ node cũ để mong dữ liệu tự đi theo Pod.

## 17. Troubleshooting: Node bị giữ lại dù trông rảnh

### 17.1. Bắt đầu bằng owner và controller

Trước khi đọc một metric scale-down, xác định:

- Node thuộc managed node group/ASG, NodePool/NodeClaim hay custom infrastructure?
- Controller nào chịu trách nhiệm: CA, Karpenter, cloud-managed autoscaler hay operator nội bộ?
- Có node group min size, NodePool disruption budget, limits và protection policy?
- Có một controller khác đang cordon/drain hoặc giữ Node để bảo trì?
- Có scheduled maintenance, drift replacement hay scale-up gần đây đang diễn ra?

**Đừng giả định “cluster có Karpenter object” nghĩa tất cả nodes đều do Karpenter quản lý**. Điều tra owner/labels/provider IDs của node và node pool đúng, theo quyền và runbook.

### 17.2. Cây quyết định thực dụng

```mermaid
flowchart TD
    A["Node không được scale down"] --> B{"Controller thực sự<br/>đang quản lý Node?"}
    B -->|"Không rõ/không"| C["Xác minh nodegroup/NodePool<br/>provider và ownership"]
    B -->|"Có"| D{"Node có đạt điều kiện<br/>candidate/delay/budget?"}
    D -->|"Không"| E["Node min size, utilization,<br/>cooldown, disruption budget"]
    D -->|"Có"| F["Liệt kê mọi Pod trên Node"]
    F --> G{"Pod bị PDB chặn?"}
    G -->|"Có"| H["PDB selector, Ready,<br/>healthy/desired/allowed"]
    G -->|"Không"| I{"Pod có hard scheduling<br/>constraints không move được?"}
    I -->|"Có"| J["Affinity, spread, taints,<br/>resources, zones, Pod limits"]
    I -->|"Không"| K{"Storage/CSI cho phép<br/>move Pod và dữ liệu?"}
    K -->|"Không"| L["PVC/PV topology, local PV,<br/>RWO attach, driver limitations"]
    K -->|"Có"| M["DaemonSet/system/unmanaged Pods,<br/>provider events/controller logs"]
```

Cây này không có nghĩa chỉ tồn tại **một** blocker; một node có thể bị chặn đồng thời bởi PDB và PV nodeAffinity. Hãy đánh dấu các điều kiện theo từng Pod trước khi đề xuất thay đổi.

### 17.3. Xác minh context và node status

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> \
  get nodes -o wide

kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>

kubectl --context <APPROVED_CONTEXT> \
  get node <NODE_NAME> -o yaml
```

Đọc:

- Node labels, taints, allocatable, Capacity và Allocated resources.
- `spec.unschedulable` (đã cordon chưa?).
- Node readiness/pressure conditions.
- Provider ID, zone và instance type.
- Pod count, DaemonSet usage, CPU/memory/ephemeral-storage requests.

Không tự `uncordon` hoặc xóa Node khi đang bảo trì do một nhóm khác quản lý; điều kiện `unschedulable` có thể là chủ đích của quy trình thay Node.

### 17.4. Liệt kê Pods trên Node và chủ sở hữu

```bash
kubectl --context <APPROVED_CONTEXT> \
  get pods -A -o wide \
  --field-selector spec.nodeName=<NODE_NAME>
```

Với Pod nghi vấn:

```bash
kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  get pod <POD_NAME> -o yaml

kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  describe pod <POD_NAME>
```

Kiểm tra ownerReferences (Deployment/ReplicaSet, StatefulSet, DaemonSet, Job hay unmanaged), `affinity`, `topologySpreadConstraints`, `nodeSelector`, tolerations, `priorityClassName`, volumes và annotations.

### 17.5. PDB budget bằng 0

```bash
kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  get pdb -o wide

kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  get pdb -o yaml

kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  get pods -o wide --show-labels
```

Điều tra:

- PDB nào chọn Pod? Có selectors chồng lấp?
- `minAvailable`/`maxUnavailable` có phù hợp replicas kỳ vọng không?
- `currentHealthy` có giảm vì Pod NotReady/rollout không?
- PDB dùng percentage dẫn đến rounding bất ngờ ở minReplicas HPA?
- `unhealthyPodEvictionPolicy` có phù hợp với trường hợp stuck NotReady?

**Không sửa PDB production ngay chỉ vì `ALLOWED=0`.** Cần kiểm tra lý do availability đã bị siết và SLO nghiệp vụ.

### 17.6. Hard affinity / spread / resources

Kiểm tra:

- Có eligible Node nào còn `nodeSelector`/required affinity đúng không?
- Anti-affinity cần N hostnames nhưng cluster chỉ còn N-1 eligible nodes?
- Topology spread `DoNotSchedule` hoặc `minDomains` có bị vi phạm?
- Node còn lại có taint `NoSchedule` mà Pod không toleration?
- Requests có fit theo CPU, memory, ephemeral storage, Pod count, GPU/hostPort không?
- Node pool min/zone limits có ngăn replacement?

Lệnh hỗ trợ:

```bash
kubectl --context <APPROVED_CONTEXT> \
  get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname

kubectl --context <APPROVED_CONTEXT> \
  describe node <POTENTIAL_TARGET_NODE>
```

**Đừng lập lịch thủ công một bản sao Pod sản xuất chỉ để kiểm tra khả năng fit** nếu có thể gây double writer hoặc sử dụng PVC thật. Dùng scheduler events, simulation từ controller, staging hoặc canary có phạm vi được phê duyệt.

### 17.7. Volume và PVC topology

Nếu Pod có `persistentVolumeClaim.claimName`:

```bash
kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  get pvc <CLAIM_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  describe pvc <CLAIM_NAME>

kubectl --context <APPROVED_CONTEXT> \
  get pv <BOUND_PV_NAME> -o yaml

kubectl --context <APPROVED_CONTEXT> \
  get storageclass <STORAGE_CLASS_NAME> -o yaml
```

Kiểm tra:

- PV là local, network/shared hay CSI block disk theo zone?
- `nodeAffinity` có pin Node/zone không?
- `accessModes`: RWO/RWOP/RWX?
- Có CSI driver và node attach capability?
- Reclaim policy và dữ liệu có cần retention/backup?
- `WaitForFirstConsumer` chỉ là binding cho volume mới hay PV đã Bound?

Nếu thiếu RBAC cluster-scoped cho PV/StorageClass, chuyển yêu cầu sang đội platform. Không đọc backend credentials hoặc sửa volumeHandle.

### 17.8. CSI detach/attach khác lỗi scheduler

**Pod Pending** với `FailedScheduling` thường cần xét scheduler/volume topology. **Pod đã được schedule nhưng kẹt ContainerCreating** với `FailedAttachVolume`/`FailedMount` thường cần xét CSI/backend/device.

Đừng gom tất cả thành “node autoscaler không chạy”. Lỗi attach có thể kéo dài sau khi node đã bị loại bỏ, dù quyết định scale-down ban đầu là hợp lệ về scheduling.

### 17.9. Không tạo PDB bằng selector quá rộng

PDB `selector: {}` trong policy/v1 có thể chọn nhiều Pods cùng namespace. Nếu một namespace có nhiều Deployments, một PDB quá rộng làm budget khó dự đoán và có thể xung đột với PDB khác.

Đọc selectors của PDB và labels của Pods thực tế; giải thích **tập Pod được bảo vệ** trước khi chỉnh PDB/rollout.

### 17.10. Bảng triệu chứng thường gặp

| Triệu chứng | Nguyên nhân cần ưu tiên | Bằng chứng |
|---|---|---|
| Node ít CPU usage nhưng không xóa | Requests cao, thời gian chờ, PDB, PV/affinity | Node allocated resources, autoscaler logs |
| PDB `ALLOWED=0` khi 2/2 Ready | `minAvailable=2` | PDB status và Deployment scale |
| PDB ALLOWED=0 nhưng replicas=3 | 1 Pod NotReady làm currentHealthy giảm | Readiness, rollout, PDB desiredHealthy |
| PDB cho eviction nhưng replacement Pending | Hard affinity/anti-affinity/spread hoặc thiếu capacity | Pod FailedScheduling events |
| PV Bound nhưng Pod không move được | PV local/pin zone | PV nodeAffinity, CSI topology |
| Pod ContainerCreating sau eviction | CSI detach/attach/mount | Pod events, driver/backend logs |
| Multi-Attach sau chuyển Node | RWO volume còn attached nơi cũ | VolumeAttachment/backend attach state |
| Pod Pending chỉ khi worker A bị cordon | Chỉ A match nodeSelector/affinity | Node labels, unschedulable state |
| PDB bảo vệ một Pod nhưng drain vẫn bị chặn | PDB chồng lấp/system Pod khác | All PDBs, all Pods on Node |
| Drain kết thúc nhưng Deployment 1/2 Ready | PDB allow, scheduler chưa fit replacement | Deployment status, Pending Pod |
| Node vẫn tồn tại dù không có Pod | NodePool budget/min size/cooldown | Controller events/policy |
| Storage local làm workload mất dữ liệu sau di chuyển | emptyDir/hostPath/local PV nhầm kỳ vọng | Volume sources, data ownership |
| Job Pod làm drain chậm | Long-running job/termination grace | Owner, grace period, checkpoint |
| Một zone không được xóa hết | Hard zone spread/PV locality | Topology domains, PV nodeAffinity |
| HPA scale xuống mà CA không giảm nodes | PDB % rounding, hard constraints | HPA desired, PDB ALLOWED, scheduler |
| Manual drain chạy được nhưng CA không consolidate | CA candidate criteria/controller budgets | CA logs/events/min size |
| Cloud instance đã xóa, app chưa Ready | CSI recovery, app startup, DNS/Service lag | Pod events, PVC, readiness, metrics |

### 17.11. Xem Events theo thời gian

```bash
kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>
```

Events có thời gian tồn tại giới hạn và có thể bị gom nhóm/rate limit; không phụ thuộc hoàn toàn vào Events sau khi đã qua cửa sổ retention. Cần lưu controller logs/metrics phù hợp theo chính sách tổ chức.

### 17.12. Bộ dữ liệu tối thiểu cho một ticket autoscaling

Một ticket đủ hữu ích nên có:

```text
Cluster/context:
Namespace/workload owners:
Autoscaler implementation/version:
Node name / group / zone:
Đề xuất scale-down lúc:
Node allocatable + requested:
Danh sách Pods trên Node:
PDB name / healthy / desired / allowed:
Pod affinity/anti-affinity/topology spread:
PVC/PV/CSI driver/nodeAffinity (nếu có):
Kết quả scheduler events/simulation:
Provider/NodePool constraints:
Tác động tới SLO:
Thao tác đã làm / chưa làm:
Kế hoạch rollback:
```

Không dán token/secret, cloud credentials, raw block content hoặc thông tin nhạy cảm trong logs/ticket.

### 17.13. Điều tra CA logs theo scope được phép

Khi controller log có gợi ý node not removable, failed to simulate scheduling hoặc PDB/Pod constraints, hãy đọc cùng Node/Pod/PDB/PV trạng thái ở thời điểm đó. Tùy triển khai, CA có thể ghi lý do ở logs, Events hoặc config/status objects; **tên log line và metric không có chuẩn bất biến**.

Nếu bạn không có quyền đọc kube-system/autoscaler logs, yêu cầu đội platform trích đúng thời điểm/node. **Không tự xin cluster-admin** chỉ để xem logs và không thay tham số CA global để sửa một workload.

### 17.14. Karpenter NodePool/NodeClaim events

Trong cluster dùng Karpenter, quan sát các resource và logs được quyền truy cập:

```bash
# Chỉ hợp lệ khi cluster có Karpenter APIs và RBAC tương ứng.
kubectl --context <APPROVED_CONTEXT> get nodepools

kubectl --context <APPROVED_CONTEXT> get nodeclaims
```

Đối chiếu:

- NodePool requirements/limits, disruption policy/budgets.
- NodeClaim labels, capacity type và trạng thái lifecycle.
- Consolidation/replacement decisions, Node/Pod constraints.
- PDB và annotation do-not-disrupt của Pods.
- Cloud capacity/quota và sự sẵn có của instance type/zone.

Nếu lệnh báo server không nhận resource type hoặc forbidden, đó là khác biệt implementation/RBAC; **không tự cài Karpenter vào cluster vốn dùng CA** chỉ để chạy các lệnh này.

### 17.15. Không coi Kubernetes dashboard utilization là toàn bộ câu trả lời

CPU/Memory usage đo bởi metrics server/Prometheus giúp hiểu nhu cầu thực, nhưng thuật toán consolidation còn cần resource requests, constraints, PDB, volume, owner và provider policy. Đọc metrics đúng khoảng thời gian và **đối chiếu với spec/status của objects**.

## 18. Runbook production: đánh giá một node trước khi thu nhỏ

Mục tiêu runbook là quyết định **Go / No-go**, không phải thực thi drain bằng quyền admin. Các lệnh bên dưới chủ yếu **read-only**; mọi thay đổi node, PDB, workload hoặc PV production cần change approval.

### 18.1. Bước 0 — Xác nhận chủ sở hữu và mục đích

Ghi nhận:

- Node nào? Thuộc cluster/environment nào?
- Lý do: giảm chi phí, thay phiên bản node, drain phục vụ bảo trì hay sửa lỗi?
- Controller nào sở hữu lifecycle: CA, Karpenter, managed node pool hay vận hành thủ công?
- Node thuộc zone/rack/hardware đặc biệt hay có attached volumes?
- SLO/RPO/RTO nào cần bảo vệ?
- Có maintenance window và quyền quay lại không?
- Có nghiệp vụ đang migration, backup, batch processing hoặc incident không?

**Không bắt đầu bằng `kubectl drain`.** Bắt đầu bằng inventory và độ an toàn.

### 18.2. Bước 1 — Xác minh đúng context/Node

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> \
  cluster-info

kubectl --context <APPROVED_CONTEXT> \
  get node <NODE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>
```

Kiểm tra: Node name, provider ID, zone, nodepool, taints, labels, readiness, allocatable và allocated resources. Tên Node giống nhau giữa cluster không phải bằng chứng bạn đang trên đúng môi trường.

### 18.3. Bước 2 — Inventory Pods

```bash
kubectl --context <APPROVED_CONTEXT> \
  get pods -A -o wide \
  --field-selector spec.nodeName=<NODE_NAME>
```

Phân loại từng Pod:

| Loại Pod | Câu hỏi bắt buộc |
|---|---|
| Deployment stateless | Số replicas, readiness, HPA, PDB, affinity, long-lived connections? |
| StatefulSet | Ordinal, quorum/operator, PVC, zone, attach, data recovery? |
| Job/CronJob | Checkpoint, retry/idempotency, thời điểm kết thúc? |
| DaemonSet | Agent lifecycle, local logs/cache, drain semantics? |
| Unmanaged/static Pod | Có controller tái tạo không? Có thể evict không? |
| kube-system/critical | Có phải control plane/network/DNS? Policies nào bảo vệ? |

### 18.4. Bước 3 — Kiểm tra workload health và PDB

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get deployment,statefulset -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pdb -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --show-labels -o wide
```

Chỉ xem những namespace chứa Pod trên node khi quyền bị giới hạn; đừng quét toàn production nếu không cần. Kiểm tra:

- Desired vs available replicas.
- PDB selector match Pods thực và không overlap bất ngờ.
- `disruptionsAllowed` hiện tại.
- HPA minReplicas/desired/current nếu có.
- Rollout/incident/backup đang làm giảm readiness không.

Nếu PDB budget là 0 và lý do chưa được giải quyết, đánh dấu **No-go** cho voluntary eviction của Pod tương ứng.

### 18.5. Bước 4 — Mô tả khả năng replacement

Với từng Pod có thể evict:

1. NodeSelector/required nodeAffinity có match node khác không?
2. Required podAntiAffinity có cần một hostname/zone bổ sung không?
3. TopologySpread `DoNotSchedule`/minDomains có thỏa nếu node mục tiêu rời đi?
4. Target nodes còn requests capacity thực và Pod slots không?
5. Có taints hoặc hardware/architecture khác không?
6. Pod dùng port host/GPU/hugepages/extended resources?
7. NodePool/ASG có capacity để provision node thay thế nếu cần?

**Không nới constraint trong production chỉ để khiến một mô phỏng đi qua.** Mỗi constraint hard có thể bảo vệ dữ liệu, HA, compliance hoặc isolation.

### 18.6. Bước 5 — Kiểm tra PVC/PV và chiến lược dữ liệu

Nếu Pod dùng PVC:

- PVC Bound với PV nào, accessMode/volumeMode gì?
- PV nodeAffinity và storage topology là gì?
- CSI driver hỗ trợ detach/attach sang node hợp lệ nào?
- PV có phải local hoặc hostPath-backed, dữ liệu chỉ ở node cũ không?
- Có yêu cầu fencing/one-writer?
- Backup/restore được kiểm thử gần đây?
- Application operator có quy trình maintenance/leader step-down không?

**Nếu dữ liệu không thể di chuyển mà không migration, No-go cho node deletion**, dù CPU 0% và PDB có budget.

### 18.7. Bước 6 — Dự báo disruption và SLO

Đặt câu hỏi:

- Pod termination grace period là bao lâu?
- Request đang chạy có thể bị cắt không?
- Service readiness/EndpointSlice cập nhật thế nào?
- Có LB drain, gRPC reconnect, client retry/idempotency không?
- DB cần replay WAL, rejoin quorum, catch-up replication bao lâu?
- Nếu Pod mất 5 phút để Ready ở Node khác, SLO có chịu được?
- Nếu không có replacement ngay, còn capacity phục vụ đỉnh tải không?

Một PDB minAvailable 2 **không phải bằng chứng** 2 Pods còn lại có đủ capacity phục vụ peak load.

### 18.8. Bước 7 — Controller và cloud policy

Xác minh:

- Node group min/max size và autoscaling mode.
- CA delays/utilization threshold/simulation reason, nếu dùng CA.
- Karpenter NodePool budgets/consolidation/NodeClaim lifecycle, nếu dùng.
- PDB protections và do-not-disrupt annotations.
- Provider quota/spot availability/zone instance types.
- Concurrent disruptions của workload/nodes khác.

Nếu controller và node pool đang dưới chính sách maintenance chung, không tạo một drain thủ công chồng lên automation khi chưa có coordination.

### 18.9. Bước 8 — Phương án thay đổi được duyệt

Một change plan hợp lệ cần:

1. Mục tiêu Node/cluster, phạm vi namespace/workload, chủ sở hữu rõ.
2. Snapshot bằng chứng PDB/Pods/PV/topology trước thay đổi.
3. Dự kiến Node nào sẽ nhận replacement hoặc replacement capacity sẽ đến từ đâu.
4. Kế hoạch bảo vệ dữ liệu/quorum và drain thời lượng.
5. Positive checks: desired replicas, Ready, Service traffic, DB health.
6. Negative checks: không có mất quorum, Multi-Attach, elevated error rate.
7. Rollback: uncordon/khôi phục capacity/khôi phục config đúng cách.
8. Điều kiện dừng: Pending quá ngưỡng, PDB cạn, CPU pressure, CSI failures.
9. Ghi audit và báo owner sau completion.

Trong production, **ưu tiên cơ chế nâng cấp/rollout của nền tảng** được hỗ trợ. Nếu runbook yêu cầu manual drain, dùng đúng cách với timeout và flag đã được đội platform review, không copy lệnh lab vào production.

### 18.10. Bước 9 — Sau khi Node giảm

Không coi “Node không còn trong `kubectl get nodes`” là kết quả thành công duy nhất. Kiểm tra:

- Pods đã trở lại desired Ready/Available.
- PDB status phản ánh sức khỏe mong muốn.
- PVC/CSI đã detach/attach ổn, không còn Multi-Attach.
- Service/EndpointSlice/Ingress traffic và error rate.
- DB replication/quorum, Job retries, app-specific metrics.
- Nodes còn lại không thiếu resource khi load tăng.
- Cloud instance/backend volume không còn orphan, billing đúng.

Node có thể biến mất trong Kubernetes API nhưng **tài nguyên cloud hoặc volume vẫn còn**, vì vòng đời provider bất đồng bộ. Không xóa thủ công volumes thuộc workload còn dữ liệu.

### 18.11. Bước 10 — Rollback và khôi phục

Nếu đã cordon nhưng chưa xóa Node:

- Chỉ uncordon khi xác minh Node vẫn khỏe và operation owner cho phép.
- Nếu Pod đang terminate, đừng force-delete/force-reattach storage.
- Nếu PDB đã bị điều chỉnh theo change plan, phục hồi policy sau khi readiness ổn.

Nếu Node đã bị deprovision:

- Không thể chỉ “uncordon” Node đã không còn.
- Cần node pool/provisioner tạo capacity replacement hợp lệ.
- Với local data, cần restore/migration/fencing; không phải thao tác scheduler đơn giản.
- Nếu dữ liệu/app format đã thay đổi, rollback Deployment không tự khôi phục data.

Phối hợp platform/storage/application owners theo kế hoạch RPO/RTO; ưu tiên **data integrity** trước thủ thuật force attach.

### 18.12. Checklist Go/No-go

| Tiêu chí | Go nếu | No-go nếu |
|---|---|---|
| Ownership | Có controller/Node owner rõ | Không rõ ai quản lý Node |
| PDB | Eviction phù hợp budget và SLO | ALLOWED=0 không có phương án hợp lệ |
| Scheduling | Có target nodes/replacement thỏa hard constraints | Chỉ node mục tiêu match affinity |
| Capacity | Requests, Pod slots và bursts có chỗ | Target nodes thiếu RAM/GPU/hostPort |
| Topology | HA/zone diversity còn đạt yêu cầu | Xóa node cuối cùng của domain cần giữ |
| PVC | Volume di chuyển/attach hợp lệ | Local PV pin node, RWO chưa fencing |
| App state | Quorum/backup/transaction recovery đã kiểm | Database không có restore path |
| System Pods | DaemonSet/critical Pods được xử lý theo platform | Có unmanaged/static critical Pod |
| Controller budget | NodePool/CA/provider cho phép | Node group min hoặc disruption budget cấm |
| Recovery | Có rollback và đội phản ứng | Không có maintenance window/owner |
| Monitoring | Theo dõi SLO, Ready, CSI, events | Không thể phát hiện việc app mất phục vụ |

**Một điều kiện No-go có thể đủ để hoãn thu nhỏ**, kể cả khi tất cả điều kiện khác đều đạt.

### 18.13. Xây chính sách lâu dài thay vì sửa từng Node

Các cải tiến giúp autoscaler có thể giảm node mà vẫn giữ HA:

- Thiết kế số replicas và PDB ở **minReplicas HPA** thích hợp.
- Dùng topology spread/anti-affinity đúng mức SLO, không cứng hóa yêu cầu không cần thiết.
- Ưu tiên CSI storage có mobility/topology phù hợp nếu workload cần thay Node.
- Đặt CPU/memory requests dựa trên quan sát thực, không inflate hoặc understate.
- Tách stateless/batch/stateful node pools khi cần chính sách disruption khác nhau.
- Có checkpoint/idempotency cho Jobs, grace period và retry cho dịch vụ.
- Giám sát reasons node unremovable và thời gian idle, không chỉ CPU usage.
- Quản lý NodePool/controller budgets bằng GitOps/Infrastructure as Code với change review.

Mục tiêu là **thay đổi kiến trúc để điều kiện thu nhỏ trở nên đúng**, thay vì loại bỏ lớp bảo vệ trong lúc autoscaler bị chặn.

## 19. Các tình huống tổng hợp trong vận hành

### 19.1. Tình huống A — Node 5% CPU nhưng không giảm

Một dashboard báo:

```text
worker-a CPU actual usage: 5%
worker-a memory actual usage: 25%
CA vẫn giữ worker-a
```

Kiểm tra thấy:

```text
Node allocatable: 4 CPU, 8Gi RAM
Pod requests:     3 CPU, 6Gi RAM
Pods:             2 replicas có hard anti-affinity
```

**Kết luận:** Tài nguyên request và hard placement constraints, không phải usage tức thời, có thể khiến node không removable. Nếu tháo node này, Pod không fit node còn lại hoặc mất anti-affinity.

**Không nên:** giảm mọi request về 10m và đổi required thành preferred trong giờ production. Cần benchmark/SLO và đánh giá yêu cầu fault tolerance.

### 19.2. Tình huống B — PDB minAvailable 2, Deployment chỉ có 2 replicas

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: api-pdb
  namespace: payments
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: payments-api
```

Deployment có 2/2 Ready. PDB `disruptionsAllowed=0`. Drain worker chứa một Pod bị chặn.

**Hướng xử lý:** xem có thể thêm replicas/placement domains, thực hiện bảo trì từng lượt hoặc thay đổi SLO được owner đồng ý. Nếu cố giảm minAvailable xuống 1, phải chấp nhận rủi ro tạm mất một nửa capacity và vẫn cần scheduler/PVC constraints hợp lệ.

### 19.3. Tình huống C — PDB cho evict nhưng Pod replacement Pending

API có 2 replicas phân bố trên 2 workers bằng hard podAntiAffinity theo hostname. PDB `minAvailable: 1`. Khi Worker A bị cordon và Pod trên đó được evict, replacement không thể cùng Node B với replica còn lại.

**Kết luận:** Đây là lỗi **placement feasibility**, không phải PDB. Một việc cần làm là cung cấp worker hostname thứ hai phù hợp rồi reschedule; không thể “sửa PDB” để Node B trở thành eligible.

### 19.4. Tình huống D — Zone A có local PV database

Node A ở zone A chứa StatefulSet `db-0` với PVC bind tới local PV có nodeAffinity pin Node A.

Pod và PDB cho phép eviction, nhưng scheduler không thể chạy Pod với cùng volume trên Node B. **Node A không thể được loại bỏ an toàn** nếu chưa có data migration/replication/restore theo ứng dụng.

Không xóa PV nodeAffinity hoặc copy file trực tiếp không quiesce rồi tin dữ liệu đã di chuyển.

### 19.5. Tình huống E — RWO disk có thể move, nhưng attach bị kẹt

PVC là cloud zonal disk, RWO. Worker A và Worker B đều cùng zone, nên Node B có thể attach volume. Nhưng sau eviction, Pod mới trên B bị `ContainerCreating` với `Multi-Attach`.

**Kết luận:** Scheduling có thể đã thành công; **CSI/backend detach từ A** chưa hoàn tất hoặc storage đang bảo vệ single writer. Hãy xem Pod Events, VolumeAttachment theo quyền, backend attach status và quy trình fencing. Không force-detach khi A có thể còn ghi.

### 19.6. Tình huống F — WaitForFirstConsumer không giải quyết PVC đã Bound

Một operator cho rằng vì StorageClass có `WaitForFirstConsumer`, PVC đang Bound tại zone A sẽ tự đổi sang zone B khi node A bị xóa.

**Sai:** WFFC liên quan giai đoạn binding/provisioning khi có consumer. Với một PVC đã Bound tới PV tại zone A, volume topology vẫn là của volume đó. Cần eligible Node trong zone A hoặc có migration.

### 19.7. Tình huống G — PDB 80% và HPA scale xuống 3 replicas

Ở tải cao, HPA chạy 10 replicas; PDB minAvailable80% cho phép một số eviction. Khi tải giảm, HPA về 3 replicas và PDB yêu cầu ceil(2,4)=3 healthy, **allowed=0** khi cả ba Ready.

**Kết luận:** Autoscaler không giảm node sâu là hệ quả **ngân sách ở quy mô replica thấp**, không nhất thiết controller bug. Xem SLO và minReplicas; không chỉnh percent để đạt số Node mục tiêu khi chưa hiểu ảnh hưởng tới availability.

### 19.8. Tình huống H — maxUnavailable 25% ở một replica

Deployment có 1 replica, PDB `maxUnavailable: 25%`. Theo quy tắc làm tròn lên, có thể cho unavailable 1 Pod, tức **tạm không còn healthy endpoint**.

Kỹ sư nghĩ “25% chỉ là một phần tư, 1 Pod không thể bị evict”, nhưng phép tính trên số replicas nhỏ khác trực giác. Cần dùng số tuyệt đối/minAvailable hoặc tăng replicas theo SLO, không dựa vào phần trăm một cách máy móc.

### 19.9. Tình huống I — Một Pod NotReady làm PDB budget bằng 0

Deployment desired 3, Ready 2, PDB minAvailable 2. Node chứa một Pod khỏe được đề xuất drain. Eviction của Pod khỏe sẽ để lại 1 healthy, nên bị từ chối.

**Hành động hợp lý:** khắc phục Pod NotReady/rollout/dependency trên node khác, hoặc theo quy trình khẩn cấp có SLO được phê duyệt. Không mặc định hạ PDB vì trạng thái khỏe của workload đã giảm.

### 19.10. Tình huống J — Pod stuck NotReady làm drain kéo dài

Node có một Pod không thể trở về Ready; PDB unhealthy eviction policy hiện ở chế độ mặc định. Drain bị chặn trong một số tình huống budget.

Xem xét `unhealthyPodEvictionPolicy: AlwaysAllow` theo khả năng API/version và đánh giá chủ đích: cho phép evict **Pod unhealthy** để tránh giữ node mãi, nhưng không cho phép evict mọi healthy Pod khi PDB không đủ ngân sách.

Với một database Pod NotReady nhưng vẫn đang giữ storage lock hoặc leader lease, phải có runbook application-specific trước khi quyết định eviction.

### 19.11. Tình huống K — DaemonSet Pods làm đội vận hành bối rối

Sau khi `kubectl drain`, vẫn thấy DaemonSet Pods trên Node. Một người cho rằng drain chưa thành công và dùng `--force` xóa tất cả.

**Sai:** DaemonSet thường được bỏ qua trong drain theo flag/policy; các agent hệ thống có lifecycle riêng. Cần xem Pod owner trước khi hành động. Không force-delete CNI/security agents để “làm Node sạch hơn”.

### 19.12. Tình huống L — Job dài dùng emptyDir

Một batch Job ghi 40Gi dữ liệu trung gian vào `emptyDir` và chỉ đẩy kết quả cuối lên object storage sau 4 giờ. Node dưới tải thấp bị đề xuất consolidation sau 3 giờ.

Eviction có thể mất checkpoint; Job retry làm lại 3 giờ hoặc lặp side effects. **Thiết kế nên có checkpoint durable, retry idempotent và chính sách disruption phù hợp**. Không áp “safe-to-evict=true” chung cho mọi Job nếu nghiệp vụ chưa chịu được.

### 19.13. Tình huống M — Sửa PDB làm node xóa được nhưng app lỗi 5xx

Sau khi giảm minAvailable từ 3 xuống 2, node consolidation thành công. Nhưng client vẫn thấy 5xx khi Pod terminate vì ứng dụng không xử lý SIGTERM, LB giữ HTTP keep-alive tới backend cũ, hoặc còn session state.

**Bài học:** PDB là giới hạn số disruption, không điều khiển draining từng connection. Cần graceful shutdown, readiness, retry/idempotency, service/gateway metrics và SLO tests.

### 19.14. Tình huống N — Karpenter NodePool budget bằng 0

PDB cho phép eviction, Pods hoàn toàn stateless, nhưng Karpenter không consolidate Node vì NodePool disruption budget/chính sách bảo trì không cho voluntary disruption thời điểm đó.

**Kết luận:** Node-level budget là lớp kiểm soát **khác** PDB. Đọc NodePool/NodeClaim events và lịch budget theo version. Không xóa annotation do-not-disrupt/đổi budget trong production nếu chưa có approval.

### 19.15. Tình huống O — Node group đạt minSize

Cluster đã có node trống hoàn toàn, nhưng ASG/node group có `minSize: 3` và hiện ở 3 nodes. CA không thể giảm còn 2 theo policy.

Muốn giảm minSize phải review HA/zone/system Pods, không phải “tối ưu” bằng drain thủ công mà quên node group controller có thể tạo lại instance.

### 19.16. Tình huống P — Pod sử dụng hostPort

Pod ứng dụng có `hostPort: 443`. Node còn lại đã có Pod khác dùng hostPort 443 cùng IP/protocol. Dù còn CPU/RAM, scheduler có thể không đặt Pod nữa vì conflict.

**Kết luận:** Capacity không chỉ là CPU/memory. Kiểm tra hostPort, GPU, extended resources, Pod slots và scheduling plugin constraints.

### 19.17. Tình huống Q — Hard spread theo zone bị phá khi xóa node cuối cùng

Một workload có 3 replicas cần phân bố đều qua các zones với hard spread và minDomains phù hợp. Một zone chỉ còn một node. Xóa node cuối có thể làm số eligible zones giảm, khiến replacement bị chặn.

Nếu SLO yêu cầu chịu mất zone, **giữ capacity theo zone** hoặc thêm node thay thế trong chính zone đó. Không bỏ hard constraint chỉ để đạt tổng số nodes thấp hơn.

### 19.18. Tình huống R — Pod được schedule nhưng file data không còn

Workload đã dùng `hostPath` ở Node A. Sau khi drain, Pod mới chạy ở Node B với cùng hostPath, nhưng thư mục trống.

Đây không phải lỗi scheduler; **đường dẫn host của Node B khác storage của Node A**. Cần PV/PVC backend phù hợp hoặc data migration, không kỳ vọng hostPath có mobility.

### 19.19. Tình huống S — Cluster Autoscaler và Karpenter cùng điều khiển một phạm vi

Một tổ chức chuyển node pool từ CA sang Karpenter nhưng chưa phân định ownership. Node events trông bất thường, có node vừa tạo bị xóa hoặc policy scale-down không ổn định.

**Hướng xử lý:** đội platform phải xác định controller phụ trách từng group/NodeClaim; không chỉnh PDB của ứng dụng làm biện pháp thay thế ownership fix. Tránh chạy hai bộ điều khiển tranh chấp lifecycle cùng nodes.

### 19.20. Tình huống T — Single replica với minAvailable=1

Một StatefulSet một replica có PDB minAvailable 1. Node chứa nó không drain được. Team muốn xóa PDB vì chỉ cần thay node.

**Cần hỏi:** Ứng dụng có chấp nhận downtime? PVC có attach được node khác? Có backup và recovery? Có cần shutdown ghi/fencing trước khi chuyển? Nếu không có giải pháp duy trì availability, việc node không tự thu nhỏ có thể là quyết định an toàn. Cần maintenance window và approval nếu chấp nhận downtime.

### 19.21. Tình huống U — Spot interruption không chờ PDB vô thời hạn

Một Spot/Preemptible instance nhận thông báo thu hồi. Hệ thống có thể cố drain trong cửa sổ grace hữu hạn, nhưng provider có thể chấm dứt Node dù PDB không cho phép eviction.

**Bài học:** PDB không bảo đảm tránh **involuntary capacity loss**. Với workload nhạy cảm, chọn capacity types, phân tán zones/on-demand fallback, graceful shutdown, checkpoint và backup phù hợp; không dựa độc nhất vào PDB.

### 19.22. Tình huống V — Drain thủ công được nhưng CA không chọn Node

Kỹ sư thử drain trên cluster lab và Pod đã reschedule. Trong production, CA không xóa node dù workload tương tự.

Khả năng:

- CA node group đã chạm minSize.
- Node chưa đủ `unneeded-time` hoặc threshold.
- CA phát hiện system/daemon/local-storage policy khác.
- Scale-down backoff/concurrency còn hiệu lực.
- Controller quản lý Node khác với môi trường lab.

**Kết luận:** Manual drain thử **Eviction API** không tương đương CA scale-down eligibility simulation. Điều tra logs/config đúng cluster.

### 19.23. Tình huống W — Volume đã detach nhưng ứng dụng recovery rất lâu

Database PVC RWO chuyển từ Node A sang B cùng zone, CSI attach thành công. Pod Running nhưng Ready chậm 8 phút vì replay WAL và rebuild cache.

Không đủ để nói node relocation “chỉ mất 30 giây” dựa trên thời gian CSI attach. Phải đo **application Ready/SLO**, bao gồm replication catch-up và query latency. Cân nhắc dự phòng capacity và maintenance scheduling.

### 19.24. Tình huống X — Node dùng ít requests nhưng vẫn không xóa được do annotation

Một Pod có annotation `cluster-autoscaler.kubernetes.io/safe-to-evict: "false"` để bảo vệ công việc chưa có checkpoint. CA tránh scale-down node chứa Pod theo hành vi hỗ trợ.

Không xóa annotation chỉ vì dashboard báo chi phí. Xác minh vì sao Pod cần bảo vệ và có thể bổ sung checkpoint để loại bỏ điều kiện đó một cách **đúng chức năng**.

## 20. Những sai lầm phổ biến cần tránh

**Sai:** “Node CPU thấp thì autoscaler chắc chắn phải xóa.”  
**Đúng:** Controller còn xét requests, scheduling, PDB, storage, timing, node group min/budgets và provider capacity.

**Sai:** “HPA giảm replicas đồng nghĩa node tự động giảm.”  
**Đúng:** HPA điều chỉnh Pod replicas; CA/Karpenter điều chỉnh Node theo điều kiện độc lập. HPA giảm có thể làm PDB % chặt hơn.

**Sai:** “PDB có budget thì Pod chắc chắn được lập lịch sang node khác.”  
**Đúng:** PDB chỉ điều tiết voluntary eviction; scheduler constraints, capacity, zone, volume topology vẫn phải hợp lệ.

**Sai:** “Scheduler có Node trống thì PDB cho eviction.”  
**Đúng:** Có capacity không làm `disruptionsAllowed` từ 0 thành 1.

**Sai:** “Cordon sẽ tự chuyển các Pod đang chạy.”  
**Đúng:** Cordon đánh dấu node unschedulable cho scheduling mới; Pod đang chạy thường vẫn ở nguyên cho đến khi có disruption khác.

**Sai:** “Drain thành công nghĩa là mọi replacement đã Ready.”  
**Đúng:** Drain xử lý Pods trên Node; replacement có thể Pending hoặc app đang recovery.

**Sai:** “PDB ngăn được mất điện hoặc Spot interruption.”  
**Đúng:** PDB giúp xử lý disruption tự nguyện qua Eviction API, không ngăn involuntary node failure.

**Sai:** “Delete Pod và Eviction API luôn có semantics PDB như nhau.”  
**Đúng:** Direct deletion có thể bỏ qua PDB; không dùng để lách availability guardrails.

**Sai:** “Deployment rollingUpdate được PDB kiểm soát hoàn toàn.”  
**Đúng:** Deployment strategy và PDB có cơ chế khác nhau; rollout làm readiness giảm cũng có thể ảnh hưởng budget của drain.

**Sai:** “Pod Running = Pod được PDB tính healthy.”  
**Đúng:** Readiness/healthy status mới quyết định cách PDB tính ngân sách trong nhiều trường hợp.

**Sai:** “PDB minAvailable 80% luôn cho phép ít nhất một Pod eviction.”  
**Đúng:** Khi có 3 replicas, ceil(2,4)=3, allowed có thể bằng 0.

**Sai:** “PDB maxUnavailable 25% của một replica không cho evict replica duy nhất.”  
**Đúng:** Phần trăm được làm tròn lên; phải kiểm tra budget thực và SLO.

**Sai:** “Một PDB trống selector trong policy/v1 chắc chắn không chọn Pod nào.”  
**Đúng:** `selector: {}` ở policy/v1 có thể chọn **mọi Pod trong namespace**; cần selector rõ ràng.

**Sai:** “Thêm PDB deny-all kiểu `minAvailable: 100%` là cách tốt để bảo đảm HA.”  
**Đúng:** Có thể chặn maintenance nhưng không chống involuntary failure; HA cần replicas, placement, recovery và data safety.

**Sai:** “unhealthyPodEvictionPolicy AlwaysAllow cho phép drain bất cứ healthy Pod nào.”  
**Đúng:** Field này nói về xử lý Pod **unhealthy**, không bỏ qua budget cho healthy Pods.

**Sai:** “Hai PDB cùng chọn Pod sẽ tự phối hợp ngân sách một cách rõ ràng.”  
**Đúng:** Selector chồng lấp có thể gây eviction error; thiết kế PDB scope không chồng lấp ngoài chủ đích.

**Sai:** “Required anti-affinity chỉ là gợi ý.”  
**Đúng:** `requiredDuringSchedulingIgnoredDuringExecution` là **hard placement constraint** cho Pod mới.

**Sai:** “Nếu muốn giảm node thì cứ đổi DoNotSchedule thành ScheduleAnyway.”  
**Đúng:** Đây là đánh đổi fault isolation/zone availability; phải dựa SLO và phê duyệt.

**Sai:** “Toleration bắt buộc Pod chạy trên Node tainted.”  
**Đúng:** Toleration chỉ cho phép Pod chịu taint; muốn yêu cầu placement còn cần selector/affinity phù hợp.

**Sai:** “Node có đủ CPU tức là mọi Pod đều fit.”  
**Đúng:** Memory, Pod slots, GPU, ephemeral storage, hostPort, volume attach, taints và topology đều có thể chặn.

**Sai:** “ReadWriteOnce nghĩa volume không thể chuyển sang Node mới.”  
**Đúng:** RWO có thể detach/attach sang Node khác nếu backend/topology/driver cho phép; không phải local-only mặc định.

**Sai:** “ReadWriteOnce cho phép đúng một Pod.”  
**Đúng:** RWO chủ yếu giới hạn một Node writer; RWOP là semantics cho một Pod trong CSI context hỗ trợ.

**Sai:** “PVC Bound với WFFC tự thay zone khi Pod reschedule.”  
**Đúng:** WFFC hữu ích khi provisioning/binding ban đầu; PV đã Bound vẫn có topology thực.

**Sai:** “Local PV/hostPath theo Pod đến Node mới.”  
**Đúng:** Local storage gắn với node hoặc host; cần replication/migration/backup nếu xóa node đó.

**Sai:** “Multi-Attach lỗi thì force-detach ngay.”  
**Đúng:** Cần xác minh writer cũ/fencing; cưỡng ép có thể làm hỏng dữ liệu.

**Sai:** “emptyDir là dữ liệu bền vững nên evict Job vẫn an toàn.”  
**Đúng:** emptyDir mất khi Pod bị xóa; cần checkpoint hoặc chấp nhận recomputation.

**Sai:** “DaemonSet Pod bị drain/di chuyển như Deployment Pod.”  
**Đúng:** DaemonSet có lifecycle riêng; `kubectl drain` thường bỏ qua DaemonSet Pods.

**Sai:** “Annotation safe-to-evict/do-not-disrupt là một chính sách Kubernetes chuẩn áp dụng cho mọi autoscaler.”  
**Đúng:** Đây là cơ chế theo implementation/version, không bảo đảm chặn mọi loại disruption.

**Sai:** “Drain thử bằng kind chứng minh CA sẽ consolidate trên cloud.”  
**Đúng:** Nó chỉ minh họa Eviction API/PDB/scheduler; CA/Karpenter còn tính candidate, budgets, delays và provider state.

**Sai:** “Xóa PVC giúp pod stateful dễ schedule sang node khác.”  
**Đúng:** Xóa PVC có thể xóa underlying storage theo reclaimPolicy; không dùng làm giải pháp mobility.

**Sai:** “Node xóa thành công là scale-down thành công theo SLO.”  
**Đúng:** Còn phải kiểm tra Ready, Service traffic, CSI recovery, DB quorum, error rates và cloud cleanup.

## 21. Bài tập vận dụng và câu hỏi ôn tập

### 21.1. Phân biệt ba bộ điều khiển

Một cluster có HPA, CA và VPA. HPA giảm Deployment từ 8 còn 3 Pods; VPA tăng memory requests của Pod lên 2Gi; CA muốn xóa một worker.

Hãy trả lời:

1. HPA quyết định gì, không quyết định gì?
2. VPA thay đổi yếu tố nào làm scheduler fit khác đi?
3. CA cần xem những điều kiện nào trước khi giảm Node?
4. Vì sao CPU usage thấp không đủ chứng minh Pod với memory request 2Gi có thể move?
5. Nếu PDB allowed=0, node có thể vẫn bị giữ lại không?

### 21.2. Bài toán PDB minAvailable

Deployment có 5 replicas, tất cả Ready, PDB:

```yaml
spec:
  minAvailable: 4
```

Hãy tính `desiredHealthy` và `disruptionsAllowed` trong steady state. Nếu một Pod NotReady trước khi drain, tính lại.

**Gợi ý:** Không được cộng thêm healthy dựa vào Pod `Running` nhưng không Ready.

### 21.3. PDB phần trăm

Cho `minAvailable: 80%` và số replicas kỳ vọng lần lượt là 2, 3, 4, 5, 10. Hãy điền bảng:

| Replicas | Desired healthy (làm tròn) | Allowed nếu tất cả Ready |
|---:|---:|---:|
| 2 | ? | ? |
| 3 | ? | ? |
| 4 | ? | ? |
| 5 | ? | ? |
| 10 | ? | ? |

Giải thích vì sao HPA từ 10 xuống 3 có thể khiến node scale-down khó hơn ở thời điểm ít tải.

### 21.4. maxUnavailable một replica

Với 1, 2, 3 replicas và PDB `maxUnavailable: 25%`, tính số unavailable tối đa sau làm tròn. Khi 1 replica, availability thực có thể giảm còn bao nhiêu?

### 21.5. Phân biệt voluntary và involuntary disruption

Phân loại:

- Manual node drain qua Eviction API.
- Node bị mất điện.
- Direct `kubectl delete pod`.
- HPA giảm Deployment replicas.
- Pod bị OOMKill.
- Autoscaler consolidation với eviction.

Trong tình huống nào PDB có ý nghĩa rõ ràng? Trong tình huống nào **không được kỳ vọng PDB ngăn sự cố**?

### 21.6. Bài toán anti-affinity một Pod/Node

Deployment có 3 replicas, hard podAntiAffinity theo hostname, cluster có đúng 3 eligible workers. Mỗi worker chạy một Pod.

1. Nếu bỏ một worker mà không thêm replacement, có thể giữ 3 replicas Ready không?
2. PDB minAvailable 2 có cho eviction một Pod khi cả 3 Ready không?
3. Nếu eviction được phép, Pod mới gặp rào cản scheduler gì?
4. Nếu đổi anti-affinity từ required sang preferred, cái giá phải trả là gì?

### 21.7. Node selector chỉ còn một Node phù hợp

Pod:

```yaml
nodeSelector:
  nodepool: high-memory
```

Chỉ Node A có label trên; Node B/C dư 100Gi RAM nhưng không có nhãn. Vì sao Pod không fit B/C? Có phải chỉ cần thêm label để giải quyết không? Hãy cân nhắc hardware thật, license và isolation.

### 21.8. Taints/tolerations

Node B có:

```text
dedicated=analytics:NoSchedule
```

Pod từ Node A không có toleration. CPU/RAM Node B còn nhiều. Tại sao Node B không phải target hợp lệ? Nếu thêm toleration, Pod có bắt buộc chạy trên B không?

### 21.9. TopologySpread DoNotSchedule

Một workload cần ba zones và `minDomains: 3` trong version hỗ trợ. Autoscaler đề xuất xóa node cuối cùng ở zone C.

Lập danh sách kiểm tra:

- Eligible domains còn bao nhiêu?
- Global minimum/skew sẽ tính như thế nào?
- Pod labelSelector có match đúng?
- Node affinity/taints có thay eligible domains không?
- Hành vi này đang bảo vệ HA gì?

### 21.10. CPU và memory requests

Node target allocatable CPU 4 vCPU, memory 8Gi; Pods đã có requests CPU 1,5 vCPU, memory 7Gi. Một Pod cần chuyển có requests 500m CPU và 2Gi memory.

Pod có fit không? Vì sao đo Node 10% CPU usage chưa đủ?

### 21.11. HostPort conflict

Hai Pods dùng `hostPort: 8080` trên một Node. Nếu một Pod cần chuyển sang Node đang có Pod khác giữ hostPort tương ứng, chuyện gì xảy ra? Giải thích tại sao autoscaler phải xét host resources ngoài CPU/memory.

### 21.12. Local PV và migration

StatefulSet `ledger-0` dùng PV local có `nodeAffinity` tới Worker A. Team muốn xóa Worker A vì chi phí.

Đề xuất phương án:

1. Xác minh dữ liệu/owner/backup.
2. Có storage/backend thay thế hoặc replica nào?
3. Cần ngừng writes/quorum/fencing không?
4. Làm sao chuyển dữ liệu, kiểm tra consistency?
5. Khi nào được xóa Node A?

**Không đưa giải pháp "xóa PVC để scheduler tự cấp cái mới" nếu dữ liệu phải được giữ.**

### 21.13. RWO attach

PVC RWO là cloud disk ở zone A, hiện attached Worker A. Worker B cũng zone A, Worker C zone B.

- Vì sao B có thể là target hợp lệ hơn C?
- Khi chuyển sang B cần thực hiện những bước CSI nào?
- Nếu backend báo Multi-Attach, cần điều tra gì trước force detach?
- ReadWriteOnce có nghĩa một Pod hay một Node writer?

### 21.14. WaitForFirstConsumer

PVC có StorageClass WFFC đang Pending vì chưa có Pod. Sau khi Pod chạy, PV được bind ở zone A. Vài ngày sau autoscaler xóa Node và muốn Pod ở zone B.

Giải thích vì sao WFFC **không tự chuyển volume đã Bound** sang zone B. Làm sao chọn Node replacement hợp lệ?

### 21.15. StatefulSet và PDB

Một database có 3 members (quorum 2), PDB minAvailable2, hai members healthy một member NotReady.

Nếu Node chứa một healthy member cần drain:

- Eviction được PDB cho phép không?
- Nếu cưỡng ép Pod Delete, có nguy cơ gì với quorum?
- PVC có cần detach/attach?
- Khi member NotReady phục hồi, budget thay đổi ra sao?

### 21.16. Job với emptyDir

Job ghi checkpoint vào `emptyDir` và có side effects trong hệ thống thanh toán. Node scale-down evict Job giữa chừng.

Hãy đề xuất checkpoint bền vững, idempotency keys, retry handling và policy disruption. Vì sao không nên dùng annotation safe-to-evict=true khi chưa kiểm chứng?

### 21.17. HPA và PDB cùng hoạt động

HPA minReplicas3, maxReplicas12; PDB minAvailable80%; Pod anti-affinity required theo hostname. Ở tải thấp, cluster chỉ muốn còn hai workers.

Chỉ ra **hai ràng buộc độc lập** có thể ngăn giảm xuống hai workers và giải pháp kiến trúc để vẫn giữ availability:

1. PDB cho phép eviction hay không?
2. Ba replicas có thể cùng sống trên hai hostnames khi anti-affinity required không?

### 21.18. So sánh manual drain với CA

Lab dùng `kubectl drain` và PDB chặn. Production CA không xóa Node dù manual drain giả lập từng thành công ở staging.

Hãy liệt kê các điều kiện CA có thêm: group min size, unneeded-time, utilization threshold, local/system pod guardrails, simulation, provider capacity, delays. Vì sao không được kết luận CA bug chỉ từ kết quả manual drain?

### 21.19. So sánh CA và Karpenter

Cho:

```text
Pod API PDB disruptionsAllowed=1
NodePool disruption budget=0
Pod placement và PVC đều hợp lệ
```

Node có được Karpenter voluntary-consolidate không? Nếu NodePool budget mở nhưng PDB allowed0 thì sao? Giải thích sự khác biệt về phạm vi ngân sách.

### 21.20. PDB unhealthyPodEvictionPolicy

Một Pod NotReady vĩnh viễn bị mắc trên Node cần bảo trì. PDB `minAvailable: 2` có `unhealthyPodEvictionPolicy: AlwaysAllow`.

Hãy mô tả:

- Policy này thay đổi cách xét **Pod unhealthy** thế nào?
- Có cho phép eviction healthy Pods tùy tiện không?
- Nếu Pod unhealthy đang giữ database lock dù NotReady, cần thêm điều kiện gì?
- Vì sao test ở staging cần thiết?

### 21.21. Phân biệt Pending và ContainerCreating

Pod replacement sau drain:

**Case A:** `Pending` với Event `FailedScheduling` do affinity.

**Case B:** Node đã chọn nhưng Pod `ContainerCreating` và Event `FailedAttachVolume`.

Hãy lập quy trình chẩn đoán cho từng case. Tại sao sửa PDB không giải quyết trực tiếp hai lỗi này?

### 21.22. Một node nhiều blocker

Node có:

```text
frontend-1: PDB minAvailable 2/2
db-0:       local PV chỉ ở node đó
agent:      DaemonSet
job-9:      emptyDir checkpoint chưa upload
```

Hãy điền bảng:

| Pod | Có thể evict? | Có thể reschedule? | An toàn dữ liệu? | Hành động trước scale-down |
|---|---|---|---|---|
| frontend-1 | ? | ? | ? | ? |
| db-0 | ? | ? | ? | ? |
| agent | ? | ? | ? | ? |
| job-9 | ? | ? | ? | ? |

Vì sao chỉ giảm PDB frontend không đủ để xóa Node an toàn?

### 21.23. Test trên kind

Thực hiện lab ở §16 và ghi:

1. Hai workers có label `lab.autoscaling/worker=true` không?
2. Hai replicas phân bố mỗi worker một Pod không?
3. PDB minAvailable2 có allowed=0 khi hai Pods Ready không?
4. Drain lần 1 trả thông báo/exit code gì? Node có cordon không?
5. Sau uncordon và minAvailable1, drain lần 2 cho eviction không?
6. Replacement Pod có Pending vì anti-affinity/selector không?
7. Sau uncordon, Deployment trở về 2/2 Ready không?
8. Sau restore PDB, status trở về baseline không?
9. Đã dọn đúng tài nguyên cluster riêng, không đụng môi trường khác?

**Không báo cáo các phép thử đã chạy nếu bạn chỉ đọc bài và chưa tạo cluster kind.**

### 21.24. Bài tập Go/No-go

Bạn là người review thay đổi xóa Node `worker-17`:

```text
Node CPU usage:           4%
Node memory requests:    75%
PDB current/desired:     2/2, allowed=0
Pod app:                 required anti-affinity
PVC:                     RWO disk zone-a
Node khác zone-a:        Không có
Quorum database:         Chưa xác minh
```

Quyết định Go hay No-go? Đưa ra ít nhất **bốn blocker** và kế hoạch thu thập bằng chứng/đổi kiến trúc trước khi được phép drain.

### 21.25. Bài tập sửa thiết kế mà không phá HA

Nhóm muốn giảm số worker từ 6 xuống 3 nhưng vẫn yêu cầu:

- API ba replicas trên ba hostnames khác nhau.
- Database 3 members, quorum2, phân bố hai zones.
- Mỗi member DB có PVC RWO và volume ở zone cụ thể.
- PDB bảo vệ availability, có maintenance và rolling upgrades.

Lập kế hoạch:

1. Số placement domains tối thiểu và node pool/zone capacity.
2. PDB/hpa minReplicas thích hợp.
3. CSI topology và data/fencing.
4. Gracetime và app readiness.
5. Controller/node disruption budgets.
6. Giới hạn chi phí hợp lý khi phải giữ headroom cho HA.

Không có một đáp án “cứ bỏ PDB” phù hợp; phải đáp ứng SLO thật.

### 21.26. Bài tập xử lý incident

Sau khi consolidation, API có 1/3 Ready, PDB allowed0, một Pod Pending do topology và một Pod ContainerCreating vì CSI Multi-Attach.

Hãy trình bày thứ tự xử lý:

- Dừng các thay đổi scale-down gây tác động thêm theo quy trình.
- Xác định service availability và Pod nào còn Ready.
- Xem FailedScheduling/Node labels/spread cho Pod Pending.
- Xem CSI/backend detach/attach/fencing cho Pod ContainerCreating.
- Không force delete/attach dữ liệu.
- Khôi phục capacity và placement hợp lệ; kiểm tra app recovery.
- Theo dõi PDB sau khi Pods Ready và cập nhật runbook.

### 21.27. Bài tập thiết kế khả năng kiểm chứng

Hãy đề xuất các metric/alert để phát hiện:

- Nodes ở trạng thái unneeded nhưng không removed lâu hơn mục tiêu.
- Số PDB có `disruptionsAllowed=0` kéo dài.
- Pods Pending do hard affinity, topology, taints hoặc tài nguyên.
- CSI attach/mount latency và Multi-Attach errors.
- Deployment/StatefulSet desired vs available.
- DB replication/quorum health.
- Node scale-down causing HTTP error/latency spikes.

Ghi chú: metric names có thể khác giữa CA, Karpenter, kube-state-metrics, CSI và monitoring stack. Không tự khẳng định một metric bất kỳ tồn tại sẵn trong mọi cluster.

### 21.28. Bài tập thay đổi PDB có kiểm soát

Một owner đề xuất sửa PDB của service 3 replicas từ `minAvailable: 3` sang `minAvailable: 2`.

Hãy đánh giá:

1. Có đủ requests capacity sau khi mất một replica không?
2. Service có thể chịu mất một Pod khỏi load balancer không?
3. Có hard placement khác khiến replica thay thế Pending?
4. Có PDB chồng lấp hoặc unhealthy Pod?
5. Có rollback bằng source control và positive/negative tests?
6. Có cần bổ sung replicas trước thay đổi không?

### 21.29. Bài tập đọc PV nodeAffinity

PV:

```yaml
spec:
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values: ["zone-a"]
```

Pod dùng PVC bind PV này, autoscaler muốn chuyển nó sang node zone-b. Pod có thể chạy với cùng PV không? Vì sao xóa hoặc sửa PV nodeAffinity không tạo khả năng attach cross-zone của backend?

### 21.30. Bài tập so sánh kết quả trước/sau

Hoàn thành bảng:

| Điều kiện | Trước thay đổi | Sau thay đổi trong lab | Kết luận hợp lý |
|---|---|---|---|
| PDB minAvailable | 2 | 1 | ? |
| PDB allowed khi 2 Ready | 0 | 1 | ? |
| Worker A | schedulable | cordoned sau drain | ? |
| Replicas Ready | 2 | có thể 1 | ? |
| Replacement Pod | không cần | Pending do anti-affinity | ? |
| Storage | không PVC | không PVC | ? |
| CA/Karpenter | không cài | không cài | ? |

Vì sao kết quả lab không chứng minh volume migration hoặc cloud instance deletion?

## 22. Checklist trước khi công nhận node scale-down an toàn

Một kết quả thành công không chỉ là Node giảm từ 10 còn 9, mà là **workload và dữ liệu vẫn đáp ứng SLO sau khi node bị loại bỏ**. Đội platform và owner workload cần xác minh:

| Hạng mục | Câu hỏi xác nhận | Bằng chứng |
|---|---|---|
| Controller | Ai sở hữu node lifecycle? | Node group/NodePool/NodeClaim, logs |
| Mục tiêu | Node có thật sự thuộc tập cần giảm? | Node name/context/provider ID/zone |
| Giới hạn tối thiểu | Node pool min size và capacity dự phòng? | Cloud/node pool settings |
| Requests | CPU/memory/ephemeral/extended resources có fit? | Node allocated resources, Pod requests |
| Hard affinity | nodeSelector/required affinity có target thay thế? | PodSpec, Node labels |
| Pod anti-affinity | Còn đủ eligible hostnames? | Replica placement, Pod selectors |
| Topology spread | Vẫn đạt zone/hostname skew và minDomains? | Constraint + eligible domains |
| Taints | Target nodes có bị NoSchedule/NoExecute không? | Node taints/Pod tolerations |
| Volume | PV có local hoặc node/zone affinity? | PVC/PV/StorageClass, CSI support |
| Attach | RWO/RWOP, attach limit, fencing có hợp lệ? | CSI/backend Events |
| PDB | Có budget eviction cho từng Pod? | currentHealthy/desiredHealthy/allowed |
| Readiness | Controller desired/available và readiness thực? | Deployment/StatefulSet/Pods |
| Controller khác | Có rollout/HPA/VPA/maintenance song song? | Events/change calendar |
| Node-level budget | Karpenter/CA policy cho phép disruption? | NodePool budgets/CA settings |
| System Pods | DaemonSet/static/critical Pods được xử lý đúng? | Pod owner và runbook nền tảng |
| Batch state | Job checkpoint, idempotency và restart? | App/job workflow |
| Graceful shutdown | Connections/session drain hoạt động? | Test HTTP/gRPC, termination metrics |
| Data safety | Quorum/backup/restore/fencing đạt yêu cầu? | Operator/storage SLO/restore drills |
| Observability | Có signal lỗi trước/sau scale-down? | PDB/CSI/SLO dashboards, alerts |
| Rollback | Có thể khôi phục node capacity và app? | Change plan và owner |

### 22.1. Bốn câu hỏi xác định nhanh

Khi một node không bị giảm, hỏi theo thứ tự:

1. **Controller có muốn/được phép chọn Node này không?** Nếu chưa, đọc minSize, budgets, utilization, cooldown/delay.
2. **Các Pod trên Node có được phép eviction không?** Đọc PDB, owner và các guardrails/protection.
3. **Có đủ Node hợp lệ để đặt lại Pod không?** Đọc required affinity, spread, taints, resource requests và system overhead.
4. **Dữ liệu có theo Pod một cách an toàn không?** Đọc PVC/PV topology, CSI attach, local/hostPath, quorum và fencing.

Nếu một câu trả lời là **không**, không thể chỉ “tăng timeout” để giải quyết về mặt kiến trúc.

### 22.2. Phân biệt ba câu kết luận trong báo cáo

**Kết luận A — Node không được chọn để consolidation:**

> Controller chưa coi Node đủ điều kiện vì node group min size, cooldown, disruption policy hoặc candidate criteria. Chưa có hành động eviction.

**Kết luận B — Node đã là ứng viên nhưng Pod không thể move:**

> Một hoặc nhiều Pod đang bị PDB chặn, hard scheduling constraints ngăn placement hoặc PV/CSI không hỗ trợ di chuyển dữ liệu theo topology hiện tại.

**Kết luận C — Đã drain nhưng workload chưa hồi phục:**

> Eviction có thể đã được chấp thuận, nhưng replacement Pod đang Pending/ContainerCreating hoặc ứng dụng chưa Ready do scheduler, CSI, startup và app recovery. Cần xử lý theo dữ liệu và SLO, không đánh dấu scale-down hoàn tất chỉ dựa vào Node API.

Viết báo cáo theo bằng chứng cụ thể giúp đội ứng dụng và platform xác định đúng owner, tránh quy mọi lỗi về “Cluster Autoscaler”.

### 22.3. Các thao tác cần tuyệt đối thận trọng

Không tự thực hiện trong production ngoài quy trình đã được duyệt:

- `kubectl drain` hoặc `kubectl delete node` lên một node không rõ owner.
- `kubectl delete pod --force --grace-period=0` để vượt qua PDB.
- Giảm `minAvailable` hoặc tăng `maxUnavailable` của database/quorum workload tùy tiện.
- Đổi hard affinity/spread thành preferred để “ép” scheduler.
- Xóa PVC/PV, sửa nodeAffinity, force-detach RWO volume hoặc xóa VolumeAttachment.
- Xóa/provision lại Node group khi chưa kiểm tra min size, Cloud capacity và storage zone.
- Gắn nhãn/toleration cho Node để bypass ràng buộc security/placement.
- Xóa annotation bảo vệ disruption mà không hiểu checkpoint/writer state.
- Tắt agent CNI/CSI hoặc tạo Pod privileged/hostPath để thử data mobility.
- Tuyên bố đã hoàn thành Node scale-down khi Pod/Data/SLO chưa hồi phục.

**Nguyên tắc:** Tối ưu tài nguyên là mục tiêu hợp lệ, nhưng không được đánh đổi một ràng buộc bảo vệ HA/dữ liệu chỉ để một chỉ số “số Node còn lại” giảm.

## 23. Tổng kết

Thu nhỏ node trong Kubernetes là bài toán **mở rộng/thu hẹp năng lực hạ tầng gắn với Pod disruption và rescheduling**, chứ không phải chỉ đọc CPU utilization. HPA có thể giảm replicas, nhưng **CA, Karpenter hoặc node autoscaler khác** chỉ giảm node sau khi các điều kiện riêng của controller, scheduler, PDB, storage và provider cho phép.

Có ba ràng buộc cốt lõi cần đánh giá theo từng Pod:

1. **Scheduling:** `nodeSelector`, required node/pod affinity, `topologySpreadConstraints`, taints, requests, capacity và zone quyết định Pod thay thế **có nơi chạy không**. Hard constraints có thể bảo vệ HA hoặc tuân thủ yêu cầu nghiệp vụ; không tự gỡ chúng để giảm chi phí.
2. **Volume và dữ liệu:** PVC/PV có thể có `nodeAffinity` theo node/zone, local PV hoặc `hostPath` không tự di chuyển, RWO cần detach/attach/fencing an toàn, CSI có attach limits và ứng dụng cần phục hồi dữ liệu. `WaitForFirstConsumer` không biến volume đã Bound thành volume đa vùng.
3. **PDB:** `minAvailable`/`maxUnavailable`, số replicas kỳ vọng, trạng thái Ready và quy tắc làm tròn quyết định `disruptionsAllowed`. PDB có thể chặn voluntary eviction dù có nơi đặt Pod; ngược lại **PDB cho eviction không có nghĩa scheduler/CSI/app phục hồi được**. Nó không ngăn node crash và không thay cơ chế quorum/backup.

Ngoài ba điều kiện này còn có DaemonSet/static/system Pods, Jobs, local ephemeral data, termination grace, annotation bảo vệ disruption, NodePool budgets, min node counts, delays và cloud capacity. Một node có thể bị nhiều blocker đồng thời.

Quy trình an toàn là **xác minh controller và context → inventory Pods → đọc PDB/health → mô phỏng placement → kiểm tra PV/CSI và dữ liệu → phê duyệt disruption → theo dõi reschedule, Ready và SLO → rollback khi cần**. Lab kind chứng minh hai điều kiện quan trọng: PDB có thể từ chối eviction, và sau khi eviction được phép, hard anti-affinity vẫn có thể khiến Pod thay thế Pending.

**Kết luận thực hành:** Một node chỉ nên được loại bỏ khi việc di chuyển **tất cả workload liên quan** được phép, khả thi về scheduling và an toàn về dữ liệu; sau đó controller/cloud phải xử lý vòng đời node, còn ứng dụng phải trở lại trạng thái phục vụ mong muốn. Đó là cách tận dụng autoscaling để tiết kiệm tài nguyên mà vẫn giữ được **tính sẵn sàng, tính toàn vẹn dữ liệu và khả năng vận hành kiểm chứng được**.
