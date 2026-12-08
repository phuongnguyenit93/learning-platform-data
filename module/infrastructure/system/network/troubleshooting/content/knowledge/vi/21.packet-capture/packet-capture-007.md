# Phát hiện gói bị bỏ tại chính công cụ thu thập

## Mục tiêu học tập

Trong chương **Bắt gói tin** của mô-đun **NETWORK_TROUBLESHOOTING**, một file pcap không nhất thiết chứa mọi packet từng đi qua điểm đo. Khi phân tích DNS, IP/routing, TCP, TLS hoặc HTTP, việc thiếu SYN-ACK, ICMP Packet Too Big, DNS response hay TCP segment có thể là **mất gói trên mạng**, nhưng cũng có thể là **chính hệ thống capture không thu kịp**.

Bài học rèn quy trình nhận diện và kiểm chứng gói bị bỏ tại **SPAN/TAP, NIC/driver, kernel capture buffer, libpcap, userspace writer và bộ lưu trữ**. Bạn sẽ học cách dùng công cụ đo, log, counters, packet capture và đối chiếu giữa nhiều điểm để khoanh vùng lỗi **thay vì chỉnh firewall, route, TCP hoặc cấu hình capture theo phỏng đoán**.

Sau bài học, bạn có thể:

1. Phân biệt **network loss**, **capture loss**, packet bị filter có chủ đích, payload bị cắt bởi snaplen và data bị overwrite do ring buffer.
2. Mô tả pipeline từ **packet trên dây đến pcap/pcapng** và xác định nơi có thể mất packet.
3. Diễn giải `packets captured`, `packets received by filter` và `packets dropped by kernel` đúng phạm vi backend.
4. Dùng **delta counters**, gói/giây (pps), CPU, NIC/driver và thời gian thu để đánh giá độ tin cậy của mẫu.
5. Viết filter, snaplen và lệnh thu thập **ngắn, hạn chế tải và bảo vệ dữ liệu** trên Linux/macOS/Windows.
6. Phân biệt Wireshark capture/display filters, caplen/origlen, TCP expert warnings và metadata pcapng.
7. So sánh các điểm capture độc lập, kể cả khi đi qua NAT/proxy/tunnel, để không quy nhầm lỗi cho router/firewall.
8. Viết biên bản có **chất lượng phép đo** riêng với **giả thuyết mạng**, nêu rõ phần còn thiếu.

> **Nguyên tắc:** “Không thấy packet trong pcap” chỉ nói về **tập bản ghi đã lưu**, không chứng minh packet không từng xuất hiện trên đường mạng. Ngay cả `dropped by kernel = 0` cũng không bảo đảm dữ liệu thu đầy đủ.

## 1. Câu hỏi đầu tiên: gói mất ở đâu?

~~~text
Client A               Firewall R                   Server B
   |                        |                           |
   |------ TCP SYN -------->|----------- SYN ---------->|
   |                        |<-------- SYN-ACK ----------|
   |<------ SYN-ACK --------|                           |
~~~

Nếu file capture tại R có SYN nhưng không có SYN-ACK, có các giải thích cạnh tranh:

- Server B không phát SYN-ACK vì listener/backlog hoặc đường xử lý.
- SYN-ACK bị mất trước khi đến R do routing, firewall, ACL, packet loss hoặc đường về khác.
- SYN-ACK đã đi qua R nhưng **cổng SPAN/mirror không phát đủ bản sao**.
- Capture NIC, RX queue, driver hoặc kernel buffer bị quá tải.
- Công cụ chỉ ghi SYN vì capture filter; hoặc đã dừng trước lúc phản hồi đến.
- Dữ liệu còn trong file nhưng display filter che khuất, snaplen quá ngắn hoặc file đầu phiên bị ghi đè.
- Gói thuộc địa chỉ/cổng khác do NAT, tunnel hoặc proxy nên người điều tra tìm sai tuple.

**Không được kết luận thiết bị R DROP từ một pcap thiếu SYN-ACK**, đặc biệt nếu chưa biết có drops ngay tại hệ thống thu.

| Quan sát | Chứng minh được | Chưa chứng minh |
| --- | --- | --- |
| tcpdump báo kernel dropped > 0 | Có capture drops mà backend báo | Packet bị mất chính là SYN-ACK cần tìm |
| NIC `rx_missed_errors` tăng | Có dấu hiệu packet không được NIC/driver nhận đủ | Server không gửi gói |
| SPAN port discarded tăng | Mirror có thể làm mất **bản sao thu thập** | Data-plane tới server bị mất |
| Packet có `caplen < origlen` | Record còn nhưng payload bị cắt | Toàn packet bị drop |
| Receiver nhận đủ dữ liệu, pcap thiếu segment | Capture có thể không đầy đủ | Mọi hop đều không có lỗi |
| Zero kernel drops | Kernel không báo drops trong bộ đếm đó | Trước kernel cũng không mất packet |

Các dải IP `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` dưới đây chỉ là **địa chỉ tài liệu**; không tự ý chạy lệnh vào đích không được phép.

## 2. Pipeline thu thập: các điểm có thể mất packet

~~~text
Gói trên dây
    |
    v
SPAN/mirror/TAP/aggregator (nếu có)
    |
    v
Capture NIC RX queue / DMA ring
    |
    v
Driver, NAPI, softirq và kernel
    |
    v
Capture socket/BPF filter và kernel buffer
    |
    v
libpcap/Npcap/BPF/capture backend
    |
    v
tcpdump/dumpcap/Wireshark/collector
    |
    v
Userspace decode/queue/writer, filesystem/disk
    |
    v
File pcap/pcapng còn giữ được
~~~

Pipeline thực tế khác nhau giữa Linux AF_PACKET, macOS/BSD BPF, Windows Npcap và thiết bị network appliance. Một endpoint capture không cần SPAN; một flow qua eBPF/XDP, offload hoặc virtual interface có thể có điểm quan sát khác.

