# Phân biệt proxy_ssl_server_name, proxy_ssl_name và Host gửi tới upstream

## 1. Bài toán: TLS đã kết nối được nhưng Nginx vẫn trả 502 hoặc backend chọn nhầm website

Một hệ thống có Nginx làm reverse proxy:

~~~mermaid
flowchart LR
    C["Client\nhttps://shop.example.com"] -->|"TLS chặng 1"| N["Nginx\nshop.example.com"]
    N -->|"TLS chặng 2"| U["HTTPS backend\n10.0.2.21:443"]
    U --> APP["API / application"]
~~~

Nginx cần chuyển request tới `https://api.internal.example`. Trong quá trình vận hành có thể gặp các hiện tượng:

- Client đã truy cập HTTPS vào Nginx thành công, nhưng route API trả **502 Bad Gateway** và error log ghi lỗi xác minh certificate upstream.
- Nginx bắt tay TLS với backend thành công nhưng backend trả trang mặc định, **404** hoặc redirect tới một hostname không mong muốn.
- Một nhóm `upstream` mang tên `api_pool` dùng nhiều server có certificate cho `api.internal.example`; Nginx kiểm tra nhầm tên `api_pool`.
- Người quản trị thêm `proxy_set_header Host $host;` để “sửa SNI”, nhưng chứng thư backend vẫn không khớp.
- Người quản trị bật `proxy_ssl_server_name on;`, song không bật xác minh chứng thư upstream, khiến kết nối mã hóa nhưng **chưa xác thực danh tính backend**.

Nguyên nhân chung là **ba khái niệm tên miền đang bị gộp thành một**:

1. `proxy_ssl_server_name`: **có gửi TLS SNI lên upstream hay không**.
2. `proxy_ssl_name`: **tên dùng trong xác minh certificate upstream**, đồng thời là tên đưa vào TLS SNI khi đã bật gửi SNI.
3. `proxy_set_header Host ...`: **giá trị HTTP Host mà ứng dụng/backend nhận** sau khi kết nối TLS được thiết lập.

Ba cơ chế này thuộc **hai lớp giao thức khác nhau**: TLS và HTTP. Chúng có thể dùng cùng một tên để đơn giản hóa vận hành, nhưng không bắt buộc có cùng giá trị.

Bài thuộc chương **TLS và HTTPS** của mô-đun **NETWORK_PROXY_NGINX**. Nội dung gắn với việc cấu hình Nginx làm web server và reverse proxy sử dụng virtual host, `location`, `upstream`, cân bằng tải và HTTPS; đồng thời đề cập những hệ quả đối với WebSocket, gRPC, cache, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán backend.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt rõ ý nghĩa, giá trị mặc định và phạm vi tác động của ba directive.
2. Xác định hostname ở **client URL**, `proxy_pass`, DNS upstream, **TLS SNI**, **certificate validation** và **HTTP Host**.
3. Cấu hình HTTPS upstream **có xác minh danh tính**, tránh nhầm việc mã hóa với việc xác thực.
4. Hiểu vì sao dùng tên nhóm `upstream` hoặc IP literal có thể đòi cấu hình `proxy_ssl_name` tường minh.
5. Thiết kế tên upstream khi dùng nhiều backend, nhiều SNI virtual host hoặc chọn backend động bằng biến.
6. Kiểm thử từng biến số bằng `openssl s_client`, `curl --resolve` và một lab Nginx có hai certificate.
7. Chẩn đoán lỗi 502 do TLS, lỗi HTTP Host dẫn đến route sai, và lỗi resolver không liên quan trực tiếp tới SNI.
8. Vận hành an toàn với trust store, private CA, certificate rotation và logging phù hợp.

## 2. Nhận diện hai TLS/HTTP chặng độc lập

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant N as Nginx
    participant B as Backend HTTPS
    C->>N: TLS ClientHello / SNI shop.example.com
    N-->>C: Certificate cho shop.example.com
    C->>N: HTTP GET /api/items, Host shop.example.com
    Note over N: location chọn proxy_pass HTTPS
    N->>B: TLS ClientHello / SNI api.internal.example
    B-->>N: Certificate cho api.internal.example
    Note over N: Kiểm tra chain, hostname, thời hạn nếu bật verify
    N->>B: HTTP GET /api/items, Host theo proxy_set_header
    B-->>N: HTTP response
    N-->>C: HTTP response qua TLS đầu vào
~~~

Trong sơ đồ:

- **TLS chặng 1 (client → Nginx):** Nginx dùng `listen ... ssl`, `ssl_certificate` và `ssl_certificate_key` để trình bày chứng thư cho client. `server_name`/SNI giúp chọn virtual host và certificate.
- **TLS chặng 2 (Nginx → backend):** Nginx đóng vai **TLS client**; `proxy_pass https://...`, `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify` và trust CA liên quan tới chặng này.
- **HTTP chặng 2:** chỉ sau khi TLS upstream được thiết lập, Nginx gửi request HTTP có `Host` được gán theo `proxy_set_header` hoặc giá trị mặc định.

**Đừng dùng certificate hợp lệ trên chặng 1 để suy ra chặng 2 đã được xác minh.** Nginx có thể phục vụ HTTPS public chuẩn xác nhưng không xác minh được một upstream HTTPS, hoặc đang kết nối tới sai backend.

## 3. Bảng so sánh ba directive quan trọng nhất

| Chỉ thị | Điều khiển gì? | Lớp giao thức | Giá trị mặc định/điển hình |
| --- | --- | --- | --- |
| `proxy_ssl_server_name on` | Bật gửi **Server Name Indication (SNI)** trong TLS handshake Nginx → upstream. | **TLS** | Mặc định **`off`** trong HTTP proxy module. |
| `proxy_ssl_name api.internal.example` | Tên để xác minh certificate upstream; tên dùng cho SNI khi bật `proxy_ssl_server_name`. | **TLS** | Mặc định dựa trên `$proxy_host`. |
| `proxy_set_header Host api.internal.example` | Đặt HTTP `Host` mà upstream application nhận. | **HTTP** | Nếu không ghi đè, Nginx proxy module thường dùng `Host $proxy_host`. |

Hai directive bổ sung **không thể bỏ qua khi nói tới xác minh TLS**:

~~~nginx
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
~~~

`proxy_ssl_verify` xác định **có kiểm tra certificate upstream hay không**. Ở HTTP proxy module, mặc định của nó là **`off`**. `proxy_ssl_trusted_certificate` cung cấp các CA certificate mà Nginx dùng để xác minh upstream. Nếu cần kiểm tra chain có nhiều cấp intermediate, phải xét thêm `proxy_ssl_verify_depth` và chain thực tế.

**Bật `proxy_ssl_server_name on` không tự bật `proxy_ssl_verify on`.** SNI giúp backend chọn chứng thư/virtual host phù hợp; nó không tự đảm bảo chứng thư đó đáng tin cậy.

### Công thức ghi nhớ

~~~text
proxy_ssl_server_name = có gửi tên TLS SNI hay không?
proxy_ssl_name        = tên TLS muốn xác minh và gửi trong SNI.
proxy_set_header Host = tên HTTP mà backend/ứng dụng sẽ nhận.

proxy_ssl_verify      = Nginx có thực sự xác minh chứng thư không?
proxy_ssl_trusted_certificate = CA nào được Nginx tin khi xác minh?
~~~

Đây là năm câu hỏi **riêng biệt**. Chỉ sửa một trường có thể thay đổi hành vi một lớp, nhưng không tự sửa lỗi ở những lớp khác.

## 4. proxy_ssl_server_name: bật hay tắt TLS SNI?

### 4.1. SNI xuất hiện khi nào?

**Server Name Indication** là một extension trong TLS ClientHello. Nó cho phép TLS server chọn certificate hoặc cấu hình TLS phù hợp khi **nhiều hostname cùng chia sẻ một địa chỉ IP và cổng**.

Ví dụ một backend Nginx phục vụ cả hai tên:

~~~text
10.0.2.21:443
  ├─ api.internal.example     → certificate A
  └─ dashboard.internal.example → certificate B
~~~

Khi Nginx reverse proxy kết nối backend bằng HTTPS, gửi `SNI=api.internal.example` giúp backend trình bày certificate A thay vì certificate mặc định của listener đó.

Trong Nginx HTTP proxy:

~~~nginx
proxy_ssl_server_name on;
~~~

bật gửi tên TLS; mặc định thường là:

~~~nginx
proxy_ssl_server_name off;
~~~

### 4.2. Nếu không bật SNI thì sao?

