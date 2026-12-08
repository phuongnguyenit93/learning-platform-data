# Liên hệ CPU, softirq và mức sử dụng mạng khi máy bị quá tải

Một Linux gateway có 16 CPU logic, băng thông trung bình chỉ 300 Mb/s trên cổng 10 Gb/s nhưng API qua máy này thỉnh thoảng timeout. Dashboard tổng CPU hiển thị khoảng 25% nên ca trực cho rằng «CPU vẫn còn 75%, không thể nghẽn». Tuy nhiên, một CPU logic có thể đang bận gần 100% để xử lý **RX interrupts/softirq** của nhiều gói nhỏ, trong khi 15 CPU khác ít hoạt động. Ngược lại, một ứng dụng dùng 100% một CPU để mã hóa TLS có thể làm HTTP chậm **mà không có giọt packet nào bị NIC bỏ**.

Bài thuộc chương **Chẩn đoán Linux**, dịch vụ **NETWORK_TROUBLESHOOTING**: rèn quy trình khoanh vùng sự cố từ triệu chứng đến đo đạc DNS, IP, routing, TCP, TLS và HTTP bằng packet, counters và log. Mục tiêu riêng của bài là **liên hệ CPU, interrupt/softirq, khả năng xử lý packet, bộ đếm mạng và độ trễ ứng dụng theo cùng một dòng thời gian**, thay vì vội tăng socket buffers, chỉnh IRQ affinity, tắt firewall hoặc thay MTU theo phỏng đoán.

> **Phạm vi và an toàn:** Lệnh thực hành ưu tiên **chỉ đọc** trên host hoặc namespace được cấp quyền. Số liệu, thời điểm, interface `enp1s0` và IP `192.0.2.10`/`198.51.100.20` trong ví dụ là giả định; các IP này thuộc dải dành cho tài liệu, không phải endpoint thật. Không chạy load test, `stress`, thay `sysctl`, IRQ affinity, queue length, offload hay reset network interface trên production nếu không có phép, kế hoạch rollback và giám sát tác động. Pcap, stack trace và log có thể chứa metadata nhạy cảm.

## 1. Mục tiêu học tập và câu hỏi chẩn đoán

Hoàn thành bài học, người học có thể:

1. Diễn giải đúng các nhóm **%user, %system, %irq, %softirq, %iowait, %steal, %idle** và hiểu vì sao %CPU trung bình che tải lệch một core.
2. Mô tả đường **NIC → hardware IRQ/NAPI → NET_RX softirq → IP/TCP/UDP → socket → ứng dụng** và chiều truyền ra, không nhầm số lần softirq với số gói.
3. Thu dữ liệu trong **cùng cửa sổ thời gian** bằng `mpstat`/`sar`, `/proc/stat`, `/proc/softirqs`, `/proc/interrupts`, `ip -s link`, `/proc/net/softnet_stat` và log TCP.
4. Tính **bits/s, packets/s, packet size trung bình, delta drops**; phân biệt nghẽn theo packet rate với băng thông tính bằng bits/s.
5. Nhận ra **CPU imbalance, NIC RX ring/softnet backlog pressure, ứng dụng không đọc socket, cgroup CPU throttling, VM steal time** và sự khác biệt giữa chúng.
6. Ghép các biểu hiện **SYN delay, retransmissions, TCP receive window, DNS timeout, TLS/HTTP TTFB** với đúng vị trí có bằng chứng.
7. Đề xuất phép đo tiếp theo và lựa chọn can thiệp sau khi có căn cứ, không coi một bộ đếm cao là nguyên nhân chắc chắn.

Ba câu hỏi ban đầu:

- **Core hoặc nhóm tài nguyên nào đang bận?** Người dùng `user`, kernel `system`, interrupt/softirq hay CPU bị hypervisor/cgroup giới hạn?
- **NIC đang xử lý bao nhiêu byte và bao nhiêu packet mỗi giây, tại interface/queue nào?** Có counter drop/error tăng đúng thời điểm lỗi không?
- **Packet đã đến TCP stack và ứng dụng chưa?** Dựa vào capture hai phía, socket state, TCP ACK, request log và thời điểm phản hồi, không chỉ nhìn `top`.

~~~mermaid
flowchart TD
    A["Ứng dụng báo mạng chậm/timeout"] --> B["Chốt mốc thời gian, host, NIC, namespace, traffic"]
    B --> C["Đo CPU per-core + irq/softirq + steal/throttle"]
    C --> D["Đo NIC bits/s, packets/s, drops, errors theo delta"]
    D --> E["So IRQ/NAPI/NET_RX/softnet per-CPU, queue"]
    E --> F{"Chỉ dấu nổi bật ở đâu?"}
    F --> G["RX/softirq queue pressure hoặc lệch core"]
    F --> H["App CPU/GC/TLS/scheduler hoặc cgroup throttling"]
    F --> I["Mạng ngoài host, route, firewall, remote server"]
    G --> J["Capture và log theo đúng flow; thử giả thuyết"]
    H --> J
    I --> J
~~~

## 2. Hiểu đúng CPU utilization của Linux trước khi đổ lỗi cho mạng

CPU utilization là tỉ lệ thời gian CPU được hạch toán trong các trạng thái khác nhau trên một khoảng đo; cách trình bày và cộng nhóm phụ thuộc công cụ và phiên bản kernel. Đọc `top` hoặc tổng `%CPU` không thể biết ngay CPU đang bận làm gì.

| Trường thường thấy | Diễn giải | Nếu tăng, nên kiểm gì? |
| --- | --- | --- |
| **`%usr` / user** | Thời gian thực thi code user space | Process/thread CPU; serialization, encryption, JSON, compression, event loop |
| **`%sys` / system** | Thời gian kernel ở ngữ cảnh xử lý thông thường | System calls, networking, filesystem, allocator, cgroups |
| **`%irq` / hard IRQ** | Phần thời gian hard interrupts được hạch toán | Device interrupts, vectors và affinity; không tự xác định NIC |
| **`%soft` / softirq** | Phần thời gian softirq được hạch toán | NET_RX/NET_TX và các softirq khác; cần `/proc/softirqs` |
| **`%iowait`** | Idle time được hạch toán là chờ I/O trong ngữ cảnh hệ thống | Disk/storage/IO workload; **không** mặc định network RTT |
| **`%steal`** | Thời gian vCPU bị hypervisor lấy đi khi guest muốn chạy | Oversubscription/host contention của VM; xác minh hypervisor |
| **`%idle`** | Thời gian nhàn rỗi | Idle trung bình lớn có thể che một core 100% |
| **`%nice`** | User code có điều chỉnh nice level | Ưu tiên lập lịch của workload |

`top` đôi khi gộp `hi`, `si` và các tên viết tắt; `mpstat` có các cột `%irq`, `%soft` riêng. **%soft không phải %network throughput**: một softirq có thể xử lý rất nhiều packets/batch; `%system` cao cũng không mặc nhiên do network stack.

### 2.1. Vì sao 25% CPU tổng vẫn có thể nghẽn?

Nếu máy có 16 CPU logic và **một core duy nhất bận 100%**, mức CPU tổng tính trung bình đơn giản tương đương khoảng **6,25%** nếu các core khác nhàn rỗi. Nếu 4 core bận 100% và 12 core idle, tổng trung bình khoảng **25%**. Một receive queue bị dồn về một CPU, hoặc ứng dụng chỉ có một worker nhận socket, vẫn có thể bị giới hạn ở **một core**.

~~~text
Ví dụ giả định: 8 CPU logic, đo trong cùng 10 giây

CPU0  busy 100%  (softirq 74%, system 20%, user 6%)
CPU1  busy  20%
CPU2  busy  10%
CPU3  busy  10%
CPU4  busy  10%
CPU5  busy  10%
CPU6  busy  10%
CPU7  busy  10%

Average busy = (100+20+10+10+10+10+10+10)/8 = 22,5%
~~~

Máy nhìn «còn 77,5% CPU» nhưng CPU0 đã đầy. Điều cần đo tiếp là **IRQ vectors, RX queues, xử lý NET_RX, application thread affinity và packet rate**; không được kết luận một NIC queue nghẽn chỉ từ bảng CPU giả định.

### 2.2. Load average, run queue và iowait không phải băng thông

- **Load average** trên Linux có thể bao gồm tác vụ đang runnable và tác vụ ở trạng thái uninterruptible sleep (thường `D`), nên không bằng %CPU bận hay số TCP connections.
- **Run queue** dài gợi ý tasks muốn chạy nhưng chưa có CPU; cần per-CPU/process sampling và scheduler metrics.
- **`iowait`** là hạch toán thời gian CPU idle khi chờ I/O theo logic kernel, không phải biến đo trực tiếp «TCP timeout» hoặc «WAN latency».
- **`%steal`** trong VM có thể làm packet processing/ứng dụng bị trì hoãn dù user workload không tăng; cần phối hợp telemetry hypervisor.
- Với **cgroup v2**, process có thể bị quota CPU/throttling và gặp latency dù host vẫn có idle CPUs.

**Không suy từ load average cao rằng NIC đang đầy, hoặc từ `%soft` cao rằng có DDoS.** Đây là chỉ dấu cần tương quan với flow, NIC counters, pps và application logs.

## 3. Đường đi một packet RX/TX trong Linux

Trên nhiều NIC/driver Linux, đường nhận network packet thường gồm: NIC nhận frame, DMA/ring, tạo interrupt hoặc thông báo hoàn tất; driver/NAPI poll batches packets; Linux xử lý các softirq liên quan, network stack/IP/TCP/UDP, socket receive buffer và tiến trình ứng dụng. Chi tiết thay đổi theo kernel, driver, offload, virtual device, XDP/eBPF hoặc userspace datapath.

~~~mermaid
flowchart LR
    NIC["NIC RX queue / ring\nDMA descriptors"] --> IRQ["IRQ / MSI-X\ninterrupt moderation"]
    IRQ --> NAPI["NAPI poll\nbatching theo budget"]
    NAPI --> SOFT["NET_RX softirq\nhoặc ksoftirqd/threaded path"]
    SOFT --> IP["IP, TCP/UDP, GRO, filtering\nrouting/conntrack tùy host"]
    IP --> SOCK["Socket receive queue"]
    SOCK --> APP["Application thread\nrecv/read/TLS/HTTP"]
    APP --> TX["Socket send, qdisc,\nNIC TX/completions"]
