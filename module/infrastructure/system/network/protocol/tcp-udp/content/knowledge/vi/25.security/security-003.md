# TLS trên TCP, DTLS trên UDP và bảo mật của QUIC

TCP và UDP chỉ cung cấp dịch vụ truyền tải; bản thân chúng không mã hóa payload, không xác thực danh tính peer và không bảo đảm dữ liệu không bị sửa đổi trên đường truyền. Khi ứng dụng gửi thông tin đăng nhập, dữ liệu cá nhân hoặc lệnh điều khiển qua mạng, cần một lớp bảo mật phù hợp với mô hình truyền tải.

**TLS (Transport Layer Security)** thường bảo vệ các giao thức chạy trên TCP như HTTPS. **DTLS (Datagram TLS)** mang các cơ chế bảo mật tương tự TLS tới môi trường datagram như UDP, nơi gói có thể mất, đến sai thứ tự hoặc bị lặp. **QUIC** là giao thức truyền tải chạy trên UDP, tích hợp bắt tay TLS 1.3 để thiết lập khóa và xác thực, đồng thời tự quản lý mã hóa packet, stream, mất gói và congestion control.

Ba lựa chọn đều có thể cung cấp bảo mật mật mã, nhưng khác nhau về cách bắt tay, cách xử lý mất gói, ranh giới dữ liệu và trạng thái kết nối. Chọn đúng giao thức giúp bảo vệ dữ liệu mà vẫn phù hợp với yêu cầu độ trễ, độ tin cậy và mô hình ứng dụng.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích TLS bảo vệ luồng TCP và DTLS bảo vệ datagram UDP như thế nào.
- Phân biệt TLS record, DTLS record và QUIC packet/stream.
- Mô tả vai trò của certificate, xác thực hostname, trao đổi khóa và khóa phiên.
- Giải thích vì sao DTLS cần xử lý mất, lặp và sai thứ tự datagram.
- Hiểu QUIC dùng TLS 1.3 cho handshake nhưng không đóng gói dữ liệu ứng dụng bằng TLS record.
- Nhận diện rủi ro của 0-RTT, replay, cấu hình mật mã yếu và bỏ qua xác minh chứng chỉ.
- Chọn TLS, DTLS hoặc QUIC theo đặc tính của ứng dụng.
- Kiểm tra handshake và sự cố bảo mật bằng OpenSSL, tcpdump và Wireshark.

## 1. TCP và UDP không tự cung cấp bảo mật

TCP cung cấp luồng byte tin cậy, có thứ tự giữa hai endpoint. UDP gửi các datagram độc lập và không tự bảo đảm giao hàng, thứ tự hoặc chống trùng lặp. Cả hai đều không mặc định mã hóa payload.

Nếu gửi dữ liệu ứng dụng trực tiếp qua TCP hoặc UDP, một người có khả năng quan sát đường truyền có thể đọc nội dung nếu không có lớp mã hóa. Kẻ tấn công trên đường truyền cũng có thể tìm cách sửa, chèn hoặc giả mạo dữ liệu tùy vị trí và cơ chế xác thực của hệ thống.

Một lớp bảo mật truyền tải thường cần ba thuộc tính:

- **Confidentiality (bí mật):** người không có khóa không thể đọc nội dung đã mã hóa.
- **Integrity (toàn vẹn):** phát hiện dữ liệu bị thay đổi hoặc giả mạo sau khi được bảo vệ.
- **Authentication (xác thực):** xác minh peer có danh tính phù hợp, thường dựa trên certificate và trust store; một số hệ thống còn xác thực cả client.

Các thuộc tính này không giống nhau với mọi cấu hình. Ví dụ, mã hóa mà không xác minh certificate đúng cách có thể tạo kết nối được mã hóa tới nhầm máy chủ do kẻ tấn công kiểm soát. Vì vậy, ứng dụng phải xác thực danh tính peer, không chỉ bật encryption.

## 2. TLS bảo vệ luồng TCP

TLS thường được đặt giữa giao thức ứng dụng và TCP:

~~~text
Ứng dụng (HTTP, giao thức riêng)
              |
              v
        TLS record layer
              |
              v
          TCP stream
              |
              v
             IP
~~~

Ứng dụng ghi dữ liệu vào TLS library. TLS chia dữ liệu thành các record, bảo vệ record bằng khóa phiên rồi chuyển byte đã mã hóa xuống TCP. TCP vận chuyển luồng byte; phía nhận TLS tái lắp byte stream, xác minh và giải mã record rồi cung cấp dữ liệu rõ cho ứng dụng.

