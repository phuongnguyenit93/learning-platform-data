# Quan sát namespace và cgroups của một container

Một container Linux thường nhìn thấy danh sách tiến trình, cây filesystem, giao diện mạng và tên máy khác với host. Nó cũng được cấp một phần CPU, bộ nhớ và số lượng tác vụ tùy cấu hình. Hai cơ chế Linux đóng vai trò trung tâm là **namespaces** (phân tách góc nhìn tài nguyên) và **control groups – cgroups** (theo dõi, phân chia và giới hạn việc sử dụng tài nguyên). Biết tên hai cơ chế chưa đủ cho bảo mật: người vận hành cần **quan sát trạng thái đang chạy, so sánh các góc nhìn, xác nhận chính sách thực thi và nhận ra điểm không được cách ly**.

Bài thuộc chương **Cách ly tiến trình** của học phần **DEVSECOPS_CONTAINER_SECURITY**. Mục tiêu là thực hành đọc bằng chứng có sẵn trong Linux, Docker và Kubernetes để hiểu chính xác một container **nhìn thấy những gì**, **dùng chung những gì**, **được cấp những quyền/tài nguyên nào**, cũng như các giới hạn khi triển khai image, Pod, secrets và giám sát runtime. Những kỹ thuật này là cơ sở cho threat modeling, hardening workload, phát hiện sai cấu hình và ứng phó sự cố.

> Phạm vi thực hành: dùng container thử nghiệm trên máy Linux/VM hoặc Docker Desktop được cấp quyền, và namespace Kubernetes lab nếu có. Ưu tiên lệnh **chỉ đọc**. Không yêu cầu dùng `--privileged`, thêm `CAP_SYS_ADMIN`, chạy thử phá vỡ cách ly hay đọc secret thật để hoàn thành bài.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả sự khác biệt giữa Linux namespace, cgroup, Linux capabilities, seccomp, SELinux/AppArmor và chính sách Kubernetes.
2. Nhận diện các namespace chính (PID, mount, network, UTS, IPC, user, cgroup, time), đọc đường `/proc/<pid>/ns/*` và đối chiếu namespace ID giữa các tiến trình.
3. Phân biệt cgroup v1 và v2; đọc `/proc/self/cgroup`, `/sys/fs/cgroup` cùng một số tệp giới hạn, thống kê CPU, memory và PIDs.
4. Đối chiếu kết quả bên trong container với `docker inspect`, `docker stats`, host Linux hoặc Pod spec mà không nhầm namespace ID với đặc quyền thực tế.
5. Nhận diện các dấu hiệu host namespace, giới hạn tài nguyên thiếu/misconfigured, quyền vượt nhu cầu; lập bảng quan sát có chứng cứ và cách giảm thiểu.
6. Giải thích tại sao nhiều namespace và cgroup đã bật **vẫn không tự động chứng minh workload an toàn**.

## 1. Tách hai câu hỏi: “nhìn thấy gì?” và “được dùng bao nhiêu?”

**Namespace** cung cấp một góc nhìn riêng về một loại tài nguyên kernel cho một hoặc nhiều tiến trình. Ví dụ PID namespace làm thay đổi tập PID nhìn thấy; network namespace quyết định bộ giao diện và route mạng; mount namespace chi phối cây mount. Hai tiến trình có thể chia sẻ một namespace cụ thể nhưng tách nhau ở các namespace khác.

**Cgroup** tổ chức tiến trình/tác vụ theo cây quản lý tài nguyên. Các controller như `cpu`, `memory`, `pids` và `io` có thể ghi nhận việc tiêu thụ và/hoặc áp đặt giới hạn, tùy kernel, phiên bản cgroups và cấu hình. Cgroup **không phải ranh giới cô lập bảo mật cho filesystem, network hay danh tính**.

| Câu hỏi | Cơ chế cần quan sát | Ví dụ bằng chứng |
| --- | --- | --- |
| Process bên trong nhìn thấy PID 1 nào? | PID namespace | `/proc/self/ns/pid`, `/proc/1/status`, `ps` |
| Container nhìn thấy mount/rootfs nào? | Mount namespace + mount setup | `/proc/self/ns/mnt`, `/proc/self/mountinfo` |
| Giao diện, route và port thuộc vùng mạng nào? | Network namespace | `/proc/self/ns/net`, `ip addr`, `ip route` |
| Tên máy/container hiển thị là gì? | UTS namespace | `/proc/self/ns/uts`, `hostname` |
| Process có ánh xạ UID/GID khác host không? | User namespace + credentials | `/proc/self/ns/user`, `/proc/self/uid_map`, `/proc/self/gid_map` |
| CPU và memory đang sử dụng/giới hạn bao nhiêu? | Cgroups | `cpu.max`, `memory.max`, `memory.current` hoặc các file v1 tương ứng |
| Có chặn syscall/giảm đặc quyền không? | Seccomp, capabilities, LSM | `/proc/self/status`, Pod/container security context, policy |
| Ai được sửa Deployment hoặc cấp volume/secret? | Kubernetes API/RBAC/admission | Pod spec, Role/RoleBinding, audit và admission policy |

Sơ đồ khái niệm:

~~~mermaid
flowchart TB
    K["Một Linux kernel"]
    K --> NS["Namespaces: góc nhìn tài nguyên"]
    K --> CG["Cgroups: kế toán/giới hạn tài nguyên"]
    K --> ACCESS["Cơ chế quyền: UID/GID, capabilities, LSM, seccomp"]
    NS --> N1["PID / mount / network / UTS / IPC"]
    NS --> N2["User / cgroup / time (khi hỗ trợ)"]
    CG --> C1["CPU, memory, pids, I/O..."]
    ACCESS --> P1["Quyền đọc/ghi, syscall, đặc quyền"]
    N1 --> PROC["Process của container"]
    N2 --> PROC
    C1 --> PROC
    P1 --> PROC
~~~

Một Pod có PID namespace riêng và giới hạn memory vẫn có thể có quyền đọc secret nhiều hơn nhu cầu hoặc được mount host socket. Hãy quan sát **namespace + cgroup + quyền + mount/network thực tế** thay vì chọn một chỉ số duy nhất.

## 2. Các loại namespace và điều chúng không đảm bảo

| Namespace | Identifier thường thấy ở `/proc/<pid>/ns` | Vai trò | Giới hạn cần ghi nhớ |
| --- | --- | --- | --- |
| **PID** | `pid`, đôi khi `pid_for_children` | Cách tiến trình nhìn thấy PID và quan hệ tiến trình | Không tự chặn tương tác qua socket, file, API hoặc kernel |
| **Mount** | `mnt` | Bảng/cây mount mà tiến trình nhìn thấy | Bind mount/volume vẫn có thể trỏ tới dữ liệu dùng chung |
| **Network** | `net` | Interface, route, port, network stack theo netns | Kết nối ra ngoài phụ thuộc CNI, firewall, egress policy |
| **UTS** | `uts` | Hostname và domain name của hệ thống | Hostname khác không tương đương cô lập quyền truy cập |
| **IPC** | `ipc` | Một số cơ chế System V IPC và POSIX message queues | Cơ chế chia sẻ qua file/socket/network vẫn có thể tồn tại |
| **User** | `user` | Ánh xạ user/group IDs, phạm vi quyền capability | “Root trong container” và UID host có thể khác hoặc trùng tùy mapping |
| **Cgroup** | `cgroup` | Góc nhìn của process về đường cgroup | Không tự tạo giới hạn CPU/memory; phải đọc controller |
| **Time** | `time`, `time_for_children` | Cho phép khác biệt offset của một số đồng hồ monotonic/boottime | Không tự tạo đồng hồ thời gian thực riêng hay chính sách bảo mật |

**Khả dụng phụ thuộc kernel, runtime và cấu hình.** Một container không nhất thiết có cả tám namespace tách biệt. Ví dụ workload với `hostNetwork: true` có thể chia sẻ network namespace của node; Kubernetes có thể cấu hình chia sẻ PID namespace giữa các container trong Pod bằng `shareProcessNamespace: true`, hoặc dùng `hostPID: true`. User namespace/time namespace không mặc định được cấu hình ở mọi hệ thống.

### 2.1. ID namespace và ý nghĩa đúng

Trên Linux, `/proc/<pid>/ns/<type>` thường là symlink có nội dung dạng:

~~~text
pid:[4026532768]
mnt:[4026532764]
net:[4026532801]
~~~

Con số trong ngoặc vuông nhận diện đối tượng namespace kernel trong thời điểm quan sát. Khi hai đường liên kết cùng loại trỏ tới cùng namespace inode/định danh, hai tiến trình đang cùng namespace loại đó tại thời điểm xem. Khi khác nhau, chúng ở những namespace khác. **Không được suy luận** từ số lớn/nhỏ về mức độ an toàn, số lượng container hay thứ tự tạo namespace; ID có thể được tái sử dụng sau khi đối tượng bị hủy.

Không có một **namespace tổng thể**: process có thể dùng chung `net` với host nhưng có `pid` và `mnt` khác; hoặc các container cùng Pod có chung `net` nhưng có `mnt` riêng.

### 2.2. PID namespace và PID 1

Trong PID namespace riêng, tiến trình đầu tiên thường mang PID 1 *theo góc nhìn bên trong*; trên host Linux nó có một PID khác. Process có thể hiển thị `NSpid` trong `/proc/<pid>/status` nếu các điều kiện procfs và quan hệ namespace cho phép; dãy giá trị phản ánh các PID trên chuỗi namespace theo góc nhìn của procfs được mount.

