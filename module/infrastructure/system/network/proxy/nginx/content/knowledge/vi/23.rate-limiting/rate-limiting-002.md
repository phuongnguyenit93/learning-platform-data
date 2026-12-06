# Xác định khóa giới hạn theo IP, tài khoản hoặc thông tin đáng tin cậy

Trong module **NETWORK_PROXY_NGINX**, Nginx thường tiếp nhận request từ nhiều client trước khi chuyển tới backend. Khi áp dụng rate limiting, câu hỏi đầu tiên không chỉ là giới hạn bao nhiêu request mỗi giây, mà là **request nào thuộc cùng một đối tượng cần giới hạn**. Đối tượng đó được xác định bằng khóa (key) của zone.

Directive **limit_req_zone** tạo vùng nhớ dùng chung và liên kết một khóa với tốc độ xử lý. Khóa có thể dựa trên địa chỉ IP, tài khoản, tenant, API key ID hoặc tổ hợp các định danh. Chọn khóa sai có thể khiến nhiều người dùng hợp lệ dùng chung hạn mức, một người dùng tạo nhiều khóa để né giới hạn, hoặc attacker tự chọn giá trị khiến zone đầy.

Nginx có thể giới hạn theo IP ngay tại lớp proxy bằng biến **$binary_remote_addr**. Giới hạn theo tài khoản đòi hỏi định danh đã được xác thực và đáng tin cậy. Một header như **X-User-ID** do client tự gửi không phải identity đã xác minh. Nếu Nginx nhận identity từ một authentication gateway phía trước, gateway phải ghi đè header do client gửi và Nginx chỉ nhận traffic từ gateway tin cậy.

Một điểm dễ cấu hình sai là thứ tự xử lý request: **limit_req chạy ở preaccess phase, còn auth_request chạy ở access phase**. Vì vậy, biến được gán bằng **auth_request_set** sau khi auth subrequest hoàn tất thường chưa sẵn sàng khi limit_req đánh giá khóa của request đó. Không nên dùng biến này làm khóa account limit trong cùng request. Với NGINX Plus JWT module cũng cần xác minh thời điểm claim variable sẵn sàng ở release đang dùng; không giả định claim đã được xác minh trước preaccess. Có thể xác thực tại gateway trước Nginx hoặc thực hiện quota tài khoản ở auth/application service.

Bài học tập trung vào **thiết kế khóa rate limiting theo IP, tài khoản và thông tin đáng tin cậy**, cách xác định IP thật phía sau reverse proxy, tạo khóa tổng hợp, quản lý cardinality và shared memory, đồng thời kiểm thử hành vi bằng Nginx. Nội dung gắn với rate limiting, reverse proxy, authentication, upstream, logging và vận hành API.

Sau bài này, bạn có thể:

- Giải thích vai trò của key trong **limit_req_zone** và thuật toán leaky bucket.
- Chọn **$binary_remote_addr** cho giới hạn theo IP.
- Phân biệt địa chỉ kết nối với IP client được khôi phục từ trusted proxy.
- Cấu hình **real_ip_header**, **set_real_ip_from** và **real_ip_recursive** an toàn.
- Nhận diện rủi ro khi tin X-Forwarded-For hoặc identity headers do client tự gửi.
- Chọn account ID, tenant ID hoặc API key ID đã được xác thực làm khóa.
- Tạo khóa tổng hợp để tách tenant, account, virtual host hoặc nhóm API.
- Phân biệt giới hạn theo IP, account, tenant và cặp IP-account.
- Hiểu vì sao auth_request_set không phải nguồn khóa account an toàn cho limit_req trong cùng request.
- Ước lượng cardinality, dung lượng shared memory và tác động của khóa có giá trị biến thiên.
- Kết hợp nhiều limit zones, burst, dry-run và logging.
- Dựng lab có trusted gateway giả lập để kiểm tra giới hạn theo account và tenant.

## 1. Rate limit key quyết định ai dùng chung hạn mức

Nginx rate limiting không tự hiểu user, account hay tenant. Nó nhận một chuỗi key từ biến cấu hình và lưu trạng thái cho key đó trong shared memory zone.

```nginx
limit_req_zone $binary_remote_addr zone=per_ip:20m rate=10r/s;
```

Trong ví dụ, mọi request có cùng địa chỉ IP sau khi xử lý real IP sẽ dùng chung trạng thái. Một request từ IP khác dùng trạng thái khác.

Nếu key là account ID:

```nginx
limit_req_zone $trusted_account_id zone=per_account:20m rate=5r/s;
```

thì các request có cùng account ID chia sẻ hạn mức. Tuy nhiên, biến **$trusted_account_id** phải đến từ nguồn đáng tin cậy và phải có sẵn tại thời điểm Nginx đánh giá limit key.

### 1.1. Key không phải tên hiển thị

Một key tốt thường là định danh ổn định, ngắn và không chứa dữ liệu cá nhân không cần thiết:

- IP dạng binary.
- Subject ID dạng opaque.
- Tenant ID nội bộ.
- API key ID, không phải secret API key.
- Tổ hợp tenant ID và subject ID.

Không nên dùng email, tên hiển thị, bearer token, session cookie hoặc chuỗi query dài làm key. Các giá trị đó có thể nhạy cảm, dễ thay đổi hoặc tạo quá nhiều key.

### 1.2. Nhiều request cùng key dùng chung trạng thái

Nếu một tài khoản mở nhiều kết nối hoặc dùng nhiều thiết bị, tất cả request có cùng account key đều tiêu thụ cùng hạn mức. Đây thường là điều mong muốn khi bảo vệ backend theo account.

Ngược lại, nếu dùng IP key, nhiều người dùng cùng mạng NAT có thể bị gom chung. Một văn phòng, trường học, mạng di động hoặc carrier-grade NAT có thể có rất nhiều người dùng sau một public IP.

### 1.3. Một request có thể chịu nhiều giới hạn

Có thể áp dụng đồng thời giới hạn tổng theo IP, theo account, theo tenant và theo service. Mỗi zone bảo vệ một phạm vi khác nhau. Nếu bất kỳ zone nào từ chối request, request bị từ chối.

Ví dụ, giới hạn theo IP giảm flood ở lớp edge; giới hạn theo account ngăn cùng một tài khoản né giới hạn bằng cách đổi IP; giới hạn theo tenant bảo vệ tài nguyên dùng chung của tenant.

## 2. Cơ chế limit_req và shared memory zone

### 2.1. limit_req_zone

Directive **limit_req_zone** khai báo vùng nhớ và tốc độ:

```nginx
limit_req_zone KEY zone=ZONE_NAME:SIZE rate=RATE;
```

| Thành phần | Vai trò |
|---|---|
| KEY | Chuỗi định danh request được nhóm chung |
| ZONE_NAME | Tên vùng nhớ dùng chung |
| SIZE | Dung lượng shared memory |
| RATE | Tốc độ cho mỗi key, ví dụ 10r/s hoặc 600r/m |

Directive này chỉ đặt trong context **http**. Zone được chia sẻ giữa worker process của cùng một Nginx instance.

### 2.2. limit_req

```nginx
limit_req_zone $binary_remote_addr zone=per_ip:20m rate=10r/s;

server {
    location /api/ {
        limit_req zone=per_ip burst=20 nodelay;
        proxy_pass http://api_backend;
    }
}
```

**limit_req** dùng thuật toán leaky bucket để điều tiết tốc độ request. Rate xác định nhịp xử lý cho mỗi key; burst cho phép một lượng request vượt nhịp trung bình trong khoảng ngắn.

### 2.3. rate, burst và nodelay

