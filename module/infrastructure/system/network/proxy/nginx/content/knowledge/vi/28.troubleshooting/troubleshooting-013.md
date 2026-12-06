# Lỗi TLS do SNI, chuỗi chứng thư và xác minh upstream

Một website có thể phân giải DNS đúng, mở được TCP port 443 nhưng vẫn thất bại TLS vì Nginx chọn nhầm certificate, certificate không khớp hostname, thiếu intermediate CA hoặc Nginx không tin certificate của backend HTTPS. Các lỗi này thường xuất hiện dưới những biểu hiện khác nhau: trình duyệt báo certificate name mismatch, `curl` báo unable to get local issuer certificate, Nginx ghi `upstream SSL certificate verify error` hoặc reverse proxy trả 502.

Bài học thuộc chương **Khắc phục sự cố** của module **NETWORK_PROXY_NGINX**. Nội dung tập trung vào cách xác định lỗi nằm ở TLS từ client tới Nginx hay TLS từ Nginx tới upstream, sau đó kiểm tra SNI, hostname, certificate chain, trust store và cấu hình xác minh upstream. Bạn sẽ thực hành bằng OpenSSL, curl và các directive Nginx trong môi trường lab.

Sau bài học, bạn có thể:

- Giải thích SNI và cách Nginx chọn certificate khi nhận TLS ClientHello.
- Phân biệt SNI, HTTP Host, certificate subject/SAN và tên upstream cần xác minh.
- Đọc certificate chain và phát hiện thiếu intermediate, sai thứ tự, hết hạn hoặc CA không đáng tin cậy.
- Kiểm tra TLS client-to-Nginx và Nginx-to-upstream như hai kết nối độc lập.
- Cấu hình `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify` và `proxy_ssl_trusted_certificate`.
- Dùng OpenSSL và curl để tái hiện lỗi, thu thập bằng chứng và xác nhận bản sửa.
- Xử lý mTLS, certificate rotation và các lỗi TLS thường gặp mà không tắt xác minh trong production.

## 1. Xác định đúng kết nối TLS đang lỗi

### 1.1. Hai TLS session trong reverse proxy

Khi Nginx kết thúc TLS từ client rồi proxy tới backend HTTPS, có hai handshake riêng:

~~~text
Browser / curl
      |
      | TLS session A
      | SNI = api.example.test
      v
Nginx :443
      |
      | TLS session B
      | SNI = catalog.internal.example
      v
Backend HTTPS :8443
~~~

TLS session A bảo vệ kết nối client tới Nginx. Nginx trình certificate cho hostname public, ví dụ `api.example.test`. Các lỗi ở phía này thường được client quan sát trực tiếp.

TLS session B bảo vệ kết nối Nginx tới backend. Nginx là TLS client, vì vậy nó phải gửi SNI phù hợp và xác minh certificate backend theo CA/hostname đã cấu hình. Các lỗi ở phía này thường xuất hiện trong Nginx error log và có thể làm client nhận 502.

Không suy luận rằng TLS phía client hoạt động thì TLS upstream cũng hoạt động. Hai session có thể dùng hostname, certificate, CA, protocol và trust store khác nhau.

### 1.2. Khoanh vùng theo triệu chứng

| Triệu chứng | Kết nối cần kiểm tra đầu tiên |
|---|---|
| Browser báo certificate không hợp lệ trước khi tải trang | Client → Nginx hoặc TLS terminator phía trước |
| `curl https://api.example.test` báo hostname mismatch | Certificate được trình ở public endpoint và SNI client gửi |
| Trang mở được nhưng API qua Nginx trả 502 | Nginx → upstream, hoặc lỗi kết nối/protocol khác |
| Nginx log `upstream SSL certificate verify error` | Certificate chain/hostname/trust của backend |
| Gọi thẳng backend HTTPS thành công nhưng proxy thất bại | SNI, CA bundle, hostname verify hoặc client certificate trong Nginx |
| Chỉ một hostname trên cùng IP trả certificate sai | SNI/server_name/default server và certificate selection |

Ghi lại URL, hostname, port, thời điểm, client source, response status và error log. Một request thử bằng IP có thể tạo kết quả khác request bằng hostname vì SNI và hostname verification phụ thuộc tên đích.

### 1.3. Chuỗi chẩn đoán chuẩn

Thực hiện theo thứ tự để không thay nhiều yếu tố cùng lúc:

1. Xác nhận DNS/địa chỉ IP và TCP reachability.
2. Gửi đúng SNI tới đúng IP và lấy certificate server thực sự trình.
3. Kiểm tra SAN/hostname, thời hạn và issuer của leaf certificate.
4. Kiểm tra server gửi đủ intermediate certificate và đúng chain.
5. Xác định client trust store có tin root CA hay không.
6. Nếu lỗi nằm ở upstream, kiểm tra SNI/hostname/CA mà Nginx dùng để xác minh backend.
7. Sửa cấu hình, kiểm tra `nginx -t`, reload có kiểm soát và chạy lại cùng test case.

Không dùng `curl -k` hoặc tắt xác minh upstream như cách sửa. Có thể dùng một lần trong lab để cô lập vấn đề xác minh, nhưng kết quả đó không chứng minh kết nối đã an toàn.

## 2. TLS handshake và vai trò của SNI

### 2.1. SNI được gửi trước HTTP request

SNI (Server Name Indication) là extension trong TLS ClientHello. Client gửi hostname dự định kết nối để server có thể chọn certificate phù hợp khi nhiều hostname dùng chung một IP/port.

TLS handshake diễn ra trước khi Nginx đọc HTTP request. Vì vậy, HTTP `Host` header chưa có mặt tại thời điểm Nginx phải trình certificate. Nginx không thể dựa vào HTTP Host header thông thường để chọn certificate cho handshake đã diễn ra.

Ví dụ hai tên dùng chung IP:

- `shop.example.test` cần certificate có SAN tương ứng.
- `api.example.test` cần certificate khác hoặc certificate SAN bao phủ cả hai.

Client gửi SNI `api.example.test`; Nginx chọn TLS server configuration/certificate tương ứng. Sau khi handshake hoàn tất, HTTP request mới mang Host header.

### 2.2. Nginx chọn server và certificate

Nginx trước hết xét địa chỉ/port listener; SNI có thể giúp chọn server block phù hợp trong giai đoạn TLS. Nếu không có SNI hoặc không có tên phù hợp, certificate của default server cho địa chỉ/port đó có thể được trình.

