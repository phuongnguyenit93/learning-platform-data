# Chọn giới hạn độ dài gói, dung lượng và thời gian thu

Một dịch vụ HTTPS trong mạng doanh nghiệp thỉnh thoảng timeout. Kỹ thuật viên A chạy `tcpdump -s 0 -w all.pcap` trên interface tốc độ cao suốt nhiều giờ. Khi cần mở file, PCAP đã rất lớn, gần đầy volume log và chứa nhiều lưu lượng của hệ thống không liên quan. Kỹ thuật viên B muốn tránh điều đó nên chỉ thu `-c 100` packet. File dễ xem nhưng đã kết thúc **trước khi lỗi xuất hiện**. Không trường hợp nào cho bằng chứng đủ tốt để xác nhận tại sao một TCP SYN-ACK không về hoặc dữ liệu TLS bị dừng.

Bài thuộc chương **Bắt gói tin** của module `NETWORK_TROUBLESHOOTING`. Theo định hướng chẩn đoán lỗi mạng từ xác định triệu chứng, phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP, nội dung tập trung vào lựa chọn **độ dài packet được lưu (snaplen), dung lượng capture và thời gian thu**; kết hợp bộ lọc, điểm đo, kiểm tra packet loss của chính công cụ và log ứng dụng để khoanh vùng nguyên nhân thay vì chỉnh cấu hình theo phỏng đoán.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt độ dài packet gốc, captured length và snapshot length.
2. Chọn snaplen phù hợp khi cần TCP flags/MSS, DNS, ICMP PTB, TLS ClientHello hay dữ liệu ứng dụng.
3. Ước lượng dung lượng PCAP theo packet rate, thời lượng, snaplen và overhead record.
4. Dùng `tcpdump -s`, `-c`, `-w`, `-C`, `-W`, `-G`, `-B` và cơ chế dừng theo thời gian đúng mục đích.
5. Chọn BPF capture filter/interface để không thu nhầm hoặc loại mất gói quan trọng.
6. Đọc thống kê captured/received/dropped và nhận diện rủi ro truncation, ring overwrite, NIC offload.
7. Thiết kế capture cho sự cố gián đoạn, PMTU, TCP/TLS, DNS, NAT/proxy, QUIC và gRPC.
8. Kiểm chứng file sau thu, lưu trữ an toàn và báo cáo kết luận theo mức bằng chứng.

> **An toàn và phạm vi:** Chỉ bắt gói với sự cho phép của chủ hệ thống và theo chính sách bảo mật. PCAP có thể chứa IP nội bộ, truy vấn DNS, metadata TLS, cookie/token trên giao thức plaintext, payload và thông tin cá nhân. Các IP `203.0.113.50`, `198.51.100.20`, `10.20.4.18`, hostname `api.internal.example` cùng thư mục `/secure/captures` là ví dụ. Những lệnh trong bài dành cho môi trường vận hành hoặc lab được cấp phép; thư mục đích phải được owner chuẩn bị với quyền và dung lượng phù hợp. Không chạy lệnh capture trên production chỉ để thử ví dụ.

---

## 1. Bốn giới hạn khác nhau của một packet capture

Kế hoạch capture có bốn quyết định **độc lập**:

| Câu hỏi | Quyết định | Cách áp dụng |
|---|---|---|
| Thu **gói nào**? | Interface, source/destination, protocol, port, hướng | `-i`, BPF, `-Q` khi hỗ trợ |
| Thu **bao nhiêu byte/gói**? | Snaplen, trường header/payload cần giữ | `-s N` hoặc `-s 0` |
| Thu **bao nhiêu gói/byte**? | Số packet, quota, vòng xoay file | `-c N`, `-C MB -W N` |
| Thu **bao lâu**? | Cửa sổ, trigger, thời hạn dừng | `-G seconds`, GNU `timeout`, công cụ scheduler |

Không một tham số nào giải quyết mọi rủi ro. `-s 128` giảm dữ liệu trong mỗi packet nhưng không giới hạn số packet. `-c 1000` có thể hết ngay khi traffic bùng nổ. `-C 25 -W 4` giới hạn khối lượng giữ lại theo vòng nhưng **có thể ghi đè phần đầu sự cố**. `-G 60` chia file theo phút nhưng một phút nhiều packet vẫn có thể chiếm rất nhiều dung lượng.

**Nguyên tắc:** chỉ thu độ sâu cần để bác bỏ hoặc ủng hộ một giả thuyết, trong thời gian bao trùm sự kiện, tại điểm quan sát thật sự thấy được gói đó.

## 2. Chọn bằng chứng rồi mới chọn snaplen

Ví dụ mục tiêu “TCP handshake đến API hoàn tất nhưng TLS handshake timeout” đòi hỏi:

- SYN, SYN-ACK, ACK và retransmission có xuất hiện?
- ClientHello có được gửi; server có phản hồi trước khi timeout?
- Gói có đi đúng IP edge/proxy/VPN không?
- RST hoặc ICMP lỗi xuất hiện ở phía nào?
- Có cần đọc SNI/ALPN hay chỉ timestamp, TCP flags, length và số lần gửi lại?
- Có log TLS ở server/gateway đáng tin hơn packet payload mã hóa không?

Không cần thu tất cả HTTPS ciphertext nếu chỉ so TCP flags và retransmissions. Ngược lại, nếu cần DNS QNAME hoặc TLS ClientHello, 64 byte thường quá ít.

| Trường cần xem | Snaplen khởi đầu gợi ý | Giới hạn phải nhớ |
|---|---:|---|
| IPv4/TCP ports, flags, seq/ack | 96–128 | VLAN/TCP options/tunnel có thể tăng độ dài header |
| MSS, SACK, window scale trong SYN | 128–256 | Phải kiểm tra SYN/SYN-ACK có đủ option |
| NAT trước/sau SNAT | 128–256 | Quan sát đúng interface và mapping port |
| ICMPv4 Fragmentation Needed | 256–512 | Muốn thấy quoted packet/IP header và MTU |
| ICMPv6 Packet Too Big | 256–512 | Extension headers có thể dài hơn |
| DNS UDP thông thường | 512 | EDNS0 hoặc DNS/TCP reply lớn có thể bị cắt |
| TLS ClientHello SNI/ALPN | 512–2048 nếu được phép | Có thể kéo dài/đi nhiều segment; ECH che tên |
| QUIC/HTTP3 header, timing, packet size | 256–512 | Gói mã hóa/protected; logs/qlog bổ sung |
| HTTP plaintext body trong lab | Theo nhu cầu, có thể `-s 0` | Chỉ khi được cấp phép xử lý nội dung |
| HTTPS/gRPC payload qua TLS | Thường không cần full payload | TLS mã hóa, cần endpoint logs/traces |

**Bảng chỉ là điểm bắt đầu.** Chọn snaplen cuối dựa trên loại interface/link-layer, VLAN, IPv4/IPv6, tunnel, mức độ nhạy cảm và sample capture thực.

## 3. Snaplen là gì? Phân biệt packet length và captured length

`tcpdump -s 128` yêu cầu lưu tối đa 128 byte đầu packet tại capture point theo cấu trúc link-layer của interface. Nếu packet gốc được quan sát dài 1514 byte, phần còn lại không được lưu; mạng vẫn truyền packet đầy đủ theo cách của nó.

```text
Original packet length (origlen) : 1514 bytes
Snapshot length (snaplen)       : 128 bytes
Captured length (caplen)        : 128 bytes
Byte payload omitted from file  : 1386 bytes
```

Số 1386 byte là **bị cắt trong bản ghi PCAP**, không phải bytes bị mất trên mạng. Nếu packet gốc dài 74 byte, caplen có thể là 74 vì ngắn hơn snaplen.

### 3.1. Lệnh cơ bản cho TCP handshake

```bash
# Chỉ minh họa: nơi lưu đã tồn tại và chỉ người được phép đọc
sudo tcpdump -i eth0 -nn -s 128 -c 2000 \
  -w /secure/captures/tcp-handshake.pcap \
  'host 203.0.113.50 and tcp port 443'
```

Ý nghĩa:

- `-i eth0`: chọn interface, phải xác minh là điểm traffic đi qua.
- `-nn`: không phân giải tên IP/service port khi xuất kết quả, giảm lookup phụ.
- `-s 128`: độ sâu tối đa của từng record.
- `-c 2000`: dừng sau khi capture 2000 packet phù hợp filter, **không phải 2000 packets/s**.
- `-w ...`: lưu dữ liệu dạng binary PCAP.
- Biểu thức BPF: chỉ IP mục tiêu và TCP/443.

Lệnh không tự nói đã ghi bao nhiêu giây; nếu traffic cao có thể hoàn tất trước thời điểm lỗi.

### 3.2. Vì sao snaplen 64 dễ làm mất TCP options?

Header Ethernet cơ bản 14 byte, IPv4 tối thiểu 20 byte, TCP tối thiểu 20 byte, tổng khoảng 54 byte **trước TCP options**. SYN còn có thể chứa MSS, SACK permitted, window scale, timestamps; VLAN tags/IPv6 extension headers hoặc tunnel làm header dài thêm. Snaplen 64 dễ cắt options.

Khi Wireshark/tcpdump báo packet bị truncated hoặc hiện `[|tcp]`, kiểm tra caplen và offset của trường cần đọc. **Không suy rằng option không tồn tại trên gói gốc** vì PCAP không chứa phần đó.

### 3.3. Snaplen không làm packet truyền trên mạng nhỏ lại

Giảm từ `-s 512` xuống `-s 128` chỉ giảm dữ liệu lưu, không giảm MTU, TCP MSS, HTTP request body hoặc bitrate ứng dụng. Nếu cần xử lý Path MTU, hãy phân tích packet sizes/ICMP/PTB, không dùng snaplen như một cấu hình mạng.

### 3.4. `-s 0` và thu full packet

`-s 0` trên các bản tcpdump/libpcap phổ biến yêu cầu dùng snapshot length lớn để thu đầy đủ những packet mà capture backend có thể cung cấp; giá trị nội bộ/giới hạn thực tùy phiên bản và driver. **Không hứa tuyệt đối mọi byte on-wire**.

```bash
# Chỉ dùng lab được cấp phép: 500 packet có chiều sâu tối đa
sudo tcpdump -i eth0 -nn -s 0 -c 500 \
  -w /secure/captures/lab-full.pcap \
  'host 203.0.113.50 and tcp port 443'
```

Nhược điểm: file lớn hơn, I/O và packet-drop risk tăng; có thể lưu bí mật ở traffic plaintext; với TLS 1.3 vẫn không tự đọc HTTP body. Nên xem khả năng thay bằng log ứng dụng.

### 3.5. MTU, VLAN, tunnel và offload không bằng snaplen

Ethernet MTU 1500 thường là giới hạn IP packet (L3), không bao gồm mọi byte frame L2; VLAN/MPLS/tunnel tạo overhead, và NIC thường không đưa FCS vào PCAP. TSO/GSO/GRO có thể khiến host thấy packet dài hơn MTU on-wire. Chọn snaplen dựa trên **packet format tại điểm bắt**, không chỉ lấy MTU làm snaplen.

## 4. Bộ lọc BPF: hạn chế gói trước khi ghi file

**Capture filter** của tcpdump quyết định gói nào được lưu ngay tại lúc bắt. **Display filter** của Wireshark chỉ ẩn/hiện các gói đã lưu, không giảm dung lượng file gốc.

Một số mẫu cho người học trong mạng được cấp phép:

```bash
# Chỉ TCP/443 một máy
sudo tcpdump -i eth0 -nn -s 128 -c 1000 \
  -w /secure/captures/api.pcap \
  'host 203.0.113.50 and tcp port 443'

# DNS truyền thống UDP và TCP tới resolver được chỉ định
sudo tcpdump -i eth0 -nn -s 512 -c 1500 \
  -w /secure/captures/dns.pcap \
  'host 10.20.0.53 and (udp port 53 or tcp port 53)'

# SYN và SYN-ACK để xem TCP options; KHÔNG đủ xem phần còn lại flow
sudo tcpdump -i eth0 -nn -s 160 -c 500 \
  -w /secure/captures/syn.pcap \
  'host 203.0.113.50 and tcp port 443 and (tcp[tcpflags] & tcp-syn != 0)'
```

### 4.1. Bộ lọc quá hẹp làm mất bằng chứng đúng

Nếu nghi PMTU black hole, filter `host 203.0.113.50 and tcp port 443` chỉ thấy TCP, **không thấy ICMP Fragmentation Needed/Packet Too Big** do router khác gửi. Khi cần, thu ICMP có kiểm soát:

```bash
# ICMP trong phạm vi interface có thể bao gồm hosts khác; giới hạn rõ
sudo tcpdump -i eth0 -nn -s 256 -c 3000 \
  -w /secure/captures/tcp-icmp.pcap \
  '(host 203.0.113.50 and tcp port 443) or icmp or icmp6'
```

Bộ lọc ICMP này rộng, vì vậy phải đặt time/packet budget và chỉ đọc ICMP type/code, quoted original tuple liên quan flow. Đừng coi mọi ICMP xuất hiện là của incident.

### 4.2. Bắt sai host sau proxy hoặc NAT

```text
Client 10.20.4.18 -> Proxy 10.30.0.8:8080
Proxy 10.30.0.8 -> API 203.0.113.50:443
```

Ở client, TCP socket thường là client→proxy; lọc IP API origin có thể nhận 0 packet. Với SNAT, source trước/sau gateway khác nhau. Với VPN, outer interface có thể thấy UDP/ESP tới VPN gateway chứ không thấy inner TCP/443.

**Không khẳng định app không gửi gì từ file 0 packet** trước khi xác nhận interface, tuple, proxy và network namespace.

### 4.3. DNS không nhất thiết ở port 53

Ứng dụng có thể dùng DNS cache, DoH trên HTTPS/443, DoT trên TCP/853 hoặc DoQ trên UDP/853. Filter port 53 có thể rỗng dù phân giải DNS hoạt động. Phải xác định resolver path của **process thật**, không suy từ máy kỹ thuật viên.

## 5. Chọn interface và chiều

Bắt trên `-i eth0` khác `-i any`. Trên Linux, `any` có thể dùng cooked capture và nhìn một flow qua veth/bridge/tunnel nhiều lần, tạo ấn tượng “packet trùng”. Một vài nền tảng hỗ trợ `-Q in`/`-Q out`, nhưng không bảo đảm trên mọi device/backend.

```bash
# Nếu OS/backend hỗ trợ chọn hướng inbound
sudo tcpdump -i eth0 -Q in -nn -s 128 -c 500 \
  -w /secure/captures/inbound.pcap \
  'host 203.0.113.50 and tcp port 443'
```

Một nguyên tắc giảm thu thập không cần thiết là `-p` (không yêu cầu promiscuous mode), nhưng nó **không phải cơ chế bảo mật thay cho BPF/phân quyền**, vì interface vẫn có broadcast/multicast/traffic dành cho nó. Ghi đúng điểm bắt và hướng trước khi ghép capture hai phía.

## 6. Giới hạn số packet bằng `-c`

`-c N` dừng sau số packet được capture, không đo thời gian. Nếu sau lọc còn tốc độ \(R\) packet/s, để quan sát \(T\) giây cần xấp xỉ:

\[
N \approx R \times T
\]

Ví dụ 2.000 packet/s trong 180 giây tạo khoảng 360.000 packet. `-c 1000` có thể chỉ đủ 0,5 giây; nếu flow rất ít, 1000 packet có thể cần hàng giờ. Khi sự cố diễn ra theo thời gian, **đặt thêm time cap** chứ không coi `-c` là đồng hồ.

`-c` đặc biệt hữu ích cho test chủ động vài request hoặc để giới hạn tạm một sample file trước khi thiết kế capture dài. Nó không đảm bảo bắt được event tương lai.

## 7. Ước lượng dung lượng PCAP bằng số liệu

Đối với **classic PCAP**, file có global header khoảng 24 byte và mỗi packet record thông thường có header 16 byte cộng captured bytes. Gọi \(s\) là snaplen, \(L_i\) là độ dài packet thứ \(i\), ta có:

\[
S_{\mathrm{pcap}} \approx 24 + \sum_{i=1}^{N}\left(16 + \min(L_i,s)\right)
\]

Nếu biết tốc độ sau filter là \(R\) packet/s, thời gian \(T\) giây và phần lớn packet dài ít nhất \(s\):

\[
S \approx R \times T \times (s+16) + 24
\]

Ví dụ:

```text
R             = 2000 packets/second
T             = 300 seconds
snaplen       = 128 bytes
record header = 16 bytes
Estimated     = 2000 * 300 * (128 + 16)
              = 86,400,000 bytes
              = 86.4 MB (decimal)
              ≈ 82.4 MiB
```

Các con số là **ước lượng**, không bao gồm biến thiên packet rate, file metadata khác, disk block overhead hoặc pcapng blocks. Packet ngắn hơn snaplen làm thực tế thấp hơn; burst 10x làm tốc độ ghi có thể tăng tương ứng.

### 7.1. So cùng lưu lượng và thời gian

Giả sử 2.000 pps × 300 giây = 600.000 records và phần lớn packets dài đủ:

| Snaplen | Bytes/record gồm 16-byte header | Tổng xấp xỉ |
|---|---:|---:|
| 64 | 80 | 48 MB |
| 96 | 112 | 67,2 MB |
| 128 | 144 | 86,4 MB |
| 256 | 272 | 163,2 MB |
| 512 | 528 | 316,8 MB |
| 1024 | 1040 | 624 MB |
| 1500 | 1516 | 909,6 MB |

Đừng dùng bảng như một cam kết. Cần đo **R sau BPF** thực tế, tính peak, headroom và khả năng viết của disk.

### 7.2. Kiểm tra nguồn lưu và quota

```bash
# Lệnh chỉ đọc trên Linux, nếu thư mục đã được tạo bởi owner
df -h /secure/captures
df -i /secure/captures
```

Quan tâm volume thực và inode; không để pcap làm đầy disk chứa database/WAL/system logs. Ghi ngân sách lưu, người chịu trách nhiệm dừng và retention policy trước khi thu.

## 8. Giới hạn dung lượng bằng `-C` và `-W`

`-C size` xoay file khi gần ngưỡng size theo **triệu byte (decimal MB)** trong các bản tcpdump phổ biến. `-W count` khi dùng cùng `-C` giới hạn số file trong vòng ghi đè.

```bash
# Ring khoảng 4 x 25 MB = 100 MB, nhưng KHÔNG tự dừng theo giờ
sudo tcpdump -i eth0 -nn -s 128 -B 4096 \
  -C 25 -W 4 \
  -w /secure/captures/edge-ring.pcap \
  'host 203.0.113.50 and tcp port 443'
```

Lưu ý:

- Mỗi file có thể hơi vượt size khi ghi packet ở ranh giới rotation.
- Dung lượng giữ lại khoảng 100 MB **cộng overhead/sai số**, không phải byte-exact hard quota.
- File cũ có thể **bị overwrite**, nên phần đầu handshake hay lúc lỗi có thể biến mất.
- Tiến trình vẫn chạy cho tới khi bị dừng theo điều kiện khác.
- Nếu dùng `-C` và `-W`, hãy kiểm tra cách đặt tên file/đếm file của đúng bản tcpdump.

### 8.1. Retention của ring thay đổi theo pps

Giả sử ring 100.000.000 byte, snaplen 128 và trung bình 2.000 pps:

\[
T \approx \frac{100{,}000{,}000}{2{,}000\times144} \approx 347\ \text{giây}
\]

Khoảng 5,8 phút. Nhưng khi burst lên 20.000 pps, retention giảm còn khoảng **35 giây**. Vì vậy **ring 100 MB không có nghĩa giữ cố định 5 phút**.

Nếu event dài 10 giây nhưng alert đến chậm 1 phút, một ring chỉ giữ 35 giây sẽ không còn phần cần điều tra. Phải tính theo **peak pps**, giảm filter/snaplen hoặc thay cơ chế giữ chứng cứ.

## 9. Xoay theo thời gian bằng `-G`

`-G seconds` yêu cầu xoay file theo thời gian; filename nên có định dạng timestamp tương thích `strftime`:

```bash
# Chỉ ví dụ cho tcpdump hỗ trợ time rotation
sudo tcpdump -i eth0 -nn -s 128 \
  -G 60 -W 5 \
  -w '/secure/captures/api-%Y%m%d-%H%M%S.pcap' \
  'host 203.0.113.50 and tcp port 443'
```

Quan trọng:

- `-G 60` chia file theo khoảng 60 giây; **không giới hạn byte mỗi file**.
- Với nhiều bản tcpdump, `-W 5` dùng cùng `-G` giới hạn số file rotations rồi **thoát**, khác vòng ghi đè của `-C -W`.
- Cách kết hợp `-G`, `-C` và `-W` có hạn chế/khác nhau theo phiên bản; cần kiểm tra man/help đúng hệ thống.
- Không có timestamp duy nhất trong filename có thể gây ghi đè.
- Timezone của process và đồng hồ host phải được ghi để ghép incident.
- Không khẳng định tự động có đủ đúng 300 giây dữ liệu khi chỉ thấy `-G 60 -W 5`.

Time rotation hữu ích để chia log theo phút, nhưng cần budget/quota riêng nếu traffic tăng.

## 10. Giới hạn thời gian bằng công cụ hệ điều hành

Trên Linux có GNU coreutils `timeout`, có thể đặt giới hạn 180 giây:

```bash
# Gửi SIGINT để tcpdump có cơ hội flush/đóng PCAP
sudo timeout --signal=INT --kill-after=5s 180s \
  tcpdump -i eth0 -nn -s 128 -B 4096 \
  -w /secure/captures/incident-3min.pcap \
  'host 203.0.113.50 and tcp port 443'
```

- GNU `timeout` không có mặt/đúng syntax trên mọi macOS/BSD/Windows.
- Exit status 124 của timeout **có thể chỉ là do hết thời lượng**, không chứng minh file lỗi; phải đọc file và log.
- `--kill-after` là fallback, không nên khiến capture bị dừng cưỡng bức thường xuyên.
- Nếu `-c` cũng được đặt, lệnh có thể kết thúc do **đạt số packet sớm** hoặc hết thời gian.
- Nếu cần chứng cứ cả cửa sổ dài, tránh capcount quá thấp.

Có thể kết hợp time cap và ring:

```bash
# Khoảng 5 phút tối đa và ring ~100 MB; có thể mất dữ liệu cũ khi đầy
sudo timeout --signal=INT --kill-after=5s 300s \
  tcpdump -i eth0 -nn -s 128 -B 4096 \
  -C 25 -W 4 \
  -w /secure/captures/incident-ring.pcap \
  'host 203.0.113.50 and tcp port 443'
```

Time cap giới hạn thời gian tiến trình, ring giới hạn khối lượng **giữ lại**. **Không bảo đảm file chứa toàn bộ 5 phút** nếu ring quay vòng trước khi dừng.

## 11. Capture buffer (`-B`) và gói bị bỏ khi thu

`-B buffer_size` điều chỉnh capture buffer trong kernel theo đơn vị thường là **KiB** với tcpdump phổ biến; hệ điều hành/driver có thể đặt trần khác. Ví dụ:

```bash
sudo tcpdump -i eth0 -nn -B 4096 -s 128 -c 10000 \
  -w /secure/captures/burst.pcap \
  'host 203.0.113.50 and tcp port 443'
```

Một buffer 4 MiB có thể hấp thụ **burst ngắn** tốt hơn buffer rất nhỏ, nhưng:

- Không sửa được tốc độ ghi disk chậm kéo dài.
- Không ngăn packets bị drop tại NIC/switch/SPAN trước capture.
- Có thể bị kernel từ chối hoặc điều chỉnh vì trần bộ nhớ.
- Tăng buffer dùng RAM và phải cân nhắc cùng workload sản xuất.
- Không thay thế BPF hẹp, snaplen vừa đủ và giới hạn thời lượng.

Nếu tập trung vào một flow nhỏ, giảm lượng traffic phải copy/ghi bằng BPF thường hiệu quả hơn việc tăng buffer cho toàn mạng.

