# Quan sát CPU throttling và memory pressure bằng thống kê runtime hoặc cgroups

> **Chương:** Giới hạn tài nguyên và đọc hành vi của cgroups

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Cgroups là cơ chế của Linux kernel dùng để tổ chức process và đo lường hoặc giới hạn tài nguyên như CPU và memory. Container runtime sử dụng cgroups để thực thi các giới hạn được khai báo khi chạy container.

Một container có thể vẫn ở trạng thái `running` nhưng ứng dụng phản hồi chậm do CPU bị throttling hoặc do hệ thống phải thu hồi memory liên tục. Quan sát riêng CPU percentage hay memory usage chưa đủ để kết luận nguyên nhân. Cần kết hợp thống kê runtime như `docker stats`, cấu hình giới hạn từ `docker inspect`, các bộ đếm trong cgroup và Pressure Stall Information (PSI) nếu kernel hỗ trợ.

Bài này hướng dẫn xác định đúng cgroup của container, đọc CPU throttling và memory pressure trên cgroups v2/v1, so sánh số liệu theo thời gian và liên hệ chúng với latency, throughput, OOM và giới hạn tài nguyên.

## 1. Phân biệt usage, throttling và pressure

Các khái niệm này mô tả những hiện tượng khác nhau:

- **CPU usage:** lượng thời gian CPU mà process hoặc cgroup đã sử dụng trong một khoảng thời gian.
- **CPU throttling:** kernel tạm ngừng cho các task trong cgroup chạy vì cgroup đã dùng hết quota CPU được cấp trong một chu kỳ CFS bandwidth.
- **CPU pressure:** thời gian task phải chờ CPU vì scheduler chưa thể cấp CPU ngay; nguyên nhân có thể là cạnh tranh CPU, giới hạn CPU hoặc cấu hình scheduling.
- **Memory usage:** lượng memory đang được cgroup tính vào mức sử dụng.
- **Memory pressure:** task bị chậm do phải chờ reclaim, cấp phát hoặc xử lý tình trạng thiếu memory.
- **OOM (Out Of Memory):** kernel không thể đáp ứng nhu cầu cấp phát trong giới hạn và có thể chọn process để kết thúc.

Một container có CPU usage thấp không nhất thiết đang nhàn rỗi. Nếu quota nhỏ, task có thể sử dụng hết quota sớm trong mỗi chu kỳ rồi bị throttled. Tương tự, memory usage chưa chạm giới hạn không có nghĩa là không có memory pressure: kernel có thể đang reclaim page cache hoặc memory từ process để đáp ứng các lần cấp phát.

| Hiện tượng | Chỉ số nên xem | Câu hỏi cần trả lời |
|---|---|---|
| CPU dùng nhiều | CPU% trong `docker stats`, `usage_usec` | Container đang tiêu thụ bao nhiêu CPU? |
| CPU bị quota giới hạn | `nr_periods`, `nr_throttled`, `throttled_usec` | Có bao nhiêu chu kỳ bị throttled? |
| Cạnh tranh CPU | `cpu.pressure`, số CPU khả dụng, host load | Task có phải chờ CPU dù chưa hết quota không? |
| Memory tiến gần giới hạn | `memory.current`, `memory.max` | Cgroup còn bao nhiêu headroom? |
| Memory reclaim/pressure | `memory.events`, `memory.pressure`, `memory.stat` | Kernel có phải reclaim hoặc làm task stall không? |
| OOM | `oom`, `oom_kill`, `State.OOMKilled` | Có process bị kết thúc vì thiếu memory không? |

Không dùng một chỉ số riêng lẻ để kết luận. Ví dụ, `nr_throttled` tăng chứng minh đã có throttling, nhưng cần xem tốc độ tăng, mức CPU usage và latency để biết tác động đến người dùng.

## 2. Xác định giới hạn tài nguyên của container

Trước khi đọc số liệu, cần biết container có giới hạn CPU và memory nào. Có thể cấu hình các giới hạn khi chạy:

```bash
docker run -d \
  --name api-lab \
  --cpus=0.5 \
  --memory=512m \
  --memory-swap=512m \
  orders-api:2.4
```

Trong ví dụ:

- `--cpus=0.5` giới hạn mức CPU tương đương nửa CPU logic theo cơ chế quota/period.
- `--memory=512m` đặt giới hạn memory.
- `--memory-swap=512m` đặt tổng memory và swap bằng mức memory; theo cách diễn giải của Docker, container không có phần swap bổ sung.

Nếu không đặt giới hạn, container có thể cạnh tranh tài nguyên với workload khác trên host trong phạm vi cấu hình runtime và kernel. Không nên giả định container luôn được cấp một phần CPU hoặc memory cố định chỉ vì nó có network namespace và filesystem riêng.

Xem cấu hình container:

```bash
docker inspect api-lab
```

Chỉ in các trường liên quan:

```bash
docker inspect --format \
  'NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}' \
  api-lab
```

Các trường có thể bằng 0 nếu không đặt giới hạn tương ứng hoặc tùy cách runtime biểu diễn. `NanoCpus` là dạng cấu hình CPU theo số CPU; `CpuQuota` và `CpuPeriod` biểu diễn quota và chu kỳ CFS. Giá trị cấu hình Docker là đầu vào để đối chiếu với cgroup thực tế mà kernel đang áp dụng.

Nếu dùng Docker Compose, có thể khai báo giới hạn theo cấu hình service hoặc thuộc tính tương ứng được phiên bản Compose hỗ trợ. Sau khi triển khai, vẫn cần xác minh cấu hình runtime thay vì chỉ đọc YAML.

