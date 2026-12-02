# Quan sát namespaces và cgroups của một container từ máy chủ Linux

> **Chương:** Cơ chế cô lập bằng Linux namespaces và cgroups

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Để vận hành container an toàn, cần biết cách kiểm tra những cơ chế cô lập đang thực sự được kernel áp dụng.

Từ máy chủ Linux, người quản trị có thể xác định tiến trình chính của container, xem các namespace mà tiến trình tham gia, đối chiếu chúng với namespace của host, đọc đường dẫn cgroup và kiểm tra các giới hạn CPU, bộ nhớ, PID và I/O. Các thao tác này giúp xác minh cấu hình thực tế, điều tra lỗi mạng hoặc filesystem, phân tích mức sử dụng tài nguyên và tìm nguyên nhân container ảnh hưởng đến host.

Bài viết sử dụng Docker trên Linux làm ví dụ. Những khái niệm về `/proc`, namespace và cgroup cũng áp dụng cho container được tạo bởi các runtime khác, dù cách đặt tên cgroup và công cụ quản lý có thể khác.

## 1. Phân biệt namespace và cgroup khi quan sát từ host

Namespace và cgroup đều do Linux kernel quản lý, nhưng cung cấp hai loại thông tin khác nhau.

**Namespace** xác định phạm vi nhìn thấy và định danh tài nguyên của tiến trình. Một tiến trình có thể tham gia PID namespace, network namespace, mount namespace, user namespace và các namespace khác. Host có thể xem namespace của tiến trình qua các liên kết trong `/proc/<PID>/ns/`.

**Cgroup** xác định nhóm tiến trình được kernel theo dõi và áp dụng giới hạn tài nguyên. Host có thể xem tiến trình thuộc cgroup nào qua `/proc/<PID>/cgroup`, sau đó đọc các tệp điều khiển và thống kê trong hệ thống phân cấp cgroup được mount, thường là `/sys/fs/cgroup/`.

| Cơ chế | Câu hỏi cần trả lời | Nguồn quan sát phổ biến |
|---|---|---|
| PID namespace | Tiến trình có PID nào trong container và host? | `/proc/<PID>/status`, `/proc/<PID>/ns/pid` |
| Network namespace | Tiến trình dùng network stack nào? | `/proc/<PID>/ns/net`, `lsns`, `nsenter` |
| Mount namespace | Tiến trình nhìn thấy cây mount nào? | `/proc/<PID>/ns/mnt`, `findmnt`, `nsenter` |
| User namespace | UID/GID được ánh xạ ra sao? | `/proc/<PID>/ns/user`, `uid_map`, `gid_map` |
| Cgroup | Tiến trình thuộc nhóm tài nguyên nào? | `/proc/<PID>/cgroup` |
| Giới hạn tài nguyên | CPU, memory, PID và I/O được giới hạn thế nào? | Tệp điều khiển trong cgroup filesystem |

Điểm quan trọng là **một container không nhất thiết sở hữu độc quyền mọi namespace**. Container có thể chia sẻ network namespace hoặc một namespace khác với container cùng Pod hay với host, tùy cấu hình. Vì vậy, cần quan sát từng tiến trình và từng loại namespace thay vì suy luận rằng mọi tài nguyên đều được tách riêng.

## 2. Xác định tiến trình container từ máy chủ

Các công cụ namespace và cgroup trên host thường cần PID host của tiến trình ứng dụng. Với Docker, trường `State.Pid` trong kết quả inspect cung cấp PID host của tiến trình chính trong container.

Trước hết, xác định Docker context:

```bash
docker context show
docker info
```

Docker CLI thao tác trên daemon mà context hiện tại trỏ tới. Nếu Docker Engine nằm trên host từ xa, những lệnh đọc `/proc` và `/sys/fs/cgroup` phải chạy trên chính host đó. PID do daemon từ xa trả về không có ý nghĩa khi đem tra cứu trong `/proc` của máy client.

Lấy PID host của container:

```bash
CONTAINER=web-demo
docker inspect --format 'Name={{.Name}} Status={{.State.Status}} PID={{.State.Pid}}' "$CONTAINER"
PID=$(docker inspect --format '{{.State.Pid}}' "$CONTAINER")
printf 'Container host PID: %s\n' "$PID"
```

Nếu container đã dừng, `State.Pid` thường bằng `0`. Không dùng PID này để đọc `/proc`. Có thể kiểm tra trạng thái trước:

