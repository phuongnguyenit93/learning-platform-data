# Lưu cấu hình cùng bộ đếm trước sau phép thử có kiểm soát

Một ứng dụng Linux thỉnh thoảng mất kết nối. Kỹ sư chạy `ip -s link` lúc 10:30, thấy `rx_dropped=128947` rồi kết luận “NIC vừa làm mất gần 129 nghìn packet”. Trên thực tế đây có thể là bộ đếm **tích lũy từ khi interface được tạo**, chịu ảnh hưởng rất nhiều lưu lượng khác, không cho biết số packet mất trong lúc ứng dụng lỗi lúc 10:05. Một lần khác, người vận hành so ảnh chụp trước và sau phép thử nhưng vô tình lấy **hai network namespace khác nhau**, dẫn tới một chênh lệch tưởng tượng. Đây là những sai sót phổ biến khi chẩn đoán mạng chỉ bằng một lệnh và một con số.

Bài thuộc chương **Chẩn đoán Linux**, mô-đun **NETWORK_TROUBLESHOOTING**, với mục tiêu hình thành quy trình đo lường có thể kiểm chứng: xác định triệu chứng và phạm vi, chụp **cấu hình mạng cùng bộ đếm tại thời điểm trước**, thực hiện **một phép thử nhỏ có kiểm soát**, chụp lại **đúng cùng nguồn số liệu tại thời điểm sau**, tính delta và đối chiếu với packet/log ứng dụng để khoanh vùng lỗi từ DNS, IP, route, TCP/TLS đến HTTP. Đây không phải bài hướng dẫn “thử sửa bằng cách flush, restart hoặc tắt firewall”.

> **Nguyên tắc an toàn:** mọi IP `192.0.2.10`, `198.51.100.20`, `203.0.113.10`, `2001:db8::/32` và hostname `api.demo.example` dưới đây chỉ mang tính tài liệu. Không gửi probe đến chúng như endpoint Internet thật. Những lệnh quan sát là read-only đối với cấu hình mạng; **thao tác lưu bằng chứng vẫn ghi file**, có thể chứa IP nội bộ, route, DNS, process ID, tenant/network namespace, hostname và thông tin bảo mật. Chỉ lưu trong thư mục được phép với quyền hạn chế, áp chính sách lưu giữ và không công khai log/pcap.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao phải lưu **trạng thái cấu hình và counter cùng thời điểm** trước/sau, thay vì đọc riêng một giá trị bất kỳ.
2. Thiết kế phép thử có **giả thuyết, biến cố định, biến kiểm soát, endpoint, protocol, tải, thời lượng, thời điểm, tiêu chí dừng** và baseline.
3. Thu thập Linux IP/link/route/rule/DNS, kernel protocol statistics, NIC/driver/qdisc, conntrack và firewall counters từ đúng network namespace/interface.
4. Phân biệt **cumulative counters**, **gauge/snapshot**, **event logs**, **sampled rates** và **packet/application evidence**.
5. Tính **delta và rate** chỉ khi counter thực sự cùng identity, cùng epoch và thời gian đo hợp lệ; phát hiện reset, overflow, thay interface, restart/namespace.
6. Dùng shell script có giới hạn để tạo cặp snapshot UTF-8 có mốc UTC, monotonic uptime, metadata, mã lỗi từng nguồn, bảo vệ file và không tự thay network settings.
7. Đối chiếu kết quả `ping`, `curl`, UDP probe lab, TCP handshake và packet capture với counter tăng, nhưng không đánh đồng ICMP loss, `rx_dropped` và lỗi HTTP.
8. Xác định điểm cuối đã quan sát packet và điểm kế tiếp chưa thấy, ghi giới hạn bằng chứng và tiêu chí xác minh sau chỉnh sửa được phê duyệt.

## 2. Tại sao cần hai ảnh chụp có ngữ cảnh?

Một bộ đếm tại thời điểm \(t\) thường cho biết **tổng tích lũy đến \(t\)**. Điều cần điều tra là **phần tăng trong khoảng diễn ra phép thử**. Chụp trạng thái cấu hình cùng lúc còn giúp trả lời liệu test đang đi qua đúng **interface, route, policy và phiên bản cấu hình** hay không.

| Dữ liệu | Câu hỏi trả lời | Ví dụ | Lưu ý khi so |
| --- | --- | --- | --- |
| **Configuration** | Hệ thống được thiết lập như thế nào? | Address, route, rule, MTU, DNS, qdisc, nftables | Có thể đổi giữa hai lần; không phải counter |
| **Cumulative counter** | Bao nhiêu sự kiện kể từ lúc nguồn counter được tạo/reset? | `rx_packets`, `tx_dropped`, `TcpRetransSegs` | Chỉ lấy delta khi cùng identity/epoch |
| **Gauge/current state** | Có bao nhiêu tại đúng thời điểm chụp? | Socket `ESTAB`, conntrack count, CPU load, queue backlog | Không lấy delta rồi gọi số packet mất |
| **Event log** | Sự kiện nào được ghi trong một khoảng thời gian? | DAD fail, link flap, firewall drop, TCP timeout | Có thể sampling/rate limit/missing |
| **Packet evidence** | Packet nào thực sự đi qua điểm bắt? | SYN, ACK, UDP datagram, ICMP PTB | Có thể thiếu do capture drop/filters |
| **App metric** | Yêu cầu người dùng được xử lý đến đâu? | HTTP status, gRPC status, latency, RTP lost/late | Lỗi app không mặc nhiên do network |

Ví dụ một lần đo:

```text
10:00:00.000Z   baseline config + counters, interface eth0 ifindex 2
10:00:02.000Z   start one authorized GET /health
10:00:02.210Z   client receives HTTPS response, code=200
10:00:03.000Z   after config + counters, same interface/namespace
```

Nếu `TcpRetransSegs` tăng **3** trong cửa sổ đó, ta biết kernel đã tăng bộ đếm tổng **3 sự kiện theo ngữ nghĩa của kernel counter**. Chưa thể nói 3 retransmissions thuộc duy nhất GET /health, vì trên host có thể có các TCP flows nền. Muốn gán cho GET, cần thêm socket identity, per-flow TCP info hoặc packet capture/trace.

## 3. Sáu trục cần giữ cố định

| Trục | Giá trị nên ghi trước test | Rủi ro nếu thay |
| --- | --- | --- |
| **Đối tượng** | Host/VM/container ID, network namespace, boot ID | Đo hai stack khác nhau |
| **Interface** | `ifname`, `ifindex`, VLAN/VRF, route/source IP | Counter của NIC khác |
| **Đích và giao thức** | IP peer thực, DNS name, TCP/UDP/ICMP, IPv4/IPv6, port | Đường đi/QoS khác |
| **Tải và payload** | GET/HEAD semantics, byte size, packet rate, duration, DSCP | Gây congestion hoặc thay bài toán |
| **Thời gian** | UTC timestamp, monotonic elapsed, timezone, clock sync | Delta rate sai, ghép log sai |
| **Quyền và trạng thái** | Permission, commands available, configuration revision | Mất nguồn metric hoặc vô tình sửa policy |

**Khóa thí nghiệm:** chỉ thay **một biến có chủ đích** trong bước đối chứng (ví dụ cùng GET nhưng từ Wi-Fi vs Ethernet khi đường đi tương đương), đồng thời lưu đủ thông tin để biết biến nào đã thay ngoài dự kiến. Nếu trong lúc đo vừa restart NetworkManager, vừa đổi route và vừa đổi DNS, bạn không thể quy nguyên nhân cho một thay đổi.

### 3.1. Định nghĩa giả thuyết có thể bác bỏ

Ví dụ:

> “Trong 30 giây quanh request timeout, trên interface `eth0` thuộc root network namespace, bộ đếm `tx_dropped` hoặc qdisc drops sẽ tăng khi client gửi request; đồng thời client pcap có SYN đi nhưng server capture không có SYN. Nếu không quan sát được các dấu hiệu đó trong cùng cửa sổ, giả thuyết client-side egress drop cần được xem lại.”

Một giả thuyết mạnh cho biết **kết quả nào sẽ làm ta đổi hướng chẩn đoán**, không chỉ nói “mạng có vẻ chậm”.

### 3.2. Dừng test khi nào?

Xác định trước: số probe tối đa, duration, max bitrate/packet size, endpoint được cấp phép, lịch, timeout và điều kiện dừng nếu CPU/queue/network load vượt ngưỡng vận hành. Không lặp `curl`/`iperf3` vô hạn, không gửi POST/PUT có side effect chỉ để xem counter.

## 4. Counter không đồng nghĩa thời gian hiện tại

### 4.1. Tính delta khi mọi điều kiện hợp lệ

Nếu cùng một cumulative counter, cùng interface/namespace/boot/driver epoch:

\[
\Delta C = C_{\text{after}}-C_{\text{before}}.
\]

Ví dụ giả định:

```text
Before (10:00:00Z): eth0 tx_packets=1,200,000; tx_dropped=14
After  (10:00:10Z): eth0 tx_packets=1,201,500; tx_dropped=17
Elapsed: 10 s

Delta tx_packets = 1,500
Delta tx_dropped = 3
Rate tx_packets = 150 packets/s (average)
```

Không kết luận tỷ lệ packet loss trực tiếp bằng \(3/1500\) nếu semantics của `tx_packets`/`tx_dropped` tại NIC/qdisc khác nhau, nếu các flows không đồng nhất, hoặc một số packets bị drop ở layer khác. Chỉ nói **3 sự kiện tx_dropped theo counter đó trong khoảng 10 giây**; để tính loss end-to-end cần số packet **unique sent/received** cùng flow.

### 4.2. Rate = delta / elapsed, không dùng wall-clock bị chỉnh

\[
\text{rate}=\frac{\Delta C}{t_{\text{after}}-t_{\text{before}}}.
\]

Nếu đồng hồ hệ thống bị NTP step hoặc admin chỉnh giờ, `date -u` của thời điểm sau có thể nhỏ hơn trước dù phép thử đã diễn ra. Dùng monotonic uptime từ `/proc/uptime` hoặc nguồn clock monotonic được thiết kế cho đo khoảng thời gian; UTC timestamps dùng để **ghép với log**. Với những script chỉ dùng `/proc/uptime`, vẫn phải ghi boot ID để không trừ hai lần reboot.

### 4.3. Counter giảm: chưa chắc kernel “nhận lại packet đã mất”

Nếu `C_after < C_before`, kiểm theo thứ tự:

- Host **reboot** hoặc network namespace/container được tạo lại.
- Interface bị **xóa/tạo lại**, rename, ifindex đổi, device reset, driver reload.
- Counter tool hiển thị delta theo cache riêng hoặc số liệu đổi scope/CPU.
- Counter 32-bit **wrap around** (chỉ cộng modulus khi đã xác nhận width và không có reset).
- Counter được **clear thủ công** bởi công cụ hay policy; phép đo này không được tự thực hiện clear.
- Polling từ không đồng bộ sources hoặc dữ liệu aggregate bị điều chỉnh.

**Quy tắc an toàn:** nếu chưa chứng minh cùng counter epoch, ghi `delta=INVALID/UNKNOWN` và thực hiện một phép đo mới. **Không tùy tiện lấy trị tuyệt đối của chênh lệch âm**, cũng không tự suy wrap=2³².

## 5. Xác định đúng network namespace, interface và boot

Linux có thể chứa nhiều network namespaces: root namespace, container/pod, VRF hoặc namespace do VPN/service tạo. Mỗi namespace có interfaces, routes, firewall/conntrack view và counters riêng. `eth0` trong một container **không phải cùng đối tượng** với `eth0` trong root host.

### 5.1. Lệnh đọc context cơ bản

```bash
# Danh tính host/boot: có thể nhạy cảm, chỉ lưu nội bộ
uname -a
cat /proc/sys/kernel/random/boot_id
cat /proc/uptime
date -u +'%Y-%m-%dT%H:%M:%S.%NZ'

# Network namespace hiện tại và danh sách interface
readlink /proc/self/ns/net
ip -br link
ip -d link show
ip -j link show

# Address, route và policy routing của đúng namespace
ip -j addr show
ip -4 route show table all
ip -6 route show table all
ip -4 rule show
ip -6 rule show
```

`readlink /proc/self/ns/net` cho một danh tính inode namespace của **process đang chạy lệnh**; nó không đồng nghĩa một định danh bất biến xuyên restart. `ifindex` giúp xác định interface trong namespace, nhưng interface cũng có thể bị tái tạo với ID được tái sử dụng sau thời gian dài. Lưu thêm timestamp, link kind/peer, boot ID và metadata deployment.

### 5.2. Tại sao snapshot ở host không thay thế snapshot trong pod?

