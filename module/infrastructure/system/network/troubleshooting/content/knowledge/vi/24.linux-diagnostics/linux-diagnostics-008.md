# Đọc log kernel cùng bộ đếm lỗi giao diện và socket

## 1. Bối cảnh: log báo lỗi, bộ đếm nào xác nhận?

Một API trên máy chủ Linux có lúc trả lỗi `502` qua reverse proxy, lúc khác TCP kết nối được nhưng response chậm. Trong `journalctl -k`, kỹ sư thấy dòng `NETDEV WATCHDOG: ... transmit queue ... timed out` xuất hiện vào buổi sáng. Lệnh `ip -s link` cho thấy `RX dropped` lớn; `netstat -s` lại có `segments retransmitted`. Có người đề xuất thay card mạng ngay; người khác cho rằng đây chỉ là TCP congestion và muốn tăng timeout ứng dụng.

Cả ba dấu vết đều đáng chú ý, **nhưng chưa đủ để gán chúng cho cùng một sự cố**. Dòng watchdog có thể ở interface khác, số dropped là tổng tích lũy từ khi interface hoạt động, retransmission là bộ đếm ở TCP stack và có thể do nhiều flow. Cần xác định **đúng interface, đúng network namespace, đúng chiều, đúng nguồn counter và đúng cửa sổ thời gian**, rồi đối chiếu với packet capture, socket state, log ứng dụng và điểm đo khác.

Bài thuộc chương **Chẩn đoán Linux** trong mô-đun **NETWORK_TROUBLESHOOTING**. Trọng tâm là **đọc log kernel cùng bộ đếm lỗi giao diện và socket** để nhận biết ranh giới giữa NIC/driver, kernel network stack và ứng dụng; học quy trình chứng minh từng giả thuyết, **không sửa cấu hình DNS, IP, routing, TCP, TLS hoặc HTTP theo phỏng đoán**.

Sau bài học, người học có thể:

1. Phân biệt **kernel event log**, **interface/NIC/driver counters**, **protocol-wide TCP/UDP/IP counters**, **per-socket state** và **queue/softnet counters**.
2. Thu và đọc `journalctl -k`, `dmesg` với bộ lọc thời gian/boot/priority; nhận ra giới hạn khi log bị rate limit, rotate hoặc thiếu quyền.
3. Sử dụng `ip -s -s link`, `/sys/class/net/.../statistics`, `/proc/net/dev`, `ethtool -S`, `tc -s` và nhận biết ý nghĩa cũng như sự **không thống nhất của tên counter theo driver**.
4. Đọc `nstat`, `netstat -s`, `/proc/net/snmp`, `/proc/net/netstat`, `ss -tin`, `ss -u -a -m`, `ss -lnt` để khoanh vùng TCP retransmission, listen overflow, UDP receive buffer, socket backlog và IP discard.
5. Hiểu vai trò NIC ring, NAPI, softirq, receive backlog, socket receive queue, TCP flow/congestion control và qdisc egress trong hành trình packet.
6. Thu **delta counters**, rates và tỷ lệ có mẫu số tương thích; xử lý counter reset, wrap, boot/restart, sampling và multi-tenant traffic.
7. So chéo logs/counters với `tcpdump` hoặc Wireshark, DNS/TLS/HTTP/gRPC telemetry và các network namespaces/container/Kubernetes.
8. Trình bày kết luận có giới hạn, phép kiểm tra có thể bác bỏ giả thuyết và đề xuất thay đổi tối thiểu qua quy trình được phê duyệt.

