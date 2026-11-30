# Đọc trạng thái tiến trình, luồng, CPU và hàng đợi chạy

Khi một chương trình chậm, câu hỏi đầu tiên thường là: CPU có đang bận tính toán, các luồng có đang chờ, hay tiến trình bị giữ lại bởi I/O? Các công cụ như `ps`, `top`, `vmstat` và `pidstat` cho ta ảnh chụp trạng thái tiến trình, mức sử dụng CPU và số tác vụ sẵn sàng chạy. Tuy nhiên, mỗi chỉ số phản ánh một khía cạnh khác nhau. CPU 90% không tự động có nghĩa hệ thống quá tải; load average cao cũng không đồng nghĩa CPU đang chạy hết công suất.

Trong hệ điều hành, tiến trình là môi trường thực thi có tài nguyên và không gian địa chỉ; luồng là đơn vị thực thi được scheduler lập lịch trên CPU. Trạng thái của từng tác vụ cho biết nó đang chạy, sẵn sàng chạy, ngủ chờ sự kiện, bị chặn hay đã kết thúc. Kết hợp trạng thái đó với CPU time, run queue, context switch và các bộ đếm hệ thống giúp ta tìm được nguyên nhân của độ trễ.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối tiến trình, luồng, bộ lập lịch, CPU và quan sát hệ thống. Ta sẽ đọc trạng thái trên Linux, phân biệt CPU utilization với load average, quan sát hàng đợi chạy và context switch, rồi thực hiện một quy trình chẩn đoán có thể lặp lại.

## 1. Tiến trình và luồng dưới góc nhìn hệ điều hành

**Tiến trình (process)** là một thực thể đang chạy chương trình, thường có không gian địa chỉ ảo riêng, thông tin quản lý, quyền truy cập tài nguyên và một hoặc nhiều luồng. Tiến trình có thể sở hữu file descriptor, vùng nhớ, tín hiệu, thông tin bảo mật và các tài nguyên khác.

**Luồng (thread)** là luồng điều khiển bên trong tiến trình. Các luồng của cùng tiến trình thường chia sẻ không gian địa chỉ và nhiều tài nguyên tiến trình, nhưng mỗi luồng có stack, thanh ghi, program counter và trạng thái lập lịch riêng. Vì vậy, một tiến trình đa luồng có thể có nhiều luồng chạy đồng thời trên nhiều lõi.

Trên Linux, kernel lập lịch các task. Mỗi luồng có một task riêng và một thread ID (TID); nhóm luồng của một tiến trình có chung thread-group ID (TGID), thường được hiển thị là PID của tiến trình. Luồng chính thường có TID bằng TGID. Công cụ có thể hiển thị PID của tiến trình, TID của luồng hoặc cả hai tùy tùy chọn.

```mermaid
flowchart TD
    P["Process: PID / TGID"] --> A["Thread A: TID A"]
    P --> B["Thread B: TID B"]
    P --> C["Thread C: TID C"]
    P --- M["Không gian địa chỉ và tài nguyên dùng chung"]
    A --> S["Scheduler chọn task sẵn sàng chạy"]
    B --> S
    C --> S
```

Khi kiểm tra CPU của một tiến trình đa luồng, chỉ xem một dòng PID có thể che khuất một luồng đang chiếm CPU hoặc nhiều luồng đang chờ. Hãy kiểm tra cả cấp tiến trình lẫn cấp luồng.

## 2. Các trạng thái tiến trình và luồng trên Linux

Một task thay đổi trạng thái trong suốt vòng đời. Các trạng thái phổ biến mà `ps` và `top` hiển thị gồm:

| Ký hiệu | Tên thường gọi | Ý nghĩa |
|---|---|---|
| `R` | Running / Runnable | Đang chạy trên CPU hoặc sẵn sàng chạy và chờ được scheduler chọn |
| `S` | Interruptible sleep | Ngủ chờ sự kiện; thường có thể được đánh thức bởi tín hiệu hoặc sự kiện cần thiết |
| `D` | Uninterruptible sleep | Đang chờ trong trạng thái không ngắt thông thường, thường liên quan I/O hoặc một tài nguyên kernel |
| `T` | Stopped | Bị dừng, thường do job control hoặc tín hiệu dừng |
| `t` | Tracing stop | Tạm dừng để phục vụ tracing/debugger |
| `Z` | Zombie | Đã kết thúc nhưng entry vẫn còn để parent thu thập exit status bằng `wait()` |
| `X` | Dead | Trạng thái kết thúc rất ngắn hoặc hiếm khi quan sát được |

