# Phân tích lỗi bị chính sách chặn qua nhật ký

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container xuyên suốt build, phân phối và chạy workload: thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry, giới hạn đặc quyền Linux, secrets, Pod/Kubernetes policy, giám sát runtime và ứng phó sự cố.  
> **Chương:** Chính sách kernel.  
> **Trọng tâm:** Đọc nhật ký và ghép bằng chứng để phân biệt thao tác bị chặn bởi **seccomp, AppArmor, SELinux, capabilities, quyền filesystem, chính sách triển khai hoặc các kiểm soát khác**; tìm nguyên nhân và sửa đúng lớp mà không vô hiệu hóa phòng vệ một cách vội vàng.

## 1. Tình huống mở đầu: “Permission denied” không đủ để biết chính sách nào chặn

Sau khi nhóm DevSecOps áp dụng cấu hình hardening, Pod `report-worker` không thể ghi báo cáo. Log ứng dụng xuất hiện:

```text
2026-12-14T08:02:16Z ERROR report-worker:
open /var/lib/reports/output.json: permission denied
```

Một thành viên đề nghị đổi `runAsUser` sang root; người khác muốn tắt seccomp, còn nhóm vận hành nghĩ NetworkPolicy đang chặn.

**Không giải pháp nào được chứng minh chỉ bằng thông báo trên.** Cùng một lỗi `permission denied` có thể đến từ:

- File hoặc thư mục thiếu quyền owner/group/ACL.
- User namespace hoặc `fsGroup` khiến danh tính thực tế không khớp quyền volume.
- AppArmor từ chối thao tác `open` đối với đường dẫn.
- SELinux chặn truy cập theo nhãn và kiểu đối tượng.
- Seccomp trả mã lỗi cho một **system call**, đôi khi trông giống lỗi quyền.
- Tiến trình thiếu capability cần thiết cho một thao tác thật sự đặc quyền.
- Filesystem hoặc mount có hạn chế riêng; ví dụ root filesystem chỉ đọc thường tạo lỗi `Read-only file system`.
- Sự cố ở tầng API/authorization khác hoàn toàn, như Kubernetes API trả HTTP 403.

Mỗi nguyên nhân phải được **chứng minh bằng bằng chứng phù hợp với lớp kiểm soát của nó**. Mục tiêu không phải “làm lỗi biến mất bằng mọi giá”, mà là **khôi phục chức năng hợp lệ trong phạm vi quyền nhỏ nhất**.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lỗi ứng dụng, errno, system call, kernel audit, Kubernetes Events và log control plane.
2. Đọc các trường chính của một sự kiện `SECCOMP`, AppArmor `DENIED` và SELinux `AVC denied`.
3. Liên kết một sự kiện kernel với Pod, container, tiến trình, node, image digest và thời điểm.
4. Biết khi nào **không có log DENIED** vẫn chưa đủ để loại trừ policy hoặc khẳng định không có lỗi.
5. Nhận diện khác biệt giữa seccomp, LSM, DAC/ACL, Linux capabilities, admission, RBAC, NetworkPolicy và cgroup/OOM.
6. Xây quy trình kiểm chứng bằng lệnh **chỉ đọc**, tôn trọng RBAC và quyền truy cập host logs.
7. Đề xuất biện pháp sửa lỗi theo least privilege: điều chỉnh ứng dụng, dữ liệu, volume hoặc policy có phạm vi; tránh bật `privileged`, `Unconfined` hoặc tắt SELinux toàn node.
8. Viết báo cáo triage tái lập được với giả thuyết, bằng chứng, mức tin cậy và điều kiện đóng sự cố.

## 2. Một yêu cầu có thể bị chặn ở nhiều tầng

Hãy hình dung đường đi của một thao tác do ứng dụng trong Kubernetes thực hiện.

```mermaid
flowchart TB
    CLI["Client / sự kiện kích hoạt"] --> APP["Ứng dụng trong Pod"]
    APP --> A{"Yêu cầu tới Kubernetes API?"}
    A -->|"Có"| API["Authn / RBAC / admission"]
    A -->|"Không: tác vụ Linux"| SC["System call của tiến trình"]
    SC --> SEC["seccomp: kiểm soát syscall"]
    SEC --> LSM["LSM: AppArmor / SELinux nếu bật"]
    LSM --> OS["DAC/ACL, capabilities, namespaces, mount/filesystem"]
    OS --> RESULT["Kết quả syscall / errno"]
    API --> APIRES["HTTP status / Kubernetes Event"]
    APP --> NET["Kết nối dịch vụ qua network"]
    NET --> NW["NetworkPolicy, authn/authz đích, TLS, routing"]
```

Sơ đồ thể hiện **các nhóm kiểm soát cần xem xét**, không khẳng định mọi syscall đi theo đúng thứ tự các hộp hay mọi lớp được gọi trong một thao tác. Kernel có thể kiểm tra các điều kiện khác nhau tùy syscall và đường truy cập.

Ví dụ: ứng dụng mở file phải qua kiểm soát filesystem, có thể gặp AppArmor hoặc SELinux; ứng dụng gọi Kubernetes API còn gặp kiểm tra danh tính/RBAC độc lập với UID Linux; kết nối DB có thể bị chặn bởi network policy hoặc DB authorization.

### 2.1. Bảng định tuyến lỗi đến nguồn log phù hợp

| Triệu chứng | Nhóm nguyên nhân cần thử loại trừ | Nguồn bằng chứng nên kiểm tra |
|---|---|---|
| `Operation not permitted` / `EPERM` | Seccomp `ERRNO`, thiếu capability, policy filesystem/kernel | Syscall context, audit `SECCOMP`, `Cap*`, seccomp profile, LSM |
| `Permission denied` / `EACCES` | DAC/ACL, path traversal, AppArmor/SELinux, quyền volume | App log, audit LSM, `id`, permissions/mount, mapping UID/GID |
| `Read-only file system` / `EROFS` | Rootfs/volume read-only, filesystem mount | Pod spec, mount state, đường dẫn mục tiêu |
| `Bad system call` / bị `SIGSYS` | Seccomp trap/kill hoặc một nguyên nhân tín hiệu khác | Kernel audit, signal/exit status, runtime logs, seccomp config |
| `Function not implemented` / `ENOSYS` | Syscall không được kernel hỗ trợ **hoặc** seccomp trả ENOSYS | Kernel version, seccomp policy, strace/test có kiểm soát |
| `Forbidden` từ Kubernetes API | RBAC, admission hoặc cơ chế policy/control plane | Kubernetes API response, audit, Event, admission policy |
| HTTP 403 từ dịch vụ nội bộ | Authorization của chính dịch vụ đích | App/service audit, identity, request ID; chưa kết luận kernel |
| Timeout khi gọi service | Network/DNS/CNI, NetworkPolicy, service availability | Flow/DNS logs, app/client telemetry, chính sách mạng |
| Container `OOMKilled` | Vượt memory limit / OOM hoặc lý do tài nguyên liên quan | Pod status, Events, node/cgroup logs; chưa mặc định seccomp |
| Container không khởi tạo được | Runtime setup, image, admission, profile hoặc volume | `describe pod`, Events, kubelet/runtime logs |

Không thay thế việc phân tích bằng ánh xạ cứng “`EPERM` = seccomp” hoặc “`EACCES` = SELinux”. Một errno **không mang đủ thông tin về nguồn từ chối**.

## 3. Phân biệt nhật ký của ứng dụng, kernel, runtime và Kubernetes

Năm nguồn quan sát thường xuất hiện trong cùng sự cố nhưng không có nội dung giống nhau:

| Nguồn | Thường cung cấp | Điều không tự chứng minh |
|---|---|---|
| **Application logs / stdout-stderr** | Nghiệp vụ, đường dẫn, exception, errno/HTTP response | Kernel policy nào ra quyết định |
| **Linux audit/kernel journal** | Một số sự kiện seccomp, AppArmor, SELinux, process/system events | Mọi lỗi đều được log; không bị rate-limit hoặc mất event |
| **Container runtime / kubelet** | Lỗi khởi tạo, profile setup, mounts, cgroups, trạng thái lifecycle | Lý do của từng lần `open()` hoặc syscall |
| **Kubernetes Events/API/audit** | Admission, scheduling, image, volume, API requests và authorization | Toàn bộ syscall của process trong container |
| **CNI/service/cloud/DB telemetry** | Kết nối, network policy, IAM, quyền API và dữ liệu | Trạng thái seccomp/LSM của host |

**Lỗi thường gặp:** chỉ nhìn `kubectl logs` rồi kết luận kernel không từ chối, vì không thấy dòng `DENIED`. Log container do Kubernetes thu thập chủ yếu là stdout/stderr của tiến trình; **kernel audit thông thường nằm ở node/hệ thống ghi nhận audit**, không nhất thiết xuất hiện trong log ứng dụng.

### 3.1. Cùng một sự kiện có thể có nhiều bản ghi

Ví dụ khi một tiến trình gọi `openat()`:

1. Ứng dụng ghi “failed to open file”.
2. Kernel có thể phát sinh bản ghi AppArmor hoặc SELinux nếu đường truy cập bị LSM chặn và audit được bật.
3. Runtime không nhất thiết ghi lỗi riêng cho thao tác file.
4. Kubernetes Event cũng không nhất thiết được tạo, vì Pod có thể vẫn đang chạy bình thường.

Ngược lại, nếu Pod bị **từ chối khi tạo** bởi admission, tiến trình chưa được chạy và sẽ không có `/proc/<pid>` hoặc syscall logs của container đó.

### 3.2. Nhật ký không phải sự thật đầy đủ tuyệt đối

Không có bản ghi từ chối có thể vì:

- Policy cho phép thao tác; lỗi do lớp khác.
- Loại hành động bị chặn **không được audit** theo cấu hình.
- Bộ lọc audit, kernel logger, agent hoặc pipeline không thu nhận sự kiện.
- Event bị rate-limit, rơi mất, lưu ở node khác hoặc vượt thời gian retention.
- PID/namespace/node/timestamp được tra cứu sai.
- Ứng dụng báo lỗi được tạo trong user space mà không có một syscall bị kernel từ chối như giả định.