TLS không biến TCP thành giao thức datagram. Ranh giới giữa các lần write() ở ứng dụng không nhất thiết trùng với ranh giới read() ở bên nhận. TLS record cũng có thể được chia qua nhiều segment TCP hoặc nhiều record có thể đi trong cùng một segment. Ứng dụng vẫn cần framing riêng nếu giao thức của nó có thông điệp.

### TLS handshake

TLS handshake thiết lập các tham số bảo mật, xác thực server và tạo khóa dùng cho phiên. Với TLS 1.3, luồng khái quát gồm:

~~~text
Client                                      Server
  |                                           |
  |----------- ClientHello ------------------>|
  |       supported versions, key share       |
  |                                           |
  |<---------- ServerHello -------------------|
  |             selected key share            |
  |                                           |
  |<------ EncryptedExtensions ---------------|
  |<------ Certificate (nếu cần) -------------|
  |<------ CertificateVerify -----------------|
  |<------ Finished --------------------------|
  |                                           |
  |----------- Finished --------------------->|
  |                                           |
  |====== dữ liệu ứng dụng được mã hóa =======|
~~~

Đây là sơ đồ rút gọn. Một số message có thể không xuất hiện trong mọi cấu hình, ví dụ khi dùng PSK/resumption hoặc khi server không cần certificate trong cùng cách xác thực.

Các thành phần chính:

- ClientHello quảng bá phiên bản TLS, cipher suites, key share và extension như SNI hoặc ALPN.
- ServerHello chọn tham số và key share.
- Hai bên dùng trao đổi khóa, thường dựa trên (EC)DHE, để tạo bí mật phiên.
- Certificate và CertificateVerify cho phép client xác minh danh tính server và chữ ký chứng minh quyền sở hữu private key tương ứng.
- Finished xác thực transcript handshake và xác nhận hai bên có cùng bí mật phiên.
- Sau handshake, dữ liệu ứng dụng được bảo vệ bằng khóa đối xứng.

TLS 1.3 loại bỏ nhiều thuật toán và cơ chế cũ không còn an toàn. Khi triển khai mới, nên ưu tiên TLS 1.3; chỉ bật TLS 1.2 khi cần tương thích và cấu hình cipher suite an toàn. Không nên bật SSLv3, TLS 1.0 hoặc TLS 1.1 cho hệ thống mới.

## 3. Certificate và xác minh danh tính server

Certificate X.509 thường chứa public key, danh tính chủ thể, thời hạn hiệu lực và chữ ký của CA. Client dùng chuỗi certificate để xác minh certificate server được cấp bởi một CA mà client tin cậy.

Xác minh server cần kiểm tra ít nhất:

1. Certificate có chuỗi chữ ký dẫn tới trust anchor đáng tin cậy hay không.
2. Certificate còn trong thời hạn hiệu lực hay đã hết hạn.
3. Tên host mà client đang kết nối có khớp Subject Alternative Name (SAN) trong certificate hay không.
4. Key usage và extended key usage có phù hợp mục đích server authentication không.
5. Chính sách revocation hoặc trạng thái thu hồi có được kiểm tra theo yêu cầu hệ thống không.
6. Handshake chứng minh peer nắm private key tương ứng với certificate hay không.

Không được tắt hostname verification hoặc chấp nhận mọi certificate chỉ để “làm cho kết nối chạy được”. Nếu client chỉ mã hóa dữ liệu nhưng không xác minh tên server, nó có thể tạo kênh mã hóa với endpoint giả mạo.

### SNI và ALPN

**SNI (Server Name Indication)** cho phép client gửi tên hostname trong ClientHello để server chọn certificate hoặc cấu hình phù hợp khi nhiều tên miền dùng chung địa chỉ IP.

**ALPN (Application-Layer Protocol Negotiation)** cho phép hai bên thương lượng giao thức ứng dụng, ví dụ HTTP/1.1 hoặc HTTP/2 trên TLS. ALPN giúp tránh trường hợp client và server hiểu khác nhau về giao thức chạy bên trong kênh bảo mật.

SNI không thay thế xác minh hostname. Client vẫn phải so sánh tên host dự định truy cập với SAN của certificate. ALPN cũng không tự xác thực ứng dụng; nó chỉ thương lượng protocol identifier trong handshake đã được bảo vệ.

