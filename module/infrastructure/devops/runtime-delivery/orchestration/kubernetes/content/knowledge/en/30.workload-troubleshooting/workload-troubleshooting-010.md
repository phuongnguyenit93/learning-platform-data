# Sử dụng exec và ephemeral debug container với quyền cùng điều kiện hỗ trợ

Một Pod có thể đang chạy nhưng ứng dụng không trả lời request; hoặc Pod liên tục `CrashLoopBackOff`, image không có shell, thiếu `curl`, `ps` và `nslookup`. Khi đó, người vận hành cần một cách quan sát từ bên trong môi trường Pod mà vẫn hiểu rõ **quyền truy cập**, **điều kiện kỹ thuật** và **rủi ro tác động tới workload**. Kubernetes cung cấp hai cơ chế thường gặp: `kubectl exec` để chạy lệnh trong container đã có, và `kubectl debug` để thêm **ephemeral debug container** vào Pod đang tồn tại.

Bài thuộc chương **Chẩn đoán workload** của module Kubernetes. Kiến thức này nối từ Pod, Deployment, Service và networking đến RBAC, chính sách bảo mật, trạng thái mong muốn và quy trình xử lý sự cố an toàn. Đích đến không chỉ là “vào được shell”, mà là **chọn đúng công cụ, thu bằng chứng đủ để giải thích lỗi, và không vô tình thay đổi môi trường sản xuất**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `kubectl exec`, ephemeral debug container, `kubectl debug --copy-to` và các bước quan sát không cần truy cập shell.
2. Chạy lệnh vào **đúng container** trong một Pod nhiều container, hiểu vai trò của `-c`, `-it` và dấu `--`.
3. Thêm ephemeral container khi image ứng dụng là distroless hoặc thiếu công cụ chẩn đoán.
4. Xác minh những điều kiện hỗ trợ: phiên bản Kubernetes, Pod đã được gán Node, container runtime, image debug, quyền RBAC và Pod Security.
5. Phân tích tác động của `--target`, PID namespace, network namespace, security context và việc ephemeral container không thể xóa riêng khỏi Pod.
6. Thực hiện quy trình kiểm tra, xác minh và kết thúc phiên debug có kiểm soát.

## 2. Bốn lựa chọn chẩn đoán và phạm vi tác động

| Cách làm | Khi nên dùng | Điều kiện chính | Tác động |
|---|---|---|---|
| `kubectl get/describe/logs/events` | Bắt đầu với mọi sự cố; đặc biệt khi container chưa chạy hoặc đang crash | Quyền đọc Pod, event/log tương ứng | Đọc trạng thái và log; không cần khởi tạo tiến trình debug |
| `kubectl exec` | Container đang chạy, có sẵn lệnh muốn thực hiện | Kết nối exec tới container đang chạy, quyền `pods/exec` | Chạy **tiến trình mới bên trong container hiện hữu**; không sửa Pod spec, nhưng lệnh có thể thay đổi trạng thái ứng dụng |
| `kubectl debug` thêm **ephemeral container** | Image distroless/thiếu shell hoặc cần bộ công cụ độc lập trong cùng Pod | API/subresource và runtime hỗ trợ, Pod được gán Node, quyền `pods/ephemeralcontainers`, admission cho phép | Thêm container chẩn đoán vào **Pod hiện hữu**; không thay image của app nhưng làm thay đổi Pod spec qua subresource |
| `kubectl debug --copy-to` | Cần sửa command, image hoặc môi trường để tái hiện lỗi, đặc biệt khi app crash liên tục | Quyền tạo Pod mới, chính sách scheduling/admission, tài nguyên cluster | Tạo **Pod bản sao riêng** với cấu hình debug; cần cảnh giác tác dụng phụ của bản sao |

**Không có “shell” không đồng nghĩa Pod lỗi.** Image tối giản có thể chủ ý không chứa `/bin/sh`. `kubectl exec` vẫn chạy được một binary **có sẵn trong container** nếu runtime và Pod cho phép; chỉ việc chạy `sh` mới thất bại khi binary shell không tồn tại.

### Luồng chọn công cụ

```mermaid
flowchart TD
    A["Phát hiện sự cố workload"] --> B["get / describe / logs / events"]
    B --> C{"Pod đã được gán Node?"}
    C -->|"Chưa"| D["Điều tra scheduler, requests,<br/>affinity, taint, PVC"]
    C -->|"Rồi"| E{"Container ứng dụng đang chạy?"}
    E -->|"Có"| F{"Có sẵn lệnh chẩn đoán?"}
    F -->|"Có"| G["kubectl exec -c ... -- command"]
    F -->|"Không"| H["kubectl debug Pod<br/>thêm ephemeral container"]
    E -->|"Không hoặc crash lặp"| I["describe, logs --previous, events"]
    I --> J{"Cần thay command/image<br/>để tái hiện?"}
    J -->|"Có"| K["kubectl debug --copy-to<br/>trong môi trường được phép"]
    J -->|"Không"| L["Tiếp tục phân tích bằng chứng<br/>và hạ tầng liên quan"]
    H --> M["Kiểm tra RBAC, Pod Security,<br/>runtime, image registry, target"]
    G --> N["Thu bằng chứng và xác minh"]
    M --> N
    K --> N
```

