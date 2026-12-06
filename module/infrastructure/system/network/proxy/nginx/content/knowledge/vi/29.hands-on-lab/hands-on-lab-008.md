# Thiết lập HTTPS phía client và xác minh TLS phía upstream

## 1. Mục tiêu và kiến trúc lab

Trong mô hình reverse proxy, Nginx có thể kết thúc kết nối TLS từ trình duyệt rồi tạo một kết nối TLS mới tới backend. Hai kết nối này độc lập và phải được kiểm tra riêng:

1. **Client → Nginx:** client xác minh certificate của hostname public; Nginx giải mã HTTPS và xử lý HTTP request.
2. **Nginx → upstream:** Nginx mở kết nối HTTPS tới backend; Nginx cần gửi đúng SNI, xác minh hostname certificate và tin cậy CA phát hành certificate backend.

Một cấu hình có thể làm tốt bước thứ nhất nhưng không xác minh certificate backend. Directive `proxy_ssl_verify` mặc định tắt; vì vậy chỉ đặt `proxy_pass https://...` chưa đủ để bảo đảm Nginx kiểm tra danh tính upstream. Lab này bật xác minh rõ ràng và cố ý tạo lỗi CA/hostname để quan sát cách Nginx từ chối kết nối không đáng tin cậy.

Bài thuộc chương **Bài thực hành** của module `NETWORK_PROXY_NGINX`, tập trung vào Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Kết quả lab là một edge Nginx phục vụ HTTPS cho client và proxy HTTPS đã xác minh tới backend.

### Mục tiêu thực hành

Hoàn thành lab, bạn có thể:

- Tạo một CA nội bộ chỉ dùng trong môi trường thử nghiệm.
- Cấp hai server certificate có SAN riêng cho edge và backend.
- Cấu hình Nginx kết thúc TLS ở phía client.
- Cấu hình Nginx kết nối TLS tới upstream bằng SNI và hostname riêng.
- Bật xác minh certificate upstream với CA tin cậy.
- Kiểm tra hai TLS handshake bằng `openssl s_client`.
- Gửi request qua Nginx bằng `curl` và xác nhận backend nhận request.
- Cố ý cấu hình CA hoặc hostname sai, quan sát lỗi xác minh và khôi phục cấu hình.
- Thu thập log và dọn môi trường thử nghiệm an toàn.

### Sơ đồ kết nối

```text
curl / browser
    |
    | HTTPS :18444
    | SNI = app.lab.test
    | verify app.lab.test certificate with lab CA
    v
Nginx edge (container)
    |
    | HTTPS :8443 on private Compose network
    | SNI = api.internal.test
    | verify api.internal.test certificate with lab CA
    v
Nginx backend (container)
```

Cổng host 18444 được ánh xạ tới TLS listener 443 của edge. Backend lắng nghe 8443 trong mạng Compose; cổng host 18443 chỉ được bind vào loopback để có thể kiểm tra trực tiếp certificate backend từ máy lab. HTTP listener 18080 của edge chỉ dùng để kiểm tra redirect sang HTTPS.

## 2. Yêu cầu và phạm vi an toàn

Cần có:

- Docker Engine hoặc Docker Desktop đang chạy.
- Docker Compose plugin, kiểm tra bằng `docker compose version`.
- OpenSSL CLI phiên bản 1.1.1 trở lên trên máy lab.
- curl có hỗ trợ HTTPS.
- Quyền tạo thư mục/file và chạy container trong workspace lab.

Thực hiện trên máy cá nhân, staging hoặc môi trường bạn được phép quản trị. Các hostname `.test` và port trong bài là giá trị dành cho lab; không dùng private key hoặc certificate production.

Các private key được tạo trong thư mục lab chỉ để học. Không commit private key, không gửi chúng qua chat/ticket và không mount CA private key vào container. Container chỉ cần server private key tương ứng và CA certificate công khai để xác minh chain. Sau lab, xóa private key và certificate thử nghiệm theo chính sách lưu trữ của bạn.

Nếu dùng Windows, có thể chạy các lệnh Bash trong WSL hoặc Git Bash. Các lệnh PowerShell có thể cần điều chỉnh cú pháp tạo file extension; các cấu hình Nginx và Docker Compose vẫn giữ nguyên.

## 3. Chuẩn bị cấu trúc thư mục

Tạo cấu trúc sau trong thư mục làm việc:

```text
lab/
  compose.yaml
  .gitignore
  certs/
    lab-ca.crt
    lab-ca.key
    app.lab.test.crt
    app.lab.test.key
    app.lab.test.csr
    app.lab.test.ext
    api.internal.test.crt
    api.internal.test.key
    api.internal.test.csr
    api.internal.test.ext
    wrong-ca.crt
    wrong-ca.key
    lab-ca.srl
  edge/
    nginx.conf
    certs/
      server.crt
      server.key
      lab-ca.crt
      wrong-ca.crt
  backend/
    nginx.conf
    certs/
      server.crt
      server.key
```

