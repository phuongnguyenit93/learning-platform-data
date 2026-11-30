# ECS hết CPU, bộ nhớ hoặc dung lượng disk

## 1. Bối cảnh và mục tiêu

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản và RAM đến VPC, Elastic Compute Service (ECS), OSS, cơ sở dữ liệu, container, serverless, sự kiện và giám sát. Khi ứng dụng Spring Boot triển khai trên ECS bỗng chậm, timeout hoặc không khởi động được, ba nguyên nhân phải kiểm tra sớm là **CPU bão hòa, áp lực bộ nhớ và dung lượng lưu trữ cạn**. Tuy nhiên, những triệu chứng này cũng có thể do **disk I/O chậm, hết inode, CPU credit cạn hoặc lỗi tầng ứng dụng**.

Giải quyết đúng không phải là chạy ngay lệnh restart hoặc mua máy lớn hơn. Một restart có thể tạm che memory leak; xóa log tùy tiện có thể làm mất bằng chứng; mở rộng cloud disk mà không mở rộng partition/file system khiến hệ điều hành vẫn báo hết chỗ; CPU 100% không nhất thiết là nguyên nhân đầu tiên của sự cố.

Sau bài này, người học có thể:

1. Phân loại triệu chứng **CPU, load average, RAM/OOM, disk space, inode và disk IOPS/latency**.
2. Kiểm tra đúng **account, region, instance, OS, billing method, disk ID** và trạng thái trước khi thao tác.
3. Sử dụng **ECS console, CloudMonitor, chẩn đoán tự phục vụ, Linux/Windows tools** để tạo bằng chứng.
4. Phân biệt việc xử lý cấp cứu nhằm khôi phục SLO với sửa **nguyên nhân gốc**.
5. Xác định khi nào cần tăng instance type, mở rộng disk, tối ưu JVM, giảm tải hoặc mở rộng ngang.
6. Xử lý an toàn các tình huống **OOM killer, cạn CPU credits t5/t6, inode đầy, file deleted còn mở, disk I/O bão hòa**.
7. Viết runbook có **go/no-go, snapshot, rollback, quan sát sau sửa** và cảnh báo dài hạn.

Bài thuộc chương **Khắc phục sự cố**, tập trung vào ECS chạy **Linux** (phần chính) và **Windows Server** (phần riêng). Lệnh minh họa giả định người vận hành đã được cấp quyền; những lệnh có thể thay đổi dữ liệu hoặc gây gián đoạn đều được phân tách khỏi lệnh chỉ đọc. Tên instance, thời gian và ngưỡng là **ví dụ học tập**, không phản ánh hệ thống production thực tế.

## 2. Nguyên tắc xử lý sự cố: dịch vụ trước, bằng chứng trước, thay đổi có kiểm soát

### 2.1. Quy trình sáu bước

~~~mermaid
flowchart TD
    A["Cảnh báo CPU / RAM / disk hoặc lỗi nghiệp vụ"]
    B["Xác định account, region, ECS ID và mức tác động"]
    C["Đối chiếu metric + log + system events"]
    D{"Nút nghẽn chính?"}
    CPU["CPU / credit / thread"]
    MEM["Memory / OOM / swap"]
    DISK["Space / inode / file còn mở"]
    IO["IOPS / latency / throughput"]
    FIX["Giảm tải hoặc khắc phục theo runbook"]
    VERIFY["Kiểm chứng SLI, resource, dữ liệu và chi phí"]
    A --> B --> C --> D
    D --> CPU --> FIX
    D --> MEM --> FIX
    D --> DISK --> FIX
    D --> IO --> FIX
    FIX --> VERIFY
~~~

**Bước 1 — Khoanh vùng tác động.** Hỏi API nào lỗi, bao nhiêu người dùng ảnh hưởng, tình trạng kéo dài bao lâu, có replica/ALB/Auto Scaling hay chỉ một ECS. Xác định thay đổi mới nhất: deploy, batch, config, backup, cron, mở chiến dịch hay thay instance type.

**Bước 2 — Xác minh đích thao tác.** ECS có thể tồn tại ở nhiều account/region và các instance ID khác nhau. Đối chiếu resource ID, tên ứng dụng, VPC, zone, OS và người sở hữu với change/incident record.

**Bước 3 — Thu thập chứng cứ có timestamp.** Ghi thời gian UTC hoặc giờ địa phương kèm offset; lưu metric trước và trong incident, log ứng dụng/kernel, system events và cấu hình đã thay đổi. Lấy bằng chứng **trước** khi restart, kill hoặc xóa file.

**Bước 4 — Dùng thao tác ít phá hủy nhất.** Ví dụ ngừng một batch có thể dừng CPU spike mà không cần reboot cả ECS. Với disk full, xác định đúng file an toàn để lưu trữ/xóa và có snapshot trước thao tác rủi ro.

**Bước 5 — Cân nhắc tăng capacity.** Tăng cấu hình instance cần restart/stop theo loại billing; mở rộng disk có hai bước ở cloud và trong OS; mở rộng ngang cần ALB/ASG và ứng dụng stateless hoặc có state bền vững.

**Bước 6 — Hậu kiểm.** Chỉ đóng incident khi metric trở lại ngưỡng, API/nghiệp vụ phục hồi, không còn OOM/ENOSPC, dữ liệu chính xác và có phương án phòng ngừa tái diễn.

### 2.2. Các thao tác cần xin phê duyệt

| Hành động | Rủi ro | Điều kiện tối thiểu |
| --- | --- | --- |
| Đọc `top`, `free`, `df`, CloudMonitor | Thấp, vẫn có thể làm tăng tải nhỏ | Đúng ECS, quyền đọc, tránh quét quá nặng |
| Chụp snapshot cloud disk | Tăng chi phí; cần xét tính nhất quán dữ liệu | Chọn đúng disk, loại dữ liệu và retention |
| Tắt batch/giảm traffic | Thay đổi độ trễ và thứ tự xử lý | Owner đồng ý, có queue/checkpoint và SLI |
| Restart ứng dụng Java | Mất request in-flight, có thể gián đoạn | Drain backend, kiểm tra trạng thái giao dịch |
| Kill process hoặc force reboot ECS | Có thể mất dữ liệu và bằng chứng | Escalation, xác nhận PID và phương án phục hồi |
| Dọn file/log trên production | Không phục hồi được dữ liệu bị xóa nếu không có backup | Inventory, retention, owner và target tuyệt đối |
| Resize cloud disk/partition/file system | Có nguy cơ sai device hoặc mất dữ liệu | Snapshot, đúng device/partition, điều kiện kernel/filesystem |
| Thay instance type | Phải stop/restart, thay phí và có thể đổi thiết bị | Capacity/compatibility, maintenance window, HA/rollback |

**Không thực hiện** `rm -rf` trên thư mục chưa được owner kiểm tra, `mkfs` trên disk có dữ liệu, `kill -9` theo PID đoán, `drop_caches` để “giảm RAM” hoặc force reboot chỉ vì dashboard báo 90%.

## 3. Nhận diện triệu chứng và tránh chẩn đoán nhầm

### 3.1. Bảng phân loại nhanh

| Triệu chứng | Nguồn dữ liệu quan trọng | Phân biệt với |
| --- | --- | --- |
| CPU 90–100% kéo dài | CloudMonitor CPU, `top`/`pidstat`, process CPU | `load average` cao chỉ do chờ I/O |
| CPU t5/t6 không tăng dù cần xử lý | CPU credit balance/mode, baseline | Ứng dụng ít việc hoặc network bottleneck |
| `load average` cao, `wa` cao | `top`, `vmstat`, `iostat`, D-state tasks | CPU user-space bão hòa |
| RAM gần hết, swap tăng, JVM chậm | `free -h`, `vmstat`, `ps`, GC metrics | Linux page cache còn có thể thu hồi |
| Java biến mất, kernel báo `Killed process` | Kernel journal, `OOMKilled`, service logs | Ứng dụng tự thoát vì lỗi cấu hình |
| `No space left on device` | `df -hT`, `df -i`, mount point | Disk IOPS thấp nhưng còn dung lượng |
| `df` 100% nhưng `du` không thấy file tương ứng | `lsof +L1`, mount, filesystem reserved blocks | “File biến mất nên chắc disk đã trống” |
| Disk space còn nhiều nhưng ghi vẫn chậm | `iostat -xz`, throughput, latency, disk limits | Đầy dung lượng |
| Resize disk cloud xong vẫn thiếu chỗ | `lsblk -f`, `df -hT`, partition/LVM | Chưa có tác dụng vì OS chưa extend |
| SSH/RDP không kết nối | ECS instance status/events, console VNC/Workbench | Cũng có thể do SG, network hoặc service SSH/RDP |

