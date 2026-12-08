# Giới hạn dữ liệu nhạy cảm và kiểm soát chia sẻ tệp bắt gói

## Mục tiêu bài học

Bài học thuộc chương **Bắt gói tin** của mô-đun **NETWORK_TROUBLESHOOTING**. Khi xử lý một sự cố DNS, TCP, TLS, HTTP hoặc gRPC, tệp bắt gói (PCAP/PCAPNG) có thể mang lại bằng chứng mạnh hơn phỏng đoán. Nhưng tệp này cũng có thể chứa **dữ liệu nhận dạng, thông tin nội bộ, token xác thực, payload nghiệp vụ, nội dung chưa mã hóa và metadata cho phép suy ra hành vi của người dùng**. Một file được thu vì mục tiêu “xem SYN có tới server không?” không nên mặc nhiên ghi lại toàn bộ request body hoặc được gửi qua bất kỳ công cụ chia sẻ nào.

Bài học dạy cách **thu tối thiểu nhưng đủ chứng cứ**, nhận diện dữ liệu nhạy cảm, kiểm soát việc chuyển giao và vòng đời tệp, kiểm tra bản đã xử lý trước khi chia sẻ, đồng thời giữ được khả năng chẩn đoán. Trọng tâm là **thực hành trách nhiệm trong quá trình troubleshooting**, không phải kỹ thuật né tránh bảo mật hoặc giải mã dữ liệu trái phép.

Sau bài học, người học có thể:

- Giải thích tại sao **IP, MAC, DNS QNAME, TLS SNI, HTTP headers, gRPC metadata, thời điểm và tương quan flow** có thể nhạy cảm ngay cả khi payload đã mã hóa.
- Chọn **bằng chứng ít xâm lấn nhất**: counters/log đã lọc, thống kê flow, header-only capture, capture có giới hạn hoặc full-payload capture được phê duyệt.
- Thiết lập **thời gian, interface, host/port, hướng, snaplen, kích thước và lưu lượng tối đa** khi dùng `tcpdump` hoặc công cụ tương đương.
- Hiểu khác biệt giữa **capture filter**, **display filter**, **truncate**, **remove packets**, **anonymize** và **redact**; không nhầm ẩn trên giao diện với xóa dữ liệu khỏi tệp.
- Thiết kế luồng **phê duyệt → thu thập → phân loại → phân tích → tạo bản chia sẻ → xác minh → bàn giao → hủy đúng hạn**.
- Dùng checksum/hash, manifest, quyền truy cập, kênh truyền được bảo vệ và nhật ký bàn giao để bảo toàn tính toàn vẹn và khả năng truy vết của chứng cứ.
- Xác định khi nào **không được gửi raw PCAP** cho vendor, AI/chat, ticket công khai, email ngoài tổ chức hoặc máy cá nhân.
- Xử lý tình huống lộ nhầm file và giải thích rủi ro còn lại sau khi làm ẩn danh một phần.

> **Nguyên tắc chính:** Thu đủ để trả lời **câu hỏi kỹ thuật đã đặt ra**, không thu nhiều nhất có thể. Một PCAP là dữ liệu có kiểm soát, không phải ảnh chụp màn hình vô hại.

## 1. Vì sao PCAP là dữ liệu cần bảo vệ?

File PCAP thường chứa các packet thực được ghi tại điểm bắt. Tùy vị trí và snaplen, bên trong có thể là:

- Địa chỉ MAC, IP nội bộ/công khai, VLAN, port, sơ đồ mạng, các endpoint quản trị.
- DNS questions/answers, hostname dịch vụ nội bộ, tên tenant, subdomain hoặc mã định danh có trong QNAME.
- TCP sequence/ack numbers, thời điểm truy cập, độ dài trao đổi, dấu hiệu retry và tần suất hoạt động.
- TLS ClientHello, SNI nếu không được che bằng ECH, ALPN, version, một phần chứng chỉ; lưu ý TLS 1.3 mã hóa phần lớn handshake sau ServerHello.
- HTTP/1.1 plaintext: URL path, query string, Host, Authorization, Cookie, headers và body nếu chưa mã hóa.
- HTTP/2/gRPC plaintext trên đường h2c/cleartext: headers, metadata, message bytes tùy frame và giải mã giao thức của công cụ.
- Email, thông tin đăng nhập, token API, session identifiers, số tài khoản, dữ liệu đơn hàng hoặc hồ sơ cá nhân trong những giao thức không mã hóa.
- Payload đã mã hóa nhưng vẫn tiết lộ **ai liên lạc với ai, lúc nào, bao lâu, byte count và mẫu lưu lượng**.
- Dữ liệu đặc biệt nhạy cảm khi thu cùng **TLS key log/session secrets**: có thể hỗ trợ giải mã những luồng phù hợp.

**Không được kết luận “file an toàn vì toàn bộ HTTP dùng HTTPS”.** TLS bảo vệ nhiều dữ liệu trên đường truyền nhưng không che mọi metadata ở mọi phiên bản/cấu hình, không xóa thông tin endpoint và không thay thế kiểm soát truy cập vào capture.

### 1.1. Độ nhạy phụ thuộc ngữ cảnh

Một IP nội bộ đơn lẻ có thể ít giá trị ngoài mạng riêng, nhưng cả PCAP cho thấy **IP → hostname → dịch vụ → thời gian truy cập → dung lượng trao đổi** có thể tạo thành sơ đồ kiến trúc hoặc thói quen sử dụng. Một DNS QNAME có thể chứa email, device ID, username hoặc mã tenant trong nhãn tên miền, nếu ứng dụng thiết kế như vậy.

Do đó, nên phân loại theo **nội dung thực và khả năng suy luận**, không chỉ theo đuôi `.pcap`, “đã mã hóa” hay “chỉ metadata”.

### 1.2. Những người có thể bị ảnh hưởng

- **Người dùng cuối:** định danh, phiên đăng nhập, nội dung giao dịch và hành vi.
- **Nhân viên/vận hành:** IP quản trị, hostname máy, tài khoản dịch vụ, dấu vết đăng nhập.
- **Khách hàng/đối tác:** địa chỉ dịch vụ, tenant IDs, API keys, yêu cầu nghiệp vụ.
- **Tổ chức:** topology, firewall rules gián tiếp suy ra được, sản phẩm/versions, cấu hình TLS và traffic patterns.

PCAP phục vụ incident response có thể vừa là **bằng chứng vận hành** vừa là **dữ liệu nhạy cảm**. Quy trình thu và chia sẻ phải đáp ứng cả hai yêu cầu.

## 2. Phân loại thông tin có thể có trong capture

| Lớp | Ví dụ thường gặp | Rủi ro khi chia sẻ | Cách giảm thiểu ban đầu |
|---|---|---|---|
| L2 | MAC, VLAN, ARP/NDP, LLDP | Sơ đồ mạng và định danh thiết bị | Chỉ bắt interface cần thiết; hạn chế L2 ngoài phạm vi |
| L3 | IP nguồn/đích, TTL/Hop Limit, ICMP | Topology, NAT/source identity, vị trí logic | Chỉ các host/cặp IP liên quan; ẩn danh khi không cần IP gốc |
| L4 | Source/dest port, TCP flags, seq/ack, timings | Flow linkage, hoạt động dịch vụ | Header-limited capture và cửa sổ ngắn |
| DNS | QNAME, A/AAAA, CNAME, TXT | Hostname nội bộ, tenant ID, bí mật nhúng sai cách | Capture đúng QNAME hoặc dùng DNS log đã lọc |
| TLS | SNI (nếu hiển thị), ALPN, certificate details | Hostname dịch vụ, CA nội bộ, phiên bản/định tuyến | Chỉ lấy handshake được phê duyệt; không kèm key log |
| HTTP không mã hóa | URL, query, Cookie, Authorization, body | Token, PII, thông tin giao dịch | Ưu tiên logs đã redact; snaplen và filter hạn chế |
| HTTP/2/gRPC không mã hóa | Metadata, method, request/response messages | Token và payload nghiệp vụ | Tách flow, không thu toàn bộ message khi không cần |
| QUIC/HTTP/3 | UDP endpoints, QUIC metadata, kích thước/thời gian | Traffic analysis, liên hệ endpoint | Lọc UDP/443 đúng endpoint, không diễn giải là “không có dữ liệu” |
| Capture đi cùng key log | TLS secrets, key material | Có thể mở rộng khả năng giải mã nội dung | Không thu/đính kèm key log trừ nhu cầu được phê duyệt riêng |

**Ví dụ:** Để phân biệt **TCP SYN không nhận SYN-ACK** với **TLS handshake timeout**, thường chỉ cần header, TCP flags, timestamps, kích thước và một số thông điệp TLS được chọn. Không có nhu cầu mặc định lưu **HTTP request body đầy đủ** hay key log.

### 2.1. Mã hóa không che hết metadata

```text
Client ---- TLS-over-TCP ----> Service
         |                  |
         |  IP/ports, TCP flags, timing, packet sizes
         |  thường quan sát được tại các router/hop
         |
         +-- HTTP body và nhiều headers được TLS mã hóa
```

TLS 1.3 bảo vệ phần lớn handshake sau ServerHello; ECH có thể che **inner ClientHello/SNI** khi được hỗ trợ và thương lượng đúng. Nhưng ECH không biến một PCAP thành vô danh: địa chỉ, thời gian, kích thước, outer name và các quan hệ network vẫn có thể cung cấp dấu vết.

### 2.2. Token và credential có thể xuất hiện ngoài nơi dự kiến

- Basic Authentication/Authorization trong HTTP plaintext.
- API token trong query parameter hoặc custom header.
- Cookie session, CSRF token, bearer token, signed URL.
- Credentials trong SMTP/FTP/Telnet/HTTP hoặc các giao thức cũ chưa mã hóa.
- DNS TXT hoặc tên miền được ứng dụng dùng để truyền metadata.
- Trường gRPC metadata trong môi trường không có TLS hoặc trong capture tại endpoint đã giải mã.
- Packet dumps được export bởi reverse proxy sau TLS termination.

Không nên xây quy trình chỉ “xóa chuỗi Password” hoặc “chỉ lọc Authorization”; định dạng token có thể rất đa dạng, và payload có thể được nén, chia nhiều TCP segments, mã hóa hoặc nhúng vào protocol khác.

