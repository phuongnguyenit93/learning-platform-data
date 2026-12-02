# Mở rộng thủ công và tránh xung đột với bộ điều khiển autoscaling

## 1. Bài toán: ai thực sự quyết định số replica?

Một Deployment triển khai API có hai replica. Khi hệ thống nhận nhiều yêu cầu, người vận hành chạy `kubectl scale deployment/api --replicas=5`. Vài chục giây sau, số replica lại giảm còn hai. Có thể Kubernetes đang hoạt động **đúng theo thiết kế**: một HorizontalPodAutoscaler (HPA) liên tục tính toán số replica dựa trên metrics và ghi kết quả về workload. Nếu GitOps cũng thường xuyên áp dụng manifest có `spec.replicas: 2`, các tác nhân này càng dễ tạo vòng ghi đè.

Trong chương **ReplicaSet và Deployment**, cần hiểu ba khía cạnh độc lập:

- **Trạng thái mong muốn:** Deployment/ReplicaSet phải duy trì số Pod phù hợp với cấu hình đã được API server ghi nhận.
- **Nguồn quyết định số lượng:** một người vận hành, GitOps hoặc bộ điều khiển autoscaling có thể cùng muốn thay đổi số replica; nếu không phân chia trách nhiệm, giá trị có thể dao động.
- **Năng lực phục vụ thực tế:** yêu cầu năm replica không bảo đảm có năm Pod `Ready`; scheduler, tài nguyên node, image, readiness probe và network còn quyết định thời điểm workload thực sự phục vụ được.

Bài thuộc module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, tập trung vào triển khai, cập nhật, giám sát và khắc phục sự cố workload theo nguyên tắc trạng thái mong muốn, nối tiếp kiến thức Pod, Deployment, Service, networking, scheduling, lưu trữ, RBAC và autoscaling.

Sau bài học, bạn có thể:

1. Thực hiện `kubectl scale` trên Deployment, dùng điều kiện `--current-replicas` để giảm rủi ro ghi đè nhầm và xác minh số replica thật sự sẵn sàng.
2. Phân biệt `Deployment.spec.replicas`, `ReplicaSet.spec.replicas`, `status.replicas`, `readyReplicas` và `availableReplicas`.
3. Giải thích HPA theo dõi metrics, tính desired replicas, sử dụng subresource `/scale` và cách min/max/behavior ảnh hưởng tốc độ scale.
4. Nhận biết xung đột do người dùng, HPA, GitOps hoặc một autoscaler khác cùng kiểm soát `replicas`.
5. Lập quy trình chuyển giao quyền điều khiển giữa manual scaling và HPA có quan sát, rollback và phối hợp với hệ thống quản lý manifest.
6. Thực hành scaling không cần HPA và kiểm tra HPA khi cụm có Metrics API; giải thích vì sao CPU target không hoạt động nếu thiếu CPU requests.

> **Lưu ý thực hành:** Những lệnh có tác dụng ghi chỉ dùng trong cluster lab/dev đã được cho phép. Trước mọi thao tác, xác minh context, namespace và nguồn quản lý manifest. Không dùng `kubectl scale` trên workload production để “thử xem autoscaler có hoạt động không”.

## 2. Deployment, ReplicaSet và Pod phản ứng ra sao khi scale?

Trong triển khai thông thường, **Deployment** quản lý một hoặc nhiều **ReplicaSet**. ReplicaSet tạo/xóa Pod để tiến về số replica mong muốn; scheduler gán Pod mới vào node phù hợp và kubelet tạo container trên node.

```mermaid
flowchart TB
    M["Người vận hành / GitOps"] -->|"Ghi spec.replicas"| D["Deployment: số replica mong muốn"]
    H["HPA: metrics -> desired replicas"] -->|"/scale của Deployment"| D
    D --> C["Deployment controller"]
    C --> RS["ReplicaSet: số Pod mục tiêu"]
    RS --> Pods["Pod mới/Pod kết thúc"]
    Pods --> Sch["Scheduler và kubelet"]
    Sch --> Ready["Pod Ready, Service EndpointSlice cập nhật"]
    Metrics["Metrics API: CPU/memory/custom/external"] --> H
    Nodes["Node capacity / node autoscaler"] --> Sch
```

Khi **không có rollout đang diễn ra**, Deployment thường chỉ có một ReplicaSet đang hoạt động và tổng Pod ổn định xấp xỉ `spec.replicas` sau khi mọi thứ hội tụ. Khi đang rolling update, có thể có nhiều ReplicaSet và số Pod thực tế tạm thời **cao hơn hoặc thấp hơn số mong muốn** tùy `maxSurge`, `maxUnavailable`, readiness và thời gian chấm dứt.

Các trường dễ nhầm:

| Trường | Câu hỏi được trả lời |
| --- | --- |
| `Deployment.spec.replicas` | Người dùng/controller **đang yêu cầu** bao nhiêu Pod? |
| `Deployment.status.replicas` | Controller hiện ghi nhận tổng số Pod không ở trạng thái kết thúc theo cách tổng hợp của Deployment là bao nhiêu? |
| `Deployment.status.updatedReplicas` | Bao nhiêu Pod đã dùng template mới nhất? |
| `Deployment.status.readyReplicas` | Bao nhiêu Pod hiện Ready? |
| `Deployment.status.availableReplicas` | Bao nhiêu Pod đạt điều kiện available, bao gồm `minReadySeconds` nếu có? |
| `ReplicaSet.spec.replicas` | ReplicaSet cụ thể đang cần duy trì bao nhiêu Pod? |
| `HPA.status.currentReplicas` / `desiredReplicas` | Autoscaler đang quan sát bao nhiêu replica và đề xuất/đã đặt mục tiêu bao nhiêu? |

Không dùng `spec.replicas` làm chỉ số “đã mở rộng thành công”. Ví dụ `spec.replicas=6` nhưng `readyReplicas=2` có thể do bốn Pod khác bị `Pending`, `ImagePullBackOff` hoặc readiness probe thất bại.

