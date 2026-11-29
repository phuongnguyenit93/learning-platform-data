# VerticalPodAutoscaler và yêu cầu cài đặt cùng cách áp dụng khuyến nghị

Một Deployment chạy hai replica của ứng dụng Java. Ban đầu nhóm phát triển khai báo mỗi container cần `cpu: 100m` và `memory: 128Mi`. Khi tải tăng, heap, direct buffers và các thư viện native khiến container có nguy cơ `OOMKilled`; ở một môi trường khác, ứng dụng chỉ dùng rất ít CPU nhưng request tới `1000m`, làm scheduler khó đặt Pod và lãng phí năng lực cluster. Có nên tự động tăng số replica? Hay phải điều chỉnh **tài nguyên của từng Pod/container**?

Hai bài toán không giống nhau. **Horizontal Pod Autoscaler (HPA)** chủ yếu thay đổi **số replica**. **Vertical Pod Autoscaler (VPA)** phân tích việc sử dụng tài nguyên và đề xuất, hoặc trong các chế độ được hỗ trợ có thể áp dụng, **CPU/memory requests** cho các container của workload. VPA không phải tính năng “cứ tạo YAML là Kubernetes tự biết kích thước Pod”: cần **các thành phần VPA được cài đặt**, nguồn metrics/historical usage, quyền Kubernetes API, admission integration và một chiến lược thay đổi Pod an toàn.

Trong bài này, tên đối tượng là **VerticalPodAutoscaler**, thuộc API group `autoscaling.k8s.io`, không phải `HorizontalPodAutoscaler` của API `autoscaling/v2`. Một VPA có thể được cấu hình để **chỉ quan sát và xuất khuyến nghị** trước khi cho phép updater can thiệp. Đây thường là điểm khởi đầu phù hợp khi đưa VPA vào môi trường Kubernetes chưa hiểu đầy đủ tải và độ nhạy downtime của ứng dụng.

Bài thuộc chương **Tự động mở rộng** của mô-đun Kubernetes, liên hệ kiến thức về Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling. Mục tiêu là nắm cơ chế trạng thái mong muốn, triển khai/cập nhật/giám sát workload an toàn và khắc phục sự cố dựa trên bằng chứng thay vì tăng requests hoặc xóa Pod tùy ý.

Sau khi học, bạn có thể:

- Phân biệt thay đổi **số Pod** qua HPA với thay đổi **CPU/memory requests của container** qua VPA.
- Liệt kê điều kiện cài đặt: VPA **CRDs**, recommender, updater, admission controller, metrics source, RBAC, TLS/webhook và khả năng tương thích phiên bản.
- Giải thích vai trò của `spec.targetRef`, `updatePolicy.updateMode` và `resourcePolicy.containerPolicies`.
- Đọc khuyến nghị `target`, `lowerBound`, `upperBound`, `uncappedTarget` và xác định giới hạn của dữ liệu đo.
- Phân biệt chế độ `Off`, `Initial`, `Recreate`, `Auto` và `InPlaceOrRecreate` khi implementation/version có hỗ trợ.
- Giải thích vì sao **khuyến nghị không tự đồng nghĩa tài nguyên đang chạy đã được đổi**, đặc biệt với Pod cũ.
- Hiểu tác động tới rolling update, PodDisruptionBudget, QoS, LimitRange, ResourceQuota, scheduling, Cluster Autoscaler, JVM memory và HPA.
- Thực hành VPA chế độ `Off` trên Deployment dùng dữ liệu giả, sau đó quan sát khuyến nghị và tùy chọn thử `Initial` khi được phép.
- Xây dựng quy trình production có giám sát, rollout, rollback và giới hạn an toàn.

## 1. Cần mở rộng cái gì: số replica hay kích thước Pod?

Trước khi chọn autoscaler, hãy hỏi **nút thắt nằm ở thông lượng, độ trễ, hay CPU/memory của một instance**.

| Công cụ | Điều chỉnh chính | Phù hợp khi | Không tự giải quyết |
| --- | --- | --- | --- |
| **HPA** | Số replica của workload (thường Deployment/StatefulSet) | Request rate tăng, service có thể chạy nhiều replica, có metrics phù hợp | Chọn memory/CPU request tối ưu cho từng container |
| **VPA** | Khuyến nghị và có thể cập nhật CPU/memory requests của container | Workload bị under-request/over-request, mức tiêu thụ thay đổi theo thời gian, cần rightsizing | Tăng throughput tuyến tính nếu app không scale theo tài nguyên; tự sửa lỗi memory leak |
| **Cluster Autoscaler hoặc node autoscaler tương đương** | Số/lớp node cung cấp capacity | Scheduler không đủ node capacity cho Pod hợp lệ | Tự xác định memory request phù hợp với ứng dụng |
| **Giải pháp event-driven như KEDA** | Thường mở rộng replicas theo sự kiện/external metrics | Queue backlog, stream hoặc trigger ứng dụng | Quyết định sizing CPU/memory nếu không phối hợp công cụ khác |

### 1.1. Ví dụ ba giới hạn khác nhau

~~~text
Tình huống A: mỗi Pod ổn, request HTTP tăng gấp 4
  → cân nhắc HPA để tăng replicas nếu app stateless/scale-out.

Tình huống B: Pod bị memory pressure khi tải không đổi,
              nhưng request=64Mi còn quan sát sử dụng 300Mi
  → VPA có thể khuyến nghị memory request phù hợp hơn;
    vẫn phải điều tra memory limit, OOM và tính chất workload.

Tình huống C: VPA khuyến nghị memory request 2Gi
              nhưng node chỉ còn 500Mi allocatable
  → scheduler có thể để Pod Pending;
    cần node capacity/node autoscaling hoặc điều chỉnh giới hạn.
~~~

**VPA không cung cấp CPU hay RAM vật lý.** Nó giúp khai báo yêu cầu tài nguyên tốt hơn để scheduler và các thành phần khác quyết định chính xác hơn. Nếu node thiếu năng lực hoặc JVM memory leak, VPA không “tự chữa” hai vấn đề ấy.

### 1.2. Requests và limits là hai điều khác nhau

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 256Mi
  limits:
    cpu: 500m
    memory: 512Mi
~~~

- `requests.cpu: 100m`: lượng CPU được scheduler dùng cho quyết định placement và dùng cho các cơ chế resource accounting/QoS; không phải lượng CPU container bắt buộc tiêu thụ.
- `requests.memory: 256Mi`: phần memory mà scheduler tính khi đặt Pod; container vẫn có thể dùng nhiều hơn request nếu limit/node cho phép.
- `limits.cpu: 500m`: giới hạn CPU execution tùy cgroup/runtime, có thể gây throttling.
- `limits.memory: 512Mi`: memory limit; có thể dẫn đến OOM kill nếu usage vượt mức theo cgroup.

**Khuyến nghị tăng memory request không tự bảo đảm hết `OOMKilled` khi memory limit vẫn thấp hơn nhu cầu**, và VPA không thể tạo thêm RAM nếu node không đủ. Khi dùng chế độ tự áp dụng, cần biết VPA sẽ chỉ đổi requests hay đổi cả limits theo policy/version.

### 1.3. Một request không phải biểu đồ tiêu thụ

CPU `100m` nghĩa là **0,1 CPU core** về đơn vị request; `1000m` tương đương 1 core. Memory `256Mi` nghĩa là 256 mebibytes theo đơn vị Kubernetes. Việc app có lúc dùng 2 cores trong burst không có nghĩa tất cả Pod phải request 2 cores; phải xét latency, burst duration, fairness, SLO và contention.

VPA sử dụng **dữ liệu usage theo thời gian** và cơ chế khuyến nghị của recommender, không chỉ lấy giá trị tức thời của `kubectl top` rồi đặt làm request.

## 2. VPA là gì trong kiến trúc Kubernetes?

VPA thường được phân phối như một **tập thành phần bổ sung** cho cluster. Trên nhiều cluster, nó **không được cài sẵn** mặc dù Kubernetes có sẵn API HPA. Resource `VerticalPodAutoscaler` là **Custom Resource** chỉ hoạt động khi CRD liên quan đã được cài, các controller VPA đang hoạt động và permission/admission tương ứng được cấu hình.

~~~mermaid
flowchart TB
    HIST["Usage samples:<br/>metrics pipeline / history"] --> REC["VPA Recommender"]
    API["Kubernetes API:<br/>Pods/Controllers/VPA objects"] --> REC
    REC -->|"ghi status.recommendation"| VPA["VerticalPodAutoscaler CR"]
    VPA --> UP["VPA Updater<br/>đánh giá Pod đang chạy"]
    UP -->|"Eviction/Pod replacement<br/>nếu update mode cho phép"| POD["Pod workload hiện hành"]
    VPA --> ADM["VPA Admission Controller"]
    NEW["Pod mới được tạo"] --> ADM
    ADM -->|"điều chỉnh resources tại admission<br/>nếu mode/policy cho phép"| NEW2["Pod được chấp nhận với requests mới"]
    NEW2 --> SCH["Scheduler"]
    SCH --> RUN["Node có capacity"]
    POD -.->|"ReplicaSet/StatefulSet tạo Pod mới"| NEW
~~~

Sơ đồ mô tả mô hình **VPA có recommender, updater và admission controller** phổ biến. Việc cập nhật *in-place* trên những phiên bản có hỗ trợ thay đổi đường tác động của updater; không phải lúc nào cũng đi qua eviction. Vị trí lưu lịch sử usage và chi tiết cập nhật do version/implementation quyết định.

### 2.1. Ba thành phần chính

| Thành phần | Nhiệm vụ | Nếu thiếu/lỗi |
| --- | --- | --- |
| **Recommender** | Thu thập/phân tích usage của Pod/container mục tiêu; tính và ghi `status.recommendation` trên VPA | Không có hoặc khuyến nghị cũ/thiếu; updater không có dữ liệu mới đáng tin |
| **Updater** | Đánh giá Pod đang chạy và chính sách update; trong chế độ hỗ trợ có thể kích hoạt eviction/recreate hoặc resize | Pod cũ có thể tiếp tục chạy với resources cũ |
| **Admission Controller** | Tham gia quá trình admission Pod mới và điều chỉnh resources theo khuyến nghị/policy khi phù hợp | Pod tạo mới có thể không nhận requests đề xuất; không nên kỳ vọng tự động mutate |

**Không nhầm “admission controller” với bộ lập lịch.** Admission có thể thay đổi trường resources **trước khi Pod được lưu/đưa vào scheduler**; scheduler sau đó đánh giá tài nguyên mới để chọn node. Admission controller không tự chọn node hay đảm bảo capacity.

### 2.2. CRD và controller là các điều kiện độc lập

~~~text
Chỉ có CRD:
  kubectl apply VerticalPodAutoscaler → API server có thể nhận object
  Nhưng không có recommender → status.recommendation không được tạo.
  Không có admission/updater → workload không được tự thay requests.

Chỉ có Pod recommender/updater nhưng thiếu CRD:
  Không thể tạo tài nguyên VPA hợp lệ qua API.

Có đủ CRD và components nhưng thiếu metrics/RBAC/TLS:
  Có thể có object VPA nhưng recommendation/mutation/update không hoạt động.
~~~

Điều này tương tự Ingress/Gateway API: object khai báo **ý định**, nhưng cần controller/dataplane hoặc integration thực tế để điều khiển hệ thống.

### 2.3. VPA API và target workload

Ví dụ VPA cấu trúc cơ bản:

~~~yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: payments-vpa
  namespace: payments
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: payments-api
  updatePolicy:
    updateMode: "Off"
~~~

Đây là manifest **minh họa**, không dùng để apply trong production khi chưa kiểm tra target thật. `spec.targetRef` phải trỏ tới workload có thể được recommender xác định theo API version/kind/name và namespace. Một target không tồn tại hoặc controller không hỗ trợ có thể khiến VPA không có Pod để phân tích.

`updateMode: "Off"` có ý nghĩa **quan sát và cung cấp khuyến nghị, không chủ động áp resource sizing vào Pod**. Đây là chế độ được khuyến nghị để bắt đầu thử nghiệm VPA vì không gây eviction/resize bởi VPA.

## 3. Điều kiện cài đặt: không chỉ một lệnh kubectl apply

### 3.1. Yêu cầu về quyền và hạ tầng

Trước khi cài VPA trên cluster, đội platform nên xác minh:

1. **Phiên bản Kubernetes** và **phiên bản VPA** được implementation/nhà cung cấp hỗ trợ.
2. Bộ **CRD** `verticalpodautoscalers.autoscaling.k8s.io` và các API liên quan đã có hoặc có kế hoạch cài.
3. **Recommender, updater, admission controller** đã được cài và đang Ready, cùng cơ chế cập nhật/rollback phiên bản.
4. **Metrics source/history** mà recommender sử dụng có dữ liệu cho workload (ví dụ metrics-server và/hoặc integration lịch sử theo deployment cụ thể).
5. **RBAC** đủ để các thành phần đọc Pod/workload/metrics, ghi VPA status và thực hiện eviction/mutation khi cần.
6. **Mutating admission webhook**, Service, TLS certificate, trust/CA bundle và `failurePolicy` được cấu hình đúng.
7. **ResourceQuota, LimitRange, Pod Security Admission** và policies của tổ chức không mâu thuẫn với resources VPA định áp.
8. **Node capacity**, scheduler, PodDisruptionBudget và autoscaling khác đủ bảo đảm thay đổi không phá availability.
9. Monitoring, logs, metrics pipeline, audit trail, SLO và runbook phục hồi sẵn sàng.
10. Tính năng bổ sung như **in-place Pod resize** chỉ được sử dụng nếu *cả* Kubernetes và VPA/controller/runtime hỗ trợ đúng tổ hợp phiên bản.