```mermaid
flowchart LR
    P["Process in container netns<br/>eth0 (veth)"] --> V["Host veth peer"]
    V --> B["Linux bridge / CNI / eBPF"]
    B --> H["Host physical NIC enp1s0"]
    H --> N["Network upstream"]
```

Pod có thể thấy `eth0` với UDP socket drops/route riêng, trong khi host NIC `enp1s0` vẫn khỏe. Host có thể có conntrack/eBPF policies trên veth/bridge; một bộ đếm ở NIC physical không phủ toàn bộ đường đi. Nếu cần vào một namespace khác, phải có **quyền riêng** và lưu tên/ID cụ thể; không tự chạy `nsenter` vào pod khác hoặc đọc secrets chỉ vì host có root.

### 5.3. Route lookup là trạng thái, không phải packet delivery

```bash
# Chỉ mô phỏng route lookup, không gửi packet tới địa chỉ tài liệu
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8::20

# Nếu có VRF, xem interface/rules đúng bối cảnh
ip -d link show type vrf
```

`ip route get` cho biết quyết định route/source/interface ở thời điểm đó với tham số được truyền. Nó **không chứng minh** firewall/NAT cho phép, return route hợp lệ, TLS thành công hay endpoint đã nhận packet. Nếu app dùng `SO_BINDTODEVICE`, network namespace, VRF hoặc source binding riêng, route lookup từ shell khác context có thể khác app.

## 6. Nhóm cấu hình nên lưu trước và sau

### 6.1. Network layer và DNS

```bash
# IPv4/IPv6 address, lifetime, routes, rules, link properties
ip -j addr show
ip -4 route show table all
ip -6 route show table all
ip -4 rule show
ip -6 rule show
ip -d link show

# DNS resolver nếu dùng systemd-resolved
resolvectl status

# NetworkManager nếu có; chỉ đọc
nmcli -f GENERAL,IP4,IP6 device show

# Một số kernel IPv4/IPv6 knobs chỉ đọc
sysctl net.ipv4.ip_forward
sysctl net.ipv4.tcp_mtu_probing
sysctl net.ipv6.conf.all.forwarding
```

Lệnh `resolvectl`/`nmcli` không phải lúc nào cũng được cài; không coi “command not found” là bằng chứng DNS hỏng. Nếu app dùng DNS resolver riêng, HTTP proxy hoặc custom network manager, cấu hình OS có thể không phải đường resolver của app. `nmcli` có thể xuất nhiều field nội bộ; thu có chủ đích, không gửi nguyên output ra ngoài.

### 6.2. Firewall, NAT, qdisc và offload

```bash
# Nftables ruleset: đọc, KHÔNG reset/flush counter
sudo nft -a list ruleset

# Iptables compatibility nếu hệ thống dùng; chỉ đọc
sudo iptables -t filter -L -n -v -x
sudo iptables -t nat -L -n -v -x

# Qdisc, class counters và queue statistics theo interface
tc -s qdisc show dev eth0
tc -s class show dev eth0

# NIC settings/driver capabilities, không sửa
ethtool eth0
ethtool -k eth0
ethtool -i eth0
```

Ở các kernel/distributions khác nhau, dataplane có thể dùng **nftables, iptables-legacy, bridge, TC/eBPF/XDP, CNI hoặc cloud firewall**; không giả định một lệnh xem được toàn bộ policy. `nft list ruleset` chỉ hiển thị counters ở rules được cấu hình có counter; nó không tự thêm counter vào rule không có. **Không chạy `nft reset counters`, `iptables -Z`, `conntrack -F` hay `tc qdisc change` để “đưa số về 0”**. Phép đo chỉ cần hai ảnh chụp.

### 6.3. Cấu hình và phiên bản có thể đã đổi trong cửa sổ

So output trước/sau với mục tiêu phát hiện:

- IP source/prefix, default route, rule priorities hoặc VRF/interface thay.
- MTU, offload toggles, qdisc/classifier policies hoặc firewall rules thay.
- DNS server/search domain, resolver link binding, network manager changes.
- Link carrier up/down, interface rename/recreate, driver reinitialization.
- Conntrack service/reboot hoặc version deploy/rollout thay.

Nếu cấu hình đổi **ngoài biến được kiểm soát**, giữ các số đo nhưng đánh dấu **confounded experiment**; đừng quy chênh lệch counter/latency duy nhất cho request test.

## 7. Nhóm counter: thiết bị, kernel, ứng dụng

| Nguồn | Lệnh/đường dẫn đọc | Đơn vị/cấp độ | Cạm bẫy |
| --- | --- | --- | --- |
| Netdev stats | `ip -s -j link show dev eth0` | RX/TX bytes, packets, errors, drops... theo interface | Driver/virtual link semantics khác nhau |
| Sysfs netdev | `/sys/class/net/eth0/statistics/*` | Counters per interface (thường 64-bit ở kernel view) | Không phải end-to-end loss |
| Driver counters | `ethtool -S eth0` | Hàng đợi, DMA, missed RX, PHY errors tùy driver | Field names không thống nhất |
| Qdisc/classes | `tc -s qdisc/class show` | Packets/bytes, drops, overlimits, backlog | Có nhiều qdisc/hierarchy và traffic nền |
| TCP/IP kernel counters | `/proc/net/snmp`, `/proc/net/netstat`, `nstat -az` | Cumulative protocol events, chủ yếu per network namespace | Aggregate nhiều flows, counter meaning cần kiểm |
| UDP socket state | `ss -u -a -n` và `ss -u -m` nếu hỗ trợ | Socket receive/send state/buffers | Gauge/counters không đủ xác định mất gói trên wire |
| TCP socket | `ss -tin` | RTT/RTO/cwnd/retrans, per current socket khi có | Socket có thể biến mất trước snapshot |
| Conntrack | `conntrack -S`; sysctl count/max | State/tracker counters và current count | Có thể ở namespace/zone khác; counters per CPU |
| Nftables counter | `nft -a list ruleset` | Packet/byte hits ở rule có counter | Counter hit không chứng minh end-to-end success |
| App logs | Request ID, socket metrics, latency | Per-request outcome/timing | Sampling và instrumentation overhead |

### 7.1. Tách counters per-interface khỏi aggregate

Nếu `TcpRetransSegs` tăng 50 trên server chạy 1.000 connections, không thể quy 50 cho một request test. Nếu `rx_dropped` tăng 10 trên `eth0` nhưng server app đang trên container `vethabcd`, cần kiểm cả **interface thật đi qua**. Nếu counters global tăng nhưng test flow không có retransmission, có thể là background flow.

### 7.2. Một số counter chứa cả lỗi mà không làm rơi packet của ứng dụng

`rx_errors`, `rx_dropped`, `rx_missed_errors`, `tx_dropped`, `overruns`, `carrier` có cách tăng khác giữa kernel drivers và virtualization layers; một số thiết bị chỉ expose queue drops ở `ethtool -S`. Cần đọc **driver/vendor counter semantics**, không coi mọi “drop” là TCP/IP packet loss của cùng flow.

## 8. Lấy link counters từ nhiều nguồn

### 8.1. `ip -s` và sysfs

```bash
ip -s link show dev eth0
ip -s -j link show dev eth0

# Các counter đơn lẻ (Linux sysfs), đọc không reset
cat /sys/class/net/eth0/statistics/rx_packets
cat /sys/class/net/eth0/statistics/tx_packets
cat /sys/class/net/eth0/statistics/rx_bytes
cat /sys/class/net/eth0/statistics/tx_bytes
cat /sys/class/net/eth0/statistics/rx_dropped
cat /sys/class/net/eth0/statistics/tx_dropped
cat /sys/class/net/eth0/statistics/rx_errors
cat /sys/class/net/eth0/statistics/tx_errors
```

**Lưu ý:** đọc từng sysfs counter tạo ra **nhiều thời điểm lấy mẫu nhỏ**, không tạo snapshot nguyên tử tuyệt đối. Với traffic tốc độ cao, dùng một nguồn đã được thiết kế atomic/rtnetlink hoặc chấp nhận sai số trong khoảng polling. Đọc counter trên interface chưa tồn tại sẽ báo lỗi; không tạo interface mới để test.

### 8.2. Cách đọc thay đổi MTU/carrier

```bash
ip -d link show dev eth0
ethtool eth0
ethtool -i eth0
```

So `operstate`, carrier, speed/duplex (với interface physical hỗ trợ), MTU, MAC/ifindex, driver/version. Một veth có speed/duplex không mang ý nghĩa physical link. Link flaps và reset NIC có thể đồng thời làm **counter epoch thay đổi** và app TCP sessions timeout.

### 8.3. Đừng tự suy throughput từ tổng rx/tx bytes nếu traffic nền mạnh

Một delta `tx_bytes=100 MB` trong 10 giây tương đương khoảng 80 Mb/s trung bình **cho mọi traffic được tính tại interface** (lấy 100 MB theo hệ thập phân). Nó chưa nói riêng GET test chiếm 80 Mb/s. Nếu interface physical có offloads/tunnel, semantics của byte counter cần kiểm; dùng app bytes/s, flow monitor hoặc packet counters per-flow để tách.

## 9. Protocol statistics và socket metrics

### 9.1. Đọc raw /proc khi cần counter tuyệt đối

```bash
cat /proc/net/snmp
cat /proc/net/netstat
cat /proc/net/snmp6

# nstat cho report dễ đọc khi iproute2 cung cấp nó
nstat -az
```

Các bảng `/proc/net/snmp`/`netstat` gồm **dòng tên field và dòng giá trị tương ứng**, không phải CSV; ví dụ `Tcp: ... RetransSegs ...` với vị trí theo header. **Không parse theo cột cố định không đọc tên** vì kernel có thể bổ sung field. `nstat` có cơ chế cache/history ở một số cách gọi; dùng **absolute mode `-a`** hoặc raw /proc và ghi cách lấy. Không dùng `nstat -r` hoặc bất kỳ reset history nào để chuẩn hóa baseline.

### 9.2. Các field thường có ích

| Counter/nhóm | Diễn giải giới hạn |
| --- | --- |
| `TcpRetransSegs` | TCP segments retransmitted theo kernel accounting, gộp nhiều sockets |
| `TcpExtTCPSynRetrans` (nếu có) | SYN retransmissions, có thể liên quan TCP connect failures |
| `TcpExtTCPTimeouts` (nếu có) | TCP timeout events, không là HTTP timeout count |
| `IpInDiscards`/`IpOutDiscards` | IP datagrams bị bỏ theo ngữ nghĩa kernel |
| `UdpInErrors`/`UdpRcvbufErrors` | UDP receive errors/buffer overflow, có thể app không nhận datagram |
| `TcpExtListenOverflows`/`ListenDrops` | Vấn đề accept/listen queue trên server, không chắc WAN loss |
| `IcmpInErrors`/`Icmp6InErrors` | ICMP error accounting; không suy traffic app fail |

Tên counter mở rộng phụ thuộc kernel/iproute2; không xem thiếu field là “0 sự kiện”. Nếu `UdpRcvbufErrors` tăng cùng lúc receiver app packetsLost tăng và server NIC pcap đủ datagrams, nghi **receiver socket overflow** hơn là mất trên WAN; vẫn phải xác minh capture position, data path và traffic scope.

### 9.3. TCP socket state là ảnh chụp, không luôn cumulative

```bash
ss -s
ss -tin
ss -tn state established
ss -u -a -n
```

`ss -tin` có thể hiển thị `rtt`, `rto`, `cwnd`, `retrans`, `bytes_acked` hoặc các TCP_INFO fields khác theo kernel. Một socket ngắn tồn tại 150 ms có thể **không xuất hiện trong hai ảnh chụp cách nhau 5 giây**; hãy dùng packet capture, app trace hoặc quan sát liên tục có kiểm soát nếu cần. Đừng tính delta của **số sockets ESTAB** thành packet loss.

## 10. Qdisc, firewall và conntrack: nơi dễ nhầm drop

### 10.1. Qdisc queue counters

```bash
tc -s qdisc show dev eth0
tc -s class show dev eth0
```

Các field có thể gồm `Sent bytes/packets`, `dropped`, `overlimits`, `requeues`, `backlog`. `dropped` thường là cumulative event theo qdisc, còn `backlog` là **gauge hiện tại**. `overlimits` không nhất thiết là packet drop: nó có thể phản ánh policy/queue scheduling và phải đọc semantics của qdisc.

Nếu qdisc instance bị thay/attach lại giữa before/after, counter có thể reset. Đọc `tc -s` và so **loại qdisc, handle, parent, class mapping** cả hai lần; đừng chỉ so hai con số dropped trần.

### 10.2. Firewall counters

```bash
# Nftables rule counters, đọc có context/handles
sudo nft -a list ruleset

# Iptables compatibility layer; KHÔNG dùng -Z
sudo iptables -t filter -L -n -v -x
```

