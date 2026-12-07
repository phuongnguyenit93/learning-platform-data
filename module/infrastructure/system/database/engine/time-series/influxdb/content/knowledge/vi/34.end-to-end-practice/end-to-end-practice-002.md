# Thu thập số đo máy chủ bằng Telegraf và kiểm chứng dữ liệu đầu vào

> **Chương:** Thực hành tổng hợp  
> **Phạm vi:** Dựng một Telegraf agent trên máy chủ Linux, thu thập CPU, RAM, filesystem, disk I/O, network và thông tin hệ thống; xác minh metric ngay tại agent; gửi dữ liệu đến InfluxDB; sau đó query để chứng minh dữ liệu có đúng measurement, tag, field và timestamp. Bài cũng chỉ ra cách thay output plugin khi đích là InfluxDB 1.x, 2.x hoặc 3.x.
>
> **Kết quả cần đạt:** Cài và kiểm tra phiên bản Telegraf; hiểu pipeline input–processor–aggregator–output; cấu hình sáu input host phổ biến; phân biệt tag với field; chạy chế độ test và one-shot; ghi dữ liệu vào đúng database/bucket; query xác minh trên từng thế hệ InfluxDB; và xử lý được các lỗi thường gặp về quyền đọc hệ điều hành, filter, hostname, interval và output.

## 1. Mục tiêu và kiến trúc bài thực hành

Telegraf là agent thu thập metric theo plugin. Mỗi input plugin đọc một nguồn dữ liệu, chuẩn hóa thành metric có measurement, tags, fields và timestamp. Agent có thể thêm global tags, chạy processors/aggregators rồi gửi metric qua output plugin đến InfluxDB.

Bài thực hành dùng một máy chủ làm nguồn dữ liệu và một database/bucket riêng để dễ kiểm chứng. Luồng dữ liệu:

~~~text
Linux host
  |
  +-- /proc, /sys, filesystem, network interfaces
  |
  v
Telegraf agent
  |
  +-- inputs.cpu
  +-- inputs.mem
  +-- inputs.disk
  +-- inputs.diskio
  +-- inputs.net
  +-- inputs.system
  |
  v
Global tags + processors (nếu có)
  |
  v
Output plugin phù hợp với InfluxDB version
  |
  v
InfluxDB database / bucket
  |
  v
Flux (v2) / InfluxQL (v1) / SQL hoặc InfluxQL (v3)
~~~

Ta sẽ kiểm tra dữ liệu theo hai lớp:

1. **Input verification:** Telegraf có đọc được chỉ số từ hệ điều hành và in metric ra stdout không?
2. **Storage verification:** Output plugin có gửi metric đến đúng InfluxDB resource không, và query có tìm thấy đúng point không?

Không nên bắt đầu bằng dashboard. Nếu input chưa tạo ra metric, dashboard không thể hiển thị. Nếu input có metric nhưng database không có, cần kiểm tra output và kết nối trước khi sửa query.

### 1.1. Chuẩn bị thông tin trước khi cấu hình

Ghi lại các giá trị sau cho môi trường lab:

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Hostname | srv-01 | Nhận diện máy chủ trong tag host |
| Environment | staging | Phân biệt production/staging |
| Role | web | Phân loại vai trò máy chủ |
| Region/site | ap-southeast-1 | Nhóm máy theo vị trí |
| Telegraf interval | 10s | Chu kỳ thu thập |
| InfluxDB URL | http://127.0.0.1:8086 | Địa chỉ server |
| Destination | server-metrics | Bucket v2 hoặc database v1/v3 |
| Output plugin | influxdb_v2 | Chọn theo version đích |

Không dùng tên ví dụ nếu chúng không phản ánh môi trường thực. Đặc biệt, host phải ổn định và duy nhất trong phạm vi nơi lưu dữ liệu.

---

## 2. Chọn input plugin cho số đo máy chủ

Không cần tự viết script để đọc từng file trong /proc nếu Telegraf đã có input plugin phù hợp. Với bài thực hành cơ bản, sáu plugin sau cung cấp bộ metric nền tảng.

| Input plugin | Measurement mặc định | Dữ liệu chính | Tags thường gặp |
| --- | --- | --- | --- |
| inputs.cpu | cpu | CPU usage, CPU time theo trạng thái | cpu như cpu-total, cpu0 |
| inputs.mem | mem | RAM và swap | host |
| inputs.disk | disk | Dung lượng filesystem, inode | path, device, fstype, mode |
| inputs.diskio | diskio | Số lần I/O, bytes, thời gian chờ | name, đôi khi serial |
| inputs.net | net | Bytes, packets, lỗi và drops theo interface | interface |
| inputs.system | system | Load average, uptime, số CPU và users | host |

Các plugin này có trong Telegraf v1 và hỗ trợ nhiều hệ điều hành. Tuy nhiên, tên field và khả năng thu thập chi tiết có thể khác theo nền tảng. Ví dụ, inputs.mem có các field phụ thuộc hệ điều hành; inputs.diskio trên Linux lấy số liệu từ kernel disk statistics.

### 2.1. CPU: phân biệt tổng CPU và từng core

inputs.cpu thu thập các trạng thái CPU. Hai tùy chọn quan trọng:

- percpu = true: tạo metric cho từng CPU/core.
- totalcpu = true: tạo metric tổng, thường nhận diện bằng tag cpu=cpu-total.