~~~

### 3.1. Hardware IRQ và softirq khác nhau thế nào?

**Hardware interrupt (hard IRQ)** là tín hiệu từ thiết bị/driver để CPU nhận biết sự kiện. Network NIC hiện đại thường dùng **MSI-X** và nhiều RX/TX queues. Driver thường giảm tần suất interrupts qua **interrupt moderation/coalescing** và dùng **NAPI** để poll một batch packets. **NET_RX softirq** là cơ chế kernel thực thi nhiều công việc nhận packet ngoài hard-IRQ context; không phải **một interrupt cho mỗi packet**.

- `/proc/interrupts` thường chỉ ra interrupt vectors và số sự kiện trên từng CPU; tên như `enp1s0-TxRx-0` tùy driver.
- `/proc/softirqs` hiển thị số lượt softirq được thực thi/ghi nhận theo CPU, gồm **`NET_RX`, `NET_TX`** và những loại khác (ví dụ TIMER, SCHED, RCU).
- Một lần NET_RX softirq có thể xử lý nhiều packets; **tăng 10.000 NET_RX không nghĩa là nhận đúng 10.000 packets**.
- Một packet có thể được xử lý trong softirq ngay sau NAPI interrupt hoặc trong **`ksoftirqd/N`** khi kernel đẩy việc xử lý sang context task; driver/kernel hiện đại còn có thread NAPI và busy polling ở một số cấu hình.
- **NET_TX** có thể xử lý completions và công việc TX deferred; không suy từ NET_TX count ra TX data packets.

### 3.2. CPU dùng để network processing khác CPU của application

Giả sử gateway vừa forward packets vừa chạy TLS proxy:

- RX/TX/IP/conntrack/firewall có thể tăng kernel/softirq CPU.
- Proxy mã hóa TLS/giải mã và serialize payload có thể tăng **user CPU**; một phần kernel CPU tăng vì syscalls và socket handling.
- TCP retransmissions có thể xuất hiện do loss trên WAN, nhưng cũng do host không xử lý packets kịp vì RX queue/softnet pressure hoặc ứng dụng không đọc.
- Socket receive window = 0 có thể do **application consumer chậm**; đó không đồng nghĩa NIC RX ring đang drop.

Vì thế cần nhìn **tầng đầu tiên mất thời gian hoặc mất packet** theo phép đo: NIC ring → softnet/backlog → socket → app → remote path.

### 3.3. Ngoại lệ khiến counters không phản ánh mọi packet

- **GRO/LRO** có thể gộp multiple segments trên receive path; **TSO/GSO** có thể chia dữ liệu lớn ở send path. Host pcap có thể hiện packet sizes/counts không giống wire.
- **XDP** có thể drop/redirect packets rất sớm; **AF_XDP/DPDK** hoặc NIC offload/switchdev có thể chuyển traffic ngoài kernel TCP/IP path thông thường.
- **veth/bridge/tunnel**, container hoặc Kubernetes có thêm tầng qdisc/iptables/nftables/conntrack và nhiều interface counters.
- **Interrupt moderation** làm số hard IRQ thấp hơn nhiều so với packets; điều đó có thể là hoạt động bình thường.

Không giả định mọi packet ở line rate đều phải xuất hiện trong `/proc/softirqs` của host; **đường datapath thực tế** phải được xác minh trước khi dùng counter để suy loss.

## 4. Bộ chỉ số cần thu trong cùng một cửa sổ

Khi lỗi xảy ra 10:00:00–10:00:30, hãy thu **cùng khoảng 30 giây** (hoặc có độ phân giải 1–5 giây theo tải và chính sách) thay vì so CPU lúc cao điểm với NIC counters hôm sau.

| Lớp | Chỉ số cần ghi | Cách quan sát read-only | Điều chưa thể suy ra |
| --- | --- | --- | --- |
| **CPU host/core** | User, system, irq, softirq, iowait, steal per CPU | `mpstat -P ALL 1 5`, `top`, `/proc/stat` | Process/gateway cụ thể đã làm CPU cao |
| **Task/process** | %CPU per process/thread, run queue, context switch | `top -H`, `pidstat -t` nếu có | CPU thấp nghĩa là không bị throttled |
| **IRQ** | Counters per vector/per CPU | `cat /proc/interrupts` | Một IRQ bằng một packet |
| **Softirq** | NET_RX/NET_TX counters per CPU | `cat /proc/softirqs` | Lượt softirq bằng packet count |
| **Softnet** | Per-CPU processed/dropped/time-squeeze | `cat /proc/net/softnet_stat` | Mọi trường giống nhau ở tất cả kernel |
| **NIC** | RX/TX bytes/packets/errors/dropped | `ip -s link`, `sar -n DEV,EDEV` | RX dropped là packet loss đầu-cuối |
| **NIC driver** | RX queue misses/no buffers/ring drops | `ethtool -S` nếu hỗ trợ | Counter mọi hãng có cùng nghĩa |
| **Network transport** | TCP retransmit, listen backlog, socket queues | `ss -s`, `ss -ti`, `nstat` | Một retransmission chứng minh CPU lỗi |
| **Cgroup/VM** | CPU throttle, PSI, steal | `cpu.stat`, `cpu.pressure`, `mpstat %steal` | CPU host idle bảo container không nghẽn |
| **Ứng dụng** | Request start, TLS handshake, TTFB, errors | Client/proxy/server logs, tracing | HTTP timeout luôn do network layer |

**Ghi metadata trước khi đọc số**: hostname, kernel/iproute2, interface/ifindex, namespace/VM/container, NIC/queue count, timezone, công cụ và sampling interval. Các bộ đếm tích lũy có thể reset khi interface/driver/host restart.

## 5. Đọc CPU theo core bằng mpstat, top và /proc/stat

Các lệnh sau là **quan sát**, không tạo benchmark hoặc thay đổi CPU affinity:

~~~bash
# sysstat cung cấp mpstat trên nhiều distro, có thể không cài sẵn.
mpstat -P ALL 1 5

# Xem toàn CPU theo interval; cách in mặc định tùy sysstat version:
mpstat 1 5

# Hỗ trợ tìm process và thread đang dùng CPU:
top -H

# Nếu được cài sysstat: CPU usage của các tasks/threads được phép xem:
pidstat -t -u 1 5

# Đọc raw kernel accounting, tuyệt đối cần tính DELTA chứ không chỉ snapshot:
cat /proc/stat
~~~

Trong `mpstat -P ALL 1 5`, `ALL` thường gồm dòng tổng và từng logical CPU. Quan sát **CPU nào có `%soft`/`%irq` cao**, CPU nào có `%usr` cao và có đồng thời tăng drops/retransmission không. Một core `%soft` 80% là tín hiệu workload mạng quan trọng nhưng chưa thể biết NIC nào, protocol nào hoặc root cause nào.

### 5.1. Vì sao phải tính delta từ /proc/stat?

`/proc/stat` báo các counters thời gian CPU tích lũy (đơn vị tick/user Hz theo hệ thống), không phải phần trăm tức thời. Dòng thường bắt đầu `cpu` (tổng), `cpu0`, `cpu1`...:

~~~text
cpu  500000 250 100000 1200000 10000 500 20000 0 0 0
cpu0 90000 50 20000 160000 1000 250 12000 0 0 0
cpu1 70000 40 18000 190000 1200 100 2000 0 0 0
~~~

Các giá trị **minh họa**, không phải snapshot hoàn chỉnh của tổng CPU thực tế. Các cột tiêu biểu: `user nice system idle iowait irq softirq steal guest guest_nice` (đọc tài liệu kernel/sysstat của phiên bản). **Guest/guest_nice được tính trong user/nice trên nhiều kernel**, nên không cộng một cách mù quáng để ra tổng busy.

Với hai mốc T0/T1 cùng một CPU:

\[
\Delta T_{\mathrm{total}}=\sum \Delta(\mathrm{các\ nhóm\ thời\ gian\ không\ đếm\ trùng})
\]

\[
\% \mathrm{softirq}\ \approx\ \frac{\Delta T_{\mathrm{softirq}}}{\Delta T_{\mathrm{total}}}\times100
\]

Nếu softirq tick tăng **80**, tổng tick của CPU đó tăng **100**, thì softirq khoảng **80%** trong khoảng mẫu theo hạch toán của kernel. Không lấy `80 / (100\times\text{số core})` nếu bạn đang tính cho **một CPU**. Để tránh lỗi cộng `guest` trùng, ưu tiên `mpstat` nếu available và biết semantic.

### 5.2. Top process thấp không phủ nhận softirq pressure

Softirq có thể chạy trong ngữ cảnh kernel không được quy đầy đủ cho tiến trình user đang xem ở `top -H`. `ksoftirqd/0` cao là một manh mối, nhưng **`ksoftirqd/N` thấp không bảo đảm NET_RX không tốn CPU**: phần softirq có thể chạy ở nhiều context khác. Phối hợp `mpstat %soft`, per-CPU `NET_RX`, `/proc/interrupts` và NIC pps.

### 5.3. Busy CPU do app cũng tạo triệu chứng «mạng chậm»

Một proxy TLS có 1 process chỉ chạy một event loop có thể bão hòa `%usr` trong khi NIC vẫn nhận đầy đủ. Client đã gửi TCP data, TCP ACK có đủ nhưng HTTP TTFB tăng vì ứng dụng không xử lý kịp; `ss -ntm`/server logs có thể cho thấy queue/Recv-Q và thời gian handler. Đừng thay IRQ affinity khi bằng chứng dồn về CPU user thread/application queue.


## 6. /proc/interrupts và /proc/softirqs: CPU nào xử lý packet?

`/proc/interrupts` liệt kê bộ đếm interrupt theo CPU và vector. Trên NIC hỗ trợ nhiều RX/TX queues và MSI-X, các vectors có thể gắn với những CPU khác nhau:

~~~bash
# Xem toàn bộ hardware IRQs và tên nguồn ngắt:
cat /proc/interrupts

# Lọc một số tên NIC/driver nếu có; dòng thực phụ thuộc phần cứng:
grep -Ei 'enp1s0|virtio|ixgbe|i40e|mlx' /proc/interrupts

# NET_RX, NET_TX và softirq classes khác theo từng CPU:
cat /proc/softirqs
~~~

