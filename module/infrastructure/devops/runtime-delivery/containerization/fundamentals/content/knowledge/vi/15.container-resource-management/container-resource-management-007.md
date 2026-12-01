# Giới hạn tài nguyên và đọc hành vi của cgroups

## Phân biệt OOM bên trong container với áp lực bộ nhớ toàn host

Container có thể bị thiếu bộ nhớ vì memory cgroup của nó chạm giới hạn, hoặc vì toàn bộ Docker host đang thiếu bộ nhớ. Hai tình huống có thể tạo biểu hiện gần giống nhau: tiến trình bị kernel gửi `SIGKILL`, container thoát với mã `137`, ứng dụng mất kết nối và runtime ghi nhận trạng thái OOM. Tuy nhiên, phạm vi sự cố và cách khắc phục khác nhau. Memory cgroup OOM xảy ra khi một cgroup vượt giới hạn được áp dụng cho nó; host-wide OOM xảy ra khi kernel không thể đáp ứng nhu cầu cấp phát bộ nhớ trên toàn hệ thống sau khi đã thử reclaim.

Không thể kết luận nguyên nhân chỉ từ exit code `137` hoặc trường `OOMKilled`. Cần đối chiếu giới hạn cgroup, bộ đếm sự kiện, log kernel, memory pressure trên host và trạng thái các container khác trong cùng thời điểm. Một tiến trình thuộc container cũng có thể bị global OOM killer chọn làm nạn nhân; vì vậy process trong container bị kill không tự động chứng minh container đã vượt memory limit của chính nó.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Memory cgroup là cơ chế kernel dùng để theo dõi và giới hạn bộ nhớ theo nhóm tiến trình; đọc đúng tín hiệu của cgroup và host giúp phân biệt lỗi giới hạn container với tình trạng thiếu tài nguyên ở máy chủ.

### 1. OOM và memory pressure

OOM (Out Of Memory) là tình huống kernel không thể đáp ứng một yêu cầu cấp phát bộ nhớ trong điều kiện hiện tại và phải chọn hành động để hệ thống tiếp tục hoạt động. Trước khi kill tiến trình, kernel có thể thử thu hồi page cache, reclaim trang bộ nhớ, ghi swap nếu được cấu hình và thực hiện các bước xử lý khác. Nếu không thể giải phóng đủ bộ nhớ, một OOM killer có thể chọn tiến trình làm nạn nhân.

Trong môi trường container Linux, cần phân biệt:

- **Memory cgroup OOM (memcg OOM):** một memory cgroup hoặc cgroup con không thể cấp thêm bộ nhớ trong giới hạn mà cgroup đó được phép dùng. Kernel xử lý OOM trong phạm vi memory cgroup bị ảnh hưởng.
- **Global/host OOM:** toàn host không còn đủ bộ nhớ có thể sử dụng để đáp ứng yêu cầu cấp phát. Kernel xử lý OOM ở phạm vi hệ thống; tiến trình được chọn có thể thuộc host service hoặc một container.
- **Memory pressure chưa có OOM kill:** kernel phải reclaim nhiều, tiến trình bị stall hoặc container bị throttling, nhưng chưa có process nào bị kill.
- **Orchestrator eviction:** ví dụ kubelet chủ động evict Pod khi node có `MemoryPressure`; đây là quyết định của orchestrator, khác với kernel OOM killer.

### 2. Vì sao container có thể OOM dù host còn RAM?

Memory cgroup giới hạn lượng bộ nhớ được tính cho nhóm tiến trình. Ví dụ host có 64 GiB RAM còn khả dụng, nhưng container chỉ được cấp `memory.max=512MiB`. Khi workload cần vượt ngưỡng này, kernel có thể reclaim trong cgroup hoặc kích hoạt memcg OOM dù host vẫn còn nhiều RAM.

```text
Host RAM: 64 GiB
Host available: 40 GiB

Container A memory.max: 512 MiB
Container A memory.current: 510 MiB
Container A cần thêm: 80 MiB

Kết quả có thể xảy ra:
- Kernel reclaim bộ nhớ trong cgroup A.
- Nếu không đủ, memcg OOM được kích hoạt.
- Một tiến trình trong cgroup A có thể bị kill.
- Các container khác vẫn hoạt động vì host còn bộ nhớ.
```

Ngược lại, nếu container không có memory limit hữu hạn hoặc limit rất cao, nó có thể tiếp tục tiêu thụ bộ nhớ cho tới khi gây áp lực lên host. Khi host không còn đủ bộ nhớ, global OOM có thể chọn tiến trình trong container đó hoặc một tiến trình khác làm nạn nhân.

