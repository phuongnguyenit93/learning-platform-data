# Phân tích RAM, swap, page fault và áp lực tài nguyên

## Mục tiêu và phạm vi

Trong chương **Hiệu năng** của module **OPERATING_SYSTEM_LINUX**, bài này hướng dẫn chẩn đoán bộ nhớ trên máy trạm và máy chủ Ubuntu. Mục tiêu là tìm nguyên nhân ứng dụng chậm, không phải làm cho cột “RAM trống” lớn lên.

Sau bài học, bạn có thể:

- Phân biệt RAM trống, bộ nhớ có thể cấp thêm, bộ nhớ tiến trình và bộ nhớ đệm.
- Tách lượng swap đang dùng khỏi tốc độ trao đổi trang.
- Đọc minor fault, major fault và số đếm tích lũy theo đúng đơn vị.
- Dùng PSI để kiểm tra tài nguyên đang làm công việc bị đình trệ đến mức nào.
- Ghép bằng chứng toàn máy, tiến trình và cgroup trước khi chọn biện pháp xử lý.

Các lệnh bên dưới dành cho Linux đang chạy, trong terminal Bash. Chúng chỉ đọc thông tin, không đổi cấu hình, không tạo tải ép bộ nhớ và không chủ động gây OOM. Dữ liệu ở ví dụ là **giả lập để học**, không phải kết quả đo trên máy của bạn.

## 1. Mô hình cần nắm trước khi đọc số liệu

Ứng dụng dùng **địa chỉ ảo**; bảng trang ánh xạ chúng tới RAM khi cần. Vì vậy, vùng địa chỉ đã đặt trước không đồng nghĩa với RAM đang chiếm dụng.

Các nhóm bộ nhớ quan trọng:

- **Anonymous memory**: thường phục vụ heap và stack.
- **File-backed memory/page cache**: dữ liệu gắn với tệp, được giữ trong RAM để giảm đọc lại.
- **Kernel memory**: cấu trúc và bộ đệm của nhân hệ điều hành.

Khi cần RAM, kernel có thể thu hồi trang sạch có bản gốc trên thiết bị lưu trữ. Trang bẩn cần được ghi lại; dữ liệu anonymous có thể cần swap để giữ nội dung. Việc thu hồi gọi là **reclaim**. Kernel có thể reclaim nền bằng `kswapd`; khi tiến trình phải trực tiếp tham gia reclaim, yêu cầu cấp phát có thể bị chờ.

