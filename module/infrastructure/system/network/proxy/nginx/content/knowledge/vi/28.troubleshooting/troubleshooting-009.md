# Lỗi 502 do kết nối bị từ chối, sai giao thức hoặc phản hồi upstream không hợp lệ

HTTP 502 Bad Gateway xuất hiện khi Nginx hoạt động như gateway/reverse proxy nhưng không nhận được phản hồi hợp lệ từ upstream để hoàn tất request. Lỗi thường nằm trên đường kết nối Nginx–backend: backend không lắng nghe đúng địa chỉ/cổng, kết nối bị reset, Nginx dùng sai giao thức, hoặc backend gửi response không đúng định dạng HTTP mà Nginx mong đợi.

Không nên xử lý 502 bằng cách tăng timeout hoặc bật retry ngay lập tức. Trước tiên cần xác định request đã tới đúng Nginx chưa, Nginx chọn upstream nào, lỗi xảy ra ở bước TCP connect, TLS handshake hay đọc response header, rồi mới sửa đúng lớp. Một trang lỗi 502 có thể do Nginx, load balancer hoặc gateway khác tạo ra; response body giống nhau không chứng minh nguồn lỗi.

Bài thuộc chương **Khắc phục sự cố** của module `NETWORK_PROXY_NGINX`. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Trọng tâm ở đây là **lỗi 502 do kết nối bị từ chối, sai giao thức hoặc phản hồi upstream không hợp lệ**.

Sau khi học, bạn có thể:

- Giải thích 502 trong vai trò gateway của Nginx và phân biệt với 500, 503, 504.
- Xác định nguồn tạo response 502 qua response header, access log và error log.
- Đọc các thông báo như connect() failed, connection reset, upstream prematurely closed, invalid header, SSL_do_handshake() failed và no live upstreams.
- Kiểm tra hostname, port, DNS, listener, firewall, network namespace và Unix socket.
- Chọn đúng proxy_pass, fastcgi_pass, uwsgi_pass hoặc grpc_pass theo giao thức backend.
- Kiểm tra TLS tới upstream, SNI, certificate chain và tên certificate.
- Xử lý upstream response header quá lớn, retry và timeout đúng nguyên nhân.
- Dùng curl, nginx -t, nginx -T, log và công cụ mạng để khoanh vùng.
- Tái hiện lỗi trong lab, sửa cấu hình và xác minh backend hoạt động trở lại.

## 1. Hiểu đúng HTTP 502 Bad Gateway

Nginx có thể phục vụ nội dung trực tiếp hoặc nhận request rồi chuyển tiếp tới backend. Khi đóng vai trò gateway, Nginx phải thiết lập kết nối và hiểu response từ upstream. Nếu quá trình đó thất bại theo cách khiến response không hợp lệ, Nginx có thể trả 502 cho client.

### 1.1. Luồng request qua reverse proxy

```text
Client
  |
  | HTTP / HTTPS request
  v
Nginx (virtual host + location)
  |
  | resolve upstream host
  | TCP connect / TLS handshake
  | send request
  | read response headers and body
  v
Backend / upstream
  |
  | valid HTTP response
  v
Nginx
  |
  v
Client

502 có thể phát sinh ở bước connect, handshake hoặc đọc response.
```

Nginx không nhất thiết biết nguyên nhân nghiệp vụ bên trong backend. Nó chỉ quan sát được việc kết nối bị từ chối, đóng bất ngờ, phản hồi sai định dạng hoặc không có upstream khả dụng. Error log thường cung cấp thông tin kỹ thuật quan trọng nhất.

### 1.2. 502 có nghĩa gì?

Theo HTTP semantics, 502 là gateway/proxy nhận được response không hợp lệ từ server upstream khi đang cố thực hiện request. Trong thực tế Nginx, status này thường xuất hiện khi:

- Không thể thiết lập kết nối upstream.
- Kết nối upstream bị reset hoặc đóng trước khi Nginx nhận response header hợp lệ.
- Upstream gửi dữ liệu không phải HTTP response hợp lệ trong khi Nginx đang dùng HTTP proxy.
- TLS handshake tới upstream thất bại do sai protocol hoặc cấu hình TLS.
- Upstream không còn server khả dụng.
- Response header upstream vượt giới hạn buffer mà Nginx đang cấp.

Status 502 mô tả kết quả của gateway; nó không tự chỉ ra một nguyên nhân duy nhất.

### 1.3. Phân biệt 500, 502, 503 và 504

| Status | Ý nghĩa thường gặp | Hướng điều tra đầu tiên |
| --- | --- | --- |
| 500 Internal Server Error | Ứng dụng hoặc Nginx phát sinh lỗi nội bộ | Application log, error log, cấu hình xử lý request |
| 502 Bad Gateway | Gateway không nhận được response upstream hợp lệ | TCP connect, protocol, response header, upstream process |
| 503 Service Unavailable | Dịch vụ tạm không khả dụng hoặc bị giới hạn | Upstream health, maintenance, rate/connection limit |
| 504 Gateway Timeout | Gateway không nhận được phản hồi đúng hạn | Backend latency, network, connect/read/send timeout |

Đây là cách phân loại phổ biến, không phải quy tắc tuyệt đối cho mọi ứng dụng. Backend có thể tự trả 502/503/504; cần đối chiếu status, upstream status và error log để biết status được tạo ở lớp nào. Một kết nối TCP timeout thường dẫn tới 504, trong khi connection refused thường dẫn tới 502.

### 1.4. Xác định đúng gateway tạo ra 502

Trong hệ thống có CDN, WAF, cloud load balancer và Nginx nhiều tầng, nhiều thành phần đều có thể trả 502. Hãy xác định response tới từ đâu:

- Xem response header Server, request ID hoặc header chẩn đoán do từng lớp thêm vào; các header này có thể bị ẩn hoặc thay đổi nên chỉ là manh mối.
- Tìm request tương ứng trong access log của Nginx dựa trên timestamp, client IP và request ID.
- Đối chiếu status ở load balancer/edge với status tại Nginx origin.
- Gửi request trực tiếp tới Nginx trong môi trường được phép để bỏ qua các lớp phía trước.
- Nếu Nginx không có access log cho request, kiểm tra DNS, listener, firewall hoặc gateway đứng trước.

Không kết luận Nginx là nguồn lỗi chỉ vì response body ghi 502 Bad Gateway.

## 2. Quy trình khoanh vùng trước khi sửa

Một quy trình ngắn và nhất quán giúp tránh thay đổi nhiều cấu hình khi chưa biết lỗi ở đâu.

### 2.1. Thu thập thông tin của một request lỗi

Ghi lại:

| Thông tin | Ví dụ |
| --- | --- |
| Thời điểm | Timestamp có timezone |
| Host và path | api.example.test /v1/orders |
| Method | GET, POST |
| Client request ID | X-Request-ID hoặc ID do Nginx tạo |
| Nginx instance | Host/container/pod và replica |
| HTTP status | 502 |
| Upstream address | 10.0.2.15:8080 |
| Upstream status | Giá trị trong access log |
| Error log | Dòng có while connecting hoặc while reading response header |
| Thay đổi gần nhất | Deploy backend, đổi port, TLS, DNS, network policy |

Nếu lỗi chỉ xảy ra trên một replica Nginx hoặc một backend, thông tin instance/upstream address sẽ rút ngắn đáng kể thời gian điều tra.