Các file .key, .csr, .srl và certificate CA phụ dùng cho negative test chỉ thuộc lab. Thêm các mẫu sau vào `lab/.gitignore`:

```gitignore
*.key
*.csr
*.srl
```

Có thể giữ certificate public `lab-ca.crt` và các certificate leaf trong thư mục test nếu nhóm cần tái lập lab, nhưng không đưa private key vào repository. Nếu chính sách yêu cầu không lưu cả certificate thử nghiệm, tạo chúng lại theo bước tiếp theo.

## 4. Tạo CA và hai server certificate có SAN

TLS xác minh hostname dựa trên Subject Alternative Name (SAN). Common Name đơn lẻ không thay thế SAN trong kiểm tra hostname hiện đại. Lab dùng một CA thử nghiệm để ký hai certificate:

- `app.lab.test`: certificate mà client nhìn thấy ở Nginx edge.
- `api.internal.test`: certificate mà Nginx edge nhìn thấy ở upstream.

Cả hai certificate có `serverAuth` vì chúng được dùng cho vai trò TLS server.

### 4.1. Tạo CA thử nghiệm

Từ thư mục project, chạy:

```bash
mkdir -p lab/certs lab/edge lab/backend
umask 077

openssl req -x509 -newkey rsa:3072 -sha256 -nodes \
  -keyout lab/certs/lab-ca.key \
  -out lab/certs/lab-ca.crt \
  -days 365 \
  -subj "/CN=Nginx Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -addext "subjectKeyIdentifier=hash"
```

`lab-ca.key` là private key của CA. Giữ file này ngoài container và chỉ dùng để ký certificate thử nghiệm. `lab-ca.crt` là certificate công khai mà curl/OpenSSL và Nginx sẽ dùng làm trust anchor.

`umask 077` giúp file mới được tạo với quyền hạn chế trên hệ thống Unix. Trên Windows, kiểm tra ACL của thư mục và đảm bảo chỉ tài khoản lab được đọc private key.

### 4.2. Tạo certificate cho Nginx edge

Tạo private key và CSR:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout lab/certs/app.lab.test.key \
  -out lab/certs/app.lab.test.csr \
  -subj "/CN=app.lab.test"
```

Tạo extension file:

```text
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:app.lab.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
```

Lưu nội dung trên vào `lab/certs/app.lab.test.ext`, sau đó ký CSR bằng CA lab:

```bash
openssl x509 -req \
  -in lab/certs/app.lab.test.csr \
  -CA lab/certs/lab-ca.crt \
  -CAkey lab/certs/lab-ca.key \
  -CAcreateserial \
  -out lab/certs/app.lab.test.crt \
  -days 30 \
  -sha256 \
  -extfile lab/certs/app.lab.test.ext
```

Certificate này chỉ hợp lệ cho hostname `app.lab.test`. Nếu client dùng hostname khác, hostname verification phải thất bại.

### 4.3. Tạo certificate cho backend

Tạo key và CSR cho tên nội bộ:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout lab/certs/api.internal.test.key \
  -out lab/certs/api.internal.test.csr \
  -subj "/CN=api.internal.test"
```

Tạo `lab/certs/api.internal.test.ext` với nội dung:

```text
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:api.internal.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
```

Ký certificate:

```bash
openssl x509 -req \
  -in lab/certs/api.internal.test.csr \
  -CA lab/certs/lab-ca.crt \
  -CAkey lab/certs/lab-ca.key \
  -CAcreateserial \
  -out lab/certs/api.internal.test.crt \
  -days 30 \
  -sha256 \
  -extfile lab/certs/api.internal.test.ext
```

Không dùng certificate `app.lab.test` cho backend hoặc ngược lại. Việc dùng hai SAN khác nhau giúp lab chứng minh Nginx gửi đúng SNI và xác minh đúng hostname trên từng chặng.

### 4.4. Tạo CA sai cho bài kiểm tra negative

Tạo một CA độc lập không ký certificate backend:

```bash
openssl req -x509 -newkey rsa:2048 -sha256 -nodes \
  -keyout lab/certs/wrong-ca.key \
  -out lab/certs/wrong-ca.crt \
  -days 30 \
  -subj "/CN=Untrusted Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -addext "subjectKeyIdentifier=hash"
```

CA này chỉ dùng để chứng minh Nginx từ chối upstream khi trust store không chứa CA phát hành certificate backend. Không cài `wrong-ca.crt` vào trust store hệ điều hành và không dùng nó cho kết nối bình thường.

### 4.5. Kiểm tra certificate trước khi chạy Nginx

