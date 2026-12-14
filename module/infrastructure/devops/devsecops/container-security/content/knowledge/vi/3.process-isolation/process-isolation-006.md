# Cgroups trong giới hạn CPU, bộ nhớ và số tiến trình

> **Chương:** Cách ly tiến trình  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **Linux control groups (cgroups)** kiểm soát tài nguyên của một nhóm tiến trình như thế nào, và phân biệt cgroups với Linux namespaces.
2. Đọc các thông số quan trọng của **cgroup v2**: `cpu.max`, `cpu.weight`, `cpu.stat`, `memory.current`, `memory.high`, `memory.max`, `memory.events`, `pids.current` và `pids.max`.
3. Phân biệt **CPU throttling**, **memory reclamation/OOM**, **PID exhaustion** và **node-pressure eviction**; biết cách nhận diện dấu hiệu từ số liệu.
4. Liên hệ giới hạn cgroups với các cờ Docker và `resources.requests`/`resources.limits` của Kubernetes, đồng thời hiểu giới hạn quản lý PID cho Pod.
5. Thực hành quan sát cgroup trong máy Linux lab, cấu hình giới hạn có kiểm soát, xây dựng bảng kiểm khắc phục sự cố và đánh giá rủi ro DoS giữa các workload.

## 1. Cgroups làm gì trong bảo mật container?

Nhiều container cùng sử dụng một nhân Linux và cạnh tranh các tài nguyên vật lý. Nếu một workload bị lỗi, chạy vòng lặp CPU, cấp phát bộ nhớ không ngừng hoặc tạo số lượng lớn tiến trình/luồng, nó có thể làm cạn tài nguyên dùng chung, gây ảnh hưởng các dịch vụ không liên quan.

**Control groups (cgroups)** là cơ chế kernel Linux để **gom các tiến trình vào nhóm phân cấp**, theo dõi mức sử dụng và áp dụng kiểm soát tài nguyên lên cả nhóm, bao gồm các tiến trình con. Một số controller thường gặp:

| Controller | Câu hỏi nó giải quyết | Một số file cgroup v2 |
|---|---|---|
| `cpu` | Nhóm có thể dùng bao nhiêu thời gian CPU? Khi cạnh tranh, nhóm nào được chia phần nhiều hơn? | `cpu.max`, `cpu.weight`, `cpu.stat` |
| `memory` | Nhóm đang dùng bao nhiêu bộ nhớ? Khi nào phải thu hồi trang nhớ hoặc chặn cấp phát? | `memory.current`, `memory.high`, `memory.max`, `memory.events` |
| `pids` | Nhóm được tạo tối đa bao nhiêu task (process/thread)? | `pids.current`, `pids.max`, `pids.events` |
| `io` | Nhóm gây tải I/O đến đâu, có cần giới hạn hoặc phân chia ưu tiên không? | `io.stat`, `io.max`, `io.weight` (tùy thiết bị/hệ thống) |
| `cpuset` | Nhóm được sử dụng tập CPU và NUMA memory node nào? | `cpuset.cpus`, `cpuset.cpus.effective` |

Bài này tập trung vào **CPU, bộ nhớ và PIDs** vì chúng trực tiếp liên quan đến độ ổn định container, nguy cơ từ chối dịch vụ (DoS) và khả năng giới hạn ảnh hưởng khi workload gặp lỗi hoặc bị khai thác.

### 1.1. Cgroups và namespaces khác nhau ở đâu?

| Khía cạnh | Linux namespaces | Linux cgroups |
|---|---|---|
| Chức năng chính | Tách **khung nhìn** tài nguyên: PID, mount, network, user, IPC… | Theo dõi và điều khiển **mức sử dụng** tài nguyên |
| Ví dụ | Container A không nhìn thấy tiến trình mạng/PID của B theo cách thông thường | Container A chỉ có ngân sách CPU và memory được cấp |
| Câu hỏi | “Tiến trình nhìn thấy và truy cập tài nguyên nào?” | “Nhóm tiến trình được dùng bao nhiêu và bị giới hạn thế nào?” |
| Điều không tự bảo đảm | Không đặt quota CPU/RAM hoặc chặn mọi khai thác kernel | Không tách filesystem, network, secret, danh tính hay quyền API |
| Sử dụng trong container | PID, mount, user, network namespace… | CPU, memory, PIDs và các controller khác |

Một Pod chạy trong network namespace riêng **vẫn có thể làm cạn CPU** nếu thiếu giới hạn/quản trị tài nguyên. Ngược lại, cgroup có `memory.max` nhỏ **không ngăn Pod đọc Secret** nếu service account có quyền rộng.

> **Điểm bảo mật then chốt:** Cgroups góp phần giảm khả năng workload làm cạn tài nguyên dùng chung, nhưng **không phải ranh giới bảo mật hoàn chỉnh**. Chúng cần đi cùng namespaces, capabilities tối thiểu, seccomp, AppArmor/SELinux khi có, RBAC, network policy và cơ chế theo dõi runtime.

### 1.2. Cgroup là một cây phân cấp

Thay vì cấu hình từng PID độc lập, kernel đặt các tiến trình vào **nhóm**. Các nhóm nằm trong cây; giới hạn của nhóm cha có thể ràng buộc tổng hoạt động của các nhóm con.

```mermaid
flowchart TD
  H["Linux host: CPU, RAM và PID hữu hạn"]
  H --> S["system.slice / các dịch vụ hệ thống"]
  H --> K["cgroup của workload / kubepods"]
  K --> P1["Pod A / cgroup cha"]
  K --> P2["Pod B / cgroup cha"]
  P1 --> C1["Container API"]
  P1 --> C2["Container sidecar"]
  P2 --> C3["Container worker"]
```

Sơ đồ là mô hình khái niệm; **đường dẫn cgroup thực tế** thay đổi theo systemd, container runtime, kubelet, phiên bản, QoS, cgroup namespace và cấu hình hệ thống. Không dựa vào một mẫu tên thư mục cố định để suy ra giới hạn.

Nếu nhóm cha chỉ được dùng một ngân sách tài nguyên nhất định thì các nhóm con không thể bảo đảm tổng mức sử dụng vượt quá khả năng cha cung cấp, ngay cả khi cấu hình riêng của từng con có vẻ rộng hơn. Vì vậy, khi chẩn đoán thiếu tài nguyên cần xét cả **giới hạn ở container, Pod, node và nhóm cha**.

## 2. Cgroup v1 và cgroup v2

Linux có hai kiến trúc phổ biến:

- **cgroup v1:** nhiều controller có thể được mount dưới các cây phân cấp khác nhau; tên và cách đọc file khác v2 (ví dụ `cpu.cfs_quota_us`, `memory.limit_in_bytes`).
- **cgroup v2 (unified hierarchy):** các controller chia sẻ một cây thống nhất, có quy tắc phân phối tài nguyên và tập file giao diện thống nhất hơn (ví dụ `cpu.max`, `memory.max`).

Nội dung và các ví dụ đọc controller trong bài chủ yếu dùng **cgroup v2**. Khi kiểm tra máy thật, đừng suy ra máy đang chạy v2 chỉ vì đang dùng Docker hoặc Kubernetes.

### 2.1. Kiểm tra máy Linux

```bash
# Nếu mount /sys/fs/cgroup là cgroup v2, thường trả về: cgroup2fs
stat -fc %T /sys/fs/cgroup

# Trên cgroup v2 thường có dòng bắt đầu bằng 0::
cat /proc/self/cgroup

# Quan sát các controller mà cgroup hiện tại được cung cấp.
cat /sys/fs/cgroup/cgroup.controllers
```

Ví dụ một dòng `/proc/self/cgroup` của cgroup v2:

```text
0::/user.slice/user-1000.slice/session-2.scope
```

