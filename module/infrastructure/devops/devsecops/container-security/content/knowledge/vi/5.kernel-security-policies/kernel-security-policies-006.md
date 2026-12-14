# Phối hợp seccomp, AppArmor hoặc SELinux với capabilities

Một container Linux có thể có PID namespace, mount namespace và root filesystem riêng, nhưng các tiến trình vẫn tương tác với **nhân Linux của node** qua system call, truy cập filesystem, socket, thiết bị và những giao diện kernel khác. Nếu chỉ giảm UID xuống non-root, một số quyền vẫn có thể được cấp qua Linux capabilities, mount, danh tính workload hoặc cấu hình runtime. Nếu chỉ bật seccomp, những system call được phép vẫn có thể được dùng để truy cập tài nguyên ngoài ý muốn. Nếu chỉ có AppArmor hoặc SELinux, bộ chính sách kiểm soát truy cập vẫn cần bổ trợ bằng giới hạn syscall và đặc quyền.

Bài thuộc chương **Chính sách kernel** của học phần **DEVSECOPS_CONTAINER_SECURITY**. Học phần xây dựng tư duy bảo mật container từ image, vulnerability scanning, SBOM, registry đến secrets, Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Trọng tâm ở đây là **phối hợp seccomp, AppArmor hoặc SELinux với Linux capabilities** theo nguyên tắc phòng thủ nhiều lớp; biết kiểm tra **policy dự kiến**, **policy thực thi** và **tác dụng thực tế**, thay vì coi một trường YAML là bằng chứng đầy đủ về an toàn.

> Phạm vi thực hành: dùng môi trường Linux/container/Kubernetes lab được phép; ưu tiên đọc metadata và kiểm tra chính sách bằng workload thử nghiệm. Không yêu cầu tắt policy production, bật `--privileged`, khai thác kernel hay thử thao tác xâm nhập node. Các lệnh và manifest minh họa cần được kiểm tra tương thích với kernel, container runtime và phiên bản Kubernetes cụ thể trước khi áp dụng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **capabilities**, **seccomp**, **AppArmor**, **SELinux**, **DAC**, **namespaces**, **cgroups** và giải thích ranh giới mà từng cơ chế bảo vệ.
2. Nhận diện capability nhạy cảm; hiểu các tập `Effective`, `Permitted`, `Inheritable`, `Bounding`, `Ambient` và vai trò của `no_new_privs`.
3. Mô tả seccomp lọc system call theo số syscall/đối số có thể kiểm tra; phân biệt `RuntimeDefault`, `Localhost`, `Unconfined` và những giới hạn của bộ lọc.
4. Phân biệt mô hình chính sách của AppArmor (theo profile gắn với tiến trình và quy tắc truy cập đường dẫn/tài nguyên) với SELinux (nhãn bảo mật và type enforcement), bao gồm trạng thái enforce/complain/permissive.
5. Cấu hình và kiểm chứng các lớp bảo vệ trong Docker/Kubernetes; xác định khi nào thiếu profile, kernel không hỗ trợ, admission không chặn hoặc workload bị lỗi tương thích.
6. Xây dựng threat model và kế hoạch rollout an toàn, có audit, kiểm thử chức năng, chủ sở hữu ngoại lệ và cách hoàn tác.

## 1. Bản đồ phòng thủ: cơ chế nào kiểm soát điều gì?

Để đánh giá một hành động của tiến trình, hãy hỏi **ai thực hiện**, **tác động đến tài nguyên nào**, **syscall nào được dùng** và **lớp kiểm tra nào được kích hoạt**.

| Cơ chế | Đối tượng kiểm soát chính | Ví dụ hữu ích | Không tự giải quyết |
| --- | --- | --- | --- |
| **UID/GID, quyền file, ACL (DAC)** | Quyền truy cập dựa trên chủ sở hữu/nhóm/mode/ACL | Non-root không đọc file mode `0600` của user khác | Hạn chế mọi syscall, ngăn lạm dụng API được cấp |
| **Linux capabilities** | Chia nhỏ một số đặc quyền vốn gắn với root | Bỏ `CAP_NET_ADMIN` khi app không quản trị mạng | Toàn bộ quyền filesystem, quyền của service ngoài host |
| **Seccomp** | Bộ lọc system call và một số đối số dưới các điều kiện kernel hỗ trợ | Ngăn `mount` hoặc một syscall ít khi app cần | Quyền đọc/ghi của syscall đã được cho phép |
| **AppArmor** | Chính sách bắt buộc cho tiến trình theo profile, nhiều quy tắc dựa trên path và thao tác | Giới hạn đường file/process/network tùy profile | Thay thế mọi filter syscall hoặc kiểm soát logic ứng dụng |
| **SELinux** | Kiểm soát truy cập bắt buộc theo nhãn/context, type enforcement và policy | Tiến trình type container chỉ truy cập các object type được phép | Thay thế resource limits, xác thực người dùng hay seccomp |
| **Namespaces** | Góc nhìn một số tài nguyên: PID, mount, net, user... | Container có network namespace riêng | Ngăn process dùng mount/socket được cấp để truy cập host |
| **Cgroups** | Kế toán, ưu tiên và giới hạn CPU/memory/PIDs/I/O... | Giảm phạm vi tiêu thụ bộ nhớ hoặc quá nhiều tasks | Quyền đọc secret, quyền network/API hoặc path |
| **Admission/RBAC** | Ai có thể tạo workload và cấu hình nào được phép | Từ chối Pod privileged hoặc không có seccomp thích hợp | Thực thi kernel nếu node/runtime không áp policy đúng |

**Defense in depth:** capability kiểm soát *đặc quyền cần có*, seccomp kiểm soát *cửa vào kernel*, AppArmor/SELinux kiểm soát *truy cập đối tượng/tài nguyên*, còn Pod policy hạn chế *ai được yêu cầu các cấu hình đó*. Những kiểm tra này không nhất thiết diễn ra theo một thứ tự đơn giản hay giống nhau cho mọi syscall; kernel có nhiều hook và điều kiện riêng.

~~~mermaid
flowchart TB
    A["Tiến trình trong container"]
    I["UID / GID / user namespace"]
    C["Capabilities và no_new_privs"]
    S["Seccomp: syscall và tham số"]
    L["LSM: AppArmor hoặc SELinux"]
    K["Linux kernel + tài nguyên host"]
    A --> I
    I --> C
    C --> S
    S --> L
    L --> K
    P["OCI runtime / Pod policy"] -. "thiết lập các lớp" .-> I
    P -.-> C
    P -.-> S
    P -.-> L
~~~

Sơ đồ là mô hình tư duy về **các lớp kiểm tra**, không phải biểu diễn chính xác thứ tự các hook trong mọi thao tác. Một hành động chỉ thành công khi vượt qua các kiểm tra áp dụng. Bật một cơ chế không có nghĩa mọi cơ chế khác đang hoạt động.

### 1.1. Một tình huống giải thích sự phối hợp

Ứng dụng web cần bind cổng 8080, đọc file cấu hình trong `/app/config` và ghi log ra stdout; nó không cần mount filesystem, cấu hình interface mạng, đọc file node hay mở shell trong môi trường production.

- **Capabilities:** không cấp `CAP_SYS_ADMIN` hay `CAP_NET_ADMIN`; có thể drop toàn bộ nếu chức năng và runtime cho phép.
- **Seccomp:** áp một profile mặc định của runtime hoặc profile tùy chỉnh được thử nghiệm, hạn chế những syscall không phục vụ ứng dụng.
- **AppArmor/SELinux:** ràng buộc process vào chính sách kiểm soát file, resource và hành vi được phép, có ngoại lệ cần thiết được ghi rõ.
- **Namespace và mounts:** tách góc nhìn phù hợp, không mount host socket/hostPath không cần, dùng rootfs chỉ đọc khi tương thích.
- **RBAC/admission:** ngăn người triển khai vô tình bật privileged/Unconfined hoặc bỏ tất cả chính sách.

Nếu ứng dụng có lỗ hổng và tác nhân điều khiển được luồng thực thi, **mỗi lớp có thể làm giảm những hành động tiếp theo**. Không có lớp nào chứng minh bản thân ứng dụng không có lỗ hổng hay dữ liệu nhạy cảm đã an toàn.

## 2. Linux capabilities: quyền kernel được chia nhỏ

Trên Linux, khái niệm “root” không phải một quyền duy nhất. Linux capabilities tách nhiều nhóm quyền đặc biệt, cho phép process mang một số quyền cụ thể thay vì toàn bộ. Tập capability cần thiết phụ thuộc công việc, kernel, runtime, user namespace và các cơ chế kiểm soát bổ sung.

### 2.1. Những capability cần đặc biệt cân nhắc

| Capability | Năng lực liên quan | Câu hỏi khi cấp cho container |
| --- | --- | --- |
| `CAP_SYS_ADMIN` | Nhiều thao tác quản trị rộng, gồm nhiều hoạt động mount/namespace | Có thật sự cần quyền rộng này không; có giải pháp tách riêng không? |
| `CAP_NET_ADMIN` | Quản trị mạng/interface/routing theo namespace phù hợp | Vì sao ứng dụng không phải network agent cần thay đổi mạng? |
| `CAP_SYS_PTRACE` | Một số khả năng debug/quan sát process khác theo kiểm tra kernel | Có thể tiếp cận thông tin nhạy cảm của process nào? |
| `CAP_DAC_OVERRIDE` | Vượt một số kiểm tra DAC cho file | Vì sao non-root/ACL không đủ? |
| `CAP_DAC_READ_SEARCH` | Vượt một số kiểm tra đọc/tìm kiếm file | Có nguy cơ lộ file vốn ngoài quyền không? |
| `CAP_MKNOD` | Tạo device node với điều kiện cho phép | Device policy và quyền driver có giới hạn không? |
| `CAP_SYS_MODULE` | Nạp/tháo module kernel trong điều kiện áp dụng | Vì sao workload có thể tác động kernel chung của node? |
| `CAP_SYS_TIME` | Thay đổi thời gian hệ thống theo kiểm tra kernel | Có ảnh hưởng logging, giao thức hoặc workload khác không? |
| `CAP_NET_RAW` | Sử dụng raw/packet sockets trong điều kiện kernel | App có cần thao tác mạng mức thấp hay chỉ HTTP thông thường? |
| `CAP_NET_BIND_SERVICE` | Bind cổng Internet có số nhỏ hơn 1024 trong điều kiện áp dụng | Có thể chạy ở cổng cao hoặc dùng Service/Ingress không? |
| `CAP_SETUID` / `CAP_SETGID` | Một số thao tác đổi UID/GID | Có tạo đường tăng quyền hoặc tiếp cận file nhóm khác không? |
| `CAP_BPF` / `CAP_PERFMON` | Các thao tác BPF/performance tùy kernel | Chỉ agent hệ thống cần? Có yêu cầu bảo vệ kernel đặc biệt không? |

