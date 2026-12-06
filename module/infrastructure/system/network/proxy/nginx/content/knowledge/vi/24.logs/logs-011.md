# Đưa log ra stdout/stderr trong container

## 1. Vì sao container nên ghi log ra stdout và stderr?

Khi Nginx chạy trên máy chủ truyền thống, log thường được ghi vào file như /var/log/nginx/access.log và /var/log/nginx/error.log. Người vận hành đọc file, cấu hình logrotate và chuyển log tới hệ thống tập trung.

Trong container, cách vận hành thường khác. Container runtime và nền tảng điều phối đã có cơ chế thu thập output của process chính. Khi Nginx ghi:

- **Access log ra stdout:** runtime có thể thu thập request, response status, latency và thông tin upstream.
- **Error log ra stderr:** runtime có thể thu thập cảnh báo, lỗi cấu hình, lỗi kết nối và sự cố xử lý.
- **Một dòng log cho mỗi sự kiện:** hệ thống thu thập có thể tách, gắn metadata container/pod và chuyển tiếp tới nơi lưu trữ, tìm kiếm hoặc cảnh báo.

~~~mermaid
flowchart LR
    N["Nginx master/worker"] -->|access log| O["stdout"]
    N -->|error log| E["stderr"]
    O --> R["Container runtime"]
    E --> R
    R --> K["Node log files / logging driver"]
    K --> A["Fluent Bit / agent / collector"]
    A --> S["Central log platform"]
    S --> Q["Search, dashboard, alert"]
~~~

Nginx không cần biết hệ thống lưu trữ log cuối cùng là Docker logging driver, Kubernetes node agent, journald hay nền tảng log tập trung. Nginx chỉ ghi vào hai luồng chuẩn; runtime và collector chịu trách nhiệm vận chuyển và lưu trữ.

Bài học thuộc chương **Nhật ký** của mô-đun **NETWORK_PROXY_NGINX**. Mô-đun thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích stdout và stderr trong process/container.
2. Cấu hình Nginx gửi access log ra stdout và error log ra stderr.
3. Phân biệt access log với error log và chọn mức log phù hợp.
4. Hiểu vai trò của foreground process, PID 1 và container runtime.
5. Đọc log bằng Docker CLI và Kubernetes CLI.
6. Thiết kế log JSON một dòng để collector phân tích.
7. Dùng request ID để liên kết Nginx log với backend log.
8. Tránh ghi token, cookie, query string và dữ liệu nhạy cảm.
9. Hiểu buffering, inheritance, health-check noise và log rotation.
10. Xây dựng và kiểm tra một Nginx container chỉ ghi log qua stdout/stderr.

## 2. stdout và stderr là gì?

Trên Unix/Linux, mỗi process thường có ba file descriptor chuẩn:

| File descriptor | Tên | Mục đích |
| ---: | --- | --- |
| 0 | stdin | Dữ liệu đầu vào |
| 1 | stdout | Output thông thường |
| 2 | stderr | Thông báo lỗi và chẩn đoán |

Khi container khởi chạy process chính, runtime kết nối stdout/stderr của process với cơ chế thu thập log của container. Runtime có thể lưu các luồng này vào file trên node, chuyển tới logging driver hoặc gửi tiếp qua agent.

### 2.1. Vì sao tách access và error log?

Access log ghi nhận một request đã được xử lý:

- Client address.
- Host, method, URI và protocol.
- HTTP status.
- Bytes sent.
- Request duration.
- Upstream address, status và response time.

Error log ghi nhận sự kiện vận hành hoặc lỗi:

- Cấu hình không hợp lệ.
- Không mở được file hoặc socket.
- Upstream không kết nối được.
- Upstream timeout.
- TLS handshake thất bại.
- Worker hoặc module gặp lỗi.
- Cảnh báo về tài nguyên và hoạt động nội bộ.

Tách hai luồng giúp collector phân loại dễ hơn. Access log thường có volume lớn, còn error log thường được ưu tiên để cảnh báo và điều tra.

### 2.2. stdout/stderr không phải nơi lưu trữ bền vững

Hai luồng chuẩn là giao diện xuất dữ liệu từ process. Chúng không tự bảo đảm:

- Log được lưu vĩnh viễn.
- Log không bị mất khi node đầy đĩa.
- Log có thể tìm kiếm theo request ID.
- Log được mã hóa hoặc phân quyền đúng.
- Log được giữ đủ lâu theo chính sách.
- Log có bản sao ở nhiều vùng hoặc cluster.

Runtime và hệ thống logging cần được cấu hình retention, rotation, access control, capacity và forwarding. Nếu collector ngừng hoạt động hoặc logging driver bị nghẽn, cần có policy rõ về backpressure và khả năng mất log.

## 3. Cấu hình Nginx ghi access log ra stdout

Directive **access_log** chỉ định đích, format và tùy chọn ghi access log. Nó có thể được đặt trong http, server, location, if in location và limit_except context.

Cấu hình cơ bản:

~~~nginx
http {
    log_format main
        '$remote_addr - $remote_user [$time_local] '
        '"$request" $status $body_bytes_sent '
        '"$http_referer" "$http_user_agent"';

    access_log /dev/stdout main;
}
~~~

Trong Linux container, /dev/stdout đại diện cho standard output của process. Nginx ghi từng access log entry vào luồng này; container runtime thu thập nó.

### 3.1. Format là tên của log_format

Directive log_format định nghĩa format trong http context:

~~~nginx
log_format main '$remote_addr $status $request_time';
~~~

Directive access_log tham chiếu tên format:

~~~nginx
access_log /dev/stdout main;
~~~

Không đặt log_format trong server hoặc location. Nếu một access_log dùng format không tồn tại, Nginx sẽ không khởi động được.

### 3.2. Có thể ghi access log vào nhiều đích

Nginx cho phép nhiều access_log directives ở cùng context:

~~~nginx
access_log /dev/stdout main;
access_log /var/log/nginx/access-audit.log main;
~~~