Vì thế phân biệt **“không phát hiện trong nguồn log X”** với **“đã chứng minh policy X không liên quan”**.

## 4. Xác định bối cảnh trước khi đọc bất kỳ dòng `DENIED` nào

Một bản ghi kernel có `pid=4378` hoặc `comm="worker"` chưa đủ gắn với một Pod Kubernetes cụ thể. Nhiều container có thể chạy cùng tên tiến trình, PID được tái sử dụng, và container PID có thể khác host PID.

Cần ghi lại:

- Thời điểm lỗi và múi giờ, tốt nhất dùng UTC ISO 8601.
- Cluster, Kubernetes namespace, Pod **name và UID**, container name/ID, image digest.
- Node mà Pod đang chạy **tại thời điểm sự cố**.
- Tên process/executable, PID theo namespace quan sát, UID/GID và service account nếu liên quan.
- Đường dẫn file, syscall hoặc hành động được thực hiện, thông báo lỗi/errno.
- Revision, image và thay đổi manifest/policy gần lúc lỗi xuất hiện.

### 4.1. Lệnh chỉ đọc ở Kubernetes

Với tài khoản có quyền xem trên cluster thử nghiệm hoặc hệ thống được phép:

```bash
kubectl get pods -n demo-security -o wide

kubectl get pod report-worker-abc123 -n demo-security \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}'

kubectl describe pod report-worker-abc123 -n demo-security

kubectl get events -n demo-security \
  --sort-by=.metadata.creationTimestamp
```

Tên `report-worker-abc123` là ví dụ, cần thay bằng tên Pod thực. Với workload dùng Deployment/Job, Pod có thể đã được thay; nếu điều tra sự cố cũ, phải dùng metadata và logs được lưu giữ **tại thời điểm xảy ra sự kiện**, không chỉ trạng thái Pod mới.

### 4.2. Thu log ứng dụng có ý thức về vòng đời

```bash
kubectl logs report-worker-abc123 -n demo-security \
  -c worker --timestamps

# Chỉ dùng khi container đã restart và log của lần chạy trước còn tồn tại:
kubectl logs report-worker-abc123 -n demo-security \
  -c worker --previous --timestamps
```

`--previous` lấy log lần container trước **nếu có**; không phải kho lưu trữ toàn bộ lịch sử crash. Dùng hệ thống central logging khi cần điều tra dài hạn.

Không in environment chứa secrets, bearer token hoặc file nhạy cảm để “lấy thêm bằng chứng”. Log thu được có thể chứa dữ liệu khách hàng; lưu và chia sẻ theo chính sách bảo mật.

## 5. Từ lỗi ứng dụng đến syscall và mã trả về

Ứng dụng thường báo lỗi ở mức thư viện: “không mở được file”, “không tạo được namespace”, “không sử dụng được socket”. Để suy nguyên nhân kernel, cần biết **lời gọi hệ thống nào** thất bại và errno tương ứng.

### 5.1. Một số errno cần nhớ

| Mã | Ý nghĩa chung | Những nguyên nhân có thể cần xem |
|---|---|---|
| `EACCES` | Permission denied | DAC/ACL, LSM, path traversal hoặc policy khác |
| `EPERM` | Operation not permitted | Thiếu privilege/capability, seccomp `ERRNO(EPERM)`, policy kernel |
| `EROFS` | Read-only filesystem | Rootfs hoặc mount/volume read-only |
| `ENOENT` | No such file or directory | Path không tồn tại trong mount namespace, lỗi cấu hình |
| `ENOSYS` | Function not implemented | Syscall chưa được kernel hỗ trợ hoặc bị seccomp trả về ENOSYS |
| `EOPNOTSUPP` | Operation not supported | Filesystem, kernel feature hoặc đối tượng không hỗ trợ |
| `EADDRINUSE` | Address already in use | Port đã có listener; thường không phải seccomp |
| `ENOMEM` | Cannot allocate memory | Thiếu tài nguyên/giới hạn, cần thêm telemetry |

Các errno trên là **gợi ý phân loại**, không phải bảng ánh xạ một-một từ errno sang chính sách.

### 5.2. Phân biệt `EPERM` với `EACCES`

- `EACCES` thường xuất hiện trong kiểm tra truy cập file/đường dẫn và các trường hợp quyền.
- `EPERM` thường nói rằng thao tác không được phép về mặt đặc quyền/policy.

Nhưng seccomp có thể được cấu hình trả về **mã errno do profile chọn**, nên không thể loại trừ seccomp chỉ vì ứng dụng báo `EACCES` thay vì `EPERM`. Tương tự, thiếu capability có thể gây `EPERM` mà không có sự kiện seccomp.

### 5.3. Không phải mọi lỗi sinh ra kernel audit

Ứng dụng có thể tự từ chối thao tác do kiểm tra logic trước khi gọi kernel. Một thư viện có thể thử phương án khác sau lỗi hoặc dịch mã `errno` thành exception chung. Nếu nghi vấn phức tạp, có thể cần quan sát syscall bằng công cụ như `strace` trong **staging được ủy quyền**, nhưng `strace` dùng ptrace và có khả năng chạm dữ liệu nhạy cảm.

Không dùng `strace -f` trên toàn bộ node production hoặc tiến trình chứa secrets chỉ để tìm một lỗi; cần được duyệt, giới hạn PID, thời gian và dữ liệu thu thập.

## 6. Seccomp: chặn system call theo số, đối số và hành động

**Seccomp (secure computing)** là cơ chế kernel có thể hạn chế tập system call mà một tiến trình được phép thực hiện. Container runtime thường áp seccomp filter khi khởi chạy workload.

Một policy có thể:

- Cho phép syscall: `SCMP_ACT_ALLOW`.
- Trả một errno cụ thể: `SCMP_ACT_ERRNO`.
- Kết thúc tiến trình hoặc thread: các hành động thuộc nhóm `KILL`.
- Tạo tín hiệu `SIGSYS` để ứng dụng xử lý theo chế độ `TRAP`.
- Ghi log nhưng vẫn cho phép: `SCMP_ACT_LOG`, tùy hỗ trợ và cấu hình.
- Giao quyết định cho supervisor: `USER_NOTIF`, khi runtime/ứng dụng sử dụng.
- Có các hành động khác phụ thuộc kernel và công cụ xây profile.

**Bị seccomp chặn không nhất thiết tạo `SIGSYS`.** Nếu profile trả `EPERM`, ứng dụng chỉ nhìn thấy một syscall thất bại. Nếu profile trả `ENOSYS`, chương trình có thể coi syscall không được kernel hỗ trợ và thử cơ chế dự phòng.

### 6.1. Ví dụ quan hệ giữa syscall và chính sách

Giả sử ứng dụng gọi syscall tạo một tính năng Linux mới và nhận `ENOSYS`. Có ít nhất hai giả thuyết:

1. Kernel node quá cũ hoặc không hỗ trợ syscall.
2. Seccomp profile chủ động trả `ENOSYS`.

Cần kiểm tra kernel version, runtime profile và audit/telemetry. Không sửa bằng cách đặt toàn bộ container `Unconfined` trước khi phân biệt hai trường hợp.

### 6.2. `RuntimeDefault`, `Localhost` và `Unconfined` trong Kubernetes

```yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
```

- `RuntimeDefault` yêu cầu profile mặc định của container runtime; nội dung thực tế phụ thuộc runtime/version.
- `Localhost` chọn một profile sẵn có trên node theo cách runtime/kubelet hỗ trợ và cần phân phối profile đó đến những node liên quan.
- `Unconfined` bỏ ràng buộc seccomp cho container theo ngữ cảnh đó; thường **không** là giải pháp xử lý lỗi thích hợp cho ứng dụng production.

Một Pod thiếu khai báo seccomp không đủ chứng minh nó đang `Unconfined`, vì cluster/runtime có thể áp profile mặc định bằng cấu hình nền. Kiểm chứng theo trạng thái runtime và chính sách node.

## 7. Phân tích một bản ghi audit `SECCOMP`

Đây là **nhật ký minh họa tổng hợp**, không phải sự kiện thật:

```text
type=SECCOMP msg=audit(1734163200.123:414):
  auid=4294967295 uid=10001 gid=10001 ses=4294967295
  pid=4378 comm="report-worker" exe="/app/report-worker"
  sig=0 arch=c000003e syscall=437 compat=0
  ip=0x7f0000000000 code=0x00050001
```

Một audit event thật có thể nằm trên một dòng, có thêm hoặc bớt trường, và cách trình bày phụ thuộc kernel, audit pipeline, kiến trúc. Những giá trị trên **chỉ dùng để tập đọc**.

### 7.1. Giải mã ý nghĩa trường

| Trường | Ý nghĩa | Cách dùng trong điều tra |
|---|---|---|
| `type=SECCOMP` | Event của cơ chế seccomp | Một dấu hiệu trực tiếp để xét policy syscall |
| `msg=audit(time:serial)` | Timestamp và mã sự kiện audit | Đối chiếu các bản ghi cùng serial/thời điểm |
| `pid` | PID theo bối cảnh kernel audit | Ghép với process inventory/Pod tại thời điểm đó |
| `comm` | Tên ngắn của process | Gợi ý, **không phải định danh duy nhất** |
| `exe` | Executable liên quan | Giúp xác định binary; cần đối chiếu image/process |
| `uid/gid` | Danh tính theo ngữ cảnh log | Xem user namespace mapping và các UID khác nếu cần |
| `auid/ses` | Audit login UID/session | Ở container/daemon có thể là giá trị “unset”; không suy ngay là dấu hiệu lạ |
| `arch` | Kiến trúc syscall ABI | Bắt buộc khi giải mã số syscall |
| `syscall` | Số system call | Tra theo **kiến trúc**; không dùng một bảng số cho mọi CPU/ABI |
| `sig` | Thông tin tín hiệu khi được ghi | Không tự suy hành động nếu không đối chiếu `code` |
| `code` | Giá trị seccomp return action/data liên quan | Giúp hiểu kiểu xử lý theo định nghĩa kernel |
| `ip` | Instruction pointer trong ngữ cảnh audit | Hữu ích khi có symbol/debug data, không đủ tự xác định nguyên nhân |

