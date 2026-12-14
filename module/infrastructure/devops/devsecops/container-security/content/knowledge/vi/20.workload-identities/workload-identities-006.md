# Quyền exec, attach, logs và truy cập dữ liệu nhạy cảm

> **Chương:** Danh tính workload  
> **Bài học:** Quyền exec, attach, logs và truy cập dữ liệu nhạy cảm  
> **Phạm vi:** `DEVSECOPS_CONTAINER_SECURITY` — bảo vệ container xuyên suốt chuỗi build, quét lỗ hổng/SBOM, registry, quản lý secrets, chính sách Pod/Kubernetes, giới hạn đặc quyền Linux, giám sát runtime và ứng phó sự cố. Bài này tập trung vào **quyền tương tác với một container đang chạy**, sự khác biệt giữa danh tính người vận hành và danh tính workload, và vì sao quyền tưởng như “chỉ debug” có thể trở thành quyền truy cập dữ liệu nhạy cảm.

## 1. Tình huống mở đầu: không có quyền đọc Secret nhưng vẫn đọc được Secret?

Dịch vụ `payments-api` chạy trong Pod với một credential từ Kubernetes Secret được mount dưới `/var/run/credentials/token`. Một kỹ sư hỗ trợ không có quyền `get secrets`, nhưng được cấp quyền chạy lệnh `kubectl exec` vào Pod để xử lý sự cố. Nếu lệnh chạy trong container được phép đọc credential, kỹ sư đó có thể đọc hoặc sao chép dữ liệu **qua filesystem của Pod**, không cần gọi Kubernetes Secret API.

Một trường hợp khác: user không được `exec` nhưng được `kubectl logs`. Ứng dụng vô tình log header `Authorization: Bearer ...`. Quyền đọc logs lúc đó trở thành đường tiếp cận token dù RBAC không có quyền đọc Secret object.

Tương tự, `attach` kết nối tới luồng stdin/stdout/stderr của process đã chạy. Nó không tự tạo lệnh mới như `exec`, nhưng với một process tương tác có thể đưa input hoặc quan sát dữ liệu đầu ra nhạy cảm. Đối với một container có shell/debug REPL, quyền attach có thể rất mạnh.

**Nguyên tắc cốt lõi:** RBAC cấm `get secrets` chỉ ngăn **một đường** đọc Secret qua API. Nó không đảm bảo người có quyền `exec`, `attach`, `logs`, `port-forward`, `ephemeralcontainers`, hoặc quyền truy cập kubelet/node/runtime không thể tiếp cận dữ liệu nằm trong workload.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt `kubectl exec`, `kubectl attach`, `kubectl logs` và các subresources Kubernetes tương ứng.
2. Hiểu các cặp **resource/subresource + verb** trong RBAC, ví dụ `pods/exec` + `create` và `pods/log` + `get`.
3. Phân biệt danh tính người gọi API, ServiceAccount của Pod, node/kubelet identity và danh tính ứng dụng với external services.
4. Giải thích các đường lộ Secret qua file mount, env, stdout/stderr, debug sessions, port-forward, sidecar và node.
5. Thiết kế Role/RoleBinding cho log reader và nhân sự vận hành phiên tương tác theo nguyên tắc tối thiểu.
6. Thực hành kiểm tra quyền được phép/bị từ chối bằng `kubectl auth can-i` và, khi được phép impersonate, thử trực tiếp bằng `kubectl`.
7. So sánh Docker daemon API với Kubernetes RBAC và quan sát Docker logs/exec mà không in credential.
8. Xây runbook audit, quản lý phiên hỗ trợ khẩn cấp, vòng đời log, giám sát quyền và xử lý sự cố bí mật bị lộ.

**Điều kiện:** biết Kubernetes Pod, namespace, ServiceAccount và lệnh `kubectl`; có Docker Linux nếu làm lab Docker. Tất cả bài thực hành dùng **cluster/daemon lab** và **Secret giả**, không sử dụng credential thật.

## 2. Năm loại danh tính thường bị nhầm

| Danh tính | Ai sở hữu? | Thao tác được kiểm soát ở đâu? | Rủi ro nếu cấp sai |
| --- | --- | --- | --- |
| **User/operator/CI identity** | Người dùng OIDC, client certificate hoặc CI principal | Kubernetes API authentication + authorization | Được `exec`/`logs` rộng; thao tác workload ngoài nhiệm vụ |
| **Pod ServiceAccount** | Pod có SA được chỉ định, token được mount nếu cấu hình | API server RBAC/authorizers khi workload gọi Kubernetes API | Workload bị RCE dùng token để đọc/sửa resources |
| **Kubelet/node identity** | Kubelet trên node | Node authorizer, NodeRestriction và cấu hình Kubelet API | Node bị chiếm có phạm vi dữ liệu rộng với Pods trên node |
| **Application/workload identity** | Ứng dụng/proxy dùng OIDC/STS/mTLS/SPIFFE | Provider bên ngoài, mesh hoặc app-level authorization | Credential dùng để gọi database/cloud API bị lộ từ Pod |
| **Docker daemon / host principal** | Người hoặc process được quyền tới Docker/CRI socket | Quyền host/socket, daemon policy nếu có | Có thể điều khiển container/node ngoài Kubernetes RBAC |

**Ví dụ:** Kỹ sư dùng tài khoản OIDC để chạy `kubectl exec`; lệnh bên trong container chạy với UID/GID và filesystem permissions của process được thực thi trong container, **không tự mang danh tính Kubernetes của người kỹ sư vào ứng dụng**. Nếu trong Pod có ServiceAccount token, process đó có thể truy cập token tùy quyền file. Do đó cần đánh giá **cả hai lớp quyền**.

Tương tự, một ServiceAccount được gán vào Pod không có quyền `get secrets` vẫn có thể đọc nội dung một Secret volume được PodSpec tham chiếu nếu file permissions cho phép. API-level authorization và in-container file access là hai cơ chế riêng.

## 3. Luồng kỹ thuật: vì sao quyền debug tiếp cận workload?

```mermaid
flowchart LR
  U["Operator / CI identity"] -->|"kubectl HTTPS"| A["kube-apiserver"]
  A --> R["AuthN + RBAC / authorizer"]
  R -->|"exec, attach, logs"| K["kubelet / node path"]
  K --> C["CRI / container runtime"]
  C --> P["Process trong container"]
  P --> S["Mounted Secrets / env / memory / stdout"]
  K --> L["Container logs trên node"]
  L -->|"pods/log"| A
  I["Pod ServiceAccount token"] -. "API access của workload" .-> P
```

Đây là sơ đồ trách nhiệm, không phải mô tả chính xác mọi HTTP proxy hop hoặc giao thức streaming của từng phiên bản. Các luồng exec/attach/logs đi qua Kubernetes API và đường node/kubelet/runtime tương ứng; cách thiết lập kết nối như WebSocket, SPDY chuyển tiếp hoặc CRI có thể thay đổi theo phiên bản.

### 3.1. Bốn ranh giới kiểm soát cần phân biệt

1. **API server:** danh tính user nào được gọi subresource và verb nào? RBAC/admission/audit có hiệu lực không?
2. **Kubelet/runtime:** luồng streaming/exec/logs được chuyển tới container nào; node endpoint, runtime socket và chứng chỉ có được bảo vệ không?
3. **Container filesystem/process:** tiến trình được tạo trong container có quyền đọc file, env, socket và kết nối tới mạng nào?
4. **Ứng dụng và hệ thống ngoài:** credential lấy được có scope nào, TTL bao lâu, có thể dùng từ mạng khác hay không, có bị monitor/revoke không?

Một RBAC policy ở lớp thứ nhất **không thay** quyền file, network isolation hoặc thiết kế credential ở ba lớp còn lại.

## 4. `kubectl exec`: tạo một process trong container đang chạy

Cú pháp điển hình:

```bash
kubectl -n shop exec pod/orders-api-abc123 -c app -- id

kubectl -n shop exec -it pod/orders-api-abc123 -c app -- /bin/sh
```

Dấu `--` phân cách tùy chọn của `kubectl` và command trong container. `-i` chuyển stdin, `-t` yêu cầu pseudo-TTY. Không phải image nào cũng có `/bin/sh`, `bash` hoặc `tar`; distroless image có thể cố ý không chứa các công cụ này.

**Khác biệt quan trọng:**

- `exec` yêu cầu runtime tạo một **process mới trong container hiện có**; không phải tạo Pod mới.
- Quyền filesystem, Linux capabilities, user/group và các hạn chế runtime mà process mới chịu phụ thuộc cấu hình container/runtime; **exec không mặc định cấp root chỉ vì người gọi API là cluster-admin**.
- Nhưng một process non-root vẫn có thể đọc Secret file mà app non-root vốn đọc được, gọi API bên ngoài bằng network access được cấp, đọc config nhạy cảm hoặc thực thi lệnh thay đổi state trong quyền của nó.
- Không cho rằng `readOnlyRootFilesystem: true` hoặc `allowPrivilegeEscalation: false` chặn `exec`. Các cơ chế đó hạn chế hành vi process, không phải quyền operator được yêu cầu Kubernetes thực hiện session.
- Ngay cả khi image không có shell, sự thiếu shell **không phải một ranh giới bảo mật đủ**: có thể có binary khác, debug mechanism hoặc đường truy cập node/runtime.

