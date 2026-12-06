# Xử lý chứng thư hết hạn, sai tên miền hoặc thiếu chuỗi tin cậy trong Nginx

Trong chương **TLS và HTTPS** của module **NETWORK_PROXY_NGINX**, Nginx có thể phục vụ nhiều tên miền HTTPS, kết thúc TLS từ trình duyệt và tạo một kết nối TLS mới đến backend. Khi đó, một lỗi chứng thư (certificate) có thể khiến người dùng không truy cập được website **ngay cả khi backend vẫn khỏe và cấu hình `proxy_pass` không thay đổi**.

Ba nhóm sự cố thường gặp là:

1. **Chứng thư hết hạn hoặc chưa có hiệu lực:** thời điểm hiện tại nằm ngoài khoảng hiệu lực `notBefore`–`notAfter`.
2. **Chứng thư sai tên miền:** tên trong URL mà client yêu cầu không được danh sách Subject Alternative Name (SAN) của chứng thư bao phủ.
3. **Thiếu chuỗi tin cậy:** server gửi không đủ chứng thư trung gian, hoặc client không có/không tin CA cần thiết để xây dựng đường tin cậy từ chứng thư server đến một trust anchor.

Các nhóm lỗi này có thể xảy ra ở chặng **client → Nginx** hoặc ở chặng **Nginx → HTTPS upstream**. Cách xử lý khác nhau: gia hạn chứng thư, chọn đúng certificate theo SNI, gửi đầy đủ intermediate CA, cập nhật trust store hoặc cấu hình tên/xác minh TLS của upstream.

Bài học kết nối chẩn đoán TLS với thực hành Nginx làm web server và reverse proxy sử dụng virtual host, `location`, `upstream`, cân bằng tải và HTTPS. Nội dung còn áp dụng khi bảo vệ cache, WebSocket (WSS), gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và các backend có TLS riêng. **Không sử dụng cách tắt xác minh TLS như giải pháp sản xuất**; mục tiêu là tìm nguyên nhân và khôi phục kết nối đã được xác minh đúng danh tính.

## Mục tiêu học tập

Sau khi học, bạn có thể:

- Mô tả vai trò của leaf certificate, intermediate CA, root CA, SAN, thời hạn và private key.
- Phân biệt lỗi hết hạn, sai tên miền và thiếu chain bằng bằng chứng từ `openssl`, `curl` và trình duyệt.
- Phân tích chứng thư **thực sự được gửi** cho một hostname/SNI trên từng địa chỉ IPv4/IPv6.
- Sử dụng `ssl_certificate` với file fullchain và `ssl_certificate_key` đúng cặp; hiểu khác biệt với `ssl_trusted_certificate`.
- Chẩn đoán và cấu hình TLS xác minh ở chặng Nginx → HTTPS backend bằng `proxy_ssl_*`.
- Thực hiện một lab với CA gốc, intermediate CA và leaf certificate tự tạo để chứng minh lỗi thiếu intermediate và sai SAN.
- Thiết kế quy trình gia hạn, triển khai, xác minh sau reload, theo dõi hết hạn và rollback có kiểm soát.

## 1. HTTPS xác minh điều gì?

Khi client gọi `https://app.example.test`, quá trình TLS không chỉ tạo một kênh mã hóa. Client còn cần kiểm tra rằng **máy chủ đang kết nối thực sự có danh tính được phép cho hostname trong URL**.

```mermaid
sequenceDiagram
    participant C as Browser / curl
    participant N as Nginx HTTPS
    participant A as CA / Trust Store
    C->>N: TCP 443 + TLS ClientHello, SNI app.example.test
    N-->>C: Certificate leaf + intermediates
    Note over C: Kiểm tra SAN, thời hạn, chữ ký, chuỗi CA và chính sách TLS
    C->>A: Tham chiếu trust anchors đã có trên client
    Note over C: Chỉ gửi HTTP request nếu xác minh thành công hoặc được cho phép rõ
    C->>N: GET / HTTP/1.1, Host: app.example.test
    N-->>C: HTTP response / reverse proxy result
```

Điều quan trọng là **certificate được gửi trong TLS handshake, trước khi Nginx xử lý HTTP request**. Vì vậy, khi certificate sai hoặc hết hạn, client có thể dừng ngay tại TLS và không gửi bất kỳ `GET` nào. Trong trường hợp ấy, access log HTTP của Nginx có thể không có dòng request tương ứng.

### 1.1. Các điều kiện cơ bản để client chấp nhận certificate

Một TLS client tuân thủ chính sách xác minh thông thường cần xét ít nhất:

- Certificate còn trong khoảng hiệu lực.
- SAN chứa hostname phù hợp với URL hoặc định danh IP phù hợp nếu truy cập qua IP literal.
- Chữ ký và chuỗi CA dẫn tới một **root/trust anchor được client tin**.
- Certificate và các CA có quyền sử dụng phù hợp cho TLS server (như Extended Key Usage `serverAuth` và các ràng buộc CA liên quan).
- Certificate chưa bị từ chối bởi chính sách bảo mật của client, chẳng hạn thuật toán yếu hoặc cơ chế trạng thái thu hồi mà client thực thi.
- Server chứng minh sở hữu private key tương ứng trong TLS handshake.
- Giao thức/cipher được client và server hỗ trợ.

**Không phải mọi lỗi TLS đều thuộc ba loại trong bài.** Ví dụ hai đầu không có phiên bản TLS chung, key không khớp, OCSP lỗi, handshake bị firewall chặn hoặc không thể kết nối port 443 cũng có thể khiến HTTPS thất bại.

### 1.2. DNS, SNI, HTTP Host và SAN không phải một trường

| Thành phần | Ví dụ | Tác dụng |
|---|---|---|
| DNS `A` / `AAAA` | `app.example.test → 203.0.113.10` | Xác định IP kết nối |
| SNI | `app.example.test` | Chọn TLS virtual server/certificate trước HTTP |
| Certificate SAN | `DNS:app.example.test` | Ràng buộc certificate với hostname được xác minh |
| HTTP `Host` hoặc `:authority` | `app.example.test` | Chọn HTTP virtual host/route |
| `proxy_pass` | `http://app_backend` | Xác định backend HTTP sau khi TLS hoàn tất |

Dải `203.0.113.0/24` và các tên kết thúc `.test` trong bài chỉ dùng làm ví dụ. Không sao chép các IP mẫu thành địa chỉ triển khai thật.

## 2. Chuỗi chứng thư: leaf, intermediate, root

Chứng thư server thường là **leaf certificate**: ví dụ certificate cho `app.example.test`. Leaf được một CA trung gian ký; CA trung gian lại được ký bởi một root CA hoặc một CA khác cho đến trust anchor phù hợp.

```mermaid
flowchart TD
    R["Root CA<br/>được tin trên client"] --> I["Intermediate CA<br/>có quyền ký certificate"]
    I --> L["Leaf certificate<br/>SAN: app.example.test"]
    L --> N["Nginx HTTPS"]
    N --> C["TLS client xác minh chain"]
```

Một mô hình điển hình:

```text
Client trust store:
  Root CA                         (trust anchor đã có từ trước)

Nginx gửi trong TLS handshake:
  Leaf: app.example.test          (ssl_certificate)
  Intermediate CA                 (nối tiếp sau leaf)
```

Root CA thường **không cần** được Nginx gửi trong certificate chain vì client vốn phải có trust anchor tương ứng hoặc một đường tin cậy khác mà nó chấp nhận.

### 2.1. “Chain đầy đủ” không có nghĩa gửi mọi certificate tìm được

Đối với cấu hình Nginx thông thường, file `fullchain.pem` gồm:

```text
-----BEGIN CERTIFICATE-----
... leaf certificate cho app.example.test ...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
... intermediate CA ký leaf ...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
... intermediate cấp cao hơn, nếu cần ...
-----END CERTIFICATE-----
```

**Thứ tự quan trọng:** leaf ở đầu, rồi các intermediate thích hợp. Không đặt private key vào cùng file chain chỉ vì muốn gom file; private key nên nằm ở một đường dẫn được bảo vệ riêng.

Một số nền tảng có thể dựng chain theo cách khác hoặc tự tải intermediate, nhưng không được dựa vào khả năng này của một trình duyệt để kết luận server đã cấu hình đúng. Kiểm thử bằng công cụ với trust store được biết rõ.

### 2.2. Chứng thư trung gian khác root CA

| Loại | Ai thường giữ | Có gửi từ server? | Vai trò |
|---|---|---|---|
| Leaf/server certificate | Nginx | Có | Chứng minh hostname và public key của server |
| Intermediate CA | Nginx hoặc chuỗi đi kèm | Thường có | Nối leaf đến CA có đường tin cậy |
| Root CA/trust anchor | Trust store của client | Thường không cần gửi | Gốc được client tin tưởng |
| Private key | Chỉ server/hệ thống lưu secret được phép | **Không bao giờ gửi như certificate** | Chứng minh sở hữu key |

Một certificate self-signed dùng làm root CA không tự được các browser tin. Việc Nginx gửi root đó trong handshake **không ép client phải tin nó**.

## 3. Nhận biết nhanh ba nhóm lỗi

