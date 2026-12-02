# Phân biệt lỗi workload với lỗi add-on hoặc dịch vụ hạ tầng bên dưới

> **Chương:** Chẩn đoán hạ tầng  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Bối cảnh:** Tìm nguyên nhân khi Pod, Deployment, StatefulSet, Service, Ingress/Gateway hoặc Job hoạt động bất thường; phân biệt lỗi cấu hình/mã ứng dụng với lỗi add-on Kubernetes, control plane, node, storage, network hoặc dịch vụ bên ngoài. Thực hành quan sát và khắc phục theo trạng thái mong muốn, theo nguyên tắc thay đổi tối thiểu và vận hành an toàn.

Một Deployment vừa cập nhật có thể gặp `CrashLoopBackOff` vì biến môi trường cấu hình sai. Nhưng cùng thông báo này cũng có thể xuất hiện khi ứng dụng không kết nối được database dùng chung do lỗi DNS hoặc network. Một HTTP 503 từ Ingress có thể do ứng dụng không Ready, Service không có EndpointSlice phù hợp, gateway controller lỗi, certificate hoặc upstream connection thất bại. Một Pod `Pending` có thể do request CPU quá lớn, node affinity sai, PVC chưa bind, quota/admission từ chối từ trước khi tạo Pod, hoặc hạ tầng node pool chưa có capacity.

Điểm mấu chốt: **triệu chứng nhìn thấy ở workload không tự chứng minh lỗi nằm trong workload**; ngược lại, một sự cố có vẻ “toàn cluster” không tự chứng minh control plane hỏng. Cần khoanh vùng từng đường phụ thuộc bằng chứng từ Kubernetes API, Events, trạng thái controller, logs được phép, telemetry, lịch sử thay đổi và phép thử đối chứng có kiểm soát.

Tài liệu này không yêu cầu cluster-admin và không đề xuất “thử” bằng cách xóa CoreDNS, restart kubelet, tắt CNI, patch admission webhook hoặc đổi node taints trên cluster dùng chung. Phần thực hành chính là **phân tích tình huống và lệnh đọc**, chỉ thực hiện trên môi trường và namespace được phép.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả ranh giới giữa **workload**, **Kubernetes add-on**, **control plane**, **node** và **dịch vụ bên ngoài cluster**.
2. Đi từ triệu chứng đến giả thuyết theo **phạm vi ảnh hưởng, thời điểm, tầng phụ thuộc và bằng chứng phản chứng**.
3. Phân biệt Pod **không được API tạo**, Pod **chưa schedule**, Pod **đã bind nhưng chưa khởi chạy**, container **restart**, Pod **không Ready** và request **thất bại trên data path**.
4. Dùng `kubectl get/describe/logs/events` trong namespace để đọc trạng thái mà không thay đổi resource.
5. Đọc đúng ý nghĩa `Pending`, `ImagePullBackOff`, `CreateContainerConfigError`, `CrashLoopBackOff`, `FailedMount`, `FailedScheduling` và lỗi admission; không coi chúng là nguyên nhân gốc cuối cùng.
6. Chẩn đoán sự khác biệt giữa Service selector/EndpointSlice/probe cấu hình sai và lỗi **CNI, kube-proxy/eBPF, CoreDNS, Ingress/Gateway**.
7. Xác định dấu hiệu hỏng **CSI/storage backend**, container registry, image pull secrets, node/kubelet/container runtime, metrics-server, admission webhook hoặc API server.
8. Phân biệt lỗi **ứng dụng thiếu tài nguyên** với node pressure, quotas, autoscaler/node pool hoặc backend chung.
9. Kiểm tra mối liên hệ giữa Deployment rollout, ConfigMap/Secret, ServiceAccount/RBAC, NetworkPolicy và sự cố sau thay đổi.
10. Lập **ma trận bằng chứng** và runbook ưu tiên phép đo ít rủi ro, trước khi thực hiện rollback/mitigation.
11. Trình bày cách phối hợp application, platform, network, storage, security và external provider owners khi nguyên nhân có nhiều lớp.
12. Giải các tình huống thực tế mà không nhầm tương quan với quan hệ nhân quả.

## 1. Đặt ranh giới trách nhiệm trước khi chẩn đoán

### 1.1. Workload và add-on là những gì?

**Workload** là những tài nguyên và tiến trình phục vụ mục tiêu ứng dụng:

- Deployment/ReplicaSet/Pod của API hoặc frontend.
- StatefulSet của database/cache, với PVC nếu cần.
- Job/CronJob của tác vụ theo lô.
- ConfigMap/Secret, ServiceAccount, readiness/liveness/startup probes, resource requests/limits, Service/Ingress/Gateway routing do nhóm ứng dụng quản lý.
- Thư viện app, runtime trong container, image, connection pools và client logic.

**Add-on hoặc dịch vụ hạ tầng** là thành phần hỗ trợ nhiều workloads:

- **CNI/network dataplane:** tạo Pod networking, IP/routing/policy; có thể dùng eBPF.
- **Service dataplane:** kube-proxy, hoặc thành phần thay thế do CNI/proxyless implementation.
- **CoreDNS/NodeLocal DNSCache:** phân giải tên dịch vụ.
- **CSI drivers/controllers:** provision, attach, mount, resize volume.
- **Ingress/Gateway controllers và load balancer:** đưa traffic từ ngoài vào.
- **metrics-server và metrics/custom metrics adapters:** cung cấp một phần dữ liệu cho `kubectl top` hoặc HPA.
- **Admission controllers/webhooks/policy engines:** kiểm tra/mutate API requests trước persist.
- **Autoscaling, certificate/external-secrets, service mesh, logging/monitoring agents:** tùy kiến trúc.
- **Control plane cốt lõi:** API server, scheduler, controller manager, etcd.
- **Node components:** kubelet, CRI/container runtime, host kernel, filesystem và network.

Một add-on thường cũng là **Deployment/DaemonSet/Pod trên Kubernetes**. Vì vậy “Pod của CoreDNS CrashLoopBackOff” có thể là sự cố **workload add-on CoreDNS**, nhưng từ góc nhìn ứng dụng, đó lại là **hạ tầng dùng chung**. Phân loại theo **vai trò và phạm vi ảnh hưởng**, không chỉ theo Kind của resource.

### 1.2. Có thể một vấn đề có hai nguyên nhân

Ví dụ checkout API có:

~~~text
Checkout app:
  connection timeout quá ngắn
      ↓
Cloud database:
  tăng latency trong 10 phút
      ↓
App lập tức restart khi DB timeout
      ↓
Service mất endpoints
      ↓
Ingress trả 503
~~~

**Nguồn kích hoạt** là DB latency; **khuếch đại** là readiness/liveness/restart logic của app; **triệu chứng khách hàng** là 503. Đổ hết cho “lỗi app” hoặc “lỗi cloud” bỏ sót một nửa hướng khắc phục.

### 1.3. Mô hình đường phụ thuộc

~~~mermaid
flowchart LR
    CLIENT["Client / external dependency"] --> LB["LB / Ingress / Gateway"]
    LB --> SVC["Service / EndpointSlices"]
    SVC --> NET["CNI / service dataplane"]
    NET --> POD["Pod / container process"]
    POD --> DEP["DB / queue / external API"]
    POD --> DNS["DNS / CoreDNS"]
    API["API server / admission"] --> CTRL["Controllers / scheduler"]
    CTRL --> NODE["Node / kubelet / runtime"]
    NODE --> POD
    CSI["CSI / storage backend"] --> POD
~~~

Khi người dùng báo lỗi `POST /checkout`, cần xem **request có đi đến container chưa**. Nếu chưa, code app có thể chưa được chạy. Nếu đã đến và trả 500, vẫn có thể do backend chung. Nếu Pod chưa tạo được, hướng điều tra nằm ở admission/scheduling/runtime, không phải HTTP handler.

### 1.4. Dùng “blast radius” như một gợi ý, không phải bằng chứng duy nhất

| Phạm vi | Khả năng cần kiểm tra | Phản ví dụ cần nhớ |
| --- | --- | --- |
| Một Pod đơn lẻ | Container crash, node cụ thể, PVC mount của Pod | Cùng lỗi hạ tầng có thể chỉ tác động node đó |
| Một Deployment/release | Image/tag, env, probes, ConfigMap, Secret, SA | Add-on NetworkPolicy hoặc webhook có scope chọn riêng app |
| Một namespace | Quota, namespace policy, RBAC, DNS egress | CNI issue có thể chỉ match namespace này |
| Nhiều namespaces cùng node | Node NIC/disk/kubelet/CNI, node-local DNS | Cùng image/config lỗi được deploy trên node đó |
| Nhiều services cùng zone | Zone network/storage/LB/backend | Cùng rollout config hoặc dependency cũng có thể là nguyên nhân |
| Toàn cluster | Control plane, DNS, shared gateway, cloud dependency | Một global application config change cũng ảnh hưởng mọi workloads |

Kết luận cần thêm **thời điểm, đường đi, events và phép đo đối chứng**. Không nói “nhiều namespace lỗi nên chắc CNI hỏng” nếu chưa kiểm tra CNI và shared dependency thực.

### 1.5. Đừng nhầm “không thấy object” với “object đang Pending”

Hai tình huống khác hẳn:

~~~text
A. Admission/Quota từ chối create Pod
   → API server không persist Pod mới
   → kubectl get pod tên dự kiến: NotFound
   → ReplicaSet/Job events có thể có FailedCreate

B. Pod được tạo, nhưng scheduler chưa bind node
   → object tồn tại, thường STATUS Pending
   → describe Pod: PodScheduled=False, FailedScheduling
~~~

Tìm Pod không tồn tại rồi kết luận “scheduler không chạy” là sai ở trường hợp A. **Quay về controller và API error response** để biết create có bị từ chối.

## 2. Quy trình giả thuyết – bằng chứng – phản chứng

### 2.1. Sáu câu hỏi ban đầu

1. **Ai bị ảnh hưởng?** Client, request path, service, namespace, node, zone, cluster?
2. **Từ khi nào?** Timestamp, timezone, deployment/scale/node/config/policy changes?
3. **Điểm thất bại đầu tiên?** Admission, scheduling, image, mount, process start, readiness, Service, DNS, gateway, external backend?
4. **Cái gì vẫn khỏe?** Service/Pod/namespace/node/zone đối chứng trong cùng đường đi?
5. **Bằng chứng trực tiếp?** API error, condition, Events, logs/metrics/traces, EndpointSlices, backend telemetry?
6. **Thử nghiệm ít rủi ro nhất?** Read-only inspection, đối chiếu config, synthetic check trong sandbox, không thay đổi cluster rộng?

### 2.2. Bảng phân biệt ba khái niệm

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Symptom** | `Ingress 503` | Client nhìn thấy thất bại |
| **Hypothesis** | “EndpointSlice không có endpoints Ready vì readiness probe sai” | Giải thích có thể đúng, phải kiểm chứng |
| **Evidence** | EndpointSlice không có endpoint Ready; Pod process listening port khác probe | Xác nhận một bước trong chuỗi nguyên nhân |
| **Counterevidence** | Pod khác cùng Service Ready, direct in-cluster access OK | Giới hạn phạm vi hoặc bác giả thuyết |
| **Root cause** | Release đổi probe port 8080→9090 nhưng app vẫn nghe 8080 | Thay đổi thực tạo ra sự cố |
| **Contributing factor** | maxUnavailable quá lớn khiến mọi endpoints biến mất khi rollout | Làm sự cố nặng hơn |

Một `Event: BackOff` là evidence container restart, **không phải lý do container đã exit**. Cần xem `lastState.terminated.reason/exitCode` và application logs trước.

### 2.3. So sánh “ca lỗi” với đối chứng lành

Ví dụ:

~~~text
Pod A (checkout) trên node-1: DNS fail
Pod B (payments) trên node-1: DNS fail
Pod C (checkout) trên node-2: DNS OK
CoreDNS server Pods Ready
~~~

Giả thuyết node-local network hoặc NodeLocal DNSCache trên node-1 mạnh hơn giả thuyết “CoreDNS deployment toàn cluster chết”. Nhưng vẫn phải kiểm tra chính sách, runtime DNS config của Pods và actual query path.

**Đối chứng tốt** cần giống nhau ở đường đi: cùng hostname, protocol, network policy, node/zone phù hợp, thời điểm gần nhau. So sánh một Pod dùng TCP DNS bypass với Pod dùng UDP DNS rồi coi là tương đương có thể gây sai.

### 2.4. Chỉ hỏi “What changed?” nhưng không chỉ dừng ở đó

Các loại thay đổi:

~~~text
Workload:
  image digest / chart / manifests / env / probes / replica count

Cluster:
  node upgrade / CNI rollout / CoreDNS config / CSI / gateway

Security:
  NetworkPolicy / PSA / admission webhook / RBAC / certificates

External:
  DB maintenance / registry throttling / cloud IAM / DNS upstream

Traffic:
  load spike / retries / client rollout / batch jobs
~~~

Thay đổi gần nhất **không luôn là nguyên nhân**; đồng thời không có commit ứng dụng mới **không loại trừ lỗi ứng dụng** do certificate hết hạn, runtime config drift hoặc dependency thay đổi.

## 3. Khám bệnh theo giai đoạn vòng đời Pod

### 3.1. Sơ đồ phân nhánh trước khi đi vào từng add-on

~~~mermaid
flowchart TD
    A["Không tạo được workload / traffic thất bại"] --> B{"Pod object đã tồn tại?"}
    B -->|Không| C["Admission, quota, RBAC, webhook, controller FailedCreate"]
    B -->|Có| D{"Pod đã được bind vào Node?"}
    D -->|Chưa| E["FailedScheduling, requests, affinity, taints, PVC/topology"]
    D -->|Rồi| F{"Sandbox/image/volume được khởi tạo?"}
    F -->|Chưa| G["kubelet, runtime, CNI, registry, secrets, CSI"]
    F -->|Rồi| H{"Container chạy ổn định?"}
    H -->|Không| I["ExitCode, logs, config, liveness, app dependency"]
    H -->|Có| J{"Pod Ready và Service có endpoints?"}
    J -->|Không| K["Readiness, selectors, ports, EndpointSlices"]
    J -->|Có| L{"Request từ caller tới app được?"}
    L -->|Không| M["DNS, CNI/service dataplane, NetworkPolicy, gateway"]
    L -->|Có| N{"App trả đúng và backend khỏe?"}
    N -->|Không| O["Application error, DB/queue/external dependency"]
    N -->|Có| P["Kiểm tra client-side, timing và quan sát khác"]
~~~

**Đây là đường suy luận, không phải ánh xạ 1–1 sang root cause**: lỗi CSI có thể tạo mount failure, nhưng PVC cũng có thể hỏng vì spec hoặc RBAC; lỗi app có thể chặn readiness, nhưng cũng có thể lỗi DNS khiến readiness handler fail.

### 3.2. Lệnh baseline đọc trong namespace

Trước mọi chẩn đoán:

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get deployments,statefulsets,daemonsets,jobs
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get services
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