PID 1 trong container có trách nhiệm liên quan đến xử lý signal và thu gom tiến trình con. Một ứng dụng không xử lý SIGTERM hoặc không reap zombie có thể gây vấn đề vận hành. Cấu hình init nhỏ hoặc thiết kế process/signal đúng cách có thể khắc phục, nhưng **PID 1 không tạo ra quyền root host**.

### 2.3. Mount, user và time namespace cần được xét theo ngữ cảnh

- **Mount namespace** tách góc nhìn mount; bind mount, persistent volume, secret volume hoặc hostPath vẫn có thể tạo cầu nối tới tài nguyên ngoài rootfs.
- **User namespace** ánh xạ UID/GID từ namespace bên trong sang các ID khác bên ngoài. Khi được cấu hình đúng, nó giúp giảm tác động của quyền root trong container lên host; tuy nhiên một số workload/volume/runtime yêu cầu kiểm tra tương thích và quyền thực tế.
- **Time namespace** có thể thay đổi offset của một số đồng hồ trong namespace; không đồng nghĩa container có thể che giấu mọi mốc thời gian với host, cũng không thay thế đồng bộ thời gian log khi điều tra.

## 3. Cách Linux biểu diễn namespace của tiến trình

Thông tin quan trọng thường ở **procfs**, nhất là những đường:

| Đường dẫn | Nội dung quan sát | Chú ý |
| --- | --- | --- |
| `/proc/self/ns/` | Các namespace của tiến trình đang gọi | `self` trỏ tới process thực hiện lệnh; khi gọi qua tiện ích con, PID có thể khác shell |
| `/proc/1/ns/` | Namespace của PID 1 theo góc nhìn hiện tại | Có thể không phải process của ứng dụng bạn đang nghĩ đến trong Pod/host PID mode |
| `/proc/<pid>/ns/` | Namespace của PID cụ thể | Bị giới hạn bởi quyền truy cập và vòng đời process |
| `/proc/self/status` | `NSpid`, UID/GID, `CapEff`, `NoNewPrivs`, `Seccomp`... | Là một phần bức tranh, không thay thế policy thực tế |
| `/proc/self/uid_map` và `gid_map` | Ánh xạ ID trong user namespace | Mapping khác nhau giữa Docker rootless, rootful hoặc Kubernetes |
| `/proc/self/mountinfo` | Các mount đang hiện diện, ID, mount point, propagation | Có thể tiết lộ đường dẫn nội bộ; không tự chứng minh cô lập dữ liệu |
| `/proc/self/cgroup` | Nhóm cgroup tương ứng theo các hierarchy | Đường hiển thị phụ thuộc cgroup namespace và v1/v2 |
| `/proc/self/ns/pid_for_children` | PID namespace cho các tiến trình con mới | Có thể khác `pid` sau thao tác `unshare` trong tình huống đặc biệt |

Ví dụ đọc namespace của shell hiện tại trong Linux container có `readlink`:

~~~sh
for name in mnt pid net uts ipc user cgroup time; do
  if [ -e "/proc/self/ns/$name" ]; then
    printf '%-7s ' "$name"
    readlink "/proc/self/ns/$name"
  else
    printf '%-7s %s\n' "$name" "không hiển thị/hỗ trợ"
  fi
done
~~~

Một số image cực tối giản không có `sh` hoặc `readlink`; khi đó dùng image lab có sẵn công cụ đọc, hoặc dữ liệu từ node/runtime được phép xem. Lệnh trên chỉ quan sát góc nhìn process và **không yêu cầu vào host namespace**.

### 3.1. Kiểm tra quyền và thuộc tính process

~~~sh
# Chọn những trường thường hữu ích để đánh giá process.
grep -E '^(Name|Pid|PPid|NSpid|Uid|Gid|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):' /proc/self/status

# UID/GID mapping khi /proc cung cấp.
cat /proc/self/uid_map
cat /proc/self/gid_map

# Các mount từ góc nhìn tiến trình.
head -n 15 /proc/self/mountinfo
~~~

**Diễn giải cẩn trọng:**

- `CapEff` là bitmask những Linux capabilities hiệu lực; cần giải mã và đối chiếu theo kernel/capability definitions mới kết luận quyền nào có mặt. Không xem “process không phải UID 0” là bằng chứng đã loại mọi đặc quyền.
- `NoNewPrivs: 1` cho biết kernel đặt cờ `no_new_privs`, giúp ngăn một số con đường tăng quyền qua `execve`; nó không xóa quyền đã có.
- `Seccomp: 2` thường biểu thị filter mode; **không biết filter cho phép/chặn syscall nào chỉ từ số 2**. Phải kiểm tra policy/profile và cách runtime áp dụng.
- `NSpid` khác biệt chưa tự chứng minh host/PID isolation hoàn hảo, nhất là khi procfs mount khác hoặc Pod dùng host PID.

### 3.2. Phân biệt việc so sánh namespace với việc “vào” namespace

**So sánh:** đọc symlink `/proc/<pid>/ns/*` là thao tác quan sát, nếu kernel cho phép. **Tham gia:** công cụ `nsenter` và syscall `setns()` dùng để đưa tiến trình vào namespace có sẵn, thường cần đặc quyền phù hợp và có thể mở rộng khả năng truy cập. Bài này tập trung **so sánh metadata**; không cần chạy `nsenter` lên namespace host hoặc sửa cấu hình kernel.

## 4. Cgroups: cây phân bổ tài nguyên và khác biệt v1/v2

Linux cgroups quản lý tập các tiến trình/tác vụ trong những hierarchy. Cgroups có thể **theo dõi việc tiêu thụ** và, khi controller được bật/cấu hình, **giới hạn hoặc phân bổ** một số tài nguyên. Kernel/hệ thống init, Docker/containerd/CRI, kubelet và các công cụ quản trị có thể phối hợp thiết lập chúng.

### 4.1. Cgroup v1 và cgroup v2

| Đặc điểm | **Cgroup v1** | **Cgroup v2** |
| --- | --- | --- |
| Tổ chức | Các controller có thể thuộc nhiều hierarchy riêng | Một hierarchy thống nhất |
| `/proc/self/cgroup` | Thường nhiều dòng: `id:cpu,cpuacct:/...`, `id:memory:/...` | Thường có dòng `0::/...` |
| Vị trí file | Có thể là `/sys/fs/cgroup/memory/...`, `cpu/...`, `pids/...` | Thường dưới một tree `/sys/fs/cgroup` với file `memory.max`, `cpu.max`, `pids.max`... |
| CPU quota | `cpu.cfs_quota_us`, `cpu.cfs_period_us` | `cpu.max` |
| Memory limit | `memory.limit_in_bytes` | `memory.max` |
| PIDs | `pids.max` | `pids.max` |
| Quản trị controller | Phân tán theo hierarchy | Delegation và `cgroup.subtree_control` có quy tắc riêng |

Một host có thể dùng v2 thống nhất, v1 hoặc cấu hình phức tạp hơn; không mặc định tất cả môi trường giống nhau. Ví dụ phát hiện phiên bản từ **góc nhìn container**:

~~~sh
cat /proc/self/cgroup
if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
  echo "Dấu hiệu hệ phân cấp cgroup v2"
  cat /sys/fs/cgroup/cgroup.controllers
else
  echo "Không thấy file cgroup.controllers tại vị trí thường dùng của v2"
  echo "Kiểm tra /proc/self/mountinfo và cấu hình host trước khi kết luận."
fi
~~~

**Điểm dễ nhầm:** `cgroup.controllers` liệt kê controller khả dụng ở cấp hiện tại, trong khi `cgroup.subtree_control` liên quan controller được kích hoạt để phân phối cho các cấp con. Sự hiện diện của tên controller **không tự chứng minh giới hạn đã được cấu hình**. Trên một số container, đường cgroup được trình bày tương đối với cgroup namespace, có thể là `/`, dù từ phía host process thuộc đường dài hơn.

### 4.2. Giới hạn (limit), mức tiêu thụ (usage) và sự kiện (events)

Để kết luận một container được giới hạn tài nguyên, cần phân biệt ba nhóm:

1. **Giới hạn:** ví dụ `memory.max` cho biết trần bộ nhớ trong cgroup v2; `max` nghĩa không đặt trần trực tiếp ở **cgroup đang đọc**.
2. **Mức dùng:** ví dụ `memory.current` là lượng bộ nhớ được cgroup hiện tại ghi nhận; `cpu.stat` thống kê CPU; `pids.current` đếm tác vụ đang hiện diện.
3. **Sự kiện / áp lực:** ví dụ `memory.events` và `cpu.stat` có thể ghi nhận `oom`, `oom_kill` hoặc `nr_throttled`; diễn giải theo phạm vi kế toán và thời điểm đo.

**Quan trọng:** một cgroup con có thể bị ảnh hưởng bởi giới hạn của **cgroup cha**. Khi `memory.max` trong container hiển thị `max`, không chắc workload vô hạn bộ nhớ vì cha, node hoặc chính sách khác có thể hạn chế. Ngược lại, có giới hạn memory không bảo đảm ứng dụng luôn phản ứng tốt khi cạn bộ nhớ.

### 4.3. Cgroup namespace không tương đương một cgroup mới

**Cgroup namespace** thay đổi góc nhìn về đường cgroup trong `/proc/<pid>/cgroup` và một số tương tác liên quan. **Nó không phải cơ chế tự cấp CPU/memory limit**; mức giới hạn cần được xác định từ controller của cgroup đang áp dụng và các cgroup tổ tiên. Hai container có cgroup namespace khác nhau vẫn có thể bị giới hạn bởi cùng một node cha và chia sẻ tài nguyên hạ tầng.

