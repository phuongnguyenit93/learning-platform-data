# Quản lý tài nguyên, quyền đặc biệt và tác động lên toàn cụm

## 1. Một DaemonSet có thể ảnh hưởng toàn cluster như thế nào?

Trong Kubernetes, **DaemonSet** quản lý một tập Pod chạy trên **các node đủ điều kiện** thay vì đặt tổng số replica như Deployment. Khi có node mới phù hợp, controller cố gắng tạo Pod DaemonSet trên node đó; khi thay đổi nhãn, taint, lịch cập nhật hoặc vòng đời node, tập Pod mục tiêu cũng thay đổi. Mô hình này lý tưởng cho các thành phần hoạt động ở cấp node như thu thập log, giám sát, CNI, CSI node plugin hoặc agent bảo mật.

Nhưng một thay đổi nhỏ có thể nhân lên theo số node:

- Một agent dùng thêm 128 MiB RAM trên 100 node có thể tiêu tốn thêm **12.800 MiB**, tương đương khoảng **12,5 GiB**, trên toàn cluster.
- Một image lỗi được rollout trên nhiều node có thể đồng loạt làm mất tín hiệu log/metrics.
- Một agent có quyền `privileged` hoặc mount filesystem host trên mọi node làm bề mặt rủi ro bảo mật lan rộng.
- Một DaemonSet mạng hoặc lưu trữ bị cập nhật sai có thể ảnh hưởng nhiều workload không nằm trong namespace của chính agent.

Bài thuộc chương **DaemonSet** trong mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, tập trung vào quản lý tài nguyên, quyền đặc biệt và tác động lên toàn cụm. Tư duy xuyên suốt là Kubernetes cố gắng đưa **trạng thái thực tế** về **trạng thái mong muốn**, nhưng người vận hành phải khai báo đúng tài nguyên, quyền, phạm vi node và quy trình thay đổi an toàn.

Sau bài này, bạn có thể:

1. Giải thích node nào phải chạy Pod của DaemonSet và vì sao `DESIRED` khác số node toàn cluster.
2. Lập ngân sách requests/limits theo node và toàn cụm, liên hệ với QoS, OOM, eviction và autoscaling.
3. Đánh giá các quyền `privileged`, `hostNetwork`, `hostPID`, `hostPath`, Linux capabilities và ServiceAccount/RBAC.
4. Giới hạn blast radius bằng node selection, toleration, admission policy và RollingUpdate.
5. Tự triển khai và quan sát một DaemonSet **không đặc quyền** trên cluster lab, xử lý sự cố và dọn dẹp đúng phạm vi.

## 2. DaemonSet đặt Pod lên node nào?

Một DaemonSet được triển khai theo `spec.selector` và `spec.template` giống các workload controller khác, nhưng **không có trường `spec.replicas`**. Controller xác định node đủ điều kiện qua label, node affinity, taint/toleration và các điều kiện liên quan, rồi tạo Pod với ràng buộc node để scheduler hoàn tất quá trình placement.

```mermaid
flowchart TD
  A["DaemonSet: selector + Pod template"] --> B["Xét các node trong cluster"]
  B --> C{"Khớp nodeSelector/affinity?"}
  C -->|Không| D["Không chạy Pod trên node"]
  C -->|Có| E{"Taint/toleration phù hợp?"}
  E -->|Không| D
  E -->|Có| F["Node thuộc tập mong muốn"]
  F --> G["Tạo Pod với ràng buộc node"]
  G --> H{"Scheduler, admission, tài nguyên cho phép?"}
  H -->|Chưa| I["Pending / chờ xử lý"]
  H -->|Có| J["Pod được khởi động và kiểm tra Ready"]
```

**Một Pod trên mỗi node** là trạng thái mục tiêu thông thường, không phải bảo đảm tức thời tại mọi thời điểm. Trong rollout, lỗi node hoặc chuyển tiếp trạng thái, có thể tạm thiếu Pod; với một số cấu hình RollingUpdate hỗ trợ `maxSurge`, có thể tạm có hơn một instance trên một node.

Đọc các trường của DaemonSet:

| Trường trạng thái | Ý nghĩa khi vận hành |
| --- | --- |
| `desiredNumberScheduled` | Số node controller xác định cần có Pod của DaemonSet |
| `currentNumberScheduled` | Số node mong muốn hiện có Pod tương ứng |
| `numberReady` | Số node mong muốn có Pod Ready |
| `numberAvailable` | Số node có Pod đủ điều kiện available, kể cả `minReadySeconds` nếu đặt |
| `updatedNumberScheduled` | Số node mong muốn đã có Pod dùng template cập nhật |
| `numberMisscheduled` | Số node đang chạy Pod DaemonSet dù không còn là node đích theo tiêu chí hiện hành |