| Vị trí | Cơ chế gây thiếu dữ liệu | Bằng chứng tham khảo |
| --- | --- | --- |
| **SPAN/mirror** | Oversubscription, chỉ mirror một chiều, sampling | Switch mirror counters/cấu hình |
| **TAP aggregator** | Tổng tốc độ input vượt output hoặc buffer | TAP/aggregation telemetry |
| **NIC RX** | RX descriptor/buffer/ring không đủ | Driver missed/no-buffer counters |
| **Kernel softirq** | CPU/backlog không xử lý kịp burst pps | Softnet/softirq metrics theo kernel |
| **Kernel capture buffer** | Ứng dụng không đọc socket kịp | Libpcap dropped by kernel |
| **User space** | Live decoding, stdout/SSH, ghi file chậm | CPU, memory, write latency |
| **Storage** | Disk full/error, writer crash, file rotation | Writer logs/exit code/file timestamps |
| **Chủ đích** | BPF filter, snaplen, `-c`, timeout, sampling | Command và capture metadata |

**Không cộng các tầng thành một số packet loss duy nhất.** Một số counters chồng lấn hoặc đếm các đối tượng khác nhau; những packet đã mất ở SPAN không thể được kernel capture biết tới.

## 3. Phân biệt bốn trường hợp thiếu thông tin

### 3.1. Mất gói thật trên đường mạng

Router, firewall, interface hoặc queue bỏ packet trong data path. Chứng minh bằng log/counters của hop, capture đủ tin cậy ở hai phía hoặc endpoint telemetry, không chỉ bằng khoảng trống trong pcap.

### 3.2. Capture bỏ gói

Packet đi tới hoặc qua điểm thu nhưng không được ghi nhận do năng lực SPAN/NIC/kernel/userspace. Nếu capture chỉ là **bản sao** từ mirror, ứng dụng thật có thể vẫn nhận packet. Nếu packet mất tại NIC của chính endpoint thì ứng dụng cũng có thể bị ảnh hưởng. Ghi rõ vị trí collector nằm **trên data path hay đường mirror**.

### 3.3. Packet không thuộc phạm vi phép thu

Capture filter:

~~~text
tcp and host 192.0.2.20 and port 443
~~~

sẽ không lưu DNS UDP/53 hoặc ICMP PTB. Dừng sau `-c 300`, duration 15 giây hay vòng file ring đều hạn chế phạm vi dữ liệu. Không gọi packet nằm ngoài filter/time window là kernel drops.

### 3.4. Packet có mặt nhưng bị cắt payload

~~~text
Original packet length (origlen): 1514 bytes
Captured length (caplen):         128 bytes
=> Có record packet, nhưng không lưu mọi byte.
~~~

**Caplen nhỏ hơn origlen không chứng minh mất packet trên mạng**. Snaplen nhỏ có thể đủ để xem TCP flags nhưng thiếu header sau tunnel/IPv6 extension, hoặc không đủ để phân tích payload TLS/HTTP.

## 4. Đọc tổng kết tcpdump/libpcap đúng phạm vi

Một output minh họa:

~~~text
12450 packets captured
13210 packets received by filter
760 packets dropped by kernel
~~~

Các số này **không có công thức cộng trừ áp dụng thống nhất mọi OS**.

- **packets captured:** số packets tcpdump đã nhận/xử lý theo bộ đếm của công cụ. Muốn biết file cuối có đủ phải xem writer status/file integrity.
- **packets received by filter:** số liệu tại backend/filter theo OS và libpcap. Cách đếm có thể khác Linux, BSD, Windows, version/capture mode.
- **packets dropped by kernel:** gói bị bỏ mà cơ chế kernel capture có thể báo; thường do capture socket buffer tràn hoặc userspace đọc không kịp. Lớn hơn 0 là dấu hiệu mẫu capture **có thể thiếu packet**.
- **packets dropped by interface:** chỉ có ở một số backend; nếu không hiện, ghi **N/A**, không ghi 0.

### 4.1. Vì sao dropped by kernel bằng 0 chưa đủ?

Packet có thể mất ở mirror switch, TAP aggregator, NIC RX ring, driver trước capture socket; hoặc bị filter có chủ đích, đi interface khác, capture đã dừng, file bị rotate/overwrite. Backend có thể không cung cấp số drop hữu ích. Zero chỉ giới hạn **ở bộ đếm kernel mà công cụ đã báo**.

### 4.2. Không tự lấy received − captured = dropped

~~~text
Một ví dụ:
  13.210 received by filter
  12.450 captured
     760 dropped by kernel

Chênh lệch tình cờ là 760.
Không coi quan hệ này là bất biến chung mọi backend.
~~~

Semantics, thời điểm và đơn vị counters khác nhau. Ghi tool version, capture interface, filter, backend và snapshot/duration trước khi diễn giải. Cũng không cộng counters từ các NIC queues thành tổng nếu driver đã báo tổng riêng.

## 5. Lệnh Linux thu ngắn và in thống kê

Trên Linux có GNU coreutils, có thể yêu cầu SIGINT khi hết thời gian để tcpdump có cơ hội in summary:

~~~bash
# CHỈ làm trên host/interface có quyền và IP đích được phép.
# 15 giây hoặc 300 packets, điều kiện nào tới trước.
sudo timeout -s INT 15 tcpdump -ni eth0 \
  -c 300 -s 128 -B 4096 \
  'tcp and host 192.0.2.20 and port 443'
~~~

Diễn giải:

- `-n` tắt dịch DNS/service names để giảm overhead khi in.
- `-i eth0` phải là interface đúng; chọn nhầm NIC sẽ cho kết luận sai.
- `-c 300` dừng khi đủ số packets. Nếu đạt giới hạn sau 2 giây thì **không có capture ở giây thứ 10**.
- `-s 128` giới hạn số byte lưu mỗi packet; phần sau bị cắt, không phải packet loss.
- `-B 4096` yêu cầu kernel buffer, thường tính **KiB** trong tcpdump phổ biến trên Linux; actual size có thể bị OS điều chỉnh.
- `timeout -s INT 15` là cú pháp GNU, không mặc định có trên macOS/Windows.
- BPF chỉ lưu traffic TCP của đúng host/port.

Nếu công cụ bị kill, crash hoặc backend không báo summary, ghi **not reported**. Không kết luận không có drops.