```bash
if [ -z "$PID" ] || [ "$PID" = "0" ]; then
  echo "Container chưa có tiến trình đang chạy"
else
  ps -p "$PID" -o pid,ppid,user,stat,comm,args
fi
```

Trên Linux host, tiến trình chính của container là một tiến trình kernel quản lý bình thường. Nó có PID trong PID namespace của container và PID tương ứng trong namespace của host. PID host là đầu mối để tra cứu các liên kết namespace và cgroup.

Có thể xem thông tin PID namespace trong `/proc/<PID>/status`:

```bash
grep -E '^(Name|Pid|PPid|NSpid):' "/proc/$PID/status"
```

Trường `NSpid` thể hiện các PID theo các cấp PID namespace từ namespace ngoài vào namespace trong. Ví dụ, host có thể thấy chuỗi `24871 1`: tiến trình có PID 24871 trong namespace của host và PID 1 trong namespace của container. Giá trị cụ thể phụ thuộc máy đang chạy.

## 3. Xem namespace bằng lsns và /proc

### 3.1. Dùng lsns

`lsns` thuộc bộ công cụ util-linux, hiển thị các namespace hiện có và những tiến trình tham gia. Với PID host của container:

```bash
sudo lsns -p "$PID"
```

Kết quả thường có các cột như `NS`, `TYPE`, `NPROCS`, `PID`, `USER` và `COMMAND`:

- `NS` là định danh namespace, thường được biểu diễn bằng inode.
- `TYPE` cho biết loại namespace như `mnt`, `net`, `pid`, `user` hoặc `uts`.
- `NPROCS` là số tiến trình được công cụ ghi nhận trong namespace.
- `PID` và `COMMAND` giúp xác định tiến trình đại diện trong kết quả.

Có thể giới hạn theo loại namespace:

```bash
sudo lsns -t net -p "$PID"
sudo lsns -t pid -p "$PID"
sudo lsns -t mnt -p "$PID"
```

Nếu `lsns` không được cài đặt, có thể xem trực tiếp các liên kết namespace trong `/proc`.

### 3.2. Đọc các liên kết /proc/PID/ns

Mỗi tiến trình có thư mục `/proc/<PID>/ns/`. Các mục trong đó là liên kết đặc biệt tới namespace mà tiến trình tham gia. Dùng `readlink` để đọc loại và inode:

```bash
for ns in cgroup ipc mnt net pid pid_for_children time user uts; do
  if [ -e "/proc/$PID/ns/$ns" ]; then
    printf '%-18s ' "$ns"
    readlink "/proc/$PID/ns/$ns"
  fi
done
```

Kết quả có dạng như:

```text
cgroup             cgroup:[4026533001]
ipc                ipc:[4026533002]
mnt                mnt:[4026533003]
net                net:[4026533004]
pid                pid:[4026533005]
user               user:[4026531837]
uts                uts:[4026533006]
```

Các số trong ngoặc vuông là ví dụ. Hai tiến trình tham gia cùng một namespace thường có cùng loại namespace và cùng inode. Inode khác nhau cho biết chúng thuộc namespace khác nhau.

Có thể so sánh namespace của container với tiến trình PID 1 trên host:

```bash
for ns in ipc mnt net pid user uts; do
  container_ns=$(stat -Lc '%i' "/proc/$PID/ns/$ns")
  host_ns=$(stat -Lc '%i' "/proc/1/ns/$ns")
  if [ "$container_ns" = "$host_ns" ]; then
    printf '%-6s shared with host (inode %s)\n' "$ns" "$container_ns"
  else
    printf '%-6s separate from host (container=%s host=%s)\n' "$ns" "$container_ns" "$host_ns"
  fi
done
```

Phép so sánh này cho biết tiến trình container có tham gia cùng namespace với tiến trình PID 1 của host hay không. Nó không tự đánh giá namespace đó có an toàn hay không; cần diễn giải kết quả theo yêu cầu của workload.

Nếu inode network namespace giống nhau, tiến trình dùng chung network namespace với host. Nếu khác nhau, tiến trình có network namespace riêng. Tương tự, mount namespace khác nhau thường cho biết tiến trình có góc nhìn mount riêng, nhưng vẫn cần kiểm tra các bind mount và filesystem được đưa vào container.

### 3.3. Đọc ánh xạ UID/GID