## 3. Nguyên tắc thu tối thiểu theo câu hỏi chẩn đoán

Trước khi chạy capture, viết **một câu hỏi có thể kiểm chứng**. Ví dụ:

> “Ở phía client, SYN gửi tới `203.0.113.80:443` lúc 09:10 có nhận SYN-ACK không?”

Từ câu hỏi, xác định **gói và trường tối thiểu** cần có: timestamp, IP/port, TCP flags, seq/ack và các retransmissions. Nếu chỉ cần SYN/SYN-ACK, không cần toàn bộ payload TLS.

### 3.1. Bậc thang bằng chứng ít xâm lấn đến nhiều xâm lấn

| Mức | Phương án | Trả lời tốt câu hỏi nào? | Chi phí/rủi ro |
|---|---|---|---|
| **0** | Counters và trạng thái: `ss`, interface errors, TCP metrics | Có socket/packet loss/route? | Thường ít nhạy cảm hơn raw traffic |
| **1** | Log đã lọc/redact: DNS response, proxy status, flow logs | HTTP status, upstream IP, rule ID, latency? | Cần kiểm soát log; thường nhẹ hơn PCAP |
| **2** | Header-limited packet capture | SYN, ACK, FIN, RST, routing, NAT tuple, RTT | Vẫn có metadata nhạy cảm |
| **3** | Selected handshake/capture rộng hơn | TLS negotiation, DNS questions, protocol framing | Tăng khả năng lộ hostname, options, payload |
| **4** | Full packet capture của flow mục tiêu | Response framing, lỗi byte-stream cụ thể | Có thể lưu secrets/PII/transactions |
| **5** | Capture kèm TLS decryption/key log | Điều tra nội dung mã hóa tại endpoint được phép | Rủi ro cao; cần phê duyệt và phạm vi riêng |

**Chọn mức thấp nhất đủ chứng cứ**. Nếu đã xác định firewall drop SYN bằng log cùng flow và hai điểm capture header-only, không cần giải mã TLS.

### 3.2. Sơ đồ quyết định trước khi thu

```text
Có câu hỏi troubleshooting cụ thể?
     |
    Không --> Thu thập bối cảnh, không bật full capture
     |
    Có
     v
Counters/log đã redact có trả lời được không?
     |
    Có --> Dùng bằng chứng đó, ghi giới hạn
     |
    Không
     v
Có thể dùng header-only + đúng 5-tuple + 20s?
     |
    Có --> Capture phạm vi hẹp, không thu body
     |
    Không
     v
Giải thích vì sao cần tăng snaplen/time/protocol
     |
     v
Phê duyệt đúng cấp + storage/ACL/TTL + owner
     |
     v
Thu đúng cửa sổ, kiểm chứng, phân tích, tạo bản chia sẻ
```

### 3.3. Thu đúng nơi, không thu mọi nơi

Một capture toàn node có thể vô tình chứa lưu lượng của các Pod hoặc khách hàng không liên quan. Chọn đúng:

- Interface, network namespace và ingress/egress direction.
- Flow IP/port sau khi xác định proxy/NAT và IPv4/IPv6.
- Khoảng thời gian liên quan một request/attempt.
- Phía client hay server, hoặc hai phía ranh giới firewall/LB.
- Chỉ những protocol cần chẩn đoán.

Nếu ứng dụng đi qua proxy, một capture client→proxy không thay thế upstream capture; nhưng cũng không có nghĩa phải bắt mọi traffic trên proxy. Chỉ thu **upstream flow được request ID/connection ID xác định**.

## 4. Năm chiều giới hạn capture

Muốn giảm nguy cơ, không chỉ dùng một filter `host X`. Hãy kiểm soát **năm chiều đồng thời**.

### 4.1. Phạm vi mạng

- **Nguồn:** client/Pod/server cụ thể, namespace hoặc VRF.
- **Đích:** IP/port ứng dụng đang lỗi, bao gồm trước–sau NAT nếu cần.
- **Giao thức:** TCP, UDP, ICMP/ICMPv6 hoặc DNS.
- **Chiều:** ingress, egress hoặc cả hai nếu cần return path.
- **Điểm bắt:** đúng interface/side of proxy/tunnel.

Ví dụ gói tới `203.0.113.80:443` trên interface đúng:

```bash
# Capture chỉ metadata trong một cửa sổ có kiểm soát.
sudo tcpdump -ni eth0 -s 128 -c 200 \
  -w /secure/incident/flow-01.pcap \
  'host 203.0.113.80 and tcp port 443'
```

Đường `/secure/incident` chỉ minh họa; **phải dùng thư mục lưu đã được thiết lập, không tự tạo ngoài phạm vi được giao**. `-s 128` chỉ lưu tối đa 128 byte mỗi packet, không phải “đã được làm sạch PII” hay đảm bảo đủ mọi header trong tunnel.

### 4.2. Giới hạn thời gian

```bash
# Ví dụ chỉ chạy 20 giây trên Linux có công cụ timeout.
sudo timeout 20 tcpdump -ni eth0 -s 128 \
  -w /secure/incident/flow-20s.pcap \
  'host 203.0.113.80 and tcp port 443'
```

Thu trong thời gian tái hiện ngắn thay vì luôn bật suốt ca trực. Nếu sự cố hiếm, cân nhắc **rotating capture** với quota, chủ sở hữu và retention được phê duyệt, không mở raw payload vô thời hạn.

### 4.3. Giới hạn kích thước

```bash
# Mỗi file khoảng 10 MB và tối đa 3 file vòng trong tool hỗ trợ.
sudo tcpdump -ni eth0 -s 128 \
  -C 10 -W 3 \
  -w /secure/incident/flow-ring.pcap \
  'host 203.0.113.80 and tcp port 443'
```

`-C` và `-W` có semantics/đơn vị phụ thuộc phiên bản tcpdump và kiểu rotation; kiểm tra `tcpdump --help` trên host trước khi dùng. File rotation giúp giới hạn dung lượng nhưng **không thay thế kiểm soát truy cập hoặc retention policy**. Không viết file vòng lên partition hệ điều hành có nguy cơ đầy khi chưa được phép.

### 4.4. Giới hạn độ sâu mỗi packet (snaplen)

`-s` đặt **snapshot length** tính theo byte; snaplen thấp có thể đủ IP/TCP headers nhưng bị thiếu:

- IPv6 extension headers hoặc TCP options dài.
- Inner packet bên trong VXLAN/GRE/IPsec.
- TLS ClientHello/SNI hoặc HTTP framing cần kiểm tra.
- Payload sau header.

Vì thế snaplen không phải một giá trị “an toàn tuyệt đối”. Ví dụ `-s 96` có thể đủ cho flow IPv4 TCP đơn giản, nhưng có thể cắt mất thông tin cần thiết; `-s 0` thường yêu cầu full packet và tăng nguy cơ lộ dữ liệu. Điều chỉnh theo **nhu cầu kỹ thuật và phê duyệt**.

### 4.5. Giới hạn đối tượng được truy cập file

Ngay cả capture hẹp cũng nên:

- Lưu vào volume được bảo vệ, giới hạn group/users.
- Tránh thư mục chia sẻ mặc định hoặc máy cá nhân không quản lý.
- Chỉ cho nhân sự **cần thiết để chẩn đoán** đọc file.
- Có người chịu trách nhiệm **xuất bản chia sẻ và xóa/hủy**.
- Ghi mã incident, mục đích và thời gian hết hạn ngay trong manifest kiểm soát; tránh nhét thông tin nhạy cảm vào filename.

## 5. Capture filter không giống redaction

Một **BPF capture filter** chọn những packets nào được lưu; nó không xóa byte nhạy cảm **bên trong những packets được chọn**.

```bash
# Chỉ DNS truyền thống của một resolver đã biết.
sudo tcpdump -ni eth0 -s 160 -c 100 \
  -w /secure/incident/dns-01.pcap \
  'host 10.20.0.53 and (udp port 53 or tcp port 53)'

# Chỉ TCP SYN không có ACK của một đích cụ thể.
sudo tcpdump -ni eth0 -s 128 -c 100 \
  -w /secure/incident/syn-only.pcap \
  'dst host 203.0.113.80 and tcp dst port 443 and (tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn)'
```

**Lưu ý kỹ thuật về SYN-only:** Filter này ghi SYN mở kết nối nhưng **không ghi SYN-ACK, FIN hay data**, nên không đủ để chứng minh handshake có hoàn tất hoặc packet chiều về bị mất. Nếu mục tiêu là đối chiếu SYN/SYN-ACK và retransmission, dùng filter cho cả flow `host ... and tcp port 443` thay vì SYN-only.

### 5.1. Bộ lọc phù hợp mục tiêu, không quá chặt

| Mục tiêu | Filter ban đầu | Những gì có thể bỏ sót |
|---|---|---|
| TCP handshake tới VIP | `host 203.0.113.80 and tcp port 443` | Lưu lượng sau DNAT hoặc origin qua proxy |
| Chẩn đoán DNS truyền thống | `host 10.20.0.53 and port 53` | Cache, DoH/DoT, DNS qua resolver khác |
| TCP/QUIC HTTPS | `tcp port 443 or udp port 443` + host cụ thể | Proxy 3128, HTTP/3 trên cổng khác |
| ICMP PMTUD | `icmp or icmp6` trong cửa sổ hẹp | Dữ liệu TCP liên quan nếu không bắt kèm |
| Upstream backend | `host 10.30.0.25 and tcp port 8080` | Backend khác trong pool, NAT/TLS upstream port khác |
| IPv6 endpoint | `ip6 and host 2001:db8:20::80` + protocol | IPv4 fallback và router ICMPv6 ngoài host filter |

Trước khi tăng capture scope, hãy xác nhận **endpoint IP/port thực** từ route, socket và proxy logs. Một filter sai có thể cho file rỗng, khiến người điều tra quy lỗi nhầm.

### 5.2. Wireshark display filter không xóa khỏi file

Trong Wireshark:

```text
ip.addr == 203.0.113.80
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
dns.qry.name contains "example.com"
http.request.method == "GET"
tls.handshake.type == 1
```

