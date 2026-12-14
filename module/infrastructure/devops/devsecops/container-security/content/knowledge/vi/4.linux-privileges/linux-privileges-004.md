# Loại bỏ capabilities mặc định rồi cấp quyền tối thiểu

> **Chương:** Đặc quyền Linux  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **Linux capabilities** chia các quyền truyền thống của root thành những đặc quyền riêng và vì sao container không nên giữ các quyền không sử dụng.
2. Phân biệt quyền UID/GID, các tập capability, đặc quyền `privileged`, `no_new_privs`, seccomp và các cơ chế AppArmor/SELinux.
3. Đọc các trường `CapInh`, `CapPrm`, `CapEff`, `CapBnd`, `CapAmb` trong `/proc/<pid>/status`; đối chiếu với cấu hình runtime và nhu cầu thực tế.
4. Thực hiện chiến lược **drop ALL, add tối thiểu** bằng Docker và Kubernetes `securityContext.capabilities`, có kiểm thử chức năng lẫn kiểm thử bảo mật.
5. Phân tích những ngoại lệ như cổng đặc quyền, ICMP, khả năng thay đổi cấu hình mạng, thao tác filesystem và các tác vụ giám sát; tránh cấp nhầm `CAP_SYS_ADMIN` hoặc `privileged`.
6. Đưa cấu hình quyền tối thiểu vào quy trình build, admission, giám sát runtime và ứng phó sự cố.

## 1. Vì sao container cần giảm capabilities?

Một tiến trình Linux thường thực hiện được một thao tác dựa trên nhiều điều kiện: UID/GID và mode của file, Linux capabilities, cơ chế Linux Security Module, seccomp, namespace, mount, quyền trên thiết bị và chính sách bên ngoài kernel. Trong hệ thống truyền thống, tài khoản root thường được xem như người có nhiều đặc quyền. **Capabilities** chia một phần những đặc quyền này thành các đơn vị cụ thể, giúp không phải trao toàn bộ quyền của root chỉ để làm một thao tác đơn lẻ.

Ví dụ:

- Một server chỉ cần nhận HTTP trên cổng 8080 **thường không cần capability đặc biệt**.
- Một ứng dụng muốn lắng nghe cổng TCP nhỏ hơn 1024 **có thể** cần `CAP_NET_BIND_SERVICE`, tùy cấu hình `net.ipv4.ip_unprivileged_port_start` và môi trường.
- Một công cụ muốn thay đổi interface, route hoặc một số thiết lập firewall thường cần `CAP_NET_ADMIN` trong namespace liên quan.
- Một công cụ muốn dùng raw socket trong nhiều trường hợp cần `CAP_NET_RAW`; tuy nhiên một số thao tác ping ICMP có thể sử dụng datagram socket theo chính sách hệ thống mà không cần capability này.

Khi container runtime tự cấp một bộ capability mặc định rộng hơn nhu cầu ứng dụng, việc ứng dụng bị xâm nhập có thể trở nên nguy hiểm hơn. Kẻ tấn công không tự động chiếm được host chỉ vì có một capability, nhưng **mỗi quyền không cần thiết mở thêm thao tác và đường khai thác** trong phạm vi tài nguyên mà tiến trình có thể chạm tới.

Chiến lược trong bài là:

> **Khởi đầu không có Linux capabilities được cấp bởi runtime; bổ sung đúng capability thật sự cần, với lý do, chủ sở hữu, thử nghiệm và thời hạn xem xét.**

Đây là thực hành **least privilege** trong mô-đun DEVSECOPS_CONTAINER_SECURITY: bảo mật image ngay từ thiết kế, kiểm soát quyền khi triển khai Kubernetes và theo dõi hành vi đặc quyền trong quá trình chạy. Nó hỗ trợ — nhưng không thay thế — quét lỗ hổng, SBOM, bảo vệ registry, secret management, network policy và incident response.

## 2. Root, UID/GID và capabilities là những khái niệm khác nhau

### 2.1. Không nên đồng nhất “root” với “đủ mọi quyền”

Trên Linux, UID 0 truyền thống gắn với quyền root. Tuy nhiên việc kiểm tra quyền thực tế còn phụ thuộc:

- **User namespace:** root bên trong user namespace có thể ánh xạ sang UID không đặc quyền trên host.
- **Capability sets:** kernel kiểm tra tiến trình có capability thích hợp trong user namespace liên quan hay không.
- **Bounding set:** hạn chế các capability có thể được giành thêm qua các quy tắc thực thi chương trình.
- **Seccomp:** giới hạn lời gọi hệ thống, ngay cả khi tiến trình có capability.
- **AppArmor/SELinux:** đặt thêm các kiểm tra bắt buộc trên những thao tác được phép.
- **Mount và filesystem:** một thư mục read-only không tự thành writable vì tiến trình có `CAP_NET_ADMIN`.
- **Container runtime:** chế độ `privileged`, cấu hình namespace và danh sách thiết bị được đưa vào container ảnh hưởng đáng kể phạm vi quyền.

**Chạy bằng UID khác 0 là biện pháp hữu ích**, nhưng không bảo đảm mọi capability đã bị thu hồi. Ngược lại, một tiến trình UID 0 vẫn có thể bị giới hạn bởi danh sách capability, seccomp và các lớp bảo vệ khác. Cách tiếp cận tốt là **đồng thời** chạy non-root và giảm capabilities.

### 2.2. “Container isolation” không phải đường biên kernel cứng

Container thường dùng chung kernel với node. Nếu cấp quyền mạnh như `CAP_SYS_ADMIN` cùng với những quyền truy cập host không phù hợp, khả năng can thiệp kernel/resource hoặc tận dụng lỗi runtime tăng lên. Giới hạn quyền không thể làm một kernel lỗi trở nên an toàn tuyệt đối; nó nhằm **giảm bề mặt tấn công và giới hạn tác động**.

```mermaid
flowchart TD
  A["Ứng dụng trong container"]
  A --> U["UID/GID, file permissions"]
  A --> C["Linux capability sets"]
  A --> S["Seccomp syscall policy"]
  A --> L["AppArmor / SELinux khi có"]
  A --> N["Namespaces, mount, thiết bị"]
  U --> K["Kernel kiểm tra quyền cho thao tác"]
  C --> K
  S --> K
  L --> K
  N --> K
  K --> R["Cho phép hoặc từ chối thao tác"]
```

Sơ đồ chỉ mô tả các lớp kiểm soát, **không phải thứ tự thực thi chính xác trong kernel**. Một thao tác có thể bị từ chối vì nhiều nguyên nhân; nhìn một thông báo `EPERM` chưa đủ để kết luận thiếu capability.

## 3. Năm tập capabilities của tiến trình

Linux theo dõi capability theo nhiều tập khác nhau. Các tập này có quan hệ với việc tiến trình thực thi chương trình mới (`execve`), quyền được sử dụng và phạm vi quyền có thể kế thừa.

| Tập | Trường trong `/proc/<pid>/status` | Vai trò khái quát |
|---|---|---|
| **Permitted** | `CapPrm` | Các capability mà tiến trình hiện được phép sử dụng; tập effective phải phù hợp với quyền đã được permitted |
| **Effective** | `CapEff` | Các capability kernel thường xét khi tiến trình thực hiện thao tác đặc quyền |
| **Inheritable** | `CapInh` | Tham gia quy tắc chuyển quyền khi `execve` và file capabilities |
| **Bounding** | `CapBnd` | Giới hạn trên đối với quyền có thể nhận qua cơ chế thực thi file; bỏ capability khỏi bounding set có tác động lâu dài đối với chuỗi tiến trình theo semantics kernel |
| **Ambient** | `CapAmb` | Cho phép một số capability duy trì qua `execve` chương trình không đặc quyền khi đáp ứng điều kiện; phải thuộc cả permitted và inheritable |

Không nhất thiết các tập trên giống nhau. Vì vậy:

- `CapEff=0` tại thời điểm đo **chưa chứng minh** mọi khả năng tăng quyền qua `execve` đều bị loại trừ.
- Một capability nằm trong `CapBnd` không đồng nghĩa tiến trình đang có nó trong `CapEff`.
- Quyền effective có thể thay đổi khi tiến trình chạy chương trình mới, đổi UID hoặc cấu hình capability khác theo các quy tắc kernel.
- Một số chương trình còn có **file capabilities**, được gắn trên executable và có thể tác động đến quyền sau `execve` nếu bounding set, `no_new_privs` và các kiểm soát khác cho phép.

### 3.1. Quan sát capability của đúng tiến trình

```bash
# Từ bên trong container hoặc VM lab có /proc:
grep -E '^(Name|Uid|Gid|NoNewPrivs|Cap(Inh|Prm|Eff|Bnd|Amb)):' /proc/self/status

# Nếu cần đọc tiến trình PID 1 của container (trường hợp này có thể khác shell đang chạy):
grep -E '^(Name|Uid|Gid|NoNewPrivs|Cap(Inh|Prm|Eff|Bnd|Amb)):' /proc/1/status
```

Ví dụ minh họa cho một tiến trình đã được hạn chế nghiêm ngặt:

```text
Name:           app
Uid:            10001   10001   10001   10001
NoNewPrivs:     1
CapInh:         0000000000000000
CapPrm:         0000000000000000
CapEff:         0000000000000000
CapBnd:         0000000000000000
CapAmb:         0000000000000000
```

Đây là **ví dụ giả định**; kết quả thật còn phụ thuộc runtime, kernel, chính sách cluster và tiến trình đang quan sát. Các giá trị hex là bitmask, không phải số lượng capability. Công cụ như `capsh --decode` hoặc `getpcaps` giúp giải mã nhưng thường **không có sẵn** trong image production tối giản:

```bash
# Trên VM lab đã cài libcap tools:
capsh --decode=00000000a80425fb
getpcaps 1234  # Thay 1234 bằng PID được phép quan sát.
```

**Thận trọng:** Công cụ đọc `/proc` có thể nhìn thấy trạng thái **của shell mới** chứ không phải tiến trình ứng dụng gốc. Nếu ứng dụng có nhiều thread, quyền là thuộc tính áp dụng ở cấp task/thread theo cơ chế Linux; khi điều tra cần xác định đúng task và vị trí đang chạy.

### 3.2. `no_new_privs` dùng để làm gì?

Khi `no_new_privs` được bật cho tiến trình, `execve` không được phép mang lại đặc quyền mới mà tiến trình không thể thực hiện trước đó; trạng thái này truyền xuống tiến trình con và không thể tắt lại trong chuỗi đó.

Trong Docker, tùy runtime có thể bật bằng `--security-opt=no-new-privileges`. Trong Kubernetes, trường `allowPrivilegeEscalation: false` thường yêu cầu runtime đặt cờ `no_new_privs` cho container trên Linux.

Nhưng **không được nhầm**:

- `no_new_privs` không tự bỏ mọi capability đang effective.
- `capabilities.drop: ["ALL"]` không tự thay thế seccomp, LSM hay kiểm soát user.
- `allowPrivilegeEscalation: false` không thể được kỳ vọng có cùng tác dụng khi container chạy `privileged` hoặc được cấp `CAP_SYS_ADMIN`; Kubernetes ghi nhận các trường hợp ngoại lệ tương ứng.

Muốn giảm quyền có hệ thống phải thiết kế các lớp cùng nhau, không dựa vào một field đơn lẻ.

## 4. Hiểu capability nào nên được xem xét

Linux có nhiều capability và danh sách chính xác thay đổi theo kernel. Dưới đây là **những capability thường xuất hiện khi thiết kế container**, không phải danh sách đầy đủ.

| Capability | Thao tác liên quan (ví dụ) | Vì sao nên thận trọng | Giải pháp ưu tiên |
|---|---|---|---|
| `CAP_NET_BIND_SERVICE` | Bind TCP/UDP vào cổng đặc quyền theo cấu hình mạng | Tăng quyền mạng không cần thiết nếu ứng dụng dùng port cao | Chạy ứng dụng ở port >=1024, dùng Service/Ingress chuyển tiếp |
| `CAP_NET_RAW` | Một số raw/packet socket và thao tác gói cấp thấp | Tăng khả năng tạo/quan sát một số loại gói, tác động môi trường mạng | Không cấp cho ứng dụng thường; xem cơ chế ICMP không cần raw socket |
| `CAP_NET_ADMIN` | Quản lý interface, route, firewall và thiết lập mạng liên quan | Rộng, không phù hợp với phần lớn app server | Để CNI/agent hạ tầng sở hữu thay đổi mạng |
| `CAP_SYS_ADMIN` | Nhiều thao tác quản trị hệ thống, mount, namespace và hơn nữa | Cực rộng; nhiều trường hợp được xem gần với “quyền quản trị tổng quát” | Tránh cấp; thiết kế lại workload/daemon đặc thù |
| `CAP_SYS_PTRACE` | Một số thao tác quan sát/điều khiển tiến trình khác | Có thể ảnh hưởng bí mật/quyền của tiến trình khác khi tiếp cận được | Debug có kiểm soát, không cấp đại trà cho Pod |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số kiểm tra mode file thông thường | Có thể đọc/ghi vượt ý định phân quyền filesystem | Đặt owner, nhóm và ACL đúng; mount dữ liệu tối thiểu |
| `CAP_DAC_READ_SEARCH` | Bỏ qua một số kiểm tra đọc/tìm kiếm file/dir | Tăng khả năng truy cập dữ liệu không dành cho workload | Cấp quyền file/volume đúng nhu cầu |
| `CAP_CHOWN` | Thay chủ sở hữu file trong điều kiện được phép | Có thể thay đổi ownership ngoài ý định | `COPY --chown` khi build, `runAsUser`/`fsGroup` khi cần |
| `CAP_SETUID` / `CAP_SETGID` | Thao tác thay UID/GID theo phạm vi kernel | Làm phức tạp phân tích danh tính tiến trình | Chạy với UID/GID cố định; tránh đổi danh tính runtime |
| `CAP_SETFCAP` | Thay file capabilities | Có thể điều chỉnh thuộc tính đặc quyền của executable | Quản lý binary trong pipeline build; không cấp khả năng thay file caps khi chạy |
| `CAP_MKNOD` | Tạo một số node thiết bị | Rủi ro khi đi cùng truy cập device/host không phù hợp | Tránh cấp thiết bị tùy ý; cấu hình device allowlist phù hợp |
| `CAP_SYS_RESOURCE` | Điều chỉnh một số giới hạn/quota/tài nguyên đặc quyền | Có thể phá giả định giới hạn của workload | Để cgroup/systemd/kubelet quản lý |
| `CAP_AUDIT_WRITE` | Ghi bản ghi audit theo khả năng kernel | Không phải app nào cũng cần; tăng surface vào audit subsystem | Gửi log qua agent/collector chuẩn |
| `CAP_BPF` / `CAP_PERFMON` | Một số thao tác BPF hoặc theo dõi hiệu năng tùy kernel | Có thể tăng mức tiếp cận tài nguyên kernel, đặc biệt trong công cụ quan sát | Tách agent quan sát đáng tin cậy, xét quyền và ranh giới node |

**Lưu ý kernel/namespace:** Việc kernel có chấp nhận capability cho một thao tác còn phụ thuộc user namespace có thẩm quyền với đối tượng, namespace của tài nguyên, cấu hình sysctl và LSM. `CAP_NET_ADMIN` “trong container” không đồng nghĩa có thể sửa mọi interface của host nếu chúng nằm ngoài namespace và tiến trình không có quyền với host.

### 4.1. Những giả định sai thường gặp