**Không cài VPA bằng script/Helm chart lấy ngẫu nhiên từ Internet vào cluster dùng chung.** Dùng bản phát hành được pin version, chart/manifests đã được đội nền tảng review, CRD migration plan và quyền theo nguyên tắc tối thiểu.

### 3.2. Kiểm tra CRD/API có sẵn

Các lệnh **chỉ đọc**:

~~~bash
kubectl config current-context
kubectl api-resources --api-group=autoscaling.k8s.io
kubectl get crd verticalpodautoscalers.autoscaling.k8s.io
kubectl get verticalpodautoscalers.autoscaling.k8s.io -A
~~~

Diễn giải:

- Nếu server báo **không có resource type** hoặc CRD `NotFound`, VPA CRD có thể chưa được cài, hoặc discovery/API có vấn đề.
- Nếu báo **Forbidden**, có thể VPA đã có nhưng principal hiện tại thiếu quyền đọc; không kết luận CRD vắng mặt.
- Nếu CRD tồn tại, **chưa chứng minh recommender/updater/admission controller đã hoạt động**.
- Nếu `No resources found` khi lệnh list VPA thành công, API có nhưng chưa có VPA objects trong phạm vi đọc được.

Lệnh `-A` (all namespaces) cần RBAC cluster-wide. Nếu không có quyền, chỉ kiểm tra namespace được cấp:

~~~bash
kubectl -n TEN_NAMESPACE get verticalpodautoscalers.autoscaling.k8s.io
~~~

### 3.3. Đọc served versions trước khi dùng apiVersion

~~~bash
kubectl get crd verticalpodautoscalers.autoscaling.k8s.io -o yaml
kubectl explain verticalpodautoscaler.spec --api-version=autoscaling.k8s.io/v1
kubectl explain verticalpodautoscaler.status --api-version=autoscaling.k8s.io/v1
~~~

VPA API version phổ biến là `autoscaling.k8s.io/v1`, nhưng **served versions và schema chính xác phụ thuộc CRD đã được cài**. Trước khi dùng update mode hoặc field mới, xem `spec.versions[].served` và `kubectl explain` trên cluster thực.

Nếu `kubectl explain` không hoạt động do CRD/discovery hoặc RBAC, dùng tài liệu version cài đặt và nhờ đội platform xác nhận. **Không tự thay bằng apiVersion khác theo cảm tính**.

### 3.4. Kiểm tra components đang chạy

Không có một namespace chuẩn bắt buộc cho mọi cách cài VPA. Tùy cluster, components có thể nằm ở `kube-system` hoặc namespace platform khác.

~~~bash
kubectl -n TEN_VPA_SYSTEM_NAMESPACE get deployments
kubectl -n TEN_VPA_SYSTEM_NAMESPACE get pods -o wide
kubectl -n TEN_VPA_SYSTEM_NAMESPACE get services
~~~

Xác nhận tên thực tế của recommender, updater và admission controller theo installation manifests của đội platform. Tránh tự giả định tên Deployment là `vpa-recommender` hoặc namespace mặc định là `kube-system` cho mọi cluster.

Một số cluster dùng addon/managed implementation. Nếu chỉ có recommender được triển khai, **chế độ Off có thể vẫn cho recommendations**, nhưng các chế độ cập nhật tự động có thể không thực thi.

### 3.5. Metrics-server có bắt buộc không?

VPA recommender **cần dữ liệu sử dụng tài nguyên**. Trong nhiều triển khai tiêu chuẩn, pipeline usage lấy từ Kubernetes resource metrics/metrics-server và cơ chế lưu lịch sử được cài theo VPA; một số hệ thống dùng adapter/history provider khác. Không nên tuyên bố “cứ cài metrics-server là đủ” hoặc “metrics-server là phụ thuộc duy nhất trong mọi kiến trúc”.

Lệnh kiểm tra thường hữu ích:

~~~bash
kubectl top pods -n TEN_NAMESPACE
kubectl top nodes
~~~

Nếu `kubectl top` thất bại, cần điều tra resource metrics pipeline. Nhưng `kubectl top` thành công **cũng không chứng minh recommender có đủ history** hoặc quyền để ghi VPA status. Đọc logs và conditions của VPA/recommender khi thiếu recommendation.

### 3.6. Admission webhook, TLS và failurePolicy

Admission controller muốn điều chỉnh Pod mới phải có **webhook** tương ứng được API server gọi qua HTTPS. Đội platform phải quản lý:

- MutatingWebhookConfiguration đúng target/resource rules.
- Service endpoint reachable và Pod controller Ready.
- TLS server certificate, SAN phù hợp, CA bundle và rotation.
- RBAC cho controller đọc VPA/recommendation và đối tượng liên quan.
- Timeouts, `failurePolicy` và chính sách an toàn khi webhook không reachable.

**`failurePolicy: Fail`** có thể khiến Pod creation bị chặn khi webhook lỗi; **`Ignore`** có thể cho phép Pod tạo nhưng không được VPA mutate. Quyết định này là **trade-off availability vs guarantee of mutation**, cần phù hợp yêu cầu cluster, không tự sửa trên production để qua lab.

## 4. Chu trình recommendation → admission → cập nhật Pod

~~~mermaid
sequenceDiagram
    participant U as Usage metrics
    participant R as Recommender
    participant V as VPA object
    participant UP as Updater
    participant D as Deployment/ReplicaSet
    participant A as Admission webhook
    participant S as Scheduler
    U->>R: CPU/memory samples + history
    R->>V: Update status.recommendation
    Note over V: updateMode Off chỉ đọc khuyến nghị
    V-->>UP: VPA spec + recommendations
    UP-->>D: Nếu mode cho phép: xem xét thay Pod/resize
    D->>A: Tạo Pod mới khi cần
    A->>A: Chọn requests theo VPA policy nếu hợp lệ
    A->>S: Pod được chấp nhận vào API
    S->>S: Kiểm tra node allocatable và ràng buộc khác
~~~

**Không hiểu mũi tên “Updater → Deployment” là updater trực tiếp sửa Deployment template.** Trong mô hình recreate thường gặp, updater xử lý **Pod hiện tại** (ví dụ eviction) và controller workload như Deployment/ReplicaSet/StatefulSet tạo Pod thay thế. Admission controller có thể mutate **Pod mới** lúc tạo. Deployment template có thể vẫn ghi requests cũ, gây khác biệt giữa desired template và live Pod resources.

### 4.1. VPA recommendation không tự chỉnh Deployment manifest

Ví dụ:

~~~yaml
# Deployment template gốc
resources:
  requests:
    cpu: 100m
    memory: 128Mi
~~~

VPA có thể khuyến nghị:

~~~yaml
# Ví dụ trích status VPA — dữ liệu MINH HỌA, không phải output thật
status:
  recommendation:
    containerRecommendations:
      - containerName: app
        target:
          cpu: 250m
          memory: 384Mi
~~~

Sau admission mutation, một **Pod mới** có thể có requests 250m/384Mi trong khi **Deployment.spec.template** vẫn giữ 100m/128Mi. Đây không nhất thiết là lỗi drift ngẫu nhiên; có thể là cách VPA điều chỉnh Pod.

Nhưng có ảnh hưởng GitOps, audit và capacity planning: cần so:

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
kubectl -n TEN_NAMESPACE get verticalpodautoscaler TEN_VPA -o yaml
~~~

Không tự sửa Deployment template để “khớp Pod” nếu đó là tài nguyên được GitOps quản lý, chưa biết chủ sở hữu recommendation và policy của đội platform.

### 4.2. Recommendation là một vòng điều khiển, không phải thao tác một lần

Khi usage thay đổi, recommender có thể cập nhật recommendation. Admission và updater hoạt động theo policy/mode nên **không phải mọi thay đổi target đều gây Pod restart ngay**. Thực thi còn có thresholds, confidence, eviction budgets, PDB và khoảng thời gian quan sát tùy release.

Do đó phải phân biệt:

1. VPA object tồn tại.
2. Recommendation được cung cấp.
3. Admission/updater thực sự được phép hành động.
4. Requests của Pod hiện hành thay đổi.
5. Pod được scheduler đặt và ứng dụng đáp ứng SLO.

Mỗi bước cần **bằng chứng riêng**.

## 5. Một VPA manifest đầy đủ để chỉ thu thập khuyến nghị

Đây là mẫu học thuật cho Deployment có container tên `app` trong cùng namespace.

~~~yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: example-vpa
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: example-app
  updatePolicy:
    updateMode: "Off"
  resourcePolicy:
    containerPolicies:
      - containerName: app
        minAllowed:
          cpu: 25m
          memory: 64Mi
        maxAllowed:
          cpu: 1000m
          memory: 1Gi
        controlledResources:
          - cpu
          - memory
        controlledValues: RequestsOnly
~~~

**Giải thích field:**

| Field | Ý nghĩa |
| --- | --- |
| `apiVersion: autoscaling.k8s.io/v1` | VPA Custom Resource API phổ biến; phải có served CRD |
| `spec.targetRef` | Workload/scale target cần phân tích theo kind/name/API |
| `updatePolicy.updateMode: "Off"` | Chỉ khuyến nghị, không tự can thiệp Pod do VPA |
| `resourcePolicy.containerPolicies[]` | Chính sách sizing cho container tên cụ thể hoặc wildcard khi hỗ trợ |
| `minAllowed` | Giới hạn dưới của recommendation được áp dụng theo resource |
| `maxAllowed` | Giới hạn trên của recommendation được áp dụng theo resource |
| `controlledResources` | Tài nguyên mà VPA được phép điều khiển, thường CPU/memory |
| `controlledValues: RequestsOnly` | Điều khiển requests, không chủ động scale limits theo policy này |

**VPA có thể không dùng đúng mọi field mới nếu CRD/version chưa hỗ trợ.** Hãy xem `kubectl explain` và schema cluster; không dựa vào ví dụ này để áp dụng tới cluster chưa cài hoặc không tương thích.

### 5.1. Vì sao minAllowed/maxAllowed quan trọng?

Giả sử recommender thấy memory usage tăng do memory leak và liên tục tăng target. Nếu không có governance, VPA có thể đòi Pod lớn hơn node capacity hoặc ngân sách tài nguyên cho phép.

~~~text
Usage bất thường: memory liên tục tăng
Recommender uncapped target: 4Gi
Policy maxAllowed: memory 1Gi
Target chịu policy: có thể bị giới hạn theo maxAllowed

Đây KHÔNG phải lời hứa app hoạt động tốt với 1Gi.
Đây là giới hạn điều khiển, còn memory leak phải được sửa.
~~~

`minAllowed`/`maxAllowed` là **hàng rào resource policy**, không thay SLO hay giới hạn tài nguyên của container. Một khuyến nghị bị cap là tín hiệu cần xem workload thực, node size và ứng dụng.

### 5.2. controlledValues và vấn đề limits

Nếu VPA được cấu hình `RequestsOnly`, khi khuyến nghị tăng request, giới hạn cũ có thể trở nên quá thấp:

~~~text
App template:
  memory request: 128Mi
  memory limit:   256Mi

VPA recommendation:
  memory request: 384Mi

Vấn đề:
  request 384Mi > limit 256Mi là resources spec không hợp lệ.
~~~

Hệ thống VPA/admission và policies có thể không thể áp resource changes như mong muốn hoặc cần giới hạn recommendation. **Đừng cấu hình `RequestsOnly` với limits thấp cố định rồi kỳ vọng VPA sẽ tự làm vượt giới hạn hợp lệ.**

Một lựa chọn khác là `RequestsAndLimits` nếu version/implementation hỗ trợ và policy tổ chức cho phép, nhưng thay limits có thể tác động tới CPU throttling, memory OOM risk và resource quota. Hãy kiểm tra behavior chính xác của bản VPA sử dụng và đặt `minAllowed`/`maxAllowed` hợp lý. Bài lab chỉ để VPA `Off`, không tự sửa requests/limits.

### 5.3. Container nào được quyền nhận khuyến nghị?

VPA thường tính recommendations theo **từng container**. Với app có `app` và `log-sidecar`, một policy chỉ cho container `app` là cách tránh can thiệp sidecar nếu chưa có đủ số liệu/canary.

~~~yaml
# Đoạn spec.resourcePolicy minh họa
resourcePolicy:
  containerPolicies:
    - containerName: app
      controlledResources: ["cpu", "memory"]
      minAllowed:
        cpu: 50m
        memory: 128Mi
      maxAllowed:
        cpu: 1000m
        memory: 2Gi
    - containerName: log-sidecar
      mode: "Off"
~~~

`mode: "Off"` tại **container policy** khác với `updateMode: "Off"` của **toàn VPA**. Một cái bỏ can thiệp/recommendation cho container đó theo schema/implementation, một cái đặt VPA ở chế độ không áp tự động đối với workload. Đọc schema version và mục tiêu rõ ràng để tránh nhầm.

## 6. Đọc VPA status: target, lowerBound, upperBound và uncappedTarget

Sau khi recommender thu thập đủ usage data, VPA có thể có status ví dụ:

~~~yaml
# Ví dụ STATUS giả định để học cách đọc; KHÔNG apply
status:
  recommendation:
    containerRecommendations:
      - containerName: app
        lowerBound:
          cpu: 70m
          memory: 150Mi
        target:
          cpu: 180m
          memory: 300Mi
        upperBound:
          cpu: 350m
          memory: 550Mi
        uncappedTarget:
          cpu: 220m
          memory: 480Mi
~~~

### 6.1. Ý nghĩa thực tế