Ngưỡng như **80% CPU** hay **90% disk** chỉ là dấu hiệu cảnh báo gợi ý. Tải CPU 90% trong 30 giây có thể bình thường nếu request vẫn đạt SLO, trong khi 75% CPU kéo dài cùng latency tăng có thể đã nghiêm trọng.

### 3.2. Sự khác nhau giữa CPU %, load average và I/O wait

**CPU utilization** đo tỷ lệ thời gian CPU bận; **load average** trên Linux thường phản ánh số tác vụ đang chạy hoặc ở trạng thái chờ I/O không ngắt được. Một ECS **4 vCPU** có load average `8` không nhất thiết có 800% CPU tiêu thụ; nhiều process có thể đang ở trạng thái **D** do disk.

Trong `top`, xem các trường:

- `us`: thời gian CPU chạy mã user-space, ví dụ Java, database, nén.
- `sy`: thời gian chạy kernel/system calls.
- `wa`: CPU idle khi có I/O chờ; tăng cao gợi ý storage bottleneck.
- `si`: soft IRQ, có thể liên quan traffic/network.
- `id`: thời gian idle.

**Không cộng số %CPU của tất cả process rồi so trực tiếp với 100% một logical CPU**: tùy cách công cụ hiển thị, process đa luồng có thể có giá trị lớn hơn 100%, còn ECS có nhiều vCPU. So theo số vCPU và chế độ hiển thị thực tế.

## 4. Kiểm tra đúng ECS trong Alibaba Cloud

### 4.1. ECS console và CloudMonitor khác nhau thế nào?

Đi từ **ECS console → Instances**, chọn **region/resource group**, tìm đúng instance ID, rồi xem **Monitoring/Details, Instance Status, System Events và Disk**. Tùy UI/phiên bản, tên menu có thể thay đổi.

| Nguồn | Quan sát phù hợp | Giới hạn |
| --- | --- | --- |
| ECS basic monitoring | CPU, network và các chỉ số cơ bản từ tầng hạ tầng | Không nhất thiết có đủ RAM và filesystem utilization bên trong guest OS |
| CloudMonitor Host Monitoring | CPU, **memory, disk, filesystem** và process theo agent | Cần **CloudMonitor agent** (argusagent) hoạt động/được cài phù hợp |
| ECS Instance Health Diagnostics | Chẩn đoán một số lỗi guest OS, network, hiệu năng | Không thay thế điều tra process, log ứng dụng và DB |
| ECS System Events | Maintenance/reboot/hardware/guest OS event theo hỗ trợ | Không mọi lỗi ứng dụng đều có event hệ thống |
| ARMS / SLS | JVM, request latency, logs, traces, thread/GC khi được instrument | Cần instrumentation và phân quyền phù hợp |
| Cloud Assistant / Workbench / VNC | Truy cập quản trị khi SSH gặp sự cố | Một số cơ chế phụ thuộc agent/quyền/ trạng thái OS; tránh chạy lệnh thay đổi bừa |

Theo tài liệu **ECS Monitoring** năm 2026, CloudMonitor agent thu thập **memory/network/disk ở tầng OS**; basic CPU/network trong ECS console **không phụ thuộc agent này**. Nếu RAM của instance không xuất hiện trên dashboard, trước hết phải kiểm tra **agent, quyền, data collection và thời gian cập nhật** thay vì giả định RAM đang dùng bằng 0.

### 4.2. Nếu không SSH được

1. Kiểm tra ECS đang **Running** hay Stopped/Expired, có cảnh báo resource/system events hay không.
2. Xem **CPU/network/basic metrics** trước lúc mất kết nối; phân biệt SSH daemon lỗi với host thật sự treo.
3. Thử **Workbench hoặc VNC** từ console bằng cơ chế được phép. VNC có ích nếu network/SSH không sẵn sàng nhưng guest OS vẫn hoạt động.
4. Dùng **Instance Health Diagnostics** theo vùng và instance ID; kiểm tra OOM/kernel panic/system event.
5. Nếu guest OS vẫn chạy, thu thập log và dấu hiệu disk full/CPU/RAM từ console.
6. Nếu phải reboot, thực hiện **normal restart trước**, có đánh giá state/HA; force restart là lựa chọn cuối do có thể mất dữ liệu chưa flush.

Không reset password, nới Security Group cho `0.0.0.0/0`, thay instance type hay force reboot chỉ để “thử” khi chưa có chẩn đoán.

### 4.3. Xác minh account/region khi dùng CLI

~~~bash
# Lệnh read-only minh họa, nếu tổ chức dùng Alibaba Cloud CLI.
aliyun configure list
aliyun sts get-caller-identity --profile ecs-readonly

# Kiểm tra đúng API version/CLI hỗ trợ các tham số.
aliyun ecs DescribeInstances --help
aliyun ecs DescribeInstances \
  --RegionId ap-southeast-1 \
  --InstanceIds '["i-example123"]' \
  --profile ecs-readonly
~~~

`i-example123` là ID giả định. Cần đối chiếu **AccountId, Arn, instance ID, region, OS và attached disks** trước thao tác ảnh hưởng. Không lưu AccessKey hoặc output `configure get` chứa bí mật vào ticket.

## 5. Bộ lệnh Linux chẩn đoán an toàn (read-only)

Mục đích là tạo **snapshot trạng thái** có timestamp khi đã đăng nhập đúng ECS. Các công cụ như `pidstat`, `iostat` và `lsof` có thể chưa được cài; không tự cài package giữa incident nếu máy đang cạn disk hoặc mạng không ổn định.

~~~bash
# Nhận diện OS, thời gian, CPU và uptime.
date -Is
hostnamectl
uptime
nproc

# Xem CPU/memory và process đứng đầu.
top -b -n 1 | head -n 35
ps -eo pid,ppid,user,%cpu,%mem,rss,stat,comm --sort=-%cpu | head -n 20
ps -eo pid,ppid,user,%cpu,%mem,rss,stat,comm --sort=-%mem | head -n 20

# Memory, swap, hệ thống (5 mẫu, mỗi mẫu 1 giây).
free -h
swapon --show
vmstat 1 5

# Disk space, inode, block devices và mount.
df -hT
df -i
lsblk -f
findmnt

# Chỉ khi đã cài sysstat và lsof.
iostat -xz 1 5
sudo lsof +L1
~~~

**Lưu ý hiệu năng:** trên host đang bão hòa, mỗi lệnh quan sát vẫn có overhead; `lsof +L1` có thể tốn thời gian với nhiều process, `du` quét hàng triệu file có thể tăng I/O. Bắt đầu bằng các lệnh ngắn, giới hạn vùng quét và tránh chạy nhiều profiler cùng lúc.

### 5.1. Tách bằng chứng thành ba bảng

| Thời gian | CPU us/sy/wa, load | MemAvailable / swap | Disk Use% / IUse% | I/O latency | SLI ứng dụng |
| --- | --- | --- | --- | --- | --- |
| T−15 phút | Giá trị nền | Giá trị nền | Giá trị nền | Giá trị nền | HTTP 2xx/5xx, p95 |
| T0 cảnh báo | Tăng/giảm ra sao? | OOM hay chỉ cache? | Mount nào đầy? | Queue / `await`? | Endpoint nào lỗi? |
| T+10 phút | Sau mitigation | Sau mitigation | Sau mitigation | Sau mitigation | Đã phục hồi chưa? |