**Working set** là tập trang workload cần dùng trong giai đoạn đang xét. Cache lớn thường có ích; cần đo thời gian chờ do reclaim, không chỉ dung lượng. [Tài liệu khái niệm quản lý bộ nhớ của Linux](https://docs.kernel.org/admin-guide/mm/concepts.html)

## 2. Đọc RAM: ưu tiên available, không chỉ nhìn free

### 2.1. Bắt đầu bằng free

```bash
date --iso-8601=seconds
uname -r
free -h
free -m
```

- `free`: RAM hiện chưa được sử dụng.
- `available`: ước lượng RAM có thể cấp cho ứng dụng mới mà không cần swapping.
- `buff/cache`: bộ đệm, page cache và phần slab có thể thu hồi.
- `shared`: phần lớn liên quan tmpfs; không phải một khoản độc lập để cộng thêm vào tổng.
- `-h` dễ đọc; `-m` dùng MiB để tiện so sánh.

Trên các phiên bản procps-ng dùng cách tính mới, `used = total - available`. Công thức hiển thị có thể khác ở phiên bản cũ; khi đối chiếu nhiều máy, kiểm tra `free --version` và `man free` tại chỗ.

`available` vẫn là ước lượng, không phải cam kết mọi cấp phát đều thành công. Đừng lấy toàn bộ cache cộng vào `free` rồi coi đó là phần chắc chắn có thể sử dụng. [Hướng dẫn free của procps-ng](https://manpages.debian.org/bookworm/procps/free.1.en.html)

### 2.2. Xem thành phần trong /proc/meminfo

```bash
grep -E '^(MemTotal|MemFree|MemAvailable|Buffers|Cached|AnonPages|Shmem|SReclaimable|SUnreclaim|Dirty|Writeback|SwapTotal|SwapFree):' /proc/meminfo
```

| Trường | Câu hỏi chẩn đoán |
| --- | --- |
| `MemTotal` | Kernel có bao nhiêu RAM khả dụng? |
| `MemAvailable` | Còn bao nhiêu dư địa ước tính để cấp thêm? |
| `AnonPages` | Bộ nhớ anonymous có đang tăng? |
| `Cached`, `Shmem` | Cache tệp hay tmpfs/shared memory đang chiếm đáng kể? |
| `SReclaimable`, `SUnreclaim` | Slab có thể thu hồi hay phần không thể thu hồi đang tăng? |
| `Dirty`, `Writeback` | Có nhiều dữ liệu chờ hoặc đang ghi xuống thiết bị? |
| `SwapTotal`, `SwapFree` | Swap đã cấu hình và phần còn trống là bao nhiêu? |

Các trường có thể chồng lấp, không được cộng mọi dòng thành một tổng. Trong `/proc/meminfo`, nhãn `kB` được dùng theo đơn vị 1024 byte. [Tài liệu /proc của Linux](https://docs.kernel.org/filesystems/proc.html#meminfo)

**Cách dùng thực tế:** ghi lại thành phần trước, trong và sau lúc chậm. Một ảnh chụp cho biết trạng thái; chuỗi ảnh chụp mới cho biết xu hướng. Nếu tổng RAM dùng tăng, xác định nhóm nào tăng trước khi truy tìm tiến trình.

## 3. Swap: dung lượng đang dùng khác với hoạt động hiện tại

Xem các vùng swap đã bật:

```bash
swapon --show --bytes
cat /proc/swaps
```

`swapon --show` là thao tác hiển thị, không bật thêm swap. Swap có thể là tệp hoặc thiết bị. [Hướng dẫn swapon của util-linux](https://man7.org/linux/man-pages/man8/swapon.8.html)

Cần phân biệt:

| Đại lượng | Ý nghĩa vận hành |
| --- | --- |
| Swap used | Dung lượng swap đang bị chiếm tại thời điểm quan sát |
| Swap-in | Đưa dữ liệu từ swap trở lại RAM |
| Swap-out | Đưa dữ liệu từ RAM ra swap |
| Thrashing | Quá nhiều thời gian dành cho luân chuyển/thu hồi trang thay vì xử lý công việc |

Swap used khác 0 không đủ để kết luận máy đang thiếu RAM. Những trang ít dùng có thể vẫn ở swap sau khi đợt áp lực trước đã qua. Ngược lại, swap chưa đầy cũng không chứng minh máy chạy tốt.

Khi swap nằm trên thiết bị nén trong RAM, không được coi dung lượng swap danh nghĩa là lượng RAM vật lý bổ sung. Khi so sánh hiệu năng, cần biết backend swap thực tế, không chỉ kích thước.

### Đo theo khoảng thời gian bằng vmstat

```bash
vmstat -w -S K 1 11
```

Đọc **10 dòng sau dòng số liệu đầu tiên**:

| Cột | Cách đọc với lệnh trên |
| --- | --- |
| `swpd` | Lượng swap đang dùng, KiB |
| `si`, `so` | Tốc độ swap-in/swap-out, KiB/s |
| `b` | Số tiến trình bị chặn chờ I/O |
| `bi`, `bo` | Tốc độ dữ liệu vào/ra thiết bị khối, KiB/s |
| `us`, `sy`, `id`, `wa` | Tỷ lệ thời gian CPU ở user, kernel, idle, I/O wait |

Dòng đầu có các tốc độ trung bình từ lúc boot; các dòng tiếp theo phản ánh khoảng lấy mẫu một giây. Riêng số lượng tiến trình và dung lượng bộ nhớ vẫn là trạng thái tức thời. `-S K` cố định đơn vị bộ nhớ và swap về KiB.

`bi/bo` bao gồm I/O khác, không riêng swap; `wa` cao cũng chưa xác định được thiết bị hay tiến trình gây chậm. [Hướng dẫn vmstat của procps-ng](https://man7.org/linux/man-pages/man8/vmstat.8.html)

## 4. Page fault: sự kiện cần phân loại, không phải luôn là lỗi

Page fault xảy ra khi truy cập bộ nhớ cần kernel xử lý ánh xạ hoặc nội dung trang. Trong cơ chế cấp phát theo nhu cầu, nhiều fault là hoạt động bình thường.

- **Minor fault**: xử lý không cần I/O để nạp trang. Có thể gặp khi chạm trang anonymous lần đầu hoặc xử lý copy-on-write.
- **Major fault**: xử lý cần I/O để có trang cần truy cập.

Major fault không đồng nghĩa với swap-in: trang thuộc tệp chưa có sẵn cũng có thể cần đọc. Minor fault vẫn tốn CPU, nhưng số lượng cao một mình không chứng minh thiếu RAM. Đặc biệt, lúc khởi động ứng dụng không nên so trực tiếp với giai đoạn chạy ổn định.

Các bộ đếm `ru_minflt` và `ru_majflt` của Linux phân biệt theo việc có cần I/O; chúng đếm sự kiện, không phải byte hay thời gian chờ. [Giao diện getrusage của Linux](https://man7.org/linux/man-pages/man2/getrusage.2.html)

### 4.1. Phân biệt counter, gauge và rate

| Loại | Ví dụ | Cách phân tích |
| --- | --- | --- |
| Gauge, giá trị tức thời | MemAvailable, RSS, swap used | So mức và xu hướng |
| Counter, số đếm tích lũy | pgfault, pgmajfault, pswpin, pswpout | Lấy chênh lệch giữa hai lần đọc |
| Rate, tốc độ | majflt/s, si, so | Đọc theo khoảng lấy mẫu và đơn vị |

```text
tốc độ = (counter_sau - counter_trước) / số_giây_thực_tế
```

Không lấy counter hàng triệu rồi gọi đó là “hàng triệu fault mỗi giây”. Nếu máy reboot hoặc tiến trình khởi động lại giữa hai mẫu, không nối các counter qua lần reset.

Xem các counter toàn máy:

```bash
getconf PAGESIZE
grep -E '^(pgfault|pgmajfault|pswpin|pswpout|pgscan_direct.*|pgsteal_direct.*|allocstall.*|workingset_refault.*) ' /proc/vmstat
```

`pgfault` là tổng fault, không riêng minor. `pswpin/pswpout` đếm trang; muốn chuyển thành byte phải biết kích thước trang. Các họ `pgscan_direct`, `pgsteal_direct`, `allocstall` giúp xem hoạt động reclaim trực tiếp; tên và mức chi tiết phụ thuộc kernel. Không cộng một counter tổng với các counter con của chính nó. [Giao diện /proc/vmstat](https://man7.org/linux/man-pages/man5/proc_vmstat.5.html)

Nếu các trường tăng, hãy ghép với độ trễ và PSI. Hoạt động reclaim không tự cho biết người dùng chịu ảnh hưởng bao nhiêu.

### 4.2. Tìm tiến trình có liên quan

`pidstat` thuộc gói `sysstat`. Nếu công cụ chưa có, có thể bắt đầu bằng `ps` và `/proc` ở phần tiếp theo; không cần cài thêm giữa một sự cố chỉ để có đúng màn hình minh họa.

```bash
pidstat -r -p ALL 1 10
```

Đối với từng tiến trình, chú ý:

- `minflt/s`, `majflt/s`: tốc độ fault, không phải counter từ lúc tiến trình chạy.
- `RSS`: bộ nhớ resident không nằm trên swap, đơn vị KiB.
- `VSZ`: kích thước bộ nhớ ảo, đơn vị KiB.

Sau khi chọn đúng PID, thu hẹp để giảm nhiễu:

```bash
# Thay 2468 bằng PID thực tế của tiến trình cần xem.
pidstat -r -p 2468 1 10
```

Đọc cả dòng theo khoảng thời gian và dòng trung bình cuối báo cáo. Một đỉnh ngắn có thể bị che khi chỉ nhìn trung bình. [Hướng dẫn pidstat của sysstat](https://man7.org/linux/man-pages/man1/pidstat.1.html)

## 5. RSS, PSS và giới hạn của việc cộng bộ nhớ tiến trình

Liệt kê các tiến trình có RSS lớn:

```bash
ps -eo pid,ppid,comm,rss,vsz,%mem --sort=-rss | head -n 16
```

`rss` và `vsz` của `ps` dùng KiB. Dùng `comm` thay vì toàn bộ đối số để hạn chế lộ bí mật có thể xuất hiện trên dòng lệnh. RSS chỉ giúp chọn đối tượng điều tra; không phải toàn bộ bộ nhớ mà hệ điều hành phải cấp cho tiến trình, và tổng RSS của mọi tiến trình không phải tổng RAM sử dụng. [Hướng dẫn ps của procps-ng](https://man7.org/linux/man-pages/man1/ps.1.html)

Các tiến trình có thể cùng ánh xạ một trang. **PSS** chia phần trang dùng chung theo tỷ lệ cho những tiến trình cùng dùng, hữu ích hơn RSS khi ước lượng phần đóng góp của một nhóm.

```bash
# Chỉ đọc PID bạn có quyền kiểm tra.
pid=2468
grep -E '^(Rss|Pss|Private_Clean|Private_Dirty|Swap|SwapPss):' "/proc/$pid/smaps_rollup"
```

`smaps_rollup` tổng hợp các mapping của tiến trình. `Private_Dirty` cho thấy phần trang bẩn riêng; `Swap` phản ánh phần bị đưa ra swap trong thông tin mapping. Tệp có thể bị giới hạn quyền hoặc không có trên một số cấu hình kernel.

Đọc smaps có chi phí cao hơn bộ đếm đơn giản; chỉ lấy mẫu những PID nghi vấn, không quét liên tục mọi tiến trình với tần suất cao. [Giao diện smaps và smaps_rollup của Linux](https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html)

**Cách suy luận:** nếu RSS/PSS tăng theo tải rồi ổn định, đó chưa chắc là rò rỉ. Muốn nghi ngờ leak, cần chuỗi đo qua nhiều chu kỳ tải tương đương, sau thời gian thu gom bộ nhớ bình thường của ứng dụng. Khi cần phân biệt heap sống với bộ nhớ allocator giữ lại, phải dùng công cụ của runtime, không suy từ RSS đơn độc.

## 6. PSI: tài nguyên làm công việc bị chờ đến mức nào?

```bash
cat /proc/pressure/memory
cat /proc/pressure/io
cat /proc/pressure/cpu
```

PSI, **Pressure Stall Information**, đo phần thời gian công việc bị đình trệ vì tài nguyên:

- `some`: có ít nhất một tác vụ bị chờ tài nguyên đó.
- `full`: tất cả tác vụ không nhàn rỗi cùng bị chờ tài nguyên đó.
- `avg10`, `avg60`, `avg300`: xu hướng phần trăm trên các cửa sổ 10, 60, 300 giây.
- `total`: thời gian stall tích lũy, đơn vị microsecond.

Với hai lần đọc cùng một loại `total`:

```text
stall_% = 100 × Δtotal_microsecond / Δthời_gian_microsecond
```

Không cộng `some` với `full`: thời gian full nằm trong some. Không cộng PSI CPU, memory, I/O để tính “tổng phần trăm chậm”. CPU `full` ở cấp toàn hệ thống không có ý nghĩa như memory/io `full`.

Nếu tệp không tồn tại, kiểm tra hỗ trợ PSI và cấu hình kernel; không diễn giải việc thiếu tệp thành áp lực bằng 0. [Tài liệu PSI chính thức của Linux](https://docs.kernel.org/accounting/psi.html)

PSI không thay thế số đo độ trễ ứng dụng. Một workload batch có thể chấp nhận mức chờ mà dịch vụ tương tác không chấp nhận được. Hãy đặt cảnh báo theo baseline, thời gian kéo dài và mục tiêu dịch vụ, thay vì dùng một ngưỡng phần trăm chung cho mọi máy.

## 7. Đừng bỏ sót giới hạn cgroup

RAM toàn máy còn nhiều nhưng một dịch vụ/container vẫn có thể thiếu bộ nhớ trong hạn mức của nó. Với cgroup v2, đọc trong đúng cgroup:

| Tệp | Ý nghĩa chính |
| --- | --- |
| `memory.current` | Lượng bộ nhớ đang được tính cho nhóm |
| `memory.high` | Vượt mức này có thể bị throttling và reclaim mạnh |
| `memory.max` | Hạn mức cứng; không thu hồi được có thể gây OOM trong nhóm |
| `memory.swap.current`, `memory.swap.max` | Sử dụng và giới hạn swap của nhóm |
| `memory.events` | Counter sự kiện như high, max, oom, oom_kill |
| `memory.pressure` | PSI của nhóm |

`memory.high` tự nó không kích hoạt OOM killer. Sự kiện `high` tăng không đồng nghĩa có tiến trình bị giết. `oom_kill` tăng cần được đối chiếu với log; `memory.events` thường bao gồm cây con. Kiểm tra cả hạn mức ở nhóm cha. [Tài liệu cgroup v2 của Linux](https://docs.kernel.org/admin-guide/cgroup-v2.html)

Trong phiên quản trị trên host Ubuntu dùng systemd, dùng `systemctl show` để đọc thuộc tính `ControlGroup` của dịch vụ. [Hướng dẫn systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html), [thuộc tính ControlGroup của systemd](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.systemd1.html)

```bash
# Thay bằng unit thực tế, không chạy nguyên tên minh họa.
unit=your-service.service
systemctl show "$unit" -p ControlGroup
```

Lấy giá trị đường dẫn cgroup đã trả về, ghép dưới điểm mount cgroup v2 đã xác minh. Ví dụ về **cú pháp đọc**, với biến `cg` là đường dẫn cgroup thực tế:

```bash
# Chỉ đặt cg sau khi đã xác minh đường dẫn.
cat "$cg/memory.current" "$cg/memory.high" "$cg/memory.max"
cat "$cg/memory.events"
cat "$cg/memory.pressure"
```

Đọc lặp lại `memory.events` để biết sự kiện mới, không kết luận từ counter cũ. Nếu đang ở container/cgroup namespace hoặc dùng cgroup v1, không áp dụng máy móc đường dẫn và tên tệp v2. Bắt đầu điều tra từ host hoặc quyền quan sát phù hợp.

## 8. Quy trình điều tra có điểm dừng

### Bước 1: Gắn số liệu với triệu chứng

Ghi mốc thời gian, độ trễ p95/p99 hoặc thời gian hoàn thành job, thông lượng, số worker và thay đổi gần nhất. So các giai đoạn có tải tương đương. Nếu chưa có ảnh hưởng ứng dụng, tránh gọi mọi phần RAM sử dụng cao là sự cố.

### Bước 2: Quan sát toàn máy trong cùng cửa sổ

Thu `free`, `vmstat`, PSI và hai mẫu counter. Khi cần đồng thời, dùng các terminal riêng; chạy nối tiếp các công cụ lấy mẫu dài có thể khiến chúng đo các giai đoạn khác nhau.

### Bước 3: Thu hẹp về tiến trình hoặc cgroup

Chọn bằng RSS, theo dõi bằng pidstat, xác nhận bằng PSS và hạn mức. Nếu RAM tăng nhưng các tiến trình không giải thích được, quay lại thành phần kernel/slab/tmpfs thay vì tiếp tục cộng RSS.

### Bước 4: Kiểm tra giả thuyết cạnh tranh

| Bằng chứng cùng lúc | Giả thuyết nên kiểm tra trước |
| --- | --- |
| available thấp, swap hai chiều, memory PSI tăng, ứng dụng chậm | Working set đang cạnh tranh vượt khả năng đáp ứng |
| RAM toàn máy còn dư, events high tăng trong một nhóm | Hạn mức cgroup gây reclaim/throttling cục bộ |
| Major fault tăng khi bắt đầu đọc dữ liệu, sau đó giảm | Nạp trang lạnh; chưa đủ để kết luận thrashing |
| I/O PSI tăng nhưng memory PSI ít thay đổi | Điều tra đường lưu trữ hoặc workload I/O |
| RSS/PSS tăng kéo dài ở cùng mức tải | Điều tra giữ bộ nhớ, cache ứng dụng hoặc leak |

Đây là bảng định hướng kiểm tra, không phải quy tắc kết luận tự động. Đặc biệt, “major fault cao” không xác định được nguồn I/O.

### Bước 5: Thay đổi nhỏ, đo lại và dừng đúng lúc

Ưu tiên giảm concurrency/batch hoặc giới hạn cache ứng dụng khi có bằng chứng liên quan. Chỉ thay đổi trong phạm vi được phép. Giữ lại cấu hình cũ để có thể hoàn tác.

Sau thay đổi, đo lại ở mức tải tương đương: độ trễ, thông lượng, available, swap rate, PSI và counter cgroup. Nếu không cải thiện, xem lại giả thuyết thay vì tiếp tục đổi thêm nhiều tham số.

## 9. Ví dụ xuyên suốt: tăng worker làm dịch vụ chậm

### 9.1. Dữ kiện và câu hỏi

Một máy ảo Ubuntu LTS phục vụ API và job nhập dữ liệu:

- RAM khả dụng cho kernel: 8 GiB; swap trên đĩa: 2 GiB.
- Kích thước trang đo bằng `getconf PAGESIZE`: 4096 byte.
- Job vừa tăng từ 4 lên 12 worker.
- Với cùng tải API, p95 tăng từ 220 ms lên 2400 ms.
- Không có thay đổi triển khai khác trong cửa sổ đang xét.

Hai mẫu sau cách nhau **đúng 10 giây**, cùng một lần boot. Mẫu bộ nhớ lấy từ `/proc/meminfo`; counter lấy từ `/proc/vmstat` và `/proc/pressure/memory`, không nhầm với cột tốc độ của lệnh vmstat:

| Chỉ số | t0 | t1 | Đơn vị |
| --- | ---: | ---: | --- |
| MemTotal | 8388608 | 8388608 | KiB |
| MemAvailable | 524288 | 458752 | KiB |
| SwapTotal | 2097152 | 2097152 | KiB |
| SwapFree | 1572864 | 1441792 | KiB |
| pswpin | 100000 | 120480 | trang tích lũy |
| pswpout | 80000 | 112768 | trang tích lũy |
| pgmajfault | 4000 | 4600 | sự kiện tích lũy |
| memory some total | 100000000 | 104000000 | microsecond tích lũy |
| memory full total | 10000000 | 11000000 | microsecond tích lũy |

Cùng cửa sổ đó:

- pidstat cho thấy nhóm worker đóng góp phần lớn major fault; PSS tổng của nhóm tăng từ khoảng 3 GiB trước thay đổi lên khoảng 6 GiB.
- Hạn mức cgroup của job là `max` ở cả nhóm và các tổ tiên đã kiểm tra; các counter OOM không tăng.
- Ứng dụng vẫn trả lời, chưa có bằng chứng bị OOM kill.

Hãy tính tốc độ swap-in/out, major fault/s và tỷ lệ stall của cửa sổ. Sau đó đề xuất một thay đổi đầu tiên có thể hoàn tác. Không dùng phần lời giải dưới đây trước khi tự tính.

### 9.2. Tự đối chiếu phép tính

**Dư địa RAM:**

```text
MemAvailable(t0) = 524288 / 1024 = 512 MiB
MemAvailable(t1) = 458752 / 1024 = 448 MiB

SwapUsed(t0) = 2097152 - 1572864 = 524288 KiB = 512 MiB
SwapUsed(t1) = 2097152 - 1441792 = 655360 KiB = 640 MiB
```

**Trao đổi trang:**

```text
Δpswpin  = 120480 - 100000 = 20480 trang
Δpswpout = 112768 - 80000  = 32768 trang

swap-in  = 20480 × 4096 / 10 / 1048576 = 8 MiB/s
swap-out = 32768 × 4096 / 10 / 1048576 = 12.8 MiB/s

major fault rate = (4600 - 4000) / 10 = 60 sự kiện/s
```

Mức swap used tăng 128 MiB **không** dùng thay cho tổng hoạt động swap. Cửa sổ này có cả dữ liệu vào và ra. Cũng không lấy 60 major fault/s nhân kích thước trang để gọi đó là tốc độ swap-in: fault và swap là hai phép đếm khác nhau.

**Thời gian stall:**

```text
Δthời gian = 10 × 1000000 = 10000000 microsecond

some = 100 × (104000000 - 100000000) / 10000000 = 40%
full = 100 × (11000000 - 10000000) / 10000000   = 10%
```

Đây là tỷ lệ tự tính cho cửa sổ 10 giây, không khẳng định các trường `avg10` phải đúng bằng hai số đó. Full đã nằm trong some, nên không kết luận tổng stall là 50%.

### 9.3. Kết luận có giới hạn và hành động

**Suy luận từ dữ kiện giả lập:** tăng worker là nghi vấn mạnh. Dư địa RAM thấp, hoạt động swap hai chiều, memory stall và độ trễ đều xuất hiện cùng lúc; dấu hiệu phù hợp với áp lực working set. Chưa đủ dữ kiện gọi đó là memory leak, lỗi RAM vật lý hoặc khẳng định chỉ cần nâng tốc độ đĩa.

Thay đổi đầu tiên hợp lý là đưa số worker về 4 theo cơ chế cấu hình được phép, hoặc giảm theo từng nấc nếu cần giữ thông lượng. Không dừng tiến trình tùy tiện khi job có nguy cơ mất dữ liệu.

Giả sử lần đo lại ở cùng tải API và dữ liệu nhập tương đương cho thấy:

| Đại lượng | Trước giảm worker | Sau giảm worker |
| --- | ---: | ---: |
| API p95 | 2400 ms | 240 ms |
| MemAvailable | 448–512 MiB | khoảng 1.6 GiB |
| Swap-in/out | 8 / 12.8 MiB/s | gần 0 trong cửa sổ ổn định |
| memory some/full, tính từ total | 40% / 10% | 1% / 0% |
| Swap used | 640 MiB ở cuối mẫu | vẫn khoảng 640 MiB |

Kết quả giả lập này ủng hộ việc concurrency quá cao gây áp lực, dù swap used chưa giảm. Để chọn cấu hình lâu dài, còn phải đo thông lượng nhập dữ liệu và mục tiêu hoàn thành job. Nếu 4 worker quá chậm, thử mức trung gian trong thử nghiệm kiểm soát hoặc đánh giá thêm RAM sau khi xác định nhu cầu.

## 10. Những “cách chữa” không nên dùng thay chẩn đoán

- **Xóa cache định kỳ:** có thể làm tăng I/O và CPU để nạp lại dữ liệu.
- **Đặt swappiness theo một con số truyền miệng:** tham số này biểu diễn tương quan chi phí reclaim giữa swap và phân trang tệp, không phải phần trăm RAM làm ngưỡng bắt đầu swap. Tài liệu kernel hiện mô tả miền 0–200; giá trị 0 không đồng nghĩa vô hiệu hóa swap.
- **Đổi nhiều sysctl cùng lúc:** khó biết yếu tố nào ảnh hưởng kết quả.

Đọc cấu hình hiện tại là đủ cho bước đầu:

```bash
sysctl vm.swappiness
```

Chỉ thử tuning khi đã có baseline, mục tiêu đo và đường hoàn tác; đối chiếu tài liệu đúng phiên bản kernel đang chạy. [Tài liệu sysctl bộ nhớ của Linux](https://docs.kernel.org/admin-guide/sysctl/vm.html)

Ngoài ra, tránh `swapoff` để “làm sạch swap” khi máy đang thiếu dư địa: dữ liệu phải được đưa về RAM và thao tác có thể không hoàn thành do thiếu bộ nhớ. [Hướng dẫn swapoff](https://man7.org/linux/man-pages/man8/swapon.8.html)

Không tăng swap rồi coi đó là bằng chứng đã đáp ứng yêu cầu độ trễ. Swap có thể giúp chịu được đỉnh tải, nhưng cần kiểm chứng lại tốc độ xử lý thực tế.

## 11. Checklist kết thúc điều tra

Trước khi viết kết luận, bảo đảm đã trả lời:

- [ ] Ứng dụng chậm ở thời điểm nào, với mức tải nào?
- [ ] Available thấp kéo dài hay chỉ free thấp do cache?
- [ ] Swap chỉ đang chiếm chỗ hay còn liên tục vào/ra?
- [ ] Fault là tốc độ hay counter, minor hay major?
- [ ] PSI toàn máy và trong cgroup có phù hợp với triệu chứng?
- [ ] RSS/PSS, tmpfs hoặc kernel memory giải thích được phần tăng?
- [ ] Hạn mức cgroup hoặc sự kiện OOM mới có liên quan?
- [ ] Thay đổi thử nghiệm đã cải thiện cả trải nghiệm lẫn thông lượng cần thiết?

**Điểm cốt lõi:** kết luận thiếu bộ nhớ cần chuỗi bằng chứng về dung lượng, hoạt động trang và ảnh hưởng tới công việc. Một cột RAM cao, một lượng swap khác 0 hoặc một bộ đếm fault lớn đều chưa đủ.