## 3. Quan sát tổng quan bằng docker stats

`docker stats` hiển thị số liệu tài nguyên ở mức container:

```bash
docker stats
```

Chỉ xem một container:

```bash
docker stats api-lab
```

Lấy một mẫu rồi thoát:

```bash
docker stats --no-stream api-lab
```

Có thể định dạng cột:

```bash
docker stats --no-stream \
  --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.PIDs}}" \
  api-lab
```

Các cột thường gặp:

- **CPU %:** mức sử dụng CPU của container trong khoảng lấy mẫu gần nhất, tính theo cách Docker CLI chuẩn hóa với CPU của hệ thống.
- **MEM USAGE / LIMIT:** memory đang sử dụng và giới hạn được báo cáo cho container.
- **MEM %:** tỷ lệ memory usage so với limit.
- **PIDS:** số process/task mà runtime thống kê trong container.

`docker stats` phù hợp để phát hiện nhanh container nào dùng CPU hoặc memory cao. Tuy nhiên, nó không cung cấp đầy đủ bộ đếm throttling của CFS hoặc mọi sự kiện reclaim/OOM. CPU% cũng không phải tỷ lệ thời gian request bị chặn. Trên Linux, cách Docker CLI hiển thị memory usage có thể điều chỉnh phần cache; số liệu có thể khác với trường tổng usage trong API hoặc file cgroup.

Khi cần phân tích throttling và pressure, dùng `docker stats` để định hướng rồi đọc cgroup trên host.

## 4. Cgroups v2 và vị trí các chỉ số

Cgroups v2 dùng một hierarchy thống nhất, thường được mount tại:

```text
/sys/fs/cgroup
```

Mỗi cgroup có thể có các file điều khiển và thống kê như:

| File | Ý nghĩa |
|---|---|
| `cpu.max` | Quota CPU và period |
| `cpu.stat` | CPU usage và thống kê throttling |
| `cpu.weight` | Trọng số CPU tương đối |
| `cpu.pressure` | PSI cho CPU |
| `memory.current` | Memory hiện được tính cho cgroup |
| `memory.max` | Giới hạn memory cứng |
| `memory.high` | Ngưỡng gây reclaim/throttling memory khi vượt |
| `memory.stat` | Phân rã memory theo loại |
| `memory.events` | Bộ đếm sự kiện memory trong hierarchy |
| `memory.events.local` | Bộ đếm sự kiện cục bộ của cgroup |
| `memory.pressure` | PSI cho memory |
| `memory.swap.current` | Swap đang sử dụng, nếu được hỗ trợ |
| `memory.swap.max` | Giới hạn swap, nếu được hỗ trợ |

Không phải kernel hoặc runtime nào cũng expose mọi file hay mọi controller. Quyền đọc cũng có thể phụ thuộc quyền host, rootless mode và cgroup namespace. Cần kiểm tra hệ thống thực tế trước khi dựa vào một đường dẫn cố định.

Kiểm tra host đang dùng cgroups v2:

```bash
stat -fc %T /sys/fs/cgroup
```

Kết quả `cgroup2fs` cho biết `/sys/fs/cgroup` là filesystem cgroups v2. Có thể xem mount:

```bash
findmnt -t cgroup2
```

Nếu host đang dùng cgroups v1 hoặc hybrid hierarchy, cách tìm controller và file thống kê sẽ khác.

## 5. Đọc CPU throttling trên cgroups v2

### 5.1. Xem quota và period

File `cpu.max` có hai trường:

```text
MAX PERIOD
```

Ví dụ:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/cpu.max
```

Nếu nội dung là:

```text
50000 100000
```

thì cgroup được phép dùng 50.000 microsecond CPU trong chu kỳ 100.000 microsecond, tương đương giới hạn trung bình 0,5 CPU. Nếu trường đầu là `max`, cgroup không bị giới hạn bằng quota CPU tại cấp đó.

`cpu.max` thể hiện giới hạn quota. Nó không nói container đang thực sự dùng hết quota hay không. Muốn biết có throttling, đọc `cpu.stat`.

### 5.2. Đọc cpu.stat

Ví dụ nội dung:

```text
usage_usec 184250000
user_usec 153000000
system_usec 31250000
nr_periods 12000
nr_throttled 3400
throttled_usec 87500000
```

Các trường quan trọng:

- `usage_usec`: tổng CPU time đã dùng, tính bằng microsecond.
- `user_usec`: CPU time ở user mode.
- `system_usec`: CPU time ở kernel mode.
- `nr_periods`: số chu kỳ quota đã diễn ra.
- `nr_throttled`: số chu kỳ mà cgroup bị throttled.
- `throttled_usec`: tổng thời gian throttling được kernel ghi nhận theo đơn vị microsecond.

Tên trường và tập trường có thể khác theo phiên bản kernel. Đọc nội dung file thực tế trên host trước khi viết script thu thập.

`nr_throttled` và `throttled_usec` là bộ đếm tích lũy từ lúc cgroup được tạo hoặc từ lần reset tương ứng. Không so sánh số tuyệt đối giữa hai container có tuổi đời khác nhau. Hãy lấy hai mẫu cách nhau một khoảng thời gian rồi tính delta.

### 5.3. Tính tỷ lệ chu kỳ bị throttled

Giả sử hai mẫu:

| Bộ đếm | Mẫu A | Mẫu B |
|---|---:|---:|
| `nr_periods` | 1000 | 1600 |
| `nr_throttled` | 100 | 340 |
| `throttled_usec` | 2.000.000 | 9.000.000 |

Trong khoảng lấy mẫu:

- Delta periods = 1600 - 1000 = 600.
- Delta throttled periods = 340 - 100 = 240.
- Tỷ lệ chu kỳ bị throttled = 240 / 600 × 100 = 40%.
- Delta throttled time = 7.000.000 microsecond.

Tỷ lệ 40% có nghĩa 40% số chu kỳ được ghi nhận có throttling. Đây không phải tỷ lệ chính xác thời gian request bị chặn hoặc phần trăm CPU mà ứng dụng mất. Cần đối chiếu với CPU usage, số thread runnable, latency, throughput và thời điểm xảy ra tải.

Nếu `nr_throttled` tăng nhanh trong lúc latency tăng, quota CPU có thể đang giới hạn khả năng xử lý. Nếu CPU usage thấp và throttling không tăng, cần điều tra thêm I/O wait, lock, network hoặc dependency thay vì chỉ tăng CPU limit.

### 5.4. Phân biệt quota với CPU weight

`cpu.weight` trong cgroups v2 biểu diễn trọng số tương đối khi các cgroup cạnh tranh CPU. Trọng số cao hơn có thể giúp cgroup nhận phần CPU lớn hơn khi có tranh chấp, nhưng không tạo một mức trần CPU cố định như `cpu.max`.

Vì vậy:

- `cpu.max` trả lời cgroup có quota cứng bao nhiêu.
- `cpu.weight` trả lời cgroup có trọng số tương đối thế nào khi cạnh tranh.
- `cpu.stat` cho biết usage và throttling đã xảy ra.
- `cpu.pressure` cho biết task phải chờ CPU ra sao.

Không kết luận CPU throttling chỉ từ `cpu.weight` thấp. Nếu không có quota, container vẫn có thể dùng CPU nhàn rỗi tùy scheduler và giới hạn khác như cpuset.

## 6. Quan sát CPU pressure bằng PSI

Nếu kernel hỗ trợ PSI và cgroup controller expose file tương ứng, đọc:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/cpu.pressure
```