Backend vẫn có thể chấp nhận TLS kết nối, nhưng sẽ chọn một certificate theo **default TLS server** hoặc chính sách riêng. Nếu certificate đó không có SAN cho tên mà Nginx cần xác minh, TLS verification có thể thất bại.

Tuy nhiên, **thiếu SNI không phải lúc nào cũng gây lỗi**:

- Nếu backend chỉ có một HTTPS virtual host và certificate mặc định đúng tên, TLS vẫn có thể thành công.
- Nếu Nginx đang tắt `proxy_ssl_verify`, handshake có thể thành công dù certificate sai tên; điều đó **không có nghĩa kết nối an toàn theo danh tính**.
- Với một số backend không dùng SNI để chọn certificate, bật SNI không thay đổi certificate được gửi.

**Kết luận:** bật SNI khi backend cần hostname cụ thể hoặc khi muốn cấu hình nhất quán, nhưng phải kiểm tra chứng thư thực tế và bật xác minh danh tính theo yêu cầu bảo mật.

### 4.3. SNI không phải HTTP Host

TLS ClientHello được xử lý **trước** request HTTP. Backend có thể chọn certificate từ SNI, sau đó dùng HTTP Host để chọn virtual host/tenant/route.

~~~text
TLS SNI:  api.internal.example
HTTP Host: shop.example.com
~~~

Đây là một cấu hình có thể có chủ đích: TLS certificate của backend hợp lệ cho hostname nội bộ, còn ứng dụng định tuyến theo hostname public. Nhưng nếu backend chỉ chấp nhận `Host: api.internal.example`, nó có thể trả 404 hoặc một vhost khác.

Không nói “SNI là giá trị của Host header” vì đây là **hai trường của hai giao thức khác nhau**.

## 5. proxy_ssl_name: tên dùng trong TLS upstream

Một ví dụ tường minh:

~~~nginx
location /api/ {
    proxy_pass https://10.0.2.21:443;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

    proxy_set_header Host api.internal.example;
}
~~~

Nginx kết nối TCP tới `10.0.2.21:443` nhưng dùng `api.internal.example` trong TLS SNI và để so khớp certificate upstream khi bật verify. Việc TCP target là IP không yêu cầu certificate phải có IP SAN nếu **danh tính đã được cấu hình rõ để xác minh là hostname DNS**.

**Lưu ý bảo mật:** dùng hostname để verify trong khi kết nối tới một IP được chọn vẫn cần tin tưởng rằng IP thuộc backend hợp lệ. Verify bảo vệ khỏi việc backend không có chứng thư đúng tên được CA tin cậy, nhưng cũng cần quản lý CA, DNS/routing và egress.

### 5.1. Giá trị mặc định là $proxy_host

HTTP proxy module dùng mặc định tương đương:

~~~nginx
proxy_ssl_name $proxy_host;
~~~

`$proxy_host` phản ánh tên/địa chỉ upstream lấy từ cấu hình `proxy_pass` theo ngữ nghĩa Nginx. Đừng tự coi nó luôn là hostname bên trong SAN của certificate.

Ví dụ:

~~~nginx
upstream api_pool {
    server 10.0.2.21:443;
    server 10.0.2.22:443;
}

location /api/ {
    proxy_pass https://api_pool;
    proxy_ssl_server_name on;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
}
~~~

Ở đây tên trong `proxy_pass` là **`api_pool` — tên nhóm upstream**, không phải hostname certificate của `10.0.2.21` hay `10.0.2.22`. Nếu các backend đều có certificate cho `api.internal.example`, dựa vào tên mặc định có thể tạo **hostname mismatch** hoặc SNI không mong đợi.

Cách cấu hình rõ ràng:

~~~nginx
location /api/ {
    proxy_pass https://api_pool;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
    proxy_ssl_verify_depth 2;

    proxy_set_header Host api.internal.example;
}
~~~

Giờ **tên TLS được xác minh** không phụ thuộc tên logic `api_pool`. Điều kiện là **mọi server trong pool** phải có khả năng trình bày certificate hợp lệ cho `api.internal.example`, hoặc cần phân tách pool/thiết kế tên TLS theo từng backend.

### 5.2. proxy_ssl_name liên quan cả verification lẫn SNI

Đây là hai tình huống dễ bỏ sót:

~~~nginx
# Đặt tên verify, nhưng không gửi SNI.
proxy_ssl_name api.internal.example;
proxy_ssl_server_name off;
proxy_ssl_verify on;
~~~

Nginx vẫn dùng tên `api.internal.example` để **xác minh** certificate khi bật verify, nhưng **không gửi SNI**. Nếu backend chọn certificate mặc định không khớp, verification có thể lỗi.

~~~nginx
# Gửi SNI với tên định rõ, nhưng không xác minh certificate.
proxy_ssl_name api.internal.example;
proxy_ssl_server_name on;
proxy_ssl_verify off;
~~~

Backend có thể chọn certificate đúng tên dựa trên SNI, nhưng Nginx **không kiểm tra danh tính upstream**. Không sử dụng tình huống thứ hai làm bằng chứng rằng hệ thống đã có mutual trust.

### 5.3. proxy_ssl_name là hostname, không phải URL

Viết:

~~~nginx
proxy_ssl_name api.internal.example;
~~~

Không viết:

~~~nginx
# Sai ý nghĩa: đây không phải một URL cho proxy_ssl_name.
proxy_ssl_name https://api.internal.example:443/path;
~~~

`proxy_ssl_name` cần **tên DNS thích hợp cho TLS hostname verification và SNI**, không phải scheme, đường dẫn hoặc query string. Cổng kết nối thuộc `proxy_pass`/`upstream`; đường dẫn HTTP thuộc request URI và ứng dụng.

Nếu cần tên thay đổi theo request, có thể dùng biến, nhưng mọi giá trị phải được **chọn từ tập hostname tin cậy** và được xác minh bằng certificate phù hợp. Không lấy trực tiếp một URL tùy ý do client gửi làm tên TLS hoặc đích backend.

## 6. proxy_set_header Host: tên HTTP được chuyển tiếp tới backend

Một ứng dụng HTTPS upstream có thể dựa vào HTTP Host để:

- Chọn website/tenant theo virtual host.
- Sinh redirect `Location` hoặc URL tuyệt đối.
- Kiểm tra origin, CSRF, cookie domain hoặc allowed hosts.
- Route request tới API backend đúng.
- Tạo log/metrics theo hostname được phục vụ.

Chỉ thị:

~~~nginx
proxy_set_header Host api.internal.example;
~~~

làm upstream nhận HTTP Host như `api.internal.example`. Nó **không**:

- Gửi TLS SNI thay cho `proxy_ssl_server_name`.
- Bật TLS certificate verification.
- Thay đổi địa chỉ IP mà Nginx kết nối.
- Làm certificate thiếu SAN bỗng hợp lệ.
- Tự thay HTTP Host của request mà client đã gửi tới Nginx.

### 6.1. Host mặc định không nhất thiết là Host từ client

Theo cấu hình mặc định của HTTP proxy module, Host gửi upstream thường tương đương:

~~~nginx
proxy_set_header Host $proxy_host;
~~~

Với `proxy_pass https://api_pool;`, `$proxy_host` liên quan đến tên upstream được chỉ định, **không nhất thiết** là `shop.example.com` từ client. Nếu backend cần nhận hostname public, phải cấu hình rõ.

So sánh:

| Cấu hình | HTTP Host backend thấy | Khi nào phù hợp |
| --- | --- | --- |
| `proxy_set_header Host $proxy_host;` | Host lấy từ đích `proxy_pass` theo cơ chế Nginx. | Backend chấp nhận hostname upstream tương ứng. |
| `proxy_set_header Host $host;` | Host mà Nginx xác định từ request/virtual host. | Backend phục vụ ứng dụng theo hostname public. |
| `proxy_set_header Host $http_host;` | Giá trị Host đầu vào gần nguyên dạng, có thể kèm port. | Chỉ khi đã xác định và kiểm soát trust/normalization phù hợp. |
| `proxy_set_header Host api.internal.example;` | Host nội bộ cố định. | Backend đòi một HTTP virtual host nội bộ cụ thể. |

**Khuyến cáo:** không chọn `$http_host` chỉ vì muốn “giữ nguyên” mà bỏ qua kiểm soát Host. Đây là dữ liệu do client có thể ảnh hưởng, có thể kèm port và có thể tác động routing, redirect hoặc chính sách bảo mật phía backend.

### 6.2. Cùng một SNI, hai HTTP Host khác nhau

Giả sử certificate của backend có SAN `DNS:api.internal.example`:

~~~nginx
proxy_ssl_server_name on;
proxy_ssl_name api.internal.example;
proxy_ssl_verify on;
~~~