Ví dụ:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/tls/shop.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location / {
        proxy_pass http://shop_backend;
    }
}

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/api.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api.key;

    location / {
        proxy_pass http://api_backend;
    }
}
~~~

Nếu client gửi SNI khác hai hostname trên, Nginx có thể dùng certificate của default server cho listener. Điều này thường tạo lỗi hostname mismatch dù DNS đã trỏ đúng IP.

Có thể khai báo default server tường minh để quản lý request không khớp. Với phiên bản Nginx hỗ trợ `ssl_reject_handshake` (từ 1.19.4), có thể từ chối handshake không có server name phù hợp:

~~~nginx
server {
    listen 443 ssl default_server;
    server_name _;
    ssl_reject_handshake on;
}
~~~

Nếu cần phục vụ client cũ không gửi SNI hoặc hostname mặc định, hãy thiết kế default certificate/server theo yêu cầu tương thích thay vì bật reject một cách máy móc.

### 2.3. SNI khác HTTP Host

| Thành phần | Thời điểm/vị trí | Mục đích |
|---|---|---|
| DNS hostname | Trước kết nối | Phân giải địa chỉ đích |
| SNI | TLS ClientHello | Chọn TLS virtual server/certificate |
| Certificate SAN | Trong certificate server trình | Xác minh tên server |
| HTTP Host | Sau TLS handshake | Chọn HTTP virtual host/routing |
| Upstream SNI | TLS handshake từ Nginx tới backend | Chọn certificate/server TLS ở backend |
| `proxy_ssl_name` | Cấu hình Nginx proxy module | Tên dùng cho SNI (khi bật) và xác minh certificate upstream |

Một request có thể có HTTP Host đúng nhưng SNI sai. Khi đó, Nginx có thể trình certificate khác trước khi nhìn thấy Host. Ngược lại, upstream có thể nhận HTTP Host đúng nhưng TLS handshake vẫn thất bại vì Nginx gửi SNI sai.

Trong cấu hình reverse proxy, `proxy_set_header Host ...` điều khiển HTTP Host gửi tới backend; nó không tự động thay thế `proxy_ssl_name`.

### 2.4. Kiểm tra SNI bằng OpenSSL

Dùng `-servername` để gửi SNI rõ ràng:

~~~bash
openssl s_client \
  -connect 203.0.113.20:443 \
  -servername api.example.test \
  -showcerts \
  -verify_return_error
~~~

Thay IP và hostname bằng giá trị lab. Đọc phần certificate chain, subject/issuer và verify result. `-showcerts` hiển thị các certificate server gửi trong handshake; nó không tự chứng minh chain được tin cậy.

So sánh với handshake không có SNI:

~~~bash
openssl s_client -connect 203.0.113.20:443 -showcerts
~~~

Nếu certificate khác nhau, đây là dấu hiệu server chọn certificate theo SNI. Kết quả no-SNI hữu ích để kiểm tra default server, nhưng không mô phỏng chính xác client truy cập hostname bình thường.

### 2.5. Kiểm tra SNI khi DNS chưa chuyển

Dùng `curl --resolve` để buộc hostname đi tới một IP cụ thể mà vẫn giữ URL hostname, SNI và HTTP Host:

~~~bash
curl -v --resolve api.example.test:443:203.0.113.20 \
  https://api.example.test/health
~~~

Cách này hữu ích khi kiểm tra node mới trước khi đổi DNS hoặc so sánh nhiều edge IP. Nếu dùng URL dạng `https://203.0.113.20/` rồi chỉ thêm header Host, curl có thể không gửi SNI mong muốn và hostname verification cũng nhắm tới IP.

## 3. Certificate hostname và SAN

### 3.1. Subject và Subject Alternative Name

Certificate leaf cần có Subject Alternative Name (SAN) khớp hostname mà client hoặc Nginx dùng để xác minh. Không dựa vào Common Name (CN) như một cách thay thế SAN trong hệ thống hiện đại.

Ví dụ SAN:
- `DNS:api.example.test`
- `DNS:shop.example.test`
- `DNS:*.apps.example.test`

Wildcard thường chỉ bao phủ đúng một nhãn hostname bên trái. `*.apps.example.test` có thể khớp `api.apps.example.test`, nhưng không khớp `v1.api.apps.example.test` hoặc `apps.example.test`.

Hostname verification so khớp tên đích với SAN theo quy tắc của TLS client. Certificate có thể có chain hợp lệ và chưa hết hạn nhưng vẫn bị từ chối vì SAN không khớp.

### 3.2. Đọc SAN, issuer và thời hạn

~~~bash
openssl x509 -in server-leaf.pem -noout \
  -subject -issuer -serial -dates -fingerprint -sha256 \
  -ext subjectAltName
~~~

Kiểm tra:
- Subject/SAN có đúng hostname không.
- Issuer có phải CA dự kiến không.
- `notBefore` và `notAfter` có hợp lệ theo thời gian hệ thống không.
- Fingerprint có trùng certificate vừa được cấp/phân phối không.
- Certificate có bị thay nhầm giữa môi trường staging và production không.

Đồng hồ hệ thống sai có thể làm certificate chưa có hiệu lực hoặc đã hết hạn theo góc nhìn client. So sánh thời gian UTC của client, Nginx host và backend.

### 3.3. Những lỗi hostname thường gặp

| Lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| SAN thiếu hostname | Client gọi `api.example.test`, SAN chỉ có `www.example.test` | Cấp lại certificate với SAN đúng |
| Wildcard không đủ sâu | SAN `*.example.test`, client gọi `v2.api.example.test` | Cấp SAN cụ thể hoặc wildcard đúng cấp |
| Upstream dùng tên nội bộ nhưng cert chỉ có tên public | Nginx xác minh `catalog.service.local`, certificate chỉ có `catalog.example.com` | Dùng hostname SAN có trong cert và route/DNS phù hợp |
| SNI không khớp | Nginx gửi SNI mặc định khác virtual host backend | Đặt `proxy_ssl_server_name on` và `proxy_ssl_name` đúng |
| Gọi bằng IP | Certificate chỉ có DNS SAN, không có IP SAN | Truy cập bằng DNS name; không ép xác minh hostname thành IP |
| Certificate cũ ở một node | Một edge trả cert mới, node khác trả cert cũ | Kiểm tra phân phối, reload và từng node/LB target |