Trong ví dụ, `arch=c000003e` là mã ABI audit của x86-64, và số syscall 437 tương ứng `openat2` trên ABI này. Với ABI khác, số 437 **không được mặc định mang cùng tên**.

### 7.2. Vì sao phải đọc `code` và không chỉ `syscall`?

Giá trị `code` phản ánh thông tin hành động seccomp; ví dụ minh họa `0x00050001` có action thuộc nhóm `SECCOMP_RET_ERRNO`, với phần dữ liệu chỉ errno 1 (thường `EPERM` trên Linux). Như vậy ứng dụng có thể nhận lỗi “Operation not permitted” thay vì bị kill.

Không nên ép mọi event vào một mã cố định. Profile và kernel có thể trả `ERRNO` khác, `TRAP` hoặc `KILL`. Cần dùng công cụ/định nghĩa đúng của nền tảng, đồng thời xác minh source event và hành vi ứng dụng.

### 7.3. Không đọc sai ý nghĩa `auid=4294967295`

Trên Linux audit, giá trị unsigned này thường biểu thị **unset audit login UID**. Với tiến trình chạy qua runtime không có một phiên đăng nhập tương tác, điều này không hiếm. Nó **không phải bằng chứng** tiến trình đã giả mạo người dùng hoặc được cấp UID 4294967295.

Danh tính process dùng trong kiểm tra quyền còn đến từ `uid/euid/fsuid`, nhóm và credential; dùng các trường phù hợp thay vì gán ý nghĩa không có căn cứ cho `auid`.

## 8. Thu thập seccomp logs: có, không và những giới hạn

Trên node Linux mà người vận hành **được cấp quyền đọc audit/kernel logs**, các phương thức thường gặp là:

```bash
# Nguồn audit, nếu audit subsystem và công cụ ausearch được cài.
sudo ausearch -m SECCOMP -ts recent -i

# Kernel journal, nếu node có journald và người dùng có quyền.
sudo journalctl -k --since "15 minutes ago" --no-pager

# Kiểm tra chế độ seccomp của PID ứng dụng, không đọc credential thô.
grep -E '^(Seccomp|Seccomp_filters|NoNewPrivs):' /proc/<pid>/status
```

Đây là lệnh **đọc**, nhưng `sudo` chỉ nên được dùng bởi người có quyền vận hành node theo chính sách. Nếu bạn chỉ có quyền Kubernetes namespace, hãy yêu cầu nhóm platform cung cấp log liên quan; không cố lấy quyền root host.

### 8.1. Tại sao không thấy event `SECCOMP`?

- Seccomp action/profile không được ghi log theo cấu hình.
- Kernel audit hoặc pipeline log không bật hoặc không thu event loại đó.
- Bản ghi bị lọc/rate-limit/lost.
- Đọc nhầm node hoặc thời điểm.
- Runtime tạo profile và tiến trình lỗi trước khi chạy.
- Ứng dụng thất bại vì một nguyên nhân khác, không phải seccomp.

Một số hệ thống có giao diện như `/proc/sys/kernel/seccomp/actions_logged` để mô tả các loại hành động có thể được log theo cấu hình. **Đọc cấu hình không đồng nghĩa event chắc chắn có mặt**; còn các điều kiện audit/filter và hành động cụ thể.

### 8.2. Thử kiểm tra cấu hình policy mà không tắt kiểm soát

```bash
# Chỉ đọc trạng thái trên node được phép truy cập:
cat /proc/sys/kernel/seccomp/actions_logged

# Xem kernel release đang thực thi:
uname -r
```

Tệp `actions_logged` có thể không tồn tại trên mọi kernel hoặc môi trường quan sát. Không tự sửa sysctl/audit policy của production để “bật log bằng mọi giá” khi chưa có owner và đánh giá tác động.

### 8.3. Xác nhận cấu hình đã thực sự áp vào process

Kết hợp:

- Pod/Container `securityContext.seccompProfile` hoặc cấu hình runtime khác.
- `Seccomp` của **PID ứng dụng** trong `/proc/<pid>/status`.
- Runtime/kubelet logs khi profile không tải được hoặc Pod không khởi tạo.
- Audit events phù hợp và phép tái hiện trong staging.

`Seccomp: 2` chỉ cho biết process chạy filter mode, **không chứng minh** đúng profile mong đợi đang dùng. Việc kiểm chứng profile cụ thể có thể cần bằng chứng từ runtime config, image/node policy hoặc cơ chế quản trị profile.

## 9. AppArmor: nhật ký truy cập bị từ chối theo profile

**AppArmor** là một Linux Security Module có thể áp chính sách truy cập theo profile, thường liên quan đường dẫn file và một số loại thao tác khác. Khi được bật và ghi audit, một sự kiện có thể chứa `apparmor="DENIED"`.

Ví dụ **log tổng hợp**:

```text
audit: type=1400 apparmor="DENIED"
  operation="open" profile="k8s-report-worker"
  name="/var/lib/reports/output.json"
  pid=4378 comm="report-worker"
  requested_mask="w" denied_mask="w"
  fsuid=10001 ouid=0
```

### 9.1. Đọc từng trường

| Trường | Cách hiểu |
|---|---|
| `apparmor="DENIED"` | AppArmor ghi nhận từ chối một hoạt động theo profile |
| `operation="open"` | Loại thao tác liên quan |
| `profile=...` | Tên profile được áp; cần xác minh profile đúng với Pod/process |
| `name=...` | Đối tượng/đường dẫn mà audit ghi nhận; phụ thuộc chính sách và cách kernel biểu diễn |
| `requested_mask` | Quyền tiến trình yêu cầu ở thao tác đó |
| `denied_mask` | Phần quyền bị từ chối |
| `pid/comm` | Gợi ý tiến trình liên quan, cần ghép với node/Pod |
| `fsuid/ouid` | Credential filesystem của process và owner liên quan khi được ghi |

Ví dụ `requested_mask="w" denied_mask="w"` gợi ý **quyền ghi** bị từ chối. Nếu ứng dụng chỉ cần ghi `/tmp` nhưng đang ghi `/var/lib/reports`, giải pháp hợp lý có thể là đổi đường ghi/volume, **không phải nới profile cho toàn filesystem**.

### 9.2. Enforce và complain

AppArmor có chế độ **enforce** và **complain** đối với profile:

- Enforce: quy tắc từ chối có thể được thực thi.
- Complain: các hành vi đáng lẽ bị cấm có thể được **ghi nhận** mà không bị ngăn theo cùng cách.

Trong log, sự kiện liên quan trạng thái complain có thể xuất hiện dưới dạng `ALLOWED` hoặc thông tin chế độ khác tùy phiên bản/cấu hình. **Không đọc một sự kiện audit là “đã chặn thành công” nếu profile thực tế đang complain.**

### 9.3. Lệnh kiểm tra, chỉ dành cho môi trường được cấp quyền

```bash
# Trên node Linux có AppArmor và quyền đọc kernel journal:
sudo journalctl -k --since "15 minutes ago" --no-pager |
  grep -Ei 'apparmor|DENIED'

# Nếu có công cụ hệ thống phù hợp:
sudo aa-status

# Xem LSM label/profile của đúng tiến trình khi quyền cho phép:
cat /proc/<pid>/attr/current
```

`aa-status` có thể không được cài hoặc không phản ánh toàn bộ trạng thái của một Pod nếu đọc sai node. `/proc/<pid>/attr/current` có ý nghĩa tùy LSM. Thông tin từ chối cần được ghép với process/container và cấu hình profile thực sự.

## 10. SELinux: phân tích bản ghi `AVC denied`

**SELinux** là Linux Security Module dựa trên nhãn và chính sách kiểm soát truy cập bắt buộc. Khi bị từ chối và sự kiện được audit, log có thể có `avc: denied` với **source context**, **target context** và **object class**.

Ví dụ **log tổng hợp**:

```text
type=AVC msg=audit(1734163220.450:422):
  avc: denied { write } for pid=4378 comm="report-worker"
  name="output.json" dev="dm-0" ino=39104
  scontext=system_u:system_r:container_t:s0:c123,c456
  tcontext=system_u:object_r:var_log_t:s0
  tclass=file permissive=0
```

### 10.1. Các trường quan trọng

| Trường | Ý nghĩa |
|---|---|
| `type=AVC` / `avc: denied` | Bản ghi kiểm tra truy cập của SELinux |
| `{ write }` | Quyền SELinux bị yêu cầu hoặc từ chối |
| `pid/comm` | Tiến trình liên quan, phải ghép với Pod/node |
| `scontext` | Security context của chủ thể (tiến trình) |
| `tcontext` | Security context của đối tượng đích |
| `tclass=file` | Loại đối tượng mà kiểm tra SELinux áp vào |
| `permissive=0` | Trạng thái được báo trong event cho thấy thao tác chịu enforce ở ngữ cảnh liên quan |
| `permissive=1` | Thường ghi nhận vi phạm nhưng cho phép theo chế độ permissive; cần hiểu trạng thái thực tế |

Một SELinux context có những thành phần như **user:role:type:level/categories**. Trong ví dụ, `container_t` biểu thị type của tiến trình, còn `var_log_t` là type của đối tượng. Chênh lệch nhãn/type có thể là lý do quan trọng, nhưng **không đủ kết luận chỉ từ hai chuỗi** nếu chưa xem policy và mount.

### 10.2. Tại sao cùng mode `0777` vẫn bị từ chối?

Linux thường áp cả **discretionary access control** (DAC: owner/group/ACL) và SELinux MAC. File có mode cho phép ghi theo DAC vẫn có thể bị SELinux từ chối do security context không phù hợp.

**Không giải quyết bằng `chmod 777`** nếu nguyên nhân là nhãn/type hoặc policy MAC. Việc cấp DAC quá rộng không gỡ chặn MAC mà còn mở nguy cơ khi một lớp bảo vệ thay đổi.

### 10.3. Thu thập audit SELinux