Các field thường dùng:
- usage_user: phần trăm thời gian CPU chạy user code.
- usage_system: phần trăm thời gian chạy kernel/system.
- usage_idle: phần trăm thời gian nhàn rỗi.
- usage_iowait: thời gian chờ I/O, tùy nền tảng.
- time_user, time_system, time_idle: CPU time dạng số tích lũy.

Ví dụ khi percpu=true và totalcpu=true, cùng một thời điểm có thể có các series cpu=cpu-total, cpu=cpu0, cpu=cpu1, ... Nếu chỉ muốn dashboard tổng quan, lọc cpu=cpu-total; nếu cần tìm core nóng, giữ các series từng core.

CPU busy có thể ước lượng bằng 100 - usage_idle. Không cộng usage_user + usage_system rồi mặc định coi đó là toàn bộ busy nếu workload còn dùng nice, irq, softirq, steal hoặc các trạng thái khác.

### 2.2. RAM: đọc used và available cùng nhau

inputs.mem thu thập memory statistics. Các field thường dùng:
- total, used, free.
- used_percent.
- available, available_percent.
- cached, buffered, swap_total, swap_free trên các nền tảng hỗ trợ.

Trên Linux, bộ nhớ cache có thể được hệ điều hành dùng để tăng tốc I/O và có thể được thu hồi. Vì vậy, free thấp không tự động có nghĩa máy chủ sắp hết RAM. Khi đánh giá áp lực bộ nhớ, xem đồng thời available_percent, used_percent, swap và xu hướng theo thời gian.

### 2.3. Filesystem: phân biệt mount point và device

inputs.disk tạo metric theo filesystem/mount point. Các tag phổ biến:
- path: mount point, ví dụ /, /var, /data.
- device: thiết bị hoặc volume.
- fstype: loại filesystem.
- mode: read-write hoặc read-only.

Các field thường dùng:
- total, used, free (bytes).
- used_percent.
- inodes_total, inodes_used, inodes_free.
- inodes_used_percent.

Một chi tiết cần biết khi so sánh với lệnh df: Telegraf tính used_percent theo used / (used + free), không phải used / total. Các filesystem đặc biệt như tmpfs, overlay, squashfs có thể cần được loại khỏi dashboard dung lượng ổ đĩa vật lý.

### 2.4. Disk I/O: counter khác gauge

inputs.diskio thu thập số liệu theo thiết bị block. Các field thường gặp:
- reads, writes: số request I/O hoàn tất.
- read_bytes, write_bytes: tổng bytes đọc/ghi.
- read_time, write_time, io_time: thời gian tính bằng milliseconds.
- iops_in_progress: số I/O đang chờ.
- io_util, io_await: các chỉ số dạng gauge khi nền tảng hỗ trợ.

reads, writes, read_bytes và write_bytes là counter tăng dần. Muốn tính throughput bytes/second hoặc IOPS, phải lấy chênh lệch giữa các mẫu chia cho thời gian thực tế giữa hai mẫu. Không vẽ trực tiếp giá trị counter như thể nó là tốc độ tức thời.

### 2.5. Network: theo dõi từng interface

inputs.net thu thập số liệu interface. Mặc định plugin lấy các interface đang up và bỏ loopback. Có thể giới hạn bằng interfaces sau khi xác định tên card mạng.

Các field thường dùng:
- bytes_sent, bytes_recv.
- packets_sent, packets_recv.
- err_in, err_out.
- drop_in, drop_out.
- speed nếu driver cung cấp.

Tag interface cho phép phân biệt eth0, ens5, enp1s0 hoặc tên tương ứng của hệ điều hành. bytes_sent và bytes_recv là tổng byte tích lũy, không phải byte/giây.

### 2.6. System: load average và uptime

inputs.system cung cấp thông tin hệ thống như:
- load1, load5, load15: load average trong 1, 5 và 15 phút.
- uptime: số giây máy đã hoạt động.
- n_cpus, n_physical_cpus: số CPU logic/vật lý.
- n_users và số người dùng duy nhất nếu hệ điều hành và quyền truy cập cho phép.

Load average không phải phần trăm CPU. Trên máy có nhiều core, load 4 có ý nghĩa khác máy chỉ có một core. Đọc load cùng CPU utilization và số CPU để tránh cảnh báo sai.

---

## 3. Thiết kế tag và field trước khi bật thu thập

Telegraf tự tạo measurement theo tên input plugin, thêm tag host từ hostname của máy và ghi các giá trị quan sát thành fields.

Ví dụ một point CPU:

~~~text
cpu,cpu=cpu-total,environment=staging,host=srv-01,role=web usage_idle=91.7,usage_user=5.1,usage_system=2.2 1765101600000000000
~~~

Trong ví dụ:
- cpu là measurement.
- cpu, environment, host, role là tags.
- usage_idle, usage_user, usage_system là fields.
- Số cuối là timestamp Unix theo nanosecond.

### 3.1. Dùng tag cho chiều phân nhóm ổn định

Các tag phù hợp:
- host: hostname ổn định.
- environment: production, staging, development.
- role: web, worker, database.
- region hoặc site.
- cpu: cpu-total, cpu0, cpu1.
- path: mount point.
- interface: tên network interface.
- name: tên block device.

Các field phù hợp:
- Phần trăm CPU/RAM/disk.
- Bytes, packets, IOPS counters.
- Load average.
- Uptime.
- Các giá trị số đo khác.