### 3.4. Xác minh hostname bằng OpenSSL và curl

Nếu OpenSSL hỗ trợ `-verify_hostname`, kiểm tra hostname cụ thể cùng trust CA:

~~~bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -CAfile trusted-roots.pem
~~~

Với curl, xác minh hostname được thực hiện theo URL. Nếu cần CA riêng:

~~~bash
curl --cacert trusted-roots.pem \
  https://api.example.test/health
~~~

Không thêm `-k`/`--insecure` trong test xác nhận cuối. Nếu test chỉ thành công khi có `-k`, hãy ghi nhận đây là lỗi trust/hostname/chain chưa được giải quyết.

## 4. Certificate chain và trust store

### 4.1. Các thành phần trong certificate chain

Một TLS server thường trình:
1. **Leaf/server certificate:** certificate có SAN khớp hostname client đang gọi.
2. **Intermediate CA certificate(s):** CA trung gian ký leaf hoặc ký intermediate kế tiếp.
3. **Root CA:** trust anchor được client tin cậy; thông thường client đã có trong trust store nên server không cần gửi root.

Chain cần nối được từ leaf qua intermediate tới root CA mà client tin. Server thiếu intermediate thường làm một số client báo `unable to get local issuer certificate` hoặc `unable to verify the first certificate`, dù một browser khác có thể thành công nhờ intermediate đã cache hoặc có khả năng tải bổ sung.

### 4.2. Thứ tự file fullchain

File certificate được Nginx dùng ở `ssl_certificate` thường chứa leaf trước, tiếp theo là intermediate certificate(s):

~~~text
-----BEGIN CERTIFICATE-----
[leaf certificate for api.example.test]
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
[intermediate CA certificate]
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
[another intermediate if required]
-----END CERTIFICATE-----
~~~

Không đặt private key trong file fullchain. Root CA thường không cần nối vào certificate chain server gửi. Dùng đúng bundle do CA cấp và xác nhận thứ tự bằng subject/issuer; đừng nối file theo tên gọi phỏng đoán như `cert.pem`, `chain.pem`, `bundle.pem`.

### 4.3. Kiểm tra certificate server gửi

Lấy chain qua handshake với SNI:

~~~bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -showcerts </dev/null
~~~

Đếm số certificate được server gửi và lưu từng certificate ra file để kiểm tra subject/issuer. `-showcerts` cho biết server gửi những gì, còn verify result phụ thuộc trust store của OpenSSL trên máy chạy lệnh.

Kiểm tra từng certificate:

~~~bash
openssl x509 -in intermediate.pem -noout -subject -issuer -dates
openssl x509 -in server-leaf.pem -noout -subject -issuer -dates -ext subjectAltName
~~~

Nếu issuer của leaf là intermediate A thì chain phải có intermediate A; nếu A được ký bởi intermediate B thì cần thêm B cho tới trust anchor phù hợp.

### 4.4. Verify chain độc lập

Giả sử có:
- `server-leaf.pem`: leaf certificate.
- `intermediates.pem`: các intermediate certificate.
- `root-ca.pem`: root CA được tin cậy.

Chạy:

~~~bash
openssl verify \
  -CAfile root-ca.pem \
  -untrusted intermediates.pem \
  server-leaf.pem
~~~

Kết quả `OK` xác nhận OpenSSL dựng được chain theo trust anchor cung cấp. Lệnh này chưa thay thế kiểm tra hostname; dùng `-verify_hostname` trong `s_client` hoặc công cụ verify phù hợp để kiểm tra SAN. Nếu CA bundle chứa nhiều root, dùng đúng trust store của client thực tế để tránh kết luận sai.

### 4.5. Phân biệt lỗi chain với lỗi hostname

| Verify error / dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| `unable to get local issuer certificate` | Thiếu intermediate hoặc client không có root CA tin cậy |
| `unable to verify the first certificate` | Chain server gửi thiếu hoặc không nối được tới trust anchor |
| `self-signed certificate` | Certificate tự ký hoặc root/private CA chưa được trust |
| `hostname mismatch` | SAN không khớp tên client/Nginx xác minh |
| `certificate has expired` | Leaf hoặc intermediate đã hết hạn |
| `certificate is not yet valid` | notBefore ở tương lai hoặc đồng hồ hệ thống sai |
| `unsupported certificate` / `no suitable signature algorithm` | Algorithm, key type hoặc TLS library policy không tương thích |

Một lỗi có thể có nhiều nguyên nhân. Lưu verify code/message và certificate chain thực tế trước khi thay trust store.

### 4.6. Kiểm tra private key có khớp certificate

Nginx cần private key tương ứng với leaf certificate. Có thể so sánh public key đã chuẩn hóa từ certificate và private key:

~~~bash
openssl x509 -in server-leaf.pem -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in server.key -pubout -outform DER \
  | openssl dgst -sha256
~~~

Hai digest phải giống nhau. Lệnh thứ hai đọc private key; nếu key được mã hóa, OpenSSL có thể yêu cầu passphrase. Không in private key ra terminal hoặc log. Chỉ kiểm tra file key trong môi trường được phép truy cập.

### 4.7. Trust store của client

Client không mặc nhiên tin mọi CA mà server trình. Trust store có thể khác nhau:
- Browser có thể dùng kho tin cậy riêng hoặc kết hợp với hệ điều hành.
- curl dùng CA bundle được build/cấu hình theo nền tảng.
- OpenSSL CLI dùng CA file/path riêng hoặc cấu hình mặc định.
- Container image có thể thiếu CA certificates package.
- Java hoặc runtime ứng dụng có thể dùng trust store riêng.

Nếu browser thành công nhưng ứng dụng/container thất bại, so sánh trust store của hai môi trường. Với private CA, phân phối root CA qua kênh quản trị tin cậy tới đúng client/runtime. Không đưa leaf certificate vào trust store làm cách chữa tạm cho chain sai.

## 5. TLS từ client tới Nginx

### 5.1. Cấu hình certificate cho virtual host

Ví dụ server block:

~~~nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/api.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api.key;

    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://api_backend;
    }
}
~~~

`ssl_certificate` trỏ tới file leaf kèm intermediate theo đúng thứ tự; `ssl_certificate_key` trỏ tới private key tương ứng. `ssl_protocols` đặt phiên bản TLS server chấp nhận; điều chỉnh theo baseline bảo mật và khả năng tương thích client.

