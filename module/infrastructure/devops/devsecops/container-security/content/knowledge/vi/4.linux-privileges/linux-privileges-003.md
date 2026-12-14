# Linux capabilities và việc phân tách đặc quyền

## 1. Vì sao phải phân tách đặc quyền trong container?

Trên Linux, một tiến trình cần quyền để mở cổng mạng, truy cập tệp, gửi tín hiệu, thay đổi cấu hình mạng hoặc quản lý tài nguyên hệ thống. Mô hình truyền thống thường đối lập giữa **root** (UID 0, có rất nhiều quyền) và **người dùng thông thường**. Trong môi trường container, cách nhìn “đã chạy bằng root thì được phép làm mọi thứ” vừa thiếu chính xác vừa nguy hiểm: kernel còn kiểm tra các **capabilities**, user namespaces, quyền filesystem, seccomp, Linux Security Modules (LSM) và nhiều giới hạn khác.

**Linux capabilities** chia một phần những quyền đặc biệt vốn gắn với root thành các quyền nhỏ hơn. Thay vì trao toàn bộ quyền root cho một dịch vụ chỉ cần một thao tác đặc biệt, chúng ta có thể cân nhắc cấp đúng capability cần thiết, hoặc thay đổi thiết kế để dịch vụ **không cần capability nào**.

Trong chương **Đặc quyền Linux** của **DEVSECOPS_CONTAINER_SECURITY**, người học áp dụng mô hình **quyền tối thiểu (least privilege)** xuyên suốt chuỗi build → phân phối image → cấu hình Pod/container → runtime → giám sát và ứng phó sự cố. Đây là nền tảng để hiểu vì sao image chạy non-root, `capabilities.drop: ["ALL"]`, `allowPrivilegeEscalation: false`, seccomp và chính sách Kubernetes cần đi cùng nhau.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt UID/GID, root, Linux capabilities và quyền trên tài nguyên.
2. Giải thích các tập capability **Permitted, Effective, Inheritable, Bounding, Ambient** và cách chúng liên quan đến `execve`.
3. Nhận diện capabilities rủi ro cao như `CAP_SYS_ADMIN`, `CAP_NET_ADMIN`, `CAP_SYS_PTRACE`, `CAP_DAC_OVERRIDE` và cách giới hạn phạm vi chúng.
4. Đọc capability mask trong `/proc/<pid>/status`, kiểm tra cấu hình Docker và Kubernetes.
5. Thiết kế ứng dụng non-root, giảm capabilities, ngăn tăng đặc quyền và kiểm soát ngoại lệ.
6. Phân tích kịch bản xâm nhập container và chọn điểm cắt chuỗi leo thang đặc quyền.

## 2. Ba khái niệm dễ bị nhầm: root, quyền file và capabilities

### 2.1. UID 0 và người dùng root

Mỗi tiến trình Linux có các định danh người dùng/nhóm, trong đó có real UID, effective UID và các ID liên quan khác. Trên hệ thống truyền thống, **UID 0** được xem là tài khoản đặc quyền. Nhưng Linux hiện đại còn kiểm tra capabilities, và container runtime có thể loại bỏ nhiều capabilities ngay cả khi tiến trình chạy với UID 0.

Hai câu hỏi cần tách biệt:

- **Tiến trình có UID nào?** Kiểm tra bằng `id` hoặc thông tin trong `/proc/<pid>/status`.
- **Tiến trình được kernel cho phép làm những thao tác đặc biệt nào?** Kiểm tra capability sets, quyền đối tượng, user namespace, LSM và các policy áp dụng.

Trong container Linux thông thường, UID 0 **không có nghĩa** có mọi capability trên host. Ngược lại, một tiến trình **không phải root** vẫn có thể được cấp một số capabilities thông qua cấu hình runtime hoặc file capabilities, tùy điều kiện thực thi.

### 2.2. Quyền file thông thường (DAC)

Discretionary Access Control (DAC) dùng UID, GID, owner và permission bits như `rwx`. Ví dụ tệp chỉ root đọc được có thể chặn tiến trình non-root khi không có quyền bổ sung. Một số capabilities cho phép bỏ qua *một phần* kiểm tra DAC:

- `CAP_DAC_OVERRIDE`: bỏ qua nhiều kiểm tra quyền đọc, ghi và thực thi theo DAC.
- `CAP_DAC_READ_SEARCH`: bỏ qua kiểm tra đọc/search theo phạm vi capability này, nhưng không đồng nghĩa quyền ghi tùy ý.

Khả năng bỏ qua DAC không tự động vượt qua mọi hạn chế của SELinux/AppArmor, mount read-only, filesystem encryption hoặc các kiểm tra kernel khác.

### 2.3. Capabilities không phải “tên khác” của root

Mỗi capability đại diện cho một nhóm thao tác đặc quyền nhất định, chẳng hạn:

- `CAP_NET_BIND_SERVICE` cho phép bind cổng thuộc phạm vi privileged port theo cấu hình hệ thống.
- `CAP_CHOWN` cho phép thay đổi owner/group tệp vượt giới hạn thông thường.
- `CAP_NET_ADMIN` cho phép nhiều thao tác quản trị network stack trong phạm vi network namespace có liên quan.
- `CAP_SYS_TIME` cho phép điều chỉnh đồng hồ hệ thống trong phạm vi kiểm tra của kernel.

Không phải mọi hành động nguy hiểm đều được kiểm soát bằng capabilities: secret lộ qua biến môi trường, token Kubernetes quá quyền, Docker socket được mount vào container hay endpoint ứng dụng thiếu xác thực vẫn gây rủi ro khi capability set có vẻ rất ít.

| Câu hỏi | Cơ chế chính cần xem | Ví dụ |
|---|---|---|
| “Tôi là user nào?” | UID/GID, user namespace | `id -u` |
| “Tôi có đọc được tệp này không?” | DAC, ACL, capabilities, LSM, mount | `ls -l`, file owner |
| “Tôi có bind cổng đặc quyền không?” | `CAP_NET_BIND_SERVICE` và sysctl liên quan | Cổng dưới ngưỡng cấu hình |
| “Tôi có thể tạo raw network socket không?” | `CAP_NET_RAW`, network namespace, seccomp | Chương trình thao tác raw packets |
| “Tôi có được quản trị Kubernetes không?” | Service account/RBAC/API authentication | Quyền tạo Pod/Secret |
| “Tôi có dùng được 8 CPU không?” | Cgroups và tài nguyên node | CPU quotas, scheduler |