Xem subject, issuer, thời hạn và SAN:

```bash
openssl x509 -in lab/certs/app.lab.test.crt \
  -noout -subject -issuer -dates -ext subjectAltName

openssl x509 -in lab/certs/api.internal.test.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

Xác minh cả hai certificate bằng CA lab:

```bash
openssl verify -CAfile lab/certs/lab-ca.crt \
  -purpose sslserver -verify_hostname app.lab.test \
  lab/certs/app.lab.test.crt

openssl verify -CAfile lab/certs/lab-ca.crt \
  -purpose sslserver -verify_hostname api.internal.test \
  lab/certs/api.internal.test.crt
```

Expected: cả hai dòng trả về `OK`. Kiểm tra chéo hostname để thấy certificate không được cấp cho tên còn lại:

```bash
openssl verify -CAfile lab/certs/lab-ca.crt \
  -purpose sslserver -verify_hostname api.internal.test \
  lab/certs/app.lab.test.crt
```

Expected: lệnh thất bại vì SAN của certificate edge không chứa `api.internal.test`. Đây là negative test có chủ đích; exit code khác 0 ở bước này là kết quả mong đợi.

### 4.6. Chuẩn bị certificate mount riêng cho từng container

Tạo hai thư mục chỉ chứa đúng các file mà từng Nginx cần đọc. Cách này tránh mount CA private key vào container:

```bash
mkdir -p lab/edge/certs lab/backend/certs

cp lab/certs/app.lab.test.crt lab/edge/certs/server.crt
cp lab/certs/app.lab.test.key lab/edge/certs/server.key
cp lab/certs/lab-ca.crt lab/edge/certs/lab-ca.crt
cp lab/certs/wrong-ca.crt lab/edge/certs/wrong-ca.crt

cp lab/certs/api.internal.test.crt lab/backend/certs/server.crt
cp lab/certs/api.internal.test.key lab/backend/certs/server.key
```

Edge nhận certificate/key public-facing, CA certificate để xác minh upstream và CA sai dành cho negative test. Backend chỉ nhận certificate/key của chính nó. Nếu tạo lại certificate, copy lại các file tương ứng trước khi khởi động Compose.
## 5. Cấu hình backend HTTPS

Backend là một Nginx độc lập, lắng nghe HTTPS trên port 8443 trong mạng Compose. Nó dùng certificate api.internal.test đã ký bởi CA lab. Backend cung cấp hai route:

- /healthz: trả text để kiểm tra TLS trực tiếp.
- /api/: trả JSON có hostname và URI backend thực nhận để xác nhận proxy path/header.

Tạo file lab/backend/nginx.conf:

```nginx
events {}

http {
    access_log /dev/stdout;
    error_log /dev/stderr info;

    server {
        listen 8443 ssl;
        server_name api.internal.test;

        ssl_certificate /etc/nginx/certs/server.crt;
        ssl_certificate_key /etc/nginx/certs/server.key;
        ssl_protocols TLSv1.2 TLSv1.3;

        location = /healthz {
            default_type text/plain;
            return 200 "backend TLS OK";
        }

        location /api/ {
            default_type application/json;
            return 200 '{"backend":"https","host":"$host","uri":"$request_uri","forwarded_proto":"$http_x_forwarded_proto"}';
        }

        location / {
            return 404;
        }
    }
}
```

Lưu ý:

- Backend chỉ mở TLS port 8443 trong mạng Compose; cổng host 18443 được publish ở bước Compose và chỉ bind loopback để kiểm tra trực tiếp.
- server_name mô tả hostname nội bộ mà Nginx edge sẽ gửi trong SNI và Host header.
- Backend dùng certificate có SAN api.internal.test; nếu edge gửi SNI hoặc verify name khác, request proxy sẽ thất bại khi xác minh.
- Route /api/ phản hồi lại $request_uri để ta nhìn thấy prefix và query string mà backend thực nhận.

## 6. Cấu hình Nginx edge kết thúc TLS và xác minh upstream

Edge có hai listener:

- HTTP port 80: chuyển hướng client sang HTTPS port host 18444 của lab.
- HTTPS port 443: dùng certificate app.lab.test, sau đó proxy /api/ tới backend bằng HTTPS.

Tạo file lab/edge/nginx.conf:

```nginx
events {}