Không đưa giá trị thay đổi liên tục hoặc gần như duy nhất vào tag nếu không cần truy vấn theo nó. PID, request ID, timestamp dạng chuỗi hoặc command line có thể làm cardinality tăng mạnh. Đặt chúng thành field hoặc loại khỏi bộ metric host nếu không có use case rõ ràng.

### 3.2. Global tags và host tag

[global_tags] áp dụng tag chung lên tất cả metric, ví dụ environment, role, region. Telegraf mặc định thêm tag host từ hostname của máy. Có thể đặt hostname trong [agent] để chuẩn hóa tên; chỉ đặt omit_hostname=true nếu đã có một host identity khác và hiểu ảnh hưởng tới query.

Không tạo global tag host khác với hostname agent nếu không chủ ý. Tránh đổi hostname giữa các lần chạy, vì cùng một máy sẽ bị tách thành nhiều series.

### 3.3. Cardinality khi thu thập nhiều máy

Nếu có 500 máy và mỗi máy thu 6 measurement, cardinality còn phụ thuộc số giá trị của các tag như CPU core, mount path, device và interface. Điều này là bình thường nếu các chiều đó có số lượng giới hạn.

Cần tránh:
- Tag process_id có thể thay đổi liên tục.
- Tag container_id nếu container được tạo/hủy liên tục mà không có nhu cầu phân tích.
- Tag request_id hoặc UUID cho từng request.
- Tag chứa timestamp hoặc giá trị metric.

Giữ tag set nhất quán giữa các máy giúp query và dashboard dễ tái sử dụng.

---

## 4. Cấu hình Telegraf cho bài lab

Ví dụ dưới đây dùng Linux host, Telegraf v1 và InfluxDB OSS 2.x làm đích chính. Cấu hình input có thể tái sử dụng cho các phiên bản InfluxDB khác; chỉ thay output plugin theo phần 7.

Tạo hoặc chỉnh file /etc/telegraf/telegraf.conf:

~~~toml
[global_tags]
  environment = "staging"
  role = "web"
  region = "ap-southeast-1"

[agent]
  interval = "10s"
  round_interval = true
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  hostname = "srv-01"
  omit_hostname = false

[[inputs.cpu]]
  percpu = true
  totalcpu = true
  collect_cpu_time = false

[[inputs.mem]]
  collect_extended = false

[[inputs.disk]]
  mount_points = ["/"]
  ignore_fs = ["tmpfs", "devtmpfs", "devfs", "iso9660", "overlay", "aufs", "squashfs"]

[[inputs.diskio]]
  devices = ["*"]

[[inputs.net]]
  # Mặc định thu các interface đang up, trừ loopback.
  # Sau khi kiểm tra tên interface, có thể giới hạn:
  # interfaces = ["ens*", "eth*"]

[[inputs.system]]
  include = ["cpus", "load", "uptime"]

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "platform"
  bucket = "server-metrics"
  timeout = "5s"
~~~

### 4.1. Giải thích phần agent

- interval = "10s": thu thập metric mỗi 10 giây.
- round_interval = true: căn thời điểm thu thập theo ranh giới interval.
- flush_interval = "10s": gửi metric theo chu kỳ; không đặt nhỏ hơn interval nếu không có lý do.
- metric_batch_size = 1000: giới hạn số metric trong một batch gửi.
- metric_buffer_limit = 10000: giới hạn số metric được giữ trong buffer cho mỗi output.
- hostname = "srv-01": chuẩn hóa tag host.
- omit_hostname = false: giữ tag host trên metric.

Các giá trị batch/buffer ở đây là cấu hình lab. Production cần chọn theo số plugin, số host, kích thước metric, khả năng InfluxDB và thời gian outage có thể chấp nhận.

### 4.2. Giải thích phần input

inputs.cpu bật cả per-CPU và tổng CPU. Nếu chỉ cần một metric tổng quan, có thể đặt percpu = false để giảm số series.

inputs.mem dùng cấu hình mặc định và không bật extended fields trong bài lab. Nếu cần các field chi tiết Linux từ /proc/meminfo, có thể bật collect_extended = true sau khi đánh giá khối lượng dữ liệu.

inputs.disk giới hạn mount point / để lab ngắn gọn. Khi vận hành thật, bổ sung /var, /data hoặc các mount point quan trọng. ignore_fs bỏ các filesystem tạm hoặc overlay không đại diện cho dung lượng lưu trữ cần giám sát.

inputs.diskio lấy thống kê theo thiết bị. Nếu hệ thống có nhiều device hoặc thiết bị ảo, xem output của telegraf --test để quyết định có giới hạn devices hay không.

inputs.net mặc định thu interface đang up, không bao gồm loopback. Chỉ cấu hình interfaces khi đã biết tên interface thực tế.

inputs.system chỉ lấy số CPU, load average và uptime để giữ bài lab tập trung. Có thể thêm os hoặc users nếu cần thông tin hệ điều hành và số phiên đăng nhập.

### 4.3. Bảo vệ token

Không commit token vào Git và không đưa token thật vào ví dụ cấu hình dùng chung. Telegraf hỗ trợ biến môi trường theo cú pháp dollar-brace; ví dụ trên yêu cầu process Telegraf có biến INFLUX_TOKEN trong environment.