Sự khác biệt có ý nghĩa thực tế:

- Namespace có thể che đường cgroup đầy đủ của host, còn việc **giới hạn và thống kê** do cgroup controller thực hiện.
- Một Pod có thể có cgroup ở cấp Pod và cgroup ở cấp container. Tùy cgroup driver/systemd và runtime, hierarchy được bố trí khác nhau.
- `cgroup.procs` liệt kê PID thuộc cgroup theo quy tắc kernel, nhưng **PID nhìn thấy có thể khác** khi đọc từ các PID namespace/procfs khác nhau. Không suy ra sai lệch bảo mật chỉ từ sự khác nhau về PID.

## 5. Các tệp cgroup v2 cần biết khi quan sát

| Tệp | Loại thông tin | Cách đọc cho đúng |
| --- | --- | --- |
| `cgroup.controllers` | Các controller được cung cấp ở cấp đang xem | Danh sách khả dụng không đồng nghĩa đã hạn chế tài nguyên |
| `cgroup.subtree_control` | Controller được bật cho cgroups con | Không phải danh sách mọi controller của riêng process |
| `cgroup.procs` | PIDs của các process được liệt kê theo semantics kernel | So sánh phải xét PID namespace và phân cấp |
| `cpu.max` | Quota và period, hoặc `max <period>` | `quota / period` tương đương phần CPU time được cấp trong một chu kỳ |
| `cpu.stat` | Thống kê CPU; gồm các trường như `usage_usec`, `nr_throttled` nếu được hỗ trợ/áp dụng | Chỉ số tích lũy, cần đo theo thời gian để phân tích xu hướng |
| `cpu.weight` | Trọng số chia CPU tương đối | Không phải một giới hạn cứng giống `cpu.max` |
| `memory.current` | Bộ nhớ đang được hạch toán cho cgroup | Bao gồm nhiều loại sử dụng bộ nhớ, không đồng nhất với RSS của một process |
| `memory.max` | Hard limit của memory ở cgroup hiện tại | `max` nghĩa chưa có hard limit trực tiếp ở cấp đó |
| `memory.high` | Ngưỡng memory có thể gây reclaim/throttling | Không giống hard limit và không mặc định tiêu diệt process khi chạm ngưỡng |
| `memory.events` | Các bộ đếm sự kiện memory | Phân biệt local/hierarchical theo file/phiên bản; xem biến đổi theo thời gian |
| `pids.current` | Số tác vụ được controller PIDs hạch toán | Bao gồm threads; không nên coi bằng số process từ `ps` |
| `pids.max` | Giới hạn số tác vụ có thể tạo | `max` là không giới hạn trực tiếp ở cấp đó |
| `io.stat` / `io.max` | Thống kê/hạn chế I/O khi controller/thiết bị hỗ trợ | Hành vi phụ thuộc storage stack và controller |

### 5.1. Ví dụ diễn giải `cpu.max`

Giả sử file có nội dung:

~~~text
50000 100000
~~~

Nghĩa là cgroup được cấp tối đa **50.000 micro giây CPU time trên mỗi kỳ 100.000 micro giây** theo chính sách quota. Tỷ lệ là 0,5 CPU tính theo quota trong một chu kỳ, **không phải một core riêng** hay bảo đảm latency cố định. Khi nhiều tác vụ chạy, quota tính tổng mức dùng CPU của cgroup và có thể dẫn đến throttling.

Nếu nội dung là:

~~~text
max 100000
~~~

Không có hard quota CPU trực tiếp qua `cpu.max` ở cấp đó, nhưng workload vẫn có thể chịu cạnh tranh CPU, `cpu.weight`, giới hạn cha hoặc hạn chế khác.

### 5.2. Ví dụ diễn giải `memory.max` và `memory.events`

Giả sử:

~~~text
# memory.max
268435456
~~~

Đây là **268.435.456 byte = 256 MiB** ở cgroup đang đọc. Không nên suy ra lúc này ứng dụng đang dùng 256 MiB; xem `memory.current` để đo việc sử dụng. Khi vượt giới hạn, kernel có thể reclaim và/hoặc có sự kiện OOM tùy tình huống. Số `oom_kill` tăng cho thấy có sự kiện giết tác vụ do OOM trong phạm vi thống kê tương ứng, nhưng cần đối chiếu log kernel/kubelet, Pod status và thời điểm để kết luận nguyên nhân thực sự của một lần restart.

### 5.3. Ví dụ diễn giải `pids.max`

`pids.max: 64` giới hạn **số tác vụ (tasks), gồm cả threads** theo controller PIDs. Một ứng dụng có 8 process mỗi process nhiều threads có thể đạt giới hạn trước khi nhìn thấy 64 process qua `ps`. Khi chạm giới hạn, tạo process/thread mới có thể thất bại; điều này giảm rủi ro tiêu thụ quá nhiều tasks nhưng có thể làm ứng dụng hỏng nếu giá trị thấp hơn nhu cầu bình thường.

## 6. Bài thực hành A: quan sát từ bên trong một container Docker

### 6.1. Môi trường và giới hạn an toàn

Bài lab sử dụng một container BusyBox thử nghiệm, tắt network, không thêm Linux capabilities, giới hạn CPU/memory/PIDs và chỉ đọc thông tin trong `/proc`, `/sys/fs/cgroup`. Chạy trên **máy lab/VM Linux** đã cài Docker hoặc Docker Desktop được cấp quyền. Trong môi trường dùng Docker Desktop trên Windows/macOS, kernel và cgroups thuộc **Linux VM của Docker**, không trực tiếp thuộc kernel Windows/macOS.

Các lệnh dưới đây **chưa được chạy trong nội dung bài**; đầu ra minh họa chỉ để học cách diễn giải. `busybox:1.36` là tên phiên bản phục vụ lab: cần xác minh/pin digest từ nguồn tin cậy khi sử dụng trong quy trình thật. Không chạy bài lab trên node production hoặc với `--privileged`.

Tạo container chuyên dụng:

~~~sh
docker run --detach --rm \
  --name iso-observe-lab \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --cpus 0.5 \
  --memory 256m \
  --pids-limit 64 \
  busybox:1.36 \
  sleep 1800
~~~

Ý nghĩa các tùy chọn:

| Tùy chọn | Mục đích |
| --- | --- |
| `--name iso-observe-lab` | Tên để tìm đúng container lab; tránh đụng container khác |
| `--detach --rm` | Chạy ở nền và yêu cầu tự dọn khi container dừng |
| `--network none` | Tạo môi trường mạng tối giản, không có kết nối mạng thông thường (ngoài loopback) |
| `--read-only` | Rootfs chỉ đọc; các mount procfs/sysfs/cgroup vẫn do runtime thiết lập riêng |
| `--cap-drop ALL` | Bỏ toàn bộ capabilities mặc định của container; không thay thế seccomp/LSM |
| `--security-opt no-new-privileges` | Đặt cờ ngăn một số con đường tăng đặc quyền |
| `--cpus 0.5` | Yêu cầu giới hạn mức CPU theo cơ chế quota mà daemon/runtime hỗ trợ |
| `--memory 256m` | Yêu cầu memory limit 256 MiB theo cú pháp Docker; xác nhận giá trị byte thực tế |
| `--pids-limit 64` | Giới hạn tối đa 64 tác vụ qua PIDs controller khi được hỗ trợ |

Nếu Docker báo thiếu controller hoặc cơ chế giới hạn không được hỗ trợ, cần ghi đúng thông báo vào kết quả lab; **không tự cấp quyền root/privileged cho container** để “làm cho lệnh chạy được”. Không nên tự tạo áp lực memory hay process để cố kích hoạt OOM trên máy dùng chung.

### 6.2. Quan sát các namespace

~~~sh
docker exec iso-observe-lab sh -c '
  echo "PID 1:"
  cat /proc/1/comm
  echo "Namespace cua PID 1:"
  for name in mnt pid net uts ipc user cgroup time; do
    path="/proc/1/ns/$name"
    if [ -e "$path" ]; then
      printf "%-7s " "$name"
      readlink "$path"
    fi
  done
  echo "PID 1 status:"
  grep -E "^(Name|Pid|NSpid|Uid|Gid|NoNewPrivs|Seccomp):" /proc/1/status
'
~~~

**Quan sát mong đợi:** nhiều namespace có ID khác với host/tiến trình của container khác, nhưng không phải tất cả đều bắt buộc khác. `/proc/1/comm` thường cho biết process `sleep` trong lab này; khi dùng runtime khác hoặc init wrapper, kết quả có thể khác. `docker exec` tạo **một process mới** trong môi trường container, nên `/proc/self` của lệnh con là process mới và có thể không có cùng PID/thuộc tính với `/proc/1`. Để đánh giá process chính, đọc `/proc/1`.

Tiếp tục kiểm tra những namespace được chia sẻ:

~~~sh
docker exec iso-observe-lab sh -c '
  echo "Network interfaces (neu BusyBox ho tro):"
  ifconfig -a 2>/dev/null || cat /proc/net/dev
  echo "Hostname:"
  hostname
  echo "Mount namespace:"
  readlink /proc/1/ns/mnt
  echo "Mount records:"
  head -n 8 /proc/1/mountinfo
'
~~~

