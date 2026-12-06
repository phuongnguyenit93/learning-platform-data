# Dùng ss, dig, openssl và tcpdump để kiểm tra từng lớp trong môi trường được phép

## 1. Chẩn đoán theo từng lớp thay vì đoán lỗi

Khi client không truy cập được một website hoặc API qua Nginx, triệu chứng có thể giống nhau nhưng nguyên nhân nằm ở những lớp khác nhau: DNS phân giải sai, socket không lắng nghe, TCP không thiết lập được, TLS chọn nhầm certificate, HTTP chọn sai virtual host, hoặc Nginx không kết nối được upstream. Một trang lỗi hoặc timeout đơn lẻ không đủ để xác định lớp gây lỗi.

Bốn công cụ ss, dig, openssl và tcpdump cung cấp bằng chứng ở những điểm khác nhau:

- dig kiểm tra câu trả lời DNS từ resolver cụ thể.
- ss cho biết socket đang listen và trạng thái kết nối TCP/UDP trên máy hiện tại.
- openssl s_client kiểm tra TLS handshake, SNI, certificate và ALPN.
- tcpdump quan sát packet đi qua một interface tại thời điểm capture.

Khi ghép kết quả theo cùng hostname, địa chỉ IP, port và thời điểm, có thể khoanh vùng lỗi trước khi sửa cấu hình. Bài này dùng các lệnh quản trị mạng trong môi trường mà bạn được phép kiểm tra. Chỉ capture traffic thuộc hệ thống bạn quản lý hoặc đã được chủ sở hữu cho phép; giới hạn host, port, thời gian và nơi lưu file capture.

Bài thuộc chương **Khắc phục sự cố** của module NETWORK_PROXY_NGINX. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; đồng thời mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn công cụ phù hợp với lớp DNS, socket, TCP, TLS hoặc packet.
2. Dùng dig để kiểm tra A, AAAA, CNAME, TTL và trạng thái trả lời DNS.
3. Dùng ss để xác minh listener, connection state và hàng đợi socket.
4. Dùng openssl s_client để kiểm tra SNI, certificate, hostname verification và ALPN.
5. Dùng tcpdump với bộ lọc hẹp để quan sát handshake, reset và retransmission.
6. Phân biệt lỗi kết nối client tới Nginx với lỗi Nginx tới upstream.
7. Chẩn đoán trong đúng network namespace/container.
8. Thu thập bằng chứng tối thiểu, bảo vệ dữ liệu và ghi lại kết quả có thể tái hiện.

## 2. Mô hình kiểm tra theo lớp

Một request HTTPS qua reverse proxy thường đi theo chuỗi:

```text
Client
  |
  | 1. DNS: hostname -> IP
  v
Resolver
  |
  | 2. TCP: client -> Nginx:443
  v
Nginx listener
  |
  | 3. TLS: SNI, certificate, ALPN
  v
HTTP virtual host / location
  |
  | 4. TCP hoặc TLS tới upstream
  v
Backend service
```

Mỗi công cụ quan sát một phần của chuỗi:

| Lớp | Câu hỏi | Công cụ chính | Bằng chứng |
|---|---|---|---|
| DNS | Hostname trả về IP nào? Resolver nào được hỏi? | dig, getent | A/AAAA/CNAME, TTL, status |
| Socket | Process có listen đúng địa chỉ/port không? | ss | LISTEN, process, port |
| TCP | Kết nối đang SYN-SENT, ESTABLISHED hay bị reset? | ss, tcpdump | Connection state, SYN/SYN-ACK/RST |
| TLS | SNI chọn certificate nào? Chain/hostname có hợp lệ? | openssl s_client | Certificate, verify result, ALPN |
| HTTP | Host/path/method có đi đúng route không? | curl, access log | Status, headers, upstream fields |
| Upstream | Nginx có kết nối được backend không? | ss, tcpdump, Nginx log | Socket tới peer, packet flow, upstream status |

Không có một lệnh nào thay thế được tất cả các lớp. Ví dụ dig trả lời đúng IP không chứng minh port 443 mở; ss thấy LISTEN không chứng minh firewall cho phép client từ xa; TLS handshake thành công không chứng minh HTTP route đúng.

### 2.1. Chuẩn bị dữ liệu trước khi chạy lệnh

Ghi lại một request lỗi cụ thể:

- Hostname người dùng truy cập.
- IP dự kiến của Nginx và upstream.
- Port và giao thức: TCP/443, TCP/80, TCP/8080 hay UDP.
- Scheme, path, method và thời điểm xảy ra lỗi.
- Client IP hoặc subnet được phép kiểm tra.
- Nginx chạy trên host, container hay pod nào.

Trong ví dụ của bài:

| Thành phần | Giá trị minh họa |
|---|---|
| Public hostname | app.example.test |
| Nginx IP | 10.20.0.10 |
| HTTPS listener | TCP/443 |
| Backend hostname | api.internal.test |
| Backend IP | 10.20.1.25 |
| Backend port | TCP/8080 |

Thay các giá trị minh họa bằng thông tin trong môi trường được phép. Không giả định hostname .test hay địa chỉ RFC 5737/RFC 1918 là địa chỉ production.

## 3. Kiểm tra DNS bằng dig

DNS phân giải tên miền thành địa chỉ IP hoặc tên canonical khác. Khi Nginx hoặc client kết nối sai địa chỉ, hãy xác định resolver nào trả lời, record nào được trả về và câu trả lời còn trong TTL bao lâu.

### 3.1. Kiểm tra A và AAAA

Record A ánh xạ hostname sang IPv4; AAAA ánh xạ sang IPv6:

```bash
dig app.example.test A
dig app.example.test AAAA
```

Chỉ hiển thị phần answer:

```bash
dig +noall +answer app.example.test A
dig +noall +answer app.example.test AAAA
```

Một câu trả lời A có dạng:

```text
app.example.test.  300  IN  A  10.20.0.10
```

Số 300 là TTL tính bằng giây trong ví dụ. Client và resolver có thể tiếp tục dùng câu trả lời đã cache cho tới khi TTL hết hạn. Nếu vừa thay IP, kết quả từ các resolver khác nhau có thể chưa đồng nhất.

Kiểm tra cả A và AAAA. Một hostname có thể có IPv4 đúng nhưng IPv6 trỏ tới endpoint cũ hoặc chưa được cấu hình. Một client ưu tiên IPv6 có thể gặp lỗi trong khi client IPv4 vẫn hoạt động.

### 3.2. Hỏi resolver cụ thể

dig mặc định sử dụng resolver trong cấu hình hệ thống. Có thể hỏi một resolver cụ thể để so sánh:

```bash
dig @10.20.0.53 app.example.test A
dig @10.20.0.53 app.example.test AAAA
dig @10.20.0.54 app.example.test A
```

So sánh answer, TTL và status. Nếu resolver nội bộ trả IP private còn resolver public trả IP public, đó có thể là split-horizon DNS được thiết kế có chủ đích. Đừng kết luận một trong hai câu trả lời sai nếu chưa biết client/Nginx đang dùng mạng và resolver nào.

### 3.3. Kiểm tra CNAME và chuỗi phân giải

Nếu hostname là alias:

```bash
dig +noall +answer app.example.test CNAME
dig +noall +answer edge.example.test A
```

Đọc toàn bộ chuỗi CNAME và record đích. Kiểm tra hostname cuối có A/AAAA hợp lệ, TTL có phù hợp với thời gian chuyển đổi và không tạo vòng lặp alias.

### 3.4. Đọc status DNS

Dùng output có phần status:

```bash
dig app.example.test A +noall +comments +answer
```

Các kết quả thường gặp:

| Status | Ý nghĩa khái quát | Hướng điều tra |
|---|---|---|
| NOERROR | Truy vấn không có lỗi DNS; có thể có hoặc không có answer | Kiểm tra answer section |
| NXDOMAIN | Tên được hỏi không tồn tại theo DNS server trả lời | Kiểm tra spelling, zone và resolver |
| SERVFAIL | Resolver không hoàn tất được truy vấn | Kiểm tra upstream DNS, DNSSEC hoặc zone |
| Timeout | Không nhận được phản hồi trong thời gian chờ | Kiểm tra route/firewall tới resolver, UDP/TCP 53 |

NOERROR với answer rỗng có thể là NODATA: tên tồn tại nhưng không có record type được hỏi. Phân biệt trường hợp này với NXDOMAIN.

### 3.5. Kiểm tra TCP DNS và đường phân giải của ứng dụng

DNS thường dùng UDP/53, nhưng cũng có thể dùng TCP/53. Thử TCP khi nghi ngờ UDP bị chặn hoặc response lớn:

```bash
dig +tcp @10.20.0.53 app.example.test A
```

dig truy vấn DNS trực tiếp và không đọc /etc/hosts. Để xem kết quả theo resolver hệ thống của ứng dụng, có thể so sánh:

```bash
getent ahosts app.example.test
```

Trong container, chạy cả hai lệnh ở đúng container/network namespace của tiến trình cần chẩn đoán. Resolver của host và resolver bên trong container có thể khác nhau.

dig +trace truy vấn lần lượt các máy chủ DNS theo delegation. Chỉ dùng khi cần phân tích delegation và được phép gửi truy vấn tới các DNS server liên quan; nó không phản ánh chính xác cache hoặc chính sách của resolver nội bộ mà ứng dụng đang sử dụng.

## 4. Kiểm tra socket và trạng thái kết nối bằng ss

ss hiển thị socket của kernel hiện tại. Nó giúp trả lời Nginx có mở listener hay không, kết nối tới upstream đang ở trạng thái nào và có nhiều kết nối chờ hay không.

### 4.1. Xác minh listener TCP

Liệt kê TCP socket đang listen:

```bash
sudo ss -lntp
```

Các tùy chọn:

- -l: chỉ socket listening.
- -n: hiển thị địa chỉ/port dạng số, không phân giải tên.
- -t: TCP.
- -p: hiển thị process nếu quyền cho phép.

Lọc riêng port 443:

```bash
sudo ss -lntp 'sport = :443'
```

Kiểm tra cả port HTTP và port backend:

```bash
sudo ss -lntp '( sport = :80 or sport = :443 or sport = :8080 )'
```

Nếu không thấy listener, kiểm tra Nginx có chạy, cấu hình listen đúng địa chỉ, reload thành công và port có bị process khác chiếm hay không. Listener bind 127.0.0.1:443 chỉ nhận kết nối loopback; nó không tương đương 0.0.0.0:443 hoặc địa chỉ interface cụ thể.

Với UDP listener, ví dụ DNS hoặc một dịch vụ UDP:

```bash
sudo ss -lunp
```

### 4.2. Đọc connection state

Liệt kê TCP connection:

```bash
sudo ss -tan
sudo ss -tan state established
sudo ss -tan state syn-sent
sudo ss -tan state syn-recv
sudo ss -tan state time-wait
```

Ý nghĩa thường gặp:

- LISTEN: socket chờ kết nối mới.
- SYN-SENT: máy này đã gửi SYN và đang chờ phản hồi.
- SYN-RECV: máy này đã nhận SYN và đang chờ hoàn tất handshake.
- ESTAB: TCP connection đã thiết lập.
- TIME-WAIT: kernel giữ trạng thái sau khi đóng kết nối theo quy tắc TCP.