Nếu Pod đang `Pending` do chưa có `.spec.nodeName`, **không thể dùng exec hoặc một ephemeral container để giải quyết scheduling**: chưa có Node/kubelet nào thực thi phiên debug. Hãy đọc `PodScheduled`, `FailedScheduling` và các ràng buộc Node/PVC trước.

## 3. Bắt đầu bằng các bước quan sát ít tác động

Các ví dụ dưới đây dùng namespace `demo`, Pod `<pod-name>` và container `app` làm ký hiệu. Thay tên bằng tài nguyên thực tế, kiểm tra context cluster và quyền vận hành trước khi thực thi.

```bash
# Xác định đang thao tác với cluster nào.
kubectl config current-context

# Xem Pod, Node, tên container, trạng thái và các event liên quan.
kubectl get pods -n demo -o wide
kubectl describe pod <pod-name> -n demo
kubectl get pod <pod-name> -n demo -o yaml
kubectl get events -n demo --sort-by=.lastTimestamp

# Log ứng dụng, kể cả phiên container đã dừng nếu còn tồn tại.
kubectl logs -n demo pod/<pod-name> -c app --tail=100
kubectl logs -n demo pod/<pod-name> -c app --previous --tail=100
```

Lệnh `--previous` chỉ có kết quả khi kubelet còn giữ log của một instance container trước đó. Với Pod nhiều container, `-c app` tránh xem nhầm log của sidecar. Bất kỳ lệnh nào thu thập log, event và cấu hình cần được xử lý theo chính sách dữ liệu nội bộ: những nguồn này có thể chứa thông tin nhạy cảm.

Trong Pod YAML, chú ý:

- `spec.nodeName`, `status.phase`, `status.conditions`: xác định Pod đã được schedule và kubelet có đang xử lý.
- `spec.containers[].name`: tên container để truyền đúng `-c` hoặc `--target`.
- `status.containerStatuses`: `state`, `lastState`, `ready`, `restartCount`.
- `spec.shareProcessNamespace`, `spec.securityContext`, `spec.serviceAccountName`: điều kiện nhìn thấy tiến trình và ranh giới quyền.
- `spec.ephemeralContainers` và `status.ephemeralContainerStatuses`: debug container đã được thêm và trạng thái chạy của nó.

Thông thường, chẩn đoán một lỗi image pull, mount volume hoặc admission có thể kết thúc ngay ở `describe`, logs hay Events. Không cần thêm một container mới khi bằng chứng đã đủ.

## 4. Sử dụng `kubectl exec` chính xác

### 4.1. Exec thực chất làm gì?

`kubectl exec` gửi yêu cầu tới **subresource `pods/exec`** qua Kubernetes API. API Server và kubelet phối hợp mở phiên thực thi lệnh trong một container đã có, chuyển luồng input/output và terminal nếu người dùng yêu cầu. Lệnh được chạy **trong môi trường container đó** với filesystem, user, security context và các namespace áp dụng cho container.

Lệnh mới có thể đọc file, gọi HTTP nội bộ hoặc kiểm tra tiến trình; nó cũng có thể sửa file, giết tiến trình, gây tải CPU/RAM hoặc gửi request có tác dụng thật. Việc `kubectl exec` **không thay đổi Pod spec** không có nghĩa nó hoàn toàn không có tác động.

### 4.2. Cú pháp

```bash
# Chạy lệnh đơn: chỉ thành công nếu binary tồn tại trong container.
kubectl exec -n demo pod/<pod-name> -c app -- cat /etc/resolv.conf

# Mở shell tương tác nếu image chứa shell đó.
kubectl exec -n demo -it pod/<pod-name> -c app -- /bin/sh

# Chạy lệnh không tương tác để tránh phụ thuộc terminal.
kubectl exec -n demo pod/<pod-name> -c app -- /app/healthcheck
```

- `-n demo` chọn namespace.
- `pod/<pod-name>` chọn Pod cụ thể; đặc biệt hữu ích khi Deployment có nhiều replica hoặc đang rollout.
- `-c app` chỉ định container. Nếu bỏ `-c`, kubectl chọn theo quy tắc mặc định/annotation, có thể không đúng container cần kiểm tra.
- `--` tách option của **kubectl** khỏi lệnh/đối số chạy **trong container**.
- `-i` giữ stdin, `-t` cấp TTY; `-it` hữu ích cho shell nhưng có thể ảnh hưởng output của lệnh cần parse hoặc môi trường không có terminal.

Nhiều image chỉ có `sh`, không có `bash`; image distroless có thể không có cả hai. Nếu nhận `exec: "sh": executable file not found`, đừng suy luận rằng API hoặc RBAC hỏng. Hãy xác minh binary thực sự hiện diện; nếu cần công cụ ngoài image, chuyển sang ephemeral container.

### 4.3. Một chuỗi chẩn đoán có mục đích

Giả sử ứng dụng báo không gọi được Service nội bộ:

```bash
# Nếu app image có những binary này:
kubectl exec -n demo pod/<pod-name> -c app -- cat /etc/resolv.conf
kubectl exec -n demo pod/<pod-name> -c app -- cat /etc/hosts
kubectl exec -n demo pod/<pod-name> -c app -- /app/healthcheck
```

Trong container có shell và công cụ mạng, có thể kiểm tra DNS, port và HTTP theo nhu cầu. Nhưng nếu `nslookup` hoặc `curl` vắng mặt, đó là **thiếu công cụ trong image**, chưa phải bằng chứng DNS/network bị lỗi. Một ephemeral container dùng image debug có thể thực hiện các phép đo bổ sung.

