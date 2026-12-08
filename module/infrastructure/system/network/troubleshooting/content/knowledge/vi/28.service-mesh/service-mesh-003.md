# Kiểm tra workload có được đưa vào mesh đúng dự kiến

Một đội ứng dụng nhận lỗi: dịch vụ `checkout` gọi `payments` trong Kubernetes bị `503` sau khi bật mTLS policy. Namespace `shop` có label `istio-injection=enabled`, nên kỹ thuật viên kết luận mọi Pod trong namespace đã thuộc service mesh và lỗi chỉ có thể do certificate. Nhưng Deployment `checkout` vẫn giữ hai Pods được tạo **trước khi** namespace được gắn label; hai Pods đó không có sidecar proxy. Một Pod thứ ba được tạo sau đó mới được inject. Service chọn cả ba Pods làm endpoints, khiến lỗi xuất hiện **gián đoạn theo backend được chọn**. Nếu chỉ nhìn nhãn namespace mà không đối chiếu **Pod đang chạy, admission event và actual traffic path**, kết luận sẽ sai.

Ở một cluster khác, workload chạy trong **Istio ambient mesh**: các Pods không có container `istio-proxy` mà vẫn có thể được đưa vào mesh nhờ CNI và node-level `ztunnel`. Khi đó quy tắc “không thấy sidecar = không vào mesh” cũng sai. Với Linkerd, tên nhãn và proxy lại khác. Vì vậy, việc kiểm tra một workload đã gia nhập mesh đúng dự kiến cần biết **kiến trúc mesh đang dùng, nguồn quyết định inclusion, trạng thái runtime và đường đi của một kết nối thật**.

Bài thuộc chương **Service mesh** trong module `NETWORK_TROUBLESHOOTING`. Theo mô tả module, chúng ta đi từ triệu chứng/phạm vi ảnh hưởng qua DNS, IP, routing, TCP, TLS và HTTP, dùng công cụ đo đạc, gói tin và log để khoanh vùng nguyên nhân thay vì sửa cấu hình theo phỏng đoán. Bài tập trung vào **kiểm tra workload có được đưa vào mesh đúng dự kiến**, không biến mọi lỗi mTLS/503 thành lý do đổi policy hay restart proxy.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt **dự kiến gia nhập mesh** (intent), **được đưa vào data plane** (enrollment), **proxy/ztunnel hoạt động** (runtime health) và **traffic thật được mesh xử lý** (effective interception).
2. Xác định mesh product/mode/revision, namespace, workload, Pod và Service endpoints liên quan mà không đoán theo nhãn.
3. Đọc Kubernetes namespace labels, Pod labels/annotations, Deployment Pod template, PodSpec và PodStatus để đối chiếu các Pods hiện hành.
4. Nhận diện Istio **sidecar injection**, các trường hợp namespace/revision/pod opt-in/opt-out và hạn chế của nhãn injection.
5. Hiểu admission webhook chỉ mutate Pods tại **thời điểm tạo**, không tự sửa các Pods đã chạy trước khi đổi nhãn.
6. Phân biệt sidecar container có mặt với proxy thật đã Ready, cấu hình xDS đồng bộ, traffic redirect được cài và workload identity đúng.
7. Kiểm tra Istio **ambient mode** với `istio.io/dataplane-mode=ambient`, ztunnel/CNI và waypoint tùy thiết kế mà không yêu cầu sidecar trong Pod.
8. Nhận diện Linkerd injection, `linkerd-proxy`, các trường hợp injection skip và runtime diagnostics ở mức phù hợp.
9. Dùng các lệnh `kubectl get/describe/logs` và CLI mesh **chỉ đọc** theo quyền được cấp, không thay đổi workload để “thử”.
10. Chẩn đoán tình trạng rollout hỗn hợp, webhook fail/open, excluded Pods, hostNetwork, job/init container, ports bị exclude, proxy chưa Ready và control-plane unreachable.
11. Phân biệt lỗi DNS/Service/EndpointSlice/TCP/TLS/HTTP thông thường với lỗi enrollment hoặc policy mesh.
12. Lập ma trận đối chứng và biên bản với bằng chứng, bất định, chủ sở hữu khắc phục và phương án xác minh sau thay đổi.

> **Phạm vi an toàn:** Tên `checkout`, `payments`, `shop`, `istio-system`, `linkerd`, IP thuộc các dải tài liệu và output mẫu đều minh họa, **không** phải trạng thái cluster thật. Kubernetes admission/mesh dataplane và CLI thay đổi theo phiên bản, phân phối, revision và CNI. Chỉ chạy lệnh đọc có phạm vi/quyền được duyệt; lệnh `kubectl exec` và các phép thử TCP/HTTP vẫn có tác động truy cập runtime. **Không** tự label/annotate namespace, patch Deployment, rollout restart, cài proxy, chuyển mode ambient, xóa sidecar, tắt PeerAuthentication/AuthorizationPolicy, sửa webhook/CNI hoặc tắt mTLS trên production chỉ để xác minh giả thuyết. Nhiều lệnh inspect có thể chứa secrets, workload identity hoặc địa chỉ nội bộ: hạn chế lưu/truyền output.

---

## 2. “Workload đã vào mesh” là kết luận có nhiều lớp

Một kiểm tra đáng tin cậy phân biệt bốn lớp:

| Lớp | Câu hỏi | Bằng chứng tiêu biểu |
|---|---|---|
| **Intent** | Workload nào *được thiết kế* phải thuộc mesh và mode nào? | Platform policy, namespace/workload labels/annotations, revision design |
| **Admission/enrollment** | Pods đang chạy đã nhận cấu hình/sidecar hoặc được đăng ký cho ambient chưa? | PodSpec/annotations, CNI/ztunnel state, admission behavior |
| **Data plane health** | Proxy/ztunnel có chạy, nhận config, identity, sẵn sàng xử lý traffic không? | Pod container status, proxy logs/status, control-plane sync, ztunnel logs |
| **Effective traffic** | Một flow thực có được mesh intercept và áp đúng routing/mTLS/authz không? | Proxy metrics/access logs, connection path, policy verdict, packet trace |

**Không** gộp tất cả thành một boolean từ namespace label.

Ví dụ:

- Namespace được label nhưng Pod cũ chưa inject: **intent có**, sidecar runtime **chưa có**.
- Pod có `istio-proxy` nhưng sidecar CrashLoop: **enrollment có**, dataplane **chưa khỏe**.
- Sidecar Ready nhưng outbound port nằm trong danh sách exclude hoặc flow dùng hostNetwork path đặc biệt: **proxy có**, traffic cụ thể **chưa chắc đi qua proxy**.
- Ambient Pod không có sidecar nhưng ztunnel thu traffic: **mesh hoạt động** dù kiểm tra sidecar số lượng bằng 0.
- Proxy có xDS SYNCED nhưng ứng dụng gọi sai DNS name: mesh có thể khỏe trong khi request thất bại ở DNS/Service layer.

### 2.1. Quy tắc xác minh tối thiểu

Để nói “workload X đã vào mesh đúng dự kiến”, cần **đúng mode**, **đúng Pods**, **đúng revision/control plane**, **đúng data plane health** và **dòng traffic đại diện**; nếu thiếu quan sát một lớp, kết luận phải nêu giới hạn. Có thể chỉ xác nhận “Pod được inject theo spec” nhưng chưa xác nhận thực có mTLS trong flow.

## 3. Mô hình đường đi trong service mesh

Một service-to-service call điển hình có thêm lớp mesh bên cạnh mạng Kubernetes:

```text
Source Pod / checkout
   |
   | Application -> payments.shop.svc.cluster.local:8443
   v
Source proxy (sidecar hoặc ambient ztunnel/waypoint path)
   |
   | Mesh identity, route policy, mTLS khi áp dụng
   v
Kubernetes Service / CNI dataplane / selected endpoint
   |
   v
Destination proxy (sidecar hoặc ztunnel/waypoint path)
   |
   | Authorization, telemetry, TLS termination khi áp dụng
   v
Destination application / payments container
   |
   v
HTTP/gRPC response
```

Đây là sơ đồ khái quát; trong từng mode:

- Istio sidecar: Envoy sidecar có thể intercept inbound/outbound trong Pod network namespace, nhờ iptables/CNI/redirect và bootstrap config.
- Istio ambient: ztunnel tại node xử lý secure overlay L4; waypoint là proxy L7 **tùy workload/policy/route có sử dụng**, không phải mọi ambient Pod đều có waypoint.
- Linkerd: sidecar proxy trong Pod (thường `linkerd-proxy`), cùng injection và redirect theo thiết kế Linkerd/CNI.
- Workloads có exclude ports, direct routing, host network hoặc service mesh gateway có thể đi đường khác.

Một mTLS handshake có thể xảy ra **giữa proxies** mà ứng dụng vẫn chỉ nhìn thấy TCP/HTTP nội bộ. Không nhìn thấy thư viện TLS trong application container không chứng minh traffic không mã hóa trên đoạn giữa các Pod.

## 4. Bước đầu: xác định mesh nào, mode nào, cluster nào?

Không giả định thấy namespace `istio-system` nghĩa là tất cả Pods đang dùng sidecar, hoặc thấy `istio-proxy` nghĩa cluster chỉ có một control-plane revision.

Quan sát Kubernetes:

```bash
# Context/k8s namespace đang thao tác; không thay đổi context
kubectl config current-context
kubectl config get-contexts

# Một workload cụ thể
kubectl get deployment checkout -n shop -o wide
kubectl get pods -n shop -o wide

# Các namespace có liên quan (số lượng có thể lớn)
kubectl get namespace shop --show-labels

# Các Pods của nền tảng mesh theo quyền được cấp
kubectl get pods -n istio-system -o wide
```

Nếu namespace `istio-system` không tồn tại, **không** tự kết luận cluster không có mesh; tên namespace/vendor có thể khác, Linkerd thường dùng namespace `linkerd` và ambient control plane có thể tùy biến. Cần thông tin kiến trúc đã được owner xác nhận, các control plane objects và Pod annotation. Tên sản phẩm/phiên bản trong bài chỉ làm ví dụ.

### 4.1. Một lệnh kubectl có thể đang nhìn cluster khác

`kubectl` context có thể trỏ staging thay vì production. Kết quả “không thấy sidecar” ở sai cluster vô giá trị. Ghi context, cluster/environment, namespace, workload UID/Pod name và timestamp trước khi so.

### 4.2. Workload object không bằng Pod

Deployment, StatefulSet, Job/CronJob, DaemonSet hoặc custom controllers có thể tạo Pods qua template. Nhãn của **Deployment object** không tự là nhãn của Pod mà webhook xét; Pod template và Pod hiện hành mới quyết định cấu hình admission/Pods.

## 5. Chốt phạm vi: Service đang trỏ tới Pods nào?

Để xác nhận enrollment thực tế của traffic, không chỉ xem một Pod ngẫu nhiên. Một Service có thể chọn nhiều Pods qua labels, trong đó vài Pods chưa vào mesh.

```bash
# Service mà client gọi
kubectl get service payments -n shop -o yaml

# EndpointSlices chính xác của Service
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payments -o wide

# Xem targetRefs/conditions/backend addresses
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payments -o yaml

# Pods của Deployment (chỉ khi selector đã được xác nhận)
kubectl get pods -n shop -l app=payments -o wide
```

**Phân biệt** app selector và Service selector: `app=payments` trong ví dụ không phải quy ước bất biến. Lấy selector thật từ Service/Deployment. Có thể có canary v1/v2, Pods của ReplicaSets cũ, hoặc Pods thủ công cùng match Service selector.

### 5.1. Bảng theo từng Pod quan trọng hơn một nhãn namespace

| Pod endpoint | Tạo trước/sau bật mesh | Proxy/ambient membership | Ready | Có thể nhận traffic? |
|---|---|---|---|---|
| `payments-6c7-old-a` | Trước | Không sidecar, chưa kiểm chứng ambient | Yes | Có, nếu EndpointSlice ready |
| `payments-6c7-old-b` | Trước | Không sidecar, chưa kiểm chứng ambient | Yes | Có |
| `payments-9d2-new` | Sau | Có sidecar và Ready | Yes | Có |
| `payments-canary` | Sau | Có sidecar nhưng proxy NotReady | No/unknown | Phụ thuộc endpoint conditions |