### 5.1. Chọn filter theo câu hỏi

Nếu cần xem TCP handshake:

~~~bash
sudo timeout -s INT 15 tcpdump -ni eth0 \
  -c 200 -s 128 -B 4096 \
  'tcp and host 192.0.2.20 and port 443 and (tcp[tcpflags] & tcp-syn != 0)'
~~~

**Filter SYN-only sẽ bỏ ACK thuần, DATA và FIN không có SYN**. Không dùng file này để kết luận TCP data đã mất.

Nếu cần kiểm tra ICMP Packet Too Big/Fragmentation Needed cùng TCP:

~~~bash
sudo timeout -s INT 15 tcpdump -ni eth0 \
  -c 300 -s 160 -B 4096 \
  '(tcp and host 192.0.2.20 and port 443) or icmp or icmp6'
~~~

Filter ICMP rộng hơn có thể tăng traffic. Chỉ sử dụng khi phạm vi/thời gian được phê duyệt.

## 6. Đọc delta counters thay vì một ảnh chụp

~~~text
T0 = 02:10:00 UTC
NIC rx_missed_errors:    420
Kernel capture dropped:  50

T1 = 02:10:15 UTC
NIC rx_missed_errors:    780
Kernel capture dropped: 250

Delta 15 giây:
NIC missed: +360
Kernel capture dropped: +200
~~~

**Kết luận được:** cả hai counter tăng cùng thời điểm. **Không chứng minh:** có 560 packets riêng biệt bị mất; các tầng có thể có overlap hoặc định nghĩa đếm khác. Nếu NIC/collector restart hoặc counter reset giữa T0/T1, delta không hợp lệ.

Cần theo dõi **pps, Mbps, packet size distribution, CPU softirq, RX queues, disk write rate**, vì nhiều packets nhỏ tạo pps cao ngay cả khi băng thông không đầy. Ghi khoảng đo, không so bộ đếm tích lũy nhiều ngày với một phiên capture 15 giây.

## 7. Linux: quan sát NIC, driver và kernel

Các lệnh dưới đây đều **chỉ đọc**:

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# NIC packet/error/drop counters.
ip -s link show dev eth0

# Driver-specific counters và thông tin driver.
sudo ethtool -S eth0
sudo ethtool -i eth0

# Cấu hình RX/TX ring, không phải ring occupancy thực.
sudo ethtool -g eth0

# Thống kê kernel; layout phụ thuộc phiên bản.
cat /proc/net/softnet_stat
cat /proc/softirqs

# Áp lực tài nguyên collector.
uptime
free -h
df -h
~~~

Tên `rx_missed_errors`, `rx_no_buffer_count`, `rx_dropped`, `rx_fifo_errors` hoặc per-queue counters **không bắt buộc có ở mọi NIC**. Đọc driver/vendor documentation khi cần; đừng gán ý nghĩa cố định cho mọi cột. `/proc/net/softnet_stat` có các cột hex phụ thuộc kernel; **không dùng vị trí cột nhớ theo một bản kernel như quy tắc chung**.

Nếu NIC drops tăng nhưng libpcap dropped=0, có thể mất tại NIC/driver **trước capture socket**. Không chạy `ethtool -G` đổi ring, `sysctl` chỉnh buffer hay disable offload trong bước quan sát.

## 8. Capture filter khác Wireshark display filter

**Capture filter** thường dùng BPF để quyết định packets nào được thu vào file. Ví dụ:

~~~text
tcp and host 192.0.2.20 and port 443
udp and port 53
icmp or icmp6
~~~

Nếu capture filter chỉ có TCP/443, không nhìn thấy DNS response UDP/53 hoặc ICMP Fragmentation Needed **là hành vi đúng**, không phải chứng cứ kernel drop. Muốn trả lời câu hỏi khác phải thiết kế filter khác ngay từ khi thu.

**Display filter** chỉ quyết định record đã có nào đang hiển thị trong Wireshark:

~~~text
tcp.flags.syn == 1
tcp.analysis.retransmission
icmpv6.type == 2
~~~

Nếu xóa display filter mà ACK/Data xuất hiện lại, đó là **trường hợp gói bị ẩn**, không phải capture bị mất. Một display filter không thể phục hồi gói đã bị BPF capture filter loại từ đầu.

| Tính chất | Capture filter | Display filter |
| --- | --- | --- |
| Áp dụng | Trong/giáp quá trình thu trước khi file được ghi | Khi xem những packet records đã có |
| Thay đổi số record lưu | Có | Không, trừ khi export subset |
| Ví dụ TCP SYN | `tcp[tcpflags] & tcp-syn != 0` | `tcp.flags.syn == 1` |
| Ví dụ DNS | `udp port 53` | `dns` |
| Có thể đổi để xem record cũ? | Không | Có |
| Có tính là dropped by kernel? | Packet bị loại chủ đích thường không tính như kernel-buffer drops | Không |

**Không dùng cú pháp BPF trong Wireshark display filter và ngược lại.** Khi báo cáo, ghi cả hai filter nếu có, không chỉ nói “đã lọc TCP”.

### 8.1. Vấn đề chồng lấn định nghĩa counters

Một backend capture có thể đếm “packets received by filter” theo nghĩa khác backend khác. Bởi vậy, số packet mà Wireshark đang **display** càng không thể đem so trực tiếp với “received by filter” để tính drop rate. Cần xem chính xác nguồn số liệu, family, interface và thời gian đo.

### 8.2. Export selected packets không tạo chứng cứ đầy đủ

Một người dùng có thể xuất **Displayed packets only** từ Wireshark. Tệp mới không còn records không match display filter; đây là **subset được chọn khi export**, không phải packet loss tại NIC/kernel. Hãy giữ thông tin về file gốc, file đã export và điều kiện lựa chọn.

## 9. Snaplen, caplen, origlen và sự khác biệt với packet loss

Một packet có thể tồn tại trong file nhưng **bị cắt payload**:

~~~text
Record #1254:
  Original packet length: 1514 bytes
  Captured packet length:  128 bytes

