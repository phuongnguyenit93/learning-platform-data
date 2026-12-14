# Kiểm soát exec, attach, debug và truy cập quản trị

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container xuyên suốt build, phân phối và chạy workload, từ thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry đến giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Cấu hình runtime.  
> **Trọng tâm:** Kiểm soát các đường truy cập tương tác và quản trị vào container/workload/node: `exec`, `attach`, `debug`, `port-forward`, copy file, runtime socket và quyền quản trị Kubernetes.  
> **Phạm vi:** Thiết kế quyền tối thiểu, phê duyệt theo thời hạn, audit, session accountability, kiểm soát dữ liệu và phản ứng sự cố. Các namespace/cluster/host trong ví dụ là giả lập; chỉ thực hành trên môi trường được cấp phép.

## 1. Tình huống mở đầu: một lệnh debug trở thành đường vào production

Một Pod xử lý đơn hàng trên Kubernetes có readiness probe thất bại. Kỹ sư trực vận hành chạy `kubectl exec` để kiểm tra file cấu hình. Lệnh thành công vì tài khoản của kỹ sư có quyền `pods/exec` trên nhiều namespace. Trong container có:

- Environment variables chứa endpoint và thông tin xác thực của dịch vụ.
- Secret volume được mount vào filesystem.
- ServiceAccount token được projected vào Pod.
- Process chạy với quyền đọc một số thư mục dữ liệu.
- Network access tới database và internal APIs.

Trong lúc debug, người vận hành copy một file cấu hình ra laptop để phân tích. File có thông tin nhạy cảm. Một người khác trong nhóm dùng cùng quyền để mở shell trong container production mà không có change ticket. Audit log chỉ cho thấy API request tới subresource `exec`; hệ thống không có session recording và không lưu lý do truy cập.

Sự cố không nhất thiết xuất phát từ exploit của container. **Một quyền vận hành quá rộng có thể biến công cụ quản trị thành đường truy cập dữ liệu và thực thi lệnh.**

Các câu hỏi phải trả lời:

1. Ai được phép tạo phiên exec/attach và trong namespace nào?
2. Quyền có áp dụng cho mọi Pod, mọi container hay chỉ một workload?
3. Có cần shell tương tác trong production hay chỉ cần logs/metrics/ephemeral debug?
4. Ai phê duyệt, lý do gì, trong bao lâu và ai chịu trách nhiệm?
5. Lệnh, thời điểm, user, Pod UID, image digest và session có được ghi nhận không?
6. Có thể đọc secrets, truy cập network hoặc sửa filesystem qua phiên debug không?
7. Có đường vòng qua node proxy, container runtime socket hoặc cloud console không?
8. Khi nghi ngờ lạm dụng, có thể thu hồi quyền và xác định dữ liệu đã bị truy cập không?

**Mục tiêu:** quản trị truy cập tương tác như một quyền đặc biệt, có scope, thời hạn, audit và kiểm soát hậu quả.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt `exec`, `attach`, `debug`, `port-forward`, `cp`, logs và truy cập node.
- Hiểu ranh giới giữa Kubernetes API, kubelet/CRI và container process.
- Xác định quyền RBAC trên các subresources như `pods/exec`, `pods/attach`, `pods/portforward`, `pods/ephemeralcontainers` và `nodes/proxy`.
- Thiết kế role đọc logs tách khỏi role mở shell, không cấp `*` hoặc `cluster-admin` cho vận hành thường ngày.
- Giải thích vì sao exec không nhất thiết bị giới hạn theo command, container, thời lượng hay session content chỉ bằng RBAC.
- Giảm rủi ro từ Docker/containerd socket, privileged debug, host namespaces và node filesystem.
- Xây dựng break-glass access có phê duyệt, TTL, MFA, session accountability và thu hồi.
- Thiết lập audit events, phát hiện bất thường và phản ứng khi truy cập bị lạm dụng.
- Thực hành các lab read-only/namespace riêng và kiểm tra quyền bằng `kubectl auth can-i`.
- Xác minh sau debug rằng quyền, Pod, file, secrets và runtime posture đã trở về trạng thái mong muốn.

## 2. Các kiểu truy cập runtime cần phân biệt

Các thao tác thường được gọi chung là “vào container”, nhưng chúng có quyền và ảnh hưởng khác nhau.

| Cơ chế | Mục đích | Tác động / rủi ro chính |
|---|---|---|
| **Logs** | Đọc stdout/stderr của container | Có thể lộ dữ liệu nhạy cảm đã được app ghi ra log |
| **Exec** | Tạo process mới trong container đang chạy | Có thể chạy shell/commands, đọc file, truy cập credentials theo quyền process |
| **Attach** | Kết nối tới stdin/stdout/stderr của process chính đang chạy | Có thể gửi input nếu stdin mở; có thể quan sát output |
| **Debug container** | Thêm ephemeral container vào Pod hoặc tạo bản sao Pod để chẩn đoán | Tăng bề mặt quyền, có thể chia sẻ process/network/volume tùy cấu hình |
| **Node debug** | Tạo môi trường chẩn đoán trên node | Có thể tiếp cận host namespaces/filesystem, rủi ro rất cao |
| **Port-forward** | Tạo tunnel từ máy client tới port trong Pod/Service theo API | Có thể mở đường vào internal admin/debug endpoints |
| **Copy files** | Truyền file vào/ra container | Có thể exfiltrate dữ liệu hoặc đưa binary/config trái phép |
| **Runtime socket** | Gọi API Docker/containerd/CRI | Thường tương đương quyền quản trị runtime/node rất cao |
| **Cloud/Kubernetes console** | Truy cập qua control plane hoặc nhà cung cấp | Có thể có quyền tương đương hoặc vượt kubectl role |

### 2.1. Exec là gì?

`exec` yêu cầu runtime tạo **một process mới** trong container đang chạy. Ví dụ `kubectl exec` hoặc `docker exec` có thể chạy một command cụ thể, shell tương tác hoặc một chương trình chẩn đoán.

Lệnh mới thường chia sẻ các ranh giới của container như filesystem, namespaces và security context theo cách runtime thực hiện. Người có quyền exec có thể thực hiện những gì user/process trong container được phép; nếu container chạy root hoặc có capabilities/mounts rộng, hậu quả có thể lớn hơn.

### 2.2. Attach là gì?

`attach` kết nối tới process đã chạy trong container, thường là process chính được cấu hình khi container start. Attach không tạo shell/process mới theo nghĩa thông thường của exec.

Nếu process có stdin mở và attach cho phép truyền stdin, người dùng có thể gửi input tới process đó. Vì vậy attach có thể làm thay đổi trạng thái ứng dụng, không chỉ “xem output”. Không bật stdin/TTY cho workload production nếu không có nhu cầu rõ ràng.

### 2.3. Debug là một nhóm cơ chế

Debug có thể gồm:

- Chạy command trong container đang tồn tại.
- Thêm ephemeral container vào Pod.
- Tạo một bản sao Pod với image/config được sửa để chẩn đoán.
- Tạo Pod debug gắn vào node.
- Port-forward tới endpoint nội bộ.
- Copy logs/core dumps/files ra môi trường điều tra.

Mỗi cách có một trust boundary khác nhau; policy phải ghi rõ thao tác nào được phép và ai có quyền.

## 3. Luồng thực thi: từ kubectl tới process trong container

Một lệnh `kubectl exec` không đơn giản là SSH vào container. Client gửi yêu cầu tới Kubernetes API server; API server xác thực, ủy quyền và thiết lập kết nối streaming tới kubelet/runtime theo giao thức và phiên bản hỗ trợ.

```mermaid
sequenceDiagram
    participant User as Operator / kubectl
    participant API as Kubernetes API Server
    participant Auth as AuthN / RBAC
    participant Kubelet as Node Kubelet
    participant CRI as Container Runtime
    participant Proc as Container Process
    User->>API: Request pods/exec (namespace, Pod, container, command)
    API->>Auth: Authenticate and authorize subresource
    Auth-->>API: Allow / Deny
    alt Denied
      API-->>User: Forbidden
    else Allowed
      API->>Kubelet: Streaming exec request
      Kubelet->>CRI: Exec in target container
      CRI->>Proc: Create process / attach streams
      Proc-->>User: stdout/stderr and optional stdin
    end
```

Sơ đồ là mô hình logic. Chi tiết transport/streaming thay đổi theo Kubernetes version, client và runtime; không nên suy ra API server lưu toàn bộ terminal session chỉ vì nó xử lý request.

### 3.1. Những điểm kiểm soát

- **Authentication:** user/service account/identity provider là ai?
- **Authorization:** có quyền trên namespace, Pod và subresource không?
- **Admission:** request tạo/sửa Pod hoặc ephemeral container có thỏa policy không? Admission không nhất thiết kiểm soát mọi lệnh exec như một command allowlist.
- **API audit:** ai gọi subresource, thời điểm, resource, verb, source metadata và response status.
- **Kubelet/runtime authorization:** node chỉ nên nhận yêu cầu từ control plane/identity được cấu hình.
- **Linux/container security:** UID/GID, capabilities, seccomp, LSM, namespaces, mounts và process permissions giới hạn hậu quả.
- **Session accountability:** ghi lý do, người phê duyệt, thời lượng và nội dung phiên nếu hệ thống có giải pháp recording phù hợp.

### 3.2. Không nhầm exec với SSH

Container không nhất thiết chạy SSH daemon; `kubectl exec` dùng Kubernetes API và runtime integration. Cài SSH daemon vào mọi application image để vận hành thường làm tăng attack surface, thêm credentials/ports và khó kiểm soát hơn.

### 3.3. Quyền API và quyền trong container là hai lớp

RBAC quyết định operator có thể yêu cầu exec vào Pod hay không. Sau khi được phép, Linux UID, capabilities, mount flags và process permissions quyết định operator có thể làm gì trong container. Một Pod chạy non-root vẫn có thể chứa dữ liệu nhạy cảm mà UID ứng dụng đọc được.

## 4. Exec và attach trong Docker/container runtime

### 4.1. Docker exec

`docker exec` tạo process mới trong container đang chạy. Ví dụ trong lab:

```bash
# Chỉ chạy với container lab do bạn quản lý.
docker exec -it demo-app sh
```

Nếu image không có `sh`, lệnh thất bại. Không thêm shell/debug utilities vào production image chỉ để thuận tiện; có thể dùng ephemeral debug environment có kiểm soát.

### 4.2. Docker attach

`docker attach` kết nối tới standard streams của process chính trong container. Tùy stdin/TTY, thao tác có thể gửi input hoặc tương tác với process. Detach khỏi client không nhất thiết dừng container; hành vi phím detach phụ thuộc client/configuration.

### 4.3. Containerd/CRI

