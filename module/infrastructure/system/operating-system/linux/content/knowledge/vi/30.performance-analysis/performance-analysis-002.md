# Hiểu load average, CPU utilization, iowait và steal time

Trong chương **Hiệu năng** của module **OPERATING_SYSTEM_LINUX**, bài này giúp đọc đúng các chỉ số CPU trên Ubuntu để chẩn đoán máy trạm, máy chủ và máy ảo. Một máy có load average cao chưa chắc thiếu CPU; một máy có CPU utilization thấp vẫn có thể phản hồi rất chậm.

Mục tiêu là đi từ **số đo → giả thuyết → phép kiểm chứng**, không khởi động lại dịch vụ hay thay đổi cấu hình chỉ vì một con số vượt ngưỡng.

## 1. Bốn câu hỏi khác nhau

| Chỉ số | Câu hỏi chính | Đơn vị/phạm vi cần nhớ |
|---|---|---|
| Load average | Có bao nhiêu tác vụ đang chạy, sẵn sàng chạy hoặc chờ không ngắt được, sau khi làm mượt theo thời gian? | Số tác vụ, không phải phần trăm |
| CPU utilization | Quỹ thời gian CPU được hạch toán vào những trạng thái nào? | Phần trăm trong một khoảng lấy mẫu |
| Iowait | Bao nhiêu thời gian được hạch toán là CPU nhàn rỗi gắn với I/O đang chờ? | Phần trăm thời gian CPU, không phải mức sử dụng ổ đĩa |
| Steal time | Máy ảo bị mất bao nhiêu thời gian vCPU do không được hypervisor cho chạy? | Phần trăm thời gian vCPU |

**Tác vụ** ở đây có thể là một luồng. Một tiến trình nhiều luồng có thể tạo nhiều tác vụ có khả năng chạy đồng thời.

Để so sánh số đo, luôn ghi: máy nào, máy thật hay VM/container, số CPU logic, thời điểm và khoảng lấy mẫu. Không đặt load toàn máy cạnh CPU của riêng một container rồi coi đó là cùng phạm vi.

## 2. Load average: mức hiện diện của tác vụ, không phải CPU %

### 2.1. Đọc ba giá trị

Trên Ubuntu:

```bash
uptime
cat /proc/loadavg
```

Ví dụ giả lập:

```text
load average: 6.40, 3.20, 1.10
6.40 3.20 1.10 5/328 24108
```