Các expression trên chỉ **ẩn/hiện packets khi xem**. Nếu người dùng bấm Save file gốc hoặc chia sẻ PCAP ban đầu, những packets bị ẩn vẫn còn trong dữ liệu.

**Phân biệt bốn thao tác:**

1. **Capture filter:** không ghi packet nằm ngoài bộ lọc.
2. **Display filter:** chỉ thay đổi những gì màn hình đang hiển thị.
3. **Export selected/displayed packets:** tạo file mới chứa tập packets đã chọn, **nhưng bytes của từng packet vẫn nguyên** trừ khi có bước xử lý khác.
4. **Redaction/anonymization/truncation:** thay, xóa hoặc rút ngắn dữ liệu; cần kiểm chứng và ghi phương pháp.

Một file nhìn “chỉ còn DNS” trên giao diện Wireshark không tự trở thành file chỉ chứa DNS đã xử lý.

## 6. Những gì snaplen có thể bảo vệ — và không thể

### 6.1. Truncation cắt packet bytes, không đọc hiểu secret

Giả sử một HTTP plaintext request:

```http
POST /orders?customer_id=demo-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <REDACTED-DEMO>
Cookie: session=<REDACTED-DEMO>
Content-Type: application/json

{"account":"demo","amount":100}
```

Nếu snaplen đủ dài để lưu IP/TCP header và **một phần HTTP header**, token vẫn có thể xuất hiện ngay đầu payload. Nếu snaplen ngắn hơn, có thể cắt token nhưng vẫn giữ query string `customer_id=...` hoặc Host. Snaplen **không phân loại nhạy cảm theo nội dung**, chỉ cắt theo byte offset.

Tương tự, một token rất ngắn trong UDP DNS query hay một secret trong TCP options/proprietary header có thể nằm ngay gần đầu packet.

### 6.2. Khó khăn với IPv6 và tunnel

Với IPv6, extension headers làm vị trí TCP/UDP thay đổi. Với VXLAN/GRE, inner L3/L4 header xuất hiện sau outer headers; snaplen thấp có thể chỉ giữ outer UDP và không đủ xác định ứng dụng cần chẩn đoán.

**Nguyên tắc:** Nếu chọn snaplen header-only, phải đo lại xem file còn **đủ để trả lời câu hỏi**: có TCP flags? đúng src/dst? đủ VLAN/tunnel metadata? còn chỗ chứng minh SYN-ACK/PMTUD? Nếu không đủ, tăng trong phạm vi được duyệt hoặc dùng nguồn log/capture khác.

### 6.3. Header-only vẫn là dữ liệu nhạy cảm

Một file chỉ còn IP, port, timestamp, DNS, SNI có thể làm lộ:

- Kết nối tới hệ thống thanh toán, quản trị, dịch vụ nội bộ.
- Thời điểm đăng nhập hoặc phát sinh sự kiện nghiệp vụ.
- Cặp tenant/source ↔ API.
- Patterns giúp nhận diện hệ thống hoặc phiên hoạt động.

Do đó, **header-only ≠ public**. Vẫn cần phân loại, mã hóa, access control và retention.

## 7. Chuẩn bị nơi lưu trước khi nhấn Start

Một quy trình thu có kiểm soát phải chuẩn bị **trước khi dữ liệu xuất hiện**.

### 7.1. Danh sách kiểm tra pre-capture

- **Mục đích:** câu hỏi kỹ thuật và incident ID.
- **Chủ sở hữu:** ai phê duyệt, ai vận hành, ai nhận kết quả.
- **Phạm vi:** interface, namespace, IP/port, protocol, duration, snaplen.
- **Mức dữ liệu:** header-only hay payload, có người dùng/tenant nào bị ảnh hưởng.
- **Quyền:** tài khoản/service được phép thu, không lạm dụng quyền root rộng.
- **Nơi lưu:** volume mã hóa, ACL, dung lượng/quota và retention.
- **Kênh truyền:** đường upload/download đã được phê duyệt.
- **Cơ chế phân tích:** công cụ nội bộ hay bên thứ ba; có được đưa dữ liệu ra ngoài không.
- **Phương án dừng:** Ctrl-C/time limit/stop trigger, xử lý khi hết dung lượng.
- **Hậu kiểm:** hash, tạo bản chia sẻ, kiểm tra secret và xóa đúng hạn.

### 7.2. Phân quyền ở thư mục lưu

Trên Linux, những lệnh sau là **ví dụ cho môi trường/đường dẫn đã được quản trị phê duyệt**, không phải chỉ thị tự thiết lập trên host production:

```bash
# Xem quyền hiện có; chỉ đọc.
stat /secure/incident
ls -ld /secure/incident
getfacl /secure/incident

# Sau khi capture được tạo, đọc metadata và quyền file.
stat /secure/incident/flow-01.pcap
ls -l /secure/incident/flow-01.pcap
```

Việc tạo/chỉnh quyền trong production phải theo quy trình của tổ chức. `umask 077` có thể hữu ích khi chạy công cụ trong môi trường kiểm soát để file mới không đọc được bởi group/others, nhưng không thay thế ACL/volume encryption và không bảo đảm mọi công cụ tạo file với cùng semantics.

### 7.3. Những vị trí không nên dùng theo mặc định

- Thư mục Downloads/Desktop của máy cá nhân không quản lý.
- Public object bucket hoặc file share có link chia sẻ không giới hạn.
- Ticket hỗ trợ cho phép mọi cộng tác viên/đối tác xem.
- Pastebin, upload trang phân tích PCAP công khai, nhóm chat không có DLP/retention.
- CI artifacts tự xuất bản hoặc log máy build có quyền rộng.
- Volume tạm không mã hóa có backup/snapshot ngoài phạm vi phê duyệt.

Nếu file đã tồn tại ở vùng lưu thiếu bảo vệ, ưu tiên **hạn chế truy cập theo quy trình và báo cho chủ sở hữu bảo mật**, không tự xóa bằng cách khiến chuỗi bằng chứng bị mất.

## 8. Thu và phân tích: giữ bản gốc, tạo bản làm việc

### 8.1. Hai bản với vai trò khác nhau

```text
CAPTURE ORIGINAL (restricted)
  - byte nguyên vẹn, chỉ người có quyền
  - hash + nguồn + thời gian + lệnh/filter
  - dùng cho kiểm chứng nội bộ

          |
          | phân loại/giảm dữ liệu/ẩn danh trong môi trường được phép
          v

SHAREABLE DERIVATIVE (restricted-by-purpose)
  - gói được chọn, payload cắt/redact/anonymize nếu phù hợp
  - hash riêng + phương pháp xử lý + giới hạn kết luận
  - chỉ người nhận và kênh được phê duyệt
```

Không chỉnh sửa và lưu đè **original** nếu nó là chứng cứ cần giữ theo incident policy. Mỗi bản dẫn xuất cần tên định danh, hash và manifest riêng; quyền truy cập có thể khác original nhưng vẫn không mặc định “public”.

### 8.2. Kiểm tra tính toàn vẹn bằng hash

```bash
# Tạo fingerprint để đối chiếu với bên nhận, không mã hóa file.
sha256sum /secure/incident/flow-01.pcap

# Xác nhận file nhận được có cùng hash theo kênh tin cậy.
sha256sum /secure/incident/flow-01-received.pcap
```

Trên Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\Secure\Incident\flow-01.pcap'
```

Hash **không thay thế chữ ký số, access control hoặc mã hóa**. Kẻ tấn công có quyền đổi cả file lẫn một chuỗi hash chưa được xác thực vẫn có thể đánh lừa người nhận. Để tăng tin cậy, trao đổi hash qua **kênh có danh tính xác thực**, hoặc dùng cơ chế lưu trữ/audit được tổ chức quản lý.

### 8.3. Tên file và manifest

Không đặt tên file bằng email, token, số tài khoản hoặc user ID nhạy cảm. Ví dụ hợp lý:

```text
INC-2042-capture-original.pcapng
INC-2042-packets-selected.pcapng
INC-2042-metadata-only.txt
```

Manifest mẫu (đây là **nội dung báo cáo minh họa**, không phải file bắt buộc tạo):

```text
Incident ID       : INC-2042
Capture owner     : Nhóm mạng theo ca trực
Purpose           : Kiểm tra TCP SYN/SYN-ACK trên upstream 443
Point             : Host app-01, namespace host, interface ens160
Scope             : 203.0.113.80 TCP/443, 20s, snaplen 128
Time window       : 2026-12-08 09:10:00–09:10:20 ICT (UTC+07:00)
Clock             : NTP synchronized (đã xác minh)
Command/filter    : Đã lưu trong ticket bảo mật
Dropped packets   : 0 theo tcpdump counter (không bảo đảm mọi nơi không loss)
Original hash     : SHA256=<hash thực, không tự bịa>
Classification    : Internal restricted / metadata nhạy cảm
Storage owner     : Incident evidence vault
Retention         : Theo chính sách áp dụng, có ngày hết hạn cụ thể
Sharing allowed   : Nhóm xử lý incident đã chỉ định
Derivative status : Chưa xuất bản cho bên ngoài
```

Ghi rõ timezone, nguồn, version công cụ và những giới hạn của bộ lọc. **Một PCAP không có manifest có thể bị diễn giải sai vị trí và thời điểm bắt**, gây quyết định kỹ thuật sai.

## 9. Chọn packet để tạo bản dẫn xuất, không gửi toàn bộ khi không cần

### 9.1. Trước hết phân tích nội bộ trên bản hạn chế

Một flow lớn có thể chứa nhiều dữ liệu người dùng. Nếu chỉ cần chứng minh packet TCP SYN đi ra và SYN-ACK không về, bản báo cáo có thể gồm:

- Một bảng timestamp/5-tuple/TCP flags đã thay IP bằng nhãn khi được phép.
- Screenshots đã **ẩn thông tin trong hình ảnh xuất cuối cùng**, không chỉ blur trong layer có thể khôi phục.
- Bản trích packet nhỏ phù hợp, sau bước xem xét dữ liệu nhạy cảm.

Một đoạn log đã lọc và timestamp đôi khi là đủ; **không bắt buộc đính kèm PCAP**.

### 9.2. Lọc packets từ file có sẵn

Ví dụ đọc file original và ghi **file dẫn xuất chỉ chứa traffic đích** trong không gian làm việc được cấp phép:

```bash
# BPF read-filter: chỉ giữ những packets khớp host và cổng TCP 443.
tcpdump -r /secure/incident/original.pcap \
  -w /secure/incident/selected.pcap \
  'host 203.0.113.80 and tcp port 443'