## 4. TLS record và ý nghĩa của TCP stream

TLS record layer đóng gói dữ liệu thành các record để mã hóa và xác thực. Trong TLS 1.3, dữ liệu record được bảo vệ bằng AEAD (Authenticated Encryption with Associated Data), kết hợp mã hóa và kiểm tra toàn vẹn.

TCP chỉ vận chuyển byte. Một record TLS có thể bị chia thành nhiều TCP segment; một lần đọc từ TCP có thể chứa một phần record, một record hoặc nhiều record. TLS library chịu trách nhiệm lắp lại record trước khi cung cấp dữ liệu cho ứng dụng.

Vì TLS chạy trên TCP, mất một segment TCP có thể trì hoãn các byte phía sau trên cùng luồng do TCP phải phục hồi thứ tự. TLS không loại bỏ head-of-line blocking của TCP. Nếu một TCP connection mang nhiều request hoặc stream ở tầng ứng dụng, mất byte vẫn có thể trì hoãn phần dữ liệu sau nó trên connection đó.

TLS cung cấp bảo mật nội dung, nhưng không che giấu mọi metadata. Địa chỉ IP, port, kích thước và thời điểm gói, cùng một số thông tin bắt tay, vẫn có thể quan sát được. SNI trong các cấu hình thông thường cũng có thể lộ hostname; Encrypted ClientHello (ECH) có thể giảm lộ thông tin này khi cả client và server cùng hỗ trợ và triển khai đúng.

## 5. DTLS bảo vệ datagram UDP

DTLS được thiết kế để mang các cơ chế xác thực, mã hóa và toàn vẹn của TLS tới giao thức datagram. Nó thường được dùng khi ứng dụng cần giữ mô hình message/datagram của UDP, chẳng hạn truyền thông thời gian thực hoặc giao thức điều khiển có độ trễ nhạy cảm.

~~~text
Ứng dụng datagram
        |
        v
     DTLS layer
        |
        v
      UDP socket
        |
        v
         IP
~~~

DTLS có handshake và trạng thái association giữa hai peer. Tuy nhiên, nó không biến UDP thành một byte stream tin cậy như TCP. Datagrams ứng dụng vẫn có thể mất, đến sai thứ tự hoặc bị lặp. DTLS bảo vệ record và hỗ trợ chống replay; ứng dụng vẫn quyết định cách xử lý mất datagram, thứ tự thông điệp và retry nghiệp vụ.

DTLS 1.3 được định nghĩa trong RFC 9147 và dựa trên thiết kế TLS 1.3. DTLS 1.2 vẫn tồn tại trong một số hệ thống cũ; cần lựa chọn phiên bản theo khả năng hỗ trợ và chính sách bảo mật.

### Những khác biệt chính so với TLS

| Đặc điểm | TLS trên TCP | DTLS trên UDP |
|---|---|---|
| Dịch vụ transport | Byte stream có thứ tự | Datagram độc lập |
| Mất gói | TCP retransmit và sắp xếp lại byte | Datagram có thể mất; DTLS không biến application data thành stream tin cậy |
| Sai thứ tự | TCP giao byte theo thứ tự | Record có thể tới sai thứ tự |
| Bản sao | TCP xử lý duplicate segment ở transport | DTLS dùng sequence number và replay protection |
| Handshake | Dựa trên stream tin cậy của TCP | Phải chịu mất, lặp và reorder của UDP |
| Ứng dụng | Đọc byte từ TLS stream | Nhận thông điệp datagram được bảo vệ |
| Head-of-line | Có ở TCP stream | Không có cùng kiểu stream blocking do một datagram ứng dụng bị mất, nhưng ứng dụng vẫn có thể tự tạo hàng đợi hoặc chờ |

## 6. DTLS xử lý mất và sai thứ tự như thế nào?

Vì UDP không bảo đảm giao hàng, handshake DTLS phải có cách phục hồi khi message bị mất. DTLS sử dụng cơ chế retransmission cho handshake flight khi không nhận được phản hồi trong thời gian dự kiến. Các timer được điều chỉnh theo tình huống; ứng dụng không nên giả định handshake hoàn tất chỉ sau một lượt gửi.

DTLS record mang thông tin epoch và sequence number để receiver xác định record thuộc giai đoạn khóa nào và phát hiện bản sao. Replay protection thường dùng một cửa sổ sequence number để từ chối record cũ hoặc đã nhận trước đó. Record đến sai thứ tự nhưng vẫn nằm trong cửa sổ hợp lệ có thể được xử lý theo chính sách của implementation.

