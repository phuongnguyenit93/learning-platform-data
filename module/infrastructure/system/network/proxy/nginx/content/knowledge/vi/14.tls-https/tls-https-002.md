# Chứng thư, khóa riêng, chuỗi chứng thư và tên miền hợp lệ

## 1. Bài toán: HTTPS đã bật nhưng trình duyệt vẫn cảnh báo

Một website dùng Nginx làm reverse proxy cho API và frontend:

~~~mermaid
flowchart LR
    C["Trình duyệt\nhttps://shop.example.com"] -->|"TLS 443"| N["Nginx\nTLS termination"]
    N -->|"HTTP hoặc HTTPS"| A["Ứng dụng frontend"]
    N -->|"HTTP hoặc HTTPS"| B["Backend API"]
~~~

Người quản trị đã cấu hình:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop.crt;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Nginx khởi động được nhưng người dùng vẫn có thể gặp:

- **Tên miền không khớp chứng thư:** certificate chỉ hợp lệ cho `api.example.com` nhưng client truy cập `shop.example.com`.
- **Thiếu chứng thư trung gian:** server gửi leaf certificate mà không gửi intermediate cần thiết để client xây dựng chuỗi tin cậy.
- **Chứng thư hết hạn hoặc chưa có hiệu lực:** thời gian hệ thống, vòng đời certificate hoặc quy trình gia hạn có vấn đề.
- **Chứng thư tự ký không được tin cậy:** bản thân chữ ký có thể hợp lệ, nhưng client không tin root CA tương ứng.
- **Certificate và private key không cùng cặp:** Nginx thường không nạp được cấu hình, hoặc reload thất bại, khiến phiên bản cũ vẫn phục vụ traffic.
- **SNI/virtual host sai:** client kết nối đúng IP/cổng nhưng Nginx chọn một chứng thư khác.

Các lỗi này có bản chất khác nhau. **DNS trỏ đúng IP không chứng minh certificate hợp lệ. Có private key không chứng minh client tin CA. Gửi đủ chuỗi chứng thư không sửa được lỗi hostname mismatch.**

Bài thuộc chương **TLS và HTTPS** của mô-đun **NETWORK_PROXY_NGINX**: thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, upstream, cân bằng tải, TLS/HTTPS, đồng thời liên hệ cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi backend.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Mô tả vai trò của **chứng thư lá (leaf/server certificate)**, **khóa riêng**, **chứng thư trung gian (intermediate)** và **root CA**.
2. Phân biệt **xác thực tên miền** bằng Subject Alternative Name (SAN) với **xác minh chuỗi tin cậy** và **quyền sở hữu private key**.
3. Tạo bundle `fullchain.pem` đúng thứ tự và khai báo `ssl_certificate` / `ssl_certificate_key` của Nginx.
4. Kiểm tra cặp certificate–key, SAN, thời gian hiệu lực, Extended Key Usage và certificate chain bằng OpenSSL.
5. Hiểu ảnh hưởng của **SNI**, `server_name`, DNS và nhiều HTTPS virtual host dùng chung IP.
6. Phân biệt TLS **client → Nginx** với TLS **Nginx → upstream** khi dùng `proxy_pass https://...`.
7. Thực hành lab CA riêng, certificate nhiều SAN, HTTPS Nginx và `curl --cacert --resolve`.
8. Triển khai/gia hạn an toàn, bảo vệ khóa riêng và chẩn đoán các lỗi thường gặp mà không tắt kiểm tra TLS.

## 2. Bốn thành phần phải được phân biệt

~~~mermaid
flowchart TD
    A["Root CA\nTrust anchor ở phía client"] -->|"Ký / ủy quyền"| B["Intermediate CA\nChứng thư trung gian"]
    B -->|"Ký"| C["Leaf certificate\nshop.example.com"]
    C -->|"Public key tương ứng"| D["Private key\nchỉ server Nginx giữ"]
    E["Trình duyệt"] -->|"Kiểm tra chain + SAN + thời hạn"| C
    E -->|"TLS handshake, xác minh bằng public key"| D
~~~

Sơ đồ là **khái niệm**: client không nhận private key từ server và không đọc private key trực tiếp. TLS handshake dùng các phép mật mã chứng minh phía server có quyền sử dụng private key tương ứng; các bản TLS mới có cơ chế trao đổi khóa phiên riêng. Dòng cuối của sơ đồ chỉ biểu thị việc xác minh mật mã, không phải trao đổi khóa riêng.

| Thành phần | Chứa gì? | Ai thường giữ? | Có được gửi cho client? |
| --- | --- | --- | --- |
| **Leaf certificate** | Danh tính server, SAN, public key, thời hạn, issuer, chữ ký CA, các extension. | Nginx và client nhận khi handshake. | **Có.** |
| **Private key** | Vật liệu khóa bí mật tương ứng public key của leaf. | Chủ thể vận hành Nginx/HSM/secrets manager. | **Không bao giờ.** |
| **Intermediate certificate** | Public key và chứng nhận của CA trung gian, có quyền ký leaf nếu chính sách cho phép. | CA cấp phát; Nginx có thể gửi kèm. | **Thường có.** |
| **Root CA certificate** | Public key của trust anchor, thông thường tự ký. | Trust store của client. | Thường **không cần gửi** từ server. |

**Chứng thư (certificate) không phải là khóa riêng.** Trong certificate có **public key**, nhưng private key là dữ liệu mật tách biệt. Hai đối tượng có thể được lưu trong các file PEM riêng.

### 2.1. Private key cần được tạo và bảo vệ

Private key có thể dùng RSA hoặc elliptic curve như ECDSA. Mục tiêu không phải “khóa càng dài càng tốt bằng mọi giá” mà là thuật toán và tham số mạnh, tương thích với client và chính sách bảo mật.

Ví dụ một private key RSA dành cho lab:

~~~bash
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:2048 \
  -out server.key
~~~

Đối với production, sử dụng quy trình cấp phát khóa và thuật toán theo tiêu chuẩn tổ chức/CA, có thể dùng RSA 3072 hoặc ECDSA P-256/P-384 tùy tương thích. Chọn cấu hình phù hợp với Nginx, phần cứng và yêu cầu TLS thực tế.

Không gửi `server.key` qua email/chat, không commit lên Git, không đưa vào Docker image có thể phát tán rộng và không đặt trong thư mục web root có thể được phục vụ qua HTTP.

### 2.2. Certificate Signing Request (CSR) chưa phải certificate hợp lệ

CSR chứa public key, các thông tin yêu cầu và chữ ký chứng minh người gửi sở hữu private key tương ứng. Ví dụ:

~~~bash
openssl req -new \
  -key server.key \
  -out server.csr \
  -subj "/CN=shop.example.com"
~~~

CA sẽ xác minh quyền kiểm soát tên miền theo phương thức được phép và cấp leaf certificate dựa trên yêu cầu/policy. **CSR không tự cấp niềm tin cho client**. Một CSR có CN đúng nhưng certificate được cấp không có SAN phù hợp thì vẫn có thể thất bại khi xác minh hostname.

Ở các hệ thống hiện đại, cần đặc biệt quan tâm đến **SAN trong certificate đã được cấp**, không chỉ CN trong CSR.

## 3. Một HTTPS handshake xác minh những gì?

Giả sử client mở `https://shop.example.com`. Trên một TLS handshake hợp lệ, các bước có ý nghĩa như sau:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx TLS server
    C->>N: TCP connect + TLS ClientHello (SNI shop.example.com)
    N-->>C: Chọn certificate chain cho hostname
    Note over C: Kiểm tra SAN, chain, issuer, hiệu lực, usage
    Note over C,N: Trao đổi mật mã, chứng minh quyền sử dụng private key
    C->>N: HTTP GET / qua kết nối TLS
    N-->>C: HTTP response được bảo vệ trong TLS
~~~

Đây là sơ đồ rút gọn, **không phải một chuỗi bản tin TLS 1.2/1.3 đầy đủ**. Nhưng nó cho thấy điểm quan trọng: kiểm tra hostname/certificate xảy ra **trước khi client tin cậy và tiếp tục trao đổi HTTP ứng dụng**.

