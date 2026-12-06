# Xác thực hai chiều TLS giữa client và Nginx

## 1. Bài toán: HTTPS xác thực server, nhưng ai xác thực client?

Khi một trình duyệt truy cập `https://api.example.test`, HTTPS thường giúp **client kiểm tra danh tính của server** thông qua chứng chỉ TLS của Nginx. Tuy nhiên, server không tự biết đó là thiết bị, chương trình hay đối tác nào: nếu API chỉ dựa vào HTTPS thông thường, bất kỳ client nào thiết lập được kết nối cũng có thể gửi request rồi được xử lý bởi các cơ chế xác thực ứng dụng khác.

**Mutual TLS (mTLS)** bổ sung chiều ngược lại: **Nginx cũng yêu cầu và xác minh chứng chỉ của client**. Trong cùng một TLS handshake, hai phía có thể chứng minh đang nắm giữ private key tương ứng với certificate mà phía kia chấp nhận:

- Client xác minh **certificate của Nginx** để chắc đang trao đổi với TLS server được tin cậy.
- Nginx yêu cầu **client certificate** và xác minh chain, hiệu lực và chính sách xác thực đã cấu hình.
- Sau khi bắt tay thành công, Nginx mới xử lý HTTP request trên kết nối TLS ấy.
- Nếu ứng dụng cần phân biệt quyền đọc, ghi, tenant hay thiết bị, hệ thống **vẫn phải có authorization** dựa trên danh tính đã được cấp và gán quyền.

```mermaid
flowchart LR
    C["Client / thiết bị / đối tác<br/>client.crt + client.key"]
    N["Nginx TLS endpoint<br/>server.crt + server.key<br/>tin Client CA"]
    B["HTTP backend / ứng dụng"]
    C -->|"HTTPS với mTLS<br/>xác thực 2 chiều"| N
    N -->|"HTTP hoặc HTTPS riêng<br/>định danh đã xác minh"| B
```

Bài thuộc chương **TLS và HTTPS** của module **NETWORK_PROXY_NGINX**, nơi người học thực hành cấu hình Nginx làm web server, reverse proxy, virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Các liên hệ tới cache, WebSocket, gRPC, rate limiting, logging và chẩn đoán sẽ được đề cập khi chúng tác động trực tiếp đến việc xác thực client.

### Kết quả học tập

Sau bài này, người học có thể:

1. Mô tả vai trò **server certificate**, **client certificate**, hai private key và các CA tin cậy.
2. Phân biệt TLS server authentication, mTLS client authentication với xác thực và phân quyền ở tầng HTTP.
3. Cấu hình Nginx bằng `ssl_client_certificate`, `ssl_verify_client` và `ssl_verify_depth`.
4. Hiểu `ssl_verify_client on`, `off`, `optional` và `optional_no_ca`.
5. Biết cách chuyển **kết quả xác thực đáng tin** tới backend mà không tin header client tự khai.
6. Tự dựng CA thử nghiệm, ký chứng chỉ server/client, test bằng `openssl` và `curl`.
7. Chẩn đoán thiếu chứng chỉ, CA không tin, chain sai, cert hết hạn, SNI không khớp và các lỗi liên quan TLS.
8. Thiết kế quy trình cấp phát, thu hồi, quay vòng và kiểm toán chứng chỉ phù hợp production.

## 2. TLS thông thường và mTLS khác nhau như thế nào?

| Khía cạnh | HTTPS/TLS thông thường | HTTPS với mTLS |
| --- | --- | --- |
| Server (Nginx) trình bày chứng chỉ | Có | Có |
| Client kiểm tra chứng chỉ server | Có, nếu không bỏ qua verification | Có |
| Nginx yêu cầu chứng chỉ từ client | Không bắt buộc | Có |
| Nginx xác minh chain client | Không mặc định | Có khi cấu hình yêu cầu |
| Client cần private key riêng | Không cần vì mục đích TLS client authentication | Có |
| Có tự phân quyền theo API/tenant | Không | **Không** |
| Trường hợp điển hình | Web public, API với Bearer token/cookie | API nội bộ, B2B, service-to-service, thiết bị được quản lý |

mTLS là cơ chế **xác thực cấp kết nối**. Ví dụ một đối tác có client certificate hợp lệ chứng minh họ sở hữu khóa ứng với một certificate được CA chấp nhận. Điều đó **chưa chứng minh** đối tác có quyền gọi `POST /payments/refund`, truy cập dữ liệu của tenant khác, hoặc bỏ qua OAuth/scope kiểm soát nghiệp vụ.

**Chứng chỉ cũng không đồng nghĩa người sử dụng:** một chứng chỉ gắn với máy hoặc workload có thể được nhiều tiến trình sử dụng. Quyền truy cập và trách nhiệm kiểm toán cần ánh xạ certificate tới một principal/identity đã đăng ký, sau đó kiểm tra permission.

## 3. Hai hướng xác thực và hai trust store

Mỗi phía có bộ **chứng chỉ** và **nguồn tin cậy** riêng:

```mermaid
flowchart TB
    subgraph Client["Client"]
       CK["client.key<br/>private key"]
       CC["client.crt<br/>client certificate"]
       ST["Server CA trust store"]
    end
    subgraph Nginx["Nginx"]
       SK["server.key<br/>private key"]
       SC["server-fullchain.pem<br/>server certificate + chain"]
       CT["Client CA trust store<br/>ssl_client_certificate"]
    end
    ST -.->|"xác minh server.crt"| SC
    CT -.->|"xác minh client.crt"| CC
```

**Chiều A — client xác thực Nginx:**

- Nginx trình bày server certificate và certificate chain thích hợp.
- Client xây dựng chain đến một CA mà nó tin và xác minh hostname/SAN, hạn dùng, chữ ký và chính sách liên quan.
- Nginx chứng minh sở hữu private key server trong quá trình handshake.

**Chiều B — Nginx xác thực client:**

- Nginx gửi yêu cầu chứng chỉ client trong TLS handshake.
- Client chọn certificate phù hợp và chứng minh sở hữu private key của certificate đó.
- Nginx kiểm tra client certificate, chain tới CA được tin cậy, thời hạn và các ràng buộc mà TLS library/chính sách hỗ trợ.
- Kết quả được phản ánh qua biến `$ssl_client_verify` sau khi HTTP request được xử lý.

CA dùng để cấp chứng chỉ server và CA dùng để cấp chứng chỉ client **có thể khác nhau**. Trong lab, ta sẽ sử dụng một CA tự tạo cho dễ làm, nhưng ở production việc **tách CA cấp server và CA cấp client** thường giúp quản trị quyền tin cậy rõ hơn.

**Không trao private key qua mạng.** Nginx cần private key server; client cần private key client. Hai private key không được đưa chung lên backend, nhúng vào response hay xuất qua access log.

## 4. mTLS diễn ra ở bước nào của request?

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx TLS endpoint
    participant B as HTTP backend
    C->>N: ClientHello (SNI, ALPN)
    N-->>C: Server certificate + CertificateRequest
    C->>C: Kiểm tra server hostname/CA
    C-->>N: Client certificate + bằng chứng giữ private key
    N->>N: Verify chain client CA, validity, policy
    alt Client cert hợp lệ
        C->>N: HTTP request qua TLS
        N->>B: Request upstream mới
        B-->>N: HTTP response
        N-->>C: HTTP response qua TLS
    else Thiếu hoặc không hợp lệ
        N-->>C: TLS/HTTP rejection tùy giai đoạn và phiên bản
    end