Các cơ chế này không có nghĩa DTLS tự retransmit mọi application datagram. Nếu một datagram dữ liệu ứng dụng bị mất, DTLS thường không gửi lại nó như một stream reliable transport. Nếu ứng dụng cần xác nhận, retry hoặc thứ tự nghiệp vụ, nó phải định nghĩa sequence number, ACK, timeout và xử lý trùng ở tầng ứng dụng.

### Cookie và chống DoS khi handshake

DTLS server có thể nhận ClientHello từ địa chỉ nguồn bị giả mạo. Nếu server gửi nhiều dữ liệu phản hồi trước khi xác minh client thực sự có thể nhận tại địa chỉ đó, kẻ tấn công có thể lợi dụng server để khuếch đại lưu lượng.

DTLS có cơ chế cookie exchange/HelloVerifyRequest ở các phiên bản tương ứng để server kiểm tra khả năng client nhận phản hồi tại địa chỉ nguồn trước khi dành nhiều trạng thái hoặc tài nguyên cho handshake. Chi tiết khác nhau giữa DTLS 1.2 và DTLS 1.3, nhưng nguyên tắc là xác minh return routability và hạn chế amplification.

Cookie không thay thế xác thực certificate hoặc khóa. Nó giúp giảm một số kiểu giả mạo địa chỉ và DoS ở giai đoạn khởi tạo.

## 7. QUIC: bảo mật TLS 1.3 tích hợp trên UDP

QUIC là giao thức transport chạy trên UDP, được thiết kế để hỗ trợ stream, độ tin cậy, congestion control, phục hồi mất gói và bảo mật. QUIC dùng TLS 1.3 làm cơ chế handshake và dẫn xuất khóa, nhưng không chạy TLS record layer theo cách TLS-over-TCP.

~~~text
Ứng dụng (ví dụ HTTP/3)
          |
          v
       QUIC streams
          |
          +---- QUIC transport
          |       - packet protection
          |       - ACK và loss recovery
          |       - congestion control
          |       - connection IDs
          |
          +---- TLS 1.3 handshake qua CRYPTO frames
          |
          v
         UDP
          |
          v
          IP
~~~

TLS handshake message được truyền trong QUIC CRYPTO frames. QUIC dùng kết quả handshake để tạo khóa bảo vệ QUIC packet. Dữ liệu ứng dụng đi trong QUIC STREAM frames hoặc các frame transport khác, không được bọc trong TLS application-data records.

QUIC tích hợp:

- Mã hóa và xác thực packet bằng AEAD.
- Packet number và ACK để theo dõi việc nhận packet.
- Loss detection, retransmission các dữ liệu cần tin cậy và congestion control.
- Nhiều stream độc lập trong một connection.
- Connection ID giúp connection tiếp tục hoạt động khi địa chỉ IP hoặc port thay đổi, nếu migration được cho phép.
- TLS 1.3 handshake để xác thực peer và thiết lập khóa.

QUIC bảo vệ header fields nhạy cảm bằng header protection; một số trường vẫn cần lộ ra để định tuyến và xử lý packet. UDP/IP header và metadata mạng không được mã hóa bởi QUIC.

### QUIC giảm head-of-line blocking như thế nào?

Trong TCP, mất byte ở đầu stream có thể chặn việc giao byte phía sau trên cùng connection. QUIC multiplex nhiều stream và theo dõi dữ liệu từng stream. Nếu packet chứa dữ liệu của stream A bị mất, dữ liệu đã nhận đầy đủ của stream B có thể được giao cho ứng dụng mà không phải đợi stream A phục hồi.

Điều này không có nghĩa QUIC không có head-of-line blocking ở mọi nơi:

- Bên trong một QUIC stream tin cậy, dữ liệu vẫn được giao theo thứ tự; mất phần trước có thể chặn phần sau của cùng stream.
- Các stream vẫn chia sẻ congestion control và tài nguyên connection.
- Nếu nhiều stream phụ thuộc vào cùng một dữ liệu ứng dụng, logic ứng dụng có thể tạo ra chờ phụ thuộc.
- QUIC vẫn có thể retransmit dữ liệu tin cậy và chịu ảnh hưởng của mất gói, RTT và tắc nghẽn.

## 8. 0-RTT và rủi ro replay

