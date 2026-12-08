# Dùng lọc hiển thị để tách cuộc hội thoại cần phân tích

## 1. Vấn đề thực tế: hàng nghìn gói tin nhưng chỉ cần một cuộc hội thoại

Một client `192.0.2.10` truy cập `https://api.example.com`. Người dùng thấy request thỉnh thoảng mất 12 giây rồi nhận `502 Bad Gateway`. Kỹ sư bắt gói trên máy client và thu được 40.000 frame: DNS, TCP tới nhiều API, kết nối HTTP/2 tồn tại trước đó, UDP/QUIC 443, traffic đồng bộ hệ thống và vài ICMP errors. Mở Wireshark, nhìn toàn bộ gói theo thứ tự thời gian rất dễ nhầm retransmission của dịch vụ khác là nguyên nhân API đang lỗi.

Phương pháp đúng là từ **mục tiêu nghiệp vụ và điểm bắt gói** khoanh về một **cuộc hội thoại mạng**, phân tích các packet thuộc cuộc hội thoại đó theo hai hướng, rồi **mở rộng về các conversation liên quan** khi cần. Bộ lọc hiển thị (*display filter*) giúp chuyển đổi giữa các góc nhìn mà không loại bỏ dữ liệu đã thu trong file gốc.

Bài thuộc chương **Phân tích Wireshark** của mô-đun **NETWORK_TROUBLESHOOTING**. Người học áp dụng tư duy điều tra theo trình tự triệu chứng → nguồn/đích/đường đi → DNS/IP/routing → TCP/UDP → TLS → HTTP/gRPC, dùng packet capture cùng log để tìm bằng chứng, **không thay firewall, timeout hoặc cấu hình dựa trên phỏng đoán**.

Sau bài, bạn có thể:

1. Phân biệt **endpoint, conversation, flow, TCP connection, HTTP/2 stream và gRPC RPC**, tránh lọc nhầm cấp độ.
2. Từ một file pcap/pcapng, tìm IP nguồn, IP đích, cổng, protocol và **conversation ID** bằng `Statistics → Conversations`, `Endpoints` và packet details.
3. Viết display filter hai chiều bằng `ip.src`/`ip.dst`, `tcp.srcport`/`tcp.dstport` hoặc `udp.*`; so sánh với `tcp.stream == N` và `udp.stream == N`.
4. Dùng **Follow TCP/UDP Stream**, tìm TCP SYN/RST/retransmission, so mốc thời gian, ghép DNS và TLS handshake; xác định giới hạn của giao thức mã hóa.
5. Không đánh đồng **một TCP connection** với **một HTTP request hoặc một gRPC stream** khi dùng HTTP/2 multiplexing; nhận biết QUIC có thể đổi đường/tuple.
6. Dùng `tshark -Y` để lọc offline, xuất trường cần thiết, kiểm tra số packet được hiển thị và ghi lại filter để người khác tái hiện.
7. Báo cáo kết luận với phạm vi capture, độ tin cậy, dữ kiện phản chứng và giới hạn quan sát (NAT, tunnel, capture mất gói, clock skew, offload).

> **Quy tắc quan trọng:** Một cuộc hội thoại mạng chỉ có ý nghĩa **trong ngữ cảnh điểm đo, giao thức, thời gian và cách định danh**. Lọc đúng `tcp.stream == 7` ở capture của client không có nghĩa `tcp.stream == 7` ở capture của proxy là cùng kết nối.

