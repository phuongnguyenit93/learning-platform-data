# Hash theo khóa và consistent hashing trong cân bằng tải Nginx

Trong chương **Cân bằng tải** của module **NETWORK_PROXY_NGINX**, một câu hỏi thực tế khi đặt Nginx trước nhiều backend là: **request nào nên được gửi đến backend nào?** Với Round Robin, Nginx luân phiên phân phối request. Với Least Connections, Nginx ưu tiên backend đang có ít kết nối hoạt động hơn. Nhưng có những hệ thống cần nhiều request có cùng một đặc điểm được chuyển đến **cùng backend** để tăng tính cục bộ của cache hoặc giữ sự ổn định tương đối của cách phân phối.

Directive `hash` trong block `upstream` cho phép Nginx chọn backend dựa trên **một khóa** (hash key). Thêm tham số `consistent` sẽ sử dụng **consistent hashing kiểu Ketama**, giúp giảm số khóa phải chuyển sang backend khác khi danh sách máy chủ thay đổi.

Bài này giải thích từ cơ chế chọn khóa đến vận hành thực tế: virtual host, `location`, `upstream`, cân bằng tải theo session/tenant/URI, TLS/HTTPS, giới hạn truy cập, logging, health/failover và các dịch vụ HTTP đứng sau Nginx. Những kỹ thuật được học cũng hỗ trợ phân tích hiệu năng của cache, WebSocket, gRPC và các backend phân tán; tuy nhiên mỗi loại giao thức có những directive và yêu cầu riêng.

Sau khi học, bạn có thể:

- Viết cấu hình `hash key;` và `hash key consistent;` đúng trong HTTP `upstream`.
- Phân biệt hash theo khóa với Round Robin, `least_conn`, `ip_hash` và sticky session dựa trên cookie.
- Giải thích vòng băm và lý do consistent hashing giảm sự xáo trộn khi thêm hoặc bỏ backend.
- Chọn khóa có **tính ổn định, độ phân tán và mức độ tin cậy** phù hợp với nhu cầu.
- Đánh giá tác động của cookie thiếu, IP NAT, query biến đổi, weighted backends và thay đổi danh sách upstream.
- Phân biệt **định tuyến tương đối ổn định** với bảo đảm session, replication, tính sẵn sàng hay bảo mật.
- Tự dựng bài lab gồm Nginx front proxy và ba backend giả lập, kiểm tra tính ổn định của kết quả và cách ghi log khi vận hành.

## 1. Bài toán: tại sao Round Robin đôi khi không đủ?

Giả sử Nginx nhận request tới ba backend:

```mermaid
flowchart LR
    C["Clients"] --> N["Nginx reverse proxy"]
    N --> A["Backend A<br/>127.0.0.1:9001"]
    N --> B["Backend B<br/>127.0.0.1:9002"]
    N --> D["Backend C<br/>127.0.0.1:9003"]
```

Nếu dùng Round Robin, những request liên tiếp có thể được phân phối lần lượt qua A, B, C theo cơ chế của thuật toán và trạng thái backend. Điều đó hợp lý với các backend **stateless** có năng lực tương đương.

Nhưng một số hệ thống có nhu cầu khác:

- Backend có **cache cục bộ**: request cho cùng một đối tượng nên ưu tiên cùng node để tăng cache hit.
- Dữ liệu được chia theo **tenant**: các request của cùng tenant thường cần đến cùng một cụm xử lý hoặc shard.
- Một backend giữ **trạng thái cục bộ của phiên**: các request cùng phiên cần tính liên tục, dù cách làm này vẫn có rủi ro khi node lỗi.
- Một dịch vụ xử lý media có các tài nguyên đã tải vào RAM theo khóa: yêu cầu cùng media ID có lợi khi quay lại cùng nơi.
- Một nhóm caching servers muốn giảm số cache key bị chuyển node khi mở rộng.

Ví dụ, nếu request `/images/123` đến A ở lượt đầu và B ở lượt sau, cả hai node có thể phải cùng nạp đối tượng đó vào cache riêng. Nếu cùng khóa luôn đến A trong thời gian nhóm backend ổn định, dữ liệu có cơ hội được tái sử dụng.

**Mục tiêu của hash routing không phải phân phối request đều một cách tuyệt đối.** Nó ưu tiên **tính nhất quán của lựa chọn backend theo khóa**. Sự phân bố tải thực tế phụ thuộc số lượng khóa, tần suất từng khóa, trọng số backend, trạng thái node và loại request.

## 2. Directive `hash` trong HTTP `upstream`

Cú pháp cơ bản của HTTP upstream hash module:

```nginx
hash key [consistent];
```

Trong đó:

- `key` là chuỗi/biểu thức được xây dựng từ các biến Nginx và phần văn bản cố định.
- Không có `consistent`: Nginx dùng phương thức hash theo khóa mặc định của module.
- Có `consistent`: Nginx dùng consistent hashing theo kiểu Ketama.

Ví dụ:

```nginx
http {
    upstream api_pool {
        hash $request_uri consistent;

        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        server 127.0.0.1:9003;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://api_pool;
        }
    }
}
```

**Vị trí:** `hash` được khai báo **bên trong HTTP `upstream { ... }`**, không đặt trong `location`, `server` HTTP hay `events`. Các block `upstream` HTTP được khai báo tại `http`. `proxy_pass` ở location tham chiếu tên nhóm `api_pool`.

Một upstream chỉ nên dùng **một phương pháp cân bằng tải chủ đạo** cho nhóm đó. Không thêm `least_conn;`, `ip_hash;` hoặc một `hash` thứ hai vào cùng nhóm như thể các thuật toán sẽ được phối hợp theo thứ tự dòng.

### 2.1. Module và khả năng hỗ trợ