Ví dụ rate 10r/s cho phép nhịp trung bình 10 request mỗi giây trên mỗi key. **burst=20** cho phép tối đa 20 request vượt nhịp cơ sở được xếp hàng/điều tiết.

```nginx
limit_req zone=per_ip burst=20;
```

Không dùng nodelay thì request vượt rate có thể bị delay để duy trì tốc độ. Với:

```nginx
limit_req zone=per_ip burst=20 nodelay;
```

request trong phạm vi burst được chuyển tiếp ngay thay vì chờ theo tốc độ rò. Chúng vẫn được tính vào trạng thái bucket, nên request tiếp theo có thể bị delay hoặc reject cho đến khi bucket hồi phục.

Không bật nodelay chỉ để giảm latency. Nó cho phép backend nhận một burst tức thời; chọn burst dựa trên khả năng chịu tải thực tế.

### 2.4. Status code và logging

Mặc định, Nginx trả 503 khi request bị limit_req từ chối. API thường muốn trả 429:

```nginx
limit_req_status 429;
limit_req_log_level notice;
```

Client có thể xử lý 429 bằng backoff. Nginx không tự biết chính xác thời gian chờ cho mọi tình huống; nếu cần Retry-After, ứng dụng hoặc policy gateway phải cung cấp giá trị hợp lý.

### 2.5. Nhiều zone trong cùng location

```nginx
location /api/ {
    limit_req zone=per_ip burst=30 nodelay;
    limit_req zone=per_account burst=10;
    limit_req zone=per_tenant burst=100;
    proxy_pass http://api_backend;
}
```

Mỗi request phải đáp ứng tất cả giới hạn đang áp dụng.

### 2.6. Quy tắc kế thừa limit_req

Các directive **limit_req** ở cấp cha chỉ được kế thừa nếu cấp hiện tại không khai báo bất kỳ limit_req directive nào. Nếu một location khai báo một limit_req, đừng giả định nó vẫn tự động kế thừa các limit_req khác từ server context.

Khi cần nhiều chính sách, khai báo tất cả zone cần thiết tại cùng context hoặc include cấu hình có chủ đích rồi kiểm tra bằng **nginx -T**.

## 3. Chọn khóa theo IP

Địa chỉ IP là khóa đơn giản nhất và có thể áp dụng trước khi xác thực người dùng.

### 3.1. Dùng $binary_remote_addr

```nginx
limit_req_zone $binary_remote_addr zone=per_ip:20m rate=10r/s;
```

**$binary_remote_addr** biểu diễn địa chỉ client dưới dạng binary có độ dài cố định: 4 byte với IPv4 và 16 byte với IPv6. Nó tiết kiệm không gian key so với biểu diễn textual **$remote_addr**.

Nginx dùng giá trị $remote_addr hiện tại để tạo biến binary tương ứng. Nếu Real IP module thay đổi remote address dựa trên trusted proxy, giá trị binary phản ánh địa chỉ đã khôi phục.

### 3.2. Dùng $remote_addr

```nginx
limit_req_zone $remote_addr zone=per_ip_text:20m rate=10r/s;
```

Cách này dễ đọc khi quan sát key nhưng key dạng textual có độ dài thay đổi. Với zone lớn và nhiều IP, binary address thường gọn hơn.

### 3.3. Hạn chế của IP key

IP không luôn đại diện cho một người dùng:

- Nhiều người dùng có thể chia sẻ một IP NAT.
- Người dùng di động có thể đổi IP khi chuyển mạng.
- IPv6 privacy address có thể thay đổi theo thiết bị/chính sách hệ điều hành.
- Botnet phân tán có thể gửi từ nhiều IP.
- VPN/proxy có thể làm nhiều người dùng cùng xuất hiện từ một egress IP.
- Một attacker có thể tạo nhiều nguồn IP khác nhau.

Giới hạn theo IP phù hợp để giảm abuse ở lớp edge, nhưng không thay thế account-level quota, authentication hoặc anti-abuse controls.

### 3.4. IPv4, IPv6 và virtual host

**$binary_remote_addr** hỗ trợ cả IPv4 và IPv6. Nếu muốn nhóm IPv6 theo prefix, cần thiết kế rõ ràng và kiểm thử theo real IP/address normalization; không tự cắt chuỗi địa chỉ tùy tiện. Nhóm theo prefix có thể gom nhiều người dùng hợp lệ trong cùng mạng.

Nếu cùng một Nginx phục vụ nhiều virtual host với chính sách độc lập, có thể tạo key kết hợp:

```nginx
limit_req_zone "$server_name|$binary_remote_addr"
    zone=per_vhost_ip:30m
    rate=10r/s;
```

Cùng một IP trên hai server_name sẽ có hai key khác nhau. Nếu muốn hạn mức IP dùng chung toàn instance, chỉ dùng binary remote address.

## 4. Xác định IP thật phía sau load balancer hoặc reverse proxy

Khi Nginx đứng sau load balancer, **$remote_addr** mặc định có thể là IP của load balancer. Nếu tất cả request đến từ một địa chỉ proxy, giới hạn theo IP sẽ gom mọi client thành một key.

Để khôi phục client IP, cần cấu hình Real IP module và chỉ tin proxy đã biết.

### 4.1. X-Forwarded-For

Một proxy thường gửi:

```http
X-Forwarded-For: 198.51.100.24, 10.10.0.12
```

Header có thể chứa chuỗi địa chỉ qua nhiều hop. Tuy nhiên, client cũng có thể tự gửi X-Forwarded-For. Vì vậy không thể tin header chỉ vì tên của nó.

### 4.2. Khai báo proxy tin cậy

```nginx
http {
    set_real_ip_from 10.20.0.0/16;
    set_real_ip_from 192.0.2.10;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=per_client_ip:20m
        rate=10r/s;
}
```

Các địa chỉ trên là ví dụ. Thay bằng subnet/IP thực của load balancer hoặc reverse proxy được quản lý.

- **set_real_ip_from** xác định địa chỉ hoặc mạng proxy được tin cậy.
- **real_ip_header** chọn header chứa địa chỉ cần khôi phục.
- **real_ip_recursive on** cho phép tìm địa chỉ client cuối cùng không thuộc các proxy tin cậy trong chuỗi.

Real IP module có thể không được build trong mọi binary. Kiểm tra package/build trước khi dùng.

### 4.3. Vì sao phải giới hạn set_real_ip_from?

Không cấu hình tin mọi nguồn tùy tiện. Nếu bất kỳ client nào có thể tự khai X-Forwarded-For và Nginx tin header đó, attacker có thể đổi IP key trong mỗi request để né giới hạn.

Chỉ tin IP/subnet của proxy thực sự kiểm soát header.

### 4.4. Proxy phía trước phải làm sạch header

Load balancer nên xóa X-Forwarded-For do client gửi hoặc chuẩn hóa chuỗi theo một quy tắc rõ ràng rồi thêm địa chỉ kết nối thật. Nếu proxy giữ nguyên dữ liệu client có thể giả mạo, Nginx không thể tự suy ra đâu là địa chỉ thật chỉ bằng cách đọc header.

Giới hạn mạng cũng quan trọng: Nginx origin chỉ nên nhận traffic từ proxy tin cậy nếu kiến trúc yêu cầu proxy là điểm vào duy nhất.

### 4.5. $realip_remote_addr

Sau khi Real IP module thay đổi **$remote_addr**, biến **$realip_remote_addr** giữ địa chỉ peer ban đầu đã kết nối tới Nginx. Có thể log cả hai:

```nginx
log_format client_ip
    'client="$remote_addr" '
    'peer="$realip_remote_addr" '
    'request="$request" '
    'status=$status';
```