Một rule `counter packets 1000 bytes ... drop` tăng không tự chứng minh request cụ thể bị drop, nếu rule match nhiều flows. Ngược lại **ALLOW rule packets tăng** chỉ chứng minh packet khớp rule ở hook đó; **không chứng minh** packet đến backend hoặc client nhận HTTP response. Trong một số dataplane eBPF/XDP/managed cloud firewall, `nft`/`iptables` không nhìn toàn bộ policy áp dụng.

### 10.3. Conntrack capacity và state

```bash
# Khi CLI conntrack được cài và người dùng có quyền
sudo conntrack -S

# Gauge current count và giới hạn kernel
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
```

`nf_conntrack_count` là **current gauge** và `nf_conntrack_max` là cấu hình giới hạn; **không tính count_after - count_before thành số connections đã được tạo trong test**. Counters khác trong `conntrack -S` có thể tổng hợp theo CPU/namespace và reset theo epoch. Một flow bị drop ở firewall cũng có thể không đi qua Linux conntrack nếu dataplane/namespace khác. **Không flush conntrack** để kiểm chứng vì có thể ngắt nhiều sessions khác.

## 11. Softnet, driver ring và drops phía nhận

Trong tải cao, packet có thể bị bỏ trước khi tới ứng dụng vì NIC RX ring/driver, kernel backlog/softnet, socket receive queue hoặc application không đọc kịp.

### 11.1. Nguồn chỉ đọc

```bash
# Driver/NIC counters, tên field tùy phần cứng
ethtool -S eth0

# Softnet per-CPU counters dạng hex; interpretation kernel-specific
cat /proc/net/softnet_stat

# Network interface counters
ip -s link show dev eth0

# UDP protocol counters
cat /proc/net/snmp
cat /proc/net/netstat

# CPU/softirq overview
cat /proc/softirqs
```

`/proc/net/softnet_stat` gồm **các trường hex per CPU**, layout có thể thay theo kernel; không lấy “cột thứ 2 là drop” làm quy tắc bất biến khi chưa kiểm nguồn kernel/version. Khi CPU hotplug/online count đổi hoặc nhiều threads đổi CPU, so per-CPU khó và phải xử lý layout đúng. Một `rx_missed_errors` hoặc driver-specific `rx_no_buffer_count` có thể chỉ **sự kiện ở NIC ring**, trong khi `UdpRcvbufErrors` nghiêng về **receive socket queue**; cần nối bằng timeline.

### 11.2. Không xóa counter để thử

Tuyệt đối không reset NIC, clear hardware counters, unload module, `ip link set down/up`, sửa `rmem_max` hay bật/tắt offload để đo trong production không có kế hoạch. Việc đó vừa gây gián đoạn vừa làm đứt **counter epoch**, khiến phép trừ trước–sau không hợp lệ.


## 12. Một run ID, hai snapshot, cùng bộ lệnh

Để phân tích lặp lại, đặt một **run ID** cho đúng một phép thử được cho phép, lưu cặp ảnh chụp `before` và `after` cùng với kết quả `probe`:

```text
network-evidence/
└── INC-2026-0123-01/
    ├── before/
    │   ├── metadata.txt
    │   ├── ip_link.txt
    │   ├── ip_addr.json
    │   ├── ip_route4.txt
    │   ├── net_snmp.txt
    │   ├── tc_qdisc.txt
    │   └── counter_tx_dropped.value
    ├── probe/
    │   ├── context.txt
    │   └── curl_health.txt
    ├── after/
    │   └── (cùng tên nguồn như before)
    └── notes.txt
```

Chỉ lưu trong thư mục được phép với `umask 077`/mode 0700, tránh folder chia sẻ công khai. Các file có thể chứa IP nội bộ, route, DNS, interface MAC, session/host metadata. **Không viết secrets hoặc bearer tokens vào ticket**; khi cần chia sẻ, ưu tiên trích những counters và timestamps cần thiết đã ẩn danh.

### 12.1. Các nguồn không được chụp tại đúng một nanosecond

Một chuỗi lệnh có thể mất vài giây; `ip`, `ss`, `nft` và `tc` được đọc ở những thời điểm khác nhau. Hãy ghi **thời điểm bắt đầu/kết thúc** của từng snapshot và từng command. Nếu incident chỉ kéo dài 100 ms, ảnh chụp trước/sau có thể bỏ qua peak queue hoặc socket ngắn; cần packet capture có timestamp hoặc trace/app instrumentation khi được phép.

### 12.2. Ghi lỗi quyền truy cập rõ ràng

Nếu `nft` permission denied, `ethtool` command not found hoặc sysfs counter không đọc được, lưu **EXIT_CODE, stderr và source**; không diễn giải file rỗng là counter bằng 0. Không tự chạy `sudo` trong toàn bộ script, vì có thể đọc nhiều thông tin nhạy cảm không cần thiết hoặc khiến shell chờ password, làm hỏng cửa sổ đo.

## 13. Script Bash mẫu: chụp cấu hình và counter mà không sửa mạng

Script minh họa sau chỉ **đọc Linux networking state**, ghi ra một thư mục evidence đã được phép. Nó không flush counters, sửa routes, DNS, nftables/qdisc, restart services hoặc gửi packet test. Các nguồn optional báo lỗi sẽ được log rồi tiếp tục.

### 13.1. `snapshot-network.sh`

```bash
#!/usr/bin/env bash
# Usage: bash snapshot-network.sh before eth0 /secure/evidence/INC-001
#        bash snapshot-network.sh after  eth0 /secure/evidence/INC-001
set -u
umask 077
export LC_ALL=C

if (( $# != 3 )); then
  printf 'Usage: %s before|after IFACE EVIDENCE_DIR\n' "$0" >&2
  exit 2
fi

phase=$1
iface=$2
root=$3
case "$phase" in
  before|after) ;;
  *) printf 'Invalid phase: %s\n' "$phase" >&2; exit 2 ;;
esac

# Validate interface name; disallow path separators and spaces.
if [[ ! "$iface" =~ ^[a-zA-Z0-9_.:-]+$ ]]; then
  printf 'Invalid interface name\n' >&2
  exit 2
fi

# Never overwrite a prior snapshot in this run.
out="$root/$phase"
if [[ -e "$out" ]]; then
  printf 'Evidence phase already exists: %s\n' "$out" >&2
  exit 3
fi
mkdir -m 0700 -p -- "$out" || exit 4

capture() {
  local filename=$1
  shift
  {
    printf 'COMMAND:'
    printf ' %q' "$@"
    printf '\nBEGIN_UTC: %s\n' "$(date -u +'%Y-%m-%dT%H:%M:%S.%NZ')"
    "$@"
    local rc=$?
    printf '\nEND_UTC: %s\nEXIT_CODE: %s\n' \
      "$(date -u +'%Y-%m-%dT%H:%M:%S.%NZ')" "$rc"
  } > "$out/$filename" 2>&1
  # Even optional tool failure is recorded; proceed to remaining sources.
}

{
  printf 'phase=%s\ninterface=%s\n' "$phase" "$iface"
  printf 'snapshot_begin_utc=%s\n' "$(date -u +'%Y-%m-%dT%H:%M:%S.%NZ')"
  printf 'boot_id='; cat /proc/sys/kernel/random/boot_id
  printf 'netns='; readlink /proc/self/ns/net
  printf 'uptime_s='; cut -d' ' -f1 /proc/uptime
  printf 'kernel='; uname -r
} > "$out/metadata.txt" 2>&1

capture ip_link.txt     ip -d link show dev "$iface"
capture ip_link.json    ip -s -j link show dev "$iface"
capture ip_addr.json    ip -j addr show dev "$iface"
capture ip_route4.txt   ip -4 route show table all
capture ip_route6.txt   ip -6 route show table all
capture ip_rule4.txt    ip -4 rule show
capture ip_rule6.txt    ip -6 rule show
capture ip_neigh4.txt   ip -4 neigh show dev "$iface"
capture ip_neigh6.txt   ip -6 neigh show dev "$iface"

capture net_snmp.txt       cat /proc/net/snmp
capture net_netstat.txt    cat /proc/net/netstat
capture net_snmp6.txt     cat /proc/net/snmp6
capture softnet_stat.txt  cat /proc/net/softnet_stat
capture softirqs.txt      cat /proc/softirqs
capture ss_tcp.txt        ss -tin
capture ss_udp.txt        ss -u -a -n
capture ss_summary.txt    ss -s

capture tc_qdisc.txt      tc -s qdisc show dev "$iface"
capture tc_class.txt      tc -s class show dev "$iface"
capture ethtool_nic.txt   ethtool "$iface"
capture ethtool_stats.txt ethtool -S "$iface"
capture ethtool_flags.txt ethtool -k "$iface"
capture dns_resolved.txt  resolvectl status
capture conntrack.txt     conntrack -S

capture sysctl_net.txt    sysctl net.ipv4.ip_forward \
                            net.ipv6.conf.all.forwarding \
                            net.ipv4.tcp_mtu_probing

# Raw numeric sysfs samples: one file = one decimal value.
for key in rx_packets tx_packets rx_bytes tx_bytes \
           rx_dropped tx_dropped rx_errors tx_errors; do
  path="/sys/class/net/$iface/statistics/$key"
  if [[ -r "$path" ]]; then
    cat -- "$path" > "$out/counter_${key}.value"
  else
    printf 'NOT_READABLE: %s\n' "$path" \
      > "$out/counter_${key}.error"
  fi
done

printf 'snapshot_end_utc=%s\n' \
  "$(date -u +'%Y-%m-%dT%H:%M:%S.%NZ')" \
  >> "$out/metadata.txt"
printf 'Snapshot saved: %s\n' "$out"
```

**Các đặc điểm cần hiểu trước khi sử dụng:**

- Đường dẫn và tên interface phải được chọn bởi người được quyền; script **không kiểm tra symlink/FS permissions của toàn bộ parent hierarchy**, nên không dùng output directory thiếu tin cậy.
- Không overwrite `before`/`after`; chạy lại dùng **run ID khác**, không trộn hai lần đo.
- Mỗi file có **COMMAND, BEGIN_UTC, END_UTC, EXIT_CODE**. Tool thiếu không tự nghĩa metric bằng 0.
- `/proc/uptime` được đọc ở một thời điểm trong snapshot; thời gian UTC phù hợp ghép log, còn monotonic uptime giúp tính elapsed khi cùng boot.
- `ip -s -j link`/`ethtool`/`tc` có thể thiếu trên Linux/iproute2 cũ; lỗi được lưu để kiểm tra.
- Script không tự thu nftables/iptables privilege-required ruleset: cần **phê duyệt riêng**, lưu output ở cả hai phase và ghi identity/source, thay vì chạy toàn bộ script với root mặc định.
- `ss` có thể ghi IP peer/metadata nội bộ; đọc và lưu theo data handling policy, không gửi raw output vào kênh công khai.

### 13.2. Thu thêm firewall rules/counters chỉ khi có quyền

```bash
# READ-ONLY; sudo -n không yêu cầu mật khẩu tương tác.
# Nếu thất bại, lưu stderr/exit code; KHÔNG dùng -Z hoặc reset counters.
sudo -n nft -a list ruleset
sudo -n iptables -t filter -L -n -v -x
sudo -n conntrack -S
```

Với eBPF/XDP, CNI hoặc managed cloud firewall, không giả định ba lệnh này chứa toàn bộ dataplane. Mọi snapshot phải được gắn nhãn **root namespace vs container netns** và interface/hook, tránh cộng counters khác phạm vi.

## 14. Lưu phép thử thành một artifact riêng

Phép thử cần có **protocol, target, số lần, thời gian, cỡ gói, bitrate, timeout và tiêu chí dừng**. Nếu không có quyền gửi traffic, vẫn có thể dùng **application logs, connection metrics và một incident thật đã xảy ra** để lấy trước/sau; không bắt buộc tạo tải.

| Triệu chứng | Phép đo nhỏ phù hợp | Điều kết quả chưa nói |
| --- | --- | --- |
| DNS hostname fail | `getent ahosts`/resolver log | TCP/HTTP thành công |
| TCP connect fail | Một GET bounded timeout hoặc TCP connect | TLS/certificate/HTTP tốt |
| HTTPS latency tăng | Một GET read-only, DNS/connect/TLS/TTFB/total | Toàn bộ TTFB là server processing |
| UDP voice glitch | RTP receiver stats/low-rate UDP lab probe | Ping ICMP loss là RTP loss |
| TCP retransmissions | Per-socket/capture cùng request | Counter global thuộc đúng test flow |
| VPN response lớn treo | Read-only PMTU evidence, packet size test có quyền | Generic congestion loss |

### 14.1. Context phải ghi trước khi phát request