## 5. Ephemeral container là gì và khác container ứng dụng ra sao?

**Ephemeral container** là container đặc biệt được thêm vào **một Pod đã tồn tại** để chẩn đoán. Tính năng này ổn định từ **Kubernetes v1.25**. Thông thường dùng `kubectl debug` thay vì tự thao tác API, vì việc thêm container phải đi qua **subresource `pods/ephemeralcontainers`**, không được sửa trực tiếp `spec.containers` hay `kubectl edit pod`.

So với container ứng dụng thông thường:

| Đặc điểm | Container trong `spec.containers` | Ephemeral container trong `spec.ephemeralContainers` |
|---|---|---|
Mục đích | Chạy workload của Pod | Phục vụ phiên debug được người vận hành chủ động khởi tạo |
Thời điểm khai báo | Khi tạo Pod/template | Thêm sau qua `pods/ephemeralcontainers` |
Tự động restart | Theo chính sách và controller/kubelet áp dụng | **Không tự động restart** khi kết thúc |
Khai báo `ports`, probes, `resources` | Có, theo schema và admission | **Không được phép** với ephemeral container |
Được scheduling và bảo đảm resource riêng | Được tính khi Pod được schedule theo các cơ chế tương ứng | Không có bảo đảm scheduling/resource riêng; dùng tài nguyên của Pod/Node đang có |
Sửa hoặc xóa riêng sau khi thêm | Nhiều trường Pod cũng bị giới hạn, thường thay Pod qua controller | **Không thể sửa hay loại bỏ riêng** ephemeral container sau khi đã thêm |
Hỗ trợ static Pod | Container thông thường có thể thuộc static Pod | **Không hỗ trợ** ephemeral container trên static Pod |

Ephemeral container không dành để chạy tác vụ nền dài hạn, sidecar cố định, cron job hay thu thập telemetry thường trực. Tài nguyên nó tiêu thụ vẫn có thể ảnh hưởng container ứng dụng và thậm chí góp phần gây eviction/OOM. Dùng các lệnh kiểm tra ngắn, nhẹ, có mục tiêu; tránh chạy stress test hoặc thu thập vô hạn trong Pod đang phục vụ người dùng.

### Hình dung vị trí của debug container

```mermaid
flowchart TB
    User["Người vận hành: kubectl"] --> APIServer["Kubernetes API Server"]
    APIServer -->|"pods/exec"| Kubelet["Kubelet trên Node"]
    APIServer -->|"pods/ephemeralcontainers"| Kubelet
    subgraph Pod["Pod hiện hữu"]
      direction LR
      App["Container ứng dụng<br/>image tối giản"] 
      Sidecar["Sidecar (nếu có)"]
      Debug["Ephemeral debug container<br/>image có công cụ"]
      Net["Network namespace Pod<br/>cùng IP và localhost"]
      App --- Net
      Sidecar --- Net
      Debug --- Net
    end
    Kubelet --> App
    Kubelet --> Debug
    Debug -.->|"--target, nếu runtime hỗ trợ"| App
```

Các container trong cùng Pod chia sẻ **network namespace**, nên debug container thường có thể thử kết nối đến cổng `localhost` của ứng dụng. Tuy nhiên, filesystem của chúng không tự động giống nhau; mỗi container có image/root filesystem riêng và mount có thể khác nhau. **PID namespace** cũng không mặc định được chia sẻ: nhìn thấy tiến trình của app qua `ps` phụ thuộc `shareProcessNamespace` hoặc cơ chế target container của runtime.

## 6. Điều kiện hỗ trợ trước khi dùng ephemeral debug

### 6.1. Cluster, kubectl và runtime

Kiểm tra phiên bản client/server:

```bash
kubectl version
kubectl get pod <pod-name> -n demo -o wide
```

Phải kiểm tra đồng thời những điều kiện sau:

1. **Kubernetes API** hỗ trợ ephemeral containers (tính năng ổn định từ v1.25; cluster cũ có thể cần điều kiện riêng).
2. **Client kubectl** có `kubectl debug` và các flag dùng trong ví dụ; cú pháp, profile mặc định và khả năng `--profile` phụ thuộc phiên bản client.
3. Pod là **Pod thông thường đã được gán Node**; static Pod không hỗ trợ cơ chế này. Pod chưa được schedule không có kubelet để thực thi debug container.
4. **Container runtime** hỗ trợ tạo ephemeral container; khả năng dùng `--target` để xem tiến trình container khác còn phụ thuộc runtime và cấu hình PID namespace.
5. **Image debug** được phép kéo từ registry, tương thích kiến trúc CPU/OS Node, có binary cần dùng và thỏa chính sách image signing/admission của tổ chức.
6. **RBAC và admission** cho phép thêm debug container; Pod Security và policy riêng có thể chặn cấu hình security context.
7. Kết nối giữa `kubectl`, API Server, kubelet và đường streaming/attach hoạt động bình thường.

Nếu một điều kiện không đạt, hãy xem lỗi trả về để chẩn đoán. Đừng mặc định mọi lỗi của `kubectl debug` đều do thiếu RBAC.

### 6.2. Quyền RBAC: hai API khác nhau

`kubectl exec` và ephemeral debug container sử dụng **subresource khác nhau**, do đó quyền cũng tách biệt:

| Hành động | Resource/subresource | Verb RBAC thường cần |
|---|---|---|
Đọc thông tin Pod | `pods` | `get` (và `list` nếu cần liệt kê) |
Đọc log | `pods/log` | `get` |
Chạy `kubectl exec` | `pods/exec` | `create` |
Thêm ephemeral container qua `kubectl debug` | `pods/ephemeralcontainers` | `patch`, và thường cấp thêm `update` tùy client/API |
Tương tác/attach vào container debug | `pods/attach` | `create` khi dùng luồng attach |
Tạo Pod bản sao bằng `kubectl debug --copy-to` | `pods` | `create` (cùng những quyền đọc/attach liên quan) |

Lưu ý quan trọng: có quyền `patch pods` **không** đồng nghĩa có quyền `patch pods/ephemeralcontainers`; quyền `create pods/exec` cũng **không** tự cấp quyền thêm ephemeral container. Quyền thêm ephemeral container không nằm trong các quyền mặc định phổ biến `edit`/`admin` dưới dạng mặc nhiên; quản trị viên cần cấp rõ ràng theo chính sách cluster.

Tự kiểm tra quyền của danh tính hiện tại:

```bash
kubectl auth can-i get pods -n demo
kubectl auth can-i get pods/log -n demo
kubectl auth can-i create pods/exec -n demo
kubectl auth can-i patch pods/ephemeralcontainers -n demo
kubectl auth can-i update pods/ephemeralcontainers -n demo
kubectl auth can-i create pods/attach -n demo
```

`yes` cho biết lớp authorization hiện tại cho phép thao tác được kiểm tra; **không bảo đảm** image, runtime, admission và streaming đều hoạt động. `no` cần được giải quyết bằng Role/RoleBinding phù hợp bởi người có trách nhiệm. Không tự cấp cluster-admin để chữa một lỗi debug.

Ví dụ **Role chỉ trong namespace `demo`** dành cho nhóm vận hành được cho phép (minh họa quyền, chưa có RoleBinding gán cho danh tính nào):

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-debugger
  namespace: demo
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/exec", "pods/attach"]
    verbs: ["create"]
  - apiGroups: [""]
    resources: ["pods/ephemeralcontainers"]
    verbs: ["patch", "update"]
```

Đây là **tập quyền nhiều khả năng debug** để giải thích từng subresource; khi triển khai thực tế, chỉ giữ quyền đáp ứng nhu cầu, chỉ bind cho danh tính được duyệt và đánh giá thời hạn truy cập. Đừng tưởng `resourceNames` có thể dễ dàng giới hạn mọi yêu cầu dạng `create`: RBAC giới hạn theo tên tài nguyên có ngoại lệ với hành động tạo mới, cần thiết kế phân quyền theo namespace, nhóm người dùng và policy cụ thể.

### 6.3. Pod Security và security context

Ephemeral container cũng chịu **Pod Security Admission** và những admission webhook/policy áp dụng cho Pod. Namespace dùng mức `baseline` hoặc `restricted` có thể từ chối image/debug profile mặc định nếu security context vi phạm tiêu chuẩn.

```bash
kubectl get namespace demo --show-labels
kubectl get namespace demo -o yaml
```

Ở kubectl phiên bản hỗ trợ profile, bạn có thể dùng:

```bash
# Chọn profile tương thích chính sách, nếu kubectl và image hỗ trợ.
kubectl debug -n demo -it pod/<pod-name> \
  --image=<approved-debug-image> \
  --target=app \
  --profile=restricted \
  -- sh
```

`--profile=restricted` điều chỉnh một số trường security context để phù hợp tiêu chuẩn tương ứng, **không đảm bảo** mọi image sẽ chạy: image khởi động với UID root, không có binary shell, hoặc thiếu cấu hình phi root vẫn có thể bị từ chối/không chạy. Profile `baseline` tương tự chỉ phù hợp mức policy tương ứng. Hãy kiểm tra `kubectl debug --help` vì profile và giá trị mặc định có thể khác nhau giữa các phiên bản.

Không sử dụng profile cấp quyền mạnh như `sysadmin` hay `netadmin` để “thử cho chạy được” khi chưa có nhu cầu, phê duyệt và kiểm soát an toàn cụ thể. Quyền exec hoặc debug là quyền nhạy cảm: tiến trình chạy trong Pod có thể tiếp cận mạng nội bộ, volume mount, dữ liệu ứng dụng và đôi khi cả token của service account tùy cấu hình.

## 7. Thêm ephemeral debug container từng bước

Giả sử Pod có container ứng dụng tên `app`, image không có `sh` hoặc công cụ mạng. Đầu tiên kiểm tra tên và trạng thái:

```bash
kubectl get pod <pod-name> -n demo -o yaml
kubectl describe pod <pod-name> -n demo
kubectl auth can-i patch pods/ephemeralcontainers -n demo
```

Thêm debug container có bộ công cụ BusyBox (chỉ khi image được phép trong môi trường hiện tại):

```bash
kubectl debug -n demo -it pod/<pod-name> \
  --image=busybox:1.36 \
  --container=diag-001 \
  --target=app \
  -- sh
```

Ý nghĩa từng thành phần:

- `--image=busybox:1.36`: image mới phục vụ debug; không đổi image của `app`.
- `--container=diag-001`: tên ephemeral container; phải duy nhất trong Pod, không dùng lại sau khi thêm.
- `--target=app`: đề nghị debug container dùng PID namespace phù hợp để nhìn thấy process của container mục tiêu, **nếu runtime hỗ trợ**. Không phải tên Deployment hoặc tên Service.
- `-it`: giữ phiên tương tác và TTY.
- `-- sh`: chạy shell có sẵn trong **image debug**.

Trong shell debug có thể thử:

```sh
# Xem network namespace và DNS mà Pod đang dùng.
cat /etc/resolv.conf
ip addr