### 2.2. Kiểm tra từ ngoài vào trong

1. **Client tới gateway:** DNS có trỏ đúng địa chỉ? TLS tới Nginx có hoàn tất? Có load balancer/CDN nào trả 502 trước origin không?
2. **Nginx nhận request:** request có xuất hiện trong access log? Virtual host và location nào được chọn?
3. **Nginx chọn upstream:** proxy_pass trỏ tới hostname, port và protocol nào? upstream_addr là địa chỉ nào?
4. **Kết nối upstream:** TCP connect thành công? Backend đang listen trên interface và port đó?
5. **Protocol:** Nginx gửi HTTP, HTTPS, FastCGI hay gRPC? Backend có nói cùng giao thức không?
6. **Response:** backend có gửi status line/header hợp lệ và giữ kết nối đủ lâu không?
7. **Tài nguyên:** backend có crash, restart, OOM, hết worker/connection hoặc bị firewall/network policy chặn không?

Không bắt đầu bằng cách tăng proxy_read_timeout: nếu cổng backend không có process listen, tăng timeout không thể làm kết nối thành công.

### 2.3. Kiểm tra cấu hình Nginx đang chạy

Đầu tiên xác minh syntax:

```bash
nginx -t
```

Sau đó xem cấu hình hiệu lực và các file include:

```bash
nginx -T
```

nginx -T có thể in nhiều thông tin cấu hình; chỉ chia sẻ output ở nơi được phép và kiểm tra không có credential bị nhúng trong file. Nếu Nginx chạy trong container, thực hiện lệnh trong đúng container/pod đang trả lỗi, không phải một instance khác.

### 2.4. Tái hiện request bằng curl

Dùng cùng hostname, path, method và Host header với request lỗi:

```bash
curl -sv --connect-timeout 3 --max-time 10 \
  -H 'Host: api.example.test' \
  http://127.0.0.1:8080/v1/health
```

Nếu Nginx có TLS ở listener:

```bash
curl -sv --connect-timeout 3 --max-time 10 \
  --resolve api.example.test:443:127.0.0.1 \
  https://api.example.test/v1/health
```

--resolve giữ hostname/SNI trong URL nhưng ép request tới địa chỉ thử nghiệm. Không dùng -k làm mặc định vì nó bỏ kiểm tra certificate và có thể che một lỗi TLS thật. Chỉ dùng khi cần tách riêng bước kiểm tra certificate và phải ghi rõ giới hạn đó.

### 2.5. Thử trực tiếp từ network namespace của Nginx

Nếu có quyền, vào container hoặc pod đang chạy Nginx rồi kiểm tra DNS và upstream từ đúng network namespace:

```bash
getent hosts api
nc -vz -w 3 api 8080
curl -sv --connect-timeout 3 --max-time 10 http://api:8080/health
```

Không phải image Nginx nào cũng cài getent, nc hoặc curl. Khi thiếu công cụ, dùng debug container trong cùng network namespace/network, hoặc công cụ chẩn đoán được tổ chức cho phép. Kiểm tra từ laptop không thay thế kiểm tra từ Nginx nếu DNS, route hoặc firewall khác nhau.

## 3. Đọc access log và error log

Access log cho biết kết quả request; error log cho biết Nginx thất bại ở bước nào. Hai nguồn này bổ sung cho nhau.

### 3.1. Log format phục vụ điều tra upstream

Trong http context, có thể định nghĩa log format:

```nginx
log_format upstream_debug
    '$time_iso8601 '
    'request_id=$request_id '
    'host=$host '
    'request="$request" '
    'status=$status '
    'upstream_addr=$upstream_addr '
    'upstream_status=$upstream_status '
    'connect_time=$upstream_connect_time '
    'header_time=$upstream_header_time '
    'response_time=$upstream_response_time '
    'request_time=$request_time';

access_log /var/log/nginx/upstream_debug.log upstream_debug;
```

Các biến này giúp nối request với upstream được chọn và thời gian ở từng giai đoạn. Chỉ bật log chi tiết trong phạm vi cần thiết; không đưa Authorization, cookie, token hoặc query string nhạy cảm vào log. Biến request có thể chứa query string, vì vậy cân nhắc log method và URI thay vì toàn bộ request nếu query có dữ liệu riêng tư.

### 3.2. Ý nghĩa các biến upstream

| Biến | Ý nghĩa |
| --- | --- |
| $status | HTTP status cuối cùng Nginx gửi cho client |
| $upstream_addr | Địa chỉ upstream đã được chọn/thử |
| $upstream_status | Status nhận được từ upstream theo từng lần thử |
| $upstream_connect_time | Thời gian thiết lập kết nối upstream |
| $upstream_header_time | Thời gian nhận response header upstream |
| $upstream_response_time | Thời gian nhận response upstream |
| $request_time | Tổng thời gian request phía Nginx tính từ lúc đọc byte đầu tiên tới khi ghi log |

Khi Nginx retry hoặc thử nhiều upstream, các biến upstream có thể chứa nhiều giá trị theo thứ tự lần thử. Dấu phân cách có thể thể hiện lần thử khác nhau hoặc nhóm upstream; đừng parse chúng như một số đơn lẻ nếu request có retry. Nếu không có upstream được gọi, upstream_addr/upstream_status có thể là dấu gạch ngang.

### 3.3. Những thông báo error log thường gặp

| Dấu hiệu trong error log | Giai đoạn lỗi | Hướng điều tra |
| --- | --- | --- |
| connect() failed (111: Connection refused) while connecting to upstream | TCP connect | Backend không listen đúng port/interface, sai port hoặc process đã dừng |
| connect() failed (13: Permission denied) | TCP/Unix socket connect | Quyền socket, SELinux/AppArmor hoặc policy hệ điều hành |
| no live upstreams while connecting to upstream | Chọn upstream | Không có peer khả dụng, tất cả peer bị đánh dấu lỗi hoặc cấu hình upstream không hợp lệ |
| recv() failed (104: Connection reset by peer) while reading response header | Đọc response | Backend reset kết nối, crash hoặc đóng socket |
| upstream prematurely closed connection while reading response header | Đọc response header | Backend đóng kết nối trước khi gửi header hợp lệ |
| upstream sent invalid header | Parse response header | Backend gửi header sai định dạng hoặc Nginx đang nói sai protocol |
| upstream sent no valid HTTP/1.0 header | Parse response | Dữ liệu upstream không phải HTTP response hợp lệ |
| SSL_do_handshake() failed | TLS handshake upstream | Sai http:// / https://, SNI, certificate hoặc TLS policy |
| upstream sent too big header while reading response header | Đọc response header | Header lớn hơn buffer được cấu hình |

Mã lỗi hệ điều hành, câu chữ và chi tiết TLS phụ thuộc hệ điều hành, OpenSSL, phiên bản Nginx và module. Dùng thông báo thực tế trong log làm bằng chứng; bảng chỉ là bản đồ điều tra ban đầu.

### 3.4. Đối chiếu status và timing

Ví dụ:

- status=502, upstream_addr có địa chỉ và error log ghi connect() failed: Nginx đã thử địa chỉ đó nhưng TCP connect thất bại.
- status=502, upstream_addr có địa chỉ, upstream_status trống hoặc không có response hợp lệ: xem error log để biết backend đóng/reset hay gửi dữ liệu sai.
- status=502, upstream_status=502: upstream có thể tự trả 502; cần xem log backend hoặc lớp proxy kế tiếp.
- status=504 cùng upstream timed out: ưu tiên điều tra thời gian xử lý và timeout.
- status=502 không có upstream address: kiểm tra cấu hình, internal redirect, module xử lý hoặc nguồn gateway khác.