```text
run_id=INC-2026-0123-01
scope=approved lab / read-only health endpoint
client=host/netns/interface/ifindex/boot_id
protocol=HTTPS over TCP, IPv4
target=api.demo.example/health (placeholder)
resolved_peer=record actual curl/packet peer
source_ip=route/socket/capture
method=GET; side_effects=confirmed none
max_requests=1
connect_timeout=3s; total_timeout=12s
expected=HTTP status, timing, peer and client exit code
stop=one response/error/timeout
```

### 14.2. Bounded DNS, TCP, TLS và HTTP test

```bash
# Chỉ thay bằng tên dịch vụ và endpoint test thật được phép.
date -u +'%Y-%m-%dT%H:%M:%S.%NZ'
getent ahosts api.demo.example

# Không dùng -L/--location: không tự follow redirect sang host khác.
# Không gửi Cookie/Authorization trong probe minh họa.
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip}:%{remote_port} source=%{local_ip}:%{local_port} code=%{http_code} version=%{http_version}\ndns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

`time_*` là **các mốc thời gian tích lũy từ đầu transfer**, không cộng chúng với nhau. Với proxy, peer có thể là proxy; DNS/TLS timings thay đổi khi reuse connection. `http_code=000` thường là **chưa nhận HTTP response**, cần xem curl exit code/stderr, không gọi là HTTP 500. GET endpoint phải được owner xác nhận **read-only**, không mặc định mọi GET luôn không có side effects.


## 15. Thứ tự chụp trước–thử–chụp sau

```mermaid
sequenceDiagram
    participant O as Operator
    participant H as Linux host/netns
    participant S as Authorized endpoint
    O->>H: Snapshot BEFORE: config + counters + metadata
    H-->>O: Before files / command exit codes
    O->>O: Check boot/netns/ifindex and traffic budget
    O->>S: One bounded read-only GET or authorized probe
    S-->>O: HTTP response/error and peer/time
    O->>H: Snapshot AFTER: same commands and identity
    H-->>O: After files / command exit codes
    O->>O: Check counter epoch; delta, logs and corroboration
```

### 15.1. Shell workflow minh họa

```bash
# Giả định script đã được lưu và được chủ sở hữu cho phép sử dụng.
umask 077
RUN="$HOME/network-evidence/INC-2026-0123-01"
IFACE="eth0"

# Before: chỉ đọc cấu hình và counters, KHÔNG tạo packet test.
bash snapshot-network.sh before "$IFACE" "$RUN"

# Chỉ chạy trên endpoint thực được cấp phép, thay hostname ví dụ.
mkdir -m 0700 -p -- "$RUN/probe"
{
  printf 'BEGIN_UTC=%s\n' "$(date -u +'%Y-%m-%dT%H:%M:%S.%NZ')"
  curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
    -w 'peer=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
    'https://api.demo.example/health'
  printf 'CURL_EXIT_CODE=%s\n' "$?"
  printf 'END_UTC=%s\n' "$(date -u +'%Y-%m-%dT%H:%M:%S.%NZ')"
} > "$RUN/probe/curl_health.txt" 2>&1

# After: cùng host, network namespace, IFACE, run ID, quyền đọc.
bash snapshot-network.sh after "$IFACE" "$RUN"
```

**Chú ý thứ tự:** nếu snapshot `before` thiếu một nguồn quan trọng hoặc lỗi quyền, đừng ngầm dùng số 0. Nếu không kiểm được namespace/interface hoặc path, hoãn nhận định delta cho nguồn đó. GET phải được xác nhận read-only; không thử POST/PUT và không chạy stress test production chỉ để thấy bộ đếm tăng.

### 15.2. Snapshots không thay packet capture có timestamp

Hai lần chụp cách nhau 5–10 giây có thể cho tổng số counter tăng trong interval, nhưng **không xác định packet nào gây tăng**. Một socket TCP tồn tại 150 ms có thể không xuất hiện trong cả `ss_tcp.txt` trước và sau. Khi sự cố subsecond, cần per-flow pcap/trace, endpoint logs và capture drop statistics.

## 16. Kiểm tra identity, epoch và configuration trước khi trừ

Giả định metadata:

```text
BEFORE:
phase=before
interface=eth0
snapshot_begin_utc=2026-12-08T03:00:00.000000000Z
boot_id=aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee
netns=net:[4026531993]
uptime_s=21451.10

AFTER:
phase=after
interface=eth0
snapshot_begin_utc=2026-12-08T03:00:05.000000000Z
boot_id=aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee
netns=net:[4026531993]
uptime_s=21456.10
```

Các giá trị chỉ để minh họa. Cùng boot và namespace là điều kiện cần nhưng **chưa đủ**: phải kiểm ifindex, link type/peer, driver reset và counter source. Ifindex có thể được **tái sử dụng** sau interface recreate. Để kiểm một qdisc hay nftables counter, cần so **handle/parent/rule identity** chứ không chỉ nhìn tên.

### 16.1. So configuration nhưng loại fields động

```bash
diff -u "$RUN/before/ip_route4.txt" "$RUN/after/ip_route4.txt"
diff -u "$RUN/before/ip_rule4.txt" "$RUN/after/ip_rule4.txt"
diff -u "$RUN/before/ip_link.txt" "$RUN/after/ip_link.txt"
diff -u "$RUN/before/tc_qdisc.txt" "$RUN/after/tc_qdisc.txt"
```

Header `BEGIN_UTC`/`END_UTC` chắc chắn thay đổi; route lifetime, neighbor reachability, IPv6 temporary address lifetime và sockets cũng biến động **không cần có thay đổi cấu hình**. Tập trung vào default route, source/interface, routing rules priority, MTU, link state, qdisc type/class, DNS và firewall rule attachment. Nếu một interface flap hoặc route đổi giữa hai ảnh chụp, đánh dấu **confounded test**.

### 16.2. Checklist xem có được phép tính delta không

| Kiểm tra | Nếu thiếu/khác |
| --- | --- |
| Cùng boot ID? | Có thể reboot; không trừ cùng epoch |
| Cùng network namespace? | Có thể là networking stack khác |
| Cùng ifname + ifindex + link kind/peer? | Counter có thể thuộc NIC/veth khác |
| Driver/firmware có reload/reset không? | Counter reset hoặc semantics đổi |
| Qdisc type/handle/parent giống nhau? | Drops có thể tính trên queue khác |
| Nftables rule handle/counter source giống nhau? | Counter của policy khác |
| Command exit status đều hợp lệ? | Missing source không đồng nghĩa zero |
| Elapsed monotonic dương? | Không tính rate nếu thời gian không hợp lệ |
| App/source/peer/route/protocol tương đương? | Khó so vì điều kiện test thay |

## 17. Tính delta từ numeric counter files

Script `snapshot-network.sh` lưu một số counter từ sysfs thành file `counter_*.value` chỉ chứa **giá trị số ở một thời điểm**. Sau khi kiểm điều kiện mục 16, có thể dùng ví dụ Bash dưới đây để tính delta:

```bash
# RUN đã được đặt cho đúng run ID; trong cùng host/netns/boot/iface.
# Chỉ dùng khi các giá trị nằm trong giới hạn số nguyên signed 64-bit.
for key in rx_packets tx_packets rx_dropped tx_dropped \
           rx_errors tx_errors rx_bytes tx_bytes; do
  bfile="$RUN/before/counter_$key.value"
  afile="$RUN/after/counter_$key.value"

  if [[ ! -r "$bfile" || ! -r "$afile" ]]; then
    printf '%s: MISSING_VALUE\n' "$key"
    continue
  fi

  before=$(cat -- "$bfile")
  after=$(cat -- "$afile")
  if [[ ! "$before" =~ ^[0-9]+$ || ! "$after" =~ ^[0-9]+$ ]]; then
    printf '%s: INVALID_FORMAT\n' "$key"
    continue
  fi

  # Không tự suy 32-bit wrap hoặc reset nếu counter giảm.
  if (( after < before )); then
    printf '%s: INVALID_DELTA, check reset/wrap/identity\n' "$key"
    continue
  fi

  printf '%s: before=%s after=%s delta=%s\n' \
    "$key" "$before" "$after" "$((after-before))"
done
```

Bash integer arithmetic có thể overflow với counter ngoài **signed 64-bit range**. Với giá trị rất lớn, dùng công cụ arithmetic hỗ trợ arbitrary precision được cho phép hoặc hệ thống telemetry integer64. Không tự lấy trị tuyệt đối chênh lệch âm để có một con số đẹp. **Script tính toán là ví dụ, không thay việc kiểm epoch và nguồn trước đó**.

### 17.1. Rate dùng thời gian elapsed thực

Giả định uptime trước=21451,10 giây, sau=21456,10 giây (elapsed 5 giây); `tx_packets` tăng 1.200 thì average=240 packets/s. Nếu `tx_bytes` tăng 3.000.000 bytes thì trung bình \((3\,000\,000\times8)/5=4\,800\,000\) bit/s = **4,8 Mbit/s** theo đơn vị thập phân.

Đây là average **aggregate** trên interface, không phải throughput chỉ của GET. NIC/driver/tunnel có thể đếm bytes ở layer khác application; muốn goodput cần app-level byte counts và duration. Đừng tính rate từ UTC timestamps hai máy khác nhau chưa đồng bộ.

### 17.2. Counter drop không tự là tỉ lệ loss end-to-end

Nếu `tx_dropped` tăng 3 trong khi `tx_packets` tăng 1.200, phép tính \(3/1200=0{,}25\%\) **không tự là packet loss của test flow**: counters có thể nằm ở hai stages khác nhau, gồm background traffic và có định nghĩa “packets attempted/transmitted” khác nhau. Muốn tính loss của một UDP probe, cần **unique packets sent và unique received của cùng flow/cửa sổ**. Muốn tính qdisc drop fraction, phải biết denominator đúng theo semantics qdisc.

## 18. Ghép counter delta với kết quả thực tế

Giả sử Linux host thực hiện một GET read-only:
 
```text
BEFORE:
  eth0 tx_dropped = 145
  TcpExtTCPSynRetrans aggregate = 2020
TEST:
  GET /health; client TCP connect times out after 3s
AFTER:
  eth0 tx_dropped = 145
  TcpExtTCPSynRetrans aggregate = 2023
```

Ta có thể báo **host TCP SYN retransmit counter tăng 3** trong cửa sổ; `tx_dropped` eth0 không tăng. **Không đủ chứng minh packet rơi ở router/ISP**: SYN có thể không tới server, SYN-ACK có thể không về, endpoint không có listener, firewall drop hoặc host sender capture không đầy đủ. Bước kế tiếp: so SYN/ACK trong pcap ở client và server cùng lúc, route, conntrack và firewall rule hits.
 
**Phản ví dụ:** `tx_dropped` tăng 300 trong khi GET test thành công và host đang backup lớn. Chênh lệch có thể thuộc background traffic; không gán nó cho GET mà chưa có per-flow evidence.

### 18.1. Giới hạn của hai ảnh chụp khi queue chỉ spike trong chốc lát

Một qdisc `backlog=0` trước và sau không loại trừ backlog từng đạt hàng nghìn packets giữa lúc thử. **Backlog là gauge**, có thể tăng rồi giảm. Muốn kiểm bufferbloat hay drop burst, cần time series sampling có tần số đủ, qdisc per-class stats, RTT under load và packet/metric timestamps.

## 19. Test đối chứng và UDP probe nhỏ trong lab

Một phép trước–sau trả lời “gì đã tăng trong khoảng này?”; một **test đối chứng** giúp đặt điều kiện so sánh: cùng endpoint/transport khác đường, cùng request trên IPv4 vs IPv6, hoặc trước và sau **một thay đổi được phê duyệt**. Cần giữ method, source/route, packet size, bitrate, thời điểm và background load tương đương trong khả năng có thể.

### 19.1. UDP probe được giới hạn trước

```bash
# Ví dụ chỉ trong lab hoặc maintenance window có quyền.
# Server test (TCP control + UDP data trên port 5201):
iperf3 -s -p 5201