TLS 1.3 và QUIC có thể hỗ trợ 0-RTT data khi client nối lại một phiên trước đó bằng PSK/resumption ticket. Client có thể gửi một số dữ liệu ứng dụng sớm trước khi handshake mới hoàn tất, giúp giảm độ trễ.

Đổi lại, 0-RTT data có thể bị replay trong một số mô hình tấn công. Một attacker có thể ghi lại early data hợp lệ rồi phát lại trong những điều kiện mà server chấp nhận. Do đó:

- Chỉ cho phép 0-RTT với thao tác an toàn khi replay, chẳng hạn một số GET không tạo tác động.
- Không dùng early data cho chuyển tiền, tạo đơn hàng, thay đổi mật khẩu hoặc thao tác không idempotent.
- Server cần có chính sách chống replay phù hợp và không dựa vào giả định rằng mỗi early request chỉ đến một lần.
- Client và server phải hiểu rõ khác biệt giữa early data và dữ liệu sau khi handshake hoàn tất.

0-RTT không có nghĩa toàn bộ kết nối không được xác thực; nó là dữ liệu sớm dựa trên bí mật phiên trước và có giới hạn bảo mật riêng. Nếu không có nhu cầu giảm độ trễ rõ ràng, có thể tắt 0-RTT để đơn giản hóa chính sách.

## 9. So sánh TLS, DTLS và QUIC

| Tiêu chí | TLS trên TCP | DTLS trên UDP | QUIC trên UDP |
|---|---|---|---|
| Bảo mật | TLS 1.2/1.3 | DTLS 1.2/1.3 | TLS 1.3 handshake + QUIC packet protection |
| Transport | TCP | UDP | UDP |
| Kiểu dữ liệu | Byte stream | Datagram | Nhiều stream và datagram frame theo tính năng |
| Tin cậy | TCP cung cấp byte tin cậy, có thứ tự | Không tự cung cấp reliable application stream | Reliable delivery cho stream; có thể có dữ liệu datagram không tin cậy |
| Handshake | TLS qua TCP | DTLS handshake chịu mất/reorder | TLS 1.3 message qua QUIC CRYPTO frames |
| Chống replay | TLS record sequence và nonce; 0-RTT cần chú ý | DTLS record sequence và replay window | Packet number/AEAD; 0-RTT cần chú ý |
| Multiplexing | Tùy giao thức ứng dụng; TCP có HOL ở transport | Ứng dụng tự quản lý message/channel | Nhiều stream độc lập trong connection |

Không nên chọn chỉ vì một giao thức “nhanh hơn”. Hãy dựa vào ranh giới dữ liệu, khả năng mất gói, yêu cầu thứ tự, hạ tầng firewall, thư viện có sẵn, khả năng triển khai và chính sách vận hành.

## 10. Chọn giao thức theo ứng dụng

### Chọn TLS trên TCP khi

- Ứng dụng cần byte stream tin cậy và có thứ tự.
- Giao thức hiện tại chạy trên TCP, chẳng hạn HTTPS hoặc giao thức client-server riêng.
- Cần tích hợp với proxy, load balancer và hạ tầng TLS phổ biến.
- Độ trễ do TCP retransmission và head-of-line blocking chấp nhận được.

Ví dụ: API quản trị, truyền file, đăng nhập, giao dịch và các giao thức cần dữ liệu đầy đủ theo thứ tự.

### Chọn DTLS khi

- Ứng dụng đã dựa trên UDP và cần giữ ranh giới datagram.
- Thông điệp độc lập, có thể xử lý mất hoặc reorder ở tầng ứng dụng.
- Cần xác thực và mã hóa datagram mà không chuyển sang TCP stream.
- Có thư viện DTLS được hỗ trợ và có thể quản lý handshake, MTU, timeout và trạng thái peer.

Ví dụ: một số giao thức điều khiển thời gian thực, ứng dụng telemetry hoặc giao tiếp datagram cần bảo vệ mật mã.

### Chọn QUIC khi

- Cần stream tin cậy trên UDP và muốn tránh transport-level HOL giữa các stream độc lập.
- Cần handshake bảo mật tích hợp, connection migration hoặc multiplexing.
- Ứng dụng và hạ tầng hỗ trợ QUIC, ví dụ HTTP/3.
- Có khả năng vận hành, giám sát và xử lý UDP trên mạng mục tiêu.

QUIC không phải giải pháp tự động vượt qua mọi firewall. Một số mạng chặn hoặc hạn chế UDP; ứng dụng có thể cần fallback sang HTTPS/TLS trên TCP theo chính sách.