Phần sau `0::` là đường dẫn **tương đối theo góc nhìn cgroup namespace của tiến trình**. Trong container, nó có thể chỉ là `/` dù host đặt container sâu trong cây. Vì vậy không lấy đường dẫn từ trong Pod rồi cho rằng nó luôn trùng nguyên xi với đường dẫn trên host.

Để xác định controller nào thực sự có hiệu lực ở một cgroup, cần kiểm tra các file tồn tại và việc phân quyền/ủy quyền controller ở cấp cha. File `cgroup.controllers` cho biết controller có thể được cung cấp cho con; `cgroup.subtree_control` thể hiện controller được bật cho các con. Không nên tự ý ghi vào các file này trên node do systemd/kubelet quản lý.

### 2.2. Cgroup v2 không phải một bản sao nguyên xi của v1

| Mục tiêu | Tên thường gặp ở v1 | Tên thường gặp ở v2 |
|---|---|---|
| CPU quota | `cpu.cfs_quota_us` + `cpu.cfs_period_us` | `cpu.max` |
| CPU weight | `cpu.shares` | `cpu.weight` |
| Hard memory limit | `memory.limit_in_bytes` | `memory.max` |
| Bộ nhớ đang dùng | `memory.usage_in_bytes` | `memory.current` |
| Cảnh báo/thu hồi bộ nhớ | Một số `memory.*` và event khác | `memory.high`, `memory.events` |
| Giới hạn số task | `pids.max` | `pids.max` |

Không được chuyển nguyên giá trị weight hoặc shares từ v1 sang v2 theo phép đổi đơn giản mà không xem semantics và dải giá trị. Cùng một thuật ngữ “memory reservation” ở công cụ quản lý container cũng có thể không ánh xạ một-một sang `memory.high` hoặc `memory.low`.

## 3. CPU controller: quota, weight và throttling

CPU là tài nguyên **thời gian thực thi**. Khi một tiến trình muốn chạy, scheduler sắp xếp các task đủ điều kiện lên những CPU logic còn khả dụng. Cgroups tác động đến cách chia phần và giới hạn tổng thời gian mà một nhóm được sử dụng.

### 3.1. `cpu.max` — giới hạn thời gian CPU theo chu kỳ

Trong cgroup v2, `cpu.max` thường có dạng:

```text
max 100000
50000 100000
200000 100000
```

Giá trị **thực tế** gồm hai trường: `quota period`. Từ `max` nghĩa là không đặt quota ở chính cgroup đó; một giá trị số nghĩa là số microgiây CPU mà cả nhóm được phép dùng trong mỗi khoảng `period` microgiây.

| Giá trị `cpu.max` | Cách diễn giải |
|---|---|
| `max 100000` | Không giới hạn quota CPU ở cgroup hiện tại; vẫn có thể chịu hạn chế của cha |
| `50000 100000` | Tối đa khoảng **0,5 CPU logic tương đương** về thời gian |
| `100000 100000` | Tối đa khoảng **1 CPU logic tương đương** |
| `200000 100000` | Tối đa khoảng **2 CPU logic tương đương** |

**Công thức quy đổi** khi quota hữu hạn:

\[
\text{CPU tương đương}=\frac{\text{quota (µs)}}{\text{period (µs)}}
\]

Ví dụ, `50000/100000 = 0,5`. Đây là **ngân sách thời gian CPU cộng dồn của nhóm**, không phải cam kết rằng ứng dụng luôn chạy trên đúng nửa một lõi vật lý. Một ứng dụng đa luồng có thể chạy đồng thời trên nhiều CPU rồi nhanh chóng tiêu hết quota và bị tạm dừng đến chu kỳ kế tiếp.

Giới hạn CPU cũng **không phải cơ chế “reserve” đảm bảo ứng dụng được chạy** khi node thiếu tài nguyên. Scheduler, contention, ưu tiên, cpuset và tài nguyên ở cấp cha đều ảnh hưởng kết quả.

### 3.2. `cpu.weight` — chia phần khi có cạnh tranh

`cpu.weight` của cgroup v2 là trọng số tương đối, trong khoảng thông dụng `1–10000`, mặc định thường là `100`.

Giả sử hai nhóm anh em cùng cạnh tranh CPU dưới cùng một nhóm cha, có cùng khả năng chạy và không bị quota khác ràng buộc:

- Nhóm A có weight `100`.
- Nhóm B có weight `200`.
- Khi có tranh chấp liên tục, B có xu hướng nhận tỷ lệ thời gian CPU lớn hơn A.

Đây là **chia sẻ tương đối theo tình huống cạnh tranh**, không tương đương quota cứng. Nếu B rảnh, A có thể sử dụng phần CPU đang trống trong phạm vi những giới hạn khác. Weight cũng chỉ có ý nghĩa khi xét quan hệ giữa các nhóm chịu cùng cơ chế phân bổ.

| Câu hỏi | `cpu.max` | `cpu.weight` |
|---|---|---|
| Đặt trần lượng CPU? | Có, khi quota hữu hạn | Không |
| Có ảnh hưởng khi tài nguyên dư? | Có thể chạm quota và bị throttle | Thường ít ảnh hưởng nếu không có tranh chấp |
| Dùng để ưu tiên tương đối? | Không phải mục đích chính | Có |
| Tình huống | Giới hạn workload có thể chiếm CPU tối đa | Chia CPU giữa các nhóm khi cùng cần |

