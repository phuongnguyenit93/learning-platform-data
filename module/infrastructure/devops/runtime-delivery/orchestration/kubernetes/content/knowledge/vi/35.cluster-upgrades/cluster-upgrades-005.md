# Thử nâng cấp trong môi trường kiểm chứng với workload đại diện

## 1. Vì sao cần thử nâng cấp trước khi thay đổi cluster thật?

Nâng cấp Kubernetes không chỉ thay phiên bản của `kube-apiserver` và `kubelet`. Một cluster còn có CNI, CSI, CoreDNS, kube-proxy hoặc cơ chế dataplane tương đương, ingress/gateway, admission webhook, CRD/operator, autoscaler, hệ thống quan sát và các workload mang dữ liệu. Các thành phần này có lịch hỗ trợ phiên bản và phụ thuộc riêng.

Một lệnh nâng cấp báo thành công nhưng sau đó có Pod `Pending`, PVC không attach được hoặc webhook từ chối Deployment mới thì **nâng cấp chưa đạt mục tiêu vận hành**. Tương tự, một Deployment còn đủ replica nhưng mọi request đến phiên bản mới chậm gấp nhiều lần vẫn là vấn đề cần phát hiện trước production.

Trong chương **Nâng cấp cụm** của mô-đun Kubernetes, mục tiêu là xây dựng môi trường kiểm chứng (*staging/pre-production*) đủ giống production, chạy bộ workload đại diện và đo rõ mức độ tương thích, tính sẵn sàng, khả năng hội tụ về **trạng thái mong muốn (desired state)** trước và sau nâng cấp.

**Kết quả học tập:** Sau bài này, bạn có thể:

1. Xác định phạm vi nâng cấp và ma trận tương thích cần được xác nhận.
2. Chọn workload đại diện cho Deployment, StatefulSet, DaemonSet, Job/CronJob, HPA, Service, storage, RBAC và admission.
3. Thiết lập baseline về sức khỏe cluster và trải nghiệm ứng dụng; thiết kế tiêu chí đạt/trượt có số đo.
4. Chạy nâng cấp theo checkpoint, kiểm tra scheduling, networking, volume, probes, rollout và gián đoạn tự nguyện.
5. Lập báo cáo quyết định *go/no-go* và kế hoạch dự phòng dựa trên bằng chứng, không suy luận từ trạng thái `Ready` đơn lẻ.

## 2. "Workload đại diện" khác gì một Pod thử nghiệm?

Một Pod `nginx` khởi động thành công chỉ chứng minh một phần của đường chạy container. Nó không xác nhận được cơ chế đồng bộ StatefulSet, cấp volume động, PDB khi drain, quyền RBAC, webhook hay HPA. **Workload đại diện** là tập tình huống có thể kích hoạt những đường đi kỹ thuật quan trọng mà production thực sự phụ thuộc.

| Nhóm đại diện | Ví dụ cần có trong lab | Rủi ro được kiểm tra |
| --- | --- | --- |
| **Stateless API** | Deployment nhiều replica + Service + readiness/liveness/startup probes | RollingUpdate, endpoint, network, zero/low downtime |
| **Ứng dụng có dữ liệu** | StatefulSet + PVC, hoặc database thử nghiệm có backup riêng | CSI attach/mount, dữ liệu bền vững, thứ tự khởi động |
| **Tác vụ ngắn hạn** | Job và CronJob | API tạo Job, lịch chạy, service account, image pull |
| **Agent trên từng node** | DaemonSet CNI/log/monitoring hoặc agent giả lập | Pod trên node mới, phiên bản runtime, toleration |
| **Autoscaling** | Deployment + HPA với metrics API hoạt động | Resource metrics, tăng/giảm replica, độ trễ điều hòa |
| **Điều phối và policy** | Pod có requests/limits, affinity, taints/tolerations, PDB | Scheduler, drain, admission, quota |
| **Lưu lượng mạng** | HTTP/gRPC, DNS, ingress/gateway, NetworkPolicy, TLS | Service discovery, CNI/dataplane, north–south/east–west |
| **Quyền và extension** | ServiceAccount/RBAC, CRD, operator và webhook đang dùng | Authorization, API conversion, admission, reconciliation |
| **Quan sát hệ thống** | Log, Event, metric, trace và alert thử nghiệm | Phát hiện lỗi nhanh và không mất tín hiệu sau nâng cấp |

Không nhất thiết sao chép toàn bộ ứng dụng sản xuất. Chọn **mẫu tối thiểu** đại diện cho từng cơ chế có rủi ro: có workload stateful thì phải thử persistence; dùng NetworkPolicy thì phải thử cả kết nối được phép lẫn kết nối phải bị chặn; có CRD/operator thì phải kiểm tra chính chúng.

### 2.1. Chọn mẫu theo rủi ro thay vì theo số lượng Pod

Một dịch vụ có 200 replica nhưng đều là HTTP stateless cùng một template có thể chỉ cần vài replica với profile traffic phù hợp. Ngược lại, một StatefulSet một replica dùng CSI đặc thù cần kiểm tra kỹ hơn vì rủi ro dữ liệu và attach/detach cao.

Đặt câu hỏi:

- Workload nào có **RTO/RPO thấp**, dữ liệu quan trọng, giao dịch hoặc traffic liên tục?
- Workload nào sử dụng **API sắp bị loại bỏ**, feature gate, CNI/CSI/ingress riêng hoặc operator bên thứ ba?
- Có **PodDisruptionBudget**, topology spread, quota, affinity, taint và node pool đặc thù không?
- Có **workload khởi động chậm**, cần startup probe, init container, secret/projected volume hoặc service mesh sidecar không?
- Có công việc **batch/CronJob**, kết nối cross-namespace và phụ thuộc external service không?

Mẫu cần đủ khác biệt để tìm lỗi, đồng thời có thể tái chạy với cùng dữ liệu đầu vào và tiêu chí đánh giá.

## 3. Xác định phạm vi và đường nâng cấp

Trước khi chuẩn bị môi trường test, định nghĩa **nguồn → đích** và thành phần nào thực sự thay đổi.

```text
Môi trường: staging
Kubernetes nguồn: v1.X
Kubernetes đích: v1.(X+1) — chỉ là ký hiệu ví dụ
Control plane: kube-apiserver, controller-manager, scheduler, etcd (nếu tự quản)
Node: kubelet, kube-proxy (nếu dùng), container runtime, OS image
Add-ons: CNI, CSI, CoreDNS, ingress/gateway, metrics-server
Extensions: CRD, operators, admission webhooks
Workloads: image, Helm chart/Kustomize, PDB, HPA, NetworkPolicy, PVC
```