`ifconfig` có thể không có hoặc không hiển thị đầy đủ trên từng image; fallback `/proc/net/dev` cho biết metadata interface. Lệnh `hostname` cho biết tên máy theo UTS namespace, **không phải bằng chứng đã bật user namespace hoặc giới hạn resource**.

### 6.3. Xác định cgroup version và các chỉ số

~~~sh
docker exec iso-observe-lab sh -c '
  echo "Cgroup membership:"
  cat /proc/1/cgroup
  echo "Cgroup filesystem:"
  if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
    echo "Unified cgroup v2:"
    for file in cpu.max cpu.stat memory.max memory.current \
                memory.events pids.max pids.current; do
      path="/sys/fs/cgroup/$file"
      if [ -r "$path" ]; then
        echo "===== $file"
        cat "$path"
      fi
    done
  else
    echo "Chua xac nhan v2; kiem tra hierarchy v1/mountinfo."
    cat /proc/1/cgroup
    head -n 30 /proc/1/mountinfo
  fi
'
~~~

**Trong cgroup v2**, nếu container được đặt ở gốc của cgroup namespace và mount cgroupfs hiển thị đúng cgroup của container, thường có thể thấy:

- `cpu.max` gần `50000 100000`, biểu thị hạn ngạch 0,5 CPU theo period, nhưng tùy Docker/runtime/cấu hình nên không yêu cầu giống từng số.
- `memory.max` tương ứng 268435456 byte nếu giới hạn 256 MiB áp dụng trực tiếp tại cgroup đang đọc.
- `pids.max` là 64 nếu controller được bật và hạn mức áp dụng trực tiếp.
- `memory.current` và `pids.current` là **số tại thời điểm đọc**, thay đổi theo thực thi.

Kết quả **không trùng kỳ vọng** là cơ hội quan sát, không nhất thiết là lỗi: container có thể nằm trong hierarchy khác, file giới hạn chỉ được cấp ở cgroup cha, cgroup v1 đang hoạt động, runtime quản lý resource theo cách khác hoặc hệ thống chưa hỗ trợ/không bật controller. Cần đối chiếu Docker inspect và cấu hình host trước khi khẳng định thiếu bảo vệ.

### 6.4. Nếu host dùng cgroup v1

Với v1, thường tìm các nhóm theo controller trong `/sys/fs/cgroup`, ví dụ:

~~~sh
docker exec iso-observe-lab sh -c '
  echo "Process cgroup:"
  cat /proc/1/cgroup
  echo "Possible v1 memory files:"
  if [ -r /sys/fs/cgroup/memory/memory.limit_in_bytes ]; then
    cat /sys/fs/cgroup/memory/memory.limit_in_bytes
  fi
  if [ -r /sys/fs/cgroup/memory/memory.usage_in_bytes ]; then
    cat /sys/fs/cgroup/memory/memory.usage_in_bytes
  fi
  echo "Possible v1 CPU/PIDs files:"
  for f in /sys/fs/cgroup/cpu/cpu.cfs_quota_us \
           /sys/fs/cgroup/cpu/cpu.cfs_period_us \
           /sys/fs/cgroup/pids/pids.max; do
    if [ -r "$f" ]; then cat "$f"; fi
  done
'
~~~

Đây chỉ là **vị trí phổ biến**, không được bảo đảm cho mọi distro/runtime. Cgroup v1 có thể hiển thị các mount/controller khác hoặc cấp giới hạn trên một cây con; đọc `mountinfo` và membership trong `/proc/1/cgroup` để xác định đúng đường. Giá trị quota `-1` trong một số file v1 biểu thị không giới hạn trực tiếp. Memory limit v1 có thể hiển thị giá trị rất lớn đại diện cho không có giới hạn được đặt, tùy hệ thống.

### 6.5. Quan sát Docker daemon: yêu cầu cấu hình và mức sử dụng

Trên terminal đã được phép dùng Docker, thực hiện:

~~~sh
# Giới hạn do Docker nhận trong HostConfig.
docker inspect iso-observe-lab \
  --format 'Pid={{.State.Pid}} Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}'

# Một lần lấy thống kê, tránh stream liên tục.
docker stats --no-stream iso-observe-lab

# Các tiến trình được Docker nhìn thấy trong container.
docker top iso-observe-lab
~~~

**Điều cần phân biệt:** `docker inspect` mô tả cấu hình daemon và trạng thái container, `docker stats` là thống kê được daemon tổng hợp, còn file cgroup biểu thị góc nhìn kernel tại một hierarchy. Cách tính “memory usage” được Docker hiển thị có thể khác `memory.current`/memory usage file vì cách trừ cache hoặc tính toán của phiên bản engine. Không tự coi chúng là số phải bằng nhau.

Kết thúc lab bằng lệnh chỉ nhằm vào container do bài học tạo:

~~~sh
docker rm -f iso-observe-lab
~~~

Chỉ chạy lệnh dọn này nếu container vẫn là **container lab của chính bạn**; khi container đã dừng và `--rm` có hiệu lực, nó có thể đã tự biến mất. Lệnh không đụng tới image, volume hay container khác.

## 7. Bài thực hành B: đối chiếu từ host Linux và container

Để hiểu PID namespace, một trong những so sánh giá trị nhất là **PID của tiến trình chính trong host Linux** và **PID nhìn từ container**. Bài này dành cho một **host Linux/VM có Docker daemon mà người học được phép quan sát**. Với Docker Desktop, shell Windows/macOS không nhìn trực tiếp thấy PID bên trong Linux VM; không dùng `/proc` của hệ điều hành native để suy luận kết quả.

Khởi tạo lại container chuyên dụng tương tự bài trước nếu đã dọn:

~~~sh
docker run --detach --rm --name iso-observe-lab \
  --network none --cap-drop ALL --read-only \
  --cpus 0.5 --memory 256m --pids-limit 64 \
  busybox:1.36 sleep 1800
~~~

Trên Linux host:

~~~sh
# PID của init process thuộc container trong PID namespace của host.
host_pid=$(docker inspect -f '{{.State.Pid}}' iso-observe-lab)
printf 'PID tren host: %s\n' "$host_pid"

# Namespace IDs mà host thấy cho tiến trình đó (cần quyền đọc /proc).
readlink "/proc/$host_pid/ns/pid"
readlink "/proc/$host_pid/ns/mnt"
readlink "/proc/$host_pid/ns/net"

# Thông tin PID ở host, không cần đi vào namespace của container.
grep -E '^(Name|Pid|NSpid):' "/proc/$host_pid/status"

# Namespace ID của shell host để đối chiếu, không in dữ liệu bí mật.
readlink /proc/self/ns/pid
readlink /proc/self/ns/mnt
readlink /proc/self/ns/net
~~~

Trong container, chỉ đọc:

~~~sh
docker exec iso-observe-lab sh -c '
  echo "PID cua process chinh trong container:"
  grep -E "^(Name|Pid|NSpid):" /proc/1/status
  echo "Namespace IDs cua process chinh:"
  readlink /proc/1/ns/pid
  readlink /proc/1/ns/mnt
  readlink /proc/1/ns/net
'
~~~

**Cách diễn giải:**

1. Số PID host thường khác PID 1 mà container nhìn thấy; hai số có thể chỉ **cùng một tiến trình** trong hai PID namespace.
2. Khi so sánh cùng đối tượng namespace từ hai góc nhìn và quyền cho phép, `/proc/<host_pid>/ns/pid` ở host và `/proc/1/ns/pid` bên container thường có **cùng namespace inode**. So sánh PID khác nhau là bình thường.
3. Host shell sẽ thường ở namespace PID/mount/net khác với process container nếu Docker sử dụng các namespace riêng. Tuy nhiên cấu hình host sharing, rootless/user namespace và plugin/runtime có thể thay đổi kết quả.
4. Không suy ra khả năng đọc dữ liệu host chỉ từ việc có PID namespace riêng. Cần xem mounts, host sockets, quyền và các đường truy cập khác.

**Điểm kiểm tra quan trọng:** các lệnh trên dùng `host_pid` lấy từ container chuyên dụng đã tạo. Nếu container dừng, PID có thể không còn đại diện cho cùng process. Xác minh trạng thái container trước khi dùng PID và không lấy PID của container khác. Nếu thiếu quyền đọc `/proc/<pid>`, ghi nhận giới hạn quyền thay vì thay đổi cấu hình host hoặc cấp quyền rộng.

Sau quan sát, dọn đúng container lab:

~~~sh
docker rm -f iso-observe-lab
~~~

## 8. Kubernetes: Pod namespace và cgroups được tổ chức như thế nào?

Trong Kubernetes, cần phân biệt **Pod** (đơn vị lập lịch và nhóm container) và **container** (tiến trình/runtimes). Không thể nhìn vào một Pod và mặc định mọi namespace đều được chia sẻ giống nhau.

| Không gian / tài nguyên | Hành vi thường gặp | Điều có thể thay đổi |
| --- | --- | --- |
| **Network namespace** | Các container trong một Pod thường dùng chung network namespace, IP, không gian port và localhost | `hostNetwork: true` dùng mạng host; plugin mạng và Pod sandbox ảnh hưởng chi tiết |
| **UTS/hostname** | Các container trong Pod thường quan sát hostname theo cấu hình Pod | Cấu hình Pod, runtime và chế độ chia sẻ với host |
| **PID namespace** | Mặc định các container không nhất thiết nhìn thấy tiến trình của nhau | `shareProcessNamespace: true` trong Pod; `hostPID: true` chia sẻ PID với node |
| **IPC namespace** | Các container trong Pod có thể được thiết lập chia sẻ IPC tùy runtime/Pod | `hostIPC: true` mở chia sẻ với node |
| **Mount namespace** | Mỗi container thường được thiết lập mount tree riêng | Volume được mount chung; mount propagation/hostPath và cấu hình runtime |
| **User namespace** | Không nên mặc định luôn tách khỏi host | Hỗ trợ/tính năng/khai báo `hostUsers` và node/runtime |
| **Cgroup** | Có thể có cgroup cấp Pod và các nhóm con theo container | Cgroup driver, QoS, node config, cgroup v1/v2 |