=> Có 1 packet record.
=> Phần sau 128 byte không được ghi.
=> Không chứng minh loss trên đường truyền.
~~~

Tùy câu hỏi, snaplen 96/128/160 bytes có thể đủ cho một số headers, nhưng **VLAN, IPv6 extension, GRE/VXLAN, TCP options** có thể đẩy transport header vượt giới hạn. Nếu không đọc được MSS/TCP flags, kiểm tra snaplen và encapsulation trước khi cho rằng packet bị lỗi.

### 9.1. Khi nào -s 0 hữu ích và khi nào không?

Tcpdump hiện đại dùng `-s 0` để yêu cầu snaplen lớn/theo khả năng capture và có thể ghi gần như toàn bộ packet. Đây có thể giúp phân tích sâu, nhưng tăng **disk throughput, CPU, dữ liệu cá nhân và nguy cơ lộ credential**. Không tự bật full payload trên production.

### 9.2. TSO/GSO/GRO/LRO làm số packet hiển thị khác on-wire

NIC/kernel có thể **segment khi gửi** hoặc **aggregate khi nhận**:

~~~text
Host capture (trước TSO segmentation):
  Buffer TCP data ~8 KiB

Sau NIC segmentation trên wire:
  Nhiều IP packets theo MTU/MSS tương ứng
~~~

Một record “packet” lớn hơn MTU trong pcap host **không tự chứng minh** packet quá MTU trên dây. GRO/LRO cũng có thể làm host nhìn thấy traffic đã gộp. Đọc **điểm capture so với offload**, NIC/driver settings, MSS và capture ở điểm mạng ngoài host khi cần. Không tắt offload chỉ để hiển thị thuận mắt.

### 9.3. Không so interface RX tổng với pcap có filter hẹp

Nếu NIC RX 100.000 packets trong 15 giây và capture TCP/443 lưu 3.000 packets, chênh lệch 97.000 **không phải 97.000 packets dropped**: nó có thể chứa broadcast, UDP, TCP port khác và packets không match filter. Muốn ước tính loss phải có **denominator cùng phạm vi**.

## 10. Userspace writer, I/O và vòng lưu trữ

In mỗi packet với `-vv` qua stdout/SSH hoặc live Wireshark decode nhiều protocol có thể làm userspace xử lý chậm. Khi ứng dụng không đọc capture socket kịp, kernel buffer có thể tràn. Ghi file thường giảm per-packet output overhead, nhưng disk chậm vẫn làm nghẽn.

~~~bash
# CHỈ khi được phép, dùng file path bảo mật, không ghi đè dữ liệu thật.
# Thời gian tối đa 15 giây hoặc 500 packets.
sudo timeout -s INT 15 tcpdump -ni eth0 \
  -c 500 -s 128 -B 4096 \
  -w /tmp/incident-capture.pcap \
  'tcp and host 192.0.2.20 and port 443'
~~~

Ví dụ `/tmp/incident-capture.pcap` chỉ minh họa lưu ở **máy thực hành có quyền**. Pcap có thể chứa IP, hostname, địa chỉ nội bộ, token/cookie hoặc payload nhạy cảm; cần chọn đường lưu, permissions, retention và kênh bàn giao theo chính sách. Không tự tạo capture ở môi trường production khi chưa được phê duyệt.

### 10.1. Flush thường xuyên có thể tốn tài nguyên

Các tùy chọn như `-U` (packet-buffered output) hoặc `-l` (line-buffered stdout) có thể hữu ích cho quan sát ngay, nhưng tùy tình huống làm tăng overhead. Không bật live verbose, immediate flush và full payload cùng lúc trên link tốc độ cao rồi quy toàn bộ drops cho mạng.

### 10.2. Disk full làm file mất phần cuối phiên

Nếu writer báo **No space left on device**, I/O error hoặc process crash, file có thể ngừng từ T+20s trong khi incident diễn ra đến T+50s. Không lấy file không còn records sau T+20s để nói “mạng ngừng phát gói”. Ghi **process exit status, disk free, writer error, file end timestamp**, và không sửa firewall từ file bị lỗi.

### 10.3. Ring buffer overwrite khác capture drops

Một số công cụ giữ tối đa ba file pcapng và ghi đè file cũ nhất. TCP SYN có thể ở file đầu đã mất, chỉ còn TCP data trong file cuối. Đó là **file retention/rotation**, không tự đồng nghĩa kernel drops.

Ghi rõ rotation policy, số file, file size, start/end của mỗi file và những đoạn thời gian đã bị overwrite. Không đưa ra kết luận về giai đoạn không còn dữ liệu.

### 10.4. Ghi file nhanh hơn không có nghĩa không drop

Một collector có thể ghi file nhanh nhưng vẫn gặp **NIC RX missed** hoặc **SPAN egress discards**. Một buffer lớn có thể hấp thụ burst nhưng không giải quyết throughput trung bình không đủ. Cần đo đúng tầng bottleneck.

## 11. Wireshark, dumpcap, pcap và pcapng

Wireshark thường bắt packets thông qua một capture backend như dumpcap/libpcap/Npcap. GUI có thể hiển thị capture statistics, nhưng **không phải OS/backend nào cũng báo mọi số drop**.

### 11.1. Checklist trước khi Start Capture

1. Xác minh **interface và direction** (endpoint NIC, VPN, SPAN/TAP).
2. Đặt **capture filter** theo câu hỏi điều tra.
3. Chọn snaplen đủ headers nhưng hạn chế payload nhạy cảm.
4. Giới hạn duration, số packet hoặc file/ring size.
5. Kiểm tra dung lượng lưu và quyền xem file.
6. Xem CPU/PPS/driver telemetry của collector trước khi thu.
7. Khi dừng, ghi dropped/received stats hoặc **N/A nếu không được báo**.

“Không thấy dòng dropped trong GUI” không tương đương “0 dropped”.

### 11.2. pcap và pcapng có metadata khác nhau