Đừng chỉ chụp một ảnh `top` ở hiện tại rồi suy nguyên nhân cho sự cố đã xảy ra một giờ trước. Dùng lịch sử CloudMonitor/ARMS/SLS và log có timestamp.

## 6. Nhánh CPU: xác định ai dùng CPU và vì sao

### 6.1. Phân tích từ host đến process

~~~bash
uptime
top
ps -eo pid,ppid,%cpu,%mem,stat,etime,comm,args --sort=-%cpu | head -n 20
vmstat 1 5
~~~

Trong `top`, nhấn `P` để sắp xếp theo CPU. Nếu một process `java` chiếm phần lớn CPU, truy vết endpoint/request và thay đổi code mới. Nếu nhiều process cùng CPU cao, kiểm tra tổng tải, batch job, cron, backup, nén, TLS, antivirus và traffic bất thường. Nếu `wa` cao, chuyển sang **nhánh disk I/O** ở phần 10 thay vì chỉ tăng vCPU.

| Dấu hiệu | Nguyên nhân khả dĩ | Bằng chứng cần tìm |
| --- | --- | --- |
| Java CPU cao, GC thường xuyên | Heap pressure, allocation, GC overhead | JVM/GC metrics, thread/heap profile |
| Một thread Java liên tục bận | Busy loop, thuật toán kém, encode/compress/encrypt | Thread dump/JFR/profiling trong điều kiện an toàn |
| CPU tăng theo request hợp lệ | Capacity không đủ, API đắt, SQL trả quá nhiều bản ghi | ARMS traces, RPS, p95, query/profile |
| CPU tăng cùng lượng traffic lạ | Scraping, DDoS/CC, malware | Access logs, WAF/ALB, user/process owner |
| `sy` hoặc `si` tăng | System calls, interrupts, network storm | `vmstat`, network counters, kernel logs |
| CPU ở mức vừa nhưng load rất cao | Process D state, disk I/O bottleneck | `top` `wa`, `iostat` `await`, `ps` STAT |
| t5/t6 response chậm sau peak dài | **CPU credits** bị tiêu thụ hết | CPU credit balance, baseline/mode của ECS |

**Không mặc định một process tên lạ là malware.** Kiểm tra path, executable hash, owner, nguồn cài đặt và liên hệ Security Center/đội bảo mật; không xóa binary hoặc terminate process có thể là agent production trước khi xác minh.

### 6.2. Burstable t5/t6: CPU credits thay đổi khả năng thực

Alibaba Cloud ECS **t5/t6** là các instance burstable có **baseline CPU** và **CPU credits**. Khi tải thấp hơn baseline, instance tích lũy credits; khi vượt baseline, instance tiêu thụ credits. Ở **Standard mode**, khi hết credit, CPU có thể bị giới hạn về baseline dù request vẫn tăng. **Unlimited mode** có thể dùng credits ứng trước/vượt mức và phát sinh phí bổ sung theo quy tắc.

Ví dụ theo tài liệu ECS: một instance 2 vCPU với baseline 25% mỗi vCPU tích lũy tổng 30 credits/giờ. Số credit và baseline **phụ thuộc instance type**; không suy từ ví dụ này cho mọi t5/t6.

Trước khi nâng cấp:

1. Xác minh **instance family/tên type**, baseline CPU, Standard/Unlimited mode.
2. Đối chiếu **CPU Credit Balance**, usage, thời điểm cạn và latency của ứng dụng.
3. Nếu tải cao liên tục, cân nhắc instance family có CPU bền vững phù hợp hoặc phân tải sang nhiều ECS, thay vì trông chờ credits.
4. Nếu workload chỉ có spike ngắn, xem lại baseline/credit và lịch batch; Unlimited mode cần tính chi phí vượt credit.

**CPU cao không luôn là lỗi**, và **CPU utilization thấp không đồng nghĩa đủ công suất** nếu t-series bị baseline limit.

### 6.3. Xử lý có kiểm soát

- **Tức thời:** tạm dừng batch không khẩn, giảm request không thiết yếu bằng rate limit, phân phối tải sang replica khỏe, giảm concurrency workload gây bão hòa.
- **Ngắn hạn:** tối ưu endpoint chậm/SQL, cache dữ liệu phù hợp, điều chỉnh thread pool/connection pool; kiểm thử trước production.
- **Dài hạn:** rightsizing vCPU/RAM, dùng Auto Scaling Group và ALB cho workload có thể mở rộng ngang; đặt SLO và load test.

**Thay instance type là một change có gián đoạn.** Theo tài liệu ECS 2026, thay vCPU và memory là thay **cả instance type**, không chỉnh riêng; Pay-as-you-go thường yêu cầu **stop (Standard Mode) → change type → start**, Subscription cần **restart** để áp dụng. Đánh giá capacity/quota, disk device names, availability, snapshot/backup và maintenance window.

## 7. Nhánh bộ nhớ: hiểu đúng RAM và OOM

### 7.1. Used, buff/cache, available khác nhau

~~~bash
free -h
cat /proc/meminfo | head -n 20
vmstat 1 5
ps -eo pid,ppid,user,%mem,rss,vsz,comm --sort=-rss | head -n 20
~~~

Trên Linux, một phần RAM được dùng làm **page cache/buffers** và có thể thu hồi khi ứng dụng cần. Cột `used` cao **không phải bằng chứng chắc chắn** đang thiếu RAM; xem `available`, swap in/out (`si`/`so`), reclaim pressure, latency và log OOM. Mức `buff/cache` cao khi `MemAvailable` vẫn đủ có thể hoàn toàn bình thường.

| Tình huống | Kết luận hợp lý hơn |
| --- | --- |
| Used 90%, Available 45%, swap không tăng | Có thể chủ yếu là cache/reclaimable memory |
| Available còn 2%, swap-in/out tăng, p95 cao | Có áp lực bộ nhớ đáng kể |
| Java RSS tăng đều nhiều giờ sau deploy | Kiểm tra heap, direct buffer, native/threads và memory leak |
| OOM killer log nhưng hiện tại RAM có vẻ trống | Process đã bị kill nên RAM vừa được giải phóng |
| Cgroup/container OOM trên ECS còn RAM | Memory limit trong container thấp hơn RAM toàn host |

Đừng chạy `sync; echo 3 > /proc/sys/vm/drop_caches` như một "cách sửa RAM" phổ quát; thao tác này làm giảm cache hữu ích và che vấn đề capacity/leak.

### 7.2. Xác nhận OOM bằng log kernel

~~~bash
# Trên distro dùng systemd.
sudo journalctl -k --since "2 hours ago" \
  | grep -Ei 'out of memory|oom-kill|killed process' | tail -n 50

# Các vị trí log có thể khác theo distro.
sudo grep -Ei 'out of memory|oom-kill|killed process' \
  /var/log/messages /var/log/syslog 2>/dev/null | tail -n 50
~~~

**OOM killer** là cơ chế Linux buộc dừng process khi bộ nhớ thiếu nghiêm trọng. Kernel log có thể ghi tên PID bị kill và lượng RAM lúc đó. Nếu nhiều process `java` bị kill liên tiếp, tìm nguyên nhân thay vì chỉ thêm `Restart=always` để hệ thống tự quay vòng.

Nếu ECS xảy ra **kernel panic**, Alibaba Cloud có **self-service diagnostics** và hướng dẫn kdump; cần kiểm tra cờ như `panic_on_oom` theo đúng runbook OS, không tự đổi `sysctl` trên production. OOM không nhất thiết làm toàn instance bị terminate; nhiều trường hợp chỉ một process bị kill.

### 7.3. Bộ nhớ Java: heap không phải toàn bộ RSS

Với Spring Boot/JVM, RAM process gồm:

~~~text
Process resident memory (RSS), biểu diễn gần đúng:
  Heap (Xmx)
  + Metaspace / code cache
  + Direct / mapped buffers
  + Native allocations
  + Thread stacks
  + JVM/GC internal structures
  + phần chia sẻ/mapped khác theo hệ điều hành