Trong Kubernetes, người vận hành thường dùng Kubernetes API thay vì gọi containerd trực tiếp. Runtime có thể cung cấp exec/attach qua CRI hoặc runtime API; quyền trực tiếp tới socket/containerd endpoint thường vượt qua các quy trình RBAC ở API server nếu người dùng có thể truy cập node.

### 4.4. Runtime socket là quyền quản trị

Các socket như Docker daemon socket hoặc containerd socket có thể cho phép tạo container, mount host paths, inspect process hoặc thay đổi runtime state tùy daemon configuration. **Không mount socket quản trị vào application Pod.**

Ai có quyền ghi vào Docker socket thường có khả năng đạt quyền rất cao trên host. Với containerd, phạm vi chính xác phụ thuộc socket, namespace, plugins và authorization; vẫn phải coi quyền truy cập trực tiếp là privileged administrative access.

## 5. Kubernetes `pods/exec`: quyền RBAC và giới hạn của nó

Kubernetes RBAC có thể cấp quyền cho resource subresource. Ví dụ một request exec gắn với resource `pods/exec` trong namespace cụ thể.

### 5.1. Quyền đọc Pod không tự bao gồm exec

Một Role có `get/list` trên `pods` không mặc nhiên cho phép `create` trên `pods/exec`. Tuy nhiên, người dùng có thể có quyền từ nhiều RoleBinding/ClusterRoleBinding; phải xem **effective permissions**, không chỉ một YAML Role.

### 5.2. Ví dụ Role chỉ đọc thông tin và logs

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-observer
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

Role này minh họa đọc Pod metadata và logs. Nó không cấp `pods/exec`, `pods/attach`, `pods/portforward`, `pods/ephemeralcontainers` hoặc quyền sửa Pod. Cần nhớ logs vẫn có thể chứa secrets/PII; RBAC đọc logs cũng là quyền truy cập dữ liệu.

### 5.3. Ví dụ Role exec giới hạn namespace

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: timeboxed-workload-exec
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/exec"]
    verbs: ["create"]
```

Đây chỉ là Role-level permission; nó không tự giới hạn theo command, container name, Pod label, thời lượng hay session reason. Một số client/transport/version có thể dùng request method khác; cần kiểm tra hành vi thực tế của Kubernetes version/client và audit authorization, nhưng không mở rộng verbs tùy tiện để chữa lỗi.

### 5.4. RBAC không phải command allowlist

Nếu user được phép exec, RBAC không thể chỉ định “được chạy `date` nhưng không được chạy `sh`” theo cơ chế Role thông thường. Để giới hạn command cần một lớp kiểm soát chuyên biệt (access gateway/command broker/OPA-integrated workflow/runtime control) và phải đánh giá khả năng bypass. Không tuyên bố `pods/exec` permission là quyền chỉ đọc.

### 5.5. Không thể suy scope chính xác chỉ từ Role

Role namespace-scoped giảm phạm vi so với ClusterRole, nhưng nếu cùng user có quyền rộng qua ClusterRoleBinding hoặc cloud IAM, effective access vẫn có thể rộng. Kiểm tra cả groups, ServiceAccounts, impersonation, aggregation và bindings.

## 6. Các subresources khác cần quản lý cùng exec

| Subresource/API | RBAC resource thường gặp | Tại sao nhạy cảm? |
|---|---|---|
| Exec | `pods/exec` | Chạy process tùy ý trong container theo quyền runtime |
| Attach | `pods/attach` | Kết nối stdin/stdout/stderr process hiện hữu |
| Port forward | `pods/portforward` | Tạo tunnel tới port trong Pod |
| Logs | `pods/log` | Đọc nội dung app log, có thể chứa secret/PII |
| Ephemeral containers | `pods/ephemeralcontainers` | Thêm container debug vào Pod |
| Pod proxy | `pods/proxy` | Truy cập endpoint của Pod qua API proxy |
| Node proxy | `nodes/proxy` | Truy cập kubelet API/endpoint node, quyền rất nhạy cảm |
| Pod update/patch | `pods` | Thay image/command/volumes/security context tùy quyền |
| Secrets | `secrets` | Đọc credential được lưu trong namespace |
| ServiceAccount token | Token request/API tùy cấu hình | Có thể cấp identity workload |
| Node access | SSH/SSM/cloud console | Có thể vượt qua kiểm soát ở API layer |

### 6.1. Attach có thể thay đổi ứng dụng

Nếu process chính nhận stdin commands, attach có thể gửi lệnh hoặc input ảnh hưởng trạng thái. Không cấp attach cho workload chỉ vì operator muốn xem output; logs thường là lựa chọn ít quyền hơn.

### 6.2. Port-forward không phải quyền vô hại

Port-forward có thể mở tunnel tới admin interface, database, metrics endpoint hoặc service chỉ intended cho internal clients. Người dùng có thể tiếp cận endpoint mà network policy/ingress không expose cho họ trực tiếp. Cần audit, hạn namespace/Pod và policy về đích/port nếu công cụ hỗ trợ.

### 6.3. `pods/proxy` và `nodes/proxy`

Quyền proxy có thể mở đường tới API/endpoint của workload hoặc kubelet. Đặc biệt `nodes/proxy` rất nhạy cảm vì kubelet API có thể cung cấp chức năng quản trị container trên node. Không cấp cho user ứng dụng hoặc observability role; xem xét như quyền node administration.

### 6.4. `pods/ephemeralcontainers`

Thao tác thêm ephemeral container thường cần update/patch subresource `pods/ephemeralcontainers` cùng các quyền đọc Pod. Đây là quyền debug mạnh; policy phải kiểm image, identity, security context, target container và thời gian tồn tại. RBAC không đủ để giới hạn mọi trường trong container spec.

## 7. Ephemeral containers: debug có kiểm soát

Ephemeral container cho phép thêm container tạm vào một Pod đang chạy để chẩn đoán khi application image thiếu shell/tools. Đây là lựa chọn hữu ích trong môi trường distroless, nhưng không nên coi là quyền ít rủi ro.

### 7.1. Đặc điểm

- Được thêm qua subresource `ephemeralcontainers`.
- Không dùng như sidecar lâu dài; có lifecycle và giới hạn riêng.
- Không thể xóa/đổi tùy ý một ephemeral container đã thêm theo cách giống container thường.
- Không được thiết kế để khai báo ports, probes và resource requests/limits như container thường theo cùng cách.
- Có thể chia sẻ process namespace/target process tùy Pod/runtime support và cách tạo debug container.
- SecurityContext và profile phải được xem xét; không mặc định ephemeral container được cách ly đúng chỉ vì nó là “debug”.

Cần kiểm Kubernetes version, CRI/runtime và công cụ debug đang dùng; chi tiết hỗ trợ có thể khác.

### 7.2. Quy tắc an toàn

1. Chỉ dùng image debug từ registry allowlist, pinned digest và được scan/ký.
2. Dùng user non-root nếu có thể; không bật privileged theo thói quen.
3. Không mount host filesystem hoặc socket nếu không có nhu cầu và phê duyệt đặc biệt.
4. Chỉ target process namespace khi điều tra cần thiết.
5. Không đưa secret vào command line hoặc env.
6. Ghi Pod UID, image digest, debug image digest, user, ticket và thời gian.
7. Sau phiên, lưu evidence và đánh giá cần recreate Pod để loại ephemeral container hay không; không giả định xóa ephemeral container đơn giản.

### 7.3. Ví dụ debug image được duyệt (mang tính mô tả)

```bash
# Placeholder; chỉ dùng namespace lab và image debug đã được duyệt.
kubectl debug -n training pod/orders-7d9c \
  --image=registry.example.invalid/approved/debug-tools@sha256:<debug-image-digest> \
  --target=orders