Không dùng một trường log riêng lẻ để kết luận root cause. Correlate theo request ID và timestamp.

### 3.5. Chỉ bật debug log khi cần

error_log với mức debug có thể tạo lượng log lớn và làm tăng overhead. Một số binary cần được build với --with-debug mới hỗ trợ debug logging; xác minh bằng nginx -V. Nếu cần, giới hạn debug theo địa chỉ client bằng debug_connection và chỉ bật trong thời gian ngắn trên môi trường được kiểm soát.

Không bật debug toàn cục trên hệ thống có lưu lượng lớn như bước đầu tiên. Thường access log upstream timing cùng error log mức error/warn đã đủ khoanh vùng các lỗi 502 phổ biến.

## 4. Nguyên nhân thường gặp và cách sửa

Đọc phần cuối của thông báo error log để biết Nginx thất bại khi kết nối hay khi đọc response. Không sửa nhiều tham số cùng lúc; thay một yếu tố, chạy `nginx -t`, thử lại đúng request và so sánh log.

### 4.1. Connection refused: backend không nhận kết nối

Thông báo thường gặp:

```text
connect() failed (111: Connection refused) while connecting to upstream,
upstream: "http://10.0.2.15:8080/api/items"
```

Nginx đã thử mở TCP connection tới địa chỉ/cổng nhưng phía đích từ chối. Các nguyên nhân thường gặp:

- Backend process chưa chạy, crash hoặc đang restart.
- Nginx dùng sai port; cấu hình trỏ 8080 nhưng ứng dụng listen 3000.
- Ứng dụng chỉ bind vào 127.0.0.1 trong container backend nên không nhận kết nối từ container khác.
- Nginx dùng nhầm host port thay cho container/service port.
- Service không có endpoint/Pod sẵn sàng hoặc backend listener chưa mở.
- Firewall hoặc policy chủ động reject kết nối.

Kiểm tra listener ở máy backend:

```bash
ss -lntp
```

Xác nhận process đang listen đúng port và interface. Với backend trong container, ứng dụng thường phải bind vào 0.0.0.0 hoặc interface container phù hợp, không chỉ 127.0.0.1.

Thử kết nối từ network namespace của Nginx:

```bash
nc -vz -w 3 api 8080
curl -sv --connect-timeout 3 --max-time 5 http://api:8080/health
```

Nếu nc báo refused, kiểm tra listener, port và firewall. Nếu DNS phân giải ra IP không đúng, kiểm tra service discovery. Không thay bằng IP tĩnh trước khi hiểu tại sao tên service đang trỏ sai.

### 4.2. Connection reset hoặc upstream đóng trước response header

Thông báo thường gặp:

```text
recv() failed (104: Connection reset by peer) while reading response header from upstream

upstream prematurely closed connection while reading response header from upstream
```

Nginx đã thiết lập được kết nối, nhưng backend đóng/reset trước khi gửi response header hoàn chỉnh. Điều tra:

- Backend crash, worker bị kill, OOM hoặc restart trong lúc xử lý request.
- Ứng dụng đóng socket do lỗi runtime, panic hoặc uncaught exception.
- Backend hết worker, thread, connection pool hoặc file descriptor.
- Nginx gửi request tới sai port, nơi có process khác không nói HTTP.
- Request body hoặc header khiến backend lỗi trước khi tạo response.
- Keepalive upstream giữ connection đã bị backend đóng hoặc hết hạn.
- Proxy protocol/TLS/HTTP version giữa hai bên không khớp.

Đối chiếu cùng timestamp với application log, container restart count, OOM event và backend access log. Nếu backend không ghi nhận request, lỗi có thể xảy ra trước khi ứng dụng nhận request. Nếu backend ghi nhận request rồi crash, cần điều tra stack trace hoặc tài nguyên.

Nếu lỗi chỉ xuất hiện khi upstream keepalive bật, thử tắt reuse trong staging để xác định vai trò của connection cũ. Sau đó kiểm tra `keepalive_timeout`, giới hạn connection và cách backend đóng connection. Tắt keepalive có thể làm tăng chi phí TCP và TLS; không coi đó là sửa chữa cuối cùng nếu chưa tìm được nguyên nhân.

### 4.3. No live upstreams: không còn peer khả dụng

Thông báo thường gặp:

```text
no live upstreams while connecting to upstream
```

Nginx không có upstream peer phù hợp để gửi request. Kiểm tra:

- Tên upstream trong `proxy_pass` có đúng block `upstream` không.
- Trong upstream group có nhiều peer, có peer bị đánh dấu unavailable do lỗi liên tiếp và `fail_timeout` không.
- Hostname có phân giải được khi Nginx load config không.
- DNS/service discovery có trả endpoint đúng không.
- Các backend có đang listen và sẵn sàng không.
- Cấu hình `backup`, `down`, `weight` hoặc health-check thương mại có loại peer khỏi pool không.

Ví dụ upstream cơ bản:

```nginx
upstream api_backend {
    server api-a.internal:8080;
    server api-b.internal:8080;
}

server {
    listen 8080;

    location / {
        proxy_pass http://api_backend;
    }
}
```

Kiểm tra từng backend riêng trước khi kiểm tra pool. Một backend lỗi trong pool có thể gây lỗi theo tỷ lệ nếu Nginx vẫn chọn peer đó; khi tất cả peer không dùng được, request có thể nhận 502. Đừng tăng `max_fails` hoặc `fail_timeout` chỉ để làm log bớt xuất hiện nếu backend vẫn không khỏe.

Lưu ý: theo tài liệu Nginx, các tham số passive failure như `max_fails` và `fail_timeout` bị bỏ qua nếu upstream group chỉ có một server. Khi chỉ có một peer, hãy kiểm tra trực tiếp listener, DNS và cấu hình thay vì chờ cơ chế đánh dấu peer lỗi.

### 4.4. Upstream gửi response HTTP không hợp lệ

Thông báo có thể gồm:

```text
upstream sent invalid header while reading response header from upstream

upstream sent no valid HTTP/1.0 header while reading response header from upstream
```

Khi dùng `proxy_pass http://...`, Nginx chờ một HTTP response hợp lệ. Response HTTP có status line và header theo định dạng HTTP; header field phải có tên, dấu hai chấm và giá trị phù hợp. Các nguyên nhân thường gặp:

- Backend gửi dữ liệu nhị phân hoặc banner của giao thức khác.
- Backend gửi TLS record trong khi Nginx đang chờ HTTP plaintext.
- Nginx gọi nhầm cổng FastCGI, gRPC, database hoặc service TCP khác bằng HTTP proxy.
- Ứng dụng tự viết response sai định dạng, thiếu status line/header separator hoặc tạo header lỗi.
- Một proxy trung gian gửi thông báo không phải HTTP response.

Kiểm tra bằng cách gọi trực tiếp backend từ network namespace của Nginx. Dùng đúng protocol và path. Nếu backend thực sự là HTTP, response phải bắt đầu bằng status line hợp lệ như `HTTP/1.1 200 OK`. Nếu backend dùng giao thức khác, chọn module/directive đúng ở mục 6.