~~~

Chỉ nhìn `-Xmx` chưa đủ: trên ECS 4 GiB, đặt `-Xmx4g` có thể đẩy host vào OOM vì còn OS, CloudMonitor agent, metaspace, direct buffers và thread stacks. Nếu chạy trong Docker/container trên ECS, kiểm tra **cgroup memory limits**; host có 16 GiB nhưng container giới hạn 2 GiB vẫn có thể bị OOM.

Các câu hỏi chẩn đoán:

- Heap occupancy sau Full GC có tăng theo thời gian hay không?
- GC pause/CPU có trùng lúc request latency tăng?
- Direct buffer, native allocation hoặc thread count có tăng bất thường?
- Batch có nạp toàn bộ file/ResultSet vào RAM không?
- Thread pool/connection pool có tăng không giới hạn khi downstream chậm?
- Có triển khai image/JDK/JVM flags mới gần thời điểm sự cố?

### 7.4. Hướng xử lý memory

| Nguyên nhân | Mitigation nhanh | Sửa lâu dài |
| --- | --- | --- |
| Batch tải dữ liệu lớn vào heap | Tạm dừng batch khi an toàn | Streaming, paging, chunk size, giảm concurrency |
| Memory leak trong ứng dụng | Chuyển traffic/restart có kiểm soát nếu phải khôi phục SLO | Heap/native profiling, sửa code, regression test |
| RAM instance quá thấp | Scale out hoặc đổi instance type sau review | Capacity planning dựa trên RSS/p95/peak |
| Quá nhiều JVM thread | Giảm concurrency/job, bảo vệ request admission | Pool bound, backpressure, timeout/bulkhead |
| Swap thrashing | Giảm tải, kiểm tra process và swap behavior | Tăng RAM/đổi workload, sửa leak |
| Cgroup OOM | Kiểm tra limit, số container và process | Điều chỉnh container memory + host headroom |

**Swap** có thể là biện pháp giảm áp lực tạm thời cho workload thích hợp, nhưng swap trên cloud disk có thể làm latency tăng mạnh; không dùng nó thay cho memory capacity hoặc xem như phương án duy nhất cho ứng dụng latency-sensitive.

## 8. Nhánh disk: hết dung lượng, inode hay file bị xóa vẫn còn mở?

### 8.1. Không phải mọi lỗi “No space left on device” đều là hết GB

~~~bash
# Đọc mount points, filesystem và inode.
df -hT
df -i
lsblk -f
findmnt /var
findmnt /data

# Chỉ quét đúng filesystem/directory đang đầy.
sudo du -xhd1 /var 2>/dev/null | sort -h
sudo du -xhd1 /data 2>/dev/null | sort -h
~~~

`df -hT` cho biết **filesystem còn bao nhiêu byte**, còn `df -i` cho biết **inode**. Một thư mục chứa hàng triệu file vài byte có thể làm `IUse%` đạt 100% dù `Use%` còn thấp. `du` quét có thể gây I/O lớn nên tránh bắt đầu từ `/` trên host đang yếu; khoanh vùng trước bằng `df` và mount.

### 8.2. Bốn tình huống dễ nhầm

| Biểu hiện | Cách xác minh | Ý nghĩa |
| --- | --- | --- |
| `Use% = 100%` | `df -hT /var`, `du` theo directory | File system thật sự hết block |
| `IUse% = 100%` nhưng còn GB | `df -i`, đếm file nhỏ theo directory | Cạn inode, cần giảm số file hoặc thiết kế FS khác |
| `df` đầy nhưng tổng `du` nhỏ | `lsof +L1`, mount khác nhau | File bị xóa vẫn còn được process giữ file descriptor |
| ECS console hiển thị disk đã lớn, `df` vẫn cũ | `lsblk`, `findmnt`, partition/LVM | Chưa mở rộng partition hoặc filesystem |

Ngoài ra, **XFS** có cách phân bổ inode động khác ext4, nên phương án xử lý inode phụ thuộc filesystem cụ thể. Với **ext4**, tăng kích thước filesystem có thể bổ sung inode, nhưng không nên coi mở rộng disk là giải pháp duy nhất cho hàng tỷ file nhỏ.

### 8.3. File đã xóa nhưng process còn mở

Ví dụ ứng dụng Java ghi log 50 GiB; người vận hành xóa file bằng `rm`, nhưng Java vẫn giữ file descriptor nên `df` không giảm. Cách kiểm tra:

~~~bash
# Có thể tốn tài nguyên trên host có nhiều file/process.
sudo lsof +L1 | head -n 50
~~~

Giải pháp là xác định **process, path, log rotation strategy** và cách làm ứng dụng đóng/reopen file. Có thể rotate/reopen log qua cơ chế chính thức hoặc restart service có kiểm soát sau khi đã drain request. Không tùy tiện ghi `/proc/<pid>/fd/...` hay kill tiến trình để giải phóng chỗ nếu chưa hiểu tác động.

### 8.4. Dọn gì, giữ gì?

| Nhóm | Có thể xem xét | Không nên làm |
| --- | --- | --- |
| Journal hệ thống | Review retention, sau phê duyệt dùng `journalctl --vacuum-size` | Xóa thẳng thư mục journal khi đang điều tra |
| Application logs | Archive ra OSS/SLS, xoay log, chỉnh retention | Xóa log incident chưa lưu bằng chứng |
| Temp/cache | Xác minh process owner, file đã hết hạn | `rm -rf /tmp/*` vì có thể chứa socket/file đang dùng |
| Docker/container logs | Đo quota/rotation theo runtime | Xóa trực tiếp file state của container runtime |
| Database files/WAL/binlog | Dùng API/cơ chế retention của DB | Xóa file WAL/binlog/tablespace ở OS |
| Snapshot/backup | Điều chỉnh lifecycle theo yêu cầu dữ liệu | Xóa backup khi chưa có phương án phục hồi |
| Upload artifacts | Chuyển dữ liệu sang OSS nếu ứng dụng cho phép | Dời file mà không cập nhật path/index nghiệp vụ |

**Trước khi dọn/xóa:** xác minh bản backup/snapshot phù hợp, owner, retention, chính sách pháp lý và lịch bảo trì. Một lệnh dọn dẹp có thể phục hồi vài GiB nhưng phá hủy bằng chứng điều tra hoặc dữ liệu không thể tái tạo.

### 8.5. Nếu disk full làm dịch vụ không khởi động

Hãy ưu tiên:

1. **Không tiếp tục restart vòng lặp** làm log tăng và giảm khả năng chẩn đoán.
2. Dùng console/Workbench/VNC nếu SSH không hoạt động.
3. Kiểm tra filesystem chứa `/`, `/var`, `/var/log`, `/data` hoặc mount của database.
4. Tìm một đường xử lý có ít rủi ro nhất (archive log cũ có policy, dừng source tạo log, mở rộng dung lượng đúng disk).
5. Sau khi có headroom, kiểm tra hệ thống file và ứng dụng rồi mới phục hồi traffic.

## 9. Mở rộng dung lượng cloud disk trên Linux: hai lớp phải cùng hoàn tất

### 9.1. Mô hình disk → partition → file system

~~~mermaid
flowchart LR
    E["ECS Cloud Disk<br/>vdX/nvmeXnY"]
    P["Partition hoặc LVM PV/LV"]
    F["Filesystem ext4 / XFS / ..."]
    M["Mount point<br/>/data, /var, /"]
    E --> P --> F --> M
~~~

Theo tài liệu ECS cập nhật năm 2026, mở rộng cloud disk gồm **hai bước độc lập**:

1. **Tăng raw disk capacity** trên ECS console/API và thanh toán nếu cần.
2. **Extend partition/LVM và filesystem** bên trong Linux để ứng dụng nhìn thấy dung lượng mới.

