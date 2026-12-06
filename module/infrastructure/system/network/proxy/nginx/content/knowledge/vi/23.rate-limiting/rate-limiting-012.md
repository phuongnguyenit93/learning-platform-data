# Ranh giới chia sẻ bộ đếm giữa worker và giữa nhiều máy Nginx

## 1. Vì sao phải hiểu bộ đếm được chia sẻ ở đâu?

Trong module **NETWORK_PROXY_NGINX**, Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Các phần mở rộng còn có cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi. Rate limiting bảo vệ backend khỏi burst và request quá dày, nhưng hiệu quả của policy phụ thuộc vào nơi lưu trạng thái bộ đếm.

Một cấu hình rate limit có thể trông giống nhau trên mọi máy, nhưng không có nghĩa mọi máy đang dùng chung một bộ đếm. Nginx có hai ranh giới quan trọng:

- **Giữa các worker của cùng một Nginx instance:** shared memory zone cho phép các worker dùng chung trạng thái.
- **Giữa các Nginx instance khác nhau:** mỗi instance có vùng nhớ riêng. Nginx Open Source không tự chia sẻ bộ đếm giữa nhiều máy hoặc nhiều container chỉ vì tên zone giống nhau.

```text
          Một Nginx instance
     +---------------------------+
     |       Shared zone         |
     |     per_ip: 10m           |
     |       counter A           |
     +-------------+-------------+
                   |
          +--------+--------+
          |        |        |
        Worker 1 Worker 2 Worker 3
          |        |        |
          +--------+--------+
                   |
                 Clients


        Hai Nginx instance độc lập

   NGINX A                         NGINX B
+----------------+             +----------------+
| Shared zone A  |             | Shared zone B  |
| counter A      |             | counter B      |
|                |             |                |
| Worker 1..N    |             | Worker 1..N    |
+----------------+             +----------------+
        |                              |
        +---------- Backend -----------+
```

Nếu một client được phân phối tới nhiều instance độc lập, mỗi instance có thể cho phép một phần burst riêng. Tổng lưu lượng thực tế vì thế có thể cao hơn giới hạn cấu hình trên một máy. Bài học này giải thích ranh giới đó, các cách đồng bộ trạng thái và cách kiểm thử để tránh nhầm lẫn giữa giới hạn cục bộ với quota toàn cụm.

Sau bài học, người học có thể:

1. Giải thích vai trò của shared memory zone trong limit_req và limit_conn.
2. Phân biệt trạng thái được chia sẻ giữa worker với trạng thái giữa nhiều Nginx instance.
3. Dự đoán ảnh hưởng của load balancing, sticky session và failover tới bộ đếm.
4. Cấu hình key, zone, rate, burst và limit_req đúng context.
5. Xác định khi nào cần NGINX Plus zone synchronization.
6. Thiết kế rate limit tập trung bằng API gateway hoặc dịch vụ dùng kho trạng thái chung.
7. Chọn key theo IP, API key, user hoặc tenant mà không tin dữ liệu client giả mạo.
8. Quan sát trạng thái limit, log, latency và dung lượng zone.
9. Kiểm thử hai Nginx instance độc lập và giải thích vì sao tổng quota khác một bộ đếm toàn cục.

## 2. Nginx rate limiting lưu trạng thái ở đâu?

### 2.1. limit_req_zone tạo shared memory zone

Chỉ thị **limit_req_zone** định nghĩa key, vùng nhớ chia sẻ và tốc độ cho thuật toán giới hạn request. Ví dụ:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:10m
        rate=10r/s;
}
```

Các thành phần:

- **$binary_remote_addr:** key định danh client theo địa chỉ IP ở dạng nhị phân.
- **zone=per_ip:10m:** tạo shared memory zone tên per_ip với kích thước 10 MB.
- **rate=10r/s:** đặt tốc độ trung bình 10 request mỗi giây cho mỗi key.

Zone này được các worker của cùng Nginx instance truy cập chung. Một request được worker 1 xử lý và request tiếp theo được worker 3 xử lý vẫn cập nhật cùng trạng thái cho key tương ứng.

Nếu không khai báo zone, Nginx không có vùng trạng thái chung để limit_req tham chiếu. Bộ đếm không phải một biến cục bộ được nhân bản riêng cho từng worker.

### 2.2. limit_req tham chiếu zone

Ví dụ:

```nginx
server {
    listen 8080;

    location /api/ {
        limit_req zone=per_ip burst=20 nodelay;
        proxy_pass http://app_backend;
    }
}
```

Chỉ thị **limit_req** sử dụng zone đã tạo ở HTTP context để áp dụng giới hạn cho request đi vào location. Có thể đặt limit_req trong http, server hoặc location context.

Một zone có thể được tham chiếu ở nhiều location. Khi cùng tham chiếu một zone, các location đó dùng chung trạng thái theo key trong cùng instance. Vì vậy, nếu muốn mỗi route có ngân sách riêng, hãy tạo zone riêng; nếu muốn cộng dồn lưu lượng của nhiều route theo cùng một key, có thể dùng chung zone.

### 2.3. Thuật toán leaky bucket

Nginx limit_req dùng thuật toán leaky bucket để điều tiết request theo tốc độ trung bình và cho phép burst có giới hạn.

- **rate** xác định tốc độ trung bình.
- **burst** xác định lượng request vượt tốc độ có thể được chấp nhận trong hàng đợi logic.
- **nodelay** cho phép các request trong burst được xử lý ngay thay vì chờ được làm chậm theo tốc độ.
- Request vượt khả năng của bucket bị từ chối.

Ví dụ:

```nginx
limit_req_zone $binary_remote_addr
    zone=per_ip:10m
    rate=5r/s;

server {
    location /api/ {
        limit_req zone=per_ip burst=10 nodelay;
        limit_req_status 429;
    }
}
```

nodelay không xóa phần dư đã phát sinh trong bộ đếm. Những request đến sau vẫn chịu ảnh hưởng của trạng thái bucket cho tới khi bucket rò hết phần dư theo rate đã cấu hình.

Nếu bỏ nodelay, request vượt tốc độ có thể bị trì hoãn để tuân theo nhịp xử lý. Điều đó làm giảm tốc độ chuyển tiếp nhưng giữ request chờ trong Nginx; cần cân nhắc timeout và số request đồng thời.

### 2.4. limit_conn cũng dùng shared memory zone

**limit_conn_zone** tạo zone để theo dõi số connection đồng thời theo key:

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=conn_per_ip:10m;
}
```