Cách này ghi cùng request vào hai nơi. Trong container, chỉ thêm file log nếu có nhu cầu rõ, volume bền vững và quy trình rotation/collector tương ứng. Nếu không, ghi một luồng ra stdout sẽ đơn giản hơn.

### 3.3. Tắt access log cho một location

Ví dụ health check được gọi liên tục:

~~~nginx
location = /healthz {
    access_log off;
    default_type text/plain;
    return 200 "ok\n";
}
~~~

Directive access_log off tắt access logging tại context đó. Điều này giảm noise từ probe, nhưng cũng làm mất bằng chứng request ở access log. Nếu cần audit health check, hãy dùng một format riêng hoặc giữ log thay vì tắt hoàn toàn.

## 4. Cấu hình Nginx ghi error log ra stderr

Directive **error_log** xác định đích và mức độ log. Có thể đặt trong main, http, server, location, mail hoặc stream context tùy module.

Cấu hình:

~~~nginx
error_log stderr warn;
~~~

Trong đó:

- stderr là đích standard error được Nginx hỗ trợ.
- warn là mức log tối thiểu; các thông báo warn và nghiêm trọng hơn được ghi.
- Nếu bỏ level, mặc định là error.

Có thể dùng đường dẫn thiết bị:

~~~nginx
error_log /dev/stderr warn;
~~~

Cả hai cách thường gặp trong Linux container. Dùng một cách nhất quán trong cấu hình.

### 4.1. Các mức error log

Nginx hỗ trợ các mức sau, từ ít nghiêm trọng tới nghiêm trọng:

| Level | Ý nghĩa |
| --- | --- |
| debug | Thông tin chi tiết phục vụ debug |
| info | Thông tin vận hành |
| notice | Sự kiện đáng chú ý |
| warn | Cảnh báo |
| error | Lỗi |
| crit | Lỗi nghiêm trọng |
| alert | Cần hành động ngay |
| emerg | Hệ thống không thể tiếp tục hoạt động bình thường |

Nếu cấu hình level là warn, Nginx ghi warn và các mức nghiêm trọng hơn như error, crit, alert, emerg. Nó không ghi các thông báo info hoặc debug.

Mức mặc định là error. Với container production, warn thường là điểm khởi đầu phù hợp để có thêm cảnh báo mà không bật debug quá rộng.

### 4.2. Debug log cần kiểm soát

Debug log có thể rất lớn và chứa nhiều chi tiết về request, kết nối và hoạt động nội bộ. Để sử dụng debug log, binary Nginx phải được build với **--with-debug**. Có thể giới hạn debug theo địa chỉ client bằng debug_connection trong events context.

Không bật debug cho toàn bộ traffic production trong thời gian dài. Dữ liệu debug có thể chứa URI, header và thông tin nhạy cảm; volume cao cũng có thể làm tăng CPU, I/O và chi phí lưu trữ.

### 4.3. Error log không có format tùy biến như access log

Nginx cho phép định nghĩa log_format cho access log. Error log có format do Nginx quản lý; không thể dùng log_format để biến error log thành JSON theo cùng cách.

Vì vậy, pipeline có thể nhận:

- Access log JSON trên stdout.
- Error log dạng văn bản trên stderr.

Collector cần phân biệt hai luồng hoặc parser tương ứng. Không giả định cả hai luồng đều là JSON chỉ vì access log đã dùng format JSON.

## 5. Cấu hình tối thiểu cho container

Một cấu hình đầy đủ:

~~~nginx
worker_processes auto;
pid /tmp/nginx.pid;

error_log stderr warn;

events {
    worker_connections 1024;
}

http {
    log_format main
        '$time_iso8601 '
        'client=$remote_addr '
        'host=$host '
        'request="$request" '
        'status=$status '
        'request_time=$request_time';

    access_log /dev/stdout main;

    server {
        listen 8080;
        server_name _;

        location / {
            default_type text/plain;
            return 200 "Nginx container is running\n";
        }
    }
}
~~~

Cấu hình này gửi access log ra stdout và error log ra stderr. Nginx chạy ở foreground bằng command:

~~~bash
nginx -g 'daemon off;'
~~~

Trong official Nginx Docker image, command mặc định thường đã chạy Nginx ở foreground. Khi dùng image hoặc entrypoint tùy chỉnh, hãy kiểm tra process command thực tế.

### 5.1. Vì sao cần daemon off?

Nếu Nginx daemonize rồi thoát khỏi process khởi chạy, container runtime có thể thấy process chính kết thúc và dừng container. Chạy foreground giúp Nginx master process tiếp tục là process chính của container.

Nếu entrypoint dùng shell script, cần chuyển quyền điều khiển bằng exec để Nginx nhận tín hiệu từ runtime. Một wrapper giữ shell làm PID 1 và không forward signal đúng cách có thể khiến shutdown/reload không như mong muốn.

### 5.2. PID 1 và tín hiệu dừng

Container runtime gửi tín hiệu tới process chính khi stop hoặc terminate container. Nginx cần nhận được tín hiệu để dừng hoặc drain worker theo policy.

Kiểm tra:

~~~bash
ps -ef
cat /proc/1/cmdline
~~~

Trong container, PID 1 nên là Nginx master hoặc entrypoint đã exec sang Nginx. Nếu dùng init process hoặc supervisor, hãy hiểu cách nó forward SIGTERM/SIGQUIT và chờ child process kết thúc.

### 5.3. Không ghi log vào file rồi chờ runtime tự thu thập

Nếu cấu hình vẫn là:

~~~nginx
access_log /var/log/nginx/access.log;
error_log /var/log/nginx/error.log;
~~~

thì log sẽ được ghi vào file trong filesystem container, trừ khi đường dẫn đó được nối tới stdout/stderr bằng symlink hoặc cơ chế khác. Docker logs và kubectl logs chỉ đọc output mà runtime thu thập, không tự quét mọi file trong container.