```

Cú pháp `--target` và khả năng target process namespace phụ thuộc runtime. Lệnh trên không tự bảo đảm debug container non-root/ít quyền; phải kiểm manifest ephemeral container và policy trước khi thực hiện.

### 7.4. Debug bằng bản sao Pod

`kubectl debug --copy-to` có thể tạo một bản copy để thử thay đổi command/image/config. Cách này giảm ảnh hưởng tới Pod production ban đầu nhưng vẫn cần kiểm dữ liệu/volumes/secrets mà Pod copy có thể truy cập. Một bản sao có thể giữ lại quyền hoặc mounts nguy hiểm nếu không loại bỏ.

## 8. Node debugging và quyền host

Debug node thường mạnh hơn debug một container ứng dụng vì có thể tiếp cận tài nguyên ở cấp host.

### 8.1. Các năng lực có thể xuất hiện

Tùy profile/cấu hình, Pod debug node có thể dùng host namespaces hoặc mount filesystem host dưới một đường dẫn như `/host`. Một số profile debug có thể chạy privileged để hỗ trợ chẩn đoán sâu.

### 8.2. Rủi ro

- Đọc host files, kubelet configuration, logs, runtime metadata.
- Truy cập container runtime socket hoặc credentials trên node nếu được mount/đọc.
- Tác động process/network namespaces.
- Thay đổi host filesystem hoặc runtime state.
- Tiếp cận dữ liệu từ nhiều workloads cùng node.
- Vượt ranh giới giữa namespace workload và hạ tầng cluster.

### 8.3. Điều kiện sử dụng

- Phê duyệt từ SRE/platform security hoặc incident commander.
- Chỉ node/cluster cụ thể và thời hạn cụ thể.
- Debug image đã ký, digest pinned, toolchain tối thiểu.
- Privileged/hostPID/hostNetwork/hostPath chỉ bật theo nhu cầu và change record.
- Session recording hoặc terminal gateway nếu có.
- Bảo toàn logs/evidence; không sửa node trong điều tra read-only nếu chưa có lệnh containment.
- Sau khi xong, remove debug Pod, thu hồi identity, xác minh host state và rotate secrets nếu có dấu hiệu lộ.

## 9. Port-forward và copy file: đường dữ liệu thường bị quên

### 9.1. Port-forward

Một lệnh như:

```bash
# Lab only; local port được forward tới Pod trong namespace được phép.
kubectl -n training port-forward pod/orders-debug 18080:8080
```

có thể làm một endpoint nội bộ có thể truy cập từ máy operator. Endpoint đó có thể không được expose qua Ingress nhưng vẫn chứa admin API hoặc metrics. Không port-forward vào database/admin endpoint nếu không có ticket và mục đích rõ.

### 9.2. Copy file

`kubectl cp` truyền file giữa local và container; implementation thường cần `tar` trong container. Nếu tar không có, copy có thể thất bại hoặc yêu cầu cách khác. Về an ninh, thao tác copy có thể:

- Đưa binary/script vào container.
- Lấy config, database dump, logs hoặc secret-bearing files ra ngoài.
- Ghi đè application files và thay đổi trạng thái runtime.
- Tạo bản sao dữ liệu vượt khỏi retention/access policy.

Không dùng `kubectl cp` như công cụ export secrets hoặc dữ liệu khách hàng ngoài quy trình được duyệt.

### 9.3. Tách quyền đọc logs khỏi quyền copy/exec

Operator chỉ cần biết ứng dụng lỗi ở đâu có thể dùng logs/metrics/traces. Nếu cần file, cung cấp cơ chế evidence collection riêng, giới hạn file path/retention và redaction. Không cấp exec để giải quyết mọi nhu cầu observability.

## 10. Docker daemon và container runtime socket

### 10.1. Vì sao socket nguy hiểm?

Docker daemon thường có quyền thao tác container và host resources. Một client có thể yêu cầu daemon tạo container mới với mounts/privileges tùy daemon configuration. Vì vậy access tới Docker socket thường tương đương quyền quản trị host rất cao.

Containerd socket và CRI endpoints cũng là administrative interfaces; quyền chính xác phụ thuộc daemon/plugins/authorization. Không mount vào workload để “tiện deploy” hoặc “để sidecar quản lý container”.

### 10.2. Những anti-pattern cần loại bỏ

- Mount `/var/run/docker.sock` vào app container.
- Mount containerd/CRI socket vào monitoring agent có quyền ghi rộng.
- Cho phép developer truy cập socket trên production nodes.
- Chạy Docker-in-Docker privileged trong runner không cô lập.
- Dùng hostPath socket như cách né Kubernetes RBAC.
- Cấp quyền `sudo`/group docker cho user không phải node admin.

### 10.3. Phương án thay thế

- Dùng remote build service/BuildKit endpoint có auth và isolation.
- Dùng Kubernetes API với scoped permissions.
- Dùng metrics/logs/runtime security agent qua interface read-only khi có thể.
- Tách builder nodes khỏi production nodes.
- Dùng node management access qua bastion/SSM/JIT access có audit.
- Không để app workload quản lý lifecycle của container khác nếu không có yêu cầu kiến trúc đã review.

## 11. RBAC: thiết kế quyền theo nhiệm vụ thay vì theo chức danh chung

Một ma trận RBAC nên phản ánh **nhiệm vụ cụ thể**:

| Vai trò | Quyền cần thiết thường gặp | Không mặc định cần |
|---|---|---|
| Observer | Pods get/list/watch, pods/log get | exec, attach, portforward |
| Application operator | Xem trạng thái, logs, rollout qua deployment workflow | secrets get, nodes/proxy, cluster-admin |
| On-call debugger | Exec/attach/port-forward giới hạn namespace và thời hạn | Secret read, Pod patch, node proxy |
| Debug approver | Phê duyệt request, không nhất thiết tự exec | Cluster admin |
| Platform/node admin | Node access qua JIT/bastion theo sự cố | Dùng credential này cho ứng dụng |
| Security auditor | Audit events, policy, access reports | Exec vào workload |
| Registry/CI operator | Build/publish permissions đúng repository | Node shell, Kubernetes secrets rộng |

### 11.1. Role đọc logs và Role exec phải tách

Role `workload-observer` ở phần trước chỉ cho đọc Pod và logs. Khi cần exec, tạo Role khác, binding theo group có owner và expiry. Tách như vậy giúp reviewer thấy quyền tương tác là ngoại lệ, không phải mặc định của mọi operator.

### 11.2. Ví dụ Role cho attach và port-forward trong namespace lab

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: limited-debug-access
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/attach", "pods/portforward"]
    verbs: ["create"]
```

Đây là ví dụ quyền ở mức namespace. Port-forward có thể tiếp cận nhiều Pod trong namespace tùy request; Role không giới hạn được destination port hoặc business reason. Cần kiểm thử effective permission và kết hợp access workflow/policy khác.

### 11.3. Quyền thêm ephemeral container

Một Role có thể cấp quyền cập nhật subresource:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: ephemeral-debug-editor
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/ephemeralcontainers"]
    verbs: ["update", "patch"]
```

Không cấp quyền này cho mọi on-call mặc định. Thao tác thêm container có thể mang image, command, security context và target configuration do caller chỉ định; admission/policy phải kiểm các thuộc tính phù hợp.

### 11.4. RoleBinding là một nửa của quyền

Role chỉ định operations; RoleBinding gán Role cho user/group/ServiceAccount. Effective permission còn chịu ảnh hưởng ClusterRoleBindings, các bindings khác và external authorizer. Luôn audit **mọi binding** liên quan đến nhóm được cấp exec.

### 11.5. RBAC không có explicit deny

Kubernetes RBAC chủ yếu là additive: một RoleBinding khác có thể cấp thêm quyền. Xóa một binding không bảo đảm quyền mất nếu user vẫn nhận quyền qua group khác hoặc cluster-level binding. Kiểm lại effective access sau mỗi thay đổi.

## 12. Kiểm tra effective permission trước khi cấp

### 12.1. kubectl auth can-i

Các lệnh sau chỉ kiểm tra quyền của identity hiện tại trong namespace lab:

```bash
kubectl auth can-i get pods -n training
kubectl auth can-i get pods/log -n training
kubectl auth can-i create pods/exec -n training
kubectl auth can-i create pods/attach -n training
kubectl auth can-i create pods/portforward -n training
kubectl auth can-i patch pods/ephemeralcontainers -n training
```

Kết quả là một câu trả lời authorization tại thời điểm kiểm tra, không phải session approval hoặc chứng minh tất cả đường truy cập đều bị khóa.

### 12.2. Kiểm tra một user/group khác

Với quyền impersonation phù hợp, administrator có thể kiểm tra quyền giả lập:

```bash
kubectl auth can-i create pods/exec \
  -n training --as=alice@example.invalid
```

Không cấp quyền impersonation chỉ để mọi người tự kiểm quyền người khác. Impersonation là quyền nhạy cảm và cần audit.

### 12.3. Kiểm tra danh sách quyền

```bash
kubectl auth can-i --list -n training
```

Lệnh có thể giúp quan sát quyền hiệu lực trong phạm vi được hỗ trợ; kết quả không thay việc rà soát toàn bộ RoleBindings/ClusterRoleBindings, group mappings, external authorizers và quyền cloud control plane.

### 12.4. Không coi can-i no là không có đường vòng

Một user có thể có quyền node/SSH, cloud console, proxy, impersonation hoặc runtime socket bên ngoài Kubernetes RBAC. Threat model phải bao gồm các control planes thực sự được sử dụng.

## 13. Audit: ghi nhận ai đã mở phiên và truy cập tài nguyên nào

Kubernetes API audit là nền tảng để theo dõi request quản trị. Audit event thường cung cấp thông tin như:

- Timestamp và stage của request.
- User, groups và authentication context.
- Verb, request URI và resource/subresource.
- Namespace, Pod/resource name khi có.
- Source IP, user agent.
- Response status/code.
- Audit annotations và policy metadata nếu được cấu hình.

### 13.1. Ví dụ audit policy ở mức Metadata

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
          - pods/portforward
          - pods/ephemeralcontainers
  - level: Metadata
    resources:
      - group: ""
        resources:
          - pods
    verbs: ["create", "update", "patch", "delete"]
```

Đây là ví dụ policy fragment. Audit policy thực tế cần kết hợp các rule hiện có, thứ tự match và cấu hình audit backend/retention; đừng thay toàn bộ policy cluster bằng fragment mà chưa review. `Metadata` giúp ghi ai/đã gọi resource nào mà không chủ đích lưu toàn bộ body.

### 13.2. Audit không đồng nghĩa session recording

Một event API audit có thể chứng minh user gọi `pods/exec` vào Pod ở thời điểm nào. Nó **không mặc nhiên ghi đầy đủ nội dung terminal stream, stdout/stderr hoặc mọi thao tác bên trong process**. Streaming upgrade và transport/runtime khác nhau; phải kiểm thử theo phiên bản và cấu hình.

Nếu cần session recording, dùng access gateway/recording proxy hoặc giải pháp chuyên biệt đã review; xác định rõ phạm vi capture, encryption, retention, privacy và quyền đọc bản ghi.

### 13.3. Cẩn thận với command trong request URI

Request exec có thể mang command/arguments qua query parameters trong request URI. Audit backend có thể lưu request URI theo cấu hình. Vì vậy không truyền password, token, private key hoặc secret values trong command arguments; chúng có thể xuất hiện trong process metadata, shell history, audit, tracing hoặc logs.

### 13.4. Những trường nên correlation

| Trường | Mục đích |
|---|---|
| User/subject/groups | Ai yêu cầu |
| Namespace/Pod name/UID | Workload nào |
| Container name | Container nào trong Pod |
| Image digest | Artifact nào đang chạy |
| Verb/subresource | exec, attach, port-forward, update ephemeral |
| Source IP/user agent | Nguồn client |
| Request/response timestamps | Thời lượng ở mức API |
| Change/ticket/approval ID | Vì sao được truy cập |
| Session ID/gateway ID | Liên kết recording nếu có |
| Result/status | Allowed, denied, failed |

Không phải tất cả trường đều có sẵn trong một audit event; có thể cần enrich từ deployment inventory/access broker. Không ghi secret value để tạo correlation key.

## 14. Session recording và trách nhiệm của người vận hành

### 14.1. Khi nào cần recording?

Đối với production có dữ liệu nhạy cảm hoặc quyền đặc biệt, tổ chức có thể yêu cầu recording cho break-glass/node administration hoặc session có khả năng thay đổi trạng thái. Với thao tác đọc logs thông thường, recording toàn màn hình có thể không cần thiết.

### 14.2. Recording phải được thiết kế an toàn

- Xác định người được thông báo và phạm vi recording theo policy/quy định.
- Mã hóa bản ghi khi lưu và khi truyền.
- Hạn người có thể xem/xuất/xóa.
- Có retention/hold phù hợp.
- Ghi audit mọi lần truy cập bản ghi.
- Redact secret values/PII khi khả thi.
- Không dùng recording thay cho MFA, authorization hoặc least privilege.
- Không lưu nội dung session vô thời hạn.

### 14.3. Nếu không thể record terminal content?

Tối thiểu phải ghi session metadata: user, approver, reason, ticket, Pod UID/image digest, command class nếu quan sát được, start/end, source IP và outcome. Với lệnh rủi ro cao, cân nhắc command broker có allowlist hoặc workflow chẩn đoán thay thế.

### 14.4. Accountability không phải đổ lỗi

Mục đích là xác định **ai, khi nào, vì sao, vào đâu và làm gì ở mức evidence có thể thu thập**, hỗ trợ điều tra và giảm quyền dùng chung. Không dùng tài khoản shared `ops` cho interactive sessions; mỗi người phải xác thực bằng identity riêng.
## 15. JIT và break-glass access