# Kiểm tra phân giải tên nếu binary có trong image.
nslookup kubernetes.default.svc.cluster.local

# Nếu app nghe HTTP trên port 8080, thử từ cùng network namespace Pod.
wget -S -O - http://127.0.0.1:8080/health

# Kiểm tra process visibility, nếu PID namespace cho phép.
ps
```

Các lệnh trên **phụ thuộc binary thực tế của image** (ví dụ BusyBox có thể có bộ applet khác nhau theo bản build). Với Pod có service mesh, proxy, policy mạng hoặc ứng dụng dùng certificate/client config riêng, phép thử từ debug image không thể chứng minh mọi hành vi của container ứng dụng sẽ giống hệt: hai container có thể khác environment variables, CA trust store, user và mount.

Nếu không nhìn thấy process của `app`, vẫn có thể điều tra DNS, port hoặc đường mạng vì các container trong Pod chia sẻ network namespace. Việc không thấy PID **không đủ để kết luận app không chạy**; xem runtime có hỗ trợ targeted process namespace hay không.

### Xác minh debug container đã thêm

```bash
kubectl get pod <pod-name> -n demo -o yaml
kubectl describe pod <pod-name> -n demo

# Có thể đọc log của container debug nếu nó ghi ra stdout/stderr.
kubectl logs -n demo pod/<pod-name> -c diag-001
```

Trong YAML, `spec.ephemeralContainers` giữ thông tin container chẩn đoán, còn `status.ephemeralContainerStatuses` chứa trạng thái nếu kubelet đã khởi tạo. **Thoát shell không xóa đối tượng ephemeral container khỏi Pod.** Kể cả khi tiến trình debug kết thúc, không thể sửa/xóa riêng ephemeral container hoặc khởi động lại nó theo cơ chế restart thông thường; cần dùng tên mới nếu thực sự cần thêm phiên debug khác.

## 8. `--target`, PID namespace và những giới hạn cần hiểu

Một Pod mặc định chia sẻ network namespace giữa các container nhưng **không nhất thiết chia sẻ process namespace**. Nếu Pod được tạo với `shareProcessNamespace: true`, các container có thể quan sát PID của nhau trong phạm vi Pod, tùy quyền và hệ điều hành. Tùy container runtime, `kubectl debug --target=app` có thể cho ephemeral container tham gia PID namespace của `app` mà không cần Pod đã khai báo sẵn `shareProcessNamespace: true`.

Phân biệt ba lớp:

| Lớp quan sát | Được chia sẻ/nhìn thấy khi nào? | Cần lưu ý |
|---|---|---|
Pod IP, network interface, port `localhost` | Các container bình thường trong cùng Pod dùng chung network namespace | Proxy/iptables/user, network policy và chính sách bảo mật vẫn có ảnh hưởng |
Process/PID của container `app` | Khi Pod chia sẻ PID namespace hoặc runtime hỗ trợ `--target` | `ps` không thấy app có thể là giới hạn namespace/runtime, không phải app mất |
Filesystem và mount của app | Chỉ khi có mount chung hoặc cơ chế quan sát đặc biệt với quyền thích hợp | Debug image có root filesystem riêng; không mặc định thấy file của app |

Truy cập `/proc` hay quan sát process sâu hơn có thể bị chặn bởi UID, Linux capabilities, seccomp, AppArmor/SELinux hoặc chính sách tổ chức, dù PID namespace đã được chia sẻ. Không cấp thêm quyền đặc biệt chỉ để vượt rào nếu bằng chứng khác đã đủ giải quyết sự cố.

Trong một số bản kubectl, dòng thông báo tương tự “If you don't see processes ... runtime doesn't support this feature” là lời nhắc về giới hạn targeted PID namespace. Nó không mặc nhiên báo lần thêm ephemeral container thất bại.

## 9. Khi container crash: log cũ, ephemeral hay bản sao?

Với `CrashLoopBackOff`, container có thể dừng trước khi `kubectl exec` kịp chạy. Bắt đầu bằng:

```bash
kubectl describe pod <pod-name> -n demo
kubectl logs -n demo pod/<pod-name> -c app --previous --tail=200
kubectl get pod <pod-name> -n demo -o yaml
```

Nếu Pod vẫn đã được gán Node, ephemeral container có thể giúp kiểm tra tài nguyên/đường mạng của Pod, nhưng nó **không thay thế binary, command hoặc config khởi động của container app đã crash**. Khi cần chạy lại image app bằng lệnh chẩn đoán, có thể dùng `kubectl debug --copy-to` để tạo Pod mới.

Ví dụ **chỉ trên Pod thử nghiệm**, với image app có sẵn `sh`:

```bash
kubectl debug -n demo -it pod/<pod-name> \
  --copy-to=app-debug-copy \
  --container=app \
  -- sh