Nếu remote address và peer address giống nhau, có thể request đi trực tiếp hoặc proxy không được áp dụng theo cấu hình. Nếu khác nhau, kiểm tra trusted proxy chain và header.

### 4.6. X-Real-IP và PROXY protocol

Một số load balancer gửi X-Real-IP hoặc PROXY protocol thay vì X-Forwarded-For. Dùng đúng **real_ip_header** và cấu hình listener tương ứng. Với PROXY protocol, listener phải bật proxy_protocol và Real IP module phải đọc đúng nguồn. Không trộn cấu hình header/protocol khi chưa kiểm tra upstream thực tế.

## 5. Chọn khóa theo tài khoản

Account-level limit giúp bảo vệ backend theo principal đã xác thực, bất kể người dùng đổi IP hoặc mở nhiều thiết bị.

### 5.1. Định danh tài khoản nên ổn định

Nên dùng một ID nội bộ ổn định như subject ID hoặc account ID đã được auth system xác minh. Tránh dùng:

- Email có thể đổi.
- Username có thể đổi hoặc trùng tenant.
- Tên hiển thị.
- Raw bearer token.
- Session cookie.
- JWT jti nếu muốn giới hạn theo account qua nhiều token.

Nếu token được refresh hoặc rotate, account ID vẫn giữ nguyên nên hạn mức tiếp tục áp dụng cho cùng principal.

### 5.2. Không tin header do client tự gửi

Ví dụ sau không an toàn nếu Nginx nhận trực tiếp từ Internet:

```nginx
limit_req_zone $http_x_user_id zone=per_user:20m rate=5r/s;
```

Client có thể gửi X-User-ID: alice, rồi request tiếp theo gửi X-User-ID: bob hoặc một chuỗi ngẫu nhiên. Attacker tự chọn key nên có thể né hạn mức hoặc làm tăng số lượng key.

Header chỉ có thể dùng làm account key khi nó được một thành phần tin cậy tạo/ghi đè sau authentication và đường vào Nginx được giới hạn đúng.

### 5.3. Trusted identity gateway

```mermaid
flowchart LR
    C[Client] --> G[Trusted authentication gateway]
    G -->|Verify token and policy| G
    G -->|Overwrite verified tenant and subject headers| N[Nginx rate limiter]
    N -->|Apply IP and account zones| B[API backend]
    N -->|Reject 429| C
```

Gateway xác minh token trước khi chuyển request. Nó xóa các identity headers do client gửi và tự đặt giá trị đã xác minh. Nginx chỉ nhận traffic từ gateway, ví dụ qua private network, firewall hoặc mTLS.

### 5.4. Ví dụ account key từ trusted gateway

Giả sử gateway gửi:

```http
X-Edge-Tenant: tenant-a
X-Edge-Subject: user-42
```

Nginx có thể tạo khóa tổng hợp:

```nginx
map "$http_x_edge_tenant:$http_x_edge_subject" $account_limit_key {
    default "";
    ~^([A-Za-z0-9_-]+):([A-Za-z0-9_-]+)$ "$1:$2";
}

limit_req_zone $account_limit_key
    zone=per_account:20m
    rate=5r/s;
```

Map chỉ chấp nhận ID theo alphabet đã quy định. Header rỗng hoặc không hợp lệ tạo key rỗng và không được account zone tính. Điều này chỉ an toàn khi Nginx chỉ nhận request từ gateway đã xác thực; nếu client có thể gọi thẳng Nginx và tự gửi header, account limit có thể bị né.

### 5.5. Vì sao cần tenant + subject?

Subject có thể chỉ duy nhất trong phạm vi một issuer hoặc tenant. Nếu hai tenant đều có user ID 42 mà key chỉ là 42, họ dùng chung hạn mức ngoài ý muốn.

```text
tenant-a:user-42
tenant-b:user-42
```

Dùng delimiter và alphabet có kiểm soát để tránh nhập nhằng khi ghép chuỗi.

### 5.6. API key

Nếu API dùng API key, giới hạn theo **API key ID** đã xác minh hoặc customer/account sở hữu key. Không dùng raw secret key làm zone key. Secret có thể lộ qua cấu hình/log/debug và thường được rotate; ID ổn định hơn.

API gateway cần kiểm tra key trước khi gán identity. Header chứa key ID do client gửi cũng không đủ tin cậy nếu chưa được xác minh.

## 6. Ranh giới phase: auth_request_set và limit_req

Đây là điểm quan trọng khi ghép xác thực với rate limiting trong cùng Nginx request.

### 6.1. Thứ tự phase liên quan

Nginx xử lý request qua các phase. Với hai module thường dùng:

- **limit_req** kiểm tra giới hạn trong preaccess phase.
- **auth_request** gọi auth subrequest trong access phase.
- **auth_request_set** gán biến từ kết quả subrequest sau khi auth request được xử lý.

Do preaccess chạy trước access, biến được auth_request_set gán trong access phase thường chưa có giá trị khi limit_req đánh giá zone key.

### 6.2. Ví dụ dễ mắc lỗi

```nginx
http {
    limit_req_zone $auth_user zone=per_account:20m rate=5r/s;

    server {
        location /api/ {
            auth_request /_auth;
            auth_request_set $auth_user $upstream_http_x_auth_user;

            limit_req zone=per_account burst=10;
            proxy_pass http://api_backend;
        }
    }
}
```

Không dựa vào cấu hình này để đảm bảo giới hạn theo user đã xác thực. limit_req có thể đánh giá key trước khi $auth_user được gán; key rỗng sẽ không được tính. Kết quả là account limit không hoạt động như mong đợi.

### 6.3. Cách xử lý an toàn

1. **Xác thực tại gateway phía trước Nginx.** Gateway xác minh JWT, ghi đè tenant/account headers và chuyển request tới Nginx qua mạng tin cậy. Khi request vào Nginx, identity đã có sẵn trước preaccess.
2. **Đặt account quota ở auth service hoặc application.** Sau khi xác thực, service dùng account ID và một store dùng chung như Redis/database để tính quota.
3. **Dùng gateway/API management layer có hỗ trợ authenticated identity rate limit.** Xác minh rõ phase và behavior của sản phẩm/version.

Có thể vẫn áp dụng IP rate limit ở Nginx trước authentication để giảm flood và bảo vệ auth service.

### 6.4. NGINX Plus JWT variables

NGINX Plus JWT module có thể cung cấp claim variables theo release. Tuy nhiên, không mặc định rằng claim variable đã được xác minh và sẵn sàng trước preaccess. Kiểm tra tài liệu module, phase behavior và thử nghiệm trên đúng release. Nếu không chứng minh được thứ tự, đặt account quota ở lớp đã xác thực trước Nginx hoặc ở ứng dụng.

### 6.5. Không dùng payload decode làm identity

Không tự Base64URL decode phần JWT payload rồi dùng sub làm rate key trước khi xác minh signature. Attacker có thể tự tạo token payload với sub tùy ý. Dùng dữ liệu chưa xác minh để keying có thể cho phép né giới hạn hoặc làm đầy zone.

## 7. Khóa tổng hợp và phạm vi giới hạn

### 7.1. IP + virtual host

```nginx
limit_req_zone "$server_name|$binary_remote_addr"
    zone=ip_per_vhost:30m
    rate=10r/s;
```

Cùng một IP ở hai virtual host dùng hai trạng thái khác nhau.

### 7.2. Tenant + account

```nginx
map "$http_x_edge_tenant:$http_x_edge_subject" $tenant_account_key {
    default "";
    ~^([A-Za-z0-9_-]+):([A-Za-z0-9_-]+)$ "$1:$2";
}

limit_req_zone $tenant_account_key
    zone=tenant_account:30m
    rate=5r/s;
```