Ví dụ:

```text
some avg10=12.50 avg60=8.20 avg300=4.10 total=18300000
```

Ý nghĩa:

- `some`: có ít nhất một task trong cgroup bị stall vì thiếu CPU trong khoảng đo.
- `avg10`, `avg60`, `avg300`: tỷ lệ stall trung bình trong các cửa sổ 10, 60 và 300 giây.
- `total`: tổng thời gian stall, thường tính bằng microsecond.

CPU pressure phản ánh thời gian task chờ CPU, không chỉ riêng CFS quota throttling. Pressure có thể cao do nhiều workload cùng tranh CPU, do cpuset giới hạn CPU khả dụng hoặc do quota. Đọc `cpu.stat` cùng `cpu.max` để phân biệt.

Ví dụ diễn giải:

- `nr_throttled` tăng và `cpu.pressure some` tăng: có dấu hiệu quota hoặc CPU contention ảnh hưởng task.
- `nr_throttled` không tăng nhưng `cpu.pressure some` tăng: kiểm tra host contention, cpuset và scheduler.
- CPU usage cao nhưng PSI thấp: workload đang sử dụng CPU hiệu quả và ít phải chờ.
- CPU usage thấp, PSI thấp nhưng ứng dụng chậm: điều tra I/O, lock, network hoặc dependency.

## 7. Cgroups v1: đọc CPU throttling

Ở cgroups v1, controller CPU và cpuacct thường được mount riêng hoặc kết hợp. Các file phổ biến:

| File | Ý nghĩa |
|---|---|
| `cpu.cfs_quota_us` | Quota CPU trong một chu kỳ |
| `cpu.cfs_period_us` | Độ dài chu kỳ CFS |
| `cpu.stat` | `nr_periods`, `nr_throttled`, `throttled_time` |
| `cpu.shares` | Trọng số CPU tương đối |
| `cpuacct.usage` | Tổng CPU time được accounting, đơn vị nanosecond |
| `cpuacct.stat` | CPU time user/system theo tick |

Ví dụ:

```bash
cat CPU_CGROUP_PATH/cpu.cfs_quota_us
cat CPU_CGROUP_PATH/cpu.cfs_period_us
cat CPU_CGROUP_PATH/cpu.stat
cat CPUACCT_CGROUP_PATH/cpuacct.usage
```

Nội dung `cpu.stat` thường có dạng:

```text
nr_periods 12000
nr_throttled 3400
throttled_time 87500000000
```

Trong cgroups v1, `throttled_time` thường tính bằng nanosecond, khác đơn vị `throttled_usec` của cgroups v2. Hãy đổi đơn vị đúng trước khi so sánh hoặc đưa vào dashboard.

Công thức tỷ lệ chu kỳ throttled vẫn dựa trên delta:

```text
delta(nr_throttled) / delta(nr_periods) × 100%
```

Không so sánh trực tiếp `throttled_time` của v1 với `throttled_usec` của v2 nếu chưa đổi đơn vị. `cpu.shares` là trọng số tương đối, không phải quota cứng.

## 8. Đọc memory usage và giới hạn trên cgroups v2

### 8.1. memory.current và memory.max