Đảm bảo worker Nginx có quyền đọc certificate/key theo cách triển khai. Giới hạn quyền private key ở mức tối thiểu. Không đặt key trong web root hoặc thư mục có thể tải qua HTTP.

### 5.2. Phân biệt lỗi nạp file và lỗi handshake

- `nginx -t` báo lỗi mở certificate/key: kiểm tra path, quyền, định dạng PEM, passphrase và key/certificate pair.
- Nginx khởi động được nhưng client thấy certificate sai: kiểm tra SNI, server block, default server và file fullchain thực tế.
- Chỉ một số client thất bại: kiểm tra chain completeness, trust store, protocol/cipher compatibility và đồng hồ client.
- Client thấy cert cũ sau rotation: kiểm tra file trên từng node/container và reload process đang phục vụ traffic.

Nginx có thể giữ worker cũ trong lúc graceful reload hoàn tất. Kiểm tra response từ từng IP/replica để xác nhận tất cả edge đã trình certificate mới.

### 5.3. Kiểm tra listener và server name

Dùng cấu hình hiệu lực:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Tìm:
- `listen 443 ssl` trên đúng address/port.
- `server_name` khớp hostname.
- `ssl_certificate` và `ssl_certificate_key` của server block.
- Có `default_server` nào đang nhận request không mong muốn.
- Include file có khai báo trùng listener/server name không.

Kiểm tra thực tế với từng hostname và từng IP load balancer. Một lệnh `nginx -T` cho biết cấu hình được nạp, nhưng handshake test mới xác nhận certificate server thực sự trình.

### 5.4. Kiểm tra bằng curl và OpenSSL

~~~bash
curl -v https://api.example.test/health

openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_return_error \
  -showcerts </dev/null
~~~

Nếu endpoint dùng private CA, thêm `--cacert root-ca.pem` cho curl và `-CAfile root-ca.pem` cho OpenSSL. Không bỏ hostname trong URL chỉ để ép lệnh thành công; hostname là một phần của test.

### 5.5. SNI tới edge load balancer/CDN

Nếu DNS trỏ tới CDN hoặc external load balancer, certificate được client nhìn thấy có thể thuộc TLS terminator phía trước Nginx. Khi đó:
- Kiểm tra DNS A/AAAA/CNAME và IP thực tế.
- Kiểm tra SNI/certificate tại từng edge endpoint.
- Xác định TLS kết thúc ở CDN/LB hay tiếp tục tới Nginx.
- Kiểm tra certificate trên origin nếu LB dùng HTTPS tới Nginx.
- Không thay certificate Nginx origin nếu lỗi thực tế nằm ở CDN edge.

Dùng `curl --resolve` hoặc `openssl s_client -connect IP:443 -servername hostname` để kiểm tra riêng từng điểm kết thúc TLS.

## 6. TLS từ Nginx tới upstream HTTPS

### 6.1. Vì sao upstream TLS có thể lỗi dù backend truy cập được?

Khi cấu hình `proxy_pass https://...`, Nginx tạo một TLS client connection tới upstream. Các yếu tố cần đúng cùng lúc:
- Địa chỉ/port backend có thể kết nối.
- TLS protocol/cipher tương thích.
- SNI được gửi đúng nếu backend chọn certificate theo hostname.
- Tên xác minh khớp SAN trong certificate backend.
- Chain backend gửi nối được tới CA mà Nginx tin.
- Nếu backend yêu cầu mTLS, Nginx có client certificate/key hợp lệ.

Một lỗi trong các yếu tố này có thể khiến Nginx không gửi HTTP request tới backend và trả 502 cho client.

### 6.2. Các directive proxy_ssl quan trọng

| Directive | Vai trò | Mặc định cần lưu ý |
|---|---|---|
| `proxy_ssl_server_name` | Bật gửi SNI trong TLS handshake tới upstream | Mặc định off |
| `proxy_ssl_name` | Tên dùng cho SNI và xác minh certificate upstream | Mặc định là `$proxy_host` |
| `proxy_ssl_verify` | Bật xác minh certificate upstream | Mặc định off |
| `proxy_ssl_trusted_certificate` | File CA certificate dùng để xác minh upstream | Phải trỏ tới trust bundle phù hợp |
| `proxy_ssl_verify_depth` | Độ sâu chain tối đa được xác minh | Mặc định 1 |
| `proxy_ssl_protocols` | TLS protocol được phép cho upstream connection | Phải tương thích policy/backend |
| `proxy_ssl_certificate` | Client certificate gửi tới upstream khi cần mTLS | Không cần nếu upstream không yêu cầu |
| `proxy_ssl_certificate_key` | Private key tương ứng với client certificate | Bảo vệ như private key khác |

Không nhầm `ssl_certificate` với `proxy_ssl_certificate`: nhóm đầu cấu hình certificate Nginx trình cho client; nhóm sau cấu hình client certificate Nginx trình cho upstream khi upstream yêu cầu mutual TLS.

### 6.3. Cấu hình xác minh upstream theo hostname

Giả sử backend có DNS name `catalog.internal.example`, certificate SAN chứa đúng tên này và được ký bởi private CA:

~~~nginx
upstream catalog_backend {
    server 10.20.0.15:8443;
}

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/api.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api.key;

    location /catalog/ {
        proxy_pass https://catalog_backend;

        proxy_ssl_server_name on;
        proxy_ssl_name catalog.internal.example;

        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca-bundle.pem;
        proxy_ssl_verify_depth 3;
        proxy_ssl_protocols TLSv1.2 TLSv1.3;

        proxy_set_header Host catalog.internal.example;
    }
}
~~~

Ở đây:
- Nginx kết nối TCP tới `10.20.0.15:8443`.
- `proxy_ssl_name` đặt danh tính TLS là `catalog.internal.example`.
- `proxy_ssl_server_name on` gửi tên đó trong SNI.
- `proxy_ssl_verify on` bật kiểm tra certificate.
- `proxy_ssl_trusted_certificate` cung cấp CA tin cậy để xây dựng chain.
- `proxy_set_header Host` đặt HTTP Host mà ứng dụng backend nhận.

Có thể HTTP Host và TLS identity là hai giá trị khác nhau theo kiến trúc ứng dụng. Chỉ đặt HTTP Host theo yêu cầu routing của backend; giữ TLS identity khớp SAN và certificate backend. Ví dụ dùng IP làm địa chỉ transport không có nghĩa Nginx phải xác minh certificate theo IP.