Dùng khi chính sách quota áp dụng cho từng account trong tenant.

### 7.3. Tenant riêng

```nginx
map $http_x_edge_tenant $tenant_key {
    default "";
    ~^[A-Za-z0-9_-]+$ $http_x_edge_tenant;
}

limit_req_zone $tenant_key
    zone=per_tenant:20m
    rate=100r/s;
```

Giới hạn tenant bảo vệ tài nguyên dùng chung của một khách hàng lớn. Account-level limit riêng vẫn cần để một account không chiếm toàn bộ quota tenant.

### 7.4. Một key ghép không thay thế nhiều zone

Nếu tạo key tenant+account, mỗi cặp có hạn mức riêng. Nó không tự giới hạn tổng traffic của tenant. Tenant có thể tạo nhiều account và tổng traffic vượt mong muốn.

Muốn giới hạn cả tenant lẫn account, tạo hai zone riêng và áp dụng cả hai:

```nginx
limit_req_zone $tenant_key
    zone=per_tenant:20m
    rate=100r/s;

limit_req_zone $tenant_account_key
    zone=per_account:30m
    rate=5r/s;

location /api/ {
    limit_req zone=per_tenant burst=200 nodelay;
    limit_req zone=per_account burst=10 nodelay;
    proxy_pass http://api_backend;
}
```

### 7.5. Route class thay vì full URI

Nếu muốn chính sách khác nhau cho nhóm endpoint, dùng một biến route class có số lượng giá trị hữu hạn. Không thêm full URI hoặc query string vào key khi URI chứa ID ngẫu nhiên.

```nginx
map $uri $route_class {
    default "general";
    ~^/api/login "login";
    ~^/api/search "search";
    ~^/api/export "export";
}
```

Có thể ghép route class với account key nếu policy thực sự cần. Mỗi route class tạo một key mới cho mỗi account, làm tăng số lượng state.

## 8. Những khóa không nên dùng

| Khóa | Rủi ro |
|---|---|
| Raw X-Forwarded-For từ Internet | Client có thể tự thay đổi để né giới hạn |
| X-User-ID do client gửi | Spoof account identity |
| Raw Authorization/JWT | Mỗi token có thể tạo key mới; lưu credential trong shared memory |
| Session cookie | Nhạy cảm, đổi theo session, dễ tăng cardinality |
| Query string | Có thể chứa token, search terms hoặc ID ngẫu nhiên |
| Full request URI | Nhiều key cho từng resource ID và query |
| User-Agent | Client tự thay đổi, không định danh user |
| Referer | Có thể thiếu hoặc giả mạo |
| $request_id | Mỗi request là một key khác, vô hiệu hóa rate limiting |
| $connection | Thay đổi theo connection; không phải principal ổn định |

### 8.1. Raw token không phải account ID

Nếu dùng toàn bộ bearer token làm key, mỗi lần refresh/rotate token tạo key mới. Một người dùng có thể có nhiều token đồng thời và nhận nhiều hạn mức. Đồng thời, zone giữ giá trị credential trong bộ nhớ.

Dùng subject/account ID đã xác minh hoặc để auth/application service quản lý quota.

### 8.2. Header do client gửi không tự trở thành trusted

Đặt tên header là X-Verified-User không khiến nó đáng tin. Chỉ trust khi gateway thực sự xác minh, ghi đè header và Nginx có network boundary bảo vệ.

### 8.3. Key có cardinality quá cao

Nếu key có thể nhận hàng triệu giá trị ngẫu nhiên, attacker có thể tạo state mới liên tục. Shared zone tiêu thụ bộ nhớ và có thể bị eviction hoặc không cấp phát được state mới.

Hãy kiểm soát alphabet, chiều dài và nguồn tạo key. Dùng map để giới hạn tập giá trị khi phù hợp, đồng thời từ chối hoặc không cho qua request thiếu identity theo policy.

## 9. Shared memory, cardinality và sizing

### 9.1. Zone dùng chung giữa worker

```nginx
limit_req_zone $binary_remote_addr
    zone=per_ip:20m
    rate=10r/s;
```

Vùng per_ip được chia sẻ giữa worker process trong cùng Nginx instance. Nếu có 8 worker, không phải mỗi worker có một zone 20 MB độc lập.

### 9.2. Bộ nhớ cho mỗi key

Nginx lưu trạng thái cho từng key. Kích thước thực tế phụ thuộc kiến trúc và metadata; tài liệu Nginx mô tả state khoảng 64 byte trên hệ 32-bit và 128 byte trên hệ 64-bit, chưa tính toàn bộ overhead của cấu trúc vùng nhớ.

Không lấy con số này làm phép tính chính xác tuyệt đối. Dùng nó để ước lượng ban đầu, sau đó đo theo phiên bản và tải thật.

### 9.3. Ước lượng cardinality

Các câu hỏi cần trả lời:

- Có bao nhiêu key hoạt động đồng thời?
- Key mới xuất hiện với tốc độ bao nhiêu?
- Một key tồn tại bao lâu sau request cuối?
- Attacker có tạo key ngẫu nhiên được không?
- Zone có dùng chung với nhiều route không?
- Có nhiều Nginx node độc lập không?

Zone theo IP có thể có hàng trăm nghìn IP hoạt động; zone theo account có thể có hàng triệu account. Cần sizing theo cardinality thực tế và overhead, không chỉ nhìn rate.

### 9.4. Zone đầy

Khi zone thiếu bộ nhớ, Nginx có thể loại các state ít được dùng gần đây để tạo chỗ. Nếu không thể cấp phát state, request có thể bị lỗi. Key design có cardinality cao có thể làm rate limiting không ổn định ngay cả khi rate/burst hợp lý.

Theo dõi error log và số lượng request bị từ chối bất thường. Không giải quyết bằng cách tăng zone vô hạn nếu nguyên nhân là key attacker-controlled.

### 9.5. Zone không chia sẻ giữa nhiều máy

Shared memory chỉ chia sẻ trong một Nginx instance trên một máy/process group. Nếu có ba Nginx node độc lập, mỗi node có zone riêng. Một account có thể nhận hạn mức trên từng node.

Nếu cần global quota xuyên nhiều node/region, dùng API gateway có distributed rate limit hoặc application/auth service với store phân tán. Không coi cùng tên zone trên nhiều máy là một kho chung.

## 10. Áp dụng IP và account limit cùng lúc

Cấu hình production minh họa giả định request đã đi qua trusted authentication gateway. Gateway ghi đè identity headers và Nginx chỉ nhận traffic từ subnet gateway.

```nginx
http {
    set_real_ip_from 10.20.0.0/16;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    map "$http_x_edge_tenant:$http_x_edge_subject" $account_limit_key {
        default "";
        ~^([A-Za-z0-9_-]+):([A-Za-z0-9_-]+)$ "$1:$2";
    }

    limit_req_zone $binary_remote_addr
        zone=per_client_ip:30m
        rate=20r/s;

    limit_req_zone $account_limit_key
        zone=per_account:30m
        rate=5r/s;

    limit_req_zone $http_x_edge_tenant
        zone=per_tenant:20m
        rate=100r/s;

    limit_req_status 429;
    limit_req_log_level notice;

    upstream api_backend {
        server 10.30.0.11:8080;
        server 10.30.0.12:8080;
    }

    server {
        listen 443 ssl;
        server_name api.example.test;

        ssl_certificate /etc/nginx/tls/api/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/api/privkey.pem;

        location /api/ {
            limit_req zone=per_client_ip burst=40 nodelay;
            limit_req zone=per_tenant burst=200 nodelay;
            limit_req zone=per_account burst=10 nodelay;

            proxy_set_header Host $host;
            proxy_set_header X-Authenticated-Tenant $http_x_edge_tenant;
            proxy_set_header X-Authenticated-Subject $http_x_edge_subject;
            proxy_set_header Authorization "";

            proxy_pass http://api_backend;
        }
    }
}
```