Áp dụng:

```nginx
location /downloads/ {
    limit_conn conn_per_ip 5;
}
```

Zone của limit_conn cũng được chia sẻ giữa các worker trong cùng instance. Tuy nhiên, limit_conn đếm connection đồng thời theo semantics của module, không phải số request mỗi giây. Theo tài liệu Nginx, với HTTP/2 và SPDY, mỗi request đồng thời được tính như một connection riêng cho giới hạn này. Vì vậy cần phân biệt số TCP connection với số request đồng thời khi chọn ngưỡng.

### 2.5. Phân biệt các loại giới hạn

| Cơ chế | Đếm gì? | Zone có tác dụng gì? |
| --- | --- | --- |
| limit_req_zone + limit_req | Tốc độ request theo key | Chia sẻ trạng thái rate giữa worker |
| limit_conn_zone + limit_conn | Connection đồng thời theo key | Chia sẻ trạng thái connection giữa worker |
| limit_rate | Tốc độ truyền response cho một request | Không phải bộ đếm request toàn cục |
| limit_rate_after | Ngưỡng dữ liệu trước khi giới hạn tốc độ truyền | Không phải quota request |
| API quota service | Request/operation theo policy nghiệp vụ | Có thể dùng store tập trung giữa nhiều gateway |

## 3. Ranh giới giữa các worker của một Nginx instance

### 3.1. Một zone, nhiều worker

Khi Nginx khởi động, master process tạo và quản lý worker processes. Shared memory zone được ánh xạ để các worker truy cập cùng một vùng trạng thái.

```text
                 Master process
                       |
                Shared memory zone
                 key = client IP
                       |
        +--------------+--------------+
        |              |              |
     Worker 1       Worker 2       Worker 3
        |              |              |
        +--------------+--------------+
                       |
              Same rate-limit state
```

Nếu key là IP của client A, mọi worker đều đọc và cập nhật cùng trạng thái cho IP đó. Số worker tăng không làm ngân sách 10r/s tự nhân lên thành 30r/s.

### 3.2. Tại sao cần zone thay vì biến riêng?

Nếu mỗi worker có bộ đếm riêng, client có thể nhận request ở nhiều worker và được hưởng nhiều ngân sách độc lập. Shared zone giải quyết vấn đề đó trong phạm vi một Nginx instance.

Không nên diễn giải rằng tất cả trạng thái trong Nginx đều tự động chia sẻ. Chỉ những module/directive được thiết kế dùng shared memory zone mới có semantics này. Biến request, biến worker hoặc cache ngoài zone có thể có vòng đời khác.

### 3.3. Nhiều location dùng chung zone

Ví dụ một client có thể gọi cả /login và /search:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=api_per_ip:10m
        rate=20r/s;

    server {
        location /login {
            limit_req zone=api_per_ip burst=5;
        }

        location /search {
            limit_req zone=api_per_ip burst=5;
        }
    }
}
```

Hai location tham chiếu cùng zone nên cùng tiêu thụ trạng thái theo key. Nếu cần ngân sách riêng cho login và search, khai báo hai zone khác nhau với rate và burst phù hợp.

Có thể áp dụng nhiều zone tại một location để kiểm tra nhiều chiều, ví dụ giới hạn theo IP và theo toàn bộ virtual host. Request phải thỏa các giới hạn được cấu hình.

### 3.4. Dung lượng zone và số lượng key

Zone cần lưu trạng thái cho từng key đã xuất hiện. Kích thước zone quyết định số lượng trạng thái có thể theo dõi; chi phí mỗi record phụ thuộc cấu trúc và nền tảng.

Khi zone gần đầy:

- Số lượng IP/API key/tenant duy nhất tăng làm tăng số record.
- Key có cardinality rất cao có thể gây áp lực lên shared memory.
- Nginx có cơ chế dọn trạng thái cũ khi cần cấp chỗ.
- Nếu không tạo được trạng thái mới sau khi xử lý vùng nhớ, request có thể bị lỗi.

Không chọn size chỉ dựa trên số MB mẫu. Ước lượng số key hoạt động, kiểm tra log và theo dõi zone trong tải thực tế. Tránh dùng URI đầy đủ hoặc giá trị ngẫu nhiên do client điều khiển làm key vì cardinality có thể tăng không giới hạn.

### 3.5. Cùng tên zone không có nghĩa cùng bộ nhớ trên host khác

Tên zone là định danh cấu hình trong phạm vi Nginx instance. Hai máy cùng khai báo:

```nginx
limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;
```

không tự động dùng chung 10 MB bộ nhớ. Mỗi Nginx process instance tạo shared memory riêng của nó.

Điều tương tự đúng với hai container chạy Nginx riêng, hai pod, hai VM hoặc hai master process độc lập, kể cả khi chúng cùng host và cùng đọc một file cấu hình.

## 4. Điều gì xảy ra khi có nhiều Nginx instance?

### 4.1. Mỗi instance có counter riêng

Giả sử một hệ thống có hai Nginx node sau load balancer:

```text
                  Client A
                     |
                     v
              External Load Balancer
                 /           \
                v             v
           NGINX A         NGINX B
          zone A           zone B
          10r/s             10r/s
                \             /
                 v           v
                 Application