**Không dùng quyền Linux để suy đoán quyền Kubernetes API**, và cũng không cho rằng service account token bị vô hiệu hóa chỉ vì tiến trình chạy non-root.

## 3. Từ “superuser toàn quyền” đến nhiều capabilities

Linux chia quyền đặc biệt thành nhiều capability bits. Mỗi capability kiểm soát một nhóm thao tác mà kernel có thể yêu cầu. Danh sách và ngữ nghĩa thay đổi theo phiên bản kernel; cần đối chiếu hệ thống thực tế.

| Capability | Chức năng điển hình | Vì sao cần thận trọng trong container? |
|---|---|---|
| `CAP_CHOWN` | Thay đổi UID/GID sở hữu tệp | Có thể tác động file/volume dùng chung nếu quyền và mount cho phép |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số kiểm tra quyền DAC | Tăng khả năng đọc/ghi dữ liệu ngoài ý định |
| `CAP_DAC_READ_SEARCH` | Bỏ qua một số kiểm tra read/search của DAC | Mở rộng khả năng đọc tài nguyên |
| `CAP_FOWNER` | Bỏ qua một số kiểm tra yêu cầu là owner | Có thể thay đổi thuộc tính tệp không thuộc sở hữu |
| `CAP_SETUID` / `CAP_SETGID` | Thay đổi định danh người dùng/nhóm theo quyền | Cho phép thay đổi danh tính tiến trình; cần kiểm tra phạm vi user namespace |
| `CAP_SETPCAP` | Một số thao tác quản lý capability sets | Có thể ảnh hưởng quyền cho tiến trình và các lần exec |
| `CAP_SETFCAP` | Đặt file capabilities | Thay đổi cách executable nhận quyền khi chạy |
| `CAP_NET_BIND_SERVICE` | Bind cổng Internet đặc quyền | Nhiều dịch vụ có thể dùng cổng cao, không cần cấp capability này |
| `CAP_NET_RAW` | Tạo raw/packet sockets theo phạm vi kernel | Có thể hỗ trợ thao tác mạng không cần thiết với ứng dụng thông thường |
| `CAP_NET_ADMIN` | Cấu hình interfaces, routes, firewall và tác vụ quản trị mạng khác | Có thể thay đổi mạng của namespace; đặc biệt rủi ro khi chia sẻ host network |
| `CAP_SYS_PTRACE` | Một số thao tác inspect/trace tiến trình khác | Có thể làm tăng nguy cơ đọc dữ liệu/secret của tiến trình được phép truy cập |
| `CAP_MKNOD` | Tạo special file nodes | Phải kết hợp với device policy; có thể tăng bề mặt truy cập thiết bị |
| `CAP_IPC_LOCK` | Khóa bộ nhớ theo phạm vi quyền | Có thể ảnh hưởng tài nguyên nếu không có chính sách giới hạn |
| `CAP_SYS_RESOURCE` | Vượt hoặc điều chỉnh một số giới hạn tài nguyên | Làm suy yếu mục tiêu hạn mức đối với thao tác được phép |
| `CAP_SYS_ADMIN` | Rất nhiều thao tác quản trị hệ thống | Phạm vi rộng, khó kiểm toán; cần tránh cấp cho ứng dụng thông thường |
| `CAP_SYS_MODULE` | Nạp/gỡ module kernel | Đặc biệt nguy hiểm nếu thực sự có quyền tác động kernel host |
| `CAP_SYS_TIME` | Đổi thời gian hệ thống trong phạm vi thích hợp | Có thể tác động tính đúng đắn của hệ thống, log và giao thức |
| `CAP_BPF` / `CAP_PERFMON` | Các nhóm thao tác BPF/performance monitoring trên kernel hỗ trợ | Có thể tạo khả năng quan sát hoặc tác động sâu; cần xem kernel và LSM |
| `CAP_CHECKPOINT_RESTORE` | Một số thao tác checkpoint/restore | Không cần thiết với phần lớn ứng dụng thông thường |

Các capabilities như `CAP_BPF`, `CAP_PERFMON` được tách từ một phần chức năng trước đây gắn với `CAP_SYS_ADMIN` trên các kernel hiện đại; `CAP_CHECKPOINT_RESTORE` xuất hiện sau đó. Do đó, **không hard-code một danh sách quyền “luôn luôn tồn tại”** cho mọi Linux kernel.

### 3.1. Vì sao CAP_SYS_ADMIN đặc biệt nguy hiểm?

`CAP_SYS_ADMIN` bao trùm nhiều tác vụ quản trị khác nhau, trong đó có những thao tác liên quan đến mount và quản lý hệ thống theo điều kiện kernel. Nó thường được xem là capability quá rộng để cấp tùy tiện.

Điều này **không có nghĩa** chỉ có `CAP_SYS_ADMIN` là đủ để mọi container chiếm quyền host. Khả năng tác động vẫn phụ thuộc user namespace, mount namespace, quyền thiết bị, seccomp, LSM và API kernel thực tế. Tuy nhiên, nếu kết hợp với `--privileged`, host mounts hoặc quyền khác, rủi ro tăng đáng kể.

Quy tắc vận hành: khi một ứng dụng đòi `CAP_SYS_ADMIN`, hãy xem đó là yêu cầu **cần review kiến trúc**, tìm API hoặc cơ chế thay thế, tách tác vụ đặc quyền ra khỏi service chính và đặt phạm vi có thể kiểm toán.

### 3.2. CAP_NET_BIND_SERVICE có luôn cần cho cổng 80/443?

Truyền thống, bind TCP/UDP port dưới 1024 yêu cầu `CAP_NET_BIND_SERVICE`. Trên Linux hiện đại, ngưỡng này có thể được điều chỉnh qua `net.ipv4.ip_unprivileged_port_start` trong network namespace. Vì vậy:

- Kiểm tra sysctl và runtime của môi trường cụ thể.
- Một lựa chọn đơn giản là để ứng dụng lắng nghe **8080/8443** và để ingress/proxy bên ngoài nhận **80/443**.
- Nếu cần bind cổng đặc quyền thực sự, chỉ cấp capability cần thiết sau khi đánh giá user, networking và runtime policy.

Không gắn `CAP_NET_ADMIN` hoặc chạy `--privileged` chỉ để mở cổng HTTP thông thường.

## 4. Năm tập capability của tiến trình

Không thể hiểu Linux capabilities chỉ bằng câu “process có CAP_X”. Linux duy trì nhiều **tập (sets)** điều khiển khả năng sử dụng và kế thừa quyền:

| Tập | Ký hiệu thường gặp | Ý nghĩa thực tế |
|---|---|---|
| **Permitted** | P, `CapPrm` | Những capabilities tiến trình được phép đưa vào Effective theo quy tắc kernel |
| **Effective** | E, `CapEff` | Các capabilities kernel thường kiểm tra khi tiến trình gọi thao tác đặc quyền |
| **Inheritable** | I, `CapInh` | Những capabilities có thể tham gia cơ chế kế thừa khi `execve`, phối hợp file inheritable bits |
| **Bounding** | B, `CapBnd` | Giới hạn các capabilities mà chương trình có thể giành được thông qua đường file-permitted khi `execve`; giảm trần quyền |
| **Ambient** | A, `CapAmb` | Các capabilities có thể được giữ qua `execve` của executable không mang đặc quyền đặc biệt, dưới điều kiện phù hợp |

Thông thường `Effective` là tập con của `Permitted`; `Ambient` phải nằm trong cả `Permitted` và `Inheritable`. **Bounding không đơn giản là “mọi quyền tiến trình đang có”**: nó tham gia quy tắc tính capabilities của chương trình mới và có một số tinh tế liên quan file inheritable. Cách hiểu an toàn khi hardening là giảm **cả capability được cấp lúc tạo container và con đường lấy thêm quyền sau này**.

### 4.1. Ví dụ cách đọc capability masks

Trong Linux, `/proc/<pid>/status` thường có các dòng:

~~~text
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
NoNewPrivs: 1
~~~

Các giá trị ví dụ trên minh họa một tiến trình không có capability bit ở những tập được liệt kê; **không phải kết quả mặc định của mọi container**. Mask được in dạng hexadecimal. Để giải mã tên capability, công cụ thuộc bộ **libcap** có thể hỗ trợ:

~~~bash
capsh --decode=0x0000000000000000
~~~

`capsh` không có sẵn trong mọi base image; chỉ sử dụng khi công cụ đã được cài trên máy lab hoặc môi trường quan sát được phê duyệt. Không thêm tool đặc quyền vào production image chỉ để đọc capability.

Để đọc một tiến trình cụ thể:

~~~bash
grep -E '^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):' /proc/self/status
grep -E '^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):' /proc/1/status
~~~

Lưu ý `/proc/self` thuộc tiến trình đang đọc, còn `/proc/1` trong container thường là PID 1 **theo PID namespace của container**, không phải PID 1 của host. Muốn kiểm tra chính xác ứng dụng, hãy lấy PID và quan sát đúng process, đồng thời chú ý permission của `/proc`.

### 4.2. Capabilities thay đổi thế nào khi chạy chương trình khác?

Khi `execve` chạy executable mới, kernel tính toán capability sets của tiến trình mới dựa trên các tập đang có, file capabilities, thuộc tính đặc quyền của file và những điều kiện như `no_new_privs`. Các quy tắc này có chi tiết riêng đối với root, setuid và user namespace.

Ví dụ hai tình huống:

1. Một executable thông thường không có file capabilities. Nếu tiến trình đã có ambient capability hợp lệ, capability đó có thể tiếp tục tồn tại trong các tập thích hợp sau lần exec.
2. Một executable có thuộc tính đặc quyền (chẳng hạn setuid hoặc file capabilities). Ambient set bị xóa theo quy tắc thực thi đối với privileged files; các quyền mới còn bị ràng buộc bởi bounding set và `no_new_privs`.

Đừng dự đoán capabilities sau `execve` chỉ bằng UID hay nội dung Dockerfile. Kiểm tra **effective capabilities của tiến trình đang chạy**, chính sách runtime và thuộc tính executable.

## 5. File capabilities, setuid và no_new_privs

### 5.1. File capabilities

Linux hỗ trợ metadata mở rộng `security.capability` gắn với executable. Công cụ `setcap` và `getcap` thuộc libcap có thể quản lý/đọc metadata này:

~~~bash
# Minh họa cú pháp quản trị trên executable do bạn sở hữu trong lab:
sudo setcap cap_net_bind_service=+ep /opt/lab/server
getcap /opt/lab/server
~~~

Ý nghĩa ở mức khái niệm: executable được đánh dấu để có thể nhận `CAP_NET_BIND_SERVICE` khi chạy, nếu các quy tắc kernel cho phép. Đây **không phải** hướng dẫn thao tác trên hệ thống production hay executable sẵn có của host. Chỉ dùng lệnh `setcap` khi đã có lab riêng, file mục tiêu hợp lệ và quyền quản trị được cho phép.

File capabilities còn phụ thuộc:

- File system hỗ trợ extended attributes và khả năng bảo toàn metadata trong quá trình build/copy.
- User namespace, file owner, định dạng file capability và kernel/runtime.
- Bounding set, `no_new_privs`, mount flags (ví dụ `nosuid`) và các kiểm soát khác.
- Cách container runtime khởi tạo các tập capability.

Nếu Docker/Kubernetes đã **drop toàn bộ capabilities**, cố gắng đặt file capability cho một executable không nhất thiết cho phép tiến trình lấy lại quyền bị loại khỏi bounding set. Kiểm tra runtime thật thay vì coi `setcap` là phương pháp “vượt” mọi chính sách.

