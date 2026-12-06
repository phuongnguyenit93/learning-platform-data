# Quy trình đi từ triệu chứng đến log, cấu hình hiệu lực và kết nối thực

## 1. Tư duy xử lý sự cố Nginx

Trong module **NETWORK_PROXY_NGINX**, Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Hệ thống còn có thể dùng cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Khi có sự cố, cần lần theo request từ client qua từng lớp, xác định Nginx đã chọn cấu hình nào, đã mở kết nối tới đâu và đã nhận phản hồi gì.

Một lỗi hiển thị ở client không nhất thiết bắt nguồn từ Nginx. HTTP 502 có thể do Nginx không kết nối được backend, backend đóng socket sớm, DNS trả địa chỉ sai hoặc proxy phía sau trả lỗi. HTTP 504 có thể do upstream không gửi dữ liệu trong khoảng timeout, nhưng nguyên nhân sâu hơn có thể là database chậm hoặc worker backend bị cạn.

Quy trình điều tra nên đi theo chuỗi bằng chứng:

1. Xác định triệu chứng, phạm vi ảnh hưởng và thời điểm bắt đầu.
2. Lấy một request cụ thể làm mẫu, giữ request ID và timestamp.
3. Đọc access log và error log trên đúng Nginx instance.
4. Kiểm tra binary, service process và cấu hình hiệu lực.
5. Xác định virtual host, location và upstream được chọn.
6. Kiểm tra DNS, listener, route, TLS và kết nối thực.
7. Đối chiếu backend logs/metrics và thời gian từng hop.
8. Đưa ra một giả thuyết có thể kiểm chứng.
9. Thay đổi nhỏ nhất trong phạm vi kiểm soát.
10. Kiểm thử, theo dõi kết quả và ghi lại bằng chứng.

```text
Client symptom
      |
      v
Scope + time + sample request
      |
      v
Access log + error log
      |
      v
Effective NGINX config
      |
      v
Server block + location + upstream
      |
      v
DNS + listener + network + TLS
      |
      v
Backend logs and health
      |
      v
Test one hypothesis
      |
      v
Verify / rollback / document
```

Không bắt đầu bằng restart hoặc tăng timeout theo cảm tính. Những hành động đó có thể làm mất trạng thái đang chạy, xóa dấu vết hoặc che triệu chứng mà chưa tìm ra nguyên nhân.

Sau bài học, người học có thể:

1. Phân loại sự cố theo triệu chứng, status code và phạm vi ảnh hưởng.
2. Thu thập request ID, timestamp, access log và error log đúng instance.
3. Đọc các biến request/upstream để phân biệt lỗi client, Nginx và backend.
4. Xác minh binary và service process đang thực sự chạy.
5. Dùng nginx -T và nginx -t để tìm cấu hình hiệu lực và kiểm tra thay đổi.
6. Lần theo server_name, location matching, rewrite, try_files và proxy_pass.
7. Kiểm tra DNS, socket listener, route, firewall và kết nối upstream.
8. Phân biệt TLS lỗi ở client-to-Nginx với Nginx-to-upstream.
9. Điều tra 400, 401, 403, 404, 408, 413, 429, 499, 500, 502, 503 và 504.
10. Đánh giá cache, rate limit, auth, WAF, buffering và timeout khi tìm nguyên nhân.
11. Dùng metrics/logs/traces để xác định hop gây chậm hoặc lỗi.
12. Thực hiện lab có backend khỏe, backend chậm và backend không khả dụng.
13. Thay đổi cấu hình an toàn, xác minh trước reload và rollback khi kết quả không đạt.

## 2. Bắt đầu từ triệu chứng và phạm vi ảnh hưởng

### 2.1. Ghi nhận điều người dùng thực sự thấy

Trước khi mở cấu hình, ghi lại URL/hostname, HTTP method/status, thời điểm và timezone, request ID/trace ID nếu có, client network hoặc source IP đã được xác minh, một request lỗi và một request thành công để so sánh, cùng việc lỗi xảy ra liên tục hay ngẫu nhiên. Xác định client nhận response từ Nginx, load balancer, CDN hay ứng dụng.

Không yêu cầu người dùng gửi password, bearer token, cookie hoặc request body nhạy cảm. Có thể dùng request ID và URL đã loại query secret để điều tra.

### 2.2. Xác định phạm vi ảnh hưởng

| Phạm vi | Câu hỏi định hướng |
| --- | --- |
| Một client | Client có DNS, proxy, certificate store hoặc mạng riêng bị lỗi? |
| Một nhóm client | Có khác biệt theo ISP, region, IP range hoặc auth policy? |
| Một route | Location, rewrite, upstream hoặc policy của route đó có khác? |
| Một virtual host | server_name, certificate, default server hoặc config include có lỗi? |
| Một Nginx node | Node có config drift, disk full, process hoặc network riêng? |
| Mọi Nginx node | Có thay đổi chung ở DNS, backend, secret, WAF hoặc load balancer? |
| Một upstream server | Backend đó có down, chậm hoặc trả response bất thường? |
| Toàn hệ thống | Có dependency chung, traffic spike hoặc thay đổi triển khai? |

Nếu chỉ một node lỗi, so sánh node đó với node khỏe bằng cùng request và cùng thời điểm.

### 2.3. Lập timeline và kiểm tra thay đổi

Ghi lần cuối hệ thống hoạt động bình thường, thời điểm alert bắt đầu, deploy Nginx/config/module gần nhất, thay đổi DNS/certificate/firewall/upstream, thời điểm backend bắt đầu lỗi và các lần reload/restart/scale. Tương quan với deploy là manh mối, chưa phải bằng chứng nhân quả.

Các thay đổi thường gây lỗi gồm nginx.conf hoặc include, package/image/version, dynamic module/WAF ruleset, certificate/CA, DNS/upstream membership, firewall/security group, backend API contract, cache/auth/rate-limit/timeout và container mount/permission/resource limit.

### 2.4. Giữ nguyên bằng chứng trước khi sửa

Lưu có kiểm soát request ID/timestamp, access/error log liên quan, Nginx version/process state, output nginx -T đã redact, DNS lookup, socket test, upstream status/latency, metrics/trace và config revision. Không xóa log, temp file hoặc restart process trước khi thu thập bằng chứng nếu chưa cần thiết để khôi phục dịch vụ. Trong sự cố nghiêm trọng, ưu tiên runbook khôi phục nhưng ghi lại hành động và thời điểm.

## 3. Đọc status code để chọn hướng điều tra

### 3.1. Nhóm lỗi request/client

| Status | Ý nghĩa thường gặp | Hướng kiểm tra đầu tiên |
| --- | --- | --- |
| 400 | Request không hợp lệ | Request line/header/body, parser và giới hạn header |
| 401 | Chưa xác thực | Auth service, credential và auth_request |
| 403 | Bị từ chối | Access rule, allow/deny, WAF hoặc authorization |
| 404 | Không tìm thấy resource | server/location, root/alias, rewrite và backend route |
| 408 | Client gửi request quá chậm | client_header_timeout/client_body_timeout |
| 413 | Request body vượt giới hạn | client_max_body_size ở mọi proxy hop |
| 414 | URI quá dài | URI/query size và client behavior |
| 429 | Vượt rate limit | limit_req hoặc rate-limit service |