### 2.1. Vì sao cần scale Deployment thay vì ReplicaSet?

Khi Deployment là chủ sở hữu ReplicaSet, **Deployment controller quyết định số replica phân bổ cho các ReplicaSet**. Bạn có thể gọi API sửa `ReplicaSet.spec.replicas`, nhưng controller có thể nhanh chóng điều chỉnh lại để khớp Deployment; thao tác đó còn gây khó hiểu trong rollout đang tiến hành.

Với ứng dụng do Deployment quản lý, thao tác thường phải nhắm **Deployment**:

```bash
kubectl -n scale-lab scale deployment/web --replicas=3
```

Tránh scale trực tiếp một ReplicaSet con rồi giả định sẽ có tác dụng lâu dài. Nếu chỉ có ReplicaSet độc lập, không có Deployment sở hữu, thì mô hình điều khiển khác và có thể scale ReplicaSet đó. Dù vậy, khi triển khai ứng dụng lâu dài nên cân nhắc dùng Deployment để nhận lợi ích rolling update/rollback.

### 2.2. Việc tăng/giảm replica tác động gì?

- **Scale up:** ReplicaSet tạo thêm Pod; chúng phải được schedule, pull image, mount volume và vượt readiness probe. Việc API chấp nhận lệnh scale **không cấp thêm CPU/RAM cho cluster**.
- **Scale down:** controller chọn Pod để chấm dứt theo cơ chế của mình; ứng dụng cần graceful shutdown và Service/EndpointSlice sẽ cập nhật bất đồng bộ.
- **Persistent storage:** Pod mới cần volume và access mode phù hợp; một PVC `ReadWriteOnce` dùng chung không mặc nhiên thích hợp cho nhiều Pod trên nhiều node.
- **Disruption control:** PodDisruptionBudget chủ yếu điều chỉnh các voluntary eviction qua Eviction API; **không được xem PDB là bảo đảm ngăn controller scale down** Deployment khi số replica mong muốn giảm.

## 3. Manual scaling: thao tác có điều kiện và kiểm chứng kết quả

### 3.1. `kubectl scale` thay điều gì?

Lệnh `kubectl scale` cập nhật số replica mong muốn qua giao diện scale của workload, thay vì trực tiếp tạo Pod. Ví dụ:

```bash
kubectl -n scale-lab get deployment web
kubectl -n scale-lab scale deployment/web --replicas=4
kubectl -n scale-lab get deployment web
kubectl -n scale-lab get pods -l app=web -o wide
```

Một lệnh scale thành công chứng minh API đã chấp nhận cập nhật **desired replicas**. Để đánh giá ứng dụng sẵn sàng, kiểm tra thêm `READY`, `AVAILABLE`, rollout status, Events và metrics, đồng thời quan sát độ trễ scale.

Nếu Deployment có HPA, GitOps hoặc controller khác đang điều khiển replicas, giá trị bạn vừa đặt **có thể bị thay lại**. Lệnh scale không tự tạo “khóa” ngăn autoscaler.

### 3.2. Đặt precondition để tránh ghi đè theo giả định cũ

Giả sử trước khi thay đổi, Deployment đang có hai replica và runbook yêu cầu tăng lên ba **chỉ khi** trạng thái mong muốn vẫn là hai. Dùng:

```bash
kubectl -n scale-lab scale deployment/web --current-replicas=2 --replicas=3
```

`--current-replicas=2` kiểm tra số replica hiện tại trước khi cập nhật; nếu giá trị đã thay đổi, lệnh bị từ chối. Như vậy, người vận hành có cơ hội đọc lại nguyên nhân trước khi ghi tiếp.

**Giới hạn:** Điều kiện này không trao quyền sở hữu độc quyền trường `replicas`. Sau một lần scale thành công, HPA vẫn có thể tính lại và ghi giá trị khác vào lần reconcile tiếp theo. Trong hệ thống có nhiều writer, cần phân công **nguồn quyết định** thay vì chỉ dựa vào precondition.

### 3.3. Cách quan sát sau khi scale

```bash
kubectl -n scale-lab get deployment web -o wide
kubectl -n scale-lab get deployment web -o yaml
kubectl -n scale-lab get replicasets -l app=web
kubectl -n scale-lab get pods -l app=web -o wide
kubectl -n scale-lab rollout status deployment/web --timeout=180s
kubectl -n scale-lab get events --sort-by=.metadata.creationTimestamp
```

Bước đọc `-o yaml` nên chú ý `spec.replicas`, `status.readyReplicas`, `status.availableReplicas` và `status.conditions`. Nếu workload vừa đổi template và scale cùng lúc, cần phân biệt Pod mới của ReplicaSet mới với Pod cũ để không đọc sai tiến độ rollout.

`kubectl rollout status` hữu ích nhưng **không thay thế kiểm thử dịch vụ thực tế**: HPA và readiness có thể biến động tiếp sau khi lệnh trả về.

## 4. HPA hoạt động như một vòng điều khiển

**HorizontalPodAutoscaler** là controller điều chỉnh **số replica của workload có hỗ trợ scale subresource** như Deployment hoặc StatefulSet. HPA không tự chọn node hay tạo container; sau khi HPA thay desired replicas, Deployment/ReplicaSet và scheduler/kubelet thực hiện các bước tiếp theo.

```mermaid
sequenceDiagram
    participant M as Metrics API
    participant H as HPA controller
    participant A as Kubernetes API
    participant D as Deployment controller
    participant K as Scheduler/kubelet
    M-->>H: Metric usage hiện tại
    H->>A: Đọc Scale hiện tại và target
    H->>H: Tính desired replicas, áp dụng min/max và behavior
    H->>A: Ghi /scale (desired replicas)
    A-->>D: Deployment replicas thay đổi
    D->>K: Tạo/xóa Pod qua ReplicaSet
    K-->>A: Pod readiness/status
    A-->>H: Quan sát vòng reconcile tiếp theo
```