| Nhóm lỗi | Dấu hiệu thường gặp | Cần sửa gì? |
|---|---|---|
| Hết hạn | `notAfter` đã qua; trình duyệt báo certificate date invalid | Gia hạn/cấp lại, triển khai certificate mới và reload |
| Chưa hiệu lực | `notBefore` ở tương lai so với đồng hồ client | Kiểm tra clock và thời gian hiệu lực; cấp lại nếu sai |
| Sai hostname | SAN không chứa URL hostname; wrong/default certificate | Đúng `server_name`/SNI, certificate SAN và DNS/listener |
| Thiếu intermediate | Client không dựng được chain tới root tin cậy | Gửi leaf + các intermediate đúng thứ tự |
| CA gốc không được tin | Certificate từ private CA chưa được client chấp nhận | Cấu hình trust store **của client phù hợp**, hoặc dùng CA được tin |
| Key/certificate không khớp | Nginx không nạp được config hoặc handshake lỗi | Đúng cặp certificate/private key |
| Upstream TLS verify lỗi | Nginx trả 502 dù frontend HTTPS đúng | Kiểm tra TLS chặng Nginx → backend và trust/SNI |

Các trình duyệt có thể đặt tên lỗi khác nhau. `curl` thường báo một lỗi xác minh chứng thư tổng quát, nên phải dùng thêm `openssl` hoặc log để tìm nguyên nhân cụ thể.

**Không kết luận rằng certificate “đúng” chỉ vì có thể lấy được HTTP 200 bằng `curl -k`.** Tùy chọn `-k` bỏ xác minh, nên nó làm mất bước kiểm tra quan trọng nhất của bài.

## 4. Bước đầu: xác định TLS đang kết thúc ở đâu

Trước khi sửa file trong Nginx, cần vẽ đường đi thực tế:

```text
Mô hình A:
Browser --HTTPS--> Nginx --HTTP--> Backend

Mô hình B:
Browser --HTTPS--> CDN/LB --HTTP--> Nginx --HTTP--> Backend

Mô hình C:
Browser --HTTPS--> Nginx --HTTPS--> Backend

Mô hình D:
Browser --TLS passthrough--> TCP LB --> Nginx HTTPS
```

- Với **A**, certificate mà browser thấy thường do Nginx frontend cung cấp.
- Với **B**, certificate browser thấy thuộc CDN/LB, không phải HTTP origin Nginx.
- Với **C**, có **hai handshake TLS độc lập**: browser xác minh Nginx; Nginx có thể xác minh backend.
- Với **D**, TCP LB chuyển TLS handshake đến Nginx, nên Nginx vẫn trực tiếp chọn frontend certificate theo SNI.

Nếu người dùng gặp certificate sai trên URL công khai nhưng TLS được kết thúc ở CDN, sửa `ssl_certificate` trên Nginx HTTP origin **có thể không thay đổi gì**. Cần xử lý ở đúng TLS endpoint mà người dùng kết nối.

### 4.1. Kiểm tra DNS và nhiều endpoint

```bash
dig app.example.test A
dig app.example.test AAAA
```

Kết quả có thể có nhiều IP (IPv4/IPv6) hoặc địa chỉ CDN. Sau deploy, một số node có thể dùng certificate mới trong khi node khác còn certificate cũ.

Nếu muốn kiểm tra **một IP cụ thể** nhưng vẫn gửi đúng SNI và xác minh hostname công khai, dùng `curl --resolve`:

```bash
curl -v \
  --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/
```

`--resolve` chỉ điều hướng kết nối tới địa chỉ thử nghiệm; URL vẫn là `app.example.test` để client sử dụng hostname cho SNI/xác minh. Thay IP ví dụ bằng IP thật của endpoint muốn kiểm tra.

### 4.2. Không sửa bằng cách đoán từ certificate trên ổ đĩa

Một file `/etc/nginx/tls/new/fullchain.pem` có thể hợp lệ, nhưng Nginx đang chạy vẫn đang phục vụ certificate cũ vì:

- Chưa reload/restart instance đúng cách.
- `ssl_certificate` của virtual server đang trỏ tới file khác.
- Một listener IPv6 hoặc default virtual host chọn certificate khác.
- CDN/LB đã kết thúc TLS trước Nginx.
- Có nhiều Nginx nodes chưa cập nhật đồng đều.
- Các worker cũ và kết nối TLS đang sống trong giai đoạn graceful reload.

Muốn biết client thật sự nhận certificate nào, phải quan sát **certificate trên kết nối đến đúng hostname/IP/SNI**.

## 5. Lỗi 1: chứng thư hết hạn hoặc chưa có hiệu lực

Certificate X.509 có hai mốc thời gian:

- `notBefore`: thời điểm bắt đầu có hiệu lực.
- `notAfter`: thời điểm kết thúc hiệu lực.

Nếu thời điểm xác minh nằm ngoài khoảng này, TLS client có thể từ chối certificate.

### 5.1. Kiểm tra certificate trên đĩa

```bash
openssl x509 \
  -in /etc/nginx/tls/app/fullchain.pem \
  -noout -dates -serial -subject -issuer
```

Ví dụ đầu ra minh họa:

```text
notBefore=Nov  1 00:00:00 2026 GMT
notAfter=Jan 30 23:59:59 2027 GMT
subject=CN = app.example.test
issuer=CN = Example Intermediate CA
```

Các giá trị trên chỉ dùng minh họa. OpenSSL hiển thị mốc chứng thư theo UTC/GMT ở những bản thông dụng. Khi phân tích sự cố, đối chiếu với **đồng hồ client và server**, chú ý múi giờ; thời gian trong certificate không phải giờ địa phương Việt Nam.

**Lưu ý:** `openssl x509 -in fullchain.pem` thường chỉ đọc **certificate đầu tiên** trong file PEM, tức leaf nếu fullchain được sắp đúng. Lệnh đó không xác minh mọi intermediate hoặc chứng minh server đã gửi đúng chain.

### 5.2. Kiểm tra sắp hết hạn

`openssl x509 -checkend` hữu ích để kiểm tra liệu certificate sẽ hết hạn trong một khoảng sắp tới.

Ví dụ 30 ngày:

```bash
openssl x509 \
  -in /etc/nginx/tls/app/fullchain.pem \
  -checkend 2592000 \
  -noout
```

`2592000` là `30 × 24 × 60 × 60` giây.

- Exit code `0`: certificate còn hiệu lực sau khoảng đó xét theo `notAfter`.
- Exit code khác `0`: certificate đã hết hạn hoặc sẽ hết hạn trong khoảng đó, hay kiểm tra gặp lỗi.

Đừng dùng riêng `-checkend` để kết luận chain, SAN hay key hoàn toàn hợp lệ. Nó chỉ giúp kiểm tra thời hạn theo điều kiện của lệnh.

### 5.3. Kiểm tra certificate thực tế được phục vụ

```bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts \
  -verify_hostname app.example.test \
  -verify_return_error \
  < /dev/null
```

Các phần:

- `-connect`: địa chỉ/port kết nối.
- `-servername`: SNI giúp Nginx chọn virtual host.
- `-showcerts`: in các certificate mà server gửi.
- `-verify_hostname`: yêu cầu OpenSSL kiểm tra hostname phù hợp.
- `-verify_return_error`: yêu cầu kết thúc khi xác minh chứng thư gặp lỗi.
- `< /dev/null`: lệnh chạy kiểm tra handshake mà không đợi người dùng gõ HTTP thủ công.

Khi dùng OpenSSL, việc kiểm tra trust anchor phụ thuộc trust store mà OpenSSL nhìn thấy; với private CA, cần chỉ định `-CAfile` hoặc `-CApath` thích hợp.

Thông báo có thể bao gồm:

```text
verify error:num=10:certificate has expired
```

Nhưng **một mã lỗi không phải toàn bộ chẩn đoán**. Hãy xem ngày `notAfter` của leaf **trên kết nối thực tế**, tên SNI, và các certificate được gửi. Một intermediate hết hạn cũng có thể khiến chain validation thất bại ngay cả khi leaf chưa hết hạn.

### 5.4. Đồng hồ sai có thể tạo lỗi thời hạn giả

Nếu browser hoặc server/container có đồng hồ sai đáng kể:

- Client có thể cho rằng certificate chưa có hiệu lực hoặc đã hết hạn.
- Luồng cấp/gia hạn ACME có thể gặp các vấn đề thời gian và token.
- Các log có timestamp gây hiểu nhầm thời điểm sự cố.

Đừng cấp lại certificate ngay nếu dữ liệu chứng thư hợp lệ nhưng máy kiểm thử có thời gian hệ thống sai. Kiểm tra NTP/synchronization và mốc UTC.

### 5.5. Cách xử lý chứng thư hết hạn

1. Xác định đúng hostname, listener và certificate được phục vụ.
2. Xác định certificate do CA nào cấp và phương thức quản lý: ACME/certbot, ingress, cloud LB, CDN hay CA doanh nghiệp.
3. Gia hạn/cấp lại certificate **có SAN đúng**.
4. Kiểm tra private key tương ứng và file fullchain đầy đủ.
5. Đặt file mới vào đường dẫn triển khai có quyền phù hợp.
6. Kiểm tra `nginx -t`; nếu thành công, reload **đúng instance**.
7. Kiểm tra lại certificate qua mạng với hostname/SNI và xác minh thực.
8. Theo dõi lỗi handshake, tỷ lệ request và khả năng rollback.