Bạn vẫn có thể chọn:

~~~nginx
# Backend xác thực theo host nội bộ:
proxy_set_header Host api.internal.example;
~~~

hoặc:

~~~nginx
# Backend giữ hostname công khai:
proxy_set_header Host $host;
~~~

Cả hai có thể tạo **TLS handshake hợp lệ**, nhưng ứng dụng có thể trả response khác nhau dựa trên HTTP Host. Một request qua Nginx trả 404 với TLS upstream không lỗi thường là tín hiệu cần kiểm tra Host/URI/route ứng dụng, không phải lập tức đổi `proxy_ssl_name`.

## 7. Ma trận SNI, tên verify và Host

Giả sử backend tại `10.0.2.21:443` có hai TLS virtual host:

~~~text
SNI=api.internal.example      → certificate api.internal.example
SNI=default.internal.example  → certificate default.internal.example
Không có SNI                 → certificate default.internal.example
~~~

Nginx muốn xác minh certificate cho `api.internal.example`, đã tin CA và `proxy_ssl_verify on`. Trong điều kiện backend chọn certificate như bảng:

| `proxy_ssl_server_name` | `proxy_ssl_name` | HTTP Host | Kết quả cần chú ý |
| --- | --- | --- | --- |
| `on` | `api.internal.example` | `api.internal.example` | TLS có thể hợp lệ, HTTP route theo host nội bộ. |
| `on` | `api.internal.example` | `shop.example.com` | TLS vẫn có thể hợp lệ; HTTP route/redirect tùy app. |
| `off` | `api.internal.example` | `api.internal.example` | Backend có thể trả default cert, gây hostname mismatch. |
| `on` | `wrong.internal.example` | `api.internal.example` | SNI khác, cert chọn sai hoặc verify name mismatch. |
| `on` | `api.internal.example` | `api.internal.example`, nhưng `proxy_ssl_verify off` | Có SNI, **không xác minh danh tính**. |
| `on` | tên mặc định `api_pool` | `api.internal.example` | Certificate không nhất thiết có SAN `api_pool`; có nguy cơ 502 khi verify. |

Bảng **không khẳng định mọi backend sẽ hoạt động y hệt**. Một số backend dùng một certificate cho nhiều SAN, hoặc không chọn vhost theo SNI/Host; đây là ma trận để **tách ba biến số khi kiểm thử**, không phải một kết luận chỉ nhìn cú pháp.

### Quy tắc kiểm thử

1. Kiểm tra TLS riêng bằng `openssl s_client -servername ...` trên đúng backend.
2. Kiểm tra certificate chain và hostname bằng `-verify_hostname`, `-verify_return_error` và CA đáng tin cậy.
3. Kiểm tra HTTP Host bằng client gửi request sau TLS, hoặc xem log/backend echo giá trị Host.
4. Chỉ sau đó kiểm tra kết quả khi request đi qua Nginx reverse proxy.
5. Đối chiếu Nginx error log để phân biệt TLS verify failure với HTTP 404/503 hợp lệ.

## 8. Cấu hình an toàn mẫu: public hostname khác backend TLS hostname

Đây là cấu hình minh họa cho một API phía sau Nginx:

~~~nginx
upstream order_api_tls {
    server 10.0.2.21:443;
    server 10.0.2.22:443;
}

server {
    listen 443 ssl;
    server_name shop.example.com;

    # TLS phía client → Nginx.
    ssl_certificate     /etc/nginx/tls/shop.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.privkey.pem;

    location /api/ {
        proxy_pass https://order_api_tls;

        # TLS Nginx → upstream.
        proxy_ssl_server_name on;
        proxy_ssl_name api.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
        proxy_ssl_verify_depth 2;

        # HTTP tới ứng dụng phía sau.
        proxy_set_header Host api.internal.example;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
    }
}
~~~

**Giả định phải được kiểm tra trước khi dùng thật:**

- Hai backend `10.0.2.21:443` và `10.0.2.22:443` tồn tại, reachable từ Nginx và thực sự phục vụ HTTPS.
- Cả hai có certificate chứa SAN phù hợp `api.internal.example`, được ký bởi CA trong `internal-ca.pem` hoặc chuỗi CA mà file đó tin.
- `ssl_certificate`/`ssl_certificate_key` phía public là cặp hợp lệ cho `shop.example.com`.
- Backend hiểu `Host: api.internal.example`. Nếu ứng dụng cần `shop.example.com`, phải đổi Host có chủ đích và kiểm tra redirect/cookie/CORS.
- `proxy_pass https://order_api_tls;` không kèm phần URI. Với request chưa bị rewrite, backend thường nhận đường dẫn gốc như `/api/orders/42`. Nếu API cần bỏ prefix `/api/`, phải thiết kế URI mapping riêng, không sửa Host/SNI để giải quyết routing.
- `X-Forwarded-For` từ client không được mặc định là nguồn tin cậy; nếu sau CDN/LB, phải thiết kế Real IP và trust chain theo hạ tầng.

### Kiểm tra từ một phía khác

Bạn có thể cấu hình upstream dùng hostname DNS trực tiếp:

~~~nginx
location /api/ {
    proxy_pass https://api.internal.example;
    proxy_ssl_server_name on;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
    proxy_set_header Host api.internal.example;
}
~~~

Đối với cấu hình tĩnh thông thường, Nginx có thể sử dụng tên host trong `proxy_pass` làm tên mặc định cho SSL, nhưng **khai báo `proxy_ssl_name api.internal.example;` tường minh vẫn hữu ích** khi người đọc cần kiểm toán danh tính TLS hoặc khi chuyển sang named upstream/đích động.

## 9. Nhiều backend, mỗi backend có certificate riêng: một tên verify có đủ không?

Một upstream pool có:

~~~nginx
upstream api_pool {
    server api-a.internal.example:443;
    server api-b.internal.example:443;
}
~~~

Giả sử:

- Server A chỉ có certificate `DNS:api-a.internal.example`.
- Server B chỉ có certificate `DNS:api-b.internal.example`.
- Không certificate nào có SAN chung `api.internal.example`.

Nếu cấu hình:

~~~nginx
proxy_ssl_name api.internal.example;
proxy_ssl_verify on;
~~~

việc xác minh sẽ thất bại nếu certificate của peer được chọn **không bao phủ** tên chung đó. Nginx không tự thay `proxy_ssl_name` theo từng thành viên upstream một cách thần kỳ chỉ vì pool có nhiều dòng `server`.

### Các phương án thiết kế

1. **Một danh tính TLS chung cho dịch vụ:** cấp certificate bao phủ `api.internal.example` cho tất cả backend mà Nginx có thể chọn; kết hợp chính sách CA/secrets phù hợp. Đây là lựa chọn đơn giản nếu mọi node được phép đại diện cho cùng dịch vụ.
2. **Nhiều pool hoặc nhiều location tách biệt:** mỗi nhóm/route có `proxy_ssl_name` tương ứng certificate của nó, kết hợp định tuyến và failover có chủ đích.
3. **Chọn một hostname TLS qua allowlist:** dùng `map`/biến khi có cơ chế lựa chọn backend tương ứng, không tự dựng hostname từ dữ liệu request không được kiểm soát.
4. **Thiết kế lại quản lý certificate/node identity:** nếu policy yêu cầu certificate riêng từng node, phải chọn công nghệ/cách kết nối phù hợp để xác minh đúng peer được chọn, không giả định một tên tĩnh có thể kiểm tra mọi certificate riêng biệt.

**Không khuyến cáo giải pháp “tắt `proxy_ssl_verify` để pool chạy được”**. Điều đó che đi bất nhất danh tính TLS và làm giảm bảo đảm về backend thực sự được kết nối.

### Khi backend không phục vụ cùng hostname HTTP

Dù cùng certificate chung, backend A và B vẫn có thể có cấu hình HTTP virtual host khác nhau. TLS success không chứng minh rằng `Host`, URI, cookie hoặc service version tương thích. Kiểm tra response và log của **từng node** khi roll out.

## 10. Khi proxy_pass chứa biến: DNS, SNI và Host đều phải được thiết kế

Một ví dụ an toàn hơn việc lấy URL upstream trực tiếp từ query:

~~~nginx
# Trong http context:
map $host $backend_host {
    default          "";
    app.example.com  app.internal.example;
    api.example.com  api.internal.example;
}
~~~

Trong server block xử lý những hostname đã cho phép:

~~~nginx
server {
    listen 8080;
    server_name app.example.com api.example.com;

    resolver 10.0.0.53 valid=30s;
    resolver_timeout 2s;

    if ($backend_host = "") {
        return 421;
    }

    location / {
        proxy_pass https://$backend_host$request_uri;

        proxy_ssl_server_name on;
        proxy_ssl_name $backend_host;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

        proxy_set_header Host $backend_host;
    }
}
~~~

