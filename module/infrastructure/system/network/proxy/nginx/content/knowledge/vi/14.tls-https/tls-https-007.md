# Gia hạn chứng thư, bảo vệ khóa riêng và nạp lại cấu hình TLS/HTTPS trong Nginx

## 1. Từ cấu hình HTTPS chạy được đến vận hành HTTPS an toàn

Trong module **NETWORK_PROXY_NGINX**, Nginx được sử dụng làm web server và reverse proxy trước các backend, kết hợp virtual host, location, upstream, cân bằng tải, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán sự cố. Khi đưa một virtual host lên HTTPS, việc cấu hình **ssl_certificate** và **ssl_certificate_key** mới là bước đầu. Vận hành dài hạn còn cần **gia hạn chứng thư trước khi hết hạn**, **giữ an toàn khóa riêng**, **nạp chứng thư mới vào tiến trình Nginx** và **xác minh client thực sự nhìn thấy chứng thư mới**.

Một website có thể hoạt động hôm nay nhưng bị trình duyệt từ chối vào tháng sau vì chứng thư hết hạn. Nó cũng có thể không khởi động sau khi gia hạn nếu chứng thư mới không khớp khóa riêng, chuỗi CA thiếu intermediate hoặc người chạy Nginx không còn quyền đọc khóa.

Bài học tập trung vào ba nhiệm vụ có quan hệ chặt chẽ:

1. **Gia hạn chứng thư (certificate renewal):** xin chứng thư mới, có thời hạn hiệu lực và danh sách tên miền chính xác.
2. **Bảo vệ khóa riêng (private-key protection):** chỉ cho phép tiến trình có trách nhiệm sử dụng khóa; kiểm soát quá trình tạo, lưu, sao lưu và thay thế khóa.
3. **Nạp lại cấu hình (configuration reload):** kiểm tra bộ chứng thư/khóa trước khi áp dụng, yêu cầu Nginx tạo worker mới và xác minh TLS handshake ngoài thực tế.

### Tình huống dẫn nhập

Giả sử Nginx phục vụ:

~~~text
https://shop.example.test
    |
    v
Nginx :443 (TLS termination)
    |
    +---- HTTP tới app-1:3000
    +---- HTTP tới app-2:3000
~~~

Các tên **example.test** chỉ minh họa, không phải tên công cộng mà CA cấp chứng thư thật. Khi triển khai với CA công cộng, hãy dùng tên miền do bạn sở hữu và được CA chấp nhận.

Nếu chứng thư ở Nginx hết hạn, kết nối HTTPS từ client có thể không vượt qua bước xác thực TLS, dù hai backend vẫn khỏe và Nginx đã được cấu hình cân bằng tải đúng.

~~~mermaid
flowchart LR
    C["Trình duyệt / client"]
    N["Nginx :443<br/>chứng thư + khóa riêng"]
    A["Backend A"]
    B["Backend B"]
    C -->|"TLS handshake + HTTPS"| N
    N -->|"HTTP hoặc HTTPS upstream"| A
    N -->|"HTTP hoặc HTTPS upstream"| B
~~~

**Phân biệt:** chứng thư mà Nginx trình bày cho **client** khác với chứng thư của **backend HTTPS** nếu Nginx kết nối đến upstream qua TLS. Gia hạn chứng thư phía client không tự cập nhật chứng thư ở backend và ngược lại.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **chứng thư leaf**, **intermediate chain**, **root CA** và **khóa riêng**.
- Thiết kế quy trình gia hạn tự động bằng ACME/Certbot hoặc hệ thống quản lý chứng thư tương đương.
- Cấu hình đường dẫn **fullchain.pem** và **privkey.pem** đúng vai trò, tránh lộ khóa.
- Hiểu quyền tệp, symlink, môi trường container, secret mount và nhu cầu xoay vòng khóa.
- Dùng **nginx -t** trước khi **nginx -s reload** hoặc reload qua service manager.
- Hiểu graceful reload, điều kiện fallback khi cấu hình mới lỗi và giới hạn của các kết nối đã mở.
- Kiểm tra **notBefore/notAfter**, SAN, fingerprint, chain và chứng thư **thực sự được phục vụ qua SNI**.
- Chẩn đoán các lỗi expired, mismatched key, missing chain, permission denied và gia hạn thành công nhưng Nginx vẫn dùng chứng thư cũ.

## 2. Các thành phần của một bộ chứng thư TLS

Một bộ TLS server certificate thông thường gồm:

| Thành phần | Ví dụ | Mục đích |
| --- | --- | --- |
| **Leaf/server certificate** | cert.pem | Chứng thư gắn public key với các tên miền và thời hạn hiệu lực. |
| **Intermediate certificate(s)** | chain.pem | Nối leaf với CA mà client tin cậy. |
| **Full chain** | fullchain.pem | Thường gồm leaf trước, theo sau là intermediate(s); sử dụng với ssl_certificate. |
| **Private key** | privkey.pem | Khóa bí mật tương ứng public key trong leaf; dùng chứng minh quyền sở hữu khóa trong TLS. |
| **Root CA** | CA trong trust store của hệ điều hành/trình duyệt | Điểm tin cậy ban đầu; thông thường không cần đưa root vào chain mà server gửi. |

Mô hình khái niệm:

~~~text
Root CA (client đã tin)
   |
   v
Intermediate CA
   |
   v
Leaf certificate: DNS:shop.example.com
   |
   +---- public key (nằm trong chứng thư)
   |
Private key tương ứng (chỉ ở máy/thiết bị giữ khóa)
~~~

**Chứng thư không phải bí mật:** leaf và intermediate được gửi cho client trong TLS handshake. **Khóa riêng là bí mật:** không được gửi cho client, không đặt trong Git repository, log, email hoặc HTTP response.

### 2.1. Kiểm tra tên miền và thời hạn

Thông tin thường cần kiểm tra trong chứng thư:

- **Subject Alternative Name (SAN):** các tên DNS/IP được chứng thư bảo vệ; với trình duyệt hiện đại, không nên chỉ dựa vào Common Name.
- **notBefore / notAfter:** thời điểm bắt đầu và kết thúc hiệu lực.
- **Issuer:** CA phát hành hoặc CA trung gian.
- **Key algorithm/public key:** RSA/ECDSA hoặc thuật toán được hệ thống chấp nhận.
- **Extended Key Usage / Key Usage:** phù hợp mục đích TLS server.
- **Certificate chain:** có thể xây dựng đến một CA được client tin cậy.

Ví dụ dùng OpenSSL:

~~~bash
# Chỉ đọc dữ liệu công khai của chứng thư.
openssl x509 -in fullchain.pem \
  -noout -subject -issuer -serial -dates \
  -ext subjectAltName
~~~

Lệnh trên đọc **chứng thư đầu tiên** trong file PEM (thường là leaf); nó không kiểm tra đầy đủ mọi intermediate hoặc chứng minh endpoint mạng đang dùng chính file này.

### 2.2. Chứng thư mới không nhất thiết cần cùng khóa cũ

Một lần gia hạn có thể dùng lại khóa hiện tại hoặc sinh **cặp khóa mới** tùy chính sách CA/ACME client và lựa chọn quản trị. Cả hai đều có thể tạo chứng thư hợp lệ nếu key pair tương ứng.

Không được giả định rằng **gia hạn chứng thư = chỉ đổi file cert, giữ nguyên private key**. Khi CA client xoay khóa, cấu hình Nginx phải tham chiếu **đúng cặp leaf/key mới**. Đây là lý do cần kiểm tra tính khớp trước khi reload.

### 2.3. Chứng thư hết hạn và khóa bị lộ là hai sự cố khác nhau

- **Hết hạn:** cần một chứng thư đang có hiệu lực và nạp nó vào hệ thống.
- **Khóa riêng bị lộ/nghi ngờ lộ:** cần **xoay khóa**, cấp lại chứng thư và xem xét **thu hồi chứng thư cũ** theo quy trình CA, đồng thời điều tra, cập nhật nơi dùng khóa và kiểm soát truy cập.

**Không xử lý khóa bị lộ bằng cách chỉ gia hạn chứng thư nhưng giữ lại cùng khóa bí mật.** Đồng thời, rollback về bộ cert/key đã bị xâm phạm là không an toàn.

## 3. Cấu hình Nginx tham chiếu chứng thư và khóa đúng cách

Một HTTPS virtual host cơ bản:

~~~nginx
http {
    upstream shop_api {
        server 127.0.0.1:3000;
    }

    server {
        listen 443 ssl;
        server_name shop.example.com;

        ssl_certificate     /etc/letsencrypt/live/shop.example.com/fullchain.pem;
        ssl_certificate_key /etc/letsencrypt/live/shop.example.com/privkey.pem;

        ssl_protocols TLSv1.2 TLSv1.3;

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://shop_api;
        }
    }
}
~~~

Giả định **shop.example.com** là tên miền được quản trị thật, các tệp đã tồn tại và có quyền đọc thích hợp. Ví dụ chỉ minh họa cấu hình TLS/reverse proxy; chưa bao gồm đầy đủ các thiết lập production như logging, authentication, ACL hoặc bảo vệ backend.

- **listen 443 ssl:** Nginx nhận kết nối TLS trên cổng 443.
- **server_name:** chọn virtual host theo cơ chế Nginx, kết hợp TLS SNI khi client gửi.
- **ssl_certificate:** tệp PEM chứa **leaf trước rồi intermediate chain**.
- **ssl_certificate_key:** tệp khóa riêng PEM tương ứng leaf.
- **ssl_protocols:** giới hạn các phiên bản TLS được chấp nhận, tùy client và yêu cầu bảo mật. Trong ví dụ cho phép TLS 1.2/1.3.

**Không nhúng khóa riêng trực tiếp vào Markdown, nginx.conf, biến môi trường được in ra log hoặc đoạn cấu hình dùng chung**. Chỉ tham chiếu tới kho lưu khóa được kiểm soát.

### 3.1. File fullchain phải đúng thứ tự

Với bộ chứng thư tự quản lý:

~~~text
-----BEGIN CERTIFICATE-----
(leaf certificate của shop.example.com)
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
(intermediate CA 1)
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
(intermediate CA 2, nếu có)
-----END CERTIFICATE-----
~~~

Leaf phải đứng đầu. Nếu đưa intermediate lên đầu, Nginx có thể báo **key values mismatch**, vì Nginx cố ghép khóa riêng với chứng thư không thuộc về nó.

Trong mô hình Certbot/Let's Encrypt thường gặp, dùng luôn **fullchain.pem**. Tránh tự nối các CA một cách tùy ý, lặp chain hoặc thêm root không cần thiết.

### 3.2. SNI và nhiều virtual host

Nginx có thể phục vụ nhiều tên miền trên một listener **:443** bằng TLS **Server Name Indication (SNI)**. Nếu tên client yêu cầu không khớp cấu hình hoặc client không gửi SNI, Nginx có thể dùng chứng thư của default server ở bước handshake.

Do đó, **nginx -t PASS không đảm bảo mọi hostname đang nhận đúng chứng thư**. Cần kiểm tra riêng từng hostname và từng điểm triển khai, nhất là sau khi thêm SAN hoặc chuyển từ một bộ chứng thư dùng chung sang nhiều chứng thư độc lập.

### 3.3. Kết nối TLS với backend là lớp riêng

~~~nginx
location /secure-api/ {
    proxy_pass https://internal-api.example.com:8443;
    proxy_ssl_server_name on;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
}
~~~

Cấu hình HTTPS giữa client và Nginx **không tự mã hóa** chặng Nginx → backend. Nếu backend dùng HTTPS, chính sách xác minh chứng thư phía upstream sử dụng những chỉ thị **proxy_ssl_...** riêng. Khi backend đổi chứng thư hoặc CA, phải kiểm tra tên TLS/SNI và trust store của chặng này.

## 4. Vòng đời chứng thư: phát hành, gia hạn, triển khai, quan sát

Một chu trình vận hành lành mạnh gồm:

~~~mermaid
flowchart TD
    A["Đăng ký tên miền / quyền sở hữu"] --> B["Chứng minh quyền kiểm soát domain"]
    B --> C["CA phát hành cert mới"]
    C --> D["Lưu cert + key an toàn"]
    D --> E["Kiểm tra chain, SAN, key"]
    E --> F{"nginx -t đạt?"}
    F -->|Không| G["Giữ cấu hình đang phục vụ<br/>sửa và thử lại"]
    G --> E
    F -->|Có| H["Reload Nginx có kiểm soát"]
    H --> I["Kiểm tra TLS trên endpoint thật"]
    I --> J["Theo dõi hạn và cảnh báo"]
    J --> B
~~~

Một lần **gia hạn** thường chỉ là một vòng mới trong chu trình này, không phải thao tác chỉnh tay ngày hết hạn trong file PEM. Thời hạn chứng thư do CA cấp, được client kiểm tra bằng chuỗi chữ ký và mốc thời gian.

### 4.1. Cần theo dõi điều gì?

- Chứng thư nào đang sử dụng cho **mỗi hostname/SNI**?
- Bộ cert/key nào được quản lý bởi công cụ nào?
- Chứng thư còn bao nhiêu ngày hiệu lực theo chính sách của CA?
- Scheduler gia hạn có chạy và có thất bại gần đây không?
- Challenge ACME có được mạng/DNS cho phép không?
- Chứng thư mới đã được tạo trên đĩa hay chỉ được phát hành ở CA?
- Nginx đã reload bằng đúng cấu hình đang chạy chưa?
- Endpoint bên ngoài thực sự trả serial/fingerprint/thời hạn mới chưa?
- Khi có nhiều proxy/pod, tất cả instance đã cập nhật chưa?

Không nên hard-code giả định **mọi chứng thư công cộng đều có thời hạn 90 ngày**. Chính sách thời hạn có thể thay đổi theo CA và thời điểm; hệ thống theo dõi phải dựa vào **notAfter thực tế** và quy tắc gia hạn của ACME client.

### 4.2. Chia rõ chủ sở hữu trách nhiệm

| Hoạt động | Thành phần thường phụ trách |
| --- | --- |
| Xin chứng thư | ACME client, Certbot, cert-manager, hệ thống CA nội bộ |
| Xác minh quyền sở hữu domain | ACME HTTP-01/DNS-01/TLS-ALPN-01 hoặc phương thức CA cung cấp |
| Giữ khóa bí mật | Filesystem được phân quyền, secret manager, KMS/HSM hoặc cơ chế phù hợp |
| Phát hiện chứng thư mới | ACME client, deploy hook, event watcher hoặc pipeline |
| Kiểm tra cấu hình | **nginx -t** và các kiểm tra liên quan |
| Áp dụng cert/key mới | **reload** hoặc cơ chế triển khai của nền tảng |
| Xác nhận ngoài mạng | **openssl s_client**, curl, synthetic monitoring |
| Cảnh báo lỗi/hết hạn | Monitoring/alerting độc lập với lần gia hạn |

**Không nên gom mọi công việc vào một script không có kiểm tra lỗi**, nhất là khi script có quyền đọc private key và điều khiển dịch vụ đang phục vụ production.

## 5. Gia hạn tự động qua ACME: hiểu phương thức xác minh tên miền

ACME là giao thức cho phép client chứng minh quyền kiểm soát tên miền với một CA hỗ trợ, sau đó nhận chứng thư. Certbot là một ACME client phổ biến; những hệ thống khác có thể dùng lego, acme.sh, cert-manager hoặc dịch vụ quản lý chứng thư của nhà cung cấp.

### 5.1. HTTP-01

Với HTTP-01, CA kiểm tra tài nguyên thử thách tại URL:

~~~text
http://shop.example.com/.well-known/acme-challenge/<token>
~~~

Tên miền thật phải trỏ đến điểm phục vụ phù hợp, và CA cần truy cập được **cổng HTTP 80** theo quy tắc challenge. Port 80 không được thay tùy ý chỉ vì Nginx đang nghe HTTPS ở 443.

Một cấu hình webroot minh họa:

~~~nginx
server {
    listen 80;
    server_name shop.example.com;

    location ^~ /.well-known/acme-challenge/ {
        root /var/www/acme;
        default_type text/plain;
        try_files $uri =404;
    }

    location / {
        return 301 https://$host$request_uri;
    }
}
~~~

Nếu ACME client ghi token tại:

~~~text
/var/www/acme/.well-known/acme-challenge/<token>
~~~

thì với **root /var/www/acme**, Nginx có thể phục vụ token qua đường dẫn HTTP tương ứng. Quyền đọc và mount của thư mục này phải phù hợp với Nginx; ACME client cần quyền ghi.

**Không nhất thiết phải tắt HTTPS redirect** nếu đường dẫn challenge được cấu hình đúng. Hãy kiểm tra chính sách redirect và đường đi thực tế, bởi proxy/CDN bên ngoài có thể thay đổi việc CA nhìn thấy token.