Thông thường HPA có một chu kỳ reconcile định kỳ do cluster cấu hình. Nó không phản ứng tức thời như một trigger đồng bộ; độ trễ metrics, lịch reconcile, readiness, scheduler và ứng dụng đều ảnh hưởng thời gian scale.

### 4.1. Các thành phần cần có để dùng CPU/memory HPA

Với HPA dựa trên CPU/memory usage, cluster cần Metrics API cung cấp số liệu Pod, thường do **Metrics Server** triển khai. Một cluster cục bộ như kind **không mặc nhiên** có Metrics Server. Vì vậy:

- `kubectl top pods` hoặc `kubectl top nodes` báo metrics API không có thì **chưa thể kết luận Deployment bị hỏng**.
- HPA có thể tồn tại ở API nhưng không tính được replica vì chưa có metrics phù hợp.
- Với CPU utilization theo phần trăm, các container liên quan phải có `resources.requests.cpu`; request là mẫu số để quy đổi usage thành utilization.
- Với memory utilization, nguyên tắc tương tự áp dụng cho `resources.requests.memory`.
- HPA dùng custom/external metrics còn cần API adapter/provider tương ứng; không thể tự suy ra metrics từ nhãn của Kubernetes.

Đừng cài Metrics Server bằng nguồn YAML không kiểm chứng hoặc vô hiệu hóa xác thực TLS chỉ để đạt một demo. Phần lab manual scaling bên dưới chạy được **không cần HPA**; lab HPA là phần mở rộng có điều kiện.

### 4.2. Tính số replica mong muốn thế nào?

Với một metric thích hợp, mô hình đơn giản thường là:

\[
\text{desiredReplicas} = \left\lceil \text{currentReplicas} \times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}} \right\rceil
\]

Ví dụ: hiện có **3 replica**, average CPU utilization là **90%** của request, target của HPA là **60%**. Giá trị sơ bộ:

\[
\left\lceil 3 \times \frac{90}{60} \right\rceil = 5
\]

Nếu cấu hình `maxReplicas=4`, HPA phải giới hạn mục tiêu **không vượt quá 4** theo cấu hình. Dù tính ra 4, scheduler vẫn có thể không tìm được node để chạy đủ bốn Pod.

Đây là công thức khái quát để hiểu cơ chế. HPA thực tế còn xét tolerance, Pod mới/chưa Ready, metrics bị thiếu, giới hạn thay đổi, stabilization window và những quy tắc khác của controller. Với **nhiều metric**, HPA tính mục tiêu từ từng metric rồi thường chọn kết quả lớn nhất có thể dùng theo quy tắc của thuật toán. Không dựa vào phép chia đơn giản để cam kết số replica tại một thời điểm.

### 4.3. `minReplicas`, `maxReplicas` và behavior

| Trường | Vai trò | Sai lầm thường gặp |
| --- | --- | --- |
| `spec.minReplicas` | Giới hạn số replica tối thiểu của HPA | Đặt quá thấp làm giảm headroom khi có spike |
| `spec.maxReplicas` | Giới hạn số replica tối đa mà HPA có thể yêu cầu | Đặt quá cao khi cluster không có capacity hoặc quota |
| `spec.metrics` | Chỉ số mục tiêu, loại resource/pod/object/external | Dùng CPU utilization nhưng thiếu CPU requests |
| `spec.behavior.scaleUp` | Chính sách và cửa sổ ổn định khi tăng replica | Scale quá nhanh gây pull image/connection storm |
| `spec.behavior.scaleDown` | Chính sách và cửa sổ ổn định khi giảm replica | Giảm quá nhanh làm mất capacity khi tải dao động |
| `status.conditions` | HPA có thể đọc metrics và scale, hoặc đang bị giới hạn? | Chỉ nhìn `TARGETS` mà không đọc reason/events |

Không mặc định HPA scale ngay khi người dùng thay `minReplicas`: có độ trễ controller, metrics và tình trạng workload. Hãy kiểm tra kết quả thực tế qua `kubectl describe hpa`, Deployment/Pod status và hệ thống metrics.

### 4.4. Một HPA có thể điều khiển workload qua `/scale`

Ví dụ HPA v2:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web-hpa
  namespace: scale-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web
  minReplicas: 2
  maxReplicas: 5
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
    scaleDown:
      stabilizationWindowSeconds: 120
```

Cấu hình này khai báo HPA cho Deployment `web`, tối thiểu hai và tối đa năm replica, dựa trên average CPU utilization target 60%. Cửa sổ ổn định scale down 120 giây nhằm giảm dao động trong demo; thời gian thực tế còn phụ thuộc chính sách controller/cluster.

**Chỉ có một nguồn autoscale replicas theo chủ đích:** Đừng tạo hai HPA cùng nhắm đến một Deployment rồi mong HPA “tự phối hợp” với nhau. Nếu dùng KEDA hoặc công cụ tạo/quản lý HPA khác, cần xác định controller nào sở hữu đối tượng HPA và cơ chế metric để tránh tạo cấu hình tranh chấp.

## 5. Các kiểu xung đột khi có nhiều tác nhân cùng sửa replicas

### 5.1. Manual `kubectl scale` và HPA

Tình huống thường gặp:

1. HPA đọc metrics và tính số replica nên là **2**.
2. Người vận hành tăng thủ công `Deployment.spec.replicas` lên **5** để xử lý sự cố.
3. HPA reconcile tiếp theo và có thể đặt lại replicas về **2** dựa trên target/metrics/behavior.
4. Người vận hành tiếp tục scale thủ công lên 5, tạo vòng thay đổi ngược chiều.

Hai thao tác có thể đều hợp lệ về mặt API. Đây là **xung đột ý định điều khiển**, không nhất thiết có HTTP `409 Conflict`. Giá trị replicas dao động dù không xuất hiện lỗi API.

Cách phù hợp là sửa **chính sách HPA** đã được phê duyệt, ví dụ điều chỉnh `minReplicas` cho giai đoạn chịu tải; hoặc thực hiện quy trình **chuyển giao từ auto sang manual** có thời hạn, thay vì liên tục chạy scale.

### 5.2. GitOps/Helm và HPA cùng ghi `spec.replicas`

Một manifest khai báo:

```yaml
spec:
  replicas: 2