`memory.current` cho biết lượng memory hiện đang được tính cho cgroup. `memory.max` là giới hạn cứng. Ví dụ:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/memory.current
cat /sys/fs/cgroup/PATH_TO_CONTAINER/memory.max
```

Giả sử:

```text
memory.current = 402653184
memory.max = 536870912
```

Container đang sử dụng khoảng 384 MiB trên giới hạn 512 MiB. Đây là tỷ lệ gần 75%, nhưng chưa đủ để kết luận memory pressure. Cần xem tốc độ tăng, memory reclaim, PSI và sự kiện `high`, `max`, `oom`, `oom_kill`.

Nếu `memory.max` có giá trị `max`, cgroup không có hard limit ở cấp đó. Cgroup vẫn có thể chịu giới hạn ở parent hoặc giới hạn memory của host.

### 8.2. memory.high là ngưỡng reclaim

`memory.high` là ngưỡng mà khi cgroup vượt qua, kernel bắt đầu áp dụng reclaim và có thể làm các task trong cgroup bị chậm. Nó không phải hard limit giống `memory.max`.

Nếu `memory.high` được đặt thấp hơn `memory.max`, ứng dụng có thể chịu memory pressure trước khi chạm hard limit. Đây là cơ chế hữu ích để tạo vùng cảnh báo và điều tiết memory, nhưng việc đặt giá trị cần phù hợp workload.

Ví dụ:

```text
memory.high = 402653184
memory.max  = 536870912
```

Khi memory usage vượt khoảng 384 MiB, kernel có thể reclaim để đưa mức dùng về gần ngưỡng high. Nếu không thể reclaim đủ và tiếp tục vượt max, hệ thống có thể đi đến OOM.

Không tự ý ghi vào các file cgroup trên production để thử nghiệm. Thay đổi giới hạn cần theo quyền quản trị và chính sách của runtime/orchestrator.

### 8.3. memory.stat để xem thành phần memory

Đọc:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/memory.stat
```

Một số trường thường gặp:

- `anon`: memory anonymous, thường gồm heap và stack của process.
- `file`: page cache và file-backed memory được tính cho cgroup.
- `kernel`: memory kernel được tính cho cgroup.
- `slab`: memory của kernel slab cache.
- `sock`: memory socket nếu kernel báo cáo trường này.
- Các trường khác phụ thuộc phiên bản kernel.

Nếu `anon` tăng liên tục, ứng dụng có thể đang tăng heap, giữ object hoặc có memory leak. Nếu `file` tăng, workload có thể đọc/ghi file và tạo page cache. Cần xem nhiều mẫu theo thời gian và đặc điểm ứng dụng; không phải mọi page cache đều là vấn đề vì kernel có thể reclaim một phần.

## 9. Memory events và dấu hiệu OOM trên cgroups v2

Đọc:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/memory.events
cat /sys/fs/cgroup/PATH_TO_CONTAINER/memory.events.local
```

Ví dụ:

```text
low 0
high 125
max 18
oom 2
oom_kill 1
oom_group_kill 0
```

Ý nghĩa khái quát:

- `low`: sự kiện liên quan đến bảo vệ vùng memory low, nếu được cấu hình.
- `high`: số lần task bị throttle hoặc reclaim do vượt `memory.high`.
- `max`: số lần cgroup tiến gần/vượt `memory.max` và phải xử lý giới hạn.
- `oom`: số lần điều kiện OOM xảy ra trong cgroup.
- `oom_kill`: số process bị OOM killer kết thúc.
- `oom_group_kill`: sự kiện OOM kill theo nhóm nếu kernel hỗ trợ.

`memory.events` có thể phản ánh sự kiện trong cgroup và các descendant theo cơ chế phân cấp; `memory.events.local` chỉ phản ánh sự kiện tại cgroup hiện tại. Khi cần phân biệt container với cgroup cha/con, đọc cả hai nếu có.

Các bộ đếm là tích lũy. Lấy hai mẫu để xem delta. Nếu `high` tăng nhưng `oom_kill` không tăng, có thể container đang bị reclaim/throttle nhưng chưa bị OOM kill. Nếu `oom_kill` tăng, cần điều tra thời điểm process bị kết thúc và giới hạn memory.

### 9.1. Kiểm tra trạng thái OOM từ Docker

Docker inspect có thể cho biết container đã bị OOMKilled hay chưa:

```bash
docker inspect --format \
  'Running={{.State.Running}} OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}} Error={{.State.Error}}' \
  api-lab
```

Exit code `137` thường cho biết process bị kết thúc bằng SIGKILL, nhưng không đủ để kết luận nguyên nhân chắc chắn là OOM. Có thể có tác nhân khác gửi SIGKILL. Đối chiếu `OOMKilled`, `memory.events`, Docker events và log kernel.

Theo dõi sự kiện OOM của Docker:

```bash
docker events --filter event=oom
```

Trên Linux, có thể kiểm tra log kernel bằng `journalctl -k` hoặc `dmesg` tùy quyền và hệ thống log. Không đưa log chứa thông tin nhạy cảm của workload ra kênh công khai.

## 10. Memory pressure bằng PSI

Nếu kernel hỗ trợ PSI cho cgroup, đọc:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/memory.pressure
```

Ví dụ:

```text
some avg10=18.40 avg60=9.20 avg300=3.10 total=78000000
full avg10=4.20 avg60=1.50 avg300=0.40 total=12000000
```

Ý nghĩa:

- `some`: có ít nhất một task trong cgroup bị stall do memory pressure.
- `full`: tất cả task không idle trong cgroup cùng bị stall do memory pressure.
- `avg10`, `avg60`, `avg300`: tỷ lệ thời gian stall trung bình trong các cửa sổ 10, 60 và 300 giây.
- `total`: tổng thời gian stall tích lũy, thường tính bằng microsecond.

Nếu `memory.current` gần `memory.max`, `memory.events high/max` tăng và `memory.pressure some/full` tăng cùng lúc, có bằng chứng mạnh hơn về memory pressure ảnh hưởng workload. Nếu `oom_kill` tăng, đã có process bị kết thúc do OOM trong cgroup.

PSI cho biết task bị stall, không trực tiếp cho biết object nào chiếm memory. Kết hợp `memory.stat`, heap profile, application metrics và log để tìm nguyên nhân.