Các lệnh đọc (thay `LAB_CONTEXT` bằng context thực tế và tên tài nguyên nếu cần):

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT -n ds-lab get daemonsets -o wide
kubectl --context LAB_CONTEXT -n ds-lab describe daemonset node-footprint
```

Trước khi tạo lab ở mục 8, namespace và DaemonSet có thể chưa tồn tại; `NotFound` không phải lỗi cấu hình.

### 2.1. Node selector và affinity

`nodeSelector` giới hạn nhóm node có label khớp:

```yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
```

Nếu hầu hết node là Linux, cấu hình này **vẫn bao phủ gần toàn cluster**. Muốn triển khai canary trên vài node, cần nhãn do nhóm vận hành quản trị (chẳng hạn `observability.example.com/canary: "true"`) và chọn đúng nhóm đó. `nodeAffinity` có thể biểu diễn nhiều điều kiện hơn, nhưng không thay thế nguyên tắc xác minh nhãn trước khi triển khai.

### 2.2. Taint và toleration

Kubernetes tự bổ sung một số toleration cho Pod DaemonSet với các taint hệ thống để hỗ trợ agent ở cấp node, chẳng hạn `node.kubernetes.io/not-ready`, `unreachable`, `disk-pressure`, `memory-pressure`, `pid-pressure` và `unschedulable`; các Pod dùng `hostNetwork` còn có trường hợp liên quan `network-unavailable`. Taint tùy chỉnh, bao gồm taint control-plane của nhiều cluster, **không mặc định được dung thứ**.

Ví dụ một toleration có phạm vi:

```yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: observability
    effect: NoSchedule
```

**Toleration chỉ cho phép scheduling lên node có taint tương ứng, không buộc scheduler chọn node đó.** Nếu cần nhóm node observability, kết hợp một nhãn và selector/affinity tương ứng. Không thêm `operator: Exists` cho mọi taint hoặc dung thứ control-plane chỉ vì muốn `DESIRED` tăng.

## 3. Tính ngân sách requests/limits cho mỗi node và toàn cluster

DaemonSet thường hiện diện trên nhiều node, nên cấu hình resources phải được kiểm tra cả **theo node** và **theo tổng số node mục tiêu**.

| Cấu hình | Ý nghĩa | Rủi ro khi không phù hợp |
| --- | --- | --- |
| `requests.cpu` | Scheduler dùng để tính khả năng đặt Pod theo CPU | Request quá cao khiến Pod Pending, giảm CPU khả dụng cho ứng dụng |
| `limits.cpu` | Giới hạn mức CPU mà container có thể sử dụng | Thấp quá có thể gây throttling, log/metrics xử lý chậm |
| `requests.memory` | Bộ nhớ dành cho tính toán scheduling và hành vi xử lý thiếu tài nguyên | Quá thấp dẫn đến đánh giá thiếu nhu cầu thực tế trên node |
| `limits.memory` | Giới hạn bộ nhớ tại runtime | Vượt giới hạn có thể gây OOM kill, restart lặp lại |
| `requests/limits.ephemeral-storage` | Quản lý nhu cầu dung lượng tạm trên node | Cache và buffer lớn có thể làm tăng disk pressure/eviction |
| `emptyDir` hoặc hostPath | Lưu dữ liệu tạm hoặc truy cập đường dẫn host | Phải xét quyền, giới hạn dung lượng và cleanup trên từng node |

Ví dụ **đoạn container spec** cho agent có tải vừa phải:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "128Mi"
    ephemeral-storage: "256Mi"
  limits:
    cpu: "400m"
    memory: "512Mi"
    ephemeral-storage: "1Gi"
```

Với 40 node đích, requests như trên tương ứng tổng khoảng **4 CPU và 5 GiB RAM** của DaemonSet; đây là *ngân sách scheduler*, không phải số đo mức dùng tức thời. Cần cộng thêm sidecar, Pod overhead và DaemonSet khác. Khi autoscaler tăng số node, số Pod DaemonSet và tổng ngân sách thường tăng theo; vì vậy chi phí vận hành có thể tăng ngay cả khi Deployment ứng dụng chưa scale.

**Đừng mặc định rằng limit là request.** Khi một limit được đặt mà request bị bỏ trống, các quy tắc mặc định/admission có thể gán request bằng limit nếu chưa có giá trị khác. Tốt nhất khai báo cả hai trên cơ sở số liệu đo được và chính sách `LimitRange` của namespace.

### 3.1. QoS, OOM và eviction

Theo cấu hình CPU/memory, Pod thường được phân loại `Guaranteed`, `Burstable` hoặc `BestEffort`. Với Guaranteed, các container cần đặt requests và limits CPU/memory bằng nhau theo quy tắc QoS; Burstable có ít nhất một dạng đảm bảo nhưng không đủ điều kiện Guaranteed; BestEffort thiếu các yêu cầu tương ứng. QoS ảnh hưởng cách Kubernetes ưu tiên xử lý áp lực tài nguyên, nhưng **không bảo đảm Pod miễn nhiễm với lỗi node hoặc OOM**.