Ba số đầu tương ứng với thang thời gian 1, 5 và 15 phút. Load Linux bao gồm tác vụ chạy/sẵn sàng chạy và tác vụ chờ không ngắt được. Nó không được chuẩn hóa theo số CPU. Vì vậy, `6.40` không có nghĩa là CPU đang dùng 640%. [Tài liệu procps-ng về uptime](https://man7.org/linux/man-pages/man1/uptime.1.html).

Trong `5/328`, `5` là số thực thể lập lịch hiện đang runnable, bao gồm đang chạy; `328` là tổng số thực thể lập lịch đang tồn tại. `24108` là PID được tạo gần nhất. Các trường này là ảnh chụp tức thời, không phải một phần của phép tính “6.40 chia 328”. [Linux man-pages: proc_loadavg(5)](https://man7.org/linux/man-pages/man5/proc_loadavg.5.html).

### 2.2. Trạng thái nào làm tăng load?

| Trạng thái thường thấy trong ps/top | Ý nghĩa | Quan hệ với load |
|---|---|---|
| `R` | Đang chạy hoặc sẵn sàng được chạy | Được tính |
| `D` | Ngủ chờ không ngắt được, thường liên quan I/O | Được tính trong mô hình load thông thường |
| `S` | Ngủ có thể bị ngắt, chẳng hạn chờ sự kiện | Không được tính chỉ vì tiến trình còn tồn tại |
| `Z` | Tiến trình đã kết thúc, chưa được thu dọn thông tin | Không phải tác vụ đang đòi CPU |

Không đồng nhất mọi `D` với “ổ đĩa vật lý hỏng”; cần xem tác vụ đang chờ gì. [Các mã trạng thái trong ps(1)](https://man7.org/linux/man-pages/man1/ps.1.html).

### 2.3. Đây là trung bình làm mượt theo hàm mũ

Kernel dùng trung bình suy giảm theo hàm mũ của số tác vụ runnable cộng số tác vụ chờ không ngắt được, không phải trung bình cộng của đúng 60 mẫu gần nhất. [Mã nguồn Linux: kernel/sched/loadavg.c](https://github.com/torvalds/linux/blob/master/kernel/sched/loadavg.c).

Mô hình gần đúng để hiểu:

```text
L_mới = α × L_cũ + (1 − α) × A
α ≈ exp(−Δt / τ)

A: số tác vụ được tính tại lần cập nhật
τ: 60, 300 hoặc 900 giây
```

Hệ quả thực hành:

- Load không lập tức bằng 0 khi công việc vừa kết thúc.
- `L1 > L5 > L15` gợi ý tải gần đây đang tăng.
- `L1 < L5 < L15` gợi ý tải đang hạ.
- Một ảnh chụp không cho biết chính xác lúc tải bắt đầu hay nguyên nhân.

Ví dụ tính theo mô hình: từ load 0, nếu duy trì 8 tác vụ được tính, sau 60 giây `L1 ≈ 8 × (1 − e^-1) ≈ 5.06`. Không thể kết luận chỉ có 5 tác vụ hoặc CPU chỉ bận 63%.

### 2.4. So với số CPU khi nào có ích?

Nếu tải chủ yếu là CPU-bound, không bị giới hạn CPU và các luồng có thể chạy trên mọi CPU, có thể dùng:

```text
Load chuẩn hóa tham khảo = L1 / số CPU logic khả dụng
```

Ví dụ tự tính: cùng load 4, máy 4 CPU logic và máy 16 CPU logic không có cùng mức cạnh tranh CPU. Nhưng tỷ số này **không phải CPU utilization**, không đo chính xác số tác vụ đang xếp hàng, và không có giá trị chẩn đoán CPU riêng lẻ khi nhiều tác vụ ở `D`.

CPU logic cũng không tương đương hoàn toàn với lõi vật lý về thông lượng. Không dùng “load dưới số CPU” làm lời bảo đảm dịch vụ đạt độ trễ yêu cầu.

## 3. CPU utilization: phải hỏi đang tính loại thời gian nào

### 3.1. Đọc bảng phân rã thay vì một con số tổng

Với bộ công cụ `sysstat` đã có sẵn:

```bash
LC_ALL=C mpstat -P ALL 1 5
```

Lệnh hiển thị năm khoảng lấy mẫu một giây, gồm dòng `all` và từng CPU. Không truyền khoảng lấy mẫu thì `mpstat` báo thống kê từ lúc khởi động, không phải “một giây vừa qua”. [Tài liệu sysstat: mpstat(1)](https://man7.org/linux/man-pages/man1/mpstat.1.html).

| Cột mpstat | Cách đọc |
|---|---|
| `%usr` | Thực thi mã ứng dụng ở user space |
| `%nice` | Thực thi mã user space của tác vụ có nice |
| `%sys` | Thực thi mã kernel, tách khỏi hai cột ngắt bên dưới |
| `%irq`, `%soft` | Xử lý ngắt phần cứng và ngắt mềm |
| `%iowait` | Thời gian idle được hạch toán gắn với I/O đang chờ |
| `%steal` | Thời gian vCPU bị giữ lại ở tầng ảo hóa |
| `%guest`, `%gnice` | Thực thi vCPU của guest, thường liên quan máy Linux đang chạy VM |
| `%idle` | Phần idle còn lại |

Với cách phân rã này, có thể gọi rõ:

```text
Tỷ lệ đang thực thi = 100 − %idle − %iowait − %steal
```

Tỷ lệ đó bao gồm các phần thực thi guest nếu có, không chỉ công việc của một ứng dụng. Sai số làm tròn có thể khiến tổng các cột lệch nhẹ 100%.

Một dashboard tính `100 − idle` có thể gộp cả iowait và steal vào nhãn “CPU used”. Phải đọc định nghĩa truy vấn trước khi so nó với một công cụ khác. Tên nhãn không đủ xác định công thức.

### 3.2. %CPU của tiến trình và %CPU toàn máy khác mẫu số

Trong `top`:

- Nhấn `1` để xem từng CPU.
- Nhấn `H` để xem từng luồng.
- Nhấn `I` để chuyển cách chuẩn hóa Irix/Solaris; kiểm tra trạng thái được thông báo.

Ở Irix mode, tiến trình dùng hết một CPU có thể hiện gần 100%; tiến trình nhiều luồng có thể vượt 100%. Trên máy 8 CPU logic, 400% của một tiến trình tương đương khoảng 4 CPU, hay 50% tổng quỹ CPU nếu cùng khoảng đo. Ở Solaris mode, số đó được chia cho số CPU. [Tài liệu procps-ng: top(1), mục %CPU](https://man7.org/linux/man-pages/man1/top.1.html).

Do đó, không so trực tiếp “top báo 400%” với “mpstat all báo 50%” rồi kết luận một công cụ sai.

Một luồng dùng hết một CPU trên máy 16 CPU có thể chỉ làm trung bình toàn máy tăng khoảng 6,25%. Nếu đó là luồng xử lý tuần tự quan trọng, dịch vụ vẫn bị nghẽn. Vì vậy cần xem từng CPU và từng luồng.

### 3.3. Nếu tự đọc /proc/stat

```bash
head -n 1 /proc/stat
getconf CLK_TCK
```

Dòng `cpu` gồm các bộ đếm tích lũy theo thứ tự:

```text
user nice system idle iowait irq softirq steal guest guest_nice
```

Đơn vị là `USER_HZ`; không mặc định mọi hệ thống đều có 100 đơn vị mỗi giây. Dùng hiệu hai lần đọc:

```text
ΔT = Δuser + Δnice + Δsystem + Δidle
   + Δiowait + Δirq + Δsoftirq + Δsteal

%trạng_thái = 100 × Δtrạng_thái / ΔT
```

Đây là quỹ thời gian cộng trên các CPU của dòng tổng, không phải chỉ thời gian đồng hồ của một CPU. [Linux man-pages: proc_stat(5)](https://man7.org/linux/man-pages/man5/proc_stat.5.html).

Trong dữ liệu thô Linux, `guest` đã nằm trong `user` và `guest_nice` đã nằm trong `nice`. Không cộng cả mười trường vào mẫu số; nếu cần tách phần user không chạy guest thì phải trừ guest tương ứng. Đây là khác biệt giữa bộ đếm thô và cách công cụ trình bày các cột đã xử lý. [Mã nguồn hạch toán CPU của Linux](https://github.com/torvalds/linux/blob/master/kernel/sched/cputime.c).

Không lấy hiệu qua một lần reboot. Nếu bộ đếm thay đổi bất thường, cần kiểm tra điều kiện đo thay vì cố ép thành một tỷ lệ hợp lệ.

## 4. Iowait: dấu hiệu cần điều tra, không phải “CPU đang làm I/O”

### 4.1. CPU có thể chạy việc khác khi tác vụ chờ I/O

Một tác vụ chờ đọc dữ liệu không đồng nghĩa CPU phải đứng yên chờ nó. CPU có thể chạy tác vụ khác. Iowait biểu diễn phần idle được hạch toán trong ngữ cảnh còn I/O đang chờ, không phải thời gian CPU thực thi lệnh truy cập đĩa.

Kernel lưu ý việc hạch toán iowait có giới hạn, đặc biệt trên nhiều CPU; tác vụ đang chờ không chạy trên CPU nào để quy chính xác thời gian chờ cho CPU đó. Bộ đếm iowait thậm chí có thể giảm trong một số điều kiện. [Tài liệu kernel về /proc/stat và giới hạn iowait](https://docs.kernel.org/filesystems/proc.html).

Vì vậy:

- Iowait cao không xác định được thiết bị hay tiến trình gây chờ.
- Iowait thấp không loại trừ I/O chậm: CPU có thể đang bận việc khác.
- Iowait không phải phần trăm băng thông đĩa đã dùng.
- Không có quan hệ “load bằng số tác vụ D” hay “D tăng bao nhiêu thì iowait tăng bấy nhiêu”.

### 4.2. Kiểm chứng bằng nhiều góc nhìn

```bash
LC_ALL=C vmstat -w 1 6
LC_ALL=C iostat -xz -y 1 5
```

Với `vmstat`, bỏ dòng dữ liệu đầu khi phân tích CPU hiện tại vì các tỷ lệ ban đầu là từ lúc boot; các dòng sau theo khoảng một giây. Riêng dữ liệu tiến trình và bộ nhớ là tức thời ngay cả ở dòng đầu. `r` là số tác vụ runnable, `b` là số tác vụ bị chặn chờ I/O; `si/so` giúp phát hiện hoạt động swap cùng thời điểm. [Tài liệu procps-ng: vmstat(8)](https://man7.org/linux/man-pages/man8/vmstat.8.html).

Với `iostat`, `-x` mở rộng cột, `-y` bỏ báo cáo đầu tính từ boot. Đối chiếu:

- `r_await/w_await`: độ trễ trung bình đọc/ghi, đơn vị ms, gồm chờ hàng đợi và phục vụ.
- `aqu-sz`: độ dài hàng đợi trung bình.
- `r/s, w/s` và thông lượng: khối lượng I/O đang diễn ra.
- `%util`: mức thời gian thiết bị có hoạt động, không phải phần trăm dung lượng còn trống.

Không coi `%util = 100` là bằng chứng phổ quát thiết bị đã đạt giới hạn; SSD/RAID có thể phục vụ song song. [Tài liệu sysstat: iostat(1)](https://man7.org/linux/man-pages/man1/iostat.1.html).

Nếu tải dùng filesystem mạng, ổ đĩa cục bộ có thể không giải thích hết việc chờ. Cần đối chiếu đúng đường đi I/O, không sửa Netplan chỉ vì load cao.

## 5. Steal time: vCPU không được chạy ở tầng hypervisor

Trong VM, Linux lập lịch tác vụ lên vCPU nhưng hypervisor mới quyết định khi nào vCPU được chạy trên CPU vật lý. `%steal` là thời gian chờ không tự nguyện ở tầng này, không phải mã ứng dụng chiếm CPU và không phải I/O wait.

Ví dụ độc lập, giả lập trên VM 4 vCPU:

```text
%usr  %sys  %iowait  %steal  %idle
40.0   5.0      0.0    40.0   15.0
```

Giả sử các phần thực thi khác bằng 0:

- 45% quỹ vCPU đang thực thi.
- 40% được báo là steal, không thể gọi là 40% CPU ứng dụng đã sử dụng.
- 15% là idle.
- Trong một giây, `4 × 0.40 = 1.6` vCPU-giây được hạch toán là steal. Đây không có nghĩa cố định có 1,6 vCPU bị lấy đi.

Việc cung cấp số đo phụ thuộc hypervisor và cơ chế báo steal cho guest; ví dụ KVM có giao diện riêng cung cấp thời gian này. Giá trị 0 không phải lời bảo đảm không có mọi loại tranh chấp tài nguyên. [Tài liệu kernel: KVM steal-time interface](https://docs.kernel.org/virt/kvm/x86/msr.html).

Hướng điều tra: ghi chuỗi steal theo thời gian, đối chiếu độ trễ/throughput rồi kiểm tra dữ liệu host, mức phân bổ vCPU hoặc giới hạn nhà cung cấp nếu được phép truy cập. Steal cao kéo dài gợi ý vấn đề tầng ảo hóa, chưa chứng minh riêng một VM “hàng xóm” là thủ phạm.

**Đừng nhầm với CPU throttling của container.** Một container có thể chạm quota CPU ngay khi toàn máy còn idle và steal bằng 0.

## 6. Quy trình thu thập bằng chứng trên Ubuntu

Chỉ thực hiện trên hệ thống được phép chẩn đoán. Các lệnh dưới đây đọc thống kê, không tạo tải thử, không thay đổi scheduler hay gửi tín hiệu dừng tiến trình. Chúng vẫn có chi phí quan sát; trên máy rất nhiều luồng, chọn PID cụ thể thay vì liên tục liệt kê mọi luồng.

### Bước 1: Xác định phạm vi

```bash
date --iso-8601=seconds
uname -r
getconf _NPROCESSORS_ONLN
lscpu
uptime
```

Phân biệt CPU online toàn hệ điều hành với CPU thực sự cấp cho workload. Phiên bản Ubuntu, kernel và công cụ có thể khác nhau giữa máy trạm và máy chủ; kiểm tra `man` cục bộ nếu cột hiển thị khác ví dụ.

### Bước 2: Lấy chuỗi, không lấy một ảnh chụp

Chạy trong các terminal riêng nếu cần đối chiếu cùng thời điểm:

```bash
LC_ALL=C mpstat -P ALL 1 10
LC_ALL=C vmstat -w -t 1 11
LC_ALL=C iostat -xz -y -t 1 10
```

`LC_ALL=C` chỉ cố định định dạng chữ/số cho các lệnh. So sánh các khoảng thời gian trùng nhau, bỏ dòng đầu tính từ boot của `vmstat`. Đối chiếu thêm số yêu cầu/giây, thời gian phản hồi và lỗi của dịch vụ; CPU cao mà công việc vẫn đạt mục tiêu có thể là sử dụng tài nguyên hiệu quả.

### Bước 3: Thu hẹp tới tiến trình và luồng

```bash
# Thay 2410 bằng PID đã xác định của workload được phép kiểm tra.
LC_ALL=C pidstat -u -d -p 2410 1 5
LC_ALL=C pidstat -t -u -p 2410 1 5
ps -L -p 2410 -o pid,tid,psr,stat,wchan:32,comm
```

`pidstat -u` cho CPU theo khoảng đo; `-d` cho hoạt động I/O; `-t` tách luồng. Không coi %CPU là phần trăm thời gian chờ I/O của tiến trình. [Tài liệu sysstat: pidstat(1)](https://man7.org/linux/man-pages/man1/pidstat.1.html).

`ps` chỉ là ảnh chụp. Lấy lại vài lần nếu cần quan sát trạng thái kéo dài; `wchan` là gợi ý vị trí chờ trong kernel, có thể bị ẩn bởi quyền truy cập. Dùng `comm` thay vì toàn bộ dòng lệnh khi không cần tham số, tránh thu thập bí mật nằm trong đối số.

### Bước 4: Không bỏ sót quota và affinity

Với PID mục tiêu:

```bash
grep '^Cpus_allowed_list:' /proc/2410/status
cat /proc/2410/cgroup
```

Nếu hệ thống dùng cgroup v2, xác định thư mục cgroup thực sự của workload dưới mount cgroup, rồi đọc `cpu.max` và `cpu.stat` ở đó; không mặc định thư mục gốc chính là cgroup của dịch vụ.

Ví dụ `cpu.max` có giá trị `200000 100000`: ngân sách tương đương 2 CPU trên mỗi chu kỳ 100 ms. `nr_throttled` và `throttled_usec` tăng giữa hai lần đọc là bằng chứng có throttling; cần xem cả giới hạn ở cgroup cha. Đây không phải steal. [Tài liệu kernel: CPU controller của cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html).

Không suy quota từ số CPU mà `lscpu` hiển thị, và không đổi quota trong bước chẩn đoán.

### Bước 5: Bổ sung thời gian bị đình trệ nếu có PSI

```bash
cat /proc/pressure/cpu
cat /proc/pressure/io
cat /proc/pressure/memory
```

PSI có thể không sẵn có tùy kernel/cấu hình. Dòng `some` cho tỷ lệ thời gian ít nhất một tác vụ bị đình trệ vì tài nguyên; `avg10/avg60/avg300` là xu hướng theo giây, không phải ba cửa sổ của load average. `total` có đơn vị microsecond. PSI hỗ trợ xác minh áp lực CPU/I/O/bộ nhớ; không chỉ ra thủ phạm. Không dùng `cpu full` toàn hệ thống để kết luận hệ thống không bị nghẽn. [Tài liệu kernel: Pressure Stall Information](https://docs.kernel.org/accounting/psi.html).

## 7. Ví dụ giải hoàn chỉnh: load cao nhưng CPU không bận

### 7.1. Đề bài và dữ kiện

Toàn bộ số liệu sau **được giả lập để học**, không phải kết quả chạy trên máy thật.

Máy chủ Ubuntu có 4 vCPU online; workload không bị quota/affinity giới hạn. Người dùng báo ứng dụng chậm trong khi một đợt sao lưu chạy. Các mẫu thuộc cùng giai đoạn:

- Load: `6.40, 3.20, 1.10`.
- Nhiều dòng `vmstat` sau dòng đầu: `r` khoảng 1, `b` khoảng 7.
- CPU tổng ổn định gần: `usr=5%, sys=5%, iowait=45%, idle=45%, steal=0%`; các cột còn lại bằng 0.
- `ps` thấy nhiều luồng ứng dụng ở `D`.
- Trích các cột thiết bị `vda` từ `iostat`: `r/s=40, w/s=60, r_await=180 ms, w_await=220 ms, aqu-sz=20.4`.
- Trước đó, cùng loại công việc có độ trễ I/O khoảng 5 ms.

Hãy trả lời: Có nên tăng vCPU ngay không? Đâu là giả thuyết mạnh nhất? Cần thêm bằng chứng gì trước khi can thiệp?

### 7.2. Tự đối chiếu: tính các tỷ lệ

Giả sử `CLK_TCK=100`. Để kiểm tra phép tính, hai lần đọc dòng `cpu` cách nhau 4 giây có các độ tăng:

| Trường thô | Độ tăng |
|---|---:|
| user | 80 |
| nice | 0 |
| system | 80 |
| idle | 720 |
| iowait | 720 |
| irq | 0 |
| softirq | 0 |
| steal | 0 |
| guest, guest_nice | 0 |

```text
ΔT = 80 + 80 + 720 + 720 = 1600
Kiểm tra quỹ: 4 vCPU × 4 giây × 100 = 1600 đơn vị

%user   = 80 / 1600 × 100 = 5%
%system = 80 / 1600 × 100 = 5%
%iowait = 720 / 1600 × 100 = 45%
%idle   = 720 / 1600 × 100 = 45%

Đang thực thi = 100 − 45 − 45 − 0 = 10%
```

Trong 4 giây đồng hồ, hệ thống thực thi `(80+80)/100 = 1.6` CPU-giây, trung bình `1.6/4 = 0.4` CPU. Điều này khớp `4 × 10% = 0.4` CPU.

Nếu lấy `100 − idle = 55%` rồi gọi đó là CPU đang tính toán, ta đã gộp 45 điểm phần trăm iowait. Tương tự, `6.40/4=1.60` không có nghĩa CPU đang thực thi 160%.

### 7.3. Lập luận chẩn đoán

1. **Chưa có bằng chứng bão hòa CPU tính toán:** chỉ 10% thời gian đang thực thi, `r` không duy trì cao hơn số vCPU.
2. **Có nhiều bằng chứng chờ I/O:** `b` cao, nhiều luồng `D`, iowait cao, độ trễ thiết bị tăng rõ so với nền và hàng đợi lớn.
3. **Load vẫn cao là hợp lý:** có thành phần chờ không ngắt được; đồng thời load được làm mượt nên không cần bằng `r+b` ở một thời điểm.
4. **Không ưu tiên tăng vCPU:** thêm CPU không trực tiếp giải quyết đường I/O đang chờ.
5. **Chưa kết luận đĩa hỏng hay sao lưu là nguyên nhân duy nhất:** sự trùng thời điểm chỉ tạo giả thuyết.

Bước tiếp theo là đối chiếu I/O theo PID của ứng dụng và tiến trình sao lưu, thời điểm bắt đầu, đường dẫn dữ liệu thực sự nằm trên thiết bị nào, giới hạn IOPS/throughput và dữ liệu tầng lưu trữ nếu có quyền. Nếu cần tạm dừng hoặc điều chỉnh sao lưu, phải theo quy trình thay đổi và quyền hạn đã được cấp, không tự dừng từ một ảnh chụp.

Sau can thiệp được duyệt, đo lại với khối lượng công việc tương đương: độ trễ dịch vụ phải cải thiện, hàng đợi/độ trễ I/O giảm. Load có thể hạ chậm hơn các số đo theo giây.

## 8. Bảng phân biệt nhanh

Các hàng sau là **những ca độc lập**, chỉ gợi ý hướng kiểm chứng, không phải quy tắc kết luận:

| Mẫu quan sát | Hướng nghi ngờ | Phép kiểm tra tiếp |
|---|---|---|
| Load tăng, nhiều `R`, CPU thực thi gần kín trên các CPU, ít `D` | Cạnh tranh CPU | Luồng tiêu thụ CPU, affinity, quota, độ trễ |
| Load tăng, nhiều `D`, CPU thực thi thấp, I/O latency tăng | Chờ I/O hoặc tài nguyên kernel | PID, vị trí chờ, đúng thiết bị/đường I/O |
| Steal tăng kéo dài, tác vụ VM chậm | Thiếu thời gian chạy ở tầng hypervisor | Số đo guest và host cùng thời điểm |
| Trung bình CPU thấp nhưng một CPU gần kín | Nút thắt một luồng hoặc mất cân bằng | Từng CPU, từng luồng, CPU được phép chạy |
| Máy còn idle, cgroup liên tục bị throttling | Quota CPU | `cpu.max`, hiệu `cpu.stat`, giới hạn cgroup cha |
| Load vẫn cao nhưng CPU và hàng đợi hiện đã hạ | Dư âm của quá trình làm mượt | Chuỗi thời gian, không phản ứng chỉ theo load |

Không có ngưỡng load/iowait/steal đúng cho mọi máy. Ngưỡng vận hành nên dựa trên nền bình thường, thời gian kéo dài, loại workload và tác động đến mục tiêu dịch vụ. Không cần nâng cấp kernel hay bản LTS chỉ vì một chỉ số cao nếu chưa có bằng chứng liên quan.

## 9. Bài tập ngắn

1. Máy 8 CPU logic có load `2.00`, nhưng một luồng luôn gần 100% ở Irix mode và yêu cầu xử lý tuần tự bị chậm. Có thể loại trừ CPU không?
2. VM có `usr=30%, sys=10%, iowait=0%, steal=35%, idle=25%`, các cột khác bằng 0. Tỷ lệ đang thực thi là bao nhiêu? `100-idle` có bằng tỷ lệ này không?
3. Iowait bằng 0 trong khi độ trễ đọc của ứng dụng tăng mạnh. Có thể khẳng định đường lưu trữ bình thường không?
4. Sau khi batch kết thúc, `r` giảm nhưng load 5 phút vẫn cao. Có đủ lý do khởi động lại máy không?

### Gợi ý tự kiểm tra

1. Không. Một luồng có thể là nút thắt dù tổng máy còn rảnh; kiểm tra từng luồng/CPU.
2. Đang thực thi 40%; `100-idle=75%` đã gộp 35 điểm phần trăm steal.
3. Không. Phải đối chiếu độ trễ I/O, trạng thái tác vụ và phạm vi thiết bị; iowait không bao quát mọi kiểu chờ.
4. Không. Cần xem xu hướng và tác động hiện tại; load làm mượt không biến mất tức thời.

## 10. Checklist trước khi kết luận

- [ ] Đã xác định phạm vi host, VM hay cgroup và khả năng CPU thực tế.
- [ ] Đã phân biệt số tác vụ với phần trăm thời gian.
- [ ] Đã dùng khoảng lấy mẫu hiện tại, không nhầm với thống kê từ boot.
- [ ] Đã xem từng CPU/luồng khi trung bình toàn máy che khuất vấn đề.
- [ ] Đã tách thời gian thực thi, iowait, idle và steal.
- [ ] Đã xác minh quota/throttling khi có container hoặc dịch vụ bị giới hạn.
- [ ] Đã đối chiếu ít nhất một số đo độc lập và tác động đến dịch vụ.
- [ ] Đã phân biệt điều quan sát được, giả thuyết và điều chưa chứng minh.

**Điểm cần nhớ:** load nói về tập tác vụ được tính; CPU utilization nói về quỹ thời gian; iowait gợi ý idle gắn với I/O; steal gợi ý thời gian vCPU không được chạy. Chẩn đoán tốt bắt đầu khi đọc chúng cùng nhau, đúng phạm vi và cùng thời điểm.