Có thể xem PSI ở cấp host:

```bash
cat /proc/pressure/cpu
cat /proc/pressure/memory
cat /proc/pressure/io
```

PSI cấp host phản ánh toàn hệ thống, không riêng container. Nếu host PSI cao nhưng PSI của cgroup thấp, có thể pressure chủ yếu đến từ workload khác. Nếu cả hai cùng cao, container có thể đang đóng góp đáng kể hoặc cùng chịu ảnh hưởng.

## 11. Cgroups v1: quan sát memory

Ở cgroups v1, memory controller thường có các file:

| File | Ý nghĩa |
|---|---|
| `memory.usage_in_bytes` | Memory usage được accounting |
| `memory.limit_in_bytes` | Giới hạn memory |
| `memory.max_usage_in_bytes` | Mức usage cao nhất được ghi nhận |
| `memory.failcnt` | Số lần charge không thể đáp ứng giới hạn |
| `memory.stat` | Phân rã memory |
| `memory.oom_control` | Trạng thái và cấu hình liên quan OOM |
| `memory.memsw.usage_in_bytes` | Memory và swap usage nếu accounting được bật |
| `memory.memsw.limit_in_bytes` | Giới hạn memory cộng swap nếu hỗ trợ |

Ví dụ:

```bash
cat MEMORY_CGROUP_PATH/memory.usage_in_bytes
cat MEMORY_CGROUP_PATH/memory.limit_in_bytes
cat MEMORY_CGROUP_PATH/memory.failcnt
cat MEMORY_CGROUP_PATH/memory.oom_control
cat MEMORY_CGROUP_PATH/memory.stat
```

`memory.failcnt` tăng cho biết đã có lần charge memory không đáp ứng giới hạn. Nó không tự chứng minh process đã bị OOM kill. Cần đối chiếu `memory.oom_control`, log kernel, Docker state và memory usage.

Một số giá trị như `memory.usage_in_bytes` có thể là số liệu accounting gần đúng hoặc cập nhật theo cơ chế riêng của kernel. Không so sánh trực tiếp với `memory.current` của v2 mà không hiểu khác biệt semantics.

PSI và các file pressure theo cgroup phụ thuộc phiên bản kernel và cách mount controller. Nếu không có `memory.pressure` tại cgroup v1, có thể dùng PSI cấp host hoặc các chỉ số reclaim/failcnt/oom có sẵn, đồng thời ghi rõ giới hạn quan sát.

## 12. Tìm đúng cgroup của container từ host

Tên và đường dẫn cgroup phụ thuộc cgroup driver, runtime, systemd, rootless mode và cgroup namespace. Không nên giả định mọi container nằm tại `/sys/fs/cgroup/docker/<id>`.

Trên Linux host, lấy PID init của container:

```bash
docker inspect --format '{{.State.Pid}}' api-lab
```

Giả sử PID trả về là `24860`. Đọc cgroup membership của process đó:

```bash
cat /proc/24860/cgroup
```

### 12.1. Với cgroups v2

Dòng unified thường có dạng:

```text
0::/system.slice/docker-<container-id>.scope
```

Đường dẫn sau dấu hai chấm cuối là đường dẫn tương đối trong hierarchy cgroup v2. Khi hierarchy được mount tại `/sys/fs/cgroup`, có thể ghép với mountpoint để tìm thư mục cgroup tương ứng.

Ví dụ khái quát:

```bash
CGROUP_PATH=$(awk -F: '$1 == "0" {print $3}' /proc/24860/cgroup)
CGROUP_DIR="/sys/fs/cgroup${CGROUP_PATH}"

cat "${CGROUP_DIR}/cpu.stat"
cat "${CGROUP_DIR}/cpu.max"
cat "${CGROUP_DIR}/memory.current"
cat "${CGROUP_DIR}/memory.max"
cat "${CGROUP_DIR}/memory.events"
cat "${CGROUP_DIR}/memory.pressure"
```

Đây là cách minh họa trên host có unified hierarchy được mount tại `/sys/fs/cgroup`. Nếu cgroup path nằm dưới một mount root khác, cần đối chiếu `findmnt -t cgroup2` và mount root thực tế. Trong rootless Docker hoặc cgroup namespace riêng, đường dẫn và quyền truy cập có thể khác.

Nếu PID trả về là `0`, container có thể đã dừng hoặc không có process init đang chạy. Hãy chọn container đang chạy để quan sát.

### 12.2. Với cgroups v1

`/proc/PID/cgroup` thường có nhiều dòng, mỗi dòng ứng với controller hoặc nhóm controller, ví dụ:

```text
5:cpu,cpuacct:/docker/<container-id>
7:memory:/docker/<container-id>
```

Cần tìm mountpoint của controller tương ứng:

```bash
findmnt -t cgroup
```

Sau đó ghép đường dẫn membership với mountpoint phù hợp. CPU và memory có thể nằm ở hai hierarchy hoặc mountpoint riêng. Không lấy đường dẫn của controller CPU rồi dùng để đọc file memory nếu chúng không cùng mount.

### 12.3. Kiểm tra process và cgroup từ host

Có thể xác minh PID và membership:

```bash
ps -p 24860 -o pid,ppid,comm,args
cat /proc/24860/cgroup
```

Cgroup được gắn với process trong host namespace. Nếu xem `/proc/self/cgroup` từ bên trong container, kết quả có thể bị giới hạn hoặc được remap theo cgroup namespace. Để đối chiếu chính xác với hierarchy host, nên dùng PID host từ `docker inspect` và đọc `/proc/PID/cgroup` trên host.

