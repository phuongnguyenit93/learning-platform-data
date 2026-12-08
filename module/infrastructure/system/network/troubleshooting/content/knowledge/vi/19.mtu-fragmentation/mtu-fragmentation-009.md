# Kiểm chứng truyền tải lớn theo cả hai chiều sau khi khắc phục

Một dịch vụ HTTPS đã được chỉnh MTU của đường VPN sau khi người dùng báo “request nhỏ chạy được, tải file lớn thường dừng ở giữa”. Nhóm vận hành chạy `ping` với gói nhỏ, nhận phản hồi và tuyên bố sự cố kết thúc. Nhưng sau khi triển khai, **tải xuống 100 MiB thành công trong khi upload 100 MiB vẫn timeout**. Có thể MTU chiều gửi và chiều nhận không tương đương, gói ICMP Packet Too Big bị chặn ở một hướng, proxy đang buffer request body, hoặc giới hạn kích thước ở tầng HTTP vẫn còn tồn tại.

Bài này thuộc chương **MTU và phân mảnh** của module `NETWORK_TROUBLESHOOTING`. Mục tiêu của bài không phải đơn thuần “điều chỉnh MTU bao nhiêu”, mà là thiết kế quy trình **kiểm chứng truyền tải dữ liệu lớn theo cả hai chiều sau khắc phục**, có đối chứng, có đo đạc, có xác nhận toàn vẹn dữ liệu và có tiêu chí đóng sự cố. Ta theo đúng định hướng module: bắt đầu từ triệu chứng và phạm vi ảnh hưởng; kiểm tra DNS, IP, routing, TCP, TLS và HTTP; sử dụng phép thử, packet capture và log để cô lập nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao ping nhỏ, TCP handshake hoặc HTTP response ngắn **không chứng minh** truyền tải lớn đã hồi phục.
2. Phân biệt chiều **client→server** với **server→client** và mô tả đúng bên gửi dữ liệu chính trong upload, download, gRPC hoặc QUIC.
3. Lập kế hoạch hậu kiểm với baseline, test matrix, bộ dữ liệu kiểm thử, tải hợp lý, SLO và tiêu chí đạt/không đạt.
4. Xác minh MTU, PMTU, TCP MSS, Path MTU Discovery (PMTUD) và Packetization Layer PMTUD (PLPMTUD) mà không lẫn dữ liệu ICMP với kết quả ứng dụng.
5. Thử file lớn bằng `curl` theo hai chiều, xác minh HTTP status, số byte, hash và log server/gateway.
6. Dùng `iperf3`, `ss`, `tcpdump`, counters interface và hệ thống giám sát để phân biệt mất packet/PMTU với quota, congestion, TLS và ứng dụng.
7. Xác định giới hạn của packet capture do offload, tunnel encapsulation, reverse proxy, CDN và bất đối xứng tuyến.
8. Báo cáo đầy đủ trước/sau, kiểm tra hồi quy nhiều nguồn/đích, đưa ra quyết định rollback/escalation khi còn lỗi.

> **An toàn kiểm thử:** Tất cả hostname như `upload.test.example`, `download.test.example`, `test-server.internal.example` và địa chỉ `203.0.113.50`, `198.51.100.20`, `2001:db8:50::50` chỉ là ví dụ. Các thử nghiệm với file lớn, `iperf3`, UDP hoặc packet capture có thể tiêu thụ băng thông, tài nguyên, dung lượng và dữ liệu nhạy cảm. Chỉ chạy trên **đích kiểm thử được cấp phép**, có giới hạn dung lượng, tốc độ, thời gian, concurrency và người phụ trách. Không tắt kiểm tra TLS, mở firewall hoặc thay MTU production chỉ để tạo kết quả “đạt”.

---

## 2. Vì sao “ping được” chưa chứng minh đã sửa xong?

Một kết nối ứng dụng có thể đi qua nhiều pha:

```text
Client                  Gateway/VPN/Proxy                   Server
  | DNS, route                  |                              |
  | TCP SYN / SYN-ACK           |                              |
  | TLS ClientHello/Finished    |                              |
  | GET /small                  |                              |
  |<---- 200 OK, body 1 KiB ----|----------------------------- |
  |                             |                              |
  | POST body 64 MiB ---------->|---- ... mất gói lớn? ------> |
  |<-------- timeout -----------|                              |
  |                             |                              |
  | GET /large                  |                              |
  |<--- body 64 MiB ------------|---- PMTU chiều về? ----------|
```

DNS, TCP SYN và nhiều thông điệp TLS có thể đủ nhỏ để đi qua đường bị giới hạn Path MTU. Khi dữ liệu ứng dụng lớn, TCP hoặc UDP/QUIC có thể phát các packet gần ngưỡng MTU, gây vấn đề **chỉ sau khi kết nối đã thiết lập**.

Các kiểu “sửa xong giả” thường gặp:

- Chỉ thử `ping -c 3` với payload mặc định nhỏ.
- Chỉ kiểm tra `curl -I` (HEAD) mà không tải body của GET.
- Chỉ upload vài KiB rồi kết luận upload vài GiB cũng khỏe.
- Chỉ đo **download** mà không đo **upload**.
- Chỉ xác minh ứng dụng trả HTTP 200 nhưng không so số byte hoặc checksum.
- Chỉ test IPv4, bỏ qua IPv6 có PMTU/policy khác.
- Chỉ test một edge/CDN/proxy, bỏ qua tuyến của người dùng bị ảnh hưởng.
- Chạy `iperf3 -R` thành công rồi suy “mọi ứng dụng hai chiều khỏe”.
- Tạm giảm TCP MSS trong phép thử mà không kiểm tra đường tải thật của ứng dụng.
- Đóng incident ngay sau sửa mà chưa theo dõi lỗi tái phát khi route/VPN đổi.

**Nguyên tắc:** Kiểm chứng phải tái hiện **đặc tính đã gây lỗi** (khối lượng, hướng dữ liệu, giao thức, client, đường mạng, độ dài phiên), và đồng thời kiểm tra không làm hỏng đường từng hoạt động tốt.

## 3. Phân biệt MTU, MSS, PMTU, phân mảnh và black hole

### 3.1. MTU là giới hạn của một liên kết/tầng

MTU (Maximum Transmission Unit) thường là kích thước tối đa của **IP packet** mà một interface/đường lớp liên kết có thể truyền mà không cần phân mảnh ở lớp IP tương ứng. Trong Ethernet thông thường, **MTU L3 1500 byte** khác với kích thước frame Ethernet trên dây vốn còn có header/trailer và có thể VLAN tags.

Trong VPN/tunnel, payload IP nội bộ phải nằm trong packet được encapsulate. Header ngoài (IP, UDP, ESP, WireGuard, VXLAN, GRE...) chiếm một phần dung lượng của đường dưới. Vì vậy:

```text
Underlay IP MTU = 1500 byte (ví dụ)
    |
    +-- outer IP + UDP/ESP/tunnel overhead
    |
    +-- inner IP packet truyền trong tunnel
             |
             +-- TCP/UDP headers
             +-- application bytes
```

Nếu inner MTU được thiết lập lớn hơn khả năng sau encapsulation, packet có thể bị drop, bị phân mảnh ở điều kiện nhất định, hoặc cần tín hiệu Path MTU tới sender.

**Không có một con số “giảm 80 byte” đúng cho mọi tunnel.** Overhead tùy giao thức, cipher, IPv4/IPv6 ngoài, padding, VLAN, provider và tính năng tunnel.

### 3.2. Path MTU là giới hạn nhỏ nhất dọc đường

**PMTU** là kích thước IP packet tối đa mà đường từ sender tới receiver có thể chuyển qua trong điều kiện đường đó. Nó có thể khác giữa:

- Client→server và server→client.
- IPv4 và IPv6.
- Một CDN edge và edge khác.
- VPN bật/tắt, cùng VPN nhưng route ECMP khác.
- TCP traffic và QUIC UDP traffic do policy/tunnel/ECMP.

Nói “link MTU 1500” chưa chứng minh **end-to-end PMTU** là 1500.

### 3.3. TCP MSS và kích thước ứng dụng

TCP MSS (Maximum Segment Size) mô tả lượng **TCP payload** tối đa được công bố trong SYN (và SYN-ACK ở chiều ngược). Với IPv4 không có IP/TCP options và IP MTU 1500, phép tính thường dùng:

```text
IPv4 IP MTU          = 1500
IPv4 header tối thiểu = 20
TCP header tối thiểu  = 20
TCP MSS minh họa      = 1460 byte
```

Với IPv6 IP MTU 1500 và header TCP/IP tối thiểu:

```text
IPv6 IP MTU          = 1500
IPv6 header          = 40
TCP header tối thiểu = 20
TCP MSS minh họa     = 1440 byte
```

Đây là **số minh họa**, không phải mọi SYN bắt buộc quảng bá 1460/1440. TCP options, encapsulation, system policy và PMTU có thể làm kích thước segment thực khác. Không được lấy bytes ở HTTP body chia cho 1460 để suy chính xác số packet trên dây.

### 3.4. PMTUD, ICMP và black hole

Khi packet quá lớn đối với một đường:

- IPv4: router có thể phân mảnh nếu được phép, nhưng với **DF (Don't Fragment)** được đặt và đường MTU nhỏ hơn, thiết bị thường phải drop và gửi ICMP Destination Unreachable, Fragmentation Needed (Type 3, Code 4).
- IPv6: router trung gian **không phân mảnh** packet. Thiết bị có thể gửi ICMPv6 Packet Too Big (Type 2) cho sender. Chỉ nguồn có thể tạo IPv6 Fragment header theo điều kiện; IPv6 không vận hành như IPv4 router fragmentation.
- Sender dùng thông tin này để cập nhật PMTU/packet size, hoặc cơ chế khác như PLPMTUD có thể dùng phản hồi ở lớp transport để khám phá kích thước hữu dụng.

Một **PMTU black hole** có thể xuất hiện khi packet quá lớn bị drop nhưng thông tin cần để sender giảm kích thước không tới được sender hoặc không được áp dụng. Triệu chứng: gói nhỏ thành công, truyền lớn timeout/retransmit nhiều lần, đôi khi chỉ một chiều lỗi.

**Không “khắc phục” bằng cách chặn toàn bộ ICMP.** ICMPv4 Fragmentation Needed và ICMPv6 Packet Too Big đóng vai trò quan trọng; chính sách firewall nên xử lý đúng loại/code, bảo vệ khỏi giả mạo và cân nhắc security, thay vì cho/chặn tất cả bằng một rule mù.

### 3.5. Phân mảnh không phải giải pháp mặc định

IPv4 fragmentation có thể giúp chuyển một số datagram trong đường nhất định, nhưng tăng overhead, khả năng mất cả datagram khi thiếu một fragment, và tương tác khó với NAT, firewall và IDS. Một số thiết bị drop fragments theo policy. Với IPv6, routers không thực hiện fragmentation.

Sau khắc phục, mục tiêu thường là **truyền dữ liệu ứng dụng lớn ổn định với packetization phù hợp PMTU**, không phải chứng minh rằng các router đang phân mảnh càng nhiều càng tốt.

## 4. Hai chiều truyền tải: định nghĩa đúng để khỏi kiểm thử lệch

“Upload” và “download” nên được mô tả bằng **bên phát phần lớn bytes ứng dụng**, không chỉ bằng ai là bên gửi SYN.

| Luồng | TCP connection do ai khởi tạo? | Bên gửi data lớn | Quan sát quan trọng |
|---|---|---|---|
| HTTP GET tải file | Thường client | **Server→client** | Server packet size/MSS, chiều về, client nhận đủ body |
| HTTP POST/PUT upload | Thường client | **Client→server** | Client packet size/MSS, proxy buffering và server nhận đủ body |
| TCP iperf3 thường | Client iperf3 | **iperf client→iperf server** | Đo chiều client gửi |
| TCP iperf3 `-R` | Vẫn thường client khởi tạo điều khiển | **iperf server→iperf client** | Đo chiều ngược |
| gRPC unary request nhỏ, response lớn | gRPC client | **Server→client** | Stream response/trailers |
| gRPC client streaming | gRPC client | **Client→server** | Streaming request/deadline/flow control |
| QUIC upload/download | Client thường khởi tạo connection | Tùy request/response | UDP path, congestion, packet loss |
| Backup/replication | Tùy kiến trúc | Có thể mỗi chiều khác lúc | Log tiến độ, số byte, checksum |

Một lượt HTTP GET vẫn có request và ACK đi theo chiều client→server. Nhưng điều đó **không tương đương việc gửi 100 MiB payload lên server**. Ngược lại, một POST upload vẫn nhận response nhỏ từ server nhưng chưa kiểm tra download lớn.

### 4.1. Bất đối xứng tuyến là hiện tượng thực

Client→server và server→client có thể đi qua:

- Các tuyến BGP khác nhau.
- ECMP hash khác nhau theo 5-tuple.
- Tunnel ingress/egress được cấu hình khác.
- Firewall ACL hoặc NAT state theo hướng khác.
- WAN shaping/policing khác cho upload và download.
- Proxy/CDN xử lý body theo chiều khác.

Đừng lấy `ping` Echo Request/Reply thành công làm bằng chứng hai hướng xử lý TCP data lớn như nhau. ICMP Echo phản hồi nhỏ và gói TCP/UDP lớn có thể đi các đường hoặc bị policy khác nhau.

### 4.2. Kiểm chứng phải có ma trận hai hướng

Tối thiểu với một client thật và một endpoint được phép:

1. **C→S:** Upload dữ liệu có kích thước đủ lớn, server xác nhận nhận đủ bytes, checksum đúng.
2. **S→C:** Download dữ liệu cùng cỡ, client xác nhận đủ bytes, checksum đúng.
3. **Duy trì:** lặp lại sau khoảng idle, khi connection được tái sử dụng và khi mở connection mới nếu lỗi ban đầu có tính thời điểm.
4. **Biến thể:** IPv4/IPv6, VPN on/off, proxy direct/required, các edge khác nhau **nếu thực tế liên quan và được phép**.
5. **Ứng dụng thật:** xác minh SLO và request quan trọng, không chỉ công cụ synthetic.

## 5. Đóng băng điều kiện trước và sau khi khắc phục

Trước khi chạy hậu kiểm, ghi lại **thay đổi đã được phê duyệt** và điều kiện ban đầu:

| Mục | Cần giữ trong biên bản | Lý do |
|---|---|---|
| Triệu chứng trước sửa | Upload 64 MiB timeout ở ~40 MiB, download 64 MiB OK, ví dụ | Có mục tiêu hồi quy rõ |
| Giả thuyết đã xác minh | PMTU/ICMP drop, tunnel overhead hay proxy? | Tránh đồng nhất “đổi MTU” với root cause |
| Điểm thay đổi | Client interface MTU, VPN inner MTU, MSS clamp, ICMP policy, NAT? | Xác minh đúng cấu hình hiệu lực |
| Thời điểm triển khai | ISO 8601 và thiết bị/replica áp dụng | Ghép log, rollout, rollback |
| Source | Host/pod, source IP, namespace, VPN/proxy | Không đo nhầm đường khác |
| Destination | Hostname, IP, port, server/edge | Đảm bảo đúng đích |
| Giao thức | TCP/TLS/HTTP2, UDP/QUIC HTTP3 | MTU có thể ảnh hưởng khác theo transport |
| Dữ liệu thử | Số bytes, digest, loại file, Content-Encoding | Phát hiện truyền thiếu/đổi nội dung |
| Tải và thời gian | Requests/concurrency, rate, test duration | Hạn chế gây tải và so công bằng |
| Ngưỡng đạt | SLO throughput, lỗi, toàn vẹn, tail latency | Kết quả PASS/FAIL khách quan |

### 5.1. Kết quả trước/sau cần so tương đương

Không so “upload 16 KiB trước sửa thất bại” với “download 10 MiB sau sửa thành công”: hai phép thử khác. Nên lưu cùng endpoint, source, size và protocol trước/sau khi có thể, hoặc nói rõ **baseline thiếu/khác** nếu không thể tái tạo hiện trạng cũ vì rủi ro.

**Không rollback chỉ để chứng minh failure** nếu có thể làm gián đoạn production. Có thể dùng telemetry/capture trước sửa và kiểm thử sau sửa đủ an toàn để củng cố.

### 5.2. Mức kiểm thử nhiều bước

Khuyến nghị tăng dần, ví dụ:

- Mức 1: GET/POST vài KiB để xác minh DNS, TCP, TLS, auth, route.
- Mức 2: 64–256 KiB để vượt quy mô handshake và một vài TCP windows.
- Mức 3: 1–8 MiB để có nhiều segments, ACK/loss recovery.
- Mức 4: 16–128 MiB hoặc kích thước thực từng thất bại, **chỉ khi được cấp phép và hệ thống có capacity**.
- Mức 5: tải tương đương SLO/giờ cao điểm trong một thử nghiệm giới hạn, tránh đột biến production.

Các ngưỡng trên **minh họa**, không phải chuẩn bắt buộc. Với API giới hạn body 8 MiB, không gửi 128 MiB rồi quy `413 Payload Too Large` cho MTU.

## 6. Thiết kế endpoint thử dữ liệu lớn an toàn

### 6.1. Phân biệt test file và dữ liệu production

Ưu tiên endpoint kiểm thử được owner cung cấp, ví dụ:

```text
GET  /diagnostics/blob/16MiB
POST /diagnostics/upload
GET  /diagnostics/receipt/{test-id}
```

Một endpoint kiểm thử tốt:

- Xác thực người chạy/role, giới hạn kích thước và tốc độ.
- Không ghi đè dữ liệu nghiệp vụ.
- Trả chính xác `bytes_received` và digest SHA-256 do server tính từ bytes thực nhận; có correlation ID.
- Với download, phục vụ **file cố định có digest đã biết** và không tự động thay nội dung.
- Tắt hoặc ghi rõ Content-Encoding/compression khi cần so byte-for-byte; có policy lưu/xóa file.
- Ghi host/edge, proxy hop, transport, timestamp và status.
- Có timeout/capacity hợp lý, không dùng công cụ đó làm load test trá hình.

Nếu chưa có endpoint an toàn, **không tự gửi POST/PUT lớn vào một API bất kỳ**. Làm việc với owner để xác định đường thử phù hợp.

### 6.2. Chuẩn bị payload giả lập khi có quyền trong môi trường lab

Lệnh sau chỉ là ví dụ tạo file kiểm thử **trong vùng làm việc của bài lab**, không chạy trên production hay workspace source của dịch vụ khi chưa được phép:

```bash
# Linux lab only: 16 MiB dữ liệu giả, có entropy để tránh compression quá mạnh
dd if=/dev/urandom of=payload-16MiB.bin bs=1M count=16 status=progress

# Đo bytes và digest của file nguồn; không dùng dữ liệu thật của khách hàng
stat -c '%s bytes' payload-16MiB.bin
sha256sum payload-16MiB.bin
```

Trên macOS, lệnh `stat -f '%z bytes'` có cú pháp khác; trên Windows có `Get-Item` và `Get-FileHash -Algorithm SHA256`. Không mặc định mọi phiên bản `dd` hỗ trợ `status=progress`.

Giả sử file nguồn có kích thước `16 × 1.048.576 = 16.777.216 byte`. Ghi chính xác **MiB** (2^20 byte), phân biệt với MB (10^6 byte), tránh lỗi đối chiếu dung lượng.

**Cảnh báo:** Dữ liệu nén dễ có thể chỉ truyền vài KiB trên dây dù báo body giải nén lớn. Nếu cần khảo sát đường data lớn, dùng payload ít nén và ghi `Content-Encoding`, TLS compression không có trong TLS 1.3 thông thường, proxy có thể tự thay encoding.

## 7. Kiểm chứng upload lớn: client → server

### 7.1. Curl POST có file test

Chỉ dùng endpoint đã cấp phép, ví dụ:

```bash
curl --http1.1 -v \
  --connect-timeout 5 --max-time 120 \
  -H 'Content-Type: application/octet-stream' \
  -H 'Accept: application/json' \
  --data-binary @payload-16MiB.bin \
  -o upload-result.json \
  -w 'http=%{http_code} version=%{http_version} ip=%{remote_ip} sent=%{size_upload} total=%{time_total} speed_up=%{speed_upload}\n' \
  https://upload.test.example/diagnostics/upload
```

Diễn giải:

- `--data-binary @file` gửi body dựa trên bytes của file, không phải JSON object giả định.
- `--http1.1` giữ protocol của phép thử này; nếu production dùng HTTP/2, phải thử HTTP/2 riêng.
- `--connect-timeout` và `--max-time` giới hạn thời gian; chúng phải phù hợp tốc độ dự kiến và chính sách test, tránh timeout quá thấp tạo false negative.
- `size_upload` cho biết lượng dữ liệu curl ghi nhận là đã upload; **không tự chứng minh server đã lưu/kiểm tra toàn vẹn**.
- `speed_upload` là tốc độ trung bình theo định nghĩa curl cho transfer; không suy là băng thông vật lý của link.
- `http_code` và response file cần được kiểm tra; HTTP 200/201/204 chưa đồng nghĩa toàn bộ dữ liệu đã được xác minh.

Nếu hệ thống dùng authentication, cung cấp token/mTLS qua cơ chế bảo mật được duyệt; không đặt secret trực tiếp trong lệnh ví dụ hay bật trace chứa credential.

### 7.2. Xác minh số byte và SHA-256 ở server

Một response kiểm thử được thiết kế tốt có thể trả:

```json
{
  "test_id": "mtu-check-20261208-001",
  "bytes_received": 16777216,
  "sha256_received": "digest-do-server-tinh-tu-bytes-thuc",
  "complete": true
}
```

Cần so:

1. Kích thước payload nguồn: `16.777.216 byte`.
2. Digest nguồn `sha256sum payload-16MiB.bin`.
3. `bytes_received` thực tế do server đếm.
4. Digest do server tính **sau khi đã nhận đầy đủ**.
5. HTTP status, request ID và server error logs.
6. Nếu mục tiêu là lưu bền, có xác nhận durable storage sau ghi/đọc lại theo tiêu chí ứng dụng.

Một server có thể trả 200 cho **request đã vào queue**, chưa đảm bảo dữ liệu đã lưu hoàn chỉnh. Vì vậy yêu cầu về **điểm tính digest** phải được quy định trong endpoint test.

### 7.3. Cẩn thận proxy buffering và HTTP 100-continue

Với upload lớn, hành vi có thể là:

```text
Client --upload 16 MiB--> Reverse proxy (nhận đủ và buffer)
Proxy --upload upstream--> Backend service
Backend --status/receipt--> Proxy --> Client
```

Khi client hoàn tất upload đến proxy, backend **chưa chắc** đã nhận đủ. Cần log của proxy và backend theo request ID, ghi bytes received ở từng chặng và nơi thời gian dừng.

Một số HTTP/1.1 clients dùng `Expect: 100-continue` cho request lớn, có thể dẫn đến giai đoạn chờ trước khi gửi body. HTTP/2 có flow control khác; **không nhầm delay Expect/flow-control với PMTU** nếu capture và log không cho thấy packet loss.

### 7.4. PUT theo đường thử được cấp phép

Nếu server test yêu cầu PUT:

```bash
# PUT lên object/path kiểm thử đã được owner cấp, không ghi đè object thật
curl --http1.1 --upload-file payload-16MiB.bin \
  --connect-timeout 5 --max-time 120 \
  -o upload-result.json \
  -w 'http=%{http_code} sent=%{size_upload} total=%{time_total}\n' \
  https://upload.test.example/diagnostics/objects/mtu-case-001
```

`--upload-file` thường dùng PUT khi URL HTTP, nhưng semantics phụ thuộc server; phải xác minh upload accepted và object đọc lại đúng bytes/hash. Nếu timeout, **không retry mù quáng** thao tác ghi có side effect; kiểm tra idempotency/receipt và trạng thái object trước khi gửi lại.

## 8. Kiểm chứng download lớn: server → client

### 8.1. Download một blob cố định

```bash
curl --http1.1 -v \
  --connect-timeout 5 --max-time 120 \
  -H 'Accept-Encoding: identity' \
  -o download-16MiB.bin \
  -w 'http=%{http_code} version=%{http_version} ip=%{remote_ip} received=%{size_download} total=%{time_total} speed_down=%{speed_download}\n' \
  https://download.test.example/diagnostics/blob/16MiB
```

Giải thích:

- GET khiến server chủ yếu gửi payload theo chiều server→client.
- `-o download-16MiB.bin` giữ body để so hash, không in dữ liệu nhị phân vào terminal.
- `Accept-Encoding: identity` yêu cầu representation không dùng content coding nếu server tuân thủ; **phải kiểm tra Content-Encoding thực và bytes** vì proxy/server có thể xử lý khác.
- `size_download` phản ánh bytes download theo định nghĩa curl, không luôn bằng Content-Length nếu transfer compressed/chunked, range hoặc có transform.
- HTTP 200/206, Content-Range, response headers, ETag/checksum và file size đều cần đối chiếu với **expected object**.
- Nếu endpoint dùng streaming response, có thể không có Content-Length; cần kiểm tra marker hoàn tất và byte count/hash cuối.

### 8.2. Kiểm tra file nhận được có đủ byte không

```bash
stat -c '%s bytes' download-16MiB.bin
sha256sum download-16MiB.bin
```

So với digest **độc lập đã biết** của file trên server/test repository. Không nên “tính hash của file tải xuống rồi thấy có hash” và kết luận truyền đúng: mọi file kể cả file bị cắt đều có SHA-256. Phải biết expected digest phía server hoặc từ manifest tin cậy.

### 8.3. HTTP HEAD không thay cho GET

```bash
# Chỉ đọc headers, KHÔNG truyền body lớn
curl -I https://download.test.example/diagnostics/blob/16MiB
```

HEAD có thể trả 200 với Content-Length 16.777.216 nhưng **không chứng minh** body đã được truyền. Nếu muốn GET nhưng bỏ hiển thị, `-o /dev/null` giữ GET, song không thể tự đối chiếu hash của file nếu không có cơ chế streaming hash/receipt phù hợp.

### 8.4. File size, Content-Length và Range

Các tình huống làm kết quả không đơn giản:

- Transfer-Encoding chunked (HTTP/1.1) có thể không có Content-Length.
- HTTP/2 không dùng framing chunked của HTTP/1.1; DATA frames và stream state khác.
- Content-Encoding gzip/br khiến số byte trên đường không giống kích thước representation giải nén.
- Một client có thể gửi Range và nhận `206 Partial Content` thay vì toàn bộ.
- CDN/edge cache có thể trả object khác version, ETag khác.
- Download resume có thể ghép nhiều lần tải; phải xác minh file cuối đầy đủ.
- TLS record, TCP segment và HTTP body là các mức đóng gói khác nhau.

Vì thế hậu kiểm nên dùng **một object xác định, response metadata nhất quán và hash/bytes end-to-end**.

## 9. Kiểm tra upload và download trên cùng đường mạng

Một lệnh curl upload dùng host `upload.test.example` còn download dùng `download.test.example` có thể đi **hai backend/CDN paths khác nhau**. Khi cần đánh giá MTU **cùng tuyến**, nên ưu tiên cùng virtual host/VIP/edge khi kiến trúc cho phép:

```text
Client test
  |
  | TCP/TLS tới test-server.internal.example:443
  v
Same gateway/proxy/VPN path
  |---- POST /diagnostics/upload  -> server receives 16 MiB
  |<--- GET  /diagnostics/blob    <- server sends 16 MiB
```

Ghi đủ:

- Remote IP và hostname thực.
- Egress interface, tunnel, proxy route.
- Source IP/port, NAT mapping theo mỗi connection.
- Certificate/SNI, HTTP version, auth context.
- Request ID ở gateway và backend.
- Response code, bytes/hash của cả hai hướng.

Không thể mặc định **cùng hostname** nghĩa cùng backend: load balancer có thể chọn node khác theo connection hoặc HTTP request. Muốn một endpoint cụ thể, cần routing/log backend được phép; `curl --resolve` có thể cố định IP ở đường direct nhưng không ép được backend sau LB.

## 10. Dùng iperf3 để phân biệt đường transport với HTTP

`iperf3` đo throughput và có thể giúp kiểm chứng hai hướng TCP/UDP giữa hai endpoint **được cấp quyền**. Nó **không thay thế** phép thử HTTP/TLS/ứng dụng: giao thức, socket, port, proxy path hoặc QoS class có thể khác.

### 10.1. Điều kiện triển khai

- Máy nhận chạy `iperf3 -s` ở một **host test** do owner cho phép, trên cổng riêng (thường 5201).
- Firewall mở cho đúng nguồn/đích/port **trong phạm vi test đã phê duyệt**; không mở production port tùy tiện.
- Ghi phiên bản `iperf3 --version` ở hai phía và thời gian hệ thống.
- Chọn thời lượng, concurrency và rate không gây quá tải.

Các câu lệnh sau chỉ là mẫu cho **môi trường lab**:

```bash
# Chạy trên server test được phép
iperf3 -s -p 5201

# Trên client test: TCP client -> server
iperf3 -c test-server.internal.example -p 5201 -t 20

# Trên client test: TCP server -> client
iperf3 -c test-server.internal.example -p 5201 -t 20 -R
```

`-R` là **reverse test**: phía server iperf3 phát dữ liệu test về phía client. Dù connection điều khiển thường vẫn do client khởi tạo, hướng truyền **payload chính** đảo ngược. Đây là cách nhanh để không bỏ sót chiều tải xuống.

Một số phiên bản có `--bidir`, nhưng không bắt buộc dùng; khi cần so hai chiều riêng biệt và cô lập nguyên nhân, chạy **hai lượt tuần tự** thường dễ phân tích hơn.

### 10.2. Thông số cần ghi

| Thông số | Ý nghĩa | Không được suy ra |
|---|---|---|
| sender throughput | Tốc độ sender ghi nhận | Server đã xử lý HTTP tương đương |
| receiver throughput | Tốc độ receiver nhận thực | File ứng dụng đã toàn vẹn SHA-256 |
| retransmits TCP | Đoạn dữ liệu TCP phải truyền lại theo thống kê | Mọi retransmit đều do MTU |
| RTT/cwnd nếu có | Trạng thái transport trong phép thử | Chính xác cho mọi flow/ứng dụng |
| interval throughput | Tốc độ từng khoảng; thấy stall | Một giây thấp là root cause |
| reverse test | Bên server gửi payload chính | Tuyến/vị trí NAT hoàn toàn giống HTTP GET |
| test port 5201 | Flow iperf3 chạy trên port này | Đã kiểm chứng policy TCP/443/proxy |

### 10.3. Vì sao không chỉ dựa vào iperf3 PASS?

Một tunnel/firewall có thể phân loại traffic TCP/5201 khác HTTPS/TCP443, proxy có thể chỉ áp vào HTTP, và load balancer không tham gia flow iperf3. Vậy:

- `iperf3` hai chiều PASS, curl upload FAIL → điều tra proxy buffering, HTTP request body limit, server quota, TLS/ngữ nghĩa ứng dụng.
- `iperf3` một chiều FAIL, curl chiều đó cũng FAIL → nghi transport/path, nhưng phải đối chiếu route và packet.
- `iperf3 -P 8` nhanh, `-P 1` stall → nhiều flows có thể che vấn đề một flow/congestion; chưa đủ để gọi MTU đã sửa.
- `iperf3 -M <mss>` có thể **cố định MSS kiểm thử** ở một số nền tảng; dùng nó có thể làm test PASS bằng workaround mà ứng dụng thật không có. Nếu thử MSS khác, ghi đây là phép thử phân biệt, không phải hậu kiểm đầy đủ.

### 10.4. UDP iperf3 và QUIC không giống nhau

Nếu sự cố liên quan UDP datagrams, `iperf3 -u` có thể giúp đo loss/jitter/rate nhưng không thay được QUIC/HTTP3:

```bash
# Chỉ khi owner đồng ý tải 2 Mbit/s, 15 giây trên mạng test
iperf3 -c test-server.internal.example -p 5201 -u -b 2M -t 15

# Reverse UDP theo hỗ trợ của phiên bản
iperf3 -c test-server.internal.example -p 5201 -u -b 2M -t 15 -R
```

Thông số `-b` giới hạn mức gửi mục tiêu. Không dùng UDP không giới hạn hoặc làm flood để đo. UDP loss/jitter có thể tăng do QoS, policer, congestion hay CPU test host; không phải mọi loss đều vì MTU. Nếu bài toán là QUIC, cần thêm strict HTTP/3, QUIC logs, packet size, PTO và handshake.

## 11. Probe PMTU: hữu ích nhưng không phải tiêu chí PASS duy nhất

### 11.1. Linux IPv4: ping với DF

Với giả định một đường IPv4 có IP MTU 1500, header IPv4 tối thiểu 20 byte và ICMP Echo header 8 byte:

```text
IP MTU 1500
- IPv4 header 20
- ICMP header 8
= ICMP Echo payload 1472 byte
```

Lệnh minh họa Linux:

```bash
# IPv4 ICMP Echo, DF theo iputils -M do; chỉ 3 lần, ví dụ lab
ping -4 -M do -s 1472 -c 3 203.0.113.50

# So vài kích thước nhỏ hơn nếu được phép
ping -4 -M do -s 1400 -c 3 203.0.113.50
ping -4 -M do -s 1200 -c 3 203.0.113.50
```

Lưu ý quan trọng:

- `-s` là ICMP Echo **data payload**, không phải toàn bộ IP packet.
- Các con số giả định **không có IPv4 options, tunnel overhead bổ sung ở inner path, hoặc header khác**.
- Nếu interface/path MTU không phải 1500, phép tính thay đổi.
- Nếu ICMP Echo bị policy chặn hoặc responder rate-limits, ping timeout **không chứng minh PMTU quá nhỏ**.
- Nếu thấy lỗi kiểu `Frag needed and DF set` hoặc `message too long`, cần phân biệt **kernel local** báo MTU với ICMP từ thiết bị trên đường.

### 11.2. IPv6 phải tính header khác

Với IPv6 MTU 1500, IPv6 header cơ bản 40 byte, ICMPv6 Echo header 8 byte:

```text
1500 - 40 - 8 = 1452 byte ICMPv6 Echo payload (giả định không có extension)
```

Ví dụ:

```bash
# IPv6 ICMP Echo probe; không có hàm ý kiểm chứng TCP MSS
ping -6 -s 1452 -c 3 2001:db8:50::50
```

Không phải mọi công cụ `ping` và hệ điều hành hỗ trợ cùng flags. IPv6 Packet Too Big (ICMPv6 Type 2) phải được xử lý phù hợp; ping nhỏ thành công không kiểm tra luồng HTTP/3 hoặc tải TCP lớn.

### 11.3. tracepath và PMTU quan sát

Trên Linux, `tracepath` có thể báo thông tin liên quan PMTU ở những tuyến hỗ trợ:

```bash
tracepath -n 203.0.113.50
```

Nhưng probe của `tracepath` không nhất thiết đi cùng flow/hash/đường policy với HTTPS; router có thể hạn chế ICMP control-plane. Dấu `no reply` hoặc hop không đáp không phải bằng chứng chính xác điểm drop. Dùng như dữ liệu bổ trợ; **đừng đóng incident chỉ vì tracepath hiện pmtu kỳ vọng**.

### 11.4. Hướng kiểm tra PMTU phải ghi rõ

Khi client ping server, có cả Echo Request client→server và Echo Reply server→client. Nếu một trong hai hướng bị mất, ping FAIL không tự cô lập chiều lỗi. Để kiểm tra một chiều gửi dữ liệu lớn, cần:

- Sender thực gửi payload lớn ở chiều đang nghi.
- Capture/metrics tại sender và receiver, cộng thiết bị trung gian nếu có.
- ICMP PTB/Frag Needed đi **về đúng sender** theo chiều tương ứng.
- Kiểm tra retransmission/loss/ACK progress hoặc ứng dụng nhận đủ body.

## 12. MSS clamp sau khắc phục: kiểm tra hiệu lực trên hai đầu

Một biện pháp khắc phục PMTU với TCP qua tunnel thường là **MSS clamping** theo PMTU dự kiến. Nhưng:

- MSS là thông tin trong TCP SYN/SYN-ACK dùng xác định khả năng nhận segment của peer cho **mỗi hướng dữ liệu**.
- Không phải một con số clamp trong một chiều đồng nghĩa cả hai chiều được cấu hình đúng.
- Rule có thể chỉ áp lên một source subnet, interface, tunnel, TCP/IPv4 mà bỏ sót IPv6 hoặc đường proxy.
- Với connection đang thiết lập trước khi đổi rule, MSS có thể đã được thương lượng theo phiên cũ; nên thử **kết nối mới**.
- MSS clamp chỉ ảnh hưởng **TCP**, không giải quyết trực tiếp kích thước datagram của QUIC/UDP hoặc ICMP black hole ở các protocol khác.

### 12.1. Quan sát SYN/MSS

Ví dụ Linux tại điểm capture được phép:

```bash
# Quan sát SYN/SYN-ACK và options MSS trên TCP/443
sudo tcpdump -ni enp1s0 -tttt -vv -s 160 -c 60 \
  'host 203.0.113.50 and tcp port 443 and (tcp[tcpflags] & tcp-syn != 0)'
```

Một MSS được quảng bá trong SYN từ **client** nói về kích thước TCP payload client có thể **nhận** ở phía client; nó có ảnh hưởng tới kích thước **server gửi về client**. MSS trong SYN-ACK từ server nói về khả năng server nhận, ảnh hưởng hướng **client gửi lên**. Điều này rất dễ bị đảo ngược khi chẩn đoán.

MSS thực dùng còn chịu PMTU, TCP options, congestion, route và sender implementation. Đừng suy một SYN option đủ chứng minh segment size cuối cùng.

### 12.2. Vì sao phải thử cả upload lẫn download sau clamp?

Ví dụ giả định:

```text
Client SYN MSS option observed after clamp:    1360
Server SYN-ACK MSS option observed:             1460
Path client->server usable TCP data MSS:        1340
```

Có thể server→client bị giới hạn bởi MSS client công bố 1360 nên download khỏe, còn client→server bị ảnh hưởng bởi SYN-ACK/server option và path PMTU nên upload lớn vẫn stall. Đây chỉ là **một giả thuyết cần kiểm tra**, không thể kết luận từ một bảng SYN mà thiếu packet/counters.

### 12.3. Đo với cấu hình thật, không ép MSS trong hậu kiểm

Nếu ứng dụng production không dùng tùy chọn ép MSS, tiêu chí PASS cuối phải chạy với **transport behavior bình thường** của ứng dụng. MSS override trong công cụ test có giá trị giúp cô lập vấn đề, nhưng có thể **che lỗi** chưa sửa tại gateway. Phải ghi rõ phép thử nào là diagnostic override và phép thử nào là acceptance test.

## 13. Packet capture hai phía khi truyền lớn

### 13.1. Chọn đúng ranh giới

Đối với VPN có interface tunnel và WAN underlay:

```text
Client process
   |
   v
Client inner VPN interface (IP packets trước encapsulation)
   |
   v
Client outer physical interface (tunnel packets sau encapsulation)
   |
   v
VPN gateway outer interface
   |
   v
VPN gateway inner interface (IP packets sau decapsulation)
   |
   v
Server / reverse proxy / application
```

Nếu bắt trên physical interface, bạn có thể chỉ thấy **outer ESP/UDP tunnel traffic**, không thấy TCP/443 inner. Nếu bắt trên inner VPN interface, bạn thấy inner IP packet nhưng không trực tiếp suy được outer packet on-wire size khi có encapsulation và offload.

**Phải mô tả capture point**, không chỉ lưu file pcap mà không biết interface.

### 13.2. Capture có giới hạn TCP và ICMP

```bash
# Trên interface phù hợp; số gói/snaplen minh họa
sudo tcpdump -ni enp1s0 -tttt -vv -s 160 -c 200 \
  'host 203.0.113.50 and (tcp port 443 or icmp or icmp6)'
```

Đây là BPF lọc theo host và protocol, phù hợp quan sát TCP flags, IP length, ICMP PTB/Fragmentation Needed và một phần header. Với IPv6, hãy xác minh target IPv6 thật thay vì dùng một filter IPv4 literal. Nếu có NAT, IP trước/sau sẽ khác nhau; cần filter tương ứng tại từng interface.

Khi phân tích một flow cụ thể, sử dụng 5-tuple trước/sau NAT và timestamp; không ghép tùy tiện các kết nối cùng hostname.

### 13.3. Nhận diện triệu chứng trong packet capture

| Dấu vết | Gợi ý | Không thể kết luận ngay |
|---|---|---|
| TCP SYN/SYN-ACK thành công, nhiều retransmission sau dữ liệu lớn | Data path/loss/cwnd/PMTU | PMTU chắc chắn là nguyên nhân duy nhất |
| ICMPv4 Type 3 Code 4 kèm next-hop MTU | Sender được thông báo giới hạn kích thước | Sender đã nhận/xử lý đúng thông báo |
| ICMPv6 Packet Too Big Type 2 | IPv6 path báo packet quá lớn | Toàn bộ IPv6 path không còn lỗi |
| Packet lớn mất tại tunnel boundary | Vấn đề kích thước/ACL/offload/tunnel | Mọi packet size lớn đều sẽ mất |
| Receiver thấy đủ bytes nhưng proxy trả 502 | Upstream/application/proxy timing | Client data path bị MTU |
| Upload stalls, download vẫn chảy | Bất đối xứng path hoặc xử lý body | Luôn do tunnel MTU, không phải proxy quota |
| Zero window / flow-control stalls | Receiver/app không tiêu thụ dữ liệu kịp | Do network packet size |
| RST/FIN/GOAWAY/RST_STREAM | Peer/proxy/application đóng/huỷ | MTU black hole |
| ICMP Echo to, large HTTP fail | Control-plane nhỏ tốt, data-plane/ứng dụng cần điều tra | Ping đủ thay thế hậu kiểm |

Muốn chứng minh **gói mất tại một thiết bị**, cần thấy packet đến gần ranh giới nhưng không đi ra ở điểm quan sát đáng tin, cộng counters/log tương ứng, sau khi loại trừ capture drops và offload.

### 13.4. Offload làm packet capture ở host dễ gây hiểu nhầm

TSO/GSO/GRO/LRO có thể tạo ảnh chụp packet với kích thước lớn hơn MTU trên interface host, vì hệ điều hành/NIC còn chia hoặc gộp dữ liệu bên dưới. Cảnh báo checksum sai ở capture phía gửi có thể do checksum offload. **Không kết luận IP packet trên dây 64 KiB chỉ vì tcpdump trên host thấy một skb lớn.**

Nếu không thể tắt offload ở production (không nên tự làm), dùng capture ở điểm độc lập/thiết bị trung gian hoặc counters on-wire đáng tin; ghi rõ giới hạn quan sát.

### 13.5. TLS che payload, không che tất cả transport metadata

TLS mã hóa HTTP body; packet capture thường không thể đọc application bytes/hash nếu không có key material và quyền phù hợp. Bạn vẫn có thể quan sát:

- TCP sequence/ACK và retransmits ở connection đủ capture.
- Packet size/timing, ICMP PTB, IP fragments/flags (theo interface).
- SYN MSS options.
- Server/client IP:port và NAT mapping.
- TCP RST/FIN, flow-control, RTT ước lượng.

Để chứng minh toàn vẹn dữ liệu, **ưu tiên hash ở ứng dụng trước gửi và sau nhận**, không cần giải mã session production. Không bật TLS keylog đại trà; secrets có thể cho phép đọc dữ liệu nhạy cảm.

## 14. Quan sát TCP và interface counters trên Linux

Các lệnh chỉ đọc khi có quyền:

```bash
# Snapshot thông tin socket TCP (có RTT, cwnd, retransmits tùy kernel)
ss -ti

# Các counters network stack theo kernel hiện hành
nstat -az

# Interface MTU/bytes/drops/errors
ip -d link show dev enp1s0
ip -s link show dev enp1s0

# Driver/NIC counters, cần quyền và tên interface tương ứng
sudo ethtool -S enp1s0
```

Không phải mọi hệ thống có đủ công cụ hoặc field; một số counters cộng dồn từ lúc khởi động, phải so **delta trong cửa sổ test** chứ không trích số tổng và kết luận.

### 14.1. Những chỉ số cần hiểu

| Chỉ số | Điều có thể nói | Lưu ý |
|---|---|---|
| TCP retransmits tăng | Có segment/bytes cần gửi lại | Loss do congestion, receiver, route, PMTU, policer… |
| RTT tăng | Delay đo trên flow tăng | App queuing và ACK behavior cũng tác động |
| RTO/PTO timeout | Retransmission/probe bị chậm | Cần xem transport tương ứng |
| Interface tx/rx drops | Có gói bị drop tại một hàng đợi/driver/điểm | Không chứng minh cùng flow hoặc PMTU |
| ICMP PTB/Frag Needed | Đường báo giảm kích thước | Cần xem loại/code và sender có xử lý |
| IP fragmentation/reassembly failures | Có lỗi ghép mảnh theo counter | Không phải mọi TCP stall đều do fragmentation |
| cwnd/ssthresh | Mức congestion control của socket | Không tự phản ánh MSS hiệu lực |
| Application read/write errors | Endpoint không đọc/gửi đủ bytes | Cần ghép với packet và proxy logs |

### 14.2. Quan sát trạng thái socket không phải đo toàn bộ đường

`ss -ti` thường hiển thị socket TCP **tại host được chạy**. Nếu có forward proxy, socket client là client→proxy; server origin có socket proxy→server riêng. TCP statistics của client không tự mô tả upstream leg. Muốn khoanh vùng, xem từng session/gateway theo quyền.

## 15. Chẩn đoán proxy và gateway khi tải lớn

### 15.1. Hai kết nối riêng khi có proxy

```text
Client --(TLS/HTTP body lớn)--> Reverse proxy/Ingress
                             |
                             | buffering, rate/quota/body-size checks
                             v
                             Backend server
```

Proxy có thể:

- Terminate TLS và tạo connection upstream riêng.
- Buffer upload body toàn bộ vào RAM/disk trước khi forward.
- Buffer download response và stream về client theo flow control.
- Giới hạn `max body size`, header/body read timeout, idle timeout.
- Từ chối request với HTTP 413 hoặc 502/504 theo tình huống.
- Giới hạn concurrent streams HTTP/2 hoặc HTTP/3.
- Nén/giải nén nội dung, cache file và thay Content-Encoding.

Nếu upload 64 MiB thất bại ở proxy, giảm MTU trong client VPN **không giải quyết được** body-size limit. Hậu kiểm phải đọc log proxy và backend cùng request ID.

### 15.2. HTTP 413/429/502/504 khác PMTU ra sao?

| Response | Khả năng | Bằng chứng phân biệt |
|---|---|---|
| `413 Payload Too Large` | Body size limit ở proxy/app | Size threshold và policy config/log |
| `429 Too Many Requests` | Rate/quota | Proxy/app metrics, Retry-After nếu có |
| `502 Bad Gateway` | Upstream error, TLS/protocol/reset | Proxy upstream reason/request ID |
| `503 Service Unavailable` | No healthy upstream/overload | Pool health, backend logs |
| `504 Gateway Timeout` | Proxy chờ upstream quá lâu | Upstream connect/read timeout stage |
| HTTP 200 nhưng body thiếu | Truncated transfer, app/proxy bug hoặc client cut | Expected bytes/hash, errors, logs |
| `curl 28` timeout không có HTTP response | Có thể DNS/TCP/TLS/body stall | Trace timeline, capture, app logs |

Không coi mọi status 5xx là MTU dù sự cố xảy ra sau khi tăng kích thước request.

### 15.3. Curl qua forward proxy có thể đo khác đường direct

Nếu ứng dụng phải đi qua forward proxy, `curl --noproxy '*'` cho kết quả khác **không phải** phương án sửa. Direct có thể bị policy chặn, và test direct dùng route/NAT khác. Ghi đường đã được phê duyệt, proxy CA/origin CA và hostname/SNI đúng.

## 16. Kiểm chứng HTTP/2, gRPC và streaming

### 16.1. HTTP/2 có flow control và reset riêng

HTTP/2 multiplexes streams trong một TCP connection, có flow control ở cấp stream/connection. Khi tải lớn:

- Một stream có thể bị `RST_STREAM` mà TCP connection vẫn sống.
- Proxy có thể giới hạn header size, stream duration hoặc buffer.
- Window updates có thể chậm do app/receiver, gây stall **không liên quan MTU**.
- `curl --http2` qua TLS có thể fallback HTTP/1.1 nếu ALPN không thỏa; phải đọc HTTP version thực.

```bash
# Chỉ endpoint cho phép; xác minh protocol thực và tải body
curl --http2 -v \
  --connect-timeout 5 --max-time 120 \
  -o download-h2.bin \
  -w 'http_version=%{http_version} code=%{http_code} bytes=%{size_download} total=%{time_total}\n' \
  https://download.test.example/diagnostics/blob/16MiB
```

Cần so kết quả với HTTP/1.1 **cùng hostname, remote IP, CA, body và route** nếu muốn cô lập HTTP/2.

### 16.2. gRPC streaming cần xác minh grpc-status

Với gRPC client-streaming hoặc server-streaming, toàn vẹn không chỉ là HTTP status. Một stream có thể trả HTTP/2 `:status 200` nhưng `grpc-status: 4` (DEADLINE_EXCEEDED) hoặc `14` (UNAVAILABLE).

Một kế hoạch hậu kiểm gRPC cần:

- Dùng gRPC client hoặc `grpcurl` hiểu schema/streaming method; `curl -H 'Content-Type: application/grpc' -d ...` thường không đủ.
- Gửi số message/bytes có kiểm soát theo chiều client→server.
- Nhận số message/bytes theo chiều server→client.
- Kiểm tra `grpc-status=0`, application checksum hoặc ack và deadline.
- Ghi proxy/mesh HTTP/2 flow-control, upstream route và mTLS status.
- Giữ đúng HTTP/2 `:authority`, SNI, bearer token/mTLS identity.

Nếu service gọi cả hai chiều trong một bidirectional stream, kiểm tra **request volume và response volume độc lập**, không chỉ stream mở thành công.

### 16.3. Connection reuse làm kiểm chứng khác

Khi thay MTU/MSS/PMTU policy, các connection mới và connection đang mở có thể khác:

- TCP MSS được trao đổi ở SYN/SYN-ACK, không tự “đàm phán lại” trên một connection cũ.
- Proxy/HTTP2 có thể reuse long-lived connections từ trước thay đổi.
- QUIC có PMTU/congestion/path validation logic và state riêng.
- Một ứng dụng có connection pool có thể tiếp tục dùng session cũ rồi lỗi xuất hiện khi restart.

Vì vậy hậu kiểm nên có **fresh connections** và **reused connections** nếu chúng nằm trong triệu chứng thực. Không restart service để xóa bằng chứng trước khi ghi lại pool/session state.

## 17. QUIC/HTTP3: datagram lớn cần phép thử riêng

### 17.1. QUIC sử dụng UDP nên không có TCP MSS

QUIC chạy trên UDP và cung cấp cơ chế packetization, ACK, loss detection, congestion control riêng. QUIC v1 yêu cầu datagram chứa client Initial ở kích thước UDP payload **ít nhất 1200 byte** theo điều kiện chuẩn; điều đó không có nghĩa **mọi** QUIC datagram đều phải 1200 byte.

Nếu sửa lỗi MTU bằng TCP MSS clamp, HTTP/2/TCP có thể phục hồi nhưng HTTP/3/QUIC vẫn lỗi. Cần kiểm thử độc lập:

```bash
# Đòi hỏi curl có HTTP/3 support và endpoint test có h3
curl -V
curl --http3-only -v \
  --connect-timeout 5 --max-time 120 \
  -o download-h3.bin \
  -w 'version=%{http_version} code=%{http_code} bytes=%{size_download} total=%{time_total}\n' \
  https://download.test.example/diagnostics/blob/16MiB
```

Nếu cần upload QUIC, dùng `--http3-only` với endpoint upload được phép, và so server checksum như TCP. Nếu curl build không hỗ trợ HTTP/3, failure option **không chứng minh UDP bị chặn**.

### 17.2. Path MTU với UDP khác TCP

Datagram UDP quá lớn có thể bị drop hoặc yêu cầu ứng dụng/transport điều chỉnh packet size. TCP stack có thể tự phân đoạn dựa trên MSS trong khi UDP sender phải hiểu giới hạn datagram hoặc dùng transport như QUIC có cơ chế PMTU thích hợp.

Dấu hiệu cần thu từ QUIC endpoint/qlog:

- Packet number/size, RTT, PTO, loss, ACK.
- Handshake hoàn tất hay không.
- Path MTU discovery, ICMP PTB nếu có và validation.
- Connection IDs/path migration/NAT rebinding nếu đường đổi.
- Stream response status, bytes và hash ở tầng ứng dụng.

Không suy đoán QUIC “truyền tốt vì TCP truyền tốt” hoặc “UDP mở vì `nc -u` trả success”.

## 18. Kiểm chứng ở cả client lẫn server, không chỉ nhìn client

Một phép thử đáng tin cần hai góc nhìn:

| Lớp | Client ghi | Server/proxy ghi |
|---|---|---|
| DNS/route | Hostname, remote IP, local route | IP mà server nhận, proxy upstream destination |
| TCP/TLS | Connected, TLS verified, ALPN, timeout | Accepted connection, mTLS verification |
| Upload | Bytes đã gửi theo client, HTTP status | Bytes thực nhận, digest, storage receipt |
| Download | Bytes đã nhận, digest | Bytes đã gửi, object digest/version |
| Network loss | TCP retransmission/RTT, ICMP | Counters NIC/firewall, receive drops, retransmits |
| HTTP/gRPC | Status, final URL, grpc-status | Request ID, backend status, application errors |
| Resource | CPU/network utilization client | CPU, disk, network, proxy buffering/quota |

### 18.1. “Client đã gửi đủ” và “server đã nhận đủ” là hai mệnh đề

Một write call của ứng dụng có thể trả thành công khi dữ liệu được đưa vào socket buffer, **không** đảm bảo remote app đã xử lý hoặc ghi bền. Muốn xác nhận upload hoàn thành, phải dùng application receipt/hash phía server hoặc đọc ngược object đã lưu.

### 18.2. “Server đã gửi đủ” chưa chứng minh client nhận đủ

Một server log có thể ghi expected Content-Length hoặc đã queue toàn bộ response, nhưng client vẫn có thể timeout sau một phần body. So actual bytes_received và checksum tại client với expected server object. Nếu lỗi chỉ khi client đọc chậm, cần kiểm tra receiver buffer/window và resource, không tự quy cho PMTU.

### 18.3. Đồng bộ đồng hồ

Khi so pcap client/server/firewall và logs, timestamp cần thống nhất timezone và độ lệch. Ví dụ `2026-12-08T10:20:00+07:00` tương đương `2026-12-08T03:20:00Z`. Nếu NTP có lệch, ghi offset; một packet thiếu trong cửa sổ log có thể do thời gian không khớp.

## 19. Tiêu chí chấp nhận (acceptance criteria) thay vì “có vẻ ổn”

Không có một mức throughput hoặc packet loss “PASS” chung cho mọi hạ tầng. Chọn ngưỡng theo **SLO, đường truyền, tải và mục tiêu incident**.

### 19.1. Bộ tiêu chí tối thiểu

- Cả **upload và download** với kích thước từng gây lỗi hoàn tất trong timeout phù hợp.
- Không thiếu byte: expected size và actual size khớp.
- SHA-256 nguồn/đích trùng, hoặc cơ chế kiểm tra toàn vẹn tương đương của ứng dụng.
- HTTP 2xx đúng endpoint hoặc `grpc-status=0` theo hợp đồng nghiệp vụ; không chỉ CONNECT 200.
- TLS verification và mTLS identity (nếu có) vẫn được bật/đúng.
- Không tăng bất thường retransmits/ICMP errors/drops/CPU hoặc buffer queue trong cửa sổ test so baseline.
- Tốc độ và P95/P99 latency đáp ứng **ngưỡng đã thỏa thuận**, không suy từ một lượt nhanh.
- Không gây lỗi mới cho giao thức/đường đã khỏe: download, upload, DNS, IPv6, QUIC, proxy.
- Các replica/tuyến/VPN liên quan có kết quả nhất quán.
- Kiểm tra khi mở session mới và sau idle/connection reuse khi triệu chứng ban đầu cần.

### 19.2. Ví dụ một rubric nội bộ (giả định)

| Hạng mục | Ngưỡng PASS minh họa | FAIL hoặc cần xem lại |
|---|---|---|
| Upload 16 MiB | 10/10 hoàn tất, digest đúng | Bất kỳ mất byte/hash mismatch |
| Download 16 MiB | 10/10 hoàn tất, digest đúng | Truncated/timeout |
| Upload 64 MiB | 5/5 hoàn tất trong 90 s | Không đủ lượt/timeout |
| Download 64 MiB | 5/5 hoàn tất trong 90 s | Có retry vô hạn |
| HTTP/TLS | Cert verified, HTTP status đúng | Dùng `-k`/403/502 |
| iperf3 hai chiều | Throughput gần baseline được duyệt | Một chiều tụt sâu so baseline |
| TCP health | Retransmit rate và RTT không xấu hơn đáng kể | Spike lặp lại tương quan lỗi |
| PMTU/control | Không còn black-hole ở hai hướng liên quan | PTB bị drop và stall tái hiện |
| Hồi quy | Client/subnet/VPN/edge liên quan đều PASS | Chỉ test một đường |

**Đây là ví dụ**, không áp đặt 90 giây hoặc 10/10 làm tiêu chuẩn tuyệt đối. Một sản phẩm có SLO khác có thể dùng 99.9% success theo tập mẫu lớn và kiểm tra error budget; nên ghi cách tính và số mẫu thực.

### 19.3. Vì sao phải có cả tiêu chí chức năng và chất lượng?

Một download 64 MiB cuối cùng hoàn tất sau 20 lần retransmission nhưng mất 8 phút, trong khi SLO 30 giây, vẫn **không PASS** về trải nghiệm. Ngược lại, một flow đạt throughput cao nhưng digest mismatch cũng FAIL. Do đó:

```text
ACCEPTANCE = functional completion
           + data integrity
           + performance/SLO
           + security context
           + absence of regression
```

## 20. Ma trận thử sau sửa: đi từ tối thiểu tới thực tế

Một bảng thử cho một đường VPN và endpoint kiểm thử:

| ID | Nguồn | Đích | Hướng dữ liệu lớn | Kích thước | Protocol | Điều cần chứng minh |
|---|---|---|---|---:|---|---|
| T01 | Client VPN | Test server | C→S upload | 64 KiB | HTTPS/TCP | Cơ bản, không MTU stall |
| T02 | Client VPN | Test server | S→C download | 64 KiB | HTTPS/TCP | Cơ bản chiều về |
| T03 | Client VPN | Test server | C→S upload | 16 MiB | HTTPS/TCP | Bytes/hash/server receipt |
| T04 | Client VPN | Test server | S→C download | 16 MiB | HTTPS/TCP | Bytes/hash/client receipt |
| T05 | Client VPN | Test server | C→S upload | 64 MiB | HTTP/2/TLS | Hồi quy lỗi từng xảy ra |
| T06 | Client VPN | Test server | S→C download | 64 MiB | HTTP/2/TLS | Hồi quy download |
| T07 | Client VPN | iperf3 server | C→S | 20 s | TCP test port | Throughput/loss theo chiều gửi |
| T08 | Client VPN | iperf3 server | S→C | 20 s | TCP `-R` | Throughput/loss chiều về |
| T09 | Client VPN | Test server | C→S upload | 16 MiB | HTTP/3/QUIC | Nếu production dùng h3 |
| T10 | Client VPN | Test server | S→C download | 16 MiB | HTTP/3/QUIC | Nếu production dùng h3 |
| T11 | Client khác subnet | Test server | Hai chiều | Theo SLO | Đúng app protocol | Kiểm tra phạm vi |
| T12 | Client VPN sau idle | Test server | Hai chiều | Theo SLO | Đúng app protocol | Hồi quy state/session |

Không cần chạy tất cả 12 trường hợp nếu hạ tầng không hỗ trợ hoặc nằm ngoài sự cố; nhưng **phải có hai hướng**, kích thước liên quan triệu chứng và đường thực. Các trường hợp bị bỏ phải ghi lý do và mức độ chưa được xác minh.

### 20.1. Định dạng kết quả mỗi lượt

```text
test_id=T05
timestamp=2026-12-08T10:22:00+07:00
source=client-vpn-17
source_ip=10.20.4.18
vpn_tunnel=on
target_ip=203.0.113.50
hostname=upload.test.example
protocol=HTTP/2 over TLS
direction=C_to_S
payload_bytes_expected=67108864
client_bytes_uploaded=67108864
server_bytes_received=67108864
sha256_match=true
http_code=201
curl_exit=0
duration_s=9.7
retry_count=0
notes=none
```

Nếu không có server receipt hoặc hash độc lập, trường đó phải là `unknown`, không ghi `true` theo phỏng đoán.

## 21. Quy trình hậu kiểm 10 bước

### Bước 1 — Ghi bằng chứng và thay đổi ban đầu

Ghi incident ID, triệu chứng trước sửa, ranh giới đã xác định, cấu hình thay đổi (MTU/MSS/ICMP policy/tunnel/gateway), owner, rollout time, điều kiện rollback. Không sửa thêm thứ khác trong lúc đo nếu không cần thiết.

### Bước 2 — Khóa nguồn, đích và security context

Dùng đúng client/namespace/VPN/proxy, URL/hostname/SNI, CA, token test, HTTP version, path và DNS endpoint. Nếu cần cố định IP với `curl --resolve`, chỉ làm trong đường direct được phép; không dùng `-k`.

### Bước 3 — Đo network control-plane cơ bản

Kiểm tra interface MTU, route, DNS, TCP connect, TLS certificate verification, ICMP probe có kiểm soát. Ghi rằng bước này **chỉ là precheck**, chưa xác minh truyền tải lớn.

### Bước 4 — Thử upload nhỏ và download nhỏ

Xác minh hai hướng hoạt động trong điều kiện tối thiểu; tránh test lớn ngay nếu endpoint bị giới hạn auth/body.

### Bước 5 — Thử upload lớn đủ gây lại triệu chứng

Gửi file kiểm thử có digest biết trước, ghi số bytes client gửi, server nhận, SHA-256 và HTTP/gRPC result. Nếu fail, xác định client/proxy/backend dừng ở chặng nào.

### Bước 6 — Thử download lớn tương đương

Dùng object cố định có digest biết trước, xác minh bytes/hash, response completeness, throughput và server logs. Không dùng HEAD thay GET.

### Bước 7 — Quan sát transport ở cả hai chiều

Đọc TCP MSS/SYN nếu thay clamp, packet/ICMP PTB, retransmits, RTT/cwnd, interface drops và NAT/conntrack theo timeline; đối chiếu nơi gói bị mất. Không kết luận root cause từ một counter cộng dồn.

### Bước 8 — Kiểm thử protocol và đường biến thể liên quan

HTTP/2, HTTP/3/QUIC, gRPC streaming, IPv4/IPv6, VPN/edge/proxy và connection reuse tùy phạm vi incident. Không chạy đường bypass bị policy cấm.

### Bước 9 — Đánh giá SLO, chất lượng và hồi quy

Tính success rate theo N lượt, latency p50/p95/p99 khi đủ mẫu, throughput, bytes/hash, retransmit delta, timeout, CPU/queue. So baseline và các nhóm liên quan. Nếu còn lỗi/không đủ bằng chứng, đánh dấu `PARTIAL/FAIL` thay vì ép PASS.

### Bước 10 — Kết luận, chuyển giao và theo dõi

Ghi test cases, kết quả, bằng chứng, bất thường, phạm vi chưa kiểm tra, owner/rollback. Sau khi owner xác nhận đáp ứng tiêu chí, theo dõi metrics production phù hợp một cửa sổ kiểm tra được thống nhất. Không cam kết “đã ổn vĩnh viễn” chỉ từ một batch test.

## 22. Ca thực hành A — download khỏe nhưng upload lớn vẫn stall

### 22.1. Bối cảnh

Đường VPN vừa được giảm inner MTU. Test sau sửa:

```text
GET 64 MiB (server -> client): PASS, 64 MiB, SHA256 OK, 12 s
POST 64 MiB (client -> server): FAIL at ~31 MiB, curl 28 timeout
Client TCP: repeated retransmissions after application data
Server TCP: no new bytes after offset ~31 MiB
```

### 22.2. Giả thuyết

- PMTU client→server hoặc MSS server quảng bá chưa phù hợp.
- Tunnel xử lý chiều client→server khác đường về.
- ICMP PTB về client bị chặn.
- Proxy upload buffering hoặc backend body-read timeout.
- NIC offload/capture point gây hiểu nhầm nếu chỉ xem packet sizes host.

### 22.3. Phép thử quyết định

1. Giữ cùng source/edge/proxy, đọc SYN và SYN-ACK MSS, route tunnel.
2. Capture trước và sau VPN theo hướng client→server.
3. Xem ICMP PTB/Frag Needed gửi về **client**, counters firewall và packet loss.
4. So bytes mà proxy nhận với bytes backend nhận.
5. Dùng iperf3 C→S trong test port được phép để bổ sung transport evidence.
6. Xác minh ứng dụng nhận đủ hash khi sửa đúng ranh giới.

**Không kết luận** download PASS nghĩa hai chiều MTU đã sửa. Đây là **FAIL hậu kiểm** cho mục tiêu upload lớn.

## 23. Ca thực hành B — upload khỏe, download đứt ở một kích thước

### 23.1. Dữ liệu

```text
POST 32 MiB: client sent 32 MiB, server receipt SHA256 OK
GET 32 MiB: client received 4,718,592 bytes then curl 28 timeout
Server log: response streaming started, no HTTP app exception
WAN gateway: many retransmissions server -> client
```

### 23.2. Cách diễn giải

Lỗi nằm ở đường **server→client** hoặc cơ chế đẩy response (proxy buffering/receiver flow-control), không thể từ đây gọi là upload failure. Hãy đo MSS trong SYN **client quảng bá** (liên quan kích thước segment server gửi), PMTU chiều về, capture WAN/inner VPN và receiver window.

Nếu server nhận ICMP PTB đúng chiều nhưng tiếp tục phát segment quá lớn, xem server/tunnel routing và PMTU cache. Nếu client nhận TCP data đầy đủ nhưng app không ghi file hoàn chỉnh, ưu tiên lỗi application/disk.

## 24. Ca thực hành C — ping nhỏ PASS, DF probe lớn FAIL

### 24.1. Bối cảnh

Tunnel underlay L3 MTU 1500, encapsulation làm inner PMTU thấp hơn. Sau sửa firewall, ping nhỏ PASS, probe IPv4 payload 1472 với DF không qua VPN; payload 1300 PASS. Upload/download 16 MiB cùng client lại PASS sau TCP MSS clamp.

### 24.2. Kết luận đúng

- Probe 1472 yêu cầu IPv4 IP packet khoảng 1500 byte trước tunnel, có thể **vượt inner PMTU**. FAIL của probe này **không tự chứng minh khắc phục thất bại**, nếu thiết kế inner PMTU thấp hơn và TCP đã packetize đúng.
- Ngược lại, upload/download 16 MiB PASS chưa đủ để nói mọi UDP datagram lớn cũng khỏe.
- Tiêu chí ứng dụng TCP có thể đạt nếu hai hướng data đúng hash/SLO và PMTU behavior phù hợp thiết kế.
- Ghi expected inner PMTU do chủ hệ thống xác nhận, không cố “đẩy cho qua 1472” bằng cách mở tất cả fragmentation.

## 25. Ca thực hành D — iperf3 hai chiều PASS, HTTP POST lớn 413

### 25.1. Quan sát

```text
iperf3 TCP C->S: 800 Mbit/s, no significant loss
iperf3 TCP S->C (-R): 780 Mbit/s, no significant loss
HTTP POST 64 MiB: 413 Payload Too Large
Proxy configured max request body: 32 MiB
HTTP GET 64 MiB: 200, SHA256 OK
```

### 25.2. Kết luận

Transport test trên đường/port iperf3 có kết quả tốt, nhưng lỗi POST do **body-size policy** của proxy, không phải PMTU black hole. Nếu mục tiêu của sự cố là upload 64 MiB qua proxy, hậu kiểm **vẫn FAIL** dù iperf3 PASS. Hành động thuộc owner proxy/application, có đánh giá rủi ro khi thay body limit; không giảm MTU hoặc chỉnh MSS để sửa 413.

## 26. Ca thực hành E — lỗi chỉ khi HTTP/3, TCP đã phục hồi

### 26.1. Triệu chứng

Sau bật MSS clamping:

```text
HTTP/2 over TCP upload 16 MiB: PASS
HTTP/2 over TCP download 16 MiB: PASS
HTTP/3-only upload 16 MiB: FAIL timeout
HTTP/3-only download 16 MiB: FAIL initial/handshake timeout
```

### 26.2. Phân tích

MSS clamping chỉ điều chỉnh TCP behavior. QUIC chạy trên UDP, có packetization/PMTU discovery riêng và có thể bị chặn UDP/443 hoặc ICMP PTB. Kiểm tra QUIC Initial/Handshake, 1200-byte Initial datagram, UDP NAT/firewall policy, tunnel outer MTU và qlog.

**Không đánh dấu hoàn thành** nếu production app/browser kỳ vọng HTTP/3 và lỗi gây độ trễ/fallback không đáp ứng SLO. Nhưng nếu tổ chức **chủ động** không hỗ trợ HTTP/3 trên đường đó, ghi thiết kế và xác minh fallback được chấp thuận thay vì tự mở UDP.

## 27. Ca thực hành F — IPv4 tải lớn ổn, IPv6 còn black hole

### 27.1. Dữ liệu

Hostname có cả A và AAAA. Trên cùng client:

```text
curl -4 GET 32 MiB: PASS
curl -4 POST 32 MiB: PASS
curl -6 GET 32 MiB: timeout after partial body
curl -6 POST 32 MiB: intermittent failure
Firewall: ICMPv6 Packet Too Big filtered on return path (observed)
```

### 27.2. Xử lý theo bằng chứng

Cần xác minh rule/counters đúng **ICMPv6 Type 2** liên quan flow, IPv6 route, source/dest, PMTU/tunnel và capture ở ranh giới. IPv6 routers không fragment nên việc chặn PTB có thể tạo black hole khi sender phát packet lớn.

Không tắt IPv6 toàn mạng hoặc mở tất cả ICMPv6 thiếu kiểm soát. Chủ sở hữu network/security phê duyệt policy cần thiết, sau đó thử lại **upload/download trên IPv6** cùng byte/hash/SLO.

## 28. Ca thực hành G — VPN một chiều khỏe vì hai nhánh egress khác nhau

### 28.1. Bối cảnh

Download test được route qua gateway A, upload về backend đi gateway B do policy routing/ECMP. Gateway A đã áp fix MTU, gateway B chưa.

```text
Client -> test host upload: route via gateway B (old inner MTU)
Test host -> client download: route via gateway A (new inner MTU)
```

Đây là tình huống khái niệm: thực tế đường reply và forward có thể bất đối xứng tùy BGP/route.

### 28.2. Phép thử

- Thu traceroute/route/policy logs chỉ như thông tin bổ trợ.
- Quan sát packet tại các gateways chính xác thay vì chỉ interface client.
- Đối chiếu cấu hình tunnel/MTU/ICMP theo từng replica.
- Chạy kiểm thử qua những flow/đường đại diện trong phạm vi được phép.
- Sau rollout được phê duyệt, xác minh cả hai hướng và mọi gateway liên quan.

Không kết luận một gateway “đã sửa” nghĩa toàn hệ thống đã đồng nhất.

## 29. Ca thực hành H — nén làm bài test 100 MiB không thực sự tải lớn

### 29.1. Hiện tượng

Một API trả JSON dữ liệu lặp được nén rất mạnh. App báo “file 100 MiB tải trong 0,5 giây”, nhưng WAN counters chỉ tăng 1 MiB. Nhóm vận hành kết luận đường truyền lớn đã hoàn hảo.

### 29.2. Giải thích

**100 MiB sau giải nén** không đồng nghĩa 100 MiB bytes trên đường truyền. Nếu mục tiêu là kiểm tra hiệu ứng PMTU/loss dưới tải lớn, file nén mạnh có thể **không tạo đủ traffic**.

Cần ghi Content-Encoding, size_download theo định nghĩa client, bytes on-wire và payload hash. Dùng test blob có entropy và kích thước truyền thực được biết; không tắt nén của hệ thống production ngoài phạm vi đã duyệt.

## 30. Ca thực hành I — dữ liệu đầy đủ nhưng throughput không đạt SLO

### 30.1. Dữ liệu

Sau sửa MTU, upload/download 64 MiB đều có SHA256 đúng, nhưng:

```text
Baseline before incident (healthy):
  download 64 MiB p95 = 4 s
After fix:
  download 64 MiB p95 = 38 s
  repeated TCP retransmits, RTT spikes
  interface queue drops increased during tests
```

### 30.2. Kết luận

Chức năng và toàn vẹn có thể PASS nhưng hiệu năng **FAIL** nếu SLO p95 là 5 giây. Điều tra congestion, queueing, QoS, policing, receiver flow control hoặc vấn đề MTU chưa hết; đừng đóng incident chỉ vì request không còn timeout.

**Đặt rõ:** “Truyền đủ byte, chưa phục hồi performance/SLO”.

## 31. Ca thực hành J — đường mới PASS, kết nối cũ vẫn lỗi

### 31.1. Bối cảnh

NAT gateway/MSS rule đã được thay theo change plan. Lệnh curl tạo kết nối mới PASS với upload/download, nhưng ứng dụng sử dụng HTTP/2 connection pool lâu dài vẫn gặp stall.

### 31.2. Phân tích

MSS đã được trao đổi lúc TCP handshake của connection cũ; một số proxy/connection pool có thể vẫn giữ state cũ. Cần so **fresh connection** với **reused pooled connection**, log app/sidecar và sequence của incident. Nếu khắc phục chỉ hiệu lực trên connection mới, tiêu chí hồi quy production chưa hoàn tất nếu ứng dụng còn các phiên cũ trong giai đoạn chuyển tiếp.

Không restart toàn bộ service trước khi lưu bằng chứng; mọi thay đổi connection pool/restart cần phối hợp owner và đánh giá gián đoạn.

## 32. Ca thực hành K — upload hash khác dù HTTP 200

### 32.1. Quan sát

```text
Client file:
  bytes=16777216
  SHA256=A

curl upload:
  sent=16777216
  HTTP status=200

Server receipt:
  bytes_received=16777216
  SHA256=B (B != A)
```

### 32.2. Kết luận

**FAIL toàn vẹn** dù đủ số byte và HTTP 200. Nhưng hash mismatch **không tự chứng minh mạng đã sửa sai MTU**: TCP/TLS thường phát hiện corruption trong truyền tải, nên cần kiểm tra proxy/body transformations, content encoding, server parsing/storage, file source thay giữa lúc đọc và test protocol.

Phải giữ request ID, payload version/digest, server raw bytes hash theo đúng điểm xử lý và response semantics. Không bỏ qua mismatch vì throughput cao.

## 33. Ca thực hành L — chỉ một CDN edge lỗi khi tải xuống lớn

### 33.1. Dữ liệu

```text
api.test.example -> edge A 203.0.113.50: 10/10 64 MiB downloads PASS
api.test.example -> edge B 198.51.100.20: 4/10 downloads stall
Both edges: small GET 1 KiB 10/10 PASS
Edge B VPN path: ICMP PMTU related drops seen in matching window
```

### 33.2. Phép thử

Giữ hostname/SNI/certificate verification; nếu đường direct được cấp phép, `curl --resolve api.test.example:443:IP` giúp cố định edge để đo, nhưng backend phía LB vẫn có thể thay. Ghi cache status, object version, Content-Length/Encoding, egress path, packet/ICMP và edge logs. Nếu đi forward proxy, `--resolve` phía client không đảm bảo proxy chọn đúng edge.

Một edge PASS **không đủ đóng sự cố** khi người dùng bị phân phối đến edge B. Sau sửa, kiểm thử edge B cùng điều kiện và kiểm tra routing/traffic distribution.

## 34. Bộ câu hỏi đánh giá trước khi đóng sự cố

Khi đọc báo cáo, người kiểm tra cần trả lời được:

1. Triệu chứng ban đầu có phải do truyền tải lớn, và ngưỡng kích thước nào từng thất bại?
2. Thay đổi đã áp ở đâu, vào thời điểm nào, được xác nhận hiệu lực bằng dữ liệu gì?
3. Có test **cả upload và download** trên đúng source/destination/proxy/VPN không?
4. Dung lượng gửi/nhận là **bytes ứng dụng thực** hay chỉ header/size sau giải nén?
5. Có checksum/receipt hai phía để biết nội dung đã đủ và chính xác không?
6. Test dùng HTTP/1.1, HTTP/2, HTTP/3, gRPC hoặc iperf3 nào? Có đúng protocol production?
7. Có đo **fresh và reused** connection nếu app có pooling?
8. TCP MSS trong SYN và SYN-ACK đã quan sát chưa nếu fix là MSS clamp?
9. PMTU/ICMP PTB/Frag Needed đã kiểm tra ở sender đúng chiều chưa?
10. Có thiết bị/tunnel/NAT/route bất đối xứng không?
11. Proxy/body limit/quota đã loại trừ hợp lý chưa?
12. IPv4/IPv6, các edge và mạng người dùng bị ảnh hưởng đã được đại diện chưa?
13. Có đo throughput, latency p95/p99, retransmits, drops và error rate với sample size phù hợp?
14. Có tác động tới bảo mật/allowlist/TLS do thử hoặc fix không?
15. Nếu còn một trường hợp FAIL, báo cáo có phân loại rõ và owner tiếp theo không?

Nếu nhiều mục không có dữ liệu, đánh dấu **incomplete validation**. Một câu “ping ổn và curl 200” không phải kết quả hậu kiểm truyền tải lớn hai chiều.

## 35. Mẫu báo cáo hậu kiểm MTU/PMTU

```text
Incident: Large payload stalls over site-to-site VPN
Window: 2026-12-08T10:00:00+07:00 -> 10:45:00+07:00
Owner: network/VPN + app team
Source: client-vpn-17, 10.20.4.18, tunnel vpn0
Target: test-server.internal.example -> 203.0.113.50:443
Protocol: HTTPS over HTTP/2/TCP (ALPN h2 checked)
TLS: verified, no insecure flags
Change applied:
  VPN tunnel inner MTU updated per approved design;
  PMTU-related ICMP policy adjusted through change control
Change window:
  2026-12-08T10:10:00+07:00
Baseline before:
  upload 64 MiB repeatedly timed out; download 64 MiB succeeded
Expected:
  upload + download 64 MiB each complete, SHA-256 exact, within SLO
Inputs:
  payload=64 MiB synthetic, expected SHA256 from manifest
  source and destination verified, proxy route unchanged
After test matrix:
  T01 small upload: PASS
  T02 small download: PASS
  T03 16 MiB upload: PASS, server receipt bytes+digest match
  T04 16 MiB download: PASS, client bytes+digest match
  T05 64 MiB upload: PASS 5/5, p95 under approved SLO
  T06 64 MiB download: PASS 5/5, p95 under approved SLO
  T07 iperf3 C->S: PASS versus baseline, 20 s
  T08 iperf3 S->C (-R): PASS versus baseline, 20 s
  T09 HTTP/3: NOT IN SCOPE; h3 not used by production
  T10 IPv6: NOT IN SCOPE; endpoint has no IPv6 route
Evidence:
  gateway tunnel interface, route, counters, 2-sided pcap snapshot
  SYN/SYN-ACK MSS and ICMP PMTU evidence from approved test window
  curl HTTP status, sizes, digests and request IDs
  retransmissions, RTT and NIC drops delta monitored
Result:
  PASS for documented IPv4/HTTP2 client <-> server production path
Remaining risk:
  Other regions/edge paths untested; separate rollout owned by network
Security:
  TLS verify enabled, no keys or real customer data in test
Next:
  Monitor error rate and throughput under agreed operations window
```

Các số liệu trong mẫu chỉ minh họa. Báo cáo thật cần thông tin đo cụ thể; nếu upload 5/5 thành công nhưng không có independent server receipt, không được ghi “digest match” bịa đặt. Nếu một protocol/path quan trọng chưa đo, nêu rõ phạm vi chưa xác minh.

## 36. Bài tập luyện tập có đáp án

### Bài 1 — Ping nhỏ thành công, đã sửa xong MTU chưa?

**Đề:** Sau đổi tunnel MTU, `ping -c 3` tới server có reply và GET 1 KiB nhận 200.

**Đáp án:** Chưa đủ. Đó là precheck DNS/IP/ICMP/HTTP nhỏ. Cần upload và download đủ lớn theo lỗi ban đầu, xác minh bytes/hash và SLO, quan sát TCP/ICMP nếu cần.

### Bài 2 — POST 64 MiB lỗi, GET 64 MiB khỏe

**Đáp án:** Chưa PASS hai chiều. Hướng client→server còn lỗi hoặc proxy/backend upload path khác. Kiểm tra MSS server quảng bá, client PMTU, gateway/proxy upload buffering, receiver bytes và packet.

### Bài 3 — MSS nào liên quan server gửi về client?

**Đáp án:** MSS **client quảng bá trong SYN** ảnh hưởng lượng TCP payload peer server có thể gửi vào client. MSS server quảng bá trong SYN-ACK liên quan chiều client gửi lên. Còn PMTU sender và TCP options cũng tham gia.

### Bài 4 — Probe IPv4 DF 1472 FAIL qua VPN nhưng HTTP/TCP lớn PASS

**Đáp án:** Probe 1472 yêu cầu IP packet khoảng 1500 byte trong mô hình không options; inner PMTU qua tunnel có thể thấp hơn. Nếu TCP đã segment phù hợp và upload/download đạt hash/SLO, fail probe trên kích thước vượt thiết kế không tự động là lỗi chưa sửa. Ghi PMTU kỳ vọng và phạm vi TCP/UDP khác nhau.

### Bài 5 — Checksum bên nhận tồn tại, có đủ không?

**Đáp án:** Không. Mọi file kể cả truncated đều có SHA-256. Phải so digest với giá trị expected độc lập từ nguồn hoặc manifest, cùng số bytes.

### Bài 6 — HTTP 200 khi upload có chứng minh server lưu đủ không?

**Đáp án:** Không mặc định. Endpoint có thể chỉ xác nhận nhận/queue request. Cần server receipt bytes/hash và kiểm tra durable object nếu SLO yêu cầu.

### Bài 7 — iperf3 -R kiểm tra chiều nào?

**Đáp án:** Trong test iperf3 thông thường, `-R` làm server gửi payload về client. Nó đo chiều server→client nhưng vẫn trên test port/đường iperf3, không thay thế HTTP GET.

### Bài 8 — iperf3 thành công nhưng upload HTTP 413

**Đáp án:** Có thể do proxy/app body-size limit, không phải PMTU. Kiểm tra rule, logs và nâng giới hạn chỉ theo change được duyệt nếu nghiệp vụ cần.

### Bài 9 — TCP upload/download khỏe, HTTP/3-only timeout

**Đáp án:** TCP MSS clamp không kiểm tra QUIC/UDP PMTU. Cần đúng client HTTP3, log QUIC, UDP capture/policy, ICMP PTB và server support. Nếu h3 không được hỗ trợ theo policy, ghi ngoại lệ/fallback, không tự mở UDP.

### Bài 10 — IPv4 khỏe, IPv6 dữ liệu lớn lỗi

**Đáp án:** Phải thử IPv6 ở cả hai hướng, xác định ICMPv6 Packet Too Big/route/MTU/ACL, không quy toàn bộ mạng bị lỗi hoặc tắt IPv6 tùy tiện.

### Bài 11 — TCP retransmission tăng nghĩa chắc chắn PMTU sai?

**Đáp án:** Không. Retransmission có thể do congestion, queue, policing, loss, asymmetric route hay thiết bị nhận chậm. Cần liên hệ kích thước packet, PTB, ranh giới mất gói và baseline.

### Bài 12 — tcpdump thấy packet 64 KiB trên NIC MTU 1500

**Đáp án:** Có thể do TSO/GSO/GRO hoặc offload ở host; không chứng minh packet on-wire có IP length 64 KiB. Kiểm tra capture point độc lập/driver metrics và encapsulation.

### Bài 13 — Tải 100 MiB đã nén thành 1 MiB

**Đáp án:** Không tương đương test 100 MiB bytes trên đường. Ghi Content-Encoding và bytes on-wire; dùng dữ liệu test ít nén khi muốn đo path dưới tải lớn.

### Bài 14 — GET HTTP/2 200 nhưng file thiếu 1 MiB

**Đáp án:** FAIL tính hoàn chỉnh. Đọc curl exit code, actual bytes, response length/chunking, server/object digest, proxy logs; một 200 chưa đủ chứng minh truyền đúng.

### Bài 15 — Dùng `--resolve` để cố định CDN edge qua forward proxy

**Đáp án:** Local `--resolve` không đảm bảo proxy tự dùng IP được chỉ định, vì proxy có thể tự resolve origin. Phải kiểm tra proxy upstream log/đường direct có phê duyệt, giữ hostname/SNI/TLS verification.

### Bài 16 — SLO tốc độ vẫn kém dù đủ hash

**Đáp án:** Chức năng/toàn vẹn PASS nhưng hiệu năng có thể FAIL. So p95/p99/throughput và retransmit/loss/queue so SLO trước khi đóng incident.

### Bài 17 — Client bytes uploaded khớp, server không có receipt

**Đáp án:** Chỉ chứng minh client báo đã gửi, **chưa chứng minh server nhận và kiểm tra đủ**. Dùng endpoint receipt/đọc ngược object hoặc server logs; ghi thiếu bằng chứng nếu chưa có.

### Bài 18 — HTTP/2 gRPC status 14 dù HTTP status 200

**Đáp án:** RPC không thành công; cần đọc `grpc-status` và transport/stream logs. Không gọi PASS chỉ vì HTTP 200.

### Bài 19 — Kết nối mới PASS, connection pool cũ lỗi

**Đáp án:** Hậu kiểm chưa toàn diện. MSS được trao đổi khi bắt tay TCP; pool cũ có thể giữ trạng thái khác, cần quan sát fresh/reused sessions và lên kế hoạch draining/restart do owner duyệt.

### Bài 20 — Bật packet capture full payload trong production có cần thiết?

**Đáp án:** Thường không. Chỉ cần metadata/headers và app-side digest để chứng minh toàn vẹn; TLS keylog/full payload có rủi ro bảo mật, phải theo quyền, phạm vi, lưu/xóa được phê duyệt.

## 37. Checklist cuối bài

- [ ] Đã ghi triệu chứng, thời điểm, cấu hình/ranh giới **đã khắc phục** và owner thay đổi.
- [ ] Có mục tiêu PASS/FAIL theo SLO, không chỉ “ping được”.
- [ ] Phép thử dùng đúng client, host/namespace, VPN, proxy, DNS, IP, TLS/SNI và HTTP version.
- [ ] Có test **upload lớn client→server** với size và hash được server xác nhận.
- [ ] Có test **download lớn server→client** với size và hash được client xác nhận.
- [ ] Hai chiều test trên đường đại diện, không so nhầm edge/backend khác mà không ghi nhận.
- [ ] Đã xét payload size có thực sự đi trên mạng hay bị nén/cache/Range.
- [ ] Ghi status HTTP hoặc gRPC, curl exit code, bytes, timing và request ID.
- [ ] Đã kiểm tra MSS SYN và SYN-ACK khi fix liên quan MSS clamping, hiểu đúng hướng tác dụng.
- [ ] Đã kiểm tra PMTU/ICMPv4 Fragmentation Needed và ICMPv6 Packet Too Big ở đúng phía sender khi cần.
- [ ] Có packet capture/metrics theo hai hướng, tính đến tunnel, NAT, proxy và offload.
- [ ] Không quy mọi retransmission, timeout hoặc 5xx cho MTU khi chưa phân biệt congestion, quota, TLS, proxy và app.
- [ ] Nếu production có UDP/QUIC, không chỉ kiểm chứng TCP.
- [ ] Nếu production dùng IPv6, không chỉ kiểm chứng IPv4.
- [ ] Nếu production có connection pooling, kiểm tra fresh và reused connections.
- [ ] Nếu nhiều sites/edges/replicas, hậu kiểm bao phủ các đường từng bị ảnh hưởng.
- [ ] Có số lượt đủ để đánh giá ổn định, throughput, p95/p99 theo SLO và non-regression.
- [ ] Không dùng traffic flood, tắt TLS verify, bypass proxy, flush conntrack hay sửa MTU tùy tiện để vượt test.
- [ ] Kết luận nêu rõ mục đã PASS, mục FAIL/PARTIAL, bằng chứng, rủi ro chưa kiểm tra và owner kế tiếp.

**Kết luận:** Khắc phục MTU/phân mảnh chỉ thực sự được chứng minh khi **luồng dữ liệu lớn qua đúng đường ứng dụng hoạt động theo cả hai chiều**, được xác nhận bằng số byte, tính toàn vẹn, thời gian và chỉ số transport sau thay đổi. Gói ping nhỏ hoặc một HTTP 200 không đủ. Hãy thử upload và download độc lập, đo MSS/PMTU/ICMP và packet loss đúng hướng, phân biệt proxy/ứng dụng với network, và kiểm tra hồi quy IPv4/IPv6, TCP/QUIC, edge, session mới/cũ khi có liên quan. Việc chốt sự cố dựa trên bằng chứng này phản ánh đúng phương pháp của `NETWORK_TROUBLESHOOTING`: đo đạc, cô lập và xác minh thay vì điều chỉnh cấu hình theo phỏng đoán.