Cấu hình chỉ minh họa. Trong production, cần firewall/security group giới hạn nguồn tới Nginx, hoặc mTLS giữa gateway và Nginx. Nếu Nginx có thể nhận request trực tiếp từ client, các X-Edge headers không đáng tin và account/tenant zone có thể bị giả mạo.

### 10.1. Vì sao vẫn cần IP zone?

IP zone bảo vệ trước authentication và giới hạn một nguồn tạo quá nhiều request. Account zone bảo vệ principal sau khi gateway đã xác thực. Hai lớp giải quyết hai vấn đề khác nhau.

### 10.2. Vì sao có tenant zone?

Một tenant có thể có nhiều account. Per-account limit không ngăn tổng traffic của tenant vượt quota. Tenant zone áp dụng giới hạn tổng, còn account zone giữ công bằng giữa người dùng trong tenant.

### 10.3. Backend chỉ tin identity từ gateway

Nginx nên ghi đè identity headers gửi tới backend. Backend phải chỉ nhận traffic từ Nginx hoặc gateway tin cậy. Nếu client có thể gọi thẳng backend và tự gửi X-Authenticated-Subject, rate limiting và authorization ở proxy có thể bị bỏ qua.

## 11. Dry-run, logging và quan sát

### 11.1. Dry-run

```nginx
limit_req_dry_run on;
```

Trong dry-run, Nginx ghi nhận request vượt giới hạn nhưng không thực sự từ chối theo zone đó. Tính năng này hữu ích khi đánh giá rate/burst với traffic thật trước khi bật enforcement. Kiểm tra phiên bản Nginx hỗ trợ directive này.

### 11.2. Trạng thái limit_req

Biến **$limit_req_status** có thể ghi trạng thái xử lý, gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| PASSED | Request qua giới hạn |
| DELAYED | Request bị delay |
| REJECTED | Request bị từ chối |
| DELAYED_DRY_RUN | Đáng lẽ bị delay nhưng đang chạy dry-run |
| REJECTED_DRY_RUN | Đáng lẽ bị từ chối nhưng đang chạy dry-run |

Biến này được bổ sung ở các phiên bản Nginx mới hơn; kiểm tra release trước khi đưa vào log format.

### 11.3. Log không chứa credential

```nginx
log_format rate_limit
    'time="$time_iso8601" '
    'client="$remote_addr" '
    'peer="$realip_remote_addr" '
    'host="$server_name" '
    'request="$request" '
    'status=$status '
    'limit="$limit_req_status" '
    'request_time=$request_time';

access_log /var/log/nginx/rate-limit.log rate_limit;
```

Không ghi Authorization, cookie, raw JWT, API secret hoặc toàn bộ identity header. Nếu cần phân tích account-level throttling, dùng request ID, tenant/account pseudonymous ID đã được bảo vệ hoặc metric tổng hợp.

### 11.4. Metrics

Theo dõi tổng request, tỷ lệ 2xx/4xx/5xx, số 429/503 do rate limiting, số request delayed/rejected, latency backend/auth gateway, áp lực shared zone, tỷ lệ request thiếu trusted account identity và phân bổ throttling theo tenant/route group.

Không dùng account ID làm metrics label không giới hạn cardinality. Metric label có hàng triệu account có thể làm monitoring system quá tải.

## 12. Burst và công bằng giữa các nhóm client

### 12.1. Burst không phải quota ngày/tháng

Rate limit điều tiết request theo thời gian ngắn. Nó không tự thay thế quota như 10.000 request/ngày hoặc billing quota theo tháng. Quota dài hạn thường cần application/gateway và persistent store.

### 12.2. burst quá thấp

Nếu burst quá thấp, người dùng hợp lệ mở nhiều request song song có thể bị 429, nhất là trang web tải nhiều API call cùng lúc.

### 12.3. burst quá cao

Nếu burst quá cao, backend có thể nhận một đợt request dồn dập. Nodelay cho phép request trong burst đi ngay; cần kiểm tra backend concurrency và connection pool.

### 12.4. Account và IP có mức khác nhau

Ví dụ:

- IP: 30 request/giây để hạn chế flood từ một nguồn.
- Account: 5 request/giây để bảo vệ workload của một principal.
- Tenant: 100 request/giây để bảo vệ tổng tài nguyên của tenant.

Các con số chỉ minh họa. API read, write, search, export và login có chi phí rất khác nhau; có thể cần route class với rate/burst riêng.

### 12.5. Login và password reset

Endpoint login, OTP, password reset thường cần hạn mức riêng theo IP và theo account identifier đã chuẩn hóa. Với tài khoản chưa xác thực, account identifier do client nhập có thể được dùng trong application-level anti-abuse logic nhưng không nên coi là identity đã xác thực. Cần chống enumeration và tránh cho attacker khóa tài khoản người khác bằng cách cố tình tiêu thụ quota.

## 13. Nhiều Nginx node và distributed quota

### 13.1. Mỗi node có trạng thái riêng

Giả sử một account có rate 5r/s và load balancer phân request đều tới hai Nginx node. Mỗi node có shared zone độc lập; tổng lưu lượng có thể vượt mức 5r/s nếu request chia đều.

### 13.2. Sticky routing không bảo đảm global quota

Sticky session có thể làm request của một client thường tới cùng node, nhưng failover, rebalance hoặc nhiều thiết bị vẫn có thể phân tán traffic. Không dùng sticky routing như distributed rate limiter.

### 13.3. Khi nào cần store phân tán?

Dùng gateway/application với shared store khi cần global quota theo account xuyên nhiều Nginx node, quota theo tenant xuyên region, hạn mức ngày/tháng, atomic accounting cho billing hoặc thu hồi quota ngay trên nhiều node.

Redis hoặc database có thể làm backend cho quota logic, nhưng cần thiết kế atomic operation, expiry, failure mode và latency. Không gọi remote store cho mọi request nếu chưa đo tác động.

### 13.4. Fail-open hay fail-closed khi quota store lỗi?

Chính sách phụ thuộc rủi ro:

- Với giới hạn bảo vệ tài nguyên trước abuse, fail-open có thể bảo đảm availability nhưng mở cửa cho flood khi store lỗi.
- Với quota billing hoặc giới hạn pháp lý, fail-open có thể cho phép vượt quota.
- Với account authorization, lỗi auth phải fail-closed; rate limit không thay thế auth.

Quyết định phải rõ cho từng loại policy và có alert. Không dùng một fallback chung cho mọi loại giới hạn.

## 14. Lab: giới hạn theo account và tenant từ trusted gateway

Lab mô phỏng một gateway xác thực đứng trước Nginx. Gateway chấp nhận một số token tĩnh chỉ dành cho lab, ánh xạ chúng thành tenant/subject và ghi đè identity headers trước khi gọi Nginx. Nginx dùng các header đã được gateway tạo làm key.

Lab minh họa trust boundary và key design. Token tĩnh không phải JWT verifier, không phải identity provider và không dùng trong production.

**Mục tiêu:**

- Request không có token hợp lệ bị gateway từ chối.
- Account Alice vượt burst thì bị Nginx trả 429.
- Bob có key riêng nên có hạn mức độc lập.
- Hai token khác nhau của Alice trong cùng tenant dùng chung account key.
- Alice ở tenant khác có key riêng.
- Client không thể giả mạo X-Edge-Subject để đổi account.
- Backend nhận identity do gateway cung cấp, không nhận bearer token.