### 3.3. Đọc `cpu.stat` và nhận diện throttling

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.weight
cat /sys/fs/cgroup/cpu.stat
```

Các trường thường gặp trong `cpu.stat`:

| Trường | Diễn giải |
|---|---|
| `usage_usec` | Tổng thời gian CPU được tính cho các task trong cgroup, tính bằng microgiây |
| `user_usec` / `system_usec` | Thời gian user/system được hạch toán khi kernel hỗ trợ |
| `nr_periods` | Số chu kỳ cấp quota được ghi nhận khi CPU quota được bật |
| `nr_throttled` | Số lần/chu kỳ nhóm bị throttle vì quota |
| `throttled_usec` | Tổng thời gian được ghi nhận ở trạng thái throttled |

Ví dụ, sau một đợt tải:

```text
usage_usec 43000000
user_usec 39000000
system_usec 4000000
nr_periods 420
nr_throttled 180
throttled_usec 12500000
```

Các số trên là **minh họa**, không phải kết quả từ cluster cụ thể. Cần xem **chênh lệch giữa hai lần lấy mẫu** và biểu đồ theo thời gian. Một con số `nr_throttled` tuyệt đối cao sau nhiều tuần hoạt động chưa đủ để kết luận có sự cố.

**Không lấy `throttled_usec` chia thời gian đồng hồ rồi mặc định ra tỷ lệ mất CPU chính xác.** Cách thống kê thời gian bị throttled phụ thuộc cách kernel hạch toán và có thể bao gồm chồng lấp hoạt động giữa nhiều task.

Thêm dữ liệu hỗ trợ: `cpu.pressure` (nếu có) chứa chỉ số PSI (*Pressure Stall Information*) để nhận diện thời gian công việc bị trì hoãn vì thiếu khả năng chạy CPU. `cpu.stat`, PSI, latency và throughput cần được xem cùng nhau.

### 3.4. Vì sao giới hạn CPU quá thấp làm tăng độ trễ?

Giả sử API cần khoảng 80 ms CPU để xử lý một đợt request lớn. Nếu cgroup chỉ được 50 ms trong chu kỳ 100 ms, workload có thể tiêu hết quota, bị chờ đến chu kỳ sau mới tiếp tục. Với nhiều luồng chạy song song, quota có thể hết nhanh hơn thời gian đồng hồ 50 ms.

Biểu hiện:

- CPU sử dụng có vẻ không quá cao so với toàn node.
- `nr_throttled` tăng nhanh.
- Latency p95/p99 tăng, dù không có lỗi ứng dụng rõ ràng.
- Tăng số replica có thể giảm tải mỗi Pod nhưng cũng gây thay đổi nhu cầu tài nguyên/cost.

Hướng phân tích là đối chiếu quota, số worker/luồng, mức CPU thực tế và hiệu năng; tránh kết luận rằng tăng CPU limit luôn là biện pháp duy nhất. Có thể cần giảm concurrency, tối ưu code, điều chỉnh request hoặc phân bổ lại workload.

## 4. Memory controller: sử dụng, thu hồi và OOM

Bộ nhớ khác CPU: CPU là tài nguyên tính theo thời gian, còn bộ nhớ có trạng thái đang được giữ. Khi tài nguyên RAM cạn, kernel có thể thu hồi page cache, swap (nếu được cấu hình), đưa workload vào trạng thái chờ hoặc kích hoạt cơ chế **Out Of Memory (OOM)**.

### 4.1. Những file cgroup v2 quan trọng

| File | Vai trò chính |
|---|---|
| `memory.current` | Lượng bộ nhớ đang được tính cho cgroup và phần con theo semantics controller |
| `memory.max` | Giới hạn cứng; khi không thể giảm mức sử dụng theo cách cần thiết, có thể dẫn đến OOM trong cgroup |
| `memory.high` | Ngưỡng gây thu hồi bộ nhớ và throttle/áp lực lên task; **không phải hard limit** |
| `memory.low` | Bảo vệ thu hồi bộ nhớ theo hướng best-effort; không tạo RAM mới |
| `memory.min` | Mức bảo vệ mạnh hơn đối với phần bộ nhớ được bảo vệ; cấu hình sai có thể gây tranh chấp nghiêm trọng |
| `memory.events` | Các bộ đếm sự kiện như `high`, `max`, `oom`, `oom_kill` |
| `memory.stat` | Phân rã bộ nhớ (anonymous, file cache, kernel, slab… tùy kernel) |
| `memory.swap.current` / `memory.swap.max` | Theo dõi/giới hạn swap được tính cho nhóm khi hỗ trợ |

Không phải mọi kernel/runtime đều xuất tất cả file mở rộng giống nhau. `memory.peak` và `memory.pressure` hữu ích nếu hệ thống có hỗ trợ, nhưng bài lab không phụ thuộc vào chúng.

### 4.2. `memory.high` khác `memory.max` như thế nào?

Giả sử nhóm có cấu hình:

```text
memory.high = 201326592
memory.max  = 268435456
```

Đây là ví dụ **192 MiB** cho ngưỡng high và **256 MiB** cho hard limit. Khi vượt `memory.high`, các tiến trình trong nhóm thường chịu thu hồi bộ nhớ và chậm lại; cgroup có thể vượt ngưỡng high tạm thời. Khi đụng `memory.max` và thu hồi không đủ, kernel có thể kích hoạt OOM liên quan đến cgroup.

**Không xem `memory.high` là “kill threshold”**: nó được dùng để kiểm soát áp lực bộ nhớ bằng cơ chế thu hồi/throttle. **Không xem `memory.max` là đường biên tuyệt đối theo từng byte ở mọi thời điểm**: các thay đổi ngắn hạn và cơ chế hạch toán của kernel có thể tạo trạng thái vượt tạm thời trước khi xử lý.

### 4.3. `memory.current` không đồng nghĩa RSS của một tiến trình

`memory.current` bao gồm phần bộ nhớ được kernel tính cho cgroup; ngoài anonymous memory của ứng dụng, tùy hoạt động còn có page cache và các loại bộ nhớ kernel. Vì vậy:

- Không so sánh `memory.current` trực tiếp với `RES` của một PID rồi coi chúng phải giống nhau.
- Memory usage ở Kubernetes metrics có thể được hiển thị bằng **working set** hay cách tổng hợp khác, tùy nguồn.
- Phải xem `memory.stat`, tốc độ tăng, dấu hiệu reclaim/swap và số lần OOM để nhận diện nguyên nhân.

### 4.4. Đọc `memory.events`

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

Kết quả minh họa:

```text
low 0
high 15
max 4
oom 1
oom_kill 1
oom_group_kill 0
```

Các trường có thể khác theo phiên bản kernel. Cách hiểu:

- `high` tăng cho thấy số lần nhóm bị đặt vào đường xử lý do vượt ngưỡng `memory.high`; có thể đi cùng reclaim/throttle.
- `max` tăng cho thấy các lần lượng bộ nhớ chạm/sắp vượt `memory.max`.
- `oom` ghi nhận những tình huống OOM của cgroup theo semantics kernel.
- `oom_kill` đếm số tiến trình bị OOM killer kết liễu trong phạm vi thống kê tương ứng.

Số liệu `memory.events` có thể **tổng hợp sự kiện từ nhóm con**, trong khi `memory.events.local` (nếu có) chỉ phản ánh cgroup hiện tại. Khi điều tra Pod nhiều container, cần xác định chỉ số lấy ở **container cgroup** hay **Pod cgroup**, tránh đếm lặp hoặc quy kết nhầm.

### 4.5. OOMKilled, memory leak và node eviction

Ba hiện tượng dễ bị nhầm:

| Hiện tượng | Cơ chế | Dấu hiệu và cách kiểm tra |
|---|---|---|
| **Cgroup memory OOM** | Workload vượt mức bộ nhớ mà cgroup có thể đáp ứng, reclaim không đủ | `memory.events` có sự kiện liên quan; container có thể báo `OOMKilled`, `exitCode=137` tùy tình huống |
| **Memory leak / tăng giữ bộ nhớ** | Ứng dụng giữ tài nguyên theo thời gian, không giải phóng như dự kiến | `memory.current`, heap/GC, memory profile tăng liên tục; không phải mọi trường hợp đều OOM ngay |
| **Node-pressure eviction** | Kubelet chủ động dọn bớt Pod khi node bị áp lực tài nguyên theo chính sách eviction | Pod chuyển `Evicted`, Node conditions/events có thông tin pressure; không nhất thiết do container vượt `memory.max` |

`ExitCode 137` thường gắn với SIGKILL, nhưng **một mã thoát 137 đơn lẻ không chứng minh chắc chắn OOM**; có thể bị kill từ bên ngoài hoặc lý do khác. Cần đọc trạng thái terminated reason, sự kiện Pod, trạng thái node và log phù hợp.

OOM kill không thay thế cơ chế khắc phục memory leak. Việc chỉ nâng limit có thể giúp chạy lâu hơn nhưng vẫn giữ lỗi gốc và có thể tăng nguy cơ ảnh hưởng node.

### 4.6. Swap và chính sách OOM

Swap giúp đẩy một số trang bộ nhớ sang lưu trữ phụ khi được cấu hình, nhưng làm thay đổi độ trễ và độ ổn định của ứng dụng. `memory.swap.max` giới hạn swap theo semantics cgroup v2, **khác** với `memory.max`.

Khả năng dùng swap cho container/Pod phụ thuộc kernel, kubelet, container runtime và cấu hình node. Không mặc định Kubernetes production luôn bật hoặc luôn tắt swap trong mọi phiên bản. Khi có nhu cầu, cần kiểm tra chính sách NodeSwap của cluster và tài liệu của phiên bản Kubernetes đang vận hành.

`memory.oom.group` trong cgroup v2 có thể được dùng để xử lý nhóm tiến trình như một đơn vị OOM theo cấu hình tương ứng. Đây là một phần quyết định của nền tảng vận hành; tránh tùy ý thay nó trong container nếu không hiểu tác động lên cả workload.

## 5. PIDs controller: giới hạn số tiến trình và luồng

Một ứng dụng lỗi hoặc bị khai thác có thể liên tục gọi `fork()`/`clone()`, tạo process hoặc thread cho đến khi dùng hết PID/task slots, bộ nhớ và tài nguyên của node. **PIDs controller** giới hạn số task trong nhóm, ngăn một workload sinh vô hạn task trong phạm vi cgroup được áp dụng.

### 5.1. `pids.current` và `pids.max`

```bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
```

| File | Ý nghĩa |
|---|---|
| `pids.current` | Số task hiện được tính cho cgroup và cây con |
| `pids.max` | Số task tối đa được cho phép; giá trị số hoặc `max` (không đặt trần tại cgroup đó) |
| `pids.events` | Thống kê sự kiện, thường có `max` cho các lần tạo task bị từ chối do limit |

**Một task không luôn tương ứng với một process theo cách đếm trong giao diện `ps`.** Trên Linux, thread cũng tiêu thụ task/PID ở mức kernel. Vì vậy, một ứng dụng với ít process nhưng hàng trăm thread vẫn có thể chạm `pids.max`.

Ví dụ `pids.max = 64`: nhóm không được tạo thêm task nếu việc tạo đó làm vượt giới hạn, kể cả khi CPU và RAM còn nhiều. Lệnh shell mới, handler request tạo thread hoặc tiến trình kiểm tra sức khỏe có thể thất bại với lỗi kiểu “Resource temporarily unavailable”/`EAGAIN`.

### 5.2. Vì sao giới hạn PIDs bảo vệ cả cluster?

Một workload tạo quá nhiều task có thể gây:

- Cạn số PID/task slots của node.
- Phát sinh memory kernel/task stack và scheduler overhead.
- Ảnh hưởng việc kubelet, container runtime hoặc service hệ thống tạo thread/process.
- Từ chối dịch vụ ở các workload khác dù giới hạn CPU hay RAM của chúng vẫn còn.

`pids.max` giảm phạm vi ảnh hưởng. Tuy nhiên, giới hạn quá thấp sẽ gây lỗi cho ứng dụng có mô hình worker/thread hợp lệ. Việc đặt giới hạn phải dựa trên tải cực đại, số luồng runtime ngôn ngữ, sidecar, health check và khả năng tăng đột biến.

### 5.3. PIDs không đồng nghĩa security isolation

Một container nằm dưới `pids.max=128` vẫn có thể gửi request độc hại hoặc đọc dữ liệu trái phép nếu có quyền. Nó cũng vẫn có thể làm cạn CPU hoặc RAM nếu các controller đó không được giới hạn phù hợp. Cần phối hợp CPU, memory, PIDs, process security context và quyền API.

## 6. Quan sát cgroups an toàn trên Linux lab

**Điều kiện:** Máy ảo hoặc máy Linux dành riêng cho học tập, dùng cgroup v2, systemd và có quyền quản trị. Không thực hành tạo quá tải, thử OOM hoặc thử tạo hàng loạt tiến trình trên node production. Các lệnh dưới đây tạo một transient scope để **đọc** thông số giới hạn; không chạy fork bomb hay cố tình làm cạn RAM.

### 6.1. Preflight

```bash
stat -fc %T /sys/fs/cgroup
cat /proc/self/cgroup
command -v systemd-run
```

Nếu kết quả lệnh đầu không phải `cgroup2fs`, hãy dừng phần hướng dẫn kiểm tra file v2 và chuyển sang hướng dẫn tương ứng hệ thống của bạn. Nếu máy không dùng systemd hoặc tài khoản không được phép tạo scope, có thể chuyển sang phần Docker/Kubernetes bên dưới.

### 6.2. Tạo một scope có giới hạn và đọc giá trị

```bash
# Chạy trong VM lab được phép; quyền sudo có thể cần thiết.
sudo systemd-run --scope \
  -p CPUQuota=50% \
  -p MemoryMax=256M \
  -p TasksMax=64 \
  /bin/sh -c '
    echo "Membership:"
    cat /proc/self/cgroup
    cg=$(cut -d: -f3 /proc/self/cgroup)
    for f in cpu.max cpu.stat memory.max memory.current memory.events pids.max pids.current pids.events; do
      path="/sys/fs/cgroup$cg/$f"
      if [ -f "$path" ]; then
        echo "--- $f ---"
        cat "$path"
      else
        echo "$f: không thấy ở góc nhìn mount hiện tại"
      fi
    done
  '