Status 401/403/404 có thể do Nginx hoặc upstream tạo ra. Xem upstream_status và error log để xác định lớp nào trả response.

### 3.2. Nhóm lỗi connection/upstream

| Status | Ý nghĩa thường gặp | Hướng kiểm tra đầu tiên |
| --- | --- | --- |
| 499 | Client đóng kết nối trước khi Nginx hoàn tất | Client timeout/cancel, downstream latency |
| 500 | Internal Server Error | Nginx internal error hoặc application 500 |
| 502 | Bad Gateway | Connect refused/reset, response upstream không hợp lệ |
| 503 | Service Unavailable | Không có upstream khả dụng, maintenance hoặc policy |
| 504 | Gateway Timeout | Upstream không phản hồi trong khoảng timeout |

499 là status nội bộ Nginx thường thấy trong access log, không phải status chuẩn mà client nhất thiết nhận. Nó cho biết client đóng kết nối trước khi Nginx hoàn tất response.

### 3.3. Status cuối và upstream status

Ví dụ access log:

```text
status=200 upstream_status="502, 200"
upstream_addr="10.0.0.21:8080, 10.0.0.22:8080"
```

Nginx có thể đã thử backend đầu tiên, nhận lỗi 502, retry backend thứ hai và cuối cùng trả 200 cho client. Nếu chỉ xem status cuối, có thể bỏ qua backend đang lỗi.

Ngược lại, status 502 ở edge không nhất thiết có upstream_status từ application. Edge có thể không kết nối được gateway; khi đó gateway chưa nhận request.

### 3.4. Status là điểm bắt đầu, không phải kết luận

502 có thể do TCP refused/reset, DNS sai, upstream đóng trước response header, response protocol không hợp lệ, TLS handshake lỗi hoặc proxy phía sau trả 502. 504 có thể do backend chậm, packet loss, proxy_read_timeout quá ngắn hoặc dependency trong backend bị treo. Kết hợp status, error log, upstream timings và backend evidence.

## 4. Thu thập access log và error log

### 4.1. Xác định đúng log file

Không giả định mọi hệ thống dùng /var/log/nginx/access.log. Đường dẫn có thể được đặt ở http/server/location; container có thể ghi stdout/stderr. Dùng cấu hình hiệu lực để tìm access_log, error_log, log_format, syslog target, log rotation và retention.

Trên systemd:

```bash
sudo systemctl status nginx
sudo journalctl -u nginx --since "15 minutes ago"
```

Trên container:

```bash
docker ps
docker logs --since 15m <container-name>
```

Trong Kubernetes:

```bash
kubectl get pods -l app=nginx
kubectl logs <pod-name> --since=15m
kubectl describe pod <pod-name>
```

Thay tên service/container/pod theo môi trường. Không đưa token, cookie hoặc dữ liệu cá nhân vào ticket công khai.

### 4.2. Access log cho biết request đã kết thúc thế nào

Một log format hữu ích:

```nginx
http {
    log_format troubleshooting
        '$time_iso8601 '
        'request_id=$request_id '
        'remote=$remote_addr '
        'host=$host '
        'method=$request_method '
        'uri=$uri '
        'status=$status '
        'request_time=$request_time '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_header_time=$upstream_header_time '
        'upstream_response_time=$upstream_response_time';

    access_log /var/log/nginx/troubleshooting.log troubleshooting;
}
```

Các trường chính:

- $request_id: định danh request do Nginx tạo.
- $remote_addr: địa chỉ client Nginx đang nhận diện sau real IP processing nếu có.
- $host: host được xác định từ request.
- $uri: URI hiện tại đã chuẩn hóa, không gồm query string.
- $status: status cuối Nginx trả.
- $request_time: thời gian từ lúc đọc byte đầu tiên của request tới khi gửi xong response và ghi access log.
- $upstream_addr: upstream server đã được thử.
- $upstream_status: status nhận từ upstream cho từng attempt.
- $upstream_connect_time: thời gian kết nối upstream.
- $upstream_header_time: thời gian tới khi nhận response header.
- $upstream_response_time: thời gian response từ upstream.

Các biến upstream có thể chứa nhiều giá trị nếu Nginx retry hoặc request đi qua nhiều upstream group. Dấu phẩy và dấu hai chấm phân tách attempt/group; không chỉ lấy giá trị cuối khi điều tra.

### 4.3. Error log cho biết sự kiện kỹ thuật

| Error log message | Ý nghĩa có thể có |
| --- | --- |
| connect() failed (111: Connection refused) | Không có listener hoặc kết nối bị từ chối |
| connect() failed (113: No route to host) | Route/firewall/network path có vấn đề |
| upstream timed out while connecting | Không hoàn tất kết nối trong timeout |
| upstream timed out while reading response header | Upstream không gửi header kịp |
| upstream prematurely closed connection | Upstream đóng trước khi response hoàn tất |
| no live upstreams | Không còn server khả dụng trong upstream group |
| host not found in upstream | Không phân giải được hostname theo cách cấu hình |
| SSL_do_handshake() failed | TLS handshake tới upstream gặp lỗi |
| client prematurely closed connection | Client đóng connection trước khi hoàn tất |

Thông điệp chính xác phụ thuộc OS, module và giai đoạn lỗi. Đọc toàn bộ dòng error log, bao gồm upstream address, client và connection serial.

### 4.4. Ghép access log với error log

Error log mặc định không có custom log_format giống access log. Có thể ghép bằng timestamp/timezone, Nginx node, client address, upstream address, connection serial trong error log và biến $connection ghi trong access log. Request ID hữu ích nếu error message hoặc module có ghi.

Ví dụ access log có connection=123 và error log có *123 upstream timed out. Đây là cách đối chiếu trong cùng Nginx instance; connection serial không phải ID xuyên suốt nhiều proxy.

### 4.5. Request ID qua nhiều proxy

Ở edge, tạo ID và ghi đè header client:

```nginx
proxy_set_header X-Request-ID $request_id;
add_header X-Request-ID $request_id always;
```

Ở gateway tin cậy, giữ ID nhận được:

```nginx
proxy_set_header X-Request-ID $http_x_request_id;
```

Không tin X-Request-ID từ internet nếu edge chưa ghi đè. Mỗi hop nên log cùng ID và thêm node/instance identity.

### 4.6. Bảo vệ dữ liệu log

Tránh ghi Authorization, Cookie/session token, password/reset token, raw API key, query string chứa secret và request body nhạy cảm. $uri thường an toàn hơn $request_uri khi không cần query. JSON escaping không phải redaction. Hạn chế quyền đọc log, retention và việc chia sẻ log ra ngoài.

## 5. Xác minh binary, service process và cấu hình hiệu lực

### 5.1. Kiểm tra binary đang được gọi

```bash
command -v nginx
nginx -v
nginx -V 2>&1
```

Ghi version, configure arguments, module path, compiler và thông tin OpenSSL. Nếu có nhiều bản Nginx, binary trên PATH có thể khác binary trong systemd ExecStart hoặc container image.