| File | Chứa | Giới hạn |
| --- | --- | --- |
| **pcap** | Packet records, timestamps, caplen/origlen, link type | Thường không lưu capture-session drop counters đầy đủ |
| **pcapng** | Packet records, nhiều interface và optional metadata | Có thể có **Interface Statistics Block (ISB)**, không bắt buộc |
| CSV/text export | Fields đã xuất | Có thể mất metadata/interface/drop stats |
| Saved displayed subset | Records theo filter hiển thị | Không đại diện toàn capture session |

Một file pcapng **không tự bảo đảm** có ISB hoặc `ifdrop`/capture dropped statistics. Nếu metadata vắng mặt, đánh dấu **không có thông tin**, không tự ghi zero.

### 11.3. Đọc file metadata khi công cụ có sẵn

~~~bash
# Các lệnh chỉ đọc file capture đã được phép.
capinfos /tmp/incident-capture.pcap
capinfos -I /tmp/incident-capture.pcapng
~~~

`capinfos` và tùy chọn `-I` phụ thuộc bản Wireshark đã cài. Nếu không có thông tin dropped, không dùng nó để bác bỏ capture loss. Không tự cài tools vào máy đang sự cố nếu việc đó đòi thay đổi packages/quyền.

### 11.4. dumpcap trong lab

~~~bash
# Chỉ tại điểm được phép, thay interface và output path.
dumpcap -i eth0 -a duration:15 \
  -f 'tcp and host 192.0.2.20 and port 443' \
  -s 128 -w /tmp/incident-capture.pcapng
~~~

Dumpcap có thể in statistics khi dừng. Đơn vị `-B` của dumpcap có thể khác tcpdump; **đọc help/manual phiên bản cụ thể**, không copy giá trị buffer giữa công cụ một cách máy móc.

## 12. Windows: Npcap và adapter statistics

Windows có thể chạy Wireshark/Npcap, Windows Packet Monitor hoặc network tracing theo phiên bản. Npcap drops và NIC adapter discards thuộc **các tầng khác nhau**.

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# Đọc counters của adapter, không đổi cấu hình.
Get-NetAdapterStatistics |
  Select-Object Name, ReceivedBytes, ReceivedUnicastPackets, ReceivedDiscardedPackets, ReceivedPacketErrors

# Xem interface đang hoạt động.
Get-NetAdapter |
  Select-Object Name, Status, LinkSpeed, InterfaceDescription

# Nếu môi trường có dùng tracing, chỉ đọc trạng thái.
netsh trace show status
~~~

Tên/counter support khác giữa Windows và NIC drivers. `ReceivedDiscardedPackets` **không bằng** `packets dropped by kernel` của Npcap; lấy delta và ghi phạm vi từng nguồn. Thiếu trường là N/A.

Một số bản Windows hỗ trợ:

~~~powershell
pktmon help

# Chỉ khi phiên bản hiện tại có lệnh read-only:
pktmon counters
~~~

Không bật tracing toàn máy, tắt antivirus/endpoint security hoặc cài packet driver mới chỉ để “thử” khi chưa được cấp quyền.

### 12.1. Bắt sai adapter rất thường gặp

- VPN chuyển TCP qua virtual adapter thay vì Ethernet.
- Hyper-V/vEthernet, WSL hoặc loopback có traffic không giống NIC vật lý.
- Một app dùng proxy, nên TCP kết nối tới proxy IP chứ không trực tiếp tới service IP.
- Wi-Fi driver offload có thể thay điều kiện capture.

Nếu không thấy packet trên Wi-Fi nhưng application hoạt động, xác minh route/proxy/interface thật trước khi nói capture bị drops.

## 13. macOS/BSD: BPF và counters khác Linux

macOS/BSD thường không có `/proc/net/softnet_stat` và GNU `timeout` mặc định. Có thể đọc:

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# en0 chỉ là interface ví dụ; kiểm tra route trước.
ifconfig en0
netstat -ib -I en0

# Xem khả năng của bản tcpdump hiện tại.
tcpdump -h
~~~

Khi có quyền, có thể bắt gói giới hạn packet count và **dừng thủ công bằng Ctrl+C** khi hết cửa sổ:

~~~bash
sudo tcpdump -ni en0 -c 200 -s 128 \
  'tcp and host 192.0.2.20 and port 443'
~~~

Nếu traffic ít, `-c 200` có thể làm lệnh tiếp tục chờ khá lâu; phải chủ động dừng theo giới hạn cho phép. Đọc summary theo chính OS/libpcap đang có. Không giả định số counter drops giống Linux.

## 14. SPAN/TAP: có thể drop trước khi NIC được nhìn thấy

~~~text
Switch có nhiều cổng nguồn, mỗi cổng có thể 1 Gbps
            |
            v
SPAN mirror traffic tổng hợp
            |
            v
Monitor port 1 Gbps
            |
            v
Capture NIC 1 Gbps
~~~

Nếu mirrored traffic vượt monitor port capacity hoặc switch buffer, các bản sao có thể bị bỏ **tại switch trước collector**. Host có thể báo `kernel dropped=0` dù file thiếu frames.

Cần kiểm tra:

- Cấu hình SPAN ingress-only, egress-only hay cả hai.
- Link speed và tổng mirrored PPS/Mbps.
- Switch mirror egress discards/counter nếu có.
- Có mirror nhiều ports dẫn tới duplicate frames không.
- TAP aggregator có buffer/drop statistics không.
- Có sampling, truncation, policy hoặc hardware offload không.

**Chỉ có một chiều trong capture không tự chứng minh reply bị firewall DROP**. Mirror có thể chỉ sao chép một hướng. Một TAP vật lý không bảo đảm tất cả bản sao được collector ghi nếu aggregator hoặc NIC quá tải.

### 14.1. Filter kernel không cứu SPAN đã mất packet

Thu hẹp BPF giúp kernel/userspace đỡ tải nhưng không tạo lại frames mà switch đã discard. Tăng libpcap `-B` cũng không thay đổi monitor port bandwidth. Chọn can thiệp theo nơi đã có evidence bottleneck.

## 15. TCP gaps và Wireshark expert warnings

Giả sử một pcap TCP chứa:

~~~text
TCP Seq 1000, Len 1000
TCP Seq 3000, Len 1000

Không thấy bytes Seq 2000..2999 trong file.
~~~