### 4.5. Upstream response header vượt buffer

Thông báo:

```text
upstream sent too big header while reading response header from upstream
```

Nginx đã nhận response header nhưng header không vừa buffer đầu tiên dành cho response upstream. Header có thể lớn do:

- Cookie quá lớn hoặc có quá nhiều `Set-Cookie`.
- JWT hoặc token bị nhét vào header.
- Ứng dụng trả nhiều header metadata không cần thiết.
- Header bị lặp hoặc tăng kích thước qua nhiều proxy.

`proxy_buffer_size` điều khiển buffer dùng để đọc phần đầu response upstream, gồm response header. Nếu đã xác nhận header hợp lệ và thực sự lớn, có thể tăng giá trị vừa đủ trong `location` hoặc `server`:

```nginx
location / {
    proxy_pass http://api_backend;
    proxy_buffer_size 16k;
    proxy_buffers 8 16k;
}
```

Kích thước chỉ là ví dụ; phải căn cứ header thực tế, giới hạn memory và phiên bản/cấu hình. Trước khi tăng buffer, hãy xem có thể giảm cookie, bỏ header thừa hoặc sửa vòng lặp proxy thêm header hay không. Tăng `proxy_buffers` không thay thế việc xử lý một header bất thường và có thể làm tăng mức sử dụng bộ nhớ khi có nhiều request đồng thời.

### 4.6. Unix domain socket bị từ chối quyền

Nếu upstream dùng socket file, log có thể ghi:

```text
connect() to unix:/run/app/app.sock failed (13: Permission denied) while connecting to upstream
```

Kiểm tra:

- Socket file tồn tại và đúng đường dẫn.
- User/group chạy Nginx có quyền connect tới socket.
- Quyền execute trên từng thư mục cha của socket path.
- Process backend tạo lại socket với owner/mode đúng sau restart.
- SELinux/AppArmor hoặc sandbox policy có chặn truy cập không.

Ví dụ cấu hình:

```nginx
upstream app_socket {
    server unix:/run/app/app.sock;
}

server {
    listen 8080;

    location / {
        proxy_pass http://app_socket;
    }
}
```

Không giải quyết bằng `chmod 777` trên socket hoặc thư mục. Hãy cấp group và mode tối thiểu cho đúng user/service, đồng thời bảo đảm backend giữ quyền đó sau mỗi lần tạo socket.

Có thể kiểm tra socket và quyền thư mục cha bằng:

```bash
ls -l /run/app/app.sock
namei -l /run/app/app.sock
ss -lx
```

## 5. Lỗi địa chỉ, DNS và mạng trong container/orchestrator

Một cấu hình có thể đúng trên máy ảo đơn nhưng sai khi Nginx chạy trong Docker hoặc Kubernetes, vì mỗi container/pod có network namespace và DNS riêng.

### 5.1. Localhost trong container là chính container đó

Trong Nginx container:

- `127.0.0.1` trỏ về network namespace của chính Nginx container.
- Nó không tự trỏ tới container backend khác.
- Nó cũng không mặc định trỏ tới host Docker.
- `localhost` trong container backend là loopback của backend container đó.

Nếu Nginx và backend là hai service Compose, dùng tên service và port container:

```nginx
upstream api_backend {
    server api:3000;
}

server {
    listen 80;

    location / {
        proxy_pass http://api_backend;
    }
}
```

Compose service `api` và `nginx` cần cùng network. Nếu backend expose port `3000` trong container và publish `3000:3000` ra host, Nginx container vẫn nên gọi `api:3000`, không gọi port host hoặc `localhost:3000`.

### 5.2. Phân biệt container port và host port

Ví dụ mapping:

```yaml
services:
  api:
    image: example/api:1.0
    expose:
      - "3000"

  nginx:
    image: nginx:stable
    ports:
      - "8080:80"
```

`expose` mô tả port nội bộ service có thể dùng trong network; `ports` publish port từ host vào container. Nginx trong cùng network gọi `api:3000`. Client bên ngoài gọi host port `8080` để tới Nginx port `80`.

Sai lầm phổ biến là đặt `proxy_pass http://api:8080` chỉ vì Nginx public port 8080 trên host. Backend port phải theo listener bên trong container backend.

### 5.3. Backend chỉ bind loopback

Nếu ứng dụng trong container backend chạy:

```text
127.0.0.1:3000
```

thì chỉ process trong cùng network namespace có thể kết nối qua loopback. Nginx container gọi IP service sẽ không tới listener này. Cấu hình ứng dụng bind vào:

```text
0.0.0.0:3000
```

hoặc interface container phù hợp, rồi kiểm tra lại bằng `ss -lntp` từ backend. Chỉ mở listener trong network nội bộ được kiểm soát; không publish port ra Internet nếu không cần.

### 5.4. Kubernetes Service, targetPort và EndpointSlice

Trong Kubernetes, Nginx thường gọi Service DNS và port của Service, ví dụ `api.default.svc.cluster.local:80`. Service chuyển tiếp tới `targetPort` của Pod.

Kiểm tra:

```bash
kubectl get svc api
kubectl describe svc api
kubectl get endpointslice -l kubernetes.io/service-name=api
kubectl get pods -l app=api -o wide
```

Xác nhận:

- Service selector khớp label của Pod.
- `port` và `targetPort` đúng với port ứng dụng đang listen.
- EndpointSlice có địa chỉ endpoint sẵn sàng.
- Pod readiness probe đang pass.
- Nginx và backend ở namespace/network được phép giao tiếp.
- NetworkPolicy không chặn TCP từ Nginx tới backend.

Nếu EndpointSlice rỗng, hãy điều tra selector/readiness trước khi sửa `proxy_pass`. Nếu endpoint có IP nhưng connect refused, kiểm tra listener và targetPort trong Pod.

### 5.5. DNS phân giải sai hoặc không ổn định

Kiểm tra từ đúng môi trường Nginx:

```bash
getent hosts api
nslookup api
```

Một hostname trong `upstream server` có thể được Nginx phân giải khi load cấu hình. Nếu IP backend thay đổi, cấu hình không dùng cơ chế DNS động có thể tiếp tục giữ địa chỉ cũ cho tới lần reload phù hợp. Khi dùng resolver động, cần khai báo resolver đúng của môi trường và xác minh tính năng hỗ trợ của phiên bản Nginx.

DNS failure thường có log riêng như `host not found in upstream` hoặc `no resolver defined to resolve`; nó không giống connection refused. Xem chính xác error log và thời điểm resolve.

### 5.6. Firewall, routing và NetworkPolicy

Nếu connect timeout thay vì refused, kiểm tra firewall, route, security group, NetworkPolicy, service mesh sidecar và ACL giữa hai network. Một rule DROP có thể làm kết nối timeout; rule REJECT có thể trả lỗi ngay. Kiểm tra cả đường đi và đường về, không chỉ ingress trên backend.

### 5.7. Container restart hoặc backend chưa sẵn sàng

`depends_on` trong Docker Compose có thể sắp xếp thứ tự start, nhưng không tự đảm bảo backend đã sẵn sàng nhận request. Dùng healthcheck và cơ chế chờ phù hợp nếu Nginx cần phụ thuộc readiness ở thời điểm khởi động. Với Kubernetes, readiness probe giúp Service loại Pod chưa sẵn sàng khỏi EndpointSlice; liveness probe và restart policy cần được cấu hình để không tạo vòng lặp restart liên tục.