### 4.1. Quyền RBAC liên quan

Trong nhiều trường hợp, yêu cầu kết nối `exec` được ủy quyền qua subresource `pods/exec` và HTTP action ánh xạ thành RBAC verb `create`:

```bash
kubectl auth can-i create pods/exec -n shop
```

**Lưu ý về phiên bản/giao thức:** một số client và đường kết nối streaming có thể dùng HTTP GET/WebSocket thay vì POST, dẫn đến yêu cầu kiểm tra `get` cho `pods/exec`. Không khẳng định chỉ một verb luôn đủ cho mọi cluster/client. Kiểm tra các yêu cầu thực tế trong audit hoặc dùng `kubectl auth can-i get pods/exec` khi đang chẩn đoán; **không cấp cả `get/create` trên diện rộng chỉ để “thử cho chạy”**.

Một số lệnh `kubectl exec` còn cần quyền `get pods` để lấy metadata/xác định container. Cấp đúng quyền cho use case và test bằng **client/version thực tế**.

### 4.2. Quyền exec nguy hiểm trong những tình huống nào?

- Process có thể đọc private keys, database credentials, projected ServiceAccount token hoặc các file được mount.
- Process có thể thực hiện request tới metadata/API endpoint hoặc service nội bộ mà NetworkPolicy cho phép.
- Process có thể đọc/thay đổi dữ liệu từ PVC/volume nếu filesystem permissions và mount flags cho phép.
- Process có thể tác động ứng dụng qua local Unix sockets, administrative ports hoặc thư mục runtime.
- Với workload được cấp `privileged`, hostPath nhạy cảm hoặc runtime socket, tác động có thể vượt khỏi Pod.

**Giảm rủi ro:** không cấp exec như quyền hỗ trợ mặc định; ưu tiên metrics/logs đã redacted, lệnh chẩn đoán đọc-only ở app endpoint, rồi mới dùng phiên tương tác qua cơ chế break-glass có kiểm toán và thời hạn.

## 5. `kubectl attach`: kết nối vào luồng I/O của process có sẵn

Ví dụ:

```bash
kubectl -n shop attach pod/worker-abc123 \
  -c worker --stdin=false --tty=false
```

Khác với `exec`, `attach` không tự chọn và chạy một command mới; nó gắn vào stdin/stdout/stderr của **tiến trình chính đang chạy** trong container theo khả năng runtime. Nếu tiến trình nhận lệnh từ stdin hoặc đang chạy một REPL tương tác, quyền attach có thể tác động trạng thái. Nếu tiến trình ghi thông tin nhạy cảm ra stdout/stderr, attach có thể quan sát các luồng đó.

### 5.1. Không đánh giá thấp quyền attach

| Đặc điểm | exec | attach |
| --- | --- | --- |
| Tạo process mới? | Có | Không |
| Chỉ định command chạy? | Có | Không, gắn vào process đã tồn tại |
| Có thể đọc luồng stdout/stderr? | Luồng của command mới | Luồng của process hiện hữu |
| Có thể gửi stdin? | Có nếu mở stdin | Có nếu được phép/đường attach hỗ trợ |
| Có thể dẫn đến lộ Secret? | Có qua filesystem/env/sockets/command output | Có qua stdout/stderr hoặc tương tác process |
| RBAC thường gặp | `pods/exec` + `create` | `pods/attach` + `create` |

Tương tự exec, cơ chế kết nối có thể phụ thuộc phiên bản/protocol và yêu cầu `get` trên subresource trong một số trường hợp; xem thực tế thay vì giả định. Khi kiểm thử thủ công, attach có thể giữ một luồng đang chạy; **Ctrl+C** để thoát phiên thử một cách phù hợp. Tránh gửi tín hiệu làm dừng ứng dụng do tùy chọn `--sig-proxy`/TTY hoặc cách terminal chuyển tín hiệu.

### 5.2. Attach không phải kubectl logs

`logs` truy xuất các bản ghi được container runtime/kubelet cung cấp, thường là dữ liệu đã phát ra trước đó và/hoặc được follow. `attach` tham gia luồng I/O của process; một user được cấp `attach` không cần được cấp `pods/log`, và ngược lại. Đừng gom hai quyền thành “chỉ xem output”.

## 6. `kubectl logs`: quyền đọc dữ liệu nhạy cảm trong stdout/stderr

Ví dụ:

```bash
kubectl -n shop logs pod/orders-api-abc123 \
  -c app --tail=50 --since=10m

kubectl -n shop logs pod/orders-api-abc123 \
  -c app --previous --tail=50

kubectl -n shop logs pod/orders-api-abc123 \
  -c app --follow
```

Lệnh `--previous` tìm logs của instance container trước đó **nếu còn được kubelet/runtime giữ**; không cam kết logs còn qua mọi lần thay Pod, node replacement hoặc log rotation. `--follow` theo luồng bản ghi mới, không phải quyền ít nhạy cảm hơn chỉ đọc lịch sử.

### 6.1. RBAC cho log

Đối với subresource `pods/log`, quyền thường cần là:

```bash
kubectl auth can-i get pods/log -n shop
```

Đây là quyền **độc lập** với `get pods`, `get secrets` và `create pods/exec`. Một role cho xem log có thể không cho exec/attach. Một số client cần thêm `get pods` để xác định Pod/container, nhưng không phải cấp `list pods` hoặc `get secrets` trên cả namespace nếu chỉ xem log của Pod được phê duyệt.

### 6.2. Vì sao logs có thể chứa Secrets?

Ứng dụng/agent có thể vô tình ghi:

- HTTP `Authorization` header, cookie/session ID, API key, OAuth bearer token.
- Dữ liệu định danh người dùng (PII), mã OTP hoặc nội dung request/response nhạy cảm.
- Connection strings và password trong stack trace, crash report, exception context.
- Giá trị env/config khi ứng dụng khởi động ở debug mode.
- Private-key snippets hoặc metadata certificate nhạy cảm trong lỗi TLS.
- Query parameters chứa token hoặc đường dẫn tới bucket/credential nội bộ.

Ngay cả một người chỉ có quyền `get pods/log` cũng có thể thấy các giá trị trên nếu chúng đã bị log. **Phòng ngừa phải bắt đầu tại nơi sinh log**, không chỉ cấm exec.

### 6.3. Log source khác nhau, quyền cần kiểm tra khác nhau

| Nguồn | Đường truy cập | Cần bảo vệ |
| --- | --- | --- |
| Pod logs qua API | `kubectl logs`, `pods/log` | RBAC, API audit, thời gian lưu |
| Log file trên node | Kubelet/CRI-managed logs, host filesystem | Node permissions, kubelet API, host audit |
| Log collector/agent | DaemonSet/sidecar đọc logs | Quyền host volumes và collector credentials |
| Log aggregator/SIEM | Dashboard/API riêng, ví dụ Elastic/Cloud logging | RBAC/SSO **của hệ thống logging**, không chỉ Kubernetes RBAC |
| Application audit trail | Database/object storage/telemetry backend | Identity, retention, mã hóa và integrity |

Một người không có `get pods/log` qua Kubernetes API vẫn có thể đọc log ở **log platform bên ngoài** nếu tài khoản ở platform đó được cấp quyền. Hai hệ thống phải cùng được quản trị.

## 7. So sánh những Kubernetes subresources nhạy cảm

| API resource/subresource | Mục đích | Verb RBAC thường dùng | Đường rủi ro |
| --- | --- | --- | --- |
| `pods` | Đọc hoặc tạo PodSpec | `get/list/watch/create/update/patch` | PodSpec, workload creation, tham chiếu Secrets |
| `pods/log` | Đọc stdout/stderr container | `get` | Lộ dữ liệu nếu ứng dụng/agent log secret |
| `pods/exec` | Chạy command trong container | `create`; một số đường `get` | Đọc file, SA token, gọi nội bộ, sửa state |
| `pods/attach` | Gắn stdin/stdout/stderr của process chính | `create`; một số đường `get` | Xem output, tương tác process |
| `pods/portforward` | Forward local connection tới Pod port | `create`; có biến thể `get` | Tiếp cận admin/metrics/debug port nội bộ |
| `pods/ephemeralcontainers` | Thêm ephemeral debug container | `update/patch` tùy client/operation | Đưa công cụ debug vào Pod, mở rộng surface |
| `pods/eviction` | Yêu cầu eviction qua API | `create` | Ảnh hưởng availability |
| `secrets` | Đọc/sửa Kubernetes Secret object | `get/list/watch/create/update/patch` | Lộ/thay đổi credentials |
| `serviceaccounts/token` | Yêu cầu token cho SA qua TokenRequest API | `create` với quyền được phép | Cấp token impersonation/workload API access |
| `rolebindings`, `clusterrolebindings` | Gắn vai trò cho principal | `create/update/patch` và quy tắc anti-escalation | Mở rộng quyền API |