~~~text
Ví dụ /proc/interrupts (đã giản lược):
             CPU0      CPU1      CPU2      CPU3
 128:      120000         0         0         0   enp1s0-rx-0
 129:           0    115000         0         0   enp1s0-rx-1
 130:           0         0    113000         0   enp1s0-rx-2
 131:           0         0         0    118000   enp1s0-rx-3

Ví dụ /proc/softirqs:
             CPU0      CPU1      CPU2      CPU3
   NET_RX:  910000     44000     45000     43000
   NET_TX:   82000     13000     12000     12000
    TIMER:  360200    320300    340100    329000
~~~

**Không đọc một lần rồi so số tuyệt đối.** Interrupt và softirq counters thường là số **tích lũy**; 910.000 NET_RX của CPU0 có thể hình thành từ nhiều giờ trước. Đọc **hai snapshot trong cùng 10 giây**, tính chênh và đối chiếu `mpstat -P ALL`.

| Bộ đếm | Cách hiểu | Không được hiểu là |
| --- | --- | --- |
| **NIC IRQ vector** | Thiết bị/driver ghi số lần interrupt trên CPU | Một interrupt bằng một packet; nhiều NIC dùng interrupt moderation |
| **`NET_RX`** | Số lượt NET_RX softirq được hạch toán ở CPU | Tổng Ethernet frames hoặc TCP segments được nhận |
| **`NET_TX`** | Số lượt NET_TX softirq được hạch toán | Băng thông TX hay số gói gửi |
| **`ksoftirqd/N` CPU** | Kernel thread thực hiện công việc softirq trên CPU N | Toàn bộ softirq đều chạy trong ksoftirqd; kernel còn có context khác |
| **`%soft` theo core** | Tỷ lệ thời gian CPU hạch toán cho softirq | NIC utilization theo bps, hoặc bằng chứng root cause |

Một số NIC/vector do driver ghép RX/TX, và tên như `TxRx-0` hoặc `queue_0` không chuẩn hóa. Lượt `NET_RX` có thể bao gồm xử lý **veth/tunnel/loopback** hoặc phần software network stack trên cùng CPU. Một cơ chế **RPS/RFS** có thể khiến packet được xử lý trên CPU không trùng CPU nhận IRQ. Do đó **IRQ cao tại CPU0 và NET_RX cao tại CPU2** không nhất thiết là mâu thuẫn.

### Cách lấy hai mẫu có timestamp

~~~bash
date -Is
cat /proc/interrupts
cat /proc/softirqs
sleep 10
date -Is
cat /proc/interrupts
cat /proc/softirqs
~~~

Với một CPU, nếu NET_RX tăng 24.000 trong 10 giây thì đó là **2.400 lượt NET_RX/s theo cách đếm của kernel**. Không viết «2.400 packets/s»: một lượt softirq/NAPI có thể xử lý nhiều packets. Nếu IRQ vector biến mất, CPU được hotplug hoặc driver reset giữa hai mốc, không lấy delta trực tiếp.

### Khi nào nghi IRQ/softirq imbalance?

Giả định CPU0 có `%soft=85%`, `NET_RX` delta lớn hơn các core còn lại nhiều lần, driver cho biết RX queue0 xử lý phần lớn packets, còn queue khác hầu như không có traffic. Trong cùng cửa sổ, p99 API và RX drops tăng. Đây là **tập bằng chứng phù hợp một CPU/queue hotspot**, nhưng cần loại trừ việc một flow được hash vào một queue theo thiết kế, cgroup throttling, application serialization và packet drop ở một chặng khác.

**Không tự chỉnh IRQ affinity, tắt irqbalance hoặc đổi RSS settings** khi chưa kiểm flow distribution, NUMA, queue capacity, hệ điều hành và tác động tới toàn host.

## 7. /proc/net/softnet_stat: processed, dropped và time_squeeze

Linux công bố trạng thái softnet per CPU ở `/proc/net/softnet_stat`. Trong nhiều kernel, **ba trường đầu** (theo thứ tự) thường phản ánh `processed`, `dropped`, `time_squeeze` và được biểu diễn bằng **hexadecimal**; các trường phía sau và semantics chi tiết **thay đổi theo phiên bản kernel**.

~~~bash
# Thường mỗi dòng tương ứng một logical CPU:
cat /proc/net/softnet_stat
~~~

~~~text
Giả định các dòng đã rút gọn ba cột đầu:
000f4240 0000000a 00000014 ...
000a8c00 00000000 00000001 ...
000a1f00 00000000 00000002 ...
~~~

`000f4240` dạng hex = **1.000.000** thập phân; `0000000a` = **10**, `00000014` = **20**. Đó là **counter tích lũy**, không tự là rate. Đừng lấy con số 20 ở cột ba làm «20 packets bị mất».

| Chỉ số | Ý nghĩa thường gặp | Giới hạn khi suy luận |
| --- | --- | --- |
| **Processed** | Công việc/gói được softnet xử lý theo implementation | Không nhất thiết tương ứng 1:1 Ethernet frames hoặc application messages |
| **Dropped** | Các packet bị bỏ trong softnet/backlog theo code path được đếm | Không bao phủ mọi NIC hardware drop, firewall hoặc WAN loss |
| **Time_squeeze** | Lượt xử lý không hoàn tất hết công việc trong một budget/time slice | Tăng có thể gây processing delay, **không đồng nghĩa packet drop** |

### Ba dấu hiệu xảy ra đồng thời

~~~text
Cùng 10 giây, số liệu giả định:

CPU2:   mpstat %soft       82%
CPU2:   NET_RX delta      +24.000
CPU2:   softnet time_squeeze delta +300
CPU2:   softnet dropped delta      +120
NIC:    RX dropped delta           +90
TCP:    retransmissions delta      +70
~~~

Các counters này **khác điểm đếm và semantics**; không cộng `120+90` thành «210 packets mất». Nếu chúng đồng tăng khi latency xấu, nên kiểm **RX queue, softnet backlog, CPU scheduling và packet flow thực tế** bằng NIC driver statistics/capture. Nhưng TCP retransmission còn có thể do ACK loss, WAN congestion, capture gaps; không đủ để kết luận CPU2 đã gây ra toàn bộ 70 retransmissions.

### Nếu softnet dropped bằng 0 thì sao?

Gói vẫn có thể bị mất **trước** softnet (NIC ring/no buffer, switch), **sau** softnet (firewall/conntrack/qdisc/socket) hoặc ngoài host. Một số datapaths XDP/AF_XDP/DPDK/hardware offload không đi qua toàn bộ đường hạch toán truyền thống. Ngược lại, `time_squeeze` tăng chưa chắc gây drop; đừng mặc định đây là root cause khi ứng dụng không có vấn đề.


## 8. Mức sử dụng mạng: bps không phải pps

Để hiểu NIC và CPU có quá tải, cần đo **hai đại lượng khác nhau**:

- **Bits per second (bps):** lượng data/bit nhận hoặc gửi theo thời gian. Dùng để so với link capacity, lưu ý Ethernet framing, preamble, interframe gap, encapsulation và offload có thể không được các counters ở host hạch toán giống wire line rate.
- **Packets per second (pps):** số packet được đếm trong một giây. Nhiều thao tác nhận/gửi, firewall, conntrack, routing và socket handling có chi phí **theo packet** nên CPU/queue có thể đầy trước khi bps tới mức danh định.

### 8.1. Ví dụ 400.000 pps nhưng chỉ khoảng 410 Mb/s

Giả sử 400.000 packets mỗi giây, kích thước được tính theo một bộ đếm của interface trung bình **128 byte/packet**:

\[
400\,000\ \mathrm{packet/s}\times128\ \mathrm{byte/packet}\times8
=409\,600\,000\ \mathrm{bit/s}=409.6\ \mathrm{Mb/s}
\]

Đường 10 Gb/s mới dùng khoảng **4,1% công suất theo bps giả định**, nhưng **400.000 pps** vẫn có thể tạo pressure trên CPU/RX queue tùy NIC, driver, offload, flow distribution và số lớp xử lý. «Cổng 10 Gb chỉ dùng 4%» **không bác bỏ** bottleneck ở packet processing.

Đừng coi 128 byte trung bình theo counter là kích thước on-wire chính xác: wire còn framing overhead, còn GRO/GSO có thể làm số packets kernel khác với wire frames.

### 8.2. Tính delta và rate từ ip -s link

~~~bash
# Hai mẫu đọc-only trên cùng NIC/namespace:
date -Is
ip -s link show dev enp1s0
sleep 10
date -Is
ip -s link show dev enp1s0
~~~

Ví dụ từ hai mẫu trong 10 giây, Δ RX bytes = **64.000.000 byte**, Δ RX packets = **500.000**:

\[
\mathrm{RX\ bps}=\frac{64\,000\,000\times8}{10}
=51\,200\,000\ \mathrm{bit/s}=51.2\ \mathrm{Mb/s}
\]

\[
\mathrm{RX\ pps}=\frac{500\,000}{10}=50\,000\ \mathrm{packets/s}
\]

\[
\mathrm{Average\ counted\ size}
=\frac{64\,000\,000}{500\,000}=128\ \mathrm{B/packet}
\]

Đây là **trung bình trong 10 giây**, có thể che một microburst 200 ms khiến RX ring đầy. Nếu ứng dụng timeout chỉ trong những bursts ngắn, cân nhắc telemetry độ phân giải cao hơn theo khả năng và overhead cho phép. **Không tính trực tiếp loss rate của dịch vụ** từ `RX dropped / RX packets` vì các counters có thể hạch toán ở những điểm khác nhau và gồm nhiều flow.

### 8.3. sar: bps, pps, error/drop theo interval

Nếu `sysstat` đã cài sẵn:

~~~bash
# Lấy mẫu 5 lần, mỗi lần một giây:
sar -n DEV 1 5
sar -n EDEV 1 5

# Một số phiên bản cho phép chọn cả hai nhóm trong một lệnh:
sar -n DEV,EDEV 1 5

# Để xem CPU per-core cùng loại cửa sổ:
mpstat -P ALL 1 5
~~~