Đây là **mẫu minh họa**. DNS `10.0.0.53` chỉ là IP ví dụ, phải thay bằng resolver nội bộ thực; certificate của từng hostname trong allowlist phải hợp lệ với CA cấu hình. `if` trong ví dụ dùng **chỉ để `return` ở server context**, không dùng làm cơ chế rewrite phức tạp.

Cấu hình này giữ các quan hệ rõ:

~~~text
Host client (đã được cho phép)
       ↓ map
$backend_host = tên backend được duyệt
       ├─ proxy_pass https://...  → tên cần phân giải DNS và kết nối
       ├─ proxy_ssl_name         → tên TLS SNI/verification
       └─ proxy_set_header Host  → tên HTTP backend nhận
~~~

Nếu mục tiêu là giữ **HTTP Host public** thay vì host nội bộ, đổi **chỉ** dòng Host:

~~~nginx
proxy_set_header Host $host;
~~~

Điều đó **không thay `proxy_ssl_name`**: tên TLS vẫn là danh tính backend được Nginx xác minh.

### Một số cạm bẫy với proxy_pass động

- Khi `proxy_pass` có biến tạo hostname DNS runtime và không trùng một named upstream, Nginx thường cần `resolver`. Thiếu resolver có thể làm runtime trả 502 dù `nginx -t` hợp lệ.
- URI mapping khi `proxy_pass` có biến **khác** cơ chế thay prefix tự động của một `proxy_pass` tĩnh có phần URI. `$request_uri` giữ URI gốc, còn `$uri$is_args$args` phản ánh URI/query hiện tại sau rewrite.
- Không dùng `proxy_pass $arg_url;` hoặc `proxy_pass https://$http_host;` trên public endpoint: có thể tạo SSRF/open proxy.
- Phải bảo vệ mạng egress, DNS và quyền kiểm soát hostname. Một host trong allowlist bị DNS đổi sang IP lạ vẫn có thể nguy hiểm nếu certificate/trust/đường mạng không được kiểm soát.
- Khi chọn tenant/host bằng request, HTTP Host còn ảnh hưởng cache key, redirect, cookie domain và authorization. SNI/Host khác nhau phải được kiểm thử đầy đủ.

## 11. TLS upstream verification: điều kiện để không tin nhầm máy

Một cấu hình TLS upstream có bảo đảm danh tính cần tối thiểu:

~~~nginx
proxy_ssl_server_name on;
proxy_ssl_name api.internal.example;

proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
proxy_ssl_verify_depth 2;
~~~

### 11.1. Trusted certificate file là gì?

`proxy_ssl_trusted_certificate` trỏ đến file chứa certificate CA được Nginx dùng làm nguồn tin cậy khi kiểm tra chain của upstream. File này **không phải private key của backend** và không giống `ssl_certificate` mà Nginx gửi cho browser.

Nếu certificate backend được cấp bởi private CA:

~~~text
Lab/Company Root CA (được Nginx tin)
          ↓
Intermediate CA (khi có)
          ↓
Backend leaf certificate
    SAN: api.internal.example
~~~

Client TLS là Nginx cần có đủ thông tin/tập CA và độ sâu kiểm tra phù hợp. Backend nên gửi leaf + intermediate(s) cần thiết theo chuỗi thông thường. Root CA thường là trust anchor đã có trong file tin cậy, không phải cứ gửi root qua TLS là mọi client sẽ tự tin nó.

### 11.2. proxy_ssl_verify_depth

`proxy_ssl_verify_depth` giới hạn độ sâu chuỗi certificate được xác minh. Khi chain có một hay nhiều intermediate, giá trị mặc định có thể không phù hợp; ví dụ:

~~~nginx
proxy_ssl_verify_depth 2;
~~~

Giá trị cần phù hợp với cấu trúc CA thật, không tăng vô hạn hay coi depth lớn là cách sửa certificate sai hoặc CA không được tin.

### 11.3. TLS đã mã hóa không nhất thiết đã xác thực

So sánh:

~~~nginx
# Mã hóa chặng upstream nhưng không kiểm tra danh tính peer.
proxy_pass https://api.internal.example;
proxy_ssl_verify off;
~~~

với:

~~~nginx
# Mã hóa và yêu cầu xác minh danh tính.
proxy_pass https://api.internal.example;
proxy_ssl_server_name on;
proxy_ssl_name api.internal.example;
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
~~~

Kết nối TLS ở mẫu đầu có thể mã hóa dữ liệu, nhưng nếu không xác minh certificate, Nginx thiếu một bảo đảm quan trọng rằng nó đang nói chuyện với đúng service. Mẫu sau yêu cầu xác minh chain và hostname theo cấu hình.

**Không dùng `proxy_ssl_verify off` như phương án vận hành lâu dài để vượt lỗi SNI/CA/hostname**. Sửa chính xác nguyên nhân, ví dụ certificate thiếu SAN, trust file sai, backend default cert sai hoặc cấu hình upstream pool không nhất quán.

## 12. Lab tự chứa: hai TLS virtual host trên cùng IP, một reverse proxy phía trước

Lab này cho phép **nhìn tận mắt** khác biệt giữa SNI, tên verify và HTTP Host:

- Một Nginx lắng nghe `127.0.0.1:18080` làm **HTTP reverse proxy frontend**.
- Hai HTTPS virtual host backend dùng **cùng địa chỉ/cổng `127.0.0.1:18443`**.
- TLS backend mặc định có certificate cho `default.backend.lab.test`.
- TLS backend API có certificate riêng cho `api.backend.lab.test`.
- Một CA lab tự ký **chỉ được tin trong môi trường thử nghiệm**.
- Route frontend thay đổi `proxy_ssl_server_name`, `proxy_ssl_name` và `proxy_set_header Host` để so sánh.

Mục tiêu không phải làm HTTPS public cho frontend, mà là cô lập **TLS Nginx → upstream**. Nếu frontend cũng dùng HTTPS, ta sẽ có thêm một TLS handshake client → Nginx không cần thiết cho thí nghiệm này.

**Điều kiện:** Nginx, OpenSSL và curl được cài trên máy thử; cổng 18080/18443 chưa bị chiếm; có quyền tạo tệp lab riêng và sửa Nginx trên máy lab. Các lệnh được trình bày để **người học thực hành**, không tạo thêm tệp trong workspace bài học.

### 12.1. Tạo CA riêng chỉ dùng cho lab

Trong một thư mục lab tách biệt:

~~~bash
mkdir -p nginx-sni-lab
cd nginx-sni-lab

# Root CA lab: không đưa vào trust store của hệ thống production.
openssl req -x509 -newkey rsa:3072 -nodes \
  -keyout lab-ca.key -out lab-ca.crt -days 7 -sha256 \
  -subj "/CN=Nginx SNI Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

chmod 600 lab-ca.key
~~~

Lệnh cần OpenSSL có hỗ trợ `-addext`; nếu phiên bản cũ không hỗ trợ, dùng cấu hình OpenSSL tương ứng. Root CA private key `lab-ca.key` chỉ dùng để **ký certificate thử nghiệm**, không sao chép vào thư mục Nginx.

### 12.2. Tạo certificate backend API

~~~bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout api.key -out api.csr \
  -subj "/CN=api.backend.lab.test"

chmod 600 api.key
~~~

Tạo file `api.ext` ở thư mục lab:

~~~ini
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = DNS:api.backend.lab.test
~~~

Ký certificate:

~~~bash
openssl x509 -req -in api.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAcreateserial \
  -out api.crt -days 3 -sha256 -extfile api.ext
~~~

Certificate `api.crt` có SAN dành cho `api.backend.lab.test`. Thông tin Subject CN chỉ minh họa; **SAN là yếu tố quyết định khi xác minh hostname hiện đại**.

### 12.3. Tạo certificate backend mặc định khác tên

~~~bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout default.key -out default.csr \
  -subj "/CN=default.backend.lab.test"

chmod 600 default.key
~~~

Tạo file `default.ext`:

~~~ini
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = DNS:default.backend.lab.test
~~~

Ký với cùng CA:

~~~bash
openssl x509 -req -in default.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAserial lab-ca.srl \
  -out default.crt -days 3 -sha256 -extfile default.ext
~~~

Việc có **hai certificate với SAN khác nhau** là cần thiết để lab phân biệt backend chọn certificate do SNI.

### 12.4. Kiểm tra hai leaf certificate và cặp khóa

~~~bash
openssl x509 -in api.crt -noout -subject -issuer -dates \
  -ext subjectAltName