http {
    log_format tls_lab
        '$time_iso8601 client=$remote_addr host=$host '
        'server=$server_name request="$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time"';

    access_log /dev/stdout tls_lab;
    error_log /dev/stderr info;

    upstream backend_tls {
        server backend:8443;
        keepalive 8;
    }

    server {
        listen 80;
        server_name app.lab.test;

        return 301 https://$host:18444$request_uri;
    }

    server {
        listen 443 ssl;
        server_name app.lab.test;

        ssl_certificate /etc/nginx/certs/server.crt;
        ssl_certificate_key /etc/nginx/certs/server.key;
        ssl_protocols TLSv1.2 TLSv1.3;
        ssl_session_cache shared:TLS:10m;
        ssl_session_timeout 10m;

        location = /healthz {
            default_type text/plain;
            return 200 "edge TLS OK";
        }

        location /api/ {
            proxy_pass https://backend_tls;
            proxy_http_version 1.1;
            proxy_set_header Host api.internal.test;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto https;
            proxy_set_header Connection "";

            proxy_ssl_server_name on;
            proxy_ssl_name api.internal.test;
            proxy_ssl_verify on;
            proxy_ssl_verify_depth 2;
            proxy_ssl_trusted_certificate /etc/nginx/certs/lab-ca.crt;
            proxy_ssl_protocols TLSv1.2 TLSv1.3;
        }

        location / {
            return 404;
        }
    }
}
```

Các directive TLS upstream có ý nghĩa:

| Directive | Vai trò |
|---|---|
| proxy_ssl_server_name on | Gửi SNI trong TLS handshake tới upstream |
| proxy_ssl_name api.internal.test | Chọn hostname dùng cho SNI và xác minh certificate |
| proxy_ssl_verify on | Bắt buộc xác minh certificate upstream |
| proxy_ssl_verify_depth 2 | Giới hạn độ sâu chain được xác minh |
| proxy_ssl_trusted_certificate | CA bundle mà Nginx tin cậy khi xác minh upstream |
| proxy_ssl_protocols | Giới hạn TLS version được phép khi kết nối upstream |

proxy_ssl_server_name và proxy_ssl_verify mặc định đều tắt trong Nginx. Cần bật rõ ràng khi backend dùng certificate cần xác minh. proxy_pass https://backend_tls chỉ chọn TLS làm transport; nó không tự bảo đảm hostname và CA của upstream đã được xác minh.

Trong ví dụ, proxy_pass không có URI phía sau hostname nên URI /api/... được giữ lại khi gửi tới backend. proxy_set_header Host api.internal.test đặt HTTP Host theo virtual host nội bộ. SNI và HTTP Host là hai giá trị riêng: proxy_ssl_name điều khiển tên TLS, còn proxy_set_header Host điều khiển HTTP request.

## 7. Khai báo Docker Compose

Tạo lab/compose.yaml:

```yaml
services:
  backend:
    image: nginx:1.28.0-alpine
    volumes:
      - ./backend/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./backend/certs:/etc/nginx/certs:ro
    ports:
      - "127.0.0.1:18443:8443"
    networks:
      - tls-lab

  edge:
    image: nginx:1.28.0-alpine
    depends_on:
      - backend
    volumes:
      - ./edge/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./edge/certs:/etc/nginx/certs:ro
    ports:
      - "127.0.0.1:18080:80"
      - "127.0.0.1:18444:443"
    networks:
      - tls-lab

networks:
  tls-lab:
    driver: bridge
```

Giải thích:

- Hai container dùng cùng image tag để có phiên bản Nginx nhất quán trong lab. Khi áp dụng vào dự án, thay bằng phiên bản được tổ chức hỗ trợ và pin image digest nếu cần tái lập tuyệt đối.
- Compose tạo DNS nội bộ; service backend được phân giải thành địa chỉ container trong network tls-lab.
- Edge kết nối backend:8443, không kết nối tới host port 18443.
- Host port chỉ bind vào 127.0.0.1, không mở listener lab ra interface mạng bên ngoài.
- Các mount cấu hình, certificate và key đều read-only.
- Chỉ CA certificate được mount vào edge để xác minh backend. CA private key vẫn ở máy lab.

Nếu port 18080, 18443 hoặc 18444 đã được dùng, chọn port loopback khác và sửa đồng bộ Compose, redirect URL cùng các lệnh kiểm tra. Không bỏ 127.0.0.1 khỏi port mapping trong bài lab dùng chung mạng.
## 8. Khởi động lab và kiểm tra cấu hình

Chạy các lệnh từ thư mục gốc chứa thư mục lab. Compose giải quyết các đường dẫn volume tương đối theo vị trí của file compose.yaml.

### 8.1. Kiểm tra file Compose và khởi động

```bash
docker compose -f lab/compose.yaml config
docker compose -f lab/compose.yaml up -d
docker compose -f lab/compose.yaml ps
```

Expected: hai service backend và edge ở trạng thái running. Nếu image chưa có trên máy, Docker sẽ tải image từ registry. Kiểm tra port 18080, 18443 và 18444 chưa bị tiến trình khác sử dụng.

Xem log khởi động:

```bash
docker compose -f lab/compose.yaml logs --tail=50 backend edge
```

Nếu container restart hoặc thoát, kiểm tra lỗi cấu hình, certificate path và quyền đọc file trước khi gửi request.

### 8.2. Chạy nginx -t trong cả hai container

```bash
docker compose -f lab/compose.yaml exec backend nginx -t
docker compose -f lab/compose.yaml exec edge nginx -t
```

Expected: cả hai lệnh báo syntax is ok và test is successful. Nếu gặp lỗi certificate, kiểm tra certificate/key đã được tạo, đường dẫn mount và quyền đọc. Nếu edge báo host not found in upstream, xác nhận backend service đang nằm trong cùng network Compose và tên upstream là backend.

Có thể xem cấu hình đã nạp trong container:

```bash
docker compose -f lab/compose.yaml exec edge nginx -T
```

Chỉ dùng đầu ra này trong lab riêng. Không đưa nguyên output nginx -T của production vào log công khai vì cấu hình có thể chứa thông tin nội bộ hoặc secret.

## 9. Kiểm tra HTTPS ở phía client

Ở chặng client → edge, client kết nối tới host port 18444 nhưng vẫn phải dùng hostname app.lab.test trong URL để gửi đúng SNI và kiểm tra SAN. Tùy chọn --resolve ánh xạ hostname/port tới loopback mà không thay hostname trong URL.

### 9.1. Kiểm tra TLS handshake bằng OpenSSL

```bash
openssl s_client \
  -connect 127.0.0.1:18444 \
  -servername app.lab.test \
  -verify_hostname app.lab.test \
  -verify 5 \
  -verify_return_error \
  -CAfile lab/certs/lab-ca.crt \
  -alpn http/1.1 \
  </dev/null
