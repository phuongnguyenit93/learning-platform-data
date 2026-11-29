# Quy trình khoanh vùng từ controller tới Pod, container và ứng dụng

## Mục tiêu

Khi workload Kubernetes lỗi, một thông báo như `Deployment unavailable`, `Pod Pending` hoặc `CrashLoopBackOff` chỉ mô tả **triệu chứng ở một tầng**. Cách điều tra đáng tin cậy là đi theo chuỗi quản lý trạng thái mong muốn, xác định tầng đầu tiên có sai lệch, rồi kiểm tra bằng chứng ở tầng kế tiếp.

Trong chương **Chẩn đoán workload**, bài học này hướng dẫn:

- Từ triệu chứng ban đầu, xác định cluster, namespace, workload, thời điểm và phạm vi ảnh hưởng.
- Lần theo quan hệ **controller → Pod → container → tiến trình ứng dụng**; biết khi nào cần kiểm tra Service, mạng, lưu trữ, scheduling và RBAC.
- Đối chiếu `spec` (mong muốn), `status` (quan sát được), condition, Event, container state, exit code và log.
- Phân biệt lỗi scheduling, tạo Pod, khởi động container, ứng dụng và đường đi của lưu lượng.
- Thực hành chẩn đoán một Deployment có container liên tục thoát và sửa tại **Deployment** để controller tự hội tụ về trạng thái mong muốn.
- Xác minh sau khắc phục, giữ bằng chứng và tránh thay đổi không cần thiết trên cluster đang vận hành.

## 1. Bản đồ các tầng cần khoanh vùng

Với Deployment, vòng điều phối điển hình là:

```mermaid
flowchart TD
    D["Deployment<br/>replicas, template, strategy"] --> R["ReplicaSet<br/>quản lý số Pod"]
    R --> P["Pod<br/>scheduling, volume, readiness"]
    P --> C["Container<br/>image, runtime, restart"]
    C --> A["Ứng dụng<br/>config, dependency, HTTP, logic"]
    S["Service / EndpointSlice / Ingress<br/>đường đi lưu lượng"] -.-> P
    X["Node, Storage, DNS, RBAC<br/>hạ tầng và phụ thuộc"] -.-> P
    X -.-> C
    X -.-> A
```

Không phải workload nào cũng có Deployment/ReplicaSet:

| Loại workload | Quan hệ điều khiển phổ biến | Điểm cần kiểm tra |
| --- | --- | --- |
| Deployment | Deployment → ReplicaSet → Pod | Rollout, số replica, strategy, condition, revision |
| StatefulSet | StatefulSet → Pod có tên/identity ổn định | Thứ tự rollout, PVC, ordinal, readiness |
| DaemonSet | DaemonSet → Pod trên các node phù hợp | Node selector/taint, số node mong muốn và khả dụng |
| Job | Job → Pod | Số lần thành công/thất bại, `backoffLimit`, thời hạn chạy |
| CronJob | CronJob → Job → Pod | Lịch chạy, Job tạo ra, `concurrencyPolicy`, lần chạy gần nhất |

**Nguyên tắc:** bắt đầu ở tầng mà người dùng báo lỗi, nhưng lần theo **owner thực sự** của tài nguyên. Với Deployment, chỉnh trực tiếp Pod thường chỉ có tác dụng tạm thời vì controller có thể thay thế Pod theo template. Sửa nguyên nhân ở Deployment, ConfigMap, Secret, PVC hoặc thành phần phụ thuộc phù hợp.

## 2. Thu thập bối cảnh trước khi chẩn đoán

Ghi lại bốn dữ kiện: **triệu chứng, phạm vi, thời điểm bắt đầu, thay đổi gần nhất**. Ví dụ: “Từ 10:15, API checkout trả 503 ở namespace `shop`; Deployment mong muốn 3 replica nhưng chỉ 1 replica sẵn sàng; trước đó vừa có rollout”.

