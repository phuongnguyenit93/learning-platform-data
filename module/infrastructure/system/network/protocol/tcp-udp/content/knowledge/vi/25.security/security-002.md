# TCP và UDP thuần không mã hóa nội dung

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta tìm hiểu TCP truyền luồng byte có kết nối và UDP chuyển các datagram độc lập, cùng những đánh đổi về thứ tự, độ tin cậy và độ trễ. Một điểm bảo mật quan trọng cần nhớ là **TCP và UDP thuần không tự mã hóa dữ liệu ứng dụng**. TCP có handshake, sequence number, ACK, retransmission và điều khiển luồng/tắc nghẽn; UDP có header gọn nhẹ và giữ ranh giới datagram. Những chức năng này phục vụ truyền tải dữ liệu, không cung cấp bí mật, xác thực mật mã hay bảo vệ chống sửa đổi có chủ đích.

Nếu ứng dụng gửi mật khẩu, token, dữ liệu cá nhân hoặc lệnh điều khiển qua TCP/UDP thuần, người có khả năng quan sát đường truyền có thể đọc nội dung. Kẻ tấn công ở vị trí trung gian cũng có thể tìm cách sửa, giả mạo hoặc chuyển tiếp lưu lượng. Muốn bảo vệ kênh truyền, ứng dụng cần dùng giao thức bảo mật phù hợp như **TLS trên TCP**, **DTLS trên UDP**, **QUIC trên UDP** hoặc VPN/IPsec ở tầng mạng. Bài học này phân biệt các cơ chế đó và hướng dẫn nhận diện lưu lượng không mã hóa khi chẩn đoán.

## 1. TCP và UDP chỉ cung cấp dịch vụ vận chuyển

TCP và UDP nằm ở tầng vận chuyển. Chúng giúp đưa dữ liệu giữa các socket bằng địa chỉ IP và cổng, nhưng không mặc định cung cấp mã hóa nội dung.

| Thuộc tính bảo mật | TCP thuần | UDP thuần |
|---|---|---|
| Mã hóa payload | Không | Không |
| Xác thực máy chủ bằng chứng thư | Không | Không |
| Xác thực người dùng | Không | Không |
| Bảo vệ mật mã chống sửa đổi | Không | Không |
| Chống phát lại ở tầng bảo mật | Không | Không |
| Kiểm tra lỗi truyền ngẫu nhiên | TCP checksum | UDP checksum theo quy tắc IPv4/IPv6 |
| Đặc tính vận chuyển | Luồng byte tin cậy, đúng thứ tự | Datagram độc lập, không bảo đảm giao hàng/thứ tự |

TCP handshake chỉ thiết lập trạng thái kết nối và đồng bộ số thứ tự ban đầu. Nó không chứng minh máy chủ là máy chủ hợp lệ theo danh tính mong đợi. Tương tự, việc nhận được datagram UDP từ một địa chỉ IP cụ thể không chứng minh người gửi là người dùng hoặc dịch vụ đáng tin cậy.

Một dịch vụ lắng nghe trên cổng `443` cũng không tự động có nghĩa payload đã được mã hóa. Cổng chỉ là số định danh endpoint; ứng dụng và giao thức thực tế mới quyết định có TLS, QUIC hay dữ liệu rõ hay không. Có thể chạy giao thức riêng trên bất kỳ cổng nào, nên cần quan sát handshake và nội dung giao thức thay vì chỉ nhìn số cổng.

## 2. Những gì có thể xảy ra khi gửi dữ liệu rõ

Giả sử một client gửi yêu cầu đăng nhập bằng TCP thuần:

```text
Client                                  Server
  |                                       |
  |------ TCP handshake ---------------->|
  |                                       |
  |------ username=alice ---------------->|
  |------ password=secret123 ------------>|
  |                                       |
```

TCP bảo đảm byte được giao theo thứ tự nếu kết nối hoàn tất, nhưng các byte `username` và `password` vẫn có thể xuất hiện nguyên dạng trong packet capture tại một điểm quan sát phù hợp. TCP ACK xác nhận byte ở tầng vận chuyển; nó không mã hóa hoặc che giấu nội dung.