Bảng chỉ mô phỏng. Phải dùng Pod UID/tạo lúc nào, labels, status và EndpointSlice thực, không suy từ tên chứa `old` hay `new`.

### 5.2. Vì sao lỗi có thể xảy ra theo tỷ lệ?

Nếu Service có 3 endpoints, hai endpoints không mesh, một endpoint có mesh, policy mTLS hoặc routing không tương thích có thể gây lỗi chỉ với một nhóm requests. Nhưng **không tự gán 2/3 xác suất lỗi**: load balancer, stickiness, retry, readiness, traffic shifting, weights và connection reuse có thể đổi tỷ lệ. Cần request ID và destination Pod/endpoint thật.

## 6. Sidecar mode: admission injection xảy ra ở thời điểm nào?

Với Istio sidecar auto-injection, admission webhook thường thay đổi **Pod khi được tạo** dựa trên nhãn/annotations và cấu hình revision/webhook tương ứng.

```text
Platform/namespace injection intent
            |
            v
Workload PodTemplate (labels, annotations, containers)
            |
            v
Deployment/ReplicaSet creates Pod
            |
            v
Kubernetes mutating admission webhook
            |
            +-- Inject sidecar/config into PodSpec
            +-- Or skip injection under selector/opt-out/policy
            +-- Or fail admission, depending availability/failurePolicy
            |
            v
Pod scheduled and started
            |
            v
Network interception + proxy ready + config sync
```

**Điểm then chốt:** Thêm label vào namespace **không** tự quay ngược thời gian và inject vào Pod đã chạy. Muốn Pods cũ nhận cấu hình mới thường cần tạo Pods mới qua rollout được duyệt. Trong bài điều tra, **không tự chạy `kubectl rollout restart`** chỉ vì thấy nhãn namespace thay đổi.

### 6.1. Thực trạng admission khác runtime

- Webhook chọn Pod tại creation time; nó không duy trì một cơ chế tự động sửa spec liên tục của Pod đang chạy.
- Pod tạo trước lúc bật injection thường vẫn giữ spec cũ.
- Pod mới có sidecar nhưng proxy có thể khởi động lỗi, không kết nối control plane hoặc không intercept.
- Một Pod có thể được **manual injection** trong manifest/template, không nhất thiết do automatic admission.
- Một số revision tags/canary design giữ Pod cũ ở revision khác, là trạng thái chuyển đổi có chủ ý.

## 7. Các nhãn Istio sidecar: namespace và revision

Những ví dụ thường gặp trong Istio sidecar installations:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop
  labels:
    istio-injection: enabled
```

Hoặc chọn revision/tag được platform quản lý:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop
  labels:
    istio.io/rev: stable
```

Đây là **ví dụ thiết kế**, không phải lệnh cần áp dụng. Tên revision `stable` chỉ là tag minh họa và phải được ánh xạ tới revision/control plane có thật.

### 7.1. Những câu hỏi cần đối chiếu

- Namespace có `istio-injection=enabled/disabled` hay `istio.io/rev=...`?
- Nhiều nhãn selector cùng tồn tại có tranh chấp không? Ưu tiên cụ thể phụ thuộc admission config/revision Istio.
- Workload/Pod template có annotation `sidecar.istio.io/inject` hay override không?
- Namespace có nhãn `istio.io/dataplane-mode=ambient` không? Nếu có, đây là câu hỏi **mode khác**.
- Pod được tạo trước hay sau lúc thay nhãn?
- Webhook selector thực có match Pod namespace/objectSelector không?
- Control plane revision/tag được triển khai có Ready không?
- Pod có nằm trong danh sách excluded/opt-out bởi system/platform policy?

**Không** coi nhãn namespace là bằng chứng đủ rằng Pod hiện có sidecar.

### 7.2. Hạn chế của lệnh grep nhãn

```bash
kubectl get namespace shop --show-labels
kubectl get namespace shop -o yaml
```

Một câu lệnh grep `istio-injection=enabled` chỉ cho thấy **metadata hiện tại của namespace**, không cho biết webhook xử lý Pod khi nó được tạo, và không phân biệt Istio ambient. Ghi cả Pod UID/create timestamp, template và admission evidence.

## 8. Tách Deployment metadata và Pod template

Ví dụ Deployment có nhãn ở sai vị trí:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  labels:
    sidecar.istio.io/inject: "true"
spec:
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: app
          image: example.invalid/checkout:v1
```

Nhãn trong `Deployment.metadata.labels` **không tự chuyển vào Pod template**. Ngoài ra `sidecar.istio.io/inject` thường được dùng theo cách annotation/selector phù hợp phiên bản, chứ không nên coi cách gắn một khóa tùy ý ở Deployment metadata là đủ.

Khi điều tra, xem cả:

```bash
# Pod template và runtime metadata, chỉ đọc
kubectl get deployment checkout -n shop -o yaml
kubectl get pod checkout-7d9 -n shop -o yaml

# Pod labels/annotations cụ thể
kubectl get pod checkout-7d9 -n shop --show-labels
kubectl get pod checkout-7d9 -n shop -o jsonpath='{.metadata.annotations}{"\n"}'
```

Workload có thể được tạo bởi Operator/Argo Rollouts/StatefulSet/Job thay vì Deployment. Phải chọn **controller đúng**, xem spec template thực và Pods hiện hành.

### 8.1. Thời điểm sửa template khác thời điểm Pod được tạo

Một Pod cũ có thể không phản ánh template mới, cho dù `kubectl get deploy -o yaml` đã hiển thị annotation injection. So `metadata.creationTimestamp` của Pods, ReplicaSet owner và template revision; đừng kết luận webhook “không làm việc” khi Pod chưa được tạo lại.

## 9. Nhận diện Pod sidecar đã được inject ở mức spec

Với Istio sidecar mode, nhiều bản Istio tạo container tên `istio-proxy` và metadata injection như `sidecar.istio.io/status`. Tuy nhiên tên/format có thể khác theo vendor/version hoặc injection thủ công. Dùng nhiều tín hiệu:

```bash
# Danh sách containers theo PodSpec (không chạy lệnh bên trong Pod)
kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'

# Init containers (có thể không có istio-init nếu dùng Istio CNI)
kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{.spec.initContainers[*].name}{"\n"}'

# Sidecar status annotation nếu deployment dùng
kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{.metadata.annotations.sidecar\.istio\.io/status}{"\n"}'

# Cấu hình đầy đủ Pod ở API
kubectl get pod checkout-7d9 -n shop -o yaml
```

**Không** quy tắc hóa “có `istio-init` mới là mesh”: Istio CNI hoặc implementation khác có thể thiết lập redirect mà không cần init container đó. Một sidecar có thể chạy dưới cơ chế Kubernetes native sidecar/init container semantics ở một số deployments; kiểm tra PodSpec/Status thực thay vì bắt buộc container list cố định.

### 9.1. Một output có istio-proxy chưa chứng minh proxy Ready

Nếu `.spec.containers` có `istio-proxy`, đây là **spec-level injection**. Tiếp tục xem:

- `.status.containerStatuses`, `ready`, `restartCount`.
- Pod events nếu init/sidecar chưa start.
- Proxy bootstrap/logs/kết nối control plane.
- Readiness gates/Pod readiness và EndpointSlice conditions.
- Traffic capture, mTLS/authorization logs và policy.

Do đó “proxy container present” không thay thế “effective traffic is meshed”.

## 10. PodStatus và readiness của sidecar

```bash
# Quan sát Pod ready/restarts, chi tiết container states
kubectl get pod checkout-7d9 -n shop -o wide
kubectl describe pod checkout-7d9 -n shop

kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" ready="}{.ready}{" restarts="}{.restartCount}{"\n"}{end}'
```

Ví dụ:

```text
app          ready=true  restarts=0
istio-proxy  ready=false restarts=7
```

Lúc đó Pod có thể đã được inject nhưng proxy chưa sẵn sàng. Điều cần xem là **tại sao**: sidecar image pull, resource pressure, certificate/SDS, xDS control-plane connectivity, readiness probe, bootstrap env, CPU/memory/cgroup, incompatibility, hoặc CNI/redirect setup.

### 10.1. Ready không đồng nghĩa mọi policy có hiệu lực

Một proxy Ready có thể:

- Chưa đồng bộ một route/cluster/listener liên quan flow cụ thể.
- Có config route sai destination host/port.
- Không intercept port bị exclude bởi cấu hình.
- Kết nối tới upstream DNS hoặc backend khác dự kiến.
- Bị policy authz deny một identity dù data plane khỏe.

Cần kiểm tra config/control plane sync, traffic và policy logs theo flow. **Không đánh đồng** readiness Probe PASS với “mọi request đi qua mesh và thành công”.

## 11. Webhook admission: vì sao kỳ vọng inject nhưng Pod không có sidecar?

Một số nguyên nhân tiêu biểu:

| Nhóm | Ví dụ | Bằng chứng cần |
|---|---|---|
| Namespace không được chọn | Sai label/revision hoặc selector | Namespace labels, webhook selectors |
| Pod opt-out | Annotation/label loại injection | Pod template và Pod annotations |
| Pod tạo trước khi bật | Running Pod spec cũ | CreationTimestamp, rollout history |
| Webhook selector khác | ObjectSelector/NamespaceSelector không match | MutatingWebhookConfiguration |
| Webhook không sẵn sàng | Service/endpoint/certificate/API reachability | Webhook config, events/admission errors |
| failurePolicy/timeout | Có thể fail admission hoặc bỏ qua mutation tùy policy | FailurePolicy thực và Pod creation events |
| Manual injection | Pod có proxy dù namespace không label | Manifest/template/revision metadata |
| Mesh mode ambient | Không kỳ vọng sidecar | Ambient labels, ztunnel/CNI enrollment |
| Host networking/exception | Workload bị loại theo mesh constraints | hostNetwork, webhook templates, platform config |
| Chọn sai Pod/cluster | So Pod canary/old/different namespace | Context, ownerRef, UID, EndpointSlice |

### 11.1. Đọc webhook configuration (nếu được cấp quyền)

```bash
# Resource cluster-scoped: cần quyền RBAC phù hợp
kubectl get mutatingwebhookconfigurations

# Chỉ xem webhook được owner xác nhận, tên là ví dụ
kubectl get mutatingwebhookconfiguration istio-sidecar-injector -o yaml

# Pod creation/admission events
kubectl describe pod checkout-7d9 -n shop
kubectl get events -n shop --sort-by=.lastTimestamp
```

Tùy revision, mỗi webhook có tên khác hoặc nhiều entries. Không đoán `istio-sidecar-injector` nhất thiết tồn tại; không tìm thấy object dự đoán không tự chứng minh Istio admission hỏng.

### 11.2. failurePolicy không phải nút thử tại runtime

Một webhook có `failurePolicy: Fail` có thể khiến Pod admission bị từ chối khi webhook không phản hồi (tùy điều kiện); `Ignore` có thể cho Pod được tạo mà không mutation trong trường hợp lỗi. Nhưng không thể suy Pod thiếu sidecar vì webhook fail-open chỉ từ `failurePolicy`: còn selectors, explicit opt-out, mode, template và timing. Cần admission events/control-plane logs/timestamp.

**Không chuyển failurePolicy sang Ignore** để cho Pods chạy bằng mọi giá: có thể tạo workload không mang security controls của mesh. Mọi thay đổi phải theo platform/security owner.

## 12. Revision và canary control plane: Pod có thể vào mesh nhưng sai revision

Một cluster Istio có thể chạy nhiều revisions để nâng cấp dần. Namespace hoặc Pod có thể chọn một revision/tag. Việc kiểm tra đúng không chỉ hỏi “có `istio-proxy`?” mà còn “proxy đang kết nối **control-plane revision nào**?”

```text
Namespace shop:
  istio.io/rev=stable

Actual Pods:
  checkout-old-a -> revision=1-21  (older)
  checkout-new-b -> revision=1-22  (target)
  checkout-new-c -> revision=1-22
```

Ví dụ version chỉ minh họa; nhãn/tag và control plane revisions phải lấy từ platform config thật. Pod cũ không tự thay revision khi namespace đổi tag; cần rollout có kiểm soát để tạo Pod mới.

Khi có `istioctl` đúng version và quyền:

```bash
# Chỉ đọc trạng thái proxy đăng ký/đồng bộ tới control plane
istioctl proxy-status