### 6.4. Lỗi thường gặp khi thiếu SNI

Nếu backend phục vụ nhiều hostname trên cùng IP:port, handshake không có SNI có thể nhận default certificate. Nginx sau đó có thể báo certificate không khớp tên xác minh hoặc chain khác dự kiến.

Kiểm tra trực tiếp:

~~~bash
openssl s_client \
  -connect 10.20.0.15:8443 \
  -servername catalog.internal.example \
  -verify_hostname catalog.internal.example \
  -verify_return_error \
  -CAfile internal-ca-bundle.pem
~~~

So sánh với handshake không có `-servername`. Nếu certificate khác nhau, backend đang chọn certificate theo SNI. Bật `proxy_ssl_server_name on` và đặt `proxy_ssl_name` đúng hostname backend.

### 6.5. Lỗi do proxy_ssl_name mặc định

Khi `proxy_pass` trỏ tới upstream group có tên `catalog_backend`, tên mặc định `$proxy_host` có thể không phải hostname nằm trong SAN của certificate backend. Backend có thể trả certificate hợp lệ cho `catalog.internal.example`, nhưng Nginx đang xác minh theo tên upstream group.

Đặt `proxy_ssl_name catalog.internal.example` rõ ràng. Sau đó kiểm tra lại cả SNI lẫn hostname verification. Không đổi SAN certificate chỉ để khớp tên upstream group nếu tên đó không phải danh tính TLS thực tế của backend.

### 6.6. Lỗi do CA bundle và chain upstream

Nếu backend dùng private CA, Nginx host/container phải có trust bundle chứa root CA tin cậy và chain backend phải có intermediate cần thiết. `proxy_ssl_trusted_certificate` cần trỏ tới PEM file phù hợp, không phải private key hoặc file leaf đơn lẻ không có trust anchor.

Kiểm tra:
- CA bundle đúng môi trường (staging/production).
- File có PEM certificate hợp lệ và Nginx worker đọc được.
- Intermediate server gửi đủ.
- Root CA trong bundle là CA được tổ chức tin cậy.
- Verify depth đủ cho chain thực tế.
- Certificate backend chưa hết hạn và SAN khớp `proxy_ssl_name`.

Không thêm tùy tiện leaf certificate vào trust bundle như cách bỏ qua lỗi chain. Cập nhật trust anchor qua quy trình PKI/secret distribution có kiểm soát.

### 6.7. Lỗi TLS upstream trong error log

Một số thông báo có thể gặp:
- `upstream SSL certificate verify error`: chain/issuer/hostname verification thất bại.
- `upstream SSL certificate does not match`: tên xác minh không khớp certificate.
- `SSL_do_handshake() failed`: handshake upstream thất bại; có thể do SNI, protocol, CA, client certificate hoặc server-side policy.
- `connect() failed`: lỗi TCP/DNS/route/firewall trước khi TLS handshake hoàn tất.
- `upstream timed out`: cần xác định timeout xảy ra lúc connect, handshake hay chờ response; không mặc định là certificate lỗi.

## 7. Kiểm tra upstream độc lập với Nginx

### 7.1. Dùng OpenSSL với đúng IP, SNI và CA

~~~bash
openssl s_client \
  -connect 10.20.0.15:8443 \
  -servername catalog.internal.example \
  -verify_hostname catalog.internal.example \
  -verify_return_error \
  -showcerts \
  -CAfile internal-ca-bundle.pem </dev/null
~~~

Lệnh này mô phỏng TLS handshake tới backend với SNI và hostname verify đã định. Nếu lệnh thất bại từ chính môi trường Nginx chạy, điều tra DNS/network/CA/hostname trước khi sửa proxy directive.
Nếu backend yêu cầu mTLS, cung cấp client certificate/key lab theo yêu cầu backend:

~~~bash
openssl s_client \
  -connect 10.20.0.15:8443 \
  -servername catalog.internal.example \
  -verify_hostname catalog.internal.example \
  -verify_return_error \
  -CAfile internal-ca-bundle.pem \
  -cert nginx-client.pem \
  -key nginx-client.key
~~~

Không dùng private key production trong shell history hoặc môi trường chia sẻ.

### 7.2. Dùng curl để kiểm tra backend

~~~bash
curl -v \
  --resolve catalog.internal.example:8443:10.20.0.15 \
  --cacert internal-ca-bundle.pem \
  https://catalog.internal.example:8443/health
~~~

`--resolve` giữ URL hostname và SNI nhưng buộc kết nối tới IP đã chọn. Nhờ vậy, có thể kiểm tra một backend node cụ thể mà không thay DNS. Nếu backend yêu cầu mTLS, curl hỗ trợ `--cert` và `--key` với credential lab phù hợp.

### 7.3. Phân biệt lỗi DNS, TCP và TLS

| Bước | Công cụ/bằng chứng | Diễn giải |
|---|---|---|
| DNS | `getent hosts`/`nslookup`/`dig` | Tên có phân giải về địa chỉ mong muốn không |
| TCP | `nc -vz host port` hoặc kết nối TCP tương đương | Port có reachable từ Nginx host/container không |
| TLS/SNI | `openssl s_client -connect ... -servername ...` | Backend có nhận handshake và chọn certificate đúng không |
| Chain | `-showcerts`, `-CAfile`, `-verify_return_error` | Chain có nối tới CA tin cậy không |
| Hostname | `-verify_hostname` hoặc curl theo hostname URL | SAN có khớp tên cần xác minh không |
| HTTP | curl sau khi TLS verify thành công | Backend có trả HTTP status/body đúng không |

Chạy lệnh từ cùng network namespace/container với Nginx nếu có thể. Test từ laptop có thể thành công trong khi Nginx pod không truy cập được DNS hoặc trust file.

## 8. Mutual TLS (mTLS) và client certificate

### 8.1. Phân biệt hai hướng mTLS

mTLS yêu cầu cả hai phía xác thực certificate của đối phương:
- **Client → Nginx:** Nginx yêu cầu client gửi certificate; Nginx xác minh certificate client theo CA được cấu hình.
- **Nginx → upstream:** Backend yêu cầu Nginx gửi client certificate; Nginx trình certificate/key client khi mở TLS session tới backend.

Hai hướng dùng nhóm directive khác nhau. Đừng dùng `proxy_ssl_certificate` để cấu hình certificate Nginx trình cho browser.

### 8.2. Nginx xác minh client certificate