```

**Điều lệnh này làm:** chọn các packets khớp điều kiện. **Điều lệnh không làm:** xóa Authorization/Cookie/body trong những packet được giữ; không ẩn IP/hostname; không kiểm tra dữ liệu cá nhân. File dẫn xuất vẫn có thể nhạy cảm như original.

### 9.3. Chọn packets bằng Wireshark không phải xóa payload

Quy trình thủ công trong môi trường nội bộ:

1. Mở original bằng công cụ được phép và đã cập nhật.
2. Áp display filter cho đúng TCP/UDP stream và packet range.
3. Xác nhận chỉ bao gồm flow cần chẩn đoán.
4. Dùng tính năng export selected/displayed packets **thành một bản dẫn xuất mới**, giữ original riêng.
5. Mở lại file dẫn xuất trong một phiên/thiết bị được phép và **xem toàn bộ packets/decoded fields**.
6. Kiểm tra xem còn HTTP payload, DNS QNAME, TLS metadata hoặc địa chỉ nhạy cảm không.
7. Chỉ chia sẻ sau khi phân loại và phê duyệt.

**Không** chỉ chụp màn hình “đã filter” rồi giả định file nguồn an toàn để đính kèm.

### 9.4. Truncation trên bản dẫn xuất

Một số phiên bản công cụ như `editcap` hỗ trợ giới hạn packet length khi ghi file mới. Cú pháp tùy phiên bản, phải xác nhận `editcap -h` trên môi trường được phép và kiểm tra tệp kết quả, **không chuyển bản cắt ngắn thành “đã ẩn danh”**.

Ví dụ ý tưởng:

```text
original.pcap  -> chọn đúng TCP stream -> copy dẫn xuất
               -> truncate packet bytes theo yêu cầu
               -> kiểm tra nội dung + định dạng + hash
               -> xuất metadata/report cho bên nhận
```

**Quan trọng:** Cắt byte ở cuối packet có thể phá khả năng decode/reassemble payload, có thể ảnh hưởng checksum/tính nhất quán khi phân tích. Trong troubleshooting, nên ghi rõ “truncated for privacy; payload analysis unavailable” để người nhận không suy rằng packet trên dây bị cắt thật.

## 10. Ẩn danh IP/MAC/hostname: cần xử lý cả cấu trúc và ngữ cảnh

### 10.1. Vì sao thay chuỗi thô không an toàn?

Một IP `10.10.1.15` có thể xuất hiện ở:

- IPv4 header source/destination.
- Payload của ICMP error trích gói gốc.
- ARP/ND metadata hoặc GRE/inner tunnel.
- DNS answer, HTTP headers hoặc ứng dụng gửi IP dạng text.
- Packet comments, interface names, capture metadata.
- Log/manifest/screenshot đính kèm.

Thay chuỗi bằng text editor trên file PCAP binary có thể **làm hỏng định dạng** và bỏ sót dạng nhị phân. Không coi find-and-replace là phương pháp anonymization được kiểm chứng.

### 10.2. Tính nhất quán khi ẩn danh

Để bảo toàn khả năng phân tích flow, một ánh xạ nên:

- **Ổn định trong phạm vi dữ liệu được cho phép:** cùng địa chỉ trong cùng dataset được thay giống nhau.
- **Không làm lộ danh sách ánh xạ bí mật** cho bên nhận không có quyền.
- Có thể bảo toàn quan hệ được yêu cầu, như tất cả packets cùng client vẫn cùng alias.
- Không làm thay đổi vai trò source/destination, protocol, port và trình tự packets mà không ghi chú.
- Có kế hoạch khi cần nối các captures trước/sau NAT hoặc hai ngày khác nhau; không mặc định cùng pseudonym được phép giữ xuyên mọi incident.

Ví dụ báo cáo sau thay thế:

```text
Original (restricted):
  10.10.1.15:51500 -> 203.0.113.80:443 SYN

Shareable narrative:
  CLIENT-A:51500 -> SERVICE-VIP:443 SYN
  09:10:07.351: SYN sent, no corresponding SYN-ACK
```

Một bản tường thuật với nhãn có thể đủ và an toàn hơn việc cố phát hành PCAP đã “rewrite” phức tạp.

### 10.3. Anonymization không tự loại nguy cơ tái nhận dạng

Ngay cả khi IP đã thay, **hostname, thời gian, payload, packet sizes và lưu lượng đặc thù** có thể giúp nhận diện tenant hoặc dịch vụ. MAC OUI có thể tiết lộ vendor/thiết bị; TCP options và certificates có thể làm lộ chi tiết hệ thống.

Một bản có pseudonym nhưng có thể nối lại với người thật/thiết bị thật bằng thông tin phụ vẫn cần được coi là dữ liệu có kiểm soát. Phân biệt **ẩn danh thật sự** với **pseudonymization**.

### 10.4. Công cụ anonymize và nguy cơ sửa sai checksums

Một số công cụ có thể rewrite địa chỉ trong PCAP và tính lại checksums liên quan. Tuy nhiên:

- Không phải mọi protocol nội/ngoại tunnel đều được hỗ trợ.
- Đổi địa chỉ ở outer IP không đồng nghĩa đã đổi inner IP.
- Protocol có tính toàn vẹn/mã hóa có thể không còn decode hoặc verify đúng.
- DNS QNAME, SNI, HTTP Host, certificate SAN, application payload vẫn có thể giữ nguyên.
- Những trường hợp tạo hash/path-specific detection có thể bị thay đổi.

Vì vậy **không phát hành file dựa chỉ vào thông báo “anonymize complete”**. Cần quy trình kiểm chứng và người phê duyệt dữ liệu.

## 11. Kiểm tra file dẫn xuất trước khi chia sẻ

### 11.1. Quy trình kiểm chứng hai tầng

**Tầng kỹ thuật:**

1. File mở được bằng công cụ PCAP/PCAPNG dự kiến.
2. Đúng capture point/time window/số packets đã chọn.
3. Không còn các flows ngoài phạm vi.
4. Các trường chẩn đoán cần thiết (TCP flags, timings, directions) còn đầy đủ.
5. Nếu đã rewrite, mapping nhất quán và packet checksums/decoding có thể diễn giải.
6. Có hash và manifest cho **bản dẫn xuất**, khác hash original nếu đã thay đổi.

**Tầng bảo mật/riêng tư:**

1. Kiểm tra các địa chỉ/hostname/ports/token/identifier cần ẩn.
2. Xem **payload và reassembled streams** khi có quyền; secret có thể nằm ở nhiều TCP segments.
3. Xem HTTP headers, query parameters, DNS TXT, gRPC metadata và packet comments nếu có.
4. Xem metadata/pcapng blocks như tên interface, description hoặc ghi chú.
5. Xem các file đi kèm: CSV/JSON, TLS key log, screenshot, manifest và ticket.
6. Ghi lại **rủi ro còn lại**, không tuyên bố “hoàn toàn vô danh” nếu chưa có cơ sở.

### 11.2. Không chỉ dùng grep để chứng minh sạch

`grep -a` hoặc strings trên PCAP có thể giúp phát hiện **một số ASCII secrets**, nhưng:

- Token có thể ở nhị phân hoặc nén, được chia across packets.
- Text có thể bị mã hóa hoặc dùng charset khác.
- Dữ liệu có thể nằm trong pcapng options hoặc custom blocks.
- IPv4/IPv6 ở dạng binary sẽ không xuất hiện như chuỗi dễ tìm.
- TLS encrypted payload không cho phép kiểm chứng nội dung bằng cách nhìn plaintext, nhưng metadata vẫn có thể nhạy cảm.

Kết quả “không grep thấy token” **không chứng minh file không có thông tin nhạy cảm**.

### 11.3. Kiểm tra sau khi export

Ví dụ các bước đọc-only:

```bash
# In tổng quan packets (có thể lộ metadata lên terminal/log);
# chỉ chạy trong môi trường nội bộ được phép.
capinfos /secure/incident/selected.pcap

# Kiểm tra nhanh protocol hierarchy/counters nếu công cụ có sẵn.
tshark -r /secure/incident/selected.pcap -q -z io,phs

