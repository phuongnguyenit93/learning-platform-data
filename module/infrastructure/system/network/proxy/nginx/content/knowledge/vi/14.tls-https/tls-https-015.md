# Xác thực hai chiều TLS giữa Nginx và upstream

## 1. Bài toán: Nginx và backend phải xác thực lẫn nhau

Trong chương **TLS và HTTPS** của module **NETWORK_PROXY_NGINX**, Nginx thường kết thúc HTTPS từ trình duyệt hoặc ứng dụng khách rồi chuyển request đến backend bằng `proxy_pass`. Nếu Nginx gọi backend qua HTTPS, ta có một **kết nối TLS thứ hai**, độc lập với kết nối giữa client và Nginx.

Với **mutual TLS (mTLS)** trên đoạn **Nginx → upstream**, không chỉ Nginx kiểm tra chứng thư máy chủ backend mà **backend cũng yêu cầu và xác minh chứng thư client do Nginx xuất trình**.

```text
    Client / trình duyệt
             |
             | HTTPS (có thể chỉ xác thực Nginx)
             v
    +------------------+
    |      NGINX       |
    | TLS server       | <-- ssl_certificate / ssl_certificate_key
    | HTTP reverse     |
    | proxy + TLS      |
    | client           | --> proxy_ssl_certificate / proxy_ssl_certificate_key
    +------------------+
             |
             | HTTPS + mutual TLS
             |  1. Backend gửi server certificate
             |  2. Nginx xác minh server certificate
             |  3. Nginx gửi client certificate
             |  4. Backend xác minh client certificate
             v
    +------------------+
    | HTTPS upstream   |
    | TLS server       |
    | requestCert=true |
    +------------------+
```

Mục tiêu trực tiếp là trả lời: **cấu hình như thế nào để backend chỉ nhận kết nối TLS từ Nginx có chứng thư phù hợp, còn Nginx không kết nối tới một backend giả mạo?**

Sau bài học, người học có thể:

1. Phân biệt HTTPS một chiều, mTLS và các vai trò TLS client/server trên hai hop.
2. Chọn đúng `proxy_pass https://...`, `proxy_ssl_certificate`, `proxy_ssl_certificate_key`, `proxy_ssl_trusted_certificate` và `proxy_ssl_verify on`.
3. Hiểu việc xác minh **danh tính backend** qua CA/SAN và `proxy_ssl_name`, cùng tác dụng của `proxy_ssl_server_name on`.
4. Cấu hình backend **yêu cầu client certificate**, xác minh CA cấp chứng thư client và áp dụng chính sách định danh.
5. Tự tạo lab với hai CA riêng, Nginx làm TLS client và Node.js làm HTTPS backend.
6. Kiểm thử các trường hợp đúng chứng thư, thiếu chứng thư client, sai CA, sai hostname và ngắt kết nối.
7. Xây dựng checklist bảo vệ khóa riêng, cấp phát/gia hạn/thu hồi chứng thư và quan sát lỗi TLS upstream.

Chủ đề nằm trong phạm vi thực hành web server, virtual host, `location`, upstream/cân bằng tải và TLS/HTTPS của module. mTLS có thể phối hợp với cache, WebSocket, gRPC, giới hạn truy cập, giới hạn lưu lượng và logging, nhưng **mTLS không thay thế ủy quyền nghiệp vụ hay giám sát hệ thống**.

## 2. Hai chiều xác thực diễn ra ở đâu?

### 2.1. HTTPS một chiều so với mTLS

Một kết nối TLS thông dụng có các bước:

```text
Nginx (TLS client)                         Backend (TLS server)
      |                                             |
      | ---------- ClientHello, SNI -------------> |
      | <--------- ServerHello, certificate ------- |
      | -- Kiểm tra CA, SAN, hạn dùng, chuỗi ------ |
      | ---- Hoàn tất handshake và HTTP request --> |
```

Nginx kiểm tra **server certificate** khi `proxy_ssl_verify on;` đã được thiết lập và có CA tin cậy. Nếu bỏ qua bước xác minh, kênh vẫn có thể được mã hóa nhưng danh tính backend không được xác thực đúng mức.

Với **mTLS**, backend còn yêu cầu chứng thư client, và Nginx phải chứng minh mình sở hữu private key tương ứng:

```text
Nginx (TLS client)                           Backend (TLS server)
      |                                               |
      |  ClientHello + SNI --------------------------> |
      | <------ ServerHello + server certificate ----- |
      | <------ CertificateRequest (yêu cầu client) - |
      |  Client certificate + proof of private key -->|
      | <-------- Kiểm tra client CA và identity ----- |
      |  Hoàn tất TLS, sau đó trao đổi HTTP           |
```

Đây là sơ đồ khái niệm: thứ tự và thông điệp TLS thực tế phụ thuộc TLS 1.2 hay TLS 1.3. Không dùng sơ đồ này để suy luận từng frame trên mạng.

| Thuộc tính | HTTPS không xác thực client certificate | HTTPS mTLS |
| --- | --- | --- |
| Backend gửi server certificate | Có | Có |
| Nginx xác minh server certificate | Chỉ khi bật xác minh đúng | Bắt buộc trong cấu hình mTLS an toàn |
| Nginx gửi client certificate | Không bắt buộc | Có, khi backend yêu cầu |
| Backend kiểm tra CA/identity của client | Thường không | Có |
| Backend biết “người dùng cuối” là ai? | Không tự suy ra | **Vẫn không**; client certificate thường định danh Nginx/service |
| Có thay thế HTTP authorization? | Không | Không |

**Hai phía phải cùng được cấu hình.** Chỉ đặt `proxy_ssl_certificate` ở Nginx không làm backend tự yêu cầu hoặc xác minh chứng thư đó. Ngược lại, nếu backend yêu cầu client certificate mà Nginx không gửi chứng thư phù hợp, TLS handshake có thể thất bại.

### 2.2. TLS inbound và TLS outbound là hai phiên khác nhau

Nginx có thể đồng thời đóng hai vai trò:

- **TLS server** khi nhận HTTPS từ client: dùng `listen ... ssl`, `ssl_certificate` và `ssl_certificate_key`.
- **TLS client** khi gọi backend bằng `proxy_pass https://...`: dùng các chỉ thị tiền tố **`proxy_ssl_*`**.

Hai chứng thư và private key thuộc **hai danh tính khác nhau**. Không nên sử dụng cùng một private key cho cả hai vai trò chỉ vì cả hai đều nằm trong tiến trình Nginx.

Nếu bạn muốn **client bên ngoài cũng phải có chứng thư** khi truy cập Nginx, đó là **mTLS inbound**, dùng bộ `ssl_client_certificate` và `ssl_verify_client`. Nó **khác** mTLS upstream của bài này.

## 3. Những chỉ thị Nginx phải dùng

### 3.1. Chuyển tới backend bằng HTTPS

```nginx
location /api/ {
    proxy_pass https://127.0.0.1:3443;
}
```

Tiền tố `https://` kích hoạt TLS cho kết nối từ Nginx tới upstream. Nếu backend thực sự chỉ nói HTTP, Nginx không thể biến backend thành HTTPS server bằng cách đổi scheme; cần cấu hình TLS **trên backend** trước.

Tương tự, một tên nhóm upstream có thể được dùng với HTTPS:

```nginx
upstream secure_api_pool {
    server 10.0.0.11:3443;
    server 10.0.0.12:3443;
}

server {
    listen 127.0.0.1:18096;
    server_name gateway.lab.test;

    location / {
        proxy_pass https://secure_api_pool;
    }
}
```