## 13. Quy trình quan sát CPU throttling

Thực hiện theo trình tự để tránh kết luận dựa trên một snapshot:

1. **Xác định container và giới hạn.** Dùng `docker inspect` xem `NanoCpus`, `CpuQuota`, `CpuPeriod` và trạng thái.
2. **Lấy baseline.** Ghi `docker stats --no-stream` và các trường `cpu.stat`.
3. **Tạo hoặc chờ tải đại diện.** Dùng workload hợp lệ, có thể tái hiện trong môi trường thử nghiệm.
4. **Lấy mẫu lặp lại.** Đọc `cpu.stat` sau các khoảng thời gian cố định, ví dụ 10 giây.
5. **Tính delta.** So sánh `nr_periods`, `nr_throttled`, `throttled_usec` hoặc `throttled_time`.
6. **Đọc PSI.** Xem `cpu.pressure` để biết task có phải chờ CPU hay không.
7. **Đối chiếu ứng dụng.** So sánh latency p95/p99, throughput, queue depth, timeout và error rate.
8. **Đưa ra thay đổi có kiểm soát.** Xem xét quota, concurrency, số replica hoặc tối ưu CPU; sau đó đo lại.

Có thể lấy hai snapshot bằng lệnh:

```bash
cat "${CGROUP_DIR}/cpu.stat"
sleep 10
cat "${CGROUP_DIR}/cpu.stat"
```

Lệnh `sleep` chỉ dùng để minh họa khoảng lấy mẫu trên host. Trong hệ thống giám sát, nên dùng collector định kỳ và lưu timestamp để tính delta, thay vì đọc thủ công.

### 13.1. Diễn giải các mẫu CPU

| Dấu hiệu | Diễn giải có thể | Việc cần kiểm tra |
|---|---|---|
| CPU% cao, throttling tăng, latency tăng | Quota có thể quá thấp so với tải | `cpu.max`, `cpu.stat`, request latency |
| CPU% thấp, throttling tăng | Quota nhỏ hoặc burst dùng hết quota sớm | Quota/period, số thread và pattern tải |
| CPU% cao, throttling bằng 0 | Đang dùng CPU nhưng chưa chạm quota | CPU pressure và host capacity |
| CPU pressure cao, throttling không tăng | Cạnh tranh CPU hoặc cpuset có thể là nguyên nhân | Host load, `cpu.weight`, cpuset |
| CPU% thấp, PSI thấp, latency cao | Nguyên nhân có thể nằm ngoài CPU | I/O, lock, network, database và dependency |

Không tăng quota chỉ để làm CPU% đẹp hơn. Nếu ứng dụng bị giới hạn bởi database hoặc lock, thêm CPU không giải quyết nguyên nhân và có thể làm dependency chịu tải lớn hơn.

## 14. Quy trình quan sát memory pressure

1. **Xác định memory limit.** Đọc Docker inspect và `memory.max` hoặc `memory.limit_in_bytes`.
2. **Lấy baseline.** Ghi `docker stats`, memory usage, limit và bộ đếm `memory.events` hoặc `memory.failcnt`.
3. **Quan sát xu hướng.** Lấy mẫu `memory.current`, `memory.stat` và PSI theo thời gian.
4. **Theo dõi sự kiện.** Kiểm tra `high`, `max`, `oom`, `oom_kill` hoặc `failcnt`.
5. **Đối chiếu ứng dụng.** Xem heap, GC pause, request latency, cache, số connection và kích thước batch.
6. **Xác định loại memory.** `anon` tăng có thể liên quan heap/stack; `file` tăng có thể liên quan page cache; xem các trường khác trong `memory.stat`.
7. **Kiểm tra OOM.** Đối chiếu Docker `OOMKilled`, exit code, Docker events và kernel log.
8. **Điều chỉnh có kiểm soát.** Tối ưu memory leak, giảm concurrency/batch, điều chỉnh cache hoặc tăng limit nếu host còn capacity.

Ví dụ lấy các số liệu chính trên cgroups v2:

```bash
cat "${CGROUP_DIR}/memory.current"
cat "${CGROUP_DIR}/memory.max"
cat "${CGROUP_DIR}/memory.high"
cat "${CGROUP_DIR}/memory.events"
cat "${CGROUP_DIR}/memory.stat"
cat "${CGROUP_DIR}/memory.pressure"
```

Nếu file `memory.high` hoặc `memory.pressure` không tồn tại, kiểm tra phiên bản kernel và controller. Không tự suy diễn giá trị từ file không có.

### 14.1. Diễn giải các mẫu memory

| Dấu hiệu | Diễn giải có thể | Việc cần kiểm tra |
|---|---|---|
| `memory.current` gần `memory.max`, `max` tăng | Cgroup thường xuyên chạm hard limit | Memory limit, heap, batch và concurrency |
| `high` tăng, PSI memory tăng | Reclaim do `memory.high` có thể làm task stall | Ngưỡng high, `memory.stat`, latency |
| `oom_kill` tăng và Docker báo OOMKilled | Có process bị OOM killer kết thúc | Memory limit, leak, peak allocation |
| `anon` tăng đều qua nhiều mẫu | Heap hoặc anonymous allocation có thể tăng | Heap profile, GC, object retention |
| `file` tăng nhưng PSI thấp | Page cache tăng, chưa chắc là pressure | I/O pattern, cache reclaim |
| Host memory PSI cao nhưng cgroup PSI thấp | Pressure có thể chủ yếu từ workload khác | Các cgroup khác và host memory |
| Usage thấp hơn max nhưng PSI tăng | Reclaim hoặc áp lực ở parent/host vẫn có thể ảnh hưởng | Parent cgroup, swap, host PSI và memory events |