Có thể dùng symlink:

~~~text
/var/log/nginx/access.log -> /dev/stdout
/var/log/nginx/error.log  -> /dev/stderr
~~~

Một số phiên bản official Nginx Docker image đã cấu hình các symlink này. Custom image hoặc image của nhà cung cấp khác có thể không có. Hãy kiểm tra filesystem và cấu hình thực tế, không suy luận chỉ từ tên image.

## 6. Official Nginx Docker image và symlink log

Official Nginx Docker image thường cấu hình:

- /var/log/nginx/access.log trỏ tới /dev/stdout.
- /var/log/nginx/error.log trỏ tới /dev/stderr.
- Nginx chạy foreground bằng daemon off.

Do đó, nếu giữ cấu hình mặc định của image, access/error log thường đã xuất hiện trong Docker logs mà không cần thay đường dẫn log.

Kiểm tra bên trong container:

~~~bash
docker exec nginx-lab ls -l /var/log/nginx
~~~

Hoặc:

~~~bash
docker exec nginx-lab readlink -f /var/log/nginx/access.log
docker exec nginx-lab readlink -f /var/log/nginx/error.log
~~~

Tên container ở ví dụ là nginx-lab. Thay bằng tên thực tế.

Nếu symlink không tồn tại, có thể cấu hình trực tiếp access_log /dev/stdout và error_log stderr trong nginx.conf. Tránh vừa ghi trực tiếp stdout vừa tạo thêm một đường log khác không cần thiết, vì có thể gây log trùng.

## 7. Log JSON một dòng để collector phân tích

Text log dễ đọc với con người nhưng khó phân tích nhất quán khi field chứa dấu cách hoặc ký tự đặc biệt. JSON Lines (mỗi event là một JSON object trên một dòng) phù hợp với collector và hệ thống truy vấn.

### 7.1. Khai báo log_format JSON

~~~nginx
http {
    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"client_ip":"$remote_addr",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"protocol":"$server_protocol",'
          '"status":$status,'
          '"bytes_sent":$bytes_sent,'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /dev/stdout access_json;
}
~~~

Tùy chọn escape=json giúp escape ký tự đặc biệt trong giá trị biến để tạo JSON hợp lệ. Nó được hỗ trợ từ Nginx 1.11.8. Biến $request_id có từ Nginx 1.11.0. Nếu dùng bản cũ hơn, kiểm tra tài liệu version và cân nhắc format text tương thích.

### 7.2. Vì sao dùng $uri thay cho $request_uri?

- $uri là URI hiện tại đã chuẩn hóa và không bao gồm query string.
- $request_uri là URI gốc, thường bao gồm query string.
- $request chứa request line và có thể gồm query string.

Query string có thể chứa access token, reset token, email, mã định danh hoặc dữ liệu cá nhân. Nếu log $request hoặc $request_uri mà không lọc, những dữ liệu này có thể được sao chép vào hệ thống log tập trung.

Dùng $uri giảm nguy cơ log query string nhưng không loại bỏ mọi dữ liệu nhạy cảm: path cũng có thể chứa user ID, email hoặc secret. Hãy thiết kế URL không chứa credential và đánh giá các route thực tế.

### 7.3. Chọn field có ích cho vận hành

| Field | Câu hỏi có thể trả lời |
| --- | --- |
| time | Request xảy ra lúc nào? |
| request_id | Ghép request giữa Nginx và backend bằng mã nào? |
| client_ip | Nguồn client mà Nginx đã xác định là gì? |
| host | Virtual host nào xử lý request? |
| method, uri | Client gọi endpoint nào? |
| protocol | Request dùng HTTP/1.1, HTTP/2 hay protocol khác? |
| status | Client nhận status nào? |
| bytes_sent | Response gửi bao nhiêu byte? |
| request_time | Nginx xử lý request trong bao lâu? |
| upstream_addr | Nginx đã gọi backend nào? |
| upstream_status | Backend trả status nào? |
| upstream_response_time | Backend mất bao lâu để trả response? |

Không phải log nào cũng cần mọi field. Chọn field dựa trên câu hỏi vận hành, yêu cầu audit, privacy và chi phí lưu trữ.

### 7.4. Upstream retry có thể tạo nhiều giá trị

Các biến như $upstream_addr, $upstream_status và $upstream_response_time có thể chứa nhiều giá trị khi Nginx retry hoặc chuyển qua nhiều upstream group. Chúng không phải lúc nào cũng là một hostname và một thời gian đơn lẻ.

Khi phân tích, hãy giữ nguyên chuỗi và hiểu semantics của upstream module. Không ép parse thành một giá trị scalar nếu request có thể đi qua nhiều backend.

## 8. Request ID và correlation với backend

Một request có thể đi qua CDN, load balancer, Nginx và nhiều service. Request ID giúp ghép các log event thuộc cùng một luồng xử lý.

### 8.1. Tạo request ID tại Nginx

Nginx cung cấp biến **$request_id** để tạo identifier cho request. Có thể ghi nó vào access log và chuyển tiếp tới upstream:

~~~nginx
location / {
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://app_backend;
}
~~~

Ứng dụng backend ghi lại X-Request-ID trong log của nó. Khi điều tra, người vận hành tìm cùng ID ở Nginx và backend.

### 8.2. Không tin request ID do client tự gửi nếu không có policy

Nếu Nginx dùng trực tiếp header X-Request-ID từ client, client có thể gửi một giá trị trùng lặp, chứa dữ liệu riêng tư hoặc gây nhiễu correlation. Khi Nginx là nơi tạo ID, hãy ghi đè header gửi tới backend bằng $request_id như ví dụ trên.

Nếu kiến trúc cần giữ trace ID do gateway trước tạo, hãy xác định proxy nào được tin, validate format và quy định rõ cách truyền trace context. Không dùng một giá trị tùy ý do Internet client gửi làm bằng chứng identity.

### 8.3. Connection ID không thay request ID