| Trường | Cách đọc | Không nên hiểu là |
| --- | --- | --- |
| `containerName` | Container được recommender tính resource | Toàn bộ Pod hoặc tất cả sidecar luôn giống nhau |
| `target` | Khuyến nghị sizing mục tiêu theo policy/giới hạn áp dụng | Request **đã thực sự chạy** trên mọi Pod |
| `lowerBound` | Biên thấp tham khảo của range khuyến nghị | Giới hạn an toàn tuyệt đối cho mọi workload |
| `upperBound` | Biên cao tham khảo của range khuyến nghị | Container memory limit hoặc ngưỡng được chứng minh 100% |
| `uncappedTarget` | Mục tiêu trước khi áp một số giới hạn như min/max policy | Giá trị bắt buộc phải apply hoặc request hiện tại |

Các bound phản ánh mô hình recommender và mức tin cậy dữ liệu, **không phải SLO**, không phải percentile được định nghĩa cố định như p95 request latency, không phải memory quota của node.

### 6.2. Cách hiểu khi target khác uncappedTarget

Trong ví dụ, `uncappedTarget.memory: 480Mi` nhưng `target.memory: 300Mi`. Sự khác biệt có thể liên quan policy cap, quy tắc khuyến nghị hoặc trạng thái dữ liệu theo implementation; muốn biết lý do cụ thể, cần đọc `resourcePolicy` và logs/metrics của recommender.

**Không kết luận cứ hai số khác nhau là bug.** Nếu target chạm `maxAllowed`, có thể là tín hiệu bạn đã giới hạn mức VPA muốn tăng. Đánh giá dữ liệu usage, memory limit, node capacity, OOM và SLO trước khi nới cap.

### 6.3. Recommendation cần thời gian học

Recommender có thể cần **nhiều mẫu usage theo thời gian** để có khuyến nghị đáng tin cậy. Một Pod vừa tạo, chỉ ngủ và dùng ít CPU có thể không xuất hiện recommendation ngay, hoặc recommendation phản ánh default/min policy thay vì tải thật.

Không hứa “sau 30 giây nhất định sẽ có target”. Thời gian phụ thuộc metrics pipeline, recommender sync, lịch sử, số Pod, vòng đời container và config version. Trong lab, nếu recommendation vẫn thiếu, ghi **PENDING METRICS** và điều tra; không tạo tải stress nguy hiểm chỉ để ép số liệu.

### 6.4. Đọc bằng kubectl

~~~bash
kubectl -n TEN_NAMESPACE get verticalpodautoscalers.autoscaling.k8s.io
kubectl -n TEN_NAMESPACE describe verticalpodautoscaler TEN_VPA
kubectl -n TEN_NAMESPACE get verticalpodautoscaler TEN_VPA -o yaml
kubectl -n TEN_NAMESPACE get verticalpodautoscaler TEN_VPA \
  -o jsonpath='{.status.recommendation.containerRecommendations}{"\n"}'
~~~

Nếu trường recommendation rỗng, phải xác minh đúng targetRef, Pod labels/controller, metrics, recommender health và thời gian học. Nếu bị `Forbidden`, đó là vấn đề quyền đọc, không phải bằng chứng recommender thiếu dữ liệu.

### 6.5. Vì sao status khác `kubectl top`?

`kubectl top pods` thường hiển thị một snapshot resource metrics gần hiện tại. VPA recommender có thể dùng lịch sử dài hơn, phân phối các mẫu, tín hiệu memory peak/OOM và chính sách về confidence/caps. Vì vậy:

~~~text
kubectl top:            app đang dùng CPU 12m vào lúc rất nhàn
VPA target.cpu:         200m từ history workload cao điểm
Deployment request.cpu: 100m được khai báo ban đầu
Live Pod request.cpu:   100m vì VPA updateMode Off
~~~

Bốn con số này có thể đồng thời đúng. **Phải xác định đang đọc “usage”, “recommendation”, “template request” hay “live Pod request”.**

## 7. updateMode: Off, Initial, Recreate, Auto, InPlaceOrRecreate

Trường `spec.updatePolicy.updateMode` quyết định **VPA được phép tác động tới Pod đang chạy hoặc Pod mới ở mức nào**. Tập giá trị/behavior chính xác phụ thuộc **phiên bản VPA CRD và các controller đang cài**.

| Chế độ | Tạo recommendation | Pod mới có thể nhận resource recommendation qua admission | Pod đang chạy có thể bị VPA chủ động can thiệp? | Khi nào cân nhắc |
| --- | --- | --- | --- | --- |
| **`Off`** | Có khi metrics đủ | **Không** vì VPA ở chế độ chỉ khuyến nghị | **Không** | Audit/sizing, rollout an toàn, so với SLO |
| **`Initial`** | Có | **Có** khi Pod được tạo và recommendation hợp lệ | **Không** chủ động eviction chỉ để áp sizing | Muốn áp lúc tạo Pod; quản lý thay đổi qua rollout riêng |
| **`Recreate`** | Có | Có | **Có**, updater có thể dùng eviction để Pod mới được tạo | Chấp nhận Pod replacement được kiểm soát |
| **`Auto`** | Có | Có | Thường tương đương behavior recreate trong nhiều release; tùy version | Legacy/default behavior trong một số bản; cần kiểm tra |
| **`InPlaceOrRecreate`** | Có | Có | Có thể thử **resize in-place** khi được hỗ trợ, fallback **recreate** khi cần | Chỉ khi Kubernetes/VPA/runtime phù hợp và đã test |

**Không coi bảng là cam kết hỗ trợ mọi updateMode trong mọi cluster.** `Auto` có thể mang semantics/deprecation riêng của bản VPA; `InPlaceOrRecreate` đòi tương thích với khả năng Pod vertical resizing của Kubernetes/node/runtime, và có thể không nằm trong CRD đang cài. Đọc API schema và release notes của **chính implementation**.

### 7.1. Off: chủ động quan sát, không mutate

~~~yaml
spec:
  updatePolicy:
    updateMode: "Off"
~~~

- Recommender vẫn có thể tính `status.recommendation`.
- Admission controller không áp sizing mới **do VPA Off** khi Pod được tạo.
- Updater không evict/resize Pod do VPA này để áp khuyến nghị.
- Pod vẫn có thể bị Kubernetes/controller khác restart hoặc replace do rollout, HPA, node failure, liveness probe, eviction và các sự kiện độc lập.

**Off không phải trạng thái “freeze workload”.** Nó chỉ giới hạn hành vi thay đổi của VPA.

Với production, Off là cách lập **đường cơ sở**: thu usage history, so target/min/max với tình trạng OOM, latency, scheduling, quota và chi phí; rồi người vận hành quyết định liệu có apply thủ công vào Deployment template hay không.

### 7.2. Initial: sizing vào thời điểm Pod được tạo

~~~yaml
spec:
  updatePolicy:
    updateMode: "Initial"
~~~

Ở chế độ này, khi **một Pod mới được tạo**, admission webhook của VPA có thể áp recommendation phù hợp vào resources của container. **Các Pod hiện có không bị VPA tự evict chỉ vì recommendation mới**.

~~~text
Deployment đang chạy: Pod A, Pod B (requests cũ)
           |
VPA recommendation đổi trong lúc app vẫn chạy
           |
Pod A, B chưa bị Initial mode tự restart
           |
Người vận hành rollout restart sau change review
           |
Pod C, D được tạo qua admission:
  có thể nhận requests theo recommendation
~~~

Từ “có thể” quan trọng: cần CRD/controller/admission/metrics đúng, targetRef match, resourcePolicy cho phép và resource values hợp lệ. Nếu recommendation chưa có, webhook không phù hợp hoặc webhook bị bỏ qua, Pod mới có thể giữ requests từ template.

**Initial mode không tự tạo rolling update** và không cập nhật Pod hiện hữu nếu không có nguyên nhân tạo lại Pod.

### 7.3. Recreate: updater có thể yêu cầu thay Pod

~~~yaml
spec:
  updatePolicy:
    updateMode: "Recreate"
~~~

Trong mô hình recreate, updater quyết định khi nào tài nguyên của Pod cần thay đổi đáng kể. Nó có thể yêu cầu **evict Pod**, để Deployment/ReplicaSet/StatefulSet tạo Pod mới; admission controller áp sizing mới tại thời điểm tạo.

~~~mermaid
flowchart TD
    A["Pod đang chạy với request cũ"] --> B["Recommender cập nhật target/bounds"]
    B --> C["Updater đánh giá policy và eviction budget"]
    C --> D{"Recreate được phép,<br/>cần thiết và an toàn?"}
    D -->|Chưa| E["Giữ Pod cũ, theo dõi tiếp"]
    D -->|Có| F["Yêu cầu eviction theo API phù hợp"]
    F --> G["Workload controller tạo Pod thay thế"]
    G --> H["VPA admission có thể thay requests"]
    H --> I["Scheduler tìm node đủ tài nguyên"]
    I --> J["Readiness và Service/EndpointSlice cập nhật"]
~~~

Không khẳng định updater luôn evict ngay khi `target` thay đổi. Release cụ thể có thể áp thresholds, confidence interval, minReplicas, event constraints và các kiểm tra availability riêng.

**Tác động tới dữ liệu:** Pod bị thay thế thường mất writable container layer và `emptyDir` của Pod cũ. Nếu workload giữ session/cache/job state chỉ trong Pod, chế độ Recreate có thể gây mất dữ liệu tạm, retry hoặc gián đoạn. StatefulSet dùng PVC có thể giữ data theo PVC lifecycle, nhưng vẫn cần shutdown/detach và kiểm soát leader/quorum.

### 7.4. Auto: không suy từ tên “tự động hoàn hảo”

Nhiều tài liệu/release VPA có `updateMode: "Auto"` như mode mặc định hoặc tên lịch sử cho behavior áp cập nhật, thường tương ứng recreate. Nhưng policy và tính năng thay đổi theo phiên bản.

Để tránh ngộ nhận:

- Đọc served CRD schema và release notes.
- Khai báo mode **tường minh**.
- Xác minh updater thực tế làm gì trên staging.
- Không suy rằng `Auto` tự chọn chiến lược zero-downtime tối ưu hoặc tự điều chỉnh node capacity.

### 7.5. InPlaceOrRecreate: phụ thuộc hỗ trợ resize Pod tại chỗ

Ở một số bản VPA/Kubernetes mới, chế độ `InPlaceOrRecreate` cho phép VPA thử điều chỉnh resources của **Pod đang chạy** bằng cơ chế in-place Pod vertical resizing và dùng recreate nếu không thể.

Điều kiện có thể bao gồm:

1. Kubernetes version/feature support Pod resize.
2. Runtime/kubelet/cgroup hỗ trợ loại tài nguyên được đổi.
3. VPA controller và CRD hỗ trợ đúng updateMode.
4. Container/Pod resize policies và hạn chế tài nguyên cho phép.
5. Node có capacity và cgroup có thể thực thi mức resource mới.
6. Application chịu được CPU/memory resource changes mà không cần restart.

**Không coi chữ “InPlace” là bảo đảm không có eviction hoặc không gián đoạn.** Mode có fallback Recreate, và các request thay đổi có thể deferred/infeasible tùy node/Pod. Cần đọc Pod resize conditions, VPA logs/events và thực nghiệm trên workload đại diện.

Ví dụ **chỉ minh họa cú pháp**, không áp nếu schema thiếu:

~~~yaml
spec:
  updatePolicy:
    updateMode: "InPlaceOrRecreate"
~~~

### 7.6. Cách chọn mode theo mức độ rủi ro

| Hoàn cảnh | Bước thường hợp lý |
| --- | --- |
| Chưa biết app dùng bao nhiêu memory | Bắt đầu **Off**, thu metrics và đặt bounds |
| Muốn pod mới đúng sizing nhưng rollout do app team kiểm soát | **Initial**, test admission, rollout riêng |
| Workload stateless có replica dự phòng và PDB phù hợp | Cân nhắc **Recreate** sau canary |
| Stateful database có quorum/leader/data quan trọng | **Off/Initial** thường an toàn hơn tự evict; runbook riêng nếu dùng Recreate |
| Cluster đã xác nhận full in-place resize support | Xem **InPlaceOrRecreate** trong staging, có fallback plan |
| Một replica, không có khả năng ngừng request | Không bật recreate tự động chỉ vì có VPA recommendation |

Không có mode nào tự đảm bảo mục tiêu SLO/latency, khả năng phục hồi hoặc không mất dữ liệu.

## 8. PodDisruptionBudget, readiness và downtime khi áp khuyến nghị

### 8.1. Eviction có thể bị PDB kiểm soát

Kubernetes **PodDisruptionBudget (PDB)** giúp hạn chế số Pod không khả dụng khi thực hiện những loại **voluntary disruption** dùng Eviction API. VPA updater dùng eviction trong những luồng Recreate thường gặp, vì vậy PDB có thể giúp giữ mức sẵn sàng tối thiểu. Nhưng hành vi chính xác phụ thuộc VPA version và controller.

~~~yaml
# Ví dụ PDB cho deployment stateless 3 replica
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: web
~~~

Đây là **một manifest minh họa**, không áp cho workload nếu chưa biết replicas/selector. Với chỉ một replica và `minAvailable: 1`, các voluntary evictions thường không được phép khi đang đủ một Pod khỏe; updater có thể không tiến hành.

**PDB không bảo vệ khỏi mọi kiểu downtime:** node mất đột ngột, Pod OOM/crash, một số controller delete, network partition hoặc shutdown sai vẫn có thể làm app gián đoạn.

### 8.2. Sự phối hợp với Deployment rollout

Deployment có `rollingUpdate.maxSurge` và `maxUnavailable`; chúng chi phối rollout do Deployment tiến hành. VPA updater có quy trình tính disruption riêng, không được giả định việc đặt `maxUnavailable: 0` trong Deployment đồng nghĩa mọi eviction của VPA sẽ bị cấm.