Thay `TEN_NAMESPACE` bằng namespace thực **được cấp quyền đọc**. Một số resource kinds có thể không được RBAC cho phép; khi đó kiểm tra riêng tài nguyên mình sở hữu, không xin cluster-admin chỉ để liệt kê toàn bộ môi trường. `Events` có TTL/aggregation, không đảm bảo giữ đủ lịch sử.

### 3.3. Giai đoạn 0 — Kubernetes API create/admission

Đầu tiên hỏi: **Pod object có tồn tại chưa?**

~~~bash
kubectl -n TEN_NAMESPACE get pods
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get replicasets
kubectl -n TEN_NAMESPACE describe replicaset TEN_REPLICASET
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

Nếu controller có `FailedCreate`, các nguyên nhân có thể:

- `exceeded quota` do ResourceQuota CPU/memory/pods/objects.
- RBAC `Forbidden` hoặc ServiceAccount identity không có quyền tạo resource cần thiết.
- Validating webhook/policy engine từ chối Pod vì Pod Security/organization rules.
- Webhook timeout, certificate/Service endpoint lỗi; `failurePolicy` quyết định một số loại failure.
- API schema invalid, request không phù hợp constraints của admission/defaulting.
- Hệ thống API server/etcd lỗi, timeout hoặc overload.

**Không phải mọi `Forbidden` đều là RBAC**; cần đọc error message: có thể do admission policy, Pod Security Admission hoặc quota. Nếu Pod chưa tồn tại, `kubectl describe pod TEN_POD` sẽ không cho lý do tạo Pod thất bại.

### 3.4. Giai đoạn 1 — Scheduler và `Pending` trước bind

Quan sát:

~~~bash
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get pod TEN_POD -o wide
kubectl -n TEN_NAMESPACE get pvc
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

Trong `describe`, tìm `PodScheduled` condition, `Node` và `Events`. Nếu chưa bind:

| Message hoặc dấu hiệu | Giả thuyết | Cách kiểm chứng |
| --- | --- | --- |
| `Insufficient cpu/memory` | Requests quá cao so với node allocatable/available scheduling | Sum requests, Pod spec, node capacity theo quyền |
| `didn't match Pod's node affinity/selector` | Placement constraint quá hẹp hoặc labels sai | Pod nodeSelector/affinity, node labels do platform xác nhận |
| `had untolerated taint` | Pod thiếu toleration, pool bảo vệ | Taints và Pod tolerations |
| `volume node affinity conflict` | PV topology/zone không khớp node | PVC/PV/StorageClass topology, nodes |
| `unbound immediate PersistentVolumeClaims` | PVC chưa bind và StorageClass/binding timing | PVC Events, StorageClass, CSI state |
| `Too many pods` | Node pod capacity limit | Pod allocatable/topology |
| Preemption not helpful | Không tìm được node phù hợp kể cả xét preemption | Constraints, resource distribution, priority |

**FailedScheduling có thể có nhiều lý do đồng thời.** Dòng “0/n nodes are available” là kết quả lọc scheduler, chưa chứng minh scheduler bị hỏng. Điều chỉnh request/affinity/taint hoặc cấp capacity cần review, không đổi node labels mù.

### 3.5. Giai đoạn 2 — Đã bind Node, chưa có container chạy

Khi Pod đã có `spec.nodeName` nhưng vẫn `Pending/ContainerCreating`, tập trung vào kubelet và dependencies:

| Dấu hiệu | Có thể do workload | Có thể do hạ tầng |
| --- | --- | --- |
| `ImagePullBackOff` / `ErrImagePull` | Sai registry/image/tag/digest; pull secret không hợp lệ; imagePolicy | Registry/DNS/network outage, rate limit, node proxy config |
| `FailedMount` / `FailedAttachVolume` | PVC/volumeMount sai, Secret/ConfigMap thiếu, access mode conflict | CSI controller/node plugin, storage service/zone, attach quota |
| `FailedCreatePodSandBox` | Pod security/network spec không hợp lệ theo runtime | CRI, CNI binary/config, IPAM exhaustion, node filesystem |
| `CreateContainerConfigError` | Secret/ConfigMap key thiếu, envFrom sai, volume spec | API/add-on issues hiếm hơn; dựa Events |
| `CreateContainerError` | Entrypoint/container setup error, permissions | Runtime/containerd, seccomp/runtime class misconfiguration |

**Tên trạng thái không đủ**: một pod `ImagePullBackOff` có thể do typo image, nhưng nếu hàng chục images từ nhiều teams đột nhiên không pull được trên cùng node pool, phải xét registry/network/node. Kiểm tra danh tính registry và thời điểm trước khi quy trách nhiệm.

### 3.6. Giai đoạn 3 — Container chạy rồi restart

~~~bash
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER --tail=100
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER --previous --tail=100
~~~

`--previous` đọc instance container đã kết thúc **nếu kubelet/runtime còn lưu logs instance trước**; không đảm bảo có logs khi nhiều restart/GC/node failure. Chỉ đọc logs được phân quyền, **không copy credentials, tokens, PII ra ticket/chat**.

Phân biệt:

- `OOMKilled` + memory usage/limit: có thể ứng dụng leak, limit đặt quá thấp hoặc sidecar/traffic spike; node pressure có thể liên quan.
- Exit code khác 0 + stack trace config: nghi app/image/env/permission.
- Exit code 0 với `restartPolicy: Always`: process kết thúc dù workload mong service chạy lâu; xem entrypoint, job logic, không mặc định lỗi kernel.
- `Liveness probe failed`: có thể probe path/port/threshold sai, app deadlock, dependency chậm, node/network pressure.
- `Startup probe failed`: app startup lâu, image init/migrations chậm hoặc threshold không đủ.
- Container có thể tự thoát do external DB timeout dù app code đúng trong điều kiện bình thường.

**CrashLoopBackOff** là **backoff giữa các lần restart**, không phải loại exception cụ thể. Cần `lastState.terminated`, application logs, config diff, dependency health và timeline.

### 3.7. Giai đoạn 4 — Running nhưng không Ready

`Running` chỉ nói Pod đang chạy ở một mức nào đó; **không đảm bảo sẵn sàng nhận traffic**.

~~~bash
kubectl -n TEN_NAMESPACE get pod TEN_POD
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get endpointslices \
  -l kubernetes.io/service-name=TEN_SERVICE
~~~

Với ứng dụng HTTP:

~~~text
Container process running
    ↓ readiness endpoint returns 503
Pod Ready=False
    ↓
Service endpoint may be marked not ready
    ↓
Ingress has no healthy upstream
    ↓
Client sees HTTP 503
~~~

Nhưng probe có thể fail vì **sai path/port** (lỗi workload) hoặc **DB shared outage** (lỗi dependency); cần xem response, trace và dependency monitoring. Probe cũng có tác động đến rollout, HPA và availability; không xóa readiness để “tạo EndpointSlice Ready” khi app thật chưa sẵn sàng.

### 3.8. Giai đoạn 5 — Pod Ready, traffic thất bại

Kiểm tra từ trong ra ngoài:

1. Process có nghe đúng port/address trong container không?
2. `Service.spec.selector` có chọn đúng Pod labels không?
3. EndpointSlices có các endpoints/ports phù hợp; conditions `ready/serving/terminating` có được hiểu đúng không?
4. Service port/targetPort, protocol, containerPort (containerPort là metadata), named port mapping có phù hợp không?
5. Caller có phân giải FQDN Service đúng namespace/cluster domain không?
6. NetworkPolicy, CNI routes, service dataplane (kube-proxy hoặc eBPF replacement) có cho traffic này không?
7. Ingress/Gateway routing/TLS/LB/external DNS có route tới Service đúng không?
8. Backend DB/queue/external APIs có đang trả lỗi không?

Một **Service có EndpointSlices Ready** chứng minh một phần discovery/health, **chưa chứng minh network dataplane thông hoặc app trả đúng**.

### 3.9. Một bảng “lỗi có thể tới từ đâu” theo trạng thái

| Quan sát | Ưu tiên đọc | Đừng kết luận sớm |
| --- | --- | --- |
| Không có Pod mới | Controller Events, quota/admission errors | “Pod đang Pending” |
| Pod Pending chưa Node | Pod conditions/Events, PVC, node constraints | “Image bị lỗi” |
| Pod có Node, ContainerCreating | kubelet-related Events, CSI/CNI/image pulls | “Scheduler chết” |
| ImagePullBackOff | image reference/auth, registry + node network | “Registry chắc chắn outage” |
| CrashLoopBackOff | previous logs, exit code/probes/dependency | “App bug chắc chắn” |
| Running NotReady | readiness condition/probe/port/backend | “CNI chết” |
| Ready nhưng Service timeout | selector, EndpointSlices, DNS/network policy/dataplane | “Pod khỏe nên app đúng” |
| Chỉ Ingress 503 | gateway upstream/cert/routing + Service endpoints | “HTTP 503 do code app” |
| PVC Pending | claim/spec/class/capacity/topology/CSI events | “Storage backend mất” |
| `kubectl top` không có dữ liệu | metrics-server, API aggregation, permissions | “Ứng dụng mất metrics nên app chết” |

## 4. Phân biệt lỗi Service, DNS, CNI và dataplane

### 4.1. Một request nội bộ đi qua nhiều tầng

Với request từ Pod frontend tới `http://orders-api.orders.svc.cluster.local:8080`:

~~~text
App client / resolver
  → Pod DNS settings + CoreDNS/NodeLocal DNSCache
  → Service ClusterIP được phân giải
  → Service routing (kube-proxy iptables/IPVS hoặc CNI/eBPF implementation)
  → endpoint IP/port
  → CNI networking / NetworkPolicy
  → orders-api container lắng nghe và xử lý
  → DB/queue/external API (nếu cần)
~~~

**Service object là control-plane abstraction**; nó không tự chạy một proxy Pod cho mọi Service. Cách lưu lượng được đưa tới endpoints phụ thuộc dataplane đang triển khai.

### 4.2. Kiểm tra Service selector trước khi đổ lỗi networking

~~~bash
kubectl -n TEN_NAMESPACE get service TEN_SERVICE -o yaml
kubectl -n TEN_NAMESPACE get pods --show-labels
kubectl -n TEN_NAMESPACE get endpointslices \
  -l kubernetes.io/service-name=TEN_SERVICE -o yaml
~~~

Kiểm tra:

- `spec.selector` có match Pod labels hiện tại không?
- Service có selector hay được quản lý EndpointSlice thủ công/external service?
- Port/targetPort/named port có khớp container process không?
- EndpointSlice endpoints có `addresses`, `conditions`, `ports` hợp lệ không?
- Deployment rollout có thay labels/ports nhưng quên sửa Service không?

Ví dụ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: orders
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Nếu Pod template đổi `app: orders-v2` hoặc không có named container port `http`, Service có thể không route đúng. Đây là **cấu hình workload/Service**, chưa cần giả định lỗi kube-proxy.

### 4.3. EndpointSlice không rỗng nhưng lưu lượng vẫn fail

Có endpoints không đảm bảo:

- Caller DNS trả đúng Service IP.
- CNI route thông giữa nodes.
- NetworkPolicy cho phép cả hai chiều/đường yêu cầu.
- Service dataplane sync đúng IPVS/iptables/eBPF maps.
- Container đang nghe đúng IP/port.
- App xử lý request thành công.

Kiểm tra theo cặp đường đi có đối chứng:

~~~text
Caller A → Service DNS name: FAIL
Caller A → Service ClusterIP: OK
~~~

Gợi ý tập trung DNS/search domain hoặc split-horizon DNS, không phải chắc chắn CNI. Nhưng cần xác minh hai phép thử dùng **cùng port/protocol và cùng endpoint path**.

~~~text
Caller A → Service ClusterIP: FAIL
Caller A → Pod IP cụ thể: OK
~~~

Gợi ý Service dataplane/EndpointSlice/ClusterIP routing. Tuy nhiên truy cập trực tiếp Pod IP bypass một số network policies, proxies hoặc load balancing, nên **không phải phép thử đồng nhất hoàn toàn**. Không được dùng Pod IP bypass làm phương án production.

~~~text
Caller A → Pod IP: FAIL
Caller B cùng namespace/node → Pod IP: OK
~~~

Gợi ý source-specific NetworkPolicy/route/CNI/node issue; vẫn phải kiểm tra app listener, mTLS và auth.

### 4.4. CoreDNS có Pod Ready vẫn có thể có DNS failure

CoreDNS Pods Ready không đảm bảo:

- Queries đến được Service `kube-dns`/NodeLocal DNSCache.
- Upstream DNS khỏe cho domain ngoài cluster.
- CNI cho phép UDP/TCP 53 từ Pod bị ảnh hưởng.
- Pod `dnsPolicy` hoặc `dnsConfig` hợp lệ.
- Số lượng queries/latency nằm trong capacity.
- Cache stale/negative caching không ảnh hưởng hành vi.

Nếu app báo:

~~~text
lookup orders-api.orders.svc.cluster.local:
no such host
~~~

cần phân biệt `NXDOMAIN` do tên sai/namespace sai với `SERVFAIL` do recursive lookup/backend lỗi hoặc timeout do network. Thông điệp client library có thể không phản ánh rạch ròi DNS response code; muốn chắc phải dựa resolver telemetry/dns query output đúng bối cảnh.

### 4.5. Dấu hiệu nguồn gốc lỗi DNS

| Quan sát | Khả năng | Bằng chứng bổ sung |
| --- | --- | --- |
| Chỉ một app dùng hostname sai | FQDN/search domain sai | App config/namespace, `dnsPolicy` |
| Tất cả Pods trên một node fail DNS | NodeLocal DNSCache/CNI node-specific | So sánh Pods node khác, DNS daemon health |
| Nhiều namespaces fail query nội bộ | CoreDNS/service routing/cluster network | CoreDNS readiness/QPS/errors, Service endpoints |
| Chỉ domain external fail | Upstream resolver/egress/firewall | Internal FQDN success, external queries failure |
| DNS trả IP nhưng TCP timeout | Connectivity/policy/app listener | Same-source TCP path tới IP/port |
| DNS fail sau NetworkPolicy change | Egress DNS rule thiếu/NodeLocal IP khác | Policy diff, CNI implementation |

**NetworkPolicy có thể không bảo vệ DNS như bạn tưởng** nếu path đi qua hostNetwork/NodeLocal cache hoặc CNI-specific behavior. Phải test trong cluster CNI thực và có platform owner tham gia.

### 4.6. CNI khác Service dataplane

**CNI** thiết lập network cho Pod: IP allocation/IPAM, network namespace/veth/routing/policy tùy plugin. **Service dataplane** định tuyến Service virtual IP tới endpoints. Có cluster dùng kube-proxy, có cluster dùng eBPF service replacement.

Ví dụ phân biệt:

- `FailedCreatePodSandBox` với `failed to setup network for sandbox` có thể liên quan CNI lúc Pod mới tạo.
- Pod đã Running/Ready nhưng ClusterIP requests time out trong khi Pod IP reachable có thể liên quan Service dataplane/EndpointSlice hoặc policy.
- Pod IP-to-Pod IP cùng node OK, khác node fail có thể do node-to-node routing, encapsulation, MTU, firewall.
- Service traffic có thể fail chỉ với UDP/TCP family hoặc IPv6/dual-stack khác do cấu hình cụ thể.

**Không kết luận kube-proxy lỗi ở cluster thực sự không dùng kube-proxy**. Kiểm tra platform architecture trước khi xác định owner.

### 4.7. NetworkPolicy là lời giải thích cạnh tranh

Ví dụ NetworkPolicy mới bật default-deny egress trong namespace caller nhưng chưa cho DNS/DB:

~~~yaml
# Mẫu phân tích; KHÔNG apply vào namespace đang hoạt động.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-egress
  namespace: checkout
spec:
  podSelector: {}
  policyTypes: ["Egress"]
~~~

Lúc đó:

~~~text
Pod checkout Running, Ready có thể vẫn True nếu probe local
CoreDNS service healthy
orders-api healthy
Client checkout DNS/TCP timeout
~~~

Đây có thể là **cấu hình NetworkPolicy trong workload namespace**, chứ không phải CNI controller down. Nếu policy intended đúng nhưng CNI không thực thi, mới xét CNI. Không sửa bằng cách xóa toàn bộ default-deny; thêm allow rules chính xác sau review.

### 4.8. MTU, conntrack, SNAT và egress tạo lỗi từng phần

Một số dấu hiệu hạ tầng network khó thấy:

- Request nhỏ thành công, response lớn treo → MTU/path-MTU discovery, fragmentation, proxy/network path.
- Nhiều short-lived TCP connections → conntrack/NAT port exhaustion, drops.
- Chỉ egress Internet fail, pod-to-pod internal OK → NAT gateway/cloud firewall/route/upstream.
- Chỉ một node pool bị lỗi → NIC, network agent DaemonSet, eBPF, firewall rules hoặc node OS config.
- Chỉ traffic HTTP/2/mTLS fail → sidecar proxy/cert/ALPN/config, không phải mọi network.

Chẩn đoán này thường cần metrics node/CNI/cloud/network team; **không chạy packet flood, thay sysctl hoặc sửa iptables/eBPF maps thủ công** trên production để “thử”.

### 4.9. Lệnh an toàn cho người sở hữu namespace

~~~bash
kubectl -n TEN_NAMESPACE get networkpolicies
kubectl -n TEN_NAMESPACE get services
kubectl -n TEN_NAMESPACE get endpointslices
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

Nếu muốn truy cập một container để kiểm tra DNS/TCP bằng `kubectl exec`, cần **được cấp quyền, biết lệnh không thay đổi state và tác động tới app**; kiểm thử nên dùng **Pod lab riêng đã phê duyệt**. Không tự thêm ephemeral debug container có đặc quyền hoặc port-forward tới database production chỉ vì đang troubleshoot.

## 5. Ingress/Gateway và lớp ngoài cluster

### 5.1. HTTP 503 có thể sinh ra ở nhiều vị trí

~~~text
Client → external DNS/LB → Ingress/Gateway → Service → Pod → backend

503 có thể do:
  - Gateway không tìm thấy healthy upstream
  - Gateway controller/data plane lỗi
  - Service không có EndpointSlice Ready
  - Request đến app và app tự trả 503
  - App trả 503 khi database/external API không sẵn
~~~

Trước khi sửa config, xác định **ai tạo response** qua request ID, logs ở ingress/gateway, headers/traces được phép và app logs. HTTP status code **không mang tên root cause**.

### 5.2. Phân biệt config route với controller outage

~~~bash
kubectl -n TEN_NAMESPACE get ingress
kubectl -n TEN_NAMESPACE describe ingress TEN_INGRESS
kubectl -n TEN_NAMESPACE get services
kubectl -n TEN_NAMESPACE get endpointslices \
  -l kubernetes.io/service-name=TEN_SERVICE
~~~

Nếu dùng Gateway API và cluster đã cài CRDs:

~~~bash
kubectl -n TEN_NAMESPACE get httproutes
kubectl -n TEN_NAMESPACE describe httproute TEN_ROUTE
~~~

Không phải cluster nào cũng cài Gateway API. `kubectl get httproutes` báo “the server doesn't have a resource type” có thể chỉ là **không có CRD**, không phải sự cố Gateway controller. Nếu có HTTPRoute, xem parentRefs, backends, conditions như `Accepted`, `ResolvedRefs` theo implementation/version.

### 5.3. Một route sai trông giống Ingress hỏng

Ví dụ:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: checkout
  namespace: checkout
spec:
  rules:
    - host: shop.example.invalid
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: checkout-api
                port:
                  number: 80
~~~

Nếu Service đổi tên hoặc port khác, chỉ route này có thể trả gateway 502/503/404 tùy controller. Nếu **mọi host/route** trên cùng gateway lỗi và backend Pods khỏe, khả năng hỏng gateway/add-on/LB tăng lên.

### 5.4. TLS lỗi và “app down” là hai vấn đề khác

Nếu client báo:

~~~text
x509: certificate has expired or is not yet valid
~~~

cần xem certificate trên **đúng kết nối TLS**: edge LB, Ingress Gateway, service mesh mTLS hoặc backend, và clock/client trust store. Lỗi cert có thể do Secret rotation chưa đồng bộ, external-secrets/cert-manager issue hoặc app config certificate pinning. Không giải quyết bằng cách vô hiệu hóa TLS verification trên ứng dụng production.

### 5.5. External DNS và cloud load balancer

Khi access từ Internet fail nhưng truy cập nội bộ qua Service thành công:

- DNS public record có trỏ tới đúng LB/hostname không?
- TLS certificate/SNI/host/path routing chính xác không?
- LB health checks, firewall/security groups, listener/proxy protocol?
- IP allowlist/WAF/rate limiting có thay đổi?
- Ingress controller Pods/network/external IP provisioning khỏe không?
- Cloud provider quota/zone incident có tác động không?

Ở đây **Service ClusterIP nội bộ thành công không chứng minh public entry path khỏe**. Ngược lại public DNS fail không chứng minh app container crash.

### 5.6. Service mesh là add-on khác cần tách đường đi

Trong mesh, traffic có thể qua sidecar/ambient dataplane:

~~~text
Client app → proxy/mTLS policy → Service/endpoint → proxy → server app
~~~

Lỗi có thể đến từ:

- Proxy certificate/trust rotation.
- AuthorizationPolicy/service identity mismatch.
- Sidecar injection missing hoặc version skew.
- Outlier detection/circuit breaking/timeouts ở proxy.
- Mesh control plane config distribution delay.

Một app `curl localhost` thành công nhưng request qua mesh fail có thể chỉ ra vấn đề trên proxy/path. Không tự chặn sidecar hoặc disable mTLS chỉ để đo; dùng telemetry và runbook của mesh đã triển khai.

### 5.7. Kiểm tra HTTP response theo đường đi

Với endpoint health/status được phép kiểm tra:

| Nơi test | Nếu thành công | Nếu thất bại |
| --- | --- | --- |
| Trong Pod, tới localhost:port | Process lắng nghe và route local chạy | Process/port/handler |
| Từ caller Pod, tới Pod IP:port | Một đường Pod-to-Pod thông | CNI, NetworkPolicy, listener, mTLS |
| Từ caller, tới Service ClusterIP:port | Service routing và endpoint path thông trong test | Service/EndpointSlice/dataplane/policy |
| Từ caller, qua Service FQDN | DNS và path Service chạy trong test | Resolver/DNS/path liên quan |
| Từ ngoài, qua host/LB/Gateway | Public entry path chạy trong test | DNS/TLS/LB/Gateway/WAF/upstream |

**Bảng không chứng minh 100% availability**: một request đơn lẻ không phát hiện lỗi gián đoạn, chỉ một node, IPv6 family, sticky session hay request payload lớn. Dùng health check cho phép, sampling an toàn và telemetry để xác nhận tỷ lệ lỗi, không tạo tải tổng hợp vào production.

## 6. Storage/PVC/CSI: phân biệt spec sai, topology và sự cố backend

### 6.1. Chuỗi phụ thuộc của volume

~~~mermaid
flowchart LR
    CLAIM["PVC request"] --> CLASS["StorageClass / provisioner"]
    CLASS --> CSI["CSI controller"]
    CSI --> PV["PV provision / bind"]
    PV --> NODE["Scheduling + attach topology"]
    NODE --> PLUGIN["CSI node plugin / kubelet mount"]
    PLUGIN --> APP["Container filesystem"]
    APP --> DATA["Storage backend / disk/network"]
~~~

Pod dùng PVC không tự chứng minh storage hoạt động: nó phụ thuộc **provisioning, binding, topology, attach/mount, filesystem permissions và backend I/O**.

### 6.2. PVC Pending: claim hay CSI?

~~~bash
kubectl -n TEN_NAMESPACE get pvc
kubectl -n TEN_NAMESPACE describe pvc TEN_PVC
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
kubectl get storageclasses
~~~

`kubectl get storageclasses` là cluster-scoped read và có thể bị RBAC từ chối. Nếu không được phép, dùng `storageClassName` trong PVC và nhờ platform owner xác nhận.

| Dấu hiệu | Kiểm tra workload | Kiểm tra infrastructure |
| --- | --- | --- |
| StorageClass name không tồn tại | `spec.storageClassName` typo/default sai | StorageClass provisioning policy |
| `WaitForFirstConsumer` | Pod scheduling/affinity constraints | Zone/topology và CSI provisioning |
| `ProvisioningFailed` | PVC size/access mode/parameters có được hỗ trợ không | CSI controller, cloud API quota, backend availability |
| PV node affinity conflict | Pod selector/taints topology mismatch | PV zone/CSI driver topology |
| Bound nhưng Pod `FailedMount` | VolumeMount/Secret refs, permissions, mount path | CSI node plugin, kubelet, attach service |
| Volume mount OK nhưng app I/O timeout | Filesystem/application connection usage | Storage backend latency/IOPS/network |

**StorageClass `volumeBindingMode: WaitForFirstConsumer`** có thể để PVC chưa bind cho tới khi có consumer Pod phù hợp; riêng `Pending` trong trường hợp này không đủ chứng minh CSI hỏng.

### 6.3. Shared evidence mạnh hơn một PVC đơn

Ví dụ:

~~~text
PVC team-A ở zone-a: FailedProvisioning
PVC team-B ở zone-a: FailedProvisioning
PVC team-C ở zone-b: Bound bình thường
Cloud storage service zone-a: increased API errors
~~~

Giả thuyết CSI/backend/zone-a mạnh lên, nhưng phải kiểm tra PVC specs và cùng StorageClass có thật sự tương đương. Nếu chỉ một namespace lỗi với `Forbidden` trên cloud credentials do service account mapping, có thể là **quyền workload hoặc controller config**, không phải storage outage chung.

### 6.4. Pod đã chạy lâu bỗng I/O chậm

Nếu PVC Bound và volume mounted nhưng p99 DB query latency tăng:

- Kiểm tra read/write latency, queue depth, throttling, IOPS ở backend.
- Kiểm tra node disk pressure, log I/O, network path tới storage.
- Kiểm tra database locks/slow queries và request traffic.
- Đối chiếu tenants cùng storage backend.
- Kiểm tra snapshot/backup/volume migration hoạt động đồng thời.

Tăng `requests.storage` hoặc `memory limit` **không tự tăng IOPS**. Tách lỗi storage latency khỏi lỗi SQL lock hay app connection pool bằng telemetry phù hợp.

### 6.5. Cleanup và an toàn dữ liệu

**Không xóa PVC/PV để thử giải quyết `FailedMount` hoặc `Pending`**: có thể xóa volume thật theo `reclaimPolicy`, gây mất dữ liệu không thể phục hồi. Không thay `volumeAttachment`/CSI CRDs thủ công nếu không có runbook, change owner và kế hoạch khôi phục. Khi hỗ trợ incident, ưu tiên đọc Events, CSI health metrics và xác định backend owner.

## 7. Node/kubelet/container runtime: lỗi hạ tầng khu trú trên node

### 7.1. Node Ready chỉ là một tín hiệu

`Node.status.conditions` cung cấp những trạng thái như `Ready`, `MemoryPressure`, `DiskPressure`, `PIDPressure`, `NetworkUnavailable` (tùy cluster) và thông tin node. Một Node `Ready=True` **không cam kết**:

- Registry có thể pull mọi image.
- Disk IOPS hoặc network NIC đáp ứng p99.
- CSI mounts hoạt động cho mọi StorageClass.
- CNI data path tới từng zone/Pod IP không lỗi.
- kubelet chưa có resource pressure không phản ánh đủ trong conditions.

Ngược lại, Node `Ready=Unknown` có thể do kubelet không gửi heartbeat vì network/API connectivity chứ chưa chắc máy vật lý tắt.

### 7.2. Đối chiếu Pods theo node

Lệnh đọc cần quyền node-scoped do platform cấp:

~~~bash
kubectl get nodes
kubectl describe node TEN_NODE
kubectl -n TEN_NAMESPACE get pods -o wide
~~~

Nếu workload owner không được xem nodes, cung cấp **nodeName** của Pods bị ảnh hưởng và timestamp cho platform. Không tự thêm `nodes/get` vào Role/ClusterRole đang dùng.

Một ma trận:

| Pod | Node | Image pull | DNS | Mount | App Ready |
| --- | --- | --- | --- | --- | --- |
| orders-a | worker-1 | OK | FAIL | OK | No |
| payments-b | worker-1 | OK | FAIL | OK | No |
| orders-c | worker-2 | OK | OK | OK | Yes |
| payments-d | worker-2 | OK | OK | OK | Yes |

Khi hai teams trên cùng worker-1 cùng DNS lỗi, điều tra node-local DNS/CNI/node network có cơ sở hơn sửa hai applications độc lập. **Vẫn phải xác minh** policies và query route giữa các Pods là tương đương.

### 7.3. `ContainerCreating` không nhất thiết do runtime container

Kubelet đang chuẩn bị:

- Pod sandbox/netns và CNI IP allocation.
- Image pull và unpack image layers.
- ConfigMap/Secret volume projection, volume attach/mount.
- Container creation theo security context/RuntimeClass.

ContainerCreating chỉ là trạng thái tổng quát; **Events mới cho biết giai đoạn cụ thể**. Không restart containerd khi Event nói “Secret X not found”; cũng không sửa deployment image khi Event nói CNI IPAM exhausted.

### 7.4. `FailedCreatePodSandBox` và node networking

Ví dụ Event:

~~~text
FailedCreatePodSandBox
  failed to setup network for sandbox
  plugin type=... failed ...
~~~

Khả năng:

- CNI binary/config/plugin lỗi hoặc không đủ quyền/compatibility.
- IPAM pool cạn, subnet/node Pod CIDR hết IP.
- Node network interface/MTU/route bất thường.
- Runtime/kubelet không gọi được CNI.
- Pod sandbox/RuntimeClass config không tương thích.