```

Sơ đồ **giản lược TLS 1.2/1.3**; vị trí và số lượng bản tin cụ thể thay đổi theo protocol/cipher. Các bước chính cần nhớ:

1. **SNI** giúp chọn cấu hình server/certificate ở bước handshake nếu client có gửi.
2. Nginx yêu cầu client certificate theo `ssl_verify_client` đã cấu hình cho TLS server.
3. Nếu bắt buộc xác minh (`on`), client thiếu hoặc cert không hợp lệ sẽ không vào được đường xử lý HTTP thông thường của ứng dụng.
4. Khi TLS đã được xác thực, HTTP request mới được Nginx giải mã và phân loại `location`.
5. Không thể trông đợi Nginx quyết định **lúc đó mới yêu cầu chứng chỉ** chỉ vì client truy cập `/admin/`: yêu cầu certificate được chuẩn bị từ **TLS handshake, trước HTTP URI**.

Chứng chỉ **không mã hóa toàn bộ dữ liệu bằng khóa riêng server/client**. TLS sử dụng các khóa phiên được thỏa thuận. Certificate và private key tham gia xác thực, trong khi thuật toán AEAD/record-layer bảo vệ dữ liệu trong phiên.

## 5. Ba nhóm chứng chỉ và khóa phải quản lý

| Tệp / tài nguyên | Nằm ở đâu | Vai trò |
| --- | --- | --- |
| `server-fullchain.pem` | Nginx | Cert của Nginx và intermediate chain gửi cho client |
| `server.key` | Nginx, quyền đọc hạn chế | Private key của TLS server |
| `clients-ca.pem` | Nginx | Trusted CA certificates dùng để xác minh client |
| `client.crt` | Client / thiết bị | Chứng chỉ định danh client được CA cấp |
| `client.key` | Client / thiết bị, quyền riêng | Private key mà client dùng chứng minh sở hữu |
| Server CA trust store | Client | Danh sách CA tin cậy để xác minh Nginx |
| CRL/OCSP metadata (nếu dùng) | Theo hạ tầng PKI | Hỗ trợ trạng thái thu hồi certificate |

Một client có cert hợp lệ cho `clientAuth` nhưng server certificate Nginx sai hostname vẫn không tạo được kết nối có xác minh hai chiều đúng; hai chiều phải được kiểm tra độc lập.

**Chứng chỉ client thường có Extended Key Usage `clientAuth`**, còn server thường có `serverAuth`. Key usage, basic constraints, SAN và các chính sách khác phải phù hợp với loại chứng chỉ, thư viện TLS và quy định của CA.

### Chuỗi cấp chứng chỉ (chain)

```text
Root CA (trust anchor)
    |
    +-- Intermediate Client CA
           |
           +-- Client certificate
```

Client có thể cần gửi kèm intermediate certificate để Nginx xây dựng chain tới root được tin. `ssl_verify_depth` hạn chế độ sâu chain được chấp nhận: nếu đặt quá nhỏ, client có chain hợp lệ về mặt PKI nhưng vẫn bị Nginx từ chối.

**Không sửa lỗi chain bằng cách tin mọi CA**. Chỉ đưa các CA thực sự được phép cấp danh tính client vào trust store Nginx. Khi đổi nhà phát hành hoặc triển khai nhiều CA, quy trình cập nhật trust cần kiểm soát chặt.

## 6. Cấu hình Nginx mTLS tối thiểu

Giả định:

- API chạy tại hostname `mtls.example.test`.
- Nginx nhận HTTPS trên cổng 443.
- `server-fullchain.pem` có certificate hợp lệ cho hostname này.
- `server.key` là khóa riêng của server.
- `clients-ca.pem` chứa CA được phép cấp client certificates.

```nginx
server {
    listen 443 ssl;
    server_name mtls.example.test;

    # Chiều client -> Nginx: client kiểm tra server.
    ssl_certificate     /etc/nginx/tls/server-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server.key;

    # Chiều Nginx -> client: Nginx kiểm tra client certificate.
    ssl_client_certificate /etc/nginx/pki/clients-ca.pem;
    ssl_verify_client on;
    ssl_verify_depth 2;

    ssl_protocols TLSv1.2 TLSv1.3;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
    }
}
```

**Đọc cấu hình theo đúng trách nhiệm:**

- `listen 443 ssl` bật TLS ở HTTP listener.
- `ssl_certificate`/`ssl_certificate_key` là **server certificate/key**, để client xác minh Nginx.
- `ssl_client_certificate` là **trusted client CA bundle**, **không phải** tệp chứng chỉ client cụ thể của từng người dùng.
- `ssl_verify_client on` yêu cầu client trình bày certificate hợp lệ trong TLS connection.
- `ssl_verify_depth 2` cho phép chain có độ sâu phù hợp ví dụ; chọn giá trị theo cây CA thực, không tăng vô hạn chỉ để tránh lỗi.
- `proxy_pass http://...` kết nối tới backend bằng HTTP **không mã hóa**. mTLS với client kết thúc tại Nginx; backend không tự tham gia mTLS đó.

**Quan trọng về ngữ cảnh:** `ssl_client_certificate`, `ssl_verify_client` và `ssl_verify_depth` thuộc `http`/`server` theo tài liệu module; **không dùng `ssl_verify_client on;` như một directive theo từng `location`**. Điều đó phản ánh việc client certificate được yêu cầu lúc handshake chứ không phải sau khi đã biết URI.

Để thực thi mTLS cho một nhóm API, nên đặt **hostname/port riêng** với `server` bắt buộc mTLS. Nếu cần chung một hostname cho public và private paths, xem lựa chọn `optional` ở phần 9 kèm kiểm soát truy cập an toàn.

## 7. `ssl_client_certificate` và `ssl_trusted_certificate` khác nhau ra sao?

Cả hai directive có thể chỉ tới tệp chứa CA certificate PEM được Nginx dùng để xác minh chứng chỉ, nhưng cách **quảng bá danh sách CA tới client** khác nhau.

| Directive | Dùng xác minh client cert | Gửi danh sách CA name để hỗ trợ client chọn cert |
| --- | --- | --- |
| `ssl_client_certificate /path/client-ca.pem;` | Có | **Có** |
| `ssl_trusted_certificate /path/trust-bundle.pem;` | Có | **Không gửi danh sách đó** trong client certificate request |

Ví dụ:

```nginx
# CA clients được hiển thị trong lời mời chọn client cert.
ssl_client_certificate /etc/nginx/pki/clients-ca.pem;

# Có thể bổ sung CA tin cậy mà không quảng bá danh sách đó.
ssl_trusted_certificate /etc/nginx/pki/extra-client-ca.pem;

ssl_verify_client on;
```

**Đừng nhầm `ssl_trusted_certificate` với server certificate chain.** Nó không tự tạo certificate server và không có nghĩa clients tự biết nên chọn certificate nào. Một browser có thể hiển thị danh sách lựa chọn khác khi danh sách CA name từ server trống/khác. Vì vậy thay `ssl_client_certificate` bằng `ssl_trusted_certificate` để “ẩn CA” cần kiểm thử với client library, browser và danh tính đã cấp.

Cũng không nên hiểu việc **gửi danh sách CA names** là công bố private key CA: certificate CA là dữ liệu công khai. Điểm cần bảo vệ là private key của CA và chính sách cấp chứng chỉ.

## 8. Các chế độ của `ssl_verify_client`

NGINX HTTP SSL module hỗ trợ:

```nginx
ssl_verify_client off;
ssl_verify_client on;
ssl_verify_client optional;
ssl_verify_client optional_no_ca;
```

**Chỉ đặt một giá trị hiệu lực tại ngữ cảnh mong muốn.** Mặc định của directive là `off`.

| Giá trị | Điều gì xảy ra | Khi nào phù hợp |
| --- | --- | --- |
| `off` | Không yêu cầu chứng chỉ client để xác thực mTLS | HTTPS công khai hoặc hệ thống dùng authentication khác |
| `on` | Yêu cầu client certificate và xác minh theo CA/policy | API B2B, service-to-service hoặc endpoint bắt buộc mTLS |
| `optional` | Yêu cầu certificate nếu client có, và **xác minh khi được cung cấp** | Một server cần phân biệt client có/không có cert, kết hợp authorization theo route |
| `optional_no_ca` | Yêu cầu certificate nhưng **không đòi chữ ký từ CA được tin cậy** | Chỉ khi có hệ xác minh **bên ngoài Nginx** thực hiện xác thực đầy đủ |

### `optional` không phải “cert lỗi vẫn được đi qua”