**Chú ý:** nếu các server có chứng thư chứa một tên DNS chung, cần chỉ định tên đó cho SNI và xác minh hostname bằng `proxy_ssl_name` thay vì mặc nhiên xác minh tên logic `secure_api_pool`. Mỗi peer trong nhóm phải đáp ứng chính sách TLS/certificate tương ứng.

### 3.2. Nginx trình chứng thư client với proxy_ssl_certificate

```nginx
proxy_ssl_certificate     /etc/nginx/mtls-lab/gateway-client.crt;
proxy_ssl_certificate_key /etc/nginx/mtls-lab/gateway-client.key;
```

- `proxy_ssl_certificate`: chứng thư Nginx trình với tư cách **client của upstream** khi backend yêu cầu. Nếu chain client có intermediate, file PEM cần chứa chain thích hợp theo cấu hình.
- `proxy_ssl_certificate_key`: private key tương ứng với chứng thư client.
- Hai file phải tạo thành một cặp. Key cần được bảo vệ nghiêm ngặt và chỉ tiến trình Nginx được phép mới có thể đọc.

**Không nhầm** với:

```nginx
ssl_certificate     /etc/nginx/certs/gateway-server.crt;
ssl_certificate_key /etc/nginx/private/gateway-server.key;
```

Hai dòng `ssl_certificate` nói về chứng thư mà **client ngoài Internet nhận từ Nginx**, không phải chứng thư Nginx gửi cho backend.

### 3.3. Nginx tin cậy CA của backend

```nginx
proxy_ssl_trusted_certificate /etc/nginx/mtls-lab/server-ca.crt;
proxy_ssl_verify on;
proxy_ssl_verify_depth 2;
```

Trong đó:

- `proxy_ssl_trusted_certificate`: file CA certificate(s) Nginx dùng để xác minh chứng thư **server upstream**.
- `proxy_ssl_verify on;`: bật xác minh chứng thư backend. **Mặc định của chỉ thị này là `off`**, nên việc cấu hình HTTPS upstream **chưa đủ** để khẳng định Nginx xác thực backend.
- `proxy_ssl_verify_depth 2;`: điều chỉnh độ sâu tối đa của chuỗi chứng thư được xác minh; chọn theo PKI thật thay vì tăng không giới hạn.

**Không** đặt chứng thư client của Nginx vào `proxy_ssl_trusted_certificate` rồi nghĩ nó là danh sách client được backend tin cậy. Backend phải có **trust store riêng** chứa CA cấp client certificate.

### 3.4. Tên TLS: proxy_ssl_name và proxy_ssl_server_name

```nginx
proxy_ssl_server_name on;
proxy_ssl_name backend.lab.test;
```

- `proxy_ssl_server_name on;`: cho phép Nginx gửi **SNI** tới upstream trong TLS ClientHello. Mặc định thông dụng của chỉ thị này là **off**.
- `proxy_ssl_name backend.lab.test;`: chỉ định tên dùng để **xác minh server certificate** và tên SNI khi SNI được bật.
- Mặc định, tên SSL có thể dựa trên `$proxy_host`, tức host trong `proxy_pass`. Nếu proxy tới IP literal hoặc tên group mà certificate chỉ hợp lệ cho một tên DNS, hãy chỉ định tên chuẩn một cách tường minh.

Ví dụ backend lắng nghe `127.0.0.1:3443` nhưng chứng thư có SAN `DNS:backend.lab.test`:

```nginx
location / {
    proxy_pass https://127.0.0.1:3443;
    proxy_ssl_server_name on;
    proxy_ssl_name backend.lab.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/mtls-lab/server-ca.crt;
}
```

Nếu bỏ `proxy_ssl_name` trong ví dụ, việc xác minh mặc định theo địa chỉ `127.0.0.1` có thể không khớp SAN chỉ chứa `backend.lab.test`, dẫn đến lỗi TLS. **HTTP `Host` không thay thế kiểm tra tên TLS.**

```nginx
proxy_set_header Host backend.lab.test;
```

Dòng này chỉ đặt **HTTP Host header gửi tới backend sau khi TLS handshake thành công**. Nó không tự đổi SNI hoặc tên được xác minh trong server certificate.

### 3.5. Timeout, phiên bản TLS và session reuse

Những chỉ thị có thể liên quan:

```nginx
proxy_connect_timeout 3s;
proxy_read_timeout 30s;
proxy_ssl_protocols TLSv1.2 TLSv1.3;
proxy_ssl_session_reuse on;
```

- `proxy_connect_timeout`: thời gian thiết lập kết nối tới upstream.
- `proxy_read_timeout`: khoảng chờ giữa các lần đọc response; không phải thời gian sống tối đa của mọi response.
- `proxy_ssl_protocols`: phiên bản TLS được phép cho kết nối Nginx → backend; cần tương thích Nginx/OpenSSL và backend.
- `proxy_ssl_session_reuse`: cho phép dùng lại TLS session khi thích hợp, giảm chi phí handshake; không phải thay thế cơ chế xác minh danh tính.

Không cài một danh sách cipher tùy ý nếu chưa hiểu build của TLS library. Với ứng dụng cần WebSocket hoặc gRPC, còn có những yêu cầu riêng về Upgrade/HTTP/2 và các module tương ứng; mTLS chỉ là một lớp xác thực kênh.

## 4. Bốn loại chứng thư/khóa trong một mô hình mTLS chuẩn

Lab sẽ dùng **hai CA khác nhau** để nhấn mạnh hai hướng tin cậy:

```text
                  CHIỀU XÁC THỰC BACKEND
        Server CA (server-ca.crt)
                  |
                  v ký
           upstream.crt
                  |
                  +-- upstream.key ở backend
                  |
        Nginx tin Server CA bằng:
        proxy_ssl_trusted_certificate server-ca.crt
        proxy_ssl_verify on


                  CHIỀU XÁC THỰC NGINX
        Client CA (client-ca.crt)
                  |
                  v ký
        gateway-client.crt
                  |
                  +-- gateway-client.key ở Nginx
                  |
        Backend tin Client CA bằng:
        ca: client-ca.crt
        requestCert: true
        rejectUnauthorized: true
```

| Vật liệu | Ai giữ? | Dùng để làm gì? |
| --- | --- | --- |
| `server-ca.crt` | Nginx | Tin cậy CA ký backend certificate |
| `server-ca.key` | Chỉ bộ phận/công cụ cấp chứng thư trong lab | Ký server cert, **không** cấp cho Nginx hoặc backend production |
| `upstream.crt` | Backend | Trình chứng thư server cho Nginx |
| `upstream.key` | Backend | Chứng minh quyền sở hữu server cert |
| `client-ca.crt` | Backend | Tin cậy CA ký client certificate cho Nginx |
| `client-ca.key` | Chỉ bộ phận/công cụ cấp chứng thư trong lab | Ký client cert, **không** triển khai chung với dịch vụ production |
| `gateway-client.crt` | Nginx | Trình client identity cho backend |
| `gateway-client.key` | Nginx | Chứng minh quyền sở hữu client cert |

Hai CA riêng không phải điều kiện bắt buộc của mTLS: tổ chức có thể dùng một PKI chung có phân vai chứng thư thích hợp. Tuy nhiên, **tách CA** giúp quan sát rõ hai hướng xác thực và có thể hỗ trợ phân tách quyền tin cậy.

### 4.1. Certificate chain và Extended Key Usage

Chứng thư backend phục vụ vai trò TLS server nên thường có:

```text
subjectAltName = DNS:backend.lab.test
extendedKeyUsage = serverAuth
```

Chứng thư Nginx phục vụ vai trò TLS client nên thường có:

```text
extendedKeyUsage = clientAuth
```

