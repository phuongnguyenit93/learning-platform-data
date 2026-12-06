# Nhật ký kết nối stream và khác biệt với access log HTTP

## 1. Vì sao TCP/UDP proxy cần loại nhật ký riêng?

Nginx có hai cách xử lý proxy thường gặp:

- Trong context `http`, Nginx hiểu request và response HTTP: method, URI, header, status code, body và thời gian xử lý request.
- Trong context `stream`, Nginx chuyển tiếp luồng TCP hoặc datagram UDP ở tầng transport. Nó không tự phân tích các message bên trong giao thức ứng dụng như MySQL, SSH, SMTP, DNS hay một giao thức TCP tùy biến.

Vì không có khái niệm HTTP request trong một phiên stream thông thường, Nginx dùng **stream access log** để ghi thông tin của một TCP/UDP session. Dòng log thường được ghi khi session kết thúc, gồm địa chỉ hai đầu, protocol, trạng thái session, số byte, thời lượng và thông tin upstream.

Ví dụ:

~~~text
time=2026-12-06T10:15:30+00:00 client=192.0.2.25:52144
protocol=TCP status=200 bytes_sent=1260 bytes_received=840
session_time=12.481 upstream=10.0.0.12:3306
~~~

Đây là bản ghi tóm tắt một phiên TCP proxy. Nó không cho biết client đã chạy câu lệnh SQL nào, SSH user đăng nhập là ai hoặc mỗi message ứng dụng mất bao lâu.

Trong module **NETWORK_PROXY_NGINX**, hiểu đúng stream logging giúp vận hành TCP/UDP load balancer, kiểm tra upstream, phát hiện phiên kéo dài, theo dõi lưu lượng và tránh đọc nhầm log stream như access log HTTP.

**Mục tiêu học tập:** sau bài này, người học có thể phân biệt stream session log với HTTP request log, cấu hình `log_format`/`access_log` trong đúng context, giải thích các biến quan trọng, hiểu thời điểm ghi log cho TCP và UDP, đọc trạng thái session, đối chiếu upstream timing và chẩn đoán bằng access log cùng error log.

## 2. Stream log ghi một session, HTTP access log ghi một request

### 2.1. Hai mô hình xử lý khác nhau

~~~mermaid
flowchart TB
    subgraph HTTP["HTTP context"]
        HC["Client HTTP connection"] --> HR1["Request 1"]
        HC --> HR2["Request 2"]
        HR1 --> HL1["Access log dòng 1"]
        HR2 --> HL2["Access log dòng 2"]
    end
    subgraph STREAM["Stream context"]
        SC["Client TCP/UDP session"] --> SP["Nginx proxy data"]
        SP --> SU["Upstream"]
        SC --> SL["Stream access log khi session kết thúc"]
    end
~~~

Một kết nối HTTP keepalive có thể mang nhiều HTTP request. HTTP access log ghi từng request theo thời điểm request hoàn tất.

Một TCP stream session là một kết nối transport được proxy hai chiều. Nginx không chia nội dung thành các HTTP request; stream access log ghi tổng kết session khi xử lý session kết thúc.

Với UDP, Nginx tạo khái niệm session để liên kết các datagram của client với upstream. Session UDP không phải TCP connection; cách gom datagram và thời điểm kết thúc phụ thuộc đặc tính UDP, địa chỉ/cổng client, số response dự kiến và timeout.

### 2.2. So sánh nhanh

| Đặc điểm | HTTP access log | Stream access log |
| --- | --- | --- |
| Context cấu hình | `http` | `stream` |
| Ghi nhận | HTTP request | TCP/UDP session |
| Thời điểm ghi | Khi xử lý request hoàn tất | Khi xử lý session kết thúc |
| Trường trạng thái | HTTP response status | Stream session status |
| Dữ liệu ứng dụng | Method, URI, HTTP headers nếu cấu hình | Không tự phân tích giao thức ứng dụng |
| Biến thời gian | `$request_time` | `$session_time`, upstream timing |
| Byte | Request/response bytes theo HTTP | Byte gửi/nhận ở phía client và upstream |
| Một dòng log đại diện | Một request | Một session |

Không nên đưa các biến chỉ tồn tại trong HTTP như `$request`, `$request_uri`, `$request_method`, `$request_time` hoặc `$upstream_status` vào `log_format` của stream. Các biến này không có trong stream context; dùng sai có thể làm Nginx báo lỗi khi kiểm tra cấu hình.

### 2.3. Một HTTP connection có thể có nhiều dòng log; một stream session thường có một dòng

Ví dụ HTTP:

~~~text
TCP connection #71
  GET /index.html       -> access log dòng 1
  GET /app.js           -> access log dòng 2
  GET /api/profile      -> access log dòng 3
~~~

Ví dụ TCP stream:

~~~text
TCP connection/session #71
  client <-> Nginx <-> database
  nhiều lần đọc/ghi dữ liệu trong 15 phút
  đóng kết nối
  -> stream access log một dòng tổng kết
~~~

Vì log stream chỉ được ghi khi session kết thúc, một kết nối database hoặc SSH đang mở nhiều giờ có thể chưa xuất hiện trong file access log dù đang hoạt động bình thường. Muốn theo dõi số kết nối hiện tại, cần metric trạng thái kết nối hoặc công cụ giám sát khác; không thể suy ra đầy đủ từ các dòng log session đã hoàn tất.