```

Nếu Nginx A và B dùng zone độc lập, client A có thể có một bộ đếm tại A và một bộ đếm khác tại B.

Load balancer chỉ chọn node xử lý request. Nó không tự hợp nhất shared memory zone giữa các node.

### 4.2. Ví dụ ngân sách có thể nhân lên

Giả sử mỗi node đặt rate 10r/s cho cùng một IP:

| Số Nginx node | Rate cấu hình mỗi node | Tổng năng lực danh nghĩa nếu chia đều |
| --- | ---: | ---: |
| 1 | 10r/s | 10r/s |
| 2 | 10r/s | khoảng 20r/s |
| 3 | 10r/s | khoảng 30r/s |
| 4 | 10r/s | khoảng 40r/s |

Đây là phép minh họa về tổng ngân sách cục bộ, không phải cam kết throughput chính xác. Burst, delay, thuật toán phân phối, latency và trạng thái bucket làm kết quả thực tế khác nhau.

Nếu policy yêu cầu mỗi user chỉ được 10r/s trên toàn cụm, cấu hình 10r/s độc lập trên bốn node không đáp ứng yêu cầu đó.

### 4.3. Load balancing không phải state synchronization

Các thuật toán round-robin, least_conn, IP hash hoặc consistent hash quyết định request đi tới upstream/node nào. Chúng không sao chép counter của limit_req.

Ví dụ:

- Round-robin có thể phân tán request của một client sang nhiều Nginx node.
- IP hash có thể đưa cùng IP về một node trong điều kiện bình thường.
- Consistent hash có thể giữ affinity tốt hơn khi tập node thay đổi.
- Failover hoặc thay đổi membership có thể đưa client sang node khác với bộ đếm mới.

Định tuyến ổn định có thể giảm việc một client phân tán counter, nhưng không biến nhiều zone độc lập thành một counter toàn cục.

### 4.4. Sticky session chỉ tạo affinity

Sticky session hoặc IP affinity có thể khiến request của một client thường xuyên tới cùng node. Khi đó client thường gặp một counter cục bộ thay vì nhiều counter.

Tuy vậy:

- Client có thể thay đổi IP hoặc mạng.
- NAT có thể gộp nhiều user thành một IP.
- Load balancer có thể failover.
- Node có thể bị thay thế hoặc restart.
- Một client có thể có nhiều đường truy cập.
- Traffic có thể đi qua nhiều cụm hoặc region.

Sticky session không phải cơ chế quota toàn cụm. Không dùng nó làm bảo đảm cho giới hạn pháp lý, thanh toán hoặc quota cần tính chính xác.

### 4.5. Scale out và scale in làm thay đổi ngân sách

Khi thêm node, mỗi node mới có zone trống. Nếu không đồng bộ trạng thái, client có thể có thêm một ngân sách mới trên node đó. Khi xóa node, counter trên node biến mất cùng instance.

Do đó, autoscaling có thể làm tổng rate limit thay đổi theo số replica. Đây là lý do cần xác định rõ policy là:

- Giới hạn trên mỗi node.
- Giới hạn trên mỗi worker (không phải cách dùng shared zone thông thường).
- Giới hạn trên toàn bộ một Nginx instance.
- Giới hạn trên toàn cụm.
- Quota theo tài khoản hoặc tenant trên toàn sản phẩm.

## 5. Chọn key đúng trước khi bàn về chia sẻ

### 5.1. Giới hạn theo IP

Ví dụ phổ biến:

```nginx
limit_req_zone $binary_remote_addr
    zone=per_ip:10m
    rate=10r/s;
```

Dùng $binary_remote_addr thường tiết kiệm bộ nhớ hơn dạng text của địa chỉ. Đây là lựa chọn phù hợp để bảo vệ endpoint public khi chưa có identity đáng tin cậy.

Nhược điểm:

- Nhiều user sau NAT có thể dùng chung một IP.
- Mobile client có thể đổi IP.
- IPv6 privacy address có thể làm một user xuất hiện với nhiều địa chỉ.
- Một botnet có nhiều IP có thể phân tán lưu lượng.

### 5.2. Nginx đứng sau load balancer

Nếu Nginx nhận connection từ load balancer, $remote_addr có thể là địa chỉ của load balancer thay vì client. Cần cấu hình real IP module và chỉ tin các proxy đã xác định:

```nginx
http {
    set_real_ip_from 10.20.0.0/16;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=per_client:10m
        rate=10r/s;
}
```

Dải mạng trong ví dụ chỉ là placeholder. Thay bằng CIDR thực của load balancer/proxy tin cậy.

Không dùng set_real_ip_from 0.0.0.0/0 hoặc tin X-Forwarded-For từ mọi client. Nếu client có thể tự đặt header này, họ có thể giả mạo IP và né rate limit.

### 5.3. Giới hạn theo API key hoặc user

Rate limit theo user/API key hữu ích khi mỗi tài khoản có quota khác nhau. Nhưng key phải được xác minh và chuẩn hóa.

Không dùng trực tiếp một header do client tự gửi như X-User-ID làm key tin cậy. Client có thể đổi giá trị để tạo counter mới hoặc giả danh user khác.

Không nên dùng raw bearer token làm key vì token là secret, có thể dài và làm lộ credential trong cấu hình/log/diagnostic. Nếu cần key theo identity, hãy dùng một định danh không bí mật, ổn định và đã xác minh.

### 5.4. Thứ tự xử lý auth_request và limit_req

Một điểm dễ bỏ sót là thứ tự phase trong Nginx. limit_req chạy ở pre-access phase, trong khi auth_request đưa ra quyết định ở access phase. Vì vậy không nên giả định biến identity được gán bởi auth_request_set đã có sẵn khi limit_req tính key cho cùng request.

Cũng không được lấy header user do client gửi rồi coi đó là identity đã xác thực.

Nếu cần quota theo account sau xác thực, cân nhắc:

- Dịch vụ rate-limit tập trung được gọi sau bước xác thực.
- API gateway có pipeline authentication rồi authorization/quota đúng thứ tự.
- Một cơ chế identity đáng tin cậy đã tồn tại trước pre-access phase, được thiết kế và kiểm chứng rõ.
- Application hoặc service layer thực thi quota theo account/tenant.

### 5.5. Key rỗng và key có cardinality cao

Nginx không tính request có key rỗng vào zone. Nếu key được tạo từ biến có thể rỗng, request có thể không bị giới hạn như mong muốn.

Ví dụ cần xem xét:

- Header không bắt buộc có thể vắng mặt.
- Map không có default có thể trả chuỗi rỗng.
- Identity variable chưa được gán.
- Một route không có giá trị tenant.

Kiểm thử trường hợp key rỗng và định nghĩa rõ fallback. Không dùng key chứa dữ liệu do client tùy ý tạo với số lượng giá trị không giới hạn.

## 6. Cấu hình rate limit trong một instance

### 6.1. Zone theo IP và theo virtual host

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:10m
        rate=10r/s;

    limit_req_zone $server_name
        zone=per_vhost:1m
        rate=200r/s;

    server {
        listen 8080;
        server_name api.lab.test;

        location /api/ {
            limit_req zone=per_ip burst=20 nodelay;
            limit_req zone=per_vhost burst=100;
            limit_req_status 429;

            proxy_pass http://api_backend;
        }
    }
}
```