- **“Chạy root thì cần giữ mọi default capabilities.”** Không đúng: UID 0 không chứng minh từng capability là cần thiết.
- **“Drop CAP_NET_RAW sẽ chặn toàn bộ ping và mọi packet mạng.”** Không đúng dưới dạng khẳng định chung: TCP/UDP thường vẫn hoạt động; một số phương án ICMP ping không cần raw socket.
- **“Cần port 80 nên bắt buộc thêm NET_BIND_SERVICE.”** Chưa chắc: Linux có cấu hình `net.ipv4.ip_unprivileged_port_start` trong network namespace; một số môi trường container đã cho phép bind cổng thấp bằng UID không đặc quyền.
- **“Dùng CAP_SYS_ADMIN để sửa mọi lỗi permission.”** Rất nguy hiểm và không có cơ sở: lỗi có thể do file permissions, seccomp, LSM, read-only filesystem, user namespace hoặc chính ứng dụng.
- **“Default Docker capabilities giống nhau trên mọi phiên bản/platform.”** Không nên giả định: hãy kiểm tra runtime đang dùng và chính sách của cluster.

## 5. Chiến lược thực hành: drop ALL rồi add theo bằng chứng

Một quy trình nhất quán giúp giảm rủi ro “tắt kiểm soát để sửa lỗi”:

```mermaid
flowchart TD
  A["Liệt kê thao tác ứng dụng cần"]
  B["Chạy non-root; drop ALL"]
  C["Bật no_new_privs; seccomp/LSM"]
  D["Kiểm thử chức năng và tải"]
  E{"Có thao tác thật sự bị chặn?"}
  F["Phân loại lỗi: file, syscall, network, capability"]
  G{"Có cách không cần capability?"}
  H["Đổi thiết kế/cấu hình: port cao, ownership, CNI, helper"]
  I["Chỉ add capability cụ thể có bằng chứng"]
  J["Đọc CapEff/CapBnd và test lỗi âm"]
  K["Review, policy, giám sát và ghi ngoại lệ"]
  A --> B --> C --> D --> E
  E -->|"Không"| J
  E -->|"Có"| F --> G
  G -->|"Có"| H --> D
  G -->|"Không"| I --> D
  J --> K
```

### 5.1. Bước 1 — Lập danh mục hành vi cần quyền

Tìm hiểu ứng dụng **làm gì thật sự** ở build/startup/runtime. Ghi vào bảng:

| Thao tác | Khi nào xảy ra? | Quyền hiện tại | Cách làm không cần quyền đặc biệt | Bằng chứng |
|---|---|---|---|---|
| Listen TCP 8080 | Runtime | Thường không cần capability | Dùng port không đặc quyền | Kết nối từ client thử thành công |
| Listen TCP 80 | Runtime | Có thể cần `NET_BIND_SERVICE` | Dùng 8080 + Service/Ingress, hoặc xác minh sysctl | Binding test và giá trị sysctl |
| Thay owner thư mục | Startup | Có thể cần `CHOWN`/quyền phù hợp | Đặt owner khi build hoặc chuẩn bị volume | File owner, startup log |
| Cập nhật route hoặc iptables | Runtime | Có thể cần `NET_ADMIN` | Chuyển trách nhiệm cho CNI/agent nền tảng | Thiết kế luồng và cấu hình |
| Gửi ICMP | Health check | Phụ thuộc kiểu socket và cấu hình | Dùng TCP/HTTP probe phù hợp, hoặc ping socket | Test trên kernel đích |
| Theo dõi process khác | Diagnostic | Có thể cần quyền ptrace | Telemetry agent và debug workflow | Quy trình điều tra được phê duyệt |

Không cấp capability chỉ vì một library, Dockerfile hoặc ví dụ trên Internet ghi “cần root”. Phải xác định thao tác nào thực sự thất bại và có lựa chọn an toàn hơn không.

### 5.2. Bước 2 — Chạy container không đặc quyền

Baseline nên gồm:

1. UID/GID riêng, không phải root khi ứng dụng hỗ trợ.
2. Drop mọi capability runtime không cần.
3. `no_new_privs` hoặc `allowPrivilegeEscalation: false` theo nền tảng.
4. Seccomp runtime-default và LSM profile phù hợp.
5. Root filesystem chỉ đọc khi có thể; mount volume writable vào đúng vị trí cần ghi.
6. Không bật `privileged`, `hostPID`, `hostNetwork`, `hostPath`, device passthrough hoặc socket host nếu không có nhu cầu đã review.

### 5.3. Bước 3 — Kiểm thử cả tình huống bình thường lẫn thất bại

Một app “khởi động thành công” chưa đủ. Nên thử:

- Startup, migration và reload cấu hình.
- Kết nối network, TLS, DNS, bind port.
- Ghi file cache/temp, log và dữ liệu trên volume.
- Chạy job định kỳ, xử lý request lỗi, xử lý concurrency/worker.
- Graceful shutdown, health probe, rolling deployment.
- Yêu cầu không hợp lệ hoặc thao tác không được phép **phải thất bại**.

Kiểm tra log và số liệu để tránh việc workload âm thầm bỏ qua lỗi rồi giảm chức năng; những sai sót này có thể chỉ xuất hiện sau nhiều giờ vận hành.

### 5.4. Bước 4 — Khi thấy `EPERM` hoặc `EACCES`

Không lập tức thêm capability. Hãy phân tích:

| Quan sát | Nhóm nguyên nhân có thể | Cách kiểm chứng |
|---|---|---|
| Không bind được port thấp | Capability/`ip_unprivileged_port_start`, port đã được sử dụng, địa chỉ không có | `ss`, sysctl, app log, CapEff; kiểm tra port 8080 |
| Không tạo file trong thư mục | Ownership/mode, mount read-only, LSM, filesystem | `id`, `stat`, mount flags, LSM audit |
| Syscall trả `EPERM` | Capability, seccomp, user namespace, LSM, quyền thiết bị | So sánh profile/policy, audit và syscall bị chặn |
| Không sửa được route/iptables | `NET_ADMIN`, network namespace, công cụ/kênh mạng không cho phép | Kiến trúc mạng, logs, yêu cầu chức năng thực |
| Không mở được raw socket | `NET_RAW`, sysctl, seccomp hoặc runtime profile | Test kiểu socket, CapEff, kernel configuration |
| `Operation not permitted` khi mount | `SYS_ADMIN`, namespace, seccomp, mount policy | Tránh mount trong app; dùng volume khai báo trước |

Nếu sử dụng `strace` trong môi trường phát triển, nó có thể tiết lộ dữ liệu trong syscall và có thể bị giới hạn bởi kernel/LSM. Hãy khởi chạy app được phép từ đầu dưới công cụ chẩn đoán ở môi trường thử nghiệm; **không cấp `CAP_SYS_PTRACE` cho production chỉ để tiện debug**.

### 5.5. Bước 5 — Chỉ thêm capability cụ thể khi không có lựa chọn tốt hơn

Mỗi ngoại lệ phải trả lời:

| Trường | Ví dụ |
|---|---|
| Thao tác cần thiết | Bind TCP 80 trong môi trường có `ip_unprivileged_port_start=1024` |
| Capability đề nghị | `NET_BIND_SERVICE` |
| Lý do không dùng phương án khác | Ràng buộc tương thích đã có owner/phê duyệt |
| Phạm vi | Chỉ container `web` trong Pod cụ thể |
| Kiểm tra | Thử bind với/không với capability, kiểm tra `CapEff` và response |
| Kiểm soát bù trừ | Non-root, no-new-privs, seccomp, read-only filesystem |
| Người chịu trách nhiệm | Chủ ứng dụng + reviewer nền tảng/bảo mật |
| Ngày rà soát | Khi thay base image, runtime, cổng hoặc workload identity |

