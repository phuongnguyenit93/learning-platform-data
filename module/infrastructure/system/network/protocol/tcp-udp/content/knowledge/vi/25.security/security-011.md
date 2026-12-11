# Bảo vệ dữ liệu nhạy cảm trong log và bản chụp gói

Log và packet capture giúp chẩn đoán lỗi TCP/UDP, nhưng chúng cũng có thể chứa thông tin nhận dạng cá nhân, token xác thực, cookie phiên, địa chỉ nội bộ, tên dịch vụ và nội dung trao đổi. Một file PCAP lấy trong vài phút có thể ghi lại nhiều request của nhiều người dùng; một dòng log tưởng như vô hại cũng có thể để lộ email, URL có token hoặc địa chỉ IP.

Nguyên tắc an toàn là **thu thập ít nhất dữ liệu cần thiết, giới hạn người truy cập và thời gian lưu, rồi chia sẻ bản đã giảm thiểu thông tin**. Không ghi toàn bộ payload chỉ vì tiện. Không xem TLS là lý do để bỏ qua bảo vệ capture: capture tại endpoint có thể thấy dữ liệu trước khi mã hóa hoặc sau khi giải mã, và file TLS key log có thể cho phép giải mã các phiên tương ứng.

Sau bài học, bạn có thể:

- Nhận diện PII, credential, secret và metadata nhạy cảm trong log/PCAP.
- Thiết kế structured logging theo allowlist và che dữ liệu theo ngữ cảnh.
- Phân biệt masking, redaction, pseudonymization và anonymization.
- Giải thích dữ liệu nào vẫn lộ trong capture TCP/TLS, UDP và QUIC.
- Thu thập packet capture có phạm vi, bộ lọc, snap length và thời gian giới hạn.
- Bảo vệ PCAP, TLS key log và log ứng dụng trong lưu trữ, truy cập, retention và chia sẻ.
- Tạo bản tóm tắt packet chỉ chứa trường cần cho chẩn đoán.
- Xử lý sự cố khi log hoặc capture vô tình chứa dữ liệu nhạy cảm.

## 1. Vì sao log và packet capture có thể nhạy cảm?

Log thường ghi sự kiện ứng dụng và trạng thái kết nối. Packet capture ghi lại packet tại một điểm trong đường truyền. Cả hai có thể chứa dữ liệu vượt xa mục đích chẩn đoán ban đầu.

Ví dụ dữ liệu có thể xuất hiện:

| Loại dữ liệu | Ví dụ | Rủi ro |
|---|---|---|
| Thông tin nhận dạng cá nhân (PII) | Tên, email, số điện thoại, địa chỉ IP gắn với người dùng | Theo dõi hoặc nhận diện cá nhân |
| Credential | Password, API key, bearer token, session cookie | Chiếm quyền tài khoản hoặc dịch vụ |
| Dữ liệu phiên | Session ID, request ID có thể tra ngược, refresh token | Liên kết hoạt động hoặc tiếp quản phiên |
| Nội dung nghiệp vụ | Tin nhắn, file, dữ liệu thanh toán, thông tin khách hàng | Lộ bí mật hoặc dữ liệu được bảo vệ |
| Metadata mạng | IP, port, DNS name, thời điểm, kích thước và tần suất | Tiết lộ topology, quan hệ và hành vi sử dụng |
| Bí mật mật mã | Private key, TLS key log, pre-shared key | Giải mã hoặc giả mạo kết nối |
| Dữ liệu hạ tầng | Hostname nội bộ, tên cluster, subnet, phiên bản dịch vụ | Hỗ trợ lập bản đồ hệ thống và nhắm mục tiêu |

Không phải mọi trường đều nhạy cảm như nhau trong mọi môi trường. Địa chỉ IP public của dịch vụ thử nghiệm có thể ít nhạy cảm hơn IP nội bộ gắn với danh tính nhân viên; DNS query có thể tiết lộ tên ứng dụng hoặc hành vi. Hãy phân loại theo dữ liệu thực tế và chính sách tổ chức.

### Log có thể chứa payload gián tiếp

Ngay cả khi không log body request, một dòng như sau vẫn có thể chứa secret:

```text
GET /reset-password?token=eyJ... HTTP/1.1
Authorization: Bearer eyJ...
Cookie: session=abc123...
```

URL query string, header, exception message, SQL parameter, command line và tên file đều có thể chứa dữ liệu nhạy cảm. Log toàn bộ object request hoặc exception không chọn lọc là một nguồn rò rỉ phổ biến.

## 2. Phân loại dữ liệu trước khi thu thập

Trước khi bật debug logging hoặc bắt gói, xác định dữ liệu nào cần cho câu hỏi kỹ thuật.

Một cách phân loại thực dụng:

| Mức | Mô tả | Cách xử lý gợi ý |
|---|---|---|
| Công khai | Có thể chia sẻ rộng mà không gây hại đáng kể | Có thể ghi log theo quy trình thông thường |
| Nội bộ | Thông tin vận hành không dành cho công chúng | Chỉ người có nhu cầu công việc được truy cập |
| Nhạy cảm | PII, topology, request metadata hoặc dữ liệu khách hàng | Thu thập tối thiểu, hạn chế truy cập, retention ngắn và chia sẻ có kiểm soát |
| Bí mật/credential | Password, token, private key, TLS secrets | Không ghi log; nếu bắt buộc thu thập để điều tra thì cần quy trình đặc biệt, mã hóa và hủy an toàn |

Đây là ví dụ phân loại, không thay thế chuẩn phân loại dữ liệu của tổ chức hoặc nghĩa vụ pháp lý áp dụng.

### Hỏi ba câu trước khi bật capture

1. Cần xác định điều gì: mất packet, retransmission, handshake, DNS, MTU, latency hay lỗi ứng dụng?
2. Những trường nào đủ trả lời câu hỏi đó: timestamp, tuple, flags, sequence/ACK, length, interface hay cần payload?
3. Ai cần xem file, lưu ở đâu và khi nào xóa?

Nếu mục tiêu chỉ là xác định TCP retransmission hoặc UDP packet rate, thường không cần thu toàn bộ payload. Nếu cần xem giao thức ứng dụng, hãy giới hạn host, port, thời gian và request test được phép.

## 3. Nguyên tắc data minimization

Data minimization nghĩa là chỉ thu thập và giữ dữ liệu cần thiết cho mục tiêu cụ thể.

Thực hành tốt:

- Ghi event, timestamp, protocol, endpoint đã giảm thiểu và kết quả xử lý thay vì toàn bộ request/response.
- Chỉ bật debug hoặc packet capture trong khoảng thời gian xác định.
- Giới hạn theo interface, host, port, protocol hoặc một flow cụ thể.
- Dùng dữ liệu thử nghiệm tổng hợp khi tái hiện được lỗi.
- Tắt capture và debug logging ngay sau khi đủ bằng chứng.
- Không thu TLS key log hoặc secret nếu không cần thiết và chưa có phê duyệt phù hợp.
- Đặt quota dung lượng, file rotation và retention ngay khi bắt đầu thu thập.
- Tách log vận hành thông thường khỏi bộ capture điều tra có quyền truy cập chặt hơn.

Không nên bật `debug` toàn hệ thống trong thời gian dài chỉ để chờ một lỗi hiếm. Hãy xác định dịch vụ, endpoint, cửa sổ thời gian và điều kiện kích hoạt phù hợp.

## 4. Structured logging theo allowlist

Structured logging lưu các trường có tên và kiểu dữ liệu rõ ràng, ví dụ JSON. Thay vì serialize toàn bộ request object, hãy chọn trước những trường an toàn cần cho chẩn đoán.

Một event mạng hữu ích có thể ghi:

```json
{
  "event": "udp_request_received",
  "timestamp": "2026-12-11T10:15:30Z",
  "request_id": "req-7f2a",
  "protocol": "udp",
  "peer_ip_prefix": "192.0.2.0/24",
  "peer_port": 53012,
  "payload_bytes": 128,
  "result": "accepted",
  "duration_ms": 3.4
}
```

Địa chỉ và ID trong ví dụ là dữ liệu minh họa. Trong môi trường thật, request ID cần được tạo ngẫu nhiên hoặc không chứa thông tin định danh; IP prefix vẫn có thể là dữ liệu cá nhân tùy ngữ cảnh.

### Allowlist tốt hơn denylist

Allowlist chỉ ghi các trường được duyệt. Denylist ghi mọi thứ rồi cố xóa các trường đã biết là nhạy cảm. Denylist dễ bỏ sót tên trường mới, nested object, custom header hoặc dữ liệu được nhúng trong chuỗi.

Ví dụ allowlist:

- Event name.
- Timestamp theo UTC.
- Protocol và hướng truyền.
- Kết quả xử lý hoặc mã lỗi đã chuẩn hóa.
- Payload length, queue depth, latency.
- Request ID ngẫu nhiên hoặc mã tương quan được kiểm soát.
- IP đã rút gọn hoặc pseudonymized nếu thực sự cần liên kết flow.

Tránh ghi:

- Raw payload hoặc toàn bộ request/response.
- `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`.
- Password, API key, access token, refresh token, private key.
- URL query string chưa lọc.
- Nội dung chat, file hoặc dữ liệu thanh toán.
- Exception có thể nhúng toàn bộ request hoặc secret.

## 5. Masking, redaction, pseudonymization và anonymization

Các kỹ thuật giảm thiểu dữ liệu không giống nhau:

| Kỹ thuật | Ý nghĩa | Ví dụ | Giới hạn |
|---|---|---|---|
| Masking | Che một phần giá trị để người xem không thấy toàn bộ | `alice@example.com` thành `a***@example.com` | Phần còn lại vẫn có thể nhận diện người dùng |
| Redaction | Loại bỏ hoặc thay hoàn toàn giá trị nhạy cảm | Token thành `[REDACTED]` | Có thể mất dữ liệu cần cho debug nếu xóa quá nhiều |
| Pseudonymization | Thay định danh bằng mã khác, có thể liên kết nhất quán | HMAC của user ID với secret key | Vẫn có thể là dữ liệu cá nhân; người giữ key hoặc bảng ánh xạ có thể liên kết lại |
| Anonymization | Biến đổi để không thể nhận diện cá nhân hợp lý trong bối cảnh sử dụng | Tổng hợp số lượng theo nhóm đủ lớn | Khó bảo đảm tuyệt đối; dữ liệu phụ có thể tái nhận diện |

Không gọi dữ liệu đã mask hoặc hash là anonymous theo mặc định. Hash IP/email không có secret có thể bị dò ngược bằng từ điển vì không gian giá trị nhỏ. Nếu cần liên kết nhiều event mà không ghi ID gốc, HMAC với khóa quản lý riêng thường an toàn hơn hash thuần, nhưng dữ liệu vẫn cần được bảo vệ.

## 6. Redact header và URL đúng cách

Các header thường chứa credential hoặc định danh:

- `Authorization` và `Proxy-Authorization`.
- `Cookie` và `Set-Cookie`.
- Header API key do ứng dụng tự định nghĩa như `X-Api-Key`.
- Header chứa session, reset token hoặc signed URL.

Đừng chỉ che header `Authorization`; secret có thể nằm trong cookie, query parameter, path hoặc custom header. Danh sách nhạy cảm phải được cập nhật theo giao thức và ứng dụng thực tế.

Ví dụ Python dùng allowlist cho header:

```python
SAFE_HEADERS = {
    "content-type",
    "content-length",
    "accept",
    "user-agent",
}


def safe_header_summary(headers: dict[str, str]) -> dict[str, str]:
    """Return only explicitly approved, low-risk header fields."""
    result = {}
    for name, value in headers.items():
        normalized = name.lower()
        if normalized in SAFE_HEADERS:
            # Bound output size; values still need policy review.
            result[normalized] = value[:128]
    return result
```

Allowlist ví dụ này vẫn cần đánh giá `user-agent` và các giá trị khác theo chính sách. Trong một số môi trường, user-agent có thể chứa thông tin thiết bị hoặc định danh tùy chỉnh. Không ghi raw URL; nếu cần route, log route template như `/users/{id}` thay vì path cụ thể và bỏ query string.

### Vì sao regex không đủ để làm sạch mọi log?

Regex có thể giúp phát hiện một số mẫu token hoặc email, nhưng secret có thể được mã hóa, lồng trong JSON, viết theo định dạng khác hoặc xuất hiện trong exception. Dùng parser theo định dạng dữ liệu, allowlist trường và kiểm thử với bộ mẫu chứa secret giả. Redaction nên xảy ra trước khi event được gửi đến sink, không chỉ ở dashboard hiển thị.

## 7. IP address và định danh flow

Địa chỉ IP có thể là dữ liệu nhạy cảm. Để phân tích mạng, đôi khi cần biết nhiều packet thuộc cùng một endpoint, nhưng không cần giữ IP đầy đủ.

Các lựa chọn:

- Rút gọn IPv4 thành prefix `/24` hoặc IPv6 thành prefix `/48` nếu độ chính xác đó đủ cho mục tiêu.
- Dùng pseudonym ổn định trong phạm vi incident bằng HMAC có key riêng.
- Thay IP bằng nhãn như `client-A`, `server-B` trong bản chia sẻ.
- Giữ bản ánh xạ gốc riêng, có quyền truy cập hạn chế, nếu việc đối chiếu là cần thiết.

Rút gọn prefix làm mất thông tin định tuyến chi tiết; pseudonymization cho phép liên kết event nhưng cần bảo vệ key. Không dùng cùng một secret HMAC cho mọi môi trường hoặc thời gian vô hạn nếu không cần liên kết dài hạn.

Ví dụ Python rút gọn địa chỉ:

```python
import ipaddress


def redact_ip(address: str) -> str:
    ip = ipaddress.ip_address(address)
    prefix = 24 if ip.version == 4 else 48
    network = ipaddress.ip_network(f"{ip}/{prefix}", strict=False)
    return str(network)


print(redact_ip("192.0.2.45"))       # 192.0.2.0/24
print(redact_ip("2001:db8:1::25"))   # 2001:db8:1::/48
```

Các dải trong ví dụ được dành cho tài liệu. Prefix vẫn tiết lộ vùng mạng; chỉ dùng nếu mức tiết lộ đó được chấp nhận.

## 8. Không ghi raw payload trong log mặc định

Raw payload là nguồn rò rỉ lớn nhất. Nó có thể chứa:

- HTTP body, form data hoặc JSON có PII.
- Password hoặc token nếu ứng dụng truyền sai cách.
- Nội dung chat, file upload hoặc dữ liệu giao dịch.
- Dữ liệu nhị phân có thể giải mã thành thông tin người dùng.
- Nội dung giao thức tùy chỉnh mà người vận hành không nhận ra là bí mật.

Thay vì log payload, ghi metadata:

```python
import logging

logger = logging.getLogger("network.service")


def log_datagram(peer, payload: bytes, request_id: str) -> None:
    logger.info(
        "udp_datagram_received",
        extra={
            "peer_ip_prefix": redact_ip(peer[0]),
            "peer_port": peer[1],
            "payload_bytes": len(payload),
            "request_id": request_id,
        },
    )
```

Đoạn code giả định đã định nghĩa `redact_ip()` ở phần trước và logger được cấu hình formatter structured phù hợp. `request_id` phải là ID ngẫu nhiên, không chứa email, account number hoặc token. Nếu port nguồn không cần cho mục tiêu điều tra, hãy bỏ trường đó.

Nếu cần kiểm tra nội dung, tạo dữ liệu thử nghiệm tổng hợp hoặc capture một request test đã kiểm soát. Không bật log payload trên traffic người dùng thật nếu chưa có cơ sở, phê duyệt và biện pháp bảo vệ phù hợp.

## 9. TLS không làm mọi metadata biến mất

TLS mã hóa dữ liệu ứng dụng sau khi handshake thiết lập khóa, nhưng packet capture vẫn có thể để lộ một số metadata mạng và giao thức.

Thông thường capture có thể thấy:

- Source/destination IP và port.
- Protocol TCP hoặc UDP, kích thước packet và timing.
- TCP flags, sequence/ACK và retransmission.
- Một phần thông tin handshake TLS tùy phiên bản, cấu hình và khả năng giải mã.
- DNS query nếu DNS không được mã hóa trên đường quan sát.
- Một số metadata bắt tay hoặc Connection ID của QUIC.

SNI trong TLS ClientHello thường có thể quan sát trong nhiều kết nối TLS thông thường, nhưng Encrypted ClientHello (ECH) có thể bảo vệ tên server bên trong ClientHello. Không nên khẳng định luôn thấy hoặc luôn không thấy SNI; phải xem TLS version, ECH, capture point và công cụ giải mã.

Với TLS 1.3, phần lớn dữ liệu sau handshake được mã hóa. Tuy nhiên, kích thước, thời điểm và pattern traffic vẫn có thể tiết lộ hành vi. DNS-over-HTTPS hoặc DNS-over-TLS có thể mã hóa truy vấn DNS trên đường truyền, nhưng endpoint resolver vẫn xử lý tên truy vấn.

### Capture tại endpoint có thể thấy plaintext

Nếu bắt gói trước khi ứng dụng mã hóa hoặc sau khi TLS stack giải mã, capture/trace ở endpoint có thể chứa dữ liệu plaintext. Application debug log cũng có thể ghi plaintext sau giải mã. Vì vậy, “traffic dùng HTTPS” không phải lý do để chia sẻ PCAP tự do.

## 10. QUIC và UDP capture cũng có dữ liệu nhạy cảm

QUIC chạy trên UDP và mã hóa phần lớn nội dung transport/application sau handshake. Tuy nhiên, capture vẫn có thể lộ:

- IP nguồn/đích, UDP port, packet size và timing.
- Một số trường header QUIC và Connection ID theo định dạng packet.
- Thông tin handshake ban đầu hoặc metadata có thể suy ra từ packet.
- DNS/metadata trước khi thiết lập kết nối nếu các giao thức khám phá tên không được bảo vệ.

QUIC Initial packet có thể được phân tích theo quy tắc giao thức; việc này không có nghĩa toàn bộ nội dung ứng dụng đã lộ. Các packet bảo vệ bằng khóa phiên không thể đọc payload nếu không có khóa phù hợp.

Nếu sử dụng TLS key log để giải mã QUIC/TLS trong Wireshark, file key log trở thành tài liệu bí mật. Người có cả capture và key log phù hợp có thể giải mã dữ liệu phiên tương ứng. Không đính kèm key log cùng PCAP trong ticket hoặc kênh chat thông thường.

## 11. TLS key log và secret giải mã

Một số TLS library/browser hỗ trợ xuất key log phục vụ debug. File này có thể chứa traffic secrets cho các phiên được ghi lại. Kết hợp với PCAP tương ứng, nó có thể cho phép giải mã payload mà nếu không có key thì không đọc được.

Quy tắc:

- Chỉ bật key logging khi thực sự cần phân tích và có phê duyệt phù hợp.
- Giới hạn vào tiến trình, phiên test và cửa sổ thời gian cụ thể.
- Lưu key log với quyền truy cập nghiêm ngặt như credential.
- Không đưa key log vào repository, artifact build, ticket công khai hoặc log hệ thống chung.
- Không gửi key log qua cùng kênh chia sẻ PCAP nếu người nhận không cần giải mã.
- Xóa hoặc hủy theo retention/incident policy sau khi hoàn tất.
- Nếu key log bị lộ, đánh giá các capture tương ứng như dữ liệu đã có nguy cơ bị giải mã.

Private key máy chủ, PSK, session ticket key và key log có vai trò khác nhau; tất cả đều cần được bảo vệ. Không giả định có private key máy chủ là luôn giải mã được TLS 1.3 hoặc mọi phiên TLS hiện đại.