**Cẩn trọng theo phiên bản:** một số capability chỉ xuất hiện ở kernel mới; phân tách quyền có thể thay đổi qua các bản kernel. Bảng là chỉ dẫn threat modeling, không thay thế tài liệu kernel của hệ thống vận hành.

### 2.2. Năm tập capabilities trong process

Thông tin `/proc/<pid>/status` có các trường capability:

| Trường | Ý nghĩa thực hành |
| --- | --- |
| `CapEff` — Effective | Những capability hiện được dùng khi kernel kiểm tra quyền phù hợp |
| `CapPrm` — Permitted | Giới hạn những capability process có thể đưa vào Effective theo luật chuyển trạng thái |
| `CapInh` — Inheritable | Tham gia cơ chế truyền capability qua `execve` với điều kiện phù hợp |
| `CapBnd` — Bounding | Giới hạn capability mà process và các chương trình sau có thể nhận qua những đường nhất định |
| `CapAmb` — Ambient | Có thể duy trì capability khi exec chương trình không có đặc quyền theo quy tắc kernel |

Không thể suy ra một process “hoàn toàn không có quyền” chỉ vì `CapEff` bằng 0 ở thời điểm quan sát. Cần xét các tập còn lại, executable có file capabilities/setuid không, `no_new_privs` có bật không, user namespace và LSM.

Ví dụ đọc metadata **chỉ đọc**:

~~~sh
grep -E '^(Uid|Gid|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp|Seccomp_filters):' \
  /proc/self/status
~~~

`CapEff` và các trường Cap khác thường ở dạng **bitmask hexadecimal**, không phải danh sách tên. Để diễn giải, dùng `capsh --decode=<hex>` khi công cụ có sẵn hoặc tra mapping capability tương ứng với kernel. Không dùng giá trị bitmask từ một container khác để kết luận quyền của process đang điều tra.

### 2.3. `no_new_privs`: ngăn một số cách nhận thêm quyền khi exec

Cờ kernel `no_new_privs` bảo đảm các lần `execve` về sau không làm process nhận đặc quyền mới theo những cơ chế mà kernel quy định (ví dụ setuid/file capabilities theo điều kiện áp dụng). Trong container, Docker có tùy chọn `--security-opt no-new-privileges` và Kubernetes có `allowPrivilegeEscalation: false` để yêu cầu hành vi thích hợp.

**Giới hạn:** `no_new_privs` không tự thu hồi đặc quyền process đã có, không loại bỏ tất cả syscall, không kiểm soát quyền registry, cloud API hoặc secret đã cấp. Ở Kubernetes, `allowPrivilegeEscalation: false` tương ứng với cờ này trong trường hợp áp dụng; một số kiểu container có quyền đặc biệt như privileged hoặc `CAP_SYS_ADMIN` có thể không bị kiểm soát theo cách người dùng mong đợi. Do đó phải kiểm tra **trạng thái process và đặc quyền thực tế**, không chỉ đọc một trường YAML.

### 2.4. Phối hợp capability drop và policy

Ví dụ:

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
~~~

Yêu cầu trên làm giảm bề mặt đặc quyền Linux của container. Nếu workload thật sự cần bind cổng thấp trong môi trường không có cơ chế cho phép khác, có thể xem xét một capability cụ thể như `NET_BIND_SERVICE` thay vì mở rộng toàn bộ — nhưng nhiều ứng dụng có thể dùng cổng trên 1024 và Service/Ingress chuyển tiếp lưu lượng mà không cần capability này.

**Nguyên tắc chọn ngoại lệ:** cấp quyền dựa trên chức năng đã kiểm chứng, thử nghiệm tương thích, ghi lý do/owner và theo dõi thay đổi. Đừng mở `CAP_SYS_ADMIN` để “sửa một lỗi permission denied” khi chưa xác định nguyên nhân ở DAC, mount, seccomp hoặc LSM.

## 3. Seccomp: giảm bề mặt system call vào kernel

**Secure computing (seccomp)** cho phép áp dụng các bộ lọc đối với các syscall tiến trình thực hiện. Ở chế độ filter, seccomp dùng những chương trình BPF được kernel chấp nhận để kiểm tra số syscall, kiến trúc và một số giá trị đối số rồi chọn hành động theo chính sách. Nó hữu ích để hạn chế đường gọi vào các chức năng kernel không cần cho workload.

### 3.1. Điều seccomp kiểm soát và không kiểm soát

| Có thể áp dụng | Giới hạn |
| --- | --- |
| Chặn/ghi log syscall theo số syscall và điều kiện đối số kernel hỗ trợ | Không hiểu tên file theo ngữ nghĩa path một cách đầy đủ như LSM |
| Giảm bề mặt của syscall quản trị mount, namespace, process hoặc kernel khi workload không cần | Syscall được phép vẫn có thể bị lạm dụng nếu app logic lỗi hoặc có quyền quá rộng |
| Áp hành động `ERRNO`, `KILL_PROCESS`, `TRAP`, `LOG` hoặc cơ chế khác tùy kernel/profile | Không thay việc bỏ capabilities, tách mạng, bảo vệ secrets hoặc kiểm soát filesystem |
| Dùng profile do runtime cung cấp hoặc profile riêng được phê duyệt | Profile mặc định khác nhau giữa các runtime/phiên bản; không hứa chặn cùng danh sách |

Không nên tạo “denylist vài syscall nguy hiểm” rồi khẳng định bảo vệ toàn bộ kernel. Seccomp **không được thiết kế để phân tích pointer nội dung tùy ý trong userspace sau thời điểm kiểm tra**, và các ứng dụng có thể sử dụng syscall mới khi thư viện/kernel thay đổi. Profile cần có chiến lược cập nhật và kiểm chứng.

### 3.2. Ba mức cấu hình thường gặp trong Kubernetes

| `seccompProfile.type` | Ý nghĩa | Khuyến nghị sử dụng |
| --- | --- | --- |
| `RuntimeDefault` | Sử dụng profile seccomp mặc định được container runtime cung cấp | Điểm xuất phát phù hợp cho phần lớn workload thông thường khi được hỗ trợ |
| `Localhost` | Dùng profile tùy chỉnh đã được đặt trên **node** theo đường dẫn tương ứng | Khi có nhu cầu chính xác, quy trình phân phối/đánh giá profile và quản lý node |
| `Unconfined` | Không áp profile lọc seccomp cho container theo cách này | Tránh trong workload thường; ngoại lệ phải được xem xét rõ |

`RuntimeDefault` **không có nghĩa một bộ quy tắc bất biến trên mọi node**: containerd, CRI-O, Docker, phiên bản runtime và cấu hình có thể khác nhau. Cũng không mặc định rằng toàn cluster đã bật profile seccomp chỉ vì hệ điều hành có hỗ trợ; kiểm tra trạng thái process và cấu hình Pod.

### 3.3. Hành động của seccomp khi từ chối syscall

Một profile có thể trả lỗi `EPERM`/`ENOSYS` hoặc giá trị khác qua cơ chế `ERRNO`; có thể tạo sự kiện `SIGSYS` hoặc kết thúc process ở các hành động khác; một số kiểu profile hỗ trợ log/notification. Vì vậy lỗi ứng dụng không nhất thiết luôn hiện dòng “seccomp denied”.

Trong điều tra, cần kết hợp:

1. Log ứng dụng và syscall/operation không thành công.
2. Trạng thái `Seccomp` / `Seccomp_filters` trong `/proc/<pid>/status` khi kernel hỗ trợ.
3. Profile được runtime thực sự áp dụng cho **đúng container**.
4. Kernel audit hoặc telemetry đã được cấp quyền; chú ý trường hợp thiếu log do hệ thống không thu thập hoặc profile không yêu cầu ghi log.
5. Chính sách LSM, DAC và capabilities: cùng một lỗi `EPERM` có thể đến từ nhiều lớp, không tự kết luận seccomp.

### 3.4. Tùy chỉnh seccomp phải dựa trên workload

Thiết kế an toàn cần xuất phát từ **tập hành vi đã biết của ứng dụng**, thử nghiệm trong môi trường đại diện và có cơ chế giám sát hồi quy. Ví dụ một runtime ngôn ngữ có thể thay đổi syscall dùng để tạo thread, lấy thông tin tiến trình hoặc quản lý bộ nhớ giữa các bản cập nhật. Nếu khóa profile quá chặt mà không kiểm tra, ứng dụng có thể không khởi động hoặc thất bại ở đường chức năng ít dùng.

Không nên suy ra profile phù hợp từ một lần chạy ngắn: phải thử startup, shutdown, xử lý signal, tải cao, kết nối network, logging, debug được phép, update phiên bản thư viện và tình huống phục hồi.

## 4. AppArmor: profile cho tiến trình và truy cập tài nguyên

**AppArmor** là Linux Security Module (LSM) thực thi **Mandatory Access Control (MAC)** thông qua profile gắn với chương trình/tiến trình. Profile thường quy định quyền truy cập file dựa trên đường dẫn, thao tác thực thi chương trình con, network và các loại quyền khác tùy phiên bản kernel/AppArmor.

### 4.1. Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Enforce** | Áp quy tắc từ chối/cho phép cho các truy cập được profile quản lý |
| **Complain** | Chủ yếu ghi nhận những truy cập trái policy để hỗ trợ phát triển profile thay vì từ chối theo cách enforce |
| **Unconfined** | Process không được profile AppArmor hạn chế theo cách enforce |