```

Nếu một công cụ GitOps liên tục đưa giá trị này về cluster, trong khi HPA đang điều khiển `/scale`, hai bên có thể “giằng co” số replica. Những hệ thống áp dụng thay đổi bằng các chiến lược khác nhau (client-side apply, server-side apply, patch, Helm upgrade) sẽ có chi tiết ownership/merge khác nhau, nhưng vấn đề cốt lõi vẫn là **hai writer với hai nguồn sự thật**.

Khuyến nghị cho workload được HPA quản lý:

- Xác định **HPA là nguồn điều khiển số replica động** và quản lý `minReplicas`/`maxReplicas`/metrics/behavior ở repository chính thức.
- Cấu hình Helm/GitOps không liên tục ép `spec.replicas` về một con số tĩnh. Với manifest declarative, thường **bỏ `spec.replicas` khi HPA sở hữu số lượng**, theo cách phù hợp công cụ quản lý field.
- Lên kế hoạch chuyển đổi: **xóa field `replicas` khỏi manifest của Deployment đã có thể gây thay đổi số replica một lần** tùy phương thức apply/ownership/defaulting. Kiểm tra diff và áp dụng trong quy trình kiểm soát trước khi gỡ field.
- Dùng `managedFields`, audit log và lịch sử sync để xác định writer thực tế, không chỉ tin vào tên annotation `managed-by`.

Không dùng thay đổi trực tiếp trên cluster để “thắng” GitOps nếu GitOps là source of truth, vì hệ thống sẽ đồng bộ lại.

### 5.3. Scale trực tiếp ReplicaSet con

Khi người dùng tăng `ReplicaSet.spec.replicas` từ 2 lên 6 nhưng Deployment vẫn mong 2, Deployment controller có thể trả ReplicaSet về 2. Điều này không giống HPA: **Deployment vốn đã là chủ sở hữu vòng đời ReplicaSet**.

### 5.4. HPA, VPA và autoscaling node

| Bộ điều khiển | Điều chỉnh gì? | Có xung đột với manual replicas không? |
| --- | --- | --- |
| **HPA** | Số replica của workload qua `/scale` | Có thể tranh với `kubectl scale` hoặc GitOps ghi replicas |
| **VPA** (nếu được cài đặt) | Đề xuất/điều chỉnh CPU/RAM requests/limits tùy mode và cấu hình | Không trực tiếp quyết định replicas, nhưng nếu cùng dùng CPU/memory metrics có thể tạo tương tác/feedback với HPA |
| **Cluster Autoscaler / node autoscaler** | Số node hoặc capacity của node pool theo logic riêng | Không trực tiếp ghi Deployment replicas; bổ sung capacity khi Pod không schedule được |
| **KEDA/external autoscaler** | Tạo/quản lý HPA hoặc cơ chế scale dựa vào event/external metrics tùy thiết lập | Cần tránh nhiều controller độc lập cùng sở hữu cùng target/field |
| **Deployment controller** | Số Pod theo spec qua ReplicaSet, rolling update | Luôn reconcile ReplicaSet; không phải thuật toán tính tải kiểu HPA |

HPA tăng replicas không đảm bảo node mới xuất hiện. Node autoscaler cũng không đảm bảo có thêm Pod nếu HPA/Deployment chưa tăng desired replicas. Về memory/cpu, VPA thay requests có thể làm thay đổi mẫu số CPU utilization HPA — cần kiểm tra tương tác thực tế khi bật cả hai.

### 5.5. Xung đột field ownership khác xung đột phiên bản

- **Stale resourceVersion/`409 Conflict`:** client ghi bản cũ so với bản đã được cập nhật; cần GET lại và tính lại thay đổi.
- **Server-Side Apply field ownership conflict:** một manager muốn chiếm trường thuộc quyền quản lý của manager khác; cần làm rõ quyền sở hữu, không dùng `--force-conflicts` như lối tắt.
- **Xung đột logic không có lỗi API:** HPA và GitOps liên tục ghi lần lượt 2 và 5; cả hai thao tác có thể thành công và vẫn gây nhiễu.

Dù thuộc loại nào, giải pháp bền vững là xác định **nguồn quyết định replicas** và thống nhất cơ chế áp dụng, chứ không retry vô hạn.

## 6. Quy trình lựa chọn manual scaling hay autoscaling

### 6.1. Khi nào manual scaling hợp lý?

Manual scaling phù hợp khi:

- Cluster lab hoặc workload chưa có Metrics API/autoscaler.
- Đã biết trước nhu cầu có thời điểm: kiểm thử tải, chuẩn bị sự kiện, diễn tập capacity.
- Cần một biện pháp khẩn cấp **đã được phê duyệt** trong quy trình incident, với thời hạn và người chịu trách nhiệm đưa hệ thống về điều khiển chuẩn.
- Cần tách tác động của probe/scheduling/Pod creation trong một bài kiểm thử kỹ thuật.

Trong production có HPA, cân nhắc điều chỉnh HPA policy trước khi scale thủ công. Một cú scale không đổi ngay điều kiện readiness, không khắc phục lỗi image và không giải quyết thiếu capacity node.

### 6.2. Chuyển từ manual sang HPA

Quy trình khuyến nghị:

1. **Xác nhận nguồn sự thật:** ai đang cập nhật `spec.replicas`, công cụ GitOps nào quản lý Deployment, có HPA/KEDA nào cùng target không?
2. **Chuẩn hóa đo lường:** Metrics API hoạt động; workloads có CPU/memory requests phù hợp; target phản ánh SLO và dữ liệu tải thực.
3. **Thiết kế giới hạn:** `minReplicas` đủ cho tính sẵn sàng, `maxReplicas` phù hợp quota/capacity, behavior và stabilization window tránh dao động.
4. **Thống nhất field ownership:** cập nhật manifest GitOps/Helm không ép replicas tĩnh, kiểm tra diff của việc gỡ field trước khi apply.
5. **Bật HPA có kiểm soát:** tạo HPA duy nhất cho target, theo dõi `AbleToScale`, `ScalingActive`, `ScalingLimited` và Deployment/Pod readiness.
6. **Quan sát và hiệu chỉnh:** đo response time, CPU, Pending, thời gian scale, lỗi 5xx và tổng chi phí; điều chỉnh policy qua source of truth.

Không diễn giải `HPA TARGETS=unknown` là yêu cầu tiếp tục scale thủ công; cần điều tra metrics/requests/adapter.

### 6.3. Tạm chuyển từ HPA sang manual trong incident

Một runbook có kiểm soát nên nêu rõ:

- Tình huống kích hoạt, người phê duyệt, thời gian hiệu lực và ngưỡng kết thúc.
- Giá trị replica mong muốn và dữ liệu chứng minh cluster có đủ CPU/RAM, quota, storage và network.
- Cách **đưa việc điều khiển replicas về một nguồn duy nhất**: ví dụ cập nhật tạm `minReplicas` và `maxReplicas` của HPA về cùng một giá trị nếu chính sách cho phép; hoặc tạm dừng/gỡ HPA theo quy trình được quản lý tập trung.
- Cách ngăn GitOps tiếp tục ghi đè: thay đổi source of truth hoặc cơ chế tạm dừng có giám sát được hỗ trợ, không sửa live mà bỏ qua repository.
- Kiểm tra Pod readiness/latency/errors sau thay đổi và kế hoạch khôi phục HPA policy ban đầu.

**Thận trọng:** Xóa HPA khỏi production có thể làm mất tự động điều chỉnh khi lưu lượng thay đổi; việc bật lại HPA với mục tiêu cũ có thể gây scale nhanh. Không coi xóa HPA là bước xử lý mặc định. Khi cần “khóa” số replica tạm thời, điều chỉnh `minReplicas=maxReplicas` qua quy trình/phê duyệt phù hợp có thể dễ kiểm soát hơn, nhưng vẫn phải giám sát năng lực phục vụ và rollback.

### 6.4. Quyền RBAC với scaling

Người vận hành có quyền xem Deployment chưa chắc có quyền scale. Với workloads namespaced, truy vấn:

```bash
kubectl -n scale-lab auth can-i get deployments
kubectl -n scale-lab auth can-i update deployments/scale
kubectl -n scale-lab auth can-i patch deployments/scale
kubectl -n scale-lab auth can-i get horizontalpodautoscalers
kubectl -n scale-lab auth can-i update horizontalpodautoscalers
```

`deployments/scale` là subresource có thể cấp quyền riêng. Một role chỉ được cập nhật `deployments/scale` không nhất thiết được sửa image hoặc tạo RoleBinding; ngược lại, quyền rộng trên Deployment có thể tác động nhiều trường hơn việc chỉ scale. Việc vận hành HPA yêu cầu cả quyền và năng lực của các controller hệ thống; đừng tự cấp quyền cluster-admin cho tài khoản người dùng chỉ để chạy thử scaling.

## 7. Lab A: mở rộng thủ công trên Deployment thử nghiệm

Bài thực hành hoạt động **không cần Metrics Server**. Giả định có cluster lab với context `kind-lab-k8s`, Docker/kind hoặc cluster tương đương, quyền tạo Namespace/Deployment và tải được image Nginx. **Thay context bằng tên cluster lab thực tế**, không sao chép lệnh vào production.

### 7.1. Xác minh context và tạo namespace

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s create namespace scale-lab
```