### 5.2. DNS-01

Với DNS-01, client tạo bản ghi TXT tại:

~~~text
_acme-challenge.shop.example.com
~~~

CA kiểm tra TXT để xác minh quyền quản lý tên miền. Phương thức này thường phù hợp khi cần chứng thư **wildcard** hoặc khi máy chủ không phục vụ được HTTP-01 qua cổng 80.

Lưu ý:

- Wildcard như ***.example.com** thường yêu cầu DNS-01.
- Cần quyền ghi DNS API hoặc cơ chế cập nhật TXT đáng tin.
- DNS có thời gian propagation và có thể có nhiều authoritative nameserver.
- Token/API credential để quản trị DNS là bí mật **có thể gây hậu quả lớn nếu bị lộ**.
- Nên hạn chế token đến zone và quyền tối thiểu; không lưu token trong repository/log.

**Chứng thư wildcard không bao phủ tên miền gốc một cách tự động trong mọi cấu hình SAN.** Nếu cần cả **example.com** và ***.example.com**, phải yêu cầu đúng cả hai tên theo cơ chế CA hỗ trợ.

### 5.3. HTTP-01 và DNS-01 không thay thế kiểm tra TLS

ACME challenge chỉ chứng minh một dạng quyền kiểm soát domain tại thời điểm phát hành. Sau khi CA cấp chứng thư, Nginx vẫn phải trình bày đúng certificate chain, dùng đúng private key và trả lời handshake với tên SAN khớp hostname client truy cập.

### 5.4. Có cần dừng Nginx để gia hạn không?

Không nhất thiết. Khi dùng **webroot**, ACME client có thể tạo file challenge để Nginx đang chạy phục vụ, nên thường không cần dừng Nginx. Một số plugin **standalone** muốn tự lắng nghe cổng 80/443 và có thể cần điều phối với service khác.

**Dừng Nginx để gia hạn không phải lựa chọn mặc định tốt cho hệ thống cần tính sẵn sàng cao.** Hãy chọn phương thức challenge phù hợp kiến trúc và thử trước.

## 6. Certbot: danh mục chứng thư, kiểm tra renew và deploy hook

Bài này dùng Certbot như một ví dụ công cụ; không bắt buộc mọi môi trường đều cài Certbot hoặc quản lý tệp theo cùng một cấu trúc.

### 6.1. Kiểm tra chứng thư do Certbot quản lý

~~~bash
# Liệt kê các certificate lineages và thời hạn theo Certbot.
sudo certbot certificates

# Xem thông tin của chứng thư đang nằm ở đường dẫn Nginx tham chiếu.
sudo openssl x509 \
  -in /etc/letsencrypt/live/shop.example.com/fullchain.pem \
  -noout -subject -issuer -serial -dates \
  -ext subjectAltName
~~~

**/etc/letsencrypt/live/shop.example.com/** chỉ là đường dẫn phổ biến; tên lineage có thể khác tên miền chính, ví dụ hậu tố số. Kiểm tra đầu ra **certbot certificates** để lấy đúng đường dẫn thay vì đoán.

Một certificate lineage là tập thông tin Certbot dùng để quản lý một chứng thư qua các lần gia hạn, có thể gồm cert, chain, fullchain, private key và cấu hình renewal.

### 6.2. Thử gia hạn không dùng chứng thư production mới

~~~bash
sudo certbot renew --dry-run
~~~

Thông thường **--dry-run** dùng staging/test CA để mô phỏng gia hạn và kiểm tra challenge; nó **không lưu chứng thư staging làm chứng thư production**. Vì vậy đây là bước hữu ích khi cấu hình DNS/webroot/network vừa thay đổi.

Quan trọng:

- Dry run **không phải bằng chứng scheduler tự động đang được bật**.
- Dry run thành công không bảo đảm CA production chắc chắn sẽ cấp trong mọi hoàn cảnh về sau.
- Certbot có thể tạm sửa/reload cấu hình khi dùng plugin tương ứng để thực hiện thử thách.
- Theo tài liệu Certbot, **deploy-hook không chạy trong dry-run theo mặc định**; chỉ chạy khi chủ động bật cơ chế chạy deploy hook trong chế độ thử và dùng chứng thư thích hợp.
- Staging certificate thường không được trình duyệt công cộng tin cậy; không chuyển nó thành chứng thư production.

### 6.3. Gia hạn chỉ khi đến thời điểm

~~~bash
sudo certbot renew
~~~

Thông thường, lệnh **renew** chỉ gia hạn những lineage đến gần thời hạn cần gia hạn theo chính sách của Certbot. Vì vậy có thể đặt trong scheduler định kỳ mà không cần phát hành chứng thư mới ở mọi lượt chạy.

**Không lạm dụng ép gia hạn** với các tùy chọn như force-renewal để kiểm tra thủ công: CA có rate limit và việc cấp trùng liên tục tạo rủi ro vận hành. Trước khi thay đổi thông số renewal production, dùng quy trình reconfigure/dry-run được tài liệu Certbot của phiên bản hiện tại khuyến nghị.

### 6.4. Khi nào dùng deploy hook?

**Deploy hook** là cơ chế chạy lệnh/script **sau khi chứng thư được gia hạn thành công**. Đây là nơi thích hợp để kiểm tra và reload Nginx.

Ví dụ minh họa:

~~~bash
sudo certbot renew \
  --deploy-hook '/usr/sbin/nginx -t && /usr/sbin/nginx -s reload'
~~~

Đường dẫn **/usr/sbin/nginx** phải được xác nhận trên hệ thống thật. Lệnh trên yêu cầu nếu **nginx -t** thất bại thì **nginx -s reload** không được chạy. Với các máy dùng **systemd**, có thể chọn **systemctl reload nginx** sau khi kiểm tra đúng service/binary.

**Cảnh báo:** không tự thêm hook này nếu Certbot plugin hoặc hệ thống điều phối **đã có cơ chế reload Nginx**; tránh nhiều nơi cùng sửa/nạp cấu hình. Xác định chủ sở hữu reload cho từng máy/pod.

### 6.5. Script deploy hook rõ ràng

Một script minh họa, được lưu ngoài repository ở nơi quản trị phù hợp:

~~~bash
#!/bin/sh
set -eu

# Dùng binary/config tương ứng Nginx production.
NGINX_BIN=/usr/sbin/nginx

"$NGINX_BIN" -t
"$NGINX_BIN" -s reload
~~~

Cần cấp quyền thực thi và bảo vệ script khỏi sửa đổi trái phép. Nếu Certbot đang chạy như root, hook có thể chạy với quyền cao; script chỉ nên làm đúng việc được giao, không đọc lộ private key hay tin input không kiểm soát.

Nếu cần thông báo reload thất bại, bổ sung logging/alerting an toàn ở hệ thống scheduler. **Đừng coi exit code của lệnh gia hạn là bằng chứng tất cả hook đều thành công:** kiểm tra log/hook riêng, vì Certbot có quy tắc báo lỗi hook không nhất thiết làm toàn bộ lệnh renew thất bại.

### 6.6. Scheduler: systemd timer, cron hoặc giải pháp nền tảng

~~~bash
# Nếu cài bằng gói sử dụng systemd timer:
systemctl list-timers --all | grep -i certbot

# Kiểm tra cấu hình và trạng thái timer nếu nó tồn tại:
systemctl status certbot.timer
~~~

Không có **certbot.timer** không chứng minh gia hạn tự động bị tắt: máy có thể dùng snap, cron, một timer khác, container job, Kubernetes CronJob hoặc dịch vụ quản lý certificate riêng.

Ngược lại, timer có trạng thái hoạt động **không bảo đảm certificate thực sự được gia hạn và Nginx nạp cert mới**. Cần monitoring thời hạn certificate bên ngoài và alert khi renew/deploy thất bại.

## 7. Bảo vệ private key: quyền tệp, người dùng và vùng tin cậy

TLS private key là một **security-critical secret**. Kẻ nắm khóa tương ứng có thể giả mạo server trong những điều kiện nhất định, bất kể Nginx đang chạy tốt hay không.

### 7.1. Nguyên tắc quyền tối thiểu