Không copy private key hoặc certificate vào một thư mục không được quản lý chỉ để “sửa cho nhanh”.

## 6. Lỗi 2: chứng thư sai tên miền

Giả sử client truy cập:

```text
https://api.example.test/v1/items
```

Nhưng certificate server gửi chỉ có:

```text
Subject Alternative Name:
    DNS:app.example.test
```

Certificate này không hợp lệ cho `api.example.test` chỉ vì cả hai tên cùng trỏ đến một IP.

### 6.1. SAN là điểm kiểm tra chính

```bash
openssl x509 \
  -in /etc/nginx/tls/api/fullchain.pem \
  -noout -subject -ext subjectAltName
```

Ví dụ certificate hợp lệ cho nhiều tên:

```text
X509v3 Subject Alternative Name:
    DNS:api.example.test, DNS:api-alt.example.test
```

Đa số HTTPS client hiện đại xác minh hostname bằng SAN. **Không dựa vào Common Name (CN) thay thế SAN** như một chiến lược triển khai hiện đại; một certificate chỉ có CN có thể bị từ chối.

### 6.2. Các trường hợp mismatch điển hình

| URL mà client truy cập | SAN certificate | Hợp lệ về tên? |
|---|---|---|
| `https://app.example.test` | `DNS:app.example.test` | Có |
| `https://api.example.test` | `DNS:app.example.test` | Không |
| `https://api.example.test` | `DNS:*.example.test` | Thường có |
| `https://example.test` | `DNS:*.example.test` | Không bao phủ apex |
| `https://v2.api.example.test` | `DNS:*.example.test` | Không bao phủ hai nhãn |
| `https://203.0.113.10` | `DNS:app.example.test` | Không |
| `https://203.0.113.10` | `IP Address:203.0.113.10` | Có thể có, nếu điều kiện khác thỏa |

SAN xác định theo **hostname/IP identity**, không theo port, URI path hoặc query string. Không thể làm certificate có hiệu lực cho `api.example.test` bằng cách thêm một `location /api/` trong Nginx.

### 6.3. Wildcard không bao phủ mọi cấp

Certificate có SAN:

```text
DNS:*.example.test
```

thông thường phù hợp `app.example.test`, `api.example.test`, nhưng không phù hợp `example.test` hoặc `v1.api.example.test`.

Nếu website cần cả apex và một tầng subdomain:

```text
DNS:example.test
DNS:*.example.test
```

Đây là hai SAN phù hợp cần được CA cấp và client xác minh. Còn `server_name *.example.test;` trong Nginx là **quy tắc chọn virtual host**, không tự mở rộng SAN.

### 6.4. SNI sai hoặc không gửi làm Nginx chọn certificate khác

Nếu Nginx có:

```nginx
server {
    listen 443 ssl default_server;
    server_name _;
    ssl_certificate /etc/nginx/tls/default/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/default/privkey.pem;
}

server {
    listen 443 ssl;
    server_name api.example.test;
    ssl_certificate /etc/nginx/tls/api/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api/privkey.pem;
}
```

thì client gửi SNI `api.example.test` thường nhận certificate của API. Client không gửi SNI, hoặc gửi tên không khớp, có thể nhận certificate mặc định.

Kiểm tra có SNI:

```bash
openssl s_client \
  -connect 203.0.113.10:443 \
  -servername api.example.test \
  -showcerts \
  < /dev/null
```

Kiểm tra không SNI bằng công cụ hỗ trợ:

```bash
openssl s_client \
  -connect 203.0.113.10:443 \
  -noservername \
  -showcerts \
  < /dev/null
```

`-noservername` cần OpenSSL hỗ trợ. Với bản cũ, việc không dùng `-servername` khi `-connect` là IP thường giúp thử, nhưng nên kiểm tra thực tế gói ClientHello nếu cần khẳng định client không gửi SNI.

**Từ kết quả này, đừng nhầm certificate mặc định với certificate của domain.** Sử dụng đúng SNI khi chẩn đoán một hostname.

### 6.5. HTTP Host không sửa được certificate đã gửi

Một client có thể kết nối với SNI `app.example.test` rồi gửi HTTP:

```http
GET /v1 HTTP/1.1
Host: api.example.test
```

Certificate đã được chọn **trước request HTTP**, nên Host khác không thể khiến Nginx quay lại handshake và thay certificate. HTTP route có thể được xử lý theo Host, còn TLS identity vẫn thuộc SNI/default server ban đầu.

Khi kiểm thử, log riêng `$ssl_server_name`, `$host` và `$server_name`. Không coi SNI/Host như thông tin xác thực người dùng hay tenant; backend phải kiểm tra quyền riêng.

### 6.6. Đổi DNS chưa chắc đã đến đúng virtual host

Một domain có thể trỏ đúng địa chỉ A nhưng:

- A không lắng nghe IPv6 trong khi client chọn AAAA.
- Tập virtual hosts trên A thiếu `server_name` của domain.
- Proxy/CDN phía trước dùng certificate khác.
- Có nhiều Nginx instances cùng IP qua load balancer, chỉ một phần đã cập nhật.
- Bạn đang kiểm tra hostname trên cổng khác với `listen` được cấu hình.

Dùng `curl --resolve` trên từng IP muốn thử, giữ đúng URL hostname, để phân biệt lỗi DNS/đường mạng với lỗi certificate/vhost.

## 7. Lỗi 3: thiếu intermediate hoặc không xây được chuỗi tin cậy

Giả sử Nginx chỉ gửi leaf:

```text
Leaf: app.example.test
Issuer: Example Intermediate CA
```

Client tin một Root CA nhưng không có intermediate thích hợp, cũng không thể tải thêm intermediate từ nguồn khác. Khi đó client không dựng được chain từ leaf lên root và có thể từ chối handshake.

### 7.1. Dấu hiệu quan sát

`openssl s_client` có thể hiển thị thông báo dạng:

```text
verify error:num=20:unable to get local issuer certificate
verify error:num=21:unable to verify the first certificate
```

Không có mối tương ứng một-một bắt buộc giữa thông báo và nguyên nhân. Các lỗi trên cũng có thể xuất hiện khi trust store thiếu root, intermediate gửi sai, cross-signing không phù hợp hoặc cấu hình CA không đúng.

Cần phân biệt:

- **Missing intermediate:** server thiếu một certificate nối chuỗi cần thiết.
- **Untrusted root:** root CA đã ký hoặc một trust anchor phù hợp không được client tin.
- **Wrong intermediate:** server gửi certificate trung gian không thuộc đường ký tin cậy thực tế.
- **Expired intermediate:** một CA certificate trong chain đã hết hạn.
- **Chain policy error:** basicConstraints, keyUsage, EKU hoặc thuật toán không đáp ứng chính sách.

### 7.2. Xem certificate server thật sự gửi

```bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts \
  -verify_hostname app.example.test \
  < /dev/null
```

Phần `Certificate chain` và các khối PEM cho biết những certificate được gửi. Nếu chỉ có leaf, đó là một dấu hiệu mạnh của thiếu intermediate **khi leaf do intermediate ký và client cần intermediate để dựng chain**.

Không kết luận mọi trường hợp chỉ gửi một certificate đều sai: một certificate khác có thể được ký trực tiếp bởi một trust anchor hoặc client có sẵn chain thích hợp. Hãy xác minh bằng một trust store được xác định, tốt nhất là môi trường client thực tế gặp lỗi.

### 7.3. Sửa `ssl_certificate` thành fullchain

Cấu hình Nginx nên trỏ tới file chứa leaf + intermediate phù hợp:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

Nếu CA cung cấp tệp `cert.pem` và `chain.pem` riêng, có thể tạo `fullchain.pem` theo **đúng thứ tự**:

```bash
cat cert.pem chain.pem > fullchain.pem
```

Chỉ thực hiện lệnh trên khi biết file đúng leaf/intermediate, cùng định dạng PEM và quy trình quản lý certificate cho phép; không nối ngẫu nhiên hai file cùng tên lấy từ nguồn không được kiểm chứng.

Thông thường không cần gửi root CA trong file chain. Root phải được client tin qua trust store hoặc một cơ chế trust anchor phù hợp.

### 7.4. `ssl_certificate` khác `ssl_trusted_certificate`

Đây là điểm rất dễ nhầm:

```nginx
ssl_certificate /etc/nginx/tls/app/fullchain.pem;
ssl_certificate_key /etc/nginx/tls/app/privkey.pem;
ssl_trusted_certificate /etc/nginx/tls/app/trusted-ca.pem;
```

- `ssl_certificate` quyết định certificate/chain **được gửi đến TLS client** trong server authentication.
- `ssl_trusted_certificate` khai báo các CA được Nginx tin cho những chức năng như xác minh chứng thư client hoặc OCSP response tùy cấu hình; **nó không tự thay thế việc gửi intermediate bằng `ssl_certificate`**.

