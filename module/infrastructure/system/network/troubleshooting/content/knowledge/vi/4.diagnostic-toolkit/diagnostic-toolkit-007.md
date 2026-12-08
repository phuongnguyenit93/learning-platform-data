# Dùng tcpdump, Wireshark và tshark theo mục tiêu phân tích gói

## Mục tiêu học tập

Sau bài học thuộc chương **Bộ công cụ** của mô-đun **NETWORK_TROUBLESHOOTING**, bạn sẽ:

- Giải thích vai trò khác nhau của **tcpdump**, **Wireshark** và **tshark** trong việc thu thập, đọc và phân tích lưu lượng mạng.
- Xác định **mục tiêu đo, vị trí bắt gói, thời điểm và bộ lọc** dựa trên triệu chứng cụ thể thay vì bắt gói tràn lan.
- Phân biệt **capture filter** với **display filter**, viết được bộ lọc hợp lệ cho DNS, TCP, TLS, HTTP và các IP/port cần điều tra.
- Đọc được dấu hiệu của quá trình bắt tay TCP, gói retransmission, RST, truy vấn DNS và TLS handshake, đồng thời nêu được giới hạn suy luận của bản ghi gói tin.
- Kết hợp packet capture với `dig`/`nslookup`, `curl`, route, firewall log và application log để khoanh vùng lỗi có căn cứ, xác minh sau xử lý.

Bài học tập trung vào việc **lựa chọn công cụ theo câu hỏi chẩn đoán**. Một file PCAP dài hàng triệu gói không hữu ích bằng một đoạn bắt gói ngắn có nguồn, đích và khung thời gian xác định rõ.

## 1. Phân tích gói tin cung cấp bằng chứng gì?

Packet capture ghi lại các frame/gói tin quan sát được ở **một interface hoặc điểm quan sát cụ thể**. Tùy giao thức và vị trí bắt, ta có thể thấy địa chỉ nguồn/đích, cổng, thứ tự các gói, TCP flags, sequence/acknowledgment number, thời điểm, một phần thông tin DNS/TLS và đôi khi dữ liệu ứng dụng chưa mã hóa.

Ví dụ, người dùng báo: “API `https://api.example.com` thi thoảng timeout”. Các giả thuyết độc lập có thể là:

1. DNS trả về địa chỉ không mong đợi hoặc truy vấn không nhận phản hồi.
2. Client phát TCP SYN nhưng không nhận SYN-ACK; lỗi có thể ở route, ACL/firewall, NAT, server hoặc chiều về.
3. TCP bắt tay hoàn tất nhưng TLS handshake lỗi.
4. TCP và TLS hoàn tất, nhưng upstream chậm nên HTTP request không nhận response đúng hạn.
5. Có gói mất/retransmission hoặc vấn đề MTU làm lưu lượng truyền dữ liệu kém ổn định.

Một bản bắt gói giúp kiểm tra các giả thuyết trên, nhưng cần lưu ý:

> **Không thấy một gói trên điểm đo không đồng nghĩa gói đó không tồn tại ở mọi nơi.** Gói có thể đi trên đường khác, không được mirror, bị bộ lọc bỏ qua, bị mất ngay khi thu hoặc không thuộc khoảng thời gian bắt gói.

### Bảng chọn bằng chứng theo mục tiêu

| Câu hỏi | Nên quan sát tại đâu? | Bằng chứng đáng tìm | Điều chưa được phép kết luận |
|---|---|---|---|
| Client có gửi truy vấn DNS không? | Máy client / resolver | DNS query, transaction ID, response, RCODE, độ trễ | DNS đúng thì HTTPS chắc chắn thành công |
| TCP 443 có thiết lập được không? | Client, có thể bổ sung phía server | SYN → SYN-ACK → ACK hoặc SYN lặp/RST | SYN lặp ở client tức firewall cụ thể đã chặn |
| Phía nào gửi TCP RST? | Gần cả hai đầu hoặc gateway | IP/port/sequence và thời điểm RST | IP nguồn trên capture luôn chứng minh thiết bị vật lý nào tạo RST |
| HTTPS lỗi ở lớp TLS hay HTTP? | Client và điểm kết thúc TLS | ClientHello, ServerHello, TLS alert; HTTP status từ công cụ/log | Đọc được toàn bộ nội dung HTTP từ TLS đã mã hóa |
| Vì sao kết nối chậm? | Client/server, điểm mạng nghi vấn | RTT quan sát, TCP retransmission, duplicate ACK, window, độ trễ giữa các pha | Mọi retransmission đều do lỗi đường truyền |
| Có mất gói ở chặng nào? | Ít nhất hai điểm đo ở hai phía chặng | Gói xuất hiện trước chặng nhưng vắng sau chặng, cùng flow/time | Một capture duy nhất chỉ ra chính xác chặng làm mất gói |