Với UDP, một ứng dụng có thể gửi một datagram chứa token hoặc thông tin điều khiển. UDP không mã hóa datagram và cũng không có handshake vận chuyển để xác minh peer. Nếu payload là dữ liệu rõ, người có thể bắt gói có thể đọc được nội dung tương tự.

Các rủi ro phổ biến gồm:

- **Nghe lén (eavesdropping):** đọc thông tin đăng nhập, token, nội dung trao đổi hoặc dữ liệu nghiệp vụ.
- **Sửa đổi (tampering):** thay đổi trường trong yêu cầu hoặc phản hồi khi có vị trí can thiệp trên đường truyền.
- **Giả mạo (spoofing):** tạo gói mang địa chỉ nguồn giả hoặc giả làm endpoint mà ứng dụng chưa xác thực.
- **Man-in-the-middle (MITM):** đứng giữa hai đầu, chuyển tiếp và có thể đọc/sửa dữ liệu nếu không có xác thực và bảo vệ mật mã đúng cách.
- **Phát lại (replay):** ghi lại một thông điệp hợp lệ rồi gửi lại sau đó để kích hoạt hành động lần nữa, nếu ứng dụng không có cơ chế chống phát lại.
- **Lộ metadata:** ngay cả khi payload đã mã hóa, địa chỉ IP, cổng, thời điểm, kích thước gói và mẫu lưu lượng vẫn có thể bị quan sát ở các điểm trên đường đi.

Không phải mọi mạng đều cho phép một người bất kỳ nghe lén hoặc sửa gói. Tuy nhiên, không nên dựa vào giả định rằng LAN, Wi-Fi, mạng nội bộ hoặc đường truyền của nhà cung cấp luôn đáng tin cậy. Bảo vệ kênh nên được thiết kế ngay cả khi ứng dụng chạy trong mạng riêng.

## 3. Checksum không phải mã hóa hay xác thực

TCP và UDP có trường checksum để phát hiện một số lỗi ngẫu nhiên trong quá trình truyền. Checksum không phải hàm băm mật mã và không chứng minh dữ liệu đến từ đúng người gửi.

| Cơ chế | Mục đích | Không cung cấp |
|---|---|---|
| TCP checksum | Phát hiện lỗi bit ngẫu nhiên trên pseudo-header, TCP header và payload | Bí mật, xác thực nguồn bằng mật mã hoặc chống sửa đổi có chủ đích |
| UDP checksum | Phát hiện lỗi trên pseudo-header, UDP header và payload | Bí mật, xác thực nguồn bằng mật mã hoặc chống sửa đổi có chủ đích |
| TLS/DTLS AEAD | Mã hóa và xác thực dữ liệu/kênh theo khóa mật mã | Không tự xác thực danh tính người dùng ở tầng nghiệp vụ |

Kẻ tấn công có thể sửa payload rồi tính lại checksum thông thường. Vì vậy, một packet capture cho thấy checksum hợp lệ không chứng minh nội dung đáng tin cậy.

Với IPv4, UDP checksum có thể được bỏ qua theo quy tắc giao thức; với IPv6, UDP checksum bắt buộc trong cách sử dụng thông thường, ngoại trừ một số trường hợp tunnel được tiêu chuẩn hóa riêng. Dù checksum có mặt hay không, nó vẫn không thay thế bảo vệ mật mã.

## 4. TLS bảo vệ dữ liệu ứng dụng chạy trên TCP

**TLS (Transport Layer Security)** tạo một kênh bảo mật giữa hai đầu ứng dụng. Với cách dùng phổ biến là HTTPS, TLS chạy trên TCP: ứng dụng gửi dữ liệu vào TLS, TLS mã hóa và xác thực các bản ghi, sau đó chuyển chúng qua luồng TCP.

```text
Ứng dụng HTTP
     |
     v
TLS: xác thực peer, mã hóa, kiểm tra toàn vẹn
     |
     v
TCP: luồng byte, ACK, retransmission, flow/congestion control
     |
     v
IP và liên kết mạng
```

TLS cung cấp các thuộc tính chính:

- **Confidentiality (bí mật):** người quan sát đường truyền không đọc được nội dung ứng dụng nếu không có khóa phù hợp.
- **Integrity (toàn vẹn):** thay đổi bản ghi được phát hiện bằng cơ chế xác thực mật mã.
- **Authentication (xác thực):** client có thể xác minh danh tính máy chủ bằng chứng thư và chuỗi tin cậy; mutual TLS có thể xác thực cả client bằng chứng thư.
- **Key establishment:** hai bên thương lượng và thiết lập khóa phiên qua handshake TLS.