Đừng suy “CNI hỏng toàn cluster” từ một node. Kiểm tra **tỷ lệ Pod mới** bị lỗi theo node/zone và health của CNI DaemonSet; Pod cũ đang chạy có thể chưa gặp lỗi sandbox creation.

### 7.5. Disk pressure và image garbage collection

Node filesystem đầy có thể gây:

- Evicted Pods.
- Kubelet/container runtime ghi logs hoặc writable layers không được.
- Image pull/unpack chậm/thất bại.
- Log agent queue và CSI mount operations bị ảnh hưởng.

Nhưng `DiskPressure=True` không nói chính xác Pod nào đã dùng hết disk. Cần node filesystem telemetry, local ephemeral usage, log churn và volume layout. Không xóa `/var/lib/containerd`, kubelet directories hoặc container logs bằng thao tác thủ công khi chưa có runbook: có thể phá runtime state và điều tra.

### 7.6. OOMKilled vs node memory pressure

| Dấu hiệu | Có thể do | Cần xem |
| --- | --- | --- |
| Container `OOMKilled` | Memory limit quá thấp, leak, spikes | Last state, memory usage/working set, app heap |
| Nhiều Pods `Evicted` do memory pressure | Node overcommit, system daemons, kubelet eviction | Node conditions, allocatable/requests, eviction Events |
| App tăng latency nhưng không OOM | CPU throttling, GC, DB latency, I/O | App CPU/GC/trace, dependencies |
| Container startup lỗi trên một node | Runtime/kernel/security profile | Node runtime logs theo platform, RuntimeClass, seccomp |

Lỗi có thể **tương tác**: Pod memory limit không hợp lý là lỗi cấu hình workload, nhưng node memory pressure vì logging DaemonSet dùng quá nhiều RAM là hạ tầng chung. Cả hai cần được xử lý đúng owner.

### 7.7. Một node có nhiều Pods khỏe không loại trừ lỗi node

Một node có thể chỉ hỏng:

- Network path đến storage zone.
- Một IPv6 stack.
- GPU driver device plugin.
- DNS forwarding cho một upstream.
- Một mountpoint/volume.
- Một image architecture mismatch (e.g. ARM vs AMD64).

Do đó khi so sánh Pods cùng node, phải kiểm tra **dependency path cùng loại**, không chỉ Ready status.

## 8. Admission webhook, quota, RBAC, control plane và autoscaler

### 8.1. API server có thể khỏe khi một admission webhook lỗi

Ví dụ Kubernetes API `get pods` vẫn hoạt động, nhưng `create Pod` bị:

~~~text
failed calling webhook "validation.example.invalid":
  context deadline exceeded
~~~

Khi đó:

- API server vẫn có thể nhận và trả lời requests read.
- Một validating/mutating webhook match Pod creation gây timeout.
- Các Deployment/Jobs cần tạo Pod mới có thể bị `FailedCreate`.
- Existing Running Pods có thể vẫn tiếp tục phục vụ.

Đây là **sự cố đường admission tạo workload**, không đồng nghĩa API server toàn bộ hỏng hay container app đã chết.

### 8.2. Chặn do policy vs không gọi được webhook

| Dạng | Ví dụ | Khả năng |
| --- | --- | --- |
| Validation deny có reason rõ | `violates PodSecurity restricted` | Pod spec không tuân thủ policy, cần sửa hoặc quy trình exception |
| Webhook explicit rejection | `denied by policy X` | Policy engine đang thực thi, có thể scope/rule quá nghiêm |
| Webhook timeout/TLS error | `failed calling webhook` | Webhook service/cert/network/HA, admission config |
| API `Forbidden` | `User ... cannot create ...` | RBAC, ServiceAccount hoặc impersonation |
| Quota deny | `exceeded quota` | Namespace ResourceQuota hard đã đạt |
| HTTP 429/API throttling | `Too Many Requests` | API load/APF/client rate limiting, không nhất thiết RBAC |

**Failure policy** của validating webhook có thể cho phép một số request tiếp tục khi webhook không reachable hoặc từ chối chúng. Không tự đổi `failurePolicy: Ignore` để làm release pass; có thể bỏ qua security controls.

### 8.3. Một Pod không tồn tại khiến ứng dụng “mất endpoint”

Ví dụ:

~~~text
Deployment spec.replicas=6
Current Ready Pods=2
ReplicaSet new Pod attempts denied by policy
No new Pods persisted
Service EndpointSlice có 2 Ready endpoints
HPA desired=6 nhưng capacity không tăng
~~~

Root cause có thể là **image/Pod spec mới vi phạm policy**, hoặc admission engine unavailable. Phải kiểm tra messages; tăng `maxReplicas` hoặc node pool không giúp cho Pod creation denied.

### 8.4. RBAC khi controller ứng dụng tạo child resources

Một Operator custom resource tạo Deployment/Secret/PVC có thể lỗi vì ServiceAccount thiếu quyền. Operator Pod vẫn `Ready=True` nhưng reconcile logs:

~~~text
forbidden: serviceaccount X cannot create persistentvolumeclaims
~~~

Đây là **authorization/configuration của workload/controller**, không tự chứng minh CSI hỏng. Đối với creator của objects, role/verb/resource/namespace phải được kiểm tra có kiểm soát. Không gán `cluster-admin` để chẩn đoán nhanh; cấp đúng quyền qua review.

### 8.5. HPA `unknown`, metrics-server lỗi và app traffic

HPA sử dụng các metrics APIs theo loại metric: resource metrics thường do metrics-server cung cấp, còn custom/external metrics dùng adapters riêng. Nếu `kubectl top pods` báo lỗi:

- metrics-server/API aggregation hoặc permission có thể bị vấn đề.
- HPA resource metrics có thể không tính được desired replicas, tùy cấu hình/metrics khác.
- **Ứng dụng có thể vẫn phục vụ request bình thường**, nếu Pod/Service/backend khỏe.
- Không kết luận metrics-server lỗi từ việc CPU HPA không scale: có thể metrics-server khỏe nhưng Pod thiếu CPU requests, metrics unavailable cho một số Pods, scale policy/limits ràng buộc.

~~~bash
kubectl -n TEN_NAMESPACE get hpa
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE top pods
~~~

`kubectl top` phụ thuộc môi trường và RBAC. Không thay thế monitoring SLO/service health bằng một lệnh top.

### 8.6. Node autoscaler không tự khắc phục mọi Pending

Nếu Pods Pending:

- Không có node capacity/đúng instance type và autoscaler có thể scale pool → xem autoscaler events/budgets/quota.
- Pod affinity quá hẹp, taint không toleration, PV topology conflict → thêm nodes sai type có thể **không giải quyết**.
- Admission quota reject → Pod không tồn tại để autoscaler xử lý Pending.
- Registry/CSI startup failure sau bind → thêm nodes có thể nhân số lỗi.
- Cluster autoscaler max node count/cloud quotas → Pending kéo dài dù scheduling constraints hợp lệ.

**Đừng đổi nodepool max vô hạn**; cần capacity plan, cost guardrails và nguyên nhân FailedScheduling cụ thể.

### 8.7. Control plane outage có ảnh hưởng chọn lọc

Khi API server/etcd/scheduler/controllers xảy ra sự cố:

- Existing Pods có thể tiếp tục chạy/trả traffic qua dataplane nếu dependency còn hoạt động.
- `kubectl` và controllers không cập nhật desired state, rollout/scale/scheduling kẹt.
- Node leases/heartbeats có thể ngắt, gây conditions thay đổi sau timeout.
- Một số add-on phụ thuộc API watches có thể chậm cập nhật endpoints/policies.

Không quan sát được `kubectl get pods` **không đồng nghĩa mọi container đã dừng**. Cần có service-level blackbox probes, gateway/backend telemetry và nguồn metrics độc lập để phân biệt API control plane với data plane.

### 8.8. API Priority and Fairness (APF), audit và noisy controllers

Một controller tự viết poll `LIST` tất cả Pods liên tục có thể làm API server quá tải; `429` tăng, GitOps/other controllers reconcile chậm. Platform có thể dùng **API Priority and Fairness** và client backoff để giảm tác động, nhưng:

- APF không cấp CPU/DB quota cho workload app.
- Thay `FlowSchema`/`PriorityLevelConfiguration` tác động cluster-wide.
- Không phải mọi `429` đều do APF; có thể là upstream gateway/client throttle.
- Cần phân loại request actor/user-agent, verb/resource, latency/queues.

Workload owner có thể **sửa polling, retry/backoff, dùng informers/cache** mà không thay control plane. Platform owner mới điều chỉnh API fairness/etcd/capacity theo change process.

## 9. Registry, Secret, cloud IAM và backend: “hạ tầng bên dưới” không chỉ là Kubernetes

### 9.1. Lỗi image pull có thể do bốn lớp

~~~text
Pod image reference
   → ServiceAccount/imagePullSecrets
   → DNS/egress/proxy của node
   → Container registry auth/rate/capacity
   → CRI pull / unpack local layers
~~~

| Bằng chứng | Khả năng cần xét |
| --- | --- |
| `manifest unknown` / image/tag not found | Tag/digest sai, image chưa được push, repository path |
| `401 Unauthorized` / `pull access denied` | Credential/registry auth, imagePullSecret không khớp |
| `429 Too Many Requests` | Registry rate limit, shared account/pull storm |
| DNS timeout tới registry | Node resolver/egress/proxy, external DNS |
| `i/o timeout` một nodepool | Node network/NAT/firewall/registry path |
| `no space left on device` | Node filesystem/container runtime disk pressure |
| `exec format error` sau pull/start | Image architecture/entrypoint mismatch, không nhất thiết registry |

Đối chiếu cùng image digest từ **nodes khác nhau** và những images khác trên **cùng node**, nhưng tránh tự tạo hàng trăm Pods chỉ để test registry. Đừng sửa imagePullSecret trong production bằng credential cá nhân hoặc in secret ra log/ticket.

### 9.2. Secret/ConfigMap thiếu không đồng nghĩa API server lỗi

Ví dụ app `CreateContainerConfigError`:

~~~text
Error: couldn't find key DB_HOST in Secret checkout-db-config
~~~

Nguyên nhân có thể do:

- Secret tồn tại nhưng thiếu key, sai tên hoặc namespace.
- ConfigMap/Secret đã bị xóa/thay trong rollout.
- External Secrets controller không reconcile hoặc cloud secret backend unavailable.
- ServiceAccount/cloud IAM không được phép đọc/generate secret trong connector.
- App env/volume mount cấu hình sai.

Kiểm tra **tên, existence, conditions/events và owner references** mà không in plaintext values:

~~~bash
kubectl -n TEN_NAMESPACE get configmaps
kubectl -n TEN_NAMESPACE get secrets
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

`kubectl get secrets` cần quyền được cấp và vẫn bộc lộ **metadata/names** có thể nhạy cảm; chỉ dùng khi được phép. **Không dùng `kubectl get secret -o yaml` hoặc decode base64** để debug khi không cần, vì có thể lộ credentials. Nhờ owner kiểm chứng key/value qua quy trình bảo mật.

### 9.3. Cloud IAM và Workload Identity

App chạy trong Pod, nhưng dùng cloud object storage/database:

~~~text
Pod ServiceAccount → workload identity federation → cloud role
                                 ↓
                    S3/GCS/Azure Storage API
~~~

HTTP 403 từ cloud API có thể do:

- IAM role trust/binding sai.
- ServiceAccount annotation/audience/token projection sai.
- Cloud resource policy/bucket ACL chặn.
- Credential hết hạn/rotation lỗi.
- Cloud service quota/throttling (một số provider dùng 429/503).

**Kubernetes RBAC cho `get pods` không cấp quyền đọc cloud object storage.** Hai lớp authorization độc lập; không giải quyết 403 cloud bằng ClusterRoleBinding cluster-admin.

### 9.4. DB/queue/backend failure phản ánh vào probes

Một readiness endpoint gọi DB trực tiếp và trả 503 khi DB chậm:

~~~text
DB latency tăng do maintenance
  ↓
Tất cả Pod readiness=false
  ↓
Service không còn healthy endpoints
  ↓
Gateway 503
~~~

Trong tình huống này:

- DB latency là shared external dependency.
- Readiness design quyết định app có rút khỏi traffic hay không.
- Liveness nếu cũng phụ thuộc DB có thể restart mọi Pod, khuếch đại sự cố.
- Autoscaling frontend không tạo thêm DB capacity.

Thực hành tốt là phân biệt **liveness (process không bị kẹt)**, **readiness (có nên nhận traffic)** và **startup**. Không có một công thức duy nhất: readiness có cần phụ thuộc DB hay không tùy khả năng app xử lý degraded mode; liveness thường không nên khiến transient external outage biến thành restart storm.

### 9.5. Chứng minh lỗi backend bằng telemetry có ý nghĩa

| Triệu chứng workload | Shared backend evidence | Phân biệt |
| --- | --- | --- |
| App HTTP 500/503 kèm timeout SQL | DB connection wait/latency/locks tăng ở nhiều clients | Backend bottleneck hoặc pool design |
| Consumer lag tăng | Broker disk/network/quota errors | Queue service phụ thuộc |
| Upload trả 403 | Cloud IAM/bucket policy | Authorization/config, không phải CNI mặc định |
| Upload trả 429/503 | Cloud service rate/availability | Throttling/capacity, retry budget |
| ImagePullBackOff hàng loạt | Registry auth/throttle/network | Hạ tầng cung cấp images |
| Webhook TLS x509 error | Certificate/CA/service chain | Admission add-on hoặc config trust |

**Không thử truy vấn dữ liệu thực hoặc ghi object mới trên backend production** để chứng minh nó lỗi. Dùng health endpoints được phê duyệt, metrics backend và log/traces được phân quyền.

### 9.6. Một thay đổi ứng dụng có thể làm hỏng hạ tầng chung

Không phải lúc nào add-on lỗi cũng là “trách nhiệm platform độc lập”. Ví dụ release ứng dụng thêm polling `LIST` API quá thường xuyên, làm API server/APF queues dài; hay thêm metric `request_id` làm Prometheus OOM. Nguồn gây tải có thể ở workload, **nạn nhân** lại là hạ tầng và nhiều teams.

Phải phân biệt:

1. **Nguồn kích hoạt** (workload change/traffic).
2. **Thành phần bị bão hòa** (API/observability/DB/network).
3. **Biện pháp giảm tải ngắn hạn**.
4. **Ranh giới/quotas cần có dài hạn** để giảm blast radius.

Đó là lý do RCA cần nhiều owners cùng tham gia, không tranh luận “app hay infra” chỉ dựa nơi hiện thông báo lỗi.

## 10. Quan sát và bằng chứng: số liệu nào đủ để quy trách nhiệm?

### 10.1. Golden signals theo hai lớp

Với workload:

- **Latency:** p50/p95/p99 end-to-end, latency từng dependency.
- **Traffic:** request rate, queue depth, throughput.
- **Errors:** HTTP 5xx/4xx đúng ngữ cảnh, exception counts, retry failures.
- **Saturation:** CPU throttling, memory, worker threads, DB pool wait.

Với platform:

- **API:** request latency/429, scheduler queue, admission webhook errors.
- **Nodes:** conditions, kubelet/runtime health, NIC/disk pressure.
- **Networking:** CoreDNS QPS/servfail, CNI drops/flows, Service dataplane health, gateway upstream errors.
- **Storage:** CSI provision/attach/mount latency, PVC/backend IOPS/queue.
- **Add-ons:** controller reconciliation success/lag, Deployment/DaemonSet Available/Desired, certificate expiry.

**Không có một dashboard duy nhất bao trùm mọi loại cluster**. Nguồn metrics và tên exporter thay đổi theo CNI/CSI/Gateway/Prometheus distribution; xác minh dữ liệu hiện có trước khi trích tên metric cụ thể.

### 10.2. Kubernetes Events hữu ích nhưng có giới hạn

Events trả lời được:

~~~text
FailedScheduling: node affinity conflict
FailedMount: attach/mount failed
BackOff: restarting failed container
FailedCreate: admission denied
~~~

Nhưng:

- Có TTL ngắn và có thể gộp repeated events.
- Event timestamp không luôn đủ thứ tự mili-giây để khẳng định nhân quả.
- Có thể thiếu khi API server/add-on ngắt.
- Không mang đầy đủ app stack trace hoặc cloud backend error.

**Đừng dùng “không có Event” làm bằng chứng không có sự cố**. Kết hợp status, controllers, logs/traces/metrics.

### 10.3. Application logs là bằng chứng, nhưng phải đặt trong context

Log:

~~~text
database connection refused
~~~

có thể do:

- DB process down.
- Wrong host/port trong ConfigMap.
- NetworkPolicy egress deny.
- Proxy/sidecar mTLS failure.
- Connection pool exhausted.
- Node NAT/conntrack issue.
- DB credentials/permissions (thường lỗi auth khác, nhưng client wrapper có thể gộp).

Cần đối chiếu status code, errno, hostname, network path, timestamp và DB-side logs/metrics. Không suy chắc “DB hỏng” chỉ từ một dòng ứng dụng.

### 10.4. Tracing giúp xác định hop bị chậm

Ví dụ trace:

~~~text
client (total 2.1s)
  gateway (12ms)
    checkout-api (2.0s)
      authorize-card (18ms)
      inventory-db (1.9s)
~~~

Giả thuyết DB query/connection wait mạnh hơn gateway routing. Nhưng traces có thể được sampling và thiếu spans; **không dùng một trace đơn lẻ làm bằng chứng tỉ lệ lỗi toàn hệ**. SLO metrics/error rate và backend latency distributions bổ sung.

### 10.5. Dòng thời gian RCA

| Giờ (UTC giả định) | Sự kiện | Nguồn | Mức tin cậy |
| --- | --- | --- | --- |
| 07:00 | Release checkout v2 bắt đầu | GitOps/deploy history | Cao nếu GitOps reconciled |
| 07:02 | Readiness failures bắt đầu | Pod Events/probe metrics | Cao về triệu chứng |
| 07:03 | EndpointSlice Ready giảm | Kubernetes API observation | Cao về thời điểm quan sát |
| 07:04 | Gateway 503 tăng | Ingress telemetry | Cao về downstream |
| 07:06 | DB connection errors tăng | App logs | Trung bình về root cause |
| 07:08 | DB backend metrics bình thường | Backend monitoring | Có giá trị phản chứng, còn tùy coverage |

Chuỗi này gợi lỗi config/probe của release, nhưng cần so sánh Pod cũ/mới, Service route và DB connection string. **Thời điểm đồng thời không tự chứng minh causal link**; đồng hồ nodes/app cũng có thể lệch, cần xác nhận NTP/timezone.

### 10.6. Ma trận chứng cứ chuẩn khi chuyển ticket

Một incident ticket hữu ích:

~~~text
Impact:
  checkout p99 > SLO trong 12 phút
  40% requests 503 qua gateway A

Scope:
  namespace=checkout
  affected pods=new ReplicaSet only
  old pods Healthy
  nodes/zones=mixed

Evidence:
  Deployment rollout started 07:00 UTC
  New Pod readiness: HTTP 404 on /ready
  Old Pod readiness: HTTP 200 on /health/ready
  Service selector matches both revisions
  Gateway 503 correlates with Ready endpoints drop

Hypothesis:
  Helm chart changed readinessProbe.path but app route unchanged

Next safe step:
  rollback reviewed template/path in Git and canary
Owner:
  app team + release operator
~~~

Cấu trúc này ít tranh cãi hơn “Kubernetes hỏng”. Không chụp raw Secret, cookie, access token, request payload PII trong ticket.

### 10.7. Quyền đọc và nguồn evidence khác nhau

- Application owner thường có thể xem Pod/Deployment/Service/PVC/Events namespace.
- Platform SRE có thể xem node health, CNI/CSI/CoreDNS/Ingress add-ons.
- Security team có thể xem API audit/admission policies và sensitive records.
- Cloud/DB owner có thể xem provider quotas, LB, disks, database performance.

Khi thiếu quyền, **ghi rõ data gap** và đề nghị owner lấy bằng chứng cụ thể. Không tự nâng quyền hoặc mở dashboard cross-tenant chỉ để chẩn đoán nhanh.

## 11. Runbook 10 bước: từ triệu chứng tới hành động có thể kiểm chứng

### 11.1. Bước 1 — Xác nhận môi trường, mức độ ảnh hưởng

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get deployments
kubectl -n TEN_NAMESPACE get pods -o wide
~~~

Ghi:

~~~text
Incident ID/time (UTC):
Cluster/context/environment:
Namespace/service/workload:
User impact, SLO/error budget:
Start time, affected region/zone:
Known healthy comparison:
Known recent changes:
Current owner/on-call:
~~~

Không dùng tên context quen thuộc làm bằng chứng đủ; nhiều môi trường có tên tương tự. **Tuyệt đối không apply/patch/delete trước khi xác minh cluster/context/namespace và approval**.

### 11.2. Bước 2 — Phân biệt “resource không được tạo” với “resource không khỏe”

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o wide
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get replicasets
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

Nếu **không có Pod mới**, xem ReplicaSet/Job controller `FailedCreate`. Nếu **Pod đã tồn tại**, nhìn conditions, `Node` và trạng thái containers để chọn nhánh đúng. Không hỏi logs của Pod không tồn tại.

### 11.3. Bước 3 — Phân loại Pod phase/state theo Events

~~~text
No Pod       → admission/quota/RBAC/controller
Pending      → PodScheduled, node constraints, PVC binding
Creating     → kubelet, CRI, CNI, image pull, CSI mount
CrashLoop    → last termination, previous logs, probes, dependency
Running      → readiness, service discovery, network, app response
Succeeded    → Job completion expected? controller/cron schedule?
Failed       → Pod/container exit, eviction, node loss, job semantics
~~~

`STATUS` của `kubectl get pods` là dạng hiển thị tóm tắt, không đồng nghĩa `Pod.status.phase`; ví dụ `CrashLoopBackOff` là container waiting reason, không phải Pod phase. Đọc `describe`/YAML để tránh suy sai.

### 11.4. Bước 4 — Kiểm tra rollout và bản tốt/bản lỗi

~~~bash
kubectl -n TEN_NAMESPACE rollout status deployment/TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE rollout history deployment/TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get replicasets -o wide
kubectl -n TEN_NAMESPACE get pods --show-labels
~~~

`rollout status` là lệnh quan sát nhưng có thể **chờ lâu** nếu không đặt timeout; dùng `kubectl rollout status deployment/TEN_DEPLOYMENT --timeout=10s` trong workflow nhanh khi cần. `rollout history` có thể thiếu change-cause nếu chart/GitOps không ghi metadata; so sánh actual Pod template/image digest, probe, env refs, SA và resource requests.

Nếu chỉ Pods revision mới lỗi, điều tra rollout config/code/dependency compatibility trước. Nếu Pods cả revision cũ cũng lỗi cùng thời điểm, shared infrastructure/backend có khả năng hơn. **Không suy tất cả lỗi sau deploy đều do deploy**.

### 11.5. Bước 5 — Service/EndpointSlice/Readiness

~~~bash
kubectl -n TEN_NAMESPACE get service TEN_SERVICE -o yaml
kubectl -n TEN_NAMESPACE get endpointslices \
  -l kubernetes.io/service-name=TEN_SERVICE -o yaml
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
~~~

Nếu Service không có endpoints Ready:

- Pod labels có match Service selector?
- Pod `Ready=False` do probe path/port hay dependency?
- Pod còn chưa được tạo vì quota/admission?
- EndpointSlice controller/add-on có đồng bộ không?
- Service dùng selector hay manual EndpointSlice, external name?

Nếu endpoints Ready nhưng caller timeout: tiếp tục DNS/network/dataplane/gateway thay vì tự sửa Service selector.

### 11.6. Bước 6 — DNS và network theo đối chứng

Người có quyền chỉ đọc có thể xem:

~~~bash
kubectl -n TEN_NAMESPACE get networkpolicies
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get services,endpointslices
~~~

Nếu cần thực tế kiểm tra DNS/HTTP/TCP, dùng **probe/test workload được phê duyệt** đã tồn tại trong sandbox, không tự chạy privileged `kubectl debug node`. Kết quả nên đối chiếu:

| So sánh | Ý nghĩa gợi ý |
| --- | --- |
| Same host, same route, old/new Pod | App/config change |
| Same image/service, node A vs B | Node/CNI/zone difference |
| Internal FQDN vs external FQDN | CoreDNS internal vs upstream/egress |
| Service IP vs Pod IP | Service dataplane/selector vs Pod direct path |
| Inside-cluster vs public LB | Gateway/LB/external DNS |
| Namespace A vs B, same destination | NetworkPolicy/identity/scope |

Không được coi các tests khác port, protocol, source identity hoặc TLS/SNI là đồng nhất.

### 11.7. Bước 7 — Volume và storage dependency

~~~bash
kubectl -n TEN_NAMESPACE get pvc
kubectl -n TEN_NAMESPACE describe pvc TEN_PVC
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

Phân biệt PVC chưa bind, attach/mount, filesystem permission, CSI/backend capacity và **I/O sau khi mount**. Không xóa PVC/PV, force detach hoặc đổi StorageClass để thử khi chưa có data recovery plan.

### 11.8. Bước 8 — Node/add-on/underlying services

Khi evidence gợi node/CNI/CSI/CoreDNS/metrics-server/gateway:

1. Chuyển evidence tới platform owner theo quyền.
2. Đối chiếu add-on Deployment/DaemonSet Available và Events.
3. Kiểm tra health, changes, versions, zone/pool distribution.
4. Xem telemetry API/control plane, network, storage, registry/cloud nếu cần.
5. Thử so sánh với thành phần tương đương **không thay đổi node/add-on**.
6. Xác định có sự cố external provider hoặc cloud IAM riêng không.

Người chỉ có namespace Role **không nên tự liệt kê cluster-wide Secrets, audit logs, node CNI settings hoặc Admission webhooks**. Không biết add-on namespace cũng không phải lý do quét tất cả namespaces với quyền rộng.

### 11.9. Bước 9 — Chọn biện pháp thay đổi ít nhất

| Root cause đã có bằng chứng | Mitigation có thể cân nhắc | Ràng buộc |
| --- | --- | --- |
| Probe path sai trong release | Sửa Pod template/rollback revision | GitOps + app owner approval, test readiness |
| Quota quá nhỏ cho rollout surge | Điều chỉnh surge/capacity/quota | Platform capacity, SLO, không xóa quota bừa |
| Missing Secret key | Khôi phục key/config đúng source | Bảo mật credential, không in Secret |
| NetworkPolicy thiếu DNS allow | Thêm allow rule hẹp | Security review, CNI test |
| CoreDNS/node-local outage | Platform restore add-on/route | Cluster-level change + rollback plan |
| CSI backend unavailable | Storage owner khôi phục/dời theo plan | Không delete volume, backup/data integrity |
| DB pool exhausted | App limit concurrency/pool, DB capacity | Không scale frontend bừa |
| Registry throttling | Rollout waves/cache/mirror hợp lệ | Supply-chain/image digest controls |
| Webhook timeout | Platform HA/cert/network fix | Không fail-open security mù |
| Node network/firewall issue | Platform node remediation | Không sửa iptables/CNI config thủ công |

**Không dùng “restart mọi thứ” làm chuẩn chẩn đoán**: restart có thể xóa evidence, tạo thundering herd/image pulls và làm mất các Pods đang khỏe.

### 11.10. Bước 10 — Xác minh phục hồi theo hai chiều

Không chỉ kiểm tra `Pod Running`:

- Workload desired/ready/available replicas hội tụ.
- API create/scheduling và các Pod replacements mới hoạt động.
- Service endpoints chính xác và requests thành công theo **đường client thực**.
- Gateway HTTP errors/latency/SLO phục hồi, không chỉ health check.
- Backend DB/storage/network/registry tiếp tục khỏe.
- Add-on metrics/Events không còn lỗi; không giấu lỗi bằng restart loop.
- Những namespaces khác không bị regression.
- Config đã được GitOps reconcile, không còn drift/patch tay.
- Có rollback condition và postmortem/owner rõ.

**Một mitigation chỉ có giá trị khi nguyên nhân lẫn tác động người dùng đã giảm**, không phải khi command trả exit code 0.

## 12. Lab phân tích offline: tìm lỗi thật qua năm bộ bằng chứng

### 12.1. Phạm vi an toàn

Lab sử dụng **số liệu mô phỏng dưới đây**. Không cần cluster thực, không tạo resource, không gọi backend production. Nếu được cấp sandbox riêng, có thể **chỉ đọc** trạng thái theo các lệnh ở phần trước. Không cố tình gây DNS outage, làm CrashLoopBackOff, rút PVC, scale CoreDNS xuống 0, chặn CNI hoặc thay webhook.

Mỗi case có:

1. **Triệu chứng**.
2. **Bằng chứng**.
3. **Một giả thuyết mạnh nhất**.
4. **Một phản chứng cần tìm**.
5. **Bước tiếp theo ít rủi ro nhất**.
6. **Owner/nhánh chuyển giao**.

### 12.2. Bộ chứng cứ A — Tạo Pod bị từ chối

~~~text
Deployment orders-api spec.replicas=5
Ready Pods=2
ReplicaSet events:
  FailedCreate: exceeded quota: orders-budget
  requested: pods=1, used: pods=20, limited: pods=20
kubectl get pods chỉ thấy 20 Pod active
Node resources vẫn còn
~~~

**Kết luận gợi ý:** Điểm chặn là **ResourceQuota admission**, không phải scheduler thiếu node hoặc CNI. Cần kiểm tra HPA/rollout maxSurge, số Pod terminal và quota hard, đề xuất capacity/budget change nếu được phê duyệt. **Không xóa quota** để test. Phản chứng: nếu Events lại báo FailedScheduling trên Pod đã tồn tại, còn một vấn đề scheduler khác cần điều tra.