Do đó, nếu browser báo thiếu intermediate, chỉ thêm `ssl_trusted_certificate` mà vẫn để `ssl_certificate` trỏ tới leaf có thể **không giải quyết lỗi**.

### 7.5. Không phân phối CA root tùy tiện

Nếu dùng private PKI, việc cấp quyền tin CA cho client phải tuân theo chính sách tổ chức, quản lý CA key và phạm vi thiết bị. Đưa một root CA chưa được kiểm soát vào trust store có thể làm tăng phạm vi tin cậy quá mức.

Với website Internet công khai, giải pháp thường là certificate do một CA được các client mục tiêu tin và chain phù hợp, thay vì hướng dẫn mọi người bấm “bỏ qua cảnh báo” hoặc cài một CA không rõ nguồn gốc.

## 8. Các lệnh chẩn đoán thường dùng

### 8.1. Xem thời gian và SAN trên file certificate

```bash
openssl x509 -in /etc/nginx/tls/app/fullchain.pem -noout -dates
openssl x509 -in /etc/nginx/tls/app/fullchain.pem -noout -ext subjectAltName
openssl x509 -in /etc/nginx/tls/app/fullchain.pem -noout -issuer -subject -serial
```

Các lệnh này chủ yếu đọc leaf đầu tiên. **Không đủ** để chứng minh chain thực sự được Nginx gửi hoặc client xác minh thành công.

### 8.2. Xem certificate trên endpoint HTTPS

```bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts \
  -verify_hostname app.example.test \
  -verify_return_error \
  < /dev/null
```

Lưu ý: các bản OpenSSL có thể khác nhau về tùy chọn hiển thị/trust store. Nếu dùng private CA, thêm `-CAfile` trỏ tới root CA thử nghiệm được tin. Xem cả **verify return code**, chuỗi certificate, SAN và ngày hết hạn.

### 8.3. Kiểm tra qua curl với xác minh TLS bật

```bash
curl -v --noproxy '*' \
  https://app.example.test/
```

Nếu cần thử IP cụ thể:

```bash
curl -v --noproxy '*' \
  --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/
```

Khi certificate được một private CA cấp, dùng CA được kiểm soát:

```bash
curl -v --noproxy '*' \
  --cacert /path/to/approved-root-ca.pem \
  https://app.example.test/
```

**Đừng dùng `-k` hoặc `--insecure` làm “cách sửa”.** Lệnh có thể vượt qua lỗi chứng thư và giúp nghiên cứu trong lab, nhưng không còn chứng minh được server đã được xác minh.

### 8.4. Phân biệt kết quả của ba công cụ

| Công cụ | Cho biết | Không chứng minh |
|---|---|---|
| `openssl x509 -in file` | Thuộc tính certificate trong file | Certificate đó đang được phục vụ |
| `nginx -t` | Cấu hình và nhiều tài nguyên liên quan có thể nạp | SAN/expiry/chain được client tin |
| `openssl s_client -servername ...` | TLS handshake/cert chain của endpoint | HTTP route đúng nếu chưa gửi HTTP |
| `curl -v URL` | TLS validation, HTTP status, body từ góc client | Chính xác từng certificate trung gian nếu không kiểm thêm |
| `dig` | DNS trả địa chỉ gì | Nginx phục vụ certificate nào trên địa chỉ đó |
| Access log Nginx | HTTP request đã được xử lý | Client đã hoàn thành mọi bước TLS khi không có request |
| Error log Nginx | Lỗi TLS, key, upstream hoặc handshake được ghi nhận | Toàn bộ lý do từ chối của mọi loại browser |

## 9. Chỉnh cấu hình Nginx đúng vai trò

Một server HTTPS bình thường:

```nginx
http {
    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Đây là một **fragment trong ngữ cảnh `http`**, không phải file Nginx độc lập. Để chạy phải có đúng các block `events`, `http`, backend, đường dẫn certificate và private key, cùng permission phù hợp.

### 9.1. Tác dụng của `nginx -t`

```bash
nginx -t
```

Lệnh này phát hiện nhiều lỗi cú pháp, đường dẫn certificate/key không đọc được hoặc key không khớp. Tuy nhiên, **nó không thay cho TLS client verification**: một certificate đã hết hạn hoặc sai hostname vẫn có thể tồn tại trong cấu hình mà Nginx nạp được.

Nói cách khác: **`nginx -t` thành công không chứng minh browser sẽ tin certificate.**

### 9.2. Thay certificate phải nạp đúng instance

Sau khi thay file certificate, kiểm tra và reload đúng tiến trình:

```bash
nginx -t
nginx -s reload
```

Đây là cú pháp minh họa. Nếu Nginx chạy dưới systemd, Docker, Kubernetes hoặc có `-c`/`-p` tùy chỉnh, phải dùng quy trình quản lý **đúng instance**. Không reload nhầm Nginx production khác.

Sau reload, worker mới thường sử dụng cấu hình/certificate mới; worker cũ có thể còn phục vụ các kết nối đang tồn tại trong thời gian graceful transition. **Đo certificate qua mạng sau reload**, không chỉ đọc file mới.

### 9.3. Một IP có nhiều certificate

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;
    ssl_certificate /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;
}

server {
    listen 443 ssl;
    server_name api.example.test;
    ssl_certificate /etc/nginx/tls/api/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api/privkey.pem;
}
```

Nginx dùng SNI để chọn certificate tương ứng. Nếu `api` nhận certificate của `app`, cần kiểm tra **SNI**, `server_name`, nhóm `listen` và `default_server`, không chỉ đổi file API theo suy đoán.

### 9.4. IPv4 và IPv6 là hai đường kết nối cần thử

DNS có thể trả:

```text
app.example.test A    203.0.113.10
app.example.test AAAA 2001:db8::10
```

Nếu TLS listener IPv4 và IPv6 không đồng bộ certificate/server blocks, client ưu tiên IPv6 có thể nhận certificate khác với client dùng IPv4.

Kiểm tra cả hai họ địa chỉ và các listener:

```nginx
listen 443 ssl;
listen [::]:443 ssl;
```

Tránh cấu hình duplicate `default_server` trên cùng một address:port. Kiểm tra routing IPv4/IPv6 thật sự thay vì giả định listener IPv6 đã tồn tại chỉ vì DNS có AAAA.

## 10. Backend HTTPS: TLS có thể lỗi ở chặng thứ hai

Một frontend HTTPS hợp lệ vẫn có thể trả 502 nếu Nginx kết nối đến backend HTTPS và **không xác minh được certificate upstream**.

```mermaid
flowchart LR
    C["Browser"] -->|"TLS #1: xác minh app.example.test"| N["Nginx"]
    N -->|"TLS #2: xác minh api.internal.test"| B["HTTPS backend"]
```

Với mô hình:

```text
Browser --HTTPS--> Nginx --HTTPS--> Backend
```

có hai TLS sessions, hai danh tính certificate và có thể hai CA trust stores khác nhau.

### 10.1. Cấu hình HTTPS upstream có xác minh

```nginx
http {
    upstream api_backend_tls {
        server 10.20.0.21:9443;
        server 10.20.0.22:9443;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location /api/ {
            proxy_pass https://api_backend_tls;

            proxy_ssl_server_name on;
            proxy_ssl_name api.internal.test;
            proxy_ssl_verify on;
            proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
            proxy_ssl_verify_depth 2;

            proxy_set_header Host api.internal.test;
        }
    }
}
```

Giải thích:

- `proxy_pass https://...`: Nginx là TLS client với upstream.
- `proxy_ssl_server_name on;`: gửi SNI khi kết nối backend.
- `proxy_ssl_name api.internal.test;`: tên được dùng cho SNI và việc xác minh certificate upstream theo cấu hình.
- `proxy_ssl_verify on;`: bật xác minh certificate upstream (thường mặc định là `off`, cần bật chủ động khi muốn TLS server authentication).
- `proxy_ssl_trusted_certificate ...;`: CA mà Nginx tin để xác minh certificate backend.
- `proxy_ssl_verify_depth`: giới hạn độ sâu chain kiểm tra, cần đặt phù hợp PKI thực tế.
- `proxy_set_header Host`: HTTP Host gửi vào backend; nó không tự bật TLS SNI.

Dù TCP đích là `10.20.0.21`, certificate backend có thể dùng SAN `DNS:api.internal.test`. Đó là lý do chọn `proxy_ssl_name` theo danh tính DNS thích hợp, không phải tùy tiện theo IP.

### 10.2. Ba lỗi ở chặng upstream

| Lỗi TLS upstream | Hiện tượng phía client | Cách xử lý |
|---|---|---|
| Backend leaf hết hạn | Nginx có thể trả 502 hoặc lỗi gateway | Gia hạn certificate backend và reload backend TLS |
| SAN backend không khớp `proxy_ssl_name` | Nginx từ chối xác minh | Dùng đúng tên danh tính/backend certificate |
| Backend gửi thiếu intermediate hoặc Nginx thiếu private root | Upstream TLS validation thất bại | Sửa fullchain backend hoặc trust store được duyệt trên Nginx |