### R — đang chạy hoặc sẵn sàng chạy

`R` không có nghĩa task chắc chắn đang thực thi tại đúng thời điểm đọc. Trên Linux, trạng thái runnable bao gồm task đang chiếm CPU và task đã sẵn sàng nhưng đang chờ lượt. Vì vậy, nhiều task `R` trên một máy có ít CPU có thể tạo ra cạnh tranh CPU.

### S — ngủ chờ có thể đánh thức

Một task ở trạng thái `S` thường đang chờ timer, socket, pipe, condition variable hoặc một sự kiện khác. Đây là trạng thái bình thường đối với chương trình hướng sự kiện hoặc ứng dụng chờ người dùng. Nhiều task `S` không tự nó cho thấy lỗi.

### D — chờ không ngắt thông thường

Task `D` thường chờ hoàn thành I/O hoặc một thao tác kernel. Nếu nhiều task nằm ở `D` trong thời gian dài, cần kiểm tra storage, filesystem, thiết bị, NFS hoặc đường I/O liên quan. Tuy nhiên, `D` không chứng minh ổ đĩa vật lý bị hỏng; task có thể chờ một tài nguyên kernel khác. Không nên cố kết luận chỉ từ ký hiệu trạng thái.

### Z — zombie

Zombie là tiến trình con đã kết thúc, nhưng tiến trình cha chưa gọi `wait()` hoặc một hàm liên quan để thu thập exit status. Zombie không còn thực thi và gần như không tiêu thụ CPU; nó giữ một entry trong bảng tiến trình. Một zombie đơn lẻ tồn tại ngắn có thể bình thường. Nhiều zombie tích tụ cho thấy parent không thu thập trạng thái con hoặc vòng đời tiến trình có vấn đề.

Không thể “kill” một zombie để làm nó kết thúc thêm lần nữa vì nó đã kết thúc rồi. Cần xử lý tiến trình cha để parent thu thập exit status; nếu parent đã chết, tiến trình con thường được nhận nuôi bởi một tiến trình hệ thống có trách nhiệm thu dọn.

## 3. Đọc trạng thái bằng `ps`

`ps` cung cấp ảnh chụp danh sách tiến trình tại thời điểm chạy lệnh. Một truy vấn hữu ích để xem PID, parent PID, trạng thái, ưu tiên, CPU, thời gian chạy và tên lệnh:

```bash
ps -eo pid,ppid,stat,ni,pri,psr,%cpu,%mem,etime,comm --sort=-%cpu
```

Ý nghĩa các cột chính:

| Cột | Ý nghĩa |
|---|---|
| `PID` | Process ID hiển thị cho tiến trình hoặc task tùy cách liệt kê |
| `PPID` | PID của tiến trình cha |
| `STAT` | Trạng thái và một số cờ bổ sung |
| `NI` | Nice value, ảnh hưởng trọng số ưu tiên của tác vụ thông thường |
| `PRI` | Giá trị ưu tiên scheduler hiển thị theo cách của công cụ/kernel |
| `PSR` | CPU logic mà task chạy gần nhất hoặc được ghi nhận đang chạy |
| `%CPU` | Tỷ lệ CPU theo cách tính và khoảng thời gian của `ps` |
| `%MEM` | Tỷ lệ RAM resident so với tổng RAM theo cách tính của `ps` |
| `ETIME` | Thời gian đã trôi qua kể từ khi task bắt đầu |
| `COMM` | Tên lệnh ngắn |

Để xem chuỗi lệnh đầy đủ, dùng `args`:

```bash
ps -eo pid,ppid,stat,%cpu,%mem,etime,args --sort=-%cpu
```

### Đọc cột STAT