`hash` thuộc `ngx_http_upstream_hash_module`. Module này có trong nhiều bản Nginx phổ biến nhưng việc sẵn có phụ thuộc bản build/phân phối; hãy kiểm tra bằng:

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
```

Nếu `nginx -t` báo `unknown directive "hash"`, cần kiểm tra bản build, module, tên directive và ngữ cảnh. Không suy rằng chỉ cần thấy `--with-...` trong `nginx -V` mới có module: nhiều module được tích hợp theo mặc định và không có cờ bật riêng.

### 2.2. Khóa được đánh giá cho request

Ví dụ:

```nginx
hash $request_uri consistent;
```

Nginx dùng giá trị `$request_uri` của từng request để tính khóa. Với cùng request URI và một danh sách backend ổn định, kết quả định tuyến có xu hướng trở lại cùng backend **khi backend đó còn khả dụng**.

Cần phân biệt:

- `$request_uri`: URI gốc, thường gồm path và query string.
- `$uri`: URI path hiện tại đã chuẩn hóa, có thể thay đổi do rewrite/internal redirect, không bao gồm query.
- `$arg_user`: giá trị query parameter `user`.
- `$cookie_session`: giá trị cookie có tên `session`.
- `$remote_addr`: địa chỉ client hiện tại mà Nginx nhận diện, có thể đã qua HTTP realip.

Lựa chọn biến sai có thể gây **nhiều khóa cùng một giá trị**, hoặc khiến cùng người dùng chuyển backend bất ngờ.

## 3. Hash thông thường và consistent hashing khác nhau ra sao?

### 3.1. Ý tưởng hash theo khóa

Một hàm hash biến khóa thành giá trị số. Một mô hình đơn giản thường dùng để giải thích là:

```text
node_index = H(key) mod N
```

Ví dụ `H("user-alice")` tạo ra một số, chia lấy dư cho `N=3` rồi chọn một trong ba node. Đây chỉ là **mô hình trực quan**, **không phải mô tả chính xác mã nguồn thuật toán `hash` của Nginx**.

Khi tăng từ ba node lên bốn node, phép chia lấy dư thay đổi từ `mod 3` thành `mod 4`. Nhiều khóa trước đây vào A, B hoặc C có thể chuyển sang backend khác, dù những backend cũ vẫn còn.

Với những hệ thống dùng cache cục bộ, điều này khiến một lượng lớn cache entry được tìm ở node mới và phải nạp lại.

### 3.2. Consistent hashing xây dựng vòng băm

Consistent hashing đặt các backend và các khóa lên một **vòng giá trị băm**. Từ vị trí của khóa, thuật toán chọn một điểm backend theo quy tắc cố định trên vòng. Phương pháp Ketama sử dụng nhiều **điểm ảo** cho mỗi backend để phân phối khóa hợp lý hơn.

```mermaid
flowchart LR
    K["Khóa user-alice"] --> H["Hash khóa"]
    H --> R["Định vị trên vòng Ketama"]
    R --> S["Chọn điểm backend tương ứng"]
    S --> A["Backend được chọn"]
```

Hình dung một vòng đơn giản:

```text
                 [A]
           .-------------.
       [C]                 [B]
           '-------------'
                 [A]