Điều này **chỉ chứng minh đoạn dữ liệu không được ghi lại tại điểm thu**. Các khả năng còn lại gồm: packet mất trên mạng trước điểm đó; packet đi qua nhưng bị NIC/kernel/collector bỏ lỡ; capture bắt giữa phiên; packet bị BPF filter loại; NAT/tunnel/đường đi khác; TCP packet tới lệch thứ tự hoặc offload ảnh hưởng hình dạng record.

Các nhãn **TCP Previous segment not captured**, **TCP ACKed unseen segment** hoặc **TCP retransmission** trong Wireshark được suy từ **những packet hiện có**. Chúng không trực tiếp xác nhận firewall/router đã làm mất packet.

### 15.1. TCP ACK là bằng chứng hỗ trợ, không phải camera on-wire

Nếu receiver ACK vùng bytes mà file pcap thiếu DATA tương ứng, capture loss hoặc đường đi khác đáng xem xét. Tuy nhiên ACK biểu diễn **byte sequence** của TCP; không chỉ ra packet vật lý cụ thể khi có retransmission, coalescing và offload. Phải ghép cùng connection, timestamp và direction.

### 15.2. UDP cần application sequence ID trong lab

UDP không có TCP sequence number. Ví dụ ứng dụng lab gửi message ID:

~~~text
Sender IDs:    101 102 103 104 105
Receiver IDs:  101 102 103 104 105
Capture IDs:   101 102     104 105
~~~

Receiver có đủ ID, pcap thiếu ID 103: **không có bằng chứng packet loss đến receiver**, mà có khả năng capture thiếu/lọc sai/đặt sai điểm. Không tạo UDP load test trên production để sinh mẫu nếu chưa được cấp quyền.

### 15.3. Mirror duplicate không phải TCP retransmission

SPAN nhiều nguồn có thể tạo **hai bản sao của một frame** trong pcap. Phân biệt bằng L2 direction, source mirror ports, IP/TCP sequence/flags, thời điểm và topology; không gọi mọi duplicate là retransmission thực.

## 16. Đối chiếu hai điểm capture mà không quy lỗi nhầm

~~~text
Client A --- Capture P1 --- Router R --- Capture P2 --- Server B
~~~

| P1 | P2 | Chất lượng thu | Kết luận đúng mức |
| --- | --- | --- | --- |
| Có SYN | Có SYN | Hai điểm đúng đường | Có bằng chứng SYN tại cả hai điểm |
| Có SYN | Không có SYN | P2 kernel dropped tăng | Chưa thể quy router R |
| Có SYN | Không có SYN | P2 kernel 0, SPAN chưa kiểm chứng | Có thể thiếu tại mirror/collector |
| Có SYN | Không có SYN | P2 và P1 đã kiểm chứng, R drop counter phù hợp | Có cơ sở mạnh nghi drop giữa hai điểm |
| Không có SYN | Có SYN | P1 NIC missed tăng | P1 không ghi đủ, chưa kết luận trước P1 |
| P2 có SYN-ACK | P1 thiếu SYN-ACK | Return path khác hoặc capture không đủ | Cần xem NAT, route và hai điểm đo chiều về |

Điều kiện để phép so có ý nghĩa:

1. Ghi **UTC và clock offset**, cửa sổ bắt đầu/kết thúc thật ở mỗi điểm.
2. Cùng giao thức/connection nhưng **5-tuple có thể đổi qua SNAT/DNAT**; dùng conntrack original/reply tuple.
3. Nếu qua proxy L7 terminate TCP, đó là **hai TCP connections khác nhau**, không ghép sequence bytes trực tiếp.
4. Bảo đảm BPF filter đúng với địa chỉ **trước và sau NAT**, đúng interface/zone/VRF/tunnel.
5. Xác minh **SPAN/NIC/kernel/disk capture health tại cả hai điểm**, không chỉ zero kernel drops.

Không có bằng chứng P2 thu đủ thì việc P2 thiếu một packet **không định vị được loss tại R**.

## 17. Quy trình chẩn đoán ít tác động

### Bước 1 — Khóa câu hỏi

Ghi triệu chứng gốc, TCP/UDP/ICMP, IP:port hai phía, thời gian UTC, NAT/VPN/proxy path và packet cụ thể cần tìm. Ví dụ “SYN-ACK có tới gateway ingress không?” thay vì “mạng có loss không?”.

### Bước 2 — Xác minh điểm thu

Xác nhận source SPAN/TAP hay endpoint NIC, ingress/egress, interface/namespace/VLAN/VRF và đường route. Không giả định `eth0` hay Wi-Fi adapter là đường thật của ứng dụng.

### Bước 3 — Lấy baseline counters

Đọc NIC/driver RX, switch mirror, softirq/CPU, PPS, disk free và ghi timestamp. Nếu backend không có counter, ghi **N/A**, không suy zero.

### Bước 4 — Thu ngắn, lọc vừa đủ

Chọn capture BPF hợp câu hỏi, snaplen đủ headers, giới hạn duration/`-c` và file path được cấp quyền. Tránh live verbose và lưu full payload khi không cần.

### Bước 5 — Đọc summary và file integrity

Ghi captured, received, dropped; kiểm tra process exit, writer errors, file end timestamp, caplen/origlen, ring overwritten, display filter và thời gian thực bao phủ incident.

### Bước 6 — Tách vị trí có thể bị drop

SPAN discard → điểm trước NIC; NIC RX missed → RX/driver; kernel dropped → capture buffer/userspace processing; writer I/O error → storage. Chúng có thể cùng tồn tại và **không được cộng máy móc**.

### Bước 7 — Đối chiếu nguồn độc lập

Nếu packet vẫn thiếu, dùng endpoint log/trace hoặc một capture khác có chất lượng đã kiểm chứng, theo đúng direction, NAT mapping và đồng hồ UTC. Với TCP, xem ACK/retrans; với UDP dùng application sequence IDs ở lab nếu phù hợp.

### Bước 8 — Chỉ đổi đúng tầng sau khi được phép

