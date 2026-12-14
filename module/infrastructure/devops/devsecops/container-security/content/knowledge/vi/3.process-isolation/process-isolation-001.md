# PID namespace và khả năng nhìn thấy tiến trình

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY — Bảo mật container trong DevSecOps.  
> **Chương:** Cách ly tiến trình  
> **Chủ đề:** PID namespace và khả năng nhìn thấy tiến trình.
>
> **Câu hỏi xuyên suốt:** Hai tiến trình có thể cùng mang số PID `1` mà không phải cùng một tiến trình hay không? Vì sao host nhìn thấy tiến trình trong container nhưng container mặc định không nhìn thấy tiến trình trên host? Khi nào ranh giới đó bị mở rộng, và nó tác động thế nào đến bảo mật?

## 1. Mục tiêu học tập và vị trí trong bảo mật container

Container không có kernel riêng: các tiến trình trong container được kernel Linux của host quản lý. Một trong những cơ chế khiến container có cảm giác như một hệ thống độc lập là **PID namespace** (không gian tên định danh tiến trình). Nó tạo ra một cách nhìn riêng đối với **PID** và cây tiến trình.

Sau khi học xong, người học có thể:

1. Giải thích **PID**, **PPID**, cây tiến trình, vai trò của PID `1` và mối quan hệ giữa tiến trình container với kernel host.
2. Mô tả cách PID namespace tạo ánh xạ số PID và giới hạn phạm vi nhìn thấy tiến trình.
3. Phân biệt khả năng quan sát từ **host → container**, **container → host**, **container → container** và giữa các namespace lồng nhau.
4. Giải thích vai trò của `/proc`, `NSpid`, symlink `/proc/<pid>/ns/pid` và những trường hợp công cụ `ps` cho kết quả gây hiểu lầm.
5. So sánh các chế độ PID trong Docker và Kubernetes: **mặc định**, chia sẻ namespace, `--pid=host`, `hostPID` và `shareProcessNamespace`.
6. Nhận diện rủi ro khi tăng khả năng nhìn thấy tiến trình, truy cập `/proc` hoặc cho phép thao tác giữa các process.
7. Hoàn thành bài thực hành an toàn để kiểm chứng phạm vi quan sát, xử lý tín hiệu và quyết định hardening.

PID namespace là **một lớp của phòng thủ nhiều lớp**. Nó bổ sung cho UID/GID, user namespace, Linux capabilities, seccomp, AppArmor/SELinux, quyền filesystem, secrets và chính sách Pod. PID namespace không quét lỗ hổng image, xác minh SBOM, bảo vệ registry hay ngăn độc lập mọi dạng thoát container; nhưng nó là nền tảng để hiểu vì sao cấu hình runtime có thể thay đổi hậu quả khi ứng dụng bị khai thác.

## 2. Kiến thức Linux tối thiểu: process, PID, PPID và cây tiến trình

### 2.1. PID định danh tiến trình trong một không gian tên

Một **process (tiến trình)** là thực thể được kernel quản lý khi chương trình đang chạy. Tiến trình có các thuộc tính quan trọng:

- **PID (Process ID):** số định danh trong PID namespace nơi PID được quan sát.
- **PPID (Parent Process ID):** PID của tiến trình cha theo góc nhìn trong namespace tương ứng.
- **UID/GID và credentials:** quyết định nhiều quyền truy cập file, process và dịch vụ hệ thống.
- **File descriptors:** những file, pipe, socket mà tiến trình đang mở.
- **Environment và arguments:** thông tin tiến trình được khởi tạo, đôi khi có thể chứa dữ liệu nhạy cảm.
- **Namespaces, cgroups và security attributes:** quyết định góc nhìn tài nguyên, mức tiêu thụ và những kiểm soát thực thi.

Ví dụ trên một hệ Linux, `ps -eo pid,ppid,user,comm` có thể trả về:

```text
    PID    PPID USER     COMMAND
      1       0 root     systemd
   2100       1 app      nginx
   2145    2100 app      worker
```

Đây chỉ là **đầu ra minh họa**. Số PID có thể thay đổi giữa các lần chạy, và PID trong namespace khác có thể khác số PID host hiển thị.

### 2.2. Các lệnh quan sát cơ bản

Trên Linux, có thể kiểm tra:

```bash
id
ps -eo pid,ppid,user,stat,comm | head -n 15
cat /proc/self/status | grep -E '^(Name|Pid|PPid|Uid|Gid|NSpid):'
readlink /proc/self/ns/pid
```

Giải thích:

- `ps` đọc trạng thái process từ kernel, thường thông qua filesystem `/proc`.
- `/proc/self` luôn trỏ đến thông tin process **đang thực hiện thao tác đọc**.
- `/proc/self/status` có các trường tên process, PID, PPID, UID/GID và đôi khi `NSpid`.
- `/proc/self/ns/pid` là một liên kết đặc biệt biểu thị PID namespace mà process thuộc về. Hai process có cùng định danh namespace tại đây thường chia sẻ cùng PID namespace.

Lưu ý: tên công cụ, khả năng hiển thị process và một số trường `/proc` phụ thuộc bản phân phối, kernel, permission, mount options và môi trường thực tế.

### 2.3. PID không phải danh tính bảo mật toàn cục

Một số PID có thể được **tái sử dụng** sau khi process cũ kết thúc. Vì vậy, PID đơn lẻ không nên được dùng làm khóa định danh ổn định cho giám sát, điều tra hay correlation dài hạn.

Trong hệ thống container, một sự kiện nên được liên kết thêm với:

- **Thời điểm** và host/node nơi sự kiện diễn ra.
- **Container ID**, Pod UID và namespace Kubernetes.
- **Image digest**, workload identity, UID/GID của process.
- **Start time**, cgroup hoặc metadata từ runtime, nếu công cụ giám sát cung cấp.

Đây là nền tảng để tránh nhầm tiến trình mới với tiến trình cũ trùng PID.

## 3. PID namespace thực chất cô lập điều gì?

### 3.1. Một process có thể có nhiều PID theo các góc nhìn

Khi một PID namespace mới được tạo, process đầu tiên **được sinh bên trong namespace mới** nhận PID `1` tại namespace đó. Đồng thời, process này vẫn có một PID ở **PID namespace tổ tiên** (thường là host).

Ví dụ giả định:

```text
HOST: PID namespace H
│
├── host process: PID 1850
├── container A init: PID 24010 (host thấy)
│   └── Container A nhìn chính process đó là PID 1
│
└── container B init: PID 24120 (host thấy)
    └── Container B nhìn chính process đó là PID 1
```

Trong ví dụ, container A và B đều nhìn thấy một process mang PID `1`. Đây là **hai process khác nhau**, thuộc **hai PID namespace khác nhau**. Số PID chỉ có ý nghĩa khi biết namespace mà nó thuộc về.

Có thể biểu diễn cùng một process theo hai góc nhìn:

| Process thực tế | PID từ host | PID từ container A | PID từ container B |
|---|---:|---:|---:|
| Init của container A | 24010 | 1 | Không nhìn thấy qua PID namespace mặc định |
| Worker trong A | 24040 | 2 | Không nhìn thấy qua PID namespace mặc định |
| Init của container B | 24120 | Không nhìn thấy qua PID namespace mặc định | 1 |
| Dịch vụ host | 1850 | Không nhìn thấy qua PID namespace mặc định | Không nhìn thấy qua PID namespace mặc định |

Các con số là **minh họa**, không phải giá trị cố định hoặc cam kết rằng worker của container luôn nhận PID `2`.

### 3.2. Quan hệ cha–con giữa các PID namespace