### 11.1. Đọc thống kê của tcpdump khi dừng

Một kết thúc ví dụ:

```text
8000 packets captured
8100 packets received by filter
0 packets dropped by kernel
```

Các trường này **có semantics khác nhau tùy OS/libpcap/backend**. “Received by filter” không đơn giản là số packet đã tới dây vật lý; “dropped by kernel = 0” không bao gồm mọi gói bị mất tại NIC, switch mirror, route hoặc quá trình capture chưa bắt đầu.

**File 0 packet, dropped 0** cũng không chứng minh “client không gửi dữ liệu”: có thể sai BPF/interface/namespace, hoặc traffic đi qua proxy.

### 11.2. Quan sát counters trước/sau, không nhìn tổng cộng

Trong cửa sổ có quyền:

```bash
# Kiểm tra read-only interface/driver/kernel counters
ip -s link show dev eth0
sudo ethtool -S eth0
nstat -az
```

Nhiều counters cộng dồn từ khi máy khởi động. Phải lấy snapshot trước/sau cùng thời gian và tính delta. Dù RX drops tăng, cần ghép flow và thời điểm; không tự quy một TCP retransmission là do PMTU hoặc do tool capture.

### 11.3. Capture timestamp khác thời điểm packet đến ứng dụng

Packet timestamp được gắn bởi capture stack/driver/adapter theo khả năng. Packet có thể được giao vào ứng dụng muộn hơn vì scheduler, socket buffers hoặc proxy. Nếu so captures hai host, đồng hồ không đồng bộ làm thứ tự sự kiện sai. Ghi timezone và clock offset trước khi kết luận packet “đến trễ” hoặc “mất”.

## 12. Đọc lại PCAP để xác nhận file có giá trị

Khi dừng, đừng kết luận từ việc command exit code 0 hoặc thấy file có kích thước > 0. Cần kiểm tra:

1. File mở và parse được không?
2. Packet count thực, first/last packet timestamp và duration có bao phủ incident?
3. Link-layer type, snaplen và caplen/origlen có đủ trường quan trọng?
4. Có packet loss/drops tại công cụ/host không?
5. Filter có bắt được đúng flow hoặc ICMP error cần xem không?
6. Ring có overwrite những packet đầu connection không?
7. Có đủ evidence từ endpoint logs để nối packet với request nghiệp vụ không?
8. File được bảo vệ/ghi hash đúng quy trình chưa?

Những lệnh chỉ đọc dành cho người học đã có quyền truy cập file:

```bash
# Mở nội dung PCAP và in packet headers
tcpdump -nn -r /secure/captures/tcp-handshake.pcap

# Lọc offline theo một flow; không thể khôi phục bytes snaplen đã cắt
tcpdump -nn -r /secure/captures/tcp-handshake.pcap \
  'host 203.0.113.50 and tcp port 443'

# Nếu bộ Wireshark CLI đã cài
capinfos /secure/captures/tcp-handshake.pcap

# Tạo digest kiểm chứng phiên bản file khi bàn giao
sha256sum /secure/captures/tcp-handshake.pcap
```

`capinfos` thường có các trường về encapsulation, thời điểm bắt đầu/kết thúc, số packet, dung lượng và format, tùy phiên bản. PCAP classic và PCAPNG **không có cùng record overhead**; nếu file là pcapng, không dùng công thức 16 byte/record một cách máy móc.

**Hash PCAP** chứng minh file tương ứng với digest tại thời điểm tính, nhưng không chứng minh mọi packet trên mạng đã được capture hoặc nguồn capture không bị thay đổi trước đó.

### 12.1. Display filter và capture filter khác cú pháp

BPF cho tcpdump:

```text
host 203.0.113.50 and tcp port 443
```

Wireshark display filter:

```text
ip.addr == 203.0.113.50 && tcp.port == 443
```

Display filter chỉ ẩn gói không khớp **trong file đã có**, không giảm dung lượng đã lưu. Đừng copy nguyên cú pháp Wireshark vào tcpdump rồi coi lỗi BPF là “không có traffic”.

### 12.2. Một PCAP bị cắt vẫn có thể hữu ích

Nếu snaplen 128 chỉ giữ IP/TCP headers, bạn vẫn có thể xác định TCP SYN/SYN-ACK, seq/ack, RST, retransmissions, tuple, thời điểm và kích thước gốc theo metadata. Nhưng không thể đọc DNS payload dài, TLS extensions nằm sau offset 128 hoặc application bytes đã bị cắt.

Báo cáo phải ghi **phần nào quan sát được** và không suy rằng thiếu nội dung trong PCAP đồng nghĩa nội dung đó không được gửi.

## 13. Chọn cửa sổ cho sự cố thoáng qua

Giả sử lỗi chỉ kéo dài 8 giây và xuất hiện không đều mỗi 20–30 phút. Bấm bắt sau khi người dùng báo có thể **đến trễ**; bật capture toàn mạng 30 phút lại nguy hiểm.

Lựa chọn an toàn hơn:

- Xác định đúng client/API/proxy và dùng BPF rất hẹp.
- Chọn snaplen 128–256 cho TCP metadata nếu đủ.
- Dự toán ring theo **pps cao điểm**, không chỉ traffic bình quân.
- Có người giám sát alert time và **dừng/đóng băng ring** khi có lỗi.
- Dùng request ID, proxy logs hoặc ứng dụng theo dõi dài hơn để liên kết.
- Nếu không thể dừng nhanh, cần capture system có trigger/retention được owner cho phép; không dùng indefinite full capture.

### 13.1. Tính cửa sổ còn giữ của ring

Với ring khoảng 100 MB, snaplen 128, pps 2.000:

```text
Bytes/s ≈ 2000 * (128 + 16) = 288000
Retention ≈ 100000000 / 288000 = 347 s ≈ 5.8 phút
```

Trong retry storm 28.000 pps:

```text
Bytes/s ≈ 28000 * 144 = 4032000
Retention ≈ 100000000 / 4032000 = 24.8 giây
```

Nếu người trực điều tra mất 90 giây để mở incident sau alert, phần trước lỗi có thể đã biến mất. Vì vậy trước khi nói “không thấy SYN”, phải xem **packet đầu tiên còn được giữ**.

### 13.2. Long-lived connection còn khó hơn

Một connection HTTP/2/gRPC có thể được mở lúc 09:00 nhưng stream lỗi lúc 09:10. Capture từ 09:09:45 đến 09:10:15 đủ phân tích retransmits gần lỗi, **không chứa SYN/MSS/TLS ALPN từ đầu connection**. Muốn kiểm tra handshake, cần endpoint logs hoặc capture một fresh connection được phép; không suy “không có SYN trong PCAP” là connection không bắt tay.

## 14. Hai điểm bắt thường giá trị hơn một file rất sâu

Khi nghi packet mất tại NAT/VPN/gateway, chọn **hai phía ranh giới**, cùng thời gian và tuple được ánh xạ.

Ví dụ SNAT:

```text
Client:      10.20.4.18:51514 -> 203.0.113.50:443
Gateway LAN: 10.20.4.18:51514 -> 203.0.113.50:443
    SNAT
Gateway WAN: 198.51.100.20:45001 -> 203.0.113.50:443
```

Hai capture 128 byte theo cùng flow, với route/NAT logs, thường giúp xác định packet **đến LAN nhưng không ra WAN** hoặc reply đến WAN nhưng không tới LAN. Một capture full-payload ở client không thể cho bằng chứng mạnh tương đương về điểm giữa đường.

Khi ghép:

- Đồng bộ đồng hồ/ghi timezone và offset.
- Ghi interface/link type/encapsulation.
- Ghép source port trước-sau NAT và destination/protocol.
- Dùng TCP sequence/flags/length và thời gian để nối packet.
- Tính đến TSO/GSO/GRO, VLAN, MPLS, VPN, SPAN duplication.
- Xác minh capture drop của từng điểm.

Không mặc định bytes của hai packet **phải giống hệt** sau NAT, vì IP/port/checksum thay đổi. Không suy “một chiều không thấy” nếu BPF ở chiều đó lọc theo source private đã được SNAT.