# Liệt kê conversations trong file dẫn xuất.
tshark -r /secure/incident/selected.pcap -q -z conv,tcp
```

Các lệnh giúp phát hiện **flow dư thừa**, không phải là chứng nhận dữ liệu đã redact. Thêm review thủ công/quy trình DLP phù hợp với loại dữ liệu. Khi terminal output bị thu trong log của shell/CI, bản output cũng có thể cần bảo vệ.

## 12. Quyền chia sẻ: ai cần gì, dùng bản nào?

Không dùng một link “ai có link cũng xem được” cho mọi đối tượng. Trước khi gửi, hỏi:

1. **Người nhận là ai?** On-call nội bộ, nhóm bảo mật, nhà cung cấp, đối tác hay kênh công khai?
2. **Mục đích cụ thể?** Xác định TCP retransmission hay giải mã HTTP payload?
3. **Họ cần raw packets hay báo cáo tóm tắt đủ?**
4. **Đã có phê duyệt cho nội dung và vùng lưu bên ngoài chưa?**
5. **Kênh truyền có mã hóa, xác thực, hạn dùng và audit không?**
6. **Có NDA/DPA/hợp đồng hoặc quy định nội bộ liên quan không?** Trả lời theo chính sách của tổ chức, không suy đoán luật áp dụng từ vị trí địa lý.
7. **Sau khi nhận, bên đó được giữ bao lâu, có quyền chuyển tiếp không?**
8. **Ai chịu trách nhiệm thu hồi/xóa bản phát hành và xác nhận?**

### 12.1. Ma trận chia sẻ thực hành

| Người nhận | Ưu tiên chia sẻ | Điều kiện cần trước khi chia sẻ nhiều hơn |
|---|---|---|
| Kỹ sư cùng incident | Log/metadata, PCAP chọn lọc qua kho nội bộ | Quyền theo vai trò, ticket, audit, retention |
| Nhóm mạng/bảo mật | PCAP phần có liên quan đến rule/flow | Need-to-know, secure workspace, evidence handling |
| Nhóm phát triển ứng dụng | Timestamps, request ID, HTTP/TLS stage, sanitized trace | Payload chỉ nếu thật sự cần và được cấp quyền |
| Nhà cung cấp thiết bị | Sanitized reproduction/PCAP tối thiểu | Approval vendor-sharing, hợp đồng/kênh upload hạn chế |
| Đối tác khác tổ chức | Báo cáo/redacted evidence | Approval dữ liệu/đối tác, mục đích, recipient, retention |
| Kênh chat/ticket rộng | Tổng hợp kỹ thuật, pseudonyms | Không đính kèm raw PCAP mặc định |
| Công cụ AI hoặc dịch vụ phân tích ngoài | Mô tả/synthetic data, không raw file | Chỉ dùng dữ liệu thật nếu tổ chức cho phép rõ ràng và kiểm soát đầy đủ |

**Không được giả định** “nền tảng có TLS và mật khẩu” đủ để được gửi dữ liệu khách hàng ra ngoài. Cần đúng **phạm vi xử lý, danh tính người nhận và chính sách tổ chức**.

### 12.2. Kênh truyền và kiểm soát

Ưu tiên công cụ chính thức hỗ trợ:

- **Authentication/SSO**, MFA nếu phù hợp.
- ACL theo nhóm/ticket, least privilege.
- Mã hóa trong truyền và khi lưu, quản lý khóa theo chính sách.
- Audit logs: upload, download, share, revoke, delete.
- Thời hạn chia sẻ và thu hồi truy cập.
- Kiểm soát việc tải xuống/forward sang hệ thống khác nếu nền tảng hỗ trợ.
- Cơ chế phản hồi incident/đối tác qua một đầu mối có trách nhiệm.

Một file đã tải xuống máy người nhận có thể **không biến mất** chỉ vì bạn thu hồi link. Vì vậy cần hạn chế phát hành ngay từ đầu.

### 12.3. Không dán trực tiếp output nhạy cảm

Ngoài file PCAP, các bản sao phái sinh cũng có thể nhạy cảm:

- `tshark -V` in nhiều fields và payload.
- “Follow TCP Stream” có thể chứa Authorization, Cookie, body.
- Screenshot có nguyên token hoặc địa chỉ.
- CSV/JSON export từ Wireshark.
- Log CLI được tự động ghi vào terminal recording hoặc ticket.

Trước khi paste kết quả vào chat, **che thông tin trong bản xuất** và kiểm tra không còn secrets trong text hoặc ảnh. Không lấy việc một thông điệp “tự hủy” trong ứng dụng chat làm bảo đảm bảo mật đầy đủ.

## 13. Chain of custody: bảo toàn chứng cứ và khả năng kiểm tra lại

Khi PCAP được dùng để kết luận nguyên nhân hoặc phục vụ incident nghiêm trọng, phải có khả năng trả lời: **ai đã thu gì, tại đâu, khi nào, bằng công cụ nào, sau đó ai đã xử lý hoặc nhận bản nào?**

### 13.1. Sơ đồ chuỗi bàn giao

```mermaid
flowchart LR
    A["Approval và scope<br/>Incident ID"] --> B["Capture tại điểm đã chọn<br/>Quyền và thời hạn"]
    B --> C["Restricted original<br/>Hash + manifest"]
    C --> D["Analysis trong môi trường cho phép"]
    D --> E["Derived minimal evidence<br/>Select / redact / verify"]
    E --> F["Approval theo recipient và mục đích"]
    F --> G["Encrypted transfer + ACL + audit"]
    G --> H["Expiry / revoke / delete / audit record"]
```

Hash original giúp nhận diện byte nguyên vẹn trong quá trình lưu/bàn giao. Mỗi thao tác tạo file mới phải làm phát sinh **hash mới**, không sửa báo cáo thành “file vẫn giống original” nếu đã truncate/anonymize.

### 13.2. Mẫu sổ bàn giao

| Mốc | Người/nhóm | Tác vụ | Dữ liệu | Bằng chứng |
|---|---|---|---|---|
| 09:00 | Incident owner | Phê duyệt scope 20s/TCP 443 | Chưa có dữ liệu | Ticket approval |
| 09:10 | Network on-call | Thu trên `ens160` | Original PCAP | Capture command, clock, hash |
| 09:15 | Analyst | Phân tích SYN/SYN-ACK | Original restricted | Read access audit |
| 09:20 | Analyst | Tạo summary và selected packets | Derivative | Filter, review, hash mới |
| 09:30 | Security reviewer | Phê duyệt bản gửi vendor | Derivative only | Approval event |
| 09:35 | Support owner | Upload kênh hãng có hạn dùng | Derivative | Recipient và audit ID |
| Hạn cuối | Evidence owner | Retention/delete theo policy | Cả hai bản | Deletion/retention record |

Thời gian là **ví dụ minh họa**, không phải một SLA mặc định cho mọi tổ chức.

### 13.3. Tính toàn vẹn khác tính bí mật

- **Hash/checksum** kiểm tra thay đổi byte; không mã hóa.
- **Encryption** hạn chế người không được phép đọc dữ liệu; không tự giải quyết chia sẻ sai người.
- **ACL/identity** giới hạn truy cập; không bảo đảm bản sao đã tải sẽ bị thu hồi.
- **Audit logs** ghi hành động; không ngăn rò rỉ nếu quyền quá rộng.
- **Retention/deletion** giảm thời gian phơi bày; phải xét backup/snapshot/legal hold theo policy.

Một quy trình mạnh kết hợp nhiều biện pháp, thay vì dựa vào một tính năng.

## 14. Bảo mật khi dùng TLS key log và dữ liệu giải mã

### 14.1. TLS key log có thể thay đổi hẳn độ nhạy

Khi ứng dụng hỗ trợ xuất session secrets để debug TLS, file key log có thể cho phép Wireshark giải mã **những phiên phù hợp** nếu có cả packet capture. Vì vậy:

- **Không tự ý bật** cơ chế xuất TLS keys/secrets trên production.
- Không thêm key log vào attachment cùng PCAP vì “Wireshark cần đọc HTTP”.
- Không lưu key log cùng thư mục chia sẻ rộng.
- Nếu buộc phải thu, cần **mục đích/phê duyệt riêng**, phân quyền hẹp, retention ngắn và người quản lý khóa.
- Không yêu cầu người dùng gửi private key server hoặc token ứng dụng để giải quyết vấn đề TCP connect.

Để xác định TCP SYN timeout hoặc TLS certificate verify failure, thông thường không cần giải mã HTTP payload.

### 14.2. SNI, chứng chỉ và trust store vẫn có thể nhạy cảm

TLS ClientHello có thể cho biết SNI khi không dùng ECH; chứng chỉ có thể để lộ SAN nội bộ trong TLS versions/config tương ứng. Không đính kèm toàn bộ handshake của nhiều dịch vụ nếu mục tiêu chỉ là xác định **ClientHello có rời client không**.

### 14.3. Không trộn các loại secret

- **TLS session secrets/key log** dùng để phân tích một số luồng đã mã hóa.
- **Private key certificate** là một bí mật dài hạn có rủi ro khác và không phải yêu cầu mặc định.
- **HTTP Authorization token** là credential ứng dụng.
- **SSH keys** hoặc kubeconfig tokens là credential quản trị.

Các loại này phải được bảo vệ theo chính sách riêng; không lấy việc một file được gắn nhãn “debug” để hợp thức hóa chuyển giao secrets.

## 15. PCAPNG metadata, custom blocks và tệp đi kèm

### 15.1. PCAPNG có nhiều metadata hơn PCAP truyền thống

Tùy công cụ, PCAPNG có thể chứa:

- Interface Description Blocks: tên interface, loại link, options.
- Timestamp resolution và thông tin nhiều interfaces.
- Comments của packet/section.
- Thông tin ứng dụng tạo capture, OS, hardware hoặc tên host ở mức metadata.
- Name Resolution Blocks hoặc các options khác nếu được ghi.
- Secrets blocks trong những kịch bản/công cụ cho phép lưu decryption secrets.

**Không khẳng định mọi PCAPNG đều có tất cả các trường trên.** Nhưng khi tạo bản dẫn xuất để gửi bên ngoài, cần **kiểm tra metadata** ngoài packet payload. Một file chỉ có các packet “vô hại” vẫn có thể vô tình ghi hostname operator hoặc path của hệ thống trong comments.

### 15.2. File kèm theo có thể làm mất hiệu lực redaction

Ví dụ một analyst đã ẩn IP trong PCAP nhưng đính kèm:

```text
capture-anonymized.pcapng
nat-mapping-original.csv
gateway-access-logs.txt
tls-session-secrets.log
wireshark-follow-stream.png
incident-report.md
```

Bản `nat-mapping-original.csv` có thể phục hồi toàn bộ ánh xạ IP; `tls-session-secrets.log` tăng khả năng đọc payload; screenshot có thể lộ token. Khi kiểm tra phát hành, phải xét **toàn bộ gói tài liệu/attachments**, không chỉ một file PCAP.

### 15.3. Khi dùng ZIP/encrypted archive

Lưu file trong ZIP có mật khẩu chỉ giúp nếu phương thức mã hóa đủ mạnh và mật khẩu được truyền qua kênh khác. Không dùng ZIP cổ điển thiếu mã hóa hiện đại như giải pháp mặc định. Bản archive còn cần ACL, retention và audit.

Một filename, password hint hay comments trong archive vẫn có thể tiết lộ mục đích; và việc mã hóa file **không cấp quyền tự động** để gửi dữ liệu cho người không có thẩm quyền.

## 16. Quy trình chia sẻ với nhà cung cấp hoặc đối tác

### Bước 1 — Viết câu hỏi kỹ thuật cho vendor

Ví dụ:

> “Tại FW-LB, vì sao cùng 5-tuple sau NAT có SYN ingress nhưng không có SYN egress, trong khi policy log ghi allow?”

Nếu nhà cung cấp chỉ cần giải thích TCP flags và flow state, có thể gửi **summary, packet timing và sanitized tuples**, không cần HTTP payload.

### Bước 2 — Xác nhận phạm vi được phép chia sẻ

Hỏi chủ dữ liệu, bảo mật và owner incident: tệp có chứa customer traffic không? Vendor có vai trò được chấp thuận không? Có yêu cầu NDA/processing terms, data location, retention, giới hạn forward không? Không suy rằng hợp đồng support chung cho phép mọi raw PCAP.

### Bước 3 — Tạo synthetic/minimal reproduction khi có thể

Nếu có môi trường lab tạo lại được cùng hiện tượng với địa chỉ tài liệu và payload giả, ưu tiên lab PCAP. Tuy nhiên synthetic PCAP chỉ chứng minh cơ chế trong lab, **không thay thế** bằng chứng production khi cần xác minh root cause của incident thật. Ghi rõ dữ liệu nào synthetic.

### Bước 4 — Tạo bản dẫn xuất và xác minh

Chọn đúng packets, xử lý địa chỉ/hostname/payload theo yêu cầu, kiểm tra metadata và files kèm. Mở lại bản xuất, xác minh một người không biết original vẫn có thể đọc được phần kỹ thuật cần thiết và không thấy fields không nên nhận.

### Bước 5 — Phê duyệt, chuyển và ghi audit

Chỉ upload qua cổng/vendor portal được phê duyệt có access control, expiration và audit. Ghi recipient/account, case ID, hash, classification, thời điểm, phạm vi cho phép. Không dùng public URL hoặc gửi file đến địa chỉ cá nhân nếu không có quyền.

### Bước 6 — Theo dõi và thu hồi

Sau khi vendor chẩn đoán xong, xác nhận kết quả, quyền truy cập và lịch xóa của bản đã gửi theo thỏa thuận/chính sách. Thu hồi link nội bộ **không bảo đảm file đã tải xuống bị xóa**; cần quy trình với người nhận.

## 17. Xử lý khi PCAP bị chia sẻ nhầm

Không nên coi rò rỉ PCAP như một lỗi “chỉ gửi nhầm file kỹ thuật”. Quy trình chung là:

1. **Dừng chia sẻ tiếp** và thông báo cho đầu mối bảo mật/incident owner theo quy trình.
2. **Ghi sự kiện có thật:** file nào/hash nào, ở đâu, gửi lúc nào, recipient/link ACL, số lượt tải nếu biết.
3. **Hạn chế truy cập/thu hồi link** trong phạm vi quyền được phê duyệt, không tự hứa bản tải xuống đã biến mất.
4. **Đánh giá dữ liệu có thể bị lộ:** token, session cookie, HTTP plaintext, thông tin khách hàng, IP/topology, TLS key logs, metadata.
5. **Bảo toàn audit và chứng cứ cần thiết**; không xóa vội log để che sự kiện. Xử lý xóa bản thừa theo chỉ đạo.
6. Nếu có credential/session secrets lộ, phối hợp chủ hệ thống để **thu hồi/rotate** theo mức độ ảnh hưởng và quy trình quản lý thay đổi.
7. Thực hiện nghĩa vụ thông báo/đánh giá pháp lý theo chính sách và luật áp dụng do nhóm phụ trách xác định; bài học không giả định một quy định duy nhất cho mọi tổ chức.
8. Cập nhật runbook: default capture scope, sharing permissions, review/approval, expiry và training.

**Điều không nên làm:** Tự chỉnh nội dung ticket để che việc gửi nhầm; tự xóa original thuộc hồ sơ incident; gửi tiếp file nhạy cảm cho nhiều người để hỏi “nó có chứa gì nguy hiểm không?”.

## 18. Bảy tình huống thực hành

### Tình huống A — Chỉ cần chứng minh SYN bị mất, nhưng đồng nghiệp muốn full capture

**Bối cảnh:** Client `10.10.1.15` kết nối `203.0.113.80:443` timeout. Đề xuất của một thành viên là bắt full payload toàn interface trong 30 phút.

**Đánh giá:** Câu hỏi cần xác minh là **SYN có rời client, có tới firewall, SYN-ACK có về không?** Không cần request bodies hoặc secrets. Bắt 20 giây, đúng host/port, snaplen metadata và hai phía ranh giới nghi ngờ thường là lựa chọn hợp lý hơn.

**Thực hành:**

```bash
sudo timeout 20 tcpdump -ni eth0 -s 128 \
  -w /secure/incident/tcp-handshake.pcap \
  'host 203.0.113.80 and tcp port 443'