### 8.1. Requests khác limits

Kubernetes phân biệt **resource requests** và **resource limits**:

- `requests.cpu` / `requests.memory` là thông tin phục vụ lập lịch và quản lý tài nguyên, giúp scheduler quyết định Pod có phù hợp dung lượng node không; chúng không tự tạo hard quota ở đúng giá trị request.
- `limits.cpu` thường được runtime/kubelet chuyển thành CPU quota ở cgroups (tùy cấu hình CPU manager, runtime/kubelet và chính sách kernel); nếu workload đạt quota, CPU có thể bị throttling.
- `limits.memory` tạo ràng buộc bộ nhớ ở runtime/kernel theo cơ chế cgroup; nếu workload gây áp lực và không thể thu hồi bộ nhớ, có thể phát sinh OOM kill.
- **Thiếu limits** không chắc nghĩa là không có bất kỳ ràng buộc nào: LimitRange có thể áp mặc định, cgroup cha/node giới hạn hoặc kubelet có chính sách khác.
- **PIDs limit** do cơ chế kubelet/node/cgroup và chính sách tương ứng quyết định; không thể mặc định suy từ `resources.requests/limits` của CPU/memory.

Mẫu Deployment rút gọn phục vụ phân tích, chưa bao gồm Service/Ingress và các yêu cầu production:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      automountServiceAccountToken: false
      shareProcessNamespace: false
      hostNetwork: false
      hostPID: false
      containers:
        - name: app
          image: registry.example.test/training/orders-api:v1
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
~~~

**Phân tích:**

1. Cấu hình CPU limit 500m tương ứng mục tiêu hạn ngạch xấp xỉ 0,5 CPU; để biết kernel đang thực thi thế nào phải xem cgroup runtime và node config.
2. Memory limit 256 MiB không có nghĩa workload dùng sẵn 256 MiB hay không có khả năng OOM.
3. `shareProcessNamespace: false` chỉ nói về việc chia sẻ PID giữa các container trong Pod; không chứng minh kernel, volume, network hay secret tách biệt.
4. `hostNetwork: false` không đồng nghĩa egress bị chặn; cần NetworkPolicy/CNI nếu muốn giới hạn đường kết nối.
5. Chạy non-root, drop capabilities và seccomp là những kiểm soát **bổ sung** cho namespace/cgroups. Các trường security context không tự chứng minh image đáng tin cậy.
6. Image reference minh họa thuộc miền giả lập; muốn chạy lab thật phải thay bằng image được phép sử dụng và kiểm chứng nguồn gốc.

### 8.2. Quan sát Pod spec mà không xuất giá trị Secret

Trong namespace `lab` đã được cấp quyền:

~~~sh
# Xem danh sách Pod, node và địa chỉ IP trong phạm vi lab.
kubectl -n lab get pods -o wide

# Chỉ xem tên Pod và container image, không in env/Secret data.
kubectl -n lab get pods \
  -o custom-columns='POD:.metadata.name,IMAGES:.spec.containers[*].image'

# Xem những cờ ảnh hưởng việc chia sẻ namespace của một Pod.
kubectl -n lab get pod orders-api-example \
  -o jsonpath='{.spec.hostPID}{"\n"}{.spec.hostIPC}{"\n"}{.spec.hostNetwork}{"\n"}{.spec.shareProcessNamespace}{"\n"}'

# Quan sát requests/limits của container app.
kubectl -n lab get pod orders-api-example \
  -o jsonpath='{.spec.containers[?(@.name=="app")].resources}{"\n"}'
~~~

Tên `orders-api-example` là placeholder; trong Deployment mẫu, Pod thực tế có tên sinh tự động từ ReplicaSet. Cần chọn **tên Pod đang tồn tại** từ lệnh liệt kê trước khi dùng JSONPath. Trường chưa được khai báo có thể in rỗng; cần diễn giải theo default của Kubernetes, admission mutation và trạng thái đã triển khai. Chỉ quan sát cấu hình khai báo chưa chứng minh kernel đang thực thi limits tương ứng.

Đối với một Pod có shell/công cụ đọc và người học có quyền `pods/exec`:

~~~sh
# Đọc thông tin namespace và cgroup từ góc nhìn Pod/container lab.
kubectl -n lab exec POD_THUC_TE -c app -- \
  cat /proc/1/cgroup

kubectl -n lab exec POD_THUC_TE -c app -- \
  readlink /proc/1/ns/pid

kubectl -n lab exec POD_THUC_TE -c app -- \
  cat /sys/fs/cgroup/cpu.max
~~~

Lệnh cuối chỉ phù hợp khi container nhìn thấy file cgroup v2 ở đường tương ứng; với cgroup v1 hoặc mount layout khác cần chọn đúng file. Container tối giản hoặc distroless có thể **không có `cat`/`readlink`**. Khi không có công cụ/không được phép exec, dùng telemetry từ kubelet/CRI/monitoring hoặc môi trường lab riêng; không tự ý thêm debug container vào production.

### 8.3. So sánh với metrics và giới hạn ở cluster

~~~sh
# Nếu metrics-server và quyền cho phép, xem mức dùng tức thời.
kubectl -n lab top pod

# Xem metadata Pod, trạng thái và lý do container chấm dứt khi có sự cố.
kubectl -n lab get pod POD_THUC_TE \
  -o jsonpath='{.status.phase}{"\n"}{range .status.containerStatuses[*]}{.name}{" restart="}{.restartCount}{" reason="}{.lastState.terminated.reason}{"\n"}{end}'
~~~

`kubectl top` thường lấy số liệu thông qua metrics pipeline, có độ trễ và cách tổng hợp riêng; **không bắt buộc khớp tức thời** với file cgroup mà ta đọc ở thời điểm khác. Nếu thấy `OOMKilled`, cần xác định process/container nào, thời điểm nào, limit nào, sự kiện node có liên quan và bộ nhớ cha hay eviction; không kết luận mọi restart đều do vượt `memory.max`.

## 9. Đọc kết quả quan sát theo góc nhìn bảo mật

Một bản dump namespace/cgroup chỉ thực sự hữu ích khi liên kết với **tài sản, quyền, ranh giới tin cậy, cách triển khai và tác động khi bị khai thác**. Từ hai nhóm cơ chế, người làm DevSecOps nên đặt bốn câu hỏi:

1. **Cái gì đang được chia sẻ?** Host network/PID/IPC, volume, kernel, socket, image, node identity, cgroup cha?
2. **Ai có thể tác động?** Ứng dụng, CI, người có quyền `pods/exec`, người sửa Pod spec, kubelet, daemon hoặc controller?
3. **Giới hạn có được áp dụng thật không?** CPU/memory/PIDs tại đúng cgroup, khả năng thực thi chính sách seccomp/capability và cgroup cha, giới hạn mạng ở CNI?
4. **Ảnh hưởng nếu điều kiện xấu xảy ra?** Rò rỉ dữ liệu, lan sang Pod/node, quá tải node, mất khả dụng hay mất dấu vết điều tra?

### 9.1. Các dấu hiệu cần kiểm tra thêm

| Quan sát | Có thể gợi ý điều gì? | Điều chưa thể kết luận chỉ từ quan sát |
| --- | --- | --- |
| `/proc/1/ns/net` trùng namespace network của host | Có khả năng workload dùng mạng host hoặc cấu hình tương đương | Không tự chứng minh dịch vụ public, thiếu firewall hay có lỗ hổng |
| Namespace PID của container trùng host | Có thể đang dùng host PID; tăng phạm vi process có thể quan sát | Không tự cho quyền signal/đọc memory mọi process; còn UID/capability/LSM |
| Container có mount namespace riêng | Có cây mount theo góc nhìn của container | Không bảo đảm volume, hostPath, secret hay socket tách biệt |
| `/proc/1/uid_map` cho thấy ánh xạ khác host | Có user namespace mapping | Không đủ khẳng định mọi bind mount/thiết bị được bảo vệ |
| `memory.max` là `max` | Không có hard limit trực tiếp ở cgroup đang đọc | Không chứng minh node không giới hạn hoặc workload có thể dùng vô hạn |
| `pids.max` lớn hoặc `max` | Một dạng ràng buộc tạo tasks có thể yếu ở cấp hiện tại | Không chứng minh process có quyền thực thi code từ bên ngoài |
| `cpu.stat` có `nr_throttled` tăng | CPU quota có thể gây throttling | Không tự chứng minh tấn công DoS; có thể là tải hợp lệ |
| `memory.events` tăng `oom_kill` | Có sự kiện OOM kill trong phạm vi số liệu | Không chứng minh root cause nếu thiếu timeline và dữ liệu process |
| `Seccomp: 2` trong `/proc/1/status` | Process đang ở seccomp filter mode | Không chứng minh filter đầy đủ hoặc thích hợp cho workload |
| Docker `--network none` | Network namespace bị hạn chế các interface/kết nối thông thường | Không thay thế phân tích filesystem, IPC, host mount và quyền kernel |