Nếu container dùng user namespace, UID/GID bên trong container có thể được ánh xạ sang UID/GID khác trên host. Hai tệp sau thể hiện các dải ánh xạ của tiến trình:

```bash
cat "/proc/$PID/uid_map"
cat "/proc/$PID/gid_map"
```

Mỗi dòng mô tả UID hoặc GID bắt đầu trong namespace, ID bắt đầu tương ứng ở namespace cha và số lượng ID được ánh xạ. Nếu không có ánh xạ riêng hoặc user namespace không được sử dụng theo cách đó, kết quả có thể phản ánh ánh xạ mặc định.

Ví dụ minh họa:

```text
         0     100000      65536
```

Dòng này có nghĩa UID 0 trong user namespace đang xét được ánh xạ sang UID 100000 ở namespace cha, với dải 65536 ID. Khi đó, root trong container không nhất thiết là UID 0 của host. Không nên suy luận ánh xạ chỉ từ việc lệnh `id` bên trong container hiển thị `uid=0`; hãy đọc `uid_map` từ đúng tiến trình trên host.

## 4. Đi sâu vào namespace bằng nsenter

`nsenter` cho phép chạy một chương trình trong namespace của một tiến trình khác. Đây là cách hữu ích để kiểm tra network, mount hoặc PID namespace từ host mà không cần sửa cấu hình container.

### 4.1. Kiểm tra network namespace

Xem giao diện mạng và route của container:

```bash
sudo nsenter --target "$PID" --net ip address
sudo nsenter --target "$PID" --net ip route
```

Lệnh trên chạy `ip` trong network namespace của tiến trình đích. Nếu muốn xem cổng đang lắng nghe trong namespace đó, có thể dùng:

```bash
sudo nsenter --target "$PID" --net ss -lntup
```

Đối chiếu với host:

```bash
ip address
ip route
ss -lntup
```

Sự khác biệt giữa hai kết quả giúp xác định địa chỉ, route và socket thuộc namespace nào. Port được publish qua Docker có thể được triển khai bằng NAT, proxy hoặc cơ chế mạng khác tùy cấu hình, vì vậy không phải lúc nào cũng xuất hiện như một socket listen bên trong tiến trình container.

### 4.2. Kiểm tra mount namespace

Có thể xem các điểm mount mà tiến trình container nhìn thấy:

```bash
sudo nsenter --target "$PID" --mount findmnt
```

Để xem filesystem gốc và các mount liên quan:

```bash
sudo nsenter --target "$PID" --mount findmnt /
sudo nsenter --target "$PID" --mount cat /proc/self/mountinfo
```

Mount namespace tạo góc nhìn mount riêng, nhưng một bind mount vẫn có thể trỏ đến dữ liệu trên host. Khi thấy một đường dẫn được mount vào container, cần kiểm tra nguồn mount, quyền đọc/ghi và nội dung dữ liệu nhạy cảm.

### 4.3. Kiểm tra PID namespace

Để chạy shell trong các namespace thông dụng của tiến trình container:

```bash
sudo nsenter --target "$PID" --mount --uts --ipc --net --pid --fork --mount-proc sh
```

Trong shell vừa mở, có thể chạy:

```bash
echo "PID namespace:"
readlink /proc/self/ns/pid
echo "Network namespace:"
readlink /proc/self/ns/net
echo "Processes:"
ps -ef
```

Tùy chọn `--pid` đưa tiến trình con được tạo bởi `nsenter` vào PID namespace đích; `--fork` tạo tiến trình con để việc tham gia PID namespace có hiệu lực. `--mount-proc` gắn procfs phù hợp trong mount namespace để các công cụ như `ps` đọc đúng góc nhìn tiến trình. Khi thoát shell, quay lại host.

`nsenter` cần quyền phù hợp, thường là quyền root hoặc các capability cần thiết. Lệnh này thay đổi namespace mà chương trình kiểm tra tham gia, nhưng các lệnh quan sát nêu trên không thay đổi cấu hình namespace của container đang chạy.

### 4.4. Phân biệt cgroup namespace và membership cgroup

`nsenter --cgroup` (tùy chọn ngắn `-C`) đưa chương trình vào cgroup namespace của tiến trình đích. Nó thay đổi góc nhìn về hệ thống phân cấp cgroup. **Nó không tự chuyển chương trình vào cùng cgroup resource membership của tiến trình đích.**