## 15. Chọn snaplen khi điều tra MTU/PMTU

Triệu chứng: request nhỏ/PING nhỏ thành công nhưng upload lớn timeout. Cần quan sát:

- TCP SYN/SYN-ACK và các MSS options.
- TCP data retransmission khi truyền body lớn.
- ICMPv4 Fragmentation Needed (Type 3 Code 4) hoặc ICMPv6 Packet Too Big (Type 2).
- Độ dài packet gốc/caplen, tunnel inner/outer packetization.
- Có cùng packet ở trước/sau gateway hay không.

Snaplen **256–512** thường là điểm bắt đầu hợp lý để chứa IP/TCP options và ICMP quoted header, nhưng tunnel sâu/IPv6 extension có thể cần nhiều hơn; tăng khi thực sự thấy truncated field.

```bash
# Chỉ ví dụ 120 giây, 6000 gói, trong phạm vi được phê duyệt
sudo timeout --signal=INT 120s \
  tcpdump -i eth0 -nn -s 512 -c 6000 \
  -w /secure/captures/pmtu.pcap \
  '(host 203.0.113.50 and tcp port 443) or icmp or icmp6'
```

Nếu đạt 6000 packets trước hai phút, capture kết thúc sớm. ICMP chung cũng có thể chứa flow khác. Không tìm thấy PTB **chưa chứng minh firewall chặn PTB**; phải xem sender/routers/counters và điều kiện phát PTB.

### 15.1. Packet size trong host capture có thể đánh lừa

TSO/GSO/GRO/LRO có thể làm host thấy skb với length lớn hơn MTU on-wire. Nếu pcap thấy “TCP packet 64 KiB” trên interface MTU 1500, có thể chỉ là offload. Cần capture vật lý độc lập hoặc counters/telemetry phù hợp trước khi khẳng định dây truyền packet quá lớn.

## 16. Chọn snaplen cho DNS, TLS và HTTP/2

### 16.1. DNS: cần QNAME thì 128 có thể không đủ

Mẫu dùng 512 byte để thấy DNS header, QNAME và câu trả lời thông thường:

```bash
sudo timeout --signal=INT 120s \
  tcpdump -i eth0 -nn -s 512 -c 2500 \
  -w /secure/captures/dns.pcap \
  'host 10.20.0.53 and (udp port 53 or tcp port 53)'
```

Một DNS message dài, EDNS0 hoặc response theo TCP có thể cần sâu hơn và reassembly. QNAME có thể là thông tin nhạy cảm; lưu có kiểm soát. DoH/DoT/DoQ không nhất thiết đi port 53; app có thể đã cache và không phát DNS query ở cửa sổ đó.

### 16.2. TLS 1.3: full payload không tự cho HTTP header

Phần lớn TLS 1.3 handshake sau ServerHello và HTTP application data đều mã hóa. Dùng `-s 0` không thể tự đọc gRPC method, HTTP path, Authorization hay certificate bên trong nếu thiếu keys/phương pháp đặc biệt. Thường nên kết hợp:

- TCP packet metadata: RTT, seq/ack, retransmissions, reset.
- Client/server TLS logs: ALPN, SNI khi được biết, verification/alerts.
- Gateway/application logs: HTTP status, request ID, route.
- gRPC logs: method, grpc-status, deadline, upstream.

Không bật TLS key logging hoặc capture payload production hàng loạt chỉ để “nhìn HTTP” nếu chưa có quy trình bảo mật phê duyệt.

### 16.3. TLS ClientHello đôi khi cần nhiều hơn 512 byte

SNI/ALPN nằm trong ClientHello extension, có thể sâu hơn snaplen hoặc trải nhiều TCP segments. Một số trường có thể bị ẩn do ECH hoặc cơ chế mã hóa. Nếu cần kiểm tra SNI, ưu tiên log của TLS endpoint, rồi chỉ tăng snaplen khi dữ liệu đó thực sự nhìn được và được phép thu.

## 17. Chọn giới hạn cho QUIC/HTTP3

QUIC dùng UDP/443 và có Connection ID, các packets được mã hóa/protected. Filter `tcp port 443` không thấy QUIC.

```bash
# Test QUIC được cấp phép, 150 giây/5000 packets
sudo timeout --signal=INT 150s \
  tcpdump -i eth0 -nn -s 256 -c 5000 \
  -w /secure/captures/quic-udp.pcap \
  'host 203.0.113.50 and udp port 443'
```

Bản ghi 256 byte có thể đủ cho tuple, packet original length, một số QUIC header metadata nhưng **không đủ** để hiểu đầy đủ Initial frames hoặc encrypted stream. Nếu phải xem QUIC Initial, Retry, packet number, PTO, path validation và PMTU, cân nhắc tăng snaplen có giới hạn trong lab và dùng QUIC endpoint logs/qlog.

Đặc biệt nếu lỗi xảy ra **sau 60 giây idle**:

1. Capture cần bắt từ đầu connection nếu muốn Initial/CID đầu.
2. Phải kéo dài qua thời gian idle và lần gửi sau idle.
3. UDP NAT mapping có thể expire/rebind và source port thay.
4. Filter khóa source port cũ có thể bỏ lỡ packet sau rebinding.
5. Time cap 30 giây là không phù hợp dù file nhỏ và không bị drop.

## 18. Chọn interface trong proxy, VPN và Kubernetes

| Môi trường | Sai lầm | Chọn đúng điểm đo |
|---|---|---|
| HTTP forward proxy | Client lọc origin IP, không có packet | Bắt client→proxy ở client, proxy→origin tại proxy |
| HTTPS proxy | Mong thấy CONNECT plaintext từ capture TLS chặng client→proxy | Proxy logs hoặc diagnostics TLS được phép |
| VPN | Lọc inner TCP/443 ở outer UDP/ESP interface | Bắt inner interface nếu cần TCP, outer nếu cần tunnel overhead |
| NAT gateway | Lọc source private trên WAN sau SNAT | Dùng public tuple/counter sau NAT |
| Kubernetes pod | Bắt node NIC rồi coi đại diện pod veth | Xác định namespace, CNI, sidecar egress |
| Service mesh | Ghép socket application và upstream của sidecar như một TCP flow | Ghi hai kết nối/session và request ID |
| NIC offload | Coi giant skb là on-wire jumbo packet | Đối chiếu capture độc lập/driver metrics |

Không tự triển khai privileged container, SPAN mirror hoặc packet capture toàn cluster để tìm một luồng nếu chưa có quyền và scope.

## 19. Hồ sơ thiết kế capture theo loại sự cố

| Sự cố | Snaplen khởi đầu | BPF/điểm đo | Giới hạn thời gian/dung lượng |
|---|---:|---|---|
| TCP connection refused | 128 | Một IP:port ở client/server | 30–60 giây, `-c` nhỏ |
| TCP timeout ngẫu nhiên | 128–256 | Hai phía gateway | Ring/timer đủ trước và sau alert |
| DNS timeout | 512 | Resolver UDP/TCP 53 thực | 1–3 phút, packet cap |
| MTU/PTB | 256–512 | TCP flow + ICMP, inner/outer tunnel | 2–5 phút, file cap |
| TLS handshake timeout | 128–512 | SYN/data/alert tại client, TLS logs | Capture fresh connection, không full payload mặc định |
| HTTP 502/gRPC unavailable | 128–256 | Client→proxy và proxy→backend | Request ID + time cap |
| QUIC after idle | 256–512 | UDP/443 + QUIC logs | Trước connection, qua idle, sau lỗi |
| Bùng nổ 100k pps | 96–128 | Flow/BPF rất hẹp | Quota/ring + drop monitoring |
| Plaintext protocol lab | Có thể `-s 0` | Một test host với dữ liệu giả | Rất ít packet, thời lượng ngắn |

Bảng không bắt buộc triển khai một profile cho mọi production; lựa chọn phải xuất phát từ **ngưỡng rủi ro và yêu cầu chứng minh**.

## 20. Quy trình mười bước trước và sau capture

### Bước 1 — Xác định giả thuyết