### 9.2. Cần đối chiếu những nguồn bằng chứng nào?

Các nguồn bằng chứng cần đặt cạnh nhau thay vì xem một nguồn là “chân lý duy nhất”:

| Nguồn | Cho biết | Giới hạn |
| --- | --- | --- |
| Docker CLI/`inspect` | Cấu hình engine nhận khi tạo container | Có thể khác trạng thái kernel nếu feature không hỗ trợ hoặc cấu hình ngoài engine thay đổi |
| `/proc/<pid>/ns` và `status` | Namespace/thuộc tính của process tại thời điểm quan sát | Process có thể thoát, đổi trạng thái; quyền đọc và procfs mount ảnh hưởng |
| `/sys/fs/cgroup` | Giới hạn/counters tại hierarchy đang nhìn thấy | Parent cgroup, namespace view và controller support có thể thay đổi diễn giải |
| Pod/Deployment spec | Ý định cấu hình và trạng thái đã được admission chấp nhận | Không thay thế xác minh runtime và node |
| `kubectl top` / monitoring | Số liệu đã được tổng hợp, hữu ích cho xu hướng | Có sampling delay, cách tính/độ phân giải khác file kernel |
| Kubernetes audit, Events và container status | Ai thay đổi/triển khai, tình trạng lifecycle/OOM | Không tự cung cấp tất cả syscall hoặc chi tiết kernel |
| Node/runtime telemetry | Sự kiện process, file, network, mount, cgroup | Phụ thuộc khả năng thu thập, mức quyền agent và chính sách retention |

Ví dụ câu báo cáo tốt:

> “Pod `payments-api` trên node `worker-lab-02` đã được cấu hình memory limit 256 MiB; giá trị `memory.max` trong cgroup v2 mà process PID 1 nhìn thấy là 268435456 byte ở thời điểm khảo sát. `memory.current` là 82 MiB (giá trị giả lập). Không quan sát sự kiện `oom_kill` mới trong cửa sổ 10 phút đã đo. Cần đánh giá áp lực memory tại cgroup cha và tải cao điểm trước khi kết luận giới hạn đáp ứng nhu cầu.”

Ví dụ câu báo cáo thiếu bằng chứng: “`memory.current` thấp nên container chắc chắn an toàn và sẽ không OOM.” Tài nguyên có thể tăng nhanh sau thời điểm đo.

## 10. Một số tình huống cgroups trong vận hành và ứng phó sự cố

### 10.1. CPU bị giới hạn: cần phân biệt throttling với xâm nhập

Giả sử service API chịu tải và độ trễ tăng. Khi đọc `cpu.stat` trên cgroup v2, số `nr_throttled` đã tăng so với lần trước. Kiểm tra theo các bước:

1. Xác minh `cpu.max` hoặc limit do runtime/kubelet áp dụng; xem giới hạn cha.
2. Đo **chênh lệch** `nr_throttled` và `throttled_usec` trong một khoảng thời gian có mốc rõ ràng, không chỉ xem số tích lũy.
3. Đối chiếu request rate, latency, CPU usage, thread pool, số replica và thay đổi workload.
4. Xem đây là biểu hiện tải hợp lệ, sizing chưa phù hợp, job nền hay hoạt động bất thường.
5. Điều chỉnh requests/limits theo đo đạc thực tế hoặc khắc phục mã ứng dụng nếu cần; thay đổi production theo quy trình phê duyệt.

**Không mặc định** một container bị throttling là đang bị tấn công. Mục đích của cgroup CPU limit là phân chia tài nguyên; một limit quá thấp có thể gây mất khả dụng ngay cả với request hợp lệ.

### 10.2. Memory OOM: giới hạn và mức dùng

Một container có memory limit 256 MiB và `memory.current` thường dao động 150–200 MiB. Sau một đợt traffic tăng, Pod restart. Có thể cần:

- Kiểm tra `lastState.terminated.reason`, `exitCode`, `restartCount`, Kubernetes Events và log trước khi restart.
- Đối chiếu `memory.events` (trong đó có `oom`/`oom_kill` khi khả dụng) và số liệu RAM/working set theo thời điểm.
- Phân biệt OOM do giới hạn container với áp lực memory ở node và **eviction** của kubelet; chúng có nguyên nhân/cách xử lý khác nhau.
- Tìm thay đổi bộ nhớ: leak, buffer không giới hạn, upload lớn, cache, concurrency hoặc cấu hình ngôn ngữ/runtime.
- Bảo đảm số liệu/heap dump không đưa PII hoặc token vào nơi không được phép truy cập.

Không dùng cách tăng vô hạn memory limit như một “biện pháp bảo mật” mặc định: điều đó có thể chuyển rủi ro từ Pod sang node. Cân đối giữa giới hạn tài nguyên, nhu cầu thực tế, giám sát và khả năng phục hồi.

### 10.3. PIDs controller và nguy cơ cạn tác vụ

Một ứng dụng có thể tạo threads/process nhiều hơn dự kiến do cấu hình lỗi hoặc đầu vào xấu. `pids.current` tăng gần `pids.max` là tín hiệu cần điều tra. Giới hạn PIDs có thể giảm phạm vi ảnh hưởng tới node, nhưng nếu đặt quá thấp sẽ làm việc tạo thread hoặc process phục vụ request thất bại.

Quan sát cả **thread count**, runtime behavior và đặc điểm tải; không coi giá trị `pids.max` tương đương giới hạn số process “tính theo dòng lệnh ps”. Không cần thực hiện fork bomb để chứng minh giới hạn hoạt động; sử dụng metadata và thử nghiệm có kiểm soát trong lab tách biệt theo quy định.

### 10.4. Cgroup cha và bề mặt shared-node

Hai Pod có resource limits riêng vẫn cùng chia sẻ phần tài nguyên thuộc node và hierarchy cha. Nếu nhiều workload cùng bị giới hạn/cạnh tranh hoặc node chịu áp lực tổng, triệu chứng có thể xuất hiện đồng thời. Cần ghi **quan hệ Pod → container → cgroup → node** trước khi quy kết sự cố cho một process.

Trong threat modeling, mức ảnh hưởng không chỉ là “Pod của tôi dừng”; sự cố tiêu thụ tài nguyên có thể ảnh hưởng các Pod khác nếu không có quota, priority, placement hay giới hạn node phù hợp. Tương tự, cgroups không ngăn việc dùng quyền mount, credential hoặc API sai mục đích.

## 11. Kết nối quan sát với chính sách bảo mật

### 11.1. Namespace sharing phải có lý do

Các tùy chọn chia sẻ host namespace như `hostPID`, `hostIPC` và `hostNetwork` có thể cần trong một số agent hệ thống, nhưng nên được **kiểm soát và giải thích theo nhiệm vụ**. Với workload ứng dụng thông thường, ưu tiên không sử dụng host namespace, trừ khi có nhu cầu được duyệt.

Những chính sách có thể liên quan:

- **Pod Security Standards / Admission:** hạn chế những thiết lập nguy hiểm theo các mức chính sách, phiên bản cluster và ngoại lệ.
- **RBAC và admission policies bổ sung:** kiểm soát ai được tạo/sửa Pod có quyền host namespace, volume, ServiceAccount hay đặc quyền.
- **NetworkPolicy/CNI:** giới hạn giao tiếp mạng của Pod phù hợp với công việc; network namespace riêng **không tự chặn egress**.
- **Runtime hardening:** `runAsNonRoot`, `allowPrivilegeEscalation: false`, drop Linux capabilities, seccomp và LSM (SELinux/AppArmor) theo runtime/node hỗ trợ.
- **Host hardening:** cập nhật kernel/runtime, giảm quyền của kubelet, runtime socket và node identity; phân tách node pool theo độ tin cậy.

### 11.2. Cgroups giúp giảm tác động của DoS nhưng có giới hạn

Giới hạn CPU/memory/PIDs hữu ích để một workload không tự do tiêu thụ mọi tài nguyên. Chúng **không sửa lỗ hổng ứng dụng** và **không bảo đảm dịch vụ sẵn sàng** nếu đặt limit không phù hợp hoặc node có sự cố. Trong Kubernetes, quota, requests/limits, eviction behavior, priority và autoscaling cần được xem cùng nhau.

Ví dụ, API có CPU limit thấp quá mức có thể bị throttling trong đợt traffic hợp lệ; thậm chí kẻ tấn công gửi request ít tốn network nhưng rất tốn CPU cũng có thể làm service không đáp ứng được. Cgroup hạn chế mức tác động tới node, nhưng còn cần rate limiting, xử lý input an toàn, autoscaling và giám sát.

### 11.3. User namespace, root và giới hạn của kết quả `id`

Chạy `id` bên trong container để thấy `uid=0(root)` **không đủ** kết luận tiến trình có UID 0 trên host. Có thể tồn tại user namespace mapping khác; phải đọc `/proc/<pid>/uid_map` và kiểm tra cấu hình runtime/node. Ngược lại, thấy UID không phải 0 **không chứng minh** process không có capabilities hoặc không được cấp quyền với dữ liệu nhạy cảm.

Một kết luận đáng tin cần kết hợp:

| Kiểm tra | Tại sao |
| --- | --- |
| UID/GID trong container | Danh tính process theo góc nhìn đang quan sát |
| `uid_map` / `gid_map` | Cách danh tính ánh xạ qua user namespace |
| `CapEff`, `NoNewPrivs`, seccomp | Quyền kernel và bộ lọc syscall |
| Mounts, volume, secret | Dữ liệu thực sự có thể đọc/ghi |
| ServiceAccount/RBAC/cloud identity | Quyền truy cập API ngoài container |
| Node/runtime policy | Các cơ chế bảo vệ/ngoại lệ thực thi ở host |