Trong production:
- Dùng secret store hoặc secret manager nếu môi trường hỗ trợ.
- Cấp token chỉ có quyền ghi vào bucket đích.
- Dùng HTTPS/TLS khi truyền qua mạng không tin cậy.
- Đảm bảo service account chạy Telegraf đọc được secret.
- Không bật debug logging ở mức có thể làm lộ header/token.

### 4.4. Kiểm tra tên interface và filesystem trước khi chạy

Trên Linux:

~~~bash
ip -brief link
df -h
lsblk
~~~

Các lệnh này giúp xác định tên network interface, mount point và block device. Không sao chép eth0 hoặc /dev/sda từ máy khác nếu máy lab dùng ens5, nvme0n1 hoặc tên khác.

---

## 5. Kiểm chứng input trước khi ghi vào InfluxDB

Đây là bước quan trọng nhất của bài thực hành. Phải xác nhận Telegraf đọc được metric trước khi điều tra database hoặc dashboard.

### 5.1. Xác nhận phiên bản và plugin có sẵn

~~~bash
telegraf version
telegraf --input-list
telegraf --usage cpu
telegraf --usage disk
~~~

Kiểm tra phiên bản Telegraf và tên plugin. Nếu plugin không có trong binary đang cài, kiểm tra package/build và cấu hình thay vì giả định file TOML sai.

### 5.2. Chạy test mode

~~~bash
sudo telegraf --config /etc/telegraf/telegraf.conf --test
~~~

--test chạy input plugins, processors và aggregators một lượt, in metric ra stdout rồi thoát. Chế độ này không chạy output plugins, vì vậy không ghi dữ liệu vào InfluxDB. Đây là cách kiểm tra input và pipeline cục bộ.

Nếu chỉ muốn kiểm tra một nhóm input:

~~~bash
sudo telegraf \
  --config /etc/telegraf/telegraf.conf \
  --input-filter cpu:mem:disk:diskio:net:system \
  --test
~~~

Đọc output và xác nhận có các measurement:
- cpu
- mem
- disk
- diskio
- net
- system

Nếu cpu có dữ liệu nhưng disk hoặc diskio không có, xử lý riêng quyền truy cập hoặc cấu hình plugin đó. Không chuyển sang bước ghi database khi input cần thiết vẫn chưa thu thập được.

### 5.3. Dạng dữ liệu kỳ vọng

Output của Telegraf thường ở dạng Line Protocol. Ví dụ minh họa:

~~~text
cpu,cpu=cpu-total,environment=staging,host=srv-01,region=ap-southeast-1,role=web usage_idle=91.7,usage_user=5.1,usage_system=2.2 1765101600000000000
mem,environment=staging,host=srv-01,region=ap-southeast-1,role=web available_percent=74.2,used_percent=25.8 1765101600000000000
disk,device=/dev/nvme0n1p2,environment=staging,fstype=ext4,host=srv-01,mode=rw,path=/,region=ap-southeast-1,role=web used_percent=58.1,free=120000000000i 1765101600000000000
diskio,environment=staging,host=srv-01,name=nvme0n1,region=ap-southeast-1,role=web read_bytes=123456789i,write_bytes=987654321i,reads=1200i,writes=950i 1765101600000000000
net,environment=staging,host=srv-01,interface=ens5,region=ap-southeast-1,role=web bytes_recv=1234567890i,bytes_sent=987654321i,packets_recv=12000i,packets_sent=9500i 1765101600000000000
system,environment=staging,host=srv-01,region=ap-southeast-1,role=web load1=0.34,load5=0.29,load15=0.21,n_cpus=4i,uptime=1249632i 1765101600000000000
~~~

Giá trị số trong ví dụ chỉ để minh họa cấu trúc; số đo thực tế phụ thuộc máy. Thứ tự tag có thể khác. Các field integer trong Line Protocol có hậu tố i; field float không có hậu tố đó.

### 5.4. Tiêu chí PASS cho input

| Kiểm tra | PASS khi |
| --- | --- |
| CPU | Có measurement cpu, có tag cpu-total và field usage_idle |
| RAM | Có measurement mem, có used_percent và available_percent nếu nền tảng hỗ trợ |
| Disk | Có measurement disk cho mount point cần giám sát |
| Disk I/O | Có measurement diskio và tag thiết bị |
| Network | Có measurement net và tag interface mong đợi |
| System | Có load1, load5, load15, uptime |
| Host identity | Các metric có tag host=srv-01 |
| Environment | Có tag environment=staging |
| Timestamp | Timestamp gần thời điểm chạy test, không nằm ở năm 1970 hoặc tương lai bất thường |

Nếu test mode không in metric, xem log debug và kiểm tra từng plugin riêng. Không kết luận output plugin có lỗi khi input chưa tạo ra dữ liệu.

---

## 6. Ghi một lượt dữ liệu vào InfluxDB

Sau khi input PASS, dùng --once để chạy một chu kỳ có cả output. Khác với --test, --once thực hiện output plugins và thoát sau một lượt thu thập/ghi.

Với cấu hình v2 ở phần 4:

~~~bash
sudo INFLUX_TOKEN="$INFLUX_TOKEN" \
  telegraf --config /etc/telegraf/telegraf.conf --once --debug
~~~

Cú pháp khai báo biến môi trường ở trên dành cho shell kiểu POSIX. Nếu chạy bằng PowerShell:

~~~powershell
$env:INFLUX_TOKEN = "YOUR_TOKEN"
telegraf.exe --config "C:\Program Files\Telegraf\telegraf.conf" --once --debug
~~~

Sau khi chạy:
1. Kiểm tra log không có lỗi kết nối hoặc authentication.
2. Xác nhận output plugin được khởi tạo.
3. Kiểm tra đúng URL, organization và bucket.
4. Query bucket để tìm metric theo host và time range.

--once là kiểm thử tích hợp ngắn, không thay thế việc chạy service liên tục. Khi cần kiểm tra cấu hình production, dùng chính service account và environment mà service thực tế sẽ sử dụng.

### 6.1. Cấu hình output cho InfluxDB 1.x

Nếu đích là InfluxDB 1.x, thay block outputs.influxdb_v2 bằng:

~~~toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8086"]
  database = "telegraf"
  retention_policy = "autogen"
  username = "${INFLUX_USERNAME}"
  password = "${INFLUX_PASSWORD}"
  timeout = "5s"
~~~

outputs.influxdb là output plugin cho InfluxDB v1.x, hỗ trợ HTTP hoặc UDP. Với HTTP, database và retention_policy xác định nơi ghi. Nếu dùng UDP, database cần được cấu hình phía server. Không dùng block v1 và block v2 cùng lúc nếu không chủ ý dual-write.

### 6.2. Cấu hình output cho InfluxDB 2.x

Block chính của bài lab:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "platform"
  bucket = "server-metrics"
  timeout = "5s"
~~~

organization và bucket phải tồn tại, token cần quyền write vào bucket. Nếu cấu hình bucket_tag, giá trị tag đó có thể quyết định bucket đích thay cho bucket mặc định; chỉ bật khi thực sự cần routing theo metric.

### 6.3. Cấu hình output cho InfluxDB 3 Core/Enterprise

outputs.influxdb_v3 được giới thiệu từ Telegraf v1.38.0. Dùng plugin này khi Telegraf đủ phiên bản:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUX_TOKEN}"
  database = "server_metrics"
  sync = true
  omit_timestamp = false
  timeout = "5s"
~~~

- database là database đích của InfluxDB 3.
- sync = true chờ WAL persistence đồng bộ hoàn tất trước khi output được xác nhận; đặt false giảm latency nhưng tăng rủi ro mất dữ liệu.
- omit_timestamp = false giữ timestamp do Telegraf thu thập. Nếu bật true, server gán thời điểm ingest, làm thay đổi ý nghĩa thời gian của metric.

Không dùng outputs.influxdb_v3 trên Telegraf cũ không có plugin này. Xác minh bằng telegraf --output-list hoặc telegraf --usage influxdb_v3.

### 6.4. So sánh output plugin theo version

| InfluxDB đích | Telegraf output plugin | Từ phiên bản Telegraf | Thông tin đích |
| --- | --- | --- | --- |
| InfluxDB 1.x | outputs.influxdb | v0.1.1+ | database, retention policy, credentials |
| InfluxDB 2.x | outputs.influxdb_v2 | v1.8.0+ | organization, bucket, token |
| InfluxDB 3 Core/Enterprise | outputs.influxdb_v3 | v1.38.0+ | database, token, WAL sync |

Chọn đúng một output plugin chính cho bài lab. Nếu có yêu cầu dual-write, cấu hình nhiều output một cách có chủ đích và kiểm tra mỗi output có filter/đích riêng hay không.

---

## 7. Query để xác minh dữ liệu trong InfluxDB

Sau khi ghi, kiểm tra bằng query trực tiếp. Bắt đầu từ một measurement và time range ngắn, sau đó mới mở rộng sang dashboard.

### 7.1. InfluxDB 1.x: InfluxQL

Chọn database đúng rồi kiểm tra measurement:

~~~sql
SHOW MEASUREMENTS;
~~~

Query CPU tổng của host:

~~~sql
SELECT "usage_idle", "usage_user", "usage_system"
FROM "cpu"
WHERE
  time >= now() - 15m
  AND "host" = 'srv-01'
  AND "cpu" = 'cpu-total'
LIMIT 20;
~~~

Query RAM và filesystem:

~~~sql
SELECT "used_percent", "available_percent"
FROM "mem"
WHERE time >= now() - 15m AND "host" = 'srv-01'
LIMIT 20;

SELECT "used_percent"
FROM "disk"
WHERE
  time >= now() - 15m
  AND "host" = 'srv-01'
  AND "path" = '/'
LIMIT 20;
~~~

Nếu không thấy dữ liệu:
- Kiểm tra database và retention policy mà output plugin đang dùng.
- Bỏ filter host hoặc cpu để xác định tag nào sai.
- Mở rộng time range.
- Kiểm tra timestamp và quyền read của user query.

### 7.2. InfluxDB 2.x: Flux

Kiểm tra CPU tổng:

~~~flux
from(bucket: "server-metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.cpu == "cpu-total" and
        r.host == "srv-01",
    )
    |> keep(columns: ["_time", "_value", "host", "cpu", "environment"])
    |> sort(columns: ["_time"])
    |> limit(n: 20)
~~~

Kiểm tra RAM:

~~~flux
from(bucket: "server-metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "mem" and
        r._field == "used_percent" and
        r.host == "srv-01",
    )
    |> sort(columns: ["_time"])
    |> limit(n: 20)
~~~

Kiểm tra dung lượng mount point /:

~~~flux
from(bucket: "server-metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "disk" and
        r._field == "used_percent" and
        r.host == "srv-01" and
        r.path == "/",
    )
    |> sort(columns: ["_time"])
    |> limit(n: 20)
~~~

Trong Flux, _measurement là tên measurement, _field là field key và _value là giá trị của field đang chọn. Tags như host, cpu, path được lọc theo cột tag tương ứng.

Để ước lượng CPU non-idle theo từng phút:

~~~flux
from(bucket: "server-metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.cpu == "cpu-total" and
        r.host == "srv-01",
    )
    |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
    |> map(fn: (r) => ({r with _value: 100.0 - r._value}))
~~~

Kết quả _value sau map là phần trăm CPU không idle. Đây là cách suy ra từ usage_idle, không phải một field gốc do input plugin phát ra.

### 7.3. InfluxDB 3 Core/Enterprise: SQL

Kiểm tra table:

~~~sql
SHOW TABLES;
SHOW COLUMNS IN cpu;
~~~

Query CPU tổng:

~~~sql
SELECT time, host, cpu, usage_idle, usage_user, usage_system
FROM cpu
WHERE
    time >= now() - INTERVAL '15 minutes'
    AND host = 'srv-01'
    AND cpu = 'cpu-total'
ORDER BY time DESC
LIMIT 20;
~~~

Query RAM và filesystem:

~~~sql
SELECT time, host, used_percent, available_percent
FROM mem
WHERE time >= now() - INTERVAL '15 minutes' AND host = 'srv-01'
ORDER BY time DESC
LIMIT 20;

SELECT time, host, path, used_percent
FROM disk
WHERE
    time >= now() - INTERVAL '15 minutes'
    AND host = 'srv-01'
    AND path = '/'
ORDER BY time DESC
LIMIT 20;
~~~

Trong InfluxDB 3, database được chọn qua CLI/API/connection; FROM cpu chọn table. Measurement của các thế hệ trước được biểu diễn như table trong InfluxDB 3. SQL là ngôn ngữ query chính; Flux không được hỗ trợ trên InfluxDB 3.

### 7.4. So sánh kết quả giữa các lớp

| Kiểm tra | Input stdout | InfluxDB query |
| --- | --- | --- |
| Measurement | Có cpu, mem, disk, ... | Có table/measurement tương ứng |
| Host tag | Có host=srv-01 | Query lọc đúng host |
| CPU total | Có tag cpu=cpu-total | Query trả usage_idle |
| Filesystem | Có path=/ | Query trả used_percent |
| Network | Có interface=... | Query trả bytes_recv/bytes_sent |
| Timestamp | Gần lúc thu thập | Query time range chứa timestamp |
| Số mẫu | Mỗi interval có mẫu mới | Timestamp tăng theo chu kỳ |

Nếu stdout có metric nhưng InfluxDB không có, lỗi nằm ở output, credentials, endpoint hoặc resource đích. Nếu InfluxDB query có dữ liệu nhưng dashboard không có, lỗi nằm ở data source, time picker, filter hoặc quyền đọc của dashboard.

---

## 8. Đọc số liệu đúng cách

Thu thập được metric chưa đủ; phải hiểu field nào là gauge, field nào là counter để tránh dashboard gây hiểu lầm.

### 8.1. Gauge và counter

| Metric | Kiểu ý nghĩa | Cách đọc |
| --- | --- | --- |
| cpu.usage_idle | Gauge phần trăm | Giá trị cao nghĩa CPU nhàn rỗi nhiều |
| mem.used_percent | Gauge phần trăm | Giá trị cao kéo dài có thể cho thấy áp lực RAM |
| disk.used_percent | Gauge phần trăm | Theo dõi theo từng mount point |
| diskio.read_bytes | Counter | Tăng dần; tính tốc độ bằng delta/time |
| diskio.write_bytes | Counter | Tăng dần; tính tốc độ bằng delta/time |
| net.bytes_recv | Counter | Tổng byte nhận trên interface |
| net.bytes_sent | Counter | Tổng byte gửi trên interface |
| system.uptime | Counter-like value | Thường tăng dần và reset khi reboot |
| system.load1 | Gauge | Load average, không phải phần trăm CPU |

### 8.2. Tính network throughput từ counter

Giả sử hai mẫu liên tiếp:
- Mẫu 1: bytes_recv = 1,000,000,000.
- Mẫu 2 sau 10 giây: bytes_recv = 1,000,200,000.

Tốc độ nhận trung bình:

~~~text
(1,000,200,000 - 1,000,000,000) / 10
= 20,000 bytes/second
~~~

Nếu máy reboot hoặc counter reset, delta có thể âm. Query/rule tính rate phải xử lý reset thay vì hiển thị tốc độ âm.

### 8.3. Không nhầm disk capacity với disk I/O

- disk.used_percent cho biết filesystem đã dùng bao nhiêu dung lượng.
- diskio.read_bytes và diskio.write_bytes cho biết tổng lượng I/O đã hoàn tất trên block device.
- diskio.io_await/io_util mô tả độ trễ hoặc mức sử dụng thiết bị khi nền tảng hỗ trợ.

Một filesystem đầy và một ổ đĩa I/O chậm là hai loại sự cố khác nhau. Dashboard nên có panel riêng cho capacity và performance.

### 8.4. Kiểm tra chu kỳ thu thập