## 12. Thu thập packet capture có phạm vi

Trước khi chạy capture, xác định:

- Interface cần bắt.
- Host/port/protocol liên quan.
- Khoảng thời gian và điều kiện dừng.
- Có cần payload hay chỉ cần header/metadata.
- Dung lượng tối đa và vị trí lưu.
- Người được phép truy cập và thời điểm xóa.

Ví dụ Linux dùng `tcpdump` để giới hạn host và port trong lab:

```bash
sudo install -d -m 0700 /var/tmp/pcap-private
sudo tcpdump -i eth0 -nn -s 96 -c 500 \
  -w /var/tmp/pcap-private/incident.pcap \
  'host 192.0.2.20 and (tcp port 443 or udp port 443)'
```

Thay `eth0`, địa chỉ và port bằng thông tin đã được phê duyệt. `-c 500` dừng sau 500 packet; `-s 96` giới hạn số byte giữ lại cho mỗi packet; `-nn` không phân giải tên/cổng; filter BPF giới hạn flow.

**Lưu ý quan trọng:** snap length 96 byte không bảo đảm loại bỏ toàn bộ payload. Header IPv6, VLAN tag hoặc TCP options có thể làm độ dài header thay đổi; một phần payload vẫn có thể được giữ. Snap length chỉ giảm dữ liệu thu được, không phải cơ chế redaction. Nếu không được phép thu payload, ưu tiên telemetry/flow metadata hoặc một cơ chế capture chỉ xuất trường đã chọn.

### Capture có rotation và giới hạn dung lượng

Với sự cố kéo dài, có thể dùng ring buffer để giới hạn số file và kích thước:

```bash
sudo tcpdump -i eth0 -nn -s 96 -C 10 -W 4 \
  -w /var/tmp/pcap-private/incident.pcap \
  'host 192.0.2.20 and tcp port 443'
```

Trong ví dụ, `-C 10` xoay file khi đạt khoảng 10 MB và `-W 4` giới hạn số file ring. Cú pháp và cách đặt tên file có thể khác theo phiên bản tcpdump; xác nhận output thực tế trước khi chạy trong incident. Rotation giới hạn dung lượng nhưng không tự làm sạch dữ liệu nhạy cảm.

## 13. Capture filter và display filter khác nhau

Capture filter áp dụng khi thu gói, thường dùng cú pháp BPF/libpcap. Display filter áp dụng khi xem file trong Wireshark. Hai cú pháp không giống nhau.

| Mục tiêu | Capture filter (BPF) | Wireshark display filter |
|---|---|---|
| TCP port 443 | `tcp port 443` | `tcp.port == 443` |
| UDP port 50000 | `udp port 50000` | `udp.port == 50000` |
| Host cụ thể | `host 192.0.2.20` | `ip.addr == 192.0.2.20` |
| TCP SYN | `tcp[tcpflags] & tcp-syn != 0` | `tcp.flags.syn == 1` |
| Một subnet | `net 192.0.2.0/24` | `ip.addr == 192.0.2.0/24` tùy biểu thức/phiên bản hỗ trợ |

Capture filter giúp giảm lượng packet ghi vào file ngay từ đầu. Display filter chỉ ẩn packet khi xem; dữ liệu bị ẩn vẫn nằm trong PCAP và có thể được mở lại. Không xem filter trên màn hình là redaction.

## 14. Chọn capture metadata thay vì full payload

Nếu câu hỏi là “kết nối có retransmission không?”, thường cần sequence number, ACK, flags, timestamp và tuple, không cần body HTTP.

Nếu câu hỏi là “UDP receiver có nhận đủ datagram không?”, có thể cần timestamp, source/destination, UDP length và sequence number ở payload test. Với production traffic, nên dùng application metric hoặc packet metadata đã giảm thiểu thay vì lưu payload.

Một số lựa chọn ít dữ liệu hơn:

- Flow telemetry: 5-tuple, packet/byte count, start/end time và TCP flags.
- Socket metrics: retransmission counter, RTT, receive/send queue, state.
- Application metrics: request ID giả danh, status, duration, bytes và error code.
- Header-only capture với snap length được xác minh trên đúng interface và giao thức.
- Synthetic traffic trong lab để tái hiện lỗi với payload không nhạy cảm.

Ngay cả flow metadata cũng có thể nhạy cảm vì tiết lộ ai liên lạc với ai, vào thời điểm nào và với tần suất bao nhiêu. Vẫn cần quyền truy cập và retention phù hợp.

## 15. Tạo bản tóm tắt PCAP chỉ gồm trường cần thiết

Thay vì gửi file PCAP gốc, có thể xuất một bảng chứa trường cần cho câu hỏi. Ví dụ dùng `tshark`:

```bash
tshark -r incident.pcap \
  -Y 'tcp.port == 443' \
  -T fields \
  -e frame.time_epoch \
  -e ip.src \
  -e tcp.srcport \
  -e ip.dst \
  -e tcp.dstport \
  -e tcp.flags \
  -e tcp.seq \
  -e tcp.ack \
  -e tcp.len \
  > packet-summary.tsv
```