- **CPU throttling:** agent vẫn chạy nhưng có thể không kịp đẩy log, metric, packet hoặc event.
- **Memory OOM:** container bị kết thúc; DaemonSet controller vẫn giữ Pod mong muốn, container có thể restart liên tục.
- **Disk pressure:** cache, log buffer hay ghi file tạm có thể làm thiếu dung lượng node, ảnh hưởng workload khác.
- **Eviction:** kubelet có thể ưu tiên loại Pod theo mức sử dụng tài nguyên, requests, priority và tín hiệu thiếu tài nguyên.

Không cấp priority cao chỉ để che việc sizing không đúng. Nên đo CPU/memory p95/p99, mức tăng đột biến của log và buffer, kiểm thử ở node nhỏ nhất và node bận nhất trước khi rollout diện rộng.

## 4. Quyền đặc biệt: quyền container, host và Kubernetes API không giống nhau

Một số DaemonSet làm việc với host thật sự cần quyền rộng hơn ứng dụng thông thường: CNI cấu hình mạng, CSI node plugin thao tác mount, log collector đọc log runtime, monitoring agent đọc thông tin node. Tuy nhiên, **không phải DaemonSet nào cũng cần root hoặc privileged**.

| Cơ chế | Có thể cho phép | Rủi ro cần kiểm soát |
| --- | --- | --- |
| `privileged: true` | Container có quyền mạnh với host | Làm giảm cách ly, tăng ảnh hưởng nếu image/agent bị xâm phạm |
| `runAsUser: 0` | Chạy với UID root **trong container** | Không đồng nghĩa `privileged`, nhưng nguy hiểm hơn khi kết hợp host mounts |
| `allowPrivilegeEscalation` | Cho phép tiến trình tăng quyền theo điều kiện hệ thống | Ưu tiên `false` nếu không cần |
| `capabilities.add` | Thêm Linux capabilities như quyền quản trị mạng | Chỉ cấp capability cụ thể sau review, tránh `SYS_ADMIN` nếu không có nhu cầu bắt buộc |
| `hostNetwork: true` | Dùng network namespace của node | Có thể đụng host port, tiếp cận dịch vụ localhost của node; NetworkPolicy phụ thuộc CNI |
| `hostPID: true` | Tham gia PID namespace của node | Tăng khả năng quan sát và tác động vào process host |
| `hostIPC: true` | Chia sẻ IPC namespace của host | Tăng bề mặt truy cập IPC ngoài phạm vi Pod |
| `hostPath` | Mount filesystem node vào container | Có thể lộ dữ liệu, credential hoặc cho phép ghi thay đổi host |
| `hostPort` | Ràng buộc cổng trên node | Xung đột với ứng dụng/agent khác, giới hạn khả năng scheduling |
| `ServiceAccount` + RBAC | Quyền truy cập Kubernetes API | Có thể ảnh hưởng toàn cụm nếu gắn ClusterRoleBinding rộng |

**Đặc quyền OS/container, quyền truy cập host và quyền Kubernetes API là các chiều khác nhau.** Container không chạy root vẫn có thể truy cập API rộng nếu có token ServiceAccount với RBAC rộng. Một Pod không có token API nhưng mount hostPath nhạy cảm vẫn có thể ảnh hưởng node.

### 4.1. Ví dụ hostPath: chỉ đọc chưa phải hoàn toàn an toàn

Một cấu hình collector đọc log host có thể có đoạn:

```yaml
volumes:
  - name: host-logs
    hostPath:
      path: /var/log
      type: Directory
containers:
  - name: collector
    image: example.invalid/collector:v1
    volumeMounts:
      - name: host-logs
        mountPath: /host-logs
        readOnly: true
```

**Đây là mẫu để đánh giá rủi ro, không phải manifest lab có thể triển khai trực tiếp.** Mount `readOnly` giảm rủi ro ghi đè log nhưng không hạn chế việc đọc dữ liệu nhạy cảm trong đường dẫn đó. `hostPath` truy cập filesystem của **từng node**, không phải volume chia sẻ giữa các Pod. Đừng mount `/`, socket runtime hoặc thư mục credential chỉ để đơn giản hóa debug.

### 4.2. Pod Security Admission

Kubernetes có các mức Pod Security Standard phổ biến: `privileged`, `baseline` và `restricted`. Khi namespace áp dụng `restricted`, Pod sử dụng `privileged`, `hostNetwork`, `hostPID` hoặc `hostPath` có thể bị admission từ chối. Đối với CNI/CSI hoặc agent bắt buộc truy cập host, tổ chức cần có namespace và quy trình cấp ngoại lệ **có phạm vi**, không tắt policy trên mọi namespace để vượt lỗi.

