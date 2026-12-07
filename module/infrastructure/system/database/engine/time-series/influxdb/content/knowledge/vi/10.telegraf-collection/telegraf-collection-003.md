# Thu thập CPU, bộ nhớ, đĩa, mạng và tiến trình bằng Telegraf

> **Chương:** Thu thập với Telegraf  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Cấu hình các input plugin hệ thống của Telegraf để thu thập tài nguyên máy chủ và tiến trình đang chạy; hiểu ý nghĩa metric, khác biệt giữa bộ đếm và gauge, lựa chọn chu kỳ lấy mẫu, quyền truy cập và cách xác minh dữ liệu đã đến InfluxDB.

## 1. Từ trạng thái máy chủ đến chuỗi metrics có thể quan sát

Một máy chủ ứng dụng có thể phản hồi chậm dù tiến trình vẫn sống. CPU có thể bão hòa, bộ nhớ khả dụng giảm, phân vùng đĩa gần đầy, thiết bị lưu trữ chờ I/O lâu, giao diện mạng bị drop packet hoặc số kết nối TCP tăng bất thường. Nếu chỉ thu thập một chỉ số tổng quát như CPU, người vận hành khó phân biệt nguyên nhân.

Telegraf cung cấp các **input plugin** chuyên biệt để thu thập metrics hệ điều hành. Mỗi plugin đọc nguồn dữ liệu tương ứng rồi tạo metric nội bộ gồm measurement, tags, fields và timestamp. Ví dụ:

- CPU → measurement `cpu`, tag `cpu` phân biệt `cpu-total` hoặc từng core, field `usage_user`, `usage_idle`…
- Bộ nhớ → measurement `mem`, field `available`, `used_percent`, `swap_free`…
- Dung lượng filesystem → measurement `disk`, tag `path`/`device`, field `free`, `used_percent`, inode…
- Lưu lượng và hoạt động block device → measurement `diskio`, tag `name`, field `read_bytes`, `write_bytes`, `io_time`…
- Mạng → measurement `net`, tag `interface`, field `bytes_recv`, `bytes_sent`, `drop_in`…
- Trạng thái kết nối → các measurement `netstat` như `tcp_established`, `tcp_time_wait`, `udp_socket`.
- Tiến trình → `processes` tổng hợp số process theo trạng thái; `procstat` theo dõi tài nguyên của tiến trình được chọn.

Luồng thu thập:

```mermaid
flowchart TD
    A["Hệ điều hành / kernel / process"] --> B["Telegraf input plugins"]
    B --> C["CPU / mem / disk / diskio / net / netstat / processes / procstat"]
    C --> D["Telegraf metrics: measurement, tags, fields, timestamp"]
    D --> E["Processors (tùy chọn)"]
    E --> F["Output plugin"]
    F --> G["InfluxDB bucket / database"]
    G --> H["Dashboard, truy vấn và cảnh báo"]
```

Các plugin CPU, memory, disk, network và process phần lớn là **polling input**: Telegraf gọi plugin theo chu kỳ, đọc trạng thái tại thời điểm đó rồi phát metric. Chúng không tự tạo sự kiện cho mọi thay đổi nhỏ giữa hai lần lấy mẫu. Chu kỳ 10 giây phù hợp cho nhiều dashboard vận hành cơ bản; sự cố diễn ra nhanh hơn chu kỳ có thể không được nhìn thấy.

**Kết quả học tập:** biết chọn plugin đúng câu hỏi, đọc được các field quan trọng, cấu hình thu thập theo host và service, nhận biết quyền hệ điều hành cần thiết, và kiểm chứng end-to-end thay vì chỉ thấy Telegraf khởi động thành công.

## 2. Chọn plugin theo câu hỏi vận hành

| Nhu cầu | Plugin | Measurement thường gặp | Câu hỏi trả lời |
|---|---|---|---|
| Tải CPU tổng và từng core | `inputs.cpu` | `cpu` | CPU user/system/idle/iowait thay đổi ra sao? |
| RAM và swap | `inputs.mem` | `mem` | Còn bao nhiêu bộ nhớ khả dụng? Swap có tăng không? |
| Dung lượng filesystem/inode | `inputs.disk` | `disk` | Mount point nào gần đầy? |
| Throughput và độ trễ I/O block device | `inputs.diskio` | `diskio` | Disk đang đọc/ghi bao nhiêu? Có queue hoặc I/O wait không? |
| Byte, packet, error, drop trên interface | `inputs.net` | `net` | Interface nào tăng lưu lượng hoặc lỗi? |
| TCP state và UDP socket count | `inputs.netstat` | `netstat` và các measurement liên quan | Có nhiều connection established/time_wait/close_wait không? |
| Số process theo trạng thái | `inputs.processes` | `processes` | Máy có bao nhiêu process running, sleeping, zombie? |
| CPU/RAM/I/O của một dịch vụ cụ thể | `inputs.procstat` | `procstat`, `procstat_lookup` | Tiến trình InfluxDB/Nginx/ứng dụng đang dùng tài nguyên ra sao? |

Hai cặp plugin dễ nhầm:

- `disk` đo **khả năng chứa dữ liệu của filesystem/mount point**; `diskio` đo **hoạt động đọc/ghi của thiết bị block**. Đĩa có thể còn 80% dung lượng nhưng I/O đang bão hòa.
- `processes` đếm **toàn hệ thống theo trạng thái process**; `procstat` theo dõi **một tiến trình hoặc nhóm tiến trình được lọc**. Một máy có 300 process sleeping chưa nói được Nginx đang tiêu thụ bao nhiêu RAM.

Không bật mọi plugin chỉ vì có sẵn. Chọn metric gắn với câu hỏi, SLA và hành động xử lý; sau đó đo tải do agent tạo ra.

## 3. CPU: phân biệt tổng CPU, từng core và các trạng thái

### 3.1. Plugin `inputs.cpu`

CPU input thu thập trạng thái sử dụng CPU của hệ thống. Hai lựa chọn chính:

- `percpu = true`: phát metric riêng cho từng CPU/core logic, thường có tag `cpu=cpu0`, `cpu=cpu1`…
- `totalcpu = true`: phát metric tổng hệ thống, thường có tag `cpu=cpu-total`.