> **Nguyên tắc:** Một bộ đếm tăng chứng minh rằng **thành phần và định nghĩa của bộ đếm đó đã ghi nhận sự kiện**. Nó **không tự chỉ ra request ứng dụng nào bị ảnh hưởng, nguyên nhân gốc hay hop xa nào đã làm mất gói**.

Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` trong ví dụ là dải dành cho tài liệu; tên interface `eth0`, `ens192`, `wg0` chỉ là minh họa. Chỉ thao tác trên hệ thống được cấp phép, ưu tiên lệnh **đọc-only**, giới hạn packet capture và không xuất secrets/log dữ liệu người dùng.

## 2. Packet đi qua Linux networking stack ở đâu?

Đọc log phải đặt vào đúng tầng. Ví dụ một gói TCP từ client tới ứng dụng trong container:

~~~text
                                      CHIỀU NHẬN (RX)
Wire / L2 link
  |
  v
NIC PHY/MAC  [CRC/FCS, frame length, link errors, PHY]
  |
  v
NIC RX ring / DMA / driver
              [missed/no-buffer, descriptor/ring, driver drops]
  |
  v
NAPI polling / softirq / network backlog
              [softnet drops/time squeeze, CPU pressure]
  |
  v
IP layer / forwarding / netfilter / conntrack
              [IP discards, policy/route/conntrack drops]
  |
  v
TCP or UDP stack
              [TCP retrans/queue, UDP InErrors/RcvbufErrors]
  |
  v
Per-socket receive queue → process / application
              [Recv-Q, socket drops, app not draining]

                                    CHIỀU GỬI (TX)
Application → send queue / TCP pacing
  → IP/routing/netfilter → qdisc/shaper
  → NIC TX ring/driver → L2 link
              [qdisc drops/overlimits, TX timeouts, carrier]
~~~

Đây là **mô hình trừu tượng**, không phản ánh thứ tự của mọi hook XDP, tc, eBPF, NAT, bridge, virtual NIC, hardware offload hoặc forwarding path. Packet có thể bị loại trước khi trở thành counter ở tầng sau, hoặc cùng một sự kiện làm tăng nhiều counters ở các tầng khác nhau. **Không cộng các cột drop ở NIC + softnet + UDP như thể tất cả là những packet duy nhất khác nhau**.

### 2.1. Năm nhóm chứng cứ chính

| Nhóm | Công cụ/nguồn | Đang đo gì? | Điểm mù thường gặp |
| --- | --- | --- | --- |
| **Kernel event log** | `journalctl -k`, `dmesg` | Thông báo sự kiện: link down/up, driver reset, watchdog, conntrack table full, memory pressure | Không phải mọi drop đều được log; rate limit và log retention |
| **Interface/L2/driver** | `ip -s -s link`, sysfs statistics, `ethtool -S` | Byte/packet/error/drop theo interface hoặc NIC queue | Driver naming/semantics khác; veth/tunnel không phải NIC vật lý |
| **Stack IP/TCP/UDP** | `nstat`, `netstat -s`, `/proc/net/snmp`, `/proc/net/netstat` | Kernel protocol counters tổng hợp của namespace | Nhiều flows/ports cùng dùng; một counter không chỉ tới một request |
| **Per-socket** | `ss -tin`, `ss -u -a -m`, `ss -lnt` | Queue, RTT, retrans, socket memory, listen backlog, process nếu được phép | Snapshot, có thể biến mất nhanh; quyền/namespace |
| **Queue/softnet** | `tc -s`, `/proc/net/softnet_stat`, NIC ring stats | Backlog, drops, overlimits, CPU processing pressure | Định nghĩa theo kernel/qdisc/driver; offload làm số đo thiếu một phần |

### 2.2. Đừng đồng nhất “RX dropped” và “TCP retransmission”

`RX dropped` trên interface có thể là gói bị loại ở một điểm receive path, **không nhất thiết** là hỏng cáp hoặc mất trên đường WAN. `TcpRetransSegs` nghĩa TCP local retransmitted segments theo định nghĩa bộ đếm; có thể do mất data/ACK, congestion, reordering hoặc cơ chế recovery, chứ **không chỉ** do local NIC drop. Một gói UDP có thể bị bỏ vì receive buffer đầy trong khi Ethernet interface hoàn toàn không có CRC errors.

**Giả thuyết tốt** phải gắn được với luồng và thời điểm: “khi UDP ingest tăng lên 50 nghìn datagrams/giây, `UdpRcvbufErrors` tăng đồng thời trên namespace của receiver, trong khi NIC RX packets vẫn tăng và không có CRC” có giá trị hơn “network unstable”.

## 3. Preflight chẩn đoán: ai, ở đâu, khi nào?

Trước khi mở log, cần xác định:

1. **Triệu chứng:** timeout, TCP reset/refused, DNS SERVFAIL, TLS handshake stall, HTTP 502/504, gRPC UNAVAILABLE, UDP loss hay tốc độ giảm?
2. **Source→destination:** IP/port/protocol/hostname, IPv4 hay IPv6, client→proxy→backend, qua VPN hay trực tiếp?
3. **Điểm quan sát:** host vật lý, VM, container, Kubernetes pod/node, network namespace, interface inner/outer tunnel?
4. **Thời điểm:** ngày giờ, timezone, UTC offset, sự kiện theo log app, khoảng sai số đồng hồ giữa các máy, boot ID hoặc instance restart?
5. **Phạm vi:** một socket/process, một host/namespace, một interface/queue, một node, một subnet, toàn site?
6. **Mức tải:** bình thường hay peak, packet rate/byte rate, CPU/NAPI/softirq, các flows khác dùng chung counters?

~~~text
Incident: Upload tới API chậm và gRPC deadline exceeded
Client: 192.0.2.10:53124
Server: 198.51.100.20:443
Transport: TCP/TLS, HTTP/2/gRPC
Symptom window: 2026-12-08T10:00:00+07:00 đến 10:03:00+07:00
Capture point: Linux proxy node, interface ens192
Namespace: host namespace, proxy process thuộc namespace riêng?
Other candidates: backend 203.0.113.20:8443, WireGuard wg0
~~~

Đây là **thông tin mô phỏng**. Chỉ sau khi khóa phạm vi mới diễn giải được log driver hoặc socket counters đúng hướng.

### 3.1. Xác định host, boot và route bằng lệnh đọc-only

~~~bash
# Thông tin host và boot, không sửa network
hostnamectl
uname -r
uptime -s
date -Is
date -u -Is

# Xác định interfaces/IP/routes
ip -br addr
ip -br link
ip -4 route
ip -6 route
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8::20
~~~

`ip route get` cho biết lựa chọn đường theo ngữ cảnh truy vấn hiện tại; policy routing, fwmark, UID, VRF, network namespace và đường trả lời có thể khác. Không lấy route của host làm chứng cứ route của container; cũng không giả định packet trả lời server→client đi cùng đường request.

### 3.2. Kiểm thời gian và clock

Journal có thể lưu timestamp theo realtime/monotonic; `dmesg -T` chuyển timestamp kernel sang giờ dễ đọc nhưng có thể không chính xác sau **suspend/resume hoặc thay đổi đồng hồ**. Ghi **source of time** và so với log ứng dụng, không chỉ chụp hai dòng rồi cho rằng chúng đồng thời.

## 4. Đọc kernel log bằng journalctl và dmesg

### 4.1. journalctl -k: kernel transport log theo boot/time

~~~bash
# Kernel messages của boot hiện tại, đọc-only
sudo journalctl -k -b 0 --no-pager

# Thu hẹp theo khoảng thời gian incident
sudo journalctl -k -b 0 \
  --since "2026-12-08 10:00:00" \
  --until "2026-12-08 10:05:00" \
  -o short-iso-precise --no-pager

# Chỉ mức warning trở lên; nhớ rằng nhiều sự kiện link có mức info
sudo journalctl -k -b 0 -p warning \
  --since "2026-12-08 10:00:00" \
  --until "2026-12-08 10:05:00" --no-pager
~~~

**Cần hiểu:**

- `-k` giới hạn kernel messages; không lấy được mọi log của `sshd`, nginx, application hoặc kubelet trong cùng query.
- `-b 0` chọn boot hiện tại theo cách journalctl hỗ trợ. Nếu máy đã reboot, cần chọn boot khác **nếu còn journal**; không tự giả định có persistent journal.
- `--since/--until` dùng ngày giờ theo ngữ cảnh hệ thống và timezone; ghi UTC offset để đối chiếu.
- `-p warning` có thể làm mất những dòng **link up/down mức info** có ích; thử full-window trước.
- `sudo` chỉ dùng trong môi trường có quyền; nếu thiếu quyền journal, ghi hạn chế và nhờ owner thay vì tự tìm cách vượt phân quyền.

### 4.2. dmesg: ring buffer kernel hiện tại

~~~bash
# Kernel ring buffer; không phải mọi distro/user đều có quyền đọc
sudo dmesg --ctime

# In toàn bộ với timestamp gốc/format phù hợp nếu cần đối chiếu
sudo dmesg

# Xem sự kiện đang phát sinh có giới hạn theo quy trình,
# dừng bằng Ctrl+C; không để theo dõi vô thời hạn.
sudo dmesg --follow
~~~

`dmesg -T` hoặc `--ctime` hiển thị timestamp quy đổi dễ đọc, nhưng có thể sai lệch với sự kiện cũ khi wall clock thay đổi. Ring buffer có thể bị ghi đè; journald có thể lưu được dữ liệu qua nhiều boot nếu cấu hình, nhưng cũng có retention limits. `dmesg` và `journalctl -k` có thể chứa dữ liệu tương tự, **không phải hai nguồn độc lập xác nhận cùng một sự kiện**.

### 4.3. Lọc sự kiện có mục tiêu

~~~bash
# Lọc theo pattern minh họa, không dùng pattern quá hẹp
sudo journalctl -k -b 0 \
  --since "2026-12-08 10:00:00" \
  --until "2026-12-08 10:05:00" --no-pager |
  grep -Ei 'link is|NETDEV WATCHDOG|reset|timeout|nf_conntrack|out of memory|tx|rx'

# Một số phiên bản journalctl có --grep/-g; kiểm bản cài
sudo journalctl -k -b 0 -g 'NETDEV WATCHDOG' --no-pager
~~~

Các cụm `tx`/`rx` quá rộng có thể match nhiều dòng không liên quan. Cần xem **full message**, driver/interface, PCI device, kernel version và các dòng trước/sau; đừng chỉ giữ dòng grep rồi làm mất ngữ cảnh. Một số log hệ thống format khác; tùy phiên bản `journalctl -g` có hoặc không được hỗ trợ.

### 4.4. Những mẫu log cần đọc đúng

| Log ví dụ (minh họa) | Giả thuyết ban đầu | Cần đối chiếu ngay |
| --- | --- | --- |
| `eth0: Link is Down` / `Link is Up` | Link flap, switch/PHY/cable/transceiver/VM path | `ip link`, `ethtool eth0`, switch counters, thời điểm user lỗi |
| `NETDEV WATCHDOG: eth0 (driver): transmit queue ... timed out` | TX queue/driver/NIC không tiến triển, watchdog | Driver resets, TX queue stats, CPU/IRQ, kernel version, peer switch |
| `nf_conntrack: table full, dropping packet` | Conntrack state tracking capacity limit | Conntrack count/max, NAT/firewall scope, TCP/UDP flows, drops |
| `TCP: request_sock_TCP: Possible SYN flooding on port ...` | Listen/SYN backlog bị áp lực hoặc cơ chế protection kích hoạt | `TcpExtListenOverflows`/`ListenDrops`/`SyncookiesSent`, `ss -lnt`, rate/connect failures |
| `Out of memory: Killed process ...` | Memory pressure/OOM có thể làm app restart | Process/container oom events, sockets, application logs, timestamps |
| Driver `reset adapter`, `firmware hang` | NIC/firmware/driver reset, traffic gián đoạn | Interface counters, ethtool driver/firmware, link state, vendor events |
| Kernel “martian source” hoặc rp_filter liên quan | Route/source validation không phù hợp policy | `ip rule`/routes/rp_filter sysctls, packet source, namespace |

Đây **không phải log có mặt trên mọi Linux**. Driver và kernel không log từng CRC/drop; log `Possible SYN flooding` là **cảnh báo heuristic**, không chứng minh có tấn công. Một link flap 10 phút trước incident không tự giải thích một TCP timeout hiện tại.

### 4.5. Không thấy log không chứng minh không có sự kiện

Kernel có thể dùng **ratelimited printk**, chỉ log khi vượt một threshold, hoặc không ghi đối với packet drops bình thường. Journal có retention/permission và một số distro không lưu lâu. Vì vậy:

~~~text
Không thấy "packet drop" trong journal:
    CHỈ có nghĩa không quan sát được log đó
    trong nguồn/cửa sổ đang đọc.

Không có nghĩa:
    mọi packet đã tới socket,
    không có policer/firewall drop,
    không có NIC ring overflow.
~~~

Nếu log mất, tìm counters delta, tracepoint/drop reason theo công cụ được duyệt, packet capture ở hai điểm và telemetry switch/NIC/OS. Không đổi `printk_ratelimit` trên production chỉ để tạo thêm log nếu chưa được phê duyệt.

## 5. Interface counters: ip -s, sysfs và /proc/net/dev

### 5.1. Lệnh nền tảng

~~~bash
# Thống kê interface cơ bản (RX/TX bytes/packets/errors/dropped)
ip -s link show dev eth0

# Một số bản iproute2: -s lặp lại hiển thị counters chi tiết hơn
ip -s -s link show dev eth0

# Tóm tắt tất cả interfaces
ip -s -s link

# Dữ liệu theo net_device trong network namespace hiện tại
cat /proc/net/dev

# Các counters standard Linux rtnl_link_stats64 qua sysfs
cat /sys/class/net/eth0/statistics/rx_bytes
cat /sys/class/net/eth0/statistics/rx_packets
cat /sys/class/net/eth0/statistics/rx_errors
cat /sys/class/net/eth0/statistics/rx_dropped
cat /sys/class/net/eth0/statistics/tx_errors
cat /sys/class/net/eth0/statistics/tx_dropped
~~~

Đọc interface đúng tên: tên `eth0` có thể là NIC vật lý, veth trong container, VM virtual NIC hoặc tunnel trong namespace; bản thân tên **không chứng minh tầng vật lý**. `ip -s`, sysfs và `/proc/net/dev` thường đều nhìn vào cùng hạ tầng Linux netdev statistics nên **không phải ba nguồn độc lập**. Một số cột `/proc/net/dev` có thể **gộp nhiều loại lỗi** so với các thống kê chi tiết trong kernel.

### 5.2. Các trường quan trọng

| Nhóm | Các trường thường thấy | Ý nghĩa mức khái quát | Không được suy |
| --- | --- | --- | --- |
| RX traffic | `rx_bytes`, `rx_packets` | Bytes/packets được ghi nhận theo device | Bytes ứng dụng đã đọc thành công |
| TX traffic | `tx_bytes`, `tx_packets` | Bytes/packets xử lý theo thống kê device | Bytes đã đến application ở peer |
| RX errors | `rx_errors`, `rx_crc_errors`, `rx_frame_errors`, `rx_length_errors` | Lỗi nhận tại link/device/driver theo implementation | Toàn WAN đang packet loss |
| RX dropped | `rx_dropped` | Packet bị loại theo ý nghĩa netdev/driver cụ thể | Luôn do hỏng cáp hoặc CRC |
| RX missed/no buffer | `rx_missed_errors`, driver `rx_no_buffer` | NIC/driver không có khả năng nhận một số traffic | Tất cả UDP socket drops |
| TX errors | `tx_errors`, `tx_carrier_errors`, `tx_fifo_errors` | Lỗi trong chiều phát theo netdev semantics | Server không gửi HTTP response |
| TX dropped | `tx_dropped` | Packet bị loại trên TX path do device/queue theo triển khai | Tất cả đều do QoS policer |
| Multicast/collisions | `multicast`, `collisions` | Các sự kiện phụ thuộc link/PHY | TCP retransmission của một service cụ thể |

**Lưu ý:** Ý nghĩa chính xác của `rx_dropped` và `rx_missed_errors` có thể khác theo driver và đời kernel. Một số dropped có thể là packet bị bỏ vì lý do phần mềm/hardware không nhất thiết là lỗi mạng; có thể gồm packet được stack chấp nhận rồi loại theo thiết kế hoặc hardware filters tùy device. Nếu cần kết luận root cause, đọc driver counters chuyên biệt và thiết kế phép đối chứng.

### 5.3. Ví dụ output giả lập

~~~text
$ ip -s link show dev ens192
2: ens192: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 ...
    RX:  bytes    packets errors dropped missed mcast
       4800000000 3600000    0     1200     90   100
    TX:  bytes    packets errors dropped carrier collsns
       3200000000 2400000    0       22       0       0
~~~

**Cách đọc đúng:**

- Giao diện báo `UP,LOWER_UP` ở thời điểm snapshot, không chứng minh nó không flap trước đó.
- `RX errors=0` cho biết counter tổng đó chưa tăng/đang bằng 0; **không loại trừ** `RX dropped` hoặc drops tại IP/socket.
- `RX dropped=1200` có thể tích lũy từ lâu; không gán cho incident nếu chưa lấy **delta tại T0 và T1**.
- `RX missed=90` có thể gợi ý phần receive path không kịp, nhưng cần đối chiếu `ethtool -S` và driver semantics.
- `MTU 1500` là MTU của interface, không chứng minh full end-to-end PMTU qua VPN/overlay cũng 1500.

### 5.4. Lấy chênh lệch counter thay vì chỉ một ảnh chụp

Giả sử cùng interface, cùng namespace, không reset:

~~~text
T0 10:00:00 +07:00
  rx_packets = 5,000,000
  rx_dropped =    10,000
  rx_errors  =        20

T1 10:01:00 +07:00
  rx_packets = 5,600,000
  rx_dropped =    10,420
  rx_errors  =        20

Delta:
  Δrx_packets = 600,000 / 60s = 10,000 packets/s
  Δrx_dropped = 420 / 60s = 7 drops/s
  Δrx_errors  = 0
~~~

**Không tự lấy** `420 / 600000 = 0,07%` làm drop percentage chuẩn cho mọi netdev: với một số driver, `rx_packets` đếm packet nhận hợp lệ đã giao, trong khi dropped có thể không thuộc mẫu số đó; ở nơi khác các counters có thể chồng lấp. Muốn tỷ lệ chuẩn, phải biết **denominator** (attempted packets, arrivals, forwarded traffic...) và định nghĩa từng counter. Cứ báo **420 drops trong 60 giây trên ens192** khi chưa chắc mẫu số.

Nếu counter giảm giữa T0 và T1, có thể đã reset interface/driver/VM/namespace, counter wrap ở loại nhỏ, reboot hoặc việc đọc chuyển sang interface khác. **Không tính delta âm thành throughput âm hoặc tự sửa bằng giá trị tuyệt đối.**

### 5.5. Thiết kế phép đo tối thiểu

~~~bash
# Ví dụ thu hai snapshot có timestamp; chỉ trong quyền được cấp.
date -Is
ip -s -s link show dev eth0
sleep 10
date -Is
ip -s -s link show dev eth0
~~~

Khoảng 10 giây chỉ minh họa. Nếu incident không xảy ra trong 10 giây đó, delta không nói gì về incident. Nếu traffic nhiều tenant đi chung interface, delta là **tổng**; cần per-queue/per-flow metrics hoặc capture/log phù hợp để gắn với ứng dụng.

## 6. ethtool: phân biệt lỗi driver/NIC và lỗi tầng trên

### 6.1. Các lệnh đọc-only có giá trị

~~~bash
# Driver, firmware, bus information nếu driver hỗ trợ
sudo ethtool -i eth0

# Link negotiation, speed, duplex, link detected
sudo ethtool eth0

# Bộ đếm chuyên biệt NIC/driver
sudo ethtool -S eth0

# Trạng thái offload (TSO/GSO/GRO/checksum...)
sudo ethtool -k eth0

# Thông tin ring sizes hiện tại (nếu được hỗ trợ)
sudo ethtool -g eth0

# Channel/queue counts theo khả năng driver
sudo ethtool -l eth0
~~~

Tránh dùng các lệnh **ghi** như `ethtool -G`, `-K`, `-L`, `-s`, `--set-priv-flags` khi chỉ điều tra. Một số drivers/virtual NIC không hỗ trợ `-g`/`-l` hoặc trả `Operation not supported`; đó là **giới hạn công cụ/device**, không chứng minh ring/queues không tồn tại.

### 6.2. Driver counters không có chuẩn tên duy nhất

Ví dụ tùy NIC/driver có thể thấy:

~~~text
rx_crc_errors          : 12
rx_missed_errors       : 460
rx_no_buffer_count     : 140
rx_queue_0_drops       : 200
tx_timeout_count       : 3
tx_queue_0_restart     : 3
rx_discards            : 310
~~~

Đây là **tên/giá trị minh họa**, không phải đầu ra bảo đảm của một NIC cụ thể. Counter `rx_no_buffer_count` có thể gợi ý RX ring/descriptor shortage; `tx_timeout_count` có thể liên quan watchdog; `rx_crc_errors` gợi ý lỗi frame/PHY; nhưng **phải đối chiếu tài liệu driver và kernel**. Một số counters trùng lặp ở nhiều levels, hoặc reset theo lần driver reload, hoặc chỉ được expose qua `ethtool -S` khi có firmware support.

### 6.3. Tương quan PHY và TCP/application

Giả sử lúc 10:02 một switch port báo FCS errors tăng, NIC `rx_crc_errors` tăng, trong khi người dùng của host đó thấy TCP retransmissions. Đây là chuỗi evidence có khả năng gắn **lỗi liên kết tại chặng vật lý** với triệu chứng transport. Nhưng vẫn cần:

- Cùng interface/port và chiều traffic.
- Delta lỗi ngay **trong** incident, không phải từ nhiều giờ trước.
- Link logs và driver resets nếu có.
- Capture ở phía trước/sau hop khi điều kiện cho phép.
- Đối chứng nếu request khác cùng path không lỗi và nếu service không đi qua interface đó.

**Nếu CRC không tăng**, vẫn có thể có congestion, softnet, conntrack, UDP buffer hoặc remote path loss. Đừng kết luận “network khỏe” chỉ vì `ethtool -S` không có PHY errors.

### 6.4. GSO/TSO/GRO và nhận định sai từ pcap

`ethtool -k` có thể cho thấy TCP Segmentation Offload (TSO), Generic Segmentation Offload (GSO), Generic Receive Offload (GRO), checksum offload. Những cơ chế đó có thể làm một capture ở host hiển thị buffer/packet lớn hơn MTU hoặc checksum “bad” **trước khi NIC hoàn tất xử lý**, dù on-wire frames bình thường.

Không dùng `frame.len > 1500` trong pcap trên host để khẳng định NIC phát frame quá lớn, hoặc vội tắt offload trên production. Xác minh capture point, driver, offload, remote counters và MTU của inner/outer tunnel.

## 7. Tầng softirq/NAPI: khi NIC nhận nhưng CPU không kịp xử lý

### 7.1. Tại sao softnet counters quan trọng?

Sau DMA/driver, Linux có thể xử lý packet theo NAPI poll và softirq/network backlog. Nếu traffic packet-rate cao, CPU xử lý không kịp, ring/backlog hoặc time budget bị hạn chế, packet có thể bị bỏ **mà không nhất thiết có CRC errors**.

~~~text
NIC wire RX  ─► DMA/RX ring ─► NAPI/softirq ─► IP/TCP/UDP
                  |               |
                  |               +-- CPU softnet backlog/processing pressure
                  +-- driver ring/no buffers
~~~

### 7.2. /proc/net/softnet_stat

~~~bash
# Chỉ đọc per-CPU softnet statistics. Format là các giá trị hex;
# định nghĩa số cột phụ thuộc phiên bản kernel.
head -n 8 /proc/net/softnet_stat

# Quan sát CPU/network softirq trong hệ thống
cat /proc/softirqs
cat /proc/interrupts
~~~

Các phiên bản Linux thường có những cột đầu mô tả **packets processed, dropped, time_squeeze** (giá trị hex) theo CPU, nhưng **cần xác minh cấu trúc trong đúng source/kernel đang chạy** trước khi ánh xạ cột và đưa vào dashboard; những cột khác thay đổi theo kernel. `time_squeeze` tăng thường gợi ý NAPI/softirq hết budget hoặc chưa xử lý xong trong lượt, **không tự bằng packet drop**. `softnet_stat` có thể là counter theo CPU và không quy về một interface/flow cụ thể.

### 7.3. Kết hợp với CPU và IRQ

~~~bash
# CPU và softirq theo tool sẵn có (read-only)
top

# Nếu có sysstat:
mpstat -P ALL 1 3

# Nếu có sar:
sar -n DEV 1 3
~~~

Một CPU core bị softirq bão hòa có thể làm UDP socket receive chậm dù tổng CPU utilization host chỉ 30%. Theo dõi per-core `%soft`, IRQ affinity/RSS, RX queues và drops **tại cùng thời gian**. **Không tự chỉnh RPS/RFS, IRQ affinity, ring size hoặc sysctls** khi chưa đo và có rollback; tuning sai có thể đổi latency và packet distribution của mọi tenant.

### 7.4. Driver ring drop và softnet drop khác nhau

Nếu `rx_no_buffer` tăng tại NIC driver, packet có thể không vào được stack. Nếu `softnet_stat dropped` tăng, packet đã đi tới một giai đoạn kernel networking nhất định rồi bị bỏ. Nếu `UdpRcvbufErrors` tăng, socket delivery có thể bị hạn chế sau đó. **Không được cộng ba số này và gọi là “tổng packet loss end-to-end”**, bởi cùng packet có thể được ghi nhận qua những đường/accounting khác nhau và các counters khác nhau phạm vi.

## 8. Tầng qdisc/egress: gửi được từ app nhưng rớt trước NIC

Linux qdisc có thể xếp hàng, pacing, shaping, priority và drop packets trước khi chúng ra NIC. Điều này giải thích vì sao ứng dụng gọi `send()` thành công nhưng không thể suy packet đã tới peer.

### 8.1. Lệnh quan sát

~~~bash
# Trạng thái qdisc và các counter queue
tc -s qdisc show dev eth0

# Nếu qdisc có class
tc -s class show dev eth0

# Quan sát filter nếu đúng phiên bản/kernel/qdisc hỗ trợ
tc -s filter show dev eth0 ingress
tc -s filter show dev eth0 egress
~~~

Một số hệ thống dùng qdisc `fq_codel`, `fq`, `cake`, `tbf`, `htb`, `mq`, hoặc offload/hardware policy. Không có class output khi đang dùng classless qdisc là điều bình thường. Với virtual interfaces/containers, qdisc ở **host egress** có thể khác qdisc bên trong pod; cần biết điểm enforcement.

### 8.2. Ví dụ qdisc output giả lập

~~~text
qdisc tbf 1: dev eth0 root refcnt 2
 rate 25Mbit burst ... latency ...
 Sent 312500000 bytes 250000 pkt (dropped 42, overlimits 3600 requeues 0)
 backlog 12000b 10p
~~~

Diễn giải:

- `rate 25Mbit` gợi ý **local shaping** ở qdisc đó.
- `Sent` là số liệu ở qdisc layer, không tự bằng receiver application goodput.
- `overlimits` có thể tăng khi token/rate limit khiến qdisc phải trì hoãn traffic; **không đồng nghĩa mỗi overlimit là một packet bị drop**.
- `dropped` cần lấy delta trong incident và đối chiếu cùng class/flow.
- `backlog` phản ánh queue tại thời điểm snapshot, có thể thay rất nhanh; không từ một snapshot suy queue delay cả phút.

**Không đổi `tc qdisc add/change/del` hoặc `tc filter replace` trên production** để tìm nguyên nhân. Thu trạng thái hiệu lực và counters trước; thay đổi chỉ sau change control/owner approval.

## 9. /proc/net/snmp, /proc/net/netstat, nstat và netstat -s

Một tầng kế tiếp là **protocol-wide statistics**. Chúng thường thể hiện số lượng packet/segments mà IP, ICMP, TCP, UDP và Linux TCP extensions đã xử lý trong network namespace tương ứng.

### 9.1. Thu thông tin đọc-only

~~~bash
# Raw MIB counters, thường header line và value line xen kẽ
cat /proc/net/snmp
cat /proc/net/netstat

# nstat nếu iproute2 tool có cài
nstat -az

# netstat từ net-tools nếu distro còn cài
netstat -s
netstat -su
netstat -st
~~~

`/proc/net/snmp` và `/proc/net/netstat` chứa nhiều counters, nhưng cấu trúc/field có thể thay theo kernel và hỗ trợ module. `nstat`/`netstat -s` thường trình bày dữ liệu từ **các nguồn kernel tương tự**, **không phải hệ thống measurement độc lập**.

Tùy phiên bản, `nstat` có thể lưu trạng thái/baseline riêng giữa những lần chạy; dùng `-a` để yêu cầu absolute counters theo cách bản công cụ hỗ trợ và `-z` để bao gồm giá trị zero, rồi **kiểm tra behavior của bản đang dùng** trước khi tự viết script delta. Khi cần raw evidence, snapshot trực tiếp `/proc/net/snmp` và `/proc/net/netstat` cùng timestamp.

### 9.2. Các counter đáng chú ý

| Counter (tên phổ biến) | Gợi ý kỹ thuật | Cạm bẫy |
| --- | --- | --- |
| `IpInReceives` | Tổng datagrams IP được nhận theo scope MIB | Không bằng HTTP requests hay tất cả wire packets |
| `IpInDiscards` | IP datagrams bị loại theo định nghĩa stack | Không riêng firewall/NIC drops |
| `IpInHdrErrors` / `IpInAddrErrors` | IP header/address processing issues | Không chỉ tới một host cụ thể |
| `TcpRetransSegs` | TCP segments local retransmitted | Không xác định remote hop gây loss |
| `TcpExtTCPTimeouts` | TCP timeouts trong Linux extended stats nếu có | Không bằng số request HTTP timeout |
| `TcpExtListenOverflows` | Listen/accept backlog overflow events theo kernel | Không mặc nhiên là SYN flood attack |
| `TcpExtListenDrops` | Listen drops theo implementation | Có thể chồng lấp ListenOverflows |
| `TcpExtSyncookiesSent` | SYN cookies được gửi theo điều kiện kernel | Không tự chứng minh DDoS hay sự cố |
| `UdpInDatagrams` | UDP datagrams delivered tới userspace theo MIB scope | Không bao gồm datagrams bị drop trước delivery |
| `UdpInErrors` | UDP receive failures theo semantics stack | Có thể bao gồm nguyên nhân thuộc counters cụ thể |
| `UdpRcvbufErrors` | UDP receive buffer/queue pressure | Không chứng minh WAN packet loss |
| `UdpSndbufErrors` | UDP send buffer failures | Không bằng số packet remote không nhận |
| `UdpNoPorts` | UDP đến port không có listener phù hợp | Có thể là probe/sai port/closed service |
| `UdpInCsumErrors` | UDP checksum invalid theo stack | Không mặc nhiên là lỗi NIC PHY |
| `TcpExtTCPBacklogDrop` | TCP backlog drops nếu expose | Không nhất thiết liên quan listen socket backlog |

**Đọc tên đầy đủ**, phân biệt `TcpExtTCPBacklogDrop` (hệ thống backlog xử lý TCP) với `TcpExtListenOverflows`/`ListenDrops` (listen/accept path). Counter definitions có thể khác theo kernel version và namespaces. Không diễn giải một giá trị tích lũy như tần suất lỗi hiện tại.

### 9.3. Không cộng các loại lỗi UDP như những packet khác nhau

~~~text
Ví dụ counter delta 1 phút trên receiver:
    UdpInErrors       +1200
    UdpRcvbufErrors   +1100
    UdpInCsumErrors   + 100

KHÔNG kết luận:
    UDP mất tổng 1200 + 1100 + 100 = 2400 packet.
~~~

`UdpInErrors` có thể bao gồm các loại thất bại được thể hiện ở counter nguyên nhân cụ thể trong cùng stack. Muốn xác nhận breakdown phải dùng định nghĩa của kernel và mô hình accounting. Một báo cáo tốt ghi **từng delta riêng**, theo đúng source và không cộng chồng lấp.

### 9.4. IP và IPv6 là hai họ địa chỉ

Đừng suy từ `IpInDiscards` IPv4 rằng IPv6 không có lỗi. Linux có thể expose `Ip6InDiscards`, `Ip6InHdrErrors` và counters IPv6 riêng trong proc/sysctl interfaces tùy kernel. Một HTTP client dual-stack có thể chuyển từ IPv6 sang IPv4 (Happy Eyeballs); phải xác định **flow nào thực sự lỗi** rồi xem đúng family.

### 9.5. Một snapshot có thể bỏ mất counter reset

Nếu node/container reboot, network namespace bị tái tạo hoặc counter source reset, con số sau có thể thấp hơn trước. Không dùng công thức delta đơn giản khi interface/container identity không còn giống; ghi boot time, namespace và tính khoảng đo mới từ đầu.

## 10. ss: đi từ counter tổng hợp tới socket của ứng dụng

Một máy có thể có hàng nghìn connections; `TcpRetransSegs +2000` là **toàn stack trong scope đo**, không chứng minh API đang điều tra là nguồn chính. Lệnh `ss` giúp xem **socket state và TCP_INFO** của một số flow cụ thể.

### 10.1. Các lệnh cơ bản

~~~bash
# Tóm tắt TCP/UDP socket states
ss -s

# TCP established sockets, IP/port số
ss -tn state established

# TCP chi tiết; đọc TCP_INFO khi kernel hỗ trợ
ss -tin

# Chỉ destination IP được phép điều tra (cú pháp filter iproute2)
ss -tin 'dst 198.51.100.20'

# Listening TCP sockets, không tự cần PID/process
ss -lnt

# UDP sockets và socket memory details
ss -u -a -m
~~~

`ss -p` có thể liệt kê PID/process hoặc thông tin ứng dụng nhạy cảm và đôi khi cần quyền, vì vậy chỉ dùng khi có quyền và thực sự cần ghép socket→process:

~~~bash
# Chỉ dùng ở máy được phép đọc process metadata
sudo ss -lntp
sudo ss -tunap
~~~

**Không export toàn bộ `ss -tunap` vào ticket công khai**: có thể lộ địa chỉ nội bộ, process names, account, ports và topology. Một socket biến mất trước khi chạy lệnh không có nghĩa nó chưa tồn tại tại thời điểm lỗi.

### 10.2. TCP established: socket queue và TCP_INFO

Một output giả lập:

~~~text
ESTAB  0  12500  192.0.2.10:53124  198.51.100.20:443
    cubic wscale:7,7 rto:280 rtt:80/10 mss:1380 pmtu:1420
    cwnd:10 ssthresh:7 bytes_acked:240000
    retrans:0/5 delivery_rate 2600000bps ...
~~~

Các trường và định dạng phụ thuộc `ss`/iproute2, kernel, congestion-control algorithm và thời điểm lấy snapshot. Đọc theo thứ tự:

- **State:** `ESTAB` nghĩa TCP connection established ở kernel, **không chứng minh TLS/HTTP thành công**.
- **Recv-Q/Send-Q:** trong ESTAB, thể hiện dữ liệu đang chờ đọc/gửi hoặc chưa được ACK theo định nghĩa socket/tool, có thể cho thấy app không drain hoặc data chưa được acknowledged. **Ngữ nghĩa khác ở LISTEN**.
- **`rtt`/`rto`:** ước lượng RTT/retransmission timeout của TCP local; khác latency HTTP ứng dụng.
- **`cwnd`/`ssthresh`:** congestion control state. Một cwnd nhỏ có thể liên quan loss/slow start hoặc app-limited traffic; cần timeline.
- **`mss`/`pmtu`:** kích thước ở transport/path; không suy outer VPN/ISP MTU chỉ từ một socket.
- **`retrans`:** state/counters của TCP flow theo kernel/tool; không xác định hop bị mất.
- **`delivery_rate`:** ước lượng tốc độ chuyển dữ liệu của connection, không tự bằng bandwidth cap của ISP.

### 10.3. ESTAB Send-Q lớn: mạng chậm hay app gửi quá nhanh?

Nếu Send-Q tăng liên tục, có thể do receiver/window nhỏ, congestion/cwnd giới hạn, packet loss, path bandwidth thấp hoặc app tạo dữ liệu nhanh hơn tốc độ truyền. Cần đối chiếu:

1. TCP `rtt`/`cwnd`/`retrans` và receiver advertised window.
2. Interface TX bytes/queue drops, driver/NIC logs.
3. Throughput ở peer và application progress.
4. Server CPU/socket receive buffer/`Recv-Q` nếu có quyền.

**Không kết luận “network outbound drop” chỉ vì Send-Q lớn**. Nếu app gửi 1 GB trong vài giây qua link 20 Mb/s, Send-Q/pace backlog là điều có thể dự đoán, ngay cả khi mạng hoạt động đúng thiết kế.

### 10.4. ESTAB Recv-Q lớn

Recv-Q có thể tăng khi application đọc chậm, event loop bị chặn, CPU/DB overload hoặc bị backpressure từ worker. Nó không nhất thiết chứng minh nhận nhiều hơn khả năng mạng; packet đã tới socket nhưng chưa được ứng dụng xử lý.

Với HTTP/2/gRPC, nhiều RPC streams nằm trên một TCP connection; Recv-Q không chỉ tới một RPC. Nếu recv queue lớn và gRPC deadline tăng, cần application worker/event-loop metrics hoặc proxy gRPC logs, **không mặc định tuning TCP kernel**.

## 11. LISTEN backlog, SYN backlog và TCP connection failures

Một service có thể `ss -lnt` thấy **LISTEN trên 0.0.0.0:443** nhưng nhiều client vẫn gặp connect timeout/refused. Cần phân biệt:

1. **SYN backlog/request queue:** các request ở giai đoạn thiết lập TCP, chịu các cơ chế SYN cookies, retry và policy.
2. **Accept queue:** các TCP connection đã hoàn tất handshake nhưng chưa được application `accept()`; giới hạn bởi listen backlog và kernel caps.
3. **Application worker/accept loop:** có đang gọi `accept()` và xử lý kịp không?
4. **Conntrack/NAT/firewall:** có cho SYN và reply qua không?

### 11.1. Xem socket listen

~~~bash
ss -lnt

# Chọn service port, read-only
ss -lnt 'sport = :443'

# Nếu thực sự cần owner process và có quyền
sudo ss -lntp 'sport = :443'
~~~

Trong nhiều phiên bản Linux, đối với socket `LISTEN`, cột **Recv-Q** thường đại diện số connection đang chờ accept, **Send-Q** là backlog max hiện hành theo socket/kernel. Ở `ESTAB`, hai cột mang nghĩa **khác**; không dùng một công thức cho mọi TCP state. Sự thay đổi do kernel/điều kiện triển khai cần kiểm tài liệu bản đang chạy.

### 11.2. Counter quan trọng

~~~bash
# TCP extended counters
nstat -az

# Kernel warnings theo cùng cửa sổ
sudo journalctl -k -b 0 \
  --since "2026-12-08 10:00:00" \
  --until "2026-12-08 10:05:00" --no-pager
~~~

Theo dõi `TcpExtListenOverflows`, `TcpExtListenDrops`, `TcpExtSyncookiesSent` và socket LISTEN Recv-Q, đồng thời với **SYN/SYN-ACK/ACK và connection accept logs**. Các counters này có thể có quan hệ chồng lấp; **không cộng chúng thành tổng connection failures**. SYN cookies không tự chứng minh DDoS; một service bị CPU starvation cũng có thể khiến listen queues áp lực.

### 11.3. Một câu kết luận tốt hơn

> Trong khoảng 10:00–10:03, `TcpExtListenOverflows` và `TcpExtListenDrops` tăng cùng các đợt client connect timeout. `ss -lnt` cho thấy accept queue gần giới hạn, trong khi process CPU/worker queue cao. Điều này hỗ trợ giả thuyết application chưa accept đủ nhanh. Cần xác minh thêm connection attempts và log proxy; chưa có bằng chứng kết luận có SYN flood.

Đừng tăng `somaxconn`, `tcp_max_syn_backlog` hoặc kernel queue sysctls ngay khi thấy overflow. Nếu application không drain, queue lớn hơn chỉ dời thời điểm lỗi và có thể tăng latency/memory; cần owner change control.

## 12. UDP socket: RcvbufErrors, InErrors và bộ nhớ

UDP không tự retransmit theo cơ chế TCP. Một sender báo gửi datagram thành công **không chứng minh receiver application đã nhận**. Lỗi có thể ở NIC, softnet, firewall, UDP checksum, socket receive queue, application không đọc kịp hoặc UDP datagram quá lớn bị fragmented/PMTUD black hole.

### 12.1. Lệnh đọc socket và protocol counters

~~~bash
# UDP socket list và memory accounting
ss -u -a -m

# UDP sockets listening và states liên quan
ss -lun

# Protocol-wide UDP stats
netstat -su
nstat -az

# Raw counters (header/value pairs)
cat /proc/net/snmp
~~~

Output của `ss -m` có thể chứa `skmem:(r...,rb...,t...,tb...,f...,w...,bl...,d...)` hoặc format tương tự tùy kernel/iproute2. Các trường thường mô tả receive memory, receive buffer budget, transmit memory/budget, forward allocation, queued/dropped accounting; **cần kiểm phiên bản để diễn giải từng ký hiệu**, không áp một bảng cố định cho mọi kernel.

### 12.2. So UDP packet drops ở ba vị trí

~~~text
Receiver NIC:     eth0 RX packets↑, rx_no_buffer? errors?
                       |
                 softnet processed/dropped?
                       |
                 IP/netfilter/UDP stack
                       |
                 UdpRcvbufErrors↑?
                       |
                 UDP socket receive queue
                       |
                 Application read rate
~~~

Một ca UDP ingest:

~~~text
10:00:00 / 10:01:00 (minh họa)
  Interface rx_errors:     0 → 0
  Interface rx_dropped:  10 → 10
  UdpInErrors:         100 → 1300
  UdpRcvbufErrors:      80 → 1250
  Receiver app queue: near full, CPU busy
~~~

**Diễn giải hợp lý:** UDP receive buffer/consumer pressure tại receiver là nghi vấn mạnh vì `UdpRcvbufErrors` tăng và app chậm, **không phải** mọi packet đều rớt trên đường ISP. Nhưng phải xác minh cùng namespace/socket/port và ghi rằng `UdpInErrors` có thể chồng lấp `UdpRcvbufErrors`.

### 12.3. UDP checksum và IP fragmentation

`UdpInCsumErrors` tăng có thể do packet checksum invalid theo stack, nhưng checksum offload/capture artifact có thể khiến Wireshark báo “bad checksum” ở host **mà packet trên dây không sai**. Hãy dùng kernel counters của receiver, NIC driver và capture tại điểm thích hợp thay vì chỉ nhìn màu packet capture.

Non-initial IP fragments có thể thiếu UDP port ở header fragment; capture filter `udp port 443` có thể bỏ phần fragments sau. Nếu nghi gói UDP lớn/MTU, thu đúng IP/ICMP PTB/fragment metadata trong phạm vi được phép; đừng kết luận “UDP không đến” từ file bị capture filter hạn chế.

### 12.4. Không tự tăng socket buffer

Tăng `SO_RCVBUF`, `net.core.rmem_max` hoặc `net.ipv4.udp_mem` có thể che tạm burst nhưng tăng memory pressure, latency hoặc ảnh hưởng nhiều tenant; app vẫn có thể không đọc kịp. Sau khi đo, quyết định cần cải thiện **consumer throughput, batching, flow control, packet rate, CPU placement, memory budget hoặc network path** theo owner, có rollback.

## 13. Conntrack/NAT/firewall: TCP và UDP có thể bị bỏ trước socket

Linux dùng netfilter/conntrack trong nhiều topology NAT, firewall, container và Kubernetes. Nếu connection tracking table đầy, kernel có thể log:

~~~text
nf_conntrack: table full, dropping packet
~~~

**Dấu hiệu:** một số flows TCP new connections thất bại, UDP responses mất, DNS timeout, hoặc packet bị drop ở NAT gateway, dù NIC counters không có CRC errors và backend service vẫn lắng nghe.

### 13.1. Đọc tình trạng table, không đụng rules

~~~bash
# Chỉ đọc nếu những sysctl/proc entries tồn tại và có quyền
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Nếu đã có conntrack CLI và được cấp quyền đọc:
sudo conntrack -S

# Kernel logs trong đúng cửa sổ
sudo journalctl -k -b 0 --since "2026-12-08 10:00:00" \
  --until "2026-12-08 10:05:00" --no-pager
~~~

`conntrack -S` trả thống kê theo khả năng kernel/tool, có thể khác theo CPU/namespace và cần quyền. **Tránh xuất `conntrack -L` toàn bộ** nếu không cần, vì nó có thể lộ thông tin mọi connections của người dùng và NAT tuples; nếu cần phải có phạm vi/ủy quyền cụ thể.

`nf_conntrack_count/max` cho biết trạng thái hiện tại và giới hạn table theo môi trường; **count gần max không tự chứng minh** packet đang bị drop. Muốn kết luận cần thấy **log table full hoặc counters drop/insert_failed phù hợp** trong incident, cùng traffic bắt đầu flow và đường NAT.

### 13.2. Lỗi nào không phải conntrack?

| Quan sát | Conntrack có thể liên quan? | Kiểm tiếp |
| --- | --- | --- |
| Log `table full, dropping packet` cùng lúc new flows fail | Có bằng chứng mạnh | count/max, drop/insert failure, flows bùng nổ, NAT/timeouts |
| TCP established có throughput thấp | Có thể, nhưng không tự giải thích | TCP RTT/window/qdisc/app, conntrack state policy |
| UDP 53 timeout chỉ trong pod | Có thể | Pod DNS path, CNI/NAT, receiver, DNS server |
| TCP port closed/RST ngay sau SYN | Không phải bằng chứng conntrack full | Listener, firewall reject, endpoint log |
| `TcpRetransSegs` tăng trên client | Không đủ chỉ conntrack | Packet capture hai đầu, routing/firewall/MTU |

Không tự tăng `nf_conntrack_max` hay giảm conntrack timeouts trên production để “giải quyết”. Cần hiểu memory footprint, flow lifetime, traffic pattern, DDoS/legitimate burst và phân vùng trách nhiệm gateway/cluster.

## 14. Container, Kubernetes và network namespace: bộ đếm thuộc về ai?

Trên Kubernetes hoặc Docker, ứng dụng chạy trong network namespace riêng. Một container có `eth0` là veth, trong khi host có `ens192` vật lý, `vxlan.calico` hoặc tunnel WireGuard. Một host có nhiều namespaces có thể hiển thị **các bộ đếm không cùng phạm vi**.

### 14.1. Sơ đồ điểm đo

~~~text
Pod namespace
   app socket
        |
   pod eth0 (veth peer)
        |
Host namespace / bridge / CNI hooks
   veth-host → iptables/eBPF → VXLAN/Geneve/WG/IPsec
        |
   host ens192 (physical/virtual NIC)
        |
Underlay node-to-node / cloud network
~~~

**Pod `ip -s link dev eth0`** thường đo veth trong pod; **node `ethtool -S ens192`** đo NIC của node. Nếu app UDP receiver bị `UdpRcvbufErrors` trong **pod netns**, đọc counters tại node namespace có thể không khớp. Một số counters có scope host/per-CPU/netns khác nhau theo kernel; phải ghi **source identity** khi đối chiếu.

### 14.2. Các lệnh read-only trong môi trường được cấp quyền

~~~bash
# Trên node/host: interfaces và routes
ip -br link
ip -4 route
ip -s link

# Nếu admin đã chỉ định sẵn namespace hợp lệ
sudo ip netns exec demo ip -s link
sudo ip netns exec demo ss -tin

# Nếu kubectl đã được cấp quyền và image có công cụ
kubectl get pods -n demo -o wide
kubectl get nodes -o wide
kubectl exec -n demo api-abc123 -c app -- ip -s link
kubectl exec -n demo api-abc123 -c app -- ss -tin
~~~

Tên `demo`/`api-abc123` là placeholder; không giả định các namespace/pod này tồn tại. Không phải mọi Kubernetes namespace tương ứng tên `ip netns` có thể truy cập qua `ip netns exec`. Nếu container image tối giản không có `ip`/`ss`, đó **không phải lỗi mạng**; dùng telemetry host/CNI hoặc debug container theo quy trình được phê duyệt, không tự cấp `privileged`/`NET_ADMIN`.

### 14.3. Log kernel thường ở host, log app nằm trong container

`journalctl -k` trong container thường không truy cập host kernel journal. Trong Kubernetes, kernel là **kernel chung của node**, còn app logs có thể xem qua `kubectl logs` theo RBAC:

~~~bash
# Chỉ khi được cấp quyền đọc log của workload đó
kubectl logs -n demo api-abc123 -c app --since=5m
~~~

Khi node log nói `nf_conntrack: table full` mà chỉ một pod bị lỗi, cần kiểm **node hosting pod, network namespace, CNI policy và traffic pattern**; không gán mọi pod trên cluster đều chịu ảnh hưởng như nhau.

### 14.4. Host counters không cho biết pod nào gây lỗi

Một `rx_dropped +5000` trên node ens192 có thể do tổng traffic của nhiều pods/tenants, underlay overlay hoặc host processes. Muốn gắn với một pod/flow, cần telemetry eBPF/CNI đã được cấp phép, veth per-pod counters, route/NAT mapping và time correlation. Không sử dụng tổng host counters để cáo buộc một application instance đơn lẻ.

### 14.5. Offload và forwarding thay đổi số liệu

Hardware offload, GRO/GSO/TSO, XDP, TC/BPF và SmartNIC có thể làm packet được xử lý/bỏ **trước khi** một số Linux socket/network counters được cập nhật. Thậm chí một packet outer VPN được decapsulate rồi tạo inner packet có các byte/packet counters khác nhau ở mỗi layer. Ghi **đơn vị và tầng** thay vì cố cộng số packets từ pod, host, WAN thành một tổng.

## 15. Kết hợp packet capture và log để khoanh điểm mất

Packet capture là nguồn chứng cứ trực tiếp về **các packet đã đi qua một điểm đo và được collector giữ**. Nó không tự xác nhận packet đã tới ứng dụng hoặc đường WAN toàn tuyến.

### 15.1. Thu header-limited tại host được phép

~~~bash
# Ví dụ đọc/thu số lượng ít, filter hai chiều cho đúng endpoint
sudo tcpdump -ni eth0 -tttt -nn -s 160 -c 100 \
  'host 192.0.2.10 and host 198.51.100.20 and tcp port 443'

# Khi nghi ICMP PTB, cần một capture phù hợp hơn
# tại đúng điểm nhận thông báo; tránh quá hẹp theo host inner.
sudo tcpdump -ni eth0 -tttt -nn -s 160 -c 80 \
  '(icmp or icmp6)'
~~~

**Bảo mật:** Một snaplen nhỏ giảm số byte thu nhưng vẫn có thể chứa IP/hostname, TLS SNI, DNS query, proxy metadata hoặc một phần payload. Không thu indiscriminately, không chia sẻ pcap gốc ngoài phạm vi. Nếu cần phân tích TLS/HTTP payload, ưu tiên endpoint logs được phép; không xuất session secrets để cố giải mã.

### 15.2. Chọn capture điểm A và điểm B

~~~text
Client A ─────────── Gateway G ─────────── Server B
   |                       |                    |
 capture A             capture G            capture B
   |                       |                    |
   └── matching 5-tuple, sequence/ACK, timestamps ──┘
~~~

Nếu thấy SYN rời client A nhưng không đến G, nghi đoạn A→G hoặc capture point/filter. Nếu thấy SYN ở G và B nhưng không thấy SYN-ACK trở về A, xét route/firewall/conntrack/return path. Nếu cả data và ACK đi đủ hai chiều nhưng application vẫn timeout, kiểm TLS/HTTP/gRPC/backend/processing logs.

**NAT/proxy thay 5-tuple**: ghép bằng conntrack mapping, proxy request ID và timing; không dùng `tcp.stream == 3` của hai file như global ID. Các clock phải đồng bộ hoặc báo sai số; nếu không, khoảng delay 3 ms giữa hai captures có thể chỉ là clock skew.

### 15.3. Một packet “không thấy” có nhiều cách giải thích

- Packet thật không đi qua point đó.
- Capture filter quá hẹp, ví dụ `src host CLIENT` bỏ reply.
- Packet đã bị NIC/driver/kernel drop trước capture tap.
- Collector/SPAN/drop/overrun bỏ packet khi thu.
- Traffic đi network namespace/interface/VPN tunnel khác.
- NAT/encapsulation làm IP/port trên wire khác dự đoán.
- Snaplen hoặc dissector không decode field đang lọc.
- Packet xảy ra ngoài cửa sổ capture.

Chỉ khi có đủ điều kiện quan sát mới nói “chưa có dấu hiệu packet đến receiver”. Không biến dữ liệu không thấy thành chứng cứ chắc chắn về một router/firewall cụ thể.

### 15.4. Wireshark filters theo TCP, ICMP và UDP

~~~text
tcp.stream == 3
tcp.stream == 3 && tcp.analysis.retransmission
tcp.stream == 3 && tcp.flags.reset == 1
tcp.flags.syn == 1 && tcp.flags.ack == 0
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
udp.port == 443
quic
~~~

Đây là **Wireshark display filters**, không phải tcpdump capture filters. `tcp.analysis.retransmission` là heuristic của Wireshark, không phải TCP header flag. `quic` match khi dissector nhận diện, còn UDP 443 không tự chứng minh QUIC. ICMP PTB có thể đến VPN gateway thay vì app host.

## 16. Ghép log và counters trong một timeline duy nhất

### 16.1. Thời gian thực và nguồn số liệu

Mỗi lần đo cần có:

~~~text
Incident ID: INC-...
Host/namespace/interface/driver/kernel: ...
Time window (timezone): ...
Protocol, source/dest tuple, direction: ...
Journal messages (timestamp, boot): ...
Interface RX/TX counters at T0 and T1: ...
NIC driver counters T0/T1: ...
Softnet per-CPU changes: ...
qdisc backlog/drops/overlimits: ...
TCP/UDP kernel MIB counters T0/T1: ...
Per-socket ss snapshots (state, queues, RTT, retrans): ...
Application/proxy logs: ...
Packet capture points and snaplen/filter/drops: ...
~~~

**Đừng trộn** counters trên máy A tại 10:00–10:01 với counters trên máy B tại 10:05–10:06 nếu incident chỉ kéo dài đến 10:02. Nếu NTP không đồng bộ, phải ghi offset/uncertainty; không tự coi events cách nhau vài ms là nguyên nhân-kết quả.

### 16.2. Ma trận kiểm chứng đa nguồn

| Gợi ý từ log/counter | Nguồn đối chiếu | Điều có thể khoanh vùng |
| --- | --- | --- |
| `NETDEV WATCHDOG` trùng TX timeout | `ethtool -S` TX queue, driver/firmware logs, NIC/switch state | TX NIC/driver/firmware path |
| `rx_crc_errors` tăng đồng thời link flaps | Switch PHY/FCS, cable/transceiver status | L2/physical link |
| `softnet_stat dropped` tăng, NIC RX errors ổn | Per-core softirq, IRQ/CPU, packet rate | Host receive-processing saturation |
| `UdpRcvbufErrors` tăng, receiver CPU cao | `ss -u -a -m`, app read rate, incoming pcap | UDP socket delivery/backpressure |
| `TcpExtListenOverflows` tăng | `ss -lnt` accept queue, app worker logs, SYN capture | Listen/accept pressure |
| `nf_conntrack table full` | count/max, `conntrack -S`, NAT flow rates | Stateful firewall/NAT capacity |
| `tc qdisc dropped` tăng | Per-class QoS, egress packet capture, destination loss | Local egress queue drops |
| `TcpRetransSegs` tăng | Per-flow `ss -tin`, TCP sequence/ACK, captures both ends | TCP recovery/loss candidate; hop not yet known |
| HTTP `502` mà TCP stable | Proxy upstream logs, backend health, request IDs | Application/upstream failure vs transport |

### 16.3. Không dùng metric A để tính tỷ lệ của metric B khi scope khác

Giả sử tổng NIC RX traffic trên host 100.000 packets/s, nhưng `UdpRcvbufErrors` thuộc UDP socket của một namespace ứng dụng và tăng 1000/s. Không thể nói “1% packets trên NIC bị UDP drop” nếu tất cả 100.000 NIC packets gồm TCP, overlay và tenants khác. Tỷ lệ chỉ có ý nghĩa khi **cùng population/đơn vị và cùng time window**.

### 16.4. Ghi “không quan sát được” là kỹ thuật tốt

Nếu không có quyền đọc host `journalctl` hoặc ISP firewall counters, ghi rõ:

> Không có telemetry của gateway tại 10:01, nên chưa thể loại trừ drop trên WAN. Host receiver có `UdpRcvbufErrors +900` trong 1 phút và app consumer CPU cao; ưu tiên kiểm receiver path, đồng thời đề nghị team network lấy counter tương ứng ở gateway.

Việc thừa nhận giới hạn giúp Prime/đội vận hành xác định **bằng chứng còn thiếu**, thay vì gán nguyên nhân theo cảm tính.

## 17. Quy trình quyết định từ triệu chứng đến lớp lỗi

~~~text
Ứng dụng mất kết nối, chậm hoặc timeout
                       |
                       v
            Xác minh DNS/IP/route/port
                       |
                       v
         Thu kernel log + counters theo T0/T1
         (đúng boot/namespace/interface/flow)
                       |
                       v
            Có link/driver errors?
            | Có → PHY/NIC/driver & switch
            | Không/chưa rõ
            v
            Softnet/CPU/RX ring drops tăng?
            | Có → NAPI/IRQ/packet rate/backlog
            | Không/chưa rõ
            v
            IP/conntrack/firewall drops?
            | Có → state/routing/policy/NAT
            | Không/chưa rõ
            v
            TCP listen/retrans/window hoặc UDP
            RcvbufErrors/socket queue bất thường?
            | Có → transport/socket/app receive path
            | Không/chưa rõ
            v
            TX qdisc/shaper/driver drops?
            | Có → egress class/rate/driver
            | Không/chưa rõ
            v
            Đối chiếu packet ở hai điểm,
            TLS/HTTP/gRPC/proxy/app logs
                       |
                       v
            Root-cause hypothesis có thể bác bỏ
            + evidence + hạn chế + rollback
~~~

### 17.1. Tám bước thực địa

**Bước 1 — Khóa symptom.** Ghi client IP, server, DNS/hostname, TCP/UDP port, application error nguyên văn và thời gian có timezone. Tách “TCP connect timeout”, “TLS alert” và “HTTP 504” trước khi đọc counters.

**Bước 2 — Chọn scope.** Host/VM/container/pod/node nào thực sự xử lý luồng? `eth0` là physical, veth hay tunnel? `ip route get` và network namespace nào đúng?

**Bước 3 — Thu baseline read-only.** Kernel journal trong cửa sổ, `ip -s -s link`, `ethtool -S`, `tc -s`, `nstat -az`, `ss`. Ghi kernel/driver version, boot và tool availability.

**Bước 4 — Lấy delta có kiểm soát.** So T0/T1 cùng counter, không reset, đúng time window; xem rx/tx errors/drops, NIC queues, softnet và TCP/UDP counters. Không dùng cumulative count để quy kết incident hiện tại.

**Bước 5 — Định vị điểm mất.** Dựa vào log/counters chọn hai điểm capture gần nhất có quyền (host→gateway, gateway→peer, pod→node); kiểm cả hai chiều và NAT/tunnel.

**Bước 6 — Gắn về socket/app.** TCP `ss -tin`, listen backlog, UDP skmem, gRPC/HTTP/proxy logs, CPU/worker and network namespace. Một TCP retransmission không tự là lỗi ứng dụng.

**Bước 7 — Đặt giả thuyết cạnh tranh.** Ví dụ RX ring overflow vs UDP socket overflow; conntrack vs backend listen queue; WAN PMTU vs local retransmission; qdisc drop vs app bottleneck. Thiết kế phép kiểm **có thể bác bỏ** mỗi giả thuyết.

**Bước 8 — Báo cáo và thay đổi tối thiểu.** Ghi evidence positive, unknowns, owner, change control, rollback; kiểm lại cùng workload/time/metrics sau khi thay một biến. Không tự sửa kernel sysctls, ring sizes hoặc application timeouts đồng loạt.

## 18. Mười hai tình huống chẩn đoán có lời giải

### Tình huống A — Link flap khiến TCP reset rồi hồi phục

**Bối cảnh giả định:** Khoảng 10:02 nhiều TCP connections tới host cùng lúc timeout; sau vài giây phần lớn tự kết nối lại. NIC server là `ens192`.

**Bằng chứng:** `journalctl -k` có `Link is Down` rồi `Link is Up` đúng 10:02, switch peer log cùng sự kiện, `ethtool -S` có PHY/FCS hoặc link event counters thay đổi. Client capture thấy khoảng gap/timeout theo cùng thời gian.

**Nhận định:** Sự cố **link state/PHY/driver tại chặng vật lý** được hỗ trợ rõ, nhưng chưa xác định dây hay switch port hay transceiver. Kiểm đầu cáp/switch vendor telemetry và maintenance history; không tăng TCP timeout rồi bỏ qua link flaps.

### Tình huống B — NETDEV WATCHDOG ở TX queue, không phải DNS

**Bối cảnh:** Một VM host gửi nhiều backup TCP, rồi bỗng lưu lượng outbound đứng. Một số DNS lookups cũng timeout vì toàn path gián đoạn.

**Bằng chứng:** Kernel `NETDEV WATCHDOG: ... transmit queue ... timed out` đúng cửa sổ; driver `tx_timeout_count` tăng, TX sent bytes plateau, interface driver reset; DNS resolver và API remote vẫn hoạt động từ host khác.

**Nhận định:** **TX driver/NIC queue path** là nghi vấn mạnh. Cần phiên bản NIC driver/firmware, hypervisor, CPU/interrupt/queue stats, vendor errata; không coi DNS timeout là DNS server hỏng chỉ vì ứng dụng báo không resolve được.

### Tình huống C — RX CRC tăng nhưng một API dùng interface khác

**Bối cảnh:** `eth0` có `rx_crc_errors` tăng theo giờ. API đang điều tra route qua `wg0` và outer peer thực đi `ens192`.

**Bằng chứng:** `ip route get`/flow tracing xác định API qua `ens192`; CRC tăng trên `eth0` phục vụ storage VLAN khác, không trùng packet/flow/time. Counters của `ens192` bình thường.

**Nhận định:** CRC của `eth0` là vấn đề thật cần owner kiểm, nhưng **chưa có liên hệ nhân quả** với timeout của API. Không sửa sai interface; tiếp tục xem VPN, route, TCP/TLS và backend.

### Tình huống D — Softnet drops tăng khi packet-rate bùng nổ

**Bối cảnh:** UDP ingest trên node bắt đầu mất dữ liệu khi traffic tăng mạnh; NIC `rx_crc_errors` bằng 0.

**Bằng chứng:** `/proc/net/softnet_stat` dropped/time_squeeze trên một số CPU tăng mạnh theo thời gian; CPU `%soft` cao, per-queue RX packet rate tăng, app socket metrics chưa đủ giải thích toàn bộ loss.

**Nhận định:** **NAPI/softirq/receive-processing pressure** có bằng chứng. Cần xác minh per-CPU mappings, IRQ/RSS, NIC ring và packet capture/counters ở các tầng; không kết luận lỗi PHY và không tự đổi IRQ affinity trước khi đo.

### Tình huống E — UDP RcvbufErrors chứ không phải ISP policer

**Bối cảnh:** DNS-like UDP service nhận nhiều datagrams, client báo timeout nhưng network interface RX errors không tăng.

**Bằng chứng:** `UdpInErrors` và `UdpRcvbufErrors` tăng trong namespace receiver, socket skmem/Recv-Q bão hòa, app process CPU/event-loop busy; capture tại NIC thấy phần lớn datagrams đến server.

**Nhận định:** **Receive socket buffer/consumer backlog** là hướng chính. Kiểm application read rate, batch/CPU/queue trước; không cộng `UdpInErrors + UdpRcvbufErrors` và gọi là tổng loss WAN.

### Tình huống F — Listen queue overflow khi ứng dụng quá tải

**Bối cảnh:** HTTPS service `LISTEN` trên 443 nhưng client connect timeout khi peak traffic.

**Bằng chứng:** `TcpExtListenOverflows`/`ListenDrops` tăng đúng giờ cao điểm, `ss -lnt` accept queue cao, worker CPU/queue tăng, firewall/NIC logs không thấy lỗi cùng mức. Kernel có thể log `Possible SYN flooding`.

**Nhận định:** **Listen/accept pressure** là giả thuyết mạnh, chưa có bằng chứng tấn công. Cần kiểm worker accept loop, backlog behavior và capacity; không tự tăng backlog/sysctls và nói đã sửa root cause.

### Tình huống G — Conntrack table full trên NAT gateway

**Bối cảnh:** Pod gửi DNS/HTTPS qua NAT gateway bị timeout không ổn định; backend vẫn online và nhận traffic từ site khác.

**Bằng chứng:** Gateway kernel log `nf_conntrack: table full, dropping packet`, count gần max, conntrack drops/insert_failed tăng; local pod NIC không CRC. Các new connections bị ảnh hưởng hơn established connections.

**Nhận định:** **Conntrack capacity** ở gateway được hỗ trợ. Xem flow churn/timeouts/owner policy và impact; không chỉ đổi DNS server hoặc nâng nf_conntrack_max mà chưa phân tích memory, NAT và traffic nguồn.

### Tình huống H — TCP retransmission tăng nhưng không có local NIC errors

**Bối cảnh:** Người dùng báo truyền file VPN chậm, server có `TcpRetransSegs` tăng và `ss -tin` retransmissions cho flow liên quan.

**Bằng chứng:** Local NIC CRC/drop bằng 0; capture hai điểm cho thấy data segment rời tunnel sender nhưng không tới receiver; ICMPv4 Frag Needed/IPv6 PTB có thể bị filter ở đường về.

**Nhận định:** **Remote path/MTU/firewall/congestion** vẫn là nghi vấn, không phải vì local NIC không lỗi mà mạng tốt. Cần outer/inner MTU, PMTUD, đúng chiều, TCP sequence/ACK; không suy ngay “ISP drop”.

### Tình huống I — qdisc shaping overlimits tăng nhưng không có drop

**Bối cảnh:** Một dịch vụ chỉ upload được ~25 Mb/s, trong `tc -s qdisc` có rate 25Mbit, `overlimits` tăng, dropped gần như không tăng.

**Bằng chứng:** Qdisc nằm trên đúng egress interface, sent bytes delta ~25 Mb/s, qdisc configured rate 25 Mbit/s, backlog/overlimits tăng khi tải. CPU/NIC không bão hòa.

**Nhận định:** **Local shaping cap** là khả năng có chứng cứ mạnh; `overlimits` không đồng nghĩa packet dropped. Kiểm owner/policy business before change; không gọi ISP throttling khi local shaper đang áp.

### Tình huống J — Host counters sạch nhưng HTTP 502 do upstream

**Bối cảnh:** Client HTTPS trả 502. Linux proxy NIC RX/TX errors/drops ổn, TCP client→proxy established, TLS records trao đổi bình thường.

**Bằng chứng:** Proxy upstream log cho thấy connection refused tới backend `203.0.113.20:8443`; backend không lắng nghe đúng port sau rollout. Không có ListenOverflows trên proxy.

**Nhận định:** Lỗi thuộc **upstream listener/config** và proxy translation, không phải kernel network drop ở client leg. Đọc log endpoint đúng chặng và xác nhận socket LISTEN ở backend; không tối ưu NIC để chữa 502.

### Tình huống K — Node có rx_dropped nhưng pod receiver không bị ảnh hưởng

**Bối cảnh:** `ip -s link` ở Kubernetes node cho thấy `rx_dropped` lớn, trong khi một pod gRPC gặp deadline exceeded; đội vận hành gán cả hai cho nhau.

**Bằng chứng:** Node `ens192` drops tích lũy từ vài ngày trước, không tăng trong incident. Pod CPU và application queue tăng đúng lúc; pod `ss -tin` có Recv-Q/Send-Q liên quan workload.

**Nhận định:** **Không có tương quan thời gian** giữa node counter cũ và pod lỗi. Hướng điều tra nên chuyển sang worker/HTTP2/gRPC flow control và pod namespace metrics, đồng thời theo dõi node drops bằng delta thực.

### Tình huống L — Capture thấy “bad TCP checksum” do offload

**Bối cảnh:** Wireshark trên host báo nhiều TCP checksum bad; khách hàng nghi lỗi đường truyền gây API failures.

**Bằng chứng:** NIC đang bật checksum offload/TSO, pcap được bắt trước khi checksum hoàn thiện; server capture ở điểm khác không thấy checksum errors tương ứng, NIC RX CRC/FCS counters không tăng.

**Nhận định:** Đây có thể là **capture/offload artifact**, không tự chứng minh data corruption trên dây. Cần so `ethtool -k`, capture ở điểm khác và kernel counters; không tắt offload trên production chỉ để thay nhãn Wireshark.

## 19. Những bẫy phổ biến khi đọc kernel logs và counters

1. **Coi giá trị counter tích lũy là lỗi vừa xảy ra.** Phải lấy T0/T1 delta cùng cửa sổ.
2. **Coi `dmesg` và `journalctl -k` là hai nguồn độc lập.** Chúng có thể phản ánh cùng kernel event.
3. **Chỉ xem `-p err` rồi nói không có link flaps.** Link state messages có thể là info/warning tùy driver.
4. **Không thấy log nghĩa không có drop.** printk ratelimit/retention/normal drop không nhất thiết được log.
5. **Coi `RX dropped` bằng CRC lỗi vật lý.** Driver/kernel semantics khác và có drops ở nhiều tầng.
6. **Coi `TcpRetransSegs` chỉ ra một router hỏng.** Đây là TCP stack counter của nhiều flows.
7. **Cộng `UdpInErrors` và `UdpRcvbufErrors` thành total loss.** Các counters có thể chồng lấp.
8. **Cộng NIC, softnet, qdisc và socket drops.** Khác scope, tầng và accounting.
9. **Nhìn một CPU average thấp mà loại softirq pressure.** Có thể bão hòa một RX/NAPI CPU.
10. **Coi `tc overlimits` bằng packet drops.** Thường là shaping rate/token behavior.
11. **Nhầm LISTEN Recv-Q/Send-Q với ESTAB.** State-dependent semantics.
12. **Lấy host `/proc/net/snmp` làm per-pod UDP counters.** Namespace scope có thể khác.
13. **Không biết `eth0` là veth hay physical NIC.** Tên interface không nói tầng.
14. **Nối `tcp.stream == N` giữa nhiều pcap như global ID.** Stream index chỉ trong file.
15. **Coi bad checksum trong pcap là on-wire checksum failure.** Offload/capture point có thể gây artifact.
16. **Lấy một `nf_conntrack_count` gần max làm chứng cứ full table drop.** Cần log/counter delta.
17. **Thấy `Possible SYN flooding` rồi kết luận có tấn công.** Có thể là overload bình thường.
18. **Lấy `ss -s` làm throughput của một service.** Nó tổng hợp trạng thái nhiều sockets.
19. **Coi TCP ESTAB là HTTP/gRPC request đã thành công.** Transport khác application outcome.
20. **Đổi sysctl, ring size, qdisc và timeout cùng lúc.** Mất khả năng xác định nguyên nhân và dễ tạo tác dụng phụ.
21. **Không xét NAT/VRF/policy routing/IPv6.** Một packet có thể đi path khác dự đoán.
22. **Không ghi boot/timezone/clock skew.** Dễ ghép sự kiện không cùng thời điểm.
23. **Tin một pcap không thấy packet là packet chưa từng tồn tại.** Capture filter/drop/namespace/encapsulation có thể loại.
24. **Chia sẻ journal/ss/pcap nguyên bản không kiểm duyệt.** Có thể lộ topology, process names, IP, secrets, dữ liệu người dùng.

## 20. Mẫu báo cáo sự cố có thể kiểm chứng

~~~text
Incident ID / symptom / phạm vi user & service: ...
Ngày giờ/UTC offset, cửa sổ T0/T1, clock uncertainty: ...
Host/node, kernel, boot, NIC driver/firmware: ...
Namespace/container/pod, network path và routing context: ...
IP/port/protocol/source/destination, direction, NAT/VPN: ...
Interface names và vai trò (physical/veth/tunnel): ...
Ứng dụng/HTTP/gRPC/TLS error nguyên văn: ...

Kernel log source journalctl/dmesg và query/window: ...
Kernel event timestamps + full message/context: ...
Link speed/duplex/UP state, driver errors/resets: ...
ip link RX/TX bytes/packets/errors/dropped T0→T1: ...
ethtool -S driver-specific counters T0→T1: ...
softnet_stat per-CPU processed/drop/time_squeeze deltas: ...
qdisc/class counters, drop/backlog/overlimits deltas: ...
/proc/net/snmp/netstat/nstat TCP/UDP/IP deltas: ...
Conntrack count/max/drops và matching flow scope: ...

ss TCP states, Recv-Q/Send-Q, RTT/cwnd/retrans/pmtu: ...
ss UDP socket memory/drops/listeners: ...
TCP ListenOverflows/ListenDrops/Syncookies counters: ...
App worker/CPU/DB/proxy/request ID logs: ...
Capture points, filters, snaplen, pcap collector drops: ...
TCP sequence/ACK, ICMP PTB, DNS, TLS/HTTP findings: ...
Exact method for matching two captures and clocks: ...

Positive evidence for hypothesis A: ...
Contradictory evidence / hypothesis B: ...
Missing permissions/telemetry/uncertainty: ...
Minimum safe next test with owner and thresholds: ...
Change approval, rollback, post-change validation plan: ...
~~~

### 20.1. Viết kết luận phân biệt quan sát và suy luận

| Mức | Cách diễn đạt tốt | Không nên viết |
| --- | --- | --- |
| Quan sát | “`UdpRcvbufErrors` +880 trong 60 giây tại namespace receiver.” | “Mạng mất 880 packets vì ISP.” |
| Tương quan | “UDP socket drops tăng trùng thời điểm worker CPU cao.” | “CPU chính là nguyên nhân đã chắc chắn.” |
| Giả thuyết | “Socket buffer/consumer không drain kịp là nghi vấn ưu tiên.” | “Tăng rmem chắc chắn chữa.” |
| Đối chứng | “NIC CRC không tăng; ICMP/path metrics chưa đủ để loại remote loss.” | “NIC errors=0 nên network tốt tuyệt đối.” |
| Xác minh | “Sau sửa app worker theo change approved, cùng test giảm drops về 0.” | “Đã sửa xong vì restart server.” |

Phân biệt **đã quan sát**, **có bằng chứng ủng hộ**, **chưa đủ chứng cứ** và **đã kiểm chứng sau thay đổi**. Chẩn đoán Linux thành công không đòi mọi counter bằng 0; nó đòi phân biệt đúng một triệu chứng cụ thể với nguồn dữ liệu tương ứng.

### 20.2. An toàn, quyền và ranh giới thao tác

Các lệnh `journalctl`, `ip -s`, `ethtool -S`, `tc -s`, `nstat`, `ss` là **đọc** theo cấu hình minh họa. Một số cần quyền root/network namespace; xin quyền chính thức thay vì tự sửa capability/security policy. Không chạy các lệnh ghi như `sysctl -w`, `ethtool -G/-K/-L`, `tc qdisc replace`, thay iptables/nftables hoặc bật kernel debug tracing quá mức trên production để “thử”.

Packet captures và socket/process metadata có thể chứa địa chỉ nội bộ, hostname, tokens/headers, TLS SNI, user identity, container names. Giới hạn capture scope/packet count/snaplen, che dữ liệu nhạy cảm và chỉ chia sẻ theo quyền, retention, quy trình sự cố.

## 21. Câu hỏi tự kiểm tra

**Câu 1.** `journalctl -k` và `dmesg` có phải hai nguồn độc lập để xác minh kernel event?

**Đáp án:** Không mặc định. Chúng có thể cung cấp cùng kernel messages từ journal/ring buffer, khác khả năng lưu lịch sử/format/quyền. Cần nguồn khác như driver counters hoặc switch log để đối chứng độc lập.

**Câu 2.** `RX dropped = 10000` có chứng minh vừa mất 10000 packet trong incident không?

**Đáp án:** Không. Thường là counter tích lũy; phải lấy delta T0/T1 cùng interface/namespace và kiểm reset/driver semantics.

**Câu 3.** `rx_crc_errors` tăng trùng link flaps gợi ý tầng nào?

**Đáp án:** Tầng nhận frame/PHY/L2 hoặc driver reporting liên quan; đối chiếu switch port, cable/transceiver và interface thật trên đường của flow.

**Câu 4.** NIC RX errors=0 có loại trừ UDP receive buffer drops không?

**Đáp án:** Không. UDP drops có thể xảy ra sau NIC tại network stack/socket; xem `UdpRcvbufErrors` và `ss -u -a -m`.

**Câu 5.** `TcpRetransSegs` tăng xác định được router WAN nào drop không?

**Đáp án:** Không. Đây là TCP retransmission counter ở local stack, thường tổng nhiều flows; cần per-flow TCP_INFO/capture hai điểm và route/PMTUD evidence.

**Câu 6.** `UdpInErrors +1200` và `UdpRcvbufErrors +1100` có phải mất 2300 datagrams?

**Đáp án:** Không. Counters có thể chồng lấp; không cộng nếu chưa hiểu accounting trên kernel đang dùng.

**Câu 7.** `TcpExtListenOverflows` tăng có chứng minh SYN flood attack?

**Đáp án:** Không. Có thể accept backlog/worker quá tải, traffic burst hợp pháp hoặc SYN backlog; cần SYN/accept logs, queue snapshots và traffic profile.

**Câu 8.** `ss -lnt` với LISTEN Recv-Q/Send-Q khác `ss -tin` ESTAB thế nào?

**Đáp án:** LISTEN thường hiển thị số connection chờ accept và backlog max; ESTAB phản ánh bytes queued/read/unacknowledged theo socket semantics. Không đọc như cùng một đại lượng.

**Câu 9.** `tc -s qdisc` báo `overlimits +3000`, có chắc mất 3000 packet?

**Đáp án:** Không. Với nhiều qdisc shaping, overlimit là sự kiện phải trì hoãn do rate/token; xem `dropped`, queue/sent counters và semantics qdisc.

**Câu 10.** `NETDEV WATCHDOG` liên quan lớp nào trong sơ đồ?

**Đáp án:** Thường liên quan TX driver/NIC transmit queue không tiến triển trong thời gian mong đợi; cần driver reset, TX queue/NIC/switch telemetry và kernel version.

**Câu 11.** `/proc/net/softnet_stat` có luôn cùng số cột và cùng nghĩa qua mọi kernel?

**Đáp án:** Không. Format và ý nghĩa cột phụ thuộc kernel; thường có processed/dropped/time_squeeze nhưng phải kiểm source/version khi phân tích hoặc viết parser.

**Câu 12.** Softnet dropped tăng nhưng NIC CRC=0; hướng điều tra?

**Đáp án:** CPU softirq/NAPI/network backlog pressure, per-CPU packet rate, RSS/IRQ affinity và receive path, không tự cho là lỗi dây.

**Câu 13.** `nf_conntrack_count` gần `nf_conntrack_max` đủ kết luận table full đang drop?

**Đáp án:** Chưa. Cần kernel log/counters drop/insert_failed trùng cửa sổ, đúng gateway/namespace, traffic attempts và NAT scope.

**Câu 14.** UDP application không nhận datagrams nhưng sender `sendto()` thành công; có nghịch lý không?

**Đáp án:** Không. UDP sender success không bảo đảm delivery; datagram có thể mất ở NIC, network, firewall, softnet, UDP socket receive buffer hoặc app.

**Câu 15.** Host `/proc/net/snmp` có luôn phản ánh đúng pod riêng đang điều tra không?

**Đáp án:** Không mặc định. Phải biết network namespace/kernel statistic scope và thu tại namespace hoặc telemetry thích hợp.

**Câu 16.** Vì sao node `rx_dropped` lớn không chứng minh pod X bị ảnh hưởng?

**Đáp án:** Cumulative drops có thể ở thời gian khác, flow/tenant khác hoặc interface khác. Cần delta cùng incident, pod/veth mapping và app/transport evidence.

**Câu 17.** Một TCP socket `ESTAB` có đồng nghĩa TLS và HTTP thành công không?

**Đáp án:** Không. ESTAB chỉ xác nhận TCP state ở kernel; TLS certificate/auth và HTTP/gRPC status phải xác minh tại tầng trên.

**Câu 18.** `ss -tin` có `rtt` và `cwnd` cho flow; có xác định được capacity ISP không?

**Đáp án:** Không trực tiếp. Đây là socket/transport metrics; cần path capacity/rate policy, interface throughput và nhiều measurements.

**Câu 19.** Tại sao pcap trên host có thể báo TCP checksum lỗi dù wire packet hợp lệ?

**Đáp án:** Checksum offload có thể tính checksum ở NIC sau thời điểm capture; cần kiểm `ethtool -k` và capture/counters ở điểm khác.

**Câu 20.** Packet không xuất hiện trong pcap có chứng minh client không gửi không?

**Đáp án:** Không. Sai capture point/filter, tunnel/NAT, SPAN/kernel capture drops, time window hoặc packet bị loại trước tap đều có thể khiến nó vắng mặt.

**Câu 21.** TCP retransmissions tăng trong khi local NIC errors=0; có thể có lỗi mạng không?

**Đáp án:** Có. Loss/MTU/congestion ở hop xa hoặc chiều ACK vẫn có thể xảy ra; đối chiếu hai capture points, ICMP PTB và flow state.

**Câu 22.** Một UDP socket skmem receive queue đầy có thể do những nguyên nhân nào?

**Đáp án:** Application read rate chậm, CPU/event loop/worker blocked, packet bursts, insufficient buffering hoặc nhiều nguồn cùng gửi; cần kiểm receiver CPU/queue và incoming rate.

**Câu 23.** Vì sao không cộng NIC dropped, softnet dropped và UDP socket dropped?

**Đáp án:** Khác tầng, phạm vi, accounting và có thể ghi nhận những population/chồng lấp; không đại diện số packet end-to-end unique nếu cộng cơ học.

**Câu 24.** Các thông tin tối thiểu để ghép một kernel log với socket lỗi là gì?

**Đáp án:** Host/kernel boot, timezone/time window, network namespace, interface/queue, protocol và 5-tuple, direction, T0/T1 counter deltas, log/app event ID và độ lệch clock.

**Câu 25.** Khi nào một `Possible SYN flooding` log được xem là bằng chứng tấn công?

**Đáp án:** Một dòng log không đủ; cần traffic pattern, source distribution, SYN/ACK/accept behavior, listen counters, security signals và đối chứng legitimate workload.

**Câu 26.** `ip -s link` và `/sys/class/net/.../statistics` là hai nguồn độc lập?

**Đáp án:** Thường không: chúng có thể lấy từ cùng net_device statistics. Dùng cả hai để xem chi tiết/format chứ không gọi là xác nhận độc lập.

**Câu 27.** Khi T1 counter nhỏ hơn T0, cần làm gì?

**Đáp án:** Kiểm reboot/driver reset/interface recreation/counter wrap/namespace change; không tính delta âm hay lấy trị tuyệt đối tùy tiện. Thiết lập baseline mới.

**Câu 28.** `ss -u -a -m` và `netstat -su` khác nhau về phạm vi?

**Đáp án:** `ss` có thể xem socket cụ thể và memory/queue metrics; `netstat -su` tổng hợp UDP protocol counters trong scope của công cụ/namespace.

**Câu 29.** HTTP `502` nhưng TCP client→proxy bình thường; nên đo gì?

**Đáp án:** Proxy upstream logs/request ID, backend listener/health, connection từ proxy→backend và app errors, không quy trực tiếp local NIC lỗi.

**Câu 30.** Một đề xuất tăng `net.core.rmem_max` có thể bỏ qua vấn đề gì?

**Đáp án:** Consumer không đọc socket đủ nhanh, CPU bottleneck, packet rate, flow control và memory cost; cần phép đo và thay đổi có owner/rollback.

## 22. Bài tập tổng hợp có kiểm chứng

Thực hành trong **lab được cấp quyền** hoặc dùng dữ liệu log/counters đã ẩn danh. Không tạo packet flood, SYN flood, UDP burst ngoài hạn mức; không thay sysctl, qdisc hay driver trên production.

### Bài A — Từ snapshot sang delta

Giảng viên đưa hai bộ output `ip -s link`, `ethtool -S` và `nstat -az` tại 10:00 và 10:01 trên cùng host. Tính delta RX/TX bytes, drops/errors, TCP retrans và UDP receive buffer errors. Ghi **đơn vị và scope** từng counter; đánh dấu những phép chia có mẫu số chưa đủ chắc chắn. Nếu counter giảm sau driver reset, giải thích vì sao phải tách hai epoch.

### Bài B — Phân biệt NIC, softnet và UDP socket

Phân tích ba tình huống giả định:

1. `rx_crc_errors` và link flaps tăng.
2. `softnet_stat dropped` tăng trong khi NIC CRC không tăng.
3. `UdpRcvbufErrors` tăng với socket receive queue và CPU receiver cao.

Với mỗi tình huống, nêu **điểm xử lý packet** được nghi, nguồn chứng cứ độc lập và một giả thuyết cạnh tranh. Không gộp tất cả thành “lỗi mạng”.

### Bài C — Listen backlog vs conntrack

Một máy API có client connect timeouts. Dữ liệu lab gồm `TcpExtListenOverflows`, `ListenDrops`, `nf_conntrack_count/max`, `journalctl -k`, `ss -lnt` và application accept logs. Lập hai giả thuyết:

- **H1:** accept backlog/application worker quá tải.
- **H2:** conntrack NAT table full ở gateway.

Thiết kế một phép đo **tại đúng host/gateway** và một kết quả có thể bác bỏ mỗi giả thuyết. Không tăng backlog hoặc nf_conntrack_max chỉ dựa một counter.

### Bài D — Tách lỗi DNS/TLS/HTTP khỏi transport

Một client báo “không vào được API”: DNS đã trả đúng A/AAAA, TCP SYN/SYN-ACK hoàn tất, TLS handshake có records, nhưng proxy trả 502. Đối chiếu `ss -tin`, NIC counters, kernel log và proxy/backend logs để phân biệt:

- TCP/PMTU/retransmission path issue;
- TLS certificate/mTLS handshake issue;
- Proxy upstream/backend listener issue.

Chỉ phát biểu mức độ đã chứng minh từ dữ liệu được cho; không suy HTTP status từ pcap TLS ciphertext.

### Bài E — Đọc cùng luồng ở pod và node

Sử dụng mô hình pod veth → host eBPF/CNI → VXLAN/underlay NIC. Thu trạng thái `ip -s link` và TCP/UDP counters **tại hai namespaces** trong một cửa sổ ngắn. Giải thích tại sao bytes/packets không bằng nhau khi encapsulation và offload, và tại sao node RX dropped không tự thuộc một pod.

### Bài F — Báo cáo root cause và phép thử sau thay đổi

Viết báo cáo theo mẫu ở phần 20. Ghi **một giả thuyết được chứng cứ hỗ trợ**, **một giả thuyết cạnh tranh**, **những dữ kiện chưa có**, **phép thử có giới hạn**, owner/phê duyệt/rollback và metric để xác minh. Nếu sự cố chưa thể xác minh do thiếu gateway counters, phải ghi rõ blocker, không đặt trạng thái “root cause confirmed”.

**Tiêu chí đạt:** Học viên giải thích được sự khác biệt giữa **sự kiện kernel log**, **counter lỗi interface/driver**, **counter IP/TCP/UDP tổng hợp**, **trạng thái per-socket**, **qdisc/softnet**, và **số liệu packet/application**; đối chiếu được **đúng thời điểm, đúng namespace và đúng hướng**, không cộng counters sai và không đề xuất tuning làm mất khả năng khoanh vùng.