### 5.2. Setuid/setgid khác gì capabilities?

Executable có bit `setuid` có thể thay đổi effective UID khi thực thi theo các điều kiện kernel. File capabilities lại mô tả những quyền cụ thể hơn là chỉ dựa vào thay đổi UID. Cả hai đều có rủi ro nếu áp cho code dễ bị tấn công.

Phương án ưu tiên:

1. Thiết kế để service không cần thao tác đặc quyền.
2. Nếu cần, tách một helper thực hiện đúng chức năng nhạy cảm, với giao diện nhỏ và kiểm tra đầu vào.
3. Giới hạn helper bằng UID/GID, capabilities, filesystem/mount, seccomp/LSM và quyền gọi.
4. Quan sát và kiểm toán quá trình sử dụng helper.

### 5.3. no_new_privs

Flag kernel **no_new_privs** ngăn tiến trình giành thêm đặc quyền qua `execve` so với quyền vốn có theo ngữ nghĩa của cơ chế này. Nó ngăn các con đường tăng quyền qua setuid và file capabilities khi thực thi chương trình, và được kế thừa bởi tiến trình con.

Docker có tuỳ chọn:

~~~bash
docker run --rm --security-opt no-new-privileges alpine:3.21 sh -c 'grep NoNewPrivs /proc/self/status'
~~~

Kết quả thường là `NoNewPrivs: 1` khi tính năng được thực thi. **no_new_privs không tự xóa những quyền đang hiệu lực**, không thay việc drop capabilities, và không hạn chế quyền Kubernetes API nếu token quá quyền đã có sẵn. Nó nên được kết hợp với giảm quyền ngay từ đầu.

## 6. Liên hệ với user namespace và các cơ chế bảo vệ khác

### 6.1. Capability luôn có phạm vi ngữ cảnh

Một phần các kiểm tra capability được thực hiện **trong user namespace có liên quan**. Container có user namespace riêng có thể ánh xạ UID 0 trong container tới UID không đặc quyền trên host. Vì vậy, cùng tên `CAP_SYS_ADMIN` nhưng phạm vi quyền trong user namespace và các tài nguyên phụ thuộc có thể khác nhau.

Tuy nhiên, không nên kết luận rằng “có user namespace là đã an toàn”. Một số tài nguyên vẫn dùng chung kernel; mount host, device access, runtime vulnerabilities và các cơ chế quyền có thể tạo đường vượt ranh giới. Trên từng nền tảng, cần kiểm tra cấu hình user namespaces thực tế và quyền được áp.

### 6.2. Nhiều lớp phòng vệ có vai trò riêng

| Kiểm soát | Trả lời câu hỏi | Không thay thế |
|---|---|---|
| **Non-root user** | Ứng dụng chạy bằng định danh nào? | Capability sets và chính sách kernel |
| **Capabilities** | Những thao tác kernel đặc biệt nào được phép? | Seccomp, LSM, quyền filesystem, RBAC |
| **no_new_privs** | Có thể tăng đặc quyền qua `execve` không? | Giảm quyền hiện có và kiểm soát token |
| **Seccomp** | System calls nào bị từ chối/giới hạn? | Quyền truy cập dữ liệu ứng dụng |
| **AppArmor / SELinux** | Chính sách truy cập bắt buộc áp dụng thế nào? | Cgroups, network policy, patching |
| **Namespaces** | Tiến trình nhìn thấy phạm vi tài nguyên nào? | Cgroups và nguyên tắc least privilege |
| **Cgroups** | CPU/RAM/PIDs/I/O bị theo dõi và giới hạn thế nào? | Kiểm soát quyền kernel |
| **Read-only root filesystem** | File system gốc có thể ghi không? | Chặn mọi thao tác mạng hoặc ghi trên volume |
| **Kubernetes RBAC** | Service account có thể thao tác API nào? | Quyền Linux và kiểm soát image |

Một attacker khai thác ứng dụng để chạy lệnh trong container có thể vẫn đọc được những dữ liệu **mà ứng dụng vốn được phép đọc**. Ngay cả khi không có capability nào, secret mount được cấp rộng hoặc token service account được trao quá quyền vẫn là tài sản có thể bị lợi dụng.

### 6.3. Vì sao không nên dùng privileged mode?

Với Docker, `--privileged` thường mở rộng đáng kể capabilities và quyền đối với thiết bị, đồng thời có thể làm giảm nhiều lớp cô lập. Kubernetes `securityContext.privileged: true` cũng cấp quyền rất lớn theo runtime hỗ trợ.

Nếu workload “chỉ chạy được khi privileged”, cần xác định thao tác cụ thể bị từ chối; xem logs, yêu cầu capability/device/mount và tìm thiết kế tách helper đặc quyền. Không mặc định cấp `CAP_SYS_ADMIN` hay privileged để giải quyết mọi lỗi permission.

## 7. Tư duy phân tách đặc quyền trong kiến trúc ứng dụng

**Privilege separation** nghĩa là chia hệ thống thành các phần với phạm vi quyền khác nhau, sao cho một thành phần bị xâm nhập không tự động có quyền của toàn hệ thống.

~~~mermaid
flowchart TD
    I["Internet / đầu vào không tin cậy"] --> A["Ứng dụng web<br/>non-root, drop ALL"]
    A -->|"API xác thực + dữ liệu đã kiểm tra"| H["Helper chức năng hẹp<br/>chỉ quyền bắt buộc"]
    H --> R["Tài nguyên cần thao tác đặc biệt"]
    A --> L["Logs/metrics không nhạy cảm"]
    P["Policy/admission + runtime"] -.-> A
    P -.-> H
~~~

### 7.1. Bốn cách giảm nhu cầu cấp capability

1. **Đổi thiết kế:** thay bind cổng 80 trong container bằng cổng 8080; ingress/gateway phục vụ cổng 80/443.
2. **Dùng dịch vụ nền tảng:** thay tự sửa firewall trong ứng dụng bằng NetworkPolicy hoặc cấu hình mạng do platform team quản lý.
3. **Tách một helper:** một tiến trình có giao diện hẹp thực hiện thao tác thật sự đặc quyền; API chính tiếp tục non-root.
4. **Cấp quyền theo tác vụ/thời gian:** nếu môi trường hỗ trợ, dùng cơ chế ủy quyền ngắn hạn, giới hạn đối tượng và có audit; không giữ capability rộng cho vòng đời dài của web service.