```

Trong systemd, `CPUQuota=50%` có nghĩa ngân sách CPU tương đương **50% của một CPU logic**, không phải 50% tổng số CPU của cả máy. `MemoryMax=256M` và `TasksMax=64` tương ứng với giới hạn bộ nhớ và số task của scope. systemd chuyển các thuộc tính này thành cấu hình cgroup; giá trị đọc được có thể khác cách biểu diễn đầu vào vì chuyển đơn vị, làm tròn và cấu trúc cây.

**Trường hợp đường dẫn không xuất hiện:** Cgroup namespace/mount namespace có thể làm đường dẫn trong `/proc/self/cgroup` không khớp trực tiếp với mount `/sys/fs/cgroup` nhìn từ tiến trình. Điều này không chứng minh không có giới hạn; dùng `systemctl show`/`systemd-cgls` của host được phép hoặc công cụ runtime tương ứng để xác nhận.

### 6.3. Cách hiểu kết quả

1. `cpu.max` có quota hữu hạn gần tỷ lệ `0,5` khi quy ra CPU tương đương.
2. `memory.max` gần **268.435.456 bytes** (256 MiB) nếu systemd diễn giải đơn vị `M` theo quy ước nhị phân; kiểm tra giá trị thực tế thay vì đoán.
3. `pids.max` biểu thị giới hạn task mà systemd đặt cho scope.
4. `memory.current` và `pids.current` nhỏ vì scope chỉ thực thi shell và vài lệnh đọc.
5. Cgroup cha có thể đặt ngưỡng thấp hơn hoặc các chính sách khác, vì vậy scope chưa chắc có mọi khả năng tài nguyên từ hệ thống host.

**Dọn dẹp:** Transient scope thường kết thúc khi lệnh trong scope thoát và các tiến trình của nó kết thúc. Nếu bạn thay lệnh bằng một server chạy lâu, cần dừng server/scope theo quy trình lab. Không chỉnh sửa cây cgroup của kubelet/systemd bằng tay để “dọn” vì có thể phá vỡ việc quản lý tài nguyên.

### 6.4. Bài thực hành mở rộng bằng quan sát

Ở hai lần lấy mẫu cách nhau một khoảng hoạt động có kiểm soát, ghi lại:

| Chỉ số | Mẫu A | Mẫu B | Chênh lệch | Câu hỏi |
|---|---:|---:|---:|---|
| `cpu.stat: usage_usec` | … | … | … | Nhóm thực dùng bao nhiêu CPU? |
| `cpu.stat: nr_throttled` | … | … | … | Có tăng trong đợt chạy không? |
| `memory.current` | … | … | … | Bộ nhớ có xu hướng tăng? |
| `memory.events: high` | … | … | … | Có áp lực/thu hồi vì memory.high? |
| `memory.events: oom_kill` | … | … | … | Có tiến trình bị OOM killer kết liễu? |
| `pids.current` | … | … | … | Có tăng số task/threads? |
| `pids.events: max` | … | … | … | Có task creation bị từ chối? |

Lấy số liệu từ **cùng một cgroup** và xác định khoảng thời gian. Nếu scope tự kết thúc rồi tạo scope khác, các bộ đếm không thể so sánh như cùng một vòng đời workload.

## 7. Docker: ánh xạ lựa chọn runtime sang cgroups

Docker Engine cho phép khai báo giới hạn tài nguyên bằng các cờ tương ứng. Với môi trường cgroup v2, runtime có thể ánh xạ lựa chọn đó sang các file `cpu.*`, `memory.*`, `pids.*` của cgroup. Đường dẫn và cách cấu hình thực tế phụ thuộc engine, runtime, rootless mode và hệ điều hành.

| Docker run | Ý nghĩa kỳ vọng | File cgroup v2 có liên quan |
|---|---|---|
| `--cpus=0.5` | Giới hạn ngân sách CPU tương đương khoảng nửa CPU logic | `cpu.max` |
| `--cpu-shares=512` | Điều chỉnh ưu tiên chia CPU tương đối (không phải quota) | Thường liên quan weight, ánh xạ tùy runtime |
| `--memory=256m` | Hard memory limit khoảng 256 MiB theo cách biểu diễn Docker | `memory.max` |
| `--memory-swap` | Điều khiển tổng memory/swap theo semantics Docker; cần hiểu cờ liên quan | `memory.swap.max` và các cấu hình khác |
| `--pids-limit=64` | Giới hạn tối đa task/PID trong container | `pids.max` |

**Ví dụ minh họa:** dùng image chẩn đoán đã kiểm duyệt của tổ chức, thay digest giả bằng digest thật trước khi chạy:

```bash
docker run --rm \
  --cpus=0.5 \
  --memory=256m \
  --pids-limit=64 \
  --network=none \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_REVIEWED_DIGEST \
  sh -c '
    cat /proc/self/cgroup
    for f in cpu.max memory.max pids.max; do
      echo "--- $f ---"
      cat "/sys/fs/cgroup/$f" 2>/dev/null || true
    done
  '
