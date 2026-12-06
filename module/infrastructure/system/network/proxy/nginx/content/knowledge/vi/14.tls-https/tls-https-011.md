# Mã hóa kết nối từ Nginx đến upstream bằng HTTPS

## 1. Vì sao HTTPS phía client chưa đủ bảo vệ đường tới backend?

Khi Nginx làm reverse proxy, request có thể đi qua nhiều chặng độc lập:

```text
Trình duyệt
    │ HTTPS (TLS chặng 1)
    ▼
Nginx reverse proxy / TLS termination
    │ HTTP hoặc HTTPS? (chặng 2)
    ▼
Backend API
    │
    ▼
Cơ sở dữ liệu / dịch vụ nội bộ
```

Nhiều hệ thống cấu hình HTTPS từ trình duyệt tới Nginx nhưng lại sử dụng `proxy_pass http://backend;`. Cách đó **giải mã TLS tại Nginx**, rồi gửi HTTP thường đến ứng dụng. Nếu mạng nội bộ không được bảo vệ như mong đợi, request hoặc response có thể bị quan sát, sửa đổi hoặc gửi đến nhầm dịch vụ trên chặng Nginx–backend.

Muốn mã hóa chặng này, Nginx HTTP proxy module hỗ trợ **`proxy_pass https://...;`**. Tuy nhiên, có hai yêu cầu phải phân biệt:

1. **Mã hóa:** kết nối từ Nginx tới upstream được thực hiện bằng TLS.
2. **Xác thực máy chủ:** Nginx kiểm tra chứng chỉ backend, chuỗi CA đáng tin và **tên định danh** của server đích để tránh kết nối đến một máy chủ giả mạo.

Chỉ chuyển từ `http://` sang `https://` mà bỏ qua bước xác thực chứng chỉ là cấu hình chưa đáp ứng mục tiêu bảo vệ đầy đủ, nhất là trong mạng có nhiều tenant, môi trường cloud hoặc nơi có nguy cơ giả mạo DNS/đường truyền.

Bài thuộc chương **TLS và HTTPS**, module `NETWORK_PROXY_NGINX`: thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; liên hệ với cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập**

Sau bài này, người học có thể:

1. Chỉ ra chính xác chặng nào được bảo vệ bằng TLS trong mô hình TLS termination và TLS re-encryption.
2. Cấu hình `proxy_pass https://...` cho một backend hoặc nhóm `upstream`.
3. Bật xác minh chứng chỉ upstream bằng `proxy_ssl_verify`, `proxy_ssl_trusted_certificate`, `proxy_ssl_name` và `proxy_ssl_server_name`.
4. Phân biệt HTTP `Host`, tên SNI và tên dùng để kiểm tra certificate; xử lý được trường hợp proxy qua IP hoặc qua tên nhóm upstream.
5. Hiểu cách sử dụng CA nội bộ, chuỗi chứng chỉ, mTLS và các ràng buộc TLS theo từng hop.
6. Thực hành dựng HTTPS backend trong Nginx, dùng OpenSSL và `curl` để kiểm chứng.
7. Đọc error log, xác định lỗi chứng chỉ, SNI, sai giao thức, handshake và timeout.
8. Thiết kế kiểm soát bảo mật phù hợp với nhiều backend, khả năng mở rộng và việc xoay vòng chứng chỉ.

## 2. Ba mô hình kết nối: TLS termination, re-encryption và passthrough

### 2.1. TLS kết thúc ở Nginx, upstream dùng HTTP

```text
Client === HTTPS/TLS ===> Nginx --- HTTP ---> Backend
          mã hóa              không TLS ở chặng sau
```

Ví dụ:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public.key;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host $host;
    }
}
```

Nginx nhận, xác minh/giải mã lưu lượng TLS phía client và chuyển request HTTP tới backend. Không thể kết luận chặng nội bộ được mã hóa chỉ vì URL công khai bắt đầu bằng `https://`.

Trong một hệ thống đơn máy, proxy và backend cùng dùng loopback hoặc Unix-domain socket, HTTP nội bộ có thể là lựa chọn vận hành có chủ đích. Trong kiến trúc có mạng giữa các máy/pod, cần đánh giá ranh giới tin cậy và yêu cầu mã hóa dữ liệu khi truyền.

### 2.2. TLS re-encryption: mã hóa lại tới backend

```text
Client === HTTPS/TLS ===> Nginx === HTTPS/TLS ===> Backend
       Phiên TLS A              Phiên TLS B
```

Ví dụ:

```nginx
location /api/ {
    proxy_pass https://api-backend.example.internal;
    proxy_ssl_server_name on;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/upstream-ca.pem;
    proxy_ssl_verify_depth 2;
}
```

Đây là **hai phiên TLS độc lập**. Nginx có thể đọc request và thực hiện routing, sửa header, cache hoặc kiểm soát truy cập giữa chúng. Vì vậy, TLS re-encryption **không phải end-to-end TLS xuyên suốt từ trình duyệt tới tiến trình backend theo nghĩa backend giữ nguyên phiên TLS của client**; Nginx là endpoint ở cả hai phiên TLS.

Mục tiêu chính là bảo vệ từng hop, kể cả mạng Nginx–backend, và xác thực đúng server nhận request.

### 2.3. TLS passthrough là mô hình khác

Nếu sử dụng Nginx `stream` module để chuyển tiếp TCP/TLS mà **không giải mã** ở Nginx, đó là mô hình **TLS passthrough**, khác với `proxy_pass https://...` của HTTP proxy module.

```text
Client ===== TLS session không kết thúc ở proxy =====> Backend
                  Nginx stream/TCP forward
```

Với passthrough, Nginx không mặc nhiên thấy HTTP header, cookie hay URI để làm `location` HTTP, cache hoặc sửa `X-Forwarded-*` theo cách HTTP reverse proxy thông thường. Không hoán đổi ví dụ `stream proxy_pass` với `http proxy_pass` khi cấu hình.

### Bảng chọn mô hình

| Mô hình | Client → Nginx | Nginx → backend | Nginx đọc HTTP? |
|---|---|---|---|
| Termination + HTTP | HTTPS | HTTP | Có |
| Termination + HTTPS | HTTPS | HTTPS | Có |
| Client HTTP + upstream HTTPS | HTTP | HTTPS | Có |
| TLS passthrough | TLS đi qua proxy | TLS đến backend | Không theo HTTP proxy thông thường |

Tình huống thứ ba thường dùng trong **lab** để quan sát riêng tính năng HTTPS upstream. Đầu vào HTTP của lab không được xem là ví dụ bảo vệ đầy đủ client–proxy trong production.

## 3. Điều kiện tối thiểu: backend phải thật sự nói HTTPS

Đổi một dòng từ:

```nginx
proxy_pass http://127.0.0.1:9000;
```

sang:

```nginx
proxy_pass https://127.0.0.1:9000;
```

**không** tự biến một backend HTTP thành HTTPS. Backend ở cổng đích phải hỗ trợ handshake TLS; cần certificate và private key ở phía server hoặc một sidecar/proxy TLS kết thúc trước backend ứng dụng.

Nếu cổng 9000 chỉ phục vụ HTTP, Nginx sẽ thử TLS handshake tới cổng đó và gặp lỗi; phản hồi phía client thường là **502 Bad Gateway** khi không có backend dự phòng thành công.

### Khác biệt scheme và cổng