**Just-in-time (JIT)** cấp quyền đúng lúc và tự hết hạn; **break-glass** là đường truy cập khẩn cấp khi quy trình bình thường không đáp ứng sự cố.

### 15.1. Quy trình JIT tham khảo

1. Operator mở access request với workload/namespace/node cụ thể.
2. Ghi incident/change ID, lý do, hành động dự kiến và thời gian.
3. Owner/approver độc lập đánh giá.
4. Identity provider/PAM cấp group/role hoặc short-lived credential.
5. Access gateway ghi session metadata/recording theo policy.
6. Operator thực hiện trong phạm vi được duyệt.
7. Access tự hết hạn/revoke; xác minh effective permission đã mất.
8. Review logs, session, data transfer và runtime state.

### 15.2. Điều kiện break-glass

- Có người/role được chỉ định trước.
- Có MFA/hardware-backed authentication nếu hệ hỗ trợ.
- Credential độc lập, bảo vệ và kiểm kê.
- Hạn quyền và thời gian tối thiểu.
- Alert ngay khi sử dụng.
- Post-incident review bắt buộc.
- Không dùng break-glass để tránh change approvals thường lệ.

### 15.3. Khi approval service bị outage

Một break-glass path phải được thiết kế và diễn tập trước; không nên phát sinh “mật khẩu chung trong wiki”. Có thể dùng sealed emergency credentials hoặc provider recovery mechanism theo policy, nhưng cần kiểm soát custody, checkout, audit và rotation sau sử dụng.

### 15.4. Revoke không chỉ là đóng terminal

Sau JIT, thu hồi group/role/credential và kiểm tra effective permissions. Một access token đã phát hành hoặc session đang mở có thể còn hiệu lực tùy hệ thống; cần xác minh revocation/session termination semantics.

## 16. Giới hạn command và session duration

RBAC tiêu chuẩn không có field để giới hạn `pods/exec` theo:

- Command được phép.
- Argument hoặc shell built-in.
- Container name.
- Số phút session.
- Số phiên đồng thời.
- File path có thể đọc/ghi.
- Network destination mà process mới được phép gọi.

### 16.1. Lớp kiểm soát bổ sung

Có thể dùng:

- Access gateway/command broker với allowlist command và policy.
- Short-lived identity/RoleBinding tự động hết hạn.
- Admission policy cho ephemeral container spec.
- Runtime security policies giám sát process/network/file activity.
- NetworkPolicy/egress controls và service authorization.
- Read-only root filesystem, non-root, drop capabilities và seccomp.
- Node isolation và không mount runtime sockets.

Mỗi lớp có giới hạn và khả năng bypass; kiểm thử cả đường exec, attach, ephemeral, port-forward, node access và cloud console.

### 16.2. Shell không phải command duy nhất

Nếu allowlist cho `sh`, `bash`, `python`, `node`, `busybox` hoặc một binary có thể đọc file/thực thi process, command restriction có thể bị bypass. Thiết kế command broker cần hiểu semantics của binary và không coi string matching đơn giản là sandbox.

### 16.3. Hạn thời gian bằng workflow, không phải hy vọng operator logout

TTL của identity/RoleBinding và gateway session có thể giảm thời gian phơi bày. Nhưng session đã mở có thể không bị đóng tự động khi binding bị xóa; phải test và có quy trình terminate active streams khi sự cố yêu cầu.

## 17. Secrets và dữ liệu có thể bị truy cập qua phiên debug

Một operator exec vào container có thể đọc mọi file mà process identity có quyền đọc, gồm secret mounts hoặc config. RBAC `pods/exec` không tự che secrets khỏi người được exec.

### 17.1. Những nguồn dữ liệu cần xét

- Environment variables.
- Secret volumes/projected service account tokens.
- Application config files.
- Process arguments và `/proc` metadata tùy namespace/permissions.
- Mounted sockets/credentials.
- Writable volumes, shared PVCs và temporary files.
- Logs, heap dumps, core dumps.
- Metadata service endpoints nếu network/identity policy cho phép.

### 17.2. Nguyên tắc giảm phơi bày

- Chỉ mount secret vào đúng container cần dùng.
- Dùng workload identity/short-lived credentials.
- Hạn chế service account permissions và disable automount khi không cần theo cấu hình phù hợp.
- Tránh lưu secret trong env nếu cơ chế file/agent an toàn hơn và ứng dụng hỗ trợ.
- Không mount Docker/containerd sockets vào app.
- Dùng non-root, read-only root filesystem, drop capabilities.
- Hạn egress và metadata endpoint access.
- Redact logs và không in environment trong debug.

### 17.3. Không đưa secret vào command line

Lệnh dạng `tool --password=...` có thể lộ trong shell history, audit request URI, process listings hoặc terminal recording. Dùng secret manager/credential file/FD mechanism phù hợp, tránh đưa raw values qua command arguments.

### 17.4. Nếu nghi secret đã bị đọc

Đánh giá scope theo những secrets mà process identity có thể đọc được; rotate/revoke credential theo issuer, kiểm access logs, tìm file copies và xác định data egress. Không kết luận “chỉ exec thôi nên không lộ dữ liệu”.
## 18. Process identity và Linux isolation sau exec

Khi process mới được tạo trong container, nó thường chịu security context/runtime restrictions của container hoặc các giới hạn tương ứng; chi tiết có thể khác theo runtime và process namespace. Các control quan trọng:

| Control | Tác dụng | Giới hạn |
|---|---|---|
| `runAsNonRoot` / UID | Tránh mặc định root trong container | UID vẫn có thể đọc dữ liệu app được cấp |
| `allowPrivilegeEscalation: false` | Chặn một số đường tăng quyền qua exec semantics | Không thay drop capabilities/LSM |
| `capabilities.drop: ["ALL"]` | Giảm Linux capabilities | App có thể cần add capability cụ thể |
| seccomp | Giới hạn syscalls | Cần profile phù hợp và test |
| AppArmor/SELinux | Mandatory access control | Cần host/runtime policy support |
| `readOnlyRootFilesystem` | Hạn ghi root filesystem | Writable volumes vẫn có thể bị sửa |
| Read-only mounts | Hạn sửa dữ liệu mount | Không ngăn đọc dữ liệu |
| PID/user namespaces | Cô lập process/user IDs | Phụ thuộc cấu hình/runtime/kernel |

### 18.1. Non-root không thay authorization

Một operator exec với process user non-root vẫn có thể thực hiện hành động trong phạm vi quyền user đó. Nếu container chạy root, quyền hostPath hoặc capabilities cao, rủi ro lớn hơn. Kiểm cả `securityContext`, mounts và host configuration.

### 18.2. Read-only root filesystem không phải read-only toàn bộ

Volume mounts có thể vẫn writable. Debug có thể thay đổi file trên PVC/emptyDir hoặc shared volume nếu user được phép. Xác định chính xác nơi có thể ghi và liệu thay đổi có persist sau restart.

### 18.3. Seccomp và LSM là lớp hạn chế, không phải session authorization

Chúng giới hạn syscall/access của process nhưng không quyết định operator nào được mở exec. Cần kết hợp RBAC/PAM và runtime security.

## 19. Pod configuration giúp giảm nhu cầu truy cập tương tác

Một workload dễ quan sát thường ít cần shell production hơn.

- Structured logs với correlation IDs và redaction.
- Metrics/health endpoints không lộ thông tin nhạy cảm.
- Distributed tracing với sampling/PII policy.
- Debug endpoints tắt trong production hoặc được authn/authz.
- Diagnostic bundle tạo theo quy trình, không cần copy file thủ công.
- Startup/config validation và readiness details đủ hữu ích.
- Remote profiling chỉ bật qua approved workflow, có auth và TTL.

### 19.1. Debug image riêng

Nếu application image distroless, có thể dùng debug image được build/pin/scan/ký riêng. Đảm bảo debug image không mang thêm quyền/mounts không cần và không được deploy như application image bình thường.

### 19.2. Không bật debug mode lâu dài

Debug mode có thể mở verbose logging, stack traces, admin routes hoặc interactive consoles. Dùng feature flag có expiry, access restrictions và audit; sau sự cố phải xác minh đã tắt.

### 19.3. Observability có thể giảm đặc quyền

Khi operator cần xem trạng thái qua dashboards, metrics và sanitized logs, không cần cấp exec cho mọi người. Tách read-only observability access khỏi runtime administration.

## 20. Kiểm soát đường truy cập ngoài Kubernetes API

Kubernetes RBAC không phải toàn bộ hệ thống quản trị.

| Đường truy cập | Rủi ro | Kiểm soát |
|---|---|---|
| Cloud provider console/SSM | Có thể vào node hoặc sửa cluster | IAM JIT, MFA, session logs |
| SSH/bastion | Shell trên node | Per-user accounts, short-lived cert, recording |
| Docker/containerd socket | Quản trị runtime/host | Không mount cho workload; socket ACL |
| Kubelet API | Quản trị node/container | TLS/authn/authz, firewall, không cấp `nodes/proxy` rộng |
| CI/CD runner | Có thể deploy/exec theo token | Scoped identities, protected workflows |
| GitOps controller | Có quyền tạo/sửa Pod | Policy, repo protection, audit |
| Registry console | Có thể thay image/tag | Publisher roles, digest protection |
| Cloud debug/managed service tools | Có thể truy cập process/node | Audit, approval, JIT |
| Host agents | Có thể inspect process/files | Read-only interfaces, least privilege |

**Đường vòng cần được kiểm:** một người không có quyền `pods/exec` nhưng có quyền sửa Deployment để chạy một image/command khác vẫn có thể đạt hiệu quả tương tự. Quyền tạo/sửa workload, patch ephemeral containers và node administration cần được quản lý cùng nhau.
## 21. Threat model cho exec, attach và debug

Xây threat model theo **actor → permission → target → capability → data → persistence → evidence**.

| Actor | Quyền/đường vào | Hậu quả có thể | Control trọng tâm |
|---|---|---|---|
| Developer thường | Quyền pods/exec production | Đọc secrets, sửa file, gọi internal API | Remove default exec, JIT approval |
| Compromised CI identity | Patch Deployment/create Pod | Chạy image/command do attacker chọn | Protected workflows, admission, GitOps review |
| Malicious namespace user | Quyền pods/ephemeralcontainers | Thêm debug image và target process | Restrict subresource, image allowlist, policy |
| Operator bị đánh cắp account | Port-forward/exec | Truy cập admin endpoints, exfiltrate data | MFA, JIT, session audit |
| Node administrator | SSH, SSM, nodes/proxy | Tiếp cận nhiều containers/host data | Bastion/JIT, node isolation, recording |
| Compromised Pod | Runtime socket/hostPath | Thao tác runtime hoặc host | No socket mounts, hostPath controls |
| Insider | Shared admin credential | Khó attribution, truy cập không duyệt | Individual identity, PAM, audit |