Trong lab không đặc quyền, chúng ta dùng namespace gắn nhãn `restricted`, container không root, `seccompProfile: RuntimeDefault`, filesystem chỉ đọc, drop capabilities và không mount token API.

## 5. ServiceAccount và RBAC: tránh nhân quyền API lên mọi node

Các Pod DaemonSet thường dùng cùng ServiceAccount. Khi agent có quyền truy cập API cluster-wide, sự cố một Pod trên một node có thể mở đường truy cập đến resource ở nhiều namespace.

| Nhu cầu thực | Quyền nên cân nhắc | Không nên cấp mặc định |
| --- | --- | --- |
| Agent chỉ ghi log ra stdout | `automountServiceAccountToken: false`, không cần Role | Token API không dùng hoặc `cluster-admin` |
| Đọc Pod metadata trong một namespace | Role với `get/list/watch pods` trong namespace | Wildcard verbs/resources toàn cluster |
| Thu thập Pod metadata toàn cluster | ClusterRole chỉ với resource, verb thực sự cần và review | Quyền đọc mọi Secret |
| Đọc metadata Node | `get/list/watch nodes` nếu có nhu cầu hợp lệ | `update/patch nodes`, `nodes/proxy` không có lý do |
| CNI/CSI đặc thù | RBAC theo contract của plugin, audit và ServiceAccount riêng | Dùng mặc định `default` rồi cấp wildcard |

Ví dụ **ClusterRole chỉ đọc thông tin Node** (minh họa phạm vi quyền, **không phải yêu cầu triển khai cho lab**):

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: node-metadata-reader
rules:
  - apiGroups: [""]
    resources: ["nodes"]
    verbs: ["get", "list", "watch"]
```

ClusterRole **chưa cấp quyền cho ai** nếu thiếu RoleBinding hoặc ClusterRoleBinding gắn với danh tính cụ thể. Nếu agent không cần gọi API, bỏ cả role và token. Trong lab, biến `NODE_NAME` lấy từ **Downward API**, không cần quyền đọc Node. Khi kiểm tra RBAC của user, `kubectl auth can-i` phản ánh quyền của danh tính trong kubeconfig, **không chứng minh** ServiceAccount của agent có quyền tương tự.

Với người vận hành, quyền `pods/exec`, `pods/attach`, `pods/portforward` có thể cho phép tương tác với agent nhạy cảm. Hãy phân quyền chúng tách biệt với quyền chỉ xem `pods/log` và bật audit theo chính sách tổ chức.

## 6. Khoanh vùng tác động của DaemonSet

Phạm vi chạy trên node, quyền, tài nguyên và priority phải được đánh giá **đồng thời**:

1. **Node selection:** dùng `nodeSelector`/`nodeAffinity` theo nhóm node đã xác minh; hạn chế canary trên một tập nhỏ bằng nhãn do quản trị viên quản lý.
2. **Taint/toleration:** chỉ dung thứ đúng taint thật sự cần; toleration không ép node được chọn, nên kết hợp selection.
3. **Resources:** xét `allocatable` của node nhỏ nhất, requests/limits và tải tăng đột biến.
4. **PriorityClass:** chỉ tăng ưu tiên khi agent thật sự cần thiết cho hoạt động node; ưu tiên quá cao có thể làm Pod ứng dụng bị preempt hoặc khó schedule.
5. **Pod Security và RBAC:** hạn chế quyền host, API và khả năng người khác cập nhật image của DaemonSet.
6. **Lịch triển khai:** canary riêng rồi mở rộng theo nhóm node với điều kiện kiểm chứng rõ ràng.

Ví dụ, đặt `priorityClassName: system-node-critical` cho một agent ghi metrics thông thường có thể gây ảnh hưởng lớn hơn lỗi thiếu metrics ban đầu. Tương tự, đặt `nodeSelector: kubernetes.io/os=linux` chỉ tránh node Windows, **không tạo canary** nếu toàn bộ node sản xuất đều chạy Linux.

## 7. RollingUpdate, OnDelete và nguy cơ lỗi hàng loạt

Khi `spec.template` của DaemonSet thay đổi (image, env, resources, securityContext...), `updateStrategy.type: RollingUpdate` sẽ điều phối thay Pod theo ngân sách:

```yaml
updateStrategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 1
    maxSurge: 0