# Nếu hỗ trợ, giới hạn proxy cụ thể theo Pod namespace
istioctl proxy-status checkout-7d9.shop
```

Output/flags tùy phiên bản Istio/CLI; không coi lỗi công cụ (version mismatch/RBAC) là lỗi của proxy. Thực hiện đối chiếu proxy ID, control-plane instance/revision, trạng thái sync và timestamps.

### 12.1. Revision tag có thể thay ánh xạ

Tag `stable` có thể được platform đổi trỏ từ revision cũ sang revision mới. Pod đã inject trước đó vẫn giữ proxy image/bootstrap/cấu hình đã có cho tới khi được thay theo rollout. Vì vậy kết luận phải dựa trên Pod runtime và proxy control plane, **không** chỉ dựa vào ý nghĩa tag hiện tại.

## 13. Proxy hiện diện nhưng chưa chắc đã đồng bộ config từ control plane

Với Istio sidecar, Envoy nhận nhiều loại cấu hình qua xDS, thường gồm listener (LDS), route (RDS), cluster (CDS) và endpoint (EDS). Proxy có thể đang chạy nhưng một loại resource chưa đồng bộ, endpoint stale hoặc đang nhận config từ control plane không đúng revision.

Các lệnh chỉ đọc khi có `istioctl` và quyền phù hợp:

```bash
# Trạng thái tổng quát các proxies đăng ký với Istio control plane
istioctl proxy-status

# Kiểm tra listeners của một Pod (tùy CLI version)
istioctl proxy-config listeners checkout-7d9 -n shop

# Routes, clusters và endpoints; output có thể dài, cần scope
istioctl proxy-config routes checkout-7d9 -n shop
istioctl proxy-config clusters checkout-7d9 -n shop
istioctl proxy-config endpoints checkout-7d9 -n shop
```

**Đọc cho đúng:**

- `SYNCED` trên `proxy-status` hỗ trợ nhận định đã ACK một số resource types; không bảo đảm **route cụ thể** hay mTLS identity đúng thiết kế.
- `NOT SENT`, `STALE` hoặc trạng thái bất thường cần đối chiếu đúng version/control plane/revision và thời điểm.
- Proxy có thể chưa xuất hiện trong danh sách vì chưa bootstrap/không kết nối control plane, mode khác hoặc phạm vi quyền hiển thị; không khẳng định “không có mesh” chỉ từ absence trong một lệnh.
- `proxy-config` đọc cấu hình Envoy hiệu lực của Pod đã chọn; khác với Kubernetes CRDs dự kiến, và khác với traffic thực.
- Lệnh CLI có thể hỏi Envoy/admin hoặc kube-apiserver và cần RBAC; lỗi Forbidden/không tìm thấy proxy là **lỗi phép đo** hoặc scope trước khi là bằng chứng root cause.

### 13.1. Không dump secrets bừa bãi

Proxy có thể giữ certificates/keys, token hoặc metadata của trust domain và endpoint. Tránh truy xuất `proxy-config secret`/admin config dump chứa dữ liệu nhạy cảm khi không cần; nếu phải điều tra mTLS, làm theo quyền security, chọn trường, che thông tin. Không ghi cả Envoy config dump công khai để “cho dễ debug”.

## 14. Sidecar có mặt nhưng traffic redirect có thể không có

Sidecar trong PodSpec không tự chứng minh traffic đi qua nó. Istio sidecar mode thường có các cơ chế redirect lưu lượng ứng dụng tới Envoy:

- Init container thao tác iptables trong Pod network namespace (trong những cách cài đặt phù hợp).
- Istio CNI làm interception setup thay Pod init container trong các bản triển khai.
- Các biến thể eBPF/CNI, capture mode hoặc exclusion theo môi trường.

Những câu hỏi điều tra:

1. Pod thật dùng **Istio CNI** hay `istio-init`/phương thức khác để cài redirect?
2. Container `istio-proxy` có Ready không?
3. Nếu có init container, init đã chạy thành công hay đang lỗi permission/capability?
4. CNI DaemonSet đúng node Pod chạy có khỏe không?
5. Pod có bị loại khỏi interception vì cấu hình cổng/IP hay UID/GID không?
6. Outbound traffic có đi qua egress gateway/sidecar/ambient path đúng thiết kế không?
7. Lưu lượng thực có hiện trong proxy metrics/access logs/flow logs, cùng source/destination/time không?

**Cấm suy luận:** “Không thấy `istio-init` = sidecar không hoạt động” khi Istio CNI được sử dụng. Ngược lại, “CNI DaemonSet Ready” chưa bảo đảm từng Pod được capture đúng.

### 14.1. Lệnh Kubernetes chỉ đọc kiểm tra CNI

```bash
# Đúng node của workload
kubectl get pod checkout-7d9 -n shop -o wide

# Liệt kê DaemonSets được phép trong namespace control plane
kubectl get daemonsets -n istio-system
kubectl get pods -n istio-system -o wide

# Events của Pod lỗi để thấy failed sandbox/init nếu có
kubectl describe pod checkout-7d9 -n shop
```

Tên Istio CNI DaemonSet không cố định giữa các bản phân phối. Nếu host network dataplane bị quản lý bởi CNI khác, phải dùng log/controller của đúng sản phẩm; không xóa iptables hoặc restart CNI trên node để thử.

## 15. Annotations cấu hình bắt gói: port bị exclude

Trong Istio sidecar mode, một số hệ thống cho phép cấu hình capture theo cổng/IP bằng annotations trên **Pod template** hoặc injection metadata. Các tên thường gặp ở một số versions:

```yaml
metadata:
  annotations:
    traffic.sidecar.istio.io/excludeInboundPorts: "15020,15021"
    traffic.sidecar.istio.io/excludeOutboundPorts: "5432"
    traffic.sidecar.istio.io/excludeOutboundIPRanges: "198.51.100.0/24"
```

Ví dụ **chỉ để nhận diện**, không phải cấu hình khuyến nghị. Các cổng quản trị/probe và annotation keys/hành vi thực phụ thuộc phiên bản và injection template. Có thể còn các trường `includeInboundPorts`, `includeOutboundPorts`, `includeOutboundIPRanges` hoặc những cơ chế capture exclusions khác.

Nếu một Pod có sidecar và metrics HTTP tốt với vài service nhưng lưu lượng tới TCP/5432 không xuất hiện trong proxy telemetry:

- Có thể traffic đã được exclude theo thiết kế.
- Có thể telemetry không được bật hoặc không hỗ trợ giao thức/tags bạn tìm.
- Có thể app dùng IP/port/proxy khác bạn giả định.
- Có thể policy ẩn danh, egress gateway hoặc đường khác.
- Có thể flow đã hoàn thành trước cửa sổ logs.

**Không kết luận bypass chỉ từ thiếu một dòng access log.** Phải kiểm tra effective capture config, flow 5-tuple và điểm packet/connection thực.

### 15.1. Listener ứng dụng và listener proxy là hai đối tượng

Đối với inbound traffic, proxy có thể nghe listener trên cổng chuyển hướng được mesh cấu hình, sau đó forward tới ứng dụng nghe port dịch vụ. Dịch vụ còn phải có:

- Kubernetes Service port/targetPort đúng.
- EndpointSlice trỏ đúng Pod.
- Ứng dụng bind đúng container IP/port.
- NetworkPolicy cho phép path thích hợp.
- TLS mode/HTTP protocol classification phù hợp.

Sidecar injection không tự sửa một ứng dụng chỉ listen loopback hoặc một Service targetPort sai.

## 16. Đọc proxy logs mà không suy quá mức

Khi sidecar có trong Pod:

```bash
# Chỉ đọc log gần đây, có giới hạn và đúng container
kubectl logs -n shop checkout-7d9 -c istio-proxy \
  --since=10m --tail=200

# Logs container app để ghép request ID
kubectl logs -n shop checkout-7d9 -c app \
  --since=10m --tail=200

# Events/Pod status theo thời gian
kubectl describe pod checkout-7d9 -n shop
```

Các trường hữu ích tùy access-log format:

- Timestamp/request ID hoặc trace ID, direction (inbound/outbound).
- Downstream/upstream local/remote addresses/ports.
- `response_code` và `response_flags` (ví dụ no healthy upstream, local reset, route not found) khi sử dụng Envoy.
- Upstream cluster/host được chọn; L7 route/vhost nếu bật access logging.
- Peer identity/TLS mode hoặc connection security metadata nếu được ghi.
- Proxy xDS/connectivity errors, cert/SDS errors hoặc resource pressure.

**Bẫy:**

- Access logs có thể **không bật**, bị sampling hoặc chỉ log HTTP, không phải mọi TCP request.
- Một HTTP `503` do Envoy tạo khác 503 ứng dụng trả; cần response flags/upstream logs.
- App log không ghi “mTLS” không đồng nghĩa kết nối giữa proxies plaintext.
- Một proxy log 200 chỉ chứng minh **flow được log**, không chứng minh các endpoints khác cùng revision.
- Namespace/canary Pod khác với Pod đang chạy request lỗi có log khác nhau.

Chỉ xuất phần log tối thiểu, tránh token/cookies/PII và những private IP nhạy cảm.

## 17. Ambient mesh: không có sidecar vẫn có thể là thành viên mesh

Trong Istio **ambient** mode, workload Pods thường không mang container `istio-proxy`. Lưu lượng L4 được thu ở node-level dataplane bởi **ztunnel** với phần cấu hình CNI phù hợp. Một **waypoint** proxy (thường Envoy) có thể cung cấp chính sách/telemetry L7 cho services/workloads được cấu hình dùng nó; waypoint không phải mặc định cho mọi ambient flow.

Tổng quát:

```text
Source Pod (no Envoy sidecar)
       |
       | CNI marks/redirects traffic according to ambient enrollment
       v
Source-node ztunnel
       |
       | secure HBONE overlay when applicable
       v
Destination-node ztunnel
       |
       v
Destination Pod (may have no sidecar)

Optional: waypoint proxy in supported traffic path
          for selected L7 authorization/routing/telemetry
```

**Không dùng “số container trong Pod = 1” để khẳng định không vào mesh.** Với ambient, cần kiểm tra enrollment labels, ztunnel/CNI health, workload table, waypoint usage theo kiến trúc và flow.

### 17.1. Nhãn opt-in ambient

Một mẫu thường gặp:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop
  labels:
    istio.io/dataplane-mode: ambient
```

Có thể có override/exclusion ở Pod level theo cấu hình/version. Nhãn chỉ nói **ý định** của nền tảng, không chứng minh CNI/ztunnel đã nhận workload thực và L4 security đã thành công.

### 17.2. Enrollment và waypoint là hai câu hỏi khác nhau

- “Workload có nằm trong ambient mesh không?”: kiểm tra labels, ztunnel/CNI enrollment, L4 capture, identity, policy.
- “Traffic có qua waypoint để áp chính sách L7 không?”: kiểm tra waypoint config/attachment, Gateway API resources, route/policy và path thực.
- “Có mTLS không?”: cần biết hai đầu cùng mesh/đúng mode, ztunnel HBONE và policy; quan sát identity/session, không suy từ có label.
- “HTTP authorization policy có được áp không?”: phải xác định L7 enforcement path và attachment; **ambient L4 không tự thực thi mọi L7 policy**.

Một workload ambient có thể **đã được bảo vệ L4** nhưng thiếu waypoint cần thiết cho một tính năng L7, đó là **lỗi attachment/policy scope**, không phải “không vào mesh”.

## 18. Kiểm tra Istio ambient qua Kubernetes và ztunnel

Lệnh Kubernetes chỉ đọc:

```bash
# Namespace và Pod label/annotation, kiểm tra từng cấp
kubectl get namespace shop --show-labels
kubectl get pods -n shop --show-labels
kubectl get pod checkout-7d9 -n shop -o yaml

# Node mà Pod đang chạy
kubectl get pod checkout-7d9 -n shop -o wide

# Node-level dataplane pods/daemonsets (tên thực phải kiểm tra)
kubectl get daemonsets -n istio-system
kubectl get pods -n istio-system -o wide
```