Ký tự đầu tiên thường là trạng thái chính (`R`, `S`, `D`, `T`, `t`, `Z`, `X`). Các ký tự tiếp theo có thể biểu thị cờ như multi-threaded, foreground process group hoặc session leader. Ý nghĩa cụ thể của các cờ phụ được mô tả trong `man ps` trên hệ thống đang dùng.

Lọc task ở trạng thái D hoặc Z:

```bash
ps -eo pid,ppid,stat,wchan:28,etime,comm | awk '$3 ~ /^D/ || $3 ~ /^Z/'
```

`WCHAN` cho biết vị trí kernel mà task đang chờ nếu kernel và quyền truy cập cho phép hiển thị. Đây là manh mối để điều tra, không phải kết luận nguyên nhân độc lập.

## 4. Quan sát liên tục bằng `top` và `htop`

`top` cập nhật danh sách tiến trình theo chu kỳ, giúp quan sát xu hướng thay vì chỉ một ảnh chụp:

```bash
top
```

Một số phím thường dùng trong `top`:

- `P`: sắp xếp theo mức sử dụng CPU.
- `M`: sắp xếp theo mức sử dụng bộ nhớ.
- `1`: bật/tắt hiển thị từng CPU logic.
- `H`: bật/tắt hiển thị luồng riêng biệt.
- `k`: gửi tín hiệu đến một PID sau khi xác nhận thao tác.
- `q`: thoát.

`htop` cung cấp giao diện tương tác thuận tiện nếu đã được cài đặt. Có thể mở cây tiến trình, lọc theo người dùng, xem luồng và theo dõi từng lõi. Cả `top` và `htop` đều là công cụ quan sát; các thao tác gửi tín hiệu hoặc thay đổi nice value cần được cân nhắc theo quyền và ảnh hưởng của tiến trình.

### Xem luồng của một tiến trình

```bash
top -H -p 1234
ps -T -p 1234 -o pid,spid,stat,psr,%cpu,comm
```

Thay `1234` bằng PID thực tế. `top -H` hiển thị từng thread; `ps -T` liệt kê thread của tiến trình. Trên Linux, cột `SPID` của `ps` thường là TID.

Nếu một tiến trình có 16 luồng nhưng chỉ một luồng dùng CPU liên tục, tổng CPU của tiến trình có thể không cao dù một luồng đã bão hòa một lõi. Ngược lại, nhiều luồng runnable có thể tranh chấp CPU hoặc khóa đồng bộ.

## 5. CPU time và CPU utilization

CPU time là thời gian CPU thực sự dành để thực thi task. Với tiến trình, thường phân biệt:

- **User time:** thời gian chạy mã ở user mode.
- **System time:** thời gian CPU chạy mã kernel thay mặt tiến trình, ví dụ xử lý system call, filesystem hoặc network stack.

CPU utilization đo tỷ lệ thời gian CPU bận trong một khoảng quan sát. Để ước lượng CPU của một tiến trình từ hai mẫu đo:

\[
CPU\%_{one\ core} = \frac{\Delta ProcessCPUTime}{\Delta WallTime}\times100\%
\]

Ví dụ, trong 2 giây thực, một tiến trình tích lũy 1 giây CPU time thì mức sử dụng xấp xỉ 50% của một CPU logic.

Trên máy có nhiều CPU logic, một tiến trình đa luồng có thể dùng hơn 100% theo cách hiển thị tính một lõi là 100%. Nếu tiến trình dùng trung bình 2 lõi trong 1 giây, CPU time tăng khoảng 2 giây trong 1 giây thực, tương đương 200% theo cách tính này.

Để chuẩn hóa theo tổng năng lực của máy có \(N\) CPU logic:

\[
CPU\%_{machine} = \frac{CPU\%_{one\ core}}{N}
\]

Đây là cách chuẩn hóa khái niệm; công cụ có thể chọn quy ước hiển thị khác. `top` thường hiển thị mức sử dụng theo lõi ở chế độ Irix mặc định trên nhiều bản phân phối, nên tiến trình đa luồng có thể vượt 100%. Có thể thay đổi chế độ bằng phím `I`; hãy kiểm tra help/man page của phiên bản đang dùng.