Memory usage phần trăm thấp không loại trừ pressure ở cgroup cha hoặc host. Cần kiểm tra hierarchy và hệ thống tổng thể nếu chỉ số của container không giải thích được độ trễ.

## 15. Bài thực hành CPU throttling trong môi trường thử nghiệm

Mục tiêu là quan sát bộ đếm throttling tăng khi workload liên tục cần CPU nhưng container bị giới hạn quota.

Chạy một container thử nghiệm với nửa CPU:

```bash
docker run -d --name cpu-lab \
  --cpus=0.5 \
  alpine:3.20 \
  sh -c 'while :; do :; done'
```

Xem CPU usage:

```bash
docker stats --no-stream cpu-lab
```

Lấy PID host:

```bash
PID=$(docker inspect -f '{{.State.Pid}}' cpu-lab)
cat "/proc/${PID}/cgroup"
```

Trên host cgroups v2, xác định thư mục cgroup theo membership rồi đọc:

```bash
cat "${CGROUP_DIR}/cpu.max"
cat "${CGROUP_DIR}/cpu.stat"
cat "${CGROUP_DIR}/cpu.pressure"
```

Chờ một khoảng thời gian rồi đọc lại `cpu.stat`. Nếu workload dùng liên tục CPU và quota có hiệu lực, `nr_throttled` cùng `throttled_usec` có thể tăng. Giá trị cụ thể phụ thuộc kernel, runtime, số CPU và cách lấy mẫu.

Dừng và xóa container thử nghiệm:

```bash
docker rm -f cpu-lab
```

Không chạy workload vòng lặp vô hạn trên host production. Dù container có quota, nó vẫn tạo tải và có thể ảnh hưởng các workload khác.

## 16. Bài thực hành memory limit và OOM

Có thể dùng image thử nghiệm có runtime hỗ trợ cấp phát memory, chẳng hạn Python. Ví dụ sau giới hạn container ở 128 MiB và cấp phát một vùng nhỏ hơn giới hạn:

```bash
docker run -d --name memory-lab \
  --memory=128m \
  --memory-swap=128m \
  python:3.12-alpine \
  python -c 'x=bytearray(64*1024*1024); import time; time.sleep(600)'
```

Theo dõi:

```bash
docker stats --no-stream memory-lab
```

Lấy PID và cgroup path như phần trước, rồi đọc `memory.current`, `memory.max`, `memory.events`, `memory.stat` và `memory.pressure`. Vùng cấp phát 64 MiB chỉ là ví dụ; mức sử dụng thực tế còn bao gồm interpreter, thư viện và memory khác.

Để quan sát OOM, chỉ thực hiện trong lab cô lập với giới hạn nhỏ và workload có chủ đích. Không cố tình gây OOM trên máy dùng chung hoặc production. Sau thử nghiệm, đối chiếu:

```bash
docker inspect --format \
  'OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}}' \
  memory-lab
```

Nếu muốn tạo memory pressure mà không kết thúc process, cần workload và giới hạn phù hợp, đồng thời theo dõi PSI và reclaim. Đặt `memory.high` thủ công chỉ nên thực hiện trong lab có quyền quản trị và hiểu rõ hierarchy; không tự ghi file cgroup trên hệ thống đang phục vụ người dùng.

Thu dọn:

```bash
docker rm -f memory-lab
```

## 17. Thu thập số liệu theo chu kỳ và xây dựng cảnh báo

Snapshot thủ công hữu ích để điều tra nhanh, nhưng vận hành cần thu thập định kỳ. Một collector nên ghi:

- Timestamp và định danh container/service.
- CPU usage và CPU limit.
- `nr_periods`, `nr_throttled`, `throttled_usec` hoặc `throttled_time`.
- CPU PSI `some`.
- Memory current, high, max và swap.
- Memory events `high`, `max`, `oom`, `oom_kill`.
- Memory PSI `some` và `full`.
- Container restart count, OOMKilled và health status.
- Application latency, throughput, error rate và queue depth.

Nên lưu bộ đếm tích lũy dưới dạng counter và tính rate/delta trong hệ thống metrics. Khi container được recreate, cgroup mới có bộ đếm mới; collector cần nhận diện container/cgroup ID để không nối nhầm chuỗi dữ liệu giữa hai vòng đời.

### 17.1. Gợi ý điều kiện cảnh báo

Không có một ngưỡng phù hợp cho mọi ứng dụng. Có thể bắt đầu bằng các điều kiện kết hợp:

- Tỷ lệ chu kỳ throttled tăng liên tục trong nhiều cửa sổ và latency p95 vượt SLO.
- CPU PSI tăng cùng với throughput giảm.
- Memory current duy trì gần memory max và `memory.events max` tăng.
- `memory.events high` tăng liên tục cùng memory PSI và GC pause.
- `oom_kill` tăng hoặc container liên tục restart sau OOM.
- Host memory PSI tăng trong khi nhiều container cùng chậm.

Tránh cảnh báo chỉ dựa vào một snapshot hoặc một ngưỡng usage. Ví dụ memory 85% có thể bình thường với cache có thể reclaim, trong khi memory 60% vẫn có thể gây pressure nếu `memory.high` thấp hoặc parent cgroup bị giới hạn.

## 18. Cách xử lý sau khi xác nhận throttling hoặc memory pressure

### 18.1. Khi CPU throttling cao

Xem xét theo thứ tự:

1. Xác minh quota có đúng với nhu cầu và năng lực host không.
2. Đo latency và throughput khi throttling tăng.
3. Kiểm tra CPU time bị tiêu thụ ở user mode hay system mode.
4. Tìm vòng lặp bận, xử lý dữ liệu thừa, serialization hoặc thuật toán tốn CPU.
5. Kiểm tra concurrency: quá nhiều thread có thể tạo tranh chấp và overhead.
6. Cân nhắc tăng CPU quota nếu host còn capacity và workload cần CPU.
7. Cân nhắc thêm replica nếu ứng dụng stateless và dependency còn dư năng lực.
8. Đo lại sau thay đổi để xác nhận hiệu quả.

Tăng `cpu.weight` chỉ cải thiện vị trí tương đối khi cạnh tranh; nó không thay thế việc tăng quota nếu `cpu.max` là giới hạn đang gây throttling.

### 18.2. Khi memory pressure cao

Xem xét:

1. Xác định `anon`, `file`, kernel hoặc loại memory nào đang tăng.
2. Kiểm tra heap profile, GC, cache, batch size và số request đồng thời.
3. Giảm concurrency hoặc kích thước batch nếu peak allocation quá cao.
4. Giới hạn cache và đặt eviction policy phù hợp.
5. Sửa memory leak hoặc object retention.
6. Xem xét `memory.high` và `memory.max` theo capacity host.
7. Kiểm tra swap policy và parent cgroup.
8. Đo lại PSI, memory events, OOM và application latency.

Tăng memory limit không phải lúc nào cũng là giải pháp. Nếu host không còn memory, tăng limit cho một container có thể đẩy workload khác vào pressure hoặc làm host OOM. Trước khi nâng giới hạn, kiểm tra tổng memory khả dụng và tổng giới hạn của các container.

## 19. Những nhầm lẫn cần tránh

- **CPU% cao không đồng nghĩa throttling.** Cần xem `nr_throttled` hoặc `throttled_time`.
- **CPU% thấp không chứng minh container không bị giới hạn.** Quota nhỏ có thể khiến task bị dừng sau khi dùng hết quota.
- **`cpu.weight` không phải CPU quota.** Đây là trọng số tương đối.
- **`nr_throttled` là counter tích lũy.** Phải tính delta theo thời gian.
- **`throttled_usec` không phải latency của request.** Cần liên hệ với application metrics.
- **Memory usage gần max chưa chứng minh OOM.** Xem events và PSI.
- **`memory.events high` không đồng nghĩa process đã bị kill.** Nó phản ánh sự kiện liên quan ngưỡng high/reclaim.
- **Exit code 137 không tự chứng minh OOM.** Đối chiếu `OOMKilled`, kernel log và cgroup events.
- **`docker stats` không thay thế cgroup counters.** Nó cung cấp góc nhìn tổng quan ở mức runtime.
- **PSI cấp host không đại diện riêng cho một container.** Dùng PSI trong cgroup nếu kernel expose.
- **Đường dẫn cgroup không cố định.** Tìm qua PID host và `/proc/PID/cgroup`, sau đó đối chiếu mountpoint.
- **Cgroups v1 và v2 có tên file, đơn vị và semantics khác nhau.** Không dùng chung parser mà không nhận diện phiên bản.

## 20. Checklist điều tra CPU throttling và memory pressure

Khi container chậm hoặc restart bất thường, xác nhận:

- [ ] Đã xác định đúng container, PID host và cgroup path.
- [ ] Đã xác định host đang dùng cgroups v1, v2 hay hybrid.
- [ ] Đã kiểm tra CPU/memory limit trong Docker inspect.
- [ ] Đã lấy `docker stats` làm baseline.
- [ ] Đã đọc `cpu.max` và `cpu.stat` hoặc các file v1 tương ứng.
- [ ] Đã tính delta của `nr_throttled`, `nr_periods` và thời gian throttled.
- [ ] Đã đọc `cpu.pressure` nếu có.
- [ ] Đã đọc `memory.current`, `memory.max`, `memory.high` và `memory.stat`.
- [ ] Đã kiểm tra `memory.events`, `memory.events.local` hoặc `memory.failcnt`.
- [ ] Đã đọc `memory.pressure` nếu có.
- [ ] Đã đối chiếu OOMKilled, exit code, Docker events và kernel log.
- [ ] Đã so sánh với latency, throughput, error rate, queue depth và GC.
- [ ] Đã kiểm tra parent cgroup và host pressure khi số liệu container không giải thích được hiện tượng.
- [ ] Đã đánh giá capacity của dependency trước khi tăng replica hoặc resource limit.
- [ ] Đã đo lại sau thay đổi và ghi nhận thời điểm triển khai.

## 21. Kết luận

`docker stats` giúp quan sát nhanh CPU và memory của container, còn `docker inspect` cho biết các giới hạn runtime được cấu hình. Để xác định CPU throttling, đọc `cpu.max` cùng `cpu.stat` trên cgroups v2 hoặc `cpu.cfs_quota_us`, `cpu.cfs_period_us` và `cpu.stat` trên v1. Để xác định memory pressure, đọc usage, limit, reclaim/event counters và PSI; với cgroups v2, các file quan trọng gồm `memory.current`, `memory.high`, `memory.max`, `memory.stat`, `memory.events` và `memory.pressure`.

Hãy lấy mẫu theo thời gian, tính delta cho bộ đếm tích lũy và đối chiếu với latency, throughput cùng trạng thái ứng dụng. CPU throttling, memory reclaim và OOM là các hiện tượng khác nhau; phân biệt đúng chúng giúp chọn giải pháp phù hợp như điều chỉnh quota, tối ưu workload, giảm concurrency, thay đổi cache hoặc tăng giới hạn khi host còn capacity.