### 21.1. Ranh giới quan trọng

- **Namespace boundary:** Role namespace-scoped không tự cô lập host/node.
- **Container boundary:** exec vào một container không tự giới hạn secrets khác nếu chúng được mount/chia sẻ.
- **Pod boundary:** ephemeral container có thể target process namespace hoặc chia sẻ Pod network.
- **Node boundary:** privileged debug/host mounts có thể vượt ranh giới Pod.
- **Control-plane boundary:** quyền sửa Pod/Deployment hoặc impersonate có thể thay thế đường exec trực tiếp.
- **Data boundary:** logs, dumps, files và port-forward có thể đưa dữ liệu ra khỏi hệ thống.

### 21.2. Câu hỏi threat modeling

1. Ai có thể yêu cầu session và ai có thể approve chính yêu cầu của mình?
2. User có thể tự tạo Pod hoặc thay image để có quyền khác không?
3. Có thể gọi kubelet API trực tiếp hay truy cập runtime socket không?
4. Secrets nào process target đọc được?
5. Có đường egress tới metadata, database hoặc control plane không?
6. Có thể copy file qua port-forward, logs, cp hoặc network không?
7. Audit có thể nối user với Pod UID và image digest không?
8. Khi thu hồi role, session đã mở có bị terminate không?

## 22. Các đường vòng cần rà soát cùng quyền exec

Không chỉ kiểm tra quyền pods/exec. Những quyền sau có thể tạo khả năng tương đương hoặc mạnh hơn:

- Quyền create trên pods có thể cho phép tạo workload mới; admission và Pod Security policy quyết định mức quyền của Pod.
- Quyền patch/update Deployment, StatefulSet, DaemonSet hoặc Job có thể đổi image, command, volumes, service account và security context.
- Quyền create trên pods/portforward mở đường tới endpoints nội bộ.
- Quyền update/patch trên pods/ephemeralcontainers cho phép thêm container chẩn đoán.
- Quyền get trên secrets có thể đọc credential trực tiếp.
- Quyền create trên serviceaccounts/token có thể xin token theo quyền được cấp và cấu hình.
- Quyền nodes/proxy, SSH hoặc cloud SSM có thể mở đường quản trị node.
- Quyền impersonate có thể dùng identity khác nếu authorization cho phép.
- GitOps/CI credentials có thể thay manifest rồi để controller triển khai.

### 22.1. Kiểm quyền tạo workload

Người không có exec nhưng có thể tạo Pod privileged, mount hostPath hoặc sử dụng ServiceAccount mạnh có thể đạt mức truy cập tương đương hoặc vượt exec. Kiểm tra Pod Security Admission, policy engine, namespace defaults, allowed registries và service account assignment.

### 22.2. Tách quyền đọc secret

Không cấp secrets get/list/watch cho operator chỉ cần xem logs. Việc tạo Pod trong namespace có thể tạo ra các cách gián tiếp tiêu thụ Secret theo Pod spec; admission/policy và quyền tạo workload phải được xem cùng nhau.

### 22.3. Quyền impersonation và service account

Không cấp impersonation hoặc quyền tạo token rộng cho debugging convenience. Nếu cần, scope theo user/service account cụ thể và audit cả actor gốc lẫn identity được impersonate.

## 23. Pod Security và runtime policy hỗ trợ kiểm soát debug

Pod Security Standards có các mức như Privileged, Baseline và Restricted. Chúng giúp kiểm soát cấu hình Pod, nhưng **không thay RBAC và quy trình JIT**.

### 23.1. Các thuộc tính cần review khi thêm debug container

- privileged có được bật không?
- allowPrivilegeEscalation có bị bật không?
- runAsUser/runAsNonRoot là gì?
- Capabilities có bị add ngoài nhu cầu không?
- Host namespaces (hostPID, hostNetwork, hostIPC) có được dùng không?
- Có hostPath, runtime socket hoặc mount sensitive volumes không?
- Image có thuộc registry allowlist, digest pinned và signature verified không?
- Seccomp/AppArmor/SELinux profile có được áp dụng không?
- Debug container có quyền truy cập network/service credentials gì?

### 23.2. Ví dụ securityContext cho debug container (mang tính minh họa)

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop:
      - ALL
  seccompProfile:
    type: RuntimeDefault
```

Các trường phải tương thích image, cluster version, admission policy và nhu cầu debug. Một số công cụ debug cần quyền bổ sung để inspect process; nếu phải nâng quyền, cần phê duyệt riêng và ghi rõ lý do, không bật privileged mặc định.

### 23.3. Pod Security Admission không cấp quyền truy cập

Pod Security Admission đánh giá Pod security standards tại điểm admission. Nó không quyết định user nào được gọi pods/exec hoặc được xem logs; RBAC, authentication và access gateway xử lý lớp đó.

### 23.4. Ephemeral container policy

Nếu policy engine hỗ trợ kiểm subresource pods/ephemeralcontainers, yêu cầu debug image allowlist, digest pinning, non-root, no host mounts, no runtime socket và approved ticket. Kiểm thử đúng phiên bản API/admission engine; không giả định mọi policy plugin tự kiểm mọi update subresource.

## 24. Quy trình vận hành an toàn cho một phiên debug

### 24.1. Trước phiên

- Xác định incident/change ID và service owner.
- Chọn namespace, Pod UID, container name và image digest.
- Xác định câu hỏi cần trả lời; xem logs/metrics trước.
- Chọn cách ít quyền nhất: logs → diagnostics → exec → ephemeral debug → node access.
- Kiểm tra secrets/data mà process có thể đọc.
- Xin phê duyệt độc lập và JIT access nếu production.
- Kiểm thời hạn, session gateway, recording/audit và rollback plan.

### 24.2. Trong phiên

- Dùng identity cá nhân, không shared account.
- Không in environment hoặc token values.
- Không chạy lệnh thay đổi trạng thái nếu mục tiêu là read-only diagnosis.
- Không cài package hoặc tải binary từ Internet tùy tiện.
- Không copy dữ liệu khách hàng/secret ra máy cá nhân.
- Ghi lại hành động quan trọng và output cần thiết vào incident record đã redaction.
- Dừng nếu phát hiện dữ liệu ngoài scope hoặc dấu hiệu compromise.

### 24.3. Sau phiên

- Đóng session/gateway và xác minh credential/role đã hết hạn.
- Kiểm tra active sessions nếu có khả năng còn mở.
- Xác định file tạm, binary, debug process và ephemeral container.
- Xóa/rotate dữ liệu tạm theo retention policy; không xóa forensic evidence.
- Kiểm Pod state, image digest, process list, mounts và security context.
- Thu hồi credential đã lộ và đánh giá access logs.
- Ghi kết quả, owner, thời điểm và follow-up.
- Reconcile quyền và runtime state về baseline.

### 24.4. Không xóa evidence trong cleanup

Nếu phiên debug có dấu hiệu bị lạm dụng, preserve logs, audit events, container filesystem snapshot và relevant telemetry theo incident process. Không xóa Pod/ephemeral container trước khi incident commander quyết định bảo toàn chứng cứ.
## 25. Quy trình JIT: cấp và thu hồi quyền có kiểm chứng

Kubernetes RoleBinding không có trường TTL native để tự hết hạn. JIT phải dựa vào workflow/controller/identity provider hoặc automation có trách nhiệm tạo và thu hồi binding/membership.

```mermaid
flowchart TD
    Req["Operator requests access"]
    Scope["Specify namespace, workload, action, duration"]
    Approve{"Independent approval?"}
    Deny["Reject / use read-only diagnostics"]
    Grant["Grant short-lived role or group"]
    Session["Open audited/recorded session"]
    Expire["TTL expires / explicit revoke"]
    Verify["Check effective access and active streams"]
    Review["Review actions, files, secrets, runtime state"]
    Req --> Scope --> Approve
    Approve -->|"No"| Deny
    Approve -->|"Yes"| Grant --> Session --> Expire --> Verify --> Review