Muốn biết một tiến trình thực sự thuộc cgroup nào, hãy đọc `/proc/<PID>/cgroup` trên host. Muốn xem giới hạn và thống kê, hãy truy cập đúng thư mục cgroup được mount. Đây là hai việc khác với việc tham gia cgroup namespace.

## 5. Xác định cgroup của container

### 5.1. Đọc /proc/PID/cgroup

Đọc membership cgroup của tiến trình:

```bash
cat "/proc/$PID/cgroup"
```

Trên hệ thống sử dụng cgroup v2 thống nhất, kết quả thường có một dòng dạng:

```text
0::/system.slice/docker-<container-id>.scope
```

Đường dẫn thực tế phụ thuộc runtime, cgroup driver, rootless mode và cách hệ thống tổ chức service. Trên Kubernetes, có thể thấy các thành phần `kubepods`, QoS class và Pod UID trong đường dẫn.

Trên cgroup v1, một tiến trình có thể có nhiều dòng, mỗi dòng gắn với một controller hoặc nhóm controller, ví dụ `cpu,cpuacct`, `memory` hoặc `pids`. Vì vậy, đừng giả định mọi hệ thống chỉ có một dòng `0::`.

### 5.2. Xác định phiên bản và điểm mount cgroup

Dùng `findmnt` để xem cgroup filesystem được mount ở đâu:

```bash
findmnt -t cgroup,cgroup2
```

- **cgroup v2:** thường có một hierarchy thống nhất, mount tại `/sys/fs/cgroup`, với các tệp như `cpu.max`, `memory.max`, `pids.max`.
- **cgroup v1:** các controller có thể được mount riêng, chẳng hạn `/sys/fs/cgroup/cpu`, `/sys/fs/cgroup/memory` hoặc các mount kết hợp.

Có thể kiểm tra controller khả dụng trên cgroup v2:

```bash
cat /sys/fs/cgroup/cgroup.controllers
```

Danh sách này cho biết các controller có thể được phân phối cho cgroup con tại vị trí đó. Việc một controller xuất hiện trong danh sách không tự chứng minh nó đã được bật cho mọi cgroup con; cần xem cấu hình hierarchy và các tệp điều khiển tương ứng.

### 5.3. Tìm thư mục cgroup v2 của tiến trình

Trên host Linux dùng cgroup v2 với mount tại `/sys/fs/cgroup`, lấy đường dẫn từ dòng có hierarchy ID `0`:

```bash
CGROUP_PATH=$(awk -F: '$1 == "0" { print $3 }' "/proc/$PID/cgroup")
CGROUP_DIR="/sys/fs/cgroup$CGROUP_PATH"
printf 'Cgroup path: %s\n' "$CGROUP_PATH"
printf 'Cgroup directory: %s\n' "$CGROUP_DIR"
ls -la "$CGROUP_DIR"
```

Nếu thư mục tồn tại, có thể đọc các tệp điều khiển và thống kê thường gặp:

```bash
for file in cgroup.procs cpu.max cpu.stat memory.current memory.max memory.events pids.current pids.max io.stat; do
  if [ -r "$CGROUP_DIR/$file" ]; then
    printf '\n--- %s ---\n' "$file"
    cat "$CGROUP_DIR/$file"
  fi
done
```

Đường dẫn trên giả định mount point của cgroup v2 là `/sys/fs/cgroup`. Nếu `findmnt` cho thấy mount point khác, ghép đường dẫn theo mount point thực tế. Nếu đang đọc từ trong container, cgroup namespace hoặc mount namespace có thể làm đường dẫn nhìn thấy khác với đường dẫn trên host; hãy ưu tiên thực hiện bước này từ host.

## 6. Diễn giải các chỉ số cgroup v2

Cgroup v2 cung cấp các tệp điều khiển theo controller. Một số tệp quan trọng:

| Tệp | Ý nghĩa | Cách đọc |
|---|---|---|
| `cgroup.procs` | PID thuộc trực tiếp cgroup | Mỗi dòng là một PID theo góc nhìn của namespace liên quan |
| `cpu.max` | Giới hạn băng thông CPU | Hai giá trị: quota và period; `max` nghĩa là không đặt giới hạn quota ở cgroup đó |
| `cpu.stat` | Thống kê sử dụng CPU | Có các bộ đếm thời gian và số lần throttling |
| `memory.current` | Bộ nhớ hiện dùng | Giá trị tính bằng byte |
| `memory.max` | Giới hạn bộ nhớ | Giá trị byte hoặc `max` |
| `memory.events` | Sự kiện liên quan memory | Các bộ đếm như `high`, `max`, `oom`, `oom_kill` |
| `pids.current` | Số task đang thuộc cgroup | Số lượng tiến trình/thread theo cách kernel đếm |
| `pids.max` | Giới hạn PID/task | Số nguyên hoặc `max` |
| `io.stat` | Thống kê I/O theo thiết bị | Các bộ đếm đọc, ghi và số thao tác |