**Không sửa bằng `proxy_ssl_verify off;` trong production.** Làm vậy có thể khiến Nginx kết nối được nhưng bỏ khả năng xác minh danh tính máy chủ, trái với mục đích của TLS server authentication.

### 10.3. `ssl_trusted_certificate` không thay `proxy_ssl_trusted_certificate`

Hai directive có các vai trò khác nhau:

- `ssl_trusted_certificate`: dùng ở cấu hình SSL của **Nginx khi làm TLS server**, liên quan các chức năng xác minh CA phù hợp.
- `proxy_ssl_trusted_certificate`: CA mà **Nginx khi làm TLS client** dùng để xác minh chứng thư của HTTP upstream.

Nếu backend dùng private CA, chỉ sửa `ssl_certificate` của frontend không giúp Nginx tự tin backend. Phải kiểm tra đường tin cậy ở chặng TLS thứ hai.

### 10.4. gRPC và WebSocket

Nếu HTTP proxy phục vụ WebSocket qua HTTPS/WSS, TLS handshake xảy ra trước HTTP Upgrade. Certificate sai có thể chặn kết nối ngay từ đầu; nếu certificate đúng nhưng WebSocket vẫn lỗi, mới tiếp tục kiểm tra `Upgrade`, `Connection` và timeout.

Với `grpc_pass`, các cấu hình TLS upstream thuộc module gRPC như `grpc_ssl_server_name`, `grpc_ssl_name`, `grpc_ssl_verify` và `grpc_ssl_trusted_certificate` có chức năng tương tự nhưng **không thay thế nhau với `proxy_ssl_*`**. Phải dùng đúng directive của giao thức/module thực tế.

## 11. Lab độc lập: mô phỏng thiếu intermediate và sai hostname

Lab này tạo **root CA thử nghiệm**, **intermediate CA thử nghiệm**, rồi cấp **leaf certificate** cho `app.lab.test`. Nginx chạy trên `127.0.0.1:18443`.

Ta lần lượt kiểm chứng:

1. Nginx gửi chỉ leaf → client tin root nhưng **thiếu intermediate** → xác minh có thể thất bại.
2. Nginx gửi leaf + intermediate → client có thể dựng chain tới root CA đã được chỉ định → xác minh thành công.
3. Client dùng hostname `other.lab.test` với cùng certificate SAN `app.lab.test` → xác minh hostname thất bại.
4. Dùng `-checkend` để phát hiện certificate sắp hết hạn; không cần đợi nhiều ngày mới tạo được một phép thử có ý nghĩa.

**Bảo mật lab:** tất cả private key tạo ra ở đây chỉ dùng cho `/tmp/nginx-tls-chain-lab` trên máy thử nghiệm. Không thêm root CA lab vào trust store hệ thống production, không đưa private key lên repository, không mở cổng lab ra Internet.

### 11.1. Chuẩn bị thư mục

```bash
mkdir -p /tmp/nginx-tls-chain-lab/certs
mkdir -p /tmp/nginx-tls-chain-lab/logs
cd /tmp/nginx-tls-chain-lab/certs
```

Lab giả định Linux có Nginx, OpenSSL hiện đại và curl. Khi chạy thực tế, quyền đọc certificate/key và quyền ghi log cần phù hợp với user chạy Nginx; thư mục/cổng không được xung đột một instance production.

### 11.2. Tạo root CA thử nghiệm

```bash
openssl req -x509 -newkey rsa:2048 -nodes -sha256 \
  -keyout root.key \
  -out root.crt \
  -days 30 \
  -subj "/CN=Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

Lệnh dùng `-nodes` để private key không có passphrase nhằm phục vụ lab tự động, **không phải một mẫu bảo vệ root CA production**. Với PKI thực, root key thường phải được bảo vệ bằng chính sách nghiêm ngặt.

`-addext` phụ thuộc phiên bản OpenSSL; nếu bản cũ không hỗ trợ, có thể dùng file cấu hình extensions thay thế.

### 11.3. Tạo intermediate CA thử nghiệm

Tạo khóa và CSR:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout intermediate.key \
  -out intermediate.csr \
  -subj "/CN=Lab Intermediate CA"
```

Tạo file extension của intermediate:

```bash
cat > intermediate.ext <<'EOF'
basicConstraints=critical,CA:TRUE,pathlen:0
keyUsage=critical,keyCertSign,cRLSign
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF
```

Ký intermediate bằng root:

```bash
openssl x509 -req -in intermediate.csr \
  -CA root.crt -CAkey root.key -CAcreateserial \
  -out intermediate.crt -days 20 -sha256 \
  -extfile intermediate.ext
```

Intermediate có `CA:TRUE` nhưng `pathlen:0`, tức không cấp quyền thêm các subordinate CA dưới nó trong đường chain theo giới hạn này. Nó vẫn được phép ký leaf certificate.

### 11.4. Tạo leaf cho hostname `app.lab.test`

Tạo key và CSR:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout app.key \
  -out app.csr \
  -subj "/CN=app.lab.test"
```

Tạo file extension của leaf:

```bash
cat > app.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:app.lab.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF
```

Ký leaf bằng intermediate:

```bash
openssl x509 -req -in app.csr \
  -CA intermediate.crt -CAkey intermediate.key -CAcreateserial \
  -out app.crt -days 7 -sha256 \
  -extfile app.ext
```

Kiểm tra leaf:

```bash
openssl x509 -in app.crt -noout -dates -issuer -subject -ext subjectAltName
```

Ở thời điểm tạo, leaf có SAN `DNS:app.lab.test`, được intermediate ký và có thời hạn 7 ngày. **Không sử dụng bộ certificate/key tự tạo này trong production.**

### 11.5. Kiểm tra đường tin cậy offline

Trước khi đưa lên Nginx, xác minh leaf khi đã có cả root và intermediate:

```bash
openssl verify \
  -CAfile root.crt \
  -untrusted intermediate.crt \
  -verify_hostname app.lab.test \
  app.crt
```

Nếu các bước tạo đúng và OpenSSL hỗ trợ tùy chọn trên, kết quả có thể là:

```text
app.crt: OK
```

Lệnh kiểm tra **đường chain mà bạn chỉ định**; nó chưa chứng minh Nginx đã cấu hình gửi intermediate cho client.

### 11.6. Cấu hình Nginx cố ý gửi thiếu intermediate

Tạo file `/tmp/nginx-tls-chain-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-tls-chain-lab/nginx.pid;
error_log /tmp/nginx-tls-chain-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    server {
        listen 127.0.0.1:18443 ssl default_server;
        server_name app.lab.test;

        # CỐ Ý SAI trong bước đầu lab: chỉ gửi leaf.
        ssl_certificate /tmp/nginx-tls-chain-lab/certs/app.crt;
        ssl_certificate_key /tmp/nginx-tls-chain-lab/certs/app.key;

        default_type text/plain;
        location / {
            return 200 "hello from app.lab.test\n";
        }
    }
}
```

Kiểm tra:

```bash
nginx -t \
  -c /tmp/nginx-tls-chain-lab/nginx.conf \
  -p /tmp/nginx-tls-chain-lab/
```

Nếu thành công và cổng còn trống, chạy **instance thử nghiệm riêng**:

```bash
nginx \
  -c /tmp/nginx-tls-chain-lab/nginx.conf \
  -p /tmp/nginx-tls-chain-lab/
```

`nginx -t` có thể **vẫn báo thành công** dù thiếu intermediate, vì Nginx có thể nạp cặp leaf/key mà không biết trust store của client có dựng được chain hay không. Đây chính là hiện tượng cần kiểm chứng.

### 11.7. Thử kết nối khi thiếu intermediate

Client curl chỉ được tin root CA lab:

```bash
curl --noproxy '*' -v \
  --resolve app.lab.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-tls-chain-lab/certs/root.crt \
  https://app.lab.test:18443/
```

Kỳ vọng: khi server chỉ gửi leaf và client không có intermediate, TLS verification thường thất bại vì không dựng được đường chain từ leaf tới root đã tin.

Dùng OpenSSL để quan sát kỹ hơn:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.lab.test \
  -CAfile /tmp/nginx-tls-chain-lab/certs/root.crt \
  -verify_hostname app.lab.test \
  -verify_return_error \
  -showcerts \
  < /dev/null
```

Trong output, danh sách certificate từ server có thể chỉ gồm `app.crt`. Các client/framework có thể tự tải hoặc cache intermediate theo cơ chế riêng; kết quả kiểm thử cần được diễn giải với đúng trust store và điều kiện lab.

### 11.8. Sửa lỗi bằng fullchain đúng thứ tự

Tạo file fullchain:

```bash
cd /tmp/nginx-tls-chain-lab/certs
cat app.crt intermediate.crt > fullchain.pem
```

Sửa đúng **một dòng** trong lab Nginx:

```nginx
ssl_certificate /tmp/nginx-tls-chain-lab/certs/fullchain.pem;
```

Giữ nguyên:

```nginx
ssl_certificate_key /tmp/nginx-tls-chain-lab/certs/app.key;
```

Kiểm tra và reload đúng instance lab:

```bash
nginx -t \
  -c /tmp/nginx-tls-chain-lab/nginx.conf \
  -p /tmp/nginx-tls-chain-lab/

nginx -s reload \
  -c /tmp/nginx-tls-chain-lab/nginx.conf \
  -p /tmp/nginx-tls-chain-lab/
```