Với Istio CLI có subcommand phù hợp phiên bản, có thể có các lệnh xem ztunnel workload/connection state:

```bash
# Đọc help bản istioctl đang dùng trước khi chọn cú pháp
istioctl ztunnel-config --help

# Ví dụ bản Istio hỗ trợ xem danh sách workloads
istioctl ztunnel-config workloads
```

**Caveat:** tên subcommands/options thay đổi theo Istio version và ambient implementation. Một lệnh CLI báo unknown subcommand là giới hạn của công cụ/version, không chứng minh ambient không hoạt động. Dùng các API/log/metrics đã được platform owner phê duyệt để xác minh ztunnel biết workload IP/namespace/service account/ambient mode.

### 18.1. ztunnel phải khỏe trên node liên quan

Một số lỗi chỉ xuất hiện ở Pods cùng node vì CNI node-specific capture hoặc ztunnel node agent gặp sự cố. Hãy so source/destination node, ztunnel Pods đúng nodes, readiness, restartCount, logs và metrics. Một ztunnel Pod Ready ở node khác **không** chứng minh node đang lỗi đã enroll đúng.

### 18.2. HBONE không tự bảo đảm mọi flow đi qua tunnel

Istio ambient có thể dùng HBONE (HTTP-based overlay network encapsulation) giữa ztunnels/waypoints cho traffic phù hợp. Nhưng một direct connection đến Pod ngoài mesh, excluded port, hostNetwork path hoặc cấu hình node đặc biệt có thể khác. Không khẳng định *mọi gói IP* từ Pod có ambient label đều được HBONE mã hóa; phải quan sát flow và policy.

## 19. Waypoint trong ambient: phân biệt L4 enrollment và L7 attachment

Một workload ambient có thể cần waypoint proxy cho L7 HTTP routing/authorization/telemetry. Tùy phiên bản, waypoint thường được quản lý qua Gateway API/mesh-specific resources và có liên quan label như `istio.io/use-waypoint` ở namespace/Service/Pod.

Ví dụ **chỉ để nhận diện ý định**:

```yaml
metadata:
  labels:
    istio.io/use-waypoint: shop-waypoint
```

Điều cần điều tra:

1. Có yêu cầu L7 waypoint cho flow này trong design không?
2. Waypoint tên `shop-waypoint` có được triển khai và Ready không?
3. Label/attachment scope thực ở namespace, Service hoặc workload nào?
4. Traffic direction và loại flow có đi waypoint theo mode/version không?
5. Policy `AuthorizationPolicy`/routing được attach vào đúng target và layer chưa?
6. Proxy đang nhận config và log/meter lưu lượng hay không?
7. Nếu L4 ztunnel PASS mà L7 rule không thực thi, đó có phải vì waypoint thiếu/mis-attachment?

**Không tự tạo waypoint hoặc patch label** khi đang chẩn đoán. Điều này có thể chuyển cả nhóm traffic sang một dataplane mới và đổi hành vi HTTP.

## 20. Sidecar và ambient cùng tồn tại: không suy một mô hình cho mọi Pod

Trong giai đoạn chuyển đổi, cluster có thể có:

| Workload | Dạng mesh thực | Bằng chứng phù hợp |
|---|---|---|
| `checkout-v1` | Sidecar | `istio-proxy`, status, xDS, redirect |
| `checkout-v2` | Ambient | Namespace/Pod enrollment, ztunnel trên node |
| `legacy-db` | Không mesh hoặc opt-out | Platform intent, no capture, policy approval |
| `gateway` | Gateway proxy riêng | Gateway deployment/connection logs |
| `job-migrate` | Ephemeral job có injection riêng | Job PodSpec lúc tạo và policy |
| `metrics-scraper` | Excluded/hostNetwork | Host networking/data-plane route |

Một namespace có label âm/dương xung đột hoặc vừa có ambient vừa có sidecar config cần được đánh giá theo **cấu hình admission/CNI thực của platform**, không khẳng định có hai lớp bảo vệ chồng lên nhau hay ưu tiên cố định.

**Sai lầm:** dùng `kubectl get pods -o jsonpath='{.spec.containers[*].name}'` trên một ambient Pod, thấy thiếu `istio-proxy` rồi quyết định restart. Pod ambient đúng có thể không bao giờ có sidecar theo thiết kế.

## 21. Linkerd: tên proxy và cơ chế injection không giống Istio

Trong nhiều Linkerd installations, workload opt-in injection qua annotation như:

```yaml
metadata:
  annotations:
    linkerd.io/inject: enabled
```

Annotation có thể nằm ở namespace hoặc workload Pod template theo logic Linkerd/version. Pod đã inject thường có container `linkerd-proxy` và có thể có `linkerd-init`, trừ các thiết lập dùng Linkerd CNI.

Đọc-only:

```bash
kubectl get namespace shop -o yaml
kubectl get deployment checkout -n shop -o yaml
kubectl get pod checkout-7d9 -n shop -o yaml

kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'
```

Nếu có Linkerd CLI đúng version và quyền:

```bash
# Tình trạng control plane/data plane; không sửa tài nguyên
linkerd check
linkerd check --proxy

# Nếu cài Linkerd Viz, công cụ metrics riêng có thể tồn tại
linkerd viz stat deploy -n shop
```

Cú pháp/tính năng của CLI có thể khác theo version; Linkerd Viz không mặc định được cài và metrics thiếu không chứng minh no-injection. Cũng cần kiểm tra workload Pod creation time, init/CNI intercept, sidecar Ready, identity issuer/control plane và traffic thực.

### 21.1. Không áp Istio-specific labels lên Linkerd

- `istio-injection=enabled` không phải nhãn opt-in Linkerd.
- `istio-proxy` không phải container proxy thường gặp của Linkerd.
- `istioctl proxy-status` không phải công cụ đo Linkerd sidecars.
- Linkerd có chính sách opaque ports, protocol detection, skips và injection exclusions riêng.

Nếu cluster có nhiều meshes, phải biết workload thực thuộc mesh nào và tránh double injection/capture conflicts. Không gắn đồng thời labels theo hai vendor để “tăng bảo vệ”.

## 22. Workloads đặc biệt: Jobs, init containers và hostNetwork

Không phải mọi Pod đều có vòng đời Deployment lâu dài.

### 22.1. CronJob/Job chạy nhanh

Một Job có thể hoàn thành trước khi operator kiểm tra `kubectl get pods`. Nếu Job cần mesh, sidecar lifecycle/termination và proxy readiness có thể ảnh hưởng thời gian hoàn thành hoặc điều kiện Terminated. Ghi Pod UID, ownerRef, creation timestamp, termination state và events; không suy từ `Completed` rằng mọi outbound flow đã đi mesh.

### 22.2. Init containers có thể chạy trước dataplane ready

Init container thực hiện DB migration có thể gửi network requests trước khi app/proxy/capture path sẵn sàng, tùy setup. Với Kubernetes native sidecar/mesh injection, startup ordering thay đổi theo phiên bản. Nếu chỉ init container fail DNS/mTLS, cần xem startup sequence và container logs, không đánh đồng với app traffic sau khi Pod Ready.

### 22.3. hostNetwork và workload privileged

Pods dùng `hostNetwork: true`, networking đặc biệt hoặc capabilities có thể bị injector bỏ qua hoặc có behavior interception không giống Pod chuẩn. Đọc spec và platform policy; **không** loại bảo mật bằng cách đổi hostNetwork khi ứng dụng cần host networking, hoặc cưỡng bức injection mà không có test plan.

### 22.4. Tài nguyên bị exclude vì lý do vận hành

System components, CNI agents, mesh control plane, jobs khởi tạo, workloads có trực tiếp thao tác mạng hoặc port health probes có thể được chủ platform chủ đích loại khỏi mesh. Nếu một Pod không có proxy, câu hỏi đầu tiên là **có phải nó phải vào mesh không?** Một workload nằm ngoài mesh theo thiết kế là trạng thái đúng, không phải sự cố.

## 23. mTLS và workload identity: proxy hiện diện không tự chứng minh secure flow

Mesh có thể dùng certificate và identity gắn với ServiceAccount/trust domain. Trong Istio, identity thường có dạng SPIFFE như:

```text
spiffe://cluster.local/ns/shop/sa/checkout
```

Đây là **mẫu minh họa**, trust domain và naming semantics có thể tùy biến. Cần phân biệt:

- Pod trong mesh có proxy/ztunnel, identity được cấp và xoay vòng đúng không?
- Source và destination có mode/capabilities mTLS tương thích không?
- PeerAuthentication/mesh policy yêu cầu mTLS strict hay có mode phù hợp cho legacy endpoints?
- AuthorizationPolicy có cho phép source identity/service account đúng không?
- Các bên kết nối qua sidecar, ambient ztunnel hoặc gateway nào?
- NetworkPolicy/CNI có ngăn kênh control plane/certificate issuance không?
- DNS/backend identity mismatch có làm certificate/SNI kiểm tra sai không?

Một Envoy access log có peer identity/certificate context phù hợp có thể hỗ trợ xác minh mTLS; một capture chỉ thấy ciphertext không chứng minh **đúng identity**, và một request HTTP 200 không chứng minh mTLS đang được yêu cầu. Ngược lại, `403` có thể do mesh AuthorizationPolicy hoặc ứng dụng, phải xác định bên trả.

### 23.1. PeerAuthentication STRICT và workloads không mesh

Nếu destination yêu cầu mesh mTLS ở chế độ nghiêm ngặt trong Istio sidecar mode, một source không được mesh intercept hoặc không có khả năng mTLS tương thích có thể không thiết lập connection phù hợp. Nhưng hành vi thực phụ thuộc mode/version/policy scope và cổng. Không kết luận “mTLS STRICT chắc chặn” từ một namespace label — cần đối chiếu policy hiệu lực, endpoint/proxy identity và connection error.

**Không tắt STRICT/AuthorizationPolicy làm phép thử mặc định.** Thay đổi đó làm giảm bảo mật và có thể che tình trạng rollout thiếu sidecar.

## 24. AuthorizationPolicy và routing rules không phải bằng chứng enrollment

Mesh control plane có thể chứa:

- Istio `PeerAuthentication`, `AuthorizationPolicy`, `DestinationRule`, `VirtualService`.
- `Gateway`/HTTPRoute hoặc resource policy tương ứng.
- Linkerd `Server`/authorization/identity policies, tùy release.
- CNI network policy, ingress/egress gateways.

Có policy object không nghĩa mỗi Pod đã có proxy/ztunnel để thực thi policy; nhiều policy có scope selectors/targets và mode-specific behavior. Trước khi đổ lỗi “authz policy không hiệu lực”, xác minh:

1. Workload có thuộc mode mesh nơi policy đó áp không?
2. Target selection labels/Service/namespace có match đúng không?
3. Policy áp ở source, destination, gateway, waypoint hay ztunnel?
4. Data plane đã nhận policy/config chưa?
5. Request cụ thể có đi qua enforcement point không?
6. Policy deny do identity nào và ở thời điểm nào?
7. App hoặc WAF có tự trả 403 độc lập mesh không?

**Không tự kết luận** từ việc policy CRD tồn tại hay namespace label trông đúng. Policy intent, dataplane delivery và actual enforcement là ba lớp khác nhau.

## 25. DNS, Service và EndpointSlice vẫn là nền tảng của một flow meshed

Một Pod có proxy Ready vẫn có thể lỗi vì Service DNS, endpoint, routing hoặc app.

```text
App -> name payments.shop.svc.cluster.local
  |
  +-- DNS error -> không có IP đúng
  |
  v
Service virtual IP / address resolution
  |
  +-- EndpointSlice no ready backend -> no healthy upstream
  |
  v
Mesh proxy/ztunnel path
  |
  +-- Bad route/cluster/authz/mTLS -> mesh-specific error
  |
  v
Destination Pod listener / application
  |
  +-- TCP RST, TLS fail, HTTP 503, gRPC UNAVAILABLE
```

Lệnh Kubernetes read-only:

```bash
kubectl get svc payments -n shop -o yaml
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payments -o yaml

kubectl get pod checkout-7d9 -n shop -o yaml
kubectl get pods -n shop -o wide
```