```

Kiểm tra các điểm:

- Handshake hoàn tất, không có certificate verify error.
- Certificate subject/SAN có app.lab.test.
- Verify return code là 0 (ok).
- TLS version và cipher nằm trong policy lab.
- ALPN chọn http/1.1 nếu client và server đã thương lượng giao thức này.

Nếu lệnh thất bại, xác minh listener edge, SNI, certificate chain và CA file. Không bỏ --verify_return_error hoặc thay bằng tùy chọn bỏ qua xác thực để che lỗi.

### 9.2. Gửi request HTTPS tới health endpoint của edge

```bash
curl -i --verbose \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  https://app.lab.test:18444/healthz
```

Expected:

- TLS certificate được xác minh thành công.
- HTTP status 200.
- Body là edge TLS OK.

Endpoint này được xử lý ngay tại Nginx edge; nó xác nhận TLS phía client và route local, chưa kiểm tra kết nối tới upstream.

### 9.3. Kiểm tra HTTP redirect sang HTTPS

```bash
curl -i \
  --resolve app.lab.test:18080:127.0.0.1 \
  http://app.lab.test:18080/api/healthz
```

Expected: status 301 và Location trỏ tới https://app.lab.test:18444/api/healthz.

Kiểm tra cả chuỗi redirect:

```bash
curl -i -L \
  --resolve app.lab.test:18080:127.0.0.1 \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  http://app.lab.test:18080/api/healthz
```

Expected: curl theo redirect tới edge HTTPS, xác minh certificate và nhận response API từ backend. Giới hạn redirect trong môi trường thật nếu cần phát hiện redirect loop.

## 10. Kiểm tra TLS phía upstream

Ở chặng Nginx edge → backend, Nginx kết nối tới backend:8443 trên mạng Compose. Hostname xác minh là api.internal.test, khác hostname public mà client sử dụng.

### 10.1. Kiểm tra backend trực tiếp từ máy lab

Backend port 18443 chỉ publish trên loopback. Dùng hostname nội bộ trong URL và ánh xạ tới loopback:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername api.internal.test \
  -verify_hostname api.internal.test \
  -verify 5 \
  -verify_return_error \
  -CAfile lab/certs/lab-ca.crt \
  </dev/null
```

Expected: certificate backend có SAN api.internal.test và Verify return code là 0 (ok).

Có thể gửi HTTP request trực tiếp tới backend qua TLS:

```bash
curl -i \
  --resolve api.internal.test:18443:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  https://api.internal.test:18443/api/healthz
```

Expected: HTTP 200 và JSON cho biết backend là https. Đây là phép thử độc lập tới backend; nó chưa chứng minh edge đã kết nối tới backend.

### 10.2. Gửi request qua edge để kiểm tra cả hai chặng

```bash
curl -i --verbose \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  'https://app.lab.test:18444/api/healthz?source=client'
```

Expected: HTTP 200 và JSON tương tự:

```json
{
  "backend": "https",
  "host": "api.internal.test",
  "uri": "/api/healthz?source=client",
  "forwarded_proto": "https"
}
```