## 2. Ba công cụ: chọn đúng vai trò

| Công cụ | Thế mạnh | Khi nào dùng | Hạn chế chính |
|---|---|---|---|
| **tcpdump** | Thu gói gọn nhẹ trên terminal, lọc ngay khi capture, ghi PCAP | Máy chủ Linux, VM, container host, phiên SSH, sự cố tái hiện nhanh | Phân tích hội thoại nhiều lớp kém trực quan hơn giao diện đồ họa |
| **Wireshark** | Giao diện đồ họa, decode giao thức, Follow Stream, biểu đồ, Statistics, Expert Information | Phân tích sâu file capture đã có, so sánh nhiều luồng, tìm điểm bất thường | Cần giao diện; mở file lớn tốn RAM; nhãn phân tích là gợi ý, chưa phải kết luận nguyên nhân |
| **tshark** | Phiên bản dòng lệnh dùng bộ giải mã của Wireshark, lọc sâu và xuất các trường | Máy không có GUI, phân tích file theo batch, trích timestamp/flow/DNS, tự động hóa | Cú pháp nhiều tùy chọn; xuất sai field hoặc bộ lọc có thể làm mất ngữ cảnh |

Ba công cụ **bổ trợ nhau**. Một quy trình hay gặp là thu gói bằng `tcpdump`, phân tích nhanh bằng `tshark`, rồi dùng `Wireshark` mở các flow đáng nghi.

Các ví dụ bên dưới dùng Linux và cú pháp libpcap/Wireshark thông dụng. Trên Windows, Wireshark và tshark thường cần Npcap; tên và quyền của interface phụ thuộc hệ thống. Chỉ thu lưu lượng trong hệ thống được phép kiểm tra, với quyền truy cập và phạm vi dữ liệu phù hợp.

## 3. Chuẩn bị trước khi bắt gói

### 3.1. Ghi rõ 5 yếu tố

1. **Triệu chứng cụ thể:** DNS timeout, HTTPS trả 502, TCP reset, kết nối chậm hay mất gói?
2. **Nguồn và đích:** client IP, server IP, hostname, TCP/UDP port; ghi rõ IPv4/IPv6.
3. **Điểm đo:** máy client, máy server, proxy, firewall, node Kubernetes, SPAN/TAP?
4. **Khoảng thời gian:** bắt đầu trước thao tác gây lỗi, thời lượng hợp lý, mốc giờ/múi giờ.
5. **Kết quả đối chứng:** máy/đường hoạt động bình thường, phép thử cùng thời điểm, log ứng dụng hoặc firewall.

Với hostname có nhiều IP vì load balancing/CDN, cần ghi lại **IP thực tế client đang kết nối tại lần lỗi**, không chỉ lấy một kết quả DNS rồi mặc định mọi request cùng IP. Nếu ứng dụng dùng proxy hoặc VPN, đường đi thực tế có thể khác cách nhìn từ máy client.

### 3.2. Chọn đúng interface và điểm quan sát

Trên Linux:

```bash
ip -br address
ip route get 203.0.113.10
sudo tcpdump -D
```

`203.0.113.10` là địa chỉ mẫu dành cho tài liệu, phải thay bằng đích được phép kiểm tra. `ip route get` gợi ý interface/route mà kernel định chọn; chưa chứng minh lưu lượng đi hết đường. `tcpdump -D` liệt kê interface có thể dùng để capture. Trong môi trường container hoặc network namespace, interface thấy từ host có thể không giống interface thấy từ ứng dụng.

`-i any` trên Linux có thể hữu ích khi chưa rõ interface, nhưng không cho đầy đủ thông tin liên kết như capture Ethernet trên interface cụ thể; có thể gặp lưu lượng lặp hoặc thiếu ngữ cảnh của từng chặng. Khi đã xác định đúng interface, ưu tiên bắt trực tiếp trên interface đó.

**Vị trí bắt quyết định điều có thể quan sát:**

```text
Client (capture A)
   |
   |  LAN / Wi-Fi
   v
Router / Firewall / VPN / NAT
   |
   v
Proxy / Load balancer (capture B nếu có quyền)
   |
   v
Backend service (capture C)
```

Nếu A thấy SYN đi ra nhưng B không thấy, trước tiên xác minh A và B thực sự nằm trên đường đi của **cùng flow** và bộ lọc đã tính đến NAT. Nếu B thấy SYN nhưng C không thấy, mới tập trung thêm vào đoạn giữa B và C. Bản capture tại switch port bình thường không tự nhìn thấy mọi lưu lượng VLAN; muốn quan sát đường khác thường cần TAP/SPAN được cấu hình phù hợp.

### 3.3. Thu vừa đủ và bảo vệ dữ liệu