Khi cấu hình Recreate:

- Đảm bảo có đủ replica và capacity dự phòng.
- Readiness probe phải phản ánh app đã nhận request an toàn.
- `terminationGracePeriodSeconds`, preStop/SIGTERM và connection draining phải phù hợp.
- Service/EndpointSlice cần loại backend không Ready hoặc terminating đúng kỳ vọng.
- Kiểm tra PDB và sự tương tác với deploy rollout/cluster maintenance.
- Tính đến trường hợp Pod mới không schedule vì request tăng.

### 8.3. Autoscaler có thể làm ứng dụng rơi vào vòng lặp sức chứa

~~~text
1. App đang chạy Pod A, B với memory request 256Mi.
2. VPA khuyến nghị 2Gi sau tải đột biến.
3. Updater evict Pod A; Pod A' được tạo với request 2Gi.
4. Không node nào đủ 2Gi allocatable.
5. A' Pending; app còn ít replica hơn trước.
6. Nếu chưa có node autoscaler/capacity, SLO giảm.
~~~

Đây là lý do cần `maxAllowed`, headroom, node autoscaling được kiểm chứng và PDB/availability plan. “VPA tìm đúng request theo usage” không đồng nghĩa node placement có thể thực hiện.

## 9. VPA và HPA: tránh hai vòng điều khiển tương tác bất lợi

### 9.1. Vì sao HPA theo CPU utilization dễ xung đột với VPA CPU requests?

HPA dạng CPU utilization thường tính usage theo **tỷ lệ trên CPU requests**. VPA có thể thay **CPU requests**, tức mẫu số của tỷ lệ. Khi cả hai cùng điều chỉnh một workload, chúng có thể tạo vòng phản hồi:

~~~text
CPU usage thực: 200m / Pod
CPU request trước VPA: 200m
CPU utilization: khoảng 100%
HPA target: 70%
    → HPA muốn tăng replica.

VPA nâng CPU request: 400m / Pod
CPU usage vẫn ~200m
CPU utilization: khoảng 50%
    → HPA có thể muốn giảm replica.

HPA giảm replica → tải/Pod tăng
    → VPA recommender lại quan sát usage khác.
~~~

Các con số chỉ mô tả mối quan hệ, không phải đầy đủ công thức/tolerance/cooldown của HPA. **Nếu HPA scale theo CPU hoặc memory utilization đồng thời VPA chỉnh request cùng resource, phải tránh cấu hình chồng lấn không có thiết kế kiểm soát.**

### 9.2. Cách phối hợp có thể xem xét

| Tình huống | Mức độ tương tác | Hướng thiết kế |
| --- | --- | --- |
| HPA theo CPU utilization; VPA điều chỉnh CPU requests trên cùng workload | **Có thể gây feedback** | Không bật đồng thời tự động nếu chưa thiết kế/tách resource |
| HPA theo memory utilization; VPA điều chỉnh memory requests | **Có thể gây feedback** | Cần tránh tương tự |
| HPA theo external/custom metric (ví dụ queue backlog, RPS) và VPA sizing CPU/memory | Có thể phối hợp | Kiểm tra metrics/SLO, cadence, capacity, PDB |
| HPA theo CPU, VPA chỉ điều chỉnh memory | Ít trực tiếp hơn nhưng vẫn có tác động gián tiếp | Giới hạn `controlledResources` và test |
| VPA Off chỉ khuyến nghị, HPA tự điều chỉnh replicas | Không có resource mutation do VPA | Tốt cho audit trước rollout |

**Không nói HPA và VPA “không bao giờ cùng tồn tại”.** Vấn đề là **nhiều controller cùng tác động lên các biến có liên hệ**, đặc biệt HPA utilization và VPA requests cùng resource. Có thể kết hợp nếu tách biến/metrics và đo ổn định trong staging.

### 9.3. HPA không thay bằng VPA trong mọi workload

HPA tăng số replica giúp phân phối request qua nhiều instance, còn VPA tăng CPU/memory requests có thể giúp mỗi Pod chạy ổn định hơn. Một ứng dụng CPU-bound có khả năng scale-out thường cần HPA. Một daemon/worker không thể scale replicas theo nghiệp vụ nhưng cần sizing đúng có thể hưởng lợi từ VPA. Database stateful thường cần xem cả storage IOPS, quorum và replication thay vì cứ tăng memory request.

## 10. VPA, scheduler, Cluster Autoscaler và ResourceQuota

### 10.1. Scheduler xét requests đã được admission lưu trên Pod

Scheduler không dựa trên `target` của VPA như một “ý tưởng”, mà xem Pod spec thực sự được API chấp nhận:

~~~text
Deployment template request: CPU 100m, memory 128Mi
VPA admission đề xuất:      CPU 400m, memory 768Mi
Live new Pod spec:          CPU 400m, memory 768Mi
Scheduler:                  tìm node đáp ứng request mới
~~~

Nếu không có node phù hợp, Pod có thể `Pending` với Events như `Insufficient cpu` hoặc `Insufficient memory`; VPA recommendation không tự cấp node.

### 10.2. Node autoscaling là một vòng điều khiển độc lập

Nếu cluster chạy Cluster Autoscaler hoặc node autoscaler khác, Pod Pending do request cao **có thể** kích hoạt mở rộng nodes, nếu:

- Workload phù hợp node groups/node pools có khả năng scale.
- Quota/budget/max-size cho phép.
- Taints/tolerations, affinities, architecture, topology và storage binding không ngăn scheduling.
- Node image/instance type có memory/CPU đủ cho Pod mới.
- Autoscaler thực sự theo dõi và có quyền làm việc với hạ tầng.

Nếu VPA đề xuất requests lớn hơn **bất kỳ loại node nào có thể tạo**, node autoscaling không giải quyết được. Cần điều chỉnh policy, node flavor hoặc thiết kế workload.

### 10.3. ResourceQuota và LimitRange

Namespace có thể khai báo:

~~~yaml
# Ví dụ ResourceQuota — KHÔNG apply bừa vào namespace dùng chung
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-quota
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.memory: 16Gi
~~~

LimitRange cũng có thể yêu cầu min/max CPU/memory, default request/limit hoặc tỷ lệ request-to-limit. Nếu recommendation mới vượt namespace quota hoặc vi phạm LimitRange, **Pod creation/mutation có thể bị từ chối**. Điều này đặc biệt đáng chú ý khi VPA updater vừa evict Pod cũ rồi Pod mới không được tạo/schedule.

**Không thay namespace ResourceQuota/LimitRange để làm VPA lab chạy** nếu tài nguyên do đội platform quản lý. Cần phối hợp budgets và chọn `minAllowed`/`maxAllowed` tương thích.

### 10.4. QoS class có thể thay đổi

Kubernetes QoS class như `Guaranteed`, `Burstable` và `BestEffort` phụ thuộc quan hệ CPU/memory requests/limits của container trong Pod. Khi VPA đổi requests hoặc limits, Pod mới có thể nhận **QoS khác**; điều này có thể ảnh hưởng eviction priority khi node pressure và khả năng scheduling.

Ví dụ Pod `Guaranteed` thường yêu cầu requests/limits CPU/memory hợp lệ và bằng nhau cho các container tương ứng. Nếu VPA chỉ đổi requests mà không đổi limits, QoS có thể chuyển sang `Burstable` hoặc request có thể không hợp lệ nếu vượt limit.

Không dùng VPA như một cách tự động “tối ưu chi phí” mà bỏ qua QoS, OOM, Pod priority và node pressure.

## 11. Với ứng dụng Java: request memory không phải JVM heap limit

Ứng dụng Java trong container có nhiều thành phần memory:

~~~text
RSS/cgroup memory (khái niệm)
  ├── Java heap (Xmx)
  ├── Metaspace, code cache
  ├── DirectByteBuffer/native allocators
  ├── Thread stacks
  ├── JVM/GC/runtime overhead
  ├── Page cache
  └── tmpfs/memory-backed emptyDir nếu dùng
~~~

Giả sử:

~~~text
Heap tối đa:             512Mi
Native/threads/caches:   180Mi
tmpfs files:             120Mi
------------------------------
Tổng minh họa:           812Mi

Memory request:          256Mi
Memory limit:            768Mi
~~~

Pod có thể **OOMKilled** vì memory limit 768Mi, dù VPA khuyến nghị tăng `memory request` lên 768Mi hoặc 900Mi. VPA không tự sửa memory leak, cũng không đảm bảo luôn đồng bộ với các tùy chọn `-Xmx`/`-XX:MaxRAMPercentage` của JVM.

### 11.1. Cách dùng VPA cho Java workload an toàn hơn

1. Thu usage memory **đủ thời gian** bao gồm peak, GC, scheduled jobs và restart.
2. Kiểm tra OOMKilled, heap metrics, native memory, direct buffers, thread count và tmpfs.
3. Đặt `minAllowed`/`maxAllowed` dựa trên node capacity, LimitRange/Quota và SLO, không chỉ usage trung bình.
4. Nếu dùng `RequestsOnly`, đảm bảo limits không thấp hơn request dự kiến và app memory headroom đủ.
5. Nếu VPA có thể tăng memory limit, kiểm tra JVM container awareness và chính sách heap/GC.
6. Thử rollout với readiness, SIGTERM/termination grace, PDB, Pod count và thời gian warm-up.
7. Đo latency p95/p99, GC pause, throughput, CPU throttling, OOM, scheduling và chi phí.

### 11.2. VPA không thay performance profiling

Nếu VPA đề xuất CPU cao vì busy-loop, query không có index hoặc retry storm, tăng request có thể che triệu chứng nhưng không giải quyết nguyên nhân. Tương tự, memory recommendation tăng theo memory leak không phải chứng minh app “cần” lượng memory đó một cách lành mạnh.

**Recommendation là tín hiệu sizing cần được giải thích với performance và nghiệp vụ**, không phải chỉ tiêu duy nhất.

## 12. Thiết kế policy trước khi bật auto-apply

Một bộ quy tắc production nên định nghĩa tối thiểu:

| Nhóm kiểm soát | Câu hỏi |
| --- | --- |
| **Ownership** | Ai sở hữu VPA object, target Deployment/StatefulSet và admission controller? |
| **Resource scope** | VPA chỉ CPU, chỉ memory hay cả hai? Container nào được exclude? |
| **Bounds** | min/max có hợp node, quota, SLO và memory limit không? |
| **UpdateMode** | Off, Initial, Recreate hay in-place phù hợp downtime budget? |
| **Readiness/drain** | Pod mới sẵn sàng trước khi Pod cũ ngừng nhận traffic không? |
| **PDB/replicas** | Có đủ Pod dự phòng và eviction budget không? |
| **Metrics** | Recommender có dữ liệu đại diện ngày thường/cao điểm không? |
| **HPA interaction** | Có HPA CPU/memory utilization trên cùng resource không? |
| **Persistent/ephemeral state** | Pod restart/replacement có làm mất session/temp/output không? |
| **Node capacity** | Pod lớn hơn có schedule được và autoscaler node có hỗ trợ không? |
| **Quota/LimitRange** | Resource changes có bị admission khác từ chối không? |
| **Rollback** | Biết chuyển VPA về Off, khôi phục template/Pod và giới hạn tác động không? |

### 12.1. Khi nào nên dùng recommendation để sửa manifest thủ công?

Không phải tổ chức nào cũng cần VPA tự động áp. Một lộ trình:

~~~text
VPA Off → thu dữ liệu usage đủ đại diện
        → review target/lower/upper với SLO và app owner
        → cập nhật requests/limits trong GitOps Deployment template
        → canary/rollout có kiểm soát
        → quan sát metrics, rollback nếu cần
~~~

Cách này cho phép review tài nguyên theo change request, giữ manifests làm nguồn trạng thái mong muốn và tránh Pod disruption do updater. Đổi lại, chu kỳ rightsizing chậm hơn việc áp tự động.

### 12.2. Không có một recommendation “đúng” cho mọi thời điểm

Giả sử workload chỉ có tải lớn vào cuối tháng. Nếu lấy mẫu một buổi sáng vắng traffic, recommendation có thể chưa bao phủ peak. Một workload khác có memory spike do bug chứ không phải nhu cầu bình thường.

Để đánh giá, cần:

- Chu kỳ theo giờ/ngày/tuần hoặc lịch nghiệp vụ.
- Metrics trước và sau rollout gần nhất.
- Lượng request, queue backlog, cache warming và GC.
- Resource use tại replica count khác nhau.
- SLO latency/error budget và khả năng rollback.

**Dữ liệu metrics là đầu vào, không thay quyết định kiến trúc.**

## 13. Bài lab cơ sở: VPA Off khuyến nghị cho một Deployment thử nghiệm

Mục tiêu bài lab:

1. Tạo một Deployment HTTP **hai replica** và Service backend nhỏ trong namespace `vpa-lab`.
2. Xác nhận Pod Ready, requests/limits và khả năng truy cập Service qua Pod client.
3. Tạo VPA **`updateMode: "Off"`** nhắm đúng Deployment.
4. Đọc `status.recommendation` khi metrics đủ và phân biệt recommendation với requests trên **Pod đang chạy**.
5. Kiểm chứng chỉ tạo VPA Off **không phải lệnh restart Pod hoặc chỉnh Deployment template**.

**Không thực hiện áp dụng sizing tự động trong lab cơ sở**. Không cài CRDs/controllers trên cluster; chỉ chạy nếu đội platform đã cung cấp VPA được hỗ trợ, metrics source và quyền trong namespace lab.

### 13.1. Preflight: context, API và môi trường được cấp

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl api-resources --api-group=autoscaling.k8s.io
kubectl get crd verticalpodautoscalers.autoscaling.k8s.io
kubectl get namespace vpa-lab
~~~