Với interval = 10s, trong một khoảng 5 phút lý tưởng có khoảng 30 lượt thu thập cho mỗi input/series đang hoạt động. Số lượng thực tế có thể ít hơn do:
- Input plugin không lấy được dữ liệu.
- Agent bị restart.
- Host mất kết nối.
- Output buffer bị đầy hoặc ghi thất bại.
- Query time range hoặc retention không bao phủ dữ liệu.

Đếm số timestamp và đo khoảng cách giữa hai mẫu để phát hiện gap.

---

## 9. Chạy Telegraf liên tục như một service

Sau khi --test và --once đều đạt, chuyển sang chạy service. Không chạy đồng thời một Telegraf foreground với service production dùng cùng cấu hình, vì có thể tạo duplicate metrics.

### 9.1. Linux systemd

Nếu cài Telegraf bằng package có tạo service systemd:

~~~bash
sudo systemctl enable --now telegraf
sudo systemctl status telegraf
sudo journalctl -u telegraf -f
~~~

Kiểm tra:
- Service chạy bằng user nào.
- Service có đọc được file config và secret không.
- Log có lỗi permission, timeout hoặc authentication không.
- Process có restart liên tục không.

### 9.2. Windows

Trên Windows, Telegraf có lệnh quản lý Windows service qua telegraf service. Đặt file cấu hình và biến môi trường trong context mà service account sử dụng; không giả định biến môi trường trong terminal người dùng tự động có trong service.

Ví dụ kiểm tra phiên bản và plugin:

~~~powershell
telegraf.exe version
telegraf.exe --input-list
telegraf.exe --output-list
~~~

### 9.3. Docker/container

Nếu chạy Telegraf trong container, cần phân biệt metric của container với metric của host. Muốn đọc host filesystem, /proc, disk device hoặc network namespace, phải mount đúng tài nguyên host và cấu hình biến môi trường/plugin tương ứng. inputs.disk và inputs.diskio có các yêu cầu mount/permission riêng khi chạy container; không mặc định container nhìn thấy toàn bộ host.

Ưu tiên chạy agent trên host nếu mục tiêu là đo host. Nếu bắt buộc dùng container, xác định rõ namespace và tài nguyên mà plugin đang quan sát.

---

## 10. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| telegraf --test không có measurement | Input chưa bật hoặc plugin không có trong binary | Kiểm tra TOML, --input-list, --usage |
| CPU có nhưng disk không có | User Telegraf không đọc được mount metadata | Kiểm tra quyền /proc/self/mounts và statfs |
| Disk I/O trống | Không nhìn thấy device hoặc quyền truy cập sysfs/proc | Kiểm tra lsblk, devices, log plugin |
| Network trống | Interface down, tên interface không khớp filter | Kiểm tra ip -brief link, bỏ interfaces để thử |
| Có metric nhưng thiếu tag host | omit_hostname=true hoặc tag bị filter | Kiểm tra [agent], taginclude, tagexclude |
| Chỉ thấy cpu0, không có tổng CPU | totalcpu=false | Bật totalcpu=true |
| Không có từng core | percpu=false | Bật percpu=true nếu cần |
| --test có metric nhưng InfluxDB không có | --test không chạy output | Dùng --once, kiểm tra output config |
| HTTP 401/403 | Token/password sai hoặc thiếu quyền write | Kiểm tra secret và quyền database/bucket |
| HTTP 404 hoặc database/bucket không tồn tại | Sai URL/resource | Đối chiếu endpoint và tên resource |
| Một số measurement bị thiếu | namepass, namedrop, fieldinclude, fieldexclude | Kiểm tra filter của input/output |
| Dữ liệu xuất hiện ở bucket khác | Có bucket_tag hoặc cấu hình output khác | Query các bucket và kiểm tra tag routing |
| Timestamp không nằm trong Last 15 minutes | Clock lệch hoặc timestamp bị thay đổi | So sánh timestamp stdout với UTC hiện tại |
| Dữ liệu lặp đôi | Service và process --once chạy đồng thời | Kiểm tra process Telegraf và lịch chạy |
| Dashboard trống nhưng query CLI có dữ liệu | Sai data source, variable hoặc token đọc | Mở query inspector và so sánh URL/resource |
| Metric disk đầy bất thường | Đang đo overlay/tmpfs hoặc mount không cần thiết | Kiểm tra fstype, path, ignore_fs |

### 10.1. Kiểm tra quyền của user Telegraf

Trên Linux, plugin disk cần đọc danh sách mount và truy vấn thông tin filesystem. Có thể thử dưới đúng service account:

~~~bash
sudo -u telegraf cat /proc/self/mounts
sudo -u telegraf stat /
~~~

Nếu plugin cần một mount cụ thể, kiểm tra quyền đọc/traverse của user telegraf trên mount đó. Chỉ cấp quyền cần thiết cho đường dẫn liên quan; không chạy agent bằng root như giải pháp mặc định cho mọi lỗi.

### 10.2. Kiểm tra output và log

Chạy một lượt có debug:

~~~bash
sudo telegraf --config /etc/telegraf/telegraf.conf --once --debug
~~~

Đọc log để phân biệt:
- Plugin input không thu được metric.
- Processor/filter loại metric.
- Output plugin không khởi tạo.
- Kết nối tới InfluxDB thất bại.
- Server từ chối request do token, schema hoặc payload.