`sar -n DEV` thường có `rxpck/s`, `txpck/s`, `rxkB/s`, `txkB/s`, `%ifutil` (tùy phiên bản). `%ifutil` so throughput với link speed mà công cụ biết được, **không phản ánh giới hạn pps hoặc CPU**; nó cũng có thể thiếu ý nghĩa trên interface ảo. `sar -n EDEV` có thể có `rxerr/s`, `txerr/s`, `rxdrop/s`, `txdrop/s` theo khả năng nền tảng. Không dùng một snapshot `sar` ở interface sai rồi kết luận toàn host không có pressure.

## 9. NIC RX queues, RSS/RPS/RFS, IRQ affinity và NUMA

Phân phối packets lên nhiều queues/cores là cơ chế tăng khả năng xử lý, nhưng sự phân phối không phù hợp có thể làm **một CPU đầy khi host vẫn nhiều CPU rảnh**. Các thuật ngữ quan trọng:

| Cơ chế | Chức năng | Điểm cần lưu ý |
| --- | --- | --- |
| **RSS (Receive Side Scaling)** | NIC hash flow để phân phối RX queues theo policy hardware | Một flow thường đi cùng queue để giảm reordering; không tự chia một flow lên mọi core |
| **MSI-X / IRQ affinity** | Gắn interrupt vectors lên CPU/nhóm CPU | CPU nhận IRQ không nhất thiết xử lý tất cả phần mềm network |
| **RPS** | Phân phối RX processing thêm trên phần mềm | Có overhead; không tự tốt hơn RSS |
| **RFS** | Hỗ trợ đưa xử lý flow gần CPU của application consumer | Cần xem locality và kernel/config cụ thể |
| **XPS** | Hỗ trợ chọn TX queue dựa trên CPU/flow | Không trực tiếp xử lý RX backlog |
| **irqbalance** | Service tự quản lý phân phối IRQ trên nhiều hệ thống | Thay affinity thủ công có thể xung đột chính sách |
| **NAPI budget / interrupt coalescing** | Gom và giới hạn công việc mỗi lượt để tiết kiệm interrupt CPU | Tradeoff throughput/latency; thay vô căn cứ có thể tăng jitter |
| **NUMA** | CPU/memory/NIC có locality vật lý khác nhau | Cross-NUMA memory và IRQ placement có thể tăng chi phí |

### 9.1. Quan sát queue count, RSS, driver counters

~~~bash
# Đọc channel count và giới hạn hỗ trợ nếu driver cho phép:
ethtool -l enp1s0

# RSS hash/indirection table nếu NIC hỗ trợ:
ethtool -x enp1s0

# Đọc thống kê chi tiết từng queue theo driver:
ethtool -S enp1s0

# Đối chiếu IRQ vector và CPU:
cat /proc/interrupts

# Đọc affinity một IRQ đã xác minh thuộc NIC:
# 128 là số IRQ minh họa; thay theo /proc/interrupts thật.
cat /proc/irq/128/smp_affinity_list
~~~

`ethtool -l`, `-x` hoặc một số counters có thể trả `Operation not supported` trên virtual NIC/driver; đó không tự là lỗi NIC. Những tên như `rx_queue_0_drops`, `rx_no_buffer_count` hoặc `rx_missed_errors` **không được chuẩn hóa thống nhất giữa hãng** và không nhất thiết bằng `ip RX dropped`.

### 9.2. Mẫu một RX queue quá tải

~~~text
Ví dụ giả định cùng 15 giây:
  CPU0          %soft=88%; NET_RX delta rất cao
  CPU1..CPU7    %idle>70%
  NIC RX queue0 rx_packets tăng nhanh, rx_drops cũng tăng
  NIC RX queue1..7 nhận ít packets, không có drops
  API           p99 latency và TCP retransmissions tăng cùng kỳ
~~~

Đây là **tập chỉ báo đáng điều tra**: queue0 có thể là điểm nóng do RSS hash, lưu lượng một flow, filter rules, IRQ affinity, NUMA hoặc ứng dụng receiver thread. Nhưng chưa được khẳng định root cause nếu không kiểm **flow distribution, kernel/driver counters, capture hai chặng và các nguồn CPU khác**. Với một flow TCP, việc giữ nguyên queue có thể là hành vi đúng của RSS; tăng queue count không tự phân phối một flow.

### 9.3. Vì sao không chỉnh cấu hình ngay?

Tăng RX ring, bật RPS, đổi IRQ affinity, NAPI budget, interrupt coalescing, NUMA pinning hoặc offload có thể giảm drop nhưng tăng CPU, tăng memory/latency hoặc ảnh hưởng flow khác. Trước thay đổi cần **baseline per-core, queue statistics, bps/pps, TCP RTT/retransmissions, p95/p99**, phương án rollback và quyền phê duyệt. Bài này chỉ hướng dẫn **đo, không áp cấu hình**.

## 10. Nhận diện drops ở những tầng khác nhau

Một Linux host có thể bỏ packet ở nhiều chặng; xem «drop count tăng» chưa đủ để biết gói đi đến đâu.

~~~mermaid
flowchart LR
    A["NIC physical RX / DMA ring"] --> B["Driver / XDP / NAPI"]
    B --> C["Softnet backlog / NET_RX"]
    C --> D["IP routing, firewall, conntrack"]
    D --> E["TCP/UDP socket queues"]
    E --> F["Application handler / TLS"]
    A -. "RX missed / no buffer" .-> M["Driver stats"]
    C -. "softnet dropped/time_squeeze" .-> N["softnet_stat"]
    D -. "netfilter policy drop" .-> O["Firewall logs/counters"]
    E -. "socket/backlog memory drop" .-> P["ss, nstat, transport counters"]
~~~

| Tầng khả dĩ | Chỉ dấu quan sát | Không chứng minh ngay |
| --- | --- | --- |
| **NIC/ring** | `ethtool -S` có queue missed/no buffer/drop tăng | Gói của một API cụ thể bị mất, khi chưa ghép flow |
| **Softnet** | Per-CPU `softnet dropped` hoặc `time_squeeze` tăng | NIC hỏng hoặc WAN drop |
| **IP/firewall** | Counter ACL/conntrack drop, route, policy logs | CPU cao là nguyên nhân chặn; có thể là intentional deny |
| **Socket receive** | `ss` Recv-Q, transport backlog drops, socket memory | Ứng dụng sai nếu chưa kiểm consumer và limits |
| **Transmit qdisc** | `tc -s qdisc show dev ...` nếu có quyền đọc | Mọi qdisc drop là mất gói trên dây |
| **Remote path** | Client TX bình thường, remote không thấy packet | Host network stack chắc khỏe; cần đo ở hop tiếp theo |

### 10.1. Những bộ đếm kernel có thể hỗ trợ phân biệt

~~~bash
# Thống kê TCP/IP của kernel: -a hiển thị cả counters bằng 0 ở một số bản:
nstat -az

# Thống kê socket tóm tắt:
ss -s

# TCP sockets, queue và thông tin congestion/retransmit nếu kernel hiển thị:
ss -tin

# Trạng thái qdisc read-only:
tc -s qdisc show dev enp1s0

# Một bộ đếm /proc/net/dev có thể đối chiếu với ip -s link:
cat /proc/net/dev
~~~

`nstat` thường có counters như `TcpRetransSegs`, `TcpExtListenOverflows`, `TcpExtListenDrops`, `TcpExtTCPBacklogDrop` tùy kernel/tool. **Không coi tên counter là bảo đảm mọi kernel đều triển khai giống nhau.** `nstat` có thể có hành vi mặc định dựa trên baseline nội bộ; khi cần đo tăng/giảm, chụp **hai mốc rõ ràng và đối chiếu semantics của phiên bản**. `ss -tin` hiển thị thông tin của TCP sockets; với socket của process khác, metadata có thể bị giới hạn quyền.

### 10.2. Softnet không bằng firewall policy và không bằng TCP retransmit

Giả sử `softnet dropped` không tăng nhưng `nftables`/iptables counter của một rule DROP tăng đúng flow: nhiều khả năng packet **đã qua một số giai đoạn receive** rồi bị policy lọc. Nếu `TcpRetransSegs` tăng nhưng NIC/softnet errors không tăng, có thể do **loss hoặc delayed ACK ở ngoài host**, không chứng minh mạng hoàn hảo hay CPU lỗi. Ngược lại, nếu receiver `ss` báo Recv-Q lớn và TCP zero-window, ứng dụng có thể không đọc kịp dù network packets được ACK tại TCP.

**Không cộng số `RX dropped + softnet dropped + TcpExtTCPBacklogDrop` thành tổng mất gói**: các counters có phạm vi và điều kiện khác nhau, có thể chồng lấn hoặc không cùng flow. Cần xác minh theo **pipeline và mốc thời gian**.


## 11. Container, cgroup CPU throttling và VM steal: «host còn CPU» chưa đủ

Trong môi trường container, Kubernetes hoặc VM, CPU usage ở **host** và CPU mà một workload **thực được quyền sử dụng** có thể khác nhau. Nếu một pod được quota 1 CPU nhưng có bốn luồng xử lý packet/TLS đồng thời, pod có thể bị throttled dù host có 24 core idle. Trong VM, `%steal` có thể tăng do hypervisor không cấp vCPU đúng lúc.

### 11.1. Cgroup v2: giới hạn quota và số lần bị throttle

Đầu tiên xác định process thật và cgroup mà process đang thuộc về. Dữ kiện của shell hiện tại chưa chắc là dữ kiện của service đang điều tra:

~~~bash
# Cgroup của shell hiện tại:
cat /proc/self/cgroup

# Với một PID đã xác minh thuộc ứng dụng được phép xem:
PID=12345
cat "/proc/$PID/cgroup"

# Trên hệ thống cgroup v2, đường dưới đây chỉ là ví dụ.
# Nếu đúng mount/cgroup của đối tượng, đọc CPU quota và counters:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
~~~

Trên cgroup v2, `cpu.max` có thể chứa `max 100000` (không giới hạn quota CFS theo trường đó), hoặc `100000 100000` (quota 100.000 µs trên period 100.000 µs, tương đương **1 CPU khả dụng trung bình** theo giới hạn). Đó là ví dụ đơn giản; cpuset, systemd slices, CPU pinning và throttling của cấp cha còn ảnh hưởng quyền sử dụng CPU. **Không lấy kết quả `/sys/fs/cgroup/cpu.stat` trên cgroup root rồi khẳng định đó là số của service** nếu PID thuộc một cgroup con.

Ví dụ hai mẫu `cpu.stat` giả định:

~~~text
T0: nr_periods=1000 nr_throttled=200 throttled_usec=48000000
T1: nr_periods=1200 nr_throttled=270 throttled_usec=63000000

Delta:
  nr_periods       +200
  nr_throttled      +70
  throttled_usec +15,000,000
~~~

**70/200 = 35% periods có sự kiện throttling** trong khoảng mẫu, nếu cách đếm và cgroup cùng ngữ cảnh; **không được diễn giải là «mất 35% CPU»**. `throttled_usec` là thời gian throttling hạch toán, không nhất thiết có thể chia trực tiếp cho wall-clock interval thành phần trăm CPU bị mất trên mọi cách đo. Phải so **latency p95/p99 và nr_throttled/throttled_usec tăng đúng lúc**, quota thực, số threads và các giới hạn phía parent/host.

### 11.2. CPU Pressure Stall Information (PSI)

Nếu kernel hỗ trợ PSI:
 
~~~bash
# CPU pressure toàn host:
cat /proc/pressure/cpu

# CPU pressure của cgroup v2 mục tiêu, nếu được hỗ trợ:
cat /sys/fs/cgroup/cpu.pressure
~~~

`some avg10`/`avg60`/`avg300` mô tả tỉ lệ thời gian trong các cửa sổ tương ứng có **ít nhất một task bị stalled vì chờ CPU** theo semantics PSI; `total` là bộ đếm thời gian tích lũy. Một số dạng `full` có thể không khả dụng hoặc mang ý nghĩa khác tùy phạm vi kernel/cgroup, vì vậy đọc tài liệu đúng bản. PSI giúp phát hiện **CPU contention**, không chứng minh có NIC packet drop hay Internet chậm.

### 11.3. VM steal time khác softirq pressure

Nếu `mpstat` báo `%steal` cao trong thời điểm packet latency tăng, guest vCPU có thể đang bị hypervisor trì hoãn. Cần so **host hypervisor scheduler/oversubscription**, vNIC queue drops, guest softirq, process latency và request logs. `%steal=0` cũng không chứng minh vNIC/hypervisor không có bottleneck: một số nền tảng không cung cấp metric giống nhau.

### 11.4. Khi namespace/netdevice của container gây nhầm

Một pod có thể thấy `eth0` là **veth trong container**, còn host có `veth...`/bridge và NIC vật lý khác. Các interface có **cùng tên `eth0`** trong nhiều network namespaces là đối tượng khác nhau; các counters không tự là một tập số đếm duy nhất.

- CPU cgroup throttling có thể làm ứng dụng **không đọc socket kịp** → Recv-Q tăng, receiver advertised window giảm.
- IRQ/NAPI RX processing thường xảy ra trong phần **host networking** của datapath, nên một pod có CPU sử dụng thấp không loại trừ bottleneck ở host softirq.
- Service mesh sidecar có thể terminate/re-originate TCP/TLS, tạo **hai TCP connections** và một nguồn CPU/latency riêng.
- `ip -s link` trong pod và NIC host đo các đoạn khác nhau của đường packet; không trừ thẳng packets của hai interface để tính loss.

## 12. Khi CPU chậm làm TCP, TLS và HTTP chậm: quan sát đúng giai đoạn

Cùng một thông báo `timeout` có thể xuất hiện ở nhiều lớp. Cần xác định **packet đã tới chặng nào và có được xử lý không**.

| Giai đoạn | Triệu chứng | Đo nào giúp tách nguyên nhân? |
| --- | --- | --- |
| **TCP connect** | Client SYN retransmit hoặc connect chậm | Capture SYN/SYN-ACK hai phía, listen backlog, CPU/softirq host nhận |
| **TLS handshake** | TCP established nhưng TLS timeout | Packet có đến socket, TLS worker CPU, crypto CPU, certificate/proxy logs |
| **HTTP TTFB** | TCP/TLS hoàn tất, response đầu chậm | Server request arrival/handler queue, CPU user, downstream dependency, proxy buffering |
| **HTTP body lớn** | DATA retransmit/zero-window hoặc throughput thấp | TCP ACK/retransmit, Recv-Q/Send-Q, receive window, queue drops, path MTU |
| **DNS** | Query chậm trước TCP SYN | DNS timing, resolver CPU/socket, UDP/TCP DNS responses, không suy từ HTTP riêng |
| **gRPC deadline** | RPC hết deadline nhưng TCP connection còn sống | gRPC request/stream ID, server execution, client deadline, HTTP/2 flow control |
| **QUIC/HTTP3** | UDP/443 loss/delay hoặc handshake chưa hoàn tất | QUIC endpoint logs, UDP captures, NIC/softnet, không dùng TCP SYN làm mốc |

### 12.1. SYN backlog và listen backlog pressure

Nếu một server nhận nhiều TCP SYN nhưng không tiếp nhận kết nối đủ nhanh, các hàng đợi và cơ chế TCP listen/SYN handling có thể bị áp lực. `nstat` trên kernel phù hợp có thể có `TcpExtListenOverflows`, `TcpExtListenDrops`, `TcpExtSyncookiesSent` và các counters liên quan. Đây là **hướng điều tra**, không mặc định tăng `net.core.somaxconn` là giải pháp:

~~~bash
# Xem listen sockets, backlog state (cách hiển thị theo bản ss):
ss -lnt

# Xem TCP summary và transport counters:
ss -s
nstat -az

# Xem traffic TCP ở một interface/đích được phép:
sudo tcpdump -ni enp1s0 -s 160 -c 120 \
  'host 198.51.100.20 and tcp port 443'
~~~

`ss -lnt` thường hiển thị `Recv-Q/Send-Q` có ý nghĩa riêng cho **listening sockets**, khác với Recv-Q/Send-Q của **established sockets**. Không diễn giải hàng đợi listen như «ứng dụng chưa đọc 5 MB HTTP body». Đối chiếu CPU worker, per-core softirq, accept rate, SYN/SYN-ACK timeline, kernel counters và log proxy.

### 12.2. TCP zero window không phải bằng chứng NIC drop

Nếu receiver **không đọc** dữ liệu nhanh, TCP receive buffer đầy và bên nhận có thể quảng bá **zero window**. Sender tạm dừng truyền DATA và dùng probes tùy TCP stack. Khi đó `ss -tinm` hoặc Wireshark có thể cho thấy **Recv-Q lớn/zero-window events**, trong khi `ip RX errors` hoặc softnet drops **không tăng**. Hướng điều tra là **process CPU, cgroup throttle, thread pool, lock, GC, disk/database wait**, không nhất thiết tăng RX ring.

Ngược lại, nếu NIC queue drops tăng, TCP retransmissions và server chưa thấy DATA gốc, ứng dụng chưa đọc kịp không phải giả thuyết đầu tiên. Đừng gộp «TCP flow-control stall» với «IP packet loss».

### 12.3. CPU TLS crypto hoặc ứng dụng có thể là nút cổ chai

Với HTTPS proxy mã hóa/giải mã nhiều kết nối, CPU user có thể tăng do TLS cipher/serialization, còn kernel/softirq CPU vừa phải. Một số TLS stacks/accelerations chạy ở các context khác, nên quan sát `top -H`, `pidstat -t -u`, server/proxy metrics và TLS handshake times. **Một CPU core đầy** trong event loop có thể làm TTFB tăng trong khi per-NIC bps chỉ vài phần trăm link speed.

Khi TLS handshake lỗi, không suy do CPU nếu log báo `certificate verify failed`, `unknown ca`, SNI/ALPN mismatch; đây là những nhóm lỗi độc lập. Tương tự, HTTP `503` có thể do upstream/unready hoặc queue admission policy dù kernel RX không drop.

### 12.4. TCP retransmission không trực tiếp chứng minh CPU quá tải

`TcpRetransSegs` tăng có thể do packet DATA/ACK mất, reordering hoặc TCP recovery. Để khẳng định host RX processing làm mất packet, cần:
 
1. Capture sender có original DATA và retransmit đúng Seq/Len.
2. Đối chiếu receiver ingress và ACK, nếu có thể capture gần receiver.
3. NIC queue/softnet drop counters tại receiver tăng **đúng lúc packet không đến stack**.
4. CPU per-core/IRQ/softirq/queue metrics khớp với hiện tượng.
5. Loại trừ drop ở firewall, WAN, NAT/conntrack, PMTU, application overload và capture artifact.

**Không đếm `tcp.analysis.retransmission` trong một merged multi-point capture làm tỷ lệ loss**, vì cùng packet có thể xuất hiện tại nhiều điểm, và Wireshark heuristics còn phụ thuộc capture completeness/offload.

## 13. Dựng timeline để liên hệ CPU, mạng và ứng dụng

Giả sử một API bị p99 chậm từ 12:00:00 đến 12:00:20. Thu các mẫu ở **cùng host/clock/timezone**, ước lượng nếu cần và so các điểm theo cùng cửa sổ 2 giây:

| Mốc giả định | CPU/softirq | NIC/softnet | TCP/ứng dụng | Suy luận hợp lý |
| --- | --- | --- | --- | --- |
| **11:59:58** | CPU0 %soft 8% | RX 30 kpps, drops không tăng | p99 35 ms | Baseline |
| **12:00:00** | CPU0 %soft 76% | RX 210 kpps, time_squeeze tăng | p99 90 ms | Bắt đầu liên hệ tải RX/softirq với latency |
| **12:00:02** | CPU0 %soft 95% | Queue0 drops và softnet dropped tăng | p99 900 ms, retrans tăng | Nghi RX processing/queue bottleneck, cần packet evidence |
| **12:00:04** | CPU0 %soft 98% | RX 250 kpps, drops tiếp tục | SYN-ACK chậm/timeout | Có thể host không xử lý packet đủ nhanh |
| **12:00:12** | CPU0 %soft 20% | RX 45 kpps, drops dừng | p99 giảm 45 ms | Tải giảm cùng triệu chứng phục hồi |
| **12:00:20** | CPU0 %soft 7% | RX 30 kpps | p99 35 ms | Trở lại baseline |

Bảng trên là **mẫu giả định minh họa**, không phải bằng chứng từ máy thật. Cùng thời điểm và cùng hướng biến thiên tạo **một giả thuyết mạnh hơn** so với ảnh chụp đơn lẻ, nhưng chưa chứng minh duy nhất CPU0 là root cause. Tải cao có thể đồng thời làm bão hòa **upstream, remote firewall hoặc server**, còn CPU0 cao chỉ là một biểu hiện.