```

- `maxUnavailable` giới hạn số Pod DaemonSet có thể tạm không sẵn sàng do quá trình cập nhật trên các node đủ điều kiện.
- `maxSurge`, khi được phiên bản Kubernetes hỗ trợ, cho phép một số Pod mới được tạo thêm trong lúc Pod cũ còn tồn tại. Với agent thao tác host hoặc dùng cổng độc quyền, hai instance chồng lấn có thể không an toàn.
- Không đặt đồng thời `maxUnavailable` và `maxSurge` bằng 0.

Giới hạn `maxUnavailable: 1` làm rollout thận trọng hơn nhưng **không bảo đảm zero downtime**, đặc biệt nếu cluster chỉ có một node đủ điều kiện. Ngược lại, một tỷ lệ quá cao khiến nhiều node đồng thời mất collector, CNI hoặc thành phần lưu trữ.

Với `updateStrategy.type: OnDelete`, controller không tự thay Pod cũ ngay sau thay đổi Pod template; Pod cần được xóa có chủ đích để được tái tạo. Kiểu này cho phép kiểm soát lịch thay Pod, nhưng đòi quy trình vận hành chặt chẽ.

**Trình tự triển khai an toàn:** xác minh tài nguyên và permission → chạy canary trên một nhóm node nhỏ → xem logs/metrics/Pod readiness và sức khỏe node → mở rộng theo batch → xác nhận tình trạng workload ứng dụng → chuẩn bị và thử rollback ở lab. Rollback cũng tạo ra một lượt thay Pod mới và không tự phục hồi thay đổi dữ liệu/hạ tầng ngoài cluster.

## 8. Lab: DaemonSet không đặc quyền và theo dõi độ phủ node

**Mục tiêu:** chạy một Pod nhỏ trên mỗi node Linux đủ điều kiện của **cluster thử nghiệm**, in tên node qua Downward API, quan sát requests/limits, bảo mật và rollout. Lab **không tạo hostPath, không sử dụng `privileged`, không yêu cầu ClusterRole**.

### 8.1. Xác minh context và namespace

Chỉ thực hành trên kind, minikube hoặc cluster lab đã được phê duyệt. **`LAB_CONTEXT` là placeholder**: thay bằng tên context đã kiểm tra, không chạy nguyên chuỗi đó. Nếu namespace `ds-lab` đã tồn tại và có tài nguyên của người khác, chọn tên riêng rồi cập nhật thống nhất manifest/lệnh.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -l kubernetes.io/os=linux -o wide
kubectl --context LAB_CONTEXT get namespace ds-lab
```

Lệnh `get namespace` trả `NotFound` khi namespace chưa được tạo là bình thường. Nếu lab chỉ có node Windows hoặc không có node Linux được phép schedule, bạn cần môi trường thử nghiệm khác phù hợp thay vì vô hiệu hóa chính sách node đang có.

### 8.2. Manifest đầy đủ