Không lấy ví dụ `v1.X` làm giá trị có thể chạy trực tiếp. **Đường nâng cấp được hỗ trợ** phụ thuộc phiên bản nguồn/đích, nhà cung cấp, công cụ, API đã bị loại bỏ và chính sách *version skew* hiện hành. Đặc biệt, không mặc định được nhảy qua tùy ý nhiều minor version; phải kiểm tra tài liệu chính thức của Kubernetes và distribution tại thời điểm nâng cấp.

### 3.1. Ma trận tương thích cần xác minh

| Thành phần | Cần hỏi nhà cung cấp/tài liệu nào | Cách kiểm chứng trong staging |
| --- | --- | --- |
| Control plane, kubelet và kube-proxy | Chính sách version skew, trình tự nâng cấp | Kiểm tra version thực của API/node và workload |
| Etcd | Phiên bản hỗ trợ, quorum, snapshot/restore | Đo health/quorum, kế hoạch nâng cấp tuần tự |
| CNI/dataplane | Hỗ trợ Kubernetes đích, kernel/OS, network policy | DNS, cross-node/cross-namespace, policy, traffic |
| CSI/storage backend | Hỗ trợ kubelet/CSI APIs, volume expansion/snapshot | PVC provision, mount, write/read, reschedule |
| CoreDNS | Version/add-on tương thích và cấu hình Corefile | Service DNS, External DNS, query latency |
| Ingress/Gateway/Load balancer | Controller release, API objects và TLS | Routing, health probe, certificate, 4xx/5xx |
| Admission webhooks | AdmissionReview versions, TLS, `failurePolicy`, timeout | Tạo/sửa object mẫu và quan sát admission |
| CRDs/operators | `served/storage` versions, conversion webhook, controller image | List/create/reconcile đối tượng tùy biến |
| Autoscaling/monitoring | Metrics API, Custom/External Metrics APIs, adapter | `kubectl top`, HPA scale, dashboard và alert |

**Ghi rõ kết quả từng dòng:** `Supported` có bằng chứng tài liệu/kiểm thử, `Needs upgrade`, `Blocked` hoặc `Unknown`. "Không có thông báo lỗi" không phải bằng chứng tương thích khi chưa kích hoạt đường thực thi liên quan.

### 3.2. Rà soát API không còn được hỗ trợ

Kubernetes có thể loại bỏ phiên bản API cũ của một resource hoặc thay đổi hành vi mặc định giữa các bản phát hành. Với mỗi manifest thực tế được quản lý bởi GitOps/Helm:

- Kiểm tra `apiVersion`, các trường đã deprecated và feature gate được sử dụng.
- Kiểm tra **rendered manifests**, không chỉ giá trị trong chart; một chart có thể tạo resource khác với template nguồn theo giá trị môi trường.
- Kiểm tra tài nguyên đang tồn tại trong cluster và các CRD do operator tạo.
- Thử **server-side dry run** với API đích, sau đó thử create/update thật trên đối tượng kiểm chứng vì dry run không chạy hết vòng đời controller.
- Quan sát admission webhook và conversion webhook; một lỗi do webhook có thể khiến Pod mới không được tạo dù Pod cũ vẫn tiếp tục chạy.

Ví dụ:

```bash
kubectl --context staging get --raw /version
kubectl --context staging api-resources

# Chỉ thử với manifest đã được render và rà soát tại môi trường staging.
kubectl --context staging --namespace upgrade-test \
  apply --dry-run=server -f rendered-test.yaml
```

`rendered-test.yaml` là file minh họa và phải tồn tại trước khi chạy. Dry-run gửi request tới API Server/admission; tùy webhook có khai báo side effects hay không, request có thể bị từ chối. **Dry-run thành công không chứng minh scheduler, CSI hoặc ứng dụng chạy thành công**.

## 4. Thiết kế môi trường kiểm chứng đủ tương đồng

Đừng sao chép production một cách máy móc; hãy giữ tương đồng các **đặc tính tạo ra rủi ro nâng cấp**.

| Thuộc tính | Mức tương đồng mong muốn |
| --- | --- |
| Kubernetes/distribution | Cùng distribution, đường upgrade, cấu hình API, admission |
| Node pool | Cùng OS/architecture, runtime, kubelet, kernel/CNI mode khi có thể |
| Control plane/etcd | Cùng topology HA hoặc mô phỏng đúng giới hạn quorum/failover |
| Network | CNI, kube-proxy/eBPF mode, DNS, ingress/gateway, NetworkPolicy |
| Storage | Cùng CSI driver/StorageClass/access mode/volume topology |
| Security | RBAC, Pod Security Admission, service accounts, webhook/policy |
| Add-ons | Cùng họ/version tương thích của metrics, autoscaler, log/trace agents |
| Workload manifests | Cùng kiểu Deployment/StatefulSet/PDB/HPA/probes và feature flags quan trọng |
| Load profile | Lưu lượng, concurrency, số replica và đặc điểm I/O đã được thu nhỏ có chủ đích |

Ví dụ, nếu production có ba availability zone nhưng staging chỉ có một, bài test không thể kết luận về *topology spread* và failover zone. Nếu production dùng network file system nhưng staging dùng `hostPath`, bài test không xác nhận CSI attach/detach. Các khác biệt phải được ghi thành **giới hạn bằng chứng**, không tự suy đoán chúng vô hại.

### 4.1. Dữ liệu kiểm thử phải an toàn

- Dùng dữ liệu **giả/tổng hợp** hoặc dữ liệu đã khử định danh theo quy trình được phê duyệt; không sao chép Secret production vào lab.
- Dùng token và tài khoản test có quyền tối thiểu; tách external API thật khỏi traffic thử nghiệm.
- Nếu cần hệ thống bên ngoài, dùng sandbox hoặc fake dependency có hành vi latency/error tương ứng.
- PVC test phải có backup/snapshot và vòng đời riêng; không dùng cùng volume dữ liệu production để thử thao tác lỗi.
- Log, metric, trace, báo cáo và screenshot lab cũng không được chứa credential.

Không dùng staging để thử một thao tác mà hậu quả có thể tác động ngược sang production qua database, queue, secret store hoặc network route dùng chung.

## 5. Thiết kế workload kiểm chứng và ma trận bài thử

Một bộ kiểm chứng cân bằng thường gồm **smoke tests**, **functional/integration tests**, **disruption tests** và **sustained-load tests**.

### 5.1. Ma trận nghiệp vụ–hạ tầng