Kết quả cần xử lý:

- CRD vắng mặt: **BLOCKED: VPA CRD/controller not installed**; dừng, không tự cài vào cluster chung.
- CRD có nhưng `Forbidden` ở lệnh đọc namespace: nhờ cấp RBAC phù hợp, không tự tạo quyền cluster-admin.
- Namespace `vpa-lab` đã tồn tại nhưng không do bạn quản lý: **không tái sử dụng hoặc xóa**; chọn namespace lab khác và đổi nhất quán toàn bộ YAML/lệnh.
- Cluster có HPA/VPA/policy khác targeting workload cùng tên: điều tra xung đột trước; bài lab cần Deployment hoàn toàn mới thuộc bạn.
- VPA recommender không hoạt động: có thể chỉ làm phần Deployment/Service, ghi `BLOCKED: recommender unavailable`.

Chỉ tạo namespace sau khi xác nhận đây là cluster thử nghiệm và bạn được phép:

~~~bash
kubectl create namespace vpa-lab
kubectl auth can-i create deployments.apps -n vpa-lab
kubectl auth can-i create services -n vpa-lab
kubectl auth can-i create pods -n vpa-lab
kubectl auth can-i create pods/exec -n vpa-lab
kubectl auth can-i create verticalpodautoscalers.autoscaling.k8s.io -n vpa-lab
kubectl auth can-i get verticalpodautoscalers.autoscaling.k8s.io -n vpa-lab
kubectl -n vpa-lab get resourcequota,limitrange
~~~

Nếu cluster không cho tạo namespace, dùng một namespace **được cấp riêng** và sửa đồng nhất tên. Lệnh `kubectl get resourcequota,limitrange` có thể trả danh sách rỗng; nếu có Quota/LimitRange phải bảo đảm manifest không vượt policy.

### 13.2. Manifest Deployment + ClusterIP Service

Lưu `vpa-demo-app.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: vpa-demo-web
  namespace: vpa-lab
  labels:
    app: vpa-demo-web
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: vpa-demo-web
  template:
    metadata:
      labels:
        app: vpa-demo-web
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: busybox:1.36
          command: ["/bin/sh", "-ec"]
          args:
            - |
              mkdir -p /work/www
              printf 'vpa-demo=%s\n' "$HOSTNAME" > /work/www/index.html
              exec httpd -f -p 8080 -h /work/www
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          volumeMounts:
            - name: work
              mountPath: /work
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 500m
              memory: 512Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: work
          emptyDir:
            sizeLimit: 16Mi
---
apiVersion: v1
kind: Service
metadata:
  name: vpa-demo-web
  namespace: vpa-lab
spec:
  type: ClusterIP
  selector:
    app: vpa-demo-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

**Giải thích an toàn:**

- HTTP server dùng BusyBox và đường ghi nhỏ `/work` trên `emptyDir`, không cần dữ liệu thật.
- `readOnlyRootFilesystem`, UID non-root, capabilities drop và không mount ServiceAccount token.
- `fsGroup` giúp ghi volume nếu kubelet/volume xử lý quyền theo cơ chế thường gặp.
- CPU/memory requests **nhỏ và tường minh** để VPA có baseline; limits lớn hơn maxAllowed của policy VPA sẽ dùng trong lab.
- Readiness probe giúp kiểm tra Pod hoạt động; `maxUnavailable: 0` và `maxSurge: 1` chỉ áp cho rolling update của Deployment, cần đủ capacity tạo replica mới.
- Dữ liệu `emptyDir` là ephemeral: Pod mới sau rollout nhận workspace mới, hoàn toàn phù hợp với ứng dụng web giả.

Nếu image registry bị cấm hoặc Pod Security Admission từ chối, thay bằng image thử nghiệm được hạ tầng phê duyệt; không đổi sang privileged container để vượt policy.

Áp dụng và kiểm tra:

~~~bash
kubectl -n vpa-lab apply -f vpa-demo-app.yaml
kubectl -n vpa-lab rollout status deployment/vpa-demo-web --timeout=180s
kubectl -n vpa-lab get deployment,pods,services -o wide
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP
~~~

Kỳ vọng **hai Pod Ready** và Service `ClusterIP`. Nếu Pod không Ready do lỗi image/probe/scheduling, sửa nền tảng trước; không dùng VPA để che lỗi triển khai ban đầu.

### 13.3. Pod client kiểm tra Service nội bộ

Lưu `vpa-demo-client.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: vpa-demo-client
  namespace: vpa-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

~~~bash
kubectl -n vpa-lab apply -f vpa-demo-client.yaml
kubectl -n vpa-lab wait --for=condition=Ready pod/vpa-demo-client --timeout=120s
kubectl -n vpa-lab exec vpa-demo-client -- nslookup vpa-demo-web
kubectl -n vpa-lab exec vpa-demo-client -- wget -T 3 -qO- http://vpa-demo-web/
~~~

Kỳ vọng HTTP response chứa `vpa-demo=<pod-hostname>`. Kết quả không cần cân bằng đều giữa hai replica vì Service dataplane có thể điều phối theo connection/flow. Nếu DNS hoặc HTTP lỗi, kiểm tra Service selector, EndpointSlice, app readiness và NetworkPolicy trong lab trước khi tạo VPA.

### 13.4. Lưu baseline requests và UID trước khi tạo VPA

~~~bash
kubectl -n vpa-lab get deployment vpa-demo-web \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="http")].resources}{"\n"}'
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.containers[?(@.name=="http")].resources.requests}{"\n"}{end}'
~~~

Ghi lại **requests thực tế của mỗi live Pod** và UID. Không suy rằng mọi Pod đã thay request nếu chỉ thấy VPA recommendation về sau.

### 13.5. Tạo VerticalPodAutoscaler ở chế độ Off

Lưu `vpa-demo-off.yaml`:

~~~yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: vpa-demo-web
  namespace: vpa-lab
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: vpa-demo-web
  updatePolicy:
    updateMode: "Off"
  resourcePolicy:
    containerPolicies:
      - containerName: http
        controlledResources:
          - cpu
          - memory
        minAllowed:
          cpu: 10m
          memory: 16Mi
        maxAllowed:
          cpu: 250m
          memory: 256Mi
        controlledValues: RequestsOnly
~~~

**Không thay `updateMode` bằng `Auto` hoặc `Recreate` trong lab cơ sở.** `maxAllowed` được giữ thấp để minh họa phạm vi resource và dưới limits gốc của Deployment. Điều này **không có nghĩa min/max phù hợp mọi ứng dụng production**.

~~~bash
kubectl -n vpa-lab apply -f vpa-demo-off.yaml
kubectl -n vpa-lab get verticalpodautoscaler vpa-demo-web -o yaml
kubectl -n vpa-lab describe verticalpodautoscaler vpa-demo-web
~~~

Nếu nhận `no matches for kind "VerticalPodAutoscaler"`, dừng lại: cluster chưa có served CRD/API version phù hợp. Nếu lỗi admission/syntax, kiểm tra `kubectl explain` và chính VPA CRD đã cài; không tự cài release khác.

### 13.6. Chờ dữ liệu metrics và đọc khuyến nghị

~~~bash
kubectl -n vpa-lab top pods
kubectl -n vpa-lab get verticalpodautoscaler vpa-demo-web \
  -o jsonpath='{.status.recommendation.containerRecommendations}{"\n"}'
kubectl -n vpa-lab describe verticalpodautoscaler vpa-demo-web
~~~

**Thời gian chờ không được xác định cứng trong bài.** Recommender có thể cần nhiều vòng lấy mẫu; app HTTP đơn giản và tải nhẹ có thể có khuyến nghị rất nhỏ hoặc mất nhiều thời gian để có confidence. Trường hợp không có recommendation sau thời gian quan sát phù hợp:

- Kiểm tra targetRef trỏ tới Deployment và container `http`.
- Xem metrics pipeline mà recommender thực sự dùng.
- Đọc `status.conditions` nếu implementation cung cấp.
- Nhờ đội platform xem recommender logs/RBAC; không tự truy cập namespace hệ thống ngoài quyền được cấp.
- Ghi `PENDING_METRICS` thay vì bịa số `target`.

### 13.7. Kiểm tra VPA Off chưa làm đổi live resources

Sau khi tạo VPA, đọc lại:

~~~bash
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.containers[?(@.name=="http")].resources.requests}{"\n"}{end}'
kubectl -n vpa-lab get deployment vpa-demo-web \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="http")].resources.requests}{"\n"}'
~~~

**Kỳ vọng:** requests gốc của Pod vẫn là `cpu: 25m` và `memory: 32Mi`, trừ khi có sự thay đổi độc lập do người khác/controller khác. Pod UID có thể không đổi; một Pod bất ngờ bị restart vì node/probe/rollout cũng không nên tự quy cho VPA Off.

**PASS lab cơ sở** khi:

1. Deployment/Service/client hoạt động với data giả.
2. VPA object ở `Off` đúng targetRef và resourcePolicy.
3. Recommendation có thể được đọc **nếu metrics đủ**; nếu chưa, ghi PENDING có bằng chứng thay vì ghi PASS phần khuyến nghị.
4. Không có bằng chứng VPA Off tự sửa Pod requests hoặc evict Pod để apply.

## 14. Nhánh tùy chọn: áp recommendation qua Initial khi tạo Pod mới

**Chỉ thực hiện khi** lab cơ sở đã ổn định, VPA có recommendation hợp lệ, admission controller thực tế hoạt động, bạn có quyền thay VPA và Deployment **của chính namespace lab**, cùng với quyền chấp thuận một rolling restart. Nhánh này không cài controller hoặc thay quota/global webhook.

### 14.1. Xác minh không có autoscaler khác xung đột

~~~bash
kubectl -n vpa-lab get hpa
kubectl -n vpa-lab get verticalpodautoscalers.autoscaling.k8s.io
kubectl -n vpa-lab get poddisruptionbudgets.policy
kubectl -n vpa-lab get resourcequota,limitrange
kubectl auth can-i patch verticalpodautoscalers.autoscaling.k8s.io -n vpa-lab
kubectl auth can-i patch deployments.apps -n vpa-lab
~~~

Đảm bảo chỉ VPA lab chọn target, không có HPA CPU/memory utilization cùng thao tác trên Deployment, và Pod mới vẫn có resources **hợp lệ**:

~~~text
Deployment original limits:
  cpu: 500m, memory: 512Mi
VPA resourcePolicy.maxAllowed:
  cpu: 250m, memory: 256Mi
ControlledValues: RequestsOnly

Ở đây requests đề xuất trong bounds vẫn thấp hơn limits gốc.
Tuy nhiên namespace LimitRange/Quota và scheduling vẫn cần kiểm tra.
~~~

### 14.2. Đổi VPA sang Initial (chỉ lab được phép)

~~~bash
# CHỈ DÙNG TRÊN VPA DO BẠN TẠO TRONG NAMESPACE LAB
kubectl -n vpa-lab patch verticalpodautoscaler vpa-demo-web \
  --type=merge \
  -p '{"spec":{"updatePolicy":{"updateMode":"Initial"}}}'
kubectl -n vpa-lab get verticalpodautoscaler vpa-demo-web \
  -o jsonpath='{.spec.updatePolicy.updateMode}{"\n"}'
~~~

**Sau bước này, VPA Initial không tự evict các Pod cũ**. Nếu không có recommendation/admission controller, việc tạo Pod mới có thể giữ resource requests cũ.

### 14.3. Chủ động rollout Deployment lab để tạo Pod mới

~~~bash
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid
kubectl -n vpa-lab rollout restart deployment/vpa-demo-web
kubectl -n vpa-lab rollout status deployment/vpa-demo-web --timeout=180s
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.containers[?(@.name=="http")].resources.requests}{"\n"}{end}'
~~~

Từ các kết quả:

- **UID mới** chứng minh rollout đã tạo Pod mới, không chứng minh VPA tự thực hiện.
- Request của Pod mới **có thể khác** 25m/32Mi nếu VPA admission đã áp recommendation; nếu vẫn như cũ, cần kiểm tra targetRef, status recommendation, webhook, policy, Event và controllers.
- Deployment template vẫn có thể ghi **25m/32Mi**; đó không tự là lỗi. So Pod spec với Deployment template và VPA status.
- Nếu Pod Pending sau rollout, kiểm tra node capacity, quota/LimitRange, requests và webhook; không tự tăng node quota.

### 14.4. Đưa VPA trở lại Off sau khi quan sát

~~~bash
kubectl -n vpa-lab patch verticalpodautoscaler vpa-demo-web \
  --type=merge \
  -p '{"spec":{"updatePolicy":{"updateMode":"Off"}}}'
kubectl -n vpa-lab get verticalpodautoscaler vpa-demo-web \
  -o jsonpath='{.spec.updatePolicy.updateMode}{"\n"}'
~~~

**Đổi về Off không tự hạ requests của những Pod đã nhận sizing mới.** Off chỉ ngừng việc áp tự động do VPA trong tương lai. Muốn quay lại requests từ Deployment template, cần quyết định tạo lại Pod theo rollout có kiểm soát (và kiểm tra policy/admission sau khi Off), không xóa Pod vô tội vạ.

### 14.5. Khi nào không chạy nhánh Initial?

- Recommendation chưa có hoặc thiếu metrics history.
- Admission webhook bị lỗi, chưa kiểm tra TLS hoặc cluster chưa hỗ trợ mode.
- Namespace có policy hạn chế Pod creation mà không rõ nguyên nhân.
- Chỉ có một replica ứng dụng thật, không có downtime budget.
- Pod có dữ liệu duy nhất trong `emptyDir`/writable layer.
- Có HPA hoặc operator khác đồng thời thay sizing mà chưa có thiết kế.
- Chưa có quyền tạo/rollout workload hoặc cluster là production dùng chung.