Nếu namespace `scale-lab` đã tồn tại, kiểm tra nguồn sở hữu và tài nguyên bên trong; không ghi đè namespace đang được dùng cho mục đích khác.

### 7.2. Tạo Deployment có requests và readiness

Lưu tệp `manual-scale-lab.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: scale-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
```

Ở đây CPU request 100m tương đương 0,1 vCPU và giúp scheduler xét tài nguyên, đồng thời làm mẫu số khi sử dụng HPA CPU utilization. Memory request 64Mi tương đương 64 mebibytes. Một node phải còn đủ allocatable cho các Pod mới; nếu không, Pod sẽ `Pending` dù Deployment đã có desired replicas mới.

Xác minh rồi tạo tài nguyên:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f manual-scale-lab.yaml
kubectl --context=kind-lab-k8s apply -f manual-scale-lab.yaml
kubectl --context=kind-lab-k8s -n scale-lab rollout status deployment/web --timeout=180s
kubectl --context=kind-lab-k8s -n scale-lab get deployment web -o wide
kubectl --context=kind-lab-k8s -n scale-lab get pods -l app=web -o wide
```

Lệnh server-side dry-run chỉ kiểm tra bằng API server và admission, không xác minh image có thể pull hoặc Pod Ready. Namespace `scale-lab` phải được tạo trước; nếu chưa có, dry-run Deployment sẽ thất bại vì namespace chưa tồn tại.

### 7.3. Scale từ 2 lên 3 với điều kiện

Trước khi thao tác, đọc số replica hiện tại:

```bash
kubectl --context=kind-lab-k8s -n scale-lab get deployment web -o yaml
```

Nếu `spec.replicas` đang là 2, chạy:

```bash
kubectl --context=kind-lab-k8s -n scale-lab \
  scale deployment/web --current-replicas=2 --replicas=3
kubectl --context=kind-lab-k8s -n scale-lab \
  rollout status deployment/web --timeout=180s
kubectl --context=kind-lab-k8s -n scale-lab \
  get deployment,replicasets,pods -l app=web -o wide