| ID | Workload/đường đi | Phép thử tối thiểu | Tiêu chí đạt |
| --- | --- | --- | --- |
| T01 | Deployment API 3 replica | HTTP thành công qua Service, rolling update | Ready đủ, tỷ lệ lỗi và p95 trong ngưỡng định trước |
| T02 | Startup/readiness/liveness | Khởi động chậm có kiểm soát, endpoint readiness | Chỉ chuyển traffic khi Ready, không restart vô cớ |
| T03 | PDB + drain | Evict một Pod trong staging | Tôn trọng `minAvailable`/`maxUnavailable`, workload phục hồi |
| T04 | Scheduler | Pod có requests, affinity, tolerations | Được schedule đúng Node; Event giải thích nếu Pending |
| T05 | Network/DNS | Service DNS, cross-node, cross-namespace, ingress | Đúng route, TLS và NetworkPolicy được áp dụng |
| T06 | StatefulSet + PVC | Ghi checksum, restart/reschedule Pod, đọc lại | Không mất/corrupt dữ liệu; mount/attach phù hợp |
| T07 | Job/CronJob | Tạo Job, chạy đúng số lần, dùng ServiceAccount | Hoàn thành đúng, không Job bị kẹt |
| T08 | HPA | Tăng tải test, quan sát scale-out/scale-in | Metric có dữ liệu, số replica chuyển theo policy |
| T09 | RBAC/PSA/webhook | Request được phép và bị cấm | Allow/deny đúng, không timeout admission |
| T10 | CRD/operator | Tạo custom resource, quan sát reconcile | Condition hội tụ, không lỗi conversion |
| T11 | Node/add-ons | Node mới Ready, DaemonSet được tạo | Agent/CNI/CSI có mặt và hoạt động |
| T12 | Observability | Thu log, Event, metric, trace, alert mẫu | Tín hiệu còn đầy đủ và timestamp đúng |

Có thể mở rộng theo ứng dụng thật, ví dụ certificate rotation, image pull từ private registry, Pod sử dụng GPU, service mesh mTLS hoặc volume `ReadWriteOncePod`. **Không gộp tất cả thành một kết quả “Pod Running”**.

### 5.2. Quy ước ghi kết quả

Với từng test case, lưu `TEST_ID`, version nguồn/đích, commit manifest, image digest, namespace, thời điểm UTC, lệnh hoặc công cụ chạy, bằng chứng và trạng thái `PASS/FAIL/BLOCKED/NOT_RUN`. Một test **không chạy được** vì staging thiếu vùng lỗi/storage tương đương phải ghi `BLOCKED` kèm lý do; không đánh dấu `PASS`.

Ghi rõ ngưỡng chấp nhận **trước khi chạy**. Ví dụ "HTTP 5xx không vượt baseline quá ngưỡng đã thống nhất" là khung yêu cầu, còn ngưỡng số phải được đội vận hành xác định theo SLO của dịch vụ và mức sai số test.

## 6. Ví dụ workload đại diện: Deployment, Service và PDB

Ví dụ này minh họa một API stateless chạy ba replica. **Image là placeholder**, phải thay bằng image thử nghiệm có endpoint `/ready` và `/health` hoạt động trên cổng 8080 trước khi apply.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: upgrade-echo
  namespace: upgrade-test
spec:
  replicas: 3
  selector:
    matchLabels:
      app: upgrade-echo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: upgrade-echo
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: upgrade-echo
      containers:
        - name: api
          image: registry.example.test/upgrade-echo:replace-with-tested-image
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          startupProbe:
            httpGet:
              path: /health
              port: http
            failureThreshold: 30
            periodSeconds: 2
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: upgrade-echo
  namespace: upgrade-test
spec:
  selector:
    app: upgrade-echo
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: upgrade-echo
  namespace: upgrade-test
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: upgrade-echo
```

**Các điểm cần quan sát:**

- `RollingUpdate` kiểm tra controller tạo/loại Pod theo `maxSurge`/`maxUnavailable`.
- Startup probe cho thời gian khởi tạo trước khi liveness/readiness kiểm tra bình thường. Readiness quyết định Pod có được đưa vào endpoint sẵn sàng hay không.
- PDB `minAvailable: 2` điều tiết **voluntary eviction** như `kubectl drain`; PDB **không chặn** mọi Pod mất do lỗi node, crash hay thao tác rollout của controller.
- `topologySpreadConstraints` dạng `ScheduleAnyway` là ưu tiên mềm, không đảm bảo phân tán tuyệt đối; kết quả còn phụ thuộc số Node đủ điều kiện.
- `requests` giúp test scheduling; `limits` hỗ trợ test throttling/OOM khi cố tạo tải, nhưng không dùng tải phá hoại trong cluster chia sẻ.

Sau khi đã thay image và tạo namespace lab theo quy trình, có thể kiểm tra:

```bash
kubectl --context staging -n upgrade-test get deployment,service,pdb
kubectl --context staging -n upgrade-test get pods -l app=upgrade-echo -o wide
kubectl --context staging -n upgrade-test rollout status deployment/upgrade-echo
kubectl --context staging -n upgrade-test describe pdb upgrade-echo
```

Phải quan sát cả request HTTP qua Service bằng traffic generator test; `rollout status` thành công chỉ cho biết controller đạt điều kiện rollout, không tự khẳng định API nghiệp vụ phục vụ tốt.

## 7. Workload có trạng thái: xác nhận dữ liệu qua restart và reschedule

Với StatefulSet hoặc ứng dụng có PVC, nên thiết kế **chuỗi kiểm tra dữ liệu** rõ ràng:

1. Tạo một file/record thử nghiệm trên volume staging; lưu ID giao dịch và checksum hoặc giá trị xác nhận.
2. Xác nhận lần đọc ban đầu từ đúng Pod và volume.
3. Trong quá trình nâng cấp node theo runbook, thực hiện eviction/reschedule **trong lab** khi volume/access mode hỗ trợ.
4. Đợi PVC được attach/mount và ứng dụng Ready sau khi Pod trở lại.
5. Đọc lại file/record, kiểm tra checksum, version schema và kết quả giao dịch.
6. Lặp với workload cần volume expansion, snapshot/restore hoặc ReadWriteOncePod nếu production sử dụng.

Các lệnh đọc:

```bash
kubectl --context staging -n upgrade-test get statefulsets,pods,pvc -o wide
kubectl --context staging -n upgrade-test describe pvc <test-pvc>
kubectl --context staging -n upgrade-test describe pod <stateful-pod>
kubectl --context staging -n upgrade-test get events --sort-by=.metadata.creationTimestamp
```

**Phân biệt phạm vi chứng minh:** PVC `Bound` cho biết đã có volume được liên kết; nó không chứng minh dữ liệu không hỏng, filesystem còn chỗ, quyền ghi đúng hay I/O đạt SLO. Test phải đọc/ghi dữ liệu thật ở **volume thử nghiệm**, xem Event CSI và metric latency khi có.

Đừng ép reschedule một database production hoặc sửa owner/permission volume thật để tạo bài test. Với database, thao tác ghi/đọc kiểm chứng cần phù hợp transaction/replication và công cụ kiểm tra của chính ứng dụng.

## 8. Kiểm chứng networking, Service và API access

Trong nâng cấp, lỗi CNI, kube-proxy/eBPF, CoreDNS hoặc ingress có thể chỉ xuất hiện khi Pod mới sinh ra hay dịch chuyển sang Node khác.

### 8.1. Các hướng traffic nên thử

| Luồng | Kiểm chứng |
| --- | --- |
| Pod → Service cùng namespace | Service DNS phân giải, endpoint Ready nhận traffic |
| Pod → Service khác namespace | FQDN và NetworkPolicy cho phép theo thiết kế |
| Pod trên Node A → Pod/Service trên Node B | Dataplane cross-node hoạt động |
| Ngoài cluster → ingress/Gateway/LB | Route, TLS, 4xx/5xx, health check ổn định |
| Pod → external dependency sandbox | DNS, egress rule, TLS, timeout/retry |
| Client → Kubernetes API endpoint | kubeconfig, TLS trust, API readiness và latency |
| Traffic cần **bị chặn** | NetworkPolicy vẫn từ chối đúng đường sau nâng cấp |

Không chỉ thử `curl` đến ClusterIP một lần. Test xuyên Node, qua ingress và với policy deny giúp phát hiện lỗi nằm ở đường dữ liệu khác nhau. Công cụ trong container test có thể là `curl`, `wget`, `nslookup` hoặc client ứng dụng; chọn theo image thực có, tránh phụ thuộc image production tối giản.

### 8.2. Câu hỏi khi có lỗi 503 hoặc timeout

- Service selector có khớp Pod labels không? EndpointSlice có endpoint Ready không?
- Pod mới có địa chỉ IP, CNI agent và route phù hợp không?
- CoreDNS có Ready, có resolver đúng với namespace/search domain và upstream không?
- NetworkPolicy có thể đã bị đổi hành vi do CNI version/mode khác không?
- Ingress controller, certificate, health check của LB và connection draining có đúng không?
- Pod mới dùng TLS trust store hoặc sidecar version khác không?

Đọc trạng thái:

```bash
kubectl --context staging -n upgrade-test get service upgrade-echo -o yaml
kubectl --context staging -n upgrade-test get endpointslices \
  -l kubernetes.io/service-name=upgrade-echo -o wide