### CPU utilization của toàn máy

Linux phân loại thời gian CPU thành các nhóm như user, nice, system, idle, iowait, irq, softirq, steal và guest. Các trường này có trong `/proc/stat`.

| Nhóm | Ý nghĩa khái quát |
|---|---|
| `user` | Chạy mã user mode |
| `nice` | Chạy mã user mode của task có nice value khác mặc định |
| `system` | Chạy mã kernel |
| `idle` | CPU không có task runnable để chạy |
| `iowait` | CPU idle trong lúc hệ thống có I/O đang chờ hoàn tất theo cách kernel hạch toán |
| `irq` | Xử lý hardware interrupt |
| `softirq` | Xử lý software interrupt |
| `steal` | Thời gian máy ảo bị hypervisor giữ CPU cho workload khác |
| `guest` | Thời gian chạy virtual CPU của guest, được thống kê riêng trong một số bộ đếm; trên Linux, trường này đã được tính trong `user`, vì vậy không cộng lại khi tính tổng |

`iowait` không phải là phần trăm thiết bị lưu trữ đang bận và cũng không chỉ ra trực tiếp thiết bị nào chậm. Đây là một thống kê thời gian CPU idle có I/O outstanding theo cách kernel ghi nhận. `steal` đáng chú ý trong môi trường máy ảo: guest có thể có task runnable nhưng hypervisor chưa cấp CPU vật lý.

## 6. Load average không phải CPU percentage

Load average trên Linux là số trung bình có trọng số theo thời gian của các task đang runnable (`R`) và các task ở trạng thái uninterruptible sleep (`D`). `uptime`, `top` và `/proc/loadavg` thường hiển thị ba giá trị tương ứng khoảng 1, 5 và 15 phút.

```bash
uptime
cat /proc/loadavg
```

Load average phản ánh mức độ có việc đang cần được xử lý hoặc đang chờ trong các trạng thái được tính. Nó không phải tỷ lệ phần trăm CPU bận.

Ví dụ cách đọc tương đối:

- Máy có 4 CPU logic, load average quanh 1: trung bình có khoảng một task thuộc nhóm được tính; thường còn dư năng lực CPU, nhưng vẫn phải xem workload và I/O.
- Máy có 4 CPU logic, load average quanh 4: mức tải trung bình tương đương số CPU logic; có thể gần bão hòa nếu phần lớn load là runnable.
- Máy có 4 CPU logic, load average quanh 12: có thể có nhiều task runnable đang chờ CPU, task D chờ I/O, hoặc cả hai.

Đây chỉ là cách diễn giải sơ bộ. Load average không phân biệt trực tiếp bao nhiêu task đang chờ CPU và bao nhiêu task đang chờ I/O. Cần đối chiếu `vmstat`, `pidstat`, `iostat` hoặc các bộ đếm phù hợp.

Một máy có thể có load average cao nhưng CPU utilization thấp nếu nhiều task ở trạng thái D chờ I/O. Ngược lại, CPU có thể bận gần 100% với một workload tính toán dài nhưng load average chỉ quanh số lõi đang bận và không có hàng đợi dài.

## 7. Run queue và task bị chặn

**Run queue** là tập các task sẵn sàng chạy mà scheduler có thể chọn trên CPU. Trong Linux, scheduler duy trì cấu trúc hàng đợi theo CPU; task runnable có thể được đưa vào hàng đợi của một CPU và được cân bằng giữa các CPU theo chính sách scheduler.

Khi một task đang chạy hết quantum hoặc bị preempt, scheduler có thể chuyển CPU sang task khác. Nếu có nhiều task runnable hơn số CPU logic, một số task phải chờ lượt. Thời gian chờ đó có thể làm tăng latency ngay cả khi từng thao tác tính toán không thay đổi.

`vmstat 1` hiển thị số liệu mỗi giây sau dòng trung bình ban đầu:

```bash
vmstat 1
```

Các cột quan trọng:

| Cột | Ý nghĩa |
|---|---|
| `r` | Số task runnable hoặc đang chờ thời gian CPU theo cách `vmstat` báo cáo |
| `b` | Số task bị block, thường chờ I/O không ngắt |
| `us` | CPU time user |
| `sy` | CPU time system |
| `id` | CPU idle |
| `wa` | CPU iowait |
| `st` | CPU steal trong môi trường ảo hóa |
| `cs` | Số context switch mỗi giây |
| `in` | Số interrupt mỗi giây |

Nếu `r` thường xuyên cao hơn số CPU logic, có dấu hiệu tranh chấp CPU. Nếu `b` tăng cùng `wa` và độ trễ I/O, cần kiểm tra đường lưu trữ hoặc thiết bị. Một mẫu đo đơn lẻ không đủ kết luận; quan sát liên tục trong lúc tải thực tế.

### Run queue không đồng nghĩa với hàng đợi I/O

Task runnable chờ CPU khác với task blocked chờ I/O. Cả hai có thể làm request của người dùng chậm nhưng cách xử lý khác nhau:

- CPU contention: giảm công việc CPU, giảm oversubscription, cải thiện thuật toán hoặc tăng năng lực CPU.
- I/O wait: xem latency và throughput của storage/network, pattern truy cập, queue depth và dịch vụ phụ thuộc.
- Lock contention: xem thời gian chờ mutex/condition variable và số lần context switch; tối ưu vùng critical section hoặc thiết kế đồng bộ.

## 8. Context switch và scheduler

**Context switch** là quá trình kernel lưu trạng thái thực thi của task hiện tại và khôi phục trạng thái của task khác để CPU tiếp tục chạy task đó. Trạng thái cần chuyển có thể gồm thanh ghi, stack kernel, thông tin scheduler và các phần trạng thái CPU liên quan.

Hai loại thường được phân biệt:

- **Voluntary context switch:** task tự nhường CPU, thường vì chờ I/O, khóa, condition variable hoặc một sự kiện.
- **Involuntary context switch:** task bị preempt, ví dụ hết time slice hoặc scheduler chọn task khác có ưu tiên phù hợp hơn.

Có thể xem thống kê của một tiến trình:

```bash
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' /proc/1234/status
```

Hoặc theo dõi toàn máy:

```bash
vmstat 1
pidstat -w -p 1234 1
```

Context switch có chi phí: kernel phải lưu/khôi phục trạng thái, scheduler chạy, và việc đổi task có thể làm giảm locality của cache/TLB. Tuy nhiên, context switch là cơ chế bình thường để chia sẻ CPU và giữ hệ thống phản hồi. Số context switch cao không tự động là lỗi.

Nguyên nhân có thể gồm:

- Nhiều luồng tranh chấp cùng CPU.
- Nhiều luồng chờ và đánh thức liên tục.
- Critical section ngắn nhưng có tần suất khóa/mở khóa rất cao.
- I/O nhỏ, dày đặc khiến task liên tục ngủ và thức.
- Worker pool quá lớn so với năng lực CPU hoặc số tác vụ thực sự song song.

Hãy so sánh context switch với CPU utilization, run queue, throughput và latency. Một workload có thể có nhiều context switch nhưng vẫn đạt throughput tốt; workload khác có ít context switch nhưng bị khóa lâu.

## 9. Quan sát từng CPU logic

Mức sử dụng trung bình toàn máy có thể che khuất một lõi bị bão hòa. Ví dụ, máy có 8 CPU logic; một luồng đơn chiếm 100% một lõi tương đương khoảng 12,5% tổng năng lực CPU nếu chuẩn hóa toàn máy. Tổng CPU nhìn có vẻ thấp nhưng luồng đó vẫn là nút thắt.

Dùng `top` và nhấn `1` để xem từng CPU logic, hoặc dùng `mpstat` nếu đã cài gói `sysstat`:

```bash
mpstat -P ALL 1
```

Các cột thường gặp:

- `%usr`, `%nice`: thời gian chạy user mode.
- `%sys`: thời gian kernel.
- `%iowait`: thời gian idle có I/O outstanding theo hạch toán của kernel.
- `%irq`, `%soft`: xử lý interrupt.
- `%steal`: thời gian bị hypervisor lấy mất trong máy ảo.
- `%idle`: thời gian idle.