Chạy lại lệnh `curl --cacert root.crt` ở bước trước. Nếu chain và SAN đúng, client có thể xác minh thành công và nhận:

```text
hello from app.lab.test
```

Đây là điểm khác biệt quan trọng: **không cần đổi root CA lab, không cần bỏ xác minh; chỉ cần server gửi đủ intermediate được tin qua đường chain**.

### 11.9. Thử lỗi sai tên miền

Client truy cập tên khác:

```bash
curl --noproxy '*' -v \
  --resolve other.lab.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-tls-chain-lab/certs/root.crt \
  https://other.lab.test:18443/
```

Trong lab, Nginx chỉ có một TLS server và một certificate leaf có SAN `app.lab.test`. Tên `other.lab.test` **không nằm trong SAN**, nên client tuân thủ hostname verification thường từ chối dù root và intermediate đã đúng.

Sửa đúng là cấp certificate bao phủ tên thật sự cần phục vụ hoặc cấu hình virtual server/certificate tương ứng, **không phải** tắt kiểm tra hostname.

### 11.10. Thử cảnh báo sắp hết hạn mà không cần đợi

Leaf lab chỉ có thời hạn 7 ngày. Kiểm tra ngưỡng 8 ngày:

```bash
openssl x509 \
  -in /tmp/nginx-tls-chain-lab/certs/app.crt \
  -checkend 691200 \
  -noout
```

`691200` giây = 8 ngày. Nếu vừa tạo leaf 7 ngày, phép thử nên báo không còn hiệu lực sau mốc 8 ngày và có exit code khác `0`.

Đây là **kiểm tra sắp hết hạn**, không phải tạo certificate đã hết hạn. Trong môi trường có clock sai hoặc certificate đã có từ trước, cần đọc mốc `notAfter` thực tế để diễn giải.

### 11.11. Dừng lab và bảo vệ key

```bash
nginx -s quit \
  -c /tmp/nginx-tls-chain-lab/nginx.conf \
  -p /tmp/nginx-tls-chain-lab/
```

Chỉ sau khi xác minh instance lab đã dừng, mới dọn thư mục thử nghiệm theo quy trình an toàn. Các file `root.key`, `intermediate.key` và `app.key` là private keys, không được đăng công khai hoặc dùng cho hệ thống khác.

## 12. Gia hạn và triển khai certificate an toàn

Chứng thư có thời hạn ngắn giúp giảm một số rủi ro khi private key bị lộ, nhưng đòi hỏi tự động hóa gia hạn đáng tin. Một hệ thống HTTPS production nên có **quy trình cấp/gia hạn, triển khai và xác minh** được giám sát.

### 12.1. Gia hạn certificate không chỉ là tạo file mới

Một chu kỳ có thể gồm:

```mermaid
flowchart TD
    A["Theo dõi ngày hết hạn"] --> B["ACME / CA gia hạn certificate"]
    B --> C["Kiểm tra SAN, dates, chain, key"]
    C --> D["Đưa file mới tới TLS endpoint đúng"]
    D --> E["nginx -t trên instance tương ứng"]
    E --> F{"Config hợp lệ?"}
    F -->|Không| G["Giữ bản cũ / rollback file"]
    F -->|Có| H["Reload đúng instance"]
    H --> I["Kiểm tra cert thực tế với SNI, hostname và chain"]
    I --> J["Theo dõi lỗi/độ trễ, hoàn tất thay đổi"]
```

Nếu certificate được quản lý bởi CDN/LB/cloud certificate manager, bước triển khai và reload có thể do nền tảng thực hiện thay vì Nginx origin. Tránh chạy hai quy trình gia hạn song song trên cùng tài nguyên mà không có phối hợp.

### 12.2. ACME challenge phải phù hợp DNS/topology

Một số phương thức ACME thường gặp:

| Phương thức | Ý tưởng | Điều kiện đáng chú ý |
|---|---|---|
| HTTP-01 | CA yêu cầu token qua HTTP của domain | Port 80/chuyển tiếp route challenge phải đi đúng nơi |
| DNS-01 | CA xác minh TXT record trong DNS | Quyền cập nhật TXT; thường dùng cho wildcard |
| TLS-ALPN-01 | CA thăm dò TLS-ALPN trên HTTPS | Hạ tầng/port 443 và ALPN challenge phải được hỗ trợ |

Không tự suy rằng redirect toàn bộ HTTP → HTTPS luôn tương thích với mọi cấu hình challenge proxy. Cần kiểm thử luồng ACME của hệ thống. Đặc biệt, cấp wildcard thường đòi hỏi DNS-01 hoặc một phương thức hợp lệ mà CA hỗ trợ, không đơn giản là HTTP-01 cho từng tên.

### 12.3. Gia hạn bằng certbot: ví dụ thao tác

Ở môi trường đang sử dụng certbot, có thể xem certificate được quản lý:

```bash
certbot certificates
```

Và kiểm thử quy trình gia hạn bằng staging/dry-run khi phù hợp:

```bash
certbot renew --dry-run
```

Các lệnh trên chỉ là **ví dụ vận hành**. Không chạy trên production nếu chưa xác định được plugin, quyền, đường dẫn, account ACME và cơ chế reload. `--dry-run` kiểm tra một luồng giả lập và có thể tương tác với môi trường ACME staging; không chứng minh hoàn toàn việc triển khai/certificate thực sau một lần gia hạn tương lai.

Sau khi certificate thật được thay, cần hook hoặc cơ chế triển khai đáng tin để **reload đúng TLS endpoint** và kiểm tra certificate qua mạng. `certbot renew` thành công chưa chắc mọi reverse proxy, node và CDN đã phục vụ certificate mới.

### 12.4. Triển khai theo cách có rollback

Một quy trình an toàn:

1. Chuẩn bị file certificate/key/fullchain mới trong vùng quyền được quản lý.
2. Xác minh ngày, SAN, issuer, chain và key trước khi đưa vào path đang phục vụ.
3. Cập nhật đường dẫn/symlink/secret theo quy trình nhất quán; tránh trạng thái leaf mới nhưng key cũ.
4. Kiểm tra `nginx -t` trước khi reload.
5. Reload đúng instance và xác minh qua mạng.
6. Giữ cơ chế rollback nếu certificate mới không được client tin, có sai SAN hoặc CA chain không tương thích.
7. Theo dõi lỗi TLS tại cả IPv4/IPv6, từng Nginx node và upstream nếu có.

Không dùng thao tác ghi chồng nửa file PEM trong lúc Nginx đọc làm quy trình triển khai. Cần tránh tình trạng certificate và private key bị cập nhật lệch nhau.

## 13. Giám sát chứng thư để không chờ người dùng báo lỗi

Các chỉ số/kiểm tra đáng quan tâm:

| Tín hiệu | Mục đích |
|---|---|
| `notAfter` của certificate công khai thực tế | Cảnh báo sắp hết hạn |
| `notBefore` và đồng hồ client/server | Phát hiện certificate chưa hiệu lực |
| SAN của từng public hostname | Bảo đảm domain mới được bao phủ |
| Intermediate chain server gửi | Tránh lỗi trust khác nhau theo client |
| Issuer/serial/fingerprint | Phát hiện node còn dùng certificate cũ |
| Kết quả TLS verify trên IPv4 và IPv6 | Phát hiện lệch giữa listener |
| Kết quả TLS verify trên từng LB/Nginx node | Phát hiện rollout chưa đồng bộ |
| Tỷ lệ handshake thất bại | Nhận biết sự cố TLS đột biến |
| Ngày hết hạn certificate upstream | Tránh gateway 502 do TLS chặng hai |
| Trạng thái ACME renewal và deploy hook | Phát hiện cấp mới thành công nhưng chưa deploy |

Một mô hình cảnh báo hợp lý có nhiều mốc, ví dụ 30/14/7 ngày trước hạn và mốc khẩn khi còn ít ngày. Mốc thực tế phụ thuộc thời hạn certificate, chu kỳ ACME, SLA và thời gian có thể sửa sự cố. Quan trọng là theo dõi **cả file đã cấp** lẫn **certificate thực tế được phục vụ**, không chỉ một trong hai.

### 13.1. Vì sao phải theo dõi fingerprint/serial?

Nếu cert mới đã được cấp nhưng một trong năm Nginx instances vẫn dùng cert cũ, tất cả node có thể cùng trả HTTP 200 khi kiểm tra nội dung; chỉ một số client gặp lỗi chứng thư tùy node được chọn.

So sánh serial/fingerprint và notAfter của certificate **trên kết nối tới từng node** giúp phát hiện rollout chưa đồng bộ.

### 13.2. Log TLS cần đọc đúng giai đoạn

Có thể khai báo:

```nginx
log_format tls_trace
    'client=$remote_addr '
    'sni="$ssl_server_name" '
    'host="$host" server="$server_name" '
    'tls="$ssl_protocol" cipher="$ssl_cipher" '
    'status=$status upstream="$upstream_addr" '
    '"$request"';
```