Packet capture có thể chứa IP nội bộ, hostname, cookie, thông tin định danh, payload không mã hóa hoặc bí mật ứng dụng. Chỉ thu trong thời gian ngắn, dùng bộ lọc cụ thể, lưu file ở nơi giới hạn quyền truy cập, tránh chia sẻ PCAP thô rộng rãi. Trước khi gửi cho nhóm khác, cân nhắc trích trường cần thiết và che dữ liệu nhạy cảm.

Để không mất dấu hiệu mở phiên, hãy **bắt đầu capture trước khi gửi lại request**. Đồng bộ đồng hồ/NTP giữa các máy nếu cần ghép capture ở hai đầu. Thời điểm trên hai máy lệch nhau có thể khiến thứ tự sự kiện bị hiểu sai.

## 4. Phân biệt capture filter và display filter

Đây là lỗi cú pháp phổ biến nhất khi mới học công cụ.

- **Capture filter** (cú pháp BPF/libpcap): chọn gói **ngay lúc thu**; gói bị loại thường không nằm trong file nên không thể lấy lại từ file đó.
- **Display filter** (cú pháp Wireshark): chọn gói **đã thu được** để hiển thị/phân tích; không xóa các gói khác khỏi bản capture gốc.

| Mục tiêu | Capture filter — tcpdump, tshark `-f` | Display filter — Wireshark, tshark `-Y` |
|---|---|---|
| Gói liên quan một IPv4/IPv6 host | `host 203.0.113.10` | `ip.addr == 203.0.113.10` (IPv4) |
| TCP cổng 443 | `tcp port 443` | `tcp.port == 443` |
| DNS truyền thống UDP/TCP port 53 | `port 53` | `dns` |
| Hai IP nguồn/đích cụ thể | `src host 192.0.2.10 and dst host 203.0.113.10` | `ip.src == 192.0.2.10 && ip.dst == 203.0.113.10` |
| TCP SYN mở kết nối | `tcp[tcpflags] & tcp-syn != 0` | `tcp.flags.syn == 1 && tcp.flags.ack == 0` |
| TCP reset | `tcp[tcpflags] & tcp-rst != 0` | `tcp.flags.reset == 1` |
| Gói được Wireshark nhận diện là retransmission | Không có phép lọc BPF tương đương trực tiếp | `tcp.analysis.retransmission` |
| Một hội thoại TCP được Wireshark gán ID 3 | Không có thuộc tính `tcp.stream` trong BPF | `tcp.stream == 3` |

Lưu ý: `tcp[tcpflags] & tcp-syn != 0` bắt **cả SYN ban đầu lẫn SYN-ACK**. Khi muốn SYN khởi tạo, điều kiện display còn kiểm tra ACK bằng 0. `ip.addr` là địa chỉ **IPv4**; với IPv6 dùng `ipv6.addr`. DNS qua HTTPS (DoH), DNS qua TLS (DoT) hay DNS nằm trong cache không nhất thiết xuất hiện như gói UDP/53. Không đặt bộ lọc `port 53` rồi kết luận “máy không hề phân giải tên”.

**Nguyên tắc chọn lọc:** nếu chưa chắc nguyên nhân, bộ lọc nên đủ rộng để giữ ngữ cảnh (ví dụ cả DNS lẫn TCP/TLS của đích), nhưng không quá rộng tới mức tạo file khổng lồ.

## 5. tcpdump: thu gói có mục tiêu trên máy nguồn/đích

### 5.1. Xem nhanh trên terminal

```bash
# Quan sát giao tiếp với một địa chỉ, không phân giải ngược tên/cổng.
sudo tcpdump -i eth0 -nn 'host 203.0.113.10'

# Chỉ TCP 443, tối đa 100 gói; kết thúc sớm khi đủ số lượng.
sudo tcpdump -i eth0 -nn -c 100 'host 203.0.113.10 and tcp port 443'

# Quan sát DNS chuẩn trên port 53 của resolver giả định.
sudo tcpdump -i eth0 -nn 'host 192.0.2.53 and port 53'
```

Ý nghĩa các tùy chọn:

- `-i eth0`: interface cần nghe; thay bằng interface thật.
- `-nn`: không phân giải IP thành hostname và port thành tên dịch vụ; giữ đầu ra dễ so sánh.
- `-c 100`: dừng sau 100 gói khớp bộ lọc; nếu request không xuất hiện trong 100 gói này thì capture vẫn có thể thiếu bằng chứng.
- Biểu thức trong dấu nháy đơn: capture filter theo BPF.

### 5.2. Ghi PCAP để phân tích sau

```bash
# Bắt đầu trước khi tái hiện lỗi; Ctrl+C để dừng.
sudo tcpdump -i eth0 -nn -s 0 \
  -w api-443.pcap 'host 203.0.113.10 and tcp port 443'

# Đọc lại và in timestamp dạng ngày giờ.
tcpdump -nn -tttt -r api-443.pcap

# Khi file đủ rộng, có thể lọc thêm lúc đọc.
tcpdump -nn -r api-443.pcap 'tcp port 443'
```