- `http://`: HTTP rõ văn bản giữa Nginx và upstream.
- `https://`: HTTP qua kết nối TLS giữa Nginx và upstream.
- Cổng 443 là quy ước thường dùng cho HTTPS, **không bắt buộc**; ví dụ `https://127.0.0.1:9443` cũng hợp lệ nếu backend lắng nghe HTTPS tại 9443.
- Việc `proxy_pass` có hoặc không có phần URI ở cuối (`https://backend` so với `https://backend/`) vẫn ảnh hưởng **ánh xạ đường dẫn** theo quy tắc proxy module, độc lập với việc mã hóa.

```nginx
# Trong prefix location, giữ nguyên URI /api/orders khi không rewrite.
location /api/ {
    proxy_pass https://backend.example.internal;
}

# Trong prefix location, thay /api/ bằng /.
location /api/ {
    proxy_pass https://backend.example.internal/;
}
```

Cả hai đều dùng HTTPS upstream, nhưng backend có thể nhận path khác nhau. TLS đúng không sửa được lỗi route 404 do `proxy_pass` thay prefix không như dự định.

## 4. Mã hóa TLS và xác minh danh tính là hai việc khác nhau

Một TLS client cần kiểm tra certificate server do upstream đưa ra:

1. Chứng chỉ còn hiệu lực theo thời gian và không bị đánh dấu không hợp lệ theo chính sách.
2. Chuỗi chứng chỉ dẫn tới **CA tin cậy** trong trust store được Nginx cấu hình để xác minh upstream.
3. Chữ ký, mục đích sử dụng, độ sâu chuỗi và các điều kiện xác minh khác phù hợp.
4. Danh tính được yêu cầu trong **tên DNS/IP định danh upstream** phù hợp với chứng chỉ, thông thường dựa trên **Subject Alternative Name (SAN)**.

Ví dụ: backend phục vụ TLS cho `api-backend.example.internal` thì certificate phù hợp cần có SAN như `DNS:api-backend.example.internal`. Một certificate chỉ chứa `DNS:other.internal` không trở nên hợp lệ chỉ vì server ở cùng mạng nội bộ.

### Mặc định đáng chú ý của Nginx

Theo tài liệu của `ngx_http_proxy_module`:

| Directive | Mặc định được tài liệu nêu | Ý nghĩa |
|---|---|---|
| `proxy_ssl_verify` | `off` | Mặc định **không xác minh** certificate upstream |
| `proxy_ssl_server_name` | `off` | Mặc định **không gửi SNI** tới upstream |
| `proxy_ssl_name` | `$proxy_host` | Tên dùng cho kiểm tra certificate và SNI khi được bật |
| `proxy_ssl_verify_depth` | `1` | Giới hạn độ sâu chuỗi certificate |
| `proxy_ssl_session_reuse` | `on` | Cho phép tái sử dụng TLS session theo cơ chế module |
| `proxy_ssl_protocols` | `TLSv1.2 TLSv1.3` trong tài liệu hiện hành | Các phiên bản TLS được phép khi proxy HTTPS |

**Kết luận:** `proxy_pass https://...;` **chưa đủ** để bảo đảm backend được xác thực. Hãy chủ động bật `proxy_ssl_verify on;` và cấu hình nguồn CA cùng tên server.

Đặt `proxy_ssl_verify off;` để “cho hết lỗi chứng chỉ” có thể che lỗi cấu hình nhưng không đáp ứng mô hình bảo mật chống giả mạo upstream. Không nên dùng nó như giải pháp lâu dài ở production.

### Trusted CA không phải private key

`proxy_ssl_trusted_certificate /path/ca.pem;` trỏ tới file chứa **chứng chỉ CA tin cậy**, thường ở dạng PEM, dùng để xác minh certificate phía **server upstream**.

Nó không phải:

- Certificate public dùng ở cổng `listen 443 ssl` của Nginx.
- Private key của Nginx hoặc backend.
- Tên hoặc IP của một upstream.
- Lệnh tự động tin mọi certificate self-signed mà Nginx nhìn thấy.

Khi backend dùng CA nội bộ, hãy quản lý root/intermediate CA phù hợp rồi cấp certificate có SAN đúng. Nếu backend dùng CA công khai, vẫn cần cấu hình trust store được sử dụng để xác minh ở Nginx một cách rõ ràng.

## 5. Các directive proxy_ssl_* quan trọng

| Directive | Phạm vi sử dụng / ý nghĩa |
|---|---|
| `proxy_pass https://...;` | Thiết lập scheme HTTPS cho request đến HTTP upstream |
| `proxy_ssl_verify on;` | Bật kiểm tra certificate mà upstream trình ra |
| `proxy_ssl_trusted_certificate file;` | Chỉ định CA certificate PEM tin cậy |
| `proxy_ssl_verify_depth N;` | Giới hạn độ sâu chuỗi chứng chỉ được chấp nhận |
| `proxy_ssl_server_name on;` | Bật gửi tên qua TLS SNI extension |
| `proxy_ssl_name name;` | Chọn tên dùng khi xác minh certificate và gửi SNI |
| `proxy_ssl_protocols TLSv1.2 TLSv1.3;` | Giới hạn các phiên bản TLS cho kết nối upstream khi được hỗ trợ |
| `proxy_ssl_ciphers ...;` | Chọn cipher suites theo cú pháp OpenSSL của directive; còn phụ thuộc TLS version |
| `proxy_ssl_session_reuse on;` | Cho phép reuse TLS session, hỗ trợ giảm chi phí handshake |
| `proxy_ssl_certificate file;` | Certificate **client** mà Nginx trình cho upstream nếu dùng mTLS |
| `proxy_ssl_certificate_key file;` | Private key tương ứng để Nginx xác thực bằng client certificate |
| `proxy_ssl_crl file;` | Tham chiếu CRL theo chính sách xác minh upstream nếu dùng |
| `proxy_set_header Host ...;` | Thiết lập HTTP Host/authority theo logic upstream; **không thay SNI** |

Phần lớn directive `proxy_ssl_*` trên được cấu hình ở ngữ cảnh `http`, `server` hoặc `location`. Khi kế thừa cần đọc đúng toàn bộ cấu hình, tránh để một location ghi đè các giá trị quan trọng hoặc bật `proxy_ssl_verify off` ở scope quá rộng.

**Không nhầm ngữ cảnh:** `ssl_certificate` và `ssl_certificate_key` dùng ở server Nginx **nhận TLS** (ingress/backend server). `proxy_ssl_certificate` và `proxy_ssl_certificate_key` dùng khi Nginx là **TLS client** tới upstream, thông thường trong mTLS.

### Tên, SNI và Host: ba khái niệm khác nhau

Ví dụ Nginx kết nối tới IP nội bộ `10.0.0.21:9443`, nhưng certificate backend mang SAN `DNS:service.internal.test`.

```nginx
location / {
    proxy_pass https://10.0.0.21:9443;

    proxy_ssl_server_name on;
    proxy_ssl_name service.internal.test;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/upstream-root.pem;
    proxy_ssl_verify_depth 2;

    proxy_set_header Host service.internal.test;
}
```

Trong ví dụ:

| Thành phần | Giá trị | Chức năng |
|---|---|---|
| `proxy_pass` | `https://10.0.0.21:9443` | Địa chỉ socket TCP/TLS để kết nối |
| `proxy_ssl_name` | `service.internal.test` | Tên Nginx kiểm tra với certificate; dùng cho SNI khi bật |
| `proxy_ssl_server_name` | `on` | Cho phép đưa tên này vào TLS ClientHello/SNI |
| `proxy_set_header Host` | `service.internal.test` | Header HTTP ứng dụng nhận sau handshake |