Lưu nội dung dưới đây thành `daemonset-safe-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ds-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-footprint
  namespace: ds-lab
  labels:
    app: node-footprint
spec:
  minReadySeconds: 5
  revisionHistoryLimit: 5
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  selector:
    matchLabels:
      app: node-footprint
  template:
    metadata:
      labels:
        app: node-footprint
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 10
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        runAsGroup: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: watcher
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "node=$NODE_NAME pod=$POD_NAME rev=$LAB_REVISION"
                sleep 15
              done
          env:
            - name: LAB_REVISION
              value: "v1"
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 48Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

Lý do bảo mật:

- `automountServiceAccountToken: false` vì tiến trình chỉ cần tên node từ Downward API.
- `runAsNonRoot` và UID/GID 65534, `allowPrivilegeEscalation: false`, `capabilities.drop: ALL`, `seccompProfile: RuntimeDefault` giảm quyền tiến trình.
- `readOnlyRootFilesystem: true` phù hợp với container chỉ in stdout, không tạo file.
- Không có `hostNetwork`, `hostPID`, `hostPath`, `privileged` hay quyền API cluster-wide.
- Requests/limits nhỏ phục vụ lab, **không phải cấu hình sizing khuyến nghị cho agent production**.

Lab không khai báo probe vì vòng lặp chỉ in log, không có endpoint thể hiện sức khỏe nghiệp vụ. `Pod Ready` ở đây cho biết container chạy, **không chứng minh collector production đang thực hiện chức năng**.

### 8.3. Triển khai và quan sát Pod trên node

```bash
kubectl --context LAB_CONTEXT apply -f daemonset-safe-lab.yaml
kubectl --context LAB_CONTEXT -n ds-lab rollout status daemonset/node-footprint --timeout=120s
kubectl --context LAB_CONTEXT -n ds-lab get daemonset node-footprint -o wide
kubectl --context LAB_CONTEXT -n ds-lab get pods -l app=node-footprint -o wide
kubectl --context LAB_CONTEXT get nodes -l kubernetes.io/os=linux -o wide
```

Kỳ vọng: mỗi **node Linux đủ điều kiện** có một Pod lab, `DESIRED` và `READY` dần hội tụ. Một cluster đơn node thường chỉ có một Pod; cluster có control-plane taint hoặc các node thiếu tài nguyên có thể xuất hiện ít Pod hơn số node Linux được liệt kê. **Không vội thêm toleration để Pod chạy trên node mà tổ chức cố tình bảo vệ.**

```bash
kubectl --context LAB_CONTEXT -n ds-lab logs -l app=node-footprint --all-containers=true --prefix=true --tail=10
kubectl --context LAB_CONTEXT -n ds-lab describe daemonset node-footprint
kubectl --context LAB_CONTEXT -n ds-lab get events --sort-by=.metadata.creationTimestamp
```

Đối chiếu `node=<NODE>` từ log với cột `NODE` của `get pods -o wide`. Mỗi Pod lấy tên node thông qua Downward API; không cần tạo token hoặc cấp `list nodes` cho Pod.

### 8.4. Theo dõi mức dùng tài nguyên

```bash
kubectl --context LAB_CONTEXT -n ds-lab top pods
kubectl --context LAB_CONTEXT -n ds-lab get pods -l app=node-footprint -o yaml
```

`kubectl top` cần Metrics API/metrics-server. Nếu gặp `Metrics API not available`, đó là **thiếu nguồn số đo** chứ không chứng minh Pod có lỗi. Dùng `describe`/Events và nguồn metric sẵn có của môi trường lab; không cài agent cluster-wide khác chỉ vì bước tùy chọn.

Xem trường `spec.automountServiceAccountToken` và securityContext trên Pod để xác nhận manifest đã được áp dụng. Không mở shell để tìm token hoặc nội dung nhạy cảm.

### 8.5. Cập nhật Pod template và xem RollingUpdate

Trong namespace lab, thay một biến môi trường:

```bash
kubectl --context LAB_CONTEXT -n ds-lab set env daemonset/node-footprint LAB_REVISION=v2
kubectl --context LAB_CONTEXT -n ds-lab rollout status daemonset/node-footprint --timeout=120s
kubectl --context LAB_CONTEXT -n ds-lab get daemonset node-footprint -o wide
kubectl --context LAB_CONTEXT -n ds-lab get pods -l app=node-footprint -o wide
kubectl --context LAB_CONTEXT -n ds-lab logs -l app=node-footprint --all-containers=true --prefix=true --tail=10
```

Vì `LAB_REVISION` là một phần `spec.template`, thay đổi tạo revision mới và DaemonSet controller thay Pod theo RollingUpdate. Kỳ vọng log mới có `rev=v2`. Với một node, có thể có khoảng ngắn không có Pod của agent dù đã đặt `maxUnavailable: 1`.

Đọc lịch sử và (nếu muốn) thử rollback **chỉ trên lab**:

```bash
kubectl --context LAB_CONTEXT -n ds-lab rollout history daemonset/node-footprint
kubectl --context LAB_CONTEXT -n ds-lab rollout undo daemonset/node-footprint
kubectl --context LAB_CONTEXT -n ds-lab rollout status daemonset/node-footprint --timeout=120s
```

Rollback cũng thay Pod; trên DaemonSet CNI/CSI hoặc agent đặc quyền, phải dùng runbook riêng, theo dõi node-by-node và không giả định có thể quay lại dữ liệu/hạ tầng ngoài cluster.

### 8.6. Dọn namespace lab

Chỉ xóa namespace nếu **`ds-lab` do bạn tạo và không chứa tài nguyên của người khác**:

```bash
kubectl --context LAB_CONTEXT get namespace ds-lab
kubectl --context LAB_CONTEXT -n ds-lab get daemonsets,pods
kubectl --context LAB_CONTEXT delete namespace ds-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/ds-lab --timeout=120s
```

Nếu namespace dùng chung, chỉ xóa DaemonSet `node-footprint` và tài nguyên của lab. Lab không tạo volume host, PV hoặc cloud resource. Nếu namespace `Terminating` lâu, kiểm tra resource/finalizer trước khi can thiệp.

## 9. Runbook chẩn đoán DaemonSet lỗi hoặc ảnh hưởng nhiều node

**Ưu tiên lệnh chỉ đọc** và đối chiếu cùng một mốc thời gian khi điều tra:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n ds-lab get daemonset node-footprint -o yaml
kubectl --context LAB_CONTEXT -n ds-lab get pods -l app=node-footprint -o wide
kubectl --context LAB_CONTEXT -n ds-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT get nodes -o wide
```