Nhiều SYN-SENT có thể cho thấy kết nối outbound không nhận được phản hồi. Nhiều SYN-RECV kéo dài có thể gợi ý client không hoàn tất handshake hoặc có vấn đề trên đường về. Một số lượng TIME-WAIT lớn không tự động chứng minh lỗi; cần xem tốc độ kết nối, workload và giới hạn hệ thống.

### 4.3. Lọc kết nối tới upstream

Ví dụ tìm kết nối TCP tới backend 10.20.1.25:8080:

```bash
sudo ss -tnp '( dst 10.20.1.25 and dport = :8080 )'
```

Tìm các kết nối có source hoặc destination là port 8080:

```bash
sudo ss -tan '( sport = :8080 or dport = :8080 )'
```

Nếu Nginx proxy tới upstream nhưng không có connection tương ứng, xem access/error log và cấu hình upstream. Kết nối có thể được mở ngắn rồi đóng nên snapshot ss không bắt gặp; lấy mẫu trong lúc tái hiện request hoặc kết hợp packet capture.

### 4.4. Đọc Recv-Q và Send-Q

ss -lnt hiển thị Recv-Q và Send-Q. Với listening socket:

- Recv-Q thường là số kết nối đã hoàn tất handshake đang chờ ứng dụng accept.
- Send-Q thể hiện giới hạn backlog được cấu hình cho listener.

Với established TCP socket, Recv-Q là số byte đã nhận nhưng ứng dụng chưa đọc; Send-Q là số byte đã gửi nhưng phía remote chưa xác nhận. Chúng không phải số request HTTP. Không dùng hai cột này để kết luận trực tiếp backend xử lý bao nhiêu request.

Có thể xem thêm thông tin TCP:

```bash
sudo ss -tin
```

Output có thể bao gồm RTT, retransmission, congestion window và các thông tin TCP khác tùy kernel. Dùng chúng để bổ sung bằng chứng khi nghi ngờ mất gói hoặc hiệu năng mạng; không suy ra nguyên nhân chỉ từ một trường.

### 4.5. Giới hạn của ss

ss là snapshot socket tại network namespace hiện tại. Nó không chứng minh firewall cho phép kết nối từ một client khác, không xác nhận TLS và không hiển thị route HTTP. Trong container, socket của host và container có thể không cùng namespace. Chạy lệnh ở đúng namespace hoặc dùng công cụ quản trị nền tảng để kiểm tra pod/container tương ứng.
## 5. Kiểm tra TLS bằng openssl s_client

Khi TCP đã kết nối được tới port TLS, bước tiếp theo là xác minh TLS handshake. openssl s_client có thể chỉ định địa chỉ kết nối, SNI, ALPN, CA tin cậy và hostname cần xác minh.

### 5.1. Kiểm tra SNI, certificate và hostname

Ví dụ kiểm tra Nginx listener trên 10.20.0.10:443:

```bash
openssl s_client \
  -connect 10.20.0.10:443 \
  -servername app.example.test \
  -alpn h2,http/1.1 \
  -showcerts \
  -verify 5 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile ci/certs/test-ca.crt \
  </dev/null
```

Các tùy chọn chính:

- -connect: địa chỉ IP/hostname và port TCP cần kết nối.
- -servername: hostname gửi trong TLS SNI để server chọn cấu hình/certificate phù hợp.
- -alpn: danh sách application protocol client đề xuất, ví dụ h2 và http/1.1.
- -showcerts: hiển thị các certificate server gửi trong handshake.
- -verify_hostname: xác minh tên trong certificate khớp hostname yêu cầu.
- -verify 5: bật xác minh peer certificate với độ sâu chain tối đa 5 trong ví dụ.
- -verify_return_error: dừng khi xác minh certificate thất bại.
- -CAfile: CA bundle dùng để xác minh chain.

Đường dẫn CA bundle tùy hệ điều hành và image. Dùng CA test khi kiểm tra môi trường test; với public CA, có thể dùng trust store chuẩn của hệ điều hành hoặc cấu hình CA path phù hợp. Không bỏ qua xác minh bằng cách thêm tùy chọn insecure chỉ để làm test thành công.

### 5.2. Đọc kết quả handshake

Quan sát:

- TLS handshake có hoàn tất hay không.
- Certificate leaf có đúng hostname/SAN không.
- Certificate có còn hạn không.
- Issuer và chain có được client tin cậy không.
- ALPN có chọn h2 hay http/1.1 không.
- TLS version và cipher có phù hợp policy không.

Một số lỗi thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| Connection refused | Không có listener hoặc bị reject | ss listener, firewall, địa chỉ bind |
| Handshake failure / alert | TLS version, cipher, client certificate hoặc policy không tương thích | TLS version, cipher, mTLS policy và error log |
| Certificate verify failed | CA chain không tin cậy hoặc thiếu intermediate | showcerts, CA bundle, chain |
| Hostname mismatch | SAN không chứa hostname client dùng | verify_hostname, certificate |
| Certificate expired/not yet valid | Thời hạn chứng thư hoặc clock sai | dates và đồng hồ hệ thống |
| Certificate không đúng host | SNI thiếu/sai hoặc default TLS server được chọn | server_name, -servername, listener 443 |
| ALPN không chọn h2 | Server/client không hỗ trợ hoặc không quảng bá HTTP/2 | ALPN output, curl version, Nginx config |

Handshake thành công không chứng minh HTTP virtual host hoặc location đúng. openssl s_client kiểm tra lớp TLS; sau đó dùng curl với hostname, path và method thật để xác nhận HTTP.

### 5.3. Kiểm tra file certificate trên máy Nginx

Nếu có quyền đọc certificate file được cấu hình:

```bash
openssl x509 \
  -in /etc/nginx/certs/app.example.test.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

Kiểm tra thời hạn:

```bash
openssl x509 \
  -in /etc/nginx/certs/app.example.test.crt \
  -checkend 0 \
  -noout