```

Lệnh này tạo bản sao và thay command của container tên `app` trong bản sao; **không sửa trực tiếp Pod gốc**. Nếu image gốc không có shell, cần một phương án bản sao dùng image debug hoặc thay image/command phù hợp, thay vì cố chạy `sh` trong distroless image. Tùy yêu cầu, `--copy-to` cũng có thể phối hợp `--image` để thêm container chẩn đoán, `--share-processes` để chia sẻ PID hoặc `--set-image` để thay image container trong Pod bản sao; đọc `kubectl debug --help` đúng phiên bản trước khi dùng.

**Bản sao có thể tạo ra tác dụng phụ thật:** ứng dụng có thể kết nối database, lấy job từ queue, ghi dữ liệu hoặc đăng ký với hệ thống ngoài. Cần kiểm tra label, Service selector, service account, credential, volume và cấu hình kết nối trước khi tạo. Với StatefulSet, đặc biệt cẩn thận với PVC và identity của Pod; tránh cho bản sao cùng ghi lên volume hoặc dữ liệu sản xuất.

Không dùng `--replace` một cách tùy tiện: một số phiên bản `kubectl debug` hỗ trợ xóa Pod gốc khi dùng `--copy-to`, đây không phải hành vi mong muốn khi chỉ đang điều tra.

## 10. Phòng lab: từ exec đến ephemeral debug container

Lab này dùng namespace và Pod **mới dành riêng cho thực hành**, không yêu cầu thay đổi workload thực tế. Cần cluster có quyền tạo namespace/Pod, quyền debug tương ứng, image registry truy cập được và chính sách cho phép. Nếu không có quyền tạo namespace, sử dụng namespace lab đã được cấp và chỉ xóa tài nguyên bạn tạo.

### Bước 1 — tạo Pod ứng dụng thử nghiệm

```bash
kubectl create namespace debug-lab
kubectl run web-debug-demo -n debug-lab \
  --image=nginx:1.27 \
  --restart=Never

kubectl get pod web-debug-demo -n debug-lab -o wide
kubectl describe pod web-debug-demo -n debug-lab
```

Chỉ tiếp tục khi container đã ở trạng thái `Running`. Container nginx ở lab có shell/binary nên có thể dùng exec:

```bash
# Bản nginx phổ biến có nginx binary và file cấu hình tương ứng.
kubectl exec -n debug-lab pod/web-debug-demo -- nginx -t
kubectl exec -n debug-lab -it pod/web-debug-demo -- /bin/sh
```

Trong shell, có thể đọc `/etc/nginx/nginx.conf` và thoát bằng `exit`. Không thay file config vì mục tiêu là quan sát. Nếu muốn có bằng chứng mà không dùng shell, `nginx -t` kiểm tra cú pháp config là ví dụ cho việc exec một binary sẵn có.

### Bước 2 — thêm ephemeral container

```bash
kubectl auth can-i patch pods/ephemeralcontainers -n debug-lab
kubectl auth can-i create pods/attach -n debug-lab

kubectl debug -n debug-lab -it pod/web-debug-demo \
  --image=busybox:1.36 \
  --container=diag-lab-001 \
  --target=web-debug-demo \
  -- sh
```

`kubectl run` thường đặt tên container theo tên Pod, nhưng **xác minh từ Pod YAML trước khi truyền `--target`**, nhất là khi manifest có nhiều container. Trong môi trường áp dụng Pod Security `restricted`, cần thay image/profile cho phù hợp như đã trình bày ở mục 6.

Trong shell BusyBox:

```sh
cat /etc/resolv.conf
wget -qO- http://127.0.0.1:80/
ps
exit
```

Nếu `wget` trả nội dung HTML mặc định của nginx, đã xác nhận đường HTTP từ một container khác **trong cùng network namespace Pod** đến cổng 80. `ps` có thể thấy hoặc không thấy tiến trình nginx tùy runtime/PID namespace; hãy đối chiếu với status/log của app.

### Bước 3 — đọc lại và dọn dẹp

```bash
kubectl get pod web-debug-demo -n debug-lab -o yaml
kubectl logs -n debug-lab pod/web-debug-demo -c diag-lab-001