```

Lệnh giả định image có shell và `cat`, Docker host hỗ trợ cgroup v2 và các file được mount để đọc. Trong cgroup namespace riêng, root của `/sys/fs/cgroup` trong container thường đại diện cgroup của chính container, nhưng cần xác minh theo cấu hình runtime. Các cờ `--network=none` và `--read-only` là biện pháp giới hạn bổ sung, không trực tiếp thay thế CPU/memory/PIDs controller.

**Không dùng cờ container để thay đổi giới hạn nhóm do kubelet quản lý** trong một cluster Kubernetes. Với workload Kubernetes, sửa resource manifest và chính sách node qua hệ thống quản lý phù hợp.

## 8. Kubernetes: requests, limits, QoS và PID limit

Kubernetes sử dụng cgroups qua kubelet/container runtime để thực thi nhiều giới hạn tài nguyên. Tuy vậy, **resource request** và **resource limit** có mục đích khác nhau.

### 8.1. Requests và limits

| Khái niệm | Khi nào quan trọng? | Ý nghĩa |
|---|---|---|
| `requests.cpu` | Khi scheduler chọn node và khi chia CPU giữa workload | Mức CPU đề nghị để scheduler tính năng lực và phân chia ưu tiên; **không phải giới hạn trên** |
| `limits.cpu` | Khi container đang chạy | Thường được runtime thực thi bằng CPU quota và có thể gây **throttling** |
| `requests.memory` | Khi scheduler xét đủ tài nguyên, chính sách QoS/eviction | Lượng bộ nhớ được dự kiến cho workload, **không phải lượng RAM cấp sẵn cố định** |
| `limits.memory` | Khi container dùng bộ nhớ | Hard memory limit có thể làm kernel OOM kill nếu không thu hồi được |
| `pids.max` của cgroup Pod | Khi Pod tạo process/thread | Thường do giới hạn PID cấp kubelet/node quyết định; không có trường tài nguyên `limits.pids` tiêu chuẩn trong spec container |

Tình huống thường gặp: một container có `requests.cpu=250m` và `limits.cpu=500m`. Kubernetes scheduler tính khoảng 0,25 CPU theo request; khi chạy, cgroup có thể giới hạn container khoảng 0,5 CPU theo quota. Không nên nhầm rằng request 250m làm CPU bị chặn ở 250m.

Tương tự, `requests.memory=128Mi` và `limits.memory=256Mi` không có nghĩa container luôn có 128 MiB vật lý được giữ riêng, hoặc có thể tiếp tục cấp phát an toàn sau 256 MiB.

### 8.2. Deployment minh họa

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
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          # Cần thay placeholder bằng digest SHA-256 hợp lệ, đã kiểm duyệt.
          image: registry.example.com/apps/inventory-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

Trong ví dụ:

- **CPU limit 500m** tương đương ngân sách trung bình khoảng nửa CPU logic theo cơ chế quota thông thường, có thể gây throttling nếu ứng dụng xử lý đồng thời cao.
- **Memory limit 256Mi** là giới hạn cứng được runtime cố gắng thực thi qua controller bộ nhớ; khi bị OOM, container có thể bị kết thúc và được khởi động lại theo quy tắc Pod/controller.
- Các trường security context giảm một số quyền runtime, nhưng không do cgroup cung cấp.
- Ví dụ **chưa có liveness/readiness probe, volume, secret hay service**. Cần bổ sung theo kiến trúc khi triển khai thật.
- Do request và limit khác nhau, workload thông thường thuộc QoS **Burstable** (giả định chỉ có container này và không có các cơ chế đặc thù khác). QoS không nên được xem là thước đo bảo mật.

### 8.3. Kubernetes QoS giúp gì?

Kubernetes thường phân loại Pod theo yêu cầu và giới hạn CPU/memory:

| QoS | Tình huống điển hình | Liên hệ với tài nguyên |
|---|---|---|
| `Guaranteed` | Mọi container có request CPU/memory **bằng** limit tương ứng và đủ các giá trị theo quy tắc QoS | Có ưu tiên xử lý eviction tốt hơn một số lớp khác trong nhiều tình huống; vẫn có thể gặp OOM hoặc node failure |
| `Burstable` | Có ít nhất một request CPU hoặc memory, nhưng không đáp ứng điều kiện Guaranteed | Có thể sử dụng vượt request nếu còn tài nguyên, trong phạm vi limit nếu có |
| `BestEffort` | Không khai báo request hoặc limit CPU/memory | Ít thông tin reservation; nhạy cảm hơn với tranh chấp/eviction |

Thứ tự xử lý khi node chịu áp lực phụ thuộc QoS, mức sử dụng so với request, eviction policy, `priorityClass` và tình trạng cụ thể; không có đảm bảo “Guaranteed không bao giờ bị kill”.

### 8.4. Giới hạn PID của Pod

Kubernetes **không có trường chuẩn** tương đương:

```yaml
# ĐOẠN SAU LÀ VÍ DỤ SAI, KHÔNG ÁP DỤNG:
resources:
  limits:
    pids: 64
```

Việc giới hạn số task cho **mỗi Pod** thường do kubelet/node vận hành đặt qua cấu hình như `podPidsLimit`. Tùy cluster/phiên bản, hệ thống quản lý hoặc nhà cung cấp có thể expose cách cấu hình khác nhau. Đây là **chính sách nền tảng**, không phải thuộc tính độc lập của `resources.limits` tiêu chuẩn cho container.

```yaml
# Minh họa một phần KubeletConfiguration do quản trị viên node quản lý.
# Đây KHÔNG phải manifest Pod để kubectl apply.
podPidsLimit: 128
```

Đặt `podPidsLimit` cần tính đến tổng số task/threads của tất cả container trong Pod, sidecar, trình giám sát và các đợt tăng tải. Một giới hạn quá thấp có thể khiến container không tạo được thread cần thiết dù CPU và RAM còn.

Ngoài giới hạn theo Pod, nền tảng còn cần quản lý tài nguyên và ngưỡng tài nguyên của **node**, vì nhiều Pod có thể cùng tạo task trong ngân sách host. Kubelet có cơ chế xử lý **PID pressure** ở mức node; cần giám sát và có chính sách phù hợp thay vì dựa chỉ vào một Pod.

## 9. Kiểm tra cgroup và sự cố trên Kubernetes

### 9.1. Đọc tình trạng Pod bằng các lệnh không thay đổi cấu hình

```bash
# Xem request/limit và sự kiện cụ thể của Pod.
kubectl describe pod inventory-api-EXAMPLE -n inventory