openssl x509 -in default.crt -noout -subject -issuer -dates \
  -ext subjectAltName
~~~

Kiểm tra chain và hostname:

~~~bash
openssl verify -CAfile lab-ca.crt -purpose sslserver \
  -verify_hostname api.backend.lab.test api.crt

openssl verify -CAfile lab-ca.crt -purpose sslserver \
  -verify_hostname default.backend.lab.test default.crt
~~~

Hai phép verify riêng phải thành công nếu quy trình tạo certificate đúng. Thử sai tên để thấy lỗi:

~~~bash
openssl verify -CAfile lab-ca.crt -purpose sslserver \
  -verify_hostname wrong.backend.lab.test api.crt
~~~

Kỳ vọng **hostname mismatch**, mặc dù certificate `api.crt` được CA lab ký hợp lệ.

Kiểm tra key match bằng cách so băm public key suy ra từ leaf và private key:

~~~bash
openssl x509 -in api.crt -noout -pubkey \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in api.key -pubout -outform DER \
  | openssl dgst -sha256
~~~

Hai hash tương ứng phải bằng nhau. Không hiển thị hoặc đưa private key vào log.

### 12.5. Cài certificate ở vị trí Nginx có thể đọc

Ví dụ với Nginx master chạy dưới quyền phù hợp trên Linux:

~~~bash
sudo install -d -m 755 /etc/nginx/tls-lab

sudo install -o root -g root -m 644 lab-ca.crt \
  /etc/nginx/tls-lab/ca.crt
sudo install -o root -g root -m 644 api.crt \
  /etc/nginx/tls-lab/api.crt
sudo install -o root -g root -m 644 default.crt \
  /etc/nginx/tls-lab/default.crt

sudo install -o root -g root -m 600 api.key \
  /etc/nginx/tls-lab/api.key
sudo install -o root -g root -m 600 default.key \
  /etc/nginx/tls-lab/default.key
~~~

Không cần copy `lab-ca.key` vào Nginx. Private key của CA phải ở nơi quản trị riêng, và file root CA `ca.crt` là **public certificate** được dùng làm trust anchor cho Nginx frontend.

### 12.6. Nginx backend: hai HTTPS virtual hosts cùng socket

Đặt các khối dưới trong file được `http` include, ví dụ file lab dưới `conf.d` nếu cấu hình chính đã include `conf.d/*.conf`:

~~~nginx
# Backend TLS mặc định khi không có SNI phù hợp.
server {
    listen 127.0.0.1:18443 ssl default_server;
    server_name default.backend.lab.test;

    ssl_certificate     /etc/nginx/tls-lab/default.crt;
    ssl_certificate_key /etc/nginx/tls-lab/default.key;

    location / {
        default_type text/plain;
        return 200 "backend=default sni=$ssl_server_name host=$host uri=$request_uri\n";
    }
}

# Backend TLS cho tên API.
server {
    listen 127.0.0.1:18443 ssl;
    server_name api.backend.lab.test;

    ssl_certificate     /etc/nginx/tls-lab/api.crt;
    ssl_certificate_key /etc/nginx/tls-lab/api.key;

    location / {
        default_type text/plain;
        return 200 "backend=api sni=$ssl_server_name host=$host uri=$request_uri\n";
    }
}
~~~

`$ssl_server_name` trên backend phản ánh hostname được client TLS gửi trong SNI, nếu có. `$host` phản ánh HTTP Host mà backend Nginx xác định. Nhờ body có hai trường, người học có thể quan sát **SNI và Host khác nhau**.

**Lưu ý:** việc chọn certificate diễn ra trong TLS handshake theo SNI/default, còn việc chọn HTTP virtual server có thể chịu ảnh hưởng của HTTP Host/request. Vì vậy, khi cố ý gửi Host không khớp SNI, phải quan sát cả certificate được `openssl s_client` trình bày lẫn nội dung/route mà backend trả; đừng mặc định một cái quyết định hoàn toàn cái kia.

### 12.7. Nginx frontend: bốn route thử nghiệm TLS upstream

Định nghĩa nhóm upstream và server frontend trong cùng context `http`:

~~~nginx
log_format sni_upstream_lab
    'host=$host path="$request_uri" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time"';

upstream sni_lab_pool {
    server 127.0.0.1:18443;
}

server {
    listen 127.0.0.1:18080;
    server_name front.lab.test;

    access_log /var/log/nginx/sni-lab-access.log sni_upstream_lab;
    error_log  /var/log/nginx/sni-lab-error.log warn;

    # A: SNI đúng, verify đúng, HTTP Host nội bộ đúng.
    location /good/ {
        proxy_pass https://sni_lab_pool;

        proxy_ssl_server_name on;
        proxy_ssl_name api.backend.lab.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls-lab/ca.crt;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host api.backend.lab.test;
    }

    # B: TLS vẫn dùng tên API, nhưng HTTP Host public.
    location /public-host/ {
        proxy_pass https://sni_lab_pool;

        proxy_ssl_server_name on;
        proxy_ssl_name api.backend.lab.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls-lab/ca.crt;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host $host;
    }

    # C: Không gửi SNI, nhưng vẫn verify theo tên API.
    location /no-sni/ {
        proxy_pass https://sni_lab_pool;

        proxy_ssl_server_name off;
        proxy_ssl_name api.backend.lab.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls-lab/ca.crt;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host api.backend.lab.test;
    }

    # D: Gửi tên TLS sai, không đổi HTTP Host.
    location /wrong-name/ {
        proxy_pass https://sni_lab_pool;

        proxy_ssl_server_name on;
        proxy_ssl_name wrong.backend.lab.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls-lab/ca.crt;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host api.backend.lab.test;
    }

    location = /health-front {
        default_type text/plain;
        return 200 "nginx-frontend-ok\n";
    }
}
~~~

Cấu hình cố ý sử dụng **`proxy_pass https://sni_lab_pool;`** để làm rõ: `sni_lab_pool` là tên **nhóm upstream**, còn `api.backend.lab.test` là tên **TLS cần xác minh**.

Mỗi location dùng `proxy_pass` không có phần URI để backend nhận nguyên đường dẫn request trong tình huống không rewrite. Điều đó tránh đưa biến số thay prefix URI vào phép thử SNI/Host.

### 12.8. Kiểm tra và nạp cấu hình

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

**Chỉ reload khi `nginx -t` thành công.** Với Nginx container hoặc môi trường không dùng systemd, phải dùng cơ chế quản lý Nginx tương ứng.

Các listener dự kiến: `127.0.0.1:18080` và `127.0.0.1:18443`. Nếu cổng đã bị chiếm, điều chỉnh cổng và **đồng bộ tất cả các điểm tham chiếu trong lab**. Không đặt frontend/backend demo trên cổng public chưa được bảo vệ.

### 12.9. Đối chứng: kết nối trực tiếp HTTPS backend với đúng SNI

Trong thư mục có file `lab-ca.crt`:

~~~bash
curl -i --cacert lab-ca.crt \
  --resolve api.backend.lab.test:18443:127.0.0.1 \
  https://api.backend.lab.test:18443/test
~~~

Kỳ vọng certificate được xác minh, Nginx backend trả HTTP 200, body tương tự:

~~~text
backend=api sni=api.backend.lab.test host=api.backend.lab.test uri=/test
~~~

Thử SNI/certificate mặc định:

~~~bash
curl -i --cacert lab-ca.crt \
  --resolve default.backend.lab.test:18443:127.0.0.1 \
  https://default.backend.lab.test:18443/test
~~~

Kỳ vọng certificate mặc định hợp lệ cho `default.backend.lab.test` và response đến từ backend vhost default.

### 12.10. Kiểm tra certificate được chọn theo SNI bằng OpenSSL

~~~bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername api.backend.lab.test \
  -CAfile lab-ca.crt \
  -verify_hostname api.backend.lab.test \
  -verify_return_error \
  </dev/null
~~~

Để xem leaf certificate được trình bày:

~~~bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername api.backend.lab.test \
  -showcerts </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -ext subjectAltName
~~~

Thử không gửi SNI, chỉ trong lab:

~~~bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -noservername \
  -CAfile lab-ca.crt \
  -verify_hostname api.backend.lab.test \
  -verify_return_error \
  </dev/null
~~~

Vì backend default dùng certificate **chỉ hợp lệ cho `default.backend.lab.test`**, phép xác minh theo `api.backend.lab.test` khi không có SNI dự kiến thất bại vì hostname mismatch.

`-noservername` cần bản OpenSSL có hỗ trợ; nếu không, hãy dùng một client thực sự không gửi SNI và kiểm tra `ClientHello`/certificate. Đừng kết luận chỉ từ việc bỏ `-servername` trên mọi công cụ/phiên bản nếu tool tự thêm tên từ tham số khác.