# Xóa toàn bộ lab nếu namespace do bạn tạo riêng và không có tài nguyên khác.
kubectl delete namespace debug-lab
```

Khi vừa thoát shell, `diag-lab-001` vẫn xuất hiện trong `spec.ephemeralContainers` cho tới khi Pod bị xóa. Đừng xóa namespace có trước đó hoặc chứa tài nguyên của người khác. Trong hệ thống sử dụng GitOps/Helm/Deployment, không xóa Pod sản xuất chỉ nhằm “dọn” dấu vết debug nếu sẽ gây gián đoạn.

## 11. Các lỗi thường gặp và phép kiểm tra đầu tiên

| Hiện tượng | Khả năng thường gặp | Điều cần làm |
|---|---|---|
 `Forbidden` khi `kubectl exec` | Thiếu `create` trên `pods/exec` hoặc policy tổ chức chặn | `kubectl auth can-i create pods/exec -n ...`; xin quyền phù hợp |
 `Forbidden` khi thêm ephemeral container | Thiếu `patch/update` trên `pods/ephemeralcontainers` | Kiểm tra đúng subresource và RBAC; không đánh đồng với `patch pods` |
 `Forbidden` khi attach dù đã thêm ephemeral container | Thiếu `create` trên `pods/attach` hoặc đường streaming bị chặn | Đọc trạng thái container, kiểm tra quyền attach và kết nối |
 `exec: "sh": executable file not found` | Image app không chứa shell | Exec binary sẵn có hoặc dùng image debug riêng |
 `container not found` / `container is not running` | Sai `-c`, container chưa chạy hoặc crash quá nhanh | Kiểm tra `status.containerStatuses`, `describe`, `logs --previous` |
 Pod `Pending` không có `nodeName` | Chưa được scheduling | Điều tra `FailedScheduling`, Node capacity, affinity, taint, PVC; chưa dùng exec |
 Thêm ephemeral thất bại do security policy | Pod Security `baseline/restricted` hoặc webhook từ chối image/securityContext | Chọn profile/image thỏa policy; không tùy tiện tăng capability/privileged |
 `ImagePullBackOff` của debug container | Registry không truy cập được, tag sai, thiếu pull secret hoặc image bị policy từ chối | Xem Event của Pod; chọn image được phép và đúng kiến trúc |
 Debug container chạy nhưng `ps` không thấy app | PID namespace không chia sẻ hoặc runtime không hỗ trợ `--target` | Kiểm tra `shareProcessNamespace`, runtime, trạng thái app; vẫn có thể kiểm tra network |
 `kubectl exec`/attach không mở được streaming | API Server–kubelet, proxy, gateway hoặc phiên kết nối bị lỗi | Đọc thông báo lỗi, kiểm tra đường mạng, chứng chỉ và dịch vụ điều khiển |
 Container debug đã `Terminated`, muốn dùng lại cùng tên | Ephemeral container không restart và không thể xóa/sửa | Dùng container tên mới nếu thực sự cần; hạn chế lặp phiên |
 Chẩn đoán từ debug image OK nhưng app vẫn lỗi HTTPS | Debug image khác CA, env, proxy, IAM/token, user hoặc ứng dụng | Kiểm tra khác biệt giữa môi trường app và debug; không kết luận mạng tốt hoàn toàn |

Nếu error nhắc đến container không được phép dùng `privileged` hoặc không thỏa `runAsNonRoot`, đó là **vấn đề policy/runtime security**, không được suy ra là Kubernetes không hỗ trợ ephemeral containers.

## 12. An toàn, quyền tối thiểu và khả năng truy vết

### 12.1. Một phiên debug có thể truy cập nhiều hơn người dùng nghĩ

Người có quyền exec vào container có thể đọc file và gọi network bằng danh tính runtime của container, bao gồm những tài nguyên ứng dụng được cấp. Người có quyền thêm ephemeral container có thể bổ sung image, tiến trình và security context vào Pod đang chạy trong giới hạn policy. Do vậy, phân quyền debug cần xét **mức nhạy cảm của namespace và workload**, không chỉ vai trò “đọc hệ thống”.

Các biện pháp thực tế:

1. **Ưu tiên read-only evidence:** `get`, `describe`, `logs`, `events` trước khi mở shell.
2. **Quyền theo nhu cầu:** cấp `pods/exec`, `pods/attach` hoặc `pods/ephemeralcontainers` đúng nhóm vận hành, namespace và thời hạn. Không tự mở toàn cluster.
3. **Image được phê duyệt:** dùng registry tin cậy, image phiên bản cố định, bộ công cụ phù hợp chính sách. Cân nhắc image non-root khi namespace bị enforce `restricted`.
4. **Lệnh ít tác động:** không chỉnh config trực tiếp, `kill` tiến trình, xóa dữ liệu, thay firewall/network hay chạy benchmark nặng khi chỉ cần đo/quan sát.
5. **Không lộ bí mật:** tránh xuất toàn bộ environment, token hoặc nội dung volume mật vào terminal, log, ticket và ảnh chụp màn hình.
6. **Theo dõi tài nguyên:** debug container tiêu thụ CPU/RAM/disk từ Node/Pod hiện tại; dừng các tác vụ tốn tài nguyên khi ảnh hưởng SLO.
7. **Audit có giới hạn:** Kubernetes audit có thể ghi nhận yêu cầu API như `pods/exec` hoặc `pods/ephemeralcontainers`; **không mặc nhiên lưu mọi lệnh tương tác đã gõ trong shell**. Tổ chức cần quy trình ghi nhận mục tiêu, thời gian, người thực hiện và kết quả phù hợp.

### 12.2. Kết thúc đúng cách

- `kubectl exec`: `exit` để đóng shell; không có container mới trong Pod spec để xóa.
- Ephemeral container: `exit` kết thúc tiến trình debug nhưng bản ghi còn lại trong Pod; chỉ bản thân Pod bị thay thế/xóa theo vòng đời workload mới khiến nó không còn. Không thao tác restart/rollout ứng dụng sản xuất chỉ để xóa ephemeral container khi không có lý do vận hành.
- `kubectl debug --copy-to`: quản lý Pod bản sao như một tài nguyên riêng, kiểm tra không còn phụ thuộc rồi xóa **đúng Pod debug** theo quyền và quy trình của môi trường; không nhầm sang Pod gốc.

## 13. Runbook mẫu khi ứng dụng không truy cập được Service

Giả sử ứng dụng `api` trong namespace `demo` báo timeout gọi `inventory.demo.svc.cluster.local:8080`. Pod vẫn `Running` và `Ready`, nhưng image là distroless.

**Bước 1 — xác minh ảnh hưởng và tài nguyên đích.**

```bash
kubectl get pod -n demo -o wide
kubectl describe pod <api-pod-name> -n demo
kubectl get svc inventory -n demo
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=inventory
```

Nếu Service không có endpoint ready, ưu tiên kiểm tra selector, readiness và Pod của `inventory`; chạy curl từ app không giải quyết nguyên nhân ở lớp backend. Nếu endpoint hợp lệ, tiếp tục khoanh vùng DNS, network policy và ứng dụng.

**Bước 2 — chọn cơ chế chẩn đoán.** Nếu image `api` có sẵn healthcheck hoặc binary phù hợp, sử dụng `exec` trước. Nếu image không có shell hoặc công cụ mạng, kiểm tra quyền/Pod Security rồi thêm ephemeral container với image đã được phê duyệt:

```bash
kubectl auth can-i patch pods/ephemeralcontainers -n demo