Có thể bật cả hai để vừa quan sát tổng thể vừa tìm core bị lệch tải. Nếu chỉ cần dashboard tổng, tắt per-CPU giúp giảm số series và dữ liệu. Plugin còn có `collect_cpu_time` để lấy thời gian CPU tích lũy thô và `report_active` để phát tổng thời gian/usage không-idle; tài liệu lưu ý `time_active` bao gồm `iowait`.

Ví dụ:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  collect_cpu_time = false
  report_active = false
```

Các field thường gặp:

| Field | Ý nghĩa |
|---|---|
| `usage_user` | Tỷ lệ CPU chạy mã user |
| `usage_system` | Tỷ lệ CPU ở kernel/system |
| `usage_idle` | Tỷ lệ CPU idle |
| `usage_iowait` | Thời gian CPU chờ I/O (trên nền tảng có cung cấp) |
| `usage_irq`, `usage_softirq` | Xử lý interrupt và soft interrupt |
| `usage_steal` | Thời gian hypervisor lấy CPU của VM (khi nền tảng có cung cấp) |
| `time_user`, `time_system`, `time_idle` | Bộ đếm thời gian CPU tích lũy khi bật raw CPU time |

Các field availability phụ thuộc hệ điều hành. Trên Linux, plugin đọc `/proc/stat`; các field phần trăm được tính từ **hai lần lấy mẫu gần nhất**. Vì vậy không nên diễn giải field usage như một counter tích lũy. `time_*` mới là thời gian tích lũy khi được bật.

### 3.2. Cách đọc CPU đúng

Giả sử một host có 8 core:

- `cpu=cpu-total, usage_user=35` nghĩa là khoảng 35% năng lực CPU tổng đang ở user mode theo khoảng lấy mẫu.
- `cpu=cpu2, usage_user=95` có thể chỉ ra một core bị tải nặng, dù trung bình tổng máy vẫn thấp.
- `usage_idle` giảm đồng thời `usage_user` tăng có thể phản ánh workload ứng dụng.
- `usage_iowait` tăng có thể là dấu hiệu CPU đang chờ hoàn thành I/O, nhưng cần đối chiếu `diskio`, latency ứng dụng và các chỉ số khác.
- `usage_steal` tăng trên VM có thể cho thấy hypervisor contention; không quy ngay cho code ứng dụng.

Không cộng các phần trăm của tất cả core rồi so trực tiếp với `usage_active` của tổng CPU. Một số dashboard hiển thị mỗi core riêng; số core và cách tổng hợp phải rõ.

### 3.3. Ví dụ line protocol minh họa

```text
cpu,cpu=cpu-total,host=app-01 usage_user=21.4,usage_system=8.1,usage_idle=68.7,usage_iowait=1.8 1735689600000000000
cpu,cpu=cpu0,host=app-01 usage_user=45.0,usage_system=10.0,usage_idle=43.0,usage_iowait=2.0 1735689600000000000
```

Đây là dữ liệu minh họa, không phải kết quả đo từ một máy thật. `host` thường được Telegraf gắn tự động theo hostname; tag `cpu` phân biệt tổng với từng core.

## 4. Bộ nhớ: nhìn available, used, cache và swap

### 4.1. Plugin `inputs.mem`

Memory input thu thập trạng thái bộ nhớ vật lý và một số thống kê bổ sung theo nền tảng:

```toml
[[inputs.mem]]
  collect_extended = false
```

Các field thường gặp:

| Field | Ý nghĩa |
|---|---|
| `total` | Tổng RAM theo cách hệ điều hành báo cáo |
| `used` | Bộ nhớ đang được tính là đã dùng |
| `used_percent` | Tỷ lệ bộ nhớ đã dùng theo phép tính của plugin/OS |
| `available` | Ước lượng bộ nhớ có thể cấp cho ứng dụng mà không cần swap |
| `available_percent` | Tỷ lệ bộ nhớ khả dụng |
| `free` | Bộ nhớ hiện được báo là free |
| `cached`, `buffered` | Bộ nhớ cache/buffer trên hệ điều hành có cung cấp |
| `swap_total`, `swap_free` | Dung lượng swap tổng và còn trống |

Field có sẵn khác nhau theo OS. `collect_extended = true` yêu cầu thêm thống kê từ `/proc/meminfo` trên Linux hoặc performance counters trên Windows. Những field mở rộng có thể gồm `active_anon`, `inactive_file`, `page_tables`, `commit_total`…; chỉ bật khi dashboard/cảnh báo thực sự cần.

### 4.2. Vì sao `free` thấp chưa chắc là thiếu RAM?

Linux sử dụng RAM nhàn rỗi để cache filesystem và dữ liệu có thể thu hồi. Vì vậy `free` thấp nhưng `available` vẫn cao có thể là trạng thái bình thường. Khi đánh giá áp lực bộ nhớ, hãy xem `available_percent`, xu hướng `swap_free`/swap activity, memory pressure và lỗi OOM thay vì chỉ cảnh báo khi `free` dưới một ngưỡng cố định.

`used_percent` cũng cần hiểu theo cách tính của plugin và hệ điều hành. Đừng tự tính lại bằng công thức khác rồi so với dashboard có sẵn mà không thống nhất định nghĩa.

### 4.3. Ví dụ phân tích

Giả sử một máy có:

- `total` = 32 GiB
- `free` = 1 GiB
- `cached` = 10 GiB
- `available` = 9 GiB
- `swap_free` giảm đều trong 30 phút

Chỉ nhìn `free` có thể gây cảnh báo sớm; `available` cho thấy hệ điều hành còn khả năng cấp phát. Nhưng nếu `available` tiếp tục giảm và swap activity tăng, cần xem thêm process memory và tốc độ tăng RSS để tìm tiến trình gây áp lực.

## 5. Dung lượng filesystem: plugin `inputs.disk`

### 5.1. Đo theo mount point

Disk input thu thập dung lượng và inode của các filesystem. Các tag quan trọng thường gồm:

- `path`: mount point, ví dụ `/`, `/var/lib/influxdb`, `/data`.
- `device`: thiết bị hoặc volume.
- `fstype`: loại filesystem như ext4, xfs, ntfs.
- `mode`: mount read-write hoặc read-only.
- `label`: nhãn volume nếu nền tảng cung cấp.

Các field thường gặp:

| Field | Đơn vị | Ý nghĩa |
|---|---|---|
| `total`, `used`, `free` | Byte | Dung lượng filesystem |
| `used_percent` | % | Tỷ lệ đã dùng theo công thức plugin |
| `inodes_total`, `inodes_used`, `inodes_free` | Số inode | Khả năng tạo file |
| `inodes_used_percent` | % | Tỷ lệ inode đã sử dụng |

Ví dụ cấu hình giới hạn các mount point cần giám sát:

```toml
[[inputs.disk]]
  mount_points = ["/", "/var", "/var/lib/influxdb", "/data"]
  ignore_fs = ["tmpfs", "devtmpfs", "devfs", "iso9660", "overlay", "aufs", "squashfs"]