Không bắt “cho chắc”. Ghi: “SYN đi từ client, nhưng SYN-ACK không quay về giữa 10:00–10:05” hoặc “HTTP body lớn stall vì PMTU/ICMP”. Các giả thuyết cần những loại packet khác nhau.

### Bước 2 — Xác định nguồn, đích và ranh giới

Ghi host/namespace, IP:port, protocol, route, VPN/proxy/NAT và interface. Chọn điểm capture thực sự thấy luồng.

### Bước 3 — Chọn BPF không bỏ bằng chứng cạnh tranh

Ngoài TCP, có cần ICMP/PTB, DNS, UDP hoặc một chặng proxy? Filter quá hẹp có thể tạo “không thấy lỗi” giả.

### Bước 4 — Chọn snaplen tối thiểu đủ

Bắt sample nhỏ 128/256, xác minh TCP options/ICMP quote còn đủ. Chỉ tăng 512/1024/0 khi có nhu cầu cụ thể và quyền.

### Bước 5 — Dự toán theo pps, duration và peak

Tính \(R \times T \times (s+16)\), tính thêm reserve và so quota. Nếu không biết R, lấy metrics hiện có hoặc một lượt sample rất ngắn có giám sát.

### Bước 6 — Chọn cơ chế dừng và preservation

Dùng packet cap cho test chủ động, time cap cho incident window, ring cho lỗi hiếm, time rotation cho chia file theo phút. **Không để ring tiếp tục overwrite sau khi lỗi đã được xác nhận.**

### Bước 7 — Chuẩn bị quyền lưu và người giám sát

Nơi lưu chỉ người có thẩm quyền đọc, retention/cleanup, CPU/disk monitoring, owner dừng và chuyển dữ liệu. Không capture plaintext bí mật nếu không cần.

### Bước 8 — Thu và ghi thông tin thời gian

Ghi command đã làm sạch, tcpdump version/backend, start/end, source interface, test request ID và các thay đổi hạ tầng xảy ra trong cửa sổ đó.

### Bước 9 — Verify PCAP trước khi phân tích

Đọc file, metadata, first/last timestamp, packet count, caplen, linktype, drops, overwrite, checksum. Một PCAP không đầy đủ không nên làm chứng cứ duy nhất cho kết luận phủ định.

### Bước 10 — Kết luận, bàn giao và dọn dẹp

Tách điều quan sát được với điều chưa thể thấy, đối chiếu endpoint logs/counters. Chia sẻ qua nơi được phép, quản lý retention và không để capture process hoặc file tạm tồn tại sau incident.

## 21. Mẫu phiếu phê duyệt và thiết kế trước khi thu

```text
Incident: INC-2026-1208-017
Goal: Determine whether TCP SYN-ACK reaches VPN client during timeout
Source: client-17, 10.20.4.18
Target: api.internal.example -> 203.0.113.50:443
Interface: client eth0; gateway LAN/WAN if authorized
Traffic path: direct via egress NAT, no forward proxy confirmed
Capture filter: host 203.0.113.50 and tcp port 443
Snaplen: 128; validate sample contains TCP options/flags
Estimated filtered packet rate: 2,000 pps (from monitoring)
Window: 10:00-10:05 local time, timezone +07:00
Size estimate: ~86.4 MB classic PCAP over 300 s
Budget: restricted capture volume, headroom for peak
Rotation: time cap 300 s; optional ring with overwrite caveat
Monitor: CPU, disk, capture dropped counters
Sensitive data: restrict PCAP; no TLS secrets or credentials
Owner: network on-call + security scope approval
Evidence: pcap metadata, tuple/timestamps, app request ID, SHA256
Limitation: TLS payload not readable; capture may start mid-connection
```

Các số và địa chỉ đều là giả định. Ngưỡng/retention thực phải theo chính sách của hệ thống.

## 22. Mẫu kết luận sau khi đọc PCAP

```text
Incident: TCP SYN-ACK intermittently missing at client
Capture duration: 2026-12-08T10:04:18+07:00 -> 10:05:02+07:00
Configured: -s 128, ring -C 25 -W 4, BPF TCP/443 to API
Actual scope: ring overwrote early packets; not full 5-minute history
Captured packets: 14280 (illustrative)
Drop statistics: kernel=0; upstream NIC/SPAN drops unknown
Observed:
  SYN retransmissions at client at 10:04:30, :31, :33
  No matching SYN-ACK in current client pcap
Independent gateway evidence:
  WAN saw SYN-ACK for mapped flow; LAN capture did not see reply
Assessment:
  Reply appears lost between WAN and LAN observations, subject to
  clock, NAT tuple and capture reliability checks
Not proved:
  Which specific firewall rule or component dropped the packet
Next:
  Review gateway reply path/conntrack, correlate counters/logs
Privacy:
  Restricted PCAP, authorized retention and deletion plan
```

**Không** biến “client pcap không chứa SYN-ACK” thành “server không gửi SYN-ACK”. Đó là khẳng định mạnh hơn dữ liệu cho phép, đặc biệt khi capture bị cắt thời gian hoặc drop.

## 23. Ca thực hành A — `-c 100` khiến capture dừng trước lỗi

Một ứng dụng đạt 8.000 packet/s trên flow đến API. Lỗi xuất hiện sau 40 giây nhưng operator dùng:

```bash
tcpdump -i eth0 -nn -s 128 -c 100 \
  -w /secure/captures/too-short.pcap \
  'host 203.0.113.50 and tcp port 443'
```

Lệnh kết thúc trước cả giây đầu. Pcap không có retransmission hay alert, nhưng điều đó **không bác bỏ** lỗi 40 giây sau. Nguyên nhân thất bại của phép thử là **giới hạn packet không tương ứng với cửa sổ sự kiện**.

**Cách sửa phép thử:** đo pps sau BPF, dùng time cap bao phủ 40 giây trước/sau, đặt packet cap đủ cao hoặc ring có retention tính theo peak. Không nới scope toàn mạng chỉ vì file quá ngắn.

## 24. Ca thực hành B — snaplen 64 cắt mất TCP MSS

Một mạng VPN gặp lỗi upload lớn, kỹ thuật viên cần đối chiếu SYN/SYN-ACK MSS. Pcap `-s 64` ghi được IP và TCP flags nhưng có thông báo truncated ở TCP options. Người xem nói “không có MSS”.

**Phân tích:** Ethernet/VLAN/IP/TCP options có thể vượt 64 byte. Sự vắng MSS trong bản ghi bị cắt **không chứng minh MSS vắng trên dây**.

**Hướng xử lý:** thu lại fresh SYN/SYN-ACK với snaplen 128–256, filter chỉ đúng flow, xem caplen/origlen và TCP data offset. Nếu flow đã chạy lâu, chờ kết nối mới được phép thay vì suy option từ packet giữa phiên.

## 25. Ca thực hành C — ring 100 MB chỉ giữ 25 giây trong retry storm

Bình thường còn 2.000 pps, lỗi làm traffic tăng lên 28.000 pps. Snaplen 128, xấp xỉ 144 byte/record.

```text
Peak disk rate ≈ 28,000 × 144 = 4,032,000 bytes/s
100 MB ring retention ≈ 100,000,000 / 4,032,000 = 24.8 s
```

Operator bấm dừng 90 giây sau alert; ring đã ghi đè những SYN đầu tiên. Không thấy handshake là **hậu quả retention**, không phải chứng cứ session “không bắt tay”.

**Hướng xử lý:** giảm BPF/snaplen nếu vẫn đủ trường, dành dung lượng theo peak hoặc dùng trigger/giữ file sớm. Nếu sự kiện không thể tái hiện an toàn, dùng server/proxy logs bổ sung.

## 26. Ca thực hành D — lọc TCP 443 bỏ mất ICMP Packet Too Big

Một HTTP POST lớn bị stall trong VPN. File chỉ thu:

```text
host 203.0.113.50 and tcp port 443
```

Không thấy ICMP nên một người kết luận “gateway không gửi ICMP PTB”.

**Phân tích:** filter này loại tất cả ICMP, kể cả ICMP từ router trung gian có source IP khác đích. Không có ICMP trong file **không kiểm tra được** giả thuyết PTB.