```

### 25.1. Yêu cầu tối thiểu

- Thời hạn ngắn theo mức rủi ro.
- Scope một namespace/workload/action.
- Approval không tự phê duyệt bởi người yêu cầu.
- Token/identity ngắn hạn và MFA.
- Audit cấp quyền, session start/end, revoke.
- Alert nếu access vượt thời hạn hoặc target ngoài scope.
- Revoke tự động và kiểm chứng effective permissions.
- Có xử lý session còn mở và token đã cấp.

### 25.2. Đừng dựa vào tên group

Group oncall-debuggers không tự timebox. Nếu user vẫn ở group hoặc có binding khác, quyền có thể còn sau khi ticket đóng. Hệ thống phải kiểm membership, RoleBindings, ClusterRoleBindings, token expiry và external authorizers.

### 25.3. Break-glass không có nghĩa bỏ log

Nếu approval system down, ghi nhận ai sử dụng emergency identity, incident ID, target, thời điểm, reason và người review sau sự cố. Thực hiện rotation/reseal credential ngay sau sử dụng theo policy.

## 26. Audit policy và session evidence: thiết kế không ghi lộ secrets

### 26.1. Audit events cần lưu

- User identity và groups.
- Namespace, resource, subresource và verb.
- Pod name/UID nếu có thể enrich.
- Request URI, source IP, user agent và response code.
- Timestamp/stage và audit ID.
- Approval/change ID từ access broker.
- Gateway session ID nếu có.
- Policy decision/reason.

### 26.2. Cẩn trọng request URI và command arguments

Một request exec có thể chứa command arguments trong query string. Audit event có trường requestURI; backend có thể lưu URI theo cấu hình. Không truyền secret trong argv. Nếu cần command audit, thiết kế redaction và recording theo policy; không giả định API audit lưu hoặc che command theo cùng cách ở mọi version.

### 26.3. Audit level

- Metadata: metadata của request.
- Request: request object/body theo hỗ trợ và policy.
- RequestResponse: request/response body theo khả năng API operation.

Streaming subresources không nhất thiết có request/response body như create/update thông thường; không tăng audit level với kỳ vọng sẽ ghi được toàn bộ terminal stream. Kiểm thử thực tế và đánh giá privacy/storage cost.

### 26.4. Retention và tamper resistance

Audit backend cần quyền ghi tách biệt với operator, retention phù hợp, encryption, time synchronization và giám sát pipeline ingestion. Người có quyền exec không nên có quyền xóa audit records của chính phiên mình.

## 27. Phát hiện bất thường khi truy cập runtime

Các tín hiệu có thể gồm:

| Signal | Vì sao đáng chú ý | Phản ứng |
|---|---|---|
| pods/exec ngoài change window | Có thể là truy cập không duyệt | Xác minh ticket/approver |
| Exec từ user/group mới | Quyền vừa được cấp hoặc identity bị chiếm | Kiểm IAM/RBAC changes |
| Exec vào namespace nhạy cảm | Data/privilege scope cao | Alert service owner/security |
| Nhiều Pod bị exec trong thời gian ngắn | Reconnaissance hoặc automation sai | Kiểm actor, source IP, commands nếu có |
| Port-forward tới admin/database port | Có thể bypass ingress policy | Xác minh purpose và destination |
| Ephemeral container image lạ | Có thể đưa tool/binary không tin cậy | Kiểm digest/signer/manifest |
| nodes/proxy hoặc node debug | Quyền host-level | Alert critical, verify approval |
| Runtime socket mount mới | Có thể tăng quyền host | Block/quarantine theo policy |
| Copy file lớn ra ngoài | Có thể exfiltration | DLP/network/endpoint investigation |
| Secrets read sau exec | Credential exposure | Revoke/rotate và audit downstream use |
| RoleBinding tồn tại sau TTL | JIT cleanup thất bại | Revoke và kiểm effective permissions |
| Session không có owner/ticket | Attribution gap | Suspend access, investigate |

### 27.1. Baseline theo workload

Không phải mọi exec đều độc hại; on-call có thể cần truy cập. Baseline theo namespace, service tier, shift, identity, target container và ticket workflow giúp phân biệt hoạt động thường lệ với bất thường.

### 27.2. Correlate nhiều nguồn

Kết hợp Kubernetes audit, IdP/PAM, access gateway, cloud audit, node logs, runtime telemetry, network flow và registry pull logs. Một sự kiện đơn lẻ không đủ kết luận compromise.

### 27.3. Cảnh báo về dữ liệu nhạy cảm

Không gửi terminal output hoặc command line chứa secrets tới SIEM/chat alert không được bảo vệ. Alert nên mang metadata, event ID và đường dẫn điều tra có kiểm soát.

## 28. Ứng phó khi nghi ngờ exec/attach/debug bị lạm dụng

### 28.1. Containment

1. Xác định actor, namespace, Pod UID, node và thời gian.
2. Revoke JIT role/token/group; kiểm các binding khác còn cấp quyền.
3. Terminate active sessions qua gateway/control plane nếu có thể và phù hợp.
4. Cô lập workload/node theo incident severity; không xóa Pod trước khi bảo toàn evidence.
5. Chặn egress hoặc credential access nếu có dấu hiệu exfiltration.
6. Rotate secrets mà process có thể đọc hoặc nghi đã lộ.
7. Giữ audit, runtime, network và cloud evidence.

### 28.2. Investigation

- Những commands/streams nào có evidence? API audit không luôn ghi terminal content.
- File/volume nào có thể đọc/ghi?
- Có kubectl cp, port-forward hoặc network transfer không?
- Có binary/process mới, package cài thêm hoặc file thay đổi?
- Có access tới ServiceAccount token, cloud metadata hoặc database credentials?
- Có image digest/Deployment/ephemeral container bị thay đổi?
- Có dấu hiệu persistence ở workload, node, CI hoặc identity provider?

### 28.3. Recovery

- Rebuild/redeploy từ approved image digest nếu integrity bị nghi ngờ.
- Revoke/rotate credentials tại issuer và xác minh token cũ không còn hiệu lực.
- Khôi phục manifests/config từ nguồn được review.
- Xác minh node/runtime nếu host-level access bị nghi.
- Thu hồi emergency roles, sửa policy và kiểm tra JIT automation.
- Thêm detection cho đường truy cập đã bị lạm dụng.
- Post-incident review và cập nhật runbook.

### 28.4. Đừng mặc định restart là đủ

Restart Pod có thể xóa process tạm nhưng không thu hồi credential đã lộ, không đóng session node, không sửa role binding và không xóa file trên persistent volume. Recovery phải xử lý cả identity, data, control plane và runtime.
## 29. Lưu ý về transport WebSocket/SPDY và quyền exec

Kubernetes streaming APIs có lịch sử dùng SPDY và hỗ trợ WebSocket trong các phiên bản mới. Client/API server/runtime version có thể ảnh hưởng request method và fallback behavior.

### 29.1. Verb RBAC cần kiểm theo phiên bản

Các ví dụ Role ở trên dùng verb create cho pods/exec theo request path thường gặp. Một số client/version/transport có thể sử dụng GET/WebSocket hoặc fallback khác. Trước khi chốt Role production:

1. Kiểm Kubernetes server version và kubectl client version.
2. Xác định transport thực tế và fallback.
3. Kiểm authorization logs/audit cho request tương ứng.
4. Thử can-i với create trên pods/exec và, nếu client cần, kiểm quyền get trên subresource theo tài liệu/version.
5. Không cấp verbs rộng hơn mức cần chỉ để che lỗi cấu hình.

Không suy rằng một Role mẫu phù hợp mọi phiên bản cluster; phải xác minh behavior thực tế.

### 29.2. Streaming session có thể tồn tại sau thay đổi RBAC

Xóa RoleBinding hoặc group membership ngăn các request mới sau khi authorization cập nhật, nhưng không đảm bảo mọi stream đã mở bị đóng ngay. Incident response cần kiểm access gateway, active sessions và khả năng terminate stream tại control plane/runtime.

## 30. Lab A — Kiểm tra quyền exec bằng identity hiện tại

> **Môi trường:** cluster training hoặc namespace do người học quản lý; chỉ kiểm tra quyền, không chạy command trong production.

### 30.1. Mục tiêu

Phân biệt quyền đọc Pod/logs với quyền exec/attach/port-forward và ephemeral container.

### 30.2. Thực hành

```bash
kubectl auth can-i get pods -n training
kubectl auth can-i get pods/log -n training
kubectl auth can-i create pods/exec -n training
kubectl auth can-i create pods/attach -n training
kubectl auth can-i create pods/portforward -n training
kubectl auth can-i patch pods/ephemeralcontainers -n training
kubectl auth can-i get secrets -n training
```

### 30.3. Câu hỏi

- Nếu get pods là yes nhưng create pods/exec là no, operator có thể mở shell không?
- Nếu logs là yes, có thể đọc secret vô tình được app log không?
- Nếu exec là no nhưng patch deployments là yes, có đường thay command/image không?
- Nếu get secrets là no nhưng create pods là yes, cần xem policy nào để ngăn Pod tham chiếu Secret nhạy cảm?
- Quyền node/SSH/SSM có được kiểm riêng không?

### 30.4. Đáp án

Quyền đọc Pod không tự cấp exec. Logs vẫn có thể chứa dữ liệu nhạy cảm. Patch Deployment/create Pod có thể tạo đường thực thi tương đương nếu không có admission/Pod Security controls. Cần rà soát các quyền và đường truy cập khác, không chỉ một lệnh can-i.

## 31. Lab B — Tạo Role observer và kiểm tra quyền âm

> **Chỉ áp dụng trên namespace lab do người học sở hữu. Không apply vào production.**

### 31.1. Manifest Role observer

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: lab-observer
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

### 31.2. RoleBinding mẫu

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: lab-observer-binding
  namespace: training
subjects:
  - kind: User
    name: trainee@example.invalid
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: lab-observer
  apiGroup: rbac.authorization.k8s.io
```

Tên user là placeholder. Identity thực tế phụ thuộc authentication provider; không tự tạo user Kubernetes chỉ bằng manifest RoleBinding.

### 31.3. Kiểm chứng

- Xác minh observer đọc được Pod metadata.
- Xác minh observer đọc logs nếu policy cho phép.
- Xác minh observer không được exec/attach/port-forward.
- Kiểm tra user không có binding khác cấp quyền rộng.
- Ghi lại effective permissions trước/sau và audit events.

### 31.4. Kết quả mong đợi

Role chỉ cấp đúng các quyền được liệt kê. Nếu lệnh kiểm quyền vẫn báo exec yes, tìm ClusterRoleBinding/RoleBinding khác, group membership hoặc external authorizer. RBAC additive nên một Role hẹp không thu hồi quyền từ nguồn khác.

## 32. Lab C — Thực hành request JIT có thời hạn

**Bối cảnh:** service orders có Pod lỗi ở namespace training. Operator chỉ được phép đọc logs theo vai trò thường ngày; cần một phiên exec để kiểm tra file tạm.

### 32.1. Nhiệm vụ

Tạo một phiếu access request gồm:

- Người yêu cầu và identity.
- Service owner/approver độc lập.
- Incident/change ID.
- Namespace, Pod UID, container và image digest.
- Hành động cần làm và lý do không thể dùng logs/metrics.
- Thời gian bắt đầu/kết thúc.
- Những file/secrets có thể truy cập.
- Cách recording/audit và data handling.
- Điều kiện dừng, rollback và revoke.

### 32.2. Thiết kế tự động hóa

- Workflow tạo membership/RoleBinding có scope.
- TTL được quản lý bởi identity provider/PAM/controller; RoleBinding tự nó không có TTL.
- Alert khi quyền được cấp và khi phiên bắt đầu/kết thúc.
- Revoke theo deadline, sau đó kiểm can-i và binding còn lại.
- Kiểm active sessions và đóng gateway session khi cần.
- Review audit events và dữ liệu được xuất.

### 32.3. Failure injection

- Approver cũng là người yêu cầu.
- Ticket hết hạn nhưng RoleBinding còn.
- User vẫn có exec qua ClusterRoleBinding khác.
- Session đã mở vẫn còn hoạt động sau revoke.
- Operator copy file chứa credential ra máy cá nhân.

### 32.4. Đáp án định hướng

Không cấp nếu thiếu approver độc lập hoặc scope. Tự động hóa phải thu hồi mọi đường cấp quyền, không chỉ xóa một RoleBinding. Session đang mở và token đã cấp cần được xử lý riêng. Nếu file secret đã rời hệ thống, rotate/revoke tại issuer và xác minh access logs.
## 33. Lab D — Kiểm audit events cho exec/attach

> **Môi trường:** cluster lab có audit backend đã bật. Người học không thay audit policy cluster production.

### 33.1. Thực hiện

1. Gọi can-i để xác định quyền.
2. Thực hiện một phiên exec vô hại vào Pod lab được chỉ định, nếu được cấp quyền.
3. Kết thúc phiên.
4. Tìm audit event theo user, namespace, Pod và subresource.
5. Ghi verb, request URI, source IP, response status, timestamp và audit ID.
6. Kiểm tra event có chứa command query parameters không.
7. Xác định audit event có ghi terminal input/output hay không.
8. So sánh với session gateway recording nếu có.