## 3. Stream module và vị trí khai báo log

### 3.1. Context `stream` ở cấp main

Stream configuration nằm ở cấp cao nhất của `nginx.conf`, ngang hàng với `http` và `events`:

~~~nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    # Cấu hình web server / reverse proxy HTTP.
}

stream {
    # Cấu hình TCP/UDP proxy và stream logging.
}
~~~

Không đặt `stream { ... }` bên trong `http { ... }`. Một cấu hình Nginx có thể phục vụ HTTP và TCP/UDP cùng lúc, nhưng hai loại proxy sử dụng module, context và biến log riêng.

### 3.2. Kiểm tra Stream module

Stream core module có từ Nginx 1.9.0 nhưng không được build mặc định trong mọi binary. Khi biên dịch từ source, module cần được bật bằng tùy chọn `--with-stream`; một số gói hệ điều hành đóng gói thành dynamic module riêng.

~~~bash
nginx -V 2>&1
nginx -t
nginx -T
~~~

`nginx -V` cho biết build options. Nếu module được đóng gói động, kiểm tra cấu hình `load_module` và file module của bản phân phối. `nginx -t` xác minh cấu hình hiện tại có thể được nạp; `nginx -T` in các file cấu hình đã include.

Đầu ra `nginx -T` có thể chứa địa chỉ nội bộ, đường dẫn chứng chỉ và thông tin nhạy cảm. Bảo vệ đầu ra trước khi chia sẻ.

## 4. Các directive logging trong stream

### 4.1. `log_format`

`log_format` định nghĩa tên format và chuỗi biến được ghi. Directive này chỉ được khai báo trong context `stream`:

~~~nginx
stream {
    log_format basic
        '$remote_addr [$time_local] '
        '$protocol $status $bytes_sent $bytes_received '
        '$session_time';
}
~~~

Một format có thể chia thành nhiều chuỗi để dễ đọc. Khi ghi log, Nginx thay biến bằng giá trị tương ứng của session.

### 4.2. `access_log`

Trong stream, `access_log` có context `stream` và `server`. Mặc định `access_log off`, vì vậy chỉ khai báo `log_format` chưa có nghĩa log sẽ được ghi.

~~~nginx
stream {
    log_format basic
        '$remote_addr [$time_local] '
        '$protocol $status $bytes_sent $bytes_received '
        '$session_time';

    access_log /var/log/nginx/stream-access.log basic;

    server {
        listen 3306;
        proxy_pass 10.0.0.12:3306;
    }
}
~~~

Đặt `access_log` ở cấp `stream` để áp dụng chung cho các server con; đặt ở cấp `server` khi cần format hoặc file riêng cho một dịch vụ.

### 4.3. Tắt log hoặc ghi nhiều đích

~~~nginx
server {
    listen 3306;
    proxy_pass db_pool;
    access_log off;
}
~~~

Hoặc ghi một session vào nhiều đích/format:

~~~nginx
stream {
    log_format basic '$remote_addr $protocol $status $session_time';
    log_format bytes '$remote_addr $bytes_received $bytes_sent';

    access_log /var/log/nginx/stream-basic.log basic;
    access_log /var/log/nginx/stream-bytes.log bytes;
}
~~~

Tránh ghi trùng quá nhiều format nếu lưu lượng lớn và các trường gần như giống nhau. Log volume tăng có thể làm tăng I/O, dung lượng lưu trữ và chi phí truy vấn.

## 5. Những biến stream quan trọng

### 5.1. Client, server và protocol

| Biến | Ý nghĩa |
| --- | --- |
| `$remote_addr` | Địa chỉ IP client kết nối tới Nginx |
| `$remote_port` | Cổng nguồn phía client |
| `$server_addr` | Địa chỉ local nhận kết nối |
| `$server_port` | Cổng local nhận kết nối |
| `$protocol` | Giao thức client dùng với Nginx: `TCP` hoặc `UDP` |
| `$connection` | Số thứ tự kết nối do worker cấp |
| `$hostname` | Hostname máy chạy Nginx |
| `$pid` | PID worker ghi log |

`$connection` là định danh kỹ thuật theo worker, hữu ích khi ghép log trong phạm vi phù hợp; nó không phải request ID toàn cục hoặc mã session nghiệp vụ bền vững qua nhiều lần restart.

### 5.2. Trạng thái và thời lượng session

| Biến | Ý nghĩa |
| --- | --- |
| `$status` | Trạng thái xử lý stream session |
| `$session_time` | Thời lượng session, tính bằng giây với độ phân giải mili giây |
| `$time_local` | Thời điểm local theo định dạng Common Log Format |
| `$time_iso8601` | Thời điểm local theo định dạng ISO 8601 |
| `$msec` | Thời điểm hiện tại theo giây, có độ phân giải mili giây |

`$session_time` đo thời lượng session tới thời điểm ghi log. Nó không phải thời gian xử lý một message hoặc thời gian backend thực hiện một câu lệnh.

### 5.3. Byte theo hướng client

| Biến | Hướng dữ liệu |
| --- | --- |
| `$bytes_received` | Số byte Nginx nhận từ client |
| `$bytes_sent` | Số byte Nginx gửi tới client |