### 5.2. Kiểm tra process thực sự đang chạy

Trên Linux:

```bash
ps -eo pid,ppid,user,args | grep '[n]ginx'
sudo systemctl status nginx
sudo systemctl cat nginx
```

Xác định master/worker PID, user/group, executable path, service unit/command line, PID file, prefix/config path và restart/reload policy.

Một package upgrade có thể thay binary trên filesystem trong khi process cũ vẫn chạy. nginx -v chỉ báo executable được gọi từ shell, không tự chứng minh process đang chạy đã dùng binary mới.

### 5.3. Kiểm tra cấu hình cú pháp

```bash
sudo nginx -t
```

Nếu service dùng file config hoặc prefix riêng, chạy cùng tham số -c và -p như service:

```bash
sudo nginx -t -c /etc/nginx/nginx.conf -p /etc/nginx
```

nginx -t kiểm tra syntax và khả năng mở các file được tham chiếu. Nó không xác minh mọi route, upstream, certificate chain hoặc runtime behavior.

### 5.4. In cấu hình hiệu lực

```bash
sudo nginx -T
```

nginx -T in cấu hình chính cùng các file include đã được nạp. Dùng nó để kiểm tra include thực tế, server block, location, directive kế thừa/override, upstream group, log path, load_module, real IP, TLS, cache và rate limit.

nginx -T có thể in thông tin nội bộ hoặc secret trong cấu hình. Lưu output ở vị trí bảo mật và redact trước khi gửi.

### 5.5. Đừng kiểm tra nhầm một cấu hình khác

Nếu service chạy với config path riêng qua tham số -c nhưng người điều tra chạy nginx -T mặc định, output có thể không phải cấu hình đang phục vụ traffic.

Đối chiếu executable path, tham số -c, prefix -p, working directory, container mount, environment variables nếu entrypoint render config, service unit hoặc container command.

Trong container, chạy lệnh trong đúng container/network namespace. Cấu hình trên host không nhất thiết là cấu hình container đang dùng.

### 5.6. Xác minh dynamic modules

```bash
nginx -V 2>&1
find /usr/lib/nginx/modules -maxdepth 1 -type f
file /usr/lib/nginx/modules/ngx_http_example_module.so
ldd /usr/lib/nginx/modules/ngx_http_example_module.so
```

Đường dẫn module là ví dụ và có thể khác theo distribution. Lỗi module is not binary compatible hoặc undefined symbol thường chỉ ra mismatch giữa module và Nginx binary/dependency. Không xóa hoặc thay module production trước khi xác định module nào đang được dùng.

## 6. Lần theo virtual host và location

### 6.1. Xác định listener và server block

Một request được chọn server block dựa trên địa chỉ/port listener và hostname. Kiểm tra listen address/port, default_server, server_name, TLS SNI, Host header sau proxy/load balancer và các server block trùng listener.

```nginx
server {
    listen 80 default_server;
    server_name _;
    return 444;
}

server {
    listen 80;
    server_name api.example.test;

    location / {
        proxy_pass http://api_backend;
    }
}
```

Request có Host không khớp server_name có thể rơi vào default server của listener. Host sai hoặc bị rewrite ở proxy trước có thể khiến request đi nhầm virtual host.

### 6.2. Kiểm tra bằng curl với Host đúng

```bash
curl -i -H 'Host: api.example.test' http://127.0.0.1/
```

Với HTTPS, cần kiểm tra cả SNI; dùng --resolve:

```bash
curl -v --resolve 'api.example.test:443:127.0.0.1' \
  https://api.example.test/health
```

URL hostname trong curl giúp gửi SNI đúng, còn --resolve ánh xạ hostname tới IP test.

### 6.3. Thứ tự location matching

Nginx chọn location theo quy tắc:

1. Exact match location = /path được ưu tiên ngay.
2. Nginx tìm prefix match dài nhất.
3. Nếu prefix dài nhất có ^~, bỏ qua regex search.
4. Nếu không, regex locations được kiểm tra theo thứ tự khai báo; regex đầu tiên khớp được chọn.
5. Nếu không regex nào khớp, dùng prefix dài nhất.

```nginx
location = /health {
    return 200 "ok\n";
}

location ^~ /assets/ {
    root /srv/www;
}

location ~* \.(php|cgi)$ {
    proxy_pass http://dynamic_backend;
}

location / {
    proxy_pass http://app_backend;
}
```

Request /assets/app.js đi vào prefix ^~ /assets/, nên regex sau đó không được xét. Regex tổng quát đặt trước regex cụ thể có thể bắt request ngoài dự kiến.

### 6.4. Kiểm tra root, alias và try_files

```nginx
location /static/ {
    root /srv/www;
}
```

Với root, Nginx nối URI vào root path. /static/app.js tương ứng /srv/www/static/app.js.

```nginx
location /static/ {
    alias /srv/assets/;
}
```

Với alias, phần URI khớp location được thay bằng alias path. /static/app.js tương ứng /srv/assets/app.js.

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

Kiểm tra filesystem path, permission của từng thư mục cha, symlink policy và file thực tế. nginx -t không xác nhận file được yêu cầu tồn tại.

### 6.5. Kiểm tra rewrite và internal redirect

rewrite, error_page, try_files và index có thể thay URI hoặc chuyển request sang location khác. Khi log chỉ ghi $uri, giá trị có thể khác URI ban đầu. Để điều tra, ghi chọn lọc $request_uri, $uri, $request_method và $request_id; không ghi query nhạy cảm nếu không cần.

### 6.6. Kiểm tra dấu slash của proxy_pass

```nginx
location /api/ {
    proxy_pass http://app_backend;
}
```

```nginx
location /api/ {
    proxy_pass http://app_backend/;
}
```

Trong prefix location thông thường, khi proxy_pass có URI /, phần URI khớp location được thay bằng URI trong proxy_pass. Khi không có URI ở proxy_pass, URI request được chuyển theo quy tắc proxy module. Với rewrite/internal redirect và location regex/named, semantics có thêm điều kiện; đọc tài liệu proxy_pass của version đang dùng và test URL thực tế.

Một dấu slash thừa hoặc thiếu có thể làm backend nhận /api/users thay vì /users, gây 404 hoặc route sai.

## 7. Kiểm tra DNS, listener và kết nối thực

### 7.1. Xác minh DNS từ đúng môi trường

```bash
getent hosts app.internal
nslookup app.internal
dig app.internal
```

Không phải máy nào cũng cài đủ cả ba lệnh. Chạy trong cùng host/container/network namespace với Nginx. DNS trên laptop quản trị có thể khác DNS trong container hoặc Kubernetes Pod.

Kiểm tra A/AAAA, search domains, TTL/cache, resolver của Nginx, DNS policy container/Pod, hostname có nhiều IP và backend IP có đổi sau deploy không.

Nếu Nginx dùng hostname trong upstream, xác định hostname được resolve lúc config load hay qua resolver runtime theo cấu hình. Với proxy_pass dùng biến chứa hostname, Nginx cần resolver phù hợp.