Đây là cấu hình ở `http`. Access log thường chỉ có dòng khi HTTP request đã được xử lý đủ để ghi log; **nếu client từ chối certificate trước khi gửi HTTP**, một access log thông thường có thể không hiển thị chính xác lý do. Error log và kiểm tra từ phía client là bằng chứng quan trọng.

Các lỗi như `certificate verify failed` khi Nginx làm TLS client với upstream có thể được ghi trong error log và gây 502, khác với trình duyệt báo lỗi certificate của frontend.

## 14. Runbook xử lý sự cố trong sản xuất

### 14.1. Khi browser báo “certificate expired”

1. Xác định hostname và địa chỉ IP mà client thực sự kết nối, có CDN/LB hay không.
2. Dùng SNI và HTTPS verification để đọc `notAfter` trên certificate qua mạng.
3. Kiểm tra certificate hết hạn là **leaf hay intermediate**.
4. Kiểm tra đồng hồ client; so sánh UTC.
5. Nếu thật sự hết hạn: gia hạn/cấp lại đúng SAN và chain.
6. Kiểm tra cặp key, file PEM và `nginx -t` trên đúng Nginx instance.
7. Reload/triển khai đúng TLS endpoint.
8. Xác minh lại certificate từ nhiều network/IP/IPv6 và theo dõi lỗi.

### 14.2. Khi browser báo “wrong name / common name invalid”

1. Ghi đúng URL hostname, không chỉ IP.
2. Kiểm tra SNI client gửi bằng `openssl s_client -servername`.
3. Đọc SAN certificate server thực sự gửi.
4. Kiểm tra `server_name`, `listen`, `default_server` và đường dẫn certificate.
5. Kiểm tra DNS A/AAAA/CDN và các node khác nhau.
6. Cấp/sửa certificate bao phủ URL hostname, hoặc sửa vhost chọn certificate đúng.
7. Kiểm tra lại cả TLS verify và HTTP route; Host không thể sửa certificate đã gửi trước đó.

### 14.3. Khi client báo “unable to get local issuer”

1. Xem chain server gửi bằng `-showcerts`.
2. Xem issuer của leaf và có intermediate tương ứng trong chain không.
3. Kiểm tra thứ tự PEM: leaf trước, intermediate sau.
4. Xác định trust root của client thử nghiệm.
5. Nếu thiếu intermediate, sửa `ssl_certificate` trỏ tới fullchain đúng.
6. Nếu thiếu root tin cậy, xác định CA cấp chứng thư và cách phân phối trust store hợp lệ; không ép người dùng tắt xác minh.
7. Kiểm tra lại bằng client sạch/trust store được xác định.

### 14.4. Khi frontend HTTPS đúng nhưng API trả 502

1. Kiểm tra frontend TLS bằng `curl -v` không bỏ verification.
2. Xem error log Nginx để biết lỗi khi kết nối upstream.
3. Nếu upstream HTTPS: xác định `proxy_ssl_server_name`/`proxy_ssl_name` và certificate backend.
4. Kiểm tra trust store `proxy_ssl_trusted_certificate`, depth và chain backend.
5. Nếu không có lỗi TLS: tiếp tục chẩn đoán DNS upstream, port, network, timeout, backend process.
6. Không đổi frontend certificate như cách xử lý tất cả lỗi 502.

### 14.5. Khi chỉ một số người dùng gặp lỗi

Kiểm tra phân phối theo:

- IPv4 hay IPv6.
- Browser/hệ điều hành và trust store.
- Vị trí CDN/PoP hoặc load balancer node.
- SNI có được gửi không.
- Một tên miền alias chỉ thiếu SAN.
- Một số Nginx nodes chưa reload.
- Root CA khác nhau giữa client cũ và mới.
- Proxy doanh nghiệp thực hiện TLS interception, nếu môi trường cho phép và đã xác minh.

**Không suy rằng website đã hoàn toàn ổn chỉ vì một máy chạy `curl` thành công.** Những lỗi chain/trust thường có tính phụ thuộc client.

## 15. Bảng lỗi và dấu vết chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Dữ liệu ưu tiên |
|---|---|---|
| `NET::ERR_CERT_DATE_INVALID` hoặc thông báo tương đương | Leaf/intermediate hết hạn, chưa hiệu lực hoặc đồng hồ sai | `-dates` trên certificate thực sự được gửi, clock UTC |
| `NET::ERR_CERT_COMMON_NAME_INVALID` hoặc tương đương | SAN không khớp URL hostname, sai certificate theo SNI | `-ext subjectAltName`, `-servername`, DNS/listener |
| `NET::ERR_CERT_AUTHORITY_INVALID` | CA không được tin, chain thiếu hoặc trust policy | `-showcerts`, trust store/CA được chọn |
| `curl: (60) SSL certificate problem` | Lỗi verification nói chung | `curl -v`, OpenSSL verify và SAN/chain/date |
| `verify error:num=10` | Một certificate trong đường xác minh hết hạn | Xác định leaf/intermediate nào bị lỗi |
| `unable to get local issuer certificate` | Thiếu intermediate hoặc thiếu CA thích hợp | Chain server gửi, trusted root |
| `nginx -t` lỗi private key mismatch | Key không khớp certificate | Xác minh đúng cặp key/cert và quyền file |
| Nginx phục vụ certificate cũ sau renew | Chưa reload/đúng path/node | Fingerprint qua mạng, config + worker |
| Chỉ domain API nhận default cert | SNI/server_name/listener không khớp | SNI/Host/`default_server` |
| Chỉ IPv6 lỗi | AAAA hoặc TLS vhost IPv6 khác | Kết nối IPv6 và certificate được gửi |
| HTTPS public hợp lệ, upstream trả 502 | Certificate upstream sai/trust store thiếu | Error log, `proxy_ssl_*` |
| WebSocket `wss://` không kết nối | TLS identity sai hoặc handshake Upgrade lỗi | Tách lỗi TLS với HTTP Upgrade |
| Một số browser cũ lỗi chain | CA/trust paths khác, chain alternative | Kiểm tra client target và root store |
| Đường redirect đến hostname sai | App/Nginx tạo URL domain chưa có SAN | Location redirect và certificate của URL đích |

Lỗi certificate xảy ra trong TLS handshake có thể **không có HTTP status**. Không nên tìm HTTP 404/500 để giải thích mọi cảnh báo certificate.

## 16. Những cách “sửa nhanh” cần tránh

### 16.1. Bật `curl -k` rồi kết luận hệ thống ổn

```bash
# Chỉ là phép thử bỏ xác minh trong lab, không chứng minh HTTPS hợp lệ:
curl -k https://app.example.test/
```

Lệnh có thể trả 200 dù certificate hết hạn, SAN sai hoặc CA không được tin. Dùng khi chẩn đoán có kiểm soát, **không dùng làm điều kiện chấp nhận triển khai production**.

### 16.2. Tắt verify ở upstream

```nginx
# Không dùng để che lỗi TLS upstream trong production:
proxy_ssl_verify off;
```

Khi tắt server authentication, kết nối có thể vẫn được mã hóa nhưng danh tính backend không được xác minh theo cách mong muốn. Đó không phải cách sửa SAN/CA/intermediate.

### 16.3. Đưa root CA vào file fullchain rồi nghĩ client sẽ tự tin

Root CA từ server gửi tới không có quyền tự làm trust anchor. Client phải có trust policy phù hợp. Certificate chain không phải một chuỗi tự khẳng định “tôi đáng tin”.

### 16.4. Chỉ đặt `ssl_trusted_certificate` để sửa thiếu intermediate

`ssl_trusted_certificate` không thay việc gửi chain trong `ssl_certificate`. Cần kiểm tra đúng đường dẫn certificate được phục vụ.

### 16.5. Đổi HTTP Host rồi mong đổi TLS certificate

Certificate đã được chọn trong TLS handshake theo SNI/default server. HTTP Host xuất hiện sau đó và không thể làm certificate được phát lại trong kết nối hiện tại.

### 16.6. Gia hạn cert mới nhưng không xác minh triển khai

Một job ACME thành công không bảo đảm:

- Nginx đã reload.
- Mọi node đã nhận file mới.
- File mới có SAN đúng.
- Fullchain đủ intermediate.
- Certificate mới tương ứng private key đang dùng.
- Client thực sự kết nối đúng TLS endpoint.

Cần kiểm tra qua mạng và có cảnh báo hết hạn độc lập.

## 17. Bài tập vận dụng

### Bài 1. File trên đĩa đã mới nhưng browser còn thấy cert cũ

**Tình huống:** `openssl x509 -in /etc/nginx/tls/app/fullchain.pem -noout -dates` cho thấy certificate còn hạn, nhưng browser báo hết hạn.

**Đáp án:** Có thể Nginx chưa reload, trỏ tới path khác, DNS/CDN chọn TLS endpoint khác hoặc một node chưa cập nhật. Dùng SNI kiểm tra certificate thực tế qua mạng và xác định IP/node xử lý request.

### Bài 2. Wrong hostname khi IP đúng

**Tình huống:** `api.example.test` và `app.example.test` cùng trỏ `203.0.113.10`. Client truy cập API nhưng nhận cert chỉ có `DNS:app.example.test`.