Ví dụ server yêu cầu certificate từ client:

~~~nginx
server {
    listen 443 ssl;
    server_name partner.example.test;

    ssl_certificate     /etc/nginx/tls/partner.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/partner.key;

    ssl_client_certificate /etc/nginx/ca/partner-client-ca.pem;
    ssl_verify_client on;
    ssl_verify_depth 2;

    location /partner-api/ {
        proxy_pass http://partner_backend;
    }
}
~~~

`ssl_client_certificate` cung cấp CA dùng để xác minh certificate client và có thể được gửi trong CertificateRequest. `ssl_verify_client on` yêu cầu client certificate. Nếu certificate thiếu, hết hạn hoặc chain không tin cậy, handshake/request có thể bị từ chối theo cấu hình và TLS version.

### 8.3. Nginx trình client certificate cho upstream

Nếu backend HTTPS yêu cầu mTLS, thêm client certificate/key vào cấu hình upstream:

~~~nginx
location /private-api/ {
    proxy_pass https://secure_backend;

    proxy_ssl_server_name on;
    proxy_ssl_name secure.internal.example;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/backend-ca.pem;

    proxy_ssl_certificate     /etc/nginx/tls/nginx-client.fullchain.pem;
    proxy_ssl_certificate_key /etc/nginx/tls/nginx-client.key;
}
~~~

Nginx vẫn cần xác minh server certificate của backend; việc gửi client certificate không thay thế `proxy_ssl_verify`. Backend phải tin CA đã cấp client certificate cho Nginx và policy của backend phải cho phép identity đó.

### 8.4. Chẩn đoán lỗi mTLS

| Triệu chứng | Kiểm tra |
|---|---|
| Handshake báo client certificate required | Nginx/upstream đang yêu cầu certificate; xác nhận đúng chiều và cấu hình client cert/key |
| `unknown ca` | Bên nhận không tin CA ký client certificate hoặc chain client gửi thiếu |
| `bad certificate` | Certificate không hợp lệ, sai purpose/key usage, hết hạn hoặc không đúng policy |
| Client cert hết hạn | Kiểm tra notAfter và quy trình rotation |
| Nginx đọc không được client key | Kiểm tra path, quyền file, PEM/passphrase và key pair |
| Backend nhận certificate nhưng từ chối identity | Kiểm tra SAN/subject, EKU, issuer và mapping identity ở backend |

Không chia sẻ private key giữa nhiều dịch vụ chỉ để giải quyết lỗi nhanh. Mỗi workload nên có identity và vòng đời certificate được quản lý rõ ràng.

## 9. Ma trận triệu chứng và nguyên nhân TLS

| Triệu chứng | Nguyên nhân thường gặp | Bằng chứng cần lấy | Hướng khắc phục |
|---|---|---|---|
| Browser báo certificate name mismatch | SNI chọn nhầm server/cert hoặc SAN không khớp | SNI, SAN, certificate fingerprint | Sửa server_name/SNI hoặc cấp cert đúng SAN |
| Chỉ một hostname trên IP lỗi | Thiếu server block, default server nhận request | `openssl s_client` có/không SNI | Kiểm tra listener, server_name và default_server |
| `unable to get local issuer certificate` | Thiếu intermediate hoặc trust root chưa cài | `-showcerts`, issuer chain, CA bundle | Cài fullchain đúng thứ tự và trust root đúng nơi |
| `certificate has expired` | Leaf/intermediate hết hạn hoặc clock sai | notBefore/notAfter, UTC clock | Cấp/gia hạn cert, sửa đồng hồ |
| TLS upstream trả 502 | Nginx không verify được backend cert hoặc handshake lỗi | Nginx error log, OpenSSL từ Nginx host | Sửa SNI/name/CA/protocol/mTLS đúng nguyên nhân |
| Backend trả cert default | Nginx không gửi SNI hoặc gửi sai SNI | So sánh handshake có/không SNI | Bật `proxy_ssl_server_name`, đặt `proxy_ssl_name` |
| Backend certificate valid nhưng verify mismatch | `proxy_ssl_name` mặc định theo upstream group, không khớp SAN | Log verify name, SAN và upstream config | Đặt `proxy_ssl_name` theo DNS SAN |
| Nginx không nạp config sau cert renewal | Sai path, key mismatch, quyền hoặc PEM lỗi | `nginx -t`, file metadata, public key digest | Sửa file pair/path/permission rồi test |
| Chỉ một replica trình cert cũ | Cert không được phân phối/reload đồng nhất | Test từng IP/pod, fingerprint | Hoàn tất rollout/reload trên tất cả replica |
| Browser OK, app container fail | Trust store runtime khác browser | CA path và runtime trust config | Cài private/root CA vào đúng trust store |
| mTLS báo `unknown ca` | Bên nhận không tin CA ký client cert | Client chain và CA config phía nhận | Cập nhật CA trust hoặc gửi đúng client chain |
| Handshake failure sau nâng cấp TLS | Protocol/cipher/key algorithm không tương thích | TLS version, cipher, server/client logs | Đồng bộ TLS policy và nâng cấp thành phần cũ |

### 9.1. Đọc error log đúng ngữ cảnh

Lấy log cùng timestamp/request ID:
- Lỗi trước khi có HTTP request thường nằm ở handshake client-facing và có thể không có access log bình thường.
- Lỗi upstream thường có `upstream:` trong error log và status client có thể là 502.
- Một request có nhiều upstream attempt; log có thể liệt kê nhiều status/address.
- `SSL_do_handshake() failed` chỉ mô tả handshake thất bại, không tự chỉ ra nguyên nhân duy nhất.

Tạm thời tăng độ chi tiết log trong môi trường lab hoặc thời gian ngắn được phê duyệt. Debug log có thể rất lớn và chứa metadata nhạy cảm; không bật rộng kéo dài trên hệ thống chịu tải.

### 9.2. Lệnh điều tra nhanh

~~~bash
# Certificate public endpoint, gửi đúng SNI
openssl s_client -connect api.example.test:443 -servername api.example.test -showcerts

# Kiểm tra SAN và thời hạn của file leaf
openssl x509 -in server-leaf.pem -noout -subject -issuer -dates -ext subjectAltName

# Verify chain với private root và intermediate
openssl verify -CAfile root-ca.pem -untrusted intermediates.pem server-leaf.pem

# Gọi public endpoint với CA riêng
curl -v --cacert root-ca.pem https://api.example.test/health