Ví dụ xuất metadata TCP; với IPv6 cần thêm trường `ipv6.src` và `ipv6.dst`. Bảng vẫn có địa chỉ IP và timing, nên cần đánh giá trước khi chia sẻ. Có thể pseudonymize endpoint thành `client-A`/`server-B` trong bản báo cáo nếu người nhận không cần IP gốc.

Không thêm `-e data` hoặc trường payload nếu không có nhu cầu rõ ràng. `tshark -T fields` chỉ xuất những trường được chọn; nó không sửa hoặc làm sạch file PCAP gốc.

## 16. Bảo vệ file log và PCAP khi lưu trữ

Log và PCAP cần được quản lý như dữ liệu có thể chứa bí mật.

### Quyền truy cập

- Chỉ cấp quyền cho người tham gia điều tra hoặc vận hành có nhu cầu.
- Dùng nhóm/quyền file riêng; tránh thư mục tạm world-readable.
- Không lưu PCAP trong web root, thư mục public hoặc artifact công khai.
- Dùng xác thực mạnh và audit khi tải/xem dữ liệu từ hệ thống log tập trung.
- Tách quyền đọc log thường khỏi quyền đọc full packet capture và key log.

### Mã hóa và truyền tải

- Mã hóa ổ đĩa hoặc object storage theo chuẩn tổ chức.
- Truyền file qua kênh được xác thực và mã hóa.
- Quản lý khóa tách biệt với file được bảo vệ.
- Không gửi secret hoặc PCAP nhạy cảm qua chat/ticket không được phê duyệt.
- Nếu cần chia sẻ, dùng kho lưu trữ có quyền theo người nhận và link hết hạn.

### Retention và xóa

- Đặt thời hạn lưu trước khi bắt đầu capture.
- Xóa file tạm, bản sao, export và key log sau khi hết mục đích.
- Kiểm tra backup, snapshot và hệ thống log tập trung có giữ bản sao hay không.
- Tuân theo legal hold hoặc quy trình điều tra nếu có yêu cầu bảo toàn chứng cứ.
- Không tự xóa chứng cứ đang thuộc quy trình incident/legal hold; làm theo người phụ trách.

## 17. Chia sẻ capture an toàn

Trước khi gửi PCAP cho đồng nghiệp, nhà cung cấp hoặc bên hỗ trợ, hãy tạo một bản làm việc đã được giảm thiểu dữ liệu.

Checklist:

1. Xác định người nhận có thực sự cần file PCAP hay chỉ cần packet summary.
2. Xóa hoặc thay payload không liên quan; không chỉ ẩn bằng display filter.
3. Kiểm tra DNS query, hostname, IP nội bộ, cookie, token và dữ liệu ứng dụng.
4. Kiểm tra file đính kèm, comment, custom field và metadata trong PCAPNG.
5. Loại bỏ TLS key log, private key và file cấu hình bí mật khỏi gói chia sẻ.
6. Pseudonymize địa chỉ/ID nếu người nhận không cần giá trị gốc.
7. Ghi lại nguồn capture, thời gian, interface, filter và các biến đổi đã thực hiện.
8. Chia sẻ qua kho được kiểm soát, giới hạn người nhận và thời hạn truy cập.
9. Giữ bản gốc ở nơi bảo vệ riêng nếu cần cho điều tra; không ghi đè bản gốc bằng bản đã sửa.

Một PCAP đã lọc theo host/port vẫn có thể chứa payload nhạy cảm của host đó. Một PCAP đã truncate vẫn có thể giữ một phần đầu payload. Chỉ gọi file là “đã làm sạch” sau khi kiểm tra nội dung thực tế bằng công cụ phù hợp.

## 18. Bảo toàn tính toàn vẹn của bằng chứng

Trong điều tra sự cố, có thể cần giữ file gốc để bảo đảm khả năng kiểm chứng. Khi đó:

- Ghi nhận ai thu thập, thời điểm, host/interface và lệnh/filter.
- Lưu bản gốc ở vị trí chỉ đọc hoặc quyền hạn chế.
- Tạo checksum mật mã (ví dụ SHA-256) để phát hiện thay đổi file.
- Tạo bản sao làm việc riêng cho phân tích và redaction.
- Ghi lại mọi biến đổi trên bản chia sẻ.
- Giữ chain of custody theo quy trình tổ chức nếu file là chứng cứ chính thức.

Checksum file chỉ giúp phát hiện thay đổi so với hash đã ghi; nó không mã hóa file, không chứng minh nguồn thu thập và không thay thế chữ ký hoặc quy trình chain of custody.

Ví dụ tính SHA-256 trên Linux:

```bash
sha256sum incident.pcap
```