```

Sơ đồ ASCII chỉ minh họa vòng logic; Nginx Ketama sử dụng nhiều điểm cho một backend, không phải đúng một điểm như hình.

Khi thêm một node D, chỉ những khoảng khóa gần các điểm của D cần chuyển sang D. Các khóa ở những vùng không bị ảnh hưởng vẫn có xu hướng quay lại backend cũ.

### 3.3. Điều gì được cải thiện khi thêm/bớt server?

| Tình huống | Hash không consistent | Consistent hashing |
|---|---|---|
| Nhóm backend không đổi và các node khỏe | Cùng khóa thường chọn cùng node | Cùng khóa thường chọn cùng node |
| Thêm một backend | Có thể khiến nhiều khóa đổi node | Chủ yếu remap các vùng khóa mà node mới nhận |
| Bớt một backend | Có thể làm nhiều khóa đổi node | Chủ yếu chuyển khóa trước đây thuộc node bị bỏ |
| Thay đổi trọng số | Phân bố/ánh xạ có thể thay đáng kể | Vòng băm thay; vẫn có remapping |
| Một backend lỗi | Cần xử lý failover | Vẫn cần failover; không bảo đảm cùng node |
| Backend giữ session chỉ trong RAM | Có nguy cơ mất state khi remap | **Vẫn có** nguy cơ mất state khi remap/lỗi |

Với vòng băm cân bằng lý tưởng, thêm một node cùng năng lực vào nhóm `N` node có thể chuyển khoảng `1/(N+1)` số khóa sang node mới về mặt kỳ vọng. Đây là **trực giác xác suất**, không phải cam kết tỷ lệ chính xác của một cluster thực tế: số lượng khóa, trọng số và thuật toán/điểm ảo làm kết quả cụ thể khác nhau.

**Consistent hashing giúp giảm sự xáo trộn, không loại bỏ hoàn toàn sự xáo trộn.**

### 3.4. Một phép so sánh khái niệm

Giả sử có 100.000 khóa đang phân bố trên A, B, C. Cần thêm D để tăng năng lực.

- Với chiến lược chia dư đơn giản, rất nhiều khóa có thể đổi nơi.
- Với consistent hashing, phần lớn khóa tiếp tục gắn với node cũ; một phần được chuyển sang D.
- Những khóa chuyển sang D có thể bị **cache miss tạm thời** hoặc cần tải dữ liệu từ lưu trữ chung.

Điểm mạnh là giảm công việc **warm cache** hoặc thay đổi cấu hình phân mảnh. Nhưng nếu backend là nơi duy nhất chứa dữ liệu, consistent hashing **không tự sao chép dữ liệu** sang D; ứng dụng phải thiết kế persistence/replication riêng.

## 4. Chọn hash key: bước quan trọng nhất

Bật `consistent` không giúp gì nếu khóa được chọn không phản ánh nhu cầu ứng dụng. Một khóa tốt cần được đánh giá theo ba tiêu chí:

1. **Ổn định:** những request cần gắn với nhau có tạo cùng khóa không?
2. **Phân tán:** có đủ nhiều giá trị khóa và không quá nhiều traffic tập trung vào một khóa không?
3. **Tin cậy:** client có thể tùy ý đặt khóa để gây lệch tải, truy cập dữ liệu tenant khác hoặc vượt policy không?

### 4.1. Hash theo URI

```nginx
upstream cache_pool {
    hash $request_uri consistent;

    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    server 127.0.0.1:9003;
}
```

Dùng được khi muốn những request có **cùng request URI** đến cùng node, ví dụ các backend có cache của tài nguyên đó.

Ưu điểm:

- Không cần cookie hoặc thông tin đăng nhập.
- Request cùng URL tương đối ổn định khi danh sách backend không đổi.
- Phù hợp nếu cache key backend chủ yếu dựa trên URL.

Rủi ro:

- `$request_uri` **bao gồm query string**; `/product/1?sort=asc` và `/product/1?sort=desc` có khóa khác nhau.
- Query tracking như `utm_source` hay timestamp có thể làm phân mảnh cache và giảm locality.
- Một URL rất phổ biến vẫn có thể dồn nhiều traffic lên một node.
- Cùng URL với nhiều người dùng có thể không có quyền hoặc nội dung giống nhau; hash theo URL **không** thay thế cache key có xét authentication hay HTTP headers.

Nếu muốn nhóm theo path đã chuẩn hóa, có thể cân nhắc `$uri`, nhưng phải hiểu tác động của rewrite và internal redirect.

### 4.2. Hash theo địa chỉ IP

```nginx
upstream api_pool {
    hash $remote_addr consistent;

    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
```

Một client thường dùng cùng IP trong một giai đoạn nên có xu hướng đến cùng backend.

Hạn chế:

- Nhiều người dùng sau một NAT hoặc proxy có thể cùng IP và bị dồn về một node.
- IP thay đổi khi người dùng di chuyển giữa Wi-Fi/mobile, VPN hoặc proxy.
- Nếu Nginx đứng sau load balancer nhưng **chưa khôi phục real client IP**, mọi request có thể mang cùng `$remote_addr` của load balancer.
- IPv6 và IPv4 của cùng người dùng không có cùng giá trị khóa.
- IP không phải danh tính người dùng và không phù hợp làm cơ chế phân quyền.

Nếu dùng `$remote_addr` ở sau CDN/ingress, phải cấu hình và kiểm thử `set_real_ip_from`, `real_ip_header` và `real_ip_recursive` theo **trusted proxy chain**. Không thay bằng `$http_x_forwarded_for` thô nếu header có thể bị client giả mạo.

### 4.3. Hash theo cookie phiên

```nginx
upstream session_pool {
    hash $cookie_session_id consistent;

    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    server 127.0.0.1:9003;
}
```

Ở đây `$cookie_session_id` đọc cookie có tên `session_id` từ request.

Tính chất:

- Nhiều request có cùng cookie value thường chọn cùng node.
- Không cần dựa vào IP, giảm ảnh hưởng của NAT và IP thay đổi.
- Cookie không tồn tại trước khi đăng nhập/khởi tạo phiên thì giá trị khóa có thể **rỗng**.
- Session ID có thể thay đổi khi đăng nhập lại, refresh hoặc rotate vì lý do bảo mật; lúc đó mapping có thể đổi.
- Client có thể tự tạo một cookie giả; Nginx `hash` không chứng minh cookie đó hợp lệ.

Đặc biệt: **mọi request thiếu cookie có thể tạo cùng một khóa rỗng**, khiến chúng dồn vào cùng backend. Đây là một hotspot thường bị bỏ sót ở trang đăng nhập và traffic của khách chưa xác thực.

### 4.4. Hash theo tenant hoặc đối tượng nghiệp vụ

```nginx
upstream tenants_pool {
    hash $arg_tenant consistent;

    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    server 127.0.0.1:9003;
}
```

Ví dụ trên rất hữu ích **để hiểu cơ chế**, nhưng `$arg_tenant` là giá trị do client gửi trên URL. Trong môi trường production:

- Backend phải xác minh quyền của người dùng đối với tenant đã yêu cầu.
- Nếu tenant ID là khóa nhạy cảm, không nên ghi trực tiếp vào log công khai.
- Một tenant rất lớn có thể tạo hotspot vì tất cả traffic cùng khóa về một node.
- Nếu tenant ID bị bỏ trống, request sẽ dùng khóa rỗng.

Một thiết kế tốt hơn có thể dùng tenant ID **được xác thực bởi một tầng tin cậy** và truyền đến Nginx qua một header do ingress/application gateway được kiểm soát tạo ra. Không được coi một header tùy ý của client là giá trị đã xác minh.

### 4.5. Bảng chọn khóa

| Khóa | Ưu điểm | Giới hạn cần xét | Tình huống phù hợp |
|---|---|---|---|
| `$request_uri` | Phân nhóm theo URL đầy đủ | Query thay đổi, URL nóng, dữ liệu cá nhân | Cache theo URL |
| `$uri` | Phân nhóm theo path hiện tại | Ít path có thể dồn tải; rewrite làm thay khóa | Đối tượng theo path |
| `$remote_addr` | Không cần cookie | NAT, LB, IPv6, IP thay đổi | Locality theo IP khi topology rõ |
| `$cookie_session_id` | Gắn theo phiên sau khi có cookie | Missing cookie, rotation, client giả mạo | Phiên/cache theo người dùng với backend an toàn |
| `$arg_tenant` | Minh bạch để lab/test | Query không tin cậy, tenant lớn gây lệch | Demo hoặc routing có validation riêng |
| `$http_x_tenant_id` | Có thể dùng với ingress tin cậy | Header do client có thể giả | Đa tenant khi ranh giới tin cậy được bảo vệ |
| `$arg_object_id` | Gắn theo đối tượng | Missing ID, object hot, quyền dữ liệu | Cache/compute theo object |

Không có khóa “tốt nhất” cho mọi hệ thống. Điều quan trọng là nó phản ánh đúng đơn vị cần giữ ổn định: **request URI, người dùng, phiên, tenant hay object**.

## 5. Khóa rỗng và `map`: thiết kế fallback có chủ đích

Giả sử muốn hash theo cookie phiên, nhưng nhiều request ban đầu chưa có cookie:

```nginx
hash $cookie_session_id consistent;
```

Khi cookie thiếu, giá trị khóa rỗng khiến nhiều request chưa đăng nhập có xu hướng cùng backend.

Có thể dùng `map` để đặt một fallback:

```nginx
http {
    map $cookie_session_id $affinity_key {
        default $cookie_session_id;
        ""      $remote_addr;
    }

    upstream app_pool {
        hash $affinity_key consistent;

        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;
        }
    }
}
```

Diễn giải:

1. Nếu `session_id` có giá trị khác rỗng, dùng cookie làm khóa.
2. Nếu cookie rỗng/thiếu, dùng `$remote_addr` làm khóa.
3. `hash` chỉ nhìn thấy biến `$affinity_key`, không cần một `if` bao quanh `proxy_pass`.

**Đánh đổi cần nắm:** IP fallback vẫn có thể dồn người dùng qua NAT vào cùng node. Ngoài ra, request trước khi có cookie và request sau khi có cookie **có thể vào hai backend khác nhau**. Backend phải hoạt động đúng khi chuyển node.

Trong một hệ thống quan trọng, có thể cần thiết kế khóa do service xác thực cấp, hoặc dùng shared session store, thay vì dựa vào một fallback cố định trên IP.

### 5.1. Không đưa bí mật phiên vào URL/log chỉ để có hash key

Session ID hoặc access token là dữ liệu nhạy cảm. Việc dùng `$cookie_session_id` làm khóa không có nghĩa phải log nguyên giá trị này. Khi ghi nhật ký, ưu tiên ghi `$upstream_addr`, status và thời gian; nếu cần nhận diện khóa thì áp dụng cách ẩn danh và quản lý log theo chính sách dữ liệu của tổ chức.

## 6. Weighted consistent hashing

Không phải mọi backend có năng lực bằng nhau. Ví dụ:

```nginx
upstream weighted_pool {
    hash $request_uri consistent;

    server 127.0.0.1:9001 weight=3;
    server 127.0.0.1:9002 weight=1;
    server 127.0.0.1:9003 weight=2;
}
```

Trọng số cho Nginx biết mong muốn phân bố nhiều khóa/traffic hơn tới node có trọng số cao. Trong một mô hình lý tưởng với số khóa lớn và tải gần đồng đều, tỉ lệ phân bố khóa có thể xấp xỉ:

```text
A : B : C = 3 : 1 : 2
              tổng = 6