## 11. Ví dụ TLS client trong Python

Python có module ssl để bảo vệ TCP socket bằng TLS. Ví dụ sau dùng trust store mặc định, bật xác minh certificate và hostname, rồi gửi một request HTTP đơn giản:

~~~python
import socket
import ssl

hostname = "www.example.com"
port = 443

context = ssl.create_default_context()

with socket.create_connection((hostname, port), timeout=5.0) as tcp_socket:
    with context.wrap_socket(tcp_socket, server_hostname=hostname) as tls_socket:
        print("TLS version:", tls_socket.version())
        print("Cipher:", tls_socket.cipher())

        request = (
            "GET / HTTP/1.1\r\n"
            f"Host: {hostname}\r\n"
            "Connection: close\r\n"
            "\r\n"
        )
        tls_socket.sendall(request.encode("ascii"))

        response = bytearray()
        while True:
            chunk = tls_socket.recv(4096)
            if not chunk:
                break
            response.extend(chunk)

        print(response[:200].decode("iso-8859-1", errors="replace"))
~~~

ssl.create_default_context() thiết lập các mặc định an toàn phù hợp cho client, bao gồm xác minh certificate và hostname. server_hostname được dùng cho SNI và hostname verification. Trong môi trường sản xuất, cần quản lý trust store, timeout, framing HTTP, proxy và chính sách TLS theo hệ thống.

Không đặt CERT_NONE hoặc check_hostname = False chỉ để bỏ qua lỗi certificate. Khi gặp lỗi, hãy kiểm tra hostname, SAN, thời hạn certificate, CA chain, đồng hồ hệ thống và proxy TLS inspection.

### Kiểm tra server TLS bằng OpenSSL

Có thể quan sát handshake và certificate chain bằng:

~~~bash
openssl s_client -connect www.example.com:443 \
  -servername www.example.com -verify_return_error
~~~

Tùy phiên bản OpenSSL, có thể chỉ định phiên bản TLS để kiểm tra khả năng tương thích:

~~~bash
openssl s_client -connect www.example.com:443 \
  -servername www.example.com -tls1_3 -verify_return_error
~~~

Lệnh kiểm tra giúp xem certificate, negotiated protocol và cipher. Không nên dùng kết quả từ một lần kiểm tra đơn lẻ để kết luận toàn bộ cấu hình production an toàn; cần xem policy cipher, trust store, certificate renewal và các đường truy cập thực tế.

## 12. DTLS và QUIC trong code: chọn thư viện đúng

Python standard library cung cấp TLS qua module ssl nhưng không cung cấp API DTLS phổ quát tương đương. Không được thay DTLS bằng cách gọi ssl.wrap_socket() trên UDP socket; TLS stream API và DTLS datagram API có mô hình record, handshake và I/O khác nhau.

Khi triển khai DTLS, chọn thư viện hoặc stack có hỗ trợ phiên bản DTLS cần dùng. Kiểm tra rõ:

- Phiên bản DTLS được hỗ trợ.
- Cách xác minh certificate và hostname/peer identity.
- Cách cấu hình trust store và mutual authentication.
- Cách xử lý retransmission handshake và timeout.
- MTU, fragmentation và giới hạn kích thước datagram.
- Replay protection và cách ứng dụng quản lý sequence number.
- Chính sách đóng association và giải phóng session.

Tương tự, không tự triển khai QUIC bằng cách gửi TLS record qua UDP. QUIC cần một implementation thực hiện packet protection, packet number, ACK, loss recovery, congestion control, stream state, connection ID và TLS 1.3 integration. Dùng thư viện QUIC đã được duy trì, kiểm tra phiên bản giao thức và cấu hình xác minh certificate.

## 13. Mutual TLS và xác thực hai chiều

Trong TLS thông thường, client xác minh server. Với **mutual TLS (mTLS)**, server cũng yêu cầu client cung cấp certificate để xác minh danh tính client.

mTLS hữu ích trong giao tiếp service-to-service, thiết bị IoT hoặc mạng nội bộ có danh tính thiết bị được quản lý. Tuy nhiên, mTLS cần vòng đời certificate rõ ràng:

- Cấp phát certificate cho đúng service/device identity.
- Bảo vệ private key, ưu tiên phần cứng hoặc secret manager phù hợp.
- Gia hạn trước khi hết hạn.
- Thu hồi certificate khi thiết bị hoặc service bị xâm nhập.
- Ánh xạ identity certificate vào quyền ứng dụng.
- Không mặc định certificate hợp lệ có quyền truy cập mọi API.