**Yêu cầu:** Linux lab có Nginx với limit_req module, Python 3 và curl. Dùng loopback: gateway 19000, Nginx 18080, backend 19002. File lab nằm trong /tmp/nginx-rate-key-lab.

### 14.1. Tạo thư mục

```bash
mkdir -p /tmp/nginx-rate-key-lab/logs
```

### 14.2. Tạo gateway và backend giả lập

Lưu file /tmp/nginx-rate-key-lab/services.py:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from http.client import HTTPConnection
import json
import threading

# Token fixture trong lab, khong phai JWT.
TOKENS = {
    "alice-token": ("tenant-a", "alice"),
    "alice-token-rotated": ("tenant-a", "alice"),
    "bob-token": ("tenant-a", "bob"),
    "alice-tenant-b-token": ("tenant-b", "alice"),
}

class GatewayHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        authorization = self.headers.get("Authorization", "")
        if not authorization.startswith("Bearer "):
            self.deny()
            return

        token = authorization[len("Bearer "):].strip()
        identity = TOKENS.get(token)
        if identity is None:
            self.deny()
            return

        tenant, subject = identity

        # Do not forward client-supplied X-Edge-* headers.
        headers = {
            "Host": "rate-limit-lab.local",
            "X-Edge-Tenant": tenant,
            "X-Edge-Subject": subject,
            "X-Forwarded-For": self.client_address[0],
        }

        conn = HTTPConnection("127.0.0.1", 18080, timeout=5)
        try:
            conn.request("GET", self.path, headers=headers)
            response = conn.getresponse()
            body = response.read()

            self.send_response(response.status)
            for name, value in response.getheaders():
                if name.lower() not in (
                    "connection", "transfer-encoding", "content-length",
                    "date", "server"
                ):
                    self.send_header(name, value)

            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception:
            self.send_error(502)
        finally:
            conn.close()

    def deny(self):
        body = json.dumps({"error": "invalid_token"}).encode("utf-8")
        self.send_response(401)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("gateway:", self.command, urlsplit(self.path).path,
              "request", flush=True)

class ApiHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        tenant = self.headers.get("X-Authenticated-Tenant", "")
        subject = self.headers.get("X-Authenticated-Subject", "")
        forwarded_token = "yes" if self.headers.get("Authorization") else "no"

        body = (
            "RATE LIMIT BACKEND\n"
            f"tenant={tenant}\n"
            f"subject={subject}\n"
            f"authorization_forwarded={forwarded_token}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("api-backend:", self.command, self.path, flush=True)

def serve(server):
    server.serve_forever()

gateway = ThreadingHTTPServer(("127.0.0.1", 19000), GatewayHandler)
backend = ThreadingHTTPServer(("127.0.0.1", 19002), ApiHandler)

threading.Thread(target=serve, args=(gateway,), daemon=True).start()
print("Trusted lab gateway: 127.0.0.1:19000", flush=True)
print("API backend: 127.0.0.1:19002", flush=True)
backend.serve_forever()
```

Gateway chỉ nhận token fixture đã khai báo. Nó không chuyển tiếp header identity client gửi; chỉ tạo lại X-Edge-Tenant và X-Edge-Subject từ bảng ánh xạ. Trong lab, mọi client đều đi qua gateway loopback.

### 14.3. Chạy gateway và backend

Mở terminal riêng:

```bash
python3 /tmp/nginx-rate-key-lab/services.py
```

Giữ terminal mở để quan sát log. Gateway và backend chỉ bind loopback.

### 14.4. Cấu hình Nginx

Lưu file /tmp/nginx-rate-key-lab/nginx.conf:

```nginx
worker_processes 1;
pid /tmp/nginx-rate-key-lab/nginx.pid;
error_log /tmp/nginx-rate-key-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    map "$http_x_edge_tenant:$http_x_edge_subject" $account_limit_key {
        default "";
        ~^([A-Za-z0-9_-]+):([A-Za-z0-9_-]+)$ "$1:$2";
    }

    limit_req_zone $binary_remote_addr
        zone=lab_per_ip:10m
        rate=100r/s;

    limit_req_zone $account_limit_key
        zone=lab_per_account:10m
        rate=2r/s;

    limit_req_zone $http_x_edge_tenant
        zone=lab_per_tenant:10m
        rate=20r/s;

    limit_req_status 429;

    log_format rate_lab
        'client="$remote_addr" '
        'request="$request" '
        'status=$status '
        'limit="$limit_req_status" '
        'account_key="$account_limit_key"';

    access_log /tmp/nginx-rate-key-lab/logs/access.log rate_lab;

    upstream rate_backend {
        server 127.0.0.1:19002;
    }

    server {
        listen 127.0.0.1:18080;
        server_name rate-limit-lab.local;

        location /api/ {
            limit_req zone=lab_per_ip burst=100 nodelay;
            limit_req zone=lab_per_tenant burst=20 nodelay;
            limit_req zone=lab_per_account burst=1 nodelay;

            proxy_set_header Host $host;
            proxy_set_header X-Authenticated-Tenant $http_x_edge_tenant;
            proxy_set_header X-Authenticated-Subject $http_x_edge_subject;
            proxy_set_header Authorization "";

            proxy_pass http://rate_backend;
        }
    }
}
```

Nginx chỉ bind 127.0.0.1:18080; gateway là đường vào của client trong lab. Account key gồm tenant và subject. IP zone được đặt cao để các thử nghiệm account không bị IP zone chi phối.

### 14.5. Kiểm tra và khởi động Nginx

```bash
nginx -t \
  -c /tmp/nginx-rate-key-lab/nginx.conf \
  -p /tmp/nginx-rate-key-lab/
```

Nếu cấu hình hợp lệ:

```bash
nginx \
  -c /tmp/nginx-rate-key-lab/nginx.conf \
  -p /tmp/nginx-rate-key-lab/
```

Dùng đúng config/prefix này khi start/reload/stop. Không tác động Nginx production.

### 14.6. Token không hợp lệ

```bash
curl -i http://127.0.0.1:19000/api/ping
```

Kỳ vọng gateway trả 401. Nginx và API backend không nhận request.

### 14.7. Alice request hợp lệ

```bash
curl -i \
  -H 'Authorization: Bearer alice-token' \
  http://127.0.0.1:19000/api/ping
```

Kỳ vọng 200, backend hiển thị:

```text
tenant=tenant-a
subject=alice
authorization_forwarded=no
```

Điều này cho thấy gateway tạo identity headers và Nginx xóa bearer token trước khi chuyển tới backend.

### 14.8. Gửi burst cho Alice

```bash
for i in 1 2 3 4; do
  curl -sS -o /dev/null -w '%{http_code}\n' \
    -H 'Authorization: Bearer alice-token' \
    http://127.0.0.1:19000/api/ping
done
```

Với account rate 2r/s, burst 1 và nodelay, request đầu có thể qua ngay, một request vượt nhịp có thể được nhận trong burst; các request vượt khả năng còn lại có thể nhận 429. Kết quả phụ thuộc khoảng thời gian giữa các lần gọi và thời gian thực thi.

Lặp lại sau khi chờ để bucket hồi phục. Đừng dùng sleep giữa từng request nếu mục tiêu là tạo burst.

### 14.9. Bob có hạn mức riêng

```bash
curl -i \
  -H 'Authorization: Bearer bob-token' \
  http://127.0.0.1:19000/api/ping