Nếu cần, thêm output file trong môi trường lab để kiểm tra chính xác Line Protocol sau khi processors chạy. Không để output debug chứa thông tin nhạy cảm trong log production.

---

## 11. Bài thực hành hoàn chỉnh và tiêu chí nghiệm thu

### Bước 1 — Chuẩn bị database/bucket

Với InfluxDB 2.x, tạo bucket server-metrics trong organization platform và token có quyền write vào bucket đó. Với InfluxDB 1.x, tạo database telegraf và retention policy phù hợp. Với InfluxDB 3, tạo database server_metrics và token có quyền ghi database.

### Bước 2 — Cấu hình Telegraf

- Đặt interval 10 giây.
- Đặt global tags environment, role, region.
- Đặt hostname ổn định.
- Bật sáu input plugins.
- Chỉ cấu hình một output plugin theo version đích.
- Đưa token/credentials qua environment hoặc secret store.

### Bước 3 — Kiểm tra input

Chạy:

~~~bash
sudo telegraf --config /etc/telegraf/telegraf.conf --test
~~~

Lưu lại output test và xác nhận có sáu measurement. Nếu thiếu một measurement, dừng ở đây và sửa input/permission trước khi ghi.

### Bước 4 — Ghi một lượt

Chạy:

~~~bash
sudo telegraf --config /etc/telegraf/telegraf.conf --once --debug
~~~

Kiểm tra log output. Sau đó query InfluxDB theo host và time range vừa chạy.

### Bước 5 — Query ít nhất ba loại metric

- CPU: cpu=cpu-total, field usage_idle.
- RAM: field used_percent.
- Disk: path=/, field used_percent.
- Khuyến nghị kiểm tra thêm network bytes_recv và disk I/O read_bytes.

### Bước 6 — Chạy service

Khi one-shot write thành công, bật service và đợi ít nhất 3–5 chu kỳ interval. Query lại để xác nhận timestamp tiếp tục tăng.

### Bước 7 — Thử tình huống lỗi

Trong lab:
- Đổi bucket/database sang tên sai rồi quan sát lỗi output.
- Đặt interfaces thành tên interface không tồn tại và xem metric net biến mất.
- Đặt percpu=false và so sánh số series CPU.
- Thêm filter namepass sai rồi quan sát measurement bị loại.
- Khôi phục cấu hình đúng và xác nhận metric xuất hiện trở lại.

Không thực hiện các thử nghiệm làm gián đoạn agent production hoặc thay đổi quyền hệ thống trên máy thật.

### Tiêu chí nghiệm thu

- [ ] telegraf version trả về phiên bản đang chạy.
- [ ] --input-list có các plugin cần thiết.
- [ ] --test tạo được cpu, mem, disk, diskio, net, system.
- [ ] Tag host xác định đúng máy.
- [ ] Global tags được gắn vào metric.
- [ ] CPU có tổng CPU và/hoặc từng core theo cấu hình.
- [ ] RAM có used_percent và available_percent nếu nền tảng hỗ trợ.
- [ ] Disk có mount point quan trọng.
- [ ] Disk I/O có thiết bị cần theo dõi.
- [ ] Network có interface cần theo dõi.
- [ ] Output plugin đúng với InfluxDB version.
- [ ] --once ghi được metric vào đúng database/bucket.
- [ ] Query xác minh trả dữ liệu trong time range dự kiến.
- [ ] Service liên tục tạo mẫu mới theo interval.
- [ ] Không có token/secret thật trong file cấu hình chia sẻ hoặc Git.

---

## 12. Tài liệu tham khảo chính thức

1. [Telegraf configuration file](https://docs.influxdata.com/telegraf/v1/configuration/file/) — TOML, global tags, agent settings và cấu trúc plugin.
2. [Telegraf commands and flags](https://docs.influxdata.com/telegraf/v1/commands/) — --test, --once, input/output filters và debug.
3. [Collect data with input plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/) — cách input plugin thu thập và đưa metric vào pipeline.
4. [CPU input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/cpu/) — per-CPU, total CPU và các field usage.
5. [Memory input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/mem/) — RAM, used/available và extended statistics.
6. [Disk input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/disk/) — mount points, filesystem tags, used_percent và quyền truy cập.
7. [DiskIO input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/diskio/) — block device counters, bytes và I/O timing.
8. [Network input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/net/) — interface metrics, bytes, packets, errors và drops.
9. [System input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/system/) — load average, uptime, CPU count và users.
10. [InfluxDB v1.x output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb/) — database, retention policy và credentials.
11. [InfluxDB v2.x output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) — URL, token, organization và bucket.
12. [InfluxDB v3.x output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/) — yêu cầu Telegraf v1.38.0+, database, token và WAL sync.
13. [Troubleshoot Telegraf](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/) — test mode, once mode, file output và debug.
14. [Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/get-started/query-influxdb/) — range, filter và truy vấn field/tag.
15. [Perform a basic SQL query in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/) — SELECT, FROM, WHERE và time predicates.

**Ghi nhớ:** --test chứng minh input có thể đọc và tạo metric; --once chứng minh pipeline có thể gửi metric tới output. Chỉ khi query trực tiếp trong đúng database/bucket trả về các point có host, field và timestamp như dự kiến thì bài thực hành mới hoàn tất. Sau đó mới chuyển Telegraf sang service chạy liên tục và xây dashboard/alert trên dữ liệu đã được xác minh.