PID namespaces có cấu trúc **phân cấp**. Khi namespace P tạo namespace con C:

- Một process thuộc C có PID trong **C** và có PID ở các **namespace tổ tiên** như P.
- Process trong P có thể nhìn thấy process ở C theo góc nhìn PID của P (nếu hệ thống công cụ, `/proc` và permission cho phép).
- Process trong C **không thể dùng phạm vi PID namespace mặc định của mình để nhìn thấy các process chỉ thuộc P**.
- Hai namespace con độc lập của cùng một namespace cha thông thường không nhìn thấy process của nhau bằng số PID nội bộ.
- Một process không tự ý thay đổi PID namespace mà nó đã sinh ra; các thao tác như `clone()`, `unshare()` hoặc `setns()` liên quan đến namespace của **process con được tạo tiếp theo** theo ngữ nghĩa kernel.

```mermaid
flowchart TD
    H["PID namespace host H"] --> A["PID namespace container A"]
    H --> B["PID namespace container B"]
    A --> A1["PID namespace lồng trong A"]
    H -. "Quan sát được các process phía dưới theo PID của H" .-> A1
    A -. "Quan sát được process trong namespace con" .-> A1
    A -. "Không có quyền nhìn process ở namespace anh em chỉ vì cùng host" .- B
```

**Điểm then chốt:** mối quan hệ nhìn thấy là **bất đối xứng** giữa namespace tổ tiên và namespace con. Vì vậy không thể suy luận rằng nếu container không thấy host thì host cũng không thấy container.

### 3.3. Namespace hạn chế việc định danh process, không tự hạn chế mọi hành động

PID namespace ảnh hưởng đến các thao tác như liệt kê process, `kill(2)`, `wait(2)` và một số lời gọi sử dụng PID. Nhưng **nhìn thấy một PID không có nghĩa được phép thao tác lên nó**.

Ví dụ, để gửi signal cho process khác, kernel vẫn đánh giá UID/credentials, capabilities và những chính sách liên quan. Để dùng `ptrace` hoặc đọc dữ liệu process qua một số mục `/proc`, còn có các kiểm tra permission, cơ chế Yama, LSM và cấu hình hệ thống.

Do đó cần phân biệt:

1. **Visibility:** process có nhìn thấy định danh/thông tin của process kia không?
2. **Reachability:** có API/kernel interface nào cho phép gọi tới process đó?
3. **Authorization:** sau khi gọi, kernel có cho phép đọc, signal, trace hoặc thay đổi trạng thái không?
4. **Impact:** nếu được phép, tác động nằm trong container, node hay hệ thống rộng hơn?

Một container chia sẻ PID namespace với host có thể làm tăng khả năng **quan sát** host, nhưng chỉ từ cấu hình đó không thể kết luận container được phép dừng mọi process của host.

## 4. Vai trò của `/proc` trong khả năng nhìn thấy tiến trình

### 4.1. `/proc` là một cửa sổ quan sát process

`/proc` là filesystem ảo do kernel cung cấp. Các đường dẫn thường dùng:

| Đường dẫn | Chức năng | Ý nghĩa đối với bảo mật |
|---|---|---|
| `/proc/self` | Thông tin về process hiện tại | Quan sát danh tính và trạng thái thực tế |
| `/proc/1` | Thông tin process có PID 1 theo góc nhìn phù hợp | Xác định init của PID namespace hiện tại |
| `/proc/<pid>/status` | Tên process, PID/PPID, UID/GID, namespaces, capability... | Đối chiếu quyền và mapping |
| `/proc/<pid>/cmdline` | Arguments khởi chạy process | Có nguy cơ lộ tham số nhạy cảm nếu quyền đọc cho phép |
| `/proc/<pid>/environ` | Environment của process | Có thể chứa secret; quyền đọc chịu kiểm tra truy cập |
| `/proc/<pid>/ns/pid` | Handle/symlink của PID namespace | So sánh process có chung PID namespace |
| `/proc/<pid>/fd` | Liên kết tới file descriptors đang mở | Có thể biểu lộ file/socket và dữ liệu nhạy cảm tùy quyền |
| `/proc/<pid>/mountinfo` | Thông tin mount theo góc nhìn process | Giúp điều tra mount nhạy cảm, phân biệt mount namespace |

**Không** mặc định mọi file `/proc/<pid>` đều đọc được. Quyền đọc có thể phụ thuộc UID, trạng thái process, quy tắc ptrace, LSM, mount options (ví dụ `hidepid`) và chế độ namespace.

### 4.2. Vì sao `ps` phụ thuộc cách mount `/proc`?

Nhiều công cụ như `ps` liệt kê process bằng cách quét các mục `/proc/<pid>`. Nội dung `/proc` phụ thuộc vào **PID namespace gắn với procfs mount đó**. Vì vậy:

- Một container thông thường có procfs được mount phù hợp với PID namespace của container, nên `ps` hiển thị các process trong phạm vi container.
- Nếu ai đó gắn **procfs của host** vào container hoặc dùng một procfs mount không đúng ngữ cảnh, công cụ có thể hiển thị thông tin gây hiểu lầm hoặc tăng khả năng nhìn thấy dữ liệu host, tùy quyền.
- Khi dùng `unshare` thủ công để học namespace, chỉ tạo PID namespace mà **không tạo process con và procfs mount phù hợp** có thể khiến `ps` không phản ánh góc nhìn mong đợi.
- Vì vậy **kết quả `ps` cần được đọc cùng PID namespace và cấu hình procfs mount**.

Đây cũng là lý do các ví dụ lab bên dưới dùng Docker/Kubernetes với cách thiết lập namespace và `/proc` tiêu chuẩn, tránh tự thao tác mount hệ thống trong buổi nhập môn.

### 4.3. Trường `NSpid`: nhìn thấy phép ánh xạ PID

Trên các kernel Linux hỗ trợ, `/proc/<pid>/status` có thể chứa trường `NSpid`:

```text
Name:   sleep
Pid:    24010
PPid:   23880
NSpid:  24010   1
```

Đây là **ví dụ minh họa khi đọc từ procfs của host**. `24010` là PID theo góc nhìn ngoài hơn; `1` là PID trong namespace con. Theo tài liệu kernel, thứ tự các mục `NSpid` được trình bày từ namespace liên quan tới procfs mount tới các namespace lồng sâu hơn mà process thuộc về.

Nếu đọc `/proc/self/status` từ procfs bên trong container, trường này có thể chỉ còn PID nội bộ. **Không phải thiếu số PID host là lỗi kernel**: đầu ra phụ thuộc vantage point của procfs mount.

### 4.4. So sánh định danh namespace

Ví dụ trên container:

```bash
readlink /proc/self/ns/pid
readlink /proc/1/ns/pid
```

Có thể thu được cùng một giá trị dạng:

```text
pid:[4026532800]
pid:[4026532800]
```

Hai giá trị giống nhau cho biết hai process đang ở cùng PID namespace. Số trong dấu ngoặc **không phải PID của process** và cũng không phải ID được đảm bảo cố định qua mọi lần chạy.

Khi đối chiếu host và container, so sánh namespace handles bằng cùng điều kiện quan sát; không dùng đơn thuần số PID để kết luận sự chia sẻ namespace.

## 5. PID 1 bên trong namespace: điểm khác biệt có ý nghĩa vận hành

### 5.1. Init của một PID namespace

Process đầu tiên trong PID namespace mới đóng vai trò **PID 1 của namespace đó**. Kernel xử lý process này đặc biệt, tương tự ý tưởng tiến trình init của hệ thống:

- PID 1 chịu trách nhiệm tiếp nhận các process mồ côi trong phạm vi phù hợp và **reap** các child process đã kết thúc bằng thao tác `wait()`.
- Hành vi xử lý signal của PID 1 khác process bình thường; những signal có hành vi mặc định kết thúc process có thể không khiến namespace init dừng theo cách bạn dự đoán nếu nó không cài handler phù hợp.
- Khi init của PID namespace bị kết thúc, kernel sẽ kết thúc các process còn lại trong namespace đó. Vì vậy vòng đời của init liên quan chặt chẽ tới vòng đời container.

Không phải container nào cũng chạy `systemd`. PID 1 có thể là ứng dụng, shell wrapper hoặc một init nhỏ như `tini`.

### 5.2. Signal và quy trình dừng container

Thông thường engine sẽ gửi signal dừng (mặc định thường là `SIGTERM`) đến process chính; nếu container không dừng trong thời gian chờ, engine có thể gửi `SIGKILL`. Việc dừng êm phụ thuộc cách PID 1 xử lý signal và truyền signal cho process con.

Ví dụ mẫu ứng dụng có wrapper sai:

```dockerfile
# Minh họa nguyên tắc, không phải Dockerfile hoàn chỉnh.
CMD sh -c "my-app"
```

Với cấu hình kiểu shell wrapper, shell có thể trở thành process chính và không chuyển tiếp signal đúng như mong muốn. Ưu tiên dạng exec nếu phù hợp:

```dockerfile
ENTRYPOINT ["my-app"]
```

Nếu cần script khởi động, nên dùng `exec` khi bàn giao process chính:

```bash
#!/bin/sh
set -eu
# Có thể thực hiện các bước khởi tạo an toàn.
exec /app/my-app
```

Khi ứng dụng tạo nhiều process con, có thể dùng một **init nhỏ** và cơ chế shutdown phù hợp. Trong Docker, tùy chọn `--init` cho phép chèn một init nhỏ quản lý signal và reaping.

### 5.3. Zombie process và vai trò của `wait()`

Khi child process kết thúc, kernel cần giữ một lượng thông tin cho đến khi parent gọi `wait()`/`waitpid()`. Nếu parent không thu hồi, process có thể xuất hiện ở trạng thái **zombie**; nó không còn chạy nhưng vẫn giữ một mục trong bảng process.

Một ứng dụng có nhiều worker mà không reap đúng có thể tích tụ zombie. Nếu PID 1 trong container không có cơ chế thu hồi con phù hợp, sự cố càng khó xử lý.

**Liên hệ bảo mật:** sự tích tụ process/zombie hoặc tạo process quá mức có thể gây cạn PID và tác động availability. `--pids-limit` (Docker), giới hạn cgroups và chính sách ứng dụng giúp giới hạn mức tiêu thụ, nhưng **không sửa lỗi reaping trong code**.

### 5.4. Khi nào nên quan tâm đến PID 1?

| Triệu chứng | Giả thuyết nên kiểm tra | Bằng chứng |
|---|---|---|
| `docker stop` mất nhiều thời gian | PID 1 không xử lý hoặc không truyền signal | Process tree, stop timeout, logs |
| Có nhiều process trạng thái `Z` | Parent/init không reap child | `ps`, child count, application code |
| Ứng dụng không shutdown êm | Shell wrapper che signal, handler lỗi | Dockerfile entrypoint/CMD, logs |
| Pod shutdown làm dở transaction | Thiếu shutdown/grace period phù hợp | Pod lifecycle, terminationGracePeriodSeconds, app logs |
| Process chính chết kéo theo container dừng | PID 1/container lifecycle | Runtime state, exit code, Pod events |

Đừng sửa các lỗi này bằng cách cấp `--privileged` hoặc `hostPID`: đây là vấn đề process lifecycle, không phải thiếu đặc quyền host.

## 6. Docker: mỗi container một PID namespace theo mặc định

### 6.1. Chế độ mặc định và phạm vi quan sát

Với Docker Engine trên Linux, container được tạo thông thường có **PID namespace riêng** (trừ khi cấu hình chia sẻ khác). Khi chạy `ps` bên trong:

- Process chính trong container thường mang PID `1` nếu không có init khác được chèn vào.
- `docker exec` tạo thêm process **trong namespace của container**, vì thế process mới cũng xuất hiện trong `ps`.
- Container A không tự thấy process của container B chỉ vì hai container cùng host.
- Host Linux quản lý cả hai container và có thể quan sát process của chúng bằng các công cụ host, tùy permission.

```mermaid
flowchart TD
    HOST["Host PID namespace<br/>Quan sát process host và process container"]
    HOST --> CA["Container A: namespace A<br/>PID 1: init A<br/>PID 2+: ứng dụng A"]
    HOST --> CB["Container B: namespace B<br/>PID 1: init B<br/>PID 2+: ứng dụng B"]
    CA -.-|"Không mặc định thấy process B"| CB
```

**Phạm vi cần nhớ:** đây là cô lập định danh process, **không phải** tách hoàn toàn quyền trên network, filesystem, kernel và Kubernetes API.

### 6.2. Docker `--pid` có những chế độ nào?

| Cách chạy | PID namespace | Ai nhìn thấy ai? | Ý nghĩa bảo mật |
|---|---|---|---|
| Mặc định, không đặt `--pid` | PID namespace riêng cho container | Chủ yếu process trong container đó và các namespace con | Cấu hình cơ sở cho ứng dụng thông thường |
| `--pid=container:<tên-hoặc-ID>` | Chia sẻ PID namespace của container đích | Hai container có thể cùng nhìn process trong namespace được chia sẻ | Hữu ích khi debug; tăng bề mặt quan sát và khả năng tương tác giữa process |
| `--pid=host` | Dùng PID namespace của host trên Linux | Có thể thấy PID của host theo `/proc` phù hợp và permission | Mở rộng đáng kể phạm vi nhìn thấy, thường không phù hợp ứng dụng nghiệp vụ |

Một số runtime/chế độ orchestrator có thể khác tên cấu hình; hãy kiểm tra **đúng phiên bản** và namespace thực tế, không suy diễn từ tên flag.

Đặc biệt, `--pid=container:...` **không tự động** chia sẻ mount namespace, network namespace hay user namespace. Những namespace và mount cần được đánh giá riêng.

### 6.3. Docker inspect phản ánh điều gì?

```bash
docker ps
docker inspect <container-name-or-id> \
  --format 'PidMode={{.HostConfig.PidMode}} HostPid={{.State.Pid}}'
```

Trong cú pháp trên, thay `<container-name-or-id>` bằng tên hoặc ID thực.

- `HostConfig.PidMode` thể hiện chế độ PID được yêu cầu khi khởi chạy.
- `State.Pid` là PID của process chính theo góc nhìn engine trên Linux host của Docker daemon.
- Bên trong container, `/proc/1` hoặc `ps` thể hiện góc nhìn của namespace container.

**Docker Desktop/WSL2:** PID trong `State.Pid` thường thuộc Linux host/VM nơi Docker daemon chạy, **không nhất thiết** là PID trong Windows Task Manager hoặc môi trường WSL khác. Đọc sai host sẽ khiến việc so sánh PID thất bại dù container chạy đúng.

## 7. Kubernetes: PID namespace ở mức container hay mức Pod?

### 7.1. Hành vi thường gặp theo mặc định

Trong Kubernetes, các container cùng một Pod **thường chia sẻ network namespace**, nhưng **mặc định không nhất thiết chia sẻ PID namespace**. Vì vậy, một container ứng dụng và sidecar trong cùng Pod có thể giao tiếp qua `localhost` nhưng không trực tiếp liệt kê process của nhau.

Đây là điểm dễ nhầm: **cùng Pod không đồng nghĩa cùng PID namespace**.