| Triệu chứng | Khả năng thường gặp | Kiểm tra và cách xử lý |
| --- | --- | --- |
| `DESIRED` nhỏ hơn số node | Selector, affinity, taint hoặc OS/nhóm node khác nhau | Kiểm tra label, taint và phạm vi thật sự cần chạy |
| `DESIRED` đúng nhưng `CURRENT` thấp | Scheduling, quota, admission hoặc Pod chưa tạo được | `describe daemonset` và Events, node allocatable |
| Pod `Pending` với `FailedScheduling` | Requests vượt tài nguyên, affinity/taint xung đột | `describe pod`, requests, node pressure và taints |
| `ImagePullBackOff` trên nhiều node | Registry, image/tag hoặc pull credentials | Events Pod và cấu hình pull/image |
| `READY` thấp, `CrashLoopBackOff` | OOM, lỗi image/config, readiness hoặc quyền | `describe pod`, `logs --previous`, container state |
| Logging mất dữ liệu hoặc tăng độ trễ | CPU throttling, buffer quá nhỏ, mạng ra ngoài lỗi | Metrics, queue backlog, resource limits và agent logs |
| Node xuất hiện `MemoryPressure`/`DiskPressure` sau rollout | Agent ăn RAM/ephemeral storage hoặc ghi host | So sánh tài nguyên trước/sau, buffer, eviction và quota |
| Admission từ chối Pod | Pod Security hoặc policy không cho quyền host | Xem thông điệp lỗi; sửa theo chính sách, không tắt bảo vệ toàn cụm |
| Agent không đọc được log host | Mount path, permission, runtime layout khác nhau | Xác minh nhu cầu, đường dẫn chính xác và quyền read-only |
| Pod không chạy trên control-plane | Taint bảo vệ control-plane không được toleration | Đánh giá có thật sự cần agent trên node này không |
| `UP-TO-DATE` không hội tụ | Rollout bị chặn do Pod lỗi hoặc cập nhật không phù hợp | `rollout status`, Events, updateStrategy, Pod readiness |
| Network nhiều node bất thường sau sửa CNI DaemonSet | Bản cập nhật agent mạng tác động host | Dùng runbook CNI, cô lập mốc thay đổi và tránh xóa hàng loạt |

Để xem Pod cụ thể, thay `TEN_POD` và `TEN_CONTAINER`:

```bash
kubectl --context LAB_CONTEXT -n ds-lab describe pod TEN_POD
kubectl --context LAB_CONTEXT -n ds-lab logs pod/TEN_POD -c TEN_CONTAINER --tail=100
kubectl --context LAB_CONTEXT -n ds-lab logs pod/TEN_POD -c TEN_CONTAINER --previous --tail=100
```

`--previous` chỉ trả log phiên container trước nếu có; báo lỗi khi chưa restart là bình thường. Việc đọc log đòi `get pods/log`, xem Pod/DaemonSet/Node đòi `get/list` phù hợp. Nếu `Forbidden`, xác minh kubeconfig và RBAC, không cấp `cluster-admin` chỉ để xem log.

### Quy trình xử lý sự cố phạm vi cụm

1. Xác minh context, namespace, tên DaemonSet và **revision** mới nhất; xác định những node bắt đầu lỗi.
2. Đối chiếu `DESIRED`, `CURRENT`, `READY`, `UP-TO-DATE` và `MISSCHEDULED`.
3. So sánh Pod ở một node khỏe và một node lỗi: image, resources, securityContext, mount, node selectors, tolerations, logs và Events.
4. Kiểm tra tác động lan sang workload khác: Node Ready, memory/disk pressure, network, khả năng attach volume và độ trễ API.
5. Xác định có thể sửa config an toàn, rollback theo runbook hay cần dừng mở rộng rollout; với CNI/CSI **không xóa hàng loạt Pod lõi để thử**.
6. Xác nhận hồi phục qua cả trạng thái DaemonSet **và chức năng thật**: log/metrics về đủ, giao tiếp mạng và workload ứng dụng phục hồi.

## 10. Các tình huống vận hành thực tế

### A. Collector tốn RAM trên mọi node

Một logging agent chạy trên 120 node, mỗi Pod có buffer ngày càng lớn trong giờ cao điểm. Một số Pod bị OOM, một số node báo MemoryPressure. Chỉ tăng limit bộ nhớ có thể chuyển vấn đề sang workload khác; cần đo kích thước buffer, lưu lượng log, cơ chế backpressure, throughput và requests/limits. Triển khai thay đổi qua canary, kiểm chứng node bận nhất rồi mới mở rộng.

### B. Agent cần đọc `/var/log` nhưng được cấp privileged toàn phần

Nhu cầu thực là đọc vài đường dẫn log. Cần đánh giá mount `readOnly` đường dẫn hẹp, UID/GID và đường log của runtime hiện có, thay vì mount `/` hoặc dùng `privileged` mặc định. Mount chỉ đọc vẫn là quyền đọc dữ liệu có thể nhạy cảm; cần chính sách bảo mật log.

### C. CNI DaemonSet cập nhật sai

Một bản cập nhật làm networking giữa Pod lỗi trên nhiều node. Xóa đồng loạt Pod CNI có thể khiến mất đường phục hồi và làm sự cố lan rộng. Hãy theo dõi tình trạng node, thay đổi revision, logs/Events, áp dụng rollback theo runbook CNI từng nhóm node và xác nhận dataplane thực sự hồi phục.

### D. DaemonSet không chạy trên control-plane