Ví dụ:

~~~text
bytes_received=4096
bytes_sent=8192
~~~

Trong ví dụ này, Nginx nhận 4 KiB từ phía client và gửi 8 KiB về phía client trong session. Đây là số liệu byte ở phía client của proxy, không phải tổng byte trên cả hai socket.

### 5.4. Byte và thời gian theo hướng upstream

| Biến | Ý nghĩa |
| --- | --- |
| `$upstream_addr` | Địa chỉ IP:cổng hoặc UNIX socket của upstream được chọn |
| `$upstream_bytes_sent` | Số byte Nginx gửi tới upstream |
| `$upstream_bytes_received` | Số byte Nginx nhận từ upstream |
| `$upstream_connect_time` | Thời gian thiết lập kết nối tới upstream |
| `$upstream_first_byte_time` | Thời gian nhận byte đầu tiên từ upstream |
| `$upstream_session_time` | Thời lượng session upstream |

Các biến thời gian upstream có độ phân giải mili giây và được biểu diễn bằng giây. Nếu trong quá trình proxy có nhiều upstream connection, các giá trị tương ứng có thể được phân tách bằng dấu phẩy theo thứ tự các địa chỉ upstream.

Không nhầm:

- `$bytes_received` với `$upstream_bytes_received`.
- `$bytes_sent` với `$upstream_bytes_sent`.
- `$session_time` với `$upstream_session_time`.

Hai nhóm byte đo ở hai phía khác nhau của Nginx; chúng không nhất thiết bằng nhau trong mọi tình huống vì có thể có dữ liệu điều khiển, lỗi, kết nối upstream không thành công hoặc session bị đóng giữa chừng.

## 6. Ý nghĩa của `$status` trong stream không giống HTTP

Trong HTTP access log, `$status` là HTTP response status như 200, 301, 404, 500. Trong stream, `$status` là trạng thái kết thúc của TCP/UDP session theo Nginx.

Các giá trị stream thường gặp:

| Giá trị | Ý nghĩa trong stream |
| ---: | --- |
| 200 | Session hoàn tất thành công |
| 400 | Dữ liệu client không phân tích được, ví dụ PROXY protocol header không hợp lệ |
| 403 | Truy cập bị từ chối, ví dụ địa chỉ client không được phép |
| 500 | Lỗi nội bộ |
| 502 | Bad Gateway, ví dụ không chọn được hoặc không kết nối được upstream |
| 503 | Service Unavailable, ví dụ bị giới hạn số kết nối |

Một dòng stream log có `status=200` chỉ nói rằng Nginx hoàn tất session theo trạng thái stream thành công. Nó **không chứng minh giao thức ứng dụng bên trong thành công**.

Ví dụ:

- Nginx chuyển một kết nối TCP tới cổng database, client và server trao đổi byte rồi đóng bình thường. Stream log có thể là 200 dù câu SQL bên trong bị database từ chối.
- Một phiên SSH được proxy qua TCP và kết thúc bình thường. Stream status 200 không nói người dùng xác thực SSH thành công hay thất bại.
- Nginx chuyển UDP DNS datagram và session kết thúc theo logic proxy. Stream status 200 không xác nhận câu trả lời DNS có `NOERROR`; muốn biết cần đọc DNS response bằng công cụ hiểu DNS hoặc telemetry của resolver.

Không dùng stream `$status` như metric HTTP 2xx/5xx hoặc metric kết quả nghiệp vụ.

## 7. Ví dụ log TCP proxy cho database

### 7.1. Cấu hình

Ví dụ Nginx nhận kết nối TCP ở cổng 3306 và chuyển tới nhóm database:

~~~nginx
stream {
    log_format tcp_session escape=json
        '{'
          '"time":"$time_iso8601",'
          '"client":"$remote_addr:$remote_port",'
          '"local":"$server_addr:$server_port",'
          '"protocol":"$protocol",'
          '"status":"$status",'
          '"session_time":"$session_time",'
          '"bytes_received":"$bytes_received",'
          '"bytes_sent":"$bytes_sent",'
          '"upstream":"$upstream_addr",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_session_time":"$upstream_session_time",'
          '"upstream_bytes_sent":"$upstream_bytes_sent",'
          '"upstream_bytes_received":"$upstream_bytes_received"'
        '}';

    upstream mysql_pool {
        server 10.0.0.11:3306;
        server 10.0.0.12:3306;
    }

    server {
        listen 3306;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass mysql_pool;

        access_log /var/log/nginx/mysql-stream.json tcp_session;
        error_log /var/log/nginx/mysql-stream-error.log warn;
    }
}
~~~

Ví dụ giả định Nginx có Stream module, các backend database có thể truy cập từ Nginx và đường dẫn log có quyền ghi phù hợp. Không đưa cổng database trực tiếp ra Internet chỉ để làm theo bài lab.

`escape=json` giúp escape ký tự để giá trị log an toàn hơn khi ghi trong JSON string. Ví dụ đặt tất cả biến trong dấu ngoặc kép để giá trị không xác định được ghi thành dấu gạch ngang mà vẫn giữ JSON hợp lệ.

### 7.2. Đọc một dòng log