```

Mong đợi Deployment `DESIRED` là 3, ba Pod `Ready` khi cluster có đủ capacity. Nếu Pod thứ ba không Ready, dùng `describe pod`, Events và resource requests để xác định vấn đề. Đừng chỉ tăng replicas liên tục nếu Pod bị Pending vì thiếu CPU.

Quan sát `Deployment.metadata.generation` có thể tăng khi `spec.replicas` thay đổi; `observedGeneration` có thể theo sau bất đồng bộ. `resourceVersion` có thể tăng thêm khi controller ghi status mà không làm generation tăng.

### 7.4. Scale xuống có kế hoạch

Nếu cluster lab ổn định và không có HPA điều khiển target, giảm từ 3 về 2:

```bash
kubectl --context=kind-lab-k8s -n scale-lab \
  scale deployment/web --current-replicas=3 --replicas=2
kubectl --context=kind-lab-k8s -n scale-lab \
  get deployment web -o wide
kubectl --context=kind-lab-k8s -n scale-lab \
  get pods -l app=web -o wide
```

Quan sát một Pod được chọn chấm dứt và cuối cùng Deployment hội tụ về hai replica. Với ứng dụng nhận traffic thật, cần readiness/termination thích hợp và theo dõi lỗi; scale xuống không có nghĩa request đang xử lý luôn được hoàn tất.

### 7.5. Nếu thao tác bị từ chối

- `Forbidden`: dùng `kubectl auth can-i update deployments/scale -n scale-lab`, kiểm tra RBAC.
- `--current-replicas` không khớp: GET lại Deployment, xác định người/controller vừa sửa replicas.
- `resourceVersion` conflict: đọc lại đối tượng, tính lại ý định thay đổi; không retry mù quáng.
- Desired đã thành 3 nhưng Ready vẫn 2: kiểm tra Pod Pending, node pressure, image pull và probe; đây là **vấn đề hội tụ**, không nhất thiết là xung đột HPA.

## 8. Lab B (tùy chọn): quan sát HPA điều khiển số replica

Chỉ thực hiện phần này nếu cluster hỗ trợ `autoscaling/v2` và có Metrics API CPU hoạt động. Việc **tạo HPA** có thể làm số replica thay đổi; thực hiện trên namespace lab đã kiểm tra. Nếu cluster kind không cài Metrics Server, có thể **đọc cấu hình để học** và bỏ qua thao tác apply HPA; không cần cài thêm addon để hoàn thành mục tiêu chính.

### 8.1. Kiểm tra điều kiện tiền đề

```bash
kubectl --context=kind-lab-k8s get apiservice v1beta1.metrics.k8s.io
kubectl --context=kind-lab-k8s -n scale-lab top pods
kubectl --context=kind-lab-k8s -n scale-lab get deployment web -o yaml
```

Nếu `kubectl top` không trả dữ liệu hoặc APIService không tồn tại/không sẵn sàng, hãy dừng lab HPA CPU ở đây. Chỉ vì Metrics API chưa sẵn sàng **không có nghĩa** Deployment lab không hoạt động.

### 8.2. Lưu HPA manifest

Lưu tệp `web-hpa-lab.yaml` với nội dung HPA v2 ở mục 4.4. Trong ví dụ cụ thể này, Deployment `web` đã có `resources.requests.cpu` nên HPA có cơ sở tính CPU utilization khi metrics có sẵn.

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f web-hpa-lab.yaml
kubectl --context=kind-lab-k8s apply -f web-hpa-lab.yaml
kubectl --context=kind-lab-k8s -n scale-lab get hpa web-hpa
kubectl --context=kind-lab-k8s -n scale-lab describe hpa web-hpa
```

Hãy chú ý `TARGETS`, `MINPODS`, `MAXPODS`, `REPLICAS`, `Conditions` và Events. HPA có thể đợi đủ metrics trong vài chu kỳ trước khi điều chỉnh; không đặt kỳ vọng “sau đúng 15 giây sẽ scale lên”.

Nếu HPA có `TARGETS: <unknown>/60%`, kiểm tra Metrics API, CPU requests, lỗi adapter và thông báo tại `describe hpa` trước khi kết luận HPA bị lỗi logic.

### 8.3. Quan sát tương tác khi sửa replicas thủ công

Chỉ khi HPA đã có metrics và active, trong cluster lab:

```bash
kubectl --context=kind-lab-k8s -n scale-lab scale deployment/web --replicas=4
kubectl --context=kind-lab-k8s -n scale-lab get hpa web-hpa
kubectl --context=kind-lab-k8s -n scale-lab get deployment web -o wide
kubectl --context=kind-lab-k8s -n scale-lab describe hpa web-hpa
```

Đợi qua một số chu kỳ reconcile rồi kiểm tra lại. Nếu HPA tính mục tiêu khác 4, nó **có thể thay đổi replicas** theo metrics và chính sách stabilization/behavior; không có bảo đảm kết quả cuối cùng là 2 hay một số cố định, bởi nó phụ thuộc CPU tải thực, min/max và thuật toán.

**Phân biệt điều đang quan sát:** scale thủ công là một sự kiện ghi `/scale`; HPA reconcile là một sự kiện ghi khác. Không có HTTP conflict vẫn có thể tồn tại tranh chấp về **ý định điều khiển**. Để khắc phục trong hệ thống thực, quản lý HPA và Deployment manifest tại source of truth như mục 6.

### 8.4. Tệp Deployment có `replicas: 2` được áp dụng lại sẽ ra sao?

Tệp `manual-scale-lab.yaml` cố tình có `spec.replicas: 2` để minh họa manual scaling. Khi HPA đã active, **không tiếp tục apply tệp này theo chu kỳ** rồi kỳ vọng HPA sở hữu replicas ổn định. Tùy phương thức apply và managedFields, có thể phát sinh thay đổi mong muốn về 2 hoặc xung đột quyền quản lý trường.

Trong GitOps thực tế, chuẩn hóa manifest theo một chủ sở hữu cho `replicas`, đánh giá tác động của việc bỏ field và giám sát lần chuyển đổi đầu tiên. Bài lab không triển khai pipeline GitOps nên chỉ giải thích cơ chế, không giả lập một controller GitOps bằng vòng lặp lệnh.