A ~ 3/6, B ~ 1/6, C ~ 2/6
```

Nhưng **tỉ lệ request và CPU không nhất thiết trùng với tỉ lệ khóa**. Một khóa nóng có thể tạo hàng nghìn request, trong khi nhiều khóa khác rất ít được gọi. Consistent hashing không có thông tin về chi phí xử lý từng khóa khi ra quyết định.

Khi thay `weight`:

- Vòng băm và các phần được phân công có thể thay đổi.
- Một phần khóa có thể chuyển node.
- Cache locality hoặc dữ liệu shard có thể cần warm-up/migration.
- Cần theo dõi node quá tải và tỉ lệ lỗi sau thay đổi.

Đừng xem `weight` là giới hạn CPU, số kết nối tuyệt đối hoặc quota tenant; đó là một tham số của thuật toán phân phối.

## 7. Sự cố backend, failover và health checks

### 7.1. Affinity không phải cam kết “luôn cùng server”

Một nhóm upstream có thể có:

```nginx
upstream app_pool {
    hash $cookie_session_id consistent;

    server 127.0.0.1:9001 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:9002 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:9003 max_fails=2 fail_timeout=10s;
}
```

`max_fails` và `fail_timeout` ảnh hưởng đến cách Nginx đánh dấu một peer không khả dụng dựa trên những lần liên lạc thất bại theo cơ chế upstream; chi tiết một lần thử thất bại còn phụ thuộc `proxy_next_upstream` và ngữ nghĩa retry.

Nếu node mà khóa thường ánh xạ tới không khả dụng, Nginx có thể chọn peer khác theo thuật toán/failover. Khi node trở lại, request có thể quay về nó.

Kết quả:

- Cache cục bộ ở node thay thế có thể chưa được warm.
- Session chỉ lưu trong RAM node gốc có thể không được node thay thế nhận ra.
- Một request đã xử lý dở ở node A không nhất thiết có thể lặp lại an toàn trên node B.
- Việc khôi phục sức khỏe không bảo đảm mọi request “trở về đúng nơi” lập tức, vì state và cấu hình còn phụ thuộc hệ thống.

### 7.2. Passive checks khác active health checks

Trong một cấu hình Nginx phổ thông, `max_fails`/`fail_timeout` thường dựa trên **passive failure detection**: những lần thử liên lạc thật mới cung cấp tín hiệu lỗi.

Một số tính năng active health check hoặc cơ chế thay đổi upstream động tùy thuộc phiên bản, sản phẩm, module và kiến trúc triển khai. Không tự giả định mọi cấu hình Nginx đều chủ động gọi `/health` trên backend.

### 7.3. `proxy_next_upstream` và retry

`proxy_next_upstream` có thể cho Nginx chuyển sang peer khác khi gặp loại lỗi đủ điều kiện, theo các giới hạn/điều kiện đã cấu hình:

```nginx
location /api/ {
    proxy_pass http://app_pool;

    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
}
```

Về mặt minh họa, cấu hình này cho phép thử peer khác trong một số lỗi kết nối/timeout, tối đa theo giới hạn số lần thử. Việc retry còn chịu ràng buộc như response đã bắt đầu gửi tới client, request body đã gửi và việc phương thức có tính idempotent hay không.

**Không bật retry rộng cho POST thanh toán hoặc thao tác có side effect mà không có idempotency key/hợp đồng ứng dụng rõ ràng.** Cân bằng tải hash không biến một request không idempotent thành request có thể lặp an toàn.

### 7.4. Không sử dụng định tuyến hash thay cho replication

Nếu node A là nơi duy nhất giữ dữ liệu của khóa X, và A bị tắt, consistent hashing không tự làm cho node B có dữ liệu X. Cần một trong các cơ chế khác:

- Lưu dữ liệu bền vững tập trung hoặc phân tán.
- Replication dữ liệu giữa các node.
- Shared session store như Redis/DB khi phù hợp.
- Cơ chế migration/rebalance ở tầng dữ liệu khi thay đổi shard membership.
- Recovery và cache warm-up có kiểm soát.

**Consistent hashing quyết định nơi gửi request, không quyết định nơi dữ liệu đã tồn tại.**

## 8. So sánh với `ip_hash`, Round Robin và Least Connections

| Phương pháp | Cấu hình mẫu | Khóa/tiêu chí | Điểm mạnh | Hạn chế |
|---|---|---|---|---|
| Round Robin | Không khai báo phương pháp riêng | Luân phiên theo peer/weight | Dễ dùng cho stateless backend | Không giữ locality theo khóa |
| Least Connections | `least_conn;` | Kết nối đang hoạt động, có xét weight | Hợp khi thời gian giữ kết nối lệch nhau | Không bảo đảm cùng user một peer |
| IP Hash | `ip_hash;` | IP client theo quy tắc thuật toán | Affinity theo IP, cấu hình ngắn | NAT/proxy/IP thay đổi, khóa cố định |
| Hash theo khóa | `hash $request_uri;` | Biến tùy chọn | Linh hoạt chọn URI/cookie/tenant | Remap khi nhóm thay đổi có thể lớn |
| Consistent hash | `hash $request_uri consistent;` | Biến tùy chọn + vòng Ketama | Giảm remap khi thêm/bớt peer | Có thể skew/hotspot; cần state ngoài |

`ip_hash` không giống hoàn toàn `hash $remote_addr;`. Thuật toán `ip_hash` của HTTP upstream sử dụng cách rút khóa đặc thù: với IPv4, tài liệu Nginx mô tả việc dùng **ba octet đầu**; với IPv6, dùng địa chỉ đầy đủ. `hash $remote_addr consistent;` sử dụng giá trị biến địa chỉ làm chuỗi khóa cho phương pháp khác.

### 8.1. Khi nào Round Robin tốt hơn hash?

Nếu backend hoàn toàn stateless và mọi node đều truy cập cùng dữ liệu, Round Robin hoặc Least Connections thường đơn giản hơn. Hash có thể gây dồn tải khi một vài khóa cực nóng dù hệ thống vẫn còn node rảnh.

Nếu mục tiêu là **cân tải CPU tối đa**, đừng dùng consistent hashing chỉ vì nghe có vẻ “hiện đại”. Chọn thuật toán từ yêu cầu hệ thống và dữ liệu đo được.

### 8.2. Consistent hashing không đồng nghĩa sticky cookie do Nginx phát hành

`hash $cookie_session_id consistent;` chỉ **đọc một cookie đang có** để tính khóa. Nó không tự:

- Tạo cookie session.
- Ký hoặc xác minh cookie.
- Đặt `Set-Cookie` vào response.
- Bảo đảm backend tiếp theo có state của session.
- Thực hiện xác thực/ủy quyền.

Các tính năng sticky session gắn cookie do load balancer phát hành là một nhóm giải pháp khác, có thể khác nhau theo sản phẩm/module Nginx. Không dùng thuật ngữ “sticky cookie” như thể nó là kết quả mặc định của `hash`.

## 9. Sơ đồ thực tế: tenant, URI và cache

Giả sử một API multi-tenant có ba nhóm yêu cầu:

```text
GET /api/products/123?lang=vi
GET /api/products/123?lang=en
GET /api/orders/9001
```

Có thể muốn:

- Locality của **product cache** dựa trên product ID.
- Affinity của **tenant** dựa trên tenant ID đã được xác minh.
- Không cần affinity cho **health check**.

Cách tổ chức dễ kiểm soát thường là tách route hoặc dùng các upstream phù hợp:

```nginx
http {
    upstream product_pool {
        hash $uri consistent;
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
    }

    upstream general_pool {
        server 127.0.0.1:9011;
        server 127.0.0.1:9012;
    }

    server {
        listen 8080;
        server_name api.example.test;

        location = /health {
            return 200 "ok\n";
        }

        location /api/products/ {
            proxy_pass http://product_pool;
        }

        location /api/ {
            proxy_pass http://general_pool;
        }
    }
}
```

Ở đây `$uri` giúp các request cùng path sản phẩm có xu hướng về một node ngay cả khi query string khác nhau. Tuy nhiên, nếu các ngôn ngữ tạo nội dung/cache khác nhau, ứng dụng phải bảo đảm cache key có xét `lang` khi cần. **Hash routing key và backend cache key không nhất thiết giống nhau.**

Khi có URL rewrite, cần kiểm tra `$uri` đang mang giá trị nào tại thời điểm proxy chọn upstream. Với `$request_uri`, việc thêm query string làm thay khóa; với `$uri`, request đã rewrite có thể nhóm khác.

## 10. Lab tự chứa: ba backend và một front proxy

Bài lab giúp quan sát: **cùng khóa được chuyển đến cùng backend trong một nhóm upstream ổn định**. Ta dùng bốn HTTP `server` trong một Nginx instance thử nghiệm để không cần cài thêm ứng dụng.

Các backend giả lập nghe ở ba cổng loopback `19081`, `19082` và `19083`. Nginx front proxy nghe `127.0.0.1:18080`. Khóa là query parameter `user`.

**Giới hạn bài lab:** Cả ba “backend” nằm trong cùng Nginx instance, nên đây là bài kiểm tra routing, **không** mô phỏng độc lập failure domain, RAM, CPU và health check của ba application server thật.

### 10.1. Chuẩn bị thư mục riêng

Trên Linux thử nghiệm:

```bash
mkdir -p /tmp/nginx-hash-lab/logs
```

Chỉ sử dụng thư mục lab do bạn kiểm soát. Nếu hệ thống có Nginx production đang chạy, không dùng cùng cổng hoặc PID/log. Bảo đảm worker có quyền ghi log; quyền thực tế phụ thuộc user chạy Nginx.

### 10.2. Cấu hình đầy đủ `nginx-hash.conf`

Lưu cấu hình vào `/tmp/nginx-hash-lab/nginx-hash.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-hash-lab/nginx.pid;
error_log /tmp/nginx-hash-lab/logs/error.log warn;