Một client xác minh certificate thông thường cần kiểm tra:

1. **Danh tính:** SAN có khớp hostname/IP trong URL không?
2. **Chuỗi tin cậy:** leaf được CA phù hợp ký, có thể xây dựng đường đến root CA mà client tin cậy không?
3. **Thời gian:** `Not Before` / `Not After` còn hợp lệ theo đồng hồ của client không?
4. **Mục đích sử dụng:** extension như `extendedKeyUsage = serverAuth` và `keyUsage` có phù hợp với TLS server không?
5. **Chữ ký/thuật toán:** chain dùng các thuật toán/chữ ký được client và chính sách bảo mật chấp nhận không?
6. **Thu hồi và chính sách:** tùy client và tình huống, trạng thái revocation, CT hoặc chính sách bổ sung có thể được kiểm tra.

**Có certificate và private key khớp chưa đủ để vượt qua các bước kiểm tra trên.**

## 4. Chứng thư lá: nhận diện server bằng SAN

Một leaf certificate X.509 có các trường như:

~~~text
Subject: CN = shop.example.com
Issuer: CN = Example Intermediate CA
Validity:
    Not Before: ...
    Not After : ...
Subject Public Key Info: ...
X509v3 Subject Alternative Name:
    DNS:shop.example.com
    DNS:www.shop.example.com
X509v3 Extended Key Usage:
    TLS Web Server Authentication
~~~

### 4.1. Subject và SAN khác nhau như thế nào?

- **Subject/CN** là thuộc tính danh tính trong chứng thư, từng được sử dụng để chỉ hostname server.
- **Subject Alternative Name (SAN)** là extension chứa các danh tính được certificate bao phủ, ví dụ `DNS:shop.example.com`.
- Client HTTPS hiện đại dựa vào **SAN** để xác minh hostname. **Không dựa vào CN như phương án thay thế đáng tin cậy** nếu certificate không có SAN phù hợp.

Ví dụ certificate có:

~~~text
DNS:shop.example.com
DNS:www.shop.example.com
~~~

Có thể hợp lệ cho cả hai URL:

~~~text
https://shop.example.com/
https://www.shop.example.com/
~~~

Nhưng không mặc nhiên hợp lệ cho:

~~~text
https://api.shop.example.com/
https://other.example.com/
~~~

**Cấu hình `server_name` của Nginx không tự bổ sung tên vào certificate**. Muốn phục vụ thêm hostname, cần certificate có SAN bao phủ hostname đó hoặc dùng certificate khác được cấu hình cho virtual host tương ứng.

### 4.2. Một certificate có thể có nhiều SAN

Một certificate có thể hợp lệ cho nhiều DNS names:

~~~text
DNS:app.example.com
DNS:api.example.com
DNS:admin.example.com
~~~

Điều này hữu ích khi nhiều HTTPS virtual host cùng chia sẻ certificate. Tuy nhiên:

- Tên cần được CA chấp nhận và kiểm soát quyền sở hữu theo quy trình cấp phát.
- Việc dùng chung certificate/private key mở rộng phạm vi ảnh hưởng khi private key bị lộ.
- Một nhóm tên miền nhạy cảm hoặc thuộc các đơn vị vận hành khác nhau có thể nên dùng certificate/key riêng để phân tách bảo mật.
- Các tên trong SAN xuất hiện trong certificate và có thể được ghi nhận trong hệ thống certificate transparency đối với chứng thư công khai; không dùng SAN công khai để giữ bí mật hostname nội bộ.

### 4.3. Wildcard không khớp mọi cấp miền

Một certificate có:

~~~text
DNS:*.example.com
~~~

thường khớp:

~~~text
api.example.com
shop.example.com
~~~

Nhưng **không khớp**:

~~~text
example.com
v1.api.example.com
~~~

Vì wildcard trong hostname certificate theo thực hành xác minh phổ biến chỉ bao phủ **một nhãn** ở vị trí phù hợp; không đại diện cho mọi độ sâu subdomain. Nếu cần cả apex domain và cấp con, certificate nên có cả:

~~~text
DNS:example.com
DNS:*.example.com
~~~

Không dựa vào wildcard ở public suffix như `*.com` hoặc `*.co.uk`; CA và các client có giới hạn/chính sách chống các mẫu nguy hiểm đó.

### 4.4. Truy cập bằng IP cũng cần SAN loại IP

Nếu người dùng mở:

~~~text
https://192.0.2.10/
~~~

Client đang xác minh **địa chỉ IP trong URL**, không phải `DNS:shop.example.com`. Một certificate cần có `iPAddress` SAN tương ứng với `192.0.2.10` để được xác minh theo danh tính IP, và còn phải có chuỗi tin cậy/hiệu lực hợp lệ.

Không coi `DNS:192.0.2.10` là tương đương chắc chắn với một IP SAN đúng loại. Trong lab nên giữ **hostname trong URL** và dùng `curl --resolve` để trỏ hostname về loopback, thay vì dùng URL `https://127.0.0.1` rồi cố sửa lỗi hostname bằng `-k`.

### 4.5. Tên miền quốc tế hóa và chữ hoa/thường

Với tên miền chứa ký tự Unicode, quá trình kiểm tra có thể liên quan đến biểu diễn IDNA/ASCII-compatible encoding (A-label, thường gọi punycode) và chính sách của CA/client. Khi làm certificate và routing production, phải xác nhận **dạng hostname thực tế trong URL, DNS, SAN, SNI và `server_name`** đều nhất quán; không suy rằng chuỗi Unicode hiển thị trong UI tự khớp byte-for-byte với SAN.

Tên DNS nói chung không phân biệt hoa/thường khi so khớp theo quy tắc hostname, nhưng các khác biệt về chuẩn hóa IDNA và dấu chấm cuối vẫn nên được kiểm tra bằng client thực tế.

## 5. Chuỗi chứng thư (certificate chain) và root trust

Một website công khai thường được cấp leaf bởi **intermediate CA**, intermediate được chứng nhận bởi **root CA**. Trình duyệt/OS có một **trust store** chứa những CA gốc được chấp nhận theo chính sách.

~~~mermaid
flowchart TD
    R["Root CA certificate\ncó trong trust store client"] -->|"Xác thực chữ ký / đường tin cậy"| I["Intermediate CA certificate"]
    I -->|"Xác thực chữ ký"| L["Leaf certificate\nSAN: shop.example.com"]
    N["Nginx gửi certificate chain"] --> L
    N --> I
    C["Client"] -->|"Xây chuỗi đến trust anchor"| R
~~~

Trên đường TLS, server thường gửi **leaf + intermediate(s)**. Root certificate thường đã có ở phía client, nên việc gửi root từ server thường không cần thiết và không làm một root chưa được tin tưởng trở nên tin cậy.

### 5.1. Những file PEM thường gặp

Một nhà cung cấp certificate có thể giao:

~~~text
leaf.pem
intermediate.pem
root.pem
privkey.pem
~~~

Cấu hình Nginx HTTP thường sử dụng:

~~~nginx
ssl_certificate     /etc/nginx/tls/fullchain.pem;
ssl_certificate_key /etc/nginx/tls/privkey.pem;
~~~

`fullchain.pem` nên chứa:

~~~text
-----BEGIN CERTIFICATE-----
... leaf certificate ...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
... intermediate CA certificate ...
-----END CERTIFICATE-----
~~~

Nếu có nhiều intermediates, thứ tự thường là **leaf trước**, tiếp theo intermediate ký leaf rồi các intermediate cao hơn cần thiết. Không chèn private key vào `fullchain.pem`. Root thường không cần gửi kèm.

Có thể tạo file bundle từ các PEM đã nhận:

~~~bash
cat leaf.pem intermediate.pem > fullchain.pem
~~~

**Điều kiện:** xác nhận leaf và intermediate thực sự thuộc cùng một chain và đúng thứ tự; không nối bừa hai chứng thư chỉ vì tên file giống nhau.