```

Thay đường dẫn bằng mount point thực tế của máy. Mặc định plugin thu thập mọi mount point; `mount_points` giúp giới hạn phạm vi, còn `ignore_fs` loại các filesystem không cần theo dõi. Với máy có nhiều container/overlay mount, lọc hợp lý giúp tránh số lượng metric lớn và cảnh báo trùng.

### 5.2. Lưu ý về `used_percent`

Telegraf tính `used_percent` theo:

```text
used / (used + free) * 100
```

Cách tính này khác `used / total` mà một số lệnh hệ thống hiển thị, vì dung lượng dành riêng/không khả dụng cho user thường ảnh hưởng mẫu số. Vì vậy, dashboard có thể lệch vài phần trăm so với `df` tùy filesystem và quyền. Hãy so sánh đúng trường và hiểu định nghĩa trước khi kết luận metric sai.

### 5.3. Theo dõi inode cùng dung lượng

Filesystem có thể còn nhiều byte nhưng hết inode vì tạo quá nhiều file nhỏ. Một cảnh báo chỉ dựa vào `used_percent` sẽ bỏ sót trường hợp này. Nên theo dõi cả `inodes_used_percent` cho các phân vùng chứa cache, queue, log và thư mục spool.

Với InfluxDB data directory, hãy theo dõi mount thực sự chứa dữ liệu và WAL, không chỉ mount root. Nếu đường dẫn là symlink hoặc bind mount, xác nhận `path` mà plugin báo cáo để tránh dashboard theo dõi nhầm volume.

### 5.4. Thu thập trong container

Khi chạy Telegraf trong container nhưng muốn đo filesystem **host**, cần mount filesystem host vào container ở chế độ phù hợp và cấu hình đường dẫn proc/host prefix. Nếu không, plugin có thể chỉ thấy namespace mount của container. Đừng dùng privileged mode hoặc mount host read-write chỉ để thu thập nếu không cần; giới hạn quyền và mount read-only khi phù hợp.

## 6. Hoạt động thiết bị lưu trữ: plugin `inputs.diskio`

### 6.1. Phân biệt dung lượng và I/O

`inputs.diskio` đo hoạt động block device, không phải phần trăm filesystem đã dùng. Nó thường tạo measurement `diskio` với tag `name` là tên thiết bị; có thể có tag serial tùy cấu hình/nền tảng.

Cấu hình cơ bản:

```toml
[[inputs.diskio]]
  # Mặc định thu thập thiết bị mà hệ điều hành/plugin phát hiện.
  # Có thể giới hạn khi đã xác định tên device:
  # devices = ["sda", "nvme0n1"]
  skip_serial_number = true
```

Tên device khác nhau giữa Linux, VM, cloud volume, macOS và Windows. Đừng hardcode `sda` nếu máy thực tế dùng `nvme0n1` hoặc tên volume khác. Khi cần, chạy `lsblk` hoặc công cụ hệ điều hành để đối chiếu.

### 6.2. Field counter và gauge

| Field | Loại | Đơn vị/ý nghĩa |
|---|---|---|
| `reads`, `writes` | Counter | Số yêu cầu đọc/ghi hoàn tất |
| `read_bytes`, `write_bytes` | Counter | Byte đã đọc/ghi |
| `read_time`, `write_time` | Counter | Millisecond chờ I/O |
| `io_time` | Counter | Millisecond thiết bị có request I/O đang xếp hàng |
| `weighted_io_time` | Counter | Thời gian chờ có trọng số theo số request |
| `iops_in_progress` | Gauge | Số I/O đã gửi tới driver nhưng chưa hoàn tất |
| `io_util` | Gauge | Tỷ lệ thời gian thiết bị bận, nếu nền tảng cung cấp |
| `io_await` | Gauge | Thời gian trung bình cho một I/O, ms |
| `io_svctm` | Gauge | Thời gian phục vụ I/O, ms, theo plugin/nền tảng |

Các counter tăng dần theo thời gian; để tính throughput hoặc IOPS, cần tính **chênh lệch giữa hai lần lấy mẫu chia cho thời gian**. Không lấy trung bình trực tiếp các giá trị `read_bytes` tích lũy để gọi là tốc độ đọc.

Ví dụ: lần 1 `read_bytes=1.000.000.000`, lần 2 sau 10 giây `read_bytes=1.020.000.000`; tốc độ đọc trung bình khoảng 2.000.000 byte/s trong khoảng đó. Nếu counter reset sau reboot hoặc thiết bị thay đổi, derivative âm cần được xử lý, không coi là lưu lượng âm.

### 6.3. Đọc dấu hiệu nghẽn I/O

- `iops_in_progress` tăng kéo dài: có request đang chờ hoàn tất.
- `io_await` tăng: thời gian trung bình cho I/O tăng.
- `io_util` gần 100% trong thời gian dài: thiết bị thường xuyên bận; cần xem workload và đặc tính thiết bị.
- `read_bytes`/`write_bytes` tăng cao nhưng latency ổn định có thể là throughput bình thường.
- `weighted_io_time` tăng nhanh có thể phản ánh nhiều request cùng chờ.

Không có một ngưỡng I/O chung cho HDD, SSD, NVMe, SAN hoặc cloud volume. Đánh giá theo baseline của thiết bị và SLA ứng dụng.

## 7. Mạng: plugin `inputs.net` và `inputs.netstat`

### 7.1. `inputs.net` — traffic theo interface

Network input thu thập số byte, packet và lỗi trên từng giao diện. Mặc định plugin đọc các interface đang up và loại loopback; có thể cấu hình `interfaces` để chỉ định interface cụ thể hoặc pattern.

```toml
[[inputs.net]]
  # Thay bằng interface thật của máy.
  interfaces = ["eth0", "ens*"]