`-w` ghi gói xuống file, không hiển thị diễn giải từng gói trong phiên capture. `-s 0` yêu cầu thu đầy đủ chiều dài gói mà thiết bị và hệ thống cung cấp; file có thể lớn hơn đáng kể. File `api-443.pcap` chứa nội dung có thể nhạy cảm, nên đặt trong thư mục lưu trữ được quản lý.

**Không tự suy luận từ một dòng `tcpdump` rằng request đã thành công**: nếu mới thấy SYN, phải tìm SYN-ACK và ACK; nếu chỉ thấy payload từ client, phải tìm phản hồi, mã HTTP ở nguồn phù hợp hoặc log ứng dụng.

### 5.3. Khởi tạo một phép thử có thể tái hiện

Trong terminal A (capture):

```bash
sudo tcpdump -i eth0 -nn -s 0 \
  -w issue-443.pcap 'host 203.0.113.10 and tcp port 443'
```

Trong terminal B (gây lại triệu chứng, giữ hostname TLS/SNI):

```bash
# IP và hostname là mẫu; thay bằng địa chỉ và tên thực tế.
curl -v --connect-timeout 3 --max-time 10 \
  --resolve api.example.com:443:203.0.113.10 \
  https://api.example.com/health
```

Khi `curl` kết thúc, dừng capture, ghi timestamp và kết quả của cả hai terminal. `--resolve` chỉ buộc IP cho kết nối cụ thể, còn hostname HTTP và TLS vẫn giữ nguyên, rất hữu ích khi muốn kiểm tra đường tới IP đã biết mà không đổi ý nghĩa bài thử HTTPS.

Nếu cần xác minh DNS, hãy tạo **phép thử riêng có thu DNS**; filter chỉ `tcp port 443` sẽ bỏ qua truy vấn DNS truyền thống.

## 6. Wireshark: phân tích flow và trình tự sự kiện

### 6.1. Mở và định hướng

1. Mở file `issue-443.pcap` trên máy phân tích được phép truy cập.
2. Đọc **frame time**, Source, Destination, Protocol, Length và Info; kiểm tra capture có đúng IP nguồn/đích mong đợi.
3. Dùng ô **Display Filter** để thu hẹp góc nhìn, ví dụ `ip.addr == 203.0.113.10 && tcp.port == 443`.
4. Chọn một gói, mở phần Ethernet/IP/TCP/TLS/DNS trong **Packet Details** để kiểm tra các trường và liên kết tới gói liên quan.
5. Dùng **Statistics → Conversations** hoặc **Endpoints** để xem flow/IP/cổng xuất hiện và khối lượng dữ liệu. Dùng **Follow → TCP Stream** khi cần theo dõi diễn tiến một phiên.
6. Dùng **Statistics → I/O Graphs** để xem thay đổi theo thời gian; **Analyze → Expert Information** gợi ý retransmission, duplicate ACK hay bất thường giao thức.

Tên menu có thể khác đôi chút giữa các phiên bản Wireshark. Gói mang cảnh báo trong Expert Information **không tự chứng minh** nguồn gây lỗi: cảnh báo là nhận định dựa trên thứ tự gói quan sát được, có thể chịu ảnh hưởng bởi capture bị thiếu gói hoặc packet reordering.

### 6.2. Những display filter thực dụng

```text
dns
dns.qry.name == "api.example.com"
dns.flags.response == 1
dns.flags.rcode == 3

ip.addr == 203.0.113.10 && tcp.port == 443
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.stream == 3

tls
tls.handshake.type == 1
tls.handshake.extensions_server_name == "api.example.com"
http.response.code >= 500
```

Ý nghĩa cần nhớ:

- `dns.flags.rcode == 3`: bản ghi DNS đang hiển thị có mã NXDOMAIN; không đủ để kết luận tên miền vĩnh viễn không tồn tại ở mọi resolver.
- `tcp.stream == 3`: số ID **do Wireshark gán trong file này**; mở file khác có thể đổi số.
- `tls.handshake.type == 1`: ClientHello, hữu ích để tìm phiên bắt đầu; không phải toàn bộ quá trình TLS.
- `http.response.code >= 500`: chỉ áp dụng với HTTP đã được giải mã, thường là HTTP không mã hóa hoặc dữ liệu có điều kiện giải mã thích hợp. **Không thể lọc trực tiếp HTTP status của HTTPS mã hóa chỉ bằng PCAP thông thường**.