kubectl --context staging -n kube-system get pods -o wide
kubectl --context staging -n upgrade-test get networkpolicy
```

Tùy distribution, dataplane không nhất thiết dùng kube-proxy; kiểm tra plugin thực tế thay vì suy từ tên component.

## 9. Kiểm chứng scheduling, drain, PDB và node lifecycle

Nâng cấp worker thường cần đưa Pod rời Node cũ hoặc thay Node bằng image mới. Quy trình và khả năng đảo ngược phụ thuộc managed node group, kubeadm và hạ tầng.

### 9.1. Trước khi drain

```bash
kubectl --context staging get nodes -o wide
kubectl --context staging describe node <worker-test>
kubectl --context staging get pods -A -o wide \
  --field-selector spec.nodeName=<worker-test>
kubectl --context staging -n upgrade-test get pdb -o wide
kubectl --context staging get events -A --sort-by=.metadata.creationTimestamp
```

Kiểm tra Node `Ready`, taints, capacity/allocatable, Pod requests và các Pod đặc biệt. PDB chỉ áp dụng đúng phạm vi selector của Pod; sai selector có thể để workload không được bảo vệ, còn PDB quá chặt với quá ít replica có thể chặn drain.

### 9.2. Trong lab, thử gián đoạn có kiểm soát

Đoạn lệnh sau **thay đổi cluster**, chỉ dùng khi bài test đã được phép, có đủ capacity và đã bảo đảm dữ liệu:

```bash
# Ví dụ với một worker Node được dành riêng cho bài test.
kubectl --context staging cordon <worker-test>

# Kiểm tra PDB và khả năng di chuyển Pod trước khi thực hiện.
kubectl --context staging drain <worker-test> \
  --ignore-daemonsets \
  --timeout=10m

# Khi node đã sẵn sàng, phù hợp phiên bản đích và đã kiểm tra:
kubectl --context staging uncordon <worker-test>
```

`drain` có thể bị chặn bởi Pod không được controller quản lý, PDB, volume attach/detach hoặc Pod chậm shutdown. Nó không xóa DaemonSet Pod theo cách workload thông thường chỉ vì có `--ignore-daemonsets`. **Không tự thêm** `--force`, `--disable-eviction` hoặc `--delete-emptydir-data` để làm lệnh "chạy qua": các tùy chọn đó có thể thay đổi mức bảo vệ workload hoặc làm mất dữ liệu tạm.

Đừng chạy nhiều drain đồng thời nếu cluster chỉ đủ capacity và PDB cho một Node bảo trì tại một thời điểm. Sau mỗi lần drain/upgrade Node, xác nhận workload đã ổn định trước khi chuyển sang Node tiếp theo.

### 9.3. Kiểm chứng schedulability

Kiểm tra Pod đã chuyển sang Node khác, image đúng, resource requests được đáp ứng, DaemonSet agent xuất hiện trên Node mới và Pod đã Ready. Nếu Pod `Pending`:

```bash
kubectl --context staging -n upgrade-test get pods -o wide
kubectl --context staging -n upgrade-test describe pod <pending-pod>
kubectl --context staging describe node <candidate-node>
```

Event `Insufficient cpu` nói về **request so với allocatable**, không phải CPU usage tức thời; `untolerated taint` và ràng buộc volume/topology cần được điều tra riêng. `kubectl top` thấp không đảm bảo scheduler có thể đặt thêm Pod.

## 10. Kiểm chứng HPA, Metrics API và autoscaling

Kubernetes có thể nâng cấp thành công nhưng HPA ngừng scale vì metrics adapter không tương thích hoặc không thu được dữ liệu từ Pod mới.

### 10.1. Lệnh đọc trước/sau nâng cấp

```bash
kubectl --context staging top nodes
kubectl --context staging -n upgrade-test top pods
kubectl --context staging -n upgrade-test get hpa -o wide
kubectl --context staging -n upgrade-test describe hpa <test-hpa>
```

Nếu `Metrics API not available`, cần kiểm tra Metrics Server/Resource Metrics API, quyền, TLS và network. Lỗi của `kubectl top` **không tự chứng minh** workload CPU cao hay thấp.

### 10.2. Phép thử autoscaling

1. Dùng traffic generator ở staging tăng dần request trong giới hạn đã định.
2. Ghi CPU/memory usage, `requests`, HPA current/desired replicas, Pod Pending/Ready và latency ứng dụng.
3. Xác nhận HPA nhận metric, tăng replica nếu đạt điều kiện scaling, và scheduler có capacity cho Pod mới.
4. Giảm traffic có kiểm soát và theo dõi scale-in theo stabilization window/policy.
5. Đối chiếu error rate, p95 latency và trạng thái Service endpoint trong quá trình tăng/giảm replica.

HPA resource CPU utilization được tính tương quan với **CPU request**, không phải % CPU toàn Node. Với custom/external metrics, cần thử adapter tương ứng; việc Prometheus thu metric ứng dụng không tự động có nghĩa HPA đọc được nó.

## 11. Kiểm chứng RBAC, API extensions và admission

### 11.1. Quyền cho phép và quyền bị từ chối

Bộ thử cần có ít nhất một tác vụ được phép và một tác vụ bị từ chối, với danh tính service account test. Ví dụ kiểm tra authorization (không cần tạo đối tượng mới):

```bash
kubectl --context staging auth can-i get pods \
  -n upgrade-test \
  --as=system:serviceaccount:upgrade-test:upgrade-reader