events {
    worker_connections 1024;
}

http {
    log_format hash_trace
        '"$request" key="$arg_user" '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'status=$status request_time=$request_time';

    access_log /tmp/nginx-hash-lab/logs/access.log hash_trace;

    upstream demo_pool {
        hash $arg_user consistent;

        server 127.0.0.1:19081;
        server 127.0.0.1:19082;
        server 127.0.0.1:19083;
    }

    # Backend A giả lập.
    server {
        listen 127.0.0.1:19081;
        server_name backend-a.test;

        location / {
            default_type text/plain;
            return 200 "backend=A request=$request_uri\n";
        }
    }

    # Backend B giả lập.
    server {
        listen 127.0.0.1:19082;
        server_name backend-b.test;

        location / {
            default_type text/plain;
            return 200 "backend=B request=$request_uri\n";
        }
    }

    # Backend C giả lập.
    server {
        listen 127.0.0.1:19083;
        server_name backend-c.test;

        location / {
            default_type text/plain;
            return 200 "backend=C request=$request_uri\n";
        }
    }

    # Front reverse proxy.
    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location / {
            proxy_set_header Host $host;
            proxy_pass http://demo_pool;
        }
    }
}
```

Điểm cần đọc trong config:

- `hash $arg_user consistent;` nằm **bên trong upstream**, không phải front `location`.
- Ba server ở cổng 19081–19083 trả text khác nhau, đủ để xác định backend đích.
- Front server gọi `proxy_pass http://demo_pool;` và dùng request URI gốc trong trường hợp đơn giản không rewrite.
- Access log ghi `$upstream_addr` để nhìn thấy port đã chọn.

### 10.3. Kiểm tra và khởi chạy riêng

Trước tiên kiểm tra cú pháp:

```bash
nginx -t \
  -c /tmp/nginx-hash-lab/nginx-hash.conf \
  -p /tmp/nginx-hash-lab/
```

`nginx -t` **không khởi động Nginx**. Nếu cổng chưa bị chiếm và bạn đã chuẩn bị đúng môi trường, khởi động instance lab riêng:

```bash
nginx \
  -c /tmp/nginx-hash-lab/nginx-hash.conf \
  -p /tmp/nginx-hash-lab/
```

Không chạy lệnh khởi động lần nữa khi instance lab đã hoạt động; nếu cần sửa config, dùng thao tác reload phù hợp với đúng file và prefix.

### 10.4. Kiểm tra tính nhất quán cho cùng khóa

```bash
curl -sS 'http://127.0.0.1:18080/api/items?user=alice'
curl -sS 'http://127.0.0.1:18080/api/profile?user=alice'
curl -sS 'http://127.0.0.1:18080/api/orders?user=alice'
```

Các request có **URI khác nhau** nhưng `$arg_user` cùng là `alice`, nên thường được chọn về **cùng một backend** nếu danh sách upstream ổn định và peer khỏe.

Ví dụ output có thể là:

```text
backend=B request=/api/items?user=alice
backend=B request=/api/profile?user=alice
backend=B request=/api/orders?user=alice
```

**B là một kết quả minh họa**, không phải backend chắc chắn được chọn với mọi bản Nginx hoặc mọi tổ hợp server. Kết luận cần kiểm chứng là **cùng khóa → cùng node**, không phải “Alice luôn vào B”.

Thử các khóa khác:

```bash
curl -sS 'http://127.0.0.1:18080/api/items?user=bob'
curl -sS 'http://127.0.0.1:18080/api/items?user=charlie'
curl -sS 'http://127.0.0.1:18080/api/items?user=dora'
```

Những khóa khác nhau **có thể** vào cùng hoặc khác backend. Hash không bảo đảm ba người dùng này phải chia đều trên cả ba node.

### 10.5. Thử khóa rỗng

```bash
curl -sS 'http://127.0.0.1:18080/api/items'
curl -sS 'http://127.0.0.1:18080/api/profile'
curl -sS 'http://127.0.0.1:18080/api/orders'
```

Vì không có tham số `user`, `$arg_user` thường rỗng cho cả ba request. Chúng có xu hướng vào cùng một backend, dù path khác nhau. Đây là cách tái hiện trực tiếp nguy cơ hotspot khi ứng dụng dùng khóa có thể thiếu.

### 10.6. Xem log của từng request

```bash
tail -n 20 /tmp/nginx-hash-lab/logs/access.log
```

Log có thể có dạng:

```text
"GET /api/items?user=alice HTTP/1.1" key="alice" upstream="127.0.0.1:19082" upstream_status="200" status=200 request_time=0.002
```

Các giá trị thời gian, port được chọn và thứ tự request chỉ minh họa. `$upstream_addr` là tín hiệu hữu ích để kiểm tra backend cuối/ngay cả chuỗi retry; khi có nhiều lần thử upstream, biến có thể chứa nhiều địa chỉ.

**Không ghi giá trị session/token thật vào log** chỉ để debug hash key. Lab dùng tên người dùng giả; production cần xem quy định bảo vệ dữ liệu và ẩn thông tin định danh.