Memory limit là ranh giới bảo vệ tài nguyên của host và workload khác; nó không tạo thêm RAM vật lý. Tổng limit của các container có thể lớn hơn RAM host, nhưng khi nhiều workload đồng thời dùng gần mức tối đa, host vẫn có thể rơi vào áp lực bộ nhớ.

### 3. So sánh memcg OOM và host-wide OOM

| Tiêu chí | Memory cgroup OOM | Global/host OOM |
|---|---|---|
| Phạm vi thiếu bộ nhớ | Một memory cgroup hoặc nhánh cgroup | Toàn hệ thống host |
| Nguyên nhân thường gặp | `memory.max` hoặc giới hạn cgroup bị chạm; reclaim trong cgroup không đủ | `MemAvailable` thấp, reclaim/swap không đủ, tổng nhu cầu host vượt khả năng đáp ứng |
| RAM host còn trống | Có thể còn nhiều | Thường rất thấp hoặc kernel không tìm được bộ nhớ đáp ứng |
| Nạn nhân | Tiến trình thuộc cgroup bị OOM | Tiến trình global OOM killer chọn, có thể nằm trong container hoặc host |
| Tín hiệu quan trọng | `memory.events` có `oom`, `oom_kill`; kernel log có thông tin memcg/constraint | Kernel log ghi global OOM/`CONSTRAINT_NONE`; host PSI và memory metrics cho thấy áp lực toàn máy |
| Ảnh hưởng | Thường tập trung vào một container/cgroup | Có thể ảnh hưởng nhiều container, daemon và dịch vụ host |
| Hướng xử lý | Điều chỉnh limit, giảm memory footprint hoặc phân tích leak của workload | Tìm nguồn tiêu thụ toàn host, điều chỉnh tổng tải/capacity/swap và phân bổ lại tài nguyên |

Hai trường hợp không loại trừ nhau. Một host đang thiếu RAM có thể đồng thời có container chạm `memory.max`. Khi đó kernel có thể xử lý memcg OOM trước, trong khi các tiến trình khác vẫn chịu global memory pressure. Cần dựa trên bằng chứng tại đúng thời điểm sự cố thay vì gán một nguyên nhân duy nhất từ dashboard.

### 4. Memory accounting trong cgroup

Memory cgroup không chỉ tính heap của ứng dụng. Tùy kernel và cgroup mode, lượng memory được tính có thể bao gồm:

- Anonymous memory: heap, stack và các trang bộ nhớ riêng của tiến trình.
- File-backed memory/page cache: dữ liệu file được cache trong RAM.
- Shared memory và một số loại memory mapping.
- Kernel memory được tính theo cơ chế và phiên bản cgroup.
- Một số cấu trúc mạng, slab hoặc dữ liệu kernel liên quan tới cgroup.

Do đó, so sánh riêng heap JVM hoặc RSS của một process với `memory.max` có thể không giải thích hết memory usage của container. Nhiều process trong cùng cgroup cùng chia sẻ giới hạn; page cache và bộ nhớ kernel được tính vào cgroup cũng có thể làm tổng usage tăng.

Với cgroup v2, `memory.current` biểu thị lượng bộ nhớ hiện được tính cho cgroup. `memory.stat` phân rã usage thành các loại như `anon`, `file`, `kernel`, `slab` và những trường khác tùy kernel. Các giá trị này giúp nhận diện workload đang tăng anonymous memory hay file cache.

### 5. Các file cgroup v2 cần đọc

Trên Linux host dùng unified cgroup v2, các file thường gặp gồm:

| File | Ý nghĩa |
|---|---|
| `memory.current` | Bộ nhớ hiện đang được tính cho cgroup |
| `memory.max` | Giới hạn cứng; `max` nghĩa là không đặt giới hạn tại cgroup đó |
| `memory.high` | Ngưỡng áp lực mềm; vượt ngưỡng làm reclaim/throttling tăng, không trực tiếp đồng nghĩa OOM kill |
| `memory.low` | Mức bảo vệ mềm khi reclaim dưới áp lực |
| `memory.min` | Mức bảo vệ mạnh hơn đối với reclaim trong phạm vi khả năng phân bổ của ancestor |
| `memory.events` | Bộ đếm sự kiện có tính phân cấp từ cgroup con |
| `memory.events.local` | Bộ đếm sự kiện phát sinh trực tiếp tại cgroup hiện tại |
| `memory.stat` | Thống kê chi tiết các loại bộ nhớ được tính |
| `memory.swap.current` | Swap hiện đang được tính cho cgroup |
| `memory.swap.max` | Giới hạn swap của cgroup |
| `memory.oom.group` | Điều khiển xử lý OOM theo nhóm cgroup khi được bật |