### 7.2. Kiểm tra Nginx listener

```bash
sudo ss -lntp
sudo ss -lnup
```

Kiểm tra IP, port, TCP/UDP, IPv4/IPv6, process sở hữu socket và listener có bị process khác chiếm không. Nếu Nginx không listen trên địa chỉ mà load balancer gọi, kiểm tra listen, container port mapping, host firewall và network namespace.

### 7.3. Kiểm tra upstream listener

```bash
sudo ss -lntp | grep ':8080'
nc -vz 10.0.0.21 8080
curl -v --connect-timeout 3 http://10.0.0.21:8080/health
```

Dùng IP/port thực tế. nc -vz kiểm tra TCP connect, curl kiểm tra HTTP response. TCP connection thành công không chứng minh ứng dụng trả đúng route hoặc status.

### 7.4. Kiểm tra route và firewall

```bash
ip route
ip route get 10.0.0.21
sudo nft list ruleset
sudo iptables -S
```

Các lệnh firewall phụ thuộc hệ thống và quyền quản trị. Không sửa rule khi chưa xác định policy/network owner. Kiểm tra host firewall, cloud security group, Kubernetes NetworkPolicy và firewall giữa subnet.

### 7.5. Test từ đúng network namespace

Một request từ host tới backend thành công nhưng từ Nginx container thất bại có thể do container DNS, network namespace, route/bridge, egress policy, sidecar/service mesh hoặc NetworkPolicy. Chạy curl/nc/getent bên trong container hoặc Pod của Nginx.

### 7.6. Kiểm tra TCP connection và packet

```bash
ss -tanp
ss -tan state established
ss -s
```

Quan sát ESTABLISHED, SYN-SENT, TIME-WAIT và socket đang chờ. Nhiều SYN-SENT có thể gợi ý vấn đề kết nối/route; nhiều ESTABLISHED tới upstream có thể là concurrency cao hoặc keepalive.

Khi cần, bắt traffic:

```bash
sudo tcpdump -ni any host 10.0.0.21 and port 8080
```

Packet capture giúp xác định SYN, SYN-ACK, reset hoặc retransmission. TLS payload đã mã hóa; packet capture không tự giải mã HTTPS. File capture có thể chứa metadata nhạy cảm và cần được bảo vệ.

## 8. Điều tra upstream 502, 503 và 504

### 8.1. HTTP 502 Bad Gateway

Các nguyên nhân phổ biến: backend không listen/port sai, connection refused/reset, backend đóng trước response header, response header/protocol không hợp lệ, TLS handshake upstream thất bại, DNS sai, Nginx kết nối nhầm upstream hoặc proxy phía sau trả 502.

Quy trình:

1. Lấy request ID và upstream_addr từ access log.
2. Đọc error log đúng timestamp.
3. Kiểm tra backend listener bằng ss.
4. Test kết nối từ network namespace của Nginx.
5. Gọi trực tiếp backend route bằng curl.
6. Kiểm tra backend log và process health.
7. Kiểm tra TLS/SNI nếu upstream dùng HTTPS.
8. So sánh một node Nginx khỏe và node lỗi.

### 8.2. HTTP 503 Service Unavailable

503 có thể do upstream group không còn server khả dụng, backend maintenance/overload, application chủ động trả 503, rate limit/gateway policy, health check loại backend khỏi pool hoặc proxy phía trước tạo 503.

Đọc upstream_status để xác định status đến từ upstream hay Nginx tạo. Kiểm tra no live upstreams, server state, health check và capacity. Không tăng retry nếu tất cả backend đang quá tải.

### 8.3. HTTP 504 Gateway Timeout

504 thường xuất hiện khi Nginx không nhận dữ liệu từ upstream trong khoảng timeout phù hợp:

- proxy_connect_timeout: thời gian thiết lập kết nối.
- proxy_send_timeout: khoảng giữa các lần ghi request tới upstream.
- proxy_read_timeout: khoảng giữa các lần đọc response từ upstream.

proxy_read_timeout không phải tổng deadline của response. Backend gửi dữ liệu đều đặn có thể chạy lâu hơn giá trị này; backend im lặng quá lâu giữa hai lần gửi có thể bị timeout.

Tìm cụm từ trong error log: while connecting to upstream, while sending request to upstream, while reading response header from upstream và while reading upstream. Giai đoạn lỗi định hướng nơi cần đo tiếp.

### 8.4. Đọc upstream timings

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| connect_time cao | Network, DNS, TCP/TLS handshake hoặc backend accept backlog |
| connect_time thấp, header_time cao | Backend xử lý trước response header hoặc dependency chậm |
| header_time thấp, response_time cao | Response body lớn/streaming chậm hoặc backend truyền chậm |
| Nhiều upstream attempts | Retry, backend lỗi hoặc timeout trước khi chọn server khác |
| Không có upstream_addr | Request có thể được xử lý tại Nginx, cache HIT hoặc bị chặn trước proxy |
| Một upstream IP lỗi nhiều hơn | Backend instance hoặc route tới IP đó có vấn đề |

Đối chiếu timing với application traces. Không lấy $request_time trừ $upstream_response_time làm thời gian chính xác của một tầng vì upload, download, buffering và retries cùng ảnh hưởng tổng thời gian.

### 8.5. Kiểm tra upstream group và retry

```nginx
upstream app_backend {
    server 10.0.0.21:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.22:8080 max_fails=2 fail_timeout=10s;
}

location / {
    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 30s;
    proxy_next_upstream error timeout http_502 http_503;
    proxy_next_upstream_tries 2;
    proxy_pass http://app_backend;
}
```

Các giá trị chỉ là ví dụ. Với Nginx Open Source, passive failure handling có semantics và giới hạn riêng; không coi max_fails là health check chủ động toàn diện. NGINX Plus có tính năng health check nâng cao theo edition/version.

Retry request không idempotent có thể gây xử lý lặp nếu backend đã thực hiện thao tác nhưng response bị mất. Kiểm tra semantics method, idempotency key và proxy_next_upstream trước khi thay đổi retry.

## 9. Điều tra DNS và upstream động

### 9.1. Hostname không resolve

Nếu error log báo host not found hoặc resolver timeout:

1. Kiểm tra hostname và DNS record.
2. Resolve từ host/container của Nginx.
3. Kiểm tra /etc/resolv.conf hoặc DNS config của Pod.
4. Kiểm tra firewall tới DNS resolver.
5. Kiểm tra TTL/cache.
6. Xác nhận upstream có thay IP sau deploy hay không.

DNS trên host có thể resolve nhưng container không resolve vì cấu hình resolver khác.

### 9.2. Resolver directive

```nginx
resolver 10.0.0.53 valid=30s;
resolver_timeout 5s;
```

Địa chỉ là placeholder. Dùng DNS resolver thực tế của network Nginx. Resolver directive không tự áp dụng cho mọi kiểu upstream hostname; xem semantics của proxy_pass và upstream module theo phiên bản.

### 9.3. Upstream thay IP sau deploy