### 12.3. Bộ chứng cứ B — DNS chỉ hỏng trên một node

~~~text
Same FQDN: payments.payments.svc.cluster.local
Pods trên worker-17:
  A lookup timeout
  B lookup timeout
Pods trên worker-23:
  C lookup success
  D lookup success
CoreDNS deployment Ready 3/3
Recent NodeLocal DNSCache DaemonSet rollout on worker-17
~~~

**Kết luận gợi ý:** Có cơ sở ưu tiên **node-local DNS/CNI/node path hoặc rollout add-on** trên worker-17. CoreDNS Ready không chứng minh DNS path tới worker-17. Phản chứng: nếu cả A/B có egress NetworkPolicy riêng khác C/D, phải xét policy. Nhờ platform xác minh cache DaemonSet/network metrics, không sửa CoreDNS global.

### 12.4. Bộ chứng cứ C — Probe sai sau release

~~~text
Image checkout:v2 on 3 new Pods
All containers Running
Readiness probe GET :8080/ready returns 404
Old checkout:v1 uses GET :8080/health/ready → 200
EndpointSlice Ready count giảm từ 3 còn 1
Gateway 503 tăng đúng trong rolling update
~~~

**Kết luận gợi ý:** New Pod template đổi **probe path** nhưng app không có endpoint tương ứng. Đây là cấu hình rollout/workload, không đủ bằng chứng CNI/Gateway lỗi. Phản chứng: nếu cả old và new readiness fail đồng thời, có thể shared dependency. Sửa probe hoặc rollback approved revision, test response/Ready/traffic.

### 12.5. Bộ chứng cứ D — CSI không provision ở zone

~~~text
PVC team-a/db-data:
  Pending, ProvisioningFailed, StorageClass=fast
PVC team-b/cache-data:
  Pending, ProvisioningFailed, StorageClass=fast
Both in zone-b topology
PVC team-c/tmp-data:
  Bound, StorageClass=standard, zone-a
CSI controller logs: cloud create-volume API 503 for zone-b
~~~

**Kết luận gợi ý:** Có cơ sở nghi **cloud volume service/CSI provisioning zone-b**; không khẳng định mọi StorageClass/zone hỏng. Phản chứng: fast PVC ở zone-b vẫn provision ngay thì cần xét PVC specs/policy khác. Storage owner điều tra CSI/cloud error, không delete PVC đang chứa dữ liệu.

### 12.6. Bộ chứng cứ E — App lỗi với database chứ không phải Service

~~~text
orders-api Pod Ready True, endpoints match
In-cluster HTTP to orders-api succeeds for /health
POST /orders returns 503 from app with request_id
Trace: database.acquire_connection waits 2.5s
DB backend reports max_connections reached
Other DB consumers have latency too
~~~

**Kết luận gợi ý:** **DB capacity/connection pool** đang nghẽn, app có thể khuếch đại qua retries/connection counts. 503 đến từ app chứ không phải gateway không có upstream. Phản chứng: nếu DB backend khỏe và error do wrong DB host chỉ ở new revision, ưu tiên workload config. Xác minh DB budget, giảm concurrency/retry storm có owner.

### 12.7. Bảng chấm phân tích lab

| Case | Tầng nghi lỗi | Vì sao không phải nhánh khác? | Evidence còn thiếu |
| --- | --- | --- | --- |
| A | Quota/admission | Pod mới chưa persist; node còn tài nguyên | Quota usage, rollout surge |
| B | NodeLocal DNS/CNI node-specific | Cùng FQDN khác node OK | Policy, cache health, DNS path |
| C | Probe/template của app | Chỉ revision mới readiness 404 | Git diff, app endpoint route |
| D | CSI/cloud storage zone | Hai tenants cùng class/zone fail | CSI/cloud status, topology |
| E | DB backend/pool | App reachable, trace DB wait | DB metrics, app pool config |

Không có dữ liệu thực thì viết **“giả thuyết phù hợp nhất với dữ kiện đã cho”**, không viết “chắc chắn tuyệt đối”.

## 13. Case study xuyên tầng: cùng lúc có rollout app và CNI upgrade

### 13.1. Bối cảnh và biểu hiện

Cluster multi-tenant chạy ba service:

~~~text
namespace checkout:
  checkout-api Deployment, 5 replicas
namespace inventory:
  inventory-api Deployment, 3 replicas
namespace billing:
  billing-api Deployment, 3 replicas

Shared platform:
  CNI with eBPF service dataplane
  CoreDNS + NodeLocal DNSCache
  Ingress/Gateway Controller
  Cloud SQL shared for checkout/inventory
~~~

09:00 đội checkout rollout chart mới. 09:02 platform bắt đầu canary CNI DaemonSet upgrade trên một nodepool. 09:05 khách hàng phản ánh checkout 503 và inventory cũng đôi lúc timeout.

Nhìn bề ngoài, **hai thay đổi gần nhau** và có vẻ “ứng dụng vừa deploy, Kubernetes vừa upgrade”. Không thể kết luận nguyên nhân chỉ từ thứ tự.

### 13.2. Timeline giả định

| Thời điểm | Quan sát | Chưa thể kết luận |
| --- | --- | --- |
| 09:00 | Checkout Deployment v2 bắt đầu | Release có thể gây lỗi app |
| 09:02 | CNI upgrade worker-pool-canary | Network có thể lỗi trên nodes canary |
| 09:04 | Checkout new Pods trên worker-canary-1 Ready=False | Probe hay network? |
| 09:05 | Inventory Pods cùng node bắt đầu DNS timeout | Nghi node-local issue |
| 09:06 | Checkout old Pods trên worker-general-2 Ready=True | Đối chứng có ích |
| 09:07 | Gateway 503 chỉ khi traffic đến endpoints bị rút | Hậu quả downstream |
| 09:08 | App logs new checkout v2 báo DB timeout | Có thể do network hoặc app config |
| 09:10 | DNS request từ inventory trên worker-canary-1 timeout, từ worker-general-2 OK | Nghi hạ tầng theo node |
| 09:12 | New checkout v2 trên worker-general-2 vẫn lỗi vì readiness path trả 404 | Có lỗi app độc lập |

Kết quả: **hai lỗi cùng tồn tại**: CNI/NodeLocal DNS path bị vấn đề trên nodepool canary và probe path của checkout v2 sai. Một mitigation chỉ giải quyết một lỗi sẽ chưa khôi phục toàn bộ SLO.

### 13.3. Vì sao một “bằng chứng” không đủ?

Nếu chỉ xem checkout new Pods:

~~~text
Checkout new Pod NotReady
  → có thể đổ cho app rollout
~~~

Nếu chỉ xem inventory DNS:

~~~text
Inventory DNS timeout
  → có thể đổ cho CNI toàn cluster
~~~

Nhưng:

- Inventory không đổi app, chỉ bị trên nodepool canary → chứng cứ của issue node-local.
- Checkout v2 ngoài nodepool canary vẫn readiness 404 → chứng cứ của issue template.
- CNI upgrade không tự giải thích HTTP 404 trên readiness handler của app.
- Probe path sai không tự giải thích DNS timeout của inventory trên cùng node.

**RCA đúng có thể có nhiều root causes và contributing factors**. Tránh chọn “một thủ phạm” khi dữ liệu chỉ ra hai đường lỗi riêng.

### 13.4. Quy trình xác minh không gây thêm lỗi

**Application team:**

~~~bash
kubectl -n checkout get pods -o wide
kubectl -n checkout describe deployment checkout-api
kubectl -n checkout get replicasets -o wide
kubectl -n checkout describe pod TEN_POD_MOI
kubectl -n checkout rollout history deployment/checkout-api
kubectl -n checkout get endpointslices \
  -l kubernetes.io/service-name=checkout-api
~~~

Tìm probe path diff giữa v1/v2, tỷ lệ readiness fail và Node assignments, không cần tạo Pods mới để gây tải.

**Platform team:** dựa node labels/add-on telemetry và CNI canary rollout status; kiểm tra NodeLocal DNSCache/Pod sandbox/network flows theo quyền, so sánh canary vs non-canary. Không đề nghị app team chạy `iptables -F` hoặc restart kubelet trên node để thử.

### 13.5. Phục hồi theo hai nhánh được phê duyệt

**Nhánh app:** rollback/sửa chart readiness path v2 qua GitOps, canary kiểm tra readiness và endpoint. **Nhánh platform:** dừng rollout CNI canary, điều tra/rollback phiên bản nodepool bị ảnh hưởng theo runbook CNI và xác minh mạng/DNS sau khi hệ thống hội tụ.

Không tắt probe vĩnh viễn để có EndpointSlice; không gỡ NetworkPolicy global, không đổi kube-proxy khi cluster dùng eBPF replacement. Hai nhóm giữ evidence và có lịch xử lý rõ.

### 13.6. Tiêu chí kết thúc sự cố

1. Checkout v2 hoặc revision được phê duyệt có Pods Ready/Available đủ.
2. Inventory DNS success/latency trên mọi nodepool về baseline.
3. Requests qua gateway đạt SLO checkout/inventory, không còn 503 do no healthy upstream.
4. New Pod creation/Sandbox trên canary nodes hoạt động.
5. Application rollback/GitOps và platform CNI desired version không còn drift.
6. Monitoring và alert phân biệt app readiness 404 với DNS timeout.
7. Không ảnh hưởng billing và các namespaces không tham gia.

### 13.7. Postmortem: cải tiến bền vững

| Vấn đề | Cải tiến |
| --- | --- |
| App rollout và CNI canary trùng window | Change calendar, blast-radius controls, dependency notice |
| Chart probe path sai | Readiness endpoint test trong CI và chart-render test |
| CNI canary ảnh hưởng Pod nhiều namespace | Nodepool/zone canary nhỏ, network synthetic checks |
| Không có correlated node DNS dashboard | NodeLocal DNS/CNI telemetry theo node |
| Gateway 503 không chỉ rõ upstream | Structured gateway logs/trace ID và endpoints dashboards |
| Nhóm đổ lỗi qua lại | Evidence template và ownership/escalation runbook |

**Case study giả định** không mô tả một lỗi cụ thể của CNI hay chart version nào. Học kỹ thuật phân biệt bằng chứng và phạm vi ảnh hưởng, không học thuộc một công cụ/nhà cung cấp.

## 14. Những hiểu nhầm phổ biến khi phân biệt lỗi workload và hạ tầng

**“`CrashLoopBackOff` nghĩa là bug code.”** Không chắc. Container đang restart; app config, external dependency, liveness, node/runtime đều có thể đóng vai trò.

**“`Pending` là scheduler chết.”** Sai. Có thể do requests, affinity, taints, PVC, node capacity; nếu admission deny, Pod thậm chí không tồn tại.

**“`ImagePullBackOff` nghĩa registry down.”** Sai. Image typo, Secret/auth hoặc node disk/network cũng có thể gây lỗi.

**“`FailedMount` là CSI bug.”** Không chắc. PVC, Secret/ConfigMap, volumeMount, permissions và backend/topology đều cần kiểm tra.

**“PVC Bound nghĩa storage performance tốt.”** Sai. Bound không bảo đảm IOPS/latency.

**“`ContainerCreating` nghĩa app code bị treo.”** Sai. App process có thể chưa bắt đầu; kubelet, CNI, image và CSI có thể đang xử lý.

**“Pod `Running` nghĩa Service phải route được.”** Sai. Pod có thể NotReady, selector/port sai, DNS/CNI/policy lỗi.

**“Pod Ready nghĩa application response mọi request thành công.”** Sai. Readiness chỉ là tín hiệu được thiết kế; backend paths khác có thể lỗi.

**“Service có EndpointSlice nghĩa traffic chắc thông.”** Sai. Data path/network/auth/targetPort vẫn có thể sai.

**“Service không có endpoints nghĩa CNI mất.”** Sai. Selector/Readiness/Pod create failure có thể giải thích.

**“CoreDNS Pods Ready nghĩa không có lỗi DNS.”** Sai. NodeLocal DNSCache, network policy, upstream và query load có thể lỗi.

**“DNS trả IP đúng nghĩa HTTP sẽ thành công.”** Sai. TCP/TLS/app/backend còn có thể fail.

**“ClusterIP fail nhưng Pod IP OK chắc kube-proxy lỗi.”** Không chắc. EndpointSlice/Service port/policy và CNI/eBPF replacement cần xét.

**“Mọi Kubernetes cluster đều có kube-proxy.”** Sai. Một số dùng eBPF/service dataplane thay thế.

**“NetworkPolicy chỉ có thể gây lỗi nếu CNI Pod down.”** Sai. Policy mới có thể chặn traffic ngay khi CNI khỏe.

**“Tắt default-deny để thử là biện pháp an toàn.”** Không. Có thể mở connectivity cross-tenant; dùng review và rule hẹp.

**“Chỉ một node lỗi thì chắc ứng dụng.”** Sai. Node-local DNS, runtime, disk, NIC, CSI plugin có thể ảnh hưởng tập Pods.

**“Node Ready nghĩa không thể có lỗi runtime/network/disk latency.”** Sai. Conditions không đo hết mọi dependency.

**“Node NotReady nghĩa server vật lý tắt.”** Không chắc. Heartbeat/API network/kubelet lỗi cũng có thể tạo trạng thái này.

**“OOMKilled luôn do node thiếu RAM.”** Không. Container memory limit/app leak có thể gây OOM độc lập với node pressure.

**“PDB ngăn mọi eviction và node failure.”** Sai. PDB chủ yếu hạn chế voluntary disruptions.

**“HTTP 503 luôn do Ingress.”** Sai. Gateway không có upstream hoặc chính app/backend trả 503 đều có thể xảy ra.

**“Public DNS fail nghĩa app container chết.”** Sai. Có thể external DNS/LB/WAF/TLS, nội bộ vẫn khỏe.

**“TLS x509 lỗi có thể bỏ qua bằng insecure mode trong production.”** Không nên. Cần sửa trust chain/cert rotation, không giảm kiểm tra bảo mật.

**“`kubectl top` hỏng chứng minh ứng dụng mất CPU.”** Sai. metrics-server/API aggregation/permissions có thể lỗi riêng.

**“HPA desired cao nhưng Available thấp chắc do thiếu node.”** Sai. Có thể quota/admission deny, image pull, mount, readiness hoặc backend.

**“Tăng maxReplicas giải quyết DB timeout.”** Không chắc. Có thể nhân connection storm tới DB.

**“Admission webhook timeout nghĩa app process crash.”** Sai. Pod creation request bị chặn trước khi chạy app.

**“Mọi `Forbidden` đều là RBAC.”** Sai. Admission policies/quotas cũng có thể trả lỗi từ chối.

**“Có policy exception ở engine khác thì PSA deny cũng bị override.”** Sai. Các admission controls có thể độc lập từ chối request.