Các verb trong bảng là **cách dùng phổ biến**, không phải chứng nhận tất cả client dùng cùng HTTP verb trên mọi phiên bản Kubernetes. Đối với một command streaming, audit request thực tế và `kubectl auth can-i` trong môi trường đích là nguồn xác minh cuối cùng.

### 7.1. `kubectl cp` không phải đường không cần exec

`kubectl cp` thường sử dụng `exec` và công cụ `tar` trong container để sao chép file. Ví dụ (không chạy trên Secret):

```bash
kubectl -n shop cp \
  pod/orders-api-abc123:/var/log/app/health.txt \
  ./health.txt -c app
```

Nếu RBAC cấm exec, thao tác copy kiểu này thường cũng thất bại. Không cấp quyền exec chỉ để người dùng sao chép log nếu có thể lấy thông tin an toàn qua `kubectl logs`, endpoint ứng dụng, artifact store hoặc observability platform đã redacted.

### 7.2. `kubectl debug` và ephemeral containers

Thêm debug container vào Pod đang chạy có cơ chế authorization và Pod security riêng; thường yêu cầu `update/patch pods/ephemeralcontainers`. Không mặc định rằng cấm `pods/exec` sẽ chặn mọi hình thức debug.

Debug container có thể có visibility tới các namespace/process theo chế độ và PodSpec; **không tự động được mount mọi Secret** của container đích. Tuy vậy, nếu được điều khiển process hoặc chia sẻ tài nguyên, nó vẫn là đường mạnh để quan sát và ảnh hưởng workload. Cần policy cho ephemeral containers, và tránh chạy debug privileged hoặc host-level debug ngoài runbook.

### 7.3. `kubectl port-forward` không đọc file nhưng có thể chạm data nhạy cảm

Port forwarding có thể cho phép user gọi HTTP/gRPC endpoint vốn chỉ phục vụ trong cluster, ví dụ `127.0.0.1:9090` hoặc admin/debug API không yêu cầu authentication mạnh. Quyền `pods/portforward` cần được review tương tự quyền truy cập mạng đặc biệt. NetworkPolicy hoặc Service exposure không nhất thiết chặn đường API-server-mediated forwarding theo cách bạn dự kiến.

**Không coi “service chỉ bind localhost trong Pod” là bảo vệ đủ** nếu người có quyền port-forward hoặc exec có thể gọi nó.

## 8. RBAC: tách quyền xem log và điều khiển phiên

Một Role cho người xem logs có thể chỉ cần `get pods` và `get pods/log` đối với Pod được phê duyệt. Một Role khác cho người trực phiên có thể cần `create pods/exec` hoặc `create pods/attach` trong một namespace cụ thể, nhưng phải được cấp theo quy trình có kiểm toán.