### 12.11. Route A: SNI, tên verify và HTTP Host đều đúng

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/good/orders/42
~~~

Kết quả dự kiến là HTTP 200 với body có:

~~~text
sni=api.backend.lab.test host=api.backend.lab.test
~~~

Backend báo URI `/good/orders/42`, do cấu hình không thay prefix. `$upstream_addr` ở frontend log là `127.0.0.1:18443`.

**Ý nghĩa:** proxy tạo TLS SNI đúng để backend chọn certificate API, xác minh tên qua CA lab và chuyển HTTP Host nội bộ cho ứng dụng.

### 12.12. Route B: SNI đúng nhưng HTTP Host public

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/public-host/orders/42
~~~

TLS upstream vẫn dùng SNI và verify name `api.backend.lab.test`, nhưng **HTTP Host được Nginx gửi là `front.lab.test`**. Response có thể khác route A vì backend virtual host có thể chọn server theo Host. Nếu gặp vhost default hoặc 404, đó là minh họa **TLS certificate đã đúng nhưng HTTP routing chưa đúng**.

Quan sát body để xác nhận hai giá trị `sni=...` và `host=...` có thể khác nhau. Không sửa certificate chỉ vì route HTTP xử lý khác mong muốn.

### 12.13. Route C: tắt SNI nhưng vẫn kiểm tra hostname API

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/no-sni/orders/42
~~~

Trong thiết kế lab có hai certificate, backend sẽ chọn certificate default khi không có SNI. Nginx vẫn mong certificate hợp lệ cho `api.backend.lab.test`, vì vậy request thường trả **502 Bad Gateway** do **hostname verification failure** ở chặng Nginx → upstream.

Điều này chứng minh: **`proxy_ssl_name` có thể xác định tên verify ngay cả khi `proxy_ssl_server_name off`**; thiếu SNI làm backend chọn certificate khác.

### 12.14. Route D: tên TLS sai dù Host gửi backend đúng

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/wrong-name/orders/42
~~~

Nginx dùng `wrong.backend.lab.test` làm tên verify/SNI. Cả hai certificate backend đều **không** có SAN đó. Vì vậy khi verify bật, request dự kiến trả **502** do certificate không khớp danh tính TLS mong muốn.

**Không thể sửa tình huống này bằng `proxy_set_header Host api.backend.lab.test;`**. HTTP Host được gửi **sau** TLS handshake, trong khi certificate verification đã thất bại.

### 12.15. Đối chiếu log và cleanup

~~~bash
sudo tail -n 70 /var/log/nginx/sni-lab-access.log
sudo tail -n 70 /var/log/nginx/sni-lab-error.log
~~~

Các dạng lỗi TLS upstream có thể xuất hiện:

~~~text
upstream SSL certificate does not match "api.backend.lab.test"
SSL_do_handshake() failed ...
upstream SSL certificate verify error ...
~~~

Đây chỉ là **các dạng thông báo minh họa**, không bảo đảm nguyên văn trên mọi phiên bản OpenSSL/Nginx. Phân biệt lỗi certificate mismatch, CA verify và TLS handshake protocol bằng dòng log đầy đủ.

Sau lab, dỡ cấu hình thử nghiệm và certificate/key theo quy trình hệ thống, kiểm tra `nginx -t` trước khi reload. **Không cài CA lab làm root trust cho production**; không giữ các cổng lab mở ra Internet.

## 13. Đọc log: TLS lỗi chưa có HTTP status hợp lệ từ backend

Khi Nginx không xác minh được certificate upstream, backend có thể **chưa nhận HTTP request**. Client có thể nhận 502 từ Nginx, còn backend access log không có request tương ứng.

Một định dạng log hữu ích ở `http`:

~~~nginx
log_format tls_upstream_debug
    'host="$host" request="$request" '
    'client_status=$status upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'upstream_time="$upstream_response_time"';

server {
    listen 127.0.0.1:8080;
    server_name debug.lab.test;

    access_log /var/log/nginx/tls-upstream-debug.log tls_upstream_debug;
    error_log /var/log/nginx/tls-upstream-error.log info;

    location / {
        proxy_pass https://api_tls_pool;
    }
}
~~~

Đoạn logging trên là **mẫu minh họa**, cần khai báo `upstream api_tls_pool` và cấu hình TLS verify/name đầy đủ ở nơi sử dụng thực. Không nên lấy nguyên mẫu chưa có trust/verify làm cấu hình HTTPS production.

| Trường | Cung cấp thông tin | Hạn chế |
| --- | --- | --- |
| `$status` | Status Nginx ghi ở phía client. | 502 có thể do Nginx tạo, không nhất thiết backend trả 502. |
| `$upstream_addr` | IP:port upstream đã liên hệ. | Không biểu thị trực tiếp TLS SNI. |
| `$upstream_status` | Trạng thái các lần upstream, nếu có. | Với TLS handshake/verify failure, không nên suy từ giá trị đơn lẻ rằng backend trả HTTP status line. |
| `$upstream_connect_time` | Thời gian thiết lập kết nối upstream. | Một kết nối TCP thành công không chứng minh TLS verification thành công. |
| `$upstream_header_time` | Thời gian nhận headers nếu có. | Có thể không có headers khi TLS thất bại. |
| `$upstream_response_time` | Thời gian xử lý upstream request theo module. | Có thể bao gồm nhiều giai đoạn/retry; không phải chỉ thời gian API xử lý. |
| Error log | Lỗi cụ thể về handshake, verify, certificate name, CA và socket. | Cần đối chiếu với đúng request/instance/timestamp. |

Nếu request retry tới nhiều upstream, `$upstream_addr` và `$upstream_status` có thể có nhiều phần tử. Một TLS failure có thể xảy ra ở một node, sau đó node khác trả thành công; phải đối chiếu đầy đủ chuỗi thử.

### Nginx variable nào đo được SNI gửi tới upstream?

Các biến như `$ssl_server_name` trong HTTP server Nginx thường biểu thị **SNI mà Nginx nhận từ client ở chặng client → Nginx**, không phải tên mà Nginx gửi tới backend. Đừng log `$ssl_server_name` trên frontend rồi kết luận đó là upstream SNI.

Muốn kiểm chứng upstream SNI, hãy xem:

1. Giá trị `proxy_ssl_name`/`proxy_ssl_server_name` trong cấu hình hiệu lực;
2. Log hoặc echo `$ssl_server_name` **ở backend TLS server**;
3. Certificate/backend vhost được chọn khi thử độc lập bằng `openssl s_client`;
4. Kết quả verify và error log Nginx frontend.

Điều này đặc biệt quan trọng khi frontend nhận HTTPS từ `shop.example.com` nhưng gửi upstream SNI `api.internal.example` — hai giá trị **được phép khác nhau**.

## 14. HTTP Host, redirect, cookie và các ràng buộc ứng dụng

Kể cả khi TLS upstream được xác minh thành công, thay HTTP Host có thể ảnh hưởng nhiều thứ.

### 14.1. Redirect và URL tuyệt đối

Nếu backend nhận:

~~~http
Host: api.internal.example
~~~

nó có thể trả:

~~~http
HTTP/1.1 302 Found
Location: https://api.internal.example/login
~~~

Client public đang dùng `https://shop.example.com` có thể không truy cập được địa chỉ nội bộ. Giải pháp nên ưu tiên backend biết **public base URL** theo một cấu hình tin cậy, hoặc Nginx có quy tắc rewrite `Location` rõ ràng qua `proxy_redirect` phù hợp.

Không thay đổi `proxy_ssl_name` thành `shop.example.com` chỉ để backend tạo redirect public nếu certificate upstream không bao phủ tên ấy. **Tên TLS là định danh để bảo vệ kết nối, không phải công cụ dựng URL public.**

### 14.2. Cookie, CORS và tenant routing

HTTP Host có thể ảnh hưởng `Set-Cookie: Domain=...`, CORS allowed origin, session routing hoặc logic multi-tenant. Khi cấu hình `proxy_set_header Host $host`, phải có chính sách chấp nhận Host client hợp lệ để ngăn host header injection hoặc route nhầm tenant.

Một mô hình phù hợp là tách:

~~~text
TLS upstream identity: api.internal.example
HTTP public hostname: shop.example.com
Authorized tenant identity: từ session/token đã xác minh
~~~

Không dùng Host đơn thuần như bằng chứng tenant hoặc quyền truy cập dữ liệu.

### 14.3. X-Forwarded-Proto và scheme