```

Lệnh checkend trả thành công nếu certificate còn hiệu lực lâu hơn khoảng thời gian chỉ định; 0 kiểm tra thời điểm hiện tại. Kiểm tra thêm file key có thể đọc bởi Nginx và đúng cặp với certificate theo quy trình bảo mật của tổ chức. Không in private key ra terminal, log hoặc ticket.

Nếu cần xác minh chain với CA root và intermediate:

```bash
openssl verify \
  -CAfile root-ca.pem \
  -untrusted intermediate-ca.pem \
  app.example.test.crt
```

Sử dụng đúng CA và intermediate theo PKI của hệ thống. Một certificate leaf hợp lệ riêng lẻ chưa chắc server đã gửi đủ chain cho client.

### 5.4. Kiểm tra TLS tới upstream

Nginx có thể nhận HTTPS từ client rồi kết nối HTTPS tới backend. Khi đó có hai TLS session độc lập:

- Client → Nginx: certificate public của Nginx, SNI public hostname.
- Nginx → upstream: certificate backend, SNI/hostname nội bộ và CA nội bộ.

Có thể kiểm tra backend trực tiếp từ network namespace của Nginx:

```bash
openssl s_client \
  -connect 10.20.1.25:8443 \
  -servername api.internal.test \
  -verify 5 \
  -verify_hostname api.internal.test \
  -verify_return_error \
  -CAfile /etc/nginx/ca/internal-root.pem \
  </dev/null
```

Nếu Nginx dùng proxy_pass HTTPS, kiểm tra cấu hình tương ứng:

```nginx
upstream api_backend {
    server 10.20.1.25:8443;
}

location /api/ {
    proxy_pass https://api_backend;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-root.pem;
}
```

proxy_ssl_server_name bật gửi SNI tới upstream; proxy_ssl_name chỉ định tên dùng cho SNI và kiểm tra certificate; proxy_ssl_verify bật xác minh certificate peer (mặc định là off); proxy_ssl_trusted_certificate chỉ định CA tin cậy. Hãy đối chiếu phiên bản Nginx và policy TLS thực tế. Không bật xác minh certificate với CA bundle rỗng hoặc tắt verify lâu dài chỉ để vượt qua lỗi.

### 5.5. SNI và HTTP Host là hai kiểm tra khác nhau

SNI được gửi trong TLS handshake trước khi HTTP request bắt đầu. HTTP Host header được gửi sau handshake. Vì vậy:

- openssl s_client với -servername kiểm tra SNI và certificate được chọn.
- curl với hostname trong URL và --resolve kiểm tra kết nối tới IP chỉ định nhưng vẫn giữ hostname cho SNI và Host.
- Thêm Host header khác vào curl có thể tạo tình huống SNI và Host mismatch để kiểm tra routing policy.

Ví dụ:

```bash
curl -i \
  --resolve app.example.test:443:10.20.0.10 \
  --cacert ci/certs/test-ca.crt \
  -H 'Host: api.example.test' \
  https://app.example.test/healthz
```

Ở đây SNI/certificate hostname là app.example.test, còn HTTP Host là api.example.test. Expected result phải được định nghĩa theo thiết kế virtual host; không suy ra chỉ từ handshake TLS.
## 6. Quan sát packet bằng tcpdump

tcpdump ghi nhận packet đi qua interface mà tiến trình capture quan sát được. Công cụ này giúp kiểm tra packet có tới máy hay không, TCP handshake có hoàn tất không, có RST/retransmission hay không và dữ liệu có đi theo chiều ngược lại không.

### 6.1. Chọn interface và phạm vi capture

Liệt kê interface:

```bash
sudo tcpdump -D
```

Trên Linux, có thể dùng interface tổng hợp any để quan sát nhiều interface:

```bash
sudo tcpdump -ni any -nn -c 100 'host 10.20.1.25 and tcp port 8080'
```

Ý nghĩa tùy chọn:

- -i any: nghe trên các interface phù hợp trong Linux; trên hệ điều hành khác hãy chọn interface cụ thể.
- -n và -nn: không phân giải hostname hoặc service name; giữ địa chỉ và port dạng số.
- -c 100: dừng sau 100 packet.
- Biểu thức cuối giới hạn traffic tới/đi từ IP backend và TCP port 8080.

Capture càng hẹp càng dễ đọc. Tránh bắt toàn bộ traffic trên interface production nếu chỉ cần kiểm tra một upstream. Chọn đúng interface, host, port và khoảng thời gian tái hiện lỗi.

### 6.2. Chỉ quan sát TCP handshake

Lọc packet SYN:

```bash
sudo tcpdump -ni any -nn \
  'host 10.20.1.25 and tcp port 8080 and tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'
```

Lọc packet RST:

```bash
sudo tcpdump -ni any -nn \
  'host 10.20.1.25 and tcp port 8080 and tcp[tcpflags] & tcp-rst != 0'
```

Có thể quan sát cả client-facing listener và upstream:

```bash
sudo tcpdump -ni any -nn \
  '(tcp port 443 or tcp port 8080) and host 10.20.1.25'
```

Sửa filter cho đúng địa chỉ client, Nginx và backend. Nếu dùng NAT, capture ở hai phía có thể thấy source/destination IP khác nhau vì packet đã được dịch địa chỉ.

### 6.3. Lưu capture vào file có quyền hạn chế

Khi cần phân tích offline, tạo thư mục chỉ người quản trị được đọc:

```bash
sudo install -d -m 700 /var/tmp/nginx-debug
sudo tcpdump -ni any -nn -s 128 -c 200 \
  -w /var/tmp/nginx-debug/upstream.pcap \
  'host 10.20.1.25 and tcp port 8080'