### 5.2. Thiếu intermediate có thể làm một số client lỗi, số khác không

Một số trình duyệt hoặc hệ điều hành có thể đã cache intermediate, hoặc có cơ chế tải bổ sung từ thông tin AIA trong certificate. Vì thế một máy truy cập thành công **không chứng minh server gửi đủ chain cho mọi client**.

Client mới, chương trình dòng lệnh, thiết bị nhúng hoặc môi trường có trust store hạn chế có thể báo:

~~~text
unable to get local issuer certificate
unable to verify the first certificate
certificate verify failed
~~~

Lỗi này là **không xây được chain tin cậy** trong ngữ cảnh client, khác **hostname mismatch**. Phải kiểm tra cả certificate mà server gửi, intermediates và trust store của client.

### 5.3. Gửi sai thứ tự có thể khiến cấu hình Nginx không nạp được

Nếu `ssl_certificate` trỏ tới bundle mở đầu bằng intermediate trong khi `ssl_certificate_key` là private key của leaf, Nginx có thể từ chối vì public key của certificate đầu tiên không khớp private key đã cấu hình.

Quy tắc thực hành: **certificate đầu tiên trong bundle là leaf tương ứng `ssl_certificate_key`**. Theo sau mới là các intermediates phục vụ chain.

### 5.4. ssl_trusted_certificate không thay thế ssl_certificate

Nginx có directive `ssl_trusted_certificate` để chỉ định những certificate tin cậy phục vụ các tác vụ xác minh, chẳng hạn liên quan client certificates hoặc OCSP stapling theo cấu hình.

Nó **không thay thế** nhu cầu dùng `ssl_certificate` để trình bày leaf và chain phù hợp cho client:

~~~nginx
ssl_certificate     /etc/nginx/tls/fullchain.pem;
ssl_certificate_key /etc/nginx/tls/privkey.pem;
~~~

Khi cấu hình OCSP stapling hoặc mTLS, hãy kiểm tra riêng chain/CA dùng cho xác minh; đừng nghĩ chỉ thêm `ssl_trusted_certificate` là client tự nhận intermediate bị thiếu từ máy chủ.

## 6. Ba phép kiểm tra riêng: tên, chain và khóa riêng

Một câu hỏi vận hành hữu ích là: “Certificate này đúng tên miền, đúng chain và đúng private key chưa?”. Phải thực hiện **ba loại kiểm tra độc lập**.

| Phép kiểm | Cần chứng minh | Không chứng minh điều gì? |
| --- | --- | --- |
| Kiểm tra SAN | Certificate bao phủ hostname/IP client truy cập. | Không chứng minh CA được tin cậy hoặc key khớp. |
| Kiểm tra chain | Có đường chữ ký/ủy quyền đến trust anchor được tin cậy. | Không chứng minh SAN đúng hostname. |
| Kiểm tra cặp key | Private key của Nginx tương ứng public key của leaf. | Không chứng minh CA hoặc hostname hợp lệ. |

### 6.1. Xem Subject, Issuer, SAN và thời hạn bằng OpenSSL

~~~bash
openssl x509 -in leaf.pem -noout -subject -issuer -dates
openssl x509 -in leaf.pem -noout -ext subjectAltName
openssl x509 -in leaf.pem -noout -text
~~~

Tìm:

- `subject=...`: danh tính certificate được cấp.
- `issuer=...`: CA đã ký certificate.
- `notBefore=...` / `notAfter=...`: thời gian hiệu lực.
- `X509v3 Subject Alternative Name`: các `DNS:...` và `IP Address:...`.
- `X509v3 Extended Key Usage`: thường có `TLS Web Server Authentication` đối với leaf dùng cho TLS server.

Nếu chỉ muốn kiểm tra còn hợp lệ sau một khoảng thời gian, có thể dùng:

~~~bash
# Exit code 0 nếu certificate còn thời hạn > 30 ngày
# (30 * 24 * 60 * 60 = 2592000 giây).
openssl x509 -in leaf.pem -noout -checkend 2592000
~~~

Giá trị phải phù hợp chính sách giám sát, lịch gia hạn và thời gian triển khai. `-checkend` chỉ xem hạn của certificate **trong file đã kiểm tra**; không chứng minh server đang phục vụ chính file đó.

### 6.2. So sánh public key từ leaf với private key

Không in private key ra stdout hoặc log. Hãy trích **public key** từ mỗi nguồn, chuẩn hóa DER, rồi băm để so sánh:

~~~bash
# Public key trích từ certificate:
openssl x509 -in leaf.pem -noout -pubkey \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

# Public key suy ra từ private key:
openssl pkey -in privkey.pem -pubout -outform DER \
  | openssl dgst -sha256
~~~

**Hai giá trị băm phải giống nhau** nếu leaf và private key tương ứng. Cách này áp dụng được cho nhiều loại key được OpenSSL hỗ trợ, không phụ thuộc mẹo so modulus riêng cho RSA. Nếu private key được mã hóa, OpenSSL có thể hỏi passphrase qua kênh nhập phù hợp; không đưa passphrase trực tiếp vào command history.

Ví dụ đầu ra minh họa:

~~~text
SHA2-256(stdin)= 7d...e1
SHA2-256(stdin)= 7d...e1
~~~

Không dựa vào số fingerprint ví dụ; so sánh các giá trị từ **file thật**. Việc key khớp không chứng minh certificate có chain và SAN phù hợp.

### 6.3. Kiểm tra chain bằng trust anchor đã biết

Giả sử có `leaf.pem`, `intermediate.pem` và root certificate `trusted-root.pem` mà tổ chức/chủ thể kiểm thử chủ động tin cậy:

~~~bash
openssl verify \
  -purpose sslserver \
  -verify_hostname shop.example.com \
  -CAfile trusted-root.pem \
  -untrusted intermediate.pem \
  leaf.pem
~~~

Lệnh yêu cầu dựng chain tới root đã cung cấp và xác minh hostname/mục đích TLS server theo hỗ trợ của OpenSSL. Nó phù hợp cho một chain được kiểm soát trong lab/doanh nghiệp; **không thay thế hoàn toàn chính sách certificate của mọi trình duyệt** hay cơ chế revocation/CT.

Đối với certificate công khai, dùng trust store phù hợp của máy/client thật, hoặc `-CAfile` tới tập CA hợp lệ do tổ chức quản lý. Không lấy đại một file root từ Internet rồi coi mọi thứ được tin cậy.

## 7. Phân biệt DNS, SNI, Host và SAN

Một hostname xuất hiện ở nhiều nơi nhưng mỗi vị trí giải quyết **một nhiệm vụ khác nhau**:

~~~text
URL client:
  https://shop.example.com/products
          └──────┬──────┘
            Hostname cần xác minh

DNS phía client:
  shop.example.com  →  IP Nginx / LB

TLS ClientHello:
  SNI = shop.example.com

Nginx:
  listen 443 ssl;
  server_name shop.example.com;
  ssl_certificate fullchain.pem;

Certificate leaf:
  SAN = DNS:shop.example.com

HTTP:
  Host: shop.example.com

Proxy tới backend:
  proxy_pass http://127.0.0.1:3000;
~~~

### 7.1. SNI giúp chọn certificate trước HTTP

Nginx có thể dùng nhiều HTTPS virtual hosts trên cùng IP:443:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;
    ssl_certificate /etc/nginx/tls/shop.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.key;
    location / { proxy_pass http://127.0.0.1:3000; }
}