Nếu backend service có IP động, cấu hình Nginx tĩnh có thể tiếp tục dùng địa chỉ cũ tùy cách resolve. Kiểm tra service discovery, DNS TTL, runtime resolver, reload policy, upstream membership và connection reuse/keepalive tới địa chỉ cũ.

Không reload toàn cụm chỉ vì một lookup thất bại; xác định phạm vi và cơ chế discovery trước.

## 10. Điều tra TLS/HTTPS theo từng chặng

### 10.1. Phân biệt hai kết nối TLS

```text
Client -- HTTPS --> NGINX -- HTTP --> Backend
                    |
                    +-- hoặc HTTPS --> Backend
```

TLS client-to-Nginx bảo vệ kết nối người dùng tới proxy. TLS Nginx-to-upstream bảo vệ kết nối proxy tới backend. Thành công ở chặng thứ nhất không chứng minh chặng thứ hai hoạt động.

### 10.2. Kiểm tra certificate phía client

```bash
openssl s_client -connect api.example.test:443 \
  -servername api.example.test \
  -showcerts
```

Kiểm tra certificate còn hạn, SAN có hostname được gọi, chain đầy đủ, CA client tin cậy, SNI chọn đúng virtual host/certificate và protocol/cipher phù hợp policy.

### 10.3. Kiểm tra TLS upstream

```nginx
proxy_ssl_server_name on;
proxy_ssl_name app.internal;
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
```

Giá trị minh họa. proxy_ssl_verify cần được bật theo policy và CA bundle phải đúng. Nếu verify tắt, Nginx có thể chấp nhận certificate không được xác thực; không dùng cách đó làm workaround mặc định.

### 10.4. Kiểm tra protocol negotiation

```bash
openssl s_client -connect api.example.test:443 \
  -servername api.example.test \
  -alpn h2,http/1.1
```

```bash
curl -v --http2 https://api.example.test/health
```

Xem ALPN và protocol thực tế. Một response 200 không chứng minh HTTP/2 được thương lượng; client có thể fallback HTTP/1.1.

### 10.5. Clock và certificate chain

Clock sai có thể làm certificate bị xem là chưa có hiệu lực hoặc hết hạn. Kiểm tra system time/NTP trên Nginx và backend. Nếu certificate chain thay đổi, kiểm tra CA bundle, intermediate certificate và SNI.

## 11. Điều tra upload, download và client chậm

### 11.1. Upload lỗi 413

Kiểm tra client_max_body_size tại tất cả proxy hop. Nginx có thể từ chối request trước khi gửi body tới upstream. So sánh kích thước request thực tế, Content-Length và policy ở gateway/application.

### 11.2. Upload chậm hoặc backend bị giữ connection

Kiểm tra proxy_request_buffering, client_body_buffer_size, client_body_temp_path, client_body_timeout, disk capacity/inode, backend first-byte receive time và upstream active connections.

Buffering on thường giúp backend không bị giữ connection theo tốc độ upload client, nhưng có thể dùng temporary storage. Buffering off stream body và có thể giữ upstream connection lâu.

### 11.3. Download chậm

Kiểm tra proxy_buffering, proxy_buffers/proxy_buffer_size, proxy_temp_path, proxy_max_temp_file_size, send_timeout, client bandwidth/socket send queue và backend response time.

Với buffering off, client chậm có thể tạo backpressure tới backend. Với buffering on, Nginx có thể ghi response dư ra temp file; cần theo dõi disk.

### 11.4. Client abort và 499

499 thường có nghĩa client đóng connection trước khi Nginx gửi xong. Kiểm tra client timeout/cancel, browser navigation, downstream network, download duration, timeout ở load balancer/CDN và backend có tiếp tục xử lý sau khi client ngắt không.

Nếu thao tác POST đã tới backend, client retry có thể lặp tác vụ. Cần idempotency ở application.

## 12. Điều tra cache, auth, rate limit và WAF

### 12.1. Cache

Nếu response không giống backend hoặc application log không có request, kiểm tra $upstream_cache_status, HIT/MISS/BYPASS/EXPIRED/STALE, cache key, proxy_cache_bypass, proxy_no_cache, validity và stale policy.

Cache HIT có thể là kết quả bình thường và application không nhận request. Không xóa cache production để điều tra trước khi hiểu tác động.

### 12.2. Authentication và authorization

Nếu status 401/403, xác định response do Nginx, auth service hay application tạo. Kiểm tra auth_request subrequest, status/latency auth upstream, header identity từ proxy tin cậy, token expiry/clock, allow/deny, WAF rule và application response.

Không log token để chẩn đoán. Dùng request ID và auth decision code an toàn.

### 12.3. Rate limiting

Nếu 429 tăng, kiểm tra limit_req_zone/limit_req, key thực tế, NAT/trusted real IP, rate/burst/delay/nodelay, $limit_req_status nếu version hỗ trợ, phạm vi zone local hay quota toàn cụm và rate-limit service nếu có.

Không tăng rate ngay khi có 429. Xác định đó là traffic hợp lệ, bot, key sai hoặc policy được thiết kế đúng.

### 12.4. WAF

Nếu request hợp lệ bị chặn, xem WAF audit log/rule ID, detection-only hay blocking mode, request mẫu đã redact, ruleset update và exclusion hẹp theo route/parameter nếu được phê duyệt. Test regression trước khi áp dụng.

Không tắt toàn bộ WAF chỉ để làm một request thành công. Ghi lại rule, phạm vi và lý do điều chỉnh.

## 13. Điều tra hiệu năng và cạn tài nguyên

### 13.1. CPU và worker

```bash
top
ps -o pid,ppid,%cpu,%mem,nlwp,args -C nginx
free -h
vmstat 1
```

CPU cao có thể do TLS handshake, compression, regex, WAF, logging, traffic spike hoặc xử lý request. So sánh worker CPU, request rate và route mix.

### 13.2. Connection và file descriptor

```bash
ss -s
ss -tanp
ulimit -n
cat /proc/<nginx-worker-pid>/limits
```

Nginx cần file descriptor cho client sockets, upstream sockets, log files và cache/temp files. worker_connections không phải giới hạn duy nhất; giới hạn process/OS và memory cũng ảnh hưởng.

### 13.3. Disk và temporary files

```bash
df -h
df -i
du -sh /var/cache/nginx
iostat -xz 1
```

Nếu dùng upload/download lớn, kiểm tra client body temp và proxy temp path. Disk đầy hoặc I/O latency cao có thể gây request chậm và lỗi ghi temp file.

### 13.4. Memory và buffers

Nhiều request đồng thời có thể cùng giữ buffer. Kiểm tra worker RSS, proxy_buffers/client_body_buffer_size, active requests, request/response buffering, temporary file activity, container memory limit và OOM events.

Không tăng buffers hàng loạt trước khi ước lượng concurrency nhân memory per request.

### 13.5. Backend capacity

Một Nginx node khỏe vẫn có thể làm backend quá tải nếu concurrency hoặc retry quá cao. Theo dõi upstream active connections, application worker/thread pool, queue length, database pool, backend CPU/memory, response latency, 5xx/timeout và retry count.

Giảm retry hoặc giới hạn concurrency có thể bảo vệ backend trong quá tải; thay đổi cần phù hợp semantics và availability objective.