### 7.2. `shareProcessNamespace: true`

Khi đặt `shareProcessNamespace: true` ở Pod spec, các container trong Pod chia sẻ PID namespace. Điều này có thể phục vụ quan sát hoặc troubleshooting: một container quan sát có thể nhìn thấy process của ứng dụng qua `ps`/`/proc`, tùy quyền truy cập.

Ví dụ Pod lab (không yêu cầu production):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pid-share-lab
  namespace: lab
  labels:
    app: pid-share-lab
spec:
  shareProcessNamespace: true
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
    - name: observer
      image: busybox:1.36
      command: ["sleep", "1800"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

Với cấu hình chia sẻ, process của `api` và `observer` có thể xuất hiện trong cùng bảng PID. Khác với Pod chạy hai PID namespace riêng, process chính của một container **không nhất thiết là PID 1**: PID 1 thường thuộc process sandbox của Pod theo cách runtime triển khai.

**Không được suy ra** mọi process của container khác đều có thể bị đọc memory hoặc nhận signal: UID, capability, ptrace policy và LSM vẫn được kernel kiểm tra.

### 7.3. `hostPID: true`

`hostPID: true` yêu cầu Pod sử dụng PID namespace của host. Khi đó process trong Pod có thể quan sát nhiều process host hơn theo cấu hình `/proc`/permission.

Ví dụ **chỉ để nhận diện rủi ro**, không triển khai trong bài lab:

```yaml
# Trích đoạn cấu hình cần review, không phải khuyến nghị triển khai.
spec:
  hostPID: true
  containers:
    - name: workload
      image: example.invalid/demo:review-only
```

**Vấn đề bảo mật:** ứng dụng dễ có thêm thông tin về process và có thể tương tác với process host nếu được cấp đủ quyền. Những secret trong arguments/environment hoặc metadata process có thể trở thành mối quan tâm, tùy permission. Việc Pod sử dụng `hostPID` cũng có thể vượt chính sách admission kiểu Restricted/Baseline nếu chính sách đó không cho phép.

Đồng thời, `hostPID: true` **không tự động** có nghĩa process chạy root hoặc có quyền `CAP_SYS_PTRACE`. Phải đánh giá cả Pod securityContext và host policy.

### 7.4. Bảng so sánh ba kiểu cấu hình Kubernetes

| Cấu hình | Khả năng quan sát | Use case hợp lý | Rủi ro / hạn chế |
|---|---|---|---|
| Mặc định (`shareProcessNamespace` không bật, `hostPID` không bật) | Process trong container được cách ly về PID theo runtime chuẩn | Ứng dụng, API, worker, web service | Cần công cụ ngoài container cho điều tra toàn Pod |
| `shareProcessNamespace: true` | Các container cùng Pod nhìn process chung | Sidecar giám sát, debug theo yêu cầu | Tăng bề mặt lộ metadata/process giữa các container; cách xử lý PID 1 thay đổi |
| `hostPID: true` | Pod dùng PID namespace host | Một số agent quản trị/node monitoring có lý do rõ ràng | Mở rộng quan sát process host; yêu cầu policy và kiểm soát đặc biệt |

**Chú ý:** `shareProcessNamespace` và `hostPID` hướng tới hai mô hình chia sẻ khác nhau, không nên khai báo lẫn lộn. Xem tài liệu của phiên bản Kubernetes và admission thực tế để xác định các tổ hợp được hỗ trợ.

### 7.5. Cấu hình bảo vệ Pod liên quan

Không phải Pod nào cần quan sát process cũng phải dùng `hostPID`. Cân nhắc:

- Sidecar/agent quan sát qua telemetry từ node, eBPF hoặc API được cấp quyền riêng.
- Ephemeral debug container trong môi trường cho phép: cấp quyền và audit đúng phạm vi, dọn sạch sau khi điều tra.
- Nếu dùng `shareProcessNamespace`, tách UID phù hợp, hạn chế capabilities, đọc/ghi filesystem và secrets.
- Áp **Pod Security Standards**, policy admission, RBAC và auditing cho các quyền tạo/đổi Pod có hostPID.
- Bảo vệ runtime và image: image tin cậy, phiên bản được vá, hạn chế shell/debug tools trong môi trường chạy nếu không cần.

Các kỹ thuật quan sát qua node hay eBPF cũng có **đặc quyền riêng**. Chúng cần threat modeling tương đương, không phải đường “miễn phí” để bỏ qua quyền.

## 8. Liên hệ PID namespace với namespace và quyền khác

Cơ chế cô lập Linux là tập hợp nhiều namespace và kiểm soát bổ sung. Một container có PID namespace riêng vẫn có thể bị ảnh hưởng bởi cấu hình khác.

| Cơ chế | Phạm vi chính | Liên hệ với process visibility |
|---|---|---|
| **PID namespace** | PID và khả năng liệt kê/định danh process | Container không mặc định thấy PID host |
| **Mount namespace** | Cây mount/filesystem | Cách `/proc` được mount ảnh hưởng những process mà công cụ nhìn thấy |
| **User namespace** | Ánh xạ UID/GID và phạm vi quyền | Quyết định danh tính/khả năng đặc quyền khi tương tác process |
| **Network namespace** | Interface, route, network stack và socket | Hai container cùng PID namespace vẫn có thể khác network namespace |
| **IPC namespace** | Một số tài nguyên giao tiếp liên tiến trình | Chia sẻ IPC có thể tăng cơ hội tương tác dù PID namespace khác |
| **Cgroups** | CPU, memory, PIDs và resource accounting | Giới hạn số process nhưng không quyết định ai nhìn thấy PID |
| **Capabilities** | Quyền kernel đặc biệt | Quyền `CAP_SYS_PTRACE` làm tăng rủi ro thao tác process khi được cấp phù hợp |
| **Seccomp** | Lọc system calls | Hạn chế một số cơ chế tương tác tiến trình tùy profile |
| **AppArmor/SELinux/Yama** | Giới hạn truy cập/ptrace theo policy | Có thể chặn hành động dù process nhìn thấy PID |

### 8.1. PID namespace và cgroups pids: dễ nhầm nhưng khác nhau

- **PID namespace:** trả lời *process nào được nhìn thấy và số PID của nó là gì?*
- **PIDs cgroup controller:** trả lời *cgroup này có thể tạo thêm bao nhiêu task/process?*

Ví dụ Docker `--pids-limit 64` có thể giới hạn mức tạo process của workload, nhưng **không tạo** PID namespace khác. Ngược lại, một container có PID namespace riêng không tự động được giới hạn chỉ 64 process.

### 8.2. PID namespace và user namespace

Nếu container chạy với user namespace riêng, UID 0 bên trong container có thể ánh xạ sang UID không đặc quyền của host. Điều đó làm thay đổi cách kiểm tra quyền đối với process và file thuộc host.

Tuy nhiên:

- **Tồn tại PID namespace riêng không có nghĩa có user namespace riêng.**
- **Chạy với `--user 10001` không đồng nghĩa Docker engine ở chế độ rootless.**
- **Chia sẻ PID namespace không đồng nghĩa chia sẻ mọi credentials hay quyền.**

Khi thấy hành vi khác dự kiến, xem cả PID namespace, user namespace, UID/GID hiệu lực, capabilities, LSM và runtime configuration.

## 9. Mô hình đe dọa: vì sao process visibility đáng quan tâm?

Một web service bình thường không cần biết tiến trình của host. Nếu một attacker chiếm quyền thực thi mã trong service đó, khả năng quan sát process có thể cung cấp **thông tin phục vụ mở rộng tấn công**.

### 9.1. Kịch bản A — Ứng dụng bị khai thác trong PID namespace riêng

**Bối cảnh:** `checkout-api` bị lỗi dẫn tới thực thi mã trong container, chạy UID 10001 với PID namespace riêng.

**Những gì attacker có thể làm tùy quyền đã cấp:**

- Quan sát process của chính container và các process con trong namespace.
- Đọc file hoặc thông tin process mà UID/permissions cho phép.
- Gửi network request theo egress policy của workload.
- Truy cập mounted secrets/tokens đã cấp cho ứng dụng.

**Những gì chưa thể kết luận:**

- Nhìn thấy toàn bộ process host.
- Được phép điều khiển process khác trên host.
- Có khả năng “thoát container” chỉ nhờ sở hữu shell trong container.

**Kiểm soát:** vá lỗi ứng dụng/image; non-root; drop capabilities; seccomp; LSM; mount tối thiểu; giới hạn secret; network segmentation và giám sát runtime. PID namespace là một phần giảm phạm vi bị quan sát, **không phải** biện pháp bảo vệ ứng dụng trước RCE.

### 9.2. Kịch bản B — Chia sẻ PID namespace giữa sidecar và ứng dụng

**Bối cảnh:** Pod có `shareProcessNamespace: true` để sidecar giám sát trạng thái ứng dụng.

**Đường rủi ro giả định:**

1. Sidecar chứa thư viện có lỗi hoặc bị cấp credential sai.
2. Attacker kiểm soát process sidecar.
3. Sidecar quan sát process ứng dụng trong cùng namespace.
4. Tùy UID/GID, ptrace rules và filesystem access, attacker có thể thu thập metadata hoặc gây tác động lên process ứng dụng.

**Phân tích đúng:** bước 3 không tự động chứng minh bước 4. Khi đánh giá, cần kiểm tra UID thực tế, `CAP_SYS_PTRACE`, `/proc`, LSM/Yama và quyền read environment.

**Phòng vệ:** sidecar tin cậy, cùng mức kiểm tra image như app chính; hạn chế secrets và network egress; tách identity; chỉ bật chia sẻ PID khi có yêu cầu giám sát thực; kiểm soát quyền debug/exec và quan sát hành vi.

### 9.3. Kịch bản C — Workload dùng PID namespace của host

**Bối cảnh:** một workload được cấp `hostPID: true` hoặc `--pid=host`. Nếu workload bị khai thác, attacker có thể nhận thêm thông tin process của node.

**Tác động tiềm tàng, có điều kiện:**

- Liệt kê một phần process/arguments trên host.
- Xác định dịch vụ, agent, process có đặc điểm nhạy cảm.
- Nếu quyền process/ptrace và policy cho phép, thực hiện tương tác sâu hơn với process host.
- Kết hợp với mount, capability hoặc cấu hình khác để tăng mức ảnh hưởng.

**Không nên kết luận:** “`hostPID` tự cấp root host” hoặc “thấy process là đọc được mọi environment”. Đó là hai kết luận vượt quá dữ kiện.

**Phòng vệ:** cấm cấu hình hostPID cho ứng dụng nghiệp vụ bằng policy; chỉ cấp ngoại lệ cho agent có lý do được duyệt; giữ user không đặc quyền và capabilities tối thiểu; không mount host filesystem/socket nếu không cần; giám sát thay đổi deployment spec.

### 9.4. Kịch bản D — Debug container vô tình làm lộ thông tin

**Bối cảnh:** kỹ sư thêm container chẩn đoán vào Pod production để kiểm tra vấn đề.

**Rủi ro:** công cụ debug có thể có shell/process utilities và khả năng xem process khác, kết hợp quyền cao hoặc credential đã mount. Nếu không giới hạn ai được debug, hành động hợp lệ về vận hành có thể mở rộng bề mặt tấn công.

**Kiểm soát:** quyền RBAC theo vai trò; admission và audit; image debug tin cậy; quyền truy cập có thời hạn; thu log kiểm toán; tránh mặc định dùng hostPID/privileged; dọn dẹp sau xử lý.

### 9.5. Ma trận khả năng bị ảnh hưởng

| Cấu hình bị xâm nhập | Dữ liệu process có thể bị quan sát | Ranh giới vẫn cần vượt | Mức quan ngại tham khảo |
|---|---|---|---|
| Private PID namespace + non-root + drop ALL | Process của container | UID, secret scope, mount, network, kernel | Thấp hơn ở chiều process visibility |
| Shared PID namespace trong Pod | Process cùng Pod | UID/ptrace, LSM, volume, service identity | Tăng khả năng quan sát giữa container |
| Host PID namespace + non-root | Nhiều process host tùy procfs/permission | UID/ptrace, kernel permissions và LSM | Cao hơn ở chiều lộ thông tin host |
| Host PID namespace + quyền process nhạy cảm | Process host và khả năng tương tác sâu hơn | Chính sách host, user namespace, runtime | Rủi ro lớn, cần đánh giá riêng |
| Private PID namespace + runtime socket đặc quyền | PID host không mặc định hiện trong `ps` | Runtime API có thể cho phép hành động vượt phạm vi container | Vẫn có thể rất cao do **bề mặt khác** |

Mức quan ngại trong bảng mang tính **định tính**, không phải điểm CVSS. Điều kiện thực tế và tài sản bị ảnh hưởng quyết định mức ưu tiên xử lý.

## 10. Bài lab 1 — Hai container độc lập nhìn thấy process gì?

### 10.1. Môi trường và an toàn

Yêu cầu: Docker Engine chạy trên Linux, hoặc Docker Desktop/WSL2 có Docker CLI hoạt động. Chỉ thực hiện trên máy lab; các container bên dưới sử dụng image BusyBox công khai, không gắn hostPath/socket, không cấp `--privileged` và chỉ chạy process `sleep`.

Để tránh xử lý PID 1 thủ công gây dừng chậm, ví dụ dùng `--init` để tạo init nhỏ cho mỗi container. Dấu `--rm` giúp xóa container sau khi dừng.

### 10.2. Chạy hai container với PID namespace mặc định

```bash
docker run -d --rm --init \
  --name pid-lab-a \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  busybox:1.36 sleep 300

docker run -d --rm --init \
  --name pid-lab-b \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  busybox:1.36 sleep 300

docker exec pid-lab-a ps
docker exec pid-lab-b ps
```

**Dự kiến quan sát:**

- Mỗi container có process init riêng, ứng dụng `sleep` và process `ps` do `docker exec` tạo ra.
- PID bên trong có thể bắt đầu từ `1` ở cả hai container.
- `ps` chạy trong A không liệt kê process thuộc B theo cách quan sát chuẩn với namespace riêng.

Có thể dùng:

```bash
docker inspect pid-lab-a \
  --format 'Name={{.Name}} PidMode={{.HostConfig.PidMode}} HostPid={{.State.Pid}}'
docker inspect pid-lab-b \
  --format 'Name={{.Name}} PidMode={{.HostConfig.PidMode}} HostPid={{.State.Pid}}'
```

`PidMode` trống trong chế độ mặc định của một số phiên bản Docker không phải là lỗi. Giá trị `HostPid` phải được hiểu là PID theo góc nhìn Linux host **của Docker daemon**.

**Câu hỏi:** nếu cả hai container đều có PID `1`, vì sao không có xung đột? Hãy dùng cụm từ “PID namespace” trong câu trả lời.

## 11. Bài lab 2 — Chia sẻ PID namespace có chủ đích trong Docker

### 11.1. Dùng một container quan sát ngắn hạn

Khi `pid-lab-a` còn chạy, khởi tạo một container chỉ thực hiện `ps` và thoát:

```bash
docker run --rm \
  --pid=container:pid-lab-a \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  busybox:1.36 ps
```

**Dự kiến quan sát:** process `ps` mới và các process trong `pid-lab-a` xuất hiện chung một không gian PID. Process chính của container quan sát **không trở thành PID 1** vì namespace đó đã có init.

Hãy so sánh với:

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  busybox:1.36 ps
```

Trong lệnh thứ hai, container `ps` có namespace riêng và kết quả phải khác. Dù chia sẻ PID namespace ở lệnh đầu, container quan sát vẫn có thể dùng **mount namespace** và network namespace riêng; không mặc định truy cập filesystem/mạng của container đích.

### 11.2. Đọc định danh namespace

```bash
docker exec pid-lab-a readlink /proc/self/ns/pid

docker run --rm \
  --pid=container:pid-lab-a \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  busybox:1.36 readlink /proc/self/ns/pid
```

Nếu hai lệnh trả về cùng một định danh dạng `pid:[...]`, đó là bằng chứng hai process thực thi **trong cùng PID namespace** vào thời điểm kiểm tra.

**Câu hỏi phân tích:** nếu quan sát được process của container A, bạn đã có khả năng đọc memory, gửi `SIGKILL` hoặc truy cập secret của nó chưa? Hãy liệt kê những điều kiện permission phải kiểm tra trước khi kết luận.

### 11.3. Dọn dẹp

```bash
docker stop pid-lab-a pid-lab-b
```

Vì đã dùng `--rm`, Docker sẽ loại bỏ container sau khi dừng. Nếu chúng tự kết thúc sau 300 giây, lệnh `docker stop` có thể báo không tìm thấy tên; đó không phải thất bại về PID namespace.

## 12. Bài lab 3 — So sánh PID container với PID host Linux

Bài này chỉ có ý nghĩa khi bạn có shell trên **cùng Linux host nơi Docker daemon chạy**. Trên Docker Desktop, shell Windows hoặc WSL2 thông thường có thể không phải host đó, nên không ép so sánh trực tiếp với Windows Task Manager.

### 12.1. Lấy PID theo góc nhìn Docker daemon

```bash
docker run -d --rm --init --name pid-map-lab \
  --user 10001:10001 --cap-drop ALL \
  --security-opt no-new-privileges:true --read-only \
  busybox:1.36 sleep 300

docker exec pid-map-lab ps
docker inspect pid-map-lab --format '{{.State.Pid}}'
```

Giá trị `.State.Pid` biểu thị process chính của container theo PID host của engine. Nếu bạn có quyền đọc `/proc` trên đúng Linux host, có thể tiếp tục:

```bash
host_pid=$(docker inspect pid-map-lab --format '{{.State.Pid}}')
grep -E '^(Name|Pid|PPid|NSpid):' "/proc/$host_pid/status"
readlink "/proc/$host_pid/ns/pid"
```

**Dự kiến quan sát:** process init hoặc process chính có PID khác giữa host và container. Nếu kernel/procfs hỗ trợ, `NSpid` có thể cung cấp nhiều PID tương ứng các tầng namespace.

**Lưu ý về kết quả:** nếu host kernel, container runtime, user mapping, quyền đọc `/proc` hoặc cách mount procfs khác, một số trường có thể thiếu hoặc không đọc được. Không cố “sửa” bằng cách đặt host procfs world-readable hay cấp `--privileged`.

### 12.2. Hoàn tất bài lab

```bash
docker stop pid-map-lab
```

**Câu hỏi:** điều gì giải thích cho việc một process vừa có PID host (ví dụ `24120`) vừa có PID container (ví dụ `1`)? Vì sao hai con số này có thể thay đổi ở lần chạy sau?

## 13. Bài lab 4 — Quan sát PID trong Pod có chia sẻ process namespace

### 13.1. Điều kiện

Yêu cầu cluster Kubernetes **lab** và namespace `lab` đã tồn tại. Nếu chưa có namespace, người học có thể tạo trên cluster được phép quản trị. Không triển khai các manifest thử nghiệm này lên production.

Lưu manifest `pid-share-lab` ở mục 7.2 vào một file YAML trong workspace lab của người học, rồi áp dụng:

```bash
kubectl apply -f pid-share-lab.yaml
kubectl get pod pid-share-lab -n lab -o wide
kubectl exec -n lab pid-share-lab -c observer -- ps
kubectl exec -n lab pid-share-lab -c api -- ps
```

Trong cùng Pod có `shareProcessNamespace: true`, kết quả `ps` từ hai container sẽ cho thấy các process cùng namespace, bao gồm process của container còn lại, nếu công cụ/runtime và permission cho phép.

Kiểm tra cấu hình được admit:

```bash
kubectl get pod pid-share-lab -n lab \
  -o jsonpath='{.spec.shareProcessNamespace}'
kubectl get pod pid-share-lab -n lab -o yaml
```

### 13.2. So sánh bằng tư duy cấu hình

Thay đổi `shareProcessNamespace` từ `true` sang `false` cần **tạo lại Pod lab**, vì đây là thuộc tính của Pod spec khi tạo; không nên giả định có thể sửa trực tiếp Pod đang chạy.

Trên Pod mới có namespace riêng cho từng container:

- Container `api` không mặc định thấy process của `observer`.
- Container `observer` không mặc định thấy process của `api`.
- Hai container vẫn nằm chung Pod và **có thể chia sẻ network namespace**, nên việc đổi PID namespace không tự động cô lập traffic mạng.

**Đừng bỏ qua:** chính sách Pod Security, image non-root, rights và CNI có thể khác theo cluster. Nếu manifest không được admit, ghi lại thông báo lỗi và điều chỉnh theo chính sách lab có thẩm quyền; không tắt admission để ép bài chạy.

### 13.3. Dọn dẹp

```bash
kubectl delete pod pid-share-lab -n lab
```

**Câu hỏi:** tại sao trong cấu hình `shareProcessNamespace: true`, process `sleep` của container `api` có thể không còn là PID `1`? Process nào có vai trò khởi tạo namespace đó?

## 14. Trường hợp nâng cao: tạo namespace thủ công và ngữ nghĩa của `setns`

Người học Linux nâng cao có thể gặp `clone()`, `unshare()` và `setns()` khi nghiên cứu container runtime.

### 14.1. Điều gì thực sự xảy ra khi tạo PID namespace?

Quá trình cấp namespace trong kernel có những khác biệt so với đổi thư mục hoặc đổi biến môi trường:

- Với `clone()` kèm cờ `CLONE_NEWPID`, process con có thể trở thành process đầu tiên của PID namespace mới.
- Với `unshare(CLONE_NEWPID)`, **process gọi hàm không đổi PID namespace hiện tại**; các child tạo về sau đi vào PID namespace mới.
- Với `setns()` hướng tới PID namespace, hiệu ứng liên quan đến **PID namespace dành cho con được sinh sau đó**; nó không tự chuyển số PID của chính process đang chạy.
- Cần quyền phù hợp trong các user namespace có liên quan; trên nhiều hệ thống việc tạo user/PID namespace không đặc quyền có thể bị hạn chế bởi policy.

### 14.2. Vì sao không nên chỉ nhìn `ps` sau `unshare`?

Tạo PID namespace mới nhưng vẫn dùng procfs đã mount theo namespace cũ có thể cho kết quả khó hiểu. Để công cụ quan sát phản ánh đúng namespace, cần process con và procfs mount phù hợp.

Các tool như `unshare --pid --fork --mount-proc` giúp minh họa cơ chế trong lab được phép, nhưng cú pháp, cấp quyền và chính sách user namespace phụ thuộc distro. Bài học nhập môn này **không yêu cầu** thao tác trực tiếp với quyền host để tạo/mount namespace; Docker/Kubernetes đã cung cấp môi trường quan sát đủ an toàn hơn khi chỉ dùng quyền lab được cấp.

### 14.3. Không được nhầm namespace type

Khi công cụ hiển thị:

```text
pid:[4026532800]
mnt:[4026532750]
net:[4026532910]
user:[4026531837]
```

Chúng là bốn namespace **khác loại**. Cùng PID namespace nhưng khác mount/network/user namespace là chuyện bình thường. Để kết luận hai process có thể cùng quan sát và tương tác ở mức nào, cần xem các namespace tương ứng cùng permission.

## 15. Hardening: quyết định có nên chia sẻ PID namespace

Một cách tiếp cận đơn giản là giữ PID namespace riêng cho ứng dụng thông thường, chỉ mở rộng khi có yêu cầu kỹ thuật được kiểm chứng.

### 15.1. Ma trận quyết định

| Nhu cầu | Lựa chọn ưu tiên | Điều cần kiểm chứng |
|---|---|---|
| API web độc lập | PID namespace riêng mặc định | Image, non-root, seccomp, resource limits |
| Worker xử lý job | PID namespace riêng mặc định | PID 1 reaping, signal và shutdown |
| Sidecar cần xem process ứng dụng | Xem xét `shareProcessNamespace: true`, chỉ trong Pod đó | Quyền đọc `/proc`, UID, secrets, policy |
| Debug tạm thời | Debug có thời hạn trên lab hoặc theo runbook | RBAC, audit, image, user/capability, cleanup |
| Giám sát process toàn node | Agent chuyên dụng được xét duyệt và cô lập | HostPID thật sự cần thiết? Runtime/LSM/admission? |
| Ứng dụng nghiệp vụ yêu cầu `hostPID` | Mặc định xem là thiết kế cần điều chỉnh | Có phương án telemetry/API giới hạn hơn? |

### 15.2. Bộ kiểm soát bổ trợ

1. **Không dùng hostPID hoặc `--pid=host` theo mặc định.** Chỉ cấp khi có lý do rõ và được kiểm soát.
2. **Chạy ứng dụng với non-root** theo khả năng của image, tránh quyền không cần.
3. **Drop capabilities**, đặc biệt cân nhắc kỹ `CAP_SYS_PTRACE`; thêm từng capability khi thực sự cần.
4. **Đặt `allowPrivilegeEscalation: false` / `no-new-privileges`** khi ứng dụng hỗ trợ.
5. **Áp seccomp/LSM**, cập nhật kernel/runtime theo vòng đời vá bảo mật.
6. **Giới hạn mount**, không mang procfs host, Docker/runtime socket hoặc đường dẫn host nhạy cảm vào workload nghiệp vụ.
7. **Không đặt secret trong command line**, vì arguments và metadata process có thể được quan sát bởi những chủ thể được cấp quyền phù hợp; dùng secret manager và cơ chế truyền bí mật thích hợp.
8. **Giới hạn số process**, kiểm tra zombie và thiết lập startup/shutdown đúng để giảm rủi ro availability.
9. **Dùng admission policy/PSS**, kiểm tra cấu hình hostPID và exceptions.
10. **Giám sát runtime** và đối chiếu kết quả `ps`, `/proc` với bản thiết kế quyền thực tế.

### 15.3. Ranh giới giữa runtime policy và supply chain

Một container có PID namespace riêng vẫn có thể chạy image chứa CVE, lộ secret trong environment hoặc dùng image từ registry bị can thiệp. Vì vậy, bảo vệ trong DEVSECOPS_CONTAINER_SECURITY phải tiếp tục từ:

**Build sạch → quét/SBOM → bảo vệ registry và kiểm tra artifact → runtime policy tối thiểu → giám sát process/network → ứng phó khi có dấu hiệu bất thường.**

PID namespace trực tiếp tác động lên phần **runtime isolation**, nhưng cần được kiểm chứng cùng các lớp còn lại.

## 16. Quan sát, phát hiện và điều tra sự cố liên quan PID

### 16.1. Những tín hiệu nên theo dõi

| Dấu hiệu | Giả thuyết | Cần kiểm chứng thêm |
|---|---|---|
| Pod mới bất ngờ có `hostPID: true` | Thay đổi quyền runtime ngoài kế hoạch | Ai tạo, admission, commit/pipeline, owner |
| Container mới dùng `--pid=host` | Có thể mở rộng process visibility | Docker daemon audit, người gọi API, lý do debug |
| `ps` trong Pod xuất hiện process lạ | Shared PID namespace hoặc process lạ thực sự | `shareProcessNamespace`, procfs, process tree và UID |
| Tăng bất thường process/zombie | Bug, fork storm hoặc hành vi đáng ngờ | Cgroup pids, process parent, application logs |
| Process ứng dụng phát sinh shell/interpreter lạ | Có khả năng hành vi sau khai thác | Container ID, image digest, exec/audit, user |
| Process đọc `/proc/<pid>/environ` của tiến trình khác | Có thể truy cập credential/process metadata | UID/ptrace policy, syscall/file access audit |
| Permission từ chối khi quan sát process khác | LSM/Yama/UID có thể đang bảo vệ | Kernel audit, policy, yêu cầu vận hành thực |
| Process ID đổi sau restart | Pod/container được tạo mới hoặc PID tái sử dụng | Pod UID, container ID, start time, node |

Đây là **tín hiệu cần điều tra**, không tự động là bằng chứng bị khai thác. Ví dụ process quan sát hợp lệ cũng có thể đọc `/proc`; cần baseline và change records.

### 16.2. Quy trình điều tra gợi ý

```mermaid
flowchart TD
    A["Cảnh báo process bất thường"] --> B["Xác định node, Pod UID, container ID, timestamp"]
    B --> C["Xem PID namespace thực tế và cách mount /proc"]
    C --> D["Đọc process tree, UID, capabilities, LSM, image digest"]
    D --> E{"Có bằng chứng truy cập hoặc thao tác trái phép?"}
    E -->|"Chưa rõ"| F["Thu thêm app/runtime/audit logs và đối chiếu baseline"]
    E -->|"Có / nghi ngờ mạnh"| G["Cô lập workload theo runbook, bảo toàn chứng cứ"]
    G --> H["Đánh giá host, credentials và các workload có thể bị ảnh hưởng"]
    H --> I["Khắc phục, tái triển khai sạch, kiểm chứng policy và detection"]
```

**Khi nghi tác động host:** không kết luận an toàn chỉ vì `ps` trong container không thấy process host; attacker có thể dùng đường khác như runtime socket, host mount, credential hoặc lỗi kernel. Cần kiểm tra host/node theo quy trình ứng phó sự cố có thẩm quyền.

### 16.3. Ghi chép bằng chứng chính xác

Một record có ích nên gồm:

```text
Time:             2026-xx-xxTxx:xx:xxZ
Node:             lab-node-01
Namespace / Pod:  lab / pid-share-lab
Pod UID:          <UID thực tế>
Container ID:     <ID thực tế>
Image digest:     <digest thực tế>
PID observed:     <PID tại góc nhìn đang quan sát>
PID namespace:    pid:[<inode thực tế>]
Process UID/GID:  <giá trị>
Runtime flags:    <pid mode, seccomp, capabilities, mounts>
Evidence source:  <kubectl, docker inspect, /proc, audit...>
Finding:          <quan sát>
Hypothesis:       <giả thuyết, phân biệt với quan sát>
```

Các dấu `<...>` là chỗ trống cần điền, không phải thông tin có sẵn. Lưu chứng cứ trong nơi có quyền truy cập phù hợp; tránh sao chép environment/command line chứa secret vào tài liệu học hay hệ thống logging công khai.

## 17. Những ngộ nhận phổ biến

| Ngộ nhận | Diễn giải đúng |
|---|---|
| “Hai container đều có PID 1 nghĩa là trùng một process.” | PID là số định danh **theo namespace**; hai container độc lập có thể có PID 1 khác nhau. |
| “Host không thấy process container vì container đã cô lập PID.” | Namespace tổ tiên như host vẫn có thể định danh process trong namespace con. |
| “Container thấy process host nghĩa là có quyền kill process host.” | Visibility và permission là hai câu hỏi độc lập. |
| “Cùng Pod nên các container luôn nhìn thấy process của nhau.” | Thông thường chia sẻ network, còn PID có thể riêng nếu không bật shareProcessNamespace. |
| “`--pid=container:X` cũng chia sẻ filesystem và network của X.” | Chia sẻ PID namespace không tự động chia sẻ mount/network namespace. |
| “`hostPID: true` tự động cho quyền root.” | Cấu hình mở rộng PID visibility; UID/capabilities/LSM vẫn quyết định permission. |
| “`ps` luôn phản ánh namespace thật.” | `ps` thường dựa vào `/proc`; procfs mount sai ngữ cảnh có thể gây hiểu nhầm. |
| “Process nào trong container cũng là PID 1.” | Chỉ init của namespace là PID 1; process con và `docker exec` có PID khác. |
| “Bật `--pids-limit` là tạo PID namespace.” | PIDs cgroup giới hạn resource; PID namespace tạo góc nhìn PID. |
| “Không thấy process host nghĩa là chắc chắn không thể tác động host.” | Mount, socket runtime, kernel vulnerability và credentials là các đường tấn công riêng. |
| “Process đã kết thúc sẽ không còn dấu vết.” | Zombie có thể tồn tại đến khi được reap; logs/telemetry có thể còn dữ liệu. |
| “Dừng PID 1 chỉ ảnh hưởng một process.” | Trong PID namespace, init kết thúc kéo theo vòng đời của các process khác trong namespace. |

## 18. Checklist tự đánh giá

Chỉ đánh dấu nếu **có thể giải thích bằng ví dụ và kiểm chứng bằng đầu ra lệnh**.

- [ ] Tôi phân biệt được PID, PPID và PID namespace.
- [ ] Tôi giải thích được vì sao container A và B có thể cùng nhìn thấy PID `1` nhưng không xung đột.
- [ ] Tôi mô tả được chiều nhìn thấy process từ namespace tổ tiên xuống namespace con.
- [ ] Tôi biết `/proc` liên quan thế nào tới kết quả `ps`.
- [ ] Tôi giải thích được `NSpid` và vì sao kết quả khác theo vị trí đọc.
- [ ] Tôi so sánh được PID mode mặc định, `--pid=container:...` và `--pid=host` trong Docker.
- [ ] Tôi biết Kubernetes chia sẻ network trong Pod nhưng PID có thể riêng.
- [ ] Tôi phân biệt `shareProcessNamespace` và `hostPID`.
- [ ] Tôi nêu được tối thiểu hai hệ quả của PID 1 về signal, reaping và lifecycle.
- [ ] Tôi giải thích được tại sao nhìn thấy process không đồng nghĩa được phép signal/ptrace/đọc secret.
- [ ] Tôi thực hành kiểm chứng một ranh giới PID mà không cần cấp đặc quyền host rộng.
- [ ] Tôi biết khi nào cần hạn chế hostPID, capability, secrets, mounts và audit process behavior.

### Câu hỏi ôn tập có đáp án ngắn

1. **Một process có bao nhiêu PID?** Nó có thể có một PID riêng trong namespace của mình và các PID tương ứng trong các namespace tổ tiên; giá trị tùy góc nhìn.
2. **Tại sao host thấy process container nhưng container không thấy process host?** PID namespace phân cấp: namespace tổ tiên nhìn xuống các namespace con; namespace con không nhìn ngược các process thuộc tổ tiên theo không gian PID riêng.
3. **`ps` có phải luôn là bằng chứng cuối cùng về PID namespace?** Không. Nó phụ thuộc cách mount procfs và quyền; nên đối chiếu `/proc/.../ns/pid`, runtime metadata và ngữ cảnh host.
4. **Trong Docker, `--pid=container:A` làm gì?** Cho container mới dùng PID namespace của A; không tự chia sẻ các namespace khác.
5. **Trong Kubernetes, vì sao sidecar có thể không thấy process ứng dụng dù cùng Pod?** Vì mặc định mỗi container có thể có PID namespace riêng; dùng `shareProcessNamespace: true` mới chia sẻ ở mức Pod.
6. **PID 1 khác process thông thường ở đâu?** Có ngữ nghĩa đặc biệt về signal, reaping và vòng đời process trong PID namespace.
7. **Tại sao `hostPID` cần kiểm soát?** Nó mở rộng phạm vi nhìn thấy process host và có thể kết hợp quyền khác làm tăng ảnh hưởng nếu workload bị khai thác.
8. **`--pids-limit 64` có ngăn đọc process khác không?** Không; nó giới hạn tài nguyên process/task qua cgroup, không quyết định namespace nhìn thấy.
9. **Một process trong cùng PID namespace có đọc được `/proc/<pid>/environ` của mọi process khác không?** Không mặc định; kernel kiểm tra UID/credentials, các điều kiện ptrace, LSM và mount options.
10. **Bài lab nào chứng minh hai container dùng chung PID namespace?** So sánh định danh symlink `/proc/self/ns/pid` và đầu ra `ps` khi dùng `--pid=container:...` trên hai process khác nhau.

## 19. Tài liệu tham khảo và định hướng tiếp theo

Các tài liệu chính thống sau mô tả hành vi kernel và cách cấu hình container. Khi triển khai, đối chiếu với phiên bản kernel/runtime/Kubernetes đang dùng:

- Linux manual: [pid_namespaces(7)](https://man7.org/linux/man-pages/man7/pid_namespaces.7.html) — phân cấp PID namespace, PID 1 và ánh xạ PID.
- Linux manual: [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) — các loại namespace và giao diện `/proc`.
- Linux manual: [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) — thông tin process và `NSpid`.
- Linux manual: [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html) — signal và xử lý process.
- Docker: [docker container run reference](https://docs.docker.com/reference/cli/docker/container/run/) — tùy chọn PID namespace và runtime configuration.
- Docker: [Docker Engine security](https://docs.docker.com/engine/security/) — các cơ chế cô lập và bảo vệ host.
- Kubernetes: [Share Process Namespace between Containers in a Pod](https://kubernetes.io/docs/tasks/configure-pod-container/share-process-namespace/) — cấu hình và hệ quả khi chia sẻ process.
- Kubernetes: [Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — user/capability/seccomp trong Pod.
- Kubernetes: [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — yêu cầu kiểm soát host namespaces.
- Kubernetes: [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — kỹ thuật quan sát và debug có kiểm soát.

**Kết nối với các chủ đề tiếp theo:** PID namespace trả lời **“tiến trình nào nhìn thấy tiến trình nào?”**. Để xác định **“tiến trình có thể làm gì với tiến trình kia hoặc với host?”**, cần kết hợp user namespace, UID/GID, capabilities, seccomp/LSM, mount và runtime policy. Đây là nền tảng để học giới hạn đặc quyền Linux, bảo vệ Pod, phát hiện bất thường ở runtime và xử lý sự cố container một cách có chứng cứ trong DEVSECOPS_CONTAINER_SECURITY.