TLS không thay đổi TCP thành giao thức datagram. TCP vẫn cung cấp luồng byte tin cậy; TLS thêm lớp bảo mật ở phía trên. Do TCP là stream, TLS record cũng được truyền qua luồng và ứng dụng không nên giả định một lần `recv()` tương ứng một TLS record hoặc một thông điệp HTTP.

### 4.1. TLS handshake làm gì?

Trong TLS 1.3, handshake thường bao gồm việc client và server trao đổi thông số hỗ trợ, server trình chứng thư và chứng minh quyền sở hữu khóa riêng, hai bên thiết lập khóa phiên, rồi xác nhận handshake. Các thông điệp cụ thể có thể được bảo vệ sau khi khóa handshake được thiết lập.

Client cần xác minh ít nhất:

1. Chứng thư còn hiệu lực theo thời gian.
2. Tên máy chủ mà client yêu cầu khớp với Subject Alternative Name trong chứng thư.
3. Chuỗi chứng thư dẫn đến CA mà client tin cậy.
4. Các chính sách bổ sung của ứng dụng, chẳng hạn yêu cầu client certificate hoặc pinning nếu hệ thống có thiết kế phù hợp.

Nếu client bỏ qua xác minh chứng thư hoặc chấp nhận mọi chứng thư, TLS có thể mã hóa kết nối đến một endpoint giả mạo. Mã hóa mà không xác minh danh tính không đủ để chống MITM.

### 4.2. TLS không tự mã hóa mọi thứ trên mạng

TLS bảo vệ dữ liệu bên trong kênh TLS. Một số metadata vẫn có thể nhìn thấy, gồm địa chỉ IP, cổng, kích thước và thời điểm các gói. DNS lookup cũng có thể ở dạng rõ nếu ứng dụng không dùng DNS mã hóa. Thông tin tên máy chủ trong TLS handshake có thể được quan sát tùy phiên bản, cấu hình và việc sử dụng Encrypted Client Hello (ECH).

TLS cũng chỉ bảo vệ giữa hai điểm kết thúc TLS. Nếu TLS kết thúc tại reverse proxy hoặc load balancer, dữ liệu phía sau proxy có thể đi qua mạng nội bộ ở dạng rõ nếu không có mã hóa tiếp giữa các dịch vụ. Hãy xác định ranh giới TLS termination trong kiến trúc.

## 5. Ví dụ dùng TLS trong Python

### 5.1. TLS client xác minh chứng thư máy chủ

Python `ssl.create_default_context()` tạo cấu hình client với bộ CA tin cậy mặc định và xác minh chứng thư/tên máy chủ theo cách dùng thông thường. `server_hostname` cung cấp tên cần xác minh và thường được dùng cho SNI.

```python
import socket
import ssl

host = "example.com"
port = 443

context = ssl.create_default_context()

with socket.create_connection((host, port), timeout=5) as raw_sock:
    with context.wrap_socket(raw_sock, server_hostname=host) as tls_sock:
        print("TLS version:", tls_sock.version())
        print("Peer certificate:", tls_sock.getpeercert().get("subject"))

        request = (
            b"GET / HTTP/1.1\r\n"
            b"Host: example.com\r\n"
            b"Connection: close\r\n\r\n"
        )
        tls_sock.sendall(request)

        response = bytearray()
        while True:
            chunk = tls_sock.recv(4096)
            if not chunk:
                break
            response.extend(chunk)

        print(response[:200])
```

Ví dụ dùng kết nối TCP rồi bọc bằng TLS. Client xác minh chứng thư theo trust store của môi trường Python/hệ điều hành. Trong hệ thống thật, cần quản lý CA tin cậy, hostname, timeout, phiên bản TLS và lỗi xác minh; không tắt `check_hostname` hoặc `CERT_REQUIRED` chỉ để bỏ qua lỗi chứng thư.

### 5.2. TLS server

Server cần chứng thư và khóa riêng phù hợp với tên dịch vụ. Khóa riêng phải được bảo vệ quyền truy cập và không đưa vào repository công khai.