## 14. Sử dụng metrics, logs và traces cùng nhau

### 14.1. Từ alert tới request

1. Metrics phát hiện 5xx hoặc p99 latency tăng.
2. Chọn service, route, node và khoảng thời gian.
3. Tìm request ID/trace ID trong access log.
4. Đọc error log của đúng Nginx node.
5. Mở trace để xác định span chậm.
6. So sánh upstream timing với application/dependency span.
7. Kiểm tra DNS/network/TLS nếu lỗi nằm trước application.

```text
Metric alert
    |
    v
Select service + route + time window
    |
    v
Find slow/error trace
    |
    v
Identify slow span / failing hop
    |
    v
Search logs by trace_id / request_id
    |
    v
Compare upstream and host metrics
    |
    v
Root cause hypothesis + evidence
```

### 14.2. Metric nào cần xem?

Requests/s và connection rate, 4xx/5xx/429 theo route, p50/p95/p99 latency, upstream connect/header/response time, active connections/worker load, cache hit ratio, rate-limit rejects, TLS handshake failures, disk free/inode/temp usage, CPU/memory/file descriptor, backend queue/DB pool/error rate.

### 14.3. Trace cho biết hop nào chậm

Một trace có thể cho thấy Edge Nginx span 40 ms, Gateway Nginx span 35 ms, Application span 1.8 s và Database span 1.6 s. Điều này hướng điều tra về dependency/database. Nếu không có application span, kiểm tra request có tới application không và app đã được instrument chưa.

### 14.4. Giới hạn của correlation

Request ID liên kết log theo quy ước; trace ID liên kết span. Không dùng trace ID làm metric label vì cardinality cao. Đồng bộ clock trên các node để timeline dễ đọc, nhưng ưu tiên ID để ghép request.

## 15. Thay đổi cấu hình an toàn trong sự cố

### 15.1. Một giả thuyết, một thay đổi

Ví dụ: error log cho thấy Nginx không thể ghi vào proxy temp path. Giả thuyết là permission hoặc mount read-only gây lỗi. Kiểm tra ownership, mount và security policy trước khi thay đổi; không đồng thời tăng buffer, đổi timeout và restart.

### 15.2. Kiểm tra trước reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
sudo systemctl status nginx
```

Chạy nginx -T với đúng binary/config path trước reload. Xác nhận service dùng đúng file và prefix. Reload chỉ sau khi test pass.

### 15.3. Reload khác restart

Reload gửi tín hiệu để master process đọc cấu hình mới và tạo worker mới; worker cũ hoàn tất request đang xử lý theo graceful shutdown. Restart dừng/khởi động service theo service manager và có thể tạo gián đoạn tùy unit/topology.

Nếu binary vừa được nâng cấp trên filesystem, reload cấu hình không nhất thiết kích hoạt executable mới trong process đang chạy. Cần dùng quy trình restart hoặc binary upgrade phù hợp với runbook.

### 15.4. Theo dõi ngay sau thay đổi

Sau reload, kiểm tra systemctl status/error log, gửi smoke request theo hostname/route, kiểm tra status/upstream address, so sánh latency/error rate, xác nhận worker mới hoạt động và theo dõi đủ thời gian để phát hiện lỗi theo tải.

### 15.5. Rollback

Nếu thay đổi làm lỗi tăng:

1. Dừng rollout hoặc ngừng áp dụng trên node tiếp theo.
2. Khôi phục config revision trước.
3. Chạy nginx -t.
4. Reload/restart theo loại thay đổi.
5. Test lại request mẫu.
6. Theo dõi metrics/logs.
7. Ghi lại nguyên nhân và bằng chứng.

Giữ diff và log của cấu hình lỗi để điều tra sau khi dịch vụ ổn định.

## 16. Lab: điều tra request thành công, backend chậm và backend không khả dụng

Lab dùng một Nginx instance và backend Node.js trên loopback. Mục tiêu là tạo ba triệu chứng khác nhau rồi lần theo access log, error log, cấu hình và kết nối.

### 16.1. Sơ đồ và cổng

```text
curl
 |
 v
NGINX 127.0.0.1:18093
 | access log + error log
 |
 v
Node.js 127.0.0.1:3210
   /ok       -> 200
   /missing  -> 404
   /slow     -> delay 5 seconds
   /fail     -> 500
```

| Thành phần | Địa chỉ/file |
| --- | --- |
| Nginx | 127.0.0.1:18093 |
| Node.js backend | 127.0.0.1:3210 |
| Nginx config | /tmp/nginx-troubleshoot/nginx.conf |
| Access log | /tmp/nginx-troubleshoot/access.log |
| Error log | /tmp/nginx-troubleshoot/error.log |
| Backend log | Terminal chạy Node.js |

### 16.2. Tạo thư mục

```bash
mkdir -p /tmp/nginx-troubleshoot
```

Dùng thư mục riêng để giữ PID và log của lab. Không sửa config hoặc log của Nginx production.

### 16.3. Tạo backend Node.js

Tạo file /tmp/nginx-troubleshoot/app.js:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const requestId = req.headers["x-request-id"] || "-";
  const url = new URL(req.url, "http://127.0.0.1");

  res.on("error", (error) => {
    console.log(JSON.stringify({
      time: new Date().toISOString(),
      requestId,
      event: "response-error",
      message: error.message
    }));
  });

  const finish = () => {
    const status =
      url.pathname === "/fail" ? 500 :
      url.pathname === "/missing" ? 404 : 200;

    const record = {
      time: new Date().toISOString(),
      requestId,
      method: req.method,
      path: url.pathname,
      status
    };

    console.log(JSON.stringify(record));
    if (res.destroyed) {
      console.log(JSON.stringify({
        time: new Date().toISOString(),
        requestId,
        event: "response-connection-closed"
      }));
      return;
    }
    res.writeHead(status, {
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
      "X-Request-ID": requestId
    });
    res.end(JSON.stringify(record) + "\n");
  };

  if (url.pathname === "/slow") {
    setTimeout(finish, 5000);
  } else {
    finish();
  }
});

server.listen(3210, "127.0.0.1", () => {
  console.log("troubleshooting lab backend listening on 127.0.0.1:3210");
});
```

Backend trả 200 cho /ok, 404 cho /missing, 500 cho /fail và trì hoãn 5 giây trước response của /slow.

Chạy backend:

```bash
node /tmp/nginx-troubleshoot/app.js
```

### 16.4. Tạo Nginx config

Tạo file /tmp/nginx-troubleshoot/nginx.conf:

```nginx
worker_processes 1;
pid /tmp/nginx-troubleshoot/nginx.pid;
error_log /tmp/nginx-troubleshoot/error.log info;

events {
    worker_connections 256;
}

http {
    log_format troubleshoot
        '$time_iso8601 '
        'request_id=$request_id '
        'connection=$connection '
        'remote=$remote_addr '
        'host=$host '
        'method=$request_method '
        'uri=$uri '
        'status=$status '
        'request_time=$request_time '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_header_time=$upstream_header_time '
        'upstream_response_time=$upstream_response_time';

    access_log /tmp/nginx-troubleshoot/access.log troubleshoot;

    upstream lab_backend {
        server 127.0.0.1:3210;
    }

    server {
        listen 127.0.0.1:18093;
        server_name troubleshoot.lab.test;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_connect_timeout 2s;
            proxy_send_timeout 5s;
            proxy_read_timeout 2s;
            proxy_pass http://lab_backend;
        }
    }
}
```