Nếu cần tăng ring/buffer, thay output mode, đổi mirror hoặc collector capacity, lưu baseline, owner, phê duyệt, canary, metrics, rollback. **Không đổi firewall/route chỉ vì một pcap thiếu gói**.

## 18. Mười một tình huống thực hành

### Tình huống A — In verbose làm kernel dropped tăng

Một capture 15 giây in `-vv` từng packet qua SSH báo 1.200 kernel drops; cùng filter/traffic tương tự ghi `-w` ra file chỉ báo 40. **Giả thuyết:** decode/stdout làm userspace chậm. Đo CPU, PPS, disk, repeat có kiểm soát; không báo 1.200 packets mất trên router.

### Tình huống B — Kernel zero, SPAN drop tăng

Switch mirror hai port 1 Gbps vào monitor port 1 Gbps; switch báo mirror discards tăng, kernel không báo drop. **Diễn giải:** gói có thể mất trước capture NIC. Tăng `tcpdump -B` không phục hồi bản sao switch đã loại.

### Tình huống C — NIC missed tăng, kernel zero

Collector NIC RX missed tăng khi có burst, libpcap dropped=0. **Diễn giải:** nghi mất ở NIC/driver trước capture socket; đọc queue/softirq/pps, không quy cho đường WAN.

### Tình huống D — BPF chỉ lưu SYN

BPF `tcp[tcpflags] & tcp-syn != 0`, file không có ACK thuần hoặc DATA. **Diễn giải:** filter cố ý loại chúng, không phải capture loss.

### Tình huống E — Display filter làm mất vẻ ngoài

Wireshark đang lọc `tcp.flags.syn == 1`, file gốc có 5.000 records. **Diễn giải:** tắt display filter mới biết dữ liệu thực; displayed count không bằng captured count.

### Tình huống F — Snaplen 96, origlen 1514

Wireshark không đủ bytes để giải mã TLS. **Diễn giải:** record hiện diện nhưng payload truncated, không kết luận network loss. Tăng snaplen chỉ khi có quyền và nhu cầu.

### Tình huống G — Giới hạn -c kết thúc trước sự cố

Capture `-c 300` dừng lúc T+2s, lỗi ở T+12s. **Diễn giải:** file không bao phủ lỗi; không thể dùng nó để xác nhận gói ở T+12s bị drop.

### Tình huống H — Host capture thấy buffer TCP 8 KiB trên MTU 1500

TSO/GSO/GRO đang dùng. **Diễn giải:** record host không nhất thiết bằng physical on-wire packet; cần kiểm tra offload và điểm đo.

### Tình huống I — Ring ghi đè file SYN đầu tiên

Dumpcap giữ ba file mới nhất; SYN nằm ở file đã bị overwrite, chỉ còn DATA. **Diễn giải:** dữ liệu thiếu do retention, không tự chứng minh kernel drops.

### Tình huống J — Disk full làm writer dừng

Disk đầy ở T+20s, file kết thúc; ứng dụng lỗi T+30s. **Diễn giải:** capture không còn hoạt động ở T+30s. Cần writer exit/logs và disk metrics, không quy gói thiếu cho firewall.

### Tình huống K — Backend nhận đủ, pcap thiếu TCP segment

File SPAN thiếu Seq 2000..2999, backend log và checksum ứng dụng xác nhận nhận đủ. **Diễn giải:** nghi capture thiếu/lọc sai/điểm thu khác; cần ghép đúng connection và mốc giờ, chưa có bằng chứng mạng mất dữ liệu tới backend.

## 19. Mẫu biên bản đánh giá capture quality

~~~text
Incident ID / người điều tra:
Thời gian UTC và cửa sổ ảnh hưởng:
Flow protocol/source/destination IP:port:
Capture host, OS/kernel, tool/version/backend:
Interface, network namespace/VRF/VLAN:
Nguồn endpoint NIC / SPAN / TAP / aggregator:
SPAN source/direction/capacity/counter:
Capture BPF filter nguyên văn:
Wireshark display filter (nếu có):
Snaplen và caplen/origlen packet quan trọng:
Capture duration, packet limit, actual start/end:
Output stdout/pcap/pcapng/ring, file retention:
Kernel buffer size, nếu biết:
Captured packets:
Received by filter:
Dropped by kernel:
Dropped by interface:
Counters N/A/not reported:
NIC RX errors/missed/no-buffer T0/T1:
Softirq/softnet T0/T1 nếu hỗ trợ:
CPU, PPS, Mbps, disk free/write rate:
Writer exit status, file integrity, I/O errors:
Pcapng Interface Statistics Block có/không:
Timestamps và clock offset giữa các điểm:
NAT mapping, proxy/tunnel và return path:
Đoạn TCP/UDP còn thiếu và nguồn đối chứng:
Quan sát E1/E2/E3, giả thuyết H1/H2:
Phép đo ít tác động tiếp theo và quyền:
Baseline/canary/rollback nếu đổi cấu hình capture:
Kết luận về capture quality:
Kết luận về network packet loss riêng:
~~~

### 19.1. Ví dụ kết luận

> Trong cửa sổ 02:10:00–02:10:15 UTC tại `eth1`, tcpdump ghi 12.450 packets captured và 760 packets dropped by kernel; NIC RX missed counter cũng tăng. Vì **mẫu capture tại eth1 không hoàn chỉnh**, không thấy một SYN-ACK trong file chưa đủ chứng minh router hoặc firewall đã DROP packet đó. Cần đối chiếu endpoint logs và một điểm đo khác có chất lượng xác minh trước khi sửa routing/firewall.

**Phân biệt hai câu trả lời:** phép đo có đủ tin cậy để suy luận không, và sự cố mạng đã được chứng minh ở đâu. Không gộp hai vấn đề thành một câu “mạng bị mất gói”.

## 20. Bài tập tự đánh giá có đáp án

### Bài 1 — Kernel drops có nghĩa router drops?

Tcpdump báo 500 dropped by kernel. Có được viết “router mất 500 packets” không?

**Đáp án:** không. Đây là số drops capture backend báo tại host, không phải router.

### Bài 2 — Zero kernel drops chứng minh capture đầy đủ?