## 6. Sai giao thức giữa Nginx và upstream

Một nguyên nhân quan trọng của 502 là Nginx gửi đúng TCP tới một cổng nhưng dùng sai giao thức ở tầng ứng dụng. TCP connect thành công không chứng minh dịch vụ ở đầu kia nói HTTP.

### 6.1. HTTP plaintext và HTTPS bị đảo lẫn

Nếu backend phục vụ HTTP plaintext ở port 8080, cấu hình đúng là:

```nginx
location / {
    proxy_pass http://api:8080;
}
```

Nếu backend phục vụ HTTPS ở port 8443, Nginx phải bắt đầu TLS handshake:

```nginx
location / {
    proxy_pass https://api:8443;
}
```

Lỗi thường gặp:

- Dùng `https://` tới port chỉ phục vụ HTTP: Nginx gửi TLS ClientHello, backend HTTP không hiểu dữ liệu đó; error log có thể ghi `SSL_do_handshake() failed` hoặc lỗi protocol.
- Dùng `http://` tới port HTTPS: Nginx gửi HTTP plaintext vào listener TLS; backend có thể đóng/reset kết nối hoặc trả dữ liệu không phải HTTP hợp lệ.
- Dùng đúng scheme nhưng sai port, ví dụ port health check hoặc port management thay vì port HTTP service.

Không dựa vào số port để đoán giao thức. Kiểm tra tài liệu service, listener và thử kết nối trực tiếp bằng đúng protocol.

### 6.2. Dùng curl để phân biệt HTTP và HTTPS

Thử HTTP:

```bash
curl -sv --connect-timeout 3 --max-time 5 http://api:8080/health
```

Thử HTTPS và xác minh certificate:

```bash
curl -sv --connect-timeout 3 --max-time 5 \
  --resolve api.internal.example:8443:10.0.2.15 \
  https://api.internal.example:8443/health
```

Nếu chỉ có thể kết nối khi tắt verify TLS, hãy điều tra certificate chain và hostname. Không coi việc bỏ verify là cách sửa production.

### 6.3. Chọn đúng directive theo giao thức backend

| Backend protocol | Nginx directive/module | Ví dụ upstream |
| --- | --- | --- |
| HTTP/HTTPS | `proxy_pass` | `proxy_pass http://api_backend;` |
| FastCGI/PHP-FPM | `fastcgi_pass` | `fastcgi_pass php_fpm:9000;` |
| gRPC | `grpc_pass` | `grpc_pass grpc://grpc_backend;` |
| uWSGI | `uwsgi_pass` | `uwsgi_pass uwsgi_backend;` |
| SCGI | `scgi_pass` | `scgi_pass scgi_backend;` |
| TCP/UDP stream | `stream` context và `proxy_pass` tương ứng | Cấu hình ở main context `stream` |

Không dùng HTTP `proxy_pass` cho FastCGI hoặc gRPC chỉ vì backend đang nghe trên TCP port. Mỗi module có cách đóng gói request/response riêng. Với gRPC, cần cấu hình `grpc_pass` và kiểm tra protocol HTTP/2 giữa Nginx và gRPC service.

### 6.4. Kiểm tra Host header và virtual host của backend

Có trường hợp Nginx kết nối đúng server nhưng backend chọn sai virtual host vì Host header không đúng. Cấu hình mặc định của Nginx proxy có thể gửi Host theo upstream host; nếu backend cần domain public, đặt rõ:

```nginx
location / {
    proxy_pass http://api_backend;
    proxy_set_header Host api.example.com;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Host header sai thường gây 404/400 hoặc response từ virtual host mặc định, nhưng ứng dụng/proxy phía sau cũng có thể đóng kết nối hoặc trả lỗi khác. Kiểm tra response trực tiếp và log backend trước khi kết luận đây là nguyên nhân 502.

## 7. TLS tới upstream: SNI, certificate và xác minh

TLS từ client tới Nginx và TLS từ Nginx tới upstream là hai kết nối độc lập. Client có thể bắt tay TLS thành công với Nginx trong khi Nginx lại thất bại khi bắt tay TLS với backend. Khi điều đó xảy ra, client có thể nhận 502 do lỗi gateway.

### 7.1. Phân biệt hai chặng TLS

```text
Client -- HTTPS --> Nginx -- HTTP  --> Backend
                  hoặc
Client -- HTTPS --> Nginx -- HTTPS --> Backend
```

`listen 443 ssl` cấu hình TLS ở phía client. `proxy_pass https://...` bật TLS ở chặng upstream. Bật TLS ở listener không tự động bật TLS khi proxy tới backend.

### 7.2. SNI và tên certificate upstream

Khi Nginx kết nối HTTPS tới backend dùng virtual hosting, server có thể chọn certificate dựa trên SNI. Cần bật SNI và chỉ định đúng tên mà certificate của backend chứa:

```nginx
upstream api_backend {
    server 10.0.2.15:8443;
}

server {
    listen 443 ssl;
    server_name api.example.com;

    location / {
        proxy_pass https://api_backend;

        proxy_ssl_server_name on;
        proxy_ssl_name api.internal.example;

        proxy_set_header Host api.internal.example;
    }
}
```

`proxy_ssl_name` xác định tên được dùng để xác minh certificate và làm SNI khi bật `proxy_ssl_server_name`. Nếu dùng upstream group name như `api_backend`, tên group không nhất thiết là DNS name nằm trong certificate. Hãy đặt tên thật của backend.

### 7.3. Bật xác minh certificate upstream

Để xác minh certificate của backend:

```nginx
location / {
    proxy_pass https://api.internal.example:8443;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/ssl/certs/ca-certificates.crt;
    proxy_ssl_verify_depth 3;
}
```

Đường dẫn CA bundle tùy image/hệ điều hành; kiểm tra file thực sự tồn tại và Nginx có quyền đọc. Nếu dùng CA nội bộ, mount CA certificate phù hợp vào container và tham chiếu đúng đường dẫn. Không tắt `proxy_ssl_verify` để che lỗi certificate trong production.

### 7.4. Các lỗi TLS upstream thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| wrong version number | Gửi TLS tới listener plaintext hoặc sai protocol/port | Kiểm tra scheme và port |
| certificate verify failed | CA không tin cậy, chain thiếu, hết hạn hoặc SAN không khớp | Kiểm tra chain, hostname, thời hạn và CA |
| no peer certificate available | Backend đóng kết nối hoặc không hoàn tất handshake | Kiểm tra listener, SNI và TLS configuration |
| Handshake alert | Backend từ chối TLS version, cipher hoặc client identity | Đối chiếu policy TLS và yêu cầu mTLS |
| Certificate mặc định không đúng | SNI không được gửi hoặc proxy_ssl_name sai | Bật SNI và dùng đúng hostname |

Dùng `openssl s_client` để kiểm tra trực tiếp:

```bash
openssl s_client \
  -connect 10.0.2.15:8443 \
  -servername api.internal.example \
  -verify_return_error \
  -showcerts
```

Chạy từ môi trường có route tới backend và cung cấp CA phù hợp nếu cần. Kiểm tra subject/SAN, issuer, thời hạn và chuỗi certificate. Lệnh này kiểm tra TLS handshake; vẫn cần gửi HTTP request đúng Host/path để xác nhận ứng dụng phía sau hoạt động.