Xác nhận đang nhìn đúng cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespaces
kubectl get deployments -n shop
```

Trong bài, `shop`, `checkout-api` và các tên Pod là ví dụ; thay chúng bằng tên thực tế. Nếu thiếu quyền truy cập, dùng `kubectl auth can-i` để kiểm tra quyền đang có:

```bash
kubectl auth can-i get deployments -n shop
kubectl auth can-i list pods -n shop
kubectl auth can-i list events -n shop
```

Ưu tiên thao tác **chỉ đọc** khi điều tra: `get`, `describe`, `logs`, `rollout status`. Các lệnh `apply`, `set env`, `scale`, `rollout undo` hay `delete` có thể thay đổi trạng thái cluster và cần được thực hiện theo quyền hạn, quy trình của môi trường.

### Bộ lệnh rà soát ban đầu

```bash
# Kiểm tra controller
kubectl get deployment checkout-api -n shop
kubectl describe deployment checkout-api -n shop

# Liệt kê ReplicaSet và Pod theo nhãn của workload
kubectl get replicasets -n shop -l app=checkout-api
kubectl get pods -n shop -l app=checkout-api -o wide

# Event mới được tạo trong namespace
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

**Không giả định label `app=checkout-api` luôn đúng.** Hãy đọc `.spec.selector` của Deployment hoặc `kubectl describe deployment`, rồi chọn nhãn khớp thực tế. Cùng tên ứng dụng trong dashboard chưa chắc đồng nghĩa với selector của controller.

## 3. Tầng controller: đối chiếu trạng thái mong muốn và thực tế

### 3.1. Deployment đang yêu cầu gì?

```bash
kubectl get deployment checkout-api -n shop -o wide
kubectl describe deployment checkout-api -n shop

# Kiểm tra generation mà controller đã quan sát
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.metadata.generation}{" desired generation / "}{.status.observedGeneration}{" observed generation\n"}'

# Kiểm tra số replica
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.spec.replicas}{" desired; "}{.status.replicas}{" actual; "}{.status.updatedReplicas}{" updated; "}{.status.readyReplicas}{" ready; "}{.status.availableReplicas}{" available\n"}'
```

| Dấu hiệu | Cách hiểu |
| --- | --- |
| `spec.replicas=3`, `readyReplicas=1` | Chưa đủ Pod sẵn sàng; cần xem controller đã tạo bao nhiêu Pod và chúng bị lỗi ở đâu. |
| `observedGeneration` nhỏ hơn `metadata.generation` | Controller có thể chưa xử lý spec mới; trạng thái hiển thị chưa phản ánh đầy đủ lần thay đổi gần nhất. |
| `Progressing=False` kèm `ProgressDeadlineExceeded` | Rollout không tiến triển trong khoảng `progressDeadlineSeconds`; cần điều tra Pod/ReplicaSet liên quan. |
| `ReplicaFailure=True` | Controller không thể tạo/xóa replica như mong muốn; kiểm tra reason, Event, quota và quyền liên quan. |
| `Available=False` | Deployment chưa đạt mức khả dụng tối thiểu theo chiến lược rollout. |

Các condition như `Available`, `Progressing` và `ReplicaFailure` nằm trong `.status.conditions[]`. `Progressing=True` **chưa đủ** để kết luận rollout đã hoàn tất. Đối chiếu thêm `reason`, số replica và lệnh rollout:

```bash
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'

kubectl rollout status deployment/checkout-api -n shop --timeout=90s
kubectl rollout history deployment/checkout-api -n shop
```

`kubectl rollout history` giúp phát hiện các revision Deployment còn trong lịch sử, nhưng không phải kho lưu mọi thay đổi cấu hình hoặc nhật ký kiểm toán đầy đủ.

### 3.2. Controller đã tạo ReplicaSet/Pod nào?

Với Deployment, ReplicaSet quản lý các Pod theo template:

```bash
kubectl get replicasets -n shop -l app=checkout-api
kubectl describe deployment checkout-api -n shop
kubectl get pods -n shop -l app=checkout-api -o wide
```

Trong `describe deployment`, xem phần **NewReplicaSet**, **OldReplicaSets**, Events và số Pod ở mỗi trạng thái. Nếu không thấy Pod, phân biệt hai trường hợp:

- **Controller chưa tạo được Pod**: kiểm tra condition `ReplicaFailure`, Event `FailedCreate`, ResourceQuota, LimitRange và cấu hình controller.
- **Pod được tạo nhưng chưa Ready**: chuyển sang kiểm tra Pod/Node/container; đừng dừng ở thông báo “Deployment unavailable”.

Có thể xác định controller sở hữu Pod qua `ownerReferences`:

```bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .metadata.ownerReferences[*]}{.kind}{"/"}{.name}{"\n"}{end}'
```

Với Pod do Deployment tạo, owner trực tiếp thường là **ReplicaSet**. ReplicaSet lại có owner Deployment. Điều này giúp tránh sửa nhầm Pod hoặc một ReplicaSet cũ.

### 3.3. Khi controller là Job, StatefulSet hoặc DaemonSet

Không áp dụng máy móc lệnh rollout của Deployment cho mọi workload:

```bash
kubectl get statefulsets -n shop
kubectl get daemonsets -n shop
kubectl get jobs -n shop
kubectl get cronjobs -n shop
```

Với Job, tập trung vào `succeeded`, `failed`, `active`, `backoffLimit` và log Pod của từng lần chạy. Với StatefulSet, kiểm tra Pod ordinal và PVC của replica lỗi. Với DaemonSet, so sánh `DESIRED`, `CURRENT`, `READY` với Node selector/taint. Với CronJob, đi theo CronJob → Job → Pod trước khi đọc container log.

HPA có thể thay đổi `spec.replicas` của workload theo metrics. Nếu số replica biến động ngoài dự kiến:

```bash
kubectl get hpa -n shop
kubectl describe hpa <hpa-name> -n shop
```

Khi có HPA, xem target, metrics, giới hạn min/max và sự kiện HPA trước khi kết luận ai đó “scale sai”.

## 4. Tầng Pod: scheduling, conditions, events và tài nguyên phụ thuộc

Sau khi xác nhận controller đã tạo Pod, hãy chọn **một Pod không đạt trạng thái mong muốn** để phân tích sâu:

```bash
kubectl get pods -n shop -l app=checkout-api -o wide
kubectl describe pod <pod-name> -n shop

kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'
```

Cần phân biệt **Pod phase** (`Pending`, `Running`, `Succeeded`, `Failed`, `Unknown`) với cột **STATUS** do `kubectl get pods` tổng hợp. `CrashLoopBackOff` và `ImagePullBackOff` thường là lý do ở **container state**, không phải giá trị `.status.phase` của Pod.

### 4.1. Pod `Pending` hoặc không được gán Node

Quan sát `PodScheduled`, sự kiện `FailedScheduling` và phần **Events** của `describe pod`.

| Dấu hiệu | Hướng kiểm tra tiếp |
| --- | --- |
| `PodScheduled=False`, `Unschedulable` | CPU/RAM requests, taints/tolerations, affinity, nodeSelector, topology spread, quota |
| `FailedMount` hoặc `FailedAttachVolume` | PVC/PV, CSI, volume attachment, Secret/ConfigMap, node |
| `FailedCreatePodSandBox` | Container runtime, CNI, cấu hình mạng node |
| `CreateContainerConfigError` | Cấu hình container như Secret/ConfigMap/key bị thiếu, biến môi trường hoặc volume |
| `ImagePullBackOff` | Image name/tag, registry, imagePullSecret, mạng registry, rate limit |

Lệnh bổ sung theo giả thuyết:

```bash
# Trạng thái Node và điều kiện áp lực tài nguyên
kubectl get nodes
kubectl describe node <node-name>

# PVC của namespace và chi tiết claim liên quan
kubectl get pvc -n shop
kubectl describe pvc <pvc-name> -n shop

# Event ở namespace theo thời điểm tạo
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

`kubectl top nodes` hoặc `kubectl top pods -n shop` có thể hỗ trợ xem mức sử dụng CPU/RAM, **nếu Metrics Server và Metrics API khả dụng**; metrics tiêu thụ tức thời không thay thế requests/limits khi giải thích scheduling.

### 4.2. Pod `Running` nhưng `Ready=False`

Một Pod `Running` có thể chưa sẵn sàng phục vụ traffic. Hãy xem:

- `ContainersReady` và `Ready` trong `.status.conditions[]`.
- Trạng thái readiness/startup probe, số lần probe thất bại và Event `Unhealthy`.
- Ứng dụng có lắng nghe đúng port/interface, đủ thời gian khởi tạo và kết nối dependency cần thiết không.
- `readinessGates` nếu Pod sử dụng custom readiness conditions.

Probe ảnh hưởng khác nhau:

| Probe | Tác động khi thất bại |
| --- | --- |
| `startupProbe` | Khi được cấu hình, trì hoãn áp dụng liveness/readiness cho đến lúc startup thành công; thất bại quá ngưỡng có thể dẫn đến restart. |
| `readinessProbe` | Container/Pod bị đánh dấu không sẵn sàng; không nhất thiết restart container. |
| `livenessProbe` | Nếu thất bại đủ ngưỡng, kubelet có thể restart container. |

Nếu readiness lỗi nhưng liveness vẫn đạt, Pod có thể `Running` và container không restart. Phân biệt điều đó với crash tiến trình để chọn hướng điều tra đúng.

## 5. Tầng container: lifecycle, restart, image và log

Với Pod có nhiều container ứng dụng/sidecar, **chọn đúng container**:

```bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'

kubectl describe pod <pod-name> -n shop
```

Trong `describe pod`, xem `State`, `Last State`, `Reason`, `Exit Code` và `Restart Count` của từng container.

| Trạng thái hoặc lý do | Ý nghĩa thực hành |
| --- | --- |
| `Waiting: ImagePullBackOff` | Chưa lấy được image; kiểm tra registry và xác thực kéo image. |
| `Waiting: CrashLoopBackOff` | Container đã thoát liên tiếp và kubelet đang backoff trước lần restart tiếp theo. |
| `Terminated: Error` | Tiến trình đã kết thúc với lỗi; cần xem exit code và log. |
| `Terminated: OOMKilled` | Container bị kết thúc vì out-of-memory; kiểm tra giới hạn memory, xu hướng sử dụng và ứng dụng. |
| `Restart Count` tăng | Có restart; đối chiếu thời điểm với `Last State`, probe, Event và log. |

Exit code `137` thường liên quan `SIGKILL`, có thể gặp khi OOM nhưng **không đủ một mình** để khẳng định nguyên nhân; cần kết hợp `reason=OOMKilled`, Event và thông tin node/runtime.

### 5.1. Log phiên hiện tại và phiên trước

```bash
# Log container app hiện tại
kubectl logs <pod-name> -n shop -c app \
  --timestamps=true --tail=100

# Log phiên container vừa kết thúc trước lần restart gần nhất
kubectl logs <pod-name> -n shop -c app \
  --previous --timestamps=true --tail=200

# Theo dõi log mới, giới hạn lượng trả về ban đầu
kubectl logs <pod-name> -n shop -c app \
  --follow --since=10m --tail=50
```

`--previous` chỉ dùng cho phiên container trước **trong cùng Pod**, nếu log còn tồn tại. Nó không truy xuất log của Pod đã bị Deployment thay thế khi rollout. Nếu container chưa từng restart hoặc log đã bị dọn, lệnh có thể không có dữ liệu.

Xem nhiều container trong Pod:

```bash
kubectl logs <pod-name> -n shop \
  --all-containers=true --prefix=true --timestamps=true --tail=100