Ví dụ `cpu.max`:

```text
50000 100000
```

Quota 50000 microsecond trong period 100000 microsecond tương ứng mức CPU trung bình tối đa bằng một nửa một CPU logic cho cgroup đó. Đây là giới hạn băng thông CPU; cách phân bổ thực tế còn phụ thuộc tải và giới hạn ở các cgroup cha.

Ví dụ `memory.max`:

```text
268435456
```

Giá trị này tương đương 256 MiB. Nếu là `max`, cgroup đó không có giới hạn cứng memory được đặt tại chính cấp này; cgroup cha vẫn có thể áp dụng giới hạn.

`memory.current` cho biết mức bộ nhớ hiện dùng tại thời điểm đọc. `memory.events` giúp nhận biết đã có sự kiện chạm ngưỡng hoặc OOM hay chưa. Cần đọc cùng các chỉ số ở cgroup cha và số liệu của container để hiểu tác động thực tế.

`pids.max` giới hạn số task mà cgroup được phép tạo. Nếu ứng dụng gặp lỗi tạo tiến trình hoặc thread, so sánh `pids.current` với `pids.max` và xem log để xác định có chạm giới hạn hay không.

Các giới hạn có thể được áp dụng ở nhiều cấp trong cây cgroup. Một container có thể có giới hạn riêng, đồng thời chịu giới hạn của cgroup cha như slice của systemd hoặc nhóm Pod. Giá trị đọc tại một thư mục không nhất thiết mô tả toàn bộ ràng buộc kế thừa từ các cấp phía trên.

## 7. Đọc cgroup v1

Trên hệ thống cgroup v1, `/proc/<PID>/cgroup` có thể trả về nhiều dòng:

```text
5:cpu,cpuacct:/docker/<container-id>
4:memory:/docker/<container-id>
3:pids:/docker/<container-id>
```

Đường dẫn ví dụ chỉ minh họa. Cần đối chiếu controller với mount point tương ứng từ `findmnt -t cgroup`.

Các tệp thường gặp ở cgroup v1 có tên khác cgroup v2:

| Tài nguyên | Tệp cgroup v1 thường gặp | Ý nghĩa |
|---|---|---|
| CPU | `cpu.cfs_quota_us`, `cpu.cfs_period_us` | Quota và chu kỳ CPU |
| CPU usage | `cpuacct.usage` | Thời gian CPU đã sử dụng, thường tính bằng nanosecond |
| Memory | `memory.usage_in_bytes` | Bộ nhớ đang sử dụng |
| Memory limit | `memory.limit_in_bytes` | Giới hạn bộ nhớ |
| Memory events | `memory.failcnt` | Số lần chạm giới hạn theo cơ chế controller |
| PIDs | `pids.current`, `pids.max` | Số task hiện tại và giới hạn |

Ví dụ, nếu controller memory được mount tại `/sys/fs/cgroup/memory`, thư mục cgroup của tiến trình có thể nằm dưới đường dẫn tương ứng với phần path trong dòng `memory` của `/proc/<PID>/cgroup`. Đọc `memory.usage_in_bytes` và `memory.limit_in_bytes` tại thư mục đó để xem mức dùng và giới hạn.

Không nên áp dụng lệnh đọc cgroup v2 cho hệ thống v1. Trước tiên xác định phiên bản và mount point, sau đó đọc đúng bộ tệp của controller.

## 8. Đối chiếu cấu hình Docker với trạng thái kernel

`docker inspect` cho biết cấu hình container mà Docker Engine lưu trữ. Các tệp cgroup cho biết trạng thái kernel đang áp dụng. Hai nguồn thông tin bổ sung cho nhau.

Xem PID, trạng thái và cấu hình giới hạn Docker:

```bash
docker inspect --format 'PID={{.State.Pid}} Status={{.State.Status}} Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} PidsLimit={{.HostConfig.PidsLimit}}' "$CONTAINER"
```