Đọc các giá trị cơ bản trong container nếu cgroup filesystem được mount và có quyền đọc:

```bash
docker exec app sh -c '
  printf "current="; cat /sys/fs/cgroup/memory.current
  printf "max="; cat /sys/fs/cgroup/memory.max
  printf "high="; cat /sys/fs/cgroup/memory.high
  printf "swap.current="; cat /sys/fs/cgroup/memory.swap.current
  printf "swap.max="; cat /sys/fs/cgroup/memory.swap.max
  cat /sys/fs/cgroup/memory.events
'
```

Không phải image nào cũng có shell hoặc `cat`; có thể đọc từ host qua đường dẫn cgroup tương ứng. Đường dẫn cgroup phụ thuộc runtime, systemd slice, Docker cgroup driver và cấu trúc cgroup cha. Không giả định mọi container đều nằm tại một path cố định như `/sys/fs/cgroup/docker/<id>`.

### 6. Đọc `memory.events` để tìm dấu hiệu OOM

Trong cgroup v2, `memory.events` thường có các bộ đếm:

| Counter | Ý nghĩa khái quát |
|---|---|
| `low` | Sự kiện reclaim liên quan ngưỡng `memory.low` theo cơ chế bảo vệ |
| `high` | Số lần tiến trình bị throttle hoặc direct reclaim do vượt `memory.high` |
| `max` | Số lần usage chạm/vượt `memory.max` và kích hoạt xử lý giới hạn |
| `oom` | Số lần cgroup OOM killer được kích hoạt trong cgroup |
| `oom_kill` | Số tiến trình thuộc cgroup bị kill bởi bất kỳ OOM killer nào |
| `oom_group_kill` | Số lần xử lý OOM theo nhóm được thực hiện, nếu kernel hỗ trợ counter này |

Ví dụ:

```text
low 0
high 18
max 7
oom 2
oom_kill 2
oom_group_kill 0
```

Nếu `max` và `oom` tăng cùng thời điểm với `oom_kill`, đó là bằng chứng mạnh cho memcg OOM. Nếu chỉ thấy `oom_kill` tăng, chưa thể kết luận cgroup tự vượt `memory.max`, vì counter này cũng có thể tăng khi một tiến trình trong cgroup bị global OOM killer chọn. Cần kết hợp `memory.events.local`, counter trước/sau, kernel log và host memory pressure.

`memory.events` có tính phân cấp: nó có thể phản ánh sự kiện phát sinh trong cgroup con. `memory.events.local` chỉ phản ánh sự kiện tại cgroup hiện tại. Khi kiểm tra container có cgroup con hoặc process được chia thành nhóm, cần xác định đúng cgroup path và hiểu sự khác biệt này.

Các counter là số tích lũy từ thời điểm cgroup được tạo. So sánh snapshot trước và sau sự cố có giá trị hơn đọc một con số đơn lẻ; container recreate sẽ tạo cgroup mới và reset bộ đếm tương ứng.

### 7. Đọc `memory.stat` để biết loại bộ nhớ tăng

Khi `memory.current` cao, `memory.stat` giúp tìm thành phần chính:

```bash
cat /sys/fs/cgroup/memory.stat
```

Một số key thường gặp trên cgroup v2:

| Key | Diễn giải |
|---|---|
| `anon` | Anonymous memory, thường gồm heap/stack và vùng nhớ riêng |
| `file` | File-backed memory, gồm page cache và một số mapping file |
| `kernel` | Bộ nhớ kernel được tính cho cgroup |
| `slab` | Kernel slab memory |
| `sock` | Bộ nhớ socket được tính trong một số cấu hình/kernel |
| `file_dirty` | Trang file đang dirty, chờ ghi ra storage |
| `file_writeback` | Trang file đang trong quá trình writeback |

Tên và chi tiết các trường phụ thuộc kernel. Không cộng mọi dòng trong `memory.stat` với nhau vì một số trường là thành phần con hoặc phân loại chồng lấn. Dùng tài liệu kernel tương ứng và so sánh xu hướng.

Nếu `anon` tăng liên tục, phân tích heap, native allocation, thread stack hoặc memory leak. Nếu `file` tăng mạnh, xem workload đọc file, cache hoặc mapping file; không mặc định đây là leak ứng dụng. Nếu `kernel`/`slab` tăng, xem socket, filesystem, kernel object và hành vi mạng.