### 8.1. Mẫu Role log-reader giới hạn theo tên Pod

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: demo-log-reader
  namespace: identity-access-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    resourceNames: ["stream-demo"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/log"]
    resourceNames: ["stream-demo"]
    verbs: ["get"]
```

`resourceNames` giúp giới hạn `get` theo Pod name, nhưng Pod names của Deployment thường đổi khi rollout. Vì vậy nếu dùng resourceNames, cần automation phù hợp để cập nhật bindings/approvals, hoặc cung cấp log qua hệ thống tập trung có policy theo app/team. Role có `get pods/log` **không** đồng nghĩa có quyền `pods/exec`.

### 8.2. Mẫu Role session-operator trong namespace lab

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: demo-session-operator
  namespace: identity-access-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    resourceNames: ["stream-demo"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/exec", "pods/attach"]
    verbs: ["create"]
```

**Không khẳng định role này giới hạn exec/attach vào duy nhất Pod `stream-demo`.** Rules `create pods/exec` và `create pods/attach` ở đây không có `resourceNames` nên có phạm vi namespace. Với yêu cầu hạn chế một Pod hay một tập workload rất hẹp, cần thêm cơ chế authorization/policy phù hợp hoặc một dịch vụ session broker; đừng dựa vào việc `get pods` chỉ cho một tên như một lớp deny đối với subresource.

Với `create`, không nên coi `resourceNames` là giải pháp bảo đảm kiểm soát tên cho mọi loại create request. Đối với những subresources có tên đích trong URL, behavior còn phụ thuộc API/authorizer và client; kiểm tra thực tế và dùng policy/broker khi yêu cầu ràng buộc nghiêm.

### 8.3. Danh tính break-glass không phải ServiceAccount của ứng dụng

Người vận hành nên dùng tài khoản cá nhân/SSO với MFA, quyền cấp tạm và lưu lý do. Không phát hành kubeconfig cluster-admin chung để “debug nhanh”; không trao SA token của ứng dụng cho engineer. Dùng namespace-limited, time-bound access và audit.

## 9. Secret, env, mounts và quy tắc không in dữ liệu trong phiên chẩn đoán

### 9.1. Những nguồn dữ liệu nhạy cảm bên trong Pod

| Nguồn | Có thể bị đọc qua exec? | Nguy cơ |
| --- | --- | --- |
| Secret volume file | Có, nếu UID/GID/mount permission cho phép | Sao chép token/private key |
| Env vars từ Secret | Có thể qua process environment/command debug trong phạm vi quyền | Password, connection string bị xuất |
| Projected ServiceAccount token | Có nếu mount và process được phép đọc | Gọi Kubernetes API trong quyền SA |
| CSI/Vault agent file | Có nếu mount và quyền file cho phép | Credential external provider |
| In-memory secrets | Có thể trong các điều kiện quyền/debug khác nhau | Key/token trong memory, crash dump |
| App local admin socket | Có thể kết nối nếu socket permission cho phép | Điều khiển workload, trích xuất dữ liệu |
| PVC/stateful storage | Có nếu volume được mount và filesystem cho phép | Đọc/sửa dữ liệu nghiệp vụ |
| Log files/stdout/stderr | Qua exec nếu có file/luồng; qua logs/attach theo quyền riêng | PII, API keys hoặc nội dung request |

**Lệnh tránh trong production hỗ trợ sự cố:** `env`, `printenv`, `cat /var/run/secrets/...`, `set -x`, `ps eww` hoặc các lệnh debug dump toàn bộ memory/config nếu chúng có thể in token. Ngay cả khi terminal được bảo vệ, các chuỗi đó có thể xuất hiện ở recording, shell history, audit request URI hoặc incident ticket.

### 9.2. Cách xác minh mà không in giá trị

Ví dụ trong **Pod lab với Secret giả**:

```sh
test -r /run/training/demo-key &&
  echo "FILE_READABLE_NO_VALUE_PRINTED"

test -s /run/training/demo-key &&
  echo "NONEMPTY_FILE_NO_VALUE_PRINTED"
```

Kết quả cho biết **process có thể đọc Secret**, không tiết lộ nội dung. Trong production, chỉ kiểm tra quyền trên đường dẫn đã được phê duyệt; việc lộ đường dẫn/Secret name cũng có thể là metadata nhạy cảm cần hạn chế trong audit.

### 9.3. Tách quyền API và quyền đọc file

Một ServiceAccount không có `get secrets` vẫn có thể gắn vào Pod được phép mount Secret. Kubelet lấy dữ liệu theo PodSpec và node authorization; Pod process đọc file tùy quyền OS. Người có quyền exec có thể tận dụng đường này. Vì vậy `get secrets: no` **không** chứng minh exec an toàn, và Pod Security Restricted **không** phải ACL theo tên Secret được phép mount.

## 10. Vì sao Docker exec/logs khác Kubernetes exec/logs?

Docker Engine không dùng Kubernetes Role/RoleBinding để quyết định mỗi `docker exec` hay `docker logs`. Người có quyền truy cập Docker daemon socket/API thường có quyền điều khiển rộng với containers trên daemon, trừ khi có authorization plugin/proxy/cơ chế sandbox riêng.

| Docker | Kubernetes tương ứng | Khác biệt an toàn |
| --- | --- | --- |
| `docker exec CONTAINER CMD` | `kubectl exec POD -- CMD` | Docker auth chủ yếu theo daemon; Kubernetes có API RBAC subresource |
| `docker attach CONTAINER` | `kubectl attach POD` | Cả hai gắn streams; auth boundary khác nhau |
| `docker logs CONTAINER` | `kubectl logs POD` | Docker daemon access vs Kubernetes `pods/log` get |
| Docker socket | Kubelet/CRI/node endpoint | Mount socket có thể mở quyền node, không bị bảo vệ bởi RBAC của Pod |
| `docker cp` | `kubectl cp` | Kubernetes copy thường cần exec/tar |
| Docker `--user`, `--cap-drop` | Kubernetes `securityContext` | Quyền process khác quyền điều khiển daemon/API |

**Đặc biệt:** mount `/var/run/docker.sock:ro` không làm Docker API trở thành read-only. Unix socket vẫn có thể gửi request nếu process được phép kết nối. Không cấp socket Docker/CRI vào Pod/CI job chưa đáng tin chỉ để lấy logs hay build image.

## 11. Lab A — Docker: quan sát logs, exec và attach không in credential

**Mục tiêu:** chứng minh rằng Docker `logs` xem stdout, `exec` tạo command mới trong container, còn `attach` gắn vào process hiện hữu. Mọi dữ liệu mẫu trong lab là giả, không chứa token thực.

**Điều kiện:** Docker chạy Linux containers trên máy/VM **thử nghiệm**, quyền truy cập Docker daemon được người quản trị chấp thuận và có image `alpine:3.21`. Không dùng daemon đang phục vụ production hoặc chứa containers không thuộc quyền sở hữu lab.

### Bước 1 — Khởi động container non-root, rootfs chỉ đọc

```bash
docker run -d --rm \
  --name session-access-lab \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=8m,mode=1777 \
  alpine:3.21 sh -c '
    umask 077
    printf "FAKE-LAB-MARKER\n" > /tmp/training-marker
    while true; do
      printf "INFO training service healthy\n"
      sleep 15
    done
  '
```

Dùng tên container này **chỉ khi chưa tồn tại**; nếu trùng, chọn tên riêng cho lab, không xóa một container của người khác. Chuỗi `FAKE-LAB-MARKER` chỉ để mô phỏng một file mà process có quyền đọc; không phải token.

### Bước 2 — Đọc logs

```bash
docker logs --tail 3 session-access-lab
```

**Kỳ vọng:** dòng `INFO training service healthy`. Không có nội dung file `training-marker` vì ứng dụng không log file đó. Docker logs không tự đọc nội dung file bất kỳ trong container.

### Bước 3 — Exec: xác định quyền process và khả năng đọc file

```bash
docker exec session-access-lab sh -ec '
  id
  test -r /tmp/training-marker
  test -s /tmp/training-marker
  grep "^NoNewPrivs:" /proc/1/status
  echo "PASS: marker readable, value not printed"
'
```

**Kỳ vọng:** UID 10001; file giả có thể đọc; `NoNewPrivs: 1` nếu runtime/kernel hỗ trợ cờ; không in nội dung file. Tài khoản người dùng có quyền Docker daemon mới tạo được phiên exec, không phải do quyền RBAC Kubernetes.

### Bước 4 — Attach: kết nối luồng stdout hiện tại (tùy chọn)

```bash
docker attach --no-stdin --sig-proxy=false \
  session-access-lab
```

Sẽ thấy các dòng health log tiếp tục xuất hiện; thoát phiên xem bằng tổ hợp ngắt phù hợp ở terminal lab. `--sig-proxy=false` giúp hạn chế truyền tín hiệu từ terminal tới container; vẫn cần chú ý behavior của CLI/TTY. **Không gõ lệnh** vào stdin của ứng dụng thực và không chạy attach trên service production.

### Bước 5 — Kiểm tra không ghi được root filesystem

```bash
docker exec session-access-lab sh -ec '
  if (echo "bad" > /etc/should-fail 2>/dev/null); then
    echo "FAIL: rootfs unexpectedly writable"; exit 1
  fi
  echo "PASS: rootfs read-only"
'
```

**Kỳ vọng:** file ở `/etc` không được tạo, nhưng tmpfs `/tmp` vẫn có thể ghi. Rootfs read-only làm giảm rủi ro sửa image filesystem, **không cấm exec hoặc đọc file đã mount**.

### Bước 6 — Dọn container của lab

```bash
docker stop session-access-lab
```

Vì tạo với `--rm`, container sẽ được dọn sau khi stop. Không chạy `docker system prune` hay xóa containers không thuộc lab.

## 12. Lab B — Kubernetes: Role xem log, Role phiên tương tác và Pod có Secret giả

**Mục tiêu:** xây một namespace thử nghiệm với một Pod an toàn, Secret giả, hai ServiceAccount để **kiểm tra RBAC**: `log-reader` chỉ được xem log của Pod được nêu tên; `session-operator` được mở phiên exec/attach trong namespace. Thử quyền cho phép và quyền bị từ chối khi được phép impersonate.

**Điều kiện:** cluster Linux thử nghiệm, có `kubectl` và quyền tạo namespace/Secret/Pod/Role/RoleBinding trong môi trường lab. Để dùng `--as=system:serviceaccount:...` người kiểm thử phải có **quyền impersonate ServiceAccounts**; nếu không, bỏ qua test impersonation và ghi rõ `NOT_RUN`. Không xin cluster-admin chỉ để chạy bài học.

### Bước 1 — Tạo namespace và Pod Security Restricted

```bash
kubectl create namespace identity-access-lab

kubectl label namespace identity-access-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace identity-access-lab --show-labels
```

Nếu namespace đã tồn tại và thuộc người khác, **không sửa labels**. Dùng một namespace được cấp riêng. Pod Security Restricted giảm rủi ro runtime; nó **không** cấm người có quyền RBAC phù hợp dùng exec, attach hoặc logs.

### Bước 2 — Khai báo Secret giả và các ServiceAccount

Lưu vào `identity-access-objects.yaml` trên máy lab:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: training-secret
  namespace: identity-access-lab
type: Opaque
stringData:
  demo-key: "FAKE-TRAINING-CREDENTIAL-NOT-VALID"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-no-api
  namespace: identity-access-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: log-reader
  namespace: identity-access-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: session-operator
  namespace: identity-access-lab
automountServiceAccountToken: false
```

**Lưu ý:** `log-reader` và `session-operator` là các principals để thử RBAC, không phải credentials nên trao cho người dùng thực. Ứng dụng Pod dùng `app-no-api` và không nhận ServiceAccount token.

Không sử dụng một Secret thật trong file manifest; `stringData` hoặc cấu hình kubectl apply có thể xuất hiện trong history/annotation/log tùy cách triển khai.

### Bước 3 — Tạo Pod mẫu có logs không chứa secret

Lưu thành `identity-access-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: stream-demo
  namespace: identity-access-lab
  labels:
    app: stream-demo
spec:
  serviceAccountName: app-no-api
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            printf 'INFO demo process healthy\n'
            sleep 15
          done
      resources:
        requests:
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: training
          mountPath: /run/training
          readOnly: true
  volumes:
    - name: training
      secret:
        secretName: training-secret
        defaultMode: 0440
```

**Ý nghĩa:** SA của app không có token tự mount; một file chứa **giá trị giả** được cấp qua Secret volume; container chạy UID 10001 với mount file theo `fsGroup: 10001`. Nếu file mode không phù hợp trên cluster/driver của bạn, điều tra quyền kubelet/volume trước khi chỉnh.

Như vậy ta có thể kiểm tra rằng quyền mở phiên exec đủ để **xác định file đó có thể đọc**, nhưng không cần in nội dung.

### Bước 4 — Tạo Role và RoleBinding tách biệt

Lưu thành `identity-access-rbac.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: log-reader
  namespace: identity-access-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    resourceNames: ["stream-demo"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/log"]
    resourceNames: ["stream-demo"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: log-reader-binding
  namespace: identity-access-lab
subjects:
  - kind: ServiceAccount
    name: log-reader
    namespace: identity-access-lab
roleRef:
  kind: Role
  name: log-reader
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: session-operator
  namespace: identity-access-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    resourceNames: ["stream-demo"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/exec", "pods/attach"]
    verbs: ["create"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: session-operator-binding
  namespace: identity-access-lab
subjects:
  - kind: ServiceAccount
    name: session-operator
    namespace: identity-access-lab
roleRef:
  kind: Role
  name: session-operator
  apiGroup: rbac.authorization.k8s.io
```

**Phạm vi cần nắm:** Role `log-reader` dùng `resourceNames` giới hạn GET log vào `stream-demo`. Role `session-operator` cấp `create pods/exec/attach` trong **cả namespace** (không giới hạn vào một Pod bằng rule trên). Lab có một Pod; production nên dùng broker và session approvals nếu cần giới hạn tới Pod/owner cụ thể.

### Bước 5 — Áp dụng và chờ Pod sẵn sàng

```bash
kubectl apply -f identity-access-objects.yaml
kubectl apply -f identity-access-rbac.yaml
kubectl apply --dry-run=server -f identity-access-pod.yaml
kubectl apply -f identity-access-pod.yaml

kubectl -n identity-access-lab wait \
  --for=condition=Ready pod/stream-demo --timeout=120s

kubectl -n identity-access-lab get pod stream-demo -o wide
```

**Kỳ vọng:** Pod được namespace Restricted chấp nhận, không có privileged hoặc hostPath, có log health giả. Nếu không Ready, phân biệt image pull, Secret mount, quyền volume, PSA và network/CRI errors.

### Bước 6 — Kiểm tra ma trận RBAC theo danh tính

Chỉ chạy khi tài khoản hiện tại có quyền impersonate các SA lab:

```bash
# SA chỉ đọc log
kubectl auth can-i get pods/log \
  --resource-name=stream-demo \
  --as=system:serviceaccount:identity-access-lab:log-reader \
  -n identity-access-lab

kubectl auth can-i create pods/exec \
  --as=system:serviceaccount:identity-access-lab:log-reader \
  -n identity-access-lab

kubectl auth can-i create pods/attach \
  --as=system:serviceaccount:identity-access-lab:log-reader \
  -n identity-access-lab

# SA vận hành phiên
kubectl auth can-i create pods/exec \
  --as=system:serviceaccount:identity-access-lab:session-operator \
  -n identity-access-lab

kubectl auth can-i create pods/attach \
  --as=system:serviceaccount:identity-access-lab:session-operator \
  -n identity-access-lab

kubectl auth can-i get pods/log \
  --resource-name=stream-demo \
  --as=system:serviceaccount:identity-access-lab:session-operator \
  -n identity-access-lab

kubectl auth can-i get secrets \
  --as=system:serviceaccount:identity-access-lab:session-operator \
  -n identity-access-lab
```

**Kỳ vọng trên cluster lab không có bindings bổ sung:**

| Thao tác | log-reader | session-operator |
| --- | --- | --- |
| `get pods/log stream-demo` | **yes** | **no** |
| `create pods/exec` | **no** | **yes** |
| `create pods/attach` | **no** | **yes** |
| `get secrets` | **no** | **no** |

Nếu nhận `Forbidden: cannot impersonate`, đây là thiếu quyền của **người kiểm thử**, **không phải** kết quả deny của SA. Nếu kết quả bất ngờ, kiểm tra ClusterRoleBindings mặc định và authorizers liên quan; không tự tin rằng Role được viết trong bài là **toàn bộ** quyền của một principal trên cluster đang dùng.

### Bước 7 — Positive và negative test thực tế

Với quyền impersonate đã được duyệt, thử đọc **log không chứa secret**:

```bash
kubectl --as=system:serviceaccount:identity-access-lab:log-reader \
  -n identity-access-lab logs pod/stream-demo -c app --tail=3
```

**Kỳ vọng:** các dòng `INFO demo process healthy`.

Thử `exec` bằng danh tính log-reader:

```bash
kubectl --as=system:serviceaccount:identity-access-lab:log-reader \
  -n identity-access-lab exec pod/stream-demo -c app -- id
```

**Kỳ vọng:** bị từ chối authorization; không được tạo process mới.

Thử `exec` bằng session-operator nhưng **không in Secret**:

```bash
kubectl --as=system:serviceaccount:identity-access-lab:session-operator \
  -n identity-access-lab exec pod/stream-demo -c app -- \
  sh -ec '
    id
    test -r /run/training/demo-key
    test -s /run/training/demo-key
    echo "PASS: demo secret file readable; content not printed"
  '
```

**Kỳ vọng nếu authz/transport tương thích:** lệnh chạy và xác nhận file giả được đọc bởi process. User được phép exec đã tiếp cận filesystem mà app có quyền đọc dù SA phiên không có `get secrets` API.

**Lưu ý trường hợp GET/WebSocket:** nếu `can-i create pods/exec` trả yes nhưng client `kubectl exec` vẫn bị Forbidden do request `get pods/exec`, kiểm tra phiên bản, audit và `kubectl auth can-i get pods/exec`. Đó là chênh lệch transport/authorization cần xử lý bằng chính sách được kiểm duyệt; **không cấp cluster-admin hoặc tất cả verbs để gỡ lỗi**.

### Bước 8 — Attach có thể quan sát stdout của process

Bài này không yêu cầu thực hiện attach thực tế; có thể xác minh bằng `kubectl auth can-i create pods/attach`. Nếu operator đã được cấp quyền và muốn minh họa trên **Pod lab duy nhất**:

```bash
kubectl --as=system:serviceaccount:identity-access-lab:session-operator \
  -n identity-access-lab attach pod/stream-demo -c app \
  --stdin=false --tty=false
```

Kết nối có thể giữ phiên cho tới khi dừng bằng tổ hợp ngắt terminal; quan sát những dòng `INFO demo process healthy`. Không áp dụng lên ứng dụng tương tác/production; tránh vô tình gửi tín hiệu tới PID 1. **Không cấp attach cho log-reader** chỉ để xem stdout vì `pods/log` đã đáp ứng mục đích.

### Bước 9 — Kiểm tra spec cuối và giới hạn lab

```bash
kubectl -n identity-access-lab get pod stream-demo \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.automountServiceAccountToken}{"\n"}{.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}{.spec.containers[0].securityContext.capabilities.drop[0]}{"\n"}'
```

Kỳ vọng: `app-no-api`, `false`, `false` và `ALL`.

**Lab đã chứng minh:** quyền log/exec/attach khác nhau theo API, process có thể đọc file được mount, Pod securityContext vẫn cần thiết. **Lab chưa chứng minh:** etcd encryption, log aggregation authorization, người vận hành không thể sao chép credential thực, hay node không thể bị compromise.

### Bước 10 — Dọn đúng các object lab

```bash
kubectl -n identity-access-lab delete pod stream-demo \
  --ignore-not-found
kubectl -n identity-access-lab delete rolebinding \
  log-reader-binding session-operator-binding --ignore-not-found
kubectl -n identity-access-lab delete role \
  log-reader session-operator --ignore-not-found
kubectl -n identity-access-lab delete serviceaccount \
  app-no-api log-reader session-operator --ignore-not-found
kubectl -n identity-access-lab delete secret training-secret \
  --ignore-not-found

# Chỉ xóa namespace khi chính bạn đã tạo, kiểm tra không có
# tài nguyên người khác và được phép:
# kubectl delete namespace identity-access-lab
```

Không chạy `delete secrets --all` hay xóa namespace chung. Giá trị fake trong Secret không cần revoke; với credential thật, xóa Kubernetes Secret **không** đồng nghĩa token ngoài cluster đã vô hiệu.

## 13. Lab C — Quan sát đường log và cách kiểm toán mà không lưu nội dung nhạy cảm

**Mục tiêu:** tạo ma trận bằng chứng về quyền truy cập log/session và thiết kế audit logs đúng cấp. Chỉ đọc cấu hình hoặc thao tác trên Pod lab; không đọc dữ liệu thật.

### 13.1. Lệnh chứng minh log access

Sau lab B, trước khi dọn Pod:

```bash
kubectl -n identity-access-lab logs stream-demo \
  -c app --tail=5 --since=2m

kubectl -n identity-access-lab get pod stream-demo \
  -o jsonpath='{.status.phase}{"\n"}'
```

Kỳ vọng: logs chỉ chứa health events, Pod phase là `Running`. Tên Pod và trạng thái không chứng minh log file không thể lộ Secret trong những lần chạy khác; phải có kiểm soát **log generation** tại ứng dụng.

### 13.2. Audit policy minh họa (operator-only)

Ví dụ sau là **kube-apiserver audit policy**, không phải manifest để `kubectl apply`:

```yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    resources:
      - group: ""
        resources:
          - pods/exec
          - pods/attach
          - pods/log
          - pods/portforward
          - pods/ephemeralcontainers
          - secrets
  - level: Metadata
```

Mục đích: có thể thấy request từ ai, verb, object/path, response status và thời gian theo backend/audit stages được cấu hình mà **không cố ý ghi request/response body**. Đây không phải policy production hoàn chỉnh: cần review audit stages, áp dụng cho group/resources đúng, backend, retention, latency, API load và các ngoại lệ.

**Cảnh báo về metadata:** Audit `Metadata` vẫn có thể bao gồm `requestURI`/query parameters; command trong request exec có thể hiện trong URI tùy protocol/client. Không đặt secrets trong argument của `kubectl exec -- ...` hoặc URL dù audit level là Metadata. Ngăn rò rỉ ở nguồn quan trọng hơn chỉ thay audit level.

### 13.3. Bằng chứng cần có, không cần giá trị bí mật

| Bằng chứng | Cách thu an toàn | Quyết định |
| --- | --- | --- |
| Ai được xem log | RoleBindings, `can-i get pods/log` | Xem có bị cấp rộng ngoài nhiệm vụ không |
| Ai được exec/attach | RoleBindings, `can-i create/get pods/exec/attach` | Quyền session chỉ dành cho người trực được duyệt |
| Lần exec/attach gần nhất | API audit metadata, ticket ID | Có mục đích, chủ thể, thời điểm và workload không |
| Pod có Secret mount | Đọc **tên tham chiếu** trong PodSpec; không lấy value | Có thật sự cần mount vào container này không |
| Application log redaction | Kiểm thử với chuỗi giả rồi xác minh không hiện | Không log password/token/PII |
| Secret rotation/TTL | Provider metadata, key version, expiry; không in key | Rút ngắn thời gian dùng credential lộ |
| Kubelet/host runtime socket | Review node policy/operator evidence | Không có đường vượt RBAC qua node |
| Logs ở hệ thống tập trung | SSO/IAM của aggregator, retention, audit | Không có quyền xem mọi namespace vô thời hạn |

Không chạy `kubectl get secrets -A -o yaml`, `env`, memory dump hoặc snapshot file Secret thật để “chứng minh quyền”. Dùng **negative tests và metadata** là đủ để kiểm tra nhiều biện pháp mà không tạo thêm bản sao dữ liệu nhạy cảm.

## 14. Quy trình cấp quyền tương tác theo nguyên tắc tối thiểu

Các cấp quyền nên có mục đích khác nhau:

| Nhóm công việc | Quyền khuyến nghị | Không nên cấp mặc định |
| --- | --- | --- |
| Developer theo dõi lỗi app | Log read đã redacted, metrics/traces theo service | Exec/attach toàn namespace, get Secrets |
| On-call vận hành theo ca | Exec/attach tạm thời trên workload được duyệt qua session broker | Cluster-admin dài hạn |
| Incident responder | Quyền khẩn cấp có phê duyệt, audit và bảo vệ chứng cứ | Kubeconfig admin chia sẻ, lịch sử shell không kiểm soát |
| Log platform operator | Metadata/config pipeline và quyền sửa collection có scope | Quyền đọc tất cả log payload production nếu không cần |
| ServiceAccount ứng dụng | Chỉ API permissions cần để app làm việc | Get/list/watch Secrets toàn namespace hoặc create Pod |
| Node/cluster admin | Node/kubelet/runtime access theo trách nhiệm | Phát tán quyền host cho Pods, CI hoặc engineer không cần |

### 14.1. Mô hình break-glass có kiểm soát

1. Người dùng xác thực với SSO/MFA, yêu cầu mục đích và ticket.
2. Chính sách kiểm tra namespace/workload, vai trò cá nhân, môi trường và thời gian cấp.
3. Cấp quyền tạm cho thao tác cụ thể (log, exec, attach hoặc portforward), hết hạn tự động.
4. Ghi audit metadata, quan sát session theo quy định và xử lý lệnh có thể lộ Secret.
5. Thu hồi quyền sau sự cố, kiểm tra có RoleBinding/kubeconfig/token còn sót không.
6. Review hậu phiên: lệnh nào đã chạy, có truy cập credential hay không, dữ liệu nào ra khỏi vùng kiểm soát.

Không nên coi “đã ghi log phiên shell” là biện pháp bảo vệ dữ liệu tuyệt đối: session recording chứa output nếu user vô tình in Secret, nên bản ghi đó cũng phải được mã hóa, phân quyền và có retention.

## 15. Chặn lộ Secret tại nguồn: application logging hygiene

Đây là biện pháp quan trọng ngay cả khi API RBAC rất chặt.

- Không log HTTP Authorization, Cookie, Set-Cookie, private key, access/refresh token, mật khẩu, secret environment variables.
- Dùng allowlist fields cho structured logs; mặc định không dump request body hoặc headers đầy đủ.
- Nếu log một identifier, cân nhắc hash/tokenization hoặc pseudonymization theo rủi ro và chính sách dữ liệu.
- Exception stack trace không nên chứa DB connection string, token hoặc payload nhạy cảm.
- Thiết lập mức log tại runtime có kiểm soát; không bật `DEBUG` không thời hạn trên production.
- Sử dụng secret scanning/redaction tại collector như **lớp thứ hai**, không thay đổi ứng dụng để ngăn rò rỉ ngay từ nguồn.
- Phân quyền log aggregator theo service/namespace/tenant, thời hạn lưu, download/export, truy cập bulk search.
- Có kiểm thử regression với **token giả có dấu hiệu nhận diện** để đảm bảo nó không xuất hiện trong logs/traces/metrics hay audit.
- Đánh giá quy trình xóa/masking dữ liệu đã lộ tại log backend, backups và exports, không chỉ cập nhật version ứng dụng.

### 15.1. Vì sao grep hoặc masking không đủ?

Một credential có thể xuất hiện dưới nhiều dạng: raw, URL-encoded, base64, partial prefix, trong query param hoặc exception. Regex không bắt được mọi biến thể; che chuỗi sau khi đã gửi qua collector cũng có thể quá muộn. Cách chính là **không tạo log chứa dữ liệu nhạy cảm**.

## 16. Truy cập nhạy cảm qua attach/port-forward và process không cần shell

Một container distroless có thể không có `sh`, nhưng vẫn có:

- API đang chạy với credential trong memory.
- Unix socket điều khiển ứng dụng hoặc metrics endpoint.
- Network access đến database/cloud API.
- Secret file/SA token mount.
- Một debugging mechanism hoặc khả năng tạo ephemeral container theo policy.

Cấm `kubectl exec -- sh` có thể khiến thao tác tiện lợi thất bại nhưng **không có nghĩa toàn bộ đường exfiltration bị chặn**. Giải pháp cần kết hợp RBAC trên subresources, cấp Secret tối thiểu, hạn chế egress, workload identity TTL ngắn, Linux hardening, bảo vệ node và monitoring.

### 16.1. Tại sao read-only filesystem không đủ?

`readOnlyRootFilesystem` giới hạn thay đổi rootfs; mounted Secret, PVC, projected token hoặc network sockets vẫn có thể được đọc theo quyền của process. Nó không chặn `kubectl logs` đọc dữ liệu đã được ghi vào log, và không chặn `attach` quan sát stdout của process.

### 16.2. Tại sao không mount ServiceAccount token vẫn chưa đủ?

`automountServiceAccountToken: false` giảm rủi ro lộ Kubernetes API bearer token không cần thiết. Nhưng app có thể được cấp database credentials, client TLS keys, cloud workload identity credentials hoặc được phép gọi internal APIs. Exec/attach/logs vẫn cần kiểm soát ngay cả khi không có SA token.

## 17. Ranh giới kubelet, node và runtime: con đường ngoài Kubernetes RBAC

RBAC bảo vệ yêu cầu **qua API server**. Người có quyền root trên node, khả năng kết nối trực tiếp tới kubelet API bị cấu hình yếu, hoặc được phép truy cập container runtime socket có thể tạo ra đường tương tác với containers nằm ngoài kỳ vọng của application-level RBAC.

Điểm cần kiểm tra:

1. Kubelet HTTPS API được giới hạn network access, authn/authz, chứng chỉ và audit phù hợp.
2. Kubelet node identity/Node authorizer/NodeRestriction được bật theo cấu hình cluster.
3. Không mount Docker socket/containerd/CRI-O socket vào workloads chưa đáng tin.
4. Node OS/kernel/CRI/kubelet được vá và quản trị, host filesystem/credentials được bảo vệ.
5. Runtime log files và volume mounts trên host không bị collector/debug DaemonSet không được phép đọc rộng.
6. Node pools cách ly theo rủi ro nếu có nhiều tenants mức tin cậy khác nhau.
7. Nếu có static Pods trên host, quản trị node files và ownership cẩn thận; API admission không phải đường phê duyệt cho static Pod manifests.
8. Runtime event monitoring phát hiện exec/debug sessions lạ và thay đổi host mounts/credentials.

**Không dùng namespace như ranh giới chống người có root trên node.** Nếu node bị chiếm, mở rộng phạm vi điều tra đến các Pods và credentials được node đó xử lý.

## 18. Chính sách admission và những giới hạn cần hiểu

Pod Security Standards Restricted có thể bắt buộc non-root, `allowPrivilegeEscalation: false`, drop ALL capabilities, seccomp và hạn chế host settings. Những thiết lập này giảm quyền **process trong container**, nhưng không trực tiếp quyết định ai được `pods/exec`, `pods/log` hoặc `pods/attach`.

Do vậy cần các cơ chế bổ trợ:

- API RBAC tách log-read, session access và Secret access.
- Admission policy giới hạn Secret references, ServiceAccounts, privileged/hostPath, debug/ephemeral container changes.
- Kênh session access có approval và expiry, không chia sẻ cluster-admin.
- Secret stores/issuer chỉ cấp identity cho workload phù hợp, token ngắn hạn.
- NetworkPolicy và app-level authz giảm phạm vi credential bị lợi dụng.
- API audit và application logs được bảo vệ; log pipeline có DLP/redaction và retention.

### 18.1. Không nhầm policy object với enforcement

Tồn tại một Role YAML, namespace label hay audit policy file **chưa chứng minh** behavior. Cần:

- `kubectl auth can-i` để đo quyền API theo identity.
- Positive/negative access test trên cluster lab khi được phép.
- PodSpec sau admission và quan sát `NoNewPrivs`, UID/capability sets khi liên quan.
- Evidence từ control plane/kubelet/log aggregator rằng policy đang được áp dụng.
- Kiểm tra các bindings khác và exemption/fail-open, nhất là CI/automation.

## 19. Các tình huống phân tích

### Tình huống A — Quyền xem logs được coi là “chỉ đọc an toàn”

Một dashboard cho toàn bộ developers xem mọi Pod logs production. Ứng dụng đôi khi ghi refresh token khi OAuth error.

**Đánh giá:** `get pods/log` không thay đổi Pod nhưng vẫn có thể tiết lộ token. Giảm scope theo service/team, loại Secret khỏi logging, TTL/rotation token và review aggregator IAM. “Read-only” không đồng nghĩa “không nhạy cảm”.

### Tình huống B — Không có `get secrets` nhưng có `pods/exec`

Kỹ sư hỗ trợ bị cấm đọc Secret qua API nhưng có thể exec vào Pod vốn được mount database credential.

**Đánh giá:** quyền exec đủ để đọc file nếu process có filesystem permissions. Cần cấp session tạm, hạn chế Pod/Secret mounts, dùng credential ngắn hạn và monitor accesses; RBAC get Secret no **không phủ nhận** đường đọc qua process.

### Tình huống C — Có quyền attach nhưng không exec

Container chạy một process REPL chấp nhận stdin. User được `pods/attach` nhưng không `pods/exec`.

**Đánh giá:** user vẫn có thể tương tác với REPL và ảnh hưởng state hoặc thấy dữ liệu. Không coi attach là chỉ xem logs; nên cấp log-read cho nhu cầu xem output và hạn chế attach.

### Tình huống D — Container distroless không có shell

Team cho rằng mọi người có quyền exec đều an toàn vì `kubectl exec -- sh` không chạy được.

**Đánh giá:** thiếu shell là giảm bề mặt tiện ích nhưng không phải security boundary bảo đảm. Cần RBAC/identity, hạn chế debug/portforward/node, secret mounts và egress.

### Tình huống E — Port-forward vào admin HTTP endpoint

App chỉ mở admin API bên trong Pod, không có Service public. User được cấp `pods/portforward` để “kiểm tra health”.

**Đánh giá:** port-forward có thể tạo đường truy cập admin endpoint vượt cách bảo vệ dựa riêng vào Service exposure. Cần kiểm soát RBAC và authentication/authorization của endpoint; tránh vận hành admin API không cần thiết.

### Tình huống F — Audit mức Metadata nên chắc không bao giờ lộ Secret

Operator bật audit Metadata cho exec requests. Engineer chạy command có token thật dưới dạng CLI argument.

**Đánh giá:** request URI hoặc tham số có thể xuất hiện trong audit metadata, shell history, session recorder; không truyền Secret trong command line. Sửa quy trình debug và xử lý các bản sao đã lộ.

### Tình huống G — Docker socket được mount read-only

Pod CI có `/var/run/docker.sock:ro`, developer nói chỉ có thể xem Docker logs.

**Đánh giá:** socket không phải file dữ liệu read-only thông thường; API daemon vẫn có thể được gọi. Bỏ mount và dùng công cụ logging/build được phân quyền, không coi RO socket là đủ.

### Tình huống H — Role đúng nhưng test impersonation thất bại

`kubectl auth can-i --as=...` trả Forbidden do caller không được impersonate. Operator ghi “SA bị deny” rồi đóng ticket.

**Đánh giá:** sai kết luận. Người kiểm thử thiếu quyền impersonation; phải kiểm tra bằng đường được phê duyệt, không coi kết quả như một SelfSubjectAccessReview của target SA.

## 20. Phân tích chuỗi tấn công để tìm điểm chặn

Giả định một Pod chứa credential giả, có NetworkPolicy egress phù hợp và app viết logs ra stdout.

```mermaid
flowchart TD
  U["User có quyền API"] --> Q{"Được pods/exec?"}
  Q -->|"Có"| F["Process mới trong container"]
  Q -->|"Không"| L{"Được pods/log?"}
  F --> M{"File/SA token có thể đọc?"}
  M -->|"Có"| X["Nguy cơ lộ credential"]
  M -->|"Không"| Y["Giảm bề mặt đọc trực tiếp"]
  L -->|"Có"| Z{"Log có dữ liệu nhạy cảm?"}
  Z -->|"Có"| X
  Z -->|"Không"| H["Chỉ có nội dung log đã redacted"]
  L -->|"Không"| D["API từ chối đường này"]
```

Các điểm chặn:

- **Trước API:** danh tính mạnh, MFA/SSO, quyền namespace nhỏ, access approval.
- **RBAC:** từ chối `pods/exec`, `pods/attach`, `pods/log` nếu không có nhu cầu.
- **Pod design:** chỉ mount credentials vào container cần chúng, không tự mount SA token, giảm filesystem permissions.
- **Credential issuance:** scope nhỏ, TTL ngắn, workload identity phù hợp.
- **Network/app authz:** credential bị lộ không dễ được dùng từ mọi nơi hoặc gọi mọi API.
- **Monitoring:** audit sessions, egress anomalies, Secret accesses, log export bất thường.
- **Incident response:** revoke/rotate credential, cô lập workload và xử lý log copies.

**Không có một “deny logs” hoặc “deny exec” duy nhất loại bỏ mọi đường lộ secret** nếu host root, app RCE hoặc log platform vẫn có quyền đọc dữ liệu nhạy cảm.

## 21. Log retention, privacy và session recording

### 21.1. Phân quyền và thời gian lưu

Xác định:

- Loại dữ liệu trong log: operational metadata, PII, token, internal identifiers.
- Ai được xem (team, namespace, service, region, support role).
- Mức export/download/search được phép.
- Retention tại kubelet/node, agent buffer, aggregator index, archive và backups.
- Access audit và incident hold; tránh giữ vô thời hạn vì “biết đâu cần”.
- Bảo vệ logs trong TLS transport và at-rest encryption phù hợp; phân quyền đọc bản backup.
- Quản trị các dữ liệu được tạo khi session recording được bật.

### 21.2. Vì sao logs là dữ liệu có vòng đời riêng?

Xóa một Pod/Secret không tự xóa bản log đã gửi đến hệ thống tập trung. Nếu token đã bị log, cần **revoke token ở issuer** và quản lý log/archive exports theo chính sách. Chỉ sửa code để dừng log token trong tương lai là chưa đủ.

### 21.3. Audit command arguments cũng nhạy cảm

Một lệnh exec có thể để lộ tên table, đường dẫn nội bộ, URL chứa credential hoặc secret raw qua arguments. Chuẩn hóa lệnh debug an toàn, không in `env`/Secret value, và kiểm tra audit backend không ghi request/response bodies nhạy cảm. Giữ audit hữu ích để truy xuất trách nhiệm nhưng không biến audit thành kho thứ cấp của secrets.

## 22. Runbook cấp quyền và xử lý phiên debug

1. **Xác định yêu cầu:** chỉ cần metrics, application logs đã redacted, shell hay attach? Không mở quyền cao hơn mức cần.
2. **Xác định principal:** user cá nhân/SSO, không dùng default SA token hoặc cluster-admin chung.
3. **Xác định scope:** namespace, Pod/workload, môi trường, khoảng thời gian, command type; đánh giá Secret mounts/ServiceAccount token/volumes.
4. **Phê duyệt:** ticket, mục đích, dữ liệu có thể tiếp cận, người chịu trách nhiệm và giới hạn hoạt động.
5. **Cấp quyền tạm:** session broker hoặc RoleBinding có vòng đời quản lý và được thu hồi sau cửa sổ phê duyệt.
6. **Kiểm tra trước:** `can-i` và negative tests cho quyền không được cấp; không tăng cluster-admin chỉ để làm CLI chạy.
7. **Thực hiện:** không in/copy Secret, không gỡ TLS verification, không dùng `set -x` hoặc chụp output chứa token.
8. **Giám sát:** API audit metadata, session start/end, process/network events và log export bất thường theo chính sách.
9. **Thu hồi:** xóa/thu hồi grant, token/kubeconfig tạm; so quyền thực tế sau đóng phiên.
10. **Rà soát:** kết luận kỹ thuật, có dữ liệu bị phơi bày không, cần revoke credentials hay xử lý bản ghi không.

Quy trình này áp dụng cả trong CI incident automation: robot có quyền exec/attach toàn cluster là một principal có độ nhạy cao, cần least privilege và log redaction như người vận hành.

## 23. Ứng phó nếu nghi phiên exec/logs gây lộ bí mật

1. **Khoanh vùng:** xác định user, Pod/namespace/node, thời gian, subresource (exec/attach/logs/portforward), image digest và những Secret mounts có liên quan.
2. **Giữ chứng cứ:** thu audit metadata, session/ticket IDs và logs đã redacted; không lặp lại lệnh in secret để “chụp bằng chứng”.
3. **Thu hồi session/grant:** gỡ quyền tạm, hủy token truy cập, kiểm tra các RoleBindings/ClusterRoleBindings mới.
4. **Revoke/rotate credentials có thể lộ:** database/API token, TLS client cert, SA token, cloud credentials; xử lý các phiên tồn tại nếu cần.
5. **Giới hạn phát tán:** kiểm tra log aggregator exports, CI artifacts, shell history, session recorder và các backup/retention liên quan.
6. **Kiểm tra sử dụng trái phép:** provider audit logs, workload egress, authentication attempts, API actions không mong đợi.
7. **Nếu có dấu hiệu node/runtime bị chiếm:** mở rộng scope sang tất cả Pods trên node, cách ly và reprovision node theo runbook được phê duyệt.
8. **Khắc phục gốc:** giảm log-sensitive data, sửa RBAC, secret mounts, debug endpoints và quyền host.
9. **Kiểm thử lại:** read-only log viewer không exec được, session access hết hạn, Secret rotation được app sử dụng.
10. **Đóng sự cố:** chỉ sau khi có bằng chứng credential cũ đã bị vô hiệu ở issuer và không còn grant trái phép.

**Không coi xóa Pod hoặc xóa Kubernetes Secret là đủ:** credential đã bị đọc có thể còn hiệu lực bên ngoài cluster, và log chứa credential có thể đã được sao lưu.

## 24. Checklist bảo vệ quyền exec, attach và logs

### API và danh tính

- [ ] Mọi principal được cấp `pods/log`, `pods/exec`, `pods/attach`, `pods/portforward` hoặc `pods/ephemeralcontainers` đã được inventory.
- [ ] Quyền log-reader tách rõ với quyền điều khiển session; không cấp wildcard `pods/*` nếu không cần.
- [ ] Quyền truy cập giới hạn namespace/service và thời gian, có owner và phê duyệt.
- [ ] `get pods/log` có thể giới hạn theo `resourceNames` khi phù hợp, được kiểm chứng với app rollout.
- [ ] Không khẳng định quyền `create pods/exec` giới hạn đúng một Pod chỉ vì có `get pods` theo tên.
- [ ] Quyền `get/create` trên subresources được test theo CLI/API transport version cụ thể.
- [ ] `kubectl auth can-i --as` được chạy với quyền impersonation hợp lệ; không biến Forbidden impersonation thành kết quả RBAC target.
- [ ] Quyền `create pods`, `pods/exec`, `pods/attach`, `pods/ephemeralcontainers` và `get secrets` được review cùng nhau.

### Pod/runtime và bí mật

- [ ] Pod ứng dụng không cần Kubernetes API có `automountServiceAccountToken: false`.
- [ ] ServiceAccounts chỉ có quyền API đúng nhu cầu; không dùng default SA chung có cluster-admin.
- [ ] Secret/CSI volumes chỉ mount vào container cần dùng, quyền file/UID/GID được kiểm chứng.
- [ ] Runtime dùng non-root, drop capabilities, NNP, seccomp và rootfs read-only khi phù hợp.
- [ ] Không mount Docker/CRI socket, hostPath nhạy cảm hoặc debug endpoint cho workload thông thường.
- [ ] Credential do issuer cấp có TTL và scope nhỏ; app/mesh có chính sách authorization riêng.
- [ ] NetworkPolicy/egress restrictions giúp hạn chế dùng credential bị lấy cắp.
- [ ] Không coi distroless/thiếu shell là cơ chế deny exec đáng tin.

### Log/audit và giám sát

- [ ] Application logs không chứa API key, Authorization, cookies, private key, SA token hay PII ngoài policy.
- [ ] Có test token giả để xác minh redaction tại app và collector.
- [ ] Central log platform có RBAC/SSO riêng, access audit, retention và export controls.
- [ ] Kubernetes audit có metadata hữu ích về exec/attach/logs/portforward và tránh ghi Secret bodies.
- [ ] Không truyền secret qua CLI arguments có thể lọt vào requestURI/history/audit.
- [ ] Session recording nếu có được mã hóa, phân quyền và quản lý retention.
- [ ] Runtime monitoring phát hiện session hoặc egress bất thường ngoài ticket.
- [ ] Kubelet API/node/CRI socket không mở cho client không tin cậy.

### Kiểm chứng và ứng phó

- [ ] Positive test: người chỉ xem log đọc được dữ liệu log an toàn.
- [ ] Negative test: log-reader không exec/attach được.
- [ ] Positive test: session-operator chỉ có quyền theo scope và có thời hạn cho phép.
- [ ] Negative test: session principal không có `get secrets` API mặc định; hiểu giới hạn quyền này đối với Secret volume.
- [ ] Có bằng chứng việc dùng Secret được kiểm soát mà không in giá trị.
- [ ] Có runbook revoke/rotate khi credential bị lộ qua stdout/stderr, session hoặc node.
- [ ] Không thực hành lệnh nhạy cảm trên production chỉ để kiểm chứng tài liệu.

## 25. Câu hỏi tự kiểm tra

1. `kubectl exec` và `kubectl attach` khác nhau chủ yếu ở việc có tạo process mới không?
2. Vì sao `kubectl logs` có thể lộ Secret dù caller không được `get secrets`?
3. Một Role có `get pods/log` có tự có quyền `pods/exec` không?
4. Tại sao `get pods` và `get pods/log` cần xem xét như hai resource/subresource khác nhau?
5. Khi `kubectl auth can-i --as=...` trả `cannot impersonate`, có thể kết luận target SA bị từ chối quyền không?
6. Một Pod không auto mount SA token có chắc không chứa bất kỳ credential nhạy cảm nào không?
7. Vì sao container distroless không có shell vẫn cần giới hạn RBAC exec/debug?
8. `kubectl cp` thường dựa trên cơ chế Kubernetes nào và có thể yêu cầu quyền gì?
9. `pods/portforward` có thể làm lộ đường truy cập nào ngay cả khi Service không được expose public?
10. Quyền `pods/ephemeralcontainers` cần được kiểm tra tách biệt với `pods/exec` vì sao?
11. `readOnlyRootFilesystem: true` có chặn đọc Secret volume không?
12. Lệnh exec với token trong argument có thể xuất hiện ở audit metadata hoặc terminal history không?
13. Người có quyền Docker daemon API có bị Kubernetes RoleBindings kiểm soát tương đương không?
14. Vì sao mỗi dòng log đều “không sửa state” nhưng quyền đọc logs vẫn cần least privilege?
15. Khi thấy key đã lộ qua log, xóa Pod/Secret đã đủ để ngăn key bị lạm dụng chưa?

**Gợi ý:** (1) exec tạo process mới, attach gắn luồng process hiện hữu; (2) app đã log dữ liệu nhạy cảm; (3) không; (4) RBAC kiểm soát độc lập; (5) không, đó là quyền người kiểm thử; (6) không, có thể có DB key/TLS cert; (7) vẫn có đường exec khác, ephemeral/debug/portforward và đọc dữ liệu; (8) exec và tar; (9) admin/debug/metrics endpoints; (10) quyền update/patch và chế độ debug khác; (11) không; (12) có thể; (13) không; (14) confidentiality vẫn bị ảnh hưởng; (15) không, phải revoke/rotate ở provider và xử lý copies.

## 26. Tài liệu tham khảo khi triển khai

Đối chiếu với **đúng phiên bản Kubernetes, kubectl, CRI và Docker Engine** đang sử dụng:

- [Kubernetes RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role, RoleBinding, resources/subresources và `resourceNames`.
- [Kubernetes Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) — API request authorization.
- [Kubernetes: Get a Shell to a Running Container](https://kubernetes.io/docs/tasks/debug/debug-application/get-shell-running-container/) — `kubectl exec`.
- [Kubernetes: kubectl attach](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_attach/) — attach vào process chính.
- [Kubernetes: kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/) — log của Pod/container.
- [Kubernetes: Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — debug và quyền tạo/chỉnh ephemeral container.
- [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity và token.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret volumes, RBAC và bảo mật dữ liệu.
- [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit policy levels, metadata và backend.
- [Kubernetes: Kubelet Authentication/Authorization](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-authn-authz/) — đường kubelet API.
- [Docker CLI: docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/), [attach](https://docs.docker.com/reference/cli/docker/container/attach/), [logs](https://docs.docker.com/reference/cli/docker/container/logs/) — các cơ chế Docker tương ứng.

Tài liệu CLI và HTTP streaming có thể thay đổi theo phiên bản; khi xuất hiện `Forbidden`, kiểm tra request verb thực tế, caller identity và audit trước khi sửa RBAC.

## 27. Ghi nhớ

**Exec, attach và logs là ba quyền khác nhau nhưng đều có thể làm lộ dữ liệu nhạy cảm.** `exec` tạo process trong container; `attach` tương tác với luồng process sẵn có; `logs` đọc stdout/stderr mà app đã ghi. Chúng chịu **RBAC subresource riêng** và có thể truy cập dữ liệu qua các đường khác với quyền `get secrets`. Bảo vệ hiệu quả đòi hỏi tách quyền xem log và điều khiển phiên, giới hạn Secret mounts/ServiceAccount token, ngăn logging credential ngay tại ứng dụng, bảo vệ kubelet/runtime/node, áp dụng thời hạn và audit cho quyền hỗ trợ, cùng quy trình revoke/rotate khi key bị lộ. Kiểm chứng phải bao gồm **quyền được cấp, quyền bị từ chối và trạng thái process/logs thực tế**, không chỉ nhìn một Role YAML.