Zone per_ip chia sẻ trạng thái theo client IP giữa các worker. Zone per_vhost theo dõi tổng tốc độ của virtual host trong instance. Hai giới hạn cùng được áp dụng cho request vào location.

Đây vẫn là hai counter cục bộ trong một Nginx instance. Nếu có bốn instance, mỗi instance có per_ip và per_vhost riêng trừ khi có cơ chế đồng bộ hoặc dịch vụ tập trung.

### 6.2. Chế độ dry run

Trước khi chặn thật, có thể dùng:

```nginx
limit_req_dry_run on;
```

Dry run cho phép Nginx ghi nhận request vượt ngưỡng mà không thực hiện hành động delay/reject theo limit_req. Tính năng này cần phiên bản Nginx hỗ trợ; kiểm tra tài liệu đúng release.

Dry run hữu ích để ước lượng false positive và chọn rate/burst. Không xem nó là biện pháp bảo vệ hoàn chỉnh vì request vẫn được chuyển tiếp.

### 6.3. Chọn status code và log

Ví dụ:

```nginx
limit_req_status 429;
limit_req_log_level notice;
```

429 Too Many Requests giúp client nhận biết họ đã vượt giới hạn. Có thể trả Retry-After từ ứng dụng hoặc một policy response phù hợp nếu hệ thống biết thời điểm retry; không gán một giá trị cố định tùy tiện cho mọi key.

### 6.4. Theo dõi trạng thái rate limit

Có thể dùng biến $limit_req_status trong log format trên các phiên bản hỗ trợ:

```nginx
log_format rate_limit
    'remote=$remote_addr '
    'status=$status '
    'limit_status=$limit_req_status '
    'request="$request" '
    'request_time=$request_time '
    'request_id="$request_id"';

access_log /var/log/nginx/rate-limit.log rate_limit;
```

Các trạng thái thường gặp gồm PASSED, DELAYED, REJECTED và các trạng thái dry-run tương ứng. Kiểm tra version nếu biến chưa được hỗ trợ.

Không log Authorization, Cookie hoặc raw API key. Dùng request ID và identity không nhạy cảm nếu cần correlation.

## 7. Chia sẻ counter giữa nhiều Nginx node bằng NGINX Plus

### 7.1. Zone synchronization

NGINX Plus có cơ chế **Zone Synchronization** để đồng bộ trạng thái của shared memory zone giữa các Nginx instance trong một cluster. Với rate limiting, có thể dùng tham số sync trên zone khi phiên bản và module hỗ trợ.

Ví dụ minh họa:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:10m
        rate=10r/s
        sync;

    limit_conn_zone $binary_remote_addr
        zone=conn_per_ip:10m
        sync;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=per_ip burst=20 nodelay;
            limit_conn conn_per_ip 10;
            proxy_pass http://api_backend;
        }
    }
}
```

Tham số sync là tính năng NGINX Plus, không có sẵn trong Nginx Open Source. Cần kiểm tra release, subscription, module Zone Synchronization và hướng dẫn cấu hình cluster của vendor trước khi dùng.

### 7.2. Kênh zone_sync giữa các node

Zone Synchronization sử dụng một kênh cluster để trao đổi thay đổi trạng thái. Ví dụ cấu trúc stream minh họa:

```nginx
stream {
    server {
        listen 10.0.0.11:12345;

        zone_sync;
        zone_sync_server 10.0.0.12:12345;
        zone_sync_server 10.0.0.13:12345;
    }
}
```

Mỗi node cần cấu hình peer phù hợp với topology. Địa chỉ trong ví dụ chỉ minh họa. Cần đọc tài liệu NGINX Plus đúng phiên bản về listen address, peer membership, TLS, firewall và các tham số zone_sync.

Không mở cổng đồng bộ ra internet. Chỉ cho phép các node trong mạng quản trị/cluster tin cậy trao đổi dữ liệu đồng bộ.

### 7.3. Đồng bộ không đồng nghĩa một counter toàn cục đồng bộ tức thời

Zone sync truyền thay đổi giữa các node qua mạng. Trong lúc propagation, độ trễ mạng, node mất kết nối hoặc cluster thay đổi, các node có thể tạm thời quan sát trạng thái khác nhau.

Do đó, không coi zone synchronization là một giao dịch atomic toàn cụm cho quota có yêu cầu kế toán chính xác. Hãy đo độ trễ đồng bộ, thử network partition và kiểm tra hành vi khi node join/leave theo tài liệu release.

Với giới hạn bảo vệ chống burst thông thường, đồng bộ zone có thể hữu ích. Với quota tiền, số lượt mua, số giao dịch hoặc hạn mức phải chính xác, dùng hệ thống authoritative có thao tác atomic và audit phù hợp.

### 7.4. Điều kiện vận hành

Trước khi triển khai zone sync, xác định:

- Các node chạy NGINX Plus và phiên bản tương thích.
- Zone cần đồng bộ có cùng định nghĩa, tên và kích thước phù hợp.
- Cluster membership và peer address chính xác.
- Kênh đồng bộ được giới hạn mạng và bảo vệ.
- Monitoring cho trạng thái peer, sync lag và lỗi kết nối.
- Hành vi khi node tạm mất kết nối.
- Kịch bản node restart, scale out và scale in.
- Kế hoạch rollback nếu sync làm tăng latency hoặc tạo divergence.

Không bật sync cho mọi zone theo mặc định. Chỉ đồng bộ zone thực sự cần chia sẻ trạng thái và theo dõi chi phí mạng/CPU.

## 8. Dịch vụ rate limit tập trung cho Nginx Open Source

### 8.1. Khi cần quota toàn cụm

Nếu dùng Nginx Open Source và cần một quota chung giữa nhiều node, một dịch vụ bên ngoài có thể giữ trạng thái tập trung.

```text
Client
  |
  v