**Phép thử:** capture bổ trợ ICMPv4/v6 có time/size/scope limit, ghép quoted tuple/type/code, counters ở gateway, sender PMTU behavior. Không bật capture mọi ICMP vô thời hạn.

## 27. Ca thực hành E — NIC offload tạo “packet 64 KiB”

Một capture tại máy chủ Linux cho thấy TCP record dài 64 KiB dù Ethernet interface MTU 1500; nhóm kết luận packet jumbo vượt giới hạn gateway.

**Phân tích:** TSO/GSO/GRO hoặc các offloads tương tự có thể cho host thấy skb lớn trước segmentation hoặc sau aggregation. Pcap tại host **không tự là hình ảnh on-wire**.

**Phép thử:** kiểm tra capture point, offload counters và một điểm quan sát vật lý/outer interface phù hợp. Không tắt offload production chỉ để khớp một cách hiển thị nếu chưa có kế hoạch thay đổi.

## 28. Ca thực hành F — full capture làm đầy volume log

Một process bắt `-s 0 -w all.pcap` không BPF/time cap trong giờ cao điểm. File tăng rất nhanh; volume log sắp hết không gian, ứng dụng mất khả năng ghi log.

**Phân tích:** công cụ điều tra trở thành nguyên nhân gây sự cố thứ hai. Không có cơ sở “thu nhiều nhất = điều tra tốt nhất”.

**Xử lý có kiểm soát:** kết thúc capture theo quy trình, đánh giá dung lượng và tác động, bảo vệ file đã thu, chỉ chạy lại khi có BPF hẹp, snaplen đúng nhu cầu, quota và time cap. Nếu vẫn cần nhiều traffic, dùng kiến trúc thu chuyên dụng có phê duyệt.

## 29. Ca thực hành G — DNS pcap 0 packet nhưng ứng dụng vẫn resolve

Người điều tra lọc UDP/53 ở host, không thấy query, trong khi ứng dụng tiếp tục truy cập hostname.

Các giả thuyết cạnh tranh:

- DNS trả từ cache local.
- App dùng DoH/DoT/DoQ.
- Request được giải tên ở HTTP forward proxy.
- Pod/sidecar đi interface hoặc namespace khác.
- BPF chỉ UDP trong khi DNS fallback TCP.
- Capture bắt muộn sau lần lookup đầu.

**Kết luận:** zero packet theo filter không chứng minh không có DNS. Xem cấu hình resolver thực, socket/process, proxy logs, bắt đúng đường khi được phép.

## 30. Ca thực hành H — bắt ở client qua proxy không thấy origin

Ứng dụng dùng HTTPS proxy tại `10.30.0.8:8443`. Operator bắt ở client với filter `host 203.0.113.50 and tcp port 443`, kết quả trống; proxy lại ghi CONNECT tới API.

**Phân tích:** kết nối TCP client→proxy khác proxy→origin. Filter tại client đang nhắm một socket **không tồn tại ở đó**.

**Phép thử:** ở client lọc IP/port proxy; tại proxy/upstream kiểm tra IP origin và source/NAT. Nếu chặng client→proxy dùng TLS, CONNECT có thể được mã hóa; dùng proxy logs thay vì mong đọc rõ CONNECT trong pcap.

## 31. Ca thực hành I — `-s 0` không giúp xem HTTP/2 qua TLS 1.3

Một file 2 GB có HTTPS/TLS 1.3 nhưng không hiển thị gRPC method, header Authorization hoặc HTTP2 response body.

**Phân tích:** nội dung đã mã hóa; việc thu tất cả bytes không giải mã được. Không dùng raw TLS session secrets trong ticket mở để “thử xem”.

**Hướng tiếp:** dùng gateway/app logs, gRPC status/trailers, request ID, TLS verifier logs và TCP packet metadata. Nếu cần deep analysis trong lab, xin phê duyệt phạm vi, thời gian và xử lý secrets riêng.

## 32. Ca thực hành J — gRPC stream lỗi sau 10 phút, capture chỉ 30 giây

gRPC stream mở lúc 09:00, chậm lúc 09:10. File pcap từ 09:09:45–09:10:15 có data/retransmits nhưng không có SYN, TLS ClientHello hoặc ALPN.

**Phân tích:** capture bắt **giữa phiên**, không thể tái dựng handshake từ phần đã mất. Nếu cần xác minh MSS/ALPN, lấy endpoint logs hoặc thu fresh connection có chủ đích; không suy “không có handshake trong pcap nghĩa TLS không dùng”.

## 33. Ca thực hành K — packet drops làm bằng chứng thiếu

Client pcap không thấy SYN-ACK, nhưng tcpdump báo kernel drops cao và NIC rx drops cũng tăng. Server pcap cho biết đã phát SYN-ACK đúng timestamp.

**Phân tích:** có thể packet đã bị mất trên đường, **hoặc capture phía client đã bỏ mất packet**. Cần hẹp BPF, giảm snaplen/tải, đối chiếu điểm bắt độc lập và counters để tìm nơi thiếu.

**Kết luận thận trọng:** chưa chứng minh client không nhận packet chỉ từ một pcap có drops.

## 34. Ca thực hành L — muốn bắt nguyên ngày nhưng dữ liệu nhạy cảm

Lỗi chỉ xảy ra khoảng nửa đêm. Nhóm đề xuất full capture toàn subnet 24 giờ, nhưng security policy không cho thu payload cá nhân và retention raw traffic bị giới hạn.

**Giải pháp đúng:** xác định flow/đích và khung giờ, dùng snaplen chỉ header, BPF hẹp, ring/time cap có owner, kèm app/proxy logs cho thời gian dài hơn. Nếu cần phạm vi rộng hơn phải xin phép; không đổi tên PCAP hoặc copy ra máy cá nhân để tránh kiểm soát.

## 35. Ma trận phân biệt lỗi do capture với lỗi mạng

| Quan sát | Lỗi của **phép thu** có thể gây ra | Lỗi mạng/ứng dụng cũng có thể gây ra | Kiểm chứng |
|---|---|---|---|
| 0 packet | Sai interface/BPF, bắt quá muộn | App không gửi packet | Socket/proxy/route và capture khác |
| Không thấy SYN | Ring overwrite, capture giữa connection | Không bắt tay TCP | First timestamp, server log, fresh connection |
| Thiếu MSS | Snaplen nhỏ, TCP options bị truncate | SYN không có option như mong đợi | Caplen, TCP data offset, thu lại |
| Không thấy ICMP PTB | BPF chỉ TCP, filter sai outer tunnel | PTB bị firewall chặn | ICMP capture và counter riêng |
| Packet 64 KiB ở host | GSO/TSO/GRO | Jumbo/on-wire packet thật | Capture vật lý/driver |
| TCP response thiếu | Kernel/NIC/mirror capture drops | Packet loss trên đường | Drop stats hai đầu, independent capture |
| File chỉ chứa 20 giây | `-c` hết sớm, ring ghi đè | Flow chỉ kéo dài 20 giây | First/last timestamps và alert |
| Không đọc được HTTP | TLS mã hóa, snaplen nhỏ | App chưa gửi response | App/TLS logs, request ID |
| PCAP không mở được | File chưa flush, corruption, overwrite | Không suy được gì về mạng | Verify file, checksum, tool stats |
| Hai host thấy thứ tự đảo ngược | Clock skew, timestamp backend khác | Reordering/route khác | Offset, tuple/NAT, flow timing |

**Không có packet trong pcap** có ý nghĩa chỉ khi bạn chứng minh **cơ hội quan sát packet đó tồn tại**: đúng interface, thời gian, filter, không bị truncate phần quyết định, và capture đủ tin cậy.

## 36. Bài tập tự kiểm tra có đáp án

### Bài 1 — Tại sao không luôn chọn `-s 0`?

**Đáp án:** Full capture có thể làm tăng disk/CPU/drops và thu payload nhạy cảm, trong khi TCP flags/tuple/MSS thường chỉ cần 128–256 byte nếu đã xác minh sample. TLS ciphertext cũng không tự biến thành HTTP plaintext.

### Bài 2 — `-c 1000` là 1000 packet/s hay 1000 packet tổng?