Certificate authentication chứng minh peer sở hữu private key tương ứng và được trust policy chấp nhận. Authorization vẫn là quyết định riêng dựa trên identity, role, tenant và hành động.

DTLS và QUIC cũng có thể dùng certificate-based authentication hoặc PSK theo khả năng của stack. Chính sách xác thực cần được thiết kế nhất quán với hệ thống cấp phát và quản lý khóa.

## 14. Các rủi ro bảo mật cần kiểm soát

### Bỏ qua certificate verification

Nếu client chấp nhận mọi certificate, kẻ tấn công có thể giả mạo server. Mã hóa vẫn diễn ra nhưng peer không đáng tin cậy. Luôn bật chain validation và hostname verification.

### Dùng phiên bản hoặc cipher suite yếu

Giao thức cũ, cipher suite lỗi thời hoặc cấu hình không an toàn làm giảm khả năng bảo vệ. Ưu tiên TLS 1.3/DTLS 1.3 khi stack hỗ trợ; chỉ giữ phiên bản cũ vì yêu cầu tương thích có kiểm soát.

### Replay application request

Record protection có thể phát hiện replay ở tầng record/packet trong phạm vi protocol, nhưng không thay thế idempotency của nghiệp vụ. Một request hợp lệ có thể được gửi lại bởi client, proxy hoặc cơ chế retry. Với giao dịch có tác động, dùng request ID và chống xử lý trùng.

### 0-RTT replay

Không gửi thao tác không idempotent trong early data. Nếu cần dùng 0-RTT, thiết kế server-side anti-replay và giới hạn các API được phép.

### DoS ở handshake

Handshake tiêu thụ CPU, bộ nhớ và trạng thái. DTLS/QUIC trên UDP cần cơ chế xác minh return routability, giới hạn tài nguyên trước xác thực và rate limiting. TLS trên TCP cũng cần giới hạn connection, handshake concurrency và thời gian chờ.

### Lộ metadata

TLS, DTLS và QUIC bảo vệ nội dung nhưng không che giấu toàn bộ metadata. IP/port, thời điểm, kích thước và tần suất gói vẫn có thể lộ mẫu giao tiếp. SNI có thể lộ hostname trong cấu hình không dùng ECH.

### Quản lý khóa kém

Không hard-code private key hoặc PSK trong source code, image container hay log. Giới hạn quyền đọc khóa, xoay vòng định kỳ, thu hồi khi có sự cố và tránh ghi secret vào packet dump hoặc debug log.

## 15. Chẩn đoán bằng tcpdump và Wireshark

Khi TLS/DTLS/QUIC thất bại, hãy tách vấn đề thành các lớp: transport reachability, handshake, certificate validation, negotiated protocol và xử lý ứng dụng.

### TLS trên TCP

Bắt lưu lượng tới cổng HTTPS:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w tls-session.pcap \
  'host 198.51.100.20 and tcp port 443'
~~~

Một số Wireshark display filter:

| Filter | Mục đích |
|---|---|
| tls | Hiển thị các message/record TLS được giải mã. |
| tls.handshake | Lọc handshake TLS. |
| tls.alert_message | Tìm TLS alert nếu Wireshark giải mã được. |
| tcp.flags.syn == 1 | Xem bắt tay TCP trước TLS. |
| tcp.analysis.retransmission | Tìm dấu hiệu retransmission TCP. |

Kiểm tra thứ tự: TCP handshake có thành công không, ClientHello có tới server không, server có trả ServerHello/certificate không, client có gửi alert không và handshake có hoàn tất không. Một số nội dung TLS 1.3 sau ServerHello được mã hóa; packet capture thông thường có thể không hiển thị đầy đủ message nếu không có TLS session secrets.

### DTLS trên UDP

Bắt UDP tới cổng dịch vụ:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w dtls-session.pcap \
  'udp port 5684'
~~~

Cổng 5684 thường được dùng cho CoAP over DTLS, nhưng ứng dụng có thể dùng cổng khác. Wireshark có filter dtls hoặc udp.port == 5684 tùy khả năng giải mã và cấu hình decode-as.