kubectl --context staging auth can-i delete secrets \
  -n upgrade-test \
  --as=system:serviceaccount:upgrade-test:upgrade-reader
```

Tài khoản chạy `kubectl` phải có quyền impersonation phù hợp nếu dùng `--as`; nếu không, lỗi impersonation khác với kết quả `no` do RBAC mục tiêu. `auth can-i` kiểm tra một quyết định authorization cụ thể, không thay thế bài test workload thật và admission.

### 11.2. CRD, webhook và operator

Nếu production dùng custom resource, hãy thử:

- `kubectl get` và cập nhật resource mẫu qua phiên bản API còn `served`.
- Conversion webhook khi CRD có nhiều version; test cả đọc và ghi.
- Mutating/validating webhook, certificate CA bundle, `timeoutSeconds` và `failurePolicy`.
- Operator reconcile theo desired state; xác nhận conditions/events và tài nguyên con được tạo.
- Pod Security Admission và chính sách bảo mật khác không vô tình chặn bản phát hành hiện tại.

**Quan trọng:** một CRD được list thành công không chứng minh controller operator đang chạy đúng; phải quan sát resource đi tới condition mong muốn.

Nếu webhook hỏng, `apply --dry-run=server` hoặc lệnh tạo mới có thể timeout/từ chối, trong khi Pod tồn tại từ trước vẫn chạy. Nên đưa điều kiện này vào bài test trước khi đổi production.

## 12. Lấy baseline trước nâng cấp

Baseline phải được chụp khi staging ở **phiên bản nguồn** và workload đã sẵn sàng. Không có baseline thì khó phân biệt độ trễ tăng do nâng cấp với dao động bình thường của bài test.

| Nhóm | Chỉ số hoặc bằng chứng | Cách sử dụng |
| --- | --- | --- |
| API/control plane | `/readyz`, request success/latency, etcd quorum nếu tự quản | Xác nhận cluster có thể điều hòa |
| Node | Version, Ready/Pressure, allocatable, runtime/CNI | So sánh trước/sau và node pool mới |
| Workload | Desired/available replicas, restarts, Pending, PDB | Xem tác động rollout và eviction |
| Ứng dụng | RPS, error rate, p50/p95/p99 latency, queue lag | Định lượng trải nghiệm người dùng |
| Networking | DNS resolution, ingress error, latency cross-node | Phát hiện dataplane thay đổi |
| Storage | PVC, attach/mount Event, read/write latency, checksum | Phát hiện lỗi dữ liệu và hiệu năng |
| Autoscaling | HPA metrics, desired/current replicas | Xác minh scaling vẫn hoạt động |
| Security/extensions | RBAC allow/deny, admission, CRD conditions | Kiểm chứng API/extension tương thích |
| Observability | Targets UP, log/metric/trace đến backend | Tránh mất khả năng quan sát sau nâng cấp |

### 12.1. Lệnh thu thập chỉ đọc

```bash
kubectl --context staging get --raw='/version'
kubectl --context staging get --raw='/readyz?verbose'
kubectl --context staging get nodes -o wide
kubectl --context staging get pods -A -o wide
kubectl --context staging -n upgrade-test get deployments,statefulsets,daemonsets,jobs,cronjobs
kubectl --context staging -n upgrade-test get pdb,hpa,pvc
kubectl --context staging get events -A --sort-by=.metadata.creationTimestamp
```

Quyền đọc các nguồn dữ liệu phụ thuộc RBAC. `get events -A` có thể trả về nhiều Event và chứa metadata hạ tầng; lọc theo namespace/khoảng thời gian khi cần. Nếu cluster managed không cho phép xem thành phần control plane, dùng health/metrics được nhà cung cấp công bố.

### 12.2. Baseline phải có tải đo được

Ghi profile traffic cùng phiên bản load generator, ví dụ:

```text
Test suite: upgrade-smoke-v3
Luồng: GET /catalog, POST /orders giả, gRPC inventory, queue consumer
Concurrency: 20, 50, 100 (tăng theo nấc)
Thời gian mỗi nấc: 10 phút
Dữ liệu: synthetic-dataset-2026-11
Chỉ số: request success, p95 latency, throughput, CPU, memory
```

Các con số là mẫu cho lab, **không phải ngưỡng mặc định**. Cần chọn mức tải phản ánh tỷ lệ concurrency, request size và I/O của hệ thống thật. Với staging nhỏ hơn production, phân tích ở mức tải tương ứng và ghi rõ giới hạn suy rộng.

## 13. Quy trình thử nâng cấp theo checkpoint

### 13.1. Tổng quan các giai đoạn

```mermaid
flowchart TD
  A["Chốt phạm vi, versions,<br/>compatibility matrix"] --> B["Dựng staging tương đồng<br/>và workload đại diện"]
  B --> C["Baseline + smoke/integration<br/>trên phiên bản nguồn"]
  C --> D{"Baseline đạt?"}
  D -->|Không| X["Sửa staging/test trước"]
  D -->|Có| E["Backup/checkpoint và<br/>upgrade control plane"]
  E --> F{"API, etcd, controller<br/>đạt gate?"}
  F -->|Không| STOP["Dừng, thu bằng chứng,<br/>khôi phục theo runbook"]
  F -->|Có| G["Upgrade add-ons/node<br/>tuần tự theo compatibility"]
  G --> H["Chạy lại toàn bộ test:<br/>app, network, storage,<br/>RBAC, autoscaling"]
  H --> I{"Đạt SLO, functional,<br/>safety và data gates?"}
  I -->|Không| STOP
  I -->|Có| J["So sánh, ký duyệt<br/>go/no-go cho production"]