### 7.5. Backend yêu cầu mutual TLS

Nếu upstream yêu cầu client certificate, Nginx cần certificate/key riêng cho kết nối upstream:

```nginx
location / {
    proxy_pass https://api.internal.example:8443;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/upstream-ca.pem;

    proxy_ssl_certificate /etc/nginx/client/nginx-client.crt;
    proxy_ssl_certificate_key /etc/nginx/client/nginx-client.key;
}
```

Mount private key read-only, giới hạn quyền đọc và không ghi nội dung key vào log hoặc image. Certificate client ở đây dành cho Nginx xác thực với upstream; nó khác certificate Nginx trình cho client bên ngoài.

## 8. Retry, timeout và upstream keepalive

Retry có thể giúp vượt qua lỗi tạm thời ở một peer, nhưng không sửa được sai port, sai protocol hoặc backend hỏng. Cấu hình retry quá rộng có thể tăng latency, khuếch đại tải và gây side effect lặp.

### 8.1. Phân biệt connect timeout, send timeout và read timeout

| Directive | Kiểm soát |
| --- | --- |
| `proxy_connect_timeout` | Thời gian thiết lập kết nối tới upstream |
| `proxy_send_timeout` | Khoảng thời gian tối đa giữa hai lần ghi dữ liệu liên tiếp tới upstream |
| `proxy_read_timeout` | Khoảng thời gian tối đa giữa hai lần đọc dữ liệu liên tiếp từ upstream |

Các timeout này không phải một giới hạn tổng thời gian xử lý request. Nếu backend xử lý lâu nhưng vẫn gửi dữ liệu trong khoảng `proxy_read_timeout`, request có thể tiếp tục. Nếu upstream im lặng quá lâu, Nginx thường trả 504. Connection refused thường trả 502 nhanh; tăng `proxy_connect_timeout` không giúp nếu port không có listener.

### 8.2. Dùng retry có giới hạn

Ví dụ cấu hình có hai backend:

```nginx
upstream api_backend {
    server api-a:8080;
    server api-b:8080;
}

server {
    listen 8080;

    location / {
        proxy_pass http://api_backend;

        proxy_connect_timeout 2s;
        proxy_send_timeout 10s;
        proxy_read_timeout 15s;

        proxy_next_upstream error timeout invalid_header http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 5s;
    }
}
```

Các giá trị là ví dụ. Chọn retry status, số lần thử và thời gian theo latency budget, số peer và semantics của ứng dụng. Nếu chỉ có một peer, retry không tạo ra backend thay thế.

### 8.3. Retry không an toàn cho mọi request

Nginx mặc định không retry một số request không idempotent như POST sau khi request đã được gửi tới upstream, trừ khi cấu hình rõ `non_idempotent`. Điều này giúp tránh gửi lặp thao tác có side effect khi không biết backend đã xử lý request hay chưa.

Nếu ứng dụng hỗ trợ idempotency key, hãy dùng key ổn định cho request có thể retry và thiết kế backend xử lý trùng an toàn. Không bật `non_idempotent` chỉ để giảm số 502 mà không đánh giá nguy cơ tạo đơn hàng, thanh toán hoặc tác vụ hai lần.

### 8.4. Retry có thể che mất peer lỗi

Nếu Nginx retry sang backend khác và request thành công, client không còn thấy 502 nhưng backend lỗi vẫn tồn tại. Theo dõi upstream address/status cho từng lần thử, error log, retry count và health của từng peer. Sửa nguyên nhân backend không khỏe thay vì chỉ tăng số lần retry.

### 8.5. Kiểm tra upstream keepalive

Ví dụ cấu hình HTTP upstream keepalive:

```nginx
upstream api_backend {
    server api:8080;
    keepalive 32;
}

server {
    listen 8080;

    location / {
        proxy_pass http://api_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

`keepalive 32` là số idle upstream connections được giữ trong cache cho mỗi worker, không phải giới hạn tổng số connection tới backend. Backend phải hỗ trợ persistent HTTP connection. Nếu backend hoặc proxy trung gian đóng connection theo timeout ngắn hơn, cần căn chỉnh timeout và kiểm tra lỗi reset trên connection được tái sử dụng.

Để khoanh vùng, có thể tạm thời bỏ cấu hình keepalive trong staging rồi so sánh error log. Sau khi tìm được nguyên nhân, cấu hình lại keepalive theo khả năng backend và tải dự kiến.

## 9. Runbook xử lý một request 502

Dùng quy trình dưới đây cho một request cụ thể, thay vì thay nhiều directive cùng lúc.

### 9.1. Trình tự điều tra

1. **Ghi nhận request:** timestamp, hostname, path, method, request ID và Nginx instance.
2. **Xác định nguồn 502:** đối chiếu gateway/edge, access log Nginx và status từ upstream.
3. **Đọc error log:** phân loại connect, reset/close, invalid header, TLS handshake hoặc no live upstreams.
4. **Xác minh config:** chạy `nginx -t`, xem `nginx -T`, xác nhận `location`, `proxy_pass` và upstream.
5. **Kiểm tra DNS:** phân giải hostname từ đúng container/pod.
6. **Kiểm tra listener:** xác nhận backend process đang listen đúng interface/port.
7. **Kiểm tra TCP:** dùng `nc` hoặc công cụ tương đương từ network namespace của Nginx.
8. **Kiểm tra protocol:** gọi trực tiếp backend bằng HTTP/HTTPS/FastCGI/gRPC đúng loại.
9. **Kiểm tra response:** status line, header, TLS certificate, Host/SNI và kích thước header.
10. **Đối chiếu backend:** log ứng dụng, restart/OOM, worker, connection pool và resource limit.
11. **Sửa một nguyên nhân:** cập nhật đúng cấu hình hoặc service; không tăng mọi timeout/retry cùng lúc.
12. **Xác minh và theo dõi:** test lại request, quan sát error rate, upstream status và các replica khác.

### 9.2. Lệnh chẩn đoán nhanh

Trong Nginx host/container:

```bash
nginx -t
nginx -T
getent hosts api
nc -vz -w 3 api 8080
curl -sv --connect-timeout 3 --max-time 10 http://api:8080/health
```

Trên backend host/container:

```bash
ss -lntp
ps aux
```

Với Docker Compose:

```bash
docker compose ps
docker compose logs --since=10m nginx
docker compose logs --since=10m api
docker compose exec nginx sh
```

Với Kubernetes:

```bash
kubectl get pods -o wide
kubectl get svc api
kubectl get endpointslice -l kubernetes.io/service-name=api
kubectl logs deploy/nginx --since=10m
kubectl logs deploy/api --since=10m
```

Thay tên service, deployment và container theo môi trường thực tế. Không chạy lệnh chẩn đoán có thể in secret; tránh dump toàn bộ environment hoặc log header Authorization.

### 9.3. Xác minh sau khi sửa

- `nginx -t` phải PASS trước khi reload.
- Request trực tiếp tới backend phải trả response hợp lệ bằng đúng protocol.
- Request qua Nginx phải trả status/body mong đợi.
- Error log không còn lỗi 502 cùng nguyên nhân.
- `$upstream_addr` trỏ tới peer đúng; `$upstream_status` và timing hợp lý.
- Kiểm tra tất cả Nginx replica và backend, không chỉ instance vừa sửa.
- Theo dõi một khoảng thời gian đủ để phát hiện lỗi intermittent.

Nếu reload cấu hình, Nginx thường giữ worker cũ phục vụ request đang xử lý và tạo worker mới theo cấu hình mới. Nếu backend chưa khỏe, reload Nginx không thể tự làm backend phục hồi.

## 10. Lab: tái hiện 502 do refused và sai giao thức

Lab chạy Nginx và backend HTTP trong một Docker Compose network riêng. Port Nginx chỉ publish trên loopback của máy thực hành. Ta lần lượt làm sai port để tái hiện connection refused, rồi làm sai scheme để tái hiện lỗi TLS/protocol mismatch.

Chỉ chạy lab trên máy phát triển có Docker; không áp dụng các bước gây lỗi này lên dịch vụ đang phục vụ người dùng.

### 10.1. Tạo cấu trúc lab

```text
nginx-502-lab/
├── compose.yaml
└── default.conf
```

Tạo file `compose.yaml`:

```yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python3", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    expose:
      - "8080"

  nginx:
    image: nginx:stable
    depends_on:
      - api
    ports:
      - "127.0.0.1:18090:80"
    volumes:
      - ./default.conf:/etc/nginx/conf.d/default.conf:ro