```

Field thường gặp:

| Field | Ý nghĩa |
|---|---|
| `bytes_sent`, `bytes_recv` | Tổng byte gửi/nhận |
| `packets_sent`, `packets_recv` | Tổng packet gửi/nhận |
| `err_in`, `err_out` | Lỗi nhận/gửi |
| `drop_in`, `drop_out` | Packet bị drop |
| `speed` | Tốc độ interface theo Mbit/s; có thể là -1 nếu không hỗ trợ |

Tag `interface` cho biết nguồn metric. Trên Linux, plugin còn có thể thu thập thống kê giao thức toàn hệ thống từ `/proc/net/snmp`, với tag `interface=all`. Các cơ chế lấy dữ liệu khác nhau giữa Linux, BSD và macOS; không giả định mọi field bổ sung có mặt trên mọi OS.

`bytes_recv` và `bytes_sent` là **counter tích lũy**. Muốn hiển thị Mbps cần tính delta byte/giây rồi nhân 8 và đổi đơn vị phù hợp. Ví dụ, nếu tăng 12.500.000 byte trong 10 giây thì throughput trung bình khoảng 10 Mbit/s. Đừng coi tổng byte là tốc độ tức thời.

### 7.2. `inputs.netstat` — trạng thái kết nối

`inputs.netstat` không đo byte truyền qua interface. Nó đếm số TCP connection theo trạng thái và số UDP socket. Các trạng thái thường gặp:

- `tcp_established`: kết nối TCP đã thiết lập.
- `tcp_syn_sent`/`tcp_syn_recv`: đang trong quá trình bắt tay.
- `tcp_time_wait`: kết nối đã đóng nhưng còn ở trạng thái TIME_WAIT.
- `tcp_close_wait`: phía remote đã đóng, ứng dụng local cần đóng socket.
- `tcp_listen`: socket đang lắng nghe.
- `udp_socket`: số UDP socket.

Plugin không cần cấu hình bắt buộc:

```toml
[[inputs.netstat]]
```

Trạng thái không có connection có thể **không phát metric** tương ứng thay vì phát field bằng 0. Vì vậy khi dựng dashboard/alert, phải phân biệt “không có metric” với giá trị zero; không suy ra ngay agent lỗi hoặc máy không có socket. Cần xem thêm tình trạng Telegraf và các metric khác.

### 7.3. Khi nào cần `inputs.nstat`?

Trên Linux, `inputs.nstat` có thể thu thập counter giao thức kernel từ `/proc/net/netstat`, `/proc/net/snmp` và `/proc/net/snmp6`. Dùng khi cần đi sâu TCP/IP như retransmission, error hoặc ICMP. Nó bổ sung cho `net` (interface traffic) và `netstat` (connection state), không thay thế hai plugin đó. Vì nhiều field là counter kernel, cách đọc cũng cần tính delta/rate.

## 8. Process: đếm trạng thái toàn máy hay theo dõi một tiến trình?

### 8.1. `inputs.processes` — thống kê tổng thể theo trạng thái

Plugin này đếm tổng số process và phân nhóm theo trạng thái như running, sleeping, blocked, stopped, zombie. Trên Linux plugin đọc procfs `/proc`; trên FreeBSD/macOS plugin có thể chạy `ps`. **Plugin processes không hỗ trợ Windows** theo tài liệu hiện hành.

Cấu hình tối thiểu trên Linux/macOS/FreeBSD:

```toml
[[inputs.processes]]
  # Plugin đọc /proc trên Linux; trên BSD/macOS cần ps.
```

Các field có thể gồm:

| Field | Ý nghĩa |
|---|---|
| `total` | Tổng process |
| `running` | Process đang chạy hoặc runnable |
| `sleeping` | Process đang ngủ/chờ |
| `blocked` | Chờ không thể ngắt, thường liên quan I/O |
| `stopped` | Process bị dừng |
| `zombie` | Process đã kết thúc nhưng chưa được parent thu hồi |
| `dead` | Trạng thái dead nếu OS cung cấp |
| `total_threads` | Tổng thread, trên Linux có hỗ trợ |

Một số trạng thái/field phụ thuộc OS và kernel. Ví dụ Linux có thể có `paging`, `parked`; FreeBSD có `wait`. Không so sánh máy Linux và macOS bằng cách giả định mọi trạng thái có cùng định nghĩa và đầy đủ.

**Cảnh báo zombie:** một vài zombie có thể tồn tại ngắn hạn bình thường; cần quan sát xu hướng và parent process. Số zombie tăng liên tục thường đáng điều tra hơn một điểm đơn lẻ.

### 8.2. `inputs.procstat` — theo dõi CPU/RAM của process cụ thể

Nếu muốn biết chính tiến trình InfluxDB, Nginx hoặc ứng dụng Java đang dùng bao nhiêu CPU/RAM, dùng `procstat`. Plugin có thể tìm process theo:

- PID file (`pid_file`).
- Tên executable (`exe`).
- Pattern trên command line (`pattern`).
- User sở hữu (`user`).
- Systemd unit (`systemd_unit`).
- Cgroup hoặc Windows service theo khả năng phiên bản.

Ví dụ Linux theo dõi tiến trình `influxd`:

```toml
[[inputs.procstat]]
  exe = "influxd"
  properties = ["cpu", "memory"]
  # Không thêm PID vào tag nếu không cần theo dõi từng process instance.