~~~json
{
  "time": "2026-12-06T10:15:30+00:00",
  "client": "192.0.2.25:52144",
  "local": "10.0.0.5:3306",
  "protocol": "TCP",
  "status": "200",
  "session_time": "12.481",
  "bytes_received": "840",
  "bytes_sent": "1260",
  "upstream": "10.0.0.11:3306",
  "upstream_connect_time": "0.002",
  "upstream_session_time": "12.477",
  "upstream_bytes_sent": "840",
  "upstream_bytes_received": "1260"
}
~~~

Có thể rút ra:

- Client `192.0.2.25` kết nối tới cổng 3306 của Nginx.
- Nginx chọn backend `10.0.0.11:3306`.
- Thời gian thiết lập kết nối upstream khoảng 2 ms.
- Session kéo dài khoảng 12,5 giây.
- Nginx nhận 840 byte từ client và gửi 1.260 byte về client.
- Ở ví dụ đơn giản này, số byte gửi/nhận ở hai phía tương ứng nhau.

Không thể suy ra câu lệnh SQL, số hàng trả về, thời gian query hoặc database user chỉ từ những trường trên.

## 8. Ví dụ log UDP proxy cho DNS

### 8.1. Cấu hình UDP

~~~nginx
stream {
    log_format udp_session escape=json
        '{'
          '"time":"$time_iso8601",'
          '"client":"$remote_addr:$remote_port",'
          '"protocol":"$protocol",'
          '"status":"$status",'
          '"session_time":"$session_time",'
          '"bytes_received":"$bytes_received",'
          '"bytes_sent":"$bytes_sent",'
          '"upstream":"$upstream_addr",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_bytes_sent":"$upstream_bytes_sent",'
          '"upstream_bytes_received":"$upstream_bytes_received"'
        '}';

    upstream dns_pool {
        server 10.0.0.53:53;
        server 10.0.0.54:53;
    }

    server {
        listen 53 udp reuseport;
        proxy_pass dns_pool;
        proxy_timeout 5s;
        proxy_responses 1;

        access_log /var/log/nginx/dns-stream.json udp_session;
        error_log /var/log/nginx/dns-stream-error.log warn;
    }
}
~~~

Ví dụ giả định mỗi datagram client thường mong đợi một response datagram từ DNS upstream. Cấu hình `proxy_responses 1` là gợi ý số response để Nginx quản lý kết thúc UDP session; phải điều chỉnh nếu ứng dụng có kiểu trao đổi khác, chẳng hạn một request có thể sinh nhiều response.

### 8.2. Vì sao UDP vẫn có session log?

UDP không có TCP connection establishment hoặc FIN/RST. Nginx tạo session logic để liên kết datagram của client với upstream và theo dõi việc gửi/nhận response.

Với `listen ... udp`, tham số `reuseport` cần thiết nếu muốn datagram từ cùng địa chỉ IP và cổng nguồn của client được xử lý trong cùng một session theo cách Nginx quy định. `proxy_responses` và `proxy_timeout` ảnh hưởng việc session được giữ và kết thúc.

Các directive quan trọng:

| Directive | Vai trò |
| --- | --- |
| `listen 53 udp reuseport;` | Nhận UDP trên cổng 53 và cấu hình socket phù hợp cho session UDP |
| `proxy_timeout 5s;` | Giới hạn khoảng không có thao tác đọc/ghi tiếp theo; không phải deadline tổng của DNS query |
| `proxy_responses 1;` | Gợi ý Nginx chờ một response datagram cho mỗi client datagram |
| `proxy_requests N;` | Sau số client datagram đã chỉ định, bỏ binding session hiện tại để datagram tiếp theo mở session mới |

Nếu không giới hạn số response, session UDP có thể tồn tại cho tới khi timeout hoặc theo các điều kiện kết thúc khác. Vì vậy một dòng log UDP không nhất thiết tương ứng chính xác với một datagram; cần hiểu workload và cấu hình session.

### 8.3. Không đọc UDP log như packet capture

Một dòng log có thể tổng hợp nhiều datagram thuộc cùng session. Log không ghi payload DNS, transaction ID, QNAME, record type hay DNS RCODE.

Để điều tra nội dung DNS:

- Dùng log của DNS resolver nếu cần truy vấn và RCODE.
- Dùng công cụ packet capture trong môi trường được phép để kiểm tra packet.
- Dùng metric DNS như query rate, latency, NXDOMAIN, SERVFAIL và timeout.
- Ghép thông tin thời gian, client, upstream và session để đối chiếu.

Không ghi payload có thể chứa dữ liệu nhạy cảm vào log stream đại trà chỉ để tìm nguyên nhân.

## 9. Khác biệt quan trọng với HTTP access log

### 9.1. Ví dụ HTTP log

Trong context `http`, một format phổ biến có thể là:

~~~nginx
http {
    log_format http_access
        '$remote_addr - [$time_local] '
        '"$request" $status $body_bytes_sent '
        'request_time=$request_time';

    access_log /var/log/nginx/http-access.log http_access;
}
~~~

Các trường HTTP giúp biết request line, URI, HTTP status và thời gian xử lý request. Một kết nối HTTP keepalive có thể sinh nhiều dòng access log.

### 9.2. Ví dụ stream log