Một HTTP/2 connection có thể mang nhiều request streams đồng thời. Những request này chia sẻ transport connection nhưng có request ID riêng.

Có thể bổ sung:

- $connection: số thứ tự connection trong worker.
- $connection_requests: số request đã được xử lý qua connection đó.

Hai biến này hỗ trợ điều tra keepalive và connection reuse. Tuy nhiên, request ID vẫn phù hợp hơn để tương quan một request qua nhiều service hoặc nhiều Nginx node.

### 8.4. Error log và request ID

Error log của Nginx có format do Nginx định nghĩa, không dùng log_format tùy chỉnh như access log. Không giả định rằng request_id đã tự động xuất hiện trong mọi dòng error log.

Có thể ghép sự kiện bằng timestamp, client/connection context, URI, upstream và application request ID. Khi cần correlation chính xác hơn, ghi request ID vào response header hoặc chuyển tới backend và đảm bảo ứng dụng log ID đó. Không để response header chứa thông tin nội bộ khác.

## 9. Bảo vệ dữ liệu nhạy cảm trong log

Log thường được sao chép tới nhiều hệ thống, được nhiều nhóm truy cập và lưu lâu hơn request gốc. Vì vậy, dữ liệu nhạy cảm trong log có thể tạo ra rủi ro lớn.

### 9.1. Không log credential

Tránh đưa trực tiếp các giá trị sau vào access log:

- Authorization header.
- Cookie và session ID.
- Password hoặc API key.
- Bearer token.
- Query parameter chứa reset token hoặc signed URL.
- Request body chứa thông tin cá nhân hoặc dữ liệu thanh toán.
- Private key, secret và connection string.

Không thêm $http_authorization, $http_cookie hoặc $request_body vào log_format nếu chưa có lý do và cơ chế masking phù hợp.

### 9.2. Query string và URI

Không dùng $request_uri hoặc $request trong log chung nếu URL có thể chứa secret. Nếu cần theo dõi một số query parameter, hãy dùng map/ứng dụng để allowlist field an toàn thay vì ghi toàn bộ query string.

Ví dụ access log tối giản:

~~~nginx
log_format privacy_aware
    '$time_iso8601 '
    'request_id=$request_id '
    'client=$remote_addr '
    'method=$request_method '
    'uri=$uri '
    'status=$status '
    'request_time=$request_time';
~~~

Với route có user identifier trong path, cân nhắc log route template hoặc ID đã pseudonymize ở tầng ứng dụng.

### 9.3. Client IP và dữ liệu cá nhân

Địa chỉ IP có thể được xem là dữ liệu cá nhân tùy pháp luật và bối cảnh. Cần xác định:

- Mục đích thu thập.
- Nhóm người được phép đọc.
- Thời gian retention.
- Cách masking hoặc pseudonymization nếu phù hợp.
- Quy trình xử lý yêu cầu xóa hoặc giới hạn dữ liệu.
- Cách chia sẻ log với bên thứ ba.

Không ghi IP chỉ vì có thể ghi; giữ nó khi cần cho bảo mật, troubleshooting hoặc audit và theo policy đã xác định.

### 9.4. Error log cũng có thể chứa dữ liệu nhạy cảm

Dù không tự định nghĩa format, error log có thể ghi URI, đường dẫn file, client address hoặc chi tiết upstream. Tránh đặt secret trong URL, tên file và error message. Bảo vệ quyền truy cập stderr collector và log platform như dữ liệu vận hành nhạy cảm.

## 10. access_log inheritance, buffering và điều kiện ghi

### 10.1. Quy tắc kế thừa access_log

Các access_log ở cấp cha được kế thừa nếu cấp hiện tại không có access_log nào.

Ví dụ:

~~~nginx
http {
    access_log /dev/stdout main;

    server {
        location = /healthz {
            access_log off;
        }
    }
}
~~~

Location healthz tắt access log được kế thừa. Nếu location khai báo một access_log khác, nó sẽ dùng cấu hình tại location thay vì tự động cộng thêm cấu hình từ cấp cha.

Khi tổ chức nhiều format, hãy kiểm tra tất cả server/location để tránh vô tình mất log hoặc ghi trùng.

### 10.2. Buffering

Có thể bật buffer:

~~~nginx
access_log /dev/stdout main buffer=32k flush=1s;
~~~

Buffer giúp giảm số lần ghi khi traffic lớn, nhưng log có thể xuất hiện trễ cho tới khi buffer đầy hoặc tới thời điểm flush. Với container cần quan sát gần thời gian thực, thường bắt đầu không buffer; chỉ bật sau khi đo hiệu năng và xác nhận độ trễ log chấp nhận được.

Nếu buffering, gzip hoặc nhiều access_log được sử dụng, hãy kiểm tra behavior của đúng Nginx version và logging driver. Không giả định log được flush ngay từng request.

### 10.3. Ghi có điều kiện

Directive access_log hỗ trợ tham số if để chỉ ghi khi biến điều kiện không rỗng và khác "0". Ví dụ chỉ ghi response lỗi:

~~~nginx
map $status $log_errors_only {
    ~^[45] 1;
    default 0;
}

access_log /dev/stdout main if=$log_errors_only;
~~~

Cách này có thể giảm volume nhưng sẽ bỏ access log của request thành công. Cần cân nhắc audit, traffic analysis và khả năng điều tra request trước khi dùng.

### 10.4. access_log off không ảnh hưởng error_log

Hai directive quản lý hai luồng log khác nhau. Tắt access log tại /healthz không tắt error log. Nếu Nginx gặp lỗi mở file hoặc upstream ở location đó, error log vẫn có thể ghi.

## 11. Error log level và chẩn đoán upstream

### 11.1. Chọn level theo môi trường

Ví dụ production:

~~~nginx
error_log stderr warn;
~~~

Ví dụ lab hoặc staging muốn thấy nhiều thông tin hơn:

~~~nginx
error_log stderr notice;
~~~