Nếu Service không có ready endpoint, một mesh gateway/sidecar có thể báo `503 no healthy upstream` dù membership và xDS vẫn đúng. Bước xác minh tiếp theo không phải gắn injection label mà là readiness/selector/port và backend logs.

## 26. Proxy 503 không có nghĩa luôn do mesh membership

Để cô lập:

| Hiện tượng | Các giả thuyết hợp lý | Bằng chứng |
|---|---|---|
| `no such host` trước TCP | DNS Pod search/CoreDNS/sidecar DNS capture | Resolver/IP thực, query/log |
| `connection refused` | Listener/port, proxy/local RST, backend NotReady | 5-tuple, packet RST origin, endpoint |
| `503 no healthy upstream` | EndpointSlice empty, Envoy endpoints/health | proxy-config endpoints, Service backend |
| `503 no route` | Route config, Host/SNI/authority, control-plane delivery | Proxy route table, request headers/log |
| `403 forbidden` | Mesh authz, WAF, app authorization | Source of response, policy verdict, request ID |
| TLS handshake fail | Identity/cert/mTLS policy, wrong endpoint/SNI | TLS/proxy logs, peer identity |
| TCP timeout | CNI/NetworkPolicy/routing/proxy startup/return path | Two-sided packet path, counters |
| Chỉ một Pod fail | Stale Pod, injection mode/revision, node dataplane | Per-Pod spec/status, node logs |
| Chỉ gRPC fail | HTTP/2, ALPN, route/protocol detection, app | gRPC status, proxy classification |
| Thời gian dài bất thường | Retry/circuit breaker/outlier detection/app queue | Envoy/app metrics, traces, timings |

**Một lệnh `curl` PASS** từ debug Pod có labels/namespace/ServiceAccount khác không chứng minh workload thật được mesh xử lý giống vậy; cần cùng identity/policy/context hoặc ghi giới hạn so sánh.

## 27. Kiểm tra lưu lượng thực: không dừng ở PodSpec

Bốn loại evidence có sức nặng khác nhau:

1. **Control intent:** namespace/workload labels, mesh policy và revision chỉ cho biết cấu hình mong đợi.
2. **Kubernetes runtime:** PodSpec có sidecar hoặc ambient enrollment đã được dataplane ghi nhận.
3. **Data plane state:** proxy/ztunnel Ready, nhận config, có identity/cert và listeners/routes/connection state.
4. **Flow-level evidence:** request có source/destination/timestamp/port cụ thể xuất hiện trong dataplane logs/metrics/traces hoặc packet captures phù hợp; các security/policy verdict đúng kỳ vọng.

Một kết luận chỉ đạt lớp 1–2 không được viết “mTLS đã được bật cho mọi kết nối”.

### 27.1. Đối chứng theo client, backend và timestamp

Ví dụ flow `checkout.shop → payments.shop.svc.cluster.local:8443`:

```text
Client Pod:         checkout-7d9 / node-A / serviceAccount checkout
Destination:        payments.shop.svc.cluster.local:8443
Service Endpoint:   payments-6c8-xyz / node-B / serviceAccount payments
Time:               2026-12-08T10:20:00+07:00
Request ID:         order-req-1842
Expected mesh path: Istio sidecar -> Istio sidecar, mTLS STRICT
```

Đây là **ví dụ giả định**. Với mode ambient cần thay mô tả path thành ztunnel/waypoint tương ứng. Sau đó xác minh **cả hai endpoints**; source mesh không chứng minh destination mesh.

### 27.2. Một kết nối có thể được retry sang endpoint khác

Proxy có thể retry HTTP/gRPC, đổi upstream host/port hoặc route theo headers. Client nhìn một request nhưng data plane tạo nhiều upstream attempts. Nếu một Pod backend chưa inject, request thất bại có thể xuất hiện không ổn định. Cần log upstream endpoint, retry count/flags và request ID, không chỉ tỷ lệ thành công tổng.

## 28. Lệnh đọc-only nền tảng trong Kubernetes

Bộ lệnh chỉ để điều tra một workload `checkout` ở namespace `shop`:

```bash
# Xác nhận context và namespace
kubectl config current-context
kubectl get namespace shop --show-labels

# Workload controller và effective Pod templates
kubectl get deployment checkout -n shop -o yaml
kubectl get replicasets -n shop -o wide

# Từng Pod và các container hiện hành
kubectl get pods -n shop -o wide
kubectl get pods -n shop --show-labels

kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'

kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{": "}{.ready}{"\n"}{end}'

# Pod creation time và owner UID
kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{.metadata.creationTimestamp}{"\n"}{.metadata.ownerReferences}{"\n"}'

# Pod events/log được phép
kubectl describe pod checkout-7d9 -n shop
```

Đây là lệnh quan sát; output chứa image names, internal IP, annotations và environment references, cần bảo vệ. `kubectl get ... -o yaml` có thể có metadata/PodSpec nhạy cảm; chỉ chia sẻ trường liên quan. Nếu `checkout-7d9` đã bị xóa/recreated, chọn **Pod UID/timestamp thực trong incident**, không tự lấy Pod mới thay thế evidence lịch sử.

### 28.1. Tách Deployment config, ReplicaSet history và current Pods

Đọc trình tự:

```text
Namespace labels now
        |
Deployment Pod template now
        |
ReplicaSet template that created each Pod
        |
Current PodSpec + creationTimestamp
        |
Current PodStatus/data plane
```

Một label mới trên namespace hoặc Deployment template có thể **chưa áp vào Pods đang sống**. PodStatus thuộc một thời điểm, container restart có thể xảy ra sau request lỗi; phải ghép timeline.

## 29. Matrix theo Pod: phát hiện rollout hỗn hợp

Tạo bảng quan sát thay vì chỉ ghi “namespace đã enable”:

| Pod UID/name | Node | Creation time | Mesh mode | Proxy/ztunnel evidence | Ready | Revision | Endpoint ready |
|---|---|---|---|---|---|---|---|
| A/`checkout-old-1` | node-A | T-2 ngày | Sidecar expected | No proxy | Yes | Unknown | Yes |
| B/`checkout-new-1` | node-A | T-10 phút | Sidecar | Envoy Ready | Yes | rev-current | Yes |
| C/`checkout-new-2` | node-B | T-10 phút | Sidecar | Envoy NotReady | No | rev-current | No |
| D/`checkout-ambient-1` | node-C | T-1 giờ | Ambient | ztunnel recognizes workload | Yes | ambient | Yes |

Bảng chỉ minh họa **các mode có thể cùng tồn tại**. Khi tập hợp data thật:

- Không gán mode ambient chỉ vì thiếu sidecar: cần intent và dataplane evidence.
- Không gán `rev-current` chỉ vì namespace tag trỏ revision đó hiện nay.
- Không gán Pod Ready = endpoint ready vô điều kiện: cần EndpointSlice conditions thực.
- Ghi Pod UID, bởi container names có thể trùng giữa Pods mới/cũ.
- Nếu thấy các backend thuộc mode/revision không đồng nhất, hỏi platform owner giai đoạn rollout/transition có được thiết kế như vậy không.

### 29.1. Tại sao chỉ đếm số containers trong Deployment có thể sai?

Deployment hiện tại được sửa template nhưng chưa rollout xong; Service có thể vẫn chọn Pods của ReplicaSet trước. Vì vậy “template có proxy” không chứng minh **mọi backend** phục vụ request hiện tại có proxy.

## 30. Môi trường test phải giống runtime identity

Một “debug Pod” mới được tạo trong namespace khác hoặc có labels khác có thể:

- Không được inject dù workload lỗi được inject.
- Có sidecar/ambient khác mode của workload.
- Có Kubernetes ServiceAccount khác → mesh identity/mTLS AuthorizationPolicy khác.
- Có NetworkPolicy ingress/egress khác.
- Có DNS policy khác, init container khác.
- Được schedule node khác → CNI/ztunnel khác.
- Đi proxy/egress gateway khác.
- Thiếu app retries/headers/ALPN ảnh hưởng HTTP routing.

Nếu cần dùng debug Pod vì production image tối giản, phải có approval và ghi **chênh lệch context**. Không dùng Pod debug PASS để xóa giả thuyết workload thật fail nếu chưa có chứng cứ nó chịu cùng interception và policy.

### 30.1. Lệnh kiểm tra trong Pod không hoàn toàn “chỉ đọc”

`kubectl exec -- cat /etc/resolv.conf` chỉ đọc file nhưng tương tác với Pod. `kubectl exec -- curl ...` phát traffic, có thể tạo logs/side effects ở endpoint. Chỉ probe health endpoint được phép, hạn chế tần suất, timeout và dữ liệu nhạy cảm. Không tạo test load hoặc gửi POST nghiệp vụ trên production mà không được chấp thuận.

## 31. Gói tin và socket: quan sát ở điểm nào?

Trong Istio sidecar, packet đi từ app tới Envoy qua local redirect, sau đó proxy tạo upstream connection. Với ambient, ztunnel ở node và optional waypoint tạo các ranh giới khác. Network capture cần chọn đúng điểm:

```text
Sidecar:
 app socket -> local redirect -> Envoy inbound/outbound
            -> node CNI -> destination proxy -> destination app

Ambient:
 app socket -> node CNI capture -> source ztunnel
            -> (HBONE / waypoint if applicable)
            -> destination ztunnel -> destination app
```

Một `ss` trong application container có thể thấy socket local app→service; capture node có thể thấy connection giữa proxies/ztunnels chứ không phải original app 5-tuple. Một `tcpdump` trong Pod network namespace có thể ghi loopback traffic, nhưng thiếu host/ztunnel HBONE path.

**Chú ý:** Tác động từ encryption/TLS, packet offload, eBPF CNI, network namespace và sidecar redirection khiến packet capture ở một interface chỉ đại diện một đoạn. Đừng “chứng minh không mTLS” vì capture ở socket application → local proxy không được mã hóa; đoạn giữa proxies mới có thể dùng mTLS.

### 31.1. Khi nào đủ dùng proxy metrics/log?

Một flow có request ID và upstream Pod/IP được ghi trong proxy access log cùng timestamp cho thấy proxy đã xử lý flow đó. Nếu cần khẳng định policy/mTLS, phải xem metadata tương ứng hoặc targeted dataplane metrics/config, không chỉ số requests tăng. Access logs có thể bị tắt/sampling; vắng log không chứng minh bypass.

## 32. Tách mesh khỏi DNS, routing, TCP, TLS và HTTP

Trước khi đụng injection, phân loại điểm thất bại:

| Bằng chứng | Lớp nghi vấn ưu tiên | Đừng suy |
|---|---|---|
| `no such host` hoặc NXDOMAIN | DNS, namespace, search path | Bắt buộc do thiếu sidecar |
| DNS trả Service IP đúng, TCP timeout | Routing, NetworkPolicy, mesh intercept, backend | CoreDNS hỏng |
| TCP RST trước TLS | Listener, proxy reset, network policy reject | Chắc do cert |
| Envoy upstream cluster empty | Endpoint/config sync/backend readiness | Cần bật injection namespace |
| TLS cert unknown/identity deny | Mesh mTLS trust/cert hoặc app TLS | Mesh enrollment chắc chắn sai |
| Proxy 503 với UF/NR flags | Upstream connect/config, endpoint, policy | Pod phải restart là hết |
| HTTP 401/403 từ app | Authn/authz ứng dụng | Mesh AuthorizationPolicy chặn |
| HTTP 403 từ Envoy policy | Mesh authz effective target/identity | App business logic sai |
| Chỉ Pod old fail | Stale injection/template/revision | Mesh toàn cluster down |
| Chỉ Pod một node fail | CNI/ztunnel/node-level path | Namespace label sai |
| gRPC UNAVAILABLE | Transport, L7 route, timeout, identity | DNS luôn lỗi |

Muốn phân biệt **proxy-generated** với **application-generated** 503/403, đối chiếu headers/log response flags/traces và backend request ID, không chỉ HTTP status.

### 32.1. HTTP/2, gRPC, QUIC có đường proxy khác nhau

Envoy/gateway có thể nhận dạng và route HTTP/1.1, HTTP/2/gRPC tùy service port naming, app protocol annotation và ALPN. UDP/QUIC có hỗ trợ/capture khác giữa mesh products/modes/versions. Một TCP health check thành công không chứng minh UDP/443/QUIC nằm trong mesh, và một HTTP/1.1 request không kiểm chứng gRPC streaming. Bài này ưu tiên **xác nhận enrollment và path**, sau đó mới đào sâu protocol-specific failure.