Trên Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\incident.pcap
```

Không đưa hash hoặc metadata file lên kênh công khai nếu chúng có thể liên kết với một incident nhạy cảm.

## 19. Phát hiện và xử lý log/PCAP bị lộ secret

Nếu phát hiện token, password hoặc dữ liệu nhạy cảm trong log/capture:

1. Giới hạn quyền truy cập ngay và xác định nơi file đã được sao chép.
2. Ghi nhận loại dữ liệu, thời gian, phạm vi hệ thống và người có thể truy cập.
3. Không tiếp tục đính kèm file nguyên bản vào ticket/chat mới.
4. Báo người phụ trách bảo mật/incident theo quy trình tổ chức.
5. Nếu credential có thể bị sử dụng, đánh giá thu hồi/rotate token hoặc key theo mức ảnh hưởng.
6. Tạo bản redacted cho điều tra tiếp theo nếu có thể.
7. Xác định nguồn ghi dữ liệu: debug logger, middleware, reverse proxy, packet capture hoặc TLS key logging.
8. Sửa cấu hình/code để ngăn tái diễn và thêm test xác nhận secret không xuất hiện.
9. Áp dụng retention/legal hold để quyết định xóa hay bảo toàn bản gốc.
10. Kiểm tra log aggregation, SIEM, backup và artifact store vì file có thể đã được sao chép tự động.

Không xóa ngay mọi bản sao khi chưa xác định yêu cầu bảo toàn chứng cứ; cũng không giữ file lộ secret vô thời hạn. Cần phối hợp người phụ trách bảo mật và dữ liệu để cân bằng containment, evidence và retention.

## 20. Kiểm tra logger bằng dữ liệu giả

Một cách kiểm tra hữu ích là tạo test fixture có các chuỗi secret giả, chạy qua middleware/logger và xác nhận output không chứa giá trị gốc.

Ví dụ test đơn giản:

```python
def test_sensitive_headers_are_not_logged(caplog):
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer TEST_SECRET_123",
        "Cookie": "session=TEST_SESSION_456",
        "X-Api-Key": "TEST_API_KEY_789",
    }

    safe = safe_header_summary(headers)
    log_headers(safe)

    output = caplog.text
    assert "TEST_SECRET_123" not in output
    assert "TEST_SESSION_456" not in output
    assert "TEST_API_KEY_789" not in output