**Trong các trường hợp đó, dừng ở Off và báo bằng chứng** là kết quả hợp lệ của bài học.

## 15. Recreate và InPlaceOrRecreate: học quy trình mà không tự gây eviction

Nhánh này là **diễn tập thiết kế/quan sát**, không bật updater tự động trong lab cơ sở. Mục tiêu là hiểu **khi nào mới được áp** VPA recommendation lên các Pod đang chạy.

### 15.1. Checklist cho Recreate

| Kiểm tra | Vì sao cần |
| --- | --- |
| Workload có đủ replica Ready | Eviction có thể làm giảm serving capacity |
| Readiness phản ánh khả năng phục vụ | Không định tuyến tới Pod chưa warm-up |
| PodDisruptionBudget phù hợp | Giới hạn voluntary eviction qua luồng hỗ trợ |
| `terminationGracePeriodSeconds` và SIGTERM đúng | Graceful shutdown/drain, tránh reset |
| Có đủ node capacity cho requests mới | Tránh Pod mới Pending sau eviction |
| Chỉ có dữ liệu tạm có thể mất trên Pod | Recreate xóa writable layer/emptyDir Pod cũ |
| Có backup/PVC quy trình riêng nếu stateful | Không làm mất transaction/state |
| Recommendation/limits/LimitRange/Quota tương thích | Tránh Pod không được admission/schedule |
| Không xung đột HPA cùng resource | Tránh oscillation |
| Có alerts và rollback | Phát hiện SLO giảm và trả VPA về Off kịp thời |

### 15.2. Một ví dụ mô phỏng tác động

~~~text
Deployment: 3 replicas, readiness OK, no node pressure.
VPA: Recreate, target CPU 300m / memory 768Mi.
Pod A: requests CPU 50m / memory 128Mi.

Updater có thể đánh giá A cần sizing mới:
  → nếu policy/availability cho phép, yêu cầu eviction.
  → ReplicaSet tạo Pod A' qua admission controller.
  → A' có thể nhận request 300m/768Mi.
  → scheduler cần node đủ resource.
  → app readiness mới xác nhận có thể nhận traffic.

Rủi ro:
  → A' Pending nếu không node đủ;
  → app cold-start/GC trước khi Ready;
  → dữ liệu emptyDir A mất;
  → các disruption khác có thể trùng thời điểm.
~~~

Không có bước nào đòi người học **áp `updateMode: Recreate` lên cluster thật**. Nếu tổ chức muốn thử, cần canary workload riêng, metrics, PDB và quyền platform.

### 15.3. Với InPlaceOrRecreate cần kiểm tra thêm

Nếu VPA release có mode in-place:

- Xác minh API `InPlaceOrRecreate` được CRD nhận.
- Xác minh Kubernetes Pod resize và runtime/kubelet/node support.
- Xác minh resource type nào được resize và các Pod/container resize policies liên quan.
- Đọc trạng thái Pod resize, trường resources được cập nhật và metrics thật.
- Kiểm tra fallback recreate có thể xảy ra khi resize không làm được.
- Đánh giá memory shrink/grow trong JVM; heap/GC không nhất thiết thích nghi ngay như mong đợi.
- Có phương án rollback và không diễn tập trên Pod giữ dữ liệu duy nhất.

**Sự hỗ trợ của mode in-place không tự làm mọi update không gián đoạn.** Một ứng dụng JVM có thể cần restart cấu hình để thấy hiệu lực memory sizing phù hợp; một số resource changes có thể bị defer hoặc cần tạo Pod mới.

## 16. Quan sát VPA bằng bốn nguồn bằng chứng

Khi đánh giá một rollout VPA, cần thu:

1. **VPA spec/status:** targetRef, mode, resourcePolicy, target/lower/upper, conditions.
2. **Deployment/StatefulSet template:** requests/limits gốc và rollout strategy.
3. **Live Pod spec/status:** requests/limits thật, Pod UID, restartCount, readiness, Pending reasons.
4. **Metrics/sự kiện/controller logs:** usage CPU/memory, HPA status nếu có, eviction, admission webhook, scheduler, PDB và CSI nếu stateful.

### 16.1. Truy vấn read-only nhất quán

~~~bash
kubectl -n TEN_NAMESPACE get verticalpodautoscaler TEN_VPA -o yaml
kubectl -n TEN_NAMESPACE describe verticalpodautoscaler TEN_VPA
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
kubectl -n TEN_NAMESPACE get pods -l app=TEN_APP_LABEL -o wide
kubectl -n TEN_NAMESPACE get pods -l app=TEN_APP_LABEL -o yaml
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n TEN_NAMESPACE top pods
~~~

Trong cluster có nhiều Pod, `-o yaml` có thể in lượng dữ liệu lớn; dùng `jsonpath` để chọn fields cần xem, tránh đưa Secret, token hoặc annotations nội bộ vào báo cáo không được phép.

### 16.2. Một bảng so sánh đúng đối tượng

| Quan sát | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `status.recommendation.containerRecommendations[].target` | VPA | Khuyến nghị sizing |
| `spec.updatePolicy.updateMode` | VPA | Quyền tự áp của VPA |
| `spec.resourcePolicy.containerPolicies` | VPA | CPU/memory scope, min/max, requests/limits behavior |
| `spec.template.spec.containers[].resources` | Deployment | Requests/limits trong desired Pod template |
| `spec.containers[].resources` | Pod | Resources **thật được Pod khai báo** |
| `metadata.uid` | Pod | Nhận biết Pod mới sau recreate/rollout |
| `status.containerStatuses[].restartCount` | Pod | Restart **container trong Pod**, khác Pod replacement |
| `kubectl top`/observability | Metrics | Usage thực, không phải request |
| `get hpa -o yaml` | HPA | Replica scaling, metric target và status |
| `Events`/controller logs | Hệ thống | Lý do eviction/Pending/admission failure |

Nếu VPA `target` đã tăng nhưng live Pod requests chưa đổi, trước hết xem `updateMode`, đã có Pod mới chưa, admission/updater health và chính sách bounds; không vội kết luận lỗi.

## 17. Chẩn đoán VPA không tạo khuyến nghị hoặc không áp dụng được

Một câu “VPA không hoạt động” có thể là **CRD vắng mặt**, **recommender không có usage**, **updater không được phép evict**, **webhook không mutate**, **Pod mới không schedule** hoặc **recommendation không tốt cho ứng dụng**.

~~~mermaid
flowchart TD
    A["VPA không có tác động như mong đợi"] --> B{"CRD/API có không?"}
    B -->|Không| C["Kiểm tra phiên bản, cài đặt VPA và RBAC"]
    B -->|Có| D{"status.recommendation có không?"}
    D -->|Không| E["targetRef, Pod metrics,<br/>recommender và thời gian học"]
    D -->|Có| F{"updateMode là gì?"}
    F -->|Off| G["Đúng kỳ vọng: chỉ recommendation"]
    F -->|Initial| H{"Có Pod mới qua webhook không?"}
    H -->|Không| I["Pod cũ không tự thay đổi;<br/>xem rollout/Pod creation"]
    F -->|Recreate / Auto| J["Updater, PDB, replica budget,<br/>eviction và Pod lifecycle"]
    F -->|InPlaceOrRecreate| K["API/runtime Pod resize<br/>và fallback recreate"]
    H -->|Có| L{"New Pod requests có đổi?"}
    J --> L
    K --> L
    L -->|Không| M["Admission, CRD, targetRef,<br/>resourcePolicy, webhook/TLS"]
    L -->|Có| N{"Pod mới Ready?"}
    N -->|Không| O["Node capacity, Quota, LimitRange,<br/>OOM, probes và application"]
    N -->|Có| P["Đo SLO, CPU, memory, cost;<br/>xác minh lợi ích"]
~~~

### 17.1. Tình huống: API server không nhận VerticalPodAutoscaler

~~~text
error: no matches for kind "VerticalPodAutoscaler"
in version "autoscaling.k8s.io/v1"
~~~

Hướng kiểm tra:

~~~bash
kubectl api-resources --api-group=autoscaling.k8s.io
kubectl get crd verticalpodautoscalers.autoscaling.k8s.io
kubectl get crd verticalpodautoscalers.autoscaling.k8s.io -o yaml
~~~

Nếu CRD thiếu, nhờ đội platform cài release VPA được phê duyệt. Nếu CRD có nhưng served versions không khớp manifest, điều chỉnh theo API version của bản cài. Nếu bị `Forbidden`, giải quyết RBAC; không tự tạo CRD/cấp quyền cluster-wide.

### 17.2. Tình huống: VPA tồn tại nhưng `status.recommendation` rỗng

Các nguyên nhân có thể gồm:

- `spec.targetRef` không đúng API group/kind/name hoặc workload không có Pod.
- Recommender không chạy hoặc không có quyền đọc Pods/metrics/ghi status.
- Metrics pipeline chưa có usage samples hoặc đã bị gián đoạn.
- Pod vừa tạo, history/confidence chưa đủ.
- Workload có Pod thường xuyên chết trước khi có sample.
- Container name khác `resourcePolicy.containerPolicies[].containerName` mong đợi.
- VPA target xung đột hoặc cấu hình resource policy không hợp lệ theo version.

Kiểm tra lần lượt:

~~~bash
kubectl -n TEN_NAMESPACE get verticalpodautoscaler TEN_VPA -o yaml
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE top pods
~~~

Nếu logs hệ thống cần thiết, đội platform xem đúng namespace/Deployment của **recommender**. Không lấy `kubectl top` thành công làm kết luận đủ history.

### 17.3. Tình huống: Initial mode nhưng Pod không đổi requests

Các câu hỏi:

1. Bạn đang xem **Pod cũ hay Pod mới**? `Initial` chỉ có cơ hội mutate khi tạo Pod.
2. Admission webhook của VPA có được gọi trong cluster không?
3. VPA có targetRef match Deployment/Pod chính xác không?
4. Recommender có recommendation hợp lệ lúc Pod được tạo không?
5. `resourcePolicy` có exclude container hoặc resource không?
6. Requests được đề xuất có nằm trong LimitRange/Quota/limits hợp lệ không?
7. Có MutatingWebhookConfiguration khác tác động và vấn đề admission ordering/failurePolicy không?

Nếu VPA Off được chuyển sang Initial **sau khi Pod được tạo**, Pod cũ vẫn mang requests cũ là bình thường.

### 17.4. Tình huống: Recreate mode mà Pod không bị thay

Không phải cứ target khác request là phải eviction tức thì. Có thể:

- Difference chưa đủ lớn/không vượt ngưỡng thay đổi của updater.
- PDB không cho voluntary eviction.
- Workload ít replica, updater có chính sách bảo vệ min replicas.
- Pod đang Pending/terminating hoặc controller không thể tạo thay thế.
- Updater không có quyền gọi Eviction API hoặc logs báo lỗi.
- VPA resourcePolicy đã giới hạn sizing và updater thấy không cần can thiệp.
- Cluster thiếu node capacity, controller chọn không tiến hành hoặc Pod mới không schedule.

**Không tự xóa Pod để “bắt VPA chạy”.** Xóa Pod thủ công làm mất khả năng quan sát nguyên nhân updater không hành động và có thể phá availability/data.

### 17.5. Tình huống: admission webhook lỗi TLS

Mẫu vấn đề:

~~~text
failed calling webhook ...
x509: certificate signed by unknown authority
no endpoints available for service ...
context deadline exceeded
~~~

Hướng điều tra dành cho platform:

- Kiểm tra Service/endpoints của admission controller, Pod logs/readiness.
- Kiểm tra certificate SAN, CA bundle và rotation.
- Kiểm tra network path API server → webhook Service.
- Xem đúng MutatingWebhookConfiguration, selector và timeout/failurePolicy.
- Không tự chuyển `failurePolicy` hoặc tắt webhook toàn cluster để giúp một namespace lab.

Nếu webhook lỗi ở chế độ fail-closed, workload Pod creation có thể bị chặn; cần incident response và rollback của đội chịu trách nhiệm controller.

### 17.6. Tình huống: Pod mới Pending hoặc admission từ chối

~~~bash
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n TEN_NAMESPACE get resourcequota,limitrange
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
~~~

Kiểm tra:

- Requests mới có lớn hơn node allocatable không?
- Pod có node affinity, taint/toleration, topology spread hoặc storage topology constraints?
- Namespace requests/quota có bị vượt bởi số replica+surge?
- Request mới có vượt limit cũ nếu VPA chỉ điều khiển RequestsOnly?
- Admission có giới hạn min/max request, request-to-limit ratio?
- Node autoscaler có thể tăng capacity hay đã chạm quota/giới hạn pool?

Không kết luận “khuyến nghị VPA sai” chỉ từ `Pending`; có thể recommendation hợp lý nhưng cluster capacity chưa phù hợp. Ngược lại, nếu recommendation đòi Pod lớn bất thường, cần review VPA bounds và application usage.

### 17.7. Tình huống: tài nguyên được áp nhưng SLO xấu hơn

Khi memory request tăng, Pod có thể được scheduler đặt trên node khác hoặc làm giảm density; startup có thể kéo dài. Khi CPU limit bị thay, throttling có thể thay. Khi updater Recreate, request đang chạy có thể bị cắt nếu app không graceful.

Đánh giá:

- p95/p99 latency, error rate, retry rate.
- CPU throttling, RSS/cgroup memory, OOMKilled, GC pauses.
- Pod readiness, rollout/event timeline, container restarts.
- Node capacity, autoscaler actions, quota pressure và cost.
- Scheduler Pending, PDB constraints, number of available replicas.