~~~nginx
stream {
    log_format stream_access
        '$remote_addr:$remote_port '
        '$protocol status=$status '
        'sent=$bytes_sent received=$bytes_received '
        'session_time=$session_time '
        'upstream=$upstream_addr';

    access_log /var/log/nginx/stream-access.log stream_access;
}
~~~

Stream log tập trung vào session, transport protocol, byte, thời lượng và upstream. Không có `$request`, URI hay HTTP status vì stream proxy không phân tích HTTP request.

### 9.3. Một số biến cùng tên nhưng không cùng ngữ nghĩa

| Tên biến | Trong HTTP | Trong stream |
| --- | --- | --- |
| `$status` | HTTP response status | Trạng thái stream session |
| `$bytes_sent` | Byte gửi tới HTTP client theo log module | Byte gửi tới stream client |
| `$remote_addr` | Địa chỉ client HTTP | Địa chỉ client TCP/UDP |
| `$request_time` | Thời gian xử lý HTTP request | Không có trong stream core |
| `$session_time` | Không phải biến HTTP access log chuẩn | Thời lượng stream session |
| `$upstream_status` | HTTP status upstream | Không phải biến stream upstream |
| `$upstream_session_time` | Không phải biến HTTP upstream chuẩn | Thời lượng session upstream |

Không nên tái sử dụng cùng một dashboard query cho cả hai loại log mà không chuẩn hóa lại tên và ý nghĩa field.

## 10. Ghi log có buffer, gzip và điều kiện

### 10.1. Buffer log

Với hệ thống nhiều session ngắn, có thể giảm số lần ghi đĩa bằng buffer:

~~~nginx
stream {
    log_format stream_basic
        '$remote_addr $protocol $status '
        '$bytes_sent $bytes_received $session_time';

    access_log /var/log/nginx/stream-access.log
        stream_basic buffer=32k flush=5s;
}
~~~

Khi bật buffer, dữ liệu được ghi khi buffer đầy, khi hết thời gian `flush` hoặc khi worker đóng/reopen log. Do đó log có thể xuất hiện trễ vài giây; khi kiểm tra sự cố cần tính đến độ trễ này.

### 10.2. Gzip log

~~~nginx
access_log /var/log/nginx/stream-access.log.gz
    stream_basic gzip flush=5m;
~~~

Gzip cần Nginx được build với thư viện zlib. Nén giúp giảm dung lượng lưu trữ nhưng tiêu tốn CPU. Cân nhắc throughput log, mức nén và năng lực máy trước khi bật.

### 10.3. Ghi log có điều kiện

`access_log` hỗ trợ tham số `if` để bỏ qua session khi biểu thức là `0` hoặc chuỗi rỗng. Ví dụ có thể dùng `map` trong context `stream` để tạo biến điều kiện:

~~~nginx
stream {
    map $status $log_stream {
        200     0;
        default 1;
    }

    log_format stream_errors
        '$remote_addr $protocol status=$status '
        'upstream=$upstream_addr session_time=$session_time';

    access_log /var/log/nginx/stream-errors.log
        stream_errors if=$log_stream;
}
~~~

Ví dụ trên chỉ ghi session có status khác 200. Tuy nhiên, status 200 không đồng nghĩa ứng dụng thành công; nếu mục tiêu là theo dõi toàn bộ traffic hoặc điều tra sự cố, thường nên giữ log tổng hợp và lọc ở hệ thống phân tích thay vì loại bỏ session thành công ngay tại Nginx.

## 11. TLS và PROXY protocol trong stream log

### 11.1. TLS termination ở stream

Stream có thể kết thúc TLS ngay trên Nginx:

~~~nginx
stream {
    log_format tls_stream
        '$remote_addr:$remote_port '
        'protocol=$protocol status=$status '
        'sni="$ssl_server_name" '
        'tls="$ssl_protocol" cipher="$ssl_cipher" '
        'reused="$ssl_session_reused" '
        'upstream="$upstream_addr" '
        'session_time=$session_time';

    server {
        listen 443 ssl;
        ssl_certificate /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/privkey.pem;

        proxy_pass 10.0.0.20:8443;
        proxy_ssl on;
        proxy_ssl_server_name on;
        proxy_ssl_name backend.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;

        access_log /var/log/nginx/tls-stream.log tls_stream;
    }
}
~~~

Các biến TLS trong stream như `$ssl_server_name`, `$ssl_protocol`, `$ssl_cipher` và `$ssl_session_reused` giúp quan sát phiên TLS phía client khi Nginx thực hiện TLS termination. Nếu Nginx chỉ TCP passthrough và không giải mã TLS, các thông tin TLS có thể không khả dụng, trừ một số metadata có thể đọc ở preread như SNI qua `ssl_preread`.

Nếu dùng `proxy_ssl on` để thiết lập TLS tới upstream, xác minh chứng chỉ upstream vẫn cần được cấu hình rõ ràng. TLS phía client và TLS phía upstream là hai chặng riêng.

### 11.2. PROXY protocol và địa chỉ client gốc

Nếu Nginx đứng sau load balancer gửi PROXY protocol, cần khai báo:

~~~nginx
server {
    listen 3306 proxy_protocol;
    proxy_pass mysql_pool;
}
~~~