Nếu một CPU logic gần 100% còn các CPU khác rảnh, hãy tìm luồng bị ghim vào lõi đó, một luồng đơn không thể song song hóa hoặc cấu hình affinity. Nếu mọi CPU đều bận và run queue dài, hệ thống có thể đang thiếu năng lực CPU tổng thể.

## 10. Priority, nice value và CPU affinity

Scheduler quyết định task nào được chạy dựa trên chính sách và các thuộc tính như priority, nice value, scheduling class, deadline và affinity.

- **Nice value** của task thông thường có miền phổ biến từ -20 đến 19. Giá trị thấp hơn thể hiện mức ưu tiên tương đối cao hơn; giá trị cao hơn làm task nhường CPU nhiều hơn khi cạnh tranh.
- **Scheduling policy** có thể là `SCHED_OTHER`/fair scheduling, `SCHED_FIFO`, `SCHED_RR` hoặc các chính sách khác. Real-time scheduling cần được cấu hình cẩn thận vì task ưu tiên cao có thể ảnh hưởng khả năng chạy của task khác.
- **CPU affinity** giới hạn những CPU logic mà task được phép chạy. Affinity có thể giúp locality hoặc đáp ứng yêu cầu pinning, nhưng cũng có thể tạo nút thắt nếu ghim quá nhiều task vào ít CPU.

Xem thông tin:

```bash
ps -o pid,ni,pri,psr,cls,rtprio,comm -p 1234
taskset -pc 1234
```

Không nên thay đổi nice, scheduling policy hoặc affinity chỉ để làm một con số trong `top` trông tốt hơn. Cần xác định mục tiêu latency/throughput và kiểm tra tác động lên các workload khác.

## 11. Tiến trình trong container và giới hạn CPU

Trong container, số CPU mà ứng dụng nhìn thấy có thể khác năng lực CPU mà container thực sự được phép sử dụng. Linux cgroups có thể giới hạn CPU bằng quota/period hoặc tập CPU được phép (cpuset). Vì vậy, một container có thể thấy nhiều CPU logic nhưng bị giới hạn chỉ dùng tương đương một hoặc hai CPU.

Với cgroup v2, các tệp thường dùng để kiểm tra gồm:

```bash
cat /proc/1234/cgroup
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
```

`/proc/1234/cgroup` cho biết đường dẫn cgroup của tiến trình; các tệp trong ví dụ nằm ở gốc cgroup v2 và trong thực tế có thể phải đọc tại thư mục con tương ứng dưới `/sys/fs/cgroup/`. `cpu.max` chứa quota và period; giá trị `max` biểu thị không đặt quota ở cấp cgroup đó. `cpu.stat` có các bộ đếm như `usage_usec`, `nr_periods`, `nr_throttled` và `throttled_usec`. Nếu `nr_throttled` và `throttled_usec` tăng nhanh, container có thể đang bị throttle bởi CPU quota.

Trong môi trường container, hãy kiểm tra cả:

- CPU utilization bên trong container.
- CPU utilization và run queue trên host.
- CPU quota và cpuset của cgroup.
- CPU steal nếu chạy trong VM.
- Cách runtime và công cụ hiển thị số CPU được cấp.

Chỉ nhìn `top` bên trong container có thể bỏ sót giới hạn quota hoặc cạnh tranh CPU ở host.

## 12. Quan sát qua `/proc`

Linux cung cấp thông tin tiến trình và hệ thống qua pseudo-filesystem `/proc`. Các file này phản ánh trạng thái kernel tại thời điểm đọc; chúng không phải file dữ liệu thông thường trên đĩa.

### Thông tin một tiến trình

```bash
cat /proc/1234/status
cat /proc/1234/stat
cat /proc/1234/sched
```

`status` có các trường dễ đọc như `Name`, `State`, `Pid`, `PPid`, `Threads`, `VmRSS`, `voluntary_ctxt_switches` và `nonvoluntary_ctxt_switches`. `stat` chứa nhiều trường dạng số theo thứ tự cố định; khi tự phân tích, cần xử lý đúng trường `comm` có thể chứa dấu cách và dấu ngoặc. `sched` cung cấp một số thống kê scheduler tùy kernel.