Kernel báo zero nhưng switch SPAN mirror discards tăng.

**Đáp án:** không. Mirror có thể bỏ packets trước NIC, nên kernel không thể đếm.

### Bài 3 — Delta counter

Kernel dropped tăng từ 120 tới 240 trong 30 giây, không reset. Tốc độ trung bình?

**Đáp án:** tăng 120 packets, trung bình **4 packets/s** theo counter đó.

### Bài 4 — caplen khác origlen

Record có caplen 128, origlen 1514. Có mất packet không?

**Đáp án:** record còn, nhưng payload bị cắt; chưa có bằng chứng mất packet trên mạng.

### Bài 5 — Vì sao không thấy ICMP?

Capture BPF chỉ chọn TCP/443 nhưng người điều tra tìm ICMP PTB.

**Đáp án:** filter chủ đích loại ICMP; cần phép đo/log phù hợp hơn.

### Bài 6 — BPF và display filter

Wireshark chỉ hiện SYN vì display filter đang bật. File có thể còn ACK không?

**Đáp án:** có. Display filter ẩn record, khác capture filter loại từ lúc thu.

### Bài 7 — Giới hạn -c

Phiên capture dừng vì đủ 300 packets lúc T+2s; lỗi T+12s. Có thể kết luận mạng không gửi response T+12s không?

**Đáp án:** không. File đã dừng thu trước lỗi.

### Bài 8 — Có thể cộng RX missed và kernel dropped?

NIC missed tăng 360, kernel dropped tăng 200. Tổng loss duy nhất có chắc là 560?

**Đáp án:** không. Counters có thể chồng lấn hoặc phạm vi khác nhau.

### Bài 9 — Wireshark missing segment

Nhãn “Previous segment not captured” có chứng minh router DROP không?

**Đáp án:** không. Nó chỉ nói đoạn không có trong pcap, có thể do capture loss, filter, route, offload hoặc packet loss thật.

### Bài 10 — Offload

Pcap host thấy một TCP buffer 8 KiB, interface MTU 1500. Có chắc wire có packet 8 KiB không?

**Đáp án:** không. TSO/GSO/GRO có thể làm record host khác physical frame.

### Bài 11 — SPAN và buffer

Switch đã discard mirrored frames. Tăng libpcap `-B` có lấy lại packet không?

**Đáp án:** không. Buffer ở sau điểm mất gói.

### Bài 12 — Ring overwrite

Không còn file đầu chứa SYN, file cuối có DATA. Đây là kernel drop không?

**Đáp án:** không. Ring retention xóa file cũ; thiếu do lưu trữ theo policy.

### Bài 13 — Hai capture có độ tin cậy khác nhau

P1 thấy SYN, P2 không thấy nhưng P2 có dropped stats tăng. Kết luận hợp lý?

**Đáp án:** chưa định vị được router drop; P2 có thể đã bỏ packet. Cần telemetry/điểm đo độc lập.

### Bài 14 — Khi backend nhận đủ data

Backend xác nhận đủ message nhưng SPAN pcap thiếu TCP segment. Có được kết luận backend mất dữ liệu không?

**Đáp án:** không. Bằng chứng application bác bỏ kết luận đó trong cùng phiên; kiểm tra SPAN/capture/đồng bộ giờ.

### Bài 15 — Metadata không có

Tool không báo dropped by kernel. Có thể điền 0 cho đẹp báo cáo không?

**Đáp án:** không. Ghi **N/A/not reported** để không tạo bằng chứng giả.

## 21. Checklist trước khi quy lỗi packet loss cho mạng

- [ ] Đã ghi đúng flow, direction, TCP/UDP/ICMP, source/destination và UTC.
- [ ] Đã xác minh interface, namespace/VRF/VLAN và NAT/tunnel path.
- [ ] Đã biết đây là endpoint capture hay SPAN/TAP mirror.
- [ ] Đã kiểm tra SPAN source/direction, capacity, discards.
- [ ] Đã phân biệt capture filter với display filter.
- [ ] Đã ghi snaplen/caplen/origlen và không nhầm truncation với packet drop.
- [ ] Đã ghi thời điểm capture thực tế, `-c`, duration, rotation.
- [ ] Đã đọc captured/received/dropped và ghi N/A nếu backend không báo.
- [ ] Không áp phép `received-captured=dropped` như quy tắc chung.
- [ ] Đã ghi delta NIC/driver drops, CPU/softirq và pps nếu có.
- [ ] Đã xem disk I/O, writer exit và file overwritten.
- [ ] Đã biết pcapng ISB/drop metadata có thực hay không.
- [ ] Không xem Wireshark missing-segment warning như bằng chứng router drop ngay.
- [ ] Đã xét offload, SPAN duplicate frames và wrong interface.
- [ ] Đã kiểm tra chất lượng capture cả hai điểm trước khi so gói.
- [ ] Đã xét NAT/proxy/return path và đồng bộ đồng hồ.
- [ ] Không dùng file thiếu cửa sổ lỗi hoặc writer failure để suy sự kiện ngoài phạm vi.
- [ ] Không lưu/chia sẻ capture payload nhạy cảm trái quyền.
- [ ] Không chỉnh ring, NIC offload, sysctl, SPAN hoặc firewall theo phỏng đoán.
- [ ] Báo cáo tách rõ **capture incompleteness**, **network loss được chứng minh** và **điều chưa biết**.

**Kết luận bài học:** packet capture là **phép đo có phạm vi và có thể bị mất dữ liệu**, không phải bản sao hoàn hảo của mọi packet trên dây. Muốn phát hiện **gói bị bỏ tại chính công cụ thu thập**, phải xem SPAN/TAP, NIC/driver, kernel capture buffer, libpcap, filter, snaplen, userspace writer và storage. Các chỉ số như `packets dropped by kernel` hữu ích nhưng không bao phủ mọi tầng và không xác định packet cụ thể bị thiếu. Khi đánh giá capture quality trước, đối chiếu counters, timestamp và điểm thu độc lập, người điều tra mới có thể phân biệt lỗi mạng thực với phép đo thiếu, tránh thay đổi routing/firewall theo phỏng đoán.