# Client: 1 Mbit/s UDP, payload 1200 bytes, 10 giây:
iperf3 -c 198.51.100.20 -u -b 1M -l 1200 -t 10 -i 1 -p 5201
```

`iperf3` có **TCP control connection** ngay cả khi data dùng UDP. Nếu control fail, không được gọi là UDP packet loss. `198.51.100.20` là địa chỉ tài liệu, cần thay server test được phép. Không tăng `-b` hoặc dùng nhiều streams để chủ động làm nghẽn link production. Để đo ngược chiều, `-R` thay hướng data nhưng NAT/firewall/route cũng có thể khác; ghi riêng.

### 19.2. Minh họa ghép nhiều loại metric

| Nguồn | Before | After | Phép thử | Kết luận giới hạn |
| --- | ---: | ---: | --- | --- |
| `eth0 rx_packets` | 1.000.000 | 1.001.200 | UDP 10s | +1.200 packets aggregate |
| `eth0 rx_dropped` | 20 | 25 | Receiver báo 10 lost | +5 interface drops aggregate |
| `UdpRcvbufErrors` | 4 | 11 | Receiver UDP bận | +7 UDP receive-buffer errors aggregate |
| `tc backlog` | 0 | 0 | Có queue spike theo telemetry | Hai ảnh không phản ánh peak |
| Application UDP | — | — | 990/1.000 unique datagrams | App thấy thiếu 1% theo cửa sổ |

Không được báo “5 trong 10 datagrams mất ở NIC và 5 do WAN” chỉ từ `rx_dropped` và app missing: counters có thể **chồng lấn hoặc thuộc flows khác**; cần packet sequences ở client/server, capture drop stats và driver semantics.

## 20. Dùng log theo cùng cửa sổ (không bật debug bừa bãi)

```bash
# Read-only journal, thay thời gian ví dụ bằng incident thật.
journalctl -k \
  --since '2026-12-08 10:00:00 UTC' \
  --until '2026-12-08 10:01:00 UTC' \
  --no-pager

journalctl -u NetworkManager \
  --since '2026-12-08 10:00:00 UTC' \
  --until '2026-12-08 10:01:00 UTC' \
  --no-pager

journalctl -u systemd-networkd \
  --since '2026-12-08 10:00:00 UTC' \
  --until '2026-12-08 10:01:00 UTC' \
  --no-pager
```

Một Linux host có thể không dùng NetworkManager hoặc systemd-networkd; dịch vụ không hiện diện không phải nguyên nhân mạng. Một số driver/firewall log bị rate limit; **không có log ≠ packet không đến**. Đừng bật debug mức rất chi tiết trên production khi chưa có quyền và log retention plan, vì có thể tốn CPU/disk và lộ metadata.

### 20.1. Đối chiếu log ứng dụng

Một client ghi HTTP 502 nghĩa đã nhận một response HTTP từ **một component** (có thể ingress/gateway), không chứng minh backend app trả 502. Kết hợp request ID, proxy upstream connect error, DNS/TCP/TLS timing và packet capture. Nếu backend có handler span 1.2 giây nhưng TCP ACK request chỉ mất 20 ms, không gọi 1.2 giây là network latency. **TCP ACK xác nhận byte, không xác nhận nghiệp vụ**.


## 21. Packet capture là bằng chứng bổ sung, không thay counter

Khi phép thử cần xác nhận TCP SYN/SYN-ACK, UDP datagram, ICMP Packet Too Big hoặc HTTP-over-TCP timing, một pcap **giới hạn thời gian và phạm vi** có thể nối bộ đếm aggregate với đúng flow. Nhưng **pcap không phải ảnh chụp cấu hình**; nó không cho biết qdisc rule, firewall policy, conntrack capacity hoặc driver reset nếu không có nguồn khác.

### 21.1. Ví dụ bắt packet trong lab được phép

```bash
# Chỉ trên host được cấp phép và đúng interface/peer.
# -c dừng tối đa 200 packets; timeout giới hạn tối đa 15 giây.
# -s 256 cắt payload, có thể vẫn chứa header metadata nhạy cảm.
timeout -s INT 15s tcpdump -i eth0 -nn -s 256 -c 200 \
  -w "$RUN/probe/client-tcp.pcap" \
  'host 198.51.100.20 and tcp port 443'
```

Địa chỉ là ví dụ tài liệu, phải thay đúng endpoint thật. `tcpdump` thường cần quyền capture; **không tự tăng quyền trên production** nếu chưa được phê duyệt. Nếu `timeout` kết thúc do thời hạn, exit code có thể phản ánh timeout dù capture file được tạo; ghi command/result và kiểm file/pcap statistics. Với `-s 256`, một số encapsulation/VLAN/IPv6 extension headers hoặc payload cần cho phân tích có thể bị cắt; snaplen phải phù hợp mục tiêu, không đơn giản là “càng nhỏ càng đủ”.

### 21.2. Điểm bắt quyết định ý nghĩa

| Capture point | Điều quan sát được | Điều chưa biết |
| --- | --- | --- |
| App process/trace | Request đã được app enqueue hoặc ghi socket | Packet đã ra khỏi NIC chưa |
| Host egress pcap | Packet hiện diện tại capture hook | Packet đã tới router/ISP chưa |
| WAN gateway egress | Packet đã tới WAN path ở điểm đó | Endpoint thực nhận chưa |
| Server ingress pcap | Packet tới server capture hook | App/socket đã nhận và parse chưa |
| Server egress pcap | Response/ACK đã được phát tại đó | Client đã nhận chưa |
| Client ingress pcap | Reply hiện diện tại client hook | Firewall/socket/HTTP parser có nhận không |

Nếu host `rx_dropped` tăng nhưng server ingress pcap vẫn thấy packets, có thể drops thuộc flow khác. Nếu **server NIC pcap thấy UDP datagram nhưng app không thấy**, chuyển sang UDP receive-buffer/process metrics và firewall hooks phía host, không báo “WAN mất packet”.

### 21.3. Wireshark/TShark theo TCP stream

```text
# Chọn một display filter mỗi lần
tcp.stream == 7
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.len > 0
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.zero_window
tcp.flags.reset == 1
icmp
icmpv6
```

`tcp.stream == 7` là chỉ số **nội bộ file đang mở**; ở pcap server có thể là stream khác, và NAT/proxy có thể thay 5-tuple. `tcp.analysis.*` là **heuristics** dựa trên packets capture được; mất packet trong capture, offload hoặc reorder có thể khiến nhãn sai. Không xem một retransmission là chứng cứ router cụ thể làm mất packet.

### 21.4. Vị trí thời gian giữa snapshot và pcap

Nếu before được chụp 10:00:00–10:00:02, probe chạy 10:00:03–10:00:04, after chụp 10:00:05–10:00:07, pcap chỉ chạy 10:00:03–10:00:04, ta đang so **counters bao trùm cửa sổ dài hơn pcap**. Điều đó không làm counter vô dụng, nhưng **delta có thể chứa traffic ngoài capture**. Ghi rõ cửa sổ và không gán 100% delta cho pcap.

## 22. Bảng đối chiếu nhiều lớp trước khi khoanh nguyên nhân

| Symptom | Config check | Counter delta | Packet/log cần xác nhận | Kết luận giới hạn |
| --- | --- | --- | --- | --- |
| DNS lookup timeout | `resolvectl`, route, DNS server IP | UDP errors/drop tăng? | Query ID/request→reply, resolver logs | DNS path hoặc server, chưa chắc WAN |
| TCP connect timeout | Route/source, firewall/conntrack | SYN retrans tăng? | Client SYN, server ingress, SYN-ACK return | Khoanh chiều đi/về |
| HTTPS chậm | Proxy, MTU, route, IPv4/IPv6 | Retrans/queue delta? | TLS timing, per-request trace | Network vs app processing |
| UDP media drop | NAT, qdisc, QoS/DSCP | UDP RcvbufErrors/NIC drops? | RTP SSRC+sequence, sender/receiver stats | Wire loss vs late/socket |
| HTTP 403 | WAF/ingress/identity | Firewall counter gì match? | Response headers, WAF/gateway logs | L7 policy, không tự là TCP drop |
| Transfer lớn treo | MTU, tunnel, route | Retrans/ICMP counters? | Packet sizes, PTB, MSS, TLS/body | PMTU vs app/backpressure |
| RX NIC queue overflow | Ring/offload/IRQ/CPU | ethtool rx_missed và softnet delta | NIC ingress, softirq, UDP app | Host receive path |
| Veth/pod failure | Pod route/CNI/eBPF namespace | Container vs host veth counts | veth peer, CNI hook, pod socket | Phân biệt namespace/hook |
| Connection reset sau failover | NAT conntrack state, HA route | Conntrack invalid events | Original/reply tuple, RST, gateway logs | State loss/asymmetry |
| RTT tăng dưới upload | Qdisc, shaper, DSCP/ECN | Backlog/drops/overlimits | RTT time series, offered load | Bufferbloat/queueing |
 
Không có một counter nào chứng minh ứng dụng thành công. Một `ALLOW` firewall hit không đảm bảo HTTP 200; HTTP 200 không chứng minh gRPC thành công nếu `grpc-status` non-zero; TCP ACK request bytes không chứng minh handler đã commit DB.

## 23. Đánh giá độ chắc chắn và nhiễu của phép thử

### 23.1. Ba mức bằng chứng

- **Quan sát trực tiếp:** “`rx_dropped` của `eth0` tăng từ 14 lên 17 trong 10 giây, cùng boot/netns/ifindex và không thấy driver reset”.
- **Giả thuyết được hỗ trợ:** “Trong cùng cửa sổ, application UDP reports thiếu sequence và host `UdpRcvbufErrors` tăng, nên nghi receive queue overflow”.
- **Nguyên nhân đã khoanh rõ:** “Server NIC pcap thấy sequence 100–130, app receiver không nhận 120–124; kernel UDP receive-buffer errors tăng đúng interval, log socket/softirq đồng thời báo overflow; những điều kiện khác đã được kiểm đủ theo phạm vi”.
 
Câu thứ ba vẫn cần xác nhận **packet capture hook vs app/socket path**, driver semantics và đồng bộ thời gian. Không tuyên bố “root cause xác định” từ một source duy nhất nếu chưa loại alternate path và capture issues.

### 23.2. So baseline/sự cố/đối chứng

| Lần | Probe | Background | `tx_dropped delta` | TCP/HTTP outcome | Hạn chế |
| --- | --- | --- | ---: | --- | --- |
| Baseline | 1 GET | 30 Mbps | 0 | 200 / 80 ms | Tốt ở thời điểm đó |
| Incident | 1 GET | 900 Mbps | 70 | Timeout | Có liên hệ tải + drops, chưa chứng minh cùng flow |
| Control | 1 GET | 35 Mbps | 0 | 200 / 85 ms | Ủng hộ queue saturation, cần traffic class evidence |
 
Không lấy chênh lệch giữa hai thời điểm nhiều giờ khác nhau làm thử nghiệm có kiểm soát nếu route, region, workload, OS/container version hoặc endpoint đã đổi. Muốn kiểm nhân quả tốt hơn, chủ sở hữu có thể tạo nhiều lần lặp trong **lab** với biến độc lập rõ; **không bão hòa production** để tạo lỗi.

### 23.3. Dữ liệu “0” có thể mang ít thông tin

- `rx_dropped_delta=0`: không có sự kiện theo **counter đó** trong cửa sổ; có thể mất packet upstream/downstream hoặc driver không expose loại drop cần tìm.
- `TcpRetransSegs_delta=0`: không ghi TCP retrans aggregate; có thể UDP/QUIC loss hoặc app timeout trước TCP.
- `ping_loss=0/10`: 10 ICMP probes không mất theo định nghĩa đo; cỡ mẫu thấp, protocol khác ứng dụng.
- `HTTP_200`: responder HTTP đã gửi status 200, chưa chứng minh body hoàn tất hoặc RPC/DB nghiệp vụ thành công.
- `journalctl` không có log: instrumentation có thể không ghi, service/namespace khác hoặc log bị giới hạn.

## 24. Tình huống A — Qdisc drops tăng cùng upload, nhưng GET vẫn thành công

**Mô hình:** Linux client có `eth0` và một qdisc shaping theo class. Upload nền đang chiếm phần lớn uplink; người dùng thấy API p95 tăng. Người đo thực hiện một GET/health bounded và lưu trước/sau.

**Bằng chứng giả định:**

```text
BEFORE:
  tc qdisc handle 1: sent=1,000,000 pkts dropped=20
  eth0 tx_packets=7,000,000 tx_dropped=2
  GET p95 baseline 90ms
TEST WINDOW:
  background backup uplink ~95% capacity
  GET completed 200, time_total=0.55s
AFTER:
  same qdisc handle 1: dropped=55
  eth0 tx_packets=7,001,200 tx_dropped=2