Load Balancer
  |
  +------------------+
  |                  |
  v                  v
NGINX A            NGINX B
  |                  |
  +--------+---------+
           |
           v
    Rate Limit Service
           |
           v
    Shared atomic store
       Redis / DB
           |
           v
     Allow / Reject
           |
           v
     Application
```

Mỗi Nginx hỏi dịch vụ rate limit với một key đã xác định. Dịch vụ thực hiện thao tác atomic trên kho trạng thái chung và trả allow/reject hoặc retry interval.

### 8.2. Token bucket tập trung

Một triển khai có thể dùng token bucket trong Redis hoặc một store hỗ trợ atomic operation:

- Key xác định account, tenant hoặc API key đã xác minh.
- Bucket có capacity tối đa.
- Token được bổ sung theo thời gian.
- Request tiêu thụ token.
- Lua script hoặc primitive atomic cập nhật token và timestamp.
- TTL dọn key không còn hoạt động.

Mọi node phải gọi cùng một authoritative service và cùng key normalization. Nếu mỗi node dùng một Redis riêng hoặc local cache không đồng bộ, quota lại bị chia nhỏ.

### 8.3. Lựa chọn nơi thực thi

Các cách tích hợp:

- API gateway có quota service tích hợp.
- Service mesh hoặc ingress controller có global rate limit service.
- Auth/authorization service trả thêm quyết định quota.
- Nginx gọi internal service qua auth_request hoặc module tích hợp phù hợp.
- Application layer kiểm tra quota trong giao dịch nghiệp vụ.

Không phải mọi cơ chế tích hợp đều có cùng thứ tự phase. Nếu auth_request và limit_req cùng tham gia, cần xác định rõ identity đã được xác thực ở thời điểm nào và quyết định quota diễn ra trước hay sau.

### 8.4. Trade-off của store tập trung

| Yếu tố | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Counter chung | Một quota cho nhiều Nginx node | Thêm network hop và latency |
| Atomic update | Tránh hai node cùng cấp vượt quota | Cần store hỗ trợ atomic operation |
| Central policy | Thay đổi rate theo user/tenant | Dịch vụ trở thành dependency quan trọng |
| Shared visibility | Dashboard và audit thống nhất | Cần bảo vệ dữ liệu và phân quyền truy cập |
| Consistency | Quota chính xác hơn local counters | Cần xử lý timeout, partition và retry |

### 8.5. Fail-open hay fail-closed?

Khi dịch vụ quota không khả dụng:

- **Fail-closed:** từ chối request vì không xác minh được quota. An toàn hơn cho tài nguyên/chi phí nhưng giảm availability.
- **Fail-open:** cho request đi tiếp. Giữ dịch vụ hoạt động nhưng có thể vượt quota.
- **Degraded policy:** áp dụng một giới hạn local dự phòng hoặc chỉ cho phép nhóm route/tenant nhất định.

Quyết định phụ thuộc hậu quả nghiệp vụ. Với endpoint có thể gây chi phí lớn hoặc thao tác tài chính, fail-open có thể tạo rủi ro nghiêm trọng. Với nội dung public ít nhạy cảm, degraded local limit có thể là lựa chọn chấp nhận được nếu đã được thiết kế và giám sát.

## 9. So sánh các chiến lược chia sẻ trạng thái

| Chiến lược | Worker trong một instance | Nhiều instance | Consistency | Phù hợp |
| --- | --- | --- | --- | --- |
| limit_req_zone local | Shared | Không tự chia sẻ | Nhất quán trong zone cục bộ | Chống burst tại từng Nginx |
| Sticky session/IP affinity | Không thay đổi zone | Không chia sẻ counter; chỉ giữ node | Phụ thuộc routing | Giảm di chuyển client giữa node |
| NGINX Plus zone sync | Shared | Có đồng bộ zone | Có propagation delay | Rate/connection state cần chia sẻ giữa NGINX Plus node |
| Central rate-limit service | Shared theo service | Shared qua store | Tùy atomic/consistency model | Quota user/tenant toàn cụm |
| Application quota | Theo implementation | Có thể dùng DB/store chung | Theo transaction nghiệp vụ | Hạn mức cần chính xác và audit |

### 9.1. Chọn theo yêu cầu

- Chống một IP gửi burst vào một Nginx instance: local shared zone thường đủ.
- Nhiều worker xử lý cùng virtual host: một zone dùng chung bảo đảm không nhân quota theo worker.
- Nhiều Nginx Plus node cần state propagation: đánh giá zone sync.
- Nhiều Nginx Open Source node cần quota chung: dùng rate-limit service/API gateway/store tập trung.
- Quota theo tài khoản, số giao dịch hoặc tiền: dùng hệ thống nghiệp vụ authoritative.
- Chỉ cần giảm tải cho từng node: per-node limit có thể phù hợp, nhưng đặt rate theo tổng replica và autoscaling.

## 10. Quan sát và vận hành

### 10.1. Log theo từng node

Mỗi instance nên ghi nhận:

- Node/instance ID.
- Client key đã chuẩn hóa hoặc hash an toàn.
- HTTP status.
- limit_req_status.
- Request URI đã loại bỏ query nhạy cảm nếu cần.
- Request time.
- Request ID.
- Zone/policy version.

Không log raw token, cookie hoặc API key. Nếu cần đối chiếu user, dùng subject ID đã xác minh hoặc hash có kiểm soát.

### 10.2. Metric cần theo dõi

- Request PASSED, DELAYED và REJECTED.
- Tỷ lệ 429 theo route và node.
- Request rate tổng và rate từng instance.
- Số key hoạt động và áp lực shared memory zone.
- CPU/worker load.
- Delay time và upstream latency.
- Số request tới rate-limit service.
- Latency/error rate của rate-limit service.
- Zone sync peer health và sync lag nếu dùng NGINX Plus.
- Sự kiện node join/leave và failover.

Một node có tỷ lệ REJECTED cao hơn nhiều node khác có thể là dấu hiệu load imbalance hoặc client affinity không như dự kiến.

### 10.3. Phân biệt local limit với global quota trong dashboard

Đặt tên metric rõ ràng:

- nginx_local_rate_limit_rejected
- cluster_rate_limit_rejected
- account_quota_rejected

Tên metric cần phản ánh phạm vi counter. Nếu gộp số liệu của nhiều node rồi gọi là global quota, dashboard có thể gây hiểu nhầm rằng hệ thống đã enforce một ngân sách chung.

### 10.4. Kiểm tra cấu hình thực tế

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -V 2>&1
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/rate-limit.log
```