**Đáp án:** IP chung không làm SAN của app hợp lệ cho API. Cần certificate đúng SAN hoặc chỉnh SNI/vhost để server API gửi certificate phù hợp.

### Bài 3. Một certificate wildcard

**Tình huống:** Certificate `DNS:*.example.test` được dùng cho `v1.api.example.test`.

**Đáp án:** Wildcard một nhãn không bao phủ tên hai nhãn sâu. Cần SAN hợp lệ cho `v1.api.example.test` hoặc certificate/kiến trúc domain phù hợp.

### Bài 4. Hết hạn hay đồng hồ sai?

**Tình huống:** Certificate có `notBefore` hôm nay theo UTC, nhưng một thiết bị có đồng hồ chậm hai ngày báo “not yet valid”.

**Đáp án:** Kiểm tra đồng hồ/NTP của thiết bị. Nếu certificate thật sự chưa có hiệu lực theo giờ đúng, kiểm tra quy trình phát hành/triển khai. Không kết luận certificate hết hạn chỉ từ thông báo ngày chung.

### Bài 5. Missing intermediate

**Tình huống:** Nginx `ssl_certificate` trỏ leaf được intermediate ký; client chỉ tin root và không có intermediate.

**Đáp án:** Tạo/triển khai `fullchain.pem` với leaf + intermediate đúng thứ tự, reload rồi kiểm chứng lại qua TLS. Không cần đưa private key vào chain.

### Bài 6. Untrusted root

**Tình huống:** Server gửi leaf, intermediate và root tự ký đầy đủ, nhưng browser công khai vẫn không tin.

**Đáp án:** Root được gửi không buộc browser tin. Cần certificate từ CA được browser target tin hoặc phân phối private CA root vào trust store thông qua chính sách được phê duyệt.

### Bài 7. `nginx -t` báo thành công

**Tình huống:** Cấu hình Nginx nạp được, nhưng browser từ chối certificate vì SAN thiếu hostname.

**Đáp án:** `nginx -t` không thay hostname verification của client. Dùng `openssl s_client -verify_hostname`, `curl` và kiểm tra SAN certificate đang được gửi.

### Bài 8. Sai SNI

**Tình huống:** Nginx có hai HTTPS virtual hosts cùng IP. Lệnh `openssl s_client -connect IP:443` thấy certificate của default server.

**Đáp án:** Cần thêm `-servername <hostname>` để kiểm tra SNI đúng. Default certificate khi không có SNI không chứng minh virtual host theo hostname bị cấu hình sai.

### Bài 9. Frontend đúng nhưng backend TLS lỗi

**Tình huống:** Browser xác minh frontend thành công, nhưng Nginx trả 502 khi `proxy_pass https://backend_pool;`.

**Đáp án:** Kiểm tra error log và TLS hop thứ hai: `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify`, trust CA và certificate/chain backend. Không chỉ sửa frontend certificate.

### Bài 10. `ssl_trusted_certificate` có tự bổ sung chain gửi browser?

**Đáp án:** Không. Nó không thay thế `ssl_certificate` với fullchain gửi đến client. Xem vai trò directive ở Nginx server và xác minh bằng `openssl s_client -showcerts`.

### Bài 11. Chỉ IPv6 lỗi

**Tình huống:** Curl qua IPv4 nhận certificate mới; qua IPv6 nhận certificate cũ.

**Đáp án:** Kiểm tra AAAA, listener IPv6, default server/virtual hosts trên IPv6 và các node kết nối. Việc đổi file một listener IPv4 không bảo đảm đường IPv6 đã dùng cùng certificate.

### Bài 12. Certbot renew thành công nhưng TLS vẫn lỗi

**Đáp án:** Kiểm tra deploy hook/reload, đường dẫn symlink/secret, certificate chain và chứng thư thực tế ở từng endpoint. Thành công khi cấp/gia hạn không đồng nghĩa đã triển khai.

### Bài 13. Dùng `curl --resolve`

**Câu hỏi:** Vì sao `curl --resolve app.example.test:443:IP https://app.example.test/` tốt hơn `curl https://IP/` khi thử vhost?

**Đáp án:** Cách đầu giữ hostname trong URL cho SNI và xác minh certificate, đồng thời chỉ định IP kết nối. Cách sau dùng IP literal làm identity của URL nên có thể không gửi SNI DNS và yêu cầu certificate có SAN loại IP.

### Bài 14. Đủ chain vẫn lỗi trên một nhóm client

**Đáp án:** Có thể trust root/chain path khác nhau, CA cũ bị loại khỏi trust store, clock sai hoặc chính sách algorithm/EKU của client khác. Xác minh với trust store và hệ điều hành/browser mục tiêu, không bỏ verification.

### Bài 15. Certificate đã hết hạn nhưng app vẫn trả 200

**Tình huống:** `curl -k` nhận 200 từ endpoint có certificate hết hạn.

**Đáp án:** `-k` đã tắt kiểm tra chứng thư nên HTTP 200 không chứng minh TLS identity hợp lệ. Cần gia hạn/cấp lại và thử không dùng `-k`.

## 18. Checklist sửa lỗi trước khi kết thúc incident

- [ ] Đã xác định **đúng TLS termination point**: Nginx, CDN, LB hay HTTPS upstream.
- [ ] Đã ghi đúng hostname, port, IP, IPv4/IPv6 và SNI.
- [ ] Đã xem certificate **thực sự được gửi** qua mạng, không chỉ file trên đĩa.
- [ ] Đã kiểm tra `notBefore`, `notAfter` và đồng hồ UTC.
- [ ] Đã kiểm tra certificate SAN bao phủ hostname URL.
- [ ] Đã kiểm tra default server và tình huống không có SNI.
- [ ] Đã đối chiếu leaf, intermediate, root/trust anchor theo chính sách client.
- [ ] File `ssl_certificate` có leaf trước intermediate, private key ở file được bảo vệ riêng.
- [ ] Không nhầm `ssl_trusted_certificate` với file certificate chain gửi đến client.
- [ ] Đã kiểm tra key phù hợp và `nginx -t` thành công.
- [ ] Đã reload **đúng instance** và xác minh certificate trên mạng sau reload.
- [ ] Đã thử các Nginx nodes/PoP/CDN và cả IPv4/IPv6 nếu hệ thống có.
- [ ] Với HTTPS upstream, đã kiểm tra `proxy_ssl_server_name`, `proxy_ssl_name`, CA và verify policy.
- [ ] Không tắt hostname/CA verification bằng `-k` hoặc `proxy_ssl_verify off` để che lỗi.
- [ ] Đã xác nhận HTTP route/backend hoạt động **sau khi TLS verification thành công**.
- [ ] Đã có giám sát ngày hết hạn, gia hạn, deploy hook và cảnh báo lỗi TLS.
- [ ] Đã có phương án rollback và lịch sử certificate/serial/fingerprint theo từng endpoint.

## 19. Tổng kết

Ba loại lỗi **hết hạn, sai tên miền và thiếu chuỗi tin cậy** có cách chẩn đoán và sửa khác nhau:

- **Hết hạn/chưa hiệu lực:** kiểm tra `notBefore`/`notAfter`, clock và certificate đang được gửi; gia hạn/cấp lại và triển khai đúng TLS endpoint.
- **Sai tên miền:** so SAN với URL hostname; kiểm tra SNI, `server_name`, `default_server`, DNS/listener; cấp certificate phù hợp thay vì dùng HTTP Host để “sửa” TLS.
- **Thiếu chain hoặc không tin CA:** kiểm tra leaf/intermediates mà server gửi, root CA mà client tin; cấu hình `ssl_certificate` với fullchain đúng thứ tự, hoặc xử lý trust store theo chính sách.

Mọi kiểm tra phải được thực hiện **ở đúng chặng TLS**. Một Nginx frontend có certificate chuẩn vẫn có thể gặp lỗi TLS tới HTTPS backend nếu CA/SNI/certificate của upstream không hợp lệ. Ngược lại, lỗi certificate công khai có thể thuộc CDN/LB đứng trước Nginx chứ không phải origin.

Cuối cùng, một ca sửa HTTPS chỉ hoàn tất khi **client xác minh certificate thành công, HTTP routing hoạt động đúng và hệ thống đã có cơ chế phát hiện/giảm nguy cơ tái diễn**. Chạy `nginx -t` hoặc lấy HTTP 200 khi bỏ xác minh TLS không đủ làm bằng chứng.

## Tài liệu tham khảo

- [NGINX — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [NGINX — ngx_http_ssl_module: ssl_certificate](https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_certificate)
- [NGINX — ngx_http_ssl_module: ssl_trusted_certificate](https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_trusted_certificate)
- [NGINX — ngx_http_proxy_module: proxy_ssl_verify](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify)
- [NGINX — ngx_http_proxy_module: proxy_ssl_server_name](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_server_name)
- [OpenSSL — s_client manual](https://docs.openssl.org/master/man1/openssl-s_client/)
- [OpenSSL — verify manual](https://docs.openssl.org/master/man1/openssl-verify/)
- [OpenSSL — x509 manual](https://docs.openssl.org/master/man1/openssl-x509/)
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280)
- [RFC 6125 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc6125)