Trong bài, `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là các dải IP dành cho tài liệu. `api.example.com` là hostname minh họa. Lệnh chỉ chạy với bản capture hoặc điểm đo được tổ chức cho phép; không thu payload hay định danh người dùng ngoài phạm vi công việc.

## 2. “Cuộc hội thoại” ở tầng nào?

Từ *conversation* trong Wireshark có thể chỉ một trao đổi giữa **hai endpoint ở một tầng**. Một TCP connection sử dụng bốn giá trị IP/port ở một thời đoạn, cộng protocol TCP thành **5-tuple**; HTTP/2 có thể mang nhiều stream trong một TCP connection đó. Trong mạng NAT/proxy, một request nghiệp vụ có thể đi qua **nhiều TCP conversations**.

~~~text
Ứng dụng: GET https://api.example.com/orders/7
    |
    +-- DNS query và DNS response (thường là UDP flow riêng)
    |
    +-- TCP conversation C1: client → proxy :443
    |      TLS → HTTP/2 connection
    |         +-- HTTP/2 stream 1: GET /orders/7
    |         +-- HTTP/2 stream 3: GET /metrics
    |
    +-- TCP conversation C2: proxy → backend :8443
           TLS nội bộ → HTTP/1.1 hoặc HTTP/2

Một request nghiệp vụ có thể liên quan nhiều conversation.
Một conversation có thể chứa nhiều request nghiệp vụ.
~~~

### 2.1. Những định danh không được trộn

| Khái niệm | Định danh điển hình | Phạm vi | Bẫy thường gặp |
| --- | --- | --- | --- |
| Endpoint IP | `192.0.2.10` | Một địa chỉ trong capture | Một máy có nhiều IP, NAT đổi IP |
| Endpoint TCP/UDP | `192.0.2.10:53124` | IP + port ở một điểm đo | Source port động đổi theo phiên |
| IP conversation | Hai IP ở một thời điểm | L3, có thể nhiều protocol/port | Quá rộng khi máy mở nhiều kết nối |
| TCP conversation | Hai IP:port + TCP, theo trình tự/phiên | Một TCP connection được Wireshark nhận diện | 5-tuple có thể được tái sử dụng theo thời gian |
| UDP conversation | Hai IP:port + UDP | Một luồng trao đổi datagram theo góc nhìn dissector | Không có handshake để phân định phiên chuẩn như TCP |
| `tcp.stream` | Chỉ số `N` gán trong file bởi Wireshark | Một TCP stream/conversation đã được nhận diện | Không phải trường truyền trên dây |
| `udp.stream` | Chỉ số `N` nếu dissector/bản Wireshark hỗ trợ | UDP conversation trong file | Không bằng một giao dịch DNS hay QUIC connection duy nhất |
| HTTP/2 stream | HTTP/2 stream ID **trong một connection** | Một stream của HTTP/2 | Nhiều stream ID khác nhau trên cùng TCP connection |
| gRPC RPC | Method, metadata, stream/deadline, request ID | Một cuộc gọi RPC | Không đồng nhất với toàn TCP connection |
| QUIC connection | Connection IDs và trạng thái giao thức | Có thể vượt quá một 5-tuple khi migration | UDP source/destination tuple đổi không nhất thiết tạo kết nối QUIC mới |
| Application trace ID | Correlation/trace/request ID do các hệ thống tạo | Có thể xuyên proxy/backend | Không phải trường IP/TCP, có thể được reset/không truyền |

**Phạm vi chính của bài** là dùng display filter để tách một cuộc hội thoại TCP/UDP trong Wireshark, rồi chỉ ra lúc nào cần chuyển lên HTTP/2/gRPC hoặc sang nhiều đoạn đường mạng.

### 2.2. 5-tuple: bước trung gian thiết yếu

Giả sử một phiên TCP được quan sát:

~~~text
IP source:      192.0.2.10
TCP source:     53124
IP destination: 198.51.100.20
TCP dest:       443
Protocol:       TCP (6)

TCP reply:
198.51.100.20:443 → 192.0.2.10:53124
~~~

Đây là **hai hướng của cùng một TCP connection**. Khi chọn filter, cần cả chiều request và reply. Một filter chỉ `ip.src == 192.0.2.10` có thể ẩn packet SYN-ACK và mọi data server→client. Nếu mục tiêu là tìm “server có phản hồi không”, lọc một chiều là lỗi phân tích nghiêm trọng.

## 3. Display filter không phải capture filter

**Capture filter** sử dụng cú pháp pcap/BPF và hạn chế packet nào được giữ lúc thu. **Display filter** sử dụng cú pháp Wireshark, chỉ chọn những packet đã được thu để xem/phân tích.

~~~text
Capture filter (trước khi giữ file):
    host 192.0.2.10 and tcp port 443

Display filter (sau khi có file):
    ip.addr == 192.0.2.10 && tcp.port == 443
~~~

Đừng đưa `tcp.stream == 4` vào ô capture filter: `tcp.stream` là một trường phân tích Wireshark, **không phải** BPF capture syntax và không tồn tại như chỉ số trong TCP packet trên dây.

Nếu packet đã bị capture filter loại, bị mất do SPAN/collector drop hoặc bị cắt bởi snaplen, display filter **không thể phục hồi dữ liệu thiếu**. Khi đổi/clear display filter, chỉ có thể thấy lại packet **có trong capture gốc**.

Lưu ý khi dùng `tcpdump -r file 'tcp port 443'`: công cụ áp **cú pháp pcap-filter khi đọc file offline**, không biến cú pháp đó thành Wireshark display-filter language. TShark dùng `-Y` để lọc theo Wireshark display filter; hai hệ ngôn ngữ khác nhau.

## 4. Kịch bản xuyên suốt: bốn luồng bị trộn trong một trace

Giả định chỉ có bản ghi mô phỏng đã được phép sử dụng:

| Ký hiệu | Conversation | Vai trò | Triệu chứng |
| --- | --- | --- | --- |
| D1 | `192.0.2.10:59001 ↔ 203.0.113.53:53/UDP` | DNS của API | Query/response trước HTTPS |
| C1 | `192.0.2.10:53124 ↔ 198.51.100.20:443/TCP` | Client↔front-end HTTPS | Một request chậm |
| C2 | `192.0.2.10:53125 ↔ 198.51.100.20:443/TCP` | Kết nối HTTPS song song | Request khác bình thường |
| Q1 | `192.0.2.10:53130 ↔ 198.51.100.20:443/UDP` | Thử QUIC/HTTP3 | Fallback sang HTTP/2 |
| B1 | `198.51.100.50:40001 ↔ 203.0.113.20:8443/TCP` | Proxy↔backend (nếu bắt tại backend) | Upstream connect/reset |

Trong capture ở máy client, có thể chỉ thấy **D1, C1, C2, Q1**, không thấy B1 vì B1 là kết nối mới giữa proxy và backend. Kết quả Wireshark của **mỗi file** có thể gán chỉ số stream khác nhau, ví dụ C1 là `tcp.stream == 3` và C2 là `tcp.stream == 4`. **Đây là ví dụ, không được suy số stream từ IP/port trước khi mở file thật.**

### Câu hỏi chẩn đoán nên đặt trước khi lọc

- Người dùng lỗi trên **request nào, khi nào, hostname nào**? DNS vừa phân giải IP nào?
- Client kết nối **IP/port/protocol** nào, có HTTP/3 QUIC hoặc forward proxy không?
- Có **nhiều TCP connections cùng IP và destination port** không?
- Gói SYN, SYN-ACK, TLS ClientHello, HTTP request/response (nếu decode được) nằm trong conversation nào?
- Packet loss/retransmission và TCP RST xảy ra ở conversation nào?
- Nếu proxy báo `502`, cần capture proxy→backend ở **điểm thứ hai** không?

Một filter đúng về cú pháp nhưng không trả lời được câu hỏi nghiệp vụ vẫn là một filter **không đủ hữu ích**.

## 5. Bước 1: xác định điểm đo và mở đúng file

Trước khi dùng filter, ghi:

1. **Điểm capture:** client, DNS resolver, VPN interface, firewall, proxy, backend, Kubernetes pod/veth hay node underlay.
2. **Thời gian và timezone:** lúc bắt, lúc user thấy lỗi, độ lệch đồng hồ giữa các thiết bị.
3. **Traffic thực sự có thể nhìn thấy:** IPv4/IPv6, inner/outer VPN, trước hay sau NAT, TCP hay UDP, Ethernet hay Linux cooked capture.
4. **Chất lượng file:** số captured packets, số interface, snaplen, capture drop counters, thời gian bắt, packet có bị truncate không.
5. **Phạm vi bảo mật:** file có chứa dữ liệu người dùng, token, URL, địa chỉ nội bộ hay không; được phép chia sẻ đến đâu.

Trong Wireshark, mở pcap/pcapng theo quy trình của tổ chức. Trước tiên **clear Display Filter** để xem tổng thể. Thanh Display Filter thường nằm phía trên packet list; đừng nhầm với ô Capture Filter của Capture Options.

### 5.1. Ba con số nên ghi ngay

| Thông tin | Mục đích |
| --- | --- |
| Tổng số frame đã capture | Biết tập dữ liệu gốc lớn bao nhiêu |
| Số frame đang display | Biết filter hiện tại che bớt bao nhiêu |
| Số packet bị drop/truncated nếu có telemetry | Không nhầm thiếu packet trong file với mạng thật không gửi |

Tùy phiên bản, status bar có thể hiển thị `Packets`/`Displayed`/`Marked` hoặc thuật ngữ tương ứng. Nếu số displayed=0, kiểm tra filter, field, điểm capture và giao thức, **đừng lập tức kết luận không có traffic**.

### 5.2. IP trong packet details có thể không giống hostname

DNS A/AAAA, CDN, VPN, NAT, load balancer và forward proxy làm hostname, IP đích của client và IP backend khác nhau. Nếu biết hostname `api.example.com` nhưng capture chứa peer `198.51.100.20`, phải xác minh bằng DNS/client telemetry trước khi áp `ip.addr`. Không chọn nhầm DNS server IP thành server API.

## 6. Bước 2: dùng Statistics → Conversations và Endpoints

Trong Wireshark, vào **Statistics → Conversations** để xem các cuộc hội thoại theo tầng/giao thức phù hợp (ví dụ TCP, UDP, IPv4/IPv6, Ethernet). Bảng có thể cung cấp địa chỉ/port ở hai đầu, packet/byte counts, thời điểm bắt đầu và duration; giao diện/cột thay đổi tùy phiên bản và loại protocol.

### 6.1. Quy trình chọn từ bảng Conversations

1. Chọn tab **TCP** nếu mục tiêu là TCP/TLS/HTTP/2, hoặc **UDP** nếu nghi DNS/QUIC.
2. Tìm **cặp địa chỉ và cổng** trùng source/destination đã xác định; kiểm tra cả hai hướng.
3. Dùng thời điểm bắt đầu, số packet/bytes và duration để phân biệt **hai kết nối khác nhau cùng server:443**.
4. Khi có tùy chọn trong menu của dòng, chọn **Apply as Filter** hoặc **Prepare as Filter** theo phiên bản; xác nhận filter được tạo là **hai chiều** và đúng protocol/port.
5. Nếu giao diện hỗ trợ **Limit to display filter**, chỉ dùng khi hiểu tập đang giới hạn; kiểm tra lại sau khi clear filter để không vô tình bỏ một conversation khác.
6. Đọc filter hiện trên thanh Display Filter rồi mới phân tích tiếp; không chỉ ghi “đã click conversation”.

**Lưu ý:** Danh sách Conversations được dựng từ **packet đã capture**; nếu capture thiếu SYN đầu hoặc chỉ có một chiều, nó vẫn có thể liệt kê một cuộc trao đổi từ những packet còn lại, nhưng không chứng minh handshake thành công hoặc hai chiều thật đều có trong file.

### 6.2. Endpoints khác Conversations ở đâu?

**Statistics → Endpoints** giúp xem **những IP/MAC/transport endpoints nào** xuất hiện và lượng traffic theo endpoint. Một máy `192.0.2.10` có thể giao tiếp với nhiều dịch vụ; nhìn tổng số bytes của endpoint không nói lỗi nằm ở TCP connection nào. Sử dụng Endpoints để **tìm ứng viên**, rồi chuyển sang Conversations hoặc packet details để chọn cặp endpoint và port chính xác.

| Công cụ | Trả lời tốt | Không đủ để chứng minh |
| --- | --- | --- |
| Endpoints | Máy/IP/port nào xuất hiện, lượng traffic bao nhiêu? | Một request cụ thể bị lỗi ở đâu |
| Conversations | Những cặp endpoint nào trao đổi và trong khoảng nào? | TLS/app request tương ứng đã thành công |
| Follow TCP/UDP Stream | Nội dung/chuỗi trao đổi được Wireshark ghép cho một stream | Mọi packet liên quan ngoài stream, ví dụ DNS/ICMP |
| Display Filter | Những packet nào thỏa điều kiện đã chọn? | Packet bị bỏ khi capture có từng tồn tại hay không |
| I/O Graphs / Flow Graph | Biến thiên lưu lượng và hướng trao đổi theo thời gian | Nguyên nhân cuối cùng nếu thiếu correlation/log |

### 6.3. Đừng chỉ chọn conversation lớn nhất

Conversation có nhiều bytes nhất có thể là tải file **đang thành công**, trong khi lỗi nằm ở kết nối chỉ có ba SYN lặp rồi timeout. Conversation có nhiều packets có thể là telemetry/background. Phải ưu tiên **đúng client, đúng remote IP/port, đúng thời điểm và đúng thao tác lỗi** thay vì xếp hạng theo bytes.

## 7. Bước 3: viết display filter hai chiều bằng 5-tuple

### 7.1. Lọc nhanh theo hai endpoint

~~~text
ip.addr == 192.0.2.10 && ip.addr == 198.51.100.20
~~~

Biểu thức có thể hữu ích để khoanh **packet IPv4 chứa cả hai địa chỉ** trong vùng Wireshark giải mã. Nó vẫn bao gồm **nhiều TCP/UDP connections** giữa cùng hai IP, và với encapsulation/quoted packet có thể có nhiều lớp IP trong một frame. Không dùng nó như chứng minh một TCP connection duy nhất.

Thêm TCP port:

~~~text
(ip.addr == 192.0.2.10) &&
(ip.addr == 198.51.100.20) &&
(tcp.port == 443)
~~~

Vẫn còn cả C1 port 53124 và C2 port 53125. Muốn chọn đúng **một kết nối**, xét source port.

### 7.2. Biểu thức hai hướng rõ ràng

~~~text
(
  ip.src == 192.0.2.10 &&
  tcp.srcport == 53124 &&
  ip.dst == 198.51.100.20 &&
  tcp.dstport == 443
) ||
(
  ip.src == 198.51.100.20 &&
  tcp.srcport == 443 &&
  ip.dst == 192.0.2.10 &&
  tcp.dstport == 53124
)
~~~

Biểu thức trên **chọn cả client→server lẫn server→client** cho 4-tuple TCP trong file. Khi file có nhiều packet chứa các lớp IP lồng/ICMP quotes, diễn giải vẫn phải xét dissector/packet details. Nếu cùng 4-tuple được dùng lại sau một thời gian, biểu thức có thể bao gồm **nhiều lần kết nối**; lúc đó `tcp.stream == N` và cửa sổ thời gian phù hợp hơn.

**Cảnh báo:** Nếu chỉ viết `tcp.srcport == 53124`, bạn loại phản hồi có `tcp.dstport == 53124`. Nếu chỉ viết `tcp.dstport == 443`, bạn thường chỉ giữ chiều client→server. Khi xem handshake, lỗi timeout hoặc retransmission, thiếu chiều đối ứng làm phân tích sai.

### 7.3. Lọc UDP conversation

Ví dụ QUIC candidate Q1:

~~~text
(
  ip.src == 192.0.2.10 &&
  udp.srcport == 53130 &&
  ip.dst == 198.51.100.20 &&
  udp.dstport == 443
) ||
(
  ip.src == 198.51.100.20 &&
  udp.srcport == 443 &&
  ip.dst == 192.0.2.10 &&
  udp.dstport == 53130
)
~~~

UDP không có TCP SYN/ACK/FIN handshake; một UDP 4-tuple có thể được tái sử dụng cho nhiều giao dịch. Với DNS, cùng UDP source port và resolver IP có thể chứa nhiều query IDs; với QUIC, 5-tuple có thể thay đổi khi connection migration. Vì vậy filter theo tuple là **khởi điểm**, chưa hẳn là định danh một phiên ứng dụng đầy đủ.

### 7.4. IPv6

~~~text
(ipv6.addr == 2001:db8::10) &&
(ipv6.addr == 2001:db8::20) &&
(tcp.port == 443)
~~~

`ip.addr` là trường **IPv4**, không tự match `ipv6.addr`. Nếu client dual-stack, phân tích mỗi đường A/AAAA theo địa chỉ thật. Với NAT64/proxy dual-stack, hai chặng có thể khác IP family; không ép cùng một filter IPv6 vào capture backend IPv4.

## 8. Bước 4: dùng `tcp.stream == N` để chọn đúng connection

Wireshark thường gán số **TCP stream index** cho các connection được nhận diện trong **capture hiện tại**. Sau khi xác định một packet thuộc C1:

1. Chọn packet trong Packet List (tốt nhất packet nằm sát thời điểm/request lỗi).
2. Mở **Packet Details → Transmission Control Protocol**.
3. Tìm mục **Stream index** nếu bản Wireshark hiển thị, hoặc dùng **Analyze → Follow → TCP Stream** (đường menu có thể thay đổi).
4. Wireshark có thể điền display filter dạng `tcp.stream == N`; xác nhận chỉ số thật trong file.
5. Đối chiếu **source/destination IP/port và timestamp** với request cần phân tích trước khi kết luận.

Ví dụ giả định C1 được gán index 3:

~~~text
tcp.stream == 3
~~~

Nếu C2 index 4:

~~~text
tcp.stream == 4
~~~

Đây là cách gọn hơn nhiều so với biểu thức 5-tuple dài khi phân tích **một TCP connection đã xác định**. Nhưng cần nhớ:

- Chỉ số **không nằm trên dây**, chỉ do dissector gán trong file/phiên phân tích.
- Khi export subset, merge traces, bắt lại hoặc mở file khác, stream index **có thể đổi**.
- Một TCP connection có thể chứa **rất nhiều HTTP/2 streams**, request HTTP/1.1 keep-alive hoặc gRPC RPCs.
- TCP stream chỉ bao gồm **packet thuộc TCP connection đó**; DNS, ICMP error và các connection proxy/backend khác không được tự thêm.
- Nếu capture thiếu đoạn đầu, Wireshark vẫn có thể gán stream cho traffic đang quan sát, nhưng không chứng minh TCP three-way handshake đã được thu.

### 8.1. Xác minh filter stream đúng

Đừng dừng ở `tcp.stream == 3` hiển thị 500 packets. Kiểm một vài packet đầu/giữa/cuối:

~~~text
Stream index: 3 (giả định)
Endpoint A: 192.0.2.10:53124
Endpoint B: 198.51.100.20:443
Start time: 10:15:01.125 +07:00 (giả định)
End/last seen: 10:15:15.947 +07:00
Protocol: TCP; payload thường là TLS
User request time: 10:15:03 ± clock uncertainty
~~~

Nếu thời gian người dùng lỗi nằm ngoài cửa sổ này, có thể đã chọn nhầm stream dù địa chỉ/port giống. Định danh sự cố phải dùng **tổ hợp endpoint + time window + trace/application evidence**.

### 8.2. Lọc lỗi trong đúng TCP stream

~~~text
tcp.stream == 3 && tcp.flags.syn == 1
tcp.stream == 3 && tcp.flags.reset == 1
tcp.stream == 3 && tcp.analysis.retransmission
tcp.stream == 3 && tcp.analysis.duplicate_ack
tcp.stream == 3 && tcp.len > 0
~~~

Các biểu thức giúp đặt câu hỏi lần lượt: handshake, reset, truyền lại, ACK và data. Khi lọc chỉ packet lỗi, **mốc thời gian giữa các packet hiển thị có thể bỏ qua các packet khác**. Để hiểu nguyên nhân, quay lại `tcp.stream == 3` đầy đủ rồi xem các frame kề thời điểm lỗi.

### 8.3. Phân biệt gói TCP RST với kết thúc bình thường

~~~text
tcp.stream == 3 && tcp.flags.reset == 1
tcp.stream == 3 && tcp.flags.fin == 1
~~~

Một RST có thể do client, server, proxy, firewall hoặc stack; xác định IP/MAC nguồn tại **điểm đo**, sequence/ack và log hai đầu, không quy nguyên nhân chỉ dựa vào một bit RST. FIN là tín hiệu đóng theo TCP, **không chứng minh HTTP/gRPC request nghiệp vụ đã hoàn tất**.

## 9. Follow TCP Stream: tái hiện hai chiều chứ không chỉ lọc packet

**Follow TCP Stream** giúp xem chuỗi bytes của một TCP connection ở hai hướng theo những chế độ mà Wireshark hỗ trợ. Nó thường giúp chọn stream filter tự động, quan sát request/response plaintext hoặc handshake/protocol fragments nếu có thể đọc được.

Quy trình:

1. Bảo đảm packet chọn thuộc **đúng TCP connection**.
2. Chọn **Follow → TCP Stream** (qua menu Analyze hoặc menu ngữ cảnh tương ứng).
3. Xem endpoints và stream ID; kiểm tra cả hai hướng và thời gian.
4. Nếu nội dung là TLS ciphertext, không suy “không có HTTP” từ text khó đọc.
5. Quay lại Packet List với `tcp.stream == N` và kiểm tra TCP flags/timings.
6. Lưu **filter string** và frame numbers thay vì chỉ screenshot nội dung payload nhạy cảm.

### 9.1. Follow stream không tự giải quyết các câu hỏi sau

| Điều muốn biết | Vì sao Follow TCP Stream không đủ? | Nguồn bổ sung |
| --- | --- | --- |
| Hostname được phân giải ra IP nào? | DNS là conversation khác | DNS packets, resolver logs |
| Chặng nào drop ICMP PTB? | ICMP không ở TCP stream | Capture phù hợp ở tunnel/router |
| HTTP status của HTTPS? | TLS mã hóa | Log tại TLS termination hoặc telemetry hợp lệ |
| Request nào trong HTTP/2 bị lỗi? | Một TCP stream có nhiều HTTP/2 streams | HTTP/2 dissector/tracing nếu decode được |
| Vì sao upstream bị 502? | Client↔proxy khác proxy↔backend | Proxy access/error log, upstream capture |
| TCP RST từ firewall hay server? | IP/packet đơn lẻ chưa chắc đủ | Capture hai đầu, firewall counters/logs |

Không xuất plaintext application data ra kênh công cộng chỉ vì Follow Stream hiển thị được. Những cuộc hội thoại nội bộ có thể chứa Authorization, session cookie, PII và dữ liệu người dùng.

## 10. UDP stream: thuận tiện nhưng không phải session chắc chắn

Với DNS hoặc QUIC candidate, Wireshark/TShark có thể gán **UDP stream index** khi hỗ trợ. Ví dụ:

~~~text
udp.stream == 2
~~~

**Ý nghĩa:** chọn các UDP datagrams thuộc một conversation theo cách Wireshark nhận diện trong file. Không có handshake giống TCP để nói chính xác một UDP stream là một “kết nối” ứng dụng.

### 10.1. DNS: cần ghép transaction ID, tên và thời gian

Giả sử UDP conversation D1 chứa ba DNS requests tới cùng resolver. Khi lọc:

~~~text
udp.stream == 2
~~~

bạn có thể thấy **nhiều cặp request/response**, không phải chỉ một `api.example.com`.

Thêm lọc:

~~~text
dns
dns.qry.name == "api.example.com"
dns.flags.rcode == 3
~~~

`dns.id` là transaction ID trong DNS message; có thể hỗ trợ ghép request/reply **khi xét thêm 5-tuple, thời gian, loại query và resolver**. Một ID 16-bit có thể được tái sử dụng hoặc trùng giữa những conversation khác, nên `dns.id == N` **không** là định danh duy nhất toàn capture.

Nếu ứng dụng dùng DNS-over-HTTPS, DNS-over-TLS, cache nội bộ hoặc proxy, không có packet `dns` plaintext trong pcap **chưa chứng minh không có phân giải tên**. Trước khi lọc DNS, xác định resolver và giao thức thật từ host/app/network context.

### 10.2. QUIC/HTTP3: UDP 5-tuple có thể đổi

QUIC sử dụng UDP, nhưng connection có thể được nhận diện bằng **connection IDs** và trạng thái protocol, không chỉ source/destination IP:port. Khi network migration hoặc NAT rebinding xảy ra, 5-tuple có thể thay đổi trong khi QUIC connection vẫn được duy trì theo thiết kế. Một filter `udp.stream == N` hoặc tuple cũ có thể bỏ các packet sau đó.

~~~text
Trước NAT rebinding:
  Client 192.0.2.10:53130 → 198.51.100.20:443/UDP

Sau thay đổi đường/source port:
  Client 192.0.2.10:54002 → 198.51.100.20:443/UDP

Có thể cùng QUIC connection ở tầng protocol,
nhưng không còn cùng 5-tuple.
~~~

Trong Wireshark, dùng `quic` khi dissector nhận diện, xem các **connection ID fields** mà phiên bản hỗ trợ và đối chiếu qlog/telemetry endpoint nếu có. QUIC encryption, header protection, connection ID rotation/zero-length CID và short headers có thể giới hạn khả năng ghép chỉ từ pcap. Không tuyên bố có một QUIC connection duy nhất chỉ vì hai UDP flows cùng địa chỉ server.

## 11. HTTP/1.1, HTTP/2 và gRPC: đúng connection chưa chắc đúng request

### 11.1. HTTP/1.1 giữ kết nối (keep-alive)

Một TCP connection có thể phục vụ nhiều request **tuần tự** qua HTTP/1.1 keep-alive:

~~~text
tcp.stream == 3
   GET /health    → HTTP 200
   GET /orders/7  → HTTP 502
   GET /metrics   → HTTP 200
~~~

Trong HTTP **plaintext được decode**, có thể dùng:

~~~text
tcp.stream == 3 && http.request
tcp.stream == 3 && http.request.uri contains "/orders"
tcp.stream == 3 && http.response.code >= 500
~~~

Với HTTPS/TLS mã hóa, `http.response.code` **thường không hiện** trong pcap nếu không có khả năng giải mã hợp lệ; hãy dùng proxy/application access logs và request ID. Một `tcp.stream` chứa TLS application data không tự cho bạn biết request nào sinh HTTP 502.

### 11.2. HTTP/2 multiplexing

HTTP/2 cho phép **nhiều streams** đồng thời trên cùng TCP connection:

~~~text
TCP connection tcp.stream == 3
    |
    +-- HTTP/2 stream ID 1: GET /orders/7
    +-- HTTP/2 stream ID 3: GET /profile
    +-- HTTP/2 stream ID 5: gRPC /package.Service/Method
~~~

Nếu Wireshark đã giải mã HTTP/2 (plaintext h2c hoặc hợp pháp có metadata giải mã), có thể thêm display filter theo **HTTP/2 stream ID**:

~~~text
tcp.stream == 3 && http2.streamid == 1
~~~

Những điểm phải lưu ý:

- `http2.streamid` chỉ có nghĩa **trong HTTP/2 connection**; không dùng `http2.streamid == 1` một mình để tìm duy nhất một request trong toàn file.
- Một TCP stream có thể chứa nhiều HTTP/2 stream IDs; lọc `tcp.stream == 3` quá rộng cho một RPC cụ thể.
- Một HTTP/2 stream có thể gồm HEADERS, DATA, trailers và các frames điều khiển khác; cần xem toàn chuỗi, không chỉ HEADERS đầu.
- Nếu TLS mã hóa mà không thể decode, trường `http2.streamid` có thể không xuất hiện. Không tự suy protocol không sử dụng HTTP/2.
- HTTP/2 connection cấp TCP có flow control và TCP retransmissions **ảnh hưởng nhiều streams**, nên cần xem cả connection khi phân tích latency.

### 11.3. gRPC và trailers

gRPC native thường dùng HTTP/2. Một RPC có thể có HTTP response status 200 nhưng **`grpc-status` ở trailers là lỗi**, hoặc kết nối bị reset trước khi trailers được gửi. Khi có khả năng decode hợp lệ, đối chiếu HTTP/2 stream ID, path `/package.Service/Method`, metadata, DATA/END_STREAM/trailers và `grpc-status`.

Nếu nội dung mã hóa, thu **request ID, RPC method, deadline, final gRPC status** từ telemetry của client/gateway/backend thay vì khẳng định packet dump phải thấy mọi trạng thái. Không thu session secrets hoặc private keys vượt quyền để giải mã.

### 11.4. HTTP/3

HTTP/3 streams nằm trong **QUIC connection**, không phải TCP stream. `tcp.stream` không giúp phân biệt HTTP/3 requests. Cần dùng khả năng dissector QUIC/HTTP3 theo phiên bản Wireshark, connection IDs và endpoint telemetry. Một số thông tin có thể được mã hóa nên không hiện trong file dù UDP datagram đã capture đầy đủ.

## 12. Ghép từ DNS sang TCP/TLS mà không trộn conversation

Khi người dùng nói “lỗi truy cập bằng tên”, một TCP stream có thể chỉ là **đoạn sau khi DNS đã hoàn tất**.

~~~text
T0: Client hỏi A/AAAA api.example.com (DNS D1)
T1: Resolver trả 198.51.100.20
T2: Client mở TCP 192.0.2.10:53124 ↔ 198.51.100.20:443 (C1)
T3: Client gửi TLS ClientHello/SNI
T4: Client/Server trao đổi TLS application data
T5: API client nhận HTTP 502 (từ telemetry)
~~~

### 12.1. Các display filter lần lượt

~~~text
dns
dns.qry.name == "api.example.com"
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.stream == 3
tcp.stream == 3 && tls.handshake.type == 1
~~~

`tls.handshake.type == 1` thường chọn **ClientHello được nhận diện**; TLS 1.3 mã hóa nhiều phần handshake về sau. Tên SNI (nếu có và được Wireshark decode) có thể hỗ trợ đối chiếu hostname:

~~~text
tls.handshake.extensions_server_name == "api.example.com"
~~~

**Không đánh đồng DNS name với SNI hoặc HTTP Host.** Client có thể dùng IP cache, proxy, IP literal, domain fronting (theo hệ thống), hoặc TLS không gửi SNI trong một số hoàn cảnh. HTTP authority có thể khác SNI/host sau proxy, và trong HTTPS thường không đọc được từ pcap nếu mã hóa.

### 12.2. Không thấy DNS trong file có nhiều cách giải thích

- DNS đã xảy ra **trước khi bắt** và nằm trong cache.
- Query đi qua **local stub/loopback** không được interface đang bắt nhìn thấy.
- Ứng dụng dùng **DoH/DoT** hoặc forward proxy; DNS resolver ở nơi khác.
- Capture filter đã loại UDP/TCP 53.
- Tên được ánh xạ tĩnh/trong process theo thiết kế.
- Bản capture có packet drops hoặc thời gian không phủ lần lookup.

Kết luận hợp lệ là **“không quan sát được DNS trong phạm vi capture này”**, không phải “client không phân giải tên”.

## 13. Phân tích kết nối TCP theo dòng thời gian

Trong một TCP stream được chọn, đọc tuần tự:

1. SYN từ client và SYN-ACK từ server có thực sự được capture không?
2. ACK hoàn tất handshake? Có SYN retransmissions, RST hoặc ICMP unreachable?
3. TLS ClientHello/ServerHello xuất hiện lúc nào, có TLS alert rõ không?
4. Có data/ACK trao đổi hai chiều hay một phía chỉ retransmit?
5. Cửa sổ TCP, zero-window, out-of-order hoặc packet capture loss có ảnh hưởng không?
6. FIN/RST xuất hiện trước hay sau khi user/app báo lỗi?

### 13.1. Bộ lọc theo TCP flags và phân tích chuyên gia

~~~text
tcp.stream == 3 && tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.stream == 3 && tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.stream == 3 && tcp.flags.reset == 1
tcp.stream == 3 && tcp.flags.fin == 1
tcp.stream == 3 && tcp.analysis.retransmission
tcp.stream == 3 && tcp.analysis.fast_retransmission
tcp.stream == 3 && tcp.analysis.duplicate_ack
tcp.stream == 3 && tcp.analysis.zero_window
~~~

Wireshark Expert/TCP Analysis là **heuristic từ các packet đang có**, không phải cờ retransmission có sẵn trong TCP header. Packet bị mất bởi SPAN/collector, capture chỉ một hướng, out-of-order hoặc hardware offload có thể làm các biểu hiện này sai lệch.

### 13.2. Ví dụ timeline mô phỏng

| Thời điểm (s) | Hướng | Quan sát | Diễn giải tạm |
| ---: | --- | --- | --- |
| 0.000 | C→S | SYN seq=x | Client bắt đầu TCP connection |
| 0.018 | S→C | SYN-ACK seq=y ack=x+1 | Server/edge phản hồi tại điểm đo |
| 0.019 | C→S | ACK | Three-way handshake có vẻ hoàn tất |
| 0.024 | C→S | TLS ClientHello | Client bắt đầu TLS |
| 0.044 | S→C | TLS handshake data | Server phản hồi; chưa chứng minh TLS hoàn tất |
| 0.080 | C→S | Encrypted application data | Có data sau handshake theo dissector |
| 5.500 | S→C | RST hoặc không còn reply | Cần xác định nguồn RST/timeout |

Đây là **dữ liệu minh họa**, không phải trace thật. Một khoảng trống năm giây không tự chứng minh packet loss: server có thể đang xử lý, app chờ DB, proxy giữ request, hoặc capture không đủ. Ghép timestamp với proxy/backend log và request ID.

### 13.3. Đừng đọc thời gian của displayed packets như toàn bộ traffic

Trường như `frame.time_relative` thường tính từ mốc của **file capture**, không tự động từ đầu cuộc hội thoại. Khi chỉ display những packet retransmission, “delta between displayed packets” có thể bỏ qua nhiều packet khác không match. Nếu cần phân tích RTT và khoảng chờ trong đúng conversation, xem **đầy đủ `tcp.stream == N`**, chọn các frame mốc và dùng Wireshark time references/graphs theo phiên bản cài đặt.

## 14. Lọc ICMP và các sự kiện *ngoài* conversation

Một trong những bẫy lớn nhất là nghĩ mọi packet giải thích lỗi TCP phải thuộc TCP stream:

~~~text
Client ── TCP segment lớn, DF ──► router MTU nhỏ
Client ◄── ICMPv4 fragmentation needed ── router
~~~

ICMP packet **không nằm trong `tcp.stream == N`**. Nó có source IP của router, destination IP của client hoặc tunnel gateway và phần *quoted original packet* để bên nhận biết flow gây lỗi.

Hãy tạm **clear stream filter** rồi dùng:

~~~text
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
icmp || icmpv6
~~~

Trong trường hợp TCP timeout, còn cần tìm ICMP destination unreachable hoặc packet too big theo loại giao thức thực tế. Display filter có thể dùng trường IP/ICMP quote nếu dissector hỗ trợ, nhưng không phải mọi ICMP error sẽ có **IP src/dst giống TCP flow ở header ngoài**. Đối chiếu phần quoted packet, router IP và timeline.

**Nếu capture filter ban đầu chỉ cho TCP 443**, ICMP có thể đã không được lưu; không thể tìm lại bằng display filter. Phải lên kế hoạch capture bổ sung có phạm vi hợp lệ ở đúng điểm nhận ICMP.

## 15. NAT và reverse proxy: một request, nhiều cuộc hội thoại độc lập

### 15.1. Trước và sau NAT

~~~text
Điểm A: phía client
  192.0.2.10:53124  → 198.51.100.20:443

LB/NAT dịch địa chỉ/port

Điểm B: phía backend
  198.51.100.50:40001 → 203.0.113.20:8443
~~~

Filter `tcp.stream == 3` tại điểm A không liên hệ trực tiếp với `tcp.stream == 3` tại điểm B. TCP sequence/ports có thể khác do proxy terminate connection; nếu chỉ NAT, mapping IP/port vẫn khác và nguồn capture/stream index không đồng bộ.

Để ghép, dùng:

- Thời điểm giao dịch trong cửa sổ đã đồng bộ clock.
- Mapping NAT/LB (pre/post source/dest IP:port) nếu có.
- Proxy upstream address, route/backend ID và request ID.
- TLS SNI/HTTP Host/path ở các điểm terminate phù hợp nếu được phép.
- Packet/application logs hai phía và sự tương ứng về request/response timing.

**Không lấy `X-Forwarded-For` làm IP source packet**. Đây là metadata HTTP có thể chứa địa chỉ client gốc do proxy khai báo; capture tại backend vẫn thấy IP thực của proxy/SNAT ở tầng IP.

### 15.2. Reverse proxy tạo TCP connection mới

Khi reverse proxy terminate TLS ở frontend rồi mở HTTP/TLS connection tới backend, C1 và B1 là **hai TCP conversations riêng**. HTTP status `502` có thể do proxy tạo khi **B1 connect refused**; bản capture client chỉ có encrypted HTTP response từ proxy, không có B1 SYN/RST. Muốn xác minh phải đọc log proxy và/hoặc capture upstream ở đúng điểm.

**Cùng một request ID** ở edge/backend có ích, nhưng proxy retry có thể tạo nhiều upstream attempts/streams; một client request có thể tương ứng **nhiều backend conversations**. Không giả định quan hệ một-một.

## 16. Kubernetes, service mesh và VPN: tìm đúng lớp IP

Trong cụm Kubernetes có overlay, có thể có hai lớp:

~~~text
Inner pod-to-pod flow:
  Pod A 10.x.x.x:port → Pod B 10.y.y.y:port
       |
       v
Outer node-to-node flow:
  Node A IP → Node B IP, VXLAN/Geneve/IPsec/WireGuard
~~~

Capture trên pod `eth0` có thể thấy **inner TCP/UDP conversation** và stream indices của nó. Capture trên node physical interface có thể chỉ thấy **outer UDP packets giữa node IP**; `ip.addr == POD_IP` không match nếu chỉ outer headers được dissection tại điểm đó hoặc inner packet mã hóa.

### 16.1. Ma trận điểm quan sát

| Điểm bắt | Có thể thấy | Filter nên khởi đầu |
| --- | --- | --- |
| Pod/container network namespace | App/pod IP, TCP/UDP inner | IP/port của service được app kết nối thực |
| Host bridge/veth | Pod traffic trước/sau NAT tùy vị trí | Pod IP và port đã xác minh ở hook |
| Node physical NIC | Outer overlay/VPN hoặc host traffic | Node/VTEP peer IP, UDP tunnel port thực |
| Service mesh sidecar | Inbound/outbound proxy connections, mTLS | Sidecar upstream/downstream IP/port theo logs |
| Ingress/API gateway | Client→ingress và gateway→backend có thể là hai connections | Hai 5-tuples/stream indices riêng |
| VPN `wg0` | Inner IP sau/ trước đóng gói | Inner source/dest |
| VPN underlay `eth0` | Outer UDP peer IP/port | Peer address và port thực, ICMP nếu cần |

Không suy từ tên interface `eth0` rằng đó luôn là NIC vật lý; pod `eth0` và node `eth0` là các network namespaces khác nhau. Nếu capture không có IP mong đợi, kiểm tra **lớp encapsulation và vị trí capture** trước khi nói traffic biến mất.

### 16.2. Các bước đọc-only để lấy ngữ cảnh

~~~bash
# Linux ở đúng host/namespace được phép
ip -br addr
ip -4 route
ip -6 route
ss -tn

# Kubernetes: chỉ đọc vị trí pod/service/endpoint
kubectl get pods -n demo -o wide
kubectl get svc -n demo
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api
~~~

Những lệnh trên **không tự tạo Wireshark conversation ID**. Chúng giúp xác định IP/port/namespace thật để viết display filter và chọn điểm bắt. Nếu không có quyền hoặc lệnh trong container tối giản không tồn tại, dùng telemetry được phép thay vì tự cấp quyền `privileged`.

## 17. TShark: phân tích conversation bằng dòng lệnh

TShark dùng Wireshark display filter ở tùy chọn `-Y`. Có thể đọc file pcap/pcapng ngoại tuyến để ghi lại các bước phân tích chính xác, phù hợp điều tra theo nhóm.

### 17.1. Xuất các packet trong một TCP stream

~~~bash
# Đọc pcap đã được phép lưu; N=3 chỉ là ví dụ trong file cụ thể.
tshark -r /secure/approved/incident.pcapng \
  -Y 'tcp.stream == 3' \
  -T fields \
  -e frame.number \
  -e frame.time_relative \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.flags -e tcp.seq -e tcp.ack -e tcp.len
~~~

Kết quả có thể dùng để đối chiếu frame numbers và directions. `frame.time_relative` phụ thuộc mốc đầu **file**, không phải luôn mốc đầu **stream**. Việc xuất field từ pcap mã hóa không tự cho HTTP status.

### 17.2. Lọc SYN/RST/retransmission của đúng connection

~~~bash
tshark -r /secure/approved/incident.pcapng \
  -Y 'tcp.stream == 3 && (tcp.flags.syn == 1 || tcp.flags.reset == 1 || tcp.analysis.retransmission)' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e ip.src -e ip.dst -e tcp.flags -e tcp.seq -e tcp.ack
~~~

Đây là các **frame mốc** để mở lại trong Wireshark. Không thể suy mất packet thật chỉ từ output các frame đã lọc; cần xem packets liền kề, dữ liệu chiều đối ứng và capture loss.

### 17.3. Lọc UDP conversation, DNS và QUIC candidate

~~~bash
# Khi bản TShark hỗ trợ udp.stream
tshark -r /secure/approved/incident.pcapng \
  -Y 'udp.stream == 2' \
  -T fields -e frame.number -e frame.time_relative \
  -e ip.src -e udp.srcport -e ip.dst -e udp.dstport

# Lọc DNS query tên cụ thể nếu DNS plaintext được decode
tshark -r /secure/approved/incident.pcapng \
  -Y 'dns.qry.name == "api.example.com"' \
  -T fields -e frame.number -e dns.id \
  -e ip.src -e ip.dst -e dns.qry.name

# QUIC candidate: lấy UDP 443, không yêu cầu dissector QUIC thành công
tshark -r /secure/approved/incident.pcapng \
  -Y 'udp.port == 443' \
  -T fields -e frame.number -e frame.time_relative \
  -e ip.src -e udp.srcport -e ip.dst -e udp.dstport
~~~

Nếu file chứa IPv6, cần thêm `-e ipv6.src -e ipv6.dst`. Với DNS-over-HTTPS, `dns.qry.name` có thể không có field trong pcap mã hóa. Nếu QUIC dissector nhận diện giao thức, có thể thử `-Y 'quic'` nhưng **đừng coi `quic` không match là không có UDP/QUIC traffic**.

### 17.4. TShark thống kê conversations

Một số bản TShark cung cấp thống kê dạng `-z conv,tcp` hoặc `-z conv,udp` để liệt kê conversations theo tầng:

~~~bash
# Đọc file offline; kiểm tra options bản cài bằng tshark -z help
tshark -r /secure/approved/incident.pcapng -q -z conv,tcp
tshark -r /secure/approved/incident.pcapng -q -z conv,udp
~~~

Số liệu của `-z conv,tcp` thể hiện đối tượng conversation được công cụ suy từ packet trong file; không chứng minh TCP handshake hoàn tất, ứng dụng thành công hoặc capture đầy đủ. Khi xuất/đính kèm báo cáo, che IP private hoặc endpoint nhạy cảm theo chính sách.

### 17.5. Kiểm tra field nếu công cụ báo unknown

Tên display field có thể thay theo bản Wireshark/TShark. Khi TShark từ chối `-Y` hoặc `-e`, kiểm tra `tshark -G fields` hoặc công cụ tìm field/autocomplete tại bản đang dùng. Không thay field bằng một tên “na ná” nếu không xác minh nó biểu diễn **đúng ý nghĩa**.

## 18. Các tình huống chẩn đoán có lời giải

### Tình huống A — Hai TCP connections tới cùng API nhưng chỉ một bị reset

**Bối cảnh giả định:** Client mở C1 source port 53124 và C2 source port 53125 tới cùng `198.51.100.20:443`. C1 có RST; C2 liên tục thành công.

**Filter ban đầu:**

~~~text
ip.addr == 192.0.2.10 && ip.addr == 198.51.100.20 && tcp.port == 443
~~~

**Vấn đề:** Filter trộn C1/C2. Nếu thấy nhiều SYN, rất dễ gọi một SYN mới là retransmission của connection cũ.

**Cách làm:** Xem `Statistics → Conversations → TCP`, chọn đúng cổng client/time window, chuyển sang `tcp.stream == N` riêng cho C1 và C2. Lọc `tcp.flags.reset == 1` trong từng stream, ghép thời điểm app error.

**Kết luận:** Có bằng chứng reset thuộc **một TCP connection cụ thể**; chưa xác định bên gây reset nếu không xem direction và log/capture ở phía đối ứng.

### Tình huống B — Không thấy SYN-ACK vì lọc chỉ chiều đi

**Bối cảnh:** Kỹ sư nhập `ip.src == 192.0.2.10 && tcp.dstport == 443` và chỉ thấy SYN.

**Sai lầm:** Bản display filter **ẩn** SYN-ACK, vì reply có `ip.src=server` và `tcp.srcport=443`.

**Cách sửa:** Clear filter hoặc dùng `tcp.stream == N`/biểu thức hai hướng. Xem toàn handshake và interface/return path.

**Kết luận:** Chưa có bằng chứng server không trả lời; việc thiếu SYN-ACK trước đó có thể hoàn toàn do cách lọc.

### Tình huống C — Truy đúng TCP stream nhưng nhầm HTTP/2 RPC

**Bối cảnh:** Trong `tcp.stream == 3` có ba HTTP/2 streams; một gRPC unary thất bại nhưng hai RPC còn lại thành công.

**Bằng chứng:** TLS termination/telemetry cho phép HTTP/2 được decode; `http2.streamid == 5` có headers/trailers lỗi, các stream IDs 1/3 hoàn tất tốt.

**Cách làm:** Lọc `tcp.stream == 3 && http2.streamid == 5` để xem RPC cụ thể, rồi mở lại `tcp.stream == 3` để kiểm loss/flow control chung. Ghép gRPC status và request ID.

**Kết luận:** Một TCP connection có thể mang cả RPC thành công và lỗi. Không quy tất cả RPC về cùng trạng thái chỉ vì TCP stream giống nhau.

### Tình huống D — Client↔proxy tốt, proxy↔backend thất bại

**Bối cảnh:** Client HTTPS nhận 502. Wireshark client thấy TCP handshake/TLS bình thường; không thấy backend IP.

**Bằng chứng:** Proxy log ghi upstream connect refused tới `203.0.113.20:8443`; upstream capture có SYN/RST. Client pcap chỉ có connection tới VIP.

**Cách làm:** Không tìm backend IP trong client TCP stream khi proxy terminate connection; dùng hai captures/streams C1 và B1, kết hợp proxy request ID/time.

**Kết luận:** Lỗi được khoanh ở **chặng proxy→backend**, không phải “client không tới server” chỉ vì không có backend IP trong client pcap.

### Tình huống E — `tcp.analysis.retransmission` nhiều do capture bị thiếu gói

**Bối cảnh:** Một SPAN collector báo TCP retransmission tăng vọt trong `tcp.stream == 7`. Nhưng client/server metrics không cho thấy cùng mức retransmit.

**Bằng chứng:** SPAN capture drop cao, packet order không đầy đủ và hướng return bị lấy mẫu. Tại client host, capture trong phạm vi cho phép có chuỗi TCP nhất quán hơn.

**Cách làm:** Kiểm chất lượng capture và TCP sequence/ACK, đừng chỉ lọc và đếm expert flags. So capture ở hai điểm.

**Kết luận:** TCP retransmission được Wireshark suy luận **có thể bị ảnh hưởng bởi bộ dữ liệu thu không đủ**; cần phân biệt lỗi đo và packet loss thực.

### Tình huống F — DNS query/response nằm ngoài cuộc hội thoại TCP

**Bối cảnh:** `tcp.stream == 3` bắt đầu ngay bằng SYN đến IP cũ; người dùng báo hostname lỗi. Kỹ sư không thấy DNS khi lọc stream 3.

**Bằng chứng:** File có DNS query trước đó trong UDP conversation D1; resolver trả một IP khác; client có DNS cache/proxy state cần đối chiếu.

**Cách làm:** Clear stream filter, chọn `dns`/`dns.qry.name == "api.example.com"`, ghép query/response/time và client DNS cache context. Sau đó trở lại TCP stream để biết IP thực mà app kết nối.

**Kết luận:** “Không có DNS trong TCP stream” là điều **đúng theo thiết kế**, không chứng minh DNS không xảy ra. Cần điều tra riêng DNS và TCP.

### Tình huống G — UDP source port đổi nhưng QUIC connection có thể tiếp diễn

**Bối cảnh:** QUIC client trước NAT dùng source port 53130, sau NAT rebinding dùng 54002; filter `udp.stream == 2` chỉ thấy giai đoạn đầu.

**Bằng chứng:** Endpoint qlog cho biết connection ID/connection migration phù hợp; Wireshark nhận diện QUIC packets trước và sau với các giới hạn giải mã.

**Cách làm:** Xem toàn UDP traffic tới server, kiểm connection IDs/endpoint telemetry, các điểm NAT, đừng bám một 5-tuple hoặc `udp.stream` duy nhất.

**Kết luận:** UDP conversation theo tuple **không bảo đảm trùng với QUIC logical connection** trong mọi thời gian.

### Tình huống H — Capture node underlay không thấy pod IP

**Bối cảnh:** Pod A gọi Pod B qua VXLAN. Wireshark trên node NIC chỉ có UDP giữa hai node IP, không thấy `ip.addr == POD_IP`.

**Bằng chứng:** CNI dùng overlay, inner IP được bọc bên trong VXLAN/Geneve hoặc mã hóa; capture trên pod veth thấy inner connection.

**Cách làm:** Xác định điểm capture theo inner/outer, filter node/VTEP UDP tại underlay và app/pod IP tại interface pod; so timestamp/bytes trong phạm vi được phép.

**Kết luận:** Không thấy Pod IP trên outer capture không chứng minh pod traffic không chạy; phải đọc đúng lớp encapsulation và khả năng dissector.

### Tình huống I — Một HTTP 502 được retry sang hai backends

**Bối cảnh:** Client gửi một request; proxy thử B1 nhưng connection reset, sau đó retry B2 và trả 200 cho client. Client pcap chỉ có một TCP stream và một response cuối.

**Bằng chứng:** Proxy upstream log ghi attempt B1 reset, B2 HTTP 200; backend captures có hai TCP conversations độc lập.

**Cách làm:** Tách C1 client↔proxy và B1/B2 proxy↔backend, ghép request ID/attempt index/time. Không lấy `tcp.stream` ở client để kết luận “chỉ một upstream attempt”.

**Kết luận:** Thành công cuối ở client có thể **che lỗi attempt trước**; đối chiếu retries và tác động nghiệp vụ, đặc biệt request không idempotent.

### Tình huống J — Nhầm hai trace do `tcp.stream == 3` giống nhau

**Bối cảnh:** Capture ở laptop và ở ingress đều có filter `tcp.stream == 3`. Hai người trong nhóm ghép chúng như cùng connection.

**Bằng chứng:** Laptop stream 3 là `192.0.2.10:53124 ↔ 198.51.100.20:443`; ingress stream 3 lại là `198.51.100.50:40001 ↔ 203.0.113.20:8443`.

**Cách làm:** Khi bàn giao, ghi **file ID, capture point, 5-tuple, start/end time và stream index**. Ghép qua NAT/proxy request ID thay vì chỉ so số stream.

**Kết luận:** Stream index là **cục bộ đối với tập packet đang phân tích**, không là trace ID toàn hệ thống.

## 19. Những sai lầm cần tránh

1. **Chỉ lọc `ip.addr == CLIENT` rồi kết luận một TCP connection:** Client có thể dùng nhiều cổng/servers.
2. **Chỉ lọc `tcp.port == 443` rồi xem mọi packet là cùng request:** Nhiều connections và nhiều ứng dụng cùng dùng port 443.
3. **Lọc một chiều `ip.src == CLIENT` rồi nói không thấy SYN-ACK:** Reply có chiều ngược.
4. **Sao chép `tcp.stream == N` giữa hai file:** ID không có tính toàn cục.
5. **Cho rằng `tcp.stream == N` bằng một HTTP/2 request:** Một TCP connection có thể multiplex nhiều streams.
6. **Cho rằng `udp.stream == N` bằng một DNS transaction:** UDP flow có thể có nhiều query IDs/time windows.
7. **Coi QUIC connection phải giữ một 5-tuple:** NAT rebinding/migration có thể thay tuple.
8. **Không clear display filter để tìm DNS/ICMP:** Đây là các conversations/protocols khác.
9. **Không phân biệt capture filter với display filter:** Packet bị bỏ lúc capture không thể lấy lại từ pcap.
10. **Đọc HTTP status từ HTTPS pcap mã hóa như thể plaintext:** Cần log hoặc giải mã hợp lệ đã được phê duyệt.
11. **Lấy Wireshark TCP Expert flags làm chân lý tuyệt đối:** Loss trong capture, offload và reordering có thể làm heuristic sai.
12. **Chỉ dựa trên conversation bytes lớn nhất:** Request lỗi có thể chỉ có SYN hoặc vài packets.
13. **Không ghi điểm đo và NAT:** Client/proxy/backend có tuples, stream indices khác nhau.
14. **Không xem packet truncation/snaplen:** Wireshark có thể không decode field vì bytes chưa được thu.
15. **Đọc gap trên filtered view mà không xem packet lân cận:** Nhiều frame đã bị filter ẩn.
16. **Không đối chiếu timezone và clock drift:** Dễ ghép nhầm sự kiện giữa hai máy.
17. **Giả định Pod IP hiện trong underlay capture mã hóa:** Có thể chỉ thấy node IP/VPN peers.
18. **Xuất “displayed packets only” rồi gọi đó là full capture:** File subset có thể không còn bằng chứng ngoài filter.
19. **Tin một capture không có drops là hoàn chỉnh tuyệt đối:** Mirror SPAN có thể mất gói trước collector.
20. **Đề xuất sửa firewall/timeout ngay khi thấy một RST hoặc retransmission:** Phải xác định nguồn packet, route và log đối chứng.

## 20. Quy trình 9 bước từ file pcap tới kết luận

~~~text
Triệu chứng app: slow/timeout/502/QUIC fallback
                  |
                  v
          Chốt URL, thời điểm, client
                  |
                  v
          Kiểm phạm vi & chất lượng capture
                  |
                  v
          Tìm IP/port thực, NAT/VPN/proxy
                  |
                  v
          Statistics → Endpoints/Conversations
                  |
                  v
          Chọn đúng bidirectional 5-tuple
                  |
                  v
          Xác nhận tcp.stream / udp.stream
                  |
                  v
          Phân tích SYN/ACK/RST/timing/TLS
                  |
                  v
          Nếu h2/gRPC: tách request stream
          Nếu QUIC: kiểm CID/migration
                  |
                  v
          Bỏ stream filter tìm DNS/ICMP/
          upstream/backend conversations
                  |
                  v
          Ghép log/trace/capture thứ hai
                  |
                  v
          Kết luận + mức chắc chắn + bước tiếp
~~~

### Các bước thực hiện chi tiết

**Bước 1 — Xác định triệu chứng.** Ghi thao tác app cụ thể, hostname/path, protocol/port, user cohort, thời điểm có múi giờ và lỗi nguyên văn. Không giả định mọi HTTP 502 hoặc TCP reset ở cùng server IP đều là cùng request.

**Bước 2 — Kiểm tra bản capture.** Đúng host/interface, inner/outer tunnel, before/after NAT, IPv4/IPv6, snaplen, captured/displayed count, capture drops và phạm vi thời gian chưa? Nếu thiếu một chiều, ghi hạn chế ngay.

**Bước 3 — Tìm candidates.** Clear display filter, dùng `Statistics → Endpoints`/`Conversations`, xem các peers theo protocol và time. Đối chiếu IP DNS/LB/CDN/client thực.

**Bước 4 — Chọn đúng hai hướng.** Tạo display filter 5-tuple có cả request/reply, không chỉ source IP; phân biệt hai source ports cùng server. Nếu chọn từ Conversations, đọc lại filter mà GUI tạo.

**Bước 5 — Xác nhận stream index.** Chọn packet thuộc request, đọc `tcp.stream`/`udp.stream` hoặc Follow Stream. Ghi số index **kèm file/capture point**. Kiểm first/last packet và timestamp.

**Bước 6 — Phân tích transport/TLS.** Xem TCP SYN/SYN-ACK/ACK, retransmissions, RST/FIN, sequence/timing, TLS handshake và traffic hai chiều; với UDP/QUIC dùng datagram/path/connection metrics.

**Bước 7 — Thu hẹp tầng ứng dụng.** Nếu HTTP/1.1 plaintext, lọc request URI/status; nếu HTTP/2 được decode, thêm stream ID; với gRPC, dùng method/trailers/status. Nếu HTTPS mã hóa, chuyển sang telemetry/log hợp lệ.

**Bước 8 — Mở lại bối cảnh.** Clear stream filter để xét DNS, ICMP PTB, ARP/NDP khi cần, các upstream connections và path NAT. Nếu file thiếu, xác định phép capture bổ sung có thể bác bỏ giả thuyết.

**Bước 9 — Báo cáo.** Đính kèm expression nguyên văn, packet/frame numbers, timestamp, directions, TCP/UDP stream index trong đúng file, giả thuyết có bằng chứng và điều chưa chứng minh; không tùy ý thay cấu hình khi chưa phân định điểm lỗi.

## 21. Mẫu bàn giao kết quả phân tích Wireshark

~~~text
Sự cố và phạm vi ảnh hưởng: ...
URL/operation, source client, app/browser/SDK: ...
Ngày giờ/múi giờ, khoảng tái hiện, clock alignment: ...
Capture filename/ID/hash (nếu chính sách yêu cầu): ...
Capture point, interface, link type, namespace: ...
Pre/post NAT, inner/outer VPN/overlay, forward proxy?: ...
Captured/displayed packets, snaplen, capture drops: ...
IP/port/protocol thật và DNS A/AAAA liên quan: ...
Statistics → Conversations/Endpoints: candidate list: ...
DISPLAY FILTER đầu tiên (hai chiều) nguyên văn: ...
Chosen 5-tuple và TCP/UDP stream index trong file: ...
First/last frame numbers, start/end timestamps: ...
Key frames: SYN, SYN-ACK, ACK, RST, FIN, retransmit: ...
TLS/HTTP/gRPC/QUIC status (hoặc lý do không decode): ...
HTTP/2 stream ID hoặc app request ID nếu có: ...
DNS/ICMP packets ngoài stream đã được kiểm?: ...
NAT/proxy upstream conversations được ghép thế nào?: ...
Independent logs/counters/second capture đối chiếu: ...
Bằng chứng dương tính và những điều chưa được chứng minh: ...
Giả thuyết cạnh tranh, phép thử bổ sung an toàn: ...
Owner, action/rollback nếu cần thay đổi: ...
~~~

**Bảo mật:** File pcap/pcapng và kết quả Follow Stream có thể chứa dữ liệu người dùng, IP nội bộ, DNS names, HTTP headers, token, cookie và payload nhạy cảm. Display filter **không xóa dữ liệu khỏi file gốc**. Đừng chuyển nguyên pcap lên kênh chat/ticket rộng quyền chỉ vì hình hiển thị đã lọc. Giới hạn phạm vi, quyền, thời hạn lưu; che thông tin nhận dạng trong báo cáo và chỉ dùng telemetry giải mã được cấp phép.

## 22. Câu hỏi tự kiểm tra

**Câu 1.** `ip.addr == 192.0.2.10 && tcp.port == 443` có chỉ định duy nhất một TCP connection không?

**Đáp án:** Không. Nó có thể gồm nhiều remote IP và nhiều source ports của client. Cần 5-tuple hai chiều, time window hoặc `tcp.stream` đúng file.

**Câu 2.** Vì sao `ip.src == 192.0.2.10 && tcp.dstport == 443` không thấy SYN-ACK?

**Đáp án:** Nó lọc chiều client→server; SYN-ACK có IP source server và TCP source port 443. Cần filter hai chiều.

**Câu 3.** `tcp.stream == 3` có phải chỉ số truyền trong TCP header không?

**Đáp án:** Không. Wireshark gán nó khi phân tích file. Không dùng làm capture filter hoặc ID toàn hệ thống.

**Câu 4.** Hai file client và proxy đều có `tcp.stream == 3`. Có chắc chúng chứa cùng TCP connection không?

**Đáp án:** Không. Mỗi file có indexing riêng. Cần so 5-tuple, thời điểm, NAT/proxy mappings và logs/trace IDs.

**Câu 5.** `Statistics → Endpoints` giúp khác gì với `Statistics → Conversations`?

**Đáp án:** Endpoints cho biết địa chỉ/endpoint xuất hiện và traffic theo endpoint; Conversations nhóm các trao đổi giữa cặp endpoints theo protocol để chọn cuộc hội thoại.

**Câu 6.** Khi `tcp.stream == 3` chứa cả gRPC stream A và B, làm thế nào tách lỗi A?

**Đáp án:** Nếu HTTP/2 được decode, dùng thêm `http2.streamid` trong đúng TCP connection và metadata/request ID. Nếu TLS mã hóa, dùng log/tracing hợp lệ.

**Câu 7.** Một HTTP/2 stream ID 1 có thể trùng trên hai TCP connections không?

**Đáp án:** Có. Stream ID chỉ có ý nghĩa trong một HTTP/2 connection. Kết hợp TCP conversation và HTTP/2 stream ID.

**Câu 8.** `udp.stream == 2` có luôn bằng một DNS request không?

**Đáp án:** Không. Một UDP flow có thể chứa nhiều DNS transactions. Cần thêm DNS ID, query name, resolver, thời gian và response.

**Câu 9.** Vì sao QUIC có thể không còn nằm trong một UDP 5-tuple cố định?

**Đáp án:** QUIC hỗ trợ các cơ chế như NAT rebinding/connection migration, làm source IP/port hoặc đường thay đổi; xem connection ID và endpoint telemetry theo điều kiện giao thức.

**Câu 10.** Đã lọc `tcp.stream == 3` và không thấy DNS. Có kết luận DNS không xảy ra được không?

**Đáp án:** Không. DNS nằm ở conversation/protocol khác, có thể trước capture, local resolver/DoH hoặc bị capture filter loại.

**Câu 11.** Trong HTTPS, filter `http.response.code == 502` không match dù client báo 502. Vì sao?

**Đáp án:** HTTP status có thể nằm trong TLS mã hóa, Wireshark không decode được. Dùng logs tại TLS termination hoặc telemetry được phép.

**Câu 12.** Một TCP RST trong stream chứng minh server ứng dụng cố ý cắt kết nối không?

**Đáp án:** Không. RST có thể xuất phát từ proxy, firewall, client/server stack. Cần xem packet source/direction và logs/capture hai đầu.

**Câu 13.** `tcp.analysis.retransmission` có phải cờ TCP on-wire không?

**Đáp án:** Không. Đây là heuristic của Wireshark dựa trên sequence/ACK/timing và tập packet đã thu, có thể sai lệch nếu capture thiếu packet.

**Câu 14.** Vì sao không dùng `tcp.stream == N` để tìm ICMP Fragmentation Needed?

**Đáp án:** ICMP là protocol/packet riêng, không thuộc TCP stream. Clear stream filter và xem ICMP ở điểm đo phù hợp; packet ICMP phải đã được capture.

**Câu 15.** Capture ở client chỉ có VIP, không thấy backend IP. Có chứng minh backend không nhận request không?

**Đáp án:** Không. Reverse proxy/LB có thể mở kết nối upstream riêng. Cần proxy/backend log hoặc capture ở chặng tương ứng.

**Câu 16.** Một filter chỉ theo IP pod không match ở node NIC, nhưng pod traffic tốt. Hướng nghi vấn?

**Đáp án:** Overlay/VPN encapsulation, network namespace, trước/sau NAT hoặc encryption; chọn điểm inner/outer và filter node/VTEP IP/port đúng.

**Câu 17.** `frame.time_relative` được tính từ đầu stream hiện đang display hay từ đầu capture?

**Đáp án:** Thường từ mốc đầu của file/capture. Phải xác nhận time reference và không hiểu nhầm khoảng thời gian của displayed-only frames.

**Câu 18.** Khi display filter cho 0 packet, những khả năng nào cần xem trước khi kết luận không có traffic?

**Đáp án:** Sai filter/field, IP/port thực khác, sai capture point, traffic mã hóa chưa decode, capture filter loại, packet loss/truncation hoặc thời gian bắt không phủ sự kiện.

**Câu 19.** Có nên chia sẻ nguyên file pcap chỉ vì đã lọc để hiển thị đúng một conversation không?

**Đáp án:** Không mặc định. Display filter không loại dữ liệu khác khỏi file gốc. Chia sẻ theo quyền/retention và dùng bản trích an toàn nếu được phê duyệt.

**Câu 20.** Thấy `tcp.stream == 3` có 400 packets và `tcp.stream == 4` có 15 packets. Nên chọn stream nào?

**Đáp án:** Cái khớp **request/endpoint/port/time window lỗi**, không phải cái có nhiều packets hơn. Connection lỗi có thể chỉ có vài SYN/RST.

**Câu 21.** Một client request bị proxy retry sang hai backends. Có thể dùng duy nhất một `tcp.stream` ở client để thấy hai attempts không?

**Đáp án:** Không. Các upstream attempts có thể là các TCP conversations khác. Cần log proxy và capture/backend correlation.

**Câu 22.** Khi Wireshark hiện SYN và SYN-ACK trong cùng stream, đã chứng minh TLS/HTTP thành công chưa?

**Đáp án:** Chưa. Nó chỉ hỗ trợ kết luận về giai đoạn thiết lập TCP ở điểm đo; còn TLS handshake, certificate/auth, HTTP/gRPC status và backend logic.

## 23. Bài tập thực hành tổng hợp

Trong **phòng lab hoặc trên bản capture đã được làm sạch và cấp phép**, chuẩn bị một tập dữ liệu có: client gửi DNS query, hai TCP connections song song tới một HTTPS frontend, một thử nghiệm UDP/QUIC 443, một ICMP PTB và (nếu có) chặng proxy→backend. Có thể dùng các dòng packet/timestamp mô phỏng nếu không có pcap thật.

**Nhiệm vụ 1 — Tìm conversation đúng:** Clear display filter, vào `Statistics → Endpoints`/`Conversations`, tìm ít nhất hai TCP conversations cùng destination port 443 nhưng khác source ports. Viết **filter 5-tuple hai chiều** cho từng conversation, ghi stream index trong file và đối chiếu time window của request lỗi.

**Nhiệm vụ 2 — Chẩn đoán handshake và truyền dữ liệu:** Dùng `tcp.stream == N`, sau đó lọc riêng SYN/SYN-ACK, RST, retransmission. Quay lại full stream để giải thích sequence/timing và xác định packet nào là dữ kiện chính, packet nào chỉ là heuristic.

**Nhiệm vụ 3 — Mở rộng ngoài stream:** Bỏ stream filter, tìm DNS query/response và ICMP PTB nếu capture chứa; giải thích vì sao hai loại packet này không nằm trong TCP stream và những trường hợp capture không đủ để kết luận.

**Nhiệm vụ 4 — Tách tầng ứng dụng:** Nếu HTTP/2/gRPC có thể decode hợp pháp, chọn một HTTP/2 stream ID bên trong TCP connection; nếu không, ghi rõ giới hạn TLS và yêu cầu request ID/log ở điểm terminate.

**Nhiệm vụ 5 — So chặng mạng:** Nếu có proxy/backend, đối chiếu hai TCP conversations qua mapping và log; nếu có QUIC, giải thích vì sao một UDP 5-tuple có thể chưa đại diện toàn logical connection.

**Bản nộp:** Bảng gồm **capture point, file ID, 5-tuple, display filter nguyên văn, tcp/udp stream index, frame numbers, mốc thời gian, nhận định được bằng chứng hỗ trợ và giới hạn quan sát**. Với mỗi nghi vấn phải đưa ra một giả thuyết khác có thể cạnh tranh và một phép đo có thể bác bỏ. Bài đạt yêu cầu khi người học phân biệt rõ **packet đã capture**, **packet đang được hiển thị**, **conversation đã chọn**, **request/stream ứng dụng liên quan** và **dữ liệu chưa thể quan sát**, trước khi đề xuất thay đổi mạng hoặc dịch vụ.