Không bật debug toàn bộ traffic chỉ để tìm một lỗi. Trước hết hãy dùng warn/error, access log upstream timing, request ID và log backend.

### 11.2. Những thông báo thường gặp

| Dạng thông báo | Hướng điều tra |
| --- | --- |
| connect() failed (111: Connection refused) while connecting to upstream | Backend không listen, sai port hoặc service chưa sẵn sàng |
| upstream timed out | Backend chậm, timeout không phù hợp hoặc network có vấn đề |
| no live upstreams | Không còn server upstream được xem là khả dụng |
| host not found in upstream | DNS/service discovery không phân giải được |
| client intended to send too large body | client_max_body_size thấp hơn payload |
| open() failed | Sai path, permission hoặc file không tồn tại |
| SSL_do_handshake() failed | Certificate, protocol, SNI hoặc client TLS có vấn đề |

Access log có thể cho biết upstream_addr, upstream_status, upstream_response_time và request_time. Kết hợp với error log để phân biệt request chậm do Nginx, network hay backend.

### 11.3. Không chuyển debug log thành log production mặc định

Debug log có thể chứa nhiều thông tin request và hoạt động nội bộ. Nếu cần bật tạm thời:

1. Xác định một client/lab IP cụ thể.
2. Kiểm tra binary có --with-debug.
3. Giới hạn debug_connection trong events.
4. Bật trong thời gian ngắn.
5. Thu thập log ở vùng truy cập hạn chế.
6. Tắt debug ngay sau khi điều tra.
7. Xóa/retention dữ liệu theo policy.

## 12. Log rotation và container runtime

### 12.1. Ai chịu trách nhiệm rotation?

Khi Nginx ghi vào stdout/stderr, Nginx không quản lý file log cuối cùng. Runtime hoặc nền tảng chịu trách nhiệm:

- Tách log theo container.
- Đặt timestamp và metadata.
- Rotate hoặc giới hạn dung lượng.
- Forward tới collector.
- Áp dụng retention và access policy.

Không dùng logrotate bên trong container để xoay /dev/stdout hoặc /dev/stderr. Đây là stream của process, không phải file log thông thường.

### 12.2. Docker logging driver

Docker có nhiều logging drivers. Driver được cấu hình ở daemon hoặc theo container. Một số driver phổ biến gồm:

- json-file: ghi log dạng JSON vào file trên host.
- local: lưu log theo định dạng tối ưu cho Docker và có rotation.
- journald: gửi log tới systemd journal.
- syslog hoặc fluentd: chuyển log tới hệ thống ngoài.

Không mặc định mọi host dùng cùng một driver. Kiểm tra:

~~~bash
docker info --format '{{.LoggingDriver}}'
docker inspect --format '{{.HostConfig.LogConfig.Type}}' nginx-lab
~~~

Với driver không hỗ trợ đọc log qua Docker API, docker logs có thể không trả kết quả như mong đợi; behavior còn phụ thuộc dual logging cache và cấu hình daemon. Kiểm tra driver và đường thu thập log thực tế.

### 12.3. Giới hạn dung lượng với Docker Compose

Ví dụ Compose:

~~~yaml
services:
  nginx:
    image: nginx:stable
    ports:
      - "127.0.0.1:18080:8080"
    volumes:
      - "./nginx.conf:/etc/nginx/nginx.conf:ro"
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
~~~

Driver local có cơ chế rotation; các tùy chọn size/file giúp giới hạn lượng log được giữ. Nếu dùng json-file, có thể cấu hình max-size và max-file tương tự. Kiểm tra tài liệu logging driver đang chọn vì mỗi driver hỗ trợ option khác nhau.

Không đặt log rotation chỉ ở container nếu daemon hoặc orchestrator có policy trung tâm ghi đè. Quản trị viên cần thống nhất retention ở cấp node và cluster.

### 12.4. Blocking và non-blocking delivery

Docker có thể cấu hình mode gửi log:

- **blocking:** process ghi log có thể bị chặn khi đường nhận log không theo kịp.
- **non-blocking:** runtime dùng buffer; khi buffer đầy, log mới có thể bị bỏ để tránh chặn ứng dụng.

Non-blocking giúp bảo vệ request processing khỏi logging backpressure nhưng có nguy cơ mất log khi collector hoặc driver bị nghẽn. Blocking giữ độ tin cậy cao hơn trong một số trường hợp nhưng có thể tác động latency/throughput.

Chọn mode theo yêu cầu audit, khả năng chịu mất log, buffer size và behavior của driver. Kiểm thử khi collector dừng hoặc node storage gần đầy.

Ví dụ cấu hình Compose cho non-blocking delivery:

~~~yaml
logging:
  driver: local
  options:
    max-size: "10m"
    max-file: "3"
    mode: non-blocking
    max-buffer-size: "4m"
~~~

Các option mode và max-buffer-size được Docker hỗ trợ như tùy chọn delivery; kiểm tra phiên bản Engine và logging driver thực tế. Khi buffer đầy, non-blocking có thể bỏ log mới. Không dùng cấu hình này cho workload cần bảo đảm không mất audit event nếu chưa có một cơ chế lưu trữ/forwarding bền vững khác.

## 13. Kubernetes: kubectl logs và node-level collection

Trong Kubernetes, container runtime thu thập stdout/stderr và kubelet quản lý log container trên node. Người vận hành có thể đọc:

~~~bash
kubectl logs pod-name -c nginx
~~~

Một số tùy chọn hữu ích:

~~~bash
kubectl logs pod-name -c nginx --since=10m --timestamps
kubectl logs pod-name -c nginx --tail=200
kubectl logs pod-name -c nginx --previous
~~~

- --since giới hạn khoảng thời gian.
- --timestamps thêm timestamp.
- --tail giới hạn số dòng cuối.
- --previous đọc log của container instance trước đó nếu container đã restart.

Tên pod và container thay bằng giá trị thực tế. Với Deployment, cần xác định pod cụ thể hoặc dùng selector phù hợp.