```

Plugin có thể phát metric `procstat_lookup` với `pid_count`/`running` để thể hiện kết quả tìm kiếm, và `procstat` cho tiến trình được tìm thấy. Các field thường gặp gồm:

- CPU: `cpu_usage`, `cpu_time_user`, `cpu_time_system`.
- Memory: `memory_rss`, `memory_vms`, `memory_usage`, `memory_swap`.
- Process: `num_threads`, `num_fds`, `status`, `pid`, `ppid`.
- I/O: `read_bytes`, `write_bytes`, `read_count`, `write_count`; một số field chỉ có trên Linux và có thể cần quyền cao.

`properties` giới hạn nhóm dữ liệu cần thu thập, ví dụ `["cpu", "memory"]`. Tài liệu cảnh báo `mmap` có thể gây tải cao; chỉ bật khi có lý do cụ thể. `sockets` cung cấp số liệu socket theo process trên Linux và cần cân nhắc lượng dữ liệu.

### 8.3. PID và cardinality

Nếu mỗi lần restart process có PID mới, gắn PID làm tag sẽ tạo series mới. Với process ngắn hạn hoặc nhiều worker, cardinality có thể tăng nhanh. Hãy ưu tiên tag ổn định như `exe`, `process_name`, `systemd_unit` hoặc `service`; chỉ dùng `tag_with = ["pid"]` khi thật sự cần phân tích từng instance và đã tính chi phí.

PID vẫn có thể là field để tra cứu mà không làm tag set thay đổi. Không dùng full command line làm tag nếu nó chứa path, token, query hoặc tham số động; vừa tăng cardinality vừa có thể làm lộ thông tin nhạy cảm.

### 8.4. Khác biệt Windows

`procstat` có hỗ trợ Windows nhưng mức chi tiết phụ thuộc cách thu thập. Tài liệu gợi ý `win_perf_counters` hoặc `win_wmi` nếu cần thông tin process sâu hơn. `processes` không hỗ trợ Windows; không bật plugin đó trong cấu hình Windows. Thay vào đó, chọn input phù hợp với hệ điều hành và mục tiêu, ví dụ process/service counters hoặc Windows service metrics.

## 9. Cấu hình tổng hợp cho một Linux host

Ví dụ dưới đây gom các plugin chính vào một file TOML. Đây là cấu hình **Telegraf v1 trên Linux**, đầu ra mẫu là InfluxDB 2.x; thay host, mount point, interface, process và thông tin bucket/token theo môi trường thật.

```toml
[agent]
  interval = "10s"
  round_interval = true
  hostname = "app-01"

[global_tags]
  site = "hn-plant"
  environment = "production"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  collect_cpu_time = false
  report_active = false

[[inputs.mem]]
  collect_extended = false

[[inputs.disk]]
  mount_points = ["/", "/var", "/data"]
  ignore_fs = ["tmpfs", "devtmpfs", "devfs", "iso9660", "overlay", "aufs", "squashfs"]

[[inputs.diskio]]
  skip_serial_number = true

[[inputs.net]]
  interfaces = ["eth0"]

[[inputs.netstat]]

[[inputs.processes]]

[[inputs.procstat]]
  exe = "influxd"
  properties = ["cpu", "memory"]

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "factory"
  bucket = "host_metrics"
```

**Trước khi chạy:**

- Đảm bảo interface `eth0` tồn tại; nếu tên thực tế là `ens160` hoặc `enp1s0`, sửa cấu hình.
- Xác nhận mount point `/data` có tồn tại; bỏ mount không cần thiết.
- Nếu host không chạy `influxd`, thay `exe` bằng executable thật cần theo dõi hoặc bỏ `procstat`.
- `inputs.processes` dành cho Linux/FreeBSD/macOS, không đưa vào cấu hình dùng chung cho Windows.
- Token output cần quyền ghi bucket `host_metrics`. Không lưu token trong Git; service Telegraf phải nhận được biến môi trường `INFLUX_TOKEN` theo cách được bảo vệ.
- Không chạy Telegraf bằng root chỉ để “cho mọi plugin hoạt động”. Bắt đầu với user service mặc định, xác định plugin/field nào thiếu quyền rồi cấp quyền tối thiểu cho đúng tài nguyên.

### 9.1. Biến thể cho Windows

Trên Windows, các input `cpu`, `mem`, `disk`, `net` có thể thu thập các metric hệ thống tương ứng theo khả năng OS. Có thể dùng `procstat` với `win_service` hoặc plugin Windows chuyên biệt cho process/service. Không bật `inputs.processes` vì plugin này chỉ hỗ trợ non-Windows. Nếu cần process counters chi tiết, đánh giá `inputs.win_perf_counters`/`inputs.win_wmi` theo version Telegraf.

Ví dụ khung cấu hình Windows (cần kiểm tra tên disk/interface và output endpoint):

```toml
[agent]
  interval = "10s"
  hostname = "win-app-01"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]
  collect_extended = true

[[inputs.disk]]

[[inputs.net]]

# Ví dụ theo dõi Windows service nếu plugin và version đang dùng hỗ trợ.
[[inputs.procstat]]
  win_service = "MyApplicationService"
  properties = ["cpu", "memory"]
```

Không giả định field của memory giống hệt Linux. Các field mở rộng Windows dùng performance counters; hãy đối chiếu trang plugin và kiểm tra output thực tế.

## 10. Từ Telegraf metric đến dữ liệu trong InfluxDB

Một ví dụ output từ CPU:

```text
cpu,cpu=cpu-total,host=app-01,site=hn-plant usage_user=21.4,usage_system=8.1,usage_idle=68.7 1735689600000000000
```

Một ví dụ từ filesystem:

```text
disk,host=app-01,path=/var,device=/dev/sda2,fstype=ext4 used=73400320000i,free=21474836480i,used_percent=77.4 1735689600000000000
```

Một ví dụ network:

```text
net,host=app-01,interface=eth0 bytes_recv=3284081640i,bytes_sent=451838509i,drop_in=4i,err_in=0i 1735689600000000000
```

Một ví dụ process:

```text
procstat,host=app-01,exe=influxd,process_name=influxd cpu_usage=12.5,memory_rss=148643840i,num_threads=18i 1735689600000000000
```

Đây là ví dụ định dạng để nhận diện measurement/tag/field, không phải schema bắt buộc của mọi phiên bản plugin. Field cụ thể và tag được phát phụ thuộc OS, cấu hình, Telegraf version và process thực tế.

### 10.1. Xác minh bằng chế độ test

Chạy một lần thu thập và in metric ra stdout:

```bash
telegraf --config /etc/telegraf/telegraf.conf --test
```

`--test` chạy input, processor và aggregator một lần rồi thoát; **không chạy output plugin**, vì vậy nó giúp kiểm tra plugin đọc được dữ liệu và schema phát ra, nhưng không chứng minh InfluxDB đã nhận metric.

Nếu cần chạy pipeline đầy đủ một lần, bao gồm output, dùng `--once` theo tài liệu Telegraf và quan sát kết quả/log. Sau đó mới chạy service liên tục.

Khi chạy `--once` dưới user `telegraf`, bảo đảm tiến trình đó nhận được biến môi trường `INFLUX_TOKEN` hoặc secret tương ứng. Biến được export trong terminal của user quản trị không tự động truyền sang lệnh `sudo -u telegraf`; với service dài hạn, khai báo secret theo cơ chế environment file/secret store của hệ điều hành và giới hạn quyền đọc.

### 10.2. Chạy service và xem log

Với package DEB/RPM cài Telegraf trên Linux, gói cài đặt tạo systemd unit `telegraf` dùng file `/etc/telegraf/telegraf.conf` và thư mục `/etc/telegraf/telegraf.d`:

```bash
sudo systemctl enable --now telegraf
sudo systemctl status telegraf --no-pager
sudo journalctl -u telegraf -b --no-pager -n 100
```

Sau khi sửa cấu hình, có thể reload service nếu unit hỗ trợ SIGHUP; nếu plugin không reload đúng theo bản, dùng restart có kiểm soát. Trên Windows, Telegraf có lệnh `telegraf.exe service` để cài, khởi động, dừng và kiểm tra service; log được ghi trong Windows Event Viewer theo cấu hình cài đặt.

### 10.3. Query kiểm tra dữ liệu

Với **InfluxDB 2.x**, query Flux đơn giản để xem CPU tổng gần đây:

```flux
from(bucket: "host_metrics")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle" and
    r.cpu == "cpu-total"
  )
  |> last()