### 8. Dấu hiệu host-wide memory pressure

Host-wide pressure cần được kiểm tra từ góc nhìn máy chủ, không chỉ từ một container. Trên Linux host, các nguồn dữ liệu hữu ích gồm:

```bash
# Tổng quan RAM và swap
free -h
cat /proc/meminfo

# Memory pressure stall information
cat /proc/pressure/memory

# Thống kê VM theo thời gian
vmstat 1 10

# Kernel log liên quan OOM
journalctl -k --since "30 minutes ago" | grep -i -E 'oom|out of memory|killed process'
```

Các chỉ dấu cần xem:

- `MemAvailable` trong `/proc/meminfo`: ước lượng bộ nhớ có thể cấp cho workload mới mà không cần swap quá mức; thường hữu ích hơn chỉ nhìn `MemFree`.
- `SwapFree`, swap in/out và `vmstat si/so`: cho biết host có đang dùng swap hoặc liên tục trao đổi trang với storage hay không.
- `/proc/pressure/memory`: PSI thể hiện thời gian task bị stall do chờ bộ nhớ; `some` và `full` tăng kéo dài cho thấy áp lực có ảnh hưởng tới workload.
- `pgscan`, `pgsteal`, direct reclaim và các counter VM: giúp đánh giá kernel phải reclaim nhiều hay không.
- OOM messages trong kernel log: cho biết thời điểm, constraint, memory cgroup và tiến trình bị chọn nếu kernel ghi đủ thông tin.

`MemFree` thấp không tự động đồng nghĩa host sắp OOM vì Linux dùng RAM nhàn rỗi làm page cache. `MemAvailable`, PSI, reclaim, swap và kernel log cho bức tranh đầy đủ hơn.

### 9. Phân biệt memory cgroup OOM trong kernel log

Kernel log là nguồn bằng chứng quan trọng để biết OOM xảy ra ở phạm vi nào. Tùy kernel và distro, thông báo có thể chứa:

- `constraint=CONSTRAINT_MEMCG` hoặc thông tin `oom_memcg`: gợi ý OOM bị giới hạn bởi memory cgroup.
- `constraint=CONSTRAINT_NONE`, `global_oom` hoặc thông báo tương đương: gợi ý global/host OOM.
- `task_memcg`: cgroup chứa tiến trình bị chọn làm nạn nhân.
- `oom-kill`, `Killed process`, PID, command và bộ nhớ của task.

Ví dụ minh họa dạng log memcg:

```text
Memory cgroup out of memory: Killed process 1234 (java)
oom_memcg=/system.slice/docker-<container-id>.scope
task_memcg=/system.slice/docker-<container-id>.scope
```

Ví dụ minh họa dạng log global:

```text
Out of memory: Killed process 5678 (postgres)
constraint=CONSTRAINT_NONE
global_oom
task_memcg=/system.slice/docker-<another-container>.scope
```

Đây là ví dụ rút gọn; định dạng log thay đổi theo kernel. Một dòng `task_memcg` chỉ nói tiến trình nạn nhân thuộc cgroup nào, không tự nó chứng minh OOM là memcg hay global. Cần đọc các dòng xung quanh, constraint, `oom_memcg` và counter cgroup.

### 10. Vì sao `OOMKilled=true` chưa đủ để xác định phạm vi?

Docker có thể hiển thị trạng thái:

```bash
docker inspect --format \
  'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Error={{.State.Error}}' \
  app
```

`OOMKilled=true` là tín hiệu runtime ghi nhận tiến trình/container bị OOM kill. Nó hữu ích để phân biệt với một số dạng exit bình thường, nhưng không phải báo cáo đầy đủ về phạm vi cgroup hay host. Global OOM killer cũng có thể chọn process thuộc container làm nạn nhân.

Exit code `137` thường biểu thị tiến trình kết thúc do `SIGKILL` (128 + signal 9). Nhưng `SIGKILL` có thể do OOM killer, người vận hành chạy `kill -9`, timeout của runtime khi stop, hoặc công cụ khác. Do đó:

- `137` không đủ để kết luận OOM.
- `OOMKilled=true` củng cố giả thuyết OOM nhưng chưa chỉ ra memcg hay global OOM.
- `memory.events` và kernel log giúp xác định cơ chế.
- Host PSI, `MemAvailable`, swap và OOM log giúp xác định host-wide pressure.

### 11. So sánh `docker stats` với cgroup metrics