- Chỉ tài khoản hoặc tiến trình được giao nhiệm vụ mới được phép đọc private key.
- Thông thường **Nginx master process** phải có khả năng mở/đọc key khi nạp cấu hình; worker được hạ quyền không nhất thiết cần quyền đọc trực tiếp file key trong mô hình phổ biến.
- Không cấp quyền đọc khóa cho nhóm **everyone** hoặc đặt key trong web root.
- Không đặt key trong image public, Git, file backup không mã hóa hay thư mục chia sẻ không kiểm soát.
- Kiểm tra cả quyền trên **thư mục cha**, symlink target, container volume và policy MAC (SELinux/AppArmor).
- Áp dụng rotation và thu hồi quyền ngay khi nhân sự/workload không còn cần khóa.

Ví dụ quan sát trên Linux:

~~~bash
# Chỉ liệt kê metadata, không in nội dung khóa.
sudo ls -l /etc/letsencrypt/live/shop.example.com/

# Kiểm tra các thư mục và symlink target trên đường dẫn.
sudo namei -l /etc/letsencrypt/live/shop.example.com/privkey.pem

# Quan sát quyền và ownership, không đọc secret.
sudo stat /etc/letsencrypt/live/shop.example.com/privkey.pem
~~~

**Không sao chép lệnh chmod/chown một cách máy móc lên /etc/letsencrypt/live.** Những file trong live thường là **symlink** tới thư mục archive được Certbot quản lý. Thay đổi quyền không hiểu cấu trúc có thể làm mất khả năng renew hoặc làm hỏng quyền đọc của Nginx.

### 7.2. Quyền điển hình cho key tự quản lý

Nếu quản lý một key PEM riêng ở một đường dẫn tự tạo, trên Linux có thể xét:

~~~bash
# Ví dụ chỉ áp dụng cho key do bạn sở hữu trong thư mục test.
sudo chown root:root /etc/nginx/private/shop.key
sudo chmod 600 /etc/nginx/private/shop.key

# Kiểm tra file và các thư mục cha.
sudo ls -l /etc/nginx/private/shop.key
sudo namei -l /etc/nginx/private/shop.key
~~~

**600** nghĩa chủ sở hữu đọc/ghi, nhóm và người khác không có quyền. Nhưng cách này chỉ hoạt động nếu master Nginx chạy với quyền đủ để đọc file. Với Nginx chạy hoàn toàn **non-root** trong container, cần cơ chế mount/ownership/group/ACL phù hợp, thay vì ép root:root rồi khiến tiến trình không thể khởi động.

Không khắc phục **permission denied** bằng **chmod 777** hoặc di chuyển key vào thư mục public. Nếu cần cấp quyền cho process, dùng cơ chế quản lý secret, ACL hoặc group được thiết kế để chỉ cấp quyền tối thiểu.

### 7.3. Nơi lưu khóa và lifecycle

| Môi trường | Biện pháp nên cân nhắc |
| --- | --- |
| VM / bare metal | Directory riêng, ownership chặt, backup mã hóa, audit quyền file, hạn chế SSH. |
| Container image | Không bake private key vào image; mount secret hoặc cấp key khi runtime qua cơ chế an toàn. |
| Kubernetes | Secret volume/CSI/secret manager, RBAC, encryption at rest của cluster và namespace isolation; hạn chế exec/debug có quyền đọc key. |
| HSM/KMS | Chính sách truy cập và cách Nginx/OpenSSL tích hợp phải được kiểm chứng; không mặc định mọi build hỗ trợ trực tiếp. |
| CI/CD | Không xuất key ra log/artifact công khai, không in environment variable nhạy cảm; dùng secret store và giới hạn người có thể deploy. |

**Kubernetes Secret không tự đồng nghĩa dữ liệu đã được mã hóa an toàn ở mọi tầng.** Cách biểu diễn base64 trong manifest không phải mã hóa bảo mật; phải kiểm soát RBAC, encryption at rest, backup, log và quyền tạo pod có thể mount secret.

### 7.4. Key có passphrase và cơ chế nạp tự động

Khóa PEM có thể được bảo vệ thêm bằng passphrase. Nginx hỗ trợ những cách cung cấp passphrase cho private key, chẳng hạn chỉ thị **ssl_password_file**. Tuy nhiên, file chứa passphrase cũng trở thành **một secret cần bảo vệ**.

Với hệ thống khởi động/reload tự động, không nên thiết kế quy trình yêu cầu nhập tay passphrase khi không có người trực. Hãy chọn phương án bảo vệ đáp ứng mô hình vận hành và mức đe dọa, thay vì đơn giản loại bỏ passphrase mà bỏ qua bảo vệ file/host.

### 7.5. Khi nào cần xoay khóa?

Các tình huống đáng xem xét:

- Key bị lộ hoặc quyền truy cập không thể giải thích.
- Có nghi ngờ bản backup chứa key đã bị xâm phạm.
- Chính sách bảo mật yêu cầu rotation định kỳ hoặc khi thay nhà cung cấp.
- Chuyển sang thuật toán hoặc kích thước khóa mới.
- Thay đổi môi trường lưu trữ/định danh sở hữu khóa.

Cần ghi nhận **key nào đi với certificate nào**, tránh upload cert mới nhưng giữ file key của lineage cũ.

## 8. Kiểm tra chứng thư và khóa khớp nhau trước khi reload

Hai file PEM có thể đều đúng định dạng nhưng **không tương ứng**. Khi Nginx nạp chứng thư leaf không khớp private key, bước kiểm tra hoặc khởi động thường thất bại.

### 8.1. So sánh public key của hai nguồn

Một cách không in private key là lấy **public key** từ leaf và từ private key, đưa về DER rồi tính SHA-256 digest:

~~~bash
# Digest public key lấy từ chứng thư:
openssl x509 -in /etc/nginx/tls/shop-fullchain.pem \
  -pubkey -noout |
  openssl pkey -pubin -outform DER |
  openssl dgst -sha256

# Digest public key tính từ private key:
sudo openssl pkey -in /etc/nginx/private/shop.key \
  -pubout -outform DER |
  openssl dgst -sha256
~~~

Nếu thuật toán/key pair hợp lệ, hai digest public key cần giống nhau. Chỉ in **digest của public key**, không in nội dung private key.

Kỹ thuật này hoạt động cho nhiều loại khóa hiện đại qua **openssl pkey** và thuận tiện hơn cách chỉ đối chiếu RSA modulus. Tuy nhiên, luôn bổ sung **nginx -t**, bởi key match chưa chứng minh chain/SAN/tệp quyền đúng hết.

### 8.2. Kiểm tra ngày, SAN và khả năng parse

~~~bash
openssl x509 -in /etc/nginx/tls/shop-fullchain.pem \
  -noout -dates -subject -issuer -serial -ext subjectAltName

sudo openssl pkey -in /etc/nginx/private/shop.key -check -noout
~~~

**openssl pkey -check** kiểm tra tính nhất quán của private key theo OpenSSL, không chứng minh khóa chưa bị sao chép. Chỉ chạy ở host tin cậy, bảo đảm output và lịch sử command không lộ key.

### 8.3. Kiểm tra hạn còn lại theo ngưỡng

~~~bash
# Exit code 0 nếu leaf vẫn còn hiệu lực sau 7 ngày (604800 giây).
openssl x509 \
  -in /etc/nginx/tls/shop-fullchain.pem \
  -checkend 604800 -noout
~~~

Giá trị **7 ngày** chỉ minh họa. Hệ thống cảnh báo production thường cần nhiều ngưỡng sớm hơn, phù hợp thời hạn chứng thư, chu kỳ gia hạn, change window và thời gian xử lý sự cố.

### 8.4. Kiểm tra chain

Chỉ xác nhận file có nhiều khối **BEGIN CERTIFICATE** chưa đủ bảo đảm chain đúng. Cần:

- Leaf đứng đầu, intermediate theo thứ tự thích hợp.
- Leaf chứa SAN đúng hostname.
- Chứng thư CA trung gian chưa hết hạn/bị thay bằng chain không được client tin cậy.
- Endpoint thực sự trình bày chain thích hợp cho client.
- Client có root CA tin cậy; với private CA, phải cấp trust store cho client qua kênh an toàn.

**Không dùng --insecure/-k làm bằng chứng TLS đã cấu hình đúng.** Tùy chọn đó bỏ qua xác minh quan trọng và có thể che lỗi certificate chain hoặc hostname.

## 9. Nạp lại Nginx: nginx -t trước, reload sau

Sau khi chứng thư và key trên đĩa thay đổi, tiến trình Nginx **không phải lúc nào cũng tự phát hiện và áp dụng file mới**. Với cấu hình tệp chứng thư tĩnh thông thường, cần **reload** để tiến trình mới nạp cert/key.