```

Nếu không có kết quả, kiểm tra lần lượt:

1. Telegraf có phát measurement `cpu` trong `--test` không?
2. Output plugin đang trỏ đúng URL/org/bucket và token có quyền ghi không?
3. Service có thực sự nhận biến môi trường token không?
4. Hostname/tag có khác bộ lọc query không?
5. Bucket retention và time range có bao phủ timestamp không?
6. Có lỗi type conflict hoặc lỗi ghi trong log Telegraf/InfluxDB không?

Với InfluxDB 1.x, dùng InfluxQL và database/retention policy tương ứng; với InfluxDB 3, dùng SQL/InfluxQL theo sản phẩm. Flux chỉ dành cho các hệ thống còn hỗ trợ Flux như InfluxDB 2.x TSM, không dùng Flux trên InfluxDB 3 Core.

## 11. Chọn chu kỳ lấy mẫu và tránh thu thập quá mức

Chu kỳ thu thập ảnh hưởng độ chi tiết, tải agent, số point và chi phí lưu trữ. Không phải plugin nào cũng cần 1 giây:

| Loại metric | Chu kỳ khởi đầu tham khảo | Lý do |
|---|---:|---|
| CPU và memory host | 10s | Theo dõi xu hướng tải và pressure |
| Dung lượng disk/inode | 30–60s | Thay đổi thường chậm hơn CPU |
| Disk I/O và network counters | 10s | Cần đủ độ phân giải để tính rate |
| TCP connection state | 10–30s | Theo dõi tăng bất thường mà không poll quá dày |
| Process CPU/RAM | 10–30s | Cân bằng độ chi tiết và chi phí tìm process |
| Tiến trình ngắn hạn | Theo nhu cầu, có thể cần event/process exporter khác | Polling có thể bỏ lỡ process tồn tại ngắn hơn interval |

Đây là **điểm bắt đầu**, không phải quy tắc. Với máy nhiều core, nhiều mount hoặc hàng nghìn process, thu thập mỗi giây có thể làm agent tốn CPU và tăng dữ liệu nhanh. Bắt đầu với chu kỳ vừa phải, quan sát plugin internal metrics và điều chỉnh.

### 11.1. Không nhầm counter với gauge

| Metric | Loại thường gặp | Cách đọc |
|---|---|---|
| `usage_idle`, `used_percent`, `available_percent` | Gauge/giá trị tại thời điểm hoặc khoảng đo | Có thể vẽ trực tiếp theo thời gian |
| `bytes_recv`, `bytes_sent` | Counter tích lũy | Tính delta/rate |
| `read_bytes`, `write_bytes` | Counter tích lũy | Tính throughput |
| `reads`, `writes` | Counter tích lũy | Tính IOPS bằng delta/time |
| `iops_in_progress` | Gauge | Giá trị hiện tại |
| `tcp_established` | Count snapshot | Theo dõi số kết nối tại lần poll |
| `pid_count` | Count snapshot | Số PID khớp bộ lọc tại thời điểm lấy mẫu |

Nếu vẽ trực tiếp counter, đồ thị thường chỉ tăng; điều đó không có nghĩa throughput luôn tăng. Muốn tốc độ phải tính chênh lệch theo thời gian và xử lý counter reset.

### 11.2. Kiểm soát số series

Một host có nhiều CPU core, interface, mount point, disk và process có thể tạo nhiều series. Đặc biệt với `procstat`, tag PID hoặc full command line có thể tăng nhanh khi process restart hoặc được sinh theo request.

Giữ tag ổn định như `host`, `site`, `interface`, `path`, `exe`, `systemd_unit`. Chỉ bật per-CPU hoặc PID-level khi câu hỏi vận hành cần đến. Không thêm URL động, request ID hay PID ngắn hạn làm tag chỉ để “có thể lọc sau này”.

## 12. Quyền truy cập và khác biệt hệ điều hành

### 12.1. Nguyên tắc quyền tối thiểu

Telegraf thường chạy bằng user riêng `telegraf`. Một số plugin có thể đọc dữ liệu hệ thống mà không cần root; một số field yêu cầu quyền cao hơn:

- `inputs.disk` trên Linux cần đọc `/proc/self/mounts` và stat filesystem; nếu mount không xuất hiện, thử chạy lệnh đọc dưới user `telegraf` và cấp quyền ACL phù hợp.
- `inputs.diskio` trong container có thể cần quyền truy cập thiết bị hoặc mount thông tin host; không bật privileged mode toàn phần nếu không cần.
- `inputs.procstat` có thể cần quyền root cho disk I/O, số file descriptor hoặc một số dữ liệu process.
- `inputs.processes` trên Linux đọc procfs; chính sách hidepid hoặc container PID namespace có thể giới hạn thông tin.
- User remote qua LDAP/NIS trên POSIX cần công cụ `id` trong PATH và quyền thực thi để resolve username; nếu không, plugin có thể chỉ hiển thị UID.

Bắt đầu bằng quyền mặc định, chạy `--test` dưới đúng user service, xác định field thiếu và chỉ mở quyền cho nguồn dữ liệu đó. Tránh `chmod -R 777` hoặc chạy toàn bộ agent bằng root chỉ để lấy một field.

### 12.2. Khác biệt theo OS

| Plugin | Linux | macOS/FreeBSD | Windows |
|---|---|---|---|
| `cpu` | Có | Có | Có |
| `mem` | Có; nhiều field từ /proc/meminfo | Có, field khác nhau | Có; extended stats qua performance counters |
| `disk` | Có | Có | Có |
| `diskio` | Có | Có | Có, chi tiết phụ thuộc nền tảng |
| `net` | Có; có thêm protocol stats từ procfs | Có; dùng cơ chế hệ thống tương ứng | Có |
| `netstat` | Có | Có | Theo hỗ trợ plugin/platform của Telegraf |
| `processes` | Có; đọc /proc | Có; dùng ps | **Không hỗ trợ** |
| `procstat` | Có | Có | Có, nhưng có thể cần plugin Windows chuyên sâu để xem đầy đủ |

Bảng thể hiện hướng dẫn tổng quát của plugin directory; các field và tính năng chi tiết phải kiểm tra trên bản Telegraf/OS đang cài. Không copy một cấu hình Linux sang Windows rồi kết luận plugin hỏng khi nguồn `/proc` không tồn tại.

## 13. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có measurement `cpu` | Plugin chưa bật, config không được nạp hoặc quyền/OS lỗi | `telegraf --config ... --test`, xem startup log |
| CPU chỉ có tổng, không có từng core | `percpu = false` | Bật `percpu` nếu thật sự cần |
| CPU usage không giống lệnh top | Khoảng lấy mẫu khác, field khác, tổng/core khác | So sánh cùng thời điểm và cùng định nghĩa |
| RAM free thấp nhưng máy vẫn ổn | Linux dùng page cache; available còn cao | Theo dõi `available` và swap, không chỉ `free` |
| Disk mount bị thiếu | `mount_points` lọc sai, ignore_fs, quyền đọc mounts/statfs | Kiểm tra user telegraf đọc `/proc/self/mounts` |
| Disk percent lệch df | Khác công thức mẫu số/khối dành riêng | So sánh `used/(used+free)` và cách df hiển thị |
| Không có `diskio` cho NVMe | Device name, quyền /dev, container namespace hoặc driver | Kiểm tra thiết bị thật và plugin config |
| Network không có interface | Interface down, tên interface sai, mặc định bỏ loopback | Xem `ip link`/`ifconfig` và `interfaces` |
| Bytes network tăng nhưng không biết tốc độ | Đang nhìn counter tích lũy | Tính delta/time, kiểm tra reset |
| Không thấy `tcp_time_wait` | Plugin chỉ phát state có kết nối; không có metric không đồng nghĩa zero | Đối chiếu trạng thái hệ điều hành và thời điểm poll |
| `processes` lỗi trên Windows | Plugin không hỗ trợ Windows | Dùng `procstat` hoặc Windows performance counters |
| `procstat_lookup` có pid_count=0 | Filter exe/pattern/unit không khớp | Kiểm tra process thực, PATH/pgrep và unit name |
| `procstat` thiếu disk_read_bytes | Thiếu quyền hoặc OS không cung cấp field | Kiểm tra user service và plugin support |
| Series tăng sau mỗi lần restart app | PID hoặc command line được dùng làm tag | Giảm tag_with, dùng tag ổn định |
| Test thấy metric nhưng InfluxDB không có data | `--test` không chạy output | Dùng `--once` hoặc service thực, xem log output |
| Telegraf service chạy nhưng token không có | Biến môi trường chỉ tồn tại trong terminal | Đưa secret vào môi trường service đúng cách và kiểm tra permission |
| Một số field mất sau nâng cấp | Thay đổi plugin/OS/version hoặc property config | Đối chiếu release note và plugin documentation |

## 14. Bài thực hành: giám sát một host ứng dụng

### 14.1. Mục tiêu

Thu thập trên một Linux host:

- CPU tổng, RAM khả dụng và swap.
- Dung lượng/inode của root và data mount.
- Throughput block device và network interface.
- Số TCP connection và process theo trạng thái.
- CPU/RSS của tiến trình InfluxDB hoặc ứng dụng đích.

Dùng cấu hình ở mục 9 với output InfluxDB 2.x. Đặt interval 10 giây cho CPU/memory/network, có thể tăng interval disk usage lên 30 giây bằng option per-plugin nếu phù hợp.

### 14.2. Thực hiện

**Bước 1 — Xác nhận tên host và interface:**

```bash
hostname
ip -br link
lsblk
df -hT
free -h
```

Các lệnh này chỉ dùng để xác định tên interface, device, mount point và baseline của máy. Trên macOS/Windows, dùng công cụ tương ứng thay thế.

**Bước 2 — Cấu hình Telegraf:** bật các input plugin trong `telegraf.conf`; thay `eth0`, `/data`, `influxd` bằng giá trị thực. Đảm bảo output trỏ đúng bucket `host_metrics`.

**Bước 3 — Kiểm tra plugin một lần:**

```bash
sudo -u telegraf telegraf \
  --config /etc/telegraf/telegraf.conf \
  --test