### Thông tin luồng

```bash
ls /proc/1234/task/
cat /proc/1234/task/1234/status
```

Thư mục `/proc/PID/task/` chứa một thư mục cho mỗi TID trong tiến trình. Có thể đọc trạng thái từng luồng để tìm luồng runnable, sleeping hoặc đang dùng CPU.

### Thông tin CPU và load average

```bash
cat /proc/stat
cat /proc/loadavg
```

`/proc/stat` cung cấp CPU time tổng thể và theo từng CPU logic, số interrupt, context switch và một số bộ đếm khác. `/proc/loadavg` hiển thị load average cùng thông tin task và PID gần nhất được cấp.

## 13. Thực hành: chụp ảnh trạng thái và theo dõi trong một khoảng thời gian

Giả sử một dịch vụ có PID `1234`. Có thể thực hiện chuỗi kiểm tra sau:

**Bước 1 — xem trạng thái tổng quan:**

```bash
ps -p 1234 -o pid,ppid,stat,ni,pri,%cpu,%mem,etime,args
```

**Bước 2 — xem các luồng:**

```bash
ps -T -p 1234 -o pid,spid,stat,psr,%cpu,comm
top -H -p 1234
```

**Bước 3 — theo dõi CPU và run queue toàn máy:**

```bash
vmstat 1
mpstat -P ALL 1
```

**Bước 4 — xem context switch của tiến trình:**

```bash
pidstat -w -p 1234 1
```

**Bước 5 — nếu task ở D hoặc nhiều I/O wait, kiểm tra I/O:**

```bash
ps -p 1234 -o pid,stat,wchan:32,etime,comm
iostat -xz 1
```

`iostat` thuộc gói `sysstat`. Các chỉ số như `await`, `r/s`, `w/s`, throughput và queue có thể giúp xác định thiết bị hoặc đường I/O có độ trễ cao. Ý nghĩa và khả năng có sẵn của một số cột phụ thuộc kernel, driver và thiết bị.

### Không kết luận từ một mẫu duy nhất

`ps` là ảnh chụp tại một thời điểm. `%CPU` của `ps` thường phản ánh CPU time tích lũy so với thời gian tồn tại của tiến trình, không phải mức sử dụng tức thời trong giây vừa qua. `top`, `pidstat` và `mpstat` lấy mẫu theo khoảng thời gian nên hữu ích hơn để xem xu hướng ngắn hạn.

Hãy thu thập nhiều mẫu trong giai đoạn có lỗi và trong giai đoạn bình thường. So sánh cùng workload, thời điểm, số CPU logic và giới hạn container. Ghi lại PID/TID, timestamp và các thay đổi triển khai để có thể nối quan sát với log ứng dụng.

## 14. Ví dụ chẩn đoán theo mẫu quan sát

| Quan sát | Giả thuyết cần kiểm tra | Bước tiếp theo |
|---|---|---|
| CPU toàn máy cao, `r` cao liên tục | Cạnh tranh CPU hoặc worker quá nhiều | Xem top CPU, per-core usage, thread count và CPU quota |
| Một lõi 100%, các lõi khác rảnh | Một luồng đơn hoặc affinity gây nút thắt | Dùng `top -H`, `pidstat -t`, kiểm tra CPU affinity |
| CPU thấp, load average cao, `b` cao | Nhiều task D chờ I/O hoặc tài nguyên kernel | Xem `ps` state/WCHAN, `iostat`, filesystem và storage |
| `%sys` cao | Chi phí kernel, system call, network, filesystem hoặc interrupt | Xem `pidstat`, `mpstat`, interrupt và profile phù hợp |
| `%steal` cao trong VM | Hypervisor chưa cấp đủ CPU vật lý | Kiểm tra host contention và giới hạn máy ảo với nhà cung cấp |
| Context switch tăng mạnh, throughput giảm | Lock contention, wakeup dày hoặc oversubscription | Xem voluntary/involuntary switches, lock profiling và số worker |
| Container CPU gần quota, throttling tăng | Cgroup giới hạn CPU | Xem `cpu.max`, `cpu.stat`, cpuset và cấu hình runtime |
| Nhiều zombie | Parent không thu thập exit status | Tìm PPID, kiểm tra vòng đời child process và xử lý parent |