**SNI không đồng nghĩa với HTTP Host.** SNI nằm trong TLS handshake để upstream có thể chọn certificate/virtual host TLS; Host là thông tin HTTP và đến sau khi TLS đã thiết lập. Thay mỗi `Host` không sửa một certificate name mismatch nếu `proxy_ssl_name` vẫn là IP hoặc tên nhóm không khớp.

Ví dụ có thể cần Host **public** thay vì Host TLS nội bộ, chẳng hạn backend có logic tạo absolute URL theo tên miền công khai. Khi đó, hãy thiết kế rõ `Host`, `X-Forwarded-Host`, `X-Forwarded-Proto` và danh sách trusted proxies; không mặc định gán mọi header bằng tên certificate.

## 6. Cấu hình mẫu: Nginx re-encrypt tới một backend

Ví dụ hoàn chỉnh về ý tưởng, giả định certificate và CA file đã được cấp phát đúng:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    # Chứng chỉ cho Client -> Nginx.
    ssl_certificate     /etc/nginx/tls/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app-private.key;

    location /api/ {
        # Backend chỉ nghe HTTPS tại port 9443.
        proxy_pass https://api-backend.internal.test:9443;

        # Xác thực Backend trong TLS chặng 2.
        proxy_ssl_server_name on;
        proxy_ssl_name api-backend.internal.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
        proxy_ssl_verify_depth 2;
        proxy_ssl_protocols TLSv1.2 TLSv1.3;

        # Header HTTP gửi sau khi TLS được thiết lập.
        proxy_set_header Host api-backend.internal.test;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
    }
}
```

**Giả định của ví dụ:**

- DNS `api-backend.internal.test` phân giải được tại phía Nginx theo cách cấu hình này.
- Backend thực sự phục vụ HTTPS trên port 9443.
- Chứng chỉ backend có SAN khớp `api-backend.internal.test`, chuỗi cấp phát đúng và còn hiệu lực.
- File CA chứa những CA được tin cậy để xác minh backend.
- Chứng chỉ phía public của Nginx có thật; khóa riêng được cấp quyền an toàn.
- `$remote_addr` chỉ được xem là IP client cuối cùng nếu không có proxy chưa xử lý ở phía trước; chính sách X-Forwarded-For phải được thiết kế theo trust boundary.

Đây là ví dụ bảo vệ **hai chặng HTTP/TLS**. Nó không tự bảo vệ backend tới database hoặc bảo đảm tính đúng đắn của ứng dụng.

### Khi nào chọn HTTPS tới backend qua IP?

Nếu backend chỉ có IP nội bộ, Nginx vẫn có thể kết nối bằng IP **và** xác minh certificate theo một tên DNS cụ thể bằng `proxy_ssl_name`. Tránh giải pháp “proxy qua IP nên tắt verify”; thay vào đó, xác định danh tính TLS chuẩn cho dịch vụ.

Certificate cũng có thể chứa `IP Address:10.0.0.21` trong SAN nếu muốn xác minh theo IP, nhưng phải cấp certificate có IP SAN chính xác; một mục `DNS:10.0.0.21` không tự tương đương IP SAN. Với upstream group chứa nhiều node, tên DNS dịch vụ chung thường thuận lợi hơn nếu được quản lý đúng.

## 7. Bài thực hành: tạo CA nội bộ và certificate backend

Phần thực hành sử dụng một Nginx chạy **hai server block**: một backend HTTPS ở `127.0.0.1:19443` và một reverse proxy phía trước ở `127.0.0.1:18080`. Mục tiêu là kiểm tra riêng **TLS ở chặng Nginx → backend**. Kết nối curl → frontend qua HTTP loopback trong lab, không phải mẫu production end-to-end.

**Yêu cầu môi trường:** Nginx HTTP module có SSL/proxy SSL, OpenSSL và curl; các cổng 18080/19443 chưa bị sử dụng. Các lệnh dưới đây là hướng dẫn học viên chạy trên máy lab có quyền phù hợp, không phải thao tác đã thực hiện trong lúc soạn bài.

### 7.1. Tạo thư mục và CA dùng riêng trong lab

```bash
mkdir -p /tmp/nginx-upstream-tls
cd /tmp/nginx-upstream-tls
umask 077

openssl req -x509 -newkey rsa:2048 -nodes -sha256 -days 2 \
  -keyout ca.key -out ca.crt \
  -subj "/CN=Nginx Local Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

Lệnh tạo **CA tự ký dùng riêng cho thử nghiệm**. `ca.key` là **private key CA**, phải giữ kín; `ca.crt` là certificate CA có thể dùng làm nguồn trust trong lab. Không dùng CA này làm CA production, không phát tán private key và không thêm nó vào trust store toàn hệ thống.

Tùy phiên bản OpenSSL, tùy chọn `-addext` cần bản hỗ trợ phù hợp. Nếu môi trường không hỗ trợ, cần dùng file cấu hình OpenSSL có các extension tương đương; không bỏ qua extension CA/SAN chỉ để chạy lệnh cho nhanh.

### 7.2. Tạo key và CSR cho hostname backend.test

```bash
openssl req -new -newkey rsa:2048 -nodes -sha256 \
  -keyout backend.key -out backend.csr \
  -subj "/CN=backend.test"
```

Certificate backend phải có **Subject Alternative Name** khớp tên sẽ dùng để xác minh/SNI.

```bash
cat > backend.ext <<'EOF'
subjectAltName=DNS:backend.test
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
EOF

openssl x509 -req -in backend.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out backend.crt -days 2 -sha256 -extfile backend.ext
```

`backend.crt` là certificate server được CA lab ký, `backend.key` là private key backend. Hai file cần được bảo vệ quyền truy cập; Nginx master phải đọc được khóa private khi nạp cấu hình.

### 7.3. Kiểm tra certificate trước khi cấu hình Nginx

```bash
openssl verify -CAfile ca.crt backend.crt
openssl x509 -in backend.crt -noout -subject -issuer -dates
openssl x509 -in backend.crt -noout -ext subjectAltName
```

Kỳ vọng `openssl verify` trả về `backend.crt: OK` và SAN chứa `DNS:backend.test`.

**Quan trọng:** `openssl verify -CAfile` cho biết một phần tính hợp lệ của chuỗi CA, nhưng không thay phép kiểm tra hostname theo request TLS. Phần sau sẽ dùng `openssl s_client -verify_hostname` và Nginx `proxy_ssl_name` để xác nhận tên.

Certificate được cấp chỉ **2 ngày** để lab dễ quản lý vòng đời; khi hết hạn, những phép thử có xác minh nên thất bại, đúng với hành vi bảo mật mong muốn. Không sửa đồng hồ hệ thống hoặc tắt verify để che certificate hết hạn.


## 8. Lab: cấu hình HTTPS backend và Nginx proxy có xác minh

### 8.1. Backend Nginx lắng nghe HTTPS

Sau khi tạo `ca.crt`, `backend.crt` và `backend.key` ở mục 7, thêm khối server sau vào một file cấu hình được Nginx nạp bên trong ngữ cảnh `http`:

```nginx
# Backend giả lập chạy HTTPS ở loopback.
server {
    listen 127.0.0.1:19443 ssl;
    server_name backend.test;

    ssl_certificate     /tmp/nginx-upstream-tls/backend.crt;
    ssl_certificate_key /tmp/nginx-upstream-tls/backend.key;

    ssl_protocols TLSv1.2 TLSv1.3;

    location = /healthz {
        default_type text/plain;
        return 200 "backend=https\ntls_protocol=$ssl_protocol\ntls_cipher=$ssl_cipher\nhost=$host\nrequest_uri=$request_uri\n";
    }

    location / {
        default_type text/plain;
        return 200 "backend=https\nuri=$request_uri\n";
    }
}
```