```

Không bắt buộc mọi distribution có cùng thứ tự add-on và node. **Thứ tự thật** phải lấy từ tài liệu phiên bản và nhà cung cấp: một số add-on có thể cần nâng cấp trước, trong hoặc sau control plane. Sơ đồ cho thấy logic checkpoint, không thay thế runbook sản phẩm.

### 13.2. Giai đoạn 0 — Chuẩn bị và điểm dừng

Trước thao tác, phải có:

- Phiên bản nguồn/đích, đường upgrade, phiên bản CRI/CNI/CSI/ingress/operator đã đối chiếu hỗ trợ.
- Cluster staging độc lập với production, kiểm tra endpoint/kubeconfig hiện tại.
- Baseline `PASS`, dữ liệu thử nghiệm, mô hình traffic và test script chạy được.
- Với self-managed: backup/snapshot etcd và cách phục hồi đã diễn tập ở môi trường cô lập; lưu an toàn tài liệu/chứng chỉ cần thiết.
- Quyền thao tác, người phụ trách, cửa sổ bảo trì, liên hệ ứng cứu và tiêu chí dừng.
- Danh sách các workload stateful/PDB/Pod đơn lẻ có thể cản drain hoặc làm mất dữ liệu tạm.

Nếu baseline đã có Pod crash, event mount lỗi hoặc service latency vượt SLO, không dùng thử nghiệm nâng cấp để khẳng định nguyên nhân; sửa hay ghi nhận trước khi tiếp tục.

### 13.3. Giai đoạn 1 — Nâng cấp control plane trong staging

Trong môi trường tự quản, thực hiện **từng control-plane node** theo tài liệu phiên bản/distribution, giữ etcd quorum và API endpoint hoạt động trong mức SLO đặt ra. Với managed Kubernetes, dùng quy trình nâng cấp của provider và quan sát endpoint/status được cung cấp.

Sau mỗi checkpoint, xác minh:

```bash
kubectl --context staging get --raw='/readyz?verbose'
kubectl --context staging get --raw='/version'
kubectl --context staging get nodes -o wide
kubectl --context staging -n upgrade-test get deployments -o wide
```

Nếu tự vận hành etcd, kiểm tra leader/quorum/latency qua công cụ và quyền được phê duyệt. **API TCP port mở không chứng minh etcd còn quorum**. Khi một checkpoint thất bại, dừng nâng cấp tiếp thay vì để mất thêm thành viên quorum.

### 13.4. Giai đoạn 2 — Add-ons, worker và workload tests

Thực hiện theo ma trận tương thích đã lập:

1. Nâng cấp/đồng bộ add-on theo trình tự được hỗ trợ; xác nhận CNI/CSI/DNS/metrics/ingress sẵn sàng.
2. Nâng cấp hoặc thay từng nhóm Node nhỏ, drain từng Node trong phạm vi PDB và capacity cho phép.
3. Với Node đã nâng cấp, đọc kubelet/runtime version, condition Ready, taints, allocatable và DaemonSet agents.
4. Chạy lại traffic/integration tests sau từng nhóm và đánh giá lỗi, latency, PVC operations.
5. Chỉ tiến tới batch tiếp theo khi toàn bộ gates của batch trước đạt.

Mốc "kubelet version đã đổi" chỉ chứng minh một bước, không đủ để kết luận Node đã an toàn cho mọi workload.

## 14. Định nghĩa tiêu chí đạt/trượt và mốc quyết định

Không thể có một ngưỡng p95 hoặc error rate chung cho mọi cluster. Nhóm vận hành nên định nghĩa từ **SLO, baseline và ngân sách rủi ro thực tế**.

| Gate | Ví dụ tiêu chí cần định nghĩa trước | Khi thất bại |
| --- | --- | --- |
| **G0 — Preflight** | Ma trận compatibility không còn blocker; baseline khỏe | Chưa tiến hành upgrade |
| **G1 — API/etcd** | API endpoint usable, ready checks đạt, etcd giữ quorum | Dừng control-plane upgrade, triage |
| **G2 — Node/add-on** | Node đích Ready, CNI/CSI/DNS hoạt động, không Pod kẹt dài | Dừng rollout node/add-on |
| **G3 — Functional** | T01–T12 đạt hoặc ngoại lệ được chấp thuận rõ ràng | Sửa lỗi, tái chạy test |
| **G4 — SLI/Performance** | Error rate, p95/p99, throughput trong ngưỡng của dịch vụ | Điều tra hồi quy, chưa duyệt production |
| **G5 — Data safety** | Checksum/transaction test pass, không data loss/corruption | Dừng, bảo toàn bằng chứng và dữ liệu |
| **G6 — Operational** | Monitoring, alert, audit, runbook và phục hồi khả dụng | Không triển khai production |

Ví dụ tiêu chí định lượng **chỉ minh họa cách viết**, không áp đặt cho mọi hệ thống:

```text
Đo ở profile tải và cửa sổ thời gian đã chuẩn hóa.
HTTP success rate: >= 99.9% trong giai đoạn ổn định (nếu SLO test quy định)
p95 latency: <= 1.2 lần baseline tại cùng mức concurrency
Data checksum: 100% khớp trên tập kiểm chứng
Unscheduled test Pods: 0 sau thời gian hội tụ đã quy định
API/etcd: không mất quorum trong nâng cấp tuần tự
```

Ngưỡng có tính thống kê cần đủ số request và thời gian quan sát. Một spike vài giây khi Node drain có thể nằm trong error budget đã duyệt, nhưng một mất dữ liệu đơn lẻ là sự cố nghiêm trọng dù HTTP p95 bình thường.

### 14.1. Gate trước khi chấp thuận production

Khi một test case bị `BLOCKED` do staging thiếu topology/tài nguyên, báo cáo phải nêu rõ **phạm vi không được kiểm chứng** và biện pháp bổ sung (canary production có kiểm soát, kiểm tra tương thích chính thức, cải thiện staging). Không đánh dấu green cho một tính năng chưa thử.

## 15. Quan sát và so sánh trước–sau nâng cấp

Ngoài dashboard ứng dụng, sử dụng dữ liệu control plane, scheduler, node và volume với cùng khoảng thời gian, môi trường và tải.

### 15.1. Những truy vấn PromQL minh họa

Giả sử Prometheus đang thu đúng metric/labels:

```promql
# Replica khả dụng chưa đạt số mong muốn trong namespace test
kube_deployment_spec_replicas{namespace="upgrade-test"}
-
on(namespace, deployment)
kube_deployment_status_replicas_available{namespace="upgrade-test"}
```

```promql
# Container restart tăng trong 15 phút theo Pod
sum by (pod) (
  increase(kube_pod_container_status_restarts_total{
    namespace="upgrade-test"
  }[15m])
)
```

```promql
# Ví dụ p95 latency ứng dụng (histogram classic, tính bằng giây)
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="upgrade-echo"
    }[5m])
  )
)
```

Tên metric từ kube-state-metrics và tên/label metric ứng dụng có thể thay đổi theo phiên bản thư viện và scrape config. Không giả định cluster đã cài Prometheus hoặc metric này tự tồn tại. `increase` trên restart counter có hạn chế khi Pod bị xóa/tạo lại; đối chiếu logs, Events và thời điểm Pod UID mới.

### 15.2. Bản đo nên lưu

| Bước | Bằng chứng nên lưu |
| --- | --- |
| Trước nâng cấp | Metrics baseline, phiên bản node/API/add-on, manifests, image digest, Events |
| Sau control plane | API readiness/latency, etcd health, controller/scheduler activity |
| Sau add-on | CNI/DNS/CSI/ingress target health, test network và volume |
| Sau mỗi batch node | Node Ready, Pods được dời/Ready, DaemonSet, PDB, HPA |
| Sau full test | Pass/fail từng T01–T12, p95/p99, success rate, checksum |
| Sau thời gian theo dõi | Xu hướng metric, sự cố chậm xuất hiện, log/trace và alert |

Không so sánh p95 của 100 request ở staging với p95 của hàng triệu request ở production rồi kết luận độ chậm bằng nhau. Cần giữ profile tải và lượng mẫu đủ đại diện khi so sánh trước–sau.

## 16. Tình huống 1: API Server nâng cấp, admission webhook cũ gây lỗi

**Bối cảnh minh họa:** API Server đích đã Ready, Node mới đều `Ready=True`. Tuy nhiên, một Deployment được tạo mới liên tục thất bại khi admission webhook của một operator không phản hồi.

**Bằng chứng:**

```text
kubectl apply:
  Error from server (InternalError):
  failed calling webhook ... context deadline exceeded