Đừng dùng `privileged: true` hoặc `--cap-add=ALL` như “giải pháp tạm” vì chúng làm mất giá trị kiểm soát và che giấu nguyên nhân.

## 6. Ví dụ Docker: drop ALL là baseline

Các lệnh dưới đây minh họa **Docker Engine trên Linux**. Không thực thi trực tiếp trên host sản xuất. `registry.example.com` và digest giả chỉ là placeholder: thay bằng image chẩn đoán **đã xác minh, cho phép sử dụng và có shell + các tiện ích `cat`/`grep`** trong lab.

### 6.1. Chạy một tiến trình không có capability

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --network=none \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_REAL_DIGEST \
  sh -c '
    echo "UID/GID:"
    id
    echo "Capability sets and no_new_privs:"
    grep -E "^(Uid|Gid|NoNewPrivs|Cap(Inh|Prm|Eff|Bnd|Amb)):" /proc/self/status
  '
```

**Kỳ vọng:** các quyền được cấp bởi runtime qua `--cap-drop=ALL` không có trong bounding/effective theo cấu hình thông thường. Dữ liệu thực tế cần được đọc và kiểm tra; một số runtime có cách xử lý file/ambient capability riêng, và một cờ đơn lẻ không thay thế việc kiểm chứng.

**Vì sao `--network=none`?** Đoạn lab chỉ cần đọc `/proc` nên không cần network. Để kiểm tra một HTTP server thật, phải thay bằng network có chủ đích và thêm các ca thử ingress/egress. `--read-only` cũng chỉ phù hợp khi image không cần ghi vào root filesystem; nếu cần cache/temp thì mount một thư mục riêng với giới hạn thích hợp.

### 6.2. So sánh với runtime default một cách có kiểm soát

Ở môi trường lab, có thể chạy **cùng image và ứng dụng chẩn đoán** theo cấu hình default của runtime rồi so sánh `CapEff`/`CapBnd`. Lưu kết quả ở biên bản đánh giá, không đưa credential hoặc dữ liệu môi trường nhạy cảm vào artifact công khai.

```bash
# Chỉ để quan sát baseline của runtime trên máy lab:
docker run --rm --network=none \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_REAL_DIGEST \
  sh -c 'grep -E "^Cap(Eff|Bnd):" /proc/self/status'
```

Không nên suy “Docker mặc định cấp đúng N capabilities” như một hằng số. Danh sách mặc định có thể thay đổi theo phiên bản runtime, distro, rootless mode và cấu hình daemon; kết quả quan sát trên một máy **không thể thay bằng kiểm chứng ở production**.

### 6.3. Cấp lại quyền chỉ cho một nhu cầu

Nếu môi trường thực sự cần `NET_BIND_SERVICE`, cấu hình Docker có thể như sau:

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  --security-opt=no-new-privileges \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_REAL_DIGEST \
  sh -c 'grep -E "^Cap(Inh|Prm|Eff|Bnd|Amb):" /proc/self/status'
```

Lệnh minh họa **khai báo ý định cấp quyền**, không bảo đảm capability xuất hiện trong `CapEff` của mọi tiến trình non-root trên mọi runtime. Khi tiến trình đổi UID hoặc `execve`, cách kernel/runtime áp dụng permitted/effective/ambient cũng ảnh hưởng quyền cuối cùng. Cần đọc sets trong **tiến trình ứng dụng thật** và chạy phép thử chức năng.

Khi có thể, đổi ứng dụng lắng nghe từ TCP 80 sang 8080, để reverse proxy/Service/Ingress xử lý cổng công khai. Khi đó không cần cấp `NET_BIND_SERVICE` chỉ cho mục tiêu bind cổng thấp.

### 6.4. Vai trò của file capabilities và `setcap`

Linux cho phép đặt file capabilities lên executable. Trên VM lab, một lệnh như:

```bash
# Minh họa cú pháp, KHÔNG áp dụng lên executable production nếu chưa review.
getcap /path/to/executable
# sudo setcap cap_net_bind_service=+ep /path/to/executable
```

có thể làm file được quyền đề nghị capability lúc thực thi theo semantics kernel. Nhưng kết quả chịu ràng buộc bởi `no_new_privs`, bounding set, thuộc tính file, mount option, user namespace và runtime. **Nếu đã drop capability khỏi bounding set thì không nên tìm cách “phục hồi” nó qua `setcap`.**

File capabilities không phải phương án thay thế mặc định cho drop ALL, và đặc biệt không nên gắn các quyền rộng cho binary chỉ để sửa lỗi thiếu quyền khi khởi động.

## 7. Kubernetes: `securityContext.capabilities`

Trên Kubernetes Linux workload, quyền runtime được khai báo trong `securityContext` **của từng container**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  namespace: inventory
spec:
  replicas: 2
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/apps/inventory-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
```

### 7.1. Đọc manifest đúng phạm vi

| Field | Tác dụng | Điều phải kiểm chứng |
|---|---|---|
| `capabilities.drop: ["ALL"]` | Yêu cầu runtime loại bỏ các capability được cấp mặc định cho container | Đọc capability set của tiến trình; app có chạy đủ chức năng? |
| `capabilities.add` | Bổ sung capability có chủ đích sau khi drop | Có thật cần không? Có được admission policy cho phép? |
| `allowPrivilegeEscalation: false` | Giảm khả năng giành thêm quyền qua `execve` trên Linux | `NoNewPrivs` của tiến trình và các trường hợp ngoại lệ |
| `runAsNonRoot: true` | Yêu cầu tiến trình không chạy root theo kiểm tra runtime | UID thực, UID image, khả năng chạy startup |
| `runAsUser: 10001` | Chọn UID cụ thể cho tiến trình | Quyền đọc app và ghi volume |
| `seccompProfile.type: RuntimeDefault` | Dùng profile seccomp mặc định của runtime | Runtime có profile phù hợp; syscall hợp lệ không bị chặn bất ngờ |
| `readOnlyRootFilesystem: true` | Root filesystem của container được mount read-only | Thư mục cần ghi đã có volume riêng, không còn ghi dữ liệu nhạy cảm ra image layer |
| `automountServiceAccountToken: false` | Không tự động mount token Kubernetes API vào Pod | Ứng dụng không cần gọi Kubernetes API; RBAC được xem riêng |

**Quan trọng:** Trường `capabilities` dùng trong `containers[].securityContext`, không phải đặt vào `spec.securityContext` ở cấp Pod. Pod-level security context có những field chung khác, nhưng capability add/drop là thiết lập theo từng container. Nếu Pod có sidecar, init container hoặc ephemeral debug container, phải kiểm tra từng thành phần theo chính sách tương ứng.

Việc đặt security context ở Pod không tự tạo bảo đảm an toàn cho image. Cần kiểm soát Dockerfile, base image, secret, SBOM, chữ ký, admission và runtime để bảo vệ các giai đoạn khác của vòng đời.

### 7.2. Ví dụ ngoại lệ: chỉ thêm `NET_BIND_SERVICE`

```yaml
containers:
  - name: legacy-web
    image: registry.example.com/apps/legacy-web@sha256:REPLACE_WITH_REAL_DIGEST
    ports:
      - containerPort: 80
    securityContext:
      runAsNonRoot: true
      runAsUser: 10001
      allowPrivilegeEscalation: false
      capabilities:
        drop:
          - ALL
        add:
          - NET_BIND_SERVICE