### 13.1. Node-level logging agent

Một kiến trúc thường gặp:

~~~text
Nginx container stdout/stderr
        |
        v
Container runtime CRI logs
        |
        v
Kubelet / node log files
        |
        v
DaemonSet collector
        |
        v
Central logging platform
~~~

Collector thường chạy dưới dạng DaemonSet và đọc log của container trên node. Nó có thể parse JSON, gắn metadata namespace/pod/container, lọc dữ liệu nhạy cảm và forward tới log platform.

Không cần chạy một logging sidecar cho từng Nginx container nếu node-level collector đã đáp ứng nhu cầu. Sidecar có thể phù hợp với pipeline đặc thù nhưng làm tăng CPU/memory và độ phức tạp.

### 13.2. Kubelet rotation

Kubelet quản lý rotation log container theo cấu hình node, ví dụ kích thước tối đa và số file giữ lại. Khi file bị rotate, collector cần theo dõi đúng file và xử lý checkpoint để tránh mất hoặc đọc trùng dữ liệu.

Ứng dụng không nên tự rotate file runtime quản lý. Nếu Nginx ghi file riêng trên volume, đó là một pipeline khác và cần quy trình rotation/collector riêng.

## 14. Cấu hình mẫu production cho Nginx container

Ví dụ đầy đủ, ưu tiên access JSON ra stdout và error log ra stderr:

~~~nginx
worker_processes auto;
pid /tmp/nginx.pid;

error_log stderr warn;

events {
    worker_connections 4096;
}

http {
    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"client_ip":"$remote_addr",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"protocol":"$server_protocol",'
          '"status":$status,'
          '"bytes_sent":$bytes_sent,'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /dev/stdout access_json;

    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name app.example.com;

        location = /healthz {
            access_log off;
            default_type text/plain;
            return 200 "ok\n";
        }

        location / {
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_pass http://app_backend;
        }
    }
}
~~~

Lưu ý:

- Nginx master process cần chạy foreground trong container.
- /dev/stdout nhận access log; stderr nhận error log.
- request ID được tạo tại Nginx và ghi vào upstream header.
- URI log không chứa query string; vẫn phải kiểm tra path có dữ liệu nhạy cảm không.
- Health check được loại khỏi access log trong ví dụ; cân nhắc giữ log riêng nếu cần audit.
- Backend 127.0.0.1:9000 chỉ đúng nếu backend cùng network namespace/container. Nếu backend ở container khác, dùng service DNS và network phù hợp.
- worker_processes, worker_connections và upstream là ví dụ; điều chỉnh theo tài nguyên và kiến trúc thực tế.

## 15. Lab: chạy Nginx container và đọc stdout/stderr

Lab dùng Docker Compose và official Nginx image. Nó chạy trên loopback của máy lab, dùng port 18080 và không thay đổi cấu hình Nginx production.

### 15.1. Tạo thư mục lab

~~~bash
mkdir -p nginx-log-lab
cd nginx-log-lab
~~~

Tạo file nginx.conf:

~~~nginx
worker_processes 1;
pid /tmp/nginx.pid;

error_log stderr warn;

events {
    worker_connections 256;
}