**VPA đạt target không tương đương đạt mục tiêu hiệu năng.** Nếu SLO xấu hơn, đổi VPA về Off theo runbook, ngừng auto-update, điều tra và rollback Pod/template nếu cần.

## 18. Ma trận triệu chứng và hướng xử lý

| Triệu chứng | Lớp cần kiểm tra trước | Bằng chứng |
| --- | --- | --- |
| `kubectl get vpa` không nhận resource type | VPA CRD/served versions | `api-resources`, `get crd` |
| `Forbidden` khi đọc/tạo VPA | RBAC namespace/cluster | `kubectl auth can-i`, audit |
| VPA object có nhưng không có recommendation | Recommender/metrics/targetRef | VPA status, workload Pod list, metrics logs |
| Recommendation chỉ có cho một container | `containerPolicies`, Pod container names | VPA status, Deployment spec |
| `uncappedTarget` cao hơn `target` | Policy bounds hoặc recommendation logic | `minAllowed`/`maxAllowed`, recommender |
| `kubectl top` hiện số rất thấp, VPA target cao | Khác snapshot vs history/peaks | History window, usage metrics |
| Off mode nhưng Pod requests không thay | **Đúng kỳ vọng** | `spec.updateMode: Off` |
| Initial mode nhưng Pod cũ không đổi | **Đúng kỳ vọng** | Pod UID/creationTimestamp |
| Initial mode, Pod mới không được mutate | Webhook/target/policy/metrics | Pod spec vs VPA recommendation, admission logs |
| Recreate mode không evict | PDB, updater, thresholds, minReplicas, RBAC | Updater logs/events, PDB status |
| Pod bị replace liên tục | VPA update cadence, workload instability | Eviction events, request history, app crashes |
| VPA webhook lỗi x509 | Certificate/CA/configuration | Webhook errors, TLS rotation |
| Pod Pending sau recommendation lớn | Scheduler, quota, node capacity | `describe pod`, `Insufficient cpu/memory` |
| Admission từ chối resource values | LimitRange, ResourceQuota, req > limit | Pod creation events/rejection |
| HPA replica dao động khi VPA tăng CPU request | HPA utilization feedback | HPA status/metrics + VPA requests |
| JVM vẫn OOMKilled sau sizing | Limit/native memory/tmpfs/memory leak | Container lastState, heap/native telemetry |
| CPU throttling cao dù request tăng | CPU limit quá thấp hoặc CPU saturation | CPU throttled metrics, limits |
| Node autoscaler không thêm node | Quota/pool/topology/affinity | Autoscaler logs, Pod scheduling Events |
| Stateful workload mất local temp khi VPA Recreate | Pod replacement/emptyDir | Pod UID, volume spec, app recovery logs |
| In-place mode không hoạt động | Version/runtime/feature support | CRD schema, resize conditions, controller logs |
| VPA target hợp lý nhưng app downtime | Eviction/readiness/draining/cold-start | Request logs, Pod UID/conditions |
| GitOps Deployment template khác Pod spec | Admission mutation | Compare Deployment template vs Pod requests |
| VPA status cũ sau metrics outage | Recommender/metrics availability | status timestamps/logs/metrics pipeline |

## 19. Quy trình triển khai VPA vào production

Một phương án giảm rủi ro chia thành **các pha kiểm soát độc lập**, thay vì chuyển thẳng từ “chưa có VPA” sang “tự evict production Pods”.

### 19.1. Pha 0 — Inventory và chọn workload phù hợp

1. Lập danh sách Deployment/StatefulSet có CPU/memory requests quá thấp hoặc quá cao.
2. Xác định HPA, node autoscaler, KEDA, operator và các controller đang dùng.
3. Phân loại stateful/stateless, số replicas, PodDisruptionBudget và dữ liệu tạm.
4. Xác định readiness/startup/termination behavior và nguy cơ bị evict.
5. Thu số liệu usage, latency, OOM, CPU throttling, node capacity và costs đủ dài.

### 19.2. Pha 1 — Cài đặt VPA qua quy trình platform

1. Pin version tương thích và review manifests/Helm chart/CRDs/RBAC.
2. Xác minh metrics history/recommender integration.
3. Quản lý admission webhook TLS/CA rotation và failurePolicy.
4. Kiểm tra controller readiness, logs và observability.
5. Test upgrade/rollback trên cluster staging trước.

Không yêu cầu app team tự cài controller cluster-scoped nếu họ chỉ có nhiệm vụ chọn sizing cho namespace ứng dụng.

### 19.3. Pha 2 — Bắt đầu ở Off và review recommendation

- Tạo VPA `Off` chỉ target đúng workload.
- Chọn container(s) và bounds theo LimitRange/Quota/node capacity.
- Quan sát qua nhiều chu kỳ tải, bao gồm peak và background tasks.
- Đối chiếu recommendation với Pod live requests, limits và SLO.
- Ghi những tình huống `uncappedTarget` vượt policy.

Nếu application profile không ổn định hoặc metrics không đủ, **tiếp tục Off**, không “bật Auto để VPA tự học nhanh hơn”.

### 19.4. Pha 3 — Thử Initial hoặc canary sizing thủ công

Nhóm app chọn:

- **Initial mode:** Pod mới nhận sizing khi được tạo, rollout do app/platform quản lý.
- **Thủ công:** sửa resource requests/limits trong GitOps template theo recommendation đã review.

Test 1–2 workload ít rủi ro trước. Đo scheduling, HPA interactions, JVM memory, cost và rollback. Nếu Pod mới không Ready, chuyển VPA về Off và rollback manifests theo quy trình.

### 19.5. Pha 4 — Chỉ cân nhắc Recreate/in-place sau khi có SLO và capacity

Điều kiện tối thiểu:

- Controller version hỗ trợ mode.
- Replica readiness và PDB phù hợp.
- Không có local state không thể mất.
- Requests/limits/bounds không xung đột Quota/LimitRange.
- Node capacity có thể chứa Pod sau update.
- Có alert cho eviction rate, Pending, OOM, latency và availability.
- Có rollback rõ, ownership và maintenance schedule.

**Đừng biến Recreate thành mặc định cho mọi Pod trong cluster**. Các Pod stateful, singleton, batch chạy dài và có startup/termination tốn kém cần đánh giá riêng.

### 19.6. Pha 5 — Vận hành thường xuyên

Định kỳ đối chiếu:

- Usage thực vs requests/limits.
- VPA recommendation target/bounds/uncappedTarget.
- Tần suất Pod replacement/resize.
- HPA replicas và metrics; node autoscaler actions.
- PDB status và error budget.
- Cost/efficiency, cold-start, OOM/GC và request SLO.

Mục tiêu là **quyền điều khiển có thể giải thích, đo được và rollback được**, không phải luôn giảm CPU/memory request bằng mọi giá.

## 20. Những hiểu lầm thường gặp về VPA

**“VPA là tính năng mặc định trong Kubernetes như HPA.”** Không nên mặc định; phải kiểm tra CRDs và các controller VPA đã được cài.

**“Tạo CustomResource VPA là có recommendation.”** Không. Recommender và metrics source phải hoạt động.

**“Có metrics-server thì chắc chắn VPA hoạt động.”** Không. Còn recommender RBAC/history, webhook, updater và targetRef.

**“VPA và HPA đều chỉ tăng số replica.”** Không. VPA sizing requests, HPA replica count.

**“VPA target.cpu chính là CPU usage hiện tại.”** Không. Nó là recommendation từ history/logic/policy.

**“target.memory nghĩa là container đã request giá trị đó.”** Không. Phải đọc live Pod resources riêng.

**“Off mode khiến recommender ngừng chạy.”** Không. Off cho phép khuyến nghị nhưng không tự áp vào Pod.

**“Off mode ngăn mọi Pod restart.”** Không. Nó chỉ ngăn VPA tự can thiệp theo mode này.

**“Initial mode tự chỉnh Pod đang chạy ngay khi target đổi.”** Không. Nó áp khi Pod **được tạo mới** qua admission phù hợp.

**“Recreate chỉ sửa một field, không cần thay Pod.”** Không. Updater có thể yêu cầu eviction/replacement để áp requests mới.

**“Auto luôn là kiểu resize không gián đoạn tốt nhất.”** Không. Behavior phụ thuộc release và thường cần xem recreate semantics.

**“InPlaceOrRecreate bảo đảm không bao giờ evict.”** Không. Có thể fallback recreate và phụ thuộc runtime/version.

**“Nếu recommendation tăng memory thì OOM chắc chắn hết.”** Không. Memory limits, JVM native/heap, leaks và node pressure vẫn quan trọng.

**“CPU request là CPU limit.”** Không. Requests và limits có ý nghĩa khác.

**“RequestsOnly luôn hợp lệ dù target cao hơn limits.”** Không. Resource specs có thể không hợp lệ hoặc mutation phải bị ràng buộc.

**“minAllowed/maxAllowed bảo đảm application đạt SLO.”** Không. Chúng là chính sách giới hạn VPA, không phải performance guarantee.

**“Mỗi lần target thay đổi sẽ evict ngay Pod.”** Không. Updater có các điều kiện quyết định theo version/policy.

**“Bật VPA Recreate sẽ không mất dữ liệu trong emptyDir.”** Không. Pod replacement tạo emptyDir mới.

**“PodDisruptionBudget bảo đảm app không downtime dưới mọi trường hợp.”** Không. Chỉ bảo vệ những voluntary disruptions phù hợp, không thay readiness/HA.

**“Deployment maxUnavailable=0 đủ chặn mọi eviction của VPA.”** Không thể suy như vậy; eviction/PDB được xử lý riêng.

**“VPA sẽ tự cấp RAM nếu node đã đầy.”** Không. Cần node autoscaling/capacity.

**“VPA với HPA theo CPU utilization luôn ổn định.”** Không. VPA thay CPU requests làm đổi mẫu số HPA.

**“VPA không thể kết hợp HPA dưới bất kỳ hình thức nào.”** Quá tuyệt đối. Có thể phối hợp theo external/custom metrics hoặc tài nguyên khác nhau khi đã thiết kế và kiểm thử.

**“Pod Pending sau VPA chứng minh recommender sai.”** Không nhất thiết; kiểm tra quota/affinity/node capacity.

**“Admission controller sửa Deployment template.”** Thường nó mutate Pod lúc admission; template có thể giữ requests gốc.

**“Thêm VPA là cách chữa memory leak.”** Không. VPA có thể đưa ra số cao hơn, nhưng leak cần sửa.

**“Chỉ nhìn kubectl top là đủ chọn VPA bounds.”** Không. Cần history, SLO, peak, node capacity và workload behavior.

**“VPA Off không cần kiểm tra lộ trình metrics.”** Nếu muốn recommendation có ý nghĩa, recommender/metrics vẫn phải hoạt động.

**“Quay VPA về Off sẽ ngay lập tức hoàn nguyên resource của Pod.”** Không. Pod đã nhận sizing cần lifecycle/rollout riêng.

**“Có VPA recommendation là có thể bật Recreate trên StatefulSet một replica.”** Không. Downtime, PVC, quorum, termination và storage cần đánh giá.

## 21. Bài tập tự đánh giá

1. HPA thay đổi đại lượng gì, còn VPA đưa ra khuyến nghị/điều chỉnh đại lượng gì? Nêu ví dụ lựa chọn đúng.
2. Một cluster chạy Kubernetes nhưng lệnh `kubectl get verticalpodautoscaler` báo “resource type not found”. Các khả năng liên quan CRD và VPA installation là gì?
3. VPA CRD đã tồn tại, nhưng `status.recommendation` trống. Nêu ít nhất năm thành phần/thông tin cần kiểm tra.
4. Recommender, updater và admission controller có trách nhiệm riêng như thế nào?
5. Vì sao admission controller có thể thay CPU/memory resources ở Pod mới nhưng Deployment template vẫn giữ giá trị cũ?
6. `spec.targetRef` phải trỏ tới đối tượng nào khi VPA muốn phân tích Deployment `orders-api`?
7. Trong VPA `Off`, có thể đọc `status.recommendation` không? Nó có tự evict Pod để áp sizing mới không?
8. Trong VPA `Initial`, khi recommendation mới xuất hiện, Pod đã chạy từ trước có tự đổi requests ngay không?
9. Với `Recreate`, VPA updater có thể tác động tới Pod bằng cơ chế nào và vì sao cần readiness/PDB?
10. Có thể cam kết `InPlaceOrRecreate` hoạt động trên mọi cluster Kubernetes không? Vì sao?
11. Vì sao `Auto` không nên được giải thích là “VPA luôn tự chọn cách cập nhật zero-downtime”?
12. `target`, `lowerBound`, `upperBound` và `uncappedTarget` khác nhau thế nào trong VPA status?
13. VPA target là CPU 300m/memory 600Mi, nhưng live Pod request vẫn 100m/128Mi. Nêu ít nhất ba lý do hợp lệ.
14. `maxAllowed.memory: 1Gi` có bảo đảm Pod không OOM không? Điều kiện nào khác phải kiểm tra?
15. `RequestsOnly` với memory request recommendation 512Mi và memory limit cũ 256Mi có rủi ro gì?
16. VPA có quyền điều chỉnh CPU/memory theo `controlledResources`. Làm thế nào để loại trừ container sidecar không muốn thay sizing?
17. HPA theo CPU utilization có thể dao động ra sao khi VPA điều chỉnh CPU requests của cùng workload?
18. Một cách phối hợp HPA/VPA ít xung đột trực tiếp hơn là gì?
19. Nếu VPA tăng request một Pod từ 256Mi lên 4Gi nhưng mọi node phù hợp chỉ còn 1Gi, điều gì có thể xảy ra?
20. Node autoscaler có luôn giải quyết Pod Pending do VPA tăng requests không? Nêu hai ngoại lệ.
21. ResourceQuota và LimitRange có thể ngăn VPA admission áp resource values như thế nào?
22. PodDisruptionBudget có bảo đảm không downtime khi Recreate không? Vì sao?
23. Pod có `emptyDir` chứa cache/session. Tại sao việc VPA updater evict Pod có thể gây tác động không mong muốn?
24. Đối với JVM, tại sao tăng memory request không đồng nghĩa hết OOM khi heap, direct buffer, native memory và tmpfs đều tiêu thụ RAM?
25. `kubectl top` hiển thị CPU 10m còn VPA target 200m. Vì sao không được kết luận hai giá trị mâu thuẫn?
26. Khi `VPA Off` được bật trên Deployment lab, dữ liệu nào nên ghi trước/sau để chứng minh không có resource mutation do VPA?
27. Vì sao khi test `Initial` nên ghi UID Pod trước rồi chủ động rollout restart **chỉ Deployment lab**?
28. Nếu VPA webhook trả lỗi `x509: certificate signed by unknown authority`, nên sửa ở lớp nào và ai nên chịu trách nhiệm?
29. Một VPA `Recreate` không evict Pod dù target khác requests. Vì sao không nên xóa Pod bằng tay để “buộc nó cập nhật”?
30. Nêu ít nhất tám bước của quy trình production từ VPA Off tới auto-update được phê duyệt.