```

-s 128 giới hạn số byte lưu từ mỗi packet, đủ cho nhiều trường hợp kiểm tra header mạng/TCP nhưng có thể cắt payload hoặc TLS handshake record. Nếu cần lưu toàn bộ packet, -s 0 thu thập snapshot length tối đa; chỉ dùng khi có phê duyệt, mục tiêu rõ ràng và chính sách bảo vệ dữ liệu phù hợp.

Đọc file capture:

```bash
sudo tcpdump -nn -r /var/tmp/nginx-debug/upstream.pcap
```

Giới hạn số packet và thời gian capture. Thư mục quyền 700 giúp ngăn người dùng khác đọc file; sau khi điều tra, xóa hoặc lưu trữ theo retention policy đã được phê duyệt.

### 6.4. Diễn giải dấu hiệu trong packet trace

| Dấu hiệu | Cách hiểu có thể có | Bước tiếp theo |
|---|---|---|
| SYN được gửi lặp lại nhưng không thấy SYN-ACK | Packet bị drop, route sai, firewall/ACL chặn hoặc host không phản hồi | Capture ở hai đầu, kiểm tra route và firewall |
| SYN rồi RST từ đích | Port không listen hoặc thiết bị đích chủ động reject | ss listener, service state, firewall reject rule |
| SYN, SYN-ACK, ACK hoàn tất | TCP đã thiết lập | Kiểm tra TLS hoặc protocol ứng dụng |
| Client gửi ClientHello rồi nhận TLS alert | TLS policy, SNI, certificate/client-auth hoặc protocol không tương thích | openssl s_client và Nginx error log |
| Có retransmission hoặc ACK bị trễ | Mất packet, nghẽn, đường truyền hoặc vấn đề MTU có thể xảy ra | So sánh capture hai đầu, ss -ti và network metrics |
| Nginx gửi SYN tới upstream nhưng không có phản hồi | Nginx không nhận được phản hồi TCP từ backend/path | Capture tại backend, route, ACL, listener |
| Backend gửi response nhưng client không nhận đủ | Đường trả về, reset, timeout hoặc proxy/client đóng kết nối | So sánh hai điểm capture và error/access log |

Một packet trace chỉ cho biết những gì interface đó nhìn thấy. Nếu không thấy packet, có thể capture sai interface, sai namespace, sai filter hoặc traffic đã đi qua một điểm khác. Không kết luận “packet không tồn tại” chỉ từ một capture point.

### 6.5. Giới hạn khi capture HTTPS

tcpdump có thể cho biết địa chỉ, port, kích thước, thời điểm và một phần metadata của TLS handshake. Payload ứng dụng HTTPS được mã hóa. Với TLS 1.3, phần lớn handshake sau ServerHello, bao gồm certificate, cũng được mã hóa; không thể dựa vào packet trace thông thường để đọc certificate như dữ liệu rõ.

Dùng openssl s_client để kiểm tra certificate, verify result và ALPN. Dùng Nginx error log để tìm lỗi handshake. Không capture payload đầy đủ nếu chỉ cần xác nhận TCP handshake hoặc retransmission.

### 6.6. UDP và DNS

Để kiểm tra truy vấn DNS tới resolver:

```bash
sudo tcpdump -ni any -nn -c 50 \
  'host 10.20.0.53 and port 53'
```

DNS thường dùng UDP, nhưng có thể fallback hoặc được cấu hình dùng TCP. Kiểm tra có query đi ra, response quay về, source/destination port và thời gian giữa query-response. Nếu query rời máy nhưng không có response, capture tại resolver hoặc điểm mạng kế tiếp để xác định packet bị mất ở đâu.

### 6.7. Capture tại hai đầu để tìm điểm mất packet

Khi Nginx không kết nối được backend, nếu được phép, capture đồng thời ở:

1. Network namespace của Nginx.
2. Interface của backend.
3. Điểm firewall/load balancer trung gian nếu đội mạng có quyền quan sát.

So sánh timestamp, source/destination IP, port, TCP sequence/acknowledgment và retransmission. Nếu Nginx gửi SYN nhưng backend không thấy, vấn đề nằm trên đường đi hoặc điểm capture. Nếu backend thấy SYN và gửi SYN-ACK nhưng Nginx không nhận, điều tra đường trả về, firewall state hoặc NAT.

Không so sánh timestamp giữa các máy nếu đồng hồ chưa được đồng bộ; sai lệch clock có thể làm trình tự packet trông sai. Dùng NTP/chrony hoặc timestamp tương đối trong từng trace khi cần.
## 7. Quy trình điều tra Nginx từ client tới upstream

Một quy trình tốt giữ nguyên request gây lỗi và kiểm tra từng đoạn của đường đi. Thay đổi nhiều cấu hình cùng lúc sẽ làm mất bằng chứng và khó biết sửa đổi nào tạo ra kết quả.

### Bước 1: Ghi lại request và thời điểm

Ghi hostname, scheme, path, method, port, client IP và thời điểm. Nếu có request ID, giữ lại ID để tìm đúng dòng access/error log. Xác định đang kiểm tra kết nối client → Nginx hay Nginx → upstream; hai đoạn có thể dùng DNS, port và TLS policy khác nhau.

### Bước 2: Kiểm tra DNS trong đúng môi trường

Dùng dig để hỏi resolver mà host/container thực sự sử dụng; kiểm tra A và AAAA. So sánh với getent để xem kết quả theo system resolver. Nếu Nginx dùng upstream hostname, chạy truy vấn từ network namespace của Nginx hoặc resolver tương ứng, không chỉ từ laptop quản trị.

Nếu Nginx dùng upstream IP tĩnh, DNS không nằm trên đường kết nối backend đó; chuyển sang kiểm tra route/socket.

### Bước 3: Xác minh listener và connection state

Trên Nginx:

```bash
sudo ss -lntp '( sport = :80 or sport = :443 )'
sudo ss -tan state established
```

Trên backend:

```bash
sudo ss -lntp 'sport = :8080'
```

Xác nhận process, địa chỉ bind và port. Nếu backend chỉ listen trên 127.0.0.1:8080 trong khi Nginx ở container khác, Nginx không thể kết nối qua địa chỉ container như mong muốn. Kiểm tra socket ở cả hai đầu.

### Bước 4: Kiểm tra TLS ở từng đầu

Với client → Nginx, kết nối tới IP Nginx nhưng gửi SNI public hostname. Với Nginx → upstream HTTPS, kết nối tới IP/port backend và gửi SNI nội bộ. Kiểm tra hostname, chain, thời hạn và ALPN. Nếu TCP kết nối được nhưng TLS thất bại, đọc Nginx error log và output openssl trước khi thay đổi cipher hoặc certificate.

### Bước 5: Quan sát packet khi cần bằng chứng đường truyền

Chỉ khi có quyền capture, lọc đúng host và port. Nếu kiểm tra Nginx → backend, bắt packet tại network namespace của Nginx và đối chiếu với backend. Xác định SYN có tới backend không, SYN-ACK có quay lại không, có RST hay retransmission không.

### Bước 6: Gửi lại request HTTP và đối chiếu log

Dùng curl với đúng hostname, SNI, path và method. Một ví dụ kiểm tra HTTPS tới IP Nginx cụ thể:

```bash
curl -v \
  --resolve app.example.test:443:10.20.0.10 \
  --cacert ci/certs/test-ca.crt \
  https://app.example.test/api/health