```bash
# Chỉ đọc trên node được phân quyền, khi có auditd/ausearch:
sudo ausearch -m AVC,USER_AVC,SELINUX_ERR -ts recent -i

# Với hệ thống dùng journal:
sudo journalctl -k --since "15 minutes ago" --no-pager |
  grep -Ei 'avc:|selinux|denied'

# Nếu có công cụ SELinux:
getenforce
```

Lệnh `getenforce` cho biết trạng thái SELinux ở môi trường đang kiểm tra; **đừng nhầm node của Pod với máy workstation**. Trên các hệ thống khác, SELinux có thể không được bật hoặc không hiện diện, và đó là lý do cần xác định LSM thực tế trước khi phân tích.

### 10.4. Cách khắc phục có kiểm soát

Các hướng hợp lệ có thể là:

1. Sửa vị trí lưu dữ liệu hoặc volume cho phù hợp chính sách container.
2. Kiểm tra và phục hồi **nhãn đúng** theo loại dữ liệu và phương thức mount được nền tảng hỗ trợ.
3. Dùng volume/CSI driver và cấu hình context phù hợp, có xét đến shared storage.
4. Nếu có ngoại lệ được chứng minh, sửa policy có phạm vi với review/kiểm thử và audit.

Không tự chuyển toàn node sang permissive/disabled để làm lỗi biến mất. Công cụ `audit2why`/`audit2allow` có thể hỗ trợ phân tích trên hệ thống có cài, nhưng **đầu ra đề xuất không phải chính sách an toàn để áp tự động**. Trước tiên phải xác minh nhãn sai, volume sai, logic ứng dụng hay một quyền thực sự cần thiết.

## 11. So sánh ba lớp: seccomp, AppArmor và SELinux

| Cơ chế | Thường kiểm soát | Dấu hiệu log đặc trưng | Cần xem thêm |
|---|---|---|---|
| **Seccomp** | System call và một số đối số theo profile | `type=SECCOMP`, `syscall`, `arch`, `code` | Profile, errno/signal, kernel/ABI |
| **AppArmor** | Quyền thao tác theo profile; nhiều quyết định dựa trên đường dẫn | `apparmor="DENIED"`, `operation`, `profile`, `name` | Profile enforce/complain, mount/path, requested/denied mask |
| **SELinux** | Quyền MAC theo nhãn/context và policy | `avc: denied`, `scontext`, `tcontext`, `tclass` | Enforcing/permissive, type/label, MCS, volume policy |

Cả ba có thể cùng xuất hiện trong một hệ thống tùy cấu hình LSM và runtime. **Không mặc định mọi cluster đều chạy cả AppArmor lẫn SELinux**, hoặc hai cơ chế ghi audit ở cùng nơi/định dạng. Khả năng dùng đồng thời các LSM và chính sách cụ thể phụ thuộc kernel và nền tảng.

### 11.1. Ba kết luận tránh nhầm

- “AppArmor ghi `DENIED`” không chứng minh seccomp cũng chặn syscall.
- “Có `Seccomp: 2`” không chứng minh AppArmor/SELinux đã được bật.
- “SELinux ở permissive” không có nghĩa mọi quyền DAC, seccomp hay Kubernetes API authorization đều không còn.

### 11.2. Vì sao cần ghép context tài nguyên?

Ví dụ một process muốn đọc file:

- Seccomp có thể chặn syscall mà không cần xem file path.
- AppArmor có thể xét đường dẫn/quyền theo profile.
- SELinux có thể xét nhãn chủ thể và đối tượng.
- DAC có thể xét fsuid/fsgid, groups, ACL.
- Mount có thể từ chối ghi vì read-only.

Cùng là “open thất bại” nhưng cách sửa **hoàn toàn khác nhau**.

## 12. Không phải lỗi nào cũng là “kernel policy denied”

Một chuyên viên triage giỏi phải biết **loại trừ nhầm lớp** trước khi điều chỉnh bảo mật.

### 12.1. DAC, ACL, UID/GID và user namespace

Nếu ứng dụng ghi file bị `EACCES` mà không có LSM audit event, hãy kiểm tra:

- `Uid/Gid/Groups` của đúng process.
- `uid_map/gid_map` nếu container dùng user namespace.
- Owner/mode/ACL của file và thư mục cha.
- Volume mount, fsGroup, readOnly và cơ chế storage/idmapped mount.

Ví dụ:

```text
Inside UID = 1000
uid_map = 0 100000 65536
Host directory owner = 1000, mode = 0700
```

Nếu namespace cha là host initial namespace, UID 1000 trong container tương ứng **101000 bên ngoài**, nên theo DAC cơ bản không có quyền owner đối với thư mục thuộc host UID 1000. Lỗi có thể được giải quyết bằng ownership/ACL/volume đúng phạm vi, không cần nới seccomp.

### 12.2. Thiếu Linux capability

Một thao tác quản lý network có thể thất bại `EPERM` vì process không có `CAP_NET_ADMIN` trong namespace phù hợp.

Kiểm tra:

```bash
grep -E '^(Uid|Gid|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):' \
  /proc/<pid>/status
cat /proc/<pid>/uid_map
```

Tuy nhiên, có `CAP_NET_ADMIN` trong user namespace con **không tự** cấp quyền cấu hình network của host. Quyền thật phụ thuộc tài nguyên thuộc namespace nào và các chính sách khác.

### 12.3. Read-only root filesystem

Một Pod có `readOnlyRootFilesystem: true` và cố ghi vào rootfs có thể nhận `EROFS`. Cách khắc phục thích hợp là đặt vùng ghi tạm/volume **đúng đường dẫn và dung lượng**, không chuyển cả rootfs sang writable theo mặc định.

### 12.4. OOMKilled khác policy từ chối syscall

`OOMKilled` trong Pod status có thể liên quan bộ nhớ/cgroup. Nó không đồng nghĩa seccomp/LSM từ chối. Cần xem memory limit, usage, container exit reason và node events.

### 12.5. Không dùng cách “thêm mọi quyền để thử”

Bật `privileged`, thêm `CAP_SYS_ADMIN`, đổi UID 0 hoặc mount cả host filesystem có thể khiến triệu chứng biến mất nhưng tạo rủi ro lớn hơn lỗi ban đầu. Nếu mục tiêu là phân tích, trước tiên cần **bằng chứng xác định lớp từ chối**.

## 13. Kubernetes admission: từ chối trước khi có syscall

**Pod Security Admission**, ValidatingAdmissionPolicy hoặc webhook admission có thể từ chối việc tạo/cập nhật tài nguyên Kubernetes trước khi Pod chạy.

Ví dụ **thông báo tổng hợp**:

```text
Error from server (Forbidden): pods "unsafe-demo" is forbidden:
violates PodSecurity "restricted":
privileged, allowPrivilegeEscalation, unrestricted capabilities
```

Đây là ví dụ về **admission policy**, không phải log kernel seccomp. Không có process `unsafe-demo` vừa bị seccomp chặn vì Pod **chưa được tạo thành công**.

### 13.1. Cần tra gì?

- HTTP response của API và thông báo admission.
- Namespace và label cấu hình chính sách Pod.
- Manifest trước/sau mutation hoặc policy kiểm soát khác.
- User/service account gửi thao tác API và các quyền liên quan.
- API audit khi được cấp quyền xem.

### 13.2. RBAC `Forbidden` có giống admission không?

Không hẳn:

- **Authorization/RBAC** có thể từ chối vì chủ thể không có quyền `create pods`, `patch deployments` hoặc `get secrets`.
- **Admission** kiểm tra nội dung đối tượng khi một yêu cầu đã qua những bước cần thiết; có thể từ chối Pod có quyền nguy hiểm.
- Một thông báo `Forbidden` có thể cần xem **message/audit** để xác định bước nào từ chối.

Không thêm quyền cluster-admin cho ứng dụng chỉ vì một request API trả 403.

### 13.3. Profile seccomp không sẵn có trên node

Nếu Pod yêu cầu `seccompProfile.type: Localhost` nhưng profile không tồn tại/không được runtime tải đúng, container có thể **không khởi chạy**. Triệu chứng có thể xuất hiện trong `kubectl describe pod` và kubelet/runtime logs, **không phải** là một sự kiện syscall bị chặn sau khi ứng dụng chạy.

Cần giải quyết phân phối profile và tương thích runtime/node, không hạ xuống `Unconfined` cho mọi node.

## 14. NetworkPolicy và dịch vụ đích: nguồn gây nhầm trong triage

Một Pod có thể:

- Bị timeout do egress NetworkPolicy.
- Bị DNS query failure do chặn DNS.
- Nhận HTTP 401/403 vì credential API sai.
- Nhận lỗi TLS do chứng chỉ/hostname không phù hợp.
- Bị DB từ chối vì thiếu quyền trên schema.
- Bị cloud IAM từ chối `AccessDenied` theo role.

Những lỗi này **không được xác định bằng một dòng `type=SECCOMP`** trừ khi syscall thật sự bị chặn và là nguyên nhân của thao tác đang phân tích.

### 14.1. Bảng hỏi nhanh

| Hiện tượng | Nguồn nên xem trước | Kiểm soát thường liên quan |
|---|---|---|
| Kết nối timeout tới DB | Client logs, DNS, flow logs, service endpoint | CNI/NetworkPolicy, routing, firewall |
| Kết nối được nhưng DB trả “permission denied” | DB audit/grants, principal | DB authorization, không phải UID container |
| Kubernetes API trả 403 | API response, audit, RBAC bindings | Service account/RBAC/admission |
| Truy cập cloud bucket bị từ chối | Cloud audit, identity mapping, role policy | IAM/trust policy, không phải AppArmor theo mặc định |
| Gọi `socket()` trả `EPERM` | Syscall trace/audit, capabilities và seccomp | Cần phân biệt chặn syscall với quyền network khác |

### 14.2. NetworkPolicy không tự ghi audit vào kernel journal theo cùng định dạng

Tùy CNI/dataplane, logs network policy có thể nằm ở hệ thống lưu flow logs, agent hoặc công cụ giám sát riêng. Không tìm thấy `apparmor="DENIED"` không giúp kết luận lưu lượng đã được phép qua NetworkPolicy.