Biến `$ssl_protocol` và `$ssl_cipher` ở **backend server block** phản ánh phiên TLS mà **backend Nginx nhận** từ proxy. Vì đây là chặng đang nghiên cứu, nó hữu ích để xác nhận Nginx proxy không vô tình gửi HTTP thường.

Các file ở `/tmp` chỉ thích hợp cho lab. Trong production, đặt certificate/private key ở vị trí bền vững, quản lý quyền đọc theo user/process thực tế và chuẩn bị cơ chế gia hạn/rotation. Nếu Nginx master không đọc được `backend.key`, `nginx -t` có thể thất bại; không giải quyết bằng cách mở private key cho toàn bộ người dùng.

### 8.2. Frontend Nginx kết nối HTTPS và xác minh backend

Thêm **khối server thứ hai** bên trong cùng ngữ cảnh `http`:

```nginx
# Frontend reverse proxy chỉ nhận HTTP loopback trong lab.
server {
    listen 127.0.0.1:18080;
    server_name front.test;

    location / {
        proxy_pass https://127.0.0.1:19443;

        # Tên định danh TLS của backend khác địa chỉ IP.
        proxy_ssl_server_name on;
        proxy_ssl_name backend.test;

        # Bật verify và tin duy nhất CA lab.
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /tmp/nginx-upstream-tls/ca.crt;
        proxy_ssl_verify_depth 2;
        proxy_ssl_protocols TLSv1.2 TLSv1.3;

        # Host của request HTTP gửi sau khi TLS hoàn tất.
        proxy_set_header Host backend.test;

        proxy_connect_timeout 5s;
        proxy_read_timeout 15s;
    }
}
```

Cấu hình này dùng:

- **Socket đích:** `127.0.0.1:19443`.
- **Tên TLS/SNI:** `backend.test`.
- **Certificate được tin:** certificate backend được CA lab `ca.crt` ký và có SAN đúng.
- **HTTP Host phía backend:** `backend.test`.
- **Scheme upstream:** HTTPS (không phải HTTP).

Hai server block có thể cùng chạy trong **một Nginx process**; chúng biểu diễn hai vai trò tách biệt, không phải đường dây TLS xuyên qua Nginx mà không kết thúc. Khi Nginx xử lý `proxy_pass`, Nginx là TLS client tới server HTTPS nội bộ.