```

Khi nghi ngờ init container, lấy riêng theo tên init container bằng `-c`. Nếu Pod có nhiều replica, xem thêm Pod cùng ReplicaSet để phân biệt lỗi cá biệt với lỗi chung của image/template.

### 5.2. Đọc log để tạo giả thuyết có thể kiểm chứng

Ví dụ log:

```text
2026-11-29T02:11:41Z startup: loading configuration
2026-11-29T02:11:41Z fatal: missing environment variable DATABASE_URL
```

Giả thuyết ban đầu: ứng dụng thoát vì thiếu biến môi trường. Bước tiếp theo là kiểm tra cấu hình nguồn cấp biến đó ở **Deployment template** (`env`/`envFrom`) và tham chiếu Secret/ConfigMap; không cần in toàn bộ giá trị Secret ra màn hình.

Không mặc định kết luận “Secret không tồn tại”: có thể tên key sai, namespace không khớp, bản rollout chưa cập nhật hoặc ứng dụng đọc tên biến khác với template. Kết luận chỉ sau khi xác nhận bằng chứng bổ sung.

## 6. Tầng ứng dụng và đường đi lưu lượng

Khi container đang chạy và Pod `Ready=True` mà người dùng vẫn gặp lỗi HTTP, timeout hoặc 5xx, mở rộng điều tra từ tiến trình đến Service và dependency.

### 6.1. Xác định ứng dụng có thực sự phục vụ hay không

Kiểm tra log ứng dụng, health endpoint, port lắng nghe, cấu hình và các kết nối phụ thuộc. Nếu được phép `pods/portforward`, có thể cô lập thử ứng dụng qua port-forward:

```bash
# Cần thay <pod-name> và port bằng giá trị thực tế
kubectl port-forward -n shop pod/<pod-name> 18080:8080
```

Trong terminal khác, gửi request tới `http://127.0.0.1:18080/health` **nếu ứng dụng có endpoint đó**. Port-forward mở đường đi từ máy đang chạy lệnh tới Pod; nó không chứng minh Service, Ingress hoặc DNS đều đúng.

Với image tối giản không có shell/curl, đừng mặc định `kubectl exec` sẽ hoạt động. Có thể dựa vào log, port-forward hoặc quy trình debug container được tổ chức cho phép. `kubectl debug` có thể tạo ephemeral container/Pod và là thao tác thay đổi, cần quyền phù hợp.

### 6.2. Dò Service → EndpointSlice → Pod

```bash
kubectl get services -n shop
kubectl describe service checkout-api -n shop

# EndpointSlice do Service checkout-api quản lý
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=checkout-api

kubectl get ingress -n shop
```

Nếu Service không có endpoint có thể định tuyến, kiểm tra:

- `spec.selector` của Service có khớp label của Pod hay không.
- Pod có `Ready=True` không; thông thường EndpointSlice phản ánh readiness của endpoint, nhưng có ngoại lệ như `publishNotReadyAddresses`.
- `port` và `targetPort` của Service có trỏ đúng cổng container/ứng dụng.
- EndpointSlice có đúng địa chỉ, tình trạng `ready`/`serving`/`terminating` theo API và tình huống hay không.
- Nếu đi qua Ingress/Gateway, kiểm tra rule host/path, TLS, backend và controller tương ứng.

Nếu port-forward vào Pod hoạt động nhưng truy cập qua Service lỗi, ưu tiên xem selector, endpoint, port và network policy/kube-proxy/CNI (tùy cụm). Nếu cả port-forward lẫn Service đều lỗi, trước tiên xem tiến trình ứng dụng và dependency.

### 6.3. Lưu trữ, mạng và quyền ứng dụng

Không phải mọi lỗi ứng dụng đều do code:

| Triệu chứng | Lớp phụ thuộc cần kiểm tra |
| --- | --- |
| Kết nối database timeout | DNS, NetworkPolicy, Service đích, endpoint, firewall, database |
| Ghi file thất bại | PVC/PV, mount path, quyền filesystem, disk pressure |
| Ứng dụng nhận `Forbidden` từ Kubernetes API | ServiceAccount, Role/RoleBinding, ClusterRole/ClusterRoleBinding, API verb/resource |
| Ứng dụng đọc sai cấu hình | ConfigMap, Secret, key, `envFrom`/`env`, thời điểm cập nhật biến môi trường |
| Giật cục vì CPU hoặc bị OOM | Requests/limits, usage metrics, HPA/VPA (nếu có), Node pressure |

Lệnh `kubectl auth can-i` kiểm tra quyền của **danh tính đang sử dụng kubectl**. Kiểm tra thay danh tính ServiceAccount với `--as` cần quyền impersonation thích hợp; không suy ra quyền của ứng dụng chỉ từ kết quả `can-i` của người vận hành.

Biến môi trường được nạp vào container khi khởi động không tự cập nhật chỉ vì giá trị Secret/ConfigMap nguồn đã thay đổi. File được mount có cơ chế cập nhật khác và tùy cách mount; vẫn cần kiểm tra ứng dụng có đọc lại nội dung hay không.

## 7. Quy trình điều tra có quyết định rõ ràng

```mermaid
flowchart TD
    A["Xác nhận context, namespace,<br/>thời điểm, phạm vi ảnh hưởng"] --> B{"Controller đạt<br/>replica/condition mong muốn?"}
    B -- "Chưa" --> C["Kiểm tra controller, ReplicaSet,<br/>Events, rollout, HPA"]
    B -- "Đã" --> N{"Người dùng vẫn gặp lỗi?"}
    C --> P{"Pod đã được tạo<br/>và scheduling?"}
    P -- "Chưa" --> S["FailedCreate/FailedScheduling,<br/>Node, PVC, quota"]
    P -- "Rồi" --> Q{"Container chạy ổn<br/>và Pod Ready?"}
    Q -- "Chưa" --> R["describe Pod, state/restart,<br/>logs hiện tại và previous,<br/>probe/config"]
    Q -- "Rồi" --> N
    N -- "Có" --> V["Ứng dụng, Service,<br/>EndpointSlice, Ingress,<br/>dependency"]
    N -- "Không" --> Z["Xác minh phục hồi,<br/>ghi bằng chứng và nguyên nhân"]
    S --> Z
    R --> Z
    V --> Z
```

Sơ đồ thể hiện điểm **chọn tầng kiểm tra**, không có nghĩa mọi nhánh đều đã sửa xong sau một bước. Sau khi có giả thuyết, cần xác nhận, khắc phục đúng tầng, rồi quay lại quan sát trạng thái thực tế.

### Bảng khoanh vùng nhanh

| Triệu chứng ban đầu | Xem trước | Nếu chưa có kết luận |
| --- | --- | --- |
| Deployment có `0/3 READY` | `describe deployment`, ReplicaSet, số replica, condition | Pod/Events; nếu thiếu Pod thì quota/`FailedCreate` |
| Pod `Pending` | `describe pod`, `PodScheduled`, Event | Node, scheduling policy, PVC |
| Pod `ImagePullBackOff` | Container Waiting reason, Event | Image/registry, imagePullSecret, DNS/network registry |
| Pod `CrashLoopBackOff` | `Last State`, `Restart Count`, `logs -p` | App config, probe, OOM, dependency |
| Pod `Running` nhưng `Ready=False` | Readiness condition và probe Event | App health endpoint, startup, port, dependency |
| Pod `Ready=True` nhưng Service không trả lời | Service selector, EndpointSlice, targetPort | Ingress/Gateway, DNS, NetworkPolicy, node dataplane |
| Một replica lỗi, các replica khác khỏe | So sánh Pod, node, PVC, image, config | Node-local problem, data, phân bố workload |
| Tất cả replica đồng loạt lỗi sau rollout | Revision, Deployment template, log hiện tại/previous | ConfigMap/Secret, image mới, hệ thống phụ thuộc chung |