Private key phải tương ứng với public key trong certificate. Trong hệ PKI thực, certificate còn có basic constraints, key usage, thời hạn, issuer, serial number và chính sách cấp phát/thu hồi.

Được CA tin cậy **không mặc nhiên** chứng minh ứng dụng đúng danh tính nghiệp vụ. Nếu Client CA cấp nhiều chứng thư, backend cần thêm quy tắc ủy quyền: ví dụ chỉ cho phép service ID cụ thể, URI SAN/SPIFFE ID hoặc tập subject đã được kiểm soát.

### 4.2. Hai chứng thư trong một handshake không tạo end-to-end TLS

Nếu client ngoài kết nối HTTPS đến Nginx và Nginx kết nối mTLS đến backend, có **hai phiên TLS độc lập**. Nginx vẫn có thể đọc và thay đổi HTTP request/response ở giữa. Đây không phải mã hóa đầu-cuối trực tiếp từ trình duyệt tới backend.

Vì vậy các header như `X-Forwarded-For` và `X-Forwarded-Proto` vẫn cần chính sách proxy tin cậy; mTLS của hop backend chỉ xác thực **Nginx/service**, không tự xác thực người dùng cuối.

## 5. Lab khép kín: môi trường và các file cần tạo

Lab minh họa sẽ dùng:

- Nginx nhận **HTTP loopback** tại `127.0.0.1:18096` để tách kiểm chứng TLS upstream khỏi TLS inbound.
- Nginx gọi HTTPS backend tại `127.0.0.1:3443` bằng mTLS.
- HTTPS backend là Node.js, yêu cầu và xác minh client certificate.
- Backend chứng minh danh tính `backend.lab.test`.
- Nginx chứng minh danh tính client `nginx-gateway`.
- Hai root CA **tự ký, chỉ dùng thử nghiệm**; không dùng làm CA production.

```text
curl
  |
  | HTTP 127.0.0.1:18096 (chỉ lab)
  v
Nginx
  |
  | HTTPS mTLS 127.0.0.1:3443
  | SNI + verify name: backend.lab.test
  | Nginx client cert: nginx-gateway
  v
Node.js HTTPS backend
  |
  +-- chỉ chấp nhận client cert do Client CA cấp
  +-- kiểm tra định danh Nginx được cho phép
```

Mục tiêu của lab là chứng minh **mTLS outbound**; HTTP loopback ở đầu vào **không** phải cấu hình production. Ở production, thường cấu hình cả HTTPS phía client, firewall và cơ chế xác thực người dùng phù hợp.

Yêu cầu: Linux có Node.js, OpenSSL hỗ trợ `-addext`, Nginx có HTTP SSL/proxy module và curl. Sử dụng thư mục lab riêng để không chạm file hệ thống sẵn có.

## 6. Tạo hai CA dùng cho hai hướng tin cậy

Trong terminal **trên máy lab**:

```bash
mkdir -p "$HOME/nginx-mtls-lab"
chmod 700 "$HOME/nginx-mtls-lab"
cd "$HOME/nginx-mtls-lab"

openssl version
node --version
nginx -v
```

### 6.1. Server CA: Nginx sẽ tin cậy CA này

```bash
openssl req -x509 -newkey rsa:3072 -sha256 -nodes \
  -days 30 \
  -keyout server-ca.key \
  -out server-ca.crt \
  -subj "/CN=Lab Upstream Server CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

### 6.2. Client CA: backend sẽ tin cậy CA này

```bash
openssl req -x509 -newkey rsa:3072 -sha256 -nodes \
  -days 30 \
  -keyout client-ca.key \
  -out client-ca.crt \
  -subj "/CN=Lab Nginx Client CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

Đây là hai CA gốc tự ký, tồn tại 30 ngày, dùng private key không có passphrase **chỉ trong máy lab**. Phải giữ cả hai CA private key trong vùng quyền hạn chặt chẽ; trong hệ thật, việc cấp chứng thư dùng PKI được quản lý và CA private key không nằm chung với runtime application.

Bảo vệ key:

```bash
chmod 600 server-ca.key client-ca.key
```

Lưu ý: `-nodes` được dùng vì lab cần lệnh tự chạy thuận tiện, **không phải** khuyến nghị lưu CA private key không mã hóa ở production.

## 7. Tạo server certificate cho HTTPS backend

### 7.1. Khóa riêng và CSR cho backend.lab.test

```bash
openssl req -new -newkey rsa:2048 -sha256 -nodes \
  -keyout upstream.key \
  -out upstream.csr \
  -subj "/CN=backend.lab.test"
```

Tạo file extension dành cho chứng thư máy chủ:

```bash
cat > server.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:backend.lab.test
EOF
```

Ký bằng Server CA:

```bash
openssl x509 -req -in upstream.csr \
  -CA server-ca.crt -CAkey server-ca.key -CAcreateserial \
  -out upstream.crt -days 7 -sha256 -extfile server.ext
```

**Chủ ý của lab:** backend chỉ có SAN `DNS:backend.lab.test`, **không có SAN IP `127.0.0.1`**. Điều này giúp thấy rõ vì sao Nginx phải đặt tên TLS đúng khi kết nối qua địa chỉ IP loopback.

Kiểm tra:

```bash
openssl x509 -in upstream.crt \
  -noout -subject -issuer -dates -ext subjectAltName

openssl verify -CAfile server-ca.crt \
  -purpose sslserver upstream.crt
```

Kết quả hợp lệ thường chứa:

```text
upstream.crt: OK
```

`openssl verify` này kiểm tra chain và mục đích chứng thư dựa trên CA đã cho; nó **không thay thế** phép thử Nginx/curl với hostname, SNI và TLS handshake thực.

## 8. Tạo client certificate để Nginx trình với backend

Tạo khóa/CSR:

```bash
openssl req -new -newkey rsa:2048 -sha256 -nodes \
  -keyout gateway-client.key \
  -out gateway-client.csr \
  -subj "/CN=nginx-gateway"
```

Tạo extension:

```bash
cat > client.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=clientAuth
EOF
```

Ký bằng **Client CA**, không phải Server CA:

```bash
openssl x509 -req -in gateway-client.csr \
  -CA client-ca.crt -CAkey client-ca.key -CAcreateserial \
  -out gateway-client.crt -days 7 -sha256 -extfile client.ext
```

Kiểm tra:

```bash
openssl x509 -in gateway-client.crt \
  -noout -subject -issuer -dates -text

openssl verify -CAfile client-ca.crt \
  -purpose sslclient gateway-client.crt
```

Kỳ vọng `gateway-client.crt: OK`.

Kiểm tra private key đúng cặp với cert qua public key digest, **không in private key**:

```bash
openssl x509 -in gateway-client.crt -pubkey -noout |
  openssl pkey -pubin -outform DER |
  openssl dgst -sha256

openssl pkey -in gateway-client.key -pubout -outform DER |
  openssl dgst -sha256
```

Hai hash public key phải giống nhau. Phép thử này không thay thế việc kiểm tra hạn, issuer, CA chain và mục đích `clientAuth`.

Bảo vệ các private key:

```bash
chmod 600 upstream.key gateway-client.key
chmod 600 server-ca.key client-ca.key
```

**Không** công khai `server-ca.key` hoặc `client-ca.key`. Chỉ file chứng thư CA (đuôi `.crt`) là vật liệu tin cậy công khai phù hợp để phân phối trong mô hình này.

## 9. Chạy HTTPS backend bắt buộc có client certificate

Tạo file `backend.js` trong `$HOME/nginx-mtls-lab`:

```javascript
const https = require("node:https");
const fs = require("node:fs");

const server = https.createServer({
  // Danh tính TLS server của backend:
  key: fs.readFileSync("./upstream.key"),
  cert: fs.readFileSync("./upstream.crt"),

  // Những chứng thư client được phép bắt nguồn từ CA này:
  ca: fs.readFileSync("./client-ca.crt"),

  // Yêu cầu client certificate và từ chối khi xác minh thất bại.
  requestCert: true,
  rejectUnauthorized: true,

  minVersion: "TLSv1.2"
}, (req, res) => {
  const tls = req.socket;
  const peer = tls.getPeerCertificate();

  // Lớp ủy quyền thêm: chỉ danh tính gateway được phép.
  // Trong production nên kiểm soát ID mạnh, ví dụ URI SAN/service identity,
  // không mặc nhiên xem mọi cert do Client CA cấp đều có cùng quyền.
  const authorizedClient =
    tls.authorized &&
    peer.subject &&
    peer.subject.CN === "nginx-gateway";

  if (!authorizedClient) {
    res.writeHead(403, { "Content-Type": "text/plain" });
    res.end("client identity not allowed\n");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "application/json; charset=utf-8"
  });
  res.end(JSON.stringify({
    status: "ok",
    backend: "mtls-upstream",
    path: req.url,
    clientIdentity: peer.subject.CN,
    tlsAuthorized: tls.authorized
  }) + "\n");
});

server.on("tlsClientError", (err) => {
  console.error("TLS client error:", err.code || err.message);
});

server.listen(3443, "127.0.0.1", () => {
  console.log("mTLS upstream at 127.0.0.1:3443");
});
```

Khởi động trong terminal tại thư mục lab:

```bash
node backend.js
```

Backend này có hai lớp kiểm tra:

1. Ở TLS handshake, `requestCert: true` yêu cầu client cert và `rejectUnauthorized: true` từ chối cert không được tin cậy theo CA đã nạp.
2. Sau handshake, ứng dụng kiểm tra subject CN đúng `nginx-gateway`. Đây là demo **identity authorization** bổ sung; production nên dùng quy ước danh tính chặt chẽ và cấp phát certificate có kiểm soát.

Chú ý: việc kiểm tra CN trong lab chỉ đủ để minh họa. Khi một CA cấp nhiều chứng thư, muốn xác thực một service cụ thể cần hệ quản lý identity, định dạng SAN/service ID và quy tắc ủy quyền phù hợp. mTLS xác thực certificate, không mặc nhiên xác thực user account bên ngoài.

### 9.1. Test trực tiếp backend khi KHÔNG có client certificate

```bash
curl --noproxy '*' -v \
  --cacert server-ca.crt \
  --resolve 'backend.lab.test:3443:127.0.0.1' \
  'https://backend.lab.test:3443/health'
```

Curl dùng `server-ca.crt` để xác minh backend, gửi SNI `backend.lab.test` nhưng **không gửi client certificate**. Backend yêu cầu mTLS nên kết nối phải bị từ chối ở TLS hoặc không thể hoàn tất response HTTP hợp lệ.

Tùy TLS 1.2/1.3 và phiên bản curl/OpenSSL, lỗi có thể hiển thị dưới dạng TLS alert, socket bị đóng hoặc mã lỗi TLS tương ứng. **Đừng khẳng định luôn phải nhận HTTP 401/403**: client certificate thường bị kiểm tra **trước** khi có HTTP request.

### 9.2. Test trực tiếp backend khi CÓ client certificate hợp lệ

```bash
curl --noproxy '*' -i \
  --cacert server-ca.crt \
  --cert gateway-client.crt \
  --key gateway-client.key \
  --resolve 'backend.lab.test:3443:127.0.0.1' \
  'https://backend.lab.test:3443/health'
```

Kỳ vọng:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{"status":"ok","backend":"mtls-upstream","path":"/health","clientIdentity":"nginx-gateway","tlsAuthorized":true}
```

Như vậy cùng endpoint chỉ trả response khi client có certificate hợp lệ do Client CA ký và ứng dụng chấp nhận danh tính.

**Không** dùng `curl -k` để chứng minh xác thực backend. `-k` bỏ xác minh chứng thư server và làm mất một nửa yêu cầu bảo mật. Lab dùng `--cacert` chính là để kiểm tra phía server.

## 10. Chép đúng vật liệu cần thiết vào vùng Nginx

Đến đây chứng thư và khóa nằm trong `$HOME/nginx-mtls-lab` của người chạy backend. Trong cấu hình Nginx, ta chỉ cần:

- Server CA **public certificate** để xác minh backend.
- Nginx **client certificate** và private key tương ứng.

**Không** chép `server-ca.key`, `client-ca.key` hay `upstream.key` vào thư mục cấu hình Nginx. Trong production, CA signing private keys không nên nằm trên cùng máy runtime.

Trên máy lab:

```bash
sudo install -d -m 700 /etc/nginx/mtls-lab

sudo install -m 644 server-ca.crt \
  /etc/nginx/mtls-lab/server-ca.crt

sudo install -m 644 gateway-client.crt \
  /etc/nginx/mtls-lab/gateway-client.crt

sudo install -m 600 gateway-client.key \
  /etc/nginx/mtls-lab/gateway-client.key
```

Các lệnh này giả định đang ở thư mục `$HOME/nginx-mtls-lab` và Nginx master được khởi chạy với quyền đọc file root-owned. Với Nginx rootless/container, phải sử dụng secret mount hoặc quyền file theo user chạy Nginx; **không mở `chmod 777`** để vượt lỗi quyền.

Xác minh nội dung public certificate:

```bash
openssl x509 -in /etc/nginx/mtls-lab/server-ca.crt \
  -noout -subject -issuer -dates

openssl x509 -in /etc/nginx/mtls-lab/gateway-client.crt \
  -noout -subject -issuer -dates