Cloud disk **không thể thu nhỏ** sau khi đã tăng capacity theo cơ chế resize thông thường. Mở rộng disk có phí; online/offline resize tùy instance, disk type, OS và phương thức cụ thể.

### 9.2. Preflight trước resize

Trước mọi thay đổi:

- Xác nhận **AccountId/region, ECS ID, attached Disk ID và đúng mount point**.
- Có snapshot/backup được tạo và trạng thái hoàn tất; với database cần tính nhất quán ở tầng ứng dụng.
- Kiểm tra disk partition scheme (GPT/MBR), FS (ext4/XFS), có LVM/RAID/encryption hay không.
- Xác nhận loại disk/instance/kernel hỗ trợ **online resize**; nếu offline, cần maintenance window và restart phù hợp.
- Dự báo dung lượng và **hiệu năng IOPS/throughput**; tăng GB không tự tăng hiệu năng theo đúng tỷ lệ ở mọi disk type.
- Xem thông báo đặc biệt từ Alibaba Cloud về một số ext4/kernel với disk **trên 16 TiB** trước khi online resize.

~~~bash
# Chỉ đọc: xác định đúng partition, filesystem và mount.
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT
df -hT /data
findmnt -no SOURCE,FSTYPE,TARGET /data
sudo blkid
~~~

### 9.3. Ví dụ ext4 không dùng LVM — không áp dụng nguyên xi cho mọi máy

**Giả định đã được xác minh:** disk có tên `/dev/vdb`, partition 1 là `/dev/vdb1`, đang được mount vào `/data` và filesystem `ext4`. Disk đã được tăng kích thước qua ECS console và snapshot đã hoàn tất.

~~~bash
# Chỉ chạy SAU khi kiểm chứng chính xác sơ đồ disk/partition.
# Đây là thao tác thay đổi cấu trúc storage; cần được phê duyệt.
sudo growpart /dev/vdb 1
sudo resize2fs /dev/vdb1

# Kiểm tra dung lượng đã được OS sử dụng.
lsblk -f
df -hT /data
~~~

**Không** thay `/dev/vdb` bằng tên disk đoán từ một máy khác; một số ECS mới dùng NVMe với tên khác. Nếu file system nằm trực tiếp trên disk (không partition), nếu có LVM/RAID hoặc partition không phải số 1, luồng thực hiện **khác** và cần làm theo hướng dẫn đúng case.

### 9.4. Ví dụ XFS không dùng LVM

Giả định disk/partition đích đã được xác minh và cloud disk đã tăng dung lượng:

~~~bash
# Bước partition phụ thuộc layout, ví dụ đã xác minh /dev/vdb1.
sudo growpart /dev/vdb 1

# XFS được mở rộng tại mount point (không dùng resize2fs).
sudo xfs_growfs /data
df -hT /data
~~~

**XFS và ext4 dùng công cụ khác nhau**; chạy `resize2fs` cho XFS hoặc `xfs_growfs` cho ext4 sẽ lỗi. Với LVM, cần đánh giá `pvresize`, `lvextend` và mở rộng filesystem đúng logical volume; không chạy những lệnh đó khi chưa có bản đồ device đã kiểm chứng.

### 9.5. Windows disk resize là quy trình khác

Trên Windows, sau khi tăng cloud disk, dùng **Disk Management → Rescan Disks → Extend Volume** ở partition phù hợp, hoặc PowerShell `Get-PartitionSupportedSize` và `Resize-Partition` sau khi kiểm tra đúng disk/drive letter. MBR có giới hạn dung lượng và quy tắc mở rộng partition; một số cấu hình cần GPT hoặc thao tác ngoại tuyến.

**Không dùng Linux `growpart` trên Windows.** Đừng làm theo ví dụ Linux nếu filesystem, OS, layout hoặc điều kiện instance khác với giả định.

## 10. Disk I/O bão hòa là vấn đề khác disk space đầy

Disk có thể còn 60% dung lượng nhưng vẫn làm app timeout vì **IOPS, throughput hoặc latency** chạm giới hạn disk/instance. Đây là một nguồn gây **load average cao và I/O wait**, dễ bị chẩn đoán nhầm thành CPU thiếu.

### 10.1. Xem iostat và tiến trình gây I/O

~~~bash
# Công cụ sysstat cần được cài từ trước hoặc trong window cho phép.
iostat -xz 1 5

# Chỉ khi đã cài iotop và có quyền phù hợp.
sudo iotop -o
~~~

| Metric | Ý nghĩa | Diễn giải |
| --- | --- | --- |
| `r/s`, `w/s` | Read/write requests mỗi giây | So nhu cầu thực và IOPS giới hạn |
| `rMB/s`, `wMB/s` (hoặc `rkB/s/wkB/s`) | Throughput đọc/ghi | Có chạm bandwidth limit? |
| `await`, `r_await`, `w_await` | Độ trễ I/O quan sát được | Tăng kéo dài cùng p95 app là dấu hiệu nghẽn |
| `aqu-sz` hoặc `avgqu-sz` tùy sysstat | Độ dài queue I/O trung bình | Queue dài có thể khiến request chờ |
| `%util` | Thời gian thiết bị bận theo mô hình iostat | Trên SSD/NVMe nhiều queue, 100% không luôn có nghĩa đạt mọi giới hạn |
| `wa` trong `top` | CPU chờ I/O | CPU có thể rảnh nhưng workload vẫn chậm |

Đối chiếu **Cloud Disk IOPS/throughput, instance type limits và billing mode**. Với cloud disk, giới hạn của ECS instance có thể thấp hơn khả năng của disk; nâng cấp disk một mình chưa chắc giải quyết nghẽn nếu giới hạn nằm ở instance.

### 10.2. Nguyên nhân phổ biến

- DB chạy trên ECS tạo nhiều random I/O; slow query, thiếu index hoặc đồng thời backup.
- Log debug ghi quá nhiều và flush đồng bộ.
- Nhiều process đọc một lượng lớn file trong cùng disk, ví dụ antivirus/indexing.
- Swap thrashing vì thiếu RAM.
- Nhiều file nhỏ dẫn tới metadata I/O và inode pressure.
- Disk performance level/instance cap không phù hợp tải.

Giải pháp tùy bằng chứng: giảm log level, điều chỉnh batch, cache đúng cách, tối ưu SQL, chuyển log sang SLS, phân disk data/log, chọn ESSD performance phù hợp hoặc đổi instance type. Không tăng disk capacity chỉ để “chữa IOPS” nếu dữ liệu cho thấy bottleneck thuộc giới hạn performance.

## 11. Windows Server: công cụ và dấu hiệu tương đương

Với ECS chạy **Windows Server**, dùng **Task Manager**, **Resource Monitor**, **Performance Monitor** và **Event Viewer** để phân tích CPU, memory, disk. Trước khi sửa, xác minh Instance ID/OS/drive letter, giữ bản sao dữ liệu và chụp metric.

| Linux | Windows | Mục tiêu |
| --- | --- | --- |
| `top`/`ps` | Task Manager → Details, Resource Monitor → CPU | Xác định process CPU |
| `free`/`vmstat` | Task Manager → Performance → Memory, Resource Monitor | Working Set, Available, Commit và paging |
| `iostat` | Resource Monitor → Disk, PerfMon Disk counters | Queue/latency/read-write |
| `df -hT` | File Explorer/`Get-Volume` | Disk free theo volume |
| `df -i` | Không tương đương trực tiếp cho NTFS | Kiểm tra số file và metadata theo NTFS |
| `journalctl` | Event Viewer → System/Application | System, service và application events |

Lệnh **PowerShell chỉ đọc**:

~~~powershell
# Xem process tốn CPU (CPU là thời gian CPU tích lũy, không phải % hiện tại).
Get-Process |
  Sort-Object CPU -Descending |
  Select-Object -First 10 Name,Id,CPU,WorkingSet64

# Memory hiện tại và counters (cần quyền thích hợp).
Get-CimInstance Win32_OperatingSystem |
  Select-Object TotalVisibleMemorySize,FreePhysicalMemory