```

`log_headers()` ở đây là hàm logging của ứng dụng cần được triển khai; ví dụ mô tả kiểm thử đầu ra chứ không phải thư viện có sẵn. Test nên kiểm tra cả nested JSON, exception, URL query, custom headers và payload, không chỉ ba tên header mẫu.

### Kiểm tra ở pipeline log

Nếu log đi qua agent hoặc collector, xác nhận redaction xảy ra trước khi dữ liệu được chuyển đến sink cuối. Nếu raw event đã được ghi vào file cục bộ hoặc buffer trước khi redact, secret vẫn có thể tồn tại ở nơi khác.

## 21. Những nhầm lẫn thường gặp

- **“HTTPS nghĩa là PCAP không nhạy cảm.”** Không. IP, port, timing, kích thước, DNS và một số handshake metadata vẫn có thể lộ; capture endpoint có thể chứa plaintext.
- **“Ẩn packet bằng display filter là đã xóa dữ liệu.”** Không. Filter chỉ thay đổi cách xem; dữ liệu vẫn nằm trong file.
- **“Snap length nhỏ bảo đảm không có payload.”** Không. Header thay đổi theo IPv4/IPv6, VLAN và TCP options; một phần payload có thể vẫn được giữ.
- **“Hash email hoặc IP là anonymization.”** Không. Không gian giá trị có thể bị dò; pseudonymization vẫn cần bảo vệ.
- **“Chỉ Authorization header mới chứa token.”** Không. Cookie, URL, custom header, body và exception cũng có thể chứa secret.
- **“PCAP chỉ ghi packet lỗi.”** Không. Capture thường ghi mọi packet khớp filter trong thời gian thu thập, kể cả dữ liệu hợp lệ của người dùng khác.
- **“TLS key log là log thông thường.”** Không. Nó có thể giúp giải mã phiên khi kết hợp với capture và phải được bảo vệ như secret.
- **“Tạo SHA-256 làm PCAP an toàn.”** Không. Hash chỉ hỗ trợ kiểm tra integrity, không mã hóa hoặc xóa nội dung.
- **“Redact trên dashboard là đủ.”** Không. Raw log có thể đã được lưu ở agent, collector, queue, backup hoặc archive trước đó.
- **“IP address luôn là dữ liệu công khai.”** Không. IP có thể liên kết với người dùng, thiết bị hoặc hoạt động và cần xử lý theo ngữ cảnh.
- **“Có thể chia sẻ PCAP sau khi bỏ vài packet.”** Không. Các packet còn lại vẫn có thể chứa credential, PII hoặc topology.
- **“Xóa file khỏi thư mục là xóa mọi bản sao.”** Không. Backup, snapshot, log collector và bản tải xuống có thể còn tồn tại.

## 22. Bài thực hành

1. **Phân loại log:** lấy một log mẫu đã được phép sử dụng. Đánh dấu PII, credential, session identifier, topology và metadata cần cho chẩn đoán.
2. **Thiết kế allowlist:** viết schema log cho một TCP request và một UDP datagram. Chỉ giữ event, timestamp, protocol, payload length, latency, outcome và request ID giả danh.
3. **Kiểm tra redaction:** tạo request giả có Authorization, Cookie, API key và token trong query string. Xác nhận logger không ghi các giá trị gốc.
4. **So sánh capture filter/display filter:** bắt một flow lab bằng BPF, sau đó mở PCAP và dùng display filter. Chứng minh filter hiển thị không xóa packet khỏi file.
5. **Thử snap length:** bắt traffic thử nghiệm với nhiều snap length khác nhau. Xem header và payload nào còn lại; ghi rõ vì sao snap length không phải bảo đảm redaction.
6. **Xuất metadata:** dùng `tshark -T fields` tạo TSV chỉ gồm timestamp, tuple, flags, sequence/ACK và length. Kiểm tra file xuất có còn IP hoặc hostname nhạy cảm không.
7. **Bảo vệ file:** tạo thư mục capture quyền hạn chế trong lab, tính SHA-256, tạo bản sao làm việc và ghi lại mọi bước biến đổi.
8. **Kiểm tra TLS metadata:** capture một kết nối TLS test và xác định trường nào nhìn thấy mà không có key log. Không thu key log của traffic người dùng thật.
9. **Mô phỏng sự cố lộ token:** dùng token giả trong log test, tìm tất cả sink mà event được gửi đến và lập quy trình rotate/xóa theo chính sách lab.

Chỉ dùng dữ liệu tổng hợp hoặc traffic trong môi trường bạn được phép kiểm tra. Không thu thập credential, nội dung người dùng hoặc TLS key log thật để làm bài thực hành.

## 23. Kiểm tra mức độ nắm vững

Trước khi kết thúc chủ đề bảo vệ log và packet capture, hãy tự trả lời:

- [ ] Log và PCAP có thể chứa những loại dữ liệu nhạy cảm nào?
- [ ] Data minimization giúp giảm rủi ro ra sao?
- [ ] Vì sao structured logging theo allowlist an toàn hơn serialize toàn bộ request?
- [ ] Masking, redaction, pseudonymization và anonymization khác nhau như thế nào?
- [ ] Vì sao hash IP/email không có secret có thể bị dò ngược?
- [ ] Header, URL và exception nào thường chứa credential?
- [ ] Vì sao TLS không làm toàn bộ metadata biến mất?
- [ ] TLS key log có thể tiết lộ điều gì khi đi cùng PCAP?
- [ ] Capture filter khác display filter ra sao?
- [ ] Vì sao snap length không phải cơ chế bảo đảm loại bỏ payload?
- [ ] Khi nào nên dùng flow metadata thay vì full packet capture?
- [ ] Cần bảo vệ file PCAP ở storage, access, sharing và retention như thế nào?
- [ ] SHA-256 hỗ trợ integrity nhưng không cung cấp tính chất bảo mật nào?
- [ ] Xử lý ra sao khi phát hiện token thật trong log hoặc capture?

Bạn đã nắm vững chủ đề khi có thể thu thập đủ bằng chứng để chẩn đoán TCP/UDP, đồng thời chứng minh log/capture chỉ chứa dữ liệu cần thiết, có quyền truy cập và thời hạn lưu rõ ràng, và có thể tạo bản chia sẻ đã giảm thiểu thông tin.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| PII | Thông tin có thể nhận diện hoặc liên kết với một cá nhân |
| Credential | Thông tin dùng để xác thực như password, token hoặc API key |
| Secret | Dữ liệu bí mật cần bảo vệ, gồm key, token và TLS traffic secret |
| Data minimization | Chỉ thu thập/giữ dữ liệu cần cho mục tiêu xác định |
| Structured logging | Log theo schema có trường và kiểu dữ liệu rõ ràng |
| Allowlist | Danh sách trường được phép ghi hoặc chia sẻ |
| Masking | Che một phần giá trị |
| Redaction | Loại bỏ hoặc thay giá trị nhạy cảm |
| Pseudonymization | Thay định danh bằng mã khác nhưng vẫn có thể liên kết lại trong điều kiện nhất định |
| Anonymization | Biến đổi để giảm khả năng nhận diện cá nhân một cách hợp lý |
| PCAP/PCAPNG | Định dạng file lưu packet capture |
| Capture filter | Bộ lọc BPF/libpcap áp dụng khi thu packet |
| Display filter | Bộ lọc Wireshark chỉ thay đổi packet đang hiển thị |
| Snap length | Số byte tối đa được giữ lại cho mỗi packet trong capture |
| TLS key log | File chứa traffic secrets có thể hỗ trợ giải mã phiên tương ứng |
| Retention | Thời gian dữ liệu được phép lưu giữ |
| Chain of custody | Quy trình ghi nhận và bảo toàn nguồn gốc/việc xử lý chứng cứ |
| Flow telemetry | Metadata về flow như tuple, thời gian, packet/byte count và trạng thái |