Nginx proxy_read_timeout đặt 2 giây trong khi backend /slow chờ 5 giây, để có thể quan sát 504. Các timeout chỉ dành cho lab.

### 16.5. Kiểm tra và khởi động

```bash
nginx -t -c /tmp/nginx-troubleshoot/nginx.conf
nginx -c /tmp/nginx-troubleshoot/nginx.conf
ss -lntp | grep -E '18093|3210'
```

Nếu cần prefix riêng, dùng tham số -p trỏ tới thư mục lab. Xác nhận Nginx và backend chỉ bind loopback.

### 16.6. Request thành công

```bash
curl --noproxy '*' -i \
  --resolve 'troubleshoot.lab.test:18093:127.0.0.1' \
  http://troubleshoot.lab.test:18093/ok
```

Kỳ vọng 200. Ghi X-Request-ID từ response và tìm cùng ID trong access log và backend log. Xác nhận upstream_addr là 127.0.0.1:3210.

### 16.7. Backend trả 404 và 500

```bash
curl --noproxy '*' -i http://127.0.0.1:18093/missing
curl --noproxy '*' -i http://127.0.0.1:18093/fail
```

Kỳ vọng /missing chuyển tiếp status 404 và /fail chuyển tiếp status 500 từ backend. Đọc upstream_status trong access log. Backend log cho biết request đã tới application.

### 16.8. Backend chậm tạo 504

```bash
curl --noproxy '*' -i http://127.0.0.1:18093/slow
```

Nginx chờ response header tối đa 2 giây theo proxy_read_timeout, trong khi backend chờ 5 giây. Kỳ vọng Nginx trả 504 và error log có thông điệp upstream timed out while reading response header.

Backend có thể tiếp tục xử lý callback sau khi Nginx đã đóng kết nối; timeout ở proxy không nhất thiết hủy logic nghiệp vụ đang chạy trong application.

### 16.9. Backend không khả dụng tạo 502

Dừng Node.js backend bằng Ctrl+C trong terminal của backend. Gửi lại:

```bash
curl --noproxy '*' -i http://127.0.0.1:18093/ok
```

Kỳ vọng Nginx trả 502 do connection refused. Access log có upstream_addr/status phù hợp; error log cho biết connect() failed.

Khởi động lại backend:

```bash
node /tmp/nginx-troubleshoot/app.js
```

Gửi lại /ok để xác nhận phục hồi.

### 16.10. Đọc log và đối chiếu request ID

```bash
tail -n 100 /tmp/nginx-troubleshoot/access.log
tail -n 100 /tmp/nginx-troubleshoot/error.log
```

Đối chiếu request_id, status, request_time, upstream_addr, upstream_status và upstream timings. Request /slow có thể không có upstream header time thành công vì Nginx timeout trước khi nhận response header. Request /ok có status upstream 200.

### 16.11. Kiểm tra kết nối trực tiếp tới backend

Khi backend đang chạy:

```bash
nc -vz 127.0.0.1 3210
curl -v --connect-timeout 2 http://127.0.0.1:3210/ok
```

Khi backend đã dừng, lặp lại để thấy khác biệt giữa TCP connection refused và HTTP response. Đây là cách phân biệt lỗi listener với lỗi route/application.

### 16.12. Thay đổi timeout và xác minh giả thuyết

Trong lab, đổi proxy_read_timeout từ 2s thành 6s:

```nginx
proxy_read_timeout 6s;
```

Kiểm tra rồi reload:

```bash
nginx -t -c /tmp/nginx-troubleshoot/nginx.conf
nginx -s reload -c /tmp/nginx-troubleshoot/nginx.conf
```

Gọi lại /slow. Nginx có thể chờ đủ 5 giây và trả 200. Điều này chỉ chứng minh timeout là điều kiện trực tiếp gây 504 trong lab; không có nghĩa tăng timeout luôn là cách sửa đúng trong production. Cần đánh giá backend latency và capacity.

### 16.13. Dọn lab

```bash
nginx -s quit -c /tmp/nginx-troubleshoot/nginx.conf
```

Dừng Node.js bằng Ctrl+C. Chỉ xóa thư mục /tmp/nginx-troubleshoot sau khi không còn cần log để phân tích. Không dùng lệnh cleanup toàn hệ thống trên máy dùng chung.

## 17. Ma trận triệu chứng và hướng điều tra

| Triệu chứng | Bằng chứng đầu tiên | Kiểm tra tiếp theo |
| --- | --- | --- |
| 404 ở một route | access log, server/location | root/alias, try_files, rewrite, backend route |
| 403 bất ngờ | access/error log, WAF audit | allow/deny, auth, WAF rule |
| 413 upload | request size, config hiệu lực | client_max_body_size từng hop |
| 429 tăng | limit status và key | rate/burst, real IP, quota scope |
| 499 tăng | request_time, client logs | client timeout, slow download, downstream network |
| 502 | error log và upstream_addr | listener, connect, reset, TLS upstream |
| 503 | upstream status/no live upstreams | health, maintenance, backend capacity |
| 504 | upstream timing và error log | connect/read timeout, application/dependency |
| TLS alert | handshake log và openssl s_client | SNI, SAN, chain, protocol, CA |
| Một node lỗi | node identity và config diff | process, DNS, network, disk, module |
| Latency tăng | p95/p99, upstream timings | backend trace, CPU, queue, disk, network |
| Upload chậm | request_time và body temp | buffering, client rate, disk I/O |
| Download chậm | response time và proxy temp | buffering, send_timeout, client bandwidth |
| Cache response cũ | cache status và key | validity, bypass, stale, purge policy |
| Log thiếu request | access_log path và log pipeline | request chưa hoàn tất, buffering, shipper lag |

## 18. Checklist trước khi kết luận sự cố

### Bằng chứng request

- [ ] Có timestamp và timezone.
- [ ] Có request ID/trace ID nếu được cấu hình.
- [ ] Có hostname, method, route và status.
- [ ] Đã xác định phạm vi client/node/route/upstream.
- [ ] Đã so sánh request lỗi với request thành công.

### Logs và config

- [ ] Đọc access log đúng instance.
- [ ] Đọc error log cùng thời điểm.
- [ ] Đối chiếu upstream address/status/timing.
- [ ] Xác nhận đúng binary và process.
- [ ] Chạy nginx -t với đúng config path/prefix.
- [ ] Đọc nginx -T và include hiệu lực.
- [ ] Xác định đúng server block và location.

### Kết nối và backend

- [ ] DNS resolve từ đúng network namespace.
- [ ] Nginx listener đúng IP/port.
- [ ] Upstream listener đang hoạt động.
- [ ] Route/firewall/security group phù hợp.
- [ ] TLS/SNI/CA được kiểm tra riêng từng hop.
- [ ] Backend log và health được đối chiếu.