Khi đó `$proxy_protocol_addr` và `$proxy_protocol_port` có thể ghi địa chỉ/cổng client do load balancer cung cấp. Nếu không bật tham số `proxy_protocol` ở `listen`, không được giả định các biến này có giá trị.

Chỉ tin PROXY protocol trên listener được bảo vệ bởi mạng tin cậy hoặc giới hạn nguồn gửi. Nếu mở listener cho client tùy ý nhưng vẫn bật PROXY protocol, client có thể giả mạo metadata địa chỉ nguồn.

## 12. Đọc log để chẩn đoán

### 12.1. Upstream không kết nối được

Ví dụ:

~~~text
protocol=TCP status=502 upstream=10.0.0.12:3306
upstream_connect_time=-
session_time=0.004
~~~

Khả năng:

- Backend không lắng nghe cổng.
- Firewall hoặc route chặn kết nối.
- DNS upstream không phân giải được.
- Không chọn được peer khả dụng.
- Kết nối bị từ chối hoặc timeout.

Đối chiếu error log để biết nguyên nhân cụ thể. Stream access log cung cấp kết quả tổng hợp, không thay thế error log.

### 12.2. Kết nối bị từ chối bởi policy hoặc giới hạn

Ví dụ status:

- `403`: kiểm tra `allow`/`deny` hoặc chính sách truy cập stream.
- `503`: kiểm tra `limit_conn` và giới hạn số kết nối.

Đừng coi 403/503 trong stream log là HTTP response từ ứng dụng; đây là trạng thái xử lý stream session.

### 12.3. Session có thời lượng rất ngắn

~~~text
protocol=TCP status=200 session_time=0.002
bytes_received=0 bytes_sent=0 upstream=10.0.0.12:5432
~~~

Có thể client mở kết nối rồi đóng ngay, health probe không gửi payload, ứng dụng lỗi khi khởi tạo hoặc backend đóng sớm. Cần đối chiếu error log, metric của backend và log ứng dụng.

### 12.4. Session kéo dài bất thường

~~~text
protocol=TCP status=200 session_time=86400
bytes_received=250 bytes_sent=180
~~~

Session kéo dài một ngày có thể là kết nối hợp lệ của database, tunnel hoặc giao thức lâu dài. Không tự kết luận rò rỉ kết nối chỉ từ thời lượng. So sánh với thiết kế ứng dụng, heartbeat, timeout và số session đồng thời.

### 12.5. Upstream time lớn

Nếu `$upstream_connect_time` lớn, kiểm tra TCP handshake, network path, DNS và khả năng nhận kết nối của backend. Nếu connect time thấp nhưng session time dài, đó có thể chỉ là kết nối được duy trì lâu chứ không phải backend chậm xử lý.

Với stream proxy, không có `$upstream_response_time` theo nghĩa HTTP request/response. Hãy dùng các biến upstream dành riêng cho stream như `$upstream_connect_time`, `$upstream_first_byte_time` và `$upstream_session_time`.

## 13. Access log và error log trả lời hai câu hỏi khác nhau

| Loại log | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Stream access log | Session đã kết thúc ra sao? | Client, protocol, status, byte, thời lượng, upstream |
| Error log | Vì sao Nginx gặp lỗi? | Connect refused, timeout, invalid PROXY header, permission denied |
| Backend log | Ứng dụng/giao thức xử lý điều gì? | Database authentication, DNS RCODE, SSH auth, lỗi ứng dụng |
| Network telemetry | Mạng có bất thường gì? | Packet loss, retransmission, RTT, socket backlog |

Ví dụ access log có `status=502` chỉ cho biết Nginx không thiết lập/chuyển tiếp session thành công. Error log có thể cho biết `connect() failed (111: Connection refused) while connecting to upstream`. Backend log giúp xác định service có nhận được kết nối hay không.

Không bật error log ở mức quá chi tiết trong thời gian dài mà không đánh giá log volume và tác động hiệu năng. Chọn mức log theo mục tiêu chẩn đoán và chính sách vận hành.

## 14. Rotation và quản lý vòng đời file log

Stream access log có thể được ghi liên tục; cần cấu hình log rotation ở hệ điều hành hoặc hệ thống quản lý log.

Quy trình điển hình:

1. Tạo file log mới và đặt quyền/owner phù hợp.
2. Gửi tín hiệu reopen log cho Nginx master theo cơ chế của hệ thống.
3. Worker mở file mới và tiếp tục ghi.
4. Nén/lưu trữ file cũ sau khi không còn được tiến trình ghi.
5. Áp dụng thời gian lưu và chính sách xóa theo dung lượng.

Trên hệ thống Linux dùng logrotate, cấu hình cần tương thích với user chạy Nginx và cách dịch vụ nhận tín hiệu reopen. Không xóa file log đang mở bằng cách xóa trực tiếp rồi nghĩ Nginx sẽ tự tạo lại đúng cách; tiến trình có thể tiếp tục ghi vào file descriptor cũ.

Nếu ghi log ra syslog hoặc nền tảng tập trung, cần theo dõi queue, backpressure, mất log khi collector ngừng hoạt động và quyền truy cập dữ liệu.