**Đáp án:** Giới hạn **tổng packet** capture. Với 20.000 pps có thể dừng trong khoảng 0,05 giây, không phải kéo dài một phút.

### Bài 3 — Ước lượng 5 phút ở 2.000 pps và snaplen 128?

**Đáp án:** Classic PCAP với records 16 byte: \(2000\times300\times(128+16)=86{,}400{,}000\) byte ≈ 86,4 MB ≈ 82,4 MiB, giả định phần lớn packets dài ≥128. Cần dự phòng peak.

### Bài 4 — `-C 25 -W 4` có tự dừng sau 100 MB?

**Đáp án:** Không. Nó có thể ghi vòng và **overwrite** file cũ trong ngân sách gần 100 MB, còn process vẫn chạy nếu không có time/packet cap hoặc signal dừng.

### Bài 5 — `-G 60` có tự giới hạn file 60 MB?

**Đáp án:** Không. `-G 60` là xoay file mỗi khoảng 60 giây; mỗi file vẫn có thể rất lớn. Không nhầm `-G` với `-C`.

### Bài 6 — Caplen 128, origlen 1514 có nghĩa mạng mất 1386 byte?

**Đáp án:** Không. Chỉ file capture bỏ bớt bytes do snaplen. Gói trên đường tại capture point có length 1514 theo metadata; phân biệt với transmission loss.

### Bài 7 — Vì sao `-s 64` có thể mất TCP MSS?

**Đáp án:** Header Ethernet/IP/TCP cơ bản và TCP options/VLAN/IPv6 extension có thể vượt 64 byte; cần đọc SYN/SYN-ACK với caplen đủ, thường thử 128 hoặc 256.

### Bài 8 — Filter TCP port 443 có thể loại ICMP PTB không?

**Đáp án:** Có. ICMP không phải TCP/443 và nguồn có thể là router khác; cần bộ lọc ICMP bổ trợ có scope/time cap và ghép quoted tuple.

### Bài 9 — File 0 packet có chứng minh ứng dụng không gửi gì?

**Đáp án:** Không. Có thể sai interface, filter, proxy, namespace, thời điểm hoặc DNS cache. So socket, app log và capture đúng ranh giới.

### Bài 10 — `-B 4096` có giải quyết mọi kernel drops?

**Đáp án:** Không. Buffer giúp hấp thụ burst ngắn; không sửa disk I/O chậm kéo dài, NIC/driver drops hoặc mirror oversubscription. Cần BPF hẹp/snaplen hợp lý và drop telemetry.

### Bài 11 — Ring 100 MB, 20.000 pps, snaplen 128 giữ bao lâu?

**Đáp án:** Khoảng \(100{,}000{,}000 / (20{,}000\times144)=34{,}7\) giây. Không phải 5 phút như lúc 2.000 pps.

### Bài 12 — Vì sao không thấy ClientHello ở capture dài 30 giây của stream 10 phút?

**Đáp án:** Connection có thể được thiết lập trước capture. Nếu cần handshake, dùng log/thu fresh connection đúng thời điểm, không suy client không dùng TLS.

### Bài 13 — Vì sao PCAP có original length lớn hơn MTU?

**Đáp án:** Có thể do NIC offload, tunnel/capture link type hoặc jumbo frame. Cần biết điểm đo và quan sát on-wire trước khi kết luận MTU violation.

### Bài 14 — “0 packets dropped by kernel” đủ khẳng định đầy đủ?

**Đáp án:** Không. Có thể sai interface/filter, NIC drops trước capture, SPAN drops, packet xảy ra ngoài window hoặc socket khác. Ghi đầy đủ limitations.

### Bài 15 — Khi nào cần `-s 512` thay vì `-s 128`?

**Đáp án:** Nếu phải đọc thêm DNS QNAME/answers, ICMP quoted packet, TLS ClientHello extensions và sample 128 bị cắt field cần thiết. Phải cân nhắc privacy và file budget.

### Bài 16 — Vì sao không dùng display filter để giảm dung lượng capture?

**Đáp án:** Display filter chỉ lọc khi xem file; packet đã nằm trong PCAP. Muốn giảm lượng ghi phải dùng BPF capture filter/snaplen/size/time tại lúc thu.

### Bài 17 — Curl/gRPC báo permission denied nhưng PCAP chỉ có TLS ciphertext?

**Đáp án:** Packet capture không đọc trực tiếp HTTP/gRPC status khi mã hóa. Dùng application/gateway logs, request ID, mTLS/authz decisions thay vì thu payload lớn và cố giải mã không có quyền.

### Bài 18 — Chọn time cap 30 giây cho lỗi QUIC sau idle 60 giây?

**Đáp án:** Không đủ nếu muốn có Initial→idle→rebinding/timeout. Phải bao phủ connection start, hơn 60 giây idle và thời điểm lỗi, với ring capacity theo peak.

### Bài 19 — Capture tại WAN sau SNAT nên dùng source IP nào?

**Đáp án:** Source public sau SNAT và port mapping thực; source private ở LAN có thể không khớp BPF tại WAN. Ghép original/reply conntrack tuple và timestamp.

### Bài 20 — Cần làm gì ngay khi sự kiện xảy ra trong ring buffer?

**Đáp án:** Dừng/đóng băng ring theo quy trình đã phê duyệt trước khi dữ liệu bị ghi đè; ghi alert timestamp, file manifest, tool stats, hash và privacy controls.

## 37. Checklist trước khi đóng một đợt bắt gói

- [ ] Có giả thuyết cụ thể và một câu hỏi mà PCAP có thể trả lời.
- [ ] Đã ghi source host/namespace, interface, IP:port, protocol, NAT/proxy/VPN path.
- [ ] BPF chọn đúng flow và bao gồm ICMP/DNS/control traffic liên quan khi cần.
- [ ] Snaplen đủ chứa TCP options/ICMP quote/header theo sample; không lưu payload rộng quá mức.
- [ ] Nếu dùng `-s 0`, có lý do, owner và hạn chế quyền rõ ràng.
- [ ] Đã ước lượng pps sau BPF, disk bytes, peak, quota và I/O.
- [ ] Có giới hạn packet/time/ring; `-c` không bị hiểu thành thời gian.
- [ ] Nếu dùng `-C -W`, biết dữ liệu cũ có thể bị overwrite và ring retention thay theo pps.
- [ ] Nếu dùng `-G`, tên file có timestamp đủ duy nhất và hiểu semantics công cụ.
- [ ] Capture process có người theo dõi và phương án dừng an toàn.
- [ ] Đã ghi capture buffer, kết quả kernel/driver drop, đồng hồ và first/last packet time.
- [ ] Đã xác minh PCAP mở được, caplen/origlen/encapsulation và số packet thật.
- [ ] Với hai điểm thu, có NAT tuple, clock offset và điểm nhìn đúng.
- [ ] Không nhầm giant skb do offload với jumbo frame on-wire.
- [ ] Không suy lỗi DNS/TLS/HTTP từ dữ liệu bị mã hóa hoặc missing bytes.
- [ ] File/manifest/hash được bảo vệ và chỉ chia sẻ theo quyền.
- [ ] Báo cáo có phần “đã chứng minh” và “chưa thể kết luận”.
- [ ] Đã áp dụng retention/xóa file theo quy trình, tránh chiếm tài nguyên tiếp tục.

**Kết luận:** Một cuộc bắt gói hiệu quả phải đồng thời đặt **giới hạn phạm vi, độ sâu packet, dung lượng và thời gian**. Snaplen thấp giúp giảm file nhưng có thể cắt TCP MSS/ICMP quote; vòng xoay giới hạn ổ nhưng có thể ghi đè phần trước sự cố; time cap giúp dừng an toàn nhưng có thể kết thúc trước event; full capture thường không giúp giải mã TLS và tăng nguy cơ lộ dữ liệu. Hãy chọn các giới hạn bằng giả thuyết cụ thể, dự toán theo packet rate cao điểm, xác nhận điểm đo/capture drops và ghép với DNS/TCP/TLS/HTTP logs. Đó là cách dùng packet capture an toàn, có thể kiểm chứng và phù hợp quy trình chẩn đoán của `NETWORK_TROUBLESHOOTING`.