Pod cũ: vẫn Running
Deployment mới: không tạo được đối tượng mới hoặc cập nhật bị từ chối
API /readyz: thành công
```

**Điều cần rút ra:** đường API cơ bản còn hoạt động nhưng phần mở rộng admission có thể chặn request cụ thể. Nếu chỉ chạy `kubectl get nodes`, bài kiểm chứng sẽ bỏ sót vấn đề.

**Quy trình kiểm chứng:**

1. Xem log/metric và certificate của webhook; kiểm tra Service, Endpoints/EndpointSlice, DNS/NetworkPolicy giữa API Server và webhook.
2. Đối chiếu phiên bản operator và admission API/webhook behavior được hỗ trợ trên Kubernetes đích.
3. Thử tạo/cập nhật resource mẫu đã rà soát trong namespace lab; kiểm tra đầy đủ `mutating`/`validating` paths.
4. Cập nhật hoặc cấu hình lại webhook theo hướng dẫn nhà cung cấp trong staging, thử lại và lưu bằng chứng.
5. Chỉ kết luận `PASS` khi controller tạo được workload và đi tới desired state, không chỉ khi `/readyz` xanh.

Không vô hiệu hóa toàn bộ validating webhook trong production như cách "bỏ qua lỗi" khi chưa phân tích nguy cơ bảo mật/policy.

## 17. Tình huống 2: StatefulSet ổn trước nâng cấp nhưng PVC không mount sau reschedule

**Bối cảnh minh họa:** StatefulSet `ledger` một replica dùng CSI driver đặc thù. Pod chạy ổn ở Node cũ; khi nâng cấp worker và reschedule, Pod mới `ContainerCreating` rất lâu.

**Bằng chứng:**

```text
PVC: Bound
Pod Event: FailedMount / CSI mount operation timeout
Node mới: Ready=True
CSI node plugin: chưa Ready hoặc driver không tương thích kubelet mới
HTTP service: timeout vì StatefulSet chưa phục hồi
```

**Phép thử phân biệt:**

1. Kiểm tra CSI DaemonSet/Controller version, Pod trên Node mới, logs và Events theo mốc thời gian.
2. Đối chiếu CSI/kubelet support matrix và quyền access mode của volume.
3. Xem volume attachment/topology, không xóa PVC/PV để "giải phóng" khi chưa nắm cơ chế lưu dữ liệu.
4. Sau sửa driver hoặc cấu hình tương thích ở staging, reschedule theo quy trình được phép và xác nhận **checksum dữ liệu**.
5. Đọc app latency/transaction status sau khôi phục; Pod Ready không đủ nếu dữ liệu vừa bị mất hoặc corrupt.

**Kết luận:** workload đại diện có PVC là phép thử bắt buộc khi production dùng storage, vì một Pod HTTP stateless có thể không phát hiện lỗi CSI sau nâng cấp.

## 18. Trình tự xử lý thất bại và giới hạn rollback

Đối với nâng cấp cluster, **rollback không luôn đơn giản như đổi image Deployment**. Kubernetes/distribution có các ràng buộc version skew, chuyển đổi API và thay đổi dữ liệu etcd; một số nhà cung cấp **không hỗ trợ hạ cấp control plane** sau khi nâng cấp.

Khi gate thất bại:

1. **Dừng** đợt nâng cấp kế tiếp; giữ lại phiên bản/tình trạng Node và component tại thời điểm phát hiện.
2. **Khoanh vùng**: API/etcd, addon, kubelet/runtime, extension hay workload? Thu log, Event, metric, trace, phiên bản và thời điểm.
3. **Ưu tiên phục hồi dịch vụ** bằng phương án trong runbook đã kiểm thử, ví dụ gỡ một addon lỗi, chuyển workload về node pool ổn định hoặc chỉnh manifest tương thích nếu được hỗ trợ.
4. **Không tự hạ cấp** control plane/etcd hoặc restore snapshot trên cluster đang chạy. Việc khôi phục etcd là hoạt động disaster recovery ảnh hưởng desired state và cần xem xét dữ liệu ngoài etcd, RPO/RTO.
5. Khi đã sửa nguyên nhân trong staging, chạy lại **toàn bộ bộ test liên quan**; nếu thay đổi vào layer chung như CNI/CSI/admission, nên chạy lại cả smoke và integration suites.
6. Cập nhật báo cáo compatibility matrix và quyết định `NO-GO` nếu vẫn có lỗi không giải quyết được hoặc chưa có kế hoạch khôi phục đủ an toàn.

Với managed Kubernetes, dựa trên cơ chế rollback/replace node pool và cấp phiên bản được hỗ trợ từ provider. Không giả định mọi managed cluster cho phép quay về minor version cũ.

### 18.1. Phân biệt ba loại thay đổi

| Loại thay đổi | Cách quay lại thường gặp | Giới hạn |
| --- | --- | --- |
| Manifest ứng dụng | Rollback release/image/manifest | Migration dữ liệu có thể không đảo ngược |
| Node pool / worker image | Tạo pool mới và chuyển Pod có kiểm soát | CSI, PDB, scheduling, dữ liệu cục bộ, cost |
| Control plane/etcd | Quy trình hỗ trợ riêng hoặc disaster recovery | Không mặc định hỗ trợ downgrade; rủi ro trạng thái |

Định nghĩa "rollback plan" phải phù hợp loại thay đổi và được thực hành trước, không chỉ là một dòng trong checklist.

## 19. Mẫu báo cáo kết quả kiểm chứng

```text
Upgrade rehearsal ID: K8S-STG-UPG-2026-11
Owner / reviewer: <nhom-phu-trach>
Cluster/context: staging
From version → target version: <version-source> → <version-target>
Distribution / provider: <ten-va-phien-ban>
Control plane / etcd topology: <stacked|external|managed>
Node OS/runtime/CNI/CSI/CoreDNS: <versions>
Source manifests / Helm chart commit: <commit-or-digest>
Synthetic data set: <dataset-id>
Traffic test profile: <profile + duration + concurrency>
Baseline captured at UTC: <timestamp>
Upgrade checkpoints (UTC): <list>