Response chứng minh request đã đi qua edge và backend trả về. Các trường host, uri và forwarded_proto giúp xác nhận Host header, path/query và scheme được chuyển tới backend. Kết hợp kết quả này với cấu hình proxy_ssl_* đã bật xác minh và log Nginx để kiểm tra chính sách TLS upstream.

### 10.3. Đọc log của hai Nginx

```bash
docker compose -f lab/compose.yaml logs --tail=100 edge
docker compose -f lab/compose.yaml logs --tail=100 backend
```

Ở edge, access log có upstream address, upstream status và thời gian phản hồi. Ở backend, access log cho biết request URI và Host mà backend nhận. Nếu client nhận 502, kiểm tra error log của edge để phân biệt DNS/connect timeout với lỗi TLS certificate verification.
## 11. Negative test: chứng minh Nginx từ chối upstream không đáng tin cậy

Một request thành công cho thấy đường đi hoạt động, nhưng để chứng minh Nginx thực sự xác minh upstream, hãy thay trust CA hoặc hostname trong một lần thử có kiểm soát. Mỗi lần chỉ thay một giá trị, sau đó khôi phục ngay.

### 11.1. Thử với CA không tin cậy

Mở lab/edge/nginx.conf và đổi:

```nginx
proxy_ssl_trusted_certificate /etc/nginx/certs/lab-ca.crt;
```

thành:

```nginx
proxy_ssl_trusted_certificate /etc/nginx/certs/wrong-ca.crt;
```

CA sai đã được mount vào edge trong Compose. Kiểm tra cấu hình rồi restart edge để mọi worker dùng trust store mới:

```bash
docker compose -f lab/compose.yaml exec edge nginx -t
docker compose -f lab/compose.yaml restart edge
```

Gửi lại request API:

```bash
curl -i \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  https://app.lab.test:18444/api/healthz
```

Expected: client vẫn xác minh thành công certificate edge, nhưng Nginx edge không tin certificate backend nên trả HTTP 502 Bad Gateway. Xem log:

```bash
docker compose -f lab/compose.yaml logs --tail=80 edge
```

Error log cần có thông báo liên quan đến upstream SSL certificate verification, chẳng hạn unable to get local issuer certificate. Câu chữ và mã verify có thể khác theo phiên bản OpenSSL/Nginx.

Khôi phục CA đúng trong lab/edge/nginx.conf:

```nginx
proxy_ssl_trusted_certificate /etc/nginx/certs/lab-ca.crt;
```

Chạy nginx -t, restart edge và gửi lại request. Restart loại bỏ các kết nối upstream keepalive cũ, giúp negative test dùng cấu hình trust mới một cách xác định. Expected trở về HTTP 200. Không giữ wrong-ca.crt làm trust store trong cấu hình cuối.

### 11.2. Thử với hostname upstream không khớp

Giữ CA đúng, đổi:

```nginx
proxy_ssl_name api.internal.test;
```

thành:

```nginx
proxy_ssl_name wrong.internal.test;
```

Kiểm tra cấu hình, restart edge và gọi API lại:

```bash
docker compose -f lab/compose.yaml exec edge nginx -t
docker compose -f lab/compose.yaml restart edge

curl -i \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  https://app.lab.test:18444/api/healthz

docker compose -f lab/compose.yaml logs --tail=80 edge
```

Expected: HTTP 502 và error log chỉ ra certificate backend không khớp hostname wrong.internal.test. Certificate backend có SAN api.internal.test, do đó xác minh hostname phải thất bại.

Khôi phục giá trị đúng:

```nginx
proxy_ssl_name api.internal.test;
```

Chạy nginx -t, restart edge và xác nhận request API trả 200. Hai negative test chứng minh Nginx kiểm tra cả chain trust lẫn tên certificate của upstream.

### 11.3. Kiểm tra client có từ chối certificate edge sai CA

Phía client cũng phải xác minh certificate edge. Gửi request bằng CA không tin cậy:

```bash
curl -i \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/wrong-ca.crt \
  https://app.lab.test:18444/healthz
```

Expected: curl báo lỗi xác minh certificate, thường là lỗi 60. Đây là lỗi ở chặng client → edge; request chưa tới HTTP handler. Khi dùng CA đúng, cùng request phải trả 200.