### 10.7. So sánh `hash` thường và `consistent`

Trong file lab, đổi:

```nginx
hash $arg_user consistent;
```

thành:

```nginx
hash $arg_user;
```

Chạy `nginx -t` rồi reload **đúng instance lab**:

```bash
nginx -s reload \
  -c /tmp/nginx-hash-lab/nginx-hash.conf \
  -p /tmp/nginx-hash-lab/
```

Trong nhóm backend ổn định, cùng khóa vẫn thường chọn cùng backend. Điểm khác biệt lớn bộc lộ khi **thêm/bỏ peer hoặc thay trọng số**: consistent hashing được thiết kế để giảm remap.

Để so sánh một cách có số liệu, cần lưu kết quả `user → upstream` cho **nhiều khóa** trước và sau khi sửa danh sách. Không dùng chỉ ba khóa trong ví dụ rồi khẳng định một thuật toán có tỉ lệ remap cụ thể.

Nếu muốn thêm backend D cổng 19084 trong lab, cần khai báo **cả backend server mock 19084 và entry trong upstream** trước khi đo; không thêm một địa chỉ không có process lắng nghe rồi coi lỗi kết nối là hiệu ứng băm.

### 10.8. Dừng lab

```bash
nginx -s quit \
  -c /tmp/nginx-hash-lab/nginx-hash.conf \
  -p /tmp/nginx-hash-lab/
```

Xác nhận instance lab đã dừng rồi mới dọn các file test. Không chạy lệnh này với prefix, PID hoặc config của production.

## 11. Đánh giá tải: key skew và hot keys

Consistent hashing giải quyết **sự ổn định của mapping**, không bảo đảm **tải tương đương**.

Giả sử có ba tenant:

| Tenant | Request mỗi phút | Backend hash chọn |
|---|---:|---|
| `tenant-small-a` | 100 | A |
| `tenant-small-b` | 120 | B |
| `tenant-large` | 20.000 | C |

Dù cả ba giá trị tenant có phân bố qua ba node khác nhau, backend C vẫn chịu gần như toàn bộ traffic. Tăng số backend **không nhất thiết** làm tenant lớn chia tải: một khóa có xu hướng chỉ ánh xạ đến một backend khỏe tại một thời điểm.

### 11.1. Cách xử lý hot key

Tùy ứng dụng, có thể:

- Chọn khóa hạt mịn hơn, ví dụ object ID thay vì tenant ID, nếu semantics cho phép.
- Tách tenant lớn sang upstream/nhóm worker riêng có đủ năng lực.
- Dùng caching hoặc replication để nhiều node cùng phục vụ một tài nguyên phổ biến.
- Đặt giới hạn request phù hợp, tránh người dùng/tenant gây quá tải.
- Tăng tài nguyên backend đang sở hữu hot key.
- Kiểm tra liệu việc giữ affinity có thực sự cần cho correctness hay chỉ là tối ưu performance.

Không tự thêm yếu tố ngẫu nhiên vào khóa nếu ứng dụng cần cùng đối tượng phải quay lại đúng backend. Một random suffix có thể làm mất toàn bộ lợi ích locality.

### 11.2. Cardinality và entropy của khóa

- **Cardinality thấp:** chỉ có vài giá trị khóa (ví dụ `free`/`premium`), dễ tạo hotspot.
- **Cardinality cao, ổn định:** hàng nghìn user/session/object ID phù hợp hơn với phân phối rộng, nếu traffic tương đối đa dạng.
- **Cardinality cao nhưng biến động vô ích:** timestamp, random query hoặc request ID duy nhất làm mỗi request có khóa mới, gần như không còn lợi ích cùng-key locality.
- **Key hot:** một khóa có tần suất lớn có thể chi phối tải dù có nhiều giá trị khác.

Cần đo **request per key**, không chỉ số lượng giá trị key.

### 11.3. Weight không sửa được mọi lệch tải

Tăng trọng số backend C có thể khiến nhiều khóa được phân về C hơn, nhưng nếu C đã giữ một tenant rất nóng, thêm khóa vào C có thể làm tải còn nặng. Trọng số chỉ là một phần của thiết kế năng lực và không thay thế phân tích lưu lượng.

## 12. IP thật, header tin cậy và bảo mật

Một sơ đồ hay gặp:

```text
Internet client → CDN/LB → Nginx → application pool
```

Nginx có thể nhìn IP của CDN/LB ở `$remote_addr`. Nếu dùng `hash $remote_addr consistent;` mà không cấu hình HTTP realip đúng, nhiều client có thể cùng hash đến một node vì cùng địa chỉ proxy.

Một cấu hình realip chỉ mang tính minh họa:

```nginx
http {
    # Thay bằng IP thực sự của LB đáng tin.
    set_real_ip_from 10.20.0.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    upstream pool {
        hash $remote_addr consistent;
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
    }

    server {
        listen 8080;
        location / {
            proxy_pass http://pool;
        }
    }
}
```

Chỉ dùng `set_real_ip_from` với proxy **thật sự đáng tin**. Không dùng `0.0.0.0/0` hoặc `::/0` tùy tiện: nếu Nginx cho phép client trực tiếp gửi `X-Forwarded-For` và tin header đó, địa chỉ có thể bị giả mạo.

Tương tự, `hash $http_x_tenant_id consistent;` dùng một header không tự được xác thực; một client có thể đổi key để tác động phân phối. Backend phải kiểm tra quyền truy cập dữ liệu tenant. **Hash không phải cơ chế bảo mật hay phân quyền.**

## 13. Quan sát và vận hành khi thay đổi upstream

### 13.1. Những tín hiệu nên thu thập

| Tín hiệu | Tại sao quan trọng |
|---|---|
| Request count theo `$upstream_addr` | Thấy phân bố tải giữa node |
| `$upstream_status` | Nhận biết lỗi và chuỗi retry |
| `$upstream_response_time` | Thấy latency theo backend |
| `$request_time` | So sánh toàn bộ thời gian request |
| Tỷ lệ 502/503/504 | Theo dõi khả dụng upstream |
| CPU, RAM, queue, active connections từng backend | Phát hiện tải lệch/hot key |
| Cache hit rate của backend | Đánh giá locality, cache warm-up |
| Số khóa đổi node khi scale | Đo hiệu quả consistent hashing |
| Số request không có khóa | Phát hiện empty key hotspot |

Một định dạng log mẫu:

```nginx
http {
    log_format upstream_hash
        'request="$request" '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'upstream_time="$upstream_response_time"';

    access_log /var/log/nginx/upstream-hash.log upstream_hash;
}
```

Đây là đoạn cấu hình nằm ở `http`. Log trên **không cố ý ghi cookie hoặc token**, nhưng request line có thể vẫn chứa query string nhạy cảm. Trong production, cân nhắc chính sách lọc log và quyền truy cập.

### 13.2. Kịch bản triển khai thêm node

Trước khi thêm peer:

1. Xác định mục tiêu: giảm CPU, tăng cache capacity hay mở rộng tenant throughput?
2. Ghi nhận trạng thái hiện tại: p95/p99 latency, tải/peer, lỗi, cache hit, request phân bố.
3. Bảo đảm backend mới có dữ liệu/cấu hình/secret/schema tương thích.
4. Thêm peer theo quy trình triển khai phù hợp với bản Nginx, kiểm tra `nginx -t` rồi áp dụng đúng instance.
5. Theo dõi tỷ lệ lỗi, remapping, cache miss và tải node mới.
6. Có kế hoạch rollback nếu backend mới không phù hợp.

Consistent hashing giảm số key cần đổi node nhưng **không thay thế rollout và health check**.

### 13.3. Thay đổi DNS không đồng nghĩa Nginx tự đổi peer lập tức

Nếu `upstream` dùng hostname, việc backend đổi IP theo DNS còn phụ thuộc cách Nginx phân giải tên, thời điểm khởi tạo/reload và tính năng runtime DNS re-resolution của phiên bản/sản phẩm đang dùng. Không giả định mọi upstream tự động thấy pod IP mới chỉ vì DNS đã cập nhật.

Trong Kubernetes hoặc hệ thống autoscaling, cần xác định cách ingress/service discovery và Nginx cập nhật membership, thay vì chỉ thêm `consistent` rồi cho rằng mọi quy trình scale đã được giải quyết.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| `nginx -t` báo `"hash" directive is not allowed here` | Đặt `hash` ngoài upstream HTTP | Kiểm tra cây `http → upstream` |
| `nginx -t` báo `unknown directive "hash"` | Module không hỗ trợ/binary khác | `nginx -V` và module/build |
| Tất cả guest request về một node | Key cookie/arg/header đang rỗng | Log key đã ẩn danh, thử request thiếu key |
| Mọi client về một backend dù có nhiều IP thật | Dùng `$remote_addr` nhưng Nginx chỉ thấy LB | Kiểm tra realip và peer TCP |
| Cùng user đổi backend sau đăng nhập | Cookie mới được phát hành hoặc bị rotate | Kiểm tra key trước/sau login |
| Cùng request URI nhưng kết quả khác | Upstream thay membership, peer lỗi, retry hoặc key khác | `$upstream_addr`, status và raw key |
| Thêm backend làm nhiều cache miss | Key remap và backend mới cache lạnh | Đo cache hit, warm-up |
| Một node luôn 100% CPU | Hot key, tenant lớn hoặc phân bố yêu cầu lệch | Request count/key/peer và trọng số |
| 502 khi một peer lỗi | Kết nối upstream thất bại, retry không đủ điều kiện | Error log, `proxy_next_upstream`, backend health |
| Session mất khi peer đổi | State lưu cục bộ trên node, không được chia sẻ | Shared session store/replication |
| Backend mới không được chọn | Chưa nạp cấu hình mới, health/membership/DNS sai | `nginx -T`, access log, upstream status |
| Dùng `hash $request_uri` nhưng query thay đổi liên tục | Key có query tracking hoặc request ID | Đối chiếu `$request_uri` và `$uri` |
| Cố kết hợp `least_conn` và `hash` | Nhiều phương pháp chọn peer trên một upstream | Chỉ giữ phương pháp phù hợp |
| Khóa do client điều khiển gây mất cân bằng | Tenant/header/arg giả mạo hoặc bị chọn để gây hotspot | Xem trust boundary, rate limit, auth |

### 14.1. Không vội kết luận lỗi thuật toán

Nếu `curl` đến một endpoint trả 502 nhưng hash mapping ổn định, vấn đề có thể là backend không nghe đúng cổng, TLS upstream sai, health không tốt hoặc timeout. Hash chỉ quyết định điểm thử đầu/chuỗi lựa chọn peer; nó không bảo đảm backend hoạt động.

Nếu request được cân bằng đều nhưng CPU vẫn lệch, có thể một node xử lý request tốn tài nguyên hơn, hoặc có queue/DB dependency khác nhau. Đừng chỉ nhìn số request.

## 15. Hash và các giao thức/tính năng khác

### 15.1. HTTPS/TLS

Nếu Nginx kết thúc TLS rồi dùng `proxy_pass` HTTP tới upstream, hash key được đánh giá cho HTTP request phía sau TLS. Thay đổi cổng hoặc chứng chỉ không tự thay logic hash; nhưng `$host`, cookie, URI và cách routing đến `server`/`location` có thể làm khóa khác.

Nếu dùng `hash $remote_addr`, nhiều client IPv4/IPv6 hoặc qua CDN có thể biểu diễn khác nhau. Cần kiểm tra theo kết nối thực tế và source IP đáng tin.

### 15.2. WebSocket

WebSocket bắt đầu bằng HTTP Upgrade rồi chuyển thành kết nối dài. Upstream hash có thể chọn backend **cho handshake ban đầu** khi dùng HTTP proxy thích hợp. Sau khi upgrade, WebSocket là một kết nối hai chiều tới backend đã được chọn; Nginx không định tuyến lại từng frame bằng hash.

Nếu backend bị ngắt giữa chừng, consistent hashing không tự di chuyển trạng thái WebSocket hiện hữu sang node khác. Cần ứng dụng hỗ trợ reconnect và quản lý state phù hợp.

### 15.3. gRPC

Khi dùng `grpc_pass`, Nginx có mô hình upstream của giao thức phù hợp và các chỉ thị liên quan riêng. Không tự suy rằng ví dụ `proxy_set_header` hay hành vi retry của HTTP proxy đều áp dụng y hệt. Nếu cần affinity cho gRPC, phải kiểm tra module, biến key, stream lifetime và khả năng hỗ trợ trong phiên bản đang chạy.

### 15.4. Proxy cache ở Nginx khác cache trên backend

`proxy_cache` lưu response theo chính sách cache của Nginx, còn hash theo URI thường dùng để tận dụng **cache nằm trên từng upstream backend**. Hai nơi lưu này có mô hình TTL, key, eviction và quyền truy cập khác nhau.

Nếu cache của Nginx đã phục vụ request mà không gọi backend, thuật toán upstream hash có thể **không được thực thi** cho request đó. Đừng dựa vào số request được Nginx trả từ cache để suy trực tiếp tần suất backend nhận được.

## 16. Bài tập và đáp án

### Bài 1. Vị trí của `hash`

Cấu hình sau sai ở đâu?

```nginx
http {
    server {
        listen 8080;
        hash $remote_addr consistent;
        location / {
            proxy_pass http://api_pool;
        }
    }
}
```

**Đáp án:** `hash` không hợp lệ trong HTTP `server`; cần khai báo `upstream api_pool { hash ... consistent; server ...; }` ở `http`. Location sau đó tham chiếu `api_pool`.

### Bài 2. Hash theo URI và query

Với `hash $request_uri consistent;`, hai request `/products/42?lang=vi` và `/products/42?lang=en` có bắt buộc đi cùng node không?

**Đáp án:** Không. `$request_uri` có query khác nhau nên hai khóa khác nhau. Chúng có thể tình cờ cùng node, nhưng không có cam kết.

### Bài 3. Cookie thiếu

Một upstream dùng `hash $cookie_sid consistent;`. Phần lớn khách chưa đăng nhập.