```

Bob có key tenant-a:bob nên không dùng chung account bucket với Alice. Nếu tenant zone chưa vượt giới hạn, Bob vẫn có thể được phép dù Alice vừa bị account limit.

### 14.10. Token Alice đã rotate vẫn dùng cùng key

```bash
curl -i \
  -H 'Authorization: Bearer alice-token-rotated' \
  http://127.0.0.1:19000/api/ping
```

Token fixture khác nhưng ánh xạ tới tenant-a/alice. Nó dùng cùng account key với alice-token. Đây là lý do nên giới hạn theo account ID ổn định thay vì raw token.

### 14.11. Cùng subject ở tenant khác

```bash
curl -i \
  -H 'Authorization: Bearer alice-tenant-b-token' \
  http://127.0.0.1:19000/api/ping
```

Token này ánh xạ tới tenant-b/alice, tạo key khác tenant-a/alice. Hai tenant không dùng chung account bucket.

### 14.12. Thử giả mạo identity header

```bash
curl -i \
  -H 'Authorization: Bearer alice-token' \
  -H 'X-Edge-Tenant: tenant-b' \
  -H 'X-Edge-Subject: admin' \
  http://127.0.0.1:19000/api/ping
```

Kỳ vọng backend vẫn nhận tenant-a/alice. Gateway không forward identity headers từ client mà tự đặt lại theo token fixture.

### 14.13. Đọc access log

```bash
tail -n 30 /tmp/nginx-rate-key-lab/logs/access.log
```

Đối chiếu status và limit status. Nếu phiên bản hỗ trợ, có thể thấy PASSED/REJECTED. Không ghi token vào log.

### 14.14. Dừng lab

```bash
nginx -s quit \
  -c /tmp/nginx-rate-key-lab/nginx.conf \
  -p /tmp/nginx-rate-key-lab/