server {
    listen 443 ssl;
    server_name api.example.com;
    ssl_certificate /etc/nginx/tls/api.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api.key;
    location / { proxy_pass http://127.0.0.1:4000; }
}
~~~

Khi client gửi **SNI=api.example.com**, Nginx có thể chọn certificate tương ứng trong TLS handshake. Sau đó, HTTP Host vẫn ảnh hưởng định tuyến request. Hai tên **thường trùng nhau** nhưng không nên dựa vào việc chúng luôn đồng nhất, nhất là khi xét connection reuse, proxy, HTTP/2 hoặc client tùy biến.

### 7.2. Nếu client không gửi SNI?

Khi client không gửi SNI, Nginx phải dùng certificate của **default server** thích hợp với địa chỉ/cổng TLS đã chọn. Nếu default certificate không hợp lệ cho hostname mà client mong muốn, TLS hostname verification sẽ thất bại.

Vì vậy **default_server** phải được thiết kế có chủ đích. Không dùng một certificate nhạy cảm của hệ thống khác như mặc định chỉ vì nó dễ cấu hình; cũng không kỳ vọng Nginx có thể đọc HTTP Host trước rồi quay lại chọn certificate trong cùng TLS handshake.

### 7.3. Thay IP bằng curl --resolve vẫn giữ đúng SNI/hostname

Để thử Nginx ở một IP khác mà không sửa DNS public:

~~~bash
curl -i \
  --resolve shop.example.com:443:192.0.2.10 \
  https://shop.example.com/
~~~

**`192.0.2.10` chỉ là địa chỉ ví dụ**; hãy thay bằng IP máy chủ kiểm thử thực. `--resolve` nói với curl dùng IP được chỉ định để kết nối, còn hostname trong URL vẫn là `shop.example.com`, nên SNI và certificate hostname verification được kiểm tra với hostname đó.

Đây là phép thử tốt hơn việc dùng URL `https://192.0.2.10` rồi thêm `-k` để bỏ qua lỗi danh tính. **`-k`/`--insecure` chỉ bỏ qua xác minh certificate; không chứng minh TLS được triển khai an toàn.**

### 7.4. HTTP Host không tạo SAN mới

Nginx có thể chấp nhận `Host: shop.example.com` trong HTTP request nhưng certificate trình bày lại chỉ có `DNS:api.example.com`. Trình duyệt sẽ không chấp nhận certificate chỉ vì Host header đúng. **Danh tính phải được xác minh trong TLS**, không sửa bằng rewrite URL hay `proxy_set_header Host`.

## 8. Cấu hình Nginx HTTPS thực tế: certificate và key là một cặp

Một mẫu HTTP server block cho tên miền đã có certificate hợp lệ:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/shop-https-access.log;
    error_log  /var/log/nginx/shop-https-error.log warn;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

**Giả định:** Nginx build có hỗ trợ TLS phiên bản đã cấu hình; certificate và private key đúng file và còn hiệu lực; port 443 được cấp quyền và trỏ tới Nginx. Địa chỉ backend `127.0.0.1:3000` chỉ là ví dụ, không phải một ứng dụng có sẵn.

### Tại sao cần fullchain?

`ssl_certificate` nên trỏ tới file bắt đầu bằng leaf và kèm những intermediate cần thiết, để TLS server có thể gửi chain phù hợp. `ssl_certificate_key` trỏ tới **private key của leaf**.

Không đặt root CA của một tổ chức vào `ssl_certificate_key`; file key và file certificate là hai vật liệu khác nhau.

### http2 có bắt buộc không?

Không. HTTPS không bắt buộc phải dùng HTTP/2. Bản Nginx mới có thể dùng directive `http2 on;` thay vì một số cú pháp cũ đặt `http2` trong `listen`. Vì bài tập trung vào danh tính TLS, ví dụ để HTTP/2 là tùy chọn để tránh phụ thuộc version; chọn cấu hình HTTP/2 theo tài liệu Nginx và yêu cầu client thực tế.

### Bảo vệ private key trên máy chủ

Ví dụ quy trình cài certificate và private key trên một Nginx chạy bằng master process có quyền phù hợp:

~~~bash
sudo install -d -m 755 /etc/nginx/tls
sudo install -o root -g root -m 644 fullchain.pem \
  /etc/nginx/tls/shop.fullchain.pem
sudo install -o root -g root -m 600 privkey.pem \
  /etc/nginx/tls/shop.privkey.pem
~~~

Đây là **một mẫu triển khai trên Linux**, không áp dụng nguyên xi cho container non-root, rootless Nginx, Windows hoặc nơi quản lý secrets bằng HSM. Người quản trị phải bảo đảm **quyền đọc đủ cho quá trình Nginx thực sự nạp khóa**, nhưng không cho người dùng/ứng dụng khác đọc hoặc sao chép private key.

Không dùng `chmod 777` để “sửa lỗi quyền”. Không đặt private key trong `/usr/share/nginx/html`, thư mục public assets hoặc log. Việc sao lưu private key cũng phải được mã hóa và giới hạn quyền truy cập; rotation cần thay **cặp** certificate/key tương ứng.

## 9. Gia hạn, thay certificate và rollback

Một certificate công khai có thời hạn; bảo mật và khả dụng phụ thuộc vào **quy trình gia hạn và triển khai thực tế**, không chỉ có file mới.

### 9.1. Quy trình cập nhật an toàn

1. **Kiểm tra file hiện tại:** SAN, issuer, notAfter, fingerprint, chain và đường dẫn Nginx sử dụng.
2. **Chuẩn bị certificate mới:** có SAN bao phủ mọi hostname cần phục vụ, intermediate chain đúng.
3. **Xác minh key match:** so sánh public key từ leaf và private key, tránh dùng nhầm cặp.
4. **Kiểm tra chain/trust:** thử với trust store hoặc CA cụ thể theo hợp đồng.
5. **Triển khai atomically khi có thể:** hạn chế trạng thái file certificate mới nhưng key còn cũ; dùng staging/rename/symlink được quản lý nhất quán.
6. **Chạy kiểm tra cú pháp và khả năng nạp:** `nginx -t` trên đúng instance, xác minh exit code thành công.
7. **Reload an toàn:** chỉ reload sau khi kiểm tra đạt; giữ kế hoạch rollback cả certificate và key.
8. **Kiểm tra server đang trình bày certificate mới:** dùng SNI, đúng IP/port và client verification.
9. **Giám sát lỗi:** TLS handshake, hostname mismatch, chain error, kết nối bị reset và expiry monitoring.
10. **Loại bỏ bản key cũ theo chính sách** sau khi xác nhận triển khai hoàn tất, đồng thời giữ khả năng rollback trong thời gian được phép.

Ví dụ:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

Chỉ dùng `systemctl` khi Nginx do systemd quản lý. Trong container hoặc ingress controller, áp dụng cơ chế quản lý/reload thực tế và kiểm tra config của đúng instance.

**`nginx -t` thành công không chứng minh certificate được trình bày cho mọi hostname từ mọi Nginx instance đều đúng.** Sau reload, dùng client thật với SNI/hostname và IP của từng entry point, nhất là khi có load balancer nhiều node.

### 9.2. ACME: gia hạn cũng cần domain validation

Các CA hỗ trợ ACME có những phương thức kiểm chứng quyền điều khiển miền, chẳng hạn:

- **HTTP-01:** CA kiểm tra challenge qua HTTP theo yêu cầu giao thức; thường đòi điểm vào public và route challenge tương thích.
- **DNS-01:** CA kiểm tra TXT record liên quan; thường được dùng khi cần cấp wildcard certificate theo chính sách ACME tương ứng.
- **TLS-ALPN-01:** kiểm chứng theo TLS với ALPN theo giao thức hỗ trợ.

Một hệ thống có DNS/proxy phức tạp cần bảo đảm challenge đi đúng máy/cấu hình trong thời gian xác thực. Nếu domain đi qua CDN/LB, việc challenge thất bại có thể do cache, redirect, firewall hoặc routing, không nhất thiết do private key.

Không đưa API token DNS hoặc secret của ACME account vào tệp public, command history hay log. Gia hạn thành công **không đồng nghĩa Nginx đã reload và đang sử dụng certificate mới**; phải kiểm tra thời hạn thực qua TLS.

### 9.3. HSTS nên triển khai có kiểm soát

Sau khi HTTPS hoạt động ổn định, hệ thống có thể dùng HTTP Strict Transport Security để yêu cầu browser sử dụng HTTPS trong khoảng thời gian được công bố. Tuy nhiên `includeSubDomains` và `preload` có tác động rộng và có thể khó quay lại nhanh. **Không bật HSTS dài hạn chỉ để sửa certificate không hợp lệ hoặc khi các subdomain chưa hỗ trợ HTTPS.**

### 9.4. Giám sát trước ngày hết hạn

Hãy giám sát ít nhất:

- `notAfter` của certificate đang phục vụ qua **SNI trên endpoint thật**, không chỉ file trên disk.
- Quá trình cấp/gia hạn, thử challenge, quyền ghi key/cert và reload.
- Khác biệt giữa các replica Nginx hoặc các vùng load balancing.
- Intermediate chain và thay đổi CA issuer/trust.
- Certificate của **upstream HTTPS** nếu Nginx kết nối tới backend qua TLS.

Nếu certificate vừa được thay nhưng client vẫn thấy cũ, kiểm tra TLS termination ở CDN/LB, caching/trạng thái instance và liệu client đang kết nối tới endpoint nào.

## 10. HTTPS client → Nginx khác HTTPS Nginx → backend

Một kiến trúc có thể gồm hai chặng:

~~~mermaid
flowchart LR
    C["Browser\nshop.example.com"] -->|"TLS #1\nchứng thư public"| N["Nginx"]
    N -->|"TLS #2\nchứng thư backend"| B["API\norders.internal"]
~~~

Mỗi chặng có **bên trình bày certificate, hostname/SNI, trust store và chính sách xác minh riêng**.

### 10.1. Nginx kết thúc TLS công khai, proxy HTTP nội bộ

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate /etc/nginx/tls/shop.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.privkey.pem;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Ở đây TLS chỉ bảo vệ client → Nginx; chặng Nginx → backend là HTTP plaintext. Điều này có thể phù hợp trong một số mạng tin cậy có biện pháp bảo vệ khác, nhưng phải đánh giá trust boundary và chính sách truyền dữ liệu của tổ chức.

### 10.2. Nginx proxy HTTPS tới backend

~~~nginx
location /api/ {
    proxy_pass https://orders.internal.example:443;

    proxy_ssl_server_name on;
    proxy_ssl_name orders.internal.example;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

    proxy_set_header Host orders.internal.example;
}
~~~

**Điểm quan trọng:**

- `ssl_certificate` / `ssl_certificate_key` của server block xử lý TLS **client → Nginx**.
- `proxy_ssl_server_name on` bật SNI ở chặng **Nginx → backend**.
- `proxy_ssl_name` xác định tên dùng cho TLS upstream; hostname certificate backend phải phù hợp.
- `proxy_ssl_verify on` bật xác minh certificate của backend; phải cung cấp trust phù hợp qua `proxy_ssl_trusted_certificate`.
- `proxy_set_header Host` điều khiển **HTTP Host**, không tự bật SNI hoặc xác minh certificate.

Một Nginx đang dùng certificate công khai hoàn toàn hợp lệ vẫn có thể trả 502 nếu chứng thư backend sai SAN, thiếu CA trust, SNI sai hoặc backend không hỗ trợ TLS trên cổng được chọn.

Mặc định xác minh chứng thư upstream của `proxy_ssl_verify` không nhất thiết được bật sẵn. Không triển khai upstream HTTPS với giả định rằng chỉ dùng `https://` là đã có xác minh danh tính peer; **hãy cấu hình kiểm tra certificate tường minh khi yêu cầu bảo mật đòi hỏi**.

## 11. Lỗi TLS trong hệ thống nhiều virtual host và nhiều backend

| Tình huống | Nguyên nhân có thể | Cách phân biệt |
| --- | --- | --- |
| Browser cảnh báo `certificate name mismatch` | SAN không khớp hostname trong URL. | Kiểm tra SAN leaf và SNI của request. |
| Browser báo `unknown issuer` / `unable to get local issuer` | Client thiếu CA trust hoặc server gửi thiếu intermediate. | Xem chain gửi trên mạng và trust store của client. |
| `nginx -t` báo private key mismatch | Leaf đầu bundle không khớp private key cấu hình. | So sánh public key hashes, thứ tự fullchain. |
| Client thấy cert của domain khác | SNI không đúng/thiếu, default_server hoặc virtual host sai. | `openssl s_client -servername ...`; `curl --resolve`. |
| Chỉ một hostname gặp lỗi TLS | SAN thiếu hostname, server block có certificate khác hoặc client DNS khác. | So từng virtual host, SNI, DNS và chứng thư thực nhận. |
| HTTPS ngoài Nginx ổn nhưng API trả 502 | Chặng Nginx → backend có DNS/port/TLS/Host sai. | Error log upstream, `proxy_ssl_*`, backend logs. |
| Certificate hết hạn dù có file mới | Reload chưa thành công, nhầm instance hoặc CDN/LB vẫn phục vụ cert cũ. | Kiểm tra endpoint thật và fingerprint/thời hạn. |
| Chỉ một số client lỗi chain | Intermediate thiếu/sai, trust store khác nhau. | Kiểm tra đầy đủ chain qua nhiều client sạch. |
| Tên wildcard không khớp subdomain lồng sâu | `*.example.com` không bao phủ `v1.api.example.com`. | Đọc SAN theo từng label hostname. |
| Đổi DNS sang IP mới rồi TLS lỗi | Server mới chưa có certificate/virtual host tương ứng. | `curl --resolve` giữ SNI và hostname. |
| Truy cập bằng IP bị certificate mismatch | Leaf chỉ có DNS SAN, không có IP SAN. | Kiểm tra URL client và SAN loại IP. |
| mTLS thất bại | Server yêu cầu client certificate riêng, client không cung cấp/không có CA trust. | Phân biệt xác minh server và xác thực client. |

**Không chữa các lỗi trên bằng cách bỏ kiểm tra hostname, dùng `curl -k` vĩnh viễn hoặc tắt `proxy_ssl_verify`.** Các biện pháp đó chỉ che đi tín hiệu sai ranh giới tin cậy.

## 12. Lab có thể tái hiện: CA riêng, certificate hai SAN và Nginx

Lab này mô phỏng HTTPS có trust chain **Root CA thử nghiệm → server certificate**, không cần DNS công khai, không cần mua certificate và không sử dụng CA của production.

Mục tiêu:

1. Tạo một **CA riêng chỉ dùng trong lab**.
2. Tạo private key và CSR của server.
3. Cấp leaf certificate có hai DNS SAN: `app.lab.test` và `api.lab.test`.
4. Cấu hình Nginx HTTPS loopback, đồng thời proxy một route đến backend giả lập.
5. Thử client tin CA bằng `curl --cacert`, kiểm tra hostname đúng/sai.
6. So sánh certificate/key match và chứng thư mà Nginx thật sự gửi.

**Điều kiện:** máy Linux lab có OpenSSL, Nginx và curl; các port `18443` và `18081` chưa bị chiếm; bạn có quyền tạo file thử nghiệm bên ngoài mã nguồn học liệu và sửa cấu hình Nginx lab. **Các lệnh tạo file bên dưới là hướng dẫn cho người học**, không phải lệnh worker thực thi trên workspace. Không dùng CA/private key lab cho production.

### 12.1. Tạo thư mục riêng, khóa riêng CA và root certificate

Trong một thư mục thực hành có quyền bảo vệ phù hợp:

~~~bash
mkdir -p tls-lab
cd tls-lab

# Root CA chỉ dùng cho thử nghiệm, hiệu lực ngắn.
openssl req -x509 -new -nodes -newkey rsa:3072 \
  -sha256 -days 7 \
  -keyout lab-ca.key -out lab-ca.pem \
  -subj "/CN=Local Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

chmod 600 lab-ca.key
~~~

`-addext` cần phiên bản OpenSSL hỗ trợ; nếu bản cũ hơn không nhận tham số, sử dụng file cấu hình OpenSSL thay thế và kiểm tra extensions kết quả.

**Private key của CA `lab-ca.key` còn nhạy cảm hơn key của một website**: nó có thể ký các leaf khác được những client tin CA đó chấp nhận. Không cài root CA lab vào trust store toàn máy/browser một cách không kiểm soát. Thay vào đó, lab chỉ cho `curl` tin CA bằng tham số `--cacert` theo từng lệnh.

### 12.2. Tạo private key và CSR cho server

~~~bash
openssl req -new -nodes -newkey rsa:2048 \
  -keyout lab-server.key -out lab-server.csr \
  -subj "/CN=app.lab.test"

chmod 600 lab-server.key
~~~

CN trong CSR được đặt để dễ đọc, nhưng **SAN mới là phần client hiện đại dùng để xác minh hostname**. Ta sẽ thêm SAN vào leaf khi ký.

### 12.3. Định nghĩa SAN và server authentication extensions

Tạo file `server.ext` trong thư mục lab:

~~~ini
[ server_ext ]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = @dns_names

[ dns_names ]
DNS.1 = app.lab.test
DNS.2 = api.lab.test
~~~

Vì lab dùng RSA và TLS server, ví dụ bao gồm `digitalSignature`, `keyEncipherment` và `serverAuth` theo mục đích minh họa. Với thuật toán/cấu hình khác, bộ extension phù hợp có thể khác; sản phẩm CA và client có thể áp chính sách chặt hơn.

Ký CSR bằng root CA lab:

~~~bash
openssl x509 -req \
  -in lab-server.csr \
  -CA lab-ca.pem -CAkey lab-ca.key -CAcreateserial \
  -out lab-server.crt \
  -days 2 -sha256 \
  -extfile server.ext -extensions server_ext
~~~

Vì CA lab **ký trực tiếp leaf**, chuỗi chỉ gồm leaf → root, **không có intermediate**. Nginx chỉ cần gửi leaf `lab-server.crt`; client được cung cấp `lab-ca.pem` làm trust anchor bằng `curl --cacert`. Trong production khi CA có intermediate, dùng `fullchain.pem` gồm leaf rồi intermediate(s) như phần 5.

### 12.4. Kiểm tra certificate trước khi đặt vào Nginx

~~~bash
openssl x509 -in lab-server.crt -noout -subject -issuer -dates
openssl x509 -in lab-server.crt -noout -ext subjectAltName

openssl verify \
  -CAfile lab-ca.pem \
  -purpose sslserver \
  -verify_hostname app.lab.test \
  lab-server.crt

openssl verify \
  -CAfile lab-ca.pem \
  -purpose sslserver \
  -verify_hostname api.lab.test \
  lab-server.crt
~~~

Hai lệnh verify sau phải thành công nếu tất cả bước tạo certificate được thực hiện đúng và phiên bản OpenSSL hỗ trợ các tham số.

Thử tên **không** có SAN:

~~~bash
openssl verify \
  -CAfile lab-ca.pem \
  -purpose sslserver \
  -verify_hostname other.lab.test \
  lab-server.crt
~~~

Kỳ vọng thất bại vì **hostname mismatch** mặc dù CA là CA lab đang được chỉ định tin cậy. Đây là bằng chứng rằng **trust chain hợp lệ không thay thế hostname match**.

### 12.5. Đặt certificate và private key ở đường dẫn Nginx

Ví dụ một master Nginx chạy với quyền đọc key theo mô hình dịch vụ Linux thông thường:

~~~bash
sudo install -d -m 755 /etc/nginx/tls

sudo install -o root -g root -m 644 lab-server.crt \
  /etc/nginx/tls/lab-server.crt

sudo install -o root -g root -m 600 lab-server.key \
  /etc/nginx/tls/lab-server.key
~~~

**Không** sao chép `lab-ca.key` vào thư mục Nginx: Nginx không cần private key của CA để phục vụ TLS. Cũng không dùng `lab-ca.pem` làm `ssl_certificate` thay cho leaf.

### 12.6. Hai listener Nginx: TLS frontend và backend HTTP giả lập

Trong file được `http` include, cấu hình:

~~~nginx
# Nginx trả HTTPS trên loopback.
server {
    listen 127.0.0.1:18443 ssl;
    server_name app.lab.test api.lab.test;

    ssl_certificate     /etc/nginx/tls/lab-server.crt;
    ssl_certificate_key /etc/nginx/tls/lab-server.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/tls-lab-access.log;
    error_log  /var/log/nginx/tls-lab-error.log warn;

    location = /health {
        default_type text/plain;
        return 200 "nginx-https-ok host=$host\n";
    }

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://127.0.0.1:18081;
    }
}