Với cluster có nhiều dataplane, cần hỏi người vận hành **công cụ nào ghi quyết định policy** và log được lưu ở đâu.

## 15. Quy trình thu thập bằng chứng theo “ba vòng”

Để tránh mất nhiều thời gian dò toàn bộ log node, nên bắt đầu từ vòng có thông tin định danh rõ nhất.

### Vòng 1 — Pod và ứng dụng

1. Lấy namespace, Pod UID, container name/ID, node.
2. Ghi thời điểm lỗi và thao tác ứng dụng.
3. Thu log ứng dụng và `describe pod`/Events liên quan.
4. Xem manifest thực tế, image digest và cấu hình `securityContext`, volumes.
5. Xác định có tiến trình chạy hay lỗi trước runtime.

### Vòng 2 — Node/kernel policy

1. Chỉ truy cập **đúng node** nơi workload lỗi.
2. Tra kernel audit/journal theo khung thời gian nhỏ.
3. Phân loại `SECCOMP`, AppArmor, `AVC denied` hoặc lỗi filesystem/kernel khác.
4. Ghép PID/comm/exe, cgroup/container attribution khi hạ tầng cung cấp.
5. Kiểm tra trạng thái process và policy runtime thực tế.

### Vòng 3 — Dịch vụ và hạ tầng liên quan

1. Network flows, DNS, service mesh, gateway, CNI.
2. Kubernetes API audit, RBAC và admission.
3. DB/cloud IAM audit hoặc CSI/storage logs.
4. CI/registry/provenance khi nghi sự thay đổi image/build.
5. Thay đổi node/kernel/runtime/policy vừa triển khai.

**Nguyên tắc:** mở rộng vòng thu thập khi giả thuyết cần, không dump toàn bộ dữ liệu nhạy cảm rồi mới phân loại.

## 16. Đối chiếu sự kiện theo thời gian và danh tính

Một lỗi ứng dụng lúc `08:02:16Z` có thể tương ứng kernel audit timestamp khác định dạng hoặc log journal dùng timezone node. Cần chuẩn hóa thời gian trước khi nối chuỗi sự kiện.

```mermaid
sequenceDiagram
    participant App as Ứng dụng trong Pod
    participant Kernel as Linux kernel / LSM
    participant Audit as Audit/journal node
    participant K8s as Kubernetes
    App->>Kernel: openat() hoặc syscall khác
    Kernel-->>App: -1, errno hoặc signal khi bị chặn
    opt Quy tắc audit ghi sự kiện
        Kernel->>Audit: SECCOMP / AppArmor / AVC
    end
    App->>App: Ghi exception/error log
    K8s->>K8s: Có thể ghi Event nếu lỗi ảnh hưởng lifecycle
```

### 16.1. Trường nào dùng để nối?

| Nhóm | Thuộc tính | Cạm bẫy |
|---|---|---|
| **Thời gian** | UTC, epoch, journal timestamp, event time | Lệch đồng hồ, timezone, retention |
| **Workload** | Cluster, namespace, Pod UID | Pod name có thể tái sử dụng; Pod mới không phải Pod cũ |
| **Runtime** | Container ID, cgroup/container mapping | Không phải mọi kernel log đều chứa container ID |
| **Process** | Host PID, comm, exe, process start time | PID bị tái sử dụng; `comm` bị rút ngắn |
| **Identity** | UID/GID, user namespace, service account | UID trong container có thể khác ID nhìn từ host |
| **Artifact** | Image digest, release revision | Tag mutable có thể trỏ tới artifact khác |
| **Policy** | Seccomp profile, AppArmor profile, SELinux context | Manifest có thể khác trạng thái runtime |

### 16.2. Lỗi ghép sai node

Một Pod được reschedule sang node B sau crash ở node A. Nếu chỉ xem trạng thái hiện tại, nhóm trực ca có thể tìm `DENIED` trên node B và không thấy gì, rồi kết luận không liên quan kernel.

Cần tra **node placement tại thời điểm sự cố** từ event/history/central telemetry. Nếu Pod cũ đã bị xóa và không còn bằng chứng, ghi rõ khoảng thiếu, không tạo một kết luận chắc chắn.

### 16.3. Thu thập chứng cứ đủ nhưng không quá mức

Một bản ghi liên quan đến file/credential có thể chứa path nhạy cảm, danh tính và thông tin hệ thống. Giới hạn quyền xem logs, thời hạn lưu, chia sẻ theo ticket và tránh đưa raw secrets vào báo cáo. Việc bảo toàn chứng cứ phục vụ điều tra phải tuân thủ chính sách của tổ chức.

## 17. Cây quyết định chẩn đoán ban đầu

```mermaid
flowchart TD
    S["Ứng dụng/Pod báo lỗi"] --> P{"Pod đã chạy tiến trình?"}
    P -->|"Chưa"| A["API response, Events, kubelet/runtime, admission/image/volume"]
    P -->|"Rồi"| T["Ghi thời gian, PID, node, errno và thao tác"]
    T --> X{"Lỗi là API/HTTP hay syscall/FS?"}
    X -->|"Kubernetes API"| K["RBAC, admission, API audit"]
    X -->|"DB/cloud/network"| N["Identity, service audit, DNS, CNI, NetworkPolicy"]
    X -->|"Syscall/FS"| D["Kiểm tra UID/GID, mounts, capabilities và kernel audit"]
    D --> C{"Có event policy khớp thời gian/PID?"}
    C -->|"SECCOMP"| SC["Giải mã arch/syscall/code; xem profile"]
    C -->|"AppArmor"| AA["Xem profile, operation, requested/denied mask"]
    C -->|"SELinux AVC"| SE["Xem scontext, tcontext, tclass, permissive"]
    C -->|"Chưa thấy"| F["DAC/ACL, EROFS, unsupported syscall; kiểm tra logging gaps"]
    SC --> R["Chọn sửa lỗi có phạm vi và xác minh lại"]
    AA --> R
    SE --> R
    F --> R
```

Đây là luồng ưu tiên kiểm tra, không phải máy phán đoán tuyệt đối. Một request có thể bị nhiều lớp tác động, có cả lỗi nền và lỗi phụ. Khi các bằng chứng mâu thuẫn, giữ nhiều giả thuyết và kiểm chứng trong môi trường kiểm soát.

## 18. Case study A — Seccomp chặn một syscall mới

**Bối cảnh:** Một binary mới được đưa vào Pod `image-processor`. Ngay sau rollout, ứng dụng báo “Operation not permitted” khi tạo chức năng liên quan filesystem. Audit trên node xuất hiện event `type=SECCOMP` tương ứng PID.

### 18.1. Dữ kiện minh họa

```text
Ứng dụng:
failed to initialize fs helper: operation not permitted

Audit (rút gọn, tổng hợp):
type=SECCOMP ... pid=7123 comm="image-processor"
  arch=c000003e syscall=437 code=0x00050001
```

### 18.2. Phân tích

- Trên ABI x86-64, syscall 437 là `openat2`.
- `code` minh họa hành động trả errno `EPERM`.
- Có bằng chứng **ủng hộ giả thuyết** seccomp chặn một syscall mà binary mới dùng.
- Cần xác định profile seccomp đang áp cho **container đúng**, khả năng ứng dụng có fallback hay không và vì sao syscall được gọi.
- Không tự suy syscall đó nguy hiểm, cũng không tự suy việc cho phép luôn an toàn.

### 18.3. Các hướng xử lý có thứ tự

1. Kiểm chứng trong staging với cùng kernel, runtime, image digest và seccomp profile.
2. Kiểm tra binary có thể dùng cơ chế tương thích hoặc cập nhật phiên bản phù hợp mà không cần nới quyền không.
3. Nếu ứng dụng thật sự cần syscall, review đối số, phạm vi, threat model và policy; tạo ngoại lệ **cụ thể** qua profile tùy chỉnh được quản lý nếu nền tảng hỗ trợ.
4. Test đường chức năng chính và test hồi quy bảo mật.
5. Giữ seccomp bảo vệ các syscall khác; không mặc định chuyển toàn Pod sang `Unconfined`.
6. Triển khai qua quy trình thay đổi, xác minh audit không còn từ chối hợp lệ đó và không có hành vi ngoài baseline.

**Bài học:** syscall number cần giải mã theo ABI; lỗi EPERM cộng event SECCOMP khớp thời gian/PID là bằng chứng mạnh hơn chỉ có exception của ứng dụng.

## 19. Case study B — AppArmor chặn quyền ghi vào đường dẫn

**Bối cảnh:** Pod `report-worker` chạy thành công, nhưng khi lưu báo cáo vào `/var/lib/reports/output.json` thì thất bại. Log kernel có:

```text
apparmor="DENIED" operation="open"
profile="k8s-report-worker"
name="/var/lib/reports/output.json"
requested_mask="w" denied_mask="w"
```

### 19.1. Giả thuyết và kiểm chứng

1. AppArmor đang thực thi một profile không cho phép write ở đường dẫn đó.
2. Kiểm tra profile được áp đúng process/container, enforce mode và sự kiện khớp timestamp.
3. Xác định yêu cầu nghiệp vụ: báo cáo **thật sự cần** ghi path đó hay ứng dụng đang viết nhầm đường?
4. Kiểm tra volume/mount và DAC/ACL, vì có thể tồn tại hơn một lớp lỗi.
5. Kiểm tra đường dẫn có do ứng dụng hoặc image build mới thay đổi không.

### 19.2. Hướng sửa ít quyền

- Ưu tiên chuyển vùng ghi sang thư mục/volume được thiết kế cho dữ liệu báo cáo.
- Nếu chính sách cho phép ghi vào volume cụ thể, thêm rule chính xác theo path/permission thay vì cho phép toàn `/**`.
- Test read/write trên dữ liệu thử và kiểm tra không làm lộ dữ liệu khác.
- Triển khai profile theo cơ chế có kiểm soát, đảm bảo node cần thiết có profile tương ứng.

**Không kết luận** rằng tăng UID lên root sẽ giải quyết AppArmor: MAC có thể từ chối cả root.

## 20. Case study C — SELinux AVC vì nhãn volume không phù hợp