Các dòng trong bảng là giả thuyết chẩn đoán, không phải kết luận tự động. Ví dụ `%sys` cao có thể đến từ nhiều nguyên nhân; cần thêm profile, trace hoặc bộ đếm để xác định chính xác.

## 15. Một số lưu ý khi đọc chỉ số

- **CPU 100%:** phải hỏi 100% của một lõi, của toàn máy hay theo quy ước chuẩn hóa của công cụ.
- **Load average:** gồm task runnable và uninterruptible; không phải CPU utilization và không chỉ đếm task đang chờ CPU.
- **D state:** thường liên quan I/O nhưng không đồng nghĩa chắc chắn thiết bị lưu trữ hỏng.
- **Zombie:** đã kết thúc, không phải task đang chiếm CPU; xử lý parent để thu thập exit status.
- **Context switch:** là hoạt động bình thường; chỉ đáng lo khi đi cùng latency, throughput hoặc tranh chấp bất thường.
- **iowait:** là cách kernel hạch toán thời gian CPU idle khi có I/O outstanding; không phải phép đo trực tiếp phần trăm thiết bị bận.
- **Container CPU:** quota/cpuset có thể giới hạn năng lực dù hệ thống hiển thị nhiều CPU logic.
- **Ảnh chụp và khoảng lấy mẫu:** các công cụ dùng cách tính và khoảng thời gian khác nhau; không so sánh trực tiếp hai số mà chưa hiểu định nghĩa.

## 16. Checklist đọc trạng thái tiến trình và CPU

Khi điều tra một tiến trình hoặc dịch vụ chậm, hãy kiểm tra theo thứ tự:

- [ ] Xác định PID, PPID, người dùng, command line và thời gian tồn tại.
- [ ] Đọc trạng thái `STAT`: task đang runnable, sleeping, D, stopped hay zombie?
- [ ] Xem số luồng và TID; có một luồng hay nhiều luồng đang chiếm CPU?
- [ ] Đo CPU user/system theo khoảng thời gian, không chỉ dựa vào một ảnh chụp.
- [ ] Xem từng CPU logic để phát hiện một lõi bị bão hòa.
- [ ] Đối chiếu load average với số CPU logic và `vmstat r/b`.
- [ ] Xem context switch voluntary/involuntary và số lần đánh thức.
- [ ] Nếu có D state hoặc iowait, kiểm tra đường I/O và WCHAN.
- [ ] Nếu chạy trong VM/container, kiểm tra steal, quota, throttling và cpuset.
- [ ] So sánh số liệu trong thời điểm bình thường và thời điểm xảy ra sự cố.
- [ ] Gắn timestamp, PID/TID và log ứng dụng để xác định nguyên nhân thay vì chỉ mô tả tương quan.

## 17. Kết nối với tiến trình, luồng và độ tin cậy hệ thống

Trạng thái tiến trình và luồng cho biết task đang thực thi hay chờ một sự kiện. CPU time cho biết năng lực xử lý đã được tiêu thụ; utilization cho biết mức bận trong một khoảng đo; load average và run queue phản ánh nhu cầu được scheduler phục vụ; context switch cho thấy mức độ thay đổi task trên CPU. Các chỉ số này bổ sung cho nhau và chỉ có ý nghĩa khi được đọc trong cùng bối cảnh workload.

Một dịch vụ có thể chậm vì CPU bão hòa, một luồng đơn bị nghẽn, lock contention, I/O chậm, container bị throttle hoặc máy ảo bị steal CPU. Bằng cách kết hợp `ps`, `top`, `vmstat`, `pidstat`, `mpstat` và `/proc`, người vận hành có thể chuyển từ câu hỏi chung “máy có chậm không?” sang câu hỏi cụ thể hơn: **task nào đang chờ, chờ điều gì, CPU nào đang bận và hàng đợi nào đang tích tụ**. Đó là nền tảng để giải thích hiệu năng và độ tin cậy của hệ thống.