### 11.4. Quan sát và bảo vệ bằng chứng runtime

Trong môi trường production, hệ thống quan sát có thể thu thập:

- **Kubernetes audit/events:** thay đổi Pod spec, quyết định admission, container restart, lý do termination.
- **Resource metrics:** CPU usage/throttling, memory usage/OOM, PIDs, pressure/eviction.
- **Runtime security telemetry:** syscall/file/network/process anomalies, thay đổi mount hoặc truy cập runtime socket; kết quả tùy agent và quyền đọc kernel.
- **Registry/CI provenance:** image nào được deploy, từ nguồn nào, có chênh lệch giữa image đã phê duyệt và runtime hay không.

Chỉ số telemetry có thể chứa namespace/pod name, đường dẫn mount, IP, token nếu log ghi không đúng cách. Tối thiểu hóa dữ liệu, giới hạn người đọc, bảo vệ tính toàn vẹn log và lưu giữ theo yêu cầu pháp lý/chính sách nội bộ. Khi phát hiện bất thường, không chạy lệnh thay đổi namespace/cgroup trên node production để thử nghiệm; cần phối hợp theo quy trình ứng phó.

## 12. Quy trình điều tra một Pod có triệu chứng bất thường

**Tình huống giả lập:** dịch vụ `orders-api` trong namespace `lab` xuất hiện latency cao và vài lần restart. Nhóm nghi ngờ CPU throttling hoặc thiếu memory; đồng thời muốn xác nhận workload có sử dụng host namespace ngoài dự kiến không.

Một quy trình có thứ tự:

1. **Khoanh vùng:** xác định Pod, container, namespace, node và thời gian sự cố; kiểm tra quyền quan sát trước khi truy xuất dữ liệu.
2. **Ghi lại intent:** đọc resource requests/limits, các cờ `hostPID`/`hostIPC`/`hostNetwork`, `shareProcessNamespace`, image digest/reference và security context từ Pod đã triển khai.
3. **Lấy số liệu:** `kubectl top`/monitoring, restart count, container reason, resource events, CPU throttling và memory/PIDs theo khoảng thời gian; giữ rõ mốc giờ.
4. **Đối chiếu process:** dùng namespace IDs hoặc thông tin từ runtime nếu cần chứng minh process nào thuộc Pod; không giả định PID trên host và container bằng nhau.
5. **Xem cgroup hierarchy:** xác định v1/v2, file limit/usage đúng nơi, ảnh hưởng của cgroup cha/node và khả năng controller bị thiếu.
6. **Tìm nguyên nhân:** tải hợp lệ, giới hạn không phù hợp, memory leak, process spike, lỗi cấu hình hay hành vi bất thường; tránh quy kết tấn công khi thiếu bằng chứng.
7. **Xử lý theo quyền:** điều chỉnh resources hoặc sửa ứng dụng trong môi trường kiểm thử rồi triển khai theo change control; chỉ cô lập node/Pod khi cần và có kế hoạch ảnh hưởng.
8. **Xác minh sau thay đổi:** so sánh số liệu thời gian tương ứng, hiệu năng, counters và trạng thái Pod; cập nhật baseline/alert/threat model.

Sơ đồ ra quyết định:

~~~mermaid
flowchart TD
    A["Pod có triệu chứng hoặc cảnh báo"] --> B["Xác định Pod/node và thời điểm"]
    B --> C["Đọc cấu hình namespace, requests/limits"]
    C --> D["Đọc số liệu Pod + cgroup tương ứng"]
    D --> E{"Có bằng chứng giới hạn bị chạm?"}
    E -->|Có| F["Điều tra tải, throttling/OOM/PIDs và cgroup cha"]
    E -->|Chưa rõ| G["Bổ sung telemetry, runtime/node evidence"]
    F --> H["Xác định nguyên nhân và thay đổi có kiểm soát"]
    G --> H
    H --> I["Xác nhận phục hồi + cập nhật kiểm soát"]
~~~

### 12.1. Ví dụ ba kết luận đúng về mức độ chắc chắn

- **Quan sát đã xác minh:** “`/proc/1/ns/net` của process trong container có namespace ID khác shell host Linux tại thời điểm kiểm tra.” Đây là phát biểu về góc nhìn namespace, chưa phải kết luận network policy tốt.
- **Giả thuyết:** “CPU latency có thể liên quan throttling vì bộ đếm `nr_throttled` tăng trong cửa sổ lỗi.” Cần đối chiếu số request, thời gian CPU sử dụng và mối quan hệ cause/effect.
- **Khuyến nghị có điều kiện:** “Nếu container không cần gọi Kubernetes API, cân nhắc tắt auto-mount ServiceAccount token; xác minh ứng dụng không phụ thuộc token trước khi đổi.” Không suy diễn token hiện có đã bị lộ.

### 12.2. Khi nào cần chuyển sang ứng phó sự cố?

Chuyển từ performance investigation sang incident response khi có bằng chứng đáng tin về việc process/Pod thao tác ngoài quyền hoặc ngoài baseline: image không được phê duyệt, host namespace/privileged mode xuất hiện trái quy trình, truy cập host socket hoặc filesystem nhạy cảm, token bị sử dụng lạ, process hoặc network flow bất thường kết hợp cảnh báo khác.

Trong trường hợp nghi host bị xâm phạm, tiếp tục **bảo toàn bằng chứng, xác định phạm vi node và workload lân cận, phối hợp cô lập/khôi phục** theo runbook. Đừng tùy tiện đổi `cgroup.max`, xóa log, kill hàng loạt process hay tháo mount trên node để “thử” trạng thái; những hành động này có thể phá hủy bằng chứng hoặc ảnh hưởng workload khác.

## 13. Mẫu bảng thực hành và tiêu chí ghi bằng chứng

Với một container thử nghiệm, hãy ghi một **bảng kết quả quan sát** như sau. Các số liệu dưới đây **chỉ là ví dụ giả lập** và không đại diện cho môi trường của người học.

| Mục | Nguồn bằng chứng | Giá trị minh họa | Có thể kết luận | Cần xác minh thêm |
| --- | --- | --- | --- | --- |
| PID namespace | `/proc/1/ns/pid` | `pid:[4026532768]` | ID của namespace PID mà process PID 1 đang thuộc tại thời điểm đọc | So sánh host/container đúng PID và đúng thời điểm |
| Network namespace | `/proc/1/ns/net` | `net:[4026532801]` | Process có namespace network được ghi nhận | Có dùng hostNetwork không? NetworkPolicy và egress thế nào? |
| Mount namespace | `/proc/1/ns/mnt` | `mnt:[4026532764]` | Có một góc nhìn về bảng mount | Volume/hostPath nào được gắn và có thể ghi? |
| User mapping | `/proc/1/uid_map` | `0 0 4294967295` | Một dạng mapping UID theo namespace đang xét | Có user namespace tách biệt không, host thực tế dùng mapping nào? |
| Cgroup version | `/proc/1/cgroup` | `0::/` | Dấu hiệu hierarchy v2 và đường được trình bày tương đối | Mountpoint, cgroup namespace, cgroup cha |
| CPU quota | `/sys/fs/cgroup/cpu.max` | `50000 100000` | Hard quota tương đương 0,5 CPU ở cấp đang đọc | CPU usage và throttling theo thời gian |
| Memory limit | `/sys/fs/cgroup/memory.max` | `268435456` | Hard limit 256 MiB ở cấp đang đọc | Memory usage, peak, events, cấp cha |
| PIDs limit | `/sys/fs/cgroup/pids.max` | `64` | Cấp này giới hạn tối đa 64 tasks | Số threads/process và quyền ở hierarchy cha |
| No new privileges | `/proc/1/status` | `NoNewPrivs: 1` | Cờ `no_new_privs` đã được đặt cho process | Capabilities/LSM/seccomp và mount access |
| Kubernetes intent | Pod spec | `limits.cpu: 500m` | Intent khai báo giới hạn CPU | Controller có áp vào cgroup thực tế không? |

**Lưu ý về ví dụ user mapping:** một bản ghi `0 0 4294967295` chỉ thể hiện ánh xạ được báo cáo cho namespace hiện tại; không phải bằng chứng user namespace cách ly UID 0 khỏi host. Trong hệ thống rootless/userns remapping, bộ ba số có thể khác. Cần so sánh đúng namespace bên trong và bên ngoài.

### 13.1. Mẫu phiếu nộp bài

| Nhóm | Câu hỏi cần ghi câu trả lời |
| --- | --- |
| Thông tin cơ bản | Container name/ID rút gọn, image source, người thực hiện, thời điểm, host Linux/VM hay Docker Desktop? |
| Namespaces | ID `pid`, `mnt`, `net`, `uts`, `user`, `cgroup` của PID 1; namespace nào khác so với host/tiến trình tham chiếu? |
| Identity | UID/GID process, `uid_map`, `CapEff`, `NoNewPrivs`, `Seccomp`; điều nào chưa thể suy ra? |
| Cgroup hierarchy | v1 hay v2, đường membership, file đã đọc, có thấy giới hạn ở cgroup cha không? |
| Tài nguyên | CPU quota, memory limit/current, PIDs max/current, counters có thể chứng minh throttling/OOM không? |
| Kubernetes (nếu có) | Pod spec, node, requests/limits, host namespace flags, ServiceAccount, quyền exec/đọc telemetry |
| Rủi ro và giới hạn | Ít nhất 2 nhận định rủi ro có điều kiện; 2 tình huống kết quả dễ bị hiểu nhầm |
| Đề xuất | Ít nhất 2 hành động kiểm chứng hoặc hardening kèm owner và bằng chứng chấp nhận |