**Bối cảnh:** Container dùng một volume được gắn từ storage với nhãn không phù hợp. Process trong context dành cho container cố ghi vào file thuộc một SELinux type khác và log có:

```text
avc: denied { write } ...
scontext=system_u:system_r:container_t:s0:c123,c456
tcontext=system_u:object_r:var_log_t:s0
tclass=file permissive=0
```

### 20.1. Giải thích

- `scontext`: context của tiến trình.
- `tcontext`: context của file.
- `tclass=file` và `{ write }` mô tả hành động bị kiểm tra.
- `permissive=0` gợi ý chính sách từ chối được thực thi trong bối cảnh event.
- Đây là dấu hiệu mạnh để kiểm tra **nhãn và policy SELinux**, không chỉ file mode.

### 20.2. Hướng khắc phục

- Xác minh mount/volume thực tế và nguồn gốc nhãn.
- Sử dụng cấu hình nhãn/volume mà runtime hoặc CSI hỗ trợ.
- Nếu là nhãn sai do provisioning, sửa nhãn **trong phạm vi volume** bởi người có quyền, có backup và đánh giá các Pod cùng dùng dữ liệu.
- Nếu chính sách cần quyền mới, security owner phải đánh giá ngoại lệ cụ thể và test.

Không dùng `setenforce 0` hoặc tắt SELinux toàn node như giải pháp chính thức. Không đổi nhãn hàng loạt của volume dùng chung khi chưa hiểu MCS/multi-tenancy và ứng dụng khác.

## 21. Case study D — Lỗi `EROFS` bị nhầm với seccomp

**Bối cảnh:** Pod sau hardening đặt:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

Ứng dụng cố ghi cache vào `/app/cache` và báo:

```text
open /app/cache/tmp.bin: read-only file system
```

### 21.1. Chẩn đoán

- `EROFS` liên quan filesystem read-only, không mặc nhiên là seccomp.
- Xem `volumeMounts` để biết `/app/cache` có phải writable volume hay nằm trong root filesystem read-only.
- Kiểm tra đường ghi dự kiến của ứng dụng và các thư mục đã tồn tại trong image.
- Không cần tìm một event `SECCOMP` nếu các bằng chứng filesystem đã giải thích lỗi.

### 21.2. Sửa đúng lớp

Cho ứng dụng dùng `/tmp` hoặc volume ghi có giới hạn phù hợp, hoặc đặt một volume chuyên biệt tại `/app/cache` khi chức năng bắt buộc. Giữ rootfs read-only và non-root nếu tương thích.

```yaml
volumeMounts:
  - name: cache
    mountPath: /app/cache
volumes:
  - name: cache
    emptyDir:
      sizeLimit: 128Mi
```

Đây chỉ là phần manifest minh họa; cần tích hợp đúng cấu trúc Pod và kiểm tra UID/GID/volume permissions, resource limit và vòng đời dữ liệu. Không dùng `emptyDir` cho dữ liệu cần tồn tại sau khi Pod bị thay.

## 22. Case study E — Admission từ chối một Pod trước runtime

**Bối cảnh:** Sau khi namespace bật Pod Security Admission `Restricted`, lệnh triển khai thất bại:

```text
Error from server (Forbidden):
pod violates PodSecurity "restricted"
```

### 22.1. Điều đã biết

- Kubernetes API từ chối đối tượng được gửi.
- Chưa có process ứng dụng đang thực thi cho Pod bị từ chối.
- Không thể mong đợi `Seccomp: 2` hoặc AppArmor audit event từ một container chưa khởi tạo.

### 22.2. Cách xử lý

Kiểm tra các trường bị policy chỉ ra: privileged, privilege escalation, capabilities, seccomp, user IDs và những giới hạn khác theo phiên bản/policy áp dụng. Chỉnh manifest để tuân thủ baseline và xác minh ứng dụng vẫn chạy hợp lệ.

Chỉ tạo ngoại lệ cho workload hệ thống khi được review, có chủ sở hữu và phạm vi; không hạ toàn namespace xuống policy yếu hơn chỉ vì một Pod không tương thích.

## 23. Case study F — Cảnh báo DENIED nhưng ứng dụng vẫn thành công

**Bối cảnh:** Hệ thống ghi một sự kiện có chữ `DENIED`, nhưng cùng request ứng dụng vẫn thành công.

Có thể có nhiều lời giải:

1. AppArmor/SELinux đang ở chế độ complain/permissive trong ngữ cảnh đó nên audit ghi lại hành vi nhưng **không chặn như enforce**.
2. Một syscall thất bại, rồi thư viện thử đường fallback khác thành công.
3. Event thuộc **tiến trình/Pod khác** hoặc request khác do ghép sai thời gian/PID.
4. Có một thao tác phụ bị từ chối nhưng không ảnh hưởng kết quả nghiệp vụ chính.
5. Application log báo success trước khi một tác vụ nền thất bại.

### Cách xác minh

- Xem chế độ enforcement và loại event chính xác.
- Ghép audit serial, PID, process start, container ID và timestamp.
- Xác định syscall/hành động bị từ chối **có thuộc luồng chức năng cần xét không**.
- Xem application trace và hành vi fallback.
- Kiểm tra có dữ liệu bị ghi thiếu hoặc lỗi tiềm ẩn chưa xuất hiện ở user-facing response.

Không phát tín hiệu “policy đã chặn tấn công” nếu đây chỉ là thông báo ở permissive mode.

## 24. Thực hành an toàn: đọc bằng chứng theo tầng

> **Phạm vi:** Môi trường lab hoặc hệ thống tổ chức cho phép. Các lệnh dưới đây chủ yếu **chỉ đọc**. Quyền xem audit/kernel logs có thể được giới hạn; không tự xin đặc quyền host chỉ để hoàn thành bài thực hành. Không in secrets, token hoặc dữ liệu khách hàng.

### 24.1. Phần A — Thu thập trong Kubernetes

```bash
# Khảo sát Pod và node, thay tên namespace/Pod bằng giá trị thực.
kubectl get pods -n demo-security -o wide

kubectl describe pod report-worker-abc123 -n demo-security

kubectl get events -n demo-security \
  --sort-by=.metadata.creationTimestamp

kubectl logs report-worker-abc123 -n demo-security \
  -c worker --timestamps
```

Ghi lại: Pod UID, node, container ID, image digest nếu có, restart count, event và thông báo lỗi ứng dụng.

### 24.2. Phần B — Kiểm tra runtime credential và seccomp

Trong một container thử nghiệm có shell, nếu bạn được phép chạy `exec`:

```bash
id

grep -E '^(Name|Pid|Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp|Seccomp_filters):' \
  /proc/self/status

cat /proc/self/uid_map
cat /proc/self/gid_map
```

**Đây là giá trị của tiến trình shell đang thực hiện lệnh**; không tự suy ra nó giống PID ứng dụng. Muốn kiểm chứng ứng dụng, chọn đúng `/proc/<pid>/status` trong namespace được phép quan sát.

### 24.3. Phần C — Phân loại kernel audit

Trên node test có audit/journal và người vận hành được cấp quyền:

```bash
sudo ausearch -m SECCOMP -ts recent -i

sudo ausearch -m AVC,USER_AVC,SELINUX_ERR -ts recent -i

sudo journalctl -k --since "15 minutes ago" --no-pager |
  grep -Ei 'seccomp|apparmor|avc:|denied'
```

Không phải mọi hệ thống có `ausearch`, SELinux/AppArmor, hoặc giữ kernel logs trong journald. Khi không có nguồn, ghi tình trạng **LOG_UNAVAILABLE**, chỉ định owner cung cấp telemetry khác, và không biến “thiếu công cụ” thành “không có deny”.

### 24.4. Phần D — Điền bảng bằng chứng

| Thông tin | Giá trị trong lab | Mức tin cậy |
|---|---|---|
| Pod UID / container ID | … | Đã đọc từ cluster / chưa đủ |
| Node tại thời điểm lỗi | … | Đã xác minh / chưa xác minh |
| Lỗi ứng dụng / errno | … | Chỉ app log / đã có syscall context |
| Syscall/đường dẫn | … | Đã xác định / giả thuyết |
| LSM/seccomp event | … | Có / không thấy / log không khả dụng |
| Profile/policy đang áp | … | Manifest / runtime verified |
| UID/GID, CapEff, mapping | … | Đúng PID / shell demo |
| Tài nguyên đích / mount | … | Đã đối chiếu / chưa |
| Nguyên nhân khả dĩ nhất | … | Cao / trung bình / thấp |
| Bước kiểm chứng tiếp theo | … | Owner và thời hạn |

Một mục được coi là **đã kiểm chứng** khi bạn có bằng chứng hỗ trợ, không phải khi bảng đã điền đủ câu trả lời theo suy đoán.

## 25. Mẫu Pod hardening để đối chiếu với runtime

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-log-demo
  namespace: demo-security
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      # Giá trị minh họa: thay bằng digest có thật và đã xác minh.
      image: registry.example.com/demo/policy-log-app@sha256:<verified-digest>
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      volumeMounts:
        - name: temp
          mountPath: /tmp
  volumes:
    - name: temp
      emptyDir:
        sizeLimit: 64Mi