## 12. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| curl báo certificate verify failed | Client không tin CA, SAN không khớp hoặc certificate hết hạn | Kiểm tra --cacert, SAN, dates và openssl s_client |
| Client nhận 502 khi gọi API | Edge không kết nối được backend hoặc TLS upstream thất bại | Xem error log edge và upstream status |
| unable to get local issuer certificate | CA bundle của Nginx thiếu CA phát hành backend | Kiểm tra proxy_ssl_trusted_certificate và certificate chain |
| Certificate không khớp hostname upstream | proxy_ssl_name sai hoặc SAN backend không chứa hostname | Kiểm tra SNI, SAN và proxy_ssl_name |
| host not found in upstream | Service DNS không có trong Compose network hoặc container backend chưa được tạo | Kiểm tra service name, network và trạng thái Compose |
| connect() failed (111: Connection refused) | Backend không listen đúng port hoặc service chưa sẵn sàng | Kiểm tra backend log và listen 8443 ssl |
| Nginx không khởi động vì certificate/key | File mount sai, file không tồn tại hoặc key/certificate không cùng cặp | Kiểm tra Compose volume, nginx -t, certificate/key pair |
| Request /api/... trả 404 | URI backend nhận khác route ứng dụng mong đợi | Xem JSON URI từ backend và proxy_pass |
| HTTP redirect sang sai port | Redirect URL không phản ánh host port của lab | Kiểm tra return 301 và port mapping |
| Edge chạy nhưng không thấy log upstream | Request vào route local hoặc không khớp /api/ | Kiểm tra path và access log |

### 12.1. Cách đọc log theo từng chặng

- Nếu curl không hoàn tất TCP connect tới 127.0.0.1:18444, kiểm tra port mapping và listener edge.
- Nếu TCP connect được nhưng certificate verify thất bại, kiểm tra certificate edge, CA và hostname public.
- Nếu TLS client thành công nhưng API trả 502, kiểm tra kết nối edge → backend, SNI, hostname verification và CA upstream.
- Nếu API trả 404 từ backend, kiểm tra URI/Host mà backend phản hồi trong JSON và log backend.
- Nếu request trả 200 nhưng không có upstream address, có thể bạn đang gọi /healthz của edge thay vì /api/...

nginx -t kiểm tra cú pháp và khả năng mở file cấu hình/certificate, nhưng không thực hiện handshake tới upstream. Chỉ request runtime mới kiểm tra được kết nối TLS upstream và xác minh certificate ở thời điểm giao tiếp.

## 13. Hoàn tất và dọn lab

Trước khi kết thúc, khôi phục các giá trị đúng trong edge config:

- proxy_ssl_server_name on;
- proxy_ssl_name api.internal.test;
- proxy_ssl_verify on;
- proxy_ssl_trusted_certificate /etc/nginx/certs/lab-ca.crt;
- proxy_pass https://backend_tls;

Kiểm tra và reload lần cuối:

```bash
docker compose -f lab/compose.yaml exec edge nginx -t
docker compose -f lab/compose.yaml exec backend nginx -t
docker compose -f lab/compose.yaml exec edge nginx -s reload
```

Gửi lại request cuối:

```bash
curl -i \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  https://app.lab.test:18444/api/healthz
```

Expected: HTTP 200 từ backend qua HTTPS. Sau đó dừng container:

```bash
docker compose -f lab/compose.yaml down --remove-orphans
```

Nếu không cần giữ lại lab, xóa thư mục lab sau khi đã xác nhận không còn file cần dùng. Nếu muốn tái sử dụng, giữ cấu hình và certificate public, nhưng xóa private key/CSR theo chính sách của bạn. Không xóa file ngoài thư mục lab.
## 14. Tiêu chí hoàn thành và câu hỏi tự kiểm tra

### 14.1. Kết quả cần đạt

| Hạng mục | Kết quả mong đợi |
|---|---|
| CA và certificate | CA lab ký được hai certificate có SAN riêng |
| Certificate edge | SAN chứa app.lab.test và verify thành công |
| Certificate backend | SAN chứa api.internal.test và verify thành công |
| Edge listener | HTTPS hoạt động trên host port 18444 |
| Backend listener | HTTPS hoạt động trên container port 8443 |
| Client → edge | curl xác minh CA, hostname và nhận HTTP 200 |
| Edge → backend | Nginx gửi SNI api.internal.test và xác minh bằng lab CA |
| Proxy route | Backend nhận đúng Host, URI/query và X-Forwarded-Proto |
| Wrong CA | Upstream request trả 502 và error log có verify error |
| Wrong hostname | Upstream request trả 502 vì certificate name mismatch |
| Recovery | Khôi phục CA/name đúng thì request trả HTTP 200 |
| Cleanup | Container dừng; private key được bảo vệ hoặc xóa theo policy |

### 14.2. Câu hỏi tự kiểm tra

1. **Hai TLS session:** Vì sao client xác minh certificate edge không chứng minh Nginx xác minh certificate backend?  
   **Đáp án:** Đây là hai TLS handshake độc lập. Client chỉ xác minh certificate của edge; Nginx phải cấu hình trust CA, SNI, hostname và verify riêng cho upstream.