## 15. Các lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Khai báo `log_format` trong `http` rồi dùng trong `stream` | Sai context hoặc format không tồn tại trong stream | Khai báo `log_format` bên trong `stream` |
| Đặt `stream { }` bên trong `http { }` | Nginx không chấp nhận context | Đặt stream ở cấp main |
| Quên `access_log` | Không có stream access log vì mặc định là off | Khai báo `access_log` tại stream/server |
| Dùng `$request_time` hoặc `$request_uri` | Biến HTTP không tồn tại trong stream | Dùng `$session_time`, `$protocol`, byte và upstream variables |
| Nghĩ `$status=200` nghĩa ứng dụng thành công | Bỏ sót lỗi bên trong giao thức TCP/UDP | Dùng metric/log của ứng dụng hoặc protocol-aware collector |
| Nghĩ một dòng UDP log là một packet | Đếm sai số truy vấn/datagram | Hiểu session UDP, `proxy_responses`, `proxy_requests`, `proxy_timeout` |
| Mong log xuất hiện ngay khi session còn mở | Nhầm thời điểm ghi session log | Theo dõi active connection bằng metric; log được ghi khi session kết thúc |
| Dùng `$upstream_response_time` trong stream | Biến HTTP không tồn tại | Dùng `$upstream_connect_time`, `$upstream_first_byte_time`, `$upstream_session_time` |
| Không log `$upstream_addr` | Khó xác định peer đã được chọn | Bổ sung upstream address |
| Ghi toàn bộ payload vào log | Lộ dữ liệu nhạy cảm, tăng dung lượng và CPU | Chỉ ghi metadata cần thiết; dùng công cụ chuyên dụng có kiểm soát khi cần phân tích payload |

## 16. Thực hành kiểm tra stream log

### 16.1. Chuẩn bị TCP echo backend

Giả sử có TCP echo server trong lab tại `127.0.0.1:9000`. Nginx nhận ở cổng `9001`:

~~~nginx
stream {
    log_format lab_stream
        '$time_iso8601 '
        'client=$remote_addr:$remote_port '
        'protocol=$protocol status=$status '
        'received=$bytes_received sent=$bytes_sent '
        'session_time=$session_time '
        'upstream=$upstream_addr '
        'connect=$upstream_connect_time '
        'upstream_received=$upstream_bytes_received '
        'upstream_sent=$upstream_bytes_sent';

    upstream echo_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 127.0.0.1:9001;
        proxy_pass echo_backend;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;
        access_log /var/log/nginx/lab-stream.log lab_stream;
    }
}
~~~

Đây là ví dụ lab. Khối `stream` phải được đặt ở cấp main trong cấu hình Nginx. Echo backend phải chạy trước khi kiểm tra.

### 16.2. Gửi dữ liệu và đóng kết nối

Có thể dùng `nc`:

~~~bash
nc 127.0.0.1 9001
~~~

Nhập một vài dòng, quan sát dữ liệu echo, rồi đóng client. Sau khi session kết thúc, kiểm tra:

~~~bash
tail -n 20 /var/log/nginx/lab-stream.log
tail -n 50 /var/log/nginx/error.log
~~~

Đối chiếu số byte gửi/nhận, địa chỉ upstream, thời lượng session và status. Nếu log chưa xuất hiện khi client còn mở, đó là hành vi dự kiến của session logging.

### 16.3. Thử upstream không khả dụng

Đổi upstream sang một cổng không có service lắng nghe trong lab, ví dụ `127.0.0.1:9009`, kiểm tra cấu hình và mở kết nối tới Nginx. Quan sát:

- Stream access log có thể ghi status `502`.
- `$upstream_addr` cho biết peer được thử.
- Error log có thể nêu `connection refused` hoặc lỗi kết nối tương ứng.

Khôi phục upstream sau khi thử nghiệm. Không thay cấu hình của listener production để thực hiện bài này.

### 16.4. Thử UDP session

Với DNS lab, dùng listener UDP riêng và một DNS server lab. Gửi truy vấn bằng `dig` tới Nginx:

~~~bash
dig @127.0.0.1 -p 5353 example.test A
~~~

Sau truy vấn, kiểm tra stream access log và đối chiếu với log DNS server. Một dòng log có thể tổng hợp session UDP chứ không đại diện cho toàn bộ nội dung DNS; không dùng số dòng log làm số truy vấn nếu chưa hiểu cách session được gom.

## 17. Bài tập áp dụng và lời giải

### Bài 1 — Biến nào dùng cho TCP session?

Một người vận hành viết:

~~~nginx
log_format stream_bad '$request $status $request_time $upstream_response_time';
~~~

**Đáp án:** sai vì `$request`, `$request_time` và `$upstream_response_time` thuộc HTTP context. Với stream, dùng `$protocol`, `$status`, `$session_time`, `$upstream_addr`, `$upstream_connect_time` và `$upstream_session_time`.

### Bài 2 — Stream status 200 có nghĩa gì?

Một kết nối TCP tới database có log `status=200`, nhưng người dùng báo câu SQL bị từ chối.

**Đáp án:** stream status 200 chỉ cho biết session transport hoàn tất thành công theo Nginx. Nginx không hiểu SQL và không thể kết luận query thành công. Cần xem database log hoặc metric của ứng dụng.

### Bài 3 — Vì sao chưa có dòng log?

Một kết nối SSH đã mở 40 phút. File stream access log chưa có dòng tương ứng.