Get-Counter '\Memory\Available MBytes'

# Disk/volume.
Get-Volume | Select-Object DriveLetter,FileSystem,Size,SizeRemaining
Get-Disk | Select-Object Number,FriendlyName,PartitionStyle,Size
Get-Partition | Select-Object DiskNumber,PartitionNumber,DriveLetter,Size
~~~

Nếu CPU cao, dùng Resource Monitor và PerfMon để xác nhận **tiến trình hay kernel/driver**; nếu RAM cao, xem Working Set, Commit, Standby/Cache. **Không End Task** dịch vụ sản xuất chỉ vì nó đứng đầu bảng. Nếu disk đầy, phải xác định đúng volume, cleanup policy, backup và thao tác **Extend Volume** đúng phân vùng; không thử format hoặc chuyển MBR→GPT trên production thiếu runbook.

## 12. Điều tra Spring Boot/JVM khi CPU hoặc RAM tăng

### 12.1. Phân biệt lỗi JVM với thiếu hạ tầng

| Dấu hiệu | Nguồn | Khả năng |
| --- | --- | --- |
| CPU Java cao + GC pause nhiều | ARMS JVM metrics/GC log | Heap pressure, high allocation, GC thrashing |
| CPU Java cao nhưng GC bình thường | Thread dump/JFR | Busy loop, mã tính toán nặng, serialization |
| RSS tăng nhưng heap ổn định | OS process metrics, native memory | Direct buffers, threads, native allocations |
| RPS tăng nhưng CPU chỉ thấp-vừa, latency cao | ARMS trace, `iostat`, DB metrics | I/O wait, SQL/network/downstream chậm |
| Java bị OOM kill không có `java.lang.OutOfMemoryError` | Kernel logs | Host/cgroup OOM killer thay vì JVM exception |
| JVM `OutOfMemoryError` nhưng host còn RAM | JVM logs, heap config | Heap `-Xmx` hoặc resource limit quá thấp |
| Log file tăng đột biến | `du`, log level, deploy diff | DEBUG/TRACE, exception loop, recursive logging |

Một `java.lang.OutOfMemoryError` do JVM phát sinh và Linux **OOM killer** là hai cơ chế khác nhau. Phải kiểm tra log cả hai bên.

### 12.2. Thu thập dữ liệu JVM theo mức rủi ro

~~~bash
# Kiểm tra phiên bản JVM và process Java khi tool tương ứng tồn tại.
java -version
ps -eo pid,%cpu,%mem,rss,comm,args --sort=-%cpu | head -n 20

# Lệnh jcmd chạy dưới user có quyền attach tương ứng;
# một số lệnh JVM phụ thuộc JDK, build, version và có overhead.
jcmd -l
jcmd 12345 GC.heap_info
jcmd 12345 Thread.print
~~~

`12345` là PID giả định. Trên JVM rất lớn hoặc đang bão hòa, thread dump có thể tốn tài nguyên, xuất nhiều dữ liệu nhạy cảm và ảnh hưởng latency; chỉ chạy theo runbook. **Không** bật heap dump `-XX:+HeapDumpOnOutOfMemoryError` rồi ghi vào phân vùng đang 100% mà không có chỗ chứa; heap dump có thể rất lớn và chứa dữ liệu nhạy cảm.

Tính dung lượng dự phòng cho **Xmx + metaspace + direct memory + thread stacks + OS + agents**; đo process RSS và số luồng thật. Với Java chạy trong container Docker/ACK trên ECS, cần kiểm tra cgroup limits và metrics container, không chỉ metric host.

### 12.3. Khắc phục theo lớp

**Tầng request:** rate limiting, bulkhead, timeout và giảm tải endpoint không cốt lõi để bảo vệ SLO; cẩn trọng không đánh rơi giao dịch đã nhận bền vững.

**Tầng ứng dụng:** giới hạn request concurrency, pagination/streaming, tối ưu query và batch; đặt giới hạn queue và connection pool, giảm tải GC.

**Tầng hạ tầng:** tăng ECS instance type nếu profiling cho thấy CPU/RAM vật lý không đủ; mở rộng ngang với ALB/ASG cho API stateless, giữ state trong RDS/OSS hoặc dịch vụ phù hợp. Kiểm tra Auto Scaling có đủ quota/capacity và số replica tối thiểu.

**Tầng sự cố:** một restart có kiểm soát có thể là giải pháp khôi phục tạm thời nếu memory leak chưa sửa; phải lưu bằng chứng, mở ticket sửa code và quan sát tái phát.

## 13. Kế hoạch khôi phục nhanh nhưng không đánh đổi tính đúng đắn

### 13.1. Thứ tự ưu tiên khi sự cố đang ảnh hưởng người dùng

1. **Giữ dữ liệu và quyền:** không làm mất giao dịch, tắt xác thực, xóa backup hay ghi đè disk.
2. **Giảm tải không thiết yếu:** hoãn batch, giảm worker concurrency, chặn lưu lượng bất thường theo chính sách.
3. **Duy trì core service:** nếu có nhiều ECS sau ALB, drain instance bị ảnh hưởng và để replica khỏe phục vụ.
4. **Chọn hành động phù hợp nút nghẽn:** CPU → tối ưu/tăng compute; RAM → giảm memory pressure/sửa leak; disk space → cleanup có kiểm chứng hoặc resize; disk I/O → giảm IOPS/đổi performance.
5. **Thu thập chứng cứ trước thay đổi lớn:** metric, logs, trạng thái disk, JVM, request ID và event.
6. **Thực thi theo change/incident:** owner, executor, observer, phương án rollback, mốc thời gian và điều kiện dừng.

### 13.2. Hướng xử lý nhanh theo mức độ

| Mức ảnh hưởng | Hành động phù hợp | Không nên làm |
| --- | --- | --- |
| Một ECS lỗi, còn backend khỏe | Rút khỏi ALB/ASG theo quy trình rồi điều tra | Force restart toàn cụm |
| CPU spike 3 phút nhưng SLO ổn | Quan sát/thu metric và nguồn workload | Nâng type ngay không có dữ liệu |
| Java OOM và 5xx tăng | Bảo vệ traffic, lưu OOM/GC evidence, restart/rollout khi cần | Chỉ tăng `-Xmx` vượt RAM host |
| Root filesystem 100% | Chụp snapshot, xác định file an toàn, resize nếu cần | Xóa `/var/lib` hoặc DB WAL |
| Disk I/O bão hòa | Xác định process và latency, throttle backup/batch | Chỉ tăng GB mà bỏ qua IOPS |
| ECS không truy cập được | Xem status/events/VNC/health diagnostics | Reset toàn bộ OS hoặc force reboot trước khi triage |

## 14. Chống tái diễn bằng giám sát và capacity planning

### 14.1. Alert phải phản ánh xu hướng và ảnh hưởng

| Tín hiệu | Ngưỡng minh họa | Điều cần phối hợp |
| --- | --- | --- |
| CPU utilization | Trên 85% trong 10 phút | RPS, p95, t-series credit balance |
| Load average | Cao hơn số vCPU kéo dài | `wa`/D-state để tránh nhầm CPU |
| MemAvailable | Dưới 10% trong 5 phút | Swap in/out, JVM RSS, OOM events |
| OOM killer events | Bất kỳ event với workload P0/P1 | Incident ngay, kiểm tra process/cgroup |
| Filesystem Use% | Warning 80%, critical 90% | Dự báo tốc độ tăng, đúng mount |
| Inode IUse% | Warning 80%, critical 95% | Số file nhỏ, workload |
| Disk `await`/IOPS | Vượt baseline/SLO và giới hạn disk | Instance IOPS limit, request latency |
| ECS t5/t6 CPU credit balance | Credit gần cạn khi CPU vượt baseline | Tải nền kéo dài và mode/billing |
| Spring Boot 5xx/p95 | Vượt service SLO | Endpoint, trace ID, dependency |