### 7.2. Bảng phân vai theo chức năng

| Thành phần | Nhu cầu đặc quyền có thể có | Thiết kế ưu tiên |
|---|---|---|
| HTTP API | Thông thường không cần Linux capability đặc biệt | Non-root, port 8080, drop ALL |
| Worker xử lý queue | Đọc queue và ghi kết quả nghiệp vụ | Non-root, limit tài nguyên, token tối thiểu |
| Công cụ quan sát tiến trình | Có thể cần quyền tracing/BPF tùy chế độ | Agent chuyên biệt do platform quản lý, review từng capability |
| Tác vụ cấu hình mạng node | Có thể cần `NET_ADMIN` hoặc quyền node | Daemon/agent tin cậy riêng, không ghép vào ứng dụng internet-facing |
| Migration database | Thường cần quyền DB tạm thời | Job riêng với credential scope nhỏ, không cấp thêm kernel capabilities |
| Công cụ quản trị image registry | Cần quyền push/đọc artifact | Danh tính CI và policy registry, không phải quyền root trong container |

**Không suy ra capability từ tên công cụ.** Cần đối chiếu syscall/permission cụ thể, runtime config và sandbox của tổ chức để chứng minh quyền thật sự cần thiết.

## 8. Hardening bằng Docker: cấu hình và kiểm chứng

### 8.1. Mặc định của Docker không phải “không có quyền”

Docker Engine trong chế độ Linux containers thường cấp một **tập capabilities mặc định giới hạn** thay vì toàn bộ capabilities. Tập này có thể thay đổi theo phiên bản engine, runtime và policy. Do đó:

- Container root mặc định không có mọi quyền root trên host.
- Container không tự động có capability set rỗng.
- Cần kiểm tra **tiến trình đang chạy** thay vì suy đoán theo bản Docker hiện đang được dùng.

### 8.2. Lab A — Đọc quyền của container mặc định

Yêu cầu máy lab có Docker Engine chạy Linux containers. Dùng image Alpine minh họa, không đưa lệnh vào production. Hình ảnh/phần mềm từ registry cần được đánh giá và pin digest trong pipeline phát hành chính thức.

~~~bash
docker run --rm alpine:3.21 sh -c 'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status'
~~~

Ghi lại:

- `uid` và `gid`.
- Các trường `CapPrm`, `CapEff`, `CapBnd`.
- `NoNewPrivs`.

Kết quả sẽ tùy engine/runtime/host. Việc `id` báo root không có nghĩa mọi capability bit đều là 1.

### 8.3. Lab B — Chạy non-root và drop ALL

~~~bash
docker run --rm --name capability-lab --user 10001:10001 --cap-drop ALL --security-opt no-new-privileges --read-only --network none --pids-limit 64 --memory 64m --cpus 0.25 alpine:3.21 sh -c 'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status'
~~~

Đây là minh họa tải nhẹ, không mở cổng, không yêu cầu quyền host và chỉ đọc thông tin tiến trình. Giải thích:

| Cấu hình | Mục đích |
|---|---|
| `--user 10001:10001` | Chạy bằng UID/GID không phải 0 |
| `--cap-drop ALL` | Loại bỏ các capabilities khỏi tập được cấp lúc tạo container |
| `--security-opt no-new-privileges` | Hạn chế con đường lấy thêm đặc quyền qua exec |
| `--read-only` | Không cho ghi tùy ý lên root filesystem |
| `--network none` | Không cấp kết nối mạng ứng dụng cho lab |
| `--pids-limit`, `--memory`, `--cpus` | Giới hạn tài nguyên bằng cgroups; đây không phải capabilities |

Kỳ vọng đối với shell trong ví dụ: các mask capability không được cấp đều là 0; `NoNewPrivs: 1`. Nếu kết quả khác, kiểm tra phiên bản Docker, chính sách runtime và cách lệnh được thực thi. Không tự ý thêm `--privileged` để làm lab chạy được.

### 8.4. Thử nghiệm phạm vi tối thiểu khi có nhu cầu hợp lệ

Nếu thiết kế bắt buộc dùng một capability, Docker hỗ trợ `--cap-add` bên cạnh `--cap-drop`:

~~~bash
# Minh họa cấu hình, không khẳng định mọi executable non-root sẽ có Effective cap này:
docker run --rm --cap-drop ALL --cap-add NET_BIND_SERVICE --network none alpine:3.21 sh -c 'grep -E "^Cap(Prm|Eff|Bnd):" /proc/self/status'
~~~

Nếu dùng thêm `--user` non-root, khả năng capability được giữ trong **Effective** còn phụ thuộc cách runtime tạo process và quy tắc capabilities khi exec. Hãy xác minh bằng `/proc/<pid>/status` và kiểm tra hành vi ứng dụng thực tế. Ví dụ này dùng `--network none` để tránh tác động mạng ngoài ý muốn.

### 8.5. Kiểm tra cấu hình runtime qua inspect

Với container còn đang chạy (tên minh họa `my-app`):

~~~bash
docker inspect my-app --format '{{json .HostConfig.CapAdd}}'
docker inspect my-app --format '{{json .HostConfig.CapDrop}}'
docker inspect my-app --format '{{json .HostConfig.SecurityOpt}}'
docker inspect my-app --format '{{json .HostConfig.Privileged}}'
docker inspect my-app --format '{{json .Config.User}}'
~~~

`inspect` cho biết **cấu hình được yêu cầu**; nó không luôn mô tả chính xác mọi capability đang Effective trong từng tiến trình sau nhiều lần exec. Luôn đối chiếu config với `/proc/<pid>/status` khi cần bằng chứng điều tra.

## 9. Hardening bằng Kubernetes

### 9.1. SecurityContext theo Pod và container