Control-plane có taint bảo vệ nên agent chỉ chạy trên worker. Nếu mục tiêu giám sát cần dữ liệu trên control-plane, phải đánh giá thêm toleration và tài nguyên node cẩn thận. Không thêm wildcard toleration chỉ để làm cột `DESIRED` bằng toàn bộ số node.

### E. Agent không cần API nhưng có ClusterRoleBinding rộng

Nếu Pod chỉ cần tên node từ Downward API, hãy tắt automount token, loại bỏ quyền API không cần thiết và review người được phép sửa image. Khi cần đọc API, chỉ cấp resource/verb bắt buộc và audit thay đổi RBAC.

## 11. Checklist triển khai và câu hỏi tự kiểm tra

### Checklist trước rollout diện rộng

| Câu hỏi | Cần xác minh |
| --- | --- |
| DaemonSet chạy trên những node nào? | Node selector, affinity, taints và tolerations đúng phạm vi |
| Đã tính tài nguyên tổng chưa? | Requests theo số node, dung lượng trên node nhỏ nhất và headroom |
| Agent cần quyền host nào? | `privileged`, host namespaces, hostPath/hostPort, capabilities đều có lý do |
| Có thật sự cần truy cập Kubernetes API? | ServiceAccount riêng, token nếu cần, RBAC tối thiểu |
| Pod Security Admission có chấp nhận? | Chính sách namespace phù hợp, không vô hiệu hóa bảo vệ cluster |
| Rollout có canary không? | Nhóm node nhỏ và tiêu chí quan sát rõ ràng |
| Ngân sách cập nhật phù hợp chưa? | `maxUnavailable`/`maxSurge` và tác động nếu node tạm mất agent |
| Có kế hoạch khôi phục không? | Revision, rollback, logs/metrics và runbook cho tác vụ node |
| Đã kiểm tra khả năng phục vụ thực chưa? | Không chỉ `READY` mà còn log/metrics/networking/storage |

### Câu hỏi

1. **Vì sao không đặt `replicas: 5` trên DaemonSet?** Vì DaemonSet quản lý độ phủ theo số node đủ điều kiện; không có `spec.replicas` như Deployment.
2. **100 node, mỗi Pod request 100m CPU: tổng requests bao nhiêu?** Khoảng 10 CPU cho DaemonSet trên 100 node, chưa tính thành phần khác.
3. **`nodeSelector` chỉ Linux có tạo canary nhỏ không?** Không nếu hầu hết node là Linux. Cần chọn một nhóm node có nhãn canary rõ ràng.
4. **Toleration `operator: Exists` có nên dùng mặc định?** Không. Nó có thể mở phạm vi đến các node cần bảo vệ; chỉ dung thứ taint cần thiết.
5. **`privileged: false` có nghĩa Pod không thể truy cập nhiều namespace qua API?** Không. Quyền API do ServiceAccount/RBAC quyết định riêng.
6. **`hostPath` read-only có bảo đảm an toàn dữ liệu không?** Không. Vẫn có rủi ro đọc log/credential hoặc dữ liệu nhạy cảm.
7. **Pod bị OOM trên nhiều node, nên cấp `system-node-critical` để tránh restart?** Không. Phải xử lý memory usage/limits, OOM và rủi ro ảnh hưởng workload khác.
8. **Vì sao DaemonSet mới không Ready trên control-plane có thể là đúng?** Node có taint/label/affinity không cho agent chạy; cần xác nhận phạm vi thiết kế.
9. **`maxUnavailable: 1` có bảo đảm không mất agent trên cluster một node không?** Không. Vẫn có thể tạm thiếu Pod trong update.
10. **Rollback DaemonSet CNI có tự bảo đảm khôi phục networking không?** Không. Cần theo dõi thực tế các node/dataplane theo runbook hạ tầng.

### Ghi nhớ

- **Tác động DaemonSet nhân theo số node**: CPU, RAM, đĩa, quyền host và cả lỗi rollout.
- **Requests/limits, node selection, toleration và priority phải được thiết kế cùng nhau**, không chỉnh tùy tiện chỉ để Pod chạy.
- **Quyền host, quyền container và quyền Kubernetes API là ba lớp khác nhau**; cấp tối thiểu và audit cả ba.
- **Không phải mọi DaemonSet đều cần privileged**. Lab đã dùng non-root, drop capabilities, seccomp, read-only filesystem và không token API.
- **Thay đổi DaemonSet là thay đổi trên nhiều node**; hãy canary, giới hạn rollout và có phương án khôi phục.
- **Quan sát trạng thái mong muốn và chức năng thực tế**: `DESIRED/READY/UPDATED` chỉ là bước đầu; cần biết agent có thực sự phục vụ logging, networking hoặc storage hay không.

Một DaemonSet được vận hành tốt không chỉ có mặt trên node cần thiết, mà còn **dùng tài nguyên dự đoán được, có phạm vi quyền nhỏ nhất và không làm rủi ro lan rộng ngoài mức có thể kiểm soát**.