Ngưỡng chỉ là **ví dụ thiết kế**. CloudMonitor agent phải hoạt động để lấy nhiều chỉ số **guest OS**, và các alert metric cần kiểm tra cú pháp/tên thật trên console. Đối với nhiều service, nên alert theo **percentile, rate of change và dự báo thời gian đến lúc đầy** thay vì chỉ một số snapshot.

### 14.2. Dự báo disk-full

Giả sử partition có **100 GiB**, hiện dùng **80 GiB**, log tăng **3 GiB/ngày** và không có rotation:

~~~text
Available = 100 - 80 = 20 GiB
TimeToFull = 20 / 3 = khoảng 6,7 ngày

Nếu muốn hành động trước ngưỡng 90%:
HeadroomTo90 = 90 - 80 = 10 GiB
TimeTo90 = 10 / 3 = khoảng 3,3 ngày
~~~

Đây là phép tính **tuyến tính minh họa**, thực tế log có thể bùng nổ theo lưu lượng và file system có reserved blocks. Dự báo phải dùng **rate theo thời gian và mốc cảnh báo đủ sớm** để chụp snapshot, xử lý log hoặc mở rộng dung lượng.

### 14.3. Thay đổi kiến trúc để ít chạm ngưỡng

- Gửi application logs sang **SLS** và đặt retention/rotation theo yêu cầu điều tra, tránh giữ mãi trên root disk.
- Lưu file upload/batch output dài hạn ở **OSS/NAS** khi semantics ứng dụng phù hợp, không để root disk làm storage chính.
- Dùng **RDS** cho database managed nếu phù hợp yêu cầu thay vì tự vận hành DB/log trên ECS có cấu hình quá nhỏ.
- Dùng **Auto Scaling Group + ALB** cho workload stateless thay vì single point of failure.
- Phân vùng/đĩa dữ liệu cho log, cache, backup theo nhu cầu; tránh một thư mục tăng khiến root không boot được.
- Theo dõi **application SLO** song song với ECS metrics; CPU RAM thấp nhưng 5xx cao vẫn là sự cố.
- Lên lịch capacity review sau mỗi chiến dịch, deploy mới, tăng retention hoặc thay JVM/runtime.

## 15. Runbook mẫu: Spring Boot trên ECS chậm, OOM và disk đầy

**Bối cảnh giả định:** một API Spring Boot chạy trên hai ECS Pay-as-you-go phía sau ALB. Một ECS 4 vCPU/8 GiB RAM, disk hệ thống 40 GiB và data disk 100 GiB. Trong 30 phút, HTTP 5xx tăng từ 0,2% lên 12%, CPU 95%, `/var` đạt 99%, Java restart nhiều lần.

### G1 — Thu thập bằng chứng

~~~text
Incident ID: INC-ECS-2026-001
Account/region/instance: đối chiếu với CMDB và ECS console
Business impact: API /orders /checkout có lỗi
Timeline: 14:05 deploy; 14:12 log tăng; 14:18 CPU tăng; 14:25 OOM
Lấy: CloudMonitor CPU/memory/disk, ALB 5xx/healthy target,
     kernel OOM, journal, application log, GC metrics, recent change
~~~

Nếu `/var` 99%, tránh ghi thêm heap dump/core dump lớn vào `/var`. Nếu cần thu artifact, lựa chọn đường lưu trữ an toàn có dung lượng và quyền theo chính sách.

### G2 — Chẩn đoán có thứ tự

~~~bash
# Chỉ đọc, sau khi chọn đúng ECS.
date -Is
df -hT /var
df -i /var
free -h
top -b -n 1 | head -n 25
sudo journalctl -k --since "2 hours ago" \
  | grep -Ei 'out of memory|oom-kill|killed process' | tail -n 30
sudo du -xhd1 /var 2>/dev/null | sort -h
~~~

Giả định bằng chứng cho thấy: ứng dụng mới bật DEBUG gây log tăng 12 GiB; process Java tạo nhiều object lớn và GC liên tục; disk đầy làm ghi log fail, sau đó memory pressure/OOM. Đây là **giả thuyết phải được chứng minh bằng thời gian và log**, không thể kết luận chỉ từ CPU 95%.

### G3 — Khôi phục dịch vụ có kiểm soát

1. Xác minh replica còn lại đủ capacity; **drain backend lỗi** theo runbook ALB.
2. Rollback bản deploy gây log/GC bất thường theo pipeline được phê duyệt.
3. Nếu phải giải phóng dung lượng, **snapshot** đúng disk và xử lý **log archive cũ** theo retention; không xóa hệ thống hoặc DB.
4. Nếu dung lượng vẫn thiếu, mở rộng cloud disk đúng device/FS và xác minh OS đã nhận.
5. Kiểm tra OOM sau rollout: `MemAvailable`, GC, RSS và API 5xx; không chỉ nhìn process đang chạy.
6. Đưa ECS trở lại pool theo từng bước, kiểm tra order read/checkout và dữ liệu.

### G4 — Xác minh và RCA

| Bằng chứng sau sửa | Tiêu chí đạt |
| --- | --- |
| ALB healthy backend | Đủ replica và health checks |
| 5xx và p95 latency | Về ngưỡng SLO đã duyệt |
| CPU và `wa` | Về mức nền, không có nghẽn I/O mới |
| MemAvailable/swap/OOM log | Không còn OOM mới, memory ổn định |
| Disk Use%/IUse% | Có headroom và rotation/alert |
| JVM | GC pause/heap và thread ổn định |
| Nghiệp vụ | Order/checkout không thiếu hoặc nhân đôi |
| Cost và capacity | Phí disk/instance sau thay đổi được review |
| Root cause | Đã tạo ticket fix log config/memory allocation và regression test |

## 16. Bài thực hành: phân loại và sửa ba sự cố ECS

**Yêu cầu:** dùng **ECS lab được cấp quyền**, không cố tạo lỗi OOM/disk full trên production. Nếu không có ECS lab, phân tích dữ liệu mô phỏng và thiết kế runbook. Không bắt buộc thực thi kill/resize trong bài.

### Case A — CPU 100% sau khi chạy batch

**Dữ liệu giả định:** 2 vCPU, load 2,8, CPU user 94%, `iowait` 2%, Java process CPU cao; batch vừa tăng workers từ 2 lên 16.

Nhiệm vụ:

1. Xác định nút nghẽn chính là CPU hay disk I/O và nêu chỉ số chứng minh.
2. Viết các lệnh read-only để thu thập PID, CPU, Java thread/GC và RPS.
3. Đề xuất giới hạn batch concurrency/timeout, nếu cần thì Auto Scaling/instance type.
4. Xác định điều kiện dừng batch và kiểm tra ảnh hưởng dữ liệu.

### Case B — RAM cạn, Java bị OOM kill

**Dữ liệu giả định:** 8 GiB RAM, `MemAvailable` 160 MiB, swap in/out liên tục, kernel log `Killed process ... (java)`; `-Xmx6g` và số thread tăng gấp 4 sau deploy.

Nhiệm vụ:

1. Phân biệt JVM heap OOM và Linux OOM killer.
2. Liệt kê các thành phần RAM ngoài heap cần xét.
3. Đề xuất giảm concurrency, giới hạn thread pool, lấy metrics và sửa code.
4. Nếu đổi ECS type, trình bày **stop/restart/backup/HA/billing** bắt buộc.

### Case C — Disk 100% nhưng `du` không tìm thấy 20 GiB

**Dữ liệu giả định:** `df -hT /var` báo 100%; `du -xhd1 /var` cộng được ít hơn nhiều; `lsof +L1` thấy một Java process giữ file log đã bị xóa dung lượng lớn.

Nhiệm vụ:

1. Giải thích vì sao `df` và `du` khác nhau.
2. Đưa cách xử lý an toàn để ứng dụng đóng/reopen log file.
3. Xây log retention/rotation và alert.
4. Phân biệt trường hợp khác: `df -i` cũng báo 100% do quá nhiều file nhỏ.

### Bài thực hành mở rộng — Disk đã resize nhưng OS vẫn báo thiếu