## 33. Ma trận giả thuyết — phép thử phản chứng

| Giả thuyết | Dự đoán nếu đúng | Evidence có thể bác bỏ |
|---|---|---|
| Namespace có label nhưng Pod cũ chưa inject | Old Pod creation trước label, không proxy | Old Pod có proxy/ambient enrollment có hiệu lực |
| Pod opt-out injection | Template annotation/label quy định skip | Admission/webhook chỉ rõ Pod được chọn |
| Sai revision | Pod proxy nối control plane khác kỳ vọng | Proxy/revision state đúng target |
| Webhook fail-open | Một số Pods được tạo không mutation khi webhook timeout | Logs/events cho thấy skip có chủ ý hoặc mode ambient |
| Có sidecar nhưng proxy không Ready | Container status false/restarts, init errors | Proxy Ready và xử lý flow |
| Istio CNI lỗi một node | Pods node đó thiếu capture, các node khác khỏe | Capture và proxy path vẫn đúng ở node đó |
| Port outbound bị exclude | Effective capture config có exclusion tương ứng | Flow trên port đó có proxy evidence |
| Ambient Pod được coi sai là no-mesh | Có ambient label + ztunnel workload entry | Thiếu enrollment/config thực |
| Ambient L7 không áp | Waypoint chưa attach/không xử lý flow | Waypoint nhận traffic/policy đã áp đúng |
| Linkerd injection lỗi | Pod thiếu `linkerd-proxy` với intent đã xác nhận | Đang dùng mesh khác hoặc Pod opt-out hợp lệ |
| Mất DNS, không phải mesh | QNAME không resolve, trước TCP | App có remote IP và proxy refused |
| Endpoints không Ready | Service EndpointSlices empty/stale | Backend ready, upstream config đúng |
| Mesh identity mismatch | mTLS peer identity/policy deny | Identity và policy đúng, lỗi app auth |
| Proxy đã vào mesh nhưng sidecar log rỗng | Access logging disabled/sampled | Bounded flow evidence cho thấy bypass |
| Quá trình nâng cấp hỗn hợp | Proxy versions/revisions khác giữa Pods | Tất cả Pod UIDs cùng đúng revision |
| HostNetwork excluded có chủ đích | Policy design loại workload đó | Intent yêu cầu mesh cho hostNetwork và dataplane hỗ trợ |

Phép thử tốt là phép có dự đoán và **cách bác bỏ**; không chỉ thu thập thêm log rồi thay cấu hình.

## 34. Quy trình chẩn đoán 14 bước

### Bước 1 — Xác định flow thực

Ghi source/destination Service, namespace, Pods và port/protocol, timestamp, request ID, error. Chỉ một flow đại diện trong phạm vi được phép.

### Bước 2 — Xác minh Kubernetes context và mesh platform

Đúng cluster, revision, sản phẩm/phiên bản, sidecar/ambient/Linkerd mode. Không mở `istio-system` rồi suy mọi thứ dùng Istio.

### Bước 3 — Xác định intent của workload

Đọc platform policy được owner xác nhận và namespace/workload labels/annotations. Phân biệt opt-in, opt-out, mode, revision.

### Bước 4 — Liệt kê toàn bộ Pod endpoints

Đọc Service selector/EndpointSlice, Deployment/ReplicaSets; không lấy một Pod mẫu đại diện. Ghi Pod UID, node và creation timestamp.

### Bước 5 — Đối chiếu admission với runtime PodSpec

Trong sidecar mode, xem containers/init/annotations, template và webhook selectors. Trong ambient, xem enrollment labels/CNI/ztunnel. Không coi thiếu init là luôn fail.

### Bước 6 — Xem readiness và events

Sidecar/ztunnel/node-level agents Ready, restarts, bootstrap/init errors, image pull/resource pressure; kiểm tra cả source và destination.

### Bước 7 — Xác minh revision/control plane

Với sidecar dùng `istioctl proxy-status`/proxy-config khi có quyền; với ambient xem ztunnel state; Linkerd dùng CLI/certificate health tương ứng. Ghi version/revision.

### Bước 8 — Xác minh intercept capture config

Đọc exclusions, CNI setup, port/protocol, hostNetwork và traffic direction. Sidecar có mặt chưa đồng nghĩa mọi flow được bắt.

### Bước 9 — Xác minh service discovery và endpoints

DNS đúng FQDN/ClusterIP, Service ports, EndpointSlices Ready, app listener. Mesh không tự sửa DNS/targetPort sai.

### Bước 10 — Kiểm tra NetworkPolicy và đường mạng

CNI, namespace/Pod labels, service dataplane, return route, DNS, TCP, HBONE/waypoint hoặc mTLS ports theo kiến trúc; đừng mở all ports để thử.

### Bước 11 — Ghép proxy/ztunnel logs và một request

Giới hạn time window; đọc source/dest flow, response flags, upstream host, retry count, policy/identity verdict, mesh metrics. Nếu không có access logs, không coi là không có traffic.

### Bước 12 — Tách mesh error khỏi ứng dụng

DNS error, TCP connect, proxy upstream, mTLS, HTTP/gRPC status, app handler logs. Một 503 cần xác định bên tạo và lý do.

### Bước 13 — Kết luận theo bốn lớp

Intent → enrollment → dataplane health → effective traffic. Nêu “đã thấy/chưa thấy/chưa đo được” và phạm vi Pods/flows, không kết luận toàn fleet từ một Pod.

### Bước 14 — Chuyển owner và hậu kiểm

Nếu cần rollout/relabel/policy/revision update, chủ platform/security phê duyệt và có rollback. Sau thay đổi, kiểm tra **mọi endpoint Pods liên quan**, mesh identity/config sync và các luồng TCP/TLS/HTTP cũng như dịch vụ ngoài mesh theo thiết kế.

## 35. Thực hành lập bảng xác minh trước khi kết luận

Mẫu ngắn:

```text
Cluster / context:
Namespace / workload:
Expected mesh product:
Expected mode: sidecar | ambient | Linkerd | exempt
Expected revision:
Policy owner/source:
Service endpoint Pods (UID, node, age):
Pod template labels/annotations:
Running Pod labels/annotations:
Injection/admission observed:
Data plane status (per-Pod or per-node):
CNI/iptables/redirect status:
Control-plane connection and sync:
Traffic sample (timestamp, request ID, tuple):
Policy/mTLS verdict:
Application/TCP/TLS/HTTP result:
Unverified items:
Remediation owner:
Change ticket and rollback:
Post-change validation:
```

Không điền “PASS” khi không có phép đo thực. Nếu rollout cố ý có mode hỗn hợp, phải ghi rõ **allowed exception** và acceptance criteria của từng nhóm Pod.

## 36. Ca thực hành A — namespace label bật nhưng Pod cũ chưa inject

**Triệu chứng:** Sau bật `istio-injection=enabled` trên namespace `shop`, chỉ một phần traffic `checkout → payments` bị lỗi khi policy chuyển sang STRICT.

**Dữ liệu giả định:**

```text
Namespace labels now:
  istio-injection=enabled

payments-old-a created 2 days ago:
  containers: app
  ready: true

payments-new-b created 10 minutes ago:
  containers: app, istio-proxy
  proxy ready: true

Service EndpointSlice:
  both Pods are still eligible endpoints
```

**Phân tích:** Injection diễn ra ở Pod creation; label hiện tại không sửa Pod cũ. Có thể đang có tập endpoints hỗn hợp với mTLS behavior khác nhau. Nhưng HTTP errors vẫn cần gắn với actual endpoint và policy, chưa thể quy ngay cho STRICT.

**Phép thử:** So Pod creation/UID, owner ReplicaSet, EndpointSlice, actual flow log, proxy identity và policy. Owner chuẩn bị rollout có kiểm soát nếu design yêu cầu mọi backend là meshed; không tự restart toàn namespace.

## 37. Ca thực hành B — Deployment metadata có label nhưng Pod template không có

**Bằng chứng:** `kubectl get deployment checkout -o yaml` thấy nhãn injection trong `metadata.labels` của Deployment; `spec.template.metadata.labels/annotations` không có nhãn/annotation injection theo yêu cầu platform. Namespace không có injection default.

**Phân tích:** Deployment metadata không tự được sao chép vào Pod template. Automatic injection thường xét Pod tại admission theo namespace/Pod selectors; nhãn trên parent Deployment không chắc ảnh hưởng.

**Phép thử:** Đọc actual PodSpec/annotations, template, mutating webhook selectors, admission events. Để sửa phải chỉnh vị trí config bằng owner/release pipeline, không patch trực tiếp production Pod.

## 38. Ca thực hành C — proxy container có nhưng NotReady

**Dữ liệu:**

```text
spec.containers: app istio-proxy
status:
  app ready=true
  istio-proxy ready=false restarts=7
events:
  readiness probe failed
```

**Phân tích:** Spec-level enrollment đã có nhưng data plane chưa healthy. Các nguyên nhân có thể là control-plane connection, cert/SDS, image/resource/bootstrap hoặc readiness probe. Không coi thiếu proxy là nguyên nhân vì proxy hiện hữu.

**Phép thử:** Xem đúng Pod events, proxy logs có giới hạn, proxy-status theo revision và kubelet/resource pressure; xác định lỗi trước khi thay resource/restart.

## 39. Ca thực hành D — pod được inject nhầm revision

**Bối cảnh:** Namespace đã chuyển tag `stable` sang control plane mới nhưng một số Pods cũ vẫn giữ proxy bootstrap/revision trước migration.

**Phân tích:** Một namespace tag hiện tại không làm sidecar image/config của Pods đang chạy tự đổi revision. Proxy version/control plane có thể khác giữa endpoints, gây sự khác biệt route/mTLS/security configs.

**Phép thử:** Pod creation timestamps, image/annotations, `istioctl proxy-status` và endpoints per-UID; so version/revision mong đợi với runtime. Owner quyết định rollout stage/rollback, không tự đổi webhook/revision labels tùy tiện.

## 40. Ca thực hành E — webhook fail-open tạo Pod không có sidecar

**Bối cảnh:** Một Pod mới được tạo trong namespace sidecar-enabled nhưng không có `istio-proxy`. Cùng thời điểm, Kubernetes events/admission logs ghi webhook timeout; webhook có `failurePolicy: Ignore` trong cấu hình thực.

**Giả thuyết:** Pod được admit mà không mutation do webhook unavailable. Nhưng cần loại trừ selector/opt-out/mode khác và xác minh events gắn đúng Pod UID/time.

**Phép thử:** Xem mutating webhook config, selectors, CABundle/service availability theo owner, admission logs, Pod creation time và template. Không sửa failurePolicy/rolling restart trước khi platform team xác nhận nguyên nhân; fail-open có thể là rủi ro security cần escalated review.

## 41. Ca thực hành F — sidecar không có istio-init nhưng Istio CNI đang dùng

**Dữ liệu:** Pod có `istio-proxy` Ready, không có init container `istio-init`; node có Istio CNI DaemonSet phù hợp và flow metrics chứng minh traffic qua proxy.

**Phân tích:** Đây có thể là thiết kế bình thường của Istio CNI. Kiểm tra chỉ bằng sự hiện diện `istio-init` sẽ false negative.

**Phép thử:** PodSpec, CNI owner/node readiness, redirect config và proxy flow logs. Không thêm init container bằng tay hoặc sửa Pod security context khi chưa có evidence.

## 42. Ca thực hành G — outbound port bị exclude

**Triệu chứng:** HTTP tới Service A có proxy telemetry, nhưng traffic TCP/5432 tới database B không có và một chính sách mesh dự kiến cho database không được áp.

**Bằng chứng:** Pod template hoặc effective redirection config có `excludeOutboundPorts: "5432"` theo deployment/version.

**Phân tích:** Có thể đó là opt-out có chủ đích cho database/probe, hoặc sai config mới tạo bypass. Vắng access log TCP cũng có thể vì telemetry chưa bật, nên cần flow/tuple/capture trước khi kết luận.