Với `optional`, client không có cert có thể tiếp tục request HTTP và biến `$ssl_client_verify` nhận `NONE`. Nhưng nếu client **có gửi cert không hợp lệ**, Nginx vẫn có thể từ chối trong quá trình kiểm tra. Không nên coi `optional` là “tất cả cert đều được chấp nhận”.

### `optional_no_ca` là trường hợp đặc biệt, không phải mTLS an toàn mặc định

`optional_no_ca` được tài liệu Nginx mô tả cho trường hợp **dịch vụ khác bên ngoài Nginx sẽ xác minh client certificate**. Cấu hình đó **không tương đương** yêu cầu chứng chỉ do CA tin cậy cấp. Không dùng nó để “cho qua cert tự ký” rồi xem như đã xác thực client.

Nếu phải sử dụng, cần bảo đảm một thành phần đáng tin thực hiện chain validation, issuer, expiry, revocation và identity mapping trước khi request được phép vào API nhạy cảm. Đừng tự cấp quyền dựa vào việc một client gửi một chuỗi PEM bất kỳ.

## 9. Muốn chỉ bảo vệ `/private/` bằng mTLS thì làm thế nào?

TLS handshake xảy ra **trước khi Nginx biết URI HTTP**, nên cấu hình sau **không phải mẫu hợp lệ**:

```nginx
# SAI về ngữ cảnh: ssl_verify_client không dùng trong location.
location /private/ {
    ssl_verify_client on;
}
```

**Phương án ưu tiên — tách hostname:**

```nginx
server {
    listen 443 ssl;
    server_name public.example.test;

    ssl_certificate     /etc/nginx/tls/public.crt;
    ssl_certificate_key /etc/nginx/tls/public.key;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}

server {
    listen 443 ssl;
    server_name private.example.test;

    ssl_certificate     /etc/nginx/tls/private.crt;
    ssl_certificate_key /etc/nginx/tls/private.key;
    ssl_client_certificate /etc/nginx/pki/clients-ca.pem;
    ssl_verify_client on;

    location / {
        proxy_pass http://127.0.0.1:3100;
    }
}
```

Client tới `private.example.test` cần certificate; client tới public hostname không bị yêu cầu mTLS. Hai certificate server có SAN phù hợp từng hostname, hai server block được chọn đúng với SNI/client behavior.