Đối với HTTPS, có thể thấy ClientHello và trong trường hợp thông thường thấy SNI, nhưng **Encrypted ClientHello (ECH)** có thể che tên máy đích; TLS 1.3 cũng mã hóa nhiều phần handshake và dữ liệu ứng dụng. Đừng coi việc không đọc thấy HTTP payload là bằng chứng “server không trả HTTP”.

### 6.3. Follow Stream, biểu đồ và số thứ tự gói

Một luồng TCP gồm các gói cùng kết nối; `Follow TCP Stream` giúp đọc chiều client/server và đôi khi dữ liệu ứng dụng nếu không mã hóa. Bật **relative sequence numbers** mặc định của Wireshark để theo dõi SYN/ACK dễ hơn. Với lỗi hiệu năng, đối chiếu **TCP Stream Graphs** (nếu phù hợp) và thời gian giữa các gói với log phía server.

Không nhầm `Delta time` giữa hai gói liên tiếp nhìn thấy với RTT thực sự của một yêu cầu. RTT cần ghép các gói phản hồi có liên quan hoặc dùng thống kê của TCP; tải ứng dụng, hàng đợi và điểm bắt gói đều làm sai lệch diễn giải đơn giản.

## 7. tshark: phân tích trên terminal và trích bằng chứng có cấu trúc

### 7.1. Thu lưu lượng bằng capture filter

```bash
# Liệt kê các interface có thể bắt.
tshark -D

# Capture trong 30 giây và ghi PCAPNG mặc định.
sudo tshark -i eth0 \
  -f 'host 203.0.113.10 and tcp port 443' \
  -a duration:30 \
  -w issue-443.pcapng
```

`-f` là **capture filter**, `-a duration:30` là điều kiện tự dừng sau 30 giây và `-w` ghi dữ liệu. Không cần cố lọc chi tiết các trường TLS hay `tcp.analysis.*` ngay lúc capture; nên thu gói liên quan rồi dùng `-Y` khi đọc lại.

### 7.2. Đọc và lọc offline

```bash
# Hiển thị packet summary cho các gói phù hợp.
tshark -r issue-443.pcapng -Y 'tcp.port == 443'

# Xuất timestamp, nguồn, đích, cổng và TCP flags.
tshark -r issue-443.pcapng \
  -Y 'tcp.flags.syn == 1 || tcp.flags.reset == 1' \
  -T fields \
  -e frame.time_epoch \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.flags

# Liệt kê gói được suy luận là retransmission.
tshark -r issue-443.pcapng \
  -Y 'tcp.analysis.retransmission' \
  -T fields -e frame.time_relative -e ip.src -e ip.dst -e tcp.stream

# Thống kê các TCP conversation.
tshark -r issue-443.pcapng -q -z conv,tcp
```

`-Y` dùng **display filter** trên file đã có. `-T fields` với `-e` chọn những trường cần xuất để đối chiếu với incident log. Field IP `ip.src`/`ip.dst` dành cho IPv4; với IPv6 hãy thay/đồng thời xuất `ipv6.src` và `ipv6.dst`. Giá trị trống thường nghĩa là trường đó không có ở gói được chọn, chưa chắc dữ liệu bị hỏng.

### 7.3. Trích bằng chứng DNS

Giả sử đã capture cả DNS port 53:

```bash
tshark -r dns-check.pcapng \
  -Y 'dns' \
  -T fields \
  -e frame.time_epoch \
  -e ip.src -e ip.dst \
  -e dns.id -e dns.qry.name \
  -e dns.flags.response -e dns.flags.rcode \
  -e dns.a
```

Đối chiếu transaction ID, địa chỉ/port cùng thời điểm để ghép query và response; `dns.id` đơn lẻ không phải khóa duy nhất cho mọi truy vấn trên mạng. Một truy vấn có thể đi UDP, TCP hoặc qua cơ chế mã hóa tùy cấu hình client. Nếu không thấy truy vấn trong capture, kiểm tra cache, resolver thực tế, DoH/DoT, interface, thời gian và bộ lọc trước khi báo “DNS không hoạt động”.

## 8. Bốn kịch bản chẩn đoán bằng packet capture

### Kịch bản A — Phân giải DNS timeout

**Bối cảnh:** `curl` báo lỗi phân giải tên từ máy A; máy B cùng tổ chức vẫn hoạt động.

**Mục tiêu:** xác định máy A có gửi DNS query tới resolver dự kiến, có nhận response, và response chứa gì.

```bash
# Ví dụ resolver 192.0.2.53, bắt cả UDP và TCP trên port 53.
sudo tcpdump -i eth0 -nn -s 0 -w dns-check.pcap \
  'host 192.0.2.53 and port 53'
```

Từ một terminal khác, thực hiện truy vấn có kiểm soát bằng `dig @192.0.2.53 api.example.com A` nếu hệ thống có `dig` và resolver đó được phép sử dụng. Sau đó đọc file bằng Wireshark (`dns`) hoặc tshark.