```

Đối chiếu status, response header và access log. Với reverse proxy, xem các biến:

- $upstream_addr: peer Nginx gọi.
- $upstream_status: status backend trả.
- $upstream_connect_time: thời gian thiết lập kết nối upstream.
- $upstream_header_time: thời gian tới khi nhận response header upstream.
- $upstream_response_time: thời gian nhận response upstream.

Nếu upstream_addr rỗng hoặc không có upstream status, request có thể chưa đi tới backend hoặc được xử lý cục bộ; kết hợp error log và cấu hình để xác định chính xác.

### Bước 7: Thay đổi một yếu tố và kiểm tra lại

Sau khi có bằng chứng, sửa đúng lớp gây lỗi. Ví dụ DNS record sai thì sửa DNS; listener bind sai thì sửa listen; certificate/SNI sai thì sửa TLS config; upstream port sai thì sửa upstream. Chạy nginx -t trước reload và gửi lại đúng request gốc. Ghi kết quả trước/sau và kiểm tra route lân cận để tránh regression.

## 8. Chẩn đoán trong container và network namespace

Lệnh mạng phải chạy ở nơi có góc nhìn phù hợp. Container thường có network namespace riêng; 127.0.0.1 bên trong container là loopback của container, không phải loopback của host hoặc container khác.

### 8.1. Xác định nơi Nginx thực sự chạy

Nếu Nginx chạy bằng Docker, có thể kiểm tra process và network namespace của container qua công cụ quản trị container. Nếu image có ss/dig/openssl/tcpdump, chạy trực tiếp trong container. Image tối giản có thể không cài các công cụ này; không cài thêm package production chỉ để debug nếu không được phê duyệt.

Với quyền quản trị Linux, có thể dùng nsenter để chạy công cụ trong network namespace của process:

```bash
sudo nsenter -t 12345 -n ss -lntp
sudo nsenter -t 12345 -n dig api.internal.test A
```

Thay 12345 bằng PID của process/container phù hợp. Tùy hệ thống, process PID trên host và PID trong container có thể khác nhau. Xác minh PID và quyền trước khi chạy.

Lưu ý: `-n` chỉ chuyển sang network namespace, không tự chuyển mount namespace hay thay file `/etc/resolv.conf` mà tiến trình container nhìn thấy. Vì vậy lệnh dig ở trên chỉ đại diện cho resolver container nếu cấu hình resolver giống host. Khi DNS config khác nhau, hãy chạy dig bằng docker exec/kubectl exec trong container hoặc dùng namespace/mount context phù hợp theo quyền quản trị.

### 8.2. Quyền cần thiết cho tcpdump

tcpdump thường cần quyền root hoặc capability phù hợp như CAP_NET_RAW; thao tác trên interface có thể cần thêm quyền hệ thống. Trong Kubernetes/container platform, việc cấp capability hoặc dùng ephemeral debug container phải tuân theo policy và được administrator cho phép.

Không bật privileged mode hoặc cấp toàn bộ capability chỉ để tiện debug. Yêu cầu đúng quyền tối thiểu, trong thời gian ngắn và trên đúng pod/interface. Nếu không có quyền capture, dùng log, ss, metrics hoặc nhờ đội quản trị mạng thực hiện capture tại điểm được phép.

### 8.3. Khác biệt địa chỉ loopback và service discovery

Nếu Nginx chạy trong container edge và backend trong container khác:

- 127.0.0.1:8080 trỏ tới chính container edge.
- Dùng service DNS name và port mà backend expose trong network dùng chung.
- DNS trong container có thể khác DNS trên host.
- Host port mapping không nhất thiết là địa chỉ mà container khác nên dùng.

Khi dig hostname thành công trên host nhưng thất bại trong Nginx container, kiểm tra DNS search domain, resolver, Docker/Kubernetes service discovery và namespace.

## 9. Bảng triệu chứng và hướng kiểm tra

| Triệu chứng | Bằng chứng cần tìm | Lớp nên kiểm tra |
|---|---|---|
| Hostname không phân giải | NXDOMAIN, SERVFAIL, timeout hoặc A/AAAA sai | dig, resolver, zone, DNS route |
| Client báo connection refused | Không có LISTEN hoặc có RST | ss, bind address, service/firewall |
| Client timeout trước TLS | SYN lặp lại, không có SYN-ACK | tcpdump hai đầu, route, ACL/firewall |
| Nginx có listener nhưng client không vào được | Listener chỉ bind loopback/private IP hoặc packet không tới host | ss, interface, routing, security group |
| TLS trả certificate sai | SNI không đúng hoặc default TLS server được chọn | openssl -servername, server_name |
| TLS verify thất bại | SAN, expiry, CA chain hoặc system clock | openssl s_client/x509/verify |
| TLS thành công nhưng HTTP trả 404 | Virtual host, location, URI hoặc backend route | curl, access log, upstream log |
| Nginx báo upstream timed out | TCP/TLS upstream chậm hoặc backend không trả response | ss, tcpdump, error log, upstream timing |
| Nginx báo connect() failed (111: Connection refused) | Backend không listen đúng IP/port hoặc reject | ss trên backend, route, firewall |
| Nginx báo no route to host | Route hoặc policy mạng không cho tới peer | ip route, ss, tcpdump và firewall |
| Nginx báo upstream SSL certificate verify error | CA, hostname/SNI hoặc chain backend không hợp lệ | openssl tới backend, proxy_ssl_* |
| DNS đúng nhưng Nginx dùng IP cũ | Resolver cache/TTL hoặc worker/runtime khác | dig theo resolver, Nginx resolver config, reload/cache |
| Chỉ một số client lỗi | IPv4/IPv6, DNS resolver khác, route hoặc ACL theo nguồn | dig A/AAAA, ss, tcpdump tại hai điểm |

Thông báo lỗi có thể khác theo hệ điều hành và phiên bản. Bảng này gợi ý hướng kiểm tra; hãy xác nhận bằng output thực tế và log.

## 10. Lab: theo dõi một request HTTPS qua Nginx tới upstream

Lab này dùng địa chỉ minh họa. Thực hiện trên staging/lab hoặc môi trường bạn được phép quản trị. Không chạy capture trên hệ thống của bên khác.

### 10.1. Xác định DNS

Từ máy client và từ môi trường Nginx, truy vấn:

```bash
dig +noall +answer app.example.test A
dig +noall +answer app.example.test AAAA
dig +noall +answer api.internal.test A
```

Ghi lại IP và TTL. Nếu hostname backend chỉ phân giải trong mạng nội bộ, kết quả từ máy client ngoài mạng có thể không có record đó.

### 10.2. Kiểm tra listener Nginx và backend

Trên Nginx:

```bash
sudo ss -lntp 'sport = :443'
```

Trên backend:

```bash
sudo ss -lntp 'sport = :8080'
```

Xác nhận đúng process và địa chỉ bind. Nếu Nginx và backend nằm ở namespace khác nhau, kiểm tra service IP/port mà Nginx thực sự sử dụng.

### 10.3. Kiểm tra TLS phía client

Từ máy test được phép:

```bash
openssl s_client \
  -connect 10.20.0.10:443 \
  -servername app.example.test \
  -alpn h2,http/1.1 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile ci/certs/test-ca.crt \
  </dev/null