```

Đây là **đoạn cấu hình minh họa**, không phải một Pod manifest độc lập. Kubernetes dùng tên capability **không có tiền tố `CAP_`** trong `add`/`drop`; quy tắc này khác cách viết tên capability trong nhiều tài liệu kernel.

Nên ưu tiên bỏ nhu cầu bind cổng đặc quyền trước khi tạo ngoại lệ. Nếu phải cấp, hãy xác minh trên kernel/runtime hiện tại:

1. Giá trị `net.ipv4.ip_unprivileged_port_start` trong network namespace của Pod.
2. Tập `CapEff` và `CapBnd` của tiến trình sau khi chạy non-root.
3. Thử nghiệm bind port 80 với và không với capability.
4. Độ rộng rủi ro khi app bị xâm nhập và các lớp kiểm soát khác.

Không khẳng định “thêm `NET_BIND_SERVICE` sẽ luôn làm non-root bind được cổng thấp” trên mọi cấu hình, vì hiệu lực thực tế còn phụ thuộc cách runtime và kernel thiết lập capability sets.

### 7.3. Pod Security Admission và chuẩn Restricted

Kubernetes có **Pod Security Standards (PSS)** với các mức Privileged, Baseline và Restricted. Ở mức **Restricted** cho Linux workload, yêu cầu liên quan capabilities là:

- **Phải drop `ALL`**.
- Chỉ `NET_BIND_SERVICE` được phép trong danh sách capabilities **add**.
- Các yêu cầu khác như non-root, seccomp và không nâng đặc quyền phải được xem cùng nhau theo phiên bản PSS và OS tương ứng.

Không hiểu nhầm rằng PSS Restricted **tự cấp NET_BIND_SERVICE**; nó chỉ nêu giới hạn các capability **được thêm** khi workload khai báo.

Ví dụ bật admission cho namespace thử nghiệm, với kiểm soát phiên bản PSS theo policy tổ chức:

```bash
# Lab namespace đã tạo trước; lệnh cập nhật label của namespace.
kubectl label namespace inventory \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/audit=restricted \
  pod-security.kubernetes.io/warn=restricted \
  --overwrite