```python
import socket
import ssl

HOST = "0.0.0.0"
PORT = 8443

context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(
    certfile="server-fullchain.pem",
    keyfile="server-private-key.pem",
)

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(64)

    while True:
        raw_conn, peer = listener.accept()
        try:
            with context.wrap_socket(raw_conn, server_side=True) as tls_conn:
                data = tls_conn.recv(4096)
                if data:
                    tls_conn.sendall(b"TLS OK: " + data)
        except (ssl.SSLError, OSError) as exc:
            print("TLS connection failed:", peer, exc)
```

Đây là ví dụ tối giản về cách bọc socket TCP bằng TLS. Server production cần xử lý nhiều client đồng thời, framing, timeout handshake, giới hạn tài nguyên, log không lộ bí mật và quy trình cấp/đổi/thu hồi chứng thư. Nếu yêu cầu xác thực client, cần cấu hình `verify_mode`, CA client và chính sách danh tính phù hợp.

## 6. UDP thuần và cách bảo vệ datagram

UDP không có lớp mã hóa tích hợp. Nếu ứng dụng cần gửi datagram có bí mật, toàn vẹn và xác thực, có thể chọn giao thức bảo mật được thiết kế cho datagram hoặc bảo vệ lưu lượng ở tầng mạng.

### 6.1. DTLS

**DTLS (Datagram Transport Layer Security)** cung cấp bảo mật tương tự TLS nhưng được thiết kế để hoạt động trên datagram, thường là UDP. DTLS giữ mô hình datagram và xử lý các đặc điểm như mất gói, đổi thứ tự và retransmission trong handshake theo quy tắc của DTLS.

DTLS phù hợp khi ứng dụng cần giữ mô hình UDP nhưng muốn bảo vệ payload và xác thực peer. Ứng dụng vẫn phải xử lý giới hạn kích thước datagram, timeout, mất gói và logic nghiệp vụ. DTLS không biến UDP thành luồng byte có thứ tự như TCP.

### 6.2. QUIC

**QUIC** chạy trên UDP nhưng tích hợp TLS 1.3 cho bảo mật, đồng thời cung cấp các luồng dữ liệu tin cậy, kiểm soát tắc nghẽn và cơ chế truyền tải riêng. HTTP/3 sử dụng QUIC.

Không nên gọi QUIC là UDP thuần. Ứng dụng dùng QUIC nhận được các tính năng vận chuyển và bảo mật do QUIC triển khai; UDP bên dưới chủ yếu cung cấp khả năng gửi datagram IP qua socket.

### 6.3. IPsec hoặc VPN

IPsec bảo vệ lưu lượng ở tầng IP theo chính sách và chế độ triển khai. VPN như WireGuard tạo tunnel mã hóa giữa các peer hoặc gateway; lưu lượng TCP và UDP bên trong tunnel được bảo vệ trên đoạn đường giữa các điểm kết thúc tunnel.

VPN không tự bảo vệ dữ liệu sau khi rời tunnel. Nếu gói đi từ client đến VPN gateway rồi tiếp tục đến dịch vụ qua một mạng không tin cậy, cần xác định liệu đoạn sau gateway có cần TLS/DTLS hay tunnel tiếp hay không.

### Chọn lớp bảo vệ

| Nhu cầu | Lựa chọn thường xem xét |
|---|---|
| HTTP/API trên TCP | HTTPS dùng TLS |
| Giao thức datagram UDP cần bảo mật | DTLS |
| Web/API hiện đại cần stream trên UDP | HTTP/3 qua QUIC |
| Bảo vệ nhiều loại lưu lượng giữa hai mạng hoặc hai host | IPsec hoặc VPN như WireGuard |
| Xác thực dịch vụ giữa các microservice | TLS hoặc mutual TLS theo mô hình danh tính |

Hãy dùng giao thức và thư viện đã được triển khai, kiểm thử rộng rãi. Không tự thiết kế thuật toán mã hóa, cách trao đổi khóa hoặc cách tạo nonce cho giao thức riêng.

## 7. Xác thực, mã hóa và chống phát lại là các yêu cầu khác nhau

Ba khái niệm này thường bị gộp thành “bảo mật”, nhưng chúng giải quyết các vấn đề riêng:

| Yêu cầu | Câu hỏi | Cơ chế điển hình |
|---|---|---|
| Confidentiality | Người ngoài có đọc được nội dung không? | Mã hóa bằng khóa phiên. |
| Integrity | Nội dung có bị sửa mà không bị phát hiện không? | AEAD hoặc MAC mật mã. |
| Authentication | Peer có đúng danh tính mong đợi không? | Chứng thư, chữ ký, PSK hoặc thông tin xác thực phù hợp. |
| Anti-replay | Thông điệp cũ có thể được gửi lại để kích hoạt hành động không? | Sequence number, nonce, cửa sổ replay và trạng thái phiên. |
| Authorization | Peer đã xác thực có được phép thực hiện hành động không? | Kiểm tra quyền ở tầng ứng dụng. |

TLS/DTLS xác thực kênh theo cấu hình, nhưng ứng dụng vẫn cần xác thực người dùng và kiểm tra quyền nghiệp vụ. Một client có chứng thư hợp lệ không nhất thiết được phép đọc mọi tài nguyên.

Với UDP, nếu tự xây dựng giao thức ứng dụng có ID và ACK, không nên xem ID đơn thuần là chống replay. ID cần gắn với session/khóa xác thực, có phạm vi và thời hạn rõ ràng, đồng thời receiver phải lưu trạng thái đủ để từ chối thông điệp cũ hoặc trùng. Cách an toàn hơn là dùng DTLS, QUIC hoặc giao thức bảo mật đã chuẩn hóa thay vì tự thêm mật mã vào datagram.

Một lưu ý khác là TLS 1.3 có chế độ 0-RTT trong một số tình huống tái sử dụng phiên. Dữ liệu 0-RTT có thể bị replay ở tầng giao thức; không nên dùng nó cho thao tác không idempotent nếu ứng dụng không có cơ chế chống replay phù hợp.

## 8. Nhận diện dữ liệu rõ và dữ liệu mã hóa bằng Wireshark

Packet capture giúp kiểm tra giao thức thực sự đang chạy. Nó không tự chứng minh toàn bộ kiến trúc an toàn, nhưng có thể phát hiện ứng dụng vô tình gửi dữ liệu rõ.

### 8.1. TCP thuần

Nếu giao thức ứng dụng truyền văn bản rõ, Wireshark có thể hiển thị payload ở dạng ASCII hoặc giải mã được các trường. Có thể lọc một kết nối theo cổng:

```text
tcp.port == 8080
```

Chọn gói có payload rồi mở **Transmission Control Protocol → TCP payload**. Nếu ứng dụng gửi chuỗi thử nghiệm như `plain-test-123`, có thể tìm chuỗi đó trong packet bytes hoặc dùng Follow TCP Stream để xem luồng đã tái lắp ghép.

### 8.2. TLS trên TCP

Có thể lọc handshake TLS:

```text
tls.handshake
```

Hoặc lọc TCP port dịch vụ TLS phổ biến:

```text
tcp.port == 443
```

Sau handshake, payload ứng dụng thường được hiển thị dưới dạng TLS Application Data thay vì văn bản HTTP rõ. Một capture thông thường không có khóa phiên sẽ không giải mã được nội dung TLS.

### 8.3. UDP và DTLS/QUIC

Lọc UDP:

```text
udp
```

Lọc DTLS hoặc QUIC nếu Wireshark nhận diện được:

```text
dtls
quic
```

Không phải mọi UDP traffic đều là dữ liệu rõ. UDP có thể mang DTLS, QUIC, giao thức mã hóa riêng hoặc payload không nhạy cảm. Ngược lại, không phải mọi datagram UDP đều được bảo vệ. Cần xác định giao thức ở tầng ứng dụng và kiểm tra handshake/bảo mật tương ứng.

### 8.4. Giới hạn của packet capture

Capture trên máy gửi có thể cho thấy checksum chưa được phần cứng offload tính xong. Capture sau VPN hoặc sau TLS termination có thể thấy dữ liệu đã giải mã. Capture ở một điểm mạng không cho biết mọi đoạn khác đều được bảo vệ. Khi đánh giá bảo mật, hãy ghi rõ vị trí capture và điểm kết thúc mã hóa.

## 9. Kiểm tra TLS bằng OpenSSL

`openssl s_client` có thể kiểm tra một TLS endpoint TCP. Ví dụ:

```bash
openssl s_client \
  -connect example.com:443 \
  -servername example.com \
  -verify_return_error
```

Các tùy chọn quan trọng:

- `-connect`: địa chỉ và cổng TCP cần kết nối.
- `-servername`: tên máy chủ gửi trong SNI khi phù hợp.
- `-verify_return_error`: làm lệnh báo lỗi khi xác minh chứng thư thất bại thay vì chỉ tiếp tục hiển thị thông tin.

Tùy bản OpenSSL và môi trường, cần cấu hình CA store hoặc thêm `-CAfile` để chỉ rõ CA tin cậy. Khi kiểm tra, đọc phiên bản TLS, cipher suite, chuỗi chứng thư, hostname và kết quả xác minh. Một handshake thành công khi bỏ qua lỗi xác minh không chứng minh endpoint đã được xác thực đúng.

## 10. Các lỗi cấu hình bảo mật thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Gửi token hoặc mật khẩu qua TCP/UDP thuần | Nội dung có thể bị đọc khi capture ở vị trí phù hợp. | Dùng TLS/DTLS/QUIC hoặc tunnel bảo mật phù hợp; tránh gửi bí mật trong log. |
| TLS client bỏ qua xác minh chứng thư | Dễ chấp nhận endpoint giả mạo và bị MITM. | Bật xác minh CA và hostname; quản lý trust store đúng cách. |
| Chỉ kiểm tra cổng `443` | Cổng không chứng minh payload là TLS. | Xác minh handshake và cấu hình giao thức thực tế. |
| Dùng UDP checksum như bằng chứng chống sửa đổi | Checksum không phải MAC mật mã; có thể tính lại. | Dùng DTLS, QUIC hoặc cơ chế AEAD chuẩn hóa. |
| Tự thêm mã hóa nhưng không xác thực | Dữ liệu có thể bị sửa hoặc thay thế mà không bị phát hiện. | Dùng giao thức AEAD chuẩn; không tự thiết kế crypto. |
| Dùng IP/port làm danh tính | NAT, DHCP, roaming hoặc spoofing làm giả định sai. | Xác thực bằng chứng thư, token hoặc danh tính mật mã. |
| Không chống replay cho lệnh UDP | Một datagram cũ có thể kích hoạt hành động lần nữa. | Dùng session, sequence/nonce và replay window; ưu tiên DTLS/QUIC. |
| TLS kết thúc ở proxy rồi gửi rõ trong mạng nội bộ | Đoạn sau proxy vẫn có thể bị nghe lén/sửa đổi. | Mã hóa tiếp giữa các service hoặc bảo vệ bằng tunnel phù hợp. |
| Dùng TLS 0-RTT cho thao tác không idempotent mà không chống replay | Yêu cầu có thể được xử lý lặp. | Tắt 0-RTT cho thao tác đó hoặc thiết kế chống replay ở ứng dụng. |

## 11. Quy trình điều tra khi nghi ngờ dữ liệu bị gửi rõ

Giả sử một ứng dụng gửi thông tin đăng nhập qua TCP hoặc UDP và nhóm vận hành muốn xác minh kênh đã được mã hóa:

1. **Xác định luồng:** ghi lại IP nguồn/đích, cổng, giao thức vận chuyển và tiến trình sở hữu socket.
2. **Xác định giao thức ứng dụng:** xem có TLS, DTLS, QUIC, VPN hay giao thức bảo mật khác không; không kết luận chỉ từ số cổng.
3. **Bắt gói tại điểm phù hợp:** capture ở client/server hoặc thiết bị trung gian, đồng thời ghi rõ capture nằm trước hay sau điểm TLS/VPN termination.
4. **Tìm dữ liệu thử nghiệm không nhạy cảm:** dùng chuỗi kiểm tra giả, không đưa mật khẩu/token thật vào packet capture chỉ để thử nghiệm.
5. **Kiểm tra handshake và xác minh:** với TLS/DTLS/QUIC, xác nhận phiên bản, chứng thư, hostname, CA và trạng thái xác minh theo công cụ phù hợp.
6. **Kiểm tra đoạn sau termination:** nếu proxy hoặc gateway giải mã, xác định lưu lượng từ proxy đến backend có tiếp tục được bảo vệ không.
7. **Kiểm tra log và cấu hình:** bảo đảm ứng dụng không ghi bí mật vào log, URL, header hoặc thông báo lỗi ở dạng rõ.
8. **Đánh giá metadata và replay:** xác định dữ liệu nào vẫn lộ qua IP/port/timing; với lệnh có tác dụng phụ, kiểm tra chính sách chống phát lại và idempotency.