kubectl debug -n demo -it pod/<api-pod-name> \
  --image=<approved-debug-image> \
  --container=network-diag-001 \
  --target=api \
  -- sh
```

**Bước 3 — chia nhỏ phép đo.** Trong debug container, lần lượt kiểm tra DNS của Service, khả năng kết nối tới cổng 8080 và phản hồi ứng dụng. Nếu DNS phân giải nhưng không kết nối được, đọc NetworkPolicy, endpoint, kube-proxy/CNI và log của Service đích. Nếu kết nối được từ debug image nhưng ứng dụng vẫn timeout, so sánh proxy/CA, địa chỉ thực ứng dụng gọi, timeout và cấu hình app; đừng khẳng định không có lỗi mạng chỉ từ một lần `wget` thành công.

**Bước 4 — xác minh sau thay đổi.** Dùng request thật hoặc metric lỗi/độ trễ của Service, trạng thái Pod và logs để xác nhận sự cố kết thúc. Đóng phiên, ghi lại bằng chứng, lý do và thay đổi cấu hình đã thực hiện qua quy trình triển khai quản lý trạng thái mong muốn.

## 14. Tự kiểm tra

**Câu 1.** Pod `Running`, image distroless không có `/bin/sh`, nhưng bạn có `create pods/exec`. `kubectl exec ... -- sh` thất bại. Có thể kết luận quyền RBAC thiếu không?  
**Đáp án:** Không. Lỗi có thể do thiếu binary shell trong image. Dùng binary sẵn có hoặc ephemeral debug container với image chứa công cụ, nếu đủ quyền và điều kiện hỗ trợ.

**Câu 2.** `kubectl auth can-i patch pods -n demo` trả `yes`, nhưng `kubectl debug` báo `Forbidden` với `pods/ephemeralcontainers`. Vì sao?  
**Đáp án:** `pods` và `pods/ephemeralcontainers` là hai resource/subresource RBAC riêng. Cần quyền `patch` (và thường `update`) trên `pods/ephemeralcontainers` được cấp có chủ đích.

**Câu 3.** Thêm ephemeral container thành công, nhưng `ps` chỉ thấy tiến trình shell debug. Container ứng dụng vẫn `Running`. Điều này chứng minh gì?  
**Đáp án:** Chưa chứng minh app hỏng. Có thể PID namespace chưa chia sẻ hoặc runtime không hỗ trợ target container. Kiểm tra trạng thái app và điều kiện namespace trước.

**Câu 4.** Pod `Pending`, chưa có `nodeName`. Có thể dùng ephemeral container để kiểm tra network namespace Pod trên Node không?  
**Đáp án:** Không. Pod chưa được gán Node để kubelet tạo container. Phải giải quyết scheduling trước.

**Câu 5.** Khi người vận hành thoát shell ephemeral container, có thể xóa riêng container đó khỏi Pod để “trả lại cấu hình cũ” không?  
**Đáp án:** Không. Ephemeral container đã được thêm không thể xóa hoặc sửa riêng, và không được tự động restart. Cần quản lý vòng đời Pod qua controller nếu có lý do chính đáng phải thay Pod.

**Câu 6.** Một SRE muốn tạo bản sao của Pod xử lý thanh toán để giữ shell mở, trong khi Pod gốc đang phục vụ traffic. Rủi ro chính là gì?  
**Đáp án:** Pod bản sao có thể chạy logic ứng dụng, kết nối dịch vụ ngoài, xử lý job hoặc ghi dữ liệu thật; cần cô lập và kiểm tra cấu hình, label, credentials, volume, network cùng các tác dụng phụ trước khi dùng `--copy-to`.

## 15. Ghi nhớ

- **`exec`** chạy lệnh trong container đang tồn tại; đòi hỏi binary cần chạy có mặt và quyền trên `pods/exec`.
- **Ephemeral debug container** bổ sung image/công cụ vào Pod hiện hữu qua `pods/ephemeralcontainers`; đòi hỏi RBAC, admission, runtime và registry phù hợp. Container này không có resource guarantee, không restart và không xóa riêng được.
- **`--target`** liên quan đến quan sát tiến trình qua PID namespace; **cùng Pod đã chia sẻ network namespace** nhưng không mặc định chia sẻ root filesystem.
- **`--copy-to`** tạo Pod mới để tái hiện với command/image khác; cân nhắc ảnh hưởng tới Service, dữ liệu và các hệ thống bên ngoài.
- Trong mọi trường hợp, **trạng thái Pod, Events, log và tác động lên Service** dẫn dắt quyết định. Quyền tối thiểu, image được phê duyệt và phép đo ngắn giúp chẩn đoán hiệu quả mà vẫn giữ an toàn vận hành.

### Tham khảo chính thức

- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/)
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)
- [Kubernetes — kubectl debug reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_debug/)
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