# Backend HTTP giả lập, không yêu cầu certificate.
server {
    listen 127.0.0.1:18081;
    server_name api-backend.lab.test;

    location / {
        default_type text/plain;
        return 200 "backend-ok host=$host uri=$request_uri\n";
    }
}
~~~

Các listener chỉ bind loopback, không phục vụ Internet. Vì `proxy_pass` trong `location /api/` **không kèm phần URI**, backend nhận path như `/api/orders/42` nếu không có rewrite. Đây là lựa chọn rõ ràng để bài lab tập trung vào certificate/TLS chứ không tạo thêm biến số về URI prefix.

### 12.7. Kiểm tra và nạp cấu hình Nginx

Trên Linux có systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

**Chỉ reload khi `nginx -t` thành công**. Nếu Nginx chưa chạy, dùng quy trình start; trong container không có systemd, dùng cơ chế reload tương ứng. Kiểm tra các port:

~~~bash
sudo ss -ltnp
~~~

Tìm `127.0.0.1:18443` và `127.0.0.1:18081`. Nếu Nginx không nạp được key vì quyền, hãy kiểm tra user thực của master/service và path; không mở quyền đọc key cho mọi người.

### 12.8. Thử hostname đúng qua curl --resolve

Từ thư mục chứa `lab-ca.pem`:

~~~bash
curl -i \
  --cacert lab-ca.pem \
  --resolve app.lab.test:18443:127.0.0.1 \
  https://app.lab.test:18443/health
~~~

Dự kiến HTTP 200:

~~~text
nginx-https-ok host=app.lab.test
~~~

Lệnh `--resolve` chỉ định curl kết nối tới loopback, nhưng URL vẫn giữ hostname `app.lab.test`, nên SNI và kiểm tra hostname certificate vẫn dựa trên `app.lab.test`.

Tiếp tục thử SAN thứ hai:

~~~bash
curl -i \
  --cacert lab-ca.pem \
  --resolve api.lab.test:18443:127.0.0.1 \
  https://api.lab.test:18443/api/orders/42
~~~

Dự kiến body backend:

~~~text
backend-ok host=api.lab.test uri=/api/orders/42
~~~

Nginx TLS termination đã thành công; backend giả lập dùng HTTP ở cổng 18081 **không cần có certificate TLS riêng** trong kiến trúc lab này.

### 12.9. Thử hostname không hợp lệ

~~~bash
curl -i \
  --cacert lab-ca.pem \
  --resolve other.lab.test:18443:127.0.0.1 \
  https://other.lab.test:18443/health
~~~

Kỳ vọng **curl từ chối certificate** do không có `DNS:other.lab.test` trong SAN. Nginx vẫn có thể phục vụ một default HTTPS virtual host cho IP/cổng đó, nhưng điều này không làm certificate đã ký trở nên hợp lệ cho tên mới.

**Không thêm `-k` để khiến bài kiểm thử hostname “đạt”.** Nếu tắt xác minh certificate, bạn đang xóa đúng phép kiểm cần quan sát.

### 12.10. Xem certificate thật được Nginx trình bày

~~~bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.lab.test \
  -showcerts \
  -verify_hostname app.lab.test \
  -verify_return_error \
  -CAfile lab-ca.pem \
  </dev/null
~~~

Kiểm tra thông tin verify, certificate chain, tên SAN và handshake. Một cách trích leaf qua pipeline:

~~~bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.lab.test \
  -showcerts </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName
~~~

Pipeline trên phục vụ **xem certificate đầu tiên** mà Nginx trình bày. Trong production, để kiểm tra **toàn bộ chain**, cần xem danh sách `-showcerts`, intermediates và verify status; việc trích leaf đơn lẻ không chứng minh chain đủ.