### 13.1. Dùng packet capture để phân biệt xử lý chậm và transit chậm

Một bài đo liên hoàn có thể dùng:

~~~text
Client -> Gateway/NIC ingress -> Softnet -> TCP socket -> App handler
                                            -> Response -> NIC egress -> Client
~~~

Quan sát thêm capture near client, ingress server và socket/app log:

- **SYN không tới NIC receiver:** ưu tiên kiểm route/firewall/WAN trước khi quy lỗi softirq receiver.
- **SYN tới NIC receiver nhưng kernel/server không phản hồi đúng lúc:** kiểm NIC/softnet/drop/listen queue và CPU.
- **TCP handshake nhanh, DATA đã ACK nhưng HTTP handler bắt đầu muộn:** kiểm app scheduling/cgroup/worker queue/TLS.
- **Server gửi DATA sớm nhưng client nhận muộn:** kiểm TX/qdisc, NIC egress, WAN/return path, TCP ACK/loss.
- **Server trả TCP ACK sớm** không chứng minh ứng dụng đã đọc/commit request; kiểm log và HTTP/gRPC status đúng transaction.

### 13.2. Đồng hồ nhiều máy và thiết bị capture

Nếu client, gateway và server có **clock offset/drift**, đừng trừ raw timestamps của hai máy khác nhau để suy latency một chiều. Dùng NTP/PTP status hoặc đo offset bằng packet pairs/anchors; ghi error bounds. Với NIC host capture, TSO/GRO có thể làm packet lengths và timestamps khác điểm switch tap; không gọi đó là mất packet khi chưa kiểm offload/capture completeness.

### 13.3. Bảng ghi dữ kiện nên có cột nguồn

| Event | Thời gian, múi giờ | Host/interface/CPU | Metric/packet | Đã chứng minh? |
| --- | --- | --- | --- | --- |
| E1 | `12:00:02.000+07:00` | server CPU0 | `%soft=95%` trong mẫu 2s | CPU0 rất bận theo hạch toán |
| E2 | `12:00:02.000+07:00` | NIC queue0 | RX drops delta +120 trong 2s | Driver báo drop ở queue0 |
| E3 | `12:00:02.100+07:00` | client | TCP SYN retransmitted | Client gửi lại SYN |
| E4 | `12:00:02.115+07:00` | server NIC | Original SYN chưa có trong capture | Chưa đủ để khẳng định bị drop |
| E5 | `12:00:03.000+07:00` | API logs | p99 request 900 ms | Ứng dụng phản hồi chậm theo metric |

Cột E4 chỉ là **không quan sát thấy**; muốn kết luận drop tại queue0 cần đối chiếu đúng flow, gói thực ở phía trước queue, capture filter, SPAN drops và sự tương ứng với driver counter.


## 14. Tám tình huống thực hành: từ cùng triệu chứng đến nguyên nhân khác nhau

### Ca A — 10 Gb/s chưa đầy nhưng CPU0/NET_RX quá tải vì packet nhỏ

**Triệu chứng giả định:** host Linux dùng NIC 10 Gb/s làm gateway, throughput trung bình 400 Mb/s, nhưng TCP connect timeout tăng khi dịch vụ IoT gửi hàng trăm nghìn packets nhỏ/giây.

**Bằng chứng:** `sar -n DEV` ghi RX ~380.000 pps, `mpstat -P ALL` cho CPU0 `%soft` 94%; IRQ và `NET_RX` deltas tập trung ở CPU0; driver queue0 drops tăng đúng lúc; CPU khác còn idle. Capture phía trước NIC có packets mà phía sau pipeline không thấy, kết hợp drop counters hợp lý.

**Diễn giải:** áp lực **packet processing một queue/core** khả dĩ hơn saturation theo bps. Nhưng cần kiểm traffic distribution, RSS policy, một hay nhiều flows, firewall conntrack/XDP và nguồn loss khác. Nếu queue0 chứa toàn bộ một flow theo RSS, tăng số RX queues không tự phân tán flow đó.

**Không nên làm:** tăng MTU/tắt firewall/IRQ affinity tùy hứng. Phép thử kế là đo có kiểm soát từng loại packet/flow và queue, rồi đánh giá tuning có phê duyệt.

### Ca B — TLS proxy CPU user 100%, kernel không có RX drops

**Triệu chứng giả định:** TLS gateway trả HTTP TTFB chậm dù `ip -s link` không có RX/TX error/drop tăng, NET_RX và `%soft` bình thường.

**Bằng chứng:** một thread proxy `%usr≈100%` trên một CPU, `pidstat -t -u` xác nhận, queue requests của app tăng; capture thấy TCP handshake và ACK của server đúng kỳ, nhưng proxy bắt đầu trả TLS application data chậm.

**Diễn giải:** nút cổ chai có thể là **TLS CPU, serialization, crypto, single-thread event loop hoặc lock contention**. Cần application CPU profiling/logs, TLS request rate, queue latency và dependencies; không phải NIC RX ring hay PMTU theo chứng cứ hiện có.

**Không nên làm:** thay IRQ distribution để «chia tải» một user thread; cũng không nên tắt TLS verification để giảm CPU.

### Ca C — Kubernetes pod bị CPU quota throttling khi node còn rảnh

**Triệu chứng giả định:** host `mpstat` còn 65% CPU idle. Một pod proxy bị chậm khi traffic tăng, nhưng process trong pod không luôn thấy CPU cao.

**Bằng chứng:** đúng cgroup v2 của pod có `cpu.max` giới hạn 1 CPU, `nr_throttled` tăng trong các control periods và `cpu.pressure` tăng đồng thời p99 latency. TCP Recv-Q tăng, không có RX/softnet drops rõ ràng trên NIC host.

**Diễn giải:** ứng dụng **không được scheduler cấp đủ CPU theo quota** mặc dù host còn idle. Cần xem CPU quota/requests, worker concurrency, parent cgroup, event loop và workload; cân nhắc điều chỉnh resources/scheduling theo quyền, chứ không thay RX ring.

**Điểm phân biệt:** chỉ số throttling cần là **cgroup thực của process**, không phải `/sys/fs/cgroup/cpu.stat` của một namespace khác.

### Ca D — VM vCPU bị steal, guest softirq trễ

**Triệu chứng giả định:** một VM chạy reverse proxy bị request latency spike cùng lúc host hypervisor có tải cao. Guest `top` thấy `%st` lên 25%, `%soft` đôi khi tăng; NIC throughput không đáng kể.

**Bằng chứng:** `mpstat` guest ghi `%steal` cao đúng khung thời gian, hypervisor telemetry cho thấy vCPU scheduling delay, proxy HTTP queue/RTT biến động; không tìm được NIC RX drops tương ứng.

**Diễn giải:** có thể do **CPU contention ở hypervisor** làm guest không xử lý sockets/softirq đúng giờ. Phải kiểm host scheduling/oversubscription và vNIC queues, chứ không tăng TCP timeout như giải pháp gốc. Không coi `%steal` là network packet loss trực tiếp.

### Ca E — NET_RX time_squeeze tăng nhưng chưa có drop

**Triệu chứng giả định:** khi UDP telemetry burst, `time_squeeze` của CPU3 tăng 500 trong 5 giây, `softnet dropped` vẫn 0, API UDP jitter cao nhưng chưa chứng minh mất datagram.

**Diễn giải:** cơ chế processing có thể phải **tiếp tục công việc ở lượt sau**, làm tăng latency; bản thân time_squeeze **không đếm packet mất**. Đo thời gian nhận UDP ở socket/ứng dụng, NIC pps/queue, packet capture và scheduler delays. Nếu capture thấy tất cả datagrams tới, điều tra jitter/queue thay vì báo «500 packet lost».

### Ca F — TCP zero window do receiver không đọc, không phải NIC lỗi

**Triệu chứng giả định:** client upload data; server trả TCP ACK và rồi quảng bá receive window zero, throughput ngừng. NIC RX errors/drops không tăng. `ss` trên server hiển thị Recv-Q rất cao; process bị GC pause hoặc cgroup throttled.

**Diễn giải:** cần kiểm **receiver app consumption**, thread scheduling, GC/DB and socket buffer. TCP nhận byte vào kernel chưa có nghĩa handler xử lý; khi receive buffer đầy, flow control bảo sender dừng. Không kết luận firewall drop hoặc thiếu link capacity chỉ vì client timeout.

### Ca G — TX qdisc drops tăng dù CPU/NET_RX bình thường

**Triệu chứng giả định:** upload outbound có mất packets; `tc -s qdisc show` trên egress interface ghi `drops` delta tăng, trong khi RX/softnet counters không tăng. NIC TX packets tăng nhưng client vẫn có retransmissions.

**Diễn giải:** nghi **TX queueing/shaping/policy** tại host hoặc egress path, không phải RX softirq. Cần phân biệt intentional policing với congestion, qdisc loại gì, traffic shaping budget, sender packet rate và capture ingress/egress. Không tăng TX queue length vô điều kiện; có thể chỉ làm queue latency cao hơn.

### Ca H — Host network counters tốt nhưng remote WAN đang drop

**Triệu chứng giả định:** phía sender Linux có CPU rảnh, `NET_RX` bình thường, `ip -s link` không tăng errors/drops. TCP retransmissions tăng khi gọi một API xa. Gateway WAN counters và remote captures cho thấy loss trên một tuyến nhà mạng.

**Diễn giải:** host counters bình thường **không chứng minh end-to-end path tốt**. Đối chiếu TCP seq/ACK và cùng packet qua gateway/remote hop; khoanh vùng WAN, routing bất đối xứng, MTU/firewall hoặc upstream congestion. Không tinh chỉnh kernel CPU hay softnet khi bằng chứng chưa hướng tới host.

## 15. Cây quyết định chẩn đoán CPU–softirq–network