```

**Suy luận:** qdisc drops tăng **35**, còn netdev `tx_dropped` không tăng. Hai counters nằm ở **hai lớp/hook khác nhau**; không mâu thuẫn. Có liên hệ thời gian với queueing/load, nhưng chưa chắc các drops thuộc packet của GET; ứng dụng nhận HTTP 200 với latency cao, không phải request timeout.

**Kiểm tiếp:** per-class qdisc stats, RTT/jitter time series, DSCP của traffic GET/backup, proxy/backend durations, queue backlog peaks. Chỉ sau khi owner phê duyệt mới đề xuất thay chính sách shaping/QoS, kèm rollback và đo lại đúng background load.

## 25. Tình huống B — Host UDP drop trong receive queue, WAN không mất

**Bối cảnh:** RTP/UDP receiver là Linux server. App thấy packet sequence gaps dù pcap ở server NIC thấy những datagrams ấy.

**Bằng chứng giả định:**

```text
BEFORE UdpRcvbufErrors=10, UdpInErrors=15
AFTER  UdpRcvbufErrors=34, UdpInErrors=39
APP    receiver missed 24 datagrams during same 10s
NIC    rx_dropped unchanged
CAPTURE server NIC: all 100 expected UDP datagrams observed
```

**Suy luận:** `UdpRcvbufErrors` tăng **24**, `UdpInErrors` tăng **24**, có thể phản ánh **cùng sự kiện được tính trong nhiều counters**, không cộng thành 48. App thiếu 24 datagrams trong khi NIC pcap thấy đủ hỗ trợ giả thuyết loss **sau capture hook, trước hoặc khi vào socket/app**. Tuy nhiên pcap phải kiểm đủ header/sequence, capture drops và namespace/hook.
 
**Kiểm tiếp:** process read rate, UDP socket buffer, CPU/softirq, receive queue, local firewall/eBPF drops, pcap at receiver socket. Không vội tăng `net.core.rmem_max` trên production; cần biết resource limit, load và ứng dụng có thể xử lý datagrams đúng deadline hay không.

## 26. Tình huống C — Counter giảm vì NIC reset, không phải “negative loss”

**Bối cảnh:** một VM NIC có driver reload giữa hai snapshots. GET sau reload thành công; trước đó link chập chờn.

```text
BEFORE:
  boot_id=A, netns=N, ifindex=3
  eth0 rx_packets=9,890,000; tx_dropped=115
AFTER:
  boot_id=A, netns=N, ifindex=3
  eth0 rx_packets=1,050; tx_dropped=1
  journalctl: driver reset + carrier down/up during test
```

**Suy luận:** boot/netns/ifindex giống nhau vẫn **chưa đủ** khi driver/hardware counters reset. `rx_packets` giảm là dấu hiệu cần điều tra counter epoch, **không tính delta = −9.888.950** và không tự cộng modulus 2³². Phép đo qua reset phải đánh dấu **INVALID_DELTA**.

**Kiểm tiếp:** driver/kernel logs, ethtool stats reset scope, link flap timestamps, deployment events; nếu cần so, chụp một baseline mới **sau reset** và test trong cửa sổ ổn định có quyền. Không reset NIC thêm lần nữa để xem counter “đẹp”.

## 27. Tình huống D — Hai ảnh chụp cùng tên eth0 nhưng khác namespace

**Bối cảnh:** người vận hành chụp `before` bằng shell trong pod A, rồi `after` từ host root namespace. Cả hai nơi đều có interface tên `eth0`.

```text
BEFORE:
  netns=net:[4026533001], eth0 ifindex=10, address=10.10.1.23
AFTER:
  netns=net:[4026531993], eth0 ifindex=2, address=10.5.0.12
COUNTERS:
  before rx_dropped=80
  after rx_dropped=3