**Đầu ra tối thiểu:** một bảng quan sát có **6 namespace** và **3 controller/chỉ số cgroup**, sơ đồ thể hiện container/Pod/node và nguồn dữ liệu, hai nhận định được phân loại “đã quan sát” hoặc “giả thuyết”, một đề xuất giới hạn đặc quyền và một đề xuất resource sizing/monitoring. Nếu môi trường không hỗ trợ cgroup v2 hoặc time namespace, ghi rõ “không khả dụng/không xác minh” cùng bằng chứng; **không giả tạo giá trị** để điền đủ mẫu.

## 14. Các sai lầm thường gặp khi quan sát

| Sai lầm | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| “Có các namespace ID khác nhau nên đã an toàn.” | Namespace tách góc nhìn, không chứng minh quyền API, volume, kernel hay secret phù hợp | Kết hợp security context, mounts, RBAC, policy và runtime evidence |
| “PID của container khác PID host là có hai tiến trình.” | Cùng một process có thể có hai PID theo hai PID namespace | Đối chiếu container init PID và host PID cùng thời điểm |
| “`/proc/self` luôn mô tả process ứng dụng PID 1.” | `self` là process đang thực thi lệnh đọc | Đọc `/proc/1` hoặc PID đã được xác định chính xác |
| “`cpu.max=max` nghĩa là container được chạy vô hạn.” | Có thể chịu giới hạn cha, contention hoặc chính sách khác | Kiểm tra hierarchy, node và metrics |
| “`memory.current` là RSS process chính.” | Đây là usage hạch toán cho cgroup, không phải một process riêng lẻ | Đối chiếu metric và phạm vi kế toán |
| “`pids.max=64` tức tối đa 64 process theo `ps`.” | PIDs controller đếm tasks, bao gồm threads | So sánh thread/process counts và controller counters |
| “`cpu.stat` có `nr_throttled>0` tức đang có DoS.” | Throttling có thể từ tải hợp lệ và giá trị là tích lũy | So sánh delta, workload metrics và timeline |
| “`OOMKilled` luôn có nghĩa container cố vượt giới hạn của chính nó.” | Có nhiều nguồn áp lực memory, cgroup cha/node và cách terminate | Đối chiếu reason, kernel/kubelet Events và hierarchy |
| “User `root` trong container luôn là root trên host.” | User namespace có thể ánh xạ ID | Xem `uid_map`, quyền và cấu hình userns |
| “Cgroup namespace khác thì resource limit cũng khác.” | Namespace chỉ thay góc nhìn, controller quyết định limit | Xác định hierarchy và các file limit |
| “Pod cùng namespace Kubernetes có chung Linux namespaces.” | Kubernetes namespace là phạm vi API; Linux namespace là kernel mechanism | Kiểm tra Pod/node/runtime riêng |
| “Một Pod có network namespace riêng thì không kết nối được ra Internet.” | Network namespace không tự là egress deny | Kiểm tra interface, route, CNI, NetworkPolicy/firewall |
| “`kubectl top` không khớp `memory.current` thì chắc chắn lỗi.” | Metrics có cách tính, thời gian lấy mẫu và phạm vi khác | Ghi thời điểm/định nghĩa số liệu, kiểm tra pipeline |
| “Dùng `nsenter` vào host là cách duy nhất để chứng minh cô lập.” | Dễ làm tăng quyền và tác động môi trường | Dùng read-only `/proc`/runtime/CRI metadata trong lab được phép |

## 15. Câu hỏi ôn tập có giải thích

**1. Namespace và cgroup khác nhau ở điểm cốt lõi nào?**  
Namespace thay đổi *góc nhìn và một số phạm vi tên/đối tượng* mà process sử dụng. Cgroup tổ chức tasks để hạch toán, phân chia hoặc giới hạn tài nguyên qua các controller. Một workload thường cần cả hai và các cơ chế quyền khác.

**2. Hai container có `net` namespace ID giống nhau nhưng `pid` ID khác nhau. Điều đó có mâu thuẫn không?**  
Không. Chúng có thể dùng chung network namespace, ví dụ các container trong cùng Pod, nhưng ở những PID namespace khác nhau. Mỗi loại namespace được quản lý riêng.

**3. Vì sao lệnh `docker exec ... readlink /proc/self/ns/pid` có thể mang PID khác với ứng dụng?**  
`docker exec` tạo process mới để chạy lệnh, nên `self` là process đó. Trong nhiều trường hợp cả hai vẫn cùng PID namespace, nhưng để quan sát PID 1 nên đọc `/proc/1/ns/pid`.

**4. `cpu.max = 50000 100000` chứng minh container sở hữu nửa một lõi CPU riêng biệt không?**  
Không. Nó thể hiện quota CPU time tương đương 0,5 CPU trong kỳ 100.000 micro giây ở cgroup đó, không phải cách ly một core hay đảm bảo độ trễ.

**5. `memory.max = max` tại root cgroup mà container nhìn thấy có phải toàn node không giới hạn?**  
Không. Cgroup namespace có thể rút gọn đường hiển thị; cgroup cha hoặc node vẫn có giới hạn. Không suy ra toàn bộ hierarchy từ một file.

**6. Tại sao `pids.max` có thể bị chạm khi `ps` liệt kê ít process?**  
PIDs controller đếm tasks gồm threads; một process có thể tạo nhiều threads.

**7. Hai container cùng Pod có nhìn thấy process của nhau mặc định không?**  
Không nên giả định. Việc chia sẻ PID namespace phụ thuộc `shareProcessNamespace`, cấu hình host PID và runtime. Chúng thường chia sẻ network namespace dù PID namespace có thể tách.

**8. Có seccomp filter mode, non-root và memory limit có ngăn lộ secret qua API của ứng dụng không?**  
Không tự động. Nếu ứng dụng có quyền đọc token, nó vẫn có thể làm lộ qua endpoint hoặc đường truyền cho phép. Cần bảo vệ secrets, phân quyền, input validation, NetworkPolicy và monitoring.

**9. Vì sao phải xem cgroup cha khi phân tích throttling hay memory pressure?**  
Vì giới hạn và contention có thể được áp ở cấp cao hơn, tác động cả những cgroup con dù file limit trực tiếp của một con là `max`.

**10. Khi một Pod restart nhiều lần, điều gì là bằng chứng phù hợp để kết luận OOM?**  
Xem container termination reason, timeline, Kubernetes Events, cgroup `memory.events`/`memory.max`, workload metrics và dữ liệu node; kết luận phải phân biệt OOM container, parent cgroup và eviction khi có thể.

## 16. Checklist hoàn thành và chuyển sang hardening

Trước khi sử dụng dữ liệu quan sát để ra quyết định bảo mật, hãy xác nhận:

- **Phạm vi đúng:** đã biết container/Pod, process PID 1, node/VM và thời điểm thu thập.
- **Namespace đủ:** đã xem các namespace có sẵn, ghi trường nào không hỗ trợ, phân biệt namespace cùng loại giữa process và host.
- **PID đúng:** đã phân biệt PID host và PID bên trong; tránh so sánh PID không cùng thời điểm hoặc process đã thoát.
- **Danh tính và quyền:** đã ghi UID/GID mapping, capability, no-new-privileges, seccomp và các đường volume/secret khi có thể.
- **Cgroup version và hierarchy:** xác định v1/v2, membership, file limit/usage, giới hạn ở cấp đang quan sát và khả năng có giới hạn cha.
- **Tài nguyên thực tế:** đã đối chiếu CPU/memory/PIDs với yêu cầu workload, container runtime metrics và thời điểm xảy ra sự cố.
- **Kubernetes:** đã kiểm tra requests/limits, host namespace flags, Pod Security Admission, quyền RBAC và chính sách mạng phù hợp.
- **Giới hạn kết luận:** đã tách rõ dữ liệu thực đo, giả định và điều chưa thể kiểm chứng; không suy diễn bảo mật từ một namespace inode hoặc một counter.
- **Bằng chứng an toàn:** không in Secret.data, token hoặc dữ liệu khách hàng; không cấp privileged/đổi mount/controller trong production để làm thử nghiệm.
- **Hành động kế tiếp:** mỗi phát hiện quan trọng có owner, biện pháp giảm thiểu hoặc giám sát, và một phép kiểm chứng sau thay đổi.

### Tổng kết kiến thức

**Namespaces trả lời “tiến trình nhìn thấy tài nguyên nào và chia sẻ góc nhìn với ai?”; cgroups trả lời “nhóm tiến trình được hạch toán, ưu tiên và giới hạn tài nguyên thế nào?”** Hai cơ chế cùng nằm trên một Linux kernel, và kết quả quan sát chỉ có ý nghĩa khi gắn với danh tính, đặc quyền, mount, mạng, chính sách Pod và ứng dụng cụ thể.

Một người làm DevSecOps không dừng ở việc thấy `pid:[...]` hay `memory.max`: họ đối chiếu **cấu hình dự kiến → trạng thái kernel/runtime → dữ liệu vận hành → hậu quả bảo mật**. Cách làm này biến các khái niệm cách ly tiến trình thành bằng chứng thực tế để hardening container, điều tra sự cố tài nguyên và bảo vệ node trong hệ thống Kubernetes.