```

Không hiển thị nội dung private key qua terminal/log.

## 11. Cấu hình Nginx làm TLS client của upstream

Giả sử file `/etc/nginx/conf.d/mtls-upstream-lab.conf` được include **bên trong ngữ cảnh `http { ... }`**. Xác nhận bằng `sudo nginx -T` vì đường dẫn include phụ thuộc bản cài.

Cấu hình đầy đủ:

```nginx
server {
    # Chỉ phục vụ HTTP loopback để tập trung vào TLS outbound.
    listen 127.0.0.1:18096;
    server_name gateway.lab.test;

    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx ok\n";
    }

    location / {
        # 1. Backend thật sự đang lắng nghe HTTPS.
        proxy_pass https://127.0.0.1:3443;
        proxy_http_version 1.1;

        # 2. Tên backend cần khớp SAN và dùng làm SNI.
        proxy_ssl_server_name on;
        proxy_ssl_name backend.lab.test;

        # 3. BẮT BUỘC: xác minh chứng thư server upstream.
        proxy_ssl_trusted_certificate /etc/nginx/mtls-lab/server-ca.crt;
        proxy_ssl_verify on;
        proxy_ssl_verify_depth 2;

        # 4. Xác thực Nginx là client với backend.
        proxy_ssl_certificate     /etc/nginx/mtls-lab/gateway-client.crt;
        proxy_ssl_certificate_key /etc/nginx/mtls-lab/gateway-client.key;

        # 5. Thời gian chờ phù hợp với lab.
        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;

        # HTTP Host không phải SNI, đặt riêng khi cần.
        proxy_set_header Host backend.lab.test;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

**Giải thích từng lớp:**

- `proxy_pass https://127.0.0.1:3443;` kết nối tới backend TLS trên loopback.
- Backend certificate chỉ có SAN `backend.lab.test`, vì vậy `proxy_ssl_name backend.lab.test;` định nghĩa danh tính Nginx xác minh và được gửi làm SNI khi `proxy_ssl_server_name on;`.
- `proxy_ssl_trusted_certificate` chứa **Server CA**, không phải Client CA.
- `proxy_ssl_verify on;` bật xác minh chứng thư server; nếu bỏ dòng này, giá trị mặc định **off** làm phép thử thiếu một chiều xác thực quan trọng.
- `proxy_ssl_certificate` và `proxy_ssl_certificate_key` chứa danh tính TLS client của **Nginx**, được backend yêu cầu.
- `proxy_set_header Host backend.lab.test;` là header HTTP gửi **sau TLS handshake**, phù hợp với backend lab; không thay cho cấu hình SNI.
- `X-Forwarded-Proto $scheme` ở đây có giá trị **http**, vì curl kết nối vào listener HTTP loopback. Không giả mạo rằng client gốc đang dùng HTTPS.

Để triển khai mTLS ở production, listener phía client thường cũng nên là HTTPS với chứng thư server riêng. **Đoạn lab chỉ chứng minh Nginx → backend đã được bảo vệ bằng mTLS**.

### 11.1. Nạp lại cấu hình một cách an toàn

```bash
sudo nginx -t
sudo systemctl reload nginx
```

Nếu không có systemd, dùng phương pháp quản lý dịch vụ tương ứng, ví dụ `sudo nginx -s reload` khi Nginx đang chạy đúng cấu hình/PID.

Nếu `nginx -t` báo lỗi không đọc được `gateway-client.key`, sai cặp certificate/key hoặc file CA không tồn tại, **không reload cấu hình lỗi**. Xử lý vấn đề đường dẫn, quyền và tính hợp lệ trước.

## 12. Kiểm thử qua Nginx: chứng minh mTLS đã hoạt động

### 12.1. Health check ở chính Nginx

```bash
curl --noproxy '*' -i \
  -H 'Host: gateway.lab.test' \
  'http://127.0.0.1:18096/nginx-health'
```

Kỳ vọng HTTP 200, `nginx ok`. Request này không đi tới backend, vì vậy chỉ xác minh listener Nginx hoạt động.

### 12.2. Gọi backend qua Nginx

```bash
curl --noproxy '*' -i \
  -H 'Host: gateway.lab.test' \
  'http://127.0.0.1:18096/health'
```

Kỳ vọng JSON từ backend:

```json
{
  "status": "ok",
  "backend": "mtls-upstream",
  "path": "/health",
  "clientIdentity": "nginx-gateway",
  "tlsAuthorized": true
}
```

Điểm quan trọng: **curl không cần trình client certificate**, vì nó đang gọi Nginx qua HTTP loopback. Chính **Nginx** mới trình client certificate cho backend. Backend cho biết certificate nó nhận/đã ủy quyền thuộc Nginx, không thuộc curl.

Nếu đã chạy thành công phép thử curl trực tiếp backend có `--cert` và phép thử qua Nginx ở đây, bạn có hai bằng chứng độc lập:

1. Backend thực sự yêu cầu certificate khi client kết nối qua TLS.
2. Nginx đã có credential phù hợp để kết nối tới backend.

### 12.3. Không nhầm handshake thành công với HTTP 200

Có thể Nginx xác minh TLS đúng, backend cũng xác minh Nginx đúng nhưng backend trả HTTP 404 vì route không tồn tại. Ngược lại, một lỗi mTLS có thể tạo **502 Bad Gateway** ở Nginx trước khi backend HTTP handler được chạy.

Vì vậy, nên quan sát cả HTTP status, log TLS và tên certificate khi chẩn đoán. Không coi mọi 502 là “backend ứng dụng trả 502”.

## 13. Thực nghiệm lỗi 1: không gửi chứng thư client từ Nginx

**Chỉ thực hiện trên lab.** Trong location đang dùng, tạm bỏ hoặc comment **cả hai** chỉ thị:

```nginx
# proxy_ssl_certificate     /etc/nginx/mtls-lab/gateway-client.crt;
# proxy_ssl_certificate_key /etc/nginx/mtls-lab/gateway-client.key;
```

Giữ nguyên `proxy_ssl_verify on;`, `proxy_ssl_name` và Server CA.

Sau `sudo nginx -t` và reload, gọi lại:

```bash
curl --noproxy '*' -i \
  -H 'Host: gateway.lab.test' \
  'http://127.0.0.1:18096/health'
```

Backend yêu cầu chứng thư client. Nginx không có chứng thư để gửi nên TLS handshake không được backend chấp nhận. Curl thường nhận lỗi 502 từ gateway, còn Nginx error log có thông báo handshake tương ứng.

Thông báo cụ thể phụ thuộc TLS version/OpenSSL/Node, ví dụ alert liên quan chứng thư bị yêu cầu nhưng không có. Nó **không bắt buộc là HTTP 401/403**, bởi lỗi xảy ra **trước khi HTTP handler chạy**.

Khôi phục hai dòng chứng thư client, chạy `nginx -t` rồi reload; phép thử phải trở lại thành công. Không để production hoạt động lâu với mTLS vô hiệu.

## 14. Thực nghiệm lỗi 2: Nginx không tin CA ký backend

**Chỉ trên lab**, thay nhầm CA ở phía Nginx:

```nginx
# SAI: backend cert do Server CA ký, không do Client CA ký.
proxy_ssl_trusted_certificate /etc/nginx/mtls-lab/client-ca.crt;
proxy_ssl_verify on;
```

Để thực hiện phép thử này, nếu cần, copy **public** `client-ca.crt` vào thư mục lab của Nginx bằng lệnh install tương tự mục 10. Không cần copy CA private key.

Khi reload với CA sai rồi gọi `/health`, kết nối TLS tới backend không được Nginx xác minh thành công: certificate backend không tạo được chain tới CA đã cấu hình. Nginx có thể trả 502, error log cho biết lỗi xác minh chứng thư upstream.

Khôi phục:

```nginx
proxy_ssl_trusted_certificate /etc/nginx/mtls-lab/server-ca.crt;
```

**Tuyệt đối không sửa bằng cách để `proxy_ssl_verify off;` trong production.** Điều đó bỏ xác minh danh tính backend và phá một nửa mô hình mTLS mong muốn.

### 14.1. Vì sao dễ nhầm CA?

Mặc dù Server CA và Client CA đều là “CA certificate”, chúng có hai nhiệm vụ:

- Nginx xác minh **server certificate** từ upstream dựa trên **Server CA**.
- Backend xác minh **client certificate** của Nginx dựa trên **Client CA**.

Tên file chứng thư không thể thay đổi chuỗi chữ ký trong certificate. Cần biết trust anchor nào đã ký certificate nào.

## 15. Thực nghiệm lỗi 3: SNI và tên xác minh không khớp

Trong lab, backend chứng minh danh tính `backend.lab.test`. Tạm đổi:

```nginx
proxy_ssl_server_name on;
proxy_ssl_name wrong.lab.test;
proxy_ssl_verify on;
```

Vì SAN của backend certificate không có `wrong.lab.test`, xác minh hostname phải thất bại, dù:

- IP `127.0.0.1:3443` đúng;
- Backend vẫn đang chạy;
- Backend certificate vẫn do Server CA được Nginx tin cậy ký.

Đây là **name mismatch**, khác với **unknown CA**.

Khôi phục:

```nginx
proxy_ssl_name backend.lab.test;
```

Chạy `nginx -t`/reload và xác minh lại HTTP 200.

### 15.1. Nếu chỉ tắt proxy_ssl_server_name thì sao?

```nginx
proxy_ssl_server_name off;
proxy_ssl_name backend.lab.test;
```

Nginx vẫn có thể xác minh certificate theo `proxy_ssl_name`, nhưng không gửi SNI. Với một backend chỉ có **một chứng thư**, TLS **có thể vẫn thành công**. Với backend nhiều virtual host HTTPS, thiếu SNI có thể khiến server chọn **chứng thư mặc định khác**, dẫn đến mismatch hoặc routing sai.

Do đó, không kết luận rằng tắt SNI luôn gây lỗi. Hãy kiểm thử một backend SNI thực sự và kiểm tra chứng thư được trình.

### 15.2. Host header không chữa lỗi SAN

Dòng:

```nginx
proxy_set_header Host backend.lab.test;
```

nằm ở lớp HTTP. Nó **không thể chữa** lỗi TLS hostname mismatch xảy ra trước khi HTTP request được gửi. Sử dụng `proxy_ssl_name` cho tên TLS và `proxy_set_header Host` cho HTTP routing một cách có chủ đích.

## 16. Kiểm chứng chứng thư bằng OpenSSL

### 16.1. Xem chain và tên backend

Có thể kết nối trực tiếp để kiểm tra server certificate:

```bash
openssl s_client \
  -connect 127.0.0.1:3443 \
  -servername backend.lab.test \
  -verify_hostname backend.lab.test \
  -CAfile server-ca.crt \
  -cert gateway-client.crt \
  -key gateway-client.key \
  -verify_return_error < /dev/null
```

Kỳ vọng TLS handshake thành công và OpenSSL xác minh tên/chain server. Output có thể chứa `Verify return code: 0 (ok)`.

Trong một số phiên bản OpenSSL, tùy chọn và cách hiển thị lỗi có thể khác; đọc help của phiên bản đang chạy. Việc cung cấp `-cert/-key` cho thấy client có credential hợp lệ, còn `-CAfile/-verify_hostname` xác minh server.

### 16.2. Kiểm tra SAN của server certificate đang được trình

```bash
openssl s_client \
  -connect 127.0.0.1:3443 \
  -servername backend.lab.test \
  -cert gateway-client.crt \
  -key gateway-client.key \
  < /dev/null 2>/dev/null |
  openssl x509 -noout -subject -issuer -ext subjectAltName
```

Mong đợi SAN có `DNS:backend.lab.test`. Đây là **chứng thư từ server đang nghe trên cổng 3443**, không chỉ một file PEM nằm trên đĩa.

Lệnh pipeline này dùng để **xem chứng thư**, không mặc nhiên thể hiện phép xác minh đã thành công. Để xác minh chain/hostname, cần lệnh ở mục trước với `-verify_return_error` và `-CAfile`.

### 16.3. Xác minh EKU/mục đích của certificate

```bash
openssl verify -CAfile server-ca.crt \
  -purpose sslserver upstream.crt

openssl verify -CAfile client-ca.crt \
  -purpose sslclient gateway-client.crt
```

Mục tiêu là phát hiện certificate không được cấp đúng vai trò hoặc CA chain không phù hợp. Với PKI production có intermediate CA, cần cung cấp chuỗi tương ứng theo hướng dẫn OpenSSL thay vì giả định chỉ có một root ký trực tiếp.

## 17. Nếu phía client cũng dùng HTTPS thì sao?

Trong thực tế, Nginx thường có cả hai lớp TLS:

```text
Browser
  |
  | TLS #1: Nginx là server, certificate cho api.example.com
  v
NGINX
  |
  | TLS #2: Nginx là client, certificate cho nginx-gateway
  | Backend là server, certificate cho backend.internal.example
  v
Backend
```

Một cấu hình minh họa **không có file chứng thư thật**:

```nginx
server {
    listen 443 ssl;
    server_name api.example.com;

    # Chứng thư TLS INBOUND phục vụ client bên ngoài.
    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/api-server.key;

    location / {
        proxy_pass https://backend.internal.example:8443;

        # Xác minh TLS server OUTBOUND.
        proxy_ssl_server_name on;
        proxy_ssl_name backend.internal.example;
        proxy_ssl_trusted_certificate /etc/nginx/trust/backend-ca.pem;
        proxy_ssl_verify on;

        # Nginx trình client cert OUTBOUND cho backend.
        proxy_ssl_certificate     /etc/nginx/identity/gateway-client.pem;
        proxy_ssl_certificate_key /etc/nginx/identity/gateway-client.key;

        proxy_set_header Host backend.internal.example;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Không tái sử dụng tùy tiện `api-server.key` làm client key cho backend. Chứng thư inbound và outbound thường có SAN/Extended Key Usage và vòng đời khác nhau.

**Nếu muốn xác thực chứng thư của trình duyệt tại Nginx**, phải thiết kế thêm:

```nginx
# Đây là xác thực client -> Nginx, KHÔNG PHẢI upstream mTLS.
ssl_client_certificate /etc/nginx/trust/browser-client-ca.pem;
ssl_verify_client on;
```

Chỉ thị inbound này thuộc HTTP SSL module ở Nginx server nhận TLS. Nó không khiến Nginx tự gửi chứng thư cho upstream. Để có cả hai chiều, phải cấu hình hai hop độc lập.

### 17.1. Tên upstream và DNS

Khi `proxy_pass https://backend.internal.example:8443;`, cơ chế phân giải hostname còn tùy cách khai báo upstream: hostname literal có thể được giải khi Nginx nạp cấu hình, biến trong `proxy_pass` có thể cần runtime `resolver`, và nhóm upstream có cơ chế cập nhật DNS nếu bản Nginx hỗ trợ.

Sự thay đổi IP backend **không được phép làm thay đổi danh tính TLS một cách ngầm định**. Nginx cần tiếp tục xác minh certificate hợp lệ cho `backend.internal.example`, chứ không bỏ `proxy_ssl_verify` để đáp ứng IP mới.

### 17.2. Cân bằng tải nhiều backend với cùng server identity

```nginx
upstream secure_service {
    server 10.20.0.11:8443;
    server 10.20.0.12:8443;
}

server {
    listen 127.0.0.1:18097;

    location / {
        proxy_pass https://secure_service;

        proxy_ssl_server_name on;
        proxy_ssl_name backend.internal.example;

        proxy_ssl_trusted_certificate /etc/nginx/trust/backend-ca.pem;
        proxy_ssl_verify on;

        proxy_ssl_certificate /etc/nginx/identity/gateway-client.pem;
        proxy_ssl_certificate_key /etc/nginx/identity/gateway-client.key;
    }
}
```

Cấu hình này chỉ hợp lệ khi **cả hai backend** được phép chứng minh cùng tên dịch vụ `backend.internal.example` (và được cấp certificate phù hợp), đồng thời backend tin đúng identity của Nginx. Nếu mỗi backend có hostname/certificate khác nhau, cần thiết kế chính sách TLS identity phù hợp cho từng nhóm hoặc đường kết nối, không đặt một `proxy_ssl_name` sai cho tất cả.

Hơn nữa, `upstream`, weight, `least_conn`, `max_conns` và retry vẫn điều khiển việc lựa chọn/khả dụng backend; mTLS chỉ bổ sung xác thực kênh trên các kết nối được chọn. Một backend có certificate hợp lệ vẫn có thể trả 500, xử lý chậm hoặc có vấn đề nghiệp vụ.

## 18. Phân biệt mTLS với forwarding certificate qua HTTP header

Đôi khi gateway thêm các header như `X-Client-Cert` hoặc `X-Forwarded-Client-Cert` để backend biết danh tính client bên ngoài. **Đây không phải thao tác tương đương việc backend xác minh TLS client certificate từ Nginx.**

- Trong upstream mTLS, backend trực tiếp nhận certificate từ **TLS handshake**, đối chiếu CA và quyền sở hữu khóa.
- Một HTTP header là dữ liệu ứng dụng và có thể bị giả mạo nếu không được gateway kiểm soát.
- Nếu cần chuyển danh tính client bên ngoài vào backend, phải xác minh client ở cạnh ngoài trước, loại bỏ header giả mạo từ request gốc, ký hoặc bảo vệ metadata khi cần và xây dựng danh sách proxy tin cậy.

Ví dụ hai chiều dữ liệu tách biệt:

```nginx
# TLS outbound: danh tính Nginx trước backend.
proxy_ssl_certificate /etc/nginx/identity/gateway-client.pem;
proxy_ssl_certificate_key /etc/nginx/identity/gateway-client.key;

# HTTP headers: metadata mà Nginx chủ động gửi upstream.
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Real-IP $remote_addr;
```

Hai lớp có chức năng khác nhau. Không dùng một header do client tự gửi để bỏ qua quá trình xác minh chứng thư TLS.

## 19. Logging và cách xác định lỗi xảy ra ở hop nào

Một HTTP request tới Nginx có thể lỗi trước khi đến backend handler. Để khoanh vùng, cần biết:

1. Nginx có nhận được request không?
2. Nó đã chọn upstream nào?
3. TLS handshake tới upstream có thành công không?
4. Backend có nhận được HTTP request sau handshake không?
5. Nếu có, backend trả mã nào?

Định nghĩa `log_format` trong ngữ cảnh `http`:

```nginx
log_format upstream_mtls_lab
    'request="$request" status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time="$request_time"';
```

Trong `server` lab:

```nginx
access_log /var/log/nginx/mtls-lab-access.log upstream_mtls_lab;
```

Những biến trên giúp nhìn request đã đi tới đâu, nhưng **không tự chứng minh chứng thư nào đã được xác minh**. Khi điều tra TLS failure, cần **error log** ở cả Nginx và backend.

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/mtls-lab-access.log
```

Đường dẫn log có thể khác theo bản cài, container hoặc logging pipeline. Không bật ghi log private key, session secret, Authorization header hoặc nội dung certificate không cần thiết. `nginx -T` có thể chứa địa chỉ nội bộ và bí mật cấu hình; kiểm duyệt trước khi chia sẻ.

### 19.1. Bảng chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Xác minh |
| --- | --- | --- |
| `nginx -t` lỗi khi nạp key | Sai đường dẫn, file không thể đọc, key không đúng cặp | Quyền file/thư mục, certificate/key public key digest |
| HTTP 502 + SSL handshake error | Backend yêu cầu cert nhưng Nginx không trình hoặc không được tin | `proxy_ssl_certificate/key`, CA client trên backend, backend TLS log |
| HTTP 502 + verify failed | Nginx không tin CA ký server cert | `proxy_ssl_trusted_certificate`, chain, `proxy_ssl_verify` |
| HTTP 502 + certificate does not match | `proxy_ssl_name` không khớp SAN backend | `openssl x509 -ext subjectAltName`, SNI và tên xác minh |
| Chỉ lỗi khi có nhiều virtual host ở backend | SNI không gửi hoặc tên SNI sai | `proxy_ssl_server_name on`, `proxy_ssl_name`, test `s_client -servername` |
| HTTP 403 từ backend sau TLS handshake | Backend đã xác thực certificate nhưng không cho phép identity | Quy tắc authorization theo subject/SAN/service ID |
| HTTP 502 + connection refused | Backend không lắng nghe đúng IP/cổng | `ss -lntp`, backend process, network policy |
| HTTP 504 | Backend chậm/không trả dữ liệu kịp | Timeout, backend logs, tính toán retry |
| Truy cập trực tiếp backend thành công nhưng qua Nginx 502 | Client cert/CA/SNI/trust của Nginx khác curl | Đối chiếu flag curl và `proxy_ssl_*` |
| HTTPS frontend thành công nhưng upstream thất bại | Hai phiên TLS độc lập | Phân biệt `ssl_*` và `proxy_ssl_*` |
| Backend nhận request nhưng `tlsAuthorized=false` | Backend chưa từ chối hoặc kiểm tra certificate chưa đúng | `requestCert`, `rejectUnauthorized` và middleware |
| Chứng thư hết hạn sau thời gian hoạt động | Thiếu gia hạn/reload/secret refresh | `openssl x509 -dates`, monitor expiry và rollout |
| Kết nối cũ vẫn chạy sau khi thay cert | TLS session/connection được giữ lại | Kiểm tra kết nối mới, reload và keepalive/session reuse |

### 19.2. Không đồng nhất handshake error với HTTP error

Khi backend **từ chối certificate tại TLS handshake**, Nginx chưa có HTTP response từ backend. Mã 502/504 mà client thấy có thể do **Nginx tạo ra** để biểu diễn lỗi ở upstream.

Nếu backend **đã chấp nhận mTLS** nhưng ứng dụng trả 403, đây là HTTP response từ handler/middleware backend. Hai tình huống có nguyên nhân và cách khắc phục khác nhau.

Việc bật retry `proxy_next_upstream` cũng không sửa được một lỗi certificate đồng loạt xảy ra trên mọi peer; nó có thể chỉ làm tăng số handshake thất bại.

## 20. Vận hành và bảo vệ danh tính mTLS

### 20.1. Quản lý vòng đời certificate

Mỗi danh tính dịch vụ cần có:

- Người/cơ chế chịu trách nhiệm cấp phát, gia hạn và thu hồi.
- Ngày hết hạn, ngưỡng cảnh báo và kiểm tra tự động.
- Kế hoạch đổi key định kỳ, triển khai chồng lấp chứng thư cũ/mới trong thời gian chuyển tiếp khi cần.
- Trust bundle chứa CA đúng, có quy trình cập nhật khi CA rotation.
- Kênh bí mật an toàn cho client private key, ví dụ secret manager hoặc volume quyền truy cập tối thiểu.
- Runbook xử lý sự cố lộ private key và xác minh sau khi thay.

Chỉ sao chép cert/key mới vào file trên đĩa chưa chắc khiến **mọi kết nối mới** lập tức dùng chúng: phải hiểu Nginx nạp file tại thời điểm nào, reload và cơ chế tái sử dụng TLS connection/session.

### 20.2. Hai chiều tin cậy không có nghĩa mọi certificate đều được phép

Giả sử Backend tin `Client CA` đã cấp chứng thư cho Nginx A, Nginx B và một dịch vụ khác. Kiểm tra CA chỉ chứng minh certificate bắt nguồn từ CA đó; backend vẫn cần chính sách xác định **dịch vụ nào được gọi endpoint nào**.

Các mô hình identity phổ biến có thể dùng URI SAN, DNS SAN, SPIFFE ID hoặc một subject được kiểm soát. Quy tắc authorization của từng hệ thống là riêng và không nên tự viết bằng cách so khớp chuỗi không chuẩn hóa rồi cấp toàn quyền.

### 20.3. Không tắt xác minh server để chữa lỗi nhanh

Cấu hình nguy hiểm:

```nginx
# KHÔNG KHUYẾN NGHỊ CHO PRODUCTION:
proxy_pass https://backend.internal.example:8443;
proxy_ssl_verify off;
```

Nó vẫn mã hóa dữ liệu ở mức TLS, nhưng Nginx không kiểm tra đúng danh tính backend theo trust policy. Một endpoint giả mạo có thể gây rủi ro đọc/đổi request chứa thông tin nhạy cảm.

Giải pháp đúng là chỉnh `proxy_ssl_trusted_certificate`, server certificate, `proxy_ssl_name`, SNI, DNS hoặc hạ tầng trust chain cho phù hợp.

### 20.4. Địa chỉ IP thay đổi không nên làm mất danh tính TLS

Khi DNS upstream trả IP mới, Nginx cần xác minh backend mới bằng **định danh DNS/service được cấp chứng thư**, thay vì chỉ tin rằng IP đúng nghĩa là service đúng. IP có thể tái sử dụng; SNI và certificate SAN cần khớp chính sách dịch vụ.

### 20.5. mTLS với WebSocket và gRPC

- **WebSocket:** nếu Nginx dùng HTTP Upgrade để tạo tunnel qua một HTTPS upstream, mTLS bảo vệ bước kết nối tới backend; cần cấu hình Upgrade và timeout theo yêu cầu WebSocket riêng. Khi tunnel đã mở, lỗi giữa luồng không thể được “retry” như request HTTP chưa gửi response.
- **gRPC:** thường dùng HTTP/2 và có module `ngx_http_grpc_module`; các chỉ thị TLS phía upstream có tiền tố **`grpc_ssl_*`** (ví dụ `grpc_ssl_certificate`, `grpc_ssl_certificate_key`, `grpc_ssl_trusted_certificate`, `grpc_ssl_verify`, `grpc_ssl_name` và `grpc_ssl_server_name`). Không copy nguyên `proxy_ssl_*` vào một `grpc_pass` rồi kỳ vọng chúng có tác dụng.
- **FastCGI/uWSGI/SCGI:** đây là các giao thức riêng với backend; không thể chuyển sang mTLS HTTP proxy chỉ bằng thay `fastcgi_pass`/`uwsgi_pass` thành `proxy_pass https://...` khi backend không có HTTPS listener.

## 21. Bài tập thực hành

### Bài 1 — Phân biệt hai chiều chứng thư

Trong mô hình Nginx → HTTPS backend, hãy ghép đúng:

- Chứng thư mà Nginx **trình** cho backend.
- Chứng thư mà backend **trình** cho Nginx.
- CA mà Nginx dùng để xác minh server.
- CA mà backend dùng để xác minh client.
- Private key nào cần ở từng tiến trình và private key nào **không** nên triển khai.

Giải thích vì sao `ssl_certificate` khác `proxy_ssl_certificate`.

### Bài 2 — Chạy lab thành công

Tạo hai CA, server certificate và client certificate theo các mục 6–8. Chạy backend Node.js, xác minh:

1. Curl trực tiếp backend **không client cert** bị từ chối.
2. Curl có `--cert` và `--key` hợp lệ nhận HTTP 200.
3. Curl vào Nginx HTTP loopback nhận JSON `clientIdentity: nginx-gateway`.
4. Nginx error log không có lỗi xác minh TLS cho request thành công.

Báo cáo những certificate/CA được dùng và giữ kín private key.

### Bài 3 — Tái hiện ba loại lỗi mTLS

Trên máy lab:

1. Tạm bỏ `proxy_ssl_certificate/key` rồi thử lại.
2. Trỏ `proxy_ssl_trusted_certificate` tới Client CA thay vì Server CA rồi thử lại.
3. Đặt `proxy_ssl_name wrong.lab.test;` rồi thử lại.

Mỗi lần, chạy `nginx -t`, reload, `curl` và đọc error log; sau đó **khôi phục ngay** cấu hình đúng trước khi thử lỗi khác. Phân biệt lỗi client auth, lỗi CA trust và lỗi hostname mismatch.

### Bài 4 — Tại sao HTTP Host không giúp xác minh TLS?

Giữ `proxy_pass https://127.0.0.1:3443;` và `proxy_set_header Host backend.lab.test;`. Bỏ `proxy_ssl_name backend.lab.test;` khỏi cấu hình lab, giữ `proxy_ssl_verify on;`. Dự đoán điều gì xảy ra khi backend cert chỉ chứa SAN DNS, không có SAN IP.

Giải thích thứ tự TLS handshake trước HTTP headers; khôi phục `proxy_ssl_name`.

### Bài 5 — Thiết kế mTLS qua upstream pool

Một nhóm có ba backend, mỗi backend có IP riêng nhưng đều phục vụ `api.internal.example`. Nêu điều kiện cần về certificate SAN và CA trust để có thể dùng chung:

```nginx
proxy_ssl_server_name on;
proxy_ssl_name api.internal.example;
```

Sau đó đề xuất cách phân phối client cert, rotate CA và xử lý một backend có certificate hết hạn mà không tắt xác minh trên cả nhóm.

### Bài 6 — Mối quan hệ giữa mTLS và ủy quyền

Giả sử Client CA cấp cert cho hai gateway. Backend chỉ muốn cho gateway A gọi `/admin`. Hãy giải thích tại sao `requestCert: true` và `rejectUnauthorized: true` chưa đủ, và đề xuất cơ chế xác minh service identity qua certificate SAN cùng quyền theo endpoint.

### Bài 7 — Checklist production

Thiết kế triển khai từ browser đến Nginx, rồi đến backend trong mạng riêng. Liệt kê chứng thư/khóa của từng hop, CA trust bundle, hostname/SNI, quy trình gia hạn, log, health check, quyền thư mục secret và cách rollback khi thay cert lỗi.

**Tiêu chí nghiệm thu:**

- Hiểu mTLS giữa Nginx và upstream là **một TLS hop độc lập** với HTTPS inbound.
- Bật đầy đủ `proxy_ssl_certificate/key`, `proxy_ssl_trusted_certificate`, `proxy_ssl_verify on`, và tên/SNI phù hợp.
- Backend thực sự bật chế độ yêu cầu/xác minh client certificate, không chỉ đọc một HTTP header.
- Dựng được lab với certificate có `serverAuth` và `clientAuth` đúng vai trò.
- Chứng minh request không có client cert bị từ chối nhưng request từ Nginx có cert hợp lệ được chấp nhận.
- Phân biệt unknown CA, hostname mismatch, thiếu client cert và HTTP 403 ứng dụng.
- Biết tại sao private key phải được bảo vệ, certificate phải được gia hạn, và trust/identity phải được kiểm soát.
- Không đề xuất tắt `proxy_ssl_verify` như cách giải quyết lỗi mTLS production.

## 22. Tài liệu tham khảo chính thức

- [NGINX HTTP Proxy Module — proxy_ssl_certificate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_certificate): chứng thư client trình với HTTPS upstream.
- [NGINX HTTP Proxy Module — proxy_ssl_certificate_key](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_certificate_key): private key của client certificate.
- [NGINX HTTP Proxy Module — proxy_ssl_trusted_certificate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_trusted_certificate): CA tin cậy cho chứng thư server upstream.
- [NGINX HTTP Proxy Module — proxy_ssl_verify](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify): bật xác minh chứng thư upstream.
- [NGINX HTTP Proxy Module — proxy_ssl_name](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_name): tên dùng khi xác minh/SNI.
- [NGINX HTTP Proxy Module — proxy_ssl_server_name](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_server_name): bật gửi SNI upstream.
- [NGINX HTTP SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): TLS listener và xác minh client certificate inbound.
- [Node.js HTTPS](https://nodejs.org/api/https.html): `https.createServer` và cấu hình TLS server.
- [Node.js TLS](https://nodejs.org/api/tls.html): `requestCert`, `rejectUnauthorized`, certificate authorization.
- [OpenSSL req](https://docs.openssl.org/master/man1/openssl-req/): tạo CA thử nghiệm và CSR.
- [OpenSSL x509](https://docs.openssl.org/master/man1/openssl-x509/): ký/kiểm tra certificate.
- [OpenSSL s_client](https://docs.openssl.org/master/man1/openssl-s_client/): kiểm thử handshake mTLS.
- [curl manual](https://curl.se/docs/manpage.html): `--cacert`, `--cert`, `--key` và `--resolve`.