## 8. Thực hành: Deployment có container crash, chẩn đoán rồi sửa tại controller

Bài lab sử dụng namespace riêng `troubleshoot-lab` và image BusyBox để tái hiện lỗi ứng dụng do biến môi trường chưa được cung cấp. Chỉ chạy khi có quyền tạo tài nguyên trong cluster học tập.

### 8.1. Tạo Deployment lỗi có kiểm soát

```bash
kubectl create namespace troubleshoot-lab
```

Lưu YAML sau thành `triage-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: triage-demo
  namespace: troubleshoot-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: triage-demo
  template:
    metadata:
      labels:
        app: triage-demo
    spec:
      containers:
        - name: app
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "app: starting"
              if [ "$STARTUP_MODE" != "ok" ]; then
                echo "app: STARTUP_MODE is missing or invalid" >&2
                exit 23
              fi
              echo "app: healthy"
              while true; do sleep 60; done
```

Triển khai và xem controller:

```bash
kubectl apply -f triage-demo.yaml

kubectl get deployment triage-demo -n troubleshoot-lab
kubectl describe deployment triage-demo -n troubleshoot-lab
kubectl get replicasets -n troubleshoot-lab -l app=triage-demo
kubectl get pods -n troubleshoot-lab -l app=triage-demo -o wide
```

Mong đợi: controller muốn hai replica, đã tạo Pod nhưng tiến trình ứng dụng kết thúc với mã `23` vì `STARTUP_MODE` không được đặt. Kubelet thử khởi động lại container; sau một số lần, cột STATUS có thể hiện `CrashLoopBackOff`.

### 8.2. Khoanh vùng đúng tầng

Chọn một Pod từ danh sách vừa lấy và thay `<pod-name>` ở các lệnh sau:

```bash
# Xem trạng thái Container, Last State, Restart Count và Event
kubectl describe pod <pod-name> -n troubleshoot-lab

# Xem log phiên container trước nếu đã restart
kubectl logs <pod-name> -n troubleshoot-lab \
  -c app --previous --tail=50 --timestamps=true

# Xem log hiện tại
kubectl logs <pod-name> -n troubleshoot-lab \
  -c app --tail=50 --timestamps=true
```

Tập hợp bằng chứng:

1. **Controller:** `spec.replicas=2` nhưng không đủ Pod Ready.
2. **Pod:** Pod đã được tạo; scheduling và image pull có thể vẫn thành công.
3. **Container:** container `app` kết thúc với exit code `23`, restart count tăng.
4. **Ứng dụng:** log ghi `STARTUP_MODE is missing or invalid`. Cần sửa cấu hình ở Pod template của Deployment.

Nếu lệnh `--previous` chạy trước lần restart đầu tiên, hãy kiểm tra `Restart Count` và thử sau khi kubelet đã restart; tránh kết luận thiếu log là lỗi khác.

### 8.3. Khắc phục tại Deployment và xác minh hội tụ

Thêm biến môi trường vào **Deployment template** qua lệnh chỉ sử dụng cho lab:

```bash
kubectl set env deployment/triage-demo \
  -n troubleshoot-lab STARTUP_MODE=ok

kubectl rollout status deployment/triage-demo \
  -n troubleshoot-lab --timeout=180s

kubectl get deployment triage-demo -n troubleshoot-lab
kubectl get replicasets -n troubleshoot-lab -l app=triage-demo
kubectl get pods -n troubleshoot-lab -l app=triage-demo -o wide
```