2. **SAN:** Vì sao certificate backend cần SAN api.internal.test?  
   **Đáp án:** Nginx dùng hostname này làm proxy_ssl_name để xác minh certificate. Common Name đơn lẻ không thay thế SAN trong hostname verification hiện đại.

3. **SNI:** Directive nào bật SNI khi Nginx kết nối upstream?  
   **Đáp án:** proxy_ssl_server_name on; và proxy_ssl_name chỉ định tên gửi trong SNI.

4. **Trust store:** proxy_ssl_trusted_certificate có tác dụng gì?  
   **Đáp án:** Chỉ định CA bundle mà Nginx dùng để xác minh certificate upstream.

5. **Verify:** Vì sao phải đặt proxy_ssl_verify on;?  
   **Đáp án:** Vì mặc định Nginx không xác minh certificate peer của HTTPS upstream. Nếu không bật, kết nối TLS có thể mã hóa nhưng không xác thực được danh tính backend.

6. **HTTP Host:** proxy_ssl_name và proxy_set_header Host khác nhau thế nào?  
   **Đáp án:** proxy_ssl_name điều khiển hostname TLS/SNI và kiểm tra certificate; proxy_set_header Host điều khiển HTTP Host header gửi tới ứng dụng.

7. **502:** Khi wrong-ca.crt được dùng làm trust store, vì sao client vẫn có thể xác minh certificate edge nhưng API trả 502?  
   **Đáp án:** TLS client → edge vẫn dùng lab-ca.crt hợp lệ. Lỗi nằm ở TLS edge → backend vì edge không tin CA phát hành certificate backend.

8. **nginx -t:** Vì sao nginx -t thành công chưa chứng minh upstream TLS hoạt động?  
   **Đáp án:** Lệnh chỉ kiểm tra cấu hình và file tham chiếu, không thực hiện TLS handshake tới backend. Cần request runtime.

9. **Hostname:** Nếu CA đúng nhưng proxy_ssl_name sai, điều gì xảy ra?  
   **Đáp án:** Chain có thể tin cậy nhưng hostname verification thất bại; Nginx từ chối upstream và trả 502 cho request được proxy.

10. **Bảo mật:** Vì sao CA private key không được mount vào container?  
    **Đáp án:** Nginx chỉ cần CA certificate công khai để xác minh. CA private key chỉ cần khi ký certificate; đưa vào container làm tăng phạm vi có thể bị lộ.

### 14.3. Checklist trước khi kết thúc

- [ ] Hai certificate leaf có SAN riêng cho public hostname và upstream hostname.
- [ ] Certificate edge và backend được ký bởi CA lab và verify thành công.
- [ ] Client dùng đúng SNI, hostname và CA khi kết nối edge.
- [ ] Edge dùng proxy_ssl_server_name on và proxy_ssl_name đúng.
- [ ] Edge bật proxy_ssl_verify on và nạp đúng CA bundle.
- [ ] Backend chỉ được gọi qua service name/port trong mạng Compose.
- [ ] HTTP redirect trỏ tới đúng HTTPS host port của lab.
- [ ] Request qua edge tới backend giữ đúng URI/query và Host theo thiết kế.
- [ ] Wrong CA tạo lỗi xác minh upstream và được khôi phục sau negative test.
- [ ] Wrong hostname tạo lỗi hostname verification và được khôi phục.
- [ ] Client cũng từ chối certificate edge nếu dùng CA sai.
- [ ] Nginx config test thành công trước reload.
- [ ] Access/error log được dùng để phân biệt client TLS với upstream TLS.
- [ ] Port mapping chỉ bind loopback trong lab.
- [ ] CA private key và server private key không được commit hoặc chia sẻ.
- [ ] Container được dừng và file lab được xử lý theo retention policy.

Tài liệu tham khảo chính thức:

- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_pass, proxy_ssl_server_name, proxy_ssl_name, proxy_ssl_verify và proxy_ssl_trusted_certificate.
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS listener, certificate và private key.
- [OpenSSL — req](https://docs.openssl.org/3.0/man1/openssl-req/): tạo private key, CSR và certificate tự ký.
- [OpenSSL — x509](https://docs.openssl.org/3.0/man1/openssl-x509/): ký CSR và xem certificate.
- [OpenSSL — verify](https://docs.openssl.org/3.0/man1/openssl-verification-options/): chain validation, purpose và hostname verification.
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): kiểm tra TLS handshake, SNI và certificate.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): DNS service name và mạng giữa container.

**Ghi nhớ:** HTTPS ở phía client và TLS tới upstream là hai phiên độc lập. Cấu hình reverse proxy an toàn cần xác minh certificate edge ở client, đồng thời bật SNI, hostname verification và CA trust ở Nginx khi kết nối backend. Hãy kiểm tra cả trường hợp thành công lẫn CA/hostname sai để chứng minh chính sách xác minh đang thực sự được áp dụng.