**Phép thử:** Kiểm tra annotated template, actual Pod intercept, source socket port, proxy L4 metrics và network trace. Owner quyết định capture port này có phù hợp protocol/security không; không xóa exclusion để thử mù.

## 43. Ca thực hành H — workload ambient không có sidecar nhưng đã vào mesh

**Dữ liệu:**

```text
Namespace shop:
  istio.io/dataplane-mode=ambient
Pod containers:
  app only
Node dataplane:
  ztunnel on node is Ready
Workload table:
  pod IP/service account enrolled (verified)
Flow:
  ztunnel logs/metrics show secure path for representative request
```

**Phân tích:** Không thấy `istio-proxy` trong Pod là **bình thường** với ambient mode. Cần xác nhận enrollment/ztunnel + actual traffic, không tự bật sidecar injection để “bổ sung mesh”.

**Bẫy:** ztunnel Ready và workload entry không tự chứng minh waypoint L7 đang được attach; đó là phép kiểm tra riêng.

## 44. Ca thực hành I — ambient L4 hoạt động nhưng waypoint L7 chưa được attach

**Triệu chứng:** Pods ambient giao tiếp TCP thành công, có flow qua ztunnel, nhưng HTTP AuthorizationPolicy dự kiến chặn một path lại không áp. Operator cho rằng ambient enrollment hỏng.

**Dữ liệu đối chứng:** ztunnel nhận diện workload/service account; bảo vệ L4 hoạt động. Tuy nhiên waypoint deployment/attachment cho Service `payments` chưa tồn tại hoặc nhãn `istio.io/use-waypoint` không chọn đúng waypoint theo kiến trúc hiện hành.

**Phân tích:** Ambient ztunnel L4 và waypoint L7 là **hai lớp chức năng**. Có thể đã vào ambient mesh đúng nhưng chưa có enforcement point cho L7 policy. Phải xác minh policy target, mode và traffic direction theo phiên bản Istio.

**Phép thử:** Đọc namespace/Service/workload waypoint labels, Gateway API resources do platform tạo, Ready status của waypoint, route/policy config và actual waypoint logs. Không tạo waypoint hay gắn nhãn thay production traffic khi chưa có change control.

## 45. Ca thực hành J — ztunnel node-A lỗi, Pod node-B bình thường

**Triệu chứng:** Các Pods ở node-A có ambient label nhưng không thiết lập được secure path tới Service; Pods cùng namespace, labels tương đương trên node-B chạy tốt.

**Giả thuyết:** ztunnel của node-A, CNI redirect/node network hoặc node resource pressure ảnh hưởng capture. Nhưng cũng có thể workload Pod node-A khác config hoặc bị NetworkPolicy khác theo node topology.

**Phép thử:** Xác minh ztunnel DaemonSet Pod trên chính node-A, restarts/readiness/logs, workload enrollment, source/dest Pod IP, route/NetworkPolicy và bounded traffic test. So với node-B, cùng qname, port, policy và time.

**Không làm:** Restart cả ztunnel DaemonSet hoặc tắt Istio CNI một cách mù quáng; đây là các thành phần bảo vệ nhiều workloads.

## 46. Ca thực hành K — Linkerd namespace opt-in nhưng Pod chưa được inject

**Bối cảnh:** Namespace `shop` có annotation `linkerd.io/inject: enabled`; một Pod cũ không có `linkerd-proxy`, Pod mới có.

**Phân tích:** Linkerd proxy injection cũng phụ thuộc admission và thời điểm Pod được tạo. Tên container Linkerd **khác `istio-proxy`**, nên script chỉ grep `istio-proxy` sẽ báo sai. Nếu dùng Linkerd CNI, `linkerd-init` có thể không xuất hiện.

**Phép thử:** So current namespace annotations, Pod template, Pod creationTimestamp, actual `spec.containers`, status, injection logs, Linkerd CLI `check --proxy` nếu hỗ trợ. Nếu Pod có annotation opt-out hoặc nằm trong scope excluded, đó có thể là thiết kế. Không cưỡng bức double injection với Istio.

## 47. Ca thực hành L — workload hostNetwork nằm ngoài mesh theo thiết kế

**Bối cảnh:** Một DaemonSet network agent dùng `hostNetwork: true`, privileged permissions và cần direct node networking. Namespace có nhãn sidecar injection nhưng Pod không có sidecar.

**Phân tích:** Có thể injection được loại theo platform policy để tránh phá mạng hoặc do mode không hỗ trợ; việc thiếu proxy không tự là lỗi. Cần biết **intent của workload này** và các exception đã được security owner duyệt.

**Phép thử:** Đọc PodSpec/hostNetwork, admission selectors/annotations, platform exception policy, node/network requirement. Không đổi hostNetwork hay ép proxy vào agent để đạt chỉ số “100% containers have proxy”, vì có thể gây outage node.

## 48. Ca thực hành M — authorization deny do service account identity

**Triệu chứng:** Pod có Envoy sidecar Ready, xDS SYNCED; TCP/mTLS tới destination được thiết lập nhưng request trả 403 từ mesh authorization layer.

**Bằng chứng giả định:** Source Pod dùng ServiceAccount `checkout-debug` nhưng policy chỉ cho `checkout`; proxy log/identity metadata khớp việc deny. Một debug Pod cùng namespace nhưng SA khác cho kết quả khác workload production.

**Phân tích:** Workload **đã vào mesh**; lỗi là identity/policy scope, không phải thiếu injection. Namespace label đúng không tự trao quyền truy cập vào Service.

**Phép thử:** Xác minh Pod serviceAccountName, peer identity, policy selectors/targetRefs, traffic path và source of 403. Owner điều chỉnh identity/policy theo least privilege nếu thiết kế yêu cầu; không tắt AuthorizationPolicy để “sửa nhanh”.

## 49. Ca thực hành N — Envoy 503 vì EndpointSlice không có backend ready

**Dữ liệu:**

```text
Pod checkout:
  app Ready; istio-proxy Ready
istioctl proxy-status:
  proxy SYNCED
payments Service:
  port 8443 -> targetPort 9090
EndpointSlice:
  no ready backend endpoint
checkout request:
  503 no healthy upstream
```

**Phân tích:** Control plane và sidecar có thể khỏe, nhưng downstream Service không có backend. Cần xem selector, Pod readiness/port, EndpointSlice và application Deployment; 503 không tự chứng minh proxy thiếu injection.

**Phép thử:** So Service/EndpointSlice, Envoy cluster/endpoints và backend logs tại cùng timestamp. Không restart CoreDNS hoặc bật injection trên namespace chỉ vì Service trả 503.

## 50. Ca thực hành O — DNS sai namespace trước khi kết nối mesh

**Bối cảnh:** Pod `checkout` ở namespace `shop` gọi `http://billing:8080` nhưng Service `billing` nằm trong namespace `finance`. DNS với tên ngắn `billing` trả NXDOMAIN; sidecar có mặt và Ready.

**Phân tích:** Resolver có thể thử `billing.shop.svc.cluster.local`, không phải Service ở `finance`. Vấn đề ưu tiên là tên/namespace/search path, không phải injection.

**Phép thử:** Đọc `/etc/resolv.conf` trong đúng Pod, query FQDN `billing.finance.svc.cluster.local.` (theo cluster domain thực), xem Service object và actual app DNS error. Sau khi name resolution hoạt động, kiểm tra tiếp mesh routing/mTLS/TCP theo policy.

**Kết luận:** Proxy Ready không làm một hostname sai namespace trở nên hợp lệ.

## 51. Ca thực hành P — mesh có mặt nhưng connection đi đường exclude/proxy khác

**Bối cảnh:** Pod đã inject sidecar và có metrics HTTP/gRPC thông thường, nhưng request tới một external address không xuất hiện trong access logs; network capture thấy traffic đi qua corporate proxy/direct egress khác dự kiến.

**Giả thuyết cạnh tranh:**

- Port/IP đích được exclude khỏi interception.
- Ứng dụng dùng HTTP forward proxy, DNS và destination thực khác origin.
- App dùng hostNetwork/capability/socket options đặc biệt.
- Access logging bị tắt hoặc sampling, không phải bypass.
- Ambient/sidecar mode/path không giống sơ đồ nhóm đang sử dụng.
- Egress gateway áp dụng ở chặng khác, và operator xem sai proxy logs.

**Phép thử:** Ghi URL/proxy mode, local remote socket IP, effective capture config, Pod/netns node mode, Envoy/ztunnel metrics và packet capture đúng ranh giới. Không kết luận “mesh không bảo vệ” chỉ vì proxy log ứng dụng không có một request.

## 52. Bài tập tự luyện có đáp án

### Bài 1 — Namespace có istio-injection=enabled: có đủ kết luận tất cả Pods đều meshed?

**Đáp án:** Không. Nhãn hiện tại thể hiện intent/selector, injection diễn ra khi tạo Pod. Pods cũ, opt-out, mode ambient, webhook lỗi hoặc template khác có thể khiến runtime khác. Cần đối chiếu **từng Pod UID, spec/status và flow**.

### Bài 2 — Pod có istio-proxy nhưng status ready=false, gọi là chưa vào mesh?

**Đáp án:** Nên mô tả chính xác: Pod **đã được inject ở spec** nhưng dataplane chưa Ready; không được kết luận traffic đã an toàn và hiệu lực. Xem proxy logs, events, xDS/cert/CNI và thời điểm.

### Bài 3 — Sidecar vắng mặt trong ambient Pod có phải lỗi?

**Đáp án:** Không mặc định. Ambient mesh chủ yếu dùng ztunnel node-level và tùy thiết kế waypoint L7. Cần xác minh `istio.io/dataplane-mode=ambient`, workload enrollment, CNI/ztunnel và flow; không yêu cầu `istio-proxy` trong Pod.

### Bài 4 — Namespace đổi istio.io/rev=stable, Pod cũ có tự đổi proxy revision?

**Đáp án:** Không. Pod đang chạy vẫn có PodSpec/bootstrap và proxy phiên bản cũ theo lúc tạo, trừ cơ chế được thiết kế riêng. Cần kiểm tra runtime và rollout/Pod creation; thay revision nhãn không inject lại Pod cũ.

### Bài 5 — Nhãn trên Deployment metadata có mặc định đi vào Pod template?

**Đáp án:** Không. Phải xem `spec.template.metadata` và actual Pod metadata, bởi webhook/admission xét Pod được tạo, không suy từ top-level labels của Deployment.

### Bài 6 — Có istio-proxy nhưng thiếu istio-init, đó là bằng chứng injection lỗi?

**Đáp án:** Không. Istio CNI có thể thiết lập traffic redirect thay init container. Cần kiểm tra CNI mode/health/flow; không dùng `istio-init` là điều kiện bắt buộc.

### Bài 7 — Làm sao xác minh workload nào thật nhận request từ Service?

**Đáp án:** Đọc Service selector và EndpointSlices (targetRefs/ready), đồng thời ghép proxy upstream host/IP/request ID. Không xem một Pod tự chọn rồi kết luận toàn Service.

### Bài 8 — Pod Ready có chứng minh mTLS đang áp cho mọi flow không?

**Đáp án:** Không. Proxy/ztunnel readiness chỉ là health signal. Cần identity/cert, policy, intercept, actual connection và telemetry hoặc packet evidence ở đoạn phù hợp.

### Bài 9 — Istio proxy-status SYNCED chứng minh HTTP route đúng?

**Đáp án:** Chưa đủ. Nó cho biết trạng thái đồng bộ một số xDS resources, không chứng minh một route/endpoint/mTLS/authz cụ thể hay ứng dụng đã dùng path đó. Dùng proxy-config và flow logs.

### Bài 10 — Một proxy access log không có request có chứng minh bypass?

**Đáp án:** Không. Access logging có thể disabled/sampled, TCP logs khác HTTP, operator chọn sai Pod/time/mesh mode hoặc flow qua proxy/gateway khác. Cần thêm dataplane metrics/capture và đúng 5-tuple.

### Bài 11 — Vì sao failurePolicy: Ignore có thể cần đánh giá bảo mật?

**Đáp án:** Với webhook admission lỗi, Ignore có thể cho phép Pod được tạo mà thiếu mutation theo một số điều kiện, dẫn tới workload không có controls mong đợi. Nhưng đó chỉ là giả thuyết; phải chứng minh selector, admission events và actual Pod trước khi quy lỗi. Không đổi failurePolicy tùy tiện.