Xem mức sử dụng hiện tại:

```bash
docker stats --no-stream "$CONTAINER"
```

So sánh các thông tin này với `cpu.max`, `memory.max`, `pids.max` và thống kê tương ứng trong cgroup. Cấu hình Docker cho biết giới hạn yêu cầu hoặc cấu hình ở lớp engine; cgroup cho thấy giới hạn ở cấp kernel và có thể chịu ảnh hưởng từ cgroup cha, controller khả dụng và cấu hình host.

Nếu giá trị không giống nhau, kiểm tra phiên bản cgroup, cgroup driver, giới hạn ở cấp cha, chế độ rootless và các chính sách của nền tảng. Không kết luận rằng runtime bỏ qua giới hạn chỉ dựa trên một trường đơn lẻ.

## 9. Quy trình quan sát tổng hợp trên Linux host

Có thể dùng trình tự sau khi điều tra một container đang chạy:

**Bước 1: Xác nhận Docker context và container.**

```bash
docker context show
docker ps --filter "name=web-demo"
```

**Bước 2: Lấy host PID.**

```bash
CONTAINER=web-demo
PID=$(docker inspect --format '{{.State.Pid}}' "$CONTAINER")
printf 'PID=%s\n' "$PID"
```

Nếu PID bằng `0`, container không có tiến trình đang chạy. Dừng quy trình quan sát process namespace tại đây.

**Bước 3: Kiểm tra PID và namespace.**

```bash
grep -E '^(Name|Pid|PPid|NSpid):' "/proc/$PID/status"
sudo lsns -p "$PID"
```

**Bước 4: Đối chiếu namespace với host.**

```bash
for ns in ipc mnt net pid user uts; do
  printf '%-6s container=' "$ns"
  stat -Lc '%i' "/proc/$PID/ns/$ns"
  printf '       host='
  stat -Lc '%i' "/proc/1/ns/$ns"
done
```

**Bước 5: Kiểm tra network hoặc mount namespace nếu cần.**

```bash
sudo nsenter --target "$PID" --net ip address
sudo nsenter --target "$PID" --mount findmnt
```

**Bước 6: Xác định cgroup và giới hạn tài nguyên.**

```bash
cat "/proc/$PID/cgroup"
findmnt -t cgroup,cgroup2
```

Nếu hệ thống dùng cgroup v2, xác định thư mục cgroup theo đường dẫn và đọc các tệp `cpu.max`, `memory.current`, `memory.max`, `pids.current`, `pids.max` và `io.stat`.

**Bước 7: Đối chiếu với Docker.**

```bash
docker inspect --format '{{json .HostConfig.Resources}}' "$CONTAINER"
docker stats --no-stream "$CONTAINER"
```

Ghi lại PID host, namespace inode, cgroup path, giới hạn và số liệu tại thời điểm quan sát. Các giá trị usage thay đổi theo tải nên cần ghi thời điểm khi so sánh nhiều lần.

## 10. Một số khác biệt khi dùng containerd, Kubernetes và Docker Desktop

Các công cụ Docker là ví dụ thuận tiện, nhưng cách xác định tiến trình có thể khác ở những nền tảng khác.

**Containerd hoặc CRI-O:** dùng công cụ quản lý tương ứng để tìm container ID và host PID của task. Sau đó, vẫn có thể đọc `/proc/<PID>/ns/`, `/proc/<PID>/cgroup`, dùng `lsns`, `nsenter` và kiểm tra cgroup filesystem. Đường dẫn cgroup có thể chứa container ID hoặc thông tin Pod.

**Kubernetes:** tiến trình container chạy trên node. Khi điều tra, cần truy cập đúng node chứa Pod và container. Cgroup path có thể chứa `kubepods.slice`, QoS class hoặc Pod UID. Các container trong cùng Pod thường chia sẻ một số namespace, đặc biệt là network namespace, tùy cấu hình runtime và nền tảng.

**Docker Desktop trên Windows hoặc macOS:** container Linux thường chạy trong một Linux VM backend. `/proc` và `/sys/fs/cgroup` mà runtime sử dụng thuộc môi trường Linux đó. Các lệnh Linux cần chạy trong môi trường backend hoặc qua công cụ truy cập phù hợp; PID từ VM không thể tra trực tiếp trong process table của Windows/macOS.