- **Có query, có response, RCODE=0:** DNS resolver đã trả lời; kiểm tra answer có đúng kỳ vọng và client có dùng chính answer đó không.
- **Có query, có NXDOMAIN:** tên không tìm thấy theo resolver tại thời điểm đo; so sánh vùng DNS, search domain và resolver khác.
- **Có query, không thấy response tại client:** phải kiểm tra thêm phía resolver hoặc điểm mạng trung gian, và loại trừ trường hợp capture thiếu gói.
- **Không thấy query:** có thể bị cache, dùng DoH/DoT, chạy qua interface khác, hoặc phép thử chưa thực sự tạo truy vấn.

**Không kết luận** “DNS server chết” chỉ từ capture trên một client.

### Kịch bản B — TCP 443 timeout hay connection refused?

**Bối cảnh:** Truy vấn DNS thành công, nhưng `curl` timeout khi kết nối tới một IP:443.

```bash
sudo tcpdump -i eth0 -nn -s 0 -w tcp443.pcap \
  'host 203.0.113.10 and tcp port 443'
```

Trong Wireshark, lọc `tcp.port == 443`, nhìn thứ tự gói theo thời gian và hai chiều của cùng flow.

```text
Kết nối thường:
Client                    Server
  | -------- SYN -------> |
  | <----- SYN,ACK ------ |
  | -------- ACK -------> |
  |       dữ liệu ...     |

Không nhận phản hồi SYN tại client:
Client                    ? 
  | -------- SYN -------> |
  | -------- SYN -------> |   (sau timeout gửi lại)
  | -------- SYN -------> |
  |   không thấy SYN-ACK  |

Chủ động từ chối hoặc reset:
Client                    Peer / thiết bị trung gian
  | -------- SYN -------> |
  | <------- RST -------- |
```

**Cách diễn giải chính xác:**

- Thấy SYN lặp lại **ở client** nhưng không thấy SYN-ACK: xác nhận bắt tay không hoàn tất tại điểm đo. Chưa biết gói rơi ở chiều đi hay chiều về, hoặc server không đáp ứng.
- Thấy RST: xác minh hướng, địa chỉ, port và thời điểm; có thể là server, host stack hoặc thiết bị trung gian.
- Thấy SYN/SYN-ACK/ACK: TCP bắt tay thành công; nếu ứng dụng vẫn lỗi, xét tiếp TLS hoặc các pha sau.
- TCP bắt tay thành công một lần **không bảo đảm** các kết nối sau sẽ thành công, nhất là khi có nhiều IP backend.

Nếu có thể thu gói ở hai đầu, so sánh **cùng 5-tuple** (IP nguồn, port nguồn, IP đích, port đích, giao thức), sau khi tính đến NAT nếu có, cùng mốc thời gian. Firewall log có action deny khớp flow là bằng chứng bổ sung mạnh hơn nhiều so với suy đoán từ timeout.

### Kịch bản C — TCP hoạt động nhưng TLS lỗi

**Bối cảnh:** TCP 443 bắt tay xong; `curl -v` báo certificate verify failed hoặc TLS handshake failure.

**Mục tiêu:** xem quá trình TLS bắt đầu, có TLS alert hay ngắt kết nối, và đối chiếu với thông báo phía client/server.

Trong Wireshark:

```text
tcp.port == 443 && tls
tls.handshake.type == 1
tls.alert_message
```

Trong tshark:

```bash
tshark -r tls-issue.pcapng \
  -Y 'tls.handshake.type == 1 || tls.alert_message' \
  -T fields -e frame.time_relative -e ip.src -e ip.dst \
  -e tls.handshake.extensions_server_name -e tls.alert_message.desc
```

Kiểm tra từ `curl -v` hoặc log TLS của điểm kết thúc: hostname, chain/CA, hạn dùng chứng chỉ, cấu hình SNI, giao thức được hỗ trợ và đồng hồ client/server. TLS alert trong capture có thể không xuất hiện ở dạng dễ đọc vì mã hóa hay thiếu decoder phù hợp. Chỉ nhìn PCAP **không đủ** xác nhận lỗi xác minh chứng chỉ; client thường là nơi đưa ra lý do kiểm tra chứng chỉ thất bại. Không dùng việc tắt certificate verification làm giải pháp khắc phục.

### Kịch bản D — Chậm, retransmission và nghi ngờ MTU

**Bối cảnh:** HTTP request lúc nhanh lúc chậm, đặc biệt khi tải response lớn hoặc qua VPN.