### Bài 12 — Proxy có Ready nhưng một TCP port không qua mesh?

**Đáp án:** Có thể do excludeInbound/OutboundPorts, IP ranges hoặc capture mode/hostNetwork, hoặc do thiếu telemetry. Xem effective config, nguồn/đích/port thực và flow path. Ready không bảo đảm tất cả ports được intercept.

### Bài 13 — Ambient enrollment đủ để áp mọi HTTP AuthorizationPolicy chưa?

**Đáp án:** Không. Một số L7 policy/route cần waypoint attachment theo mode/version. Phải xác minh waypoint, attachment và actual L7 enforcement point; ztunnel L4 enrollment là lớp khác.

### Bài 14 — Linkerd dùng container istio-proxy không?

**Đáp án:** Không phải mặc định. Linkerd thường dùng `linkerd-proxy`, injection annotation `linkerd.io/inject` và có thể dùng Linkerd CNI thay init container. Dùng đúng công cụ/mesh implementation.

### Bài 15 — Một debug Pod gọi Service PASS, có chứng minh source app Pod meshed đúng?

**Đáp án:** Không. Debug Pod có thể khác namespace, node, labels, ServiceAccount, dnsPolicy, CNI/sidecar và egress/AuthorizationPolicy. Cần test cùng workload context hoặc ghi rõ hạn chế.

### Bài 16 — Một Pod hostNetwork không có sidecar phải inject bằng mọi giá?

**Đáp án:** Không. Có thể là exclusion có chủ ý vì Pod cần node networking hoặc platform không hỗ trợ mode đó. Hỏi security/platform owner về intent, không cưỡng ép injection gây outage.

### Bài 17 — PeerAuthentication STRICT và một backend không inject thì sao?

**Đáp án:** Có thể gây kết nối không tương thích nếu flow cần mesh mTLS, nhưng hành vi phụ thuộc policy scope, mode và dataplane. Cần xác minh backend Pod/endpoint, actual connection error, peer identity và policy trước khi chốt nguyên nhân.

### Bài 18 — 503 no healthy upstream là lỗi inject?

**Đáp án:** Không tự động. Có thể Service không có EndpointSlice ready, Envoy cluster/endpoints stale, readiness/app unavailable. Kiểm tra backend readiness, proxy-config endpoints, request ID và status flags.

### Bài 19 — HTTP 403 từ Istio AuthorizationPolicy khác gì HTTP 403 của ứng dụng?

**Đáp án:** Cần xác định **thành phần tạo response** qua proxy access logs, response flags, policy verdict và application logs/request ID. Cùng status 403 không nói một nguồn duy nhất.

### Bài 20 — Istio ambient workload ở node-A lỗi, node-B khỏe: kiểm tra gì?

**Đáp án:** Ztunnel/CNI capture của node-A, workload enrollment, DaemonSet Pod ready/logs, node routing/NetworkPolicy, actual flow/identity. Không kết luận toàn cluster control plane down từ một node.

### Bài 21 — Service có ba endpoints, một Pod thiếu proxy: lỗi chắc đúng 1/3 request?

**Đáp án:** Không. Endpoint readiness, retries, connection reuse, traffic split, load balancer, locality hoặc sticky sessions ảnh hưởng tỷ lệ. Cần log endpoint được chọn cho các requests thành công/thất bại.

### Bài 22 — Nếu DNS name không resolve nhưng proxy Ready, nên sửa mesh trước?

**Đáp án:** Không. Kiểm tra DNS query, namespace, Pod resolver config, Service FQDN/CoreDNS; lỗi có thể xảy ra trước khi thiết lập TCP/mesh route. Sau khi DNS đúng mới kiểm tra TLS/HTTP/policy.

### Bài 23 — Có nên rollout restart Deployment để test auto-injection không?

**Đáp án:** Không trong nhiệm vụ read-only. Rollout tạo Pods mới, có thể gián đoạn traffic và làm mất evidence; phải có owner/change control, backup/rollback và acceptance criteria. Đọc admission events, spec/status hiện tại trước.

### Bài 24 — Một Pod đã vào mesh thì chắc đúng revision và security identity?

**Đáp án:** Không. Pod có thể dùng revision cũ, proxy xDS chưa sync hoặc identity ServiceAccount/trust domain khác mong đợi. Kiểm tra runtime proxy/control plane, peer identity và policy verdict theo flow.

### Bài 25 — Khi nào đủ cơ sở kết luận workload “đã vào mesh đúng dự kiến”?

**Đáp án:** Khi có bằng chứng nhất quán từ platform intent/mode/revision tới Pod runtime (sidecar hoặc ambient), dataplane Ready và config/identity phù hợp; Service endpoints thực được kiểm tra; một flow đại diện qua interception/enforcement point đúng; mTLS/authz/routing hoặc L7 policy được xác nhận trong phạm vi cần thiết; và không có exception chưa xử lý. Nếu chưa đo được effective flow, chỉ báo mức đã xác nhận (ví dụ “injected and Ready”), không gọi mọi traffic đã meshed.

## 53. Mẫu biên bản chẩn đoán workload mesh

```text
Incident:
  Intermittent checkout -> payments 503 after mTLS policy rollout
Window:
  2026-12-08T10:20:00+07:00 to 10:30:00+07:00
Cluster/context:
  cluster-staging-01 (verified)
Service mesh:
  Istio sidecar mode; expected revision stable
  Version/revision mapping verified by platform owner
Source:
  namespace=shop, Deployment=checkout
  Pod UID/name, ServiceAccount, node and creation time recorded
Destination:
  Service=payments.shop.svc.cluster.local
  TCP port=8443; EndpointSlice targetRef and ready conditions recorded
Expected enrollment:
  source and destination Pods must have Ready sidecars
  PeerAuthentication and authorization policy scope recorded
Namespace intent:
  istio-injection=enabled (observed now)
Pod-level evidence:
  payments-old-a: app only, created before labeling
  payments-new-b: app + istio-proxy, proxy Ready
  webhook selection and revision comparison recorded
Actual traffic:
  request ID and selected destination Pod logged when available
  flow-level proxy/mTLS telemetry still partially unverified
DNS/network:
  Service FQDN/port and EndpointSlices checked
  TCP failures correlated with one backend subset (hypothesis)
Assessment:
  Mixed Pod enrollment is confirmed
  Contribution to mTLS/503 is plausible, not yet fully proven
Gaps:
  Need per-request peer identity, upstream endpoint and proxy response flags
Remediation owner:
  Platform/application/security teams; controlled rollout plan
Safety:
  No restart, relabel, webhook, CNI or mTLS policy change during diagnosis
After approved change:
  Check all endpoint Pod UIDs/revisions/Ready states
  Verify representative mesh flow and request identity/policy
  Verify application TCP/TLS/HTTP and negative tests for unauthorized callers
  Check rollback/readiness and metrics across nodes
```

Tất cả output chỉ là **bài tập giả định**. Một Pod có proxy và một Pod không có proxy chứng minh **enrollment không đồng nhất**, nhưng chưa đủ chứng minh **nguyên nhân cuối** của từng lỗi 503. Trong báo cáo phải phân biệt evidence có thật, hypothesis và phép đo còn thiếu.

### 53.1. Cách diễn đạt một kết luận đúng phạm vi

> “Namespace shop hiện có label sidecar injection. Hai Pod cũ của payments được tạo trước lúc label thay đổi và không có container proxy; Pod mới có sidecar Ready. EndpointSlice hiện vẫn chọn cả hai nhóm, nên trạng thái mesh enrollment chưa đồng nhất theo từng backend. Chúng tôi chưa xác minh đủ peer identity/flow-level logs để khẳng định đây là nguồn duy nhất của HTTP 503. Cần platform owner kiểm tra rollout plan và trace requests trước khi thay cấu hình.”

Một kết luận như vậy hữu ích hơn “Istio hỏng, restart là xong” vì chỉ ra chính xác **điều đã thấy** và **bằng chứng còn thiếu**.

## 54. Checklist trước khi tuyên bố workload ở trong mesh đúng dự kiến

- [ ] Đúng cluster/context, namespace, workload controller, Pod UIDs và thời điểm sự cố.
- [ ] Có platform owner xác nhận **mesh product, version, mode, intended revision** và exceptions.
- [ ] Không coi namespace injection label là bằng chứng mọi Pod hiện tại đã được mutate.
- [ ] Đã xem Service selector/EndpointSlices để biết **chính xác các backend Pods đang nhận traffic**.
- [ ] Đã so Deployment/StatefulSet/Job Pod template với actual PodSpec và ReplicaSet history.
- [ ] Đã ghi creationTimestamp của từng Pod khi namespace label/revision thay đổi.
- [ ] Với Istio sidecar, kiểm tra container `istio-proxy` và injection metadata theo runtime thật.
- [ ] Với CNI mode, không yêu cầu bắt buộc `istio-init`; đã xem CNI/node health.
- [ ] Với ambient, xác minh `istio.io/dataplane-mode=ambient`, ztunnel trên node và workload enrollment.
- [ ] Không dùng sự vắng mặt sidecar để chốt ambient workload là “ngoài mesh”.
- [ ] Nếu cần L7 policy trên ambient, đã xác minh waypoint/attachment/route thực tế.
- [ ] Với Linkerd, dùng `linkerd.io/inject`, `linkerd-proxy` và Linkerd-specific diagnostics.
- [ ] Đã đọc namespace labels và workload/Pod opt-out/injection annotations theo phiên bản.
- [ ] Đã kiểm tra webhook selectors, failurePolicy, events khi Pod mới không inject đúng.
- [ ] Không đoán failurePolicy là root cause nếu chưa có admission logs và selector evidence.
- [ ] Đã xác minh proxy/ztunnel Ready, restart count, control-plane connection và config sync.
- [ ] Đã so control-plane revision/tag hiện tại với **runtime revision** của mỗi Pod.
- [ ] Đã kiểm tra effective capture exclusions, ports, IP ranges, hostNetwork và traffic direction.
- [ ] Chỉ kết luận mTLS/identity đúng khi có flow/cert/policy evidence tương ứng.
- [ ] Không coi proxy access log rỗng là chứng cứ bypass nếu logging bị tắt/sampling.
- [ ] Đã ghép flow thực với source/destination/ServiceAccount, request ID và thời gian.
- [ ] Đã phân biệt DNS/service EndpointSlice/TCP/TLS/HTTP failure với injection/mesh failure.
- [ ] Đã phân biệt proxy-generated 503/403 với app/WAF-generated status.
- [ ] Đã kiểm tra khả năng một Pod/node/revision lỗi riêng và giai đoạn rollout hỗn hợp.
- [ ] Các phép test từ debug Pod được ghi rõ khác biệt labels, SA, node, policy, dnsPolicy.
- [ ] Không rollout restart, sửa injection label, Corefile/webhook, CNI hoặc tắt security policy trong điều tra.
- [ ] Mọi remediation cần owner, change control, phạm vi tác động, rollback và tests hậu thay đổi.
- [ ] Sau thay đổi, kiểm tra toàn bộ endpoint Pod UIDs và flow-level telemetry theo mode đúng.
- [ ] Báo cáo chỉ kết luận mức đã được chứng minh: intent / enrollment / data plane health / effective traffic.

**Kết luận:** “Workload đã vào service mesh” không phải phép kiểm tra một nhãn namespace hay đếm container. Với sidecar, cần đối chiếu admission ở thời điểm tạo Pod, template, revision, proxy Ready, redirect và xDS; với ambient, cần xác minh ztunnel/CNI enrollment và waypoint khi chính sách L7 yêu cầu; với Linkerd, phải dùng nhãn và proxy tương ứng. Sau đó đối chiếu **mọi Pod thực sự là Service endpoints** với một luồng TCP/TLS/HTTP có timestamp và identity xác định, tách DNS/Service/NetworkPolicy/ứng dụng khỏi lỗi mesh. Chỉ khi các lớp *ý định → enrollment → dataplane khỏe → traffic thật được xử lý đúng* đều có bằng chứng, ta mới có thể xác nhận workload đã được đưa vào mesh đúng dự kiến, phù hợp tinh thần module `NETWORK_TROUBLESHOOTING`.