http {
    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"client_ip":"$remote_addr",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"protocol":"$server_protocol",'
          '"status":$status,'
          '"bytes_sent":$bytes_sent,'
          '"request_time":"$request_time"'
        '}';

    access_log /dev/stdout access_json;

    server {
        listen 8080;
        server_name _;

        root /usr/share/nginx/html;
        index index.html;

        location = /healthz {
            access_log off;
            default_type text/plain;
            return 200 "ok\n";
        }

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
~~~

Cấu hình ghi access log JSON một dòng ra stdout và error log từ mức warn trở lên ra stderr. Request /healthz không ghi access log để giảm noise.

### 15.2. Tạo compose.yaml

~~~yaml
services:
  nginx:
    image: nginx:stable
    container_name: nginx-log-lab
    ports:
      - "127.0.0.1:18080:8080"
    volumes:
      - "./nginx.conf:/etc/nginx/nginx.conf:ro"
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
~~~

Port chỉ publish trên loopback của host. Nếu Docker host ở môi trường dùng port mapping khác, xác nhận địa chỉ bind thực tế trước khi chạy.

### 15.3. Kiểm tra và khởi động

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
~~~

Kiểm tra Nginx process và log:

~~~bash
docker compose logs --tail=100 nginx
~~~

### 15.4. Gửi request thành công

~~~bash
curl -i http://127.0.0.1:18080/
~~~

Response thành công sẽ tạo một access log JSON trên stdout. Quan sát các field time, request_id, client_ip, method, uri, status và request_time.

Gửi request health:

~~~bash
curl -i 'http://127.0.0.1:18080/healthz?probe=lab'
~~~

Endpoint trả 200 nhưng location đã đặt access_log off nên không có access log entry. Query string không xuất hiện trong log format.

### 15.5. Tạo lỗi file không tồn tại

~~~bash
curl -i http://127.0.0.1:18080/missing-file.txt
~~~

Nginx trả 404. Vì location dùng try_files, error log có thể ghi thông tin không tìm thấy file theo mức log đã cấu hình. Access log cũng ghi status 404.

Đọc riêng log container:

~~~bash
docker logs --tail=100 nginx-log-lab
docker logs -f nginx-log-lab
~~~

Docker logs thường hiển thị cả stdout và stderr. Collector/runtime vẫn phân biệt stream trong metadata dù giao diện CLI có thể trình bày chúng xen kẽ.

### 15.6. Kiểm tra log JSON

Copy một dòng access log và parse bằng jq nếu có:

~~~bash
docker logs nginx-log-lab 2>&1 | jq -c .
~~~

Lệnh trên gộp stdout và stderr nên có thể gặp dòng error log dạng text không phải JSON. Để parse riêng access log, lọc dòng JSON hoặc dùng collector nhận diện stream stdout. Không bật 2>&1 trong cấu hình production chỉ để biến error log thành JSON.

### 15.7. Theo dõi request ID

Gửi nhiều request:

~~~bash
curl -i http://127.0.0.1:18080/
curl -i http://127.0.0.1:18080/missing-file.txt
~~~

Mỗi access log entry có request_id riêng. Nếu thêm proxy_pass và proxy_set_header X-Request-ID $request_id, backend có thể ghi cùng ID để tra cứu request xuyên service.

### 15.8. Kiểm tra symlink của image

~~~bash
docker exec nginx-log-lab ls -l /var/log/nginx
~~~

Official image thường có symlink access.log/error.log tới stdout/stderr. Lab ghi trực tiếp tới hai stream nên không phụ thuộc symlink, nhưng bước kiểm tra giúp hiểu behavior của image.

### 15.9. Dọn dẹp

~~~bash
docker compose down
~~~

Sau khi container dừng, có thể xóa thư mục lab theo chính sách môi trường. Không xóa volume hoặc log của ứng dụng khác.

## 16. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| docker logs không hiển thị access log | Nginx vẫn ghi vào file trong container | Kiểm tra access_log path và symlink /var/log/nginx |
| Error log không xuất hiện | error_log đang ghi file khác hoặc level quá cao | Kiểm tra error_log path và level |
| Container thoát ngay sau khi start | Nginx daemonize hoặc config lỗi | Kiểm tra foreground command, docker logs và nginx -t |
| Container chạy nhưng stop chậm | PID 1 là wrapper không forward signal hoặc worker drain lâu | Kiểm tra process tree và entrypoint exec |
| Log JSON parse thất bại | Error log text bị gộp vào stdout hoặc JSON escaping không bật | Tách stdout/stderr, dùng escape=json và kiểm tra collector |
| Log xuất hiện trễ | access_log buffer/flush hoặc logging driver buffering | Kiểm tra buffer, flush và runtime log mode |
| Log bị mất khi tải cao | Non-blocking buffer đầy hoặc collector không theo kịp | Kiểm tra driver mode, buffer, dropped logs và node capacity |
| Container bị chậm khi collector lỗi | Logging path blocking/backpressure | Kiểm tra driver mode và behavior khi collector unavailable |
| Log bị trùng | Ghi đồng thời stdout và file/symlink hoặc nhiều access_log | Kiểm tra các access_log directives và image symlinks |
| Health check tạo quá nhiều log | Probe được log như request thông thường | Dùng access_log off hoặc format riêng có chủ đích |
| Query token xuất hiện trong log | Dùng $request hoặc $request_uri | Dùng field allowlist và $uri; loại credential khỏi URL |
| Backend log không khớp Nginx log | Không truyền request ID hoặc client header bị tin sai | Ghi đè X-Request-ID bằng $request_id |
| Error log không có request ID | Error log có format cố định | Correlate bằng timestamp/context hoặc dùng app log request ID |
| Log rotation không hoạt động | Cấu hình nhầm logging driver hoặc runtime policy | Kiểm tra docker info, inspect và daemon/kubelet config |
| kubectl logs không có output | Chọn sai pod/container hoặc app ghi file | Kiểm tra -c, --previous, command và log destination |
| Log bị cắt sau restart | Collector không giữ checkpoint hoặc retention quá ngắn | Kiểm tra node rotation và collector offset |
| Nhiều client bị gom cùng IP | Nginx thấy load balancer thay client | Kiểm tra RealIP trust chain và log peer/client riêng |

### 16.1. Quy trình chẩn đoán

1. Xác nhận Nginx đang chạy foreground.
2. Xác nhận PID 1 và entrypoint.
3. Đọc nginx -T để xem access_log/error_log hiệu lực.
4. Kiểm tra /dev/stdout, stderr hoặc symlink của image.
5. Gửi một request thành công và một request lỗi.
6. Đọc docker logs hoặc kubectl logs đúng container.
7. Xác nhận access và error log đi đúng stream.
8. Parse JSON và kiểm tra ký tự đặc biệt.
9. Kiểm tra log rotation, retention và driver mode.
10. Kiểm tra collector có nhận đủ log hay bị drop/backpressure.
11. Kiểm tra log có chứa query, token, cookie hoặc dữ liệu nhạy cảm không.
12. Ghép request ID giữa Nginx và backend nếu cần điều tra xuyên service.

## 17. Checklist triển khai production

### Process và stream

1. Chạy Nginx foreground trong container.
2. Bảo đảm entrypoint dùng exec hoặc forward signal đúng cách.
3. Ghi access log ra stdout.
4. Ghi error log ra stderr.
5. Chọn error log level phù hợp.
6. Không ghi trùng qua file và stream nếu không có mục đích.

### Format và correlation

7. Chọn log format phù hợp với collector.
8. Dùng JSON một dòng nếu pipeline hỗ trợ.
9. Bật escape=json nếu dùng JSON log format.
10. Ghi request ID và truyền nó tới backend.
11. Dùng $uri thay vì log toàn request nếu query có thể chứa secret.
12. Giữ field upstream cần thiết cho troubleshooting.
13. Không giả định error log hỗ trợ log_format tùy chỉnh.

### Privacy và volume

14. Không log Authorization, cookie, password, token hoặc request body nhạy cảm.
15. Đánh giá client IP, path và user agent theo privacy policy.
16. Cân nhắc giảm log health check nhưng giữ audit cần thiết.
17. Chỉ bật debug trong thời gian ngắn và giới hạn client.
18. Đo log volume và chi phí lưu trữ.
19. Chọn blocking/non-blocking mode theo tradeoff mất log và backpressure.

### Runtime và retention

20. Xác nhận Docker logging driver hoặc Kubernetes collector.
21. Cấu hình rotation/retention ở runtime hoặc node.
22. Theo dõi dung lượng đĩa và buffer.
23. Kiểm thử khi collector bị gián đoạn.
24. Xác nhận log được gắn metadata container/pod/namespace.
25. Hạn chế quyền đọc log tập trung.
26. Kiểm tra truy vấn và cảnh báo sau rollout.

~~~mermaid
flowchart TD
    A["Nginx container"] --> B["Foreground master process"]
    B --> C["access_log /dev/stdout"]
    B --> D["error_log stderr"]
    C --> E["Container runtime"]
    D --> E
    E --> F["Rotation / node storage"]
    F --> G["Collector"]
    G --> H["Central log platform"]
    H --> I["Search / alert / retention"]
    H --> J["Privacy and access policy"]
~~~

## 18. Câu hỏi tự kiểm tra

**Câu 1.** stdout và stderr khác nhau thế nào?

**Câu 2.** access_log thường ghi loại sự kiện nào?

**Câu 3.** error_log thường ghi loại sự kiện nào?

**Câu 4.** Cấu hình nào đưa access log ra stdout?

**Câu 5.** Cấu hình nào đưa error log ra stderr?

**Câu 6.** Vì sao Nginx cần chạy foreground trong container?

**Câu 7.** Vì sao entrypoint nên dùng exec khi khởi chạy Nginx?

**Câu 8.** Docker logs có tự đọc mọi file trong filesystem container không?

**Câu 9.** Official Nginx Docker image thường cấu hình symlink log ra đâu?

**Câu 10.** error_log warn có ghi error và crit không?

**Câu 11.** Vì sao không bật debug log toàn bộ production traffic?

**Câu 12.** log_format được đặt trong context nào?

**Câu 13.** escape=json giúp ích gì?

**Câu 14.** Vì sao $uri an toàn hơn $request_uri trong log chung?

**Câu 15.** $request_id dùng để làm gì?

**Câu 16.** Vì sao cần ghi đè X-Request-ID từ client khi Nginx tạo request ID?

**Câu 17.** Vì sao HTTP/2 requests trên cùng connection vẫn cần request ID riêng?

**Câu 18.** Vì sao error log không tự có JSON format do log_format định nghĩa?

**Câu 19.** access_log off tại health location có tắt error_log không?

**Câu 20.** Buffering access log ảnh hưởng thời điểm log xuất hiện thế nào?

**Câu 21.** Ai chịu trách nhiệm rotation khi Nginx ghi ra stdout/stderr?

**Câu 22.** Docker blocking và non-blocking log mode có tradeoff gì?

**Câu 23.** kubectl logs --previous dùng khi nào?

**Câu 24.** Vì sao không nên log Authorization header và cookie?

**Câu 25.** Khi backend log không khớp Nginx log, nên kiểm tra điều gì?

### Đáp án tham khảo

1. stdout là output thông thường, stderr là output chẩn đoán/lỗi; chúng là hai file descriptor riêng.
2. Request đã xử lý, status, URI, client, thời gian và upstream metrics.
3. Lỗi cấu hình, kết nối, file, TLS, upstream và cảnh báo nội bộ.
4. access_log /dev/stdout format_name;
5. error_log stderr warn;
6. Để master process tiếp tục là process chính và runtime có thể theo dõi vòng đời.
7. Để shell chuyển thành Nginx và tín hiệu stop/terminate đến đúng process.
8. Không. Docker logs đọc output được runtime thu thập từ stdout/stderr.
9. access.log tới /dev/stdout và error.log tới /dev/stderr.
10. Có. Level là ngưỡng; warn ghi warn và các mức nghiêm trọng hơn.
11. Vì volume lớn, tăng chi phí và có thể chứa dữ liệu nhạy cảm.
12. http context.
13. Escape ký tự đặc biệt trong giá trị để JSON hợp lệ.
14. $uri không chứa query string; $request_uri thường chứa query string.
15. Ghép một request qua Nginx và các backend.
16. Để client không thể giả mạo hoặc làm nhiễu correlation ID.
17. Một connection có thể multiplex nhiều request độc lập; mỗi request cần ID riêng.
18. Error log có format do Nginx định nghĩa và không dùng log_format access.
19. Không. Nó chỉ tắt access log trong location đó.
20. Log có thể được ghi trễ tới khi buffer đầy hoặc tới thời điểm flush.
21. Container runtime, Docker logging driver hoặc kubelet/node logging system.
22. Blocking có thể gây backpressure; non-blocking giảm ảnh hưởng ứng dụng nhưng có thể drop log khi buffer đầy.
23. Khi cần đọc log của container instance trước đã restart.
24. Chúng là credential/session secret và có thể bị sao chép vào hệ thống log lâu dài.
25. Request ID, header truyền tới backend, timestamp và log format của cả hai phía.

## 19. Tài liệu tham khảo

- [Nginx HTTP Log Module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — access_log, log_format, buffering, conditional logging và inheritance.
- [Nginx Core Module](https://nginx.org/en/docs/ngx_core_module.html) — error_log, error log levels, daemon và process signals.
- [Official NGINX Docker image](https://hub.docker.com/_/nginx) — foreground process và container image behavior.
- [Docker logging](https://docs.docker.com/engine/logging/) — logging drivers, docker logs, rotation và delivery mode.
- [Docker Compose logging](https://docs.docker.com/reference/compose-file/services/#logging) — cấu hình logging driver và options theo service.
- [Kubernetes logging architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — stdout/stderr, node-level logging agent và cluster logging.
- [Kubernetes kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/) — đọc log container, timestamps và previous instance.

**Kết luận:** Trong container, Nginx nên ghi access log ra stdout và error log ra stderr để container runtime cùng hệ thống logging thu thập. Chạy Nginx foreground, chọn format có thể parse, tạo request ID để ghép log xuyên service, tránh ghi credential/query nhạy cảm và cấu hình rotation/retention ở runtime hoặc node. Hãy kiểm tra đường đi log thực tế bằng một request thành công, một request lỗi và công cụ đọc log của nền tảng trước khi đưa cấu hình vào production.