### 8.3. Kiểm tra cấu hình trước khi reload

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19443'
```

**Chỉ reload khi `nginx -t` thành công.** Nếu cổng bị chiếm, đổi đồng thời dòng `listen` và địa chỉ `proxy_pass` tương ứng; nếu backend certificate chưa được tạo hoặc Nginx không đọc được file, phải sửa lỗi certificate trước khi reload.

Khối `server` trong lab phải nằm đúng ngữ cảnh `http`. Trên nhiều bản cài Linux, file `/etc/nginx/conf.d/*.conf` đã được include từ `http`, nên không thêm một `http { ... }` lồng bên trong file đó.

### 8.4. Kiểm chứng trực tiếp backend bằng curl

Trước tiên kiểm tra backend TLS **không đi qua frontend proxy**:

```bash
curl --noproxy '*' -i \
  --cacert /tmp/nginx-upstream-tls/ca.crt \
  --resolve backend.test:19443:127.0.0.1 \
  'https://backend.test:19443/healthz'
```

`--resolve` cho phép curl dùng hostname `backend.test` trong URL/SNI/kiểm tra certificate nhưng kết nối tới loopback `127.0.0.1` trong lab. `--cacert` chỉ định CA tin cậy đã tạo; **không cần `-k`**.

Kỳ vọng có HTTP 200 và body tương tự:

```text
backend=https
tls_protocol=TLSv1.3
tls_cipher=TLS_AES_256_GCM_SHA384
host=backend.test
request_uri=/healthz
```

Tên cipher và TLS version thực tế **phụ thuộc đàm phán** giữa OpenSSL/Nginx và môi trường. Không yêu cầu một cipher cố định; giá trị `TLSv1.2` hoặc `TLSv1.3` phù hợp theo cấu hình cũng có thể xuất hiện.

### 8.5. Kiểm chứng certificate, tên và SNI bằng OpenSSL

```bash
openssl s_client \
  -connect 127.0.0.1:19443 \
  -servername backend.test \
  -CAfile /tmp/nginx-upstream-tls/ca.crt \
  -verify_hostname backend.test \
  -verify_return_error < /dev/null
```

Hãy xem chuỗi chứng chỉ, tên và kết quả xác minh, ví dụ thông báo `Verify return code: 0 (ok)`. Nếu vẫn có lỗi, không bỏ qua chỉ vì kết nối TCP được tạo.

Phân biệt:

- `-servername backend.test`: đặt **TLS SNI**.
- `-verify_hostname backend.test`: yêu cầu kiểm tra **tên certificate**.
- `-CAfile .../ca.crt`: cung cấp nguồn CA tin cậy.
- `-connect 127.0.0.1:19443`: địa chỉ socket kết nối.

Đây chính là bốn thông tin mà ví dụ Nginx phải thiết lập tương ứng khi proxy tới backend qua IP.

### 8.6. Kiểm chứng đường Nginx → upstream

```bash
curl --noproxy '*' -i -H 'Host: front.test' \
  'http://127.0.0.1:18080/healthz'
```

Kỳ vọng response HTTP 200 có body do backend HTTPS tạo, bao gồm dòng `tls_protocol=...`. Client curl **không dùng TLS ở chặng tới frontend** trong lab; TLS được thiết lập ở **chặng frontend Nginx tới backend Nginx**. Đây là bằng chứng hành vi đúng với mục đích thực hành.

Nếu request trực tiếp HTTPS tới backend thành công, nhưng qua frontend nhận 502, ưu tiên kiểm tra `proxy_ssl_name`, trust CA, SNI và error log ở frontend.

### 8.7. Bài thử lỗi hostname mismatch có kiểm soát

Trong **lab**, đổi tạm:

```nginx
proxy_ssl_name wrong.test;
```

và giữ `proxy_ssl_verify on;`, `proxy_ssl_server_name on;`. Sau `nginx -t` và reload thành công, gửi lại `curl` đến frontend. Chứng chỉ backend chỉ có SAN `backend.test`, không có `wrong.test`, nên xác minh hostname được kỳ vọng thất bại và Nginx thường trả **502**.

**Khôi phục `proxy_ssl_name backend.test;` và reload sau phép thử.** Không tắt `proxy_ssl_verify` để coi như đã sửa lỗi; phép thử nhằm chứng minh Nginx **thực sự xác minh danh tính upstream**.

### 8.8. Thử trường hợp sai scheme

Một lỗi khác là frontend dùng:

```nginx
# Cấu hình sai nếu port 19443 chỉ lắng nghe HTTPS.
proxy_pass http://127.0.0.1:19443;
```

Khi đó frontend gửi HTTP thường đến một TLS listener; request thường không được xử lý và có thể nhận 502. Ngược lại, dùng `https://` tới port backend chỉ nói HTTP cũng gây lỗi handshake. Hãy đối chiếu scheme thực tế của **socket upstream**, không suy đoán chỉ dựa vào số cổng.

### 8.9. Dọn lab

Khi đã thử xong, gỡ **riêng** hai server block của lab theo quy trình quản lý cấu hình, chạy `nginx -t` rồi reload hợp lệ. Chỉ sau khi không còn cấu hình tham chiếu tới certificate mới xóa các tệp thử nghiệm:

```bash
rm -f /tmp/nginx-upstream-tls/backend.crt \
      /tmp/nginx-upstream-tls/backend.csr \
      /tmp/nginx-upstream-tls/backend.key \
      /tmp/nginx-upstream-tls/backend.ext \
      /tmp/nginx-upstream-tls/ca.crt \
      /tmp/nginx-upstream-tls/ca.key \
      /tmp/nginx-upstream-tls/ca.srl
```

Chỉ chạy trên môi trường lab do bạn quản lý, và xác nhận thư mục không chứa file người khác hoặc dữ liệu sản xuất. Không sao chép private key CA lab sang production.

## 9. HTTPS với nhóm upstream nhiều backend

Trong module cân bằng tải, `upstream` thường có nhiều thành viên:

```nginx
# Trong ngữ cảnh http:
upstream secure_app_pool {
    server 10.0.0.11:9443;
    server 10.0.0.12:9443;
    server 10.0.0.13:9443;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public-private.key;

    location /api/ {
        proxy_pass https://secure_app_pool;

        proxy_ssl_server_name on;
        proxy_ssl_name api-backend.internal.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host api-backend.internal.test;
    }
}
```

Ở đây, **`secure_app_pool` là tên nhóm định tuyến**, không nhất thiết là tên certificate của các backend. Nếu không khai báo `proxy_ssl_name`, giá trị mặc định `$proxy_host` có thể là tên nhóm `secure_app_pool`, khiến việc xác minh với chứng chỉ mang SAN `api-backend.internal.test` thất bại.

**Yêu cầu của ví dụ:** cả ba backend đều trình ra certificate có danh tính TLS hợp lệ cho tên `api-backend.internal.test` và được cấp bởi CA được tin. Chúng có thể dùng certificate riêng biệt cùng chứa tên dịch vụ theo chính sách cấp phát, không bắt buộc dùng chung một private key. Chúng cũng phải thực sự chạy HTTPS ở cổng 9443.

### Danh tính dịch vụ chung và danh tính riêng từng node

Nếu mục tiêu là xác minh **một danh tính dịch vụ chung**, mỗi backend được cấp certificate hợp lệ cho tên dịch vụ chung là một giải pháp. Nhưng nếu chính sách bảo mật yêu cầu xác minh **danh tính riêng của từng node**, một cấu hình `proxy_ssl_name` cố định cho cả nhóm không tự thỏa mãn yêu cầu đó. Khi ấy cần thiết kế định danh/dịch vụ mTLS, service discovery hoặc chia routing thành những đích có tên phù hợp.

Không giải quyết vấn đề bằng cách tắt `proxy_ssl_verify` cho cả nhóm.

### DNS và service discovery

Các địa chỉ có thể là IP, hostname hoặc tên dịch vụ. Khi có nhiều backend, hãy phân biệt:

- **Kết nối tới địa chỉ nào?** Do upstream peer và cơ chế DNS/service discovery quyết định.
- **Certificate được kiểm tra theo tên gì?** Do `proxy_ssl_name` quyết định.
- **SNI gửi tên gì?** Do `proxy_ssl_server_name` và `proxy_ssl_name`.
- **Ứng dụng nhận Host nào?** Do `proxy_set_header Host`/mặc định proxy module.

Việc backend được thêm/bớt khỏi nhóm không làm cho certificate của node mới tự hợp lệ. Cần cấp phát, kiểm chứng và xoay vòng certificate phù hợp trước khi tăng lưu lượng vào node đó.

## 10. Mutual TLS: khi backend cũng phải xác minh Nginx

Trong TLS một chiều thông thường, Nginx **xác minh certificate của backend**, còn backend có thể không yêu cầu certificate client. Với **mutual TLS (mTLS)**, backend còn yêu cầu Nginx trình **client certificate** để xác minh danh tính bên gọi.

```text
Nginx (TLS client)                      Backend (TLS server)
      │                                          │
      ├──── ClientHello + SNI ──────────────────>│
      │<─── Server certificate ──────────────────┤
      ├─── Xác minh server CA + SAN              │
      │<─── Yêu cầu client certificate (nếu có)  │
      ├──── Client certificate + chứng minh key >│
      │                          Backend xác minh CA/client identity
      └───────── TLS established ────────────────┘
```

Đây là sơ đồ logic giản lược, không mô tả thứ tự byte-for-byte của TLS 1.2 hoặc TLS 1.3.

### Cấu hình phía Nginx gọi upstream

```nginx
location /api/ {
    proxy_pass https://api-backend.internal.test:9443;

    # Xác thực server backend:
    proxy_ssl_server_name on;
    proxy_ssl_name api-backend.internal.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/server-ca.pem;
    proxy_ssl_verify_depth 2;

    # Chứng chỉ và khóa định danh Nginx khi backend yêu cầu mTLS:
    proxy_ssl_certificate     /etc/nginx/mtls/proxy-client.crt;
    proxy_ssl_certificate_key /etc/nginx/mtls/proxy-client.key;
}
```

Ở đây:

- `proxy_ssl_trusted_certificate`: CA dùng để xác minh **backend**.
- `proxy_ssl_certificate`: certificate **Nginx trình cho backend**.
- `proxy_ssl_certificate_key`: private key tương ứng với client certificate.
- Certificate client cần được cấp bởi CA mà **backend** cho phép và có mục đích sử dụng/phân quyền đúng.

Hai bên có thể dùng CA khác nhau cho xác minh server và xác minh client. Không coi việc file có đuôi `.crt` là đủ: phải có chuỗi tin cậy, SAN/identity đúng với chính sách và mục đích sử dụng phù hợp.

### Ví dụ ý tưởng ở backend Nginx

```nginx
server {
    listen 9443 ssl;
    server_name api-backend.internal.test;

    ssl_certificate     /etc/nginx/tls/backend-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/backend-private.key;

    # CA được phép xác thực certificate client của Nginx.
    ssl_client_certificate /etc/nginx/ca/proxy-client-ca.pem;
    ssl_verify_client on;

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

Ví dụ trên đặt một **TLS/mTLS gateway** trước ứng dụng HTTP localhost. Gateway kiểm tra client certificate ở kết nối tới nó; ứng dụng đằng sau không tự động nhận đầy đủ danh tính TLS trừ khi có cơ chế truyền metadata có kiểm soát.

**mTLS không thay thế quyền nghiệp vụ:** biết request đến từ Nginx đáng tin không có nghĩa mọi user phía sau đều được phép gọi mọi API. Xác thực người dùng, phân quyền ứng dụng và quản lý session vẫn cần thiết.

## 11. Hiệu năng, keepalive và giới hạn của HTTP proxy qua HTTPS

TLS handshake thêm công việc mật mã và các lượt trao đổi trước khi truyền dữ liệu ứng dụng. Với lượng request lớn, chi phí kết nối mới có thể đáng kể. Nginx hỗ trợ **TLS session reuse** và **upstream keepalive** theo chức năng phiên bản.

Ví dụ có nhóm backend bảo mật:

```nginx
upstream secure_pool {
    server 10.0.0.11:9443;
    server 10.0.0.12:9443;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public-private.key;

    location / {
        proxy_pass https://secure_pool;

        proxy_ssl_server_name on;
        proxy_ssl_name secure-backend.internal.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;

        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

Trong ví dụ:

- `keepalive 32;` liên quan cache kết nối upstream **nhàn rỗi** theo cơ chế Nginx, không phải giới hạn tuyệt đối toàn hệ thống 32 socket.
- `proxy_http_version 1.1;` và xử lý header Connection phù hợp giúp sử dụng kết nối HTTP upstream bền vững ở những cấu hình cần thiết.
- `proxy_ssl_session_reuse on;` là mặc định được tài liệu Nginx nêu; có thể giảm chi phí TLS handshake khi phiên được tái sử dụng.
- Reuse kết nối và TLS session reuse là **hai cơ chế khác nhau**: một cái tái sử dụng socket còn mở, cái kia tận dụng thông tin phiên TLS theo cơ chế bảo mật.
- Mỗi backend trong nhóm phải có certificate hợp lệ cho tên `secure-backend.internal.test` theo chính sách của ví dụ.

### Không mặc định là HTTP/2 tới backend

Một client có thể dùng HTTP/2 đến Nginx, nhưng `proxy_pass https://...` của HTTP proxy module **không có nghĩa Nginx tự chuyển tiếp HTTP/2 đến backend**. Nó sử dụng cơ chế HTTP upstream của proxy module, thường HTTP/1.x với phiên bản được cấu hình.

Nếu backend là **gRPC** chạy trên HTTP/2, module thích hợp thường là `ngx_http_grpc_module`:

```nginx
location /grpc.Service/ {
    grpc_pass grpcs://grpc-backend.internal.test:9443;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc-backend.internal.test;
    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
}
```

Đây là cấu hình minh họa; endpoint/path gRPC thật phải phù hợp với service. Các directive TLS ở đây là nhóm **`grpc_ssl_*`**, không phải `proxy_ssl_*`. Không sao chép máy móc `proxy_pass` để proxy gRPC thông thường.

### WebSocket qua upstream HTTPS

Với WebSocket dùng cơ chế HTTP/1.1 Upgrade, backend có thể phục vụ HTTPS/WSS. Nginx cần xử lý các header từng chặng khi chuyển đổi kết nối:

```nginx
# map đặt trong ngữ cảnh http:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Trong server:
location /ws/ {
    proxy_pass https://ws-backend.internal.test:9443;

    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_ssl_server_name on;
    proxy_ssl_name ws-backend.internal.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;

    proxy_read_timeout 1h;
}
```

`Upgrade`/`Connection` là cơ chế của HTTP/1.1 trên hop upstream. Việc stream sau khi WebSocket được nâng cấp không có nghĩa mỗi message ứng dụng được phân phối lại sang backend khác. Với WebSocket qua HTTP/2, ngữ nghĩa kết nối khác và không dùng nguyên mẫu Upgrade HTTP/1.1.

## 12. Logging: xác định lỗi TLS upstream xuất hiện ở đâu

Khi request trả 502 hoặc 504, không thể chỉ nhìn mã HTTP để khẳng định nguyên nhân là certificate. Nên theo dõi:

- Error log tại Nginx có `proxy_pass https://...`.
- Địa chỉ backend đã được chọn.
- Kết quả status/time ở upstream nếu có.
- Certificate chain, hostname, SNI và giao thức thực sự của backend.
- Kết nối TCP, DNS và tường lửa.

Ví dụ `log_format` trong ngữ cảnh `http`:

```nginx
log_format secure_upstream_diag
    'remote=$remote_addr request="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'header_time="$upstream_header_time" '
    'response_time="$upstream_response_time" '
    'request_time=$request_time';
```

Gắn vào `server` frontend:

```nginx
access_log /var/log/nginx/secure_upstream.log secure_upstream_diag;
error_log  /var/log/nginx/error.log warn;
```

Ý nghĩa:

| Biến | Dữ liệu giúp chẩn đoán |
|---|---|
| `$upstream_addr` | Backend đã được Nginx liên hệ; có thể nhiều giá trị nếu retry |
| `$upstream_status` | Status upstream khi có kết quả tương ứng |
| `$upstream_connect_time` | Thời gian kết nối upstream; trong trường hợp TLS có thể bao gồm handshake |
| `$upstream_header_time` | Thời gian nhận header từ upstream |
| `$upstream_response_time` | Thời gian nhận response upstream |
| `$request_time` | Thời gian xử lý request tổng ở Nginx |
| `$status` | Status Nginx trả client, có thể khác upstream khi retry |

**Không nhầm `$ssl_protocol` ở frontend với TLS upstream.** Biến `$ssl_protocol` của một `server` Nginx nhận client TLS phản ánh phiên TLS **client → Nginx**; nó không tự là phiên bản TLS của kết nối **Nginx → upstream**. Trong lab, backend server trực tiếp báo `$ssl_protocol` để quan sát chặng thứ hai.

Nếu upstream handshake lỗi trước khi có HTTP response, `$upstream_status` có thể không cho thấy mã ứng dụng thực. Hãy xem `error_log` và thử trực tiếp bằng `openssl s_client` để xác định lỗi TLS.

### Nguyên tắc khi log bảo mật

Không ghi private key, bearer token, cookie session hoặc toàn bộ HTTP body chỉ để debug. Các bản ghi liên quan chứng chỉ cần đủ thông tin hostname, thời điểm, mã lỗi, upstream và request ID, nhưng không được làm lộ dữ liệu nhạy cảm. Cấu hình debug quá chi tiết nên giới hạn thời gian và phạm vi.

## 13. Bảng lỗi thường gặp khi proxy HTTPS đến backend

| Triệu chứng | Nguyên nhân có thể | Cách xử lý/kiểm tra |
|---|---|---|
| `nginx -t` thất bại khi bật CA | File CA không tồn tại, định dạng PEM sai hoặc quyền đọc không phù hợp | Kiểm tra đường dẫn, định dạng, quyền file; không tắt verify |
| 502, log có `certificate verify failed` | CA không tin cậy, chuỗi không đầy đủ, chứng chỉ hết hạn hoặc sai tên | Xem error log, `openssl s_client`, `proxy_ssl_trusted_certificate` |
| 502 với lỗi hostname mismatch | `proxy_ssl_name` không khớp SAN của certificate | Dùng tên DNS đúng, cấp lại certificate có SAN phù hợp |
| 502, backend chọn sai certificate | SNI tắt hoặc tên SNI sai với virtual host backend | `proxy_ssl_server_name on;` và `proxy_ssl_name` đúng |
| 502, `wrong version number`/handshake failure | Đang dùng HTTPS tới một cổng chỉ phục vụ HTTP hoặc TLS không tương thích | Kiểm tra `proxy_pass` scheme, backend listener, OpenSSL |
| 502, `unknown ca` từ phía upstream | Backend yêu cầu mTLS và không tin client certificate của Nginx, hoặc lỗi TLS khác | Kiểm tra CA cho client auth, `proxy_ssl_certificate`/key, log backend |
| 502 chỉ ở một số request | Một thành viên upstream không đúng certificate hoặc không phục vụ HTTPS | Xem `$upstream_addr`, kiểm tra từng backend |
| 504 sau khi kết nối | Backend phản hồi quá chậm hoặc timeout tại một giai đoạn liên quan | Đối chiếu `proxy_connect_timeout`, `proxy_read_timeout` và backend |
| 404/301 dù TLS thành công | Host/URI gửi backend không đúng, rewrite hoặc redirect backend | Kiểm tra `proxy_set_header Host`, `proxy_pass` có/không URI |
| 403 từ backend | Ứng dụng/quyền/mTLS gateway từ chối, không nhất thiết lỗi TLS client | Xem log backend, danh tính cert và chính sách access |
| Curl direct HTTPS thành công nhưng qua Nginx 502 | Curl và Nginx đang dùng CA/name/SNI khác nhau | So ba tham số CA, hostname verify và SNI từng client |
| Sau rotate cert có lỗi | Certificate mới thiếu intermediate, SAN khác, key mismatch hoặc peer chưa reload | Kiểm tra chain, key, thời điểm rollout và từng peer |
| Xem `$ssl_protocol` trên Nginx frontend nhưng hiểu sai | Đang đọc protocol chặng client→frontend | Kiểm tra backend `$ssl_protocol` hoặc công cụ TLS tới upstream |

**Một lỗi rất thường gặp:** dùng `proxy_ssl_verify on` nhưng chỉ đặt `proxy_ssl_server_name on` và tưởng như vậy đã đủ. SNI giúp upstream chọn certificate phù hợp; nó **không phải** trust store và không bật certificate validation thay cho `proxy_ssl_verify`.

## 14. Quy trình xử lý sự cố từng bước

### Bước 1 — Xác định mô hình và chặng lỗi

Vẽ ra:

```text
Client -> TLS? -> Nginx -> TLS? -> Backend
```

Phân biệt 502 từ kết nối tới backend với lỗi TLS từ browser đến Nginx. Nếu browser không bắt tay TLS được với frontend, request có thể chưa tới Nginx HTTP routing, nên `proxy_pass` chưa phải trọng tâm.

### Bước 2 — Kiểm tra cấu hình Nginx được nạp

```bash
sudo nginx -t
sudo nginx -T
```

Trong output, tìm đúng `server`, `location`, `upstream` và các directive `proxy_ssl_*`. Chú ý các location regex có thể được chọn khác vị trí đang đọc. Không công bố toàn bộ `nginx -T` lên nơi không an toàn, vì cấu hình có thể chứa thông tin triển khai.

### Bước 3 — Kiểm tra cổng và giao thức trực tiếp

Từ **máy hoặc namespace chứa Nginx**, thử kết nối đến đúng IP/port backend:

```bash
openssl s_client -connect 10.0.0.21:9443 \
  -servername api-backend.internal.test \
  -CAfile /etc/nginx/ca/internal-ca.pem \
  -verify_hostname api-backend.internal.test \
  -verify_return_error < /dev/null
```

Các địa chỉ và đường dẫn trên chỉ để minh họa. Thay bằng tên/IP/file CA thật. Phải kiểm tra hostname và CA đúng với cấu hình Nginx, không chỉ xem kết nối TCP mở.

### Bước 4 — Đọc certificate backend

```bash
openssl s_client -connect 10.0.0.21:9443 \
  -servername api-backend.internal.test \
  -showcerts < /dev/null
```

`-showcerts` hiển thị chain được peer gửi, **không tự khẳng định chain đáng tin**. Cần thực hiện xác minh CA và hostname ở bước trước. Nếu có nhiều backend, thử từng endpoint riêng để tránh một peer lỗi âm thầm.

### Bước 5 — Kiểm tra Host và ứng dụng sau TLS

Khi TLS thành công nhưng HTTP status không đúng, kiểm tra `Host` và URI backend nhận. SNI có thể đúng nhưng HTTP Host không hợp lệ, khiến ứng dụng/backend Nginx chọn virtual host sai.

### Bước 6 — Kiểm tra tài nguyên và timeout

TLS handshake có thể tốn CPU, và kết nối qua mạng có độ trễ cao hơn loopback. Kiểm tra DNS, số lượng kết nối mới, keepalive, CPU, timeout và áp lực tải ở từng backend. Không tăng timeout vô hạn khi nguyên nhân là certificate hoặc lỗi cấu hình.

### Bước 7 — Khôi phục xác minh nghiêm ngặt

Nếu trong môi trường lab đã thử `proxy_ssl_name` sai để minh họa, phải khôi phục cấu hình tên/CA/verify đúng. Không để `proxy_ssl_verify off` hoặc tùy chọn bỏ kiểm tra tên trong production chỉ để giảm số lỗi 502.

## 15. Vận hành an toàn: chứng chỉ, khóa và xoay vòng

Mã hóa upstream thành công ở thời điểm triển khai chưa đủ; certificate có hạn dùng và hệ thống có thể thay đổi.

**Quản lý vòng đời certificate**

1. **Chuẩn hóa danh tính:** định nghĩa tên DNS/SAN cho dịch vụ backend và các node cần xác minh.
2. **Cấp phát đúng CA:** phân biệt CA cho frontend public, CA server nội bộ và CA client mTLS nếu có.
3. **Giữ private key an toàn:** chỉ tiến trình cần thiết đọc được; không commit vào Git, paste vào log hoặc trao đổi ở kênh không an toàn.
4. **Theo dõi thời hạn:** giám sát ngày hết hạn, cảnh báo trước và có quy trình gia hạn certificate.
5. **Triển khai từng bước:** trong upstream nhiều peer, xác minh cert mới trên từng node trước khi đưa vào phân phối đầy đủ.
6. **Xoay vòng CA có kế hoạch:** trong giai đoạn chuyển đổi, trust bundle có thể cần chứa CA cũ/mới được phê duyệt, rồi gỡ CA cũ theo lịch.
7. **Xác định phương án thu hồi:** dùng TTL/rotation, CRL hoặc cơ chế phù hợp với yêu cầu bảo mật và tính năng được triển khai; không cho rằng mặc định mọi client TLS có kiểm tra thu hồi trực tuyến.
8. **Test rollback:** nếu cấp sai SAN/chain, biết cách quay lại certificate trước một cách an toàn và không làm lộ key.

**Bảo mật trên từng hop:** Nginx cũng có thể ở sau CDN, gateway hoặc load balancer. Nếu có một chặng HTTP ở giữa, hệ thống **không** mã hóa toàn đường chỉ vì chặng cuối Nginx→upstream dùng HTTPS. Cần đánh giá toàn bộ đường đi của dữ liệu nhạy cảm.

**Kiểm soát truy cập:** TLS giúp bảo mật kết nối, còn `allow`/`deny`, auth, token và policy tại backend quyết định ai được phép làm gì. mTLS xác thực máy/dịch vụ, không tự xác thực người dùng cuối.

## 16. Bài tập và câu hỏi tự kiểm tra

### Bài tập 1 — HTTPS public có bảo vệ upstream không?

Có:

```nginx
server {
    listen 443 ssl;
    ssl_certificate     /etc/nginx/tls/public.crt;
    ssl_certificate_key /etc/nginx/tls/public.key;

    location / {
        proxy_pass http://10.0.0.21:9000;
    }
}
```

**Câu hỏi:** request trên đường Nginx → `10.0.0.21` đã mã hóa TLS chưa?

**Đáp án:** chưa, vì `proxy_pass` sử dụng `http://`. HTTPS public kết thúc tại Nginx. Muốn chặng upstream dùng TLS, backend phải hỗ trợ HTTPS và proxy phải cấu hình `https://` kèm xác minh certificate.

### Bài tập 2 — Có HTTPS nhưng không verify

Có:

```nginx
location / {
    proxy_pass https://backend.internal.test;
}
```

**Câu hỏi:** mặc định Nginx đã xác minh certificate backend chưa?

**Đáp án:** chưa; `proxy_ssl_verify` mặc định là `off` theo tài liệu proxy module. Cần bật `proxy_ssl_verify on;`, cung cấp CA tin cậy, kiểm tra tên/SNI phù hợp.

### Bài tập 3 — Kết nối IP nhưng certificate theo DNS

Backend ở `10.0.0.21:9443`, certificate có `DNS:backend.internal.test`. Hãy hoàn thiện các dòng TLS:

```nginx
location / {
    proxy_pass https://10.0.0.21:9443;

    proxy_ssl_server_name on;
    proxy_ssl_name backend.internal.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
    proxy_ssl_verify_depth 2;
}
```

**Giải thích:** socket đích là IP, còn SNI và hostname verification dùng tên DNS trong SAN. File CA phải tin cậy CA đã ký certificate thật.

### Bài tập 4 — Đúng Host nhưng sai SNI

```nginx
proxy_pass https://10.0.0.21:9443;
proxy_set_header Host backend.internal.test;
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
```

**Câu hỏi:** có thể còn lỗi certificate do tên nào?

**Đáp án:** có. HTTP Host không đặt tên dùng để xác minh/SNI. Nếu không cấu hình `proxy_ssl_name backend.internal.test;` và `proxy_ssl_server_name on;` phù hợp, Nginx có thể kiểm tra tên dựa trên địa chỉ `proxy_pass` hoặc backend chọn certificate không phù hợp.

### Bài tập 5 — Nhóm upstream có tên khác certificate

```nginx
upstream pool {
    server 10.0.0.11:9443;
    server 10.0.0.12:9443;
}

location / {
    proxy_pass https://pool;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
}
```

**Câu hỏi:** nếu cả hai cert có SAN `DNS:service.internal.test` thì còn thiếu gì?

**Đáp án:** cần xác định đúng tên TLS bằng `proxy_ssl_name service.internal.test;`, bật SNI bằng `proxy_ssl_server_name on;` nếu cần, và xác minh rằng cả hai backend có chain/SAN tương ứng. Tên nhóm `pool` không tự là tên certificate.

### Bài tập 6 — Phân biệt hai CA trong mTLS

Nginx tin CA X để xác minh backend, backend tin CA Y để xác minh certificate client của Nginx. Directive nào tương ứng?

**Đáp án:** `proxy_ssl_trusted_certificate` của Nginx trỏ CA X; `proxy_ssl_certificate`/`proxy_ssl_certificate_key` khai báo client cert/key do CA Y cấp; backend thiết lập cơ chế tin CA Y và yêu cầu client certificate. mTLS không yêu cầu bắt buộc hai bên dùng chung một CA.

### Bài tập 7 — Phân biệt protocol theo hop

Frontend nhận HTTPS/TLSv1.3 từ browser và proxy HTTPS/TLSv1.2 tới backend. `$ssl_protocol` log tại frontend thường chỉ phản ánh protocol nào?

**Đáp án:** protocol của kết nối browser → frontend, tức TLSv1.3 trong giả định. Không coi đó là bằng chứng upstream dùng TLSv1.3. Đọc tại TLS backend hoặc quan sát bằng công cụ hỗ trợ để đánh giá chặng thứ hai.

### Bài tập 8 — gRPC có dùng proxy_pass https không?

Backend là gRPC sử dụng HTTP/2 với TLS. Dùng `proxy_pass https://grpc-backend` có chắc đúng giao thức không?

**Đáp án:** không. Với gRPC thường cần `grpc_pass grpcs://...` và các directive `grpc_ssl_*`; HTTPS upstream thông thường của `proxy_pass` không tự làm request trở thành gRPC/HTTP2 upstream.

### Bài tập 9 — Đúng TLS nhưng trả 404

Client gọi `/api/orders`; cấu hình:

```nginx
location /api/ {
    proxy_pass https://backend.internal.test/;
}
```

Backend chỉ có route `/api/orders`. Vì sao 404 không phải chắc chắn lỗi TLS?

**Đáp án:** URI hậu tố `/` ở `proxy_pass` sẽ thay prefix `/api/` trong prefix location thông thường; backend nhận `/orders`. Muốn giữ `/api/orders`, dùng `proxy_pass https://backend.internal.test;` mà không có URI. TLS có thể hoàn toàn hợp lệ.

### Bài tập 10 — Xử lý lỗi certificate hết hạn

Khi một backend certificate hết hạn, operator đề xuất `proxy_ssl_verify off;` để khôi phục service. Đó có phải sửa chữa phù hợp?

**Đáp án:** không phải giải pháp bảo mật lâu dài. Cần cấp/triển khai certificate hợp lệ, kiểm tra CA/SAN/time và xác minh lại. Có thể cần kế hoạch ứng cứu sự cố, failover và rollback an toàn tùy mức độ ảnh hưởng, không coi bỏ xác minh là trạng thái vận hành bình thường.

## 17. Checklist triển khai và tài liệu chính thức

Trước khi đưa HTTPS upstream vào production, hãy kiểm tra:

- [ ] Backend thực sự **lắng nghe TLS** tại địa chỉ/cổng mà `proxy_pass https://...` sử dụng.
- [ ] `proxy_ssl_verify on;` được bật ở những scope cần bảo vệ.
- [ ] `proxy_ssl_trusted_certificate` trỏ tới **CA được phê duyệt**, không phải key hoặc certificate tùy ý.
- [ ] `proxy_ssl_name` khớp SAN danh tính thực của upstream.
- [ ] `proxy_ssl_server_name on;` khi backend cần SNI; SNI và Host được xác định tách biệt.
- [ ] Chuỗi certificate, thời hạn, mục đích sử dụng và độ sâu verify được kiểm tra.
- [ ] Các thành viên trong upstream group có certificate hợp lệ theo chính sách danh tính chung/riêng.
- [ ] Mọi private key được bảo vệ; rotation và cảnh báo hết hạn được thiết lập.
- [ ] Phân biệt HTTP Host, forwarded headers, URI rewrite với cấu hình TLS upstream.
- [ ] Nếu dùng mTLS, client certificate của Nginx được backend tin và quyền dịch vụ được kiểm soát.
- [ ] Nếu dùng gRPC/WebSocket, đã chọn module/protocol và header phù hợp.
- [ ] Có phép thử `openssl s_client` với CA/hostname/SNI đúng và log upstream để chẩn đoán.
- [ ] Đã đánh giá đầy đủ **mọi chặng** từ client qua CDN/LB/Nginx tới backend.

**Nguồn tham khảo chính thức:**

- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass` và toàn bộ `proxy_ssl_*`, bao gồm giá trị mặc định, SNI, xác minh chứng chỉ và mTLS.
- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): nhóm backend, keepalive và lựa chọn peer.
- [Nginx — ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): HTTPS listener và certificate server.
- [Nginx — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): `grpc_pass grpcs://...` và các chỉ thị `grpc_ssl_*` cho gRPC.
- [Nginx — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): WebSocket Upgrade và header theo từng chặng.
- [OpenSSL — s_client](https://docs.openssl.org/master/man1/openssl-s_client/): công cụ kiểm tra handshake, CA, SNI và hostname.

**Ghi nhớ:** `proxy_pass https://...` giúp **mã hóa kết nối đến backend**, nhưng tính bảo mật còn phụ thuộc vào **xác minh đúng certificate, CA và tên máy chủ**. Khi Nginx đồng thời nhận HTTPS public và gọi HTTPS upstream, đó là hai phiên TLS riêng; mỗi chặng cần cấu hình, kiểm chứng và giám sát độc lập. Sự khác nhau giữa “kết nối đã mã hóa” và “đã xác thực đúng server nhận dữ liệu” là điểm quyết định của HTTPS upstream an toàn.