```

Backend dùng Python HTTP server đơn giản để trả response HTTP trên port 8080. Đây là backend lab; không dùng server này cho production. Nginx và api cùng network mặc định của Compose nên Nginx gọi backend qua tên service `api`.

Tạo file `default.conf`:

```nginx
server {
    listen 80;
    server_name localhost;

    location / {
        proxy_pass http://api:8080;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### 10.2. Khởi động và xác minh cấu hình đúng

Chạy:

```bash
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
curl -i http://127.0.0.1:18090/
```

Response phải là HTTP thành công từ Python server. `depends_on` chỉ sắp xếp thứ tự start, không đợi HTTP server sẵn sàng; nếu request đầu tiên tới quá sớm, chờ backend ready rồi gửi lại. Kiểm tra log:

```bash
docker compose logs --since=2m nginx
docker compose logs --since=2m api
```

Nếu request thành công, đường đi client → Nginx → backend đang hoạt động. Lưu lại cấu hình đúng để dùng làm mốc so sánh.

### 10.3. Tái hiện connection refused bằng sai port

Sửa dòng trong `default.conf`:

```nginx
proxy_pass http://api:8081;
```

Backend vẫn listen port 8080 nên Nginx kết nối tới 8081 sẽ bị từ chối. Recreate Nginx để nạp file bind mount và gửi request:

```bash
docker compose up -d --force-recreate nginx
curl -i http://127.0.0.1:18090/
docker compose logs --since=2m nginx
```

Client thường nhận 502. Error log dự kiến có dạng `connect() failed (111: Connection refused) while connecting to upstream`. Mã errno/câu chữ có thể khác theo hệ điều hành. Sửa lại port thành 8080, recreate Nginx và xác nhận request thành công.

### 10.4. Tái hiện sai protocol HTTP/HTTPS

Giữ backend listen plaintext HTTP ở port 8080, nhưng sửa Nginx thành:

```nginx
proxy_pass https://api:8080;
```

Recreate Nginx và gửi request. Nginx sẽ thử TLS handshake với một server chỉ hiểu HTTP. Kết quả thường là 502; error log có thể ghi lỗi SSL handshake/protocol hoặc backend đóng kết nối. Thông báo cụ thể tùy phiên bản OpenSSL và Nginx.

Khôi phục:

```nginx
proxy_pass http://api:8080;
```

Recreate Nginx, chạy `nginx -t` và gửi request lại. Không giải quyết mismatch bằng cách tắt kiểm tra certificate; vấn đề ở đây là scheme sai.

### 10.5. Quan sát log và kết luận

Sau mỗi lần thử, so sánh:

- Status client nhận được.
- Error log Nginx và upstream address.
- Backend có ghi nhận request hay không.
- Port/scheme trong cấu hình so với listener thực tế.
- Kết quả sau khi khôi phục cấu hình đúng.

Lab minh họa hai nguyên nhân phổ biến. Lỗi invalid response header, TLS certificate verification và Unix socket permission cần được kiểm thử riêng với backend/mock phù hợp; không giả định một lab HTTP đơn giản bao phủ mọi loại 502.

### 10.6. Dọn lab

```bash
docker compose down
```

Lệnh này dừng và xóa container/network do project Compose của lab tạo. Không dùng lệnh với project directory trỏ nhầm tới môi trường khác.

## 11. Bảng tra cứu nhanh theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra đầu tiên | Hướng sửa |
| --- | --- | --- | --- |
| 502 ngay lập tức, connect refused | Sai port, backend chưa listen hoặc bind loopback | `ss -lntp`, `nc -vz host port` | Sửa port/interface, khởi động backend hoặc sửa network |
| 502 chỉ trên một replica | Config khác, DNS cache, route hoặc peer riêng lỗi | `nginx -T`, upstream address, log từng replica | Đồng bộ config và kiểm tra peer đó |
| 502 sau deploy | Backend restart, port/targetPort đổi, readiness sai | Deployment history, restart/OOM, EndpointSlice | Khôi phục listener/service và readiness |
| 502 kèm connection reset | Backend crash/đóng socket hoặc keepalive cũ | Backend log, restart count, upstream keepalive | Sửa lỗi app/connection lifecycle |
| 502 kèm prematurely closed | Backend đóng trước response header | App log, worker/connection limit, request body | Sửa backend hoặc protocol |
| 502 kèm invalid header | Sai protocol hoặc response HTTP lỗi | Gọi trực tiếp backend bằng đúng protocol | Dùng đúng directive hoặc sửa response |
| 502 kèm SSL handshake failure | HTTP/HTTPS mismatch, SNI/CA/TLS policy | `openssl s_client`, `curl` đúng scheme | Sửa scheme, SNI, CA/certificate và TLS policy |
| 502 kèm too big header | Cookie/header vượt proxy buffer | Xem response headers và Set-Cookie | Giảm header hoặc tăng `proxy_buffer_size` có kiểm soát |
| no live upstreams | Không còn peer khả dụng | Upstream config, peer health, DNS | Khôi phục peer, endpoint và health |
| Unix socket permission denied | Owner/group/mode hoặc SELinux/AppArmor | `ls -l`, quyền thư mục cha, audit log | Cấp quyền tối thiểu cho đúng user/group |
| 504 kèm upstream timed out | Backend/network phản hồi chậm | Upstream timing, backend queue và timeout | Tối ưu backend/network, đặt timeout theo latency budget |
| 502 chỉ qua edge/CDN | Gateway phía trước hoặc origin path lỗi | Correlate edge/origin request ID | Xác định đúng lớp tạo response trước khi sửa |

## 12. Checklist khắc phục 502

1. **Nguồn lỗi:** xác định thành phần thực sự trả 502.
2. **Request identity:** lưu timestamp, host, path, method và request ID.
3. **Access log:** đọc status, upstream address/status và timing.
4. **Error log:** xác định lỗi ở connect, handshake hay response header.
5. **Config:** chạy `nginx -t`, xem `nginx -T` và kiểm tra `location`/`proxy_pass`.
6. **Address:** xác nhận hostname, port, DNS và network namespace.
7. **Listener:** xác nhận backend listen đúng port và interface.
8. **Container:** phân biệt loopback, container port và host port.
9. **Kubernetes:** kiểm tra Service, targetPort, EndpointSlice, readiness và NetworkPolicy.
10. **Protocol:** xác nhận HTTP/HTTPS/FastCGI/gRPC/uwsgi đúng với backend.
11. **TLS:** kiểm tra SNI, SAN, certificate chain, CA và TLS policy.
12. **Response:** kiểm tra status line/header và kích thước header.
13. **Process:** kiểm tra crash, restart, OOM, worker và connection pool.
14. **Socket:** nếu dùng Unix socket, kiểm tra path, owner, group và mode.
15. **Retry:** chỉ retry khi có peer thay thế và semantics request cho phép.
16. **Timeout:** phân biệt connect/send/read timeout; không dùng timeout để che connection refused.
17. **Keepalive:** kiểm tra connection reuse và timeout hai phía.
18. **Validation:** test trực tiếp backend rồi test qua Nginx.
19. **Scope:** kiểm tra tất cả replica, không chỉ một instance.
20. **Monitoring:** theo dõi status, error rate và upstream timing sau khi sửa.

## 13. Bài tập vận dụng có đáp án

**Câu 1.** 502 Bad Gateway cho biết điều gì?

**Đáp án:** Gateway/proxy không nhận được response upstream hợp lệ để hoàn tất request; cần tìm lỗi trên đường kết nối hoặc xử lý response.

**Câu 2.** Log `connect() failed (111: Connection refused)` thường chỉ ra điều gì?

**Đáp án:** TCP connect tới địa chỉ/cổng upstream bị từ chối, thường do backend không listen, sai port hoặc process chưa chạy.

**Câu 3.** Vì sao Nginx trong container không gọi backend bằng `localhost:3000`?

**Đáp án:** localhost trỏ tới chính network namespace của Nginx container. Hãy dùng service DNS và port container của backend.

**Câu 4.** `proxy_pass https://api:8080` sai trong trường hợp nào?

**Đáp án:** Khi port 8080 của backend chỉ phục vụ HTTP plaintext. Nginx sẽ thử TLS handshake với listener không hỗ trợ TLS.

**Câu 5.** Làm thế nào phân biệt 502 do Nginx tạo với 502 do upstream trả?

**Đáp án:** Đối chiếu `$status`, `$upstream_status`, `$upstream_addr`, error log và log backend theo request ID/timestamp.

**Câu 6.** `upstream prematurely closed connection` nghĩa là gì?

**Đáp án:** Backend đóng kết nối trước khi Nginx nhận được response header hoàn chỉnh; kiểm tra crash, reset, worker, protocol và log ứng dụng.

**Câu 7.** Vì sao không tăng `proxy_read_timeout` để sửa connection refused?

**Đáp án:** Connection refused xảy ra ở bước TCP connect; read timeout chỉ điều chỉnh thời gian chờ dữ liệu sau khi kết nối đã được thiết lập.

**Câu 8.** `proxy_buffer_size` có tác dụng gì?

**Đáp án:** Cấp buffer đọc phần đầu response upstream, gồm response header; chỉ tăng khi header hợp lệ thực sự vượt giới hạn.

**Câu 9.** `proxy_ssl_server_name on` giải quyết vấn đề gì?

**Đáp án:** Cho phép Nginx gửi SNI khi bắt tay TLS tới upstream, để backend chọn certificate/virtual host đúng.

**Câu 10.** Khi nào cần `proxy_ssl_verify on`?

**Đáp án:** Khi cần xác minh certificate backend; phải cấu hình CA trust và tên certificate phù hợp.

**Câu 11.** `no live upstreams` nên được điều tra ở đâu?

**Đáp án:** Upstream group, trạng thái peer, DNS/service discovery, endpoint health và cấu hình loại peer khỏi pool.

**Câu 12.** Vì sao retry POST có thể nguy hiểm?

**Đáp án:** Backend có thể đã thực hiện side effect nhưng response bị mất; retry có thể thực hiện thao tác lần thứ hai nếu không có idempotency protection.

**Câu 13.** Trong Kubernetes, EndpointSlice rỗng gợi ý điều gì?

**Đáp án:** Service selector không khớp Pod, Pod chưa readiness hoặc không có endpoint phù hợp; kiểm tra selector, label và readiness probe.

**Câu 14.** 502 và 504 khác nhau thế nào trong điều tra upstream?

**Đáp án:** 502 thường liên quan response/kết nối upstream không hợp lệ hoặc bị từ chối; 504 thường cho biết gateway chờ upstream quá thời hạn.

**Câu 15.** Tại sao phải kiểm tra từ network namespace của Nginx?

**Đáp án:** DNS, route, firewall và quyền mạng có thể khác máy quản trị; kiểm tra từ đúng namespace tái hiện đường đi thật.

**Câu 16.** Sau khi sửa 502 cần xác minh những gì?

**Đáp án:** `nginx -t`, request trực tiếp tới backend, request qua Nginx, error/access log, upstream peer và các replica trong một khoảng theo dõi.

## 14. Ghi nhớ khi vận hành

```text
502 observed by client
        |
        v
Identify which gateway returned it
        |
        v
Correlate access log + error log + request ID
        |
        v
Classify failure stage
        |
        +--> TCP connect refused / no route
        |       |
        |       v
        |   DNS, port, listener, firewall, socket
        |
        +--> TLS handshake failed
        |       |
        |       v
        |   http/https scheme, SNI, CA, certificate
        |
        +--> Connection reset / closed
        |       |
        |       v
        |   backend crash, worker, keepalive, protocol
        |
        +--> Invalid / oversized response header
                |
                v
            protocol, response format, header size
        |
        v
Fix one cause -> nginx -t -> test backend -> test proxy
        |
        v
Monitor all replicas and upstream peers
```

Ba điều cần giữ rõ:

- **502 là triệu chứng ở gateway:** error log cho biết lỗi xảy ra lúc connect, TLS handshake hay đọc response; hãy bắt đầu từ dấu hiệu cụ thể.
- **Đúng địa chỉ chưa đủ, phải đúng giao thức:** hostname, port, HTTP/HTTPS, SNI và loại backend protocol đều phải khớp.
- **Sửa và xác minh theo từng lớp:** kiểm tra backend trực tiếp, kiểm tra Nginx config, rồi kiểm tra request qua proxy và theo dõi toàn bộ peer.

**Kết luận:** Khi Nginx trả 502, hãy tìm đúng request trong access/error log và phân loại giai đoạn thất bại. Connection refused thường dẫn tới kiểm tra listener, port, bind address và network; lỗi TLS cần kiểm tra scheme, SNI và certificate; reset hoặc invalid header cần xem process backend và định dạng response. Retry, buffer và timeout chỉ nên thay đổi khi log chứng minh đó là nguyên nhân hoặc giới hạn thực sự. Sau mỗi thay đổi, chạy `nginx -t`, thử backend trực tiếp, thử qua Nginx và theo dõi mọi replica.

## Tài liệu tham khảo

- [Nginx — Troubleshooting](https://nginx.org/en/docs/debugging_log.html)
- [Nginx — Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx — Upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [Nginx — SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html)
- [Nginx — Core functionality and error logging](https://nginx.org/en/docs/ngx_core_module.html#error_log)
- [MDN — 502 Bad Gateway](https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/502)
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/)