Đường dẫn log tùy cấu hình. nginx -T có thể hiển thị hostname, internal address và cấu hình nhạy cảm; kiểm duyệt trước khi chia sẻ.

## 11. Lab A: chứng minh các worker dùng chung counter

Lab dùng một Nginx instance có nhiều worker. Các request cùng key được xử lý bởi nhiều worker nhưng cùng một shared zone.

### 11.1. Cấu hình Nginx

Tạo file nginx.conf:

```nginx
worker_processes 4;

events {
    worker_connections 1024;
}

http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:1m
        rate=1r/s;

    server {
        listen 127.0.0.1:18086;
        server_name local-limit.lab.test;

        location / {
            limit_req zone=per_ip burst=2 nodelay;
            limit_req_status 429;

            add_header X-Limit-Node local always;
            return 200 "served by local Nginx instance\n";
        }
    }
}
```

Zone per_ip được chia sẻ giữa bốn worker của cùng master process. Dù worker nào nhận request, key của client vẫn cập nhật vào cùng zone.

### 11.2. Kiểm tra và chạy

```bash
nginx -t -c ./nginx.conf
nginx -c ./nginx.conf
```

Nếu Nginx cần prefix riêng cho lab, dùng tham số -p với thư mục lab đã tạo. Không ghi đè cấu hình production.

Gửi nhiều request nhanh:

```bash
for i in 1 2 3 4 5 6; do
  curl --noproxy '*' -s -o /dev/null \
    -w '%{http_code}\n' \
    http://127.0.0.1:18086/
done
```

Với rate 1r/s và burst 2, một số request đầu có thể được nhận ngay; request vượt bucket bị trả 429. Số lượng chính xác phụ thuộc thời điểm gửi và trạng thái bucket.

### 11.3. Giải thích kết quả

Nếu mỗi worker có counter riêng, các request được phân phối qua bốn worker có thể được hưởng nhiều burst độc lập. Thực tế, tất cả worker dùng chung zone per_ip nên tổng hành vi được quyết định bởi một trạng thái theo key.

Đợi bucket hồi phục rồi thử lại:

```bash
sleep 4
curl --noproxy '*' -i http://127.0.0.1:18086/
```

Kỳ vọng request được chấp nhận sau khi trạng thái bucket đã giảm.

## 12. Lab B: hai Nginx instance có counter độc lập

Lab dùng Docker Compose để chạy hai container Nginx riêng. Hai instance cùng một file cấu hình nhưng mỗi container có shared memory zone riêng.

### 12.1. Tạo nginx.conf

```nginx
worker_processes 4;

events {
    worker_connections 1024;
}

http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:1m
        rate=1r/s;

    server {
        listen 80;
        server_name _;

        location / {
            limit_req zone=per_ip burst=2 nodelay;
            limit_req_status 429;
            return 200 "served\n";
        }
    }
}
```

Cả hai instance dùng zone tên per_ip. Tên giống nhau chỉ có ý nghĩa trong từng instance.

### 12.2. Tạo compose.yaml

```yaml
services:
  nginx-a:
    image: nginx:1.28.0
    container_name: nginx-rate-a
    ports:
      - "18086:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro

  nginx-b:
    image: nginx:1.28.0
    container_name: nginx-rate-b
    ports:
      - "18087:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
```

Trong môi trường thực tế, pin image theo version và digest đã được kiểm thử. Lab dùng tag minh họa; có thể thay bằng image Nginx được tổ chức phê duyệt.

### 12.3. Khởi động hai instance

```bash
docker compose up -d
docker compose ps
docker exec nginx-rate-a nginx -t
docker exec nginx-rate-b nginx -t
```

Hai container có master process, worker processes và shared memory riêng. Không có cơ chế đồng bộ zone trong cấu hình này.

### 12.4. Gửi burst tới node A

```bash
for i in 1 2 3 4 5 6; do
  curl --noproxy '*' -s -o /dev/null \
    -w '%{http_code}\n' \
    http://127.0.0.1:18086/
done
```

Quan sát request được chấp nhận và request bị 429 khi vượt burst/rate của node A.

### 12.5. Gửi burst tới node B ngay sau đó

```bash
for i in 1 2 3 4 5 6; do
  curl --noproxy '*' -s -o /dev/null \
    -w '%{http_code}\n' \
    http://127.0.0.1:18087/
done
```

Node B có zone riêng nên trạng thái của node A không tự động được áp dụng ở B. B có thể cho phép burst riêng cho cùng key.

Đây là bằng chứng hai Nginx instance không dùng chung counter chỉ nhờ có cùng zone name và cùng file cấu hình.

### 12.6. Quan sát và dọn lab

```bash
docker logs nginx-rate-a
docker logs nginx-rate-b
docker compose down
```

Nếu cần log chi tiết, thêm access_log và log_format vào lab config. Dọn container sau khi thử; không chạy cấu hình lab trên port production.

## 13. Kiểm thử các tình huống scale và failover

### 13.1. Load balancer phân phối request

Gửi request qua một load balancer trước hai node. Theo dõi node nào xử lý mỗi request. Nếu client đi qua cả hai node, mỗi node có counter riêng và có thể cho phép thêm burst.