Quan sát ClientHello, cookie exchange nếu có, handshake retransmission, record sequence/epoch và alert. Nếu thấy handshake lặp, kiểm tra packet loss, NAT timeout, MTU, firewall và đường về. Nếu handshake hoàn tất nhưng ứng dụng mất message, kiểm tra datagram sequence, replay window và logic ACK/retry ở tầng ứng dụng.

### QUIC

QUIC thường dùng UDP port 443 cho HTTP/3. Bắt lưu lượng:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w quic-session.pcap \
  'udp port 443'
~~~

Trong Wireshark, filter quic giúp tìm packet QUIC khi dissector nhận diện được. QUIC Initial packet có thể cho phép phân tích một số thông tin handshake ban đầu, nhưng phần lớn dữ liệu sau đó được bảo vệ. Để phân tích sâu, cần key log hoặc công cụ hỗ trợ giải mã phù hợp và được cấu hình an toàn.

Không nên kỳ vọng thấy TLS application-data record trong capture QUIC. QUIC sử dụng TLS handshake message trong CRYPTO frames và tự bảo vệ QUIC packet.

### Quy trình chẩn đoán

1. Xác nhận DNS phân giải đúng endpoint và route tới IP đích.
2. Kiểm tra TCP hay UDP có bị firewall hoặc middlebox chặn không.
3. Xác định handshake có bắt đầu và có nhận phản hồi không.
4. Kiểm tra certificate chain, hostname, thời hạn và trust store.
5. Xác nhận phiên bản TLS/DTLS/QUIC và ALPN được thương lượng.
6. Với DTLS/QUIC, kiểm tra mất gói, reorder, MTU và NAT mapping timeout.
7. Đối chiếu packet capture ở hai đầu với log của TLS/DTLS/QUIC library.
8. Không ghi hoặc chia sẻ session key log, private key hay payload nhạy cảm ngoài môi trường được kiểm soát.

Packet capture có thể cho biết gói đã xuất hiện tại điểm quan sát, nhưng không tự chứng minh ứng dụng đã xác thực peer hay xử lý request thành công. Cần kết hợp log handshake và kết quả ứng dụng.

## 16. Những nhầm lẫn thường gặp

- **TCP đã có kết nối nên payload tự được mã hóa.** Sai; TCP không cung cấp encryption hay authentication.
- **TLS chỉ là mã hóa.** Chưa đủ; TLS còn cung cấp integrity và cơ chế xác thực peer.
- **Bật TLS nhưng tắt hostname verification vẫn an toàn.** Sai; client có thể mã hóa tới server giả mạo.
- **DTLS làm UDP trở thành TCP tin cậy.** Sai; DTLS bảo vệ datagram nhưng không tạo byte stream reliable.
- **DTLS tự retransmit mọi application datagram bị mất.** Sai; retransmission handshake không đồng nghĩa application data được truyền lại tự động.
- **QUIC là TLS record chạy bên trong UDP.** Sai; QUIC mang TLS handshake qua CRYPTO frames và tự bảo vệ packet.
- **QUIC không có retransmission vì dùng UDP.** Sai; QUIC có ACK, loss recovery và retransmission dữ liệu tin cậy.
- **0-RTT an toàn cho mọi request.** Sai; early data có rủi ro replay và không phù hợp với thao tác tạo tác động.
- **Certificate hợp lệ đồng nghĩa client được phép gọi mọi API.** Sai; authentication và authorization là hai quyết định khác nhau.
- **Mã hóa che giấu toàn bộ lưu lượng.** Sai; địa chỉ, thời gian, kích thước và một số metadata vẫn có thể quan sát.
- **Thấy TLS handshake trong capture là ứng dụng đã hoạt động đúng.** Sai; cần kiểm tra xác minh certificate, ALPN, dữ liệu ứng dụng và kết quả nghiệp vụ.

## Kết luận

TLS bảo vệ byte stream TCP bằng mã hóa, toàn vẹn và xác thực peer. DTLS mang các thuộc tính bảo mật tương tự tới datagram UDP nhưng phải xử lý mất, lặp và sai thứ tự; nó không tự tạo reliable stream cho dữ liệu ứng dụng. QUIC chạy trên UDP, dùng TLS 1.3 cho handshake và tự quản lý mã hóa packet, stream, ACK, loss recovery cùng congestion control. Hãy chọn giao thức theo mô hình dữ liệu và yêu cầu ứng dụng, luôn xác minh certificate/identity, quản lý khóa an toàn, giới hạn 0-RTT cho thao tác replay-safe và kết hợp packet capture với log handshake để chẩn đoán.