```

**Suy luận:** hai measurements **khác đối tượng**; phép trừ −77 vô nghĩa. Không sửa CNI/firewall từ chênh lệch này. Cần biết app có chạy pod network namespace, sidecar, hostNetwork hay VRF nào, rồi chụp **cả hai phases trong cùng context**.

**Kiểm tiếp:** `readlink /proc/self/ns/net`, app PID namespace, pod/veth peer mapping theo quyền, CNI/eBPF hooks và route lookup trong đúng namespace. Không vào namespace của workload khác khi chưa được cấp quyền.


## 28. Tình huống E — TCP SYN retrans tăng, nhưng netdev không báo drop

**Triệu chứng:** một HTTPS client thi thoảng không kết nối được. Trước–sau trong 10 giây cho thấy `TcpExtTCPSynRetrans` (nếu kernel có field) tăng 4; `eth0 tx_dropped` và driver TX errors không tăng.

**Bằng chứng:** pcap client thấy SYN được gửi và retransmit, **không thấy SYN-ACK**. Không có HTTP status, do TCP chưa hoàn thành handshake.

**Suy luận giới hạn:** kernel gửi lại SYN; không có bằng chứng packet bị drop **tại eth0 egress counter**. Nhưng SYN có thể bị chặn ở firewall/router, bị mất trong WAN, server không listen, server SYN backlog quá tải hoặc SYN-ACK bị chặn trên return path.

**Bước tiếp:** bắt cùng TCP 5-tuple ở client, gateway, server ingress và chiều về. Đối chiếu server listener, SYN-ACK egress, NAT mapping, firewall drop logs, `TcpExtListenOverflows`/`ListenDrops` nếu có. **Không thêm rule allow-all** chỉ để làm SYN-ACK xuất hiện.

## 29. Tình huống F — Route đổi trong cửa sổ làm phép đo không còn đối chứng

**Bối cảnh:** client dùng hai uplinks/VPN. Snapshot trước:
 
```text
default via 10.0.0.1 dev eth0 metric 100
ip route get 198.51.100.20 => dev eth0 src 10.0.0.42
```

Sau một failover trong lúc test, snapshot sau:
 
```text
default via 10.1.0.1 dev tun0 metric 50
ip route get 198.51.100.20 => dev tun0 src 10.1.0.42
```

`eth0` không có `tx_dropped` tăng; GET lại timeout. **Không kết luận “eth0 không mất gói nên upstream app lỗi”**, vì traffic có thể đã chuyển sang `tun0`. Trước–sau đã khác route/interface/source/NAT, nên counters cùng eth0 không còn đại diện cho toàn bộ request.
 
**Bước tiếp:** lưu route/policy/routing table + source per request, app socket local address, `journalctl` route/VPN link events, counters ở `tun0` và gateway. Nếu cần test đối chứng, thực hiện khi path ổn định và được phép; không tự sửa metric/route để giả vờ giữ nguyên.

## 30. Tình huống G — Nftables drop counter tăng nhưng không đúng flow

**Bối cảnh:** Linux firewall host có nhiều traffic. Một rule chặn TCP/22 từ Internet ghi drop counter tăng 200 trong cửa sổ, trong khi bạn đang đo một HTTPS GET TCP/443 thành công.

**Suy luận:** rule đếm **SSH packets** (nếu match đúng như cấu hình), không phải bằng chứng HTTPS đã bị drop. Cần đọc rule match source/destination/protocol/port, chain hook/priority, zone/interface, timestamp và counter identity; không chỉ nhìn chữ “drop” và chênh số.
 
**Bước tiếp:** nếu GET lỗi, tìm rule/flow log/policy thật sự match **client→server TCP/443 và chiều SYN-ACK/return**, trên đúng namespace và interface. `nft list ruleset` có thể thiếu counters ở rules không có counter statement; không được suy toàn bộ firewall “không có drop”.

**Thực hành an toàn:** không chèn counter rule mới, không bật log all packets hoặc reset existing counters khi chưa có quyền/impact review. Điều đó có thể đổi thứ tự policy và gây log/CPU overhead.

## 31. Tình huống H — Conntrack count thấp cuối test vẫn có thể từng quá tải

**Bối cảnh:** gateway Linux có `nf_conntrack_max=262144` và tại hai snapshots, `nf_conntrack_count` lần lượt 110000 và 105000. Người điều tra nói: “Bảng chưa bao giờ đầy”. Trong khoảng giữa, gateway monitoring ghi count đạt giới hạn và kernel log báo conntrack table full; `conntrack -S` có relevant insertion failures.

**Suy luận:** `nf_conntrack_count` là **gauge**, không phải maximum; hai giá trị trước/sau không loại trừ peak trong cửa sổ. `nf_conntrack_max` là threshold config, không là số connections bị drop. Nếu counter `insert_failed`/`drop` tăng, kiểm semantics và cùng namespace/zone.
 
**Bước tiếp:** xem time series conntrack occupancy, flow churn, NAT tuples, timeout tuning policy, node CPU/softirq và gateway logs. **Không flush conntrack hay tăng max tùy tiện** trong production để thử: có thể gây memory pressure và gián đoạn các flows khác.

## 32. Tình huống I — PMTU: TCP bắt tay thành công nhưng body lớn treo

**Bối cảnh:** GET/health nhỏ trả 200, download response lớn qua VPN treo. `eth0 rx_dropped` không tăng. `TcpRetransSegs` tăng; pcap server thấy data segments lớn retransmit, còn firewall log cho thấy **ICMPv6 Packet Too Big Type 2/Code 0** hoặc IPv4 **Fragmentation Needed Type 3/Code 4** bị chặn.

**Suy luận:** có bằng chứng nghi **PMTU black hole** do tunnel overhead và ICMP error policy. Đây không phải packet loss ngẫu nhiên trên mọi kích thước. `rx_dropped=0` ở một NIC không loại PMTU drop ở router giữa đường.
 
**Bước tiếp:** ghi IPv4/IPv6, tunnel MTU, TCP MSS trong SYN, DF/size, ICMP quoted original packet, source/destination của return ICMP, app/curl timing. Chủ sở hữu có thể xem lại ICMP/MTU/MSS theo thiết kế; không tự giảm MTU toàn hệ thống và không coi TCP SYN success là proof response lớn sẽ thành công.

## 33. Tình huống J — Backlog=0 trước và sau nhưng giữa test queue bị dồn

**Bối cảnh:** một voice gateway có nhiều streams. Hai ảnh `tc -s qdisc` cách nhau 20 giây đều ghi `backlog 0b 0p`. Tuy nhiên RTCP/media jitter tăng, một time-series queue telemetry ghi backlog đạt 500 packets trong 4 giây khi backup burst phát.

**Suy luận:** backlog là **giá trị tức thời**, có thể trở về 0 ở cả hai mốc dù từng tăng lớn. Chỉ đọc hai gauges và kết luận “không có queueing” là sai. Nếu qdisc dropped/overlimits tăng, phải đọc class semantics và kiểm có reset/qdisc replacement hay không.

**Bước tiếp:** quan sát qdisc class counters per-second, rate/DSCP, queue depth, RTT dưới tải ở lab, app jitter buffer/late discard và background load. Nếu source media có latency strict, không tăng buffer/priority toàn mạng khi chưa phân tích fairness và policy.

## 34. Tình huống K — TCP retrans counter tăng cùng API p99, nguyên nhân chính lại là backend

**Bối cảnh:** client API có p99=1,5 s, host `TcpRetransSegs` aggregate tăng 20 trong 1 phút. Trên cùng host có nhiều backup sessions. Proxy trace cho request ID cụ thể cho thấy upstream queue 500 ms và DB query 800 ms; TCP connection client→proxy không thấy retransmission thuộc request trong pcap.

**Suy luận:** global retrans counter tăng **không chứng minh** p99 của request do packet loss. Có bằng chứng application/backend wait rõ hơn cho request đã chọn. Hai điều có thể cùng tồn tại: background flows có TCP recovery và request API chậm vì backend.
 
**Bước tiếp:** kiểm app spans, upstream attempts, service/DB metrics, per-flow TCP capture và time alignment; nếu cần kiểm lost request khác, lấy **đúng request ID/connection**. Không đổi kernel TCP tuning chỉ vì thấy aggregate counter tăng.

## 35. Tình huống L — Tcpdump báo dropped by kernel, nhưng receiver ứng dụng đủ packets

**Bối cảnh:** công cụ capture trên server báo:
 
```text
100000 packets captured
105000 packets received by filter
5000 packets dropped by kernel
```

App receiver có sequence tracking và xác nhận **đủ 1000/1000 UDP test datagrams**. Người điều tra báo 5% loss WAN từ con số 5000.

**Suy luận:** `packets dropped by kernel` trong thống kê tcpdump thường là **gói bị rớt trên đường thu thập capture** (capture socket/buffer), không mặc định bị mất trên mạng hay ở application. `received by filter` và `captured` semantics thay đổi giữa OS/libpcap, cũng có thể tính packets theo các giai đoạn khác; không tự dùng tỉ số 5000/105000 làm network packet loss.
 
**Bước tiếp:** giảm phạm vi capture, kiểm snaplen, capture ring size, collector CPU, multiple interfaces, offload; đối chiếu app-level sequence counters hoặc pcap tại điểm thứ hai. Không tắt TLS hay mạng firewall để “sửa tcpdump loss”.


## 36. Thực hành tổng hợp: lưu baseline và tính delta có kiểm soát

### 36.1. Bối cảnh và quyền

Trong **lab có quyền**, bạn có một Linux VM, interface `eth0`, test server HTTPS và UDP probe server. Bài không yêu cầu cài đặt thêm firewall, tắt interface hay tạo lỗi mạng; chỉ thu metrics và chạy **một phép thử nhỏ được duyệt**. Người học không có quyền đọc dữ liệu của workloads khác hoặc giải mã HTTPS thực; những trường hợp thiếu quyền phải ghi là **UNKNOWN**, không tự nâng quyền.

**Mục tiêu:** xác định (a) config có thay trong interval không, (b) các cumulative counters nào tăng, (c) có thể quy chúng cho test flow tới mức nào, (d) phép thử cần packet/app evidence bổ sung nào.

### 36.2. Trình tự thực hành

1. Chọn **run ID** và tạo thư mục evidence được kiểm soát với `umask 077`.
2. Ghi inventory: boot ID, netns inode, ifname/ifindex, interface link kind/MTU, source/route tới endpoint, kernel/tool versions.
3. Chạy `snapshot-network.sh before eth0 ...` và đọc các command exit codes quan trọng.
4. Xác nhận phương pháp đo: một GET read-only, tối đa 12 giây, không follow redirect; ghi timestamp, peer IP/source/exit code và HTTP response.
5. Chạy `snapshot-network.sh after eth0 ...` trên **cùng context**. Nếu namespace/ifindex khác, dừng phép trừ.
6. So config (route/rule/MTU/qdisc) tách khỏi fields động (lifetimes/backlog/sockets).
7. Tính deltas cho raw numeric netdev counters; đối chiếu `/proc/net/netstat` theo tên field, `ethtool -S` và `tc -s` nếu có.
8. Ghi baseline vs incident per-request status/timing, packet/loss observations; không gán host-global counters cho request nếu có traffic nền.
9. Xác định có cần pcap đồng bộ hoặc app logs bổ sung không; bảo vệ/seal evidence theo chính sách.
10. Hoàn thành mẫu kết luận, những giả thuyết còn mở và bước đo lại sau sửa theo quyền.

### 36.3. Dataset minh họa: không phải đầu ra của máy thật

Giả định trước và sau thuộc cùng boot ID, netns, ifindex, qdisc, driver; elapsed theo `/proc/uptime` là **8,0 giây**. Trong khoảng này có **một GET** cùng background traffic.

| Nguồn / metric | Before | After | Delta hoặc quan sát |
| --- | ---: | ---: | --- |
| `eth0 rx_packets` | 200.000 | 202.400 | +2.400 |
| `eth0 tx_packets` | 150.000 | 151.200 | +1.200 |
| `eth0 rx_dropped` | 12 | 12 | 0 |
| `eth0 tx_dropped` | 5 | 8 | +3 |
| `tc qdisc dropped` | 20 | 31 | +11 |
| `TcpRetransSegs` aggregate | 90 | 94 | +4 |
| `UdpRcvbufErrors` aggregate | 0 | 0 | 0 |
| `ss -s` established sockets (gauge) | 25 | 27 | +2 current sockets, **không phải packets** |
| `tc backlog` gauge | 0 | 0 | 0 ở hai điểm, peak chưa biết |
| Probe GET | — | — | HTTP 200, total 0,42 s |

**Câu hỏi:** packet rate RX trung bình? Có thể kết luận GET mất 3 packets không? Vì sao qdisc dropped +11 khác `tx_dropped +3`? HTTP 200 nghĩa gì?

**Lời giải:**
 
- `rx_packets` tăng 2.400/8=**300 packets/s aggregate**.
- `tx_packets` tăng 1.200/8=**150 packets/s aggregate**.
- `rx_dropped=0` không phủ định packet upstream loss; chỉ không tăng theo metric đó.
- `tx_dropped=+3` và qdisc drop=+11 ở **hai accounting points**; không cộng thành 14 chắc chắn, cũng không gọi là 14 GET packets mất.
- `TcpRetransSegs=+4` là aggregate. Cần per-flow capture/`ss` và app logs mới biết có liên quan GET hay backup.
- `ss established +2` chỉ là thay đổi **số socket tại hai thời điểm**, không nghĩa hai connections được tạo tổng cộng; nhiều sockets khác có thể mở/đóng giữa interval.
- `tc backlog=0` ở hai mốc **không loại trừ** queue spikes dưới tải.
- GET nhận HTTP 200 trong 0,42 giây ở endpoint test; cần xác nhận body/service contract nếu muốn nói nghiệp vụ thành công.
 
### 36.4. Đối chứng bằng một phép đo UDP nhỏ

Nếu lab cho phép, gửi UDP từ client tới receiver với `iperf3 -u -b 1M -l 1200 -t 10`. Ghi receiver reported unique datagrams và jitter/loss theo công cụ. So với:
 
- Kernel `UdpInErrors`/`UdpRcvbufErrors` trong **đúng namespace receiver**.
- Interface RX errors/dropped và driver ring stats ở host receiver.
- App/RTP sequence gaps, nếu test dùng RTP thật.
- Capture packet headers ở sender/receiver nếu cần và có quyền.
 
**Không so `iperf3` receiver loss 1% với `ping` ICMP 0/10 rồi kết luận một công cụ sai**: chúng đo protocol/size/rate/time khác nhau. Nếu UDP app thiếu packet nhưng NIC capture có đủ, điều tra receive-buffer/app read rate trước khi quy mất trên WAN.

### 36.5. Đối chứng sau một thay đổi được phê duyệt

Giả sử chủ sở hữu hệ thống đã xác nhận policy QoS sai và thực hiện một chỉnh sửa **trong maintenance window**. Quy trình người điều tra là lập **run ID mới** (không ghi đè cũ), chụp before/test/after với cùng phương pháp, lưu config revision/owner/rollback và so:
 
| Dimension | Trước sửa | Sau sửa | Điều kiện đối chứng |
| --- | --- | --- | --- |
| User-facing HTTP latency | p95=500 ms | p95=120 ms | Cùng endpoint, method, background load |
| Qdisc drops/interval | +250 | +5 | Cùng qdisc class/counter epoch |
| Interface errors/interval | 0 | 0 | Cùng NIC/driver |
| TCP retrans/interval | +30 | +3 | Lưu lượng nền tương đương và per-flow check |
| Result | Slow/occasional timeout | Completed | Kiểm request IDs và thời điểm |
 
Các số là ví dụ. Chênh lệch tốt hơn **không tự chứng minh** chỉ một thay đổi là nguyên nhân nếu background traffic hoặc path đổi. Thu nhiều repeats trong lab, giữ configuration diff và xác nhận rollback procedure.

## 37. Bài tập ôn tập có lời giải

### Bài 1 — Vì sao một counter lớn không có nghĩa vừa xảy ra lỗi?

`rx_dropped=100000` tại 10:30; không có baseline lúc 10:05. **Đáp án:** counter tích lũy; chưa biết tăng khi nào, interface/driver epoch hay traffic liên quan. Thu before/after đúng window và kiểm context.

### Bài 2 — Tính delta và rate

`tx_packets` tăng từ 50.000 lên 51.600 trong 8 giây. **Đáp án:** delta=1.600; rate trung bình=**200 packets/s** trên source counter đó.

### Bài 3 — Counter giảm thì làm gì?

`rx_packets` trước 900.000, sau 100, kernel log có NIC reset. **Đáp án:** `delta=INVALID`, counter epoch đổi. Chụp baseline mới sau reset; không báo −899.900 packet.

### Bài 4 — Cùng boot ID đủ chưa?

Boot ID trùng, netns inode khác, ifname cùng `eth0`. **Đáp án:** chưa, hai snapshots có thể thuộc hai stacks khác nhau. Không trừ; xác nhận app namespace/context.

### Bài 5 — Cùng netns nhưng ifindex khác

`eth0` ifindex 2 trước, ifindex 8 sau. **Đáp án:** nghi interface recreate/rename, counter identity khác; cần đọc link logs và mở run mới.

### Bài 6 — Cùng ifindex, driver reset

Boot/netns/ifindex giống nhưng `ethtool` log cho biết reset counters. **Đáp án:** vẫn không được trừ cumulative counters xuyên reset; ifindex không xác nhận epoch.

### Bài 7 — Netdev tx_drop và qdisc drop có cộng được không?

Trong 10 giây `tx_dropped +3`, `tc dropped +11`. **Đáp án:** không cộng máy móc; thuộc stages/definitions khác, có thể chồng lấn; đối chiếu exact qdisc/driver semantics.

### Bài 8 — Qdisc backlog 0 ở hai mốc

Một app bị jitter spike ở giữa. **Đáp án:** backlog là gauge, có thể peak rồi trở về 0. Cần time series/packet timestamps, không phủ định bufferbloat.

### Bài 9 — Rx_drop=0 chứng minh không mất gói?

Host server `rx_dropped` không tăng nhưng client UDP timeout. **Đáp án:** không; packet có thể mất upstream, bị firewall/receive-buffer/OS hoặc app fail. Cần per-flow sequence/capture nhiều điểm.

### Bài 10 — UDP receiver thiếu 20, UdpRcvbufErrors +20

**Đáp án:** hỗ trợ giả thuyết socket receive-buffer overflow trong interval, nhưng counters global có thể gộp flows và app loss còn do khác; cần NIC pcap/app sequence và host CPU.

### Bài 11 — TcpRetransSegs +50, một GET test trả 200

**Đáp án:** không biết retransmissions thuộc GET; counters global của nhiều sockets. Per-flow capture/`ss`/log mới quy được.

### Bài 12 — ACK có phải server đã xử lý HTTP?

Client pcap thấy server TCP ACK đủ request bytes, nhưng HTTP timeout. **Đáp án:** ACK chỉ xác nhận bytes TCP được nhận; không xác nhận HTTP handler hoặc response.

### Bài 13 — Permission denied trên nft list

`nft list ruleset` báo exit 1. **Đáp án:** dữ liệu nguồn **không quan sát được**, không được ghi “không có firewall” hoặc “rule counter 0”. Ghi stderr/exit code và xin quyền đọc phù hợp.

### Bài 14 — Thiếu ethtool

Host không có `ethtool`, script ghi command not found. **Đáp án:** công cụ không sẵn có, không có nghĩa NIC không có drops. Có thể dùng `ip -s link`/sysfs hoặc owner phê duyệt công cụ phù hợp.

### Bài 15 — Route đổi giữa before và after

Before request đi `eth0`, after default đi `tun0`. **Đáp án:** phép đo không còn đối chứng cùng path; xem VPN/route events và capture trên đúng interface.

### Bài 16 — Tcpdump báo kernel capture drops

tcpdump báo 2.000 dropped by kernel, receiver app xác nhận đủ UDP datagrams. **Đáp án:** capture path bị drop, không tự là WAN packet loss. Đo app sequence và packet ở điểm khác.

### Bài 17 — Tính bytes/s thành Mbit/s

`tx_bytes` tăng 2.000.000 bytes trong 4 giây. **Đáp án:** \(2\,000\,000\times8/4=4\,000\,000\) bit/s = **4 Mbit/s** trung bình theo counter đó, không chắc là app goodput.

### Bài 18 — Có thể cộng UdpInErrors và UdpRcvbufErrors không?

Cả hai tăng 10 trong interval. **Đáp án:** không, có thể một sự kiện cùng được tính ở nhiều counters; cần kernel semantics, không gọi 20 packet loss.

### Bài 19 — Một GET trả HTTP 200 nhưng body chưa đủ

Client log báo transferred 6/10 KB rồi RST. **Đáp án:** HTTP status 200 đã được nhận nhưng transfer có thể fail; cần body framing, TCP FIN/RST, client exit/status, không dừng kết luận ở status header.

### Bài 20 — Congestion trong 100 ms

Before/after qdisc backlog đều 0 nhưng app timeout. **Đáp án:** hai snapshots bỏ qua transient event; cần sampling/pcap/trace gần thời gian thực để kiểm.

### Bài 21 — Cấu hình DNS đổi nhưng GET cũng đổi peer

Before DNS trả IP A, after trả IP B. **Đáp án:** response timings/packet counters có thể khác CDN/region/route; không so như cùng endpoint khi không ghi resolved peer và source.

### Bài 22 — Conntrack count trước sau đều thấp

Gateway count trước 100000, sau 90000, giữa lúc lỗi monitoring cho peak max và insert_failed tăng. **Đáp án:** gauge hai mốc không loại peak; dùng time series + conntrack stats/logs, không flush state.

### Bài 23 — Firewall ALLOW counter tăng

Nftables allow packets tăng 100, app vẫn timeout. **Đáp án:** ALLOW ở một hook không chứng minh response trả tới client; kiểm NAT/return path/next firewall/server app.

### Bài 24 — IPv6 route/MTU và response lớn

HTTPS small GET tốt, large response treo, ICMPv6 PTB bị chặn. **Đáp án:** nghi PMTU black hole, không tự là random loss. Kiểm ICMPv6 Type 2, tunnel MTU, TCP MSS, packet sizes.

### Bài 25 — Quy trình sau chỉnh sửa có quyền

Sau policy change, một GET thành công. Đủ kết luận “khắc phục” chưa? **Đáp án:** chưa; cần run mới, before/after, same workload/time/path, counters và app SLO, rollback plan, không ảnh hưởng flows khác, so nhiều lần khi cần.


## 38. Câu hỏi thường gặp khi áp dụng trong vận hành

### 38.1. Có nên “reset counters về 0” trước khi chạy test?

**Không.** Chỉ cần chụp `before` và `after` rồi tính delta; việc reset driver statistics, iptables/nft counters, conntrack hoặc interface state có thể làm mất chứng cứ, gây gián đoạn cho flow khác và làm epoch không so được. Nếu counter có wrap/reset tự nhiên, ghi rõ và đo lại sau khi đã xác minh nguyên nhân.

### 38.2. Hai snapshot có cần phải đúng cùng giây không?

Không; cần **cùng đối tượng đo, cùng counter epoch và đúng cửa sổ** bao quanh probe. Ghi elapsed time có nguồn monotonic và timestamp UTC cho log correlation. Nếu phép thử chỉ dài vài chục milliseconds, hai snapshots không đủ phân giải thời gian: bổ sung packet capture/trace có timestamp.

### 38.3. Cần lưu những file nào tối thiểu để có ích?

Tối thiểu: metadata (boot/netns/interface/UTC/uptime), address/route/rules, netdev counters trước/sau, protocol/driver/qdisc counters liên quan giả thuyết, probe logs có peer/exit code/timing, và ghi chú background traffic. **Không bắt buộc lưu mọi source nhạy cảm**; nguyên tắc là thu đủ để chứng minh và hạn chế data exposure.

### 38.4. Nếu script chạy với thiếu quyền thì làm sao?

Ghi lại command, stderr và exit code; phần nào đủ dữ liệu thì phân tích phần đó. Nếu rule/NIC counters quan trọng nhưng thiếu quyền, yêu cầu owner cung cấp read-only evidence từ đúng namespace/hook. **Không coi error output là giá trị 0** và không tự nâng quyền ngoài phạm vi.

### 38.5. File `before` và `after` khác vì timestamp, vậy config đã đổi?

Chưa chắc. Các fields như `BEGIN_UTC`, route lifetime, IPv6 temporary address preferred lifetime, neighbor state và socket counts thay theo thời gian. Tách **cấu hình tĩnh** (next-hop/metric, MTU, DNS server, qdisc type/rule) khỏi dynamic state; nếu cần so JSON, kiểm key/semantics thay vì diff toàn bộ.

### 38.6. Một counter `rx_dropped` trên interface vật lý có phản ánh tất cả packet loss pod không?

Không. Pod có veth, CNI/eBPF policies, overlay, host firewall, socket buffer và remote path. Packet có thể bị bỏ trước/ sau physical NIC stats, hoặc ở endpoint bên kia. Cần xác định network namespace, dataplane hook, interface và per-flow packet path.

### 38.7. Counters global tăng đúng lúc test fail có phải là bằng chứng nhân quả?

Không đủ. Chúng có thể tăng bởi background traffic. Đó là **tương quan thời gian**, cần corroboration từ per-flow counters, pcap/sequence, request ID, rule matching và các lần đối chứng. Một counter mang tên “error” còn có thể tính loại sự kiện khác với app timeout.

### 38.8. Counter trên qdisc và NIC khác nhau có phải hệ thống báo sai?

Không nhất thiết. `tc` đo packets tại queue discipline; `ip -s`/driver stats đo theo semantics thiết bị. Một packet có thể bị drop trước NIC hoặc vượt qdisc rồi bị drop ở nơi khác; một số counters có phạm vi chồng lấn. Xem hook/queue/driver/source chứ không cộng dồn các số.

### 38.9. Có thể đo loss bằng `TcpRetransSegs` tăng không?

Chỉ đo được **số sự kiện retransmit theo kernel counter**, không tự tính network loss end-to-end. Retransmit có thể do mất data, mất ACK, reordering hoặc spurious recovery; flow khác cũng có thể tạo counter. Per-flow SEQ/ACK/capture hai đầu mới hỗ trợ định vị.

### 38.10. Nếu test thành công nhưng người dùng vẫn báo lỗi?

Xem khác biệt **giờ đo, region/CDN IP, client source, network path, VPN/SSID, protocol, request size, authentication, background load và app behavior**. Một GET health có thể không tái hiện request lớn/streaming/lệnh ghi DB. Không ép thay cấu hình chỉ vì một synthetic test không phát hiện sự cố.

### 38.11. Có nên lưu pcap ở mọi lần chụp?

Không bắt buộc. Pcap có overhead và nguy cơ lộ dữ liệu. Chỉ dùng khi câu hỏi cần packet-level correlation và đã có quyền; giới hạn interface, filter, snaplen, duration, số packets và retention. Nếu chỉ cần xác nhận qdisc drop delta, cấu hình/qdisc log có thể đủ để đặt giả thuyết ban đầu.

### 38.12. Lưu hash evidence có giải quyết vấn đề bảo mật không?

Hash như SHA-256 giúp kiểm **tính toàn vẹn** của file, không mã hóa nội dung và không chứng minh file đã được thu từ đúng host nếu thiếu metadata/chain of custody. Nếu quy trình yêu cầu, tính hash trên artifacts đã kiểm quyền và lưu manifest trong kho evidence; áp **encryption/access control/redaction/retention** độc lập. Không đính kèm raw file chứa IP/secrets vào ticket công khai chỉ vì đã có hash.

## 39. Mẫu biên bản điều tra trước–sau

Điền biên bản sao cho một kỹ sư khác có thể tái hiện **cùng phạm vi**, hiểu metric nào thật sự được đo và biết giới hạn của kết luận.

```text
Incident ID / run ID:
Operator role / authorized scope:
Service=NETWORK_TROUBLESHOOTING; affected client/application:
Symptom + timestamp UTC/timezone + site/region:
Client host/container, kernel, boot ID, netns inode:
Interface name + ifindex + link kind, VLAN/VRF/VPN:
Route/source/peer IP, IPv4/IPv6, DNS A/AAAA if relevant:
Transport and application protocol (ICMP/TCP/UDP/QUIC/TLS/HTTP/gRPC):
Hypothesis and what observation would falsify it:
Test target, method, payload/packet size, rate and request count:
Timeout, duration, allowed traffic budget and stop conditions:
Background traffic/load and clock sync/offset:
Snapshot BEFORE start/end UTC and monotonic uptime:
Snapshot AFTER start/end UTC and monotonic uptime:
Sources captured: ip addr/route/rules, sysfs, ethtool, tc,
  /proc/net/snmp/netstat, ss, nft/conntrack (when authorized):