Trong Kubernetes, trường `securityContext` ở cấp Pod và container có phạm vi khác nhau. Ví dụ dưới đây minh họa Deployment có một container chạy non-root, tắt leo thang đặc quyền, drop toàn bộ capabilities và sử dụng seccomp mặc định:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: privilege-demo
  namespace: privilege-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: privilege-demo
  template:
    metadata:
      labels:
        app: privilege-demo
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
          image: alpine:3.21
          command: ["/bin/sh", "-c"]
          args:
            - 'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status; sleep 300'
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "50m"
              memory: "16Mi"
            limits:
              cpu: "200m"
              memory: "64Mi"
~~~

**Giới hạn của ví dụ:** image `alpine:3.21` chỉ dùng để minh họa; trong hệ thống thực, thay bằng image đã được phê duyệt và tham chiếu theo digest, đồng thời bảo đảm ứng dụng tương thích filesystem chỉ đọc và non-root. Namespace `privilege-lab` phải được tạo trước khi áp Deployment.

### 9.2. Bài thực hành Kubernetes

Lưu manifest trên thành `privilege-demo.yaml` tại máy lab của bạn, rồi thực hiện:

~~~bash
kubectl create namespace privilege-lab
kubectl apply -f privilege-demo.yaml
kubectl -n privilege-lab rollout status deployment/privilege-demo
kubectl -n privilege-lab logs deployment/privilege-demo
kubectl -n privilege-lab get pods -l app=privilege-demo -o wide
kubectl -n privilege-lab describe deployment privilege-demo
~~~

Quan sát logs có `uid=10001` (hoặc định dạng `id` tương đương), capability masks và trạng thái `NoNewPrivs`. Một số môi trường có policy/cluster networking hoặc quota riêng, nên Pod có thể bị từ chối nếu namespace không cho phép image hay security context cụ thể.

Xác minh PodSpec:

~~~bash
kubectl -n privilege-lab get deployment privilege-demo -o yaml
~~~

Sau khi hoàn tất, xóa đối tượng và namespace **chỉ khi namespace vừa được tạo dành riêng cho lab**:

~~~bash
kubectl delete -f privilege-demo.yaml
kubectl delete namespace privilege-lab
~~~

Không xóa namespace đang dùng chung với workload khác.

### 9.3. Khi thật sự cần thêm một capability

Kubernetes dùng tên capability **không có tiền tố `CAP_`** trong cấu hình `add`/`drop`:

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
    add: ["NET_BIND_SERVICE"]
~~~

Đây là ví dụ về **ngoại lệ nhỏ** nếu workload thật sự cần bind privileged port trong môi trường yêu cầu capability này. Mỗi ngoại lệ cần lý do, người phê duyệt và phương án loại bỏ khi có thể. Trước tiên cân nhắc chạy cổng cao.

### 9.4. Pod Security Admission và những điểm cần nhớ

Kubernetes **Pod Security Standards** mức Restricted đặt ra các yêu cầu bảo vệ đối với Linux containers, trong đó có drop `ALL` capabilities và chỉ cho phép bổ sung `NET_BIND_SERVICE` theo chính sách chuẩn này. Các điều kiện khác còn liên quan non-root, seccomp, privilege escalation và chia sẻ host namespaces.

Pod Security Admission phải được cấu hình với namespace labels/mode phù hợp để thực thi các mức `enforce`, `audit` hoặc `warn`. Một manifest có `securityContext` an toàn là cần thiết, nhưng để bảo đảm mọi nhóm tuân thủ cần có policy **được áp tại admission**, kiểm tra ngoại lệ và quan sát vi phạm.

**Chú ý:** `allowPrivilegeEscalation: false` trong Linux được hiện thực hóa qua no_new_privs. Với container `privileged` hoặc có `CAP_SYS_ADMIN`, Kubernetes coi khả năng leo thang đặc quyền là được cho phép, bất kể giá trị cấu hình mong muốn; vì vậy cần ngăn privileged và các quyền quá rộng ngay từ admission.

## 10. Threat modeling: từ lỗi ứng dụng đến chiếm quyền

### 10.1. Hệ thống giả định

Một dịch vụ web có image từ registry, chạy trong Kubernetes, sử dụng non-root và cần kết nối database. Kẻ tấn công khai thác lỗ hổng đầu vào để thực thi mã trong tiến trình web.

~~~mermaid
flowchart LR
    E["Lỗ hổng ứng dụng"] --> C["Code thực thi trong container"]
    C --> A["Thử gọi thao tác kernel đặc quyền"]
    C --> S["Đọc secret/file mà app vốn truy cập được"]
    C --> K["Dùng service-account token nếu có"]
    A --> P["Kernel: capabilities + seccomp + LSM + namespaces"]
    S --> D["Nguy cơ lộ dữ liệu"]
    K --> R["Kubernetes RBAC / API"]
    P --> T["Cho phép hoặc từ chối syscall"]
~~~

Capabilities có thể làm giảm phạm vi thao tác kernel của nhánh **A**, nhưng không tự ngăn nhánh **S** và **K**. Vì thế, cần kiểm soát dữ liệu, token và quyền mạng song song.

### 10.2. Các kịch bản và ranh giới

| Kịch bản | Điều kiện thuận lợi cho attacker | Hậu quả có thể có | Biện pháp phòng thủ |
|---|---|---|---|
| Lạm dụng `CAP_NET_ADMIN` | Workload có quyền cấu hình mạng trong network namespace nhạy cảm | Thay đổi route/firewall hoặc thao tác mạng ngoài nhiệm vụ | Không cấp NET_ADMIN, cô lập netns, network policy |
| Lạm dụng `CAP_SYS_PTRACE` | Capability và điều kiện truy cập tiến trình phù hợp | Quan sát/bóc dữ liệu tiến trình khác | Drop SYS_PTRACE, tách process/PID namespace, LSM |
| Bỏ qua quyền file | `CAP_DAC_OVERRIDE` quá rộng cùng mount nhạy cảm | Đọc/ghi tệp trái phép theo DAC | Drop capability, mount tối thiểu, non-root, SELinux/AppArmor |
| Quản trị kernel/host | `CAP_SYS_ADMIN` hoặc privileged với host mounts | Mở rộng ảnh hưởng qua thao tác quản trị được phép | Loại bỏ privileged/SYS_ADMIN, cấm mount nhạy cảm, admission |
| Lạm dụng service account | Token Kubernetes quá quyền | Đọc Secret, tạo workload, di chuyển giữa namespaces | RBAC tối thiểu, `automountServiceAccountToken: false` khi được |
| Chạy setuid helper ngoài kế hoạch | Executable có setuid/file cap và môi trường cho phép tăng quyền | Tiến trình giành quyền cao hơn dự kiến | no_new_privs, loại helper không cần, scan image/files |