```

Dừng Python gateway/backend trong terminal lab. Xác nhận các process đã dừng trước khi dọn thư mục. Không dùng lệnh stop mặc định để dừng Nginx production.

## 15. Chẩn đoán lỗi và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Mọi client bị limit như một người | Nginx thấy IP của load balancer | Real IP module, header, trusted proxy list |
| Client đổi XFF và né giới hạn | Tin X-Forwarded-For từ nguồn không tin cậy | set_real_ip_from, firewall, header sanitization |
| Account limit không hoạt động | Key rỗng hoặc identity header chưa có | Log key đã làm sạch, kiểm tra gateway |
| Mọi account dùng chung bucket | Key chỉ có tenant hoặc biến account sai | Composite tenant+subject |
| Một user có nhiều hạn mức | Dùng raw token/session thay vì stable subject | Chuyển sang account ID đã xác minh |
| Client đổi X-User-ID để né limit | Dùng header client gửi làm key | Chỉ dùng identity do gateway ghi đè |
| Zone nhanh đầy | Key cardinality cao hoặc attacker tạo key tùy ý | Loại query/token/random header, kiểm soát alphabet |
| 429 dù traffic bình thường | Rate/burst quá thấp hoặc NAT gom nhiều user | Điều chỉnh policy, kết hợp account key |
| Backend nhận burst quá lớn | Burst cao và nodelay | Đo concurrency, giảm burst hoặc bỏ nodelay |
| Một Nginx node limit nhưng node khác vẫn cho qua | Shared zone không dùng chung giữa máy | Distributed quota ở gateway/application |
| auth_request_set account key rỗng | limit_req chạy trước auth_request | Gateway pre-auth hoặc application quota |
| Nginx trả 503 thay vì 429 | limit_req_status chưa đặt | Cấu hình status code phù hợp API |
| Nginx báo unknown directive real_ip_header | Real IP module chưa có | Kiểm tra build/package |
| Nginx không load được dynamic module | Module không tương thích binary | Package, ABI, đường dẫn và version |
| Log không có limit status | Phiên bản chưa hỗ trợ biến hoặc log format thiếu | Kiểm tra phiên bản và log_format |
| Account key có dữ liệu lạ | Header identity không được chuẩn hóa | Allowlist format/length, gateway validation |
| Tenant lớn làm account khác bị ảnh hưởng | Tenant zone quá thấp hoặc burst không hợp lý | Phân bổ quota theo tenant và account |

### 15.1. Kiểm tra IP và peer

Log đồng thời:

- **$remote_addr:** địa chỉ Nginx đang dùng làm client sau real IP processing.
- **$realip_remote_addr:** peer ban đầu kết nối tới Nginx.

Nếu mọi request có cùng remote address, xác minh proxy chain và trusted IP. Không vội chuyển sang XFF raw.

### 15.2. Kiểm tra key rỗng

Trong Nginx, key rỗng không được tính vào zone. Nếu account map trả chuỗi rỗng do thiếu header hoặc regex không khớp, account limiter sẽ bỏ qua request.

Log key chỉ trong môi trường kiểm thử với ID pseudonymous; tránh ghi PII hoặc secret. Kiểm tra gateway có luôn gán cả tenant và subject không.

### 15.3. Kiểm tra phase ordering

Nếu account key dựa trên auth_request_set, xem lại phase. Đặt limit_req ở cùng location không làm auth_request chạy sớm hơn preaccess. Chuyển quota account sang gateway/application hoặc đảm bảo identity đã tồn tại từ trusted upstream trước khi Nginx nhận request.

### 15.4. Kiểm tra cấu hình hiệu lực

```bash
nginx -T
nginx -t
```

Xác nhận zone nằm trong http context, key đúng biến, tất cả limit_req cần thiết cùng được áp dụng, map có default và điều kiện hợp lệ, Real IP module chỉ tin proxy đúng, location không bị ghi đè và status/log format phù hợp phiên bản.

Không reload nếu nginx -t thất bại.

## 16. Bài tập vận dụng có đáp án

### Bài 1. IP key

Vì sao Nginx thường dùng $binary_remote_addr thay vì $remote_addr?

**Đáp án:** Địa chỉ binary có độ dài cố định và gọn hơn dạng textual, giúp giảm chi phí lưu key trong shared memory.

### Bài 2. NAT

Một văn phòng có 200 nhân viên đi qua một public IP. Nếu limit 10r/s theo IP, điều gì xảy ra?

**Đáp án:** Tất cả nhân viên dùng chung bucket. Có thể gây throttling nhầm; cần kết hợp account-level limit từ identity đáng tin cậy.

### Bài 3. X-Forwarded-For

Có nên tin X-Forwarded-For từ mọi client không?

**Đáp án:** Không. Chỉ tin header từ proxy được khai báo bằng set_real_ip_from và proxy phải làm sạch/ghi đè header đầu vào.

### Bài 4. Real IP

Vai trò của real_ip_recursive on là gì?

**Đáp án:** Khi xử lý chuỗi địa chỉ từ các proxy tin cậy, Nginx tìm địa chỉ không thuộc trusted proxy cuối cùng theo quy tắc Real IP module.

### Bài 5. Account key

Nên dùng email hay account ID ổn định?

**Đáp án:** Account ID opaque ổn định. Email có thể đổi và là dữ liệu cá nhân không cần thiết trong key.

### Bài 6. Token rotation

Một user có hai JWT hợp lệ cùng subject. Dùng raw JWT làm key gây vấn đề gì?

**Đáp án:** Hai token tạo hai bucket khác nhau, cho phép user có nhiều hạn mức. Dùng subject/account ID đã xác minh.

### Bài 7. Tenant isolation

Hai tenant có cùng subject ID 42. Key chỉ gồm subject có phù hợp không?

**Đáp án:** Không nếu hạn mức phải tách tenant. Dùng tenant ID + subject ID.

### Bài 8. Client spoofing

Client gửi X-User-ID: admin. Nginx có thể dùng trực tiếp header này làm key không?

**Đáp án:** Không. Header cần được auth gateway xác minh và ghi đè; client không được tự chọn identity.

### Bài 9. auth_request_set

Tại sao không nên dùng biến được auth_request_set gán làm limit_req key trong cùng request?

**Đáp án:** limit_req chạy ở preaccess, auth_request chạy ở access. Biến auth_request_set thường chỉ được gán sau khi limit_req đã đánh giá key.

### Bài 10. JWT payload

Có thể decode payload JWT rồi dùng claim sub làm rate key trước khi verify signature không?

**Đáp án:** Không. Attacker có thể tự tạo payload sub tùy ý. Chỉ dùng identity đã xác minh và sẵn sàng trước giai đoạn limit_req.

### Bài 11. Key rỗng

Map trả chuỗi rỗng cho account key. Điều gì xảy ra?

**Đáp án:** Request không được tính vào zone đó. Cần xác định đây là request không có account identity hợp lệ hay lỗi gateway.

### Bài 12. Nhiều zone

Có thể áp dụng per-IP và per-account cùng lúc không?

**Đáp án:** Có. Khai báo các limit_req_zone riêng và áp dụng nhiều limit_req directive tại location; request phải đáp ứng tất cả.

### Bài 13. Tenant quota

Per-account limit có thay thế per-tenant limit không?

**Đáp án:** Không. Một tenant có nhiều account; cần zone tenant riêng nếu muốn giới hạn tổng traffic tenant.

### Bài 14. Burst và nodelay

nodelay có nghĩa request vượt rate không bị tính không?

**Đáp án:** Không. Request trong phạm vi burst được chuyển ngay nhưng vẫn làm tăng trạng thái bucket, ảnh hưởng các request tiếp theo.

### Bài 15. 429 và 503

Nginx mặc định trả status nào khi limit_req từ chối? Làm sao trả 429?

**Đáp án:** Mặc định 503. Cấu hình limit_req_status 429.

### Bài 16. Zone nhiều key

Dùng full request URI có query ngẫu nhiên làm key có rủi ro gì?

**Đáp án:** Cardinality tăng nhanh, mỗi request có thể tạo key mới, làm zone áp lực bộ nhớ và rate limiting mất tác dụng.

### Bài 17. Nhiều Nginx node

Zone 20m cùng tên trên ba máy có chia sẻ trạng thái không?

**Đáp án:** Không. Shared memory chỉ chia sẻ trong cùng Nginx instance. Global quota cần distributed store hoặc gateway/application service.

### Bài 18. Dry-run

Khi bật limit_req_dry_run on, request vượt rate bị xử lý thế nào?

**Đáp án:** Nginx ghi nhận trạng thái vượt giới hạn nhưng không thực sự từ chối theo policy đó. Dùng để đo trước khi enforce.

## 17. Checklist thiết kế key và triển khai

### Xác định đối tượng cần giới hạn

- [ ] Đã xác định cần limit theo IP, account, tenant hay nhiều chiều.
- [ ] Đã phân biệt rate limit ngắn hạn với quota dài hạn.
- [ ] Đã đánh giá NAT, VPN, mobile IP và IPv6.
- [ ] Đã xác định giới hạn cần áp dụng trước hay sau authentication.
- [ ] Đã chọn account ID ổn định thay vì email/token/session.

### Độ tin cậy của key

- [ ] IP sau reverse proxy được khôi phục từ trusted proxy.
- [ ] set_real_ip_from chỉ chứa proxy thật.
- [ ] Load balancer làm sạch X-Forwarded-For.
- [ ] Không tin identity header do client tự gửi.
- [ ] Gateway ghi đè tenant/account headers sau authentication.
- [ ] Nginx origin chỉ nhận traffic từ gateway hoặc xác thực gateway bằng mTLS.
- [ ] Không dùng JWT claim chưa xác minh hoặc chưa sẵn sàng theo phase.
- [ ] auth_request_set không bị dùng làm limit_req key sai phase.

### Thiết kế zone và key

- [ ] IP key ưu tiên $binary_remote_addr.
- [ ] Account key là opaque stable ID đã xác minh.
- [ ] Multi-tenant key ghép tenant và subject khi cần.
- [ ] API key limit dùng key ID, không dùng raw secret.
- [ ] Key có alphabet/length được kiểm soát.
- [ ] Key rỗng được xử lý có chủ đích.
- [ ] Không dùng full URI, query, User-Agent, raw token hoặc request ID làm key.
- [ ] Các zone riêng bảo vệ account, tenant và IP theo mục tiêu rõ ràng.

### Bộ nhớ và phân tán

- [ ] Zone size được ước lượng theo số key đồng thời.
- [ ] Đã đánh giá memory overhead theo kiến trúc/version.
- [ ] Đã theo dõi cardinality và nguy cơ attacker tạo key mới.
- [ ] Đã hiểu shared zone không chia sẻ giữa nhiều Nginx host.
- [ ] Global quota dùng gateway/application store nếu cần.
- [ ] Có chính sách khi distributed quota store lỗi.

### Rate và vận hành

- [ ] Rate, burst và nodelay được chọn theo tải backend.
- [ ] Các limit_req cần thiết được khai báo cùng context.
- [ ] Đã hiểu quy tắc inheritance của limit_req.
- [ ] API trả status phù hợp, thường là 429.
- [ ] Dry-run được dùng khi cần quan sát trước enforcement.
- [ ] Log có limit status và client/peer IP phù hợp.
- [ ] Không log credential hoặc PII không cần thiết.
- [ ] Đã thử NAT/shared IP, token rotation, tenant isolation và spoofed headers.
- [ ] Đã chạy nginx -t và xác minh response thực tế.

## 18. Tổng kết

Khóa của **limit_req_zone** quyết định request nào chia sẻ cùng một bucket. **$binary_remote_addr** là lựa chọn gọn cho giới hạn theo IP, nhưng IP có thể đại diện cho nhiều người dùng sau NAT hoặc thay đổi theo mạng. Khi Nginx đứng sau load balancer, chỉ khôi phục client IP từ proxy tin cậy bằng Real IP module; không tin X-Forwarded-For từ nguồn tùy ý.

Giới hạn theo account cần một định danh ổn định đã được xác thực, tốt nhất là subject/account ID opaque. Với multi-tenant, ghép tenant và subject để tránh hai account cùng ID dùng chung bucket. Không dùng raw JWT, cookie, query string hoặc identity header do client tự gửi làm key. Khóa có cardinality cao cũng có thể làm shared memory zone chịu áp lực.

Đặc biệt, **limit_req chạy ở preaccess trước auth_request ở access**. Biến do auth_request_set gán thường chưa sẵn sàng để làm key trong cùng request. Hãy xác thực tại trusted gateway trước khi request vào Nginx hoặc thực hiện account quota ở auth/application service. Có thể dùng IP limit tại Nginx để bảo vệ lớp edge trong khi account quota được xử lý sau authentication.

Một thiết kế đầy đủ thường kết hợp IP, account và tenant zones, đặt rate/burst phù hợp, quan sát trạng thái và thử các tình huống spoofing, NAT, token rotation và nhiều Nginx node. Rate limiting bảo vệ tài nguyên theo thời gian; nó không thay thế authentication, authorization hay quota nghiệp vụ dài hạn.

## Tài liệu tham khảo

- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [NGINX — Request processing phases](https://nginx.org/en/docs/dev/development_guide.html#http_phases)
- [NGINX — Embedded Variables](https://nginx.org/en/docs/varindex.html)
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