Test results:
  T01 Deployment/Service/PDB: PASS | FAIL | BLOCKED
  T02 Probes/startup: PASS | FAIL | BLOCKED
  T03 Drain/eviction: PASS | FAIL | BLOCKED
  T04 Scheduling: PASS | FAIL | BLOCKED
  T05 Networking/DNS/Ingress: PASS | FAIL | BLOCKED
  T06 StatefulSet/PVC: PASS | FAIL | BLOCKED
  T07 Job/CronJob: PASS | FAIL | BLOCKED
  T08 HPA/metrics: PASS | FAIL | BLOCKED
  T09 RBAC/admission: PASS | FAIL | BLOCKED
  T10 CRD/operator: PASS | FAIL | BLOCKED
  T11 Node/DaemonSet: PASS | FAIL | BLOCKED
  T12 Observability: PASS | FAIL | BLOCKED

Application SLI before/after:
  RPS, success rate, p95/p99, queue lag: <so-do>
Data integrity: <checksum/transaction outcome>
Known differences from production: <list + impact>
Failures / exceptions / unresolved risk: <findings>
Recovery plan and tested restoration: <evidence>
Evidence links: <internal access-controlled URLs>
Decision: GO | NO-GO | CONDITIONAL
Approver and date: <approval>
```

Khi ghi bằng chứng, dùng timestamp UTC, Cluster UID/context, image digest và Pod UID khi cần; không đưa token, private key, Secret value hoặc nội dung người dùng vào báo cáo. Nếu danh sách test có `BLOCKED`, ghi rõ tính năng nào vẫn chưa được kiểm tra và ai chịu trách nhiệm xử lý.

## 20. Checklist trước khi chấp thuận nâng cấp production

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Đường nâng cấp phiên bản có được hỗ trợ? | Version-skew policy và tài liệu distribution tương ứng |
| API deprecated/removed đã được rà soát? | Danh sách manifest/CRD/webhook và kết quả test trên API đích |
| Staging phản ánh rủi ro chính của production? | Ma trận khác biệt và phạm vi không thể suy rộng |
| Baseline trên phiên bản nguồn đã đạt? | Metrics, traffic profile, health và workload kết quả |
| Đã kiểm tra control plane/etcd theo checkpoint? | Readiness, quorum, API error/latency, leader/controller |
| Node, CNI, CSI, CoreDNS, ingress đã tương thích? | Versions, node readiness, traffic/volume tests |
| Deployment/Service/Pod probes hoạt động? | Replica Ready và request SLI đạt ngưỡng |
| PDB/drain đã được kiểm tra? | Eviction đúng, đủ availability và Pod phục hồi |
| Workload có dữ liệu không mất/corrupt dữ liệu? | Write/read, checksum và transaction test |
| HPA và Metrics API hoạt động? | `kubectl top`, HPA metrics và biến đổi replica |
| RBAC, admission, CRD/operator hoạt động? | Positive/negative authorization và reconcile tests |
| Log, Event, metric, trace còn đầy đủ? | Dashboard/alert và khả năng truy vấn sau nâng cấp |
| Có tiêu chí dừng và phương án phục hồi đã thử? | Runbook, người chịu trách nhiệm, giới hạn rollback |
| Kết quả được xem xét/duyệt? | Báo cáo `GO/NO-GO` cùng các ngoại lệ minh bạch |

## 21. Ghi nhớ

Thử nâng cấp Kubernetes thành công phải chứng minh được **control plane tiếp tục điều hòa**, **node và add-on còn tương thích**, **workload đại diện vẫn phục vụ request**, **dữ liệu không hỏng**, và **những cơ chế vận hành như PDB, HPA, RBAC, networking, storage và quan sát hệ thống vẫn đúng**.

Hãy bắt đầu bằng ma trận rủi ro, xây dựng staging đủ tương đồng, ghi baseline, nâng cấp qua checkpoint và chạy lại các bài test có ngưỡng đạt/trượt rõ ràng. Đánh dấu `BLOCKED` cho những thứ chưa kiểm chứng, dừng khi vượt giới hạn chấp nhận và giữ phương án phục hồi phù hợp từng lớp. Kết quả này giúp quyết định nâng cấp production dựa trên bằng chứng thay vì chỉ dựa vào phiên bản mới hiển thị trên `kubectl get nodes`.