### 12.11. So sánh private key và leaf trong lab

~~~bash
openssl x509 -in lab-server.crt -noout -pubkey \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in lab-server.key -pubout -outform DER \
  | openssl dgst -sha256
~~~

Hai hash khớp là bằng chứng certificate/key thuộc cùng cặp. Nếu người quản trị lỡ cấu hình private key khác, `nginx -t` có thể từ chối reload trước khi một cấu hình hỏng được nạp.

### 12.12. Đọc log và dọn dẹp

~~~bash
sudo tail -n 50 /var/log/nginx/tls-lab-access.log
sudo tail -n 50 /var/log/nginx/tls-lab-error.log
~~~

Sau lab, dọn các server block thử nghiệm theo quy trình quản lý cấu hình, reload an toàn và xóa các private key thử nghiệm theo chính sách. **Không import root CA lab vào trust store production**, và không dùng key/cert lab cho website thật.

## 13. Ma trận kiểm thử certificate/TLS trước production

| Hạng mục | Phép thử | Điều kiện đạt |
| --- | --- | --- |
| SAN chính | `openssl x509 -ext subjectAltName` | Có hostname trong URL, đúng loại SAN. |
| SAN alias | `www`, `api`, các tên được công bố | Mọi tên cần phục vụ đều được bao phủ. |
| Wildcard | Apex, một nhãn, nhiều nhãn | Không giả định wildcard khớp mọi cấp. |
| Private key | So public key hashes | Hai hash tương ứng giống nhau. |
| Chuỗi | `openssl verify` với CA/intermediate | Có đường tin cậy theo policy client. |
| Fullchain | `openssl s_client -showcerts` | Server trình bày leaf và intermediate(s) cần thiết. |
| Hiệu lực | `-dates` / `-checkend` | Chưa hết hạn, có thời gian dự phòng gia hạn. |
| TLS/SNI | `openssl s_client -servername` | Đúng certificate cho mỗi hostname. |
| DNS đến endpoint | `curl --resolve` | Đúng IP/cổng mà vẫn giữ hostname validation. |
| HTTP Host và route | `curl` với hostname tương ứng | Đúng `server_name`/`location`/upstream. |
| TLS upstream | `proxy_ssl_name`/`proxy_ssl_verify` | Backend identity và CA được xác minh. |
| Nhiều Nginx nodes | Kiểm tra từng IP LB/instance | Cùng phiên bản certificate mong đợi. |
| Reload | `nginx -t` và kết nối thực sau reload | File đang phục vụ là bản mới và còn hợp lệ. |
| Thu hồi/expiry | Metrics và cảnh báo | Không để certificate hết hạn mới phát hiện. |

### 13.1. Vì sao phải thử trên endpoint thật, không chỉ file?

Bạn có thể kiểm tra `/etc/nginx/tls/shop.fullchain.pem` là certificate mới và hợp lệ, nhưng người dùng vẫn thấy certificate cũ nếu:

- Nginx chưa reload hoặc reload thất bại.
- Nhiều node sau load balancer chưa được triển khai đồng bộ.
- TLS được kết thúc tại CDN/edge/LB trước khi request đến Nginx.
- Client thực sự kết nối tới IP khác do DNS/cache.
- Server block được chọn bởi SNI khác với block người quản trị nghĩ.

Do đó bước xác nhận cuối phải là **một HTTPS handshake có hostname/SNI đúng đến đúng endpoint**, không phải chỉ kiểm tra file disk.

## 14. Các lỗi và cách chẩn đoán theo thông báo

| Triệu chứng hoặc thông báo | Lớp lỗi | Kiểm tra ưu tiên |
| --- | --- | --- |
| `certificate verify failed: hostname mismatch` | Danh tính hostname | SAN, URL, SNI, certificate thực nhận. |
| `unable to get local issuer certificate` | Chuỗi/trust store | Fullchain, intermediate, CA được client tin. |
| `self-signed certificate` / `unknown CA` | Trust anchor | Root CA thử nghiệm/chính sách client, không dùng `-k` production. |
| `certificate has expired` | Thời gian | `notAfter`, đồng hồ hệ thống, lịch gia hạn, endpoint đang phục vụ. |
| `certificate is not yet valid` | Thời gian | `notBefore`, lệch đồng hồ client/server. |
| `key values mismatch` trong `nginx -t` | Cặp certificate/key | Key hash, leaf đầu tiên của bundle, path đang trỏ. |
| `Permission denied` khi đọc key | Quyền file | Owner/mode, service user, container mount, SELinux/AppArmor nếu dùng. |
| `no suitable key share` / handshake failure | TLS algorithm/protocol | TLS versions, key type, cipher/curves, tương thích client. |
| Chỉ domain thứ hai gặp certificate sai | Virtual host/SNI | `server_name`, default_server, cert path từng block. |
| HTTPS public ổn nhưng API 502 | Nginx → upstream | DNS, port, HTTP-vs-HTTPS, `proxy_ssl_*`, backend certificate. |
| Browser thấy cert cũ sau gia hạn | Triển khai/đường đi | Reload, LB/CDN TLS termination, nhiều nodes, SNI. |
| Wildcard không khớp `a.b.example.com` | SAN wildcard | Wildcard chỉ bao phủ một nhãn theo quy tắc tương ứng. |
| Curl bằng IP lỗi nhưng hostname đúng chạy | IP SAN/SNI | Sử dụng URL hostname + `--resolve`. |
| Lỗi chỉ trên client cũ | Chain/trust hoặc thuật toán | Trust store, TLS version/cipher, intermediate, chính sách CA. |

### 14.1. Khi Nginx báo sai cặp key

Một trường hợp sai:

~~~nginx
ssl_certificate     /etc/nginx/tls/api.fullchain.pem;
ssl_certificate_key /etc/nginx/tls/shop.privkey.pem;
~~~

Nếu `api.fullchain.pem` và `shop.privkey.pem` không cùng cặp, Nginx có thể báo lỗi mismatch khi kiểm tra cấu hình. Sửa bằng đúng key được quản lý cho certificate API; **không tạo ngẫu nhiên key mới rồi kỳ vọng certificate cũ tự hợp lệ**.

### 14.2. Khi browser báo chain error

Không vội yêu cầu người dùng cài root CA không rõ nguồn. Hãy kiểm tra server có gửi **đúng intermediate** hay không, chain có đến CA đã được trust store của client tin cậy không, và client có chính sách trust riêng hay không.

Nếu website là public, dùng CA được client mục tiêu tin cậy. Với CA nội bộ, phải có quy trình quản lý root/intermediate, phân phối trust anchor cho client doanh nghiệp và vòng đời revoke/rotate rõ ràng.

### 14.3. Khi HTTPS chỉ lỗi ở một upstream node

Public certificate có thể hoàn toàn đúng, nhưng một backend riêng có certificate khác hoặc cấu hình TLS không đồng nhất. Với `proxy_pass https://...`, lỗi có thể chỉ xảy ra khi Nginx chọn backend đó. Ghi `$upstream_addr`, xem error log có TLS upstream handshake/verify failure, và xác minh từng backend có SAN/CA tương thích `proxy_ssl_name`.

### 14.4. Khi cần phân biệt certificate và response HTTP

Một lỗi TLS handshake xảy ra trước khi HTTP request được phục vụ thường không tạo một HTTP status theo cách ứng dụng nhìn thấy. Ngược lại, HTTP 404/500 sau khi TLS đã thành công thường liên quan route/ứng dụng/authorization, không phải bản thân SAN của certificate.

Nếu Nginx đã nhận request và trả **502 Bad Gateway** vì TLS tới backend thất bại, đó là lỗi của **chặng thứ hai**, không phải browser–Nginx handshake.

## 15. Các điểm bảo mật không được bỏ qua

### 15.1. Private key là tài sản bí mật