**Phương án thay thế — `optional` ở server rồi kiểm tra tại route:**

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/app.crt;
    ssl_certificate_key /etc/nginx/tls/app.key;

    ssl_client_certificate /etc/nginx/pki/clients-ca.pem;
    ssl_verify_client optional;

    location /public/ {
        proxy_pass http://127.0.0.1:3000;
    }

    location /private/ {
        # "if + return" là trường hợp sử dụng an toàn, đơn giản.
        if ($ssl_client_verify != SUCCESS) {
            return 403;
        }

        proxy_pass http://127.0.0.1:3100;
    }
}
```

Lưu ý:

1. Nginx vẫn **yêu cầu certificate ở TLS handshake của toàn hostname**, dù client chỉ muốn `/public/`; điều này có thể làm browser hiện hộp chọn chứng chỉ không mong muốn.
2. Client không có cert có thể vào `/public/`, nhưng không vào `/private/`.
3. Client đưa cert không hợp lệ **không nhất thiết được phép truy cập `/public/`**, bởi `optional` vẫn xác minh cert nếu được gửi.
4. Kiểm tra `$ssl_client_verify == SUCCESS` chỉ là bước đầu: vẫn cần policy xác định **certificate nào được quyền vào endpoint cụ thể**.
5. Với HTTP/2 nhiều request cùng một TLS connection, không thể yêu cầu mTLS mới riêng cho một stream như cách “vào URL mới là được hỏi cert”.

Với hệ thống bảo mật cao, **tách hostname hoặc listener mTLS riêng** thường đơn giản hơn việc dựa vào những nhánh kiểm tra optional nhiều điều kiện.

## 10. Giá trị `$ssl_client_verify` và các biến chứng chỉ

Nginx cung cấp các biến được tạo từ TLS connection:

| Biến | Ý nghĩa | Khuyến nghị |
| --- | --- | --- |
| `$ssl_client_verify` | `SUCCESS`, `NONE`, hoặc `FAILED:...` | Trạng thái xác minh client certificate |
| `$ssl_client_s_dn` | Subject Distinguished Name của client cert | Không mặc định subject là một tài khoản duy nhất |
| `$ssl_client_i_dn` | Issuer DN của client cert | Đọc cùng serial/CA identity; issuer string không đủ làm identity |
| `$ssl_client_serial` | Serial number của client cert | Phục vụ nhận diện cert, thường kết hợp issuer |
| `$ssl_client_fingerprint` | Fingerprint SHA-1 theo biến built-in | Có thể dùng tương quan log; không xem là proof độc lập chống giả |
| `$ssl_client_v_start` | Thời điểm cert bắt đầu có hiệu lực | Hỗ trợ kiểm tra vòng đời |
| `$ssl_client_v_end` | Thời điểm cert hết hạn | Hỗ trợ kiểm tra/giám sát |
| `$ssl_client_escaped_cert` | Certificate PEM ở dạng URL-encoded | Chỉ chuyển cho dịch vụ xác minh khi thực sự cần |
| `$ssl_protocol` | TLS 1.2/1.3 được thương lượng | Độc lập HTTP version upstream |
| `$ssl_server_name` | SNI client đưa vào | Không phải identity đã được xác minh của client |

Khi `ssl_verify_client on` và request được phép tiếp tục bình thường, `$ssl_client_verify` thường là `SUCCESS`. Với `optional` và không có cert, giá trị là `NONE`. Trường hợp thất bại có thể **không tạo access log thông thường** nếu handshake/request bị dừng trước khi đi vào content handler.

**Không dùng subject CN làm danh tính duy nhất mà không kiểm soát CA/enrollment.** Một CA có thể cấp hai cert cùng CN; DN có thể thay đổi, và serial không duy nhất trên toàn thế giới nếu không kèm issuer. Với production, nên ánh xạ cert tới một principal/tenant trong registry của tổ chức, có lifecycle, permissions và trạng thái thu hồi riêng.

## 11. Chuyển danh tính client đã xác minh tới backend

Sau mTLS, backend nhận **một request mới từ Nginx**, chứ không trực tiếp tham gia TLS handshake với client bên ngoài. Nếu backend cần identity, Nginx có thể truyền **metadata do Nginx tạo từ cert đã xác minh**.

```nginx
server {
    listen 443 ssl;
    server_name partner-api.example.test;

    ssl_certificate     /etc/nginx/tls/server-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server.key;
    ssl_client_certificate /etc/nginx/pki/partners-ca.pem;
    ssl_verify_client on;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;

        # Ghi đè các header cùng tên nếu client tự gửi.
        proxy_set_header X-MTLS-Verify $ssl_client_verify;
        proxy_set_header X-MTLS-Serial $ssl_client_serial;
        proxy_set_header X-MTLS-Issuer $ssl_client_i_dn;

        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Backend có thể ánh xạ **issuer + serial** với một principal/tenant trong registry. Nhưng **`X-MTLS-Verify: SUCCESS` không phải quyền truy cập mặc định**: hai certificate khác nhau cùng do một CA tin cậy cấp có thể đại diện hai đối tác với hai tập quyền khác nhau.

Ranh giới tin cậy cần thỏa mãn:

1. Nginx thực sự xác minh cert bằng `ssl_verify_client on`.
2. Metadata từ Nginx **ghi đè header client tự khai**; không tin `X-MTLS-Verify` do browser gửi.
3. Backend **không mở cổng công khai cho request trực tiếp** có thể giả header; dùng firewall/network policy hoặc TLS giữa các proxy.
4. Backend vẫn kiểm tra authorization, scope, tenant và account trạng thái hoạt động.
5. Nếu qua một proxy khác nữa, phải xác định proxy nào có quyền đọc/chỉnh các header identity.
6. Không gửi toàn bộ certificate trừ khi backend thực sự cần; PEM có thể mang thông tin nhạy cảm và làm header lớn.

Biến `$ssl_client_fingerprint` Nginx cung cấp là **SHA-1 fingerprint** theo tài liệu module. Nó có ích để đối chiếu log trong một số trường hợp, nhưng không nên được coi là cơ chế xác thực mới thay cho TLS verification và registry. Nếu tổ chức dùng fingerprint làm định danh certificate, cần chiến lược hash và quản trị vòng đời rõ ràng.

## 12. mTLS bên ngoài khác với mTLS Nginx → upstream

Có thể có **hai phiên mTLS độc lập**:

```mermaid
flowchart LR
    C["Client A<br/>client-cert-A"]
    N["Nginx<br/>server-cert ngoài<br/>client-cert-B bên trong"]
    U["Upstream<br/>server-cert-B"]
    C -->|"mTLS A"| N
    N -->|"mTLS B"| U
```

- Ở **chặng ngoài**, Nginx là TLS server và xác minh certificate của client A.
- Ở **chặng trong**, Nginx trở thành TLS client và dùng **certificate khác của chính Nginx** để backend xác minh.
- Hai phiên có chain tin cậy, private key, TLS session và chu kỳ gia hạn độc lập.
- Certificate client A không được tự động “chuyển qua” kết nối TLS giữa Nginx và backend.

Ví dụ ở một `location` trên server đã bật mTLS ngoài:

```nginx
location /api/ {
    proxy_pass https://backend.internal.example:8443;

    # Nginx xác minh TLS server của backend.
    proxy_ssl_server_name on;
    proxy_ssl_name backend.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/backend-ca.pem;

    # Backend xác minh Nginx với tư cách TLS client riêng.
    proxy_ssl_certificate     /etc/nginx/pki/nginx-client.crt;
    proxy_ssl_certificate_key /etc/nginx/pki/nginx-client.key;

    # Identity của client bên ngoài, đã được Nginx kiểm tra.
    proxy_set_header X-MTLS-Verify $ssl_client_verify;
    proxy_set_header X-MTLS-Serial $ssl_client_serial;
    proxy_set_header X-MTLS-Issuer $ssl_client_i_dn;
}
```

`proxy_ssl_verify on` giúp **Nginx xác minh backend**. Nó không khiến backend tự động yêu cầu client certificate; backend phải cấu hình chính sách TLS client authentication riêng và tin CA cấp cert cho Nginx. Nếu không có TLS phía trong, dữ liệu Nginx → backend là HTTP plaintext dù chặng ngoài đã mTLS.

**TLS passthrough lại khác:** nếu Nginx `stream` chỉ chuyển bản ghi TLS mã hóa từ client tới backend, TLS endpoint chính là backend. Nginx không thể dùng các biến xác minh client certificate của HTTP SSL module trên phiên mà nó không kết thúc.

## 13. Phát hành, gia hạn và thu hồi: quản trị PKI

mTLS không chỉ là cấu hình `ssl_verify_client`; tính an toàn phụ thuộc trực tiếp vào **quy trình cấp và quản lý client certificate**.

```mermaid
flowchart LR
    P["Xác minh chủ thể<br/>thiết bị / workload"]
    K["Sinh key an toàn<br/>CSR"]
    I["CA ký clientAuth cert"]
    D["Cài cert / đăng ký identity"]
    V["Nginx verify<br/>backend authorize"]
    R["Renew / revoke / rotate"]
    P --> K --> I --> D --> V --> R
```

Nguyên tắc quan trọng:

- CA chỉ ký CSR sau khi xác minh chủ thể được cấp.
- Private key nên sinh và lưu trên thiết bị/secret manager/HSM/TPM phù hợp; không đưa vào Git, log hay container image.
- Tách CA dev/staging/production và cân nhắc intermediate CA cho đối tác/thiết bị.
- Chứng chỉ có thời hạn đủ ngắn theo threat model và cần **quay vòng trước hạn**.
- Ánh xạ cert tới định danh/scope cụ thể trong registry; không mặc định CN là định danh duy nhất.
- Khi key lộ hoặc thiết bị ngừng hoạt động, cần thu hồi và cập nhật hệ thống cho phép truy cập.
- Nhiều Nginx instances phải có trust/revocation policy nhất quán.

### CRL

`ssl_crl` trỏ tới **Certificate Revocation List (CRL)** ở định dạng PEM do CA phù hợp phát hành và ký:

```nginx
# Chỉ dùng khi file là CRL hợp lệ, có cơ chế cập nhật.
ssl_crl /etc/nginx/pki/client-revoked.crl;
```

Không thể tạo CRL bằng cách liệt kê các serial trong file văn bản. Nếu chain có nhiều issuer, cần xử lý CRL tương ứng. Nếu CRL được cập nhật chậm hoặc stale, một certificate bị thu hồi vẫn có thể lọt qua cho tới khi thông tin được triển khai đầy đủ; cần lập quy trình đồng bộ, kiểm tra expiry và reload/refresh theo mô hình của hạ tầng.

### OCSP

Các bản Nginx hỗ trợ `ssl_ocsp` có thể xác minh trạng thái chứng chỉ client bằng **Online Certificate Status Protocol** khi có `ssl_verify_client on` hoặc `optional`:

```nginx
# Minh họa ý tưởng, cần PKI/OCSP responder hợp lệ.
ssl_verify_client on;
ssl_ocsp on;
resolver 10.0.0.53;
```

Hoạt động đúng còn tùy response của OCSP responder, trust chain, DNS, timeout, cache và policy xử lý lỗi. Không áp dụng chỉ vì tìm thấy directive: phải kiểm thử failover và độ tin cậy hệ thống PKI. Với yêu cầu vô hiệu hóa một danh tính **ngay lập tức**, có thể cần thêm denylist/trạng thái account tại backend vì thông tin certificate revocation và TLS session resumption chịu độ trễ quản trị.

## 14. Logging mTLS: đủ điều tra nhưng không lộ key/certificate

Nginx cung cấp biến certificate verification để ghi log ở HTTP level:

```nginx
# Context http.
log_format mtls_audit
    '$remote_addr "$request" status=$status '
    'tls="$ssl_protocol" sni="$ssl_server_name" '
    'verified="$ssl_client_verify" '
    'issuer="$ssl_client_i_dn" serial="$ssl_client_serial" '
    'upstream="$upstream_addr" request_time=$request_time';
```

Trong `server`:

```nginx
access_log /var/log/nginx/mtls-access.log mtls_audit;
error_log  /var/log/nginx/mtls-error.log warn;
```

`$ssl_client_verify` cho biết kết quả xác minh client certificate; `$ssl_client_serial` và `$ssl_client_i_dn` có thể hỗ trợ truy nguồn certificate. `$ssl_server_name` là **SNI do client khai báo**, không phải danh tính đã được xác thực. `$remote_addr` có thể là LB nếu không cấu hình Real IP đúng.

**Không log `$ssl_client_raw_cert`, `$ssl_client_escaped_cert`, private key, Bearer token hoặc session secrets** trên mọi request. Ngay cả DN/serial cũng có thể được coi là dữ liệu nhạy cảm ở môi trường nhất định; đặt quyền đọc và retention phù hợp, và tránh log injection qua giá trị header/người dùng.

### Các mã lỗi đặc biệt 495/496

NGINX HTTP SSL module hỗ trợ các **non-standard error codes nội bộ**:

| Code | Ý nghĩa |
| --- | --- |
| `495` | Xảy ra lỗi xác minh client certificate |
| `496` | Client không trình bày certificate bắt buộc |
| `497` | HTTP plaintext gửi tới HTTPS port |

Những mã này có thể được dùng với `error_page`, nhưng **không mặc định client luôn nhìn thấy 495/496**: một số tình huống kết thúc ở TLS alert; tình huống khác được ánh xạ sang HTTP `400` hay trang lỗi do Nginx cấu hình.

Ví dụ minh họa tùy biến thông báo ở `server` TLS:

```nginx
error_page 495 496 =403 /mtls-failed;

location = /mtls-failed {
    internal;
    default_type text/plain;
    return 403 "Client certificate missing or invalid";
}
```

Một client không tin chứng chỉ **server** có thể từ chối handshake trước khi nhận HTTP response; mapping HTTP ở Nginx không thể ép client đó hiển thị trang giải thích.

Nếu handshake không tới được HTTP request, **access log có thể hoàn toàn vắng dòng tương ứng**. Cần kiểm tra error log và công cụ phân tích TLS, không kết luận Nginx không được kết nối chỉ vì thiếu access log.

## 15. Khi có CDN/LB phía trước: điểm kết thúc TLS quyết định ai xác minh

```mermaid
flowchart LR
    C["Client certificate"]
    LB["CDN/LB<br/>TLS termination"]
    N["Nginx HTTP"]
    B["Backend"]
    C -->|"mTLS tại LB"| LB
    LB -->|"HTTP mới"| N
    N --> B
```

Nếu LB đã kết thúc TLS và xác minh client certificate, Nginx phía sau **không có client certificate của phiên TLS gốc** trong kết nối LB → Nginx. Thêm `ssl_verify_client on` vào một listener chỉ nhận HTTP từ LB sẽ không “đọc ngược” chứng chỉ client.

Ba lựa chọn phổ biến:

1. **Nginx trực tiếp là mTLS endpoint**: TLS client đi tới Nginx, Nginx tự kiểm tra client cert.
2. **LB/CDN là mTLS endpoint**: LB xác minh, chỉ chuyển identity assertion tới Nginx qua kênh tin cậy và có kiểm soát.
3. **TLS passthrough qua LB**: Nginx mới là endpoint TLS/mTLS thật sự.

**Không tin `X-Client-Cert: ...` hoặc `X-MTLS-Verify: SUCCESS` từ Internet.** Client có thể tự đặt header HTTP như vậy. Nếu TLS termination ở LB, phải dùng network ACL, mTLS giữa proxy, xóa/ghi đè header tại LB và hạn chế đường đi bypass. PROXY protocol có thể truyền thông tin kết nối ở một số hạ tầng, nhưng **không đồng nghĩa Nginx đã xác thực certificate của client gốc**.

## 16. mTLS không thay thế xác thực và bảo vệ nghiệp vụ

| Bài toán | Tại sao mTLS chưa đủ? | Biện pháp bổ sung |
| --- | --- | --- |
| API authorization | Cert hợp lệ không chỉ rõ quyền/tenant | Identity mapping, RBAC/ABAC, scopes |
| Chống tạo giao dịch trùng | TLS không ngăn client hợp lệ gửi request lặp | Idempotency key, transaction validation |
| Rate limiting | Client có cert vẫn có thể gây tải lớn | `limit_req`, `limit_conn`, quota, WAF |
| Bảo vệ backend | mTLS ngoài có thể kết thúc tại Nginx | TLS/mTLS upstream theo threat model |
| Thu hồi key lộ | Cert còn hạn không đồng nghĩa còn được phép | CRL/OCSP, denylist, rotation |
| Cache API cá nhân hóa | Proxy có thể cache nhầm người dùng | Cache key/bypass đúng authorization |
| WebSocket | Handshake TLS không tự bật HTTP Upgrade | `Upgrade`/`Connection`, timeout và authz |
| gRPC | TLS client auth không biến HTTP/1.1 thành gRPC | `grpc_pass`, HTTP/2, metadata/permissions |
| Audit | Cert không tự cung cấp log nghiệp vụ chính xác | User/device registry và audit policy |

Tại `proxy_cache`, không dùng việc client **đã mTLS thành công** như một tín hiệu để cache chung tất cả nội dung của người dùng. Response chứa token, thông tin tài khoản hoặc dữ liệu tenant phải tuân theo chính sách private cache/no-store/bypass và cache key phù hợp.

## 17. Lab mTLS: chuẩn bị môi trường và sơ đồ thử nghiệm

Lab dùng Nginx, OpenSSL và `curl` trên Linux hoặc một môi trường Unix tương tự. Thực hành trong **môi trường được cấp phép**, không triển khai chứng chỉ tự ký lab cho API production.

Thiết kế:

```text
Client curl
  ├─ trust CA lab để verify cert Nginx
  ├─ client/client.crt + client/client.key
  │
  └── mTLS HTTPS (127.0.0.1:8443)
          |
          v
       Nginx
          ├─ server/server.crt + server/server.key
          ├─ trust ca/ca.crt để verify client
          └─ /whoami: chỉ trả metadata tối thiểu
```

**Yêu cầu tối thiểu:**

- Nginx có `ngx_http_ssl_module`.
- OpenSSL phiên bản hỗ trợ `-addext` và các lệnh sử dụng dưới đây (ví dụ OpenSSL 1.1.1+).
- `curl` hỗ trợ `--cacert`, `--cert`, `--key` và `--resolve`.
- Có quyền cấu hình Nginx trên máy lab; HTTPS listener `127.0.0.1:8443` chưa bị chiếm.
- Đã hiểu rằng server certificate và client certificate phải có mục đích sử dụng thích hợp.

Để tránh ghi đè file ngoài bài lab, tạo **thư mục riêng ở home**:

```bash
mkdir -p "$HOME/mtls-nginx-lab/ca" \
         "$HOME/mtls-nginx-lab/server" \
         "$HOME/mtls-nginx-lab/client"

cd "$HOME/mtls-nginx-lab"
umask 077
```

`umask 077` giúp tệp mới được tạo có quyền riêng tư ngay từ đầu. Các lệnh trong bài là **ví dụ người học tự chạy**, không phải các thao tác mà worker đang thực hiện trên project dữ liệu.

## 18. Tạo CA lab: nguồn tin cậy cho chứng chỉ thử nghiệm

Sinh một root CA **chỉ dành cho lab**:

```bash
openssl req -x509 -newkey rsa:3072 -nodes -sha256 \
  -days 30 \
  -keyout ca/ca.key \
  -out ca/ca.crt \
  -subj "/CN=mTLS-Lab-CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

Kết quả:

- `ca/ca.crt`: certificate CA **công khai** dùng làm trust anchor trong lab.
- `ca/ca.key`: private key của CA **rất nhạy cảm**, không gửi cho client như một thành phần authentication.
- `-days 30`: CA lab ngắn hạn; không phải đề xuất về tuổi thọ CA production.
- `-nodes`: key không mã hóa passphrase cho tiện lab; **không áp dụng cho khóa CA production** nếu không có giải pháp bảo vệ thay thế như HSM/secret manager.

Xem thông tin CA:

```bash
openssl x509 -in ca/ca.crt -noout \
  -subject -issuer -dates -text
```

Tìm `Basic Constraints: CA:TRUE` và `Key Usage` cho phép ký certificate. Nếu CA bị compromise, mọi certificate dựa trên CA đó có thể bị giả; đó là lý do lab tách riêng hoàn toàn khỏi trust sản xuất.

**Giới hạn mô hình:** Production thường dùng Root CA offline, intermediate CA, policy và audit cấp phát; lab cố tình dùng cùng một CA đơn giản để dễ tái hiện.

## 19. Tạo server certificate đúng hostname và `serverAuth`

Client sẽ gọi hostname `mtls.example.test`. Server certificate phải có **SAN DNS** cho hostname ấy.

### Bước 1 — Tạo private key và CSR

```bash
openssl req -new -newkey rsa:3072 -nodes -sha256 \
  -keyout server/server.key \
  -out server/server.csr \
  -subj "/CN=mtls.example.test"
```

### Bước 2 — Khai báo extensions

Tạo file `server/server.ext` trong thư mục lab:

```bash
cat > server/server.ext <<'EOF'
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = DNS:mtls.example.test
EOF
```

### Bước 3 — CA ký CSR

```bash
openssl x509 -req \
  -in server/server.csr \
  -CA ca/ca.crt \
  -CAkey ca/ca.key \
  -CAcreateserial \
  -out server/server.crt \
  -days 7 -sha256 \
  -extfile server/server.ext
```

OpenSSL tạo một serial-state file cho CA, thường là `ca/ca.srl`, để phát hành cert tiếp theo không dùng trùng serial. Production cần **CA database** và quy trình serial/issuance chặt chẽ thay vì dùng các lệnh lab đơn giản.

### Bước 4 — Xác minh server cert

```bash
openssl x509 -in server/server.crt -noout \
  -subject -issuer -dates -ext subjectAltName \
  -ext extendedKeyUsage

openssl verify -CAfile ca/ca.crt \
  -purpose sslserver server/server.crt
```

Kết quả xác minh thành công thường có `server/server.crt: OK`. Nếu certificate thiếu `SAN: DNS:mtls.example.test`, một client hiện đại có thể từ chối do không khớp hostname dù `CN` có vẻ đúng.

## 20. Tạo client certificate có mục đích `clientAuth`

### Bước 1 — Tạo client key/CSR

```bash
openssl req -new -newkey rsa:3072 -nodes -sha256 \
  -keyout client/device-001.key \
  -out client/device-001.csr \
  -subj "/CN=lab-device-001"
```

Certificate client có thể gắn với thiết bị, workload hoặc người sử dụng theo chính sách CA. Lab dùng CN `lab-device-001` để dễ quan sát; production không nên mặc định chỉ dùng CN để quyết định tài khoản.

### Bước 2 — Khai báo extensions

```bash
cat > client/client.ext <<'EOF'
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = clientAuth
EOF
```

### Bước 3 — Ký client certificate

```bash
openssl x509 -req \
  -in client/device-001.csr \
  -CA ca/ca.crt \
  -CAkey ca/ca.key \
  -CAserial ca/ca.srl \
  -out client/device-001.crt \
  -days 7 -sha256 \
  -extfile client/client.ext
```

### Bước 4 — Kiểm tra chain và mục đích chứng chỉ

```bash
openssl x509 -in client/device-001.crt -noout \
  -subject -issuer -serial -dates \
  -ext extendedKeyUsage

openssl verify -CAfile ca/ca.crt \
  -purpose sslclient client/device-001.crt
```

Nếu hiện `client/device-001.crt: OK`, điều đó xác nhận công cụ OpenSSL có thể xây dựng và kiểm tra chain/mục đích chứng chỉ theo chính sách đang dùng. Tuy nhiên, **đây chưa phải bằng chứng Nginx đã yêu cầu và xác minh cert khi client kết nối**; bước tiếp theo sẽ thử trên listener thật.

Giữ `client/device-001.key` trên phía client trong triển khai thật. Lab dùng chung host để đơn giản hóa thao tác, nhưng không nên đưa private key client lên Nginx production chỉ vì Nginx cần xác minh cert: **Nginx chỉ cần tin CA client**.

## 21. Cài chứng chỉ lab và chạy Nginx yêu cầu mTLS

### Bước 1 — Chỉ cài những tệp Nginx cần

```bash
sudo install -d -m 700 /etc/nginx/mtls-lab

sudo install -m 644 ca/ca.crt \
  /etc/nginx/mtls-lab/client-ca.crt

sudo install -m 644 server/server.crt \
  /etc/nginx/mtls-lab/server.crt

sudo install -m 600 server/server.key \
  /etc/nginx/mtls-lab/server.key
```

**Không cài `ca/ca.key` hoặc `client/device-001.key` vào thư mục config Nginx**: private key CA và client không cần thiết để Nginx kiểm tra mTLS phía ngoài. Server key cần được master process đọc; trong nhiều cài đặt master chạy quyền cao để đọc khóa lúc khởi động/reload.

### Bước 2 — Cấu hình HTTPS mTLS riêng trên loopback

Đặt khối `server` sau đây trong một file site **đã được include trong `http`** của Nginx (không lồng thêm `http { ... }`):

```nginx
server {
    listen 127.0.0.1:8443 ssl;
    server_name mtls.example.test;

    ssl_certificate     /etc/nginx/mtls-lab/server.crt;
    ssl_certificate_key /etc/nginx/mtls-lab/server.key;

    ssl_client_certificate /etc/nginx/mtls-lab/client-ca.crt;
    ssl_verify_client on;
    ssl_verify_depth 2;

    ssl_protocols TLSv1.2 TLSv1.3;

    # Chỉ trong lab: endpoint quan sát metadata TLS.
    location = /whoami {
        default_type text/plain;
        return 200 "verify=$ssl_client_verify subject=$ssl_client_s_dn serial=$ssl_client_serial";
    }
}
```

**Chú ý:** `127.0.0.1:8443` giữ lab chỉ trong host. Trên container riêng, bạn cần điều chỉnh cấu hình listener/network cẩn thận. Nếu đã có cấu hình khác lắng nghe cổng đó, Nginx sẽ báo port conflict khi khởi động/reload. Trong production, endpoint trả subject/serial trực tiếp cho client thường không cần thiết; hãy xóa endpoint debug sau khi học.

### Bước 3 — Kiểm tra trước khi reload

```bash
sudo nginx -t
sudo nginx -T
```

Chỉ khi `nginx -t` đạt:

```bash
sudo systemctl reload nginx
```

Nếu môi trường không dùng systemd, reload theo service manager/container thực tế. `nginx -T` có thể in cấu hình nhạy cảm, nên không đưa toàn bộ output lên hệ thống công cộng.

### Bước 4 — Xem certificate thực sự được Nginx phục vụ

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername mtls.example.test \
  -CAfile ca/ca.crt \
  -verify_hostname mtls.example.test \
  -verify_return_error
```

Lệnh này giúp xem server certificate chain và handshake. Vì Nginx yêu cầu client cert, kết nối có thể bị từ chối sau bước kiểm tra server nếu chưa cung cấp cert. **Thất bại do thiếu client cert không tự chứng minh certificate server sai**; cần phân biệt dòng verify server với alert liên quan client.

## 22. Kiểm thử tích cực và tiêu cực bằng `curl`

Trong terminal đứng tại `$HOME/mtls-nginx-lab`, dùng `--resolve` để ánh xạ hostname về loopback. Quan trọng: gọi bằng hostname đúng SAN, **không gọi `https://127.0.0.1:8443` rồi bỏ qua hostname verification**.

### Trường hợp 1 — Có client cert hợp lệ

```bash
curl -v --noproxy '*' \
  --cacert ca/ca.crt \
  --cert client/device-001.crt \
  --key client/device-001.key \
  --resolve mtls.example.test:8443:127.0.0.1 \
  https://mtls.example.test:8443/whoami
```

Kết quả HTTP thành công thường chứa nội dung tương đương:

```text
verify=SUCCESS subject=CN=lab-device-001 serial=...
```

`serial` là số mà CA đã cấp, khác giữa môi trường. `SUCCESS` nghĩa Nginx xác minh certificate của client theo cấu hình; không chứng minh client có mọi quyền nghiệp vụ.

### Trường hợp 2 — Không gửi client certificate

```bash
curl -v --noproxy '*' \
  --cacert ca/ca.crt \
  --resolve mtls.example.test:8443:127.0.0.1 \
  https://mtls.example.test:8443/whoami
```

Khi `ssl_verify_client on`, request không được phép vào `/whoami` như client có cert hợp lệ. Biểu hiện có thể là **TLS alert hoặc HTTP error response** tùy TLS version, thư viện TLS và cách Nginx xử lý; không ép phải thấy đúng status `496` bên ngoài.

### Trường hợp 3 — Client cert không được CA tin cậy ký

Tạo một chứng chỉ thử nghiệm riêng, không do `ca/ca.key` của lab ký:

```bash
openssl req -x509 -newkey rsa:3072 -nodes -sha256 \
  -keyout client/untrusted.key \
  -out client/untrusted.crt \
  -days 2 \
  -subj "/CN=untrusted-lab-device" \
  -addext "extendedKeyUsage=clientAuth"
```

Thử gọi:

```bash
curl -v --noproxy '*' \
  --cacert ca/ca.crt \
  --cert client/untrusted.crt \
  --key client/untrusted.key \
  --resolve mtls.example.test:8443:127.0.0.1 \
  https://mtls.example.test:8443/whoami
```

Certificate này không tạo chain tới trusted client CA của Nginx; request phải bị từ chối theo chính sách `ssl_verify_client on`. Thông báo cụ thể có thể phụ thuộc cách OpenSSL báo lỗi chain/issuer.

### Trường hợp 4 — Client không tin server certificate

Bỏ `--cacert ca/ca.crt` và chạy trong một môi trường chưa cài CA lab:

```bash
curl -v --noproxy '*' \
  --cert client/device-001.crt \
  --key client/device-001.key \
  --resolve mtls.example.test:8443:127.0.0.1 \
  https://mtls.example.test:8443/whoami
```

Client có thể thất bại vì không xây được chain tới CA tin cậy **phía server**. Dù client certificate hợp lệ, mTLS vẫn không thành công khi **chiều client xác minh Nginx** thất bại. Nếu môi trường đã tin CA lab từ trước, kết quả thử sẽ khác; cần kiểm tra trust store thực tế.

### Bảng kỳ vọng và cách đọc kết quả

| Trường hợp | Client kiểm tra server? | Nginx kiểm tra client? | Kỳ vọng |
| --- | --- | --- | --- |
| Client cert hợp lệ + `--cacert` đúng | Đạt | Đạt | HTTP response từ `/whoami`, verify SUCCESS |
| Không có client cert | Có thể đạt | Không đạt vì thiếu cert | Không được vào endpoint |
| Cert client từ CA khác | Có thể đạt | Không đạt vì chain không tin | Không được vào endpoint |
| Client không tin server CA | Không đạt | Không đủ để kết luận | Client từ chối server |
| Đặt `--insecure`/`-k` | Bỏ xác minh server | Có thể vẫn kiểm tra client | **Không phải phép thử mTLS an toàn hai chiều** |

**Không dùng `curl -k` để “chữa” lỗi**. Nếu nó làm một phép thử thành công, đó là dấu hiệu đã vô hiệu hóa một phần quan trọng của xác thực, không phải cấu hình production đã đúng.

## 23. Dùng `openssl s_client` và log để khoanh vùng lỗi

`curl` rất hữu ích cho test HTTP sau TLS; `openssl s_client` giúp quan sát handshake và chain ở cấp thấp hơn. Một phép thử có **đúng cả server CA lẫn client certificate**:

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername mtls.example.test \
  -CAfile ca/ca.crt \
  -verify_hostname mtls.example.test \
  -verify_return_error \
  -cert client/device-001.crt \
  -key client/device-001.key \
  -state
```

Hãy quan sát:

- Certificate server được trình bày cho hostname nào? SAN có khớp không?
- Kết quả xác minh server chain (`Verify return code`) là gì?
- Client cert có được lựa chọn và gửi đúng lúc Nginx yêu cầu không?
- TLS version/cipher suite và các alerts nếu handshake thất bại?
- Sau khi TLS thành công, Nginx có nhận được HTTP request đúng định dạng hay chưa?

`s_client` có thể chờ input sau handshake. Để gửi HTTP request thủ công khi đã kết nối, nhập:

```http
GET /whoami HTTP/1.1
Host: mtls.example.test
Connection: close

```

Cần có dòng trống cuối để hoàn tất HTTP request. Với script test tự động, `curl` dễ sử dụng hơn.

### Mã lỗi và nguyên nhân thường gặp

| Hiện tượng | Giả thuyết | Cách kiểm tra |
| --- | --- | --- |
| `nginx -t`: không đọc được `server.key` | Sai path, permission hoặc owner | Xem `ssl_certificate_key`, quyền filesystem, service user |
| `curl` báo `certificate verify failed` trước HTTP | Client không tin server CA, hostname sai, cert hết hạn hoặc chain thiếu | `--cacert`, SAN, `openssl verify` và expiry |
| Request thiếu cert bị từ chối | `ssl_verify_client on` đang hoạt động | Thử có/không cert với cùng server trust |
| Cert hợp lệ do CA khác ký vẫn bị từ chối | CA client chưa được Nginx tin | Xem `ssl_client_certificate`/`ssl_trusted_certificate` và chain |
| `client certificate verify error` | Chain, depth, expiry, mục đích sử dụng, revocation | Error log, `ssl_verify_depth`, `clientAuth`, CA/CRL |
| Browser không hiển thị cert để chọn | CertificateRequest/CA names không phù hợp, cert chưa được cài vào store | `ssl_client_certificate`, browser store, EKU, SNI |
| Thêm `ssl_verify_client` trong `location` báo lỗi | Sai context | Đưa lên `http`/`server`; dùng host riêng hoặc optional policy |
| `$ssl_client_verify=NONE` trong public route | `optional` và client không gửi cert | Đây có thể đúng theo thiết kế; private route phải tự chặn |
| Backend nhận `X-MTLS-Verify: SUCCESS` khi gọi trực tiếp | Backend tin header giả từ client | Chặn backend public, chỉ cho proxy tạo/ghi đè identity |
| Backend trả `502` mặc dù handshake mTLS ngoài đạt | Lỗi upstream, network, TLS trong hoặc backend chết | `$upstream_addr`, proxy error log, `proxy_pass` |
| Browser HTTPS qua CDN nhưng Nginx không thấy client cert | TLS termination ở CDN/LB | Xem điểm kết thúc TLS và trusted metadata path |
| Một số cert bị từ chối sau nâng CA | Intermediate không đầy đủ, trust rotation chưa thống nhất | Kiểm tra tất cả replicas, CA chain, verify depth |
| Cert bị thu hồi vẫn vào được | CRL/OCSP/registry chưa cập nhật hoặc session/reuse policy | Kiểm tra revocation pipeline, cache, thời gian và access log |
| `ssl_verify_client optional` nhưng cert lỗi vẫn bị từ chối | optional vẫn **xác minh cert nếu được gửi** | Đừng hiểu optional là accept-all |
| Thử `curl -k` lại thành công | Bỏ bước client xác minh server | Kiểm tra CA/hostname, không chấp nhận làm giải pháp |

**Thứ tự chẩn đoán khuyến nghị:** xác minh DNS/IP/port → SNI/server certificate/CA từ phía client → kiểm tra client certificate/CA/chain/expiry tại Nginx → xác định `$ssl_client_verify` → HTTP authorization → kết nối backend. Cách này tránh đổi timeout hoặc bật tắt một tính năng không liên quan tới lớp gây lỗi.

### Hai góc nhìn không được trộn

- **`$ssl_client_verify`** là kết quả Nginx kiểm tra **client certificate của kết nối tới Nginx**.
- **`proxy_ssl_verify`** là cấu hình Nginx kiểm tra **server certificate của upstream** trên kết nối HTTPS nội bộ.

Chúng là hai hệ xác minh khác nhau. Một dòng `proxy_ssl_verify off` không sửa mTLS client; nó chỉ vô hiệu hóa xác minh chứng chỉ backend và có thể tạo lỗ hổng MITM ở chặng nội bộ.

## 24. Bài tập suy luận và đáp án gợi ý

**Bài 1 — TLS một chiều.** Một API dùng HTTPS với certificate hợp lệ cho server nhưng không có `ssl_verify_client`. API đã có mTLS chưa?

*Gợi ý:* Chưa. Client xác minh server, nhưng Nginx chưa bắt buộc xác minh client certificate.

**Bài 2 — Hai trust store.** Client tin CA cấp server certificate, Nginx lại không tin CA đã cấp client certificate. Handshake có thể được chấp nhận đầy đủ không?

*Gợi ý:* Không nếu `ssl_verify_client on`. Hai chiều xác minh đều cần đạt; trust store phía client khác trust store ở Nginx.

**Bài 3 — Chứng chỉ hợp lệ và phân quyền.** Client có certificate hợp lệ, `$ssl_client_verify=SUCCESS`. Client có được phép truy cập mọi tenant không?

*Gợi ý:* Không. Mỗi cert cần ánh xạ tới principal/scope/tenant và backend vẫn phải kiểm tra authorization.

**Bài 4 — Cấp `ssl_client_certificate` sai.** Có nên đặt đường dẫn `client/device-001.crt` vào `ssl_client_certificate` để Nginx xác minh mọi client?

*Gợi ý:* Thông thường không. Directive này chỉ tới trusted CA certificates dùng để xác minh client chain, không phải danh sách tùy ý các leaf client cert.

**Bài 5 — `on` và `optional`.** Với `optional`, client không gửi cert có thể đi tới public route không? Client gửi cert sai thì sao?

*Gợi ý:* Không có cert có thể vào public route; cert hiện diện vẫn phải được xác minh, có thể bị từ chối nếu sai.

**Bài 6 — `optional_no_ca`.** Có phải chỉ cần client gửi bất kỳ self-signed cert nào là đã được Nginx chứng nhận là client tin cậy?

*Gợi ý:* Không. Chế độ này dành cho trường hợp thành phần ngoài Nginx tự làm certificate verification đầy đủ.

**Bài 7 — Location-based mTLS.** Có thể đặt `ssl_verify_client on;` bên trong `location /admin/` để browser chỉ được hỏi certificate khi gọi `/admin/` không?

*Gợi ý:* Không. Directive có ngữ cảnh `http`/`server`; TLS handshake diễn ra trước khi Nginx biết URI. Cân nhắc hostname riêng hoặc optional với kiểm tra route.

**Bài 8 — Backend identity.** Backend mở public và tin `X-MTLS-Verify: SUCCESS`. Có rủi ro không?

*Gợi ý:* Có. Client trực tiếp có thể giả header; phải kiểm soát đường vào backend, Nginx ghi đè header và backend chỉ tin proxy đã xác thực.

**Bài 9 — TLS trong và ngoài.** Nginx `ssl_verify_client on`, sau đó `proxy_pass http://backend;`. Chặng tới backend có được mã hóa không?

*Gợi ý:* Không. mTLS ngoài không tự mã hóa chặng HTTP nội bộ; dùng HTTPS/mTLS upstream nếu threat model cần.

**Bài 10 — CA bị lộ key.** Khi CA client private key bị lộ, chỉ đổi `ssl_verify_depth` có ngăn certificate giả không?

*Gợi ý:* Không. Cần lập tức ứng phó CA compromise, thay trust, thu hồi/denylist, phát hành lại certificate và bảo vệ hệ thống.

**Bài 11 — Hạn dùng.** Client certificate đã hết hạn nhưng backend vẫn có account hợp lệ. mTLS có nên cho qua không?

*Gợi ý:* Không theo chính sách xác minh certificate thông thường. Account còn quyền không thay thế việc TLS cert hợp lệ; cần renew đúng quy trình.

**Bài 12 — Chứng chỉ của LB.** Client mTLS tới load balancer; LB terminate TLS rồi proxy HTTP đến Nginx. `ssl_client_verify` tại Nginx có tự mô tả client gốc không?

*Gợi ý:* Không. Nginx không tham gia handshake gốc; metadata cần được LB xác thực và chuyển trong kênh tin cậy.

**Bài 13 — Mã lỗi 495/496.** Nếu client không có certificate và `curl` báo TLS alert thay vì HTTP 496, cấu hình chắc chắn sai không?

*Gợi ý:* Không. 495/496 là mã lỗi nội bộ của Nginx; biểu hiện với client tùy giai đoạn handshake/cấu hình TLS/HTTP error mapping.

**Bài 14 — Cookie và certificate.** Một user xác thực bằng certificate device nhưng ứng dụng vẫn có session cookie. Nên bỏ luôn các kiểm tra session/CSRF/authorization?

*Gợi ý:* Không. mTLS bảo vệ kết nối và client identity; cơ chế session/nghiệp vụ và chống lạm dụng cần được thiết kế riêng.

**Bài 15 — Kiểm thử hai chiều.** Chỉ gọi `curl --cert client.crt --key client.key -k` và nhận HTTP 200 có chứng minh mTLS an toàn đầy đủ không?

*Gợi ý:* Không. `-k` bỏ kiểm tra server certificate. Dùng `--cacert`/trust store hợp lệ và kiểm tra client certificate thật được Nginx xác minh.

## 25. Checklist production và kết luận

Đối chiếu trước khi đưa một mTLS endpoint vào vận hành:

- [ ] Xác định **điểm kết thúc TLS thật**: Nginx hay CDN/LB.
- [ ] Đảm bảo certificate server khớp SAN/hostname, có chain đầy đủ, private key được bảo vệ.
- [ ] Có **CA client tin cậy** và quy trình cấp phát certificate với EKU/key usage phù hợp.
- [ ] Chọn `ssl_verify_client on` cho hostname/port bắt buộc mTLS; không đặt sai trong `location`.
- [ ] Với `optional`, kiểm tra `$ssl_client_verify` trên route nhạy cảm và chấp nhận tác động ở handshake toàn hostname.
- [ ] Không dùng `optional_no_ca` nếu không có bộ phận xác minh cert độc lập đáng tin.
- [ ] Đặt `ssl_verify_depth` tương ứng độ sâu chain thực và quản lý intermediate CA đúng.
- [ ] Bảo vệ CA private key, client private keys, secrets và đường dẫn Nginx được phép đọc.
- [ ] Ánh xạ issuer+serial hoặc certificate identity tương đương tới principal/tenant đã đăng ký.
- [ ] Thực thi **authorization** riêng, không cấp quyền chỉ vì `SUCCESS`.
- [ ] Chặn đường bypass đến backend; Nginx ghi đè mọi trusted identity headers theo hợp đồng.
- [ ] Nếu cần bảo vệ chặng trong, dùng TLS/mTLS upstream và kiểm tra certificate của backend.
- [ ] Có kế hoạch rotate/renew cert trước hạn, CRL/OCSP/denylist khi cần và quy trình ứng cứu mất key.
- [ ] Bảo đảm tất cả Nginx replicas có trust/revocation policy đồng nhất.
- [ ] Dùng `curl`/`openssl` kiểm tra cả hai chiều, không dùng `-k` để nghiệm thu.
- [ ] Test tối thiểu **có cert hợp lệ**, **không cert**, **cert CA lạ**, **client không tin server**, **cert hết hạn/thu hồi**.
- [ ] Theo dõi expiry, handshake failures, authorization failures, latency và số connection; bảo vệ log khỏi dữ liệu nhạy cảm.
- [ ] Với gRPC/WebSocket, kiểm tra proxy protocol/upgrade và access policy riêng sau khi mTLS hoàn tất.
- [ ] Kiểm tra cấu hình bằng `nginx -t` trước reload; bảo đảm có rollback khi CA/trust thay đổi.

**Kết luận:** mTLS giữa client và Nginx là cơ chế **xác thực hai chiều ở tầng TLS**. Client phải xác minh certificate của Nginx; Nginx yêu cầu và xác minh certificate của client thông qua CA trust và chính sách `ssl_verify_client`. Khi đó Nginx có thể dùng thông tin TLS đã xác minh để kết nối danh tính client với authorization tại backend. Nhưng mTLS **không tự phân quyền**, **không tự mã hóa chặng Nginx → backend** và **không thay thế quản lý PKI**.

Ba câu hỏi cần luôn trả lời khi triển khai: **ai kết thúc TLS, ai xác minh chứng chỉ của ai, và quyền gì được cấp sau khi xác minh?** Nếu phân biệt đúng ba câu hỏi này, việc cấu hình, kiểm thử và chẩn đoán mTLS sẽ rõ ràng hơn nhiều.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): `ssl_client_certificate`, `ssl_trusted_certificate`, `ssl_verify_client`, `ssl_verify_depth`, `ssl_crl`, `ssl_ocsp`, các biến client certificate và lỗi 495/496.
- [NGINX — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS endpoint, certificate/private key, SNI và chain.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_set_header`, HTTPS upstream và `proxy_ssl_verify`.
- [NGINX — ngx_stream_ssl_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_module.html): TLS verification ở stream context khi dùng L4.
- [OpenSSL — s_client manual](https://docs.openssl.org/master/man1/openssl-s_client/): kiểm tra TLS handshake và certificate.
- [OpenSSL — verify manual](https://docs.openssl.org/master/man1/openssl-verify/): xác minh certificate chain và mục đích sử dụng.
- [RFC 5280 — Internet X.509 Public Key Infrastructure](https://www.rfc-editor.org/rfc/rfc5280): chứng chỉ, certificate paths và revocation.