**“Không có Events nghĩa không có lỗi.”** Sai. Events TTL ngắn, có thể thiếu/gộp; cần logs/metrics/traces.

**“Một dòng log connection refused chứng minh DB down.”** Không chắc. Host/port/policy/proxy có thể sai.

**“Một trace chậm chứng minh toàn service p99 chậm.”** Sai. Cần metrics distribution và sampling context.

**“Sự cố bắt đầu sau release thì chắc release gây lỗi.”** Không chắc. Có thể trùng node/cloud incident; cần so sánh có phản chứng.

**“Nhiều namespaces lỗi đồng nghĩa control plane toàn cluster lỗi.”** Sai. Có thể cùng DB, gateway, registry, external DNS hoặc nodepool.

**“Không truy cập API server được nghĩa tất cả Pods đã dừng.”** Sai. Existing data plane có thể tiếp tục chạy.

**“Restart CoreDNS/CNI/CSI rồi xem có hết lỗi là debug chuẩn.”** Không. Có thể lan sự cố, xóa evidence và gây outage; thay đổi cần review.

**“Xóa PVC để thử mount lại luôn an toàn.”** Sai. Có thể mất dữ liệu tùy reclaimPolicy.

**“Đổi StorageClass trực tiếp sẽ sửa PVC đang Bound.”** Không chắc và có rủi ro; cần migration plan.

**“Cloud 403 nghĩa Kubernetes ServiceAccount không được create Pods.”** Sai. Cloud IAM và Kubernetes RBAC là lớp khác nhau.

**“Tăng quyền cluster-admin giúp xác định mọi lỗi nhanh hơn.”** Không phù hợp. Least privilege, ghi data gap và owner escalation an toàn hơn.

**“Sửa trực tiếp resource live mà GitOps quản lý là rollback đã xong.”** Không. GitOps có thể reconcile lại và cần source-of-truth change.

**“Cứ thấy cùng thời điểm là đủ chứng minh nhân quả.”** Sai. Cần evidence dependency, baseline và thử nghiệm/phản chứng hợp lý.

## 15. Bài tập nhận diện tầng lỗi và đáp án gợi ý

### Bài tập 1 — Pod chưa được tạo

Deployment desired=4, chỉ có 2 Pod hiện hữu. ReplicaSet Events báo `exceeded quota: pods`. Đây là lỗi scheduler hay admission?

**Gợi ý đáp án:** Admission/quota chặn tạo Pod mới trước persist. Kiểm tra ResourceQuota used/hard, Pod counts, HPA/rollout surge; không tìm Pod Pending không tồn tại.

### Bài tập 2 — `Pending` không có node

Pod tồn tại, `PodScheduled=False`, `0/5 nodes match required node affinity`. Điều gì có khả năng sai?

**Gợi ý đáp án:** Required node affinity/labels/node pools không phù hợp; không suy CNI/registry bị lỗi. Kiểm tra Pod constraints và node labels qua platform.

### Bài tập 3 — Không toleration

Pod cần node dedicated `gpu` nhưng thiếu toleration cho taint `dedicated=gpu:NoSchedule`. Tăng CPU quota giúp gì?

**Gợi ý đáp án:** Không xử lý scheduling filter. Cần placement/taint/toleration được phê duyệt và capacity.

### Bài tập 4 — PVC trước first consumer

PVC `Pending`, StorageClass dùng `WaitForFirstConsumer`, chưa có Pod phù hợp. Có thể kết luận CSI backend down không?

**Gợi ý đáp án:** Không. Binding có thể chờ scheduling consumer. Xem PVC Events/Pod topology và StorageClass config.

### Bài tập 5 — Pod có Node, lỗi network sandbox

Pod đã bind node, Events báo `FailedCreatePodSandBox: plugin failed to assign IP`. Đây là lỗi HTTP handler?

**Gợi ý đáp án:** Chưa. App có thể chưa khởi chạy; kiểm tra CNI/IPAM/node pool, node resources và so sánh Pods mới trên các nodes.

### Bài tập 6 — ImagePullBackOff chỉ một image

Image `registry.example.invalid/app:missing` báo `manifest unknown`, image khác pull tốt cùng node. Khả năng?

**Gợi ý đáp án:** Image path/tag/digest sai hoặc image chưa push; kiểm tra CI release/registry artifact trước khi quy network outage.

### Bài tập 7 — ImagePullBackOff nhiều namespaces

Nhiều images từ cùng registry 429 trên một cluster trong giờ scale-out. Hướng điều tra?

**Gợi ý đáp án:** Registry rate limit/shared pull account hoặc network/proxy, rollout concurrency/image cache; CPU limit của app không chặn pull request rate.

### Bài tập 8 — Secret key bị thiếu

Pod `CreateContainerConfigError`, Events báo `couldn't find key API_URL in Secret app-config`. Có cần restart CoreDNS không?

**Gợi ý đáp án:** Không. Cần owner xác minh tồn tại và key theo Secret/config source; không dump credential values, kiểm tra external-secrets reconcile nếu dùng.

### Bài tập 9 — CrashLoopBackOff với exit 1

Pod app restart, previous logs `invalid database URL`. Khả năng ưu tiên?

**Gợi ý đáp án:** Workload config/env/Secret parsing, kiểm tra rollout diff và backend URL format; chưa có bằng chứng database service bị lỗi.

### Bài tập 10 — CrashLoopBackOff với liveness

Liveness probe timeout vào lúc external API chậm, app process vẫn phản hồi locally nhưng restart mỗi 30 giây. Vấn đề thuộc đâu?

**Gợi ý đáp án:** External dependency là trigger, liveness design làm khuếch đại. Sửa probe semantics/threshold và resiliency, không chỉ tăng replicas.

### Bài tập 11 — OOMKilled

Một container OOMKilled với `limits.memory=256Mi`, node không có `MemoryPressure`. Có nên kết luận node hết RAM không?

**Gợi ý đáp án:** Không. Container hit cgroup limit, có thể do app heap/leak/limit thấp. Xem usage, lastState, requests/limits và app patterns.

### Bài tập 12 — `Running` NotReady

Container `Running`, readiness HTTP GET `/ready` trả 404. Bước đầu?

**Gợi ý đáp án:** Kiểm tra đúng probe path/port, app route và release diff; không tự giả định kube-proxy hỏng.

### Bài tập 13 — EndpointSlice trống

Service selector `app=payment`, Pods mới có `app=payments-v2`, tất cả Ready=True. Vì sao Service không route?

**Gợi ý đáp án:** Selector không match labels, không có endpoints phù hợp; sửa labels/selector theo release được review, không cần sửa CNI.

### Bài tập 14 — Pod IP OK, ClusterIP fail

Từ một caller, request trực tiếp Pod IP thành công nhưng Service ClusterIP fail. Có đủ chứng minh kube-proxy đã chết không?

**Gợi ý đáp án:** Không. Kiểm tra EndpointSlices, Service port/targetPort, policy và service dataplane đúng loại (kube-proxy hoặc eBPF). Direct Pod path không hoàn toàn tương đương.

### Bài tập 15 — Tên FQDN sai

Ứng dụng namespace `checkout` gọi `orders-api` nhưng Service nằm namespace `orders`. DNS query ngắn có thể làm gì?

**Gợi ý đáp án:** Nó thường resolve theo search domain namespace caller, không tự tìm tất cả namespaces. Dùng đúng `orders-api.orders.svc.cluster.local` (cluster domain tùy cluster) hoặc FQDN phù hợp.

### Bài tập 16 — DNS theo node

Pods trên node A fail DNS nội bộ, node B OK, CoreDNS Pods Ready. Nhận định?

**Gợi ý đáp án:** Nghi NodeLocal DNSCache/CNI/node network/policy trên node A hơn CoreDNS toàn cluster, cần đối chứng cùng query/identity.

### Bài tập 17 — Chỉ external DNS lỗi

Service nội bộ resolves, domain external timeout. Hướng điều tra?

**Gợi ý đáp án:** Upstream DNS/egress/NAT/firewall/proxy, CoreDNS forwarding hoặc NodeLocal cache, không chỉ sửa app Deployment.

### Bài tập 18 — NetworkPolicy sau rollout

Sau default-deny egress, app mất DNS nhưng CoreDNS vẫn khỏe. Nên xóa default deny luôn không?

**Gợi ý đáp án:** Không. Phân tích allow rules theo DNS path/CNI thực, thêm rule hẹp được security review, xác minh bằng sandbox.

### Bài tập 19 — Request nhỏ OK, lớn treo

Một API response 1KiB thành công nhưng payload 1MiB treo qua node-to-node path; app và DB log không có lỗi. Nêu một nhóm giả thuyết.

**Gợi ý đáp án:** MTU/path-MTU/fragmentation, proxy limits, network dataplane; cần network telemetry và đối chứng size/protocol, không kết luận chắc CNI.

### Bài tập 20 — Lỗi HTTP 503

Gateway trả 503, application logs không có request tương ứng, EndpointSlice không có endpoints Ready. Ai cần kiểm tra gì?

**Gợi ý đáp án:** App owner kiểm tra Pod/readiness/selector/controller FailedCreate; gateway owner xác minh no healthy upstream. Không mặc định app handler trả 503.

### Bài tập 21 — Public DNS fail

Ứng dụng qua Service ClusterIP khỏe nhưng người dùng Internet báo `DNS_PROBE_FINISHED_NXDOMAIN` cho host public. Kết luận sơ bộ?

**Gợi ý đáp án:** External DNS record/delegation/propagation hoặc host config chưa đúng; không chứng minh Pod/app down. Kiểm tra public DNS/LB với platform/DNS owner.

### Bài tập 22 — Ingress route sai

Ingress backend trỏ `checkout-api` port 8080, Service chỉ khai báo port 80/targetPort 8080. Vấn đề ở đâu?

**Gợi ý đáp án:** Ingress tham chiếu **Service port** 8080 không tồn tại; backend port phải là Service port 80 (nếu config đúng). Đây là routing config, không nhất thiết CNI outage.

### Bài tập 23 — Gateway API CRD không có

`kubectl get httproutes` báo unknown resource type. Có đủ bằng chứng Gateway controller bị hỏng không?

**Gợi ý đáp án:** Không. Cluster có thể chỉ dùng Ingress hoặc Gateway API CRD chưa được cài; xác định actual architecture trước.

### Bài tập 24 — mTLS certificate

Pod-to-Pod TCP kết nối được nhưng request qua service mesh báo TLS unknown CA. Nên tắt mTLS để debug không?

**Gợi ý đáp án:** Không. Kiểm tra certificate rotation, trust bundle, identity/sidecar versions và mesh controller health bằng quyền phù hợp, giữ security policy.

### Bài tập 25 — FailedMount một PVC

Pod mount failure; PVC Bound, Events `permission denied` sau khi image đổi UID. CSI controller khỏe. Hướng nào?

**Gợi ý đáp án:** Kiểm tra securityContext `runAsUser/fsGroup`, filesystem ownership/access mode và volume mount permissions; chưa đủ bằng chứng backend CSI outage.

### Bài tập 26 — CSI outage theo zone

Nhiều tenants cùng StorageClass/zone có `ProvisioningFailed` với cloud API 503; zone khác bình thường. Nên làm gì?

**Gợi ý đáp án:** Storage/platform owner kiểm tra CSI/cloud regional status/quota và topology; không xóa PVC/PV, không tự chuyển production DB zone.

### Bài tập 27 — `kubectl top` lỗi

`kubectl top pods` trả lỗi Metrics API nhưng app HTTP SLO vẫn khỏe. Có nhất thiết scale app xuống không?

**Gợi ý đáp án:** Không. Kiểm tra metrics-server/API aggregation/permissions, HPA resource metrics nếu cần; app data path có thể hoàn toàn khỏe.

### Bài tập 28 — HPA không scale

HPA CPU utilization unknown, Pods thiếu CPU requests, metrics-server healthy. Lỗi ưu tiên?

**Gợi ý đáp án:** Workload resources spec/CPU metric availability; HPA CPU utilization thường cần requests hợp lệ, không tự kết luận metrics-server hỏng.

### Bài tập 29 — Webhook timeout

`kubectl get pods` vẫn chạy, nhưng ReplicaSet không tạo được Pod vì `failed calling webhook` timeout. API server down toàn bộ không?

**Gợi ý đáp án:** Không. Có thể validating/mutating webhook Service/cert/network/availability lỗi ở admission create path; platform owner điều tra. Không đổi failurePolicy sang Ignore mù.

### Bài tập 30 — Policy explicit deny

Admission trả `violates PodSecurity restricted: privileged`. Cách xử lý?

**Gợi ý đáp án:** Sửa Pod securityContext/image theo policy hoặc exception được review và scoped. Đây là deny hợp lệ nếu policy áp đúng, không phải lỗi scheduler/CNI.

### Bài tập 31 — Operator RBAC

Operator Pod Ready nhưng reconcile logs báo `cannot create deployments in namespace team-a`. Có cần khởi động lại CSI không?

**Gợi ý đáp án:** Không. Kiểm tra Role/RoleBinding/ServiceAccount/namespace theo ít quyền nhất và approval; một operator khỏe process vẫn thiếu quyền tạo child object.

### Bài tập 32 — Control plane và data plane

Khi API server tạm không reachable, external gateway tiếp tục phục vụ requests của Pods cũ. Điều đó có mâu thuẫn không?

**Gợi ý đáp án:** Không. Existing dataplane có thể tiếp tục; API write/scheduler/controllers/HPA/reconciliation có thể bị gián đoạn. Kiểm tra blackbox SLO riêng với kubectl availability.

### Bài tập 33 — Node NotReady

Node `Ready=Unknown` sau mất kết nối API, nhưng cloud VM power on. Có thể khẳng định node vật lý đã chết?

**Gợi ý đáp án:** Không. Heartbeats/API path/kubelet lỗi cũng gây Unknown; platform kiểm tra node status/lease/cloud telemetry.

### Bài tập 34 — Node-local disk pressure

Hai teams cùng node bị eviction khi log agent ghi nhiều và disk đầy. Đây chỉ là lỗi hai ứng dụng sao?

**Gợi ý đáp án:** Không. Node disk pressure/observability pipeline là shared infrastructure bottleneck; cần kiểm tra logs, ephemeral usage, kubelet eviction policy và quota/rate logging ở nguồn.

### Bài tập 35 — Backend 403

Ứng dụng đọc cloud bucket trả 403, Kubernetes Pod/SA vẫn Ready và RBAC được phép get ConfigMaps. ClusterRoleBinding cluster-admin có sửa được cloud 403 chắc chắn không?

**Gợi ý đáp án:** Không. Cloud IAM trust/bucket policy/credential riêng; Kubernetes RBAC khác cloud authorization. Sửa đúng identity qua security/cloud owner.

### Bài tập 36 — Database connection storm

HPA scale app từ 3 lên 12, mỗi Pod DB pool 30, DB max connections 250; sau đó HTTP 503 tăng. Nêu một vấn đề có thể xảy ra.