```

Báo cáo: ghi route/point, TCP flags/time, capture loss và log firewall. Nếu cần thêm TLS handshake mới xem xét tăng scope theo approval.

**Bài học:** Độ lớn PCAP không quyết định chất lượng chẩn đoán; **đúng flow và đúng hai điểm** mới quan trọng.

### Tình huống B — PCAP bắt HTTP plaintext chứa bearer token

**Bối cảnh:** Một developer bắt TCP/8080 giữa ingress và backend để xem HTTP 502. Bản capture có request headers `Authorization: Bearer ...` và Cookie.

**Rủi ro:** Tệp là dữ liệu có credential, dù đích cuối người dùng dùng HTTPS; ingress đã terminate TLS và gửi HTTP plaintext nội bộ. Không được gửi raw file lên ticket support rộng hoặc bên ngoài.

**Hướng xử lý:** Hạn chế truy cập file, phân loại, lấy upstream status/timing/reset reason từ proxy log nếu đủ. Nếu cần packet sequence, tạo bản chỉ chứa các packet/byte cần thiết và review kỹ; credential xuất hiện trong phần bị giữ vẫn là rủi ro. Nếu đã chia sẻ nhầm, theo quy trình incident handling và cân nhắc thu hồi token cùng chủ hệ thống.

### Tình huống C — Header-only PCAP vẫn lộ hostname nhạy cảm

**Bối cảnh:** Capture `-s 160` chủ yếu là TLS ClientHello/metadata, không có HTTP body. Analyst nói “không có PII nên public được”. File cho thấy các tên `payroll.internal.example`, `admin.corp.example` và thời điểm truy cập.

**Phân tích:** SNI nếu hiển thị, DNS QNAME, IP và thời gian vẫn làm lộ topology và hoạt động. ECH nếu có cũng không xóa mọi metadata. Tệp vẫn cần phân loại và truy cập theo need-to-know.

**Kết luận:** “Không có payload” **không đồng nghĩa** “không có dữ liệu nhạy cảm”. Có thể chia sẻ summary với hostname đã thay alias thay vì raw PCAP.

### Tình huống D — Chỉ dùng display filter rồi gửi file gốc

**Bối cảnh:** Kỹ sư mở PCAP lớn trong Wireshark, áp `tcp.stream == 7`; màn hình chỉ còn một flow. Sau đó đính kèm file original vào email cho nhà cung cấp.

**Vấn đề:** Display filter chỉ thay đổi giao diện nhìn, **không xóa packets khác khỏi file gốc**. Vendor nhận tất cả traffic trong original.

**Cách sửa:** Export đúng selected/displayed packets thành derivative, kiểm tra file xuất có bao nhiêu conversations, xem payload/metadata, áp xử lý nhạy cảm theo approval, gửi qua kênh có kiểm soát. Nếu file raw đã gửi, kích hoạt quy trình chia sẻ nhầm; không chỉ xóa email ở phía người gửi.

### Tình huống E — PCAP đã thay IP nhưng vẫn có dữ liệu định danh

**Bối cảnh:** Công cụ anonymize thay IPv4 source/destination nhưng không sửa DNS QNAME, HTTP Host, MAC và comments trong PCAPNG. Vendor có thể nhận diện service/tenant.

**Phân tích:** Đổi IP ngoài packet không bảo đảm ẩn danh. Gói ICMP có thể chứa inner IP; các headers/payload vẫn có định danh. Một ánh xạ IP còn có thể bị nối ngược qua log đính kèm.

**Hướng xử lý:** Kiểm tra từng protocol/inner tunnel, metadata PCAPNG và attachments. Nếu không thể bảo đảm redaction toàn diện mà vẫn giữ giá trị chẩn đoán, ưu tiên **sanitized narrative hoặc synthetic reproduction** thay raw PCAP.

### Tình huống F — TLS key log được đính kèm “cho dễ debug”

**Bối cảnh:** Điều tra HTTP/2 request timeout. Analyst gửi `flow.pcapng` cùng TLS session key log đến nhóm ticket có quyền rộng.

**Rủi ro:** Với secret phù hợp, người nhận có thể giải mã nội dung của những TLS sessions liên quan. Đây là rủi ro khác xa chỉ thấy TCP flags.

**Hướng xử lý:** Không chuyển key log nếu chỉ cần xác minh TCP/TLS stage; thu hồi quyền truy cập nếu đã gửi, đánh giá exposure và chính sách secrets cùng đội bảo mật. Trường hợp cần giải mã thật sự phải có phê duyệt mục đích, giới hạn phiên, lưu tách biệt và retention rõ.

### Tình huống G — Vendor yêu cầu raw PCAP toàn ingress vì “chưa thấy lỗi”

**Bối cảnh:** Một vendor trả lời rằng sanitized PCAP thiếu payload. Người vận hành cân nhắc gửi full capture của API Gateway mang traffic nhiều tenants.

**Phân tích:** Nhu cầu thiếu bằng chứng có thể hợp lệ, nhưng full capture nhiều tenants vượt phạm vi tối thiểu. Trước tiên hỏi vendor **field/packet/stream nào họ cần**. Dùng một reproduction dành riêng hoặc thu một request/flow có kiểm soát, chỉ từ tenant/endpoint được phê duyệt. Có thể chia sẻ bổ sung **sau approval và review**, không vì một email support mà vượt quyền.

**Bài học:** Mở rộng phạm vi phải dựa trên câu hỏi kỹ thuật mới và quyền thích hợp, không dựa trên mong muốn “có tất cả để tiện tìm”.

## 19. Tình huống nâng cao: giữ chứng cứ mà không phát tán raw capture

Một incident khó: API có HTTP 504 sau 3 giây nhưng backend có thể đã xử lý đơn hàng. Nhà cung cấp LB cần biết tại sao response không về.

**Yêu cầu kỹ thuật thực:**

- Request/attempt ID và timeline.
- TCP sequence, ACK, retransmissions trên proxy→backend connection.
- Upstream connect/read timeout và LB session state.
- Backend có nhận request/gửi response/commit không.

**Không cần thiết theo mặc định:**

- Toàn bộ JSON đơn hàng.
- Authorization token, Cookie, personal address.
- Mọi request khác trên same multi-tenant proxy.
- TLS decryption secrets của toàn bộ application.

Bản bàn giao có thể là:

```text
Flow A (downstream):
  CLIENT-A -> GATEWAY:443
  HTTP 504 at 09:10:03.100