Không chỉ nhìn tổng số HTTP 429. Ghi node ID để biết request đã đi qua instance nào.

### 13.2. Sticky session

Bật IP affinity ở load balancer rồi lặp lại test. Có thể thấy client thường chỉ tiêu thụ counter của một node. Sau đó mô phỏng failover sang node còn lại: node mới có trạng thái local khác.

Kết luận: affinity giảm phân tán counter trong điều kiện ổn định, nhưng không thay thế đồng bộ state.

### 13.3. Thêm replica

Thêm một Nginx instance mới với zone local trống. Đưa traffic vào node mới và quan sát client có thể nhận một burst mới. Autoscaling vì thế có thể làm tổng ngân sách local tăng.

### 13.4. Node mất kết nối

Với zone sync hoặc external store, thử ngắt kết nối giữa node và cơ chế đồng bộ trong môi trường staging. Quan sát:

- Node có tiếp tục xử lý request không?
- Counter có bị stale không?
- Khi kết nối phục hồi, trạng thái được cập nhật thế nào?
- Có burst vượt giới hạn trong giai đoạn partition không?
- Alert có phát hiện sync lag hoặc store outage không?

Không thực hiện network partition test trên production nếu chưa có kế hoạch kiểm soát tác động.

## 14. Chẩn đoán sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Tổng request vượt rate cấu hình khi scale nhiều node | Mỗi node có zone local riêng | Ghi node ID, so sánh counter từng instance |
| Nhiều worker nhưng rate không bị nhân lên | Shared zone đang hoạt động đúng | Xác nhận các location cùng tham chiếu zone |
| Client nhận 429 dù tổng traffic thấp | Key bị gộp, NAT hoặc burst quá nhỏ | Kiểm tra key, remote address và burst |
| Client né được giới hạn bằng đổi header | Dùng key từ header không đáng tin | Xác minh real IP/identity và key source |
| Một node reject nhiều hơn node khác | Load imbalance hoặc affinity | Metric theo node và upstream distribution |
| Sau failover client được burst mới | Node đích có counter local khác | Kiểm tra stickiness và zone sync |
| Zone đầy hoặc nhiều key bị thay thế | Cardinality cao hoặc zone quá nhỏ | Kiểm tra key design và shared memory size |
| Dry run không chặn request | Đây là behavior dự kiến | limit_req_dry_run |
| limit_req không hoạt động ở location | Sai context hoặc zone name | nginx -T và error log |
| Zone sync không hoạt động | Thiếu sync parameter, module, peer hoặc network | NGINX Plus version, zone_sync status, firewall |
| Các node có quyết định khác nhau gần ngưỡng | Sync propagation delay hoặc partition | Sync lag, peer health và request timing |
| Quota user không đúng | Key chưa được xác thực hoặc auth phase chạy sau limit_req | Kiểm tra request phase và identity source |
| Backend vẫn nhận request vượt ngưỡng | Route không áp dụng limit_req hoặc dry run | Location selection, config dump và status |
| Redis/global limiter timeout | External service hoặc store không khỏe | Latency, timeout, connection pool, fail policy |

### 14.1. Quy trình điều tra

1. Xác định policy là per-worker, per-instance hay global cluster.
2. Xác định key và nơi key được tạo.
3. Xác nhận zone được khai báo và tham chiếu đúng.
4. Dùng nginx -T để kiểm tra cấu hình hiệu lực.
5. Ghi node ID để xác định request đã đi qua instance nào.
6. Đối chiếu limit status và HTTP status.
7. Kiểm tra load balancer, affinity và failover.
8. Nếu dùng NGINX Plus, kiểm tra sync parameter, peer state và sync lag.
9. Nếu dùng external store, kiểm tra atomic operation, latency và fail policy.
10. Kiểm tra cardinality, zone size và log khi có lỗi cấp phát trạng thái.