**Gợi ý đáp án:** Trần theo app `12×30=360>250` connections, có thể cạn pool/backend; cần concurrency/pool/HPA budget và database telemetry, không kết luận chắc chỉ từ số cấu hình.

### Bài tập 37 — No Event

Pod không còn Events cũ sau 10 ngày. Có thể kết luận sự cố FailedMount trước đó không xảy ra?

**Gợi ý đáp án:** Không. Kubernetes Events có TTL/aggregation; cần archived events/logs/monitoring/audit phù hợp.

### Bài tập 38 — Hai sự cố cùng lúc

CNI upgrade làm DNS timeout trên nodepool canary; app release cùng lúc đổi readiness path từ `/ready` sang `/health` sai. Nên chọn một thủ phạm duy nhất không?

**Gợi ý đáp án:** Không. Có hai chuỗi chứng cứ độc lập; xử lý CNI/node path và app probe config riêng, xác minh mọi SLO.

### Bài tập 39 — Restart làm mất evidence

Không rõ tại sao Pod restart; một người đề xuất xóa toàn bộ Pods và restart CoreDNS trước khi đọc logs. Rủi ro?

**Gợi ý đáp án:** Mất `--previous` logs/Events, tạo image pull/restart storms, lan outage. Ưu tiên thu thập read-only status/logs/metrics rồi mitigation có owner.

### Bài tập 40 — Tình huống tổng hợp

Sau rollout, `payment-api` từ 4 Ready xuống 1. Pod mới `ContainerCreating`, một số `FailedMount` do CSI, một số `ImagePullBackOff` 429 registry; Service endpoints còn 1. Đồng thời gateway trả 503 và HPA desired=8. Hãy phân tích.

**Gợi ý đáp án:** Không quy mọi 503 cho gateway hay application handler; có ít nhất **hai failure modes trước container startup** (CSI mount và registry throttling), giảm số Ready endpoints và HPA desired không tạo capacity. Ghi số Pods theo reason/node/zone, PVC/StorageClass, image digests, registry quota và change timeline; storage/platform/registry owners điều tra song song, app owner xác minh Deployment readiness/rollout surge. Không xóa PVC hoặc tăng HPA vô hạn; phục hồi từng dependency có approval, kiểm tra new Pods Ready và Gateway SLO sau đó.

## 16. Checklist on-call: kiểm chứng nhánh workload hay hạ tầng

### 16.1. Trước khi truy cập cluster

- [ ] Đã xác nhận cluster/context/environment/namespace chính xác.
- [ ] Đã ghi incident ID, timestamp UTC và tác động người dùng/SLO.
- [ ] Đã biết quyền mình có; không yêu cầu cluster-admin cho mọi công việc.
- [ ] Có danh sách resource owner và on-call của platform/network/storage/DB/security.
- [ ] Đã chọn bước **đọc trước, thay đổi sau** theo mức an toàn.
- [ ] Không có lệnh xóa/restart/patch node/CSI/CNI/admission chưa được phê duyệt.
- [ ] Không đưa Secret values, access token, PII, kubeconfig vào chat/ticket.

### 16.2. Nhận diện bước hỏng của Pod

- [ ] Pod object **có tồn tại** hay controller bị `FailedCreate`?
- [ ] `PodScheduled` condition và nodeName nói gì?
- [ ] Events có `FailedScheduling`/quota/admission/taint/PVC topology?
- [ ] Pod đã tạo sandbox/network/image pull/volume mount chưa?
- [ ] `ImagePullBackOff` là image typo/auth/registry/network/node disk loại nào?
- [ ] `FailedMount` đến từ PVC spec/Secret/access mode/CSI/backend?
- [ ] Container `lastState.terminated.reason/exitCode` nói gì?
- [ ] Có logs `--previous` được phép trước khi GC/restart không?
- [ ] Readiness/liveness/startup probes có đúng endpoint/threshold?
- [ ] Pod `Running` và `Ready` có bị nhầm với “request khỏe” không?
- [ ] Có khác biệt old/new ReplicaSet trong rollout?

### 16.3. Kiểm tra Service và network

- [ ] Service selector khớp Pod labels/version?
- [ ] EndpointSlices có đúng addresses, ports, readiness/serving conditions?
- [ ] Service port và targetPort/named port chính xác?
- [ ] Caller có dùng đúng namespace/FQDN/cluster domain?
- [ ] Có NetworkPolicy egress/ingress hoặc CNI-specific policy mới?
- [ ] CoreDNS/NodeLocal DNSCache health, upstream DNS và node distribution được đối chiếu?
- [ ] Biết cluster dùng kube-proxy hay eBPF service dataplane replacement?
- [ ] Same-source path đến Pod IP, ClusterIP và DNS name có khác nhau không?
- [ ] Có khác biệt cùng node vs khác node, cùng zone vs khác zone?
- [ ] Có metric MTU/conntrack/NAT/NIC drops nếu lỗi theo tải/size?
- [ ] Không chạy packet flood hoặc bypass policy production để test.

### 16.4. Kiểm tra gateway và external dependencies

- [ ] Phân biệt response do gateway tạo hay app/backend tạo.
- [ ] Ingress class/Gateway API/controller/route thực đang sử dụng được xác minh.
- [ ] Host/path/TLS SNI/backend refs/Service port đã kiểm tra.
- [ ] External DNS/LB/WAF/firewall/health check có thay đổi?
- [ ] Mesh sidecar/ambient mTLS/cert/policy có tồn tại không?
- [ ] Database/queue/cache/external API latency, errors, quotas được kiểm tra?
- [ ] Cloud IAM/Workload Identity khác Kubernetes RBAC đã được phân biệt?
- [ ] Không tắt TLS verification, mesh auth hoặc egress controls để “làm request qua”.
- [ ] Không dùng credential thật hoặc ghi dữ liệu thật vào backend để test.

### 16.5. Kiểm tra node và add-ons

- [ ] Có nhóm Pods hỏng cùng node/nodepool/zone không?
- [ ] Node Ready/pressure/allocatable và kubelet/runtime evidence có phù hợp?
- [ ] CNI DaemonSet/IPAM/Pod sandbox errors có xảy ra với Pods mới?
- [ ] CoreDNS/NodeLocal DNSCache có bị node-specific outage?
- [ ] CSI provision/attach/mount đã phân biệt với PVC spec và backend IOPS?
- [ ] Registry pull failures có phân theo image/node/credential không?
- [ ] Admission webhook lỗi timeout/TLS khác explicit policy deny?
- [ ] metrics-server/HPA data availability khác app serving health?
- [ ] Control plane/API request errors khác existing dataplane traffic?
- [ ] APF/controller request storm có bằng chứng trước khi đổi priority?
- [ ] Mọi điều tra cluster-scoped do owner được cấp quyền thực hiện.

### 16.6. Phân biệt và xác minh nguyên nhân

- [ ] Có ít nhất một **giả thuyết thay thế** cho nguyên nhân ban đầu?
- [ ] Phạm vi ảnh hưởng đã xác định bằng namespaces/nodes/zones/dependencies?
- [ ] Có healthy control đúng thời điểm/đường đi để so sánh?
- [ ] Các thay đổi app/infra/security/external được lập timeline?
- [ ] Một log/Event đơn lẻ chưa bị nâng thành bằng chứng nhân quả tuyệt đối?
- [ ] Biết rõ điểm tạo lỗi đầu tiên: API, scheduler, kubelet, readiness, gateway, backend?
- [ ] Có thể có **hai lỗi đồng thời**, đã tách các nhánh chưa?
- [ ] Bằng chứng thiếu được ghi và chuyển đúng owner, không tự nâng quyền.
- [ ] Root cause, contributing factors và customer impact được ghi riêng.

### 16.7. Trước khi thực hiện mitigation/rollback

- [ ] Đã xác nhận action tác động ở scope nhỏ nhất cần thiết.
- [ ] Có người phê duyệt/change ticket/incident commander theo quy trình.
- [ ] Đã lưu logs, status, Events, metrics cần thiết trước restart.
- [ ] Có rollback target và điều kiện dừng nếu tác động xấu.
- [ ] Không xóa PVC/PV/Secret hoặc cluster-level resource để thử nếu rủi ro dữ liệu.
- [ ] Không đổi webhook failurePolicy thành Ignore chỉ để bypass security.
- [ ] Không tắt NetworkPolicy/mTLS/TLS verification toàn cluster.
- [ ] Không tăng ResourceQuota/HPA/nodes vô hạn khi backend vẫn nghẽn.
- [ ] Biện pháp có người theo dõi SLO và các tenants khác.
- [ ] Chỉnh source-of-truth GitOps, không chỉ patch tay rồi để drift.

### 16.8. Sau khi phục hồi

- [ ] New Pods được tạo/schedule/start/Ready bình thường.
- [ ] Deployment/StatefulSet/DaemonSet/Job desired state hội tụ đúng.
- [ ] Service EndpointSlices đúng và request qua caller path thực thành công.
- [ ] Gateway/TLS/external DNS/network/backend SLO đã hồi phục.
- [ ] Không còn admission/quota/scheduling/CSI/CNI errors bất thường.
- [ ] HPA/metrics-server và platform add-ons cần thiết phục hồi theo scope.
- [ ] Không che mất cảnh báo bằng cách disable probes hoặc tắt logging.
- [ ] Đã kiểm tra side effects trên tenants khác/nodes/zones khác.
- [ ] Rollback/change đã được reconcile trong GitOps.
- [ ] Timeline, root cause, phản chứng, chủ sở hữu và preventive actions được ghi.

## 17. Tổng kết: chẩn đoán theo đường phụ thuộc, không theo nhãn lỗi

### 17.1. Bảng quyết định nhanh

| Triệu chứng đầu tiên | Lớp cần tìm bằng chứng | Một sai lầm hay gặp |
| --- | --- | --- |
| Controller không tạo được Pod | Admission/RBAC/ResourceQuota/webhook | Đi tìm scheduler issue khi Pod chưa tồn tại |
| Pod tồn tại, chưa bind Node | Requests/affinity/taints/PVC topology/capacity | Xóa Pod liên tục thay vì đọc FailedScheduling |
| Pod bind Node, chưa start | Image pull, CNI sandbox, CSI mount, runtime | Đổ cho application HTTP code |
| Container restart | Exit code, previous logs, OOM, probes, dependencies | Gọi CrashLoopBackOff là root cause |
| Container Running/NotReady | Readiness path/port, dependency, mesh | Xem Running là sẵn sàng |
| Pod Ready, Service no endpoints | Selector/EndpointSlices/ports/conditions | Quy CNI outage ngay |
| DNS lookup fail | FQDN, CoreDNS, NodeLocal, egress policy | CoreDNS Ready nên kết luận DNS tốt |
| ClusterIP fail, Pod IP OK | Service dataplane, EndpointSlices, policy | Khẳng định kube-proxy chết ở cluster eBPF |
| Chỉ public endpoint fail | External DNS/LB/Ingress/Gateway/TLS | Restart toàn bộ app Pods |
| PVC Pending/FailedMount | Claim, StorageClass, CSI/backend, topology | Xóa PV/PVC thử |
| HPA unknown | Metrics API/adapters, requests/permissions | Xem app chắc chắn down |
| Nhiều teams cùng dependency chậm | DB/registry/network/storage/observability | Gán lỗi cho mọi app độc lập |
| API server read khỏe, create timeout | Admission webhook/quota/API writes | Kết luận control plane hoàn toàn down |

### 17.2. Công thức vận hành bốn bước

~~~text
1. Xác định TÁC ĐỘNG
   - người dùng/SLO, namespace/service, khi nào, ở đâu

2. Tìm ĐIỂM THẤT BẠI ĐẦU TIÊN
   - admission → scheduler → runtime → probes → Service
   → DNS/CNI/Gateway → backend

3. Thu BẰNG CHỨNG VÀ PHẢN CHỨNG
   - Events, conditions, logs/traces/metrics, healthy controls
   - timeline của code/config/add-on/cloud changes

4. SỬA HẸP VÀ XÁC MINH
   - đúng owner, approval, GitOps, rollback
   - Pod lifecycle lẫn request SLO, không làm hại tenants khác
~~~

### 17.3. Vòng lặp trạng thái mong muốn và quan sát thực tế

~~~mermaid
flowchart TD
    GIT["Git/Deployment desired state"] --> API["API admission/authorization"]
    API --> SCHED["Controller + scheduling"]
    SCHED --> NODE["Kubelet/CRI/CNI/CSI"]
    NODE --> POD["Containers + probes"]
    POD --> SVC["Service/EndpointSlices + networking"]
    SVC --> GATE["Gateway/LB + external backend"]
    GATE --> SLO["Client errors/latency/SLO"]
    SLO --> EVID["Events/logs/metrics/traces"]
    EVID --> HYP["Hypothesis + counterevidence"]
    HYP --> FIX["Scoped remediation + verify"]
    FIX --> GIT
~~~

**Desired state** nói Kubernetes đang cố đạt điều gì; **actual state** nói các controllers, nodes và workloads đã đạt đến đâu; **observability** nói người dùng thật có nhận được dịch vụ đúng chất lượng không. Một rollout chỉ “Available=True” nhưng DB/Ingress bị lỗi vẫn chưa phải phục hồi hoàn chỉnh.

### 17.4. Kết luận

Phân biệt lỗi workload với lỗi add-on hoặc dịch vụ hạ tầng bên dưới đòi hỏi hiểu **các lớp Kubernetes phối hợp như thế nào**, thay vì ghi nhớ một bảng “status → nguyên nhân”. ResourceQuota và admission có thể ngăn Pod ra đời; scheduler và node constraints ảnh hưởng Pod placement; kubelet/CRI/CNI/CSI quyết định sandbox, image và volume; process/probes quyết định container startup/Ready; Service/EndpointSlice, DNS, network dataplane và gateway quyết định request có tới ứng dụng hay không; database, registry, cloud IAM, storage hoặc service mesh có thể làm request thất bại ngay cả khi Pods Ready.

Triệu chứng như `Pending`, `CrashLoopBackOff`, `ImagePullBackOff`, `FailedMount` hoặc HTTP 503 phải được giải thích bằng **bằng chứng ở điểm thất bại đầu tiên** và một đối chứng lành phù hợp. Có thể đồng thời có lỗi app lẫn lỗi CNI/CSI/DB; một sự cố hạ tầng có thể do thay đổi workload khuếch đại. **Phạm vi ảnh hưởng và thời điểm thay đổi chỉ là gợi ý, không phải bằng chứng nhân quả tự thân**.

Trong thực hành vận hành Kubernetes, hãy ưu tiên đọc trước thay đổi, giữ nguyên evidence, thực hiện phép thử ít rủi ro, bảo vệ RBAC/Secret/NetworkPolicy/PVC, chuyển vấn đề cho owner đúng tầng, và xác minh phục hồi bằng cả **Pod desired-state convergence lẫn SLO thực tế qua request path**. Đó là cách khắc phục sự cố chính xác, nhanh, có thể kiểm chứng mà không làm hạ tầng dùng chung kém an toàn hơn.