Commands that failed and EXIT_CODE/stderr:
Identity/counter epoch verified or INVALID:
Config differences (source, route, MTU, policy, qdisc):
Counter before/after/delta/rate, units and semantics:
Gauge values/time series if present; peak vs endpoint snapshots:
Probe result: peer, exit code, HTTP/gRPC status and timing:
Per-flow packet/sequence/ACK evidence, capture location/drop stats:
App/server/proxy logs and request ID correlation:
Last point where packet was seen and next boundary where absent:
Observations, supported hypotheses, untested alternatives:
Evidence retention/permission/redaction/hash policy:
Owner, approved intervention, rollback and post-change validation:
Conclusion confidence and missing evidence:
```

### 39.1. Một kết luận tốt, có giới hạn bằng chứng

> “Trong run `INC-2026-0123-01`, cả hai snapshot trên host Linux cùng boot ID, network namespace và interface `eth0`. Route tới backend test đi qua `eth0` không đổi; `tc qdisc` có cùng type/handle. Trong cửa sổ 8 giây bao quanh một GET read-only, qdisc dropped counter tăng 11, trong khi `eth0 tx_dropped` tăng 3 và host-global `TcpRetransSegs` tăng 4. GET nhận HTTP 200 trong 420 ms. Các counters chứng minh một số drop/retransmission events đã xảy ra trên host nhưng **chưa đủ chứng minh thuộc request GET**, vì có background traffic. Cần đối chiếu per-class qdisc counters, client/server TCP stream capture và request ID khi tái hiện latency cao.”

Kết luận này trả lời **đo gì, ở đâu, trong bao lâu, biến nào giữ nguyên và điều gì chưa chứng minh được**. Nó cũng không tự gọi GET thành công nghiệp vụ nếu chỉ quan sát HTTP status.

### 39.2. Một kết luận không đạt

> “`rx_dropped` là 100000, vậy mạng mất 100000 packets hôm nay. Tắt firewall, reset card mạng và flush conntrack để làm bộ đếm sạch rồi test lại.”

Sai vì không có baseline/time window, không xác định interface/counter epoch/flow và đề xuất những hành động có thể gây outage, phá state và làm mất chứng cứ.

### 39.3. Quyền sở hữu và bàn giao

Ghi rõ ai có quyền **đọc counters**, ai chịu trách nhiệm **router/firewall/NIC/CNI/OS/app**, ai phê duyệt thay đổi và điều kiện rollback. Người chẩn đoán có thể chỉ thu/so bằng chứng mà không có quyền sửa production; kết quả vẫn hữu ích nếu nêu đúng ranh giới và bước kiểm tiếp. Đừng dùng status **WRITTEN** của bài học hoặc kết quả một snapshot làm bằng chứng hệ thống đã được QA/publish/khắc phục sự cố.

## 40. Checklist hoàn thành và thông điệp cốt lõi

Một lần **lưu cấu hình cùng bộ đếm trước sau phép thử có kiểm soát** đạt chất lượng khi:
 
1. **Đã xác định triệu chứng** cùng ứng dụng, request/flow, vị trí, thời gian, protocol và đường đi thực từ DNS/IP/routing tới TCP/TLS/HTTP.
2. **Đã chốt giả thuyết kiểm chứng được**, biến cần giữ cố định, endpoint được phép, max duration/bitrate/requests và tiêu chí dừng.
3. **Đã lưu boot/netns/interface identity**, kernel/driver/context; không so hai ảnh của container và host hoặc interfaces đã recreate.
4. **Đã chụp cấu hình** gồm address, route, policy rules, DNS, MTU/link, qdisc và firewall policy theo phạm vi/quyền.
5. **Đã chụp đúng counters** ở NIC, driver, qdisc, TCP/IP, UDP, socket/conntrack và ghi source/units/semantics; gauge và cumulative không trộn.
6. **Đã lưu BEGIN/END UTC và monotonic uptime** của từng snapshot, thời gian chính xác của probe và lỗi các command.
7. **Đã kiểm counter epoch** trước khi trừ; nếu giảm/reset/wrap không chứng minh được, đánh dấu INVALID thay vì sửa số.
8. **Đã tính delta/rate hợp lệ** theo elapsed và counter identity; không dùng tổng từ reboot làm số packet mất trong test.
9. **Đã đối chiếu per-flow evidence**, packet/SEQ/ACK, client/server app logs và request IDs để tránh gán global counters cho một GET.
10. **Đã kiểm capture limitations**: snaplen, offload, SPAN/kernel capture drops, NAT/proxy, alternate routes và clock skew.
11. **Đã bảo vệ dữ liệu**: tối thiểu cần thiết, quyền thư mục, không log token/credentials, retention/redaction/hash theo chính sách.
12. **Đã tách nguyên nhân cạnh tranh**: queueing, Wi-Fi, UDP socket overflow, PMTU, conntrack, TCP ACK loss, DNS/TLS, proxy/backend/DB.
13. **Không thay đổi hạ tầng theo phỏng đoán**: không flush firewall/conntrack, reset NIC, clear counters, chỉnh qdisc/sysctl hoặc bão hòa link để “xem lỗi”.
14. **Có kế hoạch đo lại** sau thay đổi được owner phê duyệt: run ID mới, cùng endpoint/workload, baseline/counters mới, kiểm app outcome và rollback.

**Điểm mấu chốt:** một counter chỉ có giá trị chẩn đoán khi biết **nó thuộc thiết bị, namespace và lớp xử lý nào; được reset lúc nào; tăng trong khoảng nào; và có liên quan tới packet/request nào**. Kết hợp **cấu hình + counter trước/sau + phép thử nhỏ có kiểm soát + log/pcap đúng luồng** giúp rút ngắn phạm vi điều tra mạng Linux mà không tạo thêm gián đoạn. Đó là cách làm việc cốt lõi của **NETWORK_TROUBLESHOOTING**: đo, đối chiếu, đặt giả thuyết có thể bác bỏ, và chỉ thay đổi sau khi có đủ bằng chứng.