**Mục tiêu:** xác định có hiện tượng lặp lại gói, ACK bất thường, thay đổi window, hay packet size liên quan; phân biệt mạng chậm với backend xử lý chậm.

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.window_size_value == 0
icmp
icmpv6
```

- Xem retransmission có tập trung vào cùng một flow, thời điểm và kích thước dữ liệu hay không.
- So sánh tốc độ tăng số byte ứng dụng với `curl` (`time_connect`, `time_appconnect`, `time_starttransfer`, `time_total`) và backend log.
- Với nghi ngờ MTU/PMTUD, xem kích thước gói, MSS được quảng bá trong TCP SYN, ICMP **Fragmentation Needed** (IPv4) hoặc ICMPv6 **Packet Too Big**; việc không thấy ICMP trong capture không đủ xác nhận chúng không tồn tại.
- Lặp phép thử từ các mạng/VPN khác nhau, cùng IP và cùng kiểu tải; ghi nhận mức độ thay đổi.

Wireshark báo retransmission dựa vào gói **nó nhìn thấy**. TCP retransmission có thể liên quan congestion, biến động đường đi hoặc mất gói; capture bị thiếu, out-of-order hay offloading ở host cũng có thể gây kết quả đánh lừa. Capture tại hai đầu và bộ đếm drop của capture đáng tin hơn khi kết luận.

## 9. Khi các gói tin “đánh lừa” người phân tích

### 9.1. Capture sai chỗ hoặc quá hẹp

Một reverse proxy có thể kết thúc TLS của client và mở TCP mới tới backend. Bắt tại backend sẽ thấy IP proxy, cổng khác và luồng khác; không thể mong chờ cùng `tcp.stream` hoặc thậm chí cùng 5-tuple giữa hai phía proxy. NAT cũng thay đổi IP/port. Hãy ghi rõ mapping và hop trung gian khi ghép chứng cứ.

Lọc chỉ `tcp port 443` có thể bỏ lỡ DNS, ARP/Neighbor Discovery, ICMP lỗi MTU và UDP 443 dùng cho QUIC/HTTP/3. Nếu lỗi chưa rõ lớp nào, thu đủ protocol cần thiết để kiểm tra giả thuyết nhưng vẫn giới hạn theo host, subnet, interface và thời gian.

### 9.2. Checksum error, TSO/GSO/GRO và capture drop

Bắt gói trên máy chủ có thể hiển thị **checksum chưa hoàn chỉnh** do NIC thực hiện checksum offload sau điểm bắt; gói “bad checksum” ở capture outbound không đồng nghĩa gói thực tế trên dây bị lỗi. TSO/GSO/GRO có thể làm kích thước gói quan sát ở host khác kích thước trên dây.

Khi lưu lượng lớn, capture có thể bị **dropped by kernel** hoặc tool không theo kịp tốc độ; xem thống kê cuối phiên `tcpdump` và kết quả công cụ. Một file thiếu gói có thể tạo TCP analysis warnings giả. Chỉ thay đổi thiết lập offload trên hệ thống thực khi có kế hoạch và quyền phù hợp; tốt hơn là so sánh với capture từ TAP/SPAN hoặc điểm khác.

### 9.3. Lưu lượng mã hóa và đồng hồ

Với HTTPS/TLS, QUIC, VPN và DNS mã hóa, nhiều nội dung ở tầng ứng dụng bị che. Quan sát được TCP/TLS/UDP **không đồng nghĩa** đọc được mã HTTP, nội dung request hoặc response. Hãy dùng request ID, response headers tại client và log ứng dụng để bổ sung.

Khi ghép capture ở client/server, đồng bộ NTP, dùng mốc UTC hoặc ghi múi giờ, đánh dấu bắt đầu/kết thúc phép thử. Nếu thời gian hệ thống lệch vài giây, một người phân tích có thể suy luận sai rằng response đến trước request.

## 10. Quy trình ngắn từ triệu chứng đến kết luận

1. **Định nghĩa hiện tượng:** nguồn, đích, hostname, port, khung giờ, điều kiện tái hiện, kết quả kỳ vọng và kết quả thực tế.
2. **Chọn điểm đo và bộ lọc:** dùng capture filter theo IP/port/interface cho một phép thử có mục tiêu; nếu chưa rõ giao thức, giữ đủ ngữ cảnh.
3. **Bắt trước khi tái hiện:** lưu `pcap` hoặc `pcapng`, timestamp, lệnh thực hiện và trạng thái VPN/proxy/IPv4/IPv6.
4. **Đọc theo lớp:** DNS → IP/route → TCP/UDP → TLS → HTTP/ứng dụng; xác định điều đã chứng minh và phần chưa thể suy ra.
5. **Đối chiếu độc lập:** `curl -v`, `dig`, bảng route, firewall/NAT log, reverse proxy và backend log; so sánh hai điểm capture nếu cần.
6. **Báo cáo giả thuyết kèm chứng cứ:** ghi frame/time/flow, điểm bắt, mức độ chắc chắn và phép thử tiếp theo. Chỉ sửa cấu hình khi nguyên nhân đã đủ bằng chứng; đo lại sau sửa.

### Mẫu bàn giao sự cố có file capture

```text
Sự cố        : HTTPS tới api.example.com:443 timeout khoảng 6/10 lần
Mốc giờ      : 2026-12-08 09:30–09:35 UTC+07:00 (ví dụ giả định)
Client       : 192.0.2.10, interface eth0, VPN off
Đích         : 203.0.113.10:443, hostname api.example.com
Capture      : client-tcp443.pcap (được giữ trong kho nội bộ có kiểm soát)
Bộ lọc       : host 203.0.113.10 and tcp port 443
Kết quả      : Client phát SYN tại 09:31:12, 09:31:13, 09:31:15;
               không quan sát được SYN-ACK trong capture ở client.