### 8.5. Dọn dẹp an toàn

Khi đã xong các lab, kiểm tra context và namespace `scale-lab` **chỉ chứa dữ liệu thử nghiệm do bạn tạo**:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n scale-lab get deployment,hpa,pods
kubectl --context=kind-lab-k8s delete namespace scale-lab
```

Xóa namespace sẽ xóa **tất cả resource namespaced** bên trong. Nếu namespace dùng chung, đừng xóa cả namespace; chỉ xóa Deployment/HPA thử nghiệm sau khi xác minh đúng owner và yêu cầu dọn dẹp. Không xóa cluster kind của người khác chỉ vì cần kết thúc lab.

## 9. Chẩn đoán autoscaling không hoạt động hoặc “giành” replicas

| Triệu chứng | Bằng chứng kiểm tra | Giả thuyết và hành động |
| --- | --- | --- |
| `kubectl scale` thành công nhưng replicas quay về số cũ | `kubectl get hpa`, `describe hpa`, GitOps history, audit log | HPA/GitOps đang điều khiển replicas; thống nhất nguồn sự thật |
| Deployment không giữ số của ReplicaSet vừa scale trực tiếp | `get deploy,rs -o yaml`, ownerReferences | Deployment controller reconcile; scale Deployment thay vì RS con |
| HPA hiển thị `<unknown>` ở CPU TARGETS | `kubectl top pods`, `get apiservice`, `describe hpa` | Thiếu Metrics API, requests CPU hoặc lỗi thu metrics |
| HPA `ScalingActive=False` | `status.conditions` và Events | Không tính được metric phù hợp; xem lý do cụ thể và metric adapter |
| HPA `ScalingLimited=True` | `minReplicas`, `maxReplicas` và conditions | Thuật toán đang muốn vượt min/max hoặc bị giới hạn; cân nhắc capacity và policy |
| HPA không scale xuống ngay dù CPU đã giảm | `behavior.scaleDown`, Events, metric history | Stabilization window/metrics và tolerance chống dao động; tránh vội cho là lỗi |
| Desired replicas tăng nhưng Pod vẫn `Pending` | `describe pod`, node allocatable/taints/quota | Scheduler thiếu capacity, node autoscaler hoặc quota chưa đáp ứng |
| HPA tăng replica nhưng latency vẫn cao | Request rate, concurrency, saturation, readiness, downstream | Bottleneck không nằm ở số Pod hoặc Pod mới chưa Ready |
| Có nhiều HPA/KEDA cùng nhắm một Deployment | `get hpa -o yaml`, targetRef, ownerReferences và manager | Loại bỏ nguồn điều khiển trùng theo runbook |
| HPA tính CPU “bất thường” sau đổi requests | `resources.requests.cpu`, VPA và CPU usage | Mẫu số CPU utilization thay đổi; phối hợp policy VPA/HPA |
| Replica dao động mạnh sau mỗi lần sync | Audit log, GitOps sync, `managedFields` | Có nhiều writer trên `spec.replicas`; phân định ownership |
| HPA hoặc người vận hành bị `403 Forbidden` | `kubectl auth can-i` đúng resource/subresource | Kiểm tra quyền RBAC hợp lệ, không cấp cluster-admin tùy tiện |
| Scale down tạo 5xx trong lúc Pod kết thúc | Readiness, EndpointSlice, preStop, grace period, load balancer | Điều chỉnh graceful shutdown, readiness và strategy theo quan sát |

### 9.1. Chuỗi kiểm tra khi HPA không điều chỉnh replicas

Dùng đúng context/namespace, thay tên theo workload thực tế:

```bash
kubectl -n scale-lab get hpa
kubectl -n scale-lab describe hpa web-hpa
kubectl -n scale-lab get deployment web -o yaml
kubectl -n scale-lab get pods -l app=web -o wide
kubectl -n scale-lab top pods
kubectl -n scale-lab get events --sort-by=.metadata.creationTimestamp
```

Sau đó đặt câu hỏi theo thứ tự:

1. Có HPA nào tham chiếu đúng `scaleTargetRef` tới Deployment đang xét không?
2. HPA có lấy được metrics hay bị `unknown` / `ScalingActive=False`?
3. CPU/memory requests và cấu hình metric target có hợp lệ không?
4. HPA đang bị min/max hoặc behavior giữ lại không?
5. Replica đã được HPA tăng nhưng scheduler/kubelet chưa tạo đủ Pod Ready không?
6. Audit log/GitOps sync có cho thấy tác nhân khác ghi lại `replicas` sau HPA không?

Đừng khắc phục bằng cách xóa Pod ngẫu nhiên. Nếu nguồn vấn đề là metrics hoặc field ownership, ReplicaSet sẽ tiếp tục reconcile theo giá trị sai và vấn đề vẫn lặp lại.

## 10. Thiết kế autoscaling phù hợp với vận hành an toàn

### 10.1. Capacity planning

HPA scale **số Pod**, không trực tiếp làm node có thêm CPU/RAM. Trước khi chọn `maxReplicas`, tính xấp xỉ nhu cầu:

```text
CPU requested at max = maxReplicas × CPU request mỗi Pod
Memory requested at max = maxReplicas × Memory request mỗi Pod
```

Nếu Deployment có mỗi Pod request `100m CPU` và `64Mi memory`, `maxReplicas=5` tương ứng ít nhất **500m CPU** và **320Mi memory** requests riêng cho năm Pod ứng dụng (chưa tính kube-system, overhead, daemonset, surge của rolling update và Pod sidecar nếu có). Để hạ tầng chịu được sự cố node hoặc rolling update, thường phải dự trữ thêm capacity ngoài con số tối thiểu này.

### 10.2. Readiness, rollout và thời gian hội tụ

HPA có thể tăng desired từ 2 lên 5 nhanh hơn khả năng Pod mới Ready. Deployment rollout và Service EndpointSlice còn có độ trễ điều khiển. Theo dõi đồng thời:

- `spec.replicas`, `readyReplicas`, `availableReplicas`, `updatedReplicas`.
- Pod `Pending`, image pull, readiness probe, node pressure và request/limit.
- Ứng dụng: request rate, latency, 5xx, queue length, CPU/memory saturation.
- HPA conditions và lần scale gần nhất; tránh nhầm thời gian stabilization với lỗi.
- Chi phí: replica tăng kéo theo yêu cầu compute và có thể node autoscaler tăng chi phí hạ tầng.

**PodDisruptionBudget không biến scale down thành giao dịch không gián đoạn**; cần kết hợp readiness, graceful shutdown, routing và chiến lược capacity.

### 10.3. HPA và GitOps cần quyền sở hữu rõ ràng

Thiết kế nên ghi thành hợp đồng vận hành:

| Nội dung | Chủ thể đề xuất |
| --- | --- |
| Image, environment, Pod template, probes, resources | GitOps/Deployment manifest |
| `minReplicas`, `maxReplicas`, metrics và behavior | HPA manifest do đội vận hành quản lý |
| Số replica động khi HPA hoạt động | HPA/controller phụ trách |
| Quyền can thiệp khẩn cấp | Runbook được duyệt, có thời gian kết thúc và audit |
| Node capacity | Hạ tầng/node autoscaler và đội nền tảng |
| Theo dõi trạng thái | Metrics/alerts/dashboard kết hợp status Kubernetes |

Một thiết kế như vậy giúp xác định đúng nơi sửa khi gặp thay đổi: muốn dự phòng nhiều replica hơn, cập nhật `minReplicas` qua nguồn sự thật; muốn giảm lỗi do cold start, sửa readiness/startup và performance; muốn giải quyết Pending vì thiếu node, kiểm tra node autoscaler và quota.

## 11. Bài tập tự kiểm tra

### Bài 1 — Phân biệt desired và available

Deployment có `spec.replicas=5`, `status.replicas=5` nhưng `readyReplicas=2` và `availableReplicas=2`. Có thể khẳng định autoscaling đã giúp dịch vụ tăng năng lực lên gấp 2,5 lần không? Hãy nêu tối thiểu bốn bằng chứng cần kiểm tra trước khi quyết định tăng `maxReplicas`.

### Bài 2 — Tranh chấp ý định không có lỗi 409

Một GitOps pipeline cứ vài phút áp dụng `replicas: 2`, trong khi HPA với CPU target khuyến nghị năm replica. Hệ thống không có `409`, nhưng liên tục dao động 2 ↔ 5. Hãy chỉ ra hai nguồn sự thật, phân tích hậu quả tới readiness và đề xuất kế hoạch chuyển đổi manifest mà không làm mất capacity bất ngờ.

### Bài 3 — Tính scale theo CPU

HPA có `currentReplicas=4`, CPU utilization hiện tại 75%, target 50%, `minReplicas=2` và `maxReplicas=5`. Theo công thức đơn giản, desired replicas sơ bộ là bao nhiêu và sau giới hạn còn tối đa bao nhiêu? Vì sao kết quả thực có thể khác phép tính tức thời?

### Bài 4 — Đánh giá các loại autoscaler

Một nhóm tăng `maxReplicas` lên 20, nhưng node pool chỉ đủ tài nguyên cho sáu Pod. Nên xem HPA, scheduler, node autoscaler, resource quota hay VPA trước? Hãy mô tả vai trò của mỗi thành phần và chứng minh vì sao một lệnh scale thành công không bảo đảm traffic được phục vụ.

### Bài 5 — Can thiệp khẩn cấp

Workload production đang bị quá tải, HPA ở `maxReplicas=6` và tất cả sáu Pod đều Ready. Người trực đề nghị chạy `kubectl scale --replicas=12`. Lập runbook ngắn: phải xác minh những gì, thay đổi nguồn cấu hình nào, xử lý HPA thế nào, giám sát điều kiện gì và khi nào hoàn nguyên?

### Bài 6 — RBAC và field ownership

Một tài khoản được phép `get deployments` nhưng không được `update deployments/scale`. Tài khoản có thể xem số replica không? Có scale được không? Khi thêm quyền `update deployments/scale`, tài khoản đó có tự động được quyền sửa image hoặc Secret không? Nếu Server-Side Apply báo ownership conflict, tại sao tăng quyền RBAC chưa chắc giải quyết được?

## 12. Ghi nhớ trọng tâm

- **Scale Deployment**, không scale ReplicaSet con của Deployment để giữ một số replica lâu dài.
- **`spec.replicas` là mục tiêu, `readyReplicas`/`availableReplicas` là trạng thái đạt được.** Scheduler, node, probes và application health quyết định năng lực thực.
- **`kubectl scale` có thể bị HPA/GitOps thay lại**; đây thường là tranh chấp ý định điều khiển, không nhất thiết HTTP conflict.
- **HPA điều chỉnh số replica qua `/scale` theo metrics.** CPU target cần requests phù hợp và Metrics API hoạt động.
- **Chỉ một nguồn điều khiển số replica động.** Quản lý HPA policy tại source of truth và tránh manifest GitOps ép `spec.replicas` tĩnh.
- **Chuyển đổi manual↔auto cần runbook.** Xác minh ownership, metrics, min/max, capacity, RBAC, readiness, audit và rollback.
- **Autoscaling không tự sửa tất cả bottleneck.** Pod Pending, image pull, storage, networking, downstream và lỗi readiness cần chẩn đoán theo nguyên nhân.

### Tài liệu tham khảo

- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — ReplicaSet](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/)
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)
- [Kubernetes — HorizontalPodAutoscaler API v2](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/horizontal-pod-autoscaler-v2/)
- [Kubernetes — Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/)
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/)
- [Kubernetes — Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [kubectl scale](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_scale/)
- [kubectl autoscale](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_autoscale/)