- Không ghi private key vào log, Git, tài liệu public hay gửi qua công cụ chat không được phê duyệt.
- Phân quyền đọc tối thiểu theo tiến trình Nginx thực tế; tránh quyền world-readable.
- Dùng secret manager, KMS/HSM hoặc cơ chế quản lý khóa phù hợp với hệ thống.
- Có rotation/revocation plan khi nghi ngờ private key bị lộ.
- Không cho ứng dụng backend không cần TLS key được truy cập key của Nginx.
- Sao lưu, triển khai và giám sát key theo chính sách an toàn của tổ chức.

### 15.2. Certificate hết hạn khác certificate bị lộ key

**Hết hạn** làm client không còn chấp nhận certificate theo thời gian. **Lộ private key** là sự cố nghiêm trọng hơn: người có key có thể mạo danh server trong những điều kiện nhất định nếu kiểm soát thêm đường kết nối và certificate còn được tin cậy. Khi key lộ, phải đánh giá thu hồi certificate, thay key, cấp cert mới và xử lý những nơi đã sao chép key; không đơn giản gia hạn cùng private key rồi coi sự cố đã hết.

### 15.3. Không “sửa” bằng bỏ xác minh

Các lệnh/cấu hình sau chỉ có thể hữu ích trong chẩn đoán được kiểm soát, **không phải kết quả triển khai an toàn**:

~~~bash
# Lệnh minh họa phép thử KHÔNG an toàn: bỏ kiểm tra chứng thư.
curl -k https://shop.example.com/
~~~

Với Nginx proxy HTTPS, tắt `proxy_ssl_verify` cũng làm giảm khả năng xác minh danh tính backend. Hãy sửa trust chain/SNI/hostname/certificate thay vì bỏ xác minh để che lỗi.

### 15.4. Certificate không thay thế authentication/authorization

TLS server certificate xác minh danh tính server cho client; nó **không tự xác thực tài khoản người dùng** và không quyết định client có quyền gọi API nào. Nginx vẫn cần xác thực ứng dụng, mTLS client authentication khi thích hợp, CORS/cookie policy, access controls và rate limiting.

mTLS là bài toán bổ sung: client cũng trình bày certificate để server kiểm tra. Nó không được kích hoạt chỉ vì có `ssl_certificate` dùng cho TLS server.

## 16. Bài tập suy luận

**Tình huống A.** `shop.example.com` và `api.example.com` cùng trỏ tới một IP Nginx. Certificate leaf chỉ có SAN `DNS:shop.example.com`. Vì sao API vẫn bị cảnh báo dù DNS và route chính xác?

**Tình huống B.** Một certificate wildcard `*.example.com` được sử dụng cho `example.com` và `v1.api.example.com`. Những hostname nào không được bao phủ?

**Tình huống C.** CA cấp leaf đúng tên miền, private key khớp, nhưng server chỉ gửi leaf và không gửi intermediate. Một browser chạy được, một client dòng lệnh lỗi chain. Giải thích.

**Tình huống D.** Người vận hành đổi `server_name` thành `new.example.com` nhưng chưa cấp certificate mới. HTTPS có tự hợp lệ với tên mới không?

**Tình huống E.** `curl --resolve shop.example.com:443:198.51.100.10 https://shop.example.com` cho hostname/SNI nào? Tùy chọn này có sửa DNS công khai không?

**Tình huống F.** `openssl x509 -checkend 2592000` đạt trên file mới nhưng người dùng vẫn thấy certificate hết hạn. Cần kiểm tra những gì?

**Tình huống G.** Nginx proxy HTTPS tới `orders.internal.example` nhưng thiếu `proxy_ssl_server_name on;` và chưa cấu hình CA trust. Browser–Nginx TLS vẫn đúng. Sự cố có thể nằm ở đâu?

**Tình huống H.** Certificate có `DNS:192.0.2.10`, client truy cập bằng `https://192.0.2.10`. Có chắc hostname/IP verification thành công không?

**Tình huống I.** Mỗi backend có certificate tự ký khác nhau. Việc đặt `proxy_pass https://...` mà không bật verify có đủ chứng minh Nginx đang kết nối đúng backend không?

**Tình huống J.** Một hệ thống cần bảo trì API nhưng muốn quay lại bản certificate cũ ngay nếu phát hành mới lỗi. Vì sao kế hoạch rollback phải xét **cả certificate và private key**?

### Đáp án tham khảo

- **A:** SAN của certificate không bao phủ `api.example.com`. DNS/SNI/Host route đúng không tạo SAN mới.
- **B:** `*.example.com` thường không bao phủ apex `example.com` và cũng không bao phủ hostname nhiều nhãn `v1.api.example.com`.
- **C:** Client có thể cache/tải intermediate hoặc có trust khác nhau; server phải cung cấp chain đầy đủ phù hợp để mọi client mục tiêu xác minh.
- **D:** Không. `server_name` chọn cấu hình HTTP/TLS nhưng không thay đổi danh tính bên trong certificate.
- **E:** Hostname URL/SNI vẫn là `shop.example.com`; curl chỉ dùng IP được chỉ định để kết nối và không thay DNS public.
- **F:** Kiểm tra certificate đang được trình bày qua TLS trên đúng IP/SNI, reload, CDN/LB, nhiều instance và file path.
- **G:** Chặng **Nginx → backend HTTPS** có thể sai SNI, certificate validation hoặc CA trust; TLS ngoài client → Nginx độc lập.
- **H:** Không. Khi URL dùng IP, client cần SAN đúng loại `iPAddress` tương ứng; DNS SAN không thay thế chắc chắn.
- **I:** Không. TLS có thể mã hóa mà không xác minh được danh tính peer nếu verification bị bỏ qua.
- **J:** Vì leaf certificate có public key phải khớp private key; rollback lệch cặp làm TLS không hoạt động, và còn cần xem SAN/chain/hiệu lực của bản cũ.

## 17. Checklist vận hành trước khi đưa HTTPS vào sử dụng

1. **Tên miền:** liệt kê mọi hostname/SAN cần bao phủ, cả apex, `www`, API và hostname riêng.
2. **DNS và SNI:** hostname public trỏ đúng entry point, SNI đến đúng virtual host/certificate.
3. **Certificate:** leaf có SAN đúng loại, hiệu lực thời gian hợp lệ, EKU/usage phù hợp.
4. **Key:** private key tương ứng leaf, được bảo vệ với quyền tối thiểu và quy trình backup/rotation.
5. **Chain:** `fullchain.pem` leaf trước intermediate(s), không thiếu/sai issuer, root trust của client phù hợp.
6. **Nginx:** `ssl_certificate` và `ssl_certificate_key` đúng path, Nginx build hỗ trợ TLS/ciphers mong muốn.
7. **Upstream HTTPS nếu có:** bật SNI/verify, CA trust và `proxy_ssl_name` theo hostname backend.
8. **Kiểm thử:** `nginx -t` rồi reload; dùng `openssl s_client` và `curl --resolve`/**`--cacert`** để kiểm tra endpoint thật.
9. **Nhiều node:** xác minh tất cả LB/CDN/Nginx instances trình bày certificate đúng.
10. **Gia hạn:** theo dõi ngày hết hạn, challenge ACME, deploy hook, reload và cảnh báo khi thất bại.
11. **Bảo mật:** không lộ private key, không tắt verify để che lỗi, phân tách trusted CA và secrets.
12. **Khả dụng:** có rollback đồng bộ certificate/key/chain, giám sát TLS handshake errors và response 502 của upstream.

**Kết luận:** một HTTPS endpoint hợp lệ cần đồng thời **certificate có SAN đúng tên client truy cập + private key khớp + chain dẫn tới CA client tin cậy + certificate còn hiệu lực + Nginx chọn đúng certificate bằng SNI/virtual host**. Nếu Nginx proxy HTTPS tới backend, cần **một lần xác minh TLS thứ hai** cho upstream. Khi chẩn đoán, phân tách chính xác **hostname → certificate/chain → key → TLS handshake → HTTP route → TLS upstream** thay vì xử lý mọi cảnh báo HTTPS bằng cách đổi DNS hoặc bỏ kiểm tra chứng thư.