### 10.3. Một quyết định kiến trúc cụ thể

Giả sử một API cần lắng nghe trên cổng 80. Các lựa chọn có mức rủi ro khác nhau:

1. **Ưu tiên:** API chạy non-root trên cổng 8080; ingress/gateway nhận HTTPS/80/443 rồi chuyển tiếp vào Pod.
2. **Ngoại lệ có kiểm soát:** nếu thật sự cần bind cổng đặc quyền và kernel yêu cầu, cho phép riêng `NET_BIND_SERVICE`; drop capabilities khác.
3. **Cần xem lại thiết kế:** chạy toàn bộ API `privileged` hoặc thêm `SYS_ADMIN` chỉ vì lỗi bind port.

Một thay đổi thiết kế nhỏ ở điểm ingress có thể loại bỏ hẳn nhu cầu cấp đặc quyền cho mã ứng dụng tiếp xúc Internet.

## 11. Phát hiện và ứng phó khi nghi ngờ lạm dụng capability

### 11.1. Thu thập bằng chứng

Để điều tra, trước tiên giữ lại:

- Pod UID, namespace, node name, container ID, image digest, Deployment revision.
- SecurityContext đã khai báo và kết quả admission, bao gồm `capabilities.add/drop` và `allowPrivilegeEscalation`.
- UID/GID, `CapInh/CapPrm/CapEff/CapBnd/CapAmb` và `NoNewPrivs` của tiến trình liên quan.
- Process tree, executable path, thời điểm `execve`, log ứng dụng, sự kiện runtime.
- Các mount/volumes nhạy cảm, tình trạng host namespace, cgroup limits và quyền service account.
- Audit của Kubernetes API, image provenance, kết quả scan và lịch sử thay đổi pipeline/registry.

Quan sát ở container có thể bị giới hạn do thiếu công cụ hoặc quyền đọc `/proc`; giải pháp là dùng telemetry/runtime security agent đã được triển khai hợp lệ, không tự biến workload production thành privileged để “debug cho nhanh”.

### 11.2. Hành động theo mức độ

1. **Xác minh:** lỗi `EPERM` hoặc một cảnh báo syscall không tự chứng minh bị tấn công; đối chiếu thay đổi ứng dụng và baseline.
2. **Khoanh vùng:** nếu có dấu hiệu xâm nhập, giới hạn egress, tạm ngừng rollout hoặc cô lập workload theo quy trình incident response, chú ý tác động người dùng.
3. **Giữ chứng cứ:** lưu trạng thái và logs trước khi xóa/restart nếu tình huống cho phép.
4. **Loại bỏ nguyên nhân:** vá ứng dụng, thu hồi secret/token, loại capability không cần, sửa Dockerfile/manifests/policy.
5. **Tái triển khai:** build image từ nguồn tin cậy, scan, ký/xác minh theo chính sách, redeploy theo digest đã được phê duyệt.
6. **Kiểm tra hậu sự cố:** rà soát khả năng attacker đã chạm vào node, volume, registry hoặc quyền Kubernetes API; theo dõi hành vi bất thường tái xuất hiện.

Nếu đã có lý do tin rằng container bị chiếm quyền, chỉ thay capability set của process đang chạy không bảo đảm trạng thái sạch. Cần phục hồi từ artifact đáng tin cậy và xử lý credential đã bị ảnh hưởng.

## 12. Những lỗi thường gặp khi áp least privilege

| Triệu chứng | Giả thuyết cần kiểm tra | Cách tiếp cận |
|---|---|---|
| Ứng dụng bind port 80 báo permission denied | Thiếu NET_BIND_SERVICE hoặc ngưỡng privileged port phù hợp | Kiểm tra sysctl; ưu tiên cổng cao/gateway; ngoại lệ capability tối thiểu nếu cần |
| Ứng dụng chạy non-root không ghi được log | File owner/permission hoặc root filesystem read-only | Ghi stdout/stderr, chọn volume ghi được với quyền phù hợp |
| Chạy `capsh` trong image báo “not found” | Image tối giản không chứa libcap tools | Dùng `/proc/self/status` hoặc môi trường quan sát được duyệt |
| `CapEff` vẫn có bit sau khi chỉ đổi `USER` | Runtime vẫn cấp capability hoặc executable/file cap hợp lệ | Kiểm tra Effective set thật và `capabilities.drop` |
| Có `cap-add` nhưng non-root vẫn không làm được thao tác | Capability không Effective sau exec; seccomp/LSM hoặc namespace chặn | Xem `CapPrm/CapEff/CapBnd`, syscall và policy; đừng cấp privileged ngay |
| Docker/Kubernetes chặn thao tác hệ thống | Quyền kernel, namespace, LSM hoặc seccomp từ chối | Xác định syscall, errno, cấu hình và yêu cầu chính đáng |
| `allowPrivilegeEscalation: false` nhưng Pod không được admission | Có privileged, SYS_ADMIN hoặc cấu hình khác vi phạm policy | Sửa security context; tránh xung đột với Pod Security Restricted |
| Container không tạo được Pod mới qua API | RBAC không cho phép hoặc không có service account token | Xác minh nhu cầu nghiệp vụ; không thêm Linux capability để sửa RBAC |
| Image scan đạt nhưng runtime bị xâm nhập | Lỗ hổng chưa được nhận diện hoặc lỗi cấu hình/logic | Kết hợp scan, admission, runtime monitoring và phản ứng sự cố |

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Tiến trình trong container chạy bằng UID 0 nhưng `CapEff` không chứa `CAP_NET_ADMIN`. Tiến trình có mặc định được cấu hình interface mạng không?