```

Lệnh sẽ thay đổi chính sách namespace, có thể chặn tạo/cập nhật Pod không đáp ứng yêu cầu. **Chỉ dùng trong namespace lab được cho phép**, không tự áp lên production. Nên dùng nhãn `pod-security.kubernetes.io/*-version` để ghim version khi cần đảm bảo policy không thay đổi theo nâng cấp cluster; lựa chọn version phải dựa vào phiên bản Kubernetes được hỗ trợ.

PSS/PSA là lớp admission chặn **cấu hình Pod không đạt chuẩn**, không phải trình quét image, công cụ phát hiện CVE hay runtime sandbox chống mọi khai thác.

## 8. Kiểm chứng bằng chứng thay vì chỉ nhìn YAML

Một cấu hình đã merge vào Git chưa chứng minh nó đang có hiệu lực ở workload. Quy trình kiểm chứng cần liên kết từ manifest tới tiến trình thực.

### 8.1. Đọc manifest của Pod đang chạy

```bash
# Không sửa cấu hình: xem Pod, label, container name và trạng thái.
kubectl get pods -n inventory -o wide

# Thay POD_NAME bằng tên Pod thực; kiểm tra spec được áp dụng.
kubectl get pod POD_NAME -n inventory -o yaml

# Đọc event nếu container không khởi động.
kubectl describe pod POD_NAME -n inventory
```

Tìm `spec.containers[].securityContext.capabilities` trong **Pod được tạo thật**, không chỉ file chart/source trước templating. Nhớ kiểm tra các init container và sidecar có thể có quyền khác. Với nhiều namespace, dùng quy trình inventory/policy để tránh bỏ sót workload khác.

### 8.2. Đọc sets của tiến trình trong container

Nếu image chứa `sh` và `grep`, cách đọc đơn giản:

```bash
kubectl exec -n inventory POD_NAME -c api -- \
  sh -c 'grep -E "^(Name|Uid|NoNewPrivs|Cap(Inh|Prm|Eff|Bnd|Amb)):" /proc/1/status'
```

**Giới hạn:** image distroless có thể không có shell; tiến trình PID 1 có thể là supervisor, không phải worker cần kiểm tra; và `kubectl exec` chỉ chạy khi quyền RBAC cho phép. Không nên thêm shell/debug tool vào image production chỉ để làm kiểm tra. Thay vào đó, dùng công cụ quan sát của nền tảng hoặc quy trình debug có kiểm soát trong môi trường cho phép.

### 8.3. Kiểm thử âm tính: thao tác bị cấm phải thực sự bị chặn

Một bộ kiểm thử chức năng và bảo mật có thể bao gồm:

| Ca thử | Kết quả mong đợi khi baseline đúng |
|---|---|
| Ứng dụng mở cổng 8080 | Thành công nếu network/port hợp lệ |
| Ứng dụng đọc config đã mount đúng quyền | Thành công |
| Ứng dụng ghi vào root filesystem chỉ đọc | Bị từ chối, trừ vị trí volume được phép |
| Tiến trình cố thay route/interface | Bị từ chối nếu thiếu `NET_ADMIN` và không có quyền khác |
| Tiến trình cố tạo raw socket đặc quyền | Bị từ chối theo loại socket, capability và kernel policy; kiểm chứng cụ thể |
| Tiến trình cố tăng quyền bằng setuid/file capability | Không đạt quyền mới nếu `no_new_privs` thực sự áp dụng |
| Ứng dụng gửi request mạng hợp lệ | Thành công theo network policy và authorization |
| Công cụ không có quyền truy cập host device/socket | Không truy cập được tài nguyên không được mount/cấp |

Chỉ thử trong **lab hoặc pipeline kiểm thử được phê duyệt**, với dữ liệu giả. Không thực hiện thao tác trái phép trên node/Pod của đội khác.

### 8.4. Lý do cần thử cả hai chiều

- Nếu app **thất bại** sau drop ALL, đó có thể là lỗi thiết kế quyền, nhưng cũng có thể do mount read-only hoặc seccomp.
- Nếu app **thành công**, chưa chứng minh nó không còn quyền nguy hiểm ngoài ý muốn; cần đọc CapEff/CapBnd và thử negative cases.
- Nếu thao tác “đáng ra phải bị cấm” vẫn thành công, có thể do kernel cho phép đường thay thế không cần capability, ví dụ bind port thấp trong namespace đã nới sysctl; phải xác định **kiểm soát nào** đang có tác dụng.

Mục tiêu không phải làm mọi thao tác thất bại, mà là tạo một **hợp đồng quyền**: chức năng hợp lệ chạy bình thường, thao tác ngoài nhu cầu bị chặn bởi lớp kiểm soát phù hợp.

## 9. Dockerfile và quyền được tạo ngay từ bước build

Drop capabilities nên được kết hợp với thiết kế image để ứng dụng ít cần quyền từ đầu.

### 9.1. Chạy binary bằng UID ổn định

Ví dụ Dockerfile multi-stage cho ứng dụng Go đơn giản, giả định binary không cần shell, mở cổng 8080 và không cần ghi vào root filesystem:

```dockerfile
# Ví dụ học tập: khi triển khai thật cần pin digest image và kiểm tra SBOM/CVE.
FROM golang:1.23 AS builder
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=builder /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

Đây là **ví dụ cấu trúc**, không phải pin an toàn cho production: các tag ở bước build/runtime cần được thay bằng digest image đã kiểm chứng, công cụ build phải xử lý dependency đáng tin cậy và kết quả scan/SBOM cần gắn với đúng artifact.

Việc `USER 65532:65532` trong image:

- Giúp app không khởi động mặc định dưới root.
- Không tự chứng minh runtime đã drop mọi capability.
- Không sửa quyền trên volume mount được cấp từ bên ngoài.
- Không ngăn image chứa executable gắn file capabilities hoặc có yêu cầu hệ thống khác nếu runtime/OS cho phép.

### 9.2. Tránh sửa quyền file bằng đặc quyền ở runtime

Một anti-pattern:

```bash
# Không khuyến nghị trong entrypoint production:
chown -R app:app /var/lib/my-app
```

Nếu entrypoint cần quyền thay owner cả cây thư mục, nhóm có thể bị cám dỗ giữ `CAP_CHOWN` và UID root. Ưu tiên:

1. Đặt owner cho file trong image khi build (`COPY --chown`).
2. Khai báo UID/GID phù hợp với workload.
3. Cấu hình volume và quyền ghi theo chính sách nền tảng; có thể dùng `fsGroup` khi phù hợp và kiểm tra hiệu ứng lên volume thực tế.
4. Chỉ khởi tạo dữ liệu bằng job có quyền tách biệt được review, không cấp quyền rộng cho app server.

Đối với image chạy non-root và filesystem chỉ đọc, hãy định nghĩa vị trí cache/temp rõ ràng và mount `emptyDir` hoặc volume được cấp phép nếu thật sự cần ghi.

### 9.3. Khớp thiết kế image với runtime

| Thiết kế image | Liên hệ tới quyền tối thiểu |
|---|---|
| App nghe trên 8080 | Tránh nhu cầu `NET_BIND_SERVICE` chỉ để bind cổng thấp |
| Binary không chạy lệnh quản trị node | Không cần `SYS_ADMIN`, `NET_ADMIN` |
| File và thư mục thuộc đúng UID khi build | Giảm nhu cầu `CHOWN` ở runtime |
| Không cài công cụ debug/packet capture vào image production | Thu nhỏ bề mặt có thể bị lạm dụng khi app bị xâm nhập |
| Không chứa secret, token hay key trong image | Hạn chế lộ dữ liệu nếu image bị đọc từ registry hoặc host |
| Base image tối giản, scan và SBOM | Giảm dependency không cần và hỗ trợ điều tra sự cố |

Giảm capabilities là một phần của **thiết kế ứng dụng có thể chạy không đặc quyền**, không chỉ là thêm vài dòng YAML ở cuối quy trình.

## 10. Ranh giới cấp quyền và những ngoại lệ nguy hiểm

### 10.1. `privileged` khác `cap-add`

Container `privileged` thường nhận mức đặc quyền và quyền truy cập rộng hơn rất nhiều so với một container add một capability; chính xác các cơ chế bị nới phụ thuộc runtime. Chế độ này có thể tác động đến thiết bị, LSM, seccomp và các biện pháp cô lập khác.

| Cấu hình | Ý nghĩa | Quyết định bảo mật |
|---|---|---|
| `drop: ["ALL"]` | Loại các capability mặc định của container | Baseline nên áp dụng cho phần lớn app |
| `drop ALL + add NET_BIND_SERVICE` | Ngoại lệ nhỏ cho mục đích cụ thể | Chỉ dùng khi nhu cầu đã xác minh và được phép |
| `add NET_ADMIN` | Mở quyền quản trị mạng trong phạm vi được cấp | Đa số app không nên có; giao cho agent nền tảng |
| `add SYS_ADMIN` | Quyền rất rộng, khó đánh giá | Tránh cho workload ứng dụng; review kiến trúc đặc biệt |
| `privileged: true` | Nới hàng loạt ranh giới bảo vệ | Không sử dụng để “sửa permission”; chỉ cho tác vụ nền tảng thật đặc biệt và có kiểm soát |

Nếu một agent hệ thống thật sự cần quyền cao, hãy tách nó khỏi ứng dụng nghiệp vụ, giới hạn scheduling/namespace/host access và quản trị bằng chính sách riêng. Không truyền đặc quyền của agent sang app cùng Pod nếu app không cần.

### 10.2. Seccomp và LSM không thay nhau

- **Capabilities** giới hạn các thao tác yêu cầu loại đặc quyền cụ thể.
- **Seccomp** lọc lời gọi hệ thống và có thể từ chối một số syscall ngay cả khi capability cho phép.
- **AppArmor/SELinux** kiểm soát việc tiếp cận đối tượng/tài nguyên theo chính sách của hệ thống.
- **Namespaces** tách phạm vi nhìn thấy và có thể ảnh hưởng nơi quyền được xét.
- **Cgroups** giới hạn CPU, bộ nhớ và số tiến trình; không trực tiếp điều khiển `CAP_NET_ADMIN`.
- **NetworkPolicy** kiểm soát đường kết nối được cho phép giữa workload khi CNI thực thi; không tự hạn chế mọi thao tác kernel.

Nếu app bị chặn thao tác, việc cấp một capability **có thể không giải quyết được** vì nguyên nhân nằm ở lớp khác. Điều đó thường là dấu hiệu cần tìm hiểu, không phải lý do tắt đồng loạt các lớp bảo vệ.

### 10.3. File capabilities và setuid trong image

Các executable có bit setuid/setgid hoặc file capabilities làm phức tạp phân tích quyền khi `execve`. Chúng không tự động vượt qua `no_new_privs`, bounding set và LSM, nhưng cần được kiểm tra trong quá trình xây dựng image.

Ví dụ kiểm tra một filesystem trong **lab image hoặc cây thư mục do mình sở hữu**:

```bash
# Chỉ chạy trên cây thư mục được phép kiểm tra.
find /opt/my-app -type f -perm /6000 -print

# Nếu có tiện ích getcap và quyền đọc metadata file:
getcap -r /opt/my-app 2>/dev/null
```

Không cần giữ setuid helper hoặc file capabilities nếu ứng dụng không có nhu cầu. Nếu thay đổi chúng trong quá trình build, cần kiểm thử lại và ghi vào SBOM/provenance hoặc tài liệu kiểm soát build theo khả năng hệ thống.

## 11. Threat modeling: capability thừa dẫn đến điều gì?

Vẽ đường đi từ ứng dụng bị khai thác tới thao tác kernel/tài nguyên có thể bị lạm dụng:

```mermaid
flowchart LR
  R["Request không tin cậy"]
  A["Ứng dụng bị khai thác"]
  C["Capability được runtime cấp"]
  O["Thao tác đặc quyền được kernel xét"]
  T["Tài sản: mạng, process, file, host"]
  R --> A --> C --> O --> T
  B["Drop ALL + non-root + no_new_privs"]
  S["Seccomp / LSM / namespace"]
  B -.-> C
  S -.-> O
```

Đường đi này **không có nghĩa** mọi capability dẫn thẳng đến host compromise. Hậu quả phụ thuộc capability, namespace và các kiểm soát còn lại. Nhưng khi một app không cần capability mà vẫn được cấp, việc cấp quyền đó tạo điều kiện để một lỗi application-level có thêm tác động.

| Đường tấn công | Capability/đặc quyền thừa | Hậu quả có thể có | Kiểm soát và kiểm chứng |
|---|---|---|---|
| App bị RCE cố thao tác mạng | `NET_ADMIN` | Thay route/iptables trong namespace có quyền; ảnh hưởng kết nối hay quan sát trong phạm vi đó | Drop ALL, test không thay được network settings |
| Công cụ bị chiếm tạo raw socket | `NET_RAW` | Tăng bề mặt thao tác với packet trong phạm vi được phép | Drop NET_RAW nếu không cần; thử chức năng networking bình thường vẫn chạy |
| App sửa owner file ngoài nhu cầu | `CHOWN` + volume mount rộng | Thay ownership dữ liệu mà app lẽ ra không quản lý | Build owner đúng, mount tối thiểu, test thao tác bị cấm |
| App mở rộng khả năng hệ thống | `SYS_ADMIN`, `privileged` | Tạo nhiều đường thao tác hệ thống vượt phạm vi ứng dụng | Chặn admission, thiết kế lại agent, review ranh giới node |
| Process theo dõi process khác | `SYS_PTRACE` | Có thể đọc trạng thái nhạy cảm của tiến trình tiếp cận được | Debug qua workflow riêng; test quyền quan sát |
| Chạy helper có thuộc tính đặc quyền | File caps/setuid + runtime permissive | Thay đổi quyền sau `execve` theo điều kiện kernel | NoNewPrivs, bounding set, inventory file caps, negative test |

### 11.1. Rủi ro còn lại sau drop ALL

Một app đã drop ALL vẫn có thể:

- Truy cập dữ liệu được cấp qua filesystem/volume hoặc API.
- Gửi request tới dịch vụ có đường mạng và credential hợp lệ.
- Bị lỗi trong code hoặc dependency, kể cả CVE nghiêm trọng.
- Tiêu thụ CPU/RAM/PIDs vượt mong đợi nếu thiếu cgroups/requests/limits.
- Ghi log chứa secret hoặc dùng token có RBAC quá rộng.
- Bị ảnh hưởng bởi lỗ hổng kernel/runtime chưa vá.

Do vậy **drop ALL là baseline quan trọng, không phải chứng nhận container an toàn tuyệt đối**.

## 12. Giám sát, policy và ứng phó sự cố

### 12.1. Theo dõi đặc quyền thực tế

| Tín hiệu | Ý nghĩa có thể có | Cách điều tra |
|---|---|---|
| Pod mới có `capabilities.add` | Tăng đặc quyền so với baseline | So sánh PR/manifest, owner, lý do và ngoại lệ |
| Workload mới có `privileged: true` | Bỏ qua một số kiểm soát cô lập | Kiểm tra admission event, owner, thay đổi deploy |
| `CapEff` của process khác expected | Runtime/file capability/UID/exec làm quyền khác dự tính | Đối chiếu Pod spec, runtime và trạng thái process |
| Syscall bị seccomp/LSM từ chối liên tục | Bug, thay đổi dependency hoặc hành vi lạ | Xác định syscall/process, workload, log và phiên bản image |
| Công cụ network administration xuất hiện trong app | Có thể là thao tác bất thường hoặc debug ngoài quy trình | Kiểm tra ai khởi chạy, nguồn image, endpoint và quyền thực tế |
| Bắt đầu truy cập host socket/device | Mở đường điều khiển host hoặc rò rỉ dữ liệu | Kiểm tra mount, service account, Pod security context |

Không kết luận “bị tấn công” chỉ từ một event. Nhiều lỗi permission là cấu hình sai, nhưng vẫn cần đánh giá khi một workload đột ngột xin quyền cao hoặc thay đổi runtime behavior.

### 12.2. Quy trình xử lý khi phát hiện capability không cần thiết

1. **Thu thập bằng chứng:** Pod name/namespace, node, image digest, runtime version, manifest, CapEff/CapBnd, service owner, event và timestamp.
2. **Đánh giá đường tấn công:** capability cho phép thao tác gì trong namespace nào? Có mount, device, network hoặc credential đi kèm không?
3. **Xác định tác động:** chỉ container, Pod, namespace, node hay liên quan tài sản dữ liệu bên ngoài?
4. **Giảm thiểu phù hợp:** chỉnh manifest/drop capability, hạn chế truy cập đích và credential, điều chỉnh rollout có giám sát; nếu nghi xâm nhập, phối hợp lưu bằng chứng theo quy trình ứng phó.
5. **Khắc phục gốc:** sửa ứng dụng/image/startup để không cần đặc quyền, thêm kiểm thử và admission guardrail.
6. **Xác minh sau triển khai:** đọc CapEff/CapBnd của process mới, chạy kiểm thử chức năng và kiểm thử thao tác bị cấm, theo dõi log/latency.
7. **Rút kinh nghiệm:** cập nhật baseline, ngoại lệ, người phê duyệt và tài liệu threat model.

Không tự ý xóa log hoặc thay đổi container bị nghi ngờ xâm nhập trước khi nhóm phản ứng sự cố đánh giá nhu cầu bảo toàn bằng chứng.

### 12.3. Phân chia trách nhiệm

| Nhóm | Quyết định/đầu việc chính | Bằng chứng cần bàn giao |
|---|---|---|
| Lập trình viên | Thiết kế app non-root, dùng port không đặc quyền, tránh thay ownership/runtime network, làm test | Dockerfile, chức năng hợp lệ chạy với drop ALL, log kiểm thử |
| Nền tảng/DevOps/SRE | Runtime defaults, seccomp, admission, Pod Security, policy và telemetry | Pod specs thực, enforcement test, baseline cgroup/namespace, log deploy |
| Bảo mật/AppSec/CloudSec/SOC | Threat model, review capability add, chấp thuận ngoại lệ và phát hiện runtime | Risk record, policy exception có hạn, kiểm tra tuân thủ, incident notes |

Không chuyển toàn bộ quyết định sang nhóm bảo mật: ứng dụng phải nêu **tác vụ thực sự cần đặc quyền**; nền tảng chịu trách nhiệm **cơ chế thực thi**; bảo mật giúp đánh giá **rủi ro và ngoại lệ**.

## 13. Tình huống thực tế

### Tình huống A — Ứng dụng legacy phải bind TCP 80

Một ứng dụng cũ chạy dưới UID 10001, startup báo không bind được port 80. Người vận hành đề xuất `privileged: true`.

**Cách phân tích đúng:**

1. Kiểm tra port đã có listener khác hay chưa, địa chỉ bind đúng không.
2. Đọc `net.ipv4.ip_unprivileged_port_start` của network namespace và capability set thực.
3. Ưu tiên cấu hình app nghe trên 8080, chuyển tiếp qua Kubernetes Service/Ingress.
4. Nếu bắt buộc giữ port 80, cân nhắc `NET_BIND_SERVICE` là ngoại lệ duy nhất, vẫn drop ALL, kiểm thử non-root và chính sách PSA.
5. Giám sát rollout và ghi lại lý do ngoại lệ.

**Kết luận:** Nhu cầu bind một cổng thấp không phải lý do cấp quyền quản trị node.

### Tình huống B — Ứng dụng muốn đổi iptables

Container báo không thể tạo rule iptables. Nhóm phát triển yêu cầu `CAP_NET_ADMIN`.

**Điều tra:** Vì sao app cần sửa firewall? Nhiệm vụ này thuộc CNI, proxy/agent hoặc nền tảng mạng? App thực sự chỉ cần gọi API trên một port hay phải điều khiển network namespace?

**Giải pháp ưu tiên:** Đưa cấu hình mạng ra lớp nền tảng, dùng Service/NetworkPolicy/egress gateway theo thiết kế. Nếu một network agent đặc thù cần quyền cao, chạy nó như thành phần được quản lý riêng, không chia sẻ đặc quyền với app nghiệp vụ.

**Kết luận:** Không cấp `NET_ADMIN` cho ứng dụng bình thường để giải quyết một lỗi khởi tạo không rõ nguyên nhân.

### Tình huống C — Drop ALL rồi image không ghi được log

Một container không ghi được `/var/log/app.log`. Nhóm cho rằng thiếu `CAP_DAC_OVERRIDE`.

**Điều tra:** `id`, `stat` của thư mục, owner/mode, volume mount, `readOnlyRootFilesystem`, LSM policy. Nếu root filesystem read-only, thêm `DAC_OVERRIDE` không tự biến nó thành writable.

**Giải pháp ưu tiên:** Ghi log ra stdout/stderr cho collector; nếu cần file, mount volume riêng với UID/GID phù hợp. Không mở toàn bộ quyền đọc/ghi filesystem chỉ để có một vị trí log.

### Tình huống D — Sidecar quan sát cần `SYS_PTRACE`

Một sidecar muốn thu thập stack trace của tiến trình ứng dụng ở production. Đội đề xuất thêm `SYS_PTRACE` cho cả Pod.

**Điều tra:** PID namespace có được chia sẻ không, scope debug là gì, dữ liệu nhạy cảm có thể bị đọc không, telemetry không đặc quyền có đáp ứng mục tiêu không?

**Giải pháp ưu tiên:** Quy trình debug có kiểm soát và phê duyệt theo môi trường, sử dụng quyền tối thiểu cho công cụ/phiên chẩn đoán. Không cấp capability này mặc định cho tất cả container.

### Tình huống E — Drop ALL nhưng scanner báo container chạy root

Manifest có `capabilities.drop: ["ALL"]` nhưng `runAsUser` không được đặt, image chạy với UID 0.

**Giải thích:** Drop capabilities giảm một lớp quyền, không biến UID thành non-root và không tự khắc phục các file permissions hoặc truy cập dữ liệu theo UID.

**Hướng xử lý:** Thiết kế image chạy non-root, đặt `runAsNonRoot: true` và `runAsUser` phù hợp, kiểm thử permissions/volumes, vẫn giữ drop ALL và các lớp bảo vệ khác.

## 14. Bài tập thực hành

### Bài tập 1 — Đọc capability sets

Giả sử một tiến trình có:

```text
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
NoNewPrivs: 1
```

Hãy trả lời:

1. Tiến trình có capability effective tại thời điểm đo không?
2. Vì sao cần xem cả `CapBnd` và `CapAmb`?
3. Có thể kết luận “ứng dụng không truy cập được bất kỳ secret nào” không?
4. Có thể kết luận “ứng dụng sẽ không thể bị DoS” không?

**Gợi ý:** Tất cả sets trong ví dụ đều bằng 0, nhưng filesystem/API permission, dữ liệu, cgroups và vulnerability của ứng dụng là các chủ đề khác.

### Bài tập 2 — Chọn quyền tối thiểu

Ánh xạ nhu cầu với hành động phù hợp:

| Nhu cầu | Đề xuất của nhóm | Bạn chấp nhận không? |
|---|---|---|
| App web nghe TCP 8080 | `drop ALL`, non-root | ? |
| App web nghe TCP 80 | `privileged: true` | ? |
| App cần ghi cache vào volume | Thêm `CAP_SYS_ADMIN` | ? |
| App muốn ping endpoint | Thêm `CAP_NET_RAW` ngay, chưa kiểm tra kiểu ICMP socket | ? |
| CNI agent quản lý route | Xem xét `NET_ADMIN` trong agent được quản lý và giới hạn namespace/quyền | ? |
| Công cụ debug production muốn đọc process khác | Thêm `SYS_PTRACE` vĩnh viễn cho mọi container | ? |

**Hướng đánh giá:** Chấp nhận baseline non-root/drop ALL cho app thông thường. Mọi yêu cầu mở quyền khác phải kiểm tra mục đích, lựa chọn không cần capability, phạm vi, biện pháp bù trừ và thời hạn.

### Bài tập 3 — Sửa manifest chưa an toàn

Đây là manifest **có chủ đích không an toàn, chỉ để phân tích**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: risky-api
spec:
  containers:
    - name: api
      image: registry.example.com/apps/risky-api@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        privileged: true
        capabilities:
          add: ["NET_ADMIN", "SYS_ADMIN"]
```

Yêu cầu:

1. Đề xuất `securityContext` phù hợp cho ứng dụng API nghe 8080, không cần thay route/iptables/mount.
2. Giải thích vì sao phải **bỏ `privileged`** thay vì chỉ bổ sung `drop: ["ALL"]` dưới một container vẫn privileged.
3. Thêm `runAsNonRoot`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]` và `seccompProfile: RuntimeDefault` tại đúng cấp.
4. Viết hai ca thử chức năng và hai ca thử thao tác đặc quyền bị từ chối.
5. Nếu ứng dụng hỏng sau thay đổi, mô tả cách xác định nguyên nhân trước khi add capability.

### Bài tập 4 — Thiết kế quyền cho Pod nhiều container

Một Pod gồm `api`, `metrics-sidecar` và `init-config`. `api` chỉ nghe TCP 8080; `metrics-sidecar` đọc metric qua HTTP; `init-config` chuẩn bị thư mục dữ liệu từ volume.

Hãy lập bảng theo từng container:

| Container | UID/GID | Capabilities cần add | Filesystem writable | Test xác minh |
|---|---|---|---|---|
| api | … | … | … | … |
| metrics-sidecar | … | … | … | … |
| init-config | … | … | … | … |

**Gợi ý:** Ban đầu đề xuất không add capability cho cả ba, chuẩn bị ownership/volume tại build hoặc qua cơ chế vận hành phù hợp. Nếu init container thực sự cần quyền khác, đó là một ngoại lệ phải đánh giá **đúng container**, không cấp lại quyền cho api.

### Bài tập 5 — Phân tích sự cố

Sau khi đổi manifest từ default capabilities sang drop ALL, một service không kết nối được database. Nhật ký báo `Permission denied`.

Hãy lập ít nhất sáu giả thuyết khác nhau liên quan đến capability, DNS/network, socket, thư mục chứa chứng chỉ, secret mount, `seccomp`, LSM và quyền UID. Với mỗi giả thuyết, nêu bằng chứng hoặc phép thử **không làm suy yếu production**.

**Gợi ý:** TCP connect thông thường không cần `NET_ADMIN`; lỗi có thể phát sinh khi mở certificate/key file, cấu hình network policy, DNS, địa chỉ sai hoặc ứng dụng cố thực hiện thao tác mạng phụ ngoài nhu cầu chính.

## 15. Checklist review trước khi phát hành

- [ ] Ứng dụng mô tả rõ thao tác cần quyền và lý do; không add capability chỉ vì ví dụ chung.
- [ ] Mọi container ứng dụng có `capabilities.drop: ["ALL"]`; danh sách `add` rỗng nếu không có bằng chứng.
- [ ] Nếu có capability được add, có owner, bằng chứng kiểm thử, hạn rà soát và chấp thuận ngoại lệ.
- [ ] Container chạy non-root khi khả thi, không dựa vào UID 0 cho startup.
- [ ] `allowPrivilegeEscalation: false` và seccomp/LSM được thiết kế đồng bộ.
- [ ] Không bật `privileged`, `SYS_ADMIN`, `NET_ADMIN` hoặc quyền quan sát process rộng ngoài nhu cầu được phê duyệt.
- [ ] Filesystem, volume và port được chuẩn bị để app không cần đặc quyền khi chạy.
- [ ] Đã xem xét init container, sidecar và container debug, không chỉ container chính.
- [ ] Admission/PSS Restricted hoặc policy tương đương có thử nghiệm enforcement trên cluster.
- [ ] Đọc lại manifest triển khai và capability sets của tiến trình thực, không chỉ source YAML.
- [ ] Các ca thử chức năng hợp lệ **thành công** và thao tác ngoài quyền **bị chặn** theo thiết kế.
- [ ] Có log, runtime monitoring, runbook xử lý khi capability bị từ chối hoặc bị lạm dụng.
- [ ] Image được build từ nguồn cho phép, kiểm tra CVE, SBOM, provenance/chữ ký và digest phù hợp.

## Tài liệu tham khảo

- [Linux manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): các capability, các tập của tiến trình, file capabilities và quan hệ với `execve`.
- [Linux manual — PR_SET_NO_NEW_PRIVS(2const)](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html): cơ chế không nhận thêm đặc quyền khi thực thi chương trình.
- [Docker — Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities): các cờ `--cap-drop` và `--cap-add`.
- [Kubernetes — Set the security context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `securityContext`, capabilities, seccomp và quyền tiến trình.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): yêu cầu Baseline/Restricted cho workload Linux.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): chế độ `enforce`, `audit`, `warn` và cấu hình policy theo namespace.
- [Kubernetes — Security for Linux Pods](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): các lớp kiểm soát kernel đối với Pod Linux.

**Thông điệp cốt lõi:** Bảo mật container theo nguyên tắc đặc quyền tối thiểu không có nghĩa “chạy với một vài capability cho tiện”. Quy trình đúng là **drop ALL theo mặc định**, làm ứng dụng chạy non-root và không cần đặc quyền khi có thể, **chỉ add capability dựa trên bằng chứng**, rồi kiểm tra trạng thái thực tế của tiến trình và duy trì guardrail trong CI/CD, Kubernetes admission và runtime.