Để khẳng định “AppArmor bảo vệ container” phải xác minh **host bật AppArmor**, **profile có mặt/được nạp**, **process thực sự bị gắn profile đúng**, và **profile đang ở enforce** với các quy tắc đủ phù hợp. Chỉ thấy package `apparmor-utils` trên node hoặc tên profile trong tài liệu là chưa đủ.

### 4.2. Ví dụ profile AppArmor — chỉ dùng để đọc hiểu cấu trúc

Đoạn minh họa **không phải profile production hoàn chỉnh**:

~~~apparmor
# Pseudoprofile để học ý tưởng; không nạp trực tiếp vào production.
# Các include, ABI, quy tắc exec và thư viện cần được kiểm chứng.
profile example-api flags=(attach_disconnected) {
  # Giới hạn mẫu đọc cấu hình.
  /app/config/** r,
  # Cho phép ghi file tạm của ứng dụng.
  /tmp/** rw,
  # Cần thêm các quy tắc cho runtime, DNS, log, signal,
  # network, exec và hành vi thực tế của ứng dụng.
}
~~~

Một profile thực tế cần các include hoặc quy tắc cho loader, thư viện, runtime, DNS, log, tài nguyên kernel và hành vi exec/signal phù hợp. **Không dựa vào đoạn trên để “cấp phép tất cả trừ hai path”**: semantics mặc định và hỗ trợ rule phụ thuộc phiên bản AppArmor. Cần dùng bộ công cụ phát triển profile trên node lab, kiểm thử, đánh giá review và rollout có kiểm soát.

### 4.3. Hạn chế của kiểm soát theo đường dẫn

Đường dẫn và mount namespace cần được phân tích cùng nhau. Một file từ host có thể được bind mount vào đường tên khác trong container; một thư mục có thể bị che bởi volume; chính sách có thể dùng các phép match khác nhau. AppArmor còn có những ràng buộc riêng đối với exec transition, file capabilities, mount, signal và network.

Do đó, một profile chỉ kiểm tra tên `/app/config/**` chưa đủ để kết luận dữ liệu chứa trong đó không bị lộ. Nếu ứng dụng có quyền đọc bí mật hợp lệ và egress được mở, dữ liệu vẫn có thể rời khỏi hệ thống thông qua một giao diện được phép.

### 4.4. Đọc và triển khai profile trong thực tế

Một quá trình tạo profile thường gồm: nêu chức năng ứng dụng; xây dựng tập quy tắc tối thiểu; quan sát log truy cập bị từ chối trong môi trường thử nghiệm; điều chỉnh từng rule cần thiết; chuyển sang enforce và chạy lại các đường chức năng; review phiên bản profile trước khi đưa lên node. Không nên làm profile “rộng hết mức” chỉ để ứng dụng chạy, vì khi đó LSM ít giúp giảm rủi ro.

AppArmor có thể vận hành độc lập với seccomp, nhưng **hai cơ chế không thay thế nhau**. AppArmor cho phép một syscall không có nghĩa seccomp cho phép syscall đó; seccomp cho phép `openat` cũng không có nghĩa AppArmor cho phép mở mọi path.

## 5. SELinux: type enforcement và nhãn bảo mật

**SELinux** là một LSM thực thi MAC dựa trên **security context/label** của process và đối tượng (file, directory, socket, v.v.) cùng các quy tắc policy. Thay vì chỉ dựa vào tên đường dẫn, SELinux sử dụng danh tính bảo mật của object; trong hệ thống container thường gặp các type như `container_t` và type cho file dữ liệu container, tùy policy/bản phân phối.

### 5.1. Các thành phần của security context

Một context SELinux thường được biểu diễn:

~~~text
user:role:type:level
~~~

Ví dụ chuỗi minh họa (không áp dụng cố định cho mọi host):

~~~text
system_u:system_r:container_t:s0:c123,c456
~~~

- **SELinux user** và **role**: danh tính và phạm vi role theo policy.
- **Type/domain**: thuộc tính rất quan trọng trong **Type Enforcement**; policy quy định process domain nào được thao tác trên object type nào.
- **Level/category**: có thể dùng để tách dữ liệu giữa container khi MCS/MLS được cấu hình và runtime cấp nhãn riêng.

Không hard-code các MCS categories từ ví dụ cho nhiều Pod. Cách gắn nhãn đúng tùy runtime, policy, storage và hệ thống quản trị SELinux của node. Hai container có MCS categories khác nhau có thể bị hạn chế chia sẻ file ngay cả khi Unix mode bits cho phép; ngược lại, tùy cấu hình và policy một volume cần chia sẻ có thể phải được gắn nhãn thích hợp.

### 5.2. Ba trạng thái SELinux

| Trạng thái | Hành vi |
| --- | --- |
| **Enforcing** | Quy tắc SELinux được thực thi; các hành vi không được policy cho phép có thể bị từ chối và ghi audit |
| **Permissive** | Không từ chối theo chính sách SELinux đang ở chế độ permissive, thường ghi audit để chẩn đoán |
| **Disabled** | SELinux không thực thi trên hệ thống theo chế độ này |

Đối chiếu bằng `getenforce` hoặc công cụ tương đương **trên node Linux được ủy quyền**; trạng thái của host/LSM, nhãn process và policy đều quan trọng. Kubernetes không thể bảo đảm SELinux “đã enforce” chỉ nhờ ghi một trường `seLinuxOptions` trong manifest.

### 5.3. Vì sao relabel volume quan trọng?

Khi container cần truy cập một thư mục host hoặc volume trên hệ thống bật SELinux, mode/UID/GID có thể đã hợp lệ nhưng SELinux vẫn từ chối vì **nhãn object không phù hợp với nhãn của process**. Đây là kiểm soát MAC, không phải “lỗi permission” có thể sửa bằng `chmod 777`.

Ví dụ một thư mục host có context dành cho dịch vụ khác. Mount vào container và cho phép đọc qua DAC không bảo đảm policy SELinux chấp nhận. Giải pháp đúng phải xét **phương pháp gắn nhãn/volume do runtime hoặc storage driver hỗ trợ**, quyền sở hữu dữ liệu và tính an toàn của việc chia sẻ; không tùy tiện dùng type hoặc category nhạy cảm để ép container được đọc.

Trong một số workflow Docker có hỗ trợ SELinux, bind mount có các tùy chọn relabel như `:z` hoặc `:Z` với ngữ nghĩa khác nhau về chia sẻ/riêng tư. Các tùy chọn này có thể làm **thay đổi nhãn file nguồn trên host**, có tác động tới ứng dụng khác, nên chỉ sử dụng khi hiểu cơ chế và theo tài liệu runtime của môi trường. Kubernetes/CSI có cơ chế quản lý SELinux labeling tùy phiên bản và plugin; không tự suy rằng Docker `:z`/`:Z` có thể sao chép nguyên sang YAML Kubernetes.

### 5.4. AppArmor hay SELinux?

| Tiêu chí | AppArmor | SELinux |
| --- | --- | --- |
| Trọng tâm | Profile cho process, nhiều quy tắc path/resource | Context/label, type enforcement và policy |
| Đường gắn với process | AppArmor profile/attachment | SELinux domain/type và level |
| Quyền truy cập file | Rule profile và đường dẫn theo semantics AppArmor | Quan hệ process label ↔ file/object label theo policy |
| Vận hành | Load profile, kiểm tra enforce/complain, cập nhật profile | Duy trì policy, gắn nhãn object, kiểm tra enforcing/permissive |
| Lỗi thường gặp | Profile thiếu rule cho path/exec/signal hợp lệ | File/volume có nhãn khác dự kiến hoặc policy chưa cho phép |
| Cách chọn | Theo hệ điều hành, runtime, chính sách và năng lực đội vận hành | Theo hệ điều hành, runtime, chính sách và năng lực đội vận hành |

**Không coi AppArmor và SELinux là hai profile hoàn toàn tương đương có thể đổi một dòng YAML cho nhau.** Mỗi hệ sinh thái cần policy, công cụ, log và quy trình quản trị riêng. Một số Linux kernel có cơ chế hỗ trợ nhiều LSM theo cấu hình, nhưng khả năng đồng thời dùng các LSM cụ thể phụ thuộc kernel, distro và thiết lập LSM stacking; không mặc định AppArmor và SELinux luôn được bật cùng lúc.

## 6. Cách phối hợp ba lớp theo một hành động cụ thể

Giả sử tiến trình container cố thực hiện một thao tác quản trị kernel hoặc mở một file:

| Hành động giả định | Capability có thể liên quan | Seccomp liên quan ra sao? | AppArmor/SELinux liên quan ra sao? |
| --- | --- | --- | --- |
| Gọi `mount()` để thay cây mount | Thường liên quan `CAP_SYS_ADMIN` trong ngữ cảnh phù hợp | Có thể chặn syscall hoặc điều kiện được nhận diện | Có thể hạn chế hoạt động mount theo policy/profile |
| Mở file cấu hình được phép đọc | Thường cần DAC/ACL phù hợp, không nhất thiết cần capability | Có thể cho phép các syscall mở/đọc file nói chung | Có thể chỉ cho phép đúng path hoặc object label |
| Tạo raw socket | Có thể cần `CAP_NET_RAW` tùy loại socket | Có thể chặn syscall tạo socket theo tiêu chí khả dụng | Có thể kiểm soát network/kiểu truy cập tùy LSM/profile |
| Thao tác thay đổi giao diện mạng | Có thể cần `CAP_NET_ADMIN` trong namespace phù hợp | Một số syscall giao diện kernel có thể bị chặn | Có thể áp quy tắc MAC liên quan network và tài nguyên |
| Gọi `ptrace` để quan sát process khác | Có thể cần `CAP_SYS_PTRACE` và kiểm tra quyền khác | Có thể chặn syscall `ptrace` | Có thể kiểm soát quyền ptrace giữa các domain/profile |
| Ghi vào Secret volume | Phụ thuộc UID/GID/ACL và mount, không mặc định cần capability | Syscall ghi có thể vẫn được phép cho mục đích khác | LSM có thể hạn chế đường/label, mount read-only cũng có tác dụng |

**Quan trọng:** cùng một hành động có thể đi qua nhiều syscall, driver hoặc API trung gian; bảng chỉ là đường suy luận. Không nên coi đây là quy tắc kernel chính xác cho mọi phiên bản. Cũng không thể suy ra một syscall bị từ chối do seccomp khi chưa có bằng chứng: DAC, LSM hoặc quyền kernel có thể từ chối trước/sau ở những điểm khác.

### 6.1. Một minh họa về kiểm soát chồng lớp

Ứng dụng `orders-api` không có nhu cầu mount hoặc truy cập host filesystem:

1. **Drop `CAP_SYS_ADMIN` và các capabilities không cần:** làm nhiều thao tác cần đặc quyền không thể hoàn thành.
2. **Dùng `RuntimeDefault` seccomp:** giảm những syscall ít được workload cần, kể cả khi có lỗ hổng điều khiển luồng thực thi.
3. **AppArmor hoặc SELinux enforce:** hạn chế những file, process hoặc object mà ứng dụng được tương tác; yêu cầu profile/label thực tế phải phù hợp.
4. **Mount rootfs chỉ đọc và không gắn runtime socket:** giảm bề mặt filesystem/đường quản trị host, nhưng không thay thế MAC.
5. **Giới hạn ServiceAccount, secrets, egress:** bảo vệ tài sản ứng dụng có thể đọc qua API/nghiệp vụ — vốn nằm ngoài khả năng của seccomp đơn lẻ.

Nếu một điều kiện kiểm soát thất bại, các lớp còn lại vẫn có thể giảm hậu quả. Tuy nhiên **phòng thủ nhiều lớp không đồng nghĩa mọi rủi ro bằng không**: lỗi logic của ứng dụng hoặc quyền hợp lệ quá rộng vẫn có thể gây lộ dữ liệu.

## 7. Thiết kế Kubernetes Pod theo least privilege

Kubernetes tạo workload qua API, admission, kubelet và container runtime. Vì thế cấu hình Pod là **ý định bảo mật**, còn hiệu quả thực tế phụ thuộc vào **node kernel, LSM, runtime, profile và cơ chế enforcement**. Không nên nghĩ “đã khai báo securityContext là mọi node thực thi như nhau”.

### 7.1. Manifest minh họa kết hợp capabilities + seccomp + AppArmor

Ví dụ dành cho ứng dụng HTTP không cần quyền quản trị node, không cần gọi Kubernetes API và chỉ ghi dữ liệu tạm trong mount đã cấp. Image và namespace dùng để minh họa; không phải artifact production.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-composition-demo
  namespace: lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.test/training/http-api:demo
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        appArmorProfile:
          type: RuntimeDefault
      ports:
        - containerPort: 8080
      volumeMounts:
        - name: tmp
          mountPath: /tmp
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 500m
          memory: 256Mi
  volumes:
    - name: tmp
      emptyDir:
        medium: Memory
        sizeLimit: 32Mi
~~~

**Giải thích từng tầng:**

| Trường | Ý nghĩa | Cần xác minh |
| --- | --- | --- |
| `runAsNonRoot`, `runAsUser` | Tiến trình chạy với UID không root theo cấu hình | Image/binary và quyền mount có tương thích không? |
| `capabilities.drop: ["ALL"]` | Bỏ các capabilities khỏi bộ cấp mặc định của container | Có thành phần nào cần capability cụ thể đã được phê duyệt không? |
| `allowPrivilegeEscalation: false` | Yêu cầu kiểm soát không tăng quyền khi exec trong phạm vi áp dụng | Đọc `NoNewPrivs` của tiến trình; có ngoại lệ privileged không? |
| `seccompProfile: RuntimeDefault` | Chọn profile mặc định của runtime | Runtime/node hỗ trợ, profile đang áp cho tiến trình nào? |
| `appArmorProfile: RuntimeDefault` | Yêu cầu profile AppArmor mặc định của runtime, khi API/node hỗ trợ | Node có AppArmor được bật, profile đang enforce đúng không? |
| `readOnlyRootFilesystem: true` | Yêu cầu rootfs chỉ đọc | `/tmp` là mount được cấp ghi riêng; app còn ghi đường khác không? |
| `automountServiceAccountToken: false` | Tránh tự gắn token Kubernetes API nếu app không cần | Có secret/API identity nào khác đang cấp không? |
| Requests/limits | Định cỡ và giới hạn một số tài nguyên | Cgroup/node có áp giới hạn; có ảnh hưởng performance không? |

**Giới hạn tương thích:** trường có cấu trúc `appArmorProfile` chỉ có trên các phiên bản Kubernetes hỗ trợ API tương ứng; trước đó có thể dùng annotation AppArmor kiểu cũ theo tài liệu phiên bản, không nên sao chép tùy tiện giữa cluster. Pod có thể bị từ chối hoặc không chạy được trên node không hỗ trợ profile được yêu cầu; phải kiểm tra khả năng hỗ trợ trước khi triển khai. Tùy môi trường, một tổ chức dùng **SELinux thay cho AppArmor** làm MAC chính.

Không cấu hình đồng thời các chính sách AppArmor/SELinux chỉ vì muốn “bật hết” khi nền tảng không hỗ trợ. **Chọn LSM có hiệu lực trên node**, bảo vệ bằng seccomp và capabilities, đồng thời có admission/chính sách phù hợp.

### 7.2. Phối hợp SELinux trên một node hỗ trợ

Với hệ thống Linux chạy SELinux enforcing và policy container được duy trì, runtime có thể tự cấp **process label** và **label cho volume** thích hợp. Không phải luôn cần khai báo `seLinuxOptions` trong từng Pod.

Ví dụ một đoạn bảo mật chung **không hard-code SELinux context**:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
    # Để runtime gán SELinux labels theo chính sách node.
    # Chỉ dùng seLinuxOptions khi có thiết kế/owner rõ ràng.
  containers:
    - name: app
      image: registry.example.test/training/app:demo
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

Đây là đoạn rút gọn, **không phải Pod manifest đầy đủ**. Để kết luận SELinux có tác dụng cần xác minh node đang `Enforcing`, domain/label process trong container và nhãn volume/đối tượng được phép truy cập. Trên hệ thống không bật SELinux, đoạn YAML này **không tự bật SELinux**.

Đặt `seLinuxOptions.type` hoặc `level` thủ công có thể cần trong một số trường hợp đặc biệt, nhưng đặt sai có thể khiến Pod không hoạt động hoặc vô tình phá vỡ phân tách dữ liệu. Hạn chế cứng các type/level tùy tiện; dùng quy trình của nền tảng, phối hợp nhóm vận hành storage/cluster để xác minh labeling.

### 7.3. Khi cần `Localhost` profile

Profile tùy chỉnh là ngoại lệ có chủ đích:

~~~yaml
# Trích đoạn trong securityContext của container:
seccompProfile:
  type: Localhost
  localhostProfile: profiles/http-api-seccomp.json
appArmorProfile:
  type: Localhost
  localhostProfile: profiles/http-api-apparmor
~~~

Tên file là **giả định**. Seccomp profile phải được cung cấp tại vị trí mà kubelet/runtime tìm profile trên **mỗi node đủ điều kiện**, thường theo đường tương đối từ thư mục seccomp profile được quản lý. AppArmor Localhost đòi hỏi profile tương ứng **đã được nạp trên node**, và tên/đường dẫn phải theo semantics của Kubernetes phiên bản đang dùng. Không coi việc profile nằm trong Git repository hoặc được khai báo trong Pod là bằng chứng node đã có profile.

Quy trình sử dụng đúng:

1. Quản lý profile như artifact có version, reviewer, owner và quy trình phân phối.
2. Chỉ cho scheduler đặt Pod lên các node đã được chuẩn bị thích hợp; kiểm tra tình huống node mới hoặc rollback.
3. Dùng audit/log ở môi trường thử nghiệm để bổ sung rule theo chức năng, tránh rộng quyền để “cho chạy được”.
4. Test startup, shutdown, ứng dụng dưới tải và các đường nghiệp vụ ít dùng.
5. Xác nhận runtime áp profile đúng, theo dõi sự kiện từ chối, giữ phương án rollback có kiểm soát.

### 7.4. Pod Security Standards và admission

Mức **Restricted** của Kubernetes Pod Security Standards đặt ra nhiều điều kiện liên quan đến Linux security context, bao gồm những ràng buộc về capabilities, `allowPrivilegeEscalation`, seccomp và các lựa chọn AppArmor/SELinux được phép, tùy phiên bản policy. Mức Baseline và các ngoại lệ có mục tiêu khác nhau.

**Phân biệt ba trạng thái:** Kubernetes namespace có nhãn `enforce`, `audit` hay `warn`; nhãn này không luôn có cùng hiệu quả từ chối. Policy có thể chỉ ghi cảnh báo, không chặn. Các chính sách tổ chức có thể cần bổ sung để **bắt buộc RuntimeDefault**, từ chối hostPath/socket và giới hạn ai được yêu cầu privileged.

Admission cũng không thể thay thế kiểm tra runtime: nếu container thật không nhận filter/label do cấu hình node, bản Pod YAML “đẹp” vẫn không chứng minh hiệu quả. Cần liên hệ **API → admission → kubelet/CRI → process**.

## 8. Docker/OCI: cấu hình ở tầng runtime

Khi chạy container trực tiếp bằng Docker hoặc một engine khác theo chuẩn OCI, runtime dựng namespaces, mount, process credentials, capabilities, seccomp và LSM profile theo cấu hình. Lệnh CLI có thể khác Kubernetes API nhưng nguyên tắc phối hợp giữ nguyên.

### 8.1. Docker demo ít đặc quyền

Lệnh sau phục vụ một **lab riêng**, chỉ in thông tin và giữ shell trong thời gian ngắn. Image cần được chọn từ nguồn tin cậy và pin digest theo chính sách; không coi tên tag là xác minh nguồn gốc.

~~~bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  alpine:3.21 \
  sh -c 'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):" /proc/self/status'
~~~

Lệnh này **không thiết lập AppArmor/SELinux một cách tường minh**: engine có thể gắn profile mặc định nếu node cấu hình hỗ trợ, hoặc hành vi khác. Để quan sát cơ chế LSM, cần đọc profile/label thực sự của process, thay vì suy từ việc dùng Docker.

Khi muốn yêu cầu một profile AppArmor cụ thể trên node đã được cài và nạp, Docker hỗ trợ `--security-opt apparmor=<tên-profile>` theo môi trường phù hợp. Với SELinux, Docker có thể hỗ trợ cấu hình label, song không nên sao chép label từ container khác hay tự tắt `label` để bỏ lỗi truy cập. Custom seccomp có thể dùng `--security-opt seccomp=<đường-dẫn-profile>` khi file hợp lệ và runtime hỗ trợ. Đây là **các lựa chọn vận hành cần phê duyệt**, không phải lệnh buộc học viên chạy.

### 8.2. Đừng tin nhãn “profile mặc định” là bất biến

- Runtime có thể cập nhật default seccomp qua phiên bản, engine hoặc distro.
- Tên AppArmor mặc định (ví dụ `docker-default` ở một số môi trường Docker Linux) không được đảm bảo luôn giống nhau.
- SELinux policy/label phụ thuộc node OS, runtime và volume.
- Chế độ `--privileged` trong Docker có thể mở rộng mạnh capabilities, thiết bị và nới lỏng bảo vệ runtime/LSM theo engine; phải coi là ngoại lệ đặc quyền.
- Container chạy rootless có thể làm giảm quyền của daemon/process đối với host, nhưng vẫn cần seccomp, LSM, mount/secret policy và quản lý identity.

Một thay đổi phiên bản runtime hoặc kernel có thể làm **profile không còn tương thích** hoặc thay đổi cách thực thi. Vì vậy profile phải có vòng đời bảo trì như những cấu hình hạ tầng quan trọng khác.

## 9. Quan sát policy đang áp vào tiến trình

Để chứng minh các lớp đang hoạt động, cần nhìn **process mục tiêu**. Trong một container nhiều process, thuộc tính của shell debug không phải lúc nào trùng thuộc tính của tiến trình ứng dụng.

### 9.1. Đọc thông tin `/proc` trong container

~~~sh
# Các trường trạng thái của PID 1; không yêu cầu quyền quản trị.
grep -E '^(Name|Pid|Uid|Gid|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp|Seccomp_filters):' \
  /proc/1/status

# Profile/label từ góc nhìn kernel khi đường dẫn và quyền cho phép.
if [ -r /proc/1/attr/current ]; then
  cat /proc/1/attr/current
else
  echo "Khong doc duoc process LSM attr/current"
fi

# Kiểm tra user namespace mapping khi cần diễn giải UID/capabilities.
cat /proc/1/uid_map
cat /proc/1/gid_map
~~~

**Diễn giải thường gặp:**

| Giá trị quan sát | Điều được hỗ trợ | Điều chưa thể kết luận |
| --- | --- | --- |
| `Seccomp: 2` | Process đang ở chế độ seccomp filter | Filter chặn cụ thể syscall nào, có đủ mạnh không |
| `Seccomp: 0` | Process không có seccomp filter theo trạng thái đang đọc | Các lớp khác có bật hay không, mức rủi ro tổng thể |
| `NoNewPrivs: 1` | Cờ no-new-privs áp cho process | Không còn capability/secret/quyền API nào |
| `CapEff: 000...` | Bitmask effective capabilities tại thời điểm đọc | Các tập khác, file caps, user namespace hay quyền MAC |
| `/proc/1/attr/current` hiển thị tên profile hoặc context | Thông tin LSM gắn với process | Host LSM có đang enforce? Profile đã đúng mong muốn? |

`/proc/<pid>/attr/current` có thể hiển thị cú pháp khác giữa AppArmor và SELinux; với AppArmor, tên profile thường đi cùng trạng thái như `(enforce)` hoặc `(complain)` khi giao diện hỗ trợ; với SELinux thường là security context. Đầu ra thiếu/rỗng hoặc không đọc được không tự chứng minh “tắt toàn bộ LSM”, vì quyền đọc, mount procfs, kernel hoặc runtime có thể khác.

### 9.2. Quan sát host Linux khi có quyền

Trên một **node lab được ủy quyền**, không cần thay cấu hình để kiểm tra:

~~~bash
# Cơ chế LSM được kernel kích hoạt, nếu có quyền đọc.
cat /sys/kernel/security/lsm

# AppArmor: công cụ chỉ tồn tại trên node được cài phù hợp.
aa-status

# SELinux: công cụ/chế độ phụ thuộc distro.
getenforce

# Chỉ đọc ngữ cảnh process hiện tại nếu công cụ hỗ trợ.
id -Z
~~~

Các lệnh dành cho **những môi trường khác nhau**: không kỳ vọng `aa-status` và `getenforce` đều có sẵn trên cùng node. `/sys/kernel/security/lsm` có thể chưa được mount hoặc bị hạn chế quyền đọc. Nếu máy không có quyền, ghi nhận giới hạn quan sát; không bật privileged/đổi hệ thống production để làm bài tập.

### 9.3. Chỉ đọc metadata Kubernetes

Trong namespace `lab` đã được cấp quyền:

~~~bash
# Xác định đúng Pod và container trước khi quan sát.
kubectl -n lab get pods -o wide

# Chỉ lấy seccomp profile đã khai báo ở cấp Pod.
kubectl -n lab get pod POD_LAB \
  -o jsonpath='{.spec.securityContext.seccompProfile.type}{"\n"}'

# Đọc securityContext của một container theo tên, tránh xuất env/Secret.
kubectl -n lab get pod POD_LAB \
  -o jsonpath='{.spec.containers[?(@.name=="api")].securityContext}{"\n"}'

# Nhãn Pod Security Admission của namespace, nếu có.
kubectl get namespace lab --show-labels
~~~

`POD_LAB` và tên container `api` cần thay bằng đối tượng thật trong môi trường được phép. Dữ liệu `securityContext` có thể cho biết **ý định và trạng thái API sau admission**, chứ không thể hiện đầy đủ profile trên node. Trường rỗng không mặc định có nghĩa process chạy `Unconfined`; runtime có thể đặt default. Ngược lại, trường `RuntimeDefault` chưa thay thế chứng cứ process đang filter.

### 9.4. Đối chiếu ba lớp bằng chứng

| Lớp bằng chứng | Cần quan sát | Ví dụ khoảng trống |
| --- | --- | --- |
| **Ý định** | Git manifest, Helm policy, Pod spec, exception record | Người vận hành tưởng đang dùng profile mới nhưng template cũ vẫn còn |
| **Khả năng thực thi** | Kernel hỗ trợ seccomp/LSM; profile nạp trên node; runtime có thể áp | Node thiếu profile Localhost hoặc LSM không Enforcing |
| **Trạng thái đang chạy** | `/proc/1/status`, `attr/current`, runtime metadata, audit | Process thuộc container khác được kiểm tra nhầm; profile không áp |

Muốn ghi **“policy có hiệu lực”** phải nối được những chứng cứ này trên đúng workload/node và thời điểm tương ứng.

## 10. Phân tích các đường tấn công khi một lớp bảo vệ thiếu

Các tình huống là **giả thuyết có điều kiện**, không phải báo cáo đã có xâm nhập. Mục đích là tìm nơi một cấu hình quyền rộng có thể khiến sự cố ứng dụng lan sang container/node.

### 10.1. Kịch bản A — Ứng dụng bị điều khiển rồi tìm cách lạm dụng kernel

**Bối cảnh:** một API nhận file không tin cậy và có lỗi phân tích input. Tiến trình chạy với UID 0 trong container; profile seccomp là `Unconfined` và được giữ các capability ngoài nhu cầu.

- **Điểm vào:** file hoặc request do tác nhân ngoài kiểm soát.
- **Điều kiện cần kiểm chứng:** lỗi ứng dụng cho phép chi phối hoạt động process; syscall/capability liên quan thực sự được kernel chấp nhận; LSM/mount có cho phép thao tác tiếp theo hay không.
- **Tài sản chịu ảnh hưởng:** dữ liệu app, các mount nhạy cảm, tính toàn vẹn process và có thể cả node nếu tồn tại đường quyền/lỗ hổng tương ứng.
- **Bằng chứng:** input/path của app, `CapEff/CapBnd`, `NoNewPrivs`, `Seccomp`, AppArmor/SELinux context, mount/host socket, bản vá kernel/runtime.
- **Giảm thiểu:** sửa lỗi ứng dụng, chạy non-root, drop capabilities, bật seccomp phù hợp, LSM enforce, giảm mounts/egress và theo dõi runtime.

Không được suy ra rằng `Unconfined` hoặc UID 0 **tự động cho phép thoát container**; nguy cơ thực tế phụ thuộc các điều kiện trong đường tấn công.

### 10.2. Kịch bản B — Seccomp chặn syscall nhưng secret vẫn bị lộ

**Bối cảnh:** Pod áp `RuntimeDefault` seccomp và drop capabilities nhưng ứng dụng có quyền đọc Secret volume. Ứng dụng tồn tại lỗi phân quyền ở endpoint tải thông tin cấu hình.

- **Điểm vào:** endpoint nghiệp vụ được gọi từ mạng.
- **Điều kiện:** process có quyền đọc secret hợp lệ; lỗi ứng dụng cho phép lộ nội dung; egress hoặc response cho phép chuyển dữ liệu.
- **Hậu quả:** lộ token hoặc bí mật dù kernel policy vẫn đang hoạt động đúng thiết kế.
- **Kiểm soát cần thêm:** scope secret, RBAC/workload identity, quản lý vòng đời token, giới hạn output/egress, sửa lỗ hổng, logging không ghi secret và rotate/revoke khi cần.

Đây là ví dụ cho nguyên tắc: **seccomp kiểm soát syscall, không hiểu ý định nghiệp vụ của việc đọc và gửi dữ liệu qua một syscall được phép**.

### 10.3. Kịch bản C — Lỗi nhãn SELinux trên volume

**Bối cảnh:** workload chuyển sang node có SELinux enforcing; Unix UID/GID và mode của PVC trông phù hợp nhưng ứng dụng không mở được file.

- **Quan sát:** lỗi truy cập file sau rollout; trạng thái `getenforce` là enforcing trên node; audit có sự kiện AVC tương ứng (nếu được thu thập).
- **Giả thuyết:** SELinux object label không phù hợp process domain/MCS category hoặc policy cho phép của runtime/CSI.
- **Bằng chứng cần thêm:** process context, object context, mount source, storage driver, policy, thời gian lỗi.
- **Cách xử lý:** phối hợp đội quản trị SELinux/storage, dùng cơ chế label được hỗ trợ, kiểm thử trên node đại diện; không vội `chmod 777` hay đổi cả hệ thống sang permissive.

**Không nên coi AVC đầu tiên là bằng chứng phải viết rule allow.** Một AVC có thể chỉ ra app đang cố truy cập dữ liệu thực sự không nên được phép.

### 10.4. Kịch bản D — Profile AppArmor chuyển sang complain để “chạy cho kịp”

**Bối cảnh:** ứng dụng mới gặp lỗi khi chạy với AppArmor enforce; nhóm chuyển profile sang complain rồi quên chuyển lại.

- **Điều kiện:** profile đang được gắn nhưng ở complain, các quyền bị từ chối khi enforce không còn được chặn tương ứng.
- **Rủi ro:** đội vận hành tưởng có MAC thực thi vì process vẫn có tên profile và log, nhưng lớp bảo vệ không ngăn hành vi trái policy.
- **Bằng chứng:** `aa-status` hoặc trạng thái profile, `/proc/<pid>/attr/current`, log audit, ngày phê duyệt ngoại lệ.
- **Giảm thiểu:** phát triển profile trên node lab, ghi nhận deny hợp lệ, chuyển lại enforce sau kiểm thử, tự động phát hiện ngoại lệ complain kéo dài.

Complain mode là **công cụ chẩn đoán** có giá trị, không phải kết quả hardening cuối cùng.

### 10.5. Kịch bản E — Container privileged làm suy yếu lớp bảo vệ

**Bối cảnh:** agent được cấp `privileged: true` để khắc phục lỗi mount, đồng thời manifest vẫn khai `RuntimeDefault` và `allowPrivilegeEscalation: false`.

- **Rủi ro:** chế độ privileged thường thay đổi mạnh capability/device/LSM và những hạn chế khác; ý nghĩa thực tế của các trường phải xét theo runtime/kernel.
- **Điều kiện cần xác minh:** những controls nào thực tế còn hiệu lực trên process đang chạy, socket/host namespace nào được chia sẻ, agent cần chức năng quản trị nào.
- **Giảm thiểu:** thay bằng quyền và mount có phạm vi tối thiểu, đưa agent đặc quyền lên node pool quản trị riêng khi thật sự cần, gắn ngoại lệ với owner và expiry, quan sát audit.

**Không kết luận** `allowPrivilegeEscalation: false` cứu được mọi Pod privileged; cũng không kết luận tất cả security controls bị tắt giống nhau trên mọi engine. Kiểm chứng quá trình thực thi là điều bắt buộc.

### 10.6. Kịch bản F — Profile Localhost chỉ tồn tại ở một phần node

**Bối cảnh:** Pod dùng seccomp `Localhost`. Một số node đã cài profile phiên bản mới, số còn lại vẫn có phiên bản cũ hoặc chưa có.

- **Triệu chứng:** cùng manifest nhưng Pod bị từ chối khởi chạy, có hành vi khác nhau hoặc chỉ lỗi khi schedule sang node cụ thể.
- **Nguyên nhân giả định:** quản lý vòng đời profile không đồng bộ giữa các node, kernel/runtime khác phiên bản hoặc path tham chiếu chưa đúng.
- **Bằng chứng:** node placement, kubelet events, hash/version profile và khả năng load của node.
- **Giảm thiểu:** phát hành profile có version, kiểm tra đồng bộ trước rollout, định tuyến Pod đến node tương thích, có canary/rollback và cảnh báo drift.

Vì seccomp/LSM nằm trong ranh giới node, **quản trị cấu hình đồng nhất trên fleet** là một phần của DevSecOps, không thể chỉ review YAML trong Git.

## 11. Xử lý lỗi `permission denied` mà không phá bỏ chính sách

Một lỗi `EPERM` hoặc `EACCES` có thể xuất hiện vì DAC, capability, seccomp, AppArmor, SELinux, mount read-only, user namespace hoặc quyền API ứng dụng. Đổi sang privileged/Unconfined đôi khi làm lỗi biến mất nhưng **không xác định nguyên nhân** và có thể mở bề mặt tấn công nghiêm trọng.

### 11.1. Cây chẩn đoán

~~~mermaid
flowchart TD
    A["Operation bị từ chối"]
    B["Xác định syscall/path/API và thời điểm"]
    C{"Có audit seccomp/LSM tương ứng?"}
    D["Kiểm tra rule/profile và trạng thái enforce"]
    E["Kiểm tra UID/GID, mode/ACL, mount, capabilities"]
    F["Đối chiếu trên node/runtime và process đúng"]
    G{"Thao tác thật sự cần cho nghiệp vụ?"}
    H["Giữ từ chối; sửa ứng dụng hoặc loại bỏ nhu cầu"]
    I["Giới hạn ngoại lệ nhỏ nhất và kiểm thử lại"]
    A --> B
    B --> C
    C -->|Có| D
    C -->|Không hoặc chưa thu thập| E
    D --> F
    E --> F
    F --> G
    G -->|Không| H
    G -->|Có| I
~~~

**Quy trình cụ thể:**

1. Xác định **operation** thất bại (đọc file, bind port, tạo thread, mount, truy cập device, gọi Kubernetes API), không chỉ ghi “permission denied”.
2. Ghi **container, PID, image digest, Pod/node, thời điểm và đường nghiệp vụ**.
3. Đọc **UID/GID, capability masks, `NoNewPrivs`, `Seccomp` và `attr/current`** của process liên quan.
4. Với file: kiểm tra **owner/mode/ACL, mount read-only, volume source, SELinux label/AppArmor path** theo quyền quan sát; không in dữ liệu file nhạy cảm.
5. Với syscall: đối chiếu profile seccomp được triển khai, hành vi library/runtime và telemetry/audit được phép; một thông báo lỗi chưa chỉ ra lớp nào từ chối.
6. Với SELinux: kiểm tra sự kiện AVC, process/object labels và policy; không sửa context toàn bộ hệ thống chỉ để chạy thử.
7. Với AppArmor: kiểm tra enforce/complain và quy tắc tương ứng, không chuyển cả profile sang unconfined.
8. Nếu nghiệp vụ hợp lệ, đề xuất **ngoại lệ nhỏ nhất**, kiểm thử lại chức năng và an ninh, gắn owner và ngày rà soát.

### 11.2. Ma trận lỗi phổ biến

| Dấu hiệu | Giả thuyết cần xem | Không nên làm ngay |
| --- | --- | --- |
| Ứng dụng không bind cổng thấp | UID/capability `CAP_NET_BIND_SERVICE` hoặc cấu hình network phù hợp | Thêm `CAP_SYS_ADMIN` hoặc privileged |
| Không đọc được file dù Unix mode “đúng” | AppArmor rule, SELinux label, mount read-only, userns mapping | `chmod 777` cả thư mục, tắt LSM |
| Không chạy được chương trình con | Seccomp syscall, AppArmor exec transition, `no_new_privs`, file mode | Tắt toàn bộ seccomp hoặc MAC |
| Không tạo được mount | Seccomp, `CAP_SYS_ADMIN`, LSM, mount namespace và runtime | Cấp privileged cho app web |
| Không mở được device | Device cgroup, DAC/ACL, driver, LSM, device node | Mount toàn bộ `/dev` hoặc thêm mọi capability |
| Không tạo thêm thread/process | Cgroup PIDs, memory, seccomp runtime syscall, quota | Nâng mọi limit vô hạn |
| Không truy cập được Kubernetes API | ServiceAccount token, RBAC, network, API admission | Bỏ seccomp/SELinux hoặc cấp cluster-admin |

**Phương pháp tốt:** ghi rõ “lớp nghi ngờ”, “bằng chứng ủng hộ”, “bằng chứng phủ định” và “kiểm tra an toàn tiếp theo”. Không sửa quyền ở production chỉ để xem lỗi biến mất.

## 12. Vòng đời chính sách: xây dựng, kiểm thử, phân phối, giám sát

### Bước 1 — Xác định workload, tài sản và quyền cần thiết

Tài liệu hóa endpoint, đường đọc/ghi, socket, khả năng chạy process con, các syscall đặc thù, device, secrets, network, log và quyền Kubernetes API. Đánh dấu tài sản có độ nhạy cao, ví dụ database token, registry push credential, runtime socket và node mounts. Chỉ cấp những quyền cần cho use case.

### Bước 2 — Chọn baseline tối thiểu

Với workload ứng dụng thông thường:

- Dùng non-root khi ứng dụng hỗ trợ và thiết kế UID/GID rõ ràng.
- Drop capabilities, chỉ thêm quyền thực sự cần sau review.
- Yêu cầu `allowPrivilegeEscalation: false` và kiểm tra hiệu lực.
- Bật seccomp `RuntimeDefault` khi node/runtime hỗ trợ; cân nhắc profile Localhost nếu có lý do được chứng minh.
- Dùng AppArmor enforce **hoặc** SELinux enforcing phù hợp hệ điều hành/node và chính sách tổ chức.
- Giới hạn volume, secrets, host namespace, egress, CPU/memory/PIDs và tài khoản quản trị.

Đây là **đường cơ sở để đánh giá**, không phải bảo đảm mọi ứng dụng chạy ngay. Một số runtime/library, device plugin và system agent cần ngoại lệ được thiết kế riêng.

### Bước 3 — Phát triển profile trên node đại diện

Thử trên kernel, bản phân phối, container runtime và storage/network stack tương ứng production. Với AppArmor/SELinux, dùng audit/complain hoặc chế độ chẩn đoán có kiểm soát ở **lab riêng** để hiểu những rule cần thiết; với seccomp, sử dụng telemetry/syscall trace được phép và kiểm tra theo chức năng. Không tạo allowlist bằng cách máy móc cho tất cả sự kiện ghi nhận được: một hành động bất thường trong log có thể là rủi ro cần **từ chối**, không phải quyền cần thêm.

### Bước 4 — Test tương thích và tính chống chịu

Kiểm thử startup, readiness, shutdown, xử lý signal, tải cao, thay image/downgrade theo quy trình, dependency mới, hệ thống logging, volume/secret rotation và các đường nghiệp vụ hiếm. Chứng minh rằng việc từ chối quyền ngoài nhu cầu **không làm mất chức năng hợp lệ**.

### Bước 5 — Quản lý profile như cấu hình có phiên bản

Lưu policy đã review, ghi owner, change ticket, node compatibility, hash hoặc version, cơ chế phân phối và khả năng rollback. Chú ý profile `Localhost` phải có trên node thực, không chỉ tồn tại trong Git. Cơ chế CI nên kiểm tra cú pháp/cấu hình phù hợp nhưng **không thay thế bài thử trên kernel/runtime**.

### Bước 6 — Triển khai canary và audit

Triển khai thử lên nhóm workload/node giới hạn, theo dõi lỗi permission, container restart, startup failure, audit deny, latency và resource use. Tránh rollout thay đổi seccomp/LSM hàng loạt khi chưa biết ảnh hưởng. Có runbook ứng phó nếu policy làm ứng dụng không hoạt động.

### Bước 7 — Giám sát drift và ngoại lệ

Theo dõi Pod đòi `Unconfined` hoặc privileged, process không có filter mong muốn, AppArmor chuyển complain, SELinux node permissive, profile Localhost bị thiếu, capabilities phát sinh và thay đổi chính sách admission. Ngoại lệ cần owner, lý do, thời hạn và kiểm tra lại khi thay image, runtime hoặc kernel.

### Bước 8 — Rà soát sau sự cố hoặc thay đổi lớn

Khi có CVE kernel/runtime, image mới, thay base image, thư viện hoặc node pool, cập nhật threat model: syscall mới xuất hiện? Profile còn tương thích không? Có đường đọc dữ liệu mà MAC không ngăn? Chính sách có bị bỏ qua khi rollback/debug không? Kết quả cần là **backlog có bằng chứng**, không chỉ đánh dấu “đã bật”.

## 13. Bài thực hành: tạo bảng kiểm chứng phòng thủ nhiều lớp

### 13.1. Bối cảnh

Giả sử bạn được giao review Pod `reports-api` tại namespace `lab`. Pod là API nội bộ, đọc ConfigMap, gọi database qua network và không cần điều khiển interface mạng, thiết bị, mount host hoặc chạy lệnh quản trị hệ thống.

Mục tiêu là lập **bảng bằng chứng** về seccomp, capabilities, AppArmor/SELinux, không tìm cách vượt policy. Bạn có thể dùng Pod thật của lab hoặc soạn báo cáo dựa trên manifest giả định ở mục 7 nếu không có cluster; ghi rõ phần nào chỉ là giả định.

### 13.2. Thứ tự thao tác

1. Đọc Pod spec (chỉ securityContext, image, resource/volume references) và ghi node/container cụ thể.
2. Nếu image có công cụ và RBAC cho phép, đọc `/proc/1/status` và `/proc/1/attr/current`; nếu không được phép, ghi hạn chế và đề xuất nguồn dữ liệu từ agent/runtime.
3. Trên node lab (nếu có quyền), ghi LSM nào được kích hoạt, trạng thái enforcing, tên/version profile và runtime/kernel liên quan.
4. Đối chiếu **Capabilities declared** với `CapEff/CapBnd`; **seccomp desired** với `Seccomp`; **MAC desired** với nhãn/profile và trạng thái enforce.
5. Ghi rõ không thể kết luận syscall nào bị chặn chỉ từ `Seccomp: 2`; không thể kết luận file path nào bị chặn chỉ từ tên profile.
6. Đưa ra ba đề xuất kiểm soát bổ sung, bao gồm quyền API/secrets và admission, không chỉ kernel policy.

### 13.3. Mẫu bảng nộp bài

| ID | Điều cần kiểm chứng | Nguồn bằng chứng | Đã quan sát / giả định | Khoảng trống và owner |
| --- | --- | --- | --- | --- |
| KS-01 | UID/GID và user namespace | Pod securityContext, `/proc/1/status`, `uid_map` | Ghi đúng kết quả thực | Nhóm application/platform |
| KS-02 | Capabilities | `capabilities.drop/add`, `CapEff/CapBnd` | Bitmask/giải mã theo kernel | Node/runtime owner |
| KS-03 | `no_new_privs` | `allowPrivilegeEscalation`, `NoNewPrivs` | Có áp thực tế không? | Platform |
| KS-04 | Seccomp | `seccompProfile`, `Seccomp` và profile version | Có filter và đã biết policy chưa? | Security/platform |
| KS-05 | AppArmor | Node support, `appArmorProfile`, `attr/current`, enforce | Profile nào trên process? | Node security |
| KS-06 | SELinux (nếu dùng) | `getenforce`, `id -Z`/`attr/current`, object labels | Domain/level và volume labeling | Linux/storage |
| KS-07 | Host access | hostPath, devices, runtime socket, privileged | Có mở sang node không? | Infrastructure |
| KS-08 | Secrets và API | Secret refs, ServiceAccount, RBAC, egress | Có quyền ngoài chức năng không? | App/K8s security |
| KS-09 | Audit và recovery | Log policy denies, events, profile rollout/rollback | Có tìm được nguyên nhân khi lỗi? | SOC/SRE |

Không điền `PASS` chỉ vì Pod manifest có các trường tương ứng. Một kiểm tra `PASS` nên chỉ rõ **đã xem process/node nào**, kết quả là gì, thời điểm nào và bằng chứng có đủ để xác nhận enforcement không.

### 13.4. Bài tập phân loại lỗi

Phân tích ba tình huống, mỗi tình huống trả lời **ít nhất hai giả thuyết** và **hai nguồn bằng chứng**:

| Tình huống | Gợi ý phân tích |
| --- | --- |
| Ứng dụng đọc `/data/config.json` thất bại nhưng file mode `0644` | Mount/owner; AppArmor path; SELinux label; quy tắc khác của node |
| Chương trình con không được chạy sau khi bật seccomp/custom profile | Seccomp filter; AppArmor exec; `no_new_privs`; library/syscall tương thích |
| Pod đã drop capabilities nhưng vẫn gửi được dữ liệu qua HTTP | Network path, quyền ứng dụng đọc dữ liệu, secrets, API logic và egress policy |

**Đáp án định hướng:** không đủ dữ kiện để quy lỗi cho một lớp duy nhất. Nêu cách thu thập bằng chứng không phá cấu hình sản xuất mới là trọng tâm. Nếu thao tác là nhu cầu hợp lệ, cấp ngoại lệ hẹp nhất với owner; nếu thao tác không cần, giữ từ chối và sửa ứng dụng.

## 14. Những hiểu nhầm phổ biến

| Nhận định sai | Giải thích đúng |
| --- | --- |
| “Chỉ cần non-root là đủ bảo vệ kernel.” | Non-root giảm một số quyền, nhưng phải xem capabilities, seccomp, LSM, mount, API và user namespace. |
| “Đã drop toàn bộ capability nên không cần seccomp.” | Nhiều syscall hợp lệ không cần capability đặc biệt; seccomp vẫn có thể giảm bề mặt syscall. |
| “Seccomp `RuntimeDefault` có cùng rule ở mọi node.” | Profile phụ thuộc runtime, phiên bản và cấu hình; phải kiểm chứng. |
| “`Seccomp: 2` là bằng chứng container không thể khai thác kernel.” | Chỉ biết filter mode; không biết rule nào đang áp, cũng không bảo đảm kernel không có lỗi. |
| “AppArmor/SELinux và seccomp đều chặn syscall nên giống nhau.” | Seccomp tập trung syscall/đối số; LSM kiểm soát truy cập tài nguyên/đối tượng theo profile/label và hook. |
| “Có tên profile AppArmor là chắc đang enforce.” | Profile có thể ở complain hoặc không được gắn đúng process; cần kiểm tra mode thực tế. |
| “SELinux permissive cũng chặn truy cập nguy hiểm.” | Permissive chủ yếu dùng audit/chẩn đoán, không thực thi từ chối theo policy như enforcing. |
| “`chmod 777` sửa được mọi lỗi SELinux.” | SELinux MAC vẫn có thể từ chối; chmod rộng làm yếu DAC. |
| “Mount read-only khiến không thể lộ dữ liệu.” | Process có thể vẫn đọc được dữ liệu và truyền qua API/network được cấp. |
| “`CAP_SYS_ADMIN` chỉ phục vụ mount một thư mục.” | Capability này rất rộng và có thể tác động nhiều giao diện kernel. |
| “`allowPrivilegeEscalation: false` vô hiệu hóa mọi quyền root sẵn có.” | Nó không tự thu hồi quyền đã cấp và có ngoại lệ/giới hạn khi container có đặc quyền đặc biệt. |
| “Có AppArmor profile Localhost trong Git là đủ.” | Profile phải được nạp và áp trên node thích hợp; cần quản lý vòng đời và drift. |
| “Bật cùng lúc AppArmor và SELinux luôn bảo vệ tốt hơn.” | Khả năng đồng thời hỗ trợ phụ thuộc distro/kernel/LSM stacking; cần chính sách hợp lệ và enforcement thực tế. |
| “Kubernetes đã bật Pod Security Admission thì node kernel chắc chắn đúng policy.” | Admission kiểm tra resource; thực thi seccomp/LSM phụ thuộc runtime, kernel, profile và node. |
| “`permission denied` chắc chắn do seccomp.” | Có thể do DAC/ACL, mount, capability, LSM, API hoặc cgroup; cần evidence. |
| “AppArmor/SELinux giải quyết mọi vấn đề container security.” | Còn chuỗi cung ứng, registry, SBOM, secrets, network, RBAC, runtime monitoring và incident response. |

## 15. Câu hỏi ôn tập kèm giải thích

**Câu 1. Vì sao capabilities và seccomp không thay thế nhau?**  
Capabilities xác định một số đặc quyền kernel mà process được phép sử dụng. Seccomp quyết định những syscall/điều kiện nào được lọc. Một syscall có thể không cần đặc quyền nhưng vẫn là bề mặt cần hạn chế; ngược lại syscall được phép vẫn có thể bị từ chối do thiếu capability.

**Câu 2. Nếu một Pod có `capabilities.drop: ["ALL"]`, liệu process chắc chắn không thể đọc Secret?**  
Không. Process có thể đọc Secret mà nó được cấp qua volume/env theo UID/GID và policy khác; đọc file bình thường không nhất thiết cần capability đặc biệt. Cần giới hạn secrets, ServiceAccount, RBAC và đường egress.

**Câu 3. `Seccomp: 2` trong `/proc/1/status` chứng minh gì?**  
Nó cho biết process đang ở seccomp filter mode tại thời điểm quan sát. Không cho biết trực tiếp danh sách syscall/đối số bị chặn hay profile có phù hợp không.

**Câu 4. Khác biệt giữa `RuntimeDefault` và `Localhost`?**  
`RuntimeDefault` chọn profile mặc định do runtime cung cấp; `Localhost` tham chiếu profile tùy chỉnh đã được chuẩn bị tại node theo cơ chế tương ứng. Localhost yêu cầu quản lý phiên bản, phân phối và kiểm chứng profile.

**Câu 5. AppArmor complain có tương đương AppArmor enforce không?**  
Không. Complain là chế độ hỗ trợ quan sát/điều chỉnh policy, trong khi enforce thực hiện việc ngăn những hoạt động trái policy theo semantics của profile.

**Câu 6. Vì sao mode file đúng nhưng SELinux vẫn có thể từ chối?**  
Vì SELinux dựa trên process label, object label và policy; DAC và MAC là hai kiểm tra khác nhau. Cần xem context và sự kiện audit trước khi sửa file/volume.

**Câu 7. Có nên hard-code `s0:c123,c456` vào mọi Pod để bảo mật dữ liệu tốt hơn?**  
Không. MCS levels/categories cần được cấp và quản lý phù hợp runtime/policy. Dùng chung hoặc áp sai có thể gây lỗi chia sẻ, làm suy yếu phân tách hoặc phá vận hành.

**Câu 8. Vì sao `no_new_privs` không thay thế drop capabilities?**  
Nó ngăn một số cách nhận thêm đặc quyền khi exec, không xóa các capability đã có ở process. Cần giảm quyền hiện tại và ngăn đường nhận quyền mới.

**Câu 9. Một ứng dụng bị lỗi khi thêm seccomp profile tùy chỉnh. Phản ứng đầu tiên nên là gì?**  
Xác định syscall hoặc thao tác bị từ chối, nguồn log, phiên bản runtime, kernel và profile; kiểm thử ở môi trường phù hợp. Không lập tức tắt toàn bộ bảo vệ production; chỉ thêm ngoại lệ khi thật sự cần và đã review.

**Câu 10. Vì sao bật LSM không chứng minh image được phép chạy đã đáng tin?**  
LSM kiểm soát một số tương tác khi chạy; provenance, scanning, SBOM, chữ ký và chính sách registry/admission giải quyết các vấn đề khác của chuỗi cung ứng. Image độc hại có thể làm hại dữ liệu mà process được phép truy cập.

**Câu 11. Một Pod khai `seccompProfile: RuntimeDefault` nhưng `/proc/1/status` cho thấy `Seccomp: 0`. Có thể kết luận chính sách đã có hiệu lực không?**  
Chưa. Cần xác minh đang đọc đúng process/container, tính tương thích runtime/kernel và đường thực thi từ kubelet đến OCI runtime. Ghi lại bằng chứng và điều tra sự sai khác.

**Câu 12. Khi AppArmor chặn file trong mount namespace, nó kiểm tra dữ liệu bằng cách nào?**  
AppArmor dùng profile và các cơ chế policy/đường dẫn tương ứng; mount có thể thay đường dẫn nhìn thấy. Vì thế phải xem mount source, đường process truy cập, profile và log audit, không chỉ tên file từ image.

**Câu 13. Tại sao SELinux enforcing và `runAsNonRoot` nên cùng tồn tại?**  
UID/GID với DAC giúp giảm quyền danh tính; SELinux MAC bổ sung quy tắc theo nhãn để hạn chế object được truy cập. Hai lớp giảm phụ thuộc vào một quyết định phân quyền duy nhất.

**Câu 14. Vì sao cần giám sát lúc profile AppArmor chuyển từ enforce sang complain?**  
Vì hành vi trái policy có thể không còn bị từ chối như trước; đây là thay đổi trạng thái bảo vệ, có thể là ngoại lệ hợp lệ ngắn hạn hoặc drift nguy hiểm.

**Câu 15. Khi một Pod chạy privileged, tại sao không thể chỉ đọc YAML để khẳng định seccomp/AppArmor vẫn chặn đủ?**  
Privileged có thể ảnh hưởng cách runtime áp hoặc nới lỏng các kiểm soát. Cần xem capabilities, `Seccomp`, profile/label, chính sách node và hoạt động thực tế theo engine/kernel.

**Câu 16. Mối quan hệ giữa seccomp, NetworkPolicy và ServiceAccount là gì?**  
Seccomp hạn chế cửa vào kernel; NetworkPolicy (với CNI hỗ trợ) hạn chế một phần kết nối mạng; ServiceAccount/RBAC định nghĩa quyền gọi Kubernetes API. Chúng điều khiển các ranh giới khác nhau nên đều cần khi workload có tài sản nhạy cảm.

## 16. Checklist triển khai và tiêu chí bàn giao

### 16.1. Kiểm tra kỹ thuật

- **Identity:** biết UID/GID, user namespace mapping, ServiceAccount và quyền trên volumes/secrets.
- **Capabilities:** đã khai báo danh sách drop/add có chủ đích; các capability rộng phải có lý do và owner; kiểm tra `CapEff/CapBnd`.
- **No new privileges:** cấu hình `allowPrivilegeEscalation: false` nơi phù hợp và kiểm chứng `NoNewPrivs` trên process.
- **Seccomp:** workload dùng profile có chính sách; tránh `Unconfined` ngoài ngoại lệ; đã kiểm tra `Seccomp` và profile thực tế.
- **AppArmor:** với node hỗ trợ, profile đã nạp, gắn đúng process và ở enforce; không để complain kéo dài ngoài quy trình.
- **SELinux:** với node sử dụng, `Enforcing` hoạt động, process/volume labels phù hợp và có bằng chứng kiểm tra access policy.
- **LSM support:** không giả định AppArmor và SELinux đều khả dụng; ghi rõ distro, kernel và runtime đang chạy.
- **Filesystem/network:** mount rootfs read-only khi phù hợp, hạn chế hostPath/socket, NetworkPolicy/egress và secret scope.
- **Admission:** kiểm tra Pod Security Standards và chính sách bổ sung; phân biệt enforce, warn, audit và ngoại lệ.
- **Runtime:** so sánh cấu hình trong Git/Pod với trạng thái kernel/LSM trên node đúng, không dừng ở YAML.
- **Supply chain:** image từ registry được kiểm soát; vulnerability scan/SBOM/provenance và kiểm chứng artifact ở đường triển khai.
- **Audit:** có nguồn sự kiện syscall/LSM deny, Pod/config drift và quyền truy cập nhật ký phù hợp, không đưa token/PII vào log.
- **Rollback:** có kế hoạch xử lý khi policy mới gây lỗi startup, latency, syscall hoặc volume access; không tắt toàn bộ bảo vệ để sửa nhanh.

### 16.2. Kết quả bài thực hành đạt yêu cầu

Một bản bàn giao hợp lệ nên có:

1. **Sơ đồ phòng thủ** cho một workload thể hiện UID/GID, capability, seccomp, LSM, mount, secret và ranh giới Kubernetes/node.
2. **Bảng kiểm chứng** ít nhất 8 kiểm soát với trạng thái *đã xác minh*, *giả thuyết* hoặc *chưa có bằng chứng*.
3. **Hai đường đe dọa có điều kiện:** một đường liên quan đặc quyền/syscall và một đường liên quan quyền file/secret/volume.
4. **Ba đề xuất cải thiện** có owner, mức ưu tiên, cách kiểm thử và nguồn bằng chứng sẽ được dùng để xác nhận.
5. **Một kế hoạch rollout** mô tả lab/canary, theo dõi deny logs, thử nghiệm tương thích và rollback.

Không nhất thiết mọi môi trường đều phải cài cả AppArmor lẫn SELinux. **Đạt yêu cầu** nghĩa là người học xác định được LSM khả dụng, chọn chính sách có hiệu lực cho nền tảng, phối hợp với seccomp/capabilities và giải thích rõ những ranh giới còn thiếu.

### Ghi nhớ cốt lõi

**Capabilities giới hạn một số đặc quyền của process; seccomp giới hạn những system call được phép tiếp cận kernel; AppArmor hoặc SELinux thực thi MAC trên các tài nguyên/đối tượng mà process tương tác.** Chúng là các lớp **bổ sung**, không phải những “công tắc an toàn” có thể thay thế nhau.

Trong DevSecOps, thiết kế tốt nhất không phải cấu hình có nhiều tên công nghệ nhất, mà là cấu hình **đúng quyền, đúng profile, đúng node, được kiểm thử và có bằng chứng đang thực thi**. Khi liên kết kernel security policy với image provenance, quản lý secret, admission, giám sát runtime và ứng phó sự cố, nhóm vận hành sẽ giảm khả năng một lỗi ứng dụng trở thành sự cố ảnh hưởng nhiều container hoặc toàn bộ host.