Quy trình chuẩn:

~~~bash
# 1. Kiểm tra syntax, certificate/key path và khả năng mở file.
sudo nginx -t

# 2. Chỉ reload nếu bước kiểm tra thành công.
sudo nginx -s reload
~~~

Hoặc qua service manager của hệ thống:

~~~bash
sudo nginx -t && sudo systemctl reload nginx
~~~

**Chỉ chọn một đường điều khiển phù hợp** với service đang chạy. Nếu Nginx được khởi động bằng custom **-c** hoặc **-p**, lệnh kiểm tra phải sử dụng đúng config/prefix của master đang phục vụ. Một hệ thống có nhiều binary Nginx có thể khiến **nginx -t** thành công trên cấu hình A trong khi production thực dùng cấu hình B.

### 9.1. nginx -t thực sự kiểm tra gì?

**nginx -t** kiểm tra cú pháp và cố mở các tệp được tham chiếu bởi cấu hình. Nó có thể phát hiện:

- Tệp **ssl_certificate** hoặc **ssl_certificate_key** không tồn tại.
- Quyền đọc key không phù hợp với tiến trình đang kiểm tra.
- PEM bị hỏng, key/certificate không khớp.
- Chỉ thị sai ngữ cảnh hoặc cấu hình TLS không được phiên bản Nginx hỗ trợ.

Nhưng **nginx -t không chứng minh client ngoài Internet nhận được chứng thư mới**. Nó cũng không kiểm tra mọi DNS/CDN/load balancer, tên SNI hay trust store của từng loại client.

### 9.2. Reload khác restart

~~~mermaid
sequenceDiagram
    participant O as Operator / deploy hook
    participant M as Nginx master
    participant W1 as Worker thế hệ cũ
    participant W2 as Worker thế hệ mới
    participant C as Client
    O->>M: nginx -s reload (HUP)
    M->>M: Đọc và thử áp dụng cấu hình mới
    alt Cấu hình hợp lệ
        M->>W2: Khởi tạo worker mới + TLS config mới
        M->>W1: Yêu cầu graceful shutdown
        C->>W2: Kết nối mới, TLS handshake mới
        W1-->>C: Hoàn tất kết nối cũ nếu có thể
    else Cấu hình mới không áp dụng được
        M-->>O: Ghi lỗi trong log
        Note over M,W1: Giữ cấu hình/worker cũ
    end
~~~

Theo cơ chế reload Nginx thông thường, master cố đọc và áp dụng cấu hình mới. Nếu không áp dụng được, master giữ cấu hình cũ thay vì thay thế toàn bộ worker đang phục vụ bằng một cấu hình lỗi. Nếu thành công, worker mới dùng cấu hình mới và worker cũ dừng nhận kết nối mới rồi hoàn tất kết nối đang có theo cơ chế graceful.

**Đừng xem reload là hoàn toàn không rủi ro:** ứng dụng vẫn có thể lỗi ở bước runtime, load balancer có thể trỏ sang instance khác, và kết nối dài có thể tồn tại trên thế hệ worker cũ.

### 9.3. Reload không giống tín hiệu log rotation

Các tín hiệu chính có ý nghĩa khác nhau:

| Thao tác | Vai trò |
| --- | --- |
| **nginx -t** | Kiểm tra cấu hình mà không yêu cầu master reload. |
| **nginx -s reload** | Yêu cầu master đọc/nạp lại cấu hình, khởi tạo worker mới và đưa worker cũ về graceful shutdown. |
| **nginx -s quit** | Yêu cầu tắt Nginx theo cách graceful; không phải reload. |
| **nginx -s stop** | Tắt nhanh; không dùng để “áp dụng chứng thư mới”. |
| **nginx -s reopen** | Mở lại log files; không phải thao tác thay certificate. |

Trong môi trường cần tính sẵn sàng cao, không dừng toàn bộ Nginx chỉ để nạp chứng thư mới khi **reload** đáp ứng yêu cầu.

### 9.4. Kết nối cũ và TLS session

Sau reload, **kết nối TLS đã thiết lập** có thể vẫn được phục vụ bởi worker cũ trong lúc nó kết thúc công việc. Một WebSocket/SSE stream hoặc request dài có thể không biến mất tức thì và cũng không “làm lại handshake với chứng thư mới” giữa phiên.

Để xác minh chứng thư mới, hãy tạo **kết nối TLS mới** bằng công cụ kiểm tra, thay vì chỉ nhìn một kết nối lâu sống. TLS session resumption và các proxy trung gian cũng có thể làm kết quả kiểm tra khó diễn giải nếu không buộc thực hiện handshake mới phù hợp.

## 10. Xác minh chứng thư đang được phục vụ, không chỉ file trên đĩa

Có ba lớp kiểm tra độc lập:

1. **Trên đĩa:** file chứng thư mới có serial, SAN và notAfter mong muốn.
2. **Trong cấu hình đã nạp:** Nginx đang trỏ đúng đường dẫn và reload đã thành công.
3. **Trên endpoint mạng:** handshake mới tại hostname/IP/port thực sự trả đúng chứng thư.

### 10.1. Kiểm tra trực tiếp bằng OpenSSL với SNI

~~~bash
# Quan sát leaf certificate đang được endpoint phục vụ.
# Thay tên miền bằng hostname thật đang sở hữu.
printf '' |
  openssl s_client \
    -connect shop.example.com:443 \
    -servername shop.example.com 2>/dev/null |
  openssl x509 -noout -subject -issuer -serial -dates \
    -ext subjectAltName
~~~

**-servername** là tham số SNI. Nếu bỏ nó trên một listener phục vụ nhiều virtual host, bạn có thể nhìn thấy chứng thư của **default server**, rồi kết luận sai rằng cấu hình hostname mong muốn không hoạt động.

Dùng:

~~~bash
# Xem chain được server gửi, và thông tin xác minh OpenSSL.
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -showcerts
~~~

Lệnh thứ hai có thể treo chờ input tùy shell/ứng dụng; kết thúc theo cách công cụ yêu cầu. Kiểm tra **verify return code** và chuỗi CA, nhưng nhớ trust store của máy đang kiểm tra có thể khác trình duyệt hoặc môi trường client.

### 10.2. Kiểm tra từ góc nhìn HTTP client

~~~bash
curl -Iv https://shop.example.com/
~~~

Không dùng **-k** để che lỗi hostname/CA trong bài kiểm tra xác minh TLS thực tế. Nếu client dùng CA nội bộ, cung cấp trust anchor đáng tin bằng tham số hoặc cấu hình trust store thích hợp.

Nếu DNS công cộng vẫn đưa client đến proxy cũ nhưng muốn kiểm tra trực tiếp một IP mới, curl có thể gán hostname cho một IP ở cấp lệnh:

~~~bash
# 203.0.113.10 chỉ là IP ví dụ.
curl -Iv \
  --resolve shop.example.com:443:203.0.113.10 \
  https://shop.example.com/
~~~

Cách này vẫn dùng hostname **shop.example.com** để kiểm tra chứng thư/SNI, nhưng kết nối tới IP đã chỉ định. Chỉ thử với endpoint do bạn quản trị và IP thật có thể truy cập.

### 10.3. So sánh serial/fingerprint trên đĩa và endpoint

~~~bash
# Serial và thời hạn của leaf đang lưu trên đĩa.
sudo openssl x509 \
  -in /etc/letsencrypt/live/shop.example.com/fullchain.pem \
  -noout -serial -dates

# SHA-256 fingerprint của leaf trên đĩa.
sudo openssl x509 \
  -in /etc/letsencrypt/live/shop.example.com/fullchain.pem \
  -noout -fingerprint -sha256
~~~

Sau đó lấy serial/fingerprint của endpoint bằng **openssl s_client** có SNI. Nếu file đã đổi nhưng endpoint vẫn trình bày leaf cũ, xem reload, đúng process/container, đường dẫn certificate, default server, CDN/load balancer và các instance chưa cập nhật.

## 11. Triển khai chứng thư mới an toàn: staging, kiểm tra, rollback

Một quy trình thay chứng thư thủ công hoặc qua pipeline:

1. **Nhận bộ chứng thư mới** từ CA/ACME client và xác định chính xác SAN, chain, private key.
2. **Lưu key an toàn** ở nơi triển khai, hạn chế quyền và kiểm tra ownership/symlink.
3. **Kiểm tra cert/key** có cùng public key, còn hiệu lực và SAN đúng.
4. **Cập nhật đường dẫn/bộ file** Nginx sẽ dùng, tránh trạng thái chỉ một nửa cặp cert/key được triển khai.
5. **Chạy nginx -t** trên đúng binary/cấu hình, dừng triển khai nếu thất bại.
6. **Reload có kiểm soát**; kiểm tra log master và worker mới.
7. **Thử TLS handshake mới** trên từng SNI/instance và xác minh serial/expiry.
8. **Giám sát lỗi TLS/5xx** sau cập nhật, bao gồm kết nối dài và client legacy nếu có.
9. **Giữ bản dự phòng hợp lệ** theo quy trình backup/rotation; không giữ key cũ vô hạn hoặc chia sẻ ngoài phạm vi tin cậy.
10. Nếu thất bại, **rollback** theo chính sách bảo mật và hạn chứng thư, rồi kiểm tra lại.

### 11.1. Vì sao thay hai file riêng lẻ có rủi ro?

Nếu deploy ghi đè **cert.pem** nhưng chưa thay **key.pem**, một reload diễn ra giữa hai thao tác có thể nạp cặp không khớp và thất bại. Nếu tên file bị thay trong khi tiến trình đang đọc, kết quả có thể không nhất quán.

Mô hình thường dùng:

~~~text
versions/
  v1/cert.pem
  v1/key.pem
  v2/cert.pem
  v2/key.pem

current -> versions/v2
~~~

Cặp cert/key được chuẩn bị và kiểm tra **trong một version directory** trước khi công bố phiên bản mới. Có thể dùng cơ chế atomic switch của deployment platform hoặc symlink/rename được quản lý cẩn thận. Sau đó chạy **nginx -t** và reload. Cần kiểm tra rằng đường dẫn, symlink target, quyền và filesystem semantics phù hợp; không tự viết script hoán đổi file dùng chung cho nhiều tiến trình mà chưa xử lý race condition.

**Certbot đã có cơ chế quản lý phiên bản và đường dẫn live/archive**. Nếu dùng Certbot, nên để công cụ quản lý các symlink đó, không tự ghi đè hoặc xóa dữ liệu trong lineage.

### 11.2. Rollback có giới hạn

Rollback về chứng thư cũ **chỉ phù hợp nếu**:

- Chứng thư cũ vẫn còn hiệu lực và SAN đúng.
- Khóa riêng cũ chưa bị lộ/thu hồi theo chính sách.
- Dữ liệu và quy trình triển khai cho phép quay lại mà không làm mất thay đổi quan trọng khác.
- Không vô tình đưa về một TLS config yếu hoặc CA chain cũ không còn được tin cậy.

Nếu nguyên nhân thay chứng thư là **private key compromise**, rollback về key đó **không phải biện pháp khôi phục an toàn**. Cần sửa lỗi triển khai của chứng thư thay thế hoặc phát hành lại bằng khóa an toàn.

### 11.3. Gia hạn trong cụm nhiều Nginx instance

~~~text
           Client
              |
           Load balancer
             /      \
        Nginx A      Nginx B
       cert serial1  cert serial2
~~~

Một deploy hook chạy trên Nginx A **không tự cập nhật** secret hoặc worker của Nginx B. Nếu chỉ A đã reload, client có thể gặp hai certificate khác nhau theo đường đi.

Đối với Kubernetes/container, cần:

- Phân phối certificate secret đến **đúng nơi Nginx đọc**.
- Hiểu cơ chế cập nhật của volume/secret; **file đổi không tự có nghĩa Nginx đã reload**.
- Kích hoạt rollout/reload/reconciliation theo controller phù hợp.
- Kiểm tra từng pod/instance, không chỉ một request qua load balancer.
- Cân nhắc rolling update và graceful drain để không gián đoạn kết nối dài.

## 12. Bài thực hành: tạo và xoay chứng thư tự ký trong lab

Bài lab dùng chứng thư **self-signed** để quan sát Nginx nạp bộ cert/key mới. Nó **không thay thế ACME hoặc CA được trình duyệt công cộng tin cậy**. Chỉ thực hiện trên máy thử nghiệm và listener cục bộ.

### 12.1. Điều kiện

Giả định:

- Nginx và OpenSSL đã có sẵn trên hệ thống Linux lab.
- Người thực hành được quyền chỉnh Nginx và tạo tệp trong **/etc/nginx/tls-lab/**.
- Cổng **8443** rảnh.
- Phiên bản OpenSSL hỗ trợ **-addext** trong lệnh **openssl req**.
- Không có ứng dụng production nào dùng đường dẫn hoặc listener của lab.

Không yêu cầu chạy các lệnh bên dưới trong workspace tài liệu; chúng chỉ dùng khi người học chủ động dựng lab của riêng mình.

### 12.2. Tạo cặp cert/key số 1

~~~bash
# Tạo directory lab với quyền hạn chế.
sudo install -d -m 0700 /etc/nginx/tls-lab

# Chứng thư tự ký dành riêng cho localhost, hiệu lực 7 ngày.
sudo openssl req -x509 -newkey rsa:2048 -nodes \
  -days 7 \
  -keyout /etc/nginx/tls-lab/lab-v1.key \
  -out /etc/nginx/tls-lab/lab-v1.crt \
  -subj '/CN=localhost' \
  -addext 'subjectAltName=DNS:localhost'

sudo chmod 600 /etc/nginx/tls-lab/lab-v1.key
~~~

Trong lab, **-nodes** cho phép tạo private key không được mã hóa bằng passphrase để Nginx tự động khởi động. Điều đó chỉ chấp nhận được khi file được bảo vệ đúng và dùng ở môi trường thử nghiệm; không phải lời khuyên bỏ mọi biện pháp bảo vệ khóa trong production.

### 12.3. Cấu hình Nginx lab

~~~nginx
events {
    worker_connections 1024;
}

http {
    server {
        listen 127.0.0.1:8443 ssl;
        server_name localhost;

        ssl_certificate     /etc/nginx/tls-lab/lab-v1.crt;
        ssl_certificate_key /etc/nginx/tls-lab/lab-v1.key;
        ssl_protocols TLSv1.2 TLSv1.3;

        location = /health {
            default_type text/plain;
            return 200 "tls-lab-ok\n";
        }
    }
}
~~~

Listener chỉ bind loopback, giảm nguy cơ vô tình mở lab ra ngoài. Đường dẫn key **0700 directory root-owned** có thể được Nginx master đọc nếu master có quyền phù hợp. Trên bản Nginx chạy non-root, hãy điều chỉnh mô hình permission thay vì mở quyền thư mục bừa bãi.

### 12.4. Kiểm tra và nạp cấu hình lần đầu

~~~bash
sudo nginx -t
sudo nginx -s reload

# Xem chứng thư đang được phục vụ qua SNI.
printf '' |
  openssl s_client \
    -connect 127.0.0.1:8443 \
    -servername localhost 2>/dev/null |
  openssl x509 -noout -serial -dates -subject
~~~

Lưu **serial** của v1 và ghi nhận Nginx trả body **tls-lab-ok** khi client có trust phù hợp:

~~~bash
curl --cacert /etc/nginx/tls-lab/lab-v1.crt \
  -i https://localhost:8443/health
~~~

Việc tự tin chứng thư self-signed qua **--cacert** chỉ phù hợp với lab mà bạn kiểm soát. Không chuyển certificate lab thành trust anchor chung trên máy người dùng thật.

### 12.5. Tạo chứng thư v2

~~~bash
sudo openssl req -x509 -newkey rsa:2048 -nodes \
  -days 7 \
  -keyout /etc/nginx/tls-lab/lab-v2.key \
  -out /etc/nginx/tls-lab/lab-v2.crt \
  -subj '/CN=localhost' \
  -addext 'subjectAltName=DNS:localhost'

sudo chmod 600 /etc/nginx/tls-lab/lab-v2.key

# So sánh serial của v1 và v2.
sudo openssl x509 -in /etc/nginx/tls-lab/lab-v1.crt -noout -serial
sudo openssl x509 -in /etc/nginx/tls-lab/lab-v2.crt -noout -serial
~~~

Giờ chỉnh **hai chỉ thị tương ứng cùng lúc trong file config lab**:

~~~nginx
ssl_certificate     /etc/nginx/tls-lab/lab-v2.crt;
ssl_certificate_key /etc/nginx/tls-lab/lab-v2.key;
~~~

Sau đó:

~~~bash
sudo nginx -t
sudo nginx -s reload

printf '' |
  openssl s_client \
    -connect 127.0.0.1:8443 \
    -servername localhost 2>/dev/null |
  openssl x509 -noout -serial -dates -subject

curl --cacert /etc/nginx/tls-lab/lab-v2.crt \
  -i https://localhost:8443/health
~~~

**Kết quả mong đợi:** handshake mới nhận serial của v2; Nginx vẫn trả **tls-lab-ok**. Không suy ra có “gia hạn CA thật” trong bài lab: ta chỉ thực hành **thay certificate/key và reload**.

### 12.6. Mô phỏng lỗi cert/key không khớp

Trong **lab riêng**, đặt cấu hình:

~~~nginx
# Cố tình sai để kiểm tra:
ssl_certificate     /etc/nginx/tls-lab/lab-v2.crt;
ssl_certificate_key /etc/nginx/tls-lab/lab-v1.key;
~~~

Chạy:

~~~bash
sudo nginx -t
~~~

Kỳ vọng **nginx -t thất bại** vì public key của v2 không khớp private key v1. **Không reload nếu bước kiểm tra thất bại**. Khôi phục cả hai chỉ thị về cặp v2 đúng, chạy lại **nginx -t** rồi mới reload nếu cần.

Bài lab cho thấy cơ chế kiểm tra trước reload là lớp phòng vệ thiết thực trước thao tác deploy lỗi.

## 13. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Kiểm tra / xử lý |
| --- | --- | --- |
| **Certificate expired** trên trình duyệt | Chứng thư đang phục vụ đã qua notAfter | So file trên đĩa với **openssl s_client** ngoài mạng; kiểm tra scheduler/renew. |
| File mới có hạn tốt nhưng website vẫn gửi cert cũ | Reload chưa chạy/thất bại, nhầm Nginx instance, container hoặc SNI | Kiểm tra master error log, đường dẫn, hostname, cert serial qua SNI. |
| **key values mismatch** khi nginx -t | Leaf không khớp private key, hoặc chain bị xếp sai thứ tự | So public key digest, leaf-first fullchain, triển khai lại đúng cặp. |
| **Permission denied** khi mở key | Master Nginx không đủ quyền hoặc policy/volume chặn | Kiểm tra user master, symlink target, thư mục cha, SELinux/AppArmor. |
| **No such file or directory** | Đường dẫn sai, symlink hỏng, mount chưa sẵn sàng | Kiểm tra path Nginx dùng, target, pod/container và thao tác rotate. |
| Client báo **unable to get local issuer certificate** | Thiếu intermediate hoặc client chưa tin private CA | Kiểm tra fullchain và trust store của client. |
| **Hostname mismatch** | SAN không bao phủ hostname được yêu cầu | Kiểm tra SAN, SNI, server_name và tập domain yêu cầu CA cấp. |
| SSL handshake trả cert của site khác | Nginx chọn default server hoặc client thiếu/sai SNI | Dùng **openssl s_client -servername**, kiểm tra default server. |
| HTTP-01 challenge trả 404 | Webroot/alias/try_files sai, CA tới proxy khác | Kiểm tra URL trên cổng 80, document root, firewall/CDN. |
| HTTP-01 challenge timeout | DNS A/AAAA không về endpoint đúng, cổng 80 bị chặn | Kiểm tra DNS, network ingress, vhost và load balancer. |
| DNS-01 validation thất bại | TXT sai, propagation chậm, API DNS credential hết quyền | Query authoritative DNS, xem log ACME và quyền token. |
| Certbot báo gia hạn OK nhưng không nạp mới | Deploy hook không chạy/lỗi, một instance chưa reload | Kiểm tra hook, scheduler log, nginx -t, serial tại từng endpoint. |
| Dry-run thành công nhưng không thấy deploy-hook chạy | Deploy hooks mặc định không chạy trong dry-run | Kiểm tra tài liệu Certbot và phép thử hook phù hợp. |
| Reload báo thành công nhưng một số client thấy cert cũ | Nhiều instance/CDN, kết nối cũ, SNI khác hoặc DNS lệch | So serial theo IP/SNI/pod và quan sát handshake mới. |
| HTTPS client vào được nhưng backend lỗi 502 | TLS phía client OK, upstream HTTP/HTTPS lại lỗi | Kiểm tra **proxy_pass**, **proxy_ssl_...**, DNS và upstream error log. |
| Cert CA mới nhưng trình duyệt cũ không tin | Chain/root trust của client khác nhau | Xem chính sách CA và tập client thực tế. |

### 13.1. Quy trình xác định điểm lỗi

1. **Client đang truy cập hostname và IP nào?** Ghi rõ SNI, cổng, CDN/load balancer.
2. **Endpoint gửi leaf nào?** Dùng **openssl s_client** với SNI, ghi serial/notAfter/SAN.
3. **Trên máy Nginx có leaf/key nào?** So đường dẫn **ssl_certificate** và **ssl_certificate_key** bằng cấu hình hiệu lực.
4. **Chứng thư mới có khớp khóa không?** So public key digest; kiểm tra chain leaf-first.
5. **nginx -t có thành công trên đúng binary/config không?** Nếu không, sửa lỗi trước khi reload.
6. **Reload thực sự được master xử lý chưa?** Đọc error log và kiểm tra worker/config.
7. **Nếu có nhiều instance, tất cả đã nhận cert và reload chưa?** Kiểm tra endpoint theo từng IP/pod.
8. **Nếu không gia hạn được, challenge nào thất bại?** Kiểm tra webroot/DNS/API token, firewall, TTL.
9. **Sau khi sửa, kết nối mới có được chứng thư đúng chưa?** Xác nhận lại hostname, chain và thời hạn.
10. **Cần sự cố bảo mật hay chỉ sự cố vận hành?** Nếu key bị lộ, thực hiện quy trình revoke/rotate riêng.

## 14. Giám sát, cảnh báo và diễn tập gia hạn

Một hệ thống chỉ kiểm tra hạn lúc người dùng báo lỗi là quá muộn. Cần kiểm tra liên tục:

### 14.1. Theo dõi ngoài endpoint

Kiểm tra **chứng thư thật mà client nhìn thấy**, không chỉ file trong thư mục live:

- NotAfter còn lại theo hostname và từng edge/region.
- Certificate serial/fingerprint khi vừa triển khai.
- Hostname/SAN match và chain verify.
- TLS handshake error rate.
- Tỷ lệ 5xx, connection reset và latency sau reload.
- Khả năng truy cập ACME challenge ở DNS/HTTP khi đến chu kỳ renew.

Cảnh báo trước hạn theo nhiều ngưỡng (ví dụ trước hạn vài tuần và một ngưỡng khẩn cấp) nhưng cần điều chỉnh theo chính sách chứng thư thực tế, SLA và thời gian xử lý thay đổi.

### 14.2. Theo dõi quá trình gia hạn

Ngoài endpoint monitor, cần biết:

- Scheduler đã chạy gần đây chưa?
- Có bao nhiêu lineage cần renew và bao nhiêu lượt thất bại?
- Deploy hook có log lỗi hoặc exit code bất thường không?
- Nginx có nạp cấu hình được sau hook không?
- Chứng thư ở filesystem khác serial với chứng thư qua mạng không?
- Có pod/VM nào bị bỏ sót khi rollout không?

Theo dõi **cả quá trình** lẫn **kết quả cuối** vì scheduler hoạt động chưa đồng nghĩa client được phục vụ chứng thư hợp lệ.

### 14.3. Diễn tập sự cố có kiểm soát

Trong lab/staging, thử các lỗi:

1. Chứng thư giả lập đến gần hết hạn để kiểm tra cảnh báo.
2. Quyền khóa riêng bị giới hạn sai để kiểm tra phát hiện bằng nginx -t.
3. Leaf/key không khớp để xác minh script không reload.
4. Thư mục ACME challenge bị phục vụ sai để kiểm tra renew dry-run.
5. Một Nginx instance trong cụm chưa reload để kiểm tra monitoring phân tán.
6. Kết nối WebSocket dài còn tồn tại trong lúc reload để quan sát graceful shutdown.

**Không cố tình làm hỏng chứng thư production hoặc dừng Nginx thật** để chứng minh các ca lỗi. Mục tiêu là xác minh cơ chế phòng ngừa và khôi phục.

## 15. Checklist trước và sau mỗi lần gia hạn

### Trước khi gia hạn

- Xác định CA, ACME client và owner của certificate lineage.
- Xác định các SAN/hostname cần bảo vệ và người có quyền thay đổi DNS.
- Kiểm tra scheduler/renewal logs, quyền challenge HTTP-01/DNS-01.
- Kiểm tra vị trí/private key và quyền/volume của Nginx.
- Bảo đảm có cách kiểm tra **nginx -t**, reload và quan sát endpoint.
- Xác định các instance/pod phải cùng cập nhật và quy trình rollback an toàn.

### Sau khi có chứng thư mới

- Kiểm tra leaf, SAN, notBefore/notAfter, chain và key match.
- Kiểm tra owner/mode của private key, symlink và mount.
- Chạy **nginx -t** bằng đúng config của tiến trình đang phục vụ.
- Reload có kiểm soát, kiểm tra error log.
- Kết nối TLS mới với **SNI** tới hostname/IP thật, so serial/fingerprint/expiry.
- Xác nhận tất cả instance/region và endpoint quan trọng đều phục vụ chứng thư mới.
- Theo dõi handshake errors, HTTP 5xx và kết nối dài sau thay đổi.
- Bảo đảm monitoring được cập nhật, không để lỗi renewal bị che bởi một lần deploy thủ công thành công.

Đây là checklist theo quy trình, không thay thế runbook bảo mật riêng của tổ chức.

## 16. Bài tập thực hành

### Bài 1. Vẽ luồng gia hạn

Vẽ chuỗi **ACME client → CA → lưu chứng thư → kiểm tra key/chain → nginx -t → reload → kiểm tra endpoint**. Nêu bước nào có thể tự động, bước nào cần có thông báo lỗi và vì sao không nên reload trước khi kiểm tra chứng thư.

### Bài 2. Phân biệt fullchain và private key

Cho ba file **leaf.pem**, **intermediate.pem**, **private.key**. Hãy giải thích file nào có thể công khai, file nào phải bảo vệ. Viết cấu hình **ssl_certificate** và **ssl_certificate_key** khi đã tạo fullchain có đúng thứ tự. Nếu intermediate bị đưa lên đầu, điều gì có thể xảy ra?

### Bài 3. Kiểm tra hạn

Một certificate có notAfter là ngày **20/12**, hôm nay là **10/12** theo đồng hồ hệ thống. Hãy chọn một ngưỡng cảnh báo hợp lý và mô tả cách dùng **openssl x509 -checkend**. Giải thích vì sao chỉ nhìn file trên đĩa chưa đủ khi có nhiều proxy.

### Bài 4. Lỗi quyền đọc private key

Nginx non-root trong container được mount một secret key chỉ root có quyền đọc. **nginx -t** báo permission denied. Hãy đề xuất phương án cấu hình ownership, group/ACL hoặc secret mount phù hợp nguyên tắc quyền tối thiểu, thay vì **chmod 777**.

### Bài 5. Dry-run và deploy hook

Hệ thống dùng Certbot với renewal tự động. Người vận hành chạy **certbot renew --dry-run** thành công nhưng không có reload. Điều đó có nhất thiết là lỗi không? Hãy phân biệt deploy hook sau gia hạn thật với chế độ dry-run; đề xuất phép thử riêng cho việc **nginx -t → reload → kiểm tra serial** mà không phát hành hàng loạt certificate production.

### Bài 6. Nhiều Nginx instance

Một cụm có Nginx A và B sau load balancer. A đã dùng certificate serial mới, B vẫn dùng serial cũ. Hãy đề xuất cách xác minh từng IP bằng SNI, nguyên nhân có thể và chiến lược rollout tránh trạng thái không đồng nhất.

### Bài 7. Sự cố lộ khóa

Private key của dịch vụ đã xuất hiện trong một artifact CI có thể được truy cập ngoài ý muốn. Vì sao chỉ renew certificate bằng cùng private key là không đủ? Mô tả vòng đời sự cố: xác minh phạm vi lộ, hạn chế truy cập, tạo key mới, cấp lại chứng thư, xem xét revoke, triển khai, theo dõi và dọn bản sao key.

### Bài 8. Nginx -t đạt nhưng người dùng vẫn thấy cert cũ

Nêu ít nhất sáu khả năng: reload chưa được master xử lý, Nginx dùng config khác, đang kiểm tra sai hostname/SNI, đứng sau CDN, pod chưa được cập nhật, endpoint qua IPv6 khác IPv4, connection cũ hoặc chứng thư của default virtual host. Giải thích thứ tự chẩn đoán hiệu quả.

### Tự kiểm tra

1. Vì sao chứng thư public được phép gửi cho client nhưng private key thì không?
2. Chứng thư leaf và intermediate phải đặt theo thứ tự nào trong fullchain?
3. SAN khác Common Name ở vai trò xác minh hostname thế nào?
4. Gia hạn chứng thư có phải luôn dùng lại private key cũ không?
5. HTTP-01 thường yêu cầu cổng nào? DNS-01 có phù hợp cho wildcard không?
6. Lệnh **certbot renew --dry-run** xác minh những gì và không đảm bảo những gì?
7. Deploy hook nên chạy khi renew thành công hay mọi lần scheduler chạy?
8. Tại sao không cấp quyền 777 cho private key?
9. **nginx -t** có đảm bảo tất cả client ngoài Internet nhận chứng thư mới không?
10. Reload khác restart và reopen logs ở điểm nào?
11. Worker cũ và kết nối dài được xử lý thế nào trong graceful reload?
12. Vì sao phải dùng **-servername** khi kiểm tra Nginx có nhiều TLS virtual host?
13. Làm sao so public key của leaf và private key mà không in khóa bí mật?
14. Khi private key bị lộ, rollback về key cũ có an toàn không?
15. Vì sao cùng một certificate file mới trên đĩa nhưng nhiều pod vẫn có thể phục vụ hai serial khác nhau?
16. Những metric nào nên được cảnh báo ngoài ngày hết hạn chứng thư?

## 17. Kiến thức cần ghi nhớ

- **Gia hạn chứng thư** là một chu kỳ vận hành hoàn chỉnh: xin cert mới, xác minh SAN/chain/key, triển khai có kiểm soát, reload và kiểm tra kết quả qua mạng.
- **ssl_certificate** phải trỏ tới leaf kèm intermediate chain thích hợp; **ssl_certificate_key** trỏ tới private key đúng cặp, được bảo vệ bằng quyền tối thiểu.
- **Certbot renew** có thể tự động hóa việc gia hạn; **deploy hook** phù hợp để kiểm tra/reload sau lần gia hạn thành công. Dry-run mặc định không chạy deploy hook.
- **Nginx không tự đảm bảo dùng chứng thư mới chỉ vì file trên đĩa đã đổi.** Với cấu hình cert tĩnh, cần nạp lại và xác minh một TLS handshake mới.
- **nginx -t trước, reload sau** là nguyên tắc thiết yếu; reload thông thường tạo worker mới và cho worker cũ thoát graceful, không phải stop/restart không kiểm soát.
- **nginx -t PASS không thay thế kiểm tra TLS ngoài endpoint**: cần đối chiếu SNI, SAN, serial, notAfter, CA chain và các Nginx instance/edge khác nhau.
- **Khóa riêng bị lộ** yêu cầu rotation, xem xét thu hồi chứng thư và điều tra bảo mật. Không chỉ tiếp tục dùng cùng khóa với chứng thư gia hạn.
- **Monitoring phải kiểm tra cả scheduler lẫn certificate thực sự được client nhìn thấy**, với cảnh báo trước hạn, lỗi renew/deploy và sai lệch giữa nhiều instance.

### Nguồn tham khảo chính thức

- Nginx — *Configuring HTTPS servers*: https://nginx.org/en/docs/http/configuring_https_servers.html
- Nginx — *ngx_http_ssl_module*: https://nginx.org/en/docs/http/ngx_http_ssl_module.html
- Nginx — *Controlling nginx (reload/HUP)*: https://nginx.org/en/docs/control.html
- Certbot — *User Guide, renew, hooks, dry-run*: https://eff-certbot.readthedocs.io/en/stable/using.html
- Let's Encrypt — *Challenge types*: https://letsencrypt.org/docs/challenge-types/

Tài liệu quản lý chứng thư và CA có thể thay đổi theo thời gian. Khi triển khai thật, đối chiếu công cụ/binary và chính sách CA ở phiên bản đang sử dụng, không sao chép nguyên tên miền, đường dẫn hay quyền file từ ví dụ vào production.