`docker stats` cung cấp cái nhìn nhanh về memory usage và memory limit:

```bash
docker stats
docker stats --no-stream app
```

Tuy nhiên, số liệu hiển thị không nhất thiết giống hoàn toàn `memory.current`. Trên Linux, Docker CLI thường trừ một phần cache (đặc biệt cache file) khỏi số memory usage hiển thị để đưa ra con số gần với cách người vận hành nhìn memory workload. Cgroup accounting vẫn tính các loại memory theo quy tắc kernel. Vì vậy, đừng kỳ vọng `docker stats` luôn bằng `memory.current`.

Để phân tích sâu:

1. Dùng `docker stats` để phát hiện container có usage cao hoặc tăng bất thường.
2. Dùng `docker inspect` để xác định cấu hình limit runtime.
3. Dùng `memory.current`, `memory.max` và `memory.stat` để xem accounting của cgroup.
4. Dùng `memory.events` để tìm sự kiện limit/OOM.
5. Đối chiếu host metrics và kernel log để xác định áp lực có vượt khỏi một container hay không.

### 12. Cgroup v1: các chỉ dấu tương ứng

Một số hệ thống cũ vẫn dùng cgroup v1 hoặc hybrid hierarchy. Tên file và cách tổ chức khác cgroup v2. Với memory controller v1, các file thường gặp:

| File cgroup v1 | Ý nghĩa |
|---|---|
| `memory.usage_in_bytes` | Memory usage hiện tại được tính cho cgroup |
| `memory.limit_in_bytes` | Memory limit |
| `memory.max_usage_in_bytes` | Mức usage cao nhất đã ghi nhận |
| `memory.failcnt` | Số lần usage chạm/vượt limit trong quá trình charge |
| `memory.oom_control` | Trạng thái/thông tin điều khiển OOM của memory cgroup |
| `memory.stat` | Thống kê phân loại memory theo controller v1 |

`memory.failcnt` tăng cho biết cgroup đã gặp tình huống charge không đáp ứng được limit, nhưng không đồng nghĩa mỗi lần tăng đều đã kill process. Cần đọc `memory.oom_control`, kernel log và trạng thái runtime để xác nhận OOM kill.

Đường dẫn cgroup v1 thường nằm dưới hierarchy memory controller, nhưng vị trí thực tế phụ thuộc mount và cgroup driver. Không áp dụng tên file v2 như `memory.current` hoặc `memory.events` cho v1.

### 13. `memory.high` và áp lực trước khi OOM

Trên cgroup v2, `memory.high` là ngưỡng điều tiết. Khi cgroup vượt ngưỡng, tiến trình có thể bị đưa vào direct reclaim và chịu throttling. Mục đích là tạo áp lực có kiểm soát trước khi chạm hard limit `memory.max`.

Nếu `memory.events` cho thấy `high` tăng liên tục nhưng `oom` chưa tăng, workload có thể đang chịu latency do reclaim dù chưa có OOM kill. Đây là tín hiệu cần điều tra sớm:

- Kiểm tra `memory.current` có thường xuyên vượt `memory.high` không.
- Xem PSI memory của cgroup nếu kernel cung cấp `memory.pressure`.
- Xem loại memory trong `memory.stat`.
- Kiểm tra ứng dụng có cache không giới hạn hoặc batch size quá lớn.
- Điều chỉnh `memory.high`, `memory.max` và concurrency theo năng lực host.

Không nên tăng `memory.max` ngay khi thấy `high` tăng. Trước hết cần xác định workload có thực sự cần thêm bộ nhớ hay đang giữ cache/heap không cần thiết.

### 14. PSI: đo thời gian workload bị stall vì bộ nhớ

Pressure Stall Information (PSI) đo tỷ lệ thời gian task bị chậm do thiếu một tài nguyên. Với memory, `/proc/pressure/memory` trên host thường có dạng:

```text
some avg10=2.50 avg60=1.20 avg300=0.40 total=1234567
full avg10=0.20 avg60=0.05 avg300=0.01 total=12345
```

- `some`: ít nhất một task bị stall do memory pressure trong khoảng thời gian được tính.
- `full`: tất cả non-idle task trong phạm vi đo bị stall đồng thời do memory pressure.
- `avg10`, `avg60`, `avg300`: tỷ lệ trung bình theo các cửa sổ thời gian.
- `total`: tổng thời gian stall tích lũy theo đơn vị microsecond.