~~~mermaid
flowchart TD
    A["Network/API timeout trên Linux"] --> B["Chốt host/namespace/flow và cửa sổ lỗi"]
    B --> C["mpstat -P ALL, top/pidstat, cgroup/VM CPU metrics"]
    C --> D{"Core bận softirq/IRQ hay user/steal/throttle?"}
    D -- "softirq/IRQ" --> E["/proc/softirqs, /proc/interrupts,\nsoftnet_stat, NIC queues"]
    D -- "user CPU" --> F["Process threads, TLS/app queues,\nGC/handler logs"]
    D -- "steal/throttling" --> G["Hypervisor, cpu.stat, PSI,\nquota and parent cgroup"]
    D -- "Không có dấu hiệu" --> H["Route, firewall, WAN,\nremote server, DNS/TLS/HTTP"]
    E --> I["ip -s link, sar -n DEV/EDEV,\nethtool -S, bps + pps"]
    I --> J{"Drops/time_squeeze/queue pressure tăng cùng lỗi?"}
    J -- "Có" --> K["Đối chiếu RX queues/flow và packet capture hai phía"]
    J -- "Không" --> L["Kiểm UDP/TCP socket, qdisc,\napplication processing và ngoài host"]
    F --> M["Đo request/TLS stages và socket backlog"]
    G --> M
    H --> M
    K --> N["Kiểm phản chứng, topology và counter semantics"]
    L --> N
    M --> N
    N --> O["Thay đổi có phê duyệt + rollback;\nđo p99 và drops sau xử lý"]
~~~

### Trình tự 12 bước cho một ca thật

1. **Định danh sự cố**: host, interface, network namespace/VM/container, ứng dụng, hostname/IP, TCP/UDP port, trạng thái HTTP/gRPC và thời điểm có timezone.
2. **Ghi topology và đường đi**: NIC/bridge/veth/bond/VPN/VRF, route tới đích và chiều trả về; kiểm có XDP/DPDK/offload/proxy không.
3. **Đọc CPU per-core** trong cùng cửa sổ: `mpstat -P ALL`, user/system/irq/softirq/idle/steal và process/thread usage.
4. **Phân biệt scheduler constraints**: CPU quota/throttling/PSI của đúng cgroup, VM `%steal`; không suy host idle nghĩa mọi process có CPU.
5. **Đo mạng hai chiều**: RX/TX bps, pps, trung bình packet size, interface/driver errors/dropped, theo ít nhất hai mốc và đúng ifindex.
6. **Đọc IRQ/softirq per CPU**: `/proc/interrupts`, `/proc/softirqs`; so queue/core imbalance, driver channel count và RSS/affinity.
7. **Đọc softnet**: processed/dropped/time_squeeze theo kernel version, tính delta (giải mã hex), không cộng chồng với NIC counters.
8. **Đọc socket/transport**: `ss -s`, `ss -tin`, `nstat`, TCP retransmits, listen queue, zero window, UDP/QUIC stats nếu có.
9. **Lấy packet capture có phạm vi**: đúng client/server/port, so ở ingress và egress chặng nghi vấn; bảo vệ dữ liệu và ghi capture drops.
10. **Ghép timing ứng dụng**: DNS lookup, TCP connect, TLS handshake, HTTP TTFB, handler queue/DB, gRPC deadline và retry.
11. **Tìm phản chứng**: drop có thể ở WAN/firewall chứ không ở NIC, CPU cao có thể do cùng workload nhưng không là nguyên nhân; test một biến trong môi trường có quyền.
12. **Đánh giá thay đổi**: chỉ tuning sau phê duyệt (affinity/queues/cgroup/throttling/app concurrency) với baseline, rollback và đo lại p95/p99, throughput, pps, errors/drop và business outcome.

### Tránh ba phép suy diễn sai thường gặp

| Phát biểu sai | Sửa thành cách đọc có bằng chứng |
| --- | --- |
| «CPU chỉ 20% nên không thể nghẽn» | Đọc **per-core/per-queue**, quota và steal; có thể một core đầy |
| «NET_RX tăng 10.000 nên mất 10.000 packet» | NET_RX là **lượt softirq**, còn packet/drop xem softnet/NIC/flow |
| «NIC 10 Gb/s mới dùng 400 Mb/s nên network không quá tải» | **Pps, queues, CPU và microbursts** có thể là giới hạn trước bps |
| «RX dropped tăng 50 nên 50 HTTP requests lỗi» | Counter ở interface không định danh request; cần TCP/L7 correlation |
| «TCP retransmit nhiều chứng minh Linux CPU yếu» | Có thể ACK loss/WAN/PMTU/firewall/receiver; đối chiếu capture hai phía |
| «Không có RX drop thì server application không thể chậm» | Cgroup throttling, TLS user CPU, socket receive/app queue vẫn có thể chậm |


## 16. Bài thực hành chỉ đọc: dựng một ảnh chụp CPU–network có thời gian

Bài dành cho **host lab hoặc host được cấp quyền**. Các lệnh không chỉnh sysctl, IRQ affinity hoặc interface, nhưng vẫn có thể tốn tài nguyên khi lấy mẫu liên tục. Trên hệ thống bận, chọn cửa sổ ngắn, không thu quá nhiều pcap hay nội dung ứng dụng nhạy cảm.

### Pha 1 — Xác định đúng máy, NIC, route và namespace

~~~bash
# Dùng thời gian hệ thống làm một mốc, ghi timezone:
date -Is

# Liệt kê giao diện, IP, link state:
ip -br link show
ip -br address show

# Route/source IP kernel dự kiến tới đích (địa chỉ ví dụ):
ip route get 198.51.100.20

# Network namespace của chính shell (không nhất thiết là application):
cat /proc/self/ns/net
~~~

Nếu lệnh cuối hiển thị kiểu `net:[4026531993]`, đó là ID namespace theo hệ thống ở thời điểm đọc, **không** phải NIC. Để tìm đúng network namespace của một service, cần xác định process và runtime theo quyền; không đo host shell rồi gán nhầm số liệu cho một pod khác.

### Pha 2 — Xem CPU và mạng trong cùng khoảng

~~~bash
# Nếu sysstat có sẵn, quan sát tổng/per-core 5 giây:
mpstat -P ALL 1 5

# Cùng kiểu cửa sổ, thu rate network/errors nếu hỗ trợ:
sar -n DEV,EDEV 1 5

# Nếu thiếu sysstat, lấy cặp snapshot đọc-only:
date -Is
ip -s link show dev enp1s0
cat /proc/softirqs
cat /proc/interrupts
cat /proc/net/softnet_stat

sleep 10

date -Is
ip -s link show dev enp1s0
cat /proc/softirqs
cat /proc/interrupts
cat /proc/net/softnet_stat
~~~

Hai nhóm lệnh ở trên có thể được chạy **tuần tự** nên không luôn khớp từng giây; khi yêu cầu tương quan chính xác cần thời điểm và công cụ thu đồng bộ hơn, kèm sai số. Nếu chạy lần lượt và workload burst ngắn, có thể lỡ đỉnh tải; đừng lấy hai mốc khác pha rồi kết luận nguyên nhân.

**Bước tính tay** từ T0/T1: Δbytes, Δpackets, Δerrors/dropped, bps/pps; từ `mpstat` xác định core nóng; từ `softirqs` tính delta NET_RX, từ `softnet_stat` giải mã 3 cột đầu theo kernel/version rồi tính delta. Ghi **interface, ifindex, tên queue/vector và timezone**, vì interface tạo lại/reset làm counters không còn đối sánh.

### Pha 3 — Bổ sung NIC, socket, cgroup hoặc hypervisor theo giả thuyết

~~~bash
# Chỉ xem khi đây là NIC của flow được điều tra:
ethtool -S enp1s0
ethtool -l enp1s0

# Socket/transport summaries:
ss -s
ss -tin
nstat -az

# CPU pressure cục bộ, nếu kernel hỗ trợ:
cat /proc/pressure/cpu

# Cgroup hiện hành; cần thay bằng cgroup của process thật:
cat /proc/self/cgroup
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.max
~~~

Các lệnh có thể thiếu trên distro, container hoặc VM, hoặc không được phép do thiếu quyền. Hãy ghi **«metric unavailable»**, không bịa giá trị 0. `ethtool -S` có tên counter phụ thuộc driver. `nstat` có naming và semantics tùy phiên bản. Nếu `cpu.stat` đang đọc của shell mà ứng dụng chạy cgroup khác, kết quả **không thể quy cho ứng dụng đó**.

### Pha 4 — Nếu thật sự cần packet evidence

~~~bash
# Chỉ khi được phép; thay interface/đích đã xác minh.
# Giới hạn 100 packets, capture phần đầu để giảm thu payload:
sudo tcpdump -ni enp1s0 -s 128 -c 100 \
  'host 198.51.100.20 and tcp port 443'
~~~

`tcpdump` có thể cần quyền, gây overhead/packet capture drops và không nhất thiết thấy actual wire frames vì offload. Filter theo TCP/443 **không thu DNS, ICMPv6 PTB, UDP/QUIC hay fragmentation** khi chúng nằm ngoài điều kiện, nên chọn BPF theo câu hỏi cần chứng minh. Giữ tệp dữ liệu theo chính sách bảo mật, không chụp vô hạn.

### Phiếu kết quả ngắn

| Chỉ số | Giá trị ví dụ (giả định) | Diễn giải giới hạn |
| --- | ---: | --- |
| CPU0 `%soft` | 91% | CPU0 dùng nhiều thời gian softirq |
| CPU1–CPU7 idle | 75–98% | Core khác còn rảnh, có thể lệch tải |
| RX rate | 220.000 pps | Packet pressure có thể đáng kể |
| RX bandwidth | 410 Mb/s | Chưa tới line rate 10 Gb/s |
| RX queue0 drops | +150 / 10s | Driver báo drop trong khoảng, chưa biết flow |
| Softnet time_squeeze CPU0 | +240 / 10s | Chưa xử lý hết trong một số budgets, không bằng số lost |
| TCP `TcpRetransSegs` | +36 / 10s | Retransmissions tăng, có thể do nhiều nguyên nhân |
| API p99 | 900 ms | Cần ghép với TCP/TLS/handler để tìm chặng gây chậm |

**Kết luận tạm đúng:** «Trong cửa sổ đo, CPU0 softirq và RX pps cùng tăng, driver queue0 báo drops và latency API xấu đi. Nghi RX processing/queue hotspot; cần capture và kiểm flow distribution để chứng minh gói của API bị loại tại host». **Không được viết:** «CPU0 91% làm rơi chính xác 150 API packets».

## 17. Bài tập tự đánh giá có đáp án