Nếu capture cho thấy payload rõ tại một điểm nằm giữa hai endpoint mà ứng dụng kỳ vọng có TLS end-to-end, cần kiểm tra cấu hình client/server, proxy, port mapping và đường đi thực tế. Nếu capture ở phía backend sau TLS termination, payload rõ có thể là hành vi dự kiến của kiến trúc; khi đó cần đánh giá rủi ro của đoạn nội bộ đó.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| TCP tin cậy nên dữ liệu được bảo mật. | TCP bảo đảm truyền byte theo thứ tự; nó không mã hóa hoặc xác thực peer. |
| UDP checksum bảo vệ payload khỏi kẻ tấn công. | Checksum phát hiện một số lỗi ngẫu nhiên, không phải cơ chế xác thực mật mã. |
| Cổng 443 luôn có TLS. | Cổng không quyết định giao thức; cần xác minh handshake và cấu hình. |
| TLS chỉ mã hóa nên không cần kiểm tra chứng thư. | Xác minh danh tính peer là điều kiện quan trọng để chống MITM. |
| UDP không thể được mã hóa. | DTLS, QUIC hoặc VPN/IPsec có thể bảo vệ lưu lượng UDP. |
| QUIC là UDP thuần. | QUIC chạy trên UDP nhưng tự cung cấp bảo mật và nhiều chức năng vận chuyển. |
| VPN bảo vệ dữ liệu ở mọi đoạn đường. | VPN bảo vệ giữa các điểm kết thúc tunnel; đoạn sau tunnel cần được đánh giá riêng. |
| TLS bảo vệ danh tính người dùng và quyền truy cập. | TLS xác thực kênh/peer theo cấu hình; ứng dụng vẫn cần authentication và authorization. |
| Capture không thấy payload rõ nghĩa là toàn hệ thống đã an toàn. | Capture chỉ phản ánh điểm quan sát; cần kiểm tra mọi đoạn và điểm kết thúc mã hóa. |

## 13. Ghi nhớ

- TCP và UDP thuần không tự mã hóa payload, xác thực peer hoặc chống sửa đổi có chủ đích.
- TCP ACK, sequence number và retransmission phục vụ độ tin cậy truyền byte, không phải bảo mật.
- TCP/UDP checksum phát hiện lỗi ngẫu nhiên, không thay thế MAC hoặc AEAD mật mã.
- TLS bảo vệ ứng dụng chạy trên TCP; client phải xác minh CA và hostname để chống MITM.
- DTLS bảo vệ datagram UDP; QUIC chạy trên UDP nhưng tích hợp TLS 1.3 và các chức năng vận chuyển riêng.
- IPsec/VPN có thể bảo vệ nhiều loại lưu lượng giữa các điểm kết thúc tunnel; đoạn sau tunnel vẫn cần đánh giá.
- Mã hóa, toàn vẹn, xác thực, chống replay và phân quyền là các yêu cầu khác nhau.
- Cổng `443` không tự chứng minh lưu lượng được mã hóa; cần nhận diện giao thức thực tế.
- Wireshark, tcpdump và OpenSSL giúp quan sát handshake và kiểm tra endpoint; vị trí capture quyết định nội dung nhìn thấy.
- Không tự thiết kế thuật toán mật mã hoặc bỏ qua xác minh chứng thư để làm cho kết nối “chạy được”.

Khi ứng dụng gửi dữ liệu qua mạng, hãy xác định rõ lớp nào chịu trách nhiệm mã hóa và xác thực. Dùng TCP hoặc UDP thuần chỉ giải quyết việc vận chuyển; TLS, DTLS, QUIC hoặc VPN mới cung cấp lớp bảo vệ phù hợp. Kiểm tra cả handshake, xác minh danh tính, điểm kết thúc mã hóa và đoạn mạng phía sau proxy để tránh nhầm một kết nối truyền dữ liệu thành một kênh bảo mật.