Nếu client dùng HTTPS tới Nginx nhưng Nginx proxy HTTPS tiếp tới backend, `$scheme` trong HTTP frontend thường là `https`. Nếu client dùng HTTP tới Nginx rồi proxy HTTPS tới backend, `$scheme` của request client vẫn là `http`. Điều đó có thể quan trọng nếu backend tạo redirect public.

Nếu Nginx đứng sau một LB/CDN kết thúc TLS, `$scheme` của Nginx có thể là `http` mặc dù client public đã dùng HTTPS. Khi đó cần policy nhận diện scheme từ proxy **được tin cậy**; không tự tin header `X-Forwarded-Proto` do client tùy ý gửi.

## 15. Ảnh hưởng tới WebSocket, SSE, gRPC và cache

### 15.1. WebSocket qua HTTPS upstream

Nếu backend dùng WebSocket với TLS, Nginx vẫn cần chọn đúng TLS SNI và HTTP Host trước khi upgrade request:

~~~nginx
location /ws/ {
    proxy_pass https://api.internal.example;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

    proxy_http_version 1.1;
    proxy_set_header Host api.internal.example;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_read_timeout 1h;
}
~~~

Đây là **mẫu minh họa đơn giản dành cho route chỉ xử lý WebSocket**, không phải cấu hình đầy đủ cho cả HTTP và WebSocket trên một location; nếu cần hỗ trợ đồng thời, nên dùng `map $http_upgrade $connection_upgrade` ở context `http` để thiết kế header Connection. TLS verification thất bại trước HTTP handshake sẽ khiến WebSocket không được thiết lập dù `Upgrade` được cấu hình đúng.

### 15.2. SSE không yêu cầu HTTP Upgrade

SSE là response `text/event-stream` thông thường. Các vấn đề SSE như `proxy_buffering`, heartbeat và `proxy_read_timeout` là **lớp khác** với SNI/Host, nhưng TLS upstream không xác minh được sẽ khiến SSE **không bắt đầu được**. Đừng thêm `Upgrade: websocket` chỉ để khắc phục lỗi TLS SSE.

### 15.3. gRPC dùng grpc_pass, không phải proxy_pass

gRPC qua HTTP/2/TLS có directive và cơ chế riêng như `grpc_pass`, `grpc_ssl_server_name` và `grpc_ssl_name` (tùy module/phiên bản). **Không sao chép nguyên `proxy_ssl_*` sang một location `grpc_pass` rồi giả định chúng áp dụng giống HTTP proxy.** Ý tưởng tách SNI, TLS verification và HTTP/2 `:authority` vẫn có ích, nhưng cú pháp chính xác phải theo gRPC module đang chạy.

### 15.4. Cache key và Host

Một cache key chỉ dựa trên URI có thể trộn response của nhiều hostname/tenant. Việc thay `proxy_set_header Host` có thể làm backend trả dữ liệu khác nhau; kiểm tra `proxy_cache_key`, cache policy, Authorization/cookie và `$upstream_cache_status`. Việc chọn SNI/Host không tự phân tách cache an toàn cho dữ liệu cá nhân.

## 16. Bảo mật khi chấp nhận SNI/Host và hostname động

**Không cho client tự quyết định hostname/TLS target của upstream** bằng cách ghép trực tiếp:

~~~nginx
# Không an toàn trên reverse proxy public.
proxy_pass https://$arg_target;
proxy_ssl_name $arg_target;
proxy_set_header Host $arg_target;
~~~

Client có thể cố buộc Nginx liên hệ mạng nội bộ hoặc hostname không được cho phép (**SSRF/open proxy**), đồng thời đánh lừa logic Host hoặc cache. Ngay cả khi bật `proxy_ssl_verify on`, một hostname do kẻ tấn công kiểm soát có thể có **certificate hợp lệ cho chính hostname đó**, nên verify **không biến một backend tùy ý thành backend được phép**.

Thiết kế an toàn cần:

1. **Allowlist** hostname/port/scheme; không sử dụng URL client tự tạo như đích mạng tùy ý.
2. **Trust CA giới hạn** theo chính sách; private CA chỉ phát hành cho backend được ủy quyền.
3. **Chặn egress** tới những mạng/port không thuộc upstream hợp lệ khi có khả năng SSRF.
4. **Xác minh SAN/CA** của từng backend được chọn.
5. **Chỉ chấp nhận HTTP Host hợp lệ** và không dùng Host làm yếu tố xác thực người dùng.
6. **Bảo vệ private key** của backend và của Nginx TLS frontend, kiểm soát rotation.
7. **Giám sát DNS changes** và upstream IP thật khi dùng hostname động.
8. **Kiểm tra nhiều node** khi failover, để một backend không bị bỏ xác minh TLS chỉ vì certificate cấu hình khác.

### TLS SNI không mã hóa hostname theo mọi điều kiện

Trong nhiều kết nối TLS thông thường, tên SNI có thể quan sát được từ network metadata của ClientHello. Không coi `proxy_ssl_name` là cách giấu hostname backend khỏi mạng. Các cơ chế như ECH nếu được hỗ trợ có phạm vi và điều kiện riêng; chúng không được tự kích hoạt chỉ vì đã có TLS hoặc Nginx proxy HTTPS.

## 17. Chẩn đoán theo triệu chứng: sửa đúng lớp

| Triệu chứng | Nguyên nhân ưu tiên | Bước xác minh |
| --- | --- | --- |
| 502, log báo `upstream SSL certificate does not match ...` | `proxy_ssl_name` khác SAN của certificate được backend trình bày. | Xem tên verify, SAN, certificate với đúng SNI. |
| 502 khi `proxy_ssl_verify on`, chạy được khi tắt verify | Certificate hostname/CA/chain có vấn đề; tắt verify chỉ che lỗi. | `openssl s_client` với CA đúng, xem error log cụ thể. |
| 502 chỉ khi dùng named upstream `api_pool` | Tên mặc định `$proxy_host` là tên pool, không phải TLS identity của backend. | Đặt `proxy_ssl_name` đúng và kiểm tra mọi peer. |
| 502 chỉ ở một backend sau round robin | Certificate/CA/SNI hoặc port HTTPS của một peer khác các peer còn lại. | Log `$upstream_addr`, test từng peer với SNI/cert. |
| Không SNI nhưng TLS vẫn kết nối | Backend dùng default cert hợp lệ hoặc verify đang tắt. | Đọc certificate mặc định, bật verify và kiểm tra tên. |
| TLS handshake thành công nhưng HTTP 404 | Backend route theo HTTP Host/URI hoặc ứng dụng thiếu endpoint. | Log Host ở backend, echo URI, virtual host. |
| Backend redirect đến hostname nội bộ | HTTP Host/public base URL chưa phù hợp. | Kiểm tra `Location`, Host, proxy_redirect/backend config. |
| Chỉ client public gặp cert mismatch | TLS client → Nginx/CDN có certificate sai, không hẳn upstream. | Kiểm tra SNI/hostname ở từng TLS termination. |
| Nginx log `no resolver defined to resolve ...` | `proxy_pass` có hostname từ biến, thiếu DNS resolver runtime. | Kiểm tra `resolver`, DNS thật và loại upstream. |
| Nginx không kết nối IP upstream | Firewall, port, container namespace, backend refused/timeout. | Kiểm tra network từ Nginx, `$upstream_addr`. |
| Test bằng IP báo mismatch | Client dùng IP nhưng certificate có DNS SAN. | Giữ hostname URL, dùng `curl --resolve` hoặc `openssl -servername`. |
| Log `$ssl_server_name` trên frontend không khớp upstream | Biến đó là SNI **client gửi tới Nginx**, không phải SNI Nginx gửi backend. | Quan sát `$ssl_server_name` trên backend TLS hoặc cấu hình. |
| Thay Host rồi lỗi cache/tenant | Cache key/ứng dụng dùng Host làm phân vùng dữ liệu. | Cache policy, allowed hosts, session, auth. |
| Sau reload lỗi cũ còn | Sai Nginx instance/file include, reload thất bại, node khác chưa đổi. | `nginx -T`, service log, kiểm tra từng IP/peer. |

### Không gộp 502 và 404 thành “lỗi SSL”

Một lỗi xác minh chứng thư upstream thường xảy ra **trước khi có HTTP response** từ backend. Nginx có thể tạo 502. HTTP 404 là response hợp lệ từ ứng dụng/web server phía sau sau khi HTTP đã được xử lý.

Nếu backend trả một 502 **hợp lệ** vì nó lại gọi một dependency khác bị lỗi, Nginx frontend có thể chuyển status đó về client. Chỉ nhìn `$status=502` không cho biết nguồn lỗi, phải kết hợp `$upstream_status` và error log.