| Quan sát/câu hỏi | Đáp án có căn cứ |
| --- | --- |
| CPU tổng chỉ 12% trên máy 16 core | Có loại trừ một core 100% không? **Không**, tổng có thể che lệch core |
| `%soft` tăng | Chắc NIC có lỗi vật lý? **Không**; đây là thời gian xử lý softirq, không phải CRC errors |
| `NET_RX` tăng 10.000 trong 1 giây | Có phải nhận đúng 10.000 packets? **Không**; đó là lượt softirq |
| `/proc/interrupts` RX vector tăng rất ít so với RX packets | Bất thường chắc chắn? **Không**; interrupt coalescing/NAPI có thể bình thường |
| `ksoftirqd/0` CPU thấp | Có loại trừ softirq CPU cao? **Không**; softirq có thể chạy ở context khác |
| `softnet_stat` cột ba tăng | Đã mất bằng ấy packet? **Không**; cột `time_squeeze` đếm budget/time events |
| Softnet dropped = 0, NIC rx_missed tăng | Có mâu thuẫn? **Không**; gói có thể mất trước softnet |
| `RX dropped` tăng 200, `TcpRetransSegs` tăng 100 | Được cộng thành 300 packet loss? **Không**, counters khác phạm vi |
| RX 400.000 pps, 128 B/packet | Tốc độ theo counters ≈ **409,6 Mb/s** |
| RX Δ64 triệu B trong 10s | Tốc độ ≈ **51,2 Mb/s** |
| RX Δ500.000 packets trong 10s | Rate ≈ **50.000 pps** |
| Một flow TCP đi vào một RSS RX queue | Có chắc tăng queue count chia được flow sang mọi core? **Không** |
| VM có `%steal` tăng đúng lúc latency tăng | Chỉ ra gì? Guest vCPU có thể không được hypervisor cấp đủ thời gian |
| Pod có `nr_throttled` tăng, host vẫn idle | Có thể bị quota của cgroup đúng pod; cần kiểm cgroup/parent |
| `nr_throttled / nr_periods = 35%` | Có nghĩa mất 35% CPU time? **Không**; đó là tỷ lệ periods có sự kiện throttle theo phép đếm |
| TCP Recv-Q lớn/Zero Window, NIC không drop | Có thể do app không đọc kịp, GC hoặc CPU throttling |
| TCP SYN không tới NIC server | Có đủ căn cứ quy cho server NET_RX? **Chưa**, cần đo trước NIC/path |
| `ss -lnt` Recv-Q lớn | Kiểm backlog/accept behavior, không nhầm Recv-Q established sockets |
| `sar %ifutil` thấp | Có loại trừ nghẽn pps/CPU? **Không** |
| `RX packets` tại veth khác `TX packets` NIC | Có tự là loss? **Không**; khác tầng và nhiều flows |
| TCP retransmit tăng nhưng server đã nhận original DATA | Kiểm ACK loss chiều về, route, capture và transport trước khi quy DATA loss |
| `iowait` cao và API timeout | Chưa đủ kết luận WAN chậm; kiểm storage/app dependencies |
| `XDP/DPDK` bật | Softnet counters có thể không đại diện toàn bộ datapath |
| Cgroup `cpu.max` là `100000 100000` | Thường tương đương quota 1 CPU mỗi period theo mô hình CFS, chưa tính parent/cpuset |

### Bài A — Một core nóng nhưng CPU tổng thấp

**Đề:** Máy có 8 CPU logic. CPU0 bận 100%, các CPU1–7 mỗi core bận 10% trong cùng khoảng. CPU trung bình xấp xỉ bao nhiêu? Tại sao điều này không loại trừ network bottleneck?

**Lời giải:**

\[
\frac{100+7\times10}{8}=\frac{170}{8}=21.25\%
\]

CPU trung bình khoảng **21,25%** dù CPU0 bão hòa. Nếu IRQ/NET_RX/NAPI hoặc một application thread quan trọng bị giới hạn ở CPU0, latency có thể tăng. Cần xem **CPU0 %irq/%soft/%usr, queue/flow distribution và driver/cgroup counters**, không chỉ tổng CPU.

### Bài B — Tính pps và kiểm microburst

**Đề:** NIC 10 Gb/s nhận 25.600.000 byte trong 4 giây, ghi tăng 200.000 packets. Tính bps/pps/average counted size; có đủ bằng chứng NIC không nghẽn không?

**Lời giải:**

~~~text
bps  = 25,600,000 * 8 / 4 = 51,200,000 bit/s = 51.2 Mb/s
pps  = 200,000 / 4 = 50,000 packets/s
size = 25,600,000 / 200,000 = 128 bytes/packet
~~~

Không đủ để loại trừ microburst, queue hotspot hoặc CPU contention. Trung bình 4 giây có thể che một đỉnh 100 ms; kiểm counters và sampling phù hợp.

### Bài C — Softnet time_squeeze có phải drop?

**Đề:** CPU3 `softnet time_squeeze` tăng 250 trong 5 giây, `softnet dropped` không tăng, NIC `rx_no_buffer` tăng 50. Có thể kết luận chính xác đã mất 300 packets không?

**Lời giải:** **Không**. `time_squeeze` đếm sự kiện budget/time của softnet, không đếm packet loss. `rx_no_buffer` là counter riêng của driver, có thể phản ánh drops/trạng thái nhận; phải kiểm semantics driver và ghi delta theo interface/queue. **Không cộng** hai loại counter. Cần kiểm NIC RX queue/buffer, NAPI, CPU và capture.

### Bài D — Cgroup quota và host idle

**Đề:** Node có 32 cores, host CPU tổng 20%. Pod proxy có `cpu.max=200000 100000` và `nr_throttled` tăng nhanh trong 30 giây lúc p99 tăng. Vì sao pod vẫn có thể chậm?

**Lời giải:** Giới hạn minh họa tương đương **2 CPU khả dụng trung bình** cho cgroup theo quota/period đó, bất kể node còn nhiều idle cores. Nếu proxy muốn dùng nhiều CPU hơn trong bursts, nó có thể bị throttled. Xác minh đúng cgroup/parent, `throttled_usec`, PSI, thread concurrency và ứng dụng. Không khẳng định quota là nguyên nhân duy nhất từ một counter.

### Bài E — ACK tới server nhưng client vẫn retransmit

**Đề:** Sender A thấy DATA gốc và retransmission. Receiver B capture thấy DATA gốc tới, phát ACK tương ứng, còn A không thấy ACK. Host B `softnet dropped` không tăng. Có thể quy DATA gốc bị CPU softirq B làm mất không?

**Lời giải:** **Không**; đã có bằng chứng DATA gốc tới B. Kiểm ACK chiều B→A qua NIC egress, router/firewall/NAT, đường return, capture gaps và clock alignment; app B đã xử lý request chưa là câu hỏi riêng. Không dùng một TCP retransmission để kết luận NIC RX drop.

## 18. Mẫu biên bản điều tra CPU, softirq và tải mạng

~~~text
Thời gian, timezone, host/VM/node/pod và service affected:
Triệu chứng, endpoint, TCP/UDP/QUIC, HTTP/gRPC status/latency:
Kernel/iproute2/sysstat/ethtool versions nếu cần giải nghĩa counters:
Interface/ifindex/driver, VRF/namespace/bridge/veth/tunnel và path:
CPU logic count, NUMA, IRQ/NIC queue mapping, RSS/RPS nếu biết:
Độ dài sampling và đồng hồ; baseline/T0/T1:
CPU tổng và per-core: %usr/%sys/%irq/%soft/%steal/%iowait:
Process/thread CPU, run queue, PSI và cgroup/VM quota nếu có:
IRQ delta theo NIC vector/CPU, NET_RX/NET_TX delta theo CPU:
Softnet_stat: kernel semantics, processed/dropped/time_squeeze delta:
NIC RX/TX bytes, packets, bps, pps, avg counted packet size:
NIC/driver per-queue RX drops/missed/no-buffer và TX queue stats:
Socket state, Recv-Q/Send-Q, listen backlog, TCP retransmit/zero-window:
Packet captures ingress/egress, filter, snaplen, capture drops:
DNS resolve, TCP connect, TLS handshake, HTTP TTFB, handler duration:
Flow/tuple và chặng đầu tiên dữ liệu không tiến triển:
Chỉ dấu đồng thời và nguồn phản chứng:
Giải thích điều đã chứng minh vs các giả thuyết chưa loại trừ:
Độ chắc chắn, giới hạn số liệu, tool/version/kernel caveats:
Thay đổi có quyền/phê duyệt, tác động dự kiến và rollback:
Sau sửa: cùng tải/flow, drops/errors, CPU per-core, p95/p99, kết quả nghiệp vụ:
~~~

## 19. Điều cần ghi nhớ

**CPU tổng thấp không loại trừ một core, NIC queue, cgroup hoặc VM bị giới hạn.** Linux hạch toán `%usr`, `%sys`, `%irq` và `%soft` cho các loại công việc khác nhau; `NET_RX`, hardware IRQ và `softnet time_squeeze` là các bộ đếm về xử lý, **không phải số Ethernet packets bị mất**. Một host 10 Gb/s có thể nghẽn ở **pps/CPU/queue** khi bps mới vài phần trăm line rate, nhất là với packet nhỏ.

Muốn hiểu mạng bị chậm **ở đâu**, hãy đọc **per-CPU + per-queue + bps/pps + counters delta + TCP socket/packet + application logs trong cùng cửa sổ thời gian**. Phân biệt NIC ring drop, softnet backlog, firewall drop, TX qdisc, WAN loss, TCP zero window, TLS worker CPU, cgroup throttling và hypervisor steal. Không cộng nhiều bộ đếm khác tầng thành «packet loss rate» và không coi HTTP timeout là bằng chứng CPU softirq nghẽn.

Quy trình đáng tin cậy là **định danh triệu chứng và flow → đo CPU/network cùng mốc → tìm core/queue/điểm drop → xem packet qua các chặng → đối chiếu DNS/TCP/TLS/HTTP và app logs → thử phản chứng → thay đổi có phê duyệt → kiểm chứng latency và outcome**. Khi thiếu metric, ghi rõ khoảng trống và tiếp tục thu bằng chứng; không tăng `netdev_max_backlog`, socket buffers, RX ring, IRQ affinity hay CPU quota theo phỏng đoán.