**Gợi ý:** Không. Kernel kiểm tra capability thích hợp cùng namespace và chính sách liên quan; UID 0 trong container không tự cấp mọi quyền.

**Câu 2.** Vì sao chỉ dùng `USER 10001` trong Dockerfile chưa tương đương với `--cap-drop ALL`?

**Gợi ý:** UID/GID mô tả danh tính; runtime/file capabilities có thể cung cấp quyền đặc biệt dưới những điều kiện nhất định. Cần kiểm tra capability sets thực tế.

**Câu 3.** Một executable có file capability `cap_net_bind_service=ep` nhưng runtime drop `ALL` và bật no_new_privs. Có nên kỳ vọng executable vẫn lấy lại capability qua `execve` không?

**Gợi ý:** Không. Bounding set và no_new_privs đặt ràng buộc lên con đường giành quyền mới. Xác minh theo kernel/runtime cụ thể.

**Câu 4.** Một attacker không có Linux capabilities nhưng ứng dụng được mount secret DB và token Kubernetes có quyền đọc Secret của namespace. Rủi ro còn tồn tại không?

**Gợi ý:** Có. Quyền đọc dữ liệu được cấp cho ứng dụng và quyền API là những ranh giới khác với capabilities.

**Câu 5.** Vì sao `NET_BIND_SERVICE` là ngoại lệ có thể chấp nhận trong một số chính sách Pod Security Restricted, còn `SYS_ADMIN` cần tránh?

**Gợi ý:** NET_BIND_SERVICE có phạm vi chức năng hẹp; SYS_ADMIN bao phủ nhiều thao tác quản trị. Vẫn phải chứng minh nhu cầu và giới hạn ngoại lệ.

**Câu 6.** Một công cụ monitoring cần quan sát kernel, yêu cầu `CAP_BPF` và `CAP_PERFMON`. Có nên gắn thẳng những quyền đó vào tất cả ứng dụng?

**Gợi ý:** Không. Hãy thiết kế agent chuyên biệt do đội nền tảng quản lý, xét kernel/LSM và quyền tối thiểu, dùng kênh telemetry có kiểm soát cho ứng dụng.

**Câu 7.** Nếu `CapBnd` còn một số bit nhưng `CapEff` rỗng, có thể kết luận process không bao giờ có khả năng dùng capability nào không?

**Gợi ý:** Chưa thể. Bounding là một giới hạn đầu vào cho chuyển tiếp quyền; còn các quy tắc Permitted/Inheritable/Ambient, file capabilities và exec. Kiểm tra toàn bộ sets, no_new_privs và executable.

## 14. Checklist áp dụng trong DevSecOps

- [ ] Xác định mỗi service thực sự cần thao tác kernel đặc quyền nào, thay vì mặc định cấp theo root.
- [ ] Image khai báo `USER` non-root phù hợp và tránh executable setuid/file capabilities không cần.
- [ ] CI quét image, kiểm tra secret, SBOM và provenance; artifact được phát hành theo digest.
- [ ] Registry giới hạn quyền push/pull, bảo vệ tag và áp chính sách xác minh nguồn gốc.
- [ ] Docker/Kubernetes drop `ALL` capabilities, chỉ add ngoại lệ thật sự có lý do.
- [ ] Không dùng `--privileged`, `CAP_SYS_ADMIN` hay host mounts nhạy cảm cho ứng dụng thông thường.
- [ ] Bật `no-new-privileges` hoặc `allowPrivilegeEscalation: false` khi phù hợp.
- [ ] Áp seccomp, AppArmor/SELinux, read-only root filesystem, user namespaces và các giới hạn tài nguyên.
- [ ] Không tự mount service account token cho workload không dùng Kubernetes API; RBAC tối thiểu.
- [ ] Admission/Pod Security Standards được thực thi và có quy trình kiểm soát ngoại lệ.
- [ ] Có telemetry quan sát UID, capability changes, process exec, syscall bất thường và mount nhạy cảm.
- [ ] Tồn tại runbook xử lý tình huống: triage, cô lập, thu hồi credential, tái triển khai image sạch, kiểm tra node và registry.
- [ ] Kiểm tra thực nghiệm capability sets của tiến trình **đang chạy**, không chỉ nhìn Dockerfile hoặc YAML.

## 15. Tài liệu để đối chiếu

Các nguồn chính thức hữu ích khi cấu hình kernel/runtime hoặc cập nhật chính sách theo phiên bản:

1. Linux man-pages — [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): định nghĩa từng capability, các tập và quy tắc liên quan.
2. Linux man-pages — [prctl(2)](https://man7.org/linux/man-pages/man2/prctl.2.html): thao tác quản lý một số thuộc tính tiến trình, bao gồm no_new_privs.
3. Linux man-pages — [user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): phạm vi quyền trong user namespace.
4. Docker Docs — [Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities): `--cap-add`, `--cap-drop` và privileged mode.
5. Kubernetes Docs — [Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsNonRoot`, capability add/drop, privilege escalation và seccomp.
6. Kubernetes Docs — [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): các yêu cầu Baseline/Restricted.

## 16. Ghi nhớ

Linux capabilities giúp tách một phần các quyền truyền thống của root thành các quyền chuyên biệt, nhưng **quyền tối thiểu không đồng nghĩa chỉ “drop vài capability”**. Khi triển khai container, phải xem đồng thời định danh UID/GID, **năm capability sets**, cách quyền thay đổi qua `execve`, file capabilities, no_new_privs, user namespaces, seccomp/LSM, mount và Kubernetes RBAC.

Quy trình thực hành hiệu quả là **thiết kế để không cần đặc quyền → chạy non-root → drop ALL → chỉ cấp ngoại lệ nhỏ đã kiểm chứng → xác minh Effective/Bounding sets ở runtime → giám sát và ứng phó**. Khi thực hiện nhất quán từ image, registry, Pod đến node, từng lớp kiểm soát sẽ giới hạn phạm vi tác động nếu một ứng dụng bị khai thác.