# Kiểm tra cấu hình Nginx
sudo nginx -t
sudo nginx -T
~~~

Lưu output đã che thông tin nhạy cảm vào incident record. Không lưu private key, passphrase, bearer token hoặc session cookie cùng log điều tra.

## 10. Certificate rotation và cập nhật trust

### 10.1. Quy trình thay certificate an toàn

Khi certificate sắp hết hạn hoặc được thay mới:
1. Cấp certificate mới với SAN đúng cho hostname và chain đầy đủ.
2. Kiểm tra thời hạn, issuer, SAN và public key pair trước khi phân phối.
3. Đặt certificate/key vào đúng secret path, giữ quyền private key chặt chẽ.
4. Chạy `nginx -t` để xác nhận Nginx đọc được file và cấu hình hợp lệ.
5. Reload Nginx theo quy trình triển khai; theo dõi worker cũ kết thúc graceful.
6. Kiểm tra handshake với SNI từ từng node/IP và so sánh fingerprint.
7. Theo dõi error log, TLS handshake errors và client reports sau thay đổi.

Không thay file certificate và private key bằng hai thao tác không đồng bộ trong khi Nginx đang reload. Dùng atomic deployment/symlink release hoặc secret mount mechanism bảo đảm Nginx đọc được một cặp file tương ứng.

### 10.2. Thay CA cho upstream

Khi private CA upstream được rotate:
- Xác định thời gian overlap giữa CA cũ và CA mới.
- Cập nhật trust bundle chứa cả hai CA trong giai đoạn chuyển tiếp nếu policy cho phép.
- Phân phối bundle tới mọi Nginx instance/container.
- Kiểm tra quyền đọc và PEM format.
- Reload để Nginx nạp trust bundle mới.
- Xác nhận từng upstream node trình chain mới và Nginx verify thành công.
- Sau khi mọi backend chuyển xong, loại CA cũ khỏi bundle theo lịch đã duyệt.

Nếu thay CA upstream trước khi Nginx trust CA mới, proxy có thể trả 502. Nếu giữ CA cũ quá lâu, trust boundary rộng hơn thời gian cần thiết. Quản lý overlap và thời điểm thu hồi có kế hoạch.

### 10.3. Theo dõi certificate expiry

Theo dõi tối thiểu:
- Hostname/SAN và issuer.
- Ngày hết hạn và thời gian còn lại.
- Fingerprint/serial để nhận biết certificate thay đổi.
- Node/replica đang phục vụ certificate nào.
- Kết quả chain/hostname verification từ các network location quan trọng.
- Trạng thái rotation của client certificate và upstream CA.

Cảnh báo trước ngày hết hạn đủ lâu để xử lý cấp phát, phê duyệt và rollout. Với nhiều virtual host hoặc upstream, inventory certificate nên gắn hostname, owner, secret path và renewal mechanism.

### 10.4. Reload và xác nhận sau thay đổi

Với Nginx standalone:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Reload chỉ gửi tín hiệu cho master process nạp cấu hình mới; xác nhận tiến trình thực sự áp dụng và endpoint đang trình certificate mới. Kiểm tra:
- Error log không có lỗi nạp certificate/key.
- Từng IP/replica trả fingerprint mới.
- SNI của từng hostname trả đúng certificate.
- Upstream verification vẫn thành công.
- Request HTTP thực tế hoạt động qua proxy.

Với Nginx Ingress Controller, cách cập nhật certificate/Secret và reload phụ thuộc controller implementation. Xác minh controller đã nhận Secret, log không báo lỗi và từng replica trình certificate mới; không áp dụng máy móc lệnh reload standalone vào controller pod.

## 11. Lab chẩn đoán theo tình huống

### 11.1. Lab A: Nginx trình certificate sai khi dùng nhiều hostname

**Bối cảnh:** Hai hostname `shop.lab.example` và `api.lab.example` cùng trỏ tới một IP. Khi gọi API, client nhận certificate của shop.

Thực hiện:
1. Dùng `openssl s_client` với `-servername api.lab.example` và ghi subject/SAN/fingerprint.
2. Lặp lại với `-servername shop.lab.example`.
3. Lặp lại không có SNI để xem default certificate.
4. Đối chiếu kết quả với các server block `listen 443 ssl`, `server_name` và `ssl_certificate`.
5. Sửa server block/certificate hoặc default server theo ý định.
6. Chạy `nginx -t`, reload và lặp lại đúng các lệnh ban đầu.

**PASS:** Mỗi SNI nhận certificate có SAN đúng; hostname không được cấu hình bị xử lý theo default policy dự kiến.

### 11.2. Lab B: Backend HTTPS không nhận SNI đúng

**Bối cảnh:** Backend `10.20.0.15:8443` phục vụ nhiều virtual host; certificate đúng có SAN `catalog.lab.internal`, nhưng Nginx trả 502.

Thực hiện:
1. Từ môi trường Nginx, gọi OpenSSL với `-connect 10.20.0.15:8443` và `-servername catalog.lab.internal`.
2. Lặp lại không có SNI để quan sát default certificate.
3. Kiểm tra SAN và chain của certificate đúng bằng CA bundle lab.
4. Kiểm tra Nginx có `proxy_ssl_server_name on` và `proxy_ssl_name catalog.lab.internal`.
5. Bật `proxy_ssl_verify on`, trỏ `proxy_ssl_trusted_certificate` tới CA bundle.
6. Kiểm tra HTTP Host gửi tới backend độc lập với TLS SNI.
7. Chạy `nginx -t`, reload và gọi route qua Nginx.

**PASS:** Nginx gửi SNI đúng, xác minh chain/hostname thành công và request qua proxy nhận response từ backend.

### 11.3. Lab C: Thiếu intermediate certificate

**Bối cảnh:** Một client báo `unable to get local issuer certificate`, client khác vẫn truy cập được.

Thực hiện:
1. Lấy certificate chain server gửi bằng `openssl s_client -showcerts`.
2. Kiểm tra issuer/subject để xác định intermediate bị thiếu.
3. Dùng `openssl verify -CAfile root-ca.pem -untrusted intermediates.pem leaf.pem` để xác nhận chain khi cung cấp intermediate.
4. Sửa file fullchain theo thứ tự leaf rồi intermediate(s).
5. Kiểm tra `nginx -t`, reload và lặp lại verify từ client/container có trust store chuẩn.