# Xem trạng thái, số lần restart và lý do lần dừng trước.
kubectl get pod inventory-api-EXAMPLE -n inventory -o yaml

# Xem số liệu hiện tại nếu có metrics API/metrics-server.
kubectl top pod inventory-api-EXAMPLE -n inventory --containers

# Xem trạng thái áp lực ở cấp node.
kubectl describe node NODE_NAME
```

Thay các placeholder bằng tên hợp lệ. `kubectl top` hiển thị số liệu theo nguồn metrics được cấu hình, **không nhất thiết trùng từng byte với `memory.current`** và cũng không cung cấp đầy đủ các bộ đếm CPU throttling, OOM hay PID. Những bộ đếm này thường cần runtime/container monitoring hoặc node-exporter/cAdvisor/telemetry tương ứng.

### 9.2. Chẩn đoán theo triệu chứng

| Triệu chứng | Giả thuyết ưu tiên | Bằng chứng hữu ích | Hướng xử lý |
|---|---|---|---|
| API p99 tăng dù node còn CPU | CPU quota quá thấp hoặc contention ở cha | `cpu.max`, delta `nr_throttled`, throughput, latency | Đo tải và điều chỉnh concurrency/limit/request nếu hợp lý |
| Container lặp restart, có `OOMKilled` | Chạm hard memory limit, leak hoặc spike bộ nhớ | `memory.current`, `memory.events`, heap profile, event Pod | Sửa nguyên nhân, chỉnh limit theo đo đạc, kiểm tra retry/restart |
| Pod `Evicted`, node báo `MemoryPressure` | Node thiếu bộ nhớ, chính sách eviction kích hoạt | Node conditions, events, Pod requests, mức dùng node | Phân tích phân bổ node, request, priority, autoscale/capacity |
| Process/thread mới lỗi `EAGAIN` | PIDs controller chạm limit hoặc giới hạn task khác | `pids.current`/`pids.max`/`pids.events`, số thread, log runtime | Sửa tạo luồng bất thường, chọn giới hạn phù hợp |
| Pod bị từ chối lập lịch (Pending) | Request vượt tài nguyên có thể cấp trên node | Scheduler events, node allocatable, Pod requests | Điều chỉnh request/capacity/placement |
| Node vừa báo `PIDPressure` | Tổng task trên node gần ngưỡng vận hành | Node events, process count, Pod owners, pids controller | Khoanh vùng workload tăng task, cô lập/cập nhật chính sách |

Không nên xem từng chỉ số là bằng chứng độc lập tuyệt đối. Ví dụ Pod `Pending` có thể do taints, affinity, quota hoặc nguyên nhân khác; chỉ kết luận thiếu tài nguyên khi **event của scheduler** xác nhận.

### 9.3. Phân biệt ba dạng giới hạn trong cùng incident

Giả sử một worker phục vụ xử lý ảnh có:

- `requests.cpu: 500m`, `limits.cpu: 1000m`.
- `requests.memory: 256Mi`, `limits.memory: 512Mi`.
- Giới hạn task theo Pod của node là 128.

Khi worker nhận nhiều job cùng lúc:

1. **CPU:** quá nhiều công việc tính toán có thể gây throttle nếu tổng thời gian CPU vượt ngân sách cgroup, dù RAM chưa đầy.
2. **Memory:** nhiều ảnh được giữ cùng lúc làm tăng `memory.current`; nếu vượt `memory.max` và reclaim không đủ, có thể OOM kill.
3. **PIDs:** thư viện tạo một thread cho mỗi job có thể đạt `pids.max` trước cả khi chạm CPU hoặc memory; việc sinh thread mới thất bại.

Ba tình huống có cách sửa khác nhau. “Tăng memory limit” không giải quyết PID exhaustion. “Thêm replica” có thể chuyển bớt tải nhưng cũng làm tăng tổng task, RAM và chi phí node; cần xem cân bằng tổng thể.

## 10. Rủi ro bảo mật: DoS và giới hạn vùng ảnh hưởng

Cgroups hữu ích đối với **availability**, một trụ cột bảo mật. Mô hình đe dọa nên xét các đường gây cạn tài nguyên:

| Tác nhân/điểm vào | Kịch bản | Ảnh hưởng nếu thiếu giới hạn | Vai trò của cgroups |
|---|---|---|---|
| Người dùng gửi yêu cầu tốn tính toán | Nhiều request buộc ứng dụng tính toán CPU liên tục | Làm nghẽn node và chậm workload khác | CPU quota/weight giảm mức chiếm CPU nhưng không lọc request |
| Payload kích hoạt cấp phát lớn | Parse dữ liệu lớn hoặc memory leak | Cạn RAM, kích hoạt OOM trên node | Memory limit khoanh vùng, nhưng có thể làm chính dịch vụ bị kill |
| Đường tạo worker/thread không giới hạn | Một request tạo nhiều task | Cạn PID slots và scheduler resources | PIDs limit ngăn vượt ngưỡng nhóm, ứng dụng có thể bị từ chối tạo task |
| Build job chạy mã không tin cậy | Tác vụ build tải nặng hoặc tạo process hàng loạt | Ảnh hưởng CI runner/workload khác | Cgroups cô lập ngân sách tài nguyên của runner/job |
| Sidecar lỗi trong Pod | Sidecar tiêu thụ RAM/CPU ngoài dự kiến | Ảnh hưởng container chính/Pod/node | Giới hạn theo container và tổng cấp cha giúp thu hẹp tác động |

**Cgroups không ngăn mọi DoS:** một workload có thể gửi quá nhiều request ra database, khóa hàng trong DB, làm nghẽn băng thông hoặc spam API bên ngoài dù bản thân vẫn dưới CPU/RAM/PID limits. Phải kết hợp admission/validation, timeout, rate limit, quota ứng dụng, network policy, circuit breaker và chính sách hạ tầng.

### 10.1. Giới hạn cgroups cũng có thể bị lạm dụng

Một quota quá chặt là một nguyên nhân tự gây DoS. Ví dụ giới hạn CPU cực thấp khiến ứng dụng không xử lý được health probe đúng hạn, dẫn đến restart và hiệu ứng dây chuyền. Memory limit sát mức sử dụng thường ngày làm workload OOM khi có traffic spike hợp lệ.

Vì vậy, giới hạn phải dựa trên:

- Đo tải thực tế, mức sử dụng trung bình, p95/p99 và đỉnh theo chu kỳ.
- Số worker/thread, concurrency, GC, page cache, memory spike, sidecar.
- SLA/độ trễ và khả năng phục hồi của ứng dụng.
- Năng lực node, overcommit, autoscaling và chính sách eviction.
- Rủi ro khi workload bị khai thác và khả năng ảnh hưởng tenant khác.

Mục tiêu không phải đặt tất cả limits nhỏ nhất, mà là **định nghĩa ngân sách an toàn, phù hợp hiệu năng và có thể quan sát**.

### 10.2. Không để workload tự thay giới hạn

Trên máy dùng systemd/kubelet, việc cấp quyền ghi trực tiếp vào `/sys/fs/cgroup` có thể cho phép tiến trình thay đổi hoặc can thiệp cây cgroup tùy ủy quyền thực tế. Không nên mount cgroup filesystem với quyền ghi rộng cho workload không tin cậy.

Áp dụng nguyên tắc:

- Không chạy container `privileged` chỉ để truy cập cgroup.
- Không cấp `CAP_SYS_ADMIN` hoặc quyền host không cần thiết.
- Dùng runtime/kubelet/systemd làm chủ vòng đời và phân phối controller, thay vì sửa file cgroup bằng tay.
- Giới hạn quyền quản trị API có thể thay resources của workload; audit thay đổi Pod/Deployment và cấu hình node.
- Phân tách runner CI cho code chưa tin cậy, kết hợp resource limits, timeout và cách ly network/credential.

Cgroups có thể hạn chế tác động của workload bị chiếm, nhưng nếu kẻ tấn công được cấp quyền quản lý host hoặc kernel, giới hạn nhóm không còn là tuyến phòng thủ độc lập đáng tin.

## 11. Quy trình phối hợp DevSecOps

Phạm vi mô-đun bao gồm thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry, giới hạn quyền Linux, secrets, chính sách Kubernetes, runtime monitoring và ứng phó sự cố. Cgroups là một mắt xích của **bảo vệ runtime**, cần được quản trị xuyên các bước:

| Vai trò | Trách nhiệm liên quan cgroups | Bằng chứng cần có |
|---|---|---|
| **Lập trình viên** | Ước lượng CPU/memory/thread theo tải, đặt request/limit hợp lý, giảm vòng lặp/leak/concurrency bất thường | Load test, heap/thread profile, manifest, PR khắc phục |
| **Nhóm nền tảng / SRE** | Cấu hình kubelet, runtime, cgroup driver, PID limit, quota/LimitRange, node capacity, telemetry và chính sách eviction | Kubelet config có phiên bản, node metrics, runbook, policy tests |
| **Nhóm bảo mật / SOC** | Đưa DoS/resource exhaustion vào threat model, xác định baseline, theo dõi bất thường và ngoại lệ, phối hợp ứng phó khi bị khai thác | Phát hiện có owner, policy, alert, incident timeline |

Các yêu cầu nên được đưa vào pipeline phát hành:

1. **Trước merge:** review cấu hình resources trong manifest/Helm, nhu cầu số thread, cách xử lý OOM/retry; scan code và dependency.
2. **Build và registry:** tạo image, SBOM, scan, ký và liên kết image digest để xác định chính xác workload đang chạy khi có sự cố.
3. **Admission:** kiểm tra container khai báo requests/limits phù hợp policy; chặn privileged và các quyền host không hợp lệ theo baseline.
4. **Runtime:** thu thập delta throttling, mức dùng memory so limit, OOM/restarts, PID count và sự kiện node.
5. **Incident:** truy ngược Pod → image digest → commit → owner; xử lý nguyên nhân, phát hành bản vá và xác minh cải thiện.

### 11.1. Ví dụ playbook khi một Pod bị OOMKilled liên tục

1. **Lấy bằng chứng:** ghi timestamp, Pod/container, image digest, request/limit, restart reason, `memory.events` và log ứng dụng trước lúc dừng.
2. **Khoanh vùng tác động:** xác định cùng image/phiên bản có xuất hiện ở các Pod khác không; có node memory pressure hay không.
3. **Xác định nguyên nhân:** heap tăng liên tục, spike tải, sidecar, buffer không giới hạn, bộ nhớ native/GC, thay đổi dependency.
4. **Giảm thiểu có kiểm soát:** giảm concurrency, áp rate limit, sửa leak, tạm điều chỉnh giới hạn trong ngân sách node nếu được phê duyệt; theo dõi node và rollout.
5. **Khắc phục bền vững:** sửa code/config; load test; rebuild và scan image; triển khai bằng digest; xác nhận `memory.events`, restart và latency ổn định.
6. **Rút kinh nghiệm:** cập nhật baseline requests/limits, cảnh báo và quy trình đánh giá thay đổi tải.

Không xóa chứng cứ tùy tiện khi nghi ngờ workload bị khai thác; phối hợp bảo mật và nền tảng để lưu telemetry/log cần cho điều tra trước khi thay container.

## 12. Theo dõi chỉ số và đặt cảnh báo đúng mục đích

Một dashboard hữu ích kết hợp **mức sử dụng, sự kiện giới hạn và hiệu năng ứng dụng**:

| Tín hiệu | Câu hỏi thực tế | Cách đọc thận trọng |
|---|---|---|
| CPU usage, `cpu.max` | Workload dùng bao nhiêu phần quota? | Usage cao không tự chứng minh bottleneck nếu latency tốt |
| Delta `nr_throttled` và `throttled_usec` | Có CPU throttling lặp lại không? | Nên đọc cùng p95/p99, workload concurrency và CPU pressure |
| `memory.current` so với `memory.max` | Còn biên bộ nhớ không? | Xem thêm memory.stat, cache, biến động peak |
| Delta `memory.events.high/max/oom_kill` | Có reclaim/throttle/kill do memory? | Kiểm tra nguyên nhân và phạm vi cgroup đang đo |
| `pids.current` so với `pids.max` | Có tiến sát giới hạn task? | Bao gồm threads, không chỉ process ở `ps` |
| Delta `pids.events.max` | Có tạo task bị từ chối? | Đọc cùng log runtime và nhu cầu concurrency |
| Node `MemoryPressure`/`PIDPressure` | Tổng node có gặp áp lực không? | Không quy kết toàn bộ cho Pod có mức dùng cao nhất |
| Application latency, error rate, restart count | Người dùng có bị ảnh hưởng? | Liên hệ với cgroup events trước khi quyết định |

**Đặt cảnh báo dựa trên tốc độ thay đổi và tác động**, ví dụ cgroup liên tục bị throttle kèm độ trễ tăng, hoặc OOMKilled mới xuất hiện. Cảnh báo chỉ dựa vào CPU usage “cao” trong một khoảng ngắn có thể tạo nhiễu cho các workload tính toán hợp lệ.

## 13. Tình huống thực tế thường gặp

### Tình huống A — CPU 500m nhưng ứng dụng vẫn chạy trên nhiều core

Một process pool gồm bốn worker có quota CPU khoảng 500m. Khi bắt đầu xử lý đồng thời, `top` trên node cho thấy các thread có lúc chạy trên nhiều CPU. Nhóm phát triển cho rằng limit không hoạt động.

**Giải thích:** Quota tính tổng thời gian CPU theo chu kỳ, không cố định nhóm vào đúng nửa một CPU vật lý. Nhiều thread có thể chạy song song trong thời gian ngắn rồi tiêu hết quota. Cần xem `cpu.max` và delta `nr_throttled`, không kết luận từ số CPU đang thấy ở một thời điểm.

**Hướng xử lý:** Đo throughput/latency và concurrency; tối ưu xử lý, chọn quota phù hợp tải và ngân sách node.

### Tình huống B — RAM của Pod thấp nhưng OOMKilled

Dashboard hiển thị working set chưa sát 256Mi nhưng container bị `OOMKilled`.

**Giải thích có thể:** Dashboard lấy mẫu chậm, giá trị chỉ là working set, ứng dụng có spike ngắn, số liệu tổng hợp từ nguồn khác hoặc memory accounting bao gồm loại bộ nhớ không được phản ánh giống biểu đồ. Cần đọc event, memory controller data và profile đúng thời điểm.

**Hướng xử lý:** Thu thập `memory.events`, peak nếu có, log, heap/native memory, kiểm tra limit ở cgroup cha và tải thực tế. Không tự tăng limit khi chưa đánh giá nguyên nhân.

### Tình huống C — Lỗi “cannot create thread” dù còn RAM

Một server có 20 process nhưng mỗi process tạo nhiều thread. `pids.current` gần chạm `pids.max=128` và `pids.events` tăng.

**Giải thích:** PIDs controller đếm task, bao gồm thread. Số process nhìn thấy ở mức ứng dụng không đại diện tổng task của cả cgroup.

**Hướng xử lý:** Điều chỉnh thread pool, kiểm tra rò rỉ thread hoặc cấu hình runtime, rồi đặt giới hạn có headroom; không bật `max` vô hạn như một cách sửa mặc định.

### Tình huống D — Pod bị Evicted nhưng không hề vượt memory limit

Node gặp `MemoryPressure` và kubelet evict một Pod Burstable đang dùng nhiều hơn request, dù chưa tới hard limit.

**Giải thích:** Eviction vì tổng sức ép node khác với OOM trong cgroup. Scheduler và kubelet dùng requests, priority, QoS và chính sách eviction cho những quyết định liên quan node.

**Hướng xử lý:** Xem node allocatable, requests, thực dùng, overcommit, priority và capacity; sửa phân bổ hoặc mở rộng node phù hợp thay vì chỉ điều chỉnh memory limit một Pod.

## 14. Bài tập tự kiểm tra

### Bài tập 1 — Tính quota CPU

Một nhóm có:

```text
cpu.max = 75000 100000
```

1. Nhóm được cấp ngân sách CPU tương đương bao nhiêu CPU logic?
2. Nếu nhóm có bốn thread chạy đồng thời, nó có thể bị throttle sớm hơn 75 ms thời gian đồng hồ không?
3. Weight cao có giúp nhóm vượt quota cứng của chính nó không?

**Gợi ý đáp án:** `75000/100000=0,75` CPU tương đương. Nhiều thread có thể dùng hết quota nhanh. Weight không cho phép vượt hard CPU quota.

### Bài tập 2 — Đọc các sự kiện

Hai lần lấy mẫu trên cùng một container cgroup:

| Chỉ số | Lần A | Lần B |
|---|---:|---:|
| `cpu.stat: nr_throttled` | 120 | 145 |
| `memory.events: high` | 2 | 15 |
| `memory.events: oom_kill` | 0 | 0 |
| `pids.current` | 40 | 45 |
| `pids.max` | 64 | 64 |
| `pids.events: max` | 0 | 0 |

Hãy phân biệt **điều đã quan sát được** và **điều chưa thể kết luận**. Ví dụ `nr_throttled` tăng 25 và `high` tăng 13, nhưng không thể khẳng định có memory OOM kill hoặc pids limit đã bị chạm. Cần thêm latency, memory usage, thời gian lấy mẫu và workload behavior.

### Bài tập 3 — Requests khác limits

Một Deployment có 3 replica, mỗi container đặt `requests.cpu=200m`, `limits.cpu=1000m`, `requests.memory=256Mi`, `limits.memory=512Mi`.

1. Tổng **requests** CPU/memory mà scheduler cần tính cho ba replica (bỏ qua overhead/sidecar) là bao nhiêu?
2. Tổng CPU limit tương đương tối đa của ba container là bao nhiêu?
3. Ba container có chắc chắn được chạy đồng thời ở mức CPU limit không?
4. Nếu node thiếu RAM, một replica dùng 400Mi có thể bị Evicted khi chưa đạt 512Mi không?

**Gợi ý đáp án:** Scheduler tính tổng 600m CPU và 768Mi memory. Tổng CPU limit là 3000m; đó không phải cam kết node có đủ CPU. Pod có thể bị Evicted vì node pressure tùy điều kiện.

### Bài tập 4 — Threat modeling tài nguyên

Một API nhận file từ bên ngoài, giải nén và chạy thư viện xử lý dữ liệu. Kẻ tấn công có thể gửi nhiều file nhỏ chứa dữ liệu giải nén rất lớn. Mỗi request tạo thêm thread.

Hãy lập bảng:

| Tài sản cần bảo vệ | Đường tấn công | Giới hạn cgroup phù hợp | Kiểm soát ngoài cgroup | Cách kiểm chứng |
|---|---|---|---|---|
| CPU node | … | … | … | … |
| RAM node | … | … | … | … |
| Task slots/PIDs | … | … | … | … |
| Dữ liệu dịch vụ khác | … | … | … | … |

**Gợi ý:** CPU/memory/pids limits giảm vùng ảnh hưởng, nhưng ứng dụng vẫn cần hạn mức kích thước dữ liệu sau giải nén, thời gian xử lý, giới hạn concurrency, queue/backpressure, xác thực và rate limit.

### Bài tập 5 — Nhận diện giới hạn sai

Đánh giá các phát biểu sau:

1. “Container có memory limit thì không thể bị DoS.”
2. “CPU request 250m đồng nghĩa kernel chỉ cho container dùng 250m CPU.”
3. “`pids.max` đếm process nhưng không đếm thread.”
4. “Nếu `cpu.weight` gấp đôi thì workload được gấp đôi CPU ở mọi thời điểm.”
5. “Pod được cấu hình resources.limits.pids như CPU/memory.”
6. “Không có `OOMKilled` thì chắc chắn không có memory pressure.”

**Đáp án định hướng:** Cả sáu phát biểu đều không đúng dưới dạng khẳng định chung. Giới hạn tài nguyên là từng lớp kiểm soát cụ thể; muốn kết luận cần xác định cơ chế, cấp cgroup, trạng thái node và số liệu thực tế.

## 15. Tiêu chí hoàn thành kiến thức và thực hành

Một người học được xem là nắm nội dung khi có thể:

- Giải thích được **namespaces tách khung nhìn** và **cgroups điều tiết tài nguyên**.
- Xác định hệ thống dùng cgroup v1 hay v2 trước khi đọc controller file.
- Tính được số CPU tương đương từ `cpu.max` và phân biệt quota với weight.
- Phân biệt `memory.high`, `memory.max`, memory usage và OOM event.
- Giải thích `pids.max` áp dụng cho task/threads, không chỉ PID process cấp ứng dụng.
- Đọc `resources.requests` và `resources.limits` trên Pod để phân tích scheduler và runtime.
- Biết PID limit Pod là cấu hình nền tảng/kubelet theo môi trường, không dùng trường giả `limits.pids`.
- Lập giả thuyết dựa trên delta throttling/OOM/PIDs, xác minh bằng event, log, cgroup stats và hiệu năng.
- Thiết kế limits đủ giảm rủi ro resource exhaustion nhưng không phá vỡ workload hợp lệ.
- Gắn quyết định về tài nguyên với đúng owner trong quá trình build, deploy, giám sát và ứng phó sự cố.

## Tài liệu tham khảo

- [Linux kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): định nghĩa controller, `cpu.max`/`cpu.weight`, `memory.*` và `pids.*`.
- [Linux manual — cgroups(7)](https://man7.org/linux/man-pages/man7/cgroups.7.html): mô hình cgroup, tiến trình và phân cấp.
- [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html): `CPUQuota`, `MemoryMax` và `TasksMax`.
- [Docker — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): các cờ CPU, memory và PIDs trong runtime.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): request/limit và cách áp dụng tài nguyên.
- [Kubernetes — Process ID Limits and Reservations](https://kubernetes.io/docs/concepts/policy/pid-limiting/): giới hạn PID ở cấp Pod và node.
- [Kubernetes — Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/): hiện tượng Pod eviction khi node thiếu tài nguyên.

**Thông điệp chính:** Cgroups biến CPU, bộ nhớ và số task thành các ngân sách có thể quản lý cho nhóm tiến trình. Trong bảo mật container, giới hạn đó giúp thu hẹp ảnh hưởng của lỗi và tấn công làm cạn tài nguyên, nhưng chỉ hữu ích khi được đo đúng, đặt hợp lý, thực thi đúng cấp cgroup và kết hợp với các kiểm soát ứng dụng, kernel và Kubernetes.