**Rootless container:** runtime chạy dưới user không đặc quyền và cgroup có thể nằm trong cây user slice của systemd. Quyền đọc một số namespace hoặc tệp cgroup có thể bị hạn chế. Việc không đọc được một tệp không chứng minh controller không hoạt động; hãy kiểm tra quyền truy cập, mount point và cấu hình rootless.

## 11. Những lỗi thường gặp khi quan sát

**Không tìm thấy `/proc/<PID>`.** Container có thể đã dừng hoặc PID đã thay đổi sau khi restart. Lấy lại `State.Pid` và kiểm tra trạng thái ngay trước khi đọc.

**Không có quyền đọc namespace hoặc cgroup.** Một số thao tác cần root hoặc capability phù hợp. Dùng quyền quản trị trên đúng Linux host và tuân thủ chính sách vận hành của môi trường.

**Không thấy network namespace trong `ip netns list`.** Công cụ này thường liệt kê các network namespace được đặt tên và đăng ký dưới thư mục netns. Container runtime có thể tạo namespace không có tên theo cách đó. Dùng `lsns -t net` hoặc `/proc/<PID>/ns/net` để quan sát namespace gắn với tiến trình.

**Cgroup path không khớp thư mục dự đoán.** Kiểm tra `findmnt`, phiên bản cgroup, cgroup driver, rootless mode và namespace của tiến trình đang đọc. Không giả định mọi runtime dùng đường dẫn `/docker/<id>`.

**Không có tệp `cpu.max` hoặc `memory.max`.** Đây có thể là hệ thống cgroup v1, controller chưa được bật, mount point khác hoặc controller không khả dụng. Xác định cấu hình trước khi tìm tệp tương ứng.

**PID trong container khác PID host.** Đây là hành vi bình thường của PID namespace. Đối chiếu trường `NSpid` trong `/proc/<PID>/status`.

**Kết quả `nsenter` khác với góc nhìn trong container.** Kiểm tra những namespace đã yêu cầu tham gia, cách mount procfs, quyền user namespace và tiến trình đích. `nsenter` chỉ tham gia các namespace được chỉ định.

**Không tìm thấy namespace riêng cho một loại tài nguyên.** Container có thể đang chia sẻ namespace đó với host hoặc container khác. So sánh inode với tiến trình tham chiếu và kiểm tra cấu hình thực tế.

## 12. Nguyên tắc vận hành an toàn

Các bước quan sát trong bài chủ yếu là đọc thông tin, nhưng quyền truy cập vào Docker daemon và namespace của host có mức ảnh hưởng lớn. Khi điều tra:

- Xác định đúng Docker context và Linux host trước khi dùng PID.
- Dùng quyền root tối thiểu cần thiết và chỉ trên host được phép quản trị.
- Ưu tiên lệnh đọc trạng thái; không ghi vào các tệp điều khiển cgroup trong một buổi kiểm tra thông thường.
- Không dùng `nsenter` để chạy lệnh thay đổi mạng, mount hoặc tiến trình nếu mục tiêu chỉ là quan sát.
- Không suy luận rằng label, tên container hoặc namespace inode tự nó chứng minh mức an toàn.
- Ghi lại thời điểm, container ID, PID host và cgroup path để kết quả có thể đối chiếu.
- Khi container restart, lấy lại PID vì tiến trình mới có thể mang PID host khác.

Đọc được namespace và cgroup giúp hiểu cấu hình thực tế, nhưng đánh giá bảo mật còn cần xem capabilities, seccomp, LSM, mount, user mapping, quyền truy cập Docker socket và phiên bản kernel.

## 13. Kết luận

Từ Linux host, có thể quan sát namespace của container bằng `lsns` và các liên kết `/proc/<PID>/ns`, xác định PID theo các cấp qua `/proc/<PID>/status`, rồi đọc membership và giới hạn tài nguyên qua `/proc/<PID>/cgroup` cùng cgroup filesystem. `nsenter` hỗ trợ kiểm tra network, mount và PID namespace trong góc nhìn của tiến trình container.

Hãy bắt đầu bằng việc xác định đúng host PID, xác minh namespace inode, xác định phiên bản cgroup và đọc đúng các tệp điều khiển. Khi đối chiếu thông tin từ Docker với trạng thái kernel, người vận hành có thể hiểu rõ container đang được cô lập và giới hạn như thế nào, từ đó điều tra sự cố và quản lý tài nguyên chính xác hơn.