**PASS:** Server trình đủ chain cần thiết và client tin root CA xác minh hostname thành công mà không cần bỏ verify.

### 11.4. Lab D: Private CA cho upstream và certificate rotation

**Bối cảnh:** Backend thay CA từ `internal-root-old.pem` sang `internal-root-new.pem`.

Thực hiện:
1. Ghi lại lỗi verify hiện tại và fingerprint/issuer backend.
2. Tạo bundle lab chứa root cũ và root mới.
3. Cập nhật `proxy_ssl_trusted_certificate` tới bundle đó và reload.
4. Xác nhận Nginx verify được backend sau khi backend chuyển sang certificate mới.
5. Xóa CA cũ khỏi bundle sau khi mọi node đã chuyển và policy cho phép.
6. Lặp lại request qua Nginx và kiểm tra error log.

**PASS:** Không có khoảng thời gian Nginx mất trust trong chuyển đổi; sau khi loại CA cũ, backend vẫn được xác minh bằng root mới.

## 12. Checklist xử lý sự cố TLS

### 12.1. Client → Nginx

1. Client đang kết nối tới đúng IP/port và TLS terminator nào?
2. SNI gửi trong ClientHello có đúng hostname không?
3. Nginx chọn đúng server block/default server?
4. Certificate leaf có SAN khớp hostname không?
5. Certificate còn hạn và đồng hồ client/server đúng UTC?
6. File fullchain có leaf trước rồi đủ intermediate?
7. Client trust store có root CA đúng?
8. Private key khớp certificate và Nginx đọc được?
9. Tất cả node/replica đã nạp certificate mới sau rotation?

### 12.2. Nginx → upstream

1. Backend DNS/IP/port có reachable từ đúng Nginx container/host?
2. Backend có dùng SNI để chọn virtual host/certificate?
3. `proxy_ssl_server_name on` đã được bật khi cần?
4. `proxy_ssl_name` có khớp SAN của backend certificate?
5. `proxy_ssl_verify on` đã được bật?
6. `proxy_ssl_trusted_certificate` chứa CA tin cậy và file đọc được?
7. Chain backend gửi đủ intermediate và verify depth phù hợp?
8. Backend có yêu cầu mTLS? Nginx có client certificate/key đúng?
9. HTTP Host gửi tới backend có đúng routing yêu cầu, độc lập với TLS identity?
10. Error log và OpenSSL test từ đúng network namespace có cùng kết quả?

### 12.3. Sau khi sửa

- Lưu fingerprint, issuer, SAN và thời hạn certificate trước/sau.
- Lưu lệnh OpenSSL/curl tái hiện lỗi và kết quả sau sửa.
- Chạy `nginx -t` trước reload.
- Kiểm tra từng hostname/SNI và từng node/replica.
- Kiểm tra HTTP response thực tế qua reverse proxy.
- Xác nhận verify vẫn bật; không để `-k`, `--insecure` hoặc verify off thành workaround tồn tại.
- Ghi nguyên nhân gốc, phạm vi ảnh hưởng, bản sửa và cách rollback.

## 13. Bài tập thực hành và tự kiểm tra
1. Vì sao TLS handshake diễn ra trước khi Nginx nhận HTTP Host header?
2. SNI là gì và được gửi ở giai đoạn nào của TLS handshake?
3. Nếu client không gửi SNI, Nginx có thể trình certificate nào?
4. Phân biệt SNI, HTTP Host và SAN trong certificate.
5. Vì sao truy cập bằng IP có thể cho kết quả khác truy cập bằng hostname?
6. Dùng `curl --resolve` có ích gì khi DNS chưa chuyển sang IP mới?
7. Certificate có SAN `*.apps.example.test` khớp những hostname nào và không khớp hostname nào?
8. Phân biệt leaf, intermediate và root CA.
9. Vì sao server thường gửi leaf và intermediate nhưng không cần gửi root CA?
10. File fullchain cần sắp xếp certificate theo thứ tự nào?
11. Phân biệt lỗi hostname mismatch và unable to get local issuer certificate.
12. Vì sao browser có thể thành công nhưng curl hoặc container lại thất bại?
13. Làm thế nào kiểm tra private key có khớp leaf certificate?
14. `ssl_certificate` và `proxy_ssl_certificate` phục vụ hai hướng TLS nào?
15. `proxy_ssl_server_name` có tác dụng gì và mặc định là gì?
16. `proxy_ssl_name` ảnh hưởng tới SNI và hostname verification upstream thế nào?
17. Vì sao `proxy_ssl_name` mặc định có thể sai khi proxy_pass dùng upstream group?
18. `proxy_ssl_verify` mặc định off có rủi ro gì?
19. `proxy_ssl_trusted_certificate` cần chứa những CA nào?
20. Vì sao HTTP Host header đúng chưa đủ để backend chọn đúng TLS certificate?
21. Phân biệt `ssl_client_certificate` với `proxy_ssl_certificate`.
22. Backend yêu cầu mTLS; Nginx cần cấu hình thêm những file/directive nào?
23. Khi CA upstream rotate, vì sao cần giai đoạn trust overlap?
24. Nêu các bước dùng OpenSSL để phân biệt lỗi DNS, TCP, SNI, chain và hostname.
25. Thiết kế runbook xử lý một lỗi 502 do upstream certificate verify error, gồm bằng chứng, sửa lỗi và xác nhận sau reload.

Sau khi hoàn thành, hãy lưu lại **hostname/SNI**, **IP/port**, **certificate fingerprint**, **SAN/issuer/dates**, **chain server gửi**, **trust CA**, **proxy_ssl_name**, **proxy_ssl_verify**, **error log**, **OpenSSL/curl output** và kết quả test sau sửa. Một sự cố TLS chỉ được xem là xử lý xong khi cùng request tái hiện ban đầu thành công với xác minh certificate vẫn được bật.

## 14. Tài liệu tham khảo
- [NGINX SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html)
- [NGINX proxy module — HTTPS upstream and proxy_ssl directives](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [OpenSSL s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/)
- [OpenSSL verify](https://docs.openssl.org/3.0/man1/openssl-verify/)
- [OpenSSL x509](https://docs.openssl.org/3.0/man1/openssl-x509/)
- [RFC 6066 — TLS Extensions, including Server Name Indication](https://www.rfc-editor.org/rfc/rfc6066)
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525)
- [curl TLS certificate verification](https://curl.se/docs/sslcerts.html)