Giá trị PSI tăng kéo dài cho biết áp lực đang làm giảm tiến độ công việc, ngay cả khi chưa có OOM kill. Host PSI cho góc nhìn toàn máy; cgroup v2 có thể cung cấp `memory.pressure` cho phạm vi cgroup nếu kernel hỗ trợ. So sánh hai phạm vi giúp xác định pressure tập trung ở một container hay lan rộng trên host.

### 15. OOM killer chọn tiến trình nào?

Khi phải kill process, kernel sử dụng điểm OOM score và các yếu tố liên quan để chọn nạn nhân. `/proc/<pid>/oom_score` cho điểm ước lượng mức dễ bị chọn; `oom_score_adj` cho phép điều chỉnh ưu tiên trong phạm vi được phép.

```bash
cat /proc/1234/oom_score
cat /proc/1234/oom_score_adj
```

Không nên tùy tiện đặt `oom_score_adj=-1000` cho mọi process quan trọng. Điều này có thể khiến tiến trình khác bị kill thay thế và làm host mất ổn định. Trong container, quyền điều chỉnh có thể bị hạn chế; hành vi OOM selection còn chịu ảnh hưởng bởi cgroup OOM scope và `memory.oom.group`.

Với `memory.oom.group=1`, cgroup có thể được xử lý như một đơn vị khi memcg OOM, thay vì chỉ kill một process riêng lẻ, tùy kernel và điều kiện. Không giả định tất cả container đều bật group OOM; kiểm tra giá trị cgroup thực tế.

### 16. Global OOM có thể giết tiến trình trong container

Container không phải máy ảo có RAM vật lý riêng. Các container trên cùng Linux host chia sẻ kernel và bộ nhớ vật lý. Cgroup giới hạn và accounting workload, nhưng global memory allocator và OOM killer vẫn hoạt động ở phạm vi host.

Ví dụ host có 8 GiB RAM và nhiều container:

| Thành phần | Memory usage minh họa |
|---|---:|
| Docker daemon và host services | 1.2 GiB |
| Container A | 2.8 GiB |
| Container B | 2.0 GiB |
| Container C | 1.5 GiB |
| Kernel/page cache và workload khác | 1.0 GiB |
| Tổng nhu cầu được tính | 8.5 GiB |

Nếu host không có đủ reclaimable memory hoặc swap, global OOM có thể chọn một process thuộc Container A, B, C hoặc host service. Container bị ảnh hưởng có thể hiển thị exit `137`/`OOMKilled`, dù cgroup của nó chưa chạm `memory.max`.

Trong trường hợp này, tăng memory limit của container bị kill thường không giải quyết vấn đề; thậm chí có thể làm host pressure nặng hơn. Cần xác định workload nào chiếm memory toàn máy, tổng limit có vượt khả năng host không, có memory leak ở daemon/sidecar hay không và capacity có đủ cho peak load không.

### 17. Phân biệt kernel OOM với eviction của orchestrator

Trong Kubernetes, kubelet theo dõi áp lực tài nguyên node. Khi node rơi vào `MemoryPressure`, kubelet có thể evict Pod theo QoS class, priority và eviction policy trước khi kernel global OOM xảy ra. Eviction là quyết định của kubelet, không đồng nhất với memcg OOM hay global OOM killer.

| Sự kiện | Nguồn quyết định | Dấu hiệu thường gặp |
|---|---|---|
| Container memory cgroup OOM | Kernel memory controller | `OOMKilled`, cgroup `oom`/`oom_kill`, kernel log memcg |
| Host global OOM | Kernel global OOM killer | Kernel log global OOM, host pressure cao; có thể kill process container |
| Pod eviction | Kubelet | Pod reason `Evicted`, node `MemoryPressure`, event eviction |
| Container restart vì process exit | Runtime/orchestrator theo policy | Restart count tăng, exit state; không nhất thiết là OOM |

Với Kubernetes, kiểm tra:

```bash
kubectl describe pod <pod-name>
kubectl get events --sort-by=.lastTimestamp
kubectl describe node <node-name>
kubectl top node
kubectl top pod --containers
```

`kubectl top` phụ thuộc metrics pipeline và là số liệu quan sát, không thay thế kernel/cgroup counters. Khi Pod bị evict, xem event và kubelet log; khi container state là `OOMKilled`, đối chiếu memory limit và kernel log của node.

### 18. Quy trình điều tra một container bị OOM

Khi một container thoát bất thường, thu thập bằng chứng theo thứ tự:

1. **Xác định container và thời điểm:** ghi container ID, image digest, service, host và timestamp.
2. **Kiểm tra trạng thái runtime:** xem exit code, `OOMKilled`, restart count và error.
3. **Đọc limit thực tế:** dùng `docker inspect` để xem memory limit đã áp dụng, không chỉ đọc Compose file.
4. **Đọc cgroup counters:** snapshot `memory.current`, `memory.max`, `memory.events`, `memory.events.local`, `memory.stat`.
5. **Đọc kernel log:** tìm `oom-kill`, `oom_memcg`, `CONSTRAINT_MEMCG`, `CONSTRAINT_NONE`, `global_oom` và PID bị kill.
6. **Đánh giá host pressure:** xem `MemAvailable`, swap, PSI memory, vmstat và memory của các container khác.
7. **Xác định loại memory:** kiểm tra `anon`, `file`, `kernel`, `slab` và số process/thread.
8. **So sánh theo thời gian:** xác định counter nào tăng trước/sau sự cố và container nào tăng usage.
9. **Chọn hành động:** điều chỉnh limit, giảm concurrency, xử lý leak, thay đổi cache hoặc tăng capacity theo nguyên nhân.
10. **Xác minh sau sửa:** theo dõi OOM counters, PSI, restart count và latency trong chu kỳ tải tương đương.

### 19. Lệnh điều tra thực tế trên Docker host

Thu thập thông tin container:

```bash
docker inspect --format \
  'Name={{.Name}} Status={{.State.Status}} Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Restarts={{.RestartCount}} MemoryLimit={{.HostConfig.Memory}}' \
  <container-id>

docker stats --no-stream
docker events --since 30m --filter container=<container-id>
```

Xem host memory và pressure:

```bash
free -h
grep -E 'MemTotal|MemFree|MemAvailable|SwapTotal|SwapFree' /proc/meminfo
cat /proc/pressure/memory
vmstat 1 10
```

Xem kernel log:

```bash
sudo journalctl -k --since "30 minutes ago" \
  | grep -i -E 'oom|out of memory|killed process|memory cgroup'
```

Tìm PID init của container và cgroup path:

```bash
docker inspect --format '{{.State.Pid}}' <container-id>
cat /proc/<container-init-pid>/cgroup
```

Trên Linux host, PID init của container có thể dùng để tra `/proc/<pid>/cgroup`, từ đó tìm cgroup path thực tế. Sau khi xác định đúng path trong hierarchy cgroup v2, đọc các file `memory.*` từ host. Đường dẫn cụ thể phụ thuộc cgroup driver và systemd scope; không dùng một path giả định cho mọi Docker host.

### 20. Tình huống minh họa và cách kết luận

**Tình huống A: Container chạm memory limit, host còn dư RAM.**

- `memory.current` gần `memory.max`.
- `memory.events` tăng `max`, `oom` và `oom_kill`.
- Kernel log chỉ ra `CONSTRAINT_MEMCG` hoặc `oom_memcg` tương ứng.
- Host `MemAvailable` còn cao, PSI host không tăng đáng kể.

Kết luận phù hợp: memcg OOM. Điều tra memory footprint của container, heap/cache, concurrency và mức limit.

**Tình huống B: Container bị kill trong lúc host hết RAM.**

- `memory.current` của container thấp hơn `memory.max`.
- `oom_kill` có thể tăng nhưng không có bằng chứng `oom` do cgroup tự kích hoạt.
- Kernel log chỉ ra global OOM/`CONSTRAINT_NONE`.
- `MemAvailable` rất thấp, PSI host tăng, reclaim/swap cao; nhiều workload cùng bị chậm.

Kết luận phù hợp: host-wide OOM. Xác định tổng memory consumption, giới hạn các workload khác và capacity host.

**Tình huống C: Ứng dụng chậm nhưng không có OOM kill.**

- `memory.current` thường xuyên vượt `memory.high` hoặc `memory.events high` tăng.
- PSI memory của cgroup hoặc host tăng.
- `oom` và `oom_kill` không tăng.

Kết luận phù hợp: memory pressure/reclaim đang làm giảm hiệu năng, chưa có bằng chứng OOM kill. Phân tích cache, working set, swap và mức concurrency.

### 21. Các lỗi diễn giải thường gặp