```

Nếu service user không đọc được nguồn dữ liệu, đầu ra hoặc log sẽ cho thấy plugin/field gặp lỗi. Không chuyển ngay sang root; xác định chính xác quyền nào còn thiếu.

**Bước 4 — Chạy pipeline ghi một lần trong lab:**

```bash
sudo -u telegraf telegraf \
  --config /etc/telegraf/telegraf.conf \
  --once
```

`--once` chạy pipeline một lần bao gồm output. Kiểm tra log/response; sau đó query trong InfluxDB để xác nhận bucket có dữ liệu.

**Bước 5 — Chạy service liên tục:**

```bash
sudo systemctl enable --now telegraf
sudo systemctl status telegraf --no-pager
sudo journalctl -u telegraf -b --no-pager -n 100
```

### 14.3. Đánh giá kết quả

| Câu hỏi | Metric cần xem | Hướng điều tra |
|---|---|---|
| CPU bão hòa? | `usage_user`, `usage_system`, `usage_iowait`, per-CPU | Phân biệt app CPU, kernel và chờ I/O |
| Thiếu RAM? | `available_percent`, `swap_free`, procstat RSS | Xác định host pressure hay process tăng RAM |
| Disk sắp đầy? | `used_percent`, `inodes_used_percent` theo `path` | Tìm mount và loại file tăng |
| Disk I/O nghẽn? | `io_await`, `io_util`, `iops_in_progress`, throughput | Đối chiếu workload và loại thiết bị |
| Network có lỗi? | `drop_in`, `err_in`, bytes/packets theo interface | Kiểm tra NIC, driver, network path |
| TCP connection bất thường? | `tcp_established`, `tcp_time_wait`, `tcp_close_wait` | Tìm connection leak, churn, backlog |
| Một tiến trình ăn tài nguyên? | `procstat.cpu_usage`, `memory_rss`, `num_threads` | So sánh giữa các process và thời gian |

Không kết luận chỉ từ một metric. Ví dụ CPU iowait cao cần đối chiếu disk latency; network drop cần xem interface và host/virtual switch; process RSS tăng cần xác định đó là cache hợp lệ hay memory leak qua xu hướng.

## 15. Bài tập và lời giải

### Bài 1 — CPU tổng thấp nhưng một core cao

Một máy 8 core báo `cpu-total usage_user=30%`, nhưng `cpu=cpu3 usage_user=98%` liên tục 10 phút.

**Câu hỏi:** có phải metric mâu thuẫn?

**Lời giải:** không. CPU tổng là trung bình theo toàn hệ thống; một core có thể bão hòa trong khi các core khác rảnh. Bật `percpu = true` để xác định thread/process bị giới hạn theo core, sau đó đối chiếu procstat và scheduler/application.

### Bài 2 — RAM free chỉ còn 3%, available còn 35%

**Câu hỏi:** có cần báo động ngay?

**Lời giải:** không chỉ dựa vào free. Linux dùng RAM cho cache có thể thu hồi; xem `available_percent`, swap activity, memory pressure và xu hướng process RSS. Đặt alert theo available thấp kéo dài thay vì free thấp đơn lẻ.

### Bài 3 — Disk còn 60% nhưng ứng dụng ghi chậm

**Câu hỏi:** plugin nào cần bật?

**Lời giải:** `inputs.diskio` để xem read/write throughput, `io_await`, `io_util`, `iops_in_progress`. `inputs.disk` chỉ cho biết filesystem còn dung lượng, không đo latency thiết bị.

### Bài 4 — Mạng truyền nhiều byte nhưng dashboard không có Mbps

**Câu hỏi:** tại sao?

**Lời giải:** `bytes_recv`/`bytes_sent` là counter tích lũy. Cần lấy delta giữa hai sample chia thời gian, đổi byte/s sang bit/s. Kiểm tra reboot/reset counter và không cộng dồn mọi interface nếu đã có tag interface.

### Bài 5 — Process monitor tạo quá nhiều series

**Tình huống:** ứng dụng tạo hàng trăm worker ngắn hạn; cấu hình `procstat` bật `tag_with = ["pid", "cmdline"]`.

**Lời giải:** PID và command line động tạo tag set mới liên tục. Dùng filter theo executable hoặc systemd unit, bỏ PID khỏi tag nếu không cần điều tra từng instance, chỉ giữ field cần thiết và theo dõi series count. Nếu cần forensic từng process ngắn hạn, cân nhắc log/event collector chuyên dụng thay vì metrics time series.

### Câu hỏi tự kiểm tra

1. **`inputs.disk` và `inputs.diskio` khác nhau?** Một plugin đo dung lượng filesystem; plugin kia đo hoạt động I/O của block device.
2. **`inputs.processes` có theo dõi RSS từng process?** Không; nó đếm process theo trạng thái. Dùng `procstat` cho tài nguyên từng process.
3. **`inputs.net` trả byte/s?** Không, `bytes_recv`/`bytes_sent` là counter; phải tính rate.
4. **`used_percent` của disk luôn giống df?** Không nhất thiết; plugin dùng `used/(used+free)`.
5. **`free` thấp luôn là thiếu RAM?** Không, xem `available` và swap.
6. **`percpu=false` có bỏ metric CPU tổng không?** Không nếu `totalcpu=true`.
7. **Vì sao tránh PID tag mặc định?** PID thay đổi, tạo cardinality cao khi process restart/short-lived.
8. **Telegraf `--test` có ghi vào InfluxDB không?** Không; dùng `--once` hoặc chạy service để kiểm tra output.
9. **Có thể chạy `inputs.processes` trên Windows không?** Không; dùng plugin Windows phù hợp hoặc `procstat`.
10. **Disk I/O latency cao có thể xảy ra khi disk còn trống?** Có; dung lượng và hiệu năng I/O là hai vấn đề khác nhau.

## 16. Tài liệu Telegraf chính thức

- [Collect data with input plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/).
- [CPU Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/cpu/).
- [Memory Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/mem/).
- [Disk Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/disk/).
- [DiskIO Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/diskio/).
- [Network Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/net/).
- [Network Connection Statistics Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/netstat/).
- [Processes Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/processes/).
- [Procstat Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/procstat/).
- [Run Telegraf as a service](https://docs.influxdata.com/telegraf/v1/administer/run-as-service/).
- [Test and configure Telegraf input plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/).

**Ghi nhớ:** `cpu` trả lời máy đang sử dụng năng lực xử lý ra sao; `mem` cho biết bộ nhớ khả dụng và áp lực RAM; `disk` đo dung lượng filesystem; `diskio` đo throughput/latency thiết bị; `net` đo traffic interface; `netstat` quan sát trạng thái kết nối; `processes` đếm trạng thái process toàn máy; `procstat` theo dõi tài nguyên process được chọn. Chọn đúng plugin, hiểu counter/gauge và quyền truy cập của OS giúp chuỗi metrics phản ánh đúng tình trạng máy chủ, hỗ trợ truy vấn, dashboard và cảnh báo trong InfluxDB.