### Thay đổi và xác minh

- [ ] Có giả thuyết gắn với bằng chứng.
- [ ] Chỉ thay đổi một nhóm nhỏ mỗi lần.
- [ ] Có config diff và rollback.
- [ ] nginx -t pass trước reload.
- [ ] Smoke test theo hostname/route đạt.
- [ ] Metrics/logs được theo dõi sau thay đổi.
- [ ] Ghi lại nguyên nhân, hành động và kết quả.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| Mọi 502 đều do application trả | Nginx có thể không kết nối được hoặc nhận response không hợp lệ |
| Mọi 504 đều sửa bằng tăng timeout | Cần xác định upstream/dependency chậm và khoảng I/O bị vượt |
| nginx -t pass chứng minh hệ thống khỏe | Nó chỉ kiểm tra config/load file, không test route/network/backend |
| nginx -T mặc định luôn là config đang chạy | Cần dùng đúng binary, prefix và config path của service |
| nginx -v cho biết version process đang chạy | Nó báo binary được gọi từ shell; process cũ có thể vẫn hoạt động |
| TCP connect thành công nghĩa là API khỏe | Cần kiểm tra HTTP route, status và payload |
| Host header đúng là đủ cho HTTPS | Còn cần SNI và certificate validation |
| Client-to-Nginx TLS thành công nghĩa upstream TLS tốt | Hai chặng TLS độc lập |
| Không có upstream_addr nghĩa backend down | Request có thể bị cache, auth, rate limit hoặc local return |
| Status cuối 200 nghĩa mọi backend khỏe | Retry có thể đã che một upstream attempt thất bại |
| 499 là lỗi do Nginx tạo response cho client | Đây là status log nội bộ cho client đóng kết nối |
| Tăng worker_connections luôn tăng capacity | File descriptor, memory, CPU và backend cũng giới hạn |
| Reload và restart giống nhau | Reload thay config; restart kích hoạt service process mới theo unit |
| Mọi request 404 đều do thiếu file | Có thể do virtual host, location, rewrite hoặc backend route |
| Xóa cache luôn là cách điều tra cache lỗi | Có thể gây backend surge và mất dữ liệu cache hữu ích |
| Tắt WAF/rate limit là cách xử lý 403/429 | Cần xác định rule/key và điều chỉnh phạm vi hẹp |
| Error log luôn có request ID | Ghép bằng timestamp, connection serial và access log nếu cần |
| Một lần curl từ laptop đủ kiểm tra upstream | Phải test từ network namespace của Nginx |
| Tăng timeout giải quyết client chậm | Có thể làm giữ connection và tài nguyên lâu hơn |
| Restart là bước đầu tiên của troubleshooting | Thu thập bằng chứng và xác định phạm vi trước khi thay đổi |

## 20. Bài tập thực hành

### Bài 1 — Phân loại status

Một route trả lần lượt 403, 404, 502 và 504 trong các thời điểm khác nhau. Với mỗi status, nêu bằng chứng đầu tiên và hai giả thuyết cần kiểm chứng.

### Bài 2 — Tìm config hiệu lực

Service dùng file config riêng qua tham số -c. Viết các lệnh xác định binary, process, service unit và chạy nginx -t/nginx -T đúng config.

### Bài 3 — Location sai

Một request /api/users bị chuyển tới static root thay vì upstream. Dùng thứ tự location matching và nginx -T để tìm nguyên nhân.

### Bài 4 — proxy_pass slash

Cho hai cấu hình proxy_pass có và không có URI /. Dự đoán URI upstream nhận được và thiết kế curl test để xác minh.

### Bài 5 — 502 connection refused

Error log ghi connect() failed (111: Connection refused) while connecting to upstream. Lập thứ tự kiểm tra DNS, listener, port, network namespace và backend process.

### Bài 6 — 504 upstream timeout

Access log có request_time 3 giây và upstream_response_time 2 giây. Error log ghi upstream timed out while reading response header. Nêu cách kiểm tra backend, dependency và timeout.

### Bài 7 — TLS hai chặng

Client kết nối HTTPS tới Nginx thành công nhưng Nginx nhận 502 khi gọi upstream HTTPS. Viết lệnh và directive cần kiểm tra cho TLS upstream, SNI và CA.

### Bài 8 — 499 và thao tác ghi

Một POST tạo tài nguyên có 499 ở edge nhưng backend log cho thấy transaction đã commit. Giải thích rủi ro retry và cách application bảo vệ idempotency.

### Bài 9 — Rate limit và NAT

Một văn phòng có nhiều người dùng chung public IP, tất cả nhận 429. Giải thích key theo IP, trusted real IP và quota theo account.

### Bài 10 — Cache HIT không có app log

Edge trả 200 và access log có cache HIT nhưng không tìm thấy request trong application. Giải thích vì sao đây có thể là hành vi đúng.

### Bài 11 — Lab backend chậm/down

Thực hiện lab: /ok trả 200, /slow tạo 504, dừng backend để tạo 502. Với mỗi trường hợp, ghi request ID, access log, error log và upstream timings.

### Bài 12 — Viết incident record

Tạo incident record gồm triệu chứng, phạm vi, timeline, bằng chứng, giả thuyết, thử nghiệm, thay đổi, kết quả, rollback và nguyên nhân gốc đã xác minh.

### Tiêu chí nghiệm thu

- Đi từ triệu chứng tới request cụ thể và xác định phạm vi ảnh hưởng.
- Đọc được access/error log và các upstream variables.
- Xác minh đúng binary, process và cấu hình hiệu lực.
- Giải thích đúng server_name, location matching, root/alias, rewrite và proxy_pass URI.
- Kiểm tra DNS, listener, route, firewall và kết nối từ đúng namespace.
- Phân biệt TLS client-to-Nginx và Nginx-to-upstream.
- Chẩn đoán 4xx/5xx dựa trên bằng chứng thay vì chỉ status.
- Dùng metrics/logs/traces để tìm hop gây lỗi/chậm.
- Thực hiện lab 200/404/500/504/502 và giải thích log.
- Thay đổi có kiểm soát, xác minh và rollback được.

## 21. Tài liệu tham khảo chính thức

- [NGINX Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): cấu trúc cấu hình, server và location.
- [NGINX Command-line Parameters](https://nginx.org/en/docs/switches.html): nginx -t, -T, -V, -c và -p.
- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html): process, error_log, load_module và core directives.
- [NGINX HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html): server_name, location, root, alias, try_files và timeout.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_pass, headers, timeout, buffering, retry và upstream variables.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream groups và server behavior.
- [NGINX Real IP Module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): trusted proxy và client address.
- [NGINX SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): TLS listener và certificate.
- [NGINX Logging](https://nginx.org/en/docs/http/ngx_http_log_module.html): access log và log_format.
- [curl Manual](https://curl.se/docs/manpage.html): verbose mode, timeout, resolve và HTTP test.
- [OpenSSL s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): kiểm tra TLS handshake, SNI và ALPN.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status và request/response semantics.