| Nhận định sai | Vì sao chưa đủ căn cứ | Bằng chứng cần thêm |
|---|---|---|
| Exit code `137` nghĩa là OOM | `SIGKILL` có thể do người vận hành, timeout hoặc công cụ khác | Docker state, event và kernel log |
| `OOMKilled=true` chứng minh container vượt limit | Process trong container có thể bị global OOM killer chọn | Cgroup `oom` counter, `memory.max` và host OOM log |
| `MemFree` thấp nghĩa host hết RAM | Linux dùng RAM làm page cache có thể reclaim | `MemAvailable`, PSI, reclaim và swap |
| `docker stats` phải bằng `memory.current` | Docker CLI có thể trừ cache trong số liệu Linux | Cgroup `memory.current` và `memory.stat` |
| `memory.events oom_kill` chứng minh memcg OOM | Counter này có thể tính process bị kill bởi bất kỳ OOM killer nào | `oom`, `max`, `memory.events.local` và kernel log |
| Tăng memory limit luôn sửa được OOM | Có thể host mới là phạm vi thiếu bộ nhớ | Host-wide usage, PSI, swap và global OOM log |
| Container limit thấp hơn RAM host nên không thể ảnh hưởng host | Nhiều container, daemon và kernel cùng dùng RAM; tổng limit có thể overcommit | Tổng working set và capacity planning |
| Pod Evicted là kernel OOM kill | Kubelet có thể chủ động eviction khi node MemoryPressure | Pod events, node conditions và kubelet log |

### 22. Cách phòng ngừa memcg OOM và host-wide OOM

Đối với từng container:

- Đặt memory limit dựa trên working set và peak load đo được, có headroom cho native memory và page cache.
- Theo dõi `memory.current`, `memory.stat`, `memory.events` và xu hướng theo thời gian.
- Giới hạn heap, cache, batch size, concurrency và số thread phù hợp.
- Xử lý memory leak; không chỉ tăng limit để che dấu tăng trưởng bất thường.
- Dùng `memory.high` như ngưỡng cảnh báo/điều tiết nếu kiến trúc và runtime hỗ trợ.
- Cấu hình swap có chủ đích; hiểu trade-off latency và giới hạn swap của cgroup.

Đối với toàn host:

- Capacity plan dựa trên tổng working set và peak đồng thời, không cộng đơn giản các hard limit rồi giả định host sẽ luôn đáp ứng.
- Giữ headroom cho kernel, Docker daemon, logging, monitoring, filesystem cache và host services.
- Theo dõi `MemAvailable`, PSI, swap, reclaim và global OOM log.
- Tránh overcommit quá mức khi các workload có peak cùng thời điểm.
- Tách workload có đặc tính memory khác nhau và đặt giới hạn phù hợp.
- Dùng node eviction policy/orchestrator đúng cách và cảnh báo sớm `MemoryPressure`.
- Đánh giá RAM host hoặc phân tán workload nếu nhu cầu hợp lệ vượt capacity.

### 23. Checklist kết luận phạm vi OOM

- [ ] Xác định đúng container ID, PID và thời điểm bị kill.
- [ ] Xem `ExitCode`, `OOMKilled`, `RestartCount` và Docker events.
- [ ] Đọc memory limit thực tế từ container inspect và cgroup.
- [ ] So sánh `memory.current` với `memory.max`.
- [ ] So sánh counter `memory.events` trước/sau, đặc biệt `max`, `oom`, `oom_kill`.
- [ ] Kiểm tra `memory.events.local` nếu cgroup có cây con.
- [ ] Đọc kernel log để tìm `CONSTRAINT_MEMCG`, `oom_memcg`, `CONSTRAINT_NONE` hoặc `global_oom`.
- [ ] Kiểm tra host `MemAvailable`, swap, PSI và reclaim.
- [ ] Xem memory của các container và host service khác trong cùng thời điểm.
- [ ] Phân biệt kernel OOM với kubelet eviction hoặc process bị SIGKILL thủ công.
- [ ] Chỉ điều chỉnh container limit sau khi xác định phạm vi và loại memory tăng.
- [ ] Xác minh sau thay đổi bằng counter, PSI, restart và latency.

Memory cgroup OOM cho biết một nhóm tiến trình đã chạm giới hạn bộ nhớ được áp dụng cho nó; global OOM cho biết toàn host không thể đáp ứng nhu cầu cấp phát và có thể chọn bất kỳ tiến trình phù hợp nào, kể cả tiến trình trong container. Exit `137` và `OOMKilled` là tín hiệu khởi đầu, không phải kết luận cuối cùng. Khi đối chiếu `memory.max`, `memory.events`, `memory.stat`, kernel log, `MemAvailable` và PSI ở đúng thời điểm, người vận hành có thể xác định phạm vi sự cố và chọn biện pháp phù hợp: giảm memory footprint hoặc điều chỉnh limit của container, hay cân bằng lại tải và capacity của toàn host.