Đối chứng    : Từ nguồn khác thấy bắt tay TCP thành công trong cùng khoảng giờ.
Kết luận tạm : TCP handshake không hoàn tất từ nguồn này tại thời điểm đo.
Chưa xác định: Lưu lượng bị rơi ở chiều đi, chiều về hay server không xử lý.
Bước tiếp    : Đối chiếu firewall log và capture phía đích đúng mốc thời gian.
```

**Chú ý:** Tất cả IP, thời điểm và tên miền trong ví dụ này là dữ liệu minh họa. Trong báo cáo thật, không đưa cookie, token, mật khẩu hay file capture chứa dữ liệu nhạy cảm vào kênh công khai.

## 11. Bài tập tự thực hành

**Bài 1 — Xác minh DNS:** Thu gói cho một truy vấn `dig` tới resolver thử nghiệm do bạn quản lý. Dùng Wireshark hoặc tshark ghi thời điểm, tên được hỏi, response code và địa chỉ trả về. Nếu không thấy gói, liệt kê ít nhất ba nguyên nhân có thể xảy ra trước khi thay đổi DNS.

**Bài 2 — So sánh hai đường TCP:** Trên hệ thống lab có quyền quản trị, thử kết nối TCP tới cổng dịch vụ đang nghe và cổng không có listener. Thu cả hai phiên. Xác định SYN, SYN-ACK, ACK hoặc RST và trình bày kết luận ở mức phù hợp: cổng không có listener thường nhận reset, nhưng có thể khác khi firewall/drop policy can thiệp.

**Bài 3 — Đọc trace HTTPS:** Tạo request HTTPS tới lab server. Dùng Wireshark tìm TCP handshake, TLS ClientHello và những thông tin handshake có thể thấy. Giải thích vì sao bạn không thể đọc HTTP response code trực tiếp từ dữ liệu ứng dụng HTTPS đã mã hóa, đồng thời chỉ ra vị trí cần lấy mã này (`curl`, reverse proxy hoặc application log).

**Bài 4 — Kiểm tra tính đầy đủ:** Từ cùng một flow, so sánh file capture có bộ lọc `tcp port 443` với file ghi được cả DNS + TCP/TLS của phép thử. Liệt kê ít nhất hai câu hỏi chẩn đoán không thể giải đáp chỉ bằng capture thứ nhất.

### Câu hỏi ôn tập nhanh

1. Trong `tshark`, `-f` và `-Y` khác nhau như thế nào? Vì sao đổi `tcp.analysis.retransmission` thành capture filter là sai?
2. Thấy SYN lặp ở client, không thấy SYN-ACK. Đã biết chính xác firewall nào chặn gói chưa?
3. Nếu Wireshark đánh dấu hàng chục retransmission, cần kiểm tra những yếu tố nào trước khi kết luận mạng mất gói?
4. Tại sao capture ở server có thể không thấy HTTP request của trình duyệt dù trình duyệt kết nối HTTPS thành công tới load balancer?

**Gợi ý đáp án:** (1) `-f` lọc lúc thu theo BPF, `-Y` lọc dữ liệu đã thu theo dissector Wireshark; (2) chưa, cần bằng chứng từ điểm khác/log; (3) capture drop, thời điểm, đường đi, offloading, out-of-order, congestion và đối chứng; (4) TLS có thể kết thúc ở load balancer, kết nối backend khác, hoặc backend chỉ thấy HTTP đã được proxy chuyển tiếp.

---

**Ghi nhớ:** Packet capture trả lời câu hỏi **“điểm đo này đã thấy gói nào, vào lúc nào, thuộc luồng gì?”**. Tcpdump thu gói hiệu quả, Wireshark giúp phân tích trực quan, tshark giúp lọc và trích bằng chứng có cấu trúc. Giá trị lớn nhất của bộ công cụ là giúp chuyển từ phỏng đoán sang kiểm tra giả thuyết theo DNS, IP/routing, TCP/UDP, TLS và HTTP, rồi xác minh sự cố bằng nhiều nguồn độc lập.