Giả định disk `/dev/vdb` 100→150 GiB ở ECS console, nhưng `df -hT /data` vẫn 100 GiB. Hãy xác định:

- Đã resize disk raw chưa?
- Partition, filesystem và có LVM hay không?
- Đang dùng ext4 hay XFS?
- Có snapshot và môi trường thử không?
- Những lệnh nào chỉ dùng sau khi xác minh đúng device?
- Sau sửa, kiểm tra bằng `lsblk`, `df`, file I/O và ứng dụng ra sao?

**Sản phẩm nộp:** bản phân loại nguyên nhân, bảng metric trước/sau, danh sách lệnh chỉ đọc, runbook thay đổi có phê duyệt, phương án dữ liệu/rollback và checklist ngăn tái diễn.

## 17. Bảng chẩn đoán nhanh khi vận hành

| Dấu hiệu | Kiểm tra đầu tiên | Không nên kết luận vội | Hướng tiếp theo |
| --- | --- | --- | --- |
| CPU 100%, `us` cao | `top`, `ps`, application traces | “Cloud ECS bị lỗi” | Process/traffic/profiling |
| CPU thấp, load cao | `vmstat`, `top wa`, `iostat` | “Thiếu vCPU” | I/O queue, disk performance |
| t6 sau peak chậm | CPU credit balance/mode | “CPU 40% nên còn dư” | Baseline, credits, đổi family |
| Used RAM 90% | `free -h` Available | “Phải reboot” | Swap, RSS, cache, OOM |
| OOM killer trong kernel | `journalctl -k` | “GC tuning chắc đủ” | Host/cgroup budget, code/capacity |
| Java heap OOME | JVM GC/heap logs | “Host toàn bộ RAM đã hết” | Heap limit, leak, allocation |
| `df` đầy, `du` nhỏ | `lsof +L1` | “Xóa thêm file bất kỳ” | FD còn mở, log rotation |
| `df -i` 100% | Đếm file theo directory | “Disk còn GB thì OK” | Inode/file lifecycle |
| Disk đã mua thêm nhưng `df` không đổi | `lsblk`/`findmnt` | “Resize thất bại trên cloud” | Partition/LVM/FS extend |
| Disk latency cao, còn nhiều GB | `iostat -xz` | “Cần mua thêm GB” | IOPS, throughput, hot process |
| Mất SSH và app không chạy | ECS status/events/VNC | “Phải force reboot” | Guest OS/network/health diagnosis |
| Sau reboot tạm hết lỗi | Lịch sử metric/log | “Đã sửa xong” | RCA, memory leak, disk growth |

## 18. Câu hỏi tự kiểm tra

1. Vì sao `load average = 12` trên ECS 4 vCPU chưa đủ để kết luận thiếu CPU?
2. Điều gì khác nhau giữa `us`, `sy`, `wa` và các process ở trạng thái D?
3. ECS t5/t6 có thể chậm khi CPU utilization chưa chạm 100% vì sao?
4. `free -h` báo `used` 90% nhưng `available` 40%; có thể nói bị memory pressure chưa?
5. Phân biệt `java.lang.OutOfMemoryError` và Linux OOM killer. Cần đọc những log nào?
6. Tại sao đặt `-Xmx` bằng đúng RAM vật lý của ECS có rủi ro?
7. Khi `df -h` báo còn dung lượng nhưng thao tác tạo file trả `ENOSPC`, cần kiểm tra gì?
8. Tại sao xóa một log 40 GiB đôi khi không làm `df` giảm?
9. Sau khi tăng cloud disk 100→150 GiB qua ECS console, vì sao `df` vẫn có thể thấy 100 GiB?
10. Nếu file system là XFS, dùng `resize2fs` được không? Với LVM, cần kiểm tra thêm lớp nào?
11. Tăng disk size và tăng disk IOPS có phải cùng một việc?
12. ECS CloudMonitor không có biểu đồ RAM dù CPU vẫn hiển thị; giả thuyết và hướng xác minh?
13. Vì sao force reboot hoặc `kill -9` không nên là bước đầu của incident?
14. Nếu API đã hồi phục sau restart nhưng RAM tiếp tục tăng mỗi giờ, khi nào mới được đóng incident?
15. Đổi instance type Pay-as-you-go có thể ảnh hưởng dịch vụ và chi phí ra sao?

## 19. Tài liệu Alibaba Cloud tham khảo

Tài liệu chính thức dùng để đối chiếu các thay đổi về ECS console, phiên bản guest OS, disk type và giới hạn instance tại thời điểm thực thi:

1. [ECS — Monitor and troubleshoot performance issues](https://www.alibabacloud.com/help/en/ecs/monitoring-and-troubleshooting-for-performance-issues) — CPU, memory, disk, network và CloudMonitor agent.
2. [ECS — Identify and troubleshoot instance issues](https://www.alibabacloud.com/help/en/ecs/user-guide/identify-and-troubleshoot-instance-issues) — monitoring, health diagnosis và system events.
3. [ECS — High CPU utilization or load on Linux](https://www.alibabacloud.com/help/en/ecs/support/query-and-case-analysis-linux-cpu-load) — process CPU, load, I/O wait và kernel.
4. [ECS — High CPU utilization on Windows](https://www.alibabacloud.com/help/en/ecs/what-do-i-do-if-cpu-utilization-is-high-on-a-windows-instance) — Resource Monitor và PerfMon.
5. [ECS — Burstable instances t5/t6 and CPU credits](https://www.alibabacloud.com/help/en/ecs/user-guide/burst-performance-instance-overview) — baseline, Standard/Unlimited, credit charges.
6. [ECS — Troubleshoot OOM issues on Linux](https://www.alibabacloud.com/help/en/ecs/support/how-to-solve-the-oom-problem-of-linux-instances) — kernel OOM, logs và remediation.
7. [ECS — High memory usage on Linux](https://www.alibabacloud.com/help/en/ecs/support/how-to-deal-with-the-system-high-memory-usage-problems).
8. [ECS — High memory usage on Windows](https://www.alibabacloud.com/help/en/ecs/support/troubleshooting-and-solutions-for-high-memory-usage-in-windows-system).
9. [ECS — Resolve full disk space on Linux](https://www.alibabacloud.com/help/en/ecs/user-guide/resolve-the-issue-of-insufficient-disk-space-on-a-linux-instance) — disk usage, inode, deleted-open files.
10. [ECS — Resize a cloud disk on Linux](https://www.alibabacloud.com/help/en/ecs/user-guide/resize-linux-cloud-disks) — raw disk và partition/file system extension.
11. [ECS — Resize a cloud disk on Windows](https://www.alibabacloud.com/help/en/ecs/user-guide/resize-windows-cloud-disks) — Disk Management, partition/volume.
12. [ECS — High disk I/O load on Linux](https://www.alibabacloud.com/help/en/ecs/support/troubleshooting-and-solution-for-high-disk-i-o-load-in-linux-system) — `iostat`, `iotop`, IOPS/throughput.
13. [ECS — Change pay-as-you-go instance type](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-type-of-a-pay-as-you-go-instance) — stop/start và giới hạn.
14. [ECS — Change subscription instance type](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-types-of-subscription-instances) — restart và compatibility.
15. [ECS — Restart instances safely](https://www.alibabacloud.com/help/en/ecs/user-guide/restart-instances) — normal vs force reboot.
16. [ECS — Troubleshoot Linux instance downtime](https://www.alibabacloud.com/help/en/ecs/support/troubleshoot-instance-panic-issues) — OOM, kernel panic và self-service diagnostics.

**Kết quả mong đợi:** mỗi sự cố ECS phải có thể truy ngược được **triệu chứng nghiệp vụ → đúng instance/account/region → metric và log thực → phân biệt CPU/RAM/disk space/inode/I/O → hành động ít rủi ro nhất → xác minh dữ liệu và SLO → RCA và cảnh báo**. Một máy chạy lại sau restart chưa phải là hệ thống đã được sửa nếu nguyên nhân tăng tài nguyên và rủi ro tái phát vẫn còn.
