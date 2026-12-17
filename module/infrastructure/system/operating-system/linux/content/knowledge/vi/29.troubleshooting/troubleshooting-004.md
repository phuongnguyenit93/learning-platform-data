# Chẩn đoán hệ thống chậm theo CPU, RAM, I/O và mạng

## Mục tiêu và phạm vi

Bài này thuộc chương **Chẩn đoán sự cố** của Linux. Môi trường thực hành là Ubuntu trên máy trạm hoặc máy chủ, dùng systemd; các ví dụ phù hợp với Ubuntu LTS thông dụng. Tên thiết bị, PID, interface và dịch vụ phải được thay bằng giá trị của máy thực tế.

Sau bài học, bạn có thể:

- Chuyển phản ánh “máy chậm” thành triệu chứng đo được.
- Phân biệt tải CPU, áp lực RAM, chờ lưu trữ và chậm kết nối mạng.
- Kết hợp số liệu toàn máy với tiến trình, dịch vụ và thời điểm phát sinh.
- Đề xuất một thay đổi ít rủi ro, rồi kiểm chứng hiệu quả bằng cùng phép đo.

Chỉ thực hành trên hệ thống bạn quản lý hoặc được phép kiểm tra. Các lệnh quan sát dưới đây không chủ động thay cấu hình. Việc cài công cụ, dừng job, sửa giới hạn tài nguyên hay đổi lịch chạy là thay đổi vận hành, cần được cho phép riêng. Không dùng máy đang phục vụ người dùng để tạo tải thử tùy tiện.

## 1. “Bận” không đồng nghĩa với “nghẽn”

Một tài nguyên có thể bận nhưng vẫn hoàn thành công việc đúng hạn. Ngược lại, một ứng dụng có thể chậm dù tổng CPU còn rảnh, vì một luồng duy nhất, một khóa hoặc một dịch vụ phụ thuộc đang giới hạn tiến độ.

Với từng tài nguyên, đặt ba câu hỏi:

| Câu hỏi | Điều cần quan sát | Ví dụ |
|---|---|---|
| Đang dùng bao nhiêu? | Mức sử dụng và tốc độ xử lý | CPU bận, RAM khả dụng, lưu lượng đọc/ghi |
| Có phải đợi không? | Hàng đợi, độ trễ, thời gian bị trì hoãn | Task chờ CPU, yêu cầu I/O chờ, RTT tăng |
| Có lỗi không? | Lỗi, timeout, lần thử lại, thông báo kernel | OOM, lỗi thiết bị, TCP retransmission |

Không áp dụng một ngưỡng “80% là lỗi” cho mọi máy. Hãy đối chiếu với:

1. Mức bình thường của **chính workload đó**.
2. Mục tiêu dịch vụ, chẳng hạn p95 dưới 300 ms.
3. Số người dùng, số job đồng thời và lượng công việc mỗi giây.
4. Cấu hình máy, giới hạn dịch vụ và thay đổi gần nhất.

**Độ trễ p95** là mốc mà khoảng 95% quan sát không vượt quá. Ghi cả độ trễ lẫn throughput: hệ thống có thể trả lời nhanh hơn chỉ vì đang xử lý ít yêu cầu hơn.

## 2. Khoanh vùng trước khi mở công cụ

### 2.1. Ghi một mô tả có thể kiểm chứng

Thay vì “server lag”, hãy ghi:

> Từ 09:00 đến 09:10 theo giờ máy chủ, API báo cáo tăng p95 từ 200 ms lên 3 s ở khoảng 40 yêu cầu/giây; SSH vẫn dùng được; tác vụ sao lưu bắt đầu gần 09:00.

Cần xác định:

- Chậm toàn máy hay chỉ một ứng dụng, endpoint hoặc người dùng?
- Xảy ra liên tục, theo chu kỳ hay sau một triển khai?
- Chậm từ máy khách nhưng truy cập ngay trên máy chủ có bình thường không?
- Có sự thay đổi số worker, dữ liệu đầu vào, backup, gói phần mềm hoặc hạ tầng không?
- Bằng chứng thuộc múi giờ nào? Các máy liên quan đã đồng bộ thời gian chưa?

### 2.2. Thu một bộ thông tin nền nhỏ

Chạy trong Bash trên Ubuntu:

```bash
date -Is
uptime
nproc
uname -r
free -h
df -hT
df -ih
vmstat 1 6
```

Ghi lại thời điểm và kết quả, không chỉ chụp một con số đỏ trên màn hình. Nếu hệ thống vẫn ổn định, thu thêm các mẫu trong khoảng 30–60 giây lúc đang chậm, rồi một khoảng tương tự lúc bình thường.

Với `vmstat 1 6`, các trường tốc độ trong báo cáo đầu phản ánh trung bình từ lúc khởi động; các báo cáo tiếp theo phản ánh khoảng một giây. Trạng thái tiến trình và bộ nhớ không phải mọi trường đều là trung bình từ lúc boot. Không dùng hàng đầu như bằng chứng cho đợt chậm vừa xảy ra. Xem [tài liệu vmstat của Ubuntu](https://manpages.ubuntu.com/manpages/jammy/man8/vmstat.8.html).

`df -hT` và `df -ih` kiểm tra dung lượng và inode. Phân vùng đầy là vấn đề khác với thiết bị có độ trễ cao; cả hai có thể làm ứng dụng không hoạt động bình thường.

### 2.3. Chuẩn bị công cụ nếu máy thực hành chưa có

`mpstat`, `pidstat`, `iostat` và `sar` thuộc gói `sysstat`. Kiểm tra trước:

```bash
command -v vmstat free top ip ss
command -v mpstat pidstat iostat sar curl
```

Chỉ trên máy được phép cài gói:

```bash
sudo apt update
sudo apt install sysstat curl
```

Không cần bật thu thập lịch sử để chạy các phép đo trực tiếp có interval trong bài. Nếu không có quyền cài, dùng công cụ sẵn có và ghi rõ dữ liệu còn thiếu. Không coi “không đọc được” là “không có lỗi”.

Thu thập vừa đủ. Log và danh sách socket có thể lộ tên nội bộ, địa chỉ máy và thông tin người dùng. Không đưa token, chuỗi kết nối hoặc toàn bộ log thô lên nơi chia sẻ công khai.

## 3. CPU: thiếu năng lực tính toán hay đang chờ thứ khác?

### 3.1. Hiểu load average

`uptime` hiển thị load average cho 1, 5 và 15 phút. Trên Linux, tải này bao gồm task có thể chạy và task ở trạng thái ngủ không ngắt được. Nó **không phải phần trăm CPU** và không được chuẩn hóa theo số CPU. Xem [uptime của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/uptime.1.html).

Ví dụ, load 8 trên máy 4 CPU logic là tín hiệu cần điều tra, không đủ để kết luận “CPU quá tải”. Nếu nhiều task đang chờ I/O, tăng CPU có thể không xử lý được nguyên nhân.

### 3.2. Quan sát từng CPU và tiến trình

```bash
mpstat -P ALL 1 5
pidstat -u -p ALL 1 5
top
```

Trong `top`, nhấn `1` để xem từng CPU; nhấn `q` để thoát. Khi đã xác định PID, ví dụ 2480:

```bash
top -H -p 2480
```

Các dấu hiệu cần ghép lại:

| Dấu hiệu | Giả thuyết cần kiểm chứng |
|---|---|
| Nhiều CPU liên tục ít idle, hàng chờ chạy tăng | Workload có thể đang thiếu CPU |
| Một CPU gần kín, các CPU khác rảnh | Luồng nóng hoặc mức song song thấp |
| `%sys` cao bất thường | Công việc trong kernel; cần xem workload, syscall hoặc xử lý mạng |
| `%steal` tăng trên máy ảo | Cần kiểm tra phân bổ tài nguyên ở lớp ảo hóa |
| CPU còn rảnh nhưng dịch vụ chậm | Chuyển sang I/O, mạng, khóa hoặc giới hạn dịch vụ |

`mpstat` phân biệt thời gian user, system, idle, iowait và steal; `-P ALL` hiển thị từng CPU. Steal là thời gian chờ không tự nguyện khi hypervisor phục vụ bộ xử lý ảo khác. Xem [mpstat của Ubuntu](https://manpages.ubuntu.com/manpages/jammy/man1/mpstat.1.html).

Trong chế độ Irix của `top`, tiến trình nhiều luồng có thể vượt 100% CPU; chế độ Solaris chuẩn hóa theo tổng CPU. Vì thế phải biết cách công cụ chuẩn hóa trước khi so sánh phần trăm của tiến trình với phần trăm toàn máy. Xem [hướng dẫn top](https://manpages.ubuntu.com/manpages/resolute/man1/top.1.html).

### 3.3. Đọc phần CPU của vmstat

- `r`: số task chạy hoặc sẵn sàng chạy.
- `b`: số task bị chặn chờ I/O hoàn tất.
- `us`, `sy`, `id`: thời gian user, system và idle.
- `wa`: thời gian iowait, không phải phần trăm độ bận của ổ đĩa.
- `st`: thời gian bị lấy đi trong môi trường ảo hóa.

Đối chiếu `r` qua nhiều mẫu với khả năng CPU dành cho workload. Định nghĩa cột được mô tả trong [vmstat của Ubuntu](https://manpages.ubuntu.com/manpages/jammy/man8/vmstat.8.html).

Không diễn giải `wa` bằng câu “ổ đĩa bận 40%”. Đây là số liệu kế toán thời gian CPU, có giới hạn khi diễn giải trên máy nhiều CPU; Linux cũng lưu ý rằng giá trị iowait không đáng tin cậy để suy ra độc lập tình trạng I/O. Xem [tài liệu /proc/stat của kernel](https://docs.kernel.org/filesystems/proc.html).

**Kết luận CPU nên có dạng:** “Trong cửa sổ chậm, CPU 0–3 gần kín, hàng chờ chạy tăng và tiến trình X chiếm phần lớn thời gian CPU”. Tránh câu “load cao nên phải mua CPU”.

## 4. RAM: phân biệt cache hữu ích với áp lực bộ nhớ

### 4.1. Đừng chỉ nhìn cột free

```bash
free -h
vmstat 1 6
pidstat -r -p ALL 1 5
```

Linux tận dụng RAM cho cache. `available` trong `free` là ước lượng bộ nhớ có thể dùng cho ứng dụng mới mà không cần swap; nó hữu ích hơn chỉ nhìn `free`. Swap đã dùng không tự chứng minh đang thiếu RAM ở thời điểm đo. Xem [free của Ubuntu](https://manpages.ubuntu.com/manpages/jammy/man1/free.1.html).

Tìm sự kết hợp:

- `available` giảm và duy trì rất thấp so với nhu cầu thông thường.
- `si`/`so` xuất hiện liên tục trong `vmstat`, thay vì chỉ swap đang có dữ liệu.
- Ứng dụng tăng độ trễ cùng thời điểm áp lực bộ nhớ tăng.
- Có OOM hoặc bộ đếm lỗi bộ nhớ của dịch vụ tăng.

`si` và `so` là tốc độ swap vào/ra; giữ nguyên đơn vị của công cụ khi ghi chép, không tự suy đơn vị từ tùy chọn hiển thị bộ nhớ. Xem [vmstat](https://manpages.ubuntu.com/manpages/jammy/man8/vmstat.8.html).

### 4.2. Xác định tiến trình nhưng không kết luận rò rỉ quá sớm

`pidstat -r` cho phép quan sát RSS, bộ nhớ ảo và page fault theo task. Major page fault cần nạp trang từ bộ nhớ phụ, nhưng có thể là trang của file, không chỉ là swap. Minor page fault không cần nạp trang từ thiết bị lưu trữ. Xem [pidstat của Ubuntu](https://manpages.ubuntu.com/manpages/jammy/man1/pidstat.1.html).

RSS lớn chưa đủ chứng minh rò rỉ bộ nhớ. Hãy theo dõi cùng workload trong thời gian đủ dài, phân biệt tăng do cache, tăng theo số kết nối và tăng không hồi phục sau các chu kỳ công việc. Không cộng RSS của nhiều tiến trình rồi coi đó là bộ nhớ vật lý duy nhất, vì có trang chia sẻ.

Đọc log có giới hạn thời gian, dùng quyền quản trị nếu được phép:

```bash
sudo journalctl -k --since "-15 min" --no-pager
journalctl -u report-api.service --since "-15 min" --no-pager
```

Tìm bằng chứng OOM, tiến trình bị kết thúc hoặc lỗi cấp phát. PID bị OOM chọn không nhất thiết là tiến trình gây toàn bộ áp lực. Không thấy log OOM cũng không loại trừ việc ứng dụng bị chậm do reclaim hoặc do giới hạn riêng.

**Không dùng như “mẹo chữa chậm”:** xóa cache kernel, tắt swap hoặc tăng `swappiness` tùy ý. Những thay đổi đó có thể làm I/O tăng, làm mất bằng chứng hoặc tăng nguy cơ hết bộ nhớ.

## 5. I/O: dung lượng, throughput và độ trễ là ba việc khác nhau

### 5.1. Từ đường dẫn ứng dụng đến thiết bị

Giả sử dữ liệu ứng dụng nằm ở `/srv/report-data`:

```bash
findmnt -T /srv/report-data
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
df -hT /srv/report-data
df -i /srv/report-data
iostat -xz -y 1 5
pidstat -d -p ALL 1 5
```

Không mặc định ổ dữ liệu là `sda`. Nó có thể nằm trên NVMe, volume ảo, LVM, RAID hoặc filesystem mạng. Xác định lớp nào đang quan sát; tránh cộng lưu lượng của volume logic với thiết bị vật lý phía dưới rồi tính hai lần.

### 5.2. Đọc iostat theo quan hệ, không theo một ngưỡng

`-x` hiển thị số liệu mở rộng, `-z` bỏ thiết bị không hoạt động và `-y` bỏ báo cáo tích lũy từ lúc boot.

| Cột thường gặp | Ý nghĩa |
|---|---|
| `r/s`, `w/s` | Số yêu cầu đọc, ghi mỗi giây |
| `rkB/s`, `wkB/s` | Lưu lượng đọc, ghi |
| `r_await`, `w_await` | Độ trễ đọc, ghi trung bình, đơn vị ms |
| `aqu-sz` | Số yêu cầu I/O đang tồn tại trung bình |
| `%util` | Tỷ lệ thời gian có yêu cầu I/O gửi đến thiết bị |

`await` gồm thời gian xếp hàng và xử lý. Tên cột thay đổi theo phiên bản. `%util` gần 100% có ý nghĩa với thiết bị xử lý tuần tự, nhưng không phải phép đo đầy đủ năng lực của RAID hoặc SSD xử lý song song. Xem [iostat của Ubuntu](https://manpages.ubuntu.com/manpages/jammy/man1/iostat.1.html).

Một hướng điều tra tốt là: độ trễ tăng so với baseline, hàng đợi tăng, ứng dụng chậm cùng lúc và tiến trình liên quan có hoạt động I/O tương ứng. Throughput thấp vẫn có thể đi kèm độ trễ cao nếu workload gồm nhiều yêu cầu nhỏ hoặc chờ đồng bộ.

`pidstat -d` giúp tìm task đọc/ghi; số liệu không nhất thiết khớp tức thời với `iostat` vì cache và thời điểm ghi xuống thiết bị. Không coi một giá trị `iodelay` bằng 0 là đủ loại trừ chờ I/O khi hạch toán độ trễ không được bật. Xem [pidstat](https://manpages.ubuntu.com/manpages/jammy/man1/pidstat.1.html).

### 5.3. Phân biệt nghẽn hiệu năng với lỗi thiết bị

Nếu log kernel có lỗi I/O, reset thiết bị hoặc filesystem chuyển read-only, ưu tiên bảo toàn dữ liệu và quy trình xử lý lưu trữ. Không tiếp tục tăng tải để “xác nhận ổ yếu”, không chạy sửa filesystem trên filesystem đang mount.

Nếu mount là NFS hoặc lưu trữ từ xa, `iostat` của ổ cục bộ không mô tả trọn đường dữ liệu. Cần kiểm tra cả client, đường mạng và máy chủ lưu trữ.

## 6. Mạng: chia chậm theo từng giai đoạn

### 6.1. Quan sát lưu lượng, lỗi và socket

Chỉ kiểm tra interface, đích và dịch vụ trong phạm vi được phép:

```bash
ip -br address
ip route
ip -s link show dev enp1s0
sar -n DEV,EDEV,TCP,ETCP 1 5
ss -s
ss -tin dst 192.0.2.10
```

`enp1s0` và `192.0.2.10` là giá trị minh họa; thay bằng interface và máy phụ thuộc thực tế.

- `DEV`: lưu lượng interface.
- `EDEV`: lỗi và gói bị loại tại interface.
- `TCP`/`ETCP`: hoạt động TCP, gồm tốc độ retransmission.

Các nhóm thống kê này được mô tả trong [sar của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/sar.sysstat.1.html). `ip -s` yêu cầu hiển thị thống kê; xem [ip của Ubuntu](https://manpages.ubuntu.com/manpages/jammy/man8/ip.8.html).

Với bộ đếm tích lũy của `ip`, lấy ít nhất hai ảnh chụp cách nhau một khoảng biết trước. Một số lỗi đã tồn tại nhiều ngày không chứng minh đang có lỗi trong phút vừa qua.

`ss -i` có thể hiển thị RTT và thông tin TCP. Hàng đợi socket hoặc retransmission cần được theo dõi theo thời gian; một hàng đợi khác 0 không tự chứng minh mất gói hoặc nghẽn mạng. Xem [ss của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/ss.8.html).

RTT tăng hoặc retransmission tăng chỉ khoanh vùng một hướng điều tra. Nguyên nhân có thể ở đường truyền, đầu nhận, tài nguyên máy hoặc thiết bị trung gian. Không kết luận “cáp hỏng” chỉ từ TCP retransmission.

### 6.2. Tách DNS, TCP, TLS và thời gian phản hồi

Dùng một endpoint GET nhỏ, không thay đổi dữ liệu, trên dịch vụ bạn được phép đo. Mỗi lần chỉ gửi một yêu cầu; không biến bước kiểm tra thành load test.

```bash
curl -sS -o /dev/null --connect-timeout 3 --max-time 10 \
  -w 'http=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total}\n' \
  https://app.example.internal/health
```

Không thêm `-k` để bỏ xác thực chứng chỉ. Nếu endpoint yêu cầu xác thực, dùng cách được tổ chức cho phép và không ghi bí mật vào báo cáo.

Các mốc `time_*` trên tính bằng giây và chủ yếu tích lũy từ khi bắt đầu. Trong một kết nối HTTPS mới, trực tiếp, không redirect:

- DNS: `time_namelookup`.
- TCP xấp xỉ: `time_connect - time_namelookup`.
- TLS xấp xỉ: `time_appconnect - time_connect`.
- Phần sau bắt tay đến byte đầu: `time_starttransfer - time_appconnect`.
- Nhận phần còn lại: `time_total - time_starttransfer`.

Phần chờ byte đầu không chỉ là thời gian CPU máy chủ; nó có thể gồm truyền yêu cầu, hàng đợi và phụ thuộc phía server. Proxy, redirect, tái sử dụng kết nối làm cách tách cần điều chỉnh. Xem [tài liệu curl về write-out](https://curl.se/docs/manpage.html).

Ping thành công không chứng minh HTTP hoặc truy vấn cơ sở dữ liệu nhanh. Ping thất bại cũng chưa đủ kết luận dịch vụ ngừng hoạt động vì ICMP có thể bị chặn. Hãy đo đúng giao thức mà người dùng đang gặp vấn đề.

## 7. PSI: kiểm tra công việc có thực sự bị trì hoãn

Khi kernel cung cấp PSI:

```bash
cat /proc/pressure/cpu
cat /proc/pressure/memory
cat /proc/pressure/io
```

- `some`: tỷ lệ thời gian có ít nhất một task bị trì hoãn vì tài nguyên.
- `full`: tỷ lệ thời gian mọi task không idle cùng bị trì hoãn vì tài nguyên đó.
- `avg10`, `avg60`, `avg300`: xu hướng theo cửa sổ 10, 60, 300 giây.
- `total`: thời gian trì hoãn tích lũy, microsecond.

CPU `full` không có ý nghĩa ở cấp toàn hệ thống; không lấy nó làm chỉ báo CPU khỏe. PSI không đo áp lực mạng. Xem [tài liệu PSI chính thức của Linux kernel](https://docs.kernel.org/accounting/psi.html).

Ví dụ, I/O `some avg10=25.00` không có nghĩa “ổ đĩa dùng 25%”. Nó nói về thời gian công việc bị trì hoãn. Đối chiếu PSI với độ trễ ứng dụng và số liệu thiết bị trong cùng cửa sổ; PSI không tự chỉ ra PID gây nghẽn.

Nếu các file không tồn tại, ghi “PSI không khả dụng trong môi trường này”, không ghi áp lực bằng 0.

## 8. Máy còn rảnh nhưng dịch vụ bị giới hạn riêng

Một dịch vụ hoặc container có thể chạm giới hạn CPU/RAM dù host còn dư tài nguyên. Với dịch vụ systemd, lấy đường dẫn cgroup thực tế:

```bash
systemctl show report-api.service -p ControlGroup --value
```

`systemctl show` dùng để đọc các thuộc tính của unit; xem [systemctl chính thức](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Trên cgroup v2, nếu kết quả là `/system.slice/report-api.service`, có thể đọc các file có sẵn:

```bash
cat /sys/fs/cgroup/system.slice/report-api.service/cpu.max
cat /sys/fs/cgroup/system.slice/report-api.service/cpu.stat
cat /sys/fs/cgroup/system.slice/report-api.service/memory.current
cat /sys/fs/cgroup/system.slice/report-api.service/memory.max
cat /sys/fs/cgroup/system.slice/report-api.service/memory.events
```

`cpu.max` gồm quota và period; `50000 100000` tương đương ngân sách trung bình 0,5 CPU. `max` biểu thị không đặt giới hạn tại cấp đó. Theo dõi mức tăng `nr_throttled`/`throttled_usec`, không chỉ giá trị tích lũy.

`memory.current` và `memory.max` giúp so mức sử dụng với giới hạn; mức tăng `oom` hoặc `oom_kill` trong `memory.events` là bằng chứng cần điều tra. Giới hạn ở cgroup cha cũng có thể tác động. Xem [tài liệu cgroup v2 của kernel](https://docs.kernel.org/admin-guide/cgroup-v2.html).

Không viết vào các file này như một bước chẩn đoán. Nếu hệ thống dùng cgroup v1 hoặc controller không được cung cấp, các đường dẫn trên không áp dụng. Dùng cấu hình dịch vụ hoặc nền tảng container tương ứng để kiểm tra, không tự tạo file còn thiếu.

## 9. Ví dụ xuyên suốt: load cao nhưng CPU không nghẽn

### 9.1. Đề bài

Máy ảo Ubuntu có 4 vCPU và 8 GiB RAM. `report-api.service` và job xuất dữ liệu `report-export.service` dùng chung filesystem ext4 trên `/dev/vda2`, mount tại `/srv/report-data`. Đây là **số liệu giả lập để học cách suy luận**, không phải kết quả đo máy thật.

Ở khoảng 40 yêu cầu/giây:

- Bình thường: p95 API 180 ms, tỷ lệ lỗi dưới 0,1%.
- Từ 09:00: p95 tăng lên 2.800 ms; job xuất dữ liệu bắt đầu lúc 09:00.
- Không có triển khai mới trong khoảng đó.

Trong cùng cửa sổ 60 giây đang chậm, các mẫu cho thấy:

| Quan sát | Giá trị đại diện |
|---|---|
| Load average | 12,4 / 8,1 / 3,0 |
| `vmstat` sau báo cáo đầu | `r=1–3`, `b=8–12`, `us=8`, `sy=5`, `id=52`, `wa=35`, `st=0` |
| RAM | `available=4.8 GiB`; `si=0`, `so=0` trong các mẫu |
| `iostat` trên vda | `w_await=65 ms`, `aqu-sz=12.0`, `%util=98` |
| Baseline I/O trước đó | `w_await=2 ms`, `aqu-sz=0.2` |
| `pidstat -d` | PID của job xuất ghi khoảng 9.800 kB/s, lớn hơn rõ rệt các task khác |
| PSI I/O | `some avg10=68.00`, `full avg10=32.00` |
| Mạng | Lỗi/drop không tăng; retransmission không tăng so với baseline |
| cgroup API | Không thấy tăng bộ đếm throttling/OOM trong cửa sổ đo |

Một phép GET nhỏ tới API, qua kết nối HTTPS mới, trực tiếp, không redirect:

```text
http=200 dns=0.003 tcp=0.005 tls=0.012 first=2.700 total=2.705
```

Yêu cầu:

1. Chọn hướng điều tra ưu tiên và nêu ít nhất ba bằng chứng.
2. Giải thích vì sao load cao không đủ để đề nghị thêm vCPU.
3. Tính phần thời gian sau TLS đến byte đầu.
4. Đề xuất kiểm chứng ít rủi ro, không giết tiến trình tùy tiện.

### 9.2. Tự đối chiếu

**Bước 1: Không quy load cho CPU.** CPU vẫn có nhiều thời gian idle, `r` không cho thấy hàng chờ CPU kéo dài, trong khi nhiều task bị chặn. Chưa có cơ sở ưu tiên tăng vCPU.

**Bước 2: RAM chưa phải nghi phạm chính.** RAM khả dụng còn đáng kể, không thấy swap vào/ra trong cửa sổ chậm. Đây không phải chứng minh mọi hành vi bộ nhớ đều bình thường, nhưng hướng RAM ít được dữ liệu hiện tại ủng hộ hơn hướng I/O.

**Bước 3: Ưu tiên tranh chấp lưu trữ.** Độ trễ ghi tăng từ 2 lên 65 ms, hàng đợi tăng và PSI I/O cao cùng lúc API chậm. Job xuất dữ liệu ghi mạnh lên filesystem dùng chung. `%util=98` chỉ là bằng chứng hỗ trợ, không phải lý do duy nhất.

**Bước 4: Tách thời gian kết nối.**

```text
TCP sau DNS:             0.005 - 0.003 = 0.002 s = 2 ms
TLS sau TCP:             0.012 - 0.005 = 0.007 s = 7 ms
Sau TLS đến byte đầu:    2.700 - 0.012 = 2.688 s
Sau byte đầu đến xong:   2.705 - 2.700 = 0.005 s = 5 ms
```

Trong phép đo này, phần lớn thời gian ở sau bắt tay, trước byte đầu. Nó phù hợp với việc backend đang chờ xử lý hoặc I/O, không ủng hộ DNS/TCP/TLS là phần chi phối. Một yêu cầu riêng lẻ không thay thế phân bố p95 của toàn bộ traffic.

**Bước 5: Phát biểu giả thuyết vừa đủ.**

> Job xuất dữ liệu chạy đồng thời có khả năng tạo tranh chấp I/O với API. Chưa đủ bằng chứng kết luận thiết bị vật lý hỏng.

Tương quan theo thời gian chưa khẳng định quan hệ nhân quả. Cần kiểm chứng bằng một thay đổi có kiểm soát.

### 9.3. Kiểm chứng và hành động

Trên môi trường thử nghiệm hoặc trong cửa sổ thay đổi đã được duyệt:

1. Giữ lượng yêu cầu API xấp xỉ 40 yêu cầu/giây, cùng tập dữ liệu.
2. Cho job xuất hoàn tất, hoặc yêu cầu chủ job tạm dừng bằng cơ chế an toàn được ứng dụng hỗ trợ.
3. Không đổi đồng thời CPU, RAM, cấu hình mạng và số worker.
4. Đo lại p95, throughput, tỷ lệ lỗi, `iostat`, `pidstat` và PSI bằng cùng phương pháp.

Giả sử bộ số liệu giả lập sau thay đổi là: p95 190 ms, `w_await=3 ms`, `aqu-sz=0.3`, PSI I/O giảm rõ và throughput API vẫn xấp xỉ 40 yêu cầu/giây. Kết quả này củng cố giả thuyết tranh chấp I/O.

Giải pháp lâu dài có thể là đổi lịch xuất dữ liệu, giảm mức song song của job hoặc tách đường lưu trữ sau khi đánh giá chi phí. Cần kiểm tra cả thời gian hoàn thành job để tránh cải thiện API bằng cách làm tác vụ nền trễ không chấp nhận được.

Nếu độ trễ API không giảm, quay lại giả thuyết: kiểm tra truy vấn chậm, khóa, hàng đợi worker hoặc dịch vụ phụ thuộc; không tiếp tục “tối ưu ổ đĩa” chỉ vì đã chọn hướng đó trước.

## 10. Chọn biện pháp theo bằng chứng

| Hướng đã được dữ liệu ủng hộ | Biện pháp cần cân nhắc và phê duyệt | Cách kiểm chứng |
|---|---|---|
| Thiếu CPU thực sự | Giảm concurrency, tối ưu đoạn tính toán, bổ sung năng lực | Độ trễ và hàng chờ giảm, throughput không mất |
| Một luồng nóng | Tìm điểm tuần tự, kiểm tra thiết kế song song | Luồng nóng giảm thời gian, công việc hoàn tất nhanh hơn |
| Áp lực RAM | Giới hạn bộ đệm/worker, điều tra tăng bộ nhớ, cấp thêm RAM | Áp lực và swap churn giảm, không tăng lỗi |
| Tranh chấp I/O | Đổi lịch, giới hạn job nền, tách lưu trữ | Độ trễ thiết bị và ứng dụng cùng cải thiện |
| Chậm DNS/kết nối | Kiểm tra resolver, đường đi hoặc đầu phụ thuộc đúng phạm vi | Các mốc kết nối giảm ở nhiều lần đo |
| Quota dịch vụ quá chặt | Đối chiếu nhu cầu rồi sửa giới hạn được duyệt | Bộ đếm throttling/OOM ngừng tăng, host vẫn ổn |
| Không thấy tài nguyên toàn máy nghẽn | Điều tra khóa, pool kết nối, truy vấn và upstream | Trace/log khoanh vùng được phần thời gian chờ |

Tăng số worker không phải phương án mặc định. Nếu tài nguyên chung đã bị tranh chấp, nhiều worker hơn có thể chỉ tạo thêm hàng đợi.

Restart có thể là biện pháp phục hồi theo quy trình, nhưng không tự chứng minh đã sửa nguyên nhân. Trước restart, lưu bằng chứng cần thiết; sau restart, theo dõi đủ lâu để phát hiện tái diễn.

## 11. Checklist kết thúc điều tra

Một biên bản ngắn nên trả lời được:

- **Ảnh hưởng:** ứng dụng nào, người dùng nào, bắt đầu lúc nào, múi giờ nào?
- **Mức độ:** p95, throughput, tỷ lệ lỗi so với baseline.
- **Bằng chứng:** ít nhất hai nguồn đo phù hợp trong cùng cửa sổ.
- **Khoanh vùng:** CPU, RAM, I/O, mạng hay giới hạn dịch vụ?
- **Độ chắc chắn:** điều gì đã đo, điều gì mới là giả thuyết?
- **Thay đổi:** ai duyệt, đã đổi đúng một yếu tố nào, có cách hoàn tác gì?
- **Kết quả:** cùng tải và cùng phép đo trước/sau có cải thiện không?
- **Còn thiếu:** quyền truy cập, lịch sử số liệu hoặc dữ liệu phía phụ thuộc nào?

Mẫu kết luận:

> Trong 09:00–09:10, API tăng p95 từ 180 lên 2.800 ms ở cùng mức tải. CPU và RAM không thể hiện áp lực chính; độ trễ ghi, hàng đợi và PSI I/O cùng tăng khi job xuất chạy. Khi job kết thúc trong phép kiểm chứng được duyệt, p95 về 190 ms. Ưu tiên tách lịch job; chưa có bằng chứng ổ đĩa hỏng.

## 12. Bài tập ngắn

1. Máy 8 CPU logic có CPU tổng khoảng 12%, nhưng một luồng gần kín một CPU. Vì sao không thể kết luận “ứng dụng còn dư gần 90% khả năng tính toán”?
2. `free` còn ít bộ nhớ `free`, nhưng `available` cao, `si/so=0` và độ trễ ổn định. Có cần xóa cache không? Dẫn bằng chứng.
3. Host còn nhiều RAM nhưng `memory.events` của dịch vụ tăng `oom_kill`. Bạn kiểm tra thêm phạm vi giới hạn nào trước khi đề nghị tăng RAM toàn máy?
4. DNS, TCP và TLS đều nhanh nhưng byte đầu đến rất muộn. Nêu hai hướng kiểm tra phía ứng dụng mà không kết luận ngay “mạng chậm”.
5. Một lần lấy mẫu cho `%util=100` trên NVMe. Cần thêm những số liệu nào trước khi khẳng định thiết bị đã hết năng lực?

**Điểm cốt lõi:** bắt đầu từ triệu chứng của người dùng, đo theo thời gian, tìm công việc đang chờ tài nguyên nào, rồi kiểm chứng giả thuyết bằng thay đổi ít rủi ro. Không chữa “máy chậm” bằng một lệnh ngẫu nhiên.