Sau thay đổi, Deployment tạo ReplicaSet/Pod mới theo template cập nhật. Mong đợi: hai Pod mới chạy và Ready, Deployment đạt `2/2 READY`. Xem log một Pod mới để xác nhận dòng `app: healthy`.

```bash
kubectl logs <new-pod-name> -n troubleshoot-lab \
  -c app --tail=30 --timestamps=true
```

Lab minh họa nguyên tắc **đưa spec đúng vào controller rồi kiểm tra trạng thái thực tế hội tụ**. Không cần sửa trực tiếp container hoặc Pod lỗi vì controller chịu trách nhiệm tái tạo chúng.

### 8.4. Dọn dẹp

```bash
kubectl delete deployment triage-demo -n troubleshoot-lab
kubectl delete namespace troubleshoot-lab
```

Chỉ xóa namespace nếu đó là namespace thực hành bạn vừa tạo và không chứa tài nguyên cần giữ của người khác.

## 9. Ghi lại bằng chứng và xác minh sau khắc phục

Mẫu ghi nhận điều tra ngắn gọn:

| Mục | Ví dụ |
| --- | --- |
| Phạm vi | `shop` / Deployment `checkout-api` / revision 12 |
| Thời điểm | 10:15–10:32, ghi rõ múi giờ |
| Triệu chứng | 3 replicas mong muốn, 1 available; HTTP 503 tăng |
| Bằng chứng controller | `Available=False`, ReplicaSet mới có hai Pod chưa Ready |
| Bằng chứng Pod/container | Pod đã schedule, container restart, `Last State: Error` |
| Bằng chứng ứng dụng | `logs --previous`: thiếu `DATABASE_URL` |
| Giả thuyết & kiểm tra | Biến env không được map từ Secret key; xác minh template và key |
| Thay đổi & kết quả | Sửa template qua quy trình triển khai; rollout hoàn tất, 3/3 Ready |
| Hành động tiếp theo | Kiểm tra alert cấu hình, tránh lỗi cấu hình lặp lại |

Sau khi khắc phục:

- So sánh lại số replica, rollout status và conditions của controller.
- Kiểm tra Pod mới có Ready, restart count ổn định và container log không còn lỗi gây sự cố.
- Xác minh qua **đường đi người dùng thật** (Service/Ingress/Gateway) nếu triệu chứng ban đầu là lỗi truy cập.
- Theo dõi Event, error rate, latency và metrics trong khoảng thời gian phù hợp để phát hiện tái diễn.
- Bảo vệ thông tin nhạy cảm khi lưu log, manifest và nội dung sự cố; hạn chế sao chép Secret hoặc token vào báo cáo.

## 10. Các ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Pod `Running` nghĩa là ứng dụng khỏe” | Phải kiểm tra `Ready`, probe, app logs và đường đi lưu lượng. |
| “`CrashLoopBackOff` là Pod phase” | Đây thường là lý do trạng thái chờ của container; xem `containerStatuses`. |
| “Deployment `Progressing=True` nghĩa là rollout thành công” | Cần xem `reason`, `readyReplicas`, `observedGeneration` và rollout status. |
| “Một Pod có log tốt nghĩa là mọi replica đều tốt” | Chọn Pod đúng revision và so sánh các Pod cùng controller. |
| “`kubectl logs --previous` xem được log Pod cũ” | Nó chỉ xem phiên container trước trong cùng Pod, nếu log còn lưu. |
| “Sửa trực tiếp Pod là sửa triệt để” | Với controller, cần sửa spec/config/dependency ở đúng cấp quản lý. |
| “Không có Warning Event nghĩa là không có lỗi” | Event có thể hết hạn, bị gộp, chưa được phát hoặc không bao phủ triệu chứng. |
| “Chỉ cần health check trong container để chứng minh Service hoạt động” | Phải xác minh selector, EndpointSlice, network và điểm truy cập của người dùng. |

### Tài liệu tham khảo Kubernetes

- [Debug Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/)
- [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)
- [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/)
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [`kubectl logs`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)