Flow B (upstream):
  GATEWAY:40110 -> BACKEND-B:8443
  09:10:00.100 request bytes sent
  09:10:01.200 ACK received
  09:10:03.100 gateway deadline expires
  09:10:04.100 backend logs commit completed

Evidence:
  - Header/timing-only selected packets for Flow B
  - Upstream logs with request/attempt IDs redacted as agreed
  - No HTTP body, Cookie, Authorization or TLS key log

Limit:
  - Cannot infer full application response from truncated PCAP
  - Backend commit must be confirmed from authorized app/DB logs
```

Thông điệp cần giữ: **dữ liệu tối thiểu vẫn có thể dẫn tới kết luận kỹ thuật mạnh**, và giới hạn của bản dẫn xuất phải được nêu ra để không có kết luận vượt chứng cứ.

## 20. Quy trình chuẩn từ yêu cầu thu đến hết hạn lưu

### Bước 1 — Ghi vấn đề và giả thuyết

Ví dụ “SYN rời client nhưng không nhận SYN-ACK sau LB”. Ghi source, dest, protocol, thời gian, tầng lỗi; không thu nếu chưa có mục tiêu.

### Bước 2 — Xem dữ liệu ít nhạy cảm đã đủ chưa

Kiểm tra DNS/log status, route, socket, firewall/LB counters hoặc proxy error log. Nếu đủ, ghi kết luận và **không tạo PCAP mới**.

### Bước 3 — Đánh giá dữ liệu có thể chạm tới

Có TLS termination hay HTTP plaintext? Interface chứa nhiều tenants? Có token/PII, DNS tên nội bộ hoặc traffic quản trị? Capture có cần được duyệt ở mức cao hơn không?

### Bước 4 — Xác định người chịu trách nhiệm và phê duyệt

Ai có quyền thu, ai được đọc, ai duyệt chia sẻ, retention đến lúc nào? Chọn máy/namespace/interface đúng theo đường ứng dụng.

### Bước 5 — Cấu hình giới hạn cụ thể

Chọn BPF filter, snaplen, duration, max packet/file size, volume mã hóa, ACL. Lệnh sẽ dùng được ghi trong ticket; không đặt credential trong command line/filename.

### Bước 6 — Thu đúng cửa sổ, ghi metadata

Bắt từ trước khi tái hiện một request đọc dữ liệu hợp lệ. Ghi timestamp/timezone, điểm bắt, NAT mapping, capture loss, tool/version. Dừng theo kế hoạch.

### Bước 7 — Bảo quản original

Lưu ở kho có kiểm soát, hash/manifest và quyền hạn chế. Không gửi original mặc định; không sửa byte original nếu cần bảo toàn chứng cứ.

### Bước 8 — Phân tích và tạo dẫn xuất

Dựa trên chính câu hỏi chẩn đoán, chọn gói tối thiểu. Nếu cần anonymization/redaction/truncation, thực hiện trong môi trường được phép và ghi lại biến đổi.

### Bước 9 — Kiểm tra nội dung và metadata của bản dẫn xuất

Mở lại file mới, kiểm tra protocol hierarchy/streams, payload, DNS, TLS metadata, pcapng options và attachments. Ghi giới hạn suy luận do đã cắt/xóa.

### Bước 10 — Chia sẻ theo mục đích, audit, hết hạn

Xác thực người nhận, approval và kênh được bảo vệ. Ghi hash/danh tính/time/share link, thiết lập expiry, kiểm tra retention/deletion/backup theo chính sách. Không để tệp “sống mãi” trong ticket/chat.

## 21. Mẫu hồ sơ chẩn đoán và chia sẻ PCAP

Tất cả địa chỉ, thời gian và tên dưới đây là minh họa:

```text
INCIDENT ID            : INC-DEMO-PCAP-010
Mục tiêu               : Xác định SYN/SYN-ACK mất ở đoạn client -> firewall
Service                : api.example.com:443 HTTPS
Nguồn thật             : Host app-01, 10.10.1.15, host netns
Đích                   : 203.0.113.80:443 TCP/IPv4
Capture điểm A         : app-01 eth0 outbound + inbound
Capture điểm B         : fw-edge inside/outside có quyền
Time window            : 2026-12-08 09:10:00–09:10:20 ICT (UTC+07:00)
Clock                  : NTP status được kiểm tra
Filter                 : host 203.0.113.80 and tcp port 443
Snaplen                : 128 bytes; đủ TCP flags/IP tuples cho mẫu không tunnel
Giới hạn               : 20 seconds, max 200 packets mỗi điểm
Application payload    : Không có nhu cầu lưu full HTTP/TLS body
NAT/proxy              : Chưa xác minh; mapping cần thu nếu có
Original storage       : Restricted evidence vault, encrypted/ACL
Original SHA256        : Chỉ điền hash thực sau khi thu
Packet loss counters   : Ghi theo output từng capture, không suy đoán
Kết quả                : Client SYN; FW ingress SYN; egress chưa thấy
Giới hạn suy luận      : Chưa có firewall DROP log, egress interface cần xác minh
Đề xuất phép thử       : FW policy counters, route và NAT/egress capture
Derivative             : Selected TCP flag/timing evidence; không chứa body
Derivative SHA256      : Hash thực sau khi tạo dẫn xuất
Data classification    : Restricted internal network metadata
Approved recipients    : Nhóm network on-call và security reviewer
External sharing       : Không có phê duyệt hiện tại
Retention owner        : Incident evidence owner
Retention end          : Theo chính sách áp dụng, ghi ngày cụ thể trong ticket
Deletion confirmation  : Sau hết hạn và xử lý backup/legal hold theo policy
```

### 21.1. Mẫu yêu cầu gửi dữ liệu

```text
Recipient              : Vendor support case CASE-DEMO-123
Question                : Giải thích SYN ingress nhưng thiếu egress
Data requested          : TCP flag/timestamp, NAT tuple nếu cần
Minimum alternative     : Timeline + sanitized table
Raw PCAP necessary?     : Chưa chứng minh
Potential exposure      : Internal IPs, timing, hostnames, session metadata
Sanitization plan       : Selected packets + payload review + IP aliases
Review                  : Security/data owner approval
Transfer channel        : Approved vendor portal, ACL, expiry, audit
Retention/redistribution: Giới hạn theo hợp đồng/chính sách
Status                  : Chưa gửi tới khi review PASS
```

### 21.2. Báo cáo chỉ có metadata thay vì PCAP

Nếu PCAP không được phép chia sẻ, nhóm hỗ trợ vẫn có thể nhận:

| Thời điểm minh họa | Source → Destination | Packet/kết quả | Điểm đo |
|---|---|---|---|
| 09:10:01.000 | CLIENT-A → VIP-A | TCP SYN | Client |
| 09:10:01.003 | CLIENT-A → VIP-A | TCP SYN | Firewall ingress |
| 09:10:01.003–09:10:02 | — | Không thấy SYN tại egress hợp lệ | Firewall egress |
| 09:10:02.000 | CLIENT-A → VIP-A | SYN retransmission | Client |
| 09:10:03.000 | — | Client connect timeout | Client app |

Kết luận báo cáo: **“Gói SYN đã được nhìn ở ingress nhưng chưa có bằng chứng egress; cần tra rule/drop counter, route và NAT để xác định điểm rơi”**. Không viết “firewall chắc chắn DROP” nếu chỉ dựa vào việc thiếu packet ở một capture.

## 22. Những sai lầm thường gặp

- **“Đã HTTPS nên PCAP không có gì nhạy cảm.”** Metadata/IP/SNI/timing vẫn nhạy cảm; capture ở nơi TLS termination có thể chứa plaintext.
- **“Dùng `-s 96` là đã anonymize.”** Snaplen cắt byte, không hiểu nội dung; token có thể nằm đầu payload.
- **“Display filter đã xóa các packet khác.”** Filter hiển thị không thay byte của original.
- **“Export selected packets là đã redact.”** Các packet được giữ có thể còn nguyên Authorization/Cookie/body.
- **“Thay địa chỉ IP là an toàn để public.”** DNS, SNI, MAC, comments, inner IP và payload có thể tái nhận dạng.
- **“Chỉ cần tìm chuỗi password bằng grep.”** Secrets có thể ở nhị phân, header khác, segment khác hoặc metadata.
- **“Tệp .pcapng chỉ là payload packets.”** PCAPNG có thể chứa interface names, comments, name resolution và thậm chí secrets blocks tùy công cụ.
- **“Hash SHA256 nghĩa file đã mã hóa.”** Hash dùng kiểm tra byte, không bảo vệ bí mật.
- **“File đã nén ZIP nên không ai đọc được.”** ZIP không nhất thiết có mã hóa mạnh; còn cần ACL và key management.
- **“Bật TLS key log để tiện debug TCP handshake.”** TCP flags không cần giải mã TLS; key log mở rộng dữ liệu có thể bị đọc.
- **“Đã thu được 10 phút thì gửi hết cho vendor.”** Hãy yêu cầu câu hỏi kỹ thuật cụ thể và chia sẻ tối thiểu.
- **“Chỉ một VLAN/source IP nên file không nhạy cảm.”** Dữ liệu có thể vẫn tiết lộ topology/identity và hoạt động.
- **“Gửi vào ticket nội bộ là an toàn tuyệt đối.”** Ticket có thể có quyền rộng, forward/export/backup.
- **“Đã revoke link nên người nhận không còn file.”** Bản tải xuống có thể còn tồn tại.
- **“Xóa file local là đã xóa hết.”** Backup, snapshot, mirror, cache và attachments có thể còn; phải theo retention policy.
- **“Cứ giữ mãi cho tiện lần sau.”** Tăng rủi ro và có thể trái mục đích ban đầu.
- **“Không có HTTP plaintext nên có thể gửi raw packet cho công cụ AI bất kỳ.”** Cần quyền phê duyệt và xét metadata, client/tenant privacy.
- **“Chia sẻ key log và private key server giống nhau.”** Cả hai đều nhạy cảm nhưng có tính chất/rủi ro khác, không được chuyển tùy tiện.
- **“Raw data càng nhiều thì phân tích càng tốt.”** Bắt sai interface/filter hoặc mất capture vẫn tạo kết luận sai; tối thiểu đúng điểm mới quan trọng.
- **“Nếu full PCAP giúp nhanh hơn thì khỏi cần approval.”** Quyền truy cập và chia sẻ là phần của quy trình, không phải tùy chọn.
- **“Chia sẻ một screenshot đã blur trên màn hình là đủ.”** Cần kiểm tra bản xuất/metadata, tránh lớp có thể khôi phục hoặc ảnh khác chưa che.
- **“Một file derivative chắc chắn vô hại vì tool báo success.”** Phải review protocol/metadata/payload và rủi ro còn lại.
- **“Phải xóa original ngay sau khi tạo bản sanitize.”** Nếu thuộc hồ sơ incident, giữ/xóa theo retention và chain-of-custody, không tự quyết.
- **“Lộ nhầm một PCAP chỉ cần nhờ người nhận xóa.”** Cần báo incident, audit, risk assessment và credential response nếu thích hợp.

## 23. Bài tập tự đánh giá

### Bài tập 1 — Giới hạn theo câu hỏi kỹ thuật

Bạn chỉ cần biết TCP SYN tới `203.0.113.80:443` có được trả SYN-ACK hay không. Có cần capture `-s 0` toàn interface trong 30 phút không?

**Đáp án:** Không. Ưu tiên capture 5-tuple liên quan, hai chiều, cửa sổ ngắn và snaplen đủ IP/TCP headers; dùng thêm điểm bắt phía firewall/server khi cần. Full payload không cần thiết để trả lời handshake.

### Bài tập 2 — HTTPS có thể làm lộ điều gì?

Một PCAP của TLS 1.3 không giải mã HTTP. Có thể chia sẻ công khai vì payload đã mã hóa không?

**Đáp án:** Không. IP, port, timing, packet sizes, DNS, TLS ClientHello/outer metadata, hostname có thể vẫn nhạy cảm. TLS 1.3 mã hóa phần lớn nội dung nhưng không làm PCAP mặc định trở thành public.

### Bài tập 3 — Display filter có xóa dữ liệu không?

Wireshark đang hiển thị `tcp.stream == 5`. Bạn gửi file `original.pcapng`. Người nhận chỉ thấy stream 5 không?

**Đáp án:** Không. Display filter không xóa packet khỏi original. Phải export selected/displayed packets thành file mới rồi kiểm tra nó; các packets còn lại trong bản xuất vẫn có thể chứa secrets.

### Bài tập 4 — Snaplen 128 có chắc không chứa token?

Một packet HTTP plaintext mang `Authorization: Bearer ...` gần đầu payload, bạn thu `-s 128`. Có chắc token không nằm trong file không?

**Đáp án:** Không. Snaplen cắt sau một số byte, không hiểu ranh giới “header kỹ thuật” và “header ứng dụng nhạy cảm”. Cần kiểm tra bytes thực, hoặc chọn nguồn evidence khác khi chỉ cần TCP flags.

### Bài tập 5 — Đổi IP đã đủ anonymize?

Bạn thay IPv4 source/dest trong PCAP nhưng DNS QNAME vẫn là `payroll.internal.example` và HTTP Host chứa tên tenant. Có nên gửi cho vendor không?

**Đáp án:** Chưa đủ cơ sở. Cần đánh giá lại QNAME/SNI/HTTP fields, MAC/inner IP, PCAPNG comments và các attachments; nếu không xử lý sạch mà vẫn bảo toàn giá trị kỹ thuật, dùng sanitized report hoặc synthetic reproduction.

### Bài tập 6 — Hash có giúp giữ bí mật không?

Bạn gửi raw PCAP qua public link và kèm SHA256. File có an toàn hơn về quyền truy cập không?

**Đáp án:** Không. SHA256 giúp xác minh nội dung không đổi nhưng không mã hóa, không xác thực quyền người tải. Phải dùng secure storage, ACL/SSO/MFA thích hợp, link expiry và kênh truyền được phê duyệt.

### Bài tập 7 — Full capture qua multi-tenant gateway

Một vendor yêu cầu toàn bộ traffic của API Gateway trong 1 giờ. Incident chỉ ảnh hưởng một backend, một request. Bạn nên làm gì?

**Đáp án:** Yêu cầu field/flow/packet thực sự cần; ưu tiên logs và một reproduction được phép, hoặc capture đúng upstream backend/incident window. Phê duyệt trước khi tăng scope và xem xét dữ liệu tenants khác, retention và vendor-sharing policy.

### Bài tập 8 — TLS key log trong attachment

Bạn cần chứng minh client gửi TCP SYN và nhận RST. Có nên đính kèm TLS key log không?

**Đáp án:** Không. SYN/RST nằm ở TCP và có thể được chẩn đoán bằng metadata. Key log là dữ liệu nhạy cảm cao, có thể cho phép giải mã một số TLS sessions tương ứng; chỉ thu/đưa khi có nhu cầu riêng được phê duyệt.

### Bài tập 9 — Không thấy log packet after filter

Một PCAP được thu với filter `tcp port 443`, nhưng ứng dụng dùng HTTP/3/QUIC trên UDP/443. File rỗng có chứng minh ứng dụng không gửi gì không?

**Đáp án:** Không. Filter không match QUIC/UDP. Xác định protocol thật, interface và IP/port, rồi xây filter phù hợp trong cửa sổ ngắn. Không mở toàn bộ capture khi chưa biết nguyên nhân.

### Bài tập 10 — Thư mục lưu trên máy cá nhân

Nhân viên tạo PCAP chứa traffic của khách hàng và tải xuống máy cá nhân để mở Wireshark, vì máy production không có GUI. Có nên làm vậy không?

**Đáp án:** Không mặc định. Phải theo chính sách tổ chức: môi trường phân tích được quản lý, encryption/ACL, duyệt chuyển dữ liệu và giới hạn endpoint. Có thể dùng công cụ CLI hoặc workspace phân tích an toàn thay vì máy cá nhân.

### Bài tập 11 — Thu hồi link có xóa bản sao không?

Bạn chia sẻ nhầm PCAP qua link công khai trong 2 giờ, sau đó xóa link. Có thể kết luận không ai có bản sao không?

**Đáp án:** Không. File có thể đã được tải hoặc sao chép. Cần audit, thông báo đầu mối bảo mật, đánh giá dữ liệu, yêu cầu người nhận xóa theo quy trình và xử lý secrets nếu lộ.

### Bài tập 12 — Giới hạn kỹ thuật của bản dẫn xuất

Bạn truncate PCAP để không còn HTTP body. Vendor nói không phân tích được HTTP response framing. Bạn có nên tuyên bố original cũng không có response body không?

**Đáp án:** Không. Truncation làm mất dữ liệu trong **bản dẫn xuất**, không phải chứng cứ response body chưa từng có trên dây. Nêu giới hạn “payload removed” và cân nhắc log/status khác hoặc một phép đo bổ sung có quyền.

### Bài tập 13 — Metadata PCAPNG

Sau khi xóa các HTTP packets, file PCAPNG vẫn có comments ghi hostname host quản trị và interface description. Có thể bỏ qua không?

**Đáp án:** Không. Phải review metadata/options, name resolution blocks, comments và secrets blocks nếu có. Packet selection không tự xóa metadata ở file container.

### Bài tập 14 — Tính nhất quán khi đổi tên IP

Bạn đổi IP client khác nhau ở hai PCAP phía trước/sau NAT, khiến kỹ sư không còn ghép được flow. Cần làm gì?

**Đáp án:** Tạo phương án pseudonym nhất quán theo scope cho phép, ghi NAT relationship trong mapping restricted hoặc sanitized report. Không gửi bảng ánh xạ bí mật cho người không có quyền; nêu rõ giới hạn khi anonymization làm mất khả năng correlate.

### Bài tập 15 — Chain of custody khi chỉnh file original

Một analyst mở original PCAP rồi lưu đè sau khi xóa vài packets để “giảm dữ liệu”. Hành động này có phù hợp khi PCAP là chứng cứ incident không?

**Đáp án:** Không. Nên giữ original nguyên vẹn trong kho hạn chế, ghi hash/manifest rồi tạo derivative có hash riêng và log transformation. Retention/deletion original tuân theo policy của chủ hồ sơ, không tự lưu đè để làm sạch.

### Bài tập 16 — Trách nhiệm khi phát hiện credential trong PCAP

Bạn phát hiện bearer token có hiệu lực trong bản PCAP đã được gửi lên ticket nhiều nhóm. Nên làm gì?

**Đáp án:** Ngừng chia sẻ rộng, báo đầu mối bảo mật/incident owner, đánh giá quyền đọc và audit, phối hợp chủ ứng dụng thu hồi/rotate token nếu cần, chuyển dữ liệu vào nơi bảo vệ và cập nhật record. Không paste token vào một kênh khác để “nhờ kiểm tra”.

---

**Điểm ghi nhớ:** Bắt gói để troubleshoot không chỉ là `tcpdump -i ... -w ...`. Mỗi lần thu cần trả lời sáu câu hỏi: **(1) Tại sao cần capture thay vì logs/counters? (2) Cần giữ chính xác trường, flow và thời gian nào? (3) Tại điểm bắt đó có thể lộ dữ liệu gì? (4) Original được bảo vệ và kiểm chứng bằng cách nào? (5) Bản chia sẻ đã được chọn lọc, redaction và review thực sự chưa? (6) Ai được nhận, khi nào hết hạn và ai chịu trách nhiệm hủy?**. Quy trình này giúp khoanh vùng DNS, IP, routing, TCP, TLS, HTTP/gRPC bằng chứng cứ đáng tin, mà **không biến hoạt động điều tra thành một sự cố rò rỉ dữ liệu**.