**Đáp án:** Khi cookie `sid` thiếu, giá trị key có thể rỗng giống nhau và nhiều request cùng đổ vào một node. Cần có chiến lược cho khách chưa đăng nhập, cân nhắc `map`/fallback và kiểm thử phân bố.

### Bài 4. Thêm backend

Vì sao `hash $uri consistent;` thường có lợi hơn `hash $uri;` khi thêm node vào cluster có cache cục bộ?

**Đáp án:** Consistent hashing giảm lượng khóa bị remap khi membership thay đổi, nên ít cache entry cần warm ở node mới hơn, theo điều kiện phân bố khóa/vòng băm thực tế.

### Bài 5. Một tenant quá lớn

Nhóm ba node có tenant X tạo 80% traffic, các tenant khác chia 20%. Hash theo tenant ID có chắc cân bằng tải không?

**Đáp án:** Không. Tenant X là một hot key có thể dồn phần lớn traffic lên một backend. Cần lựa chọn đơn vị hash khác khi semantics cho phép hoặc tăng/điều chỉnh năng lực riêng cho tenant lớn.

### Bài 6. State chỉ lưu ở RAM

Session của user A chỉ tồn tại trong RAM backend 1. Consistent hashing có bảo đảm session không mất khi backend 1 chết không?

**Đáp án:** Không. Khi peer lỗi, request có thể đến node khác nhưng node đó không có state. Cần shared session store, replication hoặc cơ chế phục hồi session.

### Bài 7. NAT và real IP

`hash $remote_addr consistent;` được dùng sau một LB. Tất cả request có `$remote_addr=10.20.0.10`. Điều gì xảy ra?

**Đáp án:** Mọi request dùng cùng khóa IP LB, dễ dồn vào cùng node. Cần hiểu topology và cấu hình realip đúng từ LB tin cậy, hoặc dùng khóa ứng dụng đáng tin thích hợp hơn.

### Bài 8. Retry và POST

Nginx thử gửi một POST tạo đơn hàng tới backend A, gặp lỗi rồi chọn backend B. Việc dùng consistent hashing có ngăn đơn hàng bị tạo hai lần không?

**Đáp án:** Không. Hash routing không quản lý tính idempotent hay transaction. Cần quy tắc retry an toàn và idempotency key ở backend; không retry không điều kiện những thao tác có side effect.

### Bài 9. Trọng số

Với ba node có trọng số `3:1:2`, có phải mỗi phút luôn nhận đúng 50%, 16,7%, 33,3% request không?

**Đáp án:** Không. Đây là mức phân bố năng lực/khóa mong muốn trong điều kiện lý tưởng. Tần suất và chi phí của từng key có thể khác xa nhau nên số request thực tế không đúng tuyệt đối.

### Bài 10. Affinity theo cookie và sticky cookie

`hash $cookie_session_id consistent;` có tự phát hành session cookie cho browser không?

**Đáp án:** Không. Nginx chỉ dùng giá trị cookie đã có làm hash key. Việc phát hành/xác minh session cookie thuộc ứng dụng hoặc cơ chế sticky session chuyên dụng khác.

### Bài 11. Quan sát backend thật

Một user có nhiều URI khác nhau nhưng khóa `$arg_user` không đổi. Nên quan sát biến gì để kiểm tra upstream được chọn?

**Đáp án:** `$upstream_addr`, kết hợp `$upstream_status` và log request phù hợp. Nếu có retry, có thể nhìn thấy nhiều địa chỉ; không mặc định chỉ có một peer cho mọi request.

### Bài 12. Hash key và dữ liệu nhạy cảm

Backend cần affinity theo session. Có nên ghi mọi giá trị `$cookie_session_id` vào access log để debug không?

**Đáp án:** Không nên. Đây có thể là session secret. Chỉ log tối thiểu cần thiết, bảo vệ dữ liệu và dùng dữ liệu giả trong lab.

## 17. Checklist thiết kế hash routing

Trước khi áp dụng consistent hashing lên một upstream production, hãy xác nhận:

- [ ] Mục tiêu thật sự là **locality/affinity theo khóa**, không chỉ cân tải đều.
- [ ] Đã chọn đúng đơn vị hash: request, object, user, session hay tenant.
- [ ] Khóa có ổn định qua request cần gắn với nhau hay không.
- [ ] Đã thử cookie/header/arg **thiếu, rỗng, thay đổi và có giá trị giả**.
- [ ] Đã xem cardinality và các hot key có thể gây lệch tải.
- [ ] Không lấy dữ liệu client chưa được tin làm cơ sở bảo mật.
- [ ] Nếu hash theo IP sau proxy, realip được thiết kế đúng với danh sách proxy đáng tin.
- [ ] Các backend là stateless hoặc có shared session/data store phù hợp khi mapping thay đổi.
- [ ] Có chính sách failover, timeout và retry an toàn đối với non-idempotent requests.
- [ ] Đã xác nhận phân bố tải khi `weight` thay đổi và sau khi thêm/bỏ peer.
- [ ] Đã kiểm tra module/binary Nginx và cú pháp `hash` đúng trong `upstream`.
- [ ] Có log/metrics về `$upstream_addr`, status, latency, CPU và cache hit.
- [ ] Có kế hoạch cache warm-up/data migration nếu backend giữ cache/state cục bộ.
- [ ] Phân biệt HTTP proxy, WebSocket, gRPC và cache Nginx với cache của backend.
- [ ] Đã chạy `nginx -t`, áp dụng đúng instance và kiểm thử request thực tế sau reload.

## 18. Kết luận

Directive `hash key;` cho phép Nginx chọn backend dựa trên giá trị khóa thay vì chỉ luân phiên request. Dạng `hash key consistent;` sử dụng vòng băm Ketama để **giảm số khóa bị chuyển node** khi thêm, bỏ hoặc thay đổi các backend.

Để sử dụng hiệu quả, phải hiểu rằng **khóa quyết định kết quả**: khóa thiếu tạo hotspot, khóa thay liên tục làm mất affinity, khóa quá tập trung tạo tải lệch và khóa do client giả mạo không thể làm cơ sở phân quyền. Consistent hashing không tự sao chép session, không tự health-check mọi backend và không bảo đảm request luôn đến đúng một node khi lỗi hoặc retry.

Khi phối hợp lựa chọn khóa phù hợp, upstream khỏe, session/data store đáng tin và đo tải thực tế, Nginx có thể tăng cache locality và giảm gián đoạn trong quá trình mở rộng nhóm backend — nhưng **tính đúng đắn của ứng dụng vẫn phải độc lập với việc một khóa luôn gắn với một máy**.

## Tài liệu tham khảo

- [NGINX — ngx_http_upstream_hash_module: hash](https://nginx.org/en/docs/http/ngx_http_upstream_hash_module.html)
- [NGINX — ngx_http_upstream_module: upstream, server, weight, max_fails, fail_timeout](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — ngx_http_upstream_ip_hash_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#ip_hash)
- [NGINX — ngx_http_proxy_module: proxy_pass và proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [NGINX — ngx_http_map_module](https://nginx.org/en/docs/http/ngx_http_map_module.html)