### 33.2. Kết quả cần hiểu

API audit có thể chứng minh request đã xảy ra, nhưng không mặc nhiên ghi nội dung terminal stream. Command arguments có thể nằm trong request URI và cần bảo vệ/redact. Không dùng secret thật trong lệnh thử.

### 33.3. Câu hỏi

- Có thể xác định ai mở session không?
- Có thể xác định container nào và image digest nào không?
- Nếu audit ingestion bị mất, hệ thống phát hiện ra sao?
- Ai có quyền đọc/xóa audit records?
- Recording có encryption/retention/access control không?

## 34. Lab E — Đánh giá ephemeral container an toàn

**Mục tiêu:** hiểu quyền thêm ephemeral container và kiểm soát debug image/security context.

### 34.1. Checklist trước khi thêm

- Image debug đến từ registry allowlist và pinned digest.
- Image đã scan/ký và có owner.
- User non-root nếu có thể.
- Không privileged, hostPID, hostNetwork hoặc hostPath trừ khi phê duyệt.
- Không mount runtime socket.
- Chỉ target process namespace khi thực sự cần.
- Secret/data exposure đã được đánh giá.
- Có incident/change ticket và session metadata.

### 34.2. Quan sát sau khi thêm

Trong namespace lab, kiểm Pod spec và status để xác định ephemeral container, image digest, command, securityContext và thời điểm. Không dump Secret objects hoặc environment values.

### 34.3. Kết thúc

Ephemeral container không có lifecycle như container thường và entry có thể không xóa trực tiếp khỏi Pod spec. Xác định cách kết thúc process và khi nào cần recreate Pod theo quy trình, đồng thời bảo toàn evidence nếu có incident.

## 35. Lab F — Đánh giá port-forward và data path

**Bối cảnh:** một internal admin endpoint chỉ mở trong Pod network. Operator yêu cầu port-forward từ laptop.

### 35.1. Phân tích

1. Endpoint chứa chức năng nào và dữ liệu gì?
2. Ai có quyền pods/portforward?
3. Có authentication/authorization ở ứng dụng không?
4. Port-forward có vượt network ingress policy không?
5. Local listener có bind vào localhost hay interface khác?
6. Có log request từ endpoint và audit API không?
7. Có thể dùng dashboard/sanitized metrics thay thế không?

### 35.2. Quy tắc

- Chỉ forward tới endpoint được duyệt.
- Ưu tiên bind localhost và giới hạn thời gian.
- Không tunnel database/admin API chỉ để tiện.
- Không chuyển tiếp tới service chứa dữ liệu nhạy cảm nếu không có authorization tương ứng.
- Ghi ticket, target Pod/service, port, user và thời lượng.
- Dừng tunnel sau khi hoàn tất, xác minh không còn process listener.

Lệnh port-forward cụ thể chỉ nên chạy trong lab; không dùng port-forward để bypass production access controls.

## 36. Lab G — Tabletop điều tra quyền exec bị lạm dụng

**Tình huống:** Audit phát hiện một tài khoản operator mở exec vào Pod production ngoài change window. Sau đó có một file cấu hình được copy ra ngoài.

### 36.1. Nhiệm vụ nhóm

- Xác định actor, source IP, identity groups, Pod UID, container, image digest.
- Kiểm tra RoleBindings/ClusterRoleBindings và access gateway approvals.
- Tìm port-forward/cp/network transfer events.
- Xác định file và secrets process có thể đọc.
- Kiểm tra downstream API/DB access sau phiên.
- Bảo toàn audit/runtime/network evidence.
- Revoke quyền và terminate active sessions nếu phù hợp.
- Rotate credentials có khả năng lộ.
- Đánh giá node/runtime nếu có đường host access.
- Lập post-incident actions và owner.

### 36.2. Không được kết luận vội

Một audit event exec không chứng minh chắc chắn file đã bị đọc; nhưng cũng không thể kết luận không lộ chỉ vì API audit không ghi terminal stream. Cần dùng nhiều nguồn telemetry và access scope để đánh giá.

### 36.3. Kết quả mong đợi

Incident report phải nêu evidence, gaps, confidence, affected data, credentials revoked, workloads/nodes checked và controls được sửa. Không xóa Pod/logs để làm sạch trạng thái trước khi preserve evidence.
## 37. Case study 1 — Exec role cấp rộng qua ClusterRoleBinding

**Bối cảnh:** Nhóm support cần đọc logs ở namespace training. Một ClusterRoleBinding cũ gán nhóm support vào ClusterRole cho phép create pods/exec trên toàn cluster.

### 37.1. Điều tra

- Đọc Role/ClusterRole và tất cả RoleBindings/ClusterRoleBindings liên quan.
- Xác minh group claim từ identity provider.
- Kiểm impersonation và service accounts có thể dùng.
- Đối chiếu audit events để tìm exec ngoài namespace training.
- Kiểm xem user có quyền patch/create workload hoặc đọc Secrets không.

### 37.2. Khắc phục

- Gỡ binding rộng sau khi xác định owner và tác động.
- Cấp Role observer theo namespace cần thiết.
- Tạo JIT Role riêng cho exec nếu thật sự cần.
- Kiểm tra can-i với identity thực và group membership.
- Alert khi quyền exec được cấp hoặc sử dụng ngoài scope.
- Review các quyền khác có thể tạo đường vòng.

**Bài học:** một Role hẹp không bù được ClusterRoleBinding rộng đang tồn tại.

## 38. Case study 2 — Ephemeral debug container có host access

**Bối cảnh:** Người vận hành thêm debug container với profile privileged để xem process. Pod debug đồng thời có hostPID và mount host filesystem.

### 38.1. Tác động có thể

- Quan sát process của nhiều workloads trên node.
- Đọc host logs/configuration và metadata.
- Truy cập runtime socket nếu được mount.
- Thay đổi host files hoặc runtime state nếu có quyền ghi.
- Đọc credentials ngoài phạm vi ứng dụng ban đầu.

### 38.2. Hành động

1. Dừng phiên và cô lập node/workload theo incident policy nếu có dấu hiệu truy cập trái phép.
2. Preserve Pod spec, audit event, image digest và session evidence.
3. Xác định debug image provenance, signer và nguồn cấp quyền.
4. Kiểm hostPath, process namespaces, runtime socket và host files đã truy cập.
5. Rotate credentials có thể đã lộ.
6. Xóa/recreate debug resources theo quyết định incident commander.
7. Thêm policy kiểm privileged/hostPID/hostPath cho ephemeral containers.
8. Bắt buộc JIT approval cho node-level debug.

**Bài học:** tên “ephemeral” nói về lifecycle, không có nghĩa ít quyền.

## 39. Case study 3 — Port-forward bị dùng để truy cập admin endpoint

**Bối cảnh:** Operator có quyền port-forward ở namespace rộng. Một service admin chỉ được intended cho traffic nội bộ nhưng không có authentication mạnh.

### 39.1. Điều tra

- Kiểm audit request pods/portforward và source IP.
- Xác định Pod/Service/port đích.
- Kiểm application logs và access logs.
- Xác định listener trên máy operator và dữ liệu được truy cập.
- Kiểm các request downstream tới database/management APIs.

### 39.2. Khắc phục

- Gỡ quyền port-forward rộng và cấp JIT theo workload/namespace.
- Thêm authentication/authorization ở admin endpoint.
- Dùng dashboard/metrics read-only thay thế cho thao tác thông thường.
- Alert port-forward tới port nhạy cảm.
- Xem lại network policy và service exposure.

**Bài học:** port-forward tạo một đường kết nối, không tự bypass authentication của ứng dụng; nhưng nếu endpoint thiếu auth, tunnel có thể làm lộ nó cho người có quyền port-forward.

## 40. Những ngộ nhận thường gặp

| Ngộ nhận | Hiểu đúng |
|---|---|
| “Đọc Pod được thì exec được.” | RBAC tách pods và pods/exec subresource. |
| “Exec chỉ là đọc output.” | Exec tạo process mới và có thể đọc/ghi/gọi network theo quyền process. |
| “Attach giống exec.” | Attach nối stdin/stdout process đã chạy; có thể gửi input. |
| “Có quyền logs thì không thể lộ secret.” | App có thể ghi secret/PII vào logs. |
| “RBAC giới hạn được command.” | RBAC không phải command allowlist. |
| “RoleBinding có TTL.” | RoleBinding không có TTL native; cần controller/IdP/PAM. |
| “Xóa binding sẽ đóng mọi phiên.” | Session đã mở có thể còn; phải xác minh/terminate. |
| “Ephemeral container ít quyền vì tạm thời.” | Nó có thể được cấu hình privileged/target process. |
| “Node debug giống debug Pod thường.” | Có thể tiếp cận host namespaces/filesystem và runtime. |
| “Port-forward an toàn vì chỉ mở localhost.” | Endpoint nội bộ vẫn có thể chứa admin/data; listener scope và app auth cần kiểm. |
| “Docker socket chỉ để xem containers.” | Socket thường cho quyền quản trị runtime/host rất cao. |
| “Non-root khiến exec vô hại.” | User non-root vẫn đọc dữ liệu được cấp và gọi services theo quyền. |
| “Read-only rootfs nghĩa không thể sửa dữ liệu.” | Writable volumes có thể vẫn thay đổi. |
| “Audit log lưu toàn bộ terminal.” | API audit thường ghi request metadata, không mặc nhiên ghi stream content. |
| “Không thấy command trong audit nghĩa không có lệnh.” | Streaming content có thể không được capture; cần nhiều telemetry. |
| “Restart Pod thu hồi secrets.” | Credentials đã lộ phải revoke/rotate tại issuer. |
| “Kubernetes RBAC là toàn bộ quyền quản trị.” | SSH, SSM, cloud console, node proxy và runtime sockets là đường khác. |
| “Một user không có exec thì không thể thực thi code.” | Có thể có quyền tạo/patch workload hoặc dùng CI/GitOps. |
| “Shared ops account tiện hơn.” | Làm mất attribution và tăng rủi ro insider/credential sharing. |
| “Break-glass có thể bỏ qua audit.” | Emergency access vẫn cần audit, owner và post-incident review. |

## 41. Checklist trước, trong và sau truy cập tương tác

### Trước phiên

- [ ] Ưu tiên logs/metrics/diagnostic bundle thay cho shell nếu đủ thông tin.
- [ ] Xác định user, group, namespace, Pod UID, container và image digest.
- [ ] Có incident/change ticket và approver độc lập.
- [ ] Quyền được cấp JIT, scope nhỏ và thời hạn rõ.
- [ ] Kiểm effective RBAC, bao gồm bindings ở cluster level.
- [ ] Đánh giá secrets, volumes, network access và runtime privileges.
- [ ] Debug image/ephemeral image đã được allowlist, pinned digest và scan/ký.
- [ ] Không cần hostPath, privileged, hostPID hoặc runtime socket; nếu cần, có phê duyệt riêng.
- [ ] Audit/gateway/recording hoạt động và có retention phù hợp.
- [ ] Có cách dừng session và thu hồi quyền.