### Gợi ý đáp án

- **Câu 1:** HPA đổi replicas; VPA khuyến nghị/điều chỉnh CPU/memory requests theo container. HPA hợp khi service scale-out; VPA hợp khi need rightsizing.
- **Câu 2:** CRD chưa cài/không serve API version hoặc discovery/RBAC gặp vấn đề; cần kiểm tra `api-resources`/CRD và platform installation.
- **Câu 3:** targetRef, tồn tại Pod, container name, metrics/recommender source, recommender health/RBAC, thời gian học/history, VPA CRD schema/status conditions.
- **Câu 4:** recommender phân tích usage và ghi recommendation; updater đánh giá thay Pod/resize khi mode cho phép; admission controller điều chỉnh resources Pod mới theo policy.
- **Câu 5:** Pod admission mutation diễn ra trên Pod object, không phải nhất thiết sửa `Deployment.spec.template`.
- **Câu 6:** `apiVersion: apps/v1`, `kind: Deployment`, `name: orders-api`, cùng namespace với VPA.
- **Câu 7:** có nếu metrics đủ; Off không tự evict/resize hoặc áp recommendation qua VPA.
- **Câu 8:** không; Initial áp vào Pod được tạo mới qua admission phù hợp.
- **Câu 9:** có thể dùng Eviction API để controller tạo Pod mới và admission áp sizing; cần giữ replica Ready, graceful shutdown và PDB phù hợp.
- **Câu 10:** không; phải có VPA version/CRD, Kubernetes Pod resize, kubelet/runtime/feature support và khả năng fallback.
- **Câu 11:** `Auto` có behavior lịch sử/phiên bản; không cam kết zero-downtime hay tự chọn chiến lược tối ưu.
- **Câu 12:** target là mục tiêu khuyến nghị; lower/upper là biên tham khảo; uncappedTarget phản ánh mục tiêu trước một số giới hạn policy.
- **Câu 13:** Off/Initial chưa có Pod mới, updater chưa hành động do PDB/thresholds, admission chưa mutate, metrics chưa sẵn sàng hoặc Pod cũ.
- **Câu 14:** không; memory limit, memory leak/native memory, node pressure và app SLO vẫn cần kiểm tra.
- **Câu 15:** request > limit không hợp lệ, admission/resource policy có thể không áp như kỳ vọng hoặc Pod creation thất bại.
- **Câu 16:** đặt `containerPolicies` theo tên app, và `mode: "Off"` cho sidecar theo schema/implementation tương ứng.
- **Câu 17:** CPU request tăng làm tỷ lệ usage/request giảm dù usage chưa đổi; HPA có thể scale down, làm tải/Pod tăng rồi dao động.
- **Câu 18:** HPA scale theo external/custom metric tách request denominator; VPA chỉ đổi resource không được HPA dùng; phải test tính ổn định.
- **Câu 19:** Pod mới có thể Pending do Insufficient memory, làm giảm available replicas nếu Pod cũ bị evict trước.
- **Câu 20:** không; pool không có node đủ lớn, quota/max nodes/topology/taints không phù hợp hoặc autoscaler không được cài.
- **Câu 21:** requests/limits mới vượt hard quota, min/max hoặc ratio của LimitRange, dẫn tới admission rejection.
- **Câu 22:** không; PDB hạn chế một số voluntary evictions, không thay readiness, chống node failure hay app bugs.
- **Câu 23:** Pod replacement mất emptyDir/writable layer, có thể mất session, uncommitted output hoặc cache warm-up.
- **Câu 24:** request chỉ ảnh hưởng scheduling/accounting; OOM gắn memory limit/cgroup, còn heap/native/tmpfs có thể vượt limit.
- **Câu 25:** `top` là snapshot usage, recommendation dùng history/peak/policy; còn request là đại lượng thứ ba.
- **Câu 26:** VPA mode/status, Deployment template, live Pod requests, Pod UID, readiness/events và metrics.
- **Câu 27:** UID chứng minh Pod thay thế; `Initial` không tự mutate Pod cũ, và chỉ rollout lab tránh downtime production.
- **Câu 28:** admission webhook TLS/CA bundle/certificate rotation thuộc trách nhiệm platform/controller owner, không bypass TLS toàn cluster.
- **Câu 29:** che nguyên nhân updater không hành động (PDB/thresholds/RBAC/capacity) và có thể phá availability hoặc local data.
- **Câu 30:** inventory workload; xác minh CRD/controllers/metrics/RBAC/TLS; thu history; tạo Off; review bounds/limits/SLO; canary Initial/thủ công; kiểm tra HPA/PDB/capacity/quota; rollout có monitor; chỉ bật Recreate/in-place khi hỗ trợ; có rollback và audit.

## 22. Checklist trước khi áp dụng recommendation

| Hạng mục | Phép kiểm chứng hoặc quyết định |
| --- | --- |
| Đúng cluster/namespace | `kubectl config current-context`, owner namespace |
| VPA CRD/API được cài | `kubectl api-resources --api-group=autoscaling.k8s.io` |
| Phiên bản tương thích | VPA release/CRD/Kubernetes/runtime/CSI theo hạ tầng |
| Recommender hoạt động | Recommendation có nguồn metrics/history và đủ samples |
| Updater hoạt động nếu cần | Logs/Events/eviction behavior/permissions |
| Admission controller hoạt động nếu cần | Webhook Service/TLS/CA/failurePolicy đúng |
| TargetRef chính xác | API version/kind/name/namespace của workload |
| Không có VPA conflict target | Xác định một nguồn quyền sizing cho workload |
| UpdateMode được khai báo tường minh | Off/Initial/Recreate/Auto/InPlaceOrRecreate theo hỗ trợ |
| ResourcePolicy đúng container | Container name/wildcard/mode, controlledResources |
| Bounds theo SLO và node | `minAllowed`/`maxAllowed` không quá rộng/hẹp |
| Requests và limits tương thích | Không có request > limit, CPU throttling/OOM được xét |
| Quota/LimitRange hợp lệ | Resource requests mới trong namespace budget |
| HPA interaction được kiểm soát | Không feedback xấu của HPA utilization trên cùng requests |
| Node capacity đủ | Scheduler, allocatable, CA/node pool/quota/topology |
| Readiness/termination đúng | Startup, SIGTERM, drain, graceful shutdown |
| PDB/replica budget phù hợp | Tránh disruption ngoài mục tiêu |
| Dữ liệu tạm có thể mất | emptyDir/writable layer không lưu output duy nhất |
| Stateful workload có recovery path | PVC, replication/quorum/fencing, backup/restore |
| Java memory profile đã hiểu | Heap, metaspace, direct buffers, stacks, tmpfs |
| Metrics/SLO đo được | Latency, errors, OOM, throttling, Pending, cost |
| Change ownership rõ | Platform vs application, review và audit trail |
| Có rollback | VPA Off, GitOps template revert, rollout có kiểm soát |
| Đã thử trên staging | Không kích hoạt eviction production làm phép kiểm đầu |

## 23. Dọn dẹp lab an toàn

**Chỉ dọn những đối tượng bạn tạo trong namespace `vpa-lab`.** Trước tiên kiểm tra:

~~~bash
kubectl config current-context
kubectl -n vpa-lab get verticalpodautoscalers.autoscaling.k8s.io
kubectl -n vpa-lab get deployments,pods,services
kubectl -n vpa-lab get pvc
kubectl -n vpa-lab get secrets,configmaps
~~~

Nếu namespace lab là **namespace dùng chung**, không xóa namespace. Chỉ xóa VPA và resources đúng tên:

~~~bash
kubectl -n vpa-lab delete verticalpodautoscaler vpa-demo-web --ignore-not-found
kubectl -n vpa-lab delete deployment vpa-demo-web --ignore-not-found
kubectl -n vpa-lab delete pod vpa-demo-client --ignore-not-found
kubectl -n vpa-lab delete service vpa-demo-web --ignore-not-found
~~~

Nếu VPA CRD **không có**, dòng xóa VerticalPodAutoscaler có thể trả lỗi nhận diện resource type dù có `--ignore-not-found`; bỏ qua dòng đó khi chưa cài API, không tạo CRD chỉ để dọn.

Nếu `vpa-lab` **do bạn tạo riêng**, không còn đối tượng khác cần giữ và được phép xóa, có thể dọn namespace:

~~~bash
kubectl delete namespace vpa-lab
~~~

**Không xóa namespace dùng chung.** Xóa namespace có thể dọn nhiều resources không được liệt kê bởi `kubectl get all`, bao gồm PVC/Secret/CustomResources. Bài lab không yêu cầu chỉnh/xóa CRDs, ClusterRoles, ClusterRoleBindings, MutatingWebhookConfigurations, metrics-server, VPA controller Deployments hay namespace platform — chúng là **hạ tầng cluster-wide** thuộc đội platform.

### 23.1. Mẫu báo cáo kết quả lab

~~~text
CONTEXT:                    <cluster thử nghiệm được phép>
NAMESPACE:                  vpa-lab
VPA_CRD_SERVED:             yes / no / unknown
RECOMMENDER_AVAILABLE:      yes / no / unknown
ADMISSION_AVAILABLE:        yes / no / unknown
TARGET_DEPLOYMENT:          vpa-demo-web
VPA_MODE_BASELINE:          Off
DEPLOYMENT_TEMPLATE_REQUEST: cpu 25m, memory 32Mi
LIVE_POD_REQUEST_BEFORE:    <giá trị thực>
RECOMMENDATION:             <target thực / pending metrics>
LIVE_POD_REQUEST_AFTER_OFF: <giá trị thực>
POD_UIDS_BEFORE/AFTER:      <UID thực nếu đã thu>
INITIAL_OPTIONAL:           pass / skipped / blocked + lý do
EXTERNAL_EFFECTS:           none expected from VPA Off
CLEANUP:                    completed / owner follow-up
RESULT:                     pass / pending metrics / blocked / failed
~~~

Không điền recommendation/Pod UID giả. Nếu chưa có metrics, ghi `PENDING_METRICS` thay vì báo VPA đã tính target. Với STEP 4, đây là **tài liệu thực hành**; chưa thực thi các lệnh trên cluster thật và chưa kết luận một cài đặt VPA cụ thể đã hoạt động.

## 24. Ghi nhớ và quy tắc vận hành

**VerticalPodAutoscaler (VPA) là một hệ thống autoscaling bổ sung cho Kubernetes**, dùng **CRD `autoscaling.k8s.io` và các thành phần recommender, updater, admission controller** để phân tích CPU/memory usage và khuyến nghị hoặc áp dụng sizing requests theo chính sách. Cluster phải có CRD/version, nguồn metrics/history, RBAC, webhook TLS và controllers phù hợp; **tạo VPA object không tự làm requests thay đổi**.

**`Off` là chế độ quan sát**, `Initial` áp sizing khi Pod **mới được tạo**, `Recreate` có thể dùng eviction để áp thay đổi lên Pod hiện có, còn `Auto`/`InPlaceOrRecreate` có hành vi và khả năng hỗ trợ phụ thuộc VPA/Kubernetes/runtime version. `target`/`lowerBound`/`upperBound`/`uncappedTarget` là **recommendations**, không phải usage hiện tại hay live requests. Quy tắc `controlledResources`, `controlledValues` và `minAllowed`/`maxAllowed` phải tương thích với limits, LimitRange, ResourceQuota, node capacity và SLO. VPA không thay HPA/Cluster Autoscaler; phối hợp VPA với HPA theo CPU/memory utilization cùng requests có thể sinh feedback không ổn định.

**Áp khuyến nghị có thể gây Pod replacement, Pending hoặc gián đoạn dịch vụ**, đặc biệt với singleton/stateful workload và dữ liệu chỉ nằm trong `emptyDir`. Cách triển khai an toàn là **quan sát bằng Off → kiểm chứng metrics và bounds → áp thủ công hoặc Initial trên staging → đo SLO/capacity → chỉ cân nhắc Recreate/in-place khi workload, controller và recovery plan thật sự sẵn sàng**. Luôn phân biệt VPA recommendation, Deployment template, live Pod resources và usage metrics; có PDB, readiness, graceful shutdown, backup và rollback. **VPA là công cụ hỗ trợ quyết định sizing dựa trên dữ liệu — không phải phép màu sửa memory leak, cấp thêm node hay bảo đảm zero-downtime.**