```

Manifest này **không được triển khai nguyên xi** vì namespace/image digest là dữ liệu ví dụ và ứng dụng phải tương thích UID, filesystem, network và runtime. Không giả định profile AppArmor/SELinux cụ thể đã bật chỉ vì seccomp được chỉ định.

### 25.1. Đối chiếu cấu hình và quan sát

| Trường cấu hình | Đích kiểm chứng |
|---|---|
| `runAsUser` / `runAsGroup` | `Uid/Gid` của PID ứng dụng |
| `seccompProfile: RuntimeDefault` | `Seccomp`, runtime profile và audit/telemetry |
| `allowPrivilegeEscalation: false` | `NoNewPrivs` theo điều kiện Linux/runtime |
| `capabilities.drop: ALL` | Năm tập `Cap*` của PID quan trọng |
| `readOnlyRootFilesystem: true` | Đường mount/rootfs, `EROFS` khi cố ghi ngoài vùng được cấp |
| `automountServiceAccountToken: false` | Pod spec/volumes và nhu cầu thực của ứng dụng |
| `resources` | Trạng thái tài nguyên/cgroup, OOM và runtime metrics |
| Image digest | `imageID`/artifact provenance khi có |

Nếu một event `DENIED` xảy ra, bảng trên giúp biết cấu hình nào liên quan và dữ liệu nào phải thu để tìm nguyên nhân, thay vì thay tất cả trường cùng lúc.

## 26. Khắc phục theo least privilege: sửa lớp nào?

| Nguyên nhân đã có bằng chứng | Ưu tiên xử lý | Không nên làm |
|---|---|---|
| Seccomp chặn syscall hợp lệ | Sửa ứng dụng hoặc custom profile chỉ cho phép phần cần thiết; test tương thích | `Unconfined` toàn workload/namespace mà không review |
| AppArmor chặn path cần ghi | Sửa đường ghi/volume hoặc profile rule theo path/quyền có phạm vi | Cho phép `/** rw` bừa bãi |
| SELinux AVC do volume label sai | Sửa nhãn/mount/CSI policy đúng phạm vi, xác minh nhiều tenant | Tắt SELinux hoặc relabel hàng loạt không kiểm soát |
| Thiếu DAC/ACL | Điều chỉnh UID/GID/owner/ACL của volume dành riêng | `chmod 777` toàn thư mục |
| Thiếu capability thực sự cần | Chứng minh nhu cầu và cân nhắc capability tối thiểu | `privileged` hoặc `CAP_SYS_ADMIN` như lối tắt |
| Rootfs read-only | Cấp đúng vùng ghi tạm/có lifecycle phù hợp | Chuyển toàn rootfs thành writable ngay |
| Admission từ chối Pod | Chỉnh manifest theo baseline, thử nghiệm lại | Hạ policy `Restricted` cho toàn namespace |
| K8s API 403 do RBAC | Cấp Role/Binding chính xác theo verb/resource/namespaces | Cấp cluster-admin để hết 403 |
| NetworkPolicy chặn luồng hợp lệ | Allow rule theo nguồn/đích/port và xác minh CNI | Gỡ toàn bộ NetworkPolicy |
| OOMKilled | Phân tích memory usage, bug, request/limit và capacity | Tắt seccomp hoặc tăng limit vô hạn |

### 26.1. Ngoại lệ policy cần những bằng chứng gì?

Một hồ sơ ngoại lệ hợp lệ nên mô tả:

- Workload, owner và môi trường.
- Hành vi hợp lệ cụ thể: syscall, path, access mode hoặc đối tượng.
- Lý do không thể sửa code hoặc thay kiến trúc ít quyền hơn.
- Kết quả kiểm thử với policy trước/sau.
- Phạm vi chỉ áp vào workload/node cần thiết.
- Thời hạn review, kế hoạch rút ngoại lệ và dashboard phát hiện.
- Ảnh hưởng tới secrets, host, registry và workload khác.

**Nới policy** phải là quyết định có căn cứ; không được gộp vào “fix incident” mà không có kiểm soát thay đổi.

## 27. Quan hệ với build, SBOM, registry và runtime monitoring

Một sự kiện kernel policy denial thường xảy ra **khi workload chạy**, nhưng nguyên nhân có thể bắt đầu từ **artifact hoặc manifest đã thay đổi**.

### 27.1. Một chuỗi thay đổi điển hình

```mermaid
flowchart LR
    CODE["Source/SDK cập nhật"] --> BUILD["CI build + test"]
    BUILD --> IMG["Image digest mới"]
    IMG --> SCAN["SBOM / vulnerability scan / provenance"]
    SCAN --> REG["Registry"]
    REG --> DEP["Deploy với Pod policy"]
    DEP --> RUN["Binary gọi syscall/path mới"]
    RUN --> DENY["Seccomp / LSM / mount từ chối"]
    DENY --> LOG["App error + node audit"]
    LOG --> FIX["Sửa ứng dụng hoặc policy theo least privilege"]
```

Ví dụ: SDK mới gọi một syscall mà profile cũ chưa hỗ trợ; hoặc image mới đổi thư mục cache sang một đường AppArmor không cho ghi. Việc nắm **image digest và rollout timestamp** giúp giải thích vì sao lỗi xuất hiện ngay sau phát hành.

### 27.2. Scanner image có thấy lỗi policy này không?

Không phải luôn. Quét image/SBOM tập trung vào phần mềm, vulnerability hoặc thành phần artifact mà công cụ khảo sát. Trạng thái AppArmor/SELinux/seccomp runtime và kernel node là **đối tượng khác**.

Một image không có CVE nghiêm trọng vẫn có thể bị policy chặn do không tương thích; ngược lại policy không chặn không có nghĩa image không có lỗ hổng.

### 27.3. Runtime detection nên lấy gì từ log denial?

Một detector có thể coi sự kiện không bình thường là tín hiệu:

- Workload web đột ngột thử syscall quản trị không thuộc baseline.
- Pod không cần quyền host lại tìm đường đến file host nhạy cảm.
- Nhiều AVC denial mới sau một rollout.
- Binary mới xuất hiện và gọi syscall không phù hợp policy.
- Số denied events tăng nhanh cùng process/network activity bất thường.

Nhưng cần tránh báo động quá mức: hành vi có thể là compatibility bug, debug hoặc thành phần hợp lệ mới. Sự kiện `DENIED` giúp **đặt câu hỏi và xác minh**, không đủ một mình kết luận “đang bị tấn công”.

## 28. Phân tích sự cố khi có dấu hiệu khai thác hoặc container escape

Nếu audit ghi một syscall bị chặn, điều đó có thể cho thấy **một rào cản đã hoạt động**. Nhưng cần xem có nỗ lực khác thành công không.

### 28.1. Các chỉ dấu cần nâng mức điều tra

- Một container liên tục thử thao tác ngoài mục đích với nhiều syscall/file nhạy cảm.
- Thay đổi process tree, executable hoặc quyền mà không có release hợp lệ.
- Có hành vi truy cập hostPath, device hoặc runtime socket bất thường.
- Có dấu hiệu kernel/runtime compromise hoặc process mới ở phía node.
- Kubernetes/cloud/DB API audit ghi lạm dụng credential hoặc thao tác ngoài phạm vi ứng dụng.
- Những workload cùng node có telemetry bất thường liên quan.

### 28.2. Quy trình ứng phó dựa trên bằng chứng

1. **Xác nhận:** Pod UID, node, container, PID, image digest, thời điểm và loại denial.
2. **Bảo toàn:** App logs, kernel audit/journal, API/cloud/DB logs, manifest/profile, change history, runtime telemetry.
3. **Khoanh vùng:** Xác định chỉ là syscall bị từ chối, đã có data access hay có dấu hiệu vượt cô lập.
4. **Giảm lan rộng:** Cân nhắc cô lập workload/network, thu hồi/rotate credential, tạm dừng rollout hoặc thay node theo playbook.
5. **Khắc phục gốc:** Sửa ứng dụng, profile có phạm vi, UID/volume, admission, kernel/runtime patching hoặc IAM.
6. **Khôi phục và xác minh:** Deploy artifact tin cậy, kiểm tra policy enforce, tái hiện use case hợp lệ, giám sát hậu thay đổi.
7. **Hậu kiểm:** Ghi timeline, nguyên nhân, bài học và cách ngăn tái diễn.

Không tự kết luận “node đã bị chiếm” chỉ vì có `SECCOMP` hoặc `AVC denied`; đồng thời cũng không coi denial là bằng chứng toàn hệ thống đã an toàn nếu vẫn có đường host/credential khác.

### 28.3. Vì sao không chỉ xóa Pod?

Kubernetes có thể khởi tạo lại Pod từ cùng image và policy không tương thích. Nếu credential đã bị lộ hoặc node có dấu hiệu bị tác động, xóa Pod không tự vô hiệu hóa các phiên/danh tính đã bị lạm dụng hay sửa bản vá kernel.

## 29. Bài tập nhận diện nguồn chặn

Hãy phân loại từng tín hiệu trước khi xem đáp án định hướng.

### Bài tập 1: `type=SECCOMP` cùng `EPERM`

```text
app: operation not permitted
audit: type=SECCOMP ... arch=c000003e syscall=437
       code=0x00050001 pid=7012
```

**Gợi ý:** Có bằng chứng seccomp trả errno EPERM trong event giả định. Cần ghép PID/thời gian, giải mã syscall theo ABI, kiểm tra profile và lý do ứng dụng dùng syscall. Không bật `Unconfined` để sửa nhanh.

### Bài tập 2: AppArmor từ chối `open`

```text
apparmor="DENIED" operation="open"
profile="api-profile" name="/app/output.log"
requested_mask="w" denied_mask="w"
```

**Gợi ý:** Xét profile và write path. Hướng sửa có thể là chuyển log ra stdout hoặc volume phù hợp; nếu cần rule mới, giới hạn theo đường dẫn và quyền.

### Bài tập 3: SELinux permissive

```text
avc: denied { read } ... tclass=file permissive=1
```

**Gợi ý:** Đây là event audit về một hành vi mà chính sách có thể từ chối ở enforcing mode, nhưng permissive cho phép theo điều kiện đó. Không báo cáo rằng lần đọc này đã bị ngăn chỉ từ chữ `denied`.

### Bài tập 4: `EROFS` và không có audit event

```text
open /app/cache/item: read-only file system
```

**Gợi ý:** Kiểm tra rootfs/mount. Không bắt buộc tồn tại log AppArmor hoặc seccomp. Tạo vùng ghi phù hợp với UID ứng dụng.

### Bài tập 5: HTTP 403 từ Kubernetes API

```text
User "system:serviceaccount:demo-security:worker"
cannot list resource "secrets" in API group "" in the namespace "demo-security"
```

**Gợi ý:** Đây là authorization từ Kubernetes API. Cần xem lý do workload gọi API và RBAC. Nếu không cần secrets, không cấp quyền chỉ để mất lỗi; ưu tiên sửa code/token usage.

### Bài tập 6: Pod bị `OOMKilled`

```text
State: Terminated
Reason: OOMKilled
```

**Gợi ý:** Kiểm tra memory limit/usage và node/cgroup events; không suy seccomp chặn syscall chỉ từ reason đó.

### Bài tập 7: Không có log `DENIED`

Ứng dụng báo `EPERM` nhưng journal không có `SECCOMP`/AppArmor/AVC.

**Gợi ý:** Kiểm tra node/time, audit logging có khả dụng không, user namespace/capabilities, mount và điều kiện ứng dụng; **absence of evidence không phải evidence of absence**.

### Bài tập 8: Denial mới xuất hiện sau nâng cấp image

Manifest securityContext không đổi, nhưng image digest mới kéo theo audit event `SECCOMP` trên một syscall chưa từng có.

**Gợi ý:** Xem sự thay đổi của binary/SDK; kiểm tra syscall mới có hợp lệ, có fallback, có profile tương thích không; test trong staging và chỉ cấp rule tối thiểu nếu cần.

## 30. Mẫu báo cáo phân tích kernel policy denial

Mẫu dưới đây tạo một đầu ra mà Dev, Platform và Security đều có thể sử dụng. Điền **giá trị thật đã được quan sát**, không chép nguyên ví dụ.

```text
CASE-ID: KP-LOG-007
Môi trường: staging / production
Cluster / namespace / Pod UID:
Container ID / image digest:
Node tại thời điểm xảy ra:
Process PID (host/container), executable:
Thời điểm UTC và khoảng quan sát:
Triệu chứng ứng dụng:
Syscall/path/errno hoặc HTTP response:
Nguồn log: app / audit / kernel journal / kubelet / CNI / API
Trích dẫn event (đã redaction dữ liệu nhạy cảm):
Policy type: SECCOMP / AppArmor / SELinux / DAC / OTHER / UNKNOWN
Mode: enforce / complain / permissive / unknown
Trạng thái policy/config: từ manifest hay đã xác minh runtime?
Giả thuyết nguyên nhân:
Bằng chứng ủng hộ:
Bằng chứng phản biện / thông tin còn thiếu:
Tác động nghiệp vụ và dữ liệu:
Đề xuất sửa theo least privilege:
Chủ sở hữu / phạm vi thay đổi / thời hạn:
Kết quả test chức năng sau sửa:
Kết quả test bảo mật sau sửa:
Kết luận: CONFIRMED / LIKELY / INCONCLUSIVE
```

### 30.1. Ví dụ kết luận có chất lượng

> “Trong lần khởi chạy `report-worker` ở node N, audit có event AppArmor enforce từ chối quyền ghi lên đường `/var/lib/reports/output.json`; event khớp khung thời gian lỗi ứng dụng và executable. Manifest sau rollout đổi đường ghi, trong khi profile chưa cho phép vùng mới. Đã sửa ứng dụng để ghi vào volume báo cáo được cho phép, không nới profile toàn cục. Test chức năng và audit sau thay đổi không ghi nhận từ chối ở luồng hợp lệ.”

Đây là **ví dụ cách viết**, không phải tuyên bố về một sự cố thật. Kết luận cụ thể cần bằng chứng từ môi trường thật.

### 30.2. Khi nào nên kết luận `INCONCLUSIVE`?

- Không biết Pod cũ đã chạy trên node nào.
- Kernel audit không được thu thập hoặc đã hết retention.
- Lỗi ứng dụng thiếu errno/syscall context.
- Không xác định được profile áp cho process.
- Có nhiều nguyên nhân cùng hợp lý, chưa tái hiện được hoặc chưa có quyền xác minh.

**Không suy đoán để biến mọi ticket thành CONFIRMED.** Nêu rõ khoảng thiếu và hành động thu thêm evidence giúp cải thiện thiết kế observability về lâu dài.

## 31. Checklist nghiệm thu quy trình triage

Trước khi đóng một trường hợp “bị policy chặn”, hãy kiểm tra:

- [ ] Đã phân loại lỗi ứng dụng, kernel syscall, Kubernetes API/admission, network hay dịch vụ đích.
- [ ] Biết cluster, namespace, Pod UID, container ID, image digest và node tại thời điểm lỗi.
- [ ] Có timestamp UTC và khoảng đối chiếu giữa app/kubelet/kernel/audit logs.
- [ ] Nếu có event SECCOMP, đã kiểm tra `arch`, `syscall` và `code`.
- [ ] Nếu có event AppArmor, đã xem `operation`, `profile`, `requested_mask` và `denied_mask`.
- [ ] Nếu có event SELinux, đã xem `scontext`, `tcontext`, `tclass` và `permissive`.
- [ ] Không suy từ việc không thấy event rằng policy chắc chắn không liên quan.
- [ ] Đã kiểm tra UID/GID, capabilities, userns, volume/mount và filesystem khi liên quan.
- [ ] Đã loại trừ `EROFS`, DAC/ACL, network/RBAC, OOM và lỗi khởi tạo trước runtime khi phù hợp.
- [ ] Không dùng `kubectl logs` như nguồn duy nhất để kết luận kernel audit.
- [ ] Không tự yêu cầu host root hoặc in secrets để điều tra vấn đề thông thường.
- [ ] Đã ghi giả thuyết, bằng chứng, mức tin cậy và owner cho thông tin còn thiếu.
- [ ] Biện pháp sửa đúng phạm vi chức năng, không vô hiệu hóa security baseline toàn cục.
- [ ] Test tương thích và test hồi quy bảo mật sau khi thay đổi.
- [ ] Đã xác minh policy thực thi trở lại cùng image/node/runtime cần thiết.
- [ ] Nếu là sự kiện đáng ngờ, đã đánh giá credential, node và các workload liên quan theo runbook.

## 32. Thuật ngữ quan trọng

- **System call (syscall):** Giao diện mà chương trình dùng để yêu cầu dịch vụ từ Linux kernel.
- **`errno`:** Mã lỗi mô tả nguyên nhân một syscall/thao tác không hoàn thành thành công.
- **Kernel audit:** Cơ chế tạo sự kiện kiểm toán một số hoạt động và quyết định bảo mật của kernel.
- **`SECCOMP` event:** Bản ghi audit liên quan xử lý một syscall bởi chính sách seccomp.
- **Seccomp action:** Hành động khi syscall khớp policy: cho phép, trả lỗi, log, signal, kill hoặc cơ chế khác tùy hỗ trợ.
- **`arch`/`syscall`:** Kiến trúc ABI và số syscall; cần đọc cùng nhau để giải mã đúng.
- **AppArmor profile:** Chính sách Linux Security Module quy định quyền thao tác của chương trình/tài nguyên.
- **AppArmor enforce/complain:** Chế độ thi hành hoặc ghi nhận hành vi theo profile.
- **SELinux AVC:** Access Vector Cache decision/audit liên quan kiểm tra quyền SELinux.
- **`scontext`/`tcontext`:** Security context của chủ thể và đối tượng trong SELinux.
- **`tclass`:** Loại đối tượng SELinux đang được kiểm tra.
- **SELinux enforcing/permissive:** Chế độ từ chối theo policy hoặc ghi nhận trong khi cho phép theo điều kiện tương ứng.
- **DAC/ACL:** Cơ chế quyền dựa trên owner, group, mode và danh sách kiểm soát truy cập.
- **Linux capability:** Đơn vị đặc quyền của Linux, được quản lý độc lập với UID root trong nhiều trường hợp.
- **`NoNewPrivs`:** Cờ hạn đường nhận thêm đặc quyền qua `execve` theo quy tắc kernel.
- **Pod Security Admission:** Cơ chế Kubernetes đánh giá cấu hình Pod trước khi tạo/cập nhật theo chính sách.
- **NetworkPolicy:** Quy tắc lưu lượng mạng của Pod do dataplane/CNI hỗ trợ thực thi.
- **Runtime telemetry:** Dữ liệu tiến trình/syscall/file/network từ môi trường chạy workload.
- **Correlation:** Đối chiếu sự kiện giữa nguồn log theo thời gian, ID, process và quan hệ nghiệp vụ.
- **Least privilege:** Chỉ cấp quyền cần thiết, đúng đối tượng và trong phạm vi đã xác minh.
- **Defense in depth:** Phối hợp nhiều lớp kiểm soát để khi một lớp thất bại, lớp khác giảm rủi ro.

## 33. Tổng kết: tìm đúng nguyên nhân thay vì tắt cơ chế phòng vệ

Một thông báo “Permission denied” chỉ là **triệu chứng ở lớp ứng dụng**. Để xử lý đúng, người làm DevSecOps phải nối nó với **đúng thao tác, đúng tiến trình, đúng node, đúng policy và đúng thời điểm**.

Ghi nhớ năm nguyên tắc:

1. **Không có một loại log cho mọi lỗi.** Kernel audit, app logs, kubelet, Kubernetes Events, CNI và API logs phản ánh các phạm vi khác nhau.
2. **Một errno không tự chỉ ra thủ phạm.** `EPERM`, `EACCES`, `ENOSYS` và `EROFS` phải được đọc trong ngữ cảnh syscall, filesystem, capabilities và policy.
3. **Seccomp/AppArmor/SELinux có dấu vết khác nhau.** Đọc đúng trường của từng loại event; luôn xác minh chế độ enforce/complain/permissive và giới hạn thu log.
4. **Sửa theo least privilege.** Ưu tiên thay đổi hành vi ứng dụng, vùng ghi, quyền file, label hoặc một rule chính xác; không bật `privileged` hay hạ `Unconfined`/permissive trên diện rộng để “hết lỗi”.
5. **Kiểm chứng sau sửa bằng cả chức năng và bảo mật.** Ứng dụng phải hoạt động đúng, policy còn hiệu lực, và kết quả phải có bằng chứng tái lập được.

**Thông điệp cốt lõi:** Phân tích nhật ký chính sách kernel là kỹ năng nối **hành vi ứng dụng → quyết định của kernel → cấu hình runtime/host → tác động của workload**. Kỹ năng đó giúp đội DevSecOps đưa ra thay đổi có căn cứ, giữ vững phòng thủ nhiều lớp và xử lý sự cố container từ build, phân phối đến vận hành trong Kubernetes.