**Đáp án:** stream access log được ghi khi session kết thúc. Kết nối vẫn mở nên chưa có dòng tổng kết. Dùng metric active connections hoặc công cụ giám sát khác để theo dõi session đang chạy.

### Bài 4 — Đọc chiều byte

Log có:

~~~text
bytes_received=1000
bytes_sent=4000
upstream_bytes_sent=1000
upstream_bytes_received=4000
~~~

**Đáp án:** Nginx nhận 1.000 byte từ client và gửi 1.000 byte tới upstream; Nginx nhận 4.000 byte từ upstream và gửi 4.000 byte tới client. Đây là một luồng request/response có số byte tương ứng ở hai phía.

### Bài 5 — Vì sao UDP có nhiều datagram nhưng chỉ một dòng log?

Client gửi nhiều datagram từ cùng địa chỉ/cổng nguồn trong một khoảng thời gian và Nginx gom chúng vào cùng session.

**Đáp án:** UDP không có TCP connection; Nginx quản lý session logic. `reuseport`, `proxy_requests`, `proxy_responses` và `proxy_timeout` ảnh hưởng việc gắn datagram và kết thúc session. Stream log ghi tổng kết session, không ghi từng packet.

### Bài 6 — HTTP 404 và stream status 404 có giống nhau?

Một người vận hành thấy `status=404` trong HTTP log và mong stream log cũng dùng 404 để báo upstream không tồn tại.

**Đáp án:** không. HTTP `$status` là HTTP response code. Stream `$status` dùng bộ trạng thái session riêng, thường gồm 200, 400, 403, 500, 502 và 503. Không diễn giải stream status theo bảng HTTP.

### Bài 7 — Thời gian upstream connect thấp nhưng session time cao

Log ghi `upstream_connect_time=0.003` và `upstream_session_time=3600.000`.

**Đáp án:** Nginx thiết lập kết nối upstream nhanh, sau đó session được duy trì khoảng một giờ. Điều này không chứng minh backend xử lý chậm; có thể là kết nối lâu dài hợp lệ. Cần xem byte, heartbeat, số session và thiết kế ứng dụng.

### Bài 8 — Tại sao không thấy `$upstream_response_time`?

Một format stream sử dụng `$upstream_response_time` và Nginx báo unknown variable.

**Đáp án:** đây là biến HTTP upstream, không phải stream upstream variable. Dùng `$upstream_connect_time`, `$upstream_first_byte_time` và `$upstream_session_time`.

## 18. Checklist thiết kế stream access log

- [ ] Xác nhận Stream module được build hoặc load.
- [ ] Đặt `stream { }` ở cấp main, tách khỏi `http { }`.
- [ ] Khai báo `log_format` trong context `stream`.
- [ ] Bật `access_log` ở context `stream` hoặc `server`.
- [ ] Ghi client, local listener, protocol và upstream address.
- [ ] Ghi `$status`, `$session_time`, `$bytes_received` và `$bytes_sent`.
- [ ] Bổ sung upstream byte/time khi cần chẩn đoán.
- [ ] Hiểu session UDP và các tham số `reuseport`, `proxy_requests`, `proxy_responses`, `proxy_timeout`.
- [ ] Không dùng biến HTTP trong stream log format.
- [ ] Không diễn giải stream status 200 như kết quả nghiệp vụ.
- [ ] Kết hợp access log với error log, backend log và network metrics.
- [ ] Có rotation, retention, phân quyền và bảo vệ dữ liệu log.

## 19. Kết luận

Stream access log của Nginx ghi **kết quả một TCP/UDP session**, còn HTTP access log ghi **kết quả một HTTP request**. Stream log phù hợp để theo dõi client, protocol, status session, byte, thời lượng và upstream. Nó không phân tích nội dung giao thức ứng dụng và thường chỉ xuất hiện sau khi session kết thúc.

Khi vận hành, hãy dùng `log_format` và `access_log` trong đúng context `stream`, chọn các biến stream như `$protocol`, `$status`, `$session_time`, `$bytes_received`, `$bytes_sent` và nhóm `$upstream_*`. Với UDP, hiểu session logic và cách datagram được gom trước khi tính số dòng log hoặc số truy vấn. Cuối cùng, kết hợp stream access log với error log, backend telemetry và network metrics để xác định lỗi ở đúng tầng.

**Stream log trả lời câu hỏi “phiên kết nối đã diễn ra thế nào ở góc nhìn Nginx”; log của ứng dụng mới trả lời “giao thức hoặc nghiệp vụ bên trong đã làm gì”.**

## 20. Tài liệu tham khảo

- [Nginx — Module ngx_stream_log_module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html): `log_format`, `access_log`, buffer, gzip và conditional logging.
- [Nginx — Module ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html): context stream, TCP/UDP listener, biến `$status`, `$protocol`, byte và session time.
- [Nginx — Module ngx_stream_upstream_module](https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html): upstream address, byte counters và thời gian kết nối/session.
- [Nginx — Module ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html): TCP/UDP proxy, `proxy_timeout`, `proxy_requests` và `proxy_responses`.
- [Nginx — Module ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): đối chiếu HTTP request access logging.
- [Nginx — How Nginx processes a TCP/UDP session](https://nginx.org/en/docs/stream/stream_processing.html): các phase xử lý session và giai đoạn log.