### Trong phiên

- [ ] Dùng identity cá nhân và MFA theo policy.
- [ ] Chỉ thực hiện hành động trong scope được duyệt.
- [ ] Không truyền secret trong command arguments hoặc environment dump.
- [ ] Không copy dữ liệu khách hàng/credential ra máy cá nhân.
- [ ] Không cài binary/package không được duyệt.
- [ ] Không thay đổi trạng thái nếu mục tiêu chỉ là read-only diagnosis.
- [ ] Ghi evidence đã redaction vào incident/change record.
- [ ] Dừng nếu phát hiện dữ liệu hoặc quyền ngoài scope.

### Sau phiên

- [ ] Session/gateway đã đóng; active streams được kiểm nếu cần.
- [ ] JIT group/RoleBinding/credential đã revoke hoặc hết hạn.
- [ ] Effective permission đã được kiểm lại bằng can-i và audit.
- [ ] Debug process, ephemeral Pod và port-forward đã xử lý theo lifecycle.
- [ ] Pod image digest, process, mounts và securityContext không bị thay ngoài ý muốn.
- [ ] File tạm và dữ liệu xuất ra được xử lý theo retention/evidence policy.
- [ ] Secrets nghi bị đọc đã rotate/revoke ở issuer.
- [ ] Audit logs và session evidence được bảo toàn.
- [ ] Owner xác nhận kết quả và follow-up.

## 42. Mẫu access request và session record

```text
ACCESS-REQUEST-ID:
Incident/change ticket:
Requester identity / groups:
Approver (independent):
Service owner:
Environment / cluster:
Namespace:
Pod name / UID:
Container name:
Image digest:
Requested action: logs / exec / attach / port-forward / ephemeral debug / node access
Reason and diagnostic question:
Why lower-privilege method is insufficient:
Expected command/action category:
Sensitive data potentially accessible:
Secrets/volumes/network exposure review:
JIT role/group:
Grant time:
Expiry time:
Gateway/session ID:
Recording/audit reference:
Source IP / client:
Start / end:
Files copied or data exported:
Changes made:
Credentials exposed or rotated:
Effective permission after revoke:
Runtime state verification:
Outcome / follow-up owner:
```

Không ghi token/password/private key hoặc customer data thô vào biểu mẫu. Nếu session recording chứa dữ liệu nhạy cảm, lưu ở evidence store có ACL, encryption và retention riêng.

## 43. Câu hỏi tự đánh giá có đáp án

**Câu 1.** Exec và attach khác nhau thế nào?  
**Đáp án:** Exec tạo process mới trong container; attach nối vào streams của process đang chạy, có thể gửi stdin nếu cấu hình cho phép.

**Câu 2.** Quyền get pods có tự cấp quyền exec không?  
**Đáp án:** Không. Exec là subresource riêng cần authorization tương ứng.

**Câu 3.** Role namespace-scoped có bảo đảm user không có exec ở namespace khác?  
**Đáp án:** Không nếu user nhận quyền qua ClusterRoleBinding, group khác hoặc external authorizer.

**Câu 4.** RBAC có thể giới hạn operator chỉ chạy lệnh date không?  
**Đáp án:** Không bằng Role thông thường; cần command broker/access gateway hoặc cơ chế chuyên biệt được đánh giá.

**Câu 5.** RoleBinding có tự hết hạn sau 30 phút không?  
**Đáp án:** Không có TTL native; cần workflow/controller/IdP/PAM thu hồi và kiểm effective access.

**Câu 6.** Xóa RoleBinding có đóng mọi session đang mở?  
**Đáp án:** Không thể giả định; phải kiểm active streams và terminate qua gateway/control plane khi cần.

**Câu 7.** Ephemeral container có thể privileged không?  
**Đáp án:** Tùy securityContext/policy và quyền thêm container; cần enforce Pod security và approval.

**Câu 8.** Vì sao node debug có rủi ro cao?  
**Đáp án:** Có thể tiếp cận host namespaces, filesystem, runtime sockets và nhiều workloads trên cùng node.

**Câu 9.** Port-forward có bypass authentication của admin service không?  
**Đáp án:** Không tự động; nhưng nó tạo đường tới endpoint nội bộ, và endpoint thiếu auth có thể bị lạm dụng.

**Câu 10.** Docker socket có nên mount vào application Pod?  
**Đáp án:** Không; access thường tương đương quyền quản trị runtime/host.

**Câu 11.** API audit có ghi terminal stream đầy đủ không?  
**Đáp án:** Không mặc nhiên; thường cần session recording/gateway riêng nếu policy yêu cầu.

**Câu 12.** Có nên đưa token vào command argument để chạy debug tool?  
**Đáp án:** Không; có thể lộ qua request URI, process metadata, shell history hoặc recording.

**Câu 13.** Nếu secrets có thể đọc từ container, exec có thể làm lộ chúng không?  
**Đáp án:** Có; RBAC exec không tự che filesystem/env/secret mounts khỏi process.

**Câu 14.** Non-root có làm exec không còn rủi ro?  
**Đáp án:** Không; process vẫn có thể đọc data được cấp, gọi network và thay đổi writable volumes.

**Câu 15.** Restart Pod có đủ để xử lý credential bị lộ trong phiên debug?  
**Đáp án:** Không; phải revoke/rotate tại issuer và xác minh credential cũ bị từ chối.

**Câu 16.** Điều kiện quan trọng nhất trước khi cấp node debug?  
**Đáp án:** Scope/approval đặc biệt, identity JIT, image tin cậy, host access tối thiểu, audit/session evidence và incident owner.

## 44. Thuật ngữ trọng tâm

- **Exec:** tạo process mới trong container đang chạy.
- **Attach:** kết nối stdin/stdout/stderr của process hiện hữu.
- **Ephemeral container:** container tạm được thêm vào Pod để debug.
- **Port-forward:** tunnel từ client tới port của Pod/Service.
- **Subresource:** tài nguyên con của Kubernetes API như pods/exec.
- **RBAC:** Role-Based Access Control, mô hình phân quyền theo Role/Binding.
- **Role / ClusterRole:** tập hợp permissions trong namespace hoặc phạm vi cluster.
- **RoleBinding / ClusterRoleBinding:** gán Role/ClusterRole cho subject.
- **Effective permission:** tổng quyền sau khi kết hợp mọi bindings/authorizers.
- **JIT:** Just-in-time access, cấp quyền trong thời hạn cần thiết.
- **Break-glass:** đường truy cập khẩn cấp có kiểm soát.
- **PAM:** Privileged Access Management.
- **API audit:** bản ghi request/control-plane events.
- **Session recording:** ghi lại nội dung hoặc metadata phiên tương tác theo policy.
- **CRI:** Container Runtime Interface.
- **Kubelet:** agent trên node thực hiện lifecycle container theo PodSpec.
- **Runtime socket:** endpoint quản trị Docker/containerd/CRI.
- **HostPath:** volume mount đường dẫn filesystem từ node vào Pod.
- **HostPID/hostNetwork:** tùy chọn chia sẻ namespace host.
- **Pod Security Standards:** các mức policy cho cấu hình Pod.
- **Seccomp:** lọc system calls.
- **AppArmor/SELinux:** cơ chế mandatory access control.
- **Least privilege:** cấp đúng quyền cần thiết, trong phạm vi/thời hạn tối thiểu.
- **Runtime reconciliation:** so trạng thái workload thực tế với policy/baseline mong muốn.

## 45. Tài liệu tham khảo chính thức

Đối chiếu đúng Kubernetes/runtime version và policy engine của cluster:

- Kubernetes Authorization Overview: https://kubernetes.io/docs/reference/access-authn-authz/authorization/
- Kubernetes RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes Debugging Running Pods: https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/
- Kubernetes Debugging Nodes: https://kubernetes.io/docs/tasks/debug/debug-cluster/kubectl-node-debug/
- Kubernetes Ephemeral Containers: https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/
- Kubernetes Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Docker container exec: https://docs.docker.com/reference/cli/docker/container/exec/
- Docker container attach: https://docs.docker.com/reference/cli/docker/container/attach/
- Docker Engine security: https://docs.docker.com/engine/security/

Các ví dụ RBAC, audit policy, debug profile và lệnh trong bài mang tính học tập. Trước khi triển khai, cần kiểm tra API version, transport, RBAC verbs, admission support, runtime behavior và audit backend trong cluster thật.

## 46. Tổng kết: truy cập runtime là quyền đặc biệt

Exec, attach, debug, port-forward và node access là những công cụ cần thiết cho vận hành nhưng có thể mở đường tới dữ liệu, secrets và quyền thực thi trong workload/host. Bảo vệ chúng đòi hỏi nhiều lớp phối hợp.

Tám nguyên tắc cần nhớ:

1. **Chọn phương pháp ít quyền nhất:** logs/metrics/diagnostics trước shell hoặc node access.
2. **Tách quyền theo subresource:** observer không mặc định có exec, attach, port-forward hoặc ephemeral-container update.
3. **Kiểm effective access:** Role hẹp không thu hồi quyền rộng từ ClusterRoleBinding, impersonation hoặc cloud control plane.
4. **Dùng JIT và break-glass có kiểm soát:** approval độc lập, TTL bên ngoài RoleBinding, MFA, audit và revoke có xác minh.
5. **Hiểu rủi ro của session:** exec tạo process; attach có thể gửi input; debug/port-forward/cp có thể truy cập dữ liệu và endpoint.
6. **Giảm hậu quả ở Linux/runtime:** non-root, capabilities tối thiểu, seccomp/LSM, read-only mounts, không runtime sockets và hostPath tùy tiện.
7. **Audit có giới hạn:** API audit không mặc nhiên ghi terminal stream; kết hợp gateway recording và telemetry, không truyền secrets trong command arguments.
8. **Xác minh sau phiên:** quyền đã thu hồi, session đã đóng, debug resources đã xử lý, secrets nghi lộ đã rotate và evidence được bảo toàn.

**Thông điệp cốt lõi:** Không nên coi “vào container để xem một chút” là thao tác vô hại. Mỗi phiên tương tác phải có **identity riêng, lý do rõ, scope cụ thể, thời hạn, audit và quy trình thu hồi**. Khi kết hợp RBAC least privilege, JIT/PAM, Pod Security, Linux isolation và runtime monitoring, tổ chức vẫn có thể debug nhanh mà không biến đường quản trị thành lối tắt vượt qua ranh giới bảo mật.