```

Ghi TLS version, verify result, certificate và ALPN. Nếu thất bại, kiểm tra SNI, certificate chain, hostname và policy TLS.

### 10.4. Capture kết nối upstream trong thời gian ngắn

Trên Nginx, nếu được cấp quyền capture:

```bash
sudo tcpdump -ni any -nn -c 100 \
  'host 10.20.1.25 and tcp port 8080'
```

Trong một terminal khác, gửi request qua Nginx để tạo traffic. Quan sát SYN, SYN-ACK, ACK và dữ liệu hai chiều. Dừng khi đủ bằng chứng; không để capture chạy vô thời hạn.

Nếu cần lưu file để phân tích offline, dùng thư mục riêng có quyền hạn chế và snaplen phù hợp theo policy. Xóa file capture sau khi hoàn tất nếu retention policy không yêu cầu lưu.

### 10.5. Gửi request và đối chiếu Nginx log

```bash
curl -v \
  --resolve app.example.test:443:10.20.0.10 \
  --cacert ci/certs/test-ca.crt \
  https://app.example.test/api/health
```

Đối chiếu thời điểm request với access/error log. Nếu Nginx proxy tới backend, xác nhận upstream address, status và timing. Nếu TLS phía client thành công nhưng upstream timeout, tập trung kiểm tra đoạn Nginx → backend; không tiếp tục thay certificate public nếu không có bằng chứng TLS client-facing bị lỗi.

### 10.6. Kết thúc lab

Dừng tcpdump, xóa file capture tạm theo policy, tắt backend fixture nếu bạn đã tạo và gỡ cấu hình thử nghiệm do bạn sở hữu. Nếu có thay đổi Nginx, chạy nginx -t trước reload. Không dừng service, xóa file hoặc thay đổi firewall của môi trường dùng chung.

## 11. Nguyên tắc an toàn và chất lượng bằng chứng

- Chỉ kiểm tra host, subnet, port và hệ thống bạn được phép quản trị.
- Xác định mục tiêu và khoảng thời gian trước khi chạy tcpdump.
- Dùng filter hẹp và giới hạn số packet; không capture mọi interface lâu dài.
- Ưu tiên capture header/metadata nếu chỉ cần kiểm tra TCP.
- Full packet capture có thể chứa dữ liệu HTTP rõ, cookie, token hoặc thông tin cá nhân. Bảo vệ file bằng quyền truy cập, mã hóa khi lưu/chuyển và retention policy.
- Không đưa pcap, private key, Authorization header hoặc dữ liệu nhạy cảm vào ticket/log công khai.
- Không dùng tcpdump để đọc nội dung HTTPS; payload đã được mã hóa và capture không thay thế kiểm tra TLS bằng openssl.
- Ghi rõ lệnh, interface, filter, thời điểm, namespace và IP/port trong báo cáo để người khác có thể tái hiện.
- Nếu không có quyền capture, không tự nâng quyền hoặc bật privileged mode; yêu cầu người quản trị mạng thực hiện bước đó.

## 12. Bài tập tự kiểm tra

1. **DNS:** dig trả NXDOMAIN cho hostname. Cần kiểm tra gì trước?  
   **Đáp án:** Spelling, zone và resolver được hỏi; so sánh resolver nội bộ/public nếu phù hợp với split-horizon.

2. **A/AAAA:** A record đúng nhưng client vẫn timeout. Vì sao cần kiểm tra AAAA?  
   **Đáp án:** Client có thể ưu tiên IPv6 và kết nối tới địa chỉ AAAA sai hoặc chưa hoạt động.

3. **Listener:** ss không thấy port 443 ở trạng thái LISTEN. Điều gì cần xác minh?  
   **Đáp án:** Nginx process, cấu hình listen, địa chỉ bind, reload và port conflict.

4. **SYN-SENT:** Nhiều kết nối upstream ở SYN-SENT gợi ý điều gì?  
   **Đáp án:** Máy đã gửi SYN nhưng chưa nhận phản hồi; kiểm tra route, ACL/firewall, listener backend và packet capture hai đầu.

5. **SNI:** Vì sao openssl s_client cần -servername?  
   **Đáp án:** Để gửi TLS SNI và kiểm tra certificate/server configuration được chọn cho hostname đó.

6. **Hostname verification:** Handshake TLS thành công có đủ chứng minh certificate hợp lệ cho hostname không?  
   **Đáp án:** Không. Cần xác minh chain và hostname, ví dụ -verify_hostname cùng CA tin cậy và -verify_return_error.

7. **ALPN:** ALPN chọn h2 có chứng minh API route đúng không?  
   **Đáp án:** Không. Nó chỉ xác nhận application protocol được thương lượng; vẫn phải gửi HTTP request và kiểm tra status/route.

8. **RST:** tcpdump thấy SYN rồi RST từ địa chỉ đích. Nên kiểm tra gì?  
   **Đáp án:** Listener, port, service state và firewall rule có reject kết nối.

9. **Không thấy packet:** tcpdump không thấy SYN có chứng minh client không gửi SYN không?  
   **Đáp án:** Không. Có thể capture sai interface, namespace, filter hoặc điểm quan sát.

10. **Quyền capture:** Vì sao phải giới hạn phạm vi và thời gian tcpdump?  
    **Đáp án:** Packet capture có thể chứa dữ liệu nhạy cảm; chỉ capture traffic được phép và lưu theo policy.

## 13. Checklist và tài liệu tham khảo

Trước khi kết luận sự cố mạng Nginx, hãy kiểm tra:

- [ ] Đã ghi hostname, IP, port, scheme, path, method và thời điểm.
- [ ] Đã truy vấn A và AAAA từ đúng resolver/môi trường.
- [ ] Đã phân biệt NXDOMAIN, NODATA, SERVFAIL và timeout.
- [ ] Đã so sánh DNS resolver của host/container khi cần.
- [ ] Đã xác nhận listener bằng ss và kiểm tra địa chỉ bind.
- [ ] Đã xem connection state và Recv-Q/Send-Q đúng ngữ cảnh.
- [ ] Đã kiểm tra socket ở cả Nginx và upstream.
- [ ] Đã xác minh TLS bằng đúng SNI, hostname và CA.
- [ ] Đã kiểm tra certificate validity, SAN, chain và ALPN.
- [ ] Nếu upstream dùng TLS, đã kiểm tra proxy_ssl_server_name/name/verify/trusted_certificate.
- [ ] tcpdump chỉ capture host/port/interface cần thiết trong môi trường được phép.
- [ ] Đã phân biệt SYN không phản hồi, RST và TCP handshake hoàn tất.
- [ ] Đã capture ở hai đầu khi cần xác định điểm mất packet.
- [ ] Đã hiểu giới hạn của packet capture với payload HTTPS/TLS 1.3.
- [ ] Đã đối chiếu packet với access/error log và upstream timing.
- [ ] Đã bảo vệ file capture và xóa theo retention policy.
- [ ] Đã kiểm tra lại bằng request gốc sau khi sửa.

Tài liệu tham khảo:

- [iproute2 — ss manual](https://man7.org/linux/man-pages/man8/ss.8.html): socket, state và filter.
- [ISC BIND — dig manual](https://bind9.readthedocs.io/en/latest/manpages.html#dig-dns-lookup-utility): truy vấn DNS và các tùy chọn dig.
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): TLS handshake, SNI, ALPN và certificate verification.
- [OpenSSL — x509](https://docs.openssl.org/3.0/man1/openssl-x509/): xem thuộc tính và thời hạn certificate.
- [tcpdump manual](https://www.tcpdump.org/manpages/tcpdump.1.html): interface, packet filter, snaplen và file capture.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy tới upstream, TLS proxy và các biến liên quan.
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS listener và certificate.

**Ghi nhớ:** Kiểm tra theo thứ tự DNS → socket/TCP → TLS → HTTP/upstream. dig cho biết resolver trả gì; ss cho biết socket trong namespace hiện tại; openssl xác minh handshake, SNI và certificate; tcpdump cho thấy packet đi tới đâu và phản hồi có quay lại không. Thu thập bằng chứng trong phạm vi được phép, đối chiếu log và chỉ sửa lớp đã xác định.