## 18. Quy trình triển khai và kiểm chứng TLS upstream

~~~mermaid
flowchart TD
    A["Xác định backend IP, DNS,\nnhóm upstream và certificate SAN"] --> B["Chọn proxy_ssl_name\ncho mọi peer"]
    B --> C["Bật SNI nếu backend cần"]
    C --> D["Bật verify, CA trust\nvà verify depth phù hợp"]
    D --> E["Đặt HTTP Host theo\nhợp đồng ứng dụng"]
    E --> F["nginx -t"]
    F --> G{"Cấu hình hợp lệ?"}
    G -->|"Không"| H["Sửa cú pháp/file/khóa"]
    H --> F
    G -->|"Có"| I["Reload ở môi trường kiểm thử"]
    I --> J["curl qua frontend +\nopenssl s_client tới backend"]
    J --> K{"TLS và HTTP route đều đúng?"}
    K -->|"Không"| L["Phân loại DNS, TCP,\nTLS SNI/verify, HTTP Host/URI"]
    L --> H
    K -->|"Có"| M["Thử từng peer và\nrollout có giám sát"]
~~~

### Checklist khi thay cấu hình

1. Xác định public hostname và certificate **client → Nginx**; đừng trộn với hostname backend.
2. Xác định `proxy_pass` đang dùng IP literal, hostname tĩnh, tên `upstream` hay hostname động từ biến.
3. Xác định SAN của **mọi certificate backend** có thể được chọn.
4. Chọn `proxy_ssl_name` theo danh tính TLS thực; không dùng tên pool logic nếu certificate không bao phủ nó.
5. Bật `proxy_ssl_server_name on` khi cần SNI; xác nhận backend chọn đúng certificate.
6. Bật `proxy_ssl_verify on`, cung cấp CA tin cậy đúng và `proxy_ssl_verify_depth` phù hợp chain.
7. Chọn `proxy_set_header Host` theo hợp đồng backend; kiểm tra redirect, cookie và tenant routing.
8. Nếu đích là hostname động, cấu hình `resolver` đúng mạng Nginx và xác minh DNS.
9. Chạy `nginx -t` trước reload; kiểm tra error log và HTTP request thực sau reload.
10. Thử từng backend peer qua TLS và Host/URI; kiểm tra failover, retry và các stream dài.
11. Ghi `$upstream_addr`/`$upstream_status` và thông tin TLS error, không log secret/token.
12. Có rollback đồng bộ certificate/trust/config nếu thay đổi làm lỗi upstream, không tắt verify để giải quyết tạm thời ngoài quy trình an toàn được kiểm soát.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** `proxy_ssl_server_name on;` làm Nginx gửi gì trong TLS handshake tới upstream?

**Câu 2.** `proxy_ssl_name api.internal.example;` có làm Nginx gửi HTTP `Host: api.internal.example` không?

**Câu 3.** Backend certificate chỉ có `DNS:api.internal.example`, còn `proxy_pass https://api_pool;`. Vì sao tên mặc định của `proxy_ssl_name` có thể không phù hợp?

**Câu 4.** `proxy_ssl_server_name on;` có đủ bảo đảm Nginx xác minh danh tính backend không? Thiếu directive nào?

**Câu 5.** Bạn bật `proxy_ssl_verify on;` nhưng không có `proxy_ssl_trusted_certificate` phù hợp. Điều gì có thể xảy ra?

**Câu 6.** Nginx kết nối đến IP `10.0.2.21`, nhưng cần xác minh certificate cho `api.internal.example`. Nên đặt `proxy_ssl_name` là gì?

**Câu 7.** TLS upstream thành công với `proxy_ssl_name api.internal.example`; backend trả 404 khi Host public `shop.example.com`. Có nên sửa `proxy_ssl_name` theo Host public không?

**Câu 8.** Backend có hai TLS virtual hosts trên cùng socket. Không gửi SNI có thể khiến backend trình bày certificate nào?

**Câu 9.** Vì sao `proxy_set_header Host $host;` và `proxy_ssl_name api.internal.example;` có thể cùng tồn tại hợp lý?

**Câu 10.** Nếu một upstream group có hai peer, mỗi peer chỉ có certificate cho hostname riêng, đặt một `proxy_ssl_name` cố định có thể gây lỗi gì?

**Câu 11.** `$ssl_server_name` ở frontend Nginx có cho biết SNI gửi tới upstream không?

**Câu 12.** Vì sao tắt `proxy_ssl_verify` khiến HTTPS upstream có thể kết nối nhưng không đủ bằng chứng về danh tính backend?

**Câu 13.** Một request frontend trả 502 với error log về `no resolver defined`. Có nên sửa ngay HTTP Host hay CA trust không?

**Câu 14.** Có thể dùng `curl --resolve` để kết nối một IP tùy chọn mà vẫn xác minh certificate theo hostname trong URL không?

**Câu 15.** Vì sao dùng `proxy_pass https://$arg_target; proxy_ssl_name $arg_target;` trên public proxy có rủi ro dù đã bật certificate verify?

**Câu 16.** Khi gRPC chạy qua `grpc_pass`, có được mặc định dùng các directive `proxy_ssl_*` của HTTP proxy không?

**Câu 17.** Trong lab, route `/no-sni/` mong tên TLS API nhưng không gửi SNI. Vì sao nó có thể trả 502?

**Câu 18.** Khi đổi HTTP Host của upstream, những thành phần ứng dụng nào ngoài routing cần kiểm tra?

### Đáp án tham khảo

1. Nginx gửi extension **TLS Server Name Indication** trong ClientHello với tên tương ứng cấu hình.
2. **Không.** `proxy_ssl_name` điều khiển tên TLS, còn HTTP Host được gán qua `proxy_set_header Host` hoặc mặc định.
3. `api_pool` là tên nhóm upstream, không nhất thiết là DNS SAN của leaf. Nên khai báo tên TLS certificate thực.
4. **Không.** Cần `proxy_ssl_verify on` và trust CA phù hợp, kiểm tra hostname/chain.
5. Xác minh chain có thể thất bại hoặc cấu hình verify không hợp lệ; cần file CA đáng tin cậy và certificate chain thích hợp.
6. `proxy_ssl_name api.internal.example;`, kèm SNI/verify/trust theo hợp đồng.
7. **Không tự động.** TLS identity và HTTP Host khác nhau; cần sửa routing/allowed hosts hoặc Host header theo hợp đồng ứng dụng.
8. Certificate mặc định của listener hoặc certificate do backend policy chọn khi không có SNI.
9. TLS bảo vệ danh tính backend nội bộ, còn HTTP Host public giúp ứng dụng biết hostname mà client sử dụng.
10. Peer không bao phủ hostname chung sẽ không vượt qua certificate hostname verification; thiết kế chung SAN hoặc route xác minh riêng.
11. **Không.** Biến này thường cho biết SNI client đã gửi tới Nginx frontend; kiểm tra upstream SNI trên backend hoặc cấu hình.
12. Vì TLS có thể mã hóa nhưng không kiểm tra certificate peer có được CA đáng tin cậy ký và khớp hostname mong muốn.
13. Không. Đây là lỗi phân giải hostname động ở phía Nginx; kiểm tra `resolver`, DNS và target trước.
14. Có. `--resolve` thay IP kết nối tại curl, vẫn giữ hostname URL cho SNI và verification.
15. Client được chọn hostname/đích mạng có thể tạo SSRF/open proxy; một hostname do attacker sở hữu vẫn có certificate hợp lệ cho nó.
16. **Không.** Phải xem directive phù hợp của gRPC module, ví dụ `grpc_ssl_name`/`grpc_ssl_server_name` theo phiên bản.
17. Backend chọn default certificate không có SAN của tên API; Nginx đang verify theo tên API nên thất bại.
18. Redirect `Location`, cookie Domain/Path, CORS, tenant selection, cache key, CSRF/allowed hosts, session và audit logs.

**Kết luận:** đối với HTTPS upstream, hãy tách rõ **`proxy_ssl_server_name` quyết định việc gửi SNI**, **`proxy_ssl_name` quyết định tên để xác minh và dùng trong SNI**, còn **`proxy_set_header Host` quyết định hostname HTTP mà backend nhận**. Để có kết nối an toàn, phải bổ sung **`proxy_ssl_verify on`**, CA trust và chain/SAN hợp lệ. Khi sự cố xảy ra, kiểm tra theo thứ tự **DNS/địa chỉ → TLS SNI → certificate/trust → HTTP Host → URI/ứng dụng**; không dùng một header HTTP để sửa lỗi xác minh TLS, và không tắt xác minh để che đi cấu hình sai.