### 14.2. Lệnh quan sát

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -V 2>&1
sudo tail -n 100 /var/log/nginx/rate-limit.log
sudo tail -n 100 /var/log/nginx/error.log
docker compose ps
docker logs nginx-rate-a
docker logs nginx-rate-b
```

Đường dẫn log tùy cấu hình. Không chia sẻ raw API key, token hoặc cookie trong log.

## 15. Nguyên tắc thiết kế policy

### 15.1. Đặt tên policy theo phạm vi

Đặt tên thể hiện rõ ranh giới:

- per_ip_local: giới hạn theo IP trong một Nginx instance.
- per_vhost_local: giới hạn tổng virtual host trong một instance.
- per_account_global: quota theo account trên toàn cụm do dịch vụ tập trung quản lý.

Không đặt tên global cho một zone local. Tên dễ hiểu giúp vận hành tránh giả định sai về phạm vi.

### 15.2. Tính tổng ngân sách khi scale

Nếu giới hạn local là R và có N node độc lập, tổng ngân sách danh nghĩa có thể tiến gần N × R khi traffic phân tán đều. Đặt local limit thấp hơn để tạo một guardrail cho từng node có thể hữu ích, nhưng không thay thế quota toàn cụm.

### 15.3. Tách guardrail khỏi business quota

Dùng Nginx local rate limit để bảo vệ worker, connection và upstream khỏi burst. Dùng quota service/application để kiểm soát hạn mức nghiệp vụ như số lượt gửi SMS, tạo tài nguyên, thanh toán hoặc API calls theo gói.

Hai lớp có thể cùng hoạt động: local limit bảo vệ hạ tầng; global quota bảo vệ policy tài khoản.

### 15.4. Định nghĩa fail policy trước khi sự cố xảy ra

Với mỗi cơ chế, ghi rõ:

- Khi zone local đầy thì hành vi là gì?
- Khi zone sync mất kết nối thì node tiếp tục thế nào?
- Khi Redis/API limiter timeout thì fail-open hay fail-closed?
- Có local fallback limit không?
- Ai nhận alert?
- Có thể disable policy tạm thời trong phạm vi nào?
- Làm sao audit các request đã được cho qua trong degraded mode?

### 15.5. Kiểm tra sau deploy

Sau khi thay đổi rate policy hoặc số replica:

- So sánh 429 trước/sau.
- So sánh request rate từng node và toàn cụm.
- Kiểm tra client NAT và proxy IP.
- Kiểm tra burst ở giờ cao điểm.
- Đo latency do delay hoặc external limiter.
- Kiểm tra failover và node replacement.
- Xác nhận quota global vẫn đúng sau scale out/in.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| Mỗi worker có counter riêng | Các worker cùng instance dùng shared memory zone |
| Tên zone giống nhau trên hai máy nghĩa là cùng bộ đếm | Tên zone không chia sẻ bộ nhớ giữa instance |
| Tăng worker_processes làm tăng rate limit | Không, các worker dùng chung zone |
| Round-robin tự đồng bộ counter | Sai, nó chỉ phân phối request |
| IP hash bảo đảm quota toàn cụm | Sai, nó chỉ tạo affinity và có thể đổi node khi failover |
| Sticky session thay thế zone sync | Sai, trạng thái vẫn nằm cục bộ |
| Nginx Open Source tự đồng bộ limit_req zone giữa máy | Sai, cần giải pháp đồng bộ/dịch vụ ngoài hoặc tính năng NGINX Plus phù hợp |
| NGINX Plus zone sync là transaction toàn cục atomic | Không nên giả định; propagation và network delay vẫn cần được tính đến |
| limit_conn và limit_req cùng đo request rate | Sai, một cái theo connection đồng thời, một cái theo tốc độ request |
| $http_x_user_id là key an toàn | Sai nếu client có thể tự đặt header |
| auth_request_set luôn có sẵn cho limit_req cùng request | Sai, limit_req chạy ở pre-access phase trước auth_request access phase |
| Key rỗng vẫn bị tính vào zone | Request có key rỗng không được tính |
| Zone càng nhỏ càng tốt | Zone quá nhỏ có thể không theo dõi đủ key hoạt động |
| Per-node 10r/s đồng nghĩa global 10r/s | Sai khi có nhiều node với counter độc lập |
| Local rate limit thay thế business quota | Sai, quota nghiệp vụ cần state và policy phù hợp |

## 17. Bài tập thực hành

### Bài 1 — Ranh giới worker

Một Nginx instance có 8 worker và một limit_req_zone theo IP. Giải thích vì sao client không có 8 lần ngân sách rate limit.

### Bài 2 — Hai instance độc lập

Hai Nginx node cùng khai báo zone per_ip:10m và rate 10r/s. Mô tả điều gì xảy ra khi load balancer chia request của một client sang cả hai node.

### Bài 3 — Sticky session và failover

Giải thích vì sao IP affinity có thể khiến kết quả trông giống global limit trong điều kiện ổn định, nhưng không bảo đảm quota khi node failover.

### Bài 4 — Thiết kế key

So sánh key theo IP, API key, user ID và tenant ID. Với từng loại, nêu rủi ro spoofing, NAT, cardinality và thời điểm identity có sẵn trong request phase.

### Bài 5 — Zone capacity

Một API public nhận nhiều địa chỉ IP duy nhất trong thời gian ngắn. Giải thích ảnh hưởng của cardinality tới shared memory zone và cách chọn size/TTL/cleanup phù hợp.

### Bài 6 — NGINX Plus zone sync

Lập sơ đồ hai node NGINX Plus, cấu hình rate zone có sync và kênh zone_sync. Nêu các điều kiện cần kiểm tra khi peer mất kết nối.

### Bài 7 — Rate limit tập trung

Thiết kế dịch vụ token bucket dùng Redis atomic operation để giới hạn 100 request/phút theo account trên ba Nginx node. Nêu cách xử lý timeout và key identity.

### Bài 8 — Kiểm thử local/global

Dùng hai Nginx container trong lab. Gửi burst tới node A rồi node B. Ghi status HTTP và giải thích tại sao node B có ngân sách riêng.

### Bài 9 — Quan sát và cảnh báo

Thiết kế dashboard phân biệt local rejected và global quota rejected. Đề xuất cảnh báo cho node reject bất thường, zone sync lag và rate-limit service timeout.

### Bài 10 — Chọn kiến trúc theo nghiệp vụ

Chọn giải pháp cho ba tình huống: chống bot burst theo IP, giới hạn API calls theo gói user trên nhiều region, và giới hạn số giao dịch thanh toán. Giải thích phạm vi counter và yêu cầu consistency.

### Tiêu chí nghiệm thu

- Giải thích đúng shared memory zone giữa worker.
- Phân biệt local state của từng Nginx instance.
- Dự đoán được tác động của round-robin, sticky session, scale out và failover.
- Cấu hình limit_req_zone, limit_req và limit_conn_zone đúng context.
- Chọn key an toàn, tránh spoofing và key cardinality cao.
- Hiểu thứ tự pre-access/access khi phối hợp rate limit với auth_request.
- Phân biệt local rate limit, NGINX Plus zone sync và central rate-limit service.
- Hiểu giới hạn consistency của đồng bộ qua mạng.
- Thực hiện được lab hai instance độc lập và đọc status.
- Thiết kế logging, monitoring, fail policy và quota phù hợp nghiệp vụ.

## 18. Tài liệu tham khảo chính thức

- [NGINX HTTP Limit Req Module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): limit_req_zone, limit_req, burst, delay, dry run và status.
- [NGINX HTTP Limit Conn Module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): limit_conn_zone và limit_conn.
- [NGINX Core Module — shared memory zones](https://nginx.org/en/docs/ngx_core_module.html): cấu hình vùng nhớ chia sẻ và module context.
- [NGINX Plus — Zone Synchronization](https://docs.nginx.com/nginx/admin-guide/high-availability/zone_sync/): đồng bộ shared memory zone giữa các NGINX Plus instance.
- [NGINX Real IP Module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): xác định địa chỉ client sau trusted proxy.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): chuyển tiếp request tới upstream.
- [Redis programmability](https://redis.io/docs/latest/develop/programmability/): thực hiện logic atomic bằng server-side scripts/functions.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): định nghĩa HTTP 429 Too Many Requests.
